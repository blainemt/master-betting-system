"""The daily reliability run must fail when real_kalshi lags settled jsonl tickets."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
import sys
sys.path.insert(0, str(ROOT))
from scripts.real_kalshi_leg_loader import (  # noqa: E402
    RealKalshiStaleError,
    check_real_kalshi_freshness,
    load_legs_payload,
)


def _row(date, ticker="KXNBAPTS-26NOV26TEST-AAA0-5"):
    return dict(source="real_kalshi", date=date, key=("R-JSONL", ticker, "yes"), p=0.8, y=1)


def _settled(placed_at, settled_time, ticker="KXMVECROSSCATEGORY-S2026TEST-ABCDEF"):
    return {
        "event": "settlement",
        "ticker": ticker,
        "result": "no",
        "placed_at": placed_at,
        "settled_time": settled_time,
    }


def test_freshness_fails_when_newest_real_kalshi_is_more_than_3_days_older():
    rows = [_row("2026-11-26")]
    jsonl = [_settled("2026-11-30T19:14:26-08:00", "2026-12-01T03:14:26.142343Z")]
    with pytest.raises(RealKalshiStaleError, match="4 days older") as exc:
        check_real_kalshi_freshness(rows, jsonl_rows=jsonl)
    assert exc.value.code != 0
    msg = str(exc.value)
    assert "2026-11-26" in msg
    assert "2026-11-30" in msg
    assert "max allowed is 3 days" in msg


def test_freshness_passes_when_lag_is_3_days_or_less():
    rows = [_row("2026-11-26"), _row("2026-11-27")]
    jsonl = [_settled("2026-11-30T14:12:36-08:00", "2026-12-01T03:29:46.151564Z")]
    info = check_real_kalshi_freshness(rows, jsonl_rows=jsonl)
    assert info["ok"] is True
    assert info["lag_days"] == 3
    assert str(info["newest_real"]) == "2026-11-27"
    assert str(info["newest_settled"]) == "2026-11-30"


def test_freshness_fails_when_there_are_no_real_kalshi_rows():
    jsonl = [_settled("2026-11-30T14:12:36-08:00", "2026-12-01T03:29:46.151564Z")]
    with pytest.raises(RealKalshiStaleError, match="no real_kalshi rows"):
        check_real_kalshi_freshness([dict(source="pick_log", date="2026-11-30")], jsonl_rows=jsonl)


def test_load_legs_payload_accepts_a_raw_list(tmp_path):
    path = tmp_path / "ticket_legs.json"
    path.write_text(json.dumps([
        {"ticker": "KXNBAPTS-26NOV30OKCBKN-BKNJRANDLE30-2", "side": "yes", "model_p": 0.9, "ask": 0.8},
        {"ticker": "KXNBAREB-26NOV30OKCBKN-OKCSGILGEOUS8-4", "side": "yes", "p": 0.7, "live_ask": 0.65},
    ]))
    legs, meta = load_legs_payload(path)
    assert meta == {}
    assert len(legs) == 2
    assert legs[0]["model_p"] == 0.9
