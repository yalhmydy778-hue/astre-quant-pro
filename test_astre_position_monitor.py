"""ASTRE QUANT PRO - Position Monitor Tests."""

import json
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

from astre_position_monitor import monitor_positions
from alpha_out_of_sample import SETTINGS


class TestPositionMonitor(unittest.TestCase):

    def setUp(self):

        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name)
        self.baseline = self.root / "baseline.json"

        self.hashes = {
            "strategy.py": "test_hash"
        }

        self.config = {
            "strategy_hashes": self.hashes,
            "settings": dict(SETTINGS),
            "live_trading": False,
            "assets": ["ALPHA_1", "ALPHA_2"],
            "initial_capital": 10000,
            "cutoff_timestamp": 1000,
        }

        self.save_baseline()

        self.datasets = {
            "ALPHA_1": [
                {"timestamp": 900, "price": 1.0},
                {"timestamp": 1100, "price": 1.1},
                {"timestamp": 1200, "price": 1.2},
            ],
            "ALPHA_2": [
                {"timestamp": 1100, "price": 2.0},
                {"timestamp": 1200, "price": 2.1},
            ],
        }

        self.result = {
            "open_position": True,
            "net_pnl": 1.5,
            "realized_pnl": 0.5,
            "pending_signal": None,
        }

    def save_baseline(self):

        self.baseline.write_text(
            json.dumps(self.config),
            encoding="utf-8",
        )

    def run_monitor(self):

        with patch(
            "astre_position_monitor.fingerprint",
            return_value=self.hashes,
        ), patch(
            "astre_position_monitor.load_data",
            return_value=self.datasets,
        ), patch(
            "astre_position_monitor.backtest",
            return_value=self.result,
        ) as engine:

            report = monitor_positions(
                data_path=self.root,
                baseline_path=self.baseline,
            )

            return report, engine

    def test_paper_mode(self):

        report, _ = self.run_monitor()

        self.assertFalse(report["live_trading"])
        self.assertEqual(
            report["mode"],
            "paper_position_monitor",
        )

    def test_open_positions(self):

        report, _ = self.run_monitor()

        self.assertEqual(
            report["open_positions"], 2
        )

        self.assertEqual(
            len(report["positions"]), 2
        )

        self.assertEqual(
            report["positions"][0]["status"],
            "OPEN",
        )

    def test_unrealized_profit(self):

        report, _ = self.run_monitor()

        self.assertAlmostEqual(
            report["total_unrealized_pnl"],
            2.0,
        )

        self.assertAlmostEqual(
            report["positions"][0]["unrealized_pnl"],
            1.0,
        )

    def test_closed_positions(self):

        self.result["open_position"] = False

        report, _ = self.run_monitor()

        self.assertEqual(
            report["open_positions"], 0
        )

        self.assertEqual(
            report["positions"], []
        )

        self.assertEqual(
            report["total_unrealized_pnl"], 0
        )

    def test_missing_asset(self):

        del self.datasets["ALPHA_2"]

        report, _ = self.run_monitor()

        self.assertEqual(
            report["missing_assets"],
            ["ALPHA_2"],
        )

        self.assertEqual(
            report["assets_tested"], 1
        )

    def test_cutoff_and_allocation(self):

        _, engine = self.run_monitor()

        self.assertEqual(engine.call_count, 2)

        for call in engine.call_args_list:

            rows = call.args[0]

            self.assertTrue(
                all(
                    row["timestamp"] > 1000
                    for row in rows
                )
            )

            self.assertEqual(
                call.kwargs["capital"], 5000
            )

            for key, value in SETTINGS.items():

                self.assertEqual(
                    call.kwargs[key], value
                )

    def test_strategy_integrity(self):

        self.config["strategy_hashes"] = {}
        self.save_baseline()

        with self.assertRaisesRegex(
            ValueError,
            "Frozen strategy has changed",
        ):
            self.run_monitor()

    def test_settings_integrity(self):

        self.config["settings"]["score_min"] = 10
        self.save_baseline()

        with self.assertRaisesRegex(
            ValueError,
            "Frozen settings have changed",
        ):
            self.run_monitor()

    def test_live_mode_rejected(self):

        self.config["live_trading"] = True
        self.save_baseline()

        with self.assertRaisesRegex(
            ValueError,
            "Unsafe baseline mode",
        ):
            self.run_monitor()

    def test_unknown_position_details(self):

        report, _ = self.run_monitor()

        self.assertFalse(
            report["position_details_complete"]
        )

        for position in report["positions"]:

            self.assertIsNone(
                position["entry_price"]
            )

            self.assertIsNone(
                position["quantity"]
            )

            self.assertIsNone(
                position["position_value"]
            )


if __name__ == "__main__":

    unittest.main(verbosity=2)
