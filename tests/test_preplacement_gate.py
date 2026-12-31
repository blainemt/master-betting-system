"""Unit tests for research.live_snipe.preplacement_gate (CoS-039).

Local only: no network, no Kalshi API, no orders, no writes to data/.
"""
import copy
import math

import pytest

from research.live_snipe import preplacement_gate as g


# GB-228 (N-20261230-08): pin Blaine's stake schedule so these tests do not depend on the
# wall-clock date. Current rule (Dec 30 2026 8:31 PM PT): $5 per ticket from Dec 31 2026 PT.
CURRENT_STAKE = 5.0


@pytest.fixture(autouse=True)
def _pin_stake_schedule(monkeypatch):
    import research.bankroll.stake_schedule as ss
    monkeypatch.setattr(ss, "default_stake", lambda *a, **k: CURRENT_STAKE)
    yield


def leg(ticker, side="no", ask=0.88, mp=0.90, **kw):
    d = {"ticker": ticker, "side": side, "side_ask": ask, "model_p": mp}
    d.update(kw)
    return d


def good_legs():
    return [
        leg("KXNBAAST-26DEC23LALBOS-LALJA1-10", ask=0.91, mp=0.93),
        leg("KXNBAREB-26DEC23GSWPHX-GSWBB2-12", side="yes"),
        leg("KXNHLPTS-26DEC23NYRTOR-TORAM3-3", ask=0.86, mp=0.89),
        leg("KXNBAREB-26DEC24HOUPHI-PHIAA4-110", side="yes", ask=0.87, mp=0.91),
    ]


def good_ticket(**kw):
    t = {"ticket_id": "D23_X_50", "legs": good_legs(), "stake": 0.98,
         "cash_before": 5.00, "model_floor": 0.80, "target_multiple": 50}
    t.update(kw)
    return t


def has(res, token):
    return any(token in r for r in res.reasons)


# ------------------------------------------------------------ happy path

def test_good_pregame_ticket_passes():
    r = g.validate_pregame_ticket(good_ticket())
    assert r.allowed, r.reasons
    assert r.metrics["cal_joint"] == pytest.approx(0.93 * 0.90 * 0.89 * 0.91)
    assert r.metrics["cash_after"] == pytest.approx(4.02)


# ------------------------------------------------------------ NCAAB ban

@pytest.mark.parametrize("t", [
    "KXNCAAMBGAME-26DEC23DUKEUNC-DUKE",
    "KXNCAAWBGAME-26DEC23UCONNSC-UCONN",
    "KXNCAABSPREAD-26DEC23KUUK-KU3",
])
def test_ncaab_legs_allowed_but_womens_still_blocked(t):
    legs = good_legs() + [leg(t)]
    r = g.validate_pregame_ticket(good_ticket(legs=legs))
    if "NCAAWB" in t:
        assert not r.allowed and has(r, "ncaawb_excluded")
    else:
        assert not has(r, "ncaab_banned_cos037")
        # The separate empirical-performance audit still applies to men's NCAAB.
        assert not r.allowed and has(r, "oos_empirical_wilson_lo_below_tier")
        qualifying = g.validate_pregame_ticket(good_ticket(legs=good_legs() + [leg(t, ask=0.80, mp=0.84)]))
        assert qualifying.allowed, qualifying.reasons
        explicit = g.validate_pregame_ticket(good_ticket(legs=legs), allow_ncaab=False)
        assert not explicit.allowed and has(explicit, "ncaab_banned_cos037")

    missing = g.validate_pregame_ticket(good_ticket(legs=good_legs() + [leg(t, mp=None)]))
    assert not missing.allowed


def test_ncaab_detected_by_sport_field():
    legs = good_legs() + [leg("KXSOMESERIES-26DEC23AAABBB-X", sport="NCAAB")]
    r = g.validate_pregame_ticket(good_ticket(legs=legs))
    assert not has(r, "ncaab_banned_cos037")
    explicit = g.validate_pregame_ticket(good_ticket(legs=legs), allow_ncaab=False)
    assert not explicit.allowed and has(explicit, "ncaab_banned_cos037")


def test_ncaab_allowed_only_when_configured():
    legs = good_legs() + [leg("KXNCAAMBGAME-26DEC23DUKEUNC-DUKE", ask=0.80, mp=0.84)]
    r = g.validate_pregame_ticket(good_ticket(legs=legs), allow_ncaab=True)
    assert r.allowed, r.reasons


# ------------------------------------------------------------ stake / cash

def test_stake_above_scheduled_cap_rejected():
    r = g.validate_pregame_ticket(good_ticket(stake=CURRENT_STAKE + 0.45, cash_before=20.0))
    assert not r.allowed and has(r, "stake_above_cap")


def test_stake_exactly_scheduled_cap_ok():
    r = g.validate_pregame_ticket(good_ticket(stake=CURRENT_STAKE, cash_before=20.0))
    assert r.allowed, r.reasons
    assert r.metrics["effective_max_stake"] == pytest.approx(CURRENT_STAKE)


def test_old_one_dollar_stake_still_ok():
    r = g.validate_pregame_ticket(good_ticket(stake=1.00, cash_before=6.0))
    assert r.allowed, r.reasons


@pytest.mark.parametrize("scheduled", [2.50, 5.0, 10.0])
def test_stake_cap_follows_schedule(monkeypatch, scheduled):
    import research.bankroll.stake_schedule as ss
    monkeypatch.setattr(ss, "default_stake", lambda *a, **k: scheduled)
    ok = g.validate_pregame_ticket(good_ticket(stake=scheduled, cash_before=scheduled + 20))
    assert ok.allowed, ok.reasons
    bad = g.validate_pregame_ticket(good_ticket(stake=scheduled + 0.5, cash_before=scheduled + 20))
    assert not bad.allowed and has(bad, "stake_above_cap")


def test_stake_override_requires_blaine_request_id():
    r = g.validate_pregame_ticket(good_ticket(stake=CURRENT_STAKE + 0.45, cash_before=20.0),
                                  max_stake=CURRENT_STAKE + 0.5)
    assert not r.allowed and has(r, "max_stake_override_requires_blaine_request_id")
    assert has(r, "stake_above_cap")


def test_stake_override_with_blaine_request_id_ok():
    r = g.validate_pregame_ticket(good_ticket(stake=CURRENT_STAKE + 0.45, cash_before=20.0),
                                  max_stake=CURRENT_STAKE + 0.5, blaine_request_id="t2607u")
    assert r.allowed, r.reasons


def test_missing_stake_rejected():
    t = good_ticket()
    del t["stake"]
    r = g.validate_pregame_ticket(t)
    assert not r.allowed and has(r, "missing_stake")


def test_cash_after_below_one_rejected():
    r = g.validate_pregame_ticket(good_ticket(stake=0.98, cash_before=1.68))
    assert not r.allowed and has(r, "cash_after_below_floor")


def test_cash_after_between_one_and_three_warns_only():
    r = g.validate_pregame_ticket(good_ticket(stake=0.98, cash_before=3.20))
    assert r.allowed, r.reasons
    assert any("warn floor" in w for w in r.warnings)


def test_missing_cash_rejected():
    t = good_ticket()
    del t["cash_before"]
    r = g.validate_pregame_ticket(t)
    assert not r.allowed and has(r, "missing_cash_before")


# ------------------------------------------------------------ model coverage

def test_missing_model_p_rejected_even_if_cal_p_present():
    legs = good_legs()
    legs[0]["model_p"] = None
    legs[0]["cal_p"] = 0.95
    r = g.validate_pregame_ticket(good_ticket(legs=legs))
    assert not r.allowed and has(r, "missing_model_p")


def test_market_fallback_flag_rejected():
    legs = good_legs()
    legs[1]["market_fallback"] = True
    r = g.validate_pregame_ticket(good_ticket(legs=legs))
    assert not r.allowed and has(r, "market_fallback_or_ask_only")


def test_ask_only_source_rejected():
    legs = good_legs()
    legs[2]["model_source"] = "ask_only"
    r = g.validate_pregame_ticket(good_ticket(legs=legs))
    assert not r.allowed and has(r, "market_fallback_or_ask_only")


def test_leg_tag_market_fallback_rejected():
    legs = good_legs()
    legs[2]["tags"] = ["market_fallback"]
    r = g.validate_pregame_ticket(good_ticket(legs=legs))
    assert not r.allowed and has(r, "market_fallback_or_ask_only")


def test_unmodeled_prot_yes_filler_rejected():
    legs = good_legs() + [leg("KXNBAPTSPROT-26DEC23MIACHI-MIACC5-10", side="yes", ask=0.95, mp=None,
                              cal_p=0.95)]
    r = g.validate_pregame_ticket(good_ticket(legs=legs))
    assert not r.allowed and has(r, "unmodeled_prot_yes_filler")


def test_prot_yes_with_model_p_equal_ask_and_no_model_source_rejected():
    legs = good_legs() + [leg("KXNBAPTSPROT-26DEC23MIACHI-MIACC5-10", side="yes", ask=0.95, mp=0.95)]
    r = g.validate_pregame_ticket(good_ticket(legs=legs))
    assert not r.allowed and has(r, "unmodeled_prot_yes_filler")


def test_prot_yes_with_real_model_source_ok():
    legs = good_legs() + [leg("KXNBAPTSPROT-26DEC23MIACHI-MIACC5-10", side="yes", ask=0.80, mp=0.95,
                              model_source="alt_ladder")]
    r = g.validate_pregame_ticket(good_ticket(legs=legs))
    # BP-85 (Blaine Dec 26 2026 t3154u): *PROT YES legs are allowed by default.
    assert r.allowed, r.reasons
    assert not has(r, "oos_prot_yes_hard_denied"), r.reasons


def test_model_p_below_floor_rejected():
    legs = good_legs()
    legs[0]["model_p"] = 0.75
    r = g.validate_pregame_ticket(good_ticket(legs=legs))
    assert not r.allowed and has(r, "model_p_below_floor")


def test_ticket_model_floor_respected():
    legs = good_legs()
    legs[0]["model_p"] = 0.82
    r = g.validate_pregame_ticket(good_ticket(legs=legs, model_floor=0.85))
    assert not r.allowed and has(r, "model_p_below_floor")


def test_require_model_beats_ask_optional():
    # CoS-085B Guardrail 2: ZERO exceptions for negative-edge legs (model_p < side_ask).
    # Legacy require_model_beats_ask=False can no longer bypass this.
    legs = good_legs()
    legs[0]["side_ask"] = 0.96  # model 0.93 < ask
    r = g.validate_pregame_ticket(good_ticket(legs=legs))
    assert not r.allowed and has(r, "negative_edge_leg_model_p_below_ask")
    r = g.validate_pregame_ticket(good_ticket(legs=legs), require_model_beats_ask=False)
    assert not r.allowed and has(r, "negative_edge_leg_model_p_below_ask")
    r2 = g.validate_pregame_ticket(good_ticket(legs=legs), require_model_beats_ask=True)
    assert not r2.allowed and has(r2, "negative_edge_leg_model_p_below_ask")


def test_missing_side_ask_rejected():
    legs = good_legs()
    del legs[0]["side_ask"]
    r = g.validate_pregame_ticket(good_ticket(legs=legs))
    assert not r.allowed and has(r, "missing_side_ask")


def test_single_leg_rejected():
    r = g.validate_pregame_ticket(good_ticket(legs=good_legs()[:1]))
    assert not r.allowed and has(r, "single_leg_not_a_parlay")


# ------------------------------------------------------------ concentration

def test_four_legs_same_game_allowed_by_default_with_warning():
    # BP-67 / Blaine Rule 7: NO per-game leg cap by default; > 2 legs from one game is warning only.
    legs = [
        leg("KXNBAAST-26DEC23LALBOS-LALJA1-10", ask=0.91, mp=0.93),
        leg("KXNBAREB-26DEC23LALBOS-BOSBB2-12", side="yes"),
        leg("KXNBAPTS-26DEC23LALBOS-LALCC3-40", ask=0.93, mp=0.94),
        leg("KXNBA3PT-26DEC23LALBOS-BOSDD4-4", side="yes"),
    ]
    r = g.validate_pregame_ticket(good_ticket(legs=legs))
    assert r.allowed, r.reasons
    assert not has(r, "same_game_concentration_cap_exceeded")
    assert r.metrics["legs_per_game"]["26DEC23LALBOS"] == 4
    assert any("4 legs from game 26DEC23LALBOS" in w and "informational" in w for w in r.warnings), r.warnings
    r_cap2 = g.validate_pregame_ticket(good_ticket(legs=legs), max_legs_per_game=2)
    assert not r_cap2.allowed and has(r_cap2, "same_game_concentration_cap_exceeded"), r_cap2.reasons


def test_four_legs_same_game_rejected_when_cap_explicit():
    legs = [
        leg("KXNBAAST-26DEC23LALBOS-LALJA1-10", ask=0.91, mp=0.93),
        leg("KXNBAREB-26DEC23LALBOS-BOSBB2-12", side="yes"),
        leg("KXNBAPTS-26DEC23LALBOS-LALCC3-40", ask=0.93, mp=0.94),
        leg("KXNBA3PT-26DEC23LALBOS-BOSDD4-4", side="yes"),
    ]
    r = g.validate_pregame_ticket(good_ticket(legs=legs), max_legs_per_game=3)
    assert not r.allowed and has(r, "too_many_legs_per_game")


def test_three_legs_same_game_ok():
    # BP-67 / Blaine Rule 7: 3 legs from one game allowed by default (warning only); explicit cap=2 fails closed.
    legs = [
        leg("KXNBAAST-26DEC23LALBOS-LALJA1-10", ask=0.91, mp=0.93),
        leg("KXNBAREB-26DEC23LALBOS-BOSBB2-12", side="yes"),
        leg("KXNBAPTS-26DEC23LALBOS-LALCC3-40", ask=0.93, mp=0.94),
        leg("KXNBA3PT-26DEC23GSWPHX-GSWDD4-4", side="yes"),
    ]
    r = g.validate_pregame_ticket(good_ticket(legs=legs))
    assert r.allowed, r.reasons
    assert any("3 legs from game 26DEC23LALBOS" in w for w in r.warnings), r.warnings
    r_cap2 = g.validate_pregame_ticket(good_ticket(legs=legs), max_legs_per_game=2)
    assert not r_cap2.allowed and has(r_cap2, "same_game_concentration_cap_exceeded"), r_cap2.reasons
    r_cap3 = g.validate_pregame_ticket(good_ticket(legs=legs), max_legs_per_game=3)
    assert r_cap3.allowed, r_cap3.reasons


def test_per_game_cap_default_off():
    # BP-67 / Blaine Rule 7: default per-game cap is None (off); explicit cap=2 still fails closed.
    legs = [leg(f"KXNBAAST-26DEC23LALBOS-P{i}-10", ask=0.91, mp=0.93) for i in range(5)]
    r = g.validate_pregame_ticket(good_ticket(legs=legs))
    assert r.allowed, r.reasons
    assert any("5 legs from game 26DEC23LALBOS" in w for w in r.warnings), r.warnings
    assert g.DEFAULT_MAX_LEGS_PER_GAME is None
    r_cap2 = g.validate_pregame_ticket(good_ticket(legs=legs), max_legs_per_game=2)
    assert not r_cap2.allowed and has(r_cap2, "same_game_concentration_cap_exceeded"), r_cap2.reasons


def test_wave_overlap_rejected_default():
    prior = [{"ticker": "KXNBAAST-26DEC23LALBOS-LALJA1-10", "side": "no"}]
    r = g.validate_pregame_ticket(good_ticket(), prior_wave_legs=prior)
    assert not r.allowed and has(r, "leg_repeated_across_tickets")


def test_wave_overlap_prior_as_keys_and_bare_tickers():
    r = g.validate_pregame_ticket(good_ticket(), prior_wave_legs=["KXNBAAST-26DEC23LALBOS-LALJA1-10|no"])
    assert not r.allowed and has(r, "leg_repeated_across_tickets")
    r2 = g.validate_pregame_ticket(good_ticket(), prior_wave_legs=["KXNHLPTS-26DEC23NYRTOR-TORAM3-3"])
    assert not r2.allowed and has(r2, "leg_repeated_across_tickets")


def test_wave_overlap_other_side_not_same_leg():
    # BP-87 (Dec 26 2026): the opposite side of the same player+stat on a prior same-slate ticket
    # is now a hard cross-ticket contradiction (was allowed as "not the same leg").
    r = g.validate_pregame_ticket(good_ticket(), prior_wave_legs=["KXNBAAST-26DEC23LALBOS-LALJA1-10|yes"])
    assert not r.allowed and has(r, "cross_ticket_contradiction"), r.reasons


def test_wave_overlap_no_overlap_ok():
    r = g.validate_pregame_ticket(good_ticket(), prior_wave_legs=["KXNBAREB-26DEC23MIACHI-MIAZZ9-12|no"])
    assert r.allowed, r.reasons


def test_duplicate_leg_within_ticket_rejected():
    legs = good_legs()
    legs.append(copy.deepcopy(legs[0]))
    r = g.validate_pregame_ticket(good_ticket(legs=legs))
    assert not r.allowed and has(r, "duplicate_leg_within_ticket")


# ------------------------------------------------------------ live

def live_legs(n):
    return [leg(f"KXNBAPTS-26DEC23G{i:02d}H{i:02d}-P{i}-40", ask=0.93, mp=0.94, is_live=True) for i in range(n)]


def test_live_over_10_legs_without_fill_rejected():
    r = g.validate_pregame_ticket(good_ticket(legs=live_legs(12), live=True))
    assert not r.allowed and has(r, "live_combo_over_10_legs")


def test_live_over_10_legs_low_fill_is_best_available_not_refused():
    # GB-214: fill at the best available RFQ quote; there is no fill/fair floor any more.
    # The live >10-leg rule still needs a recorded fill ratio (see the no-fill test above).
    r = g.validate_pregame_ticket(good_ticket(legs=live_legs(12), live=True, fill_to_fair=0.60))
    assert r.allowed, r.reasons
    assert not has(r, "fill_to_fair_below_floor")


def test_live_over_10_legs_fill_075_ok_pregame_stage():
    r = g.validate_pregame_ticket(good_ticket(legs=live_legs(12), live=True, fill_to_fair=0.80))
    assert r.allowed, r.reasons


def test_live_10_legs_ok():
    r = g.validate_pregame_ticket(good_ticket(legs=live_legs(10), live=True))
    assert r.allowed, r.reasons


def test_pregame_over_10_legs_not_live_capped():
    legs = [leg(f"KXNBAPTS-26DEC23G{i:02d}H{i:02d}-P{i}-40", ask=0.93, mp=0.94) for i in range(14)]
    r = g.validate_pregame_ticket(good_ticket(legs=legs))
    assert r.allowed, r.reasons


# ------------------------------------------------------------ RFQ

def rfq_setup(ftf, cal_joint=None):
    legs = good_legs()
    posted = 1.0 / math.prod(l["side_ask"] for l in legs)
    all_in = 0.98
    filled = ftf * posted
    contracts = filled * all_in
    q = {"yes_price": all_in / contracts, "contracts": contracts, "all_in": all_in}
    return legs, posted, q, cal_joint


def test_rfq_fill_to_fair_pass():
    legs, posted, q, _ = rfq_setup(0.90)
    r = g.validate_rfq_quote(q, legs=legs, posted_mult=posted)
    assert r.allowed, r.reasons
    assert r.metrics["fill_to_fair"] == pytest.approx(0.90)
    assert r.metrics["cal_ev"] is not None and r.metrics["ask_ev"] is not None


def test_rfq_low_fill_refused_only_when_cal_joint_not_above_price_paid():
    # Current rule: the calibrated joint probability must exceed the price paid; a below-fair
    # fill is otherwise accepted (best available RFQ). 0.80 fill/fair here pays 0.749 per $1
    # of payout against a 0.678 calibrated joint -> refused, with no fill/fair floor reason.
    legs, posted, q, _ = rfq_setup(0.80)
    r = g.validate_rfq_quote(q, legs=legs, posted_mult=posted)
    assert not r.allowed and has(r, "cal_joint_not_above_price_paid")
    assert not has(r, "fill_to_fair_below_floor")
    # both EVs still reported on refusal
    assert r.metrics["cal_ev"] is not None and r.metrics["ask_ev"] is not None


def test_rfq_low_fill_accepted_when_cal_joint_above_price_paid():
    legs, posted, q, _ = rfq_setup(0.80)
    filled = 0.80 * posted
    r = g.validate_rfq_quote(q, legs=legs, posted_mult=posted, cal_joint=1.10 / filled)
    assert r.allowed, r.reasons


def test_rfq_posted_mult_derived_from_asks():
    legs, posted, q, _ = rfq_setup(0.90)
    r = g.validate_rfq_quote(q, legs=legs)
    assert r.metrics["posted_mult"] == pytest.approx(posted)
    assert r.allowed, r.reasons


def test_rfq_cal_joint_not_above_price_paid_rejected():
    legs, posted, q, _ = rfq_setup(0.95)
    filled = 0.95 * posted
    r = g.validate_rfq_quote(q, legs=legs, posted_mult=posted, cal_joint=0.5 / filled)
    assert not r.allowed and has(r, "cal_joint_not_above_price_paid")


def test_rfq_missing_cal_joint_rejected():
    legs, posted, q, _ = rfq_setup(0.95)
    for l in legs:
        l["model_p"] = None
    r = g.validate_rfq_quote(q, legs=legs, posted_mult=posted)
    assert not r.allowed and has(r, "missing_cal_joint")


def test_rfq_no_upper_multiple_cap():
    # filled multiplier far above the target: must NOT be refused
    legs, posted, q, _ = rfq_setup(0.99)
    r = g.validate_rfq_quote(q, legs=legs, posted_mult=posted, target_multiple=1.5)
    assert r.allowed, r.reasons
    assert r.metrics["filled_mult"] > 1.5


def test_rfq_below_target_warns_not_refuses():
    legs, posted, q, _ = rfq_setup(0.90)
    r = g.validate_rfq_quote(q, legs=legs, posted_mult=posted, target_multiple=1e6)
    assert r.allowed, r.reasons
    assert any("below target" in w for w in r.warnings)


def test_rfq_live_over_10_low_fill_refused_by_cal_joint_rule():
    legs, posted, q, _ = rfq_setup(0.70)
    r = g.validate_rfq_quote(q, legs=legs, posted_mult=posted, live=True, n_legs=12)
    assert not r.allowed
    assert has(r, "cal_joint_not_above_price_paid")
    assert not has(r, "fill_to_fair_below_floor")


def test_rfq_missing_fields_rejected():
    r = g.validate_rfq_quote({}, legs=good_legs())
    assert not r.allowed and has(r, "missing_yes_price") and has(r, "missing_contracts")


# ------------------------------------------------------------ receipt schema

def good_receipt(**kw):
    legs = good_legs()
    for l in legs:
        l["event_ticker"] = l["ticker"].rsplit("-", 2)[0]
    rec = {
        "event": "combo_fill", "ticket_id": "D23_X_50", "slate_date": "2026-12-23",
        "model_floor": 0.80, "target_multiple": 50, "tags": ["pregame"],
        "cal_joint": 0.02, "posted_mult": 55.0, "fill_to_fair": 0.91,
        "chosen_quote": {"created_ts": "2026-12-23T20:00:00Z", "no_contracts_fp": "50.0"},
        "fills": [{"created_time": "2026-12-23T20:00:01Z"}],
        "order": {"initial_count_fp": "50.0"},
        "legs": legs, "allin": 0.98, "balance_after": 4.0,
        # BP-63: combo_fill receipts must carry positive stake, all_in, contracts.
        "stake": 0.98, "all_in": 0.98, "contracts": 50.0,
    }
    rec.update(kw)
    return rec


def test_good_receipt_passes():
    r = g.validate_receipt_schema(good_receipt())
    assert r.allowed, r.reasons


@pytest.mark.parametrize("f", list(g.REQUIRED_TOP_FIELDS))
def test_receipt_missing_top_field(f):
    rec = good_receipt()
    rec[f] = None
    r = g.validate_receipt_schema(rec)
    assert not r.allowed and has(r, f"missing_top_field:{f}")


def test_receipt_chosen_quote_subfields():
    r = g.validate_receipt_schema(good_receipt(chosen_quote={"no_contracts_fp": "1"}))
    assert has(r, "chosen_quote_field:created_ts")
    r = g.validate_receipt_schema(good_receipt(chosen_quote={"created_ts": "x"}))
    assert has(r, "chosen_quote_field:no_contracts_fp")


def test_receipt_fill_created_time_required():
    r = g.validate_receipt_schema(good_receipt(fills=[{"created_time": "x"}, {"trade_id": "y"}]))
    assert not r.allowed and has(r, "fills[1].created_time")
    r = g.validate_receipt_schema(good_receipt(fills=[]))
    assert has(r, "fills_empty")


def test_receipt_order_initial_count_required():
    r = g.validate_receipt_schema(good_receipt(order={"order_id": "x"}))
    assert not r.allowed and has(r, "order_field:initial_count_fp")


@pytest.mark.parametrize("f", list(g.REQUIRED_LEG_FIELDS))
def test_receipt_missing_leg_field(f):
    rec = good_receipt()
    rec["legs"][1][f] = None
    r = g.validate_receipt_schema(rec)
    assert not r.allowed and has(r, f"missing_leg_field:{f}")


def test_receipt_leg_needs_game_key_or_event_ticker():
    rec = good_receipt()
    rec["legs"][0].pop("event_ticker")
    r = g.validate_receipt_schema(rec)
    assert not r.allowed and has(r, "game_key_or_event_ticker")
    rec["legs"][0]["game_key"] = "26DEC23LALBOS"
    assert g.validate_receipt_schema(rec).allowed


def test_receipt_tags_must_be_list():
    r = g.validate_receipt_schema(good_receipt(tags="pregame"))
    assert not r.allowed and has(r, "tags_must_be_list")


def test_receipt_target_mismatch_flagged():
    r = g.validate_receipt_schema(good_receipt(ticket_id="D22_TODAY_1000", target_multiple=85.0))
    assert not r.allowed and has(r, "target_multiple_mismatch")
    r = g.validate_receipt_schema(good_receipt(ticket_id="D22_TODAY_500", target_multiple=198.9))
    assert not r.allowed and has(r, "target_multiple_mismatch")


def test_receipt_target_consistent_ok():
    r = g.validate_receipt_schema(good_receipt(ticket_id="D21_P87_500A", target_multiple=500,
                                               contracts=490.0))
    assert r.allowed, r.reasons


def test_receipt_ncaab_allowed_and_womens_flagged():
    rec = good_receipt()
    rec["legs"].append(leg("KXNCAAMBGAME-26DEC23DUKEUNC-DUKE", event_ticker="KXNCAAMBGAME-26DEC23DUKEUNC"))
    r = g.validate_receipt_schema(rec)
    assert not has(r, "ncaab_legs_in_receipt")
    assert r.metrics["ncaab_legs"] == 1
    rec["legs"].append(leg("KXNCAAWBGAME-26DEC23UCONNSC-UCONN", event_ticker="KXNCAAWBGAME-26DEC23UCONNSC"))
    r = g.validate_receipt_schema(rec)
    assert not r.allowed and has(r, "ncaawb_excluded_in_receipt")


def test_receipt_stake_above_scheduled_cap_flagged():
    r = g.validate_receipt_schema(good_receipt(allin=CURRENT_STAKE + 0.49, balance_after=20.0))
    assert not r.allowed and has(r, "receipt_stake_above_1")
    r = g.validate_receipt_schema(good_receipt(allin=CURRENT_STAKE + 0.49, balance_after=20.0,
                                               blaine_request_id="t1234u"))
    assert r.allowed, r.reasons
    ok = g.validate_receipt_schema(good_receipt(allin=CURRENT_STAKE, balance_after=20.0))
    assert not has(ok, "receipt_stake_above_1"), ok.reasons


def test_receipt_cash_after_below_floor_flagged():
    r = g.validate_receipt_schema(good_receipt(balance_after=0.20))
    assert not r.allowed and has(r, "receipt_cash_after_below_floor")


# ------------------------------------------------------------ validate_all

def test_validate_all_passes():
    legs, posted, q, _ = rfq_setup(0.92)
    t = good_ticket(posted_mult=posted)
    r = g.validate_all(t, quote=q, receipt=good_receipt())
    assert r.allowed, r.reasons
    assert "pregame" in r.metrics and "rfq" in r.metrics and "receipt" in r.metrics
    assert r.metrics["rfq"]["metrics"]["cal_ev"] is not None


def test_validate_all_collects_failures_from_every_stage():
    legs, posted, q, _ = rfq_setup(0.50)
    t = good_ticket(posted_mult=posted, stake=CURRENT_STAKE + 0.4, cash_before=20.0)
    r = g.validate_all(t, quote=q, receipt=good_receipt(model_floor=None))
    assert not r.allowed
    assert has(r, "stake_above_cap") and has(r, "cal_joint_not_above_price_paid")
    assert has(r, "missing_top_field:model_floor")


def test_assert_allowed_raises():
    r = g.validate_pregame_ticket(good_ticket(stake=CURRENT_STAKE + 1.0, cash_before=20))
    with pytest.raises(g.PreplacementGateRefusal):
        g.assert_allowed(r)


def test_module_has_no_network_imports():
    import inspect
    src = inspect.getsource(g)
    for bad in ("import requests", "urllib", "http.client", "import kq", "socket"):
        assert bad not in src


# ------------------------------------------- lock-leg repeats (Dec 22 order)

LOCK_KEY = "KXNBAAST-26DEC23LALBOS-LALJA1-10|no"
LOCK_KEY_YES = "KXNBAREB-26DEC23GSWPHX-GSWBB2-12|yes"  # BP-87


def test_repeated_regular_leg_still_rejected():
    legs = good_legs()
    legs[0]["model_p"] = 0.90
    r = g.validate_pregame_ticket(good_ticket(legs=legs), prior_wave_legs=[LOCK_KEY])
    assert not r.allowed and has(r, "leg_repeated_across_tickets")


def test_repeated_lock_leg_by_model_p_allowed():
    # BP-87: NO legs are capped at 1 ticket per slate, so the lock-repeat allowance is exercised on a YES leg.
    legs = good_legs()
    legs[1]["model_p"] = 0.96
    r = g.validate_pregame_ticket(good_ticket(legs=legs), prior_wave_legs=[LOCK_KEY_YES])
    assert r.allowed, r.reasons
    assert r.metrics["lock_leg_repeats_allowed"] == [LOCK_KEY_YES]


def test_repeated_lock_leg_by_is_lock_flag_allowed():
    # BP-87: NO legs are capped at 1 ticket per slate, so the lock-repeat allowance is exercised on a YES leg.
    legs = good_legs()
    legs[1]["model_p"] = 0.93
    legs[1]["is_lock"] = True
    r = g.validate_pregame_ticket(good_ticket(legs=legs), prior_wave_legs=[LOCK_KEY_YES])
    assert r.allowed, r.reasons


def test_lock_floor_configurable():
    # BP-87: NO legs are capped at 1 ticket per slate, so the lock-repeat allowance is exercised on a YES leg.
    legs = good_legs()
    legs[1]["model_p"] = 0.93
    r = g.validate_pregame_ticket(good_ticket(legs=legs), prior_wave_legs=[LOCK_KEY_YES])
    assert not r.allowed
    r2 = g.validate_pregame_ticket(good_ticket(legs=legs), prior_wave_legs=[LOCK_KEY_YES], lock_floor=0.92)
    assert r2.allowed, r2.reasons


def test_lock_repeat_never_for_ask_only_or_missing_model():
    legs = good_legs()
    legs[0]["model_p"] = 0.97
    legs[0]["market_fallback"] = True
    legs[0]["is_lock"] = True
    r = g.validate_pregame_ticket(good_ticket(legs=legs), prior_wave_legs=[LOCK_KEY])
    assert not r.allowed and has(r, "market_fallback_or_ask_only")
    assert not has(r, "lock leg repeated")
    legs2 = good_legs()
    legs2[0]["model_p"] = None
    legs2[0]["is_lock"] = True
    legs2[0]["cal_p"] = 0.97
    r2 = g.validate_pregame_ticket(good_ticket(legs=legs2), prior_wave_legs=[LOCK_KEY])
    assert not r2.allowed and has(r2, "missing_model_p")


def test_lock_repeats_can_be_disabled():
    legs = good_legs()
    legs[0]["model_p"] = 0.97
    r = g.validate_pregame_ticket(good_ticket(legs=legs), prior_wave_legs=[LOCK_KEY],
                                  allow_lock_leg_repeats=False)
    assert not r.allowed and has(r, "leg_repeated_across_tickets")


def test_exact_duplicate_ticket_rejected_even_if_all_locks():
    legs = [dict(l, model_p=0.97) for l in good_legs()]
    prior_keys = [f"{l['ticker']}|{l['side']}" for l in legs]
    prior_tickets = [{"ticket_id": "D23_PREV", "legs": [dict(l) for l in reversed(legs)]}]
    r = g.validate_pregame_ticket(good_ticket(legs=legs), prior_wave_legs=prior_keys,
                                  prior_wave_tickets=prior_tickets)
    assert not r.allowed and has(r, "exact_duplicate_ticket")


def test_non_duplicate_prior_ticket_ok_with_locks():
    # BP-87: NO legs are capped at 1 ticket per slate, so the lock-repeat allowance is exercised on a YES leg.
    legs = [dict(l, model_p=0.97) for l in good_legs()]  # legs[1] is a YES leg
    prior = [{"ticket_id": "D23_PREV", "legs": legs[1:2] + [leg("KXNBAPTS-26DEC23MIACHI-X-20", mp=0.97)]}]
    r = g.validate_pregame_ticket(good_ticket(legs=legs),
                                  prior_wave_legs=[f"{l['ticker']}|yes" for l in legs[1:2]],
                                  prior_wave_tickets=prior)
    assert r.allowed, r.reasons


def test_require_cash_false_warns_instead_of_failing():
    t = good_ticket()
    del t["cash_before"]
    r = g.validate_pregame_ticket(t, require_cash=False)
    assert r.allowed, r.reasons
    assert any("cash_after unknown" in w for w in r.warnings)


# ------------------------------------ place_combo default wiring (BP-52)

from datetime import datetime as _dt, timedelta as _td, timezone as _tz

from scripts.place_combo import place_combo as _place_combo

_W1 = {"leg_prob": {"nba|prop": {"w": 1.0, "model_cap": 1.0}, "ncaab|prop": {"w": 1.0, "model_cap": 1.0}}}
_NOW = _dt(2026, 12, 23, 18, 0, tzinfo=_tz.utc)


class _Mock:
    def __init__(self, responses=None):
        self.calls = []
        self.responses = list(responses or [])

    def req(self, method, path, body=None):
        self.calls.append((method, path, body))
        return self.responses.pop(0) if self.responses else (200, {})


def _pc_leg(i, p=0.95, ask=0.80, ticker=None, **kw):
    d = {
        "ticker": ticker or f"KXNBAPTS-26DEC23G{i}H{i}-P{i}-10",
        "event": (ticker or f"KXNBAPTS-26DEC23G{i}H{i}-P{i}-10").rsplit("-", 2)[0],
        "side": "yes", "sport": "nba", "market": "PROP:player_points",
        "model_p": p, "ask": ask, "side_ask": ask, "model_floor": 0.80,
    }
    d.update(kw)
    return d


def _pc_prot_legs():
    # *PROT is mandatory for YES player props (prebet audit BLOCK otherwise); use protected
    # tickers where a test needs the ticket to reach the stake / RFQ price checks.
    return [_pc_leg(i, ticker=f"KXNBAPTSPROT-26DEC23G{i}H{i}-P{i}-10", protected=True) for i in (1, 2)]


def _pc_quote(yes=0.64, contracts=8.0, rfq="rfq-ours"):
    return {"id": "q1", "rfq_id": rfq, "status": "open", "creator_id": "maker",
            "no_bid_dollars": 1.0 - yes,
            "no_contracts_fp": contracts,
            "created_ts": (_NOW - _td(seconds=5)).strftime("%Y-%m-%dT%H:%M:%SZ")}


def _pc(legs, tmp_path, **kw):
    base = dict(ticket_id="D23_BP52_2", placer="tests", our_rfq_id="rfq-ours",
                quote=_pc_quote(), now=_NOW, alt_ladder_params=_W1,
                ledger_path=tmp_path / "ref.jsonl", cash_before=20.0)
    base.update(kw)
    return _place_combo(legs, **base)


def test_place_combo_clean_calibrated_ticket_passes_dry_run(tmp_path):
    r = _pc([_pc_leg(1), _pc_leg(2)], tmp_path)
    assert r.allowed is True, r.reasons
    assert r.decision == "dry_run_accept"
    assert "preplacement_gate: pregame ticket passed" in r.notes
    assert any(n.startswith("preplacement_gate rfq:") and "cal_ev=" in n and "ask_ev=" in n for n in r.notes)


def test_place_combo_refuses_missing_model_p_by_default(tmp_path):
    legs = [_pc_leg(1), _pc_leg(2)]
    legs[0]["model_p"] = None
    r = _pc(legs, tmp_path)
    assert r.allowed is False
    assert any("missing_model_p" in x or x.startswith("validator:") for x in r.reasons)


def test_place_combo_refuses_market_fallback_leg(tmp_path):
    legs = [_pc_leg(1), _pc_leg(2, market_fallback=True)]
    r = _pc(legs, tmp_path)
    assert r.allowed is False
    assert any(x.startswith("preplacement_gate:") and "market_fallback" in x for x in r.reasons)


MULTI_GAME_FOUR = None


def test_place_combo_does_not_exclude_ncaab_leg_by_default(tmp_path):
    legs = [_pc_leg(1), _pc_leg(2, ticker="KXNCAAMBGAME-26DEC23DUKEUNC-DUKE", sport="ncaab")]
    r = _pc(legs, tmp_path, client=_Mock())
    assert not any("ncaab_banned" in x.lower() or "EXCLUDED_SERIES" in x for x in r.reasons), r.reasons

    # An explicit exclusion still refuses the ticket before any API call.
    client = _Mock()
    r = _pc(legs, tmp_path, client=client, excluded_series_prefixes=("KXNCAAMB",))
    assert r.allowed is False
    assert "validator:EXCLUDED_SERIES[1]" in r.reasons, r.reasons
    assert client.calls == []


def test_place_combo_refuses_ncaawb_leg_by_default(tmp_path):
    legs = [_pc_leg(1), _pc_leg(2, ticker="KXNCAAWBGAME-26DEC23UCONNSC-UCONN")]
    r = _pc(legs, tmp_path)
    assert r.allowed is False
    assert any(x.startswith("preplacement_gate:") and "ncaawb_excluded" in x for x in r.reasons)


def test_place_combo_refuses_stake_above_scheduled_cap_without_request_id(tmp_path):
    r = _pc([_pc_leg(1), _pc_leg(2)], tmp_path, stake=CURRENT_STAKE + 0.45, cash_before=20.0)
    assert r.allowed is False
    assert any("stake_above_cap" in x for x in r.reasons)


def test_place_combo_stake_above_cap_needs_request_id_even_with_higher_cap(tmp_path):
    r = _pc([_pc_leg(1), _pc_leg(2)], tmp_path, stake=CURRENT_STAKE + 0.45, cash_before=20.0,
            max_stake=CURRENT_STAKE + 0.5)
    assert r.allowed is False
    assert any("blaine_request_id" in x for x in r.reasons)
    ok = _pc(_pc_prot_legs(), tmp_path, stake=CURRENT_STAKE + 0.45, cash_before=20.0,
             max_stake=CURRENT_STAKE + 0.5, blaine_request_id="t9999u")
    assert ok.allowed is True, ok.reasons


def test_place_combo_refuses_target_cost_above_scheduled_cap(tmp_path):
    r = _pc([_pc_leg(1), _pc_leg(2)], tmp_path,
            target_cost_centi_cents=int((CURRENT_STAKE + 0.5) * 10000), cash_before=20.0)
    assert r.allowed is False and any("stake_above_cap" in x for x in r.reasons)


def test_place_combo_refuses_cash_floor_breach(tmp_path):
    r = _pc([_pc_leg(1), _pc_leg(2)], tmp_path, cash_before=1.50)
    assert r.allowed is False and any("cash_after_below_floor" in x for x in r.reasons)


def test_place_combo_refuses_low_fill_quote_when_cal_joint_not_above_price(tmp_path):
    # 70% of posted: the price paid per $1 of payout exceeds the calibrated joint probability,
    # so the current cal-joint-above-price rule refuses it (no separate fill/fair floor).
    posted = 1 / 0.64
    yes = 1 / (0.70 * posted)
    r = _pc(_pc_prot_legs(), tmp_path, quote=_pc_quote(yes=yes, contracts=3.0))
    assert r.allowed is False
    assert any("cal_joint_not_above_price_paid" in x for x in r.reasons), r.reasons


def test_place_combo_live_refusal_makes_no_client_calls(tmp_path):
    legs = [_pc_leg(1), _pc_leg(2, market_fallback=True)]
    client = _Mock()
    r = _pc(legs, tmp_path, client=client, live=True, dry_run=False)
    assert r.allowed is False and r.placed is False
    assert client.calls == []


def test_place_combo_refuses_bad_receipt_before_live_accept(tmp_path):
    legs = [_pc_leg(1, team="G1", tip="2026-12-23T20:00:00Z"), _pc_leg(2, team="G2", tip="2026-12-23T20:00:00Z")]
    client = _Mock(responses=[(200, {"market_ticker": "KXMVE-T"}), (201, {"id": "rfq-ours"}), (200, {})])
    out = tmp_path / "combos.jsonl"
    r = _pc(legs, tmp_path, client=client, live=True, dry_run=False,
            forecast_out={}, fresh_out=[], forecast_fetched_at="2026-12-23T19:00:00Z",
            combo_row={"id": "LIVE", "mve": "KXMVE-T"}, combos_path=out)
    assert r.placed is False
    assert any(x.startswith("preplacement_gate:receipt:") for x in r.reasons), (r.reasons, r.notes)
    assert "PUT" not in [m for m, _, _ in client.calls]
    assert not out.exists()


def test_place_combo_wave_overlap_and_lock_repeat(tmp_path):
    legs = [_pc_leg(1, p=0.90), _pc_leg(2, p=0.90)]  # below the 0.95 lock floor
    prior = [f"{legs[0]['ticker']}|yes"]
    r = _pc(legs, tmp_path, prior_wave_legs=prior)
    assert r.allowed is False and any("leg_repeated_across_tickets" in x for x in r.reasons)
    legs_lock = [_pc_leg(1, p=0.97), _pc_leg(2, p=0.90)]
    ok = _pc(legs_lock, tmp_path, prior_wave_legs=prior)
    assert ok.allowed is True, ok.reasons


def test_place_combo_no_default_per_game_cap(tmp_path):
    # BP-67 / Blaine Rule 7: place_combo has NO default per-game cap (warning-only note);
    # an explicit max_legs_per_game=2 still fails closed.
    legs = [_pc_leg(i, ticker=f"KXNBAPTS-26DEC23LALBOS-P{i}-10") for i in range(5)]
    r = _pc(legs, tmp_path, quote=_pc_quote(yes=0.80 ** 5 * 1.02, contracts=3.0))
    assert r.allowed, r.reasons
    assert not any("same_game_concentration_cap_exceeded" in x for x in r.reasons), r.reasons
    assert any("preplacement_gate warn:" in n and "5 legs from game 26DEC23LALBOS" in n for n in r.notes), r.notes
    r_cap2 = _pc(legs, tmp_path, quote=_pc_quote(yes=0.80 ** 5 * 1.02, contracts=3.0), max_legs_per_game=2)
    assert not r_cap2.allowed and any("same_game_concentration_cap_exceeded" in x for x in r_cap2.reasons), r_cap2.reasons


# ------------------------------------- NHL correlated YES stack block (BP-53)

NHL_STACK = "unmodeled_nhl_team_player_yes_stack"
NSH_GAME = "26DEC22WPGNSH"


def nhl_yes(ticker, **kw):
    # CoS-086: ask 0.80 keeps these NHL YES legs below the per-leg 85% OOS scope so the
    # BP-53 stack rule itself is what these tests exercise.
    return leg(ticker, side="yes", ask=0.80, mp=0.90, **kw)


def nsh_wipeout_legs(**player_kw):
    return [
        nhl_yes(f"KXNHLGAME-{NSH_GAME}-NSH"),
        nhl_yes(f"KXNHLPTS-{NSH_GAME}-NSHPFORSBERG9-1", **player_kw),
        nhl_yes(f"KXNHLPTS-{NSH_GAME}-NSHRJOSI59-1", **player_kw),
        nhl_yes(f"KXNHLGOAL-{NSH_GAME}-NSHSTAMKOS91-1", **player_kw),
    ]


def test_nhl_nsh_four_leg_wipeout_rejected():
    r = g.validate_pregame_ticket(good_ticket(legs=nsh_wipeout_legs()))
    assert not r.allowed and has(r, NHL_STACK), r.reasons
    assert len(r.metrics["nhl_correlated_yes_stacks"]) == 3
    # BP-67 / Blaine Rule 7: no default per-game cap; NHL correlated stack is still flagged independently
    assert g.DEFAULT_MAX_LEGS_PER_GAME is None


def test_nhl_nsh_wipeout_with_market_ticker_field_rejected():
    legs = []
    for l in nsh_wipeout_legs():
        l["market_ticker"] = l.pop("ticker")
        legs.append(l)
    r = g.validate_pregame_ticket(good_ticket(legs=legs))
    assert not r.allowed and has(r, NHL_STACK), r.reasons


def test_nhl_spread_yes_plus_same_team_player_yes_rejected():
    legs = [
        nhl_yes(f"KXNHLSPREAD-{NSH_GAME}-NSH2"),
        nhl_yes(f"KXNHLPTS-{NSH_GAME}-NSHPFORSBERG9-1"),
    ]
    r = g.validate_pregame_ticket(good_ticket(legs=legs))
    assert not r.allowed and has(r, NHL_STACK), r.reasons


def test_nhl_team_total_yes_plus_same_team_player_yes_rejected():
    legs = [
        nhl_yes(f"KXNHLTEAMTOTAL-{NSH_GAME}-NSH3"),
        nhl_yes(f"KXNHLAST-{NSH_GAME}-NSHRJOSI59-1"),
    ]
    r = g.validate_pregame_ticket(good_ticket(legs=legs))
    assert not r.allowed and has(r, NHL_STACK), r.reasons


@pytest.mark.parametrize("player", ["NSHPFORSBERG9-1", "WPGKYCONNOR81-1"])
def test_nhl_game_total_yes_plus_either_team_player_yes_rejected(player):
    legs = [
        nhl_yes(f"KXNHLTOTAL-{NSH_GAME}-6"),
        nhl_yes(f"KXNHLPTS-{NSH_GAME}-{player}"),
    ]
    r = g.validate_pregame_ticket(good_ticket(legs=legs))
    assert not r.allowed and has(r, NHL_STACK), r.reasons


def test_nhl_game_yes_plus_opposing_team_player_yes_passes():
    legs = [
        nhl_yes(f"KXNHLGAME-{NSH_GAME}-NSH"),
        nhl_yes(f"KXNHLPTS-{NSH_GAME}-WPGKYCONNOR81-1"),
        nhl_yes(f"KXNHLSOG-{NSH_GAME}-WPGSCHEIFELE55-3"),
    ]
    r = g.validate_pregame_ticket(good_ticket(legs=legs), max_legs_per_game=None)
    assert r.allowed, r.reasons
    assert r.metrics["nhl_correlated_yes_stacks"] == []


def test_nhl_game_yes_plus_same_team_player_no_passes():
    legs = [
        nhl_yes(f"KXNHLGAME-{NSH_GAME}-NSH"),
        leg(f"KXNHLPTS-{NSH_GAME}-NSHPFORSBERG9-3", side="no"),
        leg(f"KXNHLPTS-{NSH_GAME}-NSHSTAMKOS91-1", side="no"),
    ]
    r = g.validate_pregame_ticket(good_ticket(legs=legs), max_legs_per_game=None)
    assert r.allowed, r.reasons


def test_nhl_game_no_plus_same_team_player_yes_passes():
    legs = [
        leg(f"KXNHLGAME-{NSH_GAME}-NSH", side="no"),
        nhl_yes(f"KXNHLPTS-{NSH_GAME}-NSHPFORSBERG9-1"),
    ]
    r = g.validate_pregame_ticket(good_ticket(legs=legs))
    assert r.allowed, r.reasons


def test_nhl_total_no_plus_player_yes_passes():
    legs = [
        leg(f"KXNHLTOTAL-{NSH_GAME}-7", side="no"),
        nhl_yes(f"KXNHLPTS-{NSH_GAME}-NSHPFORSBERG9-1"),
    ]
    r = g.validate_pregame_ticket(good_ticket(legs=legs))
    assert r.allowed, r.reasons


def test_nhl_multiple_same_team_player_yes_without_line_yes_passes():
    legs = [
        nhl_yes(f"KXNHLPTS-{NSH_GAME}-NSHPFORSBERG9-1"),
        nhl_yes(f"KXNHLPTS-{NSH_GAME}-NSHRJOSI59-1"),
        nhl_yes(f"KXNHLGOAL-{NSH_GAME}-NSHSTAMKOS91-1"),
        leg(f"KXNHLGAME-{NSH_GAME}-WPG", side="no"),
    ]
    r = g.validate_pregame_ticket(good_ticket(legs=legs), max_legs_per_game=None)
    assert r.allowed, r.reasons


def test_nhl_line_yes_and_player_yes_in_different_games_passes():
    legs = [
        nhl_yes(f"KXNHLGAME-{NSH_GAME}-NSH"),
        nhl_yes("KXNHLPTS-26DEC22LAMIN-LAPKOPITAR11-1"),
    ]
    r = g.validate_pregame_ticket(good_ticket(legs=legs))
    assert r.allowed, r.reasons


def test_nhl_stack_allowed_by_parameter():
    r = g.validate_pregame_ticket(good_ticket(legs=nsh_wipeout_legs()),
                                  allow_correlated_nhl_stack=True, max_legs_per_game=None)
    assert r.allowed, r.reasons
    assert any("allow_correlated_nhl_stack" in w for w in r.warnings)


def test_nhl_stack_allowed_by_ticket_correlation_modeled():
    r = g.validate_pregame_ticket(good_ticket(legs=nsh_wipeout_legs(), correlation_modeled=True), max_legs_per_game=None)
    assert r.allowed, r.reasons


def test_nhl_stack_allowed_by_ticket_joint_correlation_model():
    r = g.validate_pregame_ticket(
        good_ticket(legs=nsh_wipeout_legs(), joint_correlation_model="nhl_joint_copula_v1"), max_legs_per_game=None)
    assert r.allowed, r.reasons


def test_nhl_stack_allowed_when_paired_legs_flag_modeled():
    legs = nsh_wipeout_legs(correlation_modeled=True)
    legs[0]["correlation_modeled"] = True
    r = g.validate_pregame_ticket(good_ticket(legs=legs), max_legs_per_game=None)
    assert r.allowed, r.reasons


def test_nhl_stack_not_allowed_when_only_player_leg_flagged():
    legs = nsh_wipeout_legs(correlation_modeled=True)  # line leg not flagged
    r = g.validate_pregame_ticket(good_ticket(legs=legs))
    assert not r.allowed and has(r, NHL_STACK), r.reasons


def test_nhl_stack_correlation_modeled_false_still_rejected():
    r = g.validate_pregame_ticket(good_ticket(legs=nsh_wipeout_legs(), correlation_modeled=False))
    assert not r.allowed and has(r, NHL_STACK), r.reasons


def test_nba_game_yes_plus_same_team_player_yes_unaffected():
    legs = [
        nhl_yes("KXNBAGAME-26DEC23LALBOS-LAL"),
        nhl_yes("KXNBAPTS-26DEC23LALBOS-LALLJAMES23-20"),
        nhl_yes("KXNBATOTAL-26DEC23LALBOS-220"),
    ]
    r = g.validate_pregame_ticket(good_ticket(legs=legs), max_legs_per_game=None)
    assert r.allowed, r.reasons
    assert not has(r, NHL_STACK)


def test_nhl_la_two_letter_team_code_parsed():
    legs = [
        nhl_yes("KXNHLGAME-26DEC11LASJ-LA"),
        nhl_yes("KXNHLGOAL-26DEC11LASJ-LADDOUGHTY8-1"),
    ]
    r = g.validate_pregame_ticket(good_ticket(legs=legs))
    assert not r.allowed and has(r, NHL_STACK), r.reasons
    ok = g.validate_pregame_ticket(good_ticket(legs=[
        nhl_yes("KXNHLGAME-26DEC11LASJ-LA"),
        nhl_yes("KXNHLGOAL-26DEC11LASJ-SJMCELEBRINI71-1"),
    ]))
    assert ok.allowed, ok.reasons


def test_nhl_explicit_team_field_alias_used_when_ticker_lacks_suffix():
    legs = [
        nhl_yes(f"KXNHLGAME-{NSH_GAME}-NSH"),
        nhl_yes(f"KXNHLPTS-{NSH_GAME}", team="NSH"),
    ]
    r = g.validate_pregame_ticket(good_ticket(legs=legs))
    assert not r.allowed and has(r, NHL_STACK), r.reasons


def test_nhl_stack_blocked_through_validate_all():
    r = g.validate_all(good_ticket(legs=nsh_wipeout_legs()))
    assert not r.allowed and has(r, NHL_STACK), r.reasons


@pytest.fixture(autouse=True)
def _cos101_isolate_legacy_lower_oos(monkeypatch):
    """Legacy tests exercise other placement rules with low-priced synthetic legs.

    CoS-101 lower-band enforcement against the real OOS table is tested in
    tests/test_cos101_oos_tier_and_fill_floor.py. Hard PROT and spread checks remain active.
    """
    from research.live_snipe import preplacement_gate as _pg

    def _record(res, checked, leg, idx, tier, table, **kwargs):
        checked.append({"leg": _pg.leg_ticker(leg), "tier": tier, "found": True})

    monkeypatch.setattr(_pg, "_validate_low_oos_leg", _record)


# BP-89: these legacy placement tests exercise quoting and earlier gates.
# Supply Protected Picks markets so their YES player props meet the mandatory audit.
_BP89_LEGACY_PLACEMENT_TESTS = {
    'test_place_combo_clean_calibrated_ticket_passes_dry_run',
    'test_place_combo_no_default_per_game_cap',
    'test_place_combo_refuses_low_fill_to_fair_quote',
    'test_place_combo_stake_above_one_needs_request_id_even_with_higher_cap',
    'test_place_combo_wave_overlap_and_lock_repeat',
}


@pytest.fixture(autouse=True)
def _bp89_supply_protected_markets(request, monkeypatch):
    if request.node.originalname not in _BP89_LEGACY_PLACEMENT_TESTS:
        return
    from scripts.place_combo import prot_underlying_series
    original = globals()['_place_combo']

    def protected(legs, *args, **kwargs):
        legs = list(legs)
        mapping = dict(kwargs.get("prot_ticker_map") or {})
        for item in legs:
            if not isinstance(item, dict) or str(item.get("side") or "yes").lower() != "yes":
                continue
            ticker = str(item.get("ticker") or item.get("market_ticker") or "")
            series, sep, rest = ticker.partition("-")
            if sep and prot_underlying_series(series + "PROT"):
                mapping.setdefault(ticker, series + "PROT-" + rest)
        if kwargs.get("prior_wave_legs") is not None:
            translated = []
            for prior in kwargs["prior_wave_legs"]:
                if isinstance(prior, str):
                    ticker, sep, side = prior.partition("|")
                    prior = mapping.get(ticker, ticker) + sep + side
                translated.append(prior)
            kwargs["prior_wave_legs"] = translated
        kwargs["prot_ticker_map"] = mapping
        return original(legs, *args, **kwargs)

    monkeypatch.setitem(globals(), '_place_combo', protected)
