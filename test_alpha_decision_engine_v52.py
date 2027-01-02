"""ASTRE QUANT PRO - Decision Engine V5.2 Tests."""

import unittest
import math

from alpha_decision_engine_v52 import (
    evaluate_entry,
    evaluate_exit,
    adaptive_stop,
    MIN_HISTORY,
    WEIGHTS,
    VERSION,
    LIVE_TRADING,
)


class TestDecisionEngineV52(unittest.TestCase):

    def setUp(self):

        self.history = [
            (
                1700000000 + i * 60,
                100 * (1.003 ** i),
                2000000 * (1.003 ** i),
            )
            for i in range(12)
        ]

        self.entry_settings = {
            "history": self.history,
            "liquidity": 2000000,
            "change24h": 5,
            "market_strength": 0.75,
            "data_fresh": True,
        }

        self.exit_settings = {
            "price": 100,
            "entry": 100,
            "peak_price": 100,
            "stop_loss": 0.015,
            "momentum": 0.001,
            "trend_weak": False,
        }

    def entry(self, **changes):

        settings = self.entry_settings.copy()
        settings.update(changes)

        return evaluate_entry(**settings)

    def exit(self, **changes):

        settings = self.exit_settings.copy()
        settings.update(changes)

        return evaluate_exit(**settings)

    def test_version(self):

        self.assertEqual(VERSION, "5.2.0")

    def test_weights(self):

        self.assertEqual(sum(WEIGHTS.values()), 100)

    def test_valid_entry(self):

        result = self.entry()

        self.assertEqual(result["decision"], "BUY")
        self.assertGreaterEqual(result["score"], 80)

    def test_score_range(self):

        result = self.entry()

        self.assertGreaterEqual(result["score"], 0)
        self.assertLessEqual(result["score"], 100)

    def test_score_components(self):

        result = self.entry()

        self.assertAlmostEqual(
            result["score"],
            math.fsum(result["components"].values()),
            places=4,
        )

    def test_warmup(self):

        result = self.entry(
            history=self.history[:MIN_HISTORY - 1]
        )

        self.assertEqual(result["decision"], "WAIT")
        self.assertEqual(result["reason"], "warmup")

    def test_stale_data(self):

        result = self.entry(data_fresh=False)

        self.assertEqual(result["decision"], "WAIT")

        self.assertIn(
            "fresh_data",
            result["failed_filters"],
        )

    def test_missing_market(self):

        result = self.entry(market_strength=None)

        self.assertEqual(result["decision"], "WAIT")

        self.assertIn(
            "market_available",
            result["failed_filters"],
        )

    def test_weak_market(self):

        result = self.entry(market_strength=0.20)

        self.assertEqual(result["decision"], "WAIT")

        self.assertIn(
            "market_regime",
            result["failed_filters"],
        )

    def test_market_score(self):

        weak = self.entry(market_strength=0.50)
        strong = self.entry(market_strength=0.90)

        self.assertGreater(
            strong["score"],
            weak["score"],
        )

    def test_time_gap(self):

        history = [
            (
                t + (600 if i >= 6 else 0),
                p,
                v,
            )
            for i, (t, p, v)
            in enumerate(self.history)
        ]

        result = self.entry(history=history)

        self.assertEqual(result["decision"], "WAIT")

        self.assertIn(
            "continuous_data",
            result["failed_filters"],
        )

    def test_low_liquidity(self):

        result = self.entry(liquidity=100000)

        self.assertEqual(result["decision"], "WAIT")

        self.assertIn(
            "liquidity",
            result["failed_filters"],
        )

    def test_low_volume(self):

        history = [
            (t, p, 100000)
            for t, p, v in self.history
        ]

        result = self.entry(history=history)

        self.assertEqual(result["decision"], "WAIT")

        self.assertIn(
            "minimum_volume",
            result["failed_filters"],
        )

    def test_downtrend(self):

        history = [
            (t, 100 * (0.997 ** i), v)
            for i, (t, p, v)
            in enumerate(self.history)
        ]

        result = self.entry(history=history)

        self.assertEqual(result["decision"], "WAIT")

        self.assertIn(
            "uptrend",
            result["failed_filters"],
        )

    def test_flat_market(self):

        history = [
            (t, 100, v)
            for t, p, v in self.history
        ]

        result = self.entry(history=history)

        self.assertEqual(result["decision"], "WAIT")

        self.assertIn(
            "positive_momentum",
            result["failed_filters"],
        )

    def test_price_spike(self):

        history = self.history.copy()

        t, p, v = history[-1]

        history[-1] = (t, p * 1.05, v)

        result = self.entry(history=history)

        self.assertEqual(result["decision"], "WAIT")

        self.assertIn(
            "no_single_spike",
            result["failed_filters"],
        )

    def test_daily_change_limit(self):

        result = self.entry(change24h=40)

        self.assertEqual(result["decision"], "WAIT")

        self.assertIn(
            "daily_change",
            result["failed_filters"],
        )

    def test_trading_cost_filter(self):

        result = self.entry(
            fee=0.01,
            slip=0.005,
        )

        self.assertEqual(result["decision"], "WAIT")

        self.assertIn(
            "positive_momentum",
            result["failed_filters"],
        )

    def test_insufficient_score(self):

        result = self.entry(score_min=100)

        self.assertEqual(result["decision"], "WAIT")

        self.assertEqual(
            result["reason"],
            "insufficient_score",
        )

    def test_adaptive_stop_minimum(self):

        self.assertEqual(
            adaptive_stop(0),
            0.008,
        )

    def test_adaptive_stop_maximum(self):

        self.assertEqual(
            adaptive_stop(0.10),
            0.025,
        )

    def test_adaptive_stop_normal(self):

        self.assertAlmostEqual(
            adaptive_stop(0.006),
            0.015,
        )

    def test_hold_position(self):

        result = self.exit()

        self.assertEqual(result["decision"], "HOLD")

    def test_hard_stop(self):

        result = self.exit(price=98)

        self.assertEqual(result["decision"], "SELL")

        self.assertEqual(
            result["reason"],
            "adaptive_stop_loss",
        )

    def test_trailing_profit(self):

        result = self.exit(
            price=103,
            peak_price=105,
        )

        self.assertEqual(result["decision"], "SELL")

        self.assertEqual(
            result["reason"],
            "trailing_profit",
        )

    def test_profit_protection(self):

        result = self.exit(
            price=100.2,
            peak_price=101.2,
        )

        self.assertEqual(result["decision"], "SELL")

        self.assertEqual(
            result["reason"],
            "profit_protection",
        )

    def test_first_reversal_confirmation(self):

        result = self.exit(
            price=99.8,
            momentum=-0.002,
            trend_weak=True,
            weakness_count=0,
        )

        self.assertEqual(result["decision"], "HOLD")
        self.assertEqual(result["weakness_count"], 1)

    def test_second_reversal_confirmation(self):

        result = self.exit(
            price=99.7,
            momentum=-0.003,
            trend_weak=True,
            weakness_count=1,
        )

        self.assertEqual(result["decision"], "SELL")

        self.assertEqual(
            result["reason"],
            "confirmed_trend_reversal",
        )

    def test_reversal_reset(self):

        result = self.exit(
            weakness_count=1,
            trend_weak=False,
        )

        self.assertEqual(result["weakness_count"], 0)

    def test_stop_priority(self):

        result = self.exit(
            price=97,
            peak_price=105,
            momentum=-0.01,
            trend_weak=True,
            weakness_count=1,
        )

        self.assertEqual(
            result["reason"],
            "adaptive_stop_loss",
        )

    def test_invalid_market_strength(self):

        with self.assertRaises(ValueError):

            self.entry(market_strength=1.5)

    def test_invalid_price(self):

        history = self.history.copy()

        t, p, v = history[-1]

        history[-1] = (t, 0, v)

        with self.assertRaises(ValueError):

            self.entry(history=history)

    def test_duplicate_timestamp(self):

        history = self.history.copy()

        history[-1] = history[-2]

        with self.assertRaises(ValueError):

            self.entry(history=history)

    def test_invalid_volatility(self):

        with self.assertRaises(ValueError):

            adaptive_stop(-0.01)

    def test_invalid_exit_stop(self):

        with self.assertRaises(ValueError):

            self.exit(stop_loss=0)

    def test_invalid_nan(self):

        with self.assertRaises(ValueError):

            self.entry(liquidity=float("nan"))

    def test_live_trading_disabled(self):

        self.assertFalse(LIVE_TRADING)
        self.assertFalse(self.entry()["live_trading"])
        self.assertFalse(self.exit()["live_trading"])


if __name__ == "__main__":

    unittest.main(verbosity=2)
