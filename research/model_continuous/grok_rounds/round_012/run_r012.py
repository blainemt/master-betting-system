#!/usr/bin/env python3
"""Grok round 012: does r011 (near-tip mid fair across spread widths; wide asks ~fair, 2c asks costliest) replicate on the
DISJOINT leg set = quote-time-log legs that the forward tracker never logged (no max(model_p,cal_p)>=.70 filter)?
Read-only: reads quote_time_log/log/snap_*.parquet, forward_tracker log.jsonl/results.jsonl, public Kalshi GETs. Writes only --out.
Usage: run_r012.py --from 2026-12-03 --to 2026-12-10 --out results.json"""
import argparse, json, time, glob, urllib.request
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import numpy as np, pandas as pd
PT=ZoneInfo('America/Los_Angeles'); F='/workspace/master-betting/research/forward_tracker/'
Q='/workspace/master-betting/research/model_continuous/quote_time_log/log/'; KAL='https://api.elections.kalshi.com/trade-api/v2'
ap=argparse.ArgumentParser(); ap.add_argument('--from',dest='f',required=True); ap.add_argument('--to',required=True); ap.add_argument('--out',required=True); a=ap.parse_args()
d0=datetime.fromisoformat(a.f).date(); d1=datetime.fromisoformat(a.to).date()
cols=['snapshot_ts_utc','sport','market_type','event_ticker','ticker','side','game_key','game_start_utc','game_date_pt','bid','ask','minutes_to_tip']
fr=[]
for p in sorted(glob.glob(Q+'snap_*.parquet')):
    z=pd.read_parquet(p,columns=cols); z=z[(z.minutes_to_tip>0)&(z.minutes_to_tip<=180)]
    z=z[pd.to_datetime(z.game_date_pt).dt.date.between(d0,d1)]
    if len(z): fr.append(z)
S=pd.concat(fr); S=S.sort_values('snapshot_ts_utc').groupby(['ticker','side'],as_index=False).last()
# tracker tickers (any snapshot, any date) -> exclude
trk=set()
with open(F+'log.jsonl') as fh:
    for ln in fh:
        i=ln.find('"ticker":"')
        if i>=0: trk.add(ln[i+10:ln.find('"',i+10)])
n0=S.ticker.nunique(); S=S[~S.ticker.isin(trk)]
print('quote-log tickers near tip',n0,'after excluding tracker tickers',S.ticker.nunique(),'(tracker tickers',len(trk),')')
res={}
for ln in open(F+'results.jsonl'):
    try: r=json.loads(ln)
    except ValueError: continue
    if r.get('result') in ('yes','no'): res[r['ticker']]=r['result']
evs=sorted(set(S.event_ticker)); print('events to fetch',len(evs))
for e in evs:
    d={}
    for i in range(3):
        try: d=json.load(urllib.request.urlopen(urllib.request.Request(f'{KAL}/markets?event_ticker={e}&limit=1000',headers={'Accept':'application/json','User-Agent':'Mozilla/5.0'}),timeout=30)); break
        except Exception: time.sleep(2)
    for m in d.get('markets',[]):
        if m.get('status') in ('finalized','settled') and m.get('result') in ('yes','no'): res[m['ticker']]=m['result']
    time.sleep(0.1)
S['res']=S.ticker.map(res); S=S[S.res.notna()&S.bid.notna()&S.ask.notna()].copy()
S['y']=(S.res==S.side).astype(int); S['lead']=S.minutes_to_tip/60; S['game']=S.game_key; S['date']=S.game_date_pt
D=S; D['mid']=(D.ask+D.bid)/2; D['sp']=((D.ask-D.bid)*100).round().astype(int); D['rm']=D.y-D.mid; D['ra']=D.y-D.ask; D['rb']=D.y-D.bid
P=D[(D.bid>0)&(D.sp>=1)&(D.sp<=15)&(D.lead<=3)&(D.mid>=.50)].copy()
P=P.sort_values('mid').groupby('ticker',as_index=False).last()  # one side per ticker (favored side; mid exactly .50 keeps one)
P['bk']=np.select([P.sp==1,P.sp==2,P.sp<=5],['S1','S2','S3'],'S6')
edges=[.50,.70,.80,.85,.90,.95,.9951]; P['band']=pd.cut(P.mid,[e-1e-9 for e in edges],labels=False,right=False); P=P[P.band.notna()]
print('cohort',len(P),'games',P.game.nunique(),'dates',P.date.nunique(),'lead q all',P.lead.quantile([0,.1,.5,.9,1]).round(2).tolist())
lead_tab={k:dict(n=len(z),lead_q=z.lead.quantile([0,.1,.5,.9,1]).round(2).tolist(),mid_mean=round(z.mid.mean(),4)) for k,z in P.groupby('bk')}
print('lead by bucket',json.dumps(lead_tab))
rng0=20261212
def boot(s,fn,B=5000):
    g=s.groupby('game').indices; ks=list(g); idx=[g[k] for k in ks]; rng=np.random.default_rng(rng0); v=[]
    for _ in range(B): v.append(fn(s.iloc[np.concatenate([idx[i] for i in rng.integers(0,len(ks),len(ks))])]))
    return np.array(v)
def ci(v): return [round(float(np.nanpercentile(v,2.5)),4),round(float(np.nanpercentile(v,97.5)),4)]
def lam(z): return float(z.rb.mean()/(z.sp.mean()/100))
def summ(name,s,B=5000):
    if len(s)<10: return dict(name=name,n=len(s))
    v=boot(s,lambda z:z.rm.mean(),B); va=boot(s,lambda z:z.ra.mean(),B)
    return dict(name=name,n=len(s),games=s.game.nunique(),dates=s.date.nunique(),hit=round(s.y.mean(),4),mid=round(s.mid.mean(),4),spread_c=round(s.sp.mean(),2),y_minus_mid=round(s.rm.mean(),4),ci=ci(v),y_minus_ask=round(s.ra.mean(),4),ask_ci=ci(va),lam=round(lam(s),3))
out={'n_quote_tickers':int(n0),'lead_by_bucket':lead_tab,'buckets':[summ(k,z) for k,z in P.groupby('bk')]}
P['wide']=P.bk.isin(['S3','S6'])
W=P[P.wide]; N=P[P.bk=='S1']
out['WIDE']=summ('WIDE',W); out['NARROW']=summ('NARROW',N)
def strat(z):
    num=0; den=0
    for b,g in z.groupby('band'):
        w=g[g.wide]; n=g[g.bk=='S1']
        if len(w) and len(n): num+=len(w)*(w.rm.mean()-n.rm.mean()); den+=len(w)
    return num/den if den else np.nan
SS=P[P.wide|(P.bk=='S1')]
dv=boot(SS,strat); out['D']=dict(D=round(strat(SS),4),ci=ci(dv),n_wide=len(W),n_narrow=len(N))
out['D_by_band']={int(b):dict(n_wide=int(g.wide.sum()),n_narrow=int((g.bk=='S1').sum()),wide_rm=round(g[g.wide].rm.mean(),4) if g.wide.any() else None,narrow_rm=round(g[g.bk=='S1'].rm.mean(),4) if (g.bk=='S1').any() else None) for b,g in SS.groupby('band')}
out['lodo_D']={d:round(strat(SS[SS.date!=d]),4) for d in sorted(SS.date.unique())}
out['wide_per_date']={d:[len(z),round(z.rm.mean(),4)] for d,z in W.groupby('date')}
# secondary: r010 band calibration (y-mid by mid band), r011 ask claim (2c vs WIDE y-ask), by sport/market
out['band_rm']=[summ(f'band{int(b)}',z,2000) for b,z in P.groupby('band')]
out['ask_2c_minus_wide']=dict(pt=round(P[P.bk=='S2'].ra.mean()-W.ra.mean(),4),ci=ci(boot(P[(P.bk=='S2')|P.wide],lambda z:z[z.bk=='S2'].ra.mean()-z[z.wide].ra.mean(),2000)))
out['bucket_by_sport_market']=[summ(f'{k[0]} {k[1]} {k[2]}',z,2000) for k,z in P.groupby(['bk','sport','market_type']) if len(z)>=30]
d=out['D']; w=out['WIDE']
dx=not(d['ci'][0]<=0<=d['ci'][1]); wx=not(w['ci'][0]<=0<=w['ci'][1])
if (dx and abs(d['D'])>=.01) or (wx and abs(w['y_minus_mid'])>=.01): v='FALSIFIED'
elif not dx and not wx: v='SURVIVES'
else: v='INCONCLUSIVE'
out['verdict']=v
json.dump(out,open(a.out,'w'),indent=1,default=str); print(json.dumps(out,indent=1,default=str))
