from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from bot.data_feed import CSVDataFeed, Candle
from bot.paper_broker import PaperBroker
from bot.risk_manager import RiskManager
from bot.strategy import TrendPullbackStrategy


@dataclass
class BacktestResult:
    trade_count: int
    win_rate: float
    max_drawdown: float
    profit_factor: float
    final_balance: float


def _to_aware(ts: datetime) -> datetime:
    if ts.tzinfo is None:
        return ts.replace(tzinfo=timezone.utc)
    return ts


def _in_range(ts: datetime, start: datetime, end: datetime) -> bool:
    ts_aware = _to_aware(ts)
    return start <= ts_aware <= end


def run_backtest(
    *,
    feed: CSVDataFeed,
    strategy: TrendPullbackStrategy,
    broker: PaperBroker,
    risk_manager: RiskManager,
    start: datetime,
    end: datetime,
) -> BacktestResult:
    last_price = 0.0
    peak_equity = broker.equity(0.0)
    max_drawdown = 0.0

    for candle in feed.candles():
        if not _in_range(candle.timestamp, start, end):
            continue
        last_price = candle.close
        risk_manager.reset_daily(candle.timestamp)
        risk_manager.on_bar()

        indicators = strategy._engine.update(
            open_=candle.open,
            high=candle.high,
            low=candle.low,
            close=candle.close,
        )

        stop_distance = 0.0
        if indicators.atr is not None:
            stop_distance = indicators.atr * strategy.atr_mult

        decision = risk_manager.can_take_trade(
            equity=broker.equity(candle.close),
            stop_distance=stop_distance,
        )

        signal = strategy.on_candle(candle, position_size=decision.position_size)

        if signal.action == "HOLD":
            print(
                "DEBUG HOLD "
                f"trend={signal.trend_ok} pullback={signal.pullback_ok} "
                f"rsi={signal.rsi_ok} atr={signal.atr_ok} "
                f"reason={signal.reason}"
            )
        else:
            sl_text = f"{signal.stop_loss:.2f}" if signal.stop_loss is not None else "na"
            tp_text = f"{signal.take_profit:.2f}" if signal.take_profit is not None else "na"
            print(
                "DEBUG ENTRY "
                f"trend={signal.trend_ok} pullback={signal.pullback_ok} "
                f"rsi={signal.rsi_ok} atr={signal.atr_ok} "
                f"position_size={signal.position_size:.6f} "
                f"sl={sl_text} tp={tp_text}"
            )

        executed = False
        if signal.action == "BUY" and broker.position_qty <= 0 and decision.allow_entry:
            if decision.position_size > 0:
                executed = broker.buy(candle.close, candle.timestamp, quantity=decision.position_size)
                if executed:
                    risk_manager.commit_risk(decision.risk_amount)
        elif signal.action == "SELL" and broker.position_qty >= 0 and decision.allow_entry:
            if decision.position_size > 0:
                executed = broker.sell(candle.close, candle.timestamp)
                if executed:
                    risk_manager.commit_risk(decision.risk_amount)

        if executed and broker.position_qty == 0:
            risk_manager.on_exit()

        strategy.on_fill(
            action=signal.action,
            price=candle.close,
            executed=executed,
            stop_loss=signal.stop_loss,
            take_profit=signal.take_profit,
        )

        equity = broker.equity(candle.close)
        peak_equity = max(peak_equity, equity)
        if peak_equity > 0:
            drawdown = (peak_equity - equity) / peak_equity
            max_drawdown = max(max_drawdown, drawdown)

    final_balance = broker.equity(last_price) if last_price else broker.cash
    closed = [t for t in broker.trades if t.pnl != 0.0]
    wins = [t for t in closed if t.pnl > 0]
    losses = [t for t in closed if t.pnl < 0]
    win_rate = len(wins) / len(closed) if closed else 0.0
    gross_profit = sum(t.pnl for t in wins)
    gross_loss = abs(sum(t.pnl for t in losses))
    profit_factor = gross_profit / gross_loss if gross_loss > 0 else 0.0

    return BacktestResult(
        trade_count=len(closed),
        win_rate=win_rate,
        max_drawdown=max_drawdown,
        profit_factor=profit_factor,
        final_balance=final_balance,
    )
