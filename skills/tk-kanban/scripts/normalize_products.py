from __future__ import annotations

import argparse
import json
from pathlib import Path

from _shared import emit, read_table, resolve_source, write_json
from pipeline_core import normalize_loaded_table, write_normalized_csv


def main() -> None:
    parser = argparse.ArgumentParser(description="Normalize an e-commerce source table into the tk-kanban schema.")
    parser.add_argument("input", help="Source CSV/XLSX file or directory")
    parser.add_argument("--output", required=True, help="Normalized CSV output path")
    parser.add_argument("--report", help="Normalization JSON report path")
    parser.add_argument("--mapping", help="Optional JSON file mapping canonical fields to source headers")
    parser.add_argument("--country", help="Explicit ISO country code, e.g. FR or US")
    parser.add_argument("--currency", help="Explicit ISO currency code, e.g. EUR or USD")
    parser.add_argument("--locale", help="Explicit source locale, e.g. fr-FR or en-US")
    args = parser.parse_args()

    source = resolve_source(args.input)
    headers, rows, _ = read_table(source)
    overrides = None
    if args.mapping:
        overrides = json.loads(Path(args.mapping).expanduser().resolve().read_text(encoding="utf-8"))
    deduped, report, _ = normalize_loaded_table(
        source,
        headers,
        rows,
        overrides=overrides,
        country=args.country,
        currency=args.currency,
        locale=args.locale,
    )

    output = Path(args.output).expanduser().resolve()
    write_normalized_csv(output, deduped)
    report["output"] = str(output)
    if args.report:
        write_json(Path(args.report).expanduser().resolve(), report)
    emit(report)


if __name__ == "__main__":
    main()
