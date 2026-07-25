# Analysis guidelines

Read this file before generating business conclusions or delegating analysis.

## Evidence order

1. Check `data_quality.warnings` and field availability.
2. Establish the current dataset scope from `kpis` and source metadata.
3. Compare category, shop, price-band, growth, and opportunity summaries.
4. Inspect representative product rows before naming a product.
5. Separate facts, interpretations, actions, and limitations.

## Allowed conclusions

- Describe concentration, distribution, outliers, and within-dataset rankings.
- Identify products or categories with strong observed sales, revenue, growth, or commission.
- Recommend verification steps, listing tests, content tests, supplier checks, or deeper research.
- State that an opportunity score is relative to this dataset.

## Prohibited conclusions

- Do not claim causation from correlation.
- Do not claim a product is profitable without cost, returns, shipping, and advertising data.
- Do not call a single snapshot a trend.
- Do not describe the export as the whole market.
- Do not present the opportunity score as a forecast or AI score.
- Do not infer demographics, compliance, or intellectual-property safety from product names alone.

## Optional subagent delegation

Delegate only when the runtime supports subagents and additional independent interpretation is useful. Provide the raw `dashboard-model.json`, this file, and the user's decision goal. Ask for contract-compliant JSON. Do not reveal expected conclusions. The parent agent must verify all figures and render the final dashboard.
