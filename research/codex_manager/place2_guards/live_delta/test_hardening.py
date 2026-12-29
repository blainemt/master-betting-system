import importlib.util,os,math,pytest
spec=importlib.util.spec_from_file_location('g',os.path.join(os.path.dirname(__file__),'guards.py')); g=importlib.util.module_from_spec(spec); spec.loader.exec_module(g)
L=lambda ask,sp='nba',side='yes':dict(ticker='T',leg='X',team='A',sport=sp,side=side,ask=ask)
@pytest.mark.parametrize('sp',['nba','nhl','cbb','nfl'])
def test_yes_95_all_sports(sp):
    assert not g.price_ok(L(0.95,sp))[0] and not g.price_ok(L(0.99,sp))[0] and g.price_ok(L(0.949,sp))[0]
def test_force_cannot_bypass_95(monkeypatch,tmp_path):
    monkeypatch.setenv('FORCE_HIGH_YES','1'); assert not g.price_ok(L(0.96),log_dir=str(tmp_path))[0]
def test_no_side_unaffected(): assert g.price_ok(L(0.97,side='no'))[0]
@pytest.mark.parametrize('v',['0','0.05','-1','0.4','nan'])
def test_minpct_cannot_lower(v):
    p=g.quote_policy({'MINPCT':v},0); assert p['minpct']==0.60 and not p['lowered']
    assert g.quote_ok(59,100,p)==['pct<0.60'] and g.quote_ok(60,100,p)==[]
def test_minpct_can_raise(): assert g.quote_policy({'MINPCT':'0.8'},0)['minpct']==0.8
def test_default_floor(): assert g.quote_policy({},0)['minpct']==0.60
def test_minq_still_enforced(): p=g.quote_policy({'MINQ':'300'},0); assert 'quote mult<MINQ' in g.quote_ok(200,100,p)
def test_ready_when_ok_no_shop_wait(): p=g.quote_policy({'MINPCT':'0.01'},0); assert g.ready_to_accept(0,set(),1,p)
def test_no_network_in_guards():
    t=open(os.path.join(os.path.dirname(__file__),'guards.py')).read()
    assert 'PUT' not in t and 'kq' not in t
