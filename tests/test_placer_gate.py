"""Placer gate: Nov 22 T2 must be refused; refusals log to a temp ledger."""
import json
from pathlib import Path

import pytest

from research.live_snipe.preplacement_check import kalshi_taker_fee_per_contract
from scripts.placer_gate import (
    MARGIN,
    PlacerGateRefusal,
    assert_placeable,
    check_placeable,
)

ROOT = Path(__file__).resolve().parents[1]
T2_LEGS = ROOT / "research" / "live_snipe" / "nov22_nfl" / "legs_T2.json"


def test_nov22_nfl_legs_t2_is_refused_and_logged(tmp_path):
    legs = json.loads(T2_LEGS.read_text())
    assert len(legs) == 22
    ledger = tmp_path / "placer_refusals.jsonl"
    result = check_placeable(
        legs,
        ticket_id="nov22_T2",
        ticket_name="nov22 NFL T2",
        placer="nov22_nfl/pick22.py",
        ledger_path=ledger,
    )
    assert result.decision == "refuse"
    assert result.allowed is False
    assert result.n_legs == 22
    # Blindspots asked for refusal on 21+ legs; all 22 fail the tighter gate.
    assert len(result.failing_legs) >= 21
    assert len(result.failing_legs) == 22
    assert all(leg.reason == "p_lt_ask_plus_fee_plus_margin" for leg in result.failing_legs)
    for verdict in result.failing_legs:
        assert verdict.p is not None and verdict.ask is not None and verdict.fee is not None
        assert verdict.threshold == pytest.approx(verdict.ask + verdict.fee + MARGIN)
        assert verdict.p < verdict.threshold
        assert verdict.margin == MARGIN

    lines = [json.loads(line) for line in ledger.read_text().splitlines() if line.strip()]
    assert len(lines) == 22
    for row, verdict in zip(lines, result.failing_legs):
        assert row["ticket_id"] == "nov22_T2"
        assert row["ticket_name"] == "nov22 NFL T2"
        assert row["placer"] == "nov22_nfl/pick22.py"
        assert row["leg_ticker"] == verdict.ticker
        assert row["p"] == verdict.p
        assert row["ask"] == verdict.ask
        assert row["fee"] == verdict.fee
        assert row["margin"] == MARGIN
        assert row["reason"] == "p_lt_ask_plus_fee_plus_margin"

    with pytest.raises(PlacerGateRefusal):
        assert_placeable(
            legs,
            ticket_id="nov22_T2",
            placer="nov22_nfl/pick22.py",
            ledger_path=tmp_path / "unused.jsonl",
        )


def test_synthetic_all_pass_ticket_is_allowed_and_writes_no_ledger(tmp_path):
    legs = [
        {"ticker": "KXNBAGAME-26DEC01BOSNYK", "side": "yes", "p": 0.95, "ask": 0.80, "game": "BOSNYK"},
        {
            "ticker": "KXNHLSPREAD-26DEC01EDMSTL",
            "side": "no",
            "calibrated_p": 0.92,
            "market_ask": 0.85,
        },
        {
            "ticker": "KXNFLTOTAL-26DEC01DALPHI",
            "side": "yes",
            "model_p": 0.99,
            "fill_ask": 0.90,
        },
    ]
    ledger = tmp_path / "placer_refusals.jsonl"
    result = check_placeable(
        legs,
        ticket_id="SYN-PASS",
        ticket_name="synthetic all-pass",
        placer="tests/test_placer_gate.py",
        ledger_path=ledger,
    )
    assert result.decision == "allow"
    assert result.allowed is True
    assert result.failing_legs == []
    assert result.n_legs == 3
    for verdict in result.legs:
        assert verdict.failed is False
        assert verdict.p >= verdict.threshold
        assert verdict.reason is None
        assert verdict.threshold == pytest.approx(verdict.ask + verdict.fee + MARGIN)
    assert not ledger.exists()
    assert_placeable(
        legs,
        ticket_id="SYN-PASS",
        placer="tests/test_placer_gate.py",
        ledger_path=ledger,
    )
    assert not ledger.exists()


def test_leg_that_beats_fee_but_not_the_one_cent_margin_is_refused(tmp_path):
    # P=0.93, C=1: fee is 0.0046, so ask + fee = 0.9346 and the gate is 0.9446.
    ask = 0.93
    fee = kalshi_taker_fee_per_contract(ask, 1)
    assert fee == 0.0046
    legs = [{"ticker": "SYN-EDGE", "side": "yes", "p": 0.94, "ask": ask}]
    ledger = tmp_path / "placer_refusals.jsonl"
    result = check_placeable(
        legs,
        ticket_id="SYN-MARGIN",
        placer="tests/test_placer_gate.py",
        ledger_path=ledger,
    )
    assert result.decision == "refuse"
    assert result.failing_legs[0].reason == "p_lt_ask_plus_fee_plus_margin"
    assert result.failing_legs[0].p < ask + fee + MARGIN
    assert result.failing_legs[0].p >= ask + fee
    rows = [json.loads(line) for line in ledger.read_text().splitlines()]
    assert len(rows) == 1
    assert rows[0]["ticket_id"] == "SYN-MARGIN"
    assert rows[0]["placer"] == "tests/test_placer_gate.py"
    assert rows[0]["leg_ticker"] == "SYN-EDGE"
    assert rows[0]["margin"] == MARGIN


def test_raw_p_only_is_missing_model_p_and_is_logged(tmp_path):
    ledger = tmp_path / "placer_refusals.jsonl"
    result = check_placeable(
        [{"ticker": "SYN-RAW", "raw_p": 0.98, "ask": 0.80}],
        ticket_id="SYN-RAW",
        placer="tests/test_placer_gate.py",
        ledger_path=ledger,
    )
    assert result.decision == "refuse"
    assert result.failing_legs[0].reason == "missing_p"
    assert result.failing_legs[0].p is None
    rows = [json.loads(line) for line in ledger.read_text().splitlines()]
    assert rows[0]["reason"] == "missing_p"
    assert rows[0]["p"] is None
    assert rows[0]["leg_ticker"] == "SYN-RAW"


def test_safe_ticket_caps_same_game_legs_at_two(tmp_path):
    def leg(ticker, p=0.96, ask=0.80):
        return {"ticker": ticker, "side": "yes", "p": p, "ask": ask}

    # Three legs in 26DEC01BOSNYK, one in another game. All beat ask+fee+1c.
    legs = [
        leg("KXNBAGAME-26DEC01BOSNYK"),
        leg("KXNBASPREAD-26DEC01BOSNYK-BOS"),
        leg("KXNBATOTAL-26DEC01BOSNYK-O"),
        leg("KXNHLGAME-26DEC01EDMSTL"),
    ]
    ledger = tmp_path / "placer_refusals.jsonl"
    allowed = check_placeable(
        legs[:2] + legs[3:],
        ticket_id="SAFE-OK",
        placer="tests/test_placer_gate.py",
        safe=True,
        ledger_path=ledger,
    )
    assert allowed.allowed is True
    assert not ledger.exists()

    refused = check_placeable(
        legs,
        ticket_id="SAFE-OVER",
        ticket_name="safe stack",
        placer="tests/test_placer_gate.py",
        safe=True,
        ledger_path=ledger,
    )
    assert refused.decision == "refuse"
    over = [leg for leg in refused.failing_legs if leg.reason == "too_many_same_game_legs"]
    assert len(over) == 3
    assert {leg.game for leg in over} == {"26DEC01BOSNYK"}
    rows = [json.loads(line) for line in ledger.read_text().splitlines()]
    assert len(rows) == 3
    assert all(row["ticket_id"] == "SAFE-OVER" for row in rows)
    assert all(row["placer"] == "tests/test_placer_gate.py" for row in rows)
    assert all(row["reason"] == "too_many_same_game_legs" for row in rows)
    assert all(row["margin"] == MARGIN for row in rows)
