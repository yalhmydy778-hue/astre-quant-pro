"""ASTRE QUANT PRO - Historical Data Quality Diagnostics."""

import argparse
import csv
import json
import math

from collections import Counter
from pathlib import Path
from statistics import median


VERSION = "1.0.0"


def inspect_asset(path):

    timestamps = []

    with path.open(
        newline="",
        encoding="utf-8-sig",
    ) as f:

        for row in csv.DictReader(f):

            t = float(row["timestamp"])

            if not math.isfinite(t) or t < 0:
                raise ValueError(
                    f"Invalid timestamp: {path}"
                )

            if timestamps and t <= timestamps[-1]:
                raise ValueError(
                    f"Unordered timestamps: {path}"
                )

            timestamps.append(t)

    intervals = [
        b - a
        for a, b in zip(
            timestamps[:-1],
            timestamps[1:]
        )
    ]

    gap_buckets = Counter({
        "up_to_90_seconds": 0,
        "91_to_180_seconds": 0,
        "181_to_300_seconds": 0,
        "301_to_600_seconds": 0,
        "601_to_900_seconds": 0,
        "over_900_seconds": 0,
    })

    for gap in intervals:

        if gap <= 90:
            gap_buckets["up_to_90_seconds"] += 1

        elif gap <= 180:
            gap_buckets["91_to_180_seconds"] += 1

        elif gap <= 300:
            gap_buckets["181_to_300_seconds"] += 1

        elif gap <= 600:
            gap_buckets["301_to_600_seconds"] += 1

        elif gap <= 900:
            gap_buckets["601_to_900_seconds"] += 1

        else:
            gap_buckets["over_900_seconds"] += 1

    readiness = {}

    for max_gap in (180, 300, 420, 600, 900):

        history = []

        ready_6 = 0
        ready_8 = 0
        ready_10 = 0
        ready_12 = 0

        longest_history = 0
        resets = 0
        previous = None

        for t in timestamps:

            if (
                previous is not None
                and t - previous > max_gap
            ):
                history.clear()
                resets += 1

            history.append(t)

            history = [
                x for x in history[-30:]
                if t - x <= 1800
            ]

            size = len(history)

            longest_history = max(
                longest_history, size
            )

            ready_6 += int(size >= 6)
            ready_8 += int(size >= 8)
            ready_10 += int(size >= 10)
            ready_12 += int(size >= 12)

            previous = t

        readiness[str(max_gap)] = {
            "resets": resets,
            "longest_history": longest_history,
            "ready_6": ready_6,
            "ready_8": ready_8,
            "ready_10": ready_10,
            "ready_12": ready_12,
        }

    return {
        "asset": path.stem,
        "samples": len(timestamps),

        "median_interval_seconds": round(
            median(intervals), 2
        ) if intervals else None,

        "maximum_gap_seconds": round(
            max(intervals), 2
        ) if intervals else None,

        "gap_buckets": dict(gap_buckets),
        "readiness": readiness,
    }


def analyze(directory):

    paths = sorted(
        Path(directory).glob("*.csv")
    )

    if not paths:
        raise ValueError("No CSV files found")

    results = [
        inspect_asset(path)
        for path in paths
    ]

    total_samples = sum(
        r["samples"] for r in results
    )

    if not total_samples:
        raise ValueError("No historical samples")

    gaps = Counter()

    for result in results:
        gaps.update(result["gap_buckets"])

    readiness_summary = {}

    for max_gap in (180, 300, 420, 600, 900):

        key = str(max_gap)

        summary = {}

        for minimum in (6, 8, 10, 12):

            field = f"ready_{minimum}"

            ready = sum(
                r["readiness"][key][field]
                for r in results
            )

            summary[field] = ready

            summary[field + "_pct"] = round(
                100 * ready / total_samples, 2
            )

        summary["resets"] = sum(
            r["readiness"][key]["resets"]
            for r in results
        )

        summary["longest_history"] = max(
            r["readiness"][key]["longest_history"]
            for r in results
        )

        readiness_summary[key] = summary

    return {
        "system": "ASTRE QUANT PRO",
        "version": VERSION,
        "mode": "data_quality_diagnostics",
        "live_trading": False,
        "assets": len(results),
        "total_samples": total_samples,
        "window_seconds": 1800,
        "gap_distribution": dict(gaps),
        "readiness_summary": readiness_summary,
        "assets_detail": results,
    }


def main():

    parser = argparse.ArgumentParser(
        description=__doc__
    )

    parser.add_argument(
        "directory",
        nargs="?",
        default="alpha_data",
    )

    args = parser.parse_args()

    report = analyze(args.directory)

    print(json.dumps(
        report,
        indent=2,
        allow_nan=False,
    ))


if __name__ == "__main__":
    main()
