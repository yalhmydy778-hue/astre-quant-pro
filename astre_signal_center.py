"""ASTRE QUANT PRO - Signal Center V1.0."""

import csv
import json
import math
import re
import time

from pathlib import Path

from alpha_decision_engine_v51 import (
    evaluate_entry,
    MIN_HISTORY,
)

VERSION = "1.0.0"

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "alpha_data"
BASELINE = ROOT / "alpha_oos_baseline.json"


def load_baseline(path=BASELINE):

    with open(path, encoding="utf-8") as f:
        baseline = json.load(f)

    if baseline.get("strategy") != "v51_intelligent":
        raise ValueError("Invalid strategy")

    if baseline.get("live_trading") is not False:
        raise ValueError("Unsafe baseline")

    assets = baseline.get("assets", [])

    if (
        not isinstance(assets, list)
        or not assets
        or any(
            not isinstance(a, str)
            or not re.fullmatch(
                r"[A-Za-z0-9_-]+", a
            )
            for a in assets
        )
        or len(set(assets)) != len(assets)
    ):
        raise ValueError("Invalid assets")

    return baseline


def load_rows(path, cutoff):

    rows = []
    last_time = None

    with open(
        path,
        newline="",
        encoding="utf-8-sig",
    ) as f:

        for row in csv.DictReader(f):

            values = tuple(
                float(row[k])
                for k in (
                    "timestamp",
                    "price",
                    "volume",
                    "liquidity",
                    "change24h",
                )
            )

            t, p, v, liq, change = values

            if (
                not all(map(math.isfinite, values))
                or t < 0
                or p <= 0
                or v < 0
                or liq < 0
                or (
                    last_time is not None
                    and t <= last_time
                )
            ):
                raise ValueError("Invalid market data")

            last_time = t

            if t > cutoff:
                rows.append(values)

    return rows


def analyze_asset(
    asset,
    rows,
    settings,
    now=None,
    stale_seconds=1200,
):

    now = time.time() if now is None else now

    window = float(
        settings.get("window_seconds", 1800)
    )

    max_gap = float(
        settings.get("max_gap_seconds", 300)
    )

    score_min = float(
        settings.get("score_min", 80)
    )

    required = int(
        settings.get("confirmations_required", 2)
    )

    result = {
        "asset": asset,
        "decision": "WAIT",
        "score": None,
        "reason": "no_data",
        "confirmations": 0,
        "confirmations_required": required,
        "history_size": 0,
        "failed_filters": [],
        "components": {},
        "live_trading": False,
        "execution_allowed": False,
    }

    if not rows:
        return result

    t, p, v, liq, change = rows[-1]

    age = now - t

    result.update({
        "timestamp": t,
        "price": p,
        "volume": v,
        "liquidity": liq,
        "change24h": change,
        "data_age_seconds": round(age, 2),
    })

    if age < 0:
        result["reason"] = "future_data"
        return result

    if age > stale_seconds:
        result["reason"] = "stale_data"
        return result

    history = []
    confirmations = 0
    previous_time = None
    decision = {}

    entry_settings = {
        key: settings[key]
        for key in (
            "momentum_min",
            "volume_ratio",
            "liquidity_min",
            "volume_min",
            "volatility_max",
            "change_max",
        )
        if key in settings
    }

    for t, p, v, liq, change in rows:

        if (
            previous_time is not None
            and t - previous_time > max_gap
        ):
            history.clear()
            confirmations = 0

        history.append((t, p, v))

        history = [
            x for x in history[-30:]
            if t - x[0] <= window
        ]

        decision = evaluate_entry(
            history=history,
            liquidity=liq,
            change24h=change,
            score_min=score_min,
            **entry_settings,
        )

        if decision["decision"] == "BUY":
            confirmations = min(
                confirmations + 1,
                required,
            )
        else:
            confirmations = 0

        previous_time = t

    result.update({
        "score": decision.get("score"),
        "reason": decision.get("reason"),
        "history_size": len(history),
        "confirmations": confirmations,
        "failed_filters": decision.get(
            "failed_filters", []
        ),
        "components": decision.get(
            "components", {}
        ),
        "momentum": decision.get("momentum"),
        "acceleration": decision.get("acceleration"),
        "volatility": decision.get("volatility"),
        "relative_volume": decision.get(
            "relative_volume"
        ),
    })

    if len(history) < MIN_HISTORY:

        result["reason"] = "warmup"

    elif decision["decision"] == "BUY":

        if confirmations >= required:

            result["decision"] = "BUY_CANDIDATE"
            result["reason"] = "entry_filters_passed"

        else:

            result["reason"] = "confirmation_wait"

    return result


def scan_signals(
    data_path=DATA,
    baseline_path=BASELINE,
    now=None,
):

    baseline = load_baseline(baseline_path)

    settings = baseline["settings"]

    cutoff = float(
        baseline["cutoff_timestamp"]
    )

    now = time.time() if now is None else now

    signals = []

    for asset in baseline["assets"]:

        path = Path(data_path) / f"{asset}.csv"

        try:

            rows = load_rows(path, cutoff)

            result = analyze_asset(
                asset,
                rows,
                settings,
                now=now,
            )

        except (
            OSError,
            ValueError,
            TypeError,
            KeyError,
            ArithmeticError,
        ):

            result = {
                "asset": asset,
                "decision": "WAIT",
                "score": None,
                "reason": "data_unavailable",
                "live_trading": False,
                "execution_allowed": False,
            }

        signals.append(result)

    signals.sort(
        key=lambda x: (
            x["decision"] == "BUY_CANDIDATE",
            x["score"]
            if x["score"] is not None
            else -1,
        ),
        reverse=True,
    )

    return {
        "version": VERSION,
        "strategy": "v51_intelligent",
        "mode": "signal_monitoring",
        "live_trading": False,
        "execution_allowed": False,
        "generated_at": now,
        "assets_total": len(signals),
        "buy_candidates": sum(
            s["decision"] == "BUY_CANDIDATE"
            for s in signals
        ),
        "waiting": sum(
            s["decision"] == "WAIT"
            for s in signals
        ),
        "signals": signals,
    }


if __name__ == "__main__":

    print(json.dumps(
        scan_signals(),
        indent=2,
        allow_nan=False,
    ))
