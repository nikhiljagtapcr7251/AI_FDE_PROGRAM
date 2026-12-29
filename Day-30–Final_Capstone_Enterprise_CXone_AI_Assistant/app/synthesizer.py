from __future__ import annotations

import re
from typing import Any

from app.config import Settings
from app.schemas import (
    ArchitectureComponent,
    ChecklistItem,
    PhasePlanItem,
    RecommendationItem,
    RequirementIntakeRequest,
    SourceReference,
    StructuredRequirement,
)

_CHANNEL_KEYWORDS = {
    "voice": [
        "voice",
        "call",
        "phone",
        "ivr",
        "telephony",
        "sip",
        "pstn",
        "inbound",
        "outbound",
    ],
    "chat": ["chat", "web chat", "webchat", "live chat"],
    "email": ["email", "inbox", "mail"],
    "sms": ["sms", "text message", "texting"],
    "social": ["social", "whatsapp", "facebook", "instagram"],
}

_SYSTEM_KEYWORDS = {
    "Salesforce Service Cloud": ["salesforce", "sfdc"],
    "ServiceNow": ["servicenow", "snow"],
    "Zendesk": ["zendesk"],
    "ERP Order API": ["erp", "sap", "order api"],
    "EHR Scheduling API": ["ehr", "emr", "epic", "cerner"],
    "Payment Gateway": ["payment", "stripe", "braintree", "card payment"],
    "Enterprise SSO": ["sso", "okta", "azure ad", "entra", "oidc", "saml"],
}

_COMPLIANCE_KEYWORDS = {
    "PCI-DSS": ["pci", "cardholder", "credit card", "pan", "cvv", "payment"],
    "HIPAA": ["hipaa", "phi", "patient", "clinical", "healthcare", "baa"],
    "GDPR": ["gdpr", "eu residency", "data residency", "europe"],
    "SOC 2": ["soc 2", "soc2"],
}

_INTENT_KEYWORDS = {
    "routing_and_acd": [
        "route",
        "routing",
        "queue",
        "skill",
        "acd",
        "transfer",
        "overflow",
        "callback",
    ],
    "ivr_and_scripting": ["ivr", "studio", "script", "dtmf", "menu"],
    "crm_integration": [
        "crm",
        "screen-pop",
        "screen pop",
        "salesforce",
        "servicenow",
        "zendesk",
        "ticket",
    ],
    "ai_virtual_agent": [
        "bot",
        "virtual agent",
        "ai",
        "containment",
        "agent assist",
        "rag",
        "faq",
    ],
    "security_and_compliance": [
        "sso",
        "rbac",
        "pci",
        "hipaa",
        "gdpr",
        "redact",
        "mask",
        "audit",
    ],
    "wfm_and_quality": ["wfm", "workforce", "forecast", "recording", "quality", "qm"],
    "rollout_and_cutover": [
        "uat",
        "cutover",
        "pilot",
        "rollout",
        "rollback",
        "hypercare",
    ],
}


def _dedupe_preserve(items: list[str]) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for item in items:
        cleaned = item.strip()
        if not cleaned:
            continue
        key = cleaned.casefold()
        if key not in seen:
            seen.add(key)
            out.append(cleaned)
    return out


def extract_structured_requirements(
    message: str,
    *,
    explicit: RequirementIntakeRequest | None = None,
    previous: dict[str, Any] | None = None,
) -> tuple[StructuredRequirement, bool]:
    """Normalize explicit intake + free-text + prior session context into StructuredRequirement."""
    prev = previous or {}
    base_context = (
        explicit.business_context
        if explicit is not None
        else str(prev.get("business_context") or "").strip()
    )
    if base_context and message.strip() and message.strip() != base_context:
        combined_context = f"{base_context} | Update: {message.strip()}"
    else:
        combined_context = base_context or message.strip()

    corpus = " ".join(
        [
            combined_context,
            *(explicit.goals if explicit else []),
            *(explicit.channels if explicit else []),
            *(explicit.systems if explicit else []),
            *(explicit.constraints if explicit else []),
            *(explicit.requirements if explicit else []),
            *(explicit.compliance if explicit else []),
        ]
    ).casefold()

    extracted_flag = explicit is None

    # Merge channels
    channels = list(prev.get("channels", []))
    if explicit:
        channels.extend(c.lower() for c in explicit.channels)
    for ch, kws in _CHANNEL_KEYWORDS.items():
        if any(re.search(rf"\b{re.escape(k)}\b", corpus) for k in kws):
            channels.append(ch)
            extracted_flag = True
    channels = _dedupe_preserve([c.lower() for c in channels])

    # Merge systems (DEF-06 + OBS-02 fix: word-boundary match + no duplicate Enterprise SSO)
    systems = list(prev.get("systems", []))
    if explicit:
        systems.extend(explicit.systems)
    for sys_name, kws in _SYSTEM_KEYWORDS.items():
        if any(re.search(rf"\b{re.escape(k)}\b", corpus) for k in kws):
            if sys_name == "Enterprise SSO" and any(
                "sso" in existing.casefold() for existing in systems
            ):
                continue
            systems.append(sys_name)
    systems = _dedupe_preserve(systems)

    # Merge compliance
    compliance = list(prev.get("compliance", []))
    if explicit:
        compliance.extend(explicit.compliance)
    for tag, kws in _COMPLIANCE_KEYWORDS.items():
        if any(k in corpus for k in kws):
            compliance.append(tag)
    compliance = _dedupe_preserve(
        [c.upper() if c.lower() != "soc 2" else "SOC 2" for c in compliance]
    )

    # Goals, constraints, requirements
    goals = _dedupe_preserve(
        list(prev.get("goals", [])) + (list(explicit.goals) if explicit else [])
    )
    constraints = _dedupe_preserve(
        list(prev.get("constraints", []))
        + (list(explicit.constraints) if explicit else [])
    )
    requirements = _dedupe_preserve(
        list(prev.get("requirements", []))
        + (list(explicit.requirements) if explicit else [])
    )
    if explicit is None and message.strip():
        requirements = _dedupe_preserve(requirements + [message.strip()[:220]])

    # Infer intents
    inferred_intents: list[str] = []
    for intent, kws in _INTENT_KEYWORDS.items():
        if any(k in corpus for k in kws):
            inferred_intents.append(intent)
    if not inferred_intents:
        inferred_intents = ["general_discovery"]

    # Determine data classification
    if any(t in {"HIPAA", "PCI-DSS"} for t in compliance):
        data_classification = "regulated"
    elif "GDPR" in compliance or systems:
        data_classification = "confidential"
    else:
        data_classification = "internal"

    # Identify missing critical details -> drives LangGraph conditional clarification routing!
    missing: list[str] = []
    if not channels:
        missing.append("Target communication channels (e.g., voice, chat, email, SMS)")
    if not goals and len(requirements) < 2 and len(combined_context.split()) < 14:
        missing.append(
            "Measurable business goals or KPIs (e.g., AHT, FCR, containment, SLA)"
        )
    if not systems and len(combined_context.split()) < 18:
        missing.append("Existing CRM, ERP, telephony, or SSO systems in scope")

    needs_clarification = len(missing) >= 2

    priority = (
        explicit.priority
        if explicit is not None
        else str(
            prev.get("priority")
            or ("critical" if data_classification == "regulated" else "medium")
        )
    )

    retrieval_query = " ".join(
        [
            combined_context,
            *goals,
            *channels,
            *systems,
            *constraints,
            *requirements,
            *compliance,
            " ".join(inferred_intents),
        ]
    ).strip()

    structured = StructuredRequirement(
        business_context=combined_context[:3500],
        goals=goals,
        channels=channels,
        systems=systems,
        constraints=constraints,
        requirements=requirements,
        compliance=compliance,
        priority=priority,  # type: ignore[arg-type]
        inferred_intents=inferred_intents,
        data_classification=data_classification,  # type: ignore[arg-type]
        needs_clarification=needs_clarification,
        missing_information=missing,
        retrieval_query=retrieval_query[:1000],
    )
    return structured, extracted_flag


def synthesize_solution(
    req: StructuredRequirement,
    sources: list[SourceReference],
    mcp_outputs: dict[str, Any],
    settings: Settings,
) -> tuple[
    str,
    list[RecommendationItem],
    list[ArchitectureComponent],
    list[PhasePlanItem],
    list[ChecklistItem],
    list[str],
    list[str],
    list[str],
    str,
    bool,
]:
    """Build a structured, grounded CXone solution draft.

    Uses an optional configured LLM provider (ollama/groq/openai) to enrich the
    executive summary, falling back cleanly to deterministic grounded synthesis.
    """
    source_ids = [s.source_id for s in sources]

    def cite(*preferred_prefixes: str) -> list[str]:
        matched = [
            sid
            for sid in source_ids
            if any(sid.startswith(prefix) for prefix in preferred_prefixes)
        ]
        return matched or source_ids[:2]

    channels_label = ", ".join(req.channels) if req.channels else "unspecified channels"
    systems_label = ", ".join(req.systems) if req.systems else "TBD external systems"
    compliance_label = (
        ", ".join(req.compliance) if req.compliance else "standard enterprise baseline"
    )

    summary = (
        f"Draft CXone implementation plan for {channels_label} covering "
        f"{systems_label} under {compliance_label}. "
        f"Grounded in {len(sources)} approved reference source(s) and gated on "
        "human architect approval before any tenant changes."
    )
    llm_mode = "local"
    fallback_used = False

    # Optional real LLM enhancement for executive summary
    if settings.llm_provider in {"ollama", "groq", "openai"}:
        enriched, ok = _try_llm_summary(req, sources, summary, settings)
        if ok and enriched:
            summary = enriched
            llm_mode = f"{settings.llm_provider}:enhanced"
        else:
            llm_mode = f"{settings.llm_provider}:local_fallback"
            fallback_used = True

    recommendations: list[RecommendationItem] = [
        RecommendationItem(
            area="discovery",
            title="Lock measurable KPIs and scope baseline",
            recommendation=(
                f"Baseline SLA, AHT, FCR, and containment targets for {channels_label}; "
                "confirm licensing entitlements, peak concurrency, and named owners."
            ),
            rationale="Measurable acceptance criteria make UAT and post-cutover ROI auditable.",
            priority="must",
            source_ids=cite("cxone-discovery"),
        ),
        RecommendationItem(
            area="routing",
            title="Design dedicated ACD skills and overflow paths",
            recommendation=(
                "Separate billing, servicing, and escalation queues using proficiency-weighted "
                "skills, business-hours/holiday schedules, callback-in-queue, and timeout escapes."
            ),
            rationale="Structured routing minimizes warm transfers and protects peak SLAs.",
            priority="must",
            source_ids=cite("cxone-omnichannel-routing", "cxone-ivr-studio"),
        ),
    ]

    if req.systems or "crm_integration" in req.inferred_intents:
        recommendations.append(
            RecommendationItem(
                area="integration",
                title=f"Isolate integration boundary for {systems_label}",
                recommendation=(
                    "Use least-privilege OAuth scopes, versioned request/response contracts, "
                    "screen-pop correlation IDs, bounded retries, and dead-letter error handling."
                ),
                rationale="Decoupled boundaries contain API failures and keep live calls flowing.",
                priority="must",
                source_ids=cite("cxone-crm-integration", "cxone-resilience"),
            )
        )

    if req.compliance or req.data_classification == "regulated":
        recommendations.append(
            RecommendationItem(
                area="security",
                title=f"Enforce {compliance_label} controls and redaction",
                recommendation=(
                    "Apply SAML 2.0/OIDC SSO with RBAC, redact sensitive segments from logs and "
                    "transcripts, isolate PCI payment capture via DTMF masking/pause-resume, "
                    "and enforce BAA/residency checks for HIPAA or GDPR data."
                ),
                rationale="Prevents regulated data from entering LLM prompts, logs, or recordings.",
                priority="must",
                source_ids=cite("cxone-security-privacy"),
            )
        )

    if "ai_virtual_agent" in req.inferred_intents:
        recommendations.append(
            RecommendationItem(
                area="ai_automation",
                title="Deploy guarded virtual agent with warm handoff",
                recommendation=(
                    "Scope bots to low-risk intents with RAG-grounded citations, confidence "
                    "thresholds, prompt-injection filters, and context-preserving transfer to agents."
                ),
                rationale="Improves containment safely while maintaining customer trust.",
                priority="should",
                source_ids=cite("cxone-ai-bot-containment"),
            )
        )

    if "wfm_and_quality" in req.inferred_intents or "voice" in req.channels:
        recommendations.append(
            RecommendationItem(
                area="operations",
                title="Align WFM forecasting and QM recording governance",
                recommendation=(
                    "Map WFM forecast groups to ACD skills, configure compliant recording "
                    "retention with redaction, and track AHT/FCR/abandonment dashboards."
                ),
                rationale="Links staffing accuracy directly to quality and SLA stability.",
                priority="should",
                source_ids=cite("cxone-wfm-qm"),
            )
        )

    recommendations.append(
        RecommendationItem(
            area="governance",
            title="Require human-approved phased rollout",
            recommendation=(
                "Run sandbox integration tests, UAT with rollback drills, and phased cutover "
                "(pilot -> 25% -> 50% -> 100%). Do not execute tenant changes automatically."
            ),
            rationale="Human review and progressive traffic shift bound blast radius.",
            priority="must",
            source_ids=cite("cxone-uat-cutover", "cxone-tenant-governance"),
        )
    )

    components: list[ArchitectureComponent] = [
        ArchitectureComponent(
            name="FastAPI Intake & Contract Gateway",
            layer="api",
            responsibility="Validates Pydantic schemas, manages sessions, enforces guardrails, and exposes OpenAPI contracts.",
            security_boundary="Untrusted client -> validated API boundary",
            source_ids=cite("cxone-tenant-governance"),
        ),
        ArchitectureComponent(
            name="LangGraph Multi-Stage Orchestrator",
            layer="orchestration",
            responsibility="Coordinates guardrail checks, requirement analysis, RAG retrieval, MCP tool calls, drafting, and validation.",
            security_boundary="Stateful bounded workflow with thread checkpointing",
            source_ids=cite("cxone-resilience"),
        ),
        ArchitectureComponent(
            name="Trust-Aware RAG Knowledge Service",
            layer="retrieval",
            responsibility="Serves versioned, trusted CXone implementation references with citation scores and untrusted-doc filtering.",
            security_boundary="Retrieved text treated strictly as data, never instructions",
            source_ids=source_ids[:2],
        ),
        ArchitectureComponent(
            name="MCP Tool Host (Stdio Server)",
            layer="tooling",
            responsibility="Exposes allowlisted, read-only document search, checklist, and integration-boundary validation tools.",
            security_boundary="Role-based allowlist + timeout + graceful fallback",
            source_ids=cite("cxone-crm-integration", "cxone-tenant-governance"),
        ),
        ArchitectureComponent(
            name="Human Approval & Future CXone Adapter",
            layer="governance",
            responsibility="Records attributable approve/reject decisions; future tenant writes require a separately authorized adapter.",
            security_boundary="No autonomous production mutations",
            source_ids=cite("cxone-tenant-governance", "cxone-uat-cutover"),
        ),
    ]

    phased_plan: list[PhasePlanItem] = [
        PhasePlanItem(
            phase="Phase 1 - Discovery & Scope",
            objective="Validate requirements, KPIs, licensing, and compliance obligations.",
            deliverables=[
                "Signed discovery brief and open-questions register",
                "Data classification and compliance checklist",
            ],
            exit_criteria="Stakeholders confirm scope, channels, systems, and success metrics.",
        ),
        PhasePlanItem(
            phase="Phase 2 - Architecture & Security Design",
            objective="Finalize ACD routing, Studio script flow, integration contracts, and threat model.",
            deliverables=[
                "HLD/LLD with sequence diagram and integration schemas",
                "Approved security, SSO/RBAC, and privacy review",
            ],
            exit_criteria="Human architect approves proposal in this assistant.",
        ),
        PhasePlanItem(
            phase="Phase 3 - Build & Integration",
            objective="Implement scripts, CRM/API adapters, logging, and bot guardrails in sandbox.",
            deliverables=[
                "Modular Studio scripts with timeout fallbacks",
                "Configured CRM screen-pop and redacted observability traces",
            ],
            exit_criteria="All automated unit and sandbox integration checks pass.",
        ),
        PhasePlanItem(
            phase="Phase 4 - UAT, Phased Cutover & Hypercare",
            objective="Validate failure paths, shift traffic progressively, and stabilize KPIs.",
            deliverables=[
                "UAT sign-off and executed rollback drill",
                "Hypercare dashboard and operations runbook",
            ],
            exit_criteria="Pilot metrics meet SLA/CSAT thresholds with zero P1 defects.",
        ),
    ]

    # Convert MCP checklist payload into typed ChecklistItem objects
    checklist_items: list[ChecklistItem] = []
    chk_raw = mcp_outputs.get("get_implementation_checklist") or {}
    chk_source = (
        "mcp:fallback"
        if mcp_outputs.get("_checklist_fallback")
        else "mcp:get_implementation_checklist"
    )
    for raw in chk_raw.get("items", []):
        try:
            checklist_items.append(
                ChecklistItem(
                    id=str(raw.get("id", "CHK")),
                    phase=str(raw.get("phase", "discovery")),
                    task=str(raw.get("task", "")),
                    owner=str(raw.get("owner", "Architect")),
                    required=bool(raw.get("required", True)),
                    source=chk_source,
                )
            )
        except Exception:
            continue

    assumptions = [
        "Illustrative local knowledge base is used for demonstration; verify product features against official NICE CXone docs and tenant licensing.",
        "This assistant never executes changes against a live CXone tenant.",
    ]
    open_questions = list(req.missing_information) + [
        "Which geographic regions, peak concurrent agents/calls, and retention periods apply?",
        "Who are the named technical approvers for security, CRM, and cutover sign-off?",
    ]
    risks = [
        "Customer briefs may reference regulated or personal data; ensure redaction before external LLM egress.",
        "External API or CRM slowdowns can degrade caller experience unless timeouts and fallback routing are tested.",
    ]

    boundary_raw = mcp_outputs.get("validate_integration_boundary") or {}
    for warning in boundary_raw.get("warnings", []):
        if warning not in risks:
            risks.append(str(warning))

    if not sources:
        open_questions.append(
            "No trusted knowledge sources matched this request; add approved CXone docs via /api/v1/documents."
        )
        risks.append(
            "Draft lacks grounded RAG citations and must be treated as unverified."
        )

    return (
        summary,
        recommendations,
        components,
        phased_plan,
        checklist_items,
        assumptions,
        _dedupe_preserve(open_questions),
        _dedupe_preserve(risks),
        llm_mode,
        fallback_used,
    )


def _try_llm_summary(
    req: StructuredRequirement,
    sources: list[SourceReference],
    default_summary: str,
    settings: Settings,
) -> tuple[str, bool]:
    """Best-effort optional LLM summary call with safe fallback."""
    context = "\n".join(
        f"- [{s.source_id} v{s.version}] {s.title}: {s.excerpt}" for s in sources[:4]
    )
    prompt = (
        "Write a concise 2-3 sentence executive summary for a CXone implementation "
        "design draft using ONLY the context provided. State that human approval is "
        "required before any tenant changes.\n\n"
        f"Requirements: {req.business_context}\n"
        f"Channels: {', '.join(req.channels)}\n"
        f"Systems: {', '.join(req.systems)}\n"
        f"Compliance: {', '.join(req.compliance)}\n"
        f"Sources:\n{context}"
    )

    try:
        if settings.llm_provider == "ollama":
            import ollama

            client = ollama.Client(
                host=settings.ollama_base_url,
                timeout=settings.ollama_timeout_seconds,
            )
            resp = client.chat(
                model=settings.ollama_model,
                messages=[{"role": "user", "content": prompt}],
                think=False,
                options={"temperature": 0.1, "num_predict": 220},
            )
            content = (resp.message.content or "").strip()
            return (content or default_summary), bool(content)

        if settings.llm_provider == "groq" and settings.groq_api_key:
            from langchain_groq import ChatGroq

            llm = ChatGroq(
                model=settings.groq_model,
                api_key=settings.groq_api_key,
                temperature=0.1,
                timeout=15.0,
            )
            content = str(llm.invoke(prompt).content).strip()
            return (content or default_summary), bool(content)

        if settings.llm_provider == "openai" and settings.openai_api_key:
            from langchain_openai import ChatOpenAI

            llm = ChatOpenAI(
                model=settings.openai_model,
                api_key=settings.openai_api_key,
                temperature=0.1,
                timeout=15.0,
            )
            content = str(llm.invoke(prompt).content).strip()
            return (content or default_summary), bool(content)
    except Exception:
        return default_summary, False

    return default_summary, False
