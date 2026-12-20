from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone


class CatalogError(ValueError):
    """Invalid or conflicting catalog operation."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _required_text(value: str, field: str) -> str:
    normalized = value.strip() if isinstance(value, str) else ""
    if not normalized:
        raise CatalogError(f"{field} is required")
    return normalized


def create_product(
    connection: sqlite3.Connection,
    *,
    name: str,
    sku: str | None = None,
    category_id: int | None = None,
    description: str = "",
) -> int:
    name = _required_text(name, "name")
    sku = sku.strip() if sku else None
    now = _now()
    with connection:
        cursor = connection.execute(
            """INSERT INTO products(sku, name, category_id, description, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (sku, name, category_id, description.strip(), now, now),
        )
        product_id = int(cursor.lastrowid)
        connection.execute(
            """INSERT INTO audit_log(event_type, entity_type, entity_id, event_payload, created_at)
               VALUES ('created', 'product', ?, ?, ?)""",
            (str(product_id), json.dumps({"name": name, "sku": sku}, ensure_ascii=False), now),
        )
    return product_id


def update_product(
    connection: sqlite3.Connection,
    product_id: int,
    *,
    name: str,
    sku: str | None = None,
    category_id: int | None = None,
    description: str = "",
    is_active: bool = True,
) -> None:
    name = _required_text(name, "name")
    sku = sku.strip() if sku else None
    now = _now()
    with connection:
        cursor = connection.execute(
            """UPDATE products SET sku=?, name=?, category_id=?, description=?,
               is_active=?, updated_at=? WHERE id=?""",
            (sku, name, category_id, description.strip(), int(is_active), now, product_id),
        )
        if cursor.rowcount != 1:
            raise CatalogError("product not found")
        connection.execute(
            """INSERT INTO audit_log(event_type, entity_type, entity_id, event_payload, created_at)
               VALUES ('updated', 'product', ?, ?, ?)""",
            (str(product_id), json.dumps({"name": name, "sku": sku, "is_active": is_active},
                                         ensure_ascii=False), now),
        )


def create_variant(
    connection: sqlite3.Connection,
    product_id: int,
    *,
    title: str = "",
    variant_code: str | None = None,
    attributes: dict[str, str] | None = None,
    purchase_price_minor: int = 0,
    sale_price_minor: int = 0,
) -> int:
    if purchase_price_minor < 0 or sale_price_minor < 0:
        raise CatalogError("prices cannot be negative")
    if attributes is not None and not all(
        isinstance(key, str) and isinstance(value, str)
        for key, value in attributes.items()
    ):
        raise CatalogError("variant attributes must be string pairs")
    now = _now()
    with connection:
        if not connection.execute(
            "SELECT 1 FROM products WHERE id=? AND is_active=1", (product_id,)
        ).fetchone():
            raise CatalogError("active product not found")
        cursor = connection.execute(
            """INSERT INTO product_variants(
               product_id, variant_code, title, attributes_json, purchase_price_minor,
               sale_price_minor, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (product_id, variant_code.strip() if variant_code else None, title.strip(),
             json.dumps(attributes or {}, ensure_ascii=False, sort_keys=True),
             purchase_price_minor, sale_price_minor, now, now),
        )
        variant_id = int(cursor.lastrowid)
        connection.execute(
            """INSERT INTO audit_log(event_type, entity_type, entity_id, event_payload, created_at)
               VALUES ('created', 'product_variant', ?, ?, ?)""",
            (str(variant_id), json.dumps({"product_id": product_id, "title": title},
                                         ensure_ascii=False), now),
        )
    return variant_id


def assign_barcode(
    connection: sqlite3.Connection,
    variant_id: int,
    barcode: str,
    *,
    symbology: str,
) -> int:
    barcode = _required_text(barcode, "barcode")
    symbology = _required_text(symbology, "symbology")
    now = _now()
    with connection:
        if not connection.execute(
            "SELECT 1 FROM product_variants WHERE id=?", (variant_id,)
        ).fetchone():
            raise CatalogError("variant not found")
        cursor = connection.execute(
            """INSERT INTO barcode_registry(variant_id, barcode, symbology, created_at)
               VALUES (?, ?, ?, ?)""",
            (variant_id, barcode, symbology, now),
        )
        barcode_id = int(cursor.lastrowid)
        connection.execute(
            """INSERT INTO audit_log(event_type, entity_type, entity_id, event_payload, created_at)
               VALUES ('barcode_assigned', 'product_variant', ?, ?, ?)""",
            (str(variant_id), json.dumps({"barcode": barcode, "symbology": symbology},
                                         ensure_ascii=False), now),
        )
    return barcode_id


def retire_barcode(connection: sqlite3.Connection, barcode_id: int) -> None:
    now = _now()
    with connection:
        cursor = connection.execute(
            "UPDATE barcode_registry SET retired_at=? WHERE id=? AND retired_at IS NULL",
            (now, barcode_id),
        )
        if cursor.rowcount != 1:
            raise CatalogError("active barcode not found")
        connection.execute(
            """INSERT INTO audit_log(event_type, entity_type, entity_id, event_payload, created_at)
               VALUES ('barcode_retired', 'barcode', ?, '{}', ?)""",
            (str(barcode_id), now),
        )


def find_variant_by_barcode(connection: sqlite3.Connection, barcode: str):
    return connection.execute(
        """SELECT v.id AS variant_id, v.product_id, v.variant_code, v.title AS variant_title,
                  v.purchase_price_minor, v.sale_price_minor, p.name AS product_name,
                  b.barcode, b.symbology
           FROM barcode_registry b
           JOIN product_variants v ON v.id=b.variant_id
           JOIN products p ON p.id=v.product_id
           WHERE b.barcode=? AND b.retired_at IS NULL
             AND v.is_active=1 AND p.is_active=1""",
        (barcode.strip(),),
    ).fetchone()


def get_stock_on_hand(connection: sqlite3.Connection, variant_id: int) -> int:
    row = connection.execute(
        "SELECT COALESCE(SUM(quantity_delta_micros), 0) AS quantity "
        "FROM stock_movements WHERE variant_id=?",
        (variant_id,),
    ).fetchone()
    if row is None:
        raise CatalogError("variant not found")
    if not connection.execute(
        "SELECT 1 FROM product_variants WHERE id=?", (variant_id,)
    ).fetchone():
        raise CatalogError("variant not found")
    return int(row["quantity"])
