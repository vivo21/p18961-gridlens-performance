"""Real-browser E2E checks over the built React bundle and a real FastAPI server."""
from __future__ import annotations

import re
from urllib.parse import parse_qs, urlparse

LATIN_WORD = re.compile(r"[A-Za-z]{4,}")


def _api(records):
    return [(method, url) for method, url in records if urlparse(url).path.startswith("/api/")]


def _list_gets(records):
    return [
        url
        for method, url in _api(records)
        if method == "GET" and urlparse(url).path == "/api/alarms"
    ]


def _detail_gets(records):
    return [
        url
        for method, url in _api(records)
        if method == "GET" and re.match(r"^/api/alarms/\d+$", urlparse(url).path)
    ]


def _open_console(page, base_url):
    page.goto(base_url + "/")
    page.wait_for_selector("table.alarms tbody tr")
    page.wait_for_timeout(400)


def test_e2e_initial_load_issues_one_site_and_one_list_request(e2e_server, page):
    records: list[tuple[str, str]] = []
    page.on("request", lambda request: records.append((request.method, request.url)))
    _open_console(page, e2e_server)
    page.wait_for_timeout(500)

    lists = _list_gets(records)
    assert len(lists) == 1, f"expected exactly one alarm list request on load, got {lists}"
    sites = [url for method, url in _api(records) if urlparse(url).path == "/api/sites"]
    assert len(sites) == 1, f"expected exactly one site request on load, got {sites}"
    assert _detail_gets(records) == [], "initial load must not fetch per-row alarm details"

    assert page.title() == "光伏运维告警中心"
    rows = page.locator("table.alarms tbody tr")
    assert rows.count() == 20
    first = rows.nth(0).inner_text()
    assert "45" in first and "逆变器温度过高" in first and "待确认" in first
    visible = page.locator("body").inner_text()
    assert LATIN_WORD.search(visible) is None, f"visible UI text leaked a Latin word: {LATIN_WORD.search(visible)}"


def test_e2e_search_debounce_sends_a_single_request_with_latest_query(e2e_server, page):
    _open_console(page, e2e_server)
    records: list[tuple[str, str]] = []
    page.on("request", lambda request: records.append((request.method, request.url)))

    search = page.get_by_label("搜索告警内容或设备序列号")
    search.click()
    search.press_sequentially("逆变器", delay=70)
    page.wait_for_timeout(1500)

    lists = _list_gets(records)
    assert len(lists) == 1, f"debounced search must issue exactly one list request, got {len(lists)}"
    query = parse_qs(urlparse(lists[0]).query)
    assert query.get("q") == ["逆变器"]
    assert query.get("page") == ["1"]
    rows = page.locator("table.alarms tbody tr")
    assert rows.count() == 9
    first = rows.nth(0).inner_text()
    assert "45" in first and "逆变器温度过高" in first
    assert "第 1 / 1 页" in page.locator("body").inner_text()


def test_e2e_pagination_requests_page_two_and_renders_it(e2e_server, page):
    _open_console(page, e2e_server)
    records: list[tuple[str, str]] = []
    page.on("request", lambda request: records.append((request.method, request.url)))

    next_button = page.get_by_role("button", name="下一页")
    assert next_button.is_enabled()
    next_button.click()
    page.wait_for_function("() => document.body.innerText.includes('第 2 / 3 页')")
    page.wait_for_timeout(300)

    lists = _list_gets(records)
    assert len(lists) == 1, f"paging must issue exactly one list request, got {len(lists)}"
    assert parse_qs(urlparse(lists[0]).query).get("page") == ["2"]
    rows = page.locator("table.alarms tbody tr")
    assert rows.count() == 20
    first = rows.nth(0).inner_text()
    assert "25" in first and "逆变器温度过高" in first
    assert page.get_by_role("button", name="上一页").is_enabled()
    assert page.get_by_role("button", name="下一页").is_enabled()


def test_e2e_batch_ack_sends_one_post_updates_rows_without_relisting(e2e_server, page):
    _open_console(page, e2e_server)
    records: list[tuple[str, str]] = []
    page.on("request", lambda request: records.append((request.method, request.url)))

    page.get_by_label("选择告警 45").check()
    page.get_by_label("选择告警 42").check()
    button = page.get_by_role("button", name="确认选中")
    assert button.is_enabled()
    button.click()
    page.wait_for_function("() => document.body.innerText.includes('已确认 2 条告警')")
    page.wait_for_timeout(600)

    batch_posts = [
        url
        for method, url in _api(records)
        if method == "POST" and urlparse(url).path == "/api/alarms/ack"
    ]
    single_posts = [
        url
        for method, url in _api(records)
        if method == "POST" and re.match(r"^/api/alarms/\d+/ack$", urlparse(url).path)
    ]
    assert len(batch_posts) == 1, f"batch ack must send one POST /api/alarms/ack, got {batch_posts}"
    assert single_posts == [], f"batch ack must not call per-row ack endpoints: {single_posts}"
    assert _list_gets(records) == [], "batch ack must update rows locally without re-fetching the list"
    assert _detail_gets(records) == []

    row = page.locator("tbody tr").filter(has=page.get_by_label("选择告警 45"))
    row_text = row.inner_text()
    assert "已确认" in row_text and "待确认" not in row_text
    assert not page.get_by_label("选择告警 45").is_checked()
    assert not page.get_by_label("选择告警 42").is_checked()


def test_e2e_empty_search_shows_empty_state(e2e_server, page):
    _open_console(page, e2e_server)
    search = page.get_by_label("搜索告警内容或设备序列号")
    search.fill("不存在的告警内容")
    page.get_by_text("暂无告警").wait_for()
    assert page.locator("table.alarms").count() == 0
    assert "第 1 / 1 页" in page.locator("body").inner_text()


def test_e2e_list_failure_shows_error_and_retry_recovers(e2e_server, page):
    attempts = {"count": 0}

    def handler(route):
        attempts["count"] += 1
        if attempts["count"] == 1:
            route.fulfill(status=500, content_type="application/json", body='{"detail":"boom"}')
        else:
            route.continue_()

    page.route(re.compile(r"/api/alarms\?.*$"), handler)
    page.goto(e2e_server + "/")
    page.get_by_text("加载失败").wait_for()
    page.get_by_role("button", name="重试").click()
    page.wait_for_selector("table.alarms tbody tr")
    page.wait_for_timeout(300)
    assert attempts["count"] >= 2
    assert page.locator("table.alarms tbody tr").count() == 20
    assert "加载失败" not in page.locator("body").inner_text()
