"""ASTRE QUANT PRO - Intelligent Capital Manager V1.0."""

import math

from dataclasses import dataclass, asdict


VERSION = "1.0.0"

LIVE_TRADING = False


@dataclass(frozen=True)
class RiskConfig:

    risk_per_trade: float = 0.0025
    max_position_pct: float = 0.05
    max_total_exposure: float = 0.25
    cash_reserve_pct: float = 0.25

    max_open_positions: int = 5

    max_daily_loss_pct: float = 0.015
    max_drawdown_pct: float = 0.05

    min_entry_score: float = 80.0
    min_order_value: float = 10.0

    fee: float = 0.001
    slippage: float = 0.0005

    def __post_init__(self):

        values = asdict(self)

        if not all(
            math.isfinite(v)
            for v in values.values()
        ):
            raise ValueError("Invalid risk configuration")

        fractions = (
            self.risk_per_trade,
            self.max_position_pct,
            self.max_total_exposure,
            self.cash_reserve_pct,
            self.max_daily_loss_pct,
            self.max_drawdown_pct,
        )

        if (
            any(not 0 < v < 1 for v in fractions)
            or self.max_position_pct
            > self.max_total_exposure
            or self.max_open_positions < 1
            or int(self.max_open_positions)
            != self.max_open_positions
            or not 0 <= self.min_entry_score < 100
            or self.min_order_value <= 0
            or not 0 <= self.fee < 1
            or not 0 <= self.slippage < 1
        ):
            raise ValueError("Invalid risk limits")


class CapitalManager:

    def __init__(self, config=None):

        self.config = (
            config if config is not None
            else RiskConfig()
        )

    def calculate_position(
        self,
        equity,
        cash,
        entry_score,
        stop_loss,
        current_exposure=0.0,
        open_positions=0,
        daily_pnl=0.0,
        day_start_equity=None,
        peak_equity=None,
        data_fresh=False,
    ):

        cfg = self.config

        if day_start_equity is None:
            day_start_equity = equity

        if peak_equity is None:
            peak_equity = equity

        values = (
            equity,
            cash,
            entry_score,
            stop_loss,
            current_exposure,
            open_positions,
            daily_pnl,
            day_start_equity,
            peak_equity,
        )

        if not all(map(math.isfinite, values)):
            raise ValueError("Invalid capital data")

        if (
            equity <= 0
            or cash < 0
            or cash > equity
            or current_exposure < 0
            or current_exposure > equity
            or open_positions < 0
            or int(open_positions) != open_positions
            or day_start_equity <= 0
            or peak_equity < equity
            or not 0 <= entry_score <= 100
            or not 0 < stop_loss < 1
            or not isinstance(data_fresh, bool)
        ):
            raise ValueError("Invalid capital settings")

        daily_loss = max(
            0.0,
            -daily_pnl / day_start_equity
        )

        drawdown = (
            peak_equity - equity
        ) / peak_equity

        reasons = []

        if not data_fresh:
            reasons.append("stale_market_data")

        if entry_score < cfg.min_entry_score:
            reasons.append("low_entry_score")

        if open_positions >= cfg.max_open_positions:
            reasons.append("position_limit")

        if daily_loss >= cfg.max_daily_loss_pct:
            reasons.append("daily_loss_limit")

        if drawdown >= cfg.max_drawdown_pct:
            reasons.append("drawdown_limit")

        exposure_limit = (
            equity * cfg.max_total_exposure
        )

        exposure_available = max(
            0.0,
            exposure_limit - current_exposure
        )

        if exposure_available <= 0:
            reasons.append("exposure_limit")

        reserve = equity * cfg.cash_reserve_pct

        available_cash = max(
            0.0,
            cash - reserve
        )

        if available_cash <= 0:
            reasons.append("cash_reserve_limit")

        score_strength = max(
            0.0,
            min(
                1.0,
                (
                    entry_score
                    - cfg.min_entry_score
                ) / (
                    100 - cfg.min_entry_score
                )
            )
        )

        confidence_factor = (
            0.5 + 0.5 * score_strength
        )

        drawdown_factor = max(
            0.0,
            1 - drawdown / cfg.max_drawdown_pct
        )

        daily_risk_factor = max(
            0.0,
            1 - daily_loss / cfg.max_daily_loss_pct
        )

        risk_budget = (
            equity
            * cfg.risk_per_trade
            * confidence_factor
            * drawdown_factor
            * daily_risk_factor
        )

        estimated_cost_rate = (
            2 * cfg.fee
            + 2 * cfg.slippage
        )

        estimated_loss_rate = (
            stop_loss + estimated_cost_rate
        )

        risk_based_size = (
            risk_budget / estimated_loss_rate
        )

        max_position_value = (
            equity * cfg.max_position_pct
        )

        position_value = min(
            risk_based_size,
            max_position_value,
            exposure_available,
            available_cash,
        )

        position_value = max(
            0.0,
            math.floor(position_value * 100) / 100
        )

        if position_value < cfg.min_order_value:
            reasons.append("minimum_order_value")

        approved = not reasons

        if not approved:
            position_value = 0.0

        estimated_loss = (
            position_value * estimated_loss_rate
        )

        return {
            "version": VERSION,
            "mode": "paper_only",
            "live_trading": LIVE_TRADING,

            "approved": approved,

            "decision": (
                "APPROVE" if approved else "REJECT"
            ),

            "reasons": reasons,

            "equity": round(equity, 8),
            "cash": round(cash, 8),

            "entry_score": entry_score,

            "position_value": position_value,

            "position_pct": round(
                100 * position_value / equity, 4
            ),

            "risk_budget": round(
                risk_budget, 8
            ),

            "estimated_loss": round(
                estimated_loss, 8
            ),

            "estimated_risk_pct": round(
                100 * estimated_loss / equity, 4
            ),

            "confidence_factor": round(
                confidence_factor, 4
            ),

            "drawdown_factor": round(
                drawdown_factor, 4
            ),

            "daily_risk_factor": round(
                daily_risk_factor, 4
            ),

            "daily_loss_pct": round(
                daily_loss * 100, 4
            ),

            "drawdown_pct": round(
                drawdown * 100, 4
            ),

            "cash_reserve": round(reserve, 8),

            "remaining_cash": round(
                cash - position_value, 8
            ),

            "projected_exposure_pct": round(
                100 * (
                    current_exposure + position_value
                ) / equity, 4
            ),

            "settings": asdict(cfg),
        }
