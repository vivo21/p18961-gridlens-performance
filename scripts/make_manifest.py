"""Generate or check MANIFEST.sha256 for the tracked files of the current git checkout.

Usage (repository root):
    python scripts/make_manifest.py
    python scripts/make_manifest.py --check
"""
from __future__ import annotations

import argparse
import hashlib
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "MANIFEST.sha256"
# The manifest cannot hash itself, and the manifest-check log is the output of
# checking this very manifest, so both are excluded from the entry set.
EXCLUDED = {"MANIFEST.sha256", "evidence/manifest-check.txt"}


def tracked_files() -> list[str]:
    completed = subprocess.run(
        ["git", "-C", str(ROOT), "ls-files", "-z"], capture_output=True, check=True
    )
    names = completed.stdout.decode("utf-8").split("\0")
    return sorted(name for name in names if name and name not in EXCLUDED)


def digest(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def generate() -> int:
    lines = [f"{digest(ROOT / name)}  {name}" for name in tracked_files()]
    MANIFEST.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"manifest entries={len(lines)} written={MANIFEST.name}")
    return 0


def check() -> int:
    if not MANIFEST.exists():
        print("MANIFEST.sha256 is missing")
        return 1
    expected = {}
    for line in MANIFEST.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        sha, name = line.split("  ", 1)
        expected[name] = sha
    actual_files = set(tracked_files())
    bad = 0
    checked = 0
    for name in sorted(actual_files | set(expected)):
        path = ROOT / name
        if name not in actual_files:
            print(f"MISSING_FROM_TREE {name}")
            bad += 1
            continue
        if name not in expected:
            print(f"MISSING_FROM_MANIFEST {name}")
            bad += 1
            continue
        checked += 1
        if digest(path) != expected[name]:
            print(f"HASH_MISMATCH {name}")
            bad += 1
    print(f"manifest entries={len(expected)} tracked={len(actual_files)} checked={checked} bad={bad}")
    print("manifest-check=" + ("PASS" if bad == 0 else "FAIL"))
    return 0 if bad == 0 else 1


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    return check() if args.check else generate()


if __name__ == "__main__":
    raise SystemExit(main())
