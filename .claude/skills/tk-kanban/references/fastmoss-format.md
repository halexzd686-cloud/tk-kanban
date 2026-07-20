# FastMoss and TikTok export handling

Read this file only when processing FastMoss/TikTok exports or diagnosing mapping failures.

## Known variations

- File extensions may be `.csv` or `.CSV`; match them case-insensitively.
- UTF-8 BOM is common. Chinese Windows exports may use GB18030.
- Some exports append unnamed empty columns after the last real field.
- Price fields may contain a range such as `$25.87 - 32.34`; use the first value as the dashboard price and preserve the source file.
- Sales and revenue may contain commas, currency symbols, `K/M`, `万`, or `亿`.
- Growth values may include arrows or `%` signs.
- Link cells may contain only display text such as `FastMoss ↗`. When a product ID is available, derive the public FastMoss and TikTok product links.
- Product IDs must remain strings. Never route them through floating-point conversion.

## Mapping repair

When a required field cannot be mapped, create a JSON override mapping canonical fields to exact source headers:

```json
{
  "product_name": "新的商品标题列",
  "sales": "近30日成交件数"
}
```

Pass it to `normalize_products.py --mapping mapping.json`. Do not add speculative aliases to the shared schema until they are verified in a real export.
