from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

QUANTITY_SCALE = 1_000_000


class CostingError(ValueError):
    """Invalid purchase-cost allocation or inventory valuation input."""


@dataclass(frozen=True)
class PurchaseCostLine:
    line_id: int
    quantity_micros: int
    unit_purchase_price_minor: int
    line_discount_minor: int = 0
    specific_expense_minor: int = 0


@dataclass(frozen=True)
class CostAllocation:
    line_id: int
    net_goods_value_minor: int
    specific_expense_minor: int
    shared_expense_minor: int

    @property
    def landed_cost_minor(self) -> int:
        return (self.net_goods_value_minor + self.specific_expense_minor
                + self.shared_expense_minor)


@dataclass(frozen=True)
class WeightedAverageState:
    quantity_micros: int = 0
    inventory_value_minor: int = 0

    @property
    def average_unit_cost_minor(self) -> int:
        if self.quantity_micros == 0:
            return 0
        return _round_half_up(self.inventory_value_minor * QUANTITY_SCALE,
                              self.quantity_micros)


def _require_int(value: int, field: str, *, minimum: int = 0) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise CostingError(f"{field} must be an integer >= {minimum}")


def _round_half_up(numerator: int, denominator: int) -> int:
    if denominator <= 0:
        raise CostingError("denominator must be positive")
    return (2 * numerator + denominator) // (2 * denominator)


def _net_goods_value(line: PurchaseCostLine) -> int:
    _require_int(line.line_id, "line_id", minimum=1)
    _require_int(line.quantity_micros, "quantity_micros", minimum=1)
    _require_int(line.unit_purchase_price_minor, "unit_purchase_price_minor")
    _require_int(line.line_discount_minor, "line_discount_minor")
    _require_int(line.specific_expense_minor, "specific_expense_minor")
    gross = _round_half_up(
        line.quantity_micros * line.unit_purchase_price_minor, QUANTITY_SCALE
    )
    if line.line_discount_minor > gross:
        raise CostingError("line discount cannot exceed goods value")
    return gross - line.line_discount_minor


def allocate_shared_expense(
    lines: Sequence[PurchaseCostLine], shared_expense_minor: int
) -> tuple[CostAllocation, ...]:
    """Allocate a shared invoice expense by net goods value, using integer math.

    Largest-remainder allocation makes the result deterministic and guarantees
    that all allocated shares sum exactly to the invoice-level expense.
    """
    _require_int(shared_expense_minor, "shared_expense_minor")
    if not lines:
        if shared_expense_minor:
            raise CostingError("shared expense requires at least one purchase line")
        return ()

    ids = [line.line_id for line in lines]
    if len(set(ids)) != len(ids):
        raise CostingError("purchase line IDs must be unique")

    net_values = [_net_goods_value(line) for line in lines]
    basis_total = sum(net_values)
    if shared_expense_minor and basis_total <= 0:
        raise CostingError("shared expense cannot be allocated without positive goods value")

    if shared_expense_minor == 0:
        shares = [0] * len(lines)
    else:
        floors = [(shared_expense_minor * value) // basis_total
                  for value in net_values]
        remainders = [(shared_expense_minor * value) % basis_total
                      for value in net_values]
        remaining = shared_expense_minor - sum(floors)
        # Stable tie-break: original line order.
        order = sorted(range(len(lines)), key=lambda i: (-remainders[i], i))
        shares = floors[:]
        for index in order[:remaining]:
            shares[index] += 1

    return tuple(
        CostAllocation(
            line_id=line.line_id,
            net_goods_value_minor=net_values[index],
            specific_expense_minor=line.specific_expense_minor,
            shared_expense_minor=shares[index],
        )
        for index, line in enumerate(lines)
    )


def receive_purchase(
    state: WeightedAverageState, *, quantity_micros: int, landed_cost_minor: int
) -> WeightedAverageState:
    """Apply a posted receipt to moving weighted-average inventory."""
    _require_int(state.quantity_micros, "stock quantity")
    _require_int(state.inventory_value_minor, "inventory value")
    _require_int(quantity_micros, "quantity_micros", minimum=1)
    _require_int(landed_cost_minor, "landed_cost_minor")
    if state.quantity_micros == 0 and state.inventory_value_minor != 0:
        raise CostingError("zero-quantity inventory cannot carry a value")
    if state.quantity_micros > 0 and state.inventory_value_minor < 0:
        raise CostingError("inventory value cannot be negative")
    return WeightedAverageState(
        quantity_micros=state.quantity_micros + quantity_micros,
        inventory_value_minor=state.inventory_value_minor + landed_cost_minor,
    )


def consume_sale(
    state: WeightedAverageState, *, quantity_micros: int
) -> tuple[WeightedAverageState, int]:
    """Consume stock at its current moving average and return (new state, COGS).

    The final sale of all remaining stock consumes the exact remaining inventory
    value, preventing residual pennies/minor-units from being stranded.
    """
    _require_int(state.quantity_micros, "stock quantity")
    _require_int(state.inventory_value_minor, "inventory value")
    _require_int(quantity_micros, "quantity_micros", minimum=1)
    if state.quantity_micros <= 0:
        raise CostingError("insufficient stock")
    if quantity_micros > state.quantity_micros:
        raise CostingError("insufficient stock")
    if state.inventory_value_minor < 0:
        raise CostingError("inventory value cannot be negative")

    if quantity_micros == state.quantity_micros:
        cogs = state.inventory_value_minor
    else:
        cogs = _round_half_up(
            state.inventory_value_minor * quantity_micros,
            state.quantity_micros,
        )
    remaining = WeightedAverageState(
        quantity_micros=state.quantity_micros - quantity_micros,
        inventory_value_minor=state.inventory_value_minor - cogs,
    )
    return remaining, cogs
