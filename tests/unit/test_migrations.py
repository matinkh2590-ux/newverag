from app.infrastructure.database.connection import connect
from app.infrastructure.database.migrations.runner import apply_migrations


def test_initial_migration_is_applied_once(tmp_path):
    connection = connect(tmp_path / "verag-test.sqlite3")
    try:
        assert apply_migrations(connection) == [1]
        assert apply_migrations(connection) == []
        tables = {
            row["name"]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
        assert {"schema_migrations", "app_metadata", "audit_log"} <= tables
    finally:
        connection.close()
