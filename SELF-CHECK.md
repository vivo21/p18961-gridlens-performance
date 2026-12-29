# SELF-CHECK · 题包仓库自查（执行方）

> 本文件是 `review-p18961` 分支上的仓库级自查摘要。逐条命令、原始输出、版本号与最终 commit SHA 见任务交接目录
> （工作台 tasks/p18961 下的 `selfcheck.md`）；该文件是执行方最终自查报告。

## 1. 内容与规格

- 平台 AC1–5 逐条映射：`docs/AC-MAP.md`。AC1（题面/初始 workspace/参考解/verifier）与 AC4（两套正确解通过、规避失败）由 61 项判分实测支撑。
- TASK.md 的每个名词（最新读数、本地日、`q` 字面匹配、summary 忽略 status、批量确认分区、批量确认并发唯一性、300ms 防抖、过期响应）均有实现契约与对应测试。
- 边界覆盖：空库/空结果/空站点/无读数设备/无设备站点、`days` 1..31 与 0/32/非整数、`page` 0/-1、`page_size` 0/101、非法枚举、`%`/`_`/`\` 字面搜索、中文消息、同时间戳并列（`id DESC`）、`(ts,id)` 最新读数并列、top5 并列、重复 id、并发确认、重复确认、404/409/422。
- 文案语言：题面为中文，界面全部中文标签与可访问名称；组件与 E2E 断言可见文本不含 `[A-Za-z]{4,}`，不回显原始英文枚举。
- 数据全部合成（固定种子 18961 / 字面夹具），无真实个人或企业标识；`test_demo_seed_is_deterministic_and_contains_no_real_identifiers` 断言确定性且不含真实标识符形态。

## 2. 交付物逐项对照（TASK.md【每题须含】与 AC）

| # | 工单原文要点 | 证据 | 状态 |
|---|---|---|---|
| 1 | 任务说明 | `TASK.md`（数据模型、接口契约、性能预算、前端契约、验收方式） | 有 |
| 2 | 初始 workspace（保留模块关系/依赖/业务数据/必要服务） | 干净仓库 `vivo21/p18961-gridlens-workspace` @ `workspace` 分支；review 分支基线 `backend/`、`frontend/`、`data/gridlens_demo.sqlite3`（2.65 MB，16 站/96 设备/69,120 读数/1,200 告警）、`scripts/seed_demo.py` | 有 |
| 3 | 参考解 | `solution-ref` @ `2deb8b07…`、`alt-ref` @ `3d9b5428…`，补丁 `solution/optimize.patch`、`alt/fix.patch` | 有 |
| 4 | 验收标准或 verifier | `verifier/` 61 项（45 pytest + 10 Vitest + 6 E2E），`docs/VERIFIER-DESIGN.md` | 有 |
| 5 | 来源可追溯、授权覆盖 AI 训练与评测并允许改写加工 | `SOURCES.md`、`LICENSE`（MIT）、git 历史与变体分支、`docs/BRANCHES.md` | 有 |
| 6 | 不含真实生产数据、有效凭证、个人隐私、无权第三方内容 | 合成数据声明 + `scripts/content_gate.py` 扫描（`evidence/content-gate.txt`） | 有 |
| 7 | 开源或购买素材须附来源与许可证 | `THIRD_PARTY_NOTICES.md`、`frontend/pnpm-lock.yaml`；无第三方素材下载包 | 有 |

## 3. 测试有效性（反向验证）

- 基线实现跑同一套 61 项：后端 36/9、前端 5/5、E2E 3/3 失败（`evidence/verifier-main.txt`）；证明测试不是只对参考解自证。
- 五个规避样本各只破坏一类要求，失败点与设计目标一致（见 `EVIDENCE.md` §1 与 `evidence/verifier-evade-*.txt`）。
- 字面期望独立于实现：`verifier/support.py` 手写字面行与期望写在测试里；规模夹具过滤总数、分组计数、看板总量由独立 Python 循环/独立 SQL 重新枚举。
- 测试与实现不共享同一错误假设：测试不导入 `backend/app/db.py` 或 `seed.py` 生成数据；插桩层位于驱动层，SQLAlchemy 与原生 SQL 两套实现观测口径一致。

## 4. 仓库与可访问性

- `git status` 干净（最终提交后核对）；远程 `review-p18961` HEAD 与本地一致；远程无 `main`。
- 匿名 clone / 匿名 blob / codeload 链接验证记录见任务交接 `selfcheck.md` 与 `evidence/fresh-clone-*.txt`。
- 全新空目录 clone 后实测：基线 44/17；打 `solution/optimize.patch` 后 61/0；打 `alt/fix.patch` 后 61/0（原始输出在 `evidence/fresh-clone-*.txt`）。
- 截图（11 张，sha 互异）与原始日志已 commit 进仓库；正文只引用 `github.com/<owner>/<repo>/blob/<full-sha>/<path>`。

## 5. 自述一致性

- README 的判分账与 `evidence/verifier-*.txt` 摘要一致：基线 36+5+3 通过 / 9+5+3 失败；两套正确解 45+10+6；五个规避 41+10+6、42+10+6、44+10+6、45+8+5、43+10+6。
- 版本号来自 `evidence/versions.txt` 实测；分支 SHA 与 `git rev-parse` 一致；截图 manifest 的 `app_commit` 等于 solution-ref SHA。
- `MANIFEST.sha256` 由 `scripts/make_manifest.py` 生成并 `--check` 通过（`evidence/manifest-check.txt`）。

## 6. 性能、交互与已知取舍

- 性能口径为确定性的 SQL 语句数 + 取回行数 + 浏览器请求数，不用墙钟毫秒阈值，跨机器稳定。
- 未单独断言 React 渲染次数；交互以请求数、请求参数、过期响应竞争、就地更新与中文可访问名称验证。
- 并发确认接受两种无重复确认的合法结果（一方更新、另一方跳过），不绑定具体锁实现；基线在此用例失败，两套参考解通过。
- 演示库仅用于本地手工运行，判分从不读取它。

## 7. 人工复核边界（AC3）

AC3 原文要求「verifier 由工程师独立设计复核」。执行方已独立完成判分器设计、实现与可复现证据（45+10+6 项），
并保留两套正确解 / 五个规避的完整实测；但本会话是无人值守的 AI 执行会话，**不能冒充人类工程师签字**。
任务交接目录的 `human-review.json`（mode=`human`）已列出外部工程师应检查的清单与受审 commit；
在取得真人/外部工程师复核并在工作台记录确认前，不声称 AC3 已满足，也不向平台提交 solution。
