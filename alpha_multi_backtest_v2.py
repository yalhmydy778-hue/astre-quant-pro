"""ASTRE QUANT PRO - Multi-Asset Strategy Comparison."""

import argparse
import json
import math

from collections import Counter
from pathlib import Path

from alpha_backtest import backtest as backtest_v1
from alpha_backtest_v2 import backtest as backtest_v2
from alpha_backtest_v3 import backtest as backtest_v3
from alpha_backtest_v4 import backtest as backtest_v4
from alpha_backtest_v4 import PROFILES
from alpha_backtest_v5 import backtest as backtest_v5
from alpha_backtest_v51 import backtest as backtest_v51
from alpha_historical_data import load_historical_data


VERSION = "2.4.0"


def summarize(results, capital):

    equity = math.fsum(
        r["final_equity"] for r in results
    )

    trades = sum(
        r["closed_trades"] for r in results
    )

    realized = math.fsum(
        r["realized_pnl"] for r in results
    )

    diagnostics = Counter()
    rejected = Counter()

    for result in results:

        diagnostics.update(
            result.get("diagnostics", {})
        )

        rejected.update(
            result.get("rejection_counts", {})
        )

    evaluated = diagnostics["evaluated"]

    return {
        "assets": len(results),

        "samples": sum(
            r["samples"] for r in results
        ),

        "initial_capital": capital,
        "final_equity": round(equity, 4),
        "net_pnl": round(equity - capital, 4),

        "return_pct": round(
            100 * (equity / capital - 1), 4
        ),

        "realized_pnl": round(realized, 4),
        "closed_trades": trades,

        "open_positions": sum(
            bool(r["open_position"])
            for r in results
        ),

        "weighted_win_rate_pct": round(
            math.fsum(
                (r["win_rate_pct"] or 0)
                * r["closed_trades"]
                for r in results
            ) / trades, 2
        ) if trades else None,

        "worst_asset_drawdown_pct": max(
            r["max_drawdown_pct"]
            for r in results
        ),

        "diagnostics": dict(diagnostics),
        "rejection_counts": dict(rejected),

        "rejection_rates_pct": {
            name: round(
                100 * count / evaluated, 4
            ) if evaluated else None
            for name, count in rejected.items()
        },

        "results": results,
    }


def decision_quality(results):

    trades = []
    exit_reasons = Counter()

    for result in results:

        trades.extend(
            result.get("trade_log", [])
        )

        exit_reasons.update(
            result.get("exit_reasons", {})
        )

    wins = [
        t for t in trades
        if t["pnl"] > 0
    ]

    losses = [
        t for t in trades
        if t["pnl"] < 0
    ]

    gross_profit = math.fsum(
        t["pnl"] for t in wins
    )

    gross_loss = abs(math.fsum(
        t["pnl"] for t in losses
    ))

    count = len(trades)

    average_win = (
        gross_profit / len(wins)
        if wins else None
    )

    average_loss = (
        gross_loss / len(losses)
        if losses else None
    )

    average_duration = (
        math.fsum(
            t["exit_time"] - t["entry_time"]
            for t in trades
        ) / count
        if count else None
    )

    return {
        "closed_trades": count,
        "winning_trades": len(wins),
        "losing_trades": len(losses),

        "breakeven_trades":
            count - len(wins) - len(losses),

        "win_rate_pct": round(
            100 * len(wins) / count, 2
        ) if count else None,

        "gross_profit": round(
            gross_profit, 8
        ),

        "gross_loss": round(
            gross_loss, 8
        ),

        "average_win": round(
            average_win, 8
        ) if average_win is not None else None,

        "average_loss": round(
            average_loss, 8
        ) if average_loss is not None else None,

        "payoff_ratio": round(
            average_win / average_loss, 4
        ) if (
            average_win is not None
            and average_loss
        ) else None,

        "profit_factor": round(
            gross_profit / gross_loss, 4
        ) if gross_loss else None,

        "expectancy": round(
            (gross_profit - gross_loss) / count, 8
        ) if count else None,

        "average_entry_score": round(
            math.fsum(
                t["entry_score"]
                for t in trades
            ) / count, 4
        ) if count else None,

        "winning_entry_score": round(
            math.fsum(
                t["entry_score"]
                for t in wins
            ) / len(wins), 4
        ) if wins else None,

        "losing_entry_score": round(
            math.fsum(
                t["entry_score"]
                for t in losses
            ) / len(losses), 4
        ) if losses else None,

        "average_holding_seconds": round(
            average_duration, 2
        ) if average_duration is not None else None,

        "exit_reasons": dict(exit_reasons),
    }


def multi_backtest(
    directory,
    capital=10000,
    fee=0.001,
    slip=0.0005,
    experimental_volume_ratio=1.001,
):

    if (
        not all(map(math.isfinite, (
            capital,
            fee,
            slip,
            experimental_volume_ratio,
        )))
        or capital <= 0
        or not 0 <= fee < 1
        or not 0 <= slip < 1
        or experimental_volume_ratio < 1
    ):
        raise ValueError("Invalid settings")

    paths = sorted(
        Path(directory).glob("*.csv")
    )

    if not paths:
        raise ValueError("No CSV files found")

    datasets = [
        (
            path.stem,
            list(load_historical_data(path))
        )
        for path in paths
    ]

    allocation = capital / len(datasets)

    original = []
    diagnostic = []
    experimental = []
    advanced = []
    intelligent = []
    intelligent_v51 = []
    profiles = {
        name: [] for name in PROFILES
    }

    parity_errors = []

    parity_fields = (
        "final_equity",
        "net_pnl",
        "realized_pnl",
        "closed_trades",
        "win_rate_pct",
        "max_drawdown_pct",
        "open_position",
    )

    for asset, rows in datasets:

        if not rows:
            raise ValueError(
                f"Empty dataset: {asset}"
            )

        common = {
            "capital": allocation,
            "fee": fee,
            "slip": slip,
        }

        r1 = backtest_v1(
            rows, **common
        )

        r2 = backtest_v2(
            rows,
            **common,
            volume_ratio=1.10,
        )

        r3 = backtest_v2(
            rows,
            **common,
            volume_ratio=experimental_volume_ratio,
        )

        r4 = backtest_v3(
            rows,
            **common,
        )

        r5 = backtest_v5(
            rows,
            **common,
            score_min=80,
            confirmations_required=2,
            cooldown_seconds=600,
        )

        r51 = backtest_v51(
            rows,
            **common,
            score_min=80,
            confirmations_required=2,
            cooldown_seconds=600,
        )

        for field in parity_fields:

            if r1[field] != r2[field]:

                parity_errors.append({
                    "asset": asset,
                    "field": field,
                    "v1": r1[field],
                    "v2": r2[field],
                })

        metadata = {
            "asset": asset,
            "samples": len(rows),
        }

        original.append({
            **metadata,
            **r1,
        })

        diagnostic.append({
            **metadata,
            **r2,
        })

        experimental.append({
            **metadata,
            **r3,
        })

        advanced.append({
            **metadata,
            **r4,
        })

        intelligent.append({
            **metadata,
            **r5,
        })
        intelligent_v51.append({
            **metadata,
            **r51,
        })
        for profile in PROFILES:

            result = backtest_v4(
                rows,
                profile=profile,
                **common,
            )

            profiles[profile].append({
                **metadata,
                **result,
            })

    v1 = summarize(original, capital)
    v2 = summarize(diagnostic, capital)
    v2_exp = summarize(experimental, capital)
    v3 = summarize(advanced, capital)
    v5 = summarize(intelligent, capital)

    v5["decision_quality"] = decision_quality(
        intelligent
    )
    v51 = summarize(intelligent_v51, capital)

    v51["decision_quality"] = decision_quality(
        intelligent_v51
    )
    strategies = {
        "v1_original": v1,
        "v2_diagnostic": v2,
        "v2_experimental": v2_exp,
        "v3_advanced": v3,
    }

    for profile, results in profiles.items():

        strategies["v4_" + profile] = summarize(
            results,
            capital,
        )

    strategies["v5_intelligent"] = v5
    strategies["v51_intelligent"] = v51
    comparison = {
        "additional_closed_trades":
            v2_exp["closed_trades"]
            - v1["closed_trades"],

        "net_pnl_difference": round(
            v2_exp["net_pnl"]
            - v1["net_pnl"], 4
        ),

        "return_difference_pct_points": round(
            v2_exp["return_pct"]
            - v1["return_pct"], 4
        ),

        "v3_additional_closed_trades":
            v3["closed_trades"]
            - v1["closed_trades"],

        "v3_net_pnl_difference": round(
            v3["net_pnl"]
            - v1["net_pnl"], 4
        ),

        "v3_return_difference_pct_points": round(
            v3["return_pct"]
            - v1["return_pct"], 4
        ),
    }

    for profile in PROFILES:

        name = "v4_" + profile
        result = strategies[name]

        comparison[name] = {
            "additional_closed_trades":
                result["closed_trades"]
                - v3["closed_trades"],

            "net_pnl_difference": round(
                result["net_pnl"]
                - v3["net_pnl"], 4
            ),

            "return_difference_pct_points": round(
                result["return_pct"]
                - v3["return_pct"], 4
            ),
        }

    v5_comparison = {}

    for name, baseline in strategies.items():

        if name == "v5_intelligent":
            continue

        rate_v5 = v5["weighted_win_rate_pct"]

        rate_base = baseline[
            "weighted_win_rate_pct"
        ]

        v5_comparison[name] = {
            "closed_trades_difference":
                v5["closed_trades"]
                - baseline["closed_trades"],

            "net_pnl_difference": round(
                v5["net_pnl"]
                - baseline["net_pnl"], 4
            ),

            "return_difference_pct_points": round(
                v5["return_pct"]
                - baseline["return_pct"], 4
            ),

            "win_rate_difference_pct_points": round(
                rate_v5 - rate_base, 2
            ) if (
                rate_v5 is not None
                and rate_base is not None
            ) else None,

            "worst_asset_drawdown_difference": round(
                v5["worst_asset_drawdown_pct"]
                - baseline["worst_asset_drawdown_pct"],
                4,
            ),
        }

    comparison["v5_intelligent"] = v5_comparison
    comparison["v51_vs_v5"] = {
        "net_pnl_difference": round(
            v51["net_pnl"] - v5["net_pnl"], 4
        ),
        "closed_trades_difference":
            v51["closed_trades"] - v5["closed_trades"],
        "return_difference_pct_points": round(
            v51["return_pct"] - v5["return_pct"], 4
        ),
        "worst_asset_drawdown_difference": round(
            v51["worst_asset_drawdown_pct"]
            - v5["worst_asset_drawdown_pct"], 4
        ),
    }

    return {
        "system": "ASTRE QUANT PRO",
        "version": VERSION,
        "mode": "offline_strategy_comparison",
        "live_trading": False,

        "capital_per_asset": round(
            allocation, 4
        ),

        "settings": {
            "capital": capital,
            "fee": fee,
            "slippage": slip,
            "original_volume_ratio": 1.10,

            "experimental_volume_ratio":
                experimental_volume_ratio,

            "v4_profiles": PROFILES,

            "v5_settings": {
                "score_min": 80,
                "confirmations_required": 2,
                "cooldown_seconds": 600,
            },
            "v51_settings": {
                "score_min": 80,
                "confirmations_required": 2,
                "cooldown_seconds": 600,
            },
        },

        "validation": {
            "v1_v2_parity": not parity_errors,
            "parity_errors": parity_errors,
            "out_of_sample_validated": False,
        },

        "strategies": strategies,
        "comparison": comparison,

        "warning": (
            "Experimental results are in-sample. "
            "Do not use for live trading."
        ),
    }


def main():

    parser = argparse.ArgumentParser(
        description=__doc__
    )

    parser.add_argument("directory")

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
        "--experimental-volume-ratio",
        type=float,
        default=1.001,
    )

    args = parser.parse_args()

    report = multi_backtest(
        args.directory,
        capital=args.capital,
        fee=args.fee,
        slip=args.slip,
        experimental_volume_ratio=(
            args.experimental_volume_ratio
        ),
    )

    print(json.dumps(
        report,
        indent=2,
        allow_nan=False,
    ))


if __name__ == "__main__":
    main()
