import math
from research.live_snipe import leg_policy_v2 as v2


def leg(i, side="no", ask=0.88, p=0.94):
    t = "KXNBASPREAD-26DEC30G%03d-AAA5" % i
    return {"ticker": t, "side": side, "side_ask": ask, "side_bid": ask - 0.01,
            "model_p": p, "raw_model_p": p, "cal_source": "v2:test",
            "model_gate": {"ok": True, "model_p": p}}


def test_1000x_uses_all_qualifying_legs_after_lower_tiers_consume_them():
    cfg = v2.load_cfg()
    cfg["no_reuse_once"] = True
    pool = [leg(i) for i in range(12)]
    r, info = v2.build_ladder(pool, [50.0, 100.0, 250.0, 500.0, 1000.0], cfg, shared_cap=2,
                              leg_caps={50.0: 3, 100.0: 3, 250.0: 3, 500.0: 3, 1000.0: 26})
    assert len(r[1000.0]) == 12
    assert len(r[1000.0]) >= len(r[500.0])
    assert math.isclose(math.prod(1 / l["side_ask"] for l in r[1000.0]), (1 / .88) ** 12)
    assert v2.combo_ok(r[1000.0], cfg)


def test_1000x_excludes_failed_gates_and_respects_cap_and_conflicts():
    cfg = v2.load_cfg()
    pool = [leg(i) for i in range(8)]
    bad = [leg(20, p=.80), leg(21, ask=.84), leg(22, ask=.96), leg(23)]
    bad[3]["model_gate"] = {"ok": False, "model_p": .94}
    rejected = leg(24)
    rejected["side_first"] = {"status": "rejected"}
    opp = dict(pool[0], side="yes")
    r, _ = v2.build_ladder(pool + bad + [rejected, opp], [500.0, 1000.0], cfg, shared_cap=2)
    tickers = {l["ticker"] for l in r[1000.0]}
    assert not tickers.intersection({l["ticker"] for l in bad + [rejected]})
    assert len(r[1000.0]) == 8
    assert v2.combo_ok(r[1000.0], cfg)
    capped, _ = v2.build_ladder(pool, [500.0, 1000.0], cfg, shared_cap=2,
                                leg_caps={500.0: 4, 1000.0: 6})
    assert len(capped[1000.0]) == 8
    cfg["_kalshi_size_max"] = 6
    limited, _ = v2.build_ladder(pool, [500.0, 1000.0], cfg, shared_cap=2)
    assert len(limited[1000.0]) == 6
