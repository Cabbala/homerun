from __future__ import annotations

import pytest

from services.optimization.queue_ahead import compute_queue_ahead_shares


_BIDS = [
    {"price": 0.52, "size": 40},
    {"price": 0.51, "size": 80},
    {"price": 0.50, "size": 60},
]
_ASKS = [
    {"price": 0.53, "size": 30},
    {"price": 0.54, "size": 50},
    {"price": 0.55, "size": 100},
]


def test_buy_below_top_counts_better_and_same_level_queue():
    queue = compute_queue_ahead_shares(
        bids=_BIDS,
        asks=_ASKS,
        side="BUY",
        limit_price=0.50,
    )
    assert queue == pytest.approx(40 + 80 + 60 * 0.65)


def test_sell_above_top_counts_better_and_same_level_queue():
    queue = compute_queue_ahead_shares(
        bids=_BIDS,
        asks=_ASKS,
        side="SELL",
        limit_price=0.55,
    )
    assert queue == pytest.approx(30 + 50 + 100 * 0.65)


def test_depth_factor_scales_result():
    fresh = compute_queue_ahead_shares(
        bids=_BIDS,
        asks=_ASKS,
        side="BUY",
        limit_price=0.50,
    )
    stale = compute_queue_ahead_shares(
        bids=_BIDS,
        asks=_ASKS,
        side="BUY",
        limit_price=0.50,
        depth_factor=0.5,
    )
    assert stale == pytest.approx(fresh * 0.5)


def test_pricelevel_inputs_and_buy_aliases():
    from services.backtest.book_replay import PriceLevel

    bids = [PriceLevel(price=0.50, size=100.0)]
    asks = [PriceLevel(price=0.51, size=50.0)]

    expected = compute_queue_ahead_shares(
        bids=bids,
        asks=asks,
        side="BUY",
        limit_price=0.50,
    )
    assert compute_queue_ahead_shares(
        bids=bids,
        asks=asks,
        side="BUY_YES",
        limit_price=0.50,
    ) == pytest.approx(expected)
    assert expected == pytest.approx(65.0)


def test_malformed_levels_are_ignored():
    queue = compute_queue_ahead_shares(
        bids=[
            {"price": 0.50, "size": 100},
            {"price": 0.49},
            {"size": 200},
            {"price": "bad", "size": 50},
        ],
        asks=None,
        side="BUY",
        limit_price=0.50,
    )
    assert queue == pytest.approx(65.0)
