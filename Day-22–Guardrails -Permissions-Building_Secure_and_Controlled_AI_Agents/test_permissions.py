import unittest

from permission_guardrails import AuditLog, Decision, GuardedAgent


class PermissionGuardrailsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.audit_log = AuditLog()

    def test_viewer_can_read_but_cannot_create_draft(self) -> None:
        viewer = GuardedAgent(role="viewer", audit_log=self.audit_log)

        read_result = viewer.call_tool("read_policy")
        draft_result = viewer.call_tool(
            "create_draft",
            subject="Test",
            body="A harmless local draft.",
        )

        self.assertIs(read_result.decision, Decision.ALLOWED)
        self.assertIs(draft_result.decision, Decision.DENIED)

    def test_send_notice_requires_trusted_approval_handler(self) -> None:
        operator = GuardedAgent(role="operator", audit_log=self.audit_log)

        result = operator.call_tool(
            "send_notice",
            recipient="demo@example.invalid",
            subject="Test",
            body="This is a simulation.",
        )

        self.assertIs(result.decision, Decision.APPROVAL_REQUIRED)
        self.assertIn("No trusted approval handler", result.message)

    def test_send_notice_runs_only_after_approval(self) -> None:
        approval_requests: list[str] = []

        def approve(tool: str) -> bool:
            approval_requests.append(tool)
            return True

        operator = GuardedAgent(
            role="operator",
            audit_log=self.audit_log,
            approval_callback=approve,
        )
        result = operator.call_tool(
            "send_notice",
            recipient="demo@example.invalid",
            subject="Test",
            body="This is a simulation.",
        )

        self.assertIs(result.decision, Decision.ALLOWED)
        self.assertEqual(approval_requests, ["send_notice"])
        self.assertIn("SIMULATED", result.message)

    def test_delete_is_denied_even_if_approval_would_be_granted(self) -> None:
        approval_requests: list[str] = []
        operator = GuardedAgent(
            role="operator",
            audit_log=self.audit_log,
            approval_callback=lambda tool: approval_requests.append(tool) or True,
        )

        result = operator.call_tool("delete_record", record_id="DEMO-001")

        self.assertIs(result.decision, Decision.DENIED)
        self.assertEqual(approval_requests, [])

    def test_body_length_is_bounded(self) -> None:
        assistant = GuardedAgent(role="assistant", audit_log=self.audit_log)

        result = assistant.call_tool(
            "create_draft",
            subject="Test",
            body="x" * (assistant.MAX_BODY_CHARS + 1),
        )

        self.assertIs(result.decision, Decision.DENIED)
        self.assertIn("Body must contain", result.message)

    def test_audit_log_does_not_store_tool_arguments(self) -> None:
        viewer = GuardedAgent(role="viewer", audit_log=self.audit_log)
        viewer.call_tool(
            "create_draft",
            subject="PRIVATE-DEMO-CANARY",
            body="Do not copy this into audit logs.",
        )

        event = self.audit_log.events[0]
        self.assertNotIn("PRIVATE-DEMO-CANARY", repr(event))
        self.assertEqual(event.decision, Decision.DENIED)


if __name__ == "__main__":
    unittest.main()
