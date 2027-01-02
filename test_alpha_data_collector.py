"""ASTRE Data Collector V4 - Automated Tests."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from alpha_data_collector import (
    save_snapshot,
    load_frozen_assets,
    read_last_timestamp
)

from alpha_historical_data import load_historical_data


class TestAlphaDataCollector(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.directory = Path(self.temp.name) / "data"
        self.baseline = Path(self.temp.name) / "baseline.json"

    def token(self, **changes):
        return dict(
            id="ALPHA_1",
            fetched_at=1000,
            price=2,
            volume=2000000,
            liquidity=800000,
            change24h=3
        ) | changes

    def write_baseline(self, **changes):
        data = {
            "strategy": "v51_intelligent",
            "assets": [
                f"ALPHA_{i}" for i in range(1, 42)
            ],
            "live_trading": False
        }

        data.update(changes)

        self.baseline.write_text(
            json.dumps(data),
            encoding="utf-8"
        )

    def test_valid(self):
        self.assertEqual(
            save_snapshot([self.token()], self.directory),
            1
        )

        rows = load_historical_data(
            self.directory / "ALPHA_1.csv"
        )

        self.assertEqual(rows, [
            dict(
                timestamp=1000,
                price=2,
                volume=2000000,
                liquidity=800000,
                change24h=3
            )
        ])

    def test_append(self):
        save_snapshot([self.token()], self.directory)

        self.assertEqual(
            save_snapshot(
                [self.token(fetched_at=1060)],
                self.directory
            ),
            1
        )

        self.assertEqual(
            len(load_historical_data(
                self.directory / "ALPHA_1.csv"
            )),
            2
        )

    def test_duplicate_and_old(self):
        save_snapshot([self.token()], self.directory)

        self.assertEqual(
            save_snapshot([
                self.token(),
                self.token(fetched_at=999)
            ], self.directory),
            0
        )

        self.assertEqual(
            len(load_historical_data(
                self.directory / "ALPHA_1.csv"
            )),
            1
        )

    def test_invalid(self):
        tokens = [
            self.token(price=0),
            self.token(volume=-1),
            self.token(liquidity=-1),
            self.token(price=float("nan")),
            self.token(fetched_at=-1),
            self.token(change24h=float("inf")),
            {}
        ]

        self.assertEqual(
            save_snapshot(tokens, self.directory),
            0
        )

        self.assertEqual(
            list(self.directory.iterdir()),
            []
        )

    def test_separate_assets(self):
        self.assertEqual(
            save_snapshot([
                self.token(),
                self.token(id="ALPHA_2")
            ], self.directory),
            2
        )

        self.assertEqual(
            len(list(self.directory.glob("*.csv"))),
            2
        )

    def test_unsafe_id(self):
        self.assertEqual(
            save_snapshot([
                self.token(id="../escape")
            ], self.directory),
            0
        )

        self.assertFalse(
            (self.directory.parent / "escape.csv").exists()
        )

    def test_invalid_header(self):
        self.directory.mkdir()

        path = self.directory / "ALPHA_1.csv"

        path.write_text(
            "wrong,header\n",
            encoding="utf-8"
        )

        with self.assertRaises(ValueError):
            save_snapshot([self.token()], self.directory)

    def test_frozen_41_assets(self):
        self.write_baseline()

        assets = load_frozen_assets(self.baseline)

        expected = {
            f"ALPHA_{i}" for i in range(1, 42)
        }

        self.assertEqual(len(assets), 41)
        self.assertEqual(assets, expected)

    def test_persistent_assets(self):
        self.write_baseline()

        first = load_frozen_assets(self.baseline)
        second = load_frozen_assets(self.baseline)

        self.assertEqual(first, second)

    def test_missing_baseline(self):
        with self.assertRaises(RuntimeError):
            load_frozen_assets(self.baseline)

    def test_empty_assets(self):
        self.write_baseline(assets=[])

        with self.assertRaises(ValueError):
            load_frozen_assets(self.baseline)

    def test_duplicate_assets(self):
        self.write_baseline(
            assets=["ALPHA_1", "ALPHA_1"]
        )

        with self.assertRaises(ValueError):
            load_frozen_assets(self.baseline)

    def test_unsafe_frozen_asset(self):
        self.write_baseline(
            assets=["ALPHA_1", "../escape"]
        )

        with self.assertRaises(ValueError):
            load_frozen_assets(self.baseline)

    def test_invalid_strategy(self):
        self.write_baseline(strategy="unknown")

        with self.assertRaises(ValueError):
            load_frozen_assets(self.baseline)

    def test_live_trading_rejected(self):
        self.write_baseline(live_trading=True)

        with self.assertRaises(ValueError):
            load_frozen_assets(self.baseline)

    # ASTRE V4 TESTS

    def test_read_missing_timestamp(self):
        self.assertIsNone(
            read_last_timestamp(
                self.directory / "ALPHA_1.csv"
            )
        )

    def test_read_last_timestamp(self):
        save_snapshot([
            self.token(),
            self.token(fetched_at=1060)
        ], self.directory)

        self.assertEqual(
            read_last_timestamp(
                self.directory / "ALPHA_1.csv"
            ),
            1060
        )

    def test_timestamp_cache(self):
        cache = {}

        save_snapshot(
            [self.token()],
            self.directory,
            cache
        )

        path = (
            self.directory / "ALPHA_1.csv"
        ).resolve()

        self.assertEqual(cache[path], 1000)

        save_snapshot(
            [self.token(fetched_at=1060)],
            self.directory,
            cache
        )

        self.assertEqual(cache[path], 1060)

    def test_cache_avoids_repeated_reads(self):
        cache = {}

        with patch(
            "alpha_data_collector.read_last_timestamp",
            wraps=read_last_timestamp
        ) as reader:

            save_snapshot(
                [self.token()],
                self.directory,
                cache
            )

            save_snapshot(
                [self.token(fetched_at=1060)],
                self.directory,
                cache
            )

            self.assertEqual(reader.call_count, 1)

    def test_cache_duplicate_protection(self):
        cache = {}
        diagnostics = {}

        save_snapshot(
            [self.token()],
            self.directory,
            cache,
            diagnostics
        )

        count = save_snapshot(
            [
                self.token(),
                self.token(fetched_at=900)
            ],
            self.directory,
            cache,
            diagnostics
        )

        self.assertEqual(count, 0)

        self.assertEqual(
            diagnostics["duplicate_or_old"],
            2
        )

    def test_invalid_diagnostics(self):
        diagnostics = {}

        count = save_snapshot(
            [
                self.token(price=0),
                self.token(volume=-1),
                self.token(price=float("nan"))
            ],
            self.directory,
            diagnostics=diagnostics
        )

        self.assertEqual(count, 0)

        self.assertEqual(
            diagnostics["invalid_rows"],
            3
        )

    def test_gap_detection(self):
        cache = {}
        diagnostics = {}

        save_snapshot(
            [self.token()],
            self.directory,
            cache,
            diagnostics
        )

        save_snapshot(
            [self.token(fetched_at=1600)],
            self.directory,
            cache,
            diagnostics
        )

        self.assertEqual(
            diagnostics["gaps_over_300"],
            1
        )

        self.assertEqual(
            diagnostics["max_gap_seconds"],
            600
        )

    def test_normal_gap(self):
        diagnostics = {}

        save_snapshot(
            [
                self.token(),
                self.token(fetched_at=1060)
            ],
            self.directory,
            diagnostics=diagnostics
        )

        self.assertEqual(
            diagnostics.get("gaps_over_300", 0),
            0
        )

        self.assertEqual(
            diagnostics["max_gap_seconds"],
            60
        )

    def test_gap_boundary(self):
        diagnostics = {}

        save_snapshot(
            [
                self.token(),
                self.token(fetched_at=1300),
                self.token(fetched_at=1601)
            ],
            self.directory,
            diagnostics=diagnostics
        )

        self.assertEqual(
            diagnostics["gaps_over_300"],
            1
        )

        self.assertEqual(
            diagnostics["max_gap_seconds"],
            301
        )

    def test_unordered_history_rejected(self):
        self.directory.mkdir()

        path = self.directory / "ALPHA_1.csv"

        path.write_text(
            "timestamp,price,volume,liquidity,change24h\n"
            "1000,2,2000000,800000,3\n"
            "900,2,2000000,800000,3\n",
            encoding="utf-8"
        )

        with self.assertRaises(ValueError):
            read_last_timestamp(path)


if __name__ == "__main__":
    unittest.main()
