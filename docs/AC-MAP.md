# AC 映射（第 2 轮 · 修复后）

## 一、平台验收标准（problem 18961 acceptance_criteria 原文）→ 交付证据

| # | AC 原文 | 交付项 | 证据位置 | 状态 |
|---|---|---|---|---|
| 1 | 一道完整的「FastAPI + React·性能优化」题：任务说明、初始 workspace、参考解、verifier 齐全。 | 题面 TASK.md；初始 workspace（独立干净仓库 `vivo21/p18961-gridlens-workspace` 的 `workspace` 分支，以及 review 分支中的基线代码）；三套正确实现 solution-ref / alt-ref / ref-3-css-defaults；verifier 70 项 | `TASK.md`、`backend/`、`frontend/`、`verifier/`、`solution/optimize.patch`、`alt/fix.patch`、`ref3/optimize.patch`、`EVIDENCE.md`、`docs/BRANCHES.md` | 已交付 |
| 2 | 环境能独立启动并稳定复现。 | 无预装数据库/服务：临时 SQLite 夹具 + uvicorn 子进程 + 随机端口；依赖锁定；`run.ps1`/`run.sh`/`verifier/run_verifier.py` 一键入口；全新 clone 复跑记录 | `run.ps1`、`run.sh`、`verifier/run_verifier.py`、`verifier/support.py`、`evidence/versions.txt`、`evidence/fresh-clone-*.txt`、`evidence/round2/*` | 已实测 |
| 3 | verifier 由工程师独立设计复核，覆盖功能与回归，含正确性检查，适用时含性能/交互。 | 独立判分器：自有 DDL/夹具/字面 oracle/插桩；后端 51 项、前端组件 12 项、浏览器 E2E 7 项；性能预算 B1–B4、汇总数值、±330 分钟偏移、语义选择器与默认参数等价。**人工边界**：第 1 轮审查指出原人工确认说明为空（D4）；该确认已被工作台因审查未通过置为失效（`human-review-confirmation.json` confirmed=false, invalidatedAt=2026-12-29T13:15:13.656Z）。已更新任务交接 `human-review.json`（mode=human，绑定本轮新 commit）与 `human-review.md`，要求外部工程师完成实质复核并写明身份/范围/命令输出/问题/结论或附平台书面澄清；未获新确认前不声称 AC3 已满足 | `docs/VERIFIER-DESIGN.md`、`verifier/`、`FIXLOG.md`、`evidence/verifier-*.txt`、`evidence/round2/*`、任务交接 `human-review.json`/`human-review.md` | 技术部分已实测；**外部工程师实质复核待新的人工确认** |
| 4 | 不完整实现与规避测试不通过；不同正确实现均通过。 | 三套不同正确实现（SQLAlchemy 聚合 + AbortController；原生 SQL + useReducer/序号守卫；不同表格 CSS 类名 + 省略默认分页参数）均 70/70；七个定向规避各自失败：evade-1 4 项、evade-2 8 项、evade-3 1 项、evade-4 3 项、evade-5 2 项、evade-6 4 项（汇总漏更新）、evade-7 5 项（丢弃半小时偏移）；基线 53/17 | `evidence/verifier-ref-3-css-defaults.txt`、`evidence/verifier-solution-ref.txt`、`evidence/verifier-alt-ref.txt`、`evidence/verifier-evade-1..7*.txt`、`EVIDENCE.md`、`docs/BRANCHES.md`、`FIXLOG.md` | 已实测 |
| 5 | 附来源与授权说明。 | 原创声明、合成数据声明、授权范围（MIT，覆盖 AI 训练与评测、允许改写加工）、第三方依赖许可证表；内容门禁扫描 0 命中 | `SOURCES.md`、`LICENSE`、`THIRD_PARTY_NOTICES.md`、`evidence/content-gate.txt` | 已交付 |

## 二、平台描述中的【每题须含】与合规要求 → 交付项

| 要求（description 原文要点） | 交付项 | 证据 |
|---|---|---|
| 真实开发场景全栈任务/用户轨迹（性能优化）；技术栈 FastAPI + React；专家难度 | GridLens 光伏运维告警台：N+1、全表加载、Python 聚合、逐行补查、无防抖、过期响应竞争、逐条确认、并发重复确认 | `TASK.md` §1、§4、§5、§6 |
| 任务说明 | TASK.md：背景、数据模型、接口契约、性能预算、前端交互契约（含汇总区可访问名称与默认分页参数约定）、验收方式 | `TASK.md` |
| 初始 workspace（保留模块关系/依赖/业务数据/必要服务） | 基线 FastAPI + SQLAlchemy + SQLite 与 React + Vite 项目；演示库 2.65 MB（16 站/96 设备/69,120 读数/1,200 告警）；种子脚本固定种子 18961；无需外部服务 | `backend/`、`frontend/`、`data/gridlens_demo.sqlite3`、`scripts/seed_demo.py`、独立 workspace 仓库 |
| 参考解 | 三套不同实现：`solution-ref`、`alt-ref`、`ref-3-css-defaults` 及对应补丁 | `solution/optimize.patch`、`alt/fix.patch`、`ref3/optimize.patch`、`evidence/verifier-*.txt` |
| 验收标准或 verifier | 70 项 verifier（51 + 12 + 7），含正确性、回归、性能与交互 | `verifier/`、`docs/VERIFIER-DESIGN.md`、`EVIDENCE.md`、`FIXLOG.md` |
| 来源可追溯、授权覆盖 AI 训练与评测并允许改写加工 | 全原创；MIT；git 历史完整；参考解与规避 diff 可复现 | `SOURCES.md`、`LICENSE`、`docs/BRANCHES.md` |
| 不含真实生产数据、有效凭证、个人隐私、无权第三方内容 | 全部合成数据；内容门禁对精确 key、令牌形态、本机路径、禁词扫描 0 命中 | `SOURCES.md` §2、`scripts/content_gate.py`、`evidence/content-gate.txt` |
| 开源或购买素材须附来源与许可证 | 仅通过包管理器依赖开源库，不复制源码；直接依赖及许可证列表 | `THIRD_PARTY_NOTICES.md`、`frontend/pnpm-lock.yaml` |

## 三、内部 AC（TASK.md 条款）→ verifier 用例

| 内部 AC | 条款要点 | verifier 正例 | 能拦截的反例/规避 |
|---|---|---|---|
| I1 | 站点列表聚合语义与 B1 | `test_sites_literal_small_fixture`、`test_sites_latest_power_uses_ts_then_id_tie_break`、`test_sites_empty_database_returns_empty_list`、`test_sites_scale_open_alarm_counts_match_independent_oracle`、`test_sites_scale_statement_and_row_budget`、`test_half_hour_fixture_site_list_latest_power_literal` | 基线（241 条语句）失败；错误并列/漏站点会被字面或 oracle 拦截 |
| I2 | 看板本地日窗口、top5、计数与 B2；整小时与半小时偏移 | `test_dashboard_site1_literal_default_window`、`test_dashboard_site1_days_one_window_is_latest_local_day_only`、`test_dashboard_negative_offset_local_day_boundary_literal`、`test_dashboard_negative_full_hour_offset_days_two_literal`、`test_dashboard_site_without_readings_returns_empty_window`、`test_dashboard_site_without_devices_returns_empty_counts`、`test_dashboard_unknown_site_returns_404`、`test_dashboard_rejects_out_of_range_and_non_integer_days`、`test_dashboard_top_devices_five_limit_and_id_tie_break`、`test_dashboard_scale_totals_match_independent_python_oracle`、`test_dashboard_scale_statement_and_row_budget`；`test_timezone_offsets.py` 6 项（+330/-330 的 window/daily/top 与 days=1/2/3、跨 2025-12-31） | evade-2（UTC 分桶）8 项失败（含 5 项半小时夹具）；evade-7（丢弃半小时）5 项失败；基线预算失败；并列、空站、404/422 均有断言 |
| I3 | 告警列表筛选/排序/分页/`q` 字面搜索/summary 与 B3 | `test_alarm_list_default_sort_and_literal_enrichment`、`test_alarm_list_pagination_literal_pages`、`test_alarm_list_status_filter_keeps_unfiltered_summary`、`test_alarm_list_severity_filter_literal`、`test_alarm_list_site_filter_and_unknown_site_literal`、`test_alarm_list_q_treats_percent_underscore_backslash_as_literals`、`test_alarm_list_q_is_ascii_case_insensitive_and_matches_serial`、`test_alarm_list_combines_filters_and_scoped_summary`、`test_alarm_list_empty_result_shape`、`test_alarm_list_rejects_out_of_range_and_invalid_enum_parameters`、`test_alarm_detail_endpoint_returns_enriched_item_literal`、`test_alarm_list_scale_default_page_budget`、`test_alarm_list_scale_deep_page_row_budget`、`test_alarm_list_scale_combined_filter_budget_and_oracle`、`test_alarm_list_scale_status_filter_budget_with_large_match_set`、`test_alarm_list_scale_search_q_budget`、`test_alarm_list_scale_page_beyond_last_returns_empty` | evade-1（全量取回 Python 切片）4 项失败；evade-5（未转义 LIKE）2 项失败；基线 5 项预算失败 |
| I4 | 单条确认与批量确认语义、幂等、并发与 B4 | `test_single_ack_open_alarm_sets_acked_at_and_persists`、`test_single_ack_rejects_non_open_and_missing`、`test_batch_ack_partitions_updated_skipped_not_found`、`test_batch_ack_sorts_outputs_and_deduplicates_ids`、`test_batch_ack_is_idempotent_on_repeat`、`test_batch_ack_concurrent_requests_update_each_open_id_once`、`test_batch_ack_validation_rejects_bad_payloads`、`test_batch_ack_scale_statement_and_row_budget` | evade-3（逐 id）预算失败；基线并发重复确认与预算失败 |
| I5 | 前端首屏/防抖/过期响应/筛选分页/批量确认/状态/中文文案/汇总数值 | `initial-load`、`search-debounce`、`stale-response`、`filters-pagination`、`summary-values`（2 项：响应的 7/3/5 与筛选后的 1/4/5 必须显示在「告警汇总」区域）、`batch-ack`（2 项）、`states`（3 项）、`copy-labels` 共 12 项；E2E 7 项（含 `test_e2e_summary_counts_follow_response_summary_and_ignore_status_filter`） | evade-4（无防抖/无过期保护）组件 2 项 + E2E 1 项失败；evade-6（汇总不更新）组件 3 项 + E2E 1 项失败；基线组件 5 项 + E2E 3 项失败；`ref-3-css-defaults`（仅改 CSS 类名/省略默认参数）全部通过 |
| I6 | 空库独立启动、包完整性、可复现 | `test_application_starts_on_an_empty_database_without_preinstalled_state`、`test_demo_seed_is_deterministic_and_contains_no_real_identifiers`、`test_task_document_covers_required_sections`、`test_source_and_licence_documents_exist` | 缺失 TASK 必需章节、缺失 SOURCES/LICENSE/NOTICES、演示数据非确定或含真实标识符时失败 |

## 四、第 1 轮审查缺陷 → 回归证据

`FIXLOG.md` 记录 D1–D7 的修改与修复前/后原始输出；`evidence/round2/` 保存旧判分器（`aa56a0e` 临时 clone）对 ref3（误杀）与 evade-6/evade-7（放水）的实测，以及新判分器的对应输出。
