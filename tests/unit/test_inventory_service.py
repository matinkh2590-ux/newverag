import sqlite3

import pytest

from app.application.services.documents_service import post_purchase
from app.application.services.inventory_service import InventoryError, post_inventory_adjustment
from app.infrastructure.database.migrations.runner import apply_migrations
from app.infrastructure.desktop_api import DesktopApi


@pytest.fixture
def db(tmp_path):
    connection = sqlite3.connect(tmp_path / "inventory.sqlite3")
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys=ON")
    apply_migrations(connection)
    now = "2026-12-20T00:00:00+00:00"
    supplier = connection.execute(
        "INSERT INTO parties(party_type,display_name,created_at,updated_at) VALUES('supplier','Supplier',?,?)",
        (now, now),
    ).lastrowid
    product = connection.execute(
        "INSERT INTO products(name,created_at,updated_at) VALUES('Inventory test',?,?)", (now, now)
    ).lastrowid
    variant = connection.execute(
        "INSERT INTO product_variants(product_id,title,created_at,updated_at) VALUES(?,'Default',?,?)",
        (product, now, now),
    ).lastrowid
    connection.commit()
    return connection, supplier, variant


def test_inventory_adjustments_update_weighted_average_and_append_stock_movements(db):
    connection, supplier, variant = db
    post_purchase(connection, document_number="INV-P-1", supplier_id=supplier,
        document_date="2026-12-20", currency_code="IRR",
        lines=[{"variant_id": variant, "quantity_micros": 2_000_000, "unit_cost_minor": 1000}])
    negative_id = post_inventory_adjustment(connection, variant_id=variant,
        quantity_delta_micros=-500_000, reason="کسری شمارش", occurred_on="2026-12-20")
    positive_id = post_inventory_adjustment(connection, variant_id=variant,
        quantity_delta_micros=500_000, reason="اصلاح شمارش", occurred_on="2026-12-20")
    assert negative_id > 0 and positive_id > 0
    valuation = connection.execute(
        "SELECT quantity_micros,inventory_value_minor FROM variant_inventory_valuation WHERE variant_id=?",
        (variant,),
    ).fetchone()
    assert (valuation["quantity_micros"], valuation["inventory_value_minor"]) == (2_000_000, 2000)
    assert connection.execute("SELECT COUNT(*) FROM stock_movements WHERE variant_id=?", (variant,)).fetchone()[0] == 3


def test_positive_adjustment_on_zero_stock_requires_explicit_cost(db):
    connection, _, variant = db
    with pytest.raises(InventoryError, match="unit cost is required"):
        post_inventory_adjustment(connection, variant_id=variant,
            quantity_delta_micros=1_000_000, reason="موجودی افتتاحیه", occurred_on="2026-12-20")
    adjustment_id = post_inventory_adjustment(connection, variant_id=variant,
        quantity_delta_micros=1_000_000, unit_cost_minor=700,
        reason="موجودی افتتاحیه", occurred_on="2026-12-20")
    assert adjustment_id > 0


def test_negative_adjustment_cannot_exceed_available_stock(db):
    connection, supplier, variant = db
    post_purchase(connection, document_number="INV-P-2", supplier_id=supplier,
        document_date="2026-12-20", currency_code="IRR",
        lines=[{"variant_id": variant, "quantity_micros": 1_000_000, "unit_cost_minor": 400}])
    with pytest.raises(InventoryError, match="insufficient stock"):
        post_inventory_adjustment(connection, variant_id=variant,
            quantity_delta_micros=-1_500_000, reason="اشتباه شمارش", occurred_on="2026-12-20")
    assert connection.execute("SELECT COUNT(*) FROM inventory_adjustments").fetchone()[0] == 0



def test_inventory_losses_and_gains_are_reflected_in_financial_summary(db):
    connection, supplier, variant = db
    post_purchase(connection, document_number="INV-P-PNL-1", supplier_id=supplier,
        document_date="2026-12-20", currency_code="IRR",
        lines=[{"variant_id": variant, "quantity_micros": 1_000_000, "unit_cost_minor": 500}])
    post_inventory_adjustment(connection, variant_id=variant,
        quantity_delta_micros=-500_000, reason="کسری", occurred_on="2026-12-20")
    post_inventory_adjustment(connection, variant_id=variant,
        quantity_delta_micros=250_000, reason="اصلاح مثبت", occurred_on="2026-12-20")
    path = connection.execute("PRAGMA database_list").fetchone()[2]
    connection.close()
    summary = DesktopApi(path).get_financial_summary("2026-12-20", "2026-12-20")
    assert summary["summary"]["inventory_loss_minor"] == 250
    assert summary["summary"]["inventory_gain_minor"] == 125
    assert summary["summary"]["net_profit_minor"] == -125
