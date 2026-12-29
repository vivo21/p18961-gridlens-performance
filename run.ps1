$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

if (-not (Test-Path '.venv\Scripts\python.exe')) {
    python -m venv .venv
}
& '.\.venv\Scripts\python.exe' -m pip install -q -r 'verifier\requirements.txt'
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

& '.\.venv\Scripts\python.exe' 'verifier\run_verifier.py' @args
exit $LASTEXITCODE
