from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime, timezone
from typing import Iterable

from app.application.services.costing_service import (
    CostingError, WeightedAverageState, consume_sale, receive_purchase,
)


class ReturnError(ValueError):
    """Invalid or inconsistent return document."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _int(value: int, field: str, minimum: int = 0) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise ReturnError(f"{field} must be an integer >= {minimum}")
    return value


def _text(value: str, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ReturnError(f"{field} is required")
    return value.strip()


def _date(value: str) -> str:
    value = _text(value, "document_date")
    try:
        date.fromisoformat(value)
    except ValueError as exc:
        raise ReturnError("document_date must use YYYY-MM-DD format") from exc
    return value


def _round_ratio(total: int, numerator: int, denominator: int) -> int:
    if denominator <= 0:
        raise ReturnError("original quantity must be positive")
    return (2 * total * numerator + denominator) // (2 * denominator)


def _valuation(connection: sqlite3.Connection, variant_id: int) -> WeightedAverageState:
    row = connection.execute(
        "SELECT quantity_micros, inventory_value_minor FROM variant_inventory_valuation WHERE variant_id=?",
        (variant_id,),
    ).fetchone()
    if row:
        return WeightedAverageState(int(row["quantity_micros"]), int(row["inventory_value_minor"]))
    if not connection.execute("SELECT 1 FROM product_variants WHERE id=?", (variant_id,)).fetchone():
        raise ReturnError("variant not found")
    return WeightedAverageState()


def _save_valuation(connection: sqlite3.Connection, variant_id: int,
                    state: WeightedAverageState, now: str) -> None:
    connection.execute(
        """INSERT INTO variant_inventory_valuation(variant_id,quantity_micros,inventory_value_minor,updated_at)
           VALUES(?,?,?,?) ON CONFLICT(variant_id) DO UPDATE SET
           quantity_micros=excluded.quantity_micros,
           inventory_value_minor=excluded.inventory_value_minor,updated_at=excluded.updated_at""",
        (variant_id, state.quantity_micros, state.inventory_value_minor, now),
    )


def post_sales_return(
    connection: sqlite3.Connection, *, sale_id: int, document_number: str,
    document_date: str, lines: Iterable[dict], notes: str = "",
) -> int:
    """Return sold items; restockable goods re-enter inventory at original sale COGS.

    Each line requires sales_line_id and quantity_micros. restockable defaults True.
    Refund is proportional to the original net line amount, with cumulative rounding.
    """
    sale_id = _int(sale_id, "sale_id", 1)
    document_number = _text(document_number, "document_number")
    document_date = _date(document_date)
    if len(document_number) > 80:
        raise ReturnError("document_number cannot exceed 80 characters")
    line_inputs = list(lines)
    if not line_inputs:
        raise ReturnError("sales return requires at least one line")
    now = _now()

    connection.execute("BEGIN IMMEDIATE")
    try:
        sale = connection.execute(
            "SELECT id, customer_id, status FROM sales_documents WHERE id=?", (sale_id,)
        ).fetchone()
        if sale is None or sale["status"] != "posted":
            raise ReturnError("posted original sale not found")

        prepared = []
        refund_total = 0
        for index, item in enumerate(line_inputs, 1):
            if not isinstance(item, dict):
                raise ReturnError(f"return line {index} must be an object")
            line_id = _int(item.get("sales_line_id"), f"line {index} sales_line_id", 1)
            quantity = _int(item.get("quantity_micros"), f"line {index} quantity_micros", 1)
            restockable = item.get("restockable", True)
            if not isinstance(restockable, bool):
                raise ReturnError(f"line {index} restockable must be boolean")
            original = connection.execute(
                """SELECT id,variant_id,quantity_micros,line_total_minor,line_cost_total_minor
                   FROM sales_lines WHERE id=? AND sale_id=?""", (line_id, sale_id)
            ).fetchone()
            if original is None:
                raise ReturnError(f"sales line {line_id} does not belong to this sale")
            prior = connection.execute(
                """SELECT COALESCE(SUM(quantity_micros),0) AS qty,
                          COALESCE(SUM(refund_minor),0) AS refund,
                          COALESCE(SUM(CASE WHEN restockable=1 THEN quantity_micros ELSE 0 END),0) AS restock_qty,
                          COALESCE(SUM(cogs_reversed_minor),0) AS cogs
                   FROM sales_return_lines WHERE sales_line_id=?""", (line_id,)
            ).fetchone()
            prior_qty = int(prior["qty"])
            original_qty = int(original["quantity_micros"])
            if quantity > original_qty - prior_qty:
                raise ReturnError("return quantity exceeds the unreturned sold quantity")
            cumulative_refund = _round_ratio(
                int(original["line_total_minor"]), prior_qty + quantity, original_qty
            )
            refund = cumulative_refund - int(prior["refund"])
            cogs = 0
            if restockable:
                cumulative_cogs = _round_ratio(
                    int(original["line_cost_total_minor"]),
                    int(prior["restock_qty"]) + quantity, original_qty,
                )
                cogs = cumulative_cogs - int(prior["cogs"])
            prepared.append((line_id, int(original["variant_id"]), quantity, refund, restockable, cogs))
            refund_total += refund

        if len({item[0] for item in prepared}) != len(prepared):
            raise ReturnError("duplicate sales_line_id in return")
        cursor = connection.execute(
            """INSERT INTO sales_returns(sale_id,document_number,document_date,customer_id,
               refund_total_minor,notes,created_at) VALUES(?,?,?,?,?,?,?)""",
            (sale_id, document_number, document_date, sale["customer_id"], refund_total,
             _text(notes, "notes") if notes else "", now),
        )
        return_id = int(cursor.lastrowid)
        for line_id, variant_id, quantity, refund, restockable, cogs in prepared:
            cursor = connection.execute(
                """INSERT INTO sales_return_lines(return_id,sales_line_id,variant_id,quantity_micros,
                   refund_minor,restockable,cogs_reversed_minor,created_at) VALUES(?,?,?,?,?,?,?,?)""",
                (return_id, line_id, variant_id, quantity, refund, int(restockable), cogs, now),
            )
            return_line_id = int(cursor.lastrowid)
            if restockable:
                state = _valuation(connection, variant_id)
                next_state = receive_purchase(state, quantity_micros=quantity, landed_cost_minor=cogs)
                _save_valuation(connection, variant_id, next_state, now)
                unit_cost = (cogs * 1_000_000 + quantity // 2) // quantity
                connection.execute(
                    """INSERT INTO stock_movements(variant_id,quantity_delta_micros,movement_type,
                       source_type,source_id,source_line_id,unit_cost_snapshot_minor,occurred_at,created_at)
                       VALUES(?,?,'sale_return','sales_return',?,?,?,?,?)""",
                    (variant_id, quantity, str(return_id), str(return_line_id), unit_cost, document_date, now),
                )
        if refund_total:
            connection.execute(
                """INSERT INTO financial_transactions(party_id,transaction_type,amount_minor,currency_code,
                   source_type,source_id,description,occurred_at,created_at)
                   VALUES(?,'refund',? ,(SELECT currency_code FROM sales_documents WHERE id=?),
                          'sales_return',?,?,?,?)""",
                (sale["customer_id"], refund_total, sale_id, str(return_id),
                 f"مرجوعی فروش {document_number}", document_date, now),
            )
        connection.execute(
            """INSERT INTO audit_log(event_type,entity_type,entity_id,event_payload,created_at)
               VALUES('sales_return_posted','sales_return',?,?,?)""",
            (str(return_id), json.dumps({"sale_id": sale_id, "refund_minor": refund_total}, ensure_ascii=False), now),
        )
        connection.commit()
        return return_id
    except (sqlite3.Error, CostingError, ReturnError) as exc:
        connection.rollback()
        if isinstance(exc, ReturnError):
            raise
        raise ReturnError(str(exc)) from exc


def post_purchase_return(
    connection: sqlite3.Connection, *, purchase_id: int, document_number: str,
    document_date: str, lines: Iterable[dict], notes: str = "",
) -> int:
    """Return goods to supplier at current moving-average carrying value.

    Supplier credit reverses original net goods value only; non-refundable shared
    freight/ancillary costs stay in inventory cost history. Any valuation-credit
    difference is retained as a documented purchase-return variance.
    """
    purchase_id = _int(purchase_id, "purchase_id", 1)
    document_number = _text(document_number, "document_number")
    document_date = _date(document_date)
    if len(document_number) > 80:
        raise ReturnError("document_number cannot exceed 80 characters")
    line_inputs = list(lines)
    if not line_inputs:
        raise ReturnError("purchase return requires at least one line")
    now = _now()

    connection.execute("BEGIN IMMEDIATE")
    try:
        purchase = connection.execute(
            "SELECT id,supplier_id,status FROM purchase_documents WHERE id=?", (purchase_id,)
        ).fetchone()
        if purchase is None or purchase["status"] != "posted":
            raise ReturnError("posted original purchase not found")
        prepared = []
        credit_total = 0
        for index, item in enumerate(line_inputs, 1):
            if not isinstance(item, dict):
                raise ReturnError(f"return line {index} must be an object")
            line_id = _int(item.get("purchase_line_id"), f"line {index} purchase_line_id", 1)
            quantity = _int(item.get("quantity_micros"), f"line {index} quantity_micros", 1)
            original = connection.execute(
                """SELECT id,variant_id,quantity_micros,unit_cost_minor,discount_minor
                   FROM purchase_lines WHERE id=? AND purchase_id=?""", (line_id, purchase_id)
            ).fetchone()
            if original is None:
                raise ReturnError(f"purchase line {line_id} does not belong to this purchase")
            prior = connection.execute(
                """SELECT COALESCE(SUM(quantity_micros),0) AS qty,
                          COALESCE(SUM(supplier_credit_minor),0) AS credit
                   FROM purchase_return_lines WHERE purchase_line_id=?""", (line_id,)
            ).fetchone()
            prior_qty = int(prior["qty"])
            original_qty = int(original["quantity_micros"])
            if quantity > original_qty - prior_qty:
                raise ReturnError("return quantity exceeds the unreturned purchased quantity")
            gross = (original_qty * int(original["unit_cost_minor"]) + 500_000) // 1_000_000
            net_goods = max(0, gross - int(original["discount_minor"]))
            cumulative_credit = _round_ratio(net_goods, prior_qty + quantity, original_qty)
            credit = cumulative_credit - int(prior["credit"])
            prepared.append((line_id, int(original["variant_id"]), quantity, credit))
            credit_total += credit

        if len({item[0] for item in prepared}) != len(prepared):
            raise ReturnError("duplicate purchase_line_id in return")
        cursor = connection.execute(
            """INSERT INTO purchase_returns(purchase_id,document_number,document_date,supplier_id,
               total_credit_minor,notes,created_at) VALUES(?,?,?,?,?,?,?)""",
            (purchase_id, document_number, document_date, purchase["supplier_id"], credit_total,
             _text(notes, "notes") if notes else "", now),
        )
        return_id = int(cursor.lastrowid)
        for line_id, variant_id, quantity, credit in prepared:
            state = _valuation(connection, variant_id)
            try:
                next_state, carrying_value = consume_sale(state, quantity_micros=quantity)
            except CostingError as exc:
                raise ReturnError(str(exc)) from exc
            _save_valuation(connection, variant_id, next_state, now)
            unit_cost = (carrying_value * 1_000_000 + quantity // 2) // quantity
            variance = carrying_value - credit
            cursor = connection.execute(
                """INSERT INTO purchase_return_lines(return_id,purchase_line_id,variant_id,quantity_micros,
                   supplier_credit_minor,inventory_value_removed_minor,variance_minor,created_at)
                   VALUES(?,?,?,?,?,?,?,?)""",
                (return_id, line_id, variant_id, quantity, credit, carrying_value, variance, now),
            )
            return_line_id = int(cursor.lastrowid)
            connection.execute(
                """INSERT INTO stock_movements(variant_id,quantity_delta_micros,movement_type,
                   source_type,source_id,source_line_id,unit_cost_snapshot_minor,occurred_at,created_at)
                   VALUES(?,?,'purchase_return','purchase_return',?,?,?,?,?)""",
                (variant_id, -quantity, str(return_id), str(return_line_id), unit_cost, document_date, now),
            )
        if credit_total:
            connection.execute(
                """INSERT INTO financial_transactions(party_id,transaction_type,amount_minor,currency_code,
                   source_type,source_id,description,occurred_at,created_at)
                   VALUES(?,'adjustment',?,(SELECT currency_code FROM purchase_documents WHERE id=?),
                          'purchase_return',?,?,?,?)""",
                (purchase["supplier_id"], credit_total, purchase_id, str(return_id),
                 f"اعتبار مرجوعی خرید {document_number}", document_date, now),
            )
        connection.execute(
            """INSERT INTO audit_log(event_type,entity_type,entity_id,event_payload,created_at)
               VALUES('purchase_return_posted','purchase_return',?,?,?)""",
            (str(return_id), json.dumps({"purchase_id": purchase_id, "credit_minor": credit_total}, ensure_ascii=False), now),
        )
        connection.commit()
        return return_id
    except (sqlite3.Error, CostingError, ReturnError) as exc:
        connection.rollback()
        if isinstance(exc, ReturnError):
            raise
        raise ReturnError(str(exc)) from exc
