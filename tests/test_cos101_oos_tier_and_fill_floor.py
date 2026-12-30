"""CoS-101: sub-0.85 OOS coverage, alt-ladder provenance, 60% fill/fair and 1.05 EV."""
import copy
import json
import math

import pytest

from engine import alt_ladder
from research.live_snipe import preplacement_gate as g
from scripts import place_combo as pc
import test_place_combo as tp


def leg(ask=0.82, *, side="no", sport="nba", series=None, i=1, **extra):
    series = series or ("KXNBAREB" if sport == "nba" else "KXNFLRECYDS")
    ticker = f"{series}-26DEC26G{i}H{i}-P{i}-10"
    d = {
        "ticker": ticker, "market_ticker": ticker, "series": series,
        "event": f"{series}-26DEC26G{i}H{i}", "event_ticker": f"{series}-26DEC26G{i}H{i}",
        "game": f"G{i}H{i}", "side": side, "sport": sport, "market": "PROP:player_rebounds",
        "side_ask": ask, "ask": ask, "side_bid": round(ask - 0.01, 4),
        "model_p": min(0.94, ask + 0.04), "model_floor": 0.80, "has_model": True,
        "team": f"T{i}", "tip": tp.TIP,
    }
    d.update(extra)
    return d


def has(result, token):
    reasons = result.reasons if hasattr(result, "reasons") else result
    return any(token in str(r) for r in reasons)


def oos(legs, floor=0.80, **kw):
    return g.validate_oos_tier_gate({"model_floor": floor, "legs": legs}, legs=legs,
                                     model_floor=floor, **kw)


@pytest.mark.parametrize("ask,tier", [
    (0.84, 0.80), (0.82, 0.80), (0.80, 0.80), (0.799, 0.75),
    (0.75, 0.75), (0.70, 0.70), (0.69, 0.0), (0.85, 0.85), (0.90, 0.90),
])
def test_every_priced_leg_maps_to_an_oos_tier(ask, tier):
    assert g._leg_implied_oos_tier(leg(ask)) == tier


@pytest.mark.parametrize("floor", [0.60, 0.70, 0.75, 0.80, None])
def test_nba_no_080_085_blocked_at_any_floor(floor):
    l = leg(0.82, side="no", model_p=0.83, model_floor=floor if floor is not None else 0.80)
    r = oos([l], floor)
    assert not r.allowed
    assert has(r, "nba|no|0.80-0.85")
    assert has(r, "oos_negative_net_taker_roi")
    assert r.metrics["oos_checked_bins"][0]["k_ft"] == "nba|no|0.80-0.85"


@pytest.mark.parametrize("ask,side", [(0.82, "yes"), (0.77, "yes"), (0.77, "no"), (0.72, "no"), (0.72, "yes")])
def test_other_bad_lower_buckets_blocked(ask, side):
    r = oos([leg(ask, side=side)], 0.80)
    assert not r.allowed
    assert has(r, f"nba|{side}|{g.ask_band_of(ask)}")


def test_lower_leg_without_oos_history_fails_closed():
    r = oos([leg(0.65)], 0.80)
    assert not r.allowed and has(r, "oos_calibration_bin_missing")


def synthetic_table():
    t = copy.deepcopy(g.load_oos_calibration_table())
    good = {
        "n_unique_contracts": 200, "n_dates": 20, "empirical_hit_rate": 0.98,
        "mean_ask": 0.90, "mean_p_cal": 0.92, "cal_error_vs_pcal": 0.0,
        "cal_error_vs_ask": 0.02, "net_taker_roi_ceil": 0.05,
        "wilson_95_lo": 0.95, "cluster_boot_95_lo": 0.95,
        "gate_85_pass": True, "gate_90_pass": True,
    }
    for ds in ("dataset_a_live_combos", "dataset_b_forward_tracker"):
        for group in ("by_sport_side_ask", "by_sport_prot_side_ask", "by_series_side_ask"):
            for k in list(t[ds].get(group, {})):
                band = k.split("|")[-1]
                if band in ("0.70-0.75", "0.75-0.80", "0.80-0.85"):
                    t[ds][group][k] = dict(good)
    return t


def test_verified_positive_lower_bucket_can_pass():
    t = synthetic_table()
    l = leg(0.82)
    assert oos([l], 0.80, oos_calibration_table=t).allowed
    t["dataset_b_forward_tracker"]["by_sport_side_ask"]["nba|no|0.80-0.85"]["net_taker_roi_ceil"] = -0.01
    r = oos([l], 0.80, oos_calibration_table=t)
    assert not r.allowed and has(r, "oos_dataset_b_forward_tracker_disagreement")


def test_legacy_table_cannot_bypass_lower_oos_or_hard_rules():
    legacy = {"bins": [{"sport": "*", "market_type": "*", "p_low": 0.0, "p_high": 1.0,
                        "n_decided": 1000, "empirical_hit_rate": 0.99, "wilson_lcb_95": 0.98}]}
    r = oos([leg(0.82)], 0.80, oos_calibration_table=legacy)
    assert not r.allowed and has(r, "nba|no|0.80-0.85")
    prot = leg(0.90, side="yes", series="KXNBAREBPROT")
    r = oos([prot], 0.70, oos_calibration_table=legacy)
    # BP-85: PROT YES is allowed by default; a legacy table still cannot bypass other rules.
    assert not has(r, "oos_prot_yes_hard_denied"), r.reasons
    wide = leg(0.92, side_bid=0.86)
    r = oos([wide], 0.70, oos_calibration_table=legacy)
    assert not r.allowed and has(r, "oos_spread_exceeds_4c")


@pytest.mark.parametrize("floor", [0.65, 0.70, 0.80, None])
def test_pass179_guardrail3_independent_of_model_floor(floor):
    good = leg(0.92, side="no", side_bid=0.91)
    assert oos([good], 0.80).allowed

    nfl = leg(0.92, side="yes", sport="nfl", series="KXNFLRECYDS", side_bid=0.91)
    r = oos([good, nfl], floor)
    assert not r.allowed and has(r, "nfl|")

    for ask in (0.72, 0.82, 0.86, 0.92):
        prot = leg(ask, side="yes", series="KXNBAREBPROT", i=2)
        r = oos([good, prot], floor)
        assert not has(r, "oos_prot_yes_hard_denied"), (ask, r.reasons)  # BP-85
        if ask >= 0.85 and (floor is None or floor > 0.75):
            assert r.allowed, (ask, floor, r.reasons)
        if floor is not None and floor <= 0.75 and ask >= 0.85:
            assert has(r, "oos_low_floor_banned"), (ask, floor, r.reasons)

    for ask in (0.86, 0.92):
        exact = leg(ask, side="no", side_bid=round(ask - 0.04, 4), i=3)
        r = oos([exact], 0.80)
        assert not has(r, "oos_spread_exceeds_4c"), r.reasons
        wide = leg(ask, side="no", side_bid=round(ask - 0.05, 4), i=3)
        r = oos([wide], floor)
        assert not r.allowed and has(r, "oos_spread_exceeds_4c"), r.reasons


def family_leg(i=1, ask=0.82):
    # BP-87: non-extreme KXNBAREB NO legs are blocked, so placement fixtures use YES.
    l = leg(ask, i=i, side="yes")
    family = round(l["model_p"] * 0.9965, 4)
    l.update(p_cal=family, cal_p=family, model_p_cal=family,
             cal_status="family_table_shrink", alt_ladder_cal_p=family)
    return l


def real_cal(l):
    return alt_ladder.cal_prob(l["model_p"], l["side_ask"], l["sport"],
                               pc.alt_ladder_market(l), alt_ladder.load_params())


def test_enrich_cal_p_replaces_family_value_with_real_alt_ladder(monkeypatch):
    l = family_leg()
    original = dict(l)
    calls = []
    actual = pc.cal_prob

    def spy(*args):
        calls.append(args)
        return actual(*args)

    monkeypatch.setattr(pc, "cal_prob", spy)
    enriched, joint, notes = pc.enrich_cal_p([l])
    assert notes == [] and len(calls) == 1
    expected = real_cal(l)
    assert expected != pytest.approx(l["p_cal"], abs=1e-4)
    e = enriched[0]
    assert e["alt_ladder_cal_p"] == pytest.approx(expected)
    assert e["cal_p"] == pytest.approx(expected)
    assert joint == pytest.approx(expected)
    assert e["alt_ladder_cal_source"] == "alt_ladder.cal_prob"
    assert e["cal_source"] == "family_table_shrink"
    assert e["p_cal"] == original["p_cal"]
    assert l == original
    assert g.validate_calibration_provenance(enriched).allowed


def test_enrich_sets_alt_ladder_source_for_new_calibration():
    e, _, _ = pc.enrich_cal_p([leg(0.91)])
    assert e[0]["cal_source"] == "alt_ladder.cal_prob"


def test_family_value_cannot_be_used_as_stored_alt_ladder_fallback():
    l = family_leg()
    l["cal_p_source"] = "family_table_shrink"
    _, joint, notes = pc.enrich_cal_p([l], params={})
    assert joint is None and notes
    l["cal_p_source"] = "alt_ladder.cal_prob"
    l["alt_ladder_cal_source"] = "family_table_shrink"
    _, joint, notes = pc.enrich_cal_p([l], params={})
    assert joint is None and notes


@pytest.mark.parametrize("gate_on", [True, False])
def test_fake_alt_ladder_refused_before_any_api_call(tmp_path, gate_on):
    legs = [family_leg(1, 0.91), family_leg(2, 0.91)]
    client = tp.MockClient()
    row = tp._full_receipt_row(legs, mve="KXMVE-COS101")
    res = pc.place_combo(
        legs, ticket_id="COS101", placer="test", live=True, dry_run=False, client=client,
        owner_requested=True, best_effort_fill=True, preplacement_gate=gate_on,
        receipt_schema_gate=False, combo_row=row, cash_before=10.0,
        ledger_path=tmp_path / "ref.jsonl", combos_path=tmp_path / "combos.jsonl",
    )
    assert not res.allowed and not res.placed
    assert has(res, "alt_ladder_cal_p_mismatch")
    assert client.calls == []


def test_fake_alt_ladder_refused_by_pregame_rfq_and_receipt():
    legs = [family_leg(1, 0.91), family_leg(2, 0.91)]
    row = tp._full_receipt_row(legs, mve="KXMVE-COS101",
                               cal_joint=math.prod(l["p_cal"] for l in legs))
    pre = g.validate_pregame_ticket(row, require_cash=False)
    assert not pre.allowed and has(pre, "alt_ladder_cal_p_mismatch")
    posted = 1.0 / (0.91 * 0.91)
    q = {"yes_price": 0.91 * 0.91, "contracts": 10.0, "all_in": 10.0 * 0.91 * 0.91}
    rfq = g.validate_rfq_quote(q, legs=legs, cal_joint=row["cal_joint"], posted_mult=posted)
    assert not rfq.allowed and has(rfq, "alt_ladder_cal_p_mismatch")
    rec = g.validate_receipt_schema(row)
    assert not rec.allowed and has(rec, "alt_ladder_cal_p_mismatch")
    assert has(rec, "receipt_cal_joint_not_alt_ladder")
    assert any("receipt_rfq_validation_unverified" in w for w in rec.warnings)


def test_rfq_refuses_inflated_joint_even_with_correct_leg_values():
    legs, _, _ = pc.enrich_cal_p([leg(0.82, i=1), leg(0.82, i=2)])
    posted = 1.0 / (0.82 ** 2)
    q = {"yes_price": 0.82 ** 2, "contracts": 10.0, "all_in": 10.0 * 0.82 ** 2}
    r = g.validate_rfq_quote(q, legs=legs, cal_joint=0.90, posted_mult=posted)
    assert not r.allowed and has(r, "rfq_cal_joint_not_alt_ladder")


def test_post_fill_append_preserves_and_flags_bad_receipt(tmp_path):
    legs = [family_leg(1, 0.91), family_leg(2, 0.91)]
    row = tp._full_receipt_row(legs, mve="KXMVE-COS101",
                               cal_joint=math.prod(l["p_cal"] for l in legs))
    path = tmp_path / "combos.jsonl"
    written = pc.append_combo_row(row, path=path, ledger_path=tmp_path / "ref.jsonl")
    saved = json.loads(path.read_text().splitlines()[-1])
    assert saved == written
    assert saved["receipt_schema_valid"] is False
    assert has(saved["placement_audit_flags"], "alt_ladder_cal_p_mismatch")
    assert "receipt_rfq_validation_unverified" in saved["placement_audit_flags"]


def test_receipt_builder_writes_real_calibration():
    legs = [family_leg(1, 0.91), family_leg(2, 0.91)]
    row = tp._full_receipt_row(legs, mve="KXMVE-COS101",
                               cal_joint=math.prod(l["p_cal"] for l in legs))
    enriched, joint, _ = pc.enrich_cal_p(legs)
    built = pc.build_combo_fill_row(row, legs=enriched, ticket_id="COS101", placer="test")
    assert built["cal_joint"] == pytest.approx(joint)
    assert built["cal_joint_source"] == "alt_ladder.cal_prob"
    for l in built["legs"]:
        assert l["alt_ladder_cal_p"] == pytest.approx(real_cal(l))
        assert l["alt_ladder_cal_source"] == "alt_ladder.cal_prob"
        assert l["cal_source"] == "family_table_shrink"


@pytest.fixture
def positive_lower_oos(monkeypatch, tmp_path):
    path = tmp_path / "oos.json"
    path.write_text(json.dumps(synthetic_table()))
    monkeypatch.setattr(g, "DEFAULT_OOS_CALIBRATION_PATH", path)
    # The loader's default argument is bound at definition time.
    original = g.load_oos_calibration_table

    def load(path_arg=None):
        return original(path if path_arg is None else path_arg)

    monkeypatch.setattr(g, "load_oos_calibration_table", load)


def ladder(model=0.94):
    # BP-87: non-extreme KXNBAREB NO legs are blocked, so this placement ladder uses YES.
    return [leg(0.70, i=i, side="yes", series="KXNBAREBPROT", model_p=model, model_floor=0.70) for i in range(1, 14)]


def run_ladder(tmp_path, ratio, *, model=0.94, live=False, **kw):
    legs = ladder(model)
    posted = 1.0 / (0.70 ** len(legs))
    contracts = 1000.0
    y = tp._b59_fill_quote(posted, ratio, contracts=contracts)
    row = tp._full_receipt_row(legs, mve="KXMVE-COS101", target_multiple=100, model_floor=0.70)
    args = dict(ticket_id="COS101", placer="test", posted_mult=posted, combo_row=row,
                target_cost_centi_cents=10000,
                quote=tp._quote("rfq-101", y, contracts), our_rfq_id="rfq-101", now=tp.FRESH,
                alt_ladder_params=tp.W1_PARAMS, ledger_path=tmp_path / "ref.jsonl",
                model_floor=0.70)
    if live:
        args.update(live=True, dry_run=False, client=tp.MockClient(), cash_before=10.0,
                    combos_path=tmp_path / "combos.jsonl", forecast_out={}, fresh_out=[],
                    forecast_fetched_at=tp.FC_AT)
    args.update(kw)
    return pc.place_combo(legs, **args)


@pytest.mark.parametrize("ratio,ok", [(0.40, False), (0.50, False), (0.5466, False),
                                      (0.599, False), (0.60, True), (0.65, True)])
def test_rfq_absolute_fill_floor(ratio, ok):
    q = {"yes_price": 0.1, "contracts": 10.0 * ratio, "all_in": 1.0}
    default = g.validate_rfq_quote(q, cal_joint=0.99, posted_mult=10.0)
    assert not has(default, "fill_to_fair_below_floor"), default.reasons
    assert default.metrics["min_fill_to_fair"] == pytest.approx(0.0)
    r = g.validate_rfq_quote(q, cal_joint=0.99, posted_mult=10.0, min_fill_to_fair=0.60)
    assert (not has(r, "fill_to_fair_below_floor")) is ok, r.reasons
    assert r.metrics["min_fill_to_fair"] == pytest.approx(0.60)


def test_rfq_caller_posted_multiple_cannot_hide_low_fill():
    legs = [leg(0.80, i=1), leg(0.80, i=2)]
    fair = 1.0 / 0.64
    q = {"yes_price": 0.5, "contracts": fair * 0.55, "all_in": 1.0}
    r = g.validate_rfq_quote(q, legs=legs, cal_joint=0.99, posted_mult=fair * 0.5,
                             min_fill_to_fair=0.60)
    assert not r.allowed and has(r, "fill_to_fair_below_floor")


@pytest.mark.parametrize("kw", [
    {},
    {"owner_requested": True},
    {"owner_requested": True, "best_effort_fill": True},
    {"owner_requested": True, "min_fill_fair": 0.40},
    {"owner_requested": True, "best_effort_fill": True, "min_fill_fair": 0.25, "min_pct_of_posted": 0.0},
    {"min_fill_fair": 0.40},
    {"min_fill_fair": None, "preplacement_gate": False},
])
def test_place_combo_never_relaxes_fill_floor(tmp_path, positive_lower_oos, kw):
    default = run_ladder(tmp_path, 0.55, **kw)
    assert not has(default, "fill_fair_below_min"), (default.reasons, default.notes)
    assert any(n.startswith("fill ratio ") for n in default.notes), default.notes
    bad = run_ladder(tmp_path, 0.55, **dict(kw, min_fill_fair=0.60))
    assert not bad.allowed, (bad.reasons, bad.notes)
    assert has(bad, "fill_fair_below_min"), (bad.reasons, bad.notes)
    assert not any("relaxed" in n and ("pct_of_posted" in n or "fill/fair" in n) for n in bad.notes)


def test_owner_high_multiple_accepts_above_sixty(tmp_path, positive_lower_oos):
    assert pc.owner_fill_fair_floor({"target_multiple": 100}, None)[0] == pytest.approx(0.0)
    assert pc.owner_fill_fair_floor({"target_multiple": 99}, None)[0] == pytest.approx(0.0)
    res = run_ladder(tmp_path, 0.65, owner_requested=True, min_fill_fair=0.40)
    assert res.allowed, (res.reasons, res.notes)
    assert any(n.startswith("fill ratio COS101:") for n in res.notes)


def test_evaluate_quote_clamps_posted_percentage(tmp_path):
    q = tp._quote("r", 0.5, 4.0)
    ev = pc.evaluate_quote(q, cal_joint=0.99, posted_mult=4.0, our_rfq_id="r",
                           min_pct_of_posted=0.40, now=tp.FRESH)
    assert ev["pct_of_posted"] == pytest.approx(0.5)
    assert "pct_of_posted_below_60" not in ev["reasons"]
    strict = pc.evaluate_quote(q, cal_joint=0.99, posted_mult=4.0, our_rfq_id="r",
                               min_pct_of_posted=0.60, now=tp.FRESH)
    assert "pct_of_posted_below_60" in strict["reasons"]


@pytest.mark.parametrize("owner", [False, True])
def test_quote_ev_minimum_enforced_for_all_callers(tmp_path, positive_lower_oos, owner):
    assert pc.QUOTE_EV_MIN >= 1.05
    # Two-leg ticket: build quotes directly below.
    legs2 = [leg(0.91, i=1, side="yes", series="KXNBAREBPROT", model_p=0.94), leg(0.91, i=2, side="yes", series="KXNBAREBPROT", model_p=0.94)]  # BP-87
    posted = 1.0 / (0.91 ** 2)
    joint2 = 0.94 ** 2
    row2 = tp._full_receipt_row(legs2, mve="KXMVE-COS101", target_multiple=2)

    def run(ev):
        ratio = ev / (joint2 * posted)
        y = tp._b59_fill_quote(posted, ratio, contracts=8.0)
        return pc.place_combo(
            legs2, ticket_id="COS101-EV", placer="test", posted_mult=posted, combo_row=row2,
            target_cost_centi_cents=10000,
            quote=tp._quote("rfq-101", y, 8.0), our_rfq_id="rfq-101", now=tp.FRESH,
            alt_ladder_params=tp.W1_PARAMS, ledger_path=tmp_path / "ref.jsonl",
            owner_requested=owner, best_effort_fill=owner, min_fill_fair=0.60,
        )

    res = run(1.025)
    assert not res.allowed
    assert "quote_ev_below_min" in res.reasons, (res.reasons, res.notes)
    assert 1.0 < res.quote_ev < 1.05
    good = run(1.06)
    assert good.allowed, (good.reasons, good.notes)


@pytest.mark.parametrize("bad", [1.0, 1.049, float("nan")])
def test_callers_cannot_lower_quote_ev_minimum(tmp_path, bad):
    with pytest.raises(pc.PlaceComboError):
        pc.place_combo(ladder(), ticket_id="x", placer="test", ev_min=bad,
                       ledger_path=tmp_path / "ref.jsonl")


def test_live_placement_records_rfq_validation(tmp_path, positive_lower_oos):
    res = run_ladder(tmp_path, 0.70, live=True, owner_requested=True, min_fill_fair=0.60,
                     market_ticker="KXMVE-COS101")
    assert res.placed, (res.reasons, res.notes)
    saved = json.loads((tmp_path / "combos.jsonl").read_text().splitlines()[-1])
    assert saved["rfq_validation"]["validator"] == "preplacement_gate.validate_rfq_quote"
    assert saved["rfq_validation"]["allowed"] is True
    assert saved["rfq_validation"]["quote_ev"] >= 1.05
