import numpy as np
import pandas as pd
import pytest
from engine.market import loo_consensus, outlier_bets, no_vig
from engine.harness import evaluate_bets
from engine.blend import trust_probability
from engine.calibrate import BetaCalibration
from engine import registry
from models.lab.kalshi_alt import fair_probability


def fixture_quotes():
    return pd.DataFrame(dict(event_id=['e']*4,market=['player_points']*4,pid=['p']*4,
        line=[10.5]*4,season=[2025]*4,y=[1]*4,book=list('abcd'),
        over_dec=[3.,2.,2.,2.],under_dec=[1.5,2.,2.,2.],p_over_nv=[1/3,.5,.5,.5]))


def test_loo_excludes_own_book():
    d=fixture_quotes(); assert loo_consensus(d).iloc[0]==.5
    d.loc[0,'p_over_nv']=.9; assert loo_consensus(d).iloc[0]==.5


def test_outlier_max_edge():
    b=outlier_bets(fixture_quotes(),.03)
    assert len(b)==1 and b.iloc[0].book=='a' and b.iloc[0].side
    assert b.iloc[0].edge==pytest.approx(.5)


def test_offstrike_monotone():
    ps=[fair_probability('nba','PROP:player_points',x,10.5,.5,10)[0] for x in [8.5,10.5,12.5]]
    assert ps[0]>ps[1]>ps[2]


def test_roi_arithmetic():
    d=pd.DataFrame(dict(event_id=['a','b'],season=[2024,2025],win=[True,False],price=[3.,2.]))
    r=evaluate_bets(d)
    assert r['roi']==.5 and r['hit']==.5 and r['roi_2025plus']==-1
    assert r['implied']==pytest.approx((1/3+1/2)/2)


def test_registry_frozen(tmp_path,monkeypatch):
    monkeypatch.setattr(registry,'REGISTRY',tmp_path/'registry.jsonl')
    f=tmp_path/'forecast'; f.write_text('first')
    registry.register('m','1',{'a':1},f)
    assert registry.verify('m','1')
    before=registry.REGISTRY.read_bytes()
    registry.register('m','1',{'a':1},f)
    assert registry.REGISTRY.read_bytes()==before
    f.write_text('second')
    assert not registry.verify('m','1')
    with pytest.raises(ValueError): registry.register('m','1',{'a':1},f)
    assert registry.REGISTRY.read_bytes()==before


def test_zero_weight_is_market():
    assert np.allclose(trust_probability([.2,.7],[.9,.1],0),[.2,.7])


def test_beta_identity_calibrated():
    p=np.repeat(np.arange(1,10)/10,100)
    y=np.concatenate([np.r_[np.ones(k*10),np.zeros(100-k*10)] for k in range(1,10)])
    model=BetaCalibration().fit(p,y)
    assert np.allclose(model.predict(p),p,atol=.01)


def test_power_no_vig():
    assert float(no_vig(2.,2.,'power'))==pytest.approx(.5)


def test_harness_guards():
    import numpy as np, pandas as pd
    from engine import harness
    # identical outcomes in a tiny cell: never significant
    b = harness.bootstrap(['g1', 'g1', 'g2'], [0.9, 0.9, 0.9])
    assert b['p'] == 1.0 and b['ci'] == [None, None]
    # p-value never exactly 0
    g = [f'g{i}' for i in range(50)]
    b = harness.bootstrap(g, np.linspace(1, 2, 50))
    assert b['p'] > 0
    t, dropped = harness.training_guard(pd.DataFrame({'opportunity': [0, 12, None, 30]}))
    assert dropped == 2 and len(t) == 2
    assert harness.tail_coverage([1, 2, 3, 10], [0, 0, 0, 0], [5, 5, 5, 5])['flag'] == 'too_tight'


def test_no_vig_defaults_to_power():
    from engine.market import no_vig as nv
    assert float(nv(1.25,4.0))==pytest.approx(float(nv(1.25,4.0,'power')))
    assert float(nv(1.25,4.0))!=pytest.approx(float(nv(1.25,4.0,'proportional')),abs=1e-4)
    p=float(nv(1.25,4.0))
    assert 0<p<1
