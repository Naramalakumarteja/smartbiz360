param([string]$PostgresHome = '')
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
if (!$PostgresHome) {
    $workspaceRoot = Split-Path (Split-Path $projectRoot -Parent) -Parent
    $PostgresHome = Join-Path $workspaceRoot 'work/postgres'
}
$ctl = Join-Path $PostgresHome 'pgsql/bin/pg_ctl.exe'
$cluster = Join-Path $PostgresHome 'cluster'
if (!(Test-Path -LiteralPath $ctl) -or !(Test-Path -LiteralPath "$cluster/PG_VERSION")) {
    throw 'Local PostgreSQL installation not found. Supply -PostgresHome or start your configured PostgreSQL server.'
}
& $ctl -D $cluster status
if ($LASTEXITCODE -eq 0) {
    & (Join-Path $PostgresHome 'pgsql/bin/pg_isready.exe') -h 127.0.0.1 -p 55432 -t 3
    if ($LASTEXITCODE -ne 0) { throw 'PostgreSQL process exists but is not reachable from this session. Use a normal host PowerShell session.' }
    exit 0
}
if (Test-Path -LiteralPath (Join-Path $cluster 'postmaster.pid')) {
    throw 'A PostgreSQL PID file exists but this session cannot verify the process. Do not start a second server on this cluster; inspect it from normal host PowerShell.'
}
$arguments = "-D `"$cluster`" -l `"$PostgresHome/server.log`" -o `"-h 127.0.0.1 -p 55432`" -w start"
$process = Start-Process -FilePath $ctl -ArgumentList $arguments -WindowStyle Hidden -PassThru
# Wait only for pg_ctl; PowerShell -Wait also waits for the persistent server child.
if (!$process.WaitForExit(30000)) { throw 'PostgreSQL startup timed out; inspect work/postgres/server.log.' }
if ($process.ExitCode -ne 0) { throw 'PostgreSQL startup failed; inspect work/postgres/server.log.' }
& (Join-Path $PostgresHome 'pgsql/bin/pg_isready.exe') -h 127.0.0.1 -p 55432 -t 3
if ($LASTEXITCODE -ne 0) { throw 'PostgreSQL started but is not reachable from this session. Inspect the runtime log and host network access.' }
Write-Host 'PostgreSQL is ready on 127.0.0.1:55432.'
