#!/usr/bin/env python3
"""Grok round 009: top-band (ask .95-.99) legs vs ask. Read-only. Usage: run_r009.py --from 2026-12-03 --to 2026-12-10 --out results.json"""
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
    if rs is None or r.get('ask') is None: continue
    tip=datetime.fromisoformat(r['tip']); lead=(tip-datetime.fromisoformat(r['logged_at'])).total_seconds()/3600
    rows.append(dict(fam=r['sport']+'/'+r['market'],date=tip.astimezone(PT).strftime('%Y-%m-%d'),game=str(r['game_id']),side=r['side'],ask=float(r['ask']),bid=float(r['bid']) if r.get('bid') is not None else np.nan,lead=lead,y=int(rs==r['side'])))
D=pd.DataFrame(rows); print('resolved legs',len(D),'missing-result events fetched',len(miss))
D['r']=D.y-D.ask; D['mid']=(D.ask+D.bid)/2; D['rm']=D.y-D.mid
tight=lambda z:z[(z.bid>0)&(z.ask-z.bid<=.05+1e-9)]
band=lambda z,l,h:z[(z.ask>=l-1e-9)&(z.ask<=h+1e-9)]
allb=band(D,.95,.99); print('top band all leads',len(allb),'lead quantiles',allb.lead.quantile([0,.5,.9,1]).round(2).tolist(),'stale>3h',int((allb.lead>3).sum()))
P=tight(band(D[D.lead<=3],.95,.99)).copy()
def cl(s,col,key,B=5000):
    if len(s)==0: return None
    g=s.groupby(key).indices; ks=list(g); idx=[g[k] for k in ks]; rng=np.random.default_rng(20261211); v=[]
    for _ in range(B): v.append(s[col].values[np.concatenate([idx[i] for i in rng.integers(0,len(ks),len(ks))])].mean())
    v=np.array(v); return [round(float(np.percentile(v,2.5)),4),round(float(np.percentile(v,97.5)),4)],round(float(min(1,2*min((v<=0).mean(),(v>=0).mean()))),4)
def summ(name,s):
    if len(s)==0: return dict(name=name,n=0)
    o=dict(name=name,n=len(s),games=s.game.nunique(),dates=s.date.nunique(),hit=round(s.y.mean(),4),ask=round(s.ask.mean(),4),y_minus_ask=round(s.r.mean(),4))
    c=cl(s,'r','game'); o['game_ci'],o['p_game']=c
    if s.date.nunique()>=3: o['date_ci']=cl(s,'r','date')[0]
    m=s.dropna(subset=['mid']); 
    if len(m): o['y_minus_mid']=round(m.rm.mean(),4); o['mid_game_ci']=cl(m,'rm','game')[0]
    return o
out={'primary':summ('Q1 top band .95-.99 tight lead<=3h',P)}
out['lodo']={d:round(P[P.date!=d].r.mean(),4) for d in sorted(P.date.unique())}
out['per_date']={d:[len(z),round(z.y.mean(),4),round(z.ask.mean(),4),round(z.r.mean(),4)] for d,z in P.groupby('date')}
fams=[]
for f,z in P.groupby('fam'):
    o=summ('fam '+f,z); fams.append(o)
big=sorted([o for o in fams if o['n']>=30],key=lambda o:o['p_game']); m=len(big)
for i,o in enumerate(big): o['holm_p']=round(min(1,max((m-j)*big[j]['p_game'] for j in range(i+1))),4)
out['families']=fams
out['sides']=[summ('side '+s_,z) for s_,z in P.groupby('side')]
out['famside']=[summ(f'{f}/{s_}',z) for (f,s_),z in P.groupby(['fam','side']) if len(z)>=20]
out['context']=[summ('ctx band .90-.95 tight',tight(band(D[D.lead<=3],.90,.9499))),summ('ctx band .85-.90 tight',tight(band(D[D.lead<=3],.85,.8999))),summ('ctx top band no spread filter',band(D[D.lead<=3],.95,.99)),summ('ctx top band stale>3h',tight(band(D[D.lead>3],.95,.99))),summ('ctx ask .99-1.0',band(D[D.lead<=3],.9901,1.0))]
pr=out['primary']
if pr['n']==0: v='NO DATA'
elif pr['game_ci'][1]<0 and sum(x<0 for x in out['lodo'].values())>=max(1,len(out['lodo'])-2): v='CONFIRMED'
elif pr['y_minus_ask']>=-.005: v='FALSIFIED'
else: v='INCONCLUSIVE'
out['verdict']=v; out['heldout_pass']=bool(pr['n']>=300 and pr.get('dates',0)>=5 and pr['n'] and pr['game_ci'][1]<0)
json.dump(out,open(a.out,'w'),indent=1,default=str); print(json.dumps(out,indent=1,default=str))
