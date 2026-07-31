from __future__ import annotations

import argparse
from pathlib import Path

from _shared import emit, read_table, resolve_source, write_json
from pipeline_core import inspect_loaded_table


def main() -> None:
    parser = argparse.ArgumentParser(description="Inspect a cross-border e-commerce CSV/XLSX source.")
    parser.add_argument("input", help="Source file or directory containing source files")
    parser.add_argument("--output", help="Optional JSON report path")
    parser.add_argument("--sample-size", type=int, default=3)
    args = parser.parse_args()

    source = resolve_source(args.input)
    headers, rows, metadata = read_table(source)
    report = inspect_loaded_table(source, headers, rows, metadata, sample_size=args.sample_size)
    if args.output:
        write_json(Path(args.output).expanduser().resolve(), report)
    emit(report)
    if report["status"] == "blocked":
        raise SystemExit(3)


if __name__ == "__main__":
    main()
