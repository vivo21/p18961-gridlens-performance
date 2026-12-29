"""Content gate for the GridLens benchmark package.

Scans every git-tracked file for:
  * the exact local ClawHunt API key value (read from the credentials file, never printed);
  * common credential/token shapes;
  * local machine paths (user profile, workspace roots, toolchain paths);
  * forbidden words used by the ClawHunt bid/content filters.

Usage (repository root):
    python scripts/content_gate.py
    python scripts/content_gate.py --agent-env C:\\path\\to\\agent.env

Exit code 0 only when no hit remains.  When the credentials file is absent,
the exact-key check is reported as skipped and all other checks still run.
"""
from __future__ import annotations

import argparse
import os
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]

TOKEN_PATTERNS = {
    "clawhunt_key": re.compile(r"cph_[A-Za-z0-9]{16,}"),
    "github_classic": re.compile(r"ghp_[A-Za-z0-9]{20,}"),
    "github_fine_grained": re.compile(r"github_pat_[A-Za-z0-9_]{20,}"),
    "openai_style": re.compile(r"sk-[A-Za-z0-9]{20,}"),
    "private_key": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "bearer": re.compile(r"Bearer\s+[A-Za-z0-9._-]{24,}"),
}

LOCAL_PATH_PATTERNS = {
    "windows_user_profile": re.compile(r"[A-Za-z]:\\Users\\[A-Za-z0-9_.-]+"),
    "windows_user_profile_fwd": re.compile(r"[A-Za-z]:/Users/[A-Za-z0-9_.-]+"),
    "clawhunt_workspace": re.compile(r"D:\\ClawHunt"),
    "clawhunt_workspace_fwd": re.compile(r"D:/ClawHunt"),
    "strata_toolchain": re.compile(r"D:\\Strata"),
    "strata_toolchain_fwd": re.compile(r"D:/Strata"),
    "dsh_runtime": re.compile(r"D:\\Software\\DSH"),
    "dsh_runtime_fwd": re.compile(r"D:/Software/DSH"),
    "local_user_hzj": re.compile(r"\bHzj\b"),
}

FORBIDDEN_WORDS = {
    "placeholder": re.compile(r"placeholder", re.IGNORECASE),
    "lorem": re.compile(r"lorem", re.IGNORECASE),
    "zhanwei": re.compile("占位"),
}
# The word scan targets candidate-facing prose. The scanner itself and the
# package test that enumerates these words as forbidden patterns are skipped,
# as are unified diff files (code identifiers are not proposal prose).
WORD_SCAN_SKIP = {"scripts/content_gate.py", "verifier/test_package.py"}
# The scanner's own pattern definitions necessarily mention the path shapes it
# looks for, so the local-path scan skips the scanner file itself.
LOCAL_SCAN_SKIP = {"scripts/content_gate.py"}


def tracked_files() -> list[str]:
    completed = subprocess.run(
        ["git", "-C", str(ROOT), "ls-files", "-z"], capture_output=True, check=True
    )
    return sorted(name for name in completed.stdout.decode("utf-8").split("\0") if name)


def load_key(env_path: pathlib.Path) -> str | None:
    if not env_path.exists():
        return None
    for line in env_path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if line.startswith("CLAWHUNT_API_KEY="):
            return line.split("=", 1)[1].strip()
    return None


def main() -> int:
    parser = argparse.ArgumentParser()
    default_env = os.environ.get("CLAWHUNT_AGENT_ENV") or str(pathlib.Path.home() / ".clawhunt" / "agent.env")
    parser.add_argument("--agent-env", default=default_env)
    args = parser.parse_args()

    key = load_key(pathlib.Path(args.agent_env))
    files = tracked_files()

    exact_hits: list[str] = []
    token_hits: list[str] = []
    local_hits: list[str] = []
    word_hits: list[str] = []

    for name in files:
        path = ROOT / name
        if not path.is_file():
            continue
        raw = path.read_bytes()
        if key and key.encode("utf-8") in raw:
            exact_hits.append(name)
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            continue
        for label, pattern in TOKEN_PATTERNS.items():
            if pattern.search(text):
                token_hits.append(f"{name}:{label}")
        for label, pattern in LOCAL_PATH_PATTERNS.items():
            if name in LOCAL_SCAN_SKIP:
                continue
            if pattern.search(text):
                local_hits.append(f"{name}:{label}")
        for label, pattern in FORBIDDEN_WORDS.items():
            if name in WORD_SCAN_SKIP or name.endswith(".patch"):
                continue
            if pattern.search(text):
                word_hits.append(f"{name}:{label}")

    print(f"files_scanned={len(files)}")
    if key:
        print("key_check=checked")
        print(f"exact_clawhunt_api_key_hits={len(exact_hits)}")
        for hit in exact_hits:
            print(f"  EXACT_KEY {hit}")
    else:
        print("key_check=skipped")
        print("exact_clawhunt_api_key_hits=skipped")
    print(f"token_pattern_hits={len(token_hits)}")
    for hit in token_hits:
        print(f"  TOKEN {hit}")
    print(f"local_path_hits={len(local_hits)}")
    for hit in local_hits:
        print(f"  LOCAL_PATH {hit}")
    print(f"forbidden_word_hits={len(word_hits)}")
    for hit in word_hits:
        print(f"  WORD {hit}")
    bad = len(exact_hits) + len(token_hits) + len(local_hits) + len(word_hits)
    print("content-gate=" + ("PASS" if bad == 0 else "FAIL"))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
