from __future__ import annotations

import itertools
from dataclasses import dataclass
from typing import Dict


class RefundError(Exception):
    """Raised when a refund request is invalid."""


@dataclass(frozen=True)
class Refund:
    id: int
    order_id: str
    amount_cents: int


class RefundService:
    """Creates refunds for paid orders. Orders are kept in memory for the demo."""

    def __init__(self, paid_orders: Dict[str, int]):
        self._paid = dict(paid_orders)  # order id -> amount paid, in cents
        self._refunded: Dict[str, int] = {}
        self._ids = itertools.count(1)

    def create_refund(self, order_id: str, amount_cents: int) -> Refund:
        if order_id not in self._paid:
            raise RefundError(f"unknown order {order_id}")
        if amount_cents <= 0:
            raise RefundError("amount must be positive")
        already = self._refunded.get(order_id, 0)
        if already + amount_cents > self._paid[order_id]:
            raise RefundError("refund exceeds the amount paid")
        self._refunded[order_id] = already + amount_cents
        return Refund(id=next(self._ids), order_id=order_id, amount_cents=amount_cents)
