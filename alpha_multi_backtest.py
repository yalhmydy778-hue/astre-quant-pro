"""ASTRE Multi Backtest - Safe Weighted Win Rate."""

import argparse
import json
import math
from pathlib import Path

from alpha_backtest import backtest
from alpha_historical_data import load_historical_data


def multi_backtest(
    directory,
    capital=10000,
    fee=0.001,
    slip=0.0005
):
    if (
        not all(math.isfinite(x) for x in (capital, fee, slip))
        or capital <= 0
        or not 0 <= fee < 1
        or not 0 <= slip < 1
    ):
        raise ValueError("Invalid capital or costs")

    paths = sorted(Path(directory).glob("*.csv"))

    if not paths:
        raise ValueError("No CSV files found")

    datasets = [
        (p.stem, load_historical_data(p))
        for p in paths
    ]

    allocation = capital / len(datasets)
    results = []

    for asset, rows in datasets:

        result = backtest(
            rows,
            capital=allocation,
            fee=fee,
            slip=slip
        )

        results.append({
            "asset": asset,
            "samples": len(rows),
            **result
        })

    equity = math.fsum(
        r["final_equity"] for r in results
    )

    trades = sum(
        r["closed_trades"] for r in results
    )

    weighted_values = []

    for r in results:

        closed = r["closed_trades"]
        rate = r["win_rate_pct"]

        if closed == 0:
            continue

        if (
            rate is None
            or not math.isfinite(rate)
            or not 0 <= rate <= 100
        ):
            raise ValueError(
                f"Invalid win rate for {r['asset']}"
            )

        weighted_values.append(rate * closed)

    weighted_win_rate = (
        math.fsum(weighted_values) / trades
        if trades > 0
        else None
    )

    return {
        "mode": "independent_equal_capital",
        "assets": len(results),
        "initial_capital": capital,
        "final_equity": equity,
        "net_pnl": equity - capital,
        "return_pct": 100 * (equity / capital - 1),
        "realized_pnl": math.fsum(
            r["realized_pnl"] for r in results
        ),
        "closed_trades": trades,
        "weighted_win_rate_pct": weighted_win_rate,
        "worst_asset_drawdown_pct": max(
            r["max_drawdown_pct"] for r in results
        ),
        "results": results
    }


def main():

    parser = argparse.ArgumentParser(
        description=__doc__
    )

    parser.add_argument("directory")
    parser.add_argument(
        "--capital", type=float, default=10000
    )
    parser.add_argument(
        "--fee", type=float, default=0.001
    )
    parser.add_argument(
        "--slip", type=float, default=0.0005
    )

    args = parser.parse_args()

    report = multi_backtest(
        args.directory,
        args.capital,
        args.fee,
        args.slip
    )

    print(json.dumps(
        report,
        indent=2,
        allow_nan=False
    ))


if __name__ == "__main__":
    main()
