from __future__ import annotations

from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]

# Data
CSV_PATH = ROOT_DIR / "data" / "btcusdt_1h.csv"
SYMBOL = "BTCUSDT"

# Strategy
SHORT_MA_WINDOW = 5
LONG_MA_WINDOW = 21
MA_SEPARATION_PCT = 0.0015  # unused in breakout strategy
RSI_LONG_MIN = 0
RSI_SHORT_MAX = 100
STOP_LOSS_PCT = 0.012  # 1.2%
TAKE_PROFIT_PCT = 0.025  # 2.5%
TRADE_COOLDOWN_BARS = 0
BREAKOUT_WINDOW = 8
ATR_PERIOD = 7
ATR_MULT = 0.2

# Broker
STARTING_BALANCE = 200.0
# If None, use risk-based position size
ORDER_SIZE = None
# Fraction of equity to risk per trade (e.g., 0.04 = 4%)
RISK_PER_TRADE = 0.03
LEVERAGE = 3
MARGIN_MODE = "isolated"
BYBIT_TAKER_FEE = 0.00055

# Logging
LOG_EVERY = 1
