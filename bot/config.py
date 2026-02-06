from __future__ import annotations

from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]

# Data
CSV_PATH = ROOT_DIR / "data" / "btcusdt_4h.csv"
SYMBOL = "BTCUSDT"

# Strategy
SHORT_MA_WINDOW = 3
LONG_MA_WINDOW = 8

# Broker
STARTING_BALANCE = 200.0
# If None, use full balance per buy
ORDER_SIZE = None
# Fraction of cash to risk per trade (e.g., 0.1 = 10%)
RISK_PER_TRADE = 0.4

# Logging
LOG_EVERY = 1
