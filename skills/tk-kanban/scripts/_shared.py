from __future__ import annotations

import csv
import json
import math
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, NoReturn


SUPPORTED_SUFFIXES = {".csv", ".xlsx"}
GENERATED_MARKERS = ("normalized", "cleaned", "dashboard-model", "inspection", "normalization-report")


def skill_root() -> Path:
    return Path(__file__).resolve().parents[1]


def load_schema() -> dict[str, Any]:
    path = skill_root() / "assets" / "schema" / "product-schema.json"
    return json.loads(path.read_text(encoding="utf-8"))


def emit(payload: Any) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def fail(message: str, code: int = 2, **details: Any) -> NoReturn:
    payload = {"status": "error", "message": message, **details}
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    print(message, file=sys.stderr)
    raise SystemExit(code)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def resolve_source(value: str) -> Path:
    path = Path(value).expanduser().resolve()
    if path.is_file():
        if path.suffix.lower() not in SUPPORTED_SUFFIXES:
            fail(f"Unsupported source format: {path.suffix}", 2, source=str(path))
        return path
    if not path.is_dir():
        fail("Input path does not exist", 2, source=str(path))
    candidates = [
        item for item in path.iterdir()
        if item.is_file()
        and item.suffix.lower() in SUPPORTED_SUFFIXES
        and not any(marker in item.name.casefold() for marker in GENERATED_MARKERS)
    ]
    if not candidates:
        fail("No supported CSV/XLSX source found in directory", 2, source=str(path))
    return max(candidates, key=lambda item: item.stat().st_mtime)


def normalize_header(value: Any) -> str:
    text = "" if value is None else str(value)
    text = text.replace("\ufeff", "").replace("\r", " ").replace("\n", " ")
    return re.sub(r"\s+", " ", text).strip()


def header_key(value: Any) -> str:
    return normalize_header(value).casefold().replace("_", " ").replace("-", " ")


def detect_encoding(path: Path) -> str:
    raw = path.read_bytes()[:131072]
    for encoding in ("utf-8-sig", "utf-8", "gb18030", "big5"):
        try:
            raw.decode(encoding)
            return encoding
        except UnicodeDecodeError:
            continue
    return "utf-8"


def read_csv(path: Path) -> tuple[list[str], list[dict[str, Any]], dict[str, Any]]:
    encoding = detect_encoding(path)
    sample = path.read_text(encoding=encoding, errors="replace")[:65536]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",\t;|")
        delimiter = dialect.delimiter
    except csv.Error:
        delimiter = ","
    with path.open("r", encoding=encoding, errors="replace", newline="") as handle:
        raw_rows = list(csv.reader(handle, delimiter=delimiter))
    if not raw_rows:
        fail("The CSV file is empty", 2, source=str(path))
    headers = [normalize_header(value) for value in raw_rows[0]]
    rows: list[dict[str, Any]] = []
    for raw in raw_rows[1:]:
        if len(raw) < len(headers):
            raw = raw + [""] * (len(headers) - len(raw))
        row = {headers[index]: raw[index] if index < len(raw) else "" for index in range(len(headers))}
        rows.append(row)
    return headers, rows, {"encoding": encoding, "delimiter": delimiter, "sheet": None}


def read_xlsx(path: Path) -> tuple[list[str], list[dict[str, Any]], dict[str, Any]]:
    try:
        from openpyxl import load_workbook
    except ImportError:
        fail("XLSX support requires openpyxl", 2, source=str(path), dependency="openpyxl")
    workbook = load_workbook(path, read_only=True, data_only=True)
    sheet = workbook.active
    iterator = sheet.iter_rows(values_only=True)
    try:
        first = next(iterator)
    except StopIteration:
        fail("The XLSX worksheet is empty", 2, source=str(path))
    headers = [normalize_header(value) for value in first]
    rows = []
    for raw in iterator:
        row = {headers[index]: raw[index] if index < len(raw) else "" for index in range(len(headers))}
        rows.append(row)
    return headers, rows, {"encoding": None, "delimiter": None, "sheet": sheet.title}


def read_table(path: Path) -> tuple[list[str], list[dict[str, Any]], dict[str, Any]]:
    return read_csv(path) if path.suffix.lower() == ".csv" else read_xlsx(path)


def usable_headers(headers: Iterable[str]) -> list[str]:
    return [header for header in headers if normalize_header(header)]


def schema_mapping(headers: Iterable[str], overrides: dict[str, str] | None = None) -> tuple[dict[str, str], list[str]]:
    schema = load_schema()
    sources = {header_key(header): header for header in headers if normalize_header(header)}
    mapping: dict[str, str] = {}
    for field in schema["fields"]:
        canonical = field["name"]
        if overrides and canonical in overrides:
            match = sources.get(header_key(overrides[canonical]))
            if match:
                mapping[canonical] = match
            continue
        for alias in [canonical, *field.get("aliases", [])]:
            match = sources.get(header_key(alias))
            if match:
                mapping[canonical] = match
                break
    required = [field["name"] for field in schema["fields"] if field.get("required")]
    return mapping, [field for field in required if field not in mapping]


UNIT_MULTIPLIERS = {"k": 1_000, "m": 1_000_000, "b": 1_000_000_000, "万": 10_000, "亿": 100_000_000}


def parse_number(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return None if isinstance(value, float) and math.isnan(value) else float(value)
    text = str(value).strip()
    if not text or text.casefold() in {"nan", "none", "n/a", "-", "--"}:
        return None
    text = text.replace(",", "").replace("￥", "").replace("¥", "").replace("$", "").replace("€", "").replace("£", "")
    match = re.search(r"([-+]?\d+(?:\.\d+)?)\s*([kKmMbB万亿]?)", text)
    if not match:
        return None
    number = float(match.group(1))
    unit = match.group(2).casefold()
    return number * UNIT_MULTIPLIERS.get(unit, 1)


def parse_percent(value: Any) -> float | None:
    return parse_number(value)


def clean_id(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if math.isnan(value):
            return ""
        if value.is_integer():
            return format(value, ".0f")
    text = str(value).strip()
    return text[:-2] if re.fullmatch(r"\d+\.0", text) else text


def clean_url(value: Any) -> str:
    text = "" if value is None else str(value).strip()
    return text if re.match(r"^https?://", text, flags=re.I) else ""


def clean_string(value: Any) -> str:
    if value is None:
        return ""
    text = str(value).strip()
    return "" if text.casefold() in {"nan", "none"} else text


def duplicate_headers(headers: list[str]) -> list[str]:
    seen: set[str] = set()
    duplicates: list[str] = []
    for header in headers:
        key = header_key(header)
        if not key:
            continue
        if key in seen:
            duplicates.append(header)
        seen.add(key)
    return duplicates
