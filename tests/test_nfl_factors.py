import numpy as np
from nfl_factors.engine import Offset, devig, dec, choose, profits
from nfl_factors.venues import venue, miles

def test_devig_and_dec():
    assert abs(devig(-110, -110) - 0.5) < 1e-12
    assert abs(dec(150) - 2.5) < 1e-12 and abs(dec(-200) - 1.5) < 1e-12

def test_offset_null_feature_returns_market():
    rng = np.random.default_rng(0); p0 = rng.uniform(.3, .7, 2000); y = (rng.uniform(size=2000) < p0).astype(float)
    m = Offset(20., False).fit(np.zeros((2000, 1)), y, p0)
    assert np.allclose(m.predict(np.zeros((5, 1)), p0[:5]), p0[:5])

def test_choose_requires_gate_and_ev():
    side, ps, qs, ds = choose(np.array([.56, .52, .40]), np.array([.5, .5, .5]), np.array([1.91] * 3), np.array([1.91] * 3), .03)
    assert list(side) == [1, 0, -1]
    pr = profits(side, np.array([1., 1., 1.]), np.array([False] * 3), ds)
    assert abs(pr[0] - .91) < 1e-9 and pr[1] == 0 and pr[2] == -1

def test_venues():
    assert 2000 < miles(venue('SEA00'), venue('NYC01')) < 2500
    assert venue('BUF01')[2] == 'America/Toronto'
