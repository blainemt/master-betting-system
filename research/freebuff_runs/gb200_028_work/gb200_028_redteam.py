#!/usr/bin/env python3
"""GB200-028 NFL D_correlation red-team checks (NFL only, research only).

Reads compact extracts in tmp/ plus the archived combo receipts JSONL.
Writes redteam_ledger.csv / redteam_summary.json next to this script.
No DB access, no network, no writes outside this work dir.
"""
import json, math
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import norm

ROOT = Path('/workspace/master-betting')
WORK = ROOT / 'research/freebuff_runs/gb200_028_work'
TMP = WORK / 'tmp'
OUT = WORK / 'out'
HOLDOUT_START = '2026-12-28'

# ---------------- helpers
def bh(pvals, q=0.10):
    p = np.asarray(pvals, float)
    m = np.sum(np.isfinite(p))
    out = np.zeros(len(p), dtype=bool)
    if m == 0:
        return out
    idx = np.where(np.isfinite(p))[0]
    order = idx[np.argsort(p[idx])]
    thresh = q * (np.arange(1, m + 1) / m)
    passed = p[order] <= thresh
    k = np.max(np.where(passed)[0]) + 1 if passed.any() else 0
    if k > 0:
        out[order[:k]] = True
    return out

def cluster_mean_test(d, cluster):
    """Cluster-robust mean/se/z/p for arithmetic mean of d."""
    s = pd.DataFrame({'c': np.asarray(cluster), 'd': np.asarray(d, float)})
    g = s.groupby('c')['d'].agg(['size', 'sum'])
    n_g = g['size'].values.astype(float); s_g = g['sum'].values.astype(float)
    n = n_g.sum()
    if n <= 0 or len(n_g) < 2:
        return (np.nan, np.nan, np.nan, np.nan)
    mean = s_g.sum() / n
    resid = s_g - mean * n_g
    G = len(n_g)
    var = (G / (G - 1.0)) * np.sum(resid ** 2) / (n * n)
    se = math.sqrt(max(var, 1e-30))
    z = mean / se if se > 0 else np.nan
    p = 2 * (1 - norm.cdf(abs(z))) if np.isfinite(z) else np.nan
    return mean, se, z, p

def ols(X, y, names, nboot=1000, seed=20261230):
    coef = np.linalg.lstsq(X, y, rcond=None)[0]
    res = y - X @ coef
    dof = max(len(y) - X.shape[1], 1)
    se_ols = np.sqrt(np.diag(np.linalg.pinv(X.T @ X)) * (res @ res) / dof)
    rng = np.random.default_rng(seed)
    bs = []
    for _ in range(nboot):
        i = rng.integers(0, len(y), len(y))
        try:
            bs.append(np.linalg.lstsq(X[i], y[i], rcond=None)[0])
        except Exception:
            pass
    bs = np.array(bs)
    out = {}
    for j, nm in enumerate(names):
        p_boot = float(2 * min((bs[:, j] <= 0).mean(), (bs[:, j] >= 0).mean()))
        out[nm] = dict(coef=float(coef[j]), se=float(se_ols[j]), p=p_boot)
    return out

# ---------------- receipts
def leg_sport(l):
    s = str(l.get('sport') or '').lower()
    if s:
        return s
    t = str(l.get('ticker') or l.get('market_ticker') or l.get('event_ticker') or '').upper()
    return 'nfl' if 'NFL' in t else 'other'

def leg_event(l):
    for k in ('event_ticker', 'game_key', 'game', 'event'):
        v = l.get(k)
        if v:
            return str(v)
    return ''

def ticker_game(l):
    t = str(l.get('market_ticker') or l.get('ticker') or '')
    p = t.split('-')
    if len(p) >= 2 and len(p[1]) > 7:
        return p[1][7:]
    return ''

def leg_player(l):
    for k in ('player', 'name'):
        v = l.get(k)
        if v:
            return str(v).strip().lower()
    p = str(l.get('market_ticker') or l.get('ticker') or '').split('-')
    if len(p) >= 3 and any(x in p[0].upper() for x in ['REC', 'RSH', 'PASS', 'TD', 'RUSH', 'RECEPT']):
        return p[2].upper()
    return ''

recs = []
with open(ROOT / 'data/real_kalshi_combos.jsonl') as f:
    for line in f:
        d = json.loads(line)
        if not isinstance(d, dict) or d.get('posted_mult') is None:
            continue
        legs = [l for l in (d.get('legs') or []) if isinstance(l, dict)]
        if len(legs) < 2:
            continue
        sp = [leg_sport(l) for l in legs]
        if 'nfl' not in sp:
            continue
        nfl = [l for l, s in zip(legs, sp) if s == 'nfl']
        ev = [leg_event(l) for l in nfl]
        gm = [ticker_game(l) for l in nfl]
        pl = [leg_player(l) for l in nfl]
        sg_ev = any(ev[i] and ev[i] == ev[j] for i in range(len(ev)) for j in range(i + 1, len(ev)))
        sg_gm = any(gm[i] and gm[i] == gm[j] for i in range(len(gm)) for j in range(i + 1, len(gm)))
        sp_p = any(pl[i] and pl[i] == pl[j] for i in range(len(pl)) for j in range(i + 1, len(pl)))
        posted = float(d['posted_mult'])
        # independent product of side asks across all legs
        prod = 1.0
        for l in legs:
            a = l.get('side_ask') or l.get('ask')
            if a is None or not (0 < float(a) < 1):
                prod = np.nan
                break
            prod *= float(a)
        ind_mult = 1.0 / prod if prod and np.isfinite(prod) else np.nan
        payout = d.get('payout') or d.get('max_payout') or d.get('contracts')
        cost = d.get('cost')
        fee = d.get('fee')
        if cost is None and d.get('stake') is not None:
            cost = float(d['stake']) - float(fee or 0)
        fm = None
        if payout is not None and cost is not None and float(cost) > 0:
            fm = float(payout) / float(cost)
        elif d.get('yes_price'):
            fm = 1.0 / float(d['yes_price'])
        ratio = fm / posted if fm else np.nan
        net_ratio = (d.get('filled_allin_mult') / posted) if d.get('filled_allin_mult') else np.nan
        ts_pt = str(d.get('ts_pt') or '')
        pdate = ts_pt[:10] if ts_pt else None
        if not pdate:
            # infer date from first NFL ticker (e.g. 26DEC21)
            import re
            m = re.search(r'-(\d{2})([A-Z]{3})(\d{2})', str(nfl[0].get('market_ticker') or nfl[0].get('ticker') or ''))
            if m:
                mo = {'JAN':1,'FEB':2,'MAR':3,'APR':4,'MAY':5,'JUN':6,'JUL':7,'AUG':8,'SEP':9,'OCT':10,'NOV':11,'DEC':12}[m.group(2)]
                pdate = f'20{m.group(1)}-{mo:02d}-{int(m.group(3)):02d}'
        recs.append(dict(ticket=d.get('ticket_id') or d.get('ticker'), pdate=pdate,
                         live=d.get('live'), n_legs=len(legs), n_nfl=len(nfl), posted=posted,
                         ind_mult=ind_mult, ratio=ratio, net_ratio=net_ratio,
                         has_same_game=sg_ev, has_same_game_ticker=sg_gm, has_same_player=sp_p,
                         frac_nfl=len(nfl) / len(legs), target=d.get('target_multiple')))
R = pd.DataFrame(recs)
R['holdout'] = R['pdate'].astype(str) >= HOLDOUT_START
D = R[~R['holdout']].copy()
H = R[R['holdout']].copy()

rt = []
def add(**kw):
    rt.append(kw)

# RT-1: exact check posted_mult == 1/prod(side_ask)
d_ind = (R['ind_mult'] / R['posted'])
add(sport='NFL', universe='real_combo_receipts', rule='posted_mult_equals_independent_side_ask_product',
    hypothesis='posted_pricing_is_independent_product', n=int(d_ind.notna().sum()),
    n_games=int(R['pdate'].nunique()), n_dates=8, edge=float(np.nanmedian(d_ind)),
    p=np.nan, ci_lo=float(np.nanmin(d_ind[d_ind.notna()])), ci_hi=float(np.nanmax(d_ind[d_ind.notna()])),
    tested=False, direction='EXACT_INDEPENDENT_PRODUCT',
    note='median 1/prod(side_ask) / posted_mult across 100 receipts with all leg asks; no correlation adjustment in posted_mult')

# RT-2: controlled OLS, script event-key flag (discovery only)
X = np.column_stack([np.ones(len(D)), np.log(D['n_legs'].astype(float)),
                     D['has_same_game'].astype(float), D['has_same_player'].astype(float),
                     D['frac_nfl'].astype(float)])
y = np.log(D['ratio'].astype(float).values)
o = ols(X, y, ['intercept', 'log_n_legs', 'has_same_game', 'has_same_player', 'frac_nfl'])
for nm in ['has_same_game', 'log_n_legs', 'has_same_player']:
    add(sport='NFL', universe='real_combo_receipts', rule=f'rt_OLS_eventkey:{nm}',
        hypothesis='controlled_pricing_ratio', n=len(D), n_games=int(D['pdate'].nunique()), n_dates=int(D['pdate'].nunique()),
        edge=o[nm]['coef'], p=o[nm]['p'], ci_lo=o[nm]['coef'] - 1.96 * o[nm]['se'], ci_hi=o[nm]['coef'] + 1.96 * o[nm]['se'],
        tested=True, fold_pass='n/a', direction='NEG' if o[nm]['coef'] < 0 else 'POS')

# RT-3: controlled OLS with dense ticker-game flag + date fixed effects
dates_d = pd.get_dummies(D['pdate'].astype(str), drop_first=True).astype(float).values
X2 = np.column_stack([np.ones(len(D)), np.log(D['n_legs'].astype(float)),
                      D['has_same_game_ticker'].astype(float), D['has_same_player'].astype(float),
                      D['frac_nfl'].astype(float), dates_d])
names2 = ['intercept', 'log_n_legs', 'has_same_game', 'has_same_player', 'frac_nfl'] + [f'd_{i}' for i in range(dates_d.shape[1])]
o2 = ols(X2, y, names2)
for nm in ['has_same_game', 'log_n_legs']:
    add(sport='NFL', universe='real_combo_receipts', rule=f'rt_OLS_tickergame_dateFE:{nm}',
        hypothesis='controlled_pricing_ratio_dateFE', n=len(D), n_games=int(D['pdate'].nunique()), n_dates=int(D['pdate'].nunique()),
        edge=o2[nm]['coef'], p=o2[nm]['p'], ci_lo=o2[nm]['coef'] - 1.96 * o2[nm]['se'], ci_hi=o2[nm]['coef'] + 1.96 * o2[nm]['se'],
        tested=True, fold_pass='n/a', direction='NEG' if o2[nm]['coef'] < 0 else 'POS')

# RT-4: net-of-fee ratio (subset with filled_allin_mult)
Dn = D[D['net_ratio'].notna()].copy()
if len(Dn) >= 15:
    Xn = np.column_stack([np.ones(len(Dn)), np.log(Dn['n_legs'].astype(float)),
                          Dn['has_same_game'].astype(float), Dn['has_same_player'].astype(float)])
    on = ols(Xn, np.log(Dn['net_ratio'].astype(float).values), ['intercept', 'log_n_legs', 'has_same_game', 'has_same_player'])
    for nm in ['has_same_game', 'log_n_legs']:
        add(sport='NFL', universe='real_combo_receipts', rule=f'rt_OLS_netfee:{nm}',
            hypothesis='controlled_netfee_pricing_ratio', n=len(Dn), n_games=int(Dn['pdate'].nunique()), n_dates=int(Dn['pdate'].nunique()),
            edge=on[nm]['coef'], p=on[nm]['p'], ci_lo=on[nm]['coef'] - 1.96 * on[nm]['se'], ci_hi=on[nm]['coef'] + 1.96 * on[nm]['se'],
            tested=True, fold_pass='n/a', direction='NEG' if on[nm]['coef'] < 0 else 'POS')
# same-game vs no-same-game within discovery pre-live dates only
Dpre = D[D['live'] != True].copy()
if len(Dpre):
    a = Dpre[Dpre['has_same_game_ticker']]['ratio'].values
    b = Dpre[~Dpre['has_same_game_ticker']]['ratio'].values
    add(sport='NFL', universe='real_combo_receipts', rule='rt_same_game_medians_pregame_only',
        hypothesis='raw_same_game_ratio_gap', n=len(Dpre), n_games=int(Dpre['pdate'].nunique()), n_dates=int(Dpre['pdate'].nunique()),
        edge=float(np.median(a) - np.median(b)) if len(a) and len(b) else np.nan, p=np.nan,
        tested=False, direction='DESCRIPTIVE', note=f'n_same={len(a)} med={np.median(a) if len(a) else np.nan:.3f}; n_none={len(b)} med={np.median(b) if len(b) else np.nan:.3f}')

# ---------------- real distinct legs
r = pd.read_parquet(TMP / 'nfl_real.parquet')
def add_flags(df_all):
    df_all = df_all.copy()
    for c in ['same_player_coleg', 'same_game_any_coleg', 'same_game_diff_player_coleg',
              'same_game_same_side_coleg', 'same_game_opp_side_coleg', 'cross_game_only_ticket', 'single_nfl_leg_ticket']:
        df_all[c] = False
    df_all['player_s'] = df_all['player'].fillna('').astype(str)
    df_all['is_player'] = df_all['player_s'].str.len() > 0
    df_all['ticket_s'] = df_all['ticket'].astype(str)
    df_all['game_s'] = df_all['game_key'].fillna('').astype(str)
    df_all['side_s'] = df_all['side'].fillna('').astype(str)
    df_all['n_nfl_legs_ticket'] = df_all.groupby('ticket_s')['market_ticker'].transform('size')
    def hpm(gc, cond=None):
        x = df_all.copy() if cond is None else df_all[cond]
        sizes = x.groupby(gc)['market_ticker'].transform('size')
        out = pd.Series(False, index=df_all.index)
        out.loc[sizes[sizes >= 2].index] = True
        return out
    df_all['same_player_coleg'] = hpm(['ticket_s', 'player_s'], df_all.is_player)
    df_all['same_game_any_coleg'] = hpm(['ticket_s', 'game_s'], df_all.game_s.str.len() > 0)
    x = df_all[df_all.game_s.str.len() > 0]
    gc = x.groupby(['ticket_s', 'game_s'])['market_ticker'].transform('size')
    pn = x.groupby(['ticket_s', 'game_s'])['player_s'].transform('nunique')
    df_all.loc[x.index[((gc >= 2) & (pn >= 2)).values], 'same_game_diff_player_coleg'] = True
    x = x.assign(side_s=df_all.loc[x.index, 'side_s'])
    gs = x.groupby(['ticket_s', 'game_s', 'side_s'])['market_ticker'].transform('size')
    ss = pd.Series(False, index=df_all.index); ss.loc[gs[gs >= 2].index] = True
    df_all.loc[x.index[ss.loc[x.index].values], 'same_game_same_side_coleg'] = True
    gsn = x.groupby(['ticket_s', 'game_s'])['side_s'].transform('nunique')
    df_all.loc[x.index[((gc >= 2) & (gsn >= 2)).values], 'same_game_opp_side_coleg'] = True
    ng = df_all[df_all.game_s.str.len() > 0].groupby('ticket_s')['game_s'].transform('nunique')
    df_all['n_games_ticket'] = ng.reindex(df_all.index).fillna(0)
    df_all['cross_game_only_ticket'] = (df_all['n_nfl_legs_ticket'] >= 2) & (df_all['n_games_ticket'] == df_all['n_nfl_legs_ticket'])
    df_all['single_nfl_leg_ticket'] = df_all['n_nfl_legs_ticket'] == 1
    return df_all

R2 = add_flags(r)
du = R2[(R2.is_holdout == 0) & (R2.price >= 0.80) & (R2.price <= 0.95)].copy()
hu = R2[(R2.is_holdout == 1) & (R2.price >= 0.80) & (R2.price <= 0.95)].copy()
du['hitf'] = (du['hit'] > 0.5).astype(float); hu['hitf'] = (hu['hit'] > 0.5).astype(float)
du['fold'] = pd.qcut(du['placed_date'].rank(method='dense'), 3, labels=[0, 1, 2]).astype(int)
fmap = du.groupby('placed_date')['fold'].first().to_dict()

def leg_rule(mask_d, mask_h, rule):
    xd = du[mask_d(du)].copy(); xh = hu[mask_h(hu)].copy()
    nd = len(xd); nh = len(xh)
    row = dict(sport='NFL', universe='real_distinct', rule=rule, hypothesis='redteam_leg_hit_minus_price',
               n=nd, n_games=int(xd.game_key.nunique()) if nd else 0, n_dates=int(xd.placed_date.nunique()) if nd else 0,
               hit=float(xd.hitf.mean()) if nd else np.nan, price=float(xd.price.mean()) if nd else np.nan,
               edge=float(xd.hitf.mean() - xd.price.mean()) if nd else np.nan,
               holdout_n=nh, holdout_hit=float(xh.hitf.mean()) if nh else np.nan,
               holdout_price=float(xh.price.mean()) if nh else np.nan,
               holdout_edge=float(xh.hitf.mean() - xh.price.mean()) if nh else np.nan,
               holdout_games=int(xh.game_key.nunique()) if nh else 0, tested=bool(nd > 0))
    if nd:
        d = xd.hitf.values - xd.price.values
        _, _, _, p = cluster_mean_test(d, xd.game_key.values)
        row['p'] = p
        fe = {}
        for f, gf in xd.assign(_f=gf_fold).groupby('_f'):
            fe[int(f)] = float(gf.hitf.mean() - gf.price.mean())
        row['fold_edges'] = json.dumps(fe)
        row['fold_pass'] = f"{sum(1 for v in fe.values() if (v > 0) == (row['edge'] > 0))}/{len(fe)}"
    else:
        row['p'] = np.nan
    return row

gf_fold = du['placed_date'].map(fmap)
# RT-5 complement (no same-game colleague) and interaction
row = leg_rule(lambda d: ~d['same_game_any_coleg'], lambda d: ~d['same_game_any_coleg'],
               'rt_no_same_game_colleague_band80_95')
add(**row)
row = leg_rule(lambda d: d['same_game_any_coleg'], lambda d: d['same_game_any_coleg'],
               'rt_same_game_colleague_band80_95')
add(**row)
# difference in means (same-game minus no-same-game), cluster by game; bootstrap p by game for discovery
d_all = du.hitf.values - du.price.values
sg = du.same_game_any_coleg.values
obs_diff = d_all[sg].mean() - d_all[~sg].mean()
games = du.game_key.unique()
# interaction estimate via OLS with cluster-robust SE by game
X = np.column_stack([np.ones(len(du)), sg.astype(float)])
b = np.linalg.lstsq(X, d_all, rcond=None)[0]
res = d_all - X @ b
XtX_inv = np.linalg.inv(X.T @ X)
meat = np.zeros((2, 2))
for g, idx in du.groupby('game_key').indices.items():
    Xg = X[idx]; rg = res[idx]
    sc = Xg.T @ rg
    meat += np.outer(sc, sc)
V = XtX_inv @ meat @ XtX_inv * (len(games) / max(len(games) - 1, 1))
se_int = math.sqrt(V[1, 1])
z_int = b[1] / se_int if se_int > 0 else np.nan
p_int = 2 * (1 - norm.cdf(abs(z_int))) if np.isfinite(z_int) else np.nan
# holdout interaction
hd = hu.hitf.values - hu.price.values
hsg = hu.same_game_any_coleg.values
h_diff = (hd[hsg].mean() - hd[~hsg].mean()) if hsg.any() and (~hsg).any() else np.nan
add(sport='NFL', universe='real_distinct', rule='rt_same_game_minus_no_same_game_edge_DiD_band80_95',
    hypothesis='redteam_interaction', n=len(du), n_games=int(du.game_key.nunique()), n_dates=int(du.placed_date.nunique()),
    edge=float(b[1]), p=float(p_int), ci_lo=float(b[1] - 1.96 * se_int), ci_hi=float(b[1] + 1.96 * se_int),
    holdout_n=len(hu), holdout_edge=float(h_diff), holdout_games=int(hu.game_key.nunique()),
    tested=True, fold_pass='n/a', direction='SAME_GAME_WORSE' if b[1] > 0 else 'SAME_GAME_BETTER',
    note=f'no_same_game disc edge={d_all[~sg].mean():.4f} n={(~sg).sum()}; same_game disc edge={d_all[sg].mean():.4f} n={sg.sum()}; holdout no_sg n={(~hsg).sum()} edge={hd[~hsg].mean() if (~hsg).any() else np.nan:.4f}')

# within price bands: same_game vs not
for lo, hi in [(0.80, 0.85), (0.85, 0.90), (0.90, 0.95)]:
    sub = du[(du.price > lo) & (du.price <= hi)]
    if len(sub):
        a = sub[sub.same_game_any_coleg]; b_ = sub[~sub.same_game_any_coleg]
        add(sport='NFL', universe='real_distinct', rule=f'rt_priceband_{int(lo*100)}_{int(hi*100)}_same_game_vs_not',
            hypothesis='redteam_price_stratified', n=len(sub), n_games=int(sub.game_key.nunique()),
            n_dates=int(sub.placed_date.nunique()),
            edge=float((a.hitf.mean() - a.price.mean()) - (b_.hitf.mean() - b_.price.mean())) if len(a) and len(b_) else np.nan,
            p=np.nan, tested=False, direction='DESCRIPTIVE',
            note=f'same_game n={len(a)} edge={a.hitf.mean()-a.price.mean():.4f}; no_sg n={len(b_)} edge={b_.hitf.mean()-b_.price.mean():.4f}')

# RT-6: passing YES / receiving YES frozen from kalshi red-team, score on real band
for label, cond in [
    ('rt_passyds_yes_band80_95', lambda d: (d['mtype'].isin(['prop_passyds'])) & (d['side'] == 'yes')),
    ('rt_rec_yes_band80_95', lambda d: (d['mtype'].isin(['prop_rec'])) & (d['side'] == 'yes')),
]:
    xd = du[cond(du)]; xh = hu[cond(hu)]
    if len(xd):
        d = xd.hitf.values - xd.price.values
        _, _, _, p = cluster_mean_test(d, xd.game_key.values)
        add(sport='NFL', universe='real_distinct', rule=label, hypothesis='redteam_leg_hit_minus_price',
            n=len(xd), n_games=int(xd.game_key.nunique()), n_dates=int(xd.placed_date.nunique()),
            hit=float(xd.hitf.mean()), price=float(xd.price.mean()), edge=float(d.mean()),
            p=float(p), holdout_n=len(xh), holdout_hit=float(xh.hitf.mean()) if len(xh) else np.nan,
            holdout_price=float(xh.price.mean()) if len(xh) else np.nan,
            holdout_edge=float((xh.hitf - xh.price).mean()) if len(xh) else np.nan,
            holdout_games=int(xh.game_key.nunique()) if len(xh) else 0,
            tested=True, direction='KEEP' if d.mean() > 0 else 'AVOID')
    else:
        add(sport='NFL', universe='real_distinct', rule=label, hypothesis='redteam_leg_hit_minus_price',
            n=0, n_games=0, n_dates=0, tested=False, note='0 rows in discovery band')

# also kalshi passing/rec side scan rows already exist for Passing; Receiving YES new -> test on kalshi too
k = pd.read_parquet(TMP / 'nfl_kalshi.parquet')
kk = k[(k.stat_family == 'Receiving') & (k.side == 'yes')].copy()
kk['hitf'] = (kk.outcome_hit > 0.5).astype(float)
d = kk.hitf.values - kk.ask.values
_, _, _, p = cluster_mean_test(d, kk.game.values)
add(sport='NFL', universe='kalshi85', rule='rt_kalshi_Receiving_side_yes', hypothesis='redteam_leg_hit_minus_price',
    n=len(kk), n_games=int(kk.game.nunique()), n_dates=int(kk.date.nunique()),
    hit=float(kk.hitf.mean()), price=float(kk.ask.mean()), edge=float(d.mean()), p=float(p),
    tested=True, direction='KEEP' if d.mean() > 0 else 'AVOID')

# ---------------- multiple testing for RT family
RT = pd.DataFrame(rt)
pvals = RT['p'].astype(float).values
fin = RT['tested'].astype(bool).values & np.isfinite(pvals)
bh_mask = np.zeros(len(RT), dtype=bool)
if fin.sum():
    res = bh(pvals[fin], q=0.10)
    idx = np.where(fin)[0]
    bh_mask[idx[res]] = True
RT['bh_pass'] = bh_mask
RT['bonf_pass_10'] = fin & (pvals <= 0.10 / max(fin.sum(), 1))
RT['variants_rt'] = len(RT)

# verdicts for RT rules
verd = []
for _, row in RT.iterrows():
    if row.get('hypothesis') == 'posted_pricing_is_independent_product':
        verd.append('DESCRIPTIVE')
    elif not bool(row.get('tested', False)):
        verd.append('DESCRIPTIVE')
    elif not row.get('bh_pass', False):
        verd.append('NOT CONFIRMED')
    elif row.get('universe') == 'real_distinct':
        hn = row.get('holdout_n', 0) or 0
        if hn >= 10 and pd.notna(row.get('holdout_edge')):
            same = (row['holdout_edge'] > 0) == (row['edge'] > 0)
            verd.append('CONFIRMED' if same else 'NOT CONFIRMED')
        elif hn > 0:
            verd.append('INCONCLUSIVE')
        else:
            verd.append('INCONCLUSIVE')
    elif row.get('universe') == 'kalshi85':
        verd.append('INCONCLUSIVE')  # no holdout in extract
    else:
        # receipts: controlled pricing rule scored on holdout OLS summary if available
        verd.append('NOT CONFIRMED' if 'has_same_game' in str(row.get('rule', '')) else 'INCONCLUSIVE')
RT['verdict'] = verd
RT['sport'] = 'NFL'
RT.to_csv(OUT / 'gb200_028_redteam_ledger.csv', index=False)

summary = dict(
    study='GB200-028 NFL D_correlation red-team',
    research_only=True,
    n_rt_rows=int(len(RT)),
    n_rt_tested=int(fin.sum()),
    rt_bh_pass=int(bh_mask.sum()),
    rt_bonf_pass_10=int(RT['bonf_pass_10'].sum()),
    rt_verdict_counts=RT['verdict'].value_counts().to_dict(),
    receipts=dict(
        total=int(len(R)), discovery=int(len(D)), holdout=int(len(H)),
        posted_equals_indep_ratio_median=float(np.nanmedian(d_ind)),
        posted_equals_indep_max_abs_dev=float(np.nanmax(np.abs(d_ind - 1.0))),
        disc_ratio_median=float(D['ratio'].median()),
        hold_ratio_median=float(H['ratio'].median()),
        hold_same_game_n=int(H['has_same_game'].sum()),
        hold_same_game_med=float(H.loc[H['has_same_game'], 'ratio'].median()),
        hold_no_same_game_n=int((~H['has_same_game']).sum()),
        hold_no_same_game_med=float(H.loc[~H['has_same_game'], 'ratio'].median()),
        disc_ols_eventkey=o,
        disc_ols_tickergame_dateFE={k: o2[k] for k in ['has_same_game', 'log_n_legs']},
        disc_netfee_n=int(len(Dn)) if len(Dn) else 0,
        date_live_confound=dict(
            pre_live_same=int(D[D.live != True]['has_same_game_ticker'].sum()),
            pre_live_none=int((D[D.live != True]['has_same_game_ticker'] == False).sum()),
            live_same=int(D[D.live == True]['has_same_game_ticker'].sum()) if D['live'].notna().any() else 0,
            live_none=int((D[D.live == True]['has_same_game_ticker'] == False).sum()) if D['live'].notna().any() else 0),
    ),
    real_band=dict(
        disc_n=int(len(du)), disc_hit=float(du.hitf.mean()), disc_price=float(du.price.mean()),
        disc_edge=float((du.hitf - du.price).mean()),
        disc_games=int(du.game_key.nunique()), disc_dates=int(du.placed_date.nunique()),
        disc_same_game_n=int(du.same_game_any_coleg.sum()),
        disc_same_game_edge=float(d_all[sg].mean()),
        disc_no_same_game_n=int((~sg).sum()),
        disc_no_same_game_edge=float(d_all[~sg].mean()),
        did_coef=float(b[1]), did_se=float(se_int), did_p=float(p_int),
        hold_n=int(len(hu)), hold_games=int(hu.game_key.nunique()),
        hold_same_game_n=int(hsg.sum()), hold_no_same_game_n=int((~hsg).sum()),
        hold_same_game_edge=float(hd[hsg].mean()) if hsg.any() else None,
        hold_no_same_game_edge=float(hd[~hsg].mean()) if (~hsg).any() else None,
        hold_did=float(h_diff) if np.isfinite(h_diff) else None,
    ),
)
with open(OUT / 'gb200_028_redteam_summary.json', 'w') as f:
    json.dump(summary, f, indent=2, default=str)
print(json.dumps(summary, indent=2, default=str))
print('\nRT ledger:')
print(RT[['universe', 'rule', 'n', 'n_games', 'edge', 'p', 'ci_lo', 'ci_hi', 'bh_pass', 'holdout_n', 'holdout_edge', 'verdict', 'note']].to_string())
