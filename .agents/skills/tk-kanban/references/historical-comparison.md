# Historical comparison

Read this file only when at least two dated snapshots exist and the user requests comparison or trends.

## Matching rules

1. Match products by exact `product_id`.
2. If no ID exists, match by normalized product name plus shop name and label the match as lower confidence.
3. Keep snapshot dates explicit.
4. Compare like-for-like fields and scopes only.

## Trend rules

- Use `new`, `continued`, and `missing` states instead of treating unmatched rows as zero.
- Report absolute and percentage changes only when both values are present and the earlier denominator is nonzero.
- Distinguish export field `sales_growth` from change calculated between snapshots.
- Do not interpolate missing dates or claim seasonality from a short series.

The initial bundled scripts build a single-snapshot dashboard. For a historical request, have the agent create a comparison model consistent with `dashboard-contract.md`, then extend the template only for the requested comparison.
