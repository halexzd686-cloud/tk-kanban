from __future__ import annotations

import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch


SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "tk-kanban" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from notify_webhook import (  # noqa: E402
    build_action_summary,
    build_webhook_payload,
    send_webhook,
)


def sample_model() -> dict:
    return {
        "market": {"currency": "USD"},
        "kpis": {"product_count": 4, "total_sales": 16, "total_revenue": 650},
        "products": [
            {
                "product_name": "Third",
                "product_id": "3",
                "shop_name": "Shop",
                "category": "Test",
                "sales": 3,
                "sales_growth": 5,
                "revenue": 300,
                "commission_rate": 10,
                "opportunity_score": 70,
            },
            {
                "product_name": "First",
                "product_id": "1",
                "shop_name": "Shop",
                "category": "Test",
                "sales": 10,
                "sales_growth": 25,
                "revenue": 100,
                "commission_rate": 12,
                "opportunity_score": 90,
            },
            {
                "product_name": "Second",
                "product_id": "2",
                "shop_name": "Shop",
                "category": "Test",
                "sales": 2,
                "sales_growth": 5,
                "revenue": 200,
                "commission_rate": 20,
                "opportunity_score": 80,
            },
            {
                "product_name": "Fourth",
                "product_id": "4",
                "shop_name": "Shop",
                "category": "Test",
                "sales": 1,
                "sales_growth": -5,
                "revenue": 50,
                "commission_rate": 5,
                "opportunity_score": 60,
            },
        ],
    }


class NotifyWebhookTests(unittest.TestCase):
    def test_build_action_summary_ranks_top3_and_computes_unit_revenue(self) -> None:
        summary = build_action_summary(sample_model())
        self.assertEqual([action["product_name"] for action in summary["actions"]], ["First", "Second", "Third"])
        self.assertEqual([action["rank"] for action in summary["actions"]], [1, 2, 3])
        self.assertEqual(summary["actions"][0]["unit_revenue"], 10.0)
        self.assertEqual(summary["actions"][1]["unit_revenue"], 100.0)
        self.assertEqual(summary["actions"][2]["unit_revenue"], 100.0)
        self.assertIn("Conversion rate", summary["note"])

    def test_build_action_summary_uses_growth_and_revenue_tie_breakers(self) -> None:
        model = {
            "market": {"currency": "USD"},
            "kpis": {},
            "products": [
                {"product_name": "Low Growth", "product_id": "a", "sales": 1, "sales_growth": 5, "revenue": 100, "opportunity_score": 80},
                {"product_name": "High Growth Low Revenue", "product_id": "b", "sales": 1, "sales_growth": 10, "revenue": 100, "opportunity_score": 80},
                {"product_name": "High Growth High Revenue", "product_id": "c", "sales": 1, "sales_growth": 10, "revenue": 300, "opportunity_score": 80},
            ],
        }
        summary = build_action_summary(model)
        self.assertEqual(
            [action["product_name"] for action in summary["actions"]],
            ["High Growth High Revenue", "High Growth Low Revenue", "Low Growth"],
        )

    def test_build_webhook_payload_for_feishu_wecom_telegram_and_generic(self) -> None:
        summary = build_action_summary(sample_model())

        feishu = build_webhook_payload("feishu", summary)
        self.assertEqual(feishu["msg_type"], "text")
        self.assertIn("First", feishu["content"]["text"])

        wecom = build_webhook_payload("wecom", summary)
        self.assertEqual(wecom["msgtype"], "text")
        self.assertIn("First", wecom["text"]["content"])

        telegram = build_webhook_payload("telegram", summary, chat_id="42")
        self.assertEqual(telegram["chat_id"], "42")
        self.assertIn("First", telegram["text"])

        generic = build_webhook_payload("generic", summary)
        self.assertEqual(generic["summary"], summary)

        with self.assertRaises(ValueError):
            build_webhook_payload("unknown", summary)

    def test_send_webhook_posts_json_with_mocked_urlopen(self) -> None:
        summary = build_action_summary(sample_model())

        class FakeResponse:
            status = 200

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def read(self):
                return b"{}"

        captured = {}

        def fake_urlopen(request, timeout=None):
            captured["request"] = request
            captured["timeout"] = timeout
            return FakeResponse()

        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            result = send_webhook("https://example.com/hook", "feishu", summary, timeout=7)

        self.assertEqual(result["status"], "sent")
        self.assertEqual(result["provider"], "feishu")
        self.assertEqual(result["http_status"], 200)
        self.assertEqual(captured["timeout"], 7)
        self.assertEqual(captured["request"].get_method(), "POST")
        self.assertEqual(json.loads(captured["request"].data)["msg_type"], "text")

    def test_send_webhook_returns_failed_instead_of_raising(self) -> None:
        summary = build_action_summary(sample_model())

        def broken_urlopen(request, timeout=None):
            raise OSError("network down")

        with patch("urllib.request.urlopen", side_effect=broken_urlopen):
            result = send_webhook("https://example.com/hook", "generic", summary)

        self.assertEqual(result["status"], "failed")
        self.assertIn("network down", result["error"])


if __name__ == "__main__":
    unittest.main()
