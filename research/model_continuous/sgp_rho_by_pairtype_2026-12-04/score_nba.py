"""IDEA-237 NBA scoring. Follows PREREG.md (commit 2871b6465). Paper only."""
import json, sys, math, itertools
import numpy as np, pandas as pd
from scipy.stats import norm, nbinom
from scipy.special import expit, logit, gammaln
sys.path.insert(0, '/workspace/master-betting')
from engine.sim import nearest_psd

OUT = '/workspace/master-betting/research/model_continuous/sgp_rho_by_pairtype_2026-12-04/'
SEED = 20261203; B = 2000; NT = 16
STATS = ['pts', 'reb', 'ast', 'tpm']
TYPES = ['SP', 'TM-S', 'TM-D', 'OP-S', 'OP-D']
RGRID = [2, 3, 4, 6, 8, 12, 20, 40, 80]

def build_legs(minfilt):
    d = pd.read_pickle('/workspace/master-betting/data/nba_factors/player_features.pkl')
    d = d[(d.season <= 2025) & (d['min'] > 0)].copy()
    d = d.sort_values(['pid', 'date', 'gid']).reset_index(drop=True)
    # running league rate strictly before date
    day = d.groupby('date')[STATS + ['min']].sum().sort_index()
    cs = day.cumsum().shift(1)
    lg = {s: (cs[s] / cs['min']) for s in STATS}
    g = d.groupby('pid')
    d['nprior'] = g.cumcount()
    pm = g['min'].transform(lambda x: x.shift(1).rolling(25, min_periods=1).sum())
    for s in STATS:
        ps = g[s].transform(lambda x: x.shift(1).rolling(25, min_periods=1).sum())
        lr = d['date'].map(lg[s]).fillna(method=None) if False else d['date'].map(lg[s])
        d['mu_' + s] = d['min_ewm10'] * ((ps.fillna(0) + 150 * lr) / (pm.fillna(0) + 150))
    d = d[(d.nprior >= 5) & d.min_ewm10.notna() & (d.min_ewm10 >= minfilt)].copy()
    d['fold'] = np.where(d.season <= 2024, 'TRAIN', 'TEST')
    return d

def nb_sf_ge(k, mu, r):  # P(X>=k)
    return nbinom.sf(k - 1, r, r / (r + mu))

def nb_ll(x, mu, r):
    return (gammaln(x + r) - gammaln(r) - gammaln(x + 1) + r * np.log(r / (r + mu)) + x * np.log(mu / (r + mu))).sum()

def make_legs(d):
    rs = {}
    tr = d[d.fold == 'TRAIN']
    for s in STATS:
        mu = tr['mu_' + s].clip(lower=1e-3).values; x = tr[s].values
        rs[s] = max(RGRID, key=lambda r: nb_ll(x, mu, r))
    rows = []
    for s in STATS:
        mu = d['mu_' + s].clip(lower=1e-3).values; r = rs[s]
        ks = np.arange(1, 61)
        P = nb_sf_ge(ks[None, :], mu[:, None], r)       # n x 60
        j = np.abs(P - 0.80).argmin(1); k = ks[j]; Pk = P[np.arange(len(mu)), j]
        keep = (Pk >= 0.74) & (Pk <= 0.86)
        t = d.loc[keep, ['gid', 'pid', 'team', 'opp', 'fold', 'date']].copy()
        t['stat'] = s; t['k'] = k[keep]; t['P'] = Pk[keep]; t['y'] = (d.loc[keep, s].values >= k[keep]).astype(int)
        rows.append(t)
    L = pd.concat(rows, ignore_index=True)
    return L, rs

def solve_delta(P, y):
    target = y.mean(); lo, hi = -3, 3
    for _ in range(60):
        m = (lo + hi) / 2
        if expit(logit(P) + m).mean() < target: lo = m
        else: hi = m
    return (lo + hi) / 2

def apply_delta(L, delta):
    L['p'] = expit(logit(L['P'].values) + L['stat'].map(delta).values)
    L['z'] = norm.ppf(L['p'].values)
    return L

# ---- Hermite / Mehler series --------------------------------------------
def hermite_He(x, n):  # He_0..He_{n-1}
    H = [np.ones_like(x), x]
    for m in range(1, n):
        H.append(x * H[m] - m * H[m - 1])
    return H[:n]

def pair_type(a, b):
    if a['pid'] == b['pid']: return 'SP'
    if a['team'] == b['team']: return 'TM-S' if a['stat'] == b['stat'] else 'TM-D'
    return 'OP-S' if a['stat'] == b['stat'] else 'OP-D'

def game_stats(L):
    """per game, per (type,statpair): vector [O, C1..C16, pearson_num, pearson_den, npairs]"""
    out = {}
    gids = []
    for gid, g in L.groupby('gid', sort=True):
        n = len(g)
        if n < 2: continue
        pid = g.pid.values; team = g.team.values; st = g.stat.values
        z = g.z.values; p = g.p.values; y = g.y.values
        i, j = np.triu_indices(n, 1)
        same_p = pid[i] == pid[j]; same_t = team[i] == team[j]; same_s = st[i] == st[j]
        typ = np.where(same_p, 'SP', np.where(same_t, np.where(same_s, 'TM-S', 'TM-D'), np.where(same_s, 'OP-S', 'OP-D')))
        sp = np.array([a + '|' + b if a <= b else b + '|' + a for a, b in zip(st[i], st[j])])
        a, b = z[i], z[j]
        H = hermite_He_cache(a, b)
        O = y[i] * y[j] - norm.cdf(a) * norm.cdf(b)
        ph = norm.pdf(a) * norm.pdf(b)
        Cn = np.stack([ph * H[m] / math.factorial(m + 1) for m in range(NT)], 1)  # coefficient of rho^(m+1)
        rn = (y[i] - p[i]) * (y[j] - p[j]); rd = np.sqrt(p[i] * (1 - p[i]) * p[j] * (1 - p[j]))
        for t in set(typ):
            for s in set(sp[typ == t]):
                m = (typ == t) & (sp == s)
                v = np.concatenate([[O[m].sum()], Cn[m].sum(0), [rn[m].sum(), rd[m].sum(), m.sum()]])
                out.setdefault((t, s), {})[gid] = v
        gids.append(gid)
    return out, gids

def hermite_He_cache(a, b):
    Ha = hermite_He(a, NT); Hb = hermite_He(b, NT)
    return [Ha[m] * Hb[m] for m in range(NT)]

RG = np.arange(-0.6, 0.9001, 0.001)
POW = np.stack([RG ** (m + 1) for m in range(NT)], 0)  # NT x R

def solve_rho(Ov, Cv):
    """Ov: (b,), Cv: (b,NT) -> rho per row by first zero of O - sum rho^n C_n."""
    F = Ov[:, None] - Cv @ POW   # b x R ; decreasing in rho
    idx = (F <= 0).argmax(1)
    ok = (F <= 0).any(1) & (idx > 0)
    idx = np.clip(idx, 1, len(RG) - 1)
    r = np.arange(len(Ov))
    f0 = F[r, idx - 1]; f1 = F[r, idx]
    t = f0 / np.where(f0 - f1 == 0, 1, f0 - f1)
    rho = RG[idx - 1] + t * 0.001
    rho = np.where(ok, rho, np.nan)
    return rho

def cell_matrix(stats, gids, cells):
    """sum vectors per game for union of given (type,statpair) cells -> (ngames, NT+4)"""
    M = np.zeros((len(gids), NT + 4)); ix = {g: i for i, g in enumerate(gids)}
    for c in cells:
        for g, v in stats.get(c, {}).items():
            M[ix[g]] += np.concatenate([v[:NT + 1], v[NT + 1:]])
    return M

def _one(Ov, Cv, bt_Ov, bt_Cv):
    pt = solve_rho(np.array([Ov]), Cv[None, :])[0]
    bt = solve_rho(bt_Ov, bt_Cv)
    return float(pt), [float(np.nanpercentile(bt, 2.5)), float(np.nanpercentile(bt, 97.5))], \
        float(max(1 / (B + 1), 2 * min((bt <= 0).mean(), (bt >= 0).mean()))), bt

def estimate(M, W):
    """RC (residual-centred, primary after deviation D1) and LIT (literal PREREG) tetrachoric + Pearson."""
    tot = M.sum(0); S_ = W @ M
    rc = _one(tot[NT + 1], tot[1:NT + 1], S_[:, NT + 1], S_[:, 1:NT + 1])
    lit = _one(tot[0], tot[1:NT + 1], S_[:, 0], S_[:, 1:NT + 1])
    pe = tot[NT + 1] / tot[NT + 2] if tot[NT + 2] > 0 else np.nan
    bp = S_[:, NT + 1] / np.where(S_[:, NT + 2] > 0, S_[:, NT + 2], np.nan)
    return dict(rho=rc[0], rho_ci=rc[1], p_two=rc[2], rho_lit=lit[0], rho_lit_ci=lit[1], p_two_lit=lit[2],
                pearson=float(pe), npairs=int(tot[NT + 3]),
                pearson_ci=[float(np.nanpercentile(bp, 2.5)), float(np.nanpercentile(bp, 97.5))], boot=rc[3])

def holm(ps):
    o = np.argsort(ps); m = len(ps); adj = np.empty(m); run = 0
    for r, i in enumerate(o):
        run = max(run, (m - r) * ps[i]); adj[i] = min(1, run)
    return adj

def rho_tables(L_tr, L_te, rng, label):
    res = {}
    stats = {}
    Ws = {}
    for nm, L in (('TRAIN', L_tr), ('TEST', L_te)):
        st, gids = game_stats(L); stats[nm] = (st, gids)
        ng = len(gids)
        Ws[nm] = rng.multinomial(ng, np.ones(ng) / ng, size=B).astype(float)
    for nm in ('TRAIN', 'TEST'):
        st, gids = stats[nm]; W = Ws[nm]; res[nm] = {}
        for t in TYPES:
            cells = [c for c in st if c[0] == t]
            res[nm][t] = estimate(cell_matrix(st, gids, cells), W)
        res[nm]['_detail'] = {}
        for c in sorted(st):
            e = estimate(cell_matrix(st, gids, [c]), W)
            if e['npairs'] >= 300:
                res[nm]['_detail'][c[0] + ' ' + c[1]] = e
    return res, stats, Ws

def mvn_allhit(R, z, Zs):
    k = len(z)
    L = np.linalg.cholesky(R + 1e-9 * np.eye(k))
    X = Zs[:, :k] @ L.T
    return float((X < z[None, :]).all(1).mean())

def settype(R_by, typ):
    return R_by[typ]

def sets_score(Lte, rho_typed, shipped, rng_seedbase, rho_lit=None, nsim=40000, ks=(2, 3, 5, 10), S=4, excl_sp=False):
    out = {}
    Zs = np.random.default_rng(SEED + 7).standard_normal((nsim, max(ks)))
    games = {g: x.reset_index(drop=True) for g, x in Lte.groupby('gid')}
    for k in ks:
        rng = np.random.default_rng(SEED + k)
        rows = []
        for gid in sorted(games):
            g = games[gid]
            if len(g) < k: continue
            for s in range(S):
                idx = rng.choice(len(g), k, replace=False)
                sub = g.iloc[idx]
                pid = sub.pid.values; team = sub.team.values; st = sub.stat.values
                if excl_sp and len(set(pid)) < k: continue
                R = {m: np.eye(k) for m in ('typed', 'flat', 'shipped', 'typedlit')}
                for a in range(k):
                    for b in range(a):
                        t = pair_type(dict(pid=pid[a], team=team[a], stat=st[a]), dict(pid=pid[b], team=team[b], stat=st[b]))
                        R['typed'][a, b] = R['typed'][b, a] = rho_typed[t]
                        R['shipped'][a, b] = R['shipped'][b, a] = shipped[t]
                        R['typedlit'][a, b] = R['typedlit'][b, a] = (rho_lit or rho_typed)[t]
                        R['flat'][a, b] = R['flat'][b, a] = 0.12
                z = sub.z.values; p = sub.p.values; y = int(sub.y.values.all())
                r = dict(gid=gid, y=y, indep=float(np.prod(p)))
                for m in ('typed', 'flat', 'shipped', 'typedlit'):
                    r[m] = mvn_allhit(nearest_psd(R[m]), z, Zs)
                rows.append(r)
        out[k] = pd.DataFrame(rows)
    return out

def ls(y, p):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return y * np.log(p) + (1 - y) * np.log(1 - p)

def set_summaries(sets, gidsW, Wte):
    """clustered stats using test game weights (B x ngames over ALL test games with legs>=2)"""
    gids, W = gidsW
    ix = {g: i for i, g in enumerate(gids)}
    res = {}
    for k, df in sets.items():
        if len(df) == 0:
            res[k] = dict(n_sets=0); continue
        gi = df.gid.map(ix).values
        ngam = len(gids)
        info = {}
        sc = {m: ls(df.y.values, df[m].values) for m in ('indep', 'typed', 'flat', 'shipped', 'typedlit')}
        def clustered(vec_num, vec_den):
            num = np.bincount(gi, vec_num, ngam); den = np.bincount(gi, vec_den, ngam)
            return num, den
        # difference of mean log score: ratio estimator over sets
        for name, d in (('typed-flat', sc['typed'] - sc['flat']), ('typed-indep', sc['typed'] - sc['indep']),
                        ('flat-indep', sc['flat'] - sc['indep']), ('shipped-flat', sc['shipped'] - sc['flat']), ('typedlit-flat', sc['typedlit'] - sc['flat'])):
            num, den = clustered(d, np.ones(len(d)))
            pt = d.mean(); bt = (W @ num) / (W @ den)
            info['dls ' + name] = dict(est=float(pt), ci=[float(np.percentile(bt, 2.5)), float(np.percentile(bt, 97.5))],
                                         p_two=float(max(1 / (B + 1), 2 * min((bt <= 0).mean(), (bt >= 0).mean()))))
        for m in ('indep', 'flat', 'typed', 'shipped', 'typedlit'):
            num, _ = clustered(df.y.values, np.ones(len(df))); num2, _ = clustered(df[m].values, np.ones(len(df)))
            bt = (W @ num) / (W @ num2)
            info['obs/pred ' + m] = dict(est=float(df.y.sum() / df[m].sum()), ci=[float(np.percentile(bt, 2.5)), float(np.percentile(bt, 97.5))])
            info['meanpred ' + m] = float(df[m].mean())
        info['obs_allhit'] = float(df.y.mean()); info['n_sets'] = int(len(df)); info['n_games'] = int(df.gid.nunique())
        info['mean_ls'] = {m: float(sc[m].mean()) for m in sc}
        res[k] = info
    return res

def run(minfilt, tag, do_sets=True):
    rng = np.random.default_rng(SEED)
    d = build_legs(minfilt)
    L, rs = make_legs(d)
    # TRAIN delta (prediction) and fold deltas (estimation)
    delta_tr = {s: solve_delta(L[(L.fold == 'TRAIN') & (L.stat == s)].P.values, L[(L.fold == 'TRAIN') & (L.stat == s)].y.values) for s in STATS}
    delta_te = {s: solve_delta(L[(L.fold == 'TEST') & (L.stat == s)].P.values, L[(L.fold == 'TEST') & (L.stat == s)].y.values) for s in STATS}
    Ltr = apply_delta(L[L.fold == 'TRAIN'].copy(), delta_tr)
    Lte_est = apply_delta(L[L.fold == 'TEST'].copy(), delta_te)
    Lte_pred = apply_delta(L[L.fold == 'TEST'].copy(), delta_tr)
    meta = dict(minfilt=minfilt, r=rs, delta_train=delta_tr, delta_test=delta_te,
                legs={f: int((L.fold == f).sum()) for f in ('TRAIN', 'TEST')},
                games={f: int(L[L.fold == f].gid.nunique()) for f in ('TRAIN', 'TEST')},
                hit={f'{f} {s}': dict(n=int(((L.fold == f) & (L.stat == s)).sum()), hit=float(L[(L.fold == f) & (L.stat == s)].y.mean()),
                                      meanP=float(L[(L.fold == f) & (L.stat == s)].P.mean())) for f in ('TRAIN', 'TEST') for s in STATS},
                legs_per_game={f: float(L[L.fold == f].groupby('gid').size().mean()) for f in ('TRAIN', 'TEST')})
    tabs, stats, Ws = rho_tables(Ltr, Lte_est, rng, tag)
    out = dict(meta=meta, rho={nm: {t: {k: v for k, v in e.items() if k != 'boot'} for t, e in tabs[nm].items() if t != '_detail'} for nm in tabs},
               rho_detail={nm: {c: {k: v for k, v in e.items() if k != 'boot'} for c, e in tabs[nm]['_detail'].items()} for nm in tabs})
    if do_sets:
        rho_typed = {t: tabs['TRAIN'][t]['rho'] for t in TYPES}
        shipped = {t: v['rho'] for t, v in json.load(open('/workspace/master-betting/data/parlay_corr_v1.json'))['leagues']['nba'].items() if t in TYPES}
        out['rho_typed_used'] = rho_typed; out['shipped_used'] = shipped
        # Test game weights: rebuild bootstrap weights over all test games with legs >= 2 (same as rho TEST draws)
        gids_te = stats['TEST'][1]
        Wte = Ws['TEST']
        rho_lit = {t: (tabs['TRAIN'][t]['rho_lit'] if np.isfinite(tabs['TRAIN'][t]['rho_lit']) else 0.0) for t in TYPES}
        out['rho_lit_used'] = rho_lit
        sets = sets_score(Lte_pred, rho_typed, shipped, SEED, rho_lit=rho_lit)
        out['sets'] = set_summaries(sets, (gids_te, Wte), Wte)
        sets2 = sets_score(Lte_pred, rho_typed, shipped, SEED, rho_lit=rho_lit, excl_sp=True)
        out['sets_noSP'] = set_summaries(sets2, (gids_te, Wte), Wte)
        # Holm family
        tests = [('H1 TM-S pts|pts rho', tabs['TEST']['_detail']['TM-S pts|pts']['p_two'])]
        for k in (2, 3, 5, 10):
            tests.append((f'H k={k} typed-flat dLS', out['sets'][k]['dls typed-flat']['p_two']))
        adj = holm(np.array([t[1] for t in tests]))
        out['holm'] = [dict(test=t[0], p=t[1], p_holm=float(a)) for t, a in zip(tests, adj)]
        tl = [('H1 lit TM-S pts|pts rho', tabs['TEST']['_detail']['TM-S pts|pts']['p_two_lit'])] + [(f'H lit k={k} typedlit-flat dLS', out['sets'][k]['dls typedlit-flat']['p_two']) for k in (2, 3, 5, 10)]
        al = holm(np.array([t[1] for t in tl]))
        out['holm_lit'] = [dict(test=t[0], p=t[1], p_holm=float(a)) for t, a in zip(tl, al)]
        # pooled recommendation (TRAIN+TEST estimation folds)
        Lall = pd.concat([Ltr, Lte_est], ignore_index=True)
        st, gids = game_stats(Lall)
        ng = len(gids); Wp = rng.multinomial(ng, np.ones(ng) / ng, size=B).astype(float)
        out['rho_pooled'] = {t: {k: v for k, v in estimate(cell_matrix(st, gids, [c for c in st if c[0] == t]), Wp).items() if k != 'boot'} for t in TYPES}
        stp = {}
        out['rho_pooled_detail'] = {}
        for c in sorted(st):
            e = estimate(cell_matrix(st, gids, [c]), Wp)
            if e['npairs'] >= 300: out['rho_pooled_detail'][c[0] + ' ' + c[1]] = {k: v for k, v in e.items() if k != 'boot'}
    json.dump(out, open(OUT + f'results_nba_{tag}.json', 'w'), indent=1, default=float)
    return out

if __name__ == '__main__':
    which = sys.argv[1]
    if which == 'primary': run(28, 'primary')
    elif which == 'sens22': run(22, 'sens22', do_sets=False)
