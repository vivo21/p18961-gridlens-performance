"""Site list and per-site dashboard endpoints (alternative solution: hand-written SQL)."""
from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter, HTTPException, Query, Request
from sqlalchemy import text

router = APIRouter()

SITES_SQL = text(
    """
    SELECT
        s.id AS id,
        s.name AS name,
        s.region AS region,
        (SELECT COUNT(*) FROM devices d WHERE d.site_id = s.id) AS device_count,
        (SELECT COUNT(*) FROM alarms a JOIN devices d ON d.id = a.device_id
          WHERE d.site_id = s.id AND a.status = 'open') AS open_alarm_count,
        COALESCE((
            SELECT SUM(r.power_w)
            FROM devices d
            JOIN readings r ON r.device_id = d.id
            WHERE d.site_id = s.id
              AND r.id = (
                  SELECT r2.id FROM readings r2
                  WHERE r2.device_id = d.id
                  ORDER BY r2.ts DESC, r2.id DESC LIMIT 1
              )
        ), 0) AS latest_power_w
    FROM sites s
    ORDER BY s.id
    """
)


def _offset_modifier(offset_minutes: int) -> str:
    return f"{offset_minutes:+d} minutes"


@router.get("/api/sites")
def list_sites(request: Request) -> list[dict]:
    engine = request.app.state.engine
    with engine.connect() as conn:
        rows = conn.execute(SITES_SQL).mappings().all()
    return [
        {
            "id": int(row["id"]),
            "name": row["name"],
            "region": row["region"],
            "device_count": int(row["device_count"]),
            "open_alarm_count": int(row["open_alarm_count"]),
            "latest_power_w": int(row["latest_power_w"]),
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
            text("SELECT id, name, region, tz_offset_minutes FROM sites WHERE id = :sid"),
            {"sid": site_id},
        ).mappings().first()
        if site is None:
            raise HTTPException(status_code=404, detail="Site not found")

        modifier = _offset_modifier(int(site["tz_offset_minutes"]))
        latest = conn.execute(
            text(
                "SELECT MAX(date(r.ts, :mod)) AS latest FROM readings r "
                "JOIN devices d ON d.id = r.device_id WHERE d.site_id = :sid"
            ),
            {"mod": modifier, "sid": site_id},
        ).mappings().one()["latest"]

        daily_list: list[dict] = []
        top: list[dict] = []
        window = {"days": days, "start_date": None, "end_date": None}
        if latest is not None:
            end_date = date.fromisoformat(str(latest))
            start_date = end_date - timedelta(days=days - 1)
            window = {"days": days, "start_date": start_date.isoformat(), "end_date": end_date.isoformat()}

            daily_rows = conn.execute(
                text(
                    """
                    SELECT date(r.ts, :mod) AS day,
                           SUM(r.energy_wh) AS energy_wh,
                           COUNT(*) AS reading_count
                    FROM readings r
                    JOIN devices d ON d.id = r.device_id
                    WHERE d.site_id = :sid
                      AND date(r.ts, :mod) >= :start
                      AND date(r.ts, :mod) <= :end
                    GROUP BY date(r.ts, :mod)
                    ORDER BY day
                    """
                ),
                {"mod": modifier, "sid": site_id, "start": window["start_date"], "end": window["end_date"]},
            ).mappings().all()
            daily_list = [
                {"date": row["day"], "energy_wh": int(row["energy_wh"]), "reading_count": int(row["reading_count"])}
                for row in daily_rows
            ]

            top_rows = conn.execute(
                text(
                    """
                    SELECT d.id AS device_id, d.serial AS serial, SUM(r.energy_wh) AS energy_wh
                    FROM devices d
                    JOIN readings r ON r.device_id = d.id
                    WHERE d.site_id = :sid
                      AND date(r.ts, :mod) >= :start
                      AND date(r.ts, :mod) <= :end
                    GROUP BY d.id, d.serial
                    ORDER BY energy_wh DESC, d.id ASC
                    LIMIT 5
                    """
                ),
                {"mod": modifier, "sid": site_id, "start": window["start_date"], "end": window["end_date"]},
            ).mappings().all()
            top = [
                {"device_id": int(row["device_id"]), "serial": row["serial"], "energy_wh": int(row["energy_wh"])}
                for row in top_rows
            ]

        count_rows = conn.execute(
            text(
                "SELECT a.status AS status, COUNT(*) AS n FROM alarms a "
                "JOIN devices d ON d.id = a.device_id WHERE d.site_id = :sid GROUP BY a.status"
            ),
            {"sid": site_id},
        ).mappings().all()

    counts = {"open": 0, "acked": 0, "resolved": 0}
    for row in count_rows:
        if row["status"] in counts:
            counts[row["status"]] = int(row["n"])

    return {
        "site": {
            "id": int(site["id"]),
            "name": site["name"],
            "region": site["region"],
            "tz_offset_minutes": int(site["tz_offset_minutes"]),
        },
        "window": window,
        "daily": daily_list,
        "top_devices": top,
        "alarm_counts": counts,
    }
