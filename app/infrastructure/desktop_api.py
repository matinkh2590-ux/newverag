from __future__ import annotations

import base64
import json
import sqlite3
import threading
from io import BytesIO
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from contextlib import closing
from pathlib import Path
from typing import Any

from app.application.services.documents_service import DocumentError, post_purchase, post_sale
from app.application.services.catalog_service import CatalogError, create_product_bundle, create_product_with_variants, create_variant, update_product, update_variant, assign_barcode, retire_barcode
from app.application.services.party_service import PartyError, create_party, update_party
from app.application.services.inventory_service import InventoryError, post_inventory_adjustment
from app.application.services.returns_service import ReturnError, post_purchase_return, post_sales_return
from app.application.services.finance_service import FinanceError, create_financial_account, record_expense, record_settlement
from app.infrastructure.database.connection import connect
from app.infrastructure.database.migrations.runner import apply_migrations
from app.infrastructure.mobile_scanner import MobileScannerError, MobileScannerServer
from app.infrastructure.backup_service import BackupError, create_backup, list_backups, restore_backup


def _barcode_image_data_uri(value: str, symbology: str) -> str:
    """Render a printable barcode locally; no external image service is used."""
    if symbology == "QR":
        import qrcode
        image = qrcode.make(value, box_size=6, border=2)
        buffer = BytesIO()
        image.save(buffer, format="PNG")
        return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")

    import barcode
    from barcode.writer import SVGWriter
    formats = {"EAN13": "ean13", "EAN8": "ean8", "UPCA": "upc", "CODE128": "code128"}
    format_name = formats.get(symbology)
    if format_name is None:
        raise ValueError(f"unsupported barcode symbology: {symbology}")
    barcode_type = barcode.get_barcode_class(format_name)
    if symbology in {"EAN13", "EAN8", "UPCA"}:
        data_length, full_length = {"EAN13": (12, 13), "EAN8": (7, 8), "UPCA": (11, 12)}[symbology]
        if len(value) == full_length and value.isdigit():
            digits = value[:-1]
            weights = (3, 1) if symbology == "UPCA" else (1, 3)
            checksum = (10 - sum(int(digit) * weights[index % 2]
                                 for index, digit in enumerate(digits)) % 10) % 10
            if checksum != int(value[-1]):
                raise ValueError(f"{symbology} check digit is invalid")
            value = digits
        elif len(value) != data_length or not value.isdigit():
            raise ValueError(f"{symbology} requires {data_length} data digits or a valid full code")
    rendered = barcode_type(value, writer=SVGWriter())
    buffer = BytesIO()
    rendered.write(buffer, options={
        "module_width": 0.22,
        "module_height": 12.0,
        "font_size": 8,
        "text_distance": 2,
        "quiet_zone": 2,
    })
    return "data:image/svg+xml;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")


def default_database_path() -> Path:
    """Return a per-user writable database location on Windows and other desktops."""
    import os
    if os.name == "nt":
        root = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData/Local")
        return root / "VeragBusiness" / "data" / "verag.sqlite3"
    return Path.home() / ".local" / "share" / "verag-business" / "verag.sqlite3"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class DesktopApi:
    """Narrow pywebview bridge. Business rules remain in application services."""

    def __init__(self, database_path: str | Path | None = None) -> None:
        self.database_path = Path(database_path) if database_path else default_database_path()
        self.mobile_scanner = MobileScannerServer()
        self.window = None
        self._schema_ready = False
        self._schema_lock = threading.Lock()

    def _open(self) -> sqlite3.Connection:
        connection = connect(self.database_path)
        if self._schema_ready:
            return connection
        try:
            with self._schema_lock:
                if not self._schema_ready:
                    apply_migrations(connection)
                    self._schema_ready = True
        except Exception:
            connection.close()
            raise
        return connection

    @staticmethod
    def _error(exc: Exception) -> dict[str, Any]:
        return {"ok": False, "error": str(exc)}


    def get_categories(self) -> dict[str, Any]:
        try:
            with closing(self._open()) as connection:
                rows = connection.execute(
                    """SELECT c.id,c.name,c.parent_id,p.name AS parent_name
                       FROM product_categories c LEFT JOIN product_categories p ON p.id=c.parent_id
                       WHERE c.is_active=1 ORDER BY c.name,c.id"""
                ).fetchall()
                return {"ok": True, "items": [dict(row) for row in rows]}
        except sqlite3.Error as exc:
            return self._error(exc)

    def get_products(self) -> dict[str, Any]:
        try:
            with closing(self._open()) as connection:
                rows = connection.execute(
                    """SELECT p.id AS product_id,p.name AS product_name,p.sku,p.description,
                              p.category_id,c.name AS category_name,pc.name AS parent_category_name,p.is_active AS product_active,
                              v.id AS variant_id,v.title AS variant_title,v.variant_code,
                              v.attributes_json,v.purchase_price_minor,v.sale_price_minor,
                              v.is_active AS variant_active,
                              COALESCE((SELECT SUM(sm.quantity_delta_micros) FROM stock_movements sm
                                        WHERE sm.variant_id=v.id),0) AS quantity_micros,
                              (SELECT GROUP_CONCAT(b.barcode, ', ') FROM barcode_registry b
                               WHERE b.variant_id=v.id AND b.retired_at IS NULL) AS barcodes
                       FROM products p LEFT JOIN product_categories c ON c.id=p.category_id
                       LEFT JOIN product_categories pc ON pc.id=c.parent_id
                       LEFT JOIN product_variants v ON v.product_id=p.id
                       ORDER BY p.name,p.id,v.id"""
                ).fetchall()
                return {"ok": True, "items": [dict(row) for row in rows]}
        except sqlite3.Error as exc:
            return self._error(exc)

    def create_product(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(payload, dict):
            return self._error(CatalogError("product payload must be an object"))
        try:
            with closing(self._open()) as connection:
                product_id, variant_id, barcode_id = create_product_bundle(
                    connection, name=payload.get("name"), sku=payload.get("sku"),
                    category_id=payload.get("category_id"), description=payload.get("description", ""),
                    variant_title=payload.get("variant_title", "اصلی"),
                    variant_code=payload.get("variant_code"), attributes=payload.get("attributes"),
                    purchase_price_minor=payload.get("purchase_price_minor", 0),
                    sale_price_minor=payload.get("sale_price_minor", 0),
                    barcode=payload.get("barcode"), symbology=payload.get("symbology", "EAN13"),
                )
                return {"ok": True, "product_id": product_id, "variant_id": variant_id, "barcode_id": barcode_id}
        except (CatalogError, sqlite3.Error, TypeError, AttributeError) as exc:
            return self._error(exc)


    def create_product_with_variants(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(payload, dict):
            return self._error(CatalogError("product payload must be an object"))
        try:
            with closing(self._open()) as connection:
                product_id, variant_ids = create_product_with_variants(
                    connection,
                    name=payload.get("name"),
                    sku=payload.get("sku"),
                    category_id=payload.get("category_id"),
                    description=payload.get("description", ""),
                    variants=payload.get("variants", []),
                    product_id=payload.get("product_id"),
                )
                return {"ok": True, "product_id": product_id, "variant_ids": variant_ids}
        except (CatalogError, sqlite3.Error, TypeError, AttributeError) as exc:
            return self._error(exc)

    def create_product_category(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(payload, dict):
            return self._error(CatalogError("category payload must be an object"))
        try:
            with closing(self._open()) as connection:
                from app.application.services.catalog_service import create_category
                category_id = create_category(connection, name=payload.get("name"), parent_id=payload.get("parent_id"))
                return {"ok": True, "category_id": category_id}
        except (CatalogError, sqlite3.Error, TypeError, AttributeError) as exc:
            return self._error(exc)

    def update_product(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(payload, dict):
            return self._error(CatalogError("product payload must be an object"))
        try:
            with closing(self._open()) as connection:
                update_product(connection, payload.get("product_id"),
                    name=payload.get("name"), sku=payload.get("sku"),
                    category_id=payload.get("category_id"), description=payload.get("description", ""),
                    is_active=payload.get("is_active", True))
                return {"ok": True}
        except (CatalogError, sqlite3.Error, TypeError, AttributeError) as exc:
            return self._error(exc)

    def create_variant(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(payload, dict):
            return self._error(CatalogError("variant payload must be an object"))
        try:
            with closing(self._open()) as connection:
                variant_id = create_variant(connection, payload.get("product_id"),
                    title=payload.get("title", ""), variant_code=payload.get("variant_code"),
                    attributes=payload.get("attributes"),
                    purchase_price_minor=payload.get("purchase_price_minor", 0),
                    sale_price_minor=payload.get("sale_price_minor", 0))
                return {"ok": True, "variant_id": variant_id}
        except (CatalogError, sqlite3.Error, TypeError, AttributeError) as exc:
            return self._error(exc)

    def update_variant(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(payload, dict):
            return self._error(CatalogError("variant payload must be an object"))
        try:
            with closing(self._open()) as connection:
                update_variant(connection, payload.get("variant_id"),
                    title=payload.get("title"), variant_code=payload.get("variant_code"),
                    attributes=payload.get("attributes"),
                    purchase_price_minor=payload.get("purchase_price_minor", 0),
                    sale_price_minor=payload.get("sale_price_minor", 0),
                    is_active=payload.get("is_active", True))
                return {"ok": True}
        except (CatalogError, sqlite3.Error, TypeError, AttributeError) as exc:
            return self._error(exc)

    def assign_barcode(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(payload, dict):
            return self._error(CatalogError("barcode payload must be an object"))
        try:
            with closing(self._open()) as connection:
                barcode_id = assign_barcode(connection, payload.get("variant_id"),
                    payload.get("barcode"), symbology=payload.get("symbology", "EAN13"))
                return {"ok": True, "barcode_id": barcode_id}
        except (CatalogError, sqlite3.Error, TypeError, AttributeError) as exc:
            return self._error(exc)

    def retire_barcode(self, barcode_id: int) -> dict[str, Any]:
        try:
            with closing(self._open()) as connection:
                retire_barcode(connection, barcode_id)
                return {"ok": True}
        except (CatalogError, sqlite3.Error, TypeError, AttributeError) as exc:
            return self._error(exc)


    def get_party_ledger(self, party_id: int, limit: int = 500) -> dict[str, Any]:
        if isinstance(party_id, bool) or not isinstance(party_id, int) or party_id < 1:
            return self._error(PartyError("party_id must be a positive integer"))
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 1000:
            return self._error(PartyError("limit must be between 1 and 1000"))
        try:
            with closing(self._open()) as connection:
                party = connection.execute(
                    "SELECT id,party_type,display_name FROM parties WHERE id=?", (party_id,)
                ).fetchone()
                if party is None:
                    raise PartyError("party not found")
                rows = connection.execute(
                    """SELECT id,transaction_type,amount_minor,currency_code,source_type,
                              source_id,description,occurred_at
                       FROM financial_transactions WHERE party_id=?
                       ORDER BY occurred_at,id LIMIT ?""", (party_id, limit)
                ).fetchall()
                return {"ok": True, "party": dict(party), "items": [dict(row) for row in rows]}
        except (PartyError, sqlite3.Error) as exc:
            return self._error(exc)

    def get_parties(self, party_type: str = "all") -> dict[str, Any]:
        if party_type not in {"all", "customer", "supplier", "both"}:
            return self._error(PartyError("party_type must be all, customer, supplier, or both"))
        try:
            with closing(self._open()) as connection:
                if party_type == "all":
                    rows = connection.execute(
                        "SELECT id,party_type,display_name,phone,email,address,notes,is_active FROM parties ORDER BY display_name,id"
                    ).fetchall()
                else:
                    rows = connection.execute(
                        """SELECT id,party_type,display_name,phone,email,address,notes,is_active
                           FROM parties WHERE party_type IN (?, 'both') ORDER BY display_name,id""",
                        (party_type,),
                    ).fetchall()
                return {"ok": True, "items": [dict(row) for row in rows]}
        except sqlite3.Error as exc:
            return self._error(exc)

    def create_party(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(payload, dict):
            return self._error(PartyError("party payload must be an object"))
        try:
            with closing(self._open()) as connection:
                party_id = create_party(connection, party_type=payload.get("party_type"),
                    display_name=payload.get("display_name"), phone=payload.get("phone"),
                    email=payload.get("email"), address=payload.get("address"),
                    notes=payload.get("notes", ""))
                return {"ok": True, "party_id": party_id}
        except (PartyError, sqlite3.Error, TypeError, AttributeError) as exc:
            return self._error(exc)

    def update_party(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(payload, dict):
            return self._error(PartyError("party payload must be an object"))
        try:
            with closing(self._open()) as connection:
                update_party(connection, payload.get("party_id"),
                    party_type=payload.get("party_type"), display_name=payload.get("display_name"),
                    phone=payload.get("phone"), email=payload.get("email"),
                    address=payload.get("address"), notes=payload.get("notes", ""),
                    is_active=payload.get("is_active", True))
                return {"ok": True}
        except (PartyError, sqlite3.Error, TypeError, AttributeError) as exc:
            return self._error(exc)



    def set_window(self, window: Any) -> None:
        self.window = window


    def is_setup_complete(self) -> bool:
        try:
            with closing(self._open()) as connection:
                row = connection.execute(
                    "SELECT business_name FROM business_profile WHERE id=1"
                ).fetchone()
                return bool(row and str(row["business_name"]).strip())
        except sqlite3.Error:
            return False

    def get_business_profile(self) -> dict[str, Any]:
        try:
            with closing(self._open()) as connection:
                row = connection.execute(
                    "SELECT business_name,currency_code FROM business_profile WHERE id=1"
                ).fetchone()
                return {"ok": True, "profile": dict(row) if row else {"business_name": "", "currency_code": "IRR"}}
        except sqlite3.Error as exc:
            return self._error(exc)

    def save_business_profile(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(payload, dict):
            return self._error(DocumentError("business profile payload must be an object"))
        name = payload.get("business_name")
        currency = payload.get("currency_code", "IRR")
        if not isinstance(name, str) or not name.strip():
            return self._error(DocumentError("business_name is required"))
        if not isinstance(currency, str) or len(currency) != 3 or not currency.isalpha():
            return self._error(DocumentError("currency_code must be a 3-letter code"))
        now = _now()
        try:
            with closing(self._open()) as connection:
                with connection:
                    connection.execute(
                        """INSERT INTO business_profile(id,business_name,currency_code,created_at,updated_at)
                           VALUES(1,?,?,?,?)
                           ON CONFLICT(id) DO UPDATE SET business_name=excluded.business_name,
                           currency_code=excluded.currency_code,updated_at=excluded.updated_at""",
                        (name.strip(), currency.upper(), now, now),
                    )
                    connection.execute(
                        """INSERT INTO audit_log(event_type,entity_type,entity_id,event_payload,created_at)
                           VALUES('business_profile_saved','business_profile','1',?,?)""",
                        (json.dumps({"business_name": name.strip(), "currency_code": currency.upper()}, ensure_ascii=False), now),
                    )
                return {"ok": True}
        except sqlite3.Error as exc:
            return self._error(exc)

    def get_app_settings(self) -> dict[str, Any]:
        try:
            with closing(self._open()) as connection:
                rows = connection.execute(
                    "SELECT setting_key,setting_value FROM app_settings ORDER BY setting_key"
                ).fetchall()
                return {"ok": True, "settings": {x["setting_key"]: x["setting_value"] for x in rows}}
        except sqlite3.Error as exc:
            return self._error(exc)

    def save_app_setting(self, setting_key: str, setting_value: str) -> dict[str, Any]:
        allowed = {"business_family", "business_occupation", "display_unit", "theme_mode", "target_profit_markup_percent", "font_scale"}
        if setting_key not in allowed or not isinstance(setting_value, str):
            return self._error(DocumentError("unsupported application setting"))
        if setting_key == "display_unit" and setting_value not in {"toman", "rial"}:
            return self._error(DocumentError("display_unit must be toman or rial"))
        if setting_key == "theme_mode" and setting_value not in {"light", "dark", "system"}:
            return self._error(DocumentError("theme_mode must be light, dark, or system"))
        if setting_key == "font_scale" and setting_value not in {"small", "medium", "large"}:
            return self._error(DocumentError("font_scale must be small, medium, or large"))
        if setting_key == "target_profit_markup_percent":
            try:
                percent = Decimal(setting_value)
            except (InvalidOperation, TypeError):
                return self._error(DocumentError("target profit percentage must be a number"))
            if not percent.is_finite() or percent < 0 or percent > 500:
                return self._error(DocumentError("target profit percentage must be between 0 and 500"))
            setting_value = format(percent.normalize(), "f")
        now = _now()
        try:
            with closing(self._open()) as connection:
                with connection:
                    connection.execute(
                        """INSERT INTO app_settings(setting_key,setting_value,updated_at) VALUES(?,?,?)
                           ON CONFLICT(setting_key) DO UPDATE SET setting_value=excluded.setting_value,
                           updated_at=excluded.updated_at""", (setting_key, setting_value, now)
                    )
                return {"ok": True}
        except sqlite3.Error as exc:
            return self._error(exc)


    def get_database_info(self) -> dict[str, Any]:
        try:
            with closing(self._open()) as connection:
                integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]
                version = connection.execute(
                    "SELECT COALESCE(MAX(version),0) FROM schema_migrations"
                ).fetchone()[0]
            size = self.database_path.stat().st_size if self.database_path.exists() else 0
            return {"ok": True, "path": str(self.database_path), "size_bytes": size,
                    "integrity": integrity, "schema_version": int(version)}
        except sqlite3.Error as exc:
            return self._error(exc)

    def get_backup_history(self) -> dict[str, Any]:
        try:
            directory = self.database_path.parent / "Backups"
            return {"ok": True, "items": list_backups(directory)}
        except (BackupError, OSError) as exc:
            return self._error(exc)

    def create_database_backup(self) -> dict[str, Any]:
        try:
            directory = self.database_path.parent / "Backups"
            path = create_backup(self.database_path, directory)
            return {"ok": True, "path": str(path), "name": path.name}
        except (BackupError, OSError, sqlite3.Error) as exc:
            return self._error(exc)

    def select_restore_backup_file(self) -> dict[str, Any]:
        if self.window is None:
            return self._error(BackupError("پنجره دسکتاپ برای انتخاب فایل آماده نیست."))
        try:
            import webview
            selected = self.window.create_file_dialog(
                webview.OPEN_DIALOG, allow_multiple=False,
                file_types=("SQLite backup (*.sqlite3;*.sqlite;*.db)",),
            )
            if not selected:
                return {"ok": False, "cancelled": True}
            path = selected[0] if isinstance(selected, (list, tuple)) else selected
            return {"ok": True, "path": str(path), "name": Path(path).name}
        except (BackupError, OSError, RuntimeError) as exc:
            return self._error(exc)

    def restore_database_backup(self, backup_path: str) -> dict[str, Any]:
        try:
            if not isinstance(backup_path, str) or not backup_path.strip():
                raise BackupError("فایل پشتیبان انتخاب نشده است.")
            safety_backup = create_backup(self.database_path, self.database_path.parent / "Backups")
            restore_backup(self.database_path, backup_path)
            return {"ok": True, "safety_backup_path": str(safety_backup), "restored_from": backup_path}
        except (BackupError, OSError, sqlite3.Error) as exc:
            return self._error(exc)

    def start_mobile_scan_session(self) -> dict[str, Any]:
        try:
            return {"ok": True, **self.mobile_scanner.start_session(ttl_seconds=180)}
        except (MobileScannerError, OSError) as exc:
            return self._error(exc)

    def poll_mobile_scan_session(self, token: str) -> dict[str, Any]:
        try:
            result = self.mobile_scanner.poll(token)
            if result.get("status") in {"received", "expired"}:
                self.mobile_scanner.stop()
            return {"ok": True, **result}
        except MobileScannerError as exc:
            return self._error(exc)

    def stop_mobile_scan_session(self) -> dict[str, Any]:
        try:
            self.mobile_scanner.stop()
            return {"ok": True}
        except OSError as exc:
            return self._error(exc)

    def get_suppliers(self) -> dict[str, Any]:
        try:
            with closing(self._open()) as connection:
                rows = connection.execute(
                    """SELECT id, display_name, phone FROM parties
                       WHERE is_active=1 AND party_type IN ('supplier','both')
                       ORDER BY display_name, id"""
                ).fetchall()
                return {"ok": True, "items": [dict(row) for row in rows]}
        except sqlite3.Error as exc:
            return self._error(exc)

    def get_variant_barcodes(self, variant_id: int) -> dict[str, Any]:
        if isinstance(variant_id, bool) or not isinstance(variant_id, int) or variant_id < 1:
            return self._error(CatalogError("variant_id must be a positive integer"))
        try:
            with closing(self._open()) as connection:
                variant = connection.execute(
                    """SELECT v.id AS variant_id,p.name AS product_name,v.title AS variant_title,
                              v.variant_code,v.sale_price_minor
                       FROM product_variants v JOIN products p ON p.id=v.product_id
                       WHERE v.id=? AND v.is_active=1 AND p.is_active=1""",
                    (variant_id,),
                ).fetchone()
                if variant is None:
                    raise CatalogError("active variant not found")
                rows = connection.execute(
                    """SELECT barcode,symbology FROM barcode_registry
                       WHERE variant_id=? AND retired_at IS NULL ORDER BY id""",
                    (variant_id,),
                ).fetchall()
                items = [dict(row) for row in rows]
                if not items and variant["variant_code"]:
                    items.append({"barcode": variant["variant_code"], "symbology": "CODE128"})
                for item in items:
                    try:
                        item["image_data_uri"] = _barcode_image_data_uri(
                            item["barcode"], item["symbology"]
                        )
                    except Exception as exc:
                        item["render_error"] = str(exc)
                return {"ok": True, "variant": dict(variant), "items": items}
        except (CatalogError, sqlite3.Error) as exc:
            return self._error(exc)

    def get_variants(self) -> dict[str, Any]:
        try:
            with self._open() as connection:
                rows = connection.execute(
                    """SELECT v.id AS variant_id, v.product_id, p.name AS product_name,
                              v.title AS variant_title, v.variant_code, v.purchase_price_minor,
                              v.sale_price_minor, COALESCE(s.quantity_micros,0) AS quantity_micros,
                              COALESCE(s.inventory_value_minor,0) AS inventory_value_minor
                       FROM product_variants v JOIN products p ON p.id=v.product_id
                       LEFT JOIN variant_inventory_valuation s ON s.variant_id=v.id
                       WHERE v.is_active=1 AND p.is_active=1
                       ORDER BY p.name, v.title, v.id"""
                ).fetchall()
                items = []
                for row in rows:
                    item = dict(row)
                    quantity = int(item["quantity_micros"])
                    inventory_value = int(item["inventory_value_minor"])
                    item["average_unit_cost_minor"] = (
                        (2 * inventory_value * 1_000_000 + quantity) // (2 * quantity)
                        if quantity > 0 else 0
                    )
                    items.append(item)
                return {"ok": True, "items": items}
        except sqlite3.Error as exc:
            return self._error(exc)

    def post_purchase(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(payload, dict):
            return self._error(DocumentError("purchase payload must be an object"))
        try:
            with self._open() as connection:
                document_id = post_purchase(
                    connection,
                    document_number=payload.get("document_number"),
                    supplier_id=payload.get("supplier_id"),
                    document_date=payload.get("document_date"),
                    currency_code=payload.get("currency_code", "IRR"),
                    lines=payload.get("lines", []),
                    shared_expenses=payload.get("shared_expenses", []),
                    notes=payload.get("notes", ""),
                    paid_minor=payload.get("paid_minor", 0),
                    account_id=payload.get("account_id"),
                )
                return {"ok": True, "document_id": document_id}
        except (DocumentError, sqlite3.Error, TypeError, AttributeError) as exc:
            return self._error(exc)

    def post_sale(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(payload, dict):
            return self._error(DocumentError("sale payload must be an object"))
        try:
            with self._open() as connection:
                document_id = post_sale(
                    connection,
                    document_number=payload.get("document_number"),
                    document_date=payload.get("document_date"),
                    currency_code=payload.get("currency_code", "IRR"),
                    lines=payload.get("lines", []),
                    customer_id=payload.get("customer_id"),
                    notes=payload.get("notes", ""),
                    paid_minor=payload.get("paid_minor"),
                    account_id=payload.get("account_id"),
                )
                return {"ok": True, "document_id": document_id}
        except (DocumentError, sqlite3.Error, TypeError, AttributeError) as exc:
            return self._error(exc)

    def get_customers(self) -> dict[str, Any]:
        try:
            with closing(self._open()) as connection:
                rows = connection.execute(
                    """SELECT id, display_name, phone FROM parties
                       WHERE is_active=1 AND party_type IN ('customer','both')
                       ORDER BY display_name, id"""
                ).fetchall()
                return {"ok": True, "items": [dict(row) for row in rows]}
        except sqlite3.Error as exc:
            return self._error(exc)

    def get_variant_by_barcode(self, barcode: str) -> dict[str, Any]:
        if not isinstance(barcode, str) or not barcode.strip():
            return self._error(DocumentError("barcode is required"))
        try:
            with closing(self._open()) as connection:
                row = connection.execute(
                    """SELECT v.id AS variant_id, v.product_id, p.name AS product_name,
                              v.title AS variant_title, v.variant_code,
                              COALESCE(b.barcode,v.variant_code) AS barcode,
                              COALESCE(b.symbology,'CODE128') AS symbology,
                              v.purchase_price_minor, v.sale_price_minor,
                              COALESCE(s.quantity_micros,0) AS quantity_micros,
                              COALESCE(s.inventory_value_minor,0) AS inventory_value_minor
                       FROM product_variants v
                       JOIN products p ON p.id=v.product_id
                       LEFT JOIN barcode_registry b ON b.variant_id=v.id
                            AND b.barcode=? AND b.retired_at IS NULL
                       LEFT JOIN variant_inventory_valuation s ON s.variant_id=v.id
                       WHERE (b.barcode IS NOT NULL OR v.variant_code=?)
                         AND v.is_active=1 AND p.is_active=1
                       ORDER BY CASE WHEN b.barcode IS NOT NULL THEN 0 ELSE 1 END
                       LIMIT 1""",
                    (barcode.strip(), barcode.strip()),
                ).fetchone()
                if row is None:
                    return self._error(DocumentError("active barcode not found"))
                return {"ok": True, "item": dict(row)}
        except sqlite3.Error as exc:
            return self._error(exc)

    def get_purchase_history(self, limit: int = 100) -> dict[str, Any]:
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 500:
            return self._error(DocumentError("limit must be between 1 and 500"))
        try:
            with closing(self._open()) as connection:
                rows = connection.execute(
                    """SELECT d.id, d.document_number, d.document_date, d.currency_code,
                              d.subtotal_minor, d.discount_minor, d.extra_cost_minor, d.total_minor,
                              p.display_name AS supplier_name
                       FROM purchase_documents d JOIN parties p ON p.id=d.supplier_id
                       ORDER BY d.id DESC LIMIT ?""", (limit,)
                ).fetchall()
                return {"ok": True, "items": [dict(row) for row in rows]}
        except sqlite3.Error as exc:
            return self._error(exc)

    def get_sales_history(self, limit: int = 100) -> dict[str, Any]:
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 500:
            return self._error(DocumentError("limit must be between 1 and 500"))
        try:
            with closing(self._open()) as connection:
                rows = connection.execute(
                    """SELECT d.id, d.document_number, d.document_date, d.currency_code,
                              d.subtotal_minor, d.discount_minor, d.total_minor,
                              p.display_name AS customer_name
                       FROM sales_documents d LEFT JOIN parties p ON p.id=d.customer_id
                       ORDER BY d.id DESC LIMIT ?""", (limit,)
                ).fetchall()
                return {"ok": True, "items": [dict(row) for row in rows]}
        except sqlite3.Error as exc:
            return self._error(exc)


    def post_purchase_return(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(payload, dict):
            return self._error(ReturnError("purchase return payload must be an object"))
        try:
            with closing(self._open()) as connection:
                return_id = post_purchase_return(
                    connection,
                    purchase_id=payload.get("purchase_id"),
                    document_number=payload.get("document_number"),
                    document_date=payload.get("document_date"),
                    lines=payload.get("lines", []),
                    notes=payload.get("notes", ""),
                )
                return {"ok": True, "return_id": return_id}
        except (ReturnError, sqlite3.Error, TypeError, AttributeError) as exc:
            return self._error(exc)

    def post_sales_return(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(payload, dict):
            return self._error(ReturnError("sales return payload must be an object"))
        try:
            with closing(self._open()) as connection:
                return_id = post_sales_return(
                    connection,
                    sale_id=payload.get("sale_id"),
                    document_number=payload.get("document_number"),
                    document_date=payload.get("document_date"),
                    lines=payload.get("lines", []),
                    notes=payload.get("notes", ""),
                )
                return {"ok": True, "return_id": return_id}
        except (ReturnError, sqlite3.Error, TypeError, AttributeError) as exc:
            return self._error(exc)


    def get_purchase_returnable_lines(self, purchase_id: int) -> dict[str, Any]:
        if isinstance(purchase_id, bool) or not isinstance(purchase_id, int) or purchase_id < 1:
            return self._error(DocumentError("purchase_id must be a positive integer"))
        try:
            with closing(self._open()) as connection:
                document = connection.execute(
                    "SELECT id FROM purchase_documents WHERE id=? AND status='posted'", (purchase_id,)
                ).fetchone()
                if document is None:
                    raise DocumentError("posted purchase not found")
                rows = connection.execute(
                    """SELECT pl.id AS purchase_line_id,pl.variant_id,p.name AS product_name,
                              v.title AS variant_title,pl.quantity_micros,
                              COALESCE(SUM(prl.quantity_micros),0) AS returned_quantity_micros,
                              pl.quantity_micros-COALESCE(SUM(prl.quantity_micros),0) AS available_quantity_micros,
                              pl.unit_cost_minor,pl.discount_minor,pl.landed_cost_minor
                       FROM purchase_lines pl JOIN product_variants v ON v.id=pl.variant_id
                       JOIN products p ON p.id=v.product_id
                       LEFT JOIN purchase_return_lines prl ON prl.purchase_line_id=pl.id
                       WHERE pl.purchase_id=? GROUP BY pl.id ORDER BY pl.id""", (purchase_id,)
                ).fetchall()
                return {"ok": True, "items": [dict(row) for row in rows if row["available_quantity_micros"] > 0]}
        except (DocumentError, sqlite3.Error) as exc:
            return self._error(exc)

    def get_sales_returnable_lines(self, sale_id: int) -> dict[str, Any]:
        if isinstance(sale_id, bool) or not isinstance(sale_id, int) or sale_id < 1:
            return self._error(DocumentError("sale_id must be a positive integer"))
        try:
            with closing(self._open()) as connection:
                document = connection.execute(
                    "SELECT id FROM sales_documents WHERE id=? AND status='posted'", (sale_id,)
                ).fetchone()
                if document is None:
                    raise DocumentError("posted sale not found")
                rows = connection.execute(
                    """SELECT sl.id AS sales_line_id,sl.variant_id,p.name AS product_name,
                              v.title AS variant_title,sl.quantity_micros,sl.line_total_minor,
                              sl.line_cost_total_minor,
                              COALESCE(SUM(srl.quantity_micros),0) AS returned_quantity_micros,
                              sl.quantity_micros-COALESCE(SUM(srl.quantity_micros),0) AS available_quantity_micros
                       FROM sales_lines sl JOIN product_variants v ON v.id=sl.variant_id
                       JOIN products p ON p.id=v.product_id
                       LEFT JOIN sales_return_lines srl ON srl.sales_line_id=sl.id
                       WHERE sl.sale_id=? GROUP BY sl.id ORDER BY sl.id""", (sale_id,)
                ).fetchall()
                return {"ok": True, "items": [dict(row) for row in rows if row["available_quantity_micros"] > 0]}
        except (DocumentError, sqlite3.Error) as exc:
            return self._error(exc)


    def get_purchase_return_history(self, limit: int = 100) -> dict[str, Any]:
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 500:
            return self._error(DocumentError("limit must be between 1 and 500"))
        try:
            with closing(self._open()) as connection:
                rows = connection.execute(
                    """SELECT r.id,r.document_number,r.document_date,r.total_credit_minor,
                              p.document_number AS purchase_number,party.display_name AS supplier_name
                       FROM purchase_returns r JOIN purchase_documents p ON p.id=r.purchase_id
                       JOIN parties party ON party.id=r.supplier_id
                       ORDER BY r.id DESC LIMIT ?""", (limit,)
                ).fetchall()
                return {"ok": True, "items": [dict(row) for row in rows]}
        except sqlite3.Error as exc:
            return self._error(exc)

    def get_sales_return_history(self, limit: int = 100) -> dict[str, Any]:
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 500:
            return self._error(DocumentError("limit must be between 1 and 500"))
        try:
            with closing(self._open()) as connection:
                rows = connection.execute(
                    """SELECT r.id,r.document_number,r.document_date,r.refund_total_minor,
                              s.document_number AS sale_number,p.display_name AS customer_name
                       FROM sales_returns r JOIN sales_documents s ON s.id=r.sale_id
                       LEFT JOIN parties p ON p.id=r.customer_id
                       ORDER BY r.id DESC LIMIT ?""", (limit,)
                ).fetchall()
                return {"ok": True, "items": [dict(row) for row in rows]}
        except sqlite3.Error as exc:
            return self._error(exc)


    def post_expense(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(payload, dict):
            return self._error(FinanceError("expense payload must be an object"))
        try:
            with closing(self._open()) as connection:
                expense_id = record_expense(
                    connection, amount_minor=payload.get("amount_minor"),
                    currency_code=payload.get("currency_code", "IRR"),
                    occurred_on=payload.get("occurred_on"),
                    description=payload.get("description"),
                    party_id=payload.get("party_id"),
                    account_id=payload.get("account_id"),
                )
                return {"ok": True, "expense_id": expense_id}
        except (FinanceError, sqlite3.Error, TypeError, AttributeError) as exc:
            return self._error(exc)



    def post_settlement(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(payload, dict):
            return self._error(FinanceError("settlement payload must be an object"))
        try:
            with closing(self._open()) as connection:
                settlement_id = record_settlement(
                    connection, transaction_type=payload.get("transaction_type"),
                    party_id=payload.get("party_id"), account_id=payload.get("account_id"),
                    amount_minor=payload.get("amount_minor"),
                    currency_code=payload.get("currency_code", "IRR"),
                    occurred_on=payload.get("occurred_on"),
                    description=payload.get("description"),
                )
                return {"ok": True, "settlement_id": settlement_id}
        except (FinanceError, sqlite3.Error, TypeError, AttributeError) as exc:
            return self._error(exc)

    def get_expense_history(self, limit: int = 100) -> dict[str, Any]:
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 500:
            return self._error(DocumentError("limit must be between 1 and 500"))
        try:
            with closing(self._open()) as connection:
                rows = connection.execute(
                    """SELECT id,amount_minor,currency_code,description,occurred_at
                       FROM financial_transactions WHERE transaction_type='expense'
                       ORDER BY id DESC LIMIT ?""", (limit,)
                ).fetchall()
                return {"ok": True, "items": [dict(row) for row in rows]}
        except sqlite3.Error as exc:
            return self._error(exc)

    def get_financial_summary(
        self, start_date: str = "0001-01-01", end_date: str = "9999-12-31",
        currency_code: str = "IRR",
    ) -> dict[str, Any]:
        try:
            from datetime import date
            if not isinstance(start_date, str) or not isinstance(end_date, str):
                raise DocumentError("start_date and end_date must use YYYY-MM-DD format")
            date.fromisoformat(start_date)
            date.fromisoformat(end_date)
            if start_date > end_date:
                raise DocumentError("start_date cannot be after end_date")
            if not isinstance(currency_code, str) or len(currency_code) != 3 or not currency_code.isalpha():
                raise DocumentError("currency_code must be a 3-letter code")
            with closing(self._open()) as connection:
                tx = connection.execute(
                    """SELECT
                       COALESCE(SUM(CASE WHEN transaction_type='income' THEN amount_minor ELSE 0 END),0) AS income_minor,
                       COALESCE(SUM(CASE WHEN transaction_type='refund' THEN amount_minor ELSE 0 END),0) AS refunds_minor,
                       COALESCE(SUM(CASE WHEN transaction_type='expense' THEN amount_minor ELSE 0 END),0) AS expenses_minor,
                       COALESCE(SUM(CASE WHEN transaction_type='collection' THEN amount_minor ELSE 0 END),0) AS collections_minor,
                       COALESCE(SUM(CASE WHEN transaction_type='payment' THEN amount_minor ELSE 0 END),0) AS payments_minor,
                       COALESCE(SUM(CASE WHEN transaction_type='refund' AND account_id IS NOT NULL THEN amount_minor
                                         WHEN transaction_type='adjustment' AND source_type='sales_return_refund_settlement' THEN amount_minor
                                         ELSE 0 END),0) AS cash_refunds_minor,
                       COALESCE(SUM(CASE WHEN transaction_type='adjustment' AND source_type='sales_return_refund_settlement' THEN amount_minor ELSE 0 END),0) AS refund_settlements_minor,
                       COALESCE(SUM(CASE WHEN transaction_type='payable' THEN amount_minor ELSE 0 END),0) AS payables_minor,
                       COALESCE(SUM(CASE WHEN transaction_type='receivable' THEN amount_minor ELSE 0 END),0) AS receivables_minor,
                       COALESCE(SUM(CASE WHEN transaction_type='adjustment' AND source_type='purchase_return' THEN amount_minor ELSE 0 END),0) AS purchase_credits_minor
                       FROM financial_transactions
                       WHERE currency_code=? AND substr(occurred_at,1,10) BETWEEN ? AND ?""",
                    (currency_code.upper(), start_date, end_date),
                ).fetchone()
                sold_cogs = connection.execute(
                    """SELECT COALESCE(SUM(sl.line_cost_total_minor),0) AS amount
                       FROM sales_lines sl JOIN sales_documents sd ON sd.id=sl.sale_id
                       WHERE sd.currency_code=? AND sd.document_date BETWEEN ? AND ?""",
                    (currency_code.upper(), start_date, end_date),
                ).fetchone()["amount"]
                returned_cogs = connection.execute(
                    """SELECT COALESCE(SUM(srl.cogs_reversed_minor),0) AS amount
                       FROM sales_return_lines srl JOIN sales_returns sr ON sr.id=srl.return_id
                       JOIN sales_documents sd ON sd.id=sr.sale_id
                       WHERE sd.currency_code=? AND sr.document_date BETWEEN ? AND ?""",
                    (currency_code.upper(), start_date, end_date),
                ).fetchone()["amount"]
                variance = connection.execute(
                    """SELECT COALESCE(SUM(prl.variance_minor),0) AS amount
                       FROM purchase_return_lines prl JOIN purchase_returns pr ON pr.id=prl.return_id
                       JOIN purchase_documents pd ON pd.id=pr.purchase_id
                       WHERE pd.currency_code=? AND pr.document_date BETWEEN ? AND ?""",
                    (currency_code.upper(), start_date, end_date),
                ).fetchone()["amount"]
                inventory = connection.execute(
                    "SELECT COALESCE(SUM(inventory_value_minor),0) FROM variant_inventory_valuation"
                ).fetchone()[0]
                inventory_adjustments = connection.execute(
                    """SELECT COALESCE(SUM(CASE WHEN quantity_delta_micros<0 THEN value_minor ELSE 0 END),0) AS loss_minor,
                              COALESCE(SUM(CASE WHEN quantity_delta_micros>0 THEN value_minor ELSE 0 END),0) AS gain_minor
                       FROM inventory_adjustments WHERE occurred_at BETWEEN ? AND ?""",
                    (start_date, end_date),
                ).fetchone()
                data = dict(tx)
                data["cogs_minor"] = int(sold_cogs) - int(returned_cogs)
                data["purchase_return_variance_minor"] = int(variance)
                data["inventory_loss_minor"] = int(inventory_adjustments["loss_minor"])
                data["inventory_gain_minor"] = int(inventory_adjustments["gain_minor"])
                data["net_revenue_minor"] = int(data["income_minor"]) - int(data["refunds_minor"])
                data["net_profit_minor"] = data["net_revenue_minor"] - data["cogs_minor"] - int(data["expenses_minor"]) - int(variance) - data["inventory_loss_minor"] + data["inventory_gain_minor"]
                data["cash_in_minor"] = int(data["collections_minor"])
                data["cash_out_minor"] = int(data["payments_minor"]) + int(data["cash_refunds_minor"]) + int(data["expenses_minor"])
                data["open_payables_minor"] = int(data["payables_minor"]) - int(data["payments_minor"]) - int(data["purchase_credits_minor"])
                data["open_receivables_minor"] = int(data["receivables_minor"]) - int(data["collections_minor"]) - int(data["refunds_minor"]) + int(data["refund_settlements_minor"])
                data["inventory_value_minor"] = int(inventory)
                return {"ok": True, "summary": data}
        except (DocumentError, ValueError, sqlite3.Error) as exc:
            return self._error(exc)


    def create_account(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(payload, dict):
            return self._error(FinanceError("account payload must be an object"))
        try:
            with closing(self._open()) as connection:
                account_id = create_financial_account(
                    connection, account_name=payload.get("account_name"),
                    account_type=payload.get("account_type"),
                    currency_code=payload.get("currency_code", "IRR"),
                    opening_balance_minor=payload.get("opening_balance_minor", 0),
                )
                return {"ok": True, "account_id": account_id}
        except (FinanceError, sqlite3.Error, TypeError, AttributeError) as exc:
            return self._error(exc)

    def get_accounts(self, currency_code: str = "IRR") -> dict[str, Any]:
        if not isinstance(currency_code, str) or len(currency_code) != 3 or not currency_code.isalpha():
            return self._error(FinanceError("currency_code must be a 3-letter code"))
        try:
            with closing(self._open()) as connection:
                rows = connection.execute(
                    """SELECT a.id,a.account_name,a.account_type,a.currency_code,
                              a.opening_balance_minor,a.is_active,
                              a.opening_balance_minor+COALESCE(SUM(
                                CASE WHEN f.transaction_type='collection' THEN f.amount_minor
                                     WHEN f.transaction_type IN ('payment','expense','refund') THEN -f.amount_minor
                                     WHEN f.transaction_type='adjustment' AND f.source_type='sales_return_refund_settlement' THEN -f.amount_minor
                                     ELSE 0 END),0) AS balance_minor
                       FROM financial_accounts a LEFT JOIN financial_transactions f ON f.account_id=a.id
                       WHERE a.currency_code=? GROUP BY a.id ORDER BY a.is_active DESC,a.account_name""",
                    (currency_code.upper(),),
                ).fetchall()
                return {"ok": True, "items": [dict(row) for row in rows]}
        except sqlite3.Error as exc:
            return self._error(exc)

    def get_party_balances(self, currency_code: str = "IRR") -> dict[str, Any]:
        if not isinstance(currency_code, str) or len(currency_code) != 3 or not currency_code.isalpha():
            return self._error(DocumentError("currency_code must be a 3-letter code"))
        try:
            with closing(self._open()) as connection:
                rows = connection.execute(
                    """SELECT p.id,p.display_name,p.party_type,
                       COALESCE(SUM(CASE WHEN f.transaction_type='payable' THEN f.amount_minor
                                         WHEN f.transaction_type='payment' THEN -f.amount_minor
                                         WHEN f.transaction_type='adjustment' AND f.source_type='purchase_return' THEN -f.amount_minor
                                         ELSE 0 END),0) AS supplier_balance_minor,
                       COALESCE(SUM(CASE WHEN f.transaction_type='receivable' THEN f.amount_minor
                                         WHEN f.transaction_type='collection' THEN -f.amount_minor
                                         WHEN f.transaction_type='refund' AND f.source_type='sales_return' THEN -f.amount_minor
                                         WHEN f.transaction_type='adjustment' AND f.source_type='sales_return_refund_settlement' THEN f.amount_minor
                                         ELSE 0 END),0) AS customer_balance_minor
                       FROM parties p LEFT JOIN financial_transactions f ON f.party_id=p.id AND f.currency_code=?
                       WHERE p.is_active=1 GROUP BY p.id ORDER BY p.display_name,p.id""",
                    (currency_code.upper(),),
                ).fetchall()
                return {"ok": True, "items": [dict(row) for row in rows]}
        except sqlite3.Error as exc:
            return self._error(exc)


    def post_inventory_adjustment(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(payload, dict):
            return self._error(InventoryError("adjustment payload must be an object"))
        try:
            with closing(self._open()) as connection:
                adjustment_id = post_inventory_adjustment(
                    connection, variant_id=payload.get("variant_id"),
                    quantity_delta_micros=payload.get("quantity_delta_micros"),
                    reason=payload.get("reason"),
                    occurred_on=payload.get("occurred_on"),
                    unit_cost_minor=payload.get("unit_cost_minor"),
                )
                return {"ok": True, "adjustment_id": adjustment_id}
        except (InventoryError, sqlite3.Error, TypeError, AttributeError) as exc:
            return self._error(exc)

    def get_stock_movements(self, limit: int = 200) -> dict[str, Any]:
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 1000:
            return self._error(InventoryError("limit must be between 1 and 1000"))
        try:
            with closing(self._open()) as connection:
                rows = connection.execute(
                    """SELECT sm.id,sm.variant_id,p.name AS product_name,v.title AS variant_title,
                              sm.quantity_delta_micros,sm.movement_type,sm.source_type,sm.source_id,
                              sm.unit_cost_snapshot_minor,sm.occurred_at,
                              ia.reason AS adjustment_reason
                       FROM stock_movements sm JOIN product_variants v ON v.id=sm.variant_id
                       JOIN products p ON p.id=v.product_id
                       LEFT JOIN inventory_adjustments ia ON ia.source_id=sm.source_id
                       ORDER BY sm.id DESC LIMIT ?""", (limit,)
                ).fetchall()
                return {"ok": True, "items": [dict(row) for row in rows]}
        except sqlite3.Error as exc:
            return self._error(exc)

    def get_inventory_summary(self) -> dict[str, Any]:
        try:
            with closing(self._open()) as connection:
                row = connection.execute(
                    """SELECT COUNT(*) AS variant_count,
                              COALESCE(SUM(quantity_micros),0) AS quantity_micros,
                              COALESCE(SUM(inventory_value_minor),0) AS inventory_value_minor
                       FROM variant_inventory_valuation"""
                ).fetchone()
                return {"ok": True, "summary": dict(row)}
        except sqlite3.Error as exc:
            return self._error(exc)


    def get_reports(self, start_date: str, end_date: str, currency_code: str = "IRR") -> dict[str, Any]:
        try:
            from datetime import date
            if not isinstance(start_date, str) or not isinstance(end_date, str):
                raise DocumentError("report dates must use YYYY-MM-DD format")
            date.fromisoformat(start_date)
            date.fromisoformat(end_date)
            if start_date > end_date:
                raise DocumentError("start_date cannot be after end_date")
            if not isinstance(currency_code, str) or len(currency_code) != 3 or not currency_code.isalpha():
                raise DocumentError("currency_code must be a 3-letter code")
            with closing(self._open()) as connection:
                currency = currency_code.upper()
                sales = connection.execute(
                    """SELECT COUNT(*) AS document_count,
                              COALESCE(SUM(total_minor),0) AS gross_sales_minor,
                              COALESCE(SUM(discount_minor),0) AS discounts_minor
                       FROM sales_documents WHERE status='posted' AND currency_code=?
                       AND document_date BETWEEN ? AND ?""", (currency, start_date, end_date)
                ).fetchone()
                sales_returns = connection.execute(
                    """SELECT COUNT(*) AS document_count,COALESCE(SUM(refund_total_minor),0) AS refund_minor
                       FROM sales_returns r JOIN sales_documents s ON s.id=r.sale_id
                       WHERE s.currency_code=? AND r.document_date BETWEEN ? AND ?""",
                    (currency, start_date, end_date),
                ).fetchone()
                sales_cogs = connection.execute(
                    """SELECT COALESCE(SUM(sl.line_cost_total_minor),0) AS amount,
                              COALESCE(SUM(sl.quantity_micros),0) AS quantity
                       FROM sales_lines sl JOIN sales_documents s ON s.id=sl.sale_id
                       WHERE s.currency_code=? AND s.document_date BETWEEN ? AND ?""",
                    (currency, start_date, end_date),
                ).fetchone()
                cogs_returned = connection.execute(
                    """SELECT COALESCE(SUM(cogs_reversed_minor),0) AS amount,
                              COALESCE(SUM(quantity_micros),0) AS quantity
                       FROM sales_return_lines r JOIN sales_returns d ON d.id=r.return_id
                       JOIN sales_documents s ON s.id=d.sale_id
                       WHERE s.currency_code=? AND d.document_date BETWEEN ? AND ?""",
                    (currency, start_date, end_date),
                ).fetchone()
                purchases = connection.execute(
                    """SELECT COUNT(*) AS document_count,COALESCE(SUM(total_minor),0) AS total_minor,
                              COALESCE(SUM(extra_cost_minor),0) AS extra_cost_minor
                       FROM purchase_documents WHERE status='posted' AND currency_code=?
                       AND document_date BETWEEN ? AND ?""", (currency, start_date, end_date)
                ).fetchone()
                purchase_returns = connection.execute(
                    """SELECT COUNT(*) AS document_count,COALESCE(SUM(total_credit_minor),0) AS credit_minor
                       FROM purchase_returns r JOIN purchase_documents p ON p.id=r.purchase_id
                       WHERE p.currency_code=? AND r.document_date BETWEEN ? AND ?""",
                    (currency, start_date, end_date),
                ).fetchone()
                top = connection.execute(
                    """SELECT p.name AS product_name,v.title AS variant_title,
                              SUM(sl.quantity_micros) AS quantity_sold_micros,
                              SUM(sl.line_total_minor) AS sales_minor,
                              SUM(sl.line_cost_total_minor) AS cogs_minor
                       FROM sales_lines sl JOIN sales_documents s ON s.id=sl.sale_id
                       JOIN product_variants v ON v.id=sl.variant_id
                       JOIN products p ON p.id=v.product_id
                       WHERE s.status='posted' AND s.currency_code=? AND s.document_date BETWEEN ? AND ?
                       GROUP BY v.id ORDER BY sales_minor DESC LIMIT 10""",
                    (currency, start_date, end_date),
                ).fetchall()
                financial = self.get_financial_summary(start_date, end_date, currency)
                if not financial.get("ok"):
                    raise DocumentError(financial.get("error", "financial summary unavailable"))
                net_sales = int(sales["gross_sales_minor"]) - int(sales_returns["refund_minor"])
                net_cogs = int(sales_cogs["amount"]) - int(cogs_returned["amount"])
                return {"ok": True, "sales": {
                    **dict(sales), "returns_count": int(sales_returns["document_count"]),
                    "refund_minor": int(sales_returns["refund_minor"]), "net_sales_minor": net_sales,
                    "cogs_minor": net_cogs, "gross_profit_minor": net_sales - net_cogs,
                    "units_sold_micros": int(sales_cogs["quantity"]),
                    "units_returned_micros": int(cogs_returned["quantity"]),
                }, "purchases": {
                    **dict(purchases), "returns_count": int(purchase_returns["document_count"]),
                    "return_credit_minor": int(purchase_returns["credit_minor"]),
                    "net_purchase_cost_minor": int(purchases["total_minor"]) - int(purchase_returns["credit_minor"]),
                }, "financial": financial["summary"], "top_products": [dict(row) for row in top]}
        except (DocumentError, ValueError, sqlite3.Error) as exc:
            return self._error(exc)

    def get_inventory_report(self) -> dict[str, Any]:
        try:
            with closing(self._open()) as connection:
                rows = connection.execute(
                    """SELECT p.name AS product_name,v.title AS variant_title,v.id AS variant_id,
                              COALESCE(s.quantity_micros,0) AS quantity_micros,
                              COALESCE(s.inventory_value_minor,0) AS inventory_value_minor,
                              CASE WHEN COALESCE(s.quantity_micros,0)>0
                                   THEN (2*COALESCE(s.inventory_value_minor,0)*1000000+s.quantity_micros)/(2*s.quantity_micros)
                                   ELSE 0 END AS average_cost_minor
                       FROM product_variants v JOIN products p ON p.id=v.product_id
                       LEFT JOIN variant_inventory_valuation s ON s.variant_id=v.id
                       WHERE p.is_active=1 AND v.is_active=1 ORDER BY p.name,v.title"""
                ).fetchall()
                return {"ok": True, "items": [dict(row) for row in rows],
                        "summary": {"variant_count": len(rows),
                                    "quantity_micros": sum(int(x["quantity_micros"]) for x in rows),
                                    "inventory_value_minor": sum(int(x["inventory_value_minor"]) for x in rows)}}
        except sqlite3.Error as exc:
            return self._error(exc)

    def get_dashboard_summary(self, report_date: str | None = None) -> dict[str, Any]:
        try:
            from datetime import date
            day = report_date or date.today().isoformat()
            date.fromisoformat(day)
            with closing(self._open()) as connection:
                sales = connection.execute(
                    "SELECT COUNT(*) AS count,COALESCE(SUM(total_minor),0) AS total FROM sales_documents WHERE status='posted' AND document_date=?",
                    (day,),
                ).fetchone()
                purchases = connection.execute(
                    "SELECT COUNT(*) AS count,COALESCE(SUM(total_minor),0) AS total FROM purchase_documents WHERE status='posted' AND document_date=?",
                    (day,),
                ).fetchone()
                recent = connection.execute(
                    """SELECT s.id,s.document_number,s.document_date,s.total_minor,
                              COALESCE(p.display_name,'مشتری گذری') AS party_name
                       FROM sales_documents s LEFT JOIN parties p ON p.id=s.customer_id
                       WHERE s.status='posted' ORDER BY s.id DESC LIMIT 5"""
                ).fetchall()
                stock = connection.execute(
                    """SELECT COALESCE(SUM(quantity_micros),0) AS quantity_micros,
                              COALESCE(SUM(inventory_value_minor),0) AS inventory_value_minor
                       FROM variant_inventory_valuation"""
                ).fetchone()
                return {"ok": True, "date": day, "sales_count": int(sales["count"]),
                        "sales_total_minor": int(sales["total"]),
                        "purchase_count": int(purchases["count"]),
                        "purchase_total_minor": int(purchases["total"]),
                        "inventory": dict(stock), "recent_sales": [dict(x) for x in recent]}
        except (ValueError, sqlite3.Error) as exc:
            return self._error(exc)

    def get_inventory_valuation(self, variant_id: int) -> dict[str, Any]:
        if isinstance(variant_id, bool) or not isinstance(variant_id, int) or variant_id < 1:
            return self._error(DocumentError("variant_id must be a positive integer"))
        try:
            with self._open() as connection:
                row = connection.execute(
                    """SELECT quantity_micros, inventory_value_minor FROM variant_inventory_valuation
                       WHERE variant_id=?""", (variant_id,)
                ).fetchone()
                if row is None:
                    if not connection.execute("SELECT 1 FROM product_variants WHERE id=?", (variant_id,)).fetchone():
                        raise DocumentError("variant not found")
                    return {"ok": True, "quantity_micros": 0, "inventory_value_minor": 0,
                            "average_unit_cost_minor": 0}
                quantity = int(row["quantity_micros"])
                value = int(row["inventory_value_minor"])
                average = (2 * value * 1_000_000 + quantity) // (2 * quantity) if quantity else 0
                return {"ok": True, "quantity_micros": quantity,
                        "inventory_value_minor": value, "average_unit_cost_minor": average}
        except (DocumentError, sqlite3.Error) as exc:
            return self._error(exc)
