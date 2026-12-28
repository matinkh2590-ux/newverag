import sqlite3

import pytest

from app.application.services.documents_service import post_purchase, post_sale
from app.application.services.returns_service import post_sales_return
from app.application.services.finance_service import FinanceError, record_expense, record_settlement
from app.infrastructure.database.migrations.runner import apply_migrations
from app.infrastructure.desktop_api import DesktopApi


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "finance.sqlite3"
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys=ON")
    apply_migrations(connection)
    now = "2026-12-20T00:00:00+00:00"
    supplier = connection.execute(
        "INSERT INTO parties(party_type,display_name,created_at,updated_at) VALUES('supplier','Supplier',?,?)",
        (now, now),
    ).lastrowid
    product = connection.execute(
        "INSERT INTO products(name,created_at,updated_at) VALUES('Finance test',?,?)", (now, now)
    ).lastrowid
    variant = connection.execute(
        "INSERT INTO product_variants(product_id,title,created_at,updated_at) VALUES(?,'Default',?,?)",
        (product, now, now),
    ).lastrowid
    connection.commit()
    return path, connection, supplier, variant


def test_financial_summary_calculates_net_profit_without_double_counting_cash_payments(db):
    path, connection, supplier, variant = db
    post_purchase(connection, document_number="FIN-P-1", supplier_id=supplier,
        document_date="2026-12-20", currency_code="IRR",
        lines=[{"variant_id": variant, "quantity_micros": 1_000_000, "unit_cost_minor": 1000}])
    post_sale(connection, document_number="FIN-S-1", document_date="2026-12-20",
        currency_code="IRR",
        lines=[{"variant_id": variant, "quantity_micros": 1_000_000, "unit_price_minor": 1500}])
    record_expense(connection, amount_minor=100, currency_code="IRR",
        occurred_on="2026-12-20", description="Electricity")
    connection.close()

    summary = DesktopApi(path).get_financial_summary("2026-12-01", "2026-12-31")
    assert summary["ok"] is True
    data = summary["summary"]
    assert data["income_minor"] == 1500
    assert data["refunds_minor"] == 0
    assert data["cogs_minor"] == 1000
    assert data["expenses_minor"] == 100
    assert data["net_profit_minor"] == 400
    assert data["cash_in_minor"] == 1500
    assert data["cash_out_minor"] == 100


def test_finance_rejects_noncanonical_dates_and_non_ascii_currency_codes(db):
    _, connection, _, _ = db
    with pytest.raises(FinanceError, match="currency_code"):
        record_expense(connection, amount_minor=10, currency_code="ÄRR",
            occurred_on="2026-12-20", description="Invalid currency")
    with pytest.raises(FinanceError, match="YYYY-MM-DD"):
        record_expense(connection, amount_minor=10, currency_code="IRR",
            occurred_on="20261220", description="Noncanonical date")


def test_expense_requires_positive_amount_and_description(db):
    _, connection, _, _ = db
    with pytest.raises(FinanceError, match="positive integer"):
        record_expense(connection, amount_minor=0, currency_code="IRR",
            occurred_on="2026-12-20", description="Electricity")
    with pytest.raises(FinanceError, match="description"):
        record_expense(connection, amount_minor=10, currency_code="IRR",
            occurred_on="2026-12-20", description=" ")



def test_financial_account_balance_tracks_opening_cash_and_expenses(db):
    path, connection, _, _ = db
    connection.close()
    api = DesktopApi(path)
    created = api.create_account({
        "account_name": "Bank Test",
        "account_type": "bank",
        "currency_code": "IRR",
        "opening_balance_minor": 5000,
    })
    assert created["ok"] is True
    expense = api.post_expense({
        "amount_minor": 500,
        "currency_code": "IRR",
        "occurred_on": "2026-12-20",
        "description": "Bank fee",
        "account_id": created["account_id"],
    })
    assert expense["ok"] is True
    accounts = api.get_accounts()
    bank = next(x for x in accounts["items"] if x["id"] == created["account_id"])
    assert bank["balance_minor"] == 4500


def test_purchase_payment_is_posted_to_selected_account(db):
    path, connection, supplier, variant = db
    account_id = connection.execute(
        "SELECT id FROM financial_accounts WHERE account_type='cash' AND is_active=1"
    ).fetchone()[0]
    purchase_id = post_purchase(
        connection, document_number="FIN-ACCOUNT-P-1", supplier_id=supplier,
        document_date="2026-12-20", currency_code="IRR",
        lines=[{"variant_id": variant, "quantity_micros": 1_000_000, "unit_cost_minor": 1000}],
        paid_minor=300, account_id=account_id,
    )
    row = connection.execute(
        "SELECT account_id,transaction_type,amount_minor FROM financial_transactions WHERE source_type='purchase_payment' AND source_id=?",
        (str(purchase_id),),
    ).fetchone()
    assert (row["account_id"], row["transaction_type"], row["amount_minor"]) == (account_id, "payment", 300)



def test_walk_in_sale_collection_is_linked_to_selected_bank_account(db):
    path, connection, supplier, variant = db
    account_id = connection.execute(
        "SELECT id FROM financial_accounts WHERE account_type='cash' AND is_active=1"
    ).fetchone()[0]
    post_purchase(connection, document_number="FIN-ACCOUNT-P-2", supplier_id=supplier,
        document_date="2026-12-20", currency_code="IRR",
        lines=[{"variant_id": variant, "quantity_micros": 1_000_000, "unit_cost_minor": 400}])
    sale_id = post_sale(connection, document_number="FIN-ACCOUNT-S-1",
        document_date="2026-12-20", currency_code="IRR",
        paid_minor=600, account_id=account_id,
        lines=[{"variant_id": variant, "quantity_micros": 1_000_000, "unit_price_minor": 600}])
    row = connection.execute(
        "SELECT account_id,transaction_type,amount_minor FROM financial_transactions WHERE source_type='sale_collection' AND source_id=?",
        (str(sale_id),),
    ).fetchone()
    assert (row["account_id"], row["transaction_type"], row["amount_minor"]) == (account_id, "collection", 600)



def test_manual_settlements_reduce_party_balances_and_update_account(db):
    path, connection, supplier, variant = db
    now = "2026-12-20T00:00:00+00:00"
    customer = connection.execute(
        "INSERT INTO parties(party_type,display_name,created_at,updated_at) VALUES('customer','Buyer',?,?)",
        (now, now),
    ).lastrowid
    connection.commit()
    account_id = connection.execute(
        "SELECT id FROM financial_accounts WHERE account_type='cash' AND is_active=1"
    ).fetchone()[0]
    post_purchase(connection, document_number="FIN-SET-P-1", supplier_id=supplier,
        document_date="2026-12-20", currency_code="IRR",
        lines=[{"variant_id": variant, "quantity_micros": 1_000_000, "unit_cost_minor": 1000}])
    post_sale(connection, document_number="FIN-SET-S-1", document_date="2026-12-20",
        currency_code="IRR", customer_id=customer, paid_minor=0,
        lines=[{"variant_id": variant, "quantity_micros": 1_000_000, "unit_price_minor": 1500}])
    payment_id = record_settlement(connection, transaction_type="payment", party_id=supplier,
        account_id=account_id, amount_minor=400, currency_code="IRR",
        occurred_on="2026-12-20", description="Supplier partial payment")
    collection_id = record_settlement(connection, transaction_type="collection", party_id=customer,
        account_id=account_id, amount_minor=300, currency_code="IRR",
        occurred_on="2026-12-20", description="Customer partial collection")
    assert payment_id > 0 and collection_id > 0
    supplier_balance = connection.execute(
        "SELECT SUM(CASE WHEN transaction_type='payable' THEN amount_minor WHEN transaction_type IN ('payment','adjustment') THEN -amount_minor ELSE 0 END) FROM financial_transactions WHERE party_id=?",
        (supplier,),
    ).fetchone()[0]
    customer_balance = connection.execute(
        "SELECT SUM(CASE WHEN transaction_type='receivable' THEN amount_minor WHEN transaction_type IN ('collection','refund') THEN -amount_minor ELSE 0 END) FROM financial_transactions WHERE party_id=?",
        (customer,),
    ).fetchone()[0]
    assert (supplier_balance, customer_balance) == (600, 1200)


def test_manual_settlement_cannot_exceed_open_party_balance(db):
    _, connection, supplier, _ = db
    account_id = connection.execute(
        "SELECT id FROM financial_accounts WHERE account_type='cash' AND is_active=1"
    ).fetchone()[0]
    with pytest.raises(FinanceError, match="exceeds"):
        record_settlement(connection, transaction_type="payment", party_id=supplier,
            account_id=account_id, amount_minor=1, currency_code="IRR",
            occurred_on="2026-12-20", description="No payable")



def test_customer_credit_from_sales_return_can_be_refunded_to_account(db):
    path, connection, supplier, variant = db
    now = "2026-12-20T00:00:00+00:00"
    customer = connection.execute(
        "INSERT INTO parties(party_type,display_name,created_at,updated_at) VALUES('customer','Refund Buyer',?,?)",
        (now, now),
    ).lastrowid
    connection.commit()
    account_id = connection.execute(
        "SELECT id FROM financial_accounts WHERE account_type='cash' AND is_active=1"
    ).fetchone()[0]
    post_purchase(connection, document_number="FIN-REF-P-1", supplier_id=supplier,
        document_date="2026-12-20", currency_code="IRR",
        lines=[{"variant_id": variant, "quantity_micros": 1_000_000, "unit_cost_minor": 500}])
    sale_id = post_sale(connection, document_number="FIN-REF-S-1",
        document_date="2026-12-20", currency_code="IRR", customer_id=customer,
        paid_minor=1000, account_id=account_id,
        lines=[{"variant_id": variant, "quantity_micros": 1_000_000, "unit_price_minor": 1000}])
    line_id = connection.execute("SELECT id FROM sales_lines WHERE sale_id=?", (sale_id,)).fetchone()[0]
    post_sales_return(connection, sale_id=sale_id, document_number="FIN-REF-SR-1",
        document_date="2026-12-20",
        lines=[{"sales_line_id": line_id, "quantity_micros": 1_000_000, "restockable": True}])
    settlement_id = record_settlement(connection, transaction_type="refund", party_id=customer,
        account_id=account_id, amount_minor=1000, currency_code="IRR",
        occurred_on="2026-12-20", description="Customer cash refund")
    assert settlement_id > 0
    balance = connection.execute(
        "SELECT SUM(CASE WHEN transaction_type='receivable' THEN amount_minor WHEN transaction_type IN ('collection','refund') THEN -amount_minor WHEN transaction_type='adjustment' AND source_type='sales_return_refund_settlement' THEN amount_minor ELSE 0 END) FROM financial_transactions WHERE party_id=?",
        (customer,),
    ).fetchone()[0]
    account_balance = connection.execute(
        "SELECT opening_balance_minor+COALESCE(SUM(CASE WHEN transaction_type='collection' THEN amount_minor WHEN transaction_type IN ('payment','expense','refund') THEN -amount_minor WHEN transaction_type='adjustment' AND source_type='sales_return_refund_settlement' THEN -amount_minor ELSE 0 END),0) FROM financial_accounts a LEFT JOIN financial_transactions f ON f.account_id=a.id WHERE a.id=? GROUP BY a.id",
        (account_id,),
    ).fetchone()[0]
    assert (balance, account_balance) == (0, 0)



def test_reports_and_dashboard_reflect_sales_returns_costs_and_inventory(db):
    path, connection, supplier, variant = db
    now = "2026-12-20T00:00:00+00:00"
    customer = connection.execute(
        "INSERT INTO parties(party_type,display_name,created_at,updated_at) VALUES('customer','Report Buyer',?,?)",
        (now, now),
    ).lastrowid
    connection.commit()
    post_purchase(connection, document_number="REP-P-1", supplier_id=supplier,
        document_date="2026-12-20", currency_code="IRR",
        lines=[{"variant_id": variant, "quantity_micros": 2_000_000, "unit_cost_minor": 1000}])
    sale_id = post_sale(connection, document_number="REP-S-1", document_date="2026-12-20",
        currency_code="IRR", customer_id=customer, paid_minor=1500,
        lines=[{"variant_id": variant, "quantity_micros": 1_000_000, "unit_price_minor": 1500}])
    line_id = connection.execute("SELECT id FROM sales_lines WHERE sale_id=?", (sale_id,)).fetchone()[0]
    from app.application.services.returns_service import post_sales_return
    post_sales_return(connection, sale_id=sale_id, document_number="REP-SR-1",
        document_date="2026-12-20",
        lines=[{"sales_line_id": line_id, "quantity_micros": 500_000, "restockable": True}])
    record_expense(connection, amount_minor=100, currency_code="IRR",
        occurred_on="2026-12-20", description="Shop electricity")
    connection.close()

    api = DesktopApi(path)
    report = api.get_reports("2026-12-01", "2026-12-31")
    assert report["ok"] is True
    assert report["sales"]["net_sales_minor"] == 750
    assert report["sales"]["cogs_minor"] == 500
    assert report["sales"]["gross_profit_minor"] == 250
    assert report["financial"]["net_profit_minor"] == 150
    inventory = api.get_inventory_report()
    assert inventory["summary"]["quantity_micros"] == 1_500_000
    assert inventory["summary"]["inventory_value_minor"] == 1500
    dashboard = api.get_dashboard_summary("2026-12-20")
    assert dashboard["sales_count"] == 1
    assert dashboard["purchase_count"] == 1
