<#
.SYNOPSIS
    Starts the Day 27/28 CXone Implementation Assistant wired to REAL local services:
    - Ollama LLM: gemma4:latest
    - Ollama Embeddings: embeddinggemma:latest (768-dim dense vectors cached locally)
    - Persistent local SQLite DB: Day-29/data/demo_live.db
    - Live stdio MCP server (4 CXone tools)
#>
param(
    [int]$Port = 8027,
    [string]$OllamaModel = "gemma4:latest",
    [string]$EmbedModel = "embeddinggemma:latest",
    [string]$OllamaUrl = "http://127.0.0.1:11434"
)

$ErrorActionPreference = "Stop"
$Day29Root = Split-Path -Parent $PSScriptRoot
$RepoRoot = Split-Path -Parent $Day29Root
$Day27Root = Join-Path $RepoRoot "Day-27–Capstone_Integration_Building_an_End-to-End_AI_Solution"
$PythonExe = Join-Path $RepoRoot ".venv312\Scripts\python.exe"
$DataDir = Join-Path $Day29Root "data"
$VectorDir = Join-Path $DataDir "vector_cache"
$DbPath = Join-Path $DataDir "demo_live.db"

New-Item -ItemType Directory -Force -Path $DataDir, $VectorDir | Out-Null

Write-Host "=== Day 29 Live Demo Preflight ===" -ForegroundColor Cyan

# 1. Verify Ollama is running and requested models exist
try {
    $tags = Invoke-RestMethod -Uri "$OllamaUrl/api/tags" -TimeoutSec 5
    $available = @($tags.models | ForEach-Object { $_.name })
    Write-Host "[OK] Ollama reachable at $OllamaUrl (models: $($available -join ', '))" -ForegroundColor Green
    if ($available -notcontains $OllamaModel) {
        Write-Warning "Model '$OllamaModel' not found locally. Run: ollama pull $OllamaModel"
    }
    if ($available -notcontains $EmbedModel) {
        Write-Warning "Embedding model '$EmbedModel' not found locally. Run: ollama pull $EmbedModel"
    }
} catch {
    Write-Warning "Ollama not reachable at $OllamaUrl. App will automatically fall back to local TF-IDF + local synthesizer!"
}

# 2. Export live environment variables for Day-27 app
$env:APP_ENV = "demo"
$env:CAPSTONE_DB_PATH = $DbPath
$env:RAG_BACKEND = "ollama"
$env:RAG_MIN_SCORE = "0.25"
$env:CHROMA_PERSIST_DIR = $VectorDir
$env:OLLAMA_BASE_URL = $OllamaUrl
$env:OLLAMA_MODEL = $OllamaModel
$env:OLLAMA_EMBEDDING_MODEL = $EmbedModel
$env:OLLAMA_TIMEOUT_SECONDS = "60.0"
$env:LLM_PROVIDER = "ollama"
$env:MCP_ENABLED = "true"
$env:ENABLE_FAULT_INJECTION = "true"

Write-Host "[INFO] SQLite DB:     $DbPath"
Write-Host "[INFO] Vector Cache:  $VectorDir\ollama_vectors.json"
Write-Host "[INFO] Web UI:        http://127.0.0.1:$Port/"
Write-Host "[INFO] Swagger Docs:  http://127.0.0.1:$Port/docs"
Write-Host ""

Set-Location $Day27Root
& $PythonExe -m uvicorn app.main:app --host 127.0.0.1 --port $Port --reload
