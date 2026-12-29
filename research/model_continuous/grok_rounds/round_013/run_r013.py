#!/usr/bin/env python3
"""Grok round 013: falsify r010's watch item 'last-hour drift toward favorites in the top band' with a WITHIN-LEG design on the
r012 disjoint quote-log legs (tickers never in forward_tracker/log.jsonl), Dec 3-10 PT (EXPOSED).
For each (ticker, side): LATE = snapshot with 5<=minutes_to_tip<=60 closest to 30; EARLY = snapshot with 90<=minutes_to_tip<=180 closest to 120.
Read-only: quote_time_log parquet, forward_tracker log.jsonl/results.jsonl, public Kalshi GETs. Writes only --out."""
import argparse, json, time, glob, urllib.request
from datetime import datetime
import numpy as np, pandas as pd
F='/workspace/master-betting/research/forward_tracker/'; Q='/workspace/master-betting/research/model_continuous/quote_time_log/log/'
KAL='https://api.elections.kalshi.com/trade-api/v2'
ap=argparse.ArgumentParser(); ap.add_argument('--from',dest='f',required=True); ap.add_argument('--to',required=True); ap.add_argument('--out',required=True); a=ap.parse_args()
d0=datetime.fromisoformat(a.f).date(); d1=datetime.fromisoformat(a.to).date()
cols=['snapshot_ts_utc','sport','market_type','event_ticker','ticker','side','game_key','game_date_pt','bid','ask','minutes_to_tip']
fr=[]
for p in sorted(glob.glob(Q+'snap_*.parquet')):
    z=pd.read_parquet(p,columns=cols); z=z[(z.minutes_to_tip>=5)&(z.minutes_to_tip<=180)]
    z=z[pd.to_datetime(z.game_date_pt).dt.date.between(d0,d1)]
    if len(z): fr.append(z)
S=pd.concat(fr)
trk=set()
with open(F+'log.jsonl') as fh:
    for ln in fh:
        i=ln.find('"ticker":"')
        if i>=0: trk.add(ln[i+10:ln.find('"',i+10)])
S=S[~S.ticker.isin(trk)&S.bid.notna()&S.ask.notna()&(S.bid>0)]
S['sp']=((S.ask-S.bid)*100).round(); S=S[(S.sp>=1)&(S.sp<=15)]; S['mid']=(S.ask+S.bid)/2
L=S[(S.minutes_to_tip<=60)].assign(dd=lambda z:(z.minutes_to_tip-30).abs()).sort_values('dd').groupby(['ticker','side'],as_index=False).first()
E=S[(S.minutes_to_tip>=90)].assign(dd=lambda z:(z.minutes_to_tip-120).abs()).sort_values('dd').groupby(['ticker','side'],as_index=False).first()
M=L.merge(E[['ticker','side','mid','ask','bid','sp','minutes_to_tip']],on=['ticker','side'],suffixes=('','_e'))
res={}
for ln in open(F+'results.jsonl'):
    try: r=json.loads(ln)
    except ValueError: continue
    if r.get('result') in ('yes','no'): res[r['ticker']]=r['result']
for e in sorted(set(M.event_ticker)):
    d={}
    for i in range(3):
        try: d=json.load(urllib.request.urlopen(urllib.request.Request(f'{KAL}/markets?event_ticker={e}&limit=1000',headers={'Accept':'application/json','User-Agent':'Mozilla/5.0'}),timeout=30)); break
        except Exception: time.sleep(2)
    for m in d.get('markets',[]):
        if m.get('status') in ('finalized','settled') and m.get('result') in ('yes','no'): res[m['ticker']]=m['result']
    time.sleep(0.1)
M['res']=M.ticker.map(res); M=M[M.res.notna()].copy(); M['y']=(M.res==M.side).astype(int)
M['game']=M.game_key; M['date']=M.game_date_pt
# lead check (tip - snapshot), hours
lead={'late_h_q':(M.minutes_to_tip/60).quantile([0,.1,.5,.9,1]).round(2).tolist(),'early_h_q':(M.minutes_to_tip_e/60).quantile([0,.1,.5,.9,1]).round(2).tolist()}
print('LEAD CHECK (tip - snapshot)',lead)
def cohort(key):
    P=M[(M[key]>=.95)&(M[key]<=.995)].copy()
    return P.sort_values(key).groupby('ticker',as_index=False).last()  # one side per ticker
def boot(s,fn,B=5000):
    g=s.groupby('game').indices; idx=list(g.values()); rng=np.random.default_rng(20261215); v=[]
    for _ in range(B): v.append(fn(s.iloc[np.concatenate([idx[i] for i in rng.integers(0,len(idx),len(idx))])]))
    return np.array(v)
ci=lambda v:[round(float(np.percentile(v,2.5)),4),round(float(np.percentile(v,97.5)),4)]
def summ(P):
    A=lambda z:(z.y-z.mid).mean(); B_=lambda z:(z.y-z.mid_e).mean(); Dd=lambda z:(z.mid_e-z.mid).mean()
    return dict(n=len(P),games=P.game.nunique(),dates=P.date.nunique(),hit=round(P.y.mean(),4),mid_late=round(P.mid.mean(),4),mid_early=round(P.mid_e.mean(),4),
      A_y_minus_mid_late=round(A(P),4),A_ci=ci(boot(P,A)),B_y_minus_mid_early=round(B_(P),4),B_ci=ci(boot(P,B_)),
      AminusB=round(Dd(P),4),AminusB_ci=ci(boot(P,Dd)),y_minus_ask_late=round((P.y-P.ask).mean(),4),
      lodo_AminusB={d:round(Dd(P[P.date!=d]),4) for d in sorted(P.date.unique())},
      by_sport_market={f'{k[0]} {k[1]}':[len(z),round((z.y-z.mid).mean(),4),round((z.mid_e-z.mid).mean(),4)] for k,z in P.groupby(['sport','market_type']) if len(z)>=30})
out={'lead':lead,'n_pairs':len(M),'primary_band_by_late':summ(cohort('mid')),'secondary_band_by_early':summ(cohort('mid_e'))}
p=out['primary_band_by_late']; ax=p['A_ci'][1]<0; dx=p['AminusB_ci'][1]<0
if ax and dx: v='SUPPORTED'
elif (p['A_ci'][0]<=0<=p['A_ci'][1]) and (p['AminusB_ci'][0]<=0<=p['AminusB_ci'][1]): v='FALSIFIED'
else: v='INCONCLUSIVE'
out['verdict']=v
json.dump(out,open(a.out,'w'),indent=1,default=str); print(json.dumps(out,indent=1,default=str))
