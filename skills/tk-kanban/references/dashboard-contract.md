# Dashboard contract

Read this file before writing `insights.json` or changing the rendered dashboard sections.

## Default and debug artifacts

The default one-pass workflow creates only `index.html`. With `--debug-dir`, it additionally creates four evidence artifacts:

- `inspection.json`: source format, mapped columns, warnings, and samples.
- `normalized.csv`: canonical product rows.
- `normalization-report.json`: mapping and row-level processing counts.
- `dashboard-model.json`: deterministic KPIs, groups, rankings, data-quality notes, and display rows.

## Data-quality warning contract

Schema v2 `dashboard-model.json` stores warning codes and counts, never display-language
sentences. The renderer translates them according to `locale` (`zh-CN` by
default; `en-US` when explicitly requested).

```json
{
  "data_quality": {
    "status": "warning",
    "row_count": 12,
    "field_availability": {"category": 9, "commission_rate": 10},
    "warnings": [
      {
        "code": "partial_fields",
        "fields": [
          {"field": "category", "available_count": 9, "missing_count": 3},
          {"field": "commission_rate", "available_count": 10, "missing_count": 2}
        ],
        "ranking_fields": ["commission_rate"]
      }
    ]
  }
}
```

Supported warning codes are `missing_fields` and `partial_fields`.
`ranking_fields` lists only missing fields that affect the deterministic
opportunity ranking; dimension fields such as `category` must not be described
as metrics or ranking factors.

`price_range_midpoint` records the number of source price ranges represented by
`price_min`, `price_max`, and a midpoint `price` used for aggregates.

## Model v2 product contract

- `products` is the only complete product collection.
- Do not serialize `top_opportunities`, `top_sales`, `rising_products`, or
  `declining_products`; the browser derives them from `products`.
- `market` records detected country, locale, ISO currency, separators, and the
  detection source.
- Currency values stay in the source currency. No exchange-rate conversion is
  implicit.

## Agent insight contract

Write UTF-8 JSON with exactly these top-level fields:

```json
{
  "executive_summary": "One short paragraph grounded in the model.",
  "opportunities": ["Evidence-based opportunity 1"],
  "risks": ["Evidence-based risk 1"],
  "recommended_actions": ["Concrete next action 1"],
  "limitations": ["Data limitation 1"]
}
```

Requirements:

- Keep the summary under 120 Chinese characters or 80 English words.
- Use zero to five strings per list.
- Mention metric values when they materially support a claim.
- Distinguish current-period facts from historical changes.
- Put unavailable fields and coverage gaps in `limitations`.
- Do not add Markdown, HTML, citations, nested objects, or extra keys.

## Rendered output

The one-pass builder injects the full model, CSS, JavaScript, and normalized
locale into the template and writes:

```text
dashboard/
└── index.html
```

The final webpage must work through `file://` and must not load remote scripts or stylesheets.
The product workbench and CSV export must share the same stable sort function;
missing values are always placed last.

## Default chart set

Use charts to reveal relationships that are difficult to scan from the product
table. For a single export snapshot, render this compact set by default:

- Category revenue: ranked horizontal bars, with a zero baseline and the largest
  category first.
- Category revenue share: a pie or donut limited to the top four categories plus
  an `其他` slice; show category names, values, and percentages beside the chart.
- Price-band mix: vertical bars showing product count by price band, starting at
  zero.
- Sales-growth distribution: vertical bars for negative and positive growth
  bands, starting at zero.

Do not invent a time-series line chart when the input is only a current snapshot.
Use a muted olive, warm gray, and soft neutral palette. Keep labels visible so
the meaning does not depend on color alone, and avoid gradients or saturated
decorative colors.

## Today's Actions panel

The dashboard derives a `Today's Actions` decision panel directly from `products`
in the browser. The panel is placed after `overview` and before `pulse` and
exposes three DOM IDs: `actionsTitle`, `actionsNote`, and `actionsGrid`.

- Select the Top 3 products by `opportunity_score` descending.
- Break ties deterministically with `sales_growth` descending, then `revenue`
  descending, then `product_id` and `product_name`.
- Compute unit revenue as `revenue / sales` only when `sales > 0`.
- Render proxy metric chips (opportunity score, sales growth, commission rate,
  unit revenue, and sales volume) and concrete action rationales.
- State clearly that conversion rate is not present in the source table, so the
  panel never fabricates a missing metric.

All new DOM IDs referenced by `app.js` must also be present in `index.html`,
`validate_dashboard.py::REQUIRED_DOM_IDS`, and
`tests/test_dashboard_runtime.mjs::createRuntime`.

## Optional webhook notifier

The one-pass builder can notify a webhook after dashboard validation passes.
`scripts/notify_webhook.py` uses Python stdlib only and exposes pure builders:

- `build_action_summary(model, limit=3)` returns a deterministic Top-N action
  summary with unit revenue and a conversion-rate note.
- `build_webhook_payload(provider, summary, chat_id=None)` formats `feishu`,
  `wecom`, `telegram`, and `generic` JSON payloads without network access.
- `send_webhook(url, provider, summary, chat_id=None, timeout=10)` performs the
  HTTP POST and returns `{"status": "sent" | "failed", ...}`.

CLI flags on `build_dashboard.py` are `--notify-webhook`, `--notify-env`,
`--notify-provider`, and `--notify-chat-id`. The build always includes a
`notify` object in its JSON summary (`skipped`, `sent`, or `failed`), and an
optional notification failure never changes the build exit code.
