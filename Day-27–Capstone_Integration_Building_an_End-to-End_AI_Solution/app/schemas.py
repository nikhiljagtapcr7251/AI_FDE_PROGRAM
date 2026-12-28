from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _normalize_list(values: list[str], *, max_item_len: int = 240) -> list[str]:
    normalized: list[str] = []
    seen: set[str] = set()
    for raw in values:
        item = raw.strip()
        if not item:
            raise ValueError("List entries must not be blank.")
        if len(item) > max_item_len:
            raise ValueError(
                f"List entries must be {max_item_len} characters or fewer."
            )
        key = item.casefold()
        if key not in seen:
            seen.add(key)
            normalized.append(item)
    return normalized


class ErrorResponse(BaseModel):
    """Consistent error contract returned for all handled API failures."""

    error_code: str
    message: str
    trace_id: str | None = None
    recoverable: bool = True
    fallback_used: bool = False
    details: dict[str, Any] = Field(default_factory=dict)


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    service: str
    version: str
    rag_backend: str
    llm_provider: str
    mcp_enabled: bool
    documents_loaded: int
    sessions_count: int
    proposals_count: int


# ---------------------------------------------------------------------------
# Step 1: Requirement Intake & Normalization
# ---------------------------------------------------------------------------


class RequirementIntakeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: str | None = Field(default=None, max_length=120)
    business_context: str = Field(min_length=5, max_length=4000)
    goals: list[str] = Field(default_factory=list, max_length=12)
    channels: list[str] = Field(default_factory=list, max_length=10)
    systems: list[str] = Field(default_factory=list, max_length=12)
    constraints: list[str] = Field(default_factory=list, max_length=12)
    requirements: list[str] = Field(default_factory=list, max_length=15)
    compliance: list[str] = Field(default_factory=list, max_length=10)
    priority: Literal["low", "medium", "high", "critical"] = "medium"

    @field_validator("business_context")
    @classmethod
    def validate_context(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 5:
            raise ValueError(
                "business_context must contain at least 5 non-space characters."
            )
        return cleaned

    @field_validator(
        "goals",
        "channels",
        "systems",
        "constraints",
        "requirements",
        "compliance",
    )
    @classmethod
    def validate_string_lists(cls, values: list[str]) -> list[str]:
        return _normalize_list(values)


class StructuredRequirement(BaseModel):
    business_context: str
    goals: list[str] = Field(default_factory=list)
    channels: list[str] = Field(default_factory=list)
    systems: list[str] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)
    requirements: list[str] = Field(default_factory=list)
    compliance: list[str] = Field(default_factory=list)
    priority: Literal["low", "medium", "high", "critical"] = "medium"
    inferred_intents: list[str] = Field(default_factory=list)
    data_classification: Literal["public", "internal", "confidential", "regulated"] = (
        "internal"
    )
    needs_clarification: bool = False
    missing_information: list[str] = Field(default_factory=list)
    retrieval_query: str = ""


class RequirementIntakeResponse(BaseModel):
    session_id: str
    trace_id: str
    structured: StructuredRequirement
    extracted_from_free_text: bool = False
    warnings: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Step 2: RAG & Knowledge Management
# ---------------------------------------------------------------------------


class DocumentCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_id: str = Field(min_length=3, max_length=80, pattern=r"^[a-zA-Z0-9._-]+$")
    title: str = Field(min_length=3, max_length=180)
    category: str = Field(default="general", min_length=2, max_length=40)
    channels: list[str] = Field(default_factory=list, max_length=10)
    version: str = Field(default="1.0", min_length=1, max_length=20)
    trusted: bool = True
    content: str = Field(min_length=20, max_length=20000)

    @field_validator("title", "category", "version", "content")
    @classmethod
    def strip_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field must not be blank.")
        return cleaned

    @field_validator("channels")
    @classmethod
    def clean_channels(cls, values: list[str]) -> list[str]:
        return [c.lower() for c in _normalize_list(values, max_item_len=40)]


class DocumentRecord(BaseModel):
    source_id: str
    title: str
    category: str
    channels: list[str]
    version: str
    trusted: bool
    content: str


class DocumentListResponse(BaseModel):
    total: int
    trusted_count: int
    rag_backend: str
    documents: list[DocumentRecord]


class DocumentSearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: str = Field(min_length=2, max_length=1000)
    channels: list[str] = Field(default_factory=list, max_length=10)
    top_k: int = Field(default=4, ge=1, le=10)
    include_untrusted: bool = False


class SourceReference(BaseModel):
    source_id: str
    title: str
    category: str = "general"
    version: str = "1.0"
    score: float = Field(ge=0.0, le=1.0)
    excerpt: str = ""


class DocumentSearchResponse(BaseModel):
    query: str
    rag_backend: str
    total_matches: int
    sources: list[SourceReference]
    excluded_untrusted_count: int = 0


# ---------------------------------------------------------------------------
# Step 4: MCP Tools Contract
# ---------------------------------------------------------------------------


class MCPToolInfo(BaseModel):
    name: str
    description: str
    input_schema: dict[str, Any] = Field(default_factory=dict)
    read_only: bool = True
    allowed_roles: list[str] = Field(default_factory=list)


class MCPToolListResponse(BaseModel):
    mcp_enabled: bool
    transport: str = "stdio"
    server_status: Literal["available", "unavailable", "disabled"]
    tools: list[MCPToolInfo] = Field(default_factory=list)
    error: str | None = None


class MCPToolCallRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tool_name: str = Field(min_length=2, max_length=80)
    arguments: dict[str, Any] = Field(default_factory=dict)
    role: Literal["viewer", "engineer", "architect", "operator"] = "engineer"


class MCPToolCallResult(BaseModel):
    tool_name: str
    status: Literal["ok", "fallback", "denied", "error"]
    duration_ms: float = 0.0
    fallback_used: bool = False
    output: Any = None
    error: str | None = None


# ---------------------------------------------------------------------------
# Steps 3, 5, 6, 8: LangGraph Solution Drafting & Human Approval
# ---------------------------------------------------------------------------


class RecommendationItem(BaseModel):
    area: str
    title: str
    recommendation: str
    rationale: str
    priority: Literal["must", "should", "could"] = "must"
    source_ids: list[str] = Field(default_factory=list)


class ArchitectureComponent(BaseModel):
    name: str
    layer: str
    responsibility: str
    security_boundary: str
    source_ids: list[str] = Field(default_factory=list)


class PhasePlanItem(BaseModel):
    phase: str
    objective: str
    deliverables: list[str] = Field(default_factory=list)
    exit_criteria: str


class ChecklistItem(BaseModel):
    id: str
    phase: str
    task: str
    owner: str
    required: bool = True
    source: str = "mcp:get_implementation_checklist"


class WorkflowNodeTrace(BaseModel):
    node: str
    status: Literal["ok", "skipped", "fallback", "blocked", "error"]
    duration_ms: float
    summary: str


class ValidationFinding(BaseModel):
    severity: Literal["info", "warning", "error"]
    code: str
    message: str


class DecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["approved", "rejected"]
    reviewer: str = Field(min_length=3, max_length=120)
    comment: str = Field(default="", max_length=1000)

    @field_validator("reviewer")
    @classmethod
    def strip_reviewer(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 3:
            raise ValueError("reviewer must contain at least 3 non-space characters.")
        return cleaned


class DecisionRecord(BaseModel):
    decision: Literal["approved", "rejected"]
    reviewer: str
    comment: str
    decided_at: datetime


class SolutionDraft(BaseModel):
    proposal_id: UUID
    session_id: str
    trace_id: str
    turn_number: int = 1
    status: Literal[
        "draft",
        "needs_clarification",
        "degraded",
        "blocked",
        "approved",
        "rejected",
    ]
    created_at: datetime
    updated_at: datetime
    summary: str
    llm_mode: str = "local"
    fallback_used: bool = False
    structured_requirements: StructuredRequirement
    recommendations: list[RecommendationItem] = Field(default_factory=list)
    architecture_components: list[ArchitectureComponent] = Field(default_factory=list)
    phased_plan: list[PhasePlanItem] = Field(default_factory=list)
    checklist: list[ChecklistItem] = Field(default_factory=list)
    sources: list[SourceReference] = Field(default_factory=list)
    mcp_tool_calls: list[MCPToolCallResult] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    open_questions: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    validation_findings: list[ValidationFinding] = Field(default_factory=list)
    workflow_trace: list[WorkflowNodeTrace] = Field(default_factory=list)
    human_approval_required: Literal[True] = True
    decision: DecisionRecord | None = None


class AssistantChatRequest(BaseModel):
    """Unified endpoint schema supporting both free-text follow-ups and structured intake."""

    model_config = ConfigDict(extra="forbid")

    session_id: str | None = Field(default=None, max_length=120)
    message: str = Field(min_length=3, max_length=4000)
    structured_input: RequirementIntakeRequest | None = None
    role: Literal["viewer", "engineer", "architect", "operator"] = "engineer"

    @field_validator("message")
    @classmethod
    def strip_message(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 3:
            raise ValueError("message must contain at least 3 non-space characters.")
        return cleaned


# ---------------------------------------------------------------------------
# Step 7: Session Management & Conversation History
# ---------------------------------------------------------------------------


class SessionCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(default="New CXone Implementation", min_length=2, max_length=120)


class SessionSummary(BaseModel):
    session_id: str
    title: str
    created_at: datetime
    updated_at: datetime
    turn_count: int
    latest_status: str | None = None


class ChatMessageRecord(BaseModel):
    id: int
    session_id: str
    role: Literal["user", "assistant", "system"]
    content: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class AuditLogRecord(BaseModel):
    id: int
    trace_id: str
    session_id: str | None
    action: str
    status: str
    details: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class SessionDetail(BaseModel):
    session_id: str
    title: str
    created_at: datetime
    updated_at: datetime
    turn_count: int
    accumulated_requirements: dict[str, Any] = Field(default_factory=dict)
    messages: list[ChatMessageRecord] = Field(default_factory=list)
    proposal_ids: list[str] = Field(default_factory=list)


class SessionListResponse(BaseModel):
    total: int
    sessions: list[SessionSummary]
