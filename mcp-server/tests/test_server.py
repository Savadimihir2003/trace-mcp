"""RED tests for ``trace.server`` — the FastMCP wiring."""

from __future__ import annotations

import pytest
from fastmcp import Client, FastMCP
from fastmcp.exceptions import ToolError

from trace_mcp.data import TraceStore
from trace_mcp.server import build_server

EXPECTED_TOOLS = {
    "get_incident_context",
    "recent_deploys",
    "open_prs",
    "linked_jira_tickets",
    "slack_incident_thread",
    "pagerduty_incident",
    "recent_errors",
    "service_health",
}


@pytest.fixture
def server(seeded_store: TraceStore) -> FastMCP:
    return build_server(seeded_store)


class TestServerTools:
    async def test_lists_all_tools(self, server: FastMCP) -> None:
        async with Client(server) as client:
            tools = await client.list_tools()
        assert {tool.name for tool in tools} == EXPECTED_TOOLS

    async def test_get_incident_context_tool(self, server: FastMCP) -> None:
        async with Client(server) as client:
            result = await client.call_tool("get_incident_context", {"service": "payments-api"})
        assert result.is_error is False
        assert result.structured_content is not None
        data = result.structured_content
        assert data["service"]["id"] == "payments-api"
        assert data["recent_deploy"]["version"] == "v2.4.1"
        assert data["pagerduty_incident"]["id"] == "INC-4421"
        assert data["slack_thread"]["channel"] == "#incident-payments"
        assert "v2.4.1" in data["summary"]

    async def test_service_health_tool(self, server: FastMCP) -> None:
        async with Client(server) as client:
            result = await client.call_tool("service_health", {"service": "payments-api"})
        assert result.structured_content is not None
        assert result.structured_content["status"] == "critical"
        assert result.structured_content["error_count"] == 207

    async def test_recent_deploys_tool(self, server: FastMCP) -> None:
        async with Client(server) as client:
            result = await client.call_tool(
                "recent_deploys", {"service": "payments-api", "limit": 1}
            )
        assert result.structured_content is not None
        assert len(result.structured_content) == 1

    async def test_unknown_service_raises_tool_error(self, server: FastMCP) -> None:
        async with Client(server) as client:
            with pytest.raises(ToolError):
                await client.call_tool("get_incident_context", {"service": "nope"})

    async def test_all_tools_are_read_only_names(self, server: FastMCP) -> None:
        async with Client(server) as client:
            tools = await client.list_tools()
        write_verbs = ("create", "update", "delete", "write", "post", "close")
        for tool in tools:
            assert not any(verb in tool.name for verb in write_verbs), tool.name
