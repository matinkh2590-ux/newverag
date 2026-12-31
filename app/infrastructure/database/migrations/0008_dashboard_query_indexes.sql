-- Cover the dashboard's date-filtered aggregate queries without changing
-- any accounting or inventory calculation semantics.

CREATE INDEX IF NOT EXISTS idx_financial_currency_day
ON financial_transactions(currency_code, substr(occurred_at, 1, 10));

CREATE INDEX IF NOT EXISTS idx_sales_status_day
ON sales_documents(currency_code, document_date, status);

CREATE INDEX IF NOT EXISTS idx_purchases_status_day
ON purchase_documents(currency_code, document_date, status);

CREATE INDEX IF NOT EXISTS idx_inventory_adjustments_day
ON inventory_adjustments(occurred_at);
