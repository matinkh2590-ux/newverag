import sqlite3

import pytest

from app.infrastructure.backup_service import BackupError, create_backup, list_backups, restore_backup
from app.infrastructure.database.connection import connect
from app.infrastructure.database.migrations.runner import apply_migrations


def _database(path):
    connection = connect(path)
    apply_migrations(connection)
    return connection


def test_backup_restore_round_trip_and_automatic_schema_validation(tmp_path):
    database = tmp_path / "verag.sqlite3"
    connection = _database(database)
    now = "2026-12-20T00:00:00+00:00"
    connection.execute(
        "INSERT INTO parties(party_type,display_name,created_at,updated_at) VALUES('customer','Original',?,?)",
        (now, now),
    )
    connection.commit()
    connection.close()

    backup_dir = tmp_path / "Backups"
    backup = create_backup(database, backup_dir)
    assert backup.exists()
    assert list_backups(backup_dir)[0]["name"] == backup.name

    connection = connect(database)
    connection.execute(
        "INSERT INTO parties(party_type,display_name,created_at,updated_at) VALUES('customer','Later',?,?)",
        (now, now),
    )
    connection.commit()
    connection.close()

    restore_backup(database, backup)
    connection = connect(database)
    names = [x[0] for x in connection.execute("SELECT display_name FROM parties ORDER BY id").fetchall()]
    connection.close()
    assert names == ["Original"]


def test_restore_rejects_corrupt_backup_without_changing_live_database(tmp_path):
    database = tmp_path / "live.sqlite3"
    connection = _database(database)
    now = "2026-12-20T00:00:00+00:00"
    connection.execute(
        "INSERT INTO parties(party_type,display_name,created_at,updated_at) VALUES('customer','Keep',?,?)",
        (now, now),
    )
    connection.commit()
    connection.close()
    corrupt = tmp_path / "corrupt.sqlite3"
    corrupt.write_bytes(b"not a sqlite database")

    with pytest.raises((BackupError, sqlite3.Error)):
        restore_backup(database, corrupt)
    connection = connect(database)
    assert connection.execute("SELECT display_name FROM parties").fetchone()[0] == "Keep"
    connection.close()
