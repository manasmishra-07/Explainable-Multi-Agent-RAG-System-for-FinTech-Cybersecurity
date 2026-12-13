$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
Set-Location -LiteralPath $projectRoot
$logRoot = Join-Path $projectRoot '.local-logs'
New-Item -ItemType Directory -Force -Path $logRoot | Out-Null
$docker = 'C:\Program Files\Docker\Docker\resources\bin\docker.exe'
& $docker compose -f docker-compose.yml -f docker-compose.finpay.yml up -d finpay-postgres
if ($LASTEXITCODE -ne 0) { throw 'Start Docker Desktop, wait for its engine, then run this script again.' }
$python = Join-Path $projectRoot '.venv\Scripts\python.exe'
function Start-LocalService($name, $file, $arguments, $directory, $port) {
    if ($port -and (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue)) {
        Write-Host "$name already listening on $port"
        return
    }
    $process = Start-Process -FilePath $file -ArgumentList $arguments -WorkingDirectory $directory -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $logRoot "$name.out.log") -RedirectStandardError (Join-Path $logRoot "$name.err.log")
    Write-Host "$name started (PID $($process.Id))"
}
$env:DJANGO_DEBUG = 'true'
Start-LocalService 'soc' $python '-m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000' $projectRoot 8000
Start-LocalService 'django' $python 'finpay_backend/manage.py runserver 127.0.0.1:8001 --noreload' $projectRoot 8001
$worker = Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'python.exe' -and $_.CommandLine -like '*manage.py deliver_events --watch*' }
if (-not $worker) { Start-LocalService 'events' $python 'finpay_backend/manage.py deliver_events --watch' $projectRoot 0 }
$node = (Get-Command node.exe).Source
Start-LocalService 'soc-ui' $node 'node_modules/vite/bin/vite.js --host 127.0.0.1 --port 5175 --strictPort' (Join-Path $projectRoot 'frontend') 5175
Start-LocalService 'finpay-ui' $node 'node_modules/vite/bin/vite.js --host 127.0.0.1 --port 5176 --strictPort' (Join-Path $projectRoot 'finpay_frontend') 5176
Write-Host 'SOC: http://127.0.0.1:5175/dashboard/evaluation'
Write-Host 'FinPay: http://127.0.0.1:5176'
Write-Host "Service logs: $logRoot"
