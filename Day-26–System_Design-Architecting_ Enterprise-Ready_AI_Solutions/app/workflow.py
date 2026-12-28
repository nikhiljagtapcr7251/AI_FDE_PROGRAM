from datetime import UTC, datetime
from uuid import UUID, uuid4

from app.knowledge import retrieve_documents
from app.schemas import (
    DecisionRequest,
    DesignProposal,
    DesignRequest,
    Recommendation,
    SourceReference,
)


def create_draft(request: DesignRequest) -> DesignProposal:
    query = " ".join(
        [
            request.business_context,
            *request.goals,
            *request.channels,
            *request.constraints,
            *request.systems,
            *request.requirements,
        ]
    )
    retrieved = retrieve_documents(query)
    sources = [
        SourceReference(
            source_id=document["source_id"],
            title=document["title"],
            version=document["version"],
            score=score,
        )
        for document, score in retrieved
    ]
    source_ids = [source.source_id for source in sources]

    recommendations = [
        Recommendation(
            area="requirements",
            recommendation="Confirm each business goal with an observable acceptance measure.",
            reason="A measurable outcome makes design validation and later evaluation possible.",
            source_ids=source_ids[:1],
        ),
        Recommendation(
            area="architecture",
            recommendation=(
                "Keep knowledge retrieval and any future tenant integration behind "
                "separate, permission-checked service boundaries."
            ),
            reason="The design must preserve source permissions and limit integration authority.",
            source_ids=source_ids[:2],
        ),
        Recommendation(
            area="rollout",
            recommendation=(
                "Start with a human-reviewed draft and a non-production validation plan; "
                "do not execute configuration changes from generated text."
            ),
            reason="Review and explicit authorization reduce the impact of incorrect assumptions.",
            source_ids=source_ids[:2],
        ),
    ]

    assumptions = [
        "The sample corpus is illustrative and does not establish CXone capability or entitlement.",
        "No tenant configuration is read or changed by this prototype.",
    ]
    open_questions = [
        "Which CXone products, channels, regions, and licenses are in scope?",
        "Which identity, CRM, data-retention, and approval policies apply?",
    ]
    risks = [
        "Customer requirements may contain sensitive data; classify and minimize it before model use.",
        "All recommendations require validation against approved product documentation.",
    ]

    if not sources:
        open_questions.append(
            "No sample knowledge matched; a knowledge owner should add approved, versioned sources."
        )
        risks.append(
            "The draft has no matching references and must not be treated as grounded."
        )

    return DesignProposal(
        proposal_id=uuid4(),
        status="draft",
        created_at=datetime.now(UTC),
        summary=f"Reviewable implementation-design draft for: {request.business_context}",
        recommendations=recommendations,
        sources=sources,
        assumptions=assumptions,
        open_questions=open_questions,
        risks=risks,
    )


def record_decision(
    proposal: DesignProposal,
    decision: DecisionRequest,
) -> DesignProposal:
    new_status = "approved" if decision.decision == "approved" else "rejected"
    return proposal.model_copy(update={"status": new_status, "decision": decision})


def parse_proposal_id(value: str) -> UUID | None:
    try:
        return UUID(value)
    except ValueError:
        return None
