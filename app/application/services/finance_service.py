from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import date, datetime, timezone


class FinanceError(ValueError):
    """Invalid financial operation."""


def _positive_int(value: int, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise FinanceError(f"{field} must be a positive integer")
    return value


def record_expense(
    connection: sqlite3.Connection, *, amount_minor: int, currency_code: str,
    occurred_on: str, description: str, party_id: int | None = None,
) -> int:
    amount_minor = _positive_int(amount_minor, "amount_minor")
    if not isinstance(currency_code, str) or len(currency_code) != 3 or not currency_code.isalpha():
        raise FinanceError("currency_code must be a 3-letter code")
    if not isinstance(occurred_on, str):
        raise FinanceError("occurred_on must use YYYY-MM-DD format")
    try:
        date.fromisoformat(occurred_on)
    except ValueError as exc:
        raise FinanceError("occurred_on must use YYYY-MM-DD format") from exc
    if not isinstance(description, str) or not description.strip():
        raise FinanceError("description is required")
    if party_id is not None:
        _positive_int(party_id, "party_id")
        if not connection.execute("SELECT 1 FROM parties WHERE id=? AND is_active=1", (party_id,)).fetchone():
            raise FinanceError("active party not found")
    now = datetime.now(timezone.utc).isoformat()
    source_id = uuid.uuid4().hex
    try:
        with connection:
            cursor = connection.execute(
                """INSERT INTO financial_transactions(party_id,transaction_type,amount_minor,currency_code,
                   source_type,source_id,description,occurred_at,created_at)
                   VALUES(?,'expense',?,?,'manual_expense',?,?,?,?)""",
                (party_id, amount_minor, currency_code.upper(), source_id,
                 description.strip(), occurred_on, now),
            )
            expense_id = int(cursor.lastrowid)
            connection.execute(
                """INSERT INTO audit_log(event_type,entity_type,entity_id,event_payload,created_at)
                   VALUES('expense_recorded','financial_transaction',?,?,?)""",
                (str(expense_id), json.dumps({"description": description.strip()}, ensure_ascii=False), now),
            )
        return expense_id
    except sqlite3.IntegrityError as exc:
        raise FinanceError(str(exc)) from exc
