from pathlib import Path

from app.infrastructure.desktop_api import DesktopApi


def test_catalog_and_party_api_create_update_and_lookup(tmp_path):
    api = DesktopApi(tmp_path / "catalog-party.sqlite3")
    category = api.create_product_category({"name": "پوشاک"})
    assert category["ok"] is True

    created = api.create_product({
        "name": "شلوار جین",
        "sku": "JEAN-001",
        "category_id": category["category_id"],
        "description": "کالای آزمایشی",
        "variant_title": "آبی سایز ۳۲",
        "variant_code": "JEAN-001-BL-32",
        "attributes": {"color": "blue", "size": "32"},
        "purchase_price_minor": 12000,
        "sale_price_minor": 18000,
        "barcode": "6261000000009",
        "symbology": "EAN13",
    })
    assert created["ok"] is True
    products = api.get_products()
    assert products["ok"] is True
    item = products["items"][0]
    assert (item["product_name"], item["variant_title"]) == (
        "شلوار جین", "آبی سایز ۳۲"
    )
    barcode_values = [value.strip() for value in item["barcodes"].split(",")]
    assert "6261000000009" in barcode_values
    assert any(value.startswith("VRG-BC-") for value in barcode_values)
    assert api.get_variant_by_barcode("6261000000009")["item"]["variant_id"] == created["variant_id"]

    second = api.create_variant({
        "product_id": created["product_id"], "title": "مشکی سایز ۳۴",
        "variant_code": "JEAN-001-BK-34", "attributes": {"color": "black", "size": "34"},
        "purchase_price_minor": 12500, "sale_price_minor": 19000,
    })
    assert second["ok"] is True
    assert api.assign_barcode({
        "variant_id": second["variant_id"], "barcode": "6261000000016", "symbology": "EAN13"
    })["ok"] is True
    assert len(api.get_variants()["items"]) == 2

    party = api.create_party({
        "party_type": "both", "display_name": "تأمین‌کننده و مشتری",
        "phone": "09120000000", "email": "test@example.com",
    })
    assert party["ok"] is True
    parties = api.get_parties()
    assert parties["ok"] is True
    assert parties["items"][0]["id"] == party["party_id"]
    assert api.get_party_ledger(party["party_id"])["items"] == []
    assert api.update_party({
        "party_id": party["party_id"], "party_type": "customer",
        "display_name": "مشتری اصلاح‌شده", "is_active": True,
    })["ok"] is True



def test_inventory_adjustment_api_updates_stock_summary_and_movement_history(tmp_path):
    api = DesktopApi(tmp_path / "inventory-api.sqlite3")
    created = api.create_product({
        "name": "کالای موجودی", "variant_title": "اصلی",
        "purchase_price_minor": 500, "sale_price_minor": 900,
    })
    variant_id = created["variant_id"]
    positive = api.post_inventory_adjustment({
        "variant_id": variant_id, "quantity_delta_micros": 1_000_000,
        "unit_cost_minor": 500, "reason": "افتتاح موجودی",
        "occurred_on": "2026-12-20",
    })
    assert positive["ok"] is True
    negative = api.post_inventory_adjustment({
        "variant_id": variant_id, "quantity_delta_micros": -250_000,
        "reason": "اصلاح شمارش", "occurred_on": "2026-12-20",
    })
    assert negative["ok"] is True
    summary = api.get_inventory_summary()
    assert summary["summary"]["quantity_micros"] == 750_000
    assert summary["summary"]["inventory_value_minor"] == 375
    movements = api.get_stock_movements()
    assert movements["ok"] is True
    assert len(movements["items"]) == 2
    assert movements["items"][0]["adjustment_reason"] == "اصلاح شمارش"



def test_catalog_api_creates_hierarchical_categories_and_multiple_variants(tmp_path):
    api = DesktopApi(tmp_path / "variant-workflow.sqlite3")
    main = api.create_product_category({"name": "پوشاک"})
    assert main["ok"] is True
    sub = api.create_product_category({"name": "تیشرت", "parent_id": main["category_id"]})
    assert sub["ok"] is True
    too_deep = api.create_product_category({"name": "تیشرت مردانه", "parent_id": sub["category_id"]})
    assert too_deep["ok"] is False
    assert "two levels" in too_deep["error"]

    parent_as_product_category = api.create_product_with_variants({
        "name": "کالای نامعتبر",
        "category_id": main["category_id"],
        "variants": [{"title": "اصلی", "attributes": {}}],
    })
    assert parent_as_product_category["ok"] is False
    assert "subcategory" in parent_as_product_category["error"]

    created = api.create_product_with_variants({
        "name": "تیشرت بیسیک",
        "sku": "TSHIRT-001",
        "category_id": sub["category_id"],
        "variants": [
            {"title": "مشکی / L", "attributes": {"رنگ": "مشکی", "سایز": "L"},
             "initial_quantity_micros": 4_000_000, "purchase_price_minor": 100_000,
             "sale_price_minor": 150_000},
            {"title": "مشکی / XL", "attributes": {"رنگ": "مشکی", "سایز": "XL"},
             "initial_quantity_micros": 4_000_000, "purchase_price_minor": 100_000,
             "sale_price_minor": 150_000},
        ],
    })
    assert created["ok"] is True
    assert len(created["variant_ids"]) == 2
    products = api.get_products()
    rows = [item for item in products["items"] if item["product_id"] == created["product_id"]]
    assert len(rows) == 2
    assert all(item["category_name"] == "تیشرت" for item in rows)
    assert all(item["parent_category_name"] == "پوشاک" for item in rows)
    assert sum(item["quantity_micros"] for item in rows) == 8_000_000
    for variant_id in created["variant_ids"]:
        barcode = api.get_variant_barcodes(variant_id)
        assert barcode["ok"] is True
        assert barcode["variant"]["variant_id"] == variant_id
        assert len(barcode["items"]) == 1
        assert api.get_variant_by_barcode(barcode["items"][0]["barcode"])["item"]["variant_id"] == variant_id
