#!/usr/bin/env python3
"""GB200-028-R3 NFL D_correlation (Refill Pass 3) — NEW variants + red-team.

Research only. Reads NFL-only compact derived extracts. Writes compact JSON/ledger
to AGENT37_OUTPUT_DIR. No bets, no DB access, no live edits.
NFL only. Holdout (>=2026-12-28) never used for tuning; frozen rules scored at end.
"""
import os, sys, json, math, re, time
from pathlib import Path
from itertools import combinations
import numpy as np
import pandas as pd

try:
    from scipy.stats import t as _tdist
    HAVE_SCIPY = True
except Exception:
    HAVE_SCIPY = False

IN_DIR = Path(os.environ.get('AGENT37_INPUT_DIR', '.'))
OUT_DIR = Path(os.environ.get('AGENT37_OUTPUT_DIR', '.'))
OUT_DIR.mkdir(parents=True, exist_ok=True)
HOLDOUT_START = '2026-12-28'
T0 = time.time()


def log(*a):
    print(f'[{time.time()-T0:6.1f}s]', *a, flush=True)


def find_input(name):
    for c in [IN_DIR / name, IN_DIR / 'inputs' / name, IN_DIR.parent / 'inputs' / name]:
        if c.exists():
            return c
    for c in IN_DIR.rglob(name):
        return c
    raise FileNotFoundError(name)


def as_bool(s):
    if s.dtype == bool:
        return s
    return s.astype(str).str.strip().str.lower().isin(['true', '1', '1.0', 'yes'])


def norm_p(t):
    if not np.isfinite(t):
        return np.nan
    return float(math.erfc(abs(t) / math.sqrt(2.0)))


def t_p(tstat, df):
    if not np.isfinite(tstat) or df <= 0:
        return np.nan
    if HAVE_SCIPY:
        return float(2 * (1 - _tdist.cdf(abs(tstat), df)))
    return norm_p(tstat)


def ttest_mean(v):
    v = np.asarray(v, float)
    n = len(v)
    if n < 2:
        return (float(v.mean()) if n else np.nan, np.nan, np.nan)
    m = v.mean()
    sd = v.std(ddof=1)
    if sd <= 0:
        return float(m), 0.0, (0.0 if abs(m) < 1e-12 else 1.0)
    t = m / (sd / math.sqrt(n))
    return float(m), float(t), t_p(t, n - 1)


def cluster_ratio(n_g, s_g):
    n_g = np.asarray(n_g, float)
    s_g = np.asarray(s_g, float)
    n = n_g.sum()
    if n <= 0 or len(n_g) < 2:
        return (np.nan, np.nan, np.nan, np.nan)
    mean = s_g.sum() / n
    resid = s_g - mean * n_g
    G = len(n_g)
    var = (G / (G - 1.0)) * np.sum(resid ** 2) / (n * n)
    se = math.sqrt(max(var, 1e-30))
    z = mean / se if se > 0 else np.nan
    p = norm_p(z)
    return mean, se, z, p


def bh(pvals, q=0.10):
    p = np.asarray(pvals, float)
    out = np.zeros(len(p), dtype=bool)
    qadj = np.ones(len(p), dtype=float)
    finite_idx = np.where(np.isfinite(p))[0]
    m = len(finite_idx)
    if m == 0:
        return out, qadj
    order = finite_idx[np.argsort(p[finite_idx])]
    ranked = p[order]
    thresh = q * (np.arange(1, m + 1) / m)
    passed = ranked <= thresh
    k = np.max(np.where(passed)[0]) + 1 if passed.any() else 0
    if k > 0:
        out[order[:k]] = True
    prev = 1.0
    for i in range(m - 1, -1, -1):
        val = p[order[i]] * m / (i + 1)
        prev = min(prev, val)
        qadj[order[i]] = min(1.0, prev)
    return out, qadj


def phi_from_sums(n, n11, s1, s2):
    n10 = s1 - n11; n01 = s2 - n11; n00 = n - n11 - n10 - n01
    den = (n11 + n10) * (n01 + n00) * (n11 + n01) * (n10 + n00)
    if den <= 0:
        return np.nan
    return (n11 * n00 - n01 * n10) / math.sqrt(den)


def date_folds_center(dates, nfold=3):
    s = pd.Series(list(dates)).astype(str)
    vc = s.value_counts().sort_index()
    total = vc.sum()
    cum = vc.cumsum() - vc / 2.0
    return {d: min(nfold - 1, int((c / max(total, 1)) * nfold)) for d, c in cum.items()}


def ols_t(X, y):
    X = np.column_stack([np.ones(len(y)), X]); y = np.asarray(y, float)
    beta, _, _, _ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta; n, k = X.shape
    s2 = (resid @ resid) / max(n - k, 1)
    cov = s2 * np.linalg.pinv(X.T @ X)
    se = np.sqrt(np.maximum(np.diag(cov), 1e-30))
    tstat = beta / se
    p = np.array([t_p(t, max(n - k, 1)) for t in tstat])
    return beta, se, p


def ols_cluster(X, y, clusters):
    X = np.column_stack([np.ones(len(y)), X]); y = np.asarray(y, float)
    beta, _, _, _ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    n, k = X.shape
    cl = np.asarray(clusters).astype(str)
    uniq = np.unique(cl)
    G = len(uniq)
    meat = np.zeros((k, k))
    for c in uniq:
        m = cl == c
        Xc = X[m]; rc = resid[m]
        sc = Xc.T @ rc
        meat += np.outer(sc, sc)
    bread = np.linalg.pinv(X.T @ X)
    cov = bread @ meat @ bread
    if G > 1:
        cov *= G / (G - 1.0)
    se = np.sqrt(np.maximum(np.diag(cov), 1e-30))
    tstat = beta / se
    p = np.array([t_p(t, max(G - 1, 1)) for t in tstat])
    return beta, se, p


# ---------------------------------------------------------------- pair/triple stores
class PairStore:
    def __init__(self):
        self.rules = {}
    def add_vec(self, rule, cluster, n, both, h1, h2, aprod, fprod,
                harder_p=None, harder_hit=None):
        slots = self.rules.setdefault(rule, {})
        a = np.array([
            n, both.sum(), h1.sum(), h2.sum(), aprod.sum(), fprod.sum(),
            0.0 if harder_p is None else float(np.sum(harder_p)),
            0.0 if harder_p is None else float(np.sum(both - harder_p)),
            0.0 if harder_hit is None else float(np.sum(harder_hit)),
            0.0 if harder_hit is None else float(np.sum(both - harder_hit)),
        ], float)
        old = slots.get(cluster)
        slots[cluster] = a if old is None else old + a


class TripleStore:
    def __init__(self):
        self.rules = {}
    def add_vec(self, rule, cluster, n, all3, h1, h2, h3, aprod, fprod):
        slots = self.rules.setdefault(rule, {})
        a = np.array([n, all3.sum(), h1.sum(), h2.sum(), h3.sum(), aprod.sum(), fprod.sum()], float)
        old = slots.get(cluster)
        slots[cluster] = a if old is None else old + a


def finalize_pairs(store, universe, family, meta, cluster_fold_map, min_n=30, min_games=8,
                   min_fold_n=5, price_key='aprod', hypothesis='edge_vs_price_product',
                   min_log_n=10, note='', expected=None):
    rows = []
    for rule, cd in sorted(store.rules.items()):
        clusters = list(cd.keys())
        arr = np.stack([cd[c] for c in clusters])
        n = float(arr[:, 0].sum())
        if n < min_log_n:
            continue
        both = arr[:, 1].sum(); h1 = arr[:, 2].sum(); h2 = arr[:, 3].sum()
        ap = arr[:, 4].sum(); fp = arr[:, 5].sum()
        pk = 'harder' if 'vs_harder_ask' in rule else price_key
        if pk == 'aprod':
            p_sum = ap; dcol = arr[:, 1] - arr[:, 4]
        elif pk == 'fprod':
            p_sum = fp; dcol = arr[:, 1] - arr[:, 5]
        elif pk == 'harder':
            p_sum = arr[:, 6].sum(); dcol = arr[:, 7]
        else:
            raise ValueError(price_key)
        joint = both / n; price = p_sum / n; edge = joint - price
        phi = phi_from_sums(n, both, h1, h2)
        _, _, _, p = cluster_ratio(arr[:, 0], dcol)
        games = len(set(meta.get(c, (c, ''))[0] for c in clusters))
        dates = len(set(meta.get(c, (c, ''))[1] for c in clusters))
        fold_d = {}; fold_n = {}
        for c, r in zip(clusters, arr):
            f = cluster_fold_map.get(c, -1)
            fold_n[f] = fold_n.get(f, 0.0) + r[0]
            fold_d[f] = fold_d.get(f, 0.0) + (r[1] - (r[4] if pk == 'aprod' else (r[5] if pk == 'fprod' else r[6])))
        fe = {f: fold_d[f] / fold_n[f] for f in sorted(fold_n) if fold_n[f] > 0}
        valid = [f for f in fe if fold_n[f] >= min_fold_n and f >= 0]
        sign = 1 if edge > 0 else (-1 if edge < 0 else 0)
        fp_n = sum(1 for f in valid if (fe[f] > 0) == (sign > 0) and fe[f] != 0)
        extra_note = note
        if pk == 'harder':
            extra_note = f"harder_leg_hit={arr[:,8].sum()/n:.4f}; nested_identity_gap={arr[:,9].sum()/n:.5f}"
        rows.append(dict(
            sport='NFL', universe=universe, family=family, rule=rule, hypothesis=hypothesis,
            n=int(n), n_games=int(games), n_dates=int(dates), joint=float(joint), hit=float(joint),
            price=float(price), edge=float(edge), phi=float(phi), p=p,
            fold_edges=json.dumps({int(k): round(v, 4) for k, v in fe.items()}),
            fold_pass=f'{fp_n}/{len(valid)}' if valid else '0/0', fold_valid=len(valid),
            fold_pass_n=fp_n, direction='KEEP' if edge > 0 else 'AVOID',
            min_n=min_n, min_games=min_games, min_fold_n=min_fold_n,
            tested=bool(n >= min_n and games >= min_games), note=extra_note))
    return rows


def finalize_triples(store, universe, family, meta, cluster_fold_map, min_n=30, min_games=8,
                     min_fold_n=5, price_key='aprod', hypothesis='triple_joint_vs_price_product'):
    rows = []
    for rule, cd in sorted(store.rules.items()):
        clusters = list(cd.keys())
        arr = np.stack([cd[c] for c in clusters])
        n = float(arr[:, 0].sum())
        if n < 10:
            continue
        all3 = arr[:, 1].sum(); h1 = arr[:, 2].sum(); h2 = arr[:, 3].sum(); h3 = arr[:, 4].sum()
        ap = arr[:, 5].sum(); fp = arr[:, 6].sum()
        p_sum = ap if price_key == 'aprod' else fp
        dcol = arr[:, 1] - (arr[:, 5] if price_key == 'aprod' else arr[:, 6])
        joint = all3 / n; price = p_sum / n; edge = joint - price
        _, _, _, p = cluster_ratio(arr[:, 0], dcol)
        games = len(set(meta.get(c, (c, ''))[0] for c in clusters))
        dates = len(set(meta.get(c, (c, ''))[1] for c in clusters))
        fold_d = {}; fold_n = {}
        for c, r in zip(clusters, arr):
            f = cluster_fold_map.get(c, -1)
            fold_n[f] = fold_n.get(f, 0.0) + r[0]
            fold_d[f] = fold_d.get(f, 0.0) + (r[1] - (r[5] if price_key == 'aprod' else r[6]))
        fe = {f: fold_d[f] / fold_n[f] for f in sorted(fold_n) if fold_n[f] > 0}
        valid = [f for f in fe if fold_n[f] >= min_fold_n and f >= 0]
        sign = 1 if edge > 0 else (-1 if edge < 0 else 0)
        fp_n = sum(1 for f in valid if (fe[f] > 0) == (sign > 0) and fe[f] != 0)
        rows.append(dict(
            sport='NFL', universe=universe, family=family, rule=rule, hypothesis=hypothesis,
            n=int(n), n_games=int(games), n_dates=int(dates), joint=float(joint), hit=float(joint),
            price=float(price), edge=float(edge), phi=np.nan, p=p,
            fold_edges=json.dumps({int(k): round(v, 4) for k, v in fe.items()}),
            fold_pass=f'{fp_n}/{len(valid)}' if valid else '0/0', fold_valid=len(valid),
            fold_pass_n=fp_n, direction='KEEP' if edge > 0 else 'AVOID',
            min_n=min_n, min_games=min_games, min_fold_n=min_fold_n,
            tested=bool(n >= min_n and games >= min_games), note=''))
    return rows


def leg_row(mask, df, rule, universe, family, price_col='price', cluster_col='game_key',
            fold_col='fold', min_n=20, min_games=5, min_fold_n=3, note=''):
    x = df.loc[mask].copy()
    n = len(x)
    base = dict(sport='NFL', universe=universe, family=family, rule=rule,
                hypothesis='leg_hit_minus_price', min_n=min_n, min_games=min_games,
                min_fold_n=min_fold_n, note=note)
    if n == 0:
        base.update(dict(n=0, n_games=0, n_dates=0, hit=np.nan, price=np.nan, edge=np.nan,
                         phi=np.nan, p=np.nan, fold_pass='0/0', fold_valid=0, fold_pass_n=0,
                         fold_edges='{}', direction='', tested=False, hits=0.0))
        return base
    hits = float(x['hit'].sum()); hit = hits / n
    price = float(x[price_col].mean()); edge = hit - price
    d = x['hit'].astype(float) - x[price_col].astype(float)
    g = d.groupby(x[cluster_col])
    _, _, _, p = cluster_ratio(g.size().values, g.sum().values)
    games = x[cluster_col].nunique()
    dates = x['date_key'].nunique() if 'date_key' in x.columns else 0
    fe = {}; fn = {}
    for f, gf in x.groupby(fold_col):
        nf = len(gf); fn[f] = nf
        fe[f] = float(gf['hit'].mean() - gf[price_col].mean())
    valid = [f for f in fe if fn[f] >= min_fold_n and f >= 0]
    sign = 1 if edge > 0 else (-1 if edge < 0 else 0)
    fp_n = sum(1 for f in valid if (fe[f] > 0) == (sign > 0) and fe[f] != 0)
    base.update(dict(n=int(n), n_games=int(games), n_dates=int(dates),
                     hits=hits, hit=hit, price=price, edge=edge, p=p,
                     fold_edges=json.dumps({str(k): round(v, 4) for k, v in fe.items()}),
                     fold_pass=f'{fp_n}/{len(valid)}' if valid else '0/0', fold_valid=len(valid),
                     fold_pass_n=fp_n, direction='KEEP' if edge > 0 else 'AVOID',
                     tested=bool(n >= min_n and games >= min_games)))
    return base


def cluster_group_diff(d, g, mt, mc):
    """Cluster-robust difference in mean of d between treated (mt) and control (mc)."""
    d = np.asarray(d, float); g = np.asarray(g).astype(str)
    mt = np.asarray(mt, bool); mc = np.asarray(mc, bool)
    dt = d[mt]; gt = g[mt]; dc = d[mc]; gc = g[mc]
    Nt, Nc = len(dt), len(dc)
    if Nt == 0 or Nc == 0:
        return np.nan, np.nan, np.nan
    mt_mean = dt.mean(); mc_mean = dc.mean(); diff = mt_mean - mc_mean
    clusters = np.unique(np.concatenate([gt, gc]))
    G = len(clusters)
    if G < 2 or Nt < 2 or Nc < 2:
        return float(diff), np.nan, np.nan
    infl = np.zeros(G)
    for idx, c in enumerate(clusters):
        tmask = gt == c; cmask = gc == c
        nt = tmask.sum(); st = dt[tmask].sum() if nt else 0.0
        nc = cmask.sum(); sc = dc[cmask].sum() if nc else 0.0
        infl[idx] = (st - mt_mean * nt) / Nt - (sc - mc_mean * nc) / Nc
    var = (G / (G - 1.0)) * np.sum(infl ** 2)
    se = math.sqrt(max(var, 1e-30))
    z = diff / se if se > 0 else np.nan
    return float(diff), float(se), norm_p(z)


def add_did_row(ledger, rule, df, treated_mask_fn, control_mask_fn, universe, family,
                cluster_col='game_key', fold_col='fold', min_n_t=20, min_n_c=20,
                min_games=5, min_fold_n=3, hypothesis='relative_edge_difference',
                note=''):
    x = df.copy()
    mt = treated_mask_fn(x); mc = control_mask_fn(x)
    d = x['hit'].astype(float) - x['price'].astype(float)
    diff, se, p = cluster_group_diff(d, x[cluster_col], mt, mc)
    nt = int(mt.sum()); nc = int(mc.sum())
    games = x.loc[mt | mc, cluster_col].nunique()
    fe = {}; fn = {}
    for f, gf in x.loc[mt | mc].groupby(fold_col):
        mtf = treated_mask_fn(gf); mcf = control_mask_fn(gf)
        if mtf.sum() >= min_fold_n and mcf.sum() >= min_fold_n:
            dgf = gf['hit'].astype(float) - gf['price'].astype(float)
            fe[f] = float(dgf[mtf].mean() - dgf[mcf].mean())
    valid = [f for f in fe if f >= 0]
    sign = 1 if diff > 0 else (-1 if diff < 0 else 0)
    fp_n = sum(1 for f in valid if (fe[f] > 0) == (sign > 0) and fe[f] != 0)
    tested = bool(nt >= min_n_t and nc >= min_n_c and games >= min_games)
    ledger.append(dict(
        sport='NFL', universe=universe, family=family, rule=rule, hypothesis=hypothesis,
        n=nt + nc, n_games=int(games), n_dates=int(x.loc[mt | mc, 'date_key'].nunique()) if 'date_key' in x else 0,
        joint=np.nan, hit=np.nan, price=np.nan, edge=float(diff), phi=np.nan, p=p,
        fold_edges=json.dumps({str(k): round(v, 4) for k, v in fe.items()}),
        fold_pass=f'{fp_n}/{len(valid)}' if valid else '0/0', fold_valid=len(valid), fold_pass_n=fp_n,
        direction='TREATED_HIGHER' if diff > 0 else 'TREATED_LOWER', min_n=min_n_t, min_games=min_games,
        min_fold_n=min_fold_n, tested=tested,
        note=f'treated_n={nt}; control_n={nc}; se={se:.5f}' + ('; ' + note if note else '')))


ledger = []
registry = {}  # rule -> callable(df_hold) returning dict or None
result_extra = {}
log('start')

# ================================================================ A) FS historical
log('A: loading FS NFL')
fs = pd.read_csv(find_input('fs_nfl.csv.gz'))
fs['hit'] = fs['hit'].astype(float)
fs['player_key'] = fs['player_key'].fillna('').astype(str)
fs['season'] = fs['season'].astype(str)
# player team inference per season from schedule gid teams
gb = fs.groupby(['season', 'player_key'])['gid'].apply(lambda s: tuple(set(map(str, s)))).to_dict()
def infer_team(gids):
    sets = []
    for g in gids:
        p = str(g).split('_')
        if len(p) >= 4:
            sets.append({p[2], p[3]})
    if not sets:
        return ''
    inter = set.intersection(*sets)
    return next(iter(inter)) if len(inter) == 1 else ''
team_map = {k: infer_team(v) for k, v in gb.items()}
fs['_team'] = [team_map.get((s, p), '') for s, p in zip(fs['season'], fs['player_key'])]
def role_of(r):
    if r['f_is_qb'] == 1: return 'qb'
    if r['f_is_rb'] == 1: return 'rb'
    if r['f_is_wr'] == 1: return 'wr'
    if r['f_is_te'] == 1: return 'te'
    return 'oth'
fs['_role'] = fs.apply(role_of, axis=1)
log('FS team coverage rows:', float((fs['_team'] != '').mean()), 'roles:', fs['_role'].value_counts().to_dict())

seasons = sorted(fs['season'].unique())
season_fold = {s: i for i, s in enumerate(seasons)}
gid_meta = {str(g): (str(g), str(d)) for g, d in fs.groupby('gid')['date'].first().items()}
gid_season = fs.groupby('gid')['season'].first().to_dict()
hist_meta = {g: (g, gid_meta[g][1]) for g in gid_meta}
hist_fold = {g: season_fold.get(str(gid_season.get(g, '')), -1) for g in gid_meta}

pstore = PairStore(); tstore = TripleStore()
for gid, g in fs.groupby('gid', sort=False):
    rec = g.reset_index(drop=True)
    for prefix, sub in [('main', rec[rec.alt_dist == 0].reset_index(drop=True)),
                        ('alt', rec[rec.alt_dist > 0].reset_index(drop=True))]:
        m = len(sub)
        if m < 2:
            continue
        ii, jj = np.triu_indices(m, 1)
        if len(ii) == 0:
            continue
        pk = sub['player_key'].values; mk = sub['market'].values; sd = sub['side'].values
        ln = sub['line'].values; ad = sub['alt_dist'].values; tm = sub['_team'].values; rl = sub['_role'].values
        h1 = sub['hit'].values[ii]; h2 = sub['hit'].values[jj]
        f1 = sub['fair'].values[ii]; f2 = sub['fair'].values[jj]
        a1 = sub['ask'].values[ii]; a2 = sub['ask'].values[jj]
        both = h1 * h2; fprod = f1 * f2; aprod = a1 * a2
        same_p = (pk[ii] != '') & (pk[ii] == pk[jj])
        same_m = mk[ii] == mk[jj]; same_s = sd[ii] == sd[jj]
        ident = same_p & same_m & (ln[ii] == ln[jj]) & same_s
        same_team = (tm[ii] != '') & (tm[ii] == tm[jj])
        both_tm = (tm[ii] != '') & (tm[jj] != '')
        opponent = both_tm & (tm[ii] != tm[jj])
        r3 = rl[ii]; r4 = rl[jj]
        def role_pair(a, b):
            return ((r3 == a) & (r4 == b)) | ((r3 == b) & (r4 == a))
        base_ss = ~same_p & same_s & ~ident
        pfx = f'r3:hist_{prefix}'
        rules = {
            f'{pfx}:same_team_diff_player_same_side': base_ss & same_team,
            f'{pfx}:opponent_diff_player_same_side': base_ss & opponent,
            f'{pfx}:same_team_diff_player_opp_side': ~same_p & ~same_s & ~ident & same_team,
            f'{pfx}:opponent_diff_player_opp_side': ~same_p & ~same_s & ~ident & opponent,
            f'{pfx}:same_team_diff_player_same_side_rb_rb': base_ss & same_team & role_pair('rb', 'rb'),
            f'{pfx}:same_team_diff_player_same_side_wr_wr': base_ss & same_team & role_pair('wr', 'wr'),
            f'{pfx}:same_team_diff_player_same_side_wr_te': base_ss & same_team & role_pair('wr', 'te'),
            f'{pfx}:same_team_diff_player_same_side_rb_wr': base_ss & same_team & role_pair('rb', 'wr'),
            f'{pfx}:opponent_diff_player_same_side_rb_rb': base_ss & opponent & role_pair('rb', 'rb'),
            f'{pfx}:same_team_diff_player_same_market_same_side': base_ss & same_team & same_m,
            f'{pfx}:opponent_diff_player_same_market_same_side': base_ss & opponent & same_m,
        }
        if prefix == 'alt':
            rules[f'{pfx}:same_game_diff_player_same_side_altdist_equal'] = base_ss & (ad[ii] == ad[jj])
            rules[f'{pfx}:same_game_diff_player_same_side_altdist_diff'] = base_ss & (ad[ii] != ad[jj])
        for rule, mask in rules.items():
            nn = int(mask.sum())
            if nn:
                pstore.add_vec(rule, gid, nn, both[mask], h1[mask], h2[mask], aprod[mask], fprod[mask])
        # triples on rec yds same side (team split)
        gm = sub[sub['market'] == 'player_reception_yds']
        for sdv in ['YES', 'NO']:
            gs = gm[gm['side'] == sdv]
            if len(gs) < 3:
                continue
            mm = len(gs)
            comb = np.array(list(combinations(range(mm), 3)))
            pls = gs['player_key'].values; tms = gs['_team'].values
            ok = (pls[comb[:, 0]] != pls[comb[:, 1]]) & (pls[comb[:, 0]] != pls[comb[:, 2]]) & (pls[comb[:, 1]] != pls[comb[:, 2]])
            comb = comb[ok]
            if len(comb) == 0:
                continue
            hv = gs['hit'].values; fv = gs['fair'].values; av = gs['ask'].values
            c0, c1, c2 = comb[:, 0], comb[:, 1], comb[:, 2]
            h1v, h2v, h3v = hv[c0], hv[c1], hv[c2]
            all3 = h1v * h2v * h3v
            fpr = fv[c0] * fv[c1] * fv[c2]
            apr = av[c0] * av[c1] * av[c2]
            t0, t1, t2 = tms[c0], tms[c1], tms[c2]
            resolved = (t0 != '') & (t1 != '') & (t2 != '')
            all_same_tm = resolved & (t0 == t1) & (t1 == t2)
            mixed_tm = resolved & ~all_same_tm
            base_rule = f'r3:hist_{prefix}:tri_same_game_diff_player_same_side_rec_yds'
            if all_same_tm.any():
                mk_ = all_same_tm
                tstore.add_vec(f'r3:hist_{prefix}:tri_same_team_diff_player_same_side_rec_yds', gid,
                               int(mk_.sum()), all3[mk_], h1v[mk_], h2v[mk_], h3v[mk_], apr[mk_], fpr[mk_])
            if mixed_tm.any():
                mk_ = mixed_tm
                tstore.add_vec(f'r3:hist_{prefix}:tri_mixed_team_diff_player_same_side_rec_yds', gid,
                               int(mk_.sum()), all3[mk_], h1v[mk_], h2v[mk_], h3v[mk_], apr[mk_], fpr[mk_])
log('FS pair loop done')
fs_pairs = finalize_pairs(pstore, 'hist_new', 'pair', hist_meta, hist_fold,
                          min_n=30, min_games=8, min_fold_n=10, price_key='fprod',
                          hypothesis='lift_vs_fair_product')
ledger.extend(fs_pairs)
fs_tris = finalize_triples(tstore, 'hist_new', 'triple', hist_meta, hist_fold,
                           min_n=30, min_games=8, min_fold_n=10, price_key='fprod',
                           hypothesis='triple_joint_vs_fair_product')
ledger.extend(fs_tris)
log('FS rows:', len(fs_pairs) + len(fs_tris))

# ================================================================ B) Kalshi 85-95
log('B: loading Kalshi NFL')
k = pd.read_csv(find_input('kalshi_nfl.csv.gz'))
k = k.reset_index(drop=True)
k['hit'] = k['outcome_hit'].astype(float)
k['ask'] = k['ask'].astype(float); k['bid'] = k['bid'].astype(float)
k['date'] = k['date'].astype(str); k['game'] = k['game'].astype(str)
k['team'] = k['team'].fillna('').astype(str)
k['stat_family'] = k['stat_family'].fillna('').astype(str)
tok = k['kalshi_ticker'].astype(str).str.split('-')
k['_series'] = tok.str[0]
k['_suffix'] = tok.str[-1]
def parse_kline(row):
    t = str(row['_suffix'])
    if row['leg_type'] == 'game_team':
        m = re.match(r'^([A-Za-z]+)(\d+(?:\.\d+)?)$', t)
        return float(m.group(2)) if m else np.nan
    try:
        return float(t)
    except Exception:
        return np.nan
k['_line'] = k.apply(parse_kline, axis=1)
def spread_team_code(s):
    m = re.match(r'^([A-Za-z]+)(\d+(?:\.\d+)?)$', str(s))
    return m.group(1).upper() if m else ''
k['_stc'] = k['_suffix'].map(spread_team_code)
k_fold_map = date_folds_center(k['date'].values, 3)
k_meta_game = {g: (g, str(gd)) for g, gd in k.groupby('game')['date'].first().items()}
k_game_fold = {g: k_fold_map.get(str(gd), -1) for g, gd in k.groupby('game')['date'].first().items()}
k['fold'] = k['date'].map(k_fold_map).fillna(-1).astype(int)
k['_side_l'] = k['side'].astype(str).str.lower()
log('Kalshi rows', len(k), 'games', k['game'].nunique(), 'dates', k['date'].nunique())

kp = PairStore()
spss_by_dg = {}  # (date, game) -> [n, d]
for game, g in k.groupby('game', sort=False):
    rec = g.reset_index(drop=True)
    m = len(rec)
    if m < 2:
        continue
    ii, jj = np.triu_indices(m, 1)
    h1 = rec['hit'].values[ii]; h2 = rec['hit'].values[jj]
    both = h1 * h2
    ask1 = rec['ask'].values[ii]; ask2 = rec['ask'].values[jj]
    aprod = ask1 * ask2
    l1 = rec['_line'].values[ii]; l2 = rec['_line'].values[jj]
    side_l = rec['side'].astype(str).str.lower().to_numpy()
    side1 = side_l[ii]; side2 = side_l[jj]
    lt1 = rec['leg_type'].values[ii]; lt2 = rec['leg_type'].values[jj]
    sf1 = rec['stat_family'].values[ii]; sf2 = rec['stat_family'].values[jj]
    p1 = rec['player'].values[ii]; p2 = rec['player'].values[jj]
    tick1 = rec['kalshi_ticker'].values[ii]; tick2 = rec['kalshi_ticker'].values[jj]
    tm1 = rec['team'].values[ii]; tm2 = rec['team'].values[jj]
    stc1 = rec['_stc'].values[ii]; stc2 = rec['_stc'].values[jj]
    same_tick = tick1 == tick2
    same_p = pd.notna(p1) & pd.notna(p2) & (p1 == p2)
    same_stat = sf1 == sf2
    same_series = rec['_series'].values[ii] == rec['_series'].values[jj]
    same_side = side1 == side2
    # nested harder leg for any pair: side yes -> higher line harder; side no -> lower line harder
    harder_is_i = np.where(side1 == 'yes', l1 >= l2, l1 <= l2)
    harder_ask = np.where(harder_is_i, ask1, ask2)
    harder_hit = np.where(harder_is_i, h1, h2)
    rules = {}
    # game totals
    is_tot = (lt1 == 'game_total') & (lt2 == 'game_total')
    tot_nested = is_tot & ~same_tick & same_side & np.isfinite(l1) & np.isfinite(l2) & (l1 != l2)
    gap = np.abs(l1 - l2)
    rules['r3:k85:pair_total_nested_same_side'] = tot_nested
    rules['r3:k85:pair_total_nested_same_side_gap_le3'] = tot_nested & (gap <= 3)
    rules['r3:k85:pair_total_nested_same_side_gap_gt3'] = tot_nested & (gap > 3)
    rules['r3:k85:pair_total_coherent_interval_yes_no'] = is_tot & ~same_tick & ~same_side & ((side1 == 'yes') & (side2 == 'no') & (l1 < l2) | (side1 == 'no') & (side2 == 'yes') & (l2 < l1))
    # spreads
    is_spr = (lt1 == 'game_team') & (lt2 == 'game_team') & (sf1 == 'Spread') & (sf2 == 'Spread') & (stc1 != '') & (stc2 != '')
    spr_same_tm = is_spr & (stc1 == stc2) & ~same_tick
    spr_diff_tm = is_spr & (stc1 != stc2)
    spr_nested = spr_same_tm & same_side & np.isfinite(l1) & np.isfinite(l2) & (l1 != l2)
    rules['r3:k85:pair_spread_nested_same_team_same_side'] = spr_nested
    rules['r3:k85:pair_spread_nested_same_team_same_side_gap_le1'] = spr_nested & (np.abs(l1 - l2) <= 1)
    rules['r3:k85:pair_spread_nested_same_team_same_side_gap_ge2'] = spr_nested & (np.abs(l1 - l2) >= 2)
    rules['r3:k85:pair_spread_same_team_opp_side'] = spr_same_tm & ~same_side
    rules['r3:k85:pair_spread_cross_team_same_side'] = spr_diff_tm & same_side
    rules['r3:k85:pair_spread_cross_team_opp_side'] = spr_diff_tm & ~same_side
    # player same-player diff-stat
    sp_diff_stat = same_p & ~same_stat & ~same_tick
    rules['r3:k85:pair_same_player_diff_stat_same_side_pass_rec'] = sp_diff_stat & same_side & (((sf1 == 'Passing') & (sf2 == 'Receiving')) | ((sf1 == 'Receiving') & (sf2 == 'Passing')))
    rules['r3:k85:pair_same_player_diff_stat_same_side_pass_rush'] = sp_diff_stat & same_side & (((sf1 == 'Passing') & (sf2 == 'Rushing')) | ((sf1 == 'Rushing') & (sf2 == 'Passing')))
    rules['r3:k85:pair_same_player_diff_stat_same_side_rec_rush'] = sp_diff_stat & same_side & (((sf1 == 'Receiving') & (sf2 == 'Rushing')) | ((sf1 == 'Rushing') & (sf2 == 'Receiving')))
    rules['r3:k85:pair_same_player_diff_stat_opp_side'] = sp_diff_stat & ~same_side
    rules['r3:k85:pair_same_player_diff_stat_same_side_no'] = sp_diff_stat & same_side & (side1 == 'no')
    # diff-player same-game new
    both_tm = (tm1 != '') & (tm2 != '')
    same_tm = both_tm & (tm1 == tm2)
    opp_tm = both_tm & (tm1 != tm2)
    dp = ~same_p & ~same_tick
    rules['r3:k85:pair_same_team_diff_player_opp_side'] = dp & same_tm & ~same_side
    rules['r3:k85:pair_opponent_diff_player_opp_side'] = dp & opp_tm & ~same_side
    rules['r3:k85:pair_same_game_diff_player_opp_side'] = dp & ~same_side
    rules['r3:k85:pair_same_team_diff_player_same_side_90_95'] = dp & same_tm & same_side & (ask1 > 0.90) & (ask2 > 0.90)
    rules['r3:k85:pair_opponent_diff_player_same_side_90_95'] = dp & opp_tm & same_side & (ask1 > 0.90) & (ask2 > 0.90)
    cross_stat = ~same_stat
    rules['r3:k85:pair_same_game_diff_player_cross_stat_same_side'] = dp & same_side & cross_stat
    rules['r3:k85:pair_same_game_diff_player_cross_stat_opp_side'] = dp & ~same_side & cross_stat
    for rule, mask in rules.items():
        nn = int(mask.sum())
        if nn:
            kp.add_vec(rule, game, nn, both[mask], h1[mask], h2[mask], aprod[mask], np.zeros(nn))
    # nested vs harder ask
    for rule, base in [('r3:k85:pair_total_nested_vs_harder_ask', tot_nested),
                       ('r3:k85:pair_spread_nested_vs_harder_ask', spr_nested)]:
        if base.any():
            kp.add_vec(rule, game, int(base.sum()), both[base], h1[base], h2[base], aprod[base],
                       np.zeros(int(base.sum())), harder_p=harder_ask[base], harder_hit=harder_hit[base])
    # red-team base spss nested concentration
    base_nested = same_p & same_series & same_side & ~same_tick
    if base_nested.any():
        nn = int(base_nested.sum())
        dd = float(both[base_nested].sum() - aprod[base_nested].sum())
        date_g = str(rec['date'].iloc[0])
        key = (date_g, game)
        old = spss_by_dg.get(key)
        if old is None:
            spss_by_dg[key] = [nn, dd]
        else:
            old[0] += nn; old[1] += dd

k_pairs = finalize_pairs(kp, 'kalshi85', 'pair', k_meta_game, k_game_fold,
                         min_n=30, min_games=8, min_fold_n=10, price_key='aprod',
                         hypothesis='edge_vs_price_product')
for r in k_pairs:
    if 'vs_harder_ask' in r['rule']:
        r['hypothesis'] = 'nested_joint_vs_harder_leg_ask'
ledger.extend(k_pairs)
log('Kalshi pair rows:', len(k_pairs))

# Kalshi leg new variants
k2 = k.copy()
for col in ['has_nested_same_player_partner', 'nested_partner_90_95', 'has_sp_diff_stat_opp_partner',
            'has_partner_ask_gt_own', 'has_partner_ask_lt_own', 'n_same_game_legs_ge5']:
    k2[col] = False
for game, g in k.groupby('game', sort=False):
    idx = g.index.values
    m = len(idx)
    if m == 0:
        continue
    asks = k.loc[idx, 'ask'].values
    tickers = k.loc[idx, 'kalshi_ticker'].values
    players = k.loc[idx, 'player'].values
    series = k.loc[idx, '_series'].values
    sides = k.loc[idx, '_side_l'].to_numpy()
    sfs = k.loc[idx, 'stat_family'].values
    for a in range(m):
        i = idx[a]
        k2.at[i, 'n_same_game_legs_ge5'] = (m >= 5)
        others = np.ones(m, bool); others[a] = False
        # other tickers only
        others &= tickers != tickers[a]
        nested = others & pd.notna(players[a]) & (players == players[a]) & (series == series[a]) & (sides == sides[a])
        k2.at[i, 'has_nested_same_player_partner'] = bool(nested.any())
        k2.at[i, 'nested_partner_90_95'] = bool(nested.any()) and (0.90 < asks[a] <= 0.95)
        sp_opp = others & pd.notna(players[a]) & (players == players[a]) & (sfs != sfs[a]) & (sides != sides[a])
        k2.at[i, 'has_sp_diff_stat_opp_partner'] = bool(sp_opp.any())
        k2.at[i, 'has_partner_ask_gt_own'] = bool((others & (asks > asks[a] + 1e-9)).any())
        k2.at[i, 'has_partner_ask_lt_own'] = bool((others & (asks < asks[a] - 1e-9)).any())
k2['game_key'] = k2['game']; k2['date_key'] = k2['date']; k2['price'] = k2['ask']
for rule, mask in [
    ('r3:k85leg:nested_same_player_partner_any', k2['has_nested_same_player_partner']),
    ('r3:k85leg:nested_partner_90_95', k2['nested_partner_90_95']),
    ('r3:k85leg:same_player_diff_stat_partner_opp_side', k2['has_sp_diff_stat_opp_partner']),
    ('r3:k85leg:same_game_partner_ask_gt_own', k2['has_partner_ask_gt_own']),
    ('r3:k85leg:same_game_partner_ask_lt_own', k2['has_partner_ask_lt_own']),
    ('r3:k85leg:n_same_game_legs_ge5', k2['n_same_game_legs_ge5']),
]:
    ledger.append(leg_row(mask, k2, rule, 'kalshi85', 'per_leg', price_col='price',
                          cluster_col='game_key', fold_col='fold', min_n=30, min_games=8, min_fold_n=10))
log('Kalshi leg rows done')

# Kalshi nested redteam diagnostics
all_dates = sorted(k['date'].unique())
by_date = {}
for (d, gm), (nn, dd) in spss_by_dg.items():
    by_date.setdefault(d, [0, 0.0])
    by_date[d][0] += nn; by_date[d][1] += dd
tot_n = sum(v[0] for v in by_date.values()); tot_d = sum(v[1] for v in by_date.values())
if tot_n > 0:
    lo = []
    for d in by_date:
        nn = tot_n - by_date[d][0]; dd = tot_d - by_date[d][1]
        if nn > 0:
            lo.append(dd / nn)
    top_date = max(by_date.items(), key=lambda kv: kv[1][0])
    top_game = max(spss_by_dg.items(), key=lambda kv: kv[1][0])
    result_extra['kalshi_redteam_nested'] = {
        'n_pairs_dates_supported': tot_n,
        'corr_excess': tot_d / tot_n,
        'n_dates': len(by_date),
        'top_date': top_date[0], 'top_date_share': top_date[1][0] / tot_n,
        'top_game': top_game[0][1], 'top_game_share': top_game[1][0] / tot_n,
        'loo_min': min(lo) if lo else None, 'loo_max': max(lo) if lo else None,
        'n_dates_positive': int(sum(1 for v in by_date.values() if v[1] > 0)),
    }

# ================================================================ C) real_distinct NFL
log('C: loading real_distinct NFL')
r = pd.read_csv(find_input('real_distinct_nfl.csv.gz'))
r['hit'] = r['hit'].astype(float); r['price'] = r['price'].astype(float)
r['placed_date'] = r['placed_date'].astype(str)
r['prot'] = as_bool(r['prot'])
r['live'] = as_bool(r['live'])
r['_ev'] = r['market_ticker'].astype(str).str.split('-').str[1].fillna('')
r['_tok2'] = r['market_ticker'].astype(str).str.split('-').str[2].fillna('')
def parse_team(tok2, ev):
    tok2 = str(tok2); ev = str(ev)
    body = ev[7:] if len(ev) > 7 else ev
    pts = [body[:3], body[3:], body[:2], body[2:]]
    for c in sorted(set([p for p in pts if p]), key=len, reverse=True):
        if tok2.startswith(c):
            return c
    m = re.match(r'^[A-Z]{2,3}', tok2)
    return m.group(0) if m else ''
r['_team'] = [parse_team(t2, ev) for t2, ev in zip(r['_tok2'], r['_ev'])]
# player code for ticket-level same-player from ticker for prop series
def player_code(row):
    s = str(row['series']).upper()
    if any(x in s for x in ['REC', 'RSH', 'PASS', 'TD', 'RECEPT']):
        return str(row['_tok2'])
    return ''
r['_pcode'] = r.apply(player_code, axis=1)
r_band = r[(r['price'] >= 0.80) & (r['price'] <= 0.95)].copy()
for col in ['n_colleagues', 'has_colleague', 'has_teammate', 'has_opponent', 'has_same_player_col',
            'has_diff_player_same_side', 'has_diff_player_opp_side', 'has_same_stat_col',
            'has_diff_player_colleague']:
    r_band[col] = 0
band_idx = set(r_band.index)
for ticket, g in r.groupby('ticket', sort=False):
    idxs = [i for i in g.index if i in band_idx]
    for i in idxs:
        me = r.loc[i]
        others = g[g.index != i]
        same_g = others[(others['game_key'].astype(str) == str(me['game_key'])) & (others['market_ticker'] != me['market_ticker'])]
        r_band.at[i, 'n_colleagues'] = len(same_g)
        r_band.at[i, 'has_colleague'] = int(len(same_g) > 0)
        if len(same_g):
            mytm = str(me['_team']) if str(me['_team']) else ''
            tm = same_g[(same_g['_team'].astype(str) == mytm)] if mytm else same_g.iloc[0:0]
            r_band.at[i, 'has_teammate'] = int(len(tm) > 0)
            op = same_g[(same_g['_team'].astype(str) != '') & (same_g['_team'].astype(str) != mytm)] if mytm else same_g[same_g['_team'].astype(str) != '']
            r_band.at[i, 'has_opponent'] = int(len(op) > 0)
            sp = same_g[(same_g['player'].notna()) & (str(me['player']) != '') & (same_g['player'] == me['player'])]
            r_band.at[i, 'has_same_player_col'] = int(len(sp) > 0)
            dp = same_g[(same_g['player'].notna()) & (str(me['player']) != '') & (same_g['player'] != me['player'])]
            r_band.at[i, 'has_diff_player_colleague'] = int(len(dp) > 0)
            dss = dp[dp['side'] == me['side']]
            r_band.at[i, 'has_diff_player_same_side'] = int(len(dss) > 0)
            dops = dp[dp['side'] != me['side']]
            r_band.at[i, 'has_diff_player_opp_side'] = int(len(dops) > 0)
            ss = same_g[same_g['mtype'] == me['mtype']]
            r_band.at[i, 'has_same_stat_col'] = int(len(ss) > 0)
r_disc = r_band[r_band['placed_date'] < HOLDOUT_START].copy()
r_hold = r_band[r_band['placed_date'] >= HOLDOUT_START].copy()
r_fold_map = date_folds_center(r_disc['placed_date'].values, 3)
r_band['fold'] = r_band['placed_date'].map(r_fold_map).fillna(-1).astype(int)
r_disc['fold'] = r_band.loc[r_disc.index, 'fold']
r_hold['fold'] = r_band.loc[r_hold.index, 'fold']
r_band['date_key'] = r_band['placed_date']
r_disc['date_key'] = r_disc['placed_date']; r_hold['date_key'] = r_hold['placed_date']
log('real band disc', len(r_disc), 'hold', len(r_hold), 'games disc', r_disc['game_key'].nunique())

r_masks = {
    'r3:band_opponent_price_80_85': lambda df: (df['has_opponent'] == 1) & (df['price'] < 0.85),
    'r3:band_opponent_price_85_90': lambda df: (df['has_opponent'] == 1) & (df['price'] >= 0.85) & (df['price'] < 0.90),
    'r3:band_opponent_price_90_95': lambda df: (df['has_opponent'] == 1) & (df['price'] >= 0.90),
    'r3:band_opponent_side_no': lambda df: (df['has_opponent'] == 1) & (df['side'].astype(str).str.lower() == 'no'),
    'r3:band_opponent_side_yes': lambda df: (df['has_opponent'] == 1) & (df['side'].astype(str).str.lower() == 'yes'),
    'r3:band_opponent_props': lambda df: (df['has_opponent'] == 1) & (df['mtype2'].astype(str).str.startswith('prop')),
    'r3:band_opponent_game_markets': lambda df: (df['has_opponent'] == 1) & (~df['mtype2'].astype(str).str.startswith('prop')),
    'r3:band_opponent_pregame': lambda df: (df['has_opponent'] == 1) & (~df['live']),
    'r3:band_opponent_live': lambda df: (df['has_opponent'] == 1) & (df['live']),
    'r3:band_opponent_not_prot': lambda df: (df['has_opponent'] == 1) & (~df['prot']),
    'r3:band_opponent_prot': lambda df: (df['has_opponent'] == 1) & (df['prot']),
    'r3:band_opponent_diff_player_same_side': lambda df: (df['has_opponent'] == 1) & (df['has_diff_player_same_side'] == 1),
    'r3:band_opponent_diff_player_opp_side': lambda df: (df['has_opponent'] == 1) & (df['has_diff_player_opp_side'] == 1),
    'r3:band_opponent_ge2_colleagues': lambda df: (df['has_opponent'] == 1) & (df['n_colleagues'] >= 2),
    'r3:band_opponent_and_teammate': lambda df: (df['has_opponent'] == 1) & (df['has_teammate'] == 1),
    'r3:band_opponent_only_not_teammate': lambda df: (df['has_opponent'] == 1) & (df['has_teammate'] == 0),
    'r3:band_opponent_same_stat': lambda df: (df['has_opponent'] == 1) & (df['has_same_stat_col'] == 1),
    'r3:band_teammate_only_not_opponent': lambda df: (df['has_teammate'] == 1) & (df['has_opponent'] == 0),
}
# anchor R2 rule (not new): compute for report, tested False
r_anchor_mask = lambda df: (df['has_opponent'] == 1)
a_disc = leg_row(r_anchor_mask(r_disc), r_disc, 'r2:band_colleague_opponent', 'real_distinct', 'per_leg',
                 price_col='price', cluster_col='game_key', fold_col='fold', min_n=20, min_games=5, min_fold_n=3)
a_disc['tested'] = False
a_disc['note'] = 'R2 pass-2 confirmed rule replication anchor (not a new variant)'
a_hold = r_hold.loc[r_anchor_mask(r_hold)]
a_disc['holdout_n'] = int(len(a_hold))
a_disc['holdout_games'] = int(a_hold['game_key'].nunique()) if len(a_hold) else 0
a_disc['holdout_hit'] = float(a_hold['hit'].mean()) if len(a_hold) else np.nan
a_disc['holdout_price'] = float(a_hold['price'].mean()) if len(a_hold) else np.nan
a_disc['holdout_edge'] = float(a_hold['hit'].mean() - a_hold['price'].mean()) if len(a_hold) else np.nan
ledger.append(a_disc)
result_extra['anchor_r2_rule'] = {k: a_disc.get(k) for k in ['n', 'n_games', 'hit', 'price', 'edge', 'p', 'fold_pass', 'holdout_n', 'holdout_hit', 'holdout_price', 'holdout_edge', 'holdout_games']}

for rule, fn in r_masks.items():
    row = leg_row(fn(r_disc), r_disc, rule, 'real_distinct', 'per_leg', price_col='price',
                  cluster_col='game_key', fold_col='fold', min_n=20, min_games=5, min_fold_n=3)
    ledger.append(row)
    registry[rule] = ('leg', fn, 'price')

# DID rows for real_distinct
add_did_row(ledger, 'r3:band_opponent_vs_band_rest_DID',
            r_disc, lambda df: df['has_opponent'] == 1, lambda df: df['has_opponent'] == 0,
            'real_distinct', 'per_leg_did', cluster_col='game_key', fold_col='fold',
            min_n_t=20, min_n_c=20, min_games=5, min_fold_n=3,
            hypothesis='relative_edge_difference')
registry['r3:band_opponent_vs_band_rest_DID'] = ('did', r_disc, r_hold,
    lambda df: df['has_opponent'] == 1, lambda df: df['has_opponent'] == 0)
add_did_row(ledger, 'r3:band_teammate_vs_band_rest_DID',
            r_disc, lambda df: (df['has_teammate'] == 1) & (df['has_opponent'] == 0), lambda df: ~((df['has_teammate'] == 1) & (df['has_opponent'] == 0)),
            'real_distinct', 'per_leg_did', cluster_col='game_key', fold_col='fold',
            min_n_t=20, min_n_c=20, min_games=5, min_fold_n=3,
            hypothesis='relative_edge_difference')
registry['r3:band_teammate_vs_band_rest_DID'] = ('did', r_disc, r_hold,
    lambda df: (df['has_teammate'] == 1) & (df['has_opponent'] == 0), lambda df: ~((df['has_teammate'] == 1) & (df['has_opponent'] == 0)))

# matched strata and within-ticket paired controls
def matched_resid(df, treated_fn):
    x = df.copy(); x['d'] = x['hit'].astype(float) - x['price'].astype(float)
    x['stratum'] = x['placed_date'] + '|' + x['mtype'].astype(str) + '|' + x['side'].astype(str) + '|' + ((x['price'] * 100).astype(int) // 5).astype(str)
    mt = treated_fn(x); mc = ~mt
    ctrl = x.loc[mc]
    cm = ctrl.groupby('stratum')['d'].agg(['mean', 'count']).to_dict('index')
    rows = []
    for idx, row in x.loc[mt].iterrows():
        st = cm.get(row['stratum'])
        if st is None or st['count'] < 1:
            continue
        rows.append(dict(ticket=row['ticket'], game_key=row['game_key'], placed_date=row['placed_date'],
                         fold=row['fold'], date_key=row['date_key'],
                         resid=row['d'] - st['mean']))
    return pd.DataFrame(rows)

def paired_did_row(ledger, rule, df, treated_fn, kind='matched'):
    res = matched_resid(df, treated_fn)
    row = dict(sport='NFL', universe='real_distinct', family='per_leg_paired',
               rule=rule, hypothesis='paired_relative_edge_vs_control',
               min_n=20, min_games=5, min_fold_n=3, note='')
    if len(res) == 0:
        row.update(dict(n=0, n_games=0, n_dates=0, joint=np.nan, hit=np.nan, price=np.nan,
                        edge=np.nan, phi=np.nan, p=np.nan, fold_edges='{}', fold_pass='0/0',
                        fold_valid=0, fold_pass_n=0, direction='', tested=False))
        ledger.append(row); return
    n = len(res); m = float(res['resid'].mean())
    _, _, _, p = cluster_ratio(np.ones(n), res['resid'].values)
    # cluster by game for matched, ticket for within-ticket
    key = res['game_key'] if kind == 'matched' else res['ticket']
    g = res.groupby(key)['resid']
    _, _, _, p = cluster_ratio(g.size().values, g.sum().values)
    fe = {}; fn = {}
    for f, gf in res.groupby('fold'):
        if f >= 0:
            fn[f] = len(gf); fe[f] = float(gf['resid'].mean())
    valid = [f for f in fe if fn[f] >= 3]
    sign = 1 if m > 0 else (-1 if m < 0 else 0)
    fp_n = sum(1 for f in valid if (fe[f] > 0) == (sign > 0) and fe[f] != 0)
    games = res['game_key'].nunique()
    row.update(dict(n=n, n_games=games, n_dates=res['date_key'].nunique(),
                    joint=np.nan, hit=np.nan, price=np.nan, edge=m, phi=np.nan, p=p,
                    fold_edges=json.dumps({str(k): round(v, 4) for k, v in fe.items()}),
                    fold_pass=f'{fp_n}/{len(valid)}' if valid else '0/0', fold_valid=len(valid),
                    fold_pass_n=fp_n, direction='TREATED_HIGHER' if m > 0 else 'TREATED_LOWER',
                    tested=bool(n >= 20 and games >= 5), note='paired residual = treated edge - same-stratum/ticket control mean'))
    ledger.append(row)

paired_did_row(ledger, 'r3:band_opponent_matched_strata_diff', r_disc,
               lambda df: df['has_opponent'] == 1, kind='matched')
registry['r3:band_opponent_matched_strata_diff'] = ('paired', lambda df: matched_resid(df, lambda d: d['has_opponent'] == 1), 'matched')

def within_ticket_resid(df, treated_fn):
    x = df.copy(); x['d'] = x['hit'].astype(float) - x['price'].astype(float)
    mt = treated_fn(x)
    rows = []
    for ticket, g in x.groupby('ticket'):
        t = g[mt.loc[g.index]]; c = g[~mt.loc[g.index]]
        if len(t) == 0 or len(c) == 0:
            continue
        cm = float(c['d'].mean())
        for _, row in t.iterrows():
            rows.append(dict(ticket=ticket, game_key=row['game_key'], placed_date=row['placed_date'],
                             fold=row['fold'], date_key=row['date_key'], resid=row['d'] - cm))
    return pd.DataFrame(rows)

def within_ticket_row(ledger, rule, df, treated_fn):
    res = within_ticket_resid(df, treated_fn)
    row = dict(sport='NFL', universe='real_distinct', family='per_leg_paired',
               rule=rule, hypothesis='within_ticket_relative_edge_vs_control',
               min_n=20, min_games=5, min_fold_n=3, note='within-ticket paired residual')
    if len(res) == 0:
        row.update(dict(n=0, n_games=0, n_dates=0, joint=np.nan, hit=np.nan, price=np.nan,
                        edge=np.nan, phi=np.nan, p=np.nan, fold_edges='{}', fold_pass='0/0',
                        fold_valid=0, fold_pass_n=0, direction='', tested=False))
        ledger.append(row); return
    n = len(res); m = float(res['resid'].mean())
    g = res.groupby('ticket')['resid']
    _, _, _, p = cluster_ratio(g.size().values, g.sum().values)
    fe = {}; fn = {}
    for f, gf in res.groupby('fold'):
        if f >= 0:
            fn[f] = len(gf); fe[f] = float(gf['resid'].mean())
    valid = [f for f in fe if fn[f] >= 3]
    sign = 1 if m > 0 else (-1 if m < 0 else 0)
    fp_n = sum(1 for f in valid if (fe[f] > 0) == (sign > 0) and fe[f] != 0)
    games = res['game_key'].nunique(); tickets = res['ticket'].nunique()
    row.update(dict(n=n, n_games=games, n_dates=res['date_key'].nunique(),
                    joint=np.nan, hit=np.nan, price=np.nan, edge=m, phi=np.nan, p=p,
                    fold_edges=json.dumps({str(k): round(v, 4) for k, v in fe.items()}),
                    fold_pass=f'{fp_n}/{len(valid)}' if valid else '0/0', fold_valid=len(valid),
                    fold_pass_n=fp_n, direction='TREATED_HIGHER' if m > 0 else 'TREATED_LOWER',
                    tested=bool(n >= 20 and tickets >= 5), note=f'tickets={tickets}; paired residual'))
    ledger.append(row)

within_ticket_row(ledger, 'r3:band_opponent_within_ticket_diff', r_disc,
                  lambda df: df['has_opponent'] == 1)
registry['r3:band_opponent_within_ticket_diff'] = ('paired', lambda df: within_ticket_resid(df, lambda d: d['has_opponent'] == 1), 'ticket')

# Ticket-level joint independence tests
def build_tickets(df_all):
    rows = []
    for ticket, g in df_all.groupby('ticket', sort=False):
        if len(g) < 2:
            continue
        prices = g['price'].astype(float).values
        hits = g['hit'].astype(float).values
        evs = g['game_key'].astype(str).values
        pcodes = [str(x) for x in g['_pcode'].values if str(x) != '']
        same_p = len(pcodes) != len(set(pcodes))
        all_prop = all(str(x).startswith('prop') for x in g['mtype2'].astype(str).values)
        rows.append(dict(ticket=ticket, placed_date=str(g['placed_date'].iloc[0]),
                         n_legs=len(g), n_games=len(set(evs)),
                         all_hit=float(np.min(hits)), prod_price=float(np.prod(prices)),
                         edge=float(np.min(hits) - np.prod(prices)),
                         same_player=same_p, all_prop=all_prop,
                         all_band=bool(((prices >= 0.80) & (prices <= 0.95)).all()),
                         game_key=str(evs[0]), fold=-1))
    t = pd.DataFrame(rows)
    if len(t):
        t['fold'] = -1
        disc_dates = t.loc[t['placed_date'] < HOLDOUT_START, 'placed_date'].values
        if len(disc_dates):
            fm = date_folds_center(disc_dates, 3)
            t['fold'] = t['placed_date'].map(fm).fillna(-1).astype(int)
    return t

t_all = build_tickets(r)
t_disc = t_all[t_all['placed_date'] < HOLDOUT_START].copy()
t_hold = t_all[t_all['placed_date'] >= HOLDOUT_START].copy()
ticket_masks = {
    'r3:ticket:all_multi_leg': lambda df: df['n_legs'] >= 2,
    'r3:ticket:same_game_only': lambda df: (df['n_games'] == 1) & (df['n_legs'] >= 2),
    'r3:ticket:cross_game': lambda df: (df['n_games'] > 1) & (df['n_legs'] >= 2),
    'r3:ticket:same_player_present': lambda df: df['same_player'] & (df['n_legs'] >= 2),
    'r3:ticket:all_band_80_95': lambda df: df['all_band'] & (df['n_legs'] >= 2),
    'r3:ticket:same_game_all_band': lambda df: df['all_band'] & (df['n_games'] == 1) & (df['n_legs'] >= 2),
    'r3:ticket:same_game_props_only': lambda df: df['all_prop'] & (df['n_games'] == 1) & (df['n_legs'] >= 2),
}
def ticket_row(rule, fn, df):
    x = df.loc[fn(df)].copy()
    n = len(x)
    base = dict(sport='NFL', universe='real_distinct', family='ticket_joint', rule=rule,
                hypothesis='ticket_all_hit_vs_price_product', min_n=10, min_games=5, min_fold_n=2,
                note='ticket-level all-hit minus product of leg prices; one obs per ticket')
    if n == 0:
        base.update(dict(n=0, n_games=0, n_dates=0, joint=np.nan, hit=np.nan, price=np.nan,
                         edge=np.nan, phi=np.nan, p=np.nan, fold_edges='{}', fold_pass='0/0',
                         fold_valid=0, fold_pass_n=0, direction='', tested=False))
        return base
    m, tstat, p = ttest_mean(x['edge'].values)
    games = x['game_key'].nunique(); dates = x['placed_date'].nunique()
    fe = {}; fn_ = {}
    for f, gf in x.groupby('fold'):
        if f >= 0:
            fn_[f] = len(gf); fe[f] = float(gf['edge'].mean())
    valid = [f for f in fe if fn_[f] >= 2]
    sign = 1 if m > 0 else (-1 if m < 0 else 0)
    fp_n = sum(1 for f in valid if (fe[f] > 0) == (sign > 0) and fe[f] != 0)
    base.update(dict(n=int(n), n_games=int(games), n_dates=int(dates),
                     joint=float(x['all_hit'].mean()), hit=float(x['all_hit'].mean()),
                     price=float(x['prod_price'].mean()), edge=float(m), phi=np.nan, p=float(p),
                     fold_edges=json.dumps({str(k): round(v, 4) for k, v in fe.items()}),
                     fold_pass=f'{fp_n}/{len(valid)}' if valid else '0/0', fold_valid=len(valid),
                     fold_pass_n=fp_n, direction='KEEP' if m > 0 else 'AVOID',
                     tested=bool(n >= 10 and games >= 5)))
    return base

for rule, fn in ticket_masks.items():
    ledger.append(ticket_row(rule, fn, t_disc))
    registry[rule] = ('ticket', fn)

# red-team concentration for R2 opponent rule (descriptive)
opp_disc = r_disc[r_disc['has_opponent'] == 1]
date_edges = {}
for d, g in opp_disc.groupby('placed_date'):
    date_edges[d] = (len(g), float(g['hit'].mean() - g['price'].mean()))
tot_n = len(opp_disc); tot_sum = float((opp_disc['hit'] - opp_disc['price']).sum())
loo = []
for d, (nn, ee) in date_edges.items():
    if tot_n - nn > 0:
        loo.append((tot_sum - ee * nn) / (tot_n - nn))
result_extra['real_distinct_opponent_redteam'] = {
    'discovery_n': tot_n, 'discovery_edge': tot_sum / tot_n if tot_n else None,
    'baseline_edge': float(r_disc['hit'].mean() - r_disc['price'].mean()),
    'complement_n': int((r_disc['has_opponent'] == 0).sum()),
    'complement_edge': float(r_disc.loc[r_disc['has_opponent'] == 0, 'hit'].mean() - r_disc.loc[r_disc['has_opponent'] == 0, 'price'].mean()),
    'n_dates': len(date_edges),
    'top_date': max(date_edges.items(), key=lambda kv: kv[1][0])[0] if date_edges else None,
    'top_date_share': max(v[0] for v in date_edges.values()) / tot_n if date_edges else None,
    'top_ticket_share': float(opp_disc['ticket'].value_counts().iloc[0] / tot_n) if tot_n else None,
    'top_ticket': str(opp_disc['ticket'].value_counts().index[0]) if tot_n else None,
    'loo_min': min(loo) if loo else None, 'loo_max': max(loo) if loo else None,
    'n_dates_negative': int(sum(1 for v in loo if v < 0)),
    'holdout_n': int(len(r_hold[r_hold['has_opponent'] == 1])),
    'holdout_edge': float(r_hold.loc[r_hold['has_opponent'] == 1, 'hit'].mean() - r_hold.loc[r_hold['has_opponent'] == 1, 'price'].mean()) if len(r_hold[r_hold['has_opponent'] == 1]) else None,
    'holdout_complement_n': int((r_hold['has_opponent'] == 0).sum()),
    'holdout_complement_edge': float(r_hold.loc[r_hold['has_opponent'] == 0, 'hit'].mean() - r_hold.loc[r_hold['has_opponent'] == 0, 'price'].mean()) if (r_hold['has_opponent'] == 0).any() else None,
}
log('real_distinct rows done')

# ================================================================ D) preholdout NFL
log('D: loading preholdout NFL')
pre_rows = []
with open(find_input('preholdout_nfl.jsonl')) as f:
    for line in f:
        pre_rows.append(json.loads(line))
P = pd.DataFrame(pre_rows)
P['ask_n'] = pd.to_numeric(P['ask'], errors='coerce')
P['hit'] = (P['result'].astype(str) == 'hit').astype(float)
tk = P['ticker'].astype(str).str.split('-')
P['_ev'] = tk.str[1]; P['_series'] = tk.str[0]; P['_tok2'] = tk.str[2]
prop_ser = P['_series'].str.contains('REC|RSH|PASS|TD|RECEPT', regex=True)
P['_player'] = np.where(prop_ser & P['_tok2'].notna(), P['_tok2'], '')
P['_player'] = P['_player'].fillna('')
P['_team'] = [parse_team(t2, ev) for t2, ev in zip(P['_tok2'], P['_ev'])]
def stat_group(m):
    m = str(m)
    if 'PASS' in m: return 'pass'
    if 'RSH' in m: return 'rush'
    if 'REC' in m: return 'rec'
    if 'TD' in m: return 'td'
    if 'TOTAL' in m: return 'game_total'
    if 'SPREAD' in m: return 'spread'
    if 'GAME' in m: return 'game_ml'
    return 'other'
P['_statg'] = P['market'].map(stat_group)
P['_prot'] = P['market'].astype(str).str.contains('PROT')
P['date_key'] = P['slate_date'].astype(str)
P['game_key'] = P['_ev'].astype(str)
P['fold'] = P['date_key'].map(date_folds_center(P['date_key'].values, 3)).fillna(-1).astype(int)
pre = P[P['date_key'] < HOLDOUT_START].copy()
log('preholdout NFL legs', len(pre), 'tickets', pre['tag'].nunique(), 'dates', pre['date_key'].min(), pre['date_key'].max())
pre_meta = {e: (e, str(gd)) for e, gd in pre.groupby('game_key')['date_key'].first().items()}
pre_fold_map = {e: int(pre.loc[pre['game_key'] == e, 'fold'].iloc[0]) for e in pre_meta}

pre_store = PairStore()
for tag, g in pre.groupby('tag', sort=False):
    rec = g.reset_index(drop=True)
    m = len(rec)
    if m < 2:
        continue
    ii, jj = np.triu_indices(m, 1)
    tkv = rec['ticker'].values
    same_tick = tkv[ii] == tkv[jj]
    same_p = (rec['_player'].values[ii] != '') & (rec['_player'].values[ii] == rec['_player'].values[jj])
    same_g = rec['_ev'].values[ii] == rec['_ev'].values[jj]
    same_s = rec['side'].values[ii] == rec['side'].values[jj]
    tm1 = rec['_team'].values[ii]; tm2 = rec['_team'].values[jj]
    both_tm = (tm1 != '') & (tm2 != '')
    same_t = both_tm & (tm1 == tm2)
    opp_t = both_tm & (tm1 != tm2)
    st1 = rec['_statg'].values[ii]; st2 = rec['_statg'].values[jj]
    ask1 = rec['ask_n'].values[ii]; ask2 = rec['ask_n'].values[jj]
    ok_ask = np.isfinite(ask1) & np.isfinite(ask2)
    h1 = rec['hit'].values[ii]; h2 = rec['hit'].values[jj]
    both = h1 * h2; aprod = ask1 * ask2
    rules = {
        'r3:pre:same_team_diff_player_opp_side': same_g & same_t & ~same_p & ~same_s & ~same_tick,
        'r3:pre:opponent_diff_player_same_side': same_g & opp_t & ~same_p & same_s & ~same_tick,
        'r3:pre:opponent_diff_player_opp_side': same_g & opp_t & ~same_p & ~same_s & ~same_tick,
        'r3:pre:same_game_cross_stat_same_side': same_g & ~same_p & same_s & ~same_tick & (st1 != st2),
        'r3:pre:same_game_cross_stat_opp_side': same_g & ~same_p & ~same_s & ~same_tick & (st1 != st2),
        'r3:pre:same_game_diff_player_same_side_price90': same_g & ~same_p & same_s & ~same_tick & (ask1 >= 0.90) & (ask2 >= 0.90),
        'r3:pre:pair_both_band_same_game_diff_player_same_side': same_g & ~same_p & same_s & ~same_tick & (ask1 >= 0.80) & (ask1 <= 0.95) & (ask2 >= 0.80) & (ask2 <= 0.95),
    }
    ev_arr = rec['_ev'].values[ii]
    for rule, mask in rules.items():
        mask = mask & ok_ask
        nn = int(mask.sum())
        if nn == 0:
            continue
        key = str(ev_arr[mask][0])
        pre_store.add_vec(rule, key, nn, both[mask], h1[mask], h2[mask], aprod[mask], np.zeros(nn))
pre_pairs = finalize_pairs(pre_store, 'real_preholdout', 'pair', pre_meta, pre_fold_map,
                           min_n=30, min_games=8, min_fold_n=5, price_key='aprod',
                           hypothesis='edge_vs_price_product')
ledger.extend(pre_pairs)

# preholdout triples (event-level dedupe; distinct players same side)
pre_tstore = TripleStore()
pre_uniq = pre.drop_duplicates('ticker').reset_index(drop=True)
for ev, g in pre_uniq.groupby('_ev', sort=False):
    for sdv in ['yes', 'no']:
        gs = g[g['side'].astype(str).str.lower() == sdv]
        if len(gs) < 3:
            continue
        mm = len(gs)
        comb = np.array(list(combinations(range(mm), 3)))
        pls = gs['_player'].values
        ok = (pls[comb[:, 0]] != '') & (pls[comb[:, 0]] != pls[comb[:, 1]]) & (pls[comb[:, 0]] != pls[comb[:, 2]]) & (pls[comb[:, 1]] != pls[comb[:, 2]])
        comb = comb[ok]
        if len(comb) == 0:
            continue
        hv = gs['hit'].values; av = gs['ask_n'].values; sg = gs['_statg'].values
        c0, c1, c2 = comb[:, 0], comb[:, 1], comb[:, 2]
        okask = np.isfinite(av[c0]) & np.isfinite(av[c1]) & np.isfinite(av[c2])
        cross = (sg[c0] != sg[c1]) | (sg[c0] != sg[c2]) | (sg[c1] != sg[c2])
        h1v, h2v, h3v = hv[c0], hv[c1], hv[c2]
        all3 = h1v * h2v * h3v
        apr = av[c0] * av[c1] * av[c2]
        base_ok = okask
        if base_ok.any():
            mk_ = base_ok
            pre_tstore.add_vec('r3:pre:tri_same_game_diff_player_same_side', str(ev), int(mk_.sum()),
                               all3[mk_], h1v[mk_], h2v[mk_], h3v[mk_], apr[mk_], np.zeros(int(mk_.sum())))
        cross_ok = okask & cross
        if cross_ok.any():
            mk_ = cross_ok
            pre_tstore.add_vec('r3:pre:tri_same_game_diff_player_cross_stat_same_side', str(ev), int(mk_.sum()),
                               all3[mk_], h1v[mk_], h2v[mk_], h3v[mk_], apr[mk_], np.zeros(int(mk_.sum())))
pre_tris = finalize_triples(pre_tstore, 'real_preholdout', 'triple', pre_meta, pre_fold_map,
                            min_n=30, min_games=8, min_fold_n=5, price_key='aprod',
                            hypothesis='triple_joint_vs_price_product')
ledger.extend(pre_tris)

# preholdout leg rules
for col in ['has_same_game_partner', 'has_same_game_diff_player', 'has_same_player_partner',
            'has_same_team_partner', 'has_same_game_partner_same_side', 'has_same_game_partner_opp_side',
            'has_teammate_partner', 'has_opponent_partner', 'has_diff_player_same_side',
            'has_opponent_diff_player_same_side']:
    pre[col] = False
for tag, g in pre.groupby('tag', sort=False):
    for i in g.index.values:
        me = pre.loc[i]
        others = g[g.index != i]
        if len(others) == 0:
            continue
        same_g = others[others['_ev'] == me['_ev']]
        if len(same_g) > 0:
            pre.at[i, 'has_same_game_partner'] = True
            dp = same_g[(same_g['_player'] != '') & (same_g['_player'] != me['_player'])]
            pre.at[i, 'has_same_game_diff_player'] = len(dp) > 0
            if me['_player'] != '':
                sp = same_g[same_g['_player'] == me['_player']]
                pre.at[i, 'has_same_player_partner'] = len(sp) > 0
            tm = same_g[(same_g['_team'] != '') & (same_g['_team'] == me['_team'])]
            pre.at[i, 'has_teammate_partner'] = len(tm) > 0
            pre.at[i, 'has_same_team_partner'] = len(tm) > 0
            op = same_g[(same_g['_team'] != '') & (same_g['_team'] != me['_team'])] if me['_team'] != '' else same_g[same_g['_team'] != '']
            pre.at[i, 'has_opponent_partner'] = len(op) > 0
            pre.at[i, 'has_same_game_partner_same_side'] = len(same_g[same_g['side'] == me['side']]) > 0
            pre.at[i, 'has_same_game_partner_opp_side'] = len(same_g[same_g['side'] != me['side']]) > 0
            dss = dp[dp['side'] == me['side']]
            pre.at[i, 'has_diff_player_same_side'] = len(dss) > 0
            if me['_team'] != '':
                odp = op[(op['_player'] != '') & (op['_player'] != me['_player'])]
            else:
                odp = op
            pre.at[i, 'has_opponent_diff_player_same_side'] = len(odp[odp['side'] == me['side']]) > 0
pre_band = pre[(pre['ask_n'] >= 0.80) & (pre['ask_n'] <= 0.95)].copy()
pre_band['price'] = pre_band['ask_n']
pre_band['fold'] = pre_band['date_key'].map(date_folds_center(pre_band['date_key'].values, 3)).fillna(-1).astype(int)
pre_band['game_key'] = pre_band['_ev']
pre_masks = {
    'r3:preleg:band_opponent_partner': pre_band['has_opponent_partner'],
    'r3:preleg:band_opponent_only_not_teammate': pre_band['has_opponent_partner'] & ~pre_band['has_teammate_partner'],
    'r3:preleg:band_teammate_only_not_opponent': pre_band['has_teammate_partner'] & ~pre_band['has_opponent_partner'],
    'r3:preleg:band_opponent_price90': pre_band['has_opponent_partner'] & (pre_band['ask_n'] >= 0.90),
    'r3:preleg:band_opponent_not_prot': pre_band['has_opponent_partner'] & ~pre_band['_prot'],
    'r3:preleg:band_opponent_props': pre_band['has_opponent_partner'] & pre_band['_statg'].isin(['rec', 'rush', 'pass', 'td']),
    'r3:preleg:band_opponent_diff_player_same_side': pre_band['has_opponent_diff_player_same_side'],
}
for rule, mask in pre_masks.items():
    row = leg_row(mask, pre_band, rule, 'real_preholdout', 'per_leg', price_col='price',
                  cluster_col='game_key', fold_col='fold', min_n=20, min_games=5, min_fold_n=3)
    ledger.append(row)
    registry[rule] = ('leg_pre', rule)
# DID relative to rest of band
add_did_row(ledger, 'r3:preleg:band_opponent_vs_band_rest_DID', pre_band,
            lambda df: df['has_opponent_partner'], lambda df: ~df['has_opponent_partner'],
            'real_preholdout', 'per_leg_did', cluster_col='game_key', fold_col='fold',
            min_n_t=20, min_n_c=20, min_games=5, min_fold_n=3,
            hypothesis='relative_edge_difference')
add_did_row(ledger, 'r3:preleg:band_teammate_vs_band_rest_DID', pre_band,
            lambda df: df['has_teammate_partner'], lambda df: ~df['has_teammate_partner'],
            'real_preholdout', 'per_leg_did', cluster_col='game_key', fold_col='fold',
            min_n_t=20, min_n_c=20, min_games=5, min_fold_n=3,
            hypothesis='relative_edge_difference')
log('preholdout rows done')

# ================================================================ E) receipts
log('E: parsing receipts')
recs = json.load(open(find_input('receipts_nfl.json')))
MONTHS = {'JAN': 1, 'FEB': 2, 'MAR': 3, 'APR': 4, 'MAY': 5, 'JUN': 6, 'JUL': 7, 'AUG': 8,
          'SEP': 9, 'OCT': 10, 'NOV': 11, 'DEC': 12}
def pdate_from_ticker(t):
    m = re.search(r'-(\d{2})([A-Z]{3})(\d{2})[A-Z0-9]+-', str(t))
    if not m:
        return None
    try:
        return f'20{m.group(1)}-{MONTHS[m.group(2)]:02d}-{int(m.group(3)):02d}'
    except Exception:
        return None
def leg_sport(l):
    s = str(l.get('sport') or '').lower()
    if s:
        return s
    t = str(l.get('ticker') or l.get('market_ticker') or l.get('event_ticker') or '').upper()
    return 'nfl' if 'NFL' in t else 'other'
def leg_ask_any(l):
    for key in ('side_ask', 'yes_ask', 'ask', 'live_ask', 'price'):
        v = l.get(key)
        if v is not None:
            try:
                v = float(v)
                if 0 < v < 1:
                    return v
            except Exception:
                pass
    if str(l.get('side', 'yes')).lower() == 'no':
        vb = l.get('yes_bid')
        if vb is not None:
            try:
                v = 1 - float(vb)
                if 0 < v < 1:
                    return v
            except Exception:
                pass
    return None
def leg_event(l):
    for key in ('event_ticker', 'game_key', 'game', 'event'):
        v = l.get(key)
        if v:
            return str(v)
    t = str(l.get('market_ticker') or l.get('ticker') or '')
    p = t.split('-')
    return p[1] if len(p) > 1 else t
def leg_player_code(l):
    for key in ('player', 'name'):
        v = l.get(key)
        if v:
            return str(v).strip().lower()
    p = str(l.get('market_ticker') or l.get('ticker') or '').split('-')
    if len(p) >= 3 and any(x in p[0].upper() for x in ['REC', 'RSH', 'PASS', 'TD', 'RUSH', 'RECEPT']):
        return p[2].upper()
    return ''

receipt_rows = []; posted = []
for d in recs:
    legs = d.get('legs')
    if not isinstance(legs, list):
        continue
    legs = [l for l in legs if isinstance(l, dict)]
    if len(legs) < 2 or d.get('posted_mult') is None:
        continue
    sp = [leg_sport(l) for l in legs]
    if 'nfl' not in sp:
        continue
    sd = d.get('slate_date')
    pd_ = d.get('placed_at') or d.get('placed') or d.get('ts_pt')
    pd_ = str(pd_)[:10] if pd_ and str(pd_)[:4].isdigit() else None
    td = [pdate_from_ticker(l.get('market_ticker') or l.get('ticker') or l.get('event_ticker')) for l in legs]
    td = [x for x in td if x]
    row_date = str(sd) if sd else (pd_ or (max(td) if td else None))
    hold = bool(row_date and row_date >= HOLDOUT_START)
    nfl_legs = [l for l, s in zip(legs, sp) if s == 'nfl']
    payout = d.get('payout') or d.get('max_payout') or d.get('contracts')
    cost = d.get('cost'); fee = d.get('fee')
    if cost is None and d.get('stake') is not None:
        fee_sum = None
        if isinstance(d.get('fills'), list) and d['fills']:
            try:
                fee_sum = sum(float(f.get('fee_cost') or 0) for f in d['fills'] if isinstance(f, dict))
            except Exception:
                fee_sum = None
        fee_use = fee if fee is not None else fee_sum
        if fee_use is not None:
            try:
                cost = float(d['stake']) - float(fee_use)
            except Exception:
                cost = None
    fill_mult = None
    try:
        if payout is not None and cost is not None and float(cost) > 0:
            fill_mult = float(payout) / float(cost)
        elif d.get('yes_price') is not None and float(d['yes_price']) > 0:
            fill_mult = 1.0 / float(d['yes_price'])
    except Exception:
        fill_mult = None
    pm = float(d['posted_mult'])
    ratio = fill_mult / pm if fill_mult else np.nan
    ev = [leg_event(l) for l in nfl_legs]
    pl = [leg_player_code(l) for l in nfl_legs]
    sg_pairs = sum(1 for i in range(len(ev)) for j in range(i + 1, len(ev)) if ev[i] and ev[i] == ev[j])
    sp_pairs = sum(1 for i in range(len(pl)) for j in range(i + 1, len(pl)) if pl[i] and pl[i] == pl[j])
    npairs = len(nfl_legs) * (len(nfl_legs) - 1) // 2
    ev_all = [leg_event(l) for l in legs]
    n_games = len(set(ev_all))
    receipt_rows.append(dict(ticket=str(d.get('id') or d.get('rfq_id')), row_date=row_date, holdout=hold,
                             n_legs=len(legs), n_nfl=len(nfl_legs), all_nfl=all(s == 'nfl' for s in sp),
                             frac_nfl=len(nfl_legs) / len(legs), n_games=n_games,
                             posted_mult=pm, fill_mult=fill_mult, ratio_raw=ratio,
                             has_same_game=bool(sg_pairs > 0), has_same_player=bool(sp_pairs > 0),
                             sg_pairs=sg_pairs, sp_pairs=sp_pairs, npairs=npairs,
                             sg_share=sg_pairs / npairs if npairs else 0.0,
                             sp_share=sp_pairs / npairs if npairs else 0.0))
    asks = [leg_ask_any(l) for l in legs]
    if all(x is not None for x in asks):
        prod = np.prod(asks)
        if prod > 0:
            posted.append((pm * prod, bool(sg_pairs > 0), bool(sp_pairs > 0)))
dfR = pd.DataFrame(receipt_rows)
log('receipts NFL', len(dfR), 'dates', dfR['row_date'].nunique(),
    'disc', int((~dfR['holdout']).sum()), 'hold', int(dfR['holdout'].sum()))
R_disc = dfR[~dfR['holdout'] & dfR['ratio_raw'].notna()].copy()
R_dec29 = dfR[(dfR['row_date'] == '2026-12-29') & dfR['ratio_raw'].notna()].copy()
R_dec28 = dfR[(dfR['row_date'] == '2026-12-28') & dfR['ratio_raw'].notna()].copy()
R_hold_all = dfR[dfR['holdout'] & dfR['ratio_raw'].notna()].copy()
result_extra['receipt_counts'] = {'total': int(len(dfR)), 'disc': int((~dfR['holdout']).sum()),
                                  'hold': int(dfR['holdout'].sum()),
                                  'ratio_disc': int(len(R_disc)), 'ratio_hold': int(len(R_hold_all)),
                                  'ratio_dec28': int(len(R_dec28)), 'ratio_dec29': int(len(R_dec29))}

if posted:
    pc = np.array([x[0] for x in posted])
    sg_only = np.array([x[1] for x in posted])
    sp_only = np.array([x[2] for x in posted])
    for rule, mask, label in [
        ('r3:receipts:posted_independent_product_all_anchor', np.ones(len(pc), bool), 'all'),
        ('r3:receipts:posted_independent_product_same_game_subset', sg_only, 'same_game'),
        ('r3:receipts:posted_independent_product_same_player_subset', sp_only, 'same_player'),
    ]:
        vals = pc[mask] if mask.any() else np.array([])
        ledger.append(dict(sport='NFL', universe='real_combo_receipts', family='pricing_descriptive',
                           rule=rule, hypothesis='posted_pricing_is_independent_product',
                           n=int(len(vals)), n_games=0, n_dates=int(dfR['row_date'].nunique()),
                           joint=np.nan, hit=np.nan, price=np.nan,
                           edge=float(np.median(vals)) if len(vals) else np.nan, phi=np.nan, p=np.nan,
                           fold_edges='{}', fold_pass='n/a', fold_valid=0, fold_pass_n=0,
                           direction='EXACT_INDEPENDENT_PRODUCT', min_n=0, min_games=0, min_fold_n=0,
                           tested=False,
                           note=(f'subset={label}; median={np.median(vals):.8f}; max_abs_dev={np.max(np.abs(vals-1)):.2e}; n={len(vals)}' if len(vals) else 'no rows')))

def add_ols_row(rule, cols, df, focal, family='pricing_regression', hypothesis='controlled_pricing_ratio',
                cluster_cols=None, note=''):
    df = df.copy()
    y = np.log(df['ratio_raw'].values.astype(float))
    X = np.column_stack([df[c].values.astype(float) for c in cols])
    if cluster_cols is None:
        beta, se, pv = ols_t(X, y)
    else:
        beta, se, pv = ols_cluster(X, y, df[cluster_cols].values)
    idx = cols.index(focal) + 1
    coef_txt = '; '.join(f'{c}={b:.3f}(se {s:.3f}, p {p:.3f})' for c, b, s, p in zip(cols, beta[1:], se[1:], pv[1:]))
    row = dict(sport='NFL', universe='real_combo_receipts', family=family,
               rule=rule, hypothesis=hypothesis, n=len(df),
               n_games=int(df['row_date'].nunique()), n_dates=int(df['row_date'].nunique()),
               joint=np.nan, hit=np.nan, price=np.nan, edge=float(beta[idx]),
               phi=np.nan, p=float(pv[idx]),
               fold_edges='{}', fold_pass='n/a', fold_valid=0, fold_pass_n=0,
               direction='NEG' if beta[idx] < 0 else 'POS',
               min_n=30, min_games=5, min_fold_n=0, tested=True,
               note=coef_txt + ('; ' + note if note else ''))
    ledger.append(row)
    return {'cols': cols, 'focal': focal, 'cluster': cluster_cols}

receipt_registry = {}
if len(R_disc) >= 15:
    R_disc = R_disc.copy()
    R_disc['log_n_legs'] = np.log(R_disc['n_legs'].astype(float))
    R_disc['has_same_game_f'] = R_disc['has_same_game'].astype(float)
    R_disc['has_same_player_f'] = R_disc['has_same_player'].astype(float)
    R_disc['sg_x_logn'] = R_disc['has_same_game_f'] * R_disc['log_n_legs']
    R_disc['sp_x_logn'] = R_disc['has_same_player_f'] * R_disc['log_n_legs']
    R_disc['sgshare_x_logn'] = R_disc['sg_share'] * R_disc['log_n_legs']
    specs = [
        ('r3:receipts:OLS_log_ratio:log_n_legs+has_same_game+sg_x_logn',
         ['log_n_legs', 'has_same_game_f', 'sg_x_logn'], 'sg_x_logn', 'pricing_regression'),
        ('r3:receipts:OLS_log_ratio:log_n_legs+has_same_player+sp_x_logn',
         ['log_n_legs', 'has_same_player_f', 'sp_x_logn'], 'sp_x_logn', 'pricing_regression'),
        ('r3:receipts:OLS_log_ratio:log_n_legs+n_games',
         ['log_n_legs', 'n_games'], 'n_games', 'pricing_regression'),
        ('r3:receipts:OLS_log_ratio:log_n_legs+has_same_game+n_games',
         ['log_n_legs', 'has_same_game_f', 'n_games'], 'n_games', 'pricing_regression'),
        ('r3:receipts:OLS_log_ratio:log_n_legs+has_same_game+has_same_player',
         ['log_n_legs', 'has_same_game_f', 'has_same_player_f'], 'has_same_game_f', 'pricing_regression'),
        ('r3:receipts:OLS_log_ratio:log_n_legs+sg_share+sgshare_x_logn',
         ['log_n_legs', 'sg_share', 'sgshare_x_logn'], 'sgshare_x_logn', 'pricing_regression'),
        ('r3:receipts:OLS_log_ratio:log_n_legs+frac_nfl',
         ['log_n_legs', 'frac_nfl'], 'frac_nfl', 'pricing_regression'),
    ]
    for rule, cols, focal, fam in specs:
        receipt_registry[rule] = add_ols_row(rule, cols, R_disc, focal, family=fam)
    # date-clustered inference variant (same model as R2 anchor model)
    rule = 'r3:receipts:OLS_date_cluster:log_n_legs+has_same_game'
    receipt_registry[rule] = add_ols_row(rule, ['log_n_legs', 'has_same_game_f'], R_disc,
                                         'has_same_game_f', family='pricing_regression_cluster',
                                         cluster_cols='row_date',
                                         note='SES clustered by row_date; new inference red-team')
    # subset means
    for rule, mask_col, label in [
        ('r3:receipts:log_ratio_below_0_same_game_subset', 'has_same_game', 'same_game'),
        ('r3:receipts:log_ratio_below_0_same_player_subset', 'has_same_player', 'same_player'),
    ]:
        sub = R_disc[R_disc[mask_col]].copy()
        n = len(sub)
        lr = np.log(sub['ratio_raw'].values.astype(float))
        if n >= 10:
            mean, tstat, p = ttest_mean(lr)
        else:
            mean, tstat, p = np.nan, np.nan, np.nan
        folds_dates = date_folds_center(R_disc['row_date'].values, 3)
        sub['fold'] = sub['row_date'].map(folds_dates).fillna(-1).astype(int)
        fe = {}; fn_ = {}
        for f, gf in sub.groupby('fold'):
            if f >= 0:
                fn_[f] = len(gf); fe[f] = float(np.log(gf['ratio_raw'].values.astype(float)).mean())
        valid = [f for f in fe if fn_[f] >= 5]
        sign = 1 if (mean == mean and mean > 0) else (-1 if (mean == mean and mean < 0) else 0)
        fp_n = sum(1 for f in valid if (fe[f] > 0) == (sign > 0) and fe[f] != 0)
        ledger.append(dict(sport='NFL', universe='real_combo_receipts', family='pricing_subset',
                           rule=rule, hypothesis='mean_log_fill_ratio_below_zero',
                           n=int(n), n_games=int(sub['row_date'].nunique()), n_dates=int(sub['row_date'].nunique()),
                           joint=np.nan, hit=np.nan, price=np.nan, edge=float(mean), phi=np.nan, p=float(p),
                           fold_edges=json.dumps({str(k): round(v, 4) for k, v in fe.items()}),
                           fold_pass=f'{fp_n}/{len(valid)}' if valid else '0/0', fold_valid=len(valid),
                           fold_pass_n=fp_n, direction='NEG' if (mean == mean and mean < 0) else 'POS',
                           min_n=20, min_games=5, min_fold_n=5, tested=bool(n >= 20 and sub['row_date'].nunique() >= 5),
                           note=f'subset={label}; mean_log_ratio; median_ratio={np.median(sub["ratio_raw"]):.4f}'))
        receipt_registry[rule] = {'subset': mask_col, 'type': 'subset_mean'}

# holdout estimates for frozen receipt qualified rules deferred after BH; compute holdout dataframe prep
R_hold_prep = R_hold_all.copy()
if len(R_hold_prep):
    R_hold_prep['log_n_legs'] = np.log(R_hold_prep['n_legs'].astype(float))
    R_hold_prep['has_same_game_f'] = R_hold_prep['has_same_game'].astype(float)
    R_hold_prep['has_same_player_f'] = R_hold_prep['has_same_player'].astype(float)
    R_hold_prep['sg_x_logn'] = R_hold_prep['has_same_game_f'] * R_hold_prep['log_n_legs']
    R_hold_prep['sp_x_logn'] = R_hold_prep['has_same_player_f'] * R_hold_prep['log_n_legs']
    R_hold_prep['sgshare_x_logn'] = R_hold_prep['sg_share'] * R_hold_prep['log_n_legs']

log('all discovery sections done; total ledger rows', len(ledger))

# ================================================================ BH + verdicts
L = pd.DataFrame(ledger)
for c in ['bh_pass', 'bonf_pass_10', 'bonf_pass_05']:
    L[c] = False
L['holdout_n'] = np.nan; L['holdout_hit'] = np.nan; L['holdout_price'] = np.nan
L['holdout_edge'] = np.nan; L['holdout_games'] = np.nan
L['holdout_note'] = ''
# restore anchor holdout fields (anchor not scored in the qualified loop)
anc = result_extra.get('anchor_r2_rule')
if anc is not None:
    am = (L['rule'] == 'r2:band_colleague_opponent')
    for k in ['holdout_n', 'holdout_hit', 'holdout_price', 'holdout_edge', 'holdout_games']:
        L.loc[am, k] = anc.get(k, np.nan)

new_tested = L[(L['tested'] == True) & L['p'].notna()].copy()
pvals = new_tested['p'].values.astype(float)
bh_pass, qadj = bh(pvals, q=0.10)
m = len(pvals)
bonf10 = 0.10 / m if m else np.nan
bonf05 = 0.05 / m if m else np.nan
L.loc[new_tested.index, 'bh_pass'] = bh_pass
L['q_bh'] = np.nan
L.loc[new_tested.index, 'q_bh'] = qadj
L.loc[new_tested.index, 'bonf_pass_10'] = new_tested['p'].values <= bonf10
L.loc[new_tested.index, 'bonf_pass_05'] = new_tested['p'].values <= bonf05
log('BH family m=', m, 'bh pass', int(bh_pass.sum()), 'bonf10', int((new_tested['p'].values <= bonf10).sum()))

# Holdout scoring for qualified real_distinct rules and receipt rules
for idx, row in L.iterrows():
    if not bool(row['tested']):
        continue
    rule = row['rule']; uni = row['universe']
    if uni == 'real_distinct':
        # discovery qualification for holdout scoring: BH pass and fold replication (>=2/2)
        fv = int(row['fold_valid']) if pd.notna(row['fold_valid']) else 0
        fpn = int(row['fold_pass_n']) if pd.notna(row['fold_pass_n']) else 0
        qualified = bool(row['bh_pass']) and (fv >= 2 and fpn >= min(2, fv))
        if not qualified:
            continue
        ent = registry.get(rule)
        if ent is None:
            continue
        kind = ent[0]
        if kind == 'leg':
            fn = ent[1]; pc = ent[2]
            x = r_hold.loc[fn(r_hold)]
            n = len(x)
            if n > 0:
                hit = float(x['hit'].mean()); price = float(x[pc].mean()); edge = hit - price
                games = int(x['game_key'].nunique())
            else:
                hit = price = edge = np.nan; games = 0
            L.at[idx, 'holdout_n'] = n; L.at[idx, 'holdout_hit'] = hit
            L.at[idx, 'holdout_price'] = price; L.at[idx, 'holdout_edge'] = edge
            L.at[idx, 'holdout_games'] = games
        elif kind == 'did':
            _, _, hdf, fnt, fnc = ent
            mt = fnt(hdf); mc = fnc(hdf)
            n = int(mt.sum() + mc.sum())
            if mt.sum() > 0 and mc.sum() > 0:
                dd = hdf['hit'].astype(float) - hdf['price'].astype(float)
                edge = float(dd[mt].mean() - dd[mc].mean())
            else:
                edge = np.nan
            L.at[idx, 'holdout_n'] = n; L.at[idx, 'holdout_edge'] = edge
            L.at[idx, 'holdout_games'] = int(hdf.loc[mt | mc, 'game_key'].nunique()) if n else 0
            L.at[idx, 'holdout_note'] = f'holdout_treated={int(mt.sum())}; holdout_control={int(mc.sum())}'
        elif kind == 'paired':
            fn = ent[1]
            res = fn(r_hold)
            n = len(res)
            if n > 0:
                edge = float(res['resid'].mean())
                games = int(res['game_key'].nunique())
            else:
                edge = np.nan; games = 0
            L.at[idx, 'holdout_n'] = n; L.at[idx, 'holdout_edge'] = edge
            L.at[idx, 'holdout_games'] = games
        elif kind == 'ticket':
            fn = ent[1]
            x = t_hold.loc[fn(t_hold)].copy()
            n = len(x)
            if n > 0:
                L.at[idx, 'holdout_n'] = n
                L.at[idx, 'holdout_hit'] = float(x['all_hit'].mean())
                L.at[idx, 'holdout_price'] = float(x['prod_price'].mean())
                L.at[idx, 'holdout_edge'] = float(x['edge'].mean())
                L.at[idx, 'holdout_games'] = int(x['game_key'].nunique())
            else:
                L.at[idx, 'holdout_n'] = 0; L.at[idx, 'holdout_games'] = 0
    elif uni == 'real_combo_receipts':
        if row['family'] not in ('pricing_regression', 'pricing_regression_cluster', 'pricing_subset'):
            continue
        qualified = bool(row['bh_pass']) and int(row['n']) >= int(row['min_n'])
        if not qualified:
            continue
        spec = receipt_registry.get(rule)
        if spec is None or len(R_hold_prep) == 0:
            continue
        if spec.get('type') == 'subset_mean':
            sub = R_hold_prep[R_hold_prep[spec['subset']]].copy()
            n = len(sub)
            if n > 0:
                lr = np.log(sub['ratio_raw'].values.astype(float))
                mean, tstat, p = ttest_mean(lr)
                L.at[idx, 'holdout_n'] = n
                L.at[idx, 'holdout_edge'] = float(mean)
                L.at[idx, 'holdout_note'] = f'holdout_n={n}; mean_log_ratio'
                L.at[idx, 'holdout_games'] = int(sub['row_date'].nunique())
            else:
                L.at[idx, 'holdout_n'] = 0
        else:
            cols = spec['cols']; focal = spec['focal']
            # build required interaction cols if missing
            R_hold_prep['has_same_game_f'] = R_hold_prep['has_same_game'].astype(float)
            R_hold_prep['has_same_player_f'] = R_hold_prep['has_same_player'].astype(float)
            R_hold_prep['sg_x_logn'] = R_hold_prep['has_same_game_f'] * R_hold_prep['log_n_legs']
            R_hold_prep['sp_x_logn'] = R_hold_prep['has_same_player_f'] * R_hold_prep['log_n_legs']
            R_hold_prep['sgshare_x_logn'] = R_hold_prep['sg_share'] * R_hold_prep['log_n_legs']
            X = np.column_stack([R_hold_prep[c].values.astype(float) for c in cols])
            y = np.log(R_hold_prep['ratio_raw'].values.astype(float))
            Xd = np.column_stack([np.ones(len(y)), X])
            L.at[idx, 'holdout_n'] = len(y)
            L.at[idx, 'holdout_games'] = int(R_hold_prep['row_date'].nunique())
            min_group = min(int((R_hold_prep['has_same_game_f'] == 1).sum()),
                            int((R_hold_prep['has_same_game_f'] == 0).sum()))
            if np.linalg.matrix_rank(Xd) < Xd.shape[1]:
                L.at[idx, 'holdout_note'] = 'holdout design rank deficient; not estimable'
            else:
                beta, se, pv = ols_t(X, y)
                fidx = cols.index(focal) + 1
                L.at[idx, 'holdout_edge'] = float(beta[fidx])
                L.at[idx, 'holdout_note'] = f'holdout_focal_coef={beta[fidx]:.4f}; holdout_p={pv[fidx]:.4f}; min_sg_group={min_group}'
                if 'x_logn' in focal and min_group < 5:
                    L.at[idx, 'holdout_note'] += '; interaction group support <5 -> insufficient'

log('holdout scoring done')

# Verdicts
def same_sign(a, b):
    if not (np.isfinite(a) and np.isfinite(b)):
        return False
    return (a > 0 and b > 0) or (a < 0 and b < 0)

verdicts = []
reasons = []
for idx, row in L.iterrows():
    fam = row['family']; uni = row['universe']
    if fam in ('pricing_descriptive',) or row['rule'] in ('r2:band_colleague_opponent', 'r3:receipts:posted_independent_product_all_anchor'):
        verdicts.append('DESCRIPTIVE' if fam == 'pricing_descriptive' else 'ANCHOR')
        reasons.append('descriptive/anchor (not a new hypothesis test)')
        continue
    if not bool(row['tested']):
        n = int(row['n']) if pd.notna(row['n']) else 0
        g = int(row['n_games']) if pd.notna(row['n_games']) else 0
        mn = int(row['min_n']) if pd.notna(row['min_n']) else 0
        mg = int(row['min_games']) if pd.notna(row['min_games']) else 0
        if n < mn or g < mg:
            verdicts.append('INCONCLUSIVE'); reasons.append(f'small discovery n/games (n={n}, games={g})')
        else:
            verdicts.append('INCONCLUSIVE'); reasons.append('not tested')
        continue
    bhpass = bool(row['bh_pass'])
    fv = int(row['fold_valid']) if pd.notna(row['fold_valid']) else 0
    fpn = int(row['fold_pass_n']) if pd.notna(row['fold_pass_n']) else 0
    if uni == 'real_combo_receipts':
        disc_ok = bhpass and int(row['n']) >= int(row['min_n'])
        fold_note = 'receipt regression (no date-fold requirement)'
    else:
        fold_ok = (fv >= 2 and fpn >= min(2, fv))
        disc_ok = bhpass and fold_ok
        fold_note = f'folds {row["fold_pass"]}'
    if not disc_ok:
        if not bhpass:
            verdicts.append('NOT CONFIRMED'); reasons.append('discovery BH_fail')
        else:
            verdicts.append('NOT CONFIRMED'); reasons.append(f'discovery {fold_note} unstable')
        continue
    # discovery qualified -> check holdout
    if uni in ('real_distinct', 'real_combo_receipts'):
        hn = row['holdout_n']
        hn = 0 if pd.isna(hn) else int(hn)
        he = row['holdout_edge']
        if hn == 0:
            verdicts.append('INCONCLUSIVE'); reasons.append('qualified; no holdout rows')
        elif hn < 10:
            verdicts.append('INCONCLUSIVE'); reasons.append(f'qualified; holdout n<10 (n={hn})')
        elif same_sign(float(row['edge']), float(he)) if pd.notna(he) else False:
            note = row['holdout_note']
            if isinstance(note, str) and 'insufficient' in note:
                verdicts.append('INCONCLUSIVE'); reasons.append('qualified; holdout insufficient/not estimable')
            else:
                games_h = int(row['holdout_games']) if pd.notna(row['holdout_games']) else 0
                verdicts.append('CONFIRMED'); reasons.append(f'sign only; holdout n={hn}, games={games_h}')
        else:
            verdicts.append('NOT CONFIRMED'); reasons.append('holdout sign flip')
    else:
        verdicts.append('INCONCLUSIVE'); reasons.append('qualified; no holdout coverage in extract')
L['verdict'] = verdicts
L['verdict_reason'] = reasons
L['q_bh'] = L.get('q_bh', np.nan)

# summaries
verdict_counts = L['verdict'].value_counts().to_dict()
by_universe = L.groupby('universe').size().to_dict()
tested_new = L[(L['tested'] == True)]
summary = {
    'sport': 'NFL only',
    'n_rows': int(len(L)),
    'n_tested_new': int(m),
    'bh_q10_pass': int(bh_pass.sum()),
    'bonf_10_alpha': bonf10,
    'bonf_05_alpha': bonf05,
    'bonf_10_pass': int((tested_new['bonf_pass_10'] == True).sum()),
    'bonf_05_pass': int((tested_new['bonf_pass_05'] == True).sum()),
    'verdicts': verdict_counts,
    'by_universe': by_universe,
    'tested_by_universe': tested_new['universe'].value_counts().to_dict(),
    'family_counts': tested_new['family'].value_counts().to_dict(),
    'holdout_counts': result_extra.get('receipt_counts', {}),
    'fs_rows': int(len(fs)),
    'kalshi_rows': int(len(k)),
    'real_band_disc': int(len(r_disc)),
    'real_band_hold': int(len(r_hold)),
    'preholdout_legs': int(len(pre)),
    'have_scipy': HAVE_SCIPY,
}
res = {'summary': summary, 'extra': result_extra}
with open(OUT_DIR / 'gb200_028_r3_result.json', 'w') as f:
    json.dump(res, f, indent=1, default=lambda o: None)
L.to_csv(OUT_DIR / 'gb200_028_r3_ledger.csv', index=False)
with open(OUT_DIR / 'gb200_028_r3_ledger.jsonl', 'w') as f:
    for rec in L.to_dict('records'):
        f.write(json.dumps(rec, default=lambda o: None) + '\n')
log('SUMMARY', json.dumps(summary)[:2000])
log('DONE')
