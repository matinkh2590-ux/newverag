from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import date, datetime, timezone

from app.application.services.costing_service import (
    CostingError, WeightedAverageState, consume_sale, receive_purchase,
)


class InventoryError(ValueError):
    """Invalid inventory operation."""


def post_inventory_adjustment(
    connection: sqlite3.Connection, *, variant_id: int,
    quantity_delta_micros: int, reason: str, occurred_on: str,
    unit_cost_minor: int | None = None,
) -> int:
    if isinstance(variant_id, bool) or not isinstance(variant_id, int) or variant_id < 1:
        raise InventoryError("variant_id must be a positive integer")
    if isinstance(quantity_delta_micros, bool) or not isinstance(quantity_delta_micros, int) or quantity_delta_micros == 0:
        raise InventoryError("quantity_delta_micros must be a non-zero integer")
    if not isinstance(reason, str) or not reason.strip():
        raise InventoryError("reason is required")
    if not isinstance(occurred_on, str):
        raise InventoryError("occurred_on must use YYYY-MM-DD format")
    try:
        date.fromisoformat(occurred_on)
    except ValueError as exc:
        raise InventoryError("occurred_on must use YYYY-MM-DD format") from exc
    if unit_cost_minor is not None and (
        isinstance(unit_cost_minor, bool) or not isinstance(unit_cost_minor, int) or unit_cost_minor < 0
    ):
        raise InventoryError("unit_cost_minor must be a non-negative integer")

    now = datetime.now(timezone.utc).isoformat()
    source_id = uuid.uuid4().hex
    connection.execute("BEGIN IMMEDIATE")
    try:
        if not connection.execute(
            "SELECT 1 FROM product_variants WHERE id=? AND is_active=1", (variant_id,)
        ).fetchone():
            raise InventoryError("active variant not found")
        row = connection.execute(
            "SELECT quantity_micros,inventory_value_minor FROM variant_inventory_valuation WHERE variant_id=?",
            (variant_id,),
        ).fetchone()
        state = WeightedAverageState(
            int(row["quantity_micros"]), int(row["inventory_value_minor"])
        ) if row else WeightedAverageState()

        if quantity_delta_micros > 0:
            if unit_cost_minor is None:
                if state.quantity_micros <= 0:
                    raise InventoryError("unit cost is required when opening stock is zero")
                unit_cost_minor = (2 * state.inventory_value_minor * 1_000_000 + state.quantity_micros) // (2 * state.quantity_micros)
            value_minor = (quantity_delta_micros * unit_cost_minor + 500_000) // 1_000_000
            next_state = receive_purchase(
                state, quantity_micros=quantity_delta_micros, landed_cost_minor=value_minor
            )
            unit_cost_snapshot = unit_cost_minor
        else:
            if unit_cost_minor is not None:
                raise InventoryError("unit cost is not accepted for negative stock adjustments")
            next_state, value_minor = consume_sale(
                state, quantity_micros=-quantity_delta_micros
            )
            unit_cost_snapshot = (value_minor * 1_000_000 + (-quantity_delta_micros) // 2) // (-quantity_delta_micros)

        connection.execute(
            """INSERT INTO variant_inventory_valuation(variant_id,quantity_micros,
               inventory_value_minor,updated_at) VALUES(?,?,?,?)
               ON CONFLICT(variant_id) DO UPDATE SET quantity_micros=excluded.quantity_micros,
               inventory_value_minor=excluded.inventory_value_minor,updated_at=excluded.updated_at""",
            (variant_id, next_state.quantity_micros, next_state.inventory_value_minor, now),
        )
        cursor = connection.execute(
            """INSERT INTO inventory_adjustments(source_id,variant_id,quantity_delta_micros,
               value_minor,reason,occurred_at,created_at) VALUES(?,?,?,?,?,?,?)""",
            (source_id, variant_id, quantity_delta_micros, value_minor, reason.strip(), occurred_on, now),
        )
        adjustment_id = int(cursor.lastrowid)
        connection.execute(
            """INSERT INTO stock_movements(variant_id,quantity_delta_micros,movement_type,
               source_type,source_id,source_line_id,unit_cost_snapshot_minor,occurred_at,created_at)
               VALUES(?,?,'adjustment','manual_adjustment',?,'1',?,?,?)""",
            (variant_id, quantity_delta_micros, source_id, unit_cost_snapshot, occurred_on, now),
        )
        connection.execute(
            """INSERT INTO audit_log(event_type,entity_type,entity_id,event_payload,created_at)
               VALUES('inventory_adjusted','inventory_adjustment',?,?,?)""",
            (str(adjustment_id), json.dumps({
                "variant_id": variant_id, "quantity_delta_micros": quantity_delta_micros,
                "value_minor": value_minor, "reason": reason.strip(),
            }, ensure_ascii=False), now),
        )
        connection.commit()
        return adjustment_id
    except (sqlite3.Error, CostingError, InventoryError) as exc:
        connection.rollback()
        if isinstance(exc, InventoryError):
            raise
        raise InventoryError(str(exc)) from exc
