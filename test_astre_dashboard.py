"""Automated tests for ASTRE Dashboard V1.0."""

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest


ROOT = Path(__file__).resolve().parent


class TestAstreDashboard(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name)

        shutil.copy2(
            ROOT / "astre_dashboard.py",
            self.root / "astre_dashboard.py"
        )

        self.data = self.root / "alpha_data"
        self.data.mkdir()

        self.reports = self.root / "reports"
        self.reports.mkdir()

        self.report_path = (
            self.reports / "alpha_oos_report.json"
        )

    def write_report(self, **updates):
        report = {
            "mode": "out_of_sample_paper",
            "strategy": "v51_intelligent",
            "live_trading": False,
            "final_equity": 10000.25,
            "net_pnl": 0.25,
            "assets_tested": 41,
            "closed_trades": 10,
            "profit_factor": 1.3,
            "win_rate_pct": 60,
            "time_gaps": 0,
            "validation_checks": {
                "minimum_30_days": False,
                "minimum_100_closed_trades": False,
                "positive_net_pnl": True,
                "positive_expectancy": True,
                "profit_factor_above_1_2": True,
                "all_frozen_assets_present": True
            }
        }

        report.update(updates)

        self.report_path.write_text(
            json.dumps(report),
            encoding="utf-8"
        )

    def write_market(self):
        path = self.data / "ALPHA_TEST.csv"

        path.write_text(
            "timestamp,price,volume,liquidity,change24h\n"
            "1798800000,1.0,2000000,800000,2.0\n"
            "1798800060,1.1,2100000,850000,3.0\n",
            encoding="utf-8"
        )

    def run_dashboard(self):
        app = AppTest.from_file(
            str(self.root / "astre_dashboard.py"),
            default_timeout=60
        )

        app.run()

        self.assertEqual(
            len(app.exception),
            0,
            str(app.exception)
        )

        return app

    def test_dashboard_startup(self):
        app = self.run_dashboard()

        self.assertEqual(
            app.title[-1].value,
            "ASTRE QUANT PRO"
        )

    def test_arabic_default(self):
        app = self.run_dashboard()

        self.assertEqual(
            app.sidebar.radio[0].value,
            "العربية"
        )

    def test_english_language(self):
        app = self.run_dashboard()

        app.sidebar.radio[0].set_value(
            "English"
        ).run()

        self.assertEqual(len(app.exception), 0)

        labels = [m.label for m in app.metric]

        self.assertIn("Paper Equity", labels)
        self.assertIn("Net PnL USD", labels)

    def test_missing_report(self):
        app = self.run_dashboard()

        self.assertEqual(app.metric[0].value, "—")

    def test_valid_report(self):
        self.write_report()

        app = self.run_dashboard()

        self.assertEqual(
            app.metric[0].value,
            "10,000.2500"
        )

        self.assertEqual(
            app.metric[1].value,
            "0.2500"
        )

        self.assertEqual(
            app.metric[2].value,
            "41"
        )

    def test_live_report_rejected(self):
        self.write_report(live_trading=True)

        app = self.run_dashboard()

        self.assertEqual(app.metric[0].value, "—")

    def test_wrong_mode_rejected(self):
        self.write_report(mode="live")

        app = self.run_dashboard()

        self.assertEqual(app.metric[0].value, "—")

    def test_invalid_json(self):
        self.report_path.write_text(
            "{invalid json",
            encoding="utf-8"
        )

        app = self.run_dashboard()

        self.assertEqual(app.metric[0].value, "—")

    def test_market_data(self):
        self.write_market()

        app = self.run_dashboard()

        self.assertEqual(len(app.dataframe), 1)

        table = app.dataframe[0].value

        self.assertEqual(len(table), 1)

        self.assertAlmostEqual(
            float(table.iloc[0]["السعر"]),
            1.1
        )

    def test_invalid_market_data(self):
        path = self.data / "INVALID.csv"

        path.write_text(
            "timestamp,price,volume,liquidity,change24h\n"
            "1798800000,-1,2000000,800000,2\n",
            encoding="utf-8"
        )

        app = self.run_dashboard()

        self.assertEqual(len(app.dataframe), 0)

    def test_validation_checks(self):
        self.write_report()

        app = self.run_dashboard()

        self.assertEqual(len(app.success), 5)

    def test_read_only_status(self):
        app = self.run_dashboard()

        app.sidebar.radio[0].set_value(
            "English"
        ).run()

        messages = [item.value for item in app.info]

        self.assertIn(
            "LIVE TRADING DISABLED — READ ONLY",
            messages
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
