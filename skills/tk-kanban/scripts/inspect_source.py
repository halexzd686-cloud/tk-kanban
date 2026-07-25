from __future__ import annotations

import argparse
from pathlib import Path

from _shared import duplicate_headers, emit, read_table, resolve_source, schema_mapping, usable_headers, utc_now, write_json


def main() -> None:
    parser = argparse.ArgumentParser(description="Inspect a cross-border e-commerce CSV/XLSX source.")
    parser.add_argument("input", help="Source file or directory containing source files")
    parser.add_argument("--output", help="Optional JSON report path")
    parser.add_argument("--sample-size", type=int, default=3)
    args = parser.parse_args()

    source = resolve_source(args.input)
    headers, rows, metadata = read_table(source)
    usable = usable_headers(headers)
    mapping, missing = schema_mapping(usable)
    mapped_sources = set(mapping.values())
    samples = [{key: row.get(key, "") for key in usable[:12]} for row in rows[: max(0, args.sample_size)]]

    warnings = []
    blank_columns = len(headers) - len(usable)
    if blank_columns:
        warnings.append(f"Detected {blank_columns} blank header column(s); they will be ignored.")
    duplicates = duplicate_headers(headers)
    if duplicates:
        warnings.append("Duplicate header names were detected.")
    if not rows:
        warnings.append("The source contains a header but no data rows.")

    status = "blocked" if missing or not rows else ("warning" if warnings else "ready")
    report = {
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
        "samples": samples,
        **metadata,
    }
    if args.output:
        write_json(Path(args.output).expanduser().resolve(), report)
    emit(report)
    if status == "blocked":
        raise SystemExit(3)


if __name__ == "__main__":
    main()
