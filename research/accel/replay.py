#!/usr/bin/env python3
"""GB-221 counterfactual replay: apply pre-specified historical gates to the same candidate pools
(data/prewarm_pool snapshots, union per slate day) and grade with public Kalshi results.
Descriptive attribution only; no rule is selected or tuned here. Dec 28-30 is inside the holdout:
reported as description of what each gate would have done, not used to choose thresholds."""
import json, glob, os, re, collections, math, sys
import numpy as np
from pathlib import Path
ROOT = Path('/workspace/master-betting'); OUT = ROOT/'research/accel'
sys.path.insert(0, str(ROOT))
from research.live_snipe import forward_recal as FR
from research.live_snipe.preplacement_check import kalshi_taker_fee_per_contract
R = json.load(open(OUT/'market_results.json'))
L = json.load(open(OUT/'legs.json'))
placed = collections.defaultdict(set)
for l in L:
    placed[l['slate']].add((l['market_ticker'], l['side']))
MON = {m: i+1 for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}
DR = re.compile(r"-(\d\d)([A-Z]{3})(\d\d)")
def tdate(tk):
    m = DR.search(tk or '')
    return f"20{m.group(1)}-{MON[m.group(2)]:02d}-{int(m.group(3)):02d}" if m else None
GAME = re.compile(r"-(\d\d[A-Z]{3}\d\d(?:\d{4})?[A-Z]+)")
def game(tk):
    m = GAME.search(tk or ''); return m.group(1) if m else tk

def num(x):
    return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else None

pools = collections.defaultdict(dict)
for f in sorted(glob.glob(str(ROOT/'data/prewarm_pool/pool_*.json'))):
    d = json.load(open(f))
    for l in d.get('legs', []):
        tk = l.get('market_ticker') or l.get('ticker'); side = str(l.get('side')).lower()
        day = tdate(tk)
        if day is None: continue
        k = (tk, side)
        if k not in pools[day]:
            pools[day][k] = dict(l)

def outcome(tk, side):
    r = R.get(tk)
    if not r or r.get('result') not in ('yes', 'no'): return None
    return int(r['result'] == side)

def model_p_of(l):
    ps = l.get('prob_source')
    if ps in ('model', 'model+sharp'):
        return num(l.get('model_p')) if num(l.get('model_p')) is not None else num(l.get('best_p'))
    return None

def recal(l):
    mp = model_p_of(l)
    if mp is None: return None
    try:
        rc = FR.recalibrate(mp, l)
        return rc.get('recal_p') if rc.get('active') else mp
    except Exception:
        return mp

def fee(a):
    try: return float(kalshi_taker_fee_per_contract(float(a), 1))
    except Exception: return 0.07*a*(1-a)

GATES = {
 'G0_pool_all': lambda l: True,
 'G1_ask_ge_0.80': lambda l: l['_ask'] is not None and l['_ask'] >= 0.80,
 'G2_ask_ge_0.85': lambda l: l['_ask'] is not None and 0.85 <= l['_ask'] <= 0.95,
 'G3_ask_ge_0.90': lambda l: l['_ask'] is not None and 0.90 <= l['_ask'] <= 0.97,
 'G4_bestp_ge_0.85': lambda l: l['_best'] is not None and l['_best'] >= 0.85 and l['_ask'] is not None and l['_ask'] <= 0.95,
 'G5_realmodel_p_ge_0.85': lambda l: l['_mp'] is not None and l['_mp'] >= 0.85 and l['_ask'] is not None and l['_ask'] <= 0.95,
 'G6_realmodel_recal85_askfee': lambda l: l['_rp'] is not None and l['_rp'] >= 0.85 and l['_ask'] is not None and 0.85 <= l['_ask'] <= 0.95 and l['_rp'] >= l['_ask'] + fee(l['_ask']),
 'G7_realmodel_recal87_askfee': lambda l: l['_rp'] is not None and l['_rp'] >= 0.87 and l['_ask'] is not None and l['_ask'] <= 0.95 and l['_rp'] >= l['_ask'] + fee(l['_ask']),
 'G8_sharp_only_bestp_ge_0.85': lambda l: l['_mp'] is None and l['_best'] is not None and l['_best'] >= 0.85 and l['_ask'] is not None and 0.85 <= l['_ask'] <= 0.95,
}

def wilson(k, n, z=1.96):
    if n == 0: return [None, None]
    p = k/n; d = 1+z*z/n; c = (p+z*z/(2*n))/d; h = z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return [round(c-h, 3), round(c+h, 3)]

res = {}
days = ['2026-12-27', '2026-12-28', '2026-12-29', '2026-12-30']
agg = collections.defaultdict(list)
for day in days:
    legs = []
    for (tk, side), l in pools.get(day, {}).items():
        o = outcome(tk, side)
        if o is None: continue
        l = dict(l); l['_ask'] = num(l.get('side_ask')); l['_best'] = num(l.get('best_p')); l['_mp'] = model_p_of(l)
        l['_rp'] = recal(l); l['_o'] = o; l['_g'] = game(tk); l['_placed'] = (tk, side) in placed.get(day, set())
        legs.append(l)
    res[day] = {'pool_graded': len(legs)}
    print('=====', day, 'pool legs graded', len(legs), 'placed-in-pool', sum(l['_placed'] for l in legs))
    for gname, fn in GATES.items():
        s = [l for l in legs if fn(l)]
        n = len(s); h = sum(l['_o'] for l in s)
        asks = [l['_ask'] for l in s if l['_ask'] is not None]
        bysport = collections.Counter(l.get('sport') for l in s)
        row = dict(n=n, hits=h, hit=round(h/n, 4) if n else None, ci=wilson(h, n), games=len(set(l['_g'] for l in s)),
                   ask=round(float(np.mean(asks)), 4) if asks else None,
                   placed_share=round(sum(l['_placed'] for l in s)/n, 3) if n else None,
                   sport=dict(bysport.most_common()))
        res[day][gname] = row
        agg[gname].extend(s)
        print(f"  {gname:32s} n={n:5d} hit={row['hit']} ci={row['ci']} ask={row['ask']} games={row['games']} sports={row['sport']}")

print('===== pooled Dec 27-30 (candidate pools)')
res['pooled'] = {}
for gname, s in agg.items():
    n = len(s); h = sum(l['_o'] for l in s)
    # game cluster bootstrap CI
    by = collections.defaultdict(list)
    for l in s: by[l['_g']].append(l['_o'])
    gl = list(by.values()); rng = np.random.default_rng(3); bs = []
    for _ in range(1500):
        bs.append(np.mean([x for j in rng.integers(0, len(gl), len(gl)) for x in gl[j]]))
    row = dict(n=n, hits=h, hit=round(h/n, 4) if n else None, ci_game=[round(float(x), 4) for x in np.percentile(bs, [2.5, 97.5])], games=len(gl))
    res['pooled'][gname] = row
    print(f"  {gname:32s} n={n:5d} hit={row['hit']} gameCI={row['ci_game']} games={row['games']}")
# pooled pre-holdout Dec 27 only vs holdout Dec 28-30 split already per day
json.dump(res, open(OUT/'replay_pools.json', 'w'), indent=1, default=str)
