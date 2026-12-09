# 兼容旧入口：转发到一键启动脚本
param(
    [switch]$InstallDeps,
    [string]$PythonPath = 'python',
    [string]$PipIndexUrl = 'https://mirrors.aliyun.com/pypi/simple/',
    [switch]$NoBrowser,
    [int]$ApiPort = 5001,
    [int]$WebPort = 8082
)

& "$PSScriptRoot\start.ps1" @PSBoundParameters
