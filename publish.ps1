param([string]$Name = "relay-ndr-rescue")
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if ($Name -notmatch '^[a-zA-Z0-9][a-zA-Z0-9_.-]+$') { throw 'Invalid repository name' }
gh auth status
if ($LASTEXITCODE) { throw "Run gh auth login first" }
if (Test-Path .git) { throw "Use a clean extracted folder for a new repo" }
git init -b main
if ($LASTEXITCODE) { throw "Git init failed" }
git add challenge.py verify_race.py readiness.py tests/challenge.txt .gitignore .vercelignore .python-version .env.example .github README.md assets speech/server.py speech/requirements.txt intelligence.py docs tests/test_scenarios.py tests/test_relay.py requirements.txt brands.json desk.html app.py agent.py language.py channels.py storage.py tms.py import_pilot.py evaluate.py configure_telegram.py setup_project.py sandbox_smoke.py publish.ps1 run.ps1
if ($LASTEXITCODE) { throw "Staging failed" }
git diff --cached --stat
if ((Read-Host "This publishes the staged files publicly. Type PUBLIC to continue") -ne "PUBLIC") { exit }
git commit -m "Build Relay multilingual delivery recovery pilot"
if ($LASTEXITCODE) { throw "Commit failed" }
gh repo create $Name --public --source=. --remote=origin --push
