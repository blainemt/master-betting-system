#!/usr/bin/env python3
"""GB-221: luck vs skill. Game-clustered slate residuals vs ask; Poisson-binomial tail probs;
ticket-win decomposition into leg accuracy vs legs-per-ticket."""
import json, re, collections, math
import numpy as np
from pathlib import Path
OUT = Path('/workspace/master-betting/research/accel')
L = json.load(open(OUT/'legs.json')); T = json.load(open(OUT/'tickets_raw.json'))
rng = np.random.default_rng(11)
GAME = re.compile(r"-(\d\d[A-Z]{3}\d\d(?:\d{4})?[A-Z]+)")
def game(tk):
    m = GAME.search(tk or ''); return m.group(1) if m else tk
def manual_tag(t):
    t = str(t or '').lower(); return any(x in t for x in ('blaine', 'untracked', 'rinser'))
def P(l):
    for k in ('p_cal', 'model_p'):
        if isinstance(l[k], (int, float)): return l[k]
ls = sorted([l for l in L if l['outcome'] in ('hit', 'miss') and l['placed_at']], key=lambda l: str(l['placed_at']))
U = {}
for l in ls:
    k = (l['market_ticker'], l['side'])
    if k not in U and not manual_tag(l['tag']): U[k] = l
U = list(U.values())
for l in U:
    l['hit'] = int(l['outcome'] == 'hit'); l['p'] = P(l); l['g'] = game(l['market_ticker'])

def pb_tail(ps, k):
    """P(X >= k) for independent Bernoulli(ps)."""
    d = np.zeros(len(ps)+1); d[0] = 1
    for p in ps:
        d[1:] = d[1:]*(1-p) + d[:-1]*p; d[0] *= (1-p)
    return float(d[k:].sum())

res = {}
# slate residuals with game-cluster bootstrap
print('slate n_with_ask actual ask resid boot95 z_cluster')
S = []
for d in sorted(set(l['slate'] for l in U)):
    if d < '2026-12-15': continue
    r = [l for l in U if l['slate'] == d and isinstance(l['side_ask'], (int, float))]
    if len(r) < 10: continue
    resid = np.mean([l['hit'] - l['side_ask'] for l in r])
    by = collections.defaultdict(list)
    for l in r: by[l['g']].append(l['hit'] - l['side_ask'])
    gl = list(by.values()); bs = []
    for _ in range(2000):
        s = [x for j in rng.integers(0, len(gl), len(gl)) for x in gl[j]]; bs.append(np.mean(s))
    lo, hi = np.percentile(bs, [2.5, 97.5]); sd = np.std(bs)
    ps = [l['side_ask'] for l in r]; k = sum(l['hit'] for l in r)
    row = dict(slate=d, n=len(r), games=len(gl), actual=round(k/len(r), 4), ask=round(float(np.mean(ps)), 4), resid=round(float(resid), 4),
               ci=[round(float(lo), 4), round(float(hi), 4)], pb_tail_indep=round(pb_tail(ps, k), 4))
    S.append(row); print(row)
res['slate'] = S

# period-level vs ask and vs predicted, with Poisson-binomial under independence and a game-cluster bootstrap p
def per(a, b, label):
    r = [l for l in U if a <= str(l['placed_at'])[:16] < b and isinstance(l['side_ask'], (int, float))]
    k = sum(l['hit'] for l in r)
    asks = [l['side_ask'] for l in r]
    rp = [l for l in r if l['p'] is not None]
    by = collections.defaultdict(list)
    for l in r: by[l['g']].append(l['hit'] - l['side_ask'])
    gl = list(by.values()); bs = []
    for _ in range(3000):
        s = [x for j in rng.integers(0, len(gl), len(gl)) for x in gl[j]]; bs.append(np.mean(s))
    out = dict(label=label, n=len(r), hits=k, games=len(gl), actual=round(k/len(r), 4), ask=round(float(np.mean(asks)), 4),
               pred=round(float(np.mean([l['p'] for l in rp])), 4) if rp else None,
               resid_ci=[round(float(x), 4) for x in np.percentile(bs, [2.5, 97.5])],
               boot_p_resid_le0=round(float(np.mean(np.array(bs) <= 0)), 4),
               pb_tail_ask_indep=round(pb_tail(asks, k), 5),
               pb_tail_pred_indep=round(pb_tail([l['p'] for l in rp], sum(l['hit'] for l in rp)), 5) if rp else None)
    print(out); return out
res['periods_vs_market'] = [
    per('2026-12-15', '2026-12-27T12:22', 'P0'),
    per('2026-12-27T12:22', '2026-12-30T04:41', 'P1'),
    per('2026-12-30T00:00', '2026-12-31', 'D30'),
    per('2026-12-30T08:00', '2026-12-31', 'D30 08:45+'),
    per('2026-12-30T04:41', '2026-12-30T08:00', 'D30 AM'),
]

# ticket-level: leg-perfect rate, legs per ticket, and counterfactual ticket win prob
print('ticket periods')
def tper(a, b, label):
    ts = [t for t in T if t['placed_at'] and a <= str(t['placed_at'])[:16] < b and not manual_tag(t['tag'])]
    if not ts: return None
    perf = [1 if (t['n_miss'] or 0) == 0 else 0 for t in ts]
    nl = [sum(1 for l in t['legs'] if l.get('outcome') in ('hit', 'miss')) for t in ts]
    # per-ticket leg hit
    lh = []
    for t in ts:
        g = [l for l in t['legs'] if l.get('outcome') in ('hit', 'miss')]
        if g: lh.append(sum(l['outcome'] == 'hit' for l in g)/len(g))
    out = dict(label=label, tickets=len(ts), legperfect=sum(perf), rate=round(float(np.mean(perf)), 3),
               legs_per_ticket=round(float(np.mean(nl)), 1), mean_ticket_leg_hit=round(float(np.mean(lh)), 4),
               expected_perf_if_indep=round(float(np.mean([h**n for h, n in zip(lh, nl)])), 3))
    print(out); return out
res['tickets'] = [x for x in [
    tper('2026-12-15', '2026-12-27T12:22', 'P0'),
    tper('2026-12-27T12:22', '2026-12-30T00:00', 'Dec27-28'),
    tper('2026-12-29T00:00', '2026-12-30T00:00', 'Dec29'),
    tper('2026-12-30T00:00', '2026-12-31', 'D30')] if x]

# counterfactual: D30 tickets with P0 leg accuracy; P0 tickets with D30 leg accuracy and D30 leg count
d30 = [t for t in T if t['slate'] == '2026-12-30']
p0_leg = 0.8539; d30_leg = 0.9579
nl30 = [sum(1 for l in t['legs'] if l.get('outcome') in ('hit', 'miss')) for t in d30]
cf = dict(d30_tickets=len(d30), d30_legperfect=sum((t['n_miss'] or 0) == 0 for t in d30),
          d30_expected_legperfect_at_P0_acc=round(sum(p0_leg**n for n in nl30), 2),
          d30_expected_legperfect_at_P1_acc=round(sum(0.9082**n for n in nl30), 2),
          d30_expected_legperfect_at_own_acc=round(sum(d30_leg**n for n in nl30), 2),
          d30_mean_legs=round(float(np.mean(nl30)), 1))
p0t = [t for t in T if '2026-12-15' <= str(t['slate']) < '2026-12-27' and not manual_tag(t['tag'])]
nl0 = [sum(1 for l in t['legs'] if l.get('outcome') in ('hit', 'miss')) for t in p0t]
cf['P0_tickets'] = len(p0t); cf['P0_mean_legs'] = round(float(np.mean(nl0)), 1)
cf['P0_expected_legperfect_at_own_acc'] = round(sum(p0_leg**n for n in nl0), 2)
cf['P0_expected_legperfect_if_D30_acc'] = round(sum(d30_leg**n for n in nl0), 2)
cf['P0_expected_legperfect_if_D30_acc_and_D30_legs'] = round(len(p0t) * d30_leg**float(np.mean(nl30)), 2)
print(cf); res['ticket_counterfactual'] = cf
json.dump(res, open(OUT/'luck_and_tickets.json', 'w'), indent=1, default=str)
