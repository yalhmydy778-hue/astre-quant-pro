import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from alpha_multi_backtest import multi_backtest


class TestAlphaMultiBacktest(unittest.TestCase):
    def test_empty_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                multi_backtest(directory)

    def test_invalid_parameters(self):
        for kwargs in ({'capital': 0}, {'capital': float('nan')}, {'fee': -1}, {'slip': 1}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                multi_backtest('.', **kwargs)

    def test_aggregation(self):
        with tempfile.TemporaryDirectory() as directory:
            for name in ('B.csv', 'A.csv'):
                Path(directory, name).touch()
            rows = [1, 2, 3]
            results = [dict(final_equity=5100, closed_trades=2, realized_pnl=100, win_rate_pct=50, max_drawdown_pct=2), dict(final_equity=4800, closed_trades=1, realized_pnl=-200, win_rate_pct=0, max_drawdown_pct=4)]
            with patch('alpha_multi_backtest.load_historical_data', return_value=rows), patch('alpha_multi_backtest.backtest', side_effect=results) as engine:
                report = multi_backtest(directory)
            self.assertEqual(engine.call_count, 2)
            for call in engine.call_args_list:
                self.assertEqual(call.kwargs, dict(capital=5000, fee=0.001, slip=0.0005))
            self.assertEqual(report['assets'], 2)
            self.assertEqual(report['final_equity'], 9900)
            self.assertEqual(report['net_pnl'], -100)
            self.assertAlmostEqual(report['return_pct'], -1)
            self.assertEqual(report['realized_pnl'], -100)
            self.assertEqual(report['closed_trades'], 3)
            self.assertAlmostEqual(report['weighted_win_rate_pct'], 100/3)
            self.assertEqual(report['worst_asset_drawdown_pct'], 4)
            self.assertEqual([r['asset'] for r in report['results']], ['A', 'B'])

    def test_no_trades(self):
        with tempfile.TemporaryDirectory() as directory:
            Path(directory, 'A.csv').touch()
            result = dict(final_equity=10000, closed_trades=0, realized_pnl=0, win_rate_pct=0, max_drawdown_pct=0)
            with patch('alpha_multi_backtest.load_historical_data', return_value=[]), patch('alpha_multi_backtest.backtest', return_value=result):
                report = multi_backtest(directory)
            self.assertIsNone(report['weighted_win_rate_pct'])


if __name__ == '__main__':
    unittest.main()
