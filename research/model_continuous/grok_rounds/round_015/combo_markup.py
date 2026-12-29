#!/usr/bin/env python3
"""Round 015 descriptive combo price check: real Kalshi combo fills, price/contract vs product of leg asks from forward_tracker log (latest snapshot at/before placement)."""
import json, collections
from datetime import datetime
from pathlib import Path
import numpy as np
H=Path(__file__).resolve().parent
rows=[json.loads(l) for l in open('/workspace/master-betting/data/real_kalshi_combos.jsonl')]+[json.loads(l) for l in open('/workspace/master-betting/data/real_kalshi_combos_backfill.jsonl')]
combos={}
for r in rows:
    legs=r.get('legs'); t=r.get('ts_pt') or r.get('placed_at'); k=r.get('ticker') or r.get('market_ticker')
    if not legs or not t or not k or not isinstance(legs,list): continue
    c=r.get('contracts'); cost=r.get('cost')
    if not c or not cost: continue
    try: lt=[(l['ticker'],l['side']) for l in legs]
    except Exception: continue
    combos.setdefault(k,dict(t=datetime.fromisoformat(t),legs=lt,price=cost/c,n=len(lt)))
need={x for v in combos.values() for x in v['legs']}
snaps=collections.defaultdict(list)
with open('/workspace/master-betting/research/forward_tracker/log.jsonl') as fh:
    for ln in fh:
        if '"leg":"' not in ln: continue
        i=ln.find('"leg":"'); leg=ln[i+7:ln.find('"',i+7)]
        tk,sd=leg.rsplit(':',1)
        if (tk,sd) not in need: continue
        r=json.loads(ln); snaps[(tk,sd)].append((datetime.fromisoformat(r['logged_at']),r['ask'],r.get('bid')))
out=[]
for k,v in combos.items():
    asks=[];ok=True
    for lg in v['legs']:
        s=[x for x in snaps.get(lg,[]) if x[0]<=v['t']]
        if not s: ok=False; break
        x=max(s); 
        if (v['t']-x[0]).total_seconds()>3*3600: ok=False; break
        asks.append(x[1])
    if not ok: continue
    pts_no=collections.Counter(tk.rsplit('-',2)[1] for tk,sd in v['legs'] if tk.startswith('KXNBAPTS') and sd=='no')
    out.append(dict(k=k,n=v['n'],mk=v['price']/np.prod(asks),maxg=max(pts_no.values()) if pts_no else 0,allpts=all(tk.startswith('KXNBAPTS') for tk,_ in v['legs'])))
print('combos with legs+price',len(combos),'| all legs priced in tracker within 3h before placement:',len(out))
for lo,hi in [(0,0),(1,3),(4,7),(8,99)]:
    s=[o['mk'] for o in out if lo<=o['maxg']<=hi]
    if s: print(f' max NBA points-NO legs on one game {lo}-{hi}: n={len(s)} median markup price/prod(ask) {np.median(s):.3f} (IQR {np.percentile(s,25):.3f}-{np.percentile(s,75):.3f}); median legs {np.median([o["n"] for o in out if lo<=o["maxg"]<=hi])}')
