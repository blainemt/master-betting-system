#!/usr/bin/env python3
"""Sweep 17 / H20 scorer. Read-only inputs. Prereg: prereg_2026-12-08_sweep17_H20_ncaab_gameline_flb.md"""
import json, math, random, os, sys, urllib.request, collections, datetime as dt
ROOT='/workspace/master-betting'; OUT=ROOT+'/research/market_scout'
LOG=ROOT+'/research/forward_tracker/log.jsonl'; RES=ROOT+'/research/forward_tracker/results.jsonl'
CACHE=OUT+'/sweep17_settlements.jsonl'
D0,D1=sys.argv[1] if len(sys.argv)>1 else '2026-12-03', sys.argv[2] if len(sys.argv)>2 else '2026-12-08'
def P(s): return dt.datetime.fromisoformat(s.replace('Z','+00:00'))
last={}
for l in open(LOG):
    try: r=json.loads(l)
    except: continue
    if r.get('sport')!='ncaab' or r.get('market') not in ('spread','total','moneyline'): continue
    try: tip=P(r['tip']); la=P(r['logged_at']); a=float(r['ask'])
    except: continue
    if not (D0<=r['tip'][:10]<=D1) or la>=tip or not (0<a<1): continue
    k=(r['ticker'],r['side'])
    if k not in last or la>last[k][0]: last[k]=(la,a,r['market'],r['tip'])
res={}
for f in (RES,CACHE):
    if os.path.exists(f):
        for l in open(f):
            try: x=json.loads(l); res[x['ticker']]=x.get('result')
            except: pass
need=sorted({t for t,_ in last if res.get(t) not in ('yes','no')})
fetched=0
with open(CACHE,'a') as cf:
    for i in range(0,len(need),100):
        b=need[i:i+100]
        u='https://api.elections.kalshi.com/trade-api/v2/markets?limit=1000&tickers='+','.join(b)
        try: js=json.load(urllib.request.urlopen(u,timeout=30))
        except Exception as e: print('fetch err',e); continue
        fetched+=1
        for m in js.get('markets',[]):
            res[m['ticker']]=m.get('result')
            if m.get('result') in ('yes','no'): cf.write(json.dumps({'ticker':m['ticker'],'result':m['result'],'status':m.get('status')})+'\n')
fee=lambda p: math.ceil(0.07*p*(1-p)*10000-1e-9)/10000
rows=[]; excl=0
for (t,s),(la,a,mk,tip) in last.items():
    r=res.get(t)
    if r not in ('yes','no'): excl+=1; continue
    win=1.0 if r==s else 0.0
    rows.append(dict(g=t.split('-')[1],mk=mk,side=s,ask=a,win=win,pnl=win-a-fee(a),cost=a+fee(a),half='A' if tip[:10]<='2026-12-05' else 'B'))
def stat(rs,boot=True):
    if not rs: return None
    n=len(rs); G=collections.defaultdict(list)
    for r in rs: G[r['g']].append(r)
    roi=sum(r['pnl'] for r in rs)/sum(r['cost'] for r in rs)
    o=dict(n=n,games=len(G),hit=round(sum(r['win'] for r in rs)/n,4),ask=round(sum(r['ask'] for r in rs)/n,4),roi=round(roi,4))
    o['hit_minus_ask']=round(o['hit']-o['ask'],4)
    if boot and len(G)>=5:
        rnd=random.Random(20261208); keys=list(G); bs=[]
        agg={k:(sum(r['pnl'] for r in G[k]),sum(r['cost'] for r in G[k])) for k in keys}
        for _ in range(2000):
            p=c=0
            for k in (rnd.choice(keys) for _ in keys): p+=agg[k][0]; c+=agg[k][1]
            bs.append(p/c)
        bs.sort(); o['ci']=[round(bs[49],4),round(bs[1949],4)]
    for h in 'AB':
        hr=[r for r in rs if r['half']==h]
        if hr: o['roi_half_'+h]=round(sum(r['pnl'] for r in hr)/sum(r['cost'] for r in hr),4)
    return o
B=[(0.01,0.25),(0.25,0.5),(0.5,0.75),(0.75,0.9),(0.9,0.95),(0.95,0.995)]
bk=lambda a: next((f'{lo:.2f}-{hi:.2f}' for lo,hi in B if lo<=a<hi),None)
out=dict(window=[D0,D1],legs_pre_tip=len(last),scored=len(rows),excluded_unsettled=excl,api_batches=fetched,
 primary_ask_ge_090=stat([r for r in rows if r['ask']>=0.90]),buckets={},by_market={})
for lo,hi in B:
    out['buckets'][bk(lo)]=stat([r for r in rows if lo<=r['ask']<hi])
for mk in ('spread','total','moneyline'):
    for s in ('yes','no'):
        for lo,hi in B:
            st=stat([r for r in rows if r['mk']==mk and r['side']==s and lo<=r['ask']<hi],boot=False)
            if st: out['by_market'][f'{mk}|{s}|{bk(lo)}']=st
json.dump(out,open(OUT+f'/sweep17_H20_results_{D0}_{D1}.json','w'),indent=1)
print(json.dumps({k:v for k,v in out.items() if k!='by_market'},indent=1))
for k,v in out['by_market'].items():
    if v['n']>=30: print(k,v)
