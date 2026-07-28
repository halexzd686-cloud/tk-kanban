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


def main() -> None:
    parser = argparse.ArgumentParser(description="Render the offline tk-kanban HTML dashboard.")
    parser.add_argument("--model", required=True, help="dashboard-model.json path")
    parser.add_argument("--insights", help="Optional agent-authored insights.json path")
    parser.add_argument("--locale", help="Dashboard locale: zh-CN (default) or en-US")
    parser.add_argument("--output-dir", required=True, help="Dashboard output directory")
    args = parser.parse_args()

    model_path = Path(args.model).expanduser().resolve()
    model = load_json(model_path)
    if args.insights:
        model["insights"] = validate_insights(load_json(Path(args.insights).expanduser().resolve()))
    else:
        model["insights"] = validate_insights(model.get("insights", {}))
    model["locale"] = normalize_locale(args.locale or model.get("locale"))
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

    output_dir = Path(args.output_dir).expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "index.html").write_text(html, encoding="utf-8")
    (output_dir / "app.js").write_text(required[1].read_text(encoding="utf-8"), encoding="utf-8")
    (output_dir / "styles.css").write_text(required[2].read_text(encoding="utf-8"), encoding="utf-8")
    emit({"status": "ok", "output_dir": str(output_dir), "index": str(output_dir / "index.html"), "product_count": len(model.get("products", []))})


if __name__ == "__main__":
    main()
