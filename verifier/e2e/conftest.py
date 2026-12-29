"""Real-browser E2E fixtures: real uvicorn subprocess on a temp DB + Chromium/Edge."""
from __future__ import annotations

import os
import pathlib
import socket
import subprocess
import sys
import time
import urllib.request

import pytest

from verifier import support

ROOT = support.ROOT
DIST_INDEX = ROOT / "frontend" / "dist" / "index.html"

BROWSER_CANDIDATES = [
    os.environ.get("GRIDLENS_BROWSER", ""),
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    "/usr/bin/chromium",
    "/usr/bin/chromium-browser",
    "/usr/bin/google-chrome",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
]


def find_browser() -> str:
    for candidate in BROWSER_CANDIDATES:
        if candidate and pathlib.Path(candidate).exists():
            return candidate
    raise RuntimeError(
        "No Chromium/Edge executable found. Set GRIDLENS_BROWSER to a Chromium-based browser executable."
    )


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@pytest.fixture()
def e2e_server(tmp_path):
    if not DIST_INDEX.exists():
        pytest.fail("frontend/dist is missing: build the frontend before running E2E (pnpm run build)")
    db_path = support.build_e2e_db(tmp_path / "e2e.sqlite3")
    port = _free_port()
    env = os.environ.copy()
    env["GRIDLENS_DB"] = str(db_path)
    env["GRIDLENS_AUTOSEED"] = "0"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "app.main:create_app",
            "--factory",
            "--app-dir",
            str(ROOT / "backend"),
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--log-level",
            "warning",
        ],
        cwd=str(ROOT),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    base_url = f"http://127.0.0.1:{port}"
    deadline = time.time() + 40
    last_error = None
    while time.time() < deadline:
        if proc.poll() is not None:
            output = proc.stdout.read().decode("utf-8", "replace") if proc.stdout else ""
            pytest.fail(f"uvicorn exited early ({proc.returncode}): {output}")
        try:
            with urllib.request.urlopen(base_url + "/api/health", timeout=2) as response:
                if response.status == 200:
                    break
        except Exception as error:  # noqa: BLE001
            last_error = error
            time.sleep(0.2)
    else:
        proc.kill()
        pytest.fail(f"uvicorn did not become healthy: {last_error}")
    try:
        yield base_url
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
        if proc.stdout:
            proc.stdout.close()


@pytest.fixture()
def page(e2e_server):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=find_browser(), headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 900}, locale="zh-CN")
        page = context.new_page()
        page.set_default_timeout(15000)
        yield page
        context.close()
        browser.close()
