"""Leakage and semantic checks for research-only intensity hypotheses."""
import copy
import numpy as np
import pandas as pd
import pytest
from engine.matchup.intensity import components,decay,enabled,annotate_research,pt_date,role,sensitivity
from scripts.matchup_G_eval import fit,bootstrap

def sample():
 g=dict(sport='nba',game='x',date='2026-10-30',home='LAL',away='GS',season=2027,national=1,home_spread=-4,market_total=224)
 ref=dict(pairs=[dict(teams=['LAL','GS'],weight=.8)],divisions=[['LAL','GS','LAC']])
 h=[dict(g,game='old',date='2025-10-30',season=2026,home_score=100,away_score=125,postseason=True)]
 return g,ref,h

def test_same_day_and_future_outcomes_cannot_change_components():
 g,ref,h=sample();before=components(g,h,ref)
 noisy=[dict(g,home_score=0,away_score=200,postseason=True),dict(g,date='2026-11-01',home_score=200,away_score=0,postseason=True)]
 assert components(g,h+noisy,ref)==before
 future=copy.deepcopy(g);future.update(home_score=900,away_score=0,technicals=30)
 assert components(future,h,ref)==before
 assert before['history_max']<g['date']

def test_home_sign_and_missing_coverage():
 g,ref,h=sample();c=components(g,h,ref)
 assert c['implied_home']==114 and c['implied_away']==110
 g['national']=None;g['home_spread']=None;c=components(g,h,ref)
 assert set(c['missing'])=={'national','close'} and c['implied_home'] is None
 assert c['coverage']==5/7

def test_score_heavy_neutral_shrink_and_pair_order():
 g,ref,h=sample();a=components(g,h,ref);g['home'],g['away']=g['away'],g['home'];b=components(g,h,ref)
 assert a['rivalry']==b['rivalry'] and a['score']==b['score'] and 0<a['score']<=.25

def test_date_boundary_is_PT_not_UTC_or_host():
 assert pt_date('2026-10-31T02:00:00Z')=='2026-10-30'
 with pytest.raises(ValueError):pt_date('2026-10-30T20:00:00')
 with pytest.raises(ValueError):decay('2026-10-30','2026-10-30')

def test_role_and_sensitivity_ignore_current_game():
 h=[dict(date='2026-10-28',minutes=36,full=30,rate=30/36,high=0)]*20
 assert role(h,'2026-10-30','nba','points')=='star'
 a=sensitivity(h,h,'2026-10-30','minutes');h.append(dict(date='2026-10-30',minutes=0,full=100,rate=500,high=1))
 assert role(h,'2026-10-30','nba','points')=='star'
 assert sensitivity(h,h,'2026-10-30','minutes')==a
 assert role([],'2026-10-30','nba','points')=='unknown'

def test_flag_defaults_off_and_never_changes_probability(monkeypatch):
 monkeypatch.delenv('INTENSITY_LAYER',raising=False);assert not enabled()
 leg={'model_prob':.91,'eligible':False};assert annotate_research(leg,{},'2026-10-30')==leg
 monkeypatch.setenv('INTENSITY_LAYER','1');out=annotate_research(leg,{'history_max':'2026-10-29'},'2026-10-30');assert out['model_prob']==.91 and not out['eligible']
 with pytest.raises(ValueError):annotate_research(leg,{'history_max':'2026-10-30'},'2026-10-30')

def test_fit_never_reads_test_labels_and_rejects_training_overlap():
 tr=pd.DataFrame(dict(date=['2026-09-01']*40,p=[.7]*40,y=[0,1]*20,rivalry=[0,1]*20))
 te=pd.DataFrame(dict(cut=['2026-10-01']*2,p=[.7]*2,y=[0,1],rivalry=[0,1]))
 a=fit(tr,te,['rivalry'],'2026-10-01')[0];te.y=1-te.y
 assert np.array_equal(a,fit(tr,te,['rivalry'],'2026-10-01')[0])
 tr.loc[0,'date']='2026-10-01'
 with pytest.raises(AssertionError):fit(tr,te,['rivalry'],'2026-10-01')

def test_paired_cluster_draws_exact_zero_and_deterministic():
 a=np.array([[0,0,10],[0,0,5]],float);r=bootstrap(a)
 assert r['draws']==5000 and r['games']==2 and r['brier_ci']==[0,0] and r==bootstrap(a)

def test_broadcast_stream_is_not_marquee_and_away_favorite_sign():
 from scripts.matchup_G_data import espn_event,ROOT
 event={'id':'a','date':'2026-10-30T23:00:00Z','season':{'year':2027,'type':2},'competitions':[{'competitors':[{'team':{'id':'1','abbreviation':'LAL'},'homeAway':'home','score':'0'},{'team':{'id':'2','abbreviation':'GS'},'homeAway':'away','score':'0'}],'broadcasts':[{'market':'national','names':['ESPN+']}],'odds':[{'details':'GS -4.5','spread':-4.5,'overUnder':225.5}]}]}
 a=espn_event(event,'nba',ROOT/'example.json');assert a['national']==0 and a['broadcast_national_tag']==1 and a['home_spread']==4.5
 event['competitions'][0]['broadcasts'][0]['names']=['ESPN'];assert espn_event(event,'nba',ROOT/'example.json')['national']==1

def test_outcome_analysis_is_not_a_pregame_feature_and_ties_do_not_add_lead_changes():
 from engine.matchup.intensity import GROUPS
 from scripts.matchup_G_pbp import score_path
 assert not set(['technicals','lead_changes','late_close','actual','minutes']).intersection(sum(GROUPS.values(),[]))
 r=score_path([(0,0,0),(.3,2,0),(.4,2,2),(.5,2,4),(.95,6,4)])
 assert r['lead_changes']==2 and r['late_close']==1
