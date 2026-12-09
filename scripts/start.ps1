param(
    [switch]$InstallDeps,
    [string]$PythonPath = 'python',
    [string]$PipIndexUrl = 'https://mirrors.aliyun.com/pypi/simple/',
    [switch]$NoBrowser,
    [int]$ApiPort = 5001,
    [int]$WebPort = 8082
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$api = Join-Path $root 'apps\api'
$web = Join-Path $root 'apps\web'
$python = Join-Path $api '.venv\Scripts\python.exe'
$webModules = Join-Path $web 'node_modules'
$apiEnv = Join-Path $api '.env'
$webEnv = Join-Path $web '.env'

function Write-Step([string]$Message) {
    Write-Host ""
    Write-Host "==> $Message" -ForegroundColor Cyan
}

function Test-PortInUse([int]$Port) {
    try {
        $listener = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
        return $null -ne $listener
    } catch {
        $client = New-Object System.Net.Sockets.TcpClient
        try {
            $client.Connect('127.0.0.1', $Port)
            return $true
        } catch {
            return $false
        } finally {
            $client.Dispose()
        }
    }
}

function Wait-HttpOk([string]$Url, [int]$TimeoutSec = 45) {
    $deadline = (Get-Date).AddSeconds($TimeoutSec)
    while ((Get-Date) -lt $deadline) {
        try {
            $response = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 3
            if ($response.StatusCode -ge 200 -and $response.StatusCode -lt 500) {
                return $true
            }
        } catch {
            Start-Sleep -Seconds 1
        }
    }
    return $false
}

Write-Host "林氏智鉴·审监平台 V2 本地启动" -ForegroundColor Green
Write-Host "项目目录: $root"

if (-not (Test-Path $apiEnv)) {
    $example = Join-Path $api '.env.example'
    if (Test-Path $example) {
        Copy-Item $example $apiEnv
        Write-Host "已生成 apps/api/.env，请按需修改 DATABASE_URL 后再启动。" -ForegroundColor Yellow
        exit 1
    }
    throw "缺少 apps/api/.env，请先配置后端环境变量。"
}

if (-not (Test-Path $webEnv)) {
    $webExample = Join-Path $web '.env.example'
    if (Test-Path $webExample) {
        Copy-Item $webExample $webEnv
        Write-Host "已生成 apps/web/.env" -ForegroundColor Yellow
    }
}

$needInstall = $InstallDeps -or (-not (Test-Path $python)) -or (-not (Test-Path $webModules))
if ($needInstall) {
    Write-Step "初始化依赖"
    $bootstrap = Join-Path $PSScriptRoot 'bootstrap.ps1'
    if ($PipIndexUrl) {
        & $bootstrap -PythonPath $PythonPath -PipIndexUrl $PipIndexUrl
    } else {
        & $bootstrap -PythonPath $PythonPath
    }
}

if (-not (Test-Path $python)) {
    throw "后端虚拟环境不存在：$python"
}
if (-not (Test-Path $webModules)) {
    throw "前端依赖不存在，请先执行 scripts\bootstrap.ps1"
}

$apiUrl = "http://127.0.0.1:$ApiPort"
$webUrl = "http://127.0.0.1:$WebPort"
$healthUrl = "$apiUrl/api/v2/health/live"

$apiAlready = Test-PortInUse $ApiPort
$webAlready = Test-PortInUse $WebPort

if (-not $apiAlready) {
    Write-Step "启动后端 ($apiUrl)"
    $apiCommand = @"
`$Host.UI.RawUI.WindowTitle = '审监平台 V2 - 后端 API'
Set-Location '$api'
Write-Host '后端启动中...' -ForegroundColor Cyan
& '$python' manage.py
"@
    Start-Process -FilePath 'powershell.exe' -ArgumentList @(
        '-NoExit',
        '-ExecutionPolicy', 'Bypass',
        '-Command', $apiCommand
    ) | Out-Null
} else {
    Write-Host "检测到端口 $ApiPort 已被占用，跳过后端启动。" -ForegroundColor Yellow
}

if (-not $webAlready) {
    Write-Step "启动前端 ($webUrl)"
    $webCommand = @"
`$Host.UI.RawUI.WindowTitle = '审监平台 V2 - 前端 Web'
Set-Location '$web'
Write-Host '前端启动中...' -ForegroundColor Cyan
npm run dev
"@
    Start-Process -FilePath 'powershell.exe' -ArgumentList @(
        '-NoExit',
        '-ExecutionPolicy', 'Bypass',
        '-Command', $webCommand
    ) | Out-Null
} else {
    Write-Host "检测到端口 $WebPort 已被占用，跳过前端启动。" -ForegroundColor Yellow
}

Write-Step "等待服务就绪"
$apiReady = Wait-HttpOk $healthUrl 60
$webReady = Wait-HttpOk $webUrl 60

if ($apiReady) {
    Write-Host "后端已就绪: $healthUrl" -ForegroundColor Green
} else {
    Write-Host "后端尚未就绪，请查看“审监平台 V2 - 后端 API”窗口日志。" -ForegroundColor Yellow
}

if ($webReady) {
    Write-Host "前端已就绪: $webUrl" -ForegroundColor Green
} else {
    Write-Host "前端尚未就绪，请查看“审监平台 V2 - 前端 Web”窗口日志。" -ForegroundColor Yellow
}

if (-not $NoBrowser -and $webReady) {
    Start-Process $webUrl | Out-Null
}

Write-Host ""
Write-Host "启动完成" -ForegroundColor Green
Write-Host "前端: $webUrl"
Write-Host "后端: $apiUrl"
Write-Host "健康检查: $healthUrl"
Write-Host "停止服务：关闭对应的后端/前端 PowerShell 窗口即可。"
