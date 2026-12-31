"""ASTRE Alpha Market Data Engine V2."""

import json
import math
import time
from urllib.request import Request, urlopen

ALPHA_URL = (
    "https://www.binance.com"
    "/bapi/defi/v1/public/wallet-direct"
    "/buw/wallet/cex/alpha/all/token/list"
)


def get_alpha_tokens():
    result = None

    for attempt in range(3):
        try:
            request = Request(
                ALPHA_URL,
                headers={
                    "User-Agent": "Mozilla/5.0",
                    "Accept": "application/json"
                }
            )

            with urlopen(request, timeout=10) as response:
                result = json.load(response)

            if result.get("code") != "000000":
                raise RuntimeError("Alpha API error")

            if not isinstance(result.get("data"), list):
                raise RuntimeError("Invalid Alpha data")

            break

        except Exception:
            if attempt == 2:
                raise

            time.sleep(2 ** attempt)

    fetched_at = time.time()
    tokens = []
    seen = set()

    for item in result["data"]:
        try:
            price = float(item["price"])
            volume = float(item["volume24h"])
            liquidity = float(item["liquidity"])
            change = float(item["percentChange24h"])

            if item.get("offline"):
                continue

            if not item.get("alphaId"):
                continue

            token_id = str(item["alphaId"])

            if token_id in seen:
                continue

            if not all(math.isfinite(x) for x in (
                price, volume, liquidity, change
            )):
                continue

            if price <= 0 or volume < 0 or liquidity < 0:
                continue

            token = {
                "id": token_id,
                "coin": item["symbol"],
                "name": item.get("name", ""),
                "price": price,
                "volume": volume,
                "liquidity": liquidity,
                "change24h": change,
                "source": "BINANCE ALPHA",
                "fetched_at": fetched_at
            }

            tokens.append(token)
            seen.add(token_id)

        except (KeyError, ValueError, TypeError, OverflowError):
            continue

    return sorted(
        tokens,
        key=lambda x: x["volume"],
        reverse=True
    )


def alpha_scanner(limit=30, asset_ids=None):
    tokens = get_alpha_tokens()

    if asset_ids is not None:
        selected = set(str(x) for x in asset_ids)

        return [
            token for token in tokens
            if token["id"] in selected
        ]

    return tokens[:limit]


if __name__ == "__main__":
    tokens = alpha_scanner()

    print("ASTRE ALPHA DATA ENGINE V2")
    print("MARKET DATA ONLY")
    print("Tokens:", len(tokens))

    for token in tokens:
        print(token)
