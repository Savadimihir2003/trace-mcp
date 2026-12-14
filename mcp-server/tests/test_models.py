"""RED tests for ``trace.models`` — written before the implementation."""

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from trace_mcp.models import (
    Deploy,
    DeployStatus,
    ErrorTrace,
    IncidentContext,
    IncidentSeverity,
    IncidentStatus,
    JiraStatus,
    JiraTicket,
    PagerDutyIncident,
    PRState,
    PullRequest,
    Service,
    ServiceHealth,
    SlackThread,
)

NOW = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)


def _service() -> Service:
    return Service(id="payments-api", name="Payments API", repo="acme/payments-api")


class TestService:
    def test_accepts_valid_service(self) -> None:
        service = _service()
        assert service.id == "payments-api"
        assert service.repo == "acme/payments-api"

    @pytest.mark.parametrize("field", ["id", "name", "repo"])
    def test_rejects_empty_strings(self, field: str) -> None:
        kwargs = {"id": "payments-api", "name": "Payments API", "repo": "acme/payments-api"}
        kwargs[field] = ""
        with pytest.raises(ValidationError):
            Service(**kwargs)


class TestDeploy:
    def test_accepts_valid_deploy(self) -> None:
        deploy = Deploy(
            id="d1",
            service="payments-api",
            version="v2.4.1",
            author="@sam",
            deployed_at=NOW,
            status=DeployStatus.SUCCESS,
            pr_number=2841,
        )
        assert deploy.status is DeployStatus.SUCCESS
        assert deploy.pr_number == 2841

    def test_rejects_unknown_status(self) -> None:
        with pytest.raises(ValidationError):
            Deploy(
                id="d1",
                service="payments-api",
                version="v2.4.1",
                author="@sam",
                deployed_at=NOW,
                status="exploded",
            )

    def test_allows_unknown_pr_number(self) -> None:
        deploy = Deploy(
            id="d1",
            service="payments-api",
            version="v2.4.1",
            author="@sam",
            deployed_at=NOW,
            status=DeployStatus.SUCCESS,
        )
        assert deploy.pr_number is None


class TestPullRequest:
    def test_accepts_valid_pr(self) -> None:
        pr = PullRequest(
            repo="acme/payments-api",
            number=2841,
            title="refactor payment webhook",
            author="@sam",
            state=PRState.OPEN,
            service="payments-api",
        )
        assert pr.state is PRState.OPEN

    def test_rejects_zero_number(self) -> None:
        with pytest.raises(ValidationError):
            PullRequest(
                repo="acme/payments-api",
                number=0,
                title="t",
                author="@a",
                state=PRState.OPEN,
                service="payments-api",
            )


class TestJiraTicket:
    def test_accepts_valid_ticket(self) -> None:
        ticket = JiraTicket(
            key="PAY-884",
            summary="Intermittent gateway timeout",
            status=JiraStatus.IN_PROGRESS,
            service="payments-api",
        )
        assert ticket.status is JiraStatus.IN_PROGRESS


class TestSlackThread:
    def test_accepts_valid_thread(self) -> None:
        thread = SlackThread(
            channel="#incident-payments",
            incident_id="INC-4421",
            message_count=12,
            last_message="error spike started after deploy",
        )
        assert thread.message_count == 12

    def test_rejects_negative_message_count(self) -> None:
        with pytest.raises(ValidationError):
            SlackThread(
                channel="#incident-payments",
                incident_id="INC-4421",
                message_count=-1,
                last_message="hi",
            )


class TestPagerDutyIncident:
    def test_accepts_valid_incident(self) -> None:
        incident = PagerDutyIncident(
            id="INC-4421",
            service="payments-api",
            severity=IncidentSeverity.SEV2,
            status=IncidentStatus.ACKNOWLEDGED,
            acknowledged_at=NOW,
            acknowledged_by="@taylor",
        )
        assert incident.severity is IncidentSeverity.SEV2
        assert incident.status is IncidentStatus.ACKNOWLEDGED


class TestErrorTrace:
    def test_accepts_valid_trace(self) -> None:
        trace = ErrorTrace(
            service="payments-api",
            error_type="gateway_timeout",
            count=147,
            first_seen=NOW,
            last_seen=NOW,
            trace_id="t1",
        )
        assert trace.count == 147

    def test_rejects_negative_count(self) -> None:
        with pytest.raises(ValidationError):
            ErrorTrace(
                service="payments-api",
                error_type="gateway_timeout",
                count=-1,
                first_seen=NOW,
                last_seen=NOW,
                trace_id="t1",
            )


class TestIncidentContext:
    def test_defaults_are_empty_collections(self) -> None:
        ctx = IncidentContext(service=_service(), summary="ok")
        assert ctx.open_prs == []
        assert ctx.recent_errors == []
        assert ctx.recent_deploy is None

    def test_json_serialization_uses_iso_datetimes_and_enum_values(self) -> None:
        ctx = IncidentContext(
            service=_service(),
            recent_deploy=Deploy(
                id="d1",
                service="payments-api",
                version="v2.4.1",
                author="@sam",
                deployed_at=NOW,
                status=DeployStatus.SUCCESS,
            ),
            summary="ok",
        )
        data = ctx.model_dump(mode="json")
        assert data["service"]["id"] == "payments-api"
        assert data["recent_deploy"]["status"] == "success"
        assert data["recent_deploy"]["deployed_at"].startswith("2026-12-14T12:00:00")


class TestServiceHealth:
    def test_accepts_valid_health(self) -> None:
        health = ServiceHealth(
            service="payments-api",
            has_active_incident=True,
            error_rate_multiplier=3.0,
            error_count=147,
            last_deploy_at=NOW,
            open_pr_count=1,
            status="critical",
        )
        assert health.status == "critical"
