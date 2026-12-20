from app.infrastructure.database.connection import connect


def test_connection_enables_foreign_keys_and_wal(tmp_path):
    database = tmp_path / "verag-test.sqlite3"
    connection = connect(database)
    try:
        assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        assert connection.execute("PRAGMA journal_mode").fetchone()[0].lower() == "wal"
    finally:
        connection.close()
