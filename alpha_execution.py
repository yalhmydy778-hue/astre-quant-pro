import math
import time


class AlphaExecution:

    def __init__(self, capital=10000):
        self.cash = float(capital)
        self.initial_capital = float(capital)
        self.positions = {}
        self.trades = []
        self.realized = 0.0

        self.max_positions = 3
        self.max_trade = 100.0
        self.max_exposure = 300.0
        self.loss_limit = 100.0

        self.fee = 0.001
        self.slippage = 0.0005
        self.stop_loss = 0.015
        self.take_profit = 0.03
        self.max_age = 60

    def update(self, tokens):

        market = {}
        sold = set()
        now = time.time()

        for token in tokens:
            try:
                key = str(token["id"])
                price = float(token["price"])
                timestamp = float(token["fetched_at"])

                if not math.isfinite(price) or price <= 0:
                    continue

                if not 0 <= now - timestamp <= self.max_age:
                    continue

                market[key] = token

            except (KeyError, ValueError, TypeError):
                continue

        for key, position in list(self.positions.items()):

            if key not in market:
                continue

            price = float(market[key]["price"])
            position["last_price"] = price

            exit_price = price * (1 - self.slippage)

            value = (
                position["qty"]
                * exit_price
                * (1 - self.fee)
            )

            profit = value - position["cost"]
            change = profit / position["cost"]

            reason = None

            if change <= -self.stop_loss:
                reason = "STOP LOSS"

            elif change >= self.take_profit:
                reason = "TAKE PROFIT"

            if reason:
                self.cash += value
                self.realized += profit

                self.trades.append({
                    "coin": position["coin"],
                    "side": "SELL",
                    "price": exit_price,
                    "profit": round(profit, 4),
                    "reason": reason,
                    "time": now
                })

                del self.positions[key]
                sold.add(key)

        if self.realized <= -self.loss_limit:
            return self.report()

        for key, token in market.items():

            if len(self.positions) >= self.max_positions:
                break

            if key in self.positions or key in sold:
                continue

            if token.get("risk_status") != "APPROVED":
                continue

            try:
                size = float(token["position_size"])

                if not math.isfinite(size) or size <= 0:
                    continue

            except (KeyError, ValueError, TypeError):
                continue

            exposure = sum(
                p["cost"]
                for p in self.positions.values()
            )

            amount = min(
                size,
                self.max_trade,
                self.cash,
                self.max_exposure - exposure
            )

            if amount <= 0:
                continue

            price = float(token["price"])
            entry = price * (1 + self.slippage)
            qty = amount * (1 - self.fee) / entry

            self.cash -= amount

            self.positions[key] = {
                "coin": token.get("coin", key),
                "entry": entry,
                "last_price": price,
                "qty": qty,
                "cost": amount,
                "time": now
            }

            self.trades.append({
                "coin": token.get("coin", key),
                "side": "BUY",
                "price": entry,
                "amount": amount,
                "time": now
            })

        return self.report()

    def report(self):

        market_value = sum(
            p["qty"]
            * p["last_price"]
            * (1 - self.slippage)
            * (1 - self.fee)
            for p in self.positions.values()
        )

        equity = self.cash + market_value

        return {
            "mode": "PAPER TRADING ONLY",
            "cash": round(self.cash, 4),
            "equity": round(equity, 4),
            "realized": round(self.realized, 4),
            "total_pnl": round(
                equity - self.initial_capital, 4
            ),
            "open_positions": len(self.positions),
            "total_orders": len(self.trades),
            "positions": list(self.positions.values()),
            "trades": self.trades
        }
