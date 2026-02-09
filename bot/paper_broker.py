from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional


@dataclass
class Trade:
    side: str
    price: float
    quantity: float
    timestamp: datetime
    pnl: float = 0.0
    fee: float = 0.0


class PaperBroker:
    def __init__(
        self,
        starting_balance: float,
        order_size: Optional[float] = None,
        fee_rate: float = 0.0,
    ) -> None:
        self.cash = float(starting_balance)
        self.position_qty = 0.0
        self.entry_price = 0.0
        self.order_size = order_size
        self.fee_rate = fee_rate
        self.trades: List[Trade] = []

    def _log_trade(self, trade: Trade) -> None:
        self.trades.append(trade)

    def buy(
        self,
        price: float,
        timestamp: Optional[datetime] = None,
        quantity: Optional[float] = None,
    ) -> bool:
        # BUY can open long (flat) or close short (short -> flat)
        if self.position_qty > 0:
            return False
        if self.position_qty < 0:
            qty = abs(self.position_qty)
            pnl = (self.entry_price - price) * qty
            fee = qty * price * self.fee_rate
            self.cash += pnl - fee
            self.position_qty = 0.0
            self.entry_price = 0.0
            self._log_trade(Trade("BUY", price, qty, timestamp or datetime.utcnow(), pnl=pnl, fee=fee))
            return True
        qty = self._calc_quantity(price, quantity)
        if qty <= 0:
            return False
        fee = qty * price * self.fee_rate
        if fee > self.cash:
            return False
        self.cash -= fee
        self.position_qty = qty
        self.entry_price = price
        self._log_trade(Trade("BUY", price, qty, timestamp or datetime.utcnow(), fee=fee))
        return True

    def sell(self, price: float, timestamp: Optional[datetime] = None) -> bool:
        # SELL can close long (long -> flat) or open short (flat -> short)
        if self.position_qty > 0:
            qty = self.position_qty
            pnl = (price - self.entry_price) * qty
            fee = qty * price * self.fee_rate
            self.cash += pnl - fee
            self.position_qty = 0.0
            self.entry_price = 0.0
            self._log_trade(Trade("SELL", price, qty, timestamp or datetime.utcnow(), pnl=pnl, fee=fee))
            return True
        if self.position_qty < 0:
            return False
        qty = self._calc_quantity(price, None)
        if qty <= 0:
            return False
        fee = qty * price * self.fee_rate
        if fee > self.cash:
            return False
        self.cash -= fee
        self.position_qty = -qty
        self.entry_price = price
        self._log_trade(Trade("SELL", price, qty, timestamp or datetime.utcnow(), fee=fee))
        return True

    def equity(self, current_price: float) -> float:
        if self.position_qty > 0:
            unrealized = (current_price - self.entry_price) * self.position_qty
        elif self.position_qty < 0:
            unrealized = (self.entry_price - current_price) * abs(self.position_qty)
        else:
            unrealized = 0.0
        return self.cash + unrealized

    def _calc_quantity(self, price: float, quantity: Optional[float]) -> float:
        if price <= 0:
            return 0.0
        if quantity is not None:
            return max(0.0, float(quantity))
        if self.order_size is None:
            return self.cash / price
        return max(0.0, float(self.order_size))
