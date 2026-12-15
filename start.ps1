<#
.SYNOPSIS
    LabPilot 本地一键启动（L0 离线演示）。
.DESCRIPTION
    检查环境 → 确保依赖与 dist → 尽量拉起 Ollama → 启动后端 → 自动打开浏览器。
    全程只监听本机，不依赖外网。
.EXAMPLE
    .\start.ps1
.EXAMPLE
    .\start.ps1 -Lan          # 同一 WiFi 下手机/评委也能访问
.EXAMPLE
    .\start.ps1 -Port 8001
#>
[CmdletBinding()]
param(
    [int]$Port = 8000,
    [switch]$Lan,
    [switch]$NoBuild,
    [switch]$Offline
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$backend = Join-Path $root 'backend'
$frontend = Join-Path $root 'frontend'
$python = Join-Path $backend '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { $python = 'python' }
$bindHost = if ($Lan) { '0.0.0.0' } else { '127.0.0.1' }

function Step([string]$n, [string]$msg, [string]$color = 'Cyan') {
    Write-Host "[$n/4] $msg" -ForegroundColor $color
}

Write-Host ''
Write-Host '  LabPilot 本地启动 · 离线演示' -ForegroundColor Cyan
Write-Host '  ---------------------------' -ForegroundColor DarkGray

if (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue) {
    Write-Host "端口 $Port 已被占用：先关掉占用进程，或运行 .\start.ps1 -Port 8001" -ForegroundColor Red
    exit 1
}

# 1) 前端产物
$indexFile = Join-Path $frontend 'dist\index.html'
if (-not (Test-Path $indexFile)) {
    if ($NoBuild) { Write-Host '缺少 frontend/dist，且指定了 -NoBuild' -ForegroundColor Red; exit 1 }
    Step 1 '构建前端（首次启动需要 1 分钟左右）...' 'Yellow'
    Push-Location $frontend
    try {
        & pnpm build
        if ($LASTEXITCODE -ne 0) { throw 'pnpm build 失败' }
    } finally { Pop-Location }
} else {
    Step 1 '前端产物已就绪' 'Green'
}

# 2) 后端依赖
& $python -c "import fastapi, uvicorn" 2>$null
if ($LASTEXITCODE -ne 0) {
    Step 2 '安装后端依赖 ...' 'Yellow'
    & $python -m pip install -r (Join-Path $backend 'requirements.txt')
    if ($LASTEXITCODE -ne 0) { Write-Host '依赖安装失败，请检查网络或离线 wheels' -ForegroundColor Red; exit 1 }
}
Step 2 '后端依赖已就绪' 'Green'

# 3) Ollama（离线模型）
# 老终端没继承后设置的 OLLAMA_MODELS 时，这里补一次，避免 Ollama 去默认目录找不到模型
if (-not $env:OLLAMA_MODELS) {
    $persisted = [Environment]::GetEnvironmentVariable('OLLAMA_MODELS', 'User')
    if ($persisted) { $env:OLLAMA_MODELS = $persisted }
}
$ollamaReady = $false
try { Invoke-WebRequest 'http://127.0.0.1:11434/api/tags' -TimeoutSec 2 -UseBasicParsing | Out-Null; $ollamaReady = $true } catch {}
if (-not $ollamaReady) {
    $ollama = Get-Command ollama -ErrorAction SilentlyContinue
    if ($ollama) {
        Step 3 '启动 Ollama ...' 'Yellow'
        Start-Process -FilePath $ollama.Source -ArgumentList 'serve' -WindowStyle Hidden | Out-Null
        for ($i = 0; $i -lt 24; $i++) {
            Start-Sleep -Milliseconds 500
            try { Invoke-WebRequest 'http://127.0.0.1:11434/api/tags' -TimeoutSec 1 -UseBasicParsing | Out-Null; $ollamaReady = $true; break } catch {}
        }
    }
}
if ($ollamaReady) {
    Step 3 'Ollama 在线，本地模型可用' 'Green'
} else {
    Step 3 'Ollama 未运行：Agent 自动降级到云端或规则兜底（判定标准不变）' 'Yellow'
}

# 4) 启动后端并打开浏览器
$env:LABPILOT_HOST = $bindHost
$env:LABPILOT_PORT = "$Port"
if ($Offline) {
    # 全离线模式：强制走本机模型（诊断约 60–90 秒，仅供断网演练/应急）
    $env:AI_PROVIDER = 'local'
    Write-Host '      [离线模式] 强制使用本机 Ollama 模型，响应会明显变慢' -ForegroundColor Yellow
}
$url = "http://127.0.0.1:$Port/"
Step 4 "启动后端 http://${bindHost}:$Port/  （Ctrl+C 停止）" 'Yellow'
Write-Host '      健康自检：' -NoNewline -ForegroundColor DarkGray
Write-Host "${url}api/v1/health" -ForegroundColor DarkGray
Write-Host ''

$watcher = Start-Job -ScriptBlock {
    param($target)
    for ($i = 0; $i -lt 80; $i++) {
        try {
            Invoke-WebRequest ($target + 'api/v1/health') -TimeoutSec 1 -UseBasicParsing | Out-Null
            Start-Process $target
            break
        } catch { Start-Sleep -Milliseconds 400 }
    }
} -ArgumentList $url

Push-Location $backend
try {
    & $python run.py
} finally {
    Pop-Location
    Stop-Job $watcher -ErrorAction SilentlyContinue
    Remove-Job $watcher -Force -ErrorAction SilentlyContinue
    Write-Host 'LabPilot 已停止' -ForegroundColor DarkGray
}
