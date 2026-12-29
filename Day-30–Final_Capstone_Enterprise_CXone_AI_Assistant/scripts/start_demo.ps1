<#
.SYNOPSIS
    One-command launcher for the standalone Day 30 Final Capstone:
    Enterprise CXone AI Assistant (Days 1-29 Unified)
#>
param(
    [int]$Port = 8030,
    [string]$OllamaModel = "gemma4:latest",
    [string]$EmbedModel = "embeddinggemma:latest",
    [string]$OllamaUrl = "http://127.0.0.1:11434",
    [switch]$OfflineMode
)

$ErrorActionPreference = "Stop"
$Day30Root = Split-Path -Parent $PSScriptRoot
$RepoRoot = Split-Path -Parent $Day30Root
$SharedPython = Join-Path $RepoRoot ".venv312\Scripts\python.exe"
$LocalPython = Join-Path $Day30Root ".venv\Scripts\python.exe"
$PythonExe = if (Test-Path $LocalPython) { $LocalPython } elseif (Test-Path $SharedPython) { $SharedPython } else { "python" }

New-Item -ItemType Directory -Force -Path (Join-Path $Day30Root "data\vector_cache"), (Join-Path $Day30Root "reports") | Out-Null

Write-Host "=== Day 30 Final Capstone: Enterprise CXone AI Assistant ===" -ForegroundColor Cyan

if ($OfflineMode) {
    $env:RAG_BACKEND = "local"
    $env:LLM_PROVIDER = "local"
    $env:RAG_MIN_SCORE = "0.08"
    Write-Host "[MODE] Offline deterministic mode (TF-IDF + local synthesizer)" -ForegroundColor Yellow
} else {
    try {
        $tags = Invoke-RestMethod -Uri "$OllamaUrl/api/tags" -TimeoutSec 5
        $models = @($tags.models | ForEach-Object { $_.name })
        Write-Host "[OK] Ollama reachable at $OllamaUrl (models: $($models -join ', '))" -ForegroundColor Green
        $env:RAG_BACKEND = "ollama"
        $env:LLM_PROVIDER = "ollama"
        $env:RAG_MIN_SCORE = "0.25"
    } catch {
        Write-Warning "Ollama unreachable at $OllamaUrl — falling back cleanly to local TF-IDF + local synthesizer."
        $env:RAG_BACKEND = "local"
        $env:LLM_PROVIDER = "local"
        $env:RAG_MIN_SCORE = "0.08"
    }
}

$env:APP_ENV = "demo"
$env:CAPSTONE_DB_PATH = "data/cxone_day30.db"
$env:CHROMA_PERSIST_DIR = "data/vector_cache"
$env:OLLAMA_BASE_URL = $OllamaUrl
$env:OLLAMA_MODEL = $OllamaModel
$env:OLLAMA_EMBEDDING_MODEL = $EmbedModel
$env:OLLAMA_TIMEOUT_SECONDS = "60.0"
$env:MCP_ENABLED = "true"
$env:ENABLE_FAULT_INJECTION = "true"

Write-Host "[INFO] Python:       $PythonExe"
Write-Host "[INFO] SQLite DB:    $Day30Root\data\cxone_day30.db"
Write-Host "[INFO] Web UI:       http://127.0.0.1:$Port/"
Write-Host "[INFO] Swagger Docs: http://127.0.0.1:$Port/docs"
Write-Host "[INFO] Slide Deck:   $Day30Root\presentation\DEMO_DECK.html"
Write-Host ""

Set-Location $Day30Root
& $PythonExe -m uvicorn app.main:app --host 127.0.0.1 --port $Port --reload
