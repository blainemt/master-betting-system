"""Sanity tests for live_gauss_ncaab_v1. Run: python3 -m pytest -q test_model.py  (or python3 test_model.py)"""
import importlib
import model


def st(per, clk, h, a):
    return {"period": per, "clock_sec": clk, "home_score": h, "away_score": a}


def test_t0_deterministic():
    s = st(2, 0, 70, 65)
    assert model.live_p(s, "ML", None, "home") == 1.0
    assert model.live_p(s, "ML", None, "away") == 0.0
    assert model.live_p(s, "TOTAL", 135, "over") == 1.0 and model.live_p(s, "TOTAL", 136, "over") == 0.0
    assert model.live_p(s, "SPREAD", 5, "home") == 1.0 and model.live_p(s, "SPREAD", 6, "home") == 0.0
    assert model.live_p(s, "TEAMTOTAL", 65, "away") == 1.0 and model.live_p(s, "TEAMTOTAL", 66, "away") == 0.0


def test_t0_tie_goes_to_ot():
    s = st(2, 0, 70, 70)
    p = model.live_p(s, "ML", None, "home")
    assert 0.5 < p < 0.7                                    # OT from same family; home offset > 0 (~0.61)
    assert model.live_p(s, "TOTAL", 141, "over") == 1.0 or model.live_p(s, "TOTAL", 141, "over") > 0.99
    assert model.live_p(s, "TOTAL", 150, "over") > 0.2      # OT adds ~19 points


def test_symmetric_tie_half():
    h0 = model.H
    try:
        model.H = 0.0
        for s in (st(1, 1200, 0, 0), st(2, 600, 40, 40), st(3, 300, 70, 70)):
            assert abs(model.live_p(s, "ML", None, "home") - 0.5) < 1e-9
    finally:
        model.H = h0
    p = model.live_p(st(1, 1200, 0, 0), "ML", None, "home")
    assert 0.5 < p < 0.85                                   # tip-off home ML (~0.78) from home offset alone


def test_complements():
    for s in (st(1, 900, 20, 25), st(2, 120, 60, 58), st(4, 200, 80, 80)):
        assert abs(model.live_p(s, "ML", None, "home") + model.live_p(s, "ML", None, "away") - 1) < 1e-9
        assert abs(model.live_p(s, "TOTAL", 140, "over") + model.live_p(s, "TOTAL", 140, "under") - 1) < 1e-12
        for n in range(-10, 11):  # home > n-0.5 and away > (1-n)-0.5 partition integer margins
            assert abs(model.live_p(s, "SPREAD", n, "home") + model.live_p(s, "SPREAD", 1 - n, "away") - 1) < 1e-9
        assert abs(model.live_p(s, "SPREAD", 1, "home") - model.live_p(s, "ML", None, "home")) < 1e-9


def test_monotone_in_line():
    s = st(2, 700, 45, 41)
    for m, sd in (("TOTAL", "over"), ("SPREAD", "home"), ("SPREAD", "away"), ("TEAMTOTAL", "home"), ("TEAMTOTAL", "away")):
        ps = [model.live_p(s, m, n, sd) for n in range(-20, 200)]
        assert all(b <= a + 1e-12 for a, b in zip(ps, ps[1:])), m
        assert all(0.0 <= p <= 1.0 for p in ps)


def test_monotone_in_lead():
    ps = [model.live_p(st(2, 300, 60 + d, 60), "ML", None, "home") for d in range(-15, 16)]
    assert all(b > a for a, b in zip(ps, ps[1:]))


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f(); print("ok", k)
