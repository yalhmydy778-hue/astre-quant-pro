import time
import unittest

from alpha_signal_fusion import fuse_alpha_signals


class TestAlphaSignalFusion(unittest.TestCase):

    def setUp(self):
        now = time.time()

        self.momentum = {
            "id": "bitcoin",
            "symbol": "BTC",
            "price": 100.0,
            "fetched_at": now,
            "liquidity_status": "PASS",
            "momentum_status": "STRONG"
        }

        self.volume = {
            "id": "bitcoin",
            "fetched_at": now,
            "liquidity_status": "PASS",
            "volume_status": "STRONG",
            "volume_ratio": 2.5
        }

    def run_fusion(self):
        return fuse_alpha_signals(
            [self.momentum],
            [self.volume]
        )

    def test_strong_signal(self):
        result = self.run_fusion()
        self.assertEqual(len(result), 1)
        self.assertEqual(
            result[0]["opportunity_score"], 100
        )
        self.assertEqual(
            result[0]["fusion_signal"], "STRONG WATCH"
        )

    def test_negative_momentum(self):
        self.momentum["momentum_status"] = "NEGATIVE"
        result = self.run_fusion()
        self.assertEqual(
            result[0]["fusion_signal"], "AVOID"
        )

    def test_low_volume(self):
        self.volume["volume_status"] = "LOW"
        result = self.run_fusion()
        self.assertEqual(
            result[0]["fusion_signal"], "WAIT"
        )

    def test_liquidity_block(self):
        self.momentum["liquidity_status"] = "FAIL"
        self.assertEqual(self.run_fusion(), [])

    def test_stale_data(self):
        self.momentum["fetched_at"] -= 300
        self.assertEqual(self.run_fusion(), [])

    def test_invalid_price(self):
        self.momentum["price"] = -100
        self.assertEqual(self.run_fusion(), [])

    def test_missing_volume(self):
        result = fuse_alpha_signals(
            [self.momentum], []
        )
        self.assertEqual(result, [])

    def test_nan_price(self):
        self.momentum["price"] = float("nan")
        self.assertEqual(self.run_fusion(), [])

    def test_warming_up(self):
        self.momentum["momentum_status"] = "WARMING UP"
        result = self.run_fusion()
        self.assertEqual(
            result[0]["opportunity_score"], 0
        )
        self.assertEqual(
            result[0]["fusion_signal"], "WARMING UP"
        )


if __name__ == "__main__":
    unittest.main()
