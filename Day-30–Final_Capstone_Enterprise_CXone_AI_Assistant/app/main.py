from __future__ import annotations

import json
import time
import uuid
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fastapi import (
    FastAPI,
    File,
    Form,
    Header,
    HTTPException,
    Request,
    UploadFile,
    status,
)
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError

from app.config import Settings, get_settings
from app.errors import (
    CapstoneError,
    ConflictError,
    NotFoundError,
    inspect_input_safety,
    redact_for_log,
)
from app.evaluation import run_evaluation
from app.graph import CapstoneOrchestrator
from app.mcp_client import MCPToolClient
from app.rag import RAGPipeline, extract_text_from_upload
from app.reliability import MetricsCollector
from app.schemas import (
    AssistantChatRequest,
    AuditLogRecord,
    DecisionRecord,
    DecisionRequest,
    DocumentCreateRequest,
    DocumentListResponse,
    DocumentRecord,
    DocumentSearchRequest,
    DocumentSearchResponse,
    ErrorResponse,
    HealthResponse,
    MCPToolCallRequest,
    MCPToolCallResult,
    MCPToolListResponse,
    RequirementIntakeRequest,
    RequirementIntakeResponse,
    SessionCreateRequest,
    SessionDetail,
    SessionListResponse,
    SessionSummary,
    SolutionDraft,
)
from app.storage import CapstoneStore
from app.synthesizer import extract_structured_requirements


def _build_services(settings: Settings) -> dict[str, Any]:
    store = CapstoneStore(settings.db_path)
    rag = RAGPipeline(
        settings.knowledge_base_path,
        backend=settings.rag_backend,
        min_score=settings.rag_min_score,
        persist_dir=settings.chroma_persist_dir,
        embedding_model=settings.embedding_model,
        ollama_base_url=settings.ollama_base_url,
        ollama_embedding_model=settings.ollama_embedding_model,
        ollama_timeout_seconds=settings.ollama_timeout_seconds,
    )
    mcp_client = MCPToolClient(
        settings.mcp_server_script,
        enabled=settings.mcp_enabled,
        timeout_seconds=settings.mcp_timeout_seconds,
        max_retries=settings.mcp_max_retries,
        failure_threshold=settings.circuit_breaker_threshold,
        cooldown_seconds=settings.circuit_breaker_cooldown_seconds,
    )
    metrics = MetricsCollector()
    orchestrator = CapstoneOrchestrator(settings, rag, mcp_client)
    return {
        "settings": settings,
        "store": store,
        "rag": rag,
        "mcp_client": mcp_client,
        "metrics": metrics,
        "orchestrator": orchestrator,
    }


def _parse_fault_flags(
    header_value: str | None, settings: Settings
) -> tuple[bool, bool]:
    if not header_value or not settings.enable_fault_injection:
        return False, False
    tokens = {t.strip().lower() for t in header_value.split(",")}
    return ("retrieval" in tokens, "mcp" in tokens)


def create_app(custom_settings: Settings | None = None) -> FastAPI:
    cfg = custom_settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if not hasattr(app.state, "store"):
            services = _build_services(cfg)
            app.state.settings = services["settings"]
            app.state.store = services["store"]
            app.state.rag = services["rag"]
            app.state.mcp_client = services["mcp_client"]
            app.state.metrics = services["metrics"]
            app.state.orchestrator = services["orchestrator"]
        yield

    app = FastAPI(
        title="Day 30 Final Capstone — Enterprise CXone AI Assistant",
        description=(
            "Standalone, unified AI application integrating Days 1–29: FastAPI, "
            "optional API-key auth, Pydantic v2 contracts, local Ollama LLM (gemma4:latest) "
            "& 768-dim dense embeddings (embeddinggemma:latest), trust-aware RAG + PDF/text "
            "ingestion, RAGAS-style evaluation harness, stateful LangGraph orchestration, "
            "stdio MCP server with RBAC allowlist, circuit breaker & fallbacks, SQLite "
            "persistence, observability metrics, guardrails, Docker, CI, and interactive UI."
        ),
        version="2.0.0",
        lifespan=lifespan,
    )

    # Eagerly initialize services so TestClient without context manager also works cleanly.
    services = _build_services(cfg)
    app.state.settings = services["settings"]
    app.state.store = services["store"]
    app.state.rag = services["rag"]
    app.state.mcp_client = services["mcp_client"]
    app.state.metrics = services["metrics"]
    app.state.orchestrator = services["orchestrator"]

    if cfg.static_dir.exists():
        app.mount("/static", StaticFiles(directory=str(cfg.static_dir)), name="static")

    # ------------------------------------------------------------------
    # Middleware: Correlation Trace ID
    # ------------------------------------------------------------------

    @app.middleware("http")
    async def add_trace_id_middleware(request: Request, call_next):
        trace_id = request.headers.get("X-Trace-ID") or f"tr-{uuid.uuid4().hex[:12]}"
        request.state.trace_id = trace_id

        # Optional API-key auth guard (Days 3 & 21) for non-public endpoints
        s: Settings = app.state.settings
        public_paths = {"/", "/docs", "/redoc", "/openapi.json", "/api/v1/health"}
        if (
            s.require_api_key
            and s.demo_api_key
            and request.url.path.startswith("/api/")
            and request.url.path not in public_paths
        ):
            provided = request.headers.get("X-API-Key", "")
            if provided != s.demo_api_key:
                payload = ErrorResponse(
                    error_code="UNAUTHORIZED",
                    message="Missing or invalid X-API-Key header.",
                    trace_id=trace_id,
                    recoverable=True,
                )
                resp = JSONResponse(status_code=401, content=payload.model_dump())
                resp.headers["X-Trace-ID"] = trace_id
                return resp

        response = await call_next(request)
        response.headers["X-Trace-ID"] = trace_id
        return response

    # ------------------------------------------------------------------
    # Global Exception Handlers (Step 8: Uniform ErrorResponse Contract)
    # ------------------------------------------------------------------

    @app.exception_handler(CapstoneError)
    async def capstone_error_handler(request: Request, exc: CapstoneError):
        trace_id = getattr(request.state, "trace_id", None)
        payload = ErrorResponse(
            error_code=exc.error_code,
            message=exc.message,
            trace_id=trace_id,
            recoverable=exc.recoverable,
            fallback_used=exc.fallback_used,
            details=exc.details,
        )
        return JSONResponse(status_code=exc.status_code, content=payload.model_dump())

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(request: Request, exc: RequestValidationError):
        trace_id = getattr(request.state, "trace_id", None)
        clean_errors = [
            {
                "loc": list(err.get("loc", ())),
                "msg": err.get("msg", "Invalid value"),
                "type": err.get("type", "validation_error"),
            }
            for err in exc.errors()
        ]
        payload = ErrorResponse(
            error_code="VALIDATION_ERROR",
            message="Request payload failed schema validation.",
            trace_id=trace_id,
            recoverable=True,
            fallback_used=False,
            details={"errors": clean_errors},
        )
        return JSONResponse(
            status_code=getattr(status, "HTTP_422_UNPROCESSABLE_CONTENT", 422),
            content=payload.model_dump(),
        )

    @app.exception_handler(HTTPException)
    async def http_error_handler(request: Request, exc: HTTPException):
        trace_id = getattr(request.state, "trace_id", None)
        payload = ErrorResponse(
            error_code=f"HTTP_{exc.status_code}",
            message=str(exc.detail),
            trace_id=trace_id,
            recoverable=exc.status_code < 500,
        )
        return JSONResponse(status_code=exc.status_code, content=payload.model_dump())

    @app.exception_handler(Exception)
    async def unhandled_error_handler(request: Request, exc: Exception):
        trace_id = getattr(request.state, "trace_id", None)
        payload = ErrorResponse(
            error_code="INTERNAL_ERROR",
            message="An unexpected server error occurred. Please retry with the trace_id.",
            trace_id=trace_id,
            recoverable=True,
            details={"error_type": type(exc).__name__},
        )
        return JSONResponse(status_code=500, content=payload.model_dump())

    # ------------------------------------------------------------------
    # Web UI & System Endpoints
    # ------------------------------------------------------------------

    @app.get("/", include_in_schema=False)
    def serve_ui() -> FileResponse:
        index_path = app.state.settings.static_dir / "index.html"
        if not index_path.exists():
            raise HTTPException(status_code=404, detail="UI assets not found.")
        return FileResponse(str(index_path))

    @app.get("/api/v1/health", response_model=HealthResponse, tags=["system"])
    def health() -> HealthResponse:
        counts = app.state.store.counts()
        docs = app.state.rag.list_documents()
        return HealthResponse(
            status="ok",
            service="Day 30 Enterprise CXone AI Assistant",
            version="2.0.0",
            rag_backend=app.state.rag.backend,
            llm_provider=app.state.settings.llm_provider,
            mcp_enabled=app.state.settings.mcp_enabled,
            documents_loaded=len(docs),
            sessions_count=counts["sessions"],
            proposals_count=counts["proposals"],
        )

    @app.get("/api/v1/metrics", tags=["observability"])
    def get_metrics() -> dict[str, Any]:
        counts = app.state.store.counts()
        return {
            "prompt_version": app.state.settings.prompt_version,
            "rag_backend": app.state.rag.backend,
            "llm_provider": app.state.settings.llm_provider,
            "ollama_model": app.state.settings.ollama_model,
            "ollama_embedding_model": app.state.settings.ollama_embedding_model,
            "documents_loaded": len(app.state.rag.list_documents()),
            "db_counts": counts,
            "circuit_breaker": app.state.mcp_client.breaker.snapshot(),
            "telemetry": app.state.metrics.snapshot(),
        }

    @app.post("/api/v1/reliability/breaker/reset", tags=["observability"])
    def reset_mcp_breaker() -> dict[str, Any]:
        app.state.mcp_client.breaker.reset()
        return {
            "reset": True,
            "circuit_breaker": app.state.mcp_client.breaker.snapshot(),
        }

    @app.post("/api/v1/eval/run", tags=["evaluation"])
    def trigger_evaluation() -> dict[str, Any]:
        return run_evaluation(
            app.state.orchestrator,
            app.state.settings.eval_dataset_path,
        )

    @app.get("/api/v1/curriculum-map", tags=["demo"])
    def curriculum_map() -> list[dict[str, str]]:
        return [
            {
                "days": "Days 1–2",
                "topic": "FDE Foundations & Typed Python",
                "module": "app/config.py, pyproject.toml",
            },
            {
                "days": "Day 3",
                "topic": "FastAPI, CRUD, Optional Auth & Tests",
                "module": "app/main.py, tests/",
            },
            {
                "days": "Days 4–6",
                "topic": "LLMs, Structured Outputs & Context Eng.",
                "module": "app/synthesizer.py, app/schemas.py",
            },
            {
                "days": "Days 7–9",
                "topic": "Ingestion, Vector Embeddings & RAG",
                "module": "app/rag.py (embeddinggemma:latest / TF-IDF / Chroma)",
            },
            {
                "days": "Days 10–11",
                "topic": "RAG Evaluation & Hardening",
                "module": "app/evaluation.py, data/eval_dataset.json",
            },
            {
                "days": "Days 12–14",
                "topic": "Agents, LangGraph & Human Approval",
                "module": "app/graph.py, /decision gate",
            },
            {
                "days": "Days 15–16",
                "topic": "MCP Fundamentals & Python Server",
                "module": "mcp_server/cxone_mcp_server.py",
            },
            {
                "days": "Days 17–18",
                "topic": "Multi-Agent Orchestration",
                "module": "8-node bounded LangGraph pipeline",
            },
            {
                "days": "Day 19",
                "topic": "Tracing & Observability",
                "module": "X-Trace-ID, /api/v1/metrics, audit_logs",
            },
            {
                "days": "Day 20",
                "topic": "Evaluation & Regression Testing",
                "module": "POST /api/v1/eval/run, tests/",
            },
            {
                "days": "Days 21–22",
                "topic": "AI Security, Guardrails & RBAC",
                "module": "app/errors.py, TOOL_POLICY allowlist",
            },
            {
                "days": "Day 23",
                "topic": "Reliability & Circuit Breaker",
                "module": "app/reliability.py, retries & fallbacks",
            },
            {
                "days": "Day 24",
                "topic": "Docker Packaging",
                "module": "Dockerfile, compose.yaml",
            },
            {
                "days": "Day 25",
                "topic": "GitHub Actions CI",
                "module": ".github/workflows/day30-ci.yml",
            },
            {
                "days": "Day 26",
                "topic": "Enterprise System Design",
                "module": "docs/ARCHITECTURE.md (HLD/LLD/Seq)",
            },
            {
                "days": "Day 27",
                "topic": "Capstone Integration & UI/API Contract",
                "module": "static/index.html, OpenAPI /docs",
            },
            {
                "days": "Day 28",
                "topic": "E2E Validation, QA & Defect Fixes",
                "module": "DEF-01..06 + OBS-02 fixed, run_qa_probe.py",
            },
            {
                "days": "Day 29–30",
                "topic": "Live Demo, Deck & Business Value",
                "module": "presentation/DEMO_DECK.html, scripts/",
            },
        ]

    @app.get("/api/v1/scenarios", tags=["demo"])
    def list_scenarios() -> list[dict[str, Any]]:
        path: Path = app.state.settings.scenarios_path
        if not path.exists():
            return []
        return json.loads(path.read_text(encoding="utf-8"))

    @app.get(
        "/api/v1/workflow/diagram", response_class=PlainTextResponse, tags=["workflow"]
    )
    def workflow_diagram() -> str:
        return app.state.orchestrator.mermaid_diagram()

    @app.get(
        "/api/v1/audit-logs",
        response_model=list[AuditLogRecord],
        tags=["observability"],
    )
    def list_audit_logs(limit: int = 50) -> list[AuditLogRecord]:
        return app.state.store.list_audit_logs(limit=max(1, min(limit, 200)))

    @app.get(
        "/api/v1/contract/summary",
        tags=["contract"],
        responses={
            400: {"model": ErrorResponse},
            404: {"model": ErrorResponse},
            409: {"model": ErrorResponse},
            422: {"model": ErrorResponse},
            500: {"model": ErrorResponse},
        },
    )
    def contract_summary() -> dict[str, Any]:
        schema = app.openapi()
        endpoints = []
        for path, methods in sorted(schema.get("paths", {}).items()):
            for method, meta in methods.items():
                endpoints.append(
                    {
                        "method": method.upper(),
                        "path": path,
                        "summary": meta.get("summary", ""),
                        "tags": meta.get("tags", []),
                    }
                )
        return {
            "title": schema.get("info", {}).get("title"),
            "version": schema.get("info", {}).get("version"),
            "endpoint_count": len(endpoints),
            "endpoints": endpoints,
            "schemas": sorted(schema.get("components", {}).get("schemas", {}).keys()),
        }

    # ------------------------------------------------------------------
    # Step 7: Session Management Endpoints
    # ------------------------------------------------------------------

    @app.post(
        "/api/v1/sessions",
        response_model=SessionSummary,
        status_code=status.HTTP_201_CREATED,
        tags=["sessions"],
    )
    def create_session(payload: SessionCreateRequest) -> SessionSummary:
        return app.state.store.create_session(title=payload.title)

    @app.get("/api/v1/sessions", response_model=SessionListResponse, tags=["sessions"])
    def list_sessions(limit: int = 50) -> SessionListResponse:
        sessions = app.state.store.list_sessions(limit=max(1, min(limit, 200)))
        return SessionListResponse(total=len(sessions), sessions=sessions)

    @app.get(
        "/api/v1/sessions/{session_id}",
        response_model=SessionDetail,
        tags=["sessions"],
    )
    def get_session(session_id: str) -> SessionDetail:
        detail = app.state.store.get_session_detail(session_id)
        if detail is None:
            raise NotFoundError(
                f"Session '{session_id}' was not found.",
                error_code="SESSION_NOT_FOUND",
            )
        return detail

    @app.delete("/api/v1/sessions/{session_id}", tags=["sessions"])
    def delete_session(session_id: str) -> dict[str, Any]:
        deleted = app.state.store.delete_session(session_id)
        if not deleted:
            raise NotFoundError(
                f"Session '{session_id}' was not found.",
                error_code="SESSION_NOT_FOUND",
            )
        return {"deleted": True, "session_id": session_id}

    # ------------------------------------------------------------------
    # Step 1: Requirement Intake Endpoint
    # ------------------------------------------------------------------

    @app.post(
        "/api/v1/requirements/intake",
        response_model=RequirementIntakeResponse,
        tags=["requirements"],
    )
    def intake_requirements(
        payload: RequirementIntakeRequest,
        request: Request,
    ) -> RequirementIntakeResponse:
        trace_id = request.state.trace_id
        session = app.state.store.ensure_session(
            payload.session_id,
            default_title=payload.business_context[:56],
        )
        # DEF-01 & DEF-02 fix: inspect & redact business_context AND all list fields.
        all_flags: list[str] = []
        redacted_updates: dict[str, Any] = {}
        safety = inspect_input_safety(
            payload.business_context,
            max_chars=app.state.settings.max_input_chars,
        )
        if not safety.allowed:
            app.state.store.record_audit(
                trace_id=trace_id,
                session_id=session.session_id,
                action="requirement_intake",
                status="blocked",
                details={"flags": safety.flags, "field": "business_context"},
            )
            raise CapstoneError(
                safety.reason,
                error_code="GUARDRAIL_BLOCKED",
                status_code=400,
                recoverable=True,
                details={"flags": safety.flags, "field": "business_context"},
            )
        all_flags.extend(safety.flags)
        redacted_updates["business_context"] = safety.redacted_text

        for field_name in (
            "goals",
            "channels",
            "systems",
            "constraints",
            "requirements",
            "compliance",
        ):
            clean_values: list[str] = []
            for item in getattr(payload, field_name):
                check = inspect_input_safety(
                    item, max_chars=app.state.settings.max_input_chars
                )
                if not check.allowed:
                    app.state.store.record_audit(
                        trace_id=trace_id,
                        session_id=session.session_id,
                        action="requirement_intake",
                        status="blocked",
                        details={"flags": check.flags, "field": field_name},
                    )
                    raise CapstoneError(
                        check.reason,
                        error_code="GUARDRAIL_BLOCKED",
                        status_code=400,
                        recoverable=True,
                        details={"flags": check.flags, "field": field_name},
                    )
                all_flags.extend(check.flags)
                clean_values.append(check.redacted_text)
            redacted_updates[field_name] = clean_values

        warnings: list[str] = []
        dedup_flags = list(dict.fromkeys(all_flags))
        if dedup_flags:
            warnings.append(f"Input safety flags applied: {', '.join(dedup_flags)}")

        prev = app.state.store.get_session_detail(session.session_id)
        sanitized_payload = payload.model_copy(update=redacted_updates)
        structured, extracted = extract_structured_requirements(
            safety.redacted_text,
            explicit=sanitized_payload,
            previous=prev.accumulated_requirements if prev else {},
        )
        app.state.store.update_session_context(
            session.session_id,
            structured.model_dump(),
        )
        app.state.store.record_audit(
            trace_id=trace_id,
            session_id=session.session_id,
            action="requirement_intake",
            status="ok",
            details={
                "channels": structured.channels,
                "compliance": structured.compliance,
                "needs_clarification": structured.needs_clarification,
            },
        )
        return RequirementIntakeResponse(
            session_id=session.session_id,
            trace_id=trace_id,
            structured=structured,
            extracted_from_free_text=extracted,
            warnings=warnings,
        )

    # ------------------------------------------------------------------
    # Step 2: Knowledge Base & RAG Endpoints
    # ------------------------------------------------------------------

    @app.get("/api/v1/documents", response_model=DocumentListResponse, tags=["rag"])
    def list_documents() -> DocumentListResponse:
        docs = app.state.rag.list_documents()
        return DocumentListResponse(
            total=len(docs),
            trusted_count=sum(1 for d in docs if d.trusted),
            rag_backend=app.state.rag.backend,
            documents=docs,
        )

    @app.post(
        "/api/v1/documents",
        response_model=DocumentRecord,
        status_code=status.HTTP_201_CREATED,
        tags=["rag"],
    )
    def add_document(
        payload: DocumentCreateRequest, request: Request
    ) -> DocumentRecord:
        record = app.state.rag.add_document(payload)
        app.state.store.record_audit(
            trace_id=request.state.trace_id,
            session_id=None,
            action="document_added",
            status="ok",
            details={"source_id": record.source_id, "trusted": record.trusted},
        )
        return record

    @app.post(
        "/api/v1/documents/upload",
        response_model=DocumentRecord,
        status_code=status.HTTP_201_CREATED,
        tags=["rag"],
    )
    async def upload_document(
        request: Request,
        file: UploadFile = File(...),
        source_id: str = Form(...),
        title: str = Form(...),
        category: str = Form("uploaded"),
        version: str = Form("1.0"),
        channels: str = Form(""),
    ) -> DocumentRecord:
        raw_bytes = await file.read()
        if not raw_bytes:
            raise CapstoneError(
                "Uploaded file is empty.",
                error_code="EMPTY_UPLOAD",
                status_code=400,
            )
        if len(raw_bytes) > 5 * 1024 * 1024:
            raise CapstoneError(
                "Uploaded file exceeds 5 MB limit.",
                error_code="UPLOAD_TOO_LARGE",
                status_code=413,
            )
        try:
            text = extract_text_from_upload(file.filename or "document.txt", raw_bytes)
        except ValueError as exc:
            raise CapstoneError(
                str(exc),
                error_code="INVALID_UPLOAD_FORMAT",
                status_code=400,
            ) from exc

        # DEF-05 fix: screen uploaded content for indirect prompt injection.
        content_safety = inspect_input_safety(text[:20000], max_chars=20000)
        if not content_safety.allowed:
            app.state.store.record_audit(
                trace_id=request.state.trace_id,
                session_id=None,
                action="document_upload_blocked",
                status="blocked",
                details={"source_id": source_id.strip(), "flags": content_safety.flags},
            )
            raise CapstoneError(
                f"Uploaded document rejected by security guardrails: {content_safety.reason}",
                error_code="GUARDRAIL_BLOCKED",
                status_code=400,
                recoverable=True,
                details={"flags": content_safety.flags},
            )

        channel_list = [c.strip().lower() for c in channels.split(",") if c.strip()]
        # DEF-03 fix: convert Pydantic ValidationError into uniform 422 VALIDATION_ERROR.
        try:
            req = DocumentCreateRequest(
                source_id=source_id.strip(),
                title=title.strip(),
                category=category.strip(),
                channels=channel_list,
                version=version.strip(),
                trusted=True,
                content=content_safety.redacted_text,
            )
        except ValidationError as exc:
            raise CapstoneError(
                "Upload metadata failed schema validation.",
                error_code="VALIDATION_ERROR",
                status_code=getattr(status, "HTTP_422_UNPROCESSABLE_CONTENT", 422),
                recoverable=True,
                details={
                    "errors": [
                        {
                            "loc": list(err.get("loc", ())),
                            "msg": err.get("msg", "Invalid value"),
                            "type": err.get("type", "validation_error"),
                        }
                        for err in exc.errors()
                    ]
                },
            ) from exc
        record = app.state.rag.add_document(req)
        app.state.store.record_audit(
            trace_id=request.state.trace_id,
            session_id=None,
            action="document_uploaded",
            status="ok",
            details={"source_id": record.source_id, "filename": file.filename},
        )
        return record

    @app.delete("/api/v1/documents/{source_id}", tags=["rag"])
    def delete_document(source_id: str, request: Request) -> dict[str, Any]:
        deleted = app.state.rag.delete_document(source_id)
        if not deleted:
            raise NotFoundError(
                f"Document '{source_id}' was not found.",
                error_code="DOCUMENT_NOT_FOUND",
            )
        app.state.store.record_audit(
            trace_id=request.state.trace_id,
            session_id=None,
            action="document_deleted",
            status="ok",
            details={"source_id": source_id},
        )
        return {"deleted": True, "source_id": source_id}

    @app.post(
        "/api/v1/documents/search",
        response_model=DocumentSearchResponse,
        tags=["rag"],
    )
    def search_documents(payload: DocumentSearchRequest) -> DocumentSearchResponse:
        sources, excluded = app.state.rag.search(
            payload.query,
            channels=payload.channels,
            top_k=payload.top_k,
            include_untrusted=payload.include_untrusted,
        )
        return DocumentSearchResponse(
            query=payload.query,
            rag_backend=app.state.rag.backend,
            total_matches=len(sources),
            sources=sources,
            excluded_untrusted_count=excluded,
        )

    # ------------------------------------------------------------------
    # Step 4: MCP Inspection & Governed Tool Call Endpoints
    # ------------------------------------------------------------------

    @app.get("/api/v1/mcp/tools", response_model=MCPToolListResponse, tags=["mcp"])
    def list_mcp_tools() -> MCPToolListResponse:
        server_status, tools, error = app.state.mcp_client.list_tools()
        return MCPToolListResponse(
            mcp_enabled=app.state.settings.mcp_enabled,
            transport="stdio",
            server_status=server_status,  # type: ignore[arg-type]
            tools=tools,
            error=error,
        )

    @app.post(
        "/api/v1/mcp/tools/call",
        response_model=MCPToolCallResult,
        tags=["mcp"],
    )
    def call_mcp_tool(
        payload: MCPToolCallRequest,
        request: Request,
        x_demo_fault: str | None = Header(default=None),
    ) -> MCPToolCallResult:
        _, sim_mcp = _parse_fault_flags(x_demo_fault, app.state.settings)
        result = app.state.mcp_client.call_tool(
            payload.tool_name,
            payload.arguments,
            role=payload.role,
            simulate_failure=sim_mcp,
        )
        app.state.store.record_audit(
            trace_id=request.state.trace_id,
            session_id=None,
            action=f"mcp_call:{payload.tool_name}",
            status=result.status,
            details={"role": payload.role, "fallback_used": result.fallback_used},
        )
        return result

    # ------------------------------------------------------------------
    # Steps 3, 5, 6, 8: End-to-End Solution Drafting & Chat Orchestration
    # ------------------------------------------------------------------

    def _execute_workflow(
        *,
        session_id: str | None,
        raw_message: str,
        explicit_intake: RequirementIntakeRequest | None,
        role: str,
        trace_id: str,
        x_demo_fault: str | None,
    ) -> SolutionDraft:
        title_hint = (
            explicit_intake.business_context[:56]
            if explicit_intake is not None
            else raw_message[:56]
        )
        session = app.state.store.ensure_session(session_id, default_title=title_hint)
        detail = app.state.store.get_session_detail(session.session_id)
        prev_reqs = detail.accumulated_requirements if detail else {}
        next_turn = (detail.turn_count if detail else 0) + 1

        sim_rag, sim_mcp = _parse_fault_flags(x_demo_fault, app.state.settings)

        app.state.store.append_message(
            session.session_id,
            "user",
            redact_for_log(raw_message, max_len=2000),
            metadata={"trace_id": trace_id, "turn": next_turn},
            increment_turn=True,
        )

        wf_start = time.perf_counter()
        draft = app.state.orchestrator.run(
            session_id=session.session_id,
            turn_number=next_turn,
            raw_message=raw_message,
            explicit_intake=explicit_intake,
            previous_requirements=prev_reqs,
            role=role,
            trace_id=trace_id,
            simulate_retrieval_failure=sim_rag,
            simulate_mcp_failure=sim_mcp,
        )
        wf_ms = (time.perf_counter() - wf_start) * 1000.0
        app.state.metrics.record_workflow(
            status=draft.status,
            duration_ms=wf_ms,
            fallback_used=draft.fallback_used,
            workflow_trace=[t.model_dump() for t in draft.workflow_trace],
        )

        # Persist merged structured context only for allowed requests
        if draft.status != "blocked":
            app.state.store.update_session_context(
                session.session_id,
                draft.structured_requirements.model_dump(),
            )

        app.state.store.save_proposal(draft)
        app.state.store.append_message(
            session.session_id,
            "assistant",
            draft.summary,
            metadata={
                "trace_id": trace_id,
                "proposal_id": str(draft.proposal_id),
                "status": draft.status,
                "fallback_used": draft.fallback_used,
                "sources_count": len(draft.sources),
            },
        )
        app.state.store.record_audit(
            trace_id=trace_id,
            session_id=session.session_id,
            action="solution_workflow",
            status=draft.status,
            details={
                "proposal_id": str(draft.proposal_id),
                "turn": next_turn,
                "sources": [s.source_id for s in draft.sources],
                "fallback_used": draft.fallback_used,
                "llm_mode": draft.llm_mode,
            },
        )
        return draft

    @app.post(
        "/api/v1/solutions/generate",
        response_model=SolutionDraft,
        status_code=status.HTTP_201_CREATED,
        tags=["solutions"],
    )
    def generate_solution(
        payload: RequirementIntakeRequest,
        request: Request,
        x_demo_fault: str | None = Header(default=None),
    ) -> SolutionDraft:
        return _execute_workflow(
            session_id=payload.session_id,
            raw_message=payload.business_context,
            explicit_intake=payload,
            role="engineer",
            trace_id=request.state.trace_id,
            x_demo_fault=x_demo_fault,
        )

    @app.post(
        "/api/v1/assistant/chat",
        response_model=SolutionDraft,
        tags=["solutions"],
    )
    def assistant_chat(
        payload: AssistantChatRequest,
        request: Request,
        x_demo_fault: str | None = Header(default=None),
    ) -> SolutionDraft:
        return _execute_workflow(
            session_id=payload.session_id,
            raw_message=payload.message,
            explicit_intake=payload.structured_input,
            role=payload.role,
            trace_id=request.state.trace_id,
            x_demo_fault=x_demo_fault,
        )

    @app.get(
        "/api/v1/solutions",
        response_model=list[SolutionDraft],
        tags=["solutions"],
    )
    def list_solutions(
        session_id: str | None = None,
        limit: int = 50,
    ) -> list[SolutionDraft]:
        return app.state.store.list_proposals(
            session_id=session_id, limit=max(1, min(limit, 200))
        )

    @app.get(
        "/api/v1/solutions/{proposal_id}",
        response_model=SolutionDraft,
        tags=["solutions"],
    )
    def get_solution(proposal_id: str) -> SolutionDraft:
        try:
            parsed = str(uuid.UUID(proposal_id))
        except ValueError as exc:
            raise NotFoundError(
                f"Proposal '{proposal_id}' was not found.",
                error_code="PROPOSAL_NOT_FOUND",
            ) from exc
        proposal = app.state.store.get_proposal(parsed)
        if proposal is None:
            raise NotFoundError(
                f"Proposal '{proposal_id}' was not found.",
                error_code="PROPOSAL_NOT_FOUND",
            )
        return proposal

    @app.post(
        "/api/v1/solutions/{proposal_id}/decision",
        response_model=SolutionDraft,
        tags=["review"],
    )
    def decide_solution(
        proposal_id: str,
        payload: DecisionRequest,
        request: Request,
    ) -> SolutionDraft:
        proposal = get_solution(proposal_id)
        if proposal.status not in {"draft", "degraded"}:
            raise ConflictError(
                f"Proposal in status '{proposal.status}' cannot be decided. "
                "Only draft or degraded proposals accept a human review decision.",
                error_code="INVALID_PROPOSAL_STATE",
            )
        decision = DecisionRecord(
            decision=payload.decision,
            reviewer=payload.reviewer,
            comment=payload.comment.strip(),
            decided_at=datetime.now(UTC),
        )
        updated = app.state.store.update_proposal_decision(proposal, decision)
        app.state.store.record_audit(
            trace_id=request.state.trace_id,
            session_id=updated.session_id,
            action="proposal_decision",
            status=decision.decision,
            details={
                "proposal_id": str(updated.proposal_id),
                "reviewer": decision.reviewer,
            },
        )
        return updated

    return app


app = create_app()
