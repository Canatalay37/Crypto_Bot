from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from math import sqrt


@dataclass
class IndicatorState:
    ema20: float | None
    ema200: float | None
    rsi: float | None
    atr: float | None


class IndicatorEngine:
    def __init__(
        self,
        *,
        ema20_period: int,
        ema200_period: int,
        rsi_period: int,
        atr_period: int,
    ) -> None:
        self.ema20_period = ema20_period
        self.ema200_period = ema200_period
        self.rsi_period = rsi_period
        self.atr_period = atr_period

        self._ema20_k = 2 / (ema20_period + 1)
        self._ema200_k = 2 / (ema200_period + 1)
        self._ema20: float | None = None
        self._ema200: float | None = None
        self._ema200_seed: deque[float] = deque(maxlen=ema200_period)

        self._prev_close: float | None = None
        self._avg_gain: float | None = None
        self._avg_loss: float | None = None
        self._rsi_seed_count = 0
        self._rsi_seed_gain = 0.0
        self._rsi_seed_loss = 0.0
        self._rsi: float | None = None

        self._atr: float | None = None
        self._atr_seed_sum = 0.0
        self._atr_seed_count = 0

    def update(self, *, open_: float, high: float, low: float, close: float) -> IndicatorState:
        self._update_ema20(close)
        self._update_ema200(close)
        self._update_rsi(close)
        self._update_atr(high=high, low=low, close=close)
        return IndicatorState(self._ema20, self._ema200, self._rsi, self._atr)

    def _update_ema20(self, close: float) -> None:
        if self._ema20 is None:
            self._ema20 = close
            return
        self._ema20 = (close - self._ema20) * self._ema20_k + self._ema20

    def _update_ema200(self, close: float) -> None:
        if self._ema200 is None and len(self._ema200_seed) < self.ema200_period:
            self._ema200_seed.append(close)
            if len(self._ema200_seed) == self.ema200_period:
                self._ema200 = sum(self._ema200_seed) / self.ema200_period
            return
        if self._ema200 is None:
            self._ema200 = close
            return
        self._ema200 = (close - self._ema200) * self._ema200_k + self._ema200

    def _update_rsi(self, close: float) -> None:
        if self._prev_close is None:
            self._prev_close = close
            return
        change = close - self._prev_close
        gain = max(change, 0.0)
        loss = max(-change, 0.0)

        if self._rsi_seed_count < self.rsi_period:
            self._rsi_seed_gain += gain
            self._rsi_seed_loss += loss
            self._rsi_seed_count += 1
            if self._rsi_seed_count == self.rsi_period:
                self._avg_gain = self._rsi_seed_gain / self.rsi_period
                self._avg_loss = self._rsi_seed_loss / self.rsi_period
        else:
            self._avg_gain = (self._avg_gain * (self.rsi_period - 1) + gain) / self.rsi_period
            self._avg_loss = (self._avg_loss * (self.rsi_period - 1) + loss) / self.rsi_period

        if self._avg_gain is not None and self._avg_loss is not None:
            if self._avg_loss == 0:
                self._rsi = 100.0
            else:
                rs = self._avg_gain / self._avg_loss
                self._rsi = 100.0 - (100.0 / (1.0 + rs))

        self._prev_close = close

    def _update_atr(self, *, high: float, low: float, close: float) -> None:
        prev_close = self._prev_close if self._prev_close is not None else close
        tr = max(high - low, abs(high - prev_close), abs(low - prev_close))
        if self._atr is None and self._atr_seed_count < self.atr_period:
            self._atr_seed_sum += tr
            self._atr_seed_count += 1
            if self._atr_seed_count == self.atr_period:
                self._atr = self._atr_seed_sum / self.atr_period
            return
        if self._atr is None:
            self._atr = tr
            return
        self._atr = (self._atr * (self.atr_period - 1) + tr) / self.atr_period
