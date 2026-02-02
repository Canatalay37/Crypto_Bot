from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from datetime import datetime, timedelta


@dataclass
class MASignal:
    action: str  # BUY, SELL, HOLD
    ema20: float | None
    ema200_4h: float | None
    rsi: float | None
    stop_loss: float | None
    take_profit: float | None


class MACrossoverStrategy:
    def __init__(self, short_window: int, long_window: int) -> None:
        if short_window <= 0 or long_window <= 0:
            raise ValueError("MA windows must be positive")
        if short_window >= long_window:
            raise ValueError("short_window must be less than long_window")
        self.ema20_period = 20
        self.ema200_4h_period = 200
        self.rsi_period = 14
        self._ema20_k = 2 / (self.ema20_period + 1)
        self._ema200_4h_k = 2 / (self.ema200_4h_period + 1)
        self.short_window = short_window
        self.long_window = long_window
        self._prices = deque(maxlen=long_window)
        self._prev_relation: str | None = None
        self._prev_short_ma: float | None = None
        self._prev_long_ma: float | None = None
        self._last_short_ma: float | None = None
        self._last_long_ma: float | None = None
        self._last_relation: str | None = None
        self._pending_trend_entry = False
        self._ma_ready_logged = False
        self._ema200_seed: list[float] = []
        self._ema20: float | None = None
        self._ema200_4h: float | None = None
        self._ema200_4h_prev: float | None = None
        self._prev_close: float | None = None
        self._avg_gain: float | None = None
        self._avg_loss: float | None = None
        self._rsi: float | None = None
        self._prev_rsi: float | None = None
        self._rsi_seed_count = 0
        self._rsi_seed_gain = 0.0
        self._rsi_seed_loss = 0.0
        self._rsi_history = deque(maxlen=3)
        self._in_position = False
        self._entry_price = 0.0
        self._stop_loss = 0.0
        self._take_profit = 0.0
        self._current_day: datetime.date | None = None
        self._day_high: float | None = None
        self._day_low: float | None = None
        self._trades_today = 0
        self._stops_today = 0
        self._trade_timestamps: deque[datetime] = deque()
        self.daily_vol_threshold = 0.03  # 3% günlük aralık üstü = yüksek volatilite
        self.stop_loss_pct = 0.01  # %1 risk
        self.take_profit_pct = 0.03  # %3 hedef (RR=3)

    def on_candle(self, candle) -> MASignal:
        price = candle.close
        # 1H indikatörlerini ve 4H trend filtresini güncelle
        self._update_ema20(price)
        self._update_rsi(price)
        self._update_ema200_4h(price)
        self._update_daily_stats(candle.timestamp, price)
        self._prune_trades(candle.timestamp)

        if self._last_short_ma is not None and self._last_long_ma is not None:
            print(
                f"DEBUG MA ready len={len(self._prices)} "
                f"short={self._last_short_ma} long={self._last_long_ma}"
            )

        action = "HOLD"
        stop_loss = None
        take_profit = None

        ma_signal = self._ma_crossover_signal(price)

        if self._in_position:
            # MA aşağı trend veya SL/TP ile çık
            if ma_signal == "SELL" or price <= self._stop_loss or price >= self._take_profit:
                action = "SELL"
        else:
            if self._stops_today >= 4:
                return MASignal("HOLD", self._ema20, self._ema200_4h, self._rsi, None, None)
            # Trend filtresi: fiyat 4H EMA200 üstünde olsun
            ema200_rising = self._ema200_4h is not None and price > self._ema200_4h
            # RSI bandını genişlet
            rsi_in_band = self._rsi is not None and 35 <= self._rsi <= 65
            rsi_uptrend = self._rsi_is_uptrend()

            if ema200_rising and ma_signal == "BUY" and rsi_in_band and rsi_uptrend:
                # BUY sinyali sadece tüm filtreler sağlanınca üret
                action = "BUY"
                stop_loss = price * (1 - self.stop_loss_pct)
                take_profit = price * (1 + self.take_profit_pct)
            elif (
                self._pending_trend_entry
                and self._last_relation == "above"
                and ema200_rising
                and rsi_in_band
                and rsi_uptrend
            ):
                # İlk trend girişini, filtreler hazır olunca yakala
                action = "BUY"
                stop_loss = price * (1 - self.stop_loss_pct)
                take_profit = price * (1 + self.take_profit_pct)
                self._pending_trend_entry = False

            if action == "HOLD":
                print(
                    "DEBUG HOLD "
                    f"ma_signal={ma_signal} rel={self._last_relation} "
                    f"ema200_rising={ema200_rising} rsi_in_band={rsi_in_band} "
                    f"rsi_uptrend={rsi_uptrend} pending={self._pending_trend_entry}"
                )

        # Yüksek volatilite günlerinde ve 90 trade hedefi gerideyse daha esnek giriş/çıkış
        if action == "HOLD" and self._is_high_vol_day() and len(self._trade_timestamps) < 90:
            if self._in_position and self._last_relation == "below":
                action = "SELL"
            elif (not self._in_position) and self._last_relation == "above" and self._trades_today < 2:
                action = "BUY"
                stop_loss = price * (1 - self.stop_loss_pct)
                take_profit = price * (1 + self.take_profit_pct)

        return MASignal(action, self._ema20, self._ema200_4h, self._rsi, stop_loss, take_profit)

    def generate_signal(self, candle) -> MASignal:
        return self.on_candle(candle)

    def on_price(self, price: float) -> MASignal:
        class _Candle:
            def __init__(self, close: float) -> None:
                self.close = close
                self.timestamp = datetime.utcnow()

        return self.on_candle(_Candle(price))

    def on_fill(self, action: str, price: float, executed: bool, timestamp: datetime | None = None) -> None:
        if not executed:
            return
        if action == "BUY":
            # Gerçekleşen giriş fiyatı üzerinden SL/TP belirle
            self._in_position = True
            self._pending_trend_entry = False
            self._entry_price = price
            self._stop_loss = price * (1 - self.stop_loss_pct)
            self._take_profit = price * (1 + self.take_profit_pct)
        elif action == "SELL":
            # Çıkış sonrası pozisyon durumunu sıfırla
            was_stop = price <= self._stop_loss if self._stop_loss else False
            self._in_position = False
            self._entry_price = 0.0
            self._stop_loss = 0.0
            self._take_profit = 0.0
            if executed:
                if was_stop:
                    self._stops_today += 1
                self._trades_today += 1
                self._trade_timestamps.append(timestamp or datetime.utcnow())

    def _update_ema20(self, price: float) -> None:
        if self._ema20 is None:
            self._ema20 = price
            return
        self._ema20 = (price - self._ema20) * self._ema20_k + self._ema20

    def _update_ema200_4h(self, price: float) -> None:
        # 4H kapanışlarda EMA200 hesapla (trend filtresi)
        if self._ema200_4h is None and len(self._ema200_seed) < self.ema200_4h_period:
            self._ema200_seed.append(price)
            if len(self._ema200_seed) == self.ema200_4h_period:
                self._ema200_4h = sum(self._ema200_seed) / self.ema200_4h_period
                self._ema200_4h_prev = self._ema200_4h
            return
        if self._ema200_4h is None:
            self._ema200_4h = price
            self._ema200_4h_prev = None
            return
        self._ema200_4h_prev = self._ema200_4h
        self._ema200_4h = (price - self._ema200_4h) * self._ema200_4h_k + self._ema200_4h

    def _ma_crossover_signal(self, price: float) -> str | None:
        self._prices.append(price)
        if len(self._prices) < self.long_window:
            return None
        short_ma = sum(list(self._prices)[-self.short_window:]) / self.short_window
        long_ma = sum(self._prices) / self.long_window
        relation = "above" if short_ma > long_ma else "below"
        self._last_short_ma = short_ma
        self._last_long_ma = long_ma
        self._last_relation = relation
        if not self._ma_ready_logged and len(self._prices) == self.long_window:
            print(f"DEBUG MA init len={len(self._prices)}")
            print(f"DEBUG short_ma={short_ma}")
            print(f"DEBUG long_ma={long_ma}")
            print(f"DEBUG short_gt_long={short_ma > long_ma}")
            self._ma_ready_logged = True
        if self._prev_relation is None:
            # İlk MA'lar hazır olur olmaz trend yönünde ilk sinyali beklemeye al
            self._prev_short_ma = short_ma
            self._prev_long_ma = long_ma
            self._prev_relation = relation
            if relation == "above":
                self._pending_trend_entry = True
            return None

        signal: str | None = None
        print(
            f"DEBUG MA prev_short={self._prev_short_ma} prev_long={self._prev_long_ma} "
            f"curr_short={short_ma} curr_long={long_ma}"
        )
        if self._prev_relation == "below" and relation == "above":
            signal = "BUY"
            print("DEBUG MA signal=BUY")
        elif self._prev_relation == "above" and relation == "below":
            signal = "SELL"
            print("DEBUG MA signal=SELL")

        self._prev_short_ma = short_ma
        self._prev_long_ma = long_ma
        self._prev_relation = relation
        return signal

    def _update_rsi(self, price: float) -> None:
        if self._prev_close is None:
            self._prev_close = price
            return
        change = price - self._prev_close
        gain = max(change, 0.0)
        loss = max(-change, 0.0)

        if self._rsi_seed_count < self.rsi_period:
            # İlk RSI periyodunu seed et
            self._rsi_seed_gain += gain
            self._rsi_seed_loss += loss
            self._rsi_seed_count += 1
            if self._rsi_seed_count == self.rsi_period:
                self._avg_gain = self._rsi_seed_gain / self.rsi_period
                self._avg_loss = self._rsi_seed_loss / self.rsi_period
        else:
            # Wilder smoothing
            self._avg_gain = (self._avg_gain * (self.rsi_period - 1) + gain) / self.rsi_period
            self._avg_loss = (self._avg_loss * (self.rsi_period - 1) + loss) / self.rsi_period

        if self._avg_gain is not None and self._avg_loss is not None:
            if self._avg_loss == 0:
                rsi = 100.0
            else:
                rs = self._avg_gain / self._avg_loss
                rsi = 100.0 - (100.0 / (1.0 + rs))
            self._prev_rsi = self._rsi
            self._rsi = rsi
            self._rsi_history.append(rsi)
        self._prev_close = price

    def _rsi_is_uptrend(self) -> bool:
        if len(self._rsi_history) < 3:
            return False
        return self._rsi_history[0] < self._rsi_history[1] < self._rsi_history[2]

    def _update_daily_stats(self, ts: datetime, price: float) -> None:
        day = ts.date()
        if self._current_day != day:
            self._current_day = day
            self._day_high = price
            self._day_low = price
            self._trades_today = 0
            self._stops_today = 0
            return
        if self._day_high is None or self._day_low is None:
            self._day_high = price
            self._day_low = price
            return
        self._day_high = max(self._day_high, price)
        self._day_low = min(self._day_low, price)

    def _is_high_vol_day(self) -> bool:
        if self._day_high is None or self._day_low is None or self._day_low <= 0:
            return False
        return (self._day_high - self._day_low) / self._day_low >= self.daily_vol_threshold

    def _prune_trades(self, ts: datetime) -> None:
        cutoff = ts - timedelta(days=90)
        while self._trade_timestamps and self._trade_timestamps[0] < cutoff:
            self._trade_timestamps.popleft()
