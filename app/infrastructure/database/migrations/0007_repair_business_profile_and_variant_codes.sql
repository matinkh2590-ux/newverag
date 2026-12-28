-- Repair databases created by builds that recorded an earlier migration
-- while the business profile table was absent, and replay the variant-code
-- migration whose original file shared version 0003 with another migration.

CREATE TABLE IF NOT EXISTS business_profile (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    business_name TEXT NOT NULL DEFAULT '',
    currency_code TEXT NOT NULL DEFAULT 'IRR' CHECK (length(currency_code) = 3),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

UPDATE product_variants
SET variant_code = 'VRG-SKU-' || printf('%08d', id) || '-' || lower(hex(randomblob(4)))
WHERE variant_code IS NULL OR trim(variant_code) = '';

INSERT OR IGNORE INTO barcode_registry(variant_id, barcode, symbology, created_at)
SELECT v.id,
       'VRG-BC-' || printf('%08d', v.id) || '-' || lower(hex(randomblob(4))),
       'CODE128',
       strftime('%Y-%m-%dT%H:%M:%fZ','now')
FROM product_variants v
WHERE NOT EXISTS (
    SELECT 1 FROM barcode_registry b
    WHERE b.variant_id = v.id AND b.retired_at IS NULL
);
