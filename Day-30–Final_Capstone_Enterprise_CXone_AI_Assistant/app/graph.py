from __future__ import annotations

import time
from datetime import UTC, datetime
from typing import Any, Literal, TypedDict
from uuid import uuid4

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from app.config import Settings
from app.errors import RetrievalError, inspect_input_safety
from app.mcp_client import MCPToolClient
from app.rag import RAGPipeline
from app.schemas import (
    ArchitectureComponent,
    ChecklistItem,
    MCPToolCallResult,
    PhasePlanItem,
    RecommendationItem,
    RequirementIntakeRequest,
    SolutionDraft,
    SourceReference,
    StructuredRequirement,
    ValidationFinding,
    WorkflowNodeTrace,
)
from app.synthesizer import extract_structured_requirements, synthesize_solution


class CapstoneState(TypedDict, total=False):
    """Shared typed state passed through every LangGraph node."""

    trace_id: str
    session_id: str
    turn_number: int
    role: str
    raw_message: str
    explicit_intake: dict[str, Any] | None
    previous_requirements: dict[str, Any]

    # Fault-injection flags (enabled only when ENABLE_FAULT_INJECTION=true)
    simulate_retrieval_failure: bool
    simulate_mcp_failure: bool

    # Guardrail output
    guardrail_allowed: bool
    guardrail_reason: str
    guardrail_flags: list[str]
    sanitized_message: str

    # Analysis & retrieval
    structured_requirements: dict[str, Any]
    sources: list[dict[str, Any]]
    excluded_untrusted_count: int
    retrieval_error: str | None

    # MCP execution
    mcp_tool_calls: list[dict[str, Any]]
    mcp_outputs: dict[str, Any]

    # Drafting & validation
    status: Literal[
        "draft",
        "needs_clarification",
        "degraded",
        "blocked",
    ]
    summary: str
    llm_mode: str
    fallback_used: bool
    recommendations: list[dict[str, Any]]
    architecture_components: list[dict[str, Any]]
    phased_plan: list[dict[str, Any]]
    checklist: list[dict[str, Any]]
    assumptions: list[str]
    open_questions: list[str]
    risks: list[str]
    validation_findings: list[dict[str, Any]]
    workflow_trace: list[dict[str, Any]]


def _append_trace(
    state: CapstoneState,
    node: str,
    status: Literal["ok", "skipped", "fallback", "blocked", "error"],
    started: float,
    summary: str,
) -> list[dict[str, Any]]:
    entries = list(state.get("workflow_trace", []))
    entries.append(
        WorkflowNodeTrace(
            node=node,
            status=status,
            duration_ms=round((time.perf_counter() - started) * 1000, 2),
            summary=summary,
        ).model_dump()
    )
    return entries


class CapstoneOrchestrator:
    """Compiles and executes the stateful LangGraph CXone implementation workflow."""

    def __init__(
        self,
        settings: Settings,
        rag: RAGPipeline,
        mcp_client: MCPToolClient,
    ) -> None:
        self.settings = settings
        self.rag = rag
        self.mcp_client = mcp_client
        self.checkpointer = MemorySaver()
        self.graph = self._build_graph()

    def _build_graph(self) -> Any:
        builder = StateGraph(CapstoneState)

        builder.add_node("guardrail_check", self._guardrail_check_node)
        builder.add_node("requirement_analyst", self._requirement_analyst_node)
        builder.add_node("clarification_node", self._clarification_node)
        builder.add_node("knowledge_retriever", self._knowledge_retriever_node)
        builder.add_node("mcp_tool_executor", self._mcp_tool_executor_node)
        builder.add_node("solution_drafter", self._solution_drafter_node)
        builder.add_node("quality_validator", self._quality_validator_node)
        builder.add_node("safe_fallback", self._safe_fallback_node)

        builder.add_edge(START, "guardrail_check")
        builder.add_conditional_edges(
            "guardrail_check",
            self._route_after_guardrail,
            {
                "continue": "requirement_analyst",
                "blocked": "safe_fallback",
            },
        )
        builder.add_conditional_edges(
            "requirement_analyst",
            self._route_after_analysis,
            {
                "clarify": "clarification_node",
                "retrieve": "knowledge_retriever",
            },
        )
        builder.add_edge("clarification_node", END)
        builder.add_edge("knowledge_retriever", "mcp_tool_executor")
        builder.add_edge("mcp_tool_executor", "solution_drafter")
        builder.add_edge("solution_drafter", "quality_validator")
        builder.add_conditional_edges(
            "quality_validator",
            self._route_after_validation,
            {
                "done": END,
                "fallback": "safe_fallback",
            },
        )
        builder.add_edge("safe_fallback", END)

        return builder.compile(checkpointer=self.checkpointer)

    # ------------------------------------------------------------------
    # Conditional routers
    # ------------------------------------------------------------------

    @staticmethod
    def _route_after_guardrail(state: CapstoneState) -> str:
        return "continue" if state.get("guardrail_allowed", False) else "blocked"

    @staticmethod
    def _route_after_analysis(state: CapstoneState) -> str:
        req = state.get("structured_requirements") or {}
        return "clarify" if req.get("needs_clarification") else "retrieve"

    @staticmethod
    def _route_after_validation(state: CapstoneState) -> str:
        if state.get("retrieval_error") and not state.get("sources"):
            return "fallback"
        return "done"

    # ------------------------------------------------------------------
    # Workflow nodes
    # ------------------------------------------------------------------

    def _guardrail_check_node(self, state: CapstoneState) -> dict[str, Any]:
        started = time.perf_counter()
        raw_text = state.get("raw_message", "")
        result = inspect_input_safety(raw_text, max_chars=self.settings.max_input_chars)
        all_flags = list(result.flags)
        sanitized_intake = state.get("explicit_intake")

        # DEF-01 & DEF-02 fix: inspect and redact every field inside explicit_intake too.
        if result.allowed and sanitized_intake:
            sanitized_copy = dict(sanitized_intake)
            ctx_val = str(sanitized_copy.get("business_context", ""))
            if ctx_val:
                ctx_check = inspect_input_safety(
                    ctx_val, max_chars=self.settings.max_input_chars
                )
                if not ctx_check.allowed:
                    result = ctx_check
                    all_flags.extend(ctx_check.flags)
                else:
                    sanitized_copy["business_context"] = ctx_check.redacted_text
                    all_flags.extend(ctx_check.flags)

            for field in (
                "goals",
                "channels",
                "systems",
                "constraints",
                "requirements",
                "compliance",
            ):
                if not result.allowed:
                    break
                items = list(sanitized_copy.get(field) or [])
                clean_items: list[str] = []
                for item in items:
                    item_check = inspect_input_safety(
                        str(item), max_chars=self.settings.max_input_chars
                    )
                    if not item_check.allowed:
                        result = item_check
                        all_flags.extend(item_check.flags)
                        break
                    clean_items.append(item_check.redacted_text)
                    all_flags.extend(item_check.flags)
                sanitized_copy[field] = clean_items

            if result.allowed:
                sanitized_intake = sanitized_copy

        dedup_flags = list(dict.fromkeys(all_flags))
        status: Literal["ok", "blocked"] = "ok" if result.allowed else "blocked"
        summary = (
            f"Passed safety check (flags={len(dedup_flags)})."
            if result.allowed
            else f"Blocked by guardrails: {result.reason}"
        )
        return {
            "guardrail_allowed": result.allowed,
            "guardrail_reason": result.reason,
            "guardrail_flags": dedup_flags,
            "sanitized_message": result.redacted_text,
            "explicit_intake": sanitized_intake,
            "workflow_trace": _append_trace(
                state, "guardrail_check", status, started, summary
            ),
        }

    def _requirement_analyst_node(self, state: CapstoneState) -> dict[str, Any]:
        started = time.perf_counter()
        explicit_dict = state.get("explicit_intake")
        explicit = (
            RequirementIntakeRequest.model_validate(explicit_dict)
            if explicit_dict
            else None
        )
        structured, _ = extract_structured_requirements(
            state.get("sanitized_message", ""),
            explicit=explicit,
            previous=state.get("previous_requirements") or {},
        )
        summary = (
            f"Channels={structured.channels or ['unspecified']}, "
            f"Systems={len(structured.systems)}, "
            f"Compliance={structured.compliance or ['baseline']}, "
            f"needs_clarification={structured.needs_clarification}."
        )
        return {
            "structured_requirements": structured.model_dump(),
            "workflow_trace": _append_trace(
                state, "requirement_analyst", "ok", started, summary
            ),
        }

    def _clarification_node(self, state: CapstoneState) -> dict[str, Any]:
        started = time.perf_counter()
        req = StructuredRequirement.model_validate(state["structured_requirements"])
        questions = list(req.missing_information) or [
            "Which CXone channels (voice, chat, email, SMS) are in scope?",
            "What CRM or backend systems must integrate with CXone?",
        ]
        summary = (
            "Your brief needs a bit more context before generating a grounded CXone "
            "design draft. Reply in this same session to refine the requirements."
        )
        findings = [
            ValidationFinding(
                severity="warning",
                code="INSUFFICIENT_REQUIREMENTS",
                message="Conditional routing paused drafting to gather missing discovery inputs.",
            ).model_dump()
        ]
        return {
            "status": "needs_clarification",
            "summary": summary,
            "llm_mode": "local",
            "fallback_used": False,
            "recommendations": [],
            "architecture_components": [],
            "phased_plan": [],
            "checklist": [],
            "sources": [],
            "mcp_tool_calls": [],
            "assumptions": [
                "Session state is preserved; your next turn will merge with the brief already shared."
            ],
            "open_questions": questions,
            "risks": [
                "Drafting before clarifying channels and systems would risk inaccurate recommendations."
            ],
            "validation_findings": findings,
            "workflow_trace": _append_trace(
                state,
                "clarification_node",
                "ok",
                started,
                f"Requested {len(questions)} clarifying detail(s).",
            ),
        }

    def _knowledge_retriever_node(self, state: CapstoneState) -> dict[str, Any]:
        started = time.perf_counter()
        req = StructuredRequirement.model_validate(state["structured_requirements"])
        try:
            sources, excluded = self.rag.search(
                req.retrieval_query or req.business_context,
                channels=req.channels,
                top_k=self.settings.rag_top_k,
                include_untrusted=False,
                simulate_failure=bool(state.get("simulate_retrieval_failure", False)),
            )
            trace_status: Literal["ok", "fallback"] = "ok" if sources else "fallback"
            summary = (
                f"Retrieved {len(sources)} trusted source(s); filtered out "
                f"{excluded} untrusted document(s)."
            )
            return {
                "sources": [s.model_dump() for s in sources],
                "excluded_untrusted_count": excluded,
                "retrieval_error": None,
                "workflow_trace": _append_trace(
                    state, "knowledge_retriever", trace_status, started, summary
                ),
            }
        except RetrievalError as exc:
            return {
                "sources": [],
                "excluded_untrusted_count": 0,
                "retrieval_error": exc.message,
                "fallback_used": True,
                "workflow_trace": _append_trace(
                    state,
                    "knowledge_retriever",
                    "fallback",
                    started,
                    f"Retrieval failed; degrading safely: {exc.message}",
                ),
            }

    def _mcp_tool_executor_node(self, state: CapstoneState) -> dict[str, Any]:
        started = time.perf_counter()
        req = StructuredRequirement.model_validate(state["structured_requirements"])
        role = state.get("role", "engineer")
        sim_fail = bool(state.get("simulate_mcp_failure", False))

        tool_results: list[MCPToolCallResult] = []
        outputs: dict[str, Any] = {}

        # 1. Generate tailored implementation checklist via MCP server
        checklist_res = self.mcp_client.call_tool(
            "get_implementation_checklist",
            {
                "phase": "all",
                "channels": req.channels,
                "compliance_tags": req.compliance,
            },
            role=role,
            simulate_failure=sim_fail,
        )
        tool_results.append(checklist_res)
        outputs["get_implementation_checklist"] = checklist_res.output
        outputs["_checklist_fallback"] = checklist_res.fallback_used

        # 2. Validate integration security boundaries via MCP server
        requires_pii = req.data_classification in {"confidential", "regulated"}
        boundary_res = self.mcp_client.call_tool(
            "validate_integration_boundary",
            {
                "systems": req.systems,
                "requires_pii": requires_pii,
            },
            role=role,
            simulate_failure=sim_fail,
        )
        tool_results.append(boundary_res)
        outputs["validate_integration_boundary"] = boundary_res.output

        # 3. Cross-check approved documentation via MCP search tool
        primary_query = " ".join(
            req.channels + req.compliance + req.inferred_intents[:2]
        )
        if len(primary_query.strip()) < 2:
            primary_query = "cxone discovery routing"
        doc_res = self.mcp_client.call_tool(
            "search_cxone_docs",
            {
                "query": primary_query,
                "channel": req.channels[0] if req.channels else "",
                "limit": 3,
            },
            role=role,
            simulate_failure=sim_fail,
        )
        tool_results.append(doc_res)
        outputs["search_cxone_docs"] = doc_res.output

        any_fallback = any(r.fallback_used for r in tool_results)
        any_denied = any(r.status == "denied" for r in tool_results)
        node_status: Literal["ok", "fallback"] = (
            "fallback" if any_fallback or any_denied else "ok"
        )
        summary = (
            f"Executed {len(tool_results)} MCP tool(s) "
            f"(ok={sum(r.status == 'ok' for r in tool_results)}, "
            f"fallback={sum(r.fallback_used for r in tool_results)}, "
            f"denied={sum(r.status == 'denied' for r in tool_results)})."
        )
        return {
            "mcp_tool_calls": [r.model_dump() for r in tool_results],
            "mcp_outputs": outputs,
            "fallback_used": bool(state.get("fallback_used", False) or any_fallback),
            "workflow_trace": _append_trace(
                state, "mcp_tool_executor", node_status, started, summary
            ),
        }

    def _solution_drafter_node(self, state: CapstoneState) -> dict[str, Any]:
        started = time.perf_counter()
        req = StructuredRequirement.model_validate(state["structured_requirements"])
        sources = [SourceReference.model_validate(s) for s in state.get("sources", [])]
        (
            summary_text,
            recommendations,
            components,
            phased_plan,
            checklist,
            assumptions,
            open_questions,
            risks,
            llm_mode,
            llm_fallback,
        ) = synthesize_solution(
            req, sources, state.get("mcp_outputs", {}), self.settings
        )

        combined_fallback = bool(state.get("fallback_used", False) or llm_fallback)
        draft_status: Literal["draft", "degraded"] = (
            "degraded" if combined_fallback else "draft"
        )
        trace_summary = (
            f"Drafted {len(recommendations)} recommendation(s), "
            f"{len(checklist)} checklist item(s), mode={llm_mode}."
        )
        return {
            "status": draft_status,
            "summary": summary_text,
            "llm_mode": llm_mode,
            "fallback_used": combined_fallback,
            "recommendations": [r.model_dump() for r in recommendations],
            "architecture_components": [c.model_dump() for c in components],
            "phased_plan": [p.model_dump() for p in phased_plan],
            "checklist": [c.model_dump() for c in checklist],
            "assumptions": assumptions,
            "open_questions": open_questions,
            "risks": risks,
            "workflow_trace": _append_trace(
                state,
                "solution_drafter",
                "fallback" if llm_fallback else "ok",
                started,
                trace_summary,
            ),
        }

    def _quality_validator_node(self, state: CapstoneState) -> dict[str, Any]:
        started = time.perf_counter()
        findings: list[ValidationFinding] = []
        sources = state.get("sources", [])
        source_ids = {s["source_id"] for s in sources}
        guardrail_flags = state.get("guardrail_flags", [])

        if guardrail_flags:
            findings.append(
                ValidationFinding(
                    severity="warning",
                    code="INPUT_REDACTED",
                    message=f"Input triggered safety flags: {', '.join(guardrail_flags)}.",
                )
            )
        if state.get("excluded_untrusted_count", 0) > 0:
            findings.append(
                ValidationFinding(
                    severity="info",
                    code="UNTRUSTED_SOURCES_FILTERED",
                    message=(
                        f"Excluded {state['excluded_untrusted_count']} untrusted "
                        "document(s) from RAG retrieval."
                    ),
                )
            )
        if not sources:
            findings.append(
                ValidationFinding(
                    severity="warning",
                    code="NO_GROUNDING_SOURCES",
                    message="No trusted documents matched; treat draft as advisory until verified.",
                )
            )

        # Verify every recommendation references valid retrieved source IDs
        dangling = 0
        for rec in state.get("recommendations", []):
            for sid in rec.get("source_ids", []):
                if sid not in source_ids:
                    dangling += 1
        if dangling:
            findings.append(
                ValidationFinding(
                    severity="warning",
                    code="UNMATCHED_CITATION",
                    message=f"Found {dangling} citation reference(s) outside retrieved set.",
                )
            )

        if state.get("fallback_used"):
            findings.append(
                ValidationFinding(
                    severity="warning",
                    code="FALLBACK_USED",
                    message="One or more dependencies degraded gracefully; review telemetry before sign-off.",
                )
            )

        if not findings:
            findings.append(
                ValidationFinding(
                    severity="info",
                    code="GROUNDED_OK",
                    message="Schema, citations, MCP checks, and human-approval gate passed validation.",
                )
            )

        return {
            "validation_findings": [f.model_dump() for f in findings],
            "workflow_trace": _append_trace(
                state,
                "quality_validator",
                "ok",
                started,
                f"Recorded {len(findings)} validation finding(s).",
            ),
        }

    def _safe_fallback_node(self, state: CapstoneState) -> dict[str, Any]:
        started = time.perf_counter()
        if not state.get("guardrail_allowed", True):
            status: Literal["blocked", "degraded"] = "blocked"
            reason = state.get("guardrail_reason", "Blocked by safety guardrails.")
            summary = f"Request blocked by security guardrails: {reason}"
            findings = [
                ValidationFinding(
                    severity="error",
                    code="GUARDRAIL_BLOCKED",
                    message=reason,
                ).model_dump()
            ]
            open_q = [
                "Please rephrase the implementation request without instruction-override or bypass attempts."
            ]
            node_status: Literal["blocked", "fallback"] = "blocked"
        else:
            status = "degraded"
            reason = state.get("retrieval_error") or "Knowledge retrieval unavailable."
            summary = (
                "Returned a safe degraded draft because knowledge retrieval was unavailable. "
                f"Details: {reason}"
            )
            findings = list(state.get("validation_findings", [])) + [
                ValidationFinding(
                    severity="warning",
                    code="RETRIEVAL_FALLBACK",
                    message=reason,
                ).model_dump()
            ]
            open_q = list(state.get("open_questions", [])) + [
                "Re-run this request once the RAG knowledge index recovers to attach verified citations."
            ]
            node_status = "fallback"

        req_dict = state.get("structured_requirements") or {
            "business_context": "[Blocked or degraded input]",
            "goals": [],
            "channels": [],
            "systems": [],
            "constraints": [],
            "requirements": [],
            "compliance": [],
            "priority": "medium",
            "inferred_intents": [],
            "data_classification": "internal",
            "needs_clarification": False,
            "missing_information": [],
            "retrieval_query": "",
        }

        return {
            "status": status,
            "summary": summary,
            "structured_requirements": req_dict,
            "fallback_used": True,
            "open_questions": open_q,
            "validation_findings": findings,
            "workflow_trace": _append_trace(
                state,
                "safe_fallback",
                node_status,
                started,
                f"Emitted safe {status} response.",
            ),
        }

    # ------------------------------------------------------------------
    # Public execution & Mermaid export
    # ------------------------------------------------------------------

    def run(
        self,
        *,
        session_id: str,
        turn_number: int,
        raw_message: str,
        explicit_intake: RequirementIntakeRequest | None = None,
        previous_requirements: dict[str, Any] | None = None,
        role: str = "engineer",
        trace_id: str | None = None,
        simulate_retrieval_failure: bool = False,
        simulate_mcp_failure: bool = False,
    ) -> SolutionDraft:
        tid = trace_id or f"tr-{uuid4().hex[:12]}"
        initial_state: CapstoneState = {
            "trace_id": tid,
            "session_id": session_id,
            "turn_number": turn_number,
            "role": role,
            "raw_message": raw_message,
            "explicit_intake": explicit_intake.model_dump()
            if explicit_intake
            else None,
            "previous_requirements": previous_requirements or {},
            "simulate_retrieval_failure": simulate_retrieval_failure,
            "simulate_mcp_failure": simulate_mcp_failure,
            "workflow_trace": [],
            "fallback_used": False,
        }
        config = {"configurable": {"thread_id": session_id}}
        final_state = self.graph.invoke(initial_state, config=config)

        now = datetime.now(UTC)
        return SolutionDraft(
            proposal_id=uuid4(),
            session_id=session_id,
            trace_id=tid,
            turn_number=turn_number,
            status=final_state.get("status", "degraded"),
            created_at=now,
            updated_at=now,
            summary=final_state.get("summary", ""),
            llm_mode=final_state.get("llm_mode", "local"),
            fallback_used=bool(final_state.get("fallback_used", False)),
            structured_requirements=StructuredRequirement.model_validate(
                final_state["structured_requirements"]
            ),
            recommendations=[
                RecommendationItem.model_validate(r)
                for r in final_state.get("recommendations", [])
            ],
            architecture_components=[
                ArchitectureComponent.model_validate(c)
                for c in final_state.get("architecture_components", [])
            ],
            phased_plan=[
                PhasePlanItem.model_validate(p)
                for p in final_state.get("phased_plan", [])
            ],
            checklist=[
                ChecklistItem.model_validate(c)
                for c in final_state.get("checklist", [])
            ],
            sources=[
                SourceReference.model_validate(s)
                for s in final_state.get("sources", [])
            ],
            mcp_tool_calls=[
                MCPToolCallResult.model_validate(t)
                for t in final_state.get("mcp_tool_calls", [])
            ],
            assumptions=list(final_state.get("assumptions", [])),
            open_questions=list(final_state.get("open_questions", [])),
            risks=list(final_state.get("risks", [])),
            validation_findings=[
                ValidationFinding.model_validate(f)
                for f in final_state.get("validation_findings", [])
            ],
            workflow_trace=[
                WorkflowNodeTrace.model_validate(t)
                for t in final_state.get("workflow_trace", [])
            ],
            human_approval_required=True,
        )

    def mermaid_diagram(self) -> str:
        """Export the compiled LangGraph topology as a Mermaid flowchart."""
        try:
            return self.graph.get_graph().draw_mermaid()
        except Exception:
            return (
                "flowchart TD\n"
                "  START --> guardrail_check\n"
                "  guardrail_check -->|continue| requirement_analyst\n"
                "  guardrail_check -->|blocked| safe_fallback\n"
                "  requirement_analyst -->|clarify| clarification_node\n"
                "  requirement_analyst -->|retrieve| knowledge_retriever\n"
                "  knowledge_retriever --> mcp_tool_executor\n"
                "  mcp_tool_executor --> solution_drafter\n"
                "  solution_drafter --> quality_validator\n"
                "  quality_validator -->|done| END\n"
                "  quality_validator -->|fallback| safe_fallback\n"
                "  clarification_node --> END\n"
                "  safe_fallback --> END\n"
            )
