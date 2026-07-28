# Dashboard contract

Read this file before writing `insights.json` or changing the rendered dashboard sections.

## Intermediate artifacts

The workflow creates four evidence artifacts before rendering:

- `inspection.json`: source format, mapped columns, warnings, and samples.
- `normalized.csv`: canonical product rows.
- `normalization-report.json`: mapping and row-level processing counts.
- `dashboard-model.json`: deterministic KPIs, groups, rankings, data-quality notes, and display rows.

## Data-quality warning contract

`dashboard-model.json` stores warning codes and counts, never display-language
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

`render_dashboard.py` copies the bundled `app.js` and `styles.css`, injects the
full model and normalized locale into the template, and writes:

```text
dashboard/
├── index.html
├── app.js
└── styles.css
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
