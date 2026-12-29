# EVIDENCE · 实测账本（p18961 / GridLens · 第 2 轮修复后）

所有数字来自本仓库脚本在 2026-12-29 第 1 轮审查后修复并重跑的实际结果；原始输出保存在 `evidence/`（本机绝对路径脱敏为 `<repo>` / `<tmp>` / `<user>` / `node` / `pnpm` / `<clone-aa56a0e>` / `<workspace-clone>`）。
运行环境见 `evidence/versions.txt`：Windows 11、Python 3.10.11（SQLite 3.40.1）、Node.js v24.12.0、pnpm 11.28.5、Edge 159.0.4402.78、
FastAPI 0.115.14、SQLAlchemy 2.0.41、Pydantic 2.11.7、Uvicorn 0.35.0、pytest 8.4.1、httpx 0.28.1、Playwright 1.51.0。

> 提交关系：第 2 轮判分器与应用代码定稿于本地 `main` 的 `828288c…`；其后的提交只涉及文档、证据、补丁、日志、截图 manifest 与 `MANIFEST.sha256`，不改动 `backend/app`、`frontend/src`、`verifier`、`frontend/__verifier__` 与依赖锁定文件。
> 最终 HEAD 的完整 SHA 等于交付回执 `delivery.json` 的 `commit_sha`；十个变体分支的最终 SHA 见下表与 `docs/BRANCHES.md`。
> 第 1 轮审查缺陷处置与修复前/后对照见 `FIXLOG.md` 与 `evidence/round2/`。

## 1. 变体分支与完整判分矩阵（70 项 = 51 后端 + 12 前端 + 7 E2E）

| 分支 | 最终 commit SHA | 后端 pytest | 前端 Vitest | 浏览器 E2E | 合计 | 原始输出 |
|---|---|---|---|---|---|---|
| `solution-ref` | `5fc3a7ca353dac6670b072bce9cb1ade1ef087fa` | 51 通过 / 0 失败 | 12 / 0 | 7 / 0 | 70 / 0 | `evidence/verifier-solution-ref.txt` |
| `alt-ref` | `0cfcb829cd2d3db5686da227a4cdde4132757e62` | 51 / 0 | 12 / 0 | 7 / 0 | 70 / 0 | `evidence/verifier-alt-ref.txt` |
| `ref-3-css-defaults` | `d7a571c8a444d3c23417dac8656cb9ac1832a9c7` | 51 / 0 | 12 / 0 | 7 / 0 | 70 / 0 | `evidence/verifier-ref-3-css-defaults.txt` |
| `evade-1` | `ea7cc95a4e584e6ef0b389bb9c1b85ca6b7e9b5a` | 47 / 4 | 12 / 0 | 7 / 0 | 66 / 4 | `evidence/verifier-evade-1.txt` |
| `evade-2` | `28da33bcdfbad732b1fb1d21fe0a640c71fdcac3` | 43 / 8 | 12 / 0 | 7 / 0 | 62 / 8 | `evidence/verifier-evade-2.txt` |
| `evade-3` | `2cc5bab58cd2f61dbb742f3cf8c69bb49d9d874d` | 50 / 1 | 12 / 0 | 7 / 0 | 69 / 1 | `evidence/verifier-evade-3.txt` |
| `evade-4` | `19ca86faef13c0e3e716b036d456ed48460ff2f1` | 51 / 0 | 10 / 2 | 6 / 1 | 67 / 3 | `evidence/verifier-evade-4.txt` |
| `evade-5` | `efd89816f3c664bce549f0f973e76b27b36d3018` | 49 / 2 | 12 / 0 | 7 / 0 | 68 / 2 | `evidence/verifier-evade-5.txt` |
| `evade-6-summary-not-updated` | `1d239439190489beedba3670d490f7460ca03464` | 51 / 0 | 9 / 3 | 6 / 1 | 66 / 4 | `evidence/verifier-evade-6-summary-not-updated.txt` |
| `evade-7-half-hour-discarded` | `3410839ff1966bf1df8a8d3ef8a8014aeb1dcef5` | 46 / 5 | 12 / 0 | 7 / 0 | 65 / 5 | `evidence/verifier-evade-7-half-hour-discarded.txt` |
| 基线 `review-p18961`（判分器/基线代码树 `828288c…`） | 见交付回执 | 42 / 9 | 7 / 5 | 4 / 3 | 53 / 17 | `evidence/verifier-main.txt` |

每条命令均由 `verifier/run_verifier.py` 在该分支 checkout 上执行（`python verifier/run_verifier.py`，exit 0 仅当三套全过）。
三套正确实现的摘要行：`51 passed, 1 warning`、`Tests 12 passed (12)`、`7 passed`、`RESULT: ALL SUITES PASSED`。
`ref-3-css-defaults` 相对 `solution-ref` 仅把表格 CSS 类名改为 `alarm-table`，并在 `frontend/src/api.ts` 省略等于默认值的 `page=1` / `page_size=20` 参数（第 1 轮审查 D1 的第三正确实现）。

### 精确失败用例（规避样本为什么不合格）

- `evade-1`（告警列表一条 JOIN 取回全部匹配行再在 Python 汇总/切片）：4 项失败——
  `test_alarm_list_scale_default_page_budget`、`test_alarm_list_scale_deep_page_row_budget`、
  `test_alarm_list_scale_status_filter_budget_with_large_match_set`、`test_alarm_list_scale_search_q_budget`；前端与 E2E 全过。
- `evade-2`（看板按 UTC 日期分桶，忽略站点偏移）：8 项失败——原有 3 项（`test_dashboard_site1_literal_default_window`、
  `test_dashboard_site1_days_one_window_is_latest_local_day_only`、`test_dashboard_negative_full_hour_offset_days_two_literal`）
  + 新增半小时夹具 5 项（`test_half_hour_positive_offset_dashboard_days_two_literal`、`_days_one_literal`、
  `test_half_hour_negative_offset_dashboard_days_two_literal`、`_days_three_cross_year_literal`、`_days_one_literal`）；前端与 E2E 全过。
- `evade-3`（批量确认内部逐 id 查询并更新）：1 项失败——`test_batch_ack_scale_statement_and_row_budget`；其余全过。
- `evade-4`（搜索每次按键立即请求、无过期响应保护）：组件 `search-debounce`（期望 1 次请求，实得 4 次）与
  `stale-response`（旧响应覆盖新结果）失败；E2E `test_e2e_search_debounce_sends_a_single_request_with_latest_query` 失败
  （`got 3`）；后端 51 与其余前端/E2E 全过。
- `evade-5`（`LIKE` 未转义 `%`/`_`）：2 项失败——`test_alarm_list_q_treats_percent_underscore_backslash_as_literals` 与
  `test_alarm_list_combines_filters_and_scoped_summary`；前端与 E2E 全过。
- `evade-6-summary-not-updated`（列表响应 `summary` 不进入界面）：4 项失败——组件 `initial-load`（首屏汇总 1/1/0）与
  `summary-values` 2 项（`三个汇总数值分别显示列表响应 summary 的 open / acked / resolved`、`筛选变化后用新响应的 summary 更新汇总区`），
  以及 E2E `test_e2e_summary_counts_follow_response_summary_and_ignore_status_filter`；后端 51 通过。
- `evade-7-half-hour-discarded`（`int(offset_minutes/60)*60` 丢弃 30 分钟分量）：5 项失败——`test_half_hour_positive_offset_dashboard_days_two_literal`、
  `_days_one_literal`、`test_half_hour_negative_offset_dashboard_days_two_literal`、`_days_three_cross_year_literal`、`_days_one_literal`
  （仅站点列表最新功率测试通过，因为最新功率不按日期分桶）；前端与 E2E 全过。

基线（`main`，828288c）的失败：
后端 9 项：`test_batch_ack_concurrent_requests_update_each_open_id_once`、`test_batch_ack_scale_statement_and_row_budget`、
五条 `test_alarm_list_scale_*` 预算测试、`test_dashboard_scale_statement_and_row_budget`、`test_sites_scale_statement_and_row_budget`；
前端 5 项：`initial-load`、`search-debounce`、`stale-response`、`batch-ack`（成功与失败两条）；
E2E 3 项：首屏请求数、搜索防抖、批量确认单请求。

### 分支差异范围（第 1 轮审查 D5 更正）

十个变体分支是代码快照，不是完整题包副本：每个分支相对 `review-p18961` 修改自己的应用文件（4 个；`ref-3-css-defaults` 含 `frontend/src/api.ts` 共 5 个），
`verifier/`、`frontend/__verifier__/`、`TASK.md`、`README.md`、`FIXLOG.md`、`docs/AC-MAP.md`、`docs/VERIFIER-DESIGN.md` 与 review 分支逐字节一致；
`SELF-CHECK.md`、`solution/`、`alt/`、`ref3/`、`evidence/` 只存在于 `review-p18961`，变体上的 `EVIDENCE.md` 与 `docs/BRANCHES.md` 是指针说明，
`MANIFEST.sha256` 按各自树重算。`evidence/round2/branch-diff-names.txt` 记录每个分支实际的 `git diff --name-only review-p18961 <branch>` 输出。

## 2. 第 1 轮审查缺陷的修复前/后实测（`evidence/round2/`）

| 实验（旧判分器 @ `aa56a0e` 临时 clone） | 旧判分器结果 | 新判分器结果 |
|---|---|---|
| D1：仅在 ref3 改表格 CSS 类名并省略默认分页参数 | 后端 45 通过；前端 **3 failed / 7 passed**（`expected null to be '1'`）；E2E **6 failed**（等待 `table.alarms tbody tr` 超时）；exit 1 → `evidence/round2/before-D1-ref3-old-verifier.txt` | `ref-3-css-defaults` 70/70 → `evidence/verifier-ref-3-css-defaults.txt` |
| D2：删除 `setSummary(data.summary)` 的错误实现 | 旧判分器 **45 passed + Tests 10 passed (10) + 6 passed，ALL SUITES PASSED，exit 0** → `evidence/round2/before-D2-summary-removed-old-verifier.txt` | `evade-6-summary-not-updated` 失败 4 项，exit 1 → `evidence/verifier-evade-6-summary-not-updated.txt` |
| D3：`(offset // 60) * 60` 丢弃半小时分量（本次反例用 `int(offset/60)*60`） | 旧判分器 **45 passed + 10 passed + 6 passed，ALL SUITES PASSED，exit 0** → `evidence/round2/before-D3-halfhour-discarded-old-verifier.txt` | `evade-7-half-hour-discarded` 5 项时区失败，exit 1 → `evidence/verifier-evade-7-half-hour-discarded.txt` |

## 3. SQL 语句与取行实测（`scripts/measure.py`，规模夹具 24 站 / 192 设备 / 138,240 读数 / 3,000 告警）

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

## 4. 截图与 DOM 断言

`scripts/shoot.py` 在 solution-ref 最终提交 `5fc3a7ca353dac6670b072bce9cb1ade1ef087fa` 上启动真实 uvicorn + Edge 无头浏览器，
逐张执行 DOM/请求断言后截图并写入 `evidence/screenshots/manifest.json`：

- 11 张截图，`screenshot_count=11`、`distinct_sha256=11`，所有 `tap_expect_ok=true`，manifest 记录每张图的 caption、sha256、字节数、真实像素尺寸、视口与断言列表；`app_commit=5fc3a7ca353dac6670b072bce9cb1ade1ef087fa`。
- 覆盖：主视图、搜索防抖（1 次请求、9 行）、状态筛选（15 行）、翻页第 2 页、勾选两行、批量确认成功（1 次 POST、无重拉、就地更新）、
  空态、错误态、重试恢复、末页边界（第 3/3 页 5 行、下一页禁用）、批量确认失败（提示失败、行与勾选保留）。
- 截图为 solution-ref 参考实现界面（含汇总区数值 15/15/15 与确认后 13/17/15），脚本断言在每张图拍摄前执行，失败即 exit 1（本次 exit 0）。
- 第 1 轮审查已目视抽查 01/06 与截图 sha256/bytes 一致；本轮界面与断言未变（App 代码与截图脚本未改，仅重跑使 manifest 的 `app_commit` 对齐新 solution-ref SHA）。

## 5. 补丁检查

`git apply --check` 对以下补丁全部 exit 0（`evidence/patch-check.txt`）：

| 补丁 | 变更 |
|---|---|
| `solution/optimize.patch` | 4 files changed, 360 insertions(+), 217 deletions(-) |
| `alt/fix.patch` | 4 files changed, 499 insertions(+), 295 deletions(-) |
| `ref3/optimize.patch` | 5 files changed, 364 insertions(+), 220 deletions(-) |
| `evidence/evasion/evade-1.patch` | 4 files changed, 347 insertions(+), 217 deletions(-) |
| `evidence/evasion/evade-2.patch` | 4 files changed, 360 insertions(+), 217 deletions(-) |
| `evidence/evasion/evade-3.patch` | 4 files changed, 356 insertions(+), 211 deletions(-) |
| `evidence/evasion/evade-4.patch` | 4 files changed, 334 insertions(+), 207 deletions(-) |
| `evidence/evasion/evade-5.patch` | 4 files changed, 361 insertions(+), 217 deletions(-) |
| `evidence/evasion/evade-6.patch` | 4 files changed, 360 insertions(+), 218 deletions(-) |
| `evidence/evasion/evade-7.patch` | 4 files changed, 362 insertions(+), 217 deletions(-) |

## 6. 全新 clone 与独立复跑

在 `review-p18961` 的 commit `3c44ec41c48cdde25618f500b6bbf67eb3166243`（应用代码、判分器、测试与依赖与最终 HEAD 完全相同；其后的提交只更新文档、证据、截图 manifest 与 `MANIFEST.sha256`）上从 GitHub 匿名 clone 到空目录（`GIT_TERMINAL_PROMPT=0`），新建 venv 与 pnpm 依赖后：
基线按预期 53 通过 / 17 失败；依次 `git apply` `solution/optimize.patch`、`alt/fix.patch`、`ref3/optimize.patch` 后均为 70/70、exit 0。
原始输出见 `evidence/fresh-clone-main.txt`、`evidence/fresh-clone-solution-patch.txt`、`evidence/fresh-clone-alt-patch.txt`、`evidence/fresh-clone-ref3-patch.txt`；
每个文件首行记录 clone commit `3c44ec4…`，最终 HEAD 上由执行方在任务交接 `selfcheck.md` 中再次复跑基线/参考解并给出原始输出。

干净 workspace 仓库 `vivo21/p18961-gridlens-workspace` 的 `workspace` 分支（commit `c773ab53f2be3b3ada2336d052f34bceda5cf182`，单提交）匿名 clone 后：
`pnpm install --frozen-lockfile` exit 0、`pnpm test` `Tests 1 passed (1)`、`pnpm build` exit 0、`backend/requirements.txt` 安装 exit 0；
`GRIDLENS_AUTOSEED=1` 启动 uvicorn 后 `/api/health` 返回 `{"status":"ok"}`、`/api/sites` 16 站、`/api/alarms` `total=1200`、首页含标题且 `/` 返回 200 →
`evidence/workspace-check.txt`。workspace 的 TASK.md/README.md 已同步第 2 轮契约澄清（汇总区可访问名称与顺序、默认分页参数可省略、表格语义、70 项计数），应用代码与基线一致。

## 7. 内容门禁与自述一致性

- `scripts/content_gate.py` 扫描全部 git 跟踪文件：对真实本机 ClawHunt API key 值做精确匹配、对常见令牌形态/私钥头/Bearer 做正则扫描、
  对本机路径/用户名与 ClawHunt 内容过滤禁词做扫描（禁词扫描跳过扫描器自身、列举报禁词模式的包测试与 `.patch` 差异文件）；结果写入 `evidence/content-gate.txt`（`content-gate=PASS`）。
- `scripts/make_manifest.py --check` 对 `MANIFEST.sha256` 的每条目重算 sha256；结果见 `evidence/manifest-check.txt`（`bad=0`）。
- README 的 70 项判分账、版本号与 `evidence/verifier-*.txt` 的摘要行一致；截图 manifest 的 `app_commit` 与 solution-ref 最终 SHA 一致；
  变体差异按 `evidence/round2/branch-diff-names.txt` 的实测描述。
