import csv
import json
import tempfile
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent
APP = ROOT / "astre_dashboard_v3.py"


class TestAstreDashboardV3(unittest.TestCase):

    def setUp(self):
        self.app = AppTest.from_file(
            str(APP),
            default_timeout=60
        ).run()

    def assert_healthy(self):
        self.assertEqual(
            len(self.app.exception),
            0,
            str(self.app.exception)
        )

    def select_page(self, index):
        self.app.sidebar.radio[1].set_value(
            self.app.sidebar.radio[1].options[index]
        ).run()
        self.assert_healthy()

    def test_01_startup(self):
        self.assert_healthy()

    def test_02_arabic_default(self):
        self.assertEqual(
            self.app.sidebar.radio[0].value,
            "العربية"
        )
        self.assert_healthy()

    def test_03_english_language(self):
        self.app.sidebar.radio[0].set_value(
            "English"
        ).run()
        self.assert_healthy()
        self.assertIn(
            "Dashboard",
            self.app.sidebar.radio[1].options
        )

    def test_04_navigation_count(self):
        self.assertEqual(
            len(self.app.sidebar.radio[1].options),
            9
        )

    def test_05_dashboard(self):
        self.select_page(0)
        self.assertGreaterEqual(
            len(self.app.metric), 8
        )

    def test_06_market_radar(self):
        self.select_page(1)

    def test_07_signals(self):
        self.select_page(2)

    def test_08_trades(self):
        self.select_page(3)

    def test_09_risk_management(self):
        self.select_page(4)

    def test_10_strategies(self):
        self.select_page(5)

    def test_11_validation(self):
        self.select_page(6)

    def test_12_data_quality(self):
        self.select_page(7)

    def test_13_settings(self):
        self.select_page(8)

    def test_14_live_disabled_notice(self):
        self.app.sidebar.radio[0].set_value(
            "English"
        ).run()

        self.assert_healthy()

        warnings = [
            item.value
            for item in self.app.sidebar.warning
        ]

        self.assertIn(
            "Live trading disabled",
            warnings
        )

    def test_15_auto_refresh_toggle(self):
        self.app.sidebar.checkbox[0].uncheck().run()
        self.assert_healthy()

        self.assertFalse(
            self.app.sidebar.checkbox[0].value
        )

    def test_16_market_cache_isolation(self):
        source = APP.read_text(encoding="utf-8")

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = root / "alpha_data"
            data.mkdir()

            baseline = root / "alpha_oos_baseline.json"

            baseline.write_text(
                json.dumps({"assets": ["ALPHA_TEST"]}),
                encoding="utf-8"
            )

            with (data / "ALPHA_TEST.csv").open(
                "w",
                newline="",
                encoding="utf-8"
            ) as file:
                writer = csv.writer(file)
                writer.writerow([
                    "timestamp",
                    "price",
                    "volume",
                    "liquidity",
                    "change24h"
                ])
                writer.writerow([
                    1798800000,
                    1.25,
                    2000000,
                    1000000,
                    2.5
                ])

            test_source = source.replace(
                "ROOT = Path(__file__).resolve().parent",
                f"ROOT = Path({str(root)!r})",
                1
            )

            test_source += """

st.write(
    "CACHE_TEST_VALID",
    len(load_market(str(DATA), str(BASELINE)))
)

st.write(
    "CACHE_TEST_MISSING",
    len(load_market(
        str(DATA / "missing"),
        str(BASELINE)
    ))
)

st.write(
    "CACHE_TEST_RECHECK",
    len(load_market(str(DATA), str(BASELINE)))
)
"""

            app = AppTest.from_string(
                test_source,
                default_timeout=60
            ).run()

            self.assertEqual(
                len(app.exception),
                0,
                str(app.exception)
            )

            text = " ".join(
                str(item.value).replace("`", "")
                for item in app.markdown
            )

            self.assertIn(
                "CACHE_TEST_VALID 1",
                text
            )

            self.assertIn(
                "CACHE_TEST_MISSING 0",
                text
            )

            self.assertIn(
                "CACHE_TEST_RECHECK 1",
                text
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
