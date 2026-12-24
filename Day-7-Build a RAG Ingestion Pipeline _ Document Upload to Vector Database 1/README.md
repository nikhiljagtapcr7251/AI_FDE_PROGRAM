# PDF RAG API

FastAPI service for indexing PDF text in ChromaDB and answering questions using
local Ollama models. No OpenAI API key or cloud API credits are required.

## Setup

From the repository root, install the dependencies into the Python 3.12
environment:

```powershell
& ".\.venv312\Scripts\python.exe" -m pip install -r ".\Build a RAG Ingestion Pipeline _ Document Upload to Vector Database 1\requirements.txt"
```

Make sure Ollama is running, then download the embedding model:

```powershell
ollama pull embeddinggemma
```

The chat model defaults to `gemma4:latest`, which must also be installed in
Ollama. Optional settings can be placed in a `.env` file in this directory:
`OLLAMA_HOST` (defaults to `http://localhost:11434`),
`OLLAMA_EMBEDDING_MODEL` (defaults to `embeddinggemma`),
`OLLAMA_CHAT_MODEL` (defaults to `gemma4:latest`), `CHROMA_DB_DIR` (defaults
to `chroma_db`), and `RAG_UPLOAD_DIR` (defaults to `uploads`). Relative data
paths are resolved from this directory.

Start the API from the repository root:

```powershell
& ".\.venv312\Scripts\python.exe" -m uvicorn main:app --app-dir ".\Build a RAG Ingestion Pipeline _ Document Upload to Vector Database 1" --reload
```

Interactive API documentation is available at <http://127.0.0.1:8000/docs>.

## Endpoints

- `POST /upload`: upload one PDF using multipart form field `file`. Text is
  extracted, split into overlapping chunks, embedded, and stored in ChromaDB.
- `POST /query`: send `{"question": "...", "top_k": 4}`. The response includes
  a generated answer and the source filename, chunk number, text, and vector
  distance for each retrieved chunk.

PDFs without extractable text are rejected; scanned PDFs need OCR before upload.
The local ChromaDB collection and uploaded PDF files persist between runs.

## Tests

```powershell
& ".\.venv312\Scripts\python.exe" -m unittest discover -s ".\Build a RAG Ingestion Pipeline _ Document Upload to Vector Database 1" -p "test_*.py"
```
