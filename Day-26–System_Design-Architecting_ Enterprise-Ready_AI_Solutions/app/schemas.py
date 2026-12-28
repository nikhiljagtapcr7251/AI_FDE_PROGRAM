from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _normalize_items(values: list[str]) -> list[str]:
    return [value.strip() for value in values if value.strip()]


class DesignRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    business_context: str = Field(min_length=10, max_length=2000)
    goals: list[str] = Field(min_length=1, max_length=10)
    channels: list[str] = Field(default_factory=list, max_length=10)
    constraints: list[str] = Field(default_factory=list, max_length=10)
    systems: list[str] = Field(default_factory=list, max_length=10)
    requirements: list[str] = Field(default_factory=list, max_length=10)

    @field_validator("business_context")
    @classmethod
    def trim_business_context(cls, value: str) -> str:
        normalized = value.strip()
        if len(normalized) < 10:
            raise ValueError(
                "business_context must contain at least 10 non-space characters."
            )
        return normalized

    @field_validator("goals", "channels", "constraints", "systems", "requirements")
    @classmethod
    def normalize_lists(cls, values: list[str]) -> list[str]:
        normalized = _normalize_items(values)
        if len(normalized) != len(values):
            raise ValueError("List entries must not be blank.")
        if any(len(value) > 200 for value in normalized):
            raise ValueError("List entries must be 200 characters or fewer.")
        return normalized


class Recommendation(BaseModel):
    area: str
    recommendation: str
    reason: str
    source_ids: list[str]


class SourceReference(BaseModel):
    source_id: str
    title: str
    version: str
    score: int


class DecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["approved", "rejected"]
    reviewer: str = Field(min_length=3, max_length=120)
    comment: str = Field(default="", max_length=1000)

    @field_validator("reviewer")
    @classmethod
    def trim_reviewer(cls, value: str) -> str:
        normalized = value.strip()
        if len(normalized) < 3:
            raise ValueError("reviewer must contain at least 3 non-space characters.")
        return normalized


class DesignProposal(BaseModel):
    proposal_id: UUID
    status: Literal["draft", "approved", "rejected"]
    created_at: datetime
    summary: str
    recommendations: list[Recommendation]
    sources: list[SourceReference]
    assumptions: list[str]
    open_questions: list[str]
    risks: list[str]
    human_approval_required: Literal[True] = True
    decision: DecisionRequest | None = None
