param(
    [string]$PythonPath = 'python',
    [string]$PipIndexUrl = ''
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$api = Join-Path $root 'apps\api'
$web = Join-Path $root 'apps\web'
$venvPython = Join-Path $api '.venv\Scripts\python.exe'

if (-not (Test-Path $venvPython)) {
    & $PythonPath -m venv (Join-Path $api '.venv')
}

$pipArgs = @('-m', 'pip', 'install', '-r', (Join-Path $api 'requirements-dev.txt'))
if ($PipIndexUrl) {
    $pipArgs = @('-m', 'pip', 'install', '-i', $PipIndexUrl, '-r', (Join-Path $api 'requirements-dev.txt'))
}
& $venvPython @pipArgs

Push-Location $web
try {
    npm ci
} finally {
    Pop-Location
}

Write-Host '项目依赖初始化完成。'
Write-Host '执行 start.cmd 或 scripts\start.ps1 可启动前后端。'

