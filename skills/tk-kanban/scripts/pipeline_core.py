from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

from _shared import clean_id, clean_string, clean_url, duplicate_headers, fail, load_schema, schema_mapping, usable_headers, utc_now
from market_adapter import (
    MarketContext,
    detect_market,
    normalize_date,
    parse_localized_number,
    parse_localized_percent,
    parse_price_range,
)


def inspect_loaded_table(
    source: Path,
    headers: list[str],
    rows: list[dict[str, Any]],
    metadata: dict[str, Any],
    *,
    sample_size: int = 3,
) -> dict[str, Any]:
    usable = usable_headers(headers)
    mapping, missing = schema_mapping(usable)
    mapped_sources = set(mapping.values())
    warnings = []
    blank_columns = len(headers) - len(usable)
    if blank_columns:
        warnings.append({"code": "blank_headers", "count": blank_columns})
    duplicates = duplicate_headers(headers)
    if duplicates:
        warnings.append({"code": "duplicate_headers", "headers": duplicates})
    if not rows:
        warnings.append({"code": "empty_source"})
    status = "blocked" if missing or not rows else ("warning" if warnings else "ready")
    return {
        "status": status,
        "inspected_at": utc_now(),
        "source": str(source),
        "format": source.suffix.lower().lstrip("."),
        "row_count": len(rows),
        "column_count": len(headers),
        "usable_column_count": len(usable),
        "blank_column_count": blank_columns,
        "duplicate_columns": duplicates,
        "mapped_columns": mapping,
        "unmapped_columns": [column for column in usable if column not in mapped_sources],
        "missing_required_fields": missing,
        "warnings": warnings,
        "samples": [{key: row.get(key, "") for key in usable[:12]} for row in rows[:max(0, sample_size)]],
        **metadata,
    }


def _normalize_value(value: Any, field_type: str, context: MarketContext) -> Any:
    if field_type == "id":
        return clean_id(value)
    if field_type == "url":
        return clean_url(value)
    if field_type in {"percent", "percent_signed"}:
        parsed = parse_localized_percent(value, context)
        return "" if parsed is None else round(parsed, 6)
    if field_type == "number":
        parsed = parse_localized_number(value, context)
        return "" if parsed is None else round(parsed, 6)
    if field_type == "datetime":
        return normalize_date(value, context)
    return clean_string(value)


def normalize_loaded_table(
    source: Path,
    headers: list[str],
    rows: list[dict[str, Any]],
    *,
    overrides: dict[str, str] | None = None,
    country: str | None = None,
    currency: str | None = None,
    locale: str | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any], MarketContext]:
    mapping, missing = schema_mapping(headers, overrides)
    if missing:
        fail("Required fields could not be mapped", 3, source=str(source), missing_required_fields=missing)
    context = detect_market(headers, rows, mapping, country=country, currency=currency, locale=locale)
    fields = load_schema()["fields"]
    field_names = [field["name"] for field in fields]
    field_types = {field["name"]: field["type"] for field in fields}

    normalized: list[dict[str, Any]] = []
    skipped_empty = 0
    derived_links = 0
    price_ranges = 0
    for source_row in rows:
        row: dict[str, Any] = {}
        for canonical, source_header in mapping.items():
            raw = source_row.get(source_header)
            if canonical == "price":
                low, high = parse_price_range(raw, context)
                if low is not None:
                    high = low if high is None else high
                    is_range = high != low
                    row.update({
                        "price_min": round(low, 6),
                        "price_max": round(high, 6),
                        "price": round((low + high) / 2, 6) if is_range else round(low, 6),
                        "price_basis": "range_midpoint" if is_range else "scalar",
                    })
                    price_ranges += int(is_range)
                else:
                    row.update({"price": "", "price_min": "", "price_max": "", "price_basis": ""})
            else:
                row[canonical] = _normalize_value(raw, field_types[canonical], context)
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
            region = row["country"] or context.country or "US"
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

    report = {
        "status": "ok",
        "normalized_at": utc_now(),
        "source": str(source),
        "source_rows": len(rows),
        "output_rows": len(deduped),
        "skipped_empty_rows": skipped_empty,
        "duplicate_rows_removed": duplicate_count,
        "derived_link_values": derived_links,
        "price_ranges_normalized": price_ranges,
        "mapped_columns": mapping,
        "market": context.to_dict(),
    }
    return deduped, report, context


def write_normalized_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    field_names = [field["name"] for field in load_schema()["fields"]]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=field_names)
        writer.writeheader()
        writer.writerows(rows)
