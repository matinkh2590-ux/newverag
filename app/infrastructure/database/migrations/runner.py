from __future__ import annotations

import sqlite3
from pathlib import Path

MIGRATIONS_DIR = Path(__file__).resolve().parent


def _statements(sql: str):
    """Yield complete SQL statements, including multi-line trigger bodies."""
    statement = ""
    for line in sql.splitlines(keepends=True):
        statement += line
        if sqlite3.complete_statement(statement):
            candidate = statement.strip()
            if candidate:
                yield candidate
            statement = ""
    if statement.strip():
        raise ValueError("Incomplete SQL statement in migration")


def apply_migrations(connection: sqlite3.Connection) -> list[int]:
    """Apply pending migrations once, without opening write transactions for applied files."""
    connection.execute(
        """CREATE TABLE IF NOT EXISTS schema_migrations (
            version INTEGER PRIMARY KEY,
            applied_at TEXT NOT NULL
        )"""
    )
    applied = {
        int(row[0])
        for row in connection.execute(
            "SELECT version FROM schema_migrations"
        ).fetchall()
    }
    newly_applied: list[int] = []

    for migration_file in sorted(
        MIGRATIONS_DIR.glob("[0-9][0-9][0-9][0-9]_*.sql")
    ):
        version = int(migration_file.name[:4])
        if version in applied:
            continue

        # Avoid disk reads for already-applied migrations. The second check
        # under the write lock handles another process migrating concurrently.
        sql = migration_file.read_text(encoding="utf-8")
        connection.execute("BEGIN IMMEDIATE")
        try:
            exists = connection.execute(
                "SELECT 1 FROM schema_migrations WHERE version = ?",
                (version,),
            ).fetchone()
            if exists:
                connection.commit()
                applied.add(version)
                continue

            for statement in _statements(sql):
                connection.execute(statement)

            from datetime import datetime, timezone

            connection.execute(
                "INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)",
                (version, datetime.now(timezone.utc).isoformat()),
            )
            connection.commit()
            applied.add(version)
            newly_applied.append(version)
        except Exception:
            connection.rollback()
            raise

    return newly_applied
