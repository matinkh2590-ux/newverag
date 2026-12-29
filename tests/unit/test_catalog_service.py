from pathlib import Path
import json
import pytest
from app.application.services.catalog_service import (
    CatalogError, assign_barcode, create_product, create_product_bundle, create_product_with_variants, create_variant,
    find_variant_by_barcode, get_stock_on_hand, retire_barcode, update_product, update_variant,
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
    assign_barcode(db, variant_id, "BC-0001", symbology="CODE128")
    found = find_variant_by_barcode(db, "BC-0001")
    assert found["variant_id"] == variant_id
    assert found["product_name"] == "کالای آزمایشی"
    assert found["purchase_price_minor"] == 120000


def test_barcode_is_never_reassigned_after_retirement(db):
    product_id = create_product(db, name="Item")
    variant_id = create_variant(db, product_id)
    barcode_id = assign_barcode(db, variant_id, "LOCKED-1", symbology="CODE128")
    retire_barcode(db, barcode_id)
    assert find_variant_by_barcode(db, "LOCKED-1") is None
    other_product = create_product(db, name="Other")
    other_variant = create_variant(db, other_product)
    with pytest.raises(CatalogError, match="already used"):
        assign_barcode(db, other_variant, "LOCKED-1", symbology="CODE128")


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


def test_variants_receive_unique_internal_codes_and_code128_barcodes(db):
    product_id = create_product(db, name="Internal barcode item")
    first = create_variant(db, product_id, title="First")
    second = create_variant(db, product_id, title="Second")

    codes = [row["variant_code"] for row in db.execute(
        "SELECT variant_code FROM product_variants WHERE id IN (?,?) ORDER BY id",
        (first, second),
    ).fetchall()]
    assert len(set(codes)) == 2
    assert all(code and code.startswith("VRG-SKU-") for code in codes)

    labels = db.execute(
        "SELECT variant_id,barcode,symbology FROM barcode_registry WHERE variant_id IN (?,?) ORDER BY variant_id",
        (first, second),
    ).fetchall()
    assert len(labels) == 2
    assert len({row["barcode"] for row in labels}) == 2
    assert all(row["symbology"] == "CODE128" for row in labels)


def test_product_bundle_keeps_external_barcode_and_adds_internal_code128(db):
    product_id, variant_id, barcode_id = create_product_bundle(
        db, name="Bundle item", barcode="6260000000002", symbology="EAN13"
    )
    assert barcode_id is not None
    labels = db.execute(
        "SELECT barcode,symbology FROM barcode_registry WHERE variant_id=? ORDER BY id",
        (variant_id,),
    ).fetchall()
    assert [(row["barcode"], row["symbology"]) for row in labels] == [
        ("6260000000002", "EAN13"),
        (labels[1]["barcode"], "CODE128"),
    ]
    assert labels[1]["barcode"].startswith("VRG-BC-")


def test_variant_code_cannot_be_removed_during_edit(db):
    product_id = create_product(db, name="Code preservation")
    variant_id = create_variant(db, product_id, title="Default")
    before = db.execute(
        "SELECT variant_code FROM product_variants WHERE id=?", (variant_id,)
    ).fetchone()["variant_code"]
    update_variant(db, variant_id, title="Renamed", variant_code="")
    after = db.execute(
        "SELECT variant_code FROM product_variants WHERE id=?", (variant_id,)
    ).fetchone()["variant_code"]
    assert before == after


def test_variant_codes_and_barcodes_share_one_identifier_namespace(db):
    first_product = create_product(db, name="First namespace item")
    first_variant = create_variant(db, first_product, title="Default")
    assign_barcode(db, first_variant, "SHARED-ID-001", symbology="CODE128")

    second_product = create_product(db, name="Second namespace item")
    with pytest.raises(CatalogError, match="already used"):
        create_variant(
            db, second_product, title="Duplicate code", variant_code="SHARED-ID-001"
        )

    second_variant = create_variant(db, second_product, title="Default")
    first_code = db.execute(
        "SELECT variant_code FROM product_variants WHERE id=?", (first_variant,)
    ).fetchone()["variant_code"]
    with pytest.raises(CatalogError, match="already used"):
        assign_barcode(db, second_variant, first_code, symbology="CODE128")

    with pytest.raises(CatalogError, match="already used"):
        update_variant(
            db, second_variant, title="Duplicate code", variant_code="SHARED-ID-001"
        )


def test_migration_backfills_legacy_variants_without_codes_or_barcodes(db):
    product_id = create_product(db, name="Legacy variant item")
    now = "2026-12-28T00:00:00+00:00"
    cursor = db.execute(
        """INSERT INTO product_variants(
             product_id,variant_code,title,attributes_json,purchase_price_minor,
             sale_price_minor,created_at,updated_at
           ) VALUES(?,NULL,'Legacy','{}',0,0,?,?)""",
        (product_id, now, now),
    )
    variant_id = int(cursor.lastrowid)
    migration = (
        Path(__file__).resolve().parents[2]
        / "app/infrastructure/database/migrations/0003_variant_codes_and_barcodes.sql"
    )
    db.executescript(migration.read_text(encoding="utf-8"))
    row = db.execute(
        "SELECT variant_code FROM product_variants WHERE id=?", (variant_id,)
    ).fetchone()
    barcode = db.execute(
        "SELECT barcode,symbology FROM barcode_registry WHERE variant_id=? AND retired_at IS NULL",
        (variant_id,),
    ).fetchone()
    assert row["variant_code"].startswith("VRG-SKU-")
    assert barcode["barcode"].startswith("VRG-BC-")
    assert barcode["symbology"] == "CODE128"


def test_catalog_rejects_unsupported_barcode_symbology(db):
    product_id = create_product(db, name="Symbology validation")
    variant_id = create_variant(db, product_id, title="Default")
    with pytest.raises(CatalogError, match="unsupported barcode symbology"):
        assign_barcode(db, variant_id, "CUSTOM-001", symbology="unsupported")


@pytest.mark.parametrize(
    ("symbology", "data", "expected"),
    [
        ("EAN13", "626000000000", "6260000000002"),
        ("EAN8", "1234567", "12345670"),
        ("UPCA", "03600029145", "036000291452"),
    ],
)
def test_catalog_normalizes_retail_barcode_check_digits(db, symbology, data, expected):
    product_id = create_product(db, name="Retail barcode")
    variant_id = create_variant(db, product_id, title="Default")
    assign_barcode(db, variant_id, data, symbology=symbology)
    stored = db.execute(
        "SELECT barcode FROM barcode_registry WHERE variant_id=? AND symbology=?",
        (variant_id, symbology),
    ).fetchone()["barcode"]
    assert stored == expected


def test_catalog_rejects_invalid_retail_barcode_check_digit(db):
    product_id = create_product(db, name="Invalid EAN")
    variant_id = create_variant(db, product_id, title="Default")
    with pytest.raises(CatalogError, match="check digit is invalid"):
        assign_barcode(db, variant_id, "6260000000001", symbology="EAN13")


def test_create_product_with_variants_records_independent_opening_stock_and_barcodes(db):
    product_id, variant_ids = create_product_with_variants(
        db,
        name="تیشرت بیسیک",
        sku="TSHIRT-001",
        variants=[
            {"title": "مشکی / L", "attributes": {"رنگ": "مشکی", "سایز": "L"},
             "initial_quantity_micros": 4_000_000, "purchase_price_minor": 100_000,
             "sale_price_minor": 150_000},
            {"title": "مشکی / XL", "attributes": {"رنگ": "مشکی", "سایز": "XL"},
             "initial_quantity_micros": 4_000_000, "purchase_price_minor": 100_000,
             "sale_price_minor": 150_000},
            {"title": "مشکی / XXL", "attributes": {"رنگ": "مشکی", "سایز": "XXL"},
             "initial_quantity_micros": 4_000_000, "purchase_price_minor": 100_000,
             "sale_price_minor": 150_000},
        ],
    )
    assert len(variant_ids) == 3
    assert [get_stock_on_hand(db, variant_id) for variant_id in variant_ids] == [
        4_000_000, 4_000_000, 4_000_000
    ]
    total = db.execute(
        """SELECT SUM(quantity_micros) AS quantity
           FROM variant_inventory_valuation WHERE variant_id IN (?,?,?)""",
        variant_ids,
    ).fetchone()["quantity"]
    assert total == 12_000_000
    barcodes = db.execute(
        "SELECT barcode,symbology FROM barcode_registry WHERE variant_id IN (?,?,?)",
        variant_ids,
    ).fetchall()
    assert len(barcodes) == 3
    assert len({row["barcode"] for row in barcodes}) == 3
    assert all(row["symbology"] == "CODE128" for row in barcodes)
    assert db.execute(
        "SELECT COUNT(*) FROM stock_movements WHERE variant_id IN (?,?,?) AND movement_type='opening'",
        variant_ids,
    ).fetchone()[0] == 3


def test_create_product_with_variants_rejects_duplicate_combinations_without_partial_product(db):
    with pytest.raises(CatalogError, match="duplicate variant combination"):
        create_product_with_variants(
            db, name="Duplicate combinations",
            variants=[
                {"title": "مشکی L", "attributes": {"رنگ": "مشکی", "سایز": "L"}},
                {"title": "L مشکی", "attributes": {"سایز": "L", "رنگ": "مشکی"}},
            ],
        )
    assert db.execute("SELECT COUNT(*) FROM products").fetchone()[0] == 0


def test_create_product_with_variants_rejects_negative_opening_stock(db):
    with pytest.raises(CatalogError, match="initial_quantity_micros"):
        create_product_with_variants(
            db, name="Invalid opening stock",
            variants=[{"title": "اصلی", "initial_quantity_micros": -1}],
        )
    assert db.execute("SELECT COUNT(*) FROM products").fetchone()[0] == 0


def test_existing_product_rejects_duplicate_variant_combination_but_accepts_new_one(db):
    product_id, first_ids = create_product_with_variants(
        db, name="Existing product",
        variants=[{"title": "مشکی / L", "attributes": {"رنگ": "مشکی", "سایز": "L"}}],
    )
    with pytest.raises(CatalogError, match="variant combination already exists"):
        create_product_with_variants(
            db, name="Existing product", product_id=product_id,
            variants=[{"title": "L مشکی", "attributes": {"سایز": "L", "رنگ": "مشکی"}}],
        )
    _, second_ids = create_product_with_variants(
        db, name="Existing product", product_id=product_id,
        variants=[{"title": "مشکی / XL", "attributes": {"رنگ": "مشکی", "سایز": "XL"}}],
    )
    assert len(first_ids) == 1 and len(second_ids) == 1
    assert db.execute(
        "SELECT COUNT(*) FROM product_variants WHERE product_id=?", (product_id,)
    ).fetchone()[0] == 2


def test_update_variant_rejects_duplicate_attribute_combination(db):
    product_id, variant_ids = create_product_with_variants(
        db,
        name="Variant edit uniqueness",
        variants=[
            {"title": "مشکی / L", "attributes": {"رنگ": "مشکی", "سایز": "L"}},
            {"title": "مشکی / XL", "attributes": {"رنگ": "مشکی", "سایز": "XL"}},
        ],
    )
    with pytest.raises(CatalogError, match="variant combination already exists"):
        update_variant(
            db,
            variant_ids[0],
            title="مشکی / XL",
            attributes={"رنگ": "مشکی", "سایز": "XL"},
            purchase_price_minor=0,
            sale_price_minor=0,
        )
    rows = db.execute(
        "SELECT id,attributes_json FROM product_variants WHERE product_id=? ORDER BY id",
        (product_id,),
    ).fetchall()
    assert [json.loads(row["attributes_json"]) for row in rows] == [
        {"رنگ": "مشکی", "سایز": "L"},
        {"رنگ": "مشکی", "سایز": "XL"},
    ]
