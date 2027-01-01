"""ASTRE QUANT PRO - Out-of-Sample Validation."""

import argparse
import csv
import hashlib
import json
import math
import time

from pathlib import Path
from alpha_backtest_v51 import backtest


VERSION = "1.0.0"

ROOT = Path(__file__).resolve().parent

STRATEGY_FILES = (
    "alpha_backtest_v51.py",
    "alpha_decision_engine_v51.py",
)

SETTINGS = {
    "fee": 0.001,
    "slip": 0.0005,
    "position_pct": 0.01,
    "score_min": 80,
    "confirmations_required": 2,
    "cooldown_seconds": 600,
    "window_seconds": 1800,
    "max_gap_seconds": 300,
}


def fingerprint():

    return {
        name: hashlib.sha256(
            (ROOT / name).read_bytes()
        ).hexdigest()
        for name in STRATEGY_FILES
    }


def load_data(directory):

    datasets = {}

    for path in sorted(
        Path(directory).glob("*.csv")
    ):

        with path.open(
            encoding="utf-8-sig",
            newline="",
        ) as f:

            rows = list(csv.DictReader(f))

        previous = None

        for row in rows:

            t, p, v, liq, change = (
                float(row[k])
                for k in (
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
                    previous is not None
                    and t <= previous
                )
            ):
                raise ValueError(
                    f"Invalid data: {path.name}"
                )

            previous = t

        if rows:
            datasets[path.stem] = rows

    if not datasets:
        raise ValueError("No historical data")

    return datasets


def freeze(directory, manifest, capital):

    datasets = load_data(directory)

    latest_timestamp = max(
        float(row["timestamp"])
        for rows in datasets.values()
        for row in rows
    )

    cutoff = max(
        time.time(),
        latest_timestamp,
    )

    baseline = {
        "version": VERSION,
        "strategy": "v51_intelligent",
        "cutoff_timestamp": cutoff,
        "initial_capital": capital,
        "assets": sorted(datasets),
        "settings": SETTINGS,
        "strategy_hashes": fingerprint(),
        "development_samples": sum(
            len(rows)
            for rows in datasets.values()
        ),
        "live_trading": False,
    }

    with Path(manifest).open(
        "x", encoding="utf-8"
    ) as f:

        json.dump(
            baseline,
            f,
            indent=2,
            allow_nan=False,
        )

    return baseline


def validate(directory, manifest):

    baseline = json.loads(
        Path(manifest).read_text(
            encoding="utf-8"
        )
    )

    if (
        baseline["strategy_hashes"]
        != fingerprint()
    ):
        raise ValueError(
            "Frozen strategy has changed"
        )

    if baseline["settings"] != SETTINGS:
        raise ValueError(
            "Frozen settings have changed"
        )

    datasets = load_data(directory)

    cutoff = baseline["cutoff_timestamp"]
    capital = baseline["initial_capital"]
    assets = baseline["assets"]

    allocation = capital / len(assets)

    results = []
    missing_assets = []
    timestamps = []

    for asset in assets:

        rows = [
            row
            for row in datasets.get(asset, [])
            if float(row["timestamp"]) > cutoff
        ]

        if not rows:
            missing_assets.append(asset)
            continue

        timestamps.extend(
            float(row["timestamp"])
            for row in rows
        )

        result = backtest(
            rows,
            capital=allocation,
            **SETTINGS,
        )

        result["asset"] = asset
        result["samples"] = len(rows)

        results.append(result)

    trade_log = [
        {**trade, "asset": r["asset"]}
        for r in results
        for trade in r["trade_log"]
    ]

    trade_log.sort(
        key=lambda trade: trade["exit_time"],
        reverse=True,
    )

    trades = sum(
        r["closed_trades"]
        for r in results
    )

    wins = sum(
        r["winning_trades"]
        for r in results
    )

    losses = sum(
        r["losing_trades"]
        for r in results
    )

    gross_profit = math.fsum(
        r["gross_profit"]
        for r in results
    )

    gross_loss = math.fsum(
        r["gross_loss"]
        for r in results
    )

    net_pnl = math.fsum(
        r["net_pnl"]
        for r in results
    )

    realized = math.fsum(
        r["realized_pnl"]
        for r in results
    )

    samples = sum(
        r["samples"]
        for r in results
    )

    open_positions = sum(
        int(r["open_position"])
        for r in results
    )

    gaps = sum(
        r["diagnostics"]["time_gaps"]
        for r in results
    )

    duration_days = (
        (max(timestamps) - min(timestamps))
        / 86400
        if timestamps else 0.0
    )

    profit_factor = (
        gross_profit / gross_loss
        if gross_loss > 0 else None
    )

    expectancy = (
        realized / trades
        if trades else None
    )

    checks = {
        "minimum_30_days":
            duration_days >= 30,

        "minimum_100_closed_trades":
            trades >= 100,

        "positive_net_pnl":
            net_pnl > 0,

        "positive_expectancy":
            expectancy is not None
            and expectancy > 0,

        "profit_factor_above_1_2":
            profit_factor is not None
            and profit_factor >= 1.2,

        "all_frozen_assets_present":
            not missing_assets,
    }

    return {
        "version": VERSION,
        "strategy": "v51_intelligent",
        "mode": "out_of_sample_paper",
        "live_trading": False,
        "cutoff_timestamp": cutoff,

        "assets_frozen": len(assets),
        "assets_tested": len(results),
        "missing_assets": missing_assets,

        "samples": samples,
        "duration_days": round(
            duration_days, 4
        ),

        "initial_capital": capital,
        "final_equity": round(
            capital + net_pnl, 8
        ),

        "net_pnl": round(net_pnl, 8),

        "return_pct": round(
            100 * net_pnl / capital, 8
        ),

        "realized_pnl": round(realized, 8),

        "closed_trades": trades,
        "trade_log": trade_log,
        
        "winning_trades": wins,
        "losing_trades": losses,
        "open_positions": open_positions,

        "win_rate_pct": round(
            100 * wins / trades, 4
        ) if trades else None,

        "profit_factor": round(
            profit_factor, 4
        ) if profit_factor is not None
        else None,

        "expectancy": round(
            expectancy, 8
        ) if expectancy is not None
        else None,

        "worst_asset_drawdown_pct": max(
            (
                r["max_drawdown_pct"]
                for r in results
            ),
            default=None,
        ),

        "time_gaps": gaps,

        "validation_checks": checks,

        "preliminary_checks_passed":
            all(checks.values()),

        "out_of_sample_validated": False,

        "live_trading_approved": False,
    }


def main():

    parser = argparse.ArgumentParser(
        description=__doc__
    )

    parser.add_argument(
        "mode",
        choices=["freeze", "validate"],
    )

    parser.add_argument(
        "--data",
        default="alpha_data",
    )

    parser.add_argument(
        "--manifest",
        default="alpha_oos_baseline.json",
    )

    parser.add_argument(
        "--capital",
        type=float,
        default=10000,
    )

    args = parser.parse_args()

    if (
        not math.isfinite(args.capital)
        or args.capital <= 0
    ):
        raise ValueError("Invalid capital")

    if args.mode == "freeze":

        result = freeze(
            args.data,
            args.manifest,
            args.capital,
        )

    else:

        result = validate(
            args.data,
            args.manifest,
        )

    print(json.dumps(
        result,
        indent=2,
        allow_nan=False,
    ))


if __name__ == "__main__":
    main()
