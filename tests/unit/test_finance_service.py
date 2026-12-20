import sqlite3

import pytest

from app.application.services.documents_service import post_purchase, post_sale
from app.application.services.finance_service import FinanceError, record_expense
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


def test_expense_requires_positive_amount_and_description(db):
    _, connection, _, _ = db
    with pytest.raises(FinanceError, match="positive integer"):
        record_expense(connection, amount_minor=0, currency_code="IRR",
            occurred_on="2026-12-20", description="Electricity")
    with pytest.raises(FinanceError, match="description"):
        record_expense(connection, amount_minor=10, currency_code="IRR",
            occurred_on="2026-12-20", description=" ")
