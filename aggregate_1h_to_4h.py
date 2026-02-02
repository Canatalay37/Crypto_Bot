from __future__ import annotations

import csv
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable


INPUT_PATH = Path("data/btcusdt_1h.csv")
OUTPUT_PATH = Path("data/btcusdt_4h.csv")


def _parse_ts(value: str) -> datetime:
    # CSV timestamp is UTC; accept common formats
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(value, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    raise ValueError(f"Unsupported timestamp format: {value}")


def _floor_to_4h(ts: datetime) -> datetime:
    hour = (ts.hour // 4) * 4
    return ts.replace(hour=hour, minute=0, second=0, microsecond=0)


def _iter_rows() -> Iterable[dict]:
    with INPUT_PATH.open("r", newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        for row in reader:
            if not row.get("timestamp"):
                continue
            yield row


def main() -> None:
    if not INPUT_PATH.exists():
        raise FileNotFoundError(f"Missing input CSV: {INPUT_PATH}")

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)

    # Aggregate 1H to 4H OHLCV
    buckets: dict[datetime, dict] = {}
    for row in _iter_rows():
        ts = _parse_ts(row["timestamp"])
        bucket = _floor_to_4h(ts)
        open_ = float(row["open"])
        high = float(row["high"])
        low = float(row["low"])
        close = float(row["close"])
        volume = float(row["volume"])

        if bucket not in buckets:
            buckets[bucket] = {
                "timestamp": bucket,
                "open": open_,
                "high": high,
                "low": low,
                "close": close,
                "volume": volume,
            }
        else:
            b = buckets[bucket]
            b["high"] = max(b["high"], high)
            b["low"] = min(b["low"], low)
            b["close"] = close
            b["volume"] += volume

    with OUTPUT_PATH.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["timestamp", "open", "high", "low", "close", "volume"])
        for ts in sorted(buckets.keys()):
            b = buckets[ts]
            writer.writerow(
                [
                    b["timestamp"].strftime("%Y-%m-%d %H:%M:%S"),
                    f"{b['open']}",
                    f"{b['high']}",
                    f"{b['low']}",
                    f"{b['close']}",
                    f"{b['volume']}",
                ]
            )

    print(f"Saved to {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
