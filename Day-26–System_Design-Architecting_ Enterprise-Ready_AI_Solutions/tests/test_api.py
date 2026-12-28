from fastapi.testclient import TestClient

from app.main import app, proposals

client = TestClient(app)

VALID_REQUEST = {
    "business_context": "A retail support center wants to improve call routing.",
    "goals": ["Route billing calls", "Reduce transfers"],
    "channels": ["voice"],
    "constraints": ["Keep current CRM"],
    "systems": ["CRM"],
    "requirements": ["Support business-hours routing"],
}


def setup_function() -> None:
    proposals.clear()


def test_health() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_create_and_get_draft_with_references() -> None:
    created = client.post("/design", json=VALID_REQUEST)

    assert created.status_code == 201
    body = created.json()
    assert body["status"] == "draft"
    assert body["human_approval_required"] is True
    assert body["sources"]
    assert body["recommendations"]
    assert body["open_questions"]

    fetched = client.get(f"/design/{body['proposal_id']}")
    assert fetched.status_code == 200
    assert fetched.json()["proposal_id"] == body["proposal_id"]


def test_invalid_brief_is_rejected() -> None:
    response = client.post(
        "/design",
        json={"business_context": "short", "goals": []},
    )
    assert response.status_code == 422


def test_decision_is_recorded_once_without_execution() -> None:
    created = client.post("/design", json=VALID_REQUEST).json()
    proposal_id = created["proposal_id"]

    approved = client.post(
        f"/design/{proposal_id}/decision",
        json={
            "decision": "approved",
            "reviewer": "architect@example.test",
            "comment": "Reviewed; no tenant change is executed.",
        },
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"
    assert approved.json()["decision"]["decision"] == "approved"

    duplicate = client.post(
        f"/design/{proposal_id}/decision",
        json={"decision": "rejected", "reviewer": "architect@example.test"},
    )
    assert duplicate.status_code == 409


def test_unknown_proposal_is_not_found() -> None:
    response = client.get("/design/00000000-0000-0000-0000-000000000001")
    assert response.status_code == 404
