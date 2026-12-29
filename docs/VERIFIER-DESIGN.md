# Verifier 设计说明（独立判分器 · 第 2 轮）

> 第 1 轮独立审查指出判分器误杀合规实现（CSS 类名、默认分页参数）与两处漏测（汇总数值、30 分钟时区偏移）。
> 本轮已按 `FIXLOG.md` 修复并重跑；本文件与最终 verifier 的实际内容一致。

## 1. 判分范围（共 70 项）

| 套件 | 入口 | 数量 | 内容 |
|---|---|---|---|
| 后端 pytest | `pytest verifier --ignore=verifier/e2e` | 51 | 站点列表 5、单站看板 11、半小时偏移 6、告警列表 17、确认/并发 8、包与环境 4 |
| 前端组件 Vitest + jsdom | `vitest run --config vitest.verifier.config.ts` | 12 | 首屏请求、300ms 防抖、过期响应（1）、筛选/翻页、汇总数值（2）、批量确认成功/失败、加载/空/错误重试、中文文案 |
| 真实浏览器 E2E（Playwright + Chromium/Edge） | `pytest verifier/e2e` | 7 | 首屏请求数、搜索防抖、翻页、汇总数值与状态筛选不变性、批量确认、空态、错误重试 |

统一入口 `verifier/run_verifier.py` 按 后端 → `pnpm install --frozen-lockfile` → 前端组件 → `pnpm run build` → E2E 的顺序执行；
任意一步非零退出即整体 exit 1。`--backend-only` / `--frontend-only` / `--e2e-only` 可拆分。

## 2. 独立性设计

判分器**不导入被测应用的任何数据生成或聚合逻辑**，只通过公开契约与 HTTP 接口判分：

- **自有 DDL**：`verifier/support.py::DDL` 复刻 `TASK.md` 公布的 4 张表结构并独立建库，不使用 `backend/app/db.py` 的 `SCHEMA_STATEMENTS`。
- **自有夹具**：`SMALL_*` 为手写字面行；`TIE_DEVICE_ENERGY` 构造并列；`HALF_HOUR_*` 构造 +330/-330 分钟半小时偏移（带跨本地日读数）；
  `build_scale_db` 使用固定公式与固定种子；`build_e2e_db` 为 E2E 专用 45 条告警。判分从不读取 `data/gridlens_demo.sqlite3`，也不调用 `backend/app/seed.py`。
- **字面期望与独立 oracle**：小夹具、并列夹具、半小时夹具的响应整对象以字面量写在测试里；规模夹具的过滤总数、分组计数、看板总量由测试内的
  Python 循环或对判分自有 SQLite 文件的独立 SQL 重新枚举后对比。期望值不是实现生成的快照。
- **真实传输**：后端通过 FastAPI `TestClient`（httpx）走 ASGI；E2E 用 `uvicorn app.main:create_app --factory` 子进程 + 随机端口，
  前端用 `pnpm run build` 的真实产物，不用 mock 服务。
- **隔离**：每个测试使用 `tmp_path` 下的临时 SQLite 文件；并发/确认用例使用夹具模板的独立副本；不写 `data/`。

## 3. SQL 语句与取行插桩（性能预算口径）

`verifier/support.py` 在导入被测应用**之前**替换 `sqlite3.connect` 与 `sqlite3.dbapi2.connect`，返回
`CountingConnection` / `CountingCursor`。SQLAlchemy 的 pysqlite 方言与原生 `sqlite3` 连接都经过该层，因此对多套实现与规避样本一视同仁。

- `statements`：非排除语句的 `cursor.execute` / `executemany` 调用次数（每条语句 +1，`executemany` 记 1 次）。
- `rows`：`fetchone` / `fetchmany` / `fetchall` / `__next__` 返回的行数之和；`COUNT(*)` 返回的 1 行也计入。
- 以 `PRAGMA`、`BEGIN`、`COMMIT`、`ROLLBACK`、`SAVEPOINT`、`RELEASE` 开头的语句不计入语句数，其取回的行也不计入。
  SQLAlchemy 连接初始化会发 `PRAGMA read_uncommitted` 并由驱动 `fetchone` 取回 1 行，该行被显式排除。
- 测试在发请求前调用 `support.reset_metrics()`，请求返回后立即读取 `support.metrics()`，因此只统计该次 HTTP 请求期间的数据库访问。
- 「取回行数」是防止「一条 JOIN 取回全表再在 Python 切片/聚合」的关键指标：语句数达标但取行数超预算同样失败（见 `evade-1`）。

## 4. 夹具与边界

| 夹具 | 规模 | 覆盖边界 |
|---|---|---|
| `SMALL_*`（12 条告警、13 条读数） | 4 站点（+480、-300、+330 无读数站点、无设备站点） | 整小时偏移跨本地日边界（+480 / -300）、`(ts,id)` 最新读数并列、告警同 `opened_at` 的 `id DESC` 稳定排序、`%`/`_`/`\` 字面搜索、大小写不敏感、`message` 与 `serial` 双字段命中、空结果形状、422/404/409 |
| `TIE_DEVICE_ENERGY` | 1 站 9 设备 | `top_devices` 并列按 `device_id` 升序取前 5、窗口外大额读数被排除 |
| `HALF_HOUR_*`（2 站 2 设备 8 条读数） | 站点 1 `tz_offset_minutes=+330`、站点 2 `-330`；读数在 18:29Z/18:30Z 与 05:29Z/05:30Z 跨本地日界 | +330 与 -330 的 window/daily/top_devices/days=1/2（-330 另含 days=3 跨 2025-12-31）；站点列表最新功率（130/230） |
| `build_scale_db` | 24 站 × 8 设备 × 720 读数 = 138,240；3,000 告警 | 语句/取行预算 B1–B4、组合过滤与搜索的独立 oracle、深页、超末页、并发批量确认 |
| `build_e2e_db` | 1 站 2 设备 45 告警（3 页） | 浏览器首屏请求数、防抖、翻页、汇总 15/15/15 与状态筛选不变性、批量确认单请求、空态、错误重试 |

## 5. 预算与断言设计

| 预算 | 请求 | 语句 ≤ | 取行 ≤ | 测试 |
|---|---|---|---|---|
| B1 | `GET /api/sites`（24 站） | 4 | 120 | `test_sites_scale_statement_and_row_budget` |
| B2 | `GET /api/sites/3/dashboard?days=31` | 8 | 200 | `test_dashboard_scale_statement_and_row_budget` |
| B3 | `GET /api/alarms` 任意分页/过滤 | 5 | `page_size + 10` | 默认页 / 深页 / 大结果集 status 过滤 / 组合过滤 / `q` 搜索 五条预算测试 |
| B4 | `POST /api/alarms/ack`（50 id） | 4 | `3 × 去重 id + 10` | `test_batch_ack_scale_statement_and_row_budget` |

参考实现的实测语句/取行数（由 `scripts/measure.py` 在规模夹具上采集，见 `evidence/measure-*.txt`）远低于上限；
基线实现与「省事实现」会被对应断言拦截，且失败信息包含实际语句/取行数。

## 6. 前端与 E2E 判分要点

- **不绑定未公布的实现细节（第 1 轮审查 D1）**：E2E 只用 TASK §6 公布的可访问契约定位元素——`get_by_role("table")` /
  `get_by_role("row")`（数据行 = 含复选框的行）与控件可访问名称/按钮文案/状态文案；不使用任何 CSS 类名。组件测试使用
  `@testing-library/react` 的角色/标签查询。第三正确实现 `ref-3-css-defaults` 把表格类名改为 `alarm-table` 且省略默认分页参数，仍 70/70。
- **默认分页参数等价（D1）**：TASK §4.3 定义服务端默认 `page=1`、`page_size=20`。判分器把请求中缺省的 `page`/`page_size` 视为 1/20；
  显式传入默认值与省略均可通过；非默认值（如翻页 `page=2`）必须显式携带。
- **汇总数值（D2）**：TASK §6 规定汇总区可访问名称为「告警汇总」，三个条目按「标签在前、数值在后」分别显示响应 `summary` 的
  `open` / `acked` / `resolved`。组件测试 `summary-values.test.tsx` 使用与页面行内计数刻意不同的响应 summary（7/3/5；筛选后 1/4/5），
  并以响应 summary 为准；`initial-load.test.tsx` 断言首屏 1/1/0；E2E 断言初始 15/15/15，状态筛选为待确认后仍为 15/15/15（summary 忽略 status）。
  反例 `evade-6-summary-not-updated` 在新判分器失败 4 项。
- **半小时偏移（D3）**：`test_timezone_offsets.py` 6 项字面期望覆盖 +330/-330 的窗口、每日聚合、top_devices 与站点最新功率；
  反例 `evade-7-half-hour-discarded` 在新判分器失败 5 项。
- **其他交互**：首屏 2 请求且无逐行详情；300ms 防抖连续输入合并一次；过期响应不覆盖新结果（中止或丢弃均可）；筛选重置页码；批量确认 1 次 POST、
  无单条确认、无列表重拉、就地更新；加载/空/错误重试；中文标签且可见文本无 `[A-Za-z]{4,}` 与英文枚举。E2E 用 Playwright 监听真实浏览器
  `request` 事件统计请求数，用 `route` 注入一次 500 验证错误态与重试。

## 7. 复现与依赖

- `verifier/requirements.txt`：FastAPI 0.115.14、Uvicorn 0.35.0、SQLAlchemy 2.0.41、Pydantic 2.11.7、pytest 8.4.1、httpx 0.28.1、Playwright 1.51.0。
- `frontend/package.json` + `pnpm-lock.yaml`：React 18.3.1、Vite 5.4.14、TypeScript 5.7.2、Vitest 2.1.9、jsdom 25.0.1、@testing-library/react 16.1.0。
- 不依赖预装数据库或常驻服务；不访问外部网络服务；浏览器只使用本机 Chromium/Edge 可执行文件。
