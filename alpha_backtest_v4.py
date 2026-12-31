"""ASTRE QUANT PRO - Strategy V4."""

import argparse
import csv
import json

from alpha_backtest_v3 import backtest as backtest_v3


VERSION = "4.0.0"

PROFILES = {
    "conservative": {
        "momentum_min": 0.005,
        "volume_ratio": 1.005,
    },
    "balanced": {
        "momentum_min": 0.003,
        "volume_ratio": 1.001,
    },
    "active": {
        "momentum_min": 0.002,
        "volume_ratio": 1.0,
    },
}


def backtest(rows, profile="balanced", **kwargs):

    if profile not in PROFILES:
        raise ValueError("Invalid strategy profile")

    settings = {
        "capital": 10000,
        "fee": 0.001,
        "slip": 0.0005,
        "liquidity_min": 500000,
        "volume_min": 1000000,
        "position_pct": 0.01,
        "stop_loss": 0.015,
        "take_profit": 0.03,
        "max_gap_seconds": 300,
    }

    settings.update(PROFILES[profile])
    settings.update(kwargs)

    result = backtest_v3(rows, **settings)

    result["version"] = VERSION
    result["strategy"] = "v4_" + profile
    result["profile"] = profile
    result["live_trading"] = False
    result["out_of_sample_validated"] = False

    return result


def compare_profiles(rows, capital=10000):

    rows = list(rows)

    return {
        profile: backtest(
            rows,
            profile=profile,
            capital=capital,
        )
        for profile in PROFILES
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
        "--profile",
        choices=list(PROFILES) + ["all"],
        default="all",
    )

    args = parser.parse_args()

    with open(
        args.csv_file,
        newline="",
        encoding="utf-8-sig",
    ) as f:
        rows = list(csv.DictReader(f))

    if args.profile == "all":
        result = compare_profiles(
            rows,
            capital=args.capital,
        )
    else:
        result = backtest(
            rows,
            profile=args.profile,
            capital=args.capital,
        )

    print(json.dumps(
        result,
        indent=2,
        allow_nan=False,
    ))


if __name__ == "__main__":
    main()
