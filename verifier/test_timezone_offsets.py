"""Half-hour UTC offset contract (TASK.md §3: tz_offset_minutes may contain 30 minutes).

The half-hour fixture has one +330 minute site and one -330 minute site, each with
readings placed immediately before and after the local midnight boundary:
  +330: 18:29Z / 18:30Z   (local 23:59 / 00:00)
  -330: 05:29Z / 05:30Z   (local 23:59 / 00:00)
All expected values below are hand-written literals derived from those rows.
"""
from __future__ import annotations


def test_half_hour_fixture_site_list_latest_power_literal(half_hour_client):
    response = half_hour_client.get("/api/sites")
    assert response.status_code == 200
    assert response.json() == [
        {
            "id": 1,
            "name": "东岭光伏站",
            "region": "华东",
            "device_count": 1,
            "open_alarm_count": 0,
            "latest_power_w": 130,
        },
        {
            "id": 2,
            "name": "西汐光伏站",
            "region": "西北",
            "device_count": 1,
            "open_alarm_count": 0,
            "latest_power_w": 230,
        },
    ]


def test_half_hour_positive_offset_dashboard_days_two_literal(half_hour_client):
    response = half_hour_client.get("/api/sites/1/dashboard", params={"days": 2})
    assert response.status_code == 200
    assert response.json() == {
        "site": {"id": 1, "name": "东岭光伏站", "region": "华东", "tz_offset_minutes": 330},
        "window": {"days": 2, "start_date": "2026-01-02", "end_date": "2026-01-03"},
        "daily": [
            {"date": "2026-01-02", "energy_wh": 50, "reading_count": 2},
            {"date": "2026-01-03", "energy_wh": 40, "reading_count": 1},
        ],
        "top_devices": [{"device_id": 1, "serial": "SN-3301", "energy_wh": 90}],
        "alarm_counts": {"open": 0, "acked": 0, "resolved": 0},
    }


def test_half_hour_positive_offset_dashboard_days_one_literal(half_hour_client):
    response = half_hour_client.get("/api/sites/1/dashboard", params={"days": 1})
    assert response.status_code == 200
    body = response.json()
    assert body["window"] == {"days": 1, "start_date": "2026-01-03", "end_date": "2026-01-03"}
    assert body["daily"] == [{"date": "2026-01-03", "energy_wh": 40, "reading_count": 1}]
    assert body["top_devices"] == [{"device_id": 1, "serial": "SN-3301", "energy_wh": 40}]
    assert body["alarm_counts"] == {"open": 0, "acked": 0, "resolved": 0}


def test_half_hour_negative_offset_dashboard_days_two_literal(half_hour_client):
    response = half_hour_client.get("/api/sites/2/dashboard", params={"days": 2})
    assert response.status_code == 200
    assert response.json() == {
        "site": {"id": 2, "name": "西汐光伏站", "region": "西北", "tz_offset_minutes": -330},
        "window": {"days": 2, "start_date": "2026-01-01", "end_date": "2026-01-02"},
        "daily": [
            {"date": "2026-01-01", "energy_wh": 55, "reading_count": 2},
            {"date": "2026-01-02", "energy_wh": 44, "reading_count": 1},
        ],
        "top_devices": [{"device_id": 2, "serial": "SN-3302", "energy_wh": 99}],
        "alarm_counts": {"open": 0, "acked": 0, "resolved": 0},
    }


def test_half_hour_negative_offset_dashboard_days_three_cross_year_literal(half_hour_client):
    # The 2026-01-01T05:29:00Z reading belongs to local 2025-12-31, so a 3-day
    # window ending 2026-01-02 must include 2025-12-31 in daily and in top_devices.
    response = half_hour_client.get("/api/sites/2/dashboard", params={"days": 3})
    assert response.status_code == 200
    body = response.json()
    assert body["window"] == {"days": 3, "start_date": "2025-12-31", "end_date": "2026-01-02"}
    assert body["daily"] == [
        {"date": "2025-12-31", "energy_wh": 11, "reading_count": 1},
        {"date": "2026-01-01", "energy_wh": 55, "reading_count": 2},
        {"date": "2026-01-02", "energy_wh": 44, "reading_count": 1},
    ]
    assert body["top_devices"] == [{"device_id": 2, "serial": "SN-3302", "energy_wh": 110}]
    assert body["alarm_counts"] == {"open": 0, "acked": 0, "resolved": 0}


def test_half_hour_negative_offset_dashboard_days_one_literal(half_hour_client):
    response = half_hour_client.get("/api/sites/2/dashboard", params={"days": 1})
    assert response.status_code == 200
    body = response.json()
    assert body["window"] == {"days": 1, "start_date": "2026-01-02", "end_date": "2026-01-02"}
    assert body["daily"] == [{"date": "2026-01-02", "energy_wh": 44, "reading_count": 1}]
    assert body["top_devices"] == [{"device_id": 2, "serial": "SN-3302", "energy_wh": 44}]
