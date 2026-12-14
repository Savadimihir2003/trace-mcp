"""Shared pytest fixtures for the Trace MCP server."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from datetime import UTC, datetime

import pytest

from trace_mcp.data import TraceStore
from trace_mcp.seed import seed_database

SEED_NOW = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)


@pytest.fixture
def conn() -> Iterator[sqlite3.Connection]:
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    yield connection
    connection.close()


@pytest.fixture
def store(conn: sqlite3.Connection) -> TraceStore:
    instance = TraceStore(conn)
    instance.init_schema()
    return instance


@pytest.fixture
def seeded_store(conn: sqlite3.Connection) -> TraceStore:
    seed_database(conn, now=SEED_NOW)
    return TraceStore(conn)
