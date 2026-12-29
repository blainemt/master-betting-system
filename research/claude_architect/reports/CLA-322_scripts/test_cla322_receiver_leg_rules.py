"""Tests for cla322_receiver_leg_rules (run: python3 -m pytest -q <this file>)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cla322_receiver_leg_rules as E


def hist_row(pos, snsh, T, n, rec, recy, ok=True):
    return {"kind": "hist", "pos": pos, "tw": {"ok": ok, "snsh": snsh, "T": T, "n": n}, "act": {"rec": rec, "recy": recy, "tgt": 5}}


def make_table():
    rows = []
    # ELITE: 10 games, 9 with 2+ receptions, 8 with 20+ yards
    for i in range(10):
        rows.append(hist_row("WR", 0.85, 72, 8, 2 if i < 9 else 1, 25 if i < 8 else 5))
    # CORE: 10 games, 8 with 2+ receptions
    for i in range(10):
        rows.append(hist_row("TE", 0.70, 52, 8, 3 if i < 8 else 0, 30 if i < 7 else 0))
    # PART: 4 games, 1 with 2+ receptions
    for i in range(4):
        rows.append(hist_row("WR", 0.40, 24, 8, 2 if i < 1 else 0, 0))
    rows.append(hist_row("WR", 0.90, 80, 8, 9, 99, ok=False))      # not ok -> ignored
    rows.append(hist_row("WR", 0.90, 10, 2, 9, 99))                # window too short -> ignored
    rows.append({"kind": "hist", "pos": "RB", "tw": {"ok": True, "snsh": 0.9, "T": 80, "n": 8}, "act": {"rec": 9, "recy": 99}})
    return E.build_role_table(rows)


def feed_row(name="Alpha Bravo Jr.", team="JAX", opp="DAL", teams="JACDAL", pos="WR", snsh=0.85, wt=72, wg=8, depth="mid", crel=0.0, snmin=0.8, status="OK"):
    return {"row_type": "player", "kalshi_teams": teams, "team": team, "opponent": opp, "player_name": name, "player_id": "id-" + name, "position": pos,
            "roster_status": "ACT", "status": status, "asof_ok": True, "window_games": wg, "window_targets": wt,
            "features": {"snsh8": snsh, "snmin4": snmin, "adot8": 10.0, "crel8": crel, "croe8": 0.0}, "role": {"depth_role": depth, "snap_role": "full_time"},
            "charted": {"drop_rate": 4.0, "contested_targets": 3}}


def leg(series="KXNFLRECPROT", code="JACABRAVO1", rung="2", side="yes", player="Alpha Bravo Jr.", bid=0.93, ask=0.95, model_p=None, game="26DEC27JACDAL"):
    return {"ticker": "%s-%s-%s-%s" % (series, game, code, rung), "series": series, "side": side, "player": player, "game_key": game,
            "side_bid": bid, "side_ask": ask, "model_p": model_p}


def test_name_key_drops_suffix_and_punctuation():
    assert E.name_key("Marvin Harrison Jr.") == "marvinharrison"
    assert E.name_key("A.J. Brown") == "ajbrown"
    assert E.name_key("Amon-Ra St. Brown") == "amonrastbrown"
    assert E.name_key(None) == ""


def test_tier_boundaries():
    assert E.tier_of(0.80, 8.0) == "ELITE"
    assert E.tier_of(0.79, 9.0) == "CORE"
    assert E.tier_of(0.65, 6.0) == "CORE"
    assert E.tier_of(0.64, 9.0) == "FRINGE"
    assert E.tier_of(0.90, 3.9) == "PART"
    assert E.tier_of(0.49, 9.0) == "PART"
    assert E.tier_of(None, 5) == "NO_ROLE_DATA"


def test_role_table_rates_and_filters():
    t = make_table()
    assert t["ELITE"]["n"] == 10 and t["CORE"]["n"] == 10 and t["PART"]["n"] == 4
    assert E.p_role(t, "ELITE", "rec", 2) == (0.9, 10)
    assert E.p_role(t, "ELITE", "recy", 20) == (0.8, 10)
    assert E.p_role(t, "CORE", "rec", 2)[0] == 0.8
    assert E.p_role(t, "FRINGE", "rec", 2) == (None, 0)


def test_parse_leg_fields():
    pl = E.parse_leg(leg(series="KXNFLRECYDSPROT", rung="20"))
    assert pl["fam"] == "rc" and pl["market"] == "recy" and pl["rung"] == 20.0 and pl["prot"] and pl["teams"] == "JACDAL"
    assert pl["code"] == "JACABRAVO" and abs(pl["mid"] - 0.94) < 1e-9
    assert E.parse_leg({"ticker": "KXNBAPTS-26DEC27LALBOS-X-20"}) is None
    assert E.parse_leg(leg(series="KXNFLPASSYDSPROT", rung="200"))["fam"] == "qb"


def test_include_elite_floor_and_min_of_inputs():
    t = make_table()
    r = E.decide_leg(E.parse_leg(leg()), feed_row(), t, floor=0.90)
    assert r["tier"] == "ELITE" and r["p_role"] == 0.9 and r["p_used"] == 0.9 and r["decision"] == "INCLUDE"
    r = E.decide_leg(E.parse_leg(leg(model_p=0.88)), feed_row(), t, floor=0.90)
    assert r["p_used"] == 0.88 and r["decision"] == "VETO" and r["reasons"][0].startswith("K3_BELOW_FLOOR")
    r = E.decide_leg(E.parse_leg(leg(bid=0.80, ask=0.90)), feed_row(), t, floor=0.85)
    assert r["p_used"] == 0.85 and "WIDE_QUOTE" in r["tags"] and "PROT_BAND_85_95" in r["tags"] and r["decision"] == "INCLUDE"


def test_part_time_veto_even_when_price_is_high():
    t = make_table()
    r = E.decide_leg(E.parse_leg(leg(bid=0.95, ask=0.97)), feed_row(snsh=0.40, wt=24), t, floor=0.85)
    assert r["tier"] == "PART" and r["decision"] == "VETO" and "K2_PART_TIME_ROLE" in r["reasons"]


def test_blocks_for_non_prot_yes_and_player_no():
    t = make_table()
    r = E.decide_leg(E.parse_leg(leg(series="KXNFLREC")), feed_row(), t)
    assert r["decision"] == "BLOCK" and r["reasons"] == ["K1_YES_PLAYER_PROP_NOT_PROT"]
    r = E.decide_leg(E.parse_leg(leg(series="KXNFLRECYDS", rung="100", side="no")), feed_row(), t)
    assert r["decision"] == "BLOCK" and r["reasons"] == ["K7_PLAYER_NO_CEILING_EXCLUDED_BY_STANDING_ORDER"]


def test_review_without_feed_row_and_short_window_and_status():
    t = make_table()
    assert E.decide_leg(E.parse_leg(leg()), None, t)["decision"] == "REVIEW"
    r = E.decide_leg(E.parse_leg(leg()), feed_row(wt=10, wg=2), t)
    assert r["decision"] == "REVIEW" and r["tier"] == "NO_ROLE_DATA"
    assert E.decide_leg(E.parse_leg(leg()), feed_row(status="OUT"), t)["decision"] == "VETO"


def test_role_tags_only_handicap_receptions_order_never_promote():
    t = make_table()
    base = E.decide_leg(E.parse_leg(leg()), feed_row(), t)
    deep = E.decide_leg(E.parse_leg(leg()), feed_row(depth="deep", crel=-0.20), t)
    assert set(["DEEP_ROLE", "LOW_REL_CATCH"]) <= set(deep["tags"])
    assert deep["p_used"] == base["p_used"] and deep["decision"] == base["decision"]
    assert abs(deep["order_p"] - (base["order_p"] - 0.02)) < 1e-9
    yd = E.decide_leg(E.parse_leg(leg(series="KXNFLRECYDSPROT", rung="20", bid=0.9, ask=0.92)), feed_row(depth="deep", crel=-0.20), t, floor=0.80)
    assert yd["order_p"] == yd["p_used"]


def test_ticket_validation_flags_structure():
    t = make_table()
    feed = [feed_row(), feed_row(name="Charlie Delta"), feed_row(name="Echo Fox"), feed_row(name="Golf Hotel", team="DAL", opp="JAX")]
    legs = [leg(), leg(series="KXNFLRECYDSPROT", rung="20"), leg(code="JACCDELTA2", player="Charlie Delta"), leg(code="JACEFOX3", player="Echo Fox"),
            leg(code="DALGHOTEL4", player="Golf Hotel"), leg(series="KXNFLPASSYDSPROT", code="JACQBACK9", rung="200", player="Quinn Back")]
    rows = E.tag_legs(legs, feed, t, floor=0.80)
    v = E.validate_ticket(rows)
    assert any(x.startswith("K8A_SAME_RECEIVER_2_LEGS:alphabravo") for x in v)
    assert any(x.startswith("K8B_3_RECEIVERS_ONE_OFFENCE:JAX") for x in v)
    assert any(x.startswith("K8C_QB_FLOOR_WITH_OWN_RECEIVER:JAX") for x in v)
    assert not any("DAL" in x for x in v if x.startswith("K8"))


def test_team_from_code_uses_known_game_codes():
    assert E.team_from_code("SFKALLEN", {"SF": "SF", "KC": "KC"}) == "SF"
    assert E.team_from_code("LVTTUCKER", {"LV": "LV", "TEN": "TEN"}) == "LV"
    assert E.team_from_code("JACJMEYERS", {"JAC": "JAX", "DAL": "DAL"}) == "JAX"
    assert E.team_from_code("XXXNOBODY", {"SF": "SF", "KC": "KC"}) is None


def test_picker_switches_player_at_cap_and_keeps_one_leg_per_receiver():
    t = make_table()
    feed = [feed_row(), feed_row(name="Charlie Delta"), feed_row(name="Echo Fox")]
    legs = [leg(bid=0.95, ask=0.97), leg(series="KXNFLRECYDSPROT", rung="20", bid=0.95, ask=0.97),
            leg(code="JACCDELTA2", player="Charlie Delta", bid=0.93, ask=0.95), leg(code="JACEFOX3", player="Echo Fox", bid=0.91, ask=0.93)]
    rows = E.tag_legs(legs, feed, t, floor=0.80)
    pick = E.pick_receivers(rows, max_legs=4)
    assert [E.name_key(r["player"]) for r in pick] == ["alphabravo", "charliedelta"]      # one leg each, then offence cap of 2
    used = {("26DEC27JACDAL", "alphabravo"): E.MAX_TICKETS_PER_RECEIVER}
    pick2 = E.pick_receivers(rows, used_counts=used, max_legs=4)
    assert [E.name_key(r["player"]) for r in pick2] == ["charliedelta", "echofox"]         # capped receiver skipped, no tighter rung used
    assert all(r["rung"] == 2.0 for r in pick2)


def test_wave_exposure_dollars_and_caps():
    t = make_table()
    feed = [feed_row()]
    rows = E.tag_legs([leg()], feed, t)
    exp = E.wave_exposure([{"id": "a", "stake": 2.5, "rows": rows}, {"id": "b", "stake": 2.5, "rows": rows}, {"id": "c", "stake": 2.5, "rows": rows},
                           {"id": "d", "stake": 2.5, "rows": []}])
    assert exp["wave_dollars"] == 10.0
    assert exp["receivers"][0]["tickets"] == 3 and exp["receivers"][0]["dollars"] == 7.5 and exp["receivers"][0]["over_cap"]
    assert exp["offences"][0]["share"] == 0.75 and exp["offences"][0]["over_cap"]
