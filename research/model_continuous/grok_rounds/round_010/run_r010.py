#!/usr/bin/env python3
"""Grok round 010: mid calibration by band near tip. Read-only. Usage: run_r010.py --from 2026-12-03 --to 2026-12-10 --out results.json"""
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
        try: r=json.loads(ln)
        except ValueError: continue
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
    if rs is None or r.get('ask') is None or r.get('bid') is None: continue
    tip=datetime.fromisoformat(r['tip']); lead=(tip-datetime.fromisoformat(r['logged_at'])).total_seconds()/3600
    rows.append(dict(sport=r['sport'],fam=r['sport']+'/'+r['market'],date=tip.astimezone(PT).strftime('%Y-%m-%d'),game=str(r['game_id']),side=r['side'],ask=float(r['ask']),bid=float(r['bid']),lead=lead,y=int(rs==r['side'])))
D=pd.DataFrame(rows); print('resolved legs w/ bid',len(D),'missing-result events fetched',len(miss))
D['mid']=(D.ask+D.bid)/2; D['rm']=D.y-D.mid; D['ra']=D.y-D.ask
T=D[(D.bid>0)&(D.ask-D.bid<=.05+1e-9)]
P=T[T.lead<=3].copy(); print('primary tight lead<=3h',len(P),'lead q',P.lead.quantile([0,.5,.9,1]).round(2).tolist())
rng0=20261211
def boot(s,fn,B=5000):
    g=s.groupby('game').indices; ks=list(g); idx=[g[k] for k in ks]; rng=np.random.default_rng(rng0); v=[]
    for _ in range(B): v.append(fn(s.iloc[np.concatenate([idx[i] for i in rng.integers(0,len(ks),len(ks))])]))
    return np.array(v)
def summ(name,s):
    if len(s)<10: return dict(name=name,n=len(s))
    v=boot(s,lambda z:z.rm.mean())
    return dict(name=name,n=len(s),games=s.game.nunique(),dates=s.date.nunique(),hit=round(s.y.mean(),4),mid=round(s.mid.mean(),4),ask=round(s.ask.mean(),4),y_minus_mid=round(s.rm.mean(),4),ci=[round(float(np.percentile(v,2.5)),4),round(float(np.percentile(v,97.5)),4)],p=round(float(min(1,2*min((v<=0).mean(),(v>=0).mean()))),4),y_minus_ask=round(s.ra.mean(),4))
edges=[.50,.70,.80,.85,.90,.95,.9951]
bands=[]
for l,h in zip(edges[:-1],edges[1:]): bands.append(summ(f'mid[{l},{h})',P[(P.mid>=l-1e-9)&(P.mid<h-1e-9)]))
srt=sorted([b for b in bands if 'p' in b],key=lambda b:b['p']); m=len(srt)
for i,b in enumerate(srt): b['holm_p']=round(min(1,max((m-j)*srt[j]['p'] for j in range(i+1))),4)
out={'bands':bands}
Q=P[P.mid>=.50]
def slope(z): x=z.mid.values; y=z.rm.values; x0=x-x.mean(); return float((x0*y).sum()/(x0*x0).sum())
sv=boot(Q,slope); out['slope']=dict(n=len(Q),slope=round(slope(Q),4),ci=[round(float(np.percentile(sv,2.5)),4),round(float(np.percentile(sv,97.5)),4)])
top=P[P.mid>=.95]; out['top']=bands[-1]
out['top_by_lead']=[summ('top lead<=1h',top[top.lead<=1]),summ('top 1-3h',top[top.lead>1]),summ('top tight >3h',T[(T.lead>3)&(T.mid>=.95)])]
out['top_by_sport']=[summ('top '+k,z) for k,z in top.groupby('sport')]
out['top_by_side']=[summ('top '+k,z) for k,z in top.groupby('side')]
out['per_date_top']={d:[len(z),round(z.rm.mean(),4)] for d,z in top.groupby('date')}
tb=out['top']
f1=tb.get('ci',[0,0])[1]<0; f2=out['slope']['ci'][1]<0 and any(b.get('holm_p',1)<.05 and b['y_minus_mid']<0 for b in bands)
if f1 or f2: v='FALSIFIED'
elif tb.get('ci',[0,0])[0]<=0<=tb.get('ci',[0,0])[1] and abs(tb['y_minus_mid'])<.01 and all(b.get('holm_p',1)>=.05 for b in bands): v='SURVIVES'
else: v='INCONCLUSIVE'
out['verdict']=v
json.dump(out,open(a.out,'w'),indent=1,default=str); print(json.dumps(out,indent=1,default=str))
