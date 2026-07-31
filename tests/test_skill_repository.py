from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest


REPO_ROOT = Path(__file__).resolve().parents[1]
CANONICAL_SKILL = REPO_ROOT / "skills" / "tk-kanban"
LEGACY_SKILL = REPO_ROOT / ".agents" / "skills" / "tk-kanban"


def active_skill() -> Path:
    if CANONICAL_SKILL.is_dir():
        return CANONICAL_SKILL
    return LEGACY_SKILL


class SkillRepositoryTests(unittest.TestCase):
    def test_skill_has_one_canonical_source(self) -> None:
        self.assertTrue(
            (CANONICAL_SKILL / "SKILL.md").is_file(),
            "The canonical skill must live at skills/tk-kanban.",
        )
        tracked = subprocess.run(
            [
                "git",
                "ls-files",
                ".agents/skills/tk-kanban/**",
                ".claude/skills/tk-kanban/**",
            ],
            cwd=REPO_ROOT,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
        self.assertEqual(
            tracked,
            "",
            "Legacy .agents/.claude skill payloads must not remain tracked.",
        )

    def test_installation_directories_are_ignored(self) -> None:
        rules = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
        self.assertIn("/.agents/", rules)
        self.assertIn("/.claude/", rules)

    def test_skill_forbids_patching_generated_dashboard_files(self) -> None:
        skill_text = (active_skill() / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn(
            "Never patch generated dashboard files",
            skill_text,
            "The workflow must repair templates and re-render instead of patching output files.",
        )

    def test_skill_frontmatter_is_valid(self) -> None:
        skill = active_skill()
        lines = (skill / "SKILL.md").read_text(encoding="utf-8").splitlines()
        self.assertGreaterEqual(len(lines), 4)
        self.assertEqual(lines[0], "---")
        closing = lines.index("---", 1)
        fields = {}
        for line in lines[1:closing]:
            key, separator, value = line.partition(":")
            self.assertEqual(separator, ":", f"Invalid frontmatter line: {line}")
            fields[key.strip()] = value.strip()
        self.assertEqual(set(fields), {"name", "description"})
        self.assertEqual(fields["name"], skill.name)
        self.assertRegex(fields["name"], re.compile(r"^[a-z0-9-]{1,64}$"))
        self.assertTrue(fields["description"])


class DashboardPipelineTests(unittest.TestCase):
    def test_one_pass_builder_emits_single_file_market_aware_dashboard(self) -> None:
        scripts = active_skill() / "scripts"
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "fr-products.csv"
            dashboard_dir = root / "delivery"
            output = dashboard_dir / "index.html"
            source.write_text(
                "\n".join([
                    "product_name;price;country;sales;revenue;sales_growth;commission_rate;category;shop_name",
                    "Produit A;€17,20;FR;1,2K;18850.45;33.33%;12,5%;Maison;Boutique A",
                    "Produit B;€56,95;FR;800;9920.10;-5.50%;10%;Maison;Boutique B",
                    "Produit C;€24,95;FR;500;7310.75;8.25%;7.5%;Cuisine;Boutique C",
                ]),
                encoding="utf-8-sig",
            )

            build = subprocess.run(
                [sys.executable, str(scripts / "build_dashboard.py"), str(source), "--output", str(output)],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(build.returncode, 0, build.stdout + build.stderr)
            result = json.loads(build.stdout)
            self.assertEqual(result["source_reads"], 1)
            self.assertEqual(result["asset_mode"], "inline")
            self.assertEqual(result["market"]["currency"], "EUR")
            self.assertEqual({path.name for path in dashboard_dir.iterdir()}, {"index.html"})

            html = output.read_text(encoding="utf-8")
            self.assertIn("<style>", html)
            self.assertNotIn('href="styles.css"', html)
            self.assertNotIn('src="app.js"', html)
            match = re.search(r'<script id="dashboard-data" type="application/json">(.*?)</script>', html, re.S)
            self.assertIsNotNone(match)
            model = json.loads(match.group(1))
            self.assertEqual(model["schema_version"], 2)
            self.assertEqual(model["market"]["currency"], "EUR")
            self.assertEqual(model["products"][0]["price"], 17.2)
            self.assertEqual([product["price"] for product in model["products"]], [17.2, 56.95, 24.95])
            self.assertEqual(model["products"][0]["revenue"], 18850.45)
            self.assertEqual(model["products"][0]["sales_growth"], 33.33)
            self.assertEqual(model["products"][0]["commission_rate"], 12.5)
            self.assertNotIn("top_opportunities", model)
            self.assertFalse(model["insights"]["executive_summary"])

            validate = subprocess.run(
                [sys.executable, str(scripts / "validate_dashboard.py"), str(output)],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(validate.returncode, 0, validate.stdout + validate.stderr)
            self.assertEqual(json.loads(validate.stdout)["asset_mode"], "inline")

    def test_one_pass_builder_writes_intermediates_only_in_debug_mode(self) -> None:
        scripts = active_skill() / "scripts"
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "products.csv"
            output = root / "delivery" / "index.html"
            debug = root / "debug"
            brief = root / "analysis-brief.json"
            source.write_text(
                "product_name,price,country,sales,revenue\nA,$10.00,US,2,$20.00",
                encoding="utf-8-sig",
            )
            build = subprocess.run(
                [
                    sys.executable, str(scripts / "build_dashboard.py"), str(source),
                    "--output", str(output), "--debug-dir", str(debug), "--analysis-brief", str(brief),
                ],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(build.returncode, 0, build.stdout + build.stderr)
            self.assertEqual(
                {path.name for path in debug.iterdir()},
                {"inspection.json", "normalization-report.json", "normalized.csv", "dashboard-model.json"},
            )
            brief_payload = json.loads(brief.read_text(encoding="utf-8"))
            self.assertIn("representative_products", brief_payload)
            self.assertNotIn("products", brief_payload)

    def test_metrics_emit_structured_quality_warnings(self) -> None:
        scripts = active_skill() / "scripts"
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "normalized.csv"
            output = root / "dashboard-model.json"
            source.write_text(
                "\n".join([
                    "product_name,price,sales,revenue,sales_growth,commission_rate,category,shop_name",
                    "A,10,10,100,5,12,Home,Shop A",
                    "B,20,20,400,10,,Home,Shop B",
                    "C,30,30,900,15,18,,Shop C",
                ]),
                encoding="utf-8-sig",
            )

            build = subprocess.run(
                [
                    sys.executable,
                    str(scripts / "build_dashboard_metrics.py"),
                    str(source),
                    "--output",
                    str(output),
                ],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(build.returncode, 0, build.stdout + build.stderr)

            quality = json.loads(output.read_text(encoding="utf-8"))["data_quality"]
            self.assertEqual(quality["status"], "warning")
            self.assertEqual(
                quality["warnings"],
                [{
                    "code": "partial_fields",
                    "fields": [
                        {"field": "commission_rate", "available_count": 2, "missing_count": 1},
                        {"field": "category", "available_count": 2, "missing_count": 1},
                    ],
                    "ranking_fields": ["commission_rate"],
                }],
            )
            self.assertNotIn("Some metrics", json.dumps(quality, ensure_ascii=False))

    def test_render_and_validate_smoke_dashboard(self) -> None:
        skill = active_skill()
        scripts = skill / "scripts"
        model = {
            "kpis": {
                "product_count": 1,
                "total_sales": 12,
                "total_revenue": 120,
                "median_price": 10,
                "average_commission": 15,
                "shop_count": 1,
            },
            "data_quality": {"status": "ready", "warnings": []},
            "products": [
                {
                    "product_name": "Smoke Product",
                    "product_id": "0001",
                    "shop_name": "Smoke Shop",
                    "category": "Smoke",
                    "price": 10,
                    "sales": 12,
                    "sales_growth": 25,
                    "revenue": 120,
                    "commission_rate": 15,
                    "opportunity_score": 80,
                    "fastmoss_url": "",
                    "tiktok_url": "",
                }
            ],
            "category_summary": [{"name": "Smoke", "revenue": 120}],
            "price_distribution": [{"label": "$0-$20", "product_count": 1}],
            "top_opportunities": [
                {
                    "product_name": "Smoke Product",
                    "shop_name": "Smoke Shop",
                    "category": "Smoke",
                    "sales": 12,
                    "sales_growth": 25,
                    "revenue": 120,
                    "opportunity_score": 80,
                }
            ],
        }
        insights = {
            "executive_summary": "Smoke summary.",
            "opportunities": ["Opportunity one.", "Opportunity two."],
            "risks": ["Risk one.", "Risk two."],
            "recommended_actions": ["Action one.", "Action two."],
            "limitations": ["Limitation one.", "Limitation two."],
        }

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            model_path = root / "dashboard-model.json"
            insights_path = root / "insights.json"
            output_dir = root / "dashboard"
            model_path.write_text(json.dumps(model), encoding="utf-8")
            insights_path.write_text(json.dumps(insights), encoding="utf-8")

            render = subprocess.run(
                [
                    sys.executable,
                    str(scripts / "render_dashboard.py"),
                    "--model",
                    str(model_path),
                    "--insights",
                    str(insights_path),
                    "--output-dir",
                    str(output_dir),
                ],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(render.returncode, 0, render.stdout + render.stderr)

            validate = subprocess.run(
                [
                    sys.executable,
                    str(scripts / "validate_dashboard.py"),
                    str(output_dir),
                ],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(validate.returncode, 0, validate.stdout + validate.stderr)
            result = json.loads(validate.stdout)
            self.assertEqual(result["status"], "passed")
            self.assertEqual(result["product_count"], 1)
            self.assertIn(
                '"locale":"zh-CN"',
                (output_dir / "index.html").read_text(encoding="utf-8"),
            )
            self.assertEqual(
                {path.name for path in output_dir.iterdir()},
                {"index.html", "app.js", "styles.css"},
            )


if __name__ == "__main__":
    unittest.main()
