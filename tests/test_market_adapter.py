from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import unittest


SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "tk-kanban" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from market_adapter import (  # noqa: E402
    detect_market,
    normalize_date,
    parse_localized_number,
    parse_localized_percent,
    parse_price_range,
)
from _shared import read_xlsx  # noqa: E402

try:
    from openpyxl import Workbook
except ImportError:  # pragma: no cover - optional XLSX dependency
    Workbook = None


class MarketAdapterTests(unittest.TestCase):
    def context(self, country: str):
        return detect_market(["country"], [{"country": country}], {"country": "country"})

    def test_parses_market_number_formats(self) -> None:
        cases = [
            ("FR", "€17,20", 17.2, "EUR"),
            ("FR", "1,2K", 1200.0, "EUR"),
            ("DE", "1.234,56 €", 1234.56, "EUR"),
            ("ES", "1.234,56 €", 1234.56, "EUR"),
            ("GB", "£1,234.56", 1234.56, "GBP"),
            ("US", "$1,234.56", 1234.56, "USD"),
            ("JP", "¥1,234", 1234.0, "JPY"),
            ("CN", "1.2万", 12000.0, "CNY"),
        ]
        for country, raw, expected, currency in cases:
            with self.subTest(country=country, raw=raw):
                context = self.context(country)
                self.assertEqual(context.currency, currency)
                self.assertAlmostEqual(parse_localized_number(raw, context), expected)

    def test_detects_euro_decimal_comma_without_country_column(self) -> None:
        context = detect_market(["price"], [{"price": "€17,20"}], {"price": "price"})
        self.assertEqual(context.currency, "EUR")
        self.assertEqual(context.decimal_separator, ",")
        self.assertAlmostEqual(parse_localized_number("€17,20", context), 17.2)

    def test_value_separator_wins_for_mixed_fastmoss_formats(self) -> None:
        headers = ["price", "revenue", "sales_growth", "commission_rate"]
        rows = [
            {"price": "€17,20", "revenue": "18850.45", "sales_growth": "33.33%", "commission_rate": "12.5%"},
            {"price": "€56,95", "revenue": "9920.10", "sales_growth": "8.25%", "commission_rate": "10.0%"},
            {"price": "€24,95", "revenue": "7310.75", "sales_growth": "-5.50%", "commission_rate": "7.5%"},
        ]
        context = detect_market(headers, rows, {header: header for header in headers})

        self.assertEqual(context.currency, "EUR")
        self.assertEqual(context.decimal_separator, ".")
        self.assertEqual([parse_localized_number(row["price"], context) for row in rows], [17.2, 56.95, 24.95])
        self.assertEqual(parse_localized_number(rows[0]["revenue"], context), 18850.45)
        self.assertEqual(parse_localized_percent(rows[0]["sales_growth"], context), 33.33)
        self.assertEqual(parse_localized_percent("12,5%", context), 12.5)

    def test_parses_price_ranges_and_uses_ordered_bounds(self) -> None:
        context = self.context("FR")
        self.assertEqual(parse_price_range("€17,20–€22,50", context), (17.2, 22.5))
        self.assertEqual(parse_price_range("€22,50-€17,20", context), (17.2, 22.5))

    def test_normalizes_dates_using_market_order(self) -> None:
        self.assertEqual(normalize_date("31/07/2026", self.context("FR")), "2026-07-31")
        self.assertEqual(normalize_date("07/31/2026", self.context("US")), "2026-07-31")

    @unittest.skipUnless(Workbook, "openpyxl is required for XLSX format tests")
    def test_preserves_xlsx_percent_and_currency_number_formats(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "formatted.xlsx"
            workbook = Workbook()
            sheet = workbook.active
            sheet.append(["product_name", "price", "commission_rate"])
            sheet.append(["Produit", 17.2, 0.125])
            sheet["B2"].number_format = '€#,##0.00'
            sheet["C2"].number_format = "0.0%"
            workbook.save(path)
            _, rows, _ = read_xlsx(path)
            self.assertEqual(rows[0]["price"], "€17.2")
            self.assertEqual(rows[0]["commission_rate"], "12.5%")


if __name__ == "__main__":
    unittest.main()
