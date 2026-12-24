import re
from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel, Field

POSITIVE_TERMS = frozenset({"excellent", "good", "great", "love", "useful"})
NEGATIVE_TERMS = frozenset({"awful", "bad", "broken", "hate", "poor"})

app = FastAPI(
    title="Day 24 Containerized AI Demo",
    description="A small text-classification API for demonstrating Docker packaging.",
    version="1.0.0",
)


class PredictionRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


class PredictionResponse(BaseModel):
    label: Literal["positive", "negative", "neutral"]
    score: int
    matched_terms: list[str]


def analyze_text(text: str) -> PredictionResponse:
    """Return a deterministic keyword-based result for the container demo."""
    words = set(re.findall(r"\b\w+\b", text.casefold()))
    matched_terms = sorted(words & (POSITIVE_TERMS | NEGATIVE_TERMS))
    score = len(words & POSITIVE_TERMS) - len(words & NEGATIVE_TERMS)

    if score > 0:
        label = "positive"
    elif score < 0:
        label = "negative"
    else:
        label = "neutral"

    return PredictionResponse(
        label=label,
        score=score,
        matched_terms=matched_terms,
    )


@app.get("/")
def root() -> dict[str, str]:
    return {
        "service": "day-24-containerized-ai-demo",
        "docs": "/docs",
        "health": "/health",
    }


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/predict", response_model=PredictionResponse)
def predict(request: PredictionRequest) -> PredictionResponse:
    return analyze_text(request.text)
