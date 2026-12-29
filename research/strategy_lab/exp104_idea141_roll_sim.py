#!/usr/bin/env python3
"""Exp 104 part 2 (IDEA-141 sim): Exp 91-style bold-play simulation with Exp 94 PCT (median_pct_after_fee, fee NOT added again) and per-band haircuts h from Exp 99 (Nov 6-27),
single tickets vs ROLLED short tickets (night k stake = all of night k-1 payout; the first stake is $1 from the bankroll).  PAPER / EXPLORATORY.
Start $6.9663 (verified Dec 1 6:06 PM PT cash+mark), $3 floor, $1 attempts, N=400,000 paths, seed 141.  Goal $100 and $1,000.
Per stage: p = h^n * prod(a) = h^n / M_post, quoted net payout = PCT * M_post.  Rolled attempt: p = prod(stage p), payout = prod(stage net).  Each rolled attempt takes k nights (365-night version = floor(365/k) attempts).
PCT variants: PAYOUT-BAND (the posted-payout band of each stage/ticket, user spec) and LEG-COUNT (bucket by n legs; the conservative one: a 10x stage built from 0.90+ asks needs 20-60 legs).
Corners: PCT in {lo, hi} x h in {lo, hi} of their 95% CIs; win condition = rolled >= 2x the best single-ticket shape at P(reach $1,000) at EVERY corner."""
import os, sys, json, math, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); from lpe_common import holdout_line
e94 = json.load(open(os.path.join(H, 'exp94_rfq_quotes_results.json'))); e99 = json.load(open(os.path.join(H, 'exp99_idea127_129_results.json')))
def nwb(key_fmt, b):
    xs = [e94[key_fmt.format(w=w, b=b)] for w in ('train_nov06_20', 'holdout_nov21_dec01') if key_fmt.format(w=w, b=b) in e94]
    n = sum(x['n'] for x in xs); med = sum(x['median_pct_after_fee'] * x['n'] for x in xs) / n
    los = [x['fee_adj_ci95'][0] for x in xs if x['fee_adj_ci95'][0] is not None]; his = [x['fee_adj_ci95'][1] for x in xs if x['fee_adj_ci95'][1] is not None]
    return dict(pct=med, lo=min(los), hi=min(1.0, max(his)), n=n)
PB = {b: nwb('C_pct_by_posted_payout|{w}|{b}', b) for b in ('<50x', '50-150x', '150-500x', '500-1000x', '1000-2500x', '2500x+')}
LB = {b: nwb('C_pct_by_leg_count|{w}|{b}', b) for b in ('<=10', '11-25', '26-39', '40+')}
# <=10-leg train cell is n=3: use holdout-only for the <=10 bucket's central value (n=17), CI from both
LB['<=10']['pct'] = e94['C_pct_by_leg_count|holdout_nov21_dec01|<=10']['median_pct_after_fee']
def pb_of(M): return '<50x' if M < 50 else '50-150x' if M < 150 else '150-500x' if M < 500 else '500-1000x' if M < 1000 else '1000-2500x' if M < 2500 else '2500x+'
def lb_of(n): return '<=10' if n <= 10 else '11-25' if n <= 25 else '26-39' if n <= 39 else '40+'

# ---- finer payout bands (the Exp 94 '<50x' band is dominated by <=5x tickets, n=11 of 19 ex-barred rounds): rebuilt from the same rounds as exp94 section C
_D = json.load(open(os.path.join(H, 'lpe_rfq_dataset.json'))); _MS = json.load(open(os.path.join(H, '..', 'market_scout/large_parlay/rounds_dataset.json')))
_allr = [dict(n=r['n'], posted=r['posted'], pct=r['pct'], day=r['day']) for r in _MS]; _seen = {r['rfq'] for r in _MS}
for r in _D:
    if r['rfq'] in _seen or r['src'].startswith('requote_log'): continue
    _allr.append(dict(n=r['n_legs'], posted=r['posted'], pct=max(r['ratios']), day=r['date']))
def _fa(pct, posted): p = 1 / (posted * pct); return pct / (1 + 0.07 * (1 - p))
def _fine(lo, hi):
    rr = [r for r in _allr if r['posted'] and lo <= r['posted'] < hi and r['day'] not in ('2026-11-28', '2026-11-29') and '2026-11-06' <= r['day'] <= '2026-11-30']
    v = [_fa(r['pct'], r['posted']) for r in rr]
    return dict(pct=float(np.median(v)), lo=float(min(v)), hi=float(min(1.0, max(v))), n=len(v), n_days=len({r['day'] for r in rr}), range_not_CI=True)
PBF = {'<5x': _fine(1, 5), '5-50x': _fine(5, 50), '5-20x': _fine(5, 20)}
for b in ('50-150x', '150-500x', '500-1000x', '1000-2500x', '2500x+'): PBF[b] = PB[b]
def pbf_of(M): return '<5x' if M < 5 else '5-50x' if M < 50 else pb_of(M)
BANDS = {}
for k, v in e99['IDEA127_band_table'].items():
    var, b = k.split('|')
    if var == 'all_spreads' and b in ('0.65-0.80', '0.80-0.87', '0.87-0.93', '0.93-0.99', '0.50-0.65', '0.35-0.50'): BANDS[b] = dict(a=v['mean_ask'], h=v['h'], lo=v['h_ci95'][0], hi=v['h_ci95'][1])
START, FLOOR, STAKE = 6.9663, 3.0, 1.0; N = 400000
def sim(p, net, goal, attempts=3650, seed=141):
    rng = np.random.default_rng(seed); B = np.full(N, START); hit = np.zeros(N, bool); act = np.arange(N)
    for t in range(attempts):
        if act.size == 0: break
        w = rng.random(act.size) < p; B[act] += np.where(w, net - STAKE, -STAKE)
        hit[act[B[act] >= goal]] = True
        act = act[(B[act] >= FLOOR + STAKE) & (B[act] < goal)]
    return float(hit.mean())
def stage(band, M, pct_mode, corner):
    """corner = (pct_which, h_which) each in 'lo','pt','hi'"""
    bd = BANDS[band]; a = bd['a']; n = max(1, round(math.log(M) / math.log(1 / a))); Mp = a ** -n; h = bd[{'lo': 'lo', 'pt': 'h', 'hi': 'hi'}[corner[1]]]
    t = (PB[pb_of(Mp)] if pct_mode == 'payout_band_coarse' else PBF[pbf_of(Mp)] if pct_mode == 'payout_band_fine' else LB[lb_of(n)]); pct = t[{'lo': 'lo', 'pt': 'pct', 'hi': 'hi'}[corner[0]]]
    return dict(n=n, M_post=Mp, p=h ** n / Mp, net=pct * Mp, pct=pct, h=h)
CORNERS = {'pt': ('pt', 'pt'), 'lo,lo': ('lo', 'lo'), 'lo,hi': ('lo', 'hi'), 'hi,lo': ('hi', 'lo'), 'hi,hi': ('hi', 'hi')}
OUT = dict(PCT_payout_band_fine={k: {x: round(y, 3) if isinstance(y, float) else y for x, y in v.items()} for k, v in PBF.items()}, PCT_payout_band={k: {x: round(y, 3) if isinstance(y, float) else y for x, y in v.items()} for k, v in PB.items()}, PCT_leg_bucket={k: {x: round(y, 3) if isinstance(y, float) else y for x, y in v.items()} for k, v in LB.items()}, bands=BANDS, start=START, N=N,
           note_user_check='0.65 (50-150x band) x3 = 0.27 would only apply if each stage were priced like a ~100x ticket; a 10x stage built from 0.65-0.80 asks needs ~7 legs (posted band <50x).')
OUT['PCT_cubed'] = {'fine 5-50x pct^3': round(PBF['5-50x']['pct'] ** 3, 3), 'fine 5-20x pct^3': round(PBF['5-20x']['pct'] ** 3, 3), 'payout_band <50x pct^3': round(PB['<50x']['pct'] ** 3, 3), 'payout_band 50-150x pct^3': round(PB['50-150x']['pct'] ** 3, 3), 'leg_bucket <=10 pct^3': round(LB['<=10']['pct'] ** 3, 3), 'leg_bucket 11-25 pct^3': round(LB['11-25']['pct'] ** 3, 3), 'single 1000-2500x pct': round(PB['1000-2500x']['pct'], 3)}
single = []; rolled = []
for pm in ('payout_band_fine', 'payout_band_coarse', 'leg_count'):
    for band in BANDS:
        for M in (10, 50, 100, 250, 500, 1000, 2500):
            for cn, c in CORNERS.items():
                s = stage(band, M, pm, c)
                if s['n'] > 150: continue
                single.append(dict(kind='single', pct_mode=pm, band=band, M_target=M, n_legs=s['n'], M_post=round(s['M_post'], 1), corner=cn, p=s['p'], net=round(s['net'], 1), EV=round(s['p'] * s['net'], 4), P100=sim(s['p'], s['net'], 100), P1000=sim(s['p'], s['net'], 1000)))
        for Ms in (5, 7, 10):
            for k in (2, 3, 4):
                for cn, c in CORNERS.items():
                    st = [stage(band, Ms, pm, c) for _ in range(k)]; p = math.prod(x['p'] for x in st); net = math.prod(x['net'] for x in st)
                    rolled.append(dict(kind='rolled', pct_mode=pm, band=band, M_stage=Ms, k=k, n_legs_per_stage=st[0]['n'], M_post_stage=round(st[0]['M_post'], 2), corner=cn, p=p, net=round(net, 1), EV=round(p * net, 4), P100=sim(p, net, 100), P1000=sim(p, net, 1000), P1000_365nights=sim(p, net, 1000, attempts=365 // k)))
    print(pm, 'done', flush=True)
OUT['single'] = single; OUT['rolled'] = rolled
# win test: per (pct_mode, band-agnostic): best rolled vs best single at each corner
WIN = {}
for pm in ('payout_band_fine', 'payout_band_coarse', 'leg_count'):
    res = {}
    for cn in CORNERS:
        bs = max((r for r in single if r['pct_mode'] == pm and r['corner'] == cn), key=lambda r: r['P1000']); br = max((r for r in rolled if r['pct_mode'] == pm and r['corner'] == cn), key=lambda r: r['P1000'])
        res[cn] = dict(best_single=dict(band=bs['band'], M=bs['M_target'], n=bs['n_legs'], P1000=round(bs['P1000'], 5), P100=round(bs['P100'], 4), EV=bs['EV']), best_rolled=dict(band=br['band'], M_stage=br['M_stage'], k=br['k'], n_per_stage=br['n_legs_per_stage'], P1000=round(br['P1000'], 5), P100=round(br['P100'], 4), EV=br['EV']),
                       ratio_rolled_over_single=(round(br['P1000'] / bs['P1000'], 2) if bs['P1000'] > 0 else (999.0 if br['P1000'] > 0 else 0.0)))
    WIN[pm] = res; WIN[pm]['rolled_ge_2x_at_every_corner'] = all(v['ratio_rolled_over_single'] >= 2 for k, v in res.items() if isinstance(v, dict))
    WIN[pm]['max_EV_any_rolled_arm_any_corner'] = round(max(r['EV'] for r in rolled if r['pct_mode'] == pm), 3); WIN[pm]['max_EV_any_single_arm_any_corner'] = round(max(r['EV'] for r in single if r['pct_mode'] == pm), 3)
OUT['WIN_TEST'] = WIN
json.dump(OUT, open(os.path.join(H, 'exp104_idea141_roll_sim_results.json'), 'w'), indent=1)
print(json.dumps(OUT['PCT_payout_band'], indent=0)); print(json.dumps(OUT['PCT_leg_bucket'], indent=0)); print(json.dumps(OUT['PCT_cubed'])); print(json.dumps(WIN, indent=1))
