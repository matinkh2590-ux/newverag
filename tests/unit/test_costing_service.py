import pytest

from app.application.services.costing_service import (
    CostingError,
    PurchaseCostLine,
    WeightedAverageState,
    allocate_shared_expense,
    consume_sale,
    receive_purchase,
)


def test_shared_expense_is_allocated_by_net_goods_value_and_sums_exactly():
    lines = [
        PurchaseCostLine(10, 1_000_000, 1000, specific_expense_minor=50),
        PurchaseCostLine(20, 2_000_000, 1000, line_discount_minor=200),
        PurchaseCostLine(30, 1_000_000, 0),
    ]
    allocations = allocate_shared_expense(lines, 101)
    assert [row.net_goods_value_minor for row in allocations] == [1000, 1800, 0]
    assert [row.shared_expense_minor for row in allocations] == [36, 65, 0]
    assert sum(row.shared_expense_minor for row in allocations) == 101
    assert allocations[0].landed_cost_minor == 1086
    assert allocations[1].landed_cost_minor == 1865


def test_shared_expense_rounding_is_deterministic_and_preserves_total():
    lines = [
        PurchaseCostLine(1, 1_000_000, 1),
        PurchaseCostLine(2, 1_000_000, 1),
        PurchaseCostLine(3, 1_000_000, 1),
    ]
    first = allocate_shared_expense(lines, 2)
    second = allocate_shared_expense(lines, 2)
    assert first == second
    assert [row.shared_expense_minor for row in first] == [1, 1, 0]
    assert sum(row.shared_expense_minor for row in first) == 2


def test_empty_or_zero_cost_allocation_is_safe():
    assert allocate_shared_expense([], 0) == ()
    with pytest.raises(CostingError, match="at least one"):
        allocate_shared_expense([], 1)
    with pytest.raises(CostingError, match="positive goods value"):
        allocate_shared_expense([PurchaseCostLine(1, 1_000_000, 0)], 1)


def test_allocation_rejects_invalid_or_duplicate_lines():
    with pytest.raises(CostingError, match="unique"):
        allocate_shared_expense([
            PurchaseCostLine(1, 1_000_000, 10),
            PurchaseCostLine(1, 1_000_000, 20),
        ], 5)
    with pytest.raises(CostingError, match="discount"):
        allocate_shared_expense(
            [PurchaseCostLine(1, 1_000_000, 10, line_discount_minor=11)], 0
        )
    with pytest.raises(CostingError):
        allocate_shared_expense([PurchaseCostLine(1, 0, 10)], 0)


def test_moving_average_receipt_and_sale_snapshot_cost():
    state = WeightedAverageState()
    state = receive_purchase(state, quantity_micros=2_000_000, landed_cost_minor=2000)
    assert state.average_unit_cost_minor == 1000

    state = receive_purchase(state, quantity_micros=1_000_000, landed_cost_minor=1500)
    assert state.quantity_micros == 3_000_000
    assert state.inventory_value_minor == 3500
    assert state.average_unit_cost_minor == 1167

    remaining, cogs = consume_sale(state, quantity_micros=1_000_000)
    assert cogs == 1167
    assert remaining.quantity_micros == 2_000_000
    assert remaining.inventory_value_minor == 2333


def test_final_sale_consumes_exact_remaining_value():
    state = WeightedAverageState(3_000_000, 100)
    remaining, cogs = consume_sale(state, quantity_micros=3_000_000)
    assert cogs == 100
    assert remaining == WeightedAverageState(0, 0)


def test_sale_cannot_consume_more_than_available_stock():
    with pytest.raises(CostingError, match="insufficient stock"):
        consume_sale(WeightedAverageState(1_000_000, 500), quantity_micros=2_000_000)


def test_money_and_quantities_reject_float_and_boolean_values():
    with pytest.raises(CostingError):
        receive_purchase(WeightedAverageState(), quantity_micros=1.5, landed_cost_minor=10)
    with pytest.raises(CostingError):
        receive_purchase(WeightedAverageState(), quantity_micros=1_000_000, landed_cost_minor=True)
