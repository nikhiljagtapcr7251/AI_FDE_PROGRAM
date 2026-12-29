from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env")


@dataclass(frozen=True)
class Settings:
    """Central runtime configuration for the standalone Day 30 Final Capstone."""

    app_env: str = os.getenv("APP_ENV", "development")
    app_host: str = os.getenv("APP_HOST", "127.0.0.1")
    app_port: int = int(os.getenv("APP_PORT", "8030"))
    log_level: str = os.getenv("LOG_LEVEL", "INFO")
    prompt_version: str = os.getenv("PROMPT_VERSION", "v2.0")

    project_root: Path = PROJECT_ROOT
    data_dir: Path = PROJECT_ROOT / "data"
    static_dir: Path = PROJECT_ROOT / "static"
    knowledge_base_path: Path = PROJECT_ROOT / "data" / "knowledge_base.json"
    scenarios_path: Path = PROJECT_ROOT / "data" / "scenarios.json"
    eval_dataset_path: Path = PROJECT_ROOT / "data" / "eval_dataset.json"
    mcp_server_script: Path = PROJECT_ROOT / "mcp_server" / "cxone_mcp_server.py"
    db_path: Path = PROJECT_ROOT / os.getenv("CAPSTONE_DB_PATH", "data/cxone_day30.db")

    rag_backend: str = os.getenv("RAG_BACKEND", "local").lower()
    rag_top_k: int = int(os.getenv("RAG_TOP_K", "4"))
    rag_min_score: float = float(os.getenv("RAG_MIN_SCORE", "0.08"))
    embedding_model: str = os.getenv(
        "EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2"
    )
    chroma_persist_dir: Path = PROJECT_ROOT / os.getenv(
        "CHROMA_PERSIST_DIR", "data/vector_cache"
    )

    llm_provider: str = os.getenv("LLM_PROVIDER", "local").lower()
    ollama_base_url: str = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    ollama_model: str = os.getenv("OLLAMA_MODEL", "gemma4:latest")
    ollama_embedding_model: str = os.getenv(
        "OLLAMA_EMBEDDING_MODEL", "embeddinggemma:latest"
    )
    ollama_timeout_seconds: float = float(os.getenv("OLLAMA_TIMEOUT_SECONDS", "60.0"))
    groq_api_key: str = os.getenv("GROQ_API_KEY", "")
    groq_model: str = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

    mcp_enabled: bool = os.getenv("MCP_ENABLED", "true").lower() in {
        "1",
        "true",
        "yes",
    }
    mcp_timeout_seconds: float = float(os.getenv("MCP_TIMEOUT_SECONDS", "15.0"))
    mcp_max_retries: int = int(os.getenv("MCP_MAX_RETRIES", "1"))

    # Day 23 reliability controls
    circuit_breaker_threshold: int = int(os.getenv("CIRCUIT_BREAKER_THRESHOLD", "3"))
    circuit_breaker_cooldown_seconds: float = float(
        os.getenv("CIRCUIT_BREAKER_COOLDOWN_SECONDS", "30.0")
    )

    # Days 21-22 security & optional auth
    max_input_chars: int = int(os.getenv("MAX_INPUT_CHARS", "4000"))
    enable_fault_injection: bool = os.getenv(
        "ENABLE_FAULT_INJECTION", "true"
    ).lower() in {"1", "true", "yes"}
    default_tenant_id: str = os.getenv("DEFAULT_TENANT_ID", "demo-tenant")
    require_api_key: bool = os.getenv("REQUIRE_API_KEY", "false").lower() in {
        "1",
        "true",
        "yes",
    }
    demo_api_key: str = os.getenv("DEMO_API_KEY", "")


def get_settings() -> Settings:
    return Settings()
