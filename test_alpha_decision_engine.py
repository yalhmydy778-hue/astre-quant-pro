"""ASTRE QUANT PRO - Decision Engine Tests."""

import unittest

from alpha_decision_engine import (
    evaluate_entry,
    evaluate_exit,
    adaptive_stop,
)

from alpha_backtest_v5 import backtest


def make_history(prices):
    return [
        (i * 60, price, 2000000 + i * 10000)
        for i, price in enumerate(prices)
    ]


class TestDecisionEngine(unittest.TestCase):

    def test_warmup(self):
        result = evaluate_entry(
            make_history([100] * 5),
            liquidity=1000000,
            change24h=2,
        )
        self.assertEqual(result["decision"], "WAIT")

    def test_strong_uptrend(self):
        history = make_history([
            100 * (1.004 ** i)
            for i in range(12)
        ])

        result = evaluate_entry(
            history,
            liquidity=1000000,
            change24h=5,
        )

        self.assertEqual(result["decision"], "BUY")
        self.assertGreaterEqual(result["score"], 80)
        self.assertLessEqual(result["score"], 100)

    def test_downtrend(self):
        history = make_history([
            100 - i * 0.5
            for i in range(12)
        ])

        result = evaluate_entry(
            history,
            liquidity=1000000,
            change24h=-5,
        )

        self.assertEqual(result["decision"], "WAIT")

    def test_low_liquidity(self):
        history = make_history([
            100 + i * 0.5
            for i in range(12)
        ])

        result = evaluate_entry(
            history,
            liquidity=10000,
            change24h=5,
        )

        self.assertEqual(result["decision"], "WAIT")
        self.assertIn(
            "liquidity",
            result["failed_filters"],
        )

    def test_adaptive_stop(self):
        self.assertAlmostEqual(
            adaptive_stop(0.001), 0.008
        )
        self.assertAlmostEqual(
            adaptive_stop(0.006), 0.015
        )
        self.assertAlmostEqual(
            adaptive_stop(0.05), 0.025
        )

    def test_stop_loss(self):
        result = evaluate_exit(
            price=98,
            entry=100,
            peak_price=100,
            stop_loss=0.015,
            momentum=-0.01,
        )

        self.assertEqual(result["decision"], "SELL")
        self.assertEqual(
            result["reason"],
            "adaptive_stop_loss",
        )

    def test_trailing_profit(self):
        result = evaluate_exit(
            price=103,
            entry=100,
            peak_price=105,
            stop_loss=0.015,
            momentum=-0.005,
        )

        self.assertEqual(result["decision"], "SELL")
        self.assertEqual(
            result["reason"],
            "trailing_profit",
        )

    def test_trend_reversal(self):
        result = evaluate_exit(
            price=100,
            entry=100,
            peak_price=100.5,
            stop_loss=0.015,
            momentum=-0.003,
            trend_weak=True,
        )

        self.assertEqual(result["decision"], "SELL")
        self.assertEqual(
            result["reason"],
            "trend_reversal",
        )

    def test_hold_position(self):
        result = evaluate_exit(
            price=101,
            entry=100,
            peak_price=101,
            stop_loss=0.015,
            momentum=0.004,
        )

        self.assertEqual(result["decision"], "HOLD")

    def test_invalid_volatility(self):
        with self.assertRaises(ValueError):
            adaptive_stop(-0.01)

    def test_backtest_integration(self):

        prices = [
            100 * (1.004 ** i)
            for i in range(16)
        ]

        prices += [100, 99, 98]

        rows = [
            {
                "timestamp": i * 60,
                "price": price,
                "volume": 2000000 + i * 10000,
                "liquidity": 1000000,
                "change24h": 5,
            }
            for i, price in enumerate(prices)
        ]

        result = backtest(rows)

        self.assertFalse(result["live_trading"])

        self.assertGreaterEqual(
            result["closed_trades"], 1
        )

        self.assertLess(
            result["net_pnl"], 0
        )

        self.assertFalse(result["open_position"])

        self.assertEqual(
            result["diagnostics"]["buy_executed"],
            result["diagnostics"]["sell_executed"],
        )


if __name__ == "__main__":
    unittest.main()
