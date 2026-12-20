import sqlite3

import pytest

from app.application.services.documents_service import post_purchase, post_sale
from app.application.services.returns_service import ReturnError, post_purchase_return, post_sales_return
from app.infrastructure.database.migrations.runner import apply_migrations


@pytest.fixture
def db(tmp_path):
    connection = sqlite3.connect(tmp_path / "returns.sqlite3")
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
        "INSERT INTO products(name,created_at,updated_at) VALUES('Return test',?,?)", (now, now)
    ).lastrowid
    variant = connection.execute(
        "INSERT INTO product_variants(product_id,title,created_at,updated_at) VALUES(?,'Default',?,?)",
        (product, now, now),
    ).lastrowid
    connection.commit()
    return connection, supplier, customer, variant


def test_purchase_return_removes_inventory_at_current_average_and_credits_net_goods(db):
    connection, supplier, _, variant = db
    purchase_id = post_purchase(
        connection, document_number="RET-P-1", supplier_id=supplier,
        document_date="2026-12-20", currency_code="IRR",
        lines=[{"variant_id": variant, "quantity_micros": 3_000_000,
                "unit_cost_minor": 1000, "specific_expense_minor": 300}],
    )
    purchase_line_id = connection.execute(
        "SELECT id FROM purchase_lines WHERE purchase_id=?", (purchase_id,)
    ).fetchone()[0]
    return_id = post_purchase_return(
        connection, purchase_id=purchase_id, document_number="RET-PR-1",
        document_date="2026-12-20",
        lines=[{"purchase_line_id": purchase_line_id, "quantity_micros": 1_000_000}],
    )
    line = connection.execute(
        "SELECT * FROM purchase_return_lines WHERE return_id=?", (return_id,)
    ).fetchone()
    assert (line["supplier_credit_minor"], line["inventory_value_removed_minor"], line["variance_minor"]) == (1000, 1100, 100)
    valuation = connection.execute(
        "SELECT quantity_micros,inventory_value_minor FROM variant_inventory_valuation WHERE variant_id=?",
        (variant,),
    ).fetchone()
    assert (valuation["quantity_micros"], valuation["inventory_value_minor"]) == (2_000_000, 2200)
    adjustment = connection.execute(
        "SELECT transaction_type,amount_minor FROM financial_transactions WHERE source_type='purchase_return'"
    ).fetchone()
    assert (adjustment["transaction_type"], adjustment["amount_minor"]) == ("adjustment", 1000)


def test_sales_return_restocks_at_original_cogs_and_supports_nonrestockable_goods(db):
    connection, supplier, customer, variant = db
    post_purchase(connection, document_number="RET-P-2", supplier_id=supplier,
        document_date="2026-12-20", currency_code="IRR",
        lines=[{"variant_id": variant, "quantity_micros": 2_000_000, "unit_cost_minor": 1000}])
    sale_id = post_sale(connection, document_number="RET-S-1",
        document_date="2026-12-20", currency_code="IRR", customer_id=customer,
        paid_minor=3000,
        lines=[{"variant_id": variant, "quantity_micros": 2_000_000, "unit_price_minor": 1500}])
    sales_line_id = connection.execute(
        "SELECT id FROM sales_lines WHERE sale_id=?", (sale_id,)
    ).fetchone()[0]
    first = post_sales_return(connection, sale_id=sale_id, document_number="RET-SR-1",
        document_date="2026-12-20",
        lines=[{"sales_line_id": sales_line_id, "quantity_micros": 1_000_000, "restockable": True}])
    first_line = connection.execute(
        "SELECT refund_minor,cogs_reversed_minor FROM sales_return_lines WHERE return_id=?", (first,)
    ).fetchone()
    assert (first_line["refund_minor"], first_line["cogs_reversed_minor"]) == (1500, 1000)
    second = post_sales_return(connection, sale_id=sale_id, document_number="RET-SR-2",
        document_date="2026-12-20",
        lines=[{"sales_line_id": sales_line_id, "quantity_micros": 1_000_000, "restockable": False}])
    second_line = connection.execute(
        "SELECT refund_minor,cogs_reversed_minor,restockable FROM sales_return_lines WHERE return_id=?", (second,)
    ).fetchone()
    assert (second_line["refund_minor"], second_line["cogs_reversed_minor"], second_line["restockable"]) == (1500, 0, 0)
    valuation = connection.execute(
        "SELECT quantity_micros,inventory_value_minor FROM variant_inventory_valuation WHERE variant_id=?",
        (variant,),
    ).fetchone()
    assert (valuation["quantity_micros"], valuation["inventory_value_minor"]) == (1_000_000, 1000)
    refund_total = connection.execute(
        "SELECT SUM(amount_minor) FROM financial_transactions WHERE source_type='sales_return'"
    ).fetchone()[0]
    assert refund_total == 3000


def test_returns_cannot_exceed_original_unreturned_quantity(db):
    connection, supplier, _, variant = db
    purchase_id = post_purchase(connection, document_number="RET-P-3", supplier_id=supplier,
        document_date="2026-12-20", currency_code="IRR",
        lines=[{"variant_id": variant, "quantity_micros": 1_000_000, "unit_cost_minor": 700}])
    line_id = connection.execute("SELECT id FROM purchase_lines WHERE purchase_id=?", (purchase_id,)).fetchone()[0]
    with pytest.raises(ReturnError, match="exceeds"):
        post_purchase_return(connection, purchase_id=purchase_id, document_number="RET-PR-2",
            document_date="2026-12-20", lines=[{"purchase_line_id": line_id, "quantity_micros": 2_000_000}])
    assert connection.execute("SELECT COUNT(*) FROM purchase_returns").fetchone()[0] == 0


def test_return_ledgers_are_immutable(db):
    connection, supplier, _, variant = db
    purchase_id = post_purchase(connection, document_number="RET-P-4", supplier_id=supplier,
        document_date="2026-12-20", currency_code="IRR",
        lines=[{"variant_id": variant, "quantity_micros": 1_000_000, "unit_cost_minor": 500}])
    line_id = connection.execute("SELECT id FROM purchase_lines WHERE purchase_id=?", (purchase_id,)).fetchone()[0]
    return_id = post_purchase_return(connection, purchase_id=purchase_id,
        document_number="RET-PR-3", document_date="2026-12-20",
        lines=[{"purchase_line_id": line_id, "quantity_micros": 1_000_000}])
    with pytest.raises(sqlite3.IntegrityError, match="immutable"):
        connection.execute("UPDATE purchase_returns SET notes='changed' WHERE id=?", (return_id,))
    with pytest.raises(sqlite3.IntegrityError, match="immutable"):
        connection.execute("DELETE FROM purchase_return_lines WHERE return_id=?", (return_id,))
