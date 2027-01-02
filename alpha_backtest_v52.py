"""ASTRE QUANT PRO - Portfolio Backtest V5.2."""

import argparse
import csv
import heapq
import json
import math

from collections import Counter, deque
from pathlib import Path

from alpha_decision_engine_v52 import (
    evaluate_entry,
    evaluate_exit,
    MIN_HISTORY,
    MAX_HISTORY,
)

from alpha_capital_manager import (
    CapitalManager,
    RiskConfig,
)


VERSION = "5.2.0"
LIVE_TRADING = False


def load_rows(path):

    previous = -1.0

    with open(path, newline="", encoding="utf-8") as file:

        for row in csv.DictReader(file):

            t, p, v, l, c = (
                float(row[key])
                for key in (
                    "timestamp",
                    "price",
                    "volume",
                    "liquidity",
                    "change24h",
                )
            )

            if not all(map(
                math.isfinite,
                (t, p, v, l, c)
            )):
                raise ValueError(
                    f"Invalid data: {path}"
                )

            if (
                t < 0
                or t <= previous
                or p <= 0
                or v < 0
                or l < 0
            ):
                raise ValueError(
                    f"Invalid row: {path}"
                )

            previous = t

            yield (
                t,
                path.stem,
                p,
                v,
                l,
                c,
            )


def backtest(
    directory,
    capital=10000.0,
    fee=0.001,
    slip=0.0005,
    score_min=80.0,
    max_gap_seconds=300,
    confirmations_required=2,
    cooldown_seconds=600,
):

    if not all(map(
        math.isfinite,
        (
            capital,
            fee,
            slip,
            score_min,
            max_gap_seconds,
            confirmations_required,
            cooldown_seconds,
        )
    )):
        raise ValueError("Invalid settings")

    if (
        capital <= 0
        or max_gap_seconds <= 0
        or confirmations_required < 1
        or int(confirmations_required)
        != confirmations_required
        or cooldown_seconds < 0
    ):
        raise ValueError("Invalid settings")

    config = RiskConfig(
        fee=fee,
        slippage=slip,
        min_entry_score=score_min,
    )

    manager = CapitalManager(config)

    files = sorted(
        Path(directory).glob("*.csv")
    )

    if not files:
        raise ValueError("No historical CSV files")

    cash = capital

    positions = {}
    pending = {}
    histories = {}
    latest = {}
    last_seen = {}
    confirmations = Counter()
    cooldown = {}

    diagnostics = Counter()
    rejections = Counter()
    exit_reasons = Counter()

    trades = []

    peak_equity = capital
    max_drawdown = 0.0

    day_start_equity = capital
    current_day = None

    first_timestamp = None
    last_timestamp = None

    equity_curve = []

    exit_factor = (
        (1 - slip) * (1 - fee)
    )

    def portfolio_value():

        exposure = math.fsum(
            position["quantity"]
            * latest[asset]
            for asset, position
            in positions.items()
        )

        equity = (
            cash + exposure * exit_factor
        )

        return equity, exposure

    def update_equity():

        nonlocal peak_equity
        nonlocal max_drawdown

        equity, exposure = portfolio_value()

        peak_equity = max(
            peak_equity,
            equity,
        )

        drawdown = (
            peak_equity - equity
        ) / peak_equity

        max_drawdown = max(
            max_drawdown,
            drawdown,
        )

        return equity, exposure

    def market_strength(timestamp):

        rising = 0
        available = 0

        for asset, history in histories.items():

            if len(history) < 4:
                continue

            if (
                timestamp - last_seen[asset]
                > max_gap_seconds
            ):
                continue

            available += 1

            if history[-1][1] > history[-4][1]:
                rising += 1

        required = max(
            1,
            math.ceil(len(files) * 0.60),
        )

        if available < required:
            return None

        return rising / available

    events = heapq.merge(
        *(load_rows(path) for path in files)
    )

    for t, asset, price, volume, liquidity, change in events:

        diagnostics["samples"] += 1

        if first_timestamp is None:
            first_timestamp = t

        last_timestamp = t

        day = int(t // 86400)

        if day != current_day:

            day_start_equity = (
                portfolio_value()[0]
            )

            current_day = day

        history = histories.setdefault(
            asset,
            deque(maxlen=MAX_HISTORY),
        )

        previous_time = last_seen.get(asset)

        gap = (
            previous_time is not None
            and t - previous_time
            > max_gap_seconds
        )

        if gap:

            diagnostics["time_gaps"] += 1

            history.clear()
            confirmations[asset] = 0

            if (
                asset in pending
                and pending[asset]["side"] == "BUY"
            ):
                pending.pop(asset)
                diagnostics["cancelled_buys"] += 1

            if asset in positions:
                positions[asset]["weakness_count"] = 0

        latest[asset] = price
        last_seen[asset] = t

        history.append(
            (t, price, volume)
        )

        equity, exposure = update_equity()

        order = pending.pop(asset, None)

        if order is not None:

            if (
                order["side"] == "SELL"
                and asset in positions
            ):

                position = positions.pop(asset)

                proceeds = (
                    position["quantity"]
                    * price
                    * exit_factor
                )

                cash += proceeds

                pnl = (
                    proceeds - position["cost"]
                )

                trades.append({
                    "asset": asset,
                    "entry_timestamp":
                        position["timestamp"],
                    "exit_timestamp": t,
                    "entry_price":
                        position["entry"],
                    "exit_price":
                        price * (1 - slip),
                    "position_value":
                        position["cost"],
                    "entry_score":
                        position["score"],
                    "net_pnl": pnl,
                    "return_pct":
                        100 * pnl / position["cost"],
                    "holding_seconds":
                        t - position["timestamp"],
                    "reason": order["reason"],
                })

                exit_reasons[
                    order["reason"]
                ] += 1

                diagnostics["sell_executed"] += 1

                if pnl < 0:

                    cooldown[asset] = (
                        t + cooldown_seconds
                    )

                confirmations[asset] = 0

                update_equity()

                continue

            if (
                order["side"] == "BUY"
                and asset not in positions
            ):

                price_change = abs(
                    price / order["signal_price"]
                    - 1
                )

                fresh = (
                    not gap
                    and t - order["timestamp"]
                    <= max_gap_seconds
                )

                if (
                    not fresh
                    or price_change > 0.005
                    or liquidity < 500000
                    or volume < 1000000
                    or abs(change) > 25
                ):

                    diagnostics["cancelled_buys"] += 1

                else:

                    equity, exposure = update_equity()

                    allocation = (
                        manager.calculate_position(
                            equity=equity,
                            cash=cash,
                            entry_score=order["score"],
                            stop_loss=order["stop_loss"],
                            current_exposure=exposure,
                            open_positions=len(positions),
                            daily_pnl=(
                                equity - day_start_equity
                            ),
                            day_start_equity=day_start_equity,
                            peak_equity=peak_equity,
                            data_fresh=fresh,
                        )
                    )

                    if allocation["approved"]:

                        cost = allocation[
                            "position_value"
                        ]

                        entry = price * (1 + slip)

                        quantity = (
                            cost / (entry * (1 + fee))
                        )

                        cash -= cost

                        positions[asset] = {
                            "quantity": quantity,
                            "entry": entry,
                            "cost": cost,
                            "peak_price": price,
                            "stop_loss":
                                order["stop_loss"],
                            "score": order["score"],
                            "timestamp": t,
                            "weakness_count": 0,
                        }

                        diagnostics["buy_executed"] += 1

                        update_equity()

                    else:

                        diagnostics[
                            "capital_rejections"
                        ] += 1

                        rejections.update(
                            allocation["reasons"]
                        )

        if asset in positions:

            position = positions[asset]

            prices = [
                item[1] for item in history
            ]

            momentum = 0.0
            trend_weak = False

            if len(prices) >= 6:

                fast_ma = (
                    sum(prices[-3:]) / 3
                )

                slow_ma = (
                    sum(prices[-6:]) / 6
                )

                momentum = (
                    price / prices[-4] - 1
                )

                trend_weak = (
                    price < fast_ma < slow_ma
                )

            result = evaluate_exit(
                price=price,
                entry=position["entry"],
                peak_price=position["peak_price"],
                stop_loss=position["stop_loss"],
                momentum=momentum,
                trend_weak=trend_weak,
                fee=fee,
                slip=slip,
                weakness_count=(
                    position["weakness_count"]
                ),
            )

            position["peak_price"] = (
                result["peak_price"]
            )

            position["weakness_count"] = (
                result["weakness_count"]
            )

            if result["decision"] == "SELL":

                pending[asset] = {
                    "side": "SELL",
                    "reason": result["reason"],
                    "timestamp": t,
                }

                diagnostics["sell_signals"] += 1

        else:

            if t < cooldown.get(asset, 0):

                diagnostics["cooldown_wait"] += 1

            elif len(history) < MIN_HISTORY:

                diagnostics["warmup"] += 1

            else:

                diagnostics["evaluated"] += 1

                result = evaluate_entry(
                    history=history,
                    liquidity=liquidity,
                    change24h=change,
                    score_min=score_min,
                    market_strength=market_strength(t),
                    max_gap_seconds=max_gap_seconds,
                    data_fresh=not gap,
                    fee=fee,
                    slip=slip,
                )

                if result["decision"] == "BUY":

                    confirmations[asset] += 1

                    if (
                        confirmations[asset]
                        >= confirmations_required
                    ):

                        pending[asset] = {
                            "side": "BUY",
                            "score": result["score"],
                            "stop_loss":
                                result["stop_loss"],
                            "signal_price": price,
                            "timestamp": t,
                        }

                        confirmations[asset] = 0

                        diagnostics["buy_signals"] += 1

                    else:

                        diagnostics[
                            "confirmation_wait"
                        ] += 1

                else:

                    confirmations[asset] = 0

                    diagnostics["rejected"] += 1

                    rejections.update(
                        result.get(
                            "failed_filters",
                            [],
                        )
                    )

                    if (
                        result["reason"]
                        == "insufficient_score"
                    ):
                        rejections[
                            "insufficient_score"
                        ] += 1

        equity, exposure = update_equity()

        if (
            not equity_curve
            or t - equity_curve[-1]["timestamp"]
            >= 300
        ):

            equity_curve.append({
                "timestamp": t,
                "equity": round(equity, 8),
                "cash": round(cash, 8),
                "exposure": round(exposure, 8),
            })

    if first_timestamp is None:
        raise ValueError("No valid market samples")

    final_equity, exposure = update_equity()

    wins = [
        trade["net_pnl"]
        for trade in trades
        if trade["net_pnl"] > 0
    ]

    losses = [
        trade["net_pnl"]
        for trade in trades
        if trade["net_pnl"] < 0
    ]

    gross_profit = math.fsum(wins)

    gross_loss = abs(
        math.fsum(losses)
    )

    realized_pnl = math.fsum(
        trade["net_pnl"]
        for trade in trades
    )

    closed = len(trades)

    net_pnl = final_equity - capital

    return {

        "version": VERSION,
        "strategy": "v52_intelligent_portfolio",
        "mode": "offline_paper_backtest",
        "live_trading": False,
        "live_trading_approved": False,
        "out_of_sample_validated": False,

        "assets": len(files),
        "assets_tested": len(latest),
        "samples": diagnostics["samples"],

        "duration_days": round(
            (
                last_timestamp - first_timestamp
            ) / 86400, 6
        ),

        "initial_capital": capital,
        "final_equity": final_equity,
        "cash": cash,
        "net_pnl": net_pnl,
        "realized_pnl": realized_pnl,
        "unrealized_pnl":
            net_pnl - realized_pnl,

        "return_pct":
            100 * net_pnl / capital,

        "closed_trades": closed,
        "winning_trades": len(wins),
        "losing_trades": len(losses),

        "breakeven_trades":
            closed - len(wins) - len(losses),

        "win_rate_pct": (
            100 * len(wins) / closed
            if closed else None
        ),

        "gross_profit": gross_profit,
        "gross_loss": gross_loss,

        "profit_factor": (
            gross_profit / gross_loss
            if gross_loss > 0 else None
        ),

        "expectancy": (
            realized_pnl / closed
            if closed else None
        ),

        "max_drawdown_pct":
            100 * max_drawdown,

        "open_positions": len(positions),
        "current_exposure": exposure,
        "pending_orders": len(pending),

        "diagnostics": dict(diagnostics),
        "rejection_counts": dict(rejections),
        "exit_reasons": dict(exit_reasons),

        "risk_settings": vars(config),

        "trade_log": trades,
        "equity_curve": equity_curve,
        "positions": positions,

        "settings": {
            "fee": fee,
            "slip": slip,
            "score_min": score_min,
            "max_gap_seconds": max_gap_seconds,
            "confirmations_required":
                confirmations_required,
            "cooldown_seconds":
                cooldown_seconds,
        },
    }


def main():

    parser = argparse.ArgumentParser(
        description="ASTRE Portfolio Backtest V5.2"
    )

    parser.add_argument(
        "directory",
        nargs="?",
        default="alpha_data",
    )

    parser.add_argument(
        "--capital",
        type=float,
        default=10000,
    )

    parser.add_argument(
        "--fee",
        type=float,
        default=0.001,
    )

    parser.add_argument(
        "--slip",
        type=float,
        default=0.0005,
    )

    parser.add_argument(
        "--score-min",
        type=float,
        default=80,
    )

    args = parser.parse_args()

    report = backtest(
        directory=args.directory,
        capital=args.capital,
        fee=args.fee,
        slip=args.slip,
        score_min=args.score_min,
    )

    print(json.dumps(
        report,
        indent=2,
        allow_nan=False,
    ))


if __name__ == "__main__":
    main()
