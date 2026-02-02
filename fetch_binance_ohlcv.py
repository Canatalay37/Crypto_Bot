from __future__ import annotations

import csv
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable
from urllib.parse import urlencode
from urllib.request import urlopen


API_BASE = "https://api.binance.com/api/v3/klines"
SYMBOL = "BTCUSDT"
INTERVAL = "1h"
LIMIT = 1000
OUTPUT_PATH = Path("data/btcusdt_1h.csv")


def _to_millis(dt: datetime) -> int:
    return int(dt.replace(tzinfo=timezone.utc).timestamp() * 1000)


def _ms_to_utc_datetime(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def _fetch_klines(start_ms: int, end_ms: int) -> list[list]:
    params = {
        "symbol": SYMBOL,
        "interval": INTERVAL,
        "startTime": start_ms,
        "endTime": end_ms,
        "limit": LIMIT,
    }
    url = f"{API_BASE}?{urlencode(params)}"
    with urlopen(url) as response:
        return json.loads(response.read().decode("utf-8"))


def _iter_ohlcv(start_dt: datetime, end_dt: datetime) -> Iterable[list]:
    # Binance pagination: move startTime forward by 1 interval after each batch
    start_ms = _to_millis(start_dt)
    end_ms = _to_millis(end_dt)
    interval_ms = 60 * 60 * 1000
    while start_ms < end_ms:
        data = _fetch_klines(start_ms, end_ms)
        if not data:
            break
        for row in data:
            yield row
        last_open_ms = data[-1][0]
        start_ms = last_open_ms + interval_ms
        time.sleep(0.2)


def main() -> None:
    start_dt = datetime(2020, 1, 1, tzinfo=timezone.utc)
    end_dt = datetime(2022, 12, 31, tzinfo=timezone.utc)

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    # CSV kolon sırası: timestamp, open, high, low, close, volume
    with OUTPUT_PATH.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["timestamp", "open", "high", "low", "close", "volume"])
        for row in _iter_ohlcv(start_dt, end_dt):
            open_time_ms = int(row[0])
            writer.writerow(
                [
                    _ms_to_utc_datetime(open_time_ms),
                    row[1],
                    row[2],
                    row[3],
                    row[4],
                    row[5],
                ]
            )

    print(f"Saved to {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
