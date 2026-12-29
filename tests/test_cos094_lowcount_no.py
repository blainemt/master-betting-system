"""CoS-094 low-count Poisson NO guardrails (spec: Model Researcher d56dc726f,
research/model_researcher/cos094_lowcount_no_audit_2026-12-25/lowcount_no_thresholds.json).

Local only: no network, no orders, no writes to data/.
"""
import json
from pathlib import Path

import pytest

from research.live_snipe import preplacement_gate as g

SPEC = g.COS094_SPEC_PATH
GAMES = ["26DEC26AAABBB", "26DEC26CCCDDD", "26DEC26EEEFFF", "26DEC26GGGHHH",
         "26DEC26IIIJJJ", "26DEC26KKKLLL", "26DEC26MMMNNN", "26DEC26OOOPPP",
         "26DEC26QQQRRR", "26DEC26SSSTTT"]


def leg(ticker, side="no", ask=0.92, mp=0.94, bid=None, **kw):
    d = {"ticker": ticker, "side": side, "side_ask": ask, "model_p": mp}
    if bid is not None:
        d["bid"] = bid
    d.update(kw)
    return d


def fillers(n, start=0):
    """High-count anchor NO legs (KXNBAPTS), one per distinct game."""
    return [leg(f"KXNBAPTS-{GAMES[(start + i) % len(GAMES)]}-P{start + i}-40", ask=0.93, mp=0.94)
            for i in range(n)]


def anchor(extra, n_fill=None):
    """Ticket with >= 8 legs: fillers + extra."""
    n_fill = (8 - len(extra)) if n_fill is None else n_fill
    legs = fillers(max(n_fill, 0)) + list(extra)
    assert len(legs) >= 8
    return {"ticket_id": "T_C94", "legs": legs, "stake": 0.98, "cash_before": 50.0,
            "model_floor": 0.80, "target_multiple": 50}


def has(res, token):
    return any(token in r for r in res.reasons)


def c94(legs, **kw):
    return g.validate_cos094_lowcount_no(legs, **kw)


# ------------------------------------------------------------ spec sanity

def test_spec_classes_match_expected():
    spec, err = g.load_cos094_spec()
    assert err is None
    cls = {s: v["recommended_class"] for s, v in spec["series"].items()}
    for s in ("KXNBASTL", "KXNBABLK", "KXNBASTOCK", "KXNFLTD", "KXNFLREC", "KXNFLPASSTDS",
              "KXNFLPASSINT", "KXNHLAST", "KXNHLGOAL"):
        assert cls[s] == "QUARANTINE", s
    for s in ("KXNBA3PT", "KXNHLPTS"):
        assert cls[s] == "CAPPED" and spec["series"][s]["min_ask"] == 0.9
        assert spec["series"][s]["max_per_ticket"] == 2
    assert spec["global_rules"]["max_low_count_no_per_ticket"] == 2
    assert spec["global_rules"]["spread_max_when_bid_known"] == 0.04


# ------------------------------------------------------------ quarantine

@pytest.mark.parametrize("series", ["KXNBASTL", "KXNBABLK", "KXNBASTOCK", "KXNFLTD", "KXNFLREC",
                                    "KXNFLPASSTDS", "KXNFLPASSINT", "KXNHLAST", "KXNHLGOAL",
                                    "KXNHLSOG", "KXNFLANYTD"])
def test_quarantined_no_rejected_on_anchor_ticket(series):
    t = anchor([leg(f"{series}-{GAMES[9]}-XXPLAYER1-2", ask=0.93, mp=0.95, bid=0.91)])
    r = g.validate_pregame_ticket(t)
    assert not r.allowed and has(r, "cos094_quarantined_lowcount_no"), r.reasons


@pytest.mark.parametrize("series", ["KXNBASTL", "KXNHLGOAL", "KXNFLTD", "KXNHLAST"])
def test_yes_legs_on_quarantined_series_unaffected(series):
    yes = leg(f"{series}-{GAMES[9]}-XXPLAYER1-1", side="yes", ask=0.90, mp=0.92, bid=0.88)
    r = c94(fillers(8) + [yes])
    assert r.allowed, r.reasons
    assert r.metrics["cos094_lowcount_no_legs"] == []


def test_prot_variant_of_quarantined_series_is_quarantined():
    t = anchor([leg(f"KXNFLRECPROT-{GAMES[9]}-XXPLAYER1-3", ask=0.93, mp=0.95)])
    r = g.validate_pregame_ticket(t)
    assert has(r, "cos094_quarantined_lowcount_no"), r.reasons


def test_quarantine_owner_override_requires_reason():
    t = anchor([leg(f"KXNBASTL-{GAMES[9]}-XXPLAYER1-3", ask=0.93, mp=0.95)])
    r = g.validate_pregame_ticket(t, allow_quarantined_lowcount_no=True)
    assert has(r, "cos094_quarantined_lowcount_no"), r.reasons
    r2 = g.validate_pregame_ticket(t, allow_quarantined_lowcount_no=True,
                                   quarantined_lowcount_no_override_reason="Blaine explicit override")
    assert not has(r2, "cos094_quarantined_lowcount_no"), r2.reasons


def test_quarantine_scoped_to_anchor_tickets_8plus_legs():
    legs = fillers(3) + [leg(f"KXNHLGOAL-{GAMES[9]}-XXPLAYER1-2", ask=0.93, mp=0.95)]
    r = c94(legs)
    assert r.allowed, r.reasons
    assert r.metrics["cos094_anchor_ticket"] is False


def test_missing_side_ask_on_lowcount_no_denied():
    bad = leg(f"KXNHLPTS-{GAMES[9]}-XXPLAYER1-3", bid=0.90)
    bad.pop("side_ask")
    r = c94(fillers(8) + [bad])
    assert has(r, "cos094_lowcount_no_missing_side_ask"), r.reasons


# ------------------------------------------------------------ fail-closed spec

def test_missing_spec_fails_closed_on_lowcount_no(tmp_path):
    t = anchor([leg(f"KXNHLPTS-{GAMES[9]}-XXPLAYER1-3", ask=0.93, mp=0.95, bid=0.91)])
    r = g.validate_pregame_ticket(t, cos094_spec_path=tmp_path / "nope.json")
    assert not r.allowed and has(r, "cos094_spec_unavailable"), r.reasons


def test_malformed_spec_fails_closed_on_lowcount_no(tmp_path):
    p = tmp_path / "bad.json"
    p.write_text("{not json")
    r = c94(anchor([leg(f"KXNBASTL-{GAMES[9]}-XXPLAYER1-3")])["legs"], spec_path=p)
    assert not r.allowed and has(r, "cos094_spec_unavailable"), r.reasons
    p.write_text(json.dumps({"series": []}))
    r2 = c94(anchor([leg(f"KXNBASTL-{GAMES[9]}-XXPLAYER1-3")])["legs"], spec_path=p)
    assert not r2.allowed and has(r2, "cos094_spec_malformed"), r2.reasons


def test_missing_spec_does_not_block_ticket_without_lowcount_no(tmp_path):
    r = g.validate_pregame_ticket(anchor([], n_fill=8), cos094_spec_path=tmp_path / "nope.json")
    assert r.allowed, r.reasons


# ------------------------------------------------------------ capped

@pytest.mark.parametrize("series", ["KXNBA3PT", "KXNHLPTS"])
def test_capped_passes_at_ask_90_spread_4c_count_2(series):
    extra = [leg(f"{series}-{GAMES[8]}-XXPLAYER1-4", ask=0.90, mp=0.92, bid=0.86),
             leg(f"{series}-{GAMES[9]}-XXPLAYER2-3", ask=0.93, mp=0.95, bid=0.90)]
    r = c94(fillers(6) + extra)
    assert r.allowed, r.reasons


def test_capped_nhl_points_passes_full_gate():
    t = anchor([leg(f"KXNHLPTS-{GAMES[8]}-XXPLAYER1-4", ask=0.91, mp=0.93, bid=0.88),
                leg(f"KXNHLPTS-{GAMES[9]}-XXPLAYER2-3", ask=0.93, mp=0.95, bid=0.90)])
    r = g.validate_pregame_ticket(t)
    assert r.allowed, r.reasons


def test_capped_nba_3pm_cos094_allows_but_bp59_veto_still_applies():
    # BP-59 hard veto on KXNBA3PT NO >= 80c is unchanged; CoS-094 itself does not reject.
    t = anchor([leg(f"KXNBA3PT-{GAMES[9]}-XXPLAYER1-4", ask=0.92, mp=0.94, bid=0.90)])
    assert c94(t["legs"]).allowed
    r = g.validate_pregame_ticket(t)
    assert has(r, "nba3pt_no_ge_80c_hard_veto") and not has(r, "cos094_"), r.reasons


@pytest.mark.parametrize("series", ["KXNBA3PT", "KXNHLPTS"])
def test_capped_fails_ask_below_90(series):
    r = c94(fillers(7) + [leg(f"{series}-{GAMES[9]}-XXPLAYER1-4", ask=0.89, mp=0.92, bid=0.87)])
    assert not r.allowed and has(r, "cos094_capped_lowcount_no_ask_below_min"), r.reasons


@pytest.mark.parametrize("series", ["KXNBA3PT", "KXNHLPTS"])
def test_capped_fails_spread_above_4c(series):
    r = c94(fillers(7) + [leg(f"{series}-{GAMES[9]}-XXPLAYER1-4", ask=0.93, mp=0.95, bid=0.88)])
    assert not r.allowed and has(r, "cos094_capped_lowcount_no_spread_exceeds"), r.reasons


@pytest.mark.parametrize("series", ["KXNBA3PT", "KXNHLPTS"])
def test_capped_fails_three_same_series_on_ticket(series):
    extra = [leg(f"{series}-{GAMES[7 + i]}-XXPLAYER{i}-4", ask=0.93, mp=0.95, bid=0.91) for i in range(3)]
    r = c94(fillers(5) + extra)
    assert not r.allowed and has(r, "cos094_lowcount_no_per_ticket_cap_exceeded"), r.reasons


def test_capped_spread_unknown_bid_not_failed_on_spread():
    r = c94(fillers(7) + [leg(f"KXNHLPTS-{GAMES[9]}-XXPLAYER1-4", ask=0.93, mp=0.95)])
    assert r.allowed, r.reasons


# ------------------------------------------------------------ global cap

def test_global_cap_two_3pm_plus_one_nhl_points_fails():
    extra = [leg(f"KXNBA3PT-{GAMES[7]}-XXPLAYER1-4", ask=0.93, mp=0.95, bid=0.91),
             leg(f"KXNBA3PT-{GAMES[8]}-XXPLAYER2-3", ask=0.93, mp=0.95, bid=0.91),
             leg(f"KXNHLPTS-{GAMES[9]}-XXPLAYER3-3", ask=0.93, mp=0.95, bid=0.91)]
    r = c94(fillers(5) + extra)
    assert not r.allowed and has(r, "cos094_lowcount_no_per_ticket_cap_exceeded (3"), r.reasons
    r2 = g.validate_pregame_ticket(anchor(extra, n_fill=5))
    assert has(r2, "cos094_lowcount_no_per_ticket_cap_exceeded"), r2.reasons


# ------------------------------------------------------------ 0 cross-ticket repeats

NHL = f"KXNHLPTS-{GAMES[9]}-XXPLAYER9-3"


def test_repeat_via_prior_wave_legs_count_one_fails():
    t = anchor([leg(NHL, ask=0.93, mp=0.95, bid=0.91)])
    r = g.validate_pregame_ticket(t, prior_wave_legs=[{"ticker": NHL, "side": "no"}])
    assert not r.allowed and has(r, "cos094_lowcount_no_repeated_across_tickets"), r.reasons


def test_repeat_via_prior_wave_tickets_fails():
    t = anchor([leg(NHL, ask=0.93, mp=0.95, bid=0.91)])
    prior = [{"ticket_id": "PRIOR", "legs": fillers(3) + [{"ticker": NHL, "side": "no"}]}]
    r = g.validate_pregame_ticket(t, prior_wave_tickets=prior)
    assert not r.allowed and has(r, "cos094_lowcount_no_repeated_across_tickets"), r.reasons


def test_repeat_prot_and_non_prot_count_as_same_leg():
    prot = f"KXNHLPTsPROT-{GAMES[9]}-XXPLAYER9-3".replace("KXNHLPTsPROT", "KXNHLPTSPROT")
    t = anchor([leg(NHL, ask=0.93, mp=0.95, bid=0.91)])
    r = g.validate_pregame_ticket(t, prior_wave_legs=[f"{prot}|no"])
    assert has(r, "cos094_lowcount_no_repeated_across_tickets"), r.reasons
    t2 = anchor([leg(prot, ask=0.93, mp=0.95, bid=0.91)])
    r2 = g.validate_pregame_ticket(t2, prior_wave_tickets=[{"legs": [{"ticker": NHL, "side": "no"}]}])
    assert has(r2, "cos094_lowcount_no_repeated_across_tickets"), r2.reasons


def test_repeat_prior_as_key_string():
    t = anchor([leg(NHL, ask=0.93, mp=0.95, bid=0.91)])
    r = g.validate_pregame_ticket(t, prior_wave_legs=[f"{NHL}|no"])
    assert has(r, "cos094_lowcount_no_repeated_across_tickets"), r.reasons


def test_repeat_rule_applies_below_8_legs_too():
    legs = fillers(2) + [leg(NHL, ask=0.93, mp=0.95, bid=0.91)]
    r = c94(legs, prior_wave_legs=[{"ticker": NHL, "side": "no"}])
    assert has(r, "cos094_lowcount_no_repeated_across_tickets"), r.reasons


def test_prior_yes_side_is_not_a_no_repeat():
    t = anchor([leg(NHL, ask=0.93, mp=0.95, bid=0.91)])
    r = c94(t["legs"], prior_wave_legs=[f"{NHL}|yes"])
    assert r.allowed, r.reasons


def test_different_lowcount_contract_prior_ok():
    t = anchor([leg(NHL, ask=0.93, mp=0.95, bid=0.91)])
    r = c94(t["legs"], prior_wave_legs=[{"ticker": f"KXNHLPTS-{GAMES[8]}-XXOTHER1-3", "side": "no"}])
    assert r.allowed, r.reasons


def test_repeat_loaded_from_wave_history_same_slate(tmp_path):
    hist = tmp_path / "combos.jsonl"
    hist.write_text(json.dumps({"event": "combo_fill", "tag": "W_PRIOR", "slate_date": "2026-12-26",
                                "legs": fillers(3) + [{"ticker": NHL, "side": "no"}]}) + "\n")
    t = anchor([leg(NHL, ask=0.93, mp=0.95, bid=0.91)])
    t["slate_date"] = "2026-12-26"
    r = g.validate_pregame_ticket(t, wave_history_path=hist)
    assert has(r, "cos094_lowcount_no_repeated_across_tickets"), r.reasons


# ------------------------------------------------------------ has_model flag

def test_has_model_false_is_flagged():
    lc = leg(NHL, ask=0.93, mp=0.93, bid=0.91, has_model=False)
    r = c94(fillers(7) + [lc])
    assert NHL in r.metrics["cos094_has_model_false_legs"]
    assert any("cos094_has_model_false" in w for w in r.warnings)
    lc2 = leg(NHL, ask=0.93, mp=0.95, bid=0.91, has_model=True)
    r2 = c94(fillers(7) + [lc2])
    assert r2.metrics["cos094_has_model_false_legs"] == []


# ------------------------------------------------------------ pool filter + place_combo

def test_pool_filter_drops_quarantine_and_bad_capped_keeps_yes():
    pool = [
        leg(f"KXNBASTL-{GAMES[9]}-XXPLAYER1-3", ask=0.93, mp=0.95),
        leg(f"KXNHLGOAL-{GAMES[9]}-XXPLAYER2-1", side="yes", ask=0.90, mp=0.92),
        leg(f"KXNHLPTS-{GAMES[8]}-XXPLAYER3-3", ask=0.87, mp=0.90),
        leg(f"KXNHLPTS-{GAMES[7]}-XXPLAYER4-3", ask=0.93, mp=0.95, bid=0.91),
        leg(f"KXNBAPTS-{GAMES[6]}-XXPLAYER5-40", ask=0.93, mp=0.94),
    ]
    kept, dropped = g.filter_cos094_anchor_pool(pool, ticket_leg_count=10)
    assert [k["ticker"] for k in kept] == [pool[1]["ticker"], pool[3]["ticker"], pool[4]["ticker"]]
    assert len(dropped) == 2


def test_place_combo_refuses_quarantined_leg_before_any_api_call(tmp_path):
    from scripts.place_combo import place_combo

    class Spy:
        def __init__(self):
            self.calls = []

        def _req(self, method, path, body=None):
            self.calls.append((method, path))
            return 200, {}

    spy = Spy()
    t = anchor([leg(f"KXNBASTL-{GAMES[9]}-DENDJONES5-3", ask=0.93, mp=0.95, bid=0.91)])
    res = place_combo(t["legs"], ticket_id="C94_TEST", placer="test", dry_run=True, client=spy,
                      stake=0.98, cash_before=50.0, model_floor=0.80,
                      combos_path=tmp_path / "combos.jsonl", ledger_path=tmp_path / "ledger.jsonl")
    assert any("cos094_quarantined_lowcount_no" in x for x in res.reasons), res.reasons
    assert spy.calls == []


def test_default_max_legs_per_game_unchanged():
    assert g.DEFAULT_MAX_LEGS_PER_GAME is None
