from __future__ import annotations

import math
import re
from dataclasses import asdict, dataclass
from datetime import date, datetime
from typing import Any, Iterable


UNIT_MULTIPLIERS = {
    "k": 1_000,
    "m": 1_000_000,
    "b": 1_000_000_000,
    "万": 10_000,
    "亿": 100_000_000,
}

COUNTRY_ALIASES = {
    "us": "US", "usa": "US", "united states": "US", "美国": "US",
    "gb": "GB", "uk": "GB", "united kingdom": "GB", "英国": "GB",
    "fr": "FR", "france": "FR", "法国": "FR",
    "de": "DE", "germany": "DE", "德国": "DE",
    "es": "ES", "spain": "ES", "西班牙": "ES",
    "jp": "JP", "japan": "JP", "日本": "JP",
    "cn": "CN", "china": "CN", "中国": "CN",
}

MARKET_PROFILES = {
    "US": ("en-US", "USD", ".", (",",)),
    "GB": ("en-GB", "GBP", ".", (",",)),
    "FR": ("fr-FR", "EUR", ",", (" ", "\u00a0", "\u202f", ".")),
    "DE": ("de-DE", "EUR", ",", (".", " ", "\u00a0", "\u202f")),
    "ES": ("es-ES", "EUR", ",", (".", " ", "\u00a0", "\u202f")),
    "JP": ("ja-JP", "JPY", ".", (",",)),
    "CN": ("zh-CN", "CNY", ".", (",",)),
}

CURRENCY_SYMBOLS = {"€": "EUR", "£": "GBP", "$": "USD", "¥": "JPY", "￥": "CNY"}
CURRENCY_COUNTRIES = {"USD": "US", "GBP": "GB", "EUR": "FR", "JPY": "JP", "CNY": "CN"}


@dataclass(frozen=True)
class MarketContext:
    country: str | None
    locale: str
    currency: str
    decimal_separator: str
    group_separators: tuple[str, ...]
    detection_source: str

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        labels = {" ": "space", "\u00a0": "NBSP", "\u202f": "NNBSP"}
        payload["group_separators"] = [labels.get(value, value) for value in self.group_separators]
        return payload


def _canonical_country(value: Any) -> str | None:
    text = str(value or "").strip().casefold()
    if not text:
        return None
    if text.upper() in MARKET_PROFILES:
        return text.upper()
    return COUNTRY_ALIASES.get(text)


def _sample_values(rows: Iterable[dict[str, Any]], headers: Iterable[str], limit: int = 200) -> list[str]:
    preferred = [
        header for header in headers
        if re.search(r"price|revenue|sales|gmv|amount|价格|售价|销售额|佣金", str(header), flags=re.I)
    ]
    selected = preferred or list(headers)
    values: list[str] = []
    for row in rows:
        for header in selected:
            value = row.get(header)
            if value not in (None, ""):
                values.append(str(value))
                if len(values) >= limit:
                    return values
    return values


def _infer_decimal_separator(values: Iterable[str]) -> str | None:
    comma_decimal = 0
    dot_decimal = 0
    for value in values:
        text = str(value).strip().replace("\u00a0", " ").replace("\u202f", " ")
        match = re.search(r"\d([.,])(\d{1,2})(?:\D|$)", text)
        if not match:
            continue
        if match.group(1) == ",":
            comma_decimal += 1
        else:
            dot_decimal += 1
    if comma_decimal == dot_decimal == 0:
        return None
    return "," if comma_decimal > dot_decimal else "."


def detect_market(
    headers: list[str],
    rows: list[dict[str, Any]],
    mapping: dict[str, str] | None = None,
    *,
    country: str | None = None,
    currency: str | None = None,
    locale: str | None = None,
) -> MarketContext:
    mapping = mapping or {}
    explicit_country = _canonical_country(country)
    detected_country = explicit_country
    source = "explicit" if any((country, currency, locale)) else "fallback"

    if detected_country is None and mapping.get("country"):
        country_header = mapping["country"]
        counts: dict[str, int] = {}
        for row in rows:
            canonical = _canonical_country(row.get(country_header))
            if canonical:
                counts[canonical] = counts.get(canonical, 0) + 1
        if counts:
            detected_country = max(counts, key=counts.get)  # type: ignore[arg-type]
            source = "country_field"

    samples = _sample_values(rows, headers)
    detected_currency = str(currency or "").strip().upper() or None
    if detected_currency is None:
        symbol_counts = {
            code: sum(value.count(symbol) for value in samples)
            for symbol, code in CURRENCY_SYMBOLS.items()
        }
        symbol_counts = {code: count for code, count in symbol_counts.items() if count}
        if symbol_counts:
            detected_currency = max(symbol_counts, key=symbol_counts.get)  # type: ignore[arg-type]
            if source == "fallback":
                source = "currency_symbol"

    if detected_country is None and detected_currency:
        detected_country = CURRENCY_COUNTRIES.get(detected_currency)

    profile_country = detected_country or "US"
    profile_locale, profile_currency, decimal, groups = MARKET_PROFILES[profile_country]
    inferred_decimal = _infer_decimal_separator(samples)
    if inferred_decimal and not explicit_country and not locale:
        decimal = inferred_decimal
        groups = (".", " ", "\u00a0", "\u202f") if decimal == "," else (",", " ", "\u00a0", "\u202f")
        if detected_currency == "EUR" and decimal == "," and detected_country in (None, "US"):
            profile_locale = "fr-FR"
            detected_country = None
        if source == "fallback":
            source = "numeric_sample"

    return MarketContext(
        country=detected_country,
        locale=str(locale or profile_locale),
        currency=str(detected_currency or profile_currency),
        decimal_separator=decimal,
        group_separators=tuple(groups),
        detection_source=source,
    )


def parse_localized_number(value: Any, context: MarketContext | None = None) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return None if isinstance(value, float) and math.isnan(value) else float(value)
    text = str(value).strip()
    if not text or text.casefold() in {"nan", "none", "n/a", "-", "--"}:
        return None

    decimal = context.decimal_separator if context else _infer_decimal_separator([text]) or "."
    text = text.replace("\u00a0", " ").replace("\u202f", " ")
    text = re.sub(r"(?:USD|EUR|GBP|JPY|CNY|RMB)", "", text, flags=re.I)
    for symbol in CURRENCY_SYMBOLS:
        text = text.replace(symbol, "")
    text = text.replace("%", "").replace("'", "").strip()

    group_separators = context.group_separators if context else ((",", " ") if decimal == "." else (".", " "))
    for separator in group_separators:
        if separator and separator != decimal:
            text = text.replace(separator, "")
    if decimal != ".":
        text = text.replace(decimal, ".")

    match = re.search(r"([-+]?\d+(?:\.\d+)?)\s*([kKmMbB万亿]?)", text)
    if not match:
        return None
    number = float(match.group(1))
    unit = match.group(2).casefold()
    return number * UNIT_MULTIPLIERS.get(unit, 1)


def parse_price_range(value: Any, context: MarketContext | None = None) -> tuple[float | None, float | None]:
    if value is None or isinstance(value, (int, float)):
        parsed = parse_localized_number(value, context)
        return parsed, parsed
    text = str(value).strip()
    parts = re.split(r"\s*(?:–|—|~|至|\bto\b|(?<=\d)-(?=[^\d+-]*\d))\s*", text, maxsplit=1, flags=re.I)
    if len(parts) == 2:
        low = parse_localized_number(parts[0], context)
        high = parse_localized_number(parts[1], context)
        if low is not None and high is not None:
            return (low, high) if low <= high else (high, low)
    parsed = parse_localized_number(value, context)
    return parsed, parsed


def normalize_date(value: Any, context: MarketContext | None = None) -> str:
    if value in (None, ""):
        return ""
    if isinstance(value, datetime):
        return value.isoformat(timespec="seconds")
    if isinstance(value, date):
        return value.isoformat()
    text = str(value).strip()
    if not text:
        return ""
    normalized = re.sub(r"[年月]", "-", text.replace("日", ""))
    formats = ["%Y-%m-%d", "%Y/%m/%d", "%Y.%m.%d"]
    if context and context.country == "US":
        formats.extend(["%m/%d/%Y", "%m-%d-%Y"])
    formats.extend(["%d-%m-%Y", "%d/%m/%Y", "%d.%m.%Y"])
    for pattern in formats:
        try:
            return datetime.strptime(normalized, pattern).date().isoformat()
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).isoformat()
    except ValueError:
        return text
