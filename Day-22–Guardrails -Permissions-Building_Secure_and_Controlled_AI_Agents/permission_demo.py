from permission_guardrails import AuditLog, Decision, GuardedAgent


def ask_for_human_approval(tool: str) -> bool:
    answer = input(f"Approve the simulated '{tool}' action? [y/N]: ").strip().casefold()
    return answer == "y"


def show_result(label: str, decision: Decision, message: str) -> None:
    print(f"\n{label}\n  Decision: {decision.value}\n  Result: {message}")


def main() -> None:
    audit_log = AuditLog()

    viewer = GuardedAgent(role="viewer", audit_log=audit_log)
    result = viewer.call_tool("read_policy")
    show_result("1. Viewer reads the policy", result.decision, result.message)

    result = viewer.call_tool(
        "create_draft",
        subject="Demo update",
        body="This is a local draft only.",
    )
    show_result("2. Viewer attempts a restricted draft", result.decision, result.message)

    operator = GuardedAgent(
        role="operator",
        audit_log=audit_log,
        approval_callback=ask_for_human_approval,
    )
    result = operator.call_tool(
        "send_notice",
        recipient="demo@example.invalid",
        subject="Permission demo",
        body="This action is simulated; no message will be sent.",
    )
    show_result("3. Operator requests an approval-gated action", result.decision, result.message)

    result = operator.call_tool("delete_record", record_id="DEMO-001")
    show_result("4. Operator attempts a globally blocked action", result.decision, result.message)

    result = operator.call_tool(
        "create_draft",
        subject="Oversized input",
        body="x" * (operator.MAX_BODY_CHARS + 1),
    )
    show_result("5. Guardrail rejects oversized input", result.decision, result.message)

    print("\nAudit trail (tool arguments are intentionally omitted):")
    for event in audit_log.events:
        print(
            f"  {event.timestamp} | {event.role} | {event.tool} | "
            f"{event.decision.value} | {event.reason}"
        )


if __name__ == "__main__":
    main()
