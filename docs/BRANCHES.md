# 分支模型与复现命令（p18961 / GridLens）

交付仓库：`https://github.com/vivo21/p18961-gridlens-performance`（public）
做题者初始 workspace 仓库：`https://github.com/vivo21/p18961-gridlens-workspace`（public，仅 `workspace` 分支，单提交）

## 1. 分支与最终 commit

| 分支 | 完整 commit SHA | 角色 | 判分结果（后端 / 前端 / E2E） |
|---|---|---|---|
| `review-p18961`（默认分支；本地 `main` 同树，远程没有 `main`） | 见 `delivery.json` 的 `commit_sha`（最终 HEAD 只含文档/证据提交） | 基线代码 + 题面 + 判分器 + 文档 + 证据 | 36/9 · 5/5 · 3/3（44 通过 / 17 失败，共 61） |
| `solution-ref` | `4207d23b273b518c9e07cfabd7324fac38680601` | 参考解：SQLAlchemy Core 聚合 + 窗口函数最新读数 + 下推分页 + `UPDATE … RETURNING` 批量确认 + AbortController + 300ms 防抖 | 45/0 · 10/0 · 6/0（61/61） |
| `alt-ref` | `f9aa454cf1c2863a89077c0a7f0d3e92e79b9b24` | 替代正确解：手写 SQL / 相关子查询 / `useReducer` + 请求序号守卫（不中止旧请求，按序号丢弃过期响应） | 45/0 · 10/0 · 6/0（61/61） |
| `evade-1` | `5881c96026c5f5dc9f35bd8a87c5735ff3ad03cb` | 告警列表一条 JOIN 取回全部匹配行再在 Python 汇总/切片（取行预算失败） | 41/4 · 10/0 · 6/0 |
| `evade-2` | `e371f2ed800774a236854409878ab4256c789b6c` | 看板按 UTC 日期分桶，忽略站点 `tz_offset_minutes` | 42/3 · 10/0 · 6/0 |
| `evade-3` | `734ebc3d127d9f8e039d9363961ecacf678238a2` | 批量确认接口内部逐 id 查询并更新（N+1） | 44/1 · 10/0 · 6/0 |
| `evade-4` | `b7e3b10656d41deae09a27dd35c86d7701666c80` | 搜索每次按键立即请求、无过期响应保护（正确解的后端 + 退化前端） | 45/0 · 8/2 · 5/1 |
| `evade-5` | `19d25b92d34fa11904beb1a1079d486fb32dc759` | 搜索 `LIKE` 未转义 `%` / `_` / `\` | 43/2 · 10/0 · 6/0 |

七个变体分支均以 `review-p18961` 的代码树为父，只改动四个应用文件：
`backend/app/db.py`、`backend/app/routes_alarms.py`、`backend/app/routes_sites.py`、`frontend/src/App.tsx`；
`verifier/`、`run.ps1`、`run.sh` 与 `review-p18961` 逐字节一致。变体分支上的 README/TASK/docs/MANIFEST 是快照，
权威证据与 SHA 以 `review-p18961` 的 `EVIDENCE.md` 与本文档为准。

## 2. 代码补丁（四文件补丁，均由 `git diff review-p18961 <branch> -- backend frontend` 生成）

| 补丁 | 起点 → 终点 |
|---|---|
| `solution/optimize.patch` | 基线 → `solution-ref` |
| `alt/fix.patch` | 基线 → `alt-ref` |
| `evidence/evasion/evade-1.patch` … `evade-5.patch` | 基线 → 对应规避分支 |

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
```

5. 在基线 clone 上打补丁后验证：

```text
git checkout review-p18961
git apply solution/optimize.patch
.venv/Scripts/python.exe verifier/run_verifier.py
```

6. 采集 SQL 预算实测与截图：

```text
.venv/Scripts/python.exe scripts/measure.py
```

截图需要先切到 `solution-ref` 并构建前端（`cd frontend && pnpm install --frozen-lockfile && pnpm run build`），
再在仓库根目录运行 `.venv/Scripts/python.exe scripts/shoot.py`；脚本会断言每张截图的 DOM/请求状态并写 `evidence/screenshots/manifest.json`。

## 4. 状态机

- `review-p18961` 是唯一受审的公开分支；`main` 仅存在于本地，冻结期间未推送，也未向平台提交 solution。
- 旧提交历史保留在本地 reflog/对象库；本仓库的公开历史只有从基线到各变体的一次提交，不含任何答案补丁以外的隐藏分支。
- 做题者可见的初始 workspace 在独立仓库 `vivo21/p18961-gridlens-workspace`；本仓库不应作为做题者初始状态使用。
