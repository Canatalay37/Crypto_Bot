from __future__ import annotations

from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]

# Data
CSV_PATH = ROOT_DIR / "data" / "btcusdt_4h.csv"
SYMBOL = "BTCUSDT"

# Strategy (trend + pullback)
EMA20_PERIOD = 20
EMA200_PERIOD = 200
RSI_PERIOD = 14
RSI_THRESHOLD = 48
ATR_PERIOD = 14
ATR_MULT = 1.0
STOP_LOSS_PCT = 0.0  # ATR-based stop will be used
TAKE_PROFIT_PCT = 0.0  # ATR-based take profit will be used
TRADE_COOLDOWN_BARS = 2

# Broker
STARTING_BALANCE = 200.0
# If None, use risk-based position size
ORDER_SIZE = None
# Fraction of equity to risk per trade (e.g., 0.02 = 2%)
RISK_PER_TRADE = 0.02
DAILY_MAX_RISK = 0.04
LEVERAGE = 2
MARGIN_MODE = "isolated"
BYBIT_TAKER_FEE = 0.00055

# Logging
LOG_EVERY = 1
