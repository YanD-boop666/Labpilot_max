<#
.SYNOPSIS
    LabPilot 离线环境准备（提前打包好环境，比赛前一晚跑一次）。
.DESCRIPTION
    安装后端依赖 → 构建前端 dist → 启动 Ollama → 拉取文本/视觉模型。
    模型约 11 GB，务必提前下载，不要留到现场。
.EXAMPLE
    .\prepare-offline.ps1
.EXAMPLE
    .\prepare-offline.ps1 -TextModel qwen2.5:3b -VisionModel qwen2.5vl:3b
#>
[CmdletBinding()]
param(
    [string]$TextModel = 'qwen3.5:2b',
    [string]$VisionModel = 'qwen2.5vl:3b',
    [switch]$SkipModels
)

# 老终端可能没继承后设置的环境变量，这里补一次，保证模型库路径一致
if (-not $env:OLLAMA_MODELS) {
    $persisted = [Environment]::GetEnvironmentVariable('OLLAMA_MODELS', 'User')
    if ($persisted) { $env:OLLAMA_MODELS = $persisted }
}
if ($env:OLLAMA_MODELS) { Write-Host "模型库目录：$env:OLLAMA_MODELS" -ForegroundColor DarkGray }

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$backend = Join-Path $root 'backend'
$frontend = Join-Path $root 'frontend'
$python = Join-Path $backend '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) {
    Write-Host '未找到 backend/.venv，正在创建 ...' -ForegroundColor Yellow
    & python -m venv (Join-Path $backend '.venv')
    if ($LASTEXITCODE -ne 0) { Write-Host '创建 venv 失败，请确认已安装 Python 3.11+' -ForegroundColor Red; exit 1 }
    $python = Join-Path $backend '.venv\Scripts\python.exe'
}

Write-Host '== 1/4 安装后端依赖 ==' -ForegroundColor Cyan
& $python -m pip install -q --upgrade pip
& $python -m pip install -r (Join-Path $backend 'requirements.txt')
if ($LASTEXITCODE -ne 0) { Write-Host '依赖安装失败' -ForegroundColor Red; exit 1 }

Write-Host '== 2/4 构建前端 dist ==' -ForegroundColor Cyan
Push-Location $frontend
try {
    if (-not (Test-Path (Join-Path $frontend 'node_modules'))) { & pnpm install }
    & pnpm build
    if ($LASTEXITCODE -ne 0) { Write-Host '前端构建失败' -ForegroundColor Red; exit 1 }
} finally { Pop-Location }

Write-Host '== 3/4 启动 Ollama ==' -ForegroundColor Cyan
$ollama = Get-Command ollama -ErrorAction SilentlyContinue
if (-not $ollama) {
    Write-Host '未找到 ollama 命令。请先安装：https://ollama.com/download' -ForegroundColor Red
    exit 1
}
$ready = $false
try { Invoke-WebRequest 'http://127.0.0.1:11434/api/tags' -TimeoutSec 2 -UseBasicParsing | Out-Null; $ready = $true } catch {}
if (-not $ready) {
    Start-Process -FilePath $ollama.Source -ArgumentList 'serve' -WindowStyle Hidden | Out-Null
    for ($i = 0; $i -lt 30; $i++) {
        Start-Sleep -Milliseconds 500
        try { Invoke-WebRequest 'http://127.0.0.1:11434/api/tags' -TimeoutSec 1 -UseBasicParsing | Out-Null; $ready = $true; break } catch {}
    }
}
if ($ready) { Write-Host 'Ollama 已就绪' -ForegroundColor Green }
else { Write-Host 'Ollama 启动失败' -ForegroundColor Red; exit 1 }

Write-Host '== 4/4 拉取模型 ==' -ForegroundColor Cyan
if ($SkipModels) {
    Write-Host '已跳过模型下载（-SkipModels）' -ForegroundColor Yellow
} else {
    Write-Host '当前已下载的模型：' -ForegroundColor DarkGray
    & ollama list
    if ($TextModel) {
        Write-Host "拉取文本模型 $TextModel ..." -ForegroundColor Yellow
        & ollama pull $TextModel
    }
    if ($VisionModel) {
        Write-Host "拉取视觉模型 $VisionModel ..." -ForegroundColor Yellow
        & ollama pull $VisionModel
    } else {
        Write-Host '未指定视觉模型：看图功能会走云端。想全离线请用 -VisionModel <标签> 再跑一次。' -ForegroundColor Yellow
    }
}

Write-Host ''
Write-Host '环境准备完成。接下来：' -ForegroundColor Green
Write-Host "  1) 确认 backend/.env 里 AI_LOCAL_TEXT_MODEL=$TextModel、AI_LOCAL_VISION_MODEL=$VisionModel" -ForegroundColor Gray
Write-Host '  2) 运行 .\check-offline.ps1 自检' -ForegroundColor Gray
Write-Host '  3) 现场运行 .\start.ps1' -ForegroundColor Gray
