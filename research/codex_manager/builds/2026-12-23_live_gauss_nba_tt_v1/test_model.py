"""Sanity tests for live_gauss_nba_tt_v1. Run: python3 test_model.py"""
import model


def st(per, clk, h, a):
    return {"period": per, "clock_sec": clk, "home_score": h, "away_score": a}


def test_t0_deterministic_non_tie():
    s = st(4, 0, 115, 108)
    assert model.live_p(s, "TEAMTOTAL", 115, "home") == 1.0
    assert model.live_p(s, "TEAMTOTAL", 116, "home") == 0.0
    assert model.live_p(s, "TEAMTOTAL", 108, "away") == 1.0
    assert model.live_p(s, "TEAMTOTAL", 109, "away") == 0.0


def test_t0_tie_goes_to_ot():
    s = st(4, 0, 110, 110)
    # Tied at end of regulation -> OT adds ~12 pts per team, so > 110.5 is virtually certain
    assert model.live_p(s, "TEAMTOTAL", 111, "home") > 0.99
    assert model.live_p(s, "TEAMTOTAL", 111, "away") > 0.99
    assert 0.1 < model.live_p(s, "TEAMTOTAL", 122, "home") < 0.9


def test_seconds_remaining_nba_clock():
    assert model.seconds_remaining(1, 720) == 2880.0
    assert model.seconds_remaining(1, 0) == 2160.0
    assert model.seconds_remaining(2, 720) == 2160.0
    assert model.seconds_remaining(3, 360) == 1080.0
    assert model.seconds_remaining(4, 300) == 300.0
    assert model.seconds_remaining(4, 0) == 0.0
    assert model.seconds_remaining(5, 300) == 300.0
    assert model.seconds_remaining(6, 120) == 120.0


def test_symmetric_when_h_zero():
    h0 = model.H
    try:
        model.H = 0.0
        for s in (st(1, 720, 0, 0), st(2, 360, 45, 45), st(4, 120, 100, 100), st(5, 300, 110, 110)):
            ph = model.live_p(s, "TEAMTOTAL", 115, "home")
            pa = model.live_p(s, "TEAMTOTAL", 115, "away")
            assert abs(ph - pa) < 1e-12
    finally:
        model.H = h0


def test_monotone_in_line_and_score():
    s = st(2, 600, 35, 33)
    ps = [model.live_p(s, "TEAMTOTAL", ln, "home") for ln in range(90, 141, 5)]
    assert all(a >= b for a, b in zip(ps, ps[1:]))
    ps_sc = [model.live_p(st(3, 360, hs, 70), "TEAMTOTAL", 115, "home") for hs in range(60, 91, 5)]
    assert all(a <= b for a, b in zip(ps_sc, ps_sc[1:]))


def test_rejects_other_markets_and_bad_inputs():
    s = st(1, 720, 0, 0)
    for m in ("ML", "SPREAD", "TOTAL"):
        try:
            model.live_p(s, m, 110, "home")
            raise AssertionError(f"should reject {m}")
        except ValueError:
            pass
    try:
        model.live_p(s, "TEAMTOTAL", 110, "over")
        raise AssertionError("should reject side=over")
    except ValueError:
        pass
    try:
        model.live_p(s, "TEAMTOTAL", None, "home")
        raise AssertionError("should reject line=None")
    except ValueError:
        pass


def test_bounds():
    for s in (st(1, 720, 0, 0), st(4, 60, 102, 102), st(4, 0, 100, 100), st(5, 10, 115, 114)):
        for side in ("home", "away"):
            for ln in (80, 110, 120, 150):
                p = model.live_p(s, "TEAMTOTAL", ln, side)
                assert 0.0 <= p <= 1.0


if __name__ == "__main__":
    fns = [v for k, v in list(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
    print(f"OK: {len(fns)} tests passed")
