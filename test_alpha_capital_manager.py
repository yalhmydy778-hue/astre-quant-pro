"""ASTRE QUANT PRO - Capital Manager Safety Tests."""

import unittest

from alpha_capital_manager import (
    CapitalManager,
    RiskConfig,
    LIVE_TRADING,
)


class TestCapitalManager(unittest.TestCase):

    def setUp(self):

        self.manager = CapitalManager()

        self.base = {
            "equity": 10000,
            "cash": 10000,
            "entry_score": 90,
            "stop_loss": 0.015,
            "current_exposure": 0,
            "open_positions": 0,
            "daily_pnl": 0,
            "day_start_equity": 10000,
            "peak_equity": 10000,
            "data_fresh": True,
        }

    def calculate(self, **changes):

        settings = self.base.copy()
        settings.update(changes)

        return self.manager.calculate_position(
            **settings
        )

    def test_valid_position(self):

        result = self.calculate()

        self.assertTrue(result["approved"])
        self.assertEqual(result["decision"], "APPROVE")
        self.assertGreater(result["position_value"], 0)

    def test_position_limit(self):

        result = self.calculate()

        self.assertLessEqual(
            result["position_value"], 500
        )

    def test_risk_budget(self):

        result = self.calculate()

        self.assertLessEqual(
            result["estimated_loss"],
            result["risk_budget"] + 0.000001,
        )

    def test_stale_data(self):

        result = self.calculate(
            data_fresh=False
        )

        self.assertFalse(result["approved"])
        self.assertEqual(result["position_value"], 0)

        self.assertIn(
            "stale_market_data",
            result["reasons"],
        )

    def test_low_entry_score(self):

        result = self.calculate(
            entry_score=75
        )

        self.assertFalse(result["approved"])

        self.assertIn(
            "low_entry_score",
            result["reasons"],
        )

    def test_max_open_positions(self):

        result = self.calculate(
            open_positions=5
        )

        self.assertFalse(result["approved"])

        self.assertIn(
            "position_limit",
            result["reasons"],
        )

    def test_daily_loss_limit(self):

        result = self.calculate(
            daily_pnl=-150
        )

        self.assertFalse(result["approved"])

        self.assertIn(
            "daily_loss_limit",
            result["reasons"],
        )

    def test_drawdown_limit(self):

        result = self.calculate(
            equity=9500,
            cash=9500,
            peak_equity=10000,
        )

        self.assertFalse(result["approved"])

        self.assertIn(
            "drawdown_limit",
            result["reasons"],
        )

    def test_total_exposure_limit(self):

        result = self.calculate(
            cash=7500,
            current_exposure=2500,
        )

        self.assertFalse(result["approved"])

        self.assertIn(
            "exposure_limit",
            result["reasons"],
        )

    def test_remaining_exposure(self):

        result = self.calculate(
            cash=7600,
            current_exposure=2400,
        )

        self.assertTrue(result["approved"])

        self.assertLessEqual(
            result["position_value"], 100
        )

        self.assertLessEqual(
            result["projected_exposure_pct"], 25
        )

    def test_cash_reserve_limit(self):

        result = self.calculate(
            cash=2500
        )

        self.assertFalse(result["approved"])

        self.assertIn(
            "cash_reserve_limit",
            result["reasons"],
        )

    def test_cash_reserve_preserved(self):

        result = self.calculate(
            cash=2600
        )

        self.assertTrue(result["approved"])

        self.assertGreaterEqual(
            result["remaining_cash"], 2500
        )

    def test_minimum_order_value(self):

        result = self.calculate(
            cash=2505
        )

        self.assertFalse(result["approved"])

        self.assertIn(
            "minimum_order_value",
            result["reasons"],
        )

    def test_dynamic_score_sizing(self):

        low = self.calculate(
            entry_score=80,
            stop_loss=0.05,
        )

        high = self.calculate(
            entry_score=100,
            stop_loss=0.05,
        )

        self.assertGreater(
            high["position_value"],
            low["position_value"],
        )

    def test_wider_stop_reduces_size(self):

        narrow = self.calculate(
            stop_loss=0.01
        )

        wide = self.calculate(
            stop_loss=0.05
        )

        self.assertLess(
            wide["position_value"],
            narrow["position_value"],
        )

    def test_daily_loss_reduces_size(self):

        normal = self.calculate(
            stop_loss=0.05
        )

        reduced = self.calculate(
            stop_loss=0.05,
            daily_pnl=-100,
        )

        self.assertLess(
            reduced["position_value"],
            normal["position_value"],
        )

    def test_drawdown_reduces_size(self):

        normal = self.calculate(
            stop_loss=0.05
        )

        reduced = self.calculate(
            equity=9800,
            cash=9800,
            peak_equity=10000,
            stop_loss=0.05,
        )

        self.assertLess(
            reduced["position_value"],
            normal["position_value"],
        )

    def test_invalid_equity(self):

        with self.assertRaises(ValueError):

            self.calculate(equity=0)

    def test_invalid_stop_loss(self):

        with self.assertRaises(ValueError):

            self.calculate(stop_loss=0)

    def test_invalid_score(self):

        with self.assertRaises(ValueError):

            self.calculate(entry_score=101)

    def test_invalid_cash(self):

        with self.assertRaises(ValueError):

            self.calculate(cash=-100)

    def test_invalid_nan(self):

        with self.assertRaises(ValueError):

            self.calculate(
                equity=float("nan")
            )

    def test_invalid_configuration(self):

        with self.assertRaises(ValueError):

            RiskConfig(
                risk_per_trade=-0.01
            )

    def test_default_data_safety(self):

        result = self.manager.calculate_position(
            equity=10000,
            cash=10000,
            entry_score=90,
            stop_loss=0.015,
        )

        self.assertFalse(result["approved"])

        self.assertIn(
            "stale_market_data",
            result["reasons"],
        )

    def test_live_trading_disabled(self):

        result = self.calculate()

        self.assertFalse(LIVE_TRADING)
        self.assertFalse(result["live_trading"])
        self.assertEqual(result["mode"], "paper_only")


if __name__ == "__main__":

    unittest.main(verbosity=2)
