param(
    [Parameter(Position=0)]
    [ValidateSet('setup','up','down','logs','backend','frontend','worker','infra','build','status')]
    [string]$Action = 'status'
)

$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $ProjectRoot
$env:UV_CACHE_DIR = Join-Path $ProjectRoot '.cache/uv'
$env:UV_PYTHON_INSTALL_DIR = Join-Path $ProjectRoot '.runtime/python'
$env:npm_config_cache = Join-Path $ProjectRoot '.cache/npm'

function Invoke-Checked([string]$Executable, [string[]]$Arguments) {
    & $Executable @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Executable failed with exit code $LASTEXITCODE" }
}

function Initialize-Environment {
    if (-not (Test-Path -LiteralPath '.env')) { Copy-Item -LiteralPath '.env.example' -Destination '.env' }
}

function Get-WorkerCount {
    $line = Get-Content -LiteralPath '.env' | Where-Object { $_ -match '^WORKER_REPLICAS=\d+$' } | Select-Object -Last 1
    if ($line) { return ($line -split '=', 2)[1] }
    return '2'
}

switch ($Action) {
    'setup' {
        Initialize-Environment
        if (-not (Test-Path -LiteralPath 'backend/.env')) { Copy-Item -LiteralPath 'backend/.env.example' -Destination 'backend/.env' }
        Invoke-Checked uv @('python','install','3.12','--install-dir',$env:UV_PYTHON_INSTALL_DIR,'--no-bin','--no-registry')
        Invoke-Checked uv @('sync','--directory','backend','--frozen')
        Invoke-Checked npm @('ci','--prefix','frontend','--no-audit','--no-fund')
        $env:PUPPETEER_SKIP_DOWNLOAD = 'true'
        Invoke-Checked npm @('ci','--prefix','tools','--no-audit','--no-fund')
    }
    'up' { Initialize-Environment; Invoke-Checked docker @('compose','up','--build','-d','--scale',"worker=$(Get-WorkerCount)") }
    'down' { Invoke-Checked docker @('compose','down') }
    'logs' { Invoke-Checked docker @('compose','logs','--follow','--tail','100') }
    'infra' { Initialize-Environment; Invoke-Checked docker @('compose','up','-d','valkey','chromadb') }
    'backend' { Invoke-Checked uv @('run','--directory','backend','--frozen','uvicorn','app.main:app','--host','127.0.0.1','--port','8000','--reload') }
    'frontend' { Invoke-Checked npm @('start','--prefix','frontend') }
    'worker' { Initialize-Environment; Invoke-Checked docker @('compose','up','-d','--build','--scale',"worker=$(Get-WorkerCount)",'worker') }
    'build' { Invoke-Checked npm @('run','build','--prefix','frontend'); Invoke-Checked docker @('compose','build') }
    'status' { Invoke-Checked docker @('compose','ps') }
}
