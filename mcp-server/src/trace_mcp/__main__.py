"""Entrypoint: ``python -m trace_mcp`` (stdio transport)."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

from .data import TraceStore
from .seed import DEFAULT_DB_PATH, write_seed_database
from .server import build_server


def _resolve_db_path(argv: list[str]) -> Path:
    if len(argv) > 1:
        return Path(argv[1])
    return DEFAULT_DB_PATH


def main(argv: list[str] | None = None) -> None:
    args = sys.argv if argv is None else argv
    db_path = _resolve_db_path(args)
    if not db_path.exists():
        write_seed_database(db_path)
    connection = sqlite3.connect(str(db_path))
    store = TraceStore(connection)
    server = build_server(store)
    server.run()


if __name__ == "__main__":
    main()
