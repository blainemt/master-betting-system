#!/usr/bin/env python3
"""Grok round 007: YES vs NO hit minus ask, NBA player props pooled + per market. Read-only. Usage: run_r007.py --from 2026-12-03 --to 2026-12-09 --out results.json"""
import argparse, json, time, urllib.request
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import numpy as np, pandas as pd
PT=ZoneInfo('America/Los_Angeles'); F='/workspace/master-betting/research/forward_tracker/'; G='/workspace/master-betting/research/model_continuous/grok_dec09_scoring/dec09_results.json'
KAL='https://api.elections.kalshi.com/trade-api/v2'
ap=argparse.ArgumentParser(); ap.add_argument('--from',dest='f',required=True); ap.add_argument('--to',required=True); ap.add_argument('--out',required=True); a=ap.parse_args()
lo=datetime.fromisoformat(a.f).replace(tzinfo=PT); hi=datetime.fromisoformat(a.to).replace(tzinfo=PT)+timedelta(days=1)
MK={('nba','player_points'),('nba','player_rebounds'),('nba','player_assists'),('nba','player_threes')}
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
        if '"nba"' not in ln: continue
        try: r=json.loads(ln)
        except ValueError: continue
        if (r.get('sport'),r.get('market')) not in MK: continue
        try: tip=datetime.fromisoformat(r['tip']).astimezone(PT); la=datetime.fromisoformat(r['logged_at']).astimezone(PT)
        except Exception: continue
        if not(lo<=tip<hi) or la>=tip: continue
        k=r['leg']
        if k not in legs or r['logged_at']>=legs[k]['logged_at']: legs[k]=r
miss=sorted({r['event'] for r in legs.values() if r['ticker'] not in res})
for e in miss:
    d={}
    for i in range(3):
        try: d=json.load(urllib.request.urlopen(urllib.request.Request(f'{KAL}/markets?event_ticker={e}&limit=1000',headers={'Accept':'application/json','User-Agent':'Mozilla/5.0'}),timeout=30)); break
        except Exception: time.sleep(2)
    for m in d.get('markets',[]):
        if m.get('status')=='finalized' and m.get('result') in ('yes','no'): res[m['ticker']]=m['result']
    time.sleep(0.12)
rows=[]
for r in legs.values():
    rs=res.get(r['ticker'])
    if rs is None or r.get('bid') is None or r.get('ask') is None: continue
    tip=datetime.fromisoformat(r['tip']); lead=(tip-datetime.fromisoformat(r['logged_at'])).total_seconds()/3600
    rows.append(dict(fam=r['sport']+'/'+r['market'],date=tip.astimezone(PT).strftime('%Y-%m-%d'),game=str(r['game_id']),side=r['side'],ask=r['ask'],bid=r['bid'],lead=lead,y=int(rs==r['side'])))
df=pd.DataFrame(rows); print('resolved legs',len(df),'missing-result events fetched',len(miss))
df=df[(df.ask>=.75)&(df.ask<=.97)&(df.bid>0)&(df.ask-df.bid<=.05+1e-9)].copy(); df['mid']=(df.ask+df.bid)/2
def cl(s,fn,keys_by,B=5000):
    keys=s.groupby(keys_by).indices; ks=list(keys); idx=[keys[k] for k in ks]; rng=np.random.default_rng(20261210); v=[]
    for _ in range(B):
        z=s.iloc[np.concatenate([idx[i] for i in rng.integers(0,len(ks),len(ks))])]; x=fn(z)
        if x==x: v.append(x)
    return [round(float(np.percentile(v,2.5)),4),round(float(np.percentile(v,97.5)),4)]
def side(z,s,ref='ask'):
    q=z[z.side==s]; return (q.y-q[ref]).mean() if len(q) else float('nan')
D=lambda z:side(z,'yes')-side(z,'no')
def pD(s,B=5000):
    keys=s.groupby(['date','game']).indices; ks=list(keys); idx=[keys[k] for k in ks]; rng=np.random.default_rng(7); v=[]
    for _ in range(B):
        x=D(s.iloc[np.concatenate([idx[i] for i in rng.integers(0,len(ks),len(ks))])])
        if x==x: v.append(x)
    v=np.array(v); return round(float(min(1,2*min((v<=0).mean(),(v>=0).mean()))),4)
Dm=lambda z:side(z,'yes','mid')-side(z,'no','mid')
out={}
for fam,S in [('POOLED',df)]+list(df.groupby('fam')):
    print('==',fam,'lead quantiles',S.lead.quantile([0,.5,.9,1]).round(2).tolist(),'stale>3h',int((S.lead>3).sum()))
    P=S[S.lead<=3]
    o=dict(n=len(P),games=P.game.nunique(),dates=P.date.nunique(),n_yes=int((P.side=='yes').sum()),n_no=int((P.side=='no').sum()),
      yes_hit=round(P[P.side=='yes'].y.mean(),4),yes_ask=round(P[P.side=='yes'].ask.mean(),4),no_hit=round(P[P.side=='no'].y.mean(),4),no_ask=round(P[P.side=='no'].ask.mean(),4),
      Q1_yes=round(side(P,'yes'),4),Q1_ci=cl(P,lambda z:side(z,'yes'),['date','game']),Q2_no=round(side(P,'no'),4),Q2_ci=cl(P,lambda z:side(z,'no'),['date','game']),
      Q3_D=round(D(P),4),Q3_ci_game=cl(P,D,['date','game']),Q3_ci_date=cl(P,D,['date'],2000),
      Q4_lodo={d:round(D(P[P.date!=d]),4) for d in sorted(P.date.unique())},
      Q3_p_boot=pD(P),
      Q5_Dmid=round(Dm(P),4),Q5_ci=cl(P,Dm,['date','game']),
      per_date={d:dict(n=len(g),D=round(D(g),4)) for d,g in P.groupby('date')},
      stale_D=round(D(S[S.lead>3]),4) if (S.lead>3).sum() else None)
    print(json.dumps(o)); out[fam]=o
json.dump(out,open(a.out,'w'),indent=1)
