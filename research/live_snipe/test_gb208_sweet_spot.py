import json

import pytest

from research.live_snipe import fast_parlay_placer as fp
from research.live_snipe import leg_policy_v2 as v2
from research.live_snipe import mandatory_model_gate as mg
from research.live_snipe import preplacement_gate as pg
from research.live_snipe import side_first_gate as sfg


def leg(n=1, ask=.90, p=.93, conviction=.05, side="yes", gate=None, line=9.5):
    game = "26DEC30G%02d" % n
    ticker = "KXNBAPTSPROT-%s-P%d-%d" % (game, n, int(line + .5))
    d = dict(ticker=ticker, side=side, side_ask=ask, side_bid=round(ask-.01, 2),
             model_p=p, sport="NBA", cal_source="v2:test", volume=100, open_interest=100)
    d["model_gate"] = {"ok": True, "model_p": p if gate is None else gate}
    d["side_first"] = {"status": "aligned", "lean": "over" if side == "yes" else "under",
                       "main_line": 19.5, "line": line, "main_conviction": conviction}
    return d


def test_defaults_and_existing_gates():
    a = fp.build_parser().parse_args(["--pool", "x"])
    assert [a.min_price, a.prob_floor, a.prob_floor_fallback, a.model_gate_floor] == [.85]*4
    c = v2.load_cfg()
    assert [c["min_ask"], c["floor"], c["fallback_floor"]] == [.85]*3
    assert c["max_ask"] == .95
    assert c["sweet_spot_preference"] and v2.sweet_spot_enabled({})
    assert c["main_conviction_ranking"]
    for k in ("side_first_gate", "liquidity_preference", "veto_ncaab_total_yes", "veto_nhl_ast_no"):
        assert c[k] is True
    assert v2.no_high_tiebreak_enabled(c)
    assert mg.DEFAULT_FLOOR == pg.DEFAULT_MODEL_FLOOR == pg.DEFAULT_ASK_FLOOR == .85


@pytest.mark.parametrize("bad", [
    leg(1, ask=.849, p=.95),
    leg(1, ask=.85, p=.849),
    leg(1, ask=.88, p=.92, gate=.849),
    leg(1, ask=.92, p=.93, gate=.91),
    leg(1, ask=.951, p=.98),
    dict(leg(1), model_gate={"ok": False, "model_p": .95}),
    dict(leg(1), side="no"),
])
def test_ineligible_legs_never_enter_even_in_fallback(bad):
    c = v2.load_cfg()
    good = [leg(2), leg(3)]
    r, info = v2.build_ladder([bad]+good, [50], c)
    assert {l["ticker"] for l in r[50]} == {l["ticker"] for l in good}
    assert info[50]["prob_floor_used"] == .85
    assert info[50]["target_met"] is False


def test_inclusive_floor_and_preferred_band():
    c = v2.load_cfg()
    c["ordered_ladder"] = False  # retained coverage for the legacy builder
    boundary = leg(1, ask=.87, p=.87)
    upper = leg(1, ask=.94, p=.99, line=7.5)
    other = leg(2, ask=.95, p=.98)
    r, _ = v2.build_ladder([upper, other, boundary], [1.01], c)
    assert r[1.01][0]["ticker"] == boundary["ticker"]
    assert r[1.01][1]["ticker"] == other["ticker"]  # 93–95 remains eligible
    wide = leg(3, ask=.93, p=.95)
    strong = leg(4, ask=.92, p=.93)
    # A high-conviction preferred leg still ranks ahead of the 93–95 band.
    order = v2.build([wide, leg(4, ask=.92, p=.93, conviction=.3)], 1.01, c)
    assert order[0]["side_ask"] == .92
    assert v2.sweet_spot_eligible(strong, c, .87)


def test_picks_highest_value_rung_on_each_line():
    c = v2.load_cfg()
    c["ordered_ladder"] = False  # retained coverage for the legacy builder
    low_model = leg(1, ask=.87, p=.86, line=12.5)
    value = leg(1, ask=.88, p=.95, line=11.5)
    weaker = leg(1, ask=.91, p=.93, line=10.5)
    safe = leg(1, ask=.94, p=.97, line=8.5)
    r, _ = v2.build_ladder([low_model, safe, weaker, value, leg(2)], [1.15], c)
    selected = [l for l in r[1.15] if v2.unit(l) == v2.unit(value)]
    assert len(selected) == 1 and selected[0]["ticker"] == value["ticker"]
    assert selected[0]["sweet_spot"]["model_edge"] == pytest.approx(.07)
    assert selected[0]["sweet_spot"]["value_per_risk"] > v2.sweet_spot_score(weaker, c)["value_per_risk"]


def test_edge_and_value_change_ranking():
    c = v2.load_cfg()
    a = leg(1, ask=.90, p=.91)
    b = leg(2, ask=.90, p=.96)
    assert v2.sweet_spot_score(b, c)["score"] > v2.sweet_spot_score(a, c)["score"]
    higher_payout = leg(3, ask=.87, p=.94)
    lower_payout = leg(4, ask=.92, p=.94)
    assert v2.sweet_spot_score(higher_payout, c)["score"] > v2.sweet_spot_score(lower_payout, c)["score"]


@pytest.mark.parametrize("side,line", [("yes", 9.5), ("no", 29.5)])
def test_main_line_conviction_ranks_strong_legs_first(side, line):
    c = v2.load_cfg()
    weak = leg(1, conviction=.02, side=side, line=line)
    strong = leg(2, conviction=.30, side=side, line=line)
    third = leg(3, conviction=.10, side=side, line=line)
    on = v2.build([weak, third, strong], 1.2, c)
    assert [l["ticker"] for l in on] == [strong["ticker"], third["ticker"]]
    off = dict(c, main_conviction_ranking=False)
    assert v2.sweet_spot_score(strong, off)["score"] == v2.sweet_spot_score(weak, off)["score"]
    bad = leg(4, ask=.89, p=.86, conviction=.49, side=side, line=line)
    wrong = dict(leg(5, conviction=.49, side=side, line=line))
    wrong["side_first"] = dict(wrong["side_first"], status="rejected")
    assert v2.main_conviction(wrong, c) == 0
    selected = v2.build([bad, wrong, weak, strong], 100, c)
    assert {l["ticker"] for l in selected} == {weak["ticker"], strong["ticker"]}


def test_side_first_records_distribution_conviction(tmp_path):
    folder = tmp_path / "data" / "predictions"
    folder.mkdir(parents=True)
    # 25% at 10 points, 5% at 19, 70% at 30; main line 19.5.
    pmf = [0.0]*31
    pmf[10], pmf[19], pmf[30] = .25, .05, .70
    (folder/"nba_2026-12-30.json").write_text(json.dumps({"players": {
        "Player One": {"display": "Player One", "markets": {"player_points": {"pmf": pmf, "mean": 24}}}
    }}))
    yes = dict(leg(1), player="Player One", main_line=19.5)
    no = dict(leg(1, side="no", line=29.5), player="Player One", main_line=19.5)
    main = dict(yes, ticker="KXNBAPTS-26DEC30G01-P1-20", floor_strike=19.5,
                yes_bid_dollars=.51, yes_ask_dollars=.53)
    ctx = sfg.Context(tmp_path, "2026-12-30", markets={"main": main})
    kept, dropped = ctx.filter([yes, no])
    assert len(kept) == 1 and len(dropped) == 1
    sf = kept[0]["side_first"]
    assert sf["model_p_main_side"] == pytest.approx(.70)
    assert sf["main_conviction"] == pytest.approx(.20)
    assert sf["main_line_edge"] == pytest.approx(.18)


def test_liquidity_and_vetoes_remain():
    c = v2.load_cfg()
    liquid = leg(1)
    ghost = dict(leg(2), volume=0, open_interest=0)
    assert v2.sweet_spot_score(liquid, c)["score"] > v2.sweet_spot_score(ghost, c)["score"]
    nhl = dict(leg(3, side="no", line=29.5), ticker="KXNHLASTPROT-26DEC30EDMNYR-EDM1-30", sport="NHL")
    college = dict(leg(4), ticker="KXNCAAMBTOTAL-26DEC30DUKEUNC-145", sport="NCAAB")
    college["side_first"] = {"status": "aligned", "lean": "over", "main_line": 150.5, "line": 144.5}
    assert not v2.sweet_spot_eligible(nhl, c, .87)
    assert not v2.sweet_spot_eligible(college, c, .87)


def test_capacity_fallback_uses_only_qualifying_rungs():
    c = v2.load_cfg()
    c["ordered_ladder"] = False  # retained coverage for the legacy builder
    a = leg(1, ask=.92, p=.99, line=8.5)
    b = leg(1, ask=.87, p=.88, line=12.5)
    bad = leg(1, ask=.84, p=.90, line=13.5)
    other = leg(2, ask=.92, p=.96)
    # Prefer a over b only if its score is higher; in either case never use bad.
    target = (1/.87)*(1/.92) - 1e-6
    r, info = v2.build_ladder([a, b, bad, other], [target], c)
    assert info[target]["target_met"]
    assert all(l["side_ask"] >= .85 and l["model_p"] >= .85 for l in r[target])


def test_preplacement_default_floor():
    def ticket(p, ask, **kw):
        legs = [dict(leg(1, ask=ask, p=p)), dict(leg(2, ask=ask, p=p))]
        return dict(ticket_id="GB208", venue="kalshi", stake=2.5, legs=legs, **kw)
    low = pg.validate_pregame_ticket(ticket(.84, .84))
    reasons = " ".join(str(x) for x in low.reasons)
    assert "model_p_below_floor" in reasons
    assert "side_ask_below_floor" in reasons
    ok = pg.validate_pregame_ticket(ticket(.87, .87))
    reasons = " ".join(str(x) for x in ok.reasons)
    assert "model_p_below_floor" not in reasons
    assert "side_ask_below_floor" not in reasons
    named = pg.validate_pregame_ticket(ticket(.86, .86), model_floor=.85)
    assert "model_p_below_floor" not in " ".join(str(x) for x in named.reasons)


def test_sharp_disagreement_is_ranked_last():
    c = v2.load_cfg()
    disputed = dict(leg(1, ask=.90, p=.98, conviction=.4), sharp_p=.87)
    first = dict(leg(2, ask=.90, p=.93), sharp_p=.92)
    second = dict(leg(3, ask=.91, p=.94), sharp_p=.93)
    assert v2.sweet_spot_score(disputed, c)["sharp_disagreement"]
    selected = v2.build([disputed, first, second], 1.2, c)
    assert {l["ticker"] for l in selected} == {first["ticker"], second["ticker"]}
    # Still available when the ticket needs additional qualifying legs.
    all_legs = v2.build([disputed, first, second], 100, c)
    assert len(all_legs) == 3 and all_legs[-1]["ticker"] == disputed["ticker"]
