# Verifier 设计说明（独立判分器）

## 1. 判分范围（共 61 项）

| 套件 | 入口 | 数量 | 内容 |
|---|---|---|---|
| 后端 pytest | `pytest verifier --ignore=verifier/e2e` | 45 | 站点列表 5、单站看板 11、告警列表 17、确认/并发 8、包与环境 4 |
| 前端组件 Vitest + jsdom | `vitest run --config vitest.verifier.config.ts` | 10 | 首屏请求、300ms 防抖、过期响应、筛选/翻页、批量确认成功/失败、加载/空/错误重试、中文文案 |
| 真实浏览器 E2E（Playwright + Chromium/Edge） | `pytest verifier/e2e` | 6 | 首屏请求数、搜索防抖、翻页、批量确认、空态、错误重试 |

统一入口 `verifier/run_verifier.py` 按 后端 → `pnpm install --frozen-lockfile` → 前端组件 → `pnpm run build` → E2E 的顺序执行；
任意一步非零退出即整体 exit 1。`--backend-only` / `--frontend-only` / `--e2e-only` 可拆分。

## 2. 独立性设计

判分器**不导入被测应用的任何数据生成或聚合逻辑**，只通过公开契约与 HTTP 接口判分：

- **自有 DDL**：`verifier/support.py::DDL` 复刻 `TASK.md` 公布的 4 张表结构并独立建库，不使用 `backend/app/db.py` 的 `SCHEMA_STATEMENTS`。
- **自有夹具**：`SMALL_*` 为手写字面行；`TIE_DEVICE_ENERGY` 构造并列；`build_scale_db` 使用固定公式与固定种子；
  `build_e2e_db` 为 E2E 专用 45 条告警。判分从不读取 `data/gridlens_demo.sqlite3`，也不调用 `backend/app/seed.py`。
- **字面期望与独立 oracle**：小夹具的响应整对象以字面量写在测试里；规模夹具的过滤总数、分组计数、看板总量由测试内的
  Python 循环或对判分自有 SQLite 文件的独立 SQL 重新枚举后对比。期望值不是实现生成的快照。
- **真实传输**：后端通过 FastAPI `TestClient`（httpx）走 ASGI；E2E 用 `uvicorn app.main:create_app --factory` 子进程 + 随机端口，
  前端用 `pnpm run build` 的真实产物，不用 mock 服务。
- **隔离**：每个测试使用 `tmp_path` 下的临时 SQLite 文件；变异/并发用例使用夹具模板的独立副本；不写 `data/`。

## 3. SQL 语句与取行插桩（性能预算口径）

`verifier/support.py` 在导入被测应用**之前**替换 `sqlite3.connect` 与 `sqlite3.dbapi2.connect`，返回
`CountingConnection` / `CountingCursor`。SQLAlchemy 的 pysqlite 方言与原生 `sqlite3` 连接都经过该层，因此对两套参考实现与所有规避样本一视同仁。

- `statements`：非排除语句的 `cursor.execute` / `executemany` 调用次数（每条语句 +1，`executemany` 记 1 次）。
- `rows`：`fetchone` / `fetchmany` / `fetchall` / `__next__` 返回的行数之和；`COUNT(*)` 返回的 1 行也计入。
- 以 `PRAGMA`、`BEGIN`、`COMMIT`、`ROLLBACK`、`SAVEPOINT`、`RELEASE` 开头的语句不计入语句数，其取回的行也不计入。
  SQLAlchemy 连接初始化会发 `PRAGMA read_uncommitted` 并由驱动 `fetchone` 取回 1 行，该行被显式排除。
- 测试在发请求前调用 `support.reset_metrics()`，请求返回后立即读取 `support.metrics()`，因此只统计该次 HTTP 请求期间的数据库访问。
- 「取回行数」是防止「一条 JOIN 取回全表再在 Python 切片/聚合」的关键指标：语句数达标但取行数超预算同样失败（见 `evade-1`）。

## 4. 夹具与边界

| 夹具 | 规模 | 覆盖边界 |
|---|---|---|
| `SMALL_*`（12 条告警、13 条读数） | 4 站点（±偏移、半小时偏移、无读数、无设备） | 本地日跨日边界（+480 / -300 / +330 分钟）、`(ts,id)` 最新读数并列、告警同 `opened_at` 的 `id DESC` 稳定排序、`%`/`_`/`\` 字面搜索、大小写不敏感、`message` 与 `serial` 双字段命中、空结果形状、422/404/409 |
| `TIE_DEVICE_ENERGY` | 1 站 9 设备 | `top_devices` 并列按 `device_id` 升序取前 5、窗口外大额读数被排除 |
| `build_scale_db` | 24 站 × 8 设备 × 720 读数 = 138,240；3,000 告警 | 语句/取行预算 B1–B4、组合过滤与搜索的独立 oracle、深页、超末页、并发批量确认 |
| `build_e2e_db` | 1 站 2 设备 45 告警（3 页） | 浏览器首屏请求数、防抖、翻页、批量确认单请求、空态、错误重试 |

## 5. 预算与断言设计

| 预算 | 请求 | 语句 ≤ | 取行 ≤ | 测试 |
|---|---|---|---|---|
| B1 | `GET /api/sites`（24 站） | 4 | 120 | `test_sites_scale_statement_and_row_budget` |
| B2 | `GET /api/sites/3/dashboard?days=31` | 8 | 200 | `test_dashboard_scale_statement_and_row_budget` |
| B3 | `GET /api/alarms` 任意分页/过滤 | 5 | `page_size + 10` | 默认页 / 深页 / 大结果集 status 过滤 / 组合过滤 / `q` 搜索 五条预算测试 |
| B4 | `POST /api/alarms/ack`（50 id） | 4 | `3 × 去重 id + 10` | `test_batch_ack_scale_statement_and_row_budget` |

参考实现的实测语句/取行数（由 `scripts/measure.py` 在规模夹具上采集，见 `evidence/measure-*.txt`）远低于上限；
基线实现与正确定义之外的「省事实现」会被对应断言拦截，且失败信息包含实际语句/取行数。

## 6. 前端与 E2E 判分要点

- 组件级测试使用 `@testing-library/react` + jsdom，`fetch` 被替换为记录全部调用的可控 mock；不依赖具体实现方式
  （hooks 的 AbortController 与 `useReducer` 的请求序号守卫都能通过）。
- 过期响应测试让旧请求的 Promise 晚于新请求完成，断言界面保留新结果；中止或丢弃两种策略均被接受。
- E2E 用 Playwright 监听真实浏览器的 `request` 事件统计 `/api/alarms`、`/api/alarms/<id>`、`POST /api/alarms/ack` 等请求数，
  用 `route` 注入一次 500 验证错误态与重试。
- 中文文案通过可访问名称（`aria-label`）与可见文本断言；可见文本用 `[A-Za-z]{4,}` 扫描，拦截英文枚举或英文单词泄漏。

## 7. 复现与依赖

- `verifier/requirements.txt`：FastAPI 0.115.14、Uvicorn 0.35.0、SQLAlchemy 2.0.41、Pydantic 2.11.7、pytest 8.4.1、httpx 0.28.1、Playwright 1.51.0。
- `frontend/package.json` + `pnpm-lock.yaml`：React 18.3.1、Vite 5.4.14、TypeScript 5.7.2、Vitest 2.1.9、jsdom 25.0.1、@testing-library/react 16.1.0。
- 不依赖预装数据库或常驻服务；不访问外部网络服务；浏览器只使用本机 Chromium/Edge 可执行文件。
