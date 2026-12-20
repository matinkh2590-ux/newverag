import sqlite3
import pytest

from app.infrastructure.database.migrations.runner import apply_migrations
from app.application.services.documents_service import DocumentError, post_purchase, post_sale


@pytest.fixture
def db(tmp_path):
    connection = sqlite3.connect(tmp_path / "verag.db")
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys=ON")
    apply_migrations(connection)
    now = "2026-12-20T00:00:00+00:00"
    supplier = connection.execute(
        "INSERT INTO parties(party_type,display_name,created_at,updated_at) VALUES('supplier','Supplier',?,?)",
        (now, now),
    ).lastrowid
    customer = connection.execute(
        "INSERT INTO parties(party_type,display_name,created_at,updated_at) VALUES('customer','Customer',?,?)",
        (now, now),
    ).lastrowid
    product = connection.execute(
        "INSERT INTO products(name,created_at,updated_at) VALUES('Test',?,?)", (now, now)
    ).lastrowid
    variant = connection.execute(
        """INSERT INTO product_variants(product_id,title,created_at,updated_at)
           VALUES (?, 'Blue', ?, ?)""", (product, now, now)
    ).lastrowid
    connection.commit()
    return connection, supplier, customer, variant


def test_purchase_posts_landed_cost_and_shared_expenses_atomically(db):
    connection, supplier, _, variant = db
    purchase_id = post_purchase(
        connection, document_number="P-1", supplier_id=supplier,
        document_date="2026-12-20", currency_code="IRR",
        lines=[{"variant_id": variant, "quantity_micros": 2_000_000,
                "unit_cost_minor": 1000, "specific_expense_minor": 100}],
        shared_expenses=[{"title": "Freight", "amount_minor": 200}],
    )
    valuation = connection.execute(
        "SELECT * FROM variant_inventory_valuation WHERE variant_id=?", (variant,)
    ).fetchone()
    assert (valuation["quantity_micros"], valuation["inventory_value_minor"]) == (2_000_000, 2300)
    line = connection.execute("SELECT * FROM purchase_lines WHERE purchase_id=?", (purchase_id,)).fetchone()
    assert (line["specific_expense_minor"], line["shared_expense_minor"], line["landed_cost_minor"]) == (100, 200, 2300)
    assert connection.execute("SELECT COUNT(*) FROM stock_movements WHERE source_id=?", (str(purchase_id),)).fetchone()[0] == 1
    assert connection.execute("SELECT amount_minor FROM financial_transactions WHERE source_id=?", (str(purchase_id),)).fetchone()[0] == 2300


def test_sale_persists_historical_cogs_and_consumes_inventory(db):
    connection, supplier, customer, variant = db
    post_purchase(connection, document_number="P-2", supplier_id=supplier,
        document_date="2026-12-20", currency_code="IRR",
        lines=[{"variant_id": variant, "quantity_micros": 2_000_000, "unit_cost_minor": 1000}])
    sale_id = post_sale(connection, document_number="S-1", document_date="2026-12-20",
        currency_code="IRR", customer_id=customer,
        lines=[{"variant_id": variant, "quantity_micros": 1_000_000, "unit_price_minor": 1800}])
    line = connection.execute("SELECT * FROM sales_lines WHERE sale_id=?", (sale_id,)).fetchone()
    assert line["line_cost_total_minor"] == 1000
    assert line["unit_cost_snapshot_minor"] == 1000
    valuation = connection.execute("SELECT * FROM variant_inventory_valuation WHERE variant_id=?", (variant,)).fetchone()
    assert (valuation["quantity_micros"], valuation["inventory_value_minor"]) == (1_000_000, 1000)


def test_failed_sale_rolls_back_document_and_inventory(db):
    connection, supplier, _, variant = db
    post_purchase(connection, document_number="P-3", supplier_id=supplier,
        document_date="2026-12-20", currency_code="IRR",
        lines=[{"variant_id": variant, "quantity_micros": 1_000_000, "unit_cost_minor": 500}])
    with pytest.raises(DocumentError, match="insufficient stock"):
        post_sale(connection, document_number="S-2", document_date="2026-12-20",
            currency_code="IRR", lines=[
                {"variant_id": variant, "quantity_micros": 2_000_000, "unit_price_minor": 900}
            ])
    assert connection.execute("SELECT COUNT(*) FROM sales_documents").fetchone()[0] == 0
    valuation = connection.execute("SELECT * FROM variant_inventory_valuation WHERE variant_id=?", (variant,)).fetchone()
    assert (valuation["quantity_micros"], valuation["inventory_value_minor"]) == (1_000_000, 500)


def test_shared_expense_without_positive_allocation_basis_is_rejected(db):
    connection, supplier, _, variant = db
    with pytest.raises(DocumentError, match="positive goods value"):
        post_purchase(connection, document_number="P-4", supplier_id=supplier,
            document_date="2026-12-20", currency_code="IRR",
            lines=[{"variant_id": variant, "quantity_micros": 1_000_000, "unit_cost_minor": 0}],
            shared_expenses=[{"title": "Freight", "amount_minor": 50}])
    assert connection.execute("SELECT COUNT(*) FROM purchase_documents").fetchone()[0] == 0
