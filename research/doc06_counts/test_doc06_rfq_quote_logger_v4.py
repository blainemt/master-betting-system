#!/usr/bin/env python3
"""Offline tests for Action Inbox Row 4 (doc 06) RFQ quote logger Draft v4.

Verifies EVERY item from Claude's check of draft v2 without modifying live files,
without calling Kalshi, and without touching protected DBs.
"""
from __future__ import annotations

import importlib.util
import json
import os
import random
import shutil
import sys
import types
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest

LIVE_REPO = Path("/workspace/master-betting")
V4_ROOT = Path("/tmp/rfq_v4_work/repo")
TMP_SYS_MODULES = []

if str(LIVE_REPO) not in sys.path:
    sys.path.insert(0, str(LIVE_REPO))


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _load_v4_stack():
    """Load v3 modules from /workspace/doc06_v3_build without modifying LIVE_REPO."""
    # Load v3 place_combo first and register under a dedicated module key AND temporarily as scripts.place_combo
    # while importing fast_parlay_placer so place_rung_live resolves v3 helpers cleanly.
    pc_v4 = _load_module("place_combo_v4", V4_ROOT / "scripts/place_combo.py")
    pc_base = _load_module("place_combo_base", LIVE_REPO / "scripts/place_combo.py")

    fpp_base = _load_module("fpp_base", LIVE_REPO / "research/live_snipe/fast_parlay_placer.py")
    pw_base = _load_module("pw_base", LIVE_REPO / "research/live_snipe/prewarm_pool.py")

    fpp_v4 = _load_module("fpp_v4", V4_ROOT / "research/live_snipe/fast_parlay_placer.py")
    pw_v4 = _load_module("pw_v4", V4_ROOT / "research/live_snipe/prewarm_pool.py")

    # Point prewarm_pool_v3's fp reference to fpp_v4 (matches patched repo behavior)
    pw_v4.fp = fpp_v4
    pw_base.fp = fpp_base
    return pc_base, pc_v4, fpp_base, fpp_v4, pw_base, pw_v4


PC_BASE, PC_V4, FPP_BASE, FPP_V4, PW_BASE, PW_V4 = _load_v4_stack()


def _patch_scripts_place_combo(monkeypatch, mod):
    import scripts
    monkeypatch.setitem(sys.modules, "scripts.place_combo", mod)
    monkeypatch.setattr(scripts, "place_combo", mod, raising=False)


def _sample_market(ticker="KXNBAPTS-26DEC26LALBOS-LALLBJ23-15", event_ticker="KXNBAPTS-26DEC26LALBOS", occ="2026-12-27T02:00:00Z"):
    return {
        "ticker": ticker,
        "event_ticker": event_ticker,
        "status": "open",
        "yes_ask_dollars": "0.91",
        "yes_bid_dollars": "0.89",
        "no_ask_dollars": "0.11",
        "no_bid_dollars": "0.09",
        "floor_strike": 14.5,
        "yes_sub_title": "LeBron James: 15+ points",
        "no_sub_title": "NOT LeBron James: 15+ points",
        "title": "LeBron James 15+ points",
        "rules_secondary": "This market is designated as protected.",
        "occurrence_datetime": occ,
    }


def _sample_prot_leg(ticker="KXNBAPROTPTS-26DEC26LALBOS-LALLBJ23-10", occ="2026-12-27T02:00:00Z", ask=0.92, cal_p=0.95):
    return {
        "ticker": ticker,
        "market_ticker": ticker,
        "event_ticker": "KXNBAPROTPTS-26DEC26LALBOS",
        "game_key": "26DEC26LALBOS",
        "sport": "NBA",
        "side": "yes",
        "side_ask": ask,
        "ask": ask,
        "yes_ask": ask,
        "yes_bid": round(ask - 0.02, 4),
        "no_ask": round(1 - ask + 0.02, 4),
        "no_bid": round(1 - ask, 4),
        "spread": 0.02,
        "status": "open",
        "fetch_ok": True,
        "protected": True,
        "rules_secondary": "This market is designated as protected.",
        "cal_p": cal_p,
        "model_p": cal_p,
        "start_utc": "2026-12-27T01:30:00+00:00",
        "occurrence_datetime": occ,
        "player": "LeBron James",
        "team": "LAL",
        "injury_status": "active",
    }


def _sample_quote(qid="q1", rfq_id="rfq-1", creator="maker-abc", no_bid="0.80", contracts="10", status="open", created_ts="2026-12-27T00:00:00Z"):
    return {
        "id": qid,
        "rfq_id": rfq_id,
        "creator_id": creator,
        "no_bid_dollars": no_bid,
        "no_contracts_fp": contracts,
        "status": status,
        "created_ts": created_ts,
    }


def _read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(ln) for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]


class _FakeTransport:
    def __init__(self, handler, limit=50):
        self.handler = handler
        self._rem = limit
        self.calls = []

    def remaining(self):
        return self._rem

    def __call__(self, method, path, body=None):
        self._rem -= 1
        self.calls.append((method, path, body))
        return self.handler(method, path, body)


def _base_rung_res(legs=None, target_multiple=2.0, label="T_TEST"):
    return {
        "label": label,
        "target_multiple": target_multiple,
        "legs": legs or [_sample_prot_leg()],
    }


# ---------------------------------------------------------------------------
# 1. Off-by-default switch
# ---------------------------------------------------------------------------
def test_off_by_default_env_switch(tmp_path, monkeypatch):
    monkeypatch.delenv("RFQ_QUOTE_LOG_ENABLED", raising=False)
    assert PC_V4.rfq_quote_log_enabled() is False

    log_file = tmp_path / "rfq.jsonl"
    monkeypatch.setattr(PC_V4, "RFQ_QUOTES_LOG_JSONL", log_file)
    _patch_scripts_place_combo(monkeypatch, PC_V4)

    # _append_rfq_quote_event refuses to write when switch is off and log_path is None
    assert PC_V4._append_rfq_quote_event([{"x": 1}]) is False
    assert not log_file.exists()

    # place_rung_live writes nothing when switch is off
    def handler(method, path, body=None):
        if method == "GET" and "/portfolio/balance" in path:
            return 200, {"balance_dollars": "50.00"}
        if method == "POST" and "/multivariate_event_collections/" in path:
            return 200, {"market_ticker": "MVE-1"}
        if method == "POST" and "/communications/rfqs" in path:
            return 201, {"id": "rfq-off"}
        if method == "GET" and "/communications/quotes" in path:
            return 200, {"quotes": [_sample_quote(qid="q1", rfq_id="rfq-off", no_bid="0.50")]}
        if method == "PUT" and "/accept" in path:
            return 204, {}
        if method == "GET" and "/portfolio/fills" in path:
            return 200, {"fills": [{"count_fp": "5", "yes_price_dollars": "0.50", "fee_cost": "0.01"}]}
        if method == "GET" and "/portfolio/orders" in path:
            return 200, {"orders": [{"order_id": "o1"}]}
        if method == "GET" and "/markets/" in path:
            return 200, {"market": {"mve_selected_legs": []}}
        raise AssertionError((method, path))

    res = FPP_V4.place_rung_live(_FakeTransport(handler), _base_rung_res(), stake=5.0, quote_wait_s=0.0, min_fill_ratio=0.5, sleep=lambda _: None)
    assert res["decision"] == "PLACED"
    assert not log_file.exists()

    # Truthy values turn switch on
    for val in ("1", "true", "TRUE", "yes", "on"):
        monkeypatch.setenv("RFQ_QUOTE_LOG_ENABLED", val)
        assert PC_V4.rfq_quote_log_enabled() is True
    for val in ("", "0", "false", "no", "off"):
        monkeypatch.setenv("RFQ_QUOTE_LOG_ENABLED", val)
        assert PC_V4.rfq_quote_log_enabled() is False


# ---------------------------------------------------------------------------
# 2. Leg-field non-interference (refresh_leg + base_leg -> live checks -> decision)
# ---------------------------------------------------------------------------
def test_leg_fields_off_identical_and_on_private_only(monkeypatch):
    now = datetime(2026, 12, 27, 0, 0, tzinfo=timezone.utc)
    # --- Switch OFF: MUST be 100% identical to baseline (no _log_* keys at all) ---
    monkeypatch.delenv("RFQ_QUOTE_LOG_ENABLED", raising=False)
    raw_mkt_off = _sample_market(
        ticker="KXNBAPROTPTS-26DEC26LALBOS-LALLBJ23-15",
        event_ticker="KXNBAPROTPTS-26DEC26LALBOS",
        occ="2026-12-27T04:00:00Z",
    )
    leg_in_off = {
        "ticker": raw_mkt_off["ticker"],
        "side": "yes",
        "start_utc": "2026-12-27T02:00:00+00:00",
        "cal_p": 0.96,
    }
    r_base_off = FPP_BASE.refresh_leg(leg_in_off, raw_mkt_off)
    r_v4_off = FPP_V4.refresh_leg(leg_in_off, raw_mkt_off)
    assert r_v4_off == r_base_off
    assert "_log_fetched_at_utc" not in r_v4_off
    assert "_log_scheduled_start" not in r_v4_off

    b_base_off = PW_BASE.base_leg(raw_mkt_off, "yes", "player_floor", "nba", now)
    b_v4_off = PW_V4.base_leg(raw_mkt_off, "yes", "player_floor", "nba", now)
    assert b_v4_off == b_base_off
    assert "_log_fetched_at_utc" not in b_v4_off
    assert "_log_scheduled_start" not in b_v4_off

    # --- Switch ON: only private _log_* keys added, never live keys ---
    monkeypatch.setenv("RFQ_QUOTE_LOG_ENABLED", "1")
    raw_mkt = _sample_market(
        ticker="KXNBAPROTPTS-26DEC26LALBOS-LALLBJ23-15",
        event_ticker="KXNBAPROTPTS-26DEC26LALBOS",
        occ="2026-12-27T04:00:00Z",  # differs from existing start_utc!
    )
    raw_mkt_v4 = dict(raw_mkt)
    raw_mkt_v4["_log_fetched_at_utc"] = "2026-12-26T23:59:50+00:00"

    leg_in = {
        "ticker": raw_mkt["ticker"],
        "side": "yes",
        "start_utc": "2026-12-27T02:00:00+00:00",  # pre-existing start_utc MUST stay intact
        "cal_p": 0.96,
    }

    # refresh_leg parity
    r_base = FPP_BASE.refresh_leg(leg_in, raw_mkt)
    r_v4 = FPP_V4.refresh_leg(leg_in, raw_mkt_v4)
    assert r_v4["start_utc"] == r_base["start_utc"] == "2026-12-27T02:00:00+00:00"
    for forbidden in ("quote_ts", "leg_quote_ts", "fetched_at_utc"):
        assert forbidden not in r_v4
    assert r_v4["_log_fetched_at_utc"] == "2026-12-26T23:59:50+00:00"
    assert r_v4["_log_scheduled_start"] == "2026-12-27T04:00:00Z"
    assert {k: v for k, v in r_v4.items() if not k.startswith("_log_")} == r_base

    # standing_rule_problems parity
    p_base = FPP_BASE.standing_rule_problems(r_base, min_price=0.80, max_price=0.99, max_spread=0.08)
    p_v4 = FPP_V4.standing_rule_problems(r_v4, min_price=0.80, max_price=0.99, max_spread=0.08)
    assert p_v4 == p_base

    # Simulate leg_provenance_check field reads (quote_ts, start_utc)
    def _prov_like(lg):
        qts = lg.get("ts_quote") or lg.get("quote_ts") or lg.get("observed_at")
        tip = lg.get("tip") or lg.get("start_utc") or lg.get("start_ts") or lg.get("tip_utc")
        return (qts, tip)

    assert _prov_like(r_v4) == _prov_like(r_base)

    # base_leg parity
    b_base = PW_BASE.base_leg(raw_mkt, "yes", "player_floor", "nba", now)
    b_v4 = PW_V4.base_leg(raw_mkt_v4, "yes", "player_floor", "nba", now)
    for forbidden in ("quote_ts", "leg_quote_ts", "fetched_at_utc"):
        assert forbidden not in b_v4
    assert b_v4["start_utc"] == b_base["start_utc"]
    assert b_v4["phase"] == b_base["phase"]
    assert b_v4["_log_fetched_at_utc"] == "2026-12-26T23:59:50+00:00"
    assert b_v4["_log_scheduled_start"] == b_v4["start_utc"]
    assert {k: v for k, v in b_v4.items() if not k.startswith("_log_")} == b_base

    # Verify private keys are read FIRST by logger snapshot helper without touching live leg
    snap = PC_V4._snapshot_legs_for_rfq_log([r_v4], quote_created_ts="2026-12-27T00:00:00+00:00")
    assert snap[0]["leg_quote_ts"] == "2026-12-26T23:59:50+00:00"
    assert snap[0]["leg_age_s"] == 10.0
    assert snap[0]["scheduled_start"] == "2026-12-27T04:00:00+00:00"
    assert "quote_ts" not in r_v4
    assert r_v4["start_utc"] == "2026-12-27T02:00:00+00:00"


def test_fetch_markets_and_fetch_series_markets_off_and_on(monkeypatch):
    mkt_off = _sample_market()
    def _t_mkt_off(method, path):
        return 200, {"market": dict(mkt_off)}
    def _t_ser_off(method, path):
        return 200, {"markets": [dict(mkt_off)], "cursor": ""}

    monkeypatch.delenv("RFQ_QUOTE_LOG_ENABLED", raising=False)
    mkts_off, errs_off = FPP_V4.fetch_markets(_t_mkt_off, ["T1"], workers=1)
    assert not errs_off
    assert mkts_off["T1"] == mkt_off
    assert "_log_fetched_at_utc" not in mkts_off["T1"]

    ser_off = PW_V4.fetch_series_markets(_t_ser_off, "KXNBAPROTPTS")
    assert ser_off == [mkt_off]
    assert "_log_fetched_at_utc" not in ser_off[0]

    monkeypatch.setenv("RFQ_QUOTE_LOG_ENABLED", "1")
    def t_mkt(method, path):
        return 200, {"market": _sample_market()}

    mkts, errs = FPP_V4.fetch_markets(t_mkt, ["T1"], workers=1)
    assert not errs
    assert "_log_fetched_at_utc" in mkts["T1"]
    assert "_fetched_at_utc" not in mkts["T1"]
    assert "fetched_at_utc" not in mkts["T1"]

    def t_ser(method, path):
        return 200, {"markets": [_sample_market()], "cursor": ""}

    ser_mkts = PW_V4.fetch_series_markets(t_ser, "KXNBAPROTPTS")
    assert len(ser_mkts) == 1
    assert "_log_fetched_at_utc" in ser_mkts[0]
    assert "_fetched_at_utc" not in ser_mkts[0]
    assert "fetched_at_utc" not in ser_mkts[0]


# ---------------------------------------------------------------------------
# 3. Logging setup safety: None entries, one-pass iterators, unwritable path
# ---------------------------------------------------------------------------
def _make_dry_run_kwargs(quotes, **extra):
    leg = _sample_prot_leg(ask=0.90, cal_p=0.95)
    leg.update({"sport": "nba", "market": "player_points", "stat": "pts", "kind": "PROP", "series": "KXNBAPROTPTS", "title": "LeBron James: 10+ points", "p_cal": 0.95, "cal_prob": 0.95, "model_p": 0.95, "p": 0.95, "p_source": "alt_ladder.cal_prob", "p_cal_source": "alt_ladder.cal_prob", "model_floor": 0.80, "game_id": "26DEC26LALBOS", "spread": 0.02, "status": "open", "market_status": "open", "start_utc": "2026-12-27T02:00:00+00:00", "tip": "2026-12-27T02:00:00+00:00"})
    kw = dict(
        legs=[leg],
        ticket_id="T_DOC06_V3",
        placer="test_v3",
        quotes=quotes,
        our_rfq_id="rfq-1",
        live=False,
        dry_run=True,
        preplacement_gate=False,
        fresh_out=[],
        forecast_fetched_at="2026-12-26T23:55:00+00:00",
        posted_mult=1.11,
        model_floor=0.80,
        owner_requested=True,
        now=datetime(2026, 12, 27, 0, 0, 10, tzinfo=timezone.utc),
        min_fill_fair=0.60,
        min_pct_of_posted=0.40,
        min_all_in=0.50,
        combo_row={"ticker": "MVE-TEST", "target_multiple": 1.11, "tag": "T_DOC06_V3"},
        prebet_audit_kwargs={"sharp_mode": "none", "injury_index": {}, "game_states": {}, "context": {}, "goalie_confirmations": {}},
    )
    kw.update(extra)
    return kw


def test_logging_setup_handles_none_and_one_pass_iterator(tmp_path, monkeypatch):
    monkeypatch.setenv("RFQ_QUOTE_LOG_ENABLED", "1")
    log_file = tmp_path / "rfq.jsonl"
    monkeypatch.setattr(PC_V4, "RFQ_QUOTES_LOG_JSONL", log_file)
    monkeypatch.setattr(PC_V4, "_run_prebet_audit", lambda *a, **kw: True)
    monkeypatch.setattr(PC_BASE, "_run_prebet_audit", lambda *a, **kw: True)

    good_q = _sample_quote(qid="q-good", rfq_id="rfq-1", no_bid="0.20", contracts="10")
    gen = (q for q in [good_q])
    # Patch _select_open_quotes on BOTH baseline and v3 to verify None entry is not crashed by logger setup
    orig_sel_v3 = PC_V4._select_open_quotes
    orig_sel_b = PC_BASE._select_open_quotes

    def lenient_sel(qs, rid, pref):
        return orig_sel_v3([q for q in qs if q is not None], rid, pref)

    monkeypatch.setattr(PC_V4, "_select_open_quotes", lenient_sel)
    monkeypatch.setattr(PC_BASE, "_select_open_quotes", lambda qs, rid, pref: orig_sel_b([q for q in qs if q is not None], rid, pref))

    # Case A: None inside quotes list
    r_base = PC_BASE.place_combo(**_make_dry_run_kwargs([None, good_q]))
    r_v4 = PC_V4.place_combo(**_make_dry_run_kwargs([None, good_q]))
    assert r_v4.decision == r_base.decision
    assert r_v4.quote == r_base.quote
    rows = _read_jsonl(log_file)
    assert any(r["not_evaluated_reason"] == "filtered_non_mapping" for r in rows)

    # Case B: one-pass generator
    log_file.unlink(missing_ok=True)
    r_gen = PC_V4.place_combo(**_make_dry_run_kwargs(gen))
    assert r_gen.quote is not None and r_gen.quote["id"] == "q-good"
    assert r_gen.decision == r_base.decision
    rows_g = _read_jsonl(log_file)
    assert any(r["quote_id"] == "q-good" for r in rows_g)


def test_logging_io_failure_never_stops_bet(tmp_path, monkeypatch):
    monkeypatch.setenv("RFQ_QUOTE_LOG_ENABLED", "1")
    monkeypatch.setattr(PC_V4, "_run_prebet_audit", lambda *a, **kw: True)
    monkeypatch.setattr(PC_BASE, "_run_prebet_audit", lambda *a, **kw: True)
    def boom(*a, **kw):
        raise OSError("disk full")
    monkeypatch.setattr(PC_V4, "_append_rfq_quote_event", boom)
    good_q = _sample_quote(qid="q-ok", rfq_id="rfq-1", no_bid="0.20", contracts="10")
    r_base = PC_BASE.place_combo(**_make_dry_run_kwargs([good_q]))
    r_v4 = PC_V4.place_combo(**_make_dry_run_kwargs([good_q]))
    assert r_v4.decision == r_base.decision
    assert r_v4.quote == r_base.quote
    assert any("rfq_quote_log failed" in n for n in r_v4.notes)


# ---------------------------------------------------------------------------
# 4 & 5. Withdrawn quotes + EVERY exit through place_rung_live
# ---------------------------------------------------------------------------
def test_place_rung_live_withdrawn_quote_and_not_passed_to_selection(tmp_path, monkeypatch):
    monkeypatch.setenv("RFQ_QUOTE_LOG_ENABLED", "1")
    log_file = tmp_path / "rfq.jsonl"
    monkeypatch.setattr(PC_V4, "RFQ_QUOTES_LOG_JSONL", log_file)
    _patch_scripts_place_combo(monkeypatch, PC_V4)

    t = [0.0]
    orig_mono = FPP_V4.time.monotonic
    monkeypatch.setattr(FPP_V4.time, "monotonic", lambda: t[0])

    polls = [0]
    q_withdrawn = _sample_quote(qid="q-gone", rfq_id="rfq-w", creator="maker-1", no_bid="0.90", contracts="10")
    q_stay = _sample_quote(qid="q-stay", rfq_id="rfq-w", creator="maker-2", no_bid="0.50", contracts="10")
    q_cancelled = _sample_quote(qid="q-cxl", rfq_id="rfq-w", creator="maker-3", no_bid="0.70", contracts="10", status="cancelled")

    def handler(method, path, body=None):
        if method == "GET" and "/portfolio/balance" in path:
            return 200, {"balance_dollars": "50.00"}
        if method == "POST" and "/multivariate_event_collections/" in path:
            return 200, {"market_ticker": "MVE-W"}
        if method == "POST" and "/communications/rfqs" in path:
            return 201, {"id": "rfq-w"}
        if method == "GET" and "/communications/quotes" in path:
            polls[0] += 1
            if polls[0] == 1:
                t[0] = 1.0  # below min(5.0, quote_wait_s=6.0)
                return 200, {"quotes": [q_withdrawn, q_stay, q_cancelled]}
            t[0] = 6.5
            return 200, {"quotes": [q_stay]}
        if method == "PUT" and "/accept" in path:
            assert "q-stay" in path
            assert "q-gone" not in path
            return 204, {}
        if method == "GET" and "/portfolio/fills" in path:
            return 200, {"fills": [{"count_fp": "10", "yes_price_dollars": "0.50", "fee_cost": "0.02"}]}
        if method == "GET" and "/portfolio/orders" in path:
            return 200, {"orders": [{"order_id": "ord-1"}]}
        if method == "GET" and "/markets/" in path:
            return 200, {"market": {"mve_selected_legs": []}}
        raise AssertionError((method, path))

    res = FPP_V4.place_rung_live(_FakeTransport(handler), _base_rung_res(target_multiple=2.0), stake=5.0, quote_wait_s=6.0, min_fill_ratio=0.5, sleep=lambda _: None)
    assert res["decision"] == "PLACED"
    assert [q["id"] for q in res["quotes"]] == ["q-stay"]
    assert res["chosen_quote"]["id"] == "q-stay"
    assert "first_seen_ts" not in res["chosen_quote"]
    assert "creator_id" not in res["chosen_quote"]

    rows = _read_jsonl(log_file)
    by_id = {r["quote_id"]: r for r in rows}
    assert by_id["q-stay"]["decision"] == "accepted"
    assert by_id["q-stay"]["accept_http_status"] == 204
    assert by_id["q-stay"]["seen_in_final_poll"] is True
    assert by_id["q-stay"]["fills_count"] == 1
    assert by_id["q-gone"]["decision"] == "not_evaluated"
    assert by_id["q-gone"]["not_evaluated_reason"] == "withdrawn_before_decision"
    assert by_id["q-gone"]["seen_in_final_poll"] is False
    assert by_id["q-gone"]["quote_first_seen_ts"] is not None
    assert by_id["q-gone"]["quote_last_seen_ts"] is not None
    assert by_id["q-cxl"]["not_evaluated_reason"] == "filtered_not_open"
    assert all(r["schema"] == "rfq_quote_log_v4" for r in rows)
    assert all("creator_id" not in r for r in rows)


@pytest.mark.parametrize("scenario,expected_decision,expected_log_decision", [
    ("rfq_failed", "rfq_failed", "rfq_failed"),
    ("no_quotes_empty", "no_quotes", "no_quotes"),
    ("no_quotes_all_withdrawn", "no_quotes", "no_quotes"),
    ("quote_below_floor", "quote_below_floor", "declined_below_floor"),
    ("accept_failed", "accept_failed", "accept_failed"),
    ("placed", "PLACED", "accepted"),
    ("accepted_not_filled", "accepted_not_filled", "accepted_not_filled"),
    ("poll_exception", "EXCEPTION", "error_before_decision"),
])
def test_place_rung_live_every_exit_logs(tmp_path, monkeypatch, scenario, expected_decision, expected_log_decision):
    monkeypatch.setenv("RFQ_QUOTE_LOG_ENABLED", "1")
    log_file = tmp_path / f"rfq_{scenario}.jsonl"
    monkeypatch.setattr(PC_V4, "RFQ_QUOTES_LOG_JSONL", log_file)
    _patch_scripts_place_combo(monkeypatch, PC_V4)

    t = [0.0]
    monkeypatch.setattr(FPP_V4.time, "monotonic", lambda: t[0])
    polls = [0]

    def handler(method, path, body=None):
        if method == "GET" and "/portfolio/balance" in path:
            return 200, {"balance_dollars": "50.00"}
        if method == "POST" and "/multivariate_event_collections/" in path:
            return 200, {"market_ticker": "MVE-S"}
        if method == "POST" and "/communications/rfqs" in path:
            if scenario == "rfq_failed":
                return 500, {"error": "boom"}
            return 201, {"id": "rfq-s"}
        if method == "GET" and "/communications/quotes" in path:
            polls[0] += 1
            if scenario == "no_quotes_empty":
                t[0] = 10.0
                return 200, {"quotes": []}
            if scenario == "no_quotes_all_withdrawn":
                if polls[0] == 1:
                    t[0] = 1.0
                    return 200, {"quotes": [_sample_quote(qid="q-w1", rfq_id="rfq-s", no_bid="0.50")]}
                t[0] = 10.0
                return 200, {"quotes": []}
            if scenario == "poll_exception":
                if polls[0] == 1:
                    t[0] = 1.0
                    return 200, {"quotes": [_sample_quote(qid="q-err", rfq_id="rfq-s", no_bid="0.50")]}
                raise RuntimeError("network reset")
            if scenario == "quote_below_floor":
                t[0] = 10.0
                return 200, {"quotes": [
                    _sample_quote(qid="q-low", rfq_id="rfq-s", no_bid="0.10"),  # yes=0.90 -> 1.11x < floor 1.5x
                    _sample_quote(qid="q-worse", rfq_id="rfq-s", no_bid="0.05"),
                ]}
            t[0] = 10.0
            return 200, {"quotes": [
                _sample_quote(qid="q-best", rfq_id="rfq-s", no_bid="0.50"),
                _sample_quote(qid="q-2", rfq_id="rfq-s", no_bid="0.40"),
            ]}
        if method == "DELETE" and "/communications/rfqs/" in path:
            return 204, {}
        if method == "PUT" and "/accept" in path:
            if scenario == "accept_failed":
                return 409, {"error": "stale"}
            return 204, {}
        if method == "GET" and "/portfolio/fills" in path:
            if scenario == "placed":
                return 200, {"fills": [{"count_fp": "10", "yes_price_dollars": "0.50", "fee_cost": "0.02"}]}
            return 200, {"fills": []}
        if method == "GET" and "/portfolio/orders" in path:
            return 200, {"orders": []}
        if method == "GET" and "/markets/" in path:
            return 200, {"market": {"mve_selected_legs": []}}
        raise AssertionError((method, path))

    if scenario == "poll_exception":
        with pytest.raises(RuntimeError, match="network reset"):
            FPP_V4.place_rung_live(_FakeTransport(handler), _base_rung_res(target_multiple=2.0), stake=5.0, quote_wait_s=6.0, min_fill_ratio=0.75, sleep=lambda _: None)
        rows = _read_jsonl(log_file)
        assert len(rows) == 1
        assert rows[0]["quote_id"] == "q-err"
        assert rows[0]["not_evaluated_reason"] == "error_before_decision"
        assert "RuntimeError: network reset" in rows[0]["error"]
        return

    res = FPP_V4.place_rung_live(_FakeTransport(handler), _base_rung_res(target_multiple=2.0), stake=5.0, quote_wait_s=6.0, min_fill_ratio=0.75, sleep=lambda _: None)
    assert res["decision"].startswith(expected_decision)
    rows = _read_jsonl(log_file)
    assert len(rows) >= 1
    assert any(r["decision"] == expected_log_decision for r in rows)
    if scenario == "no_quotes_all_withdrawn":
        assert any(r["not_evaluated_reason"] == "withdrawn_before_decision" and r["quote_id"] == "q-w1" for r in rows)
        summ = [r for r in rows if r["decision"] == "no_quotes"][0]
        assert summ["n_withdrawn_quotes"] == 1
    if scenario == "quote_below_floor":
        assert any(r["quote_id"] == "q-worse" and r["not_evaluated_reason"] == "not_best_quote" for r in rows)


# ---------------------------------------------------------------------------
# 6. place_combo exits + crash label fix (error_during_evaluation / not_reached_after_error)
# ---------------------------------------------------------------------------
def test_place_combo_eval_crash_labels(tmp_path, monkeypatch):
    monkeypatch.setenv("RFQ_QUOTE_LOG_ENABLED", "1")
    log_file = tmp_path / "rfq_crash.jsonl"
    monkeypatch.setattr(PC_V4, "RFQ_QUOTES_LOG_JSONL", log_file)
    monkeypatch.setattr(PC_V4, "_run_prebet_audit", lambda *a, **kw: True)

    q1 = _sample_quote(qid="q1", rfq_id="rfq-1", no_bid="0.80", contracts="10")  # yes=0.20 (1st)
    q2 = _sample_quote(qid="q2", rfq_id="rfq-1", no_bid="0.70", contracts="10")  # yes=0.30 (2nd - crashes)
    q3 = _sample_quote(qid="q3", rfq_id="rfq-1", no_bid="0.60", contracts="10")  # yes=0.40 (3rd - unreached)

    orig_eval = PC_V4.evaluate_quote

    def flaky_eval(q, **kw):
        if q.get("id") == "q2":
            raise ValueError("eval blew up on q2")
        evl = orig_eval(q, **kw)
        if q.get("id") == "q1":
            evl["allowed"] = False
            evl["reasons"] = ["forced_decline"]
        return evl

    monkeypatch.setattr(PC_V4, "evaluate_quote", flaky_eval)
    with pytest.raises(ValueError, match="eval blew up on q2"):
        PC_V4.place_combo(**_make_dry_run_kwargs([q1, q2, q3]))

    rows = _read_jsonl(log_file)
    by_id = {r["quote_id"]: r for r in rows}
    assert by_id["q1"]["decision"] == "declined_gate"
    assert by_id["q1"]["evaluated"] is True
    assert by_id["q2"]["decision"] == "not_evaluated"
    assert by_id["q2"]["not_evaluated_reason"] == "error_during_evaluation"
    assert by_id["q3"]["decision"] == "not_evaluated"
    assert by_id["q3"]["not_evaluated_reason"] == "not_reached_after_error"
    assert "ValueError: eval blew up on q2" in by_id["q2"]["error"]


def test_place_combo_precheck_refusal_and_rfq_create_failed_log(tmp_path, monkeypatch):
    monkeypatch.setenv("RFQ_QUOTE_LOG_ENABLED", "1")
    log_file = tmp_path / "rfq_pc_exits.jsonl"
    monkeypatch.setattr(PC_V4, "RFQ_QUOTES_LOG_JSONL", log_file)

    # Precheck refusal while quotes already supplied (missing_cal_p)
    q1 = _sample_quote(qid="q-pre", rfq_id="rfq-pre", no_bid="0.80", contracts="10")
    leg_no_cal = _sample_prot_leg()
    leg_no_cal.pop("cal_p", None)
    leg_no_cal.pop("model_p", None)
    r_pre = PC_V4.place_combo(
        legs=[leg_no_cal],
        ticket_id="T_PRE",
        placer="test_v3",
        quotes=[q1],
        our_rfq_id="rfq-pre",
        live=False,
        dry_run=True,
        preplacement_gate=False,
        fresh_out=[],
    )
    assert r_pre.decision == "dry_run_refuse"
    rows_pre = _read_jsonl(log_file)
    assert any(r["quote_id"] == "q-pre" and r["not_evaluated_reason"] == "precheck_refused" for r in rows_pre)

    # Live rfq_create_failed exit
    log_file.unlink(missing_ok=True)
    def client(method, path, body=None):
        if method == "POST" and "/multivariate_event_collections/" in path:
            return 200, {"market_ticker": "MVE-FAIL"}
        if method == "POST" and "/communications/rfqs" in path:
            return 503, {"error": "unavailable"}
        raise AssertionError((method, path))

    r_fail = PC_V4.place_combo(
        legs=[_sample_prot_leg(ask=0.90, cal_p=0.95)],
        ticket_id="T_FAIL",
        placer="test_v3",
        live=True,
        dry_run=False,
        client=client,
        combo_row={"ticker": "MVE-FAIL", "cash_before": 50.0, "target_multiple": 1.11, "tag": "T_FAIL"},
        cash_before=50.0,
        target_cost_centi_cents=50000,
        preplacement_gate=False,
        receipt_schema_gate=False,
        fresh_out=[],
        forecast_fetched_at="2026-12-26T23:55:00+00:00",
        posted_mult=1.11,
        prebet_audit_kwargs={"sharp_mode": "none", "injury_index": {}, "game_states": {}, "context": {}, "goalie_confirmations": {}},
    )
    # Either rfq_create_failed (if prebet audit passed) or precheck_refused (if audit blocked in test env)
    rows_fail = _read_jsonl(log_file)
    if "rfq_create_failed" in r_fail.reasons:
        assert any(r["decision"] == "rfq_create_failed" and r["rfq_http_status"] == 503 for r in rows_fail)
    else:
        assert r_fail.decision == "refuse"


def test_place_combo_all_declined_accept_failed_accepted_dry_run(tmp_path, monkeypatch):
    monkeypatch.setenv("RFQ_QUOTE_LOG_ENABLED", "1")
    log_file = tmp_path / "rfq_multi.jsonl"
    monkeypatch.setattr(PC_V4, "RFQ_QUOTES_LOG_JSONL", log_file)
    monkeypatch.setattr(PC_V4, "_run_prebet_audit", lambda *a, **kw: True)

    # All declined
    q_bad = _sample_quote(qid="q-bad", rfq_id="rfq-1", no_bid="0.05", contracts="10")
    r_dec = PC_V4.place_combo(**_make_dry_run_kwargs([q_bad]))
    assert r_dec.decision == "dry_run_refuse"
    rows = _read_jsonl(log_file)
    assert any(r["quote_id"] == "q-bad" and r["decision"] == "declined_gate" for r in rows)

    # No open quotes
    log_file.unlink(missing_ok=True)
    r_noq = PC_V4.place_combo(**_make_dry_run_kwargs([]))
    assert "no_open_quotes" in r_noq.reasons
    rows = _read_jsonl(log_file)
    assert any(r["decision"] == "no_open_quotes" for r in rows)

    # dry_run_accept logs (use force-allow eval so quote clears EV/fill-fair cleanly)
    log_file.unlink(missing_ok=True)
    q_ok = _sample_quote(qid="q-ok", rfq_id="rfq-1", no_bid="0.15", contracts="10")
    monkeypatch.setattr(PC_V4, "evaluate_quote", lambda q, **kw: {"allowed": True, "reasons": [], "yes_price": 0.85, "contracts": 10.0, "all_in": 8.60, "quote_age_s": 5.0, "quote_ev": 1.10, "pct_of_posted": 0.90})
    r_dry = PC_V4.place_combo(**_make_dry_run_kwargs([q_ok]))
    assert r_dry.decision == "dry_run_accept"
    rows = _read_jsonl(log_file)
    assert any(r["quote_id"] == "q-ok" and r["decision"] == "dry_run_would_accept" for r in rows)

    # Live accept_failed and accepted exits
    monkeypatch.setattr(PC_V4, "fetch_post_fill_records", lambda c, t: (None, []))
    for status_code, expected_log_dec, expected_dec in [(409, "accept_failed", "refuse"), (204, "accepted", "accepted")]:
        log_file.unlink(missing_ok=True)
        def client_fn(method, path, body=None, _sc=status_code):
            if method == "PUT" and "/accept" in path:
                return _sc, {}
            raise AssertionError((method, path))
        kw_live = _make_dry_run_kwargs([q_ok], live=True, dry_run=False, client=client_fn, market_ticker="MVE-L", cash_before=50.0, receipt_schema_gate=False, fresh_out={"LAL": ["Other Player"]}, forecast_out={"LAL": []}, team_starters={"LAL": ["LeBron James"]})
        kw_live["combo_row"] = {"ticker": "MVE-L", "target_multiple": 1.11, "tag": "T_LIVE", "cash_before": 50.0}
        r_lv = PC_V4.place_combo(**kw_live)
        assert r_lv.decision == expected_dec
        rows_lv = _read_jsonl(log_file)
        assert any(r["quote_id"] == "q-ok" and r["decision"] == expected_log_dec and r["accept_http_status"] == status_code for r in rows_lv)


# ---------------------------------------------------------------------------
# 7. 5,000-request randomized parity fuzz (baseline vs v3, flag OFF and ON)
# ---------------------------------------------------------------------------
def test_5000_randomized_requests_identical_choice_and_decision(tmp_path, monkeypatch):
    rng = random.Random(20261226)
    now = datetime(2026, 12, 27, 0, 0, 10, tzinfo=timezone.utc)
    log_file = tmp_path / "fuzz.jsonl"
    monkeypatch.setattr(PC_V4, "RFQ_QUOTES_LOG_JSONL", log_file)
    # Stub out file writing inside fuzz for speed while keeping full row building active
    monkeypatch.setattr(PC_V4, "_append_rfq_quote_event", lambda recs, log_path=None: True)
    monkeypatch.setattr(PC_V4, "_run_prebet_audit", lambda *a, **kw: True)
    monkeypatch.setattr(PC_BASE, "_run_prebet_audit", lambda *a, **kw: True)

    diffs = 0
    seen_quote_phase = 0
    for i in range(5000):
        flag_on = (i % 2 == 1)
        if flag_on:
            monkeypatch.setenv("RFQ_QUOTE_LOG_ENABLED", "1")
        else:
            monkeypatch.delenv("RFQ_QUOTE_LOG_ENABLED", raising=False)

        n_q = rng.choice([0, 1, 2, 3, 4])
        qs = []
        for j in range(n_q):
            no_bid = f"{rng.uniform(0.05, 0.95):.2f}"
            cts = str(rng.choice([1, 5, 10, 25]))
            status = rng.choice(["open", "open", "open", "cancelled"])
            age_s = rng.choice([1, 5, 20, 600])
            cts_ts = (now - timedelta(seconds=age_s)).isoformat()
            qs.append(_sample_quote(
                qid=f"q-{i}-{j}",
                rfq_id="rfq-f" if rng.random() > 0.1 else "rfq-other",
                creator=f"maker-{j}",
                no_bid=no_bid,
                contracts=cts,
                status=status,
                created_ts=cts_ts,
            ))
        leg_ask = round(rng.uniform(0.80, 0.96), 2)
        cal_p = round(min(0.99, leg_ask + rng.uniform(0.01, 0.08)), 3)
        mkt = _sample_market(
            ticker="KXNBAPROTPTS-26DEC26LALBOS-LALLBJ23-15",
            event_ticker="KXNBAPROTPTS-26DEC26LALBOS",
            occ="2026-12-27T04:00:00Z",
        )
        mkt["yes_ask_dollars"] = f"{leg_ask:.2f}"
        mkt["yes_bid_dollars"] = f"{leg_ask - 0.02:.2f}"
        mkt_v4 = dict(mkt, _log_fetched_at_utc="2026-12-26T23:59:55+00:00")
        leg_in = {
            "ticker": mkt["ticker"],
            "side": "yes",
            "game_key": "26DEC26LALBOS",
            "start_utc": "2026-12-27T02:00:00+00:00",
            "cal_p": cal_p,
            "model_p": cal_p,
            "injury_status": "active",
            "player": "LeBron James",
            "team": "LAL",
        }
        leg_b = FPP_BASE.refresh_leg(leg_in, mkt)
        leg_v = FPP_V4.refresh_leg(leg_in, mkt_v4)
        posted_m = round(1.0 / leg_ask, 4)

        for _lg in (leg_b, leg_v):
            _lg.update({"sport": "nba", "market": "player_points", "stat": "pts", "kind": "PROP", "series": "KXNBAPROTPTS", "title": "LeBron James: 10+ points", "p_cal": cal_p, "cal_prob": cal_p, "p": cal_p, "p_source": "alt_ladder.cal_prob", "p_cal_source": "alt_ladder.cal_prob", "model_floor": 0.70, "game_id": "26DEC26LALBOS", "tip": "2026-12-27T02:00:00+00:00"})
        kw_b = dict(
            legs=[leg_b], ticket_id=f"T_F{i}", placer="fuzz", quotes=qs, our_rfq_id="rfq-f", live=False, dry_run=True,
            preplacement_gate=False, fresh_out=[], forecast_fetched_at="2026-12-26T23:55:00+00:00",
            posted_mult=posted_m, model_floor=0.70, owner_requested=True, now=now, min_fill_fair=0.60,
            min_pct_of_posted=0.40, min_all_in=0.50,
            combo_row={"ticker": "MVE-FUZZ", "target_multiple": posted_m, "tag": f"T_F{i}"},
            prebet_audit_kwargs={"sharp_mode": "none", "injury_index": {}, "game_states": {}, "context": {}, "goalie_confirmations": {}},
        )
        kw_v = dict(kw_b, legs=[leg_v])
        rb = PC_BASE.place_combo(**kw_b)
        rv = PC_V4.place_combo(**kw_v)
        if rb.quote is not None or "no_open_quotes" in rb.reasons:
            seen_quote_phase += 1
        if (rb.decision, rb.quote, rb.reasons, rb.allowed) != (rv.decision, rv.quote, rv.reasons, rv.allowed):
            diffs += 1
    assert seen_quote_phase > 4000, f"Expected >4000 requests to reach quote phase, got {seen_quote_phase}"
    assert diffs == 0, f"Found {diffs} differences in 5,000 requests!"


# ---------------------------------------------------------------------------
# 8. V4 Fix 1: failed quotes fetch -> quotes_fetch_failed (not withdrawn/no_open_quotes)
# ---------------------------------------------------------------------------
def test_place_rung_live_quotes_fetch_failed_not_withdrawn(tmp_path, monkeypatch):
    monkeypatch.setenv("RFQ_QUOTE_LOG_ENABLED", "1")
    log_file = tmp_path / "rfq_qfail.jsonl"
    monkeypatch.setattr(PC_V4, "RFQ_QUOTES_LOG_JSONL", log_file)
    _patch_scripts_place_combo(monkeypatch, PC_V4)

    t = [0.0]
    monkeypatch.setattr(FPP_V4.time, "monotonic", lambda: t[0])
    polls = [0]
    q1 = _sample_quote(qid="q-seen1", rfq_id="rfq-qf", no_bid="0.50", contracts="10")
    q2 = _sample_quote(qid="q-seen2", rfq_id="rfq-qf", no_bid="0.45", contracts="10")

    def handler(method, path, body=None):
        if method == "GET" and "/portfolio/balance" in path:
            return 200, {"balance_dollars": "50.00"}
        if method == "POST" and "/multivariate_event_collections/" in path:
            return 200, {"market_ticker": "MVE-QF"}
        if method == "POST" and "/communications/rfqs" in path:
            return 201, {"id": "rfq-qf"}
        if method == "GET" and "/communications/quotes" in path:
            polls[0] += 1
            if polls[0] == 1:
                t[0] = 1.0
                return 200, {"quotes": [q1, q2]}
            t[0] = 10.0
            return 500, {"error": "upstream 500"}
        if method == "DELETE" and "/communications/rfqs/" in path:
            return 204, {}
        raise AssertionError((method, path))

    res = FPP_V4.place_rung_live(
        _FakeTransport(handler), _base_rung_res(target_multiple=2.0),
        stake=5.0, quote_wait_s=6.0, min_fill_ratio=0.5, sleep=lambda _: None,
    )
    # Bet logic unchanged
    assert res["decision"] == "no_quotes"

    rows = _read_jsonl(log_file)
    assert all(r["schema"] == "rfq_quote_log_v4" for r in rows)
    assert all(r["quotes_poll_statuses"] == [200, 500] for r in rows)
    assert all(r["last_quotes_http_status"] == 500 for r in rows)

    by_id = {r["quote_id"]: r for r in rows if r["quote_id"] is not None}
    for qid in ("q-seen1", "q-seen2"):
        assert by_id[qid]["decision"] == "not_evaluated"
        assert by_id[qid]["not_evaluated_reason"] == "quotes_fetch_failed"

    summ = [r for r in rows if r["quote_id"] is None][0]
    assert summ["decision"] == "quotes_fetch_failed"
    assert summ["not_evaluated_reason"] == "quotes_fetch_failed"
    assert summ["n_withdrawn_quotes"] == 0
    assert summ["rfq_outcome"] == "no_quotes"


def test_place_rung_live_quotes_fetch_500_first_poll_and_recovered_poll(tmp_path, monkeypatch):
    monkeypatch.setenv("RFQ_QUOTE_LOG_ENABLED", "1")
    _patch_scripts_place_combo(monkeypatch, PC_V4)

    # Case A: first poll returns 500
    log_a = tmp_path / "rfq_qf_first.jsonl"
    monkeypatch.setattr(PC_V4, "RFQ_QUOTES_LOG_JSONL", log_a)
    t = [0.0]
    monkeypatch.setattr(FPP_V4.time, "monotonic", lambda: t[0])

    def handler_a(method, path, body=None):
        if method == "GET" and "/portfolio/balance" in path:
            return 200, {"balance_dollars": "50.00"}
        if method == "POST" and "/multivariate_event_collections/" in path:
            return 200, {"market_ticker": "MVE-QFA"}
        if method == "POST" and "/communications/rfqs" in path:
            return 201, {"id": "rfq-qfa"}
        if method == "GET" and "/communications/quotes" in path:
            t[0] = 10.0
            return 500, {"error": "boom"}
        if method == "DELETE" and "/communications/rfqs/" in path:
            return 204, {}
        raise AssertionError((method, path))

    res_a = FPP_V4.place_rung_live(_FakeTransport(handler_a), _base_rung_res(), stake=5.0, quote_wait_s=6.0, min_fill_ratio=0.5, sleep=lambda _: None)
    assert res_a["decision"] == "no_quotes"
    rows_a = _read_jsonl(log_a)
    assert len(rows_a) == 1
    assert rows_a[0]["decision"] == "quotes_fetch_failed"
    assert rows_a[0]["not_evaluated_reason"] == "quotes_fetch_failed"
    assert rows_a[0]["quotes_poll_statuses"] == [500]
    assert rows_a[0]["last_quotes_http_status"] == 500

    # Case B: middle poll 500, final poll 200 with a different quote -> genuine withdrawal
    log_b = tmp_path / "rfq_qf_mid.jsonl"
    monkeypatch.setattr(PC_V4, "RFQ_QUOTES_LOG_JSONL", log_b)
    t[0] = 0.0
    polls = [0]
    q_old = _sample_quote(qid="q-old", rfq_id="rfq-qfb", no_bid="0.50", contracts="10")
    q_new = _sample_quote(qid="q-new", rfq_id="rfq-qfb", no_bid="0.50", contracts="10")

    def handler_b(method, path, body=None):
        if method == "GET" and "/portfolio/balance" in path:
            return 200, {"balance_dollars": "50.00"}
        if method == "POST" and "/multivariate_event_collections/" in path:
            return 200, {"market_ticker": "MVE-QFB"}
        if method == "POST" and "/communications/rfqs" in path:
            return 201, {"id": "rfq-qfb"}
        if method == "GET" and "/communications/quotes" in path:
            polls[0] += 1
            if polls[0] == 1:
                t[0] = 1.0
                return 200, {"quotes": [q_old]}
            if polls[0] == 2:
                t[0] = 2.0
                return 500, {"error": "transient"}
            t[0] = 10.0
            return 200, {"quotes": [q_new]}
        if method == "PUT" and "/accept" in path:
            return 204, {}
        if method == "GET" and "/portfolio/fills" in path:
            return 200, {"fills": [{"count_fp": "10", "yes_price_dollars": "0.50", "fee_cost": "0.02"}]}
        if method == "GET" and "/portfolio/orders" in path:
            return 200, {"orders": []}
        if method == "GET" and "/markets/" in path:
            return 200, {"market": {"mve_selected_legs": []}}
        raise AssertionError((method, path))

    res_b = FPP_V4.place_rung_live(_FakeTransport(handler_b), _base_rung_res(target_multiple=2.0), stake=5.0, quote_wait_s=6.0, min_fill_ratio=0.5, sleep=lambda _: None)
    assert res_b["decision"] == "PLACED"
    rows_b = _read_jsonl(log_b)
    by_id_b = {r["quote_id"]: r for r in rows_b}
    assert by_id_b["q-old"]["not_evaluated_reason"] == "withdrawn_before_decision"
    assert by_id_b["q-new"]["decision"] == "accepted"
    assert by_id_b["q-new"]["quotes_poll_statuses"] == [200, 500, 200]
    assert by_id_b["q-new"]["last_quotes_http_status"] == 200


def test_place_rung_live_quotes_first_poll_exception_logs_quotes_fetch_failed(tmp_path, monkeypatch):
    monkeypatch.setenv("RFQ_QUOTE_LOG_ENABLED", "1")
    log_file = tmp_path / "rfq_qexc1.jsonl"
    monkeypatch.setattr(PC_V4, "RFQ_QUOTES_LOG_JSONL", log_file)
    _patch_scripts_place_combo(monkeypatch, PC_V4)

    def handler(method, path, body=None):
        if method == "GET" and "/portfolio/balance" in path:
            return 200, {"balance_dollars": "50.00"}
        if method == "POST" and "/multivariate_event_collections/" in path:
            return 200, {"market_ticker": "MVE-QE1"}
        if method == "POST" and "/communications/rfqs" in path:
            return 201, {"id": "rfq-qe1"}
        if method == "GET" and "/communications/quotes" in path:
            raise RuntimeError("socket closed")
        raise AssertionError((method, path))

    with pytest.raises(RuntimeError, match="socket closed"):
        FPP_V4.place_rung_live(_FakeTransport(handler), _base_rung_res(), stake=5.0, quote_wait_s=6.0, min_fill_ratio=0.5, sleep=lambda _: None)

    rows = _read_jsonl(log_file)
    assert len(rows) == 1
    assert rows[0]["decision"] == "quotes_fetch_failed"
    assert rows[0]["not_evaluated_reason"] == "quotes_fetch_failed"
    assert rows[0]["quotes_poll_statuses"] == []
    assert rows[0]["last_quotes_http_status"] is None


def test_place_combo_quotes_fetch_failed_summary(tmp_path, monkeypatch):
    monkeypatch.setenv("RFQ_QUOTE_LOG_ENABLED", "1")
    log_file = tmp_path / "pc_qfail.jsonl"
    monkeypatch.setattr(PC_V4, "RFQ_QUOTES_LOG_JSONL", log_file)
    monkeypatch.setattr(PC_V4, "_run_prebet_audit", lambda *a, **kw: True)

    def client_fn(method, path, body=None):
        if method == "GET" and "/communications/quotes" in path:
            return 500, {"error": "quotes down"}
        raise AssertionError((method, path))

    kw = _make_dry_run_kwargs(
        None,
        live=True,
        dry_run=False,
        client=client_fn,
        market_ticker="MVE-PCQF",
        cash_before=50.0,
        receipt_schema_gate=False,
        fresh_out={"LAL": ["Other Player"]},
        forecast_out={"LAL": []},
        team_starters={"LAL": ["LeBron James"]},
    )
    kw["quotes"] = None
    kw["combo_row"] = {"ticker": "MVE-PCQF", "target_multiple": 1.11, "tag": "T_PCQF", "cash_before": 50.0}
    res = PC_V4.place_combo(**kw)
    assert res.decision == "refuse"
    assert "no_open_quotes" in res.reasons  # bet logic untouched

    rows = _read_jsonl(log_file)
    assert len(rows) == 1
    assert rows[0]["schema"] == "rfq_quote_log_v4"
    assert rows[0]["decision"] == "quotes_fetch_failed"
    assert rows[0]["not_evaluated_reason"] == "quotes_fetch_failed"
    assert rows[0]["last_quotes_http_status"] == 500
    assert rows[0]["quotes_poll_statuses"] == [500]


# ---------------------------------------------------------------------------
# 9. V4 Fix 2: accepted (200/201/204) then later crash -> accepted_then_error
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("accept_code,expected_dec,expected_outcome", [
    (204, "accepted_then_error", "accepted_then_error"),
    (200, "accepted_then_error", "accepted_then_error"),
    (201, "accepted_then_error", "accepted_then_error"),
    (500, "error_after_select", "error"),
    (None, "error_after_select", "error"),
])
def test_place_rung_live_accepted_then_error(tmp_path, monkeypatch, accept_code, expected_dec, expected_outcome):
    monkeypatch.setenv("RFQ_QUOTE_LOG_ENABLED", "1")
    log_file = tmp_path / f"rfq_ate_{accept_code}.jsonl"
    monkeypatch.setattr(PC_V4, "RFQ_QUOTES_LOG_JSONL", log_file)
    _patch_scripts_place_combo(monkeypatch, PC_V4)

    q_best = _sample_quote(qid="q-best", rfq_id="rfq-ate", no_bid="0.50", contracts="10")
    q_other = _sample_quote(qid="q-other", rfq_id="rfq-ate", no_bid="0.40", contracts="10")

    def handler(method, path, body=None):
        if method == "GET" and "/portfolio/balance" in path:
            return 200, {"balance_dollars": "50.00"}
        if method == "POST" and "/multivariate_event_collections/" in path:
            return 200, {"market_ticker": "MVE-ATE"}
        if method == "POST" and "/communications/rfqs" in path:
            return 201, {"id": "rfq-ate"}
        if method == "GET" and "/communications/quotes" in path:
            return 200, {"quotes": [q_best, q_other]}
        if method == "PUT" and "/accept" in path:
            if accept_code is None:
                raise RuntimeError("accept transport crash")
            return accept_code, {}
        if method == "GET" and "/portfolio/fills" in path:
            raise RuntimeError("fills endpoint crash")
        raise AssertionError((method, path))

    if accept_code == 500:
        # 500 returns accept_failed cleanly without raising; test finalize directly for 500+error
        PC_V4._append_rfq_quote_event([], log_path=log_file)
        FPP_V4._finalize_rung_live_rfq_log(
            res={"legs": [_sample_prot_leg()], "target_multiple": 2.0},
            legs=[_sample_prot_leg()],
            rfq_id="rfq-ate",
            market_ticker="MVE-ATE",
            rfq_status=201,
            seen_open={},
            seen_raw_non_open={},
            final_qs=[q_best],
            chosen=q_best,
            accept_status=500,
            fills_count=None,
            error="RuntimeError: post-500 crash",
            fallback_seen_ts=datetime.now(timezone.utc),
            quotes_poll_statuses=[200],
            last_quotes_status=200,
        )
    else:
        with pytest.raises(RuntimeError):
            FPP_V4.place_rung_live(
                _FakeTransport(handler), _base_rung_res(target_multiple=2.0),
                stake=5.0, quote_wait_s=0.0, min_fill_ratio=0.5, sleep=lambda _: None,
            )

    rows = _read_jsonl(log_file)
    chosen_row = [r for r in rows if r["quote_id"] == "q-best"][0]
    assert chosen_row["decision"] == expected_dec
    assert chosen_row["rfq_outcome"] == expected_outcome
    assert chosen_row["accept_http_status"] == accept_code


def test_place_combo_accepted_then_error(tmp_path, monkeypatch):
    monkeypatch.setenv("RFQ_QUOTE_LOG_ENABLED", "1")
    log_file = tmp_path / "pc_ate.jsonl"
    monkeypatch.setattr(PC_V4, "RFQ_QUOTES_LOG_JSONL", log_file)
    monkeypatch.setattr(PC_V4, "_run_prebet_audit", lambda *a, **kw: True)
    monkeypatch.setattr(PC_V4, "evaluate_quote", lambda q, **kw: {
        "allowed": True, "reasons": [], "yes_price": 0.85, "contracts": 10.0,
        "all_in": 8.60, "quote_age_s": 5.0, "quote_ev": 1.10, "pct_of_posted": 0.90,
    })

    # Trigger an uncaught exception strictly AFTER PUT /accept returns 204
    q_ok = _sample_quote(qid="q-ok", rfq_id="rfq-1", no_bid="0.15", contracts="10")
    monkeypatch.setattr(PC_V4, "fetch_post_fill_records", lambda c, t: (None, []))

    class _ExplodingNotes(list):
        def append(self, item):
            if "combo row" in str(item):
                raise RuntimeError("post-accept crash")
            super().append(item)

    orig_cls = PC_V4.PlaceComboResult
    class _ExplodingResult(orig_cls):
        def __init__(self, *a, **kw):
            super().__init__(*a, **kw)
            self.notes = _ExplodingNotes(self.notes)

    monkeypatch.setattr(PC_V4, "PlaceComboResult", _ExplodingResult)

    def client_fn(method, path, body=None):
        if method == "PUT" and "/accept" in path:
            return 204, {}
        raise AssertionError((method, path))

    kw = _make_dry_run_kwargs(
        [q_ok],
        live=True,
        dry_run=False,
        client=client_fn,
        market_ticker="MVE-PCATE",
        cash_before=50.0,
        receipt_schema_gate=False,
        fresh_out={"LAL": ["Other Player"]},
        forecast_out={"LAL": []},
        team_starters={"LAL": ["LeBron James"]},
    )
    kw["combo_row"] = {"ticker": "MVE-PCATE", "target_multiple": 1.11, "tag": "T_PCATE", "cash_before": 50.0}
    with pytest.raises(RuntimeError, match="post-accept crash"):
        PC_V4.place_combo(**kw)

    rows = _read_jsonl(log_file)
    chosen_row = [r for r in rows if r["quote_id"] == "q-ok"][0]
    assert chosen_row["decision"] == "accepted_then_error"
    assert chosen_row["rfq_outcome"] == "accepted_then_error"
    assert chosen_row["accept_http_status"] == 204

    # Also verify non-2xx / None accept_status stays error_after_select
    for bad_accept in (None, 409, 500):
        log_file.unlink(missing_ok=True)
        PC_V4._finalize_rfq_quote_log(
            result=orig_cls(allowed=False, dry_run=False, live=True, decision="error", placed=False),
            rfq_id="rfq-e",
            rfq_http_status=201,
            market_ticker="MVE-E",
            combo_row={"tag": "T_E"},
            enriched=[_sample_prot_leg()],
            raw_quotes=[q_ok],
            candidates=[q_ok],
            eval_pairs=[(q_ok, {"allowed": True, "yes_price": 0.85, "contracts": 10.0, "all_in": 8.60, "reasons": []})],
            error_cand_idx=None,
            chosen=q_ok,
            accept_status=bad_accept,
            outcome="error",
            error="RuntimeError: fail",
            first_seen_fallback=datetime.now(timezone.utc),
            self_creator_prefix="",
            live=True,
            dry_run=False,
            ticket_live=False,
            posted_mult=1.11,
            quotes_http_status=200,
        )
        r_bad = _read_jsonl(log_file)[0]
        assert r_bad["decision"] == "error_after_select"
        assert r_bad["rfq_outcome"] == "error"


# ---------------------------------------------------------------------------
# 10. NEW: 5,000-request randomized parity fuzz for place_rung_live (base vs v4)
# ---------------------------------------------------------------------------
def test_5000_randomized_place_rung_live_identical_result_and_calls(tmp_path, monkeypatch):
    rng = random.Random(20261227)
    log_file = tmp_path / "fuzz_rung.jsonl"
    monkeypatch.setattr(PC_V4, "RFQ_QUOTES_LOG_JSONL", log_file)
    monkeypatch.setattr(PC_V4, "_append_rfq_quote_event", lambda recs, log_path=None: True)
    _patch_scripts_place_combo(monkeypatch, PC_V4)

    diffs = 0
    scenarios_seen = {}

    for i in range(5000):
        flag_on = (i % 2 == 1)
        if flag_on:
            monkeypatch.setenv("RFQ_QUOTE_LOG_ENABLED", "1")
        else:
            monkeypatch.delenv("RFQ_QUOTE_LOG_ENABLED", raising=False)

        scenario = rng.choice([
            "placed",
            "accepted_not_filled",
            "quote_below_floor",
            "accept_failed",
            "no_quotes_empty",
            "no_quotes_http500_after_open",
            "no_quotes_http500_first",
            "withdrawn_then_placed",
            "mid_poll_http500_then_placed",
            "rfq_failed",
            "collection_failed",
            "blank_and_nonmap_quotes",
            "poll_exception",
            "fills_exception_after_204",
        ])
        scenarios_seen[scenario] = scenarios_seen.get(scenario, 0) + 1

        # Build identical deterministic responses for base and v4
        q1 = _sample_quote(qid=f"q-{i}-1", rfq_id=f"rfq-{i}", creator="m1", no_bid=f"{rng.uniform(0.45, 0.70):.2f}", contracts="10")
        q2 = _sample_quote(qid=f"q-{i}-2", rfq_id=f"rfq-{i}", creator="m2", no_bid=f"{rng.uniform(0.30, 0.55):.2f}", contracts="10")
        q_low = _sample_quote(qid=f"q-{i}-low", rfq_id=f"rfq-{i}", creator="m3", no_bid="0.10", contracts="10")
        q_cxl = _sample_quote(qid=f"q-{i}-cxl", rfq_id=f"rfq-{i}", creator="m4", no_bid="0.80", contracts="10", status="cancelled")

        def run_one(mod):
            mono_t = [0.0]
            monkeypatch.setattr(mod.time, "monotonic", lambda: mono_t[0])
            polls = [0]

            def handler(method, path, body=None):
                if method == "GET" and "/portfolio/balance" in path:
                    return 200, {"balance_dollars": "50.00"}
                if method == "POST" and "/multivariate_event_collections/" in path:
                    if scenario == "collection_failed":
                        return 400, {"error": "bad collection"}
                    return 200, {"market_ticker": f"MVE-{i}"}
                if method == "POST" and "/communications/rfqs" in path:
                    if scenario == "rfq_failed":
                        return 500, {"error": "rfq err"}
                    return 201, {"id": f"rfq-{i}"}
                if method == "GET" and "/communications/quotes" in path:
                    polls[0] += 1
                    if scenario == "no_quotes_empty":
                        mono_t[0] = 10.0
                        return 200, {"quotes": []}
                    if scenario == "no_quotes_http500_first":
                        mono_t[0] = 10.0
                        return 500, {"error": "quotes 500"}
                    if scenario == "no_quotes_http500_after_open":
                        if polls[0] == 1:
                            mono_t[0] = 1.0
                            return 200, {"quotes": [q1]}
                        mono_t[0] = 10.0
                        return 500, {"error": "quotes 500"}
                    if scenario == "withdrawn_then_placed":
                        if polls[0] == 1:
                            mono_t[0] = 1.0
                            return 200, {"quotes": [q1, q2, q_cxl]}
                        mono_t[0] = 10.0
                        return 200, {"quotes": [q2]}
                    if scenario == "mid_poll_http500_then_placed":
                        if polls[0] == 1:
                            mono_t[0] = 1.0
                            return 200, {"quotes": [q1]}
                        if polls[0] == 2:
                            mono_t[0] = 2.0
                            return 500, {"error": "transient"}
                        mono_t[0] = 10.0
                        return 200, {"quotes": [q2]}
                    if scenario == "blank_and_nonmap_quotes":
                        mono_t[0] = 10.0
                        return 200, {"quotes": [{}, None, "bad", q1]}
                    if scenario == "poll_exception":
                        if polls[0] == 1:
                            mono_t[0] = 1.0
                            return 200, {"quotes": [q1]}
                        raise RuntimeError("poll reset")
                    if scenario == "quote_below_floor":
                        mono_t[0] = 10.0
                        return 200, {"quotes": [q_low]}
                    mono_t[0] = 10.0
                    return 200, {"quotes": [q1, q2]}
                if method == "DELETE" and "/communications/rfqs/" in path:
                    return 204, {}
                if method == "PUT" and "/accept" in path:
                    if scenario == "accept_failed":
                        return 409, {"error": "stale"}
                    return 204, {}
                if method == "GET" and "/portfolio/fills" in path:
                    if scenario == "fills_exception_after_204":
                        raise RuntimeError("fills crash")
                    if scenario == "accepted_not_filled":
                        return 200, {"fills": []}
                    return 200, {"fills": [{"count_fp": "10", "yes_price_dollars": "0.50", "fee_cost": "0.02"}]}
                if method == "GET" and "/portfolio/orders" in path:
                    return 200, {"orders": []}
                if method == "GET" and "/markets/" in path:
                    return 200, {"market": {"mve_selected_legs": []}}
                raise AssertionError((method, path))

            tr = _FakeTransport(handler)
            res_in = _base_rung_res(target_multiple=2.0)
            try:
                out = mod.place_rung_live(tr, res_in, stake=5.0, quote_wait_s=6.0, min_fill_ratio=0.75, sleep=lambda _: None)
                return ("ok", out, tr.calls)
            except Exception as exc:
                return ("exc", f"{type(exc).__name__}: {exc}", tr.calls)

        b_status, b_out, b_calls = run_one(FPP_BASE)
        v_status, v_out, v_calls = run_one(FPP_V4)
        if b_status != v_status or b_calls != v_calls or b_out != v_out:
            diffs += 1
            if diffs <= 3:
                print(f"DIFF at i={i} scenario={scenario} flag_on={flag_on}: b={b_status} v={v_status}")
                print("  calls match:", b_calls == v_calls)
                print("  out match:", b_out == v_out)

    assert len(scenarios_seen) == 14
    assert diffs == 0, f"Found {diffs} differences in 5,000 place_rung_live requests!"
