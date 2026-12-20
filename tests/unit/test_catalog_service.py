import sqlite3
import pytest
from app.application.services.catalog_service import (
    CatalogError, assign_barcode, create_product, create_variant,
    find_variant_by_barcode, get_stock_on_hand, retire_barcode, update_product,
)
from app.infrastructure.database.connection import connect
from app.infrastructure.database.migrations.runner import apply_migrations


@pytest.fixture
def db(tmp_path):
    connection = connect(tmp_path / "catalog.sqlite3")
    apply_migrations(connection)
    yield connection
    connection.close()


def test_create_product_variant_and_barcode_lookup(db):
    product_id = create_product(db, name="کالای آزمایشی", sku="SKU-1")
    variant_id = create_variant(db, product_id, title="آبی / ۳۲",
                                attributes={"color": "blue", "size": "32"},
                                purchase_price_minor=120000, sale_price_minor=180000)
    assign_barcode(db, variant_id, "BC-0001", symbology="test")
    found = find_variant_by_barcode(db, "BC-0001")
    assert found["variant_id"] == variant_id
    assert found["product_name"] == "کالای آزمایشی"
    assert found["purchase_price_minor"] == 120000


def test_barcode_is_never_reassigned_after_retirement(db):
    product_id = create_product(db, name="Item")
    variant_id = create_variant(db, product_id)
    barcode_id = assign_barcode(db, variant_id, "LOCKED-1", symbology="test")
    retire_barcode(db, barcode_id)
    assert find_variant_by_barcode(db, "LOCKED-1") is None
    other_product = create_product(db, name="Other")
    other_variant = create_variant(db, other_product)
    with pytest.raises(sqlite3.IntegrityError):
        assign_barcode(db, other_variant, "LOCKED-1", symbology="test")


def test_product_update_is_audited_and_not_found_is_reported(db):
    product_id = create_product(db, name="Before")
    update_product(db, product_id, name="After", is_active=False)
    assert db.execute("SELECT name, is_active FROM products WHERE id=?",
                      (product_id,)).fetchone()["name"] == "After"
    assert db.execute("SELECT COUNT(*) FROM audit_log WHERE entity_id=?",
                      (str(product_id),)).fetchone()[0] == 2
    with pytest.raises(CatalogError, match="not found"):
        update_product(db, 999, name="Missing")


def test_negative_prices_and_missing_product_are_rejected(db):
    with pytest.raises(CatalogError):
        create_product(db, name="  ")
    with pytest.raises(CatalogError):
        create_variant(db, 999, purchase_price_minor=-1)
    with pytest.raises(CatalogError):
        create_variant(db, 999)


def test_stock_balance_is_derived_from_ledger(db):
    product_id = create_product(db, name="Stock item")
    variant_id = create_variant(db, product_id)
    assert get_stock_on_hand(db, variant_id) == 0
    now = "2026-01-01T00:00:00+00:00"
    db.execute(
        """INSERT INTO stock_movements(variant_id, quantity_delta_micros, movement_type,
           source_type, source_id, occurred_at, created_at)
           VALUES (?, 3000000, 'opening', 'test', '1', ?, ?)""",
        (variant_id, now, now))
    db.execute(
        """INSERT INTO stock_movements(variant_id, quantity_delta_micros, movement_type,
           source_type, source_id, occurred_at, created_at)
           VALUES (?, -1000000, 'sale', 'test', '2', ?, ?)""",
        (variant_id, now, now))
    assert get_stock_on_hand(db, variant_id) == 2000000
