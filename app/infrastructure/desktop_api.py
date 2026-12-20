from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from app.application.services.documents_service import DocumentError, post_purchase, post_sale
from app.infrastructure.database.connection import connect
from app.infrastructure.database.migrations.runner import apply_migrations


def default_database_path() -> Path:
    """Return a per-user writable database location on Windows and other desktops."""
    import os
    if os.name == "nt":
        root = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData/Local")
        return root / "VeragBusiness" / "data" / "verag.sqlite3"
    return Path.home() / ".local" / "share" / "verag-business" / "verag.sqlite3"


class DesktopApi:
    """Narrow pywebview bridge. Business rules remain in application services."""

    def __init__(self, database_path: str | Path | None = None) -> None:
        self.database_path = Path(database_path) if database_path else default_database_path()

    def _open(self) -> sqlite3.Connection:
        connection = connect(self.database_path)
        apply_migrations(connection)
        return connection

    @staticmethod
    def _error(exc: Exception) -> dict[str, Any]:
        return {"ok": False, "error": str(exc)}

    def get_suppliers(self) -> dict[str, Any]:
        try:
            with self._open() as connection:
                rows = connection.execute(
                    """SELECT id, display_name, phone FROM parties
                       WHERE is_active=1 AND party_type IN ('supplier','both')
                       ORDER BY display_name, id"""
                ).fetchall()
                return {"ok": True, "items": [dict(row) for row in rows]}
        except sqlite3.Error as exc:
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
                return {"ok": True, "items": [dict(row) for row in rows]}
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
                )
                return {"ok": True, "document_id": document_id}
        except (DocumentError, sqlite3.Error, TypeError, AttributeError) as exc:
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
