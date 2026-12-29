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

    tokens = []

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

            if not all(math.isfinite(x) for x in (
                price, volume, liquidity, change
            )):
                continue

            if price <= 0 or volume < 0 or liquidity < 0:
                continue

            tokens.append({
                "id": item["alphaId"],
                "coin": item["symbol"],
                "name": item.get("name", ""),
                "price": price,
                "volume": volume,
                "liquidity": liquidity,
                "change24h": change,
                "source": "BINANCE ALPHA",
                "fetched_at": time.time()
            })

        except (KeyError, ValueError, TypeError):
            continue

    return sorted(
        tokens,
        key=lambda x: x["volume"],
        reverse=True
    )


def alpha_scanner(limit=30):
    return get_alpha_tokens()[:limit]


if __name__ == "__main__":
    tokens = alpha_scanner()

    print("ASTRE ALPHA SCANNER")
    print("MARKET DATA ONLY")
    print("Tokens:", len(tokens))

    for token in tokens:
        print(token)
