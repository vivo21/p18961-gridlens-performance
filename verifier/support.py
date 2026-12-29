"""Independent verifier support layer.

This module deliberately owns everything the graded implementation does not:
  * its own DDL (mirrors the TASK.md schema contract);
  * its own deterministic fixture data and literal expectations;
  * a SQLite instrumentation layer that counts SQL statements executed and rows
    fetched by the application under test.

The instrumentation patches ``sqlite3.connect`` (and ``sqlite3.dbapi2.connect``)
BEFORE the application is imported.  SQLAlchemy's pysqlite dialect and plain
``sqlite3`` connections both flow through the counting connection/cursor.
Statements starting with PRAGMA / BEGIN / COMMIT / ROLLBACK / SAVEPOINT / RELEASE
are excluded from the statement count, and rows fetched by such statements are
excluded from the row count.
"""
from __future__ import annotations

import importlib
import os
import pathlib
import random
import shutil
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

EXCLUDED_PREFIXES = ("PRAGMA", "BEGIN", "COMMIT", "ROLLBACK", "SAVEPOINT", "RELEASE")

_METRICS = {"statements": 0, "rows": 0}


def reset_metrics() -> None:
    _METRICS["statements"] = 0
    _METRICS["rows"] = 0


def metrics() -> dict[str, int]:
    return dict(_METRICS)


def _first_word(sql: Any) -> str:
    text = str(sql).strip()
    if not text:
        return ""
    return text.split(None, 1)[0].upper()


class CountingCursor(sqlite3.Cursor):
    _ignore = False

    def execute(self, sql, *args):  # type: ignore[override]
        self._ignore = _first_word(sql) in EXCLUDED_PREFIXES
        if not self._ignore:
            _METRICS["statements"] += 1
        return super().execute(sql, *args)

    def executemany(self, sql, *args):  # type: ignore[override]
        self._ignore = _first_word(sql) in EXCLUDED_PREFIXES
        if not self._ignore:
            _METRICS["statements"] += 1
        return super().executemany(sql, *args)

    def fetchone(self):  # type: ignore[override]
        row = super().fetchone()
        if row is not None and not self._ignore:
            _METRICS["rows"] += 1
        return row

    def fetchmany(self, size=None):  # type: ignore[override]
        rows = super().fetchmany() if size is None else super().fetchmany(size)
        if not self._ignore:
            _METRICS["rows"] += len(rows)
        return rows

    def fetchall(self):  # type: ignore[override]
        rows = super().fetchall()
        if not self._ignore:
            _METRICS["rows"] += len(rows)
        return rows

    def __next__(self):  # type: ignore[override]
        row = super().__next__()
        if not self._ignore:
            _METRICS["rows"] += 1
        return row

    def __iter__(self):
        return self


class CountingConnection(sqlite3.Connection):
    def cursor(self, factory=None):  # type: ignore[override]
        return super().cursor(factory or CountingCursor)

    def execute(self, sql, *args):  # type: ignore[override]
        return self.cursor().execute(sql, *args)

    def executemany(self, sql, *args):  # type: ignore[override]
        return self.cursor().executemany(sql, *args)


def _install_instrumentation() -> None:
    if getattr(sqlite3, "_gridlens_instrumented", False):
        return
    original = sqlite3.connect

    def counting_connect(*args, **kwargs):
        kwargs.setdefault("factory", CountingConnection)
        return original(*args, **kwargs)

    sqlite3.connect = counting_connect  # type: ignore[assignment]
    try:
        import sqlite3.dbapi2 as dbapi2

        if dbapi2 is not sqlite3:
            dbapi2.connect = counting_connect  # type: ignore[assignment]
    except Exception:  # pragma: no cover - platform without dbapi2 alias
        pass
    sqlite3._gridlens_instrumented = True  # type: ignore[attr-defined]


_install_instrumentation()

os.environ["GRIDLENS_AUTOSEED"] = "0"

DDL: tuple[str, ...] = (
    """CREATE TABLE IF NOT EXISTS sites (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL,
        region TEXT NOT NULL,
        tz_offset_minutes INTEGER NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS devices (
        id INTEGER PRIMARY KEY,
        site_id INTEGER NOT NULL REFERENCES sites(id),
        serial TEXT NOT NULL UNIQUE,
        model TEXT NOT NULL,
        rated_kw INTEGER NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS readings (
        id INTEGER PRIMARY KEY,
        device_id INTEGER NOT NULL REFERENCES devices(id),
        ts TEXT NOT NULL,
        energy_wh INTEGER NOT NULL,
        power_w INTEGER NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS alarms (
        id INTEGER PRIMARY KEY,
        device_id INTEGER NOT NULL REFERENCES devices(id),
        severity TEXT NOT NULL CHECK (severity IN ('critical', 'warning', 'info')),
        code TEXT NOT NULL,
        message TEXT NOT NULL,
        status TEXT NOT NULL CHECK (status IN ('open', 'acked', 'resolved')),
        opened_at TEXT NOT NULL,
        acked_at TEXT)""",
)


def _connect(path: pathlib.Path) -> sqlite3.Connection:
    kwargs: dict[str, Any] = {"timeout": 20}
    if getattr(sqlite3, "_gridlens_instrumented", False):
        kwargs["factory"] = CountingConnection
    return sqlite3.connect(str(path), **kwargs)


def _create_schema(path: pathlib.Path) -> sqlite3.Connection:
    conn = _connect(path)
    for stmt in DDL:
        conn.execute(stmt)
    conn.commit()
    return conn


# --------------------------------------------------------------------------
# Small literal fixture.  Expectations for this fixture are written as plain
# literals inside the tests; they were derived by hand from the rows below.
# --------------------------------------------------------------------------
SMALL_SITES = [
    (1, "青岚光伏站", "华东", 480),
    (2, "赤沙光伏站", "西北", -300),
    (3, "雪松光伏站", "华北", 330),
    (4, "空场光伏站", "华南", 0),
]
SMALL_DEVICES = [
    (1, 1, "SN-0001", "GLX-10K", 10),
    (2, 1, "SN-0002", "GLX-5K", 5),
    (3, 2, "SN-0003", "GLX-15K", 15),
    (4, 3, "SN-0004", "GLX-10K", 10),
]
SMALL_READINGS = [
    (1, 1, "2026-01-01T15:59:00Z", 100, 700),
    (2, 1, "2026-01-01T16:01:00Z", 110, 710),
    (3, 1, "2026-01-02T04:00:00Z", 120, 720),
    (4, 1, "2026-01-02T04:00:00Z", 130, 730),
    (5, 1, "2026-01-05T16:00:00Z", 140, 740),
    (6, 2, "2026-01-01T15:59:00Z", 200, 800),
    (7, 2, "2026-01-02T15:59:00Z", 210, 810),
    (8, 2, "2026-01-02T16:01:00Z", 220, 820),
    (9, 2, "2026-01-05T16:00:00Z", 230, 830),
    (10, 3, "2026-01-02T04:59:00Z", 300, 900),
    (11, 3, "2026-01-02T05:01:00Z", 310, 910),
    (12, 3, "2026-01-04T05:00:00Z", 320, 920),
    (13, 1, "2026-01-05T16:00:00Z", 150, 750),
]
SMALL_ALARMS = [
    (1, 1, "critical", "E-101", "逆变器温度过高", "open", "2026-01-02T10:00:00Z", None),
    (2, 1, "warning", "E-102", "风机转速超限 50%", "open", "2026-01-02T10:00:00Z", None),
    (3, 2, "info", "E-103", "温度_传感器异常", "acked", "2026-01-02T09:00:00Z", "2026-01-02T11:00:00Z"),
    (4, 3, "critical", "E-104", "Inverter Overload 95%", "open", "2026-01-03T08:00:00Z", None),
    (5, 3, "warning", "E-105", "Fan_Belt\\Slip", "resolved", "2026-01-03T07:00:00Z", "2026-01-03T09:00:00Z"),
    (6, 1, "warning", "E-106", "组串电流不平衡", "acked", "2026-01-04T06:00:00Z", "2026-01-04T07:00:00Z"),
    (7, 2, "info", "E-107", "通信中断超过阈值", "resolved", "2026-01-04T05:00:00Z", "2026-01-04T07:00:00Z"),
    (8, 4, "critical", "E-108", "机柜\\回路 告警复现", "open", "2026-01-04T04:00:00Z", None),
    (9, 4, "warning", "E-109", "冷却泵负载超过 80%", "open", "2026-01-04T03:00:00Z", None),
    (10, 3, "critical", "E-110", "组串电流不平衡 100%", "acked", "2026-01-05T02:00:00Z", "2026-01-05T03:00:00Z"),
    (11, 2, "info", "E-111", "通信中断超过阈值", "open", "2026-01-05T01:00:00Z", None),
    (12, 1, "critical", "E-112", "逆变器温度过高", "resolved", "2026-01-01T12:00:00Z", "2026-01-01T13:00:00Z"),
]


def build_small_db(path: pathlib.Path) -> pathlib.Path:
    conn = _create_schema(path)
    conn.executemany("INSERT INTO sites (id, name, region, tz_offset_minutes) VALUES (?, ?, ?, ?)", SMALL_SITES)
    conn.executemany("INSERT INTO devices (id, site_id, serial, model, rated_kw) VALUES (?, ?, ?, ?, ?)", SMALL_DEVICES)
    conn.executemany("INSERT INTO readings (id, device_id, ts, energy_wh, power_w) VALUES (?, ?, ?, ?, ?)", SMALL_READINGS)
    conn.executemany(
        "INSERT INTO alarms (id, device_id, severity, code, message, status, opened_at, acked_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        SMALL_ALARMS,
    )
    conn.commit()
    conn.close()
    return path


# --------------------------------------------------------------------------
# Tie-break fixture: seven devices share the top energy value, one of them
# also owns an out-of-window reading with a huge value.
# --------------------------------------------------------------------------
TIE_DEVICE_ENERGY = {1: 500, 2: 600, 3: 600, 4: 600, 5: 600, 6: 600, 7: 600, 8: 0, 9: 400}


def build_tie_db(path: pathlib.Path) -> pathlib.Path:
    conn = _create_schema(path)
    conn.execute("INSERT INTO sites (id, name, region, tz_offset_minutes) VALUES (?, ?, ?, ?)", (1, "并列光伏站", "华东", 0))
    devices = [(i, 1, f"SN-90{i:02d}", "GLX-10K", 10) for i in range(1, 10)]
    conn.executemany("INSERT INTO devices (id, site_id, serial, model, rated_kw) VALUES (?, ?, ?, ?, ?)", devices)
    readings = []
    rid = 0
    for device_id, energy in TIE_DEVICE_ENERGY.items():
        rid += 1
        readings.append((rid, device_id, "2026-02-10T10:00:00Z", energy, 100 + device_id))
    # out-of-window reading with a huge value for device 1
    rid += 1
    readings.append((rid, 1, "2026-02-01T10:00:00Z", 99999, 5000))
    conn.executemany("INSERT INTO readings (id, device_id, ts, energy_wh, power_w) VALUES (?, ?, ?, ?, ?)", readings)
    conn.commit()
    conn.close()
    return path


# --------------------------------------------------------------------------
# Half-hour offset fixture: +330 and -330 minute sites with readings that
# straddle their local-day boundaries (18:29Z/18:30Z for +330, 05:29Z/05:30Z
# for -330).  A locale that discards the 30-minute component produces wrong
# windows, daily buckets and totals on this fixture.
# --------------------------------------------------------------------------
HALF_HOUR_SITES = [
    (1, "东岭光伏站", "华东", 330),
    (2, "西汐光伏站", "西北", -330),
]
HALF_HOUR_DEVICES = [
    (1, 1, "SN-3301", "GLX-10K", 10),
    (2, 2, "SN-3302", "GLX-10K", 10),
]
HALF_HOUR_READINGS = [
    (1, 1, "2026-01-01T18:29:00Z", 10, 100),
    (2, 1, "2026-01-01T18:30:00Z", 20, 110),
    (3, 1, "2026-01-02T18:29:00Z", 30, 120),
    (4, 1, "2026-01-02T18:30:00Z", 40, 130),
    (5, 2, "2026-01-01T05:29:00Z", 11, 200),
    (6, 2, "2026-01-01T05:30:00Z", 22, 210),
    (7, 2, "2026-01-02T05:29:00Z", 33, 220),
    (8, 2, "2026-01-02T05:30:00Z", 44, 230),
]


def build_half_hour_db(path: pathlib.Path) -> pathlib.Path:
    conn = _create_schema(path)
    conn.executemany("INSERT INTO sites (id, name, region, tz_offset_minutes) VALUES (?, ?, ?, ?)", HALF_HOUR_SITES)
    conn.executemany("INSERT INTO devices (id, site_id, serial, model, rated_kw) VALUES (?, ?, ?, ?, ?)", HALF_HOUR_DEVICES)
    conn.executemany("INSERT INTO readings (id, device_id, ts, energy_wh, power_w) VALUES (?, ?, ?, ?, ?)", HALF_HOUR_READINGS)
    conn.commit()
    conn.close()
    return path


# --------------------------------------------------------------------------
# Scale fixture: 24 sites, 192 devices, 138,240 readings, 3,000 alarms.
# --------------------------------------------------------------------------
SCALE_SITES = 24
SCALE_DEVICES_PER_SITE = 8
SCALE_DAYS = 30
SCALE_ALARMS = 3000
SCALE_START = datetime(2026, 3, 1, 0, 0, 0, tzinfo=timezone.utc)
SCALE_MESSAGES = [
    "逆变器温度过高",
    "风机转速超限 50%",
    "直流母线电压异常",
    "通信中断超过阈值",
    "绝缘阻抗偏低",
    "组串电流不平衡",
    "冷却泵负载超过 80%",
    "温度传感器_通道离线",
]


def _iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def build_scale_db(path: pathlib.Path) -> pathlib.Path:
    conn = _create_schema(path)
    offsets = [480, -300, 330, 0, 60, 540]
    sites = [(i, f"测试光伏站{i:02d}", ["华东", "华北", "华南", "西北"][i % 4], offsets[i % 6]) for i in range(1, SCALE_SITES + 1)]
    conn.executemany("INSERT INTO sites (id, name, region, tz_offset_minutes) VALUES (?, ?, ?, ?)", sites)

    rng = random.Random(18961)
    devices = []
    readings = []
    device_id = 0
    reading_id = 0
    for site in range(1, SCALE_SITES + 1):
        for d in range(1, SCALE_DEVICES_PER_SITE + 1):
            device_id += 1
            devices.append((device_id, site, f"SN-{site:02d}{d:02d}", "GLX-10K", 10))
            for hour in range(SCALE_DAYS * 24):
                reading_id += 1
                ts = SCALE_START + timedelta(hours=hour)
                energy = 100 + rng.randrange(0, 120)
                power = 500 + rng.randrange(0, 300)
                readings.append((reading_id, device_id, _iso(ts), energy, power))
    conn.executemany("INSERT INTO devices (id, site_id, serial, model, rated_kw) VALUES (?, ?, ?, ?, ?)", devices)
    conn.executemany("INSERT INTO readings (id, device_id, ts, energy_wh, power_w) VALUES (?, ?, ?, ?, ?)", readings)

    alarms = []
    for i in range(1, SCALE_ALARMS + 1):
        device = (i * 37) % device_id + 1
        if i % 9 == 0:
            severity = "critical"
        elif i % 3 == 0:
            severity = "warning"
        else:
            severity = "info"
        r = i % 5
        if r in (0, 1):
            status = "open"
        elif r in (2, 3):
            status = "acked"
        else:
            status = "resolved"
        opened = SCALE_START + timedelta(minutes=i * 14)
        acked_at = None if status == "open" else _iso(opened + timedelta(hours=1))
        alarms.append(
            (
                i,
                device,
                severity,
                f"E-{100 + i % 50}",
                SCALE_MESSAGES[i % len(SCALE_MESSAGES)],
                status,
                _iso(opened),
                acked_at,
            )
        )
    conn.executemany(
        "INSERT INTO alarms (id, device_id, severity, code, message, status, opened_at, acked_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        alarms,
    )
    conn.commit()
    conn.close()
    return path


def scale_open_ids(count: int) -> list[int]:
    """First ``count`` alarm ids whose generated status is 'open'."""
    ids: list[int] = []
    i = 1
    while len(ids) < count:
        if i % 5 in (0, 1):
            ids.append(i)
        i += 1
    return ids


# --------------------------------------------------------------------------
# Browser E2E fixture: one site, two devices, 45 alarms (3 pages at page_size 20)
# --------------------------------------------------------------------------
E2E_ALARMS = 45


def build_e2e_db(path: pathlib.Path) -> pathlib.Path:
    conn = _create_schema(path)
    conn.execute("INSERT INTO sites (id, name, region, tz_offset_minutes) VALUES (?, ?, ?, ?)", (1, "青岚光伏站", "华东", 480))
    conn.executemany(
        "INSERT INTO devices (id, site_id, serial, model, rated_kw) VALUES (?, ?, ?, ?, ?)",
        [(1, 1, "SN-0001", "GLX-10K", 10), (2, 1, "SN-0002", "GLX-5K", 5)],
    )
    alarms = []
    start = datetime(2026, 4, 1, 0, 0, 0, tzinfo=timezone.utc)
    for i in range(1, E2E_ALARMS + 1):
        device = 1 if i % 2 else 2
        severity = ["critical", "warning", "info"][i % 3]
        if i % 3 == 0:
            status = "open"
        elif i % 3 == 1:
            status = "acked"
        else:
            status = "resolved"
        if i % 5 == 0:
            message = "逆变器温度过高"
        elif i % 7 == 0:
            message = "风机转速超限"
        else:
            message = "组串电流不平衡"
        opened = start + timedelta(minutes=i)
        acked_at = None if status == "open" else _iso(opened + timedelta(hours=1))
        alarms.append((i, device, severity, f"E-{100 + i}", message, status, _iso(opened), acked_at))
    conn.executemany(
        "INSERT INTO alarms (id, device_id, severity, code, message, status, opened_at, acked_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        alarms,
    )
    conn.commit()
    conn.close()
    return path


# --------------------------------------------------------------------------
# Application helpers
# --------------------------------------------------------------------------
def load_create_app():
    module = importlib.import_module("app.main")
    return module.create_app


def make_app(db_path: pathlib.Path):
    create_app = load_create_app()
    app = create_app(str(db_path))
    reset_metrics()
    return app


def client_for(db_path: pathlib.Path):
    from fastapi.testclient import TestClient

    return TestClient(make_app(db_path))


def copy_db(template: pathlib.Path, target: pathlib.Path) -> pathlib.Path:
    shutil.copyfile(template, target)
    return target


def db_rows(db_path: pathlib.Path, sql: str, params: tuple = ()):
    conn = _connect(db_path)
    try:
        return conn.execute(sql, params).fetchall()
    finally:
        conn.close()
