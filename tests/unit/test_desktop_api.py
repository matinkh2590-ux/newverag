from app.infrastructure.desktop_api import DesktopApi
from app.infrastructure.database.connection import connect
from app.infrastructure.database.migrations.runner import apply_migrations


def _seed(path):
    connection = connect(path)
    apply_migrations(connection)
    now = "2026-12-20T00:00:00+00:00"
    supplier = connection.execute(
        "INSERT INTO parties(party_type,display_name,created_at,updated_at) VALUES('supplier','Supplier',?,?)",
        (now, now),
    ).lastrowid
    product = connection.execute(
        "INSERT INTO products(name,created_at,updated_at) VALUES('Product',?,?)", (now, now)
    ).lastrowid
    variant = connection.execute(
        "INSERT INTO product_variants(product_id,title,created_at,updated_at) VALUES(?,'Default',?,?)",
        (product, now, now),
    ).lastrowid
    connection.commit()
    connection.close()
    return supplier, variant


def test_desktop_api_posts_purchase_and_exposes_updated_inventory(tmp_path):
    path = tmp_path / "desktop.sqlite3"
    supplier, variant = _seed(path)
    api = DesktopApi(path)

    suppliers = api.get_suppliers()
    assert suppliers["ok"] is True
    assert suppliers["items"][0]["id"] == supplier

    result = api.post_purchase({
        "document_number": "API-P-1",
        "supplier_id": supplier,
        "document_date": "2026-12-20",
        "currency_code": "IRR",
        "lines": [{
            "variant_id": variant,
            "quantity_micros": 1_500_000,
            "unit_cost_minor": 1200,
            "specific_expense_minor": 100,
        }],
        "shared_expenses": [{"title": "Freight", "amount_minor": 200}],
    })
    assert result["ok"] is True
    valuation = api.get_inventory_valuation(variant)
    assert valuation == {
        "ok": True,
        "quantity_micros": 1_500_000,
        "inventory_value_minor": 2100,
        "average_unit_cost_minor": 1400,
    }


def test_desktop_api_returns_safe_validation_error(tmp_path):
    api = DesktopApi(tmp_path / "desktop.sqlite3")
    result = api.post_sale({
        "document_number": "API-S-1",
        "document_date": "2026-12-20",
        "currency_code": "IRR",
        "lines": [{"variant_id": 999, "quantity_micros": 1_000_000, "unit_price_minor": 100}],
    })
    assert result["ok"] is False
    assert "variant not found" in result["error"]



def test_desktop_api_resolves_active_barcode_and_lists_customer_parties(tmp_path):
    path = tmp_path / "lookup.sqlite3"
    supplier, variant = _seed(path)
    connection = connect(path)
    now = "2026-12-20T00:00:00+00:00"
    customer = connection.execute(
        "INSERT INTO parties(party_type,display_name,created_at,updated_at) VALUES('customer','Buyer',?,?)",
        (now, now),
    ).lastrowid
    connection.execute(
        "INSERT INTO barcode_registry(variant_id,barcode,symbology,created_at) VALUES(?,?,?,?)",
        (variant, "6260000000001", "EAN13", now),
    )
    connection.commit()
    connection.close()

    api = DesktopApi(path)
    lookup = api.get_variant_by_barcode("6260000000001")
    assert lookup["ok"] is True
    assert lookup["item"]["variant_id"] == variant
    assert lookup["item"]["barcode"] == "6260000000001"
    customers = api.get_customers()
    assert customers["ok"] is True
    assert [item["id"] for item in customers["items"]] == [customer]
    assert api.get_variant_by_barcode("retired-or-unknown")["ok"] is False
