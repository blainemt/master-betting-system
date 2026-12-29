import importlib
import itertools
import math
from datetime import datetime, timezone
from engine import dabble_less_slips as w


def leg(i,p=.7,game=None):
    return dict(player=f'Player {i}',league='nba',event_id=str(i if game is None else game),market='PROP:player_assists',line=4.5,calibrated=p,model_raw=p,result='win')


def test_deterministic_no_duplicates_and_correlation_constraint():
    rows=[leg(i,.65+i/100,game=i//2) for i in range(16)]
    rows+=[dict(rows[-1],market='PROP:player_threes')]
    a=w.slips(rows);b=w.slips(list(reversed(rows)))
    assert a==b
    for s in a:
        if s['status']=='unavailable':continue
        assert len({r['player'] for r in s['legs']})==s['n']
        assert len({r['event_id'] for r in s['legs']})==s['n']
    assert w.correlation([])['second_same_game_weight_haircut']==1


def test_ev_matches_exhaustive_small_board():
    rows=[leg(i,.61+i/30) for i in range(5)]
    for s in w.slips(rows):
        if s['status']=='unavailable':continue
        n=s['n'];tiers=s['payout_by_misses']
        def ev(ls):
            d=w.distribution([r['calibrated'] for r in ls])
            return sum(p*tiers.get(n-k,0) for k,p in enumerate(d))-1
        assert math.isclose(s['ev_per_dollar'],max(map(ev,itertools.combinations(rows,n))))
        assert math.isclose(s['p_all'],math.prod(r['calibrated'] for r in s['legs']))
        assert math.isclose(sum(s['p_exact_hits'].values()),1)
        assert s['kelly_log_growth']>=-1e-12


def test_eligibility_threshold_and_pregame(monkeypatch):
    # Isolate the local .60 / pregame / payout rules from the shared registry gate, which has
    # failed closed (zero certificates) since 0b54e9545 (Nov 5).
    monkeypatch.setattr(w,'registry_review',lambda rows, now=None:(list(rows),[]))
    r=dict(leg(1),selection='under',venue='Dabble',model_prob=.59,market_nv=None,fair_prob=None,
           shown_at='2026-10-29T10:00:00+00:00',start_utc='2026-10-29T20:00:00+00:00',dabble_line=4.5,venue_price=100,dabble_other_side=100)
    params=dict(blend={},platt={});q={('nba','PROP:player_assists')}
    assert not w.pool([r],q,params=params)[0]
    r['model_prob']=.60
    assert len(w.pool([r],q,params=params)[0])==1
    assert not w.pool([r],q,datetime(2026,10,29,21,tzinfo=timezone.utc),params)[0]
    assert not w.pool([dict(r,dabble_other_side=None)],q,params=params)[0]
    assert not w.pool([r],set(),params=params)[0]


def test_pool_registry_fails_closed_without_certificate():
    r=dict(leg(1),selection='under',venue='Dabble',model_prob=.60,market_nv=None,fair_prob=None,
           shown_at='2026-10-29T10:00:00+00:00',start_utc='2026-10-29T20:00:00+00:00',dabble_line=4.5,venue_price=100,dabble_other_side=100)
    out,excluded=w.pool([r],{('nba','PROP:player_assists')},params=dict(blend={},platt={}))
    assert out==[] and any(k.startswith('registry:') for k in excluded)


def test_training_excludes_future_grades():
    rows=[dict(date='2026-10-21',result='win',graded_at='2026-10-23T00:00:00+00:00')]
    assert w.training(rows,'2026-10-22')==[]
    assert w.training(rows,'2026-10-24')==rows


def test_daily_plan_adds_key_without_changing_combo(tmp_path,monkeypatch):
    import json
    import sys
    from scripts import daily_plan as plan
    monkeypatch.setattr(plan,'list_a',lambda *a:[])
    monkeypatch.setattr(plan,'list_b',lambda *a:[])
    monkeypatch.setattr(plan,'combo_max_hit',lambda *a:(None,'unchanged'))
    monkeypatch.setattr(plan,'combo',lambda *a,**kw:None)
    paper={'slips':[],'source':'test','candidate_legs':0,'correlation':{'policy':'test'}}
    monkeypatch.setattr(w,'recommend',lambda *a:paper)
    target=tmp_path/'plan.json'
    monkeypatch.setattr(sys,'argv',['daily_plan','--date','2026-10-29','--out',str(target)])
    plan.main()
    output=json.loads(target.read_text())
    assert output['combo'] is None
    assert output['dabble_less_slips']==paper
    # registry_rejected / probability_status were added by the shared registry gate (0b54e9545, Nov 5).
    assert set(output)=={'registry_rejected','probability_status','date','generated_at','list_a_soft','list_b_gaps','combo','combo_best_ev','combo_max_legs','combo_policy_note','combo_max_hit','combo_max_hit_note','counts','dabble_less_slips'}
    assert output['registry_rejected']==[]
    # Heading renamed from 'Dabble Less slips (PAPER only)' by the shared registry gate (0b54e9545, Nov 5).
    assert '## Dabble Less slips (shared registry; independence scenarios only)' in target.with_suffix('.md').read_text()
