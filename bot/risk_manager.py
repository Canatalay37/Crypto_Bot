from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass
class RiskDecision:
    allow_entry: bool
    position_size: float
    risk_amount: float
    reason: str


class RiskManager:
    def __init__(self, *, risk_per_trade: float, daily_max_risk: float, cooldown_bars: int) -> None:
        self.risk_per_trade = risk_per_trade
        self.daily_max_risk = daily_max_risk
        self.cooldown_bars = max(0, cooldown_bars)

        self._current_day: datetime.date | None = None
        self._risk_used_today = 0.0
        self._bars_since_exit = self.cooldown_bars

    def reset_daily(self, ts: datetime) -> None:
        day = ts.date()
        if self._current_day != day:
            self._current_day = day
            self._risk_used_today = 0.0

    def on_bar(self) -> None:
        self._bars_since_exit += 1

    def on_exit(self) -> None:
        self._bars_since_exit = 0

    def can_take_trade(self, *, equity: float, stop_distance: float) -> RiskDecision:
        if stop_distance <= 0:
            return RiskDecision(False, 0.0, 0.0, "invalid_stop_distance")
        if self._bars_since_exit < self.cooldown_bars:
            return RiskDecision(False, 0.0, 0.0, "cooldown")
        risk_amount = equity * self.risk_per_trade
        if self._risk_used_today + risk_amount > equity * self.daily_max_risk:
            return RiskDecision(False, 0.0, risk_amount, "daily_risk_limit")
        position_size = risk_amount / stop_distance
        return RiskDecision(True, position_size, risk_amount, "ok")

    def commit_risk(self, risk_amount: float) -> None:
        self._risk_used_today += risk_amount
