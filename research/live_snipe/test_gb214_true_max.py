import math
from research.live_snipe import leg_policy_v2 as v
from research.live_snipe.ncaaf_admission import ncaaf_problem
from research.live_snipe.test_gb214_top_tier import leg


def cfg():
    c = v.load_cfg()
    c["true_max_1000"] = True
    return c


def test_1000x_includes_every_qualifying_leg_without_stopping_at_target():
    pool = [leg(i, ask=.88, p=.94) for i in range(60)]
    r, _ = v.build_ladder(pool, [1000.0], cfg())
    assert len(r[1000.0]) == 60
    assert math.prod(1 / l["side_ask"] for l in r[1000.0]) > 1000


def test_only_kalshi_limit_restricts_maximum_ticket():
    pool = [leg(i) for i in range(35)]
    c = cfg()
    c["_kalshi_size_max"] = 30
    r, _ = v.build_ladder(pool, [1000.0], c, leg_caps={1000.0: 30})
    assert len(r[1000.0]) == 30


def test_event_limit_and_additional_allowed_rungs():
    a = leg(1)
    b = dict(a, ticker="KXNBASPREAD-26DEC30G001-AAA7")
    c = cfg()
    ev = "KXNBASPREAD-26DEC30G001"
    c["_kalshi_event_limits"] = {ev: {"size_max": 1, "is_yes_only": False}}
    r, _ = v.build_ladder([a, b, leg(2)], [1000.0], c)
    assert len(r[1000.0]) == 2
    c["_kalshi_event_limits"][ev]["size_max"] = None
    r, _ = v.build_ladder([a, b, leg(2)], [1000.0], c)
    assert len(r[1000.0]) == 2
    assert v.true_max_combo_ok(r[1000.0], c)


def test_kalshi_redundant_pair_drops_weaker_leg():
    from research.live_snipe import fast_parlay_placer as fp
    strong = dict(leg(1), ticker="KXNBATEAMTOTAL-26DEC30NOPDET-NOP93", side="yes", floor_strike=92.5)
    weak = dict(leg(1), ticker="KXNBATEAMTOTAL-26DEC30NOPDET-NOP89", side="yes", floor_strike=88.5)
    assert fp.stronger_redundant_keep([strong, weak], [strong["ticker"], weak["ticker"]]) == weak["ticker"]


def test_ncaaf_requires_calibrated_inhouse_model():
    src = "models/sport_priors/team_scores.py:cfb:joint-team-scores-recovery-v1"
    base = {"ticker": "KXNCAAFSPREAD-26DEC30PSUUK-UK17", "side": "no", "model_p": .91, "model_source": src}
    assert ncaaf_problem(base) is None
    assert ncaaf_problem(dict(base, ticker="KXNCAAFGAME-26DEC30PSUUK-PSU"))
    assert ncaaf_problem(dict(base, model_source="live_market_price"))
    assert ncaaf_problem(dict(base, ticker="KXNCAAFRECPROT-26DEC30PSUUK-PLAYER-3", model_source=""))
