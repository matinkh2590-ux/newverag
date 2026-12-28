from __future__ import annotations

import json
import sqlite3
import uuid
import re
from datetime import date, datetime, timezone


class FinanceError(ValueError):
    """Invalid financial operation."""


def _positive_int(value: int, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise FinanceError(f"{field} must be a positive integer")
    return value


def resolve_account(connection: sqlite3.Connection, account_id: int | None, currency_code: str) -> int:
    if account_id is None:
        row = connection.execute(
            "SELECT id FROM financial_accounts WHERE is_active=1 AND account_type='cash' AND currency_code=? ORDER BY id LIMIT 1",
            (currency_code.upper(),),
        ).fetchone()
        if row is None:
            raise FinanceError("no active cash account exists for this currency")
        return int(row["id"])
    _positive_int(account_id, "account_id")
    row = connection.execute(
        "SELECT id FROM financial_accounts WHERE id=? AND is_active=1 AND currency_code=?",
        (account_id, currency_code.upper()),
    ).fetchone()
    if row is None:
        raise FinanceError("active financial account not found for this currency")
    return int(row["id"])


def create_financial_account(
    connection: sqlite3.Connection, *, account_name: str, account_type: str,
    currency_code: str = "IRR", opening_balance_minor: int = 0,
) -> int:
    if not isinstance(account_name, str) or not account_name.strip():
        raise FinanceError("account_name is required")
    if account_type not in {"cash", "bank", "card"}:
        raise FinanceError("account_type must be cash, bank, or card")
    if not isinstance(currency_code, str) or not re.fullmatch(r"[A-Za-z]{3}", currency_code, flags=re.ASCII):
        raise FinanceError("currency_code must be a 3-letter code")
    if isinstance(opening_balance_minor, bool) or not isinstance(opening_balance_minor, int) or opening_balance_minor < 0:
        raise FinanceError("opening_balance_minor must be a non-negative integer")
    now = datetime.now(timezone.utc).isoformat()
    try:
        with connection:
            cursor = connection.execute(
                """INSERT INTO financial_accounts(account_name,account_type,currency_code,
                   opening_balance_minor,is_active,created_at,updated_at)
                   VALUES(?,?,?,?,1,?,?)""",
                (account_name.strip(), account_type, currency_code.upper(), opening_balance_minor, now, now),
            )
            account_id = int(cursor.lastrowid)
            connection.execute(
                """INSERT INTO audit_log(event_type,entity_type,entity_id,event_payload,created_at)
                   VALUES('financial_account_created','financial_account',?,?,?)""",
                (str(account_id), json.dumps({"account_name": account_name.strip(), "account_type": account_type}, ensure_ascii=False), now),
            )
        return account_id
    except sqlite3.IntegrityError as exc:
        raise FinanceError(str(exc)) from exc


def record_expense(
    connection: sqlite3.Connection, *, amount_minor: int, currency_code: str,
    occurred_on: str, description: str, party_id: int | None = None,
    account_id: int | None = None,
) -> int:
    amount_minor = _positive_int(amount_minor, "amount_minor")
    if not isinstance(currency_code, str) or not re.fullmatch(r"[A-Za-z]{3}", currency_code, flags=re.ASCII):
        raise FinanceError("currency_code must be a 3-letter code")
    if not isinstance(occurred_on, str):
        raise FinanceError("occurred_on must use YYYY-MM-DD format")
    try:
        parsed_date = date.fromisoformat(occurred_on)
    except ValueError as exc:
        raise FinanceError("occurred_on must use YYYY-MM-DD format") from exc
    if parsed_date.isoformat() != occurred_on:
        raise FinanceError("occurred_on must use YYYY-MM-DD format")
    if not isinstance(description, str) or not description.strip():
        raise FinanceError("description is required")
    if party_id is not None:
        _positive_int(party_id, "party_id")
        if not connection.execute("SELECT 1 FROM parties WHERE id=? AND is_active=1", (party_id,)).fetchone():
            raise FinanceError("active party not found")
    account_id = resolve_account(connection, account_id, currency_code)
    now = datetime.now(timezone.utc).isoformat()
    source_id = uuid.uuid4().hex
    try:
        with connection:
            cursor = connection.execute(
                """INSERT INTO financial_transactions(party_id,account_id,transaction_type,amount_minor,currency_code,
                   source_type,source_id,description,occurred_at,created_at)
                   VALUES(?,?,'expense',?,?,'manual_expense',?,?,?,?)""",
                (party_id, account_id, amount_minor, currency_code.upper(), source_id,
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



def record_settlement(
    connection: sqlite3.Connection, *, transaction_type: str, party_id: int,
    account_id: int, amount_minor: int, currency_code: str,
    occurred_on: str, description: str,
) -> int:
    if transaction_type not in {"collection", "payment", "refund"}:
        raise FinanceError("transaction_type must be collection, payment, or refund")
    party_id = _positive_int(party_id, "party_id")
    amount_minor = _positive_int(amount_minor, "amount_minor")
    if not isinstance(currency_code, str) or not re.fullmatch(r"[A-Za-z]{3}", currency_code, flags=re.ASCII):
        raise FinanceError("currency_code must be a 3-letter code")
    if not isinstance(occurred_on, str):
        raise FinanceError("occurred_on must use YYYY-MM-DD format")
    try:
        parsed_date = date.fromisoformat(occurred_on)
    except ValueError as exc:
        raise FinanceError("occurred_on must use YYYY-MM-DD format") from exc
    if parsed_date.isoformat() != occurred_on:
        raise FinanceError("occurred_on must use YYYY-MM-DD format")
    if not isinstance(description, str) or not description.strip():
        raise FinanceError("description is required")

    account_id = resolve_account(connection, account_id, currency_code)
    connection.execute("BEGIN IMMEDIATE")
    try:
        party = connection.execute(
            "SELECT party_type FROM parties WHERE id=? AND is_active=1", (party_id,)
        ).fetchone()
        if party is None:
            raise FinanceError("active party not found")
        if transaction_type in {"collection", "refund"} and party["party_type"] not in {"customer", "both"}:
            raise FinanceError("customer settlement requires a customer or both-type party")
        if transaction_type == "payment" and party["party_type"] not in {"supplier", "both"}:
            raise FinanceError("payment requires a supplier or both-type party")

        if transaction_type == "collection":
            balance = connection.execute(
                """SELECT COALESCE(SUM(CASE WHEN transaction_type='receivable' THEN amount_minor
                                            WHEN transaction_type IN ('collection','refund') THEN -amount_minor
                                            WHEN transaction_type='adjustment' AND source_type='sales_return_refund_settlement' THEN amount_minor
                                            ELSE 0 END),0)
                   FROM financial_transactions WHERE party_id=? AND currency_code=?""",
                (party_id, currency_code.upper()),
            ).fetchone()[0]
            if amount_minor > int(balance):
                raise FinanceError("settlement amount exceeds the open party balance")
            stored_type, source_type = "collection", "manual_settlement"
        elif transaction_type == "payment":
            balance = connection.execute(
                """SELECT COALESCE(SUM(CASE WHEN transaction_type='payable' THEN amount_minor
                                            WHEN transaction_type='payment' THEN -amount_minor
                                            WHEN transaction_type='adjustment' AND source_type='purchase_return' THEN -amount_minor
                                            ELSE 0 END),0)
                   FROM financial_transactions WHERE party_id=? AND currency_code=?""",
                (party_id, currency_code.upper()),
            ).fetchone()[0]
            if amount_minor > int(balance):
                raise FinanceError("settlement amount exceeds the open party balance")
            stored_type, source_type = "payment", "manual_settlement"
        else:
            balance = connection.execute(
                """SELECT COALESCE(SUM(CASE WHEN transaction_type='receivable' THEN amount_minor
                                            WHEN transaction_type IN ('collection','refund') THEN -amount_minor
                                            WHEN transaction_type='adjustment' AND source_type='sales_return_refund_settlement' THEN amount_minor
                                            ELSE 0 END),0)
                   FROM financial_transactions WHERE party_id=? AND currency_code=?""",
                (party_id, currency_code.upper()),
            ).fetchone()[0]
            if int(balance) >= 0 or amount_minor > abs(int(balance)):
                raise FinanceError("refund amount exceeds the customer's credit balance")
            stored_type, source_type = "adjustment", "sales_return_refund_settlement"

        now = datetime.now(timezone.utc).isoformat()
        source_id = uuid.uuid4().hex
        cursor = connection.execute(
            """INSERT INTO financial_transactions(party_id,account_id,transaction_type,amount_minor,
               currency_code,source_type,source_id,description,occurred_at,created_at)
               VALUES(?,?,?,?,?,?,?,?,?,?)""",
            (party_id, account_id, stored_type, amount_minor, currency_code.upper(),
             source_type, source_id, description.strip(), occurred_on, now),
        )
        settlement_id = int(cursor.lastrowid)
        connection.execute(
            """INSERT INTO audit_log(event_type,entity_type,entity_id,event_payload,created_at)
               VALUES('settlement_recorded','financial_transaction',?,?,?)""",
            (str(settlement_id), json.dumps({
                "transaction_type": transaction_type, "party_id": party_id,
                "account_id": account_id, "amount_minor": amount_minor,
            }, ensure_ascii=False), now),
        )
        connection.commit()
        return settlement_id
    except (sqlite3.Error, FinanceError) as exc:
        connection.rollback()
        if isinstance(exc, FinanceError):
            raise
        raise FinanceError(str(exc)) from exc
