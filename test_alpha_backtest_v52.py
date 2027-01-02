"""ASTRE QUANT PRO - V5.2 Portfolio Integration Tests."""

import csv
import json
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

from alpha_backtest_v52 import (
    backtest,
    load_rows,
    LIVE_TRADING,
    VERSION,
)


class TestPortfolioV52(unittest.TestCase):

    def setUp(self):

        self.temp = tempfile.TemporaryDirectory()
        self.directory = Path(self.temp.name)

    def tearDown(self):

        self.temp.cleanup()

    def write_asset(
        self,
        name="ALPHA_1",
        prices=None,
        timestamps=None,
        volume=2000000,
        liquidity=1000000,
    ):

        if prices is None:
            prices = [100.0] * 20

        if timestamps is None:
            timestamps = [
                1700000000 + i * 60
                for i in range(len(prices))
            ]

        path = self.directory / f"{name}.csv"

        with path.open(
            "w",
            newline="",
            encoding="utf-8",
        ) as file:

            writer = csv.writer(file)

            writer.writerow([
                "timestamp",
                "price",
                "volume",
                "liquidity",
                "change24h",
            ])

            for t, p in zip(timestamps, prices):

                writer.writerow([
                    t,
                    p,
                    volume,
                    liquidity,
                    2.0,
                ])

        return path

    def buy_signal(self, *args, **kwargs):

        return {
            "decision": "BUY",
            "reason": "qualified_entry",
            "score": 95.0,
            "stop_loss": 0.015,
            "failed_filters": [],
        }

    def test_version(self):

        self.assertEqual(VERSION, "5.2.0")

    def test_live_trading_disabled(self):

        self.assertIs(LIVE_TRADING, False)

    def test_empty_directory(self):

        with self.assertRaises(ValueError):
            backtest(self.directory)

    def test_valid_csv(self):

        path = self.write_asset()

        rows = list(load_rows(path))

        self.assertEqual(len(rows), 20)

    def test_invalid_price(self):

        path = self.write_asset(
            prices=[100, 0, 101]
        )

        with self.assertRaises(ValueError):
            list(load_rows(path))

    def test_nan_price(self):

        path = self.write_asset(
            prices=[100, float("nan")]
        )

        with self.assertRaises(ValueError):
            list(load_rows(path))

    def test_duplicate_timestamp(self):

        path = self.write_asset(
            prices=[100, 101],
            timestamps=[1000, 1000],
        )

        with self.assertRaises(ValueError):
            list(load_rows(path))

    def test_reverse_timestamp(self):

        path = self.write_asset(
            prices=[100, 101],
            timestamps=[1000, 900],
        )

        with self.assertRaises(ValueError):
            list(load_rows(path))

    def test_negative_volume(self):

        path = self.write_asset(volume=-1)

        with self.assertRaises(ValueError):
            list(load_rows(path))

    def test_invalid_capital(self):

        self.write_asset()

        with self.assertRaises(ValueError):
            backtest(
                self.directory,
                capital=0,
            )

    def test_invalid_fee(self):

        self.write_asset()

        with self.assertRaises(ValueError):
            backtest(
                self.directory,
                fee=-0.01,
            )

    def test_invalid_gap(self):

        self.write_asset()

        with self.assertRaises(ValueError):
            backtest(
                self.directory,
                max_gap_seconds=0,
            )

    def test_invalid_confirmations(self):

        self.write_asset()

        with self.assertRaises(ValueError):
            backtest(
                self.directory,
                confirmations_required=0,
            )

    def test_invalid_cooldown(self):

        self.write_asset()

        with self.assertRaises(ValueError):
            backtest(
                self.directory,
                cooldown_seconds=-1,
            )

    def test_flat_market_no_trades(self):

        self.write_asset()

        report = backtest(self.directory)

        self.assertEqual(
            report["closed_trades"], 0
        )

        self.assertEqual(
            report["open_positions"], 0
        )

        self.assertAlmostEqual(
            report["final_equity"], 10000
        )

    def test_multiple_assets(self):

        for i in range(5):

            self.write_asset(
                name=f"ALPHA_{i}"
            )

        report = backtest(self.directory)

        self.assertEqual(
            report["assets_tested"], 5
        )

        self.assertEqual(
            report["samples"], 100
        )

    def test_shared_capital(self):

        self.write_asset("ALPHA_1")
        self.write_asset("ALPHA_2")

        report = backtest(
            self.directory,
            capital=10000,
        )

        self.assertEqual(
            report["initial_capital"], 10000
        )

        self.assertEqual(
            report["cash"], 10000
        )

    def test_gap_detection(self):

        self.write_asset(
            prices=[100] * 4,
            timestamps=[
                1000,
                1060,
                2000,
                2060,
            ],
        )

        report = backtest(self.directory)

        self.assertEqual(
            report["diagnostics"]["time_gaps"],
            1,
        )

    def test_warmup(self):

        self.write_asset(
            prices=[100] * 5
        )

        report = backtest(self.directory)

        self.assertEqual(
            report["diagnostics"]["warmup"],
            5,
        )

    def test_paper_safety(self):

        self.write_asset()

        report = backtest(self.directory)

        self.assertIs(
            report["live_trading"], False
        )

        self.assertIs(
            report["live_trading_approved"],
            False,
        )

        self.assertIs(
            report["out_of_sample_validated"],
            False,
        )

    def test_json_serialization(self):

        self.write_asset()

        report = backtest(self.directory)

        encoded = json.dumps(
            report,
            allow_nan=False,
        )

        self.assertTrue(encoded)

    def test_equity_curve(self):

        self.write_asset()

        report = backtest(self.directory)

        self.assertGreater(
            len(report["equity_curve"]),
            0,
        )

    def test_no_trade_statistics(self):

        self.write_asset()

        report = backtest(self.directory)

        self.assertIsNone(
            report["profit_factor"]
        )

        self.assertIsNone(
            report["expectancy"]
        )

        self.assertIsNone(
            report["win_rate_pct"]
        )

    def test_next_sample_execution(self):

        self.write_asset(
            prices=[100] * 9
        )

        with patch(
            "alpha_backtest_v52.evaluate_entry",
            side_effect=self.buy_signal,
        ):

            report = backtest(
                self.directory,
                confirmations_required=2,
            )

        self.assertEqual(
            report["open_positions"], 0
        )

        self.assertEqual(
            report["pending_orders"], 1
        )

    def test_buy_execution(self):

        self.write_asset(
            prices=[100] * 10
        )

        with patch(
            "alpha_backtest_v52.evaluate_entry",
            side_effect=self.buy_signal,
        ):

            report = backtest(
                self.directory
            )

        self.assertEqual(
            report["open_positions"], 1
        )

        self.assertEqual(
            report["diagnostics"]["buy_executed"],
            1,
        )

        self.assertLess(
            report["cash"], 10000
        )

    def test_position_size_limit(self):

        self.write_asset()

        with patch(
            "alpha_backtest_v52.evaluate_entry",
            side_effect=self.buy_signal,
        ):

            report = backtest(self.directory)

        position = report["positions"]["ALPHA_1"]

        self.assertLessEqual(
            position["cost"], 500
        )

    def test_max_open_positions(self):

        for i in range(8):

            self.write_asset(
                name=f"ALPHA_{i}"
            )

        with patch(
            "alpha_backtest_v52.evaluate_entry",
            side_effect=self.buy_signal,
        ):

            report = backtest(self.directory)

        self.assertLessEqual(
            report["open_positions"], 5
        )

        self.assertGreater(
            report["open_positions"], 0
        )

    def test_cash_reserve(self):

        for i in range(8):

            self.write_asset(
                name=f"ALPHA_{i}"
            )

        with patch(
            "alpha_backtest_v52.evaluate_entry",
            side_effect=self.buy_signal,
        ):

            report = backtest(self.directory)

        self.assertGreaterEqual(
            report["cash"], 2500
        )

    def test_gap_cancels_buy(self):

        timestamps = [
            1000 + i * 60
            for i in range(9)
        ] + [2500]

        self.write_asset(
            prices=[100] * 10,
            timestamps=timestamps,
        )

        with patch(
            "alpha_backtest_v52.evaluate_entry",
            side_effect=self.buy_signal,
        ):

            report = backtest(self.directory)

        self.assertEqual(
            report["open_positions"], 0
        )

        self.assertEqual(
            report["diagnostics"]["cancelled_buys"],
            1,
        )

    def test_price_jump_cancels_buy(self):

        self.write_asset(
            prices=[100] * 9 + [102]
        )

        with patch(
            "alpha_backtest_v52.evaluate_entry",
            side_effect=self.buy_signal,
        ):

            report = backtest(self.directory)

        self.assertEqual(
            report["open_positions"], 0
        )

        self.assertEqual(
            report["diagnostics"]["cancelled_buys"],
            1,
        )

    def test_trading_costs(self):

        self.write_asset(
            prices=[100] * 10
        )

        with patch(
            "alpha_backtest_v52.evaluate_entry",
            side_effect=self.buy_signal,
        ):

            report = backtest(self.directory)

        self.assertLess(
            report["final_equity"], 10000
        )

        self.assertLess(
            report["unrealized_pnl"], 0
        )

    def test_stop_loss_execution(self):

        self.write_asset(
            prices=[100] * 10 + [97, 96]
        )

        with patch(
            "alpha_backtest_v52.evaluate_entry",
            side_effect=self.buy_signal,
        ):

            report = backtest(self.directory)

        self.assertEqual(
            report["closed_trades"], 1
        )

        self.assertEqual(
            report["losing_trades"], 1
        )

        self.assertLess(
            report["realized_pnl"], 0
        )

        self.assertEqual(
            report["open_positions"], 0
        )

    def test_profit_protection(self):

        self.write_asset(
            prices=[100] * 10
            + [103, 101, 101]
        )

        with patch(
            "alpha_backtest_v52.evaluate_entry",
            side_effect=self.buy_signal,
        ):

            report = backtest(self.directory)

        self.assertEqual(
            report["closed_trades"], 1
        )

        self.assertEqual(
            report["winning_trades"], 1
        )

        self.assertGreater(
            report["realized_pnl"], 0
        )

    def test_portfolio_accounting(self):

        self.write_asset(
            prices=[100] * 10 + [97, 96]
        )

        with patch(
            "alpha_backtest_v52.evaluate_entry",
            side_effect=self.buy_signal,
        ):

            report = backtest(self.directory)

        self.assertAlmostEqual(
            report["net_pnl"],
            report["realized_pnl"]
            + report["unrealized_pnl"],
            places=8,
        )

        self.assertAlmostEqual(
            report["final_equity"],
            report["cash"],
            places=8,
        )

    def test_drawdown_tracking(self):

        self.write_asset(
            prices=[100] * 10 + [97, 96]
        )

        with patch(
            "alpha_backtest_v52.evaluate_entry",
            side_effect=self.buy_signal,
        ):

            report = backtest(self.directory)

        self.assertGreater(
            report["max_drawdown_pct"], 0
        )

    def test_loss_cooldown(self):

        self.write_asset(
            prices=[100] * 10
            + [97, 96, 96, 96, 96]
        )

        with patch(
            "alpha_backtest_v52.evaluate_entry",
            side_effect=self.buy_signal,
        ):

            report = backtest(self.directory)

        self.assertGreater(
            report["diagnostics"].get(
                "cooldown_wait", 0
            ),
            0,
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)
