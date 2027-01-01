"""ASTRE QUANT PRO - Signal Center Tests."""

import csv
import json
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

from astre_signal_center import (
    analyze_asset,
    load_baseline,
    load_rows,
    scan_signals,
)


class TestSignalCenter(unittest.TestCase):

    def setUp(self):

        self.now = 1800000000

        self.settings = {
            "score_min": 80,
            "confirmations_required": 2,
            "window_seconds": 1800,
            "max_gap_seconds": 300,
        }

        self.rows = [
            (
                self.now - (11 - i) * 60,
                1.0 + i * 0.005,
                2000000 + i * 10000,
                1000000,
                5.0,
            )
            for i in range(12)
        ]

    def analyze(self, rows):

        return analyze_asset(
            "ALPHA_1",
            rows,
            self.settings,
            now=self.now,
        )

    def test_no_data(self):

        result = self.analyze([])

        self.assertEqual(
            result["decision"], "WAIT"
        )

        self.assertEqual(
            result["reason"], "no_data"
        )

    def test_warmup(self):

        result = self.analyze(self.rows[-4:])

        self.assertEqual(
            result["reason"], "warmup"
        )

        self.assertEqual(
            result["decision"], "WAIT"
        )

    def test_stale_data(self):

        rows = [
            (t - 3600, p, v, liq, change)
            for t, p, v, liq, change
            in self.rows
        ]

        result = self.analyze(rows)

        self.assertEqual(
            result["reason"], "stale_data"
        )

    def test_future_data(self):

        rows = [
            (t + 3600, p, v, liq, change)
            for t, p, v, liq, change
            in self.rows
        ]

        result = self.analyze(rows)

        self.assertEqual(
            result["reason"], "future_data"
        )

    def test_time_gap(self):

        rows = [
            (t - 600, p, v, liq, change)
            for t, p, v, liq, change
            in self.rows[:-1]
        ]

        rows.append(self.rows[-1])

        result = self.analyze(rows)

        self.assertEqual(
            result["history_size"], 1
        )

        self.assertEqual(
            result["confirmations"], 0
        )

        self.assertEqual(
            result["reason"], "warmup"
        )

    @patch(
        "astre_signal_center.evaluate_entry"
    )
    def test_buy_candidate(self, engine):

        engine.return_value = {
            "decision": "BUY",
            "score": 95.0,
            "reason": "qualified_entry",
            "failed_filters": [],
            "components": {},
        }

        result = self.analyze(self.rows)

        self.assertEqual(
            result["decision"],
            "BUY_CANDIDATE"
        )

        self.assertEqual(
            result["confirmations"], 2
        )

        self.assertFalse(
            result["execution_allowed"]
        )

    @patch(
        "astre_signal_center.evaluate_entry"
    )
    def test_confirmation_wait(self, engine):

        def decision(history, **kwargs):

            if len(history) == 12:

                return {
                    "decision": "BUY",
                    "score": 90.0,
                    "reason": "qualified_entry",
                }

            return {
                "decision": "WAIT",
                "score": 50.0,
                "reason": "insufficient_score",
            }

        engine.side_effect = decision

        result = self.analyze(self.rows)

        self.assertEqual(
            result["decision"], "WAIT"
        )

        self.assertEqual(
            result["reason"],
            "confirmation_wait"
        )

        self.assertEqual(
            result["confirmations"], 1
        )

    @patch(
        "astre_signal_center.evaluate_entry"
    )
    def test_insufficient_score(self, engine):

        engine.return_value = {
            "decision": "WAIT",
            "score": 65.0,
            "reason": "insufficient_score",
        }

        result = self.analyze(self.rows)

        self.assertEqual(
            result["decision"], "WAIT"
        )

        self.assertEqual(
            result["score"], 65.0
        )

        self.assertEqual(
            result["confirmations"], 0
        )

    def test_real_engine_low_liquidity(self):

        rows = [
            (t, p, v, 1000, change)
            for t, p, v, liq, change
            in self.rows
        ]

        result = self.analyze(rows)

        self.assertEqual(
            result["decision"], "WAIT"
        )

        self.assertIn(
            "liquidity",
            result["failed_filters"]
        )

    def test_live_trading_disabled(self):

        result = self.analyze(self.rows)

        self.assertFalse(
            result["live_trading"]
        )

        self.assertFalse(
            result["execution_allowed"]
        )

    def test_invalid_baseline(self):

        with tempfile.TemporaryDirectory() as d:

            path = Path(d) / "baseline.json"

            path.write_text(
                json.dumps({
                    "strategy": "v51_intelligent",
                    "live_trading": True,
                    "assets": ["ALPHA_1"],
                }),
                encoding="utf-8",
            )

            with self.assertRaises(ValueError):
                load_baseline(path)

    def test_duplicate_timestamp(self):

        with tempfile.TemporaryDirectory() as d:

            path = Path(d) / "ALPHA_1.csv"

            with path.open(
                "w", newline="", encoding="utf-8"
            ) as f:

                writer = csv.writer(f)

                writer.writerow([
                    "timestamp",
                    "price",
                    "volume",
                    "liquidity",
                    "change24h",
                ])

                writer.writerow(self.rows[0])
                writer.writerow(self.rows[0])

            with self.assertRaises(ValueError):
                load_rows(path, 0)

    def test_scan_missing_assets(self):

        with tempfile.TemporaryDirectory() as d:

            root = Path(d)

            baseline = root / "baseline.json"

            baseline.write_text(
                json.dumps({
                    "strategy": "v51_intelligent",
                    "live_trading": False,
                    "assets": [
                        "ALPHA_1",
                        "ALPHA_2",
                    ],
                    "settings": self.settings,
                    "cutoff_timestamp": 0,
                }),
                encoding="utf-8",
            )

            result = scan_signals(
                data_path=root,
                baseline_path=baseline,
                now=self.now,
            )

            self.assertEqual(
                result["assets_total"], 2
            )

            self.assertEqual(
                result["buy_candidates"], 0
            )

            self.assertEqual(
                result["waiting"], 2
            )

            self.assertFalse(
                result["live_trading"]
            )

            self.assertFalse(
                result["execution_allowed"]
            )

            for signal in result["signals"]:

                self.assertEqual(
                    signal["reason"],
                    "data_unavailable"
                )


if __name__ == "__main__":
    unittest.main()
