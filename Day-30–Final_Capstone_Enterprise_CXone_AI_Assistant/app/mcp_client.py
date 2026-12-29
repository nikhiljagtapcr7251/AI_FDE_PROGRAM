from __future__ import annotations

import asyncio
import concurrent.futures
import json
import sys
import time
from pathlib import Path
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from app.reliability import CircuitBreaker
from app.schemas import MCPToolCallResult, MCPToolInfo

# Role-based MCP tool policy (adapted from Day 22 Guardrails & Permissions)
TOOL_POLICY: dict[str, dict[str, Any]] = {
    "search_cxone_docs": {
        "read_only": True,
        "allowed_roles": ["viewer", "engineer", "architect", "operator"],
    },
    "get_document_by_id": {
        "read_only": True,
        "allowed_roles": ["viewer", "engineer", "architect", "operator"],
    },
    "get_implementation_checklist": {
        "read_only": True,
        "allowed_roles": ["engineer", "architect", "operator"],
    },
    "validate_integration_boundary": {
        "read_only": True,
        "allowed_roles": ["engineer", "architect", "operator"],
    },
}


def _run_coro_sync(coro: Any) -> Any:
    """Safely run an async coroutine whether or not an event loop is already active."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)

    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, coro).result()


class MCPToolClient:
    """Resilient stdio client bridge to the standalone CXone MCP server."""

    def __init__(
        self,
        server_script: Path,
        *,
        enabled: bool = True,
        timeout_seconds: float = 15.0,
        max_retries: int = 1,
        failure_threshold: int = 3,
        cooldown_seconds: float = 30.0,
    ) -> None:
        self.server_script = server_script
        self.enabled = enabled
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries
        self.breaker = CircuitBreaker(
            "mcp_stdio_server",
            failure_threshold=failure_threshold,
            cooldown_seconds=cooldown_seconds,
        )

    def _server_params(self) -> StdioServerParameters:
        return StdioServerParameters(
            command=sys.executable,
            args=[str(self.server_script)],
            cwd=str(self.server_script.parent.parent),
        )

    @staticmethod
    def authorize(tool_name: str, role: str) -> tuple[bool, str]:
        policy = TOOL_POLICY.get(tool_name)
        if policy is None:
            return (
                False,
                f"Tool '{tool_name}' is not on the approved MCP allowlist.",
            )
        if role not in policy["allowed_roles"]:
            return (
                False,
                f"Role '{role}' is not permitted to invoke '{tool_name}'.",
            )
        return True, "Allowed by MCP tool policy."

    async def alist_tools(self) -> tuple[str, list[MCPToolInfo], str | None]:
        if not self.enabled:
            return "disabled", [], "MCP integration is disabled via configuration."
        if not self.server_script.exists():
            return (
                "unavailable",
                [],
                f"MCP server script not found: {self.server_script}",
            )

        try:

            async def _fetch() -> list[MCPToolInfo]:
                async with stdio_client(self._server_params()) as (read, write):
                    async with ClientSession(read, write) as session:
                        await session.initialize()
                        listed = await session.list_tools()
                        infos: list[MCPToolInfo] = []
                        for tool in listed.tools:
                            policy = TOOL_POLICY.get(tool.name, {})
                            schema = (
                                getattr(tool, "inputSchema", None)
                                or getattr(tool, "input_schema", None)
                                or {}
                            )
                            infos.append(
                                MCPToolInfo(
                                    name=tool.name,
                                    description=(tool.description or "").strip(),
                                    input_schema=schema,
                                    read_only=bool(policy.get("read_only", True)),
                                    allowed_roles=list(policy.get("allowed_roles", [])),
                                )
                            )
                        return infos

            tools = await asyncio.wait_for(_fetch(), timeout=self.timeout_seconds)
            return "available", tools, None
        except Exception as exc:
            return "unavailable", [], f"MCP server handshake failed: {exc}"

    def list_tools(self) -> tuple[str, list[MCPToolInfo], str | None]:
        return _run_coro_sync(self.alist_tools())

    async def acall_tool(
        self,
        tool_name: str,
        arguments: dict[str, Any] | None = None,
        *,
        role: str = "engineer",
        simulate_failure: bool = False,
    ) -> MCPToolCallResult:
        started = time.perf_counter()
        args = arguments or {}

        allowed, reason = self.authorize(tool_name, role)
        if not allowed:
            return MCPToolCallResult(
                tool_name=tool_name,
                status="denied",
                duration_ms=round((time.perf_counter() - started) * 1000, 2),
                fallback_used=False,
                error=reason,
            )

        if not self.enabled:
            return self._fallback_result(
                tool_name,
                args,
                started,
                "MCP integration is disabled; using local fallback.",
            )

        if simulate_failure:
            self.breaker.record_failure()
            return self._fallback_result(
                tool_name,
                args,
                started,
                "Simulated MCP server outage; returned graceful fallback output.",
            )

        if not self.breaker.allow_request():
            return self._fallback_result(
                tool_name,
                args,
                started,
                "MCP circuit breaker is OPEN after repeated failures; fast-falling back.",
            )

        last_error: str | None = None
        attempts = max(1, self.max_retries + 1)

        for _ in range(attempts):
            try:

                async def _invoke() -> Any:
                    async with stdio_client(self._server_params()) as (read, write):
                        async with ClientSession(read, write) as session:
                            await session.initialize()
                            res = await session.call_tool(tool_name, arguments=args)
                            if getattr(res, "isError", False):
                                err_text = "\n".join(
                                    item.text
                                    for item in res.content
                                    if hasattr(item, "text")
                                )
                                raise RuntimeError(
                                    err_text or "MCP tool returned error."
                                )
                            text = "\n".join(
                                item.text
                                for item in res.content
                                if hasattr(item, "text")
                            )
                            try:
                                return json.loads(text)
                            except (TypeError, ValueError):
                                return {"raw_text": text}

                output = await asyncio.wait_for(_invoke(), timeout=self.timeout_seconds)
                self.breaker.record_success()
                return MCPToolCallResult(
                    tool_name=tool_name,
                    status="ok",
                    duration_ms=round((time.perf_counter() - started) * 1000, 2),
                    fallback_used=False,
                    output=output,
                )
            except Exception as exc:
                last_error = str(exc)

        self.breaker.record_failure()
        return self._fallback_result(
            tool_name,
            args,
            started,
            f"MCP tool '{tool_name}' failed after {attempts} attempt(s): {last_error}",
        )

    def call_tool(
        self,
        tool_name: str,
        arguments: dict[str, Any] | None = None,
        *,
        role: str = "engineer",
        simulate_failure: bool = False,
    ) -> MCPToolCallResult:
        return _run_coro_sync(
            self.acall_tool(
                tool_name,
                arguments,
                role=role,
                simulate_failure=simulate_failure,
            )
        )

    @staticmethod
    def _fallback_result(
        tool_name: str,
        arguments: dict[str, Any],
        started: float,
        reason: str,
    ) -> MCPToolCallResult:
        """Safe degraded fallback payloads so the workflow never crashes when MCP is down."""
        fallback_payload: dict[str, Any]
        if tool_name == "get_implementation_checklist":
            fallback_payload = {
                "phase": arguments.get("phase", "all"),
                "total_items": 3,
                "items": [
                    {
                        "id": "CHK-FB-01",
                        "phase": "discovery",
                        "task": "Re-run full MCP checklist once server recovers; verify channels, KPIs, and compliance scope.",
                        "owner": "Solution Architect",
                        "required": True,
                    },
                    {
                        "id": "CHK-FB-02",
                        "phase": "design",
                        "task": "Validate integration security boundaries and SSO/RBAC controls with Security.",
                        "owner": "Security Lead",
                        "required": True,
                    },
                    {
                        "id": "CHK-FB-03",
                        "phase": "cutover",
                        "task": "Require attributable human architect approval before any tenant change.",
                        "owner": "Change Manager",
                        "required": True,
                    },
                ],
            }
        elif tool_name == "validate_integration_boundary":
            fallback_payload = {
                "systems": arguments.get("systems", []),
                "risk_tier": "medium",
                "required_controls": [
                    {
                        "control": "Manual security boundary review",
                        "reason": "Automated MCP validation was temporarily unavailable.",
                    }
                ],
                "warnings": [
                    "MCP validator unavailable; perform manual integration review before approval."
                ],
            }
        else:
            fallback_payload = {
                "matches": [],
                "note": "MCP document search unavailable; rely on primary RAG citations.",
            }

        return MCPToolCallResult(
            tool_name=tool_name,
            status="fallback",
            duration_ms=round((time.perf_counter() - started) * 1000, 2),
            fallback_used=True,
            output=fallback_payload,
            error=reason,
        )
