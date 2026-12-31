"""ASTRE Alpha Data Collector V3 - Persistent Asset Universe."""

import argparse
import csv
import json
import math
import re
import time
from pathlib import Path

from binance_alpha import alpha_scanner

BASELINE = Path(__file__).resolve().parent / "alpha_oos_baseline.json"

FIELDS = (
    "timestamp",
    "price",
    "volume",
    "liquidity",
    "change24h"
)


def load_frozen_assets(path=BASELINE):
    path = Path(path)

    if not path.is_file():
        raise RuntimeError("OOS baseline file not found")

    with path.open(encoding="utf-8") as f:
        baseline = json.load(f)

    if baseline.get("strategy") != "v51_intelligent":
        raise ValueError("Invalid baseline strategy")

    if baseline.get("live_trading") is not False:
        raise ValueError("Unsafe baseline configuration")

    assets = baseline.get("assets")

    if not isinstance(assets, list) or not assets:
        raise ValueError("Invalid frozen asset list")

    for asset in assets:
        if not isinstance(asset, str):
            raise ValueError("Invalid asset ID")

        if not re.fullmatch(r"[A-Za-z0-9_-]+", asset):
            raise ValueError("Invalid asset ID")

    if len(set(assets)) != len(assets):
        raise ValueError("Duplicate frozen assets")

    return set(assets)


def save_snapshot(tokens, directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)

    count = 0

    for token in tokens:
        try:
            key = str(token["id"])

            if not re.fullmatch(r"[A-Za-z0-9_-]+", key):
                continue

            row = dict(zip(FIELDS, (
                float(token[k]) for k in (
                    "fetched_at",
                    "price",
                    "volume",
                    "liquidity",
                    "change24h"
                )
            )))

            if not all(map(math.isfinite, row.values())):
                continue

            if (
                row["timestamp"] < 0
                or row["price"] <= 0
                or row["volume"] < 0
                or row["liquidity"] < 0
            ):
                continue

        except (
            KeyError,
            TypeError,
            ValueError,
            OverflowError
        ):
            continue

        path = directory / (key + ".csv")
        exists = path.exists() and path.stat().st_size > 0

        if exists:
            with path.open(
                newline="",
                encoding="utf-8"
            ) as f:

                reader = csv.DictReader(f)

                if tuple(reader.fieldnames or ()) != FIELDS:
                    raise ValueError(f"Invalid header: {path}")

                last = None

                for old in reader:
                    last = float(old["timestamp"])

            if last is not None and row["timestamp"] <= last:
                continue

        with path.open(
            "a",
            newline="",
            encoding="utf-8"
        ) as f:

            writer = csv.DictWriter(
                f,
                fieldnames=FIELDS
            )

            if not exists:
                writer.writeheader()

            writer.writerow(row)

        count += 1

    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)

    parser.add_argument("--directory", default="alpha_data")
    parser.add_argument("--limit", type=int, default=30)
    parser.add_argument("--interval", type=float, default=60)
    parser.add_argument("--rounds", type=int, default=10)
    parser.add_argument("--baseline", type=Path, default=BASELINE)

    args = parser.parse_args()

    if (
        args.limit < 1
        or args.rounds < 1
        or not math.isfinite(args.interval)
        or args.interval < 30
    ):
        parser.error("Invalid collection settings")

    asset_ids = load_frozen_assets(args.baseline)

    total = 0
    failed_rounds = 0
    missing_total = 0

    next_run = time.monotonic()

    print("=" * 50, flush=True)
    print("ASTRE DATA COLLECTOR V3", flush=True)
    print("MODE: OOS MARKET DATA ONLY", flush=True)
    print("LIVE TRADING: DISABLED", flush=True)
    print(f"Frozen assets: {len(asset_ids)}", flush=True)
    print("=" * 50, flush=True)

    for i in range(args.rounds):

        delay = next_run - time.monotonic()

        if delay > 0:
            time.sleep(delay)

        try:
            tokens = alpha_scanner(
                limit=args.limit,
                asset_ids=asset_ids
            )

            tokens = [
                token for token in tokens
                if str(token["id"]) in asset_ids
            ]

            if not tokens:
                raise RuntimeError("No valid frozen assets")

        except Exception as exc:
            failed_rounds += 1
            print(f"Scanner error: {exc}", flush=True)
            tokens = []

        received_ids = {
            str(token["id"]) for token in tokens
        }

        missing = asset_ids - received_ids
        missing_total += len(missing)

        if missing:
            print(
                "Missing assets: " + ", ".join(sorted(missing)),
                flush=True
            )

        count = save_snapshot(tokens, args.directory)
        total += count

        print(
            f"Round {i + 1}/{args.rounds}: "
            f"{count} rows saved | "
            f"Missing: {len(missing)}",
            flush=True
        )

        next_run += args.interval
        now = time.monotonic()

        if next_run <= now:
            skipped = math.floor(
                (now - next_run) / args.interval
            ) + 1

            next_run += skipped * args.interval

            print(
                f"Schedule overrun: {skipped} slots skipped",
                flush=True
            )

    expected = len(asset_ids) * args.rounds

    coverage = (
        100 * (expected - missing_total) / expected
        if expected else 0
    )

    print("=" * 50, flush=True)
    print("ASTRE COLLECTION V3 SUMMARY", flush=True)
    print(f"Tracked assets: {len(asset_ids)}", flush=True)
    print(f"Expected observations: {expected}", flush=True)
    print(f"Total rows saved: {total}", flush=True)
    print(f"Failed rounds: {failed_rounds}", flush=True)
    print(f"Missing observations: {missing_total}", flush=True)
    print(f"Market coverage: {coverage:.2f}%", flush=True)
    print("Live trading: False", flush=True)
    print("=" * 50, flush=True)

    if not total:
        raise SystemExit("No market data collected")


if __name__ == "__main__":
    main()
