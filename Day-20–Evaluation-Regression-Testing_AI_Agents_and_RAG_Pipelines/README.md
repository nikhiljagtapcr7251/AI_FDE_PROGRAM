# Day 20: RAG Evaluation with Ollama

This project indexes sample documents in a local Chroma database, answers
questions with Ollama, and evaluates the RAG results with RAGAS. Ollama
provides both the chat models and embeddings, so no OpenAI API key is needed.

## Prerequisites

- Python 3.12
- Ollama installed and running
- The configured chat and embedding models available in Ollama

The defaults are `gemma4:latest` for answering and evaluation, and
`embeddinggemma:latest` for vector embeddings. Change these in `.env` if you
prefer other locally available Ollama models. `.env` is ignored by Git.

## Setup on Windows

From the repository root in PowerShell:

```powershell
Set-Location 'Day-20–Evaluation-Regression-Testing_AI_Agents_and_RAG_Pipelines'
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r .\requirements.txt
Copy-Item .env.example .env
```

If PowerShell blocks activation, run
`Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` in that terminal,
then activate the environment again.

Confirm Ollama is running and both models are installed:

```powershell
ollama list
ollama pull gemma4:latest
ollama pull embeddinggemma:latest
```

If Ollama is not already running as a service, start `ollama serve` in another
terminal and leave it open.

## Run

Run these commands from the Day-20 folder:

```powershell
python .\data_ingestion.py
python .\data_retriever.py
python .\ragas_evaluation.py
```

Ingestion creates `chroma_db_ollama`, kept separate from any prior Chroma
database created with OpenAI embeddings. The evaluation runs ten questions and
overwrites `ragas_evaluation_results.csv`.

Run ingestion once for a fresh database. Repeating it can add duplicate chunks.
