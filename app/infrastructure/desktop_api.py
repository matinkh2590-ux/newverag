from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any

from app.application.services.documents_service import DocumentError, post_purchase, post_sale
from app.application.services.returns_service import ReturnError, post_purchase_return, post_sales_return
from app.application.services.finance_service import FinanceError, create_financial_account, record_expense, record_settlement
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
            with closing(self._open()) as connection:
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
                              v.title AS variant_title, v.variant_code, b.barcode,
                              v.purchase_price_minor, v.sale_price_minor,
                              COALESCE(s.quantity_micros,0) AS quantity_micros,
                              COALESCE(s.inventory_value_minor,0) AS inventory_value_minor
                       FROM barcode_registry b
                       JOIN product_variants v ON v.id=b.variant_id
                       JOIN products p ON p.id=v.product_id
                       LEFT JOIN variant_inventory_valuation s ON s.variant_id=v.id
                       WHERE b.barcode=? AND b.retired_at IS NULL
                         AND v.is_active=1 AND p.is_active=1""",
                    (barcode.strip(),),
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
                data = dict(tx)
                data["cogs_minor"] = int(sold_cogs) - int(returned_cogs)
                data["purchase_return_variance_minor"] = int(variance)
                data["net_revenue_minor"] = int(data["income_minor"]) - int(data["refunds_minor"])
                data["net_profit_minor"] = data["net_revenue_minor"] - data["cogs_minor"] - int(data["expenses_minor"]) - int(variance)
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
