from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timezone


class CatalogError(ValueError):
    """Invalid or conflicting catalog operation."""


SUPPORTED_BARCODE_SYMBOLOGIES = frozenset({"EAN13", "EAN8", "UPCA", "CODE128", "QR"})


def _validate_symbology(value: str) -> str:
    normalized = _required_text(value, "symbology").upper()
    if normalized not in SUPPORTED_BARCODE_SYMBOLOGIES:
        raise CatalogError("unsupported barcode symbology")
    return normalized


def _normalize_barcode(value: str, symbology: str) -> str:
    if symbology not in {"EAN13", "EAN8", "UPCA"}:
        return value
    data_length, full_length = {"EAN13": (12, 13), "EAN8": (7, 8), "UPCA": (11, 12)}[symbology]
    if not value.isdigit() or len(value) not in {data_length, full_length}:
        raise CatalogError(f"{symbology} requires {data_length} data digits or a valid full code")
    data = value[:data_length]
    weights = (3, 1) if symbology in {"EAN8", "UPCA"} else (1, 3)
    checksum = (10 - sum(int(digit) * weights[index % 2] for index, digit in enumerate(data)) % 10) % 10
    if len(value) == full_length:
        if checksum != int(value[-1]):
            raise CatalogError(f"{symbology} check digit is invalid")
        return value
    return data + str(checksum)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _unique_internal_code(connection: sqlite3.Connection, variant_id: int) -> str:
    base = f"VRG-SKU-{variant_id:08d}"
    candidate = base
    suffix = 1
    while connection.execute(
        """SELECT 1 FROM product_variants WHERE variant_code=?
           UNION ALL SELECT 1 FROM barcode_registry WHERE barcode=? LIMIT 1""",
        (candidate, candidate),
    ).fetchone():
        candidate = f"{base}-{suffix}"
        suffix += 1
    return candidate


def _identifier_conflicts(
    connection: sqlite3.Connection, value: str, *, exclude_variant_id: int | None = None
) -> bool:
    if connection.execute(
        "SELECT 1 FROM barcode_registry WHERE barcode=? LIMIT 1", (value,)
    ).fetchone():
        return True
    if exclude_variant_id is None:
        return connection.execute(
            "SELECT 1 FROM product_variants WHERE variant_code=? LIMIT 1", (value,)
        ).fetchone() is not None
    return connection.execute(
        "SELECT 1 FROM product_variants WHERE variant_code=? AND id<>? LIMIT 1",
        (value, exclude_variant_id),
    ).fetchone() is not None


def _unique_internal_barcode(connection: sqlite3.Connection, variant_id: int) -> str:
    base = f"VRG-BC-{variant_id:08d}"
    candidate = base
    suffix = 1
    while _identifier_conflicts(connection, candidate):
        candidate = f"{base}-{suffix}"
        suffix += 1
    return candidate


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
    normalized_code = variant_code.strip() if variant_code and variant_code.strip() else None
    if normalized_code and _identifier_conflicts(connection, normalized_code):
        raise CatalogError("variant code is already used by another barcode or variant")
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
            (product_id, normalized_code, title.strip(),
             json.dumps(attributes or {}, ensure_ascii=False, sort_keys=True),
             purchase_price_minor, sale_price_minor, now, now),
        )
        variant_id = int(cursor.lastrowid)
        if not variant_code or not variant_code.strip():
            variant_code = _unique_internal_code(connection, variant_id)
            connection.execute(
                "UPDATE product_variants SET variant_code=? WHERE id=?",
                (variant_code, variant_id),
            )
        internal_barcode = _unique_internal_barcode(connection, variant_id)
        connection.execute(
            """INSERT INTO barcode_registry(variant_id,barcode,symbology,created_at)
               VALUES(?,?, 'CODE128', ?)""",
            (variant_id, internal_barcode, now),
        )
        connection.execute(
            """INSERT INTO audit_log(event_type, entity_type, entity_id, event_payload, created_at)
               VALUES ('created', 'product_variant', ?, ?, ?)""",
            (str(variant_id), json.dumps({"product_id": product_id, "title": title,
                                         "variant_code": variant_code,
                                         "internal_barcode": internal_barcode},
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
    symbology = _validate_symbology(symbology)
    barcode = _normalize_barcode(barcode, symbology)
    now = _now()
    with connection:
        if not connection.execute(
            "SELECT 1 FROM product_variants WHERE id=?", (variant_id,)
        ).fetchone():
            raise CatalogError("variant not found")
        if _identifier_conflicts(connection, barcode):
            raise CatalogError("barcode is already used by another barcode or variant code")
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



def create_product_bundle(
    connection: sqlite3.Connection, *, name: str, sku: str | None = None,
    category_id: int | None = None, description: str = "",
    variant_title: str = "اصلی", variant_code: str | None = None,
    attributes: dict[str, str] | None = None,
    purchase_price_minor: int = 0, sale_price_minor: int = 0,
    barcode: str | None = None, symbology: str = "EAN13",
) -> tuple[int, int, int | None]:
    name = _required_text(name, "name")
    if isinstance(purchase_price_minor, bool) or not isinstance(purchase_price_minor, int) or purchase_price_minor < 0:
        raise CatalogError("purchase_price_minor must be a non-negative integer")
    if isinstance(sale_price_minor, bool) or not isinstance(sale_price_minor, int) or sale_price_minor < 0:
        raise CatalogError("sale_price_minor must be a non-negative integer")
    if attributes is not None and not all(
        isinstance(k, str) and isinstance(v, str) for k, v in attributes.items()
    ):
        raise CatalogError("variant attributes must be string pairs")
    normalized_code = variant_code.strip() if variant_code and variant_code.strip() else None
    if normalized_code and _identifier_conflicts(connection, normalized_code):
        raise CatalogError("variant code is already used by another barcode or variant")
    if barcode:
        barcode = _required_text(barcode, "barcode")
        symbology = _validate_symbology(symbology)
        barcode = _normalize_barcode(barcode, symbology)
        if _identifier_conflicts(connection, barcode):
            raise CatalogError("barcode is already used by another barcode or variant code")
    now = _now()
    connection.execute("BEGIN IMMEDIATE")
    try:
        if category_id is not None and not connection.execute(
            "SELECT 1 FROM product_categories WHERE id=? AND is_active=1", (category_id,)
        ).fetchone():
            raise CatalogError("active category not found")
        product_cursor = connection.execute(
            """INSERT INTO products(sku,name,category_id,description,created_at,updated_at)
               VALUES(?,?,?,?,?,?)""",
            (sku.strip() if sku else None, name, category_id,
             description.strip() if isinstance(description, str) else "", now, now),
        )
        product_id = int(product_cursor.lastrowid)
        variant_cursor = connection.execute(
            """INSERT INTO product_variants(product_id,variant_code,title,attributes_json,
               purchase_price_minor,sale_price_minor,created_at,updated_at)
               VALUES(?,?,?,?,?,?,?,?)""",
            (product_id, normalized_code,
             _required_text(variant_title, "variant_title"),
             json.dumps(attributes or {}, ensure_ascii=False, sort_keys=True),
             purchase_price_minor, sale_price_minor, now, now),
        )
        variant_id = int(variant_cursor.lastrowid)
        final_variant_code = normalized_code if normalized_code else _unique_internal_code(connection, variant_id)
        connection.execute(
            "UPDATE product_variants SET variant_code=? WHERE id=?",
            (final_variant_code, variant_id),
        )
        barcode_id = None
        if barcode:
            barcode_cursor = connection.execute(
                "INSERT INTO barcode_registry(variant_id,barcode,symbology,created_at) VALUES(?,?,?,?)",
                (variant_id, barcode, symbology, now),
            )
            barcode_id = int(barcode_cursor.lastrowid)
        internal_barcode = _unique_internal_barcode(connection, variant_id)
        internal_cursor = connection.execute(
            "INSERT INTO barcode_registry(variant_id,barcode,symbology,created_at) VALUES(?,?,?,?)",
            (variant_id, internal_barcode, "CODE128", now),
        )
        if barcode_id is None:
            barcode_id = int(internal_cursor.lastrowid)
        connection.execute(
            """INSERT INTO audit_log(event_type,entity_type,entity_id,event_payload,created_at)
               VALUES('product_bundle_created','product',?,?,?)""",
            (str(product_id), json.dumps({"name": name, "variant_id": variant_id,
             "barcode_id": barcode_id}, ensure_ascii=False), now),
        )
        connection.commit()
        return product_id, variant_id, barcode_id
    except (sqlite3.Error, CatalogError) as exc:
        connection.rollback()
        if isinstance(exc, CatalogError):
            raise
        raise CatalogError(str(exc)) from exc



def create_product_with_variants(
    connection: sqlite3.Connection, *, name: str, variants: list[dict],
    sku: str | None = None, category_id: int | None = None,
    description: str = "", product_id: int | None = None,
) -> tuple[int, list[int]]:
    """Create one product and all of its sellable variants with opening stock atomically."""
    name = _required_text(name, "name")
    if not isinstance(variants, list) or not variants or len(variants) > 200:
        raise CatalogError("variants must contain between 1 and 200 items")
    if category_id is not None and (
        isinstance(category_id, bool) or not isinstance(category_id, int) or category_id < 1
    ):
        raise CatalogError("category_id must be a positive integer")
    if product_id is not None and (
        isinstance(product_id, bool) or not isinstance(product_id, int) or product_id < 1
    ):
        raise CatalogError("product_id must be a positive integer")

    normalized_variants = []
    seen = set()
    for item in variants:
        if not isinstance(item, dict):
            raise CatalogError("each variant must be an object")
        attributes = item.get("attributes", {})
        if attributes is None:
            attributes = {}
        if not isinstance(attributes, dict) or not all(
            isinstance(k, str) and k.strip() and isinstance(v, str) and v.strip()
            for k, v in attributes.items()
        ):
            raise CatalogError("variant attributes must be non-empty string pairs")
        attributes = {k.strip(): v.strip() for k, v in attributes.items()}
        signature = json.dumps(attributes, ensure_ascii=False, sort_keys=True)
        if signature in seen:
            raise CatalogError("duplicate variant combination")
        seen.add(signature)
        title = item.get("title")
        if not isinstance(title, str) or not title.strip():
            title = " / ".join(attributes.values()) if attributes else "اصلی"
        title = _required_text(title, "variant title")
        code = item.get("variant_code")
        code = code.strip() if isinstance(code, str) and code.strip() else None
        buy = item.get("purchase_price_minor", 0)
        sell = item.get("sale_price_minor", 0)
        quantity = item.get("initial_quantity_micros", 0)
        for value, field in ((buy, "purchase_price_minor"), (sell, "sale_price_minor"),
                             (quantity, "initial_quantity_micros")):
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise CatalogError(f"{field} must be a non-negative integer")
        if code and _identifier_conflicts(connection, code):
            raise CatalogError("variant code is already used by another barcode or variant")
        normalized_variants.append({
            "title": title, "attributes": attributes, "variant_code": code,
            "purchase_price_minor": buy, "sale_price_minor": sell,
            "initial_quantity_micros": quantity,
        })

    now = _now()
    sku = sku.strip() if isinstance(sku, str) and sku.strip() else None
    connection.execute("BEGIN IMMEDIATE")
    try:
        if product_id is None:
            if category_id is not None:
                category = connection.execute(
                    "SELECT id FROM product_categories WHERE id=? AND is_active=1", (category_id,)
                ).fetchone()
                if category is None:
                    raise CatalogError("active category not found")
                if connection.execute(
                    "SELECT 1 FROM product_categories WHERE parent_id=? AND is_active=1 LIMIT 1",
                    (category_id,),
                ).fetchone():
                    raise CatalogError("select a subcategory instead of a parent category")
            cursor = connection.execute(
                """INSERT INTO products(sku,name,category_id,description,created_at,updated_at)
                   VALUES(?,?,?,?,?,?)""",
                (sku, name, category_id, description.strip() if isinstance(description, str) else "", now, now),
            )
            product_id = int(cursor.lastrowid)
            event_type = "product_created_with_variants"
        else:
            if not connection.execute(
                "SELECT 1 FROM products WHERE id=? AND is_active=1", (product_id,)
            ).fetchone():
                raise CatalogError("active product not found")
            event_type = "product_variants_added"
            existing_rows = connection.execute(
                "SELECT attributes_json FROM product_variants WHERE product_id=?",
                (product_id,),
            ).fetchall()
            for existing in existing_rows:
                try:
                    existing_attributes = json.loads(existing["attributes_json"] or "{}")
                except (TypeError, json.JSONDecodeError):
                    existing_attributes = {}
                existing_signature = json.dumps(existing_attributes, ensure_ascii=False, sort_keys=True)
                if existing_signature in seen:
                    raise CatalogError("variant combination already exists")

        variant_ids = []
        for item in normalized_variants:
            cursor = connection.execute(
                """INSERT INTO product_variants(product_id,variant_code,title,attributes_json,
                   purchase_price_minor,sale_price_minor,created_at,updated_at)
                   VALUES(?,?,?,?,?,?,?,?)""",
                (product_id, item["variant_code"], item["title"],
                 json.dumps(item["attributes"], ensure_ascii=False, sort_keys=True),
                 item["purchase_price_minor"], item["sale_price_minor"], now, now),
            )
            variant_id = int(cursor.lastrowid)
            variant_ids.append(variant_id)
            variant_code = item["variant_code"] or _unique_internal_code(connection, variant_id)
            connection.execute(
                "UPDATE product_variants SET variant_code=? WHERE id=?",
                (variant_code, variant_id),
            )
            barcode = _unique_internal_barcode(connection, variant_id)
            connection.execute(
                """INSERT INTO barcode_registry(variant_id,barcode,symbology,created_at)
                   VALUES(?,?,'CODE128',?)""",
                (variant_id, barcode, now),
            )
            quantity = item["initial_quantity_micros"]
            if quantity > 0:
                unit_cost = item["purchase_price_minor"]
                value_minor = (quantity * unit_cost + 500_000) // 1_000_000
                source_id = "OPEN-" + uuid.uuid4().hex
                connection.execute(
                    """INSERT INTO stock_movements(
                       variant_id,quantity_delta_micros,movement_type,source_type,source_id,
                       source_line_id,unit_cost_snapshot_minor,occurred_at,created_at)
                       VALUES(?,?,'opening','opening_stock',?,?,?, ?,?)""",
                    (variant_id, quantity, source_id, str(variant_id), unit_cost, now, now),
                )
                connection.execute(
                    """INSERT INTO variant_inventory_valuation(
                       variant_id,quantity_micros,inventory_value_minor,updated_at)
                       VALUES(?,?,?,?)""",
                    (variant_id, quantity, value_minor, now),
                )
            connection.execute(
                """INSERT INTO audit_log(event_type,entity_type,entity_id,event_payload,created_at)
                   VALUES('variant_created','product_variant',?,?,?)""",
                (str(variant_id), json.dumps({
                    "product_id": product_id, "title": item["title"],
                    "variant_code": variant_code, "barcode": barcode,
                    "initial_quantity_micros": quantity,
                }, ensure_ascii=False), now),
            )
        connection.execute(
            """INSERT INTO audit_log(event_type,entity_type,entity_id,event_payload,created_at)
               VALUES(?,?,?, ?,?)""",
            (event_type, "product", str(product_id), json.dumps({
                "name": name, "variant_ids": variant_ids,
            }, ensure_ascii=False), now),
        )
        connection.commit()
        return product_id, variant_ids
    except (sqlite3.Error, CatalogError) as exc:
        connection.rollback()
        if isinstance(exc, CatalogError):
            raise
        raise CatalogError(str(exc)) from exc


def update_variant(
    connection: sqlite3.Connection, variant_id: int, *, title: str,
    variant_code: str | None = None, attributes: dict[str, str] | None = None,
    purchase_price_minor: int = 0, sale_price_minor: int = 0,
    is_active: bool = True,
) -> None:
    if isinstance(variant_id, bool) or not isinstance(variant_id, int) or variant_id < 1:
        raise CatalogError("variant_id must be a positive integer")
    title = _required_text(title, "title")
    if isinstance(purchase_price_minor, bool) or not isinstance(purchase_price_minor, int) or purchase_price_minor < 0:
        raise CatalogError("purchase_price_minor must be a non-negative integer")
    if isinstance(sale_price_minor, bool) or not isinstance(sale_price_minor, int) or sale_price_minor < 0:
        raise CatalogError("sale_price_minor must be a non-negative integer")
    if attributes is not None and not all(isinstance(k, str) and isinstance(v, str) for k, v in attributes.items()):
        raise CatalogError("variant attributes must be string pairs")
    normalized_attributes = {}
    if attributes is not None:
        if not isinstance(attributes, dict) or not all(
            isinstance(k, str) and k.strip() and isinstance(v, str) and v.strip()
            for k, v in attributes.items()
        ):
            raise CatalogError("variant attributes must be non-empty string pairs")
        normalized_attributes = {k.strip(): v.strip() for k, v in attributes.items()}
    now = _now()
    with connection:
        current = connection.execute(
            "SELECT product_id,variant_code,attributes_json FROM product_variants WHERE id=?",
            (variant_id,),
        ).fetchone()
        if current is None:
            raise CatalogError("variant not found")
        if attributes is not None:
            signature = json.dumps(normalized_attributes, ensure_ascii=False, sort_keys=True)
            existing_rows = connection.execute(
                "SELECT id,attributes_json FROM product_variants WHERE product_id=? AND id<>?",
                (current["product_id"], variant_id),
            ).fetchall()
            for existing in existing_rows:
                try:
                    existing_attributes = json.loads(existing["attributes_json"] or "{}")
                except (TypeError, json.JSONDecodeError):
                    existing_attributes = {}
                existing_signature = json.dumps(existing_attributes, ensure_ascii=False, sort_keys=True)
                if existing_signature == signature:
                    raise CatalogError("variant combination already exists")
        normalized_code = variant_code.strip() if variant_code and variant_code.strip() else current["variant_code"]
        if not normalized_code:
            normalized_code = _unique_internal_code(connection, variant_id)
        elif normalized_code != current["variant_code"] and _identifier_conflicts(
            connection, normalized_code, exclude_variant_id=variant_id
        ):
            raise CatalogError("variant code is already used by another barcode or variant")
        cursor = connection.execute(
            """UPDATE product_variants SET title=?,variant_code=?,attributes_json=?,
               purchase_price_minor=?,sale_price_minor=?,is_active=?,updated_at=? WHERE id=?""",
            (title, normalized_code,
             json.dumps(normalized_attributes, ensure_ascii=False, sort_keys=True)
             if attributes is not None else current["attributes_json"],
             purchase_price_minor, sale_price_minor, int(is_active), now, variant_id),
        )
        if cursor.rowcount != 1:
            raise CatalogError("variant not found")
        connection.execute(
            """INSERT INTO audit_log(event_type,entity_type,entity_id,event_payload,created_at)
               VALUES('variant_updated','product_variant',?,?,?)""",
            (str(variant_id), json.dumps({"title": title, "is_active": is_active}, ensure_ascii=False), now),
        )


def create_category(connection: sqlite3.Connection, *, name: str, parent_id: int | None = None) -> int:
    name = _required_text(name, "name")
    now = _now()
    with connection:
        if parent_id is not None:
            parent = connection.execute(
                "SELECT parent_id FROM product_categories WHERE id=? AND is_active=1", (parent_id,)
            ).fetchone()
            if parent is None:
                raise CatalogError("active parent category not found")
            if parent["parent_id"] is not None:
                raise CatalogError("category hierarchy supports at most two levels")
        cursor = connection.execute(
            "INSERT INTO product_categories(name,parent_id,created_at,updated_at) VALUES(?,?,?,?)",
            (name, parent_id, now, now),
        )
        category_id = int(cursor.lastrowid)
        connection.execute(
            """INSERT INTO audit_log(event_type,entity_type,entity_id,event_payload,created_at)
               VALUES('category_created','product_category',?,?,?)""",
            (str(category_id), json.dumps({"name": name, "parent_id": parent_id}, ensure_ascii=False), now),
        )
    return category_id
