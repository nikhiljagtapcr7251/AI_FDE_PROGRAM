import os

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_endpoint() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_positive_classification() -> None:
    response = client.post("/classify", json={"text": "This is great"})

    assert response.status_code == 200
    assert response.json()["label"] == "positive"


def test_neutral_classification() -> None:
    response = client.post("/classify", json={"text": "This is an update"})

    assert response.status_code == 200
    assert response.json()["label"] == "neutral"


def test_empty_text_is_rejected() -> None:
    response = client.post("/classify", json={"text": ""})

    assert response.status_code == 422


@pytest.mark.skipif(
    os.getenv("CI_FAILURE_DEMO") != "1",
    reason="Controlled failure demo is disabled",
)
def test_controlled_ci_failure() -> None:
    assert 1 == 2, "Controlled CI failure: the code regression was detected"
