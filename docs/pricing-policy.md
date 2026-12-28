# Target-profit pricing

The desktop app stores a business-wide target profit markup percentage in application settings.

- The percentage is a **markup on moving weighted-average inventory cost**, not a gross margin on the final sale price.
- Suggested sale price = current weighted-average unit cost × (1 + markup percentage / 100).
- The default is 0%, which leaves the existing catalog sale price as the suggestion until the owner configures a target.
- The target markup percentage can be adjusted for an individual sale before adding the item to the invoice; the suggested price can also be edited directly.
- Per-sale adjustments affect only that transaction and do not overwrite the catalog's stored base sale price or the business-wide default.
- If a variant has no positive on-hand quantity, the app falls back to its stored catalog sale price because there is no current weighted-average inventory cost to use.
- The accepted setting range is 0–500%.

Taxes are not included in this pricing calculation, consistent with the current product decision.
