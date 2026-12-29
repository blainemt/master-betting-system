"""Sanity tests for the CLA-371 rulebook prototype. Run: python3 test_cla371.py"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import cla371_rules as RB  # noqa: E402


def L(**k):
    base = dict(ticker="T", side="yes", sport="nba", game="G1", leg_type="spread_no", ask=0.90, bid=0.89)
    base.update(k)
    return RB.Leg(**base)


def test_vetoes():
    assert "V1_NCAAB_LIVE_EXCLUDED" in RB.veto_reasons(L(sport="ncaab"))
    assert "V0_NON_CORE_SPORT" in RB.veto_reasons(L(sport="soccer"))
    assert "V8_PROT_UNDER_96C" in RB.veto_reasons(L(leg_type="prot_yes_floor", ask=0.95, bid=0.94, player="P"))
    assert "V6_PLAYER_NO_CEILING" in RB.veto_reasons(L(leg_type="player_no_ceiling", player="P"))
    assert "V7_YES_PROP_NOT_PROT" in RB.veto_reasons(L(leg_type="std_prop_yes", player="P"))
    assert "V5_WIDTH_GT_5C" in RB.veto_reasons(L(ask=0.90, bid=0.80))
    assert any(v.startswith("V2_UNVALIDATED_SOURCE") for v in RB.veto_reasons(L(source_tags=("reddit_thread",))))
    assert RB.veto_reasons(L(source_tags=("injury_report",))) == []


def test_tiers():
    assert RB.tier(L()) == "BOOSTER"
    assert RB.tier(L(ask=0.96, bid=0.95)) == "EXCLUDE_BAND"
    assert RB.tier(L(ask=0.90, bid=0.86)) == "EXCLUDE_BAND"          # 4c wide
    assert RB.tier(L(leg_type="prot_yes_floor", ask=0.97, bid=0.95, player="P")) == "ANCHOR"
    assert RB.tier(L(leg_type="prot_yes_floor", ask=0.99, bid=0.97, player="P")) == "ANCHOR_RESERVE"


def test_rung_caps():
    legs = [L(ticker=f"T{i}", game=f"G{i // 3}", leg_type="team_total_no" if i % 3 == 0 else "spread_no") for i in range(60)]
    rg = RB.build_rung(legs, 100)
    assert rg["max_legs_per_game"] <= 1   # every leg here is game-level -> 1 per game
    assert RB.build_rung(legs, 1000)["status"] == "INFEASIBLE_ABOVE_CAP"


def test_lint():
    legs = [L(ticker="A", game="G1"), L(ticker="B", game="G1", leg_type="prot_yes_floor", ask=0.97, bid=0.95, player="P"),
            L(ticker="C", game="G1", leg_type="prot_yes_floor", ask=0.97, bid=0.95, player="Q")]
    out = RB.lint_ticket(legs)
    assert any(x.startswith("GAME_CAP") for x in out)


def test_dabble():
    cands = [dict(player=f"P{i}", team=f"T{i}", ev=f"E{i // 2}", lg="nba", stat="pts", side="less", line=10.5,
                  q=0.80 - i * 0.005, pe=0.80 - i * 0.005) for i in range(40)]
    s = RB.dabble_select(cands)
    assert s["n"] == 16 and s["status"] == "OK"
    cands[0]["pe"] = cands[0]["q"] + 0.05
    s = RB.dabble_select(cands)
    assert all(c["player"] != "P0" for c in s["legs"])


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn(); print("ok", name)
