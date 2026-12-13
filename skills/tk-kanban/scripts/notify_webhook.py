from __future__ import annotations

import json
import urllib.request


SUPPORTED_PROVIDERS = ("feishu", "wecom", "telegram", "generic")


def _number(value: object) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _sort_key(product: dict) -> tuple:
    score = _number(product.get("opportunity_score"))
    growth = _number(product.get("sales_growth"))
    revenue = _number(product.get("revenue"))
    return (
        0 if score is not None else 1,
        -(score if score is not None else 0.0),
        0 if growth is not None else 1,
        -(growth if growth is not None else 0.0),
        0 if revenue is not None else 1,
        -(revenue if revenue is not None else 0.0),
        str(product.get("product_id") or ""),
        str(product.get("product_name") or ""),
    )


def build_action_summary(model: dict, limit: int = 3) -> dict:
    """Return a deterministic, network-free summary of the Top N follow-up products.

    The ranking mirrors the browser dashboard: opportunity_score descending,
    then sales_growth and revenue descending, with product_id/name as stable
    final tie-breakers. Conversion rate is deliberately absent because it is
    not present in the verified product schema.
    """
    products = [
        product for product in model.get("products", [])
        if isinstance(product, dict) and _number(product.get("opportunity_score")) is not None
    ]
    ranked = sorted(products, key=_sort_key)[: max(0, int(limit))]
    actions = []
    for index, product in enumerate(ranked, start=1):
        sales = _number(product.get("sales"))
        revenue = _number(product.get("revenue"))
        unit_revenue = round(revenue / sales, 2) if sales is not None and sales > 0 and revenue is not None else None
        actions.append({
            "rank": index,
            "product_name": product.get("product_name"),
            "product_id": product.get("product_id"),
            "category": product.get("category"),
            "shop_name": product.get("shop_name"),
            "opportunity_score": _number(product.get("opportunity_score")),
            "sales": sales,
            "sales_growth": _number(product.get("sales_growth")),
            "revenue": revenue,
            "commission_rate": _number(product.get("commission_rate")),
            "unit_revenue": unit_revenue,
        })
    market = model.get("market") if isinstance(model.get("market"), dict) else {}
    kpis = model.get("kpis") if isinstance(model.get("kpis"), dict) else {}
    return {
        "market": market,
        "currency": market.get("currency"),
        "kpis": {
            "product_count": kpis.get("product_count"),
            "total_sales": kpis.get("total_sales"),
            "total_revenue": kpis.get("total_revenue"),
        },
        "actions": actions,
        "note": "Conversion rate is not present in the source table; ranking uses verified proxy signals only.",
    }


def _format_text(summary: dict) -> str:
    lines = []
    for action in summary.get("actions", []):
        parts = [f"#{action.get('rank')} {action.get('product_name') or 'Unnamed'}"]
        score = action.get("opportunity_score")
        growth = action.get("sales_growth")
        commission = action.get("commission_rate")
        unit_revenue = action.get("unit_revenue")
        if score is not None:
            parts.append(f"opportunity {score}")
        if growth is not None:
            parts.append(f"growth {growth}%")
        if commission is not None:
            parts.append(f"commission {commission}%")
        if unit_revenue is not None:
            parts.append(f"unit_revenue {unit_revenue}")
        lines.append(" | ".join(parts))
    note = summary.get("note")
    if note:
        lines.append(str(note))
    return "\n".join(lines)


def build_webhook_payload(provider: str, summary: dict, chat_id: str | None = None) -> dict:
    """Build a provider-specific JSON payload without making any network call."""
    if provider not in SUPPORTED_PROVIDERS:
        raise ValueError(f"Unsupported webhook provider: {provider}")
    text = _format_text(summary)
    if provider == "feishu":
        return {"msg_type": "text", "content": {"text": text}}
    if provider == "wecom":
        return {"msgtype": "text", "text": {"content": text}}
    if provider == "telegram":
        payload = {"text": text}
        if chat_id is not None:
            payload["chat_id"] = chat_id
        return payload
    return {"summary": summary}


def send_webhook(
    url: str,
    provider: str,
    summary: dict,
    chat_id: str | None = None,
    timeout: int = 10,
) -> dict:
    """Send a webhook notification and return a machine-readable result.

    This function never raises for network or payload errors: it returns
    ``{"status": "failed", ...}`` so an optional notification can never break
    the dashboard build.
    """
    try:
        payload = build_webhook_payload(provider, summary, chat_id=chat_id)
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=timeout) as response:
            status = getattr(response, "status", None)
            if status is None and hasattr(response, "getcode"):
                status = response.getcode()
            response.read()
            return {
                "status": "sent",
                "provider": provider,
                "http_status": int(status or 200),
            }
    except Exception as exc:
        return {"status": "failed", "provider": provider, "error": str(exc)}
