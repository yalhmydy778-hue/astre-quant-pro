import math
import time
import statistics
from collections import deque

MIN_SAMPLES = 5
MAX_HISTORY = 30
MAX_AGE = 180
HISTORY_WINDOW = 1800

HIGH_VOLUME = 1.10
STRONG_VOLUME = 1.25


def update_alpha_volume(tokens, history):

    now = time.time()
    results = []

    for token in tokens:

        try:
            key = str(token["id"])
            volume = float(token["volume"])
            timestamp = float(token["fetched_at"])

            if not all(math.isfinite(x) for x in (
                volume, timestamp
            )):
                continue

            if volume <= 0:
                continue

            if not 0 <= now - timestamp <= MAX_AGE:
                continue

            if key not in history:
                history[key] = deque(maxlen=MAX_HISTORY)

            rows = history[key]

            while rows and now - rows[0][0] > HISTORY_WINDOW:
                rows.popleft()

            if rows and timestamp < rows[-1][0]:
                continue

            if not rows or timestamp > rows[-1][0]:
                rows.append((timestamp, volume))

            item = dict(token)

            item["volume_ratio"] = 0.0
            item["volume_growth_pct"] = 0.0
            item["volume_samples"] = len(rows)
            item["volume_status"] = "WARMING UP"

            if len(rows) >= MIN_SAMPLES:

                baseline = statistics.median(
                    r[1] for r in list(rows)[:-1]
                )

                if baseline > 0:

                    ratio = volume / baseline
                    growth = (ratio - 1) * 100

                    item["volume_ratio"] = round(ratio, 4)
                    item["volume_growth_pct"] = round(growth, 4)

                    if ratio >= STRONG_VOLUME:
                        status = "STRONG"

                    elif ratio >= HIGH_VOLUME:
                        status = "HIGH"

                    elif ratio < 0.90:
                        status = "LOW"

                    else:
                        status = "NORMAL"

                    item["volume_status"] = status

            results.append(item)

        except (KeyError, ValueError, TypeError):
            continue

    return sorted(
        results,
        key=lambda x: x["volume_ratio"],
        reverse=True
    )
