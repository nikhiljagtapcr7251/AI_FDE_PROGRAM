from fastapi import FastAPI
from pydantic import BaseModel, Field

app = FastAPI(
    title="Day 25 CI Demo API",
    description="A small FastAPI application used to demonstrate GitHub Actions CI.",
    version="1.0.0",
)


class ClassificationRequest(BaseModel):
    text: str = Field(min_length=1, max_length=500)


class ClassificationResponse(BaseModel):
    text: str
    label: str


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/classify", response_model=ClassificationResponse)
def classify(payload: ClassificationRequest) -> ClassificationResponse:
    positive_words = {"good", "great", "excellent", "love", "helpful"}
    words = set(payload.text.lower().replace(".", " ").split())
    label = "positive" if words.intersection(positive_words) else "neutral"
    return ClassificationResponse(text=payload.text, label=label)
