#!/usr/bin/env python3
"""Sweep 19 H22 scoring (prereg: prereg_2026-12-09_sweep19_H22_drift_information.md). Paper only, read-only inputs."""
import json, random, collections, os
D = os.path.dirname(os.path.abspath(__file__))
S = json.load(open(os.path.join(D, 'sweep19', 'sample.json')))
K = json.load(open(os.path.join(D, 'sweep19', 'known_results.json')))
legs, excl = [], collections.Counter()
for s in S:
    r = s['result']
    if r not in ('hit', 'miss'):
        if r == 'void': excl['void'] += 1; continue
        mr = K.get(s['event_key'])
        if mr is None: excl['not_found'] += 1; continue
        if mr not in ('yes', 'no'): excl['unsettled_or_void:' + (mr or 'blank')] += 1; continue
        r = 'hit' if mr == s['side'] else 'miss'
        src = 'api'
    else: src = 'ledger'
    a = float(s['pick_ask']); b = float(s['pick_bid']) if s['pick_bid'] else None
    if b is None: excl['no_bid'] += 1; continue
    pm = (a + b) / 2; cm = float(s['close_prob']); d = float(s['clv_mid_pts'])
    fee = 0.07 * a * (1 - a); y = 1.0 if r == 'hit' else 0.0
    g = 'A' if d <= -0.02 + 1e-9 else ('F' if d >= 0.02 - 1e-9 else 'Z')
    ca = min(0.99, cm + (a - b) / 2); cfee = 0.07 * ca * (1 - ca)
    legs.append(dict(game=s['event_key'].split('-')[1] if '-' in s['event_key'] else s['event_key'], sport=s['sport'], half='early' if s['slate_date'] <= '2026-11-27' else 'late',
        grp=g, y=y, ask=a, pm=pm, cm=cm, roi=(y - a - fee) / (a + fee), roi_close=(y - ca - cfee) / (ca + cfee), bp=(pm - y) ** 2, bc=(cm - y) ** 2, src=src))
random.seed(19)
def boot(L, stat, reps=2000):
    G = collections.defaultdict(list)
    for l in L: G[l['game']].append(l)
    keys = list(G); out = []
    for _ in range(reps):
        smp = [l for k in random.choices(keys, k=len(keys)) for l in G[k]]
        v = stat(smp)
        if v is not None: out.append(v)
    out.sort(); return (round(out[int(.025 * len(out))], 4), round(out[int(.975 * len(out)) - 1], 4)) if out else None
mean = lambda L, k: sum(l[k] for l in L) / len(L) if L else None
def diffFA(L):
    F = [l for l in L if l['grp'] == 'F']; A = [l for l in L if l['grp'] == 'A']
    return mean(F, 'roi') - mean(A, 'roi') if F and A else None
def brier(L): return mean(L, 'bc') - mean(L, 'bp') if L else None
def block(L):
    o = {'n': len(L), 'games': len({l['game'] for l in L})}
    for g in 'AZF':
        G = [l for l in L if l['grp'] == g]
        o[g] = {'n': len(G), 'hit': round(mean(G, 'y'), 4) if G else None, 'mean_ask': round(mean(G, 'ask'), 4) if G else None,
                'hit_minus_ask': round(mean(G, 'y') - mean(G, 'ask'), 4) if G else None, 'roi': round(mean(G, 'roi'), 4) if G else None,
                'roi_ci': boot(G, lambda x: mean(x, 'roi'), 1000) if len(G) >= 20 else None}
    v = diffFA(L); o['H22a_F_minus_A_roi'] = round(v, 4) if v is not None else None; o['H22a_ci'] = boot(L, diffFA) if v is not None else None
    o['H22b_brier_close_minus_pick'] = round(brier(L), 5); o['H22b_ci'] = boot(L, brier)
    o['H22c_roi_pick_ask'] = round(mean(L, 'roi'), 4); o['H22c_roi_close_approx'] = round(mean(L, 'roi_close'), 4)
    o['H22c_close_minus_pick_ci'] = boot(L, lambda x: mean(x, 'roi_close') - mean(x, 'roi'), 1000)
    return o
out = {'excluded': dict(excl), 'src': dict(collections.Counter(l['src'] for l in legs)), 'pooled': block(legs)}
for h in ('early', 'late'): out['half_' + h] = block([l for l in legs if l['half'] == h])
for sp in ('nba', 'nhl', 'ncaab', 'nfl'):
    L = [l for l in legs if l['sport'] == sp]
    if len(L) >= 30: out['sport_' + sp] = block(L)
json.dump(out, open(os.path.join(D, 'sweep19_H22_results.json'), 'w'), indent=1)
print(json.dumps(out, indent=1))
