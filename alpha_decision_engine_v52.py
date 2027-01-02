"""ASTRE QUANT PRO - Intelligent Decision Engine V5.2."""

import math

from statistics import median, pstdev


VERSION = "5.2.0"

LIVE_TRADING = False

MIN_HISTORY = 8
MAX_HISTORY = 12

WEIGHTS = {
    "trend": 25,
    "momentum": 20,
    "persistence": 20,
    "volume": 10,
    "liquidity": 10,
    "volatility": 10,
    "market": 5,
}


def clamp(value):
    return max(0.0, min(1.0, value))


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
    market_strength=None,
    max_gap_seconds=300,
    data_fresh=False,
    fee=0.001,
    slip=0.0005,
):

    settings = (
        liquidity,
        change24h,
        momentum_min,
        volume_ratio,
        liquidity_min,
        volume_min,
        volatility_max,
        change_max,
        score_min,
        max_gap_seconds,
        fee,
        slip,
    )

    if not all(map(math.isfinite, settings)):
        raise ValueError("Invalid settings")

    if (
        liquidity < 0
        or momentum_min <= 0
        or volume_ratio <= 0
        or liquidity_min <= 0
        or volume_min < 0
        or volatility_max <= 0
        or change_max <= 0
        or not 0 <= score_min <= 100
        or max_gap_seconds <= 0
        or not 0 <= fee < 1
        or not 0 <= slip < 1
        or not isinstance(data_fresh, bool)
    ):
        raise ValueError("Invalid entry settings")

    if market_strength is not None:

        if (
            not math.isfinite(market_strength)
            or not 0 <= market_strength <= 1
        ):
            raise ValueError("Invalid market strength")

    history = list(history)[-MAX_HISTORY:]

    if len(history) < MIN_HISTORY:

        return {
            "version": VERSION,
            "decision": "WAIT",
            "score": 0.0,
            "reason": "warmup",
            "history_size": len(history),
            "live_trading": False,
        }

    times = [float(x[0]) for x in history]
    prices = [float(x[1]) for x in history]
    volumes = [float(x[2]) for x in history]

    if (
        not all(map(
            math.isfinite,
            times + prices + volumes
        ))
        or min(times) < 0
        or min(prices) <= 0
        or min(volumes) < 0
        or any(
            b <= a
            for a, b in zip(times, times[1:])
        )
    ):
        raise ValueError("Invalid market data")

    price = prices[-1]
    volume = volumes[-1]

    fast_ma = sum(prices[-3:]) / 3
    slow_ma = sum(prices[-6:]) / 6
    long_ma = sum(prices) / len(prices)

    momentum = price / prices[-4] - 1

    medium_momentum = (
        price / prices[-7] - 1
    )

    acceleration = (
        price / prices[-2]
        - prices[-2] / prices[-3]
    )

    returns = [
        b / a - 1
        for a, b in zip(
            prices[:-1],
            prices[1:]
        )
    ]

    volatility = pstdev(returns)

    recent_returns = returns[-6:]

    persistence = (
        sum(r > 0 for r in recent_returns)
        / len(recent_returns)
    )

    total_movement = math.fsum(
        abs(r) for r in recent_returns
    )

    efficiency = (
        clamp(
            math.fsum(recent_returns)
            / total_movement
        )
        if total_movement > 0
        else 0.0
    )

    baseline = median(volumes[:-1])

    relative_volume = (
        volume / baseline
        if baseline > 0
        else 0.0
    )

    trend_strength = (
        fast_ma / slow_ma - 1
    )

    price_extension = (
        price / fast_ma - 1
    )

    largest_gap = max(
        b - a
        for a, b in zip(
            times[:-1],
            times[1:]
        )
    )

    trading_cost = (
        1 - (
            (1 - slip) * (1 - fee)
            / ((1 + slip) * (1 + fee))
        )
    )

    momentum_floor = max(
        momentum_min,
        trading_cost * 1.5,
    )

    market_component = (
        market_strength
        if market_strength is not None
        else 0.0
    )

    components = {

        "trend": 25 * clamp(
            trend_strength
            / (momentum_min * 1.5)
        ),

        "momentum": 20 * clamp(
            momentum
            / (momentum_floor * 1.5)
        ),

        "persistence": 20 * (
            0.6 * persistence
            + 0.4 * efficiency
        ),

        "volume": 10 * clamp(
            relative_volume
            / (volume_ratio * 1.01)
        ),

        "liquidity": 10 * clamp(
            liquidity
            / (liquidity_min * 2)
        ),

        "volatility": 10 * clamp(
            1 - volatility / volatility_max
        ),

        "market": 5 * market_component,
    }

    score = math.fsum(
        components.values()
    )

    filters = {

        "fresh_data":
            data_fresh,

        "continuous_data":
            largest_gap <= max_gap_seconds,

        "uptrend":
            price > fast_ma > slow_ma > long_ma,

        "positive_momentum":
            momentum >= momentum_floor,

        "medium_momentum":
            medium_momentum > 0,

        "trend_persistence":
            persistence >= 0.5,

        "trend_efficiency":
            efficiency >= 0.4,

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
            price_extension <= 0.008,

        "no_single_spike":
            returns[-1] <= 0.012,

        "market_available":
            market_strength is not None,

        "market_regime":
            market_strength is not None
            and market_strength >= 0.45,
    }

    failed = [
        name
        for name, passed in filters.items()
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

        "version": VERSION,
        "live_trading": False,

        "decision": decision,
        "reason": reason,
        "score": round(score, 4),

        "components": components,
        "failed_filters": failed,

        "momentum": momentum,
        "medium_momentum": medium_momentum,
        "acceleration": acceleration,

        "volatility": volatility,
        "relative_volume": relative_volume,

        "persistence": persistence,
        "trend_efficiency": efficiency,

        "market_strength": market_strength,
        "largest_gap_seconds": largest_gap,

        "price_extension": price_extension,
        "estimated_trading_cost": trading_cost,

        "stop_loss": adaptive_stop(volatility),

        "history_size": len(history),
    }


def evaluate_exit(
    price,
    entry,
    peak_price,
    stop_loss,
    momentum,
    trend_weak=False,
    fee=0.001,
    slip=0.0005,
    weakness_count=0,
    reversal_confirmations=2,
):

    values = (
        price,
        entry,
        peak_price,
        stop_loss,
        momentum,
        fee,
        slip,
        weakness_count,
        reversal_confirmations,
    )

    if not all(map(math.isfinite, values)):
        raise ValueError("Invalid exit data")

    if (
        min(price, entry, peak_price) <= 0
        or not 0 < stop_loss < 1
        or not 0 <= fee < 1
        or not 0 <= slip < 1
        or weakness_count < 0
        or int(weakness_count) != weakness_count
        or reversal_confirmations < 1
        or int(reversal_confirmations)
        != reversal_confirmations
        or not isinstance(trend_weak, bool)
    ):
        raise ValueError("Invalid exit settings")

    peak_price = max(
        peak_price,
        price,
        entry,
    )

    exit_factor = (
        (1 - slip) * (1 - fee)
    )

    entry_cost = entry * (1 + fee)

    net_gain = (
        price * exit_factor
        / entry_cost - 1
    )

    peak_gain = (
        peak_price * exit_factor
        / entry_cost - 1
    )

    breakeven_price = (
        entry_cost / exit_factor
    )

    hard_stop = entry * (
        1 - stop_loss
    )

    trailing_distance = max(
        0.004,
        stop_loss * 0.5,
    )

    trailing_stop = peak_price * (
        1 - trailing_distance
    )

    if peak_gain >= 0.012:

        trailing_stop = max(
            trailing_stop,
            breakeven_price * 1.001,
        )

    if trend_weak and momentum < 0:

        weakness_count += 1

    else:

        weakness_count = 0

    if price <= hard_stop:

        decision = "SELL"
        reason = "adaptive_stop_loss"

    elif (
        peak_gain >= 0.012
        and price <= trailing_stop
    ):

        decision = "SELL"
        reason = "trailing_profit"

    elif (
        peak_gain >= 0.008
        and net_gain <= 0.001
    ):

        decision = "SELL"
        reason = "profit_protection"

    elif (
        weakness_count
        >= reversal_confirmations
    ):

        decision = "SELL"
        reason = "confirmed_trend_reversal"

    else:

        decision = "HOLD"
        reason = "position_active"

    return {

        "version": VERSION,
        "live_trading": False,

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

        "breakeven_price": breakeven_price,
        "weakness_count": weakness_count,
    }
