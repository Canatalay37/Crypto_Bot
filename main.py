from __future__ import annotations

from bot.config import (
    CSV_PATH,
    LOG_EVERY,
    LONG_MA_WINDOW,
    ORDER_SIZE,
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
    broker = PaperBroker(STARTING_BALANCE, order_size=ORDER_SIZE)
    strategy = MACrossoverStrategy(SHORT_MA_WINDOW, LONG_MA_WINDOW)

    last_price = 0.0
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
                    risk_cash = broker.cash * RISK_PER_TRADE
                    qty = risk_cash / candle.close if candle.close > 0 else 0.0
                if qty > 0:
                    executed = broker.buy(candle.close, candle.timestamp, quantity=qty)
                    if executed and broker.trades:
                        last_trade = broker.trades[-1]
                        if broker.position_qty > 0:
                            print(f"OPEN LONG price={last_trade.price}")
                        else:
                            print(f"CLOSE SHORT price={last_trade.price} pnl={last_trade.pnl:.2f}")
        elif action == "SELL":
            if broker.position_qty >= 0:
                if broker.position_qty > 0:
                    qty = broker.position_qty
                elif ORDER_SIZE is not None:
                    qty = ORDER_SIZE
                else:
                    risk_cash = broker.cash * RISK_PER_TRADE
                    qty = risk_cash / candle.close if candle.close > 0 else 0.0
                if qty > 0:
                    executed = broker.sell(candle.close, candle.timestamp)
                    if executed and broker.trades:
                        last_trade = broker.trades[-1]
                        if broker.position_qty < 0:
                            print(f"OPEN SHORT price={last_trade.price}")
                        else:
                            print(f"CLOSE LONG price={last_trade.price} pnl={last_trade.pnl:.2f}")
        strategy.on_fill(action, candle.close, executed, candle.timestamp)

        if executed:
            equity = broker.equity(candle.close)
            print(
                f"{candle.timestamp} {SYMBOL} signal={action} "
                f"qty={qty:.6f} cash={broker.cash:.2f} "
                f"position={broker.position_qty:.6f} equity={equity:.2f}"
            )

        if LOG_EVERY and idx % LOG_EVERY == 0 and not executed:
            equity = broker.equity(candle.close)
            print(
                f"{candle.timestamp} {SYMBOL} signal={action} "
                f"cash={broker.cash:.2f} position={broker.position_qty:.6f} "
                f"equity={equity:.2f}"
            )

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
        f"total_pnl={total_pnl:.2f} "
        f"final_balance={final_balance:.2f}"
    )


if __name__ == "__main__":
    main()
