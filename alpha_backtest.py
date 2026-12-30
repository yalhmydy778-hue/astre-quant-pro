"""Offline, single-asset backtest with next-bar execution.
CSV columns: timestamp (Unix seconds), price, volume, liquidity, change24h.
Volume must be historical rolling 24h volume, not candle volume.
"""
import csv
import math
import argparse
import json
from statistics import median


def backtest(rows, capital=10000, fee=0.001, slip=0.0005):
    if not math.isfinite(capital) or capital <= 0 or not 0 <= fee < 1 or not 0 <= slip < 1:
        raise ValueError('Invalid settings')
    cash = capital
    qty = cost = entry = 0.0
    pending = None
    history = []
    trades = []
    peak = capital
    drawdown = 0.0
    last_time = None
    for row in rows:
        t, p, v, liq, change = (float(row[k]) for k in ('timestamp', 'price', 'volume', 'liquidity', 'change24h'))
        if not all(map(math.isfinite, (t,p,v,liq,change))) or p <= 0 or v < 0 or liq < 0 or (last_time is not None and t <= last_time):
            raise ValueError('Invalid or unordered historical data')
        if pending == 'BUY' and not qty:
            cost = min(cash, cash * 0.01)
            entry = p * (1 + slip)
            qty = cost / (entry * (1 + fee))
            cash -= cost
        elif pending == 'SELL' and qty:
            proceeds = qty * p * (1 - slip) * (1 - fee)
            cash += proceeds
            trades.append(proceeds - cost)
            qty = cost = entry = 0.0
        pending = None
        equity = cash + qty * p * (1 - slip) * (1 - fee)
        peak = max(peak, equity)
        drawdown = max(drawdown, (peak-equity)/peak)
        history.append((t,p,v))
        history = [x for x in history[-30:] if t-x[0] <= 1800]
        if qty:
            if p <= entry * 0.985 or p >= entry * 1.03:
                pending = 'SELL'
        elif len(history) >= 5:
            prices = [x[1] for x in history[-4:]]
            baseline = median(x[2] for x in history[:-1])
            momentum = prices[-1]/prices[0]-1
            acceleration = prices[-1]/prices[-2]-prices[-2]/prices[-3]
            if momentum >= 0.005 and acceleration > 0 and baseline > 0 and v/baseline >= 1.10 and liq >= 500000 and v >= 1000000 and abs(change) <= 25:
                pending = 'BUY'
        last_time = t
    if last_time is None:
        raise ValueError('No historical data')
    return {'initial_capital': capital, 'final_equity': round(equity, 4), 'net_pnl': round(equity-capital, 4), 'realized_pnl': round(sum(trades), 4), 'closed_trades': len(trades), 'win_rate_pct': round(100*sum(x>0 for x in trades)/len(trades), 2) if trades else None, 'max_drawdown_pct': round(100*drawdown, 4), 'open_position': bool(qty)}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv_file')
    args = parser.parse_args()
    with open(args.csv_file, newline='', encoding='utf-8-sig') as f:
        print(json.dumps(backtest(csv.DictReader(f)), indent=2))
