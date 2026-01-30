from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterable, Optional


@dataclass
class Candle:
    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float


class CSVDataFeed:
    def __init__(self, csv_path: Path | str) -> None:
        self.csv_path = Path(csv_path)

    def candles(self) -> Iterable[Candle]:
        with self.csv_path.open("r", newline="", encoding="utf-8") as file:
            reader = csv.DictReader(file)
            if reader.fieldnames is None:
                return
            time_key = self._find_key(reader.fieldnames, {"timestamp", "date", "time", "datetime"})
            open_key = self._find_key(reader.fieldnames, {"open", "o"})
            high_key = self._find_key(reader.fieldnames, {"high", "h"})
            low_key = self._find_key(reader.fieldnames, {"low", "l"})
            close_key = self._find_key(reader.fieldnames, {"close", "closing", "c"})
            volume_key = self._find_key(reader.fieldnames, {"volume", "vol", "v"})
            for row in reader:
                close = self._to_float(row.get(close_key)) if close_key else None
                if close is None:
                    continue
                open_ = self._to_float(row.get(open_key)) if open_key else close
                high = self._to_float(row.get(high_key)) if high_key else close
                low = self._to_float(row.get(low_key)) if low_key else close
                volume = self._to_float(row.get(volume_key)) if volume_key else 0.0
                if None in (open_, high, low):
                    open_ = open_ if open_ is not None else close
                    high = high if high is not None else close
                    low = low if low is not None else close
                timestamp = self._to_datetime(row.get(time_key))
                yield Candle(
                    timestamp=timestamp,
                    open=open_,
                    high=high,
                    low=low,
                    close=close,
                    volume=volume or 0.0,
                )

    @staticmethod
    def _find_key(fieldnames: Iterable[str], candidates: set[str]) -> str | None:
        candidates_lower = {c.lower() for c in candidates}
        for name in fieldnames:
            if name in candidates:
                return name
            if name.lower() in candidates_lower:
                return name
        return None

    @staticmethod
    def _to_float(value: Optional[str]) -> Optional[float]:
        if value is None:
            return None
        try:
            return float(value)
        except ValueError:
            return None

    @staticmethod
    def _to_datetime(value: Optional[str]) -> datetime:
        if value is None:
            return datetime.utcnow()
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%Y-%m-%d %H:%M"):
            try:
                return datetime.strptime(value, fmt)
            except ValueError:
                continue
        return datetime.utcnow()
