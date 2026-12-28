from fastapi import FastAPI, HTTPException, status

from app.schemas import DecisionRequest, DesignProposal, DesignRequest
from app.workflow import create_draft, parse_proposal_id, record_decision

app = FastAPI(
    title="Day 26 CXone Implementation Assistant (Architecture POC)",
    description=(
        "Offline design-assistant simulation. It does not call a real LLM or CXone tenant."
    ),
    version="1.0.0",
)

proposals: dict[str, DesignProposal] = {}


@app.get("/health", tags=["system"])
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post(
    "/design",
    response_model=DesignProposal,
    status_code=status.HTTP_201_CREATED,
    tags=["design"],
)
def create_design(request: DesignRequest) -> DesignProposal:
    proposal = create_draft(request)
    proposals[str(proposal.proposal_id)] = proposal
    return proposal


@app.get(
    "/design/{proposal_id}",
    response_model=DesignProposal,
    tags=["design"],
)
def get_design(proposal_id: str) -> DesignProposal:
    parsed_id = parse_proposal_id(proposal_id)
    if parsed_id is None:
        raise HTTPException(status_code=404, detail="Proposal not found.")
    proposal = proposals.get(str(parsed_id))
    if proposal is None:
        raise HTTPException(status_code=404, detail="Proposal not found.")
    return proposal


@app.post(
    "/design/{proposal_id}/decision",
    response_model=DesignProposal,
    tags=["review"],
)
def decide_design(proposal_id: str, request: DecisionRequest) -> DesignProposal:
    proposal = get_design(proposal_id)
    if proposal.status != "draft":
        raise HTTPException(
            status_code=409, detail="Only draft proposals can be decided."
        )
    updated = record_decision(proposal, request)
    proposals[str(updated.proposal_id)] = updated
    return updated
