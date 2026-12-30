import unittest
from alpha_backtest import backtest


def rows(prices):
    return [dict(timestamp=1700000000+i*10, price=p,
                 volume=2000000 if i<4 else 3000000,
                 liquidity=2000000, change24h=5)
            for i,p in enumerate(prices)]


class TestAlphaBacktest(unittest.TestCase):
    def test_no_signal(self):
        r=backtest(rows([100]*10))
        self.assertEqual(r['final_equity'],10000)
        self.assertEqual(r['closed_trades'],0)

    def test_profit(self):
        r=backtest(rows([100,100,100.1,100.3,101,101,105,105]),fee=0,slip=0)
        self.assertEqual(r['closed_trades'],1)
        self.assertAlmostEqual(r['net_pnl'],100*4/101,places=4)
        self.assertEqual(r['win_rate_pct'],100)

    def test_stop_loss(self):
        r=backtest(rows([100,100,100.1,100.3,101,101,98,98]),fee=0,slip=0)
        self.assertEqual(r['closed_trades'],1)
        self.assertAlmostEqual(r['realized_pnl'],-300/101,places=4)
        self.assertGreater(r['max_drawdown_pct'],0)
        self.assertEqual(r['win_rate_pct'],0)

    def test_costs(self):
        data=rows([100,100,100.1,100.3,101,101,105,105])
        r=backtest(data)
        self.assertLess(r['net_pnl'],backtest(data,fee=0,slip=0)['net_pnl'])
        self.assertAlmostEqual(r['net_pnl'],100*105*(1-.0005)*(1-.001)/(101*(1+.0005)*(1+.001))-100,places=4)

    def test_next_bar(self):
        r=backtest(rows([100,100,100.1,100.3,101]))
        self.assertFalse(r['open_position'])
        self.assertTrue(backtest(rows([100,100,100.1,100.3,101,101]))['open_position'])

    def test_invalid_data(self):
        for data in ([],rows([100,0]),rows([100,float('nan')])):
            with self.assertRaises(ValueError):
                backtest(data)
        data=rows([100,101])
        data[1]['timestamp']=data[0]['timestamp']
        with self.assertRaises(ValueError):
            backtest(data)


if __name__=='__main__':
    unittest.main(verbosity=2)
