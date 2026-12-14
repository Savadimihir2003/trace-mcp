"""RED tests for ``trace.seed`` — the dummy production-data generator."""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime

import pytest

from trace_mcp.data import TraceStore
from trace_mcp.models import IncidentSeverity, IncidentStatus
from trace_mcp.seed import seed_database

NOW = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)


@pytest.fixture
def conn() -> sqlite3.Connection:
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    yield connection
    connection.close()


class TestSeed:
    def test_creates_expected_services(self, conn: sqlite3.Connection) -> None:
        seed_database(conn, now=NOW)
        store = TraceStore(conn)
        assert [s.id for s in store.list_services()] == [
            "checkout-service",
            "inventory-api",
            "payments-api",
            "user-svc",
        ]

    def test_payments_incident_is_correlated(self, conn: sqlite3.Connection) -> None:
        seed_database(conn, now=NOW)
        store = TraceStore(conn)

        deploys = store.recent_deploys("payments-api")
        assert deploys, "expected a recent deploy for payments-api"
        assert deploys[0].pr_number == 2841

        prs = store.open_prs("acme/payments-api")
        assert any(pr.number == 2841 for pr in prs)

        tickets = store.linked_jira_tickets("payments-api")
        assert any(t.key == "PAY-884" for t in tickets)

        incident = store.pagerduty_incident("INC-4421")
        assert incident is not None
        assert incident.service == "payments-api"
        assert incident.severity is IncidentSeverity.SEV2
        assert incident.status is IncidentStatus.ACKNOWLEDGED

        thread = store.slack_incident_thread("INC-4421")
        assert thread is not None
        assert thread.channel == "#incident-payments"
        assert thread.pagerduty_id == "INC-4421"

        errors = store.recent_errors("payments-api")
        assert sum(error.count for error in errors) >= 100

    def test_seed_is_idempotent(self, conn: sqlite3.Connection) -> None:
        seed_database(conn, now=NOW)
        seed_database(conn, now=NOW)
        store = TraceStore(conn)
        assert len(store.list_services()) == 4

    def test_every_incident_has_a_slack_thread(self, conn: sqlite3.Connection) -> None:
        seed_database(conn, now=NOW)
        store = TraceStore(conn)
        store.init_schema()
        rows = conn.execute("SELECT id FROM pagerduty_incidents").fetchall()
        assert rows, "expected seeded incidents"
        for row in rows:
            incident_id = str(row["id"])
            assert store.slack_incident_thread(incident_id) is not None
