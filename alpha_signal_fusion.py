import math
import time

MAX_AGE = 180

MOMENTUM_POINTS = {
    "STRONG": 45,
    "POSITIVE": 30,
    "NEUTRAL": 10,
    "NEGATIVE": 0
}

VOLUME_POINTS = {
    "STRONG": 30,
    "HIGH": 20,
    "NORMAL": 10,
    "LOW": 0
}


def fuse_alpha_signals(momentum_results, volume_results):

    now = time.time()
    results = []

    volume_map = {
        str(x["id"]): x
        for x in volume_results
        if "id" in x
    }

    for token in momentum_results:

        try:
            key = str(token["id"])
            volume = volume_map.get(key)

            if volume is None:
                continue

            if token.get("liquidity_status") != "PASS":
                continue

            if volume.get("liquidity_status") != "PASS":
                continue

            price = float(token["price"])
            timestamp = float(token["fetched_at"])
            volume_time = float(volume["fetched_at"])

            if not all(math.isfinite(x) for x in (
                price, timestamp, volume_time
            )):
                continue

            if price <= 0:
                continue

            if not 0 <= now - timestamp <= MAX_AGE:
                continue

            if not 0 <= now - volume_time <= MAX_AGE:
                continue

            if abs(timestamp - volume_time) > 60:
                continue

            momentum_status = token.get(
                "momentum_status", "WARMING UP"
            )

            volume_status = volume.get(
                "volume_status", "WARMING UP"
            )

            item = dict(token)

            item["volume_ratio"] = volume.get(
                "volume_ratio", 0
            )

            item["volume_status"] = volume_status

            if (
                momentum_status not in MOMENTUM_POINTS
                or volume_status not in VOLUME_POINTS
            ):
                item["opportunity_score"] = 0
                item["fusion_signal"] = "WARMING UP"
                results.append(item)
                continue

            score = 25

            score += MOMENTUM_POINTS[momentum_status]
            score += VOLUME_POINTS[volume_status]

            score = min(100, max(0, score))

            if momentum_status == "NEGATIVE":
                signal = "AVOID"

            elif volume_status == "LOW":
                signal = "WAIT"

            elif score >= 85:
                signal = "STRONG WATCH"

            elif score >= 65:
                signal = "WATCH"

            else:
                signal = "WAIT"

            item["opportunity_score"] = score
            item["fusion_signal"] = signal

            results.append(item)

        except (KeyError, ValueError, TypeError):
            continue

    return sorted(
        results,
        key=lambda x: x["opportunity_score"],
        reverse=True
    )
