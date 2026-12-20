CREATE TABLE purchase_returns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    purchase_id INTEGER NOT NULL REFERENCES purchase_documents(id) ON DELETE RESTRICT,
    document_number TEXT NOT NULL UNIQUE,
    document_date TEXT NOT NULL,
    supplier_id INTEGER NOT NULL REFERENCES parties(id) ON DELETE RESTRICT,
    total_credit_minor INTEGER NOT NULL CHECK (total_credit_minor >= 0),
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE INDEX idx_purchase_returns_document ON purchase_returns(purchase_id);

CREATE TABLE purchase_return_lines (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    return_id INTEGER NOT NULL REFERENCES purchase_returns(id) ON DELETE RESTRICT,
    purchase_line_id INTEGER NOT NULL REFERENCES purchase_lines(id) ON DELETE RESTRICT,
    variant_id INTEGER NOT NULL REFERENCES product_variants(id) ON DELETE RESTRICT,
    quantity_micros INTEGER NOT NULL CHECK (quantity_micros > 0),
    supplier_credit_minor INTEGER NOT NULL CHECK (supplier_credit_minor >= 0),
    inventory_value_removed_minor INTEGER NOT NULL CHECK (inventory_value_removed_minor >= 0),
    variance_minor INTEGER NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX idx_purchase_return_lines_original ON purchase_return_lines(purchase_line_id);

CREATE TABLE sales_returns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sale_id INTEGER NOT NULL REFERENCES sales_documents(id) ON DELETE RESTRICT,
    document_number TEXT NOT NULL UNIQUE,
    document_date TEXT NOT NULL,
    customer_id INTEGER REFERENCES parties(id) ON DELETE RESTRICT,
    refund_total_minor INTEGER NOT NULL CHECK (refund_total_minor >= 0),
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE INDEX idx_sales_returns_document ON sales_returns(sale_id);

CREATE TABLE sales_return_lines (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    return_id INTEGER NOT NULL REFERENCES sales_returns(id) ON DELETE RESTRICT,
    sales_line_id INTEGER NOT NULL REFERENCES sales_lines(id) ON DELETE RESTRICT,
    variant_id INTEGER NOT NULL REFERENCES product_variants(id) ON DELETE RESTRICT,
    quantity_micros INTEGER NOT NULL CHECK (quantity_micros > 0),
    refund_minor INTEGER NOT NULL CHECK (refund_minor >= 0),
    restockable INTEGER NOT NULL CHECK (restockable IN (0,1)),
    cogs_reversed_minor INTEGER NOT NULL CHECK (cogs_reversed_minor >= 0),
    created_at TEXT NOT NULL
);
CREATE INDEX idx_sales_return_lines_original ON sales_return_lines(sales_line_id);

CREATE TRIGGER purchase_returns_no_update
BEFORE UPDATE ON purchase_returns BEGIN
    SELECT RAISE(ABORT, 'purchase returns are immutable');
END;
CREATE TRIGGER purchase_returns_no_delete
BEFORE DELETE ON purchase_returns BEGIN
    SELECT RAISE(ABORT, 'purchase returns are immutable');
END;
CREATE TRIGGER purchase_return_lines_no_update
BEFORE UPDATE ON purchase_return_lines BEGIN
    SELECT RAISE(ABORT, 'purchase return lines are immutable');
END;
CREATE TRIGGER purchase_return_lines_no_delete
BEFORE DELETE ON purchase_return_lines BEGIN
    SELECT RAISE(ABORT, 'purchase return lines are immutable');
END;
CREATE TRIGGER sales_returns_no_update
BEFORE UPDATE ON sales_returns BEGIN
    SELECT RAISE(ABORT, 'sales returns are immutable');
END;
CREATE TRIGGER sales_returns_no_delete
BEFORE DELETE ON sales_returns BEGIN
    SELECT RAISE(ABORT, 'sales returns are immutable');
END;
CREATE TRIGGER sales_return_lines_no_update
BEFORE UPDATE ON sales_return_lines BEGIN
    SELECT RAISE(ABORT, 'sales return lines are immutable');
END;
CREATE TRIGGER sales_return_lines_no_delete
BEFORE DELETE ON sales_return_lines BEGIN
    SELECT RAISE(ABORT, 'sales return lines are immutable');
END;
