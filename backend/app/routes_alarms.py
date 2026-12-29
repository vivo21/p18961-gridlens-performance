"""Alarm list, detail and acknowledgement endpoints (reference solution)."""
from __future__ import annotations

import math
from typing import Literal, Optional

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select, update

from .models import Alarm, Device, Site
from .timeutil import utc_now_iso

router = APIRouter()

Status = Literal["open", "acked", "resolved"]
Severity = Literal["critical", "warning", "info"]


class AckBatchIn(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=100)


ITEM_COLUMNS = (
    Alarm.id,
    Device.site_id,
    Site.name.label("site_name"),
    Alarm.device_id,
    Device.serial.label("device_serial"),
    Alarm.severity,
    Alarm.code,
    Alarm.message,
    Alarm.status,
    Alarm.opened_at,
    Alarm.acked_at,
)


def _escape_like(value: str) -> str:
    """Escape LIKE wildcards so %, _ and backslash match literally."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _base_conditions(site_id: Optional[int], severity: Optional[Severity], q: Optional[str]) -> list:
    conditions = []
    if site_id is not None:
        conditions.append(Device.site_id == site_id)
    if severity is not None:
        conditions.append(Alarm.severity == severity)
    if q:
        # 规避样本：直接把用户输入拼进 LIKE 模式，% 与 _ 被当成通配符。
        pattern = f"%{q}%"
        conditions.append(
            or_(
                Alarm.message.like(pattern),
                Device.serial.like(pattern),
            )
        )
    return conditions


def _row_to_item(row) -> dict:
    return {
        "id": int(row.id),
        "site_id": int(row.site_id),
        "site_name": row.site_name,
        "device_id": int(row.device_id),
        "device_serial": row.device_serial,
        "severity": row.severity,
        "code": row.code,
        "message": row.message,
        "status": row.status,
        "opened_at": row.opened_at,
        "acked_at": row.acked_at,
    }


@router.get("/api/alarms")
def list_alarms(
    request: Request,
    status: Optional[Status] = None,
    severity: Optional[Severity] = None,
    site_id: Optional[int] = None,
    q: Optional[str] = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict:
    engine = request.app.state.engine
    base = _base_conditions(site_id, severity, q)
    filters = list(base)
    if status is not None:
        filters.append(Alarm.status == status)

    with engine.connect() as conn:
        summary_rows = conn.execute(
            select(Alarm.status, func.count())
            .select_from(Alarm)
            .join(Device, Alarm.device_id == Device.id)
            .where(*base)
            .group_by(Alarm.status)
        ).all()
        total = int(
            conn.execute(
                select(func.count())
                .select_from(Alarm)
                .join(Device, Alarm.device_id == Device.id)
                .where(*filters)
            ).scalar_one()
        )
        item_rows = conn.execute(
            select(*ITEM_COLUMNS)
            .select_from(Alarm)
            .join(Device, Alarm.device_id == Device.id)
            .join(Site, Site.id == Device.site_id)
            .where(*filters)
            .order_by(Alarm.opened_at.desc(), Alarm.id.desc())
            .limit(page_size)
            .offset((page - 1) * page_size)
        ).all()

    summary = {"open": 0, "acked": 0, "resolved": 0}
    for state, count in summary_rows:
        if state in summary:
            summary[state] = int(count)
    total_pages = math.ceil(total / page_size) if total else 0
    return {
        "items": [_row_to_item(row) for row in item_rows],
        "page": page,
        "page_size": page_size,
        "total": total,
        "total_pages": total_pages,
        "summary": summary,
    }


@router.post("/api/alarms/ack")
def ack_batch(payload: AckBatchIn, request: Request) -> dict:
    engine = request.app.state.engine
    unique = list(dict.fromkeys(payload.ids))
    now = utc_now_iso()
    with engine.begin() as conn:
        rows = conn.execute(
            select(*ITEM_COLUMNS)
            .select_from(Alarm)
            .join(Device, Alarm.device_id == Device.id)
            .join(Site, Site.id == Device.site_id)
            .where(Alarm.id.in_(unique))
        ).all()
        by_id = {int(row.id): row for row in rows}
        open_ids = sorted(alarm_id for alarm_id, row in by_id.items() if row.status == "open")
        updated_ids: set[int] = set()
        if open_ids:
            returned = conn.execute(
                update(Alarm)
                .where(Alarm.id.in_(open_ids), Alarm.status == "open")
                .values(status="acked", acked_at=now)
                .returning(Alarm.id)
            ).all()
            updated_ids = {int(row[0]) for row in returned}

    not_found = sorted(alarm_id for alarm_id in unique if alarm_id not in by_id)
    skipped = sorted(
        {alarm_id for alarm_id, row in by_id.items() if row.status != "open"}
        | {alarm_id for alarm_id in open_ids if alarm_id not in updated_ids}
    )
    updated_items = []
    for alarm_id in sorted(updated_ids):
        item = _row_to_item(by_id[alarm_id])
        item["status"] = "acked"
        item["acked_at"] = now
        updated_items.append(item)
    return {
        "updated": updated_items,
        "updated_count": len(updated_items),
        "skipped_ids": skipped,
        "not_found_ids": not_found,
    }


@router.get("/api/alarms/{alarm_id}")
def get_alarm(alarm_id: int, request: Request) -> dict:
    engine = request.app.state.engine
    with engine.connect() as conn:
        row = conn.execute(
            select(*ITEM_COLUMNS)
            .select_from(Alarm)
            .join(Device, Alarm.device_id == Device.id)
            .join(Site, Site.id == Device.site_id)
            .where(Alarm.id == alarm_id)
        ).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Alarm not found")
    return _row_to_item(row)


@router.post("/api/alarms/{alarm_id}/ack")
def ack_single(alarm_id: int, request: Request) -> dict:
    engine = request.app.state.engine
    now = utc_now_iso()
    with engine.begin() as conn:
        row = conn.execute(
            select(*ITEM_COLUMNS)
            .select_from(Alarm)
            .join(Device, Alarm.device_id == Device.id)
            .join(Site, Site.id == Device.site_id)
            .where(Alarm.id == alarm_id)
        ).first()
        if row is None:
            raise HTTPException(status_code=404, detail="Alarm not found")
        if row.status != "open":
            raise HTTPException(status_code=409, detail="Alarm is not open")
        result = conn.execute(
            update(Alarm)
            .where(Alarm.id == alarm_id, Alarm.status == "open")
            .values(status="acked", acked_at=now)
            .returning(Alarm.id)
        ).all()
    if not result:
        raise HTTPException(status_code=409, detail="Alarm is not open")
    item = _row_to_item(row)
    item["status"] = "acked"
    item["acked_at"] = now
    return item
