CREATE TABLE inventory_adjustments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_id TEXT NOT NULL UNIQUE,
    variant_id INTEGER NOT NULL REFERENCES product_variants(id) ON DELETE RESTRICT,
    quantity_delta_micros INTEGER NOT NULL CHECK (quantity_delta_micros <> 0),
    value_minor INTEGER NOT NULL CHECK (value_minor >= 0),
    reason TEXT NOT NULL,
    occurred_at TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX idx_inventory_adjustments_variant ON inventory_adjustments(variant_id,occurred_at,id);
CREATE TRIGGER inventory_adjustments_no_update
BEFORE UPDATE ON inventory_adjustments BEGIN
    SELECT RAISE(ABORT, 'inventory adjustments are immutable');
END;
CREATE TRIGGER inventory_adjustments_no_delete
BEFORE DELETE ON inventory_adjustments BEGIN
    SELECT RAISE(ABORT, 'inventory adjustments are immutable');
END;
