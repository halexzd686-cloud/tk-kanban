from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from _shared import emit, fail, skill_root, utc_now


INSIGHT_KEYS = ("executive_summary", "opportunities", "risks", "recommended_actions", "limitations")
DEFAULT_LOCALE = "zh-CN"
SUPPORTED_LOCALES = {"zh-CN", "en-US"}


def load_json(path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        fail(f"Unable to read JSON: {exc}", 2, source=str(path))
    if not isinstance(payload, dict):
        fail("JSON root must be an object", 3, source=str(path))
    return payload


def validate_insights(payload: dict[str, Any]) -> dict[str, Any]:
    result = {key: payload.get(key, "" if key == "executive_summary" else []) for key in INSIGHT_KEYS}
    if not isinstance(result["executive_summary"], str):
        fail("insights.executive_summary must be a string", 3)
    for key in INSIGHT_KEYS[1:]:
        if not isinstance(result[key], list) or not all(isinstance(item, str) for item in result[key]):
            fail(f"insights.{key} must be a list of strings", 3)
    return result


def normalize_locale(value: Any) -> str:
    locale = str(value or DEFAULT_LOCALE).strip()
    if locale.lower().startswith("zh"):
        return "zh-CN"
    if locale.lower().startswith("en"):
        return "en-US"
    fail(
        f"Unsupported dashboard locale: {locale}",
        3,
        supported_locales=sorted(SUPPORTED_LOCALES),
    )
    raise AssertionError("fail() must exit")


def render_dashboard_model(
    model: dict[str, Any],
    output: Path,
    *,
    insights: dict[str, Any] | None = None,
    locale: str | None = None,
    asset_mode: str = "inline",
) -> dict[str, Any]:
    model = dict(model)
    model["insights"] = validate_insights(insights if insights is not None else model.get("insights", {}))
    model["locale"] = normalize_locale(locale or model.get("locale"))
    model["rendered_at"] = utc_now()
    template_dir = skill_root() / "assets" / "static-dashboard"
    required = [template_dir / name for name in ("index.html", "app.js", "styles.css")]
    for path in required:
        if not path.is_file():
            fail("Dashboard template is incomplete", 4, missing=str(path))

    html = required[0].read_text(encoding="utf-8")
    token = "__DASHBOARD_JSON__"
    if html.count(token) != 1:
        fail("index.html must contain exactly one dashboard data token", 4)
    embedded = json.dumps(model, ensure_ascii=False, separators=(",", ":"))
    embedded = embedded.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    html = html.replace(token, embedded)
    html = html.replace('<html lang="zh-CN">', f'<html lang="{model["locale"]}">', 1)

    output = output.expanduser().resolve()
    if asset_mode == "inline":
        css = required[2].read_text(encoding="utf-8").replace("</style", "<\\/style")
        js = required[1].read_text(encoding="utf-8").replace("</script", "<\\/script")
        html = html.replace('<link rel="stylesheet" href="styles.css">', f"<style>\n{css}\n</style>", 1)
        html = html.replace('<script src="app.js"></script>', f"<script>\n{js}\n</script>", 1)
        index_path = output if output.suffix.lower() == ".html" else output / "index.html"
        index_path.parent.mkdir(parents=True, exist_ok=True)
        index_path.write_text(html, encoding="utf-8")
        return {"status": "ok", "asset_mode": "inline", "index": str(index_path), "product_count": len(model.get("products", []))}
    if asset_mode != "external":
        fail(f"Unsupported asset mode: {asset_mode}", 3)
    output.mkdir(parents=True, exist_ok=True)
    index_path = output / "index.html"
    index_path.write_text(html, encoding="utf-8")
    (output / "app.js").write_text(required[1].read_text(encoding="utf-8"), encoding="utf-8")
    (output / "styles.css").write_text(required[2].read_text(encoding="utf-8"), encoding="utf-8")
    return {"status": "ok", "asset_mode": "external", "output_dir": str(output), "index": str(index_path), "product_count": len(model.get("products", []))}


def main() -> None:
    parser = argparse.ArgumentParser(description="Render the offline tk-kanban HTML dashboard.")
    parser.add_argument("--model", required=True, help="dashboard-model.json path")
    parser.add_argument("--insights", help="Optional agent-authored insights.json path")
    parser.add_argument("--locale", help="Dashboard locale: zh-CN (default) or en-US")
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--output", help="Self-contained HTML output path")
    target.add_argument("--output-dir", help="Legacy three-file dashboard directory")
    parser.add_argument("--asset-mode", choices=("inline", "external"), help="Override asset packaging mode")
    args = parser.parse_args()

    model = load_json(Path(args.model).expanduser().resolve())
    insights = load_json(Path(args.insights).expanduser().resolve()) if args.insights else None
    mode = args.asset_mode or ("inline" if args.output else "external")
    destination = Path(args.output or args.output_dir)
    result = render_dashboard_model(model, destination, insights=insights, locale=args.locale, asset_mode=mode)
    emit(result)


if __name__ == "__main__":
    main()
