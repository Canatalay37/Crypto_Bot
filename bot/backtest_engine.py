from __future__ import annotations

from dataclasses import dataclass

from bot.data_feed import CSVDataFeed, Candle
from bot.paper_broker import PaperBroker
from bot.strategies.ma_crossover import MACrossoverStrategy


@dataclass
class BacktestResult:
    trade_count: int
    win_rate: float
    total_pnl: float
    max_drawdown: float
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
        peak_equity = broker.equity(0.0)
        max_drawdown = 0.0
        for idx, candle in enumerate(feed.candles(), start=1):
            last_price = candle.close
            signal = strategy.generate_signal(candle)
            action = signal.action

            executed = False
            if action == "BUY":
                executed = broker.buy(candle.close, candle.timestamp)
                if executed and broker.trades:
                    last_trade = broker.trades[-1]
                    if broker.position_qty > 0:
                        print(
                            f"ENTRY side=LONG price={last_trade.price:.2f} "
                            f"size={last_trade.quantity:.6f}"
                        )
                    else:
                        print(
                            f"EXIT side=SHORT price={last_trade.price:.2f} "
                            f"pnl={last_trade.pnl:.2f} fee={last_trade.fee:.2f}"
                        )
            elif action == "SELL":
                executed = broker.sell(candle.close, candle.timestamp)
                if executed and broker.trades:
                    last_trade = broker.trades[-1]
                    if broker.position_qty < 0:
                        print(
                            f"ENTRY side=SHORT price={last_trade.price:.2f} "
                            f"size={last_trade.quantity:.6f}"
                        )
                    else:
                        print(
                            f"EXIT side=LONG price={last_trade.price:.2f} "
                            f"pnl={last_trade.pnl:.2f} fee={last_trade.fee:.2f}"
                        )
            strategy.on_fill(action, candle.close, executed, candle.timestamp)

            equity = broker.equity(candle.close)
            peak_equity = max(peak_equity, equity)
            if peak_equity > 0:
                drawdown = (peak_equity - equity) / peak_equity
                max_drawdown = max(max_drawdown, drawdown)
            if self.log_every and idx % self.log_every == 0 and executed:
                self._log_step(
                    idx,
                    candle,
                    broker,
                    start_balance,
                    signal.action,
                    signal.ema20,
                    signal.ema200_4h,
                    executed,
                )

        final_balance = broker.equity(last_price) if last_price else broker.cash
        closed = [t for t in broker.trades if t.pnl != 0.0]
        total_pnl = sum(t.pnl for t in closed)
        win_rate = self._win_rate(closed)
        return BacktestResult(
            trade_count=len(closed),
            win_rate=win_rate,
            total_pnl=total_pnl,
            max_drawdown=max_drawdown,
            final_balance=final_balance,
        )

    def _log_step(
        self,
        idx: int,
        candle: Candle,
        broker: PaperBroker,
        start_balance: float,
        action: str,
        ema20: float | None,
        ema200_4h: float | None,
        executed: bool,
    ) -> None:
        equity = broker.equity(candle.close)
        pnl = equity - start_balance
        exec_flag = "True" if executed else "False"
        short_val = f"{ema20:.2f}" if ema20 is not None else "na"
        long_val = f"{ema200_4h:.2f}" if ema200_4h is not None else "na"
        print(
            f"[{idx}] {candle.timestamp} {self.symbol} "
            f"O={candle.open:.2f} H={candle.high:.2f} L={candle.low:.2f} C={candle.close:.2f} V={candle.volume:.2f} "
            f"EMA20/EMA200(4H)={short_val}/{long_val} signal={action} executed={exec_flag} "
            f"cash={broker.cash:.2f} pos={broker.position_qty:.6f} equity={equity:.2f} pnl={pnl:.2f}"
        )

    @staticmethod
    def _win_rate(closed: list) -> float:
        if not closed:
            return 0.0
        wins = sum(1 for t in closed if t.pnl > 0)
        return wins / len(closed)
