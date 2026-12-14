"""Deterministic dummy production data for Trace.

The seed simulates a small company ("Acme Corp") with four services and at
least one fully correlated incident: a deploy, an open PR, a Jira ticket, a
Slack thread, a PagerDuty incident, and an error-rate spike all point at the
same service. This is what lets tests and the web simulation prove that Trace
correlates context instead of merely dumping rows.

Seeding deletes existing rows first so it is idempotent and safe to re-run.
"""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path

from .data import TraceStore

DEFAULT_DB_PATH = Path(__file__).resolve().parents[3] / "dummy-data" / "trace.db"

_TABLES = (
    "error_traces",
    "pagerduty_incidents",
    "slack_threads",
    "jira_tickets",
    "pull_requests",
    "deploys",
    "services",
)


def _iso(value: datetime) -> str:
    return value.isoformat()


def _clear(connection: sqlite3.Connection) -> None:
    for table in _TABLES:
        connection.execute(f"DELETE FROM {table}")  # noqa: S608 - fixed table names


def _insert_services(connection: sqlite3.Connection) -> None:
    services = (
        ("payments-api", "Payments API", "acme/payments-api"),
        ("checkout-service", "Checkout Service", "acme/checkout-service"),
        ("inventory-api", "Inventory API", "acme/inventory-api"),
        ("user-svc", "User Service", "acme/user-svc"),
    )
    connection.executemany(
        "INSERT INTO services (id, name, repo) VALUES (?, ?, ?)",
        services,
    )


def _insert_deploys(connection: sqlite3.Connection, now: datetime) -> None:
    deploys = (
        (
            "dep-2841",
            "payments-api",
            "v2.4.1",
            "@sam",
            now - timedelta(minutes=18),
            "success",
            2841,
        ),
        ("dep-2800", "payments-api", "v2.3.0", "@sam", now - timedelta(days=2), "success", 2800),
        (
            "dep-1900",
            "checkout-service",
            "v1.8.0",
            "@joy",
            now - timedelta(days=3),
            "success",
            1900,
        ),
        ("dep-88", "inventory-api", "v0.9.2", "@lee", now - timedelta(days=1), "failed", 88),
        ("dep-410", "user-svc", "v3.1.0", "@kim", now - timedelta(days=5), "success", 410),
    )
    connection.executemany(
        "INSERT INTO deploys (id, service, version, author, deployed_at, status, pr_number) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        [
            (did, service, version, author, _iso(when), status, pr)
            for did, service, version, author, when, status, pr in deploys
        ],
    )


def _insert_pull_requests(connection: sqlite3.Connection) -> None:
    prs = (
        (
            "acme/payments-api",
            2841,
            "refactor payment webhook",
            "@sam",
            "open",
            "payments-api",
            "PAY-884",
        ),
        (
            "acme/payments-api",
            2800,
            "retry gateway timeout",
            "@sam",
            "merged",
            "payments-api",
            None,
        ),
        (
            "acme/checkout-service",
            1900,
            "add Apple Pay",
            "@joy",
            "open",
            "checkout-service",
            "CHK-210",
        ),
        (
            "acme/inventory-api",
            88,
            "optimize stock query",
            "@lee",
            "open",
            "inventory-api",
            "INV-55",
        ),
        ("acme/user-svc", 410, "bump dependencies", "@kim", "open", "user-svc", None),
    )
    connection.executemany(
        "INSERT INTO pull_requests (repo, number, title, author, state, service, jira_key) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        prs,
    )


def _insert_jira_tickets(connection: sqlite3.Connection) -> None:
    tickets = (
        (
            "PAY-884",
            "Intermittent gateway timeout on payments-api",
            "in_progress",
            "payments-api",
            2841,
            "#incident-payments",
        ),
        (
            "CHK-210",
            "Apple Pay webhook returns 500s",
            "todo",
            "checkout-service",
            1900,
            "#checkout-help",
        ),
        ("INV-55", "Slow stock queries during peak", "in_progress", "inventory-api", 88, None),
        ("USER-300", "Update profile avatar", "done", "user-svc", None, None),
    )
    connection.executemany(
        "INSERT INTO jira_tickets (key, summary, status, service, pr_number, slack_channel) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        tickets,
    )


def _insert_slack_threads(connection: sqlite3.Connection) -> None:
    threads = (
        (
            "#incident-payments",
            "INC-4421",
            12,
            "error spike started right after the v2.4.1 deploy",
            "INC-4421",
        ),
        (
            "#incident-inventory",
            "INC-4300",
            4,
            "latency is back to normal after the rollback",
            "INC-4300",
        ),
    )
    connection.executemany(
        "INSERT INTO slack_threads "
        "(channel, incident_id, message_count, last_message, pagerduty_id) "
        "VALUES (?, ?, ?, ?, ?)",
        threads,
    )


def _insert_pagerduty(connection: sqlite3.Connection, now: datetime) -> None:
    incidents = (
        (
            "INC-4421",
            "payments-api",
            "sev2",
            "acknowledged",
            _iso(now - timedelta(minutes=40)),
            "@taylor",
        ),
        (
            "INC-4300",
            "inventory-api",
            "sev3",
            "resolved",
            _iso(now - timedelta(days=2)),
            "@taylor",
        ),
    )
    connection.executemany(
        "INSERT INTO pagerduty_incidents "
        "(id, service, severity, status, acknowledged_at, acknowledged_by) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        incidents,
    )


def _insert_errors(connection: sqlite3.Connection, now: datetime) -> None:
    errors = (
        (
            "trace-pay-1",
            "payments-api",
            "gateway_timeout",
            147,
            _iso(now - timedelta(minutes=30)),
            _iso(now),
        ),
        (
            "trace-pay-2",
            "payments-api",
            "upstream_5xx",
            60,
            _iso(now - timedelta(minutes=20)),
            _iso(now - timedelta(minutes=5)),
        ),
        (
            "trace-inv-1",
            "inventory-api",
            "high_latency",
            20,
            _iso(now - timedelta(days=3)),
            _iso(now - timedelta(days=2)),
        ),
    )
    connection.executemany(
        "INSERT INTO error_traces (trace_id, service, error_type, count, first_seen, last_seen) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        errors,
    )


def seed_database(connection: sqlite3.Connection, now: datetime | None = None) -> None:
    """Populate ``connection`` with deterministic dummy production data."""
    moment = now if now is not None else datetime.now(UTC)
    TraceStore(connection).init_schema()
    _clear(connection)
    _insert_services(connection)
    _insert_deploys(connection, moment)
    _insert_pull_requests(connection)
    _insert_jira_tickets(connection)
    _insert_slack_threads(connection)
    _insert_pagerduty(connection, moment)
    _insert_errors(connection, moment)
    connection.commit()


def write_seed_database(path: Path = DEFAULT_DB_PATH, now: datetime | None = None) -> Path:
    """Create a file-backed seeded database and return its path."""
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(str(path))
    try:
        seed_database(connection, now=now)
    finally:
        connection.close()
    return path
