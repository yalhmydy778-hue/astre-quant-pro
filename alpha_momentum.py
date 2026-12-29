import math
import time

from collections import deque

MIN_SAMPLES = 4
MAX_HISTORY = 20
MAX_AGE = 180

STRONG_MOMENTUM = 0.005
POSITIVE_MOMENTUM = 0.002


def update_alpha_momentum(tokens, history):

    now = time.time()
    results = []

    for token in tokens:

        try:
            key = str(token["id"])
            price = float(token["price"])
            volume = float(token["volume"])
            timestamp = float(token["fetched_at"])

            if not all(math.isfinite(x) for x in (
                price, volume, timestamp
            )):
                continue

            if price <= 0 or volume < 0:
                continue

            if not 0 <= now - timestamp <= MAX_AGE:
                continue

            if key not in history:
                history[key] = deque(maxlen=MAX_HISTORY)

            rows = history[key]

            if not rows or timestamp > rows[-1][0]:
                rows.append((timestamp, price, volume))

            item = dict(token)

            item["momentum"] = 0.0
            item["acceleration"] = 0.0
            item["volume_change"] = 0.0
            item["momentum_status"] = "WARMING UP"

            if len(rows) >= MIN_SAMPLES:

                recent = list(rows)[-MIN_SAMPLES:]

                first = recent[0]
                last = recent[-1]

                momentum = last[1] / first[1] - 1

                previous_move = (
                    recent[-2][1] / recent[-3][1] - 1
                )

                latest_move = (
                    last[1] / recent[-2][1] - 1
                )

                acceleration = latest_move - previous_move

                volume_change = (
                    last[2] / first[2] - 1
                    if first[2] > 0 else 0
                )

                item["momentum"] = round(momentum * 100, 4)

                item["acceleration"] = round(
                    acceleration * 100, 4
                )

                item["volume_change"] = round(
                    volume_change * 100, 4
                )

                if momentum >= STRONG_MOMENTUM and acceleration > 0:
                    status = "STRONG"

                elif momentum >= POSITIVE_MOMENTUM:
                    status = "POSITIVE"

                elif momentum < 0:
                    status = "NEGATIVE"

                else:
                    status = "NEUTRAL"

                item["momentum_status"] = status

            results.append(item)

        except (KeyError, ValueError, TypeError):
            continue

    return sorted(
        results,
        key=lambda x: x["momentum"],
        reverse=True
    )
