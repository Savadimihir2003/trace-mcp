"""Read-only MCP tool logic for Trace.

``TraceTools`` wraps a :class:`trace.data.TraceStore` and exposes the
operations the MCP server registers as tools. Everything here is read-only.
"""

from __future__ import annotations

from .data import TraceStore
from .models import (
    Deploy,
    ErrorTrace,
    HealthStatus,
    IncidentContext,
    IncidentStatus,
    JiraTicket,
    PagerDutyIncident,
    PullRequest,
    ServiceHealth,
    SlackThread,
)

ERROR_BASELINE = 50


class UnknownServiceError(ValueError):
    """Raised when a tool is asked about a service that does not exist."""

    def __init__(self, service: str) -> None:
        super().__init__(f"Unknown service: {service}")
        self.service = service


def _build_summary(
    name: str,
    recent_deploy: Deploy | None,
    open_prs: list[PullRequest],
    tickets: list[JiraTicket],
    thread: SlackThread | None,
    incident: PagerDutyIncident | None,
    errors: list[ErrorTrace],
) -> str:
    parts: list[str] = [f"{name} incident context"]
    if recent_deploy is not None:
        parts.append(f"latest deploy {recent_deploy.version} by {recent_deploy.author}")
    if incident is not None:
        parts.append(f"{incident.status.value} {incident.severity.value.upper()} ({incident.id})")
    if thread is not None:
        parts.append(f"Slack {thread.channel} ({thread.message_count} messages)")
    if open_prs:
        parts.append(f"{len(open_prs)} open PR(s)")
    if tickets:
        parts.append(f"{len(tickets)} linked Jira ticket(s)")
    if errors:
        parts.append(f"{sum(error.count for error in errors)} recent errors")
    return "; ".join(parts) + "."


class TraceTools:
    """The read-only operations exposed over MCP."""

    def __init__(self, store: TraceStore) -> None:
        self._store = store

    def recent_deploys(self, service: str, limit: int = 5) -> list[Deploy]:
        return self._store.recent_deploys(service, limit=limit)

    def open_prs(self, repo: str) -> list[PullRequest]:
        return self._store.open_prs(repo)

    def linked_jira_tickets(self, service: str) -> list[JiraTicket]:
        return self._store.linked_jira_tickets(service)

    def slack_incident_thread(self, incident_id: str) -> SlackThread | None:
        return self._store.slack_incident_thread(incident_id)

    def pagerduty_incident(self, incident_id: str) -> PagerDutyIncident | None:
        return self._store.pagerduty_incident(incident_id)

    def recent_errors(self, service: str, limit: int = 10) -> list[ErrorTrace]:
        return self._store.recent_errors(service, limit=limit)

    def get_incident_context(self, service: str) -> IncidentContext:
        """Assemble one correlated incident picture for ``service``."""
        svc = self._store.get_service(service)
        if svc is None:
            raise UnknownServiceError(service)

        deploys = self._store.recent_deploys(service, limit=1)
        recent_deploy = deploys[0] if deploys else None
        open_prs = self._store.open_prs(svc.repo)
        tickets = self._store.linked_jira_tickets(service)
        incident = self._store.pagerduty_incident_for_service(service)
        thread = self._store.slack_incident_thread(incident.id) if incident is not None else None
        errors = self._store.recent_errors(service)

        summary = _build_summary(
            svc.name, recent_deploy, open_prs, tickets, thread, incident, errors
        )
        return IncidentContext(
            service=svc,
            recent_deploy=recent_deploy,
            open_prs=open_prs,
            linked_jira_tickets=tickets,
            slack_thread=thread,
            pagerduty_incident=incident,
            recent_errors=errors,
            summary=summary,
        )

    def service_health(self, service: str) -> ServiceHealth:
        """Aggregate incident and error signals into a health status."""
        svc = self._store.get_service(service)
        if svc is None:
            raise UnknownServiceError(service)

        incident = self._store.pagerduty_incident_for_service(service)
        has_active_incident = (
            incident is not None and incident.status is not IncidentStatus.RESOLVED
        )
        errors = self._store.recent_errors(service)
        error_count = sum(error.count for error in errors)
        deploys = self._store.recent_deploys(service, limit=1)
        last_deploy_at = deploys[0].deployed_at if deploys else None
        open_prs = self._store.open_prs(svc.repo)

        if has_active_incident:
            status = HealthStatus.CRITICAL
        elif error_count > 0:
            status = HealthStatus.DEGRADED
        else:
            status = HealthStatus.HEALTHY

        return ServiceHealth(
            service=service,
            has_active_incident=has_active_incident,
            error_rate_multiplier=error_count / ERROR_BASELINE,
            error_count=error_count,
            last_deploy_at=last_deploy_at,
            open_pr_count=len(open_prs),
            status=status,
        )
