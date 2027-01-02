"""ASTRE Alpha Data Collector V4."""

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


def read_last_timestamp(path):
    path = Path(path)

    if not path.exists() or path.stat().st_size == 0:
        return None

    last = None

    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)

        if tuple(reader.fieldnames or ()) != FIELDS:
            raise ValueError(f"Invalid header: {path}")

        for row in reader:
            timestamp = float(row["timestamp"])

            if not math.isfinite(timestamp) or timestamp < 0:
                raise ValueError(f"Invalid timestamp: {path}")

            if last is not None and timestamp <= last:
                raise ValueError(f"Unordered timestamps: {path}")

            last = timestamp

    return last


def save_snapshot(
    tokens,
    directory,
    last_timestamps=None,
    diagnostics=None
):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)

    if last_timestamps is None:
        last_timestamps = {}

    if diagnostics is None:
        diagnostics = {}

    count = 0

    for token in tokens:
        try:
            key = str(token["id"])

            if not re.fullmatch(r"[A-Za-z0-9_-]+", key):
                raise ValueError("Invalid asset ID")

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
                raise ValueError("Non-finite data")

            if (
                row["timestamp"] < 0
                or row["price"] <= 0
                or row["volume"] < 0
                or row["liquidity"] < 0
            ):
                raise ValueError("Invalid market data")

        except (
            KeyError,
            TypeError,
            ValueError,
            OverflowError
        ):
            diagnostics["invalid_rows"] = (
                diagnostics.get("invalid_rows", 0) + 1
            )
            continue

        path = directory / (key + ".csv")

        exists = (
            path.exists()
            and path.stat().st_size > 0
        )

        cache_key = path.resolve()

        if cache_key not in last_timestamps:
            last_timestamps[cache_key] = read_last_timestamp(path)

        last = last_timestamps[cache_key]

        if last is not None and row["timestamp"] <= last:
            diagnostics["duplicate_or_old"] = (
                diagnostics.get("duplicate_or_old", 0) + 1
            )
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

        if last is not None:
            gap = row["timestamp"] - last

            diagnostics["max_gap_seconds"] = max(
                diagnostics.get("max_gap_seconds", 0),
                gap
            )

            if gap > 300:
                diagnostics["gaps_over_300"] = (
                    diagnostics.get("gaps_over_300", 0) + 1
                )

        last_timestamps[cache_key] = row["timestamp"]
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

    last_timestamps = {}

    diagnostics = {
        "invalid_rows": 0,
        "duplicate_or_old": 0,
        "gaps_over_300": 0,
        "max_gap_seconds": 0
    }

    total = 0
    failed_rounds = 0
    missing_total = 0
    skipped_total = 0
    late_rounds = 0
    max_delay = 0

    next_run = time.monotonic()

    print("=" * 50, flush=True)
    print("ASTRE DATA COLLECTOR V4", flush=True)
    print("MODE: OOS MARKET DATA ONLY", flush=True)
    print("LIVE TRADING: DISABLED", flush=True)
    print(f"Frozen assets: {len(asset_ids)}", flush=True)
    print("=" * 50, flush=True)

    for i in range(args.rounds):

        delay = next_run - time.monotonic()

        if delay > 0:
            time.sleep(delay)

        started = time.monotonic()
        lateness = max(0, started - next_run)
        max_delay = max(max_delay, lateness)

        if lateness > 5:
            late_rounds += 1

        try:
            tokens = alpha_scanner(
                limit=args.limit,
                asset_ids=asset_ids
            )

            unique_tokens = {}

            for token in tokens:
                key = str(token["id"])

                if key in asset_ids:
                    unique_tokens[key] = token

            tokens = list(unique_tokens.values())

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

        count = save_snapshot(
            tokens,
            args.directory,
            last_timestamps,
            diagnostics
        )

        total += count

        elapsed = time.monotonic() - started

        print(
            f"Round {i + 1}/{args.rounds}: "
            f"{count} rows saved | "
            f"Missing: {len(missing)} | "
            f"Elapsed: {elapsed:.3f}s | "
            f"Delay: {lateness:.3f}s",
            flush=True
        )

        if i + 1 < args.rounds:
            next_run += args.interval
            now = time.monotonic()

            if next_run <= now:
                skipped = math.floor(
                    (now - next_run) / args.interval
                ) + 1

                next_run += skipped * args.interval
                skipped_total += skipped

                print(
                    f"Schedule overrun: {skipped} slots skipped",
                    flush=True
                )

    expected = len(asset_ids) * args.rounds

    received_coverage = (
        100 * (expected - missing_total) / expected
        if expected else 0
    )

    saved_coverage = (
        100 * total / expected
        if expected else 0
    )

    scheduled_expected = (
        len(asset_ids) * (args.rounds + skipped_total)
    )

    schedule_coverage = (
        100 * total / scheduled_expected
        if scheduled_expected else 0
    )

    print("=" * 50, flush=True)
    print("ASTRE COLLECTION V4 SUMMARY", flush=True)
    print(f"Tracked assets: {len(asset_ids)}", flush=True)
    print(f"Expected observations: {expected}", flush=True)
    print(f"Total rows saved: {total}", flush=True)
    print(f"Failed rounds: {failed_rounds}", flush=True)
    print(f"Missing observations: {missing_total}", flush=True)
    print(f"Received coverage: {received_coverage:.2f}%", flush=True)
    print(f"Saved coverage: {saved_coverage:.2f}%", flush=True)
    print(f"Schedule coverage: {schedule_coverage:.2f}%", flush=True)
    print(f"Market coverage: {saved_coverage:.2f}%", flush=True)
    print(f"Late rounds: {late_rounds}", flush=True)
    print(f"Skipped slots: {skipped_total}", flush=True)
    print(f"Maximum delay: {max_delay:.3f}s", flush=True)
    print(f"Invalid rows: {diagnostics['invalid_rows']}", flush=True)
    print(f"Duplicate or old: {diagnostics['duplicate_or_old']}", flush=True)
    print(f"Gaps over 300s: {diagnostics['gaps_over_300']}", flush=True)
    print(f"Maximum gap: {diagnostics['max_gap_seconds']:.2f}s", flush=True)
    print("Live trading: False", flush=True)
    print("=" * 50, flush=True)

    if not total:
        raise SystemExit("No market data collected")


if __name__ == "__main__":
    main()
