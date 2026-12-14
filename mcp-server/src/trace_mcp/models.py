"""Pydantic models describing Trace's incident-context domain.

All models are frozen value objects. They are the contract between the SQLite
data layer, the MCP tools, and any consumer of the JSON output.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class DeployStatus(StrEnum):
    """Lifecycle of a deployment."""

    SUCCESS = "success"
    FAILED = "failed"
    IN_PROGRESS = "in_progress"


class PRState(StrEnum):
    """State of a pull request."""

    OPEN = "open"
    MERGED = "merged"
    CLOSED = "closed"


class JiraStatus(StrEnum):
    """State of a Jira ticket."""

    TODO = "todo"
    IN_PROGRESS = "in_progress"
    DONE = "done"
    BLOCKED = "blocked"


class IncidentSeverity(StrEnum):
    """PagerDuty incident severity."""

    SEV1 = "sev1"
    SEV2 = "sev2"
    SEV3 = "sev3"
    SEV4 = "sev4"


class IncidentStatus(StrEnum):
    """PagerDuty incident status."""

    TRIGGERED = "triggered"
    ACKNOWLEDGED = "acknowledged"
    RESOLVED = "resolved"


class HealthStatus(StrEnum):
    """Aggregated service health."""

    HEALTHY = "healthy"
    DEGRADED = "degraded"
    CRITICAL = "critical"


class Service(BaseModel):
    """A deployable service owned by the simulated company."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    repo: str = Field(min_length=1)


class Deploy(BaseModel):
    """A deployment to a service."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str = Field(min_length=1)
    service: str = Field(min_length=1)
    version: str = Field(min_length=1)
    author: str = Field(min_length=1)
    deployed_at: datetime
    status: DeployStatus
    pr_number: int | None = Field(default=None, ge=1)


class PullRequest(BaseModel):
    """A pull request in a repository."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    repo: str = Field(min_length=1)
    number: int = Field(ge=1)
    title: str = Field(min_length=1)
    author: str = Field(min_length=1)
    state: PRState
    service: str = Field(min_length=1)
    jira_key: str | None = None


class JiraTicket(BaseModel):
    """A Jira ticket linked to a service."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    key: str = Field(min_length=1)
    summary: str = Field(min_length=1)
    status: JiraStatus
    service: str = Field(min_length=1)
    pr_number: int | None = Field(default=None, ge=1)
    slack_channel: str | None = None


class SlackThread(BaseModel):
    """A Slack incident thread."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    channel: str = Field(min_length=1)
    incident_id: str = Field(min_length=1)
    message_count: int = Field(ge=0)
    last_message: str = Field(min_length=1)
    pagerduty_id: str | None = None


class PagerDutyIncident(BaseModel):
    """A PagerDuty incident."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str = Field(min_length=1)
    service: str = Field(min_length=1)
    severity: IncidentSeverity
    status: IncidentStatus
    acknowledged_at: datetime | None = None
    acknowledged_by: str | None = None


class ErrorTrace(BaseModel):
    """A group of recent error occurrences for a service."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    service: str = Field(min_length=1)
    error_type: str = Field(min_length=1)
    count: int = Field(ge=0)
    first_seen: datetime
    last_seen: datetime
    trace_id: str = Field(min_length=1)


class IncidentContext(BaseModel):
    """One correlated incident picture for a service."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    service: Service
    recent_deploy: Deploy | None = None
    open_prs: list[PullRequest] = Field(default_factory=list)
    linked_jira_tickets: list[JiraTicket] = Field(default_factory=list)
    slack_thread: SlackThread | None = None
    pagerduty_incident: PagerDutyIncident | None = None
    recent_errors: list[ErrorTrace] = Field(default_factory=list)
    summary: str = Field(min_length=1)


class ServiceHealth(BaseModel):
    """Aggregated health summary for a service."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    service: str = Field(min_length=1)
    has_active_incident: bool
    error_rate_multiplier: float = Field(ge=0.0)
    error_count: int = Field(ge=0)
    last_deploy_at: datetime | None = None
    open_pr_count: int = Field(ge=0)
    status: HealthStatus
