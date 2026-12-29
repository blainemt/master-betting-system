#!/usr/bin/env python3
"""Grok round 008: is model edge (p - ask) a selection signal? Read-only. Usage: run_r008.py --from 2026-12-03 --to 2026-12-09 --out results.json"""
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
rows=[]; sat=0; nop=0
for r in legs.values():
    rs=res.get(r['ticker'])
    if rs is None or r.get('bid') is None or r.get('ask') is None: continue
    p=r.get('cal_p') if r.get('cal_p') is not None else r.get('model_p')
    if p is None: nop+=1; continue
    if p>=.995 or p<=.005: sat+=1; continue
    tip=datetime.fromisoformat(r['tip']); lead=(tip-datetime.fromisoformat(r['logged_at'])).total_seconds()/3600
    rows.append(dict(fam=r['sport']+'/'+r['market'],date=tip.astimezone(PT).strftime('%Y-%m-%d'),game=str(r['game_id']),side=r['side'],p=float(p),ask=r['ask'],bid=r['bid'],lead=lead,y=int(rs==r['side'])))
df=pd.DataFrame(rows); print('resolved legs with p',len(df),'no p',nop,'saturated->missing',sat,'missing-result events fetched',len(miss))
df=df[(df.ask>=.75)&(df.ask<=.97)&(df.bid>0)&(df.ask-df.bid<=.05+1e-9)].copy()
print('lead quantiles',df.lead.quantile([0,.5,.9,1]).round(2).tolist(),'stale>3h',int((df.lead>3).sum()))
stale=df[df.lead>3]; df=df[df.lead<=3].copy(); df['E']=df.p-df.ask; df['r']=df.y-df.ask
df['bin']=np.where(df.E>=.03,'EDGE',np.where(df.E<=-.03,'NEG','FLAT'))
def cl(s,fn,keys_by,B=5000):
    keys=s.groupby(keys_by).indices; ks=list(keys); idx=[keys[k] for k in ks]; rng=np.random.default_rng(20261210); v=[]
    for _ in range(B):
        x=fn(s.iloc[np.concatenate([idx[i] for i in rng.integers(0,len(ks),len(ks))])])
        if x==x: v.append(x)
    v=np.array(v); return [round(float(np.percentile(v,2.5)),4),round(float(np.percentile(v,97.5)),4)], round(float(min(1,2*min((v<=0).mean(),(v>=0).mean()))),4)
Q1=lambda z:z[z.bin=='EDGE'].r.mean() if (z.bin=='EDGE').any() else float('nan')
def slope(z):
    if len(z)<3 or z.E.var()==0: return float('nan')
    return float(np.polyfit(z.E,z.r,1)[0])
bri=lambda z:float(((z.p-z.y)**2-(z.ask-z.y)**2).mean())
def summ(S,B=5000):
    o=dict(n=len(S),games=S.game.nunique(),dates=S.date.nunique(),mean_E=round(S.E.mean(),4))
    for b,g in S.groupby('bin'): o[b]=dict(n=len(g),games=g.game.nunique(),hit=round(g.y.mean(),4),ask=round(g.ask.mean(),4),p=round(g.p.mean(),4),y_minus_ask=round(g.r.mean(),4),brier_p_minus_ask=round(bri(g),5))
    if (S.bin=='EDGE').any():
        ci,pb=cl(S,Q1,['date','game'],B); o['Q1_edge_y_minus_ask']=round(Q1(S),4); o['Q1_ci_game']=ci; o['Q1_p_boot']=pb
    ci,pb=cl(S,slope,['date','game'],B); o['Q2_slope']=round(slope(S),4); o['Q2_ci_game']=ci; o['Q2_p_boot']=pb
    o['Q3_brier_p_minus_ask']=round(bri(S),5)
    return o
out={'POOLED':summ(df)}
P=out['POOLED']; P['Q1_ci_date']=cl(df,Q1,['date'],2000)[0]; P['Q2_ci_date']=cl(df,slope,['date'],2000)[0]
P['Q5_lodo_Q1']={d:round(Q1(df[df.date!=d]),4) for d in sorted(df.date.unique())}
P['per_date_Q1']={d:dict(n_edge=int((g.bin=='EDGE').sum()),Q1=round(Q1(g),4) if (g.bin=='EDGE').any() else None) for d,g in df.groupby('date')}
P['stale_n']=len(stale)
print('== POOLED',json.dumps(P))
for fam,S in df.groupby('fam'):
    o=summ(S,2000); out[fam]=o; print('==',fam,json.dumps(o))
json.dump(out,open(a.out,'w'),indent=1)
