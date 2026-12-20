CREATE TABLE financial_accounts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_name TEXT NOT NULL,
    account_type TEXT NOT NULL CHECK (account_type IN ('cash','bank','card')),
    currency_code TEXT NOT NULL CHECK (length(currency_code)=3),
    opening_balance_minor INTEGER NOT NULL DEFAULT 0,
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0,1)),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(account_name,currency_code)
);
CREATE INDEX idx_financial_accounts_active ON financial_accounts(is_active,currency_code);

ALTER TABLE financial_transactions
ADD COLUMN account_id INTEGER REFERENCES financial_accounts(id) ON DELETE RESTRICT;
CREATE INDEX idx_financial_account_time ON financial_transactions(account_id,occurred_at,id);

CREATE TRIGGER financial_accounts_no_delete
BEFORE DELETE ON financial_accounts BEGIN
    SELECT RAISE(ABORT, 'financial accounts cannot be deleted; deactivate instead');
END;

INSERT INTO financial_accounts(account_name,account_type,currency_code,opening_balance_minor,is_active,created_at,updated_at)
VALUES('صندوق اصلی','cash','IRR',0,1,datetime('now'),datetime('now'));
