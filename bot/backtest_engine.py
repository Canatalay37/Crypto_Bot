from __future__ import annotations

from dataclasses import dataclass

from bot.data_feed import CSVDataFeed, Candle
from bot.paper_broker import PaperBroker
from bot.strategies.ma_crossover import MACrossoverStrategy


@dataclass
class BacktestResult:
    total_trades: int
    win_rate: float
    final_balance: float


class BacktestEngine:
    def __init__(self, log_every: int = 1, symbol: str = "SYMBOL") -> None:
        self.log_every = log_every
        self.symbol = symbol

    def run(
        self,
        feed: CSVDataFeed,
        strategy: MACrossoverStrategy,
        broker: PaperBroker,
    ) -> BacktestResult:
        last_price = 0.0
        start_balance = broker.cash
        for idx, candle in enumerate(feed.candles(), start=1):
            last_price = candle.close
            signal = strategy.on_price(candle.close)
            action = signal.action

            executed = False
            if action == "BUY":
                executed = broker.buy(candle.close, candle.timestamp)
            elif action == "SELL":
                executed = broker.sell(candle.close, candle.timestamp)

            if self.log_every and idx % self.log_every == 0:
                self._log_step(
                    idx,
                    candle,
                    broker,
                    start_balance,
                    signal.action,
                    signal.short_ma,
                    signal.long_ma,
                    executed,
                )

        final_balance = broker.equity(last_price) if last_price else broker.cash
        win_rate = self._win_rate(broker)
        return BacktestResult(
            total_trades=len(broker.trades),
            win_rate=win_rate,
            final_balance=final_balance,
        )

    def _log_step(
        self,
        idx: int,
        candle: Candle,
        broker: PaperBroker,
        start_balance: float,
        action: str,
        short_ma: float | None,
        long_ma: float | None,
        executed: bool,
    ) -> None:
        equity = broker.equity(candle.close)
        pnl = equity - start_balance
        suffix = "EXEC" if executed else "SKIP"
        short_val = f"{short_ma:.2f}" if short_ma is not None else "na"
        long_val = f"{long_ma:.2f}" if long_ma is not None else "na"
        print(
            f"[{idx}] {candle.timestamp} {self.symbol} "
            f"O={candle.open:.2f} H={candle.high:.2f} L={candle.low:.2f} C={candle.close:.2f} V={candle.volume:.2f} "
            f"MA{short_val}/{long_val} signal={action}({suffix}) "
            f"cash={broker.cash:.2f} pos={broker.position_qty:.6f} equity={equity:.2f} pnl={pnl:.2f}"
        )

    @staticmethod
    def _win_rate(broker: PaperBroker) -> float:
        closed = [t for t in broker.trades if t.side == "SELL"]
        if not closed:
            return 0.0
        wins = sum(1 for t in closed if t.pnl > 0)
        return wins / len(closed)
