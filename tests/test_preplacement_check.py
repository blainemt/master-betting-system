"""Pre-placement beats-ask-plus-fee gate: Nov 22 T2 must be refused."""
import json
from decimal import Decimal
from pathlib import Path

import pytest

from research.live_snipe.preplacement_check import (
    PreplacementRefusal,
    assert_allowed,
    ceil_to_centicent,
    check_ticket,
    kalshi_taker_fee,
    kalshi_taker_fee_per_contract,
    placement_receipt_legs,
)

ROOT = Path(__file__).resolve().parents[1]
T2_LEGS = ROOT / "data/real_bets/kalshi_nov22_T2_22leg_legs.json"


def test_taker_fee_is_ceil_to_centicent_of_cost_plus_raw_minus_cost():
    # P=0.5, C=1: raw fee = 0.07*0.5*0.5 = 0.0175, already on a centicent.
    assert kalshi_taker_fee(0.5, 1) == 0.0175
    # P=0.93, C=1: 0.93 + 0.07*0.93*0.07 = 0.934557 -> ceil 0.9346, fee 0.0046.
    assert kalshi_taker_fee(0.93, 1) == 0.0046
    total = Decimal("6.23") * Decimal("0.228") + Decimal("0.07") * Decimal("6.23") * Decimal(
        "0.228"
    ) * (1 - Decimal("0.228"))
    expected = float(ceil_to_centicent(total) - Decimal("6.23") * Decimal("0.228"))
    assert kalshi_taker_fee(0.228, 6.23) == expected
    assert kalshi_taker_fee_per_contract(0.93, 1) == 0.0046


def test_nov22_t2_22leg_ticket_is_refused():
    legs = json.loads(T2_LEGS.read_text())
    assert len(legs) == 22
    result = check_ticket(legs, fill_price=0.228)
    assert result.decision == "refuse"
    assert result.allowed is False
    assert result.n_legs == 22
    assert result.failing_legs
    assert len(result.failing_legs) == 22
    assert all(leg.reason == "p_lt_ask_plus_fee" for leg in result.failing_legs)
    # Stored T2 p is the calibrated NO-side value, not raw_p (~0.017).
    assert result.model_joint is not None
    assert result.model_joint == pytest.approx(
        _product(leg["p"] for leg in legs), rel=1e-12
    )
    assert result.fill_price == 0.228
    assert result.expected_misses == pytest.approx(
        sum(1 - leg["p"] for leg in legs), rel=1e-12
    )
    # The model's own joint was far below the fill price (blindspots memo: 0.004 vs 0.23).
    assert result.model_joint < 0.01
    assert result.fill_price > 0.2
    with pytest.raises(PreplacementRefusal):
        assert_allowed(result)


def test_synthetic_ticket_where_every_leg_beats_ask_plus_fee_is_allowed():
    legs = [
        {"ticker": "SYN-A", "side": "yes", "p": 0.95, "ask": 0.80},
        {"ticker": "SYN-B", "side": "no", "calibrated_p": 0.92, "market_ask": 0.85},
        {"ticker": "SYN-C", "side": "yes", "model_p": 0.99, "fill_ask": 0.90},
    ]
    result = check_ticket(legs)
    assert result.decision == "allow"
    assert result.allowed is True
    assert result.failing_legs == []
    assert result.n_legs == 3
    assert result.model_joint == pytest.approx(0.95 * 0.92 * 0.99, rel=1e-12)
    assert result.expected_misses == pytest.approx(
        (1 - 0.95) + (1 - 0.92) + (1 - 0.99), rel=1e-12
    )
    for leg, verdict in zip(legs, result.legs):
        assert verdict.failed is False
        assert verdict.p >= verdict.ask_plus_fee
        assert verdict.reason is None
    assert_allowed(result)

    records = placement_receipt_legs(legs, result)
    assert len(records) == 3
    for record, verdict in zip(records, result.legs):
        assert record["p"] == verdict.p
        assert record["ask"] == verdict.ask
        assert record["model_p"] == verdict.p
        assert record["market_ask"] == verdict.ask
        assert record["p_beats_ask_plus_fee"] is True
        assert record["p_field"] in {"p", "calibrated_p", "model_p"}
        assert record["ask_field"] in {"ask", "market_ask", "fill_ask"}
        assert record["fee"] == verdict.fee
        assert record["ask_plus_fee"] == verdict.ask_plus_fee


def test_raw_p_is_not_used_as_calibrated_p():
    # A T2-like row with only raw_p must not sneak through as p.
    result = check_ticket([{"ticker": "X", "raw_p": 0.98, "ask": 0.80}])
    assert result.decision == "refuse"
    assert result.failing_legs[0].reason == "missing_p"
    assert result.failing_legs[0].p is None


def _product(values):
    out = 1.0
    for value in values:
        out *= value
    return out
