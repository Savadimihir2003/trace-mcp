"""RED tests for ``trace.tools`` — the MCP tool logic over seeded data."""

from __future__ import annotations

import pytest

from trace_mcp.data import TraceStore
from trace_mcp.models import HealthStatus, IncidentContext, IncidentStatus
from trace_mcp.tools import TraceTools, UnknownServiceError

EXPECTED_PAYMENT_ERRORS = 147 + 60


@pytest.fixture
def tools(seeded_store: TraceStore) -> TraceTools:
    return TraceTools(seeded_store)


class TestGetIncidentContext:
    def test_returns_correlated_context_for_payments(self, tools: TraceTools) -> None:
        ctx = tools.get_incident_context("payments-api")
        assert isinstance(ctx, IncidentContext)
        assert ctx.service.id == "payments-api"
        assert ctx.recent_deploy is not None
        assert ctx.recent_deploy.version == "v2.4.1"
        assert any(pr.number == 2841 for pr in ctx.open_prs)
        assert any(ticket.key == "PAY-884" for ticket in ctx.linked_jira_tickets)
        assert ctx.pagerduty_incident is not None
        assert ctx.pagerduty_incident.id == "INC-4421"
        assert ctx.pagerduty_incident.status is IncidentStatus.ACKNOWLEDGED
        assert ctx.slack_thread is not None
        assert ctx.slack_thread.channel == "#incident-payments"
        assert sum(error.count for error in ctx.recent_errors) == EXPECTED_PAYMENT_ERRORS
        assert "v2.4.1" in ctx.summary
        assert "INC-4421" in ctx.summary

    def test_unknown_service_raises(self, tools: TraceTools) -> None:
        with pytest.raises(UnknownServiceError):
            tools.get_incident_context("nope")

    def test_context_is_json_serializable(self, tools: TraceTools) -> None:
        ctx = tools.get_incident_context("payments-api")
        data = ctx.model_dump(mode="json")
        assert data["service"]["id"] == "payments-api"
        assert isinstance(data["open_prs"], list)


class TestSupportingTools:
    def test_recent_deploys(self, tools: TraceTools) -> None:
        deploys = tools.recent_deploys("payments-api", limit=1)
        assert len(deploys) == 1
        assert deploys[0].version == "v2.4.1"

    def test_open_prs(self, tools: TraceTools) -> None:
        prs = tools.open_prs("acme/payments-api")
        assert [pr.number for pr in prs] == [2841]

    def test_linked_jira_tickets(self, tools: TraceTools) -> None:
        tickets = tools.linked_jira_tickets("payments-api")
        assert [ticket.key for ticket in tickets] == ["PAY-884"]

    def test_slack_incident_thread(self, tools: TraceTools) -> None:
        thread = tools.slack_incident_thread("INC-4421")
        assert thread is not None
        assert thread.message_count == 12

    def test_pagerduty_incident(self, tools: TraceTools) -> None:
        incident = tools.pagerduty_incident("INC-4421")
        assert incident is not None
        assert incident.severity.value == "sev2"

    def test_recent_errors(self, tools: TraceTools) -> None:
        errors = tools.recent_errors("payments-api")
        assert len(errors) == 2


class TestServiceHealth:
    def test_payments_is_critical(self, tools: TraceTools) -> None:
        health = tools.service_health("payments-api")
        assert health.status is HealthStatus.CRITICAL
        assert health.has_active_incident is True
        assert health.error_count == EXPECTED_PAYMENT_ERRORS
        assert health.error_rate_multiplier >= 3.0
        assert health.open_pr_count == 1
        assert health.last_deploy_at is not None

    def test_inventory_is_degraded(self, tools: TraceTools) -> None:
        health = tools.service_health("inventory-api")
        assert health.status is HealthStatus.DEGRADED
        assert health.has_active_incident is False
        assert health.error_count == 20

    def test_user_service_is_healthy(self, tools: TraceTools) -> None:
        health = tools.service_health("user-svc")
        assert health.status is HealthStatus.HEALTHY
        assert health.error_count == 0
        assert health.error_rate_multiplier == 0.0

    def test_unknown_service_raises(self, tools: TraceTools) -> None:
        with pytest.raises(UnknownServiceError):
            tools.service_health("nope")
