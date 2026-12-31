# Variant identity and barcode labels

- Every sellable product variant receives a unique internal product code when one is not supplied.
- Every newly created variant also receives a unique internal **Code 128** barcode. Existing user-assigned EAN/UPC/QR barcodes remain additional scan aliases.
- Code 128 is the default for internal labels because it supports alphanumeric identifiers and does not require a retail-issued GS1 number.
- EAN-13, EAN-8, UPC-A and QR remain available for user-provided codes where appropriate.
- Product codes and barcode values share one uniqueness namespace to avoid ambiguous scan results.
- Retired barcode values are never reassigned.
- EAN-13, EAN-8 and UPC-A values are stored in canonical full check-digit form, so the printed value and scanned value match exactly.
- The scanner resolves both registered barcodes and the variant's internal product code.
- Barcode values are not displayed in category views, product lists, or collapsed product summaries.
- To access a barcode, the user opens the relevant category, subcategory, product, and then its variant details. A compact barcode icon is shown only beside that specific variant.
- The variant detail action opens the actual label preview and provides individual download and print controls. There is no separate global barcode list or batch-print screen in this workflow.
- Printed labels use a compact 50 × 30 mm layout; final paper size, scaling and printer margins must still be verified on the customer's physical label printer.
