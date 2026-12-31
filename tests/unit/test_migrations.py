import sqlite3
import pytest
from app.infrastructure.database.connection import connect
from app.infrastructure.database.migrations.runner import _statements, apply_migrations

def test_all_migrations_apply_once_and_create_core_schema(tmp_path):
    connection = connect(tmp_path / "test.sqlite3")
    try:
        assert apply_migrations(connection) == [1, 2, 3, 4, 5, 6, 7, 8]
        assert apply_migrations(connection) == []
        tables = {r["name"] for r in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        assert {"schema_migrations", "app_metadata", "audit_log", "business_profile", "products",
                "product_variants", "barcode_registry", "parties", "purchase_documents",
                "purchase_lines", "sales_documents", "sales_lines", "stock_movements",
                "financial_transactions", "app_settings", "purchase_shared_expenses",
                "variant_inventory_valuation", "purchase_returns", "purchase_return_lines",
                "sales_returns", "sales_return_lines", "financial_accounts", "inventory_adjustments"} <= tables
        indexes = {r["name"] for r in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='index'")}
        assert {"idx_financial_currency_day", "idx_sales_status_day",
                "idx_purchases_status_day", "idx_inventory_adjustments_day"} <= indexes
    finally:
        connection.close()


def test_repair_migration_recreates_missing_business_profile(tmp_path):
    connection = connect(tmp_path / "legacy.sqlite3")
    try:
        apply_migrations(connection)
        connection.execute("DROP TABLE business_profile")
        connection.execute("DELETE FROM schema_migrations WHERE version = 7")
        connection.commit()

        assert apply_migrations(connection) == [7]
        columns = {row["name"] for row in connection.execute(
            "PRAGMA table_info(business_profile)")}
        assert {"id", "business_name", "currency_code", "created_at", "updated_at"} <= columns
    finally:
        connection.close()

def test_statement_parser_preserves_trigger_body():
    statements = list(_statements(
        "CREATE TABLE t (id INTEGER);\n"
        "CREATE TRIGGER tr BEFORE INSERT ON t BEGIN "
        "SELECT RAISE(ABORT, 'blocked'); END;\n"))
    assert len(statements) == 2 and statements[1].endswith("END;")

def test_posted_ledgers_are_append_only(tmp_path):
    connection = connect(tmp_path / "test.sqlite3")
    now = "2026-01-01T00:00:00+00:00"
    try:
        apply_migrations(connection)
        connection.execute(
            "INSERT INTO products(name, created_at, updated_at) VALUES ('Test', ?, ?)",
            (now, now))
        pid = connection.execute("SELECT id FROM products").fetchone()["id"]
        connection.execute(
            "INSERT INTO product_variants(product_id, title, created_at, updated_at) "
            "VALUES (?, 'Default', ?, ?)", (pid, now, now))
        vid = connection.execute("SELECT id FROM product_variants").fetchone()["id"]
        connection.execute(
            """INSERT INTO stock_movements(variant_id, quantity_delta_micros,
               movement_type, source_type, source_id, occurred_at, created_at)
               VALUES (?, 1000000, 'opening', 'test', '1', ?, ?)""", (vid, now, now))
        connection.execute(
            """INSERT INTO financial_transactions(transaction_type, amount_minor,
               currency_code, occurred_at, created_at)
               VALUES ('income', 100, 'IRR', ?, ?)""", (now, now))
        connection.commit()
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            connection.execute("UPDATE stock_movements SET quantity_delta_micros=0")
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            connection.execute("DELETE FROM financial_transactions")
    finally:
        connection.close()

def test_failed_migration_rolls_back_ddl_and_data(tmp_path):
    connection = connect(tmp_path / "rollback.sqlite3")
    try:
        connection.execute(
            "CREATE TABLE schema_migrations(version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)")
        connection.execute("BEGIN IMMEDIATE")
        try:
            for statement in _statements(
                "CREATE TABLE should_rollback (id INTEGER);\n"
                "INSERT INTO missing_table VALUES (1);\n"):
                connection.execute(statement)
        except sqlite3.Error:
            connection.rollback()
        assert connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='should_rollback'"
        ).fetchone() is None
        assert connection.execute("SELECT COUNT(*) FROM schema_migrations").fetchone()[0] == 0
    finally:
        connection.close()
