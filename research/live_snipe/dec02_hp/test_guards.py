"""Offline tests for guards.py (no network, no Kalshi). Run: python3 -m pytest -q test_guards.py  (or python3 test_guards.py)"""
import os,json,time,tempfile,sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import guards as g
def leg(t='KXNBAPTS-26DEC02SACPHX-PHXJGREEN4-10',p='Jalen Green',team='PHX',sp='nba',side='yes',ask=0.80,**k): return dict(ticker=t,leg=p,team=team,sport=sp,side=side,ask=ask,**k)
# ---- 1 injury guard
BASE={'devin booker':None}
TEAM={'jalen green':'PHX','devin booker':'PHX','dillon brooks':'PHX','de aaron fox':'SAC'}
def test_new_out_player_dropped():
    kept,d=g.injury_guard([leg(),leg(t='B',p='De\'Aaron Fox',team='SAC')],BASE,{'jalen green':'Out'},TEAM)
    assert [x['team'] for x in kept]==['SAC'] and d[0][0]=='jalen green'
def test_new_teammate_flag_drops_team_legs():
    kept,d=g.injury_guard([leg(p='Devin Booker',t='X'),leg(p='Dillon Brooks',t='Y')],BASE,{'jalen green':'Out'},TEAM)
    assert kept==[] and all('teammate' in r for _,r in d)
def test_flag_already_in_snapshot_is_not_new():
    kept,d=g.injury_guard([leg(p='Devin Booker')],{'jalen green':'Out'},{'jalen green':'Out'},TEAM)
    assert len(kept)==1 and not d
def test_status_worsening_is_new():
    assert g.new_flags({'a':'Questionable'},{'a':'Out'})=={'a':'Out'}
def test_questionable_and_doubtful_count():
    for s in('Questionable','Doubtful','Out','Day-To-Day'): assert g.is_flag(s)
    for s in('Available','Active','Probable','not listed',None): assert not g.is_flag(s)
def test_non_nba_nhl_legs_untouched():
    kept,d=g.injury_guard([leg(sp='cbb',p='x',team='x')],BASE,{'x':'Out'},{'x':'x'}); assert len(kept)==1
def test_pull_failure_raises():
    def bad(u): raise RuntimeError('boom')
    try: g.fetch_injuries(bad); assert False
    except g.InjuryPullError: pass
def test_pull_ok_and_stale_refused():
    j={'injuries':[{'injuries':[{'athlete':{'displayName':'Jalen Green'},'status':'Out'}]}]}
    p=g.fetch_injuries(lambda u:j,now=lambda:1000.0); assert p['status']['jalen green']=='Out'
    assert g.assert_pull_fresh(p,now=1100.0)
    try: g.assert_pull_fresh(p,now=1121.0); assert False
    except g.InjuryPullError: pass
def test_empty_or_missing_pull_refused():
    for bad in (None,{'status':{},'fetched_at':time.time()}):
        try: g.assert_pull_fresh(bad); assert False
        except g.InjuryPullError: pass
# ---- 2 price guard
def test_nba_yes_095_rejected_and_below():
    assert not g.price_ok(leg(ask=0.96,side='yes'))[0] and not g.price_ok(leg(ask=0.95))[0]
    assert g.price_ok(leg(ask=0.94))[0]
def test_live_ask_counts():
    assert not g.price_ok(dict(leg(ask=0.90),ask_at_place=0.96))[0]
def test_yes_under_25_rejected_any_sport():
    assert not g.price_ok(leg(sp='cbb',ask=0.20))[0]
def test_no_side_and_cbb_high_yes_ok():
    assert g.price_ok(leg(side='no',ask=0.97))[0] and not g.price_ok(leg(sp='cbb',ask=0.96))[0]
def test_env_vars_cannot_bypass_only_force_high_yes_which_logs(monkeypatch=None):
    d=tempfile.mkdtemp()
    for k in('MINPCT','MINQ','EVMIN','FORCE','ALLOW_HIGH_YES'): os.environ[k]='1'
    os.environ.pop('FORCE_HIGH_YES',None)
    assert not g.price_ok(leg(ask=0.96),log_dir=d)[0]
    os.environ['FORCE_HIGH_YES']='1'
    ok,why=g.price_ok(leg(ask=0.96),log_dir=d); os.environ.pop('FORCE_HIGH_YES')
    assert ok and why.startswith('FORCED') and 'YES ask' in open(os.path.join(d,'force_high_yes.log')).read()
    for k in('MINPCT','MINQ','EVMIN','FORCE','ALLOW_HIGH_YES'): os.environ.pop(k,None)
# ---- 3 quote floor
def test_default_policy_is_40pct():
    p=g.quote_policy({},0); assert p['minpct']==0.40 and not p['lowered']
    assert g.quote_ok(14,100,p)==['pct<0.40'] and g.quote_ok(50,100,p)==[]
def test_lowered_minpct_requires_explicit_minq():
    try: g.quote_policy({'MINPCT':'0.05'},60); assert False
    except g.GuardError as e: assert 'MINQ' in str(e)
def test_lowered_minpct_requires_wait():
    try: g.quote_policy({'MINPCT':'0.05','MINQ':'700'},10); assert False
    except g.GuardError as e: assert 'wait' in str(e)
def test_llA_replay_blocked():
    # LLa: posted 2559.5, first quote 357x (14%), MINPCT 0.05, no MINQ -> must not even start
    try: g.quote_policy({'MINPCT':'0.05'},55); assert False
    except g.GuardError: pass
    p=g.quote_policy({'MINPCT':'0.05','MINQ':'700'},55)
    assert 'quote mult<MINQ' in g.quote_ok(357,2559.5,p)
def test_minq_applies_even_with_default_pct():
    p=g.quote_policy({'MINQ':'500'},0); assert 'quote mult<MINQ' in g.quote_ok(334,500,p)
def test_shop_requires_time_and_two_quotes():
    p=g.quote_policy({'MINPCT':'0.05','MINQ':'300'},45)
    assert not g.ready_to_accept(5,['a','b'],1,p)      # too early
    assert not g.ready_to_accept(40,['a'],1,p)         # only one quote
    assert not g.ready_to_accept(40,['a','a'],1,p)     # same quote twice
    assert not g.ready_to_accept(40,['a','b'],0,p)     # nothing acceptable
    assert g.ready_to_accept(40,['a','b'],1,p)
def test_default_mode_accepts_first_ok():
    p=g.quote_policy({},0); assert g.ready_to_accept(0,['a'],1,p) and not g.ready_to_accept(99,['a'],0,p)
def test_minshop_cannot_go_below_30():
    assert g.quote_policy({'MINPCT':'0.1','MINQ':'100','MINSHOP':'1'},45)['shop_wait']==30
# ---- 4 duplicate leg set
def _placed(d,tag,legs): json.dump(dict(legs=legs),open(os.path.join(d,f'placed_{tag}.json'),'w'))
def test_duplicate_set_refused_and_overlap_reported():
    d=tempfile.mkdtemp(); A=[leg(t=f'T{i}') for i in range(5)]; _placed(d,'Aa',A)
    try: g.dup_check(list(reversed(A)),d); assert False
    except g.DuplicateLegSet: pass
    assert g.dup_check(A[:2]+[leg(t='N1')],d)==2
    assert g.leg_set_hash(A)==g.leg_set_hash(list(reversed(A)))
    assert g.leg_set_hash(A)!=g.leg_set_hash([dict(x,side='no') for x in A])
def test_pre_rfq_pipeline():
    d=tempfile.mkdtemp(); L=[leg(t='A',p='Jalen Green'),leg(t='B',p='Devin Booker',ask=0.96),leg(t='C',p='De\'Aaron Fox',team='SAC'),leg(t='D',p='Z',team='SAC',ask=0.2)]
    kept,rep=g.pre_rfq(L,{},{'status':{'jalen green':'Out'}},TEAM,d)
    assert [x['ticker'] for x in kept]==['C'] and len(rep['price_dropped'])==2 and rep['inj_dropped'][0][0]=='jalen green'
# ---- integration (offline): place2.py refuses before any network call when the quote floor is mis-set
import subprocess
def _run(env,*a):
    e=dict(os.environ); [e.pop(k,None) for k in('MINPCT','MINQ','MINSHOP','EVMIN')]; e.update(env)
    return subprocess.run([sys.executable,os.path.join(os.path.dirname(os.path.abspath(__file__)),'place2.py'),*a],capture_output=True,text=True,timeout=60,cwd=os.path.dirname(os.path.abspath(__file__)),env=e)
def test_place2_refuses_lowered_minpct_without_minq():
    r=_run({'MINPCT':'0.05'},'--wait','55','NOPEa'); assert r.returncode==5 and 'MINQ' in r.stdout
def test_place2_refuses_lowered_minpct_short_wait():
    r=_run({'MINPCT':'0.05','MINQ':'700'},'--wait','10','NOPEa'); assert r.returncode==5 and 'wait' in r.stdout
def test_wiring_present():
    src=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'place2.py')).read()
    for s in('guards.quote_policy','guards.ready_to_accept','guards.fetch_injuries','guards.injury_guard','guards.price_ok','guards.dup_check','guards.assert_pull_fresh'): assert s in src
    for f in('build2.py','build3.py','build4.py','rfq.py'): assert 'guards.run_pre_rfq' in open(os.path.join(os.path.dirname(os.path.abspath(__file__)),f)).read() or f=='x'

if __name__=='__main__':
    n=0
    for k,v in list(globals().items()):
        if k.startswith('test_'): v(); n+=1
    print(n,'tests passed')
