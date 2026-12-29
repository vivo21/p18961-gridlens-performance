"""Unified GridLens verifier runner.

Usage (from the repository root, inside the virtual environment):
    python verifier/run_verifier.py
    python verifier/run_verifier.py --backend-only
    python verifier/run_verifier.py --frontend-only
    python verifier/run_verifier.py --e2e-only --skip-frontend-build

Environment overrides:
    GRIDLENS_NODE     path to the node executable (default: node on PATH)
    GRIDLENS_PNPM     path to pnpm, pnpm.cmd or pnpm.cjs (default: pnpm on PATH)
    GRIDLENS_BROWSER  path to a Chromium-based browser executable for E2E
"""
from __future__ import annotations

import argparse
import os
import pathlib
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"


def find_node() -> str:
    override = os.environ.get("GRIDLENS_NODE")
    if override:
        return override
    found = shutil.which("node")
    if found:
        return found
    raise SystemExit("node executable not found; install Node.js 20+ or set GRIDLENS_NODE")


def find_pnpm() -> str:
    override = os.environ.get("GRIDLENS_PNPM")
    if override:
        return override
    found = shutil.which("pnpm")
    if found:
        return found
    raise SystemExit("pnpm not found; install pnpm or set GRIDLENS_PNPM to pnpm/pnpm.cmd/pnpm.cjs")


def tool_env(node: str) -> dict[str, str]:
    env = os.environ.copy()
    node_dir = str(pathlib.Path(node).resolve().parent)
    env["PATH"] = node_dir + os.pathsep + env.get("PATH", "")
    env.setdefault("GRIDLENS_AUTOSEED", "0")
    return env


def pnpm_argv(node: str, pnpm: str) -> list[str]:
    lower = pnpm.lower()
    if lower.endswith((".cjs", ".js")):
        return [node, pnpm]
    if os.name == "nt" and lower.endswith((".cmd", ".bat")):
        return ["cmd", "/c", pnpm]
    return [pnpm]


def run(label: str, argv: list[str], cwd: pathlib.Path, env: dict[str, str]) -> int:
    print(f"\n===== {label} =====")
    print("+ " + " ".join(str(part) for part in argv))
    sys.stdout.flush()
    completed = subprocess.run(argv, cwd=str(cwd), env=env)
    print(f"----- {label}: exit {completed.returncode} -----")
    sys.stdout.flush()
    return completed.returncode


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the GridLens verifier suites")
    parser.add_argument("--backend-only", action="store_true")
    parser.add_argument("--frontend-only", action="store_true")
    parser.add_argument("--e2e-only", action="store_true")
    parser.add_argument("--skip-frontend-build", action="store_true", help="reuse the existing frontend/dist for E2E")
    parser.add_argument("--skip-install", action="store_true", help="skip pnpm install --frozen-lockfile")
    args = parser.parse_args()

    any_specific = args.backend_only or args.frontend_only or args.e2e_only
    run_backend = args.backend_only or not any_specific
    run_frontend = args.frontend_only or not any_specific
    run_e2e = args.e2e_only or not any_specific

    results: dict[str, int] = {}

    if run_backend:
        results["backend"] = run(
            "backend verifier (pytest)",
            [sys.executable, "-m", "pytest", "verifier", "--ignore=verifier/e2e", "-q", "-p", "no:cacheprovider"],
            ROOT,
            os.environ.copy(),
        )

    if run_frontend or run_e2e:
        node = find_node()
        pnpm = find_pnpm()
        env = tool_env(node)
        base = pnpm_argv(node, pnpm)
        if not args.skip_install:
            results["pnpm-install"] = run("pnpm install --frozen-lockfile", base + ["install", "--frozen-lockfile"], FRONTEND, env)
            if results["pnpm-install"] != 0:
                print("pnpm install failed; aborting remaining suites")
                return 1
        if run_frontend:
            results["frontend"] = run(
                "frontend verifier (vitest + jsdom)",
                base + ["exec", "vitest", "run", "--config", "vitest.verifier.config.ts"],
                FRONTEND,
                env,
            )
        if run_e2e:
            if not args.skip_frontend_build:
                results["frontend-build"] = run("frontend build", base + ["run", "build"], FRONTEND, env)
                if results["frontend-build"] != 0:
                    print("frontend build failed; aborting E2E")
                    return 1
            results["e2e"] = run(
                "browser E2E verifier (Playwright + FastAPI subprocess)",
                [sys.executable, "-m", "pytest", "verifier/e2e", "-q", "-p", "no:cacheprovider"],
                ROOT,
                env,
            )

    print("\n===== verifier summary =====")
    failed = 0
    for name, code in results.items():
        print(f"{name}: {'PASS' if code == 0 else 'FAIL'} (exit {code})")
        if code != 0:
            failed += 1
    print("RESULT:", "ALL SUITES PASSED" if failed == 0 else f"{failed} suite(s)/step(s) failed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
