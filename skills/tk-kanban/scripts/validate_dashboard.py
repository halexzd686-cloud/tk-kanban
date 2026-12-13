from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from _shared import emit


REQUIRED_DOM_IDS = (
    "dashboard-data",
    "hero-revenue",
    "hero-products",
    "quality-badge",
    "generated-at",
    "quality-panel",
    "top-status",
    "actions",
    "actionsTitle",
    "actionsNote",
    "actionsGrid",
    "kpi-grid",
    "executive-summary",
    "brief-side",
    "limitations",
    "category-chart",
    "category-pie",
    "price-chart",
    "growth-chart",
    "opportunity-focus",
    "opportunity-list",
    "search-input",
    "category-select",
    "sort-select",
    "page-size",
    "product-body",
    "result-count",
    "table-summary",
    "page-label",
    "prev-page",
    "next-page",
    "download-top",
    "download-table",
    "fields-button",
    "field-menu",
)


def validate_dashboard_path(target: Path) -> dict[str, object]:
    root = target.expanduser().resolve()
    errors: list[str] = []
    warnings: list[str] = []
    inline = root.is_file()
    index_path = root if inline else root / "index.html"
    files = {"index.html": index_path}
    if not inline:
        files.update({name: root / name for name in ("app.js", "styles.css")})
    for name, path in files.items():
        if not path.is_file(): errors.append(f"Missing {name}")
        elif path.stat().st_size < 100: errors.append(f"{name} is unexpectedly small")
    if errors:
        return {"status": "failed", "dashboard": str(root), "errors": errors, "warnings": warnings}

    html = index_path.read_text(encoding="utf-8")
    if inline:
        styles = re.findall(r"<style[^>]*>(.*?)</style>", html, flags=re.S | re.I)
        scripts = re.findall(r'<script(?![^>]*type=["\']application/json["\'])[^>]*>(.*?)</script>', html, flags=re.S | re.I)
        css = "\n".join(styles)
        js = "\n".join(scripts)
        if not css: errors.append("Embedded stylesheet was not found")
        if not js: errors.append("Embedded dashboard runtime was not found")
    else:
        js = files["app.js"].read_text(encoding="utf-8")
        css = files["styles.css"].read_text(encoding="utf-8")
    if "__DASHBOARD_JSON__" in html:
        errors.append("Unresolved dashboard data token")
    if re.search(r"<(?:script|link)[^>]+(?:src|href)=[\"']https?://", html, flags=re.I):
        errors.append("Remote script or stylesheet dependency detected")
    if re.search(r"\bfetch\s*\(", js):
        errors.append("fetch() is not allowed in an offline dashboard")
    if re.search(r"deepseek|openai", html + js + css, flags=re.I):
        errors.append("External model branding or integration detected")
    if inline:
        if re.search(r'<(?:script|link)[^>]+(?:src|href)=["\'](?:app\.js|styles\.css)["\']', html, flags=re.I):
            errors.append("Inline dashboard still references external assets")
    else:
        for reference in ("app.js", "styles.css"):
            if reference not in html: errors.append(f"index.html does not reference {reference}")
    # --- DOM contract validation: every JS element reference must exist in HTML ---
    js_id_refs = set()
    for m in re.finditer(r'\bgetElementById\s*\(\s*["\']([^"\']+)["\']', js):
        js_id_refs.add(m.group(1))
    for m in re.finditer(r'\bquerySelector(?:All)?\s*\(\s*["\']#([A-Za-z_][\w-]*)["\']', js):
        js_id_refs.add(m.group(1))
    for m in re.finditer(r'\bclosest\s*\(\s*["\']#([A-Za-z_][\w-]*)["\']', js):
        js_id_refs.add(m.group(1))

    for element_id in sorted(js_id_refs):
        if f'id="{element_id}"' not in html:
            errors.append(f"JS references #{element_id} but it does not exist in index.html")

    # Template contract, including IDs reached through dynamic JS lookups.
    for element_id in REQUIRED_DOM_IDS:
        if f'id="{element_id}"' not in html:
            errors.append(f"Missing required dashboard element #{element_id}")

    match = re.search(r'<script id="dashboard-data" type="application/json">(.*?)</script>', html, flags=re.S)
    model = None
    if not match:
        errors.append("Embedded dashboard JSON was not found")
    else:
        try:
            model = json.loads(match.group(1))
        except json.JSONDecodeError as exc:
            errors.append(f"Embedded dashboard JSON is invalid: {exc}")
    if model is not None:
        products = model.get("products")
        if not isinstance(products, list) or not products:
            errors.append("Embedded product list is missing or empty")
        expected = model.get("kpis", {}).get("product_count")
        if isinstance(products, list) and expected != len(products):
            errors.append("KPI product count does not match embedded products")
        if model.get("schema_version") == 2:
            duplicated = [key for key in ("top_opportunities", "top_sales", "rising_products", "declining_products") if key in model]
            if duplicated: errors.append(f"Schema v2 duplicates product rankings: {', '.join(duplicated)}")
            market = model.get("market", {})
            if not isinstance(market, dict) or not re.fullmatch(r"[A-Z]{3}", str(market.get("currency", ""))):
                errors.append("Schema v2 market currency is missing or invalid")

    status = "passed" if not errors else "failed"
    return {"status": status, "dashboard": str(root), "asset_mode": "inline" if inline else "external", "errors": errors, "warnings": warnings, "product_count": len(model.get("products", [])) if model else 0}


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate a generated tk-kanban dashboard.")
    parser.add_argument("dashboard", help="Generated index.html or legacy dashboard directory")
    args = parser.parse_args()
    result = validate_dashboard_path(Path(args.dashboard))
    emit(result)
    if result["status"] != "passed": raise SystemExit(4)


if __name__ == "__main__":
    main()
