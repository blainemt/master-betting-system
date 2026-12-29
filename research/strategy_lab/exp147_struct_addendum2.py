#!/usr/bin/env python3
"""Exp 147 addendum 2: the addendum-1 regression table extrapolates (fitted PCT > 1 at posted 20x, but the observed PCT never
exceeds ~0.88 in any posted bin). Replace it with an EMPIRICAL table: after-fee PCT (geo mean) by posted-multiplier bin, night-cluster CI,
halves, and EV_hat = PCT_bin x h^n at the bin's own legs and at n implied by leg ask .55/.70/.80/.90. PAPER / OFFLINE."""
import os, json, math, collections
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); rng = np.random.default_rng(1472); B = 2000
d = json.load(open(os.path.join(H, 'exp147_ticket_legs.json')))
P = [t for t in d if t['barred'] is False and len(t['legs']) >= 2 and all(L['ask'] for L in t['legs']) and all(L['v'] is not None for L in t['legs'])]
for t in P:
    t['pa'] = math.prod(L['ask'] for L in t['legs']); t['pct'] = t['pa'] / t['p_fill']; t['post'] = 1 / t['pa']; t['n'] = len(t['legs'])
nights = sorted(set(t['night'] for t in P)); half = nights[len(nights) // 2]
def h_of(s): return sum(L['v'] for t in s for L in t['legs']) / sum(L['ask'] for t in s for L in t['legs'])
def gp(s): return math.exp(np.mean([math.log(t['pct']) for t in s]))
def boot(s, f):
    g = collections.defaultdict(list)
    for t in s: g[t['night']].append(t)
    ks = list(g); out = []
    for _ in range(B):
        ss = [t for i in rng.integers(0, len(ks), len(ks)) for t in g[ks[i]]]; out.append(f(ss))
    return np.array(out)
def ci(v): return [round(float(np.percentile(v, 2.5)), 4), round(float(np.percentile(v, 97.5)), 4)]
OUT = {}; m = 0
for lo, hi in [(1, 30), (30, 100), (100, 300), (300, 1000), (1000, 3000), (3000, 1e12)]:
    s = [t for t in P if lo <= t['post'] < hi]; m += 1
    bp = boot(s, gp); bh = boot(s, h_of); bev = boot(s, lambda q: float(np.mean([t['pct'] * h_of(q) ** t['n'] for t in q])))
    ns = sorted(set(t['night'] for t in s))
    row = dict(n_tickets=len(s), date_min=ns[0], date_max=ns[-1], n_days=len(ns), TOO_SHORT=len(ns) < 14,
               n_games=len(set((L.get('event') or L['leg']).split('-')[1] if '-' in (L.get('event') or L['leg']) else L['leg'] for t in s for L in t['legs'])),
               mean_legs=round(float(np.mean([t['n'] for t in s])), 1), pct_geo=round(gp(s), 4), pct_ci=ci(bp), leg_h=round(h_of(s), 4), h_ci=ci(bh),
               EV_hat_own_legs=round(float(np.mean([t['pct'] * h_of(s) ** t['n'] for t in s])), 4), EV_ci=ci(bev), p_EV_ge_1=round(float(np.mean(bev >= 1)), 4),
               wins=sum(t['won'] for t in s), exp_wins_fill=round(sum(t['p_fill'] for t in s), 2))
    for per in ('EARLY', 'LATE'):
        q = [t for t in s if (t['night'] < half) == (per == 'EARLY')]
        if len(q) >= 5:
            qn = sorted(set(t['night'] for t in q))
            row[per] = dict(n=len(q), date_min=qn[0], date_max=qn[-1], n_days=len(qn), TOO_SHORT=len(qn) < 14, pct_geo=round(gp(q), 4), pct_ci=ci(boot(q, gp)),
                            EV_hat=round(float(np.mean([t['pct'] * h_of(q) ** t['n'] for t in q])), 4))
    # what-if leg ask a: n = ln(mid)/ln(1/a), EV = PCT_bin x 0.9846^n (pooled h; Exp 143 band h would lower .85+)
    mid = math.sqrt(lo * min(hi, 1e5))
    row['what_if_leg_ask'] = {a: dict(legs=round(math.log(mid) / math.log(1 / a), 1), EV=round(gp(s) * 0.9846 ** (math.log(mid) / math.log(1 / a)), 4),
                                      EV_upper=round(float(np.percentile(bp, 97.5)) * 0.9846 ** (math.log(mid) / math.log(1 / a)), 4)) for a in (0.55, 0.70, 0.80, 0.90)}
    OUT[f'posted_{lo}-{int(hi) if hi < 1e11 else "inf"}'] = row
OUT['m_cells_addendum2'] = m; OUT['late_half_starts'] = half
OUT['note'] = 'Addendum-1 regression table (EV>1 at 20x) is an extrapolation artifact and is WITHDRAWN; use this table.'
json.dump(OUT, open(os.path.join(H, 'exp147_struct_addendum2_results.json'), 'w'), indent=1)
for k, v in OUT.items():
    if isinstance(v, dict): print(k, json.dumps({x: v[x] for x in v if x != 'what_if_leg_ask'}), '\n   what_if', json.dumps(v['what_if_leg_ask']))
    else: print(k, v)
