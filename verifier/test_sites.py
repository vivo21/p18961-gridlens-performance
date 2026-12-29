"""Site list contract and performance budget (TASK.md: GET /api/sites, budget B1)."""
from __future__ import annotations

from verifier import support


def test_sites_literal_small_fixture(small_client):
    response = small_client.get("/api/sites")
    assert response.status_code == 200
    assert response.json() == [
        {"id": 1, "name": "青岚光伏站", "region": "华东", "device_count": 2, "open_alarm_count": 3, "latest_power_w": 1580},
        {"id": 2, "name": "赤沙光伏站", "region": "西北", "device_count": 1, "open_alarm_count": 1, "latest_power_w": 920},
        {"id": 3, "name": "雪松光伏站", "region": "华北", "device_count": 1, "open_alarm_count": 2, "latest_power_w": 0},
        {"id": 4, "name": "空场光伏站", "region": "华南", "device_count": 0, "open_alarm_count": 0, "latest_power_w": 0},
    ]


def test_sites_latest_power_uses_ts_then_id_tie_break(small_client):
    # Device 1 has two readings at the same latest timestamp (ids 5 and 13); the
    # higher id (power 750) must win, giving site 1 the value 750 + 830 = 1580.
    data = small_client.get("/api/sites").json()
    assert data[0]["latest_power_w"] == 1580


def test_sites_empty_database_returns_empty_list(tmp_path):
    client = support.client_for(tmp_path / "empty.sqlite3")
    response = client.get("/api/sites")
    assert response.status_code == 200
    assert response.json() == []


def test_sites_scale_open_alarm_counts_match_independent_oracle(scale_client):
    data = scale_client.get("/api/sites").json()
    assert [row["id"] for row in data] == list(range(1, 25))
    expected_open = {site: 0 for site in range(1, 25)}
    for alarm_id in range(1, support.SCALE_ALARMS + 1):
        if alarm_id % 5 in (0, 1):
            device_id = (alarm_id * 37) % (support.SCALE_SITES * support.SCALE_DEVICES_PER_SITE) + 1
            site_id = (device_id - 1) // support.SCALE_DEVICES_PER_SITE + 1
            expected_open[site_id] += 1
    assert {row["id"]: row["open_alarm_count"] for row in data} == expected_open
    assert all(row["device_count"] == support.SCALE_DEVICES_PER_SITE for row in data)


def test_sites_scale_statement_and_row_budget(scale_client):
    support.reset_metrics()
    response = scale_client.get("/api/sites")
    measured = support.metrics()
    assert response.status_code == 200
    assert len(response.json()) == 24
    assert measured["statements"] <= 4, f"GET /api/sites executed {measured['statements']} SQL statements (budget 4)"
    assert measured["rows"] <= 120, f"GET /api/sites fetched {measured['rows']} rows (budget 120)"
