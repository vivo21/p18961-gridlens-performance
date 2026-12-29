#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -x ".venv/bin/python" ] && [ ! -x ".venv/Scripts/python.exe" ]; then
  python3 -m venv .venv
fi
if [ -x ".venv/bin/python" ]; then
  PY=".venv/bin/python"
else
  PY=".venv/Scripts/python.exe"
fi

"$PY" -m pip install -q -r verifier/requirements.txt
"$PY" verifier/run_verifier.py "$@"
