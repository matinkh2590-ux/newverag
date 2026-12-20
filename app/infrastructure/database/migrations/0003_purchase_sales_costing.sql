-- Purchase landed-cost detail and a transactionally maintained moving-average projection.
ALTER TABLE purchase_lines ADD COLUMN specific_expense_minor INTEGER NOT NULL DEFAULT 0 CHECK (specific_expense_minor >= 0);
ALTER TABLE purchase_lines ADD COLUMN shared_expense_minor INTEGER NOT NULL DEFAULT 0 CHECK (shared_expense_minor >= 0);
ALTER TABLE purchase_lines ADD COLUMN landed_cost_minor INTEGER NOT NULL DEFAULT 0 CHECK (landed_cost_minor >= 0);

CREATE TABLE purchase_shared_expenses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    purchase_id INTEGER NOT NULL REFERENCES purchase_documents(id) ON DELETE RESTRICT,
    title TEXT NOT NULL,
    amount_minor INTEGER NOT NULL CHECK (amount_minor > 0),
    created_at TEXT NOT NULL
);
CREATE INDEX idx_purchase_shared_expenses_document ON purchase_shared_expenses(purchase_id);

CREATE TABLE variant_inventory_valuation (
    variant_id INTEGER PRIMARY KEY REFERENCES product_variants(id) ON DELETE RESTRICT,
    quantity_micros INTEGER NOT NULL DEFAULT 0 CHECK (quantity_micros >= 0),
    inventory_value_minor INTEGER NOT NULL DEFAULT 0 CHECK (inventory_value_minor >= 0),
    updated_at TEXT NOT NULL,
    CHECK ((quantity_micros > 0) OR inventory_value_minor = 0)
);

ALTER TABLE sales_lines ADD COLUMN line_cost_total_minor INTEGER NOT NULL DEFAULT 0 CHECK (line_cost_total_minor >= 0);

CREATE TRIGGER purchase_shared_expenses_no_update
BEFORE UPDATE ON purchase_shared_expenses BEGIN
    SELECT RAISE(ABORT, 'posted purchase expense records are immutable');
END;
CREATE TRIGGER purchase_shared_expenses_no_delete
BEFORE DELETE ON purchase_shared_expenses BEGIN
    SELECT RAISE(ABORT, 'posted purchase expense records are immutable');
END;
