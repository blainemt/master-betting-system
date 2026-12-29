"""Exp 200 (IDEA-253 follow-up on TEST days Dec 4-6): rung-distance views A/B and model-p view. Spec exp200_SPEC_exploratory.md. Read-only; descriptive; post-look."""
import sys, os, json, math, collections
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.path.insert(0, '/workspace/master-betting')
import numpy as np, pandas as pd
import exp195_lib as L
SEED = 20261204; B = 2000; C_FROZEN = 0.3102983127308109
OUT = {}
comp = L.settled_complete_dates(); TD = [d for d, v in comp.items() if d >= '2026-12-04' and v['unsettled'] == 0]; OUT['test_dates'] = TD
S = L.load_settled(); df = L.load_legs()
df['binary'] = df.ticker.map(lambda t: S[t]['result'] in ('yes', 'no'))
prop = df[df.sport.isin(['NBA', 'NHL']) & (df.mtype == 'PROP') & df.gdate.isin(TD)].copy()
OUT['population'] = dict(prop_legs=int(len(prop)), non_binary_dropped=int((~prop.binary).sum()), wide=int(prop.wide.sum()), tight=int(prop.tight.sum()), middle_band=int((~prop.wide & ~prop.tight).sum()))
prop = prop[prop.binary].copy()
def i56(s): ds = sorted(s.gdate.unique()); return dict(n_legs=int(len(s)), n_games=int(s.game.nunique()), n_days=len(ds), date_min=ds[0] if ds else None, date_max=ds[-1] if ds else None)
def gap(s, p):
    s = s.assign(d=s.y.values - np.asarray(p, float)); g = s.groupby('game').d.agg(['sum', 'count']).values; o = i56(s)
    if len(s) < 30: o['note'] = 'pending (<30)'; return o
    pt = g[:, 0].sum() / g[:, 1].sum(); rng = np.random.default_rng(SEED); ix = rng.integers(0, len(g), (B, len(g))); r = g[ix, 0].sum(1) / g[ix, 1].sum(1); lo, hi = np.percentile(r, [2.5, 97.5]) * 100
    o.update(hit=round(float(s.y.mean()), 4), mean_p=round(float(np.mean(p)), 4), gap_pp=round(pt * 100, 2), CI95=[round(float(lo), 2), round(float(hi), 2)], flag='TOO SHORT (n_days<14)' + ('; TOO THIN (CI>12pp)' if hi - lo > 12 else '')); return o
# ladder distance (Kalshi-only)
prop['pl'] = prop.ticker.str.split('-').str[2]; prop['thr'] = prop.ticker.str.split('-').str[-1].astype(float)
def ladd(g):
    u = np.sort(g.thr.unique()); step = np.median(np.diff(u)) if len(u) > 1 else 1.0; med = g.thr.median(); return pd.Series(np.round(np.abs(g.thr - med) / step), index=g.index)
prop['dlad'] = prop.groupby(['series', 'gdate', 'pl'], group_keys=False).apply(ladd)
# model p
from models.v2 import runtime as R
from models.harness import norm_name
MKN = {'KXNBAPTS': 'player_points', 'KXNBAREB': 'player_rebounds', 'KXNBAAST': 'player_assists', 'KXNBA3PT': 'player_threes', 'KXNBAPRA': 'player_points_rebounds_assists', 'KXNHLPTS': 'player_points'}; LG = {'NBA': 'nba', 'NHL': 'nhl'}
pl_, dm_, ps_, reasons = [], [], [], collections.Counter()
for r in prop.itertuples():
    p = None; d = None; mk = MKN.get(r.series)
    if mk and r.strike is not None and not (isinstance(r.strike, float) and math.isnan(r.strike)):
        name = str(r.title).rsplit(':', 1)[0].strip()
        try:
            res = R.probabilities(LG[r.sport], r.gdate, name, mk, float(r.strike))
            if res and not res.get('rejected') and res.get('over') is not None:
                p = res['over'] if r.side == 'yes' else 1 - res['over']
                pl = R.players(LG[r.sport], r.gdate).get(norm_name(name)); m = pl['markets'][mk]
                if m.get('predictive_sd'): d = abs(float(r.strike) - float(m['mean'])) / float(m['predictive_sd'])
        except Exception as e: p = None; reasons['p_last_exc:' + type(e).__name__] += 1
    pl_.append(p); dm_.append(d)
    if r.sport == 'NBA':
        pv, why, _ = L.p_model(r, strict=True); ps_.append(pv); reasons['nba_strict:' + why] += 1
    else: ps_.append(None)
prop['p_last'] = pl_; prop['dmodel'] = dm_; prop['p_strict'] = ps_
OUT['model_p_coverage'] = {sp: dict(prop_legs=int((prop.sport == sp).sum()), p_last=int(((prop.sport == sp) & prop.p_last.notna()).sum()), p_strict=int(((prop.sport == sp) & prop.p_strict.notna()).sum()), d_model=int(((prop.sport == sp) & prop.dmodel.notna()).sum())) for sp in ('NBA', 'NHL')}; OUT['p_reasons'] = dict(reasons)
# contrast
def contrast(sub, col, bins, labels, minn=30):
    s = sub[(sub.wide | sub.tight) & sub[col].notna()].copy(); s['bin'] = pd.cut(s[col], bins, labels=labels, right=False); s['d'] = s.y - s.ask; s = s[s.bin.notna()]
    games = sorted(s.game.unique()); gi = {g: i for i, g in enumerate(games)}; nb = len(labels); A = np.zeros((len(games), nb, 2, 2))  # game, bin, group(0 wide,1 tight), (sum,count)
    for r in s.itertuples(): A[gi[r.game], labels.index(r.bin), 0 if r.wide else 1, 0] += r.d; A[gi[r.game], labels.index(r.bin), 0 if r.wide else 1, 1] += 1
    def calc(idx):
        T = A[idx].sum(0); out = {}; num = 0.0; ws = 0.0
        for b in range(nb):
            if T[b, 0, 1] == 0 or T[b, 1, 1] == 0: continue
            dl = T[b, 0, 0] / T[b, 0, 1] - T[b, 1, 0] / T[b, 1, 1]; out[b] = dl; num += dl * T[b, 0, 1]; ws += T[b, 0, 1]
        return out, (num / ws if ws else None)
    pt, avg = calc(np.arange(len(games))); rng = np.random.default_rng(SEED); bs = {b: [] for b in range(nb)}; ba = []
    for _ in range(B):
        o, a = calc(rng.integers(0, len(games), len(games)))
        for b in o: bs[b].append(o[b])
        if a is not None: ba.append(a)
    ci = lambda v: [round(float(np.percentile(v, 2.5)) * 100, 2), round(float(np.percentile(v, 97.5)) * 100, 2)] if len(v) > 200 else None
    tot = A.sum(0); res = {}
    for b in range(nb):
        nw, nt = int(tot[b, 0, 1]), int(tot[b, 1, 1])
        if b in pt and nw >= minn and nt >= minn: res[labels[b]] = dict(diff_wide_minus_tight_pp=round(pt[b] * 100, 2), CI95=ci(bs[b]), n_wide=nw, n_tight=nt, CI_upper_lt_0=bool(ci(bs[b]) and ci(bs[b])[1] < 0))
        else: res[labels[b]] = dict(note='pending (<%d wide or tight legs)' % minn, n_wide=nw, n_tight=nt)
    return dict(bins=res, weighted_avg_diff_pp=round(avg * 100, 2) if avg is not None else None, weighted_avg_CI95=ci(ba), **i56(s), flag='TOO SHORT (n_days<14)')
OUT['view_A_model_distance'] = {'pooled': contrast(prop, 'dmodel', [0, .5, 1, 1.5, 99], ['<.5', '.5-1', '1-1.5', '>=1.5']), **{sp: contrast(prop[prop.sport == sp], 'dmodel', [0, .5, 1, 1.5, 99], ['<.5', '.5-1', '1-1.5', '>=1.5']) for sp in ('NBA', 'NHL')}, 'coverage_wide_with_d': int((prop.wide & prop.dmodel.notna()).sum()), 'coverage_tight_with_d': int((prop.tight & prop.dmodel.notna()).sum())}
OUT['view_B_ladder_steps'] = {'pooled': contrast(prop, 'dlad', [0, 1, 2, 999], ['0', '1', '2+']), **{sp: contrast(prop[prop.sport == sp], 'dlad', [0, 1, 2, 999], ['0', '1', '2+']) for sp in ('NBA', 'NHL')}}
OUT['view_B_wide_tight_counts'] = {sp: dict(wide=int((prop[prop.sport == sp].wide).sum()), tight=int((prop[prop.sport == sp].tight).sum())) for sp in ('NBA', 'NHL')}
# model p
def mview(sub, col):
    s = sub[sub[col].notna()]
    if len(s) < 30: return dict(**i56(s), note='pending (<30)')
    p = s[col].values; o = gap(s, p); o.update(mean_ask=round(float(s.ask.mean()), 4), mean_bid=round(float(s.bid.mean()), 4), corr_p_ask=round(float(np.corrcoef(p, s.ask)[0, 1]), 3), corr_p_bid=round(float(np.corrcoef(p, s.bid)[0, 1]), 3), mean_abs_p_minus_ask=round(float(np.mean(np.abs(p - s.ask))), 4), mean_abs_p_minus_bid=round(float(np.mean(np.abs(p - s.bid))), 4))
    o['inherits_dead_ask'] = bool(abs(p.mean() - s.ask.mean()) < abs(p.mean() - s.y.mean()) and o['corr_p_ask'] > o['corr_p_bid']); return o
M = {}
for col in ('p_last', 'p_strict'):
    M[col] = {}
    for grp, mk in (('wide', prop.wide), ('tight', prop.tight)):
        M[col][grp] = {'pooled': mview(prop[mk], col), 'NBA': mview(prop[mk & (prop.sport == 'NBA')], col), 'NHL': mview(prop[mk & (prop.sport == 'NHL')], col)}
OUT['model_p_views'] = M
def same(col):
    s = prop[prop.wide & prop[col].notna()]
    return dict(n=int(len(s)), model=gap(s, s[col].values), cap_c_frozen=gap(s, L.p_cap(s, C_FROZEN)), mid=gap(s, (s.ask + s.bid).values / 2), ask=gap(s, s.ask.values)) if len(s) >= 30 else dict(n=int(len(s)))
OUT['wide_same_legs_model_vs_cap_mid'] = {c: same(c) for c in ('p_last', 'p_strict')}
OUT['wide_all_props_cap_mid_ask_for_reference'] = dict(cap=gap(prop[prop.wide], L.p_cap(prop[prop.wide], C_FROZEN)), mid=gap(prop[prop.wide], (prop[prop.wide].ask + prop[prop.wide].bid).values / 2), ask=gap(prop[prop.wide], prop[prop.wide].ask.values), tight_ask=gap(prop[prop.tight], prop[prop.tight].ask.values))
json.dump(OUT, open(os.path.join(H, 'exp200_testviews_results.json'), 'w'), indent=1, default=str)
for k, v in OUT.items(): print('=====', k); print(json.dumps(v, default=str)[:4500])
