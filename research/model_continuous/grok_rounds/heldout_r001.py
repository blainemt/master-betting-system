#!/usr/bin/env python3
"""Held-out scorer for Grok round 001 (frozen rules; see round_001/PREREG.md). Read-only: streams research/forward_tracker/log.jsonl,
public Kalshi GETs, writes ONLY under --out. Usage: heldout_r001.py --from 2026-12-10 --to 2026-12-16 --out heldout_2026-12-10_16
Only tip dates >= --from count (rules frozen before Dec 10). Unfinalized legs are dropped; re-run later to include them."""
import argparse, json, time, urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np, pandas as pd
PT=ZoneInfo('America/Los_Angeles'); LOG='/workspace/master-betting/research/forward_tracker/log.jsonl'; KAL='https://api.elections.kalshi.com/trade-api/v2'
ap=argparse.ArgumentParser(); ap.add_argument('--from',dest='d0',required=True); ap.add_argument('--to',dest='d1',required=True); ap.add_argument('--out',required=True); a=ap.parse_args()
out=Path(__file__).resolve().parent/a.out; out.mkdir(parents=True,exist_ok=True)
lo=datetime.fromisoformat(a.d0).replace(tzinfo=PT); hi=datetime.fromisoformat(a.d1).replace(tzinfo=PT).replace(hour=23,minute=59)
legs={}
with open(LOG) as fh:
    for ln in fh:
        try: r=json.loads(ln)
        except ValueError: continue
        if r.get('sport') not in ('ncaab','nhl') or r.get('market') not in ('moneyline','spread','total','player_points'): continue
        try: tip=datetime.fromisoformat(r['tip']).astimezone(PT); la=datetime.fromisoformat(r['logged_at']).astimezone(PT)
        except Exception: continue
        if not (lo<=tip<=hi) or la>=tip: continue
        k=r['leg']
        if k not in legs or r['logged_at']>=legs[k]['logged_at']: legs[k]=r
def J(u):
    for i in range(3):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'Accept':'application/json','User-Agent':'Mozilla/5.0'}),timeout=30))
        except Exception:
            if i==2: raise
            time.sleep(2)
res={}
for e in sorted({r['event'] for r in legs.values()}):
    try:
        for m in J(f'{KAL}/markets?event_ticker={e}&limit=1000').get('markets',[]): res[m['ticker']]=(m.get('status'),m.get('result'))
    except Exception as ex: print('warn',e,ex)
    time.sleep(0.12)
rows=[]
for r in legs.values():
    st,rs=res.get(r['ticker'],(None,None))
    if st!='finalized' or rs not in ('yes','no'): continue
    p=r.get('cal_p') if r.get('cal_p') is not None else r.get('model_p')
    if p is None: continue
    rows.append(dict(date=datetime.fromisoformat(r['tip']).astimezone(PT).strftime('%Y-%m-%d'),sport=r['sport'],market=r['market'],game=str(r['game_id']),ticker=r['ticker'],side=r['side'],p=p,ask=r['ask'],y=int(rs==r['side'])))
df=pd.DataFrame(rows); df.to_csv(out/'rows.csv',index=False)
df=df[(df.ask>=.80)&(df.ask<=.95)]; dates=sorted(df.date.unique()); rng=np.random.default_rng(20261209)
def boot(v,f=np.mean):
    v=np.array(v,float); r=np.random.default_rng(20261209); n=len(v); b=[f(v[r.integers(0,n,n)]) for _ in range(5000)]
    return float(f(v)),[float(np.percentile(b,2.5)),float(np.percentile(b,97.5))]
res_out={'dates':dates,'n_legs':len(df),'by_K':{}}
for K in (12,16):
    per=[]
    for dt in dates:
        g=df[df.date==dt]; by={k:(v.ask.values,v.p.values,v.y.values) for k,v in g.groupby('game')}; gl=list(by)
        if len(gl)<K: continue
        ah=0;pa=[];pp=[];N=4000
        for _ in range(N):
            ks=rng.choice(len(gl),K,replace=False); A=1.0;P=1.0;m=0
            for ki in ks:
                aa,pq,yy=by[gl[ki]]; j=rng.integers(len(aa)); A*=aa[j];P*=pq[j];m+=1-yy[j]
            ah+=(m==0);pa.append(A);pp.append(P)
        per.append((dt,ah/N,float(np.mean(pa)),float(np.mean(pp)),len(gl)))
    if len(per)>=1:
        fr=np.array([x[1] for x in per]);fa=np.array([x[2] for x in per]); rg=np.random.default_rng(20261209);n=len(per)
        rs=[fr[i].mean()/fa[i].mean() for i in (rg.integers(0,n,n) for _ in range(5000))]
        res_out['by_K'][K]=dict(dates_used=n,F_real=float(fr.mean()),F_ask=float(fa.mean()),ratio=float(fr.mean()/fa.mean()),ratio_ci=([float(np.percentile(rs,2.5)),float(np.percentile(rs,97.5))] if n>=2 else None),per_date=per,
            passes_overstate_test=bool(n>=5 and np.percentile(rs,97.5)<1.0))
    else: res_out['by_K'][K]=dict(dates_used=len(per),note='fewer than 2 eligible dates')
json.dump(res_out,open(out/'results.json','w'),indent=1,default=float); print(json.dumps(res_out,indent=1,default=float)[:1800])
