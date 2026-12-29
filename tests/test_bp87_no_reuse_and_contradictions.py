"""BP-87: Grok Bot / Blaine Dec 26 2026 3:08 PM PT (ask-aph7iq).

* Default strategy: Protected YES star-floor.
* NO legs: at most 1 ticket per slate (no reuse across a wave or logged same-slate rows).
* NBA rebounds / points NO only on a genuinely extreme tail.
* Cross-ticket contradictions on the same slate are refused.
"""
import json

import pytest

from research.live_snipe import preplacement_gate as g
from scripts import place_combo as pc


def leg(ticker, side="yes", ask=0.90, mp=0.94, **extra):
    series = ticker.split("-")[0]
    d = {
        "ticker": ticker, "market_ticker": ticker, "series": series,
        "event_ticker": "-".join(ticker.split("-")[:2]),
        "side": side, "sport": "nba", "side_ask": ask, "ask": ask,
        "side_bid": round(ask - 0.02, 4), "model_p": mp, "model_floor": 0.80,
        "has_model": True, "model_source": "alt_ladder",
    }
    d.update(extra)
    return d


def ticket(legs, tid="BP87_T", slate="2026-12-26"):
    return {"ticket_id": tid, "slate_date": slate, "stake": 1.0, "model_floor": 0.80, "legs": legs}


def has(result, token):
    reasons = result.reasons if hasattr(result, "reasons") else result
    return any(token in str(r) for r in reasons)


YES_A = "KXNBAREBPROT-26DEC26LALGSW-LALLJAMES23-6"
YES_B = "KXNBAREBPROT-26DEC26BOSNYK-BOSJTATUM0-6"
DANIELS_NO_12 = "KXNBAREB-26DEC26CHAATL-ATLDDANIELS5-12"
DANIELS_YES_10_PROT = "KXNBAREBPROT-26DEC26CHAATL-ATLDDANIELS5-10"
REID_NO_25 = "KXNBAPTS-26DEC26CHAATL-CHANREID0-25"


# ------------------------------------------------------ 1. strategy default


def test_default_strategy_is_protected_yes_star_floor():
    assert g.DEFAULT_STRATEGY_MODE == "protected_yes_star_floor"
    assert pc.DEFAULT_STRATEGY_MODE == "protected_yes_star_floor"
    assert pc.PREFER_PROTECTED_YES_STAR_FLOORS is True
    pool = [
        leg(DANIELS_NO_12, side="no", ask=0.93, mp=0.97),          # NO, highest prob
        leg("KXNBAPTS-26DEC26BOSNYK-BOSJBROWN7-10", side="yes", ask=0.90, mp=0.93),
        leg(YES_A, side="yes", ask=0.88, mp=0.91),                  # PROT YES
        leg("KXNBAREB-26DEC26MIACHI-MIACC5-6", side="yes", ask=0.92, mp=0.95),
    ]
    ranked = pc.rank_legs_for_strategy(pool)
    assert [l["ticker"] for l in ranked] == [
        YES_A,
        "KXNBAREB-26DEC26MIACHI-MIACC5-6",
        "KXNBAPTS-26DEC26BOSNYK-BOSJBROWN7-10",
        DANIELS_NO_12,
    ]
    assert pc.select_legs_for_strategy(pool, 2)[0]["ticker"] == YES_A
    # explicit opt-in to other modes
    neutral = pc.rank_legs_for_strategy(pool, strategy_mode="highest_probability")
    assert neutral[0]["ticker"] == DANIELS_NO_12
    assert pc.rank_legs_for_strategy(pool, prefer_protected_yes_star_floors=False)[0]["ticker"] == DANIELS_NO_12
    assert [l["ticker"] for l in pc.rank_legs_for_strategy(pool, strategy_mode="input_order")] == \
        [l["ticker"] for l in pool]
    with pytest.raises(ValueError):
        pc.rank_legs_for_strategy(pool, strategy_mode="nope")


# ------------------------------------------------------ 2. NO reuse cap = 1


def test_no_leg_reuse_blocked_across_wave_while_yes_allows_two():
    no_leg = leg("KXNBAAST-26DEC26TORORL-ORLJSUGGS4-10", side="no", ask=0.91, mp=0.93)
    yes_leg = leg(YES_B, side="yes", ask=0.92, mp=0.95)
    t1 = {"ticket_id": "W_T1", "legs": [no_leg, yes_leg]}
    # first reuse of the NO leg (2nd ticket) is refused
    r = g.validate_pregame_ticket(ticket([dict(no_leg), leg(YES_A)]), prior_wave_tickets=[t1],
                                  load_slate_history=False, require_cash=False)
    assert not r.allowed and has(r, "no_leg_reused_across_slate_tickets"), r.reasons
    # PROT variant of the same NO leg is the same leg
    prot_variant = dict(no_leg, ticker="KXNBAASTPROT-26DEC26TORORL-ORLJSUGGS4-10",
                        market_ticker="KXNBAASTPROT-26DEC26TORORL-ORLJSUGGS4-10")
    r = g.validate_pregame_ticket(ticket([prot_variant, leg(YES_A)]), prior_wave_tickets=[t1],
                                  load_slate_history=False, require_cash=False)
    assert not r.allowed and has(r, "no_leg_reused_across_slate_tickets"), r.reasons
    # YES leg on its 2nd ticket is still allowed (existing <= 2 cap)
    r = g.validate_pregame_ticket(ticket([dict(yes_leg), leg(YES_A)]), prior_wave_tickets=[t1],
                                  load_slate_history=False, require_cash=False)
    assert r.allowed, r.reasons
    # YES leg on its 3rd ticket still hits the existing cap
    t2 = {"ticket_id": "W_T2", "legs": [yes_leg, leg(YES_A)]}
    r = g.validate_pregame_ticket(ticket([dict(yes_leg), leg("KXNBAPTS-26DEC26MIACHI-MIACC5-10")]),
                                  prior_wave_tickets=[t1, t2], load_slate_history=False, require_cash=False)
    assert not r.allowed and has(r, "wave_leg_exposure_cap_exceeded"), r.reasons


def _write_jsonl(path, rows):
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")


def test_no_leg_reuse_blocked_against_logged_same_slate_rows(tmp_path):
    hist = tmp_path / "combos.jsonl"
    no_leg = leg("KXNBAAST-26DEC26TORORL-ORLJSUGGS4-10", side="no", ask=0.91, mp=0.93)
    _write_jsonl(hist, [
        {"event": "combo_fill", "tag": "OLD_WAVE", "wave_id": "OTHER_WAVE",
         "slate_date": "2026-12-26", "legs": [no_leg, leg(YES_B)]},
        {"event": "settlement", "tag": "OLD_WAVE"},
        {"event": "combo_refusal", "tag": "REF", "slate_date": "2026-12-26", "legs": [leg(YES_A)]},
        {"event": "combo_fill", "tag": "PREV_DAY", "slate_date": "2026-12-25",
         "legs": [leg("KXNBAAST-26DEC25TORORL-ORLJSUGGS4-10", side="no", ask=0.91, mp=0.93)]},
    ])
    # settled ticket from another wave on the same slate still counts
    r = g.validate_pregame_ticket(ticket([dict(no_leg), leg(YES_A)]), slate_combos_path=hist, require_cash=False)
    assert not r.allowed and has(r, "no_leg_reused_across_slate_tickets"), r.reasons
    assert r.metrics["bp87_slate_history_loaded"] is True
    # a different NO leg not used on the slate passes
    fresh = leg("KXNBAAST-26DEC26PHXDAL-DALKYRIE2-10", side="no", ask=0.91, mp=0.93)
    r = g.validate_pregame_ticket(ticket([fresh, leg(YES_A)]), slate_combos_path=hist, require_cash=False)
    assert r.allowed, r.reasons
    # explicit existing_tickets also count
    r = g.validate_pregame_ticket(ticket([dict(no_leg), leg(YES_A)]),
                                  existing_tickets=[{"ticket_id": "X", "legs": [no_leg]}],
                                  load_slate_history=False, require_cash=False)
    assert not r.allowed and has(r, "no_leg_reused_across_slate_tickets"), r.reasons


def test_pytest_does_not_read_live_ledger_unless_pointed(monkeypatch, tmp_path):
    # Under pytest with no explicit history, the live ledger is not loaded.
    r = g.validate_pregame_ticket(ticket([leg(YES_A), leg(YES_B)]))
    assert r.metrics["bp87_slate_history_loaded"] is False
    # Outside pytest (production) the default ledger is read.
    hist = tmp_path / "combos.jsonl"
    no_leg = leg("KXNBAAST-26DEC26TORORL-ORLJSUGGS4-10", side="no", ask=0.91, mp=0.93)
    _write_jsonl(hist, [{"event": "combo_fill", "tag": "P", "slate_date": "2026-12-26", "legs": [no_leg]}])
    monkeypatch.setattr(g, "BP87_DEFAULT_COMBOS_JSONL", hist)
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    r = g.validate_pregame_ticket(ticket([dict(no_leg), leg(YES_A)]))
    assert r.metrics["bp87_slate_history_loaded"] is True
    assert not r.allowed and has(r, "no_leg_reused_across_slate_tickets"), r.reasons


def test_place_combo_wires_slate_history_and_strategy(tmp_path):
    hist = tmp_path / "combos.jsonl"
    no_leg = leg("KXNBAAST-26DEC26TORORL-ORLJSUGGS4-10", side="no", ask=0.91, mp=0.93)
    _write_jsonl(hist, [{"event": "combo_fill", "tag": "P", "slate_date": "2026-12-26",
                         "legs": [no_leg, leg(YES_B)]}])
    res = pc.place_combo([dict(no_leg), leg(YES_A)], ticket_id="BP87_PC", placer="test",
                         dry_run=True, combos_path=hist, ledger_path=tmp_path / "ref.jsonl",
                         slate_combos_path=hist)
    assert not res.allowed
    assert any("no_leg_reused_across_slate_tickets" in r for r in res.reasons), res.reasons
    assert any(n.startswith("strategy_mode: protected_yes_star_floor") for n in res.notes), res.notes
    ranking = [n for n in res.notes if n.startswith("strategy_ranking: ")][0]
    assert ranking.index(YES_A) < ranking.index(no_leg["ticker"]), ranking


# ------------------------------------------------------ 3. extreme-tail NO


def test_daniels_12reb_no_and_reid_25pts_no_blocked():
    daniels = leg(DANIELS_NO_12, side="no", ask=0.86, mp=0.8751, line=11.5, player="Dyson Daniels")
    reid = leg(REID_NO_25, side="no", ask=0.81, mp=0.8516, line=24.5, player="Naz Reid")
    for bad in (daniels, reid):
        r = g.validate_pregame_ticket(ticket([bad, leg(YES_A)]), load_slate_history=False, require_cash=False)
        assert not r.allowed and has(r, "bp87_no_not_extreme_tail"), r.reasons
    # even at >= 92c the 12+ reb / 25+ pts rungs are not extreme tails
    r = g.validate_pregame_ticket(ticket([dict(daniels, side_ask=0.95, ask=0.95, model_p=0.96), leg(YES_A)]),
                                  load_slate_history=False, require_cash=False)
    assert not r.allowed and has(r, "bp87_no_not_extreme_tail"), r.reasons
    # 14+ reb NO and 30+ pts NO are still not extreme tails
    for tk in ("KXNBAREB-26DEC26CHAATL-ATLDDANIELS5-14", "KXNBAPTS-26DEC26CHAATL-CHANREID0-30"):
        r = g.validate_pregame_ticket(ticket([leg(tk, side="no", ask=0.95, mp=0.96), leg(YES_A)]),
                                      load_slate_history=False, require_cash=False)
        assert not r.allowed and has(r, "bp87_no_not_extreme_tail"), r.reasons


def test_extreme_tail_no_passes_and_requires_92c():
    reb16 = leg("KXNBAREB-26DEC26CHAATL-ATLDDANIELS5-16", side="no", ask=0.93, mp=0.94, line=15.5)
    pts40 = leg("KXNBAPTS-26DEC26CHAATL-CHANREID0-40", side="no", ask=0.94, mp=0.95, line=39.5)
    for ok in (reb16, pts40):
        r = g.validate_bp87_extreme_tail_no([ok])
        assert r.allowed, r.reasons
    r = g.validate_pregame_ticket(ticket([reb16, leg(YES_A)]), load_slate_history=False, require_cash=False)
    assert not has(r, "bp87_no_not_extreme_tail"), r.reasons
    # extreme rung but priced under 92c -> blocked
    r = g.validate_bp87_extreme_tail_no([dict(reb16, side_ask=0.90, ask=0.90)])
    assert not r.allowed and has(r, "side_ask")
    r = g.validate_bp87_extreme_tail_no([dict(pts40, model_p=0.90)])
    assert not r.allowed and has(r, "model_p")
    # PROT NO variant uses the same series rule
    r = g.validate_bp87_extreme_tail_no([leg("KXNBAREBPROT-26DEC26CHAATL-ATLDDANIELS5-12", side="no",
                                             ask=0.95, mp=0.96)])
    assert not r.allowed
    # YES legs and other NO series are untouched
    assert g.validate_bp87_extreme_tail_no([leg(DANIELS_NO_12, side="yes", ask=0.86, mp=0.88)]).allowed
    assert g.validate_bp87_extreme_tail_no([leg("KXNBAAST-26DEC26CHAATL-ATLDDANIELS5-4", side="no",
                                                ask=0.86, mp=0.88)]).allowed
    assert g.BP87_EXTREME_TAIL_NO_MIN_RUNG == {"KXNBAREB": 16.0, "KXNBAPTS": 35.0}


# ------------------------------------------------------ 4. contradictions


def test_daniels_contradiction_across_same_slate_tickets():
    prior_prot = {"ticket_id": "D26_PROT_500X", "slate_date": "2026-12-26",
                  "legs": [leg(DANIELS_YES_10_PROT, side="yes", ask=0.94, mp=0.95, player="Dyson Daniels")]}
    cand = leg(DANIELS_NO_12, side="no", ask=0.95, mp=0.96)
    r = g.validate_cross_ticket_contradictions([cand], prior_tickets=[prior_prot])
    assert not r.allowed and has(r, "cross_ticket_contradiction"), r.reasons
    # non-PROT prior YES is caught too
    prior_std = {"ticket_id": "P", "legs": [leg("KXNBAREB-26DEC26CHAATL-ATLDDANIELS5-10", side="yes")]}
    r = g.validate_pregame_ticket(ticket([cand, leg(YES_A)]), existing_tickets=[prior_std],
                                  load_slate_history=False, require_cash=False)
    assert not r.allowed and has(r, "cross_ticket_contradiction"), r.reasons
    # prior ticket stored game without the date still matches via ticker game code
    prior_short = {"ticket_id": "P2", "legs": [dict(prior_prot["legs"][0], game="CHAATL")]}
    assert not g.validate_cross_ticket_contradictions([cand], prior_tickets=[prior_short]).allowed
    # reverse direction: candidate YES vs prior NO
    r = g.validate_cross_ticket_contradictions(
        [leg(DANIELS_YES_10_PROT, side="yes")],
        prior_tickets=[{"ticket_id": "N", "legs": [leg(DANIELS_NO_12, side="no")]}])
    assert not r.allowed
    # same side on the same player+stat is not a contradiction
    r = g.validate_cross_ticket_contradictions(
        [leg("KXNBAREB-26DEC26CHAATL-ATLDDANIELS5-16", side="no", ask=0.93, mp=0.94)],
        prior_tickets=[{"ticket_id": "N", "legs": [leg(DANIELS_NO_12, side="no")]}])
    assert r.allowed
    # different player is not a contradiction
    r = g.validate_cross_ticket_contradictions(
        [leg("KXNBAREB-26DEC26CHAATL-CHANREID0-16", side="no", ask=0.93, mp=0.94)],
        prior_tickets=[prior_prot])
    assert r.allowed
    # within one ticket
    r = g.validate_cross_ticket_contradictions([leg(DANIELS_YES_10_PROT, side="yes"), cand])
    assert not r.allowed and has(r, "this ticket")


def test_contradiction_loaded_from_same_slate_jsonl(tmp_path):
    hist = tmp_path / "combos.jsonl"
    _write_jsonl(hist, [{"event": "combo_fill", "tag": "D26_PROT_1000X", "slate_date": "2026-12-26",
                         "legs": [leg(DANIELS_YES_10_PROT, side="yes", ask=0.92, mp=0.93)]}])
    cand = leg("KXNBAAST-26DEC26PHXDAL-DALKYRIE2-10", side="no", ask=0.91, mp=0.93)
    daniels = leg(DANIELS_NO_12, side="no", ask=0.95, mp=0.96)
    r = g.validate_pregame_ticket(ticket([daniels, cand]), slate_combos_path=hist, require_cash=False)
    assert not r.allowed and has(r, "cross_ticket_contradiction"), r.reasons
