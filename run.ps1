param([switch]$Sandbox)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (!(Test-Path ".venv/Scripts/python.exe")) {
    py -3.12 -m venv .venv
    if ($LASTEXITCODE) { throw "Install Python 3.12 and its py launcher." }
}
$python = ".venv/Scripts/python.exe"
& $python -m pip install -r requirements.txt
if ($LASTEXITCODE) { throw "Installation failed" }
& $python -m unittest discover -s tests
if ($LASTEXITCODE) { throw "Tests failed" }
if (!(Test-Path ".env")) {
    if ($Sandbox) { & $python setup_project.py --sandbox }
    else { & $python setup_project.py }
    if ($LASTEXITCODE) { throw "Setup failed. Retry or run without -Sandbox for local demo." }
}
if ($Sandbox -and !(Select-String -Path .env -Pattern '^TMS_API_KEY=.+' -Quiet)) {
    throw "Existing .env preserved. Add TMS_API_KEY as shown in docs/deploy.md."
}
Write-Host "Open http://127.0.0.1:8000 and use OPS_TOKEN from the private .env. Keep this window open."
& $python -m uvicorn app:app --host 127.0.0.1 --port 8000 --no-access-log
