import time
import unittest
from alpha_execution import AlphaExecution


def token(price=100, status="APPROVED", key="TEST"):
    return {
        "id": key,
        "coin": key,
        "price": price,
        "fetched_at": time.time(),
        "risk_status": status,
        "position_size": 100
    }


class TestAlphaExecution(unittest.TestCase):

    def setUp(self):
        self.engine = AlphaExecution(capital=10000)

    def test_buy(self):
        result = self.engine.update([token()])
        self.assertEqual(result["open_positions"], 1)
        self.assertEqual(result["total_orders"], 1)
        self.assertEqual(result["cash"], 9900)

    def test_block(self):
        result = self.engine.update([
            token(status="BLOCK")
        ])
        self.assertEqual(result["total_orders"], 0)

    def test_take_profit(self):
        self.engine.update([token()])
        result = self.engine.update([token(104)])
        self.assertEqual(result["open_positions"], 0)
        self.assertGreater(result["realized"], 0)
        self.assertEqual(result["total_orders"], 2)

    def test_stop_loss(self):
        self.engine.update([token()])
        result = self.engine.update([token(98)])
        self.assertEqual(result["open_positions"], 0)
        self.assertLess(result["realized"], 0)
        self.assertEqual(result["total_orders"], 2)

    def test_exposure_limit(self):
        result = self.engine.update([
            token(key=str(i)) for i in range(10)
        ])
        self.assertLessEqual(result["open_positions"], 3)
        self.assertGreaterEqual(result["cash"], 9700)


if __name__ == "__main__":
    unittest.main(verbosity=2)
