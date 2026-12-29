"""Package-level checks: task document, source/licence statements, clean startup."""
from __future__ import annotations

from verifier import support

ROOT = support.ROOT


def test_task_document_covers_required_sections():
    text = (ROOT / "TASK.md").read_text(encoding="utf-8")
    assert len(text) > 3000
    for heading in ("数据模型", "接口契约", "性能预算", "前端交互契约", "验收方式"):
        assert heading in text, f"TASK.md is missing section {heading}"


def test_source_and_licence_documents_exist():
    sources = (ROOT / "SOURCES.md").read_text(encoding="utf-8")
    assert "合成" in sources and "MIT" in sources
    licence = (ROOT / "LICENSE").read_text(encoding="utf-8")
    assert licence.startswith("MIT License")
    notices = (ROOT / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
    assert "React" in notices and "FastAPI" in notices


def test_application_starts_on_an_empty_database_without_preinstalled_state(tmp_path):
    db_path = tmp_path / "fresh" / "gridlens.sqlite3"
    client = support.client_for(db_path)
    health = client.get("/api/health")
    assert health.status_code == 200 and health.json() == {"status": "ok"}
    sites = client.get("/api/sites")
    assert sites.status_code == 200 and sites.json() == []
    alarms = client.get("/api/alarms")
    assert alarms.status_code == 200
    assert alarms.json() == {
        "items": [],
        "page": 1,
        "page_size": 20,
        "total": 0,
        "total_pages": 0,
        "summary": {"open": 0, "acked": 0, "resolved": 0},
    }
    assert db_path.exists()


def test_demo_seed_is_deterministic_and_contains_no_real_identifiers():
    from app import db
    from app.seed import generate_demo

    first = generate_demo()
    second = generate_demo()
    assert first == second
    assert len(first["sites"]) == 16
    assert len(first["devices"]) == 96
    assert len(first["readings"]) == 16 * 6 * 30 * 24
    assert len(first["alarms"]) == 1200
    joined = repr(first)
    for forbidden in ("@", "gmail", "password", "secret", "token", "http://", "https://", "192.168", "10.0.", "C:\\Users", "D:\\ClawHunt"):
        assert forbidden not in joined
    import re

    assert not re.search(r"\b1[3-9]\d{9}\b", joined)
