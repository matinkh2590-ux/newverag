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
    variant_data = next(item for item in api.get_variants()["items"] if item["variant_id"] == variant)
    assert variant_data["average_unit_cost_minor"] == valuation["average_unit_cost_minor"]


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
        (variant, "6260000000002", "EAN13", now),
    )
    connection.commit()
    connection.close()

    api = DesktopApi(path)
    lookup = api.get_variant_by_barcode("6260000000002")
    assert lookup["ok"] is True
    assert lookup["item"]["variant_id"] == variant
    assert lookup["item"]["barcode"] == "6260000000002"
    label = api.get_variant_barcodes(variant)
    assert label["ok"] is True
    ean = next(item for item in label["items"] if item["barcode"] == "6260000000002")
    assert ean["image_data_uri"].startswith("data:image/svg+xml;base64,")
    customers = api.get_customers()
    assert customers["ok"] is True
    assert [item["id"] for item in customers["items"]] == [customer]
    assert api.get_variant_by_barcode("retired-or-unknown")["ok"] is False



def test_desktop_api_posts_returns_and_reports_remaining_quantities(tmp_path):
    from app.application.services.documents_service import post_sale

    path = tmp_path / "returns-api.sqlite3"
    supplier, variant = _seed(path)
    connection = connect(path)
    now = "2026-12-20T00:00:00+00:00"
    customer = connection.execute(
        "INSERT INTO parties(party_type,display_name,created_at,updated_at) VALUES('customer','Buyer',?,?)",
        (now, now),
    ).lastrowid
    connection.commit()
    connection.close()
    api = DesktopApi(path)

    purchase = api.post_purchase({
        "document_number": "API-RET-P-1", "supplier_id": supplier,
        "document_date": "2026-12-20", "currency_code": "IRR",
        "lines": [{"variant_id": variant, "quantity_micros": 2_000_000, "unit_cost_minor": 800}],
    })
    assert purchase["ok"] is True
    purchase_lines = api.get_purchase_returnable_lines(purchase["document_id"])
    line = purchase_lines["items"][0]
    purchase_return = api.post_purchase_return({
        "purchase_id": purchase["document_id"], "document_number": "API-RET-PR-1",
        "document_date": "2026-12-20",
        "lines": [{"purchase_line_id": line["purchase_line_id"], "quantity_micros": 500_000}],
    })
    assert purchase_return["ok"] is True
    remaining_purchase = api.get_purchase_returnable_lines(purchase["document_id"])
    assert remaining_purchase["items"][0]["available_quantity_micros"] == 1_500_000

    connection = connect(path)
    sale_id = post_sale(
        connection, document_number="API-RET-S-1", document_date="2026-12-20",
        currency_code="IRR", customer_id=customer,
        lines=[{"variant_id": variant, "quantity_micros": 500_000, "unit_price_minor": 1200}],
    )
    connection.close()
    sales_lines = api.get_sales_returnable_lines(sale_id)
    sales_return = api.post_sales_return({
        "sale_id": sale_id, "document_number": "API-RET-SR-1",
        "document_date": "2026-12-20",
        "lines": [{"sales_line_id": sales_lines["items"][0]["sales_line_id"],
                   "quantity_micros": 500_000, "restockable": True}],
    })
    assert sales_return["ok"] is True
    assert api.get_sales_return_history()["items"][0]["id"] == sales_return["return_id"]
    balances = api.get_party_balances()
    assert balances["ok"] is True



def test_first_run_business_profile_and_app_settings(tmp_path):
    api = DesktopApi(tmp_path / "setup.sqlite3")
    assert api.is_setup_complete() is False
    saved = api.save_business_profile({
        "business_name": "فروشگاه آزمایشی",
        "currency_code": "IRR",
    })
    assert saved["ok"] is True
    assert api.is_setup_complete() is True
    profile = api.get_business_profile()
    assert profile["profile"]["business_name"] == "فروشگاه آزمایشی"
    assert api.save_app_setting("display_unit", "toman")["ok"] is True
    assert api.save_app_setting("display_unit", "rial")["ok"] is True
    assert api.save_app_setting("business_occupation", "پوشاک")["ok"] is True
    settings = api.get_app_settings()
    assert settings["settings"]["display_unit"] == "rial"
    assert api.save_app_setting("display_unit", "toman")["ok"] is True
    assert api.get_app_settings()["settings"]["display_unit"] == "toman"
    assert settings["settings"]["business_occupation"] == "پوشاک"
    info = api.get_database_info()
    assert info["ok"] is True
    assert info["integrity"] == "ok"



def test_target_profit_markup_setting_is_persistent_and_validated(tmp_path):
    api = DesktopApi(tmp_path / "pricing.sqlite3")
    assert api.get_app_settings()["settings"].get("target_profit_markup_percent", "0") == "0"

    saved = api.save_app_setting("target_profit_markup_percent", "25.5")
    assert saved["ok"] is True
    assert api.get_app_settings()["settings"]["target_profit_markup_percent"] == "25.5"

    for invalid in ("-1", "500.1", "NaN", "Infinity", "not-a-number"):
        result = api.save_app_setting("target_profit_markup_percent", invalid)
        assert result["ok"] is False

    assert api.get_app_settings()["settings"]["target_profit_markup_percent"] == "25.5"


def test_desktop_api_lists_generated_barcode_and_resolves_variant_code(tmp_path):
    api = DesktopApi(tmp_path / "generated-barcode.sqlite3")
    created = api.create_product({
        "name": "Generated code item",
        "variant_title": "Default",
        "purchase_price_minor": 1000,
        "sale_price_minor": 1500,
    })
    assert created["ok"] is True

    labels = api.get_variant_barcodes(created["variant_id"])
    assert labels["ok"] is True
    assert labels["variant"]["product_name"] == "Generated code item"
    internal = next(item for item in labels["items"] if item["symbology"] == "CODE128")
    assert internal["barcode"].startswith("VRG-BC-")
    assert internal["image_data_uri"].startswith("data:image/svg+xml;base64,")

    lookup = api.get_variant_by_barcode(internal["barcode"])
    assert lookup["ok"] is True
    assert lookup["item"]["variant_id"] == created["variant_id"]

    product_code = labels["variant"]["variant_code"]
    code_lookup = api.get_variant_by_barcode(product_code)
    assert code_lookup["ok"] is True
    assert code_lookup["item"]["variant_id"] == created["variant_id"]


def test_desktop_api_renders_qr_label_as_local_png(tmp_path):
    api = DesktopApi(tmp_path / "qr-barcode.sqlite3")
    created = api.create_product({
        "name": "QR item",
        "variant_title": "Default",
        "barcode": "VERAG-QR-TEST",
        "symbology": "QR",
    })
    assert created["ok"] is True
    labels = api.get_variant_barcodes(created["variant_id"])
    qr = next(item for item in labels["items"] if item["barcode"] == "VERAG-QR-TEST")
    assert qr["image_data_uri"].startswith("data:image/png;base64,")


def test_desktop_api_runs_schema_migrations_once_per_process(tmp_path, monkeypatch):
    import app.infrastructure.desktop_api as desktop_api_module

    calls = []
    original = desktop_api_module.apply_migrations

    def counted(connection):
        calls.append(1)
        return original(connection)

    monkeypatch.setattr(desktop_api_module, "apply_migrations", counted)
    api = DesktopApi(tmp_path / "single-migration.sqlite3")

    assert api.get_app_settings()["ok"] is True
    assert api.get_business_profile()["ok"] is True
    assert api.get_categories()["ok"] is True
    assert len(calls) == 1
