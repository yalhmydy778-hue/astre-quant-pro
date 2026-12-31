"""ASTRE QUANT PRO - V5.1 Integration Tests."""

import math
import unittest

from alpha_backtest_v51 import backtest
from alpha_decision_engine_v51 import (
    evaluate_entry,
    evaluate_exit,
    adaptive_stop,
)


def make_rows(count=40, gap_at=None):

    rows = []
    timestamp = 1700000000

    for i in range(count):

        if i == gap_at:
            timestamp += 1200

        rows.append({
            "timestamp": timestamp,
            "price": 100.0,
            "volume": 5000000.0,
            "liquidity": 2000000.0,
            "change24h": 2.0,
        })

        timestamp += 60

    return rows


class TestASTREV51(unittest.TestCase):

    def test_01_warmup(self):

        result = evaluate_entry(
            history=[(0, 100, 5000000)],
            liquidity=2000000,
            change24h=2,
        )

        self.assertEqual(
            result["decision"], "WAIT"
        )

    def test_02_flat_market(self):

        history = [
            (i * 60, 100, 5000000)
            for i in range(20)
        ]

        result = evaluate_entry(
            history=history,
            liquidity=2000000,
            change24h=2,
        )

        self.assertEqual(
            result["decision"], "WAIT"
        )

    def test_03_low_liquidity(self):

        history = [
            (
                i * 60,
                100 + i * 0.2,
                5000000 + i * 10000,
            )
            for i in range(20)
        ]

        result = evaluate_entry(
            history=history,
            liquidity=100,
            change24h=2,
        )

        self.assertEqual(
            result["decision"], "WAIT"
        )

    def test_04_adaptive_stop(self):

        for volatility in (
            0.0, 0.001, 0.005, 0.02
        ):

            stop = adaptive_stop(volatility)

            self.assertTrue(
                math.isfinite(stop)
            )

            self.assertGreater(stop, 0)
            self.assertLess(stop, 1)

    def test_05_stop_loss(self):

        result = evaluate_exit(
            price=95,
            entry=100,
            peak_price=100,
            stop_loss=0.015,
            momentum=-0.02,
        )

        self.assertEqual(
            result["decision"], "SELL"
        )

    def test_06_trailing_profit(self):

        result = evaluate_exit(
            price=102,
            entry=100,
            peak_price=105,
            stop_loss=0.015,
            momentum=-0.01,
        )

        self.assertEqual(
            result["decision"], "SELL"
        )

    def test_07_capital_preservation(self):

        result = backtest(
            make_rows(),
            capital=10000,
        )

        self.assertEqual(
            result["closed_trades"], 0
        )

        self.assertAlmostEqual(
            result["final_equity"],
            10000,
            places=4,
        )

    def test_08_time_gap(self):

        result = backtest(
            make_rows(gap_at=20),
            capital=10000,
        )

        self.assertGreaterEqual(
            result["diagnostics"]["time_gaps"],
            1,
        )

    def test_09_invalid_price(self):

        rows = make_rows()
        rows[5]["price"] = -1

        with self.assertRaises(ValueError):
            backtest(rows)

    def test_10_duplicate_timestamp(self):

        rows = make_rows()

        rows[5]["timestamp"] = (
            rows[4]["timestamp"]
        )

        with self.assertRaises(ValueError):
            backtest(rows)

    def test_11_live_trading_disabled(self):

        result = backtest(make_rows())

        self.assertFalse(
            result["live_trading"]
        )

    def test_12_valid_equity(self):

        result = backtest(make_rows())

        self.assertTrue(
            math.isfinite(
                result["final_equity"]
            )
        )

        self.assertGreaterEqual(
            result["final_equity"], 0
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)
