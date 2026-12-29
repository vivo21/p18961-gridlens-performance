# SELF-CHECK · 题包仓库自查（执行方 · 第 2 轮）

> 本文件是 `review-p18961` 分支上的仓库级自查摘要。逐条命令、原始输出、版本号、最终 commit SHA 与第 1 轮审查缺陷处置见任务交接 `selfcheck.md` 与 `FIXLOG.md`。

## 1. 内容与规格

- 平台 AC1–5 逐条映射：`docs/AC-MAP.md`。修复后判分 70 项（后端 51 + 前端 12 + E2E 7）。
- TASK.md 的每个名词均有实现契约与对应测试：最新读数、本地日（含 +330/-330 半小时偏移）、窗口锚定最新读数、top5 并列、`q` 字面/大小写不敏感/serial、summary 忽略 status、汇总区可访问名称与数值、默认分页参数可省略、批量确认分区与并发唯一性、300ms 防抖、过期响应、表格语义与可访问名称、中文标签。
- 边界覆盖：空库/空结果/空站点/无读数设备/无设备站点、`days` 1..31 与 0/32/非整数、`page` 0/-1、`page_size` 0/101、非法枚举、`%`/`_`/`\` 字面搜索、中文消息、同时间戳并列（`id DESC`）、`(ts,id)` 最新读数并列、top5 并列、重复 id、并发确认、重复确认、404/409/422、+330/-330 跨本地日与跨年。
- 文案语言：题面中文 → 界面全部中文标签与可访问名称；组件与 E2E 断言可见文本不含 `[A-Za-z]{4,}`，不回显原始英文枚举。
- 数据全部合成（固定种子 18961 / 字面夹具），无真实个人或企业标识。

## 2. 交付物逐项对照（TASK.md【每题须含】与 AC）

| # | 工单原文要点 | 证据 | 状态 |
|---|---|---|---|
| 1 | 任务说明 | `TASK.md`（背景、运行、数据模型、接口契约、性能预算、前端交互契约、验收方式、本地自测、交付要求） | 有 |
| 2 | 初始 workspace（保留模块关系/依赖/业务数据/必要服务） | 干净仓库 `vivo21/p18961-gridlens-workspace` @ `workspace` 分支；review 分支基线 `backend/`、`frontend/`、`data/gridlens_demo.sqlite3`（2.65 MB，16 站/96 设备/69,120 读数/1,200 告警）、`scripts/seed_demo.py` | 有 |
| 3 | 参考解 | `solution-ref`、`alt-ref`、`ref-3-css-defaults` 三套；补丁 `solution/optimize.patch`、`alt/fix.patch`、`ref3/optimize.patch` | 有 |
| 4 | 验收标准或 verifier | `verifier/` 70 项（51 pytest + 12 Vitest + 7 E2E），`docs/VERIFIER-DESIGN.md`、`docs/AC-MAP.md` | 有 |
| 5 | 来源可追溯、授权覆盖 AI 训练与评测并允许改写加工 | `SOURCES.md`、`LICENSE`（MIT）、`THIRD_PARTY_NOTICES.md`；git 历史与十个实现/规避分支 | 有 |
| 6 | 不含真实生产数据、有效凭证、个人隐私、无权第三方内容 | 合成数据声明 + `scripts/content_gate.py` 扫描（`evidence/content-gate.txt`） | 有 |
| 7 | 开源或购买素材须附来源与许可证 | `THIRD_PARTY_NOTICES.md`、`frontend/pnpm-lock.yaml`；无第三方素材下载包 | 有 |

## 3. 测试有效性（反向验证）

- 基线实现跑同一套 70 项：后端 42 通过/9 失败、前端 7 通过/5 失败、E2E 4 通过/3 失败（合计 53 通过/17 失败，`evidence/verifier-main.txt`）。
- 第 1 轮审查缺陷的回归（`FIXLOG.md`、`evidence/round2/`）：
  - D1：旧判分器对 `ref-3-css-defaults`（仅改表格 CSS 类名、省略默认分页参数）误杀：后端 45 通过、前端 3 失败、E2E 6 失败；新判分器该实现 70/70。
  - D2：删掉 `setSummary(data.summary)` 的错误实现旧判分器 61/61 放行；新判分器失败 4 项（`evade-6-summary-not-updated`）。
  - D3：丢弃 30 分钟偏移的错误实现旧判分器 61/61 放行；新判分器失败 5 项（`evade-7-half-hour-discarded`）。
- 既有五个规避（evade-1..5）在新判分器上重跑，仍各自只失败设计目标（evade-2 因忽略偏移在半小时夹具上也失败，属同一时区类缺陷）。
- 字面期望独立于实现：`verifier/support.py` 手写字面行与期望写在测试里；规模夹具过滤总数、分组计数、看板总量由独立 Python 循环/独立 SQL 重新枚举。
- 测试与实现不共享错误假设：测试不导入 `backend/app/db.py` 或 `seed.py` 生成数据；插桩层位于驱动层，SQLAlchemy 与原生 SQL 两套实现观测口径一致。

## 4. 仓库与可访问性

- `git status` 干净（最终提交后核对）；远程 `review-p18961` HEAD 与本地一致；远程无 `main`。
- 匿名 clone / 匿名 blob / codeload 链接验证记录见任务交接 `selfcheck.md` 与 `evidence/fresh-clone-*.txt`。
- 全新空目录 clone 后实测：基线 53/17；打 `solution/optimize.patch` 后 70/70；打 `alt/fix.patch` 后 70/70；打 `ref3/optimize.patch` 后 70/70（原始输出在 `evidence/fresh-clone-*.txt`）。
- 截图（11 张，sha 互异）与原始日志已 commit 进仓库；正文只引用 `github.com/<owner>/<repo>/blob/<full-sha>/<path>`。

## 5. 自述一致性

- README 的判分账与 `evidence/verifier-*.txt` 摘要一致（分支 SHA 见 `docs/BRANCHES.md` 与 `EVIDENCE.md`）。
- 变体分支差异范围按实际 `git diff --name-only` 陈述（见 README「初始 workspace 与分支模型」与 `EVIDENCE.md` §1）。
- 版本号来自 `evidence/versions.txt` 实测；截图 manifest 的 `app_commit` 等于 `solution-ref` 最终 SHA。
- `MANIFEST.sha256` 由 `scripts/make_manifest.py` 生成并 `--check` 通过（`evidence/manifest-check.txt`）。

## 6. 性能、交互与已知取舍

- 性能口径为确定性的 SQL 语句数 + 取回行数 + 浏览器请求数，不用墙钟毫秒阈值，跨机器稳定。
- 未单独断言 React 渲染次数；交互以请求数、请求参数、过期响应竞争、汇总数值、就地更新与中文可访问名称验证。
- 并发确认接受两种无重复确认的合法结果（一方更新、另一方跳过），不绑定具体锁实现；基线在此用例失败，参考解通过。
- 演示库仅用于本地手工运行，判分从不读取它。
- E2E 只用 TASK §6 公布的可访问语义定位（table/row 角色、控件可访问名称、文案），不绑定 CSS 类名；等于服务端默认值的分页参数可省略。

## 7. 人工复核边界（AC3）

第 1 轮审查指出原人工确认 `note=null`、`review_verdict=null`，不足以证明独立工程师设计/复核（D4）。该确认已被工作台因审查未通过置为失效
（`human-review-confirmation.json`：`confirmed=false`、`invalidatedAt=2026-12-29T13:15:13.656Z`）。
任务交接目录的 `human-review.json`（mode=`human`，绑定本轮新 commit）与 `human-review.md` 已更新，要求外部工程师完成实质复核并写明
复核人身份/资质、日期、受审 commit、范围、命令与原始输出摘要、问题清单与签批结论（若平台/客户书面接受 AI 复核则附澄清）。
在取得并记录新的真人确认前，本交付不声称 AC3 已满足，也不向平台提交 solution。
