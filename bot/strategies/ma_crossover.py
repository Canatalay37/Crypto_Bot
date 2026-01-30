from __future__ import annotations

from collections import deque
from dataclasses import dataclass


@dataclass
class MASignal:
    action: str  # BUY, SELL, HOLD
    short_ma: float | None
    long_ma: float | None


class MACrossoverStrategy:
    def __init__(self, short_window: int, long_window: int) -> None:
        if short_window <= 0 or long_window <= 0:
            raise ValueError("MA windows must be positive")
        if short_window >= long_window:
            raise ValueError("short_window must be less than long_window")
        self.short_window = short_window
        self.long_window = long_window
        self.prices = deque(maxlen=long_window)
        self.prev_relation: str | None = None

    def on_price(self, price: float) -> MASignal:
        self.prices.append(price)
        if len(self.prices) < self.long_window:
            return MASignal("HOLD", None, None)
        short_ma = sum(list(self.prices)[-self.short_window:]) / self.short_window
        long_ma = sum(self.prices) / self.long_window

        relation = "above" if short_ma > long_ma else "below"
        action = "HOLD"
        if self.prev_relation is None:
            action = "BUY" if relation == "above" else "SELL"
        elif relation != self.prev_relation:
            action = "BUY" if relation == "above" else "SELL"
        self.prev_relation = relation
        return MASignal(action, short_ma, long_ma)
