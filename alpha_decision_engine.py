"""ASTRE QUANT PRO - Intelligent Decision Engine V5."""

import math

from statistics import median, pstdev


VERSION = "5.0.0"

WEIGHTS = {
    "trend": 25,
    "momentum": 20,
    "volume": 15,
    "acceleration": 15,
    "liquidity": 15,
    "volatility": 10,
}


def clamp(value):
    return max(0.0, min(1.0, value))


def evaluate_entry(
    history,
    liquidity,
    change24h,
    momentum_min=0.003,
    volume_ratio=1.001,
    liquidity_min=500000,
    volume_min=1000000,
    volatility_max=0.015,
    change_max=25,
    score_min=80,
):

    settings = (
        liquidity, change24h,
        momentum_min, volume_ratio,
        liquidity_min, volume_min,
        volatility_max, change_max,
        score_min,
    )

    if not all(map(math.isfinite, settings)):
        raise ValueError("Invalid settings")

    if (
        momentum_min <= 0
        or volume_ratio <= 0
        or liquidity_min <= 0
        or volume_min < 0
        or volatility_max <= 0
        or change_max <= 0
        or liquidity < 0
        or not 0 <= score_min <= 100
    ):
        raise ValueError("Invalid settings")

    history = list(history)

    if len(history) < 12:
        return {
            "decision": "WAIT",
            "score": 0.0,
            "reason": "warmup",
        }

    prices = [float(x[1]) for x in history]
    volumes = [float(x[2]) for x in history]

    if (
        not all(map(math.isfinite, prices + volumes))
        or min(prices) <= 0
        or min(volumes) < 0
    ):
        raise ValueError("Invalid market data")

    price = prices[-1]
    volume = volumes[-1]

    fast_ma = sum(prices[-3:]) / 3
    slow_ma = sum(prices[-6:]) / 6
    long_ma = sum(prices[-12:]) / 12

    momentum = price / prices[-4] - 1

    acceleration = (
        price / prices[-2]
        - prices[-2] / prices[-3]
    )

    returns = [
        b / a - 1
        for a, b in zip(
            prices[-12:-1],
            prices[-11:]
        )
    ]

    volatility = pstdev(returns)

    baseline = median(volumes[:-1])

    relative_volume = (
        volume / baseline
        if baseline > 0 else 0.0
    )

    trend_strength = clamp(
        (fast_ma / slow_ma - 1)
        / momentum_min
    )

    components = {
        "trend": 25 * trend_strength,

        "momentum": 20 * clamp(
            momentum / momentum_min
        ),

        "volume": 15 * clamp(
            relative_volume / volume_ratio
        ),

        "acceleration": 15 * clamp(
            acceleration / momentum_min
        ),

        "liquidity": 15 * clamp(
            liquidity / liquidity_min
        ),

        "volatility": 10 * clamp(
            1 - volatility / volatility_max
        ),
    }

    score = sum(components.values())

    # Mandatory safety filters.

    filters = {
        "uptrend":
            price > fast_ma > slow_ma > long_ma,

        "positive_momentum":
            momentum >= momentum_min,

        "liquidity":
            liquidity >= liquidity_min,

        "minimum_volume":
            volume >= volume_min,

        "volume_confirmation":
            baseline > 0
            and relative_volume >= volume_ratio,

        "volatility":
            volatility <= volatility_max,

        "daily_change":
            abs(change24h) <= change_max,

        "no_price_chasing":
            price / fast_ma - 1 <= 0.01,
    }

    failed = [
        name for name, passed in filters.items()
        if not passed
    ]

    if failed:
        decision = "WAIT"
        reason = "risk_filter"

    elif score >= score_min:
        decision = "BUY"
        reason = "qualified_entry"

    else:
        decision = "WAIT"
        reason = "insufficient_score"

    return {
        "decision": decision,
        "score": round(score, 4),
        "reason": reason,
        "components": components,
        "failed_filters": failed,
        "momentum": momentum,
        "acceleration": acceleration,
        "volatility": volatility,
        "relative_volume": relative_volume,
    }


def adaptive_stop(volatility):

    if (
        not math.isfinite(volatility)
        or volatility < 0
    ):
        raise ValueError("Invalid volatility")

    return max(
        0.008,
        min(0.025, volatility * 2.5)
    )


def evaluate_exit(
    price,
    entry,
    peak_price,
    stop_loss,
    momentum,
    trend_weak=False,
    fee=0.001,
    slip=0.0005,
):

    values = (
        price, entry, peak_price,
        stop_loss, momentum, fee, slip,
    )

    if not all(map(math.isfinite, values)):
        raise ValueError("Invalid exit data")

    if (
        min(price, entry, peak_price) <= 0
        or not 0 < stop_loss < 1
        or not 0 <= fee < 1
        or not 0 <= slip < 1
    ):
        raise ValueError("Invalid exit settings")

    peak_price = max(
        peak_price, price, entry
    )

    net_gain = (
        price * (1 - slip) * (1 - fee)
        / (entry * (1 + fee))
        - 1
    )

    peak_gain = (
        peak_price * (1 - slip) * (1 - fee)
        / (entry * (1 + fee))
        - 1
    )

    hard_stop = entry * (1 - stop_loss)

    trailing_stop = peak_price * (
        1 - max(0.004, stop_loss * 0.5)
    )

    if price <= hard_stop:
        decision = "SELL"
        reason = "adaptive_stop_loss"

    elif (
        peak_gain >= 0.012
        and price <= trailing_stop
    ):
        decision = "SELL"
        reason = "trailing_profit"

    elif trend_weak and momentum < 0:
        decision = "SELL"
        reason = "trend_reversal"

    else:
        decision = "HOLD"
        reason = "position_active"

    return {
        "decision": decision,
        "reason": reason,
        "net_gain_pct": round(
            net_gain * 100, 4
        ),
        "peak_gain_pct": round(
            peak_gain * 100, 4
        ),
        "peak_price": peak_price,
        "hard_stop": hard_stop,
        "trailing_stop": trailing_stop,
    }
