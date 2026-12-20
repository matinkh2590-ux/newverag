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
        "barcode": "6261000000001",
        "symbology": "EAN13",
    })
    assert created["ok"] is True
    products = api.get_products()
    assert products["ok"] is True
    item = products["items"][0]
    assert (item["product_name"], item["variant_title"], item["barcodes"]) == (
        "شلوار جین", "آبی سایز ۳۲", "6261000000001"
    )
    assert api.get_variant_by_barcode("6261000000001")["item"]["variant_id"] == created["variant_id"]

    second = api.create_variant({
        "product_id": created["product_id"], "title": "مشکی سایز ۳۴",
        "variant_code": "JEAN-001-BK-34", "attributes": {"color": "black", "size": "34"},
        "purchase_price_minor": 12500, "sale_price_minor": 19000,
    })
    assert second["ok"] is True
    assert api.assign_barcode({
        "variant_id": second["variant_id"], "barcode": "6261000000002", "symbology": "EAN13"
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
