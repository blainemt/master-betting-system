#!/usr/bin/env python3
"""Grok round 011: is near-tip mid fair across spread widths? Read-only. Usage: run_r011.py --from 2026-12-03 --to 2026-12-10 --out results.json"""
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
    rows.append(dict(sport=r['sport'],date=tip.astimezone(PT).strftime('%Y-%m-%d'),game=str(r['game_id']),side=r['side'],ask=float(r['ask']),bid=float(r['bid']),lead=lead,y=int(rs==r['side'])))
D=pd.DataFrame(rows); print('resolved legs w/ bid',len(D),'missing-result events fetched',len(miss))
D['mid']=(D.ask+D.bid)/2; D['sp']=((D.ask-D.bid)*100).round().astype(int); D['rm']=D.y-D.mid; D['ra']=D.y-D.ask; D['rb']=D.y-D.bid
P=D[(D.bid>0)&(D.sp>=1)&(D.sp<=15)&(D.lead<=3)&(D.mid>=.50)].copy()
P['bk']=np.select([P.sp==1,P.sp==2,P.sp<=5],['S1','S2','S3'],'S6')
edges=[.50,.70,.80,.85,.90,.95,.9951]; P['band']=pd.cut(P.mid,[e-1e-9 for e in edges],labels=False,right=False)
print('cohort',len(P),'lead q all',P.lead.quantile([0,.1,.5,.9,1]).round(2).tolist())
lead_tab={k:dict(n=len(z),lead_q=z.lead.quantile([0,.1,.5,.9,1]).round(2).tolist(),mid_mean=round(z.mid.mean(),4)) for k,z in P.groupby('bk')}
print('lead by bucket',json.dumps(lead_tab))
rng0=20261211
def boot(s,fn,B=5000):
    g=s.groupby('game').indices; ks=list(g); idx=[g[k] for k in ks]; rng=np.random.default_rng(rng0); v=[]
    for _ in range(B): v.append(fn(s.iloc[np.concatenate([idx[i] for i in rng.integers(0,len(ks),len(ks))])]))
    return np.array(v)
def ci(v): return [round(float(np.nanpercentile(v,2.5)),4),round(float(np.nanpercentile(v,97.5)),4)]
def lam(z): return float(z.rb.mean()/(z.sp.mean()/100))
def summ(name,s):
    if len(s)<10: return dict(name=name,n=len(s))
    v=boot(s,lambda z:z.rm.mean()); lv=boot(s,lam,2000)
    return dict(name=name,n=len(s),games=s.game.nunique(),dates=s.date.nunique(),hit=round(s.y.mean(),4),mid=round(s.mid.mean(),4),spread_c=round(s.sp.mean(),2),y_minus_mid=round(s.rm.mean(),4),ci=ci(v),y_minus_ask=round(s.ra.mean(),4),lam=round(lam(s),3),lam_ci=ci(lv))
out={'lead_by_bucket':lead_tab,'buckets':[summ(k,z) for k,z in P.groupby('bk')]}
P['wide']=P.bk.isin(['S3','S6'])
W=P[P.wide]; N=P[P.bk=='S1']
out['WIDE']=summ('WIDE',W); out['NARROW']=summ('NARROW',N)
def strat(z):
    num=0; den=0
    for b,g in z.groupby('band'):
        w=g[g.wide]; n=g[g.bk=='S1']
        if len(w) and len(n): num+=len(w)*(w.rm.mean()-n.rm.mean()); den+=len(w)
    return num/den if den else np.nan
S=P[P.wide|(P.bk=='S1')]
dv=boot(S,strat); out['D']=dict(D=round(strat(S),4),ci=ci(dv),n_wide=len(W),n_narrow=len(N))
out['D_by_band']={int(b):dict(n_wide=int(g.wide.sum()),n_narrow=int((g.bk=='S1').sum()),wide_rm=round(g[g.wide].rm.mean(),4) if g.wide.any() else None,narrow_rm=round(g[g.bk=='S1'].rm.mean(),4) if (g.bk=='S1').any() else None) for b,g in S.groupby('band')}
out['lodo_D']={d:round(strat(S[S.date!=d]),4) for d in sorted(S.date.unique())}
out['wide_per_date']={d:[len(z),round(z.rm.mean(),4)] for d,z in W.groupby('date')}
out['bucket_by_sport']=[summ(f'{k[0]} {k[1]}',z) for k,z in P.groupby(['bk','sport']) if len(z)>=30]
d=out['D']; w=out['WIDE']
dx=not(d['ci'][0]<=0<=d['ci'][1]); wx=not(w['ci'][0]<=0<=w['ci'][1])
if (dx and abs(d['D'])>=.01) or (wx and abs(w['y_minus_mid'])>=.01): v='FALSIFIED'
elif not dx and not wx: v='SURVIVES'
else: v='INCONCLUSIVE'
out['verdict']=v
json.dump(out,open(a.out,'w'),indent=1,default=str); print(json.dumps(out,indent=1,default=str))
