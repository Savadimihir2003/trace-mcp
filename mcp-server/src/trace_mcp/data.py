"""SQLite read layer for Trace.

The store is intentionally read-only for consumers: it exposes ``init_schema``
(used by the seed harness and tests) and query methods that return Pydantic
models. There are no update/delete helpers.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime

from .models import (
    Deploy,
    DeployStatus,
    ErrorTrace,
    IncidentSeverity,
    IncidentStatus,
    JiraStatus,
    JiraTicket,
    PagerDutyIncident,
    PRState,
    PullRequest,
    Service,
    SlackThread,
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS services (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    repo TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS deploys (
    id TEXT PRIMARY KEY,
    service TEXT NOT NULL REFERENCES services(id),
    version TEXT NOT NULL,
    author TEXT NOT NULL,
    deployed_at TEXT NOT NULL,
    status TEXT NOT NULL,
    pr_number INTEGER
);

CREATE TABLE IF NOT EXISTS pull_requests (
    repo TEXT NOT NULL,
    number INTEGER NOT NULL,
    title TEXT NOT NULL,
    author TEXT NOT NULL,
    state TEXT NOT NULL,
    service TEXT NOT NULL,
    jira_key TEXT,
    PRIMARY KEY (repo, number)
);

CREATE TABLE IF NOT EXISTS jira_tickets (
    key TEXT PRIMARY KEY,
    summary TEXT NOT NULL,
    status TEXT NOT NULL,
    service TEXT NOT NULL,
    pr_number INTEGER,
    slack_channel TEXT
);

CREATE TABLE IF NOT EXISTS slack_threads (
    channel TEXT NOT NULL,
    incident_id TEXT NOT NULL,
    message_count INTEGER NOT NULL,
    last_message TEXT NOT NULL,
    pagerduty_id TEXT,
    PRIMARY KEY (channel, incident_id)
);

CREATE TABLE IF NOT EXISTS pagerduty_incidents (
    id TEXT PRIMARY KEY,
    service TEXT NOT NULL,
    severity TEXT NOT NULL,
    status TEXT NOT NULL,
    acknowledged_at TEXT,
    acknowledged_by TEXT
);

CREATE TABLE IF NOT EXISTS error_traces (
    trace_id TEXT PRIMARY KEY,
    service TEXT NOT NULL,
    error_type TEXT NOT NULL,
    count INTEGER NOT NULL,
    first_seen TEXT NOT NULL,
    last_seen TEXT NOT NULL
);
"""


def _row_str(row: sqlite3.Row, key: str) -> str:
    return str(row[key])


def _row_opt_str(row: sqlite3.Row, key: str) -> str | None:
    value = row[key]
    return None if value is None else str(value)


def _row_int(row: sqlite3.Row, key: str) -> int:
    return int(row[key])


def _row_opt_int(row: sqlite3.Row, key: str) -> int | None:
    value = row[key]
    return None if value is None else int(value)


def _row_dt(row: sqlite3.Row, key: str) -> datetime:
    return datetime.fromisoformat(str(row[key]))


def _row_opt_dt(row: sqlite3.Row, key: str) -> datetime | None:
    value = row[key]
    return None if value is None else datetime.fromisoformat(str(value))


def _service_from_row(row: sqlite3.Row) -> Service:
    return Service(
        id=_row_str(row, "id"),
        name=_row_str(row, "name"),
        repo=_row_str(row, "repo"),
    )


def _deploy_from_row(row: sqlite3.Row) -> Deploy:
    return Deploy(
        id=_row_str(row, "id"),
        service=_row_str(row, "service"),
        version=_row_str(row, "version"),
        author=_row_str(row, "author"),
        deployed_at=_row_dt(row, "deployed_at"),
        status=DeployStatus(_row_str(row, "status")),
        pr_number=_row_opt_int(row, "pr_number"),
    )


def _pr_from_row(row: sqlite3.Row) -> PullRequest:
    return PullRequest(
        repo=_row_str(row, "repo"),
        number=_row_int(row, "number"),
        title=_row_str(row, "title"),
        author=_row_str(row, "author"),
        state=PRState(_row_str(row, "state")),
        service=_row_str(row, "service"),
        jira_key=_row_opt_str(row, "jira_key"),
    )


def _jira_from_row(row: sqlite3.Row) -> JiraTicket:
    return JiraTicket(
        key=_row_str(row, "key"),
        summary=_row_str(row, "summary"),
        status=JiraStatus(_row_str(row, "status")),
        service=_row_str(row, "service"),
        pr_number=_row_opt_int(row, "pr_number"),
        slack_channel=_row_opt_str(row, "slack_channel"),
    )


def _slack_from_row(row: sqlite3.Row) -> SlackThread:
    return SlackThread(
        channel=_row_str(row, "channel"),
        incident_id=_row_str(row, "incident_id"),
        message_count=_row_int(row, "message_count"),
        last_message=_row_str(row, "last_message"),
        pagerduty_id=_row_opt_str(row, "pagerduty_id"),
    )


def _pagerduty_from_row(row: sqlite3.Row) -> PagerDutyIncident:
    return PagerDutyIncident(
        id=_row_str(row, "id"),
        service=_row_str(row, "service"),
        severity=IncidentSeverity(_row_str(row, "severity")),
        status=IncidentStatus(_row_str(row, "status")),
        acknowledged_at=_row_opt_dt(row, "acknowledged_at"),
        acknowledged_by=_row_opt_str(row, "acknowledged_by"),
    )


def _error_from_row(row: sqlite3.Row) -> ErrorTrace:
    return ErrorTrace(
        service=_row_str(row, "service"),
        error_type=_row_str(row, "error_type"),
        count=_row_int(row, "count"),
        first_seen=_row_dt(row, "first_seen"),
        last_seen=_row_dt(row, "last_seen"),
        trace_id=_row_str(row, "trace_id"),
    )


class TraceStore:
    """Read-only access to a Trace SQLite database."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection
        self._connection.row_factory = sqlite3.Row

    def close(self) -> None:
        self._connection.close()

    def init_schema(self) -> None:
        """Create tables if they do not exist. Used by the seed harness and tests."""
        self._connection.executescript(SCHEMA)
        self._connection.commit()

    def get_service(self, service_id: str) -> Service | None:
        row = self._connection.execute(
            "SELECT id, name, repo FROM services WHERE id = ?",
            (service_id,),
        ).fetchone()
        return None if row is None else _service_from_row(row)

    def list_services(self) -> list[Service]:
        rows = self._connection.execute(
            "SELECT id, name, repo FROM services ORDER BY id"
        ).fetchall()
        return [_service_from_row(row) for row in rows]

    def recent_deploys(self, service: str, limit: int = 5) -> list[Deploy]:
        rows = self._connection.execute(
            "SELECT id, service, version, author, deployed_at, status, pr_number "
            "FROM deploys WHERE service = ? ORDER BY deployed_at DESC LIMIT ?",
            (service, limit),
        ).fetchall()
        return [_deploy_from_row(row) for row in rows]

    def open_prs(self, repo: str) -> list[PullRequest]:
        rows = self._connection.execute(
            "SELECT repo, number, title, author, state, service, jira_key "
            "FROM pull_requests WHERE repo = ? AND state = 'open' ORDER BY number DESC",
            (repo,),
        ).fetchall()
        return [_pr_from_row(row) for row in rows]

    def linked_jira_tickets(self, service: str) -> list[JiraTicket]:
        rows = self._connection.execute(
            "SELECT key, summary, status, service, pr_number, slack_channel "
            "FROM jira_tickets WHERE service = ? ORDER BY key",
            (service,),
        ).fetchall()
        return [_jira_from_row(row) for row in rows]

    def slack_incident_thread(self, incident_id: str) -> SlackThread | None:
        row = self._connection.execute(
            "SELECT channel, incident_id, message_count, last_message, pagerduty_id "
            "FROM slack_threads WHERE incident_id = ? LIMIT 1",
            (incident_id,),
        ).fetchone()
        return None if row is None else _slack_from_row(row)

    def pagerduty_incident(self, incident_id: str) -> PagerDutyIncident | None:
        row = self._connection.execute(
            "SELECT id, service, severity, status, acknowledged_at, acknowledged_by "
            "FROM pagerduty_incidents WHERE id = ?",
            (incident_id,),
        ).fetchone()
        return None if row is None else _pagerduty_from_row(row)

    def pagerduty_incident_for_service(self, service: str) -> PagerDutyIncident | None:
        """Return the most relevant incident for a service, preferring unresolved ones."""
        row = self._connection.execute(
            "SELECT id, service, severity, status, acknowledged_at, acknowledged_by "
            "FROM pagerduty_incidents WHERE service = ? "
            "ORDER BY CASE WHEN status = 'resolved' THEN 1 ELSE 0 END, id DESC LIMIT 1",
            (service,),
        ).fetchone()
        return None if row is None else _pagerduty_from_row(row)

    def recent_errors(self, service: str, limit: int = 10) -> list[ErrorTrace]:
        rows = self._connection.execute(
            "SELECT trace_id, service, error_type, count, first_seen, last_seen "
            "FROM error_traces WHERE service = ? ORDER BY last_seen DESC LIMIT ?",
            (service, limit),
        ).fetchall()
        return [_error_from_row(row) for row in rows]
