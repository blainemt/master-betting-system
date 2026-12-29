#!/usr/bin/env python3
"""Sweep 2 fetcher: public Kalshi API reads only (no auth, no orders). Caches JSON."""
import json, os, time, urllib.request, urllib.error, ast
BASE="https://api.elections.kalshi.com/trade-api/v2"
ROOT="/workspace/master-betting"
CACHE="/workspace/scratch/market_scout_2026-12-01/sweep2_cache"
os.makedirs(CACHE, exist_ok=True)
def get(path, key):
    fp=os.path.join(CACHE, key.replace('/','_')+'.json')
    if os.path.exists(fp):
        return json.load(open(fp))
    for a in range(5):
        try:
            with urllib.request.urlopen(BASE+path, timeout=20) as r:
                d=json.load(r); json.dump(d, open(fp,'w')); time.sleep(0.12); return d
        except urllib.error.HTTPError as e:
            if e.code==429: time.sleep(2*(a+1)); continue
            if e.code==404: json.dump({"_404":True}, open(fp,'w')); return {"_404":True}
            time.sleep(1)
        except Exception: time.sleep(1+a)
    return None
def parse(v):
    if isinstance(v,(list,dict)): return v
    try: return json.loads(v)
    except Exception: return ast.literal_eval(v)
fills=json.load(open(ROOT+'/research/risk/raw/fills.json'))
first={}
for f in fills:
    if f['action']=='buy' and f['ticker'].startswith('KXMVE'):
        first[f['ticker']]=min(first.get(f['ticker'],10**12), f['ts'])
from concurrent.futures import ThreadPoolExecutor
POOL=ThreadPoolExecutor(8)
out=[]
for i,(t,ts) in enumerate(sorted(first.items(), key=lambda x:x[1])):
    m=get('/markets/'+t, 'combo_'+t)
    if not m or '_404' in m: out.append({'combo':t,'ts':ts,'err':'combo_missing'}); continue
    m=m['market']; legs=parse(m.get('mve_selected_legs') or '[]')
    rec={'combo':t,'ts':ts,'combo_result':m.get('result'),'combo_status':m.get('status'),'combo_settle':m.get('settlement_value_dollars'),'legs':[]}
    def one(L):
        lt=L['market_ticker']; side=L.get('side','yes')
        lm=get('/markets/'+lt, 'leg_'+lt)
        lmm=(lm or {}).get('market',{})
        series=lt.split('-')[0]
        c=get(f'/series/{series}/markets/{lt}/candlesticks?start_ts={ts-1800}&end_ts={ts}&period_interval=1', f'cdl_{lt}_{ts}')
        ask=None
        for cd in reversed((c or {}).get('candlesticks',[]) or []):
            ya=(cd.get('yes_ask') or {}); yb=(cd.get('yes_bid') or {})
            yac=ya.get('close_dollars', ya.get('close')); ybc=yb.get('close_dollars', yb.get('close'))
            try:
                if side=='yes' and yac is not None:
                    v=float(yac); v=v/100 if v>1 else v
                    if 0<v<1: ask=v; break
                if side=='no' and ybc is not None:
                    v=float(ybc); v=v/100 if v>1 else v
                    if 0<v<1: ask=1-v; break
            except Exception: pass
        return ({'leg':lt,'event':L.get('event_ticker'),'side':side,'result':lmm.get('result'),'status':lmm.get('status'),'settle':lmm.get('settlement_value_dollars'),'ask':ask})
    rec['legs']=list(POOL.map(one, legs))
    out.append(rec)
    if i%20==0: print(i, len(first), flush=True)
json.dump(out, open('/workspace/scratch/market_scout_2026-12-01/sweep2_legs.json','w'))
print('DONE', len(out))
