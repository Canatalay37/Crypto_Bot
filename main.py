from __future__ import annotations

from bot.config import (
    CSV_PATH,
    LONG_MA_WINDOW,
    LEVERAGE,
    MA_SEPARATION_PCT,
    ORDER_SIZE,
    RSI_LONG_MIN,
    RSI_SHORT_MAX,
    TRADE_COOLDOWN_BARS,
    BREAKOUT_WINDOW,
    ATR_PERIOD,
    ATR_MULT,
    STOP_LOSS_PCT,
    TAKE_PROFIT_PCT,
    BYBIT_TAKER_FEE,
    RISK_PER_TRADE,
    SHORT_MA_WINDOW,
    STARTING_BALANCE,
    SYMBOL,
)
from bot.data_feed import CSVDataFeed
from bot.paper_broker import PaperBroker
from bot.strategies.ma_crossover import MACrossoverStrategy


def main() -> None:
    feed = CSVDataFeed(CSV_PATH)
    broker = PaperBroker(STARTING_BALANCE, order_size=ORDER_SIZE, fee_rate=BYBIT_TAKER_FEE)
    strategy = MACrossoverStrategy(
        SHORT_MA_WINDOW,
        LONG_MA_WINDOW,
        leverage=LEVERAGE,
        stop_loss_pct=STOP_LOSS_PCT,
        take_profit_pct=TAKE_PROFIT_PCT,
        ma_separation_pct=MA_SEPARATION_PCT,
        rsi_long_min=RSI_LONG_MIN,
        rsi_short_max=RSI_SHORT_MAX,
        trade_cooldown_bars=TRADE_COOLDOWN_BARS,
        breakout_window=BREAKOUT_WINDOW,
        atr_period=ATR_PERIOD,
        atr_mult=ATR_MULT,
    )

    last_price = 0.0
    peak_equity = broker.equity(0.0)
    max_drawdown = 0.0
    open_side: str | None = None
    open_price = 0.0
    open_size = 0.0
    open_sl = 0.0
    open_tp = 0.0
    for idx, candle in enumerate(feed.candles(), start=1):
        last_price = candle.close
        signal = strategy.on_candle(candle)
        action = signal.action

        executed = False
        qty = 0.0
        if action == "BUY":
            if broker.position_qty <= 0:
                if broker.position_qty < 0:
                    qty = abs(broker.position_qty)
                elif ORDER_SIZE is not None:
                    qty = ORDER_SIZE
                else:
                    equity = broker.equity(candle.close)
                    notional = equity * RISK_PER_TRADE * LEVERAGE
                    qty = notional / candle.close if candle.close > 0 else 0.0
                if qty > 0:
                    executed = broker.buy(candle.close, candle.timestamp, quantity=qty)
                    if executed and broker.trades:
                        last_trade = broker.trades[-1]
                        if broker.position_qty > 0:
                            open_side = "LONG"
                            open_price = last_trade.price
                            open_size = last_trade.quantity
                            open_sl = signal.stop_loss or 0.0
                            open_tp = signal.take_profit or 0.0
                            print(
                                f"ENTRY side=LONG price={last_trade.price:.2f} "
                                f"size={last_trade.quantity:.6f} "
                                f"sl={signal.stop_loss:.2f} tp={signal.take_profit:.2f}"
                            )
                        else:
                            print(
                                f"EXIT side=SHORT entry={open_price:.2f} exit={last_trade.price:.2f} "
                                f"size={open_size:.6f} sl={open_sl:.2f} tp={open_tp:.2f} "
                                f"pnl={last_trade.pnl:.2f} fee={last_trade.fee:.2f}"
                            )
                            open_side = None
        elif action == "SELL":
            if broker.position_qty >= 0:
                if broker.position_qty > 0:
                    qty = broker.position_qty
                elif ORDER_SIZE is not None:
                    qty = ORDER_SIZE
                else:
                    equity = broker.equity(candle.close)
                    notional = equity * RISK_PER_TRADE * LEVERAGE
                    qty = notional / candle.close if candle.close > 0 else 0.0
                if qty > 0:
                    executed = broker.sell(candle.close, candle.timestamp)
                    if executed and broker.trades:
                        last_trade = broker.trades[-1]
                        if broker.position_qty < 0:
                            open_side = "SHORT"
                            open_price = last_trade.price
                            open_size = last_trade.quantity
                            open_sl = signal.stop_loss or 0.0
                            open_tp = signal.take_profit or 0.0
                            print(
                                f"ENTRY side=SHORT price={last_trade.price:.2f} "
                                f"size={last_trade.quantity:.6f} "
                                f"sl={signal.stop_loss:.2f} tp={signal.take_profit:.2f}"
                            )
                        else:
                            print(
                                f"EXIT side=LONG entry={open_price:.2f} exit={last_trade.price:.2f} "
                                f"size={open_size:.6f} sl={open_sl:.2f} tp={open_tp:.2f} "
                                f"pnl={last_trade.pnl:.2f} fee={last_trade.fee:.2f}"
                            )
                            open_side = None
        strategy.on_fill(action, candle.close, executed, candle.timestamp)

        equity = broker.equity(candle.close)
        peak_equity = max(peak_equity, equity)
        if peak_equity > 0:
            drawdown = (peak_equity - equity) / peak_equity
            max_drawdown = max(max_drawdown, drawdown)

    final_balance = broker.equity(last_price) if last_price else broker.cash
    closed = [t for t in broker.trades if t.pnl != 0.0]
    win_rate = 0.0
    if closed:
        wins = sum(1 for t in closed if t.pnl > 0)
        win_rate = wins / len(closed)
    total_pnl = sum(t.pnl for t in closed)
    win_rate_pct = win_rate * 100.0
    print("-" * 72)
    print(
        "Backtest Summary "
        f"trade_count={len(closed)} "
        f"win_rate={win_rate_pct:.2f}% "
        f"max_drawdown={max_drawdown * 100:.2f}% "
        f"total_pnl={total_pnl:.2f} "
        f"final_balance={final_balance:.2f}"
    )


if __name__ == "__main__":
    main()
