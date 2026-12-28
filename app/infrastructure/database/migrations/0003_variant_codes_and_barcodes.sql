-- Give every existing variant a stable internal product code and a scannable Code 128 barcode.
-- Existing user-assigned barcodes are preserved; generated codes are additional only when needed.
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
