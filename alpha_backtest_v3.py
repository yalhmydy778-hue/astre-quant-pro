"""ASTRE QUANT PRO - Advanced Offline Backtest V3."""

import argparse
import csv
import json
import math

from collections import Counter
from statistics import median, pstdev


VERSION = "3.0.0"


def backtest(
    rows,
    capital=10000,
    fee=0.001,
    slip=0.0005,
    momentum_min=0.005,
    volume_ratio=1.001,
    liquidity_min=500000,
    volume_min=1000000,
    change_max=25,
    position_pct=0.01,
    stop_loss=0.015,
    take_profit=0.03,
    window_seconds=1800,
    max_gap_seconds=300,
    volatility_max=0.015,
):
    settings = (
        capital, fee, slip, momentum_min,
        volume_ratio, liquidity_min,
        volume_min, change_max, position_pct,
        stop_loss, take_profit, window_seconds,
        max_gap_seconds, volatility_max,
    )

    if not all(map(math.isfinite, settings)):
        raise ValueError("Non-finite settings")

    if (
        capital <= 0
        or not 0 <= fee < 1
        or not 0 <= slip < 1
        or not 0 < position_pct <= 1
        or not 0 < stop_loss < 1
        or take_profit <= 0
        or window_seconds <= 0
        or max_gap_seconds <= 0
        or volatility_max <= 0
        or min(
            momentum_min, volume_ratio,
            liquidity_min, volume_min,
            change_max
        ) < 0
    ):
        raise ValueError("Invalid settings")

    cash = capital
    qty = cost = entry = 0.0

    pending = None
    history = []
    trades = []

    peak = capital
    drawdown = 0.0
    last_time = None
    confirmations = 0

    diagnostics = Counter({
        "samples": 0,
        "warmup": 0,
        "evaluated": 0,
        "rejected": 0,
        "buy_signals": 0,
        "sell_signals": 0,
        "buy_executed": 0,
        "sell_executed": 0,
        "time_gaps": 0,
        "cancelled_buy_signals": 0,
        "stop_loss_signals": 0,
        "take_profit_signals": 0,
        "confirmation_wait": 0,
    })

    rejected = Counter({
        "momentum": 0,
        "acceleration": 0,
        "trend": 0,
        "volatility": 0,
        "volume_ratio": 0,
        "liquidity": 0,
        "minimum_volume": 0,
        "daily_change": 0,
    })

    for row in rows:

        t, p, v, liq, change = (
            float(row[k]) for k in (
                "timestamp",
                "price",
                "volume",
                "liquidity",
                "change24h",
            )
        )

        if (
            not all(map(math.isfinite, (
                t, p, v, liq, change
            )))
            or t < 0
            or p <= 0
            or v < 0
            or liq < 0
            or (
                last_time is not None
                and t <= last_time
            )
        ):
            raise ValueError("Invalid historical data")

        diagnostics["samples"] += 1

        # Time gap protection.
        if (
            last_time is not None
            and t - last_time > max_gap_seconds
        ):
            diagnostics["time_gaps"] += 1
            history.clear()
            confirmations = 0

            if pending == "BUY":
                pending = None
                diagnostics["cancelled_buy_signals"] += 1

        # Execute on next available observation.
        if pending == "BUY" and not qty:

            cost = cash * position_pct
            entry = p * (1 + slip)
            qty = cost / (entry * (1 + fee))
            cash -= cost

            diagnostics["buy_executed"] += 1

        elif pending == "SELL" and qty:

            proceeds = (
                qty * p * (1 - slip) * (1 - fee)
            )

            cash += proceeds
            trades.append(proceeds - cost)

            qty = cost = entry = 0.0
            confirmations = 0

            diagnostics["sell_executed"] += 1

        pending = None

        equity = (
            cash + qty * p * (1 - slip) * (1 - fee)
        )

        peak = max(peak, equity)

        drawdown = max(
            drawdown,
            (peak - equity) / peak
        )

        history.append((t, p, v))

        history = [
            x for x in history[-30:]
            if t - x[0] <= window_seconds
        ]

        # Position risk management.
        if qty:

            if p <= entry * (1 - stop_loss):

                pending = "SELL"
                diagnostics["sell_signals"] += 1
                diagnostics["stop_loss_signals"] += 1

            elif p >= entry * (1 + take_profit):

                pending = "SELL"
                diagnostics["sell_signals"] += 1
                diagnostics["take_profit_signals"] += 1

        elif len(history) < 6:

            diagnostics["warmup"] += 1
            confirmations = 0

        else:

            diagnostics["evaluated"] += 1

            prices = [x[1] for x in history]

            fast_ma = sum(prices[-3:]) / 3
            slow_ma = sum(prices[-6:]) / 6

            momentum = (
                prices[-1] / prices[-4] - 1
            )

            acceleration = (
                prices[-1] / prices[-2]
                - prices[-2] / prices[-3]
            )

            returns = [
                b / a - 1
                for a, b in zip(
                    prices[-6:-1],
                    prices[-5:]
                )
            ]

            volatility = pstdev(returns)

            baseline = median(
                x[2] for x in history[:-1]
            )

            checks = {
                "momentum":
                    momentum >= momentum_min,

                "acceleration":
                    acceleration > 0,

                "trend":
                    p > fast_ma > slow_ma,

                "volatility":
                    volatility <= volatility_max,

                "volume_ratio":
                    baseline > 0
                    and v / baseline >= volume_ratio,

                "liquidity":
                    liq >= liquidity_min,

                "minimum_volume":
                    v >= volume_min,

                "daily_change":
                    abs(change) <= change_max,
            }

            for name, passed in checks.items():
                if not passed:
                    rejected[name] += 1

            if all(checks.values()):

                confirmations += 1

                if confirmations >= 2:

                    pending = "BUY"
                    confirmations = 0

                    diagnostics["buy_signals"] += 1

                else:
                    diagnostics["confirmation_wait"] += 1

            else:

                confirmations = 0
                diagnostics["rejected"] += 1

        last_time = t

    if last_time is None:
        raise ValueError("No historical data")

    evaluated = diagnostics["evaluated"]
    wins = sum(x > 0 for x in trades)

    return {
        "version": VERSION,
        "mode": "offline_paper_backtest",
        "live_trading": False,
        "initial_capital": capital,
        "final_equity": round(equity, 4),
        "net_pnl": round(equity - capital, 4),
        "return_pct": round(
            100 * (equity / capital - 1), 4
        ),
        "realized_pnl": round(
            math.fsum(trades), 4
        ),
        "closed_trades": len(trades),
        "win_rate_pct": round(
            100 * wins / len(trades), 2
        ) if trades else None,
        "max_drawdown_pct": round(
            100 * drawdown, 4
        ),
        "open_position": bool(qty),
        "pending_signal": pending,
        "diagnostics": dict(diagnostics),
        "rejection_counts": dict(rejected),
        "rejection_rates_pct": {
            name: round(
                100 * count / evaluated, 4
            ) if evaluated else None
            for name, count in rejected.items()
        },
        "settings": {
            "fee": fee,
            "slippage": slip,
            "momentum_min": momentum_min,
            "volume_ratio": volume_ratio,
            "liquidity_min": liquidity_min,
            "volume_min": volume_min,
            "change_max": change_max,
            "position_pct": position_pct,
            "stop_loss": stop_loss,
            "take_profit": take_profit,
            "window_seconds": window_seconds,
            "max_gap_seconds": max_gap_seconds,
            "volatility_max": volatility_max,
            "confirmations_required": 2,
        },
    }


def main():

    parser = argparse.ArgumentParser(
        description=__doc__
    )

    parser.add_argument("csv_file")

    parser.add_argument(
        "--capital", type=float, default=10000
    )

    parser.add_argument(
        "--volume-ratio", type=float, default=1.001
    )

    parser.add_argument(
        "--max-gap-seconds", type=int, default=300
    )

    args = parser.parse_args()

    with open(
        args.csv_file,
        newline="",
        encoding="utf-8-sig",
    ) as f:

        result = backtest(
            csv.DictReader(f),
            capital=args.capital,
            volume_ratio=args.volume_ratio,
            max_gap_seconds=args.max_gap_seconds,
        )

    print(json.dumps(
        result,
        indent=2,
        allow_nan=False,
    ))


if __name__ == "__main__":
    main()
