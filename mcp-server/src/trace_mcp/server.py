"""FastMCP wiring for Trace.

Every tool is read-only and delegates to :class:`trace.tools.TraceTools`.
"""

from __future__ import annotations

from fastmcp import FastMCP

from .data import TraceStore
from .models import (
    Deploy,
    ErrorTrace,
    IncidentContext,
    JiraTicket,
    PagerDutyIncident,
    PullRequest,
    ServiceHealth,
    SlackThread,
)
from .tools import TraceTools

INSTRUCTIONS = (
    "Trace is a read-only incident-context server. It assembles correlated "
    "engineering context (deploys, pull requests, Jira tickets, Slack threads, "
    "PagerDuty incidents, error traces) from locally simulated data. It never "
    "writes, deploys, closes tickets, or posts messages."
)


def build_server(store: TraceStore) -> FastMCP:
    """Build a FastMCP server backed by ``store``."""
    tools = TraceTools(store)
    server = FastMCP("Trace", instructions=INSTRUCTIONS)

    @server.tool
    def get_incident_context(service: str) -> IncidentContext:
        """Assemble one correlated incident picture for a service."""
        return tools.get_incident_context(service)

    @server.tool
    def recent_deploys(service: str, limit: int = 5) -> list[Deploy]:
        """Return recent deployments for a service, newest first."""
        return tools.recent_deploys(service, limit=limit)

    @server.tool
    def open_prs(repo: str) -> list[PullRequest]:
        """Return open pull requests for a repository."""
        return tools.open_prs(repo)

    @server.tool
    def linked_jira_tickets(service: str) -> list[JiraTicket]:
        """Return Jira tickets linked to a service."""
        return tools.linked_jira_tickets(service)

    @server.tool
    def slack_incident_thread(incident_id: str) -> SlackThread | None:
        """Return the Slack incident thread for an incident id, if any."""
        return tools.slack_incident_thread(incident_id)

    @server.tool
    def pagerduty_incident(incident_id: str) -> PagerDutyIncident | None:
        """Return a PagerDuty incident by id, if any."""
        return tools.pagerduty_incident(incident_id)

    @server.tool
    def recent_errors(service: str, limit: int = 10) -> list[ErrorTrace]:
        """Return recent error traces for a service."""
        return tools.recent_errors(service, limit=limit)

    @server.tool
    def service_health(service: str) -> ServiceHealth:
        """Aggregate incident and error signals into a health summary."""
        return tools.service_health(service)

    return server
