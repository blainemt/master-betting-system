#!/usr/bin/env python3
import datetime as dt, importlib.util
from pathlib import Path
spec=importlib.util.spec_from_file_location('capture',Path(__file__).with_name('capture.py'));c=importlib.util.module_from_spec(spec);spec.loader.exec_module(c)
D=dt.date(2026,12,2); cut=dt.datetime(2026,12,2,14,tzinfo=dt.timezone.utc)
def event(date,state,ids):
 return {'id':'123','date':date,'status':{'type':{'state':state}},'competitions':[{'competitors':[{'team':{'id':i,'displayName':name}} for i,name in ids]}]}
target=event('2026-12-02T23:00:00Z','pre',[('1','Alphas'),('2','Betas')]);prior=event('2026-12-01T22:00:00Z','post',[('1','Alphas'),('3','Gammas')])
def winner(name):return {'ticker':'KXNCAAMBGAME-26DEC02AB-'+name,'event_ticker':'KXNCAAMBGAME-26DEC02AB','status':'active','yes_sub_title':name,'yes_bid_dollars':'0.49','yes_ask_dollars':'0.51'}
def rung(k):return {'ticker':f'KXNCAAMBSPREAD-26DEC02AB-A{k}','event_ticker':'KXNCAAMBSPREAD-26DEC02AB','status':'active','yes_sub_title':f'Alphas wins by over {k} points','strike_type':'greater','floor_strike':k,'cap_strike':None,'yes_bid_dollars':'0.49','yes_ask_dollars':'0.51'}
games=[{'event_ticker':'KXNCAAMBGAME-26DEC02AB','markets':[winner('Alphas'),winner('Betas')]}]; spreads=[{'event_ticker':'KXNCAAMBSPREAD-26DEC02AB','markets':[rung(.5),rung(3.5)]}]
def select(prev,now=cut):return c.select([target],prev,spreads,games,now,D)[0]
a=select([prior]);assert len(a)==1 and a[0]['spread_team_prior'] and a[0]['p1_yes']<a[0]['p0_yes']
opponent=event('2026-12-01T22:00:00Z','post',[('2','Betas'),('3','Gammas')]); b=select([opponent]);assert len(b)==1 and not b[0]['spread_team_prior'] and b[0]['p1_yes']>b[0]['p0_yes']
assert select([])==[] and select([prior,opponent])==[]
assert select([event('2026-12-01T22:00:00Z','pre',[('1','Alphas'),('3','Gammas')])])==[]
assert select([prior],dt.datetime(2026,12,2,22,tzinfo=dt.timezone.utc))==[]
assert a[0]['ask_no']==1-a[0]['upper']['bid']
print('PASS: asymmetry, coefficient signs, final status, tip cutoff, complementary ask')
