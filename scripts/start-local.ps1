param([string]$Python = 'python')
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
Set-Location $projectRoot
if (!(Test-Path '.venv/Scripts/python.exe')) {
    & $Python -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Python virtual environment setup failed' }
}
$runtime = Join-Path $projectRoot '.venv/Scripts/python.exe'
& $runtime -m pip install -r backend/requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed' }
& $runtime scripts/init_env.py
if (Select-String -Path '.env' -Pattern '^DATABASE_URL=.*@127\.0\.0\.1:55432/smartbiz' -Quiet) {
    & powershell -ExecutionPolicy Bypass -File scripts/start-postgres.ps1
    if ($LASTEXITCODE -ne 0) { throw 'Local PostgreSQL startup failed' }
}
& $runtime -m alembic -c backend/alembic.ini upgrade head
if ($LASTEXITCODE -ne 0) { throw 'Migration failed' }
& $runtime -m database.seed
if ($LASTEXITCODE -ne 0) { throw 'Seeding failed' }
& $runtime -m ml.pipeline train --output data/model-training.json
if ($LASTEXITCODE -ne 0) { throw 'Model training failed' }
Push-Location frontend
npm.cmd ci
if ($LASTEXITCODE -ne 0) { throw 'Frontend installation failed' }
Pop-Location
$backend = Start-Process -FilePath $runtime -ArgumentList '-m','uvicorn','backend.app.main:app','--host','127.0.0.1','--port','8000' -WorkingDirectory $projectRoot -WindowStyle Hidden -RedirectStandardOutput "$projectRoot/data/backend.log" -RedirectStandardError "$projectRoot/data/backend-error.log" -PassThru
$node = (Get-Command node).Source
$frontend = Start-Process -FilePath $node -ArgumentList 'node_modules/vite/bin/vite.js','--host','127.0.0.1','--port','5173' -WorkingDirectory "$projectRoot/frontend" -WindowStyle Hidden -RedirectStandardOutput "$projectRoot/data/frontend.log" -RedirectStandardError "$projectRoot/data/frontend-error.log" -PassThru
@{backend=$backend.Id;frontend=$frontend.Id} | ConvertTo-Json | Set-Content data/processes.json
Write-Host 'Started at http://localhost:5173. API: http://127.0.0.1:8000/docs'
Write-Host 'Login: admin@nexora.demo; password: SEED_PASSWORD in .env'
Write-Host "Process IDs: backend $($backend.Id), frontend $($frontend.Id). Check data/*-error.log for startup errors."
