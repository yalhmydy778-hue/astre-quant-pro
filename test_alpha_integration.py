import time
import unittest
from alpha_risk import evaluate_alpha_risk
from alpha_execution import AlphaExecution


class TestAlphaIntegration(unittest.TestCase):
    def setUp(self):
        self.engine = AlphaExecution(10000)

    def process(self, price=100, **changes):
        token = dict(
            id='TEST', coin='TEST', price=price,
            liquidity=2000000, volume=5000000,
            change24h=5, opportunity_score=90,
            volume_ratio=1.5, fetched_at=time.time(),
            liquidity_status='PASS', momentum_status='STRONG',
            volume_status='STRONG', fusion_signal='STRONG WATCH'
        )
        token.update(changes)
        report = self.engine.report()
        evaluated = evaluate_alpha_risk(
            [token], equity=report['equity'], cash=report['cash']
        )
        return self.engine.update(evaluated)

    def test_buy(self):
        r = self.process()
        self.assertEqual(r['open_positions'], 1)
        self.assertEqual(r['cash'], 9900)

    def test_block(self):
        r = self.process(liquidity=100)
        self.assertEqual(r['total_orders'], 0)
        self.assertEqual(r['cash'], 10000)

    def test_profit(self):
        self.process()
        r = self.process(104)
        self.assertGreater(r['realized'], 0)
        self.assertEqual(r['open_positions'], 0)
        self.assertEqual(r['total_orders'], 2)

    def test_loss(self):
        self.process()
        r = self.process(98)
        self.assertLess(r['realized'], 0)
        self.assertEqual(r['open_positions'], 0)
        self.assertEqual(r['total_orders'], 2)

    def test_duplicate(self):
        self.process()
        r = self.process()
        self.assertEqual(r['total_orders'], 1)
        self.assertEqual(r['open_positions'], 1)

    def test_stale(self):
        r = self.process(fetched_at=time.time()-120)
        self.assertEqual(r['total_orders'], 0)


if __name__ == '__main__':
    unittest.main(verbosity=2)
