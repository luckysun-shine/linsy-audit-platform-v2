param(
    [switch]$InstallDeps,
    [string]$PythonPath = 'python',
    [string]$PipIndexUrl = 'https://mirrors.aliyun.com/pypi/simple/',
    [switch]$NoBrowser,
    [int]$ApiPort = 5001,
    [int]$WebPort = 8082
)

& "$PSScriptRoot\scripts\start.ps1" @PSBoundParameters
