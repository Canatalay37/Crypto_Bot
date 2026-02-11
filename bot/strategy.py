from __future__ import annotations

from dataclasses import dataclass

from bot.indicators import IndicatorEngine, IndicatorState


@dataclass
class TrendPullbackSignal:
    action: str  # BUY, SELL, HOLD
    trend_ok: bool
    pullback_ok: bool
    rsi_ok: bool
    atr_ok: bool
    position_size: float
    stop_loss: float | None
    take_profit: float | None
    reason: str


class TrendPullbackStrategy:
    def __init__(
        self,
        *,
        ema20_period: int,
        ema200_period: int,
        rsi_period: int,
        atr_period: int,
        atr_mult: float,
        rsi_threshold: float,
        rr_multiple: float,
    ) -> None:
        self._engine = IndicatorEngine(
            ema20_period=ema20_period,
            ema200_period=ema200_period,
            rsi_period=rsi_period,
            atr_period=atr_period,
        )
        self.atr_mult = atr_mult
        self.rsi_threshold = rsi_threshold
        self.rr_multiple = rr_multiple

        self._position_side: str | None = None
        self._stop_loss = 0.0
        self._take_profit = 0.0

    def on_candle(self, candle, *, position_size: float) -> TrendPullbackSignal:
        indicators = self._engine.update(
            open_=candle.open,
            high=candle.high,
            low=candle.low,
            close=candle.close,
        )

        action = "HOLD"
        stop_loss = None
        take_profit = None
        reason = ""

        if self._position_side == "LONG":
            if candle.close <= self._stop_loss or candle.close >= self._take_profit:
                action = "SELL"
        elif self._position_side == "SHORT":
            if candle.close >= self._stop_loss or candle.close <= self._take_profit:
                action = "BUY"
        else:
            signal = self._entry_signal(candle, indicators, position_size)
            action = signal.action
            stop_loss = signal.stop_loss
            take_profit = signal.take_profit
            reason = signal.reason

        trend_ok, pullback_ok, rsi_ok, atr_ok = self._entry_flags(candle, indicators)
        return TrendPullbackSignal(
            action=action,
            trend_ok=trend_ok,
            pullback_ok=pullback_ok,
            rsi_ok=rsi_ok,
            atr_ok=atr_ok,
            position_size=position_size,
            stop_loss=stop_loss,
            take_profit=take_profit,
            reason=reason,
        )

    def on_fill(self, *, action: str, price: float, executed: bool, stop_loss: float | None, take_profit: float | None) -> None:
        if not executed:
            return
        if action == "BUY":
            if self._position_side is None:
                self._position_side = "LONG"
                self._stop_loss = stop_loss or 0.0
                self._take_profit = take_profit or 0.0
            elif self._position_side == "SHORT":
                self._position_side = None
                self._stop_loss = 0.0
                self._take_profit = 0.0
        elif action == "SELL":
            if self._position_side == "LONG":
                self._position_side = None
                self._stop_loss = 0.0
                self._take_profit = 0.0
            elif self._position_side is None:
                self._position_side = "SHORT"
                self._stop_loss = stop_loss or 0.0
                self._take_profit = take_profit or 0.0

    def _entry_signal(self, candle, indicators: IndicatorState, position_size: float) -> TrendPullbackSignal:
        trend_ok, pullback_ok, rsi_ok, atr_ok = self._entry_flags(candle, indicators)
        if not (trend_ok and pullback_ok and rsi_ok and atr_ok):
            reason = self._hold_reason(trend_ok, pullback_ok, rsi_ok, atr_ok)
            return TrendPullbackSignal(
                action="HOLD",
                trend_ok=trend_ok,
                pullback_ok=pullback_ok,
                rsi_ok=rsi_ok,
                atr_ok=atr_ok,
                position_size=position_size,
                stop_loss=None,
                take_profit=None,
                reason=reason,
            )

        atr = indicators.atr or 0.0
        risk = atr * self.atr_mult
        if candle.close > indicators.ema200:
            stop_loss = candle.close - risk
            take_profit = candle.close + (risk * self.rr_multiple)
            return TrendPullbackSignal(
                action="BUY",
                trend_ok=True,
                pullback_ok=True,
                rsi_ok=True,
                atr_ok=True,
                position_size=position_size,
                stop_loss=stop_loss,
                take_profit=take_profit,
                reason="entry_long",
            )

        stop_loss = candle.close + risk
        take_profit = candle.close - (risk * self.rr_multiple)
        return TrendPullbackSignal(
            action="SELL",
            trend_ok=True,
            pullback_ok=True,
            rsi_ok=True,
            atr_ok=True,
            position_size=position_size,
            stop_loss=stop_loss,
            take_profit=take_profit,
            reason="entry_short",
        )

    def _entry_flags(self, candle, indicators: IndicatorState) -> tuple[bool, bool, bool, bool]:
        if indicators.ema200 is None:
            return False, False, False, False

        trend_long = candle.close > indicators.ema200
        trend_short = candle.close < indicators.ema200
        pullback_long = indicators.ema20 is not None and candle.close <= indicators.ema20
        pullback_short = indicators.ema20 is not None and candle.close >= indicators.ema20
        rsi_long = indicators.rsi is not None and indicators.rsi > self.rsi_threshold
        rsi_short = indicators.rsi is not None and indicators.rsi < self.rsi_threshold
        atr_ok = indicators.atr is not None

        bullish = candle.close > candle.open
        bearish = candle.close < candle.open

        if trend_long:
            return trend_long, pullback_long and bullish, rsi_long, atr_ok
        if trend_short:
            return trend_short, pullback_short and bearish, rsi_short, atr_ok
        return False, False, False, atr_ok

    @staticmethod
    def _hold_reason(trend_ok: bool, pullback_ok: bool, rsi_ok: bool, atr_ok: bool) -> str:
        if not atr_ok:
            return "atr_not_ready"
        if not trend_ok:
            return "trend_filter"
        if not pullback_ok:
            return "pullback"
        if not rsi_ok:
            return "rsi"
        return "unknown"
