#!/usr/bin/env python3
"""Grok round 003: CBB total YES vs NO hit minus ask. Read-only. Usage: run_r003.py --from 2026-12-03 --to 2026-12-09 --out results_exposed.json"""
import argparse, json, time, urllib.request
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import numpy as np, pandas as pd
PT=ZoneInfo('America/Los_Angeles'); F='/workspace/master-betting/research/forward_tracker/'; G='/workspace/master-betting/research/model_continuous/grok_dec09_scoring/dec09_results.json'
KAL='https://api.elections.kalshi.com/trade-api/v2'
ap=argparse.ArgumentParser(); ap.add_argument('--from',dest='f',required=True); ap.add_argument('--to',required=True); ap.add_argument('--out',required=True); a=ap.parse_args()
lo=datetime.fromisoformat(a.f).replace(tzinfo=PT); hi=datetime.fromisoformat(a.to).replace(tzinfo=PT)+timedelta(days=1)
res={}
for ln in open(F+'results.jsonl'):
    try: r=json.loads(ln)
    except ValueError: continue
    if r.get('result') in ('yes','no'): res[r['ticker']]=r['result']
try:
    for k,v in json.load(open(G))['results'].items():
        if v['status']=='finalized' and v['result'] in ('yes','no'): res[k]=v['result']
except Exception as e: print('warn dec09',e)
legs={}
with open(F+'log.jsonl') as fh:
    for ln in fh:
        if '"ncaab"' not in ln or '"total"' not in ln: continue
        try: r=json.loads(ln)
        except ValueError: continue
        if r.get('sport')!='ncaab' or r.get('market')!='total': continue
        try: tip=datetime.fromisoformat(r['tip']).astimezone(PT); la=datetime.fromisoformat(r['logged_at']).astimezone(PT)
        except Exception: continue
        if not(lo<=tip<hi) or la>=tip: continue
        k=r['leg']
        if k not in legs or r['logged_at']>=legs[k]['logged_at']: legs[k]=r
miss=sorted({r['event'] for r in legs.values() if r['ticker'] not in res})
for e in miss:
    for i in range(3):
        try:
            d=json.load(urllib.request.urlopen(urllib.request.Request(f'{KAL}/markets?event_ticker={e}&limit=1000',headers={'Accept':'application/json','User-Agent':'Mozilla/5.0'}),timeout=30)); break
        except Exception: d={}; time.sleep(2)
    for m in d.get('markets',[]):
        if m.get('status')=='finalized' and m.get('result') in ('yes','no'): res[m['ticker']]=m['result']
    time.sleep(0.12)
rows=[]
for r in legs.values():
    rs=res.get(r['ticker'])
    if rs is None or r.get('bid') is None or r.get('ask') is None: continue
    tip=datetime.fromisoformat(r['tip']); lead=(tip-datetime.fromisoformat(r['logged_at'])).total_seconds()/3600
    rows.append(dict(date=tip.astimezone(PT).strftime('%Y-%m-%d'),game=str(r['game_id']),side=r['side'],ask=r['ask'],bid=r['bid'],lead=lead,y=int(rs==r['side'])))
df=pd.DataFrame(rows); print('resolved ncaab total legs',len(df),'missing-result events fetched',len(miss))
df=df[(df.ask>=.75)&(df.ask<=.97)&(df.bid>0)&(df.ask-df.bid<=.05+1e-9)].copy(); df['mid']=(df.ask+df.bid)/2
print('lead hours (tip-logged_at) quantiles', df.lead.quantile([0,.5,.9,1]).round(2).tolist())
stale=df[df.lead>3]; P=df[df.lead<=3]; print('primary',len(P),'stale>3h excluded',len(stale))
def cl(s,fn,B=5000):
    keys=s.groupby(['date','game']).indices; ks=list(keys); idx=[keys[k] for k in ks]; rng=np.random.default_rng(20261210); v=[]
    for _ in range(B):
        z=s.iloc[np.concatenate([idx[i] for i in rng.integers(0,len(ks),len(ks))])]; x=fn(z)
        if x==x: v.append(x)
    return [round(float(np.percentile(v,2.5)),4),round(float(np.percentile(v,97.5)),4)]
ya=lambda z:(z.y-z.ask).mean()
def D(z):
    a_=z[z.side=='yes']; b_=z[z.side=='no']
    return (a_.y-a_.ask).mean()-(b_.y-b_.ask).mean() if len(a_) and len(b_) else float('nan')
out=dict(window=[a.f,a.to],n_primary=len(P),n_stale=len(stale),lead_q=df.lead.quantile([0,.5,.9,1]).round(2).tolist(),groups=[])
def rep(name,s,mid=False):
    if len(s)<15: out['groups'].append(dict(name=name,n=len(s))); return
    o=dict(name=name,n=len(s),games=int(s.groupby(['date','game']).ngroups),dates=int(s.date.nunique()),hit=round(float(s.y.mean()),4),ask=round(float(s.ask.mean()),4),y_minus_ask=round(float(ya(s)),4),ci=cl(s,ya))
    if mid: o['y_minus_mid']=round(float((s.y-s.mid).mean()),4); o['mid_ci']=cl(s,lambda z:(z.y-z.mid).mean())
    out['groups'].append(o)
for sd in ('yes','no'): rep(f'Q1 {sd}',P[P.side==sd],mid=(sd=='yes'))
out['Q2_D']=[round(float(D(P)),4),cl(P,D)] if len(P) else None
for b0,b1 in [(.75,.85),(.85,.90),(.90,.95),(.95,.971)]:
    for sd in ('yes','no'): rep(f'Q3 ask {b0:.2f}-{b1:.2f} {sd}',P[(P.ask>=b0)&(P.ask<b1)&(P.side==sd)])
for dt,g in P.groupby('date'):
    for sd in ('yes','no'):
        s=g[g.side==sd]; out['groups'].append(dict(name=f'Q3 date {dt} {sd}',n=len(s),hit=round(float(s.y.mean()),4) if len(s) else None,y_minus_ask=round(float(ya(s)),4) if len(s) else None))
json.dump(out,open(a.out,'w'),indent=1)
print('Q2 D',out['Q2_D'])
for o in out['groups']: print(o)
