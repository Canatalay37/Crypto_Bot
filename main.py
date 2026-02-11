from __future__ import annotations

from datetime import datetime, timezone

from bot.backtest import run_backtest
from bot.config import (
    ATR_MULT,
    ATR_PERIOD,
    BYBIT_TAKER_FEE,
    CSV_PATH,
    DAILY_MAX_RISK,
    EMA20_PERIOD,
    EMA200_PERIOD,
    LEVERAGE,
    ORDER_SIZE,
    RISK_PER_TRADE,
    RSI_PERIOD,
    RSI_THRESHOLD,
    STARTING_BALANCE,
    STOP_LOSS_PCT,
    TAKE_PROFIT_PCT,
    TRADE_COOLDOWN_BARS,
    SYMBOL,
)
from bot.data_feed import CSVDataFeed
from bot.paper_broker import PaperBroker
from bot.risk_manager import RiskManager
from bot.strategy import TrendPullbackStrategy


def main() -> None:
    feed = CSVDataFeed(CSV_PATH)
    broker = PaperBroker(STARTING_BALANCE, order_size=ORDER_SIZE, fee_rate=BYBIT_TAKER_FEE)
    strategy = TrendPullbackStrategy(
        ema20_period=EMA20_PERIOD,
        ema200_period=EMA200_PERIOD,
        rsi_period=RSI_PERIOD,
        atr_period=ATR_PERIOD,
        atr_mult=ATR_MULT,
        rsi_threshold=RSI_THRESHOLD,
        rr_multiple=2.5,
    )
    risk_manager = RiskManager(
        risk_per_trade=RISK_PER_TRADE,
        daily_max_risk=DAILY_MAX_RISK,
        cooldown_bars=TRADE_COOLDOWN_BARS,
    )

    result = run_backtest(
        feed=feed,
        strategy=strategy,
        broker=broker,
        risk_manager=risk_manager,
        start=datetime(2020, 1, 1, tzinfo=timezone.utc),
        end=datetime(2022, 12, 31, tzinfo=timezone.utc),
    )

    print("-" * 72)
    print(
        "Backtest Summary "
        f"trade_count={result.trade_count} "
        f"win_rate={result.win_rate*100:.2f}% "
        f"max_drawdown={result.max_drawdown*100:.2f}% "
        f"profit_factor={result.profit_factor:.2f} "
        f"final_balance={result.final_balance:.2f}"
    )


if __name__ == "__main__":
    main()
