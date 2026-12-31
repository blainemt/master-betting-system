#!/usr/bin/env python3
"""GB-221: model-market agreement, sharp confirmation, edge sign, on placed unique legs and pool candidates."""
import json, glob, re, collections, math
import numpy as np
from pathlib import Path
ROOT = Path('/workspace/master-betting'); OUT = ROOT/'research/accel'
R = json.load(open(OUT/'market_results.json')); L = json.load(open(OUT/'legs.json'))
MON = {m: i+1 for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}
DR = re.compile(r"-(\d\d)([A-Z]{3})(\d\d)")
def tdate(tk):
    m = DR.search(tk or ''); return f"20{m.group(1)}-{MON[m.group(2)]:02d}-{int(m.group(3)):02d}" if m else None
def out(tk, side):
    r = R.get(tk)
    if not r or r.get('result') not in ('yes', 'no'): return None
    return int(r['result'] == side)
def num(x): return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else None
def wilson(k, n, z=1.96):
    if n == 0: return [None, None]
    p = k/n; d = 1+z*z/n; c = (p+z*z/(2*n))/d; h = z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return [round(c-h, 3), round(c+h, 3)]
def man(t):
    t = str(t or '').lower(); return any(x in t for x in ('blaine', 'untracked', 'rinser'))

def per(pt):
    if pt < '2026-12-15': return None
    if pt < '2026-12-27T12:22': return 'P0 Dec15-27'
    if pt < '2026-12-30T00:00': return 'P1 Dec27-29'
    if pt < '2026-12-30T08:00': return 'D30 AM'
    return 'D30 08:45+'

U = {}
for l in sorted([l for l in L if l['outcome'] in ('hit', 'miss') and l['placed_at']], key=lambda l: str(l['placed_at'])):
    if man(l['tag']): continue
    U.setdefault((l['market_ticker'], l['side']), l)
res = {'placed': {}, 'pool': {}}
print('PLACED unique legs: model_p vs ask')
for p in ['P0 Dec15-27', 'P1 Dec27-29', 'D30 AM', 'D30 08:45+']:
    rows = [l for l in U.values() if per(str(l['placed_at'])[:16]) == p]
    c = collections.defaultdict(lambda: [0, 0])
    for l in rows:
        mp = num(l['p_cal']) if num(l['p_cal']) is not None else num(l['model_p']); a = num(l['side_ask'])
        if mp is None or a is None: b = 'no_p_or_ask'
        elif l['src_class'] == 'market_derived': b = 'sharp_sourced(model_p~market)'
        elif mp >= a + 0.02: b = 'model>=ask+2c'
        elif mp >= a - 0.02: b = 'model~ask(+-2c)'
        else: b = 'model<ask-2c'
        c[b][0] += 1; c[b][1] += l['outcome'] == 'hit'
    res['placed'][p] = {k: dict(n=v[0], hits=v[1], hit=round(v[1]/v[0], 3), ci=wilson(v[1], v[0])) for k, v in c.items()}
    print(' ', p, {k: f"{v[1]}/{v[0]}" for k, v in sorted(c.items())})

# pool candidates: sharp confirmation
print('POOL candidates (ask 0.85-0.95): model vs sharp agreement')
pools = collections.defaultdict(dict)
for f in sorted(glob.glob(str(ROOT/'data/prewarm_pool/pool_*.json'))):
    d = json.load(open(f))
    for l in d.get('legs', []):
        tk = l.get('market_ticker') or l['ticker']
        pools[tdate(tk)].setdefault((tk, str(l['side']).lower()), l)
for day in ['2026-12-27', '2026-12-28', '2026-12-29', '2026-12-30']:
    c = collections.defaultdict(lambda: [0, 0])
    for (tk, side), l in pools[day].items():
        o = out(tk, side); a = num(l.get('side_ask'))
        if o is None or a is None or not (0.85 <= a <= 0.95): continue
        ps = l.get('prob_source'); mp = num(l.get('model_p')); sp = num(l.get('sharp_p'))
        if ps in ('model', 'model+sharp') and mp is not None:
            if sp is not None:
                b = 'model & sharp>=ask' if sp >= a else 'model, sharp<ask'
                if mp < a: b += ' (model<ask)'
            else:
                b = 'model, no sharp'
        elif ps == 'sharp':
            b = 'sharp-only'
        else:
            b = 'no prob'
        c[b][0] += 1; c[b][1] += o
    res['pool'][day] = {k: dict(n=v[0], hits=v[1], hit=round(v[1]/v[0], 3), ci=wilson(v[1], v[0])) for k, v in c.items()}
    print(' ', day, {k: f"{v[1]}/{v[0]}" for k, v in sorted(c.items())})

# placed legs with sharp_p available
print('PLACED legs with sharp_p logged')
c = collections.defaultdict(lambda: [0, 0])
for l in U.values():
    p = per(str(l['placed_at'])[:16]); sp = num(l['sharp_p']); a = num(l['side_ask'])
    if p is None or sp is None or a is None: continue
    b = (p, 'sharp>=ask' if sp >= a else 'sharp<ask')
    c[b][0] += 1; c[b][1] += l['outcome'] == 'hit'
for k in sorted(c): print('  ', k, f"{c[k][1]}/{c[k][0]}")
res['placed_sharp'] = {f'{k[0]}|{k[1]}': dict(n=v[0], hits=v[1]) for k, v in c.items()}
json.dump(res, open(OUT/'agreement.json', 'w'), indent=1)
