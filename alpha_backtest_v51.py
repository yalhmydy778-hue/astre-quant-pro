"""ASTRE QUANT PRO - Intelligent Backtest V5.1."""

import argparse
import csv
import json
import math

from collections import Counter

from alpha_decision_engine_v51 import (
    evaluate_entry,
    evaluate_exit,
    adaptive_stop,
    MIN_HISTORY,
)


VERSION = "5.1.0"


def backtest(
    rows,
    capital=10000,
    fee=0.001,
    slip=0.0005,
    position_pct=0.01,
    score_min=80,
    confirmations_required=2,
    cooldown_seconds=600,
    window_seconds=1800,
    max_gap_seconds=300,
    **entry_settings,
):

    settings = (
        capital, fee, slip, position_pct,
        score_min, confirmations_required,
        cooldown_seconds, window_seconds,
        max_gap_seconds,
    )

    if not all(map(math.isfinite, settings)):
        raise ValueError("Invalid settings")

    if (
        capital <= 0
        or not 0 <= fee < 1
        or not 0 <= slip < 1
        or not 0 < position_pct <= 1
        or not 0 <= score_min <= 100
        or confirmations_required < 1
        or int(confirmations_required)
        != confirmations_required
        or cooldown_seconds < 0
        or window_seconds <= 0
        or max_gap_seconds <= 0
    ):
        raise ValueError("Invalid settings")

    cash = capital
    qty = cost = entry = 0.0

    peak_price = 0.0
    stop_loss = 0.015

    equity = capital
    equity_peak = capital
    drawdown = 0.0

    pending = None
    pending_stop = None
    pending_price = None

    history = []
    trades = []
    trade_log = []

    last_time = None
    entry_time = None
    cooldown_until = 0

    confirmations = 0
    entry_score = 0.0
    exit_reason = None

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
        "confirmation_wait": 0,
        "cooldown_wait": 0,
        "stop_loss_signals": 0,
        "take_profit_signals": 0,
        "trailing_profit_signals": 0,
        "trend_reversal_signals": 0,
    })

    rejected = Counter()
    exit_counts = Counter()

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

        gap = (
            last_time is not None
            and t - last_time > max_gap_seconds
        )

        diagnostics["samples"] += 1

        if gap:

            diagnostics["time_gaps"] += 1
            history.clear()
            confirmations = 0

            if pending == "BUY":
                pending = None
                diagnostics[
                    "cancelled_buy_signals"
                ] += 1

        # Reject stale or unsafe entry signals.

        if pending == "BUY":

            if (
                abs(p / pending_price - 1) > 0.005
                or liq < entry_settings.get(
                    "liquidity_min", 500000
                )
                or v < entry_settings.get(
                    "volume_min", 1000000
                )
                or abs(change) > entry_settings.get(
                    "change_max", 25
                )
            ):
                pending = None
                diagnostics[
                    "cancelled_buy_signals"
                ] += 1

        # Execute on the next observation.

        if pending == "BUY" and not qty:

            cost = cash * position_pct
            entry = p * (1 + slip)
            qty = cost / (entry * (1 + fee))

            cash -= cost

            peak_price = entry
            stop_loss = pending_stop
            entry_time = t

            diagnostics["buy_executed"] += 1

        elif pending == "SELL" and qty:

            proceeds = (
                qty * p * (1 - slip) * (1 - fee)
            )

            pnl = proceeds - cost

            cash += proceeds
            trades.append(pnl)

            trade_log.append({
                "entry_time": entry_time,
                "exit_time": t,
                "entry_price": entry,
                "exit_price": p * (1 - slip),
                "entry_score": entry_score,
                "pnl": round(pnl, 8),
                "return_pct": round(
                    100 * pnl / cost, 4
                ),
                "exit_reason": exit_reason,
            })

            exit_counts[exit_reason] += 1

            if pnl < 0:
                cooldown_until = (
                    t + cooldown_seconds
                )

            qty = cost = entry = 0.0
            peak_price = 0.0
            confirmations = 0

            diagnostics["sell_executed"] += 1

        pending = None

        equity = (
            cash
            + qty * p * (1 - slip) * (1 - fee)
        )

        equity_peak = max(equity_peak, equity)

        drawdown = max(
            drawdown,
            (equity_peak - equity) / equity_peak,
        )

        history.append((t, p, v))

        history = [
            x for x in history[-30:]
            if t - x[0] <= window_seconds
        ]

        prices = [x[1] for x in history]

        # Exit decision engine.

        if qty:

            peak_price = max(peak_price, p)

            momentum = 0.0
            trend_weak = False

            if len(prices) >= 6:

                fast_ma = sum(prices[-3:]) / 3
                slow_ma = sum(prices[-6:]) / 6

                momentum = (
                    p / prices[-4] - 1
                )

                trend_weak = (
                    p < fast_ma < slow_ma
                )

            decision = evaluate_exit(
                price=p,
                entry=entry,
                peak_price=peak_price,
                stop_loss=stop_loss,
                momentum=momentum,
                trend_weak=trend_weak,
                fee=fee,
                slip=slip,
            )

            if decision["decision"] == "SELL":

                pending = "SELL"
                exit_reason = decision["reason"]

                diagnostics["sell_signals"] += 1

                if exit_reason == "adaptive_stop_loss":
                    diagnostics[
                        "stop_loss_signals"
                    ] += 1

                elif exit_reason == "trailing_profit":
                    diagnostics[
                        "trailing_profit_signals"
                    ] += 1

                elif exit_reason == "trend_reversal":
                    diagnostics[
                        "trend_reversal_signals"
                    ] += 1

        elif t < cooldown_until:

            diagnostics["cooldown_wait"] += 1
            confirmations = 0

        # Flexible warmup from V5.1.

        elif len(history) < MIN_HISTORY:

            diagnostics["warmup"] += 1
            confirmations = 0

        else:

            diagnostics["evaluated"] += 1

            decision = evaluate_entry(
                history=history,
                liquidity=liq,
                change24h=change,
                score_min=score_min,
                **entry_settings,
            )

            if decision["decision"] == "BUY":

                confirmations += 1

                if (
                    confirmations
                    >= confirmations_required
                ):

                    pending = "BUY"

                    pending_stop = adaptive_stop(
                        decision["volatility"]
                    )

                    pending_price = p
                    entry_score = decision["score"]

                    confirmations = 0

                    diagnostics["buy_signals"] += 1

                else:

                    diagnostics[
                        "confirmation_wait"
                    ] += 1

            else:

                confirmations = 0
                diagnostics["rejected"] += 1

                for reason in decision.get(
                    "failed_filters", []
                ):
                    rejected[reason] += 1

                if (
                    decision["reason"]
                    == "insufficient_score"
                ):
                    rejected[
                        "insufficient_score"
                    ] += 1

        last_time = t

    if last_time is None:
        raise ValueError("No historical data")

    wins = [x for x in trades if x > 0]
    losses = [x for x in trades if x < 0]

    gross_profit = math.fsum(wins)
    gross_loss = abs(math.fsum(losses))

    evaluated = diagnostics["evaluated"]

    return {
        "version": VERSION,
        "strategy": "v51_intelligent",
        "mode": "offline_paper_backtest",
        "live_trading": False,
        "out_of_sample_validated": False,

        "initial_capital": capital,
        "final_equity": round(equity, 8),
        "net_pnl": round(equity - capital, 8),

        "return_pct": round(
            100 * (equity / capital - 1), 8
        ),

        "realized_pnl": round(
            math.fsum(trades), 8
        ),

        "closed_trades": len(trades),
        "winning_trades": len(wins),
        "losing_trades": len(losses),

        "breakeven_trades": (
            len(trades) - len(wins) - len(losses)
        ),

        "gross_profit": round(gross_profit, 8),
        "gross_loss": round(gross_loss, 8),

        "win_rate_pct": round(
            100 * len(wins) / len(trades), 2
        ) if trades else None,

        "average_win": round(
            gross_profit / len(wins), 8
        ) if wins else None,

        "average_loss": round(
            gross_loss / len(losses), 8
        ) if losses else None,

        "profit_factor": round(
            gross_profit / gross_loss, 4
        ) if gross_loss else None,

        "expectancy": round(
            math.fsum(trades) / len(trades), 8
        ) if trades else None,

        "max_drawdown_pct": round(
            drawdown * 100, 4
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

        "exit_reasons": dict(exit_counts),
        "trade_log": trade_log,

        "settings": {
            "fee": fee,
            "slippage": slip,
            "position_pct": position_pct,
            "score_min": score_min,
            "minimum_history": MIN_HISTORY,
            "confirmations_required":
                confirmations_required,
            "cooldown_seconds":
                cooldown_seconds,
            "window_seconds":
                window_seconds,
            "max_gap_seconds":
                max_gap_seconds,
            "entry_settings": entry_settings,
        },
    }


def main():

    parser = argparse.ArgumentParser(
        description=__doc__
    )

    parser.add_argument("csv_file")

    parser.add_argument(
        "--capital",
        type=float,
        default=10000,
    )

    parser.add_argument(
        "--score-min",
        type=float,
        default=80,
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
            score_min=args.score_min,
        )

    print(json.dumps(
        result,
        indent=2,
        allow_nan=False,
    ))


if __name__ == "__main__":
    main()
