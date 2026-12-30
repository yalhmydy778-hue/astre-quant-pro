import tempfile
import unittest
from pathlib import Path

from alpha_data_collector import save_snapshot
from alpha_historical_data import load_historical_data


class TestAlphaDataCollector(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name) / 'data'

    def token(self, **changes):
        return dict(id='ALPHA_1', fetched_at=1000, price=2,
                    volume=2000000, liquidity=800000, change24h=3) | changes

    def test_valid(self):
        self.assertEqual(save_snapshot([self.token()], self.directory), 1)
        rows = load_historical_data(self.directory / 'ALPHA_1.csv')
        self.assertEqual(rows, [dict(timestamp=1000, price=2,
                                    volume=2000000, liquidity=800000, change24h=3)])

    def test_append(self):
        save_snapshot([self.token()], self.directory)
        self.assertEqual(save_snapshot([self.token(fetched_at=1060)], self.directory), 1)
        self.assertEqual(len(load_historical_data(self.directory / 'ALPHA_1.csv')), 2)

    def test_duplicate_and_old(self):
        save_snapshot([self.token()], self.directory)
        self.assertEqual(save_snapshot([self.token(), self.token(fetched_at=999)], self.directory), 0)
        self.assertEqual(len(load_historical_data(self.directory / 'ALPHA_1.csv')), 1)

    def test_invalid(self):
        tokens = [self.token(price=0), self.token(volume=-1),
                  self.token(liquidity=-1), self.token(price=float('nan')),
                  self.token(fetched_at=-1), self.token(change24h=float('inf')), {}]
        self.assertEqual(save_snapshot(tokens, self.directory), 0)
        self.assertEqual(list(self.directory.iterdir()), [])

    def test_separate_assets(self):
        self.assertEqual(save_snapshot([self.token(), self.token(id='ALPHA_2')], self.directory), 2)
        self.assertEqual(len(list(self.directory.glob('*.csv'))), 2)

    def test_unsafe_id(self):
        self.assertEqual(save_snapshot([self.token(id='../escape')], self.directory), 0)
        self.assertFalse((self.directory.parent / 'escape.csv').exists())

    def test_invalid_header(self):
        self.directory.mkdir()
        (self.directory / 'ALPHA_1.csv').write_text('wrong,header\n', encoding='utf-8')
        with self.assertRaises(ValueError):
            save_snapshot([self.token()], self.directory)


if __name__ == '__main__':
    unittest.main()
