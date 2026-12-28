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



def test_purchase_payment_reduces_supplier_balance_without_expensing_inventory_twice(db):
    connection, supplier, _, variant = db
    purchase_id = post_purchase(
        connection, document_number="P-PAY-1", supplier_id=supplier,
        document_date="2026-12-20", currency_code="IRR",
        lines=[{"variant_id": variant, "quantity_micros": 1_000_000, "unit_cost_minor": 1000}],
        paid_minor=400,
    )
    rows = connection.execute(
        "SELECT transaction_type, amount_minor FROM financial_transactions WHERE source_id=? ORDER BY id",
        (str(purchase_id),),
    ).fetchall()
    assert [(r["transaction_type"], r["amount_minor"]) for r in rows] == [
        ("payable", 1000), ("payment", 400)
    ]
    stock_value = connection.execute(
        "SELECT inventory_value_minor FROM variant_inventory_valuation WHERE variant_id=?",
        (variant,),
    ).fetchone()[0]
    assert stock_value == 1000


def test_sale_posts_revenue_receivable_and_partial_collection(db):
    connection, supplier, customer, variant = db
    post_purchase(connection, document_number="P-SALE-1", supplier_id=supplier,
        document_date="2026-12-20", currency_code="IRR",
        lines=[{"variant_id": variant, "quantity_micros": 2_000_000, "unit_cost_minor": 500}])
    sale_id = post_sale(connection, document_number="S-PAY-1",
        document_date="2026-12-20", currency_code="IRR", customer_id=customer,
        paid_minor=300,
        lines=[{"variant_id": variant, "quantity_micros": 1_000_000, "unit_price_minor": 900}])
    rows = connection.execute(
        "SELECT transaction_type, amount_minor FROM financial_transactions WHERE source_type IN ('sale','sale_receivable','sale_collection') AND source_id=? ORDER BY id",
        (str(sale_id),),
    ).fetchall()
    assert [(r["transaction_type"], r["amount_minor"]) for r in rows] == [
        ("income", 900), ("receivable", 900), ("collection", 300)
    ]


def test_walk_in_sale_defaults_to_fully_paid_cash_sale(db):
    connection, supplier, _, variant = db
    post_purchase(connection, document_number="P-CASH-1", supplier_id=supplier,
        document_date="2026-12-20", currency_code="IRR",
        lines=[{"variant_id": variant, "quantity_micros": 1_000_000, "unit_cost_minor": 200}])
    sale_id = post_sale(connection, document_number="S-CASH-1",
        document_date="2026-12-20", currency_code="IRR",
        lines=[{"variant_id": variant, "quantity_micros": 1_000_000, "unit_price_minor": 350}])
    rows = connection.execute(
        "SELECT transaction_type, amount_minor FROM financial_transactions WHERE source_type IN ('sale','sale_receivable','sale_collection') AND source_id=? ORDER BY id",
        (str(sale_id),),
    ).fetchall()
    assert [(r["transaction_type"], r["amount_minor"]) for r in rows] == [
        ("income", 350), ("collection", 350)
    ]


def test_payment_cannot_exceed_document_total(db):
    connection, supplier, _, variant = db
    with pytest.raises(DocumentError, match="cannot exceed"):
        post_purchase(connection, document_number="P-OVERPAY", supplier_id=supplier,
            document_date="2026-12-20", currency_code="IRR",
            lines=[{"variant_id": variant, "quantity_micros": 1_000_000, "unit_cost_minor": 100}],
            paid_minor=101)
    assert connection.execute("SELECT COUNT(*) FROM purchase_documents").fetchone()[0] == 0



def test_walk_in_sale_cannot_leave_untracked_partial_receivable(db):
    connection, supplier, _, variant = db
    post_purchase(connection, document_number="P-WALKIN-1", supplier_id=supplier,
        document_date="2026-12-20", currency_code="IRR",
        lines=[{"variant_id": variant, "quantity_micros": 1_000_000, "unit_cost_minor": 500}])
    with pytest.raises(DocumentError, match="select a customer"):
        post_sale(connection, document_number="S-WALKIN-1",
            document_date="2026-12-20", currency_code="IRR",
            paid_minor=300,
            lines=[{"variant_id": variant, "quantity_micros": 1_000_000, "unit_price_minor": 900}])
    assert connection.execute("SELECT COUNT(*) FROM sales_documents").fetchone()[0] == 0


@pytest.mark.parametrize("bad_date", ["2026-02-30", "2026/12/20", "20-12-2026", ""])
def test_purchase_rejects_invalid_document_dates(db, bad_date):
    connection, supplier, _, variant = db
    with pytest.raises(DocumentError, match="valid YYYY-MM-DD|is required"):
        post_purchase(connection, document_number="P-BAD-DATE", supplier_id=supplier,
            document_date=bad_date, currency_code="IRR",
            lines=[{"variant_id": variant, "quantity_micros": 1_000_000, "unit_cost_minor": 100}])


@pytest.mark.parametrize("bad_currency", ["IR", "IRRR", "1R1", "ریال"])
def test_sale_rejects_invalid_currency_codes(db, bad_currency):
    connection, supplier, customer, variant = db
    post_purchase(connection, document_number="P-CURRENCY", supplier_id=supplier,
        document_date="2026-12-20", currency_code="IRR",
        lines=[{"variant_id": variant, "quantity_micros": 1_000_000, "unit_cost_minor": 100}])
    with pytest.raises(DocumentError, match="three-letter ASCII"):
        post_sale(connection, document_number="S-BAD-CURRENCY", document_date="2026-12-20",
            currency_code=bad_currency, customer_id=customer,
            lines=[{"variant_id": variant, "quantity_micros": 1_000_000, "unit_price_minor": 200}])
