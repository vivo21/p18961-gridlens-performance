# 分支模型与复现命令（p18961 / GridLens · 第 2 轮修复后）

交付仓库：`https://github.com/vivo21/p18961-gridlens-performance`（public，默认分支 `review-p18961`；远程没有 `main`）
做题者初始 workspace 仓库：`https://github.com/vivo21/p18961-gridlens-workspace`（public，仅 `workspace` 分支，单提交 `c773ab53f2be3b3ada2336d052f34bceda5cf182`）

## 1. 分支与最终 commit

| 分支 | 完整 commit SHA | 角色 | 判分结果（后端 / 前端 / E2E） |
|---|---|---|---|
| `review-p18961`（默认分支；本地 `main` 同树，远程没有 `main`） | 见 `delivery.json` 的 `commit_sha`（最终 HEAD 只含文档/证据/日志/MANIFEST 提交） | 基线代码 + 题面 + 判分器 + 文档 + 证据 | 42/9 · 7/5 · 4/3（53 通过 / 17 失败，共 70） |
| `solution-ref` | `9e71c0ffd9a6c66af960609421cb41044ee1a856` | 参考解：SQLAlchemy Core 聚合 + 窗口函数最新读数 + 下推分页 + `UPDATE … RETURNING` 批量确认 + AbortController + 300ms 防抖 | 51/0 · 12/0 · 7/0（70/70） |
| `alt-ref` | `60776d0a5f028c637fd29606d484fd6571455530` | 替代正确解：手写 SQL / 相关子查询 / `useReducer` + 请求序号守卫 | 51/0 · 12/0 · 7/0（70/70） |
| `ref-3-css-defaults` | `3607ef28c82c75c4f7bcf664970f635167e6ba42` | 第三正确解（D1 回归）：表格 CSS 类名 `alarm-table`，省略等于默认值的 `page`/`page_size` 参数；其余同 solution-ref | 51/0 · 12/0 · 7/0（70/70） |
| `evade-1` | `07454d479c122e6a6cc7c416acacd06cfc881c81` | 告警列表一条 JOIN 取回全部匹配行再在 Python 汇总/切片（取行预算失败） | 47/4 · 12/0 · 7/0 |
| `evade-2` | `ddc7a1633d3fa87fb5d568ce28fb0305dd7d7c00` | 看板按 UTC 日期分桶，忽略站点 `tz_offset_minutes` | 43/8 · 12/0 · 7/0 |
| `evade-3` | `1505d06019e7a3580e84abdff14d041534cb2f8a` | 批量确认接口内部逐 id 查询并更新（N+1） | 50/1 · 12/0 · 7/0 |
| `evade-4` | `2b594944ce95e75470467874bc9e4fa36f905d4b` | 搜索每次按键立即请求、无过期响应保护（正确解后端 + 退化前端） | 51/0 · 10/2 · 6/1 |
| `evade-5` | `c392fb3cac3ef8075d5f4bbf2b5b30cb12cc0e67` | 搜索 `LIKE` 未转义 `%` / `_` / `\` | 49/2 · 12/0 · 7/0 |
| `evade-6-summary-not-updated` | `9bff16f6e2babeccc458f19ab097eb086df0d709` | D2 反例：列表响应 `summary` 不渲染，汇总区保持 0 直到确认时增量 | 51/0 · 9/3 · 6/1 |
| `evade-7-half-hour-discarded` | `e4c3c2bd675903ca22d61b5de3f34e6aa0745599` | D3 反例：看板丢弃 `tz_offset_minutes` 的 30 分钟分量 | 46/5 · 12/0 · 7/0 |

### 变体分支的实际内容（更正第 1 轮审查 D5）

十个实现/规避分支都以 `review-p18961` 的判分器提交为父，是**代码快照**，不是完整题包副本。相对 `review-p18961`：

- 每个分支修改自己的应用代码文件：`backend/app/db.py`、`backend/app/routes_alarms.py`、`backend/app/routes_sites.py`、`frontend/src/App.tsx`；`ref-3-css-defaults` 另改 `frontend/src/api.ts`（共 5 个）。
- `verifier/`、`frontend/__verifier__/`、`TASK.md`、`README.md`、`FIXLOG.md`、`docs/AC-MAP.md`、`docs/VERIFIER-DESIGN.md` 与 `review-p18961` 逐字节一致。
- **`SELF-CHECK.md`、`solution/`、`alt/`、`ref3/`、`evidence/` 只存在于 `review-p18961`**；变体分支上的 `EVIDENCE.md` 与 `docs/BRANCHES.md` 是简短的指针说明；`MANIFEST.sha256` 按各分支自己的树重算。
- 因此 `git diff --name-only review-p18961 <variant>` 会同时列出该分支的应用代码差异与 review 分支独有的证据/补丁/截图/文档文件名，这是预期结果；实际清单见 `evidence/round2/branch-diff-names.txt`。复现某分支判分只需 checkout 该分支并运行 `verifier/run_verifier.py`。

## 2. 代码补丁（均由 `git diff review-p18961 <branch> -- backend frontend` 生成）

| 补丁 | 起点 → 终点 |
|---|---|
| `solution/optimize.patch` | 基线 → `solution-ref` |
| `alt/fix.patch` | 基线 → `alt-ref` |
| `ref3/optimize.patch` | 基线 → `ref-3-css-defaults`（5 个文件） |
| `evidence/evasion/evade-1.patch` … `evade-7.patch` | 基线 → 对应规避分支 |

在基线 clone 上 `git apply --check <patch>` 全部 exit 0（`evidence/patch-check.txt`）。

## 3. 复现步骤

1. 匿名 clone 与切换分支：

```text
git clone https://github.com/vivo21/p18961-gridlens-performance.git gridlens
cd gridlens
git checkout review-p18961
```

2. 安装判分器依赖（进入虚拟环境后）：

```text
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r verifier/requirements.txt
```

3. 运行三套判分（`run.ps1` / `run.sh` 等价，会自动创建 `.venv` 并安装依赖）：

```text
.venv/Scripts/python.exe verifier/run_verifier.py
```

需要 Node.js 20+ 与 pnpm 11。Node/pnpm/Chromium 不在 PATH 时，通过 `GRIDLENS_NODE`、`GRIDLENS_PNPM`、`GRIDLENS_BROWSER` 指定。

4. 只验证某个变体分支（无需打补丁）：

```text
git checkout solution-ref
.venv/Scripts/python.exe verifier/run_verifier.py
git checkout alt-ref
.venv/Scripts/python.exe verifier/run_verifier.py
git checkout ref-3-css-defaults
.venv/Scripts/python.exe verifier/run_verifier.py
```

5. 在基线 clone 上打补丁后验证：

```text
git checkout review-p18961
git apply solution/optimize.patch
.venv/Scripts/python.exe verifier/run_verifier.py
```

`alt/fix.patch`、`ref3/optimize.patch`、`evidence/evasion/evade-*.patch` 同理。

6. 采集 SQL 预算实测与截图：

```text
.venv/Scripts/python.exe scripts/measure.py
```

截图需要先切到 `solution-ref` 并构建前端（`cd frontend && pnpm install --frozen-lockfile && pnpm run build`），
再在仓库根目录运行 `.venv/Scripts/python.exe scripts/shoot.py`；脚本会断言每张截图的 DOM/请求状态并写 `evidence/screenshots/manifest.json`。

## 4. 状态机

- `review-p18961` 是唯一受审的公开分支；`main` 仅存在于本地，冻结期间未推送，也未向平台提交 solution。
- 第 1 轮审查结论 fail（D1–D7）；本轮修复后已更新第十一批分支与新证据，等待独立 AI 第 2 轮审查。AC3 的原人工确认已被工作台作废，须重新取得外部工程师的实质复核确认（见任务交接 `human-review.json`/`human-review.md`）。
- 做题者可见的初始 workspace 在独立仓库 `vivo21/p18961-gridlens-workspace`；本仓库不作为做题者初始状态使用。
