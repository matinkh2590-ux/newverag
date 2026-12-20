-- Core business records. Amounts are integer minor units; quantities are integer micro-units.
-- Posted stock and financial effects are append-only and must be corrected by compensating entries.

CREATE TABLE business_profile (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    business_name TEXT NOT NULL DEFAULT '',
    currency_code TEXT NOT NULL DEFAULT 'IRR' CHECK (length(currency_code) = 3),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE product_categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    parent_id INTEGER REFERENCES product_categories(id) ON DELETE RESTRICT,
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(name, parent_id)
);

CREATE TABLE products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sku TEXT UNIQUE,
    name TEXT NOT NULL,
    category_id INTEGER REFERENCES product_categories(id) ON DELETE RESTRICT,
    description TEXT NOT NULL DEFAULT '',
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX idx_products_name ON products(name);
CREATE INDEX idx_products_category ON products(category_id, is_active);

CREATE TABLE product_variants (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE RESTRICT,
    variant_code TEXT UNIQUE,
    title TEXT NOT NULL DEFAULT '',
    attributes_json TEXT NOT NULL DEFAULT '{}',
    purchase_price_minor INTEGER NOT NULL DEFAULT 0 CHECK (purchase_price_minor >= 0),
    sale_price_minor INTEGER NOT NULL DEFAULT 0 CHECK (sale_price_minor >= 0),
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX idx_variants_product ON product_variants(product_id, is_active);

CREATE TABLE barcode_registry (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    variant_id INTEGER NOT NULL REFERENCES product_variants(id) ON DELETE RESTRICT,
    barcode TEXT NOT NULL UNIQUE,
    symbology TEXT NOT NULL,
    created_at TEXT NOT NULL,
    retired_at TEXT
);

CREATE INDEX idx_barcode_variant ON barcode_registry(variant_id);

CREATE TRIGGER barcode_value_is_immutable
BEFORE UPDATE OF barcode ON barcode_registry
BEGIN
    SELECT RAISE(ABORT, 'barcode values are immutable');
END;

CREATE TRIGGER barcode_registry_no_delete
BEFORE DELETE ON barcode_registry
BEGIN
    SELECT RAISE(ABORT, 'barcode records cannot be deleted; retire them instead');
END;

CREATE TABLE parties (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    party_type TEXT NOT NULL CHECK (party_type IN ('customer', 'supplier', 'both')),
    display_name TEXT NOT NULL,
    phone TEXT,
    email TEXT,
    address TEXT,
    notes TEXT NOT NULL DEFAULT '',
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX idx_parties_name ON parties(display_name);
CREATE INDEX idx_parties_phone ON parties(phone);

CREATE TABLE purchase_documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    document_number TEXT NOT NULL UNIQUE,
    supplier_id INTEGER NOT NULL REFERENCES parties(id) ON DELETE RESTRICT,
    status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'posted', 'void')),
    document_date TEXT NOT NULL,
    currency_code TEXT NOT NULL CHECK (length(currency_code) = 3),
    subtotal_minor INTEGER NOT NULL DEFAULT 0 CHECK (subtotal_minor >= 0),
    discount_minor INTEGER NOT NULL DEFAULT 0 CHECK (discount_minor >= 0),
    extra_cost_minor INTEGER NOT NULL DEFAULT 0 CHECK (extra_cost_minor >= 0),
    total_minor INTEGER NOT NULL DEFAULT 0 CHECK (total_minor >= 0),
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    posted_at TEXT
);

CREATE TABLE purchase_lines (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    purchase_id INTEGER NOT NULL REFERENCES purchase_documents(id) ON DELETE RESTRICT,
    variant_id INTEGER NOT NULL REFERENCES product_variants(id) ON DELETE RESTRICT,
    quantity_micros INTEGER NOT NULL CHECK (quantity_micros > 0),
    unit_cost_minor INTEGER NOT NULL CHECK (unit_cost_minor >= 0),
    discount_minor INTEGER NOT NULL DEFAULT 0 CHECK (discount_minor >= 0),
    line_total_minor INTEGER NOT NULL CHECK (line_total_minor >= 0),
    created_at TEXT NOT NULL
);

CREATE INDEX idx_purchase_lines_document ON purchase_lines(purchase_id);
CREATE INDEX idx_purchase_lines_variant ON purchase_lines(variant_id);

CREATE TABLE sales_documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    document_number TEXT NOT NULL UNIQUE,
    customer_id INTEGER REFERENCES parties(id) ON DELETE RESTRICT,
    status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'posted', 'void')),
    document_date TEXT NOT NULL,
    currency_code TEXT NOT NULL CHECK (length(currency_code) = 3),
    subtotal_minor INTEGER NOT NULL DEFAULT 0 CHECK (subtotal_minor >= 0),
    discount_minor INTEGER NOT NULL DEFAULT 0 CHECK (discount_minor >= 0),
    tax_minor INTEGER NOT NULL DEFAULT 0 CHECK (tax_minor >= 0),
    total_minor INTEGER NOT NULL DEFAULT 0 CHECK (total_minor >= 0),
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    posted_at TEXT
);

CREATE TABLE sales_lines (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sale_id INTEGER NOT NULL REFERENCES sales_documents(id) ON DELETE RESTRICT,
    variant_id INTEGER NOT NULL REFERENCES product_variants(id) ON DELETE RESTRICT,
    quantity_micros INTEGER NOT NULL CHECK (quantity_micros > 0),
    unit_price_minor INTEGER NOT NULL CHECK (unit_price_minor >= 0),
    unit_cost_snapshot_minor INTEGER NOT NULL CHECK (unit_cost_snapshot_minor >= 0),
    discount_minor INTEGER NOT NULL DEFAULT 0 CHECK (discount_minor >= 0),
    line_total_minor INTEGER NOT NULL CHECK (line_total_minor >= 0),
    created_at TEXT NOT NULL
);

CREATE INDEX idx_sales_lines_document ON sales_lines(sale_id);
CREATE INDEX idx_sales_lines_variant ON sales_lines(variant_id);

CREATE TABLE stock_movements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    variant_id INTEGER NOT NULL REFERENCES product_variants(id) ON DELETE RESTRICT,
    quantity_delta_micros INTEGER NOT NULL CHECK (quantity_delta_micros <> 0),
    movement_type TEXT NOT NULL CHECK (movement_type IN ('purchase', 'sale', 'sale_return', 'purchase_return', 'adjustment', 'opening')),
    source_type TEXT NOT NULL,
    source_id TEXT NOT NULL,
    source_line_id TEXT,
    unit_cost_snapshot_minor INTEGER CHECK (unit_cost_snapshot_minor IS NULL OR unit_cost_snapshot_minor >= 0),
    occurred_at TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE(source_type, source_id, source_line_id, movement_type)
);

CREATE INDEX idx_stock_variant_time ON stock_movements(variant_id, occurred_at, id);
CREATE INDEX idx_stock_source ON stock_movements(source_type, source_id);

CREATE TRIGGER stock_movements_no_update
BEFORE UPDATE ON stock_movements
BEGIN
    SELECT RAISE(ABORT, 'stock movements are append-only');
END;

CREATE TRIGGER stock_movements_no_delete
BEFORE DELETE ON stock_movements
BEGIN
    SELECT RAISE(ABORT, 'stock movements are append-only');
END;

CREATE TABLE financial_transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    party_id INTEGER REFERENCES parties(id) ON DELETE RESTRICT,
    transaction_type TEXT NOT NULL CHECK (transaction_type IN ('income', 'expense', 'receivable', 'payable', 'collection', 'payment', 'refund', 'adjustment')),
    amount_minor INTEGER NOT NULL CHECK (amount_minor > 0),
    currency_code TEXT NOT NULL CHECK (length(currency_code) = 3),
    source_type TEXT,
    source_id TEXT,
    description TEXT NOT NULL DEFAULT '',
    occurred_at TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX idx_financial_party_time ON financial_transactions(party_id, occurred_at, id);
CREATE INDEX idx_financial_type_time ON financial_transactions(transaction_type, occurred_at);

CREATE TRIGGER financial_transactions_no_update
BEFORE UPDATE ON financial_transactions
BEGIN
    SELECT RAISE(ABORT, 'financial transactions are append-only');
END;

CREATE TRIGGER financial_transactions_no_delete
BEFORE DELETE ON financial_transactions
BEGIN
    SELECT RAISE(ABORT, 'financial transactions are append-only');
END;

CREATE TABLE app_settings (
    setting_key TEXT PRIMARY KEY,
    setting_value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
