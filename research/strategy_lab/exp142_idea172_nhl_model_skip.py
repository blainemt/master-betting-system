#!/usr/bin/env python3
"""Exp 142 (SL, Dec 2 2026 ~8:15 PM PT): IDEA-2026-12-02-172 -- NHL points YES: use the model as a SKIP filter when model_p is well below ask.
PAPER / READ-ONLY / EXPLORATORY.  Reads research/mass_search/data/k_legs.parquet (never written).  Same loading, saturation exclusion
(model_p_raw>=0.999 or <=0.001, CURRENT 18), fee (0.07*a*(1-a), continuous), windows and game-clustered bootstrap as Exp 131.
Universe: league=nhl, family=player_points, side=yes, ask .50-.94 (the Exp 131 range that produced the hypothesis numbers); all-ask shown as a sensitivity.
Bins on edge = model_p - ask: LOW (< -0.05), MID (-0.05..0), HIGH (> 0).  r = y - ask - fee, reported in cents per leg.
Windows: PRIMARY Nov 6-27; early Nov 6-16, late Nov 17-27; BARRED Nov 28-29 shown apart.
Success metric (pre-stated in the idea): r(LOW) < r(HIGH) with game-clustered 95% CI on r(HIGH)-r(LOW) excluding 0 in BOTH halves.
Also: skip filter (drop LOW) vs take-all, and an ask-band control (within-band diffs + band-weighted diff).  B=4000, seed 142."""
import os, json, numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '..'))
KP = os.path.join(R, 'mass_search/data/k_legs.parquet')
rng = np.random.default_rng(142); B = 4000; OUT = {}; CELLS = []
K = pd.read_parquet(KP)
sat = (K.model_p_raw >= 0.999) | (K.model_p_raw <= 0.001)
OUT['data'] = dict(path='research/mass_search/data/k_legs.parquet', rows_total=int(len(K)), rows_saturated_excluded=int(sat.sum()), day_min=K.day.min(), day_max=K.day.max())
K = K[~sat].copy(); K['fee'] = 0.07 * K.ask * (1 - K.ask); K['r'] = K.y - K.ask - K.fee
K['win'] = np.where(K.day.isin(['2026-11-28', '2026-11-29']), 'barred_nov28_29', 'primary_nov06_27')
K['half'] = np.where(K.day <= '2026-11-16', 'early_nov06_16', 'late_nov17_27')
K['edge'] = K.model_p - K.ask
K['bin'] = np.where(K.edge < -0.05, 'LOW_lt_-0.05', np.where(K.edge <= 0, 'MID_-0.05..0', 'HIGH_gt_0'))
K['band'] = np.where(K.ask < .65, 'a.50-.65', np.where(K.ask < .80, 'a.65-.80', 'a.80-.94'))
BINS = ['LOW_lt_-0.05', 'MID_-0.05..0', 'HIGH_gt_0']
NA = K[(K.league == 'nhl') & (K.family == 'player_points') & (K.side == 'yes')].copy()
N = NA[(NA.ask >= .50) & (NA.ask <= .94)].copy()

def stat(S):
    if len(S) == 0: return None
    g = S.groupby('game').agg(s=('r', 'sum'), n=('r', 'size')); s, n = g.s.values, g.n.values
    idx = rng.integers(0, len(g), (B, len(g))); bm = s[idx].sum(1) / n[idx].sum(1)
    return dict(n=int(len(S)), n_games=int(len(g)), n_days=int(S.day.nunique()), hit=round(float(S.y.mean()), 4), mean_ask=round(float(S.ask.mean()), 4),
                mean_model_p=round(float(S.model_p.mean()), 4), r_cents=round(100 * float(s.sum() / n.sum()), 2),
                ci95_cents=[round(100 * float(x), 2) for x in np.percentile(bm, [2.5, 97.5])], too_short_lt14days=bool(S.day.nunique() < 14))

def diff(S, ma, mb, tag):
    """r(A) - r(B) in cents, same game resample for both (games may contain legs of both sets)."""
    CELLS.append(tag)
    a = S[ma]; b = S[mb]
    if len(a) == 0 or len(b) == 0: return dict(n_a=int(len(a)), n_b=int(len(b)), diff_cents=None)
    games = S.game.unique(); gi = {g: i for i, g in enumerate(games)}
    def agg(X):
        sa = np.zeros(len(games)); na = np.zeros(len(games))
        np.add.at(sa, X.game.map(gi).values, X.r.values); np.add.at(na, X.game.map(gi).values, 1); return sa, na
    sa, na = agg(a); sb, nb = agg(b)
    idx = rng.integers(0, len(games), (B, len(games)))
    with np.errstate(invalid='ignore', divide='ignore'):
        bd = sa[idx].sum(1) / na[idx].sum(1) - sb[idx].sum(1) / nb[idx].sum(1)
    bd = bd[np.isfinite(bd)]; d = sa.sum() / na.sum() - sb.sum() / nb.sum()
    p = max(2 * min(float((bd >= 0).mean()), float((bd <= 0).mean())), 1 / B)
    lo, hi = np.percentile(bd, [2.5, 97.5])
    return dict(n_a=int(len(a)), n_b=int(len(b)), diff_cents=round(100 * float(d), 2), ci95_cents=[round(100 * float(lo), 2), round(100 * float(hi), 2)],
                ci_excludes_0=bool(lo > 0 or hi < 0), p_boot_two_sided=round(p, 4))

def stratified_diff(S, tag):
    """Ask-band-controlled HIGH-LOW: per-band diff weighted by min(n_HIGH,n_LOW) in band; game bootstrap."""
    CELLS.append(tag)
    games = S.game.unique(); gi = {g: i for i, g in enumerate(games)}; parts = []
    for bd_, X in S.groupby('band'):
        h = X[X.bin == 'HIGH_gt_0']; l = X[X.bin == 'LOW_lt_-0.05']
        if len(h) < 10 or len(l) < 10: continue
        arr = {}
        for k, Y in (('h', h), ('l', l)):
            s_ = np.zeros(len(games)); n_ = np.zeros(len(games)); np.add.at(s_, Y.game.map(gi).values, Y.r.values); np.add.at(n_, Y.game.map(gi).values, 1); arr[k] = (s_, n_)
        parts.append((bd_, min(len(h), len(l)), arr))
    if not parts: return None
    w = np.array([p[1] for p in parts], float); w /= w.sum()
    idx = rng.integers(0, len(games), (B, len(games)))
    pt = sum(wi * (p[2]['h'][0].sum() / p[2]['h'][1].sum() - p[2]['l'][0].sum() / p[2]['l'][1].sum()) for wi, p in zip(w, parts))
    with np.errstate(invalid='ignore', divide='ignore'):
        bs = sum(wi * (p[2]['h'][0][idx].sum(1) / p[2]['h'][1][idx].sum(1) - p[2]['l'][0][idx].sum(1) / p[2]['l'][1][idx].sum(1)) for wi, p in zip(w, parts))
    bs = bs[np.isfinite(bs)]; lo, hi = np.percentile(bs, [2.5, 97.5])
    return dict(bands_used=[p[0] for p in parts], weights=[round(float(x), 3) for x in w], diff_cents=round(100 * float(pt), 2),
                ci95_cents=[round(100 * float(lo), 2), round(100 * float(hi), 2)], ci_excludes_0=bool(lo > 0 or hi < 0))

def block(S, label):
    o = dict(all=stat(S))
    o['bins'] = {b: stat(S[S.bin == b]) for b in BINS}
    o['HIGH_minus_LOW'] = diff(S, S.bin == 'HIGH_gt_0', S.bin == 'LOW_lt_-0.05', f'{label}|HIGH-LOW')
    o['skip_filter_kept_minus_all'] = dict(kept=stat(S[S.bin != 'LOW_lt_-0.05']), kept_minus_skipped=diff(S, S.bin != 'LOW_lt_-0.05', S.bin == 'LOW_lt_-0.05', f'{label}|kept-skipped'))
    k = o['skip_filter_kept_minus_all']['kept']; a = o['all']
    if k and a:  # kept - all = share_skipped * (kept - skipped); report point + CI scaled from kept-skipped
        sh = float((S.bin == 'LOW_lt_-0.05').mean()); ks = o['skip_filter_kept_minus_all']['kept_minus_skipped']
        o['skip_filter_kept_minus_all']['share_skipped'] = round(sh, 3)
        o['skip_filter_kept_minus_all']['kept_minus_all_cents'] = round(k['r_cents'] - a['r_cents'], 2)
        if ks.get('ci95_cents'): o['skip_filter_kept_minus_all']['kept_minus_all_ci95_cents_approx'] = [round(sh * x, 2) for x in ks['ci95_cents']]
    o['ask_band_control'] = {bd_: dict(bins={b: stat(X[X.bin == b]) for b in BINS}, HIGH_minus_LOW=diff(X, X.bin == 'HIGH_gt_0', X.bin == 'LOW_lt_-0.05', f'{label}|{bd_}|HIGH-LOW'))
                             for bd_, X in S.groupby('band')}
    o['ask_band_weighted_HIGH_minus_LOW'] = stratified_diff(S, f'{label}|bandweighted HIGH-LOW')
    o['corr_edge_vs_ask'] = round(float(np.corrcoef(S.edge, S.ask)[0, 1]), 3)
    return o

P = N[N.win == 'primary_nov06_27']
OUT['primary_nov06_27'] = block(P, 'primary')
OUT['early_nov06_16'] = block(P[P.half == 'early_nov06_16'], 'early')
OUT['late_nov17_27'] = block(P[P.half == 'late_nov17_27'], 'late')
OUT['barred_nov28_29_descriptive'] = block(N[N.win == 'barred_nov28_29'], 'barred')
OUT['sensitivity_all_asks_primary'] = dict(bins={b: stat(NA[(NA.win == 'primary_nov06_27') & (NA.bin == b)]) for b in BINS},
                                           HIGH_minus_LOW=diff(NA[NA.win == 'primary_nov06_27'], NA[NA.win == 'primary_nov06_27'].bin == 'HIGH_gt_0', NA[NA.win == 'primary_nov06_27'].bin == 'LOW_lt_-0.05', 'sens_allask|HIGH-LOW'))
e, l = OUT['early_nov06_16']['HIGH_minus_LOW'], OUT['late_nov17_27']['HIGH_minus_LOW']
ok = all(x.get('diff_cents') is not None and x['diff_cents'] > 0 and x['ci95_cents'][0] > 0 for x in (e, l))
OUT['success_metric'] = dict(rule='r(HIGH)-r(LOW) > 0 with 95% game-clustered CI excluding 0 in BOTH early and late halves', early=e, late=l, met=bool(ok))
OUT['cells_tried_this_exp'] = dict(m=len(CELLS), cells=CELLS, note='bin-level descriptive stats not counted as tests; only difference tests counted. Prior combined m=2,822 (leaderboard) -> 2,822 + this.')
OUT['n_days_note'] = 'Primary Nov 6-27 has %d NHL days (>=14 only when pooled); early %d and late %d days are each < 14, so no half-slice can qualify as an edge under IDEA-56.' % (P.day.nunique(), P[P.half == 'early_nov06_16'].day.nunique(), P[P.half == 'late_nov17_27'].day.nunique())
json.dump(OUT, open(os.path.join(H, 'exp142_idea172_results.json'), 'w'), indent=1, default=str)
def show(lbl, o):
    print('==', lbl, 'corr(edge,ask)=', o['corr_edge_vs_ask'])
    a = o['all']; print('  ALL  n=%d g=%d d=%d hit=%.4f ask=%.4f mp=%.4f r=%.2f %s' % (a['n'], a['n_games'], a['n_days'], a['hit'], a['mean_ask'], a['mean_model_p'], a['r_cents'], a['ci95_cents']))
    for b in BINS:
        s = o['bins'][b]
        if s: print('  %-13s n=%d g=%d d=%d hit=%.4f ask=%.4f mp=%.4f r=%.2f %s' % (b, s['n'], s['n_games'], s['n_days'], s['hit'], s['mean_ask'], s['mean_model_p'], s['r_cents'], s['ci95_cents']))
    print('  HIGH-LOW', o['HIGH_minus_LOW']); sf = o['skip_filter_kept_minus_all']
    print('  kept r=%s %s share_skipped=%s kept-all=%s ci~%s' % (sf['kept']['r_cents'], sf['kept']['ci95_cents'], sf.get('share_skipped'), sf.get('kept_minus_all_cents'), sf.get('kept_minus_all_ci95_cents_approx')))
    for bd_, X in o['ask_band_control'].items():
        print('   ', bd_, {b: (X['bins'][b]['n'], X['bins'][b]['r_cents']) if X['bins'][b] else None for b in BINS}, 'H-L', X['HIGH_minus_LOW'].get('diff_cents'), X['HIGH_minus_LOW'].get('ci95_cents'))
    print('  band-weighted H-L', o['ask_band_weighted_HIGH_minus_LOW'])
for k in ('primary_nov06_27', 'early_nov06_16', 'late_nov17_27', 'barred_nov28_29_descriptive'): show(k, OUT[k])
print('sens all asks', json.dumps(OUT['sensitivity_all_asks_primary']))
print('SUCCESS MET:', OUT['success_metric']['met'], '| cells', len(CELLS), '|', OUT['n_days_note'])
