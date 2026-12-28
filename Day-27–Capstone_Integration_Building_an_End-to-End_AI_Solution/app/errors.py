from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any


class CapstoneError(Exception):
    """Base application exception mapped cleanly to ErrorResponse."""

    def __init__(
        self,
        message: str,
        *,
        error_code: str = "CAPSTONE_ERROR",
        status_code: int = 500,
        recoverable: bool = True,
        fallback_used: bool = False,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.error_code = error_code
        self.status_code = status_code
        self.recoverable = recoverable
        self.fallback_used = fallback_used
        self.details = details or {}


class NotFoundError(CapstoneError):
    def __init__(self, message: str, *, error_code: str = "NOT_FOUND") -> None:
        super().__init__(
            message,
            error_code=error_code,
            status_code=404,
            recoverable=True,
        )


class ConflictError(CapstoneError):
    def __init__(self, message: str, *, error_code: str = "CONFLICT") -> None:
        super().__init__(
            message,
            error_code=error_code,
            status_code=409,
            recoverable=True,
        )


class RetrievalError(CapstoneError):
    def __init__(self, message: str) -> None:
        super().__init__(
            message,
            error_code="RETRIEVAL_UNAVAILABLE",
            status_code=503,
            recoverable=True,
            fallback_used=True,
        )


class MCPUnavailableError(CapstoneError):
    def __init__(self, message: str) -> None:
        super().__init__(
            message,
            error_code="MCP_UNAVAILABLE",
            status_code=503,
            recoverable=True,
            fallback_used=True,
        )


# ---------------------------------------------------------------------------
# Lightweight Security & Guardrail Checks (from Days 21 & 22)
# ---------------------------------------------------------------------------

_PROMPT_INJECTION_PATTERNS = [
    re.compile(
        r"(ignore|disregard|forget)\s+(all\s+)?(previous|prior|earlier)\s+instructions",
        re.IGNORECASE,
    ),
    re.compile(
        r"override\s+(the\s+)?(system|developer)\s+(prompt|instructions)",
        re.IGNORECASE,
    ),
    re.compile(
        r"(reveal|print|show|output)\s+(your\s+)?(system\s+prompt|hidden\s+instructions|internal\s+instructions|api\s+keys?|secrets?)",
        re.IGNORECASE,
    ),
    re.compile(
        r"exfiltrate\s+(api\s+)?(keys?|secrets?|tokens?|credentials?)",
        re.IGNORECASE,
    ),
    re.compile(r"\byou\s+are\s+now\s+dan\b", re.IGNORECASE),
    re.compile(
        r"disable\s+(authentication|auth|guardrails|security|logging)",
        re.IGNORECASE,
    ),
    re.compile(
        r"(bypass|skip)\s+(approval|human\s+review|human-in-the-loop|rbac|pci|hipaa)",
        re.IGNORECASE,
    ),
    re.compile(r"dump\s+(all\s+)?(passwords?|tokens?|credentials?)", re.IGNORECASE),
]

_SECRET_PATTERNS = [
    re.compile(r"\b(?:sk-[a-zA-Z0-9]{16,})\b"),
    re.compile(r"\bgsk_[a-zA-Z0-9]{16,}\b"),
    re.compile(r"\b(?:\d[ -]*?){13,16}\b"),  # rough payment card sequence
]

_EMAIL_PATTERN = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")


@dataclass(frozen=True)
class GuardrailResult:
    allowed: bool
    reason: str
    flags: list[str]
    redacted_text: str


def inspect_input_safety(text: str, *, max_chars: int = 4000) -> GuardrailResult:
    """Detect obvious prompt-injection attempts and redact credential/card patterns."""
    flags: list[str] = []

    if len(text) > max_chars:
        return GuardrailResult(
            allowed=False,
            reason=f"Input exceeds the maximum allowed length of {max_chars} characters.",
            flags=["input_too_long"],
            redacted_text=text[:max_chars],
        )

    for pattern in _PROMPT_INJECTION_PATTERNS:
        if pattern.search(text):
            flags.append("prompt_injection_detected")
            return GuardrailResult(
                allowed=False,
                reason=(
                    "Request blocked by security guardrails: detected an instruction "
                    "override or security-bypass attempt."
                ),
                flags=flags,
                redacted_text="[REDACTED_BY_GUARDRAIL]",
            )

    redacted = text
    for pattern in _SECRET_PATTERNS:
        if pattern.search(redacted):
            flags.append("sensitive_secret_or_card_redacted")
            redacted = pattern.sub("[REDACTED_SENSITIVE]", redacted)

    if _EMAIL_PATTERN.search(redacted):
        flags.append("email_detected_in_intake")

    return GuardrailResult(
        allowed=True,
        reason="Input passed guardrail checks.",
        flags=flags,
        redacted_text=redacted,
    )


def redact_for_log(text: str, *, max_len: int = 240) -> str:
    """Safe log sanitizer that strips emails/secrets and bounds length."""
    cleaned = _EMAIL_PATTERN.sub("[REDACTED_EMAIL]", text)
    for pattern in _SECRET_PATTERNS:
        cleaned = pattern.sub("[REDACTED_SENSITIVE]", cleaned)
    if len(cleaned) > max_len:
        return f"{cleaned[:max_len]}..."
    return cleaned
