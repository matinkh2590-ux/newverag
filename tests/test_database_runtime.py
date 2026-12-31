from __future__ import annotations

import sqlite3

from app.infrastructure.database.connection import connect
from app.infrastructure.database import migrations as migrations_package
from app.infrastructure.database.migrations import runner


def test_database_connection_uses_wal_and_foreign_keys(tmp_path):
    database = tmp_path / "runtime.sqlite3"

    first = connect(database)
    try:
        assert first.execute("PRAGMA journal_mode").fetchone()[0].lower() == "wal"
        assert first.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    finally:
        first.close()

    second = connect(database)
    try:
        assert second.execute("PRAGMA journal_mode").fetchone()[0].lower() == "wal"
        assert second.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    finally:
        second.close()


def test_applied_migrations_are_not_reexecuted(tmp_path, monkeypatch):
    migration_dir = tmp_path / "migrations"
    migration_dir.mkdir()
    (migration_dir / "0001_create_items.sql").write_text(
        "CREATE TABLE items (id INTEGER PRIMARY KEY, name TEXT NOT NULL);\n",
        encoding="utf-8",
    )
    (migration_dir / "0002_seed_items.sql").write_text(
        "INSERT INTO items(name) VALUES ('first');\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(runner, "MIGRATIONS_DIR", migration_dir)

    connection = sqlite3.connect(tmp_path / "migrations.sqlite3")
    try:
        assert runner.apply_migrations(connection) == [1, 2]
        assert connection.execute("SELECT name FROM items").fetchall() == [("first",)]
        assert runner.apply_migrations(connection) == []
        assert connection.execute("SELECT name FROM items").fetchall() == [("first",)]
        assert connection.execute(
            "SELECT version FROM schema_migrations ORDER BY version"
        ).fetchall() == [(1,), (2,)]
    finally:
        connection.close()
