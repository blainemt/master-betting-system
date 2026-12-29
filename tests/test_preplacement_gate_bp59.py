"""BP-59 guardrails: KXNBA3PT NO >= 80c hard veto, MODEL_CAP ask-fallback refusal,
strict model_p >= side_ask (override must be explicit and logged)."""
import pytest

from research.live_snipe import preplacement_gate as g


def leg(ticker, side="no", ask=0.88, mp=0.90, **kw):
    d = {"ticker": ticker, "side": side, "side_ask": ask, "model_p": mp}
    d.update(kw)
    return d


def base_legs():
    return [
        leg("KXNBAAST-26DEC24LALBOS-LALJA1-10", ask=0.91, mp=0.93),
        leg("KXNBAREB-26DEC24GSWPHX-GSWBB2-12", side="yes"),
        leg("KXNBAREB-26DEC24NYKSAC-SACC3-10", side="yes", ask=0.86, mp=0.89),
    ]


def ticket(legs):
    return {"ticket_id": "D24_X_50", "legs": legs, "stake": 0.98, "cash_before": 10.0,
            "model_floor": 0.80, "target_multiple": 50}


def has(res, token):
    return any(token in r for r in res.reasons)


def test_baseline_ticket_passes():
    r = g.validate_pregame_ticket(ticket(base_legs()))
    assert r.allowed, r.reasons


# ------------------------------------------------ KXNBA3PT NO >= 80c veto

@pytest.mark.parametrize("kw", [
    {"ask": 0.80},
    {"ask": 0.86},
    {"ask": 0.78, "mid": 0.80},
    {"ask": 0.79, "bid": 0.83},  # mid derived (0.81)
])
def test_kxnba3pt_no_ge_80c_hard_veto(kw):
    ask = kw.pop("ask")
    legs = base_legs() + [leg("KXNBA3PT-26DEC24DENLAL-ORLNVUCEVIC9-3", side="no", ask=ask, mp=0.96, **kw)]
    r = g.validate_pregame_ticket(ticket(legs))
    assert not r.allowed and has(r, "nba3pt_no_ge_80c_hard_veto"), r.reasons


def test_kxnba3pt_no_below_80c_not_vetoed_by_this_rule():
    legs = base_legs() + [leg("KXNBA3PT-26DEC24DENLAL-LALX9-6", side="no", ask=0.75, mp=0.80, mid=0.74)]
    r = g.validate_pregame_ticket(ticket(legs))
    assert not has(r, "nba3pt_no_ge_80c_hard_veto"), r.reasons


def test_kxnba3pt_yes_unaffected():
    legs = base_legs() + [leg("KXNBA3PT-26DEC24DENLAL-DENJMURRAY27-1", side="yes", ask=0.86, mp=0.88, mid=0.85)]
    r = g.validate_pregame_ticket(ticket(legs))
    assert r.allowed, r.reasons
    assert not g.is_nba3pt_no_veto_leg(legs[-1])


def test_kxnba3pt_prot_yes_unaffected():
    legs = base_legs() + [leg("KXNBA3PTPROT-26DEC24GSWLAC-LACDGARLAND10-1", side="yes", ask=0.85, mp=0.86)]
    r = g.validate_pregame_ticket(ticket(legs))
    assert not has(r, "nba3pt_no_ge_80c_hard_veto"), r.reasons


# ------------------------------------------------ MODEL_CAP fallback refusal

def vucevic_like(**kw):
    d = leg("KXNBA3PT-26DEC24CHAORL-ORLNVUCEVIC9-3", side="no", ask=0.86, mp=0.9608,
            cal_p=0.86, is_lock=True)
    d.update(kw)
    return d


def test_model_cap_fallback_signature_refused():
    r = g.validate_pregame_ticket(ticket(base_legs() + [vucevic_like()]))
    assert not r.allowed and has(r, "model_cap_ask_fallback_leg"), r.reasons


@pytest.mark.parametrize("flag", [
    {"cap_fallback": True},
    {"model_cap_fallback": True},
    {"calibration_note": "MODEL_CAP hit: cal_p=ask"},
    {"model_source": "model_cap_fallback"},
])
def test_model_cap_explicit_flags_refused(flag):
    bad = leg("KXNBAPTS-26DEC24DENLAL-DENX1-10", side="yes", ask=0.84, mp=0.90, cal_p=0.88, **flag)
    r = g.validate_pregame_ticket(ticket(base_legs() + [bad]))
    assert not r.allowed and has(r, "model_cap_ask_fallback_leg"), r.reasons


def test_model_cap_fallback_never_lock_and_cannot_repeat():
    bad = vucevic_like()
    assert g.is_model_cap_fallback_leg(bad)
    assert g.is_lock_leg(bad) is False
    r = g.validate_pregame_ticket(ticket(base_legs() + [bad]),
                                  prior_wave_legs=["KXNBA3PT-26DEC24CHAORL-ORLNVUCEVIC9-3|no"])
    assert not r.allowed
    assert has(r, "leg_repeated_across_tickets")


def test_model_cap_fallback_does_not_satisfy_model_beats_ask_even_with_override():
    # model_p 0.9608 >= ask 0.86 numerically, but the cap fallback must still be refused.
    bad = vucevic_like()
    r = g.validate_pregame_ticket(ticket(base_legs() + [bad]), require_model_beats_ask=False)
    assert not r.allowed and has(r, "model_cap_ask_fallback_leg")


def test_live_lock_with_model_p_ge_cap_but_cal_p_not_ask_is_not_fallback():
    # Dec 23 live legs: model_p 0.965 copied to cal_p, ask 0.96 -> not an ask fallback.
    ok = leg("KXNBAPTS-26DEC24DENLAL-DENJMURRAY27-20", side="yes", ask=0.96, mp=0.965,
             cal_p=0.965, is_lock=True)
    assert not g.is_model_cap_fallback_leg(ok)
    assert g.is_lock_leg(ok) is True


# ------------------------------------------------ strict model_p >= side_ask

def test_model_p_below_side_ask_rejected_by_default():
    legs = base_legs()
    legs[0]["side_ask"] = 0.96  # model 0.93
    r = g.validate_pregame_ticket(ticket(legs))
    assert not r.allowed and has(r, "model_p_below_side_ask"), r.reasons
    assert r.metrics["require_model_beats_ask_effective"] is True


def test_model_p_equal_side_ask_passes():
    legs = base_legs()
    legs[0]["side_ask"] = 0.90
    r = g.validate_pregame_ticket(ticket(legs))
    assert r.allowed, r.reasons


def test_override_requires_reason_and_is_logged():
    # CoS-085B Guardrail 2: ZERO exceptions — allow_model_below_side_ask can no longer bypass negative-edge legs.
    legs = base_legs()
    legs[0]["side_ask"] = 0.96
    r = g.validate_pregame_ticket(ticket(legs), allow_model_below_side_ask=True)
    assert not r.allowed and has(r, "negative_edge_leg_model_p_below_ask")
    r2 = g.validate_pregame_ticket(ticket(legs), allow_model_below_side_ask=True,
                                   model_below_side_ask_override_reason="Blaine explicit OK test")
    assert not r2.allowed and has(r2, "negative_edge_leg_model_p_below_ask")
    assert r2.metrics["require_model_beats_ask_effective"] is True
    assert any("CoS-085B" in w for w in r2.warnings)


def test_validate_all_passes_new_kwargs_through():
    legs = base_legs() + [leg("KXNBA3PT-26DEC24DENLAL-DENZ9-3", side="no", ask=0.84, mp=0.86)]
    r = g.validate_all(ticket(legs))
    assert not r.allowed


# ------------------------------------------------ BP-63 receipt amounts

def _bp63_good_legs():
    from tests.test_preplacement_gate import good_legs as _gl
    return [dict(l) for l in _gl()]


def _bp63_receipt(**kw):
    legs = _bp63_good_legs()
    for l in legs:
        l["event_ticker"] = l["ticker"].rsplit("-", 2)[0]
    rec = {
        "event": "combo_fill", "ticket_id": "D25A_50", "slate_date": "2026-12-25",
        "model_floor": 0.80, "target_multiple": 50, "tags": ["pregame"],
        "cal_joint": 0.02, "posted_mult": 55.0, "fill_to_fair": 0.91,
        "chosen_quote": {"created_ts": "2026-12-25T18:55:41Z", "no_contracts_fp": "107.91"},
        "fills": [{"created_time": "2026-12-25T18:55:47Z"}],
        "order": {"initial_count_fp": "107.91"},
        "legs": legs, "stake": 1.4998, "all_in": 1.4998, "allin": 1.4998,
        "contracts": 107.91, "balance_after": 22.4659, "blaine_request_id": "t2856u",
    }
    rec.update(kw)
    return rec


def test_bp63_complete_receipt_passes():
    r = g.validate_receipt_schema(_bp63_receipt())
    assert r.allowed, r.reasons


@pytest.mark.parametrize("f", ["stake", "all_in", "contracts"])
def test_bp63_receipt_missing_amount_rejected(f):
    rec = _bp63_receipt()
    rec.pop(f)
    r = g.validate_receipt_schema(rec)
    assert not r.allowed and has(r, f"missing_top_field:{f}"), r.reasons
    rec[f] = None
    r = g.validate_receipt_schema(rec)
    assert not r.allowed and has(r, f"missing_top_field:{f}"), r.reasons


@pytest.mark.parametrize("f", ["stake", "all_in", "contracts"])
def test_bp63_receipt_non_positive_amount_rejected(f):
    r = g.validate_receipt_schema(_bp63_receipt(**{f: 0}))
    assert not r.allowed and has(r, f"non_positive_top_field:{f}"), r.reasons


def test_bp63_wave2_shape_without_amounts_rejected():
    # Dec 25 Wave 2 jsonl rows were logged without stake/all_in/contracts.
    rec = _bp63_receipt()
    for f in ("stake", "all_in", "allin", "contracts"):
        rec.pop(f)
    r = g.validate_receipt_schema(rec)
    assert not r.allowed
    for f in ("stake", "all_in", "contracts"):
        assert has(r, f"missing_top_field:{f}"), r.reasons


# ------------------------------------------------ BP-72 target_multiple + post-placement fills

@pytest.mark.parametrize("bad", [None, 0, -5, "abc", True])
def test_bp72_invalid_target_multiple_rejected(bad):
    r = g.validate_receipt_schema(_bp63_receipt(target_multiple=bad))
    assert not r.allowed and has(r, "invalid_target_multiple"), r.reasons


def test_bp72_positive_target_multiple_still_passes():
    r = g.validate_receipt_schema(_bp63_receipt(target_multiple=50.2944))
    assert r.allowed, r.reasons


def test_bp72_leg_count_label_with_fair_basis_not_mismatch():
    # D25W4_45 is a 45-LEG request; fair payout multiple 193.66x is not a mismatch.
    rec = _bp63_receipt(ticket_id="D25W4_45", target_multiple=193.6585, leg_count=45,
                        target_multiple_basis="fair_payout_multiple")
    r = g.validate_receipt_schema(rec)
    assert "target_multiple_mismatch" not in " ".join(r.reasons), r.reasons
    # Without the leg-count basis the mismatch check still applies.
    rec2 = _bp63_receipt(ticket_id="D25W4_45", target_multiple=193.6585)
    r2 = g.validate_receipt_schema(rec2)
    assert has(r2, "target_multiple_mismatch"), r2.reasons


def _bp72_fill(order_id, count, ticker="KXMVECROSSCATEGORY-X-NSWF33GF5"):
    return {"order_id": order_id, "count_fp": str(count), "market_ticker": ticker,
            "created_time": "2026-12-26T00:50:13Z"}


def test_bp72_post_placement_single_order_passes():
    r = g.verify_post_placement_fills([_bp72_fill("bot", 542.02)], expected_order_id="bot",
                                      expected_contracts=542.02)
    assert r.allowed, r.reasons


def test_bp72_post_placement_extra_concurrent_fills_detected():
    fills = [_bp72_fill("other1", 647.88), _bp72_fill("bot", 542.02), _bp72_fill("other2", 676.47)]
    r = g.verify_post_placement_fills(fills, expected_order_id="bot")
    assert not r.allowed and has(r, "extra_fills_detected"), r.reasons
    assert r.metrics["extra_fill_count"] == 2


def test_bp72_post_placement_contract_overage_detected():
    fills = [_bp72_fill("bot", 542.02), _bp72_fill("bot", 100.0)]
    r = g.verify_post_placement_fills(fills, expected_order_id="bot", expected_contracts=542.02)
    assert not r.allowed and has(r, "extra_fills_detected"), r.reasons


def test_bp72_post_placement_multiple_orders_without_expected_detected():
    r = g.verify_post_placement_fills([_bp72_fill("a", 10), _bp72_fill("b", 10)])
    assert not r.allowed and has(r, "extra_fills_detected"), r.reasons
