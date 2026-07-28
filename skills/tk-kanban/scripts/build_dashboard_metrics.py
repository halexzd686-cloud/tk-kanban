from __future__ import annotations

import argparse
import csv
import statistics
from collections import defaultdict
from pathlib import Path
from typing import Any

from _shared import clean_string, emit, fail, parse_number, utc_now, write_json


NUMERIC_FIELDS = ("price", "commission_rate", "sales", "sales_growth", "total_sales", "total_revenue", "revenue", "shop_total_sales")
SCORE_WEIGHTS = {"sales": 35.0, "revenue": 25.0, "sales_growth": 25.0, "commission_rate": 15.0}
QUALITY_FIELDS = ("price", "sales", "revenue", "sales_growth", "commission_rate", "category", "shop_name")


def number(value: Any) -> float | None:
    return parse_number(value)


def compact(value: float | None, digits: int = 2) -> float | None:
    return None if value is None else round(value, digits)


def percentile_map(rows: list[dict[str, Any]], field: str) -> dict[int, float]:
    values = sorted((row[field], index) for index, row in enumerate(rows) if row.get(field) is not None)
    if not values:
        return {}
    if len(values) == 1:
        return {values[0][1]: 1.0}
    return {index: rank / (len(values) - 1) for rank, (_, index) in enumerate(values)}


def summarize_groups(rows: list[dict[str, Any]], field: str, limit: int = 12) -> list[dict[str, Any]]:
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        groups[clean_string(row.get(field)) or "未分类"].append(row)
    result = []
    for name, items in groups.items():
        sales = sum(item.get("sales") or 0 for item in items)
        revenue = sum(item.get("revenue") or 0 for item in items)
        prices = [item["price"] for item in items if item.get("price") is not None]
        result.append({
            "name": name,
            "product_count": len(items),
            "sales": compact(sales),
            "revenue": compact(revenue),
            "average_price": compact(statistics.mean(prices)) if prices else None,
        })
    return sorted(result, key=lambda item: (item["revenue"] or 0, item["sales"] or 0), reverse=True)[:limit]


def public_product(row: dict[str, Any]) -> dict[str, Any]:
    allowed = (
        "product_name", "product_id", "image_url", "shop_name", "price", "country", "category",
        "commission_rate", "sales", "sales_growth", "total_sales", "total_revenue", "revenue",
        "listed_at", "fastmoss_url", "tiktok_url", "shop_url", "status", "opportunity_score",
    )
    return {key: row.get(key) for key in allowed}


def main() -> None:
    parser = argparse.ArgumentParser(description="Build deterministic dashboard metrics from normalized products.")
    parser.add_argument("input", help="Normalized CSV path")
    parser.add_argument("--output", required=True, help="dashboard-model.json output path")
    parser.add_argument("--top", type=int, default=20, help="Number of top products to retain in summaries")
    args = parser.parse_args()

    source = Path(args.input).expanduser().resolve()
    if not source.is_file():
        fail("Normalized CSV does not exist", 2, source=str(source))
    with source.open("r", encoding="utf-8-sig", newline="") as handle:
        raw_rows = list(csv.DictReader(handle))
    if not raw_rows:
        fail("Normalized CSV contains no products", 3, source=str(source))

    rows: list[dict[str, Any]] = []
    for raw in raw_rows:
        row = {key: clean_string(value) for key, value in raw.items()}
        for field in NUMERIC_FIELDS:
            row[field] = number(raw.get(field))
        rows.append(row)

    ranks = {field: percentile_map(rows, field) for field in SCORE_WEIGHTS}
    active_fields = {field: weight for field, weight in SCORE_WEIGHTS.items() if ranks[field]}
    for index, row in enumerate(rows):
        numerator = 0.0
        denominator = 0.0
        for field, weight in active_fields.items():
            if index in ranks[field]:
                numerator += ranks[field][index] * weight
                denominator += weight
        row["opportunity_score"] = round(numerator / denominator * 100, 1) if denominator else None

    prices = [row["price"] for row in rows if row.get("price") is not None]
    commissions = [row["commission_rate"] for row in rows if row.get("commission_rate") is not None]
    total_sales = sum(row.get("sales") or 0 for row in rows)
    total_revenue = sum(row.get("revenue") or 0 for row in rows)

    price_bands = [
        ("<$10", None, 10), ("$10–20", 10, 20), ("$20–40", 20, 40),
        ("$40–80", 40, 80), ("$80+", 80, None),
    ]
    price_distribution = []
    for label, low, high in price_bands:
        items = [row for row in rows if row.get("price") is not None and (low is None or row["price"] >= low) and (high is None or row["price"] < high)]
        price_distribution.append({"label": label, "product_count": len(items), "sales": compact(sum(row.get("sales") or 0 for row in items))})

    availability = {
        field: sum(1 for row in rows if row.get(field) not in (None, ""))
        for field in QUALITY_FIELDS
    }
    missing_fields = []
    partial_fields = []
    for field, available_count in availability.items():
        missing_count = len(rows) - available_count
        if missing_count == 0:
            continue
        detail = {
            "field": field,
            "available_count": available_count,
            "missing_count": missing_count,
        }
        (missing_fields if available_count == 0 else partial_fields).append(detail)

    warnings = []
    for code, fields in (("missing_fields", missing_fields), ("partial_fields", partial_fields)):
        if fields:
            warnings.append({
                "code": code,
                "fields": fields,
                "ranking_fields": [item["field"] for item in fields if item["field"] in SCORE_WEIGHTS],
            })

    top_count = max(1, args.top)
    opportunities = sorted(rows, key=lambda row: row.get("opportunity_score") or -1, reverse=True)[:top_count]
    rising = sorted((row for row in rows if row.get("sales_growth") is not None), key=lambda row: row["sales_growth"], reverse=True)[:top_count]
    declining = sorted((row for row in rows if row.get("sales_growth") is not None), key=lambda row: row["sales_growth"])[:top_count]
    top_sales_rows = sorted(rows, key=lambda row: row.get("sales") or 0, reverse=True)[:top_count]

    model = {
        "schema_version": 1,
        "generated_at": utc_now(),
        "source": str(source),
        "data_quality": {
            "status": "warning" if warnings else "ready",
            "row_count": len(rows),
            "field_availability": availability,
            "warnings": warnings,
        },
        "kpis": {
            "product_count": len(rows),
            "total_sales": compact(total_sales),
            "total_revenue": compact(total_revenue),
            "average_price": compact(statistics.mean(prices)) if prices else None,
            "median_price": compact(statistics.median(prices)) if prices else None,
            "average_commission": compact(statistics.mean(commissions)) if commissions else None,
            "shop_count": len({row.get("shop_name") for row in rows if row.get("shop_name")}),
            "category_count": len({row.get("category") for row in rows if row.get("category")}),
        },
        "opportunity_score": {
            "weights": SCORE_WEIGHTS,
            "active_fields": list(active_fields),
            "method": "Within-dataset percentile rank, reweighted across available factors.",
        },
        "category_summary": summarize_groups(rows, "category"),
        "shop_summary": summarize_groups(rows, "shop_name"),
        "price_distribution": price_distribution,
        "top_opportunities": [public_product(row) for row in opportunities],
        "top_sales": [public_product(row) for row in top_sales_rows],
        "rising_products": [public_product(row) for row in rising],
        "declining_products": [public_product(row) for row in declining],
        "products": [public_product(row) for row in rows],
        "insights": {"executive_summary": "", "opportunities": [], "risks": [], "recommended_actions": [], "limitations": []},
    }
    output = Path(args.output).expanduser().resolve()
    write_json(output, model)
    emit({"status": "ok", "output": str(output), "product_count": len(rows), "data_quality": model["data_quality"]["status"]})


if __name__ == "__main__":
    main()
