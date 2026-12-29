# ASTRE QUANT PRO V5
# ALPHA RISK ENGINE
# PAPER TRADING ONLY

import math
import time

MIN_LIQUIDITY = 500_000
MIN_VOLUME = 1_000_000
MAX_CHANGE_24H = 25.0
MAX_DATA_AGE = 60

MIN_SCORE = 65
MAX_POSITION_PCT = 0.01
RISK_PER_TRADE = 0.0025

STOP_LOSS = 0.015
TAKE_PROFIT = 0.03


def evaluate_alpha_risk(
    tokens,
    equity=10000,
    cash=10000
):
    results = []

    equity = float(equity)
    cash = float(cash)

    if not all(
        math.isfinite(x) and x >= 0
        for x in (equity, cash)
    ):
        raise ValueError("Invalid portfolio")

    now = time.time()

    for token in tokens:
        item = dict(token)
        reasons = []

        try:
            price = float(item["price"])
            liquidity = float(item["liquidity"])
            volume = float(item["volume"])
            change = float(item["change24h"])
            score = float(item["opportunity_score"])
            ratio = float(item["volume_ratio"])
            fetched = float(item["fetched_at"])

            values = [
                price, liquidity, volume,
                change, score, ratio, fetched
            ]

            if not all(
                math.isfinite(x) for x in values
            ):
                raise ValueError("Invalid data")

            if price <= 0:
                reasons.append("INVALID PRICE")

            if not 0 <= score <= 100:
                reasons.append("INVALID SCORE")

            if not 0 <= now - fetched <= MAX_DATA_AGE:
                reasons.append("STALE DATA")

            if liquidity < MIN_LIQUIDITY:
                reasons.append("LOW LIQUIDITY")

            if volume < MIN_VOLUME:
                reasons.append("LOW VOLUME")

            if abs(change) > MAX_CHANGE_24H:
                reasons.append("EXTREME VOLATILITY")

            if item.get("liquidity_status") != "PASS":
                reasons.append("LIQUIDITY FILTER")

            if score < MIN_SCORE:
                reasons.append("LOW SCORE")

            if item.get("momentum_status") != "STRONG":
                reasons.append("WEAK MOMENTUM")

            if item.get("volume_status") not in (
                "HIGH", "STRONG"
            ):
                reasons.append("VOLUME NOT CONFIRMED")

            if ratio <= 1:
                reasons.append("NO VOLUME GROWTH")

            if item.get("fusion_signal") not in ("STRONG WATCH", "WATCH"):
                reasons.append("SIGNAL NOT CONFIRMED")

            risk_budget = equity * RISK_PER_TRADE

            position_size = min(
                equity * MAX_POSITION_PCT,
                risk_budget / STOP_LOSS,
                cash
            )

            if position_size <= 0:
                reasons.append("NO AVAILABLE CASH")

            approved = len(reasons) == 0

            item["risk_status"] = (
                "PASS" if approved else "BLOCK"
            )

            item["risk_reason"] = (
                "PAPER CANDIDATE"
                if approved
                else " | ".join(reasons)
            )

            item["position_size"] = (
                round(position_size, 2)
                if approved else 0.0
            )

            item["stop_loss_price"] = (
                price * (1 - STOP_LOSS)
                if approved else None
            )

            item["take_profit_price"] = (
                price * (1 + TAKE_PROFIT)
                if approved else None
            )

        except (
            KeyError,
            ValueError,
            TypeError,
            OverflowError
        ):
            item["risk_status"] = "BLOCK"
            item["risk_reason"] = "INVALID DATA"
            item["position_size"] = 0.0
            item["stop_loss_price"] = None
            item["take_profit_price"] = None

        results.append(item)

    return results
