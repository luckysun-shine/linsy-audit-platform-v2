$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$api = Join-Path $root 'apps\api'
$web = Join-Path $root 'apps\web'
$python = Join-Path $api '.venv\Scripts\python.exe'

if (-not (Test-Path $python)) {
    throw '后端虚拟环境不存在，请先按照 README 完成安装。'
}
if (-not (Test-Path (Join-Path $web 'node_modules'))) {
    throw '前端依赖不存在，请先在 apps/web 执行 npm ci。'
}

Start-Process -FilePath $python -ArgumentList 'manage.py' -WorkingDirectory $api -WindowStyle Hidden
Start-Process -FilePath 'npm.cmd' -ArgumentList 'run','dev' -WorkingDirectory $web -WindowStyle Hidden
Write-Host '后端：http://127.0.0.1:5001'
Write-Host '前端：http://127.0.0.1:8082'

