from __future__ import annotations

import argparse
import os
import time
from pathlib import Path
from typing import Any

from _shared import emit, fail, read_table, resolve_source, write_json
from model_builder import build_dashboard_model
from notify_webhook import build_action_summary, send_webhook
from pipeline_core import inspect_loaded_table, normalize_loaded_table, write_normalized_csv
from render_dashboard import load_json, render_dashboard_model
from validate_dashboard import validate_dashboard_path


def analysis_brief(model: dict[str, Any], limit: int = 10) -> dict[str, Any]:
    products = sorted(
        model.get("products", []),
        key=lambda row: row.get("opportunity_score") if row.get("opportunity_score") is not None else -1,
        reverse=True,
    )[:limit]
    fields = ("product_name", "product_id", "category", "shop_name", "sales", "sales_growth", "revenue", "opportunity_score")
    return {
        "schema_version": model.get("schema_version"),
        "market": model.get("market"),
        "data_quality": model.get("data_quality"),
        "kpis": model.get("kpis"),
        "category_summary": model.get("category_summary"),
        "representative_products": [{field: row.get(field) for field in fields} for row in products],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Build a validated tk-kanban dashboard in one pass.")
    parser.add_argument("input", help="Source CSV/XLSX file or directory")
    parser.add_argument("--output", required=True, help="Output index.html path (or directory in external mode)")
    parser.add_argument("--asset-mode", choices=("inline", "external"), default="inline")
    parser.add_argument("--debug-dir", help="Optional directory for inspection, normalized CSV, reports, and model")
    parser.add_argument("--analysis-brief", help="Optional compact JSON for Agent-authored insights")
    parser.add_argument("--insights", help="Optional Agent-authored insights JSON")
    parser.add_argument("--mapping", help="Optional JSON mapping canonical fields to source headers")
    parser.add_argument("--country", help="Explicit ISO country code")
    parser.add_argument("--currency", help="Explicit ISO currency code")
    parser.add_argument("--source-locale", help="Explicit source locale used for parsing")
    parser.add_argument("--locale", help="Dashboard display locale (zh-CN default or en-US)")
    parser.add_argument("--notify-webhook", help="Optional webhook URL to notify after a successful dashboard build")
    parser.add_argument("--notify-env", help="Optional environment variable name containing the webhook URL")
    parser.add_argument("--notify-provider", choices=("feishu", "wecom", "telegram", "generic"), default="feishu")
    parser.add_argument("--notify-chat-id", help="Optional chat id, required by some Telegram bots")
    args = parser.parse_args()

    started = time.perf_counter()
    source = resolve_source(args.input)
    headers, raw_rows, metadata = read_table(source)
    inspection = inspect_loaded_table(source, headers, raw_rows, metadata)
    if inspection["status"] == "blocked":
        fail("Source inspection blocked dashboard generation", 3, inspection=inspection)

    overrides = load_json(Path(args.mapping).expanduser().resolve()) if args.mapping else None
    normalized, normalization, market = normalize_loaded_table(
        source,
        headers,
        raw_rows,
        overrides=overrides,
        country=args.country,
        currency=args.currency,
        locale=args.source_locale,
    )
    model = build_dashboard_model(normalized, source, market)
    insights = load_json(Path(args.insights).expanduser().resolve()) if args.insights else None

    output = Path(args.output).expanduser().resolve()
    destination = output if args.asset_mode == "inline" or not output.suffix else output.parent
    render = render_dashboard_model(
        model,
        destination,
        insights=insights,
        locale=args.locale,
        asset_mode=args.asset_mode,
    )
    validation_target = Path(render["index"]) if args.asset_mode == "inline" else Path(render["output_dir"])
    validation = validate_dashboard_path(validation_target)
    if validation["status"] != "passed":
        fail("Generated dashboard validation failed", 4, validation=validation)

    notify = {"status": "skipped"}
    webhook_url = args.notify_webhook
    if not webhook_url and args.notify_env:
        webhook_url = os.environ.get(args.notify_env)
        if not webhook_url:
            notify = {"status": "failed", "error": f"Environment variable {args.notify_env} is not set"}
    if webhook_url:
        try:
            notify = send_webhook(
                webhook_url,
                args.notify_provider,
                build_action_summary(model),
                chat_id=args.notify_chat_id,
            )
        except Exception as exc:  # noqa: BLE001 - optional notifications must never fail the build
            notify = {"status": "failed", "provider": args.notify_provider, "error": str(exc)}

    if args.debug_dir:
        debug = Path(args.debug_dir).expanduser().resolve()
        write_json(debug / "inspection.json", inspection)
        normalization["output"] = str(debug / "normalized.csv")
        write_json(debug / "normalization-report.json", normalization)
        write_normalized_csv(debug / "normalized.csv", normalized)
        write_json(debug / "dashboard-model.json", model)
    if args.analysis_brief:
        write_json(Path(args.analysis_brief).expanduser().resolve(), analysis_brief(model))

    emit({
        "status": "ok",
        "source": str(source),
        "index": render["index"],
        "asset_mode": args.asset_mode,
        "source_reads": 1,
        "product_count": len(normalized),
        "market": market.to_dict(),
        "insights": "provided" if insights else "optional_skipped",
        "debug_artifacts": bool(args.debug_dir),
        "notify": notify,
        "elapsed_seconds": round(time.perf_counter() - started, 3),
    })


if __name__ == "__main__":
    main()
