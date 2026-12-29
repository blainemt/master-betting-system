#!/usr/bin/env python3
"""Round 195 fixed, exposed, long-only paper-allocation diagnostic."""
from collections import Counter, defaultdict
from decimal import Decimal, ROUND_CEILING
from pathlib import Path
import hashlib, json, math
import numpy as np

root = Path('research/model_continuous/round_195')
source = Path('research/model_continuous/round_194/legs.jsonl')
rows = [json.loads(line) for line in source.open()]
paired = [r for r in rows if r['status'] == 'graded' and r.get('p') is not None and r.get('ask') is not None]
paired.sort(key=lambda r: (r['ticket'], r['leg_index']))
unique = {}
for r in paired:
    unique.setdefault((r['ticket_date_pt'], r['ticker'], r['side']), r)
selected = []
for r in unique.values():
    p, ask = float(r['p']), float(r['ask'])
    if not (r.get('game') and 0 < ask < 1 and 0 <= p < .95):
        continue
    a = Decimal(str(r['ask']))
    fee = (Decimal('100') * Decimal('0.07') * a * (1-a)).to_integral_value(rounding=ROUND_CEILING) / 100
    cost = float(a + fee)
    if cost < 1 and p > cost:
        selected.append({**r, 'fee':float(fee), 'cost':cost})

groups = defaultdict(list)
for r in selected: groups[r['ticket_date_pt']].append(r)
daily = []
for day, group in sorted(groups.items()):
    p = np.array([r['p'] for r in group],dtype=float)
    ask = np.array([r['ask'] for r in group],dtype=float)
    c = np.array([r['cost'] for r in group],dtype=float)
    hit = np.array([r['hit'] for r in group],dtype=float)
    shares = p-ask
    weights = (p-c)/(1-c)
    brier_shares = 100*shares/np.sum(shares*c)
    kelly_shares = 100*(weights/weights.sum())/c
    equal_shares = 100/len(group)/c
    out = {'date':day, 'n':len(group), 'games':len({r['game'] for r in group}), 'hits':int(hit.sum())}
    for name, counts in [('brier_gradient',brier_shares),('kelly_like',kelly_shares),('equal_dollar',equal_shares)]:
        assert abs(float(np.sum(counts*c))-100)<1e-8
        out[name] = float(np.sum(counts*(hit-c))/100)
    daily.append(out)
assert daily
rng = np.random.default_rng(195)
idx = rng.integers(0,len(daily),size=(5000,len(daily)))
res = {'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
       'prereg_sha256':hashlib.sha256((root/'PREREG.md').read_bytes()).hexdigest(),
       'paired_occurrences':len(paired), 'paired_distinct_date_ticker_side':len(unique),
       'paired_games':len({r['game'] for r in unique.values() if r.get('game')}),
       'selected_n':len(selected), 'selected_games':len({r['game'] for r in selected}),
       'selected_dates':len(daily), 'selected_hits':sum(r['hit'] for r in selected),
       'mean_p':float(np.mean([r['p'] for r in selected])),
       'mean_ask':float(np.mean([r['ask'] for r in selected])),
       'sports':dict(Counter(r['sport'] for r in selected)), 'daily':daily}
p = np.array([r['p'] for r in selected],dtype=float); a = np.array([r['ask'] for r in selected],dtype=float); y=np.array([r['hit'] for r in selected],dtype=float)
pc=np.clip(p,.001,.999); ac=np.clip(a,.001,.999)
res['model_minus_ask_brier']=float(np.mean((p-y)**2-(a-y)**2))
res['model_minus_ask_logloss']=float(np.mean((-y*np.log(pc)-(1-y)*np.log1p(-pc))-(-y*np.log(ac)-(1-y)*np.log1p(-ac))))
for n in ['brier_gradient','kelly_like','equal_dollar']: res[n+'_mean_return']=float(np.mean([d[n] for d in daily]))
b=np.array([d['brier_gradient'] for d in daily]);
for name in ['kelly_like','equal_dollar']:
    delta=b-np.array([d[name] for d in daily]); v=delta[idx].mean(axis=1)
    res['brier_minus_'+name]={'mean':float(delta.mean()),'date_bootstrap_95':list(map(float,np.quantile(v,[.025,.975])))}
(root/'results.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n')
print(json.dumps(res,indent=2,sort_keys=True))
