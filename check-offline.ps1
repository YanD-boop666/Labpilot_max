<#
.SYNOPSIS
    LabPilot 上场前自检（演示前 10 分钟跑一遍）。
.DESCRIPTION
    逐项检查：Python 依赖、前端产物、.env 配置、Ollama 与模型、执行沙箱、后端存活、证据链路。
    需要后端已经在运行（先执行 .\start.ps1）。
.EXAMPLE
    .\check-offline.ps1
#>
[CmdletBinding()]
param([int]$Port = 8000)

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$backend = Join-Path $root 'backend'
$frontend = Join-Path $root 'frontend'
$python = Join-Path $backend '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { $python = 'python' }

$script:passed = 0
$script:failed = 0

function Check([string]$name, [bool]$ok, [string]$detail = '') {
    if ($ok) {
        Write-Host ("  [OK]   " + $name) -ForegroundColor Green
        $script:passed++
    } else {
        $text = "  [FAIL] $name"
        if ($detail) { $text += "  -> $detail" }
        Write-Host $text -ForegroundColor Red
        $script:failed++
    }
}

function EnvValue([string]$name) {
    $file = Join-Path $backend '.env'
    if (-not (Test-Path $file)) { return '' }
    $line = Get-Content $file -Encoding utf8 | Where-Object { $_ -match ('^\s*' + $name + '\s*=') } | Select-Object -First 1
    if (-not $line) { return '' }
    return ($line -replace ('^\s*' + $name + '\s*=\s*'), '').Trim()
}

Write-Host ''
Write-Host 'LabPilot 离线自检' -ForegroundColor Cyan
Write-Host '-----------------' -ForegroundColor DarkGray

# 1) 依赖
& $python -c "import fastapi, uvicorn, dotenv, pypdf, docx, multipart" 2>$null
Check '后端依赖完整' ($LASTEXITCODE -eq 0) '运行 prepare-offline.ps1'

# 2) 前端产物
$indexFile = Join-Path $frontend 'dist\index.html'
Check '前端 dist 已构建' (Test-Path $indexFile) '运行 pnpm build'

# 3) .env 配置
$envFile = Join-Path $backend '.env'
Check 'backend/.env 存在' (Test-Path $envFile) '从 .env.offline.example 复制'
$localBase = EnvValue 'AI_LOCAL_BASE_URL'
$textModel = EnvValue 'AI_LOCAL_TEXT_MODEL'
$visionModel = EnvValue 'AI_LOCAL_VISION_MODEL'
Check '已配置本地模型地址' ($localBase -ne '') 'AI_LOCAL_BASE_URL 为空：离线演示需要它（只用云端可忽略）'
Check 'AI_PROVIDER 已设置' ((EnvValue 'AI_PROVIDER') -ne '') '为空时默认 auto（本地优先）'
Check 'LABPILOT_DEMO_MODE 为 0' ((EnvValue 'LABPILOT_DEMO_MODE') -ne '1') '演示请关掉写死的演示模式'

# 4) Ollama 与模型
$tags = @()
try {
    $resp = Invoke-WebRequest 'http://127.0.0.1:11434/api/tags' -TimeoutSec 3 -UseBasicParsing
    $json = $resp.Content | ConvertFrom-Json
    $tags = @($json.models | ForEach-Object { $_.name })
    Check 'Ollama 在运行' $true
} catch {
    Check 'Ollama 在运行' $false '先启动 Ollama（start.ps1 会尝试拉起）'
}
if ($tags.Count -gt 0) {
    if ($textModel) { Check "文本模型已下载 $textModel" ($tags -contains $textModel) ("已下载：" + ($tags -join ', ')) }
    if ($visionModel) { Check "视觉模型已下载 $visionModel" ($tags -contains $visionModel) ("已下载：" + ($tags -join ', ')) }
} else {
    Write-Host '  [跳过] 模型文件检查（Ollama 未运行时无法列出模型）' -ForegroundColor Yellow
    $store = if ($env:OLLAMA_MODELS) { $env:OLLAMA_MODELS } else { [Environment]::GetEnvironmentVariable('OLLAMA_MODELS', 'User') }
    if ($store -and (Test-Path (Join-Path $store 'manifests'))) {
        $found = Get-ChildItem (Join-Path $store 'manifests\registry.ollama.ai\library') -Directory -ErrorAction SilentlyContinue | ForEach-Object { $_.Name }
        if ($found) { Write-Host ("         模型库 $store 里已有：" + ($found -join ', ')) -ForegroundColor DarkGray }
    }
}

# 5) 执行沙箱解释器（用退出码判断，避免捕获含中文的路径）
Push-Location $backend
try {
    & $python -c "import subprocess, sys; sys.path.insert(0,''); from app.services.executor import resolve_python; sys.exit(subprocess.call([resolve_python(), '-c', 'import cv2, numpy']))" 2>$null
    Check '执行解释器含 numpy/opencv' ($LASTEXITCODE -eq 0) 'pip install numpy opencv-python-headless'
} finally { Pop-Location }

# 6) 后端存活
$base = "http://127.0.0.1:$Port"
$health = $null
try { $health = Invoke-RestMethod "$base/api/v1/health" -TimeoutSec 5 } catch {}
Check '后端在运行' ($null -ne $health) "先运行 .\start.ps1（端口 $Port）"
if ($health) {
    Check "模型来源 = $($health.active_provider)" ($health.active_provider -ne 'none') '检查 .env 模型配置'
    Check '模型可连通' ([bool]$health.model_reachable) 'Ollama 未就绪时会给 false，Agent 会降级'
    Check '前端产物已挂载' ($health.frontend_built -eq 'yes') 'dist 缺失'
}

# 7) 证据链路（真实执行 + 断言）：交给 Python 发请求，避免 PowerShell 的 JSON/编码坑
if ($health) {
    $codeFile = Join-Path $root 'demo\step3_fixed.py'
    if (Test-Path $codeFile) {
        Push-Location $backend
        try {
            $probe = & $python -c "import json,urllib.request;code=open('../demo/step3_fixed.py',encoding='utf-8').read();body=json.dumps({'code':code,'step_id':3,'experiment_code':'CV-LAB-03','assets':['demo_input.png'],'timeout_seconds':20}).encode('utf-8');req=urllib.request.Request('http://127.0.0.1:$Port/api/v1/evidence/run',data=body,headers={'Content-Type':'application/json'});r=json.loads(urllib.request.urlopen(req,timeout=60).read().decode('utf-8'));bad=[c['name'] for c in r['checks'] if not c['ok']];print('PASS' if r['passed'] else 'FAIL ' + str(len(bad)))" 2>$null
        } catch {
            $probe = "ERROR $($_.Exception.Message)"
        } finally { Pop-Location }
        $probe = @($probe) | Select-Object -Last 1
        Check '证据链路（step3_fixed 断言通过）' ($probe -like 'PASS*') "结果：$probe（期望 PASS）"
    } else {
        Check '证据链路' $false '缺少 demo/step3_fixed.py'
    }
}

Write-Host ''
if ($script:failed -eq 0) {
    Write-Host "全部通过（$($script:passed) 项），可以上场。" -ForegroundColor Green
    exit 0
} else {
    Write-Host "通过 $($script:passed) 项，失败 $($script:failed) 项，请先修复再上场。" -ForegroundColor Red
    exit 1
}
