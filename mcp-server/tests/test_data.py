"""RED tests for ``trace.data`` — the SQLite read layer."""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime

import pytest

from trace_mcp.data import TraceStore
from trace_mcp.models import (
    DeployStatus,
    IncidentSeverity,
    IncidentStatus,
    JiraStatus,
    PRState,
)

NOW = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)
EARLIER = datetime(2026, 12, 14, 10, 0, tzinfo=UTC)


def _iso(dt: datetime) -> str:
    return dt.isoformat()


@pytest.fixture
def conn() -> sqlite3.Connection:
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    yield connection
    connection.close()


@pytest.fixture
def store(conn: sqlite3.Connection) -> TraceStore:
    instance = TraceStore(conn)
    instance.init_schema()
    return instance


def _seed_minimal(conn: sqlite3.Connection) -> None:
    conn.execute(
        "INSERT INTO services (id, name, repo) VALUES (?, ?, ?)",
        ("payments-api", "Payments API", "acme/payments-api"),
    )
    conn.execute(
        "INSERT INTO deploys (id, service, version, author, deployed_at, status, pr_number) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        ("d1", "payments-api", "v2.3.0", "@sam", _iso(EARLIER), "success", 2800),
    )
    conn.execute(
        "INSERT INTO deploys (id, service, version, author, deployed_at, status, pr_number) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        ("d2", "payments-api", "v2.4.1", "@sam", _iso(NOW), "success", 2841),
    )
    conn.execute(
        "INSERT INTO pull_requests (repo, number, title, author, state, service, jira_key) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (
            "acme/payments-api",
            2841,
            "refactor payment webhook",
            "@sam",
            "open",
            "payments-api",
            "PAY-884",
        ),
    )
    conn.execute(
        "INSERT INTO pull_requests (repo, number, title, author, state, service, jira_key) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        ("acme/payments-api", 2800, "old thing", "@sam", "merged", "payments-api", None),
    )
    conn.execute(
        "INSERT INTO jira_tickets (key, summary, status, service, pr_number, slack_channel) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (
            "PAY-884",
            "Intermittent gateway timeout",
            "in_progress",
            "payments-api",
            2841,
            "#incident-payments",
        ),
    )
    conn.execute(
        "INSERT INTO slack_threads "
        "(channel, incident_id, message_count, last_message, pagerduty_id) "
        "VALUES (?, ?, ?, ?, ?)",
        ("#incident-payments", "INC-4421", 12, "error spike started after deploy", "INC-4421"),
    )
    conn.execute(
        "INSERT INTO pagerduty_incidents "
        "(id, service, severity, status, acknowledged_at, acknowledged_by) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        ("INC-4421", "payments-api", "sev2", "acknowledged", _iso(NOW), "@taylor"),
    )
    conn.execute(
        "INSERT INTO error_traces (trace_id, service, error_type, count, first_seen, last_seen) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        ("t1", "payments-api", "gateway_timeout", 100, _iso(EARLIER), _iso(EARLIER)),
    )
    conn.execute(
        "INSERT INTO error_traces (trace_id, service, error_type, count, first_seen, last_seen) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        ("t2", "payments-api", "gateway_timeout", 147, _iso(EARLIER), _iso(NOW)),
    )
    conn.commit()


class TestServices:
    def test_get_service_returns_none_when_missing(self, store: TraceStore) -> None:
        assert store.get_service("nope") is None

    def test_get_service_returns_model(self, conn: sqlite3.Connection, store: TraceStore) -> None:
        _seed_minimal(conn)
        service = store.get_service("payments-api")
        assert service is not None
        assert service.name == "Payments API"
        assert service.repo == "acme/payments-api"

    def test_list_services_sorted_by_id(self, conn: sqlite3.Connection, store: TraceStore) -> None:
        _seed_minimal(conn)
        conn.execute(
            "INSERT INTO services (id, name, repo) VALUES (?, ?, ?)",
            ("checkout-service", "Checkout", "acme/checkout"),
        )
        conn.commit()
        assert [s.id for s in store.list_services()] == ["checkout-service", "payments-api"]


class TestDeploys:
    def test_recent_deploys_newest_first(self, conn: sqlite3.Connection, store: TraceStore) -> None:
        _seed_minimal(conn)
        deploys = store.recent_deploys("payments-api")
        assert [d.id for d in deploys] == ["d2", "d1"]
        assert deploys[0].version == "v2.4.1"
        assert deploys[0].status is DeployStatus.SUCCESS

    def test_recent_deploys_respects_limit(
        self, conn: sqlite3.Connection, store: TraceStore
    ) -> None:
        _seed_minimal(conn)
        assert len(store.recent_deploys("payments-api", limit=1)) == 1

    def test_recent_deploys_empty_for_unknown_service(self, store: TraceStore) -> None:
        assert store.recent_deploys("nope") == []


class TestPullRequests:
    def test_open_prs_only_returns_open(self, conn: sqlite3.Connection, store: TraceStore) -> None:
        _seed_minimal(conn)
        prs = store.open_prs("acme/payments-api")
        assert [pr.number for pr in prs] == [2841]
        assert prs[0].state is PRState.OPEN

    def test_open_prs_ordered_by_number_desc(
        self, conn: sqlite3.Connection, store: TraceStore
    ) -> None:
        _seed_minimal(conn)
        conn.execute(
            "INSERT INTO pull_requests (repo, number, title, author, state, service, jira_key) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            ("acme/payments-api", 2900, "another open", "@joy", "open", "payments-api", None),
        )
        conn.commit()
        assert [pr.number for pr in store.open_prs("acme/payments-api")] == [2900, 2841]

    def test_open_prs_empty_for_unknown_repo(self, store: TraceStore) -> None:
        assert store.open_prs("acme/nope") == []


class TestJira:
    def test_linked_jira_tickets(self, conn: sqlite3.Connection, store: TraceStore) -> None:
        _seed_minimal(conn)
        tickets = store.linked_jira_tickets("payments-api")
        assert [t.key for t in tickets] == ["PAY-884"]
        assert tickets[0].status is JiraStatus.IN_PROGRESS

    def test_linked_jira_tickets_empty(self, store: TraceStore) -> None:
        assert store.linked_jira_tickets("nope") == []


class TestSlack:
    def test_slack_incident_thread_found(self, conn: sqlite3.Connection, store: TraceStore) -> None:
        _seed_minimal(conn)
        thread = store.slack_incident_thread("INC-4421")
        assert thread is not None
        assert thread.channel == "#incident-payments"
        assert thread.message_count == 12

    def test_slack_incident_thread_missing(self, store: TraceStore) -> None:
        assert store.slack_incident_thread("INC-0000") is None


class TestPagerDuty:
    def test_pagerduty_incident_found(self, conn: sqlite3.Connection, store: TraceStore) -> None:
        _seed_minimal(conn)
        incident = store.pagerduty_incident("INC-4421")
        assert incident is not None
        assert incident.severity is IncidentSeverity.SEV2
        assert incident.status is IncidentStatus.ACKNOWLEDGED

    def test_pagerduty_incident_missing(self, store: TraceStore) -> None:
        assert store.pagerduty_incident("INC-0000") is None


class TestErrors:
    def test_recent_errors_by_last_seen_desc(
        self, conn: sqlite3.Connection, store: TraceStore
    ) -> None:
        _seed_minimal(conn)
        traces = store.recent_errors("payments-api")
        assert [t.trace_id for t in traces] == ["t2", "t1"]
        assert traces[0].count == 147

    def test_recent_errors_empty(self, store: TraceStore) -> None:
        assert store.recent_errors("nope") == []


class TestPagerDutyForService:
    def test_returns_incident_for_service(
        self, conn: sqlite3.Connection, store: TraceStore
    ) -> None:
        _seed_minimal(conn)
        incident = store.pagerduty_incident_for_service("payments-api")
        assert incident is not None
        assert incident.id == "INC-4421"

    def test_prefers_unresolved_over_resolved(
        self, conn: sqlite3.Connection, store: TraceStore
    ) -> None:
        _seed_minimal(conn)
        conn.execute(
            "INSERT INTO pagerduty_incidents "
            "(id, service, severity, status, acknowledged_at, acknowledged_by) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            ("INC-4400", "payments-api", "sev3", "resolved", _iso(NOW), "@taylor"),
        )
        conn.commit()
        incident = store.pagerduty_incident_for_service("payments-api")
        assert incident is not None
        assert incident.id == "INC-4421"

    def test_returns_none_for_unknown_service(self, store: TraceStore) -> None:
        assert store.pagerduty_incident_for_service("nope") is None
