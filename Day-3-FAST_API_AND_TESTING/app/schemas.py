import re

from pydantic import ConfigDict, field_validator, model_validator
from sqlmodel import Field, SQLModel


class UserCreate(SQLModel):
    username: str = Field(
        min_length=3,
        max_length=50,
    )
    password: str = Field(min_length=8, max_length=128)

    @field_validator("username")
    @classmethod
    def validate_username(cls, value: str) -> str:
        if re.fullmatch(r"[a-zA-Z0-9_.-]+", value) is None:
            raise ValueError("Username may contain letters, numbers, underscores, dots, and hyphens.")
        return value


class UserPublic(SQLModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str


class LoginRequest(SQLModel):
    username: str
    password: str


class TokenResponse(SQLModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class TaskCreate(SQLModel):
    title: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=1000)


class TaskUpdate(SQLModel):
    title: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    completed: bool | None = None

    @model_validator(mode="after")
    def require_nonempty_updates(self) -> "TaskUpdate":
        if not self.model_fields_set:
            raise ValueError("Provide at least one field to update.")
        if any(getattr(self, field) is None for field in self.model_fields_set):
            raise ValueError("Updated fields cannot be null.")
        return self


class TaskPublic(SQLModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str
    completed: bool
    owner_id: int
