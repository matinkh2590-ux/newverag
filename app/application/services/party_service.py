from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone


class PartyError(ValueError):
    """Invalid or conflicting party operation."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def create_party(
    connection: sqlite3.Connection,
    *,
    party_type: str,
    display_name: str,
    phone: str | None = None,
    email: str | None = None,
    address: str | None = None,
    notes: str = "",
) -> int:
    if party_type not in {"customer", "supplier", "both"}:
        raise PartyError("party_type must be customer, supplier or both")
    display_name = display_name.strip() if isinstance(display_name, str) else ""
    if not display_name:
        raise PartyError("display_name is required")
    now = _now()
    with connection:
        cursor = connection.execute(
            """INSERT INTO parties(
               party_type, display_name, phone, email, address, notes, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (party_type, display_name, phone.strip() if phone else None,
             email.strip() if email else None, address.strip() if address else None,
             notes.strip(), now, now),
        )
        party_id = int(cursor.lastrowid)
        connection.execute(
            """INSERT INTO audit_log(event_type, entity_type, entity_id, event_payload, created_at)
               VALUES ('created', 'party', ?, ?, ?)""",
            (str(party_id), json.dumps({"party_type": party_type,
                                       "display_name": display_name}, ensure_ascii=False), now),
        )
    return party_id


def update_party(
    connection: sqlite3.Connection,
    party_id: int,
    *,
    party_type: str,
    display_name: str,
    phone: str | None = None,
    email: str | None = None,
    address: str | None = None,
    notes: str = "",
    is_active: bool = True,
) -> None:
    if party_type not in {"customer", "supplier", "both"}:
        raise PartyError("party_type must be customer, supplier or both")
    display_name = display_name.strip() if isinstance(display_name, str) else ""
    if not display_name:
        raise PartyError("display_name is required")
    now = _now()
    with connection:
        cursor = connection.execute(
            """UPDATE parties SET party_type=?, display_name=?, phone=?, email=?, address=?,
               notes=?, is_active=?, updated_at=? WHERE id=?""",
            (party_type, display_name, phone.strip() if phone else None,
             email.strip() if email else None, address.strip() if address else None,
             notes.strip(), int(is_active), now, party_id),
        )
        if cursor.rowcount != 1:
            raise PartyError("party not found")
        connection.execute(
            """INSERT INTO audit_log(event_type, entity_type, entity_id, event_payload, created_at)
               VALUES ('updated', 'party', ?, ?, ?)""",
            (str(party_id), json.dumps({"party_type": party_type,
                                       "display_name": display_name,
                                       "is_active": is_active}, ensure_ascii=False), now),
        )
