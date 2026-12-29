"""Offline tests for ladder.py / flip_no.py with fixtures (no network). python3 -m pytest -q test_ladder.py  or  python3 test_ladder.py"""
import os,sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import ladder,flip_no
def L(t,side,ask,bid,mp,k,player='Jalen Suggs',size=200,lg='nba',ser='KXNBAREB',**kw):
    d=dict(t=t,side=side,ask=ask,bid=bid,model_p=mp,k=k,player=player,game='ORLDAL',lg=lg,ser=ser,ask_size=size,status='active',off_status='not listed',espn_status='not listed',snap_status='not listed',fc_status='Not listed',team='ORL',fee=0.01,proj_min=32.0); d.update(kw); return d
# Suggs rebounds ladder: model says he gets ~1-2 rebounds
SUGGS=[
 L('REB-1','yes',0.93,0.92,0.95,1),               # YES 1+ : policy 0.905, model .95
 L('REB-2','yes',0.60,0.58,0.62,2),               # YES floor
 L('REB-4','yes',0.25,0.23,0.18,4),               # the 25c YES that sat at 1 rebound (model 18%)
 L('REB-5','no',0.88,0.86,0.93,5,yes_ask=0.14),    # NO 5+ : policy 0.865
 L('REB-6','no',0.94,0.92,0.97,6,yes_ask=0.07),    # NO 6+ : policy 0.925  <- highest
]
def test_ladder_picks_highest_policy_probability():
    c=ladder.pick(SUGGS); assert c['t']=='REB-6' and abs(c['ladder_p']-0.925)<1e-9 and c['ladder_hit_target']
def test_one_leg_per_player_market_one_side():
    out=ladder.reduce(SUGGS+[dict(x,player='Franz Wagner',t=x['t']+'W') for x in SUGGS]); assert len(out)==2 and {o['side'] for o in out}=={'no'}
def test_legacy_pick_differs_and_is_counted():
    legacy=lambda g:max(g,key=lambda l:l['model_p'])        # legacy: highest model p -> REB-6 too; use a legacy that takes model p within ask<=.94 band
    legacy2=lambda g:max([l for l in g if l['side']=='yes'],key=lambda l:l['model_p'])
    ch=ladder.changed_vs_legacy(SUGGS,legacy2); assert ch and ch[0][2]=='REB-6' and ch[0][1]=='REB-1'
def test_wide_spread_or_thin_size_not_chosen():
    legs=[dict(x) for x in SUGGS]; legs[4]['bid']=0.80      # 14c spread on the best NO
    assert ladder.pick(legs)['t']=='REB-1'
    legs=[dict(x) for x in SUGGS]; legs[4]['ask_size']=3
    assert ladder.pick(legs)['t']=='REB-1'
def test_yes_guards_and_model_agreement():
    legs=[L('Y95','yes',0.96,0.95,0.99,1)]; assert ladder.pick(legs) is None                      # NBA YES >= 0.95
    legs=[L('Y20','yes',0.20,0.19,0.30,3)]; assert ladder.pick(legs) is None                      # YES < 0.25
    legs=[L('N','no',0.90,0.89,0.80,5,yes_ask=0.11)]; assert ladder.pick(legs) is None            # model below policy p
def test_questionable_excluded_and_nhl_yes_excluded():
    assert ladder.pick([L('Q','no',0.9,0.89,0.95,5,fc_status='Questionable',yes_ask=0.1)]) is None
    assert ladder.pick([L('H','yes',0.8,0.79,0.9,1,lg='nhl',ser='KXNHLPTS')]) is None
def test_below_target_is_flagged_not_dropped():
    c=ladder.pick([L('M','yes',0.70,0.69,0.80,2)]); assert c['t']=='M' and not c['ladder_hit_target']
def test_no_ask_size_in_pool_skips_ladder():
    legs=[{k:v for k,v in x.items() if k!='ask_size'} for x in SUGGS]; assert ladder.reduce(legs)==legs
# ---- flip_no
def test_flip_no_candidate_requirements():
    ok,_=flip_no.is_flip_no(SUGGS[3]); assert ok
    assert not flip_no.is_flip_no(dict(SUGGS[3],model_p=0.84))[0]                                 # <85%
    assert not flip_no.is_flip_no(dict(SUGGS[3],proj_min=20.0))[0]                                # not a starter
    assert not flip_no.is_flip_no(dict(SUGGS[3],espn_status='Questionable'))[0]
    assert not flip_no.is_flip_no(dict(SUGGS[1]))[0]                                              # YES leg is not a flip
    assert not flip_no.is_flip_no(dict(SUGGS[3],yes_ask=0.40))[0]                                 # YES priced above 25c
def test_flip_no_uses_no_ask_policy_not_cal_p():
    c=flip_no.tag_flip_legs([dict(SUGGS[3],cal_p=0.99)])[0]; assert c['tag']=='flip_no' and abs(c['cal_use']-(0.88-0.015))<1e-9 and c['ask']==0.88
def test_flip_yes_ask_derived_from_no_bid():
    l=dict(SUGGS[3]); l.pop('yes_ask'); assert abs(flip_no.yes_ask_of(l)-0.14)<1e-9
if __name__=='__main__':
    n=0
    for k,v in list(globals().items()):
        if k.startswith('test_'): v(); n+=1
    print(n,'tests passed')

def test_nhl_no_high_ask_haircut():
    import ladder
    assert abs(ladder.policy_p(dict(ask=0.95,side='no',lg='nhl'))-0.845)<1e-9
    assert abs(ladder.policy_p(dict(ask=0.89,side='no',lg='nhl'))-0.875)<1e-9
