# GridLens 光伏运维告警台 · 性能优化题包

【18961 B5 性能优化 · FastAPI + React · 专家】delivering / 2026-12-29

这是一道完整可运行的 FastAPI + React 性能优化评测题：业务、代码、夹具、判分器与两套参考实现均为本题新写，数据全部为合成数据。
题面见 [TASK.md](TASK.md)，逐项实测账本见 [EVIDENCE.md](EVIDENCE.md)，来源与许可见 [SOURCES.md](SOURCES.md) 与 [LICENSE](LICENSE)。

## 题目一句话

在保持告警台全部接口与交互语义不变的前提下，把 24 站 / 192 设备 / 138,240 条读数 / 3,000 条告警的判分库上
`GET /api/sites` 从 241 条 SQL 降到 4 条以内、单站 31 天看板从「逐设备读全量读数」降到 8 条语句 / 200 行以内、
告警列表从全表加载 + 逐行补查降到 5 条语句且取回行数 ≤ `page_size + 10`，批量确认从逐条 SELECT/UPDATE 降到 4 条语句；
前端从逐行补查详情、无防抖、过期响应覆盖、逐条确认并重拉列表，优化为首屏 2 个请求、300ms 防抖、过期响应丢弃、
一次批量确认并就地更新行。

## 判分账

| 分支 | 内容 | 后端 pytest | 前端 Vitest | 浏览器 E2E | 合计 |
|---|---|---|---|---|---|
| `review-p18961`（本地 `main`，远程无 `main`） | 初始 workspace 基线 + 题面 + 判分器 + 文档 + 证据 | 36 通过 / 9 失败 | 5 通过 / 5 失败 | 3 通过 / 3 失败 | **44 / 17** |
| `solution-ref` | 参考解：SQLAlchemy 聚合 + 窗口函数 + 下推分页 + `UPDATE … RETURNING` 批量确认 + AbortController 前端 | 45 / 0 | 10 / 0 | 6 / 0 | **61 / 0** |
| `alt-ref` | 替代正确解：原生 SQL / 相关子查询 + `useReducer` + 请求序号守卫 | 45 / 0 | 10 / 0 | 6 / 0 | **61 / 0** |
| `evade-1` | 列表一条 JOIN 取回全部匹配行，再在 Python 汇总/切片 | 41 / 4 | 10 / 0 | 6 / 0 | **57 / 4** |
| `evade-2` | 看板按 UTC 日期分桶，忽略站点偏移 | 42 / 3 | 10 / 0 | 6 / 0 | **58 / 3** |
| `evade-3` | 批量确认接口内部逐 id 查询并更新 | 44 / 1 | 10 / 0 | 6 / 0 | **60 / 1** |
| `evade-4` | 搜索每次按键立即请求，且无过期响应保护 | 45 / 0 | 8 / 2 | 5 / 1 | **58 / 3** |
| `evade-5` | 搜索 `LIKE` 未转义 `%` / `_` / `\` | 43 / 2 | 10 / 0 | 6 / 0 | **59 / 2** |

各分支的完整 commit SHA、每个失败用例名与原始输出见 [EVIDENCE.md](EVIDENCE.md) 与 [docs/BRANCHES.md](docs/BRANCHES.md)。
判分合计 61 项：后端 45 + 前端 10 + 真实浏览器 E2E 6。

## 环境与快速复现

已实测环境（详见 `evidence/versions.txt`）：Windows 11、Python 3.10.11（SQLite 3.40.1）、
Node.js v24.12.0、pnpm 11.28.5、Microsoft Edge（Playwright 1.51.0 的 `executable_path`）。
Python 3.10+ 与 Node.js 20+ 为声明兼容范围。

```powershell
powershell -ExecutionPolicy Bypass -File run.ps1
```

`run.ps1` 会创建 `.venv`、安装 `verifier/requirements.txt` 并调用 `verifier/run_verifier.py`；
`run.sh` 是 Linux/macOS 等价入口。也可以分步执行：

```text
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r verifier\requirements.txt
.venv\Scripts\python.exe verifier\run_verifier.py
```

`run_verifier.py` 依次做：pytest 后端判分（45 项）→ `pnpm install --frozen-lockfile` → Vitest 组件判分（10 项）→
`pnpm run build` → Playwright 真实浏览器 E2E（6 项，自动起一个 uvicorn 子进程与临时 SQLite 库）。
`--backend-only` / `--frontend-only` / `--e2e-only` / `--skip-frontend-build` 可拆分执行。
`GRIDLENS_NODE`、`GRIDLENS_PNPM`、`GRIDLENS_BROWSER` 可指向不在 PATH 中的 Node、pnpm（含 `pnpm.cjs`）与 Chromium/Edge 可执行文件。

## 目录

- `TASK.md`：候选人可见的完整题面、数据模型、接口契约、性能预算与前端交互契约。
- `backend/app/`：FastAPI 应用（`review-p18961` 为基线；参考解见分支与 `solution/optimize.patch`）。
- `frontend/`：React 18 + TypeScript + Vite 告警台；`__verifier__/` 是隐藏判分测试，仅存在于本题包仓库。
- `verifier/`：独立判分器（pytest + Vitest + Playwright E2E）与统一入口 `run_verifier.py`。
- `verifier/support.py`：判分自有的 DDL、字面夹具、规模夹具与 SQLite 语句/取行插桩层。
- `solution/optimize.patch`、`alt/fix.patch`：基线到两套正确实现的代码补丁。
- `evidence/evasion/evade-N.patch`：基线到五个规避样本的代码补丁；`evidence/` 保存原始判分输出与截图。
- `docs/`：`AC-MAP.md`（平台 AC → 证据、内部 AC → 测试）、`VERIFIER-DESIGN.md`、`BRANCHES.md`。
- `scripts/`：`shoot.py` 截图与断言、`make_manifest.py` 清单、`content_gate.py` 内容门禁、`seed_demo.py` 演示数据。

## 初始 workspace 与分支模型

- 做题者的干净初始 workspace 是独立公开仓库 `vivo21/p18961-gridlens-workspace`（单 `workspace` 分支、单提交），
  只含题面、基线 `backend/` 与 `frontend/`、演示库与可见冒烟测试，不含判分器、参考解、补丁、证据或其它分支。
- 交付仓库 `vivo21/p18961-gridlens-performance` 的默认分支为 `review-p18961`（本地 `main` 同树，冻结期间不推远程 `main`），
  另含 `solution-ref`、`alt-ref`、`evade-1..5` 七个变体分支。七个变体分支相对 `review-p18961` 只改动
  `backend/app/{db,routes_sites,routes_alarms}.py` 与 `frontend/src/App.tsx` 四个文件；`verifier/` 逐字节一致。
- 变体分支上的文档（README/TASK/SOURCES/LICENSE/NOTICES/MANIFEST）是快照；权威证据与分支 SHA 以
  `review-p18961` 的 [EVIDENCE.md](EVIDENCE.md) 与 [docs/BRANCHES.md](docs/BRANCHES.md) 为准。

## 环境自启动说明

- 判分器不依赖预装数据库或预启动服务：每个夹具数据库都是临时 SQLite 文件，E2E 用随机空闲端口启动 `uvicorn app.main:create_app --factory`。
- 全部时间戳、随机种子与夹具均为固定值；看板窗口锚定在数据中最新读数的本地日，不随系统时钟变化。
- 演示库 `data/gridlens_demo.sqlite3` 由 `backend/app/seed.py` 固定种子 18961 生成（16 站 × 6 设备 × 30 天 + 1,200 告警），
  `scripts/seed_demo.py --reset` 可重建；判分不读取演示库。

## 已知取舍

- 性能判分使用确定性的「SQL 语句数 + 取回行数 + 浏览器请求数」口径，而不是墙钟毫秒阈值，避免机器差异导致的波动。
- 前端的「渲染次数」没有单独断言；交互契约通过请求数、请求参数、过期响应竞争、就地更新与中文可访问名称来验证。
- 并发确认测试使用两个线程并发调用同一批 id，接受两种无重复确认的合法结果（一方更新、另一方跳过），不要求特定锁实现。
- AC3「verifier 由工程师独立设计复核」的人工边界见任务交接目录的 `human-review.json`：AI 只提供技术验证与审查证据，不冒充人类工程师签字。
