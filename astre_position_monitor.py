"""ASTRE QUANT PRO - Position Monitor."""

import json
import math
from pathlib import Path

from alpha_backtest_v51 import backtest
from alpha_out_of_sample import (
    fingerprint,
    load_data,
    SETTINGS,
)


ROOT = Path(__file__).resolve().parent

VERSION = "1.0.0"


def monitor_positions(
    data_path=ROOT / "alpha_data",
    baseline_path=ROOT / "alpha_oos_baseline.json",
):

    baseline = json.loads(
        Path(baseline_path).read_text(
            encoding="utf-8"
        )
    )

    if baseline["strategy_hashes"] != fingerprint():
        raise ValueError("Frozen strategy has changed")

    if baseline["settings"] != SETTINGS:
        raise ValueError("Frozen settings have changed")

    if baseline.get("live_trading") is not False:
        raise ValueError("Unsafe baseline mode")

    assets = baseline["assets"]
    capital = float(baseline["initial_capital"])
    cutoff = float(baseline["cutoff_timestamp"])

    if (
        not assets
        or len(set(assets)) != len(assets)
        or not math.isfinite(capital)
        or capital <= 0
        or not math.isfinite(cutoff)
    ):
        raise ValueError("Invalid baseline")

    allocation = capital / len(assets)

    datasets = load_data(data_path)

    positions = []
    missing = []
    tested = 0

    for asset in assets:

        rows = [
            row
            for row in datasets.get(asset, [])
            if float(row["timestamp"]) > cutoff
        ]

        if not rows:
            missing.append(asset)
            continue

        result = backtest(
            rows,
            capital=allocation,
            **SETTINGS,
        )

        tested += 1

        if not result["open_position"]:
            continue

        latest = rows[-1]

        unrealized = (
            result["net_pnl"]
            - result["realized_pnl"]
        )

        positions.append({
            "asset": asset,
            "status": "OPEN",
            "market_price": float(latest["price"]),
            "timestamp": float(latest["timestamp"]),
            "unrealized_pnl": round(unrealized, 8),
            "pending_signal": result["pending_signal"],
            "allocated_capital": allocation,
            "position_value": None,
            "entry_price": None,
            "quantity": None,
        })

    return {
        "version": VERSION,
        "strategy": "v51_intelligent",
        "mode": "paper_position_monitor",
        "live_trading": False,
        "assets_frozen": len(assets),
        "assets_tested": tested,
        "missing_assets": missing,
        "open_positions": len(positions),
        "positions": positions,
        "total_unrealized_pnl": round(
            math.fsum(
                p["unrealized_pnl"]
                for p in positions
            ),
            8,
        ),
        "strategy_integrity": True,
        "position_details_complete": False,
    }


if __name__ == "__main__":

    print(json.dumps(
        monitor_positions(),
        indent=2,
        allow_nan=False,
    ))
