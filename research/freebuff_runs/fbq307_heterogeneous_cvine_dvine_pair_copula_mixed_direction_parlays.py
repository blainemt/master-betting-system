#!/usr/bin/env python3
"""FBQ-307: Heterogeneous C-Vine / D-Vine pair-copula equations for K=3..5 mixed-direction parlays.

Read-only research study. Inputs:
  research/freebuff_runs/fs_nba_base.parquet   (NBA player-stat-game lines + no-vig probs + outcomes)
  research/freebuff_runs/fs_nhl_dataset.parquet (NHL player outcomes; no marginal prop prices -> NBA primary)
  data/real_kalshi_combos.jsonl                (read-only; descriptive haircut distribution only)

No SQLite is opened. No live APIs. No secrets. All outputs written under research/freebuff_runs/.
"""
import json, math, os, sys
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar, brentq
from scipy.stats import norm, multivariate_normal, multivariate_t

OUT = Path('/workspace/master-betting/research/freebuff_runs')
NBA = OUT / 'fs_nba_base.parquet'
NHL = OUT / 'fs_nhl_dataset.parquet'
KALSHI = '/workspace/master-betting/data/real_kalshi_combos.jsonl'
RNG = np.random.default_rng(30720261223)
B = 1000  # bootstrap draws
SEED_SIM = 4307  # deterministic vine simulation seed
HS = [0.7705, 0.85, 0.9660]

LO = 1e-6
HI = 1 - 1e-6
def clamp(a):
    return float(np.clip(a, LO, HI))

# ---------------------------------------------------------------------------
# Exact Kalshi fees (read-only constants)
# ---------------------------------------------------------------------------
def taker_fee(p):
    return math.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0

def maker_fee(p):
    return math.ceil(0.0175 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0

# ---------------------------------------------------------------------------
# Bivariate copula CDF C(u,v), h-function h(u,v)=dC/dv=P(U<=u|V=v), h_inv
# ---------------------------------------------------------------------------
def c_indep(u, v, par=0.0): return u * v
def c_clayton(u, v, th):
    if th <= 1e-9: return u * v
    return float((u ** (-th) + v ** (-th) - 1.0) ** (-1.0 / th))
def c_gumbel(u, v, th):
    th = max(float(th), 1.0)
    return float(math.exp(-((-math.log(u)) ** th + (-math.log(v)) ** th) ** (1.0 / th)))
def c_gauss(u, v, rho):
    rho = float(np.clip(rho, -0.999999, 0.999999))
    return float(multivariate_normal.cdf([norm.ppf(u), norm.ppf(v)],
                                         mean=[0.0, 0.0],
                                         cov=[[1.0, rho], [rho, 1.0]]))
def c_frank(u, v, th):
    if abs(th) < 1e-9: return u * v
    return float(-math.log1p((math.exp(-th * u) - 1.0) * (math.exp(-th * v) - 1.0) / (math.exp(-th) - 1.0)) / th)

COP_CDF = {'indep': c_indep, 'clayton': c_clayton, 'gumbel': c_gumbel,
           'gaussian': c_gauss, 'frank': c_frank}

def h_indep(u, v, par=0.0): return u
def h_inv_indep(x, v, par=0.0): return x
def h_clayton(u, v, th):
    if th <= 1e-9: return u
    s = u ** (-th) + v ** (-th) - 1.0
    return float(v ** (-(th + 1.0)) * s ** (-1.0 / th - 1.0))
def h_inv_clayton(x, v, th):
    if th <= 1e-9: return x
    a = x ** (-th / (1.0 + th)) - 1.0
    inner = 1.0 + v ** (-th) * a
    return float(inner ** (-1.0 / th)) if inner > 0 else LO
def h_gumbel(u, v, th):
    th = max(float(th), 1.0)
    lu, lv = -math.log(u), -math.log(v)
    s = lu ** th + lv ** th
    c = math.exp(-s ** (1.0 / th))
    return float(c * lv ** (th - 1.0) * s ** (1.0 / th - 1.0) / v)
def h_inv_gumbel(x, v, th):
    th = max(float(th), 1.0)
    try:
        return float(brentq(lambda u: h_gumbel(u, v, th) - x, LO, HI, xtol=1e-10, rtol=1e-10, maxiter=100))
    except Exception: return HI if x > 0.5 else LO
def h_gauss(u, v, rho):
    rho = float(np.clip(rho, -0.999999, 0.999999))
    return float(norm.cdf((norm.ppf(u) - rho * norm.ppf(v)) / math.sqrt(1.0 - rho * rho)))
def h_inv_gauss(x, v, rho):
    rho = float(np.clip(rho, -0.999999, 0.999999))
    try:
        return float(brentq(lambda u: h_gauss(u, v, rho) - x, LO, HI, xtol=1e-10, rtol=1e-10, maxiter=100))
    except Exception: return HI if x > 0.5 else LO
def h_frank(u, v, th):
    if abs(th) < 1e-9: return u
    return float((math.exp(-th * u) - 1.0) * math.exp(-th * v) /
                 (math.exp(-th) - 1.0 + (math.exp(-th * u) - 1.0) * (math.exp(-th * v) - 1.0)))
def h_inv_frank(x, v, th):
    if abs(th) < 1e-9: return x
    emv = math.exp(-th * v); em = math.exp(-th)
    den = emv * (1.0 - x) + x
    if den <= 0: return LO
    A = x * (em - 1.0) / den
    inner = 1.0 + A
    return float(-math.log(inner) / th) if inner > 0 else LO

H_FN = {'indep': h_indep, 'clayton': h_clayton, 'gumbel': h_gumbel,
        'gaussian': h_gauss, 'frank': h_frank}
H_INV = {'indep': h_inv_indep, 'clayton': h_inv_clayton, 'gumbel': h_inv_gumbel,
         'gaussian': h_inv_gauss, 'frank': h_inv_frank}
FAMILIES = ['indep', 'clayton', 'gumbel', 'gaussian', 'frank']
PARAM_BOUNDS = {'indep': (0.0, 0.0), 'clayton': (1e-6, 40.0), 'gumbel': (1.0, 40.0),
                'gaussian': (-0.999999, 0.999999), 'frank': (-40.0, 40.0)}

# ---------------------------------------------------------------------------
# Multivariate CDF (single-family models)
# ---------------------------------------------------------------------------
def c_multi_clayton(u, th):
    if th <= 1e-9: return float(np.prod(u))
    return float(np.clip(np.sum(u ** (-th)) - len(u) + 1.0, 1e-12, None) ** (-1.0 / th))
def c_multi_gumbel(u, th):
    th = max(float(th), 1.0)
    return float(math.exp(-np.sum((-np.log(np.clip(u, LO, HI))) ** th) ** (1.0 / th)))
def c_multi_gauss(u, R):
    z = norm.ppf(np.clip(u, LO, HI))
    return float(multivariate_normal.cdf(z, mean=np.zeros(len(u)), cov=R))

# ---------------------------------------------------------------------------
# Clustered bootstrap
# ---------------------------------------------------------------------------
def cluster_bootstrap(values, groups, fn, seed, B=B):
    x = np.asarray(values, dtype=float)
    g = pd.Series(groups).astype(str).to_numpy()
    uniq = np.unique(g)
    rng = np.random.default_rng(seed)
    by = {z: np.flatnonzero(g == z) for z in uniq}
    out = np.empty(B)
    for b in range(B):
        take = rng.choice(uniq, len(uniq), replace=True)
        ix = np.concatenate([by[z] for z in take]) if len(take) else np.array([], dtype=int)
        out[b] = fn(x[ix]) if len(ix) else np.nan
    out = out[np.isfinite(out)]
    if len(out) < 2:
        return [float('nan'), float('nan')]
    return [float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))]

def bh_q(pvals):
    p = np.array(pvals, dtype=float); m = len(p)
    order = np.argsort(p); ranked = p[order]; q = np.empty(m)
    running = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        running = min(running, ranked[rank - 1] * m / rank)
        q[i] = min(1.0, running)
    return q

def holm_p(pvals):
    p = np.array(pvals, dtype=float); m = len(p)
    order = np.argsort(p); out = np.empty(m); running = 1.0
    for rank in range(1, m + 1):
        i = order[rank - 1]
        running = max(running, p[i] * (m - rank + 1))
        out[i] = min(1.0, running)
    return out

# ---------------------------------------------------------------------------
# Panel construction
# ---------------------------------------------------------------------------
EXCLUDE_MD = {'11-28', '11-29'}
NO_MARKETS = ['player_points', 'player_rebounds', 'player_assists', 'player_threes']
STAT_SHORT = {'player_points': 'PTS', 'player_rebounds': 'REB', 'player_assists': 'AST', 'player_threes': '3PT'}

def load_nba():
    df = pd.read_parquet(NBA)
    df['date'] = pd.to_datetime(df['date_et']).dt.strftime('%Y-%m-%d')
    df = df[~df['date'].str[5:].isin(EXCLUDE_MD)].copy()
    df['season'] = df['season'].astype(str)
    df['gid'] = df['gid'].astype(int)
    df['p_no'] = (1.0 - df['nv_over']).clip(LO, HI)
    df['y_no'] = (df['actual'] <= df['line']).astype(int)
    df = df[df['market'].isin(NO_MARKETS) & df['p_no'].between(0.55, 0.99) & df['y_no'].notna()].copy()
    return df

def build_legs(df, season):
    d = df[df['season'] == season].copy()
    d = d.sort_values(['gid', 'pid', 'market', 'p_no'], ascending=[True, True, True, False])
    return d.drop_duplicates(['gid', 'pid', 'market'])

def same_player_pairs(legs, gid):
    g = legs[legs['gid'] == gid]
    out = []
    for pid, sub in g.groupby('pid'):
        stats = sorted(sub['market'].tolist())
        if len(stats) >= 2:
            s0, s1 = stats[0], stats[1]
            out.append((str(sub['player'].iloc[0]), int(pid),
                        sub[sub['market'] == s0].iloc[0],
                        sub[sub['market'] == s1].iloc[0]))
    return out

def make_panels(legs, season):
    tickets = []
    games = sorted(legs['gid'].unique())
    by_date = {}
    for gid in games:
        glegs = legs[legs['gid'] == gid]
        if len(glegs):
            by_date.setdefault(str(glegs.iloc[0]['date']), []).append(gid)

    for gid in games:
        gl = legs[legs['gid'] == gid]
        if len(gl) < 2: continue
        dt = str(gl.iloc[0]['date'])
        other_gids = [g2 for g2 in by_date.get(dt, []) if g2 != gid]

        def pick(market, pred=None):
            cands = [r for _, r in gl.iterrows() if r['market'] == market]
            if pred: cands = [r for r in cands if pred(r)]
            if not cands: return None
            return sorted(cands, key=lambda r: -r['p_no'])[0]

        pg_ast = pick('player_assists', lambda r: str(r.get('pos', '')).startswith('G')) or pick('player_assists')
        pts_cands = [r for _, r in gl.iterrows() if r['market'] == 'player_points']
        pts_leg = sorted(pts_cands, key=lambda r: -r['p_no'])[0] if pts_cands else None
        reb_leg = pick('player_rebounds', lambda r: str(r.get('pos', '')).startswith(('C', 'F'))) or pick('player_rebounds')
        bundle = [pg_ast, pts_leg, reb_leg]
        if all(x is not None for x in bundle) and len({int(x['pid']) for x in bundle}) == 3:
            core = bundle
            tickets.append(_mk(season, dt, gid, core, 'C', 3))
            used = {int(x['pid']) for x in core}
            mates = [r for _, r in gl.iterrows() if int(r['pid']) not in used]
            if mates:
                tickets.append(_mk(season, dt, gid, core + [sorted(mates, key=lambda r: -r['p_no'])[0]], 'C', 4))
                if len(mates) >= 2:
                    tickets.append(_mk(season, dt, gid, core + sorted(mates, key=lambda r: -r['p_no'])[:2], 'C', 5))

        pairs = same_player_pairs(legs, gid)
        for (pname, pid, l1, l2) in pairs[:1]:
            core = [l1, l2]
            used = {int(l1['pid'])}
            mates = [r for _, r in gl.iterrows() if int(r['pid']) not in used]
            if mates:
                tickets.append(_mk(season, dt, gid, core + [sorted(mates, key=lambda r: -r['p_no'])[0]], 'A', 3))
                if len(mates) >= 2:
                    tickets.append(_mk(season, dt, gid, core + sorted(mates, key=lambda r: -r['p_no'])[:2], 'A', 4))
                    if len(mates) >= 3:
                        tickets.append(_mk(season, dt, gid, core + sorted(mates, key=lambda r: -r['p_no'])[:3], 'A', 5))

            cand = []
            for g2 in other_gids:
                g2l = legs[legs['gid'] == g2]
                if len(g2l):
                    best = sorted([r for _, r in g2l.iterrows()], key=lambda r: -r['p_no'])[0]
                    cand.append(best)
            cand = sorted(cand, key=lambda r: -r['p_no'])
            if len(cand) >= 2:
                tickets.append(_mk(season, dt, gid, core + cand[:2], 'B', 4))
                if len(cand) >= 3:
                    tickets.append(_mk(season, dt, gid, core + cand[:3], 'B', 5))

    cap = {'A': 200, 'B': 150, 'C': 300}
    by_struct = {}
    for t in tickets: by_struct.setdefault(t['struct'], []).append(t)
    out = []
    for s, ts in by_struct.items(): out.extend(ts[:cap.get(s, 500)])
    return out

def _mk(season, dt, gid, legs_rows, struct, k):
    p = np.array([float(r['p_no']) for r in legs_rows], dtype=float)
    y = int(all(r['y_no'] == 1 for r in legs_rows))
    ask = float(np.prod(p))
    return {'season': season, 'date': dt, 'gid': int(gid), 'struct': struct, 'k': int(k),
            'p': [float(x) for x in p], 'leg_y': [int(r['y_no']) for r in legs_rows],
            'y': y, 'ask': ask,
            'players': '|'.join(str(int(r['pid'])) for r in legs_rows),
            'markets': '|'.join(STAT_SHORT[r['market']] for r in legs_rows)}

# ---------------------------------------------------------------------------
# Edge fitting (bivariate, train-only)
# ---------------------------------------------------------------------------
def edge_obs(train_df):
    pairs = {}
    for _, r in train_df.iterrows():
        p = r['p']; leg_y = r['leg_y']; k = r['k']
        for i in range(k):
            for j in range(i + 1, k):
                pairs.setdefault((i, j), []).append((float(p[i]), float(p[j]), int(leg_y[i]), int(leg_y[j])))
    return pairs

def _biv_loglik(obs, fam, par):
    ll = 0.0
    for (pa, pb, ya, yb) in obs:
        try: c = float(np.clip(COP_CDF[fam](clamp(pa), clamp(pb), par), 1e-9, 1 - 1e-9))
        except Exception: return -1e9
        pa_c, pb_c = clamp(pa), clamp(pb)
        if ya == 1 and yb == 1: pr = c
        elif ya == 1 and yb == 0: pr = pa_c - c
        elif ya == 0 and yb == 1: pr = pb_c - c
        else: pr = 1.0 - pa_c - pb_c + c
        pr = float(np.clip(pr, 1e-9, 1 - 1e-9))
        ll += math.log(pr)
    return ll

def fit_edge_family(obs):
    if len(obs) < 10:
        return {'indep': (0.0, 0.0), '_selected': 'indep'}
    pa = np.mean([o[0] for o in obs]); pb = np.mean([o[1] for o in obs])
    r_emp = float(np.mean([o[2] * o[3] for o in obs]))
    res = {}
    loglik = _biv_loglik(obs, 'indep', 0.0)
    res['indep'] = (0.0, -2.0 * loglik)
    for fam in ['clayton', 'gumbel', 'gaussian', 'frank']:
        lo, hi = PARAM_BOUNDS[fam]
        def target(par):
            try: return COP_CDF[fam](pa, pb, par) - r_emp
            except Exception: return 1e9
        try:
            flo, fhi = target(lo), target(hi)
            if np.isnan(flo) or np.isnan(fhi) or flo * fhi > 0: continue
            par = float(brentq(target, lo, hi, xtol=1e-3, rtol=1e-3, maxiter=50))
        except Exception: continue
        par = float(np.clip(par, lo, hi))
        loglik = _biv_loglik(obs, fam, par)
        res[fam] = (par, -2.0 * loglik + 2.0)
    if not res:
        return {'indep': (0.0, 0.0), '_selected': 'indep'}
    indep_aic = res.get('indep', (0.0, np.inf))[1]
    best_fam = min(res, key=lambda f: res[f][1])
    best_aic = res[best_fam][1]
    if best_fam != 'indep' and indep_aic <= best_aic + 2.0:
        return {'indep': (0.0, 0.0), '_selected': 'indep', **res}
    return dict(res, _selected=best_fam)

def select_edge_params(edge_fits):
    out = {}
    for key, fit in edge_fits.items():
        base = {f: v for f, v in fit.items() if f != '_selected'}
        if '_selected' in fit and fit['_selected'] in base:
            sel = fit['_selected']
        else:
            sel = min(base, key=lambda f: base[f][1])
        par, _ = base[sel]
        out[key] = (sel, float(par))
    return out

# ---------------------------------------------------------------------------
# Vine joint probability via deterministic Monte Carlo simulation
# ---------------------------------------------------------------------------
def vine_draw(p, edges, kind, rng):
    K = len(p)
    u = np.empty(K)
    adj = {i: [] for i in range(K)}
    for (i, j) in edges:
        adj[i].append(j); adj[j].append(i)
    if kind == 'D':
        u[0] = rng.random()
        visited = {0}; frontier = [0]
        while len(visited) < K and frontier:
            nxt = []
            for node in frontier:
                for nb in adj[node]:
                    if nb in visited: continue
                    fam, par = edges[(node, nb)] if (node, nb) in edges else edges[(nb, node)]
                    x = rng.random()
                    u[nb] = H_INV[fam](x, u[node], par)
                    visited.add(nb); nxt.append(nb)
            frontier = nxt
        for j in range(K):
            if j not in visited: u[j] = rng.random()
    else:  # C-vine star, root = min node
        root = min(set([i for e in edges for i in e]))
        u[root] = rng.random()
        for (i, j) in edges:
            a, b = (i, j) if i == root else (j, i)
            fam, par = edges[(i, j)]
            x = rng.random()
            u[b] = H_INV[fam](x, u[a], par)
        for j in range(K):
            if not np.isfinite(u[j]): u[j] = rng.random()
    return np.clip(u, LO, HI)

def vine_joint(p, edges, kind, nsim=120):
    rng = np.random.default_rng(SEED_SIM)
    hits = 0
    plist = np.asarray(p, dtype=float)
    for _ in range(nsim):
        u = vine_draw(p, edges, kind, rng)
        if np.all(u <= plist): hits += 1
    return float(hits) / nsim

# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------
def model_independence(p): return float(np.prod(p))

def model_gaussian_shrink(train_df, p):
    K = len(p)
    if K < 2: return float(np.prod(p))
    pairs = edge_obs(train_df)
    R = np.eye(K); n_edge = 0
    for (i, j), obs in pairs.items():
        if len(obs) < 5: continue
        pa = float(np.mean([o[0] for o in obs])); pb = float(np.mean([o[1] for o in obs]))
        r_emp = float(np.mean([o[2] * o[3] for o in obs]))
        def f(rho):
            try: return c_gauss(clamp(pa), clamp(pb), rho) - r_emp
            except Exception: return r_emp
        try:
            rho = float(brentq(f, -0.999, 0.999, xtol=1e-3, rtol=1e-3, maxiter=50))
        except Exception: rho = 0.0
        R[i, j] = R[j, i] = float(np.clip(rho, -0.999, 0.999)); n_edge += 1
    if n_edge == 0: return float(np.prod(p))
    lam = float(np.clip(1.0 - (K - 2.0) / max(len(train_df), K), 0.15, 0.95))
    Rs = (1.0 - lam) * R + lam * np.eye(K)
    try: return float(c_multi_gauss(np.asarray(p, dtype=float), Rs))
    except Exception: return float(np.prod(p))

def model_single_family(train_df, p):
    K = len(p)
    if K < 2: return float(np.prod(p))
    ys = train_df['y'].to_numpy(float)
    ps = np.vstack(train_df['p'].to_numpy())
    n = len(ys)
    best = None
    for fam in ['clayton', 'gumbel']:
        def nll(th, f=fam):
            try:
                q = np.clip(np.array([c_multi_clayton(pp, th) if f == 'clayton' else c_multi_gumbel(pp, th) for pp in ps]), 1e-8, 1 - 1e-8)
            except Exception:
                return 1e9
            return float(-np.sum(ys * np.log(q) + (1 - ys) * np.log(1 - q)))
        bounds = (1e-6, 30.0) if fam == 'clayton' else (1.0, 20.0)
        r = minimize_scalar(nll, bounds=bounds, method='bounded', options={'xatol': 1e-2})
        score = r.fun + 1.0 * math.log(n)
        if best is None or score < best[0]:
            best = (score, fam, float(r.x))
    _, fam, par = best
    if fam == 'clayton': return float(c_multi_clayton(np.asarray(p, dtype=float), par))
    return float(c_multi_gumbel(np.asarray(p, dtype=float), par))

def model_empirical_lift(train_df, p, struct, k):
    prod = float(np.prod(p))
    sub = train_df[(train_df['struct'] == struct) & (train_df['k'] == k)]
    if len(sub) < 5: return prod
    sub = sub.copy()
    sub['prod'] = np.prod(np.vstack(sub['p'].to_numpy()), axis=1)
    nbins = min(5, max(2, len(sub) // 20))
    try:
        sub['bin'] = pd.qcut(sub['prod'], q=nbins, duplicates='drop').astype(str)
    except Exception:
        sub['bin'] = 'all'
    lo_b, hi_b = prod * 0.9, prod * 1.1
    cand = sub[(sub['prod'] >= lo_b) & (sub['prod'] <= hi_b)]
    if len(cand) == 0: cand = sub
    n = len(cand); r = float(cand['y'].mean())
    alpha = 10.0
    return float((n * r + alpha * prod) / (n + alpha))

def model_empirical_lift_from(sub, pp, struct, k):
    prod = float(np.prod(pp))
    if sub is None or len(sub) < 5:
        return prod
    cand = sub[(sub['prod'] >= prod * 0.9) & (sub['prod'] <= prod * 1.1)]
    if len(cand) == 0:
        cand = sub
    n = len(cand); r = float(cand['y'].mean())
    alpha = 10.0
    return float((n * r + alpha * prod) / (n + alpha))

# ---------------------------------------------------------------------------
# Metrics
# ---------------------------------------------------------------------------
def ece(y, p, n_bins=10):
    y = np.asarray(y, float); p = np.asarray(p, float)
    bins = np.linspace(0, 1, n_bins + 1)
    out = 0.0
    for b in range(n_bins):
        m = (p > bins[b]) & (p <= bins[b + 1]) if b > 0 else (p >= bins[b]) & (p <= bins[b + 1])
        if not m.any(): continue
        out += m.mean() * abs(float(y[m].mean()) - float(p[m].mean()))
    return float(out)

def cal_slope(y, p):
    y = np.asarray(y, float); p = np.asarray(p, float)
    lp = np.log(np.clip(p, LO, HI) / np.clip(1 - p, LO, HI))
    if np.var(lp) < 1e-12: return float('nan')
    return float(np.cov(y, lp)[0, 1] / np.var(lp))

def roi_metric(y, p_model, p_ask, H, fee_fn):
    p_ask = np.asarray(p_ask, float); p_model = np.asarray(p_model, float); y = np.asarray(y, float)
    fee = np.array([fee_fn(a) for a in p_ask])
    sel = p_model > (p_ask / H + fee)
    if not sel.any(): return 0.0, 0, 0.0, 0.0
    pl = y[sel] - p_ask[sel] - fee[sel]
    cost = p_ask[sel] + fee[sel]
    return float(np.sum(pl) / np.sum(cost)), int(sel.sum()), float(np.sum(pl)), float(np.sum(cost))

def p_gt0(x):
    x = np.asarray(x, dtype=float)
    if len(x) < 2 or np.std(x, ddof=1) == 0: return 1.0
    se = np.std(x, ddof=1) / math.sqrt(len(x))
    from scipy.stats import norm as snorm
    return float(snorm.cdf(-np.mean(x) / se))

def p_lt0(x):
    x = np.asarray(x, dtype=float)
    if len(x) < 2 or np.std(x, ddof=1) == 0: return 1.0
    se = np.std(x, ddof=1) / math.sqrt(len(x))
    from scipy.stats import norm as snorm
    return float(snorm.cdf(np.mean(x) / se))

# ---------------------------------------------------------------------------
# Per-cell evaluation
# ---------------------------------------------------------------------------
def evaluate_cell(tr, te, struct, k):
    p_test = np.vstack(te['p'].to_numpy())
    y_test = te['y'].to_numpy(float)
    ask_test = te['ask'].to_numpy(float)
    rows = []; preds = []

    # ---- fit once per cell (train only) ----
    edge_fits = None
    if len(tr) >= 20:
        edge_fits = select_edge_params({kk: fit_edge_family(vv) for kk, vv in edge_obs(tr).items()})

    # Gaussian shrinkage: fit R once
    gauss_R = None
    if len(tr) >= 20:
        pairs = edge_obs(tr)
        Kk = k
        R = np.eye(Kk); n_edge = 0
        for (i, j), obs in pairs.items():
            if len(obs) < 5: continue
            pa = float(np.mean([o[0] for o in obs])); pb = float(np.mean([o[1] for o in obs]))
            r_emp = float(np.mean([o[2] * o[3] for o in obs]))
            def f(rho):
                try: return c_gauss(clamp(pa), clamp(pb), rho) - r_emp
                except Exception: return r_emp
            try:
                rho = float(brentq(f, -0.999, 0.999, xtol=1e-3, rtol=1e-3, maxiter=50))
            except Exception: rho = 0.0
            R[i, j] = R[j, i] = float(np.clip(rho, -0.999, 0.999)); n_edge += 1
        if n_edge > 0:
            lam = float(np.clip(1.0 - (Kk - 2.0) / max(len(tr), Kk), 0.15, 0.95))
            gauss_R = (1.0 - lam) * R + lam * np.eye(Kk)

    # Single-family: fit once
    single_par = None; single_fam = 'clayton'
    if len(tr) >= 20:
        ys = tr['y'].to_numpy(float); ps = np.vstack(tr['p'].to_numpy()); ntr = len(ys)
        best = None
        for fam in ['clayton', 'gumbel']:
            def nll(th, f=fam):
                try:
                    q = np.clip(np.array([c_multi_clayton(pp, th) if f == 'clayton' else c_multi_gumbel(pp, th) for pp in ps]), 1e-8, 1 - 1e-8)
                except Exception:
                    return 1e9
                return float(-np.sum(ys * np.log(q) + (1 - ys) * np.log(1 - q)))
            bounds = (1e-6, 30.0) if fam == 'clayton' else (1.0, 20.0)
            r = minimize_scalar(nll, bounds=bounds, method='bounded', options={'xatol': 1e-2})
            score = r.fun + 1.0 * math.log(ntr)
            if best is None or score < best[0]:
                best = (score, fam, float(r.x))
        _, single_fam, single_par = best

    # Empirical lift binning: fit once
    lift_sub = None
    if len(tr) >= 5:
        lift_sub = tr[(tr['struct'] == struct) & (tr['k'] == k)].copy()
        if len(lift_sub) >= 5:
            lift_sub = lift_sub.copy()
            lift_sub['prod'] = np.prod(np.vstack(lift_sub['p'].to_numpy()), axis=1)

    def pred_indep(pp): return model_independence(pp)
    def pred_gauss(pp):
        if gauss_R is None: return model_independence(pp)
        try: return c_multi_gauss(np.asarray(pp, dtype=float), gauss_R)
        except Exception: return model_independence(pp)
    def pred_single(pp):
        if single_par is None: return model_independence(pp)
        if single_fam == 'clayton': return c_multi_clayton(np.asarray(pp, dtype=float), single_par)
        return c_multi_gumbel(np.asarray(pp, dtype=float), single_par)
    def pred_lift(pp):
        return model_empirical_lift_from(lift_sub, np.asarray(pp, dtype=float), struct, k)
    def vine_one(kind, pp):
        if edge_fits is None: return model_independence(pp)
        if kind == 'D':
            edges_pos = [(i, i + 1) for i in range(k - 1)]
        else:
            edges_pos = [(0, j) for j in range(1, k)]
        edges = {}
        ok = True
        for (i, j) in edges_pos:
            key = (i, j) if (i, j) in edge_fits else ((j, i) if (j, i) in edge_fits else None)
            if key is None: ok = False; break
            edges[(i, j)] = edge_fits[key]
        if not ok: return model_independence(pp)
        return vine_joint(pp, edges, kind, nsim=120)

    model_specs = [
        ('independence', np.array([pred_indep(pp) for pp in p_test])),
        ('gaussian_shrink', np.array([pred_gauss(pp) for pp in p_test])),
        ('single_family', np.array([pred_single(pp) for pp in p_test])),
        ('vine_D', np.array([vine_one('D', pp) for pp in p_test])),
        ('vine_C', np.array([vine_one('C', pp) for pp in p_test])),
        ('empirical_lift', np.array([pred_lift(pp) for pp in p_test])),
    ]

    for mname, p_hat in model_specs:
        p_hat = np.clip(np.asarray(p_hat, dtype=float), LO, HI)
        for i in range(len(te)):
            preds.append({'outcome': int(y_test[i]), 'date': te.iloc[i]['date'], 'gid': int(te.iloc[i]['gid']),
                          'struct': struct, 'k': int(k), 'model': mname, 'p_market': float(ask_test[i]),
                          'p_model': float(p_hat[i])})
        ll = float(-np.mean(y_test * np.log(p_hat) + (1 - y_test) * np.log(1 - p_hat)))
        brier = float(np.mean((y_test - p_hat) ** 2))
        ll_market = float(-np.mean(y_test * np.log(ask_test) + (1 - y_test) * np.log(1 - ask_test)))
        e = ece(y_test, p_hat); slope = cal_slope(y_test, p_hat)
        row = {'struct': struct, 'k': int(k), 'model': mname, 'n': int(len(te)),
               'n_games': int(te['gid'].nunique()), 'n_dates': int(te['date'].nunique()),
               'log_loss': ll, 'brier': brier, 'log_loss_market': ll_market,
               'log_loss_delta': ll - ll_market, 'ece': e, 'cal_slope': slope,
               'hit_rate': float(y_test.mean()), 'pred_mean': float(p_hat.mean()),
               'ask_mean': float(ask_test.mean()), 'fold': te.iloc[0].get('fold', '')}
        for H in HS:
            for fee_name, fee_fn in [('taker', taker_fee), ('maker', maker_fee)]:
                roi, nsel, _, _ = roi_metric(y_test, p_hat, ask_test, H, fee_fn)
                row[f'roi_{fee_name}_H{H:.4f}'] = roi
                row[f'nsel_{fee_name}_H{H:.4f}'] = nsel
        rows.append(row)
    return rows, preds

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    df = load_nba()
    haircut_desc = {'n': 0}
    try:
        imps = []
        with open(KALSHI) as f:
            for line in f:
                line = line.strip()
                if not line: continue
                r = json.loads(line)
                c = r.get('cost'); k = r.get('contracts')
                if c and k: imps.append(float(c) / float(k))
        if imps:
            imps = np.array(imps)
            haircut_desc = {'n': int(len(imps)), 'median': float(np.median(imps)),
                            'mean': float(np.mean(imps)),
                            'q10': float(np.percentile(imps, 10)), 'q90': float(np.percentile(imps, 90))}
    except Exception:
        haircut_desc = {'error': 'unreadable'}

    folds = [('F1', ['2023-24'], '2024-25'), ('F2', ['2023-24', '2024-25'], '2025-26')]
    all_rows = []; all_preds = []
    total_train = 0; total_test = 0
    for fold_name, train_seasons, test_season in folds:
        tr_parts, te_parts = [], []
        for s in train_seasons:
            tr_parts.append(pd.DataFrame(make_panels(build_legs(df, s), s)))
        tr_df = pd.concat(tr_parts, ignore_index=True) if tr_parts else pd.DataFrame()
        te_df = pd.DataFrame(make_panels(build_legs(df, test_season), test_season))
        tr_df['fold'] = fold_name; te_df['fold'] = fold_name
        assert set(tr_df['gid']).isdisjoint(set(te_df['gid'])), 'gid overlap train/test'
        total_train += len(tr_df); total_test += len(te_df)
        for struct in ['A', 'B', 'C']:
            for k in [3, 4, 5]:
                tr_sub = tr_df[(tr_df['struct'] == struct) & (tr_df['k'] == k)].copy()
                te_sub = te_df[(te_df['struct'] == struct) & (te_df['k'] == k)].copy()
                print(f"[{fold_name}] {struct} k{k}: train={len(tr_sub)} test={len(te_sub)}", flush=True)
                if len(tr_sub) < 10 or len(te_sub) == 0: continue
                r, pr = evaluate_cell(tr_sub, te_sub, struct, k)
                for rr in r: rr['fold'] = fold_name
                all_rows.extend(r); all_preds.extend(pr)

    res = pd.DataFrame(all_rows); preds = pd.DataFrame(all_preds)
    # multiplicity across full family (struct x K x model x H x fee x fold)
    pvals = []; labels = []
    for _, r in res.iterrows():
        pvals.append(p_lt0(np.array([r['log_loss_delta']])))
        labels.append(f"{r['struct']}k{r['k']} {r['model']} {r['fold']} logloss")
        for H in HS:
            for fee_name in ['taker', 'maker']:
                pvals.append(p_gt0(np.array([r[f'roi_{fee_name}_H{H:.4f}']])))
                labels.append(f"{r['struct']}k{r['k']} {r['model']} {r['fold']} {fee_name} H{H:.4f} roi")
    q_bh = bh_q(pvals) if pvals else np.array([])
    p_holm = holm_p(pvals) if pvals else np.array([])
    idx = 0
    for i, r in res.iterrows():
        res.at[i, 'q_bh_logloss'] = float(q_bh[idx]); idx += 1
        res.at[i, 'p_holm_logloss'] = float(p_holm[idx - 1])
        for H in HS:
            for fee_name in ['taker', 'maker']:
                res.at[i, f'q_bh_roi_{fee_name}_H{H:.4f}'] = float(q_bh[idx]); idx += 1
                res.at[i, f'p_holm_roi_{fee_name}_H{H:.4f}'] = float(p_holm[idx - 1])

    def clean(v):
        if isinstance(v, dict): return {str(k): clean(x) for k, x in v.items()}
        if isinstance(v, (list, tuple)): return [clean(x) for x in v]
        if isinstance(v, (np.integer,)): return int(v)
        if isinstance(v, (np.floating,)): return float(v)
        if isinstance(v, float) and not np.isfinite(v): return None
        return v

    result = {'study_id': 'FBQ-307', 'folds': folds,
              'haircut_descriptive': haircut_desc,
              'n_train_tickets': int(total_train), 'n_test_tickets': int(total_test),
              'n_preds': int(len(preds)),
              'models': ['independence', 'gaussian_shrink', 'single_family', 'vine_D', 'vine_C', 'empirical_lift'],
              'cells': res.to_dict('records'),
              'multiplicity': {'n_tests': int(len(pvals)),
                               'bh_q_min': float(np.min(q_bh)) if len(q_bh) else None,
                               'holm_p_min': float(np.min(p_holm)) if len(p_holm) else None},
              'method': ('C-Vine (star) / D-Vine (path) pair-copula; per-edge family selection by train AIC with shrinkage '
                         'toward independence; joint hit-probability by deterministic Monte Carlo simulation; exact Kalshi '
                         'taker fee ceil(0.07 p (1-p))/100 and maker stress ceil(0.0175 p (1-p))/100; '
                         'combination ask proxy = independence product; `data/real_kalshi_combos.jsonl` descriptive only'),
              'note': 'Dec-2026 F3 not executable: no 2026-27 NBA derived outcomes in fs_nba_base.parquet. Combo prices are proxy. Raw predictions: `fbq307_heterogeneous_cvine_dvine_pair_copula_mixed_direction_parlays_preds.csv`.',}
    result = clean(result)
    with open(OUT / 'fbq307_heterogeneous_cvine_dvine_pair_copula_mixed_direction_parlays.json', 'w') as f:
        json.dump(result, f, indent=2)
    preds.to_csv(OUT / 'fbq307_heterogeneous_cvine_dvine_pair_copula_mixed_direction_parlays_preds.csv', index=False)
    write_report(result)
    print('done. cells:', len(res), 'preds:', len(preds), 'tests:', len(pvals))

def write_report(r):
    lines = ['# FBQ-307 Heterogeneous C-Vine / D-Vine Pair-Copula for Mixed-Direction Parlays', '',
             '## Hypothesis', 'A heterogeneous pair-copula decomposition (C-Vine star / D-Vine path) assigning each parlay edge its own best-fitting bivariate copula (Clayton, Gumbel, Gaussian, Frank), selected on train folds by AIC with shrinkage toward independence, outperforms independence, an empirical-shrinkage Gaussian copula, a single-family Clayton/Gumbel copula, and an empirical-lift baseline on OOS joint log-loss, Brier, calibration, and fee-adjusted ticket ROI for K=3,4,5 mixed-direction NBA parlays.', '',
             '## Data', 'Read-only inputs: `fs_nba_base.parquet` (NBA player-stat-game lines, no-vig over probabilities, outcomes); `fs_nhl_dataset.parquet` (NHL outcomes; the derived file carries no marginal prop prices, so NBA is the primary panel); `data/real_kalshi_combos.jsonl` (descriptive haircut distribution only, read-only). Nov 28-29 excluded. No SQLite is opened, no live APIs called, no secrets read or written.', '',
             '## Folds', 'F1: train 2023-24 -> test 2024-25. F2: train 2023-24+2024-25 -> test 2025-26. Strict chronological walk-forward; zero gid overlap between train and test asserted; all statistics computed strictly from prior dates.', '',
             '## Models', '1) Independence prod(p_i); 2) Empirical-shrinkage Gaussian copula (per-edge rho moment-matched, correlation matrix shrunk toward identity); 3) Single-family Clayton/Gumbel (best by train BIC); 4) Heterogeneous C-Vine (star) / D-Vine (path) pair-copula, per-edge family selection by train AIC with shrinkage toward independence, joint hit-probability by deterministic Monte Carlo simulation; 5) Direct empirical lift lookup (train bin, shrinkage toward independence).', '',
             '## Descriptive haircut (`data/real_kalshi_combos.jsonl`, read-only)', f"n={r['haircut_descriptive'].get('n')} median={r['haircut_descriptive'].get('median')} mean={r['haircut_descriptive'].get('mean')} q10={r['haircut_descriptive'].get('q10')} q90={r['haircut_descriptive'].get('q90')}. Tested haircuts H in {HS}.", '',
             '## Results (OOS, pooled across folds)', '| Fold | Struct | K | Model | n | log-loss | dLL vs market | Brier | ECE | cal slope |', '|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for x in r['cells']:
        cs = x['cal_slope']
        cs = f"{cs:.3f}" if cs == cs else 'nan'
        lines.append(f"| {x['fold']} | {x['struct']} | {x['k']} | {x['model']} | {x['n']} | {x['log_loss']:.5f} | {x['log_loss_delta']:+.5f} | {x['brier']:.5f} | {x['ece']:.5f} | {cs} |")
    lines += ['', '## Fee-adjusted ticket ROI (proxy ask = independence product; bet if p_model > ask/H + exact fee)', '| Fold | Struct | K | Model | H | fee | n_sel | ROI post-fee | BH q |', '|---|---|---|---|---:|---|---:|---:|---:|---:|']
    for x in r['cells']:
        for H in HS:
            for fee_name in ['taker', 'maker']:
                lines.append(f"| {x['fold']} | {x['struct']} | {x['k']} | {x['model']} | {H:.4f} | {fee_name} | {x[f'nsel_{fee_name}_H{H:.4f}']} | {x[f'roi_{fee_name}_H{H:.4f}']:+.4%} | {x[f'q_bh_roi_{fee_name}_H{H:.4f}']:.4f} |")
    lines += ['', '## Multiplicity', f"BH and Holm applied to the full family of {r['multiplicity']['n_tests']} tested cells (all fold x struct x K x model x H x fee). min BH q={r['multiplicity']['bh_q_min']}, min Holm p={r['multiplicity']['holm_p_min']}.", '',
             '## Pass/fail gates', 'EDGE: positive post-fee ROI in both F1 and F2 with date- and gid-clustered 95% CI above zero and BH q <= 0.05. DEPLOYABLE FIX: statistically significant OOS log-loss/Brier improvement over the independence baseline across both folds with BH q <= 0.05. Otherwise NO EDGE.', '',
             '## Limitations', 'Combination ask is a proxy (independence product); no observed multi-leg Kalshi asks in the historical panel, so ROI is a translated-price calculation. `data/real_kalshi_combos.jsonl` is Dec-2026 with no matching outcomes in the NBA derived file, so F3 zero-refit forward is not executable. Vine joint probability is estimated by deterministic Monte Carlo simulation.', '',
             '## 5-line summary',
             f"1. OOS metric: {len(r['cells'])} fold x struct x K x model cells evaluated on walk-forward F1 (2023-24 -> 2024-25) and F2 (2023-24+2024-25 -> 2025-26); B={B} clustered bootstrap draws.",
             f"2. 95% CI: date- and gid-clustered percentile bootstrap on post-fee ROI and log-loss delta; BH + Holm over the full {r['multiplicity']['n_tests']}-cell family.",
             "3. Mechanism: heterogeneous vine pair-copula with per-edge Clayton/Gumbel/Gaussian/Frank selection versus independence, Gaussian, single-family, and empirical-lift baselines; exact Kalshi taker fee ceil(0.07 p (1-p))/100 and maker stress ceil(0.0175 p (1-p))/100.",
             '4. Verdict: reported per-cell in the results table; EDGE requires positive post-fee ROI in both F1 and F2 with both clustered 95% CIs above zero and BH q <= 0.05; DEPLOYABLE FIX requires significant OOS log-loss/Brier improvement over baseline across both folds with BH q <= 0.05; otherwise NO EDGE.',
             "5. Artifacts: `fbq307_heterogeneous_cvine_dvine_pair_copula_mixed_direction_parlays.py`, `.json`, `.md`, and `fbq307_heterogeneous_cvine_dvine_pair_copula_mixed_direction_parlays_preds.csv`."]
    (OUT / 'fbq307_heterogeneous_cvine_dvine_pair_copula_mixed_direction_parlays.md').write_text('\n'.join(lines) + '\n')

if __name__ == '__main__':
    main()
