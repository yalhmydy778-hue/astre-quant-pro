import json
import shutil
import tempfile
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest


ROOT = Path(__file__).resolve().parent
APP = ROOT / "astre_dashboard_v2.py"


class TestAstreDashboardV2(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name)

        self.app = self.root / APP.name
        shutil.copy2(APP, self.app)

        self.data = self.root / "alpha_data"
        self.data.mkdir()

        self.reports = self.root / "reports"
        self.reports.mkdir()

        self.report_path = (
            self.reports / "alpha_oos_report.json"
        )

        self.baseline_path = (
            self.root / "alpha_oos_baseline.json"
        )

        self.report = {
            "version": "1.0.0",
            "strategy": "v51_intelligent",
            "mode": "out_of_sample_paper",
            "live_trading": False,
            "live_trading_approved": False,
            "final_equity": 10000.25,
            "net_pnl": 0.25,
            "assets_tested": 2,
            "assets_frozen": 2,
            "closed_trades": 10,
            "wins": 4,
            "losses": 6,
            "open_positions": 1,
            "duration_days": 2.5,
            "profit_factor": 1.1,
            "win_rate_pct": 40,
            "return_pct": 0.0025,
            "expectancy": 0.025,
            "realized_pnl": 0.25,
            "worst_asset_drawdown_pct": 0.03,
            "samples": 100,
            "time_gaps": 5,
            "validation_checks": {
                "minimum_30_days": False,
                "minimum_100_closed_trades": False,
                "positive_net_pnl": True,
                "positive_expectancy": True,
                "profit_factor_above_1_2": False,
                "all_frozen_assets_present": True
            }
        }

        self.write_report()

        self.baseline_path.write_text(
            json.dumps({
                "assets": ["ALPHA_1", "ALPHA_2"],
                "settings": {
                    "position_pct": 0.01,
                    "fee": 0.001,
                    "slip": 0.0005
                }
            }),
            encoding="utf-8"
        )

        for asset in ["ALPHA_1", "ALPHA_2"]:
            (self.data / f"{asset}.csv").write_text(
                "timestamp,price,volume,liquidity,change24h\n"
                "1798741505,1.25,2000000,800000,2.5\n"
                "1798741565,1.30,2100000,810000,3.0\n",
                encoding="utf-8"
            )

    def write_report(self):
        self.report_path.write_text(
            json.dumps(self.report),
            encoding="utf-8"
        )

    def run_app(self):
        app = AppTest.from_file(
            str(self.app),
            default_timeout=30
        )

        app.run()

        self.assertEqual(
            len(app.exception),
            0,
            str(app.exception)
        )

        return app

    def check_app(self, app):
        self.assertEqual(
            len(app.exception),
            0,
            str(app.exception)
        )

    def metric_values(self, app):
        return [m.value for m in app.metric]

    def test_01_dashboard_startup(self):
        app = self.run_app()

        self.assertTrue(
            any(
                "ASTRE QUANT PRO" in t.value
                for t in app.title
            )
        )

    def test_02_arabic_default(self):
        app = self.run_app()

        self.assertEqual(
            app.sidebar.radio[0].value,
            "العربية"
        )

    def test_03_english_language(self):
        app = self.run_app()

        app.sidebar.radio[0].set_value(
            "English"
        ).run()

        self.check_app(app)

        self.assertEqual(
            app.sidebar.radio[0].value,
            "English"
        )

        self.assertTrue(
            any(
                m.label == "Paper Equity USD"
                for m in app.metric
            )
        )

    def test_04_all_arabic_pages(self):
        app = self.run_app()

        pages = list(
            app.sidebar.radio[1].options
        )

        self.assertEqual(len(pages), 7)

        for page in pages:
            with self.subTest(page=page):
                app.sidebar.radio[1].set_value(
                    page
                ).run()

                self.check_app(app)

    def test_05_all_english_pages(self):
        app = self.run_app()

        app.sidebar.radio[0].set_value(
            "English"
        ).run()

        self.check_app(app)

        pages = list(
            app.sidebar.radio[1].options
        )

        self.assertEqual(len(pages), 7)

        for page in pages:
            with self.subTest(page=page):
                app.sidebar.radio[1].set_value(
                    page
                ).run()

                self.check_app(app)

    def test_06_valid_oos_report(self):
        app = self.run_app()

        values = self.metric_values(app)

        self.assertIn("10,000.2500", values)
        self.assertIn("0.250000", values)
        self.assertIn("2 / 2", values)

    def test_07_missing_report(self):
        self.report_path.unlink()

        app = self.run_app()

        self.assertTrue(len(app.warning) > 0)

        self.assertNotIn(
            "10,000.2500",
            self.metric_values(app)
        )

    def test_08_corrupted_report(self):
        self.report_path.write_text(
            "{invalid json",
            encoding="utf-8"
        )

        app = self.run_app()

        self.assertTrue(len(app.warning) > 0)

        self.assertNotIn(
            "10,000.2500",
            self.metric_values(app)
        )

    def test_09_reject_live_report(self):
        self.report["live_trading"] = True

        self.write_report()

        app = self.run_app()

        self.assertTrue(len(app.warning) > 0)

        self.assertNotIn(
            "10,000.2500",
            self.metric_values(app)
        )

    def test_10_reject_wrong_strategy(self):
        self.report["strategy"] = "unknown"

        self.write_report()

        app = self.run_app()

        self.assertTrue(len(app.warning) > 0)

        self.assertNotIn(
            "10,000.2500",
            self.metric_values(app)
        )

    def test_11_market_radar(self):
        app = self.run_app()

        self.assertEqual(
            len(app.get("plotly_chart")),
            1
        )

        self.assertEqual(
            len(app.selectbox),
            1
        )

        self.assertEqual(
            list(app.selectbox[0].options),
            ["ALPHA_1", "ALPHA_2"]
        )

    def test_12_missing_market_data(self):
        for path in self.data.glob("*.csv"):
            path.unlink()

        app = self.run_app()

        self.assertEqual(
            len(app.get("plotly_chart")),
            0
        )

        self.assertTrue(len(app.warning) > 0)

    def test_13_frozen_assets_only(self):
        (self.data / "ALPHA_999.csv").write_text(
            "timestamp,price,volume,liquidity,change24h\n"
            "1798741565,5,2000000,800000,1\n",
            encoding="utf-8"
        )

        app = self.run_app()

        self.assertNotIn(
            "ALPHA_999",
            app.selectbox[0].options
        )

    def test_14_validation_progress(self):
        app = self.run_app()

        app.sidebar.radio[1].set_value(
            "الاختبار المستقل"
        ).run()

        self.check_app(app)

        values = self.metric_values(app)

        self.assertIn("3 / 6", values)
        self.assertIn("2.500 / 30", values)

    def test_15_trade_statistics(self):
        app = self.run_app()

        app.sidebar.radio[1].set_value(
            "الصفقات"
        ).run()

        self.check_app(app)

        values = self.metric_values(app)

        self.assertIn("4", values)
        self.assertIn("6", values)
        self.assertIn("1", values)
        self.assertIn("40.00%", values)

    def test_16_auto_refresh_control(self):
        app = self.run_app()

        app.sidebar.checkbox[0].set_value(
            False
        ).run()

        self.check_app(app)

        self.assertFalse(
            app.sidebar.checkbox[0].value
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
