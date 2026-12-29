import copy
from datetime import datetime,timezone
import numpy as np
import pandas as pd
from scripts.dabble_1q_capture import parse,last_pregame,grade
from models.v2.nba_1q.data import extract
from models.v2.nba_1q.features import make_features,FEATURES
from models.v2.nba_1q.train import nb_over,metrics

def test_capture_pregame_and_last_strike():
    now=datetime(2026,10,31,0,tzinfo=timezone.utc)
    fixture=dict(id='g',name='A at B',advertisedStart='2026-10-31T02:00:00Z',markets=[dict(id='m',resultingType='first-quarter-points')],selections=[dict(id='s',name='Test Player first-quarter-points 2.5 over')],prices=[dict(selectionId='s',marketId='m',price=1.9)])
    row=parse({'data':[fixture]},now)[0]; assert row['player']=='Test Player' and row['price']==1.9
    later=dict(row,line=3.5,captured_at='2026-10-31T01:00:00+00:00')
    assert last_pregame([row,later])[0]['line']==3.5
    assert grade([row,later],{('g','Test Player','points'):4})[0]['result']=='hit'
    assert grade([row],{})[0]['result']=='pending'
    fixture['actualStart']='2026-10-30T23:59:00Z'; assert not parse({'data':[fixture]},now)

def sample():
    a=dict(id='1',displayName='Player',position={'abbreviation':'G'})
    plays=[]
    for q,typ,score,clock in [(1,'Jump Shot',3,'11:00'),(1,'Defensive Rebound',0,'10:00'),(2,'Free Throw',1,'9:00')]:
        plays.append(dict(period={'number':q},clock={'displayValue':clock},type={'text':typ},scoringPlay=score>0,scoreValue=score,participants=[{'athlete':{'id':'1'}}],team={'id':'a'}))
    plays.append(dict(period={'number':1},clock={'displayValue':'8:00'},type={'text':'Team Rebound'},text='team rebound',team={'id':'a'}))
    return dict(header={'id':'g','competitions':[{'date':'2025-01-01','status':{'type':{'completed':True}},'competitors':[]}]},boxscore={'players':[{'team':{'id':'a','abbreviation':'A'},'statistics':[{'labels':['MIN','PTS','REB'],'athletes':[{'athlete':a,'starter':True,'stats':['30','4','1']}]}]}]},plays=plays)

def test_pbp_accounting_team_rebounds_and_sub_minutes():
    obj=sample(); obj['plays'].append(dict(period={'number':1},clock={'displayValue':'6:00'},type={'text':'Substitution'},participants=[{'athlete':{'id':'2'}},{'athlete':{'id':'1'}}]))
    r=extract(obj)[0]; assert (r['points'],r['rebounds'],r['derived_points'],r['derived_rebounds'])==(3,1,4,1); assert r['q1_minutes']==6

def test_features_no_current_or_same_day_leakage():
    r=extract(sample())[0]; rows=[]
    for i,date in enumerate(['2024-12-30','2024-12-31','2025-01-01','2025-01-01']): rows.append(dict(r,date=date,game_id=str(i),points=i+1))
    original=make_features(pd.DataFrame(rows)); rows[-2].update(points=999,full_points=999,starter=0,full_minutes=0,q1_minutes=0)
    altered=make_features(pd.DataFrame(rows)); np.testing.assert_allclose(original[FEATURES],altered[FEATURES]); assert original.iloc[-1].feature_max_date=='2024-12-31'

def test_nb_and_metrics():
    p=nb_over(np.full(13,4.),np.arange(.5,13,1),2.4); assert np.all(np.diff(p)<=0); assert np.all((p>=0)&(p<=1)); m=metrics(np.array([0,1]),np.array([.2,.8])); assert abs(m['brier']-.04)<1e-12; assert m['tail_hit']==1
