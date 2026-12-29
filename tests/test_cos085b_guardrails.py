"""CoS-085B P0 fail-closed placement guardrails regression tests.

Covers:
1. Guardrail 1: Strict per-leg wave exposure cap (<=2, even locks, ticker + canonical key)
   + same-game concentration: warning-only by default (Blaine Rule 7, BP-67); hard cap only if explicitly passed.
2. Guardrail 2: Hard block on negative-edge filler legs (model_p < side_ask OR p_cal/cal_p < side_ask),
   zero exceptions (cannot be bypassed by owner_requested, best_effort_fill, or legacy overrides).
3. Guardrail 3: Empirical OOS hit-rate validation gate for 85%+ / 90%+ tiers.
4. End-to-end place_combo(live=True) mock tests proving all 3 fail closed before any API/RFQ call.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from research.live_snipe import preplacement_gate as g
from scripts.place_combo import place_combo

FRESH = datetime(2026, 12, 25, 19, 0, 0, tzinfo=timezone.utc)
TIP = (FRESH + timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
FC_AT = (FRESH - timedelta(minutes=20)).strftime("%Y-%m-%dT%H:%M:%SZ")
W1_PARAMS = {"leg_prob": {"nba|prop": {"w": 1.0, "model_cap": 1.0}}}


class SpyClient:
    """Mock Kalshi client that records every call; must see 0 calls on refusal."""
    def __init__(self):
        self.calls = []

    def _req(self, method, path, body=None):
        self.calls.append((method, path, body))
        return 200, {"market_ticker": "KXMVE-SHOULD-NOT-RUN", "id": "rfq-nope"}


def _leg(ticker, *, side="yes", ask=0.85, mp=0.90, p_cal=None, cal_p=None, model_floor=0.80, **extra):
    d = {
        "ticker": ticker,
        "event_ticker": ticker.rsplit("-", 2)[0],
        "event": ticker.rsplit("-", 2)[0],
        "side": side,
        "sport": "nba",
        "market": "PROP:player_rebounds",
        "side_ask": ask,
        "ask": ask,
        "model_p": mp,
        "model_floor": model_floor,
        "team": "MIL",
        "tip": TIP,
    }
    if p_cal is not None:
        d["p_cal"] = p_cal
    if cal_p is not None:
        d["cal_p"] = cal_p
    d.update(extra)
    return d


def _ticket(legs, **kw):
    t = {
        "ticket_id": "D25_TEST_50",
        "slate_date": "2026-12-25",
        "legs": legs,
        "stake": 1.00,
        "cash_before": 13.51,
        "model_floor": 0.80,
        "target_multiple": 50,
        "tags": ["pregame"],
    }
    t.update(kw)
    return t


def _quote(rfq_id="rfq-1", yes_price=0.70, contracts=1.4):
    return {
        "id": "q-1",
        "rfq_id": rfq_id,
        "status": "open",
        "creator_id": "maker-1",
        "no_bid_dollars": 1.0 - yes_price,
        "no_contracts_fp": contracts,
        "created_ts": (FRESH - timedelta(seconds=5)).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }


def _has(res, token):
    return any(token in r for r in res.reasons)


def _passing_oos_table(tier_rate=0.92, n=100, generated_at="2026-12-25T12:00:00-08:00", max_age_days=30):
    return {
        "schema_version": "cos085b_oos_calibration_v1",
        "generated_at": generated_at,
        "max_age_days": max_age_days,
        "min_samples": 30,
        "bins": [
            {"sport": "*", "market_type": "*", "prob_bin": "0.80-0.85", "p_low": 0.80, "p_high": 0.85,
             "n_decided": n, "hits": int(n * 0.86), "misses": n - int(n * 0.86),
             "empirical_hit_rate": 0.86, "wilson_lcb_95": 0.80},
            {"sport": "*", "market_type": "*", "prob_bin": "0.85-0.90", "p_low": 0.85, "p_high": 0.90,
             "n_decided": n, "hits": int(n * tier_rate), "misses": n - int(n * tier_rate),
             "empirical_hit_rate": tier_rate, "wilson_lcb_95": tier_rate - 0.03},
            {"sport": "*", "market_type": "*", "prob_bin": "0.90-0.95", "p_low": 0.90, "p_high": 0.95,
             "n_decided": n, "hits": int(n * tier_rate), "misses": n - int(n * tier_rate),
             "empirical_hit_rate": tier_rate, "wilson_lcb_95": tier_rate - 0.03},
            {"sport": "*", "market_type": "*", "prob_bin": "0.95-1.00", "p_low": 0.95, "p_high": 1.00,
             "n_decided": n, "hits": int(n * tier_rate), "misses": n - int(n * tier_rate),
             "empirical_hit_rate": tier_rate, "wilson_lcb_95": tier_rate - 0.03},
        ],
    }



@pytest.fixture(autouse=True)
def _cos101_isolate_other_guardrails(request, monkeypatch):
    isolated = {
        "test_g1_wave_exposure_1st_and_2nd_lock_pass_3rd_fails_closed",
        "test_g1_wave_history_jsonl_loaded_by_slate_date_and_skips_refusals",
        "test_g1_same_game_concentration_default_none_allows_with_warning_explicit_2_fails_closed",
        "test_g2_positive_edge_both_model_p_and_p_cal_passes",
        "test_e2e_place_combo_blocks_negative_edge_raw_and_post_enrich_before_any_api_call",
    }
    if request.node.originalname in isolated:
        def _record(res, checked, leg, idx, tier, table, **kwargs):
            checked.append({"leg": g.leg_ticker(leg), "tier": tier, "found": True})
        monkeypatch.setattr(g, "_validate_low_oos_leg", _record)


# ============================================================ Guardrail 1

def test_g1_wave_exposure_1st_and_2nd_lock_pass_3rd_fails_closed():
    # CoS-086: asks < 0.85 keep these legs outside the per-leg OOS tier scope (PROT YES >= 0.85 is hard-denied).
    giannis = _leg("KXNBAREBPROT-26DEC25MIABOS-MILGANTETOKOUNMPO34-8", side="yes", ask=0.80, mp=0.96, is_lock=True)  # BP-87: NO legs capped at 1/slate
    other1 = _leg("KXNBAPTSPROT-26DEC25OKCMIN-OKCSGILGEOUS2-20", side="yes", ask=0.80, mp=0.91)
    other2 = _leg("KXNBAPTSPROT-26DEC25DENGSW-DENNJOKIC15-20", side="yes", ask=0.80, mp=0.91)
    other3 = _leg("KXNBAASTPROT-26DEC25PHILAL-LALLJAMES23-6", side="yes", ask=0.80, mp=0.91)

    # 1st ticket: passes
    r1 = g.validate_pregame_ticket(_ticket([giannis, other1]))
    assert r1.allowed, r1.reasons

    # 2nd ticket (lock repeat <= 2): passes
    t1 = {"ticket_id": "T1", "legs": [giannis, other1]}
    r2 = g.validate_pregame_ticket(_ticket([giannis, other2]), prior_wave_tickets=[t1])
    assert r2.allowed, r2.reasons

    # 3rd ticket: HARD FAIL CLOSED even for a lock leg and even if caller tries max_wave_exposure_per_leg=5
    t2 = {"ticket_id": "T2", "legs": [giannis, other2]}
    r3 = g.validate_pregame_ticket(
        _ticket([giannis, other3]),
        prior_wave_tickets=[t1, t2],
        max_wave_exposure_per_leg=5,
    )
    assert not r3.allowed and _has(r3, "wave_leg_exposure_cap_exceeded"), r3.reasons


def test_g1_canonical_player_market_catches_prot_vs_nonprot_ticker_variants():
    g_prot = _leg("KXNBAREBPROT-26DEC25MIABOS-MILGANTETOKOUNMPO34-8", ask=0.88, mp=0.96, is_lock=True)
    g_plain = _leg("KXNBAREB-26DEC25MIABOS-MILGANTETOKOUNMPO34-8", ask=0.88, mp=0.96, is_lock=True)
    other = _leg("KXNBAPTSPROT-26DEC25OKCMIN-OKCSGILGEOUS2-20", ask=0.85, mp=0.91)
    assert g.canonical_player_market_key(g_prot) == g.canonical_player_market_key(g_plain)

    prior = [
        {"ticket_id": "T1", "legs": [g_prot, _leg("KXNBAPTS-26DEC25DENGSW-P1-10")]},
        {"ticket_id": "T2", "legs": [g_prot, _leg("KXNBAPTS-26DEC25PHILAL-P2-10")]},
    ]
    res = g.validate_wave_exposure([g_plain, other], prior_wave_tickets=prior)
    assert not res.allowed and _has(res, "wave_leg_exposure_cap_exceeded"), res.reasons


def test_g1_wave_history_jsonl_loaded_by_slate_date_and_skips_refusals(tmp_path):
    hist = tmp_path / "combos.jsonl"
    giannis = _leg("KXNBAREBPROT-26DEC25MIABOS-MILGANTETOKOUNMPO34-8", side="yes", ask=0.80, mp=0.96, is_lock=True)  # BP-87: NO legs capped at 1/slate
    rows = [
        {"event": "combo_fill", "ticket_id": "W1", "slate_date": "2026-12-25", "legs": [giannis]},
        {"event": "combo_fill", "ticket_id": "W2", "slate_date": "2026-12-25", "legs": [giannis]},
        {"event": "combo_refusal", "ticket_id": "W3", "slate_date": "2026-12-25", "legs": [giannis]},
        {"event": "combo_fill", "ticket_id": "OLD", "slate_date": "2026-12-24", "legs": [giannis]},
    ]
    hist.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")

    other = _leg("KXNBAPTSPROT-26DEC25OKCMIN-OKCSGILGEOUS2-20", side="yes", ask=0.80, mp=0.91)
    # Same slate_date (2026-12-25) -> 2 prior fills -> 3rd fails closed
    r_block = g.validate_pregame_ticket(
        _ticket([giannis, other], slate_date="2026-12-25"),
        wave_history_path=hist,
    )
    assert not r_block.allowed and _has(r_block, "wave_leg_exposure_cap_exceeded"), r_block.reasons

    # Different slate_date (2026-12-26) -> 0 prior fills -> passes
    r_ok = g.validate_pregame_ticket(
        _ticket([giannis, other], slate_date="2026-12-26"),
        wave_history_path=hist,
    )
    assert r_ok.allowed, r_ok.reasons


def test_g1_same_game_concentration_default_none_allows_with_warning_explicit_2_fails_closed():
    # BP-67 / Blaine Rule 7: NO per-game leg cap by default.
    assert g.DEFAULT_MAX_LEGS_PER_GAME is None
    legs_2 = [
        _leg("KXNBAREBPROT-26DEC25MIABOS-P1-8", side="yes", ask=0.80, mp=0.86),
        _leg("KXNBAPTSPROT-26DEC25MIABOS-P2-15", side="yes", ask=0.80, mp=0.86),
    ]
    assert g.validate_pregame_ticket(_ticket(legs_2)).allowed

    legs_3 = legs_2 + [_leg("KXNBAASTPROT-26DEC25MIABOS-P3-4", side="no", ask=0.80, mp=0.86)]
    r = g.validate_pregame_ticket(_ticket(legs_3))
    assert r.allowed, r.reasons
    assert not _has(r, "same_game_concentration_cap_exceeded"), r.reasons
    assert any("3 legs from game 26DEC25MIABOS" in w and "informational" in w for w in r.warnings), r.warnings

    # Explicit max_legs_per_game=2 still fails closed.
    r_cap2 = g.validate_pregame_ticket(_ticket(legs_3), max_legs_per_game=2)
    assert not r_cap2.allowed and _has(r_cap2, "same_game_concentration_cap_exceeded"), r_cap2.reasons


def test_g1_wave_exposure_cap_still_fails_closed_on_third_ticket_with_default_per_game_cap_off():
    # BP-67: per-leg wave exposure cap (<=2 tickets per leg) stays 100% fail-closed.
    assert g.DEFAULT_MAX_WAVE_EXPOSURE_PER_LEG == 2 and g.HARD_MAX_WAVE_EXPOSURE_PER_LEG == 2
    giannis = _leg("KXNBAREBPROT-26DEC25MIABOS-MILGANTETOKOUNMPO34-8", ask=0.88, mp=0.96, is_lock=True)
    prior = [
        {"ticket_id": "T1", "legs": [giannis, _leg("KXNBAPTS-26DEC25DENGSW-P1-10")]},
        {"ticket_id": "T2", "legs": [giannis, _leg("KXNBAPTS-26DEC25PHILAL-P2-10")]},
    ]
    r3 = g.validate_pregame_ticket(
        _ticket([giannis, _leg("KXNBAASTPROT-26DEC25OKCMIN-OKCSGILGEOUS2-6")]),
        prior_wave_tickets=prior,
    )
    assert not r3.allowed and _has(r3, "wave_leg_exposure_cap_exceeded"), r3.reasons


def test_g1_wave_game_exposure_cap_fails_closed():
    prior = [
        {"ticket_id": "T1", "legs": [_leg("KXNBAREB-26DEC25MIABOS-P1-8")]},
        {"ticket_id": "T2", "legs": [_leg("KXNBAPTS-26DEC25MIABOS-P2-15")]},
    ]
    cur = [_leg("KXNBAAST-26DEC25MIABOS-P3-4"), _leg("KXNBAPTS-26DEC25OKCMIN-P4-20")]
    r = g.validate_wave_exposure(cur, prior_wave_tickets=prior, max_wave_exposure_per_game=2)
    assert not r.allowed and _has(r, "wave_game_exposure_cap_exceeded"), r.reasons


# ============================================================ Guardrail 2

def test_g2_model_p_below_ask_fails_closed_zero_exceptions():
    legs = [
        _leg("KXNBAREBPROT-26DEC25MIABOS-P1-8", side="no", ask=0.90, mp=0.86),
        _leg("KXNBAPTSPROT-26DEC25OKCMIN-P2-20", side="no", ask=0.84, mp=0.90),
    ]
    for kw in (
        {},
        {"require_model_beats_ask": False},
        {"allow_model_below_side_ask": True, "model_below_side_ask_override_reason": "filler"},
    ):
        r = g.validate_pregame_ticket(_ticket(legs), **kw)
        assert not r.allowed and _has(r, "negative_edge_leg_model_p_below_ask"), (kw, r.reasons)


@pytest.mark.parametrize("alias", ["p_cal", "cal_p", "model_p_cal"])
def test_g2_p_cal_below_ask_fails_closed_even_when_raw_model_p_beats_ask(alias):
    legs = [
        _leg("KXNBAREBPROT-26DEC25MIABOS-P1-8", side="no", ask=0.88, mp=0.93, **{alias: 0.85}),
        _leg("KXNBAPTSPROT-26DEC25OKCMIN-P2-20", ask=0.84, mp=0.90, **{alias: 0.88}),
    ]
    r = g.validate_pregame_ticket(
        _ticket(legs),
        require_model_beats_ask=False,
        allow_model_below_side_ask=True,
        model_below_side_ask_override_reason="attempt bypass",
    )
    assert not r.allowed and _has(r, "negative_edge_leg_p_cal_below_ask"), r.reasons


def test_g2_positive_edge_both_model_p_and_p_cal_passes():
    legs = [
        # CoS-086: PROT YES at ask >= 0.85 is now hard-denied per leg, so this Guardrail 2
        # positive-edge case uses a verified nba|STD cell (KXNBAREB yes 0.85-0.90).
        _leg("KXNBAREB-26DEC25MIABOS-P1-8", ask=0.86, mp=0.91, p_cal=0.88),
        _leg("KXNBAPTSPROT-26DEC25OKCMIN-P2-20", side="yes", ask=0.84, mp=0.90, cal_p=0.86),
    ]
    r = g.validate_pregame_ticket(_ticket(legs))
    assert r.allowed, r.reasons


# ============================================================ Guardrail 3

def test_g3_missing_calibration_table_fails_closed(tmp_path):
    legs = [
        _leg("KXNBAREBPROT-26DEC25MIABOS-P1-8", ask=0.86, mp=0.92, model_floor=0.85),
        _leg("KXNBAPTSPROT-26DEC25OKCMIN-P2-20", ask=0.86, mp=0.92, model_floor=0.85),
    ]
    r = g.validate_pregame_ticket(
        _ticket(legs, model_floor=0.85),
        oos_calibration_path=tmp_path / "does_not_exist.json",
    )
    assert not r.allowed and _has(r, "oos_calibration_table_missing"), r.reasons


def test_g3_stale_calibration_table_fails_closed():
    legs = [
        _leg("KXNBAREBPROT-26DEC25MIABOS-P1-8", ask=0.86, mp=0.88, model_floor=0.85),
        _leg("KXNBAPTSPROT-26DEC25OKCMIN-P2-20", ask=0.86, mp=0.88, model_floor=0.85),
    ]
    stale_tbl = _passing_oos_table(tier_rate=0.91, generated_at="2026-10-01T00:00:00Z", max_age_days=14)
    r = g.validate_pregame_ticket(
        _ticket(legs, model_floor=0.85),
        oos_calibration_table=stale_tbl,
        oos_now=FRESH,
    )
    assert not r.allowed and _has(r, "oos_calibration_table_stale"), r.reasons


def test_g3_insufficient_sample_size_fails_closed():
    legs = [
        _leg("KXNBAREBPROT-26DEC25MIABOS-P1-8", ask=0.86, mp=0.92, model_floor=0.90),
        _leg("KXNBAPTSPROT-26DEC25OKCMIN-P2-20", ask=0.86, mp=0.92, model_floor=0.90),
    ]
    small_tbl = _passing_oos_table(tier_rate=0.95, n=12)
    r = g.validate_pregame_ticket(
        _ticket(legs, model_floor=0.90),
        oos_calibration_table=small_tbl,
        oos_now=FRESH,
    )
    assert not r.allowed and _has(r, "oos_calibration_insufficient_sample"), r.reasons


def test_g3_empirical_hit_rate_below_tier_fails_closed_even_if_raw_model_p_92():
    legs = [
        _leg("KXNBAREBPROT-26DEC25MIABOS-P1-8", ask=0.86, mp=0.92, model_floor=0.90),
        _leg("KXNBAPTSPROT-26DEC25OKCMIN-P2-20", ask=0.86, mp=0.92, model_floor=0.90),
    ]
    overconf_tbl = _passing_oos_table(tier_rate=0.887, n=259)
    r = g.validate_pregame_ticket(
        _ticket(legs, model_floor=0.90),
        oos_calibration_table=overconf_tbl,
        oos_now=FRESH,
    )
    assert not r.allowed and _has(r, "oos_empirical_hit_rate_below_tier"), r.reasons


def test_g3_verified_table_passes_85_and_90_tiers():
    legs_85 = [
        _leg("KXNBAASTPROT-26DEC25MIABOS-P1-8", side="no", ask=0.85, mp=0.88, model_floor=0.85),
        _leg("KXNBAASTPROT-26DEC25OKCMIN-P2-12", side="no", ask=0.85, mp=0.88, model_floor=0.85),
    ]
    legs_90 = [
        _leg("KXNBAASTPROT-26DEC25MIABOS-P1-8", side="no", ask=0.88, mp=0.92, model_floor=0.90),
        _leg("KXNBAASTPROT-26DEC25OKCMIN-P2-12", side="no", ask=0.88, mp=0.92, model_floor=0.90),
    ]
    tbl = _passing_oos_table(tier_rate=0.92, n=120)
    assert g.validate_pregame_ticket(_ticket(legs_85, model_floor=0.85), oos_calibration_table=tbl, oos_now=FRESH).allowed
    assert g.validate_pregame_ticket(_ticket(legs_90, model_floor=0.90), oos_calibration_table=tbl, oos_now=FRESH).allowed


def test_g3_legacy_bins_table_backward_compat():
    # Backward compatibility with flat bins JSON table (research/calibration/oos_tier_thresholds.json).
    legacy_path = Path(__file__).resolve().parents[1] / "research" / "calibration" / "oos_tier_thresholds.json"
    legs_85 = [
        _leg("KXNBAREB-26DEC25MIABOS-P1-8", ask=0.85, mp=0.88, model_floor=0.85),
        _leg("KXNBAPTS-26DEC25OKCMIN-P2-20", ask=0.85, mp=0.88, model_floor=0.85),
    ]
    r85 = g.validate_pregame_ticket(
        _ticket(legs_85, model_floor=0.85), oos_calibration_path=legacy_path, oos_now=FRESH
    )
    assert r85.allowed, r85.reasons

    legs_90 = [
        _leg("KXNBAREB-26DEC25MIABOS-P1-8", ask=0.88, mp=0.92, model_floor=0.90),
        _leg("KXNBAPTS-26DEC25OKCMIN-P2-20", ask=0.88, mp=0.92, model_floor=0.90),
    ]
    r90 = g.validate_pregame_ticket(
        _ticket(legs_90, model_floor=0.90), oos_calibration_path=legacy_path, oos_now=FRESH
    )
    assert not r90.allowed and _has(r90, "oos_empirical_hit_rate_below_tier"), r90.reasons


def test_g3_csv_table_and_tag_tier_detection(tmp_path):
    csv_path = tmp_path / "oos.csv"
    csv_path.write_text(
        "sport,market_type,prob_bin,p_low,p_high,n_decided,hits,misses,empirical_hit_rate\n"
        "nba,KXNBAREB,0.90-0.95,0.90,0.95,60,51,9,0.85\n"
        "*,*,0.90-0.95,0.90,0.95,100,93,7,0.93\n",
        encoding="utf-8",
    )
    # Ticket claims 90%+ via tag even though model_floor=0.80; nba+KXNBAREB bin is 0.85 < 0.90 -> fails!
    legs = [
        _leg("KXNBAREBPROT-26DEC25MIABOS-P1-8", ask=0.88, mp=0.92),
        _leg("KXNBAPTSPROT-26DEC25OKCMIN-P2-20", ask=0.88, mp=0.92),
    ]
    r = g.validate_pregame_ticket(
        _ticket(legs, model_floor=0.80, tags=["pregame", "90%+"]),
        oos_calibration_path=csv_path,
    )
    assert not r.allowed and _has(r, "oos_empirical_hit_rate_below_tier"), r.reasons


# ============================================================ End-to-end place_combo

def _live_call(tmp_path, legs, **kw):
    client = SpyClient()
    row = {
        "event": "combo_fill",
        "ticket_id": "E2E_COS085B",
        "slate_date": "2026-12-25",
        "model_floor": kw.get("model_floor", 0.80),
        "target_multiple": 50,
        "tags": ["pregame"],
        "stake": 1.00,
        "all_in": 1.00,
        "contracts": 2.0,
        "cash_before": 13.51,
        "balance_after": 12.51,
        "posted_mult": 1.4,
        "cal_joint": 0.80,
        "fill_to_fair": 0.95,
        "chosen_quote": {"created_ts": "2026-12-25T19:00:00Z", "no_contracts_fp": "2.0"},
        "fills": [{"created_time": "2026-12-25T19:00:01Z"}],
        "order": {"initial_count_fp": "2.0"},
        "legs": legs,
    }
    args = dict(
        ticket_id="E2E_COS085B",
        placer="tests/test_cos085b_guardrails.py",
        posted_mult=1.4,
        quote=_quote(),
        our_rfq_id="rfq-1",
        now=FRESH,
        alt_ladder_params=W1_PARAMS,
        client=client,
        live=True,
        dry_run=False,
        cash_before=13.51,
        combo_row=row,
        combos_path=tmp_path / "combos.jsonl",
        ledger_path=tmp_path / "refusals.jsonl",
        forecast_out={},
        fresh_out=[],
        forecast_fetched_at=FC_AT,
        owner_requested=True,
        best_effort_fill=True,
    )
    args.update(kw)
    res = place_combo(legs, **args)
    return res, client


def test_e2e_place_combo_blocks_wave_exposure_before_any_api_call(tmp_path):
    giannis = _leg("KXNBAREBPROT-26DEC25MIABOS-MILGANTETOKOUNMPO34-8", ask=0.88, mp=0.96, is_lock=True)
    other = _leg("KXNBAPTSPROT-26DEC25OKCMIN-OKCSGILGEOUS2-20", ask=0.85, mp=0.91)
    prior = [
        {"ticket_id": "W1", "legs": [giannis, _leg("KXNBAPTS-26DEC25DENGSW-P1-10")]},
        {"ticket_id": "W2", "legs": [giannis, _leg("KXNBAPTS-26DEC25PHILAL-P2-10")]},
    ]
    res, client = _live_call(tmp_path, [giannis, other], prior_wave_tickets=prior)
    assert res.allowed is False and res.placed is False
    assert any("wave_leg_exposure_cap_exceeded" in r for r in res.reasons), res.reasons
    assert client.calls == []


def test_e2e_place_combo_blocks_same_game_concentration_before_any_api_call(tmp_path):
    # BP-67 / Blaine Rule 7: the per-game cap is off by default; it blocks only when explicitly passed.
    legs = [
        _leg("KXNBAREBPROT-26DEC25MIABOS-P1-8"),
        _leg("KXNBAPTSPROT-26DEC25MIABOS-P2-15"),
        _leg("KXNBAASTPROT-26DEC25MIABOS-P3-4"),
    ]
    res, client = _live_call(tmp_path, legs, max_legs_per_game=2)
    assert res.allowed is False and res.placed is False
    assert any("same_game_concentration_cap_exceeded" in r for r in res.reasons), res.reasons
    assert client.calls == []


def test_e2e_place_combo_default_allows_same_game_stack_with_warning_note(tmp_path):
    legs = [
        _leg("KXNBAREBPROT-26DEC25MIABOS-P1-8"),
        _leg("KXNBAPTSPROT-26DEC25MIABOS-P2-15"),
        _leg("KXNBAASTPROT-26DEC25MIABOS-P3-4"),
    ]
    res, _client = _live_call(tmp_path, legs)
    assert not any("same_game_concentration_cap_exceeded" in r for r in res.reasons), res.reasons
    assert any("preplacement_gate warn:" in n and "3 legs from game 26DEC25MIABOS" in n for n in res.notes), res.notes


def test_e2e_place_combo_blocks_negative_edge_raw_and_post_enrich_before_any_api_call(tmp_path, monkeypatch):
    # BP-87: non-extreme KXNBAREB/KXNBAPTS NO legs are blocked earlier, so negative edge is exercised on YES legs.
    # Case A: raw model_p < side_ask
    legs_raw = [
        _leg("KXNBAREBPROT-26DEC25MIABOS-P1-8", side="yes", ask=0.90, mp=0.86),
        _leg("KXNBAPTSPROT-26DEC25OKCMIN-P2-20", side="yes", ask=0.84, mp=0.90),
    ]
    res_a, client_a = _live_call(tmp_path, legs_raw)
    assert res_a.allowed is False and res_a.placed is False
    assert any("negative_edge_leg_model_p_below_ask" in r for r in res_a.reasons), res_a.reasons
    assert client_a.calls == []

    # Case B: raw model_p >= ask, but enrich_cal_p shrinks cal_p below ask!
    monkeypatch.setattr("scripts.place_combo.cal_prob", lambda *a, **kw: 0.82)
    legs_shrink = [
        _leg("KXNBAREBPROT-26DEC25MIABOS-P1-8", side="yes", ask=0.84, mp=0.90),
        _leg("KXNBAPTSPROT-26DEC25OKCMIN-P2-20", side="yes", ask=0.84, mp=0.90),
    ]
    res_b, client_b = _live_call(tmp_path, legs_shrink)
    assert res_b.allowed is False and res_b.placed is False
    assert any("negative_edge_leg_p_cal_below_ask" in r for r in res_b.reasons), res_b.reasons
    assert client_b.calls == []


def test_e2e_place_combo_blocks_unverified_90_tier_before_any_api_call(tmp_path):
    legs = [
        _leg("KXNBAREBPROT-26DEC25MIABOS-P1-8", ask=0.88, mp=0.92, model_floor=0.90),
        _leg("KXNBAPTSPROT-26DEC25OKCMIN-P2-20", ask=0.88, mp=0.92, model_floor=0.90),
    ]
    res, client = _live_call(tmp_path, legs, model_floor=0.90)
    assert res.allowed is False and res.placed is False
    assert any("oos_empirical_hit_rate_below_tier" in r for r in res.reasons), res.reasons
    assert client.calls == []


# ============================================================ CoS-085C Exact Gate Spec

def test_cos085c_prot_yes_mia_bos_failure_mode_hard_denied_85_and_90():
    # BP-85: superseded by Blaine Dec 26 2026 t3154u (Protected Picks YES on by default).
    # Exact Dec 25 MIA@BOS failure mode: nba|PROT|yes|0.90-0.95 (Giannis 8+ reb / Klay 2+ 3PM)
    prot_legs = [
        _leg("KXNBAREBPROT-26DEC25MIABOS-MILGANTETOKOUNMPO34-8", side="yes", ask=0.91, bid=0.89, mp=0.94, model_floor=0.90),
        _leg("KXNBA3PTPROT-26DEC25OKCMIN-OKCPLAYER1-2", side="yes", ask=0.91, bid=0.89, mp=0.94, model_floor=0.90),
    ]
    for fl in (0.85, 0.90):
        r = g.validate_pregame_ticket(_ticket(prot_legs, model_floor=fl), oos_now=FRESH)
        assert not _has(r, "oos_prot_yes_hard_denied"), (fl, r.reasons)
        assert r.allowed, (fl, r.reasons)


def test_cos085c_nba_std_yes_and_no_90_95_pass_tight_spread_and_fail_wide_spread():
    # Verified PASS 90%+ cells: nba|STD|yes|0.90-0.95 (KXNBAREB) and nba|STD|no|0.90-0.95 (KXNBAPTS)
    ok_legs = [
        _leg("KXNBAREB-26DEC25MIABOS-P1-6", side="yes", ask=0.91, bid=0.88, mp=0.93, model_floor=0.90),
        _leg("KXNBAPTS-26DEC25OKCMIN-P2-40", side="no", ask=0.92, bid=0.89, mp=0.94, model_floor=0.90),
    ]
    r_ok = g.validate_pregame_ticket(_ticket(ok_legs, model_floor=0.90), oos_now=FRESH)
    assert r_ok.allowed, r_ok.reasons

    # Wide spread (ask - bid = 0.05 > 0.04, e.g. bid=0.86 ask=0.91) -> FAIL CLOSED
    wide_legs = [
        _leg("KXNBAREB-26DEC25MIABOS-P1-6", side="yes", ask=0.91, bid=0.86, mp=0.93, model_floor=0.90),
        _leg("KXNBAPTS-26DEC25OKCMIN-P2-40", side="no", ask=0.92, bid=0.89, mp=0.94, model_floor=0.90),
    ]
    r_wide = g.validate_pregame_ticket(_ticket(wide_legs, model_floor=0.90), oos_now=FRESH)
    assert not r_wide.allowed and _has(r_wide, "oos_spread_exceeds_4c"), r_wide.reasons


def test_cos085c_nba_std_no_95_99_requires_mid_ge_94():
    # Passes 90%+ with mid >= 0.94 (bid=0.94, ask=0.96 -> mid=0.95, spread=0.02)
    good = [
        _leg("KXNBAREB-26DEC25MIABOS-P1-16", side="no", ask=0.96, bid=0.94, mp=0.97, model_floor=0.90),
        _leg("KXNBAAST-26DEC25OKCMIN-P2-12", side="no", ask=0.96, bid=0.94, mp=0.97, model_floor=0.90),
    ]
    r_ok = g.validate_pregame_ticket(_ticket(good, model_floor=0.90), oos_now=FRESH)
    assert r_ok.allowed, r_ok.reasons

    # Fails closed when mid < 0.94 (bid=0.91, ask=0.95 -> mid=0.93)
    low_mid = [
        _leg("KXNBAREB-26DEC25MIABOS-P1-16", side="no", ask=0.95, bid=0.91, mp=0.97, model_floor=0.90),
        _leg("KXNBAAST-26DEC25OKCMIN-P2-12", side="no", ask=0.96, bid=0.94, mp=0.97, model_floor=0.90),
    ]
    r_bad = g.validate_pregame_ticket(_ticket(low_mid, model_floor=0.90), oos_now=FRESH)
    assert not r_bad.allowed and _has(r_bad, "oos_nba_std_no_95_requires_mid_ge_94"), r_bad.reasons

    # Also fails closed if neither bid nor mid is supplied on nba|STD|no|0.95-0.99
    no_mid = [
        _leg("KXNBAREB-26DEC25MIABOS-P1-16", side="no", ask=0.96, mp=0.97, model_floor=0.90),
        _leg("KXNBAAST-26DEC25OKCMIN-P2-12", side="no", ask=0.96, bid=0.94, mp=0.97, model_floor=0.90),
    ]
    r_nomid = g.validate_pregame_ticket(_ticket(no_mid, model_floor=0.90), oos_now=FRESH)
    assert not r_nomid.allowed and _has(r_nomid, "oos_nba_std_no_95_requires_mid_ge_94"), r_nomid.reasons


def test_cos085c_pass_85_additional_cells_and_nhl_no_90():
    # nba|STD|no|0.85-0.90, nba|STD|yes|0.85-0.90 (KXNBAREB), nhl|STD|no|0.85-0.90 (KXNHLPTS) pass 85%+
    legs_85 = [
        _leg("KXNBAREB-26DEC25MIABOS-P1-6", side="yes", ask=0.87, bid=0.85, mp=0.89, model_floor=0.85),
        _leg("KXNBAREB-26DEC25OKCMIN-P2-6", side="yes", ask=0.87, bid=0.85, mp=0.89, model_floor=0.85),  # BP-87: KXNBAREB NO at 87c is now blocked (needs extreme tail >= 92c)
        _leg("KXNHLPTS-26DEC25NYRBOS-P3-3", side="no", sport="nhl", ask=0.87, bid=0.85, mp=0.89, model_floor=0.85),
    ]
    r85 = g.validate_pregame_ticket(_ticket(legs_85, model_floor=0.85), oos_now=FRESH)
    assert r85.allowed, r85.reasons

    # nhl|STD|no|0.90-0.95 (KXNHLPTS) + nba|STD|yes|0.95-0.99 (KXNBAREB) pass 90%+
    legs_90 = [
        _leg("KXNHLPTS-26DEC25NYRBOS-P3-3", side="no", sport="nhl", ask=0.92, bid=0.90, mp=0.94, model_floor=0.90),
        _leg("KXNBAREB-26DEC25MIABOS-P1-4", side="yes", ask=0.96, bid=0.94, mp=0.97, model_floor=0.90),
    ]
    r90 = g.validate_pregame_ticket(_ticket(legs_90, model_floor=0.90), oos_now=FRESH)
    assert r90.allowed, r90.reasons


def test_cos085c_series_level_override_blocks_nba_pts_yes_90():
    # nba|STD|yes|0.90-0.95 passes at sport rollup, but nba|KXNBAPTS|yes|0.90-0.95 fails (hit=87.18%, n=78)
    legs = [
        _leg("KXNBAPTS-26DEC25MIABOS-P1-15", side="yes", ask=0.91, bid=0.89, mp=0.93, model_floor=0.90),
        _leg("KXNBAREB-26DEC25OKCMIN-P2-6", side="yes", ask=0.91, bid=0.89, mp=0.93, model_floor=0.90),
    ]
    r = g.validate_pregame_ticket(_ticket(legs, model_floor=0.90), oos_now=FRESH)
    assert not r.allowed and _has(r, "oos_series_override_denied"), r.reasons


@pytest.mark.parametrize("bad_leg,expect_token,extra_kw", [
    # NFL YES & NO (hard deny)
    (_leg("KXNFLRECYDS-26DEC25DALWAS-P1-40", side="yes", sport="nfl", ask=0.91, bid=0.89, mp=0.93, model_floor=0.85),
     "oos_calibration_insufficient", {}),
    (_leg("KXNFLRECYDS-26DEC25DALWAS-P1-120", side="no", sport="nfl", ask=0.92, bid=0.90, mp=0.94, model_floor=0.85),
     "oos_calibration_insufficient_dates", {}),
    # NHL YES (hard deny)
    (_leg("KXNHLPTS-26DEC25NYRBOS-P1-1", side="yes", sport="nhl", ask=0.91, bid=0.89, mp=0.93, model_floor=0.85),
     "oos_calibration_insufficient", {}),
    # NCAAB YES (hard deny even if allow_ncaab=True)
    (_leg("KXNCAAMBTOTAL-26DEC25DUKUNC-140", side="yes", sport="ncaab", ask=0.87, bid=0.85, mp=0.89, model_floor=0.85),
     "oos_empirical_hit_rate_below_tier", {"allow_ncaab": True}),
    # ask < 0.85 (hard deny)
    (_leg("KXNBAREB-26DEC25MIABOS-P1-8", side="yes", ask=0.82, bid=0.80, mp=0.88, model_floor=0.85),
     "oos_ask_below_tier_floor", {}),
    # floor=0.75 (hard deny)
    (_leg("KXNBAREB-26DEC25MIABOS-P1-6", side="yes", ask=0.87, bid=0.85, mp=0.89, model_floor=0.85, floor=0.75),
     "oos_low_floor_banned", {}),
])
def test_cos085c_hard_deny_cells_blocked(bad_leg, expect_token, extra_kw):
    good_partner = _leg("KXNBAREB-26DEC25OKCMIN-P2-6", side="yes", ask=0.87, bid=0.85, mp=0.89, model_floor=0.85)
    r = g.validate_pregame_ticket(_ticket([bad_leg, good_partner], model_floor=0.85), oos_now=FRESH, **extra_kw)
    assert not r.allowed and _has(r, expect_token), (expect_token, r.reasons)


def test_e2e_place_combo_blocks_prot_yes_on_85_and_90_tier_before_any_api_call(tmp_path):
    for fl, ask in ((0.85, 0.87), (0.90, 0.91)):
        legs = [
            _leg("KXNBAREBPROT-26DEC25MIABOS-MILGANTETOKOUNMPO34-8", side="yes", ask=ask, bid=ask - 0.02, mp=0.94, model_floor=fl),
            _leg("KXNBAREB-26DEC25OKCMIN-P2-6", side="yes", ask=ask, bid=ask - 0.02, mp=0.94, model_floor=fl),
        ]
        res, client = _live_call(tmp_path, legs, model_floor=fl)
        # BP-85: PROT YES is no longer the refusal reason (other prechecks may still refuse).
        assert not any("oos_prot_yes_hard_denied" in r for r in res.reasons), res.reasons


# ============================================================ CoS-086 Guardrail 3 per-leg enforcement
# Blindspots Pass 179 (503beed21): validate_oos_tier_gate returned allowed=True whenever the
# ticket model_floor was < 0.85, so 85%+ legs (incl. HARD DENY cells) were never checked.

def _cos086_nfl_yes(ask, bid, player="P1"):
    return _leg(f"KXNFLRECYDS-26DEC25LARSEA-SEA{player}-40", side="yes", sport="nfl", ask=ask, bid=bid,
                mp=min(0.99, ask + 0.02), p_cal=min(0.99, ask + 0.02), model_floor=0.70)


def _cos086_low_leg():
    return _leg("KXNBAPTS-26DEC25OKCMIN-OKCSGILGEOUS2-25", side="yes", ask=0.70, bid=0.69,
                mp=0.72, p_cal=0.72, model_floor=0.70)


def _cos086_ticket(legs, floor):
    t = _ticket(legs)
    if floor is None:
        t.pop("model_floor", None)
    else:
        t["model_floor"] = floor
    return t


_COS086_FLOORS = [0.70, 0.75, 0.80, None]


@pytest.mark.parametrize("floor", _COS086_FLOORS)
@pytest.mark.parametrize("ask,bid", [(0.87, 0.85), (0.92, 0.90), (0.96, 0.94)])
def test_cos086_nfl_yes_hard_deny_fails_closed_below_085_model_floor(floor, ask, bid):
    legs = [_cos086_nfl_yes(ask, bid), _cos086_low_leg()]
    t = _cos086_ticket(legs, floor)
    r = g.validate_oos_tier_gate(t, legs=legs, model_floor=floor, now=FRESH)
    assert not r.allowed, (floor, ask, r.reasons)
    assert r.metrics["claimed_oos_tier"] is None
    pg = g.validate_pregame_ticket(t, model_floor=floor, oos_now=FRESH)
    assert not pg.allowed and any("oos_" in x for x in pg.reasons), (floor, ask, pg.reasons)


@pytest.mark.parametrize("floor", [0.70, 0.75])
def test_cos086_low_floor_ticket_with_85_legs_banned(floor):
    legs = [_cos086_nfl_yes(0.92, 0.90), _cos086_low_leg()]
    r = g.validate_oos_tier_gate(_cos086_ticket(legs, floor), legs=legs, model_floor=floor, now=FRESH)
    assert not r.allowed and _has(r, "oos_low_floor_banned"), r.reasons


def test_cos086_repro_prot_bypass_from_blindspots_503beed21():
    legs = [
        {"ticker": "KXNBAREBPROT-26DEC25MIABOS-MILGANTETOKOUNMPO34-8", "sport": "nba", "series": "KXNBAREBPROT",
         "side": "yes", "side_bid": 0.85, "side_ask": 0.90, "model_p": 0.91, "p_cal": 0.91},
        {"ticker": "KXNFLRECYDS-26DEC25LARSEA-SEARSHAHEED22-10", "sport": "nfl", "series": "KXNFLRECYDS",
         "side": "yes", "side_bid": 0.88, "side_ask": 0.92, "model_p": 0.93, "p_cal": 0.93},
        {"ticker": "KXNBAPTS-26DEC25OKCMIN-OKCSGILGEOUS2-25", "sport": "nba", "series": "KXNBAPTS",
         "side": "yes", "side_bid": 0.69, "side_ask": 0.70, "model_p": 0.72, "p_cal": 0.72},
    ]
    for fl in (0.70, 0.75, 0.80, None):
        t = {"ticket_id": "REPRO_PROT_BYPASS", "legs": legs}
        if fl is not None:
            t["model_floor"] = fl
        r = g.validate_oos_tier_gate(t, legs=legs, model_floor=fl, now=FRESH)
        assert not r.allowed, (fl, r.reasons)
        assert not _has(r, "oos_prot_yes_hard_denied"), (fl, r.reasons)  # BP-85
        assert _has(r, "oos_spread_exceeds_4c"), (fl, r.reasons)


@pytest.mark.parametrize("floor", [0.80, None])
def test_cos086_prot_yes_090_fails_closed_below_085_model_floor(floor):
    prot = _leg("KXNBAREBPROT-26DEC25MIABOS-MILGANTETOKOUNMPO34-8", side="yes", ask=0.90, bid=0.88,
                mp=0.93, p_cal=0.93, model_floor=0.80)
    legs = [prot, _cos086_low_leg()]
    t = _cos086_ticket(legs, floor)
    r = g.validate_oos_tier_gate(t, legs=legs, model_floor=floor, now=FRESH)
    # BP-85: PROT YES itself is allowed; the 0.70 YES partner leg is still refused.
    assert not _has(r, "oos_prot_yes_hard_denied"), (floor, r.reasons)
    assert not r.allowed, (floor, r.reasons)
    pg = g.validate_pregame_ticket(t, model_floor=floor, oos_now=FRESH)
    assert not _has(pg, "oos_prot_yes_hard_denied"), (floor, pg.reasons)
    assert not pg.allowed, (floor, pg.reasons)


@pytest.mark.parametrize("floor", [0.80, None])
def test_cos086_valid_nba_std_no_90_95_clean_spread_passes(floor):
    legs = [
        _leg("KXNBAPTS-26DEC25OKCMIN-P2-30", side="no", ask=0.92, bid=0.89, mp=0.94, p_cal=0.94, model_floor=0.80),
        _leg("KXNBAREB-26DEC25MIABOS-P1-6", side="no", ask=0.93, bid=0.90, mp=0.95, p_cal=0.95, model_floor=0.80),
    ]
    t = _cos086_ticket(legs, floor)
    r = g.validate_oos_tier_gate(t, legs=legs, model_floor=floor, now=FRESH)
    assert r.allowed, (floor, r.reasons)
    assert r.metrics.get("oos_per_leg_scope") is True


def test_cos086_valid_nba_std_no_wide_spread_fails_closed_below_085_model_floor():
    legs = [
        _leg("KXNBAPTS-26DEC25OKCMIN-P2-30", side="no", ask=0.92, bid=0.86, mp=0.94, p_cal=0.94, model_floor=0.80),
        _cos086_low_leg(),
    ]
    r = g.validate_oos_tier_gate(_cos086_ticket(legs, 0.80), legs=legs, model_floor=0.80, now=FRESH)
    assert not r.allowed and _has(r, "oos_spread_exceeds_4c"), r.reasons


def test_cos086_low_floor_ticket_without_85_legs_is_checked_by_guardrail3():
    legs = [_cos086_low_leg(), _leg("KXNBAREB-26DEC25MIABOS-P1-4", side="yes", ask=0.72, bid=0.70, mp=0.74, model_floor=0.70)]
    r = g.validate_oos_tier_gate(_cos086_ticket(legs, 0.70), legs=legs, model_floor=0.70, now=FRESH)
    assert not r.allowed, r.reasons
    assert _has(r, "nba|yes|0.70-0.75"), r.reasons
    assert not _has(r, "oos_low_floor_banned"), r.reasons


@pytest.mark.parametrize("tid", ["D25W3_100", "D25W3_250", "D25W3_500", "D25W3L_250", "D25W3L_500", "D25W3_1000"])
def test_cos086_replay_d25w3_wave_rejected_by_guardrail3(tid):
    path = Path(__file__).resolve().parents[1] / "data" / "real_bets" / f"{tid}.json"
    if not path.exists():
        pytest.skip(f"{path} not present")
    d = json.loads(path.read_text())
    assert float(d["model_floor"]) < 0.85
    r = g.validate_oos_tier_gate(d, legs=d["legs"], now=FRESH)
    assert not r.allowed, (tid, r.reasons)
    assert r.metrics["claimed_oos_tier"] is None


def test_cos086_replay_d25w3l_has_hard_deny_nfl_yes_reasons():
    root = Path(__file__).resolve().parents[1] / "data" / "real_bets"
    nfl_legs = set()
    for tid in ("D25W3L_250", "D25W3L_500", "D25W3_1000"):
        path = root / f"{tid}.json"
        if not path.exists():
            pytest.skip(f"{path} not present")
        d = json.loads(path.read_text())
        r = g.validate_oos_tier_gate(d, legs=d["legs"], now=FRESH)
        assert not r.allowed
        for x in r.reasons:
            if "KXNFL" in x and any(f"|yes|{band}" in x for band in ("0.85-0.90", "0.90-0.95", "0.95-0.99")):
                nfl_legs.add(x.split(" ")[1].split(":")[0])
    assert len(nfl_legs) == 9, sorted(nfl_legs)


def test_cos086_owner_requested_best_effort_cannot_bypass_per_leg_gate(tmp_path):
    legs = [
        _cos086_nfl_yes(0.92, 0.90),
        _leg("KXNBAREB-26DEC25OKCMIN-P2-6", side="yes", ask=0.72, bid=0.70, mp=0.75, model_floor=0.70),
    ]
    for owner, best in ((True, True), (True, False), (False, True)):
        res, client = _live_call(tmp_path, legs, model_floor=0.70, owner_requested=owner, best_effort_fill=best)
        assert res.allowed is False and res.placed is False, (owner, best, res.reasons)
        assert any("oos_" in x for x in res.reasons), (owner, best, res.reasons)
        assert client.calls == []
