import math

MIN_LIQUIDITY = 500_000
MIN_VOLUME = 1_000_000


def filter_alpha_tokens(
    tokens,
    min_liquidity=MIN_LIQUIDITY,
    min_volume=MIN_VOLUME
):
    selected = []

    for token in tokens:
        try:
            price = float(token["price"])
            liquidity = float(token["liquidity"])
            volume = float(token["volume"])

            if not all(math.isfinite(x) for x in (
                price, liquidity, volume
            )):
                continue

            if price <= 0:
                continue

            if liquidity < min_liquidity:
                continue

            if volume < min_volume:
                continue

            item = dict(token)
            item["liquidity_status"] = "PASS"
            selected.append(item)

        except (KeyError, ValueError, TypeError):
            continue

    return sorted(
        selected,
        key=lambda x: float(x["liquidity"]),
        reverse=True
    )
