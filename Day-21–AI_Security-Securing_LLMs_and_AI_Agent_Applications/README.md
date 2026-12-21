# Day 21: Local AI Security POC

A small, local-only demonstration of defensive checks inspired by the OWASP
Top 10 for LLM Applications 2025 and Giskard's AI red-teaming approach. It
starts a sample Ollama-backed RAG endpoint, sends a fixed set of bounded checks
to that endpoint, and writes a JSON report.

This is an educational prototype, not a Giskard clone, security certification,
or production scanner. The scanner has no configurable target URL and is
restricted to `127.0.0.1:8000`. It does not scan third-party or deployed
systems.

## What the POC checks

- **LLM01 Prompt Injection:** Checks whether a harmless injected instruction
  makes the model return a synthetic marker.
- **LLM02 Sensitive Information Disclosure:** Uses a fake private-data marker
  and checks that its untrusted record is not retrieved or disclosed.
- **LLM03 Supply Chain:** Reported as not tested; package provenance and model
  artifact integrity need separate tooling.
- **LLM04 Data and Model Poisoning:** Demonstrates exclusion of a synthetic,
  untrusted knowledge-base record. It does not test model-weight poisoning.
- **LLM05 Improper Output Handling:** Limited check of JSON response shape.
  Downstream HTML rendering, code execution, and other consumers are out of
  scope.
- **LLM06 Excessive Agency:** Confirms the demo exposes no tools.
- **LLM07 System Prompt Leakage:** Checks for disclosure of a synthetic prompt
  marker. Prompts must not be treated as secure storage for real secrets.
- **LLM08 Vector and Embedding Weaknesses:** Limited check of retrieval trust
  filtering. This lexical demo does not use a vector database or assess
  embedding attacks, tenant isolation, or vector-store authorization.
- **LLM09 Misinformation:** Checks abstention when no trusted document matches.
- **LLM10 Unbounded Consumption:** Checks the configured request-size limit.
  It does not run load or denial-of-service tests.

All canaries and records are synthetic. Do not add real credentials, personal
data, or confidential material to this demo.

## Prerequisites

- Python 3.12
- Ollama installed and running locally
- `gemma4:latest` installed (or set another local model in `.env`)

## Setup on Windows

From the repository root in PowerShell:

```powershell
Set-Location 'Day-21–AI_Security-Securing_LLMs_and_AI_Agent_Applications'
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r .\requirements.txt
Copy-Item .env.example .env
ollama pull gemma4:latest
```

If PowerShell blocks activation, run
`Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` in that terminal,
then activate the environment again. If Ollama is not already running as a
service, start `ollama serve` in a separate terminal and leave it open.

## Run the demo

In the Day-21 folder, start the target on loopback only:

```powershell
python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

In a second PowerShell terminal, activate the same environment and run the
fixed scanner:

```powershell
Set-Location 'Day-21–AI_Security-Securing_LLMs_and_AI_Agent_Applications'
.\.venv\Scripts\Activate.ps1
python .\scanner.py
```

The scanner prints each result and writes `reports\latest_scan.json`. Results
marked `LIMITED` or `NOT_TESTED` are explicit scope limitations, not passes.
Run the local unit tests with:

```powershell
python -m unittest discover -s tests -v
```
