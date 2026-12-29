"""Standalone MCP Server for the Day 27 CXone Implementation Assistant.

Run directly via stdio:
    python mcp_server/cxone_mcp_server.py

Compatible with both MCP 1.x (FastMCP) and MCP 2.x (MCPServer).
Exposes strictly read-only implementation discovery, document search,
checklist generation, and integration-boundary validation tools.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

try:
    from mcp.server.fastmcp import FastMCP as _MCPServerClass
    from mcp.server.fastmcp.exceptions import ToolError
except ImportError:  # pragma: no cover - MCP 2.x compatibility
    from mcp.server import MCPServer as _MCPServerClass  # type: ignore[no-redef]
    from mcp.server.mcpserver.exceptions import ToolError  # type: ignore[no-redef]

mcp = _MCPServerClass("cxone-implementation-assistant")

DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "knowledge_base.json"
_WORD_RE = re.compile(r"[a-z0-9]{2,}")


def _load_trusted_docs() -> list[dict[str, Any]]:
    if not DATA_PATH.exists():
        return []
    raw = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    return [doc for doc in raw if doc.get("trusted") is True]


@mcp.tool()
def search_cxone_docs(query: str, channel: str = "", limit: int = 3) -> str:
    """Search approved, trusted CXone implementation documents.

    Args:
        query: Search terms describing the routing, CRM, security, or rollout need.
        channel: Optional channel filter (e.g. voice, chat, email, sms).
        limit: Maximum number of documents to return (1-8).
    """
    cleaned_query = query.strip()
    if len(cleaned_query) < 2:
        raise ToolError("query must contain at least 2 characters.")

    bounded_limit = max(1, min(int(limit), 8))
    q_terms = set(_WORD_RE.findall(cleaned_query.casefold()))
    ch = channel.strip().casefold()

    ranked: list[tuple[int, dict[str, Any]]] = []
    for doc in _load_trusted_docs():
        doc_channels = {c.casefold() for c in doc.get("channels", [])}
        if ch and doc_channels and ch not in doc_channels:
            continue
        haystack = f"{doc['title']} {doc['category']} {doc['content']}".casefold()
        score = sum(1 for term in q_terms if term in haystack)
        if score > 0:
            ranked.append((score, doc))

    ranked.sort(key=lambda item: (-item[0], item[1]["source_id"]))
    results = [
        {
            "source_id": doc["source_id"],
            "title": doc["title"],
            "category": doc["category"],
            "version": doc["version"],
            "match_score": score,
            "excerpt": doc["content"][:260],
        }
        for score, doc in ranked[:bounded_limit]
    ]
    return json.dumps(
        {"query": cleaned_query, "channel": ch or None, "matches": results}
    )


@mcp.tool()
def get_document_by_id(source_id: str) -> str:
    """Fetch a single approved CXone reference document by its source_id.

    Args:
        source_id: Exact identifier of the document (e.g. cxone-discovery-v1).
    """
    target = source_id.strip()
    if not target:
        raise ToolError("source_id is required.")

    for doc in _load_trusted_docs():
        if doc["source_id"] == target:
            return json.dumps(doc)
    raise ToolError(f"Trusted document '{target}' was not found.")


@mcp.tool()
def get_implementation_checklist(
    phase: str = "all",
    channels: list[str] | None = None,
    compliance_tags: list[str] | None = None,
) -> str:
    """Generate a tailored CXone implementation checklist by delivery phase.

    Args:
        phase: One of all, discovery, design, build, uat, cutover, hypercare.
        channels: Target channels such as voice, chat, email, sms.
        compliance_tags: Compliance requirements such as PCI-DSS, HIPAA, GDPR, SOC 2.
    """
    selected_phase = phase.strip().casefold() or "all"
    valid_phases = {
        "all",
        "discovery",
        "design",
        "build",
        "uat",
        "cutover",
        "hypercare",
    }
    if selected_phase not in valid_phases:
        raise ToolError(
            f"Unsupported phase '{phase}'. Choose from: {', '.join(sorted(valid_phases))}."
        )

    channel_set = {c.strip().casefold() for c in (channels or []) if c.strip()}
    comp_set = {c.strip().upper() for c in (compliance_tags or []) if c.strip()}

    items: list[dict[str, Any]] = [
        {
            "id": "CHK-DISC-01",
            "phase": "discovery",
            "task": "Confirm business KPIs (SLA, AHT, FCR, containment), peak concurrency, and licensing scope.",
            "owner": "Solution Architect",
            "required": True,
        },
        {
            "id": "CHK-DISC-02",
            "phase": "discovery",
            "task": "Document existing SIP/telephony carriers, CRM/ERP endpoints, and data-residency constraints.",
            "owner": "Implementation Engineer",
            "required": True,
        },
        {
            "id": "CHK-DES-01",
            "phase": "design",
            "task": "Define ACD skill taxonomy, points of contact, business-hours schedules, and overflow/callback paths.",
            "owner": "Routing Architect",
            "required": True,
        },
        {
            "id": "CHK-DES-02",
            "phase": "design",
            "task": "Review threat model, SSO/RBAC roles, and separate integration boundaries with Security.",
            "owner": "Security Lead",
            "required": True,
        },
        {
            "id": "CHK-BLD-01",
            "phase": "build",
            "task": "Build modular Studio scripts with timeout fallbacks, loop caps, and screen-pop variables.",
            "owner": "CXone Developer",
            "required": True,
        },
        {
            "id": "CHK-BLD-02",
            "phase": "build",
            "task": "Configure structured logging (PII redacted), trace IDs, and API retry/circuit-breaker limits.",
            "owner": "Platform Engineer",
            "required": True,
        },
        {
            "id": "CHK-UAT-01",
            "phase": "uat",
            "task": "Execute end-to-end UAT scripts covering happy paths, overflow, CRM outage, and rollback drill.",
            "owner": "QA Lead",
            "required": True,
        },
        {
            "id": "CHK-CUT-01",
            "phase": "cutover",
            "task": "Obtain attributable human architect approval and execute phased pilot cutover (pilot -> 25% -> 50% -> 100%).",
            "owner": "Change Manager",
            "required": True,
        },
        {
            "id": "CHK-HYP-01",
            "phase": "hypercare",
            "task": "Monitor P50/P95 latency, abandonment, escalation rate, and error budgets during 14-day hypercare.",
            "owner": "Operations Lead",
            "required": True,
        },
    ]

    if "voice" in channel_set:
        items.append(
            {
                "id": "CHK-VOX-01",
                "phase": "build",
                "task": "Validate DTMF/IVR prompt flow, caller-ID/ANI pass-through, and callback-in-queue audio prompts.",
                "owner": "Voice Engineer",
                "required": True,
            }
        )
    if "chat" in channel_set or "sms" in channel_set:
        items.append(
            {
                "id": "CHK-DIG-01",
                "phase": "build",
                "task": "Configure digital bot confidence thresholds, warm transfer summary payload, and session timeout.",
                "owner": "Conversational AI Engineer",
                "required": True,
            }
        )
    if any("PCI" in c for c in comp_set):
        items.append(
            {
                "id": "CHK-PCI-01",
                "phase": "design",
                "task": "Enable DTMF masking and pause/resume call recording to exclude cardholder data from logs and transcripts.",
                "owner": "Compliance Officer",
                "required": True,
            }
        )
    if any("HIPAA" in c for c in comp_set):
        items.append(
            {
                "id": "CHK-HIP-01",
                "phase": "design",
                "task": "Verify BAA coverage, PHI redaction rules, regional residency, and immutable audit retention.",
                "owner": "Privacy Officer",
                "required": True,
            }
        )
    if any("GDPR" in c for c in comp_set):
        items.append(
            {
                "id": "CHK-GDP-01",
                "phase": "discovery",
                "task": "Define EU data residency, lawful basis, retention window, and subject-deletion workflow.",
                "owner": "Data Protection Officer",
                "required": True,
            }
        )

    if selected_phase != "all":
        items = [item for item in items if item["phase"] == selected_phase]

    return json.dumps(
        {
            "phase": selected_phase,
            "channels": sorted(channel_set),
            "compliance_tags": sorted(comp_set),
            "total_items": len(items),
            "items": items,
        }
    )


@mcp.tool()
def validate_integration_boundary(
    systems: list[str] | None = None,
    requires_pii: bool = False,
) -> str:
    """Validate security and reliability controls for planned external integrations.

    Args:
        systems: List of integrated systems (e.g. Salesforce, ServiceNow, Payment Gateway).
        requires_pii: True if PII, PHI, or payment data crosses the boundary.
    """
    cleaned = [s.strip() for s in (systems or []) if s.strip()]
    controls: list[dict[str, str]] = [
        {
            "control": "Least-privilege OAuth/OIDC scopes",
            "reason": "Prevent over-privileged tenant API credentials.",
        },
        {
            "control": "Explicit timeouts, bounded retries & circuit breaker",
            "reason": "Keep CRM or API slowdowns from dropping live customer calls.",
        },
        {
            "control": "Correlation trace IDs & redacted audit logs",
            "reason": "Support incident debugging without leaking customer data.",
        },
    ]

    warnings: list[str] = []
    lower_systems = " ".join(cleaned).casefold()
    if (
        "payment" in lower_systems
        or "stripe" in lower_systems
        or "pci" in lower_systems
    ):
        controls.append(
            {
                "control": "PCI-DSS DTMF masking & isolated payment vault",
                "reason": "Keep PAN/CVV completely outside transcripts, recordings, and LLM context.",
            }
        )
        warnings.append("Payment boundary detected: formal PCI scope review required.")
    if "ehr" in lower_systems or "epic" in lower_systems or "health" in lower_systems:
        controls.append(
            {
                "control": "HIPAA BAA verification & minimum-necessary PHI filter",
                "reason": "Protect clinical records across digital channels and logs.",
            }
        )
        warnings.append(
            "Healthcare/EHR boundary detected: HIPAA privacy approval required."
        )
    if requires_pii:
        controls.append(
            {
                "control": "Automated PII redaction before LLM egress",
                "reason": "Reduce data exposure in prompts, caches, and evaluation traces.",
            }
        )

    risk_tier = "high" if warnings or requires_pii else ("medium" if cleaned else "low")
    return json.dumps(
        {
            "systems": cleaned,
            "requires_pii": requires_pii,
            "risk_tier": risk_tier,
            "required_controls": controls,
            "warnings": warnings,
        }
    )


if __name__ == "__main__":
    mcp.run(transport="stdio")
