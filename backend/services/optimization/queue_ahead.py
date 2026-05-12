"""Canonical FIFO queue-ahead calculation for maker orders."""

from __future__ import annotations

from typing import Any, Iterable


DEFAULT_MAKER_QUEUE_AHEAD_FRACTION = 0.65


def _coerce_float(value: Any) -> float:
    if value is None:
        return 0.0
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _iter_levels(levels: Any) -> Iterable[tuple[float, float]]:
    for level in list(levels or []):
        if isinstance(level, dict):
            price = _coerce_float(level.get("price"))
            size = _coerce_float(level.get("size"))
        else:
            price = _coerce_float(getattr(level, "price", None))
            size = _coerce_float(getattr(level, "size", None))
        if price > 0 and size > 0:
            yield price, size


def compute_queue_ahead_shares(
    *,
    bids: Any,
    asks: Any,
    side: str,
    limit_price: float,
    maker_queue_ahead_fraction: float = DEFAULT_MAKER_QUEUE_AHEAD_FRACTION,
    depth_factor: float = 1.0,
) -> float:
    """Return shares ahead of a resting maker order under price-time priority.

    Better-priced same-side depth counts fully. Same-price depth counts by
    ``maker_queue_ahead_fraction`` because time priority inside one visible
    level is only partially observable.
    """
    side_norm = (side or "").upper()
    is_buy = side_norm in {"BUY", "BUY_YES", "BUY_NO"}
    levels = bids if is_buy else asks
    limit = float(limit_price)
    better_queue = 0.0
    same_level_size = 0.0

    for price, size in _iter_levels(levels):
        if is_buy:
            if price > limit + 1e-12:
                better_queue += size
            elif abs(price - limit) <= 1e-9:
                same_level_size += size
        else:
            if price < limit - 1e-12:
                better_queue += size
            elif abs(price - limit) <= 1e-9:
                same_level_size += size

    return (better_queue + same_level_size * float(maker_queue_ahead_fraction)) * float(
        depth_factor
    )


__all__ = [
    "DEFAULT_MAKER_QUEUE_AHEAD_FRACTION",
    "compute_queue_ahead_shares",
]
