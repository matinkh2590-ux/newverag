from app.infrastructure.database.connection import connect

def test_connection_pragmas(tmp_path):
    connection = connect(tmp_path / "verag-test.sqlite3")
    try:
        assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        assert connection.execute("PRAGMA journal_mode").fetchone()[0].lower() == "wal"
        assert connection.execute("PRAGMA synchronous").fetchone()[0] == 2
        assert connection.execute("PRAGMA busy_timeout").fetchone()[0] == 10000
    finally:
        connection.close()
