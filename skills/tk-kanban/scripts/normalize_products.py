from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

from _shared import clean_id, clean_string, clean_url, emit, fail, load_schema, parse_number, parse_percent, read_table, resolve_source, schema_mapping, utc_now, write_json


def normalize_value(value: Any, field_type: str) -> Any:
    if field_type == "id":
        return clean_id(value)
    if field_type == "url":
        return clean_url(value)
    if field_type in {"number", "percent", "percent_signed"}:
        parsed = parse_percent(value) if field_type.startswith("percent") else parse_number(value)
        return "" if parsed is None else round(parsed, 6)
    return clean_string(value)


def main() -> None:
    parser = argparse.ArgumentParser(description="Normalize an e-commerce source table into the tk-kanban schema.")
    parser.add_argument("input", help="Source CSV/XLSX file or directory")
    parser.add_argument("--output", required=True, help="Normalized CSV output path")
    parser.add_argument("--report", help="Normalization JSON report path")
    parser.add_argument("--mapping", help="Optional JSON file mapping canonical fields to source headers")
    args = parser.parse_args()

    source = resolve_source(args.input)
    headers, rows, _ = read_table(source)
    overrides = None
    if args.mapping:
        overrides = json.loads(Path(args.mapping).expanduser().resolve().read_text(encoding="utf-8"))
    mapping, missing = schema_mapping(headers, overrides)
    if missing:
        fail("Required fields could not be mapped", 3, source=str(source), missing_required_fields=missing)

    schema = load_schema()
    fields = schema["fields"]
    field_names = [field["name"] for field in fields]
    field_types = {field["name"]: field["type"] for field in fields}

    normalized: list[dict[str, Any]] = []
    skipped_empty = 0
    derived_links = 0
    for source_row in rows:
        row = {
            canonical: normalize_value(source_row.get(source_header), field_types[canonical])
            for canonical, source_header in mapping.items()
        }
        for field in field_names:
            row.setdefault(field, "")
        if not row["product_name"]:
            skipped_empty += 1
            continue
        product_id = row["product_id"]
        if product_id and not row["fastmoss_url"]:
            row["fastmoss_url"] = f"https://www.fastmoss.com/zh/e-commerce/detail/{product_id}"
            derived_links += 1
        if product_id and not row["tiktok_url"]:
            region = row["country"] or "US"
            row["tiktok_url"] = f"https://shop.tiktok.com/view/product/{product_id}?region={region}&local=en"
            derived_links += 1
        normalized.append(row)

    deduped: list[dict[str, Any]] = []
    seen: set[str] = set()
    duplicate_count = 0
    for row in normalized:
        key = row["product_id"] or f"{row['product_name'].casefold()}::{row['shop_name'].casefold()}"
        if key in seen:
            duplicate_count += 1
            continue
        seen.add(key)
        deduped.append(row)

    output = Path(args.output).expanduser().resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=field_names)
        writer.writeheader()
        writer.writerows(deduped)

    report = {
        "status": "ok",
        "normalized_at": utc_now(),
        "source": str(source),
        "output": str(output),
        "source_rows": len(rows),
        "output_rows": len(deduped),
        "skipped_empty_rows": skipped_empty,
        "duplicate_rows_removed": duplicate_count,
        "derived_link_values": derived_links,
        "mapped_columns": mapping,
    }
    if args.report:
        write_json(Path(args.report).expanduser().resolve(), report)
    emit(report)


if __name__ == "__main__":
    main()
