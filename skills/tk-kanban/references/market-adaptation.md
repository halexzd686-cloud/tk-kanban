# Market adaptation

Use this reference when adding or diagnosing source-market parsing.

## Detection priority

1. Explicit `--country`, `--currency`, and `--source-locale` arguments.
2. A mapped country or market column.
3. Currency symbols and ISO currency codes in value samples.
4. Decimal-separator patterns in numeric samples.
5. A conservative US fallback with the detection source exposed in the model.

Never infer an exchange rate or convert monetary values. When a symbol is
ambiguous, prefer an explicit override and surface the detected context.

## Supported baseline profiles

| Country | Locale | Currency | Example |
| --- | --- | --- | --- |
| US | en-US | USD | `$1,234.56` |
| GB | en-GB | GBP | `£1,234.56` |
| FR | fr-FR | EUR | `1 234,56 €` |
| DE | de-DE | EUR | `1.234,56 €` |
| ES | es-ES | EUR | `1.234,56 €` |
| JP | ja-JP | JPY | `¥1,234` |
| CN | zh-CN | CNY | `1.2万` |

Price ranges are normalized to `price_min` and `price_max`. The midpoint is
stored in `price` for aggregation with `price_basis: range_midpoint`, and the
dashboard must disclose that basis.
