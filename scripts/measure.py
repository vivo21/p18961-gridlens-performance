"""Measure SQL statements and rows fetched for every budgeted endpoint on the scale fixture.

Usage (repository root, after installing verifier/requirements.txt):
    .venv/Scripts/python.exe scripts/measure.py
Output lines are consumed by EVIDENCE.md; the script exits 0 even when budgets
are exceeded (it is a measurement tool, not the verifier).
"""
from __future__ import annotations

import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from verifier import support  # noqa: E402


def main() -> int:
    temp_dir = pathlib.Path(tempfile.mkdtemp(prefix="gridlens-measure-"))
    db_path = support.build_scale_db(temp_dir / "scale.sqlite3")
    client = support.client_for(db_path)

    def get(label: str, path: str, **params):
        support.reset_metrics()
        response = client.get(path, params=params)
        measured = support.metrics()
        print(f"{label} | GET {path} | status={response.status_code} | statements={measured['statements']} | rows={measured['rows']}")

    get("alarm-deep", "/api/alarms", page=50, page_size=50)
    get("alarms-default", "/api/alarms", page=1, page_size=20)
    get("alarms-status-open", "/api/alarms", status="open", page=1, page_size=20)
    get("alarms-combined", "/api/alarms", status="open", severity="critical", site_id=3, page=1, page_size=100)
    get("alarms-search", "/api/alarms", q="逆变器", page_size=20)
    get("dashboard-31d", "/api/sites/3/dashboard", days=31)
    get("sites", "/api/sites")

    ack_db = support.copy_db(db_path, temp_dir / "scale-ack.sqlite3")
    ack_client = support.client_for(ack_db)
    open_ids = support.scale_open_ids(30)
    non_open = [i for i in range(1, 2000) if i % 5 in (2, 3)][:10]
    missing = list(range(3001, 3011))
    ids = open_ids + non_open + missing
    support.reset_metrics()
    response = ack_client.post("/api/alarms/ack", json={"ids": ids})
    measured = support.metrics()
    print(f"ack-batch-50 | POST /api/alarms/ack (50 ids, 30 open) | status={response.status_code} | statements={measured['statements']} | rows={measured['rows']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
