"""Exp 183 Part A: LIVE-path (Model Researcher replica) gap by market x main-line bucket x p band; rung legs; ordering test. Spec exp183_SPEC_exploratory.md (hashed first). Read-only; writes only into strategy_lab."""
import os, sys, json, math, time, collections
import numpy as np, pandas as pd
R = '/workspace/master-betting'; SD = f'{R}/research/strategy_lab'; MRD = f'{R}/research/model_continuous/floor_path_rescore_2026-12-04'
T0 = time.time(); B = 2000; rng = np.random.default_rng(183)
src = open(f'{MRD}/score.py').read(); pre = src[:src.index('# ---------- check: replica of book_floor_prob')]
ns = {'__name__': 'mr_prefix'}; exec(compile(pre, 'mr_prefix', 'exec'), ns)
LEGS, live_pieces, feat, SHIP, KA, P_all, HOLD = (ns[k] for k in ('LEGS', 'live_pieces', 'feat', 'SHIP', 'KA', 'P_all', 'HOLD'))
print('MR prefix done', round(time.time() - T0), 's', flush=True)
out = dict(spec_sha256=open(f'{SD}/exp183_SHA256_spec.txt').read().split()[0], B=B, seed=183, mr_commits=['62843f83d', 'd9245a3fc'])
# ---- extra threes legs: main 1.5, alt floor 0.5 (d=1), same machinery as MR build()
rows = []
for m in HOLD:
    if m['market'] != 'player_threes' or m['line'] != 1.5: continue
    key = 'nba|PROP:player_threes|' + KA.bucket(m['line'])
    if key not in P_all: continue
    try: pka = KA.fair_probability('nba', 'PROP:player_threes', 0.5, 1.5, m['p'], P_all[key])[0]
    except Exception: continue
    rows.append(dict(pka=pka, y=int(m['actual'] > 0.5), d=1, gid=m['gid'], pid=m['pid'], date=m['date'], cv=None, main=1.5, pmain=m['p'], al=0.5, k=1))
x3 = pd.DataFrame(rows)
f = [feat(p, d) for p, d in zip(x3.pid, x3.date)]; ok = np.array([z is not None for z in f]); x3['mu'] = np.array([z['tpm'] if z else np.nan for z in f]); x3['has_mu'] = ok
pl = np.full(len(x3), np.nan)
if ok.any(): pl[ok] = live_pieces(SHIP, 'threes', x3.k.values[ok], x3.mu.values[ok], x3.main.values[ok], x3.pmain.values[ok])[2]
x3['LIVE_shipped'] = pl; x3['KA_raw'] = x3.pka
out['threes_main1.5_d1_built'] = dict(n=int(len(x3)), with_mu=int(ok.sum()))
# ---- unified frame
frames = []
for mk, nm in (('player_points', 'points'), ('player_rebounds', 'rebounds'), ('player_assists', 'assists'), ('player_threes', 'threes')):
    d = LEGS[mk].copy(); d['mkt'] = nm; frames.append(d)
x3['mkt'] = 'threes'; frames.append(x3)
DF = pd.concat(frames, ignore_index=True, sort=False); DF = DF[DF.has_mu & DF.LIVE_shipped.notna()].copy(); DF['p'] = DF.LIVE_shipped; DF['gid'] = DF.gid.astype(str); DF['pid'] = DF.pid.astype(str)
def bkt(r):
    m, mn = r.mkt, r.main
    if m == 'points': return '<10' if mn < 10 else '10-15' if mn < 15 else '15-20' if mn < 20 else '20-25' if mn < 25 else '25+'
    if m == 'rebounds': return '[0,4)' if mn < 4 else '[4,6)' if mn < 6 else '[6,8)' if mn < 8 else '[8,10)' if mn < 10 else '10+'
    if m == 'assists': return '[0,3)' if mn < 3 else '[3,4.5)' if mn < 4.5 else '[4.5,6)' if mn < 6 else '[6,8)' if mn < 8 else '8+'
    return 'main1.5' if mn < 2 else 'main2.5' if mn < 3 else 'main3.5+'
DF['bucket'] = [bkt(r) for r in DF.itertuples()]
DF['band'] = np.where(DF.p < .90, '.80-.90', np.where(DF.p < .95, '.90-.95', '.95+'))
DF['ydiff'] = DF.p - DF.y
RUNGS = [5, 10, 15, 20, 25, 30, 35, 40]; DF['rung'] = (DF.mkt == 'points') & DF.k.isin(RUNGS)
# ---- helpers
def cell(d, label=None):
    n = len(d)
    if n == 0: return dict(label=label, n=0)
    ids = {}; idx = np.array([ids.setdefault(g, len(ids)) for g in d.gid.values]); nC = len(ids); cn = np.bincount(idx, minlength=nC).astype(float); cg = np.bincount(idx, weights=d.ydiff.values, minlength=nC)
    vals = np.empty(B)
    for b in range(B):
        w = np.bincount(rng.integers(nC, size=nC), minlength=nC); vals[b] = (w * cg).sum() / (w * cn).sum() * 100
    gap = float(d.ydiff.mean() * 100); lo, hi = float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5)); ng = int(nC)
    if ng < 300: kill = 'TOO THIN (<300 games)'
    elif gap >= 1.5: kill = 'CLEARS (gap>=1.5pp on n_games>=300)' + (' CI>0' if lo > 0 else ' CI incl 0')
    else: kill = 'KILLED (gap<1.5pp on n_games>=300)' + (' UNDER' if gap < 0 else '')
    return dict(label=label, n=int(n), n_games=ng, n_players=int(d.pid.nunique()), hit=round(float(d.y.mean()), 4), mean_p=round(float(d.p.mean()), 4), gap_pp=round(gap, 2), gap_game_CI95=[round(lo, 2), round(hi, 2)], scout183_rule=kill)
SEL = DF[DF.p >= .80]
pts = SEL[SEL.mkt == 'points']
# reproduction gate
g90 = cell(pts[pts.p >= .90], 'repro pts p>=.90'); g80 = cell(pts, 'repro pts p>=.80')
out['repro_gate'] = dict(p90=g90, p80=g80, expected=dict(p90=(6213, 2.14), p80=(14452, 0.22)), passed=bool(abs(g90['gap_pp'] - 2.14) <= .05 and abs(g80['gap_pp'] - .22) <= .05 and g90['n'] == 6213 and g80['n'] == 14452))
print('repro', out['repro_gate'], flush=True)
if not out['repro_gate']['passed']:
    json.dump(out, open(f'{SD}/exp183_partA_live_gap_results.json', 'w'), indent=1, default=str); print('REPRO GATE FAILED'); sys.exit(1)
dates = sorted(SEL.date.unique()); out['holdout'] = dict(date_min=dates[0], date_max=dates[-1], n_days=len(dates), n_games=int(SEL.gid.nunique()), n_legs_sel_p80=int(len(SEL)))
# A1/A2
A1 = {}
for mk in ('points', 'rebounds', 'assists', 'threes'):
    d = SEL[SEL.mkt == mk]
    A1[mk] = dict(all_p80=cell(d, f'{mk} all p>=.80'), p90=cell(d[d.p >= .90], f'{mk} p>=.90'),
                  by_band={b: cell(d[d.band == b], f'{mk} {b}') for b in ('.80-.90', '.90-.95', '.95+')},
                  by_bucket={bk: cell(d[d.bucket == bk], f'{mk} {bk}') for bk in sorted(d.bucket.unique())},
                  cells={f'{bk}|{b}': cell(d[(d.bucket == bk) & (d.band == b)], f'{mk} {bk} {b}') for bk in sorted(d.bucket.unique()) for b in ('.80-.90', '.90-.95', '.95+')})
out['A1_A2'] = A1; print('A1 done', round(time.time() - T0), flush=True)
# A3 concentration (points p>=.90)
p90 = pts[pts.p >= .90]; role = p90[p90.main < 15]; star = p90[p90.main >= 15]
ids = {}; idx = np.array([ids.setdefault(g, len(ids)) for g in p90.gid.values]); nC = len(ids)
def agg_(dd): 
    ii = np.array([ids[g] for g in dd.gid.values]); return np.bincount(ii, minlength=nC).astype(float), np.bincount(ii, weights=dd.ydiff.values, minlength=nC)
nr, sr = agg_(role); ns_, ss_ = agg_(star); dv = []; sh = []
for b in range(B):
    w = np.bincount(rng.integers(nC, size=nC), minlength=nC); gr = (w * sr).sum() / (w * nr).sum() * 100; gs = (w * ss_).sum() / (w * ns_).sum() * 100; dv.append(gr - gs if (w * ns_).sum() > 0 and (w * nr).sum() > 0 else np.nan); sh.append((w * sr).sum() / ((w * sr).sum() + (w * ss_).sum()))
gr0 = role.ydiff.mean() * 100; gs0 = star.ydiff.mean() * 100
out['A3_concentration_points_p90'] = dict(role_lt15=cell(role, 'points p>=.90 main<15'), star_ge15=cell(star, 'points p>=.90 main>=15'), diff_role_minus_star_pp=round(float(gr0 - gs0), 2), diff_game_CI95=[round(float(np.nanpercentile(dv, 2.5)), 2), round(float(np.nanpercentile(dv, 97.5)), 2)], n_boot_star_empty=int(np.isnan(dv).sum()),
    share_of_excess_from_role=round(float(role.ydiff.sum() / p90.ydiff.sum()), 3), share_of_excess_CI95=[round(float(np.percentile(sh, 2.5)), 3), round(float(np.percentile(sh, 97.5)), 3)], share_of_legs_role=round(len(role) / len(p90), 3),
    answer=('NOT COMPARABLE: only %d star legs reach LIVE p>=.90; %.2f%% of the p>=.90 band is main<15 by construction (see A6 for role vs star at equal p)' % (len(star), 100 * len(role) / len(p90))) if len(star) < 30 else ('YES' if (gr0 - gs0 >= 1.5 and np.nanpercentile(dv, 2.5) > 0 and gr0 >= 1.5) else 'NO / not shown'))
# clean-constants sensitivity for the p>=.90 concentration
pc = LEGS['player_points']; pc = pc[pc.has_mu & (pc.LIVE_clean >= .90)].copy(); pc['p'] = pc.LIVE_clean; pc['ydiff'] = pc.p - pc.y; pc['gid'] = pc.gid.astype(str); pc['pid'] = pc.pid.astype(str)
out['A3_sensitivity_LIVE_clean_p90'] = dict(role_lt15=cell(pc[pc.main < 15], 'clean role'), star_ge15=cell(pc[pc.main >= 15], 'clean star'))
# A5 rung legs
def rcell(d, lab): return dict(all=cell(d, lab), by_bucket={bk: cell(d[d.bucket == bk], f'{lab} {bk}') for bk in ('<10', '10-15', '15-20', '20-25', '25+')}, by_band={b: cell(d[d.band == b], f'{lab} {b}') for b in ('.80-.90', '.90-.95', '.95+')})
allpts = DF[DF.mkt == 'points']
out['A5_rung'] = dict(live_selected_p80=rcell(allpts[(allpts.rung) & (allpts.p >= .80)], 'rung LIVE p>=.80'), live_selected_p90=cell(allpts[(allpts.rung) & (allpts.p >= .90)], 'rung LIVE p>=.90'),
                      ka_selected_p80_scored_by_LIVE=rcell(allpts[(allpts.rung) & (allpts.KA_raw >= .80)], 'rung KA>=.80 scored by LIVE'), off_rung_live_p80=cell(allpts[(~allpts.rung) & (allpts.p >= .80)], 'off-rung LIVE p>=.80'))
print('A5 done', round(time.time() - T0), flush=True)
# A6 ordering test
G = SEL.copy(); G['grp'] = np.where(G.mkt == 'points', np.where(G.main >= 15, 'points_main>=15', 'points_main<15'), G.mkt)
G['bin'] = np.minimum(((G.p - .80) // .025).astype(int), 7)
GR = ['assists', 'points_main>=15', 'points_main<15', 'rebounds', 'threes']; gids = {g: i for i, g in enumerate(G.gid.unique())}; nG = len(gids); NB_ = 8
Ncnt = {g: np.zeros((nG, NB_)) for g in GR}; Ssum = {g: np.zeros((nG, NB_)) for g in GR}
for r in G.itertuples():
    Ncnt[r.grp][gids[r.gid], r.bin] += 1; Ssum[r.grp][gids[r.gid], r.bin] += r.ydiff
tot_bin = sum(Ncnt[g].sum(0) for g in GR); valid = {g: Ncnt[g].sum(0) >= 20 for g in GR}
def stdgap(w):
    res = {}
    for g in GR:
        n_ = w @ Ncnt[g]; s_ = w @ Ssum[g]; v = valid[g] & (n_ > 0); W = tot_bin * v; res[g] = float((W * np.where(n_ > 0, s_ / np.maximum(n_, 1), 0)).sum() / W.sum() * 100)
    return res
pt_ = stdgap(np.ones(nG)); boots = [stdgap(np.bincount(rng.integers(nG, size=nG), minlength=nG).astype(float)) for _ in range(B)]
def ci(vals): return [round(float(np.percentile(vals, 2.5)), 2), round(float(np.percentile(vals, 97.5)), 2)]
pairs = {'assists_minus_star_points': ('assists', 'points_main>=15'), 'star_points_minus_rebounds': ('points_main>=15', 'rebounds'), 'assists_minus_rebounds': ('assists', 'rebounds'), 'star_points_minus_role_points': ('points_main>=15', 'points_main<15'), 'assists_minus_threes': ('assists', 'threes')}
A6 = dict(group_std_gap_pp={g: dict(point=round(pt_[g], 2), CI95=ci([b[g] for b in boots]), n_legs=int(Ncnt[g].sum()), valid_bins=int(valid[g].sum())) for g in GR},
          pair_diff_pp={k: dict(point=round(pt_[a] - pt_[b_], 2), CI95=ci([b[a] - b[b_] for b in boots])) for k, (a, b_) in pairs.items()}, note='lower gap (p-hit) = better at equal p; negative difference in X_minus_Y means X better than Y')
c1 = A6['pair_diff_pp']['assists_minus_star_points']; c2 = A6['pair_diff_pp']['star_points_minus_rebounds']
A6['ordering_supported'] = bool(pt_['assists'] < pt_['points_main>=15'] < pt_['rebounds'] and c1['CI95'][1] < 0 and c2['CI95'][1] < 0)
A6['links'] = dict(assists_better_than_star_points=bool(c1['CI95'][1] < 0), star_points_better_than_rebounds=bool(c2['CI95'][1] < 0))
out['A6_ordering'] = A6
# kill-rule roll-up
cl = []; 
for mk, d in A1.items():
    for k, v in d['cells'].items():
        if v.get('n') and v['scout183_rule'].startswith('CLEARS'): cl.append((mk, k, v['n'], v['n_games'], v['gap_pp']))
out['A4_cells_clearing_kill_rule'] = cl
thin_pos = sorted([(mk, k, v['n'], v['n_games'], v['gap_pp'], v['gap_game_CI95']) for mk, d in A1.items() for k, v in d['cells'].items() if v.get('n') and v['n'] >= 100 and v['gap_pp'] >= 1.5 and v['scout183_rule'].startswith('TOO THIN')], key=lambda t: -t[4])
out['A4_thin_cells_gap_ge_1.5_n_ge_100'] = thin_pos; out['runtime_s'] = round(time.time() - T0)
json.dump(out, open(f'{SD}/exp183_partA_live_gap_results.json', 'w'), indent=1, default=str)
print('DONE', out['runtime_s'], 's')
