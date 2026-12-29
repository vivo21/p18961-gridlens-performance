"""Per-site dashboard contract, local-day boundaries and budget (TASK.md budget B2)."""
from __future__ import annotations

import sqlite3
from collections import defaultdict
from datetime import datetime, timedelta, timezone

from verifier import support


def _site1_body():
    return {
        "site": {"id": 1, "name": "青岚光伏站", "region": "华东", "tz_offset_minutes": 480},
        "window": {"days": 7, "start_date": "2025-12-31", "end_date": "2026-01-06"},
        "daily": [
            {"date": "2026-01-01", "energy_wh": 300, "reading_count": 2},
            {"date": "2026-01-02", "energy_wh": 570, "reading_count": 4},
            {"date": "2026-01-03", "energy_wh": 220, "reading_count": 1},
            {"date": "2026-01-06", "energy_wh": 520, "reading_count": 3},
        ],
        "top_devices": [
            {"device_id": 2, "serial": "SN-0002", "energy_wh": 860},
            {"device_id": 1, "serial": "SN-0001", "energy_wh": 750},
        ],
        "alarm_counts": {"open": 3, "acked": 2, "resolved": 2},
    }


def test_dashboard_site1_literal_default_window(small_client):
    response = small_client.get("/api/sites/1/dashboard")
    assert response.status_code == 200
    assert response.json() == _site1_body()


def test_dashboard_site1_days_one_window_is_latest_local_day_only(small_client):
    response = small_client.get("/api/sites/1/dashboard", params={"days": 1})
    assert response.status_code == 200
    assert response.json() == {
        "site": {"id": 1, "name": "青岚光伏站", "region": "华东", "tz_offset_minutes": 480},
        "window": {"days": 1, "start_date": "2026-01-06", "end_date": "2026-01-06"},
        "daily": [{"date": "2026-01-06", "energy_wh": 520, "reading_count": 3}],
        "top_devices": [
            {"device_id": 1, "serial": "SN-0001", "energy_wh": 290},
            {"device_id": 2, "serial": "SN-0002", "energy_wh": 230},
        ],
        "alarm_counts": {"open": 3, "acked": 2, "resolved": 2},
    }


def test_dashboard_negative_offset_local_day_boundary_literal(small_client):
    # Site 2 is UTC-5.  Reading 10 at 04:59Z belongs to local 2026-01-01,
    # reading 11 at 05:01Z belongs to local 2026-01-02, reading 12 to 2026-01-04.
    response = small_client.get("/api/sites/2/dashboard")
    assert response.status_code == 200
    assert response.json() == {
        "site": {"id": 2, "name": "赤沙光伏站", "region": "西北", "tz_offset_minutes": -300},
        "window": {"days": 7, "start_date": "2025-12-29", "end_date": "2026-01-04"},
        "daily": [
            {"date": "2026-01-01", "energy_wh": 300, "reading_count": 1},
            {"date": "2026-01-02", "energy_wh": 310, "reading_count": 1},
            {"date": "2026-01-04", "energy_wh": 320, "reading_count": 1},
        ],
        "top_devices": [{"device_id": 3, "serial": "SN-0003", "energy_wh": 930}],
        "alarm_counts": {"open": 1, "acked": 1, "resolved": 1},
    }


def test_dashboard_negative_full_hour_offset_days_two_literal(small_client):
    response = small_client.get("/api/sites/2/dashboard", params={"days": 2})
    assert response.status_code == 200
    body = response.json()
    assert body["window"] == {"days": 2, "start_date": "2026-01-03", "end_date": "2026-01-04"}
    assert body["daily"] == [{"date": "2026-01-04", "energy_wh": 320, "reading_count": 1}]
    assert body["top_devices"] == [{"device_id": 3, "serial": "SN-0003", "energy_wh": 320}]
    assert body["alarm_counts"] == {"open": 1, "acked": 1, "resolved": 1}


def test_dashboard_site_without_readings_returns_empty_window(small_client):
    response = small_client.get("/api/sites/3/dashboard")
    assert response.status_code == 200
    assert response.json() == {
        "site": {"id": 3, "name": "雪松光伏站", "region": "华北", "tz_offset_minutes": 330},
        "window": {"days": 7, "start_date": None, "end_date": None},
        "daily": [],
        "top_devices": [],
        "alarm_counts": {"open": 2, "acked": 0, "resolved": 0},
    }


def test_dashboard_site_without_devices_returns_empty_counts(small_client):
    response = small_client.get("/api/sites/4/dashboard")
    assert response.status_code == 200
    assert response.json() == {
        "site": {"id": 4, "name": "空场光伏站", "region": "华南", "tz_offset_minutes": 0},
        "window": {"days": 7, "start_date": None, "end_date": None},
        "daily": [],
        "top_devices": [],
        "alarm_counts": {"open": 0, "acked": 0, "resolved": 0},
    }


def test_dashboard_unknown_site_returns_404(small_client):
    response = small_client.get("/api/sites/999/dashboard")
    assert response.status_code == 404
    assert response.json() == {"detail": "Site not found"}


def test_dashboard_rejects_out_of_range_and_non_integer_days(small_client):
    assert small_client.get("/api/sites/1/dashboard", params={"days": 0}).status_code == 422
    assert small_client.get("/api/sites/1/dashboard", params={"days": 32}).status_code == 422
    assert small_client.get("/api/sites/1/dashboard", params={"days": "abc"}).status_code == 422
    assert small_client.get("/api/sites/1/dashboard", params={"days": 31}).status_code == 200


def test_dashboard_top_devices_five_limit_and_id_tie_break(tie_client):
    response = tie_client.get("/api/sites/1/dashboard", params={"days": 1})
    assert response.status_code == 200
    body = response.json()
    assert body["window"] == {"days": 1, "start_date": "2026-02-10", "end_date": "2026-02-10"}
    assert body["daily"] == [{"date": "2026-02-10", "energy_wh": 4500, "reading_count": 9}]
    assert body["top_devices"] == [
        {"device_id": 2, "serial": "SN-9002", "energy_wh": 600},
        {"device_id": 3, "serial": "SN-9003", "energy_wh": 600},
        {"device_id": 4, "serial": "SN-9004", "energy_wh": 600},
        {"device_id": 5, "serial": "SN-9005", "energy_wh": 600},
        {"device_id": 6, "serial": "SN-9006", "energy_wh": 600},
    ]
    assert body["alarm_counts"] == {"open": 0, "acked": 0, "resolved": 0}


def _oracle_site3(scale_path):
    """Independent Python oracle over the verifier's own SQLite file."""
    conn = sqlite3.connect(str(scale_path))
    try:
        site_offset = 0  # site 3 -> offsets[3 % 6] = 0
        rows = conn.execute(
            "SELECT r.device_id, r.ts, r.energy_wh FROM readings r JOIN devices d ON d.id = r.device_id WHERE d.site_id = 3"
        ).fetchall()
    finally:
        conn.close()
    dates = []
    for _device_id, ts, _energy in rows:
        dt = datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        dates.append((dt + timedelta(minutes=site_offset)).date())
    end_date = max(dates)
    start_date = end_date - timedelta(days=31 - 1)
    daily = defaultdict(lambda: [0, 0])
    per_device = defaultdict(int)
    for (device_id, _ts, energy), day in zip(rows, dates):
        if start_date <= day <= end_date:
            daily[day.isoformat()][0] += energy
            daily[day.isoformat()][1] += 1
            per_device[device_id] += energy
    return start_date.isoformat(), end_date.isoformat(), daily, per_device, len(rows)


def test_dashboard_scale_totals_match_independent_python_oracle(scale_template, scale_client):
    start, end, daily, per_device, total_readings = _oracle_site3(scale_template)
    body = scale_client.get("/api/sites/3/dashboard", params={"days": 31}).json()
    assert body["window"] == {"days": 31, "start_date": start, "end_date": end}
    assert body["site"]["tz_offset_minutes"] == 0
    assert body["daily"] == [
        {"date": day, "energy_wh": values[0], "reading_count": values[1]}
        for day, values in sorted(daily.items())
    ]
    assert sum(item["reading_count"] for item in body["daily"]) == 5760 == total_readings
    expected_top = sorted(per_device.items(), key=lambda kv: (-kv[1], kv[0]))[:5]
    assert [(item["device_id"], item["energy_wh"]) for item in body["top_devices"]] == expected_top
    assert all(item["serial"].startswith("SN-03") for item in body["top_devices"])
    assert len(body["top_devices"]) == 5


def test_dashboard_scale_statement_and_row_budget(scale_client):
    support.reset_metrics()
    response = scale_client.get("/api/sites/3/dashboard", params={"days": 31})
    measured = support.metrics()
    assert response.status_code == 200
    assert measured["statements"] <= 8, f"dashboard executed {measured['statements']} SQL statements (budget 8)"
    assert measured["rows"] <= 200, f"dashboard fetched {measured['rows']} rows (budget 200)"
