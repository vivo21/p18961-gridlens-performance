"""Site list and per-site dashboard endpoints (reference solution: SQL aggregation)."""
from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter, HTTPException, Query, Request
from sqlalchemy import func, select

from .models import Alarm, Device, Reading, Site

router = APIRouter()


def _local_day(offset_minutes: int):
    """SQLite expression computing the local calendar date of a UTC timestamp."""
    # 规避样本：丢弃 30 分钟分量（+330→+300，-330→-300）。
    whole_hours_minutes = int(offset_minutes / 60) * 60
    return func.date(Reading.ts, f"{whole_hours_minutes:+d} minutes")


@router.get("/api/sites")
def list_sites(request: Request) -> list[dict]:
    engine = request.app.state.engine
    device_counts = (
        select(Device.site_id.label("site_id"), func.count().label("device_count"))
        .group_by(Device.site_id)
        .subquery("device_counts")
    )
    open_counts = (
        select(Device.site_id.label("site_id"), func.count().label("open_count"))
        .select_from(Alarm)
        .join(Device, Alarm.device_id == Device.id)
        .where(Alarm.status == "open")
        .group_by(Device.site_id)
        .subquery("open_counts")
    )
    ranked = (
        select(
            Reading.device_id.label("device_id"),
            Reading.power_w.label("power_w"),
            func.row_number()
            .over(
                partition_by=Reading.device_id,
                order_by=(Reading.ts.desc(), Reading.id.desc()),
            )
            .label("rn"),
        )
        .subquery("ranked")
    )
    latest = (
        select(
            Device.site_id.label("site_id"),
            func.sum(ranked.c.power_w).label("latest_power_w"),
        )
        .select_from(ranked)
        .join(Device, Device.id == ranked.c.device_id)
        .where(ranked.c.rn == 1)
        .group_by(Device.site_id)
        .subquery("latest")
    )
    stmt = (
        select(
            Site.id,
            Site.name,
            Site.region,
            func.coalesce(device_counts.c.device_count, 0).label("device_count"),
            func.coalesce(open_counts.c.open_count, 0).label("open_alarm_count"),
            func.coalesce(latest.c.latest_power_w, 0).label("latest_power_w"),
        )
        .select_from(Site)
        .outerjoin(device_counts, device_counts.c.site_id == Site.id)
        .outerjoin(open_counts, open_counts.c.site_id == Site.id)
        .outerjoin(latest, latest.c.site_id == Site.id)
        .order_by(Site.id)
    )
    with engine.connect() as conn:
        rows = conn.execute(stmt).all()
    return [
        {
            "id": row.id,
            "name": row.name,
            "region": row.region,
            "device_count": int(row.device_count),
            "open_alarm_count": int(row.open_alarm_count),
            "latest_power_w": int(row.latest_power_w),
        }
        for row in rows
    ]


@router.get("/api/sites/{site_id}/dashboard")
def site_dashboard(
    site_id: int,
    request: Request,
    days: int = Query(default=7, ge=1, le=31),
) -> dict:
    engine = request.app.state.engine
    with engine.connect() as conn:
        site = conn.execute(
            select(Site.id, Site.name, Site.region, Site.tz_offset_minutes).where(Site.id == site_id)
        ).first()
        if site is None:
            raise HTTPException(status_code=404, detail="Site not found")

        local_day = _local_day(site.tz_offset_minutes)
        latest_local = conn.execute(
            select(func.max(local_day))
            .select_from(Reading)
            .join(Device, Device.id == Reading.device_id)
            .where(Device.site_id == site_id)
        ).scalar_one()

        daily_list: list[dict] = []
        top: list[dict] = []
        window = {"days": days, "start_date": None, "end_date": None}
        if latest_local is not None:
            end_date = date.fromisoformat(str(latest_local))
            start_date = end_date - timedelta(days=days - 1)
            window = {"days": days, "start_date": start_date.isoformat(), "end_date": end_date.isoformat()}
            daily_rows = conn.execute(
                select(
                    local_day.label("day"),
                    func.sum(Reading.energy_wh).label("energy_wh"),
                    func.count().label("reading_count"),
                )
                .select_from(Reading)
                .join(Device, Device.id == Reading.device_id)
                .where(
                    Device.site_id == site_id,
                    local_day >= window["start_date"],
                    local_day <= window["end_date"],
                )
                .group_by(local_day)
                .order_by(local_day)
            ).all()
            daily_list = [
                {"date": str(row.day), "energy_wh": int(row.energy_wh), "reading_count": int(row.reading_count)}
                for row in daily_rows
            ]
            energy_sum = func.sum(Reading.energy_wh).label("energy_wh")
            top_rows = conn.execute(
                select(Device.id, Device.serial, energy_sum)
                .select_from(Device)
                .join(Reading, Reading.device_id == Device.id)
                .where(
                    Device.site_id == site_id,
                    local_day >= window["start_date"],
                    local_day <= window["end_date"],
                )
                .group_by(Device.id, Device.serial)
                .order_by(energy_sum.desc(), Device.id.asc())
                .limit(5)
            ).all()
            top = [
                {"device_id": int(row.id), "serial": row.serial, "energy_wh": int(row.energy_wh)}
                for row in top_rows
            ]

        count_rows = conn.execute(
            select(Alarm.status, func.count())
            .select_from(Alarm)
            .join(Device, Alarm.device_id == Device.id)
            .where(Device.site_id == site_id)
            .group_by(Alarm.status)
        ).all()

    counts = {"open": 0, "acked": 0, "resolved": 0}
    for status, count in count_rows:
        if status in counts:
            counts[status] = int(count)

    return {
        "site": {
            "id": site.id,
            "name": site.name,
            "region": site.region,
            "tz_offset_minutes": site.tz_offset_minutes,
        },
        "window": window,
        "daily": daily_list,
        "top_devices": top,
        "alarm_counts": counts,
    }
