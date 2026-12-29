# EVIDENCE · 实测账本（p18961 / GridLens）

所有数字来自本仓库脚本在 2026-12-29 的实际运行；原始输出保存在 `evidence/`（本机绝对路径已脱敏为 `<repo>` / `<tmp>` / `<user>` / `node` / `pnpm`，其余行保持原样）。
运行环境见 `evidence/versions.txt`：Windows 11、Python 3.10.11（SQLite 3.40.1）、Node.js v24.12.0、pnpm 11.28.5、Edge 159.0.4402.78、
FastAPI 0.115.14、SQLAlchemy 2.0.41、Pydantic 2.11.7、Uvicorn 0.35.0、pytest 8.4.1、httpx 0.28.1、Playwright 1.51.0。

> 提交关系：判分器与代码树在 `194b4db`（本地 main）之后不再变化；最终 `review-p18961` HEAD 只追加/更新文档、证据、日志与 `MANIFEST.sha256`。
> 最终 HEAD 的完整 SHA 等于交付回执 `delivery.json` 的 `commit_sha`；七个变体分支的最终 SHA 见下表与 `docs/BRANCHES.md`。

## 1. 变体分支与完整判分矩阵

| 分支 | 最终 commit SHA | 后端 pytest | 前端 Vitest | 浏览器 E2E | 合计 | 原始输出 |
|---|---|---|---|---|---|---|
| `solution-ref` | `4207d23b273b518c9e07cfabd7324fac38680601` | 45 通过 / 0 失败 | 10 通过 / 0 失败 | 6 通过 / 0 失败 | 61 / 0 | `evidence/verifier-solution-ref.txt` |
| `alt-ref` | `f9aa454cf1c2863a89077c0a7f0d3e92e79b9b24` | 45 / 0 | 10 / 0 | 6 / 0 | 61 / 0 | `evidence/verifier-alt-ref.txt` |
| `evade-1` | `5881c96026c5f5dc9f35bd8a87c5735ff3ad03cb` | 41 / 4 | 10 / 0 | 6 / 0 | 57 / 4 | `evidence/verifier-evade-1.txt` |
| `evade-2` | `e371f2ed800774a236854409878ab4256c789b6c` | 42 / 3 | 10 / 0 | 6 / 0 | 58 / 3 | `evidence/verifier-evade-2.txt` |
| `evade-3` | `734ebc3d127d9f8e039d9363961ecacf678238a2` | 44 / 1 | 10 / 0 | 6 / 0 | 60 / 1 | `evidence/verifier-evade-3.txt` |
| `evade-4` | `b7e3b10656d41deae09a27dd35c86d7701666c80` | 45 / 0 | 8 / 2 | 5 / 1 | 58 / 3 | `evidence/verifier-evade-4.txt` |
| `evade-5` | `19d25b92d34fa11904beb1a1079d486fb32dc759` | 43 / 2 | 10 / 0 | 6 / 0 | 59 / 2 | `evidence/verifier-evade-5.txt` |
| 基线 `review-p18961`（代码树 `194b4db`） | 见交付回执 | 36 / 9 | 5 / 5 | 3 / 3 | 44 / 17 | `evidence/verifier-main.txt` |

每条命令均由 `verifier/run_verifier.py` 在该分支 checkout 上执行（`python verifier/run_verifier.py`，exit 0 仅当三套全过）。
`solution-ref` / `alt-ref` 摘要行：`45 passed, 1 warning`、`Tests 10 passed (10)`、`6 passed`、`RESULT: ALL SUITES PASSED`。

### 精确失败用例（规避样本为什么不合格）

- `evade-1`（告警列表一条 JOIN 取回全部匹配行再在 Python 汇总/切片）：4 项失败——
  `test_alarm_list_scale_default_page_budget`、`test_alarm_list_scale_deep_page_row_budget`、
  `test_alarm_list_scale_status_filter_budget_with_large_match_set`、`test_alarm_list_scale_search_q_budget`；
  前端与 E2E 全过。说明「语句数达标但取回行数超预算」被独立拦截。
- `evade-2`（看板按 UTC 日期分桶，忽略站点偏移）：3 项失败——
  `test_dashboard_site1_literal_default_window`、`test_dashboard_site1_days_one_window_is_latest_local_day_only`、
  `test_dashboard_negative_offset_local_day_boundary_literal`；前端与 E2E 全过。
- `evade-3`（批量确认内部逐 id 查询并更新）：1 项失败——`test_batch_ack_scale_statement_and_row_budget`；其余全过。
- `evade-4`（搜索每次按键立即请求、无过期响应保护）：组件测试 `search-debounce`（期望 1 次请求，实得 4 次）与
  `stale-response`（旧响应覆盖新结果，界面没有「贝塔告警」）失败；E2E `test_e2e_search_debounce_sends_a_single_request_with_latest_query`
  失败（`debounced search must issue exactly one list request, got 3`）；后端 45 与其余测试全过。
- `evade-5`（`LIKE` 未转义 `%`/`_`）：2 项失败——`test_alarm_list_q_treats_percent_underscore_backslash_as_literals` 与
  `test_alarm_list_combines_filters_and_scoped_summary`；前端与 E2E 全过。

基线（`main`）的 9 项后端失败：`test_batch_ack_concurrent_requests_update_each_open_id_once`、
`test_batch_ack_scale_statement_and_row_budget`、五条 `test_alarm_list_scale_*` 预算测试、
`test_dashboard_scale_statement_and_row_budget`、`test_sites_scale_statement_and_row_budget`；
前端 5 项失败：`initial-load`、`search-debounce`、`stale-response`、`batch-ack`（成功与失败两条）；
E2E 3 项失败：首屏请求数、搜索防抖、批量确认单请求（见 `evidence/verifier-main.txt`）。

## 2. SQL 语句与取行实测（`scripts/measure.py`，规模夹具 24 站 / 192 设备 / 138,240 读数 / 3,000 告警）

| 请求 | 预算（语句 / 取行） | solution-ref 实测 | alt-ref 实测 | 基线实测 | 原始输出 |
|---|---|---|---|---|---|
| `GET /api/sites` | ≤4 / ≤120 | 1 / 24 | 1 / 24 | 241 / 432 | `evidence/measure-*.txt` |
| `GET /api/sites/3/dashboard?days=31` | ≤8 / ≤200 | 5 / 40 | 5 / 40 | 11 / 5,772 | 同上 |
| `GET /api/alarms?page=1&page_size=20` | ≤5 / ≤30 | 3 / 24 | 3 / 24 | 6,001 / 9,000 | 同上 |
| `GET /api/alarms?page=50&page_size=50` | ≤5 / ≤60 | 3 / 54 | 3 / 54 | 6,001 / 9,000 | 同上 |
| `GET /api/alarms?status=open&page=1&page_size=20` | ≤5 / ≤30 | 3 / 24 | 3 / 24 | 6,001 / 9,000 | 同上 |
| `GET /api/alarms?status=open&severity=critical&site_id=3&page_size=100` | ≤5 / ≤110 | 3 / 8 | 3 / 8 | 6,001 / 9,000 | 同上 |
| `GET /api/alarms?q=逆变器&page_size=20` | ≤5 / ≤30 | 3 / 24 | 3 / 24 | 6,001 / 9,000 | 同上 |
| `POST /api/alarms/ack`（50 id，30 open） | ≤4 / ≤160 | 2 / 70 | 2 / 70 | 140 / 100 | 同上 |

原始输出示例（`evidence/measure-solution-ref.txt` 全文）：

```text
alarm-deep | GET /api/alarms | status=200 | statements=3 | rows=54
alarms-default | GET /api/alarms | status=200 | statements=3 | rows=24
alarms-status-open | GET /api/alarms | status=200 | statements=3 | rows=24
alarms-combined | GET /api/alarms | status=200 | statements=3 | rows=8
alarms-search | GET /api/alarms | status=200 | statements=3 | rows=24
dashboard-31d | GET /api/sites/3/dashboard | status=200 | statements=5 | rows=40
sites | GET /api/sites | status=200 | statements=1 | rows=24
ack-batch-50 | POST /api/alarms/ack (50 ids, 30 open) | status=200 | statements=2 | rows=70
```

## 3. 截图与 DOM 断言

`scripts/shoot.py` 在 solution-ref 最终提交 `4207d23b273b518c9e07cfabd7324fac38680601` 上启动真实 uvicorn + Edge 无头浏览器，
逐张执行 DOM/请求断言后截图并写入 `evidence/screenshots/manifest.json`：

- 11 张截图，`screenshot_count=11`、`distinct_sha256=11`，所有 `tap_expect_ok=true`，manifest 记录每张图的 caption、sha256、字节数、真实像素尺寸、视口与断言列表。
- 覆盖：主视图、搜索防抖（1 次请求、9 行）、状态筛选（15 行）、翻页第 2 页、勾选两行、批量确认成功（1 次 POST、无重拉、就地更新）、
  空态、错误态、重试恢复、末页边界（第 3/3 页 5 行、下一页禁用）、批量确认失败（提示失败、行与勾选保留）。
- 像素尺寸实测：1440×1141（列表整页）与 1440×900（短状态页），视口 1440×900；图像已逐张目视检查（主视图、批量确认成功、错误态、末页）。

## 4. 补丁检查

`git apply --check` 对以下补丁全部 exit 0（`evidence/patch-check.txt`）：

| 补丁 | 变更 |
|---|---|
| `solution/optimize.patch` | 4 files changed, 360 insertions(+), 217 deletions(-) |
| `alt/fix.patch` | 4 files changed, 499 insertions(+), 295 deletions(-) |
| `evidence/evasion/evade-1.patch` | 4 files changed, 347 insertions(+), 217 deletions(-) |
| `evidence/evasion/evade-2.patch` | 4 files changed, 360 insertions(+), 217 deletions(-) |
| `evidence/evasion/evade-3.patch` | 4 files changed, 356 insertions(+), 211 deletions(-) |
| `evidence/evasion/evade-4.patch` | 4 files changed, 334 insertions(+), 207 deletions(-) |
| `evidence/evasion/evade-5.patch` | 4 files changed, 361 insertions(+), 217 deletions(-) |

七个变体分支相对 `review-p18961` 的 `git diff --name-only` 均只含
`backend/app/db.py`、`backend/app/routes_alarms.py`、`backend/app/routes_sites.py`、`frontend/src/App.tsx`；
`git diff review-p18961 <branch> -- verifier` 为空（判分器七分支一致）。

## 5. 全新 clone 与独立复跑

从 GitHub **匿名 clone**（`GIT_TERMINAL_PROMPT=0`，默认分支 `review-p18961`）到空目录，实测 commit
`40179ca475b442744da7da8181eb29d360c9718b`（与最终 HEAD 仅差本节引用的新日志、`workspace-check.txt`、`MANIFEST.sha256` 与本段文档）：

- 直接执行 `run.ps1`（自建 `.venv`、安装 `verifier/requirements.txt`、`pnpm install --frozen-lockfile`、构建与三套判分）：exit 1，
  后端 `9 failed, 36 passed`、前端 `5 failed / 5 passed`、E2E `3 failed / 3 passed`（合计 44 通过 / 17 失败，符合基线预期）→
  `evidence/fresh-clone-main.txt`。
- `git apply --check solution/optimize.patch` exit 0、`git apply solution/optimize.patch` exit 0 → 同一 clone 上
  `python verifier/run_verifier.py` exit 0：`45 passed`、`Tests 10 passed (10)`、`6 passed`、`RESULT: ALL SUITES PASSED` →
  `evidence/fresh-clone-solution-patch.txt`。
- `git checkout -- .` 后用 `alt/fix.patch` 重复：`git apply --check` / `apply` 均 exit 0 → `45 passed`、`10 passed`、`6 passed`、
  `RESULT: ALL SUITES PASSED` → `evidence/fresh-clone-alt-patch.txt`。

干净 workspace 仓库 `vivo21/p18961-gridlens-workspace` 的 `workspace` 分支（commit `eef0b150d155586a0234d78b4d0d5a7e26479469`）
匿名 clone 后：`pnpm install --frozen-lockfile` exit 0、`pnpm test` 1 passed、`pnpm build` exit 0、
`pip install backend/requirements.txt` exit 0；`GRIDLENS_AUTOSEED=1` 启动 uvicorn 后 `/api/health` 返回 `{"status":"ok"}`、
`/api/sites` 16 站、`/api/alarms` `total=1200`、首页含标题且 `/` 返回 200 → `evidence/workspace-check.txt`。

最终交付 HEAD 上由任务执行方再跑一次 GitHub 匿名 clone 的基线与参考解复验，原始输出记录在任务交接 `selfcheck.md`。

## 6. 内容门禁与自述一致性

- `scripts/content_gate.py` 扫描全部 git 跟踪文件：对真实本机 ClawHunt API key 值做精确匹配、对常见令牌形态/私钥头/Bearer 做正则扫描、
  对本机路径/用户名与 ClawHunt 内容过滤禁词做扫描（禁词扫描跳过扫描器自身、列举报禁词模式的包测试与 `.patch` 差异文件）；结果写入
  `evidence/content-gate.txt`（期望 `content-gate=PASS`）。
- `scripts/make_manifest.py --check` 对 `MANIFEST.sha256` 的每条目重算 sha256；结果见 `evidence/manifest-check.txt`（期望 `bad=0`）。
- README 的 61 项判分账、版本号、分支数与 `evidence/verifier-*.txt` 的摘要行一致；截图 manifest 的 `app_commit` 与 solution-ref SHA 一致。
