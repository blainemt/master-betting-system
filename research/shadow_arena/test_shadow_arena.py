import json

from research.shadow_arena import run_shadow_arena as sa
from research.shadow_arena import grade_shadow_arena as ga


def floor(i, p=0.95, game=None):
    return {"ticker": "KXNBAPTSPROT-26DEC26G%02d-P%d-10" % (i % 7, i), "side": "yes", "kind": "prot_prop",
            "sport": "NBA", "game_key": game or "G%02d" % (i % 7), "side_ask": p, "best_p": p,
            "leg_type": "prot_yes_floor", "title": "P%d: 10+" % i}


def booster(i, sport="NHL"):
    return {"ticker": "KXNHLTOTAL-26DEC26B%02d-10" % i, "side": "no", "kind": "game_total", "sport": sport,
            "game_key": "B%02d" % i, "side_ask": 0.95, "best_p": 0.95, "line": 9.5, "leg_type": "game_total_no"}


def test_bucket_a_sizes_and_prot():
    ts = sa.build_bucket_a([floor(i) for i in range(40)])
    assert len(ts) == 15
    for t in ts:
        assert 15 <= t["n_legs"] if "n_legs" in t else True
        assert 15 <= len(t["legs"]) <= 30
        assert all("PROT" in l["ticker"] and l["side"] == "yes" for l in t["legs"])


def test_bucket_b_independent_boosters():
    floors = [floor(i) for i in range(40)]
    bs = [booster(i) for i in range(6)] + [dict(booster(0), game_key="G00", ticker="KXNHLTOTAL-26DEC26G00-10")]
    ts = sa.build_bucket_b(floors, bs)
    assert len(ts) == 15
    for t in ts:
        fl = {l["game_key"] for l in t["legs"] if not l.get("booster")}
        bo = [l for l in t["legs"] if l.get("booster")]
        assert bo and all(b["game_key"] not in fl for b in bo)
        assert len({b["game_key"] for b in bo}) == len(bo)


def test_tail_booster_filter():
    assert sa.is_tail_booster(booster(1))
    assert not sa.is_tail_booster(dict(booster(1), line=6.5))  # NHL below 8.5 not extreme
    assert not sa.is_tail_booster(dict(booster(1), side="yes"))
    assert not sa.is_tail_booster(floor(1))


def test_bucket_c_sizes():
    c = [dict(floor(i), side_ask=0.4, model_p=0.45, rung=30, player="Pl%d" % i, series="KXNBAPTSPROT") for i in range(30)]
    ts = sa.build_bucket_c(c, {})
    assert len(ts) == 10
    assert all(4 <= len(t["legs"]) <= 6 for t in ts)


def test_grading_logic():
    assert ga.grade_kalshi_leg({"side": "yes"}, {"result": "yes"}) == "win"
    assert ga.grade_kalshi_leg({"side": "no"}, {"result": "yes"}) == "loss"
    assert ga.grade_kalshi_leg({"side": "no"}, {"result": ""}) == "pending"
    assert ga.ticket_result(["win", "win", "push"]) == "win"
    assert ga.ticket_result(["win", "loss", "pending"]) == "loss"
    assert ga.ticket_result(["win", "pending"]) == "pending"


def test_grade_slate_and_summary(tmp_path):
    doc = {"slate_date": "2026-12-26", "tickets": [
        {"bucket": "prot_star_floors", "legs": [{"venue": "kalshi", "ticker": "A", "side": "yes"},
                                              {"venue": "kalshi", "ticker": "B", "side": "no"}]},
        {"bucket": "prot_star_floors", "legs": [{"venue": "kalshi", "ticker": "A", "side": "yes"},
                                              {"venue": "kalshi", "ticker": "C", "side": "yes"}]}]}
    p = tmp_path / "s.json"
    p.write_text(json.dumps(doc))
    out = ga.grade_slate(p, kalshi_results={"A": {"result": "yes"}, "B": {"result": "yes"}, "C": {"result": ""}})
    assert [t["status"] for t in out["tickets"]] == ["loss", "pending"]
    s = ga.summarize([out])["prot_star_floors"]
    assert s["lost"] == 1 and s["pending"] == 1 and s["ticket_hit_rate"] == 0.0
