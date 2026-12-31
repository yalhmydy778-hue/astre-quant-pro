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
from alpha_historical_data import load_historical_data


VERSION = "2.2.0"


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
