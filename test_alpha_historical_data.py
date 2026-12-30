import tempfile
import unittest
from pathlib import Path
from alpha_historical_data import load_historical_data


class TestAlphaHistoricalData(unittest.TestCase):
    def load(self, body, header='timestamp,price,volume,liquidity,change24h'):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'market.csv'
            path.write_text(header + '\n' + body, encoding='utf-8')
            return load_historical_data(path)

    def test_valid(self):
        rows = self.load('100,10,2000000,600000,5\n160,11,2100000,600000,6\n')
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1]['price'], 11.0)

    def test_missing_columns(self):
        with self.assertRaises(ValueError):
            self.load('100,10\n', 'timestamp,price')

    def test_empty(self):
        with self.assertRaises(ValueError):
            self.load('')

    def test_invalid_values(self):
        for row in ('100,0,2000000,600000,5',
                    '100,nan,2000000,600000,5',
                    '100,10,-1,600000,5',
                    '100,10,2000000,-1,5',
                    '100,10,2000000,600000,inf',
                    '-1,10,2000000,600000,5'):
            with self.subTest(row=row), self.assertRaises(ValueError):
                self.load(row + '\n')

    def test_unordered(self):
        with self.assertRaises(ValueError):
            self.load('160,10,2000000,600000,5\n100,11,2000000,600000,5\n')

    def test_duplicate_timestamp(self):
        with self.assertRaises(ValueError):
            self.load('100,10,2000000,600000,5\n100,11,2000000,600000,5\n')


if __name__ == '__main__':
    unittest.main(verbosity=2)
