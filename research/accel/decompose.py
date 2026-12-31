#!/usr/bin/env python3
"""GB-221: shift-share (Kitagawa) decomposition of hit-rate change between periods, plus slate-luck check."""
import json, re, collections
import numpy as np
from pathlib import Path
OUT = Path('/workspace/master-betting/research/accel')
L = json.load(open(OUT/'legs.json'))
GAME = re.compile(r"-(\d\d[A-Z]{3}\d\d(?:\d{4})?[A-Z]+)")
def manual(l):
    t = str(l['tag'] or '').lower(); return any(x in t for x in ('blaine', 'untracked', 'rinser'))
def P(l):
    for k in ('p_cal', 'model_p'):
        if isinstance(l[k], (int, float)): return l[k]
ls = sorted([l for l in L if l['outcome'] in ('hit', 'miss') and l['placed_at']], key=lambda l: str(l['placed_at']))
U = {}
for l in ls:
    k = (l['market_ticker'], l['side'])
    if k not in U and not manual(l): U[k] = l
U = list(U.values())
for l in U:
    l['hit'] = int(l['outcome'] == 'hit'); l['p'] = P(l); l['pt'] = str(l['placed_at'])[:16]
    a = l['side_ask']
    l['ask_band'] = 'noask' if not isinstance(a, (int, float)) else ('<0.85' if a < .85 else '0.85-0.90' if a < .9 else '0.90-0.95' if a < .95 else '0.95+')
    l['mkt_grp'] = ('period' if l['market'][:2] in ('1H','2H','1Q','2Q','3Q','4Q') else 'prop' if l['market'].startswith('prop') else l['market'])
    l['model_grp'] = 'real_model' if l['src_class'] in ('real_model','model_p_unlabeled') else l['src_class']

def sel(a, b, ge85=False):
    r = [l for l in U if a <= l['pt'] < b]
    return [l for l in r if l['p'] is not None and l['p'] >= .85] if ge85 else r

def kitagawa(A, B, key):
    ca = collections.defaultdict(lambda: [0, 0]); cb = collections.defaultdict(lambda: [0, 0])
    for l in A: ca[l[key]][0] += 1; ca[l[key]][1] += l['hit']
    for l in B: cb[l[key]][0] += 1; cb[l[key]][1] += l['hit']
    cats = set(ca) | set(cb)
    ha = sum(l['hit'] for l in A)/len(A); hb = sum(l['hit'] for l in B)/len(B)
    mix = rate = 0.0; rows = []
    for c in cats:
        na, ha_ = ca[c]; nb, hb_ = cb[c]
        sa = na/len(A); sb = nb/len(B)
        ra = ha_/na if na else (hb_/nb if nb else 0); rb = hb_/nb if nb else ra
        m = (sb - sa) * (ra + rb)/2; rr = (rb - ra) * (sa + sb)/2
        mix += m; rate += rr
        rows.append((c, round(sa, 3), round(sb, 3), round(ra, 3), round(rb, 3), na, nb, round(m, 4), round(rr, 4)))
    return dict(total=round(hb-ha, 4), mix=round(mix, 4), within=round(rate, 4), rows=sorted(rows, key=lambda r: -abs(r[7]) - abs(r[8])))

res = {}
for (na, A_), (nb, B_) in [(('P0', ('2026-12-15', '2026-12-27T12:22')), ('P1', ('2026-12-27T12:22', '2026-12-30T04:41'))),
                          (('P0', ('2026-12-15', '2026-12-27T12:22')), ('D30', ('2026-12-30T00:00', '2026-12-31'))),
                          (('P1', ('2026-12-27T12:22', '2026-12-30T04:41')), ('D30b', ('2026-12-30T08:00', '2026-12-31')))]:
    for ge in (False, True):
        A = sel(*A_, ge85=ge); B = sel(*B_, ge85=ge)
        tag = f"{na}->{nb}{'_ge85' if ge else ''}"
        res[tag] = {}
        print('=====', tag, 'nA', len(A), 'nB', len(B))
        for key in ('ask_band', 'sport', 'mkt_grp', 'side', 'model_grp'):
            k = kitagawa(A, B, key); res[tag][key] = k
            print(f"  {key}: total {k['total']:+.4f} = mix {k['mix']:+.4f} + within {k['within']:+.4f}")
            for r in k['rows'][:6]: print('      ', r)

# slate luck: expected hits from ask (market) per slate vs actual, unique legs
print('===== slate: actual vs market-implied (ask) and predicted')
sl = collections.defaultdict(list)
for l in U:
    if l['slate'] >= '2026-12-15': sl[l['slate']].append(l)
S = []
for d in sorted(sl):
    r = sl[d]; aa = [l for l in r if isinstance(l['side_ask'], (int, float))]
    if not aa: continue
    act = sum(l['hit'] for l in aa)/len(aa); exp = float(np.mean([l['side_ask'] for l in aa]))
    # game-clustered sd of residual
    S.append(dict(slate=d, n=len(aa), actual=round(act, 4), ask=round(exp, 4), resid=round(act-exp, 4)))
    print('  ', S[-1])
res['slate_resid'] = S
json.dump(res, open(OUT/'decomposition.json', 'w'), indent=1, default=str)
