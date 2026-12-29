"""nhl_situ confirmatory analysis per research/nhl_factors/PREREG.md (frozen 2026-10-21, commit 5a472f7)."""
import json, math, os
import numpy as np, pandas as pd
from scipy.optimize import minimize, fsolve
from scipy.stats import norm, poisson
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import PoissonRegressor
from models.nhl_situ.parse import CACHE, ROOT
from models.nhl_situ import markets as M
from models.nhl_situ.bootstrap import sums_draws, corr_from_sums, tail

RNG = np.random.default_rng(20261021); B = 2000
logit = lambda p: np.log(np.clip(p, 1e-6, 1-1e-6) / (1 - np.clip(p, 1e-6, 1-1e-6)))
sig = lambda z: 1 / (1 + np.exp(-z))


def ll(p, y): p = np.clip(p, 1e-6, 1-1e-6); return -(y*np.log(p) + (1-y)*np.log(1-p))


def cluster_boot(df, cl, stat, b=B):
    """Bootstrap a statistic over resampled clusters; returns array of draws."""
    groups = [g.index.values for _, g in df.groupby(cl)]
    k = len(groups); draws = []
    for _ in range(b):
        idx = np.concatenate([groups[i] for i in RNG.integers(0, k, k)])
        draws.append(stat(df.loc[idx]))
    return np.array(draws)


# ------------------------------------------------------------------ data
def load_games():
    tf = pd.read_pickle(f'{CACHE}/team_feats.pkl'); tg = pd.read_pickle(f'{CACHE}/team_games.pkl')
    tf = tf.merge(tg[['gid', 'team', 'ot', 'so', 'start']], on=['gid', 'team'])
    h = tf[tf.home].add_suffix('_h').rename(columns={'gid_h': 'gid'}); a = tf[~tf.home].add_suffix('_a').rename(columns={'gid_a': 'gid'})
    g = h.merge(a, on='gid')
    g['season'] = g.season_h; g['date'] = g.date_h
    mk = M.game_markets(tg); g = g.merge(mk, on='gid', how='left')
    return g


def solve_ma(p_ml, p_over, line, q):
    """Independent Poisson λh, λa reproducing no-vig ML (OT-inclusive, regulation tie → home wins w.p. q)
    and P(total > line) where a regulation tie adds one goal (OT/SO winner)."""
    def probs(lh, la):
        k = np.arange(0, 16); ph = poisson.pmf(k, lh); pa = poisson.pmf(k, la); J = np.outer(ph, pa)
        win = np.tril(J, -1).sum(); tie = np.trace(J)
        T = np.add.outer(k, k) + np.eye(16)  # tie → +1 goal
        over = J[T > line].sum()
        return win + q * tie, over, J
    def f(x):
        w, o, _ = probs(math.exp(x[0]), math.exp(x[1])); return [w - p_ml, o - p_over]
    x0 = [math.log(line / 2 * 1.05), math.log(line / 2 * .95)]
    sol, info, ier, _ = fsolve(f, x0, full_output=True)
    return (math.exp(sol[0]), math.exp(sol[1])) if ier == 1 else (np.nan, np.nan)


def joint(lh, la, k=16):
    r = np.arange(k); return np.outer(poisson.pmf(r, lh), poisson.pmf(r, la))


def ladder(J, q):
    """Final-score probabilities incl. OT/SO goal: returns dict of event probabilities."""
    k = J.shape[0]; r = np.arange(k); H, A = np.meshgrid(r, r, indexing='ij')
    tie = (H == A)
    out = {}
    for t in np.arange(3.5, 10, 1.0): out[f'tot_over_{t}'] = J[(H + A + tie) > t].sum()
    for m in np.arange(-3.5, 4, 1.0):  # P(home final margin > m)
        reg = J[~tie & ((H - A) > m)].sum(); ot_home = J[tie].sum() * q * (1 > m); ot_away = J[tie].sum() * (1 - q) * (-1 > m)
        out[f'home_margin_gt_{m}'] = reg + ot_home + ot_away
    for t in np.arange(0.5, 6, 1.0):
        out[f'home_tt_over_{t}'] = J[(H + tie * q) > t].sum() if False else (J[~tie & (H > t)].sum() + q * J[tie & (H + 1 > t)].sum() + (1 - q) * J[tie & (H > t)].sum())
        out[f'away_tt_over_{t}'] = J[~tie & (A > t)].sum() + (1 - q) * J[tie & (A + 1 > t)].sum() + q * J[tie & (A > t)].sum()
    out['home_win'] = J[~tie & (H > A)].sum() + q * J[tie].sum()
    return out


def outcomes_ladder(row):
    h, a = row.gf_h, row.ga_h; out = {}
    for t in np.arange(3.5, 10, 1.0): out[f'tot_over_{t}'] = float(h + a > t)
    for m in np.arange(-3.5, 4, 1.0): out[f'home_margin_gt_{m}'] = float(h - a > m)
    for t in np.arange(0.5, 6, 1.0): out[f'home_tt_over_{t}'] = float(h > t); out[f'away_tt_over_{t}'] = float(a > t)
    out['home_win'] = float(h > a)
    return out


# ------------------------------------------------------------------ factor definitions (PREREG table)
def game_factors(g):
    F = {}
    d = lambda c: g[c + '_h'] - g[c + '_a']
    F['G01'] = ('ML', d('rest'), 1); F['G02'] = ('ML', d('b2b'), -1); F['G03'] = ('TOT', g.b2b_h + g.b2b_a, 1)
    F['G04'] = ('ML', d('goalie_b2b'), -1); F['G05'] = ('ML', d('backup'), -1)
    F['G06'] = ('TOT', g.goalie_b2b_h + g.goalie_b2b_a + g.backup_h + g.backup_a, 1)
    F['G07'] = ('ML', g.tz_shift_a, 1); F['G08'] = ('ML', g.travel_km_a, 1); F['G09'] = ('ML', g.trip_idx_a, 1)
    F['G10'] = ('ML', g.homecoming_h, -1); F['G11'] = ('ML', d('three_in_four'), -1); F['G12'] = ('TOT', g.divisional_h, -1)
    F['G13'] = ('TOT', g.ref_rate_h, 1); F['G14'] = ('TOT', g.en_gf_h + g.en_ga_h + g.en_gf_a + g.en_ga_a, 1)
    base = g[g.season == 2023]
    z = lambda s, ref: (s - ref.mean()) / ref.std()
    fh = g.close_pl_fav_home == True
    fav_en = np.where(fh, g.en_gf_h, g.en_gf_a); dog_pull = np.where(fh, g.pull_secs_a, g.pull_secs_h)
    ref_en = pd.concat([base.en_gf_h, base.en_gf_a]); ref_pull = pd.concat([base.pull_secs_h, base.pull_secs_a])
    combo = z(pd.Series(fav_en, index=g.index), ref_en) + z(pd.Series(dog_pull, index=g.index), ref_pull)
    combo[g.close_pl_fav_home.isna()] = np.nan
    F['G15'] = ('PL', combo, 1); F['G16'] = ('ML', d('comeback'), 1); F['G17'] = ('ML', d('pdo10'), -1)
    F['G18'] = ('TOT', g.sh10_h + g.sh10_a, -1); F['G19'] = ('ML', d('shot_minus_goal'), 1); F['G20'] = ('ML', d('g_workload'), -1)
    F['G21'] = ('ML', (g.miss_toi_F_h + g.miss_toi_D_h) - (g.miss_toi_F_a + g.miss_toi_D_a), -1)
    F['G22'] = ('TOT', (g.block_rate_h + g.block_rate_a) / 2, -1)
    F['G23'] = ('TOT', g.ppg_for_h + g.ppg_against_h + g.ppg_for_a + g.ppg_against_a, 1)
    F['G24'] = ('ML', d('fo_pct'), 1); F['G25'] = ('ML', d('hits'), 0)
    pdo_fav = np.where(fh, g.pdo10_h - g.pdo10_a, g.pdo10_a - g.pdo10_h); s = pd.Series(pdo_fav, index=g.index); s[g.close_pl_fav_home.isna()] = np.nan
    F['G26'] = ('PL', s, -1)
    return F


def market_cols(g, mkt, phase='close'):
    """returns p (no-vig, positive side), y, dec_pos, dec_neg"""
    if mkt == 'ML':
        return g[f'{phase}_p_ml'], g.y_ml, g[f'{phase}_d_ml_h'], g[f'{phase}_d_ml_a']
    if mkt == 'TOT':
        y = np.where(g.total > g[f'{phase}_tot'], 1., np.where(g.total < g[f'{phase}_tot'], 0., np.nan))
        return g[f'{phase}_p_over'], pd.Series(y, index=g.index), g[f'{phase}_d_over'], g[f'{phase}_d_under']
    if mkt == 'PL':
        fm = np.where(g[f'{phase}_pl_fav_home'] == True, g.margin, -g.margin)
        y = pd.Series(np.where(g[f'{phase}_pl_fav_home'].isna(), np.nan, (fm >= 2).astype(float)), index=g.index)
        return g[f'{phase}_p_pl_fav'], y, g[f'{phase}_d_pl_fav'], g[f'{phase}_d_pl_dog']


def load_props():
    rows = []
    pp = pd.read_pickle(f'{CACHE}/prop_prices.pkl')
    for mk, name in (('sog', 'SOG'), ('points', 'PTS')):
        d = pd.read_pickle(f'{ROOT}/projection_cache/nhl_{mk}_scored.pkl'); d = d[d.modal].copy(); d['mkt'] = name
        rows.append(d)
    d = pd.concat(rows, ignore_index=True); d['pid'] = d.pid.astype(str); d['gid'] = d.gid.astype(str)
    d = d.merge(pp, on=['event_id', 'market', 'pid', 'line'], how='left')
    # Scored projection caches carry mean-book probabilities. Frozen protocol requires
    # median of paired-book no-vig probabilities, not no-vig of median prices.
    quotes = pd.read_pickle(f'{ROOT}/engine/quotes_nhl.pkl')
    keys = ['event_id', 'market', 'pid', 'line']
    median = quotes.groupby(keys, as_index=False).p_over_nv.median().rename(columns={'p_over_nv': 'median_market_p'})
    d = d.merge(median, on=keys, how='left', validate='many_to_one')
    d['mean_book_market_p'] = d.market_p
    d['market_p'] = d.median_market_p

    pf = pd.read_pickle(f'{CACHE}/player_feats.pkl'); pf['pid'] = pf.pid.astype(str)
    pg = pd.read_pickle(f'{CACHE}/player_games.pkl'); pg['pid'] = pg.pid.astype(str)
    d = d.merge(pf, on=['gid', 'pid'], how='left').merge(pg[['gid', 'pid', 'pos', 'team']].rename(columns={'team': 'nhl_team'}), on=['gid', 'pid'], how='left')
    tf = pd.read_pickle(f'{CACHE}/team_feats.pkl')
    own = tf.add_prefix('t_').rename(columns={'t_gid': 'gid', 't_team': 'nhl_team'})
    d = d.merge(own, on=['gid', 'nhl_team'], how='left')
    opp = tf.add_prefix('o_').rename(columns={'o_gid': 'gid', 'o_team': 't_opp'})
    d = d.merge(opp, on=['gid', 't_opp'], how='left')
    # top-6 F flag via prior TOI within target lineup (CTK)
    lu = pg.merge(pf[['gid', 'pid', 'toi_prior']], on=['gid', 'pid'])
    lu['rk'] = lu[lu.pos == 'F'].groupby(['gid', 'team']).toi_prior.rank(ascending=False)
    d = d.merge(lu[['gid', 'pid', 'rk']], on=['gid', 'pid'], how='left')
    d['season'] = d.gid.str[:4].astype(int)
    return d


def prop_factors(d, g):
    # team implied goals from MA solver per game (close) − team EW gf
    imp = {}
    for r in g.dropna(subset=['lam_h']).itertuples():
        imp[(r.gid, True)] = r.lam_h; imp[(r.gid, False)] = r.lam_a
    d['team_impl'] = [imp.get((gi, bool(h)), np.nan) for gi, h in zip(d.gid, d.t_home)]
    d['impl_vs_form'] = d.team_impl - d.t_gf
    miss = np.where(d.pos == 'D', d.t_miss_toi_D, d.t_miss_toi_F)
    F = {}
    F['P01'] = ('SOG', d.t_rink_sog, 1); F['P02'] = ('SOG', d.oz_share, 1); F['P03'] = ('PTS', d.oz_share, 1)
    F['P04'] = ('SOG', pd.Series(miss, index=d.index), 1); F['P05'] = ('PTS', pd.Series(miss, index=d.index), 1)
    F['P06'] = ('PTS', d.t_ref_rate * d.pp_share5, 1); F['P07'] = ('SOG', d.t_ref_rate * d.pp_share5, 1)
    F['P08'] = ('SOG', d.o_block_rate, -1); F['P09'] = ('PTS', d.o_goalie_b2b, 1)
    F['P10'] = ('PTS', d.impl_vs_form, 1); F['P11'] = ('SOG', d.impl_vs_form, 1); F['P12'] = ('PTS', d.pp_promo, 1)
    bs = d.t_bottom_share.where((d.pos == 'F') & (d.rk <= 6)); F['P13'] = ('SOG', bs, -1)
    F['P14'] = ('PTS', d.t_divisional, -1)
    trav = ((d.t_east_shift >= 2) | ((d.t_b2b == 1) & (d.t_tz_shift >= 1))).astype(float).where(d.t_east_shift.notna())
    F['P15'] = ('PTS', trav, -1)
    F['P15'] = ('PTS', trav, -1)
    return F


# ------------------------------------------------------------------ tests
def corr_test(df, s, two_sided=False, cl='cl'):
    x = df.assign(s=s).dropna(subset=['s', 'r'])
    if len(x) < 30 or x.s.std() == 0: return dict(n=len(x), corr=None, p=None)
    x = x.reset_index(drop=True)
    c = np.corrcoef(x.s, x.r)[0, 1]
    v = np.column_stack([np.ones(len(x)), x.s, x.r, x.s*x.s, x.r*x.r, x.s*x.r])
    draws = corr_from_sums(sums_draws(v, x[cl], RNG, B))
    se = np.nanstd(draws)
    p = tail(draws, c, two_sided)
    return dict(n=len(x), clusters=int(x[cl].nunique()), corr=float(c), se=float(se), p=float(p), ci=[float(np.nanpercentile(draws, 2.5)), float(np.nanpercentile(draws, 97.5))])


def roi_stats(b, cl='cl'):
    if len(b) == 0: return dict(n=0)
    b = b.reset_index(drop=True)
    v = sums_draws(np.column_stack([np.ones(len(b)), b.profit]), b[cl], RNG, B)
    draws = v[:, 1] / v[:, 0]
    return dict(n=int(len(b)), hit=float(b.win.mean()), be=float((1 / b.price).mean()), roi=float(b.profit.mean()),
                roi_ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))])


def paper_factor(df, s, cl='cl'):
    """Frozen top signed tercile → positive side; strictly earlier-season cuts."""
    x = df.assign(s=s).dropna(subset=['s', 'y', 'dpos', 'dneg'])
    bets = []
    for S in sorted(x.season.unique()):
        if S < 2024: continue
        prior = x[x.season < S].s
        if len(prior) < 50: continue
        lo, hi = prior.quantile(1/3), prior.quantile(2/3)
        cur = x[x.season == S]
        pos = cur[cur.s > hi]; neg = cur[cur.s < lo]
        if lo == hi: pos = cur[cur.s > hi]; neg = cur[cur.s < lo]
        for side, z in ((1, pos),):
            win = (z.y == side); price = z.dpos if side else z.dneg
            bets.append(pd.DataFrame(dict(win=win.values, price=price.values, profit=np.where(win, price - 1, -1.), cl=z[cl].values, season=z.season.values)))
    if not bets: return dict(all=dict(n=0), y2025=dict(n=0))
    b = pd.concat(bets, ignore_index=True)
    return dict(all=roi_stats(b), y2025=roi_stats(b[b.season >= 2025]))


# ------------------------------------------------------------------ combined models
def ridge_offset(X, y, off, C):
    n, k = X.shape
    def f(w):
        z = off + w[0] + X @ w[1:]; p = sig(z)
        l = -np.sum(y * np.log(np.clip(p, 1e-9, 1)) + (1 - y) * np.log(np.clip(1 - p, 1e-9, 1))) + 0.5 / C * np.sum(w[1:] ** 2) * 1.0
        gr = np.concatenate([[np.sum(p - y)], X.T @ (p - y)]); gr[1:] += w[1:] / C
        return l, gr
    return minimize(f, np.zeros(k + 1), jac=True, method='L-BFGS-B').x


def prep(X, ref):
    mu, sd = ref.mean(), ref.std().replace(0, 1).fillna(1)
    return ((X - mu) / sd).fillna(0).values


def walk_forward(df, feats, kind, C=None):
    out = pd.Series(np.nan, index=df.index)
    for S in sorted(df.season.unique()):
        tr = df[df.season < S]; te = df[df.season == S]
        if len(tr) < 300: continue
        if kind == 'ridge':
            w = ridge_offset(prep(tr[feats], tr[feats]), tr.y.values, logit(tr.p.values), C)
            out[te.index] = sig(logit(te.p.values) + w[0] + prep(te[feats], tr[feats]) @ w[1:])
        else:
            m = HistGradientBoostingClassifier(max_depth=3, max_iter=150, learning_rate=0.05, l2_regularization=1.0, min_samples_leaf=50, random_state=0)
            m.fit(np.column_stack([tr[feats].values, logit(tr.p.values)]), tr.y.values)
            out[te.index] = m.predict_proba(np.column_stack([te[feats].values, logit(te.p.values)]))[:, 1]
    return out


def choose_C(df, feats):
    tr = df[df.season == 2023]; te = df[df.season == 2024]; best = None
    for C in (0.01, 0.1, 1.0):
        w = ridge_offset(prep(tr[feats], tr[feats]), tr.y.values, logit(tr.p.values), C)
        p = sig(logit(te.p.values) + w[0] + prep(te[feats], tr[feats]) @ w[1:]); l = ll(p, te.y.values).mean()
        if best is None or l < best[1]: best = (C, l)
    return best[0]


def dll_test(df, col, cl='cl'):
    x = df.dropna(subset=[col]).reset_index(drop=True)
    x = x[x.season >= 2025].reset_index(drop=True)
    if len(x) < 50: return dict(n=len(x), p=None)
    x['d'] = ll(x.p.values, x.y.values) - ll(x[col].values, x.y.values)
    x['db'] = (x.p - x.y) ** 2 - (x[col] - x.y) ** 2
    v = sums_draws(np.column_stack([np.ones(len(x)), x.d]), x[cl], RNG, B)
    draws = v[:, 1] / v[:, 0]; se = draws.std()
    return dict(n=len(x), dll=float(x.d.mean()), dll_ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                dbrier=float(x.db.mean()), p=tail(draws, x.d.mean()) if se > 0 else None)


def paper_model(df, col, cl='cl', edge=0.03):
    x = df.dropna(subset=[col, 'dpos', 'dneg']); x = x[x.season >= 2024]
    e = x[col] - x.p; x = x[e.abs() >= edge]; side = (x[col] > x.p)
    win = np.where(side, x.y == 1, x.y == 0); price = np.where(side, x.dpos, x.dneg)
    b = pd.DataFrame(dict(win=win, price=price, profit=np.where(win, price - 1, -1.), cl=x[cl].values, season=x.season.values))
    return dict(all=roi_stats(b), y2025=roi_stats(b[b.season >= 2025]))


# ------------------------------------------------------------------ gap buckets & calibration
def gap_buckets(df, col, cl='cl'):
    x = df.dropna(subset=[col, 'p', 'y']).copy(); x = x[x.season >= 2024]
    side = x[col] >= x.p
    x['mp'] = np.where(side, x[col], 1 - x[col]); x['ip'] = np.where(side, x.p, 1 - x.p)
    x['win'] = np.where(side, x.y == 1, x.y == 0).astype(float)
    x['price'] = np.where(side, x.dpos, x.dneg); x['gap'] = (x.mp - x.ip) * 100
    out = {}
    for per, z0 in (('2024+', x), ('2025+', x[x.season >= 2025])):
        res = []
        for lo, hi in ((0, 5), (5, 10), (10, 20), (20, 101)):
            z = z0[(z0.gap >= lo) & (z0.gap < hi)].reset_index(drop=True)
            if len(z) == 0: res.append(dict(bucket=f'{lo}-{hi}', n=0)); continue
            hd = cluster_boot(z, cl, lambda q: q.win.mean(), b=1000) if len(z) > 5 else np.array([np.nan])
            zp = z.dropna(subset=['price'])
            res.append(dict(bucket=f'{lo}-{hi}', n=int(len(z)), model_p=float(z.mp.mean()), implied=float(z.ip.mean()), hit=float(z.win.mean()),
                            hit_ci=[float(np.nanpercentile(hd, 2.5)), float(np.nanpercentile(hd, 97.5))],
                            roi=float(np.where(zp.win == 1, zp.price - 1, -1).mean()) if len(zp) else None))
        out[per] = res
    return out


def calib_bins(p, y, edges=(0.5, 0.6, 0.7, 0.8, 0.9, 1.0001)):
    p, y = np.asarray(p, float), np.asarray(y, float); m = ~(np.isnan(p) | np.isnan(y)); p, y = p[m], y[m]
    side = p >= 0.5; sp = np.where(side, p, 1 - p); sy = np.where(side, y, 1 - y); out = []
    for lo, hi in zip(edges, edges[1:]):
        k = (sp >= lo) & (sp < hi); n = int(k.sum())
        if n == 0: out.append(dict(bin=f'{lo:.1f}-{min(hi,1):.1f}', n=0)); continue
        h = sy[k].mean(); se = math.sqrt(max(h * (1 - h), 1e-9) / n)
        out.append(dict(bin=f'{lo:.1f}-{min(hi,1):.1f}', n=n, pred=float(sp[k].mean()), hit=float(h), ci=[float(h - 1.96 * se), float(h + 1.96 * se)]))
    return out


def bh(ps, q=0.10):
    items = sorted([(p, k) for k, p in ps.items() if p is not None]); m = len(items); passed = set(); qv = {}
    for i, (p, k) in enumerate(items, 1):
        qv[k] = p * m / i
    # monotone q-values
    run = 1.0
    for p, k in reversed(items): run = min(run, qv[k]); qv[k] = run
    return {k: v for k, v in qv.items()}
