import time
import unittest

from alpha_intelligence import filter_alpha_tokens
from alpha_momentum import update_alpha_momentum
from alpha_volume import update_alpha_volume
from alpha_signal_fusion import fuse_alpha_signals
from alpha_risk import evaluate_alpha_risk
from alpha_execution import AlphaExecution


class TestAlphaPipeline(unittest.TestCase):
    def setUp(self):
        self.engine = AlphaExecution(10000)
        self.momentum_history = {}
        self.volume_history = {}
        self.clock = time.time() - 30

    def process(self, price, volume, liquidity=2000000):
        self.clock += 1
        tokens = [{
            'id': 'TEST', 'coin': 'TEST',
            'price': price, 'volume': volume,
            'liquidity': liquidity, 'change24h': 5,
            'fetched_at': self.clock
        }]
        selected = filter_alpha_tokens(tokens)
        momentum = update_alpha_momentum(selected, self.momentum_history)
        volumes = update_alpha_volume(selected, self.volume_history)
        fused = fuse_alpha_signals(momentum, volumes)
        report = self.engine.report()
        evaluated = evaluate_alpha_risk(
            fused, equity=report['equity'], cash=report['cash']
        )
        return self.engine.update(evaluated)

    def warm_up(self):
        for price in (100, 100.1, 100.2, 100.3):
            result = self.process(price, 5000000)
            self.assertEqual(result['total_orders'], 0)
        return self.process(101, 7500000)

    def test_warming_up(self):
        self.assertEqual(self.process(100, 5000000)['total_orders'], 0)

    def test_low_liquidity(self):
        for price in (100, 100.1, 100.2, 100.3, 101):
            result = self.process(price, 7500000, liquidity=100)
        self.assertEqual(result['total_orders'], 0)

    def test_buy(self):
        result = self.warm_up()
        self.assertEqual(result['open_positions'], 1)
        self.assertEqual(result['total_orders'], 1)
        self.assertEqual(result['cash'], 9900)

    def test_duplicate_position(self):
        self.warm_up()
        result = self.process(101.1, 8000000)
        self.assertEqual(result['open_positions'], 1)
        self.assertEqual(result['total_orders'], 1)

    def test_take_profit(self):
        self.warm_up()
        result = self.process(105, 8000000)
        self.assertEqual(result['open_positions'], 0)
        self.assertEqual(result['total_orders'], 2)
        self.assertGreater(result['realized'], 0)

    def test_stop_loss(self):
        self.warm_up()
        result = self.process(98, 8000000)
        self.assertEqual(result['open_positions'], 0)
        self.assertEqual(result['total_orders'], 2)
        self.assertLess(result['realized'], 0)


if __name__ == '__main__':
    unittest.main(verbosity=2)
