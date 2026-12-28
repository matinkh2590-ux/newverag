from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime, timezone
import re
from typing import Iterable

from app.application.services.finance_service import resolve_account
from app.application.services.costing_service import (
    CostingError, PurchaseCostLine, WeightedAverageState,
    allocate_shared_expense, consume_sale, receive_purchase,
)


class DocumentError(ValueError):
    """Invalid or inconsistent purchase/sales document."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _integer(value: int, field: str, minimum: int = 0) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise DocumentError(f"{field} must be an integer >= {minimum}")
    return value


def _text(value: str, field: str) -> str:
    result = value.strip() if isinstance(value, str) else ""
    if not result:
        raise DocumentError(f"{field} is required")
    return result

def _iso_date(value: str, field: str) -> str:
    result = _text(value, field)
    try:
        parsed = date.fromisoformat(result)
    except ValueError as exc:
        raise DocumentError(f"{field} must be a valid YYYY-MM-DD date") from exc
    if parsed.isoformat() != result:
        raise DocumentError(f"{field} must use YYYY-MM-DD format")
    return result


def _currency_code(value: str) -> str:
    result = _text(value, "currency_code").upper()
    if not re.fullmatch(r"[A-Z]{3}", result, flags=re.ASCII):
        raise DocumentError("currency_code must be a three-letter ASCII code")
    return result


def _valuation(connection: sqlite3.Connection, variant_id: int) -> WeightedAverageState:
    row = connection.execute(
        "SELECT quantity_micros, inventory_value_minor FROM variant_inventory_valuation WHERE variant_id=?",
        (variant_id,),
    ).fetchone()
    if row:
        return WeightedAverageState(int(row["quantity_micros"]), int(row["inventory_value_minor"]))
    if not connection.execute("SELECT 1 FROM product_variants WHERE id=?", (variant_id,)).fetchone():
        raise DocumentError("variant not found")
    return WeightedAverageState()


def _save_valuation(connection: sqlite3.Connection, variant_id: int,
                    state: WeightedAverageState, now: str) -> None:
    connection.execute(
        """INSERT INTO variant_inventory_valuation(variant_id, quantity_micros, inventory_value_minor, updated_at)
           VALUES (?, ?, ?, ?)
           ON CONFLICT(variant_id) DO UPDATE SET quantity_micros=excluded.quantity_micros,
           inventory_value_minor=excluded.inventory_value_minor, updated_at=excluded.updated_at""",
        (variant_id, state.quantity_micros, state.inventory_value_minor, now),
    )


def post_purchase(
    connection: sqlite3.Connection, *, document_number: str, supplier_id: int,
    document_date: str, currency_code: str,
    lines: Iterable[dict], shared_expenses: Iterable[dict] = (), notes: str = "",
    paid_minor: int = 0, account_id: int | None = None,
) -> int:
    """Validate, allocate and post a complete purchase atomically.

    Line dictionaries require variant_id, quantity_micros and unit_cost_minor;
    discount_minor and specific_expense_minor are optional.
    Shared expense dictionaries require title and amount_minor.
    """
    document_number = _text(document_number, "document_number")
    document_date = _iso_date(document_date, "document_date")
    currency_code = _currency_code(currency_code)
    line_inputs = list(lines)
    expense_inputs = list(shared_expenses)
    if not line_inputs:
        raise DocumentError("purchase requires at least one line")
    if not connection.execute(
        "SELECT 1 FROM parties WHERE id=? AND party_type IN ('supplier','both') AND is_active=1",
        (supplier_id,),
    ).fetchone():
        raise DocumentError("active supplier not found")

    normalized = []
    cost_lines = []
    for index, item in enumerate(line_inputs, 1):
        variant_id = _integer(item.get("variant_id"), f"line {index} variant_id", 1)
        quantity = _integer(item.get("quantity_micros"), f"line {index} quantity_micros", 1)
        unit_cost = _integer(item.get("unit_cost_minor"), f"line {index} unit_cost_minor")
        discount = _integer(item.get("discount_minor", 0), f"line {index} discount_minor")
        specific = _integer(item.get("specific_expense_minor", 0), f"line {index} specific_expense_minor")
        if not connection.execute("SELECT 1 FROM product_variants WHERE id=? AND is_active=1", (variant_id,)).fetchone():
            raise DocumentError(f"active variant not found on line {index}")
        line_id = index
        normalized.append((variant_id, quantity, unit_cost, discount, specific))
        cost_lines.append(PurchaseCostLine(line_id, quantity, unit_cost, discount, specific))

    expenses = []
    for index, item in enumerate(expense_inputs, 1):
        title = _text(item.get("title"), f"shared expense {index} title")
        amount = _integer(item.get("amount_minor"), f"shared expense {index} amount_minor", 1)
        expenses.append((title, amount))
    shared_total = sum(amount for _, amount in expenses)
    try:
        allocations = allocate_shared_expense(cost_lines, shared_total)
    except CostingError as exc:
        raise DocumentError(str(exc)) from exc
    allocation_by_line = {a.line_id: a for a in allocations}
    gross_total = sum((q * price + 500_000) // 1_000_000 for _, q, price, _, _ in normalized)
    discount_total = sum(d for _, _, _, d, _ in normalized)
    landed_total = sum(a.landed_cost_minor for a in allocations)
    paid_minor = _integer(paid_minor, "paid_minor")
    if paid_minor > landed_total:
        raise DocumentError("purchase payment cannot exceed document total")
    if discount_total > gross_total:
        raise DocumentError("total line discounts exceed goods value")
    now = _now()

    try:
        with connection:
            cursor = connection.execute(
                """INSERT INTO purchase_documents(document_number, supplier_id, status, document_date,
                   currency_code, subtotal_minor, discount_minor, extra_cost_minor, total_minor,
                   notes, created_at, updated_at, posted_at)
                   VALUES (?, ?, 'posted', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (document_number, supplier_id, document_date, currency_code, gross_total,
                 discount_total, shared_total + sum(item[4] for item in normalized), landed_total, notes.strip(), now, now, now),
            )
            purchase_id = int(cursor.lastrowid)
            for title, amount in expenses:
                connection.execute(
                    "INSERT INTO purchase_shared_expenses(purchase_id,title,amount_minor,created_at) VALUES (?,?,?,?)",
                    (purchase_id, title, amount, now),
                )
            for index, (variant_id, quantity, unit_cost, discount, specific) in enumerate(normalized, 1):
                allocation = allocation_by_line[index]
                line_total = allocation.landed_cost_minor
                line_cursor = connection.execute(
                    """INSERT INTO purchase_lines(purchase_id,variant_id,quantity_micros,unit_cost_minor,
                       discount_minor,line_total_minor,created_at,specific_expense_minor,shared_expense_minor,landed_cost_minor)
                       VALUES (?,?,?,?,?,?,?,?,?,?)""",
                    (purchase_id, variant_id, quantity, unit_cost, discount, line_total, now,
                     specific, allocation.shared_expense_minor, line_total),
                )
                line_id = int(line_cursor.lastrowid)
                state = _valuation(connection, variant_id)
                next_state = receive_purchase(state, quantity_micros=quantity, landed_cost_minor=line_total)
                _save_valuation(connection, variant_id, next_state, now)
                connection.execute(
                    """INSERT INTO stock_movements(variant_id,quantity_delta_micros,movement_type,
                       source_type,source_id,source_line_id,unit_cost_snapshot_minor,occurred_at,created_at)
                       VALUES (?,?,'purchase','purchase',?,?,?, ?,?)""",
                    (variant_id, quantity, str(purchase_id), str(line_id),
                     (line_total * 1_000_000 + quantity // 2) // quantity, document_date, now),
                )
            if landed_total:
                connection.execute(
                    """INSERT INTO financial_transactions(party_id,transaction_type,amount_minor,currency_code,
                       source_type,source_id,description,occurred_at,created_at)
                       VALUES (?,'payable',?,?,?,?,?,?,?)""",
                    (supplier_id, landed_total, currency_code, "purchase", str(purchase_id),
                     f"بدهی خرید {document_number}", document_date, now),
                )
            if paid_minor:
                account_id = resolve_account(connection, account_id, currency_code)
                connection.execute(
                    """INSERT INTO financial_transactions(party_id,account_id,transaction_type,amount_minor,currency_code,
                       source_type,source_id,description,occurred_at,created_at)
                       VALUES (?,?,'payment',?,?,?,?,?,?,?)""",
                    (supplier_id, account_id, paid_minor, currency_code, "purchase_payment", str(purchase_id),
                     f"پرداخت خرید {document_number}", document_date, now),
                )
            connection.execute(
                """INSERT INTO audit_log(event_type,entity_type,entity_id,event_payload,created_at)
                   VALUES ('purchase_posted','purchase',?,?,?)""",
                (str(purchase_id), json.dumps({"document_number": document_number,
                 "landed_total_minor": landed_total}, ensure_ascii=False), now),
            )
        return purchase_id
    except (sqlite3.IntegrityError, CostingError) as exc:
        raise DocumentError(str(exc)) from exc


def post_sale(
    connection: sqlite3.Connection, *, document_number: str, document_date: str,
    currency_code: str, lines: Iterable[dict], customer_id: int | None = None,
    notes: str = "", paid_minor: int | None = None, account_id: int | None = None,
) -> int:
    """Post sale lines atomically and persist each line's historical COGS."""
    document_number = _text(document_number, "document_number")
    document_date = _iso_date(document_date, "document_date")
    currency_code = _currency_code(currency_code)
    line_inputs = list(lines)
    if not line_inputs:
        raise DocumentError("sale requires at least one line")
    if customer_id is not None and not connection.execute(
        "SELECT 1 FROM parties WHERE id=? AND party_type IN ('customer','both') AND is_active=1",
        (customer_id,),
    ).fetchone():
        raise DocumentError("active customer not found")
    normalized = []
    for index, item in enumerate(line_inputs, 1):
        variant_id = _integer(item.get("variant_id"), f"line {index} variant_id", 1)
        quantity = _integer(item.get("quantity_micros"), f"line {index} quantity_micros", 1)
        unit_price = _integer(item.get("unit_price_minor"), f"line {index} unit_price_minor")
        discount = _integer(item.get("discount_minor", 0), f"line {index} discount_minor")
        if not connection.execute("SELECT 1 FROM product_variants WHERE id=? AND is_active=1", (variant_id,)).fetchone():
            raise DocumentError(f"active variant not found on line {index}")
        normalized.append((variant_id, quantity, unit_price, discount))
    now = _now()
    try:
        with connection:
            cursor = connection.execute(
                """INSERT INTO sales_documents(document_number,customer_id,status,document_date,currency_code,
                   subtotal_minor,discount_minor,tax_minor,total_minor,notes,created_at,updated_at,posted_at)
                   VALUES (?,?,'posted',?,?,0,0,0,0,?,?,?,?)""",
                (document_number, customer_id, document_date, currency_code, notes.strip(), now, now, now),
            )
            sale_id = int(cursor.lastrowid)
            subtotal = discount_total = cogs_total = 0
            for variant_id, quantity, unit_price, discount in normalized:
                gross = (quantity * unit_price + 500_000) // 1_000_000
                if discount > gross:
                    raise DocumentError("line discount cannot exceed goods value")
                line_total = gross - discount
                state = _valuation(connection, variant_id)
                next_state, line_cogs = consume_sale(state, quantity_micros=quantity)
                _save_valuation(connection, variant_id, next_state, now)
                unit_cost_snapshot = (line_cogs * 1_000_000 + quantity // 2) // quantity
                line_cursor = connection.execute(
                    """INSERT INTO sales_lines(sale_id,variant_id,quantity_micros,unit_price_minor,
                       unit_cost_snapshot_minor,discount_minor,line_total_minor,created_at,line_cost_total_minor)
                       VALUES (?,?,?,?,?,?,?,?,?)""",
                    (sale_id, variant_id, quantity, unit_price, unit_cost_snapshot,
                     discount, line_total, now, line_cogs),
                )
                line_id = int(line_cursor.lastrowid)
                connection.execute(
                    """INSERT INTO stock_movements(variant_id,quantity_delta_micros,movement_type,
                       source_type,source_id,source_line_id,unit_cost_snapshot_minor,occurred_at,created_at)
                       VALUES (?,?,'sale','sale',?,?,?, ?,?)""",
                    (variant_id, -quantity, str(sale_id), str(line_id), unit_cost_snapshot, document_date, now),
                )
                subtotal += gross
                discount_total += discount
                cogs_total += line_cogs
            total = subtotal - discount_total
            if paid_minor is None:
                paid_minor = total if customer_id is None else 0
            paid_minor = _integer(paid_minor, "paid_minor")
            if paid_minor > total:
                raise DocumentError("sale payment cannot exceed document total")
            if customer_id is None and paid_minor != total:
                raise DocumentError("walk-in sale must be fully paid; select a customer for credit")
            connection.execute(
                "UPDATE sales_documents SET subtotal_minor=?,discount_minor=?,total_minor=? WHERE id=?",
                (subtotal, discount_total, total, sale_id),
            )
            if total:
                connection.execute(
                    """INSERT INTO financial_transactions(party_id,transaction_type,amount_minor,currency_code,
                       source_type,source_id,description,occurred_at,created_at)
                       VALUES (?,'income',?,?,?,?,?,?,?)""",
                    (customer_id, total, currency_code, "sale", str(sale_id),
                     f"درآمد فروش {document_number}", document_date, now),
                )
            if customer_id is not None and total:
                connection.execute(
                    """INSERT INTO financial_transactions(party_id,transaction_type,amount_minor,currency_code,
                       source_type,source_id,description,occurred_at,created_at)
                       VALUES (?,'receivable',?,?,?,?,?,?,?)""",
                    (customer_id, total, currency_code, "sale_receivable", str(sale_id),
                     f"طلب فروش {document_number}", document_date, now),
                )
            if paid_minor:
                account_id = resolve_account(connection, account_id, currency_code)
                connection.execute(
                    """INSERT INTO financial_transactions(party_id,account_id,transaction_type,amount_minor,currency_code,
                       source_type,source_id,description,occurred_at,created_at)
                       VALUES (?,?,'collection',?,?,?,?,?,?,?)""",
                    (customer_id, account_id, paid_minor, currency_code, "sale_collection", str(sale_id),
                     f"دریافت فروش {document_number}", document_date, now),
                )
            connection.execute(
                """INSERT INTO audit_log(event_type,entity_type,entity_id,event_payload,created_at)
                   VALUES ('sale_posted','sale',?,?,?)""",
                (str(sale_id), json.dumps({"total_minor": total, "cogs_minor": cogs_total}, ensure_ascii=False), now),
            )
        return sale_id
    except (sqlite3.IntegrityError, CostingError) as exc:
        raise DocumentError(str(exc)) from exc
