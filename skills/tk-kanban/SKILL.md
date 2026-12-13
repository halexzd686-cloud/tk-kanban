---
name: tk-kanban
description: Build a portable static HTML dashboard from cross-border e-commerce CSV or XLSX exports by inspecting and normalizing product data, computing transparent metrics and opportunity indicators, adding evidence-based agent insights, and rendering the bundled offline template. Use when an agent needs to create or refresh a TikTok Shop, FastMoss, Amazon, Shopee, or similar product dashboard; adapt changed export columns; diagnose an unreadable table; compare available product performance; or replace a Streamlit dashboard with directly shareable web files.
---

# TK Kanban

Generate a complete cross-border e-commerce dashboard through the one-pass fast path. Treat source adaptation, normalization, metrics, rendering, and validation as internal steps; the default deliverable is one validated `index.html`.

## Core workflow

1. Locate the requested CSV/XLSX file. When the user supplies a directory, select the newest supported source file case-insensitively and exclude generated outputs.
2. Run `scripts/build_dashboard.py` once. It reads the source once, detects market formats, normalizes in memory, builds metrics, renders a self-contained HTML file, and validates it.
3. Review the command JSON. Do not continue when source inspection or final validation fails.
4. Return the generated `index.html` and summarize the strongest deterministic evidence and data limitations.
5. Generate Agent-authored insights only when the user asks for analysis or when the decision goal materially benefits from it. Use `--analysis-brief` to create a compact evidence file, write `insights.json`, then rerun with `--insights`.

## Command pattern

Use the active Python interpreter. Pass explicit paths; do not rely on the current working directory.

```text
python scripts/build_dashboard.py INPUT --output DASHBOARD_DIR/index.html
```

Debug artifacts are opt-in:

```text
python scripts/build_dashboard.py INPUT --output DASHBOARD_DIR/index.html --debug-dir DEBUG_DIR
```

Enhanced insight mode is opt-in:

```text
python scripts/build_dashboard.py INPUT --output DASHBOARD_DIR/index.html --analysis-brief ANALYSIS_BRIEF_JSON
# Write INSIGHTS_JSON from the compact brief, then:
python scripts/build_dashboard.py INPUT --output DASHBOARD_DIR/index.html --insights INSIGHTS_JSON
```

Optional webhook notification runs only after the generated dashboard passes validation, and never fails the build on its own. Providers are `feishu`, `wecom`, `telegram`, and `generic`:

```text
python scripts/build_dashboard.py INPUT --output DASHBOARD_DIR/index.html --notify-webhook https://example.com/hook --notify-provider feishu
python scripts/build_dashboard.py INPUT --output DASHBOARD_DIR/index.html --notify-env FEISHU_WEBHOOK_URL --notify-provider feishu
python scripts/build_dashboard.py INPUT --output DASHBOARD_DIR/index.html --notify-webhook https://api.telegram.org/bot.../sendMessage --notify-provider telegram --notify-chat-id 123456
```

The emitted JSON includes a `notify` object with status `skipped`, `sent`, or `failed`. The notifier uses Python stdlib only (`urllib.request`, `json`); it does not add any runtime dependency.

Use `--country`, `--currency`, or `--source-locale` when automatic market detection is ambiguous. All scripts emit machine-readable JSON to stdout. Treat a nonzero exit code as a failed stage. The older inspect/normalize/metrics/render commands remain available for debugging during the compatibility period, but they are not the default workflow.

## Agent analysis

Generate insights only for the enhanced path. Use the compact analysis brief rather than the complete product model. If subagents are available and the dataset or comparison is complex, delegate only the interpretive analysis stage:

- Give the subagent the compact analysis brief, `references/analysis-guidelines.md`, and the user's decision goal.
- Ask for an `insights.json` matching the documented contract.
- Do not provide expected conclusions.
- Validate every returned claim against the model before rendering.
- Continue locally when subagents are unavailable.

Never call DeepSeek, OpenAI, or another model API from bundled scripts. The executing agent supplies the reasoning layer.

## Progressive references

- Read `references/dashboard-contract.md` before creating or repairing `insights.json` or changing dashboard sections.
- Read `references/analysis-guidelines.md` before writing business conclusions or delegating analysis.
- Read `references/opportunity-score.md` when explaining, changing, or auditing the opportunity ranking.
- Read `references/fastmoss-format.md` only for FastMoss/TikTok exports, column-mapping failures, encoding issues, or unexpected blank columns.
- Read `references/market-adaptation.md` when market detection is ambiguous or when adding a new locale, currency, date, unit, or price-range format.
- Read `references/historical-comparison.md` only when two or more dated snapshots are available and the user requests trend analysis.

## Safety and quality rules

- Never overwrite a source spreadsheet.
- Never patch generated dashboard files (`index.html`, `app.js`, or `styles.css`) to make validation pass. Fix the bundled source template and re-render. If the installed skill is not writable, stop and report the package defect.
- Preserve product IDs as strings; never convert them through floating point.
- Do not invent missing metrics, causal explanations, market-wide claims, or historical trends.
- Label deterministic ranking as `机会指数`, not `AI评分`.
- Surface missing fields and data-quality limitations in the dashboard.
- Keep data-quality warnings language-neutral in the model. The renderer defaults to `zh-CN`; use `--locale en-US` only when the user requests an English dashboard.
- Preserve source currency; never perform an implicit exchange-rate conversion.
- Represent price ranges with `price_min` and `price_max`; use the labeled midpoint only for aggregate calculations.
- Do not expose API keys, tokens, credentials, or unrelated local files.
- Keep the final dashboard offline-capable: no CDN, remote script, package installation, `fetch()` call, or running server.
- Use UTF-8 for JSON/HTML and UTF-8 with BOM for generated CSV files.

## Today's Actions panel

The rendered dashboard includes a `Today's Actions` panel that derives the Top 3 follow-up products in the browser. It sorts `products` by `opportunity_score`, breaks ties deterministically with `sales_growth` and `revenue`, computes unit revenue as `revenue / sales` when `sales > 0`, and renders proxy metric chips plus concrete rationales. Because the source schema does not include conversion rate, the panel states that conversion rate is absent and uses only verified proxy signals.

## Output contract

Produce one self-contained file by default:

```text
dashboard/
└── index.html
```

The renderer embeds the model, CSS, and JavaScript inside `index.html`, so opening the file directly must work. Inspection JSON, normalized CSV, model JSON, and normalization reports are generated only with `--debug-dir`. Use `--asset-mode external` only for template development or legacy compatibility.
