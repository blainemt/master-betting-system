"""Exp 205 (IDEA-268): NBA over-side legs cal p >= .80, road minus home fee-adjusted hit minus ask. Spec exp205_SPEC_exploratory.md. Paper only."""
import sys, json, datetime, collections
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
import exp202_tilt as T
B = 2000; SEED = 20261208
PT = datetime.timezone(datetime.timedelta(hours=-8))
def day(r): return T.ts(r['tip']).astimezone(PT).date().isoformat()
def road(r): return r['team'] == r['teams'].split('@')[0]
def cellstats(legs, rng, key='u'):
    by = collections.defaultdict(list)
    for r in legs: by[r['gkey']].append(r)
    gs = sorted(by); n = len(gs)
    def arrs(f): return np.array([sum(f(r) for r in by[g]) for g in gs], float)
    uR = arrs(lambda r: r['u'] * road(r)); nR = arrs(lambda r: road(r)); uH = arrs(lambda r: r['u'] * (not road(r))); nH = arrs(lambda r: not road(r))
    hR = arrs(lambda r: (r['y'] - r['ask']) * road(r)); hH = arrs(lambda r: (r['y'] - r['ask']) * (not road(r)))
    P = [rng.integers(0, n, n) for _ in range(B)]
    def diff(i, a, b, na, nb): return (a[i].sum() / na[i].sum() - b[i].sum() / nb[i].sum()) * 100
    d = np.array([diff(p, uR, uH, nR, nH) if nR[p].sum() and nH[p].sum() else np.nan for p in P]); d = d[~np.isnan(d)]
    ci = lambda x, lo, hi: [round(float(np.percentile(x, lo)), 2), round(float(np.percentile(x, hi)), 2)]
    pt = diff(np.arange(n), uR, uH, nR, nH); days = sorted({day(r) for r in legs})
    o = dict(n_legs=len(legs), n_games=n, n_road=int(nR.sum()), n_home=int(nH.sum()), mean_u_road_pp=round(float(uR.sum() / nR.sum() * 100), 2), mean_u_home_pp=round(float(uH.sum() / nH.sum() * 100), 2),
             road_minus_home_pp=round(float(pt), 2), CI95=ci(d, 2.5, 97.5), CI90=ci(d, 5, 95), hit_minus_ask_nofee_road_pp=round(float(hR.sum() / nR.sum() * 100), 2), hit_minus_ask_nofee_home_pp=round(float(hH.sum() / nH.sum() * 100), 2),
             hit_road=round(float(np.mean([r['y'] for r in legs if road(r)])), 4), hit_home=round(float(np.mean([r['y'] for r in legs if not road(r)])), 4), mean_ask_road=round(float(np.mean([r['ask'] for r in legs if road(r)])), 4), mean_ask_home=round(float(np.mean([r['ask'] for r in legs if not road(r)])), 4),
             legs_by_date=dict(sorted(collections.Counter(day(r) for r in legs).items())), IDEA56=dict(n_legs=len(legs), n_games=n, n_days=len(days), date_min=days[0], date_max=days[-1]))
    o['flags'] = 'TOO SHORT (n_days<14)' + ('; TOO THIN (CI95 width>12pp)' if o['CI95'][1] - o['CI95'][0] > 12 else '')
    o['_boot'] = d; o['_P'] = P; o['_arrs'] = (gs, uR, nR, uH, nH)
    return o
def clean(o): return {k: v for k, v in o.items() if not k.startswith('_')}
rep, G, nl = T.build('report_2026-12-08.json'); assert len(G) == 7280 == rep['graded']
for r in G:
    r['u'] = r['y'] - r['ask'] - (r.get('fee') or 0)
base = [r for r in G if not r['seed'] and r['sport'] == 'nba' and r['market'].startswith('player_') and r.get('cal_p') is not None and r['ask'] is not None and day(r) >= '2026-12-04']
over = [r for r in base if r['side'] == 'yes' and r['cal_p'] >= .80]; plc = [r for r in base if r['side'] == 'no' and r['cal_p'] >= .80]
res = dict(spec='exp205_SPEC_exploratory.md', run_at=datetime.datetime.now().isoformat(timespec='seconds'), B=B, seed=SEED, tracker_graded=len(G))
O = cellstats(over, np.random.default_rng(SEED)); Pl = cellstats(plc, np.random.default_rng(SEED))
res['PRIMARY_over_all_rungs'] = clean(O); res['PLACEBO_no_side_all_rungs'] = clean(Pl)
# DiD with the same game resampling is not possible across disjoint game sets; resample games of the union
allg = sorted({r['gkey'] for r in over + plc}); rng = np.random.default_rng(SEED + 1)
def gstat(legs, gs_idx_list):
    by = collections.defaultdict(list)
    for r in legs: by[r['gkey']].append(r)
    return by
byO = gstat(over, None); byP = gstat(plc, None)
def arr(by, f): return np.array([sum(f(r) for r in by.get(g, [])) for g in allg], float)
a = [arr(byO, lambda r: r['u'] * road(r)), arr(byO, lambda r: road(r)), arr(byO, lambda r: r['u'] * (not road(r))), arr(byO, lambda r: not road(r)),
     arr(byP, lambda r: r['u'] * road(r)), arr(byP, lambda r: road(r)), arr(byP, lambda r: r['u'] * (not road(r))), arr(byP, lambda r: not road(r))]
def did(i):
    s = [x[i].sum() for x in a]
    if min(s[1], s[3], s[5], s[7]) == 0: return np.nan
    return ((s[0] / s[1] - s[2] / s[3]) - (s[4] / s[5] - s[6] / s[7])) * 100
pt = did(np.arange(len(allg))); bs = np.array([did(rng.integers(0, len(allg), len(allg))) for _ in range(B)]); bs = bs[~np.isnan(bs)]
res['DID_over_minus_placebo_road_minus_home_pp'] = dict(point=round(float(pt), 2), CI95=[round(float(np.percentile(bs, 2.5)), 2), round(float(np.percentile(bs, 97.5)), 2)], n_games_union=len(allg))
# sensitivities
res['SENS_one_rung_over'] = clean(cellstats(T.pick_rungs(over, 20261207), np.random.default_rng(SEED)))
res['SENS_one_rung_placebo'] = clean(cellstats(T.pick_rungs(plc, 20261207), np.random.default_rng(SEED)))
res['SENS_cal_ge_85_over'] = clean(cellstats([r for r in over if r['cal_p'] >= .85], np.random.default_rng(SEED)))
res['SENS_cal_ge_85_placebo'] = clean(cellstats([r for r in plc if r['cal_p'] >= .85], np.random.default_rng(SEED)))
mk = collections.Counter((r['market'], 'road' if road(r) else 'home') for r in over); res['over_market_split'] = {f'{k[0]}|{k[1]}': v for k, v in sorted(mk.items())}
bar = res['PRIMARY_over_all_rungs']; pl = res['PLACEBO_no_side_all_rungs']
res['BAR'] = dict(point_le_minus2=bool(bar['road_minus_home_pp'] <= -2), CI95_upper_lt0=bool(bar['CI95'][1] < 0), CI90_upper_lt0=bool(bar['CI90'][1] < 0), n_legs_ge_300=bool(bar['n_legs'] >= 300), n_days_ge_5=bool(bar['IDEA56']['n_days'] >= 5), n_games_ge_40=bool(bar['n_games'] >= 40), placebo_not_same_sign_size=bool(not (pl['road_minus_home_pp'] <= -1 and pl['CI95'][1] < 0)))
res['BAR']['PASS_on_95pct_CI'] = all(v for k, v in res['BAR'].items() if k != 'CI90_upper_lt0')
json.dump(res, open(HERE / 'exp205_road_home_results.json', 'w'), indent=1)
print(json.dumps(res, indent=1))
