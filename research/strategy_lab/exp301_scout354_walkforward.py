# Exp 301: Scout #354 walk-forward on the 80-85% cal_p band. Spec: exp301_scout354_SPEC.md (sha256 in exp301_scout354_SPEC.sha256). Read-only, paper only.
import json, math, hashlib, os, sys, random
from datetime import datetime
import numpy as np
ROOT = '/workspace/master-betting'; os.chdir(ROOT)
SL = 'research/strategy_lab'
spec_hash = hashlib.sha256(open(f'{SL}/exp301_scout354_SPEC.md','rb').read()).hexdigest()
locked = open(f'{SL}/exp301_scout354_SPEC.sha256').read().split()[0]
assert spec_hash == locked, 'spec hash mismatch'
def sha(p):
    h = hashlib.sha256()
    with open(p,'rb') as f:
        for b in iter(lambda: f.read(1<<20), b''): h.update(b)
    return h.hexdigest()
RES, LOG = 'research/forward_tracker/results.jsonl', 'research/forward_tracker/log.jsonl'
T = lambda s: datetime.fromisoformat(s.replace('Z','+00:00'))
res = {}
for l in open(RES):
    try: x = json.loads(l)
    except: continue
    if x.get('status') in ('finalized','settled') and x.get('result') in ('yes','no'): res[x['ticker']] = x['result']
last = {}
for l in open(LOG):
    try: x = json.loads(l)
    except: continue
    if x.get('src') != 'live' or x.get('cal_p') is None or x.get('ticker') not in res: continue
    try: lead = (T(x['tip']) - T(x['logged_at'])).total_seconds()/3600
    except: continue
    if lead < 0 or lead > 3: continue
    k = x['leg']
    if k not in last or x['logged_at'] > last[k]['logged_at']: last[k] = x
rows = []
n_eq_raw = n_raw = 0
for k, x in last.items():
    if x.get('ask') is None or x.get('bid') is None: continue
    side = str(x['side']).lower()
    mid = min(max((float(x['ask'])+float(x['bid']))/2, 0.005), 0.995)
    cal = min(max(float(x['cal_p']), 0.005), 0.995)
    if x.get('model_p') is not None:
        n_raw += 1; n_eq_raw += abs(float(x['model_p']) - float(x['cal_p'])) < 1e-9
    rows.append(dict(sport=x['sport'], date=x['tip'][:10], game=x.get('game_id') or x.get('event'), cal=cal, mid=mid,
                     y=1 if res[x['ticker']] == side else 0, cm=x.get('cal_method')))
dates = sorted(set(r['date'] for r in rows)); WF = set(dates[3:]); HOLD = set(d for d in dates if d >= '2026-12-14')
isCBB = lambda r: r['sport'] in ('ncaab','cbb','CBB','ncaamb')
band = lambda r, lo, hi: lo <= r['cal'] < hi
fav = lambda r: r['cal'] - r['mid'] >= 0.03
rule = lambda r: min(r['cal'], r['mid'] + 0.01) if fav(r) else r['cal']
C1 = lambda r: isCBB(r) and band(r, .80, .85) and fav(r)
# C4 walk-forward deltas
c1_all = sorted([r for r in rows if C1(r)], key=lambda r: r['date'])
wf_p = {}
for d in dates:
    prior = [r for r in c1_all if r['date'] < d]
    if len(prior) < 100: continue
    delta = float(np.mean([r['y'] - r['cal'] for r in prior]))
    for r in c1_all:
        if r['date'] == d: wf_p[id(r)] = (min(max(r['cal'] + delta, 0.01), 0.99), delta)
cells = {
 'C1_cbb_8085_fav_hit_minus_cal': (C1, lambda r: r['y'] - r['cal']),
 'C2_cbb_8085_fav_hit_minus_mid': (C1, lambda r: r['y'] - r['mid']),
 'C3_cbb_8085_all_brier_rule_minus_cal': (lambda r: isCBB(r) and band(r, .80, .85), lambda r: (rule(r)-r['y'])**2 - (r['cal']-r['y'])**2),
 'C4_cbb_8085_fav_wfshrink_brier_minus_cal': (lambda r: C1(r) and id(r) in wf_p, lambda r: (wf_p[id(r)][0]-r['y'])**2 - (r['cal']-r['y'])**2),
 'C5_nba_nhl_8085_fav_hit_minus_cal': (lambda r: r['sport'] in ('nba','nhl') and band(r, .80, .85) and fav(r), lambda r: r['y'] - r['cal']),
 'C6_cbb_8590_fav_hit_minus_cal': (lambda r: isCBB(r) and band(r, .85, .90) and fav(r), lambda r: r['y'] - r['cal']),
}
def boot(vals_by_game, B=2000, seed=301, alphas=(0.05, 0.05/6)):
    g = list(vals_by_game.values()); n = sum(len(v) for v in g)
    sums = np.array([sum(v) for v in g]); cnts = np.array([len(v) for v in g])
    rng = np.random.default_rng(seed); est = sums.sum()/n; bs = []
    for _ in range(B):
        i = rng.integers(0, len(g), len(g)); bs.append(sums[i].sum()/cnts[i].sum())
    bs = np.array(bs)
    return est, {f'{1-a:.4f}': [float(np.quantile(bs, a/2)), float(np.quantile(bs, 1-a/2))] for a in alphas}
out = dict(exp=301, spec_sha256=spec_hash, run_pt=datetime.now().astimezone().isoformat(timespec='seconds'),
           inputs={RES: sha(RES), LOG: sha(LOG)}, n_legs=len(rows), dates=dates, wf_dates=sorted(WF), holdout_dates=sorted(HOLD),
           model_p_eq_cal_share=(n_eq_raw/n_raw if n_raw else None), n_with_model_p=n_raw, cells={})
for name, (flt, stat) in cells.items():
    out['cells'][name] = {}
    for wn, ws in (('ALL', set(dates)), ('WF', WF), ('HOLDOUT', HOLD)):
        q = [r for r in rows if r['date'] in ws and flt(r)]
        if not q: out['cells'][name][wn] = dict(n=0); continue
        vg = {}
        for r in q: vg.setdefault(r['game'], []).append(stat(r))
        est, ci = boot(vg)
        out['cells'][name][wn] = dict(n=len(q), games=len(vg), n_dates=len(set(r['date'] for r in q)), est=est, ci95=ci['0.9500'], ci_bonf6=ci[f'{1-0.05/6:.4f}'],
                                      hit=float(np.mean([r['y'] for r in q])), mean_cal=float(np.mean([r['cal'] for r in q])), mean_mid=float(np.mean([r['mid'] for r in q])))
out['C1_per_date'] = {d: dict(n=len(v), hit_minus_cal=float(np.mean([r['y']-r['cal'] for r in v])), hit_minus_mid=float(np.mean([r['y']-r['mid'] for r in v])))
                      for d in dates for v in [[r for r in c1_all if r['date'] == d]] if v}
out['C4_deltas'] = {d: next((wf_p[id(r)][1] for r in c1_all if r['date']==d and id(r) in wf_p), None) for d in dates}
h1 = out['cells']['C1_cbb_8085_fav_hit_minus_cal']['HOLDOUT']; h3 = out['cells']['C3_cbb_8085_all_brier_rule_minus_cal']['HOLDOUT']; h2 = out['cells']['C2_cbb_8085_fav_hit_minus_mid']['HOLDOUT']
if (h1.get('n',0) >= 300 and h1['est'] > -0.02) or (h3.get('n',0) >= 300 and h3['ci95'][0] > 0): verdict = 'KILL'
elif h1.get('n',0) >= 300 and h1['n_dates'] >= 7 and h1['ci95'][1] < -0.02 and h2['ci95'][0] <= 0 <= h2['ci95'][1]: verdict = 'CONFIRM'
else: verdict = 'INCONCLUSIVE'
out['verdict'] = verdict; out['m_cells'] = 6
json.dump(out, open(f'{SL}/exp301_scout354_results.json','w'), indent=1)
print(json.dumps({k: out[k] for k in ('n_legs','dates','holdout_dates','model_p_eq_cal_share','n_with_model_p','verdict')}))
for n_, c in out['cells'].items():
    for wn, v in c.items():
        if v.get('n'): print(f"{n_:42s} {wn:8s} n {v['n']:5d} g {v['games']:4d} d {v['n_dates']:2d} est {v['est']:+.4f} ci95 [{v['ci95'][0]:+.4f},{v['ci95'][1]:+.4f}] bonf [{v['ci_bonf6'][0]:+.4f},{v['ci_bonf6'][1]:+.4f}] hit {v['hit']:.3f} cal {v['mean_cal']:.3f} mid {v['mean_mid']:.3f}")
        else: print(f"{n_:42s} {wn:8s} n 0")
print('C1 per date', json.dumps(out['C1_per_date']))
print('C4 deltas', json.dumps(out['C4_deltas']))
