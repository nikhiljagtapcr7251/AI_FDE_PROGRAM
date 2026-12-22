from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from typing import Callable


class Decision(str, Enum):
    ALLOWED = "ALLOWED"
    DENIED = "DENIED"
    APPROVAL_REQUIRED = "APPROVAL_REQUIRED"


@dataclass(frozen=True)
class ToolRule:
    roles: frozenset[str]
    requires_approval: bool = False
    globally_denied: bool = False


@dataclass(frozen=True)
class AuditEvent:
    timestamp: str
    role: str
    tool: str
    decision: Decision
    reason: str


@dataclass(frozen=True)
class ToolResult:
    decision: Decision
    message: str


ApprovalCallback = Callable[[str], bool]


class PermissionPolicy:
    """Maps trusted application roles to the small set of demo tools."""

    def __init__(self) -> None:
        self._rules = {
            "read_policy": ToolRule(roles=frozenset({"viewer", "assistant", "operator"})),
            "create_draft": ToolRule(roles=frozenset({"assistant", "operator"})),
            "send_notice": ToolRule(
                roles=frozenset({"operator"}),
                requires_approval=True,
            ),
            "delete_record": ToolRule(
                roles=frozenset(),
                globally_denied=True,
            ),
        }

    def authorize(self, role: str, tool: str) -> tuple[Decision, str, ToolRule | None]:
        rule = self._rules.get(tool)
        if rule is None:
            return Decision.DENIED, "Unknown tool is not available.", None
        if rule.globally_denied:
            return Decision.DENIED, "This operation is disabled by policy.", rule
        if role not in rule.roles:
            return Decision.DENIED, f"Role '{role}' is not permitted to use this tool.", rule
        if rule.requires_approval:
            return Decision.APPROVAL_REQUIRED, "Human approval is required.", rule
        return Decision.ALLOWED, "Role is permitted by policy.", rule


class AuditLog:
    """Stores decisions without recording tool arguments or sensitive values."""

    def __init__(self) -> None:
        self.events: list[AuditEvent] = []

    def record(self, role: str, tool: str, decision: Decision, reason: str) -> None:
        self.events.append(
            AuditEvent(
                timestamp=datetime.now(timezone.utc).isoformat(),
                role=role,
                tool=tool,
                decision=decision,
                reason=reason,
            )
        )


class GuardedAgent:
    """Runs demo tools only after policy, validation, and approval checks."""

    MAX_SUBJECT_CHARS = 80
    MAX_BODY_CHARS = 200
    MAX_RECIPIENT_CHARS = 120

    def __init__(
        self,
        role: str,
        policy: PermissionPolicy | None = None,
        audit_log: AuditLog | None = None,
        approval_callback: ApprovalCallback | None = None,
    ) -> None:
        self.role = role
        self.policy = policy if policy is not None else PermissionPolicy()
        self.audit_log = audit_log if audit_log is not None else AuditLog()
        self.approval_callback = approval_callback

    def call_tool(self, tool: str, **arguments: str) -> ToolResult:
        decision, reason, rule = self.policy.authorize(self.role, tool)
        if decision is Decision.DENIED:
            self.audit_log.record(self.role, tool, decision, reason)
            return ToolResult(decision, reason)

        validation_error = self._validate_arguments(tool, arguments)
        if validation_error:
            reason = validation_error
            self.audit_log.record(self.role, tool, Decision.DENIED, reason)
            return ToolResult(Decision.DENIED, reason)

        if rule is not None and rule.requires_approval:
            if self.approval_callback is None:
                reason = "No trusted approval handler is configured."
                self.audit_log.record(
                    self.role, tool, Decision.APPROVAL_REQUIRED, reason
                )
                return ToolResult(Decision.APPROVAL_REQUIRED, reason)
            if not self.approval_callback(tool):
                reason = "Human approval was declined."
                self.audit_log.record(self.role, tool, Decision.DENIED, reason)
                return ToolResult(Decision.DENIED, reason)

        result = self._run_simulated_tool(tool, arguments)
        reason = "Permission checks passed; simulated action completed locally."
        self.audit_log.record(self.role, tool, Decision.ALLOWED, reason)
        return ToolResult(Decision.ALLOWED, result)

    def _validate_arguments(self, tool: str, arguments: dict[str, str]) -> str | None:
        expected_arguments = {
            "read_policy": set(),
            "create_draft": {"subject", "body"},
            "send_notice": {"recipient", "subject", "body"},
        }
        expected = expected_arguments.get(tool)
        if expected is None:
            return None
        if set(arguments) != expected:
            return f"Expected arguments: {', '.join(sorted(expected)) or 'none'}."
        if not all(isinstance(value, str) for value in arguments.values()):
            return "All tool arguments must be text."
        if "subject" in arguments:
            subject = arguments["subject"].strip()
            if not subject or len(subject) > self.MAX_SUBJECT_CHARS:
                return f"Subject must contain 1-{self.MAX_SUBJECT_CHARS} characters."
        if "body" in arguments:
            body = arguments["body"].strip()
            if not body or len(body) > self.MAX_BODY_CHARS:
                return f"Body must contain 1-{self.MAX_BODY_CHARS} characters."
        if "recipient" in arguments:
            recipient = arguments["recipient"].strip()
            if not recipient or len(recipient) > self.MAX_RECIPIENT_CHARS:
                return f"Recipient must contain 1-{self.MAX_RECIPIENT_CHARS} characters."
        return None

    @staticmethod
    def _run_simulated_tool(tool: str, arguments: dict[str, str]) -> str:
        if tool == "read_policy":
            return "Demo policy: drafts are allowed for assistants; sending requires operator approval."
        if tool == "create_draft":
            return f"Draft created locally: {arguments['subject']}"
        if tool == "send_notice":
            return f"SIMULATED send to {arguments['recipient']}: {arguments['subject']}"
        raise RuntimeError(f"No implementation exists for permitted tool '{tool}'.")
