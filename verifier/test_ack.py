"""Alarm acknowledgement contract, concurrency and budget (TASK.md budget B4)."""
from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor

from verifier import support

ISO_Z = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


def _assert_item_shape(item, alarm_id, status, acked):
    assert item["id"] == alarm_id
    assert item["status"] == status
    if acked is None:
        assert item["acked_at"] is None
    else:
        assert ISO_Z.match(item["acked_at"]), item["acked_at"]
    for key in ("site_id", "site_name", "device_id", "device_serial", "severity", "code", "message", "opened_at"):
        assert key in item, f"missing {key} in ack response item"


def test_single_ack_open_alarm_sets_acked_at_and_persists(small_client, small_db):
    response = small_client.post("/api/alarms/1/ack")
    assert response.status_code == 200
    body = response.json()
    _assert_item_shape(body, 1, "acked", body["acked_at"])
    assert body["site_id"] == 1 and body["site_name"] == "青岚光伏站"
    assert body["device_id"] == 1 and body["device_serial"] == "SN-0001"
    assert body["message"] == "逆变器温度过高" and body["opened_at"] == "2026-01-02T10:00:00Z"
    row = support.db_rows(small_db, "SELECT status, acked_at FROM alarms WHERE id = 1")[0]
    assert row == ("acked", body["acked_at"])


def test_single_ack_rejects_non_open_and_missing(small_client, small_db):
    acked = small_client.post("/api/alarms/3/ack")
    assert acked.status_code == 409
    assert acked.json() == {"detail": "Alarm is not open"}
    resolved = small_client.post("/api/alarms/5/ack")
    assert resolved.status_code == 409
    assert resolved.json() == {"detail": "Alarm is not open"}
    missing = small_client.post("/api/alarms/999/ack")
    assert missing.status_code == 404
    assert missing.json() == {"detail": "Alarm not found"}
    assert support.db_rows(small_db, "SELECT status, acked_at FROM alarms WHERE id = 3")[0] == (
        "acked",
        "2026-01-02T11:00:00Z",
    )
    assert support.db_rows(small_db, "SELECT status FROM alarms WHERE id = 4")[0] == ("open",)


def test_batch_ack_partitions_updated_skipped_not_found(small_client, small_db):
    response = small_client.post("/api/alarms/ack", json={"ids": [1, 2, 3, 999, 1]})
    assert response.status_code == 200
    body = response.json()
    assert [item["id"] for item in body["updated"]] == [1, 2]
    assert body["updated_count"] == 2
    assert body["skipped_ids"] == [3]
    assert body["not_found_ids"] == [999]
    assert body["updated"][0]["acked_at"] == body["updated"][1]["acked_at"]
    _assert_item_shape(body["updated"][0], 1, "acked", body["updated"][0]["acked_at"])
    _assert_item_shape(body["updated"][1], 2, "acked", body["updated"][1]["acked_at"])
    assert body["updated"][1]["message"] == "风机转速超限 50%"
    assert body["updated"][1]["site_name"] == "青岚光伏站"
    assert support.db_rows(small_db, "SELECT status FROM alarms WHERE id IN (1, 2, 4) ORDER BY id") == [
        ("acked",),
        ("acked",),
        ("open",),
    ]
    assert support.db_rows(small_db, "SELECT status, acked_at FROM alarms WHERE id = 3")[0] == (
        "acked",
        "2026-01-02T11:00:00Z",
    )


def test_batch_ack_sorts_outputs_and_deduplicates_ids(small_client):
    response = small_client.post("/api/alarms/ack", json={"ids": [2, 1, 1, 3, 999, 4]})
    assert response.status_code == 200
    body = response.json()
    assert [item["id"] for item in body["updated"]] == [1, 2, 4]
    assert body["updated_count"] == 3
    assert body["skipped_ids"] == [3]
    assert body["not_found_ids"] == [999]


def test_batch_ack_is_idempotent_on_repeat(small_client, small_db):
    first = small_client.post("/api/alarms/ack", json={"ids": [4, 8, 9]}).json()
    assert [item["id"] for item in first["updated"]] == [4, 8, 9]
    assert first["updated_count"] == 3
    second = small_client.post("/api/alarms/ack", json={"ids": [4, 8, 9]}).json()
    assert second["updated"] == []
    assert second["updated_count"] == 0
    assert second["skipped_ids"] == [4, 8, 9]
    assert second["not_found_ids"] == []
    assert support.db_rows(small_db, "SELECT status FROM alarms WHERE id IN (4, 8, 9) ORDER BY id") == [
        ("acked",),
        ("acked",),
        ("acked",),
    ]


def test_batch_ack_concurrent_requests_update_each_open_id_once(small_db):
    first = support.client_for(small_db)
    second = support.client_for(small_db)
    payload = {"ids": [4, 8, 11]}

    def call(client):
        return client.post("/api/alarms/ack", json=payload)

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(call, first)
        f2 = pool.submit(call, second)
        r1, r2 = f1.result(timeout=40), f2.result(timeout=40)

    assert r1.status_code == 200, r1.text
    assert r2.status_code == 200, r2.text
    b1, b2 = r1.json(), r2.json()
    updated1 = {item["id"] for item in b1["updated"]}
    updated2 = {item["id"] for item in b2["updated"]}
    assert updated1.isdisjoint(updated2)
    assert updated1 | updated2 == {4, 8, 11}
    assert set(b1["skipped_ids"]) | set(b2["skipped_ids"]) == {4, 8, 11}
    assert set(b1["skipped_ids"]).isdisjoint(updated1)
    assert set(b2["skipped_ids"]).isdisjoint(updated2)
    assert support.db_rows(small_db, "SELECT status FROM alarms WHERE id IN (4, 8, 11) ORDER BY id") == [
        ("acked",),
        ("acked",),
        ("acked",),
    ]


def test_batch_ack_validation_rejects_bad_payloads(small_client):
    assert small_client.post("/api/alarms/ack", json={"ids": []}).status_code == 422
    assert small_client.post("/api/alarms/ack", json={"ids": list(range(1, 102))}).status_code == 422
    assert small_client.post("/api/alarms/ack", json={"ids": ["abc"]}).status_code == 422
    assert small_client.post("/api/alarms/ack", json={}).status_code == 422
    assert small_client.post("/api/alarms/ack", json={"ids": "x"}).status_code == 422
    ok = small_client.post("/api/alarms/ack", json={"ids": [4]})
    assert ok.status_code == 200 and ok.json()["updated_count"] == 1


def test_batch_ack_scale_statement_and_row_budget(scale_template, tmp_path):
    scale_db = support.copy_db(scale_template, tmp_path / "scale-ack.sqlite3")
    client = support.client_for(scale_db)
    open_ids = support.scale_open_ids(30)
    non_open = [i for i in range(1, 2000) if i % 5 in (2, 3)][:10]
    missing = list(range(3001, 3011))
    ids = open_ids + non_open + missing
    assert len(ids) == 50 and len(set(ids)) == 50
    support.reset_metrics()
    response = client.post("/api/alarms/ack", json={"ids": ids})
    measured = support.metrics()
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["updated_count"] == 30
    assert [item["id"] for item in body["updated"]] == open_ids
    assert sorted(body["skipped_ids"]) == sorted(non_open)
    assert sorted(body["not_found_ids"]) == missing
    assert measured["statements"] <= 4, f"batch ack executed {measured['statements']} SQL statements (budget 4)"
    assert measured["rows"] <= 3 * len(ids) + 10, f"batch ack fetched {measured['rows']} rows (budget {3 * len(ids) + 10})"
    assert support.db_rows(scale_db, "SELECT COUNT(*) FROM alarms WHERE id IN (%s) AND status = 'acked'" % ",".join(map(str, open_ids)))[0][0] == 30
