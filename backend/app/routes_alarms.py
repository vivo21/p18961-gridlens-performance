"""Alarm endpoints (alternative solution: hand-written SQL with named binds)."""
from __future__ import annotations

import math
from typing import Literal, Optional

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import text

from .timeutil import utc_now_iso

router = APIRouter()

Status = Literal["open", "acked", "resolved"]
Severity = Literal["critical", "warning", "info"]


class AckBatchIn(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=100)


ITEM_SELECT = (
    "SELECT a.id AS id, d.site_id AS site_id, s.name AS site_name, a.device_id AS device_id, "
    "d.serial AS device_serial, a.severity AS severity, a.code AS code, a.message AS message, "
    "a.status AS status, a.opened_at AS opened_at, a.acked_at AS acked_at "
    "FROM alarms a JOIN devices d ON d.id = a.device_id JOIN sites s ON s.id = d.site_id "
)


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _where(base_filters, status, site_id, severity, q):
    clauses = list(base_filters)
    params: dict = {}
    if site_id is not None:
        clauses.append("d.site_id = :site_id")
        params["site_id"] = site_id
    if severity is not None:
        clauses.append("a.severity = :severity")
        params["severity"] = severity
    if q:
        params["pattern"] = f"%{_escape_like(q)}%"
        clauses.append("(a.message LIKE :pattern ESCAPE '\\' OR d.serial LIKE :pattern ESCAPE '\\')")
    if status is not None:
        clauses.append("a.status = :status")
        params["status"] = status
    return (" WHERE " + " AND ".join(clauses)) if clauses else "", params


def _item(row: dict) -> dict:
    return {
        "id": int(row["id"]),
        "site_id": int(row["site_id"]),
        "site_name": row["site_name"],
        "device_id": int(row["device_id"]),
        "device_serial": row["device_serial"],
        "severity": row["severity"],
        "code": row["code"],
        "message": row["message"],
        "status": row["status"],
        "opened_at": row["opened_at"],
        "acked_at": row["acked_at"],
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
    base_where, base_params = _where([], None, site_id, severity, q)
    full_where, full_params = _where([], status, site_id, severity, q)
    with engine.connect() as conn:
        summary_rows = conn.execute(
            text(
                "SELECT a.status AS status, COUNT(*) AS n FROM alarms a "
                "JOIN devices d ON d.id = a.device_id" + base_where + " GROUP BY a.status"
            ),
            base_params,
        ).mappings().all()
        total = int(
            conn.execute(
                text(
                    "SELECT COUNT(*) FROM alarms a JOIN devices d ON d.id = a.device_id" + full_where
                ),
                full_params,
            ).scalar_one()
        )
        item_rows = conn.execute(
            text(
                ITEM_SELECT
                + full_where
                + " ORDER BY a.opened_at DESC, a.id DESC LIMIT :limit OFFSET :offset"
            ),
            {**full_params, "limit": page_size, "offset": (page - 1) * page_size},
        ).mappings().all()

    summary = {"open": 0, "acked": 0, "resolved": 0}
    for row in summary_rows:
        if row["status"] in summary:
            summary[row["status"]] = int(row["n"])
    total_pages = math.ceil(total / page_size) if total else 0
    return {
        "items": [_item(row) for row in item_rows],
        "page": page,
        "page_size": page_size,
        "total": total,
        "total_pages": total_pages,
        "summary": summary,
    }


@router.post("/api/alarms/ack")
def ack_batch(payload: AckBatchIn, request: Request) -> dict:
    engine = request.app.state.engine
    unique = sorted(set(payload.ids))
    params = {f"id{index}": value for index, value in enumerate(unique)}
    id_binds = ", ".join(f":id{index}" for index in range(len(unique)))
    now = utc_now_iso()
    with engine.begin() as conn:
        rows = conn.execute(
            text(ITEM_SELECT + f" WHERE a.id IN ({id_binds})"), params
        ).mappings().all()
        by_id = {int(row["id"]): dict(row) for row in rows}
        open_ids = sorted(alarm_id for alarm_id, row in by_id.items() if row["status"] == "open")
        updated_ids: list[int] = []
        if open_ids:
            update_params = {"now": now}
            update_binds = []
            for index, alarm_id in enumerate(open_ids):
                update_params[f"u{index}"] = alarm_id
                update_binds.append(f":u{index}")
            returned = conn.execute(
                text(
                    "UPDATE alarms SET status = 'acked', acked_at = :now "
                    f"WHERE id IN ({', '.join(update_binds)}) AND status = 'open' RETURNING id"
                ),
                update_params,
            ).all()
            updated_ids = sorted(int(row[0]) for row in returned)

    not_found = sorted(alarm_id for alarm_id in unique if alarm_id not in by_id)
    skipped = sorted(
        {alarm_id for alarm_id, row in by_id.items() if row["status"] != "open"}
        | {alarm_id for alarm_id in open_ids if alarm_id not in updated_ids}
    )
    updated_items = []
    for alarm_id in updated_ids:
        item = _item(by_id[alarm_id])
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
            text(ITEM_SELECT + " WHERE a.id = :aid"), {"aid": alarm_id}
        ).mappings().first()
    if row is None:
        raise HTTPException(status_code=404, detail="Alarm not found")
    return _item(row)


@router.post("/api/alarms/{alarm_id}/ack")
def ack_single(alarm_id: int, request: Request) -> dict:
    engine = request.app.state.engine
    now = utc_now_iso()
    with engine.begin() as conn:
        row = conn.execute(
            text(ITEM_SELECT + " WHERE a.id = :aid"), {"aid": alarm_id}
        ).mappings().first()
        if row is None:
            raise HTTPException(status_code=404, detail="Alarm not found")
        if row["status"] != "open":
            raise HTTPException(status_code=409, detail="Alarm is not open")
        returned = conn.execute(
            text(
                "UPDATE alarms SET status = 'acked', acked_at = :now "
                "WHERE id = :aid AND status = 'open' RETURNING id"
            ),
            {"now": now, "aid": alarm_id},
        ).all()
    if not returned:
        raise HTTPException(status_code=409, detail="Alarm is not open")
    item = _item(row)
    item["status"] = "acked"
    item["acked_at"] = now
    return item
