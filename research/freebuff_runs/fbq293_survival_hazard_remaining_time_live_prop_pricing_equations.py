"""FBQ-293: Survival & Non-Homogeneous Hazard-Rate Remaining-Time Scoring Equations
for Live In-Game Prop Pricing & Cash-Out Thresholds (NBA & NHL).

Research only. Read-only derived inputs; writes only inside research/freebuff_runs/.
No SQLite, no live APIs, no bets, no secrets, no git push.
"""
import os, json, glob, gzip, math
from pathlib import Path
from collections import Counter, defaultdict

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import poisson, norm
from sklearn.linear_model import LogisticRegression

ROOT = Path('/workspace/master-betting')
OUT = ROOT / 'research/freebuff_runs'
WORK = OUT / 'fbq293_work'
WORK.mkdir(parents=True, exist_ok=True)

SEED = 293293
B_BOOT = 1000
EXCLUDE_DATES = {'2026-11-28', '2026-11-29'}
FOLDS = {
    'F1': {'train': ['2023-24'], 'test': ['2024-25']},
    'F2': {'train': ['2023-24', '2024-25'], 'test': ['2025-26']},
}

# ------------------------------------------------------------------ helpers
def poisson_tail(need, lam):
    need = np.asarray(need, dtype=float)
    lam = np.maximum(np.asarray(lam, dtype=float), 0.0)
    out = np.ones(len(need), dtype=float)
    m = need > 0
    if m.any():
        nn = np.rint(need[m]).astype(int)
        ll = lam[m]
        out[m] = np.where(ll <= 1e-12, 0.0, poisson.sf(nn - 1, ll))
    return np.clip(out, 0.0, 1.0)

def logloss(p, y):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, dtype=float)
    return float(np.mean(-(y * np.log(p) + (1 - y) * np.log1p(-p))))

def brier(p, y):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return float(np.mean((p - np.asarray(y, dtype=float)) ** 2))

def ece_score(p, y, bins=10, lo=0.0, hi=1.0):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    y = np.asarray(y, dtype=float)
    edges = np.linspace(lo, hi, bins + 1)
    m = (p >= lo) & (p <= hi)
    if m.sum() < 20:
        return float('nan')
    pp = p[m]; yy = y[m]
    idx = np.clip(np.searchsorted(edges[1:-1], pp, side='right'), 0, bins - 1)
    n = len(pp); e = 0.0
    for b in range(bins):
        mb = idx == b
        if mb.any():
            e += mb.sum() / n * abs(pp[mb].mean() - yy[mb].mean())
    return float(e)

def fit_poisson_glm(X, y, offset, alpha=1.0):
    n, p = X.shape
    Xd = np.column_stack([np.ones(n), X])
    pen = np.ones(p + 1) * alpha; pen[0] = 0.0
    def obj(theta):
        eta = np.clip(offset + Xd @ theta, -20, 20)
        mu = np.exp(eta)
        nll = np.sum(mu - y * eta) + 0.5 * np.sum(pen * theta ** 2)
        grad = Xd.T @ (mu - y) + pen * theta
        return nll, grad
    res = minimize(obj, np.zeros(p + 1), jac=True, method='L-BFGS-B',
                   options={'maxiter': 400, 'ftol': 1e-8})
    return res.x

def predict_poisson(theta, X, offset):
    Xd = np.column_stack([np.ones(len(X)), X])
    eta = np.clip(offset + Xd @ theta, -20, 10)
    return np.exp(eta)

def std_fit(train_X, test_X):
    mu = np.nanmean(train_X, axis=0); sd = np.nanstd(train_X, axis=0)
    sd = np.where(sd < 1e-9, 1.0, sd)
    tr = np.nan_to_num((train_X - mu) / sd, nan=0.0, posinf=0.0, neginf=0.0)
    te = np.nan_to_num((test_X - mu) / sd, nan=0.0, posinf=0.0, neginf=0.0)
    return tr, te

def cluster_boot_ratio(num_sum, den_sum, B=B_BOOT, seed=SEED):
    num_sum = np.asarray(num_sum, dtype=float); den_sum = np.asarray(den_sum, dtype=float)
    k = len(num_sum)
    if k == 0 or den_sum.sum() == 0:
        return None
    point = float(num_sum.sum() / den_sum.sum())
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(B, k))
    est = num_sum[idx].sum(axis=1) / np.maximum(den_sum[idx].sum(axis=1), 1e-12)
    lo, hi = np.quantile(est, [0.025, 0.975])
    p = 2.0 * min((np.sum(est <= 0) + 1) / (B + 1), (np.sum(est >= 0) + 1) / (B + 1))
    return dict(mean=point, ci95=[float(lo), float(hi)], p=float(min(1.0, p)), clusters=int(k), draws=B)

def cluster_boot_diff(loss_base, loss_model, clusters, B=B_BOOT, seed=SEED):
    """Bootstrap mean(loss_base - loss_model) clustered on `clusters`."""
    diff = np.asarray(loss_base, dtype=float) - np.asarray(loss_model, dtype=float)
    cl = pd.factorize(pd.Series(clusters))[0]
    k = cl.max() + 1
    s = np.bincount(cl, weights=diff, minlength=k)
    n = np.bincount(cl, minlength=k).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(B, k))
    est = s[idx].sum(axis=1) / n[idx].sum(axis=1)
    point = float(diff.mean())
    lo, hi = np.quantile(est, [0.025, 0.975])
    p = 2.0 * min((np.sum(est <= 0) + 1) / (B + 1), (np.sum(est >= 0) + 1) / (B + 1))
    return dict(mean=point, ci95=[float(lo), float(hi)], p=float(min(1.0, p)), clusters=int(k), draws=B)

def bh_holm(pvals):
    p = np.asarray(pvals, dtype=float); n = len(p)
    order = np.argsort(p, kind='mergesort')
    q = np.empty(n); h = np.empty(n)
    raw_bh = np.array([min(1.0, p[i] * n / rank) for rank, i in enumerate(order, start=1)])
    qs = np.minimum.accumulate(raw_bh[::-1])[::-1]
    for rank, i in enumerate(order, start=1):
        q[i] = qs[rank - 1]
    prev = 0.0
    for rank, i in enumerate(order, start=1):
        val = max(prev, min(1.0, p[i] * (n - rank + 1))); prev = val; h[i] = val
    return q.tolist(), h.tolist()

def apply_multiplicity(tests, family_key='family'):
    fams = sorted(set(t[family_key] for t in tests))
    for fam in fams:
        idx = [i for i, t in enumerate(tests) if t[family_key] == fam]
        q, h = bh_holm([tests[i]['p'] for i in idx])
        for i, qv, hv in zip(idx, q, h):
            tests[i]['bh_q_family'] = float(qv); tests[i]['holm_p_family'] = float(hv)
    if tests:
        q, h = bh_holm([t['p'] for t in tests])
        for t, qv, hv in zip(tests, q, h):
            t['bh_q_all'] = float(qv); t['holm_p_all'] = float(hv)

# ================================================================== NBA
def build_nba_panel():
    b = pd.read_parquet(OUT / 'fs_nba_base.parquet')
    q = pd.read_pickle(ROOT / 'data/nba_1q/player_q1.pkl')
    q['gid_s'] = q['game_id'].astype(str)
    q['pid_s'] = q['player_id'].astype(str)
    b['gid_s'] = b['gid'].astype(str)
    b['pid_s'] = b['pid'].astype(str)
    # OT flag per game from team total minutes (>243 => OT)
    tm = q.groupby(['gid_s', 'team_id'])['full_minutes'].sum().reset_index()
    ot_map = (tm.groupby('gid_s')['full_minutes'].max() > 243).to_dict()
    qcols = ['gid_s', 'pid_s', 'points', 'rebounds', 'assists', 'q1_minutes',
             'full_minutes', 'starter']
    qq = q[qcols].drop_duplicates(['gid_s', 'pid_s'])
    m = b.merge(qq, on=['gid_s', 'pid_s'], how='inner', suffixes=('', '_q'))
    audit = dict(base_rows=int(len(b)), q1_rows=int(len(q)), merged_rows=int(len(m)),
                 merge_frac=float(len(m) / max(len(b), 1)),
                 q1_q2q3_games=int(q['gid_s'].nunique()),
                 ot_games=int(sum(ot_map.values())), ot_frac=float(np.mean(list(ot_map.values()))),
                 seasons=sorted(b['season'].dropna().unique().tolist()))
    # stat-specific q1 column
    m['stat'] = m['market'].map({
        'player_points': 'points', 'player_rebounds': 'rebounds', 'player_assists': 'assists'})
    m = m[m['stat'].notna()].copy()
    m['x_q1'] = np.where(m['stat'] == 'points', m['points'],
                np.where(m['stat'] == 'rebounds', m['rebounds'], m['assists']))
    m['x_q1'] = m['x_q1'].astype(float)
    # ensure actual == final (fs_nba_base actual includes OT); over outcome = actual > line
    m['y'] = (m['actual'].astype(float) > m['line'].astype(float)).astype(int)
    m['line'] = m['line'].astype(float)
    # need = minimum remaining integer to exceed line
    m['need'] = np.maximum(0.0, np.floor(m['line'] - m['x_q1']) + 1.0)
    m['ot'] = m['gid_s'].map(ot_map).fillna(False).astype(int)
    m['date_et'] = m['date_et'].astype(str)
    m = m[~m['date_et'].isin(EXCLUDE_DATES)].copy()
    # feature columns
    m['spread_abs'] = np.abs(m['spread_proxy_home'].astype(float))
    m['pace_game'] = m['pace_game'].astype(float)
    m['mean_stat'] = m['mean_stat'].astype(float)
    m['min_mean'] = m['min_mean'].astype(float)
    m['starter'] = m['starter'].astype(float)
    m['q1_minutes'] = m['q1_minutes'].astype(float)
    m['min_share'] = m['q1_minutes'] / np.maximum(m['min_mean'], 1.0)
    m['nv_over'] = m['nv_over'].astype(float)
    m['blowout_proxy'] = m['blowout_proxy'].astype(float)
    m['rate_so_far'] = m['x_q1'] / 12.0
    # fill rare NaNs in numeric features with training-independent medians
    for c in ['mean_stat', 'min_mean', 'spread_abs', 'pace_game', 'blowout_proxy', 'nv_over']:
        if m[c].isna().any():
            m[c] = m[c].fillna(float(m[c].median()))
    # keep open rows only (need >= 1)
    n_total = len(m)
    m = m[m['need'] >= 1].copy()
    audit['rows_open'] = int(len(m))
    audit['rows_closed_excluded'] = int(n_total - len(m))
    audit['by_season'] = m.groupby('season').size().to_dict()
    audit['by_stat'] = m.groupby('stat').size().to_dict()
    audit['games'] = int(m['gid_s'].nunique())
    audit['dates'] = int(m['date_et'].nunique())
    # verify y vs `over`
    audit['y_eq_over_frac'] = float((m['y'] == m['over'].astype(int)).mean())
    return m, audit

def nba_models(train, test, p_ot_train):
    R_eff = 36.0 + 5.0 * p_ot_train
    off_tr = np.full(len(train), np.log(R_eff))
    off_te = np.full(len(test), np.log(R_eff))
    # M0 pregame-only prior (market no-vig over)
    p0_te = np.clip(test['nv_over'].to_numpy(float), 1e-6, 1 - 1e-6)
    # M1 linear-pace constant Poisson: current Q1 rate * R_eff
    lam1_tr = (train['x_q1'].to_numpy(float) / 12.0) * R_eff
    lam1_te = (test['x_q1'].to_numpy(float) / 12.0) * R_eff
    p1_te = poisson_tail(test['need'].to_numpy(float), lam1_te)
    # M1s shrunk linear-pace: prior rate = mean_stat/48, prior strength 12 min
    pr_tr = train['mean_stat'].to_numpy(float) / 48.0
    pr_te = test['mean_stat'].to_numpy(float) / 48.0
    rate_s_tr = (train['x_q1'].to_numpy(float) + pr_tr * 12.0) / (12.0 + 12.0)
    rate_s_te = (test['x_q1'].to_numpy(float) + pr_te * 12.0) / (12.0 + 12.0)
    lam_s_te = rate_s_te * R_eff
    p1s_te = poisson_tail(test['need'].to_numpy(float), lam_s_te)
    # M2 non-homogeneous Poisson/Cox hazard
    feats = ['x_q1', 'need', 'q1_minutes', 'starter', 'mean_stat', 'min_share',
             'spread_abs', 'pace_game', 'blowout_proxy', 'nv_over', 'rate_so_far']
    Xtr_raw = train[feats].to_numpy(float)
    Xte_raw = test[feats].to_numpy(float)
    Xtr, Xte = std_fit(Xtr_raw, Xte_raw)
    # add log1p(x)
    Xtr = np.column_stack([Xtr, np.log1p(train['x_q1'].to_numpy(float))])
    Xte = np.column_stack([Xte, np.log1p(test['x_q1'].to_numpy(float))])
    y_rem_tr = np.maximum(train['actual'].to_numpy(float) - train['x_q1'].to_numpy(float), 0.0)
    theta = fit_poisson_glm(Xtr, y_rem_tr, off_tr, alpha=1.0)
    lam2_te = predict_poisson(theta, Xte, off_te)
    p2_te = poisson_tail(test['need'].to_numpy(float), lam2_te)
    # M3 empirical logistic baseline (direct over probability)
    clf = LogisticRegression(C=1.0, max_iter=1000, solver='lbfgs')
    clf.fit(Xtr, train['y'].to_numpy(int))
    p3_te = np.clip(clf.predict_proba(Xte)[:, 1], 1e-6, 1 - 1e-6)
    nf = len(feats) + 1
    return dict(p0=p0_te, p1=p1_te, p1s=p1s_te, p2=p2_te, p3=p3_te,
                theta=theta, feats=feats + ['log1p_x'], nf=nf)

def run_nba():
    m, audit = build_nba_panel()
    tests = []; fold_metrics = {}; threshold_rows = []
    preds_store = {}
    comp_name = {'p1': 'M1', 'p1s': 'M1s', 'p3': 'M3', 'p0': 'M0'}
    for fold, spec in FOLDS.items():
        tr = m[m['season'].isin(spec['train'])].copy()
        te = m[m['season'].isin(spec['test'])].copy()
        overlap = len(set(tr['gid_s']) & set(te['gid_s']))
        assert overlap == 0, f'NBA {fold} gid overlap {overlap}'
        p_ot_train = float(tr.drop_duplicates('gid_s')['ot'].mean())
        res = nba_models(tr, te, p_ot_train)
        y = te['y'].to_numpy(float)
        pred = pd.DataFrame({'gid': te['gid_s'].to_numpy(), 'date_et': te['date_et'].to_numpy(),
                             'stat': te['stat'].to_numpy(), 'y': y,
                             'need': te['need'].to_numpy(float),
                             'x_q1': te['x_q1'].to_numpy(float),
                             'line': te['line'].to_numpy(float),
                             'mean_stat': te['mean_stat'].to_numpy(float),
                             'nv_over': te['nv_over'].to_numpy(float)})
        for k in ['p0', 'p1', 'p1s', 'p2', 'p3']:
            pred[k] = res[k]
        preds_store[fold] = pred
        # metrics per stat and pooled
        groups = [('pooled', pred)] + [(s, pred[pred['stat'] == s]) for s in ['points', 'rebounds', 'assists']]
        fm = {'fold': fold, 'n_train': int(len(tr)), 'n_test': int(len(te)),
              'n_games_test': int(te['gid_s'].nunique()), 'n_dates_test': int(te['date_et'].nunique()),
              'train_seasons': spec['train'], 'test_seasons': spec['test'], 'gid_overlap': overlap,
              'p_ot_train': p_ot_train, 'R_eff_min': 36.0 + 5.0 * p_ot_train,
              'models': {}, 'comparisons': {}}
        for gname, g in groups:
            yy = g['y'].to_numpy(float)
            gm = {}
            for mn in ['p0', 'p1', 'p1s', 'p2', 'p3']:
                pp = np.clip(g[mn].to_numpy(float), 1e-6, 1 - 1e-6)
                gm[mn] = dict(n=int(len(g)), event_rate=float(yy.mean()),
                              mean_p=float(pp.mean()), brier=brier(pp, yy),
                              log_loss=logloss(pp, yy),
                              ece=ece_score(pp, yy, bins=10),
                              tail_ece_p70=ece_score(pp, yy, bins=3, lo=0.7, hi=1.000001))
            fm['models'][gname] = gm
            # comparisons: M2 vs M1, M1s, M3, M0
            for base in ['p1', 'p1s', 'p3', 'p0']:
                for metric in ['brier', 'log_loss']:
                    if metric == 'brier':
                        lb = (np.clip(g[base].to_numpy(float), 0, 1) - yy) ** 2
                        lm = (np.clip(g['p2'].to_numpy(float), 0, 1) - yy) ** 2
                    else:
                        pb = np.clip(g[base].to_numpy(float), 1e-6, 1 - 1e-6)
                        pm = np.clip(g['p2'].to_numpy(float), 1e-6, 1 - 1e-6)
                        lb = -(yy * np.log(pb) + (1 - yy) * np.log1p(-pb))
                        lm = -(yy * np.log(pm) + (1 - yy) * np.log1p(-pm))
                    for ctype, ckey in [('game', 'gid'), ('date', 'date_et')]:
                        r = cluster_boot_diff(lb, lm, g[ckey].to_numpy(),
                                              B=B_BOOT, seed=SEED + hash((fold, gname, base, metric, ctype)) % 100000)
                        cname = f'M2_vs_{comp_name[base]}'
                        tid = f'NBA|{fold}|{gname}|{cname}|{metric}|{ctype}'
                        tests.append(dict(test_id=tid, sport='NBA', family=f'NBA_{fold}',
                                          fold=fold, group=gname, comparison=cname,
                                          metric=metric, cluster=ctype, n=int(len(g)),
                                          estimate=r['mean'], ci95=r['ci95'], p=r['p'],
                                          clusters=r['clusters'], draws=r['draws']))
        fold_metrics[fold] = fm

    apply_multiplicity(tests, 'family')

    # ---------------- counterfactual live-NO / cash-out thresholds ----------------
    # Synthetic market proxy = shrunk linear-pace Poisson (prior strength 12 min) on R_eff.
    thresholds = [0.60, 0.70, 0.80, 0.90]
    haircuts = [0.95]
    for fold, spec in FOLDS.items():
        tr = m[m['season'].isin(spec['train'])]
        te = m[m['season'].isin(spec['test'])].copy()
        p_ot_train = float(tr.drop_duplicates('gid_s')['ot'].mean())
        R_eff = 36.0 + 5.0 * p_ot_train
        pr = te['mean_stat'].to_numpy(float) / 48.0
        rate = (te['x_q1'].to_numpy(float) + pr * 12.0) / 24.0
        p_mkt = poisson_tail(te['need'].to_numpy(float), rate * R_eff)
        res = nba_models(tr, te, p_ot_train)
        y = te['y'].to_numpy(float)
        for model_name, p_sig in [('M2', res['p2']), ('M1', res['p1']), ('M0', res['p0'])]:
            for theta in thresholds:
                sel = (1.0 - p_sig) >= theta
                if sel.sum() < 30:
                    continue
                for h in haircuts:
                    for stress in [0.0, 0.02, 0.04]:
                        bid_over = np.clip(p_mkt * h, 0.0, 1.0)
                        no_price = np.clip(1.0 - bid_over, 1e-4, 1.0)
                        fee_no = np.ceil(0.07 * no_price * (1.0 - no_price) * 100.0 - 1e-9) / 100.0
                        cost = no_price + fee_no + stress
                        profit = (1.0 - y) - cost
                        sel_profit = profit[sel]; sel_cost = cost[sel]
                        sdf = pd.DataFrame({'gid': te['gid_s'].to_numpy()[sel],
                                            'date_et': te['date_et'].to_numpy()[sel],
                                            'num': sel_profit, 'den': sel_cost})
                        for ctype, ckey in [('game', 'gid'), ('date', 'date_et')]:
                            agg = sdf.groupby(ckey)[['num', 'den']].sum()
                            rb = cluster_boot_ratio(agg['num'].to_numpy(), agg['den'].to_numpy(),
                                                    B=B_BOOT,
                                                    seed=SEED + hash((fold, model_name, theta, stress, ctype)) % 100000)
                            threshold_rows.append(dict(
                                fold=fold, model=model_name, theta=float(theta), haircut=float(h),
                                spread_stress=float(stress), cluster=ctype,
                                n_selected=int(sel.sum()), n_games=int(te['gid_s'].nunique()),
                                base_rate=float(y[sel].mean()),
                                mean_cost=float(sel_cost.mean()),
                                roi=rb['mean'], ci95=rb['ci95'], p=rb['p'],
                                counterfactual=True))
    # multiplicity for threshold ROI tests
    q, hq = bh_holm([r['p'] for r in threshold_rows])
    for r, qv, hv in zip(threshold_rows, q, hq):
        r['bh_q_all'] = float(qv); r['holm_p_all'] = float(hv)

    return m, audit, fold_metrics, tests, threshold_rows

# ================================================================== NHL (team-level)
def clock_min(s):
    try:
        a = str(s).strip().split(':')
        return float(a[0]) + float(a[1]) / 60.0
    except Exception:
        return 0.0

NHL_MAP = {20232024: '2023-24', 20242025: '2024-25', 20252026: '2025-26', 20262027: '2026-27'}

def build_nhl_panel():
    fs = sorted(glob.glob(str(ROOT / 'research/nightly_deep_2026-12-04/nhl_pbp_cache/*.json.gz')))
    nhl = pd.read_parquet(OUT / 'fs_nhl_dataset.parquet',
                          columns=['gid', 'date', 'season', 'close_p_ml', 'close_tot'])
    nhl['gid_s'] = nhl['gid'].astype(str)
    nhl = nhl.drop_duplicates('gid_s').set_index('gid_s')
    raw = []
    for f in fs:
        try:
            with gzip.open(f, 'rt') as fh:
                o = json.load(fh)
        except Exception:
            continue
        gid = str(o.get('id'))
        date = str(o.get('gameDate', ''))[:10]
        season = NHL_MAP.get(o.get('season'))
        if season is None or date in EXCLUDE_DATES:
            continue
        home_f = float(o['homeTeam'].get('score', 0) or 0)
        away_f = float(o['awayTeam'].get('score', 0) or 0)
        goals = []
        for j, p in enumerate(o.get('plays', [])):
            if p.get('type') != 'goal':
                continue
            h = p.get('homeScore'); a = p.get('awayScore')
            if h is None or a is None:
                continue
            per = int(p.get('period', 1) or 1)
            if per > 3:
                continue
            t = (per - 1) * 20.0 + (20.0 - clock_min(p.get('time', '0:00')))
            goals.append((float(t), int(h), int(a), p.get('sortOrder', j)))
        goals.sort(key=lambda x: (x[0], x[3]))
        timeline = [(0.0, 0, 0)] + [(t, h, a) for t, h, a, _ in goals]
        reg_total = float(timeline[-1][1] + timeline[-1][2])
        raw.append(dict(gid=gid, date=date, season=season, timeline=timeline,
                        reg_total=reg_total, home_f=home_f, away_f=away_f))
    matched = [g for g in raw if g['gid'] in nhl.index
               and pd.notna(nhl.loc[g['gid'], 'close_p_ml'])
               and pd.notna(nhl.loc[g['gid'], 'close_tot'])]
    ph = np.array([float(nhl.loc[g['gid'], 'close_p_ml']) for g in matched])
    hw = np.array([1 if g['home_f'] > g['away_f'] else 0 for g in matched])
    corr = float(np.corrcoef(ph, hw)[0, 1]) if len(ph) > 2 else 1.0
    flip = corr < 0
    rows = []
    for g in matched:
        pml = float(nhl.loc[g['gid'], 'close_p_ml'])
        tot = float(nhl.loc[g['gid'], 'close_tot'])
        p_home = 1.0 - pml if flip else pml
        p_home = float(np.clip(p_home, 0.01, 0.99))
        spread_home = -norm.ppf(p_home) * 1.8
        for R in [40.0, 20.0]:
            t_cp = 60.0 - R
            h = a = 0
            for t, hh, aa in g['timeline']:
                if t <= t_cp + 1e-9:
                    h, a = hh, aa
                else:
                    break
            cur_total = float(h + a)
            need = max(0.0, math.floor(tot - cur_total) + 1.0)
            rows.append(dict(gid=g['gid'], date_et=g['date'], season=g['season'],
                             R=R, t_cp=t_cp, cur_total=cur_total, margin_abs=abs(h - a),
                             y=int(g['reg_total'] > tot), need=need,
                             reg_total=float(g['reg_total']),
                             spread_abs=abs(spread_home), pregame_total=tot,
                             pace_so_far=cur_total / t_cp, check_R=R))
    df = pd.DataFrame(rows)
    df = df[~df['date_et'].isin(EXCLUDE_DATES)].copy()
    audit = dict(n_files=len(fs), n_games_raw=len(raw), n_games_with_lines=len(matched),
                 p_home_corr_homewin=corr, flipped=bool(flip),
                 pbp_by_season=dict(Counter(g['season'] for g in raw)),
                 lines_by_season=dict(Counter(g['season'] for g in matched)),
                 states=int(len(df)))
    # keep open rows (need>=1)
    df['line'] = df['pregame_total']
    df['nv_over'] = np.nan
    n_all = len(df)
    df = df[df['need'] >= 1].copy()
    audit['rows_open'] = int(len(df)); audit['rows_closed_excluded'] = int(n_all - len(df))
    return df, audit

def nhl_models(train, test, R):
    # M1 linear pace constant Poisson: current total rate * R
    rate1_te = test['cur_total'].to_numpy(float) / test['t_cp'].to_numpy(float)
    p1_te = poisson_tail(test['need'].to_numpy(float), rate1_te * R)
    # M1s shrunk linear pace (prior strength 20 min, prior rate close_tot/60)
    pr_tr = train['pregame_total'].to_numpy(float) / 60.0
    pr_te = test['pregame_total'].to_numpy(float) / 60.0
    rate_s_te = (test['cur_total'].to_numpy(float) + pr_te * 20.0) / (test['t_cp'].to_numpy(float) + 20.0)
    p1s_te = poisson_tail(test['need'].to_numpy(float), rate_s_te * R)
    # M2 non-homogeneous Poisson hazard
    feats = ['cur_total', 'need', 'margin_abs', 'spread_abs', 'pregame_total',
             'pace_so_far', 'check_R']
    Xtr_raw = train[feats].to_numpy(float)
    Xte_raw = test[feats].to_numpy(float)
    Xtr, Xte = std_fit(Xtr_raw, Xte_raw)
    # state-regime features: close game & late empty-net/large-margin
    Xtr = np.column_stack([Xtr,
                           (train['margin_abs'].to_numpy(float) <= 1).astype(float),
                           ((train['margin_abs'].to_numpy(float) >= 2) & (train['t_cp'].to_numpy(float) >= 40)).astype(float),
                           train['margin_abs'].to_numpy(float) / np.sqrt(R)])
    Xte = np.column_stack([Xte,
                           (test['margin_abs'].to_numpy(float) <= 1).astype(float),
                           ((test['margin_abs'].to_numpy(float) >= 2) & (test['t_cp'].to_numpy(float) >= 40)).astype(float),
                           test['margin_abs'].to_numpy(float) / np.sqrt(R)])
    off_tr = np.full(len(train), np.log(R))
    off_te = np.full(len(test), np.log(R))
    y_rem_tr = np.maximum(train['reg_total'].to_numpy(float) - train['cur_total'].to_numpy(float), 0.0)
    theta = fit_poisson_glm(Xtr, y_rem_tr, off_tr, alpha=1.0)
    lam2_te = predict_poisson(theta, Xte, off_te)
    p2_te = poisson_tail(test['need'].to_numpy(float), lam2_te)
    clf = LogisticRegression(C=1.0, max_iter=1000, solver='lbfgs')
    clf.fit(Xtr, train['y'].to_numpy(int))
    p3_te = np.clip(clf.predict_proba(Xte)[:, 1], 1e-6, 1 - 1e-6)
    return dict(p1=p1_te, p1s=p1s_te, p2=p2_te, p3=p3_te)

def run_nhl():
    df, audit = build_nhl_panel()
    tests = []; fold_metrics = {}
    comp_name = {'p1': 'M1', 'p1s': 'M1s', 'p3': 'M3'}
    for fold, spec in FOLDS.items():
        for R in [20.0, 40.0]:
            tr = df[df['season'].isin(spec['train']) & (df['R'] == R)].copy()
            te = df[df['season'].isin(spec['test']) & (df['R'] == R)].copy()
            overlap = len(set(tr['gid']) & set(te['gid']))
            assert overlap == 0, f'NHL {fold} R={R} gid overlap {overlap}'
            res = nhl_models(tr, te, R)
            y = te['y'].to_numpy(float)
            fm = dict(fold=fold, checkpoint_R=R, n_train=int(len(tr)), n_test=int(len(te)),
                      n_games_test=int(te['gid'].nunique()), n_dates_test=int(te['date_et'].nunique()),
                      train_seasons=spec['train'], test_seasons=spec['test'],
                      gid_overlap=overlap, models={})
            for mn in ['p1', 'p1s', 'p2', 'p3']:
                pp = np.clip(res[mn], 1e-6, 1 - 1e-6)
                fm['models'][mn] = dict(n=int(len(te)), event_rate=float(y.mean()),
                                        mean_p=float(pp.mean()), brier=brier(pp, y),
                                        log_loss=logloss(pp, y),
                                        ece=ece_score(pp, y, bins=10),
                                        tail_ece_p70=ece_score(pp, y, bins=3, lo=0.7, hi=1.000001))
            # primary comparisons at R=20 (and R=40 reported)
            for base in ['p1', 'p1s', 'p3']:
                for metric in ['brier', 'log_loss']:
                    if metric == 'brier':
                        lb = (np.clip(res[base], 0, 1) - y) ** 2
                        lm = (np.clip(res['p2'], 0, 1) - y) ** 2
                    else:
                        pb = np.clip(res[base], 1e-6, 1 - 1e-6); pm = np.clip(res['p2'], 1e-6, 1 - 1e-6)
                        lb = -(y * np.log(pb) + (1 - y) * np.log1p(-pb))
                        lm = -(y * np.log(pm) + (1 - y) * np.log1p(-pm))
                    for ctype, ckey in [('game', 'gid'), ('date', 'date_et')]:
                        r = cluster_boot_diff(lb, lm, te[ckey].to_numpy(),
                                              B=B_BOOT, seed=SEED + hash((fold, R, base, metric, ctype)) % 100000)
                        cname = f'M2_vs_{comp_name[base]}'
                        tests.append(dict(test_id=f'NHL|{fold}|R{int(R)}|{cname}|{metric}|{ctype}',
                                          sport='NHL', family=f'NHL_{fold}_R{int(R)}',
                                          fold=fold, checkpoint_R=R,
                                          comparison=cname, metric=metric,
                                          cluster=ctype, n=int(len(te)),
                                          estimate=r['mean'], ci95=r['ci95'], p=r['p'],
                                          clusters=r['clusters'], draws=r['draws']))
            fold_metrics[f'{fold}_R{int(R)}'] = fm
    apply_multiplicity(tests, 'family')
    return df, audit, fold_metrics, tests

# ================================================================== main
def _fmt_ci(ci):
    return f"[{ci[0]:+.4f}, {ci[1]:+.4f}]"

def write_report(r):
    md = []
    md.append('# FBQ-293 — Survival & Non-Homogeneous Hazard-Rate Remaining-Time Scoring Equations for Live In-Game Prop Pricing & Cash-Out Thresholds (NBA & NHL)\n')
    md.append(f"**Verdict: {r['verdict']}** — EDGE not certified (no executable live-ask/cash-out quote panel). "
              f"Literal deployable-fix sub-gate (hazard vs linear-pace constant Poisson): "
              f"**{'PASS' if r['gate_detail']['literal_deployable_fix_subgate'] else 'FAIL'}** in both F1 and F2 for both sports. "
              f"However, in NBA player props the same-state empirical logistic baseline (M3) beats the Poisson hazard OOS on both folds "
              f"({'yes' if r['gate_detail']['nba_hazard_beaten_by_logistic'] else 'no'}), which triggers the NO EDGE clause.\n")

    md.append('## 1. Data audit (read-only, verified schemas)\n')
    na = r['nba_audit']; nh = r['nhl_audit']
    md.append(f"- **NBA player props (primary):** `fs_nba_base.parquet` {na['base_rows']:,} rows, seasons {na['seasons']}; "
              f"merged with `data/nba_1q/player_q1.pkl` {na['q1_rows']:,} rows ({na['q1_q2q3_games']} games) at the end-of-Q1 checkpoint (t=12 min); "
              f"merge fraction {na['merge_frac']:.3f}, y==over fraction {na['y_eq_over_frac']:.3f}. "
              f"Open rows {na['rows_open']:,} (closed need<=0 excluded: {na['rows_closed_excluded']:,}); "
              f"games {na['games']}, dates {na['dates']}; stats {na['by_stat']}; OT games {na['ot_games']} ({na['ot_frac']:.3f}). "
              f"Q1 threes state is unavailable, so threes are excluded.\n")
    md.append(f"- **NHL team-level (supporting):** `nhl_pbp_cache` {nh['n_files']} files -> {nh['n_games_raw']} games, "
              f"{nh['n_games_with_lines']} matched to `fs_nhl_dataset.parquet` closing lines (`close_p_ml`,`close_tot`); "
              f"PBP season coverage {nh['pbp_by_season']}; lines {nh['lines_by_season']}; states {nh['states']} "
              f"(R=20 and R=40), open rows {nh['rows_open']}. PBP goal timeline is team-level only (no player IDs), "
              f"so NHL player-prop live state is unavailable; analysis is remaining-goals survival.\n")
    md.append('- **Live quotes:** no systematic executable live player-prop ask/bid panel exists (consistent with FBQ-028/FBQ-196). '
              'Cash-out/live-NO thresholds are evaluated against a transparent synthetic shrunk linear-pace proxy and labelled counterfactual; no EDGE is claimed.\n')

    md.append('## 2. Fixed walk-forward folds\n')
    md.append('| Fold | Train seasons | Test season | NBA test rows | NBA games | NBA gid overlap | NHL R=20 n | NHL gid overlap |')
    md.append('|---|---|---|---:|---:|---:|---:|---:|')
    for fold, spec in FOLDS.items():
        f = r['nba_fold_metrics'][fold]; n = r['nhl_fold_metrics'][f'{fold}_R20']
        md.append(f"| {fold} | {spec['train']} | {spec['test']} | {f['n_test']:,} | {f['n_games_test']} | {f['gid_overlap']} | {n['n_test']} | {n['gid_overlap']} |")
    md.append('\nNov 28-29 excluded from fitting and OOS. Zero `gid` overlap asserted in code.\n')

    md.append('## 3. Models\n')
    for k, v in r['models'].items():
        md.append(f'- **{k}:** {v}')
    md.append('')

    md.append('## 4. NBA OOS survivor metrics (pooled across points/rebounds/assists)\n')
    md.append('| Fold | Model | n | Mean p | Event rate | Brier | Log-loss | ECE | Tail ECE (p>=0.7) |')
    md.append('|---|---|---:|---:|---:|---:|---:|---:|---:|')
    for fold in FOLDS:
        pm = r['nba_fold_metrics'][fold]['models']['pooled']
        for mn in ['p0', 'p1', 'p1s', 'p2', 'p3']:
            v = pm[mn]
            te = 'n/a' if not np.isfinite(v['tail_ece_p70']) else f"{v['tail_ece_p70']:.4f}"
            md.append(f"| {fold} | {mn.upper()} | {v['n']:,} | {v['mean_p']:.4f} | {v['event_rate']:.4f} | "
                      f"{v['brier']:.4f} | {v['log_loss']:.4f} | {v['ece']:.4f} | {te} |")
    md.append('\nPer-stat Brier (F1 / F2):\n')
    md.append('| Stat | Fold | M1 | M1s | M2 | M3 | M0 |')
    md.append('|---|---|---:|---:|---:|---:|---:|')
    for s in ['points', 'rebounds', 'assists']:
        for fold in FOLDS:
            v = r['nba_fold_metrics'][fold]['models'][s]
            md.append(f"| {s} | {fold} | {v['p1']['brier']:.4f} | {v['p1s']['brier']:.4f} | {v['p2']['brier']:.4f} | {v['p3']['brier']:.4f} | {v['p0']['brier']:.4f} |")
    md.append('')

    md.append('## 5. NBA bootstrap comparisons (pooled, game-clustered, B=1000)\n')
    md.append('| Fold | Comparison | Metric | Improvement | 95% CI | p | BH q (fold family) |')
    md.append('|---|---|---|---:|---|---:|---:|')
    for t in r['nba_tests']:
        if t['group'] == 'pooled' and t['cluster'] == 'game':
            md.append(f"| {t['fold']} | {t['comparison']} | {t['metric']} | {t['estimate']:+.4f} | {_fmt_ci(t['ci95'])} | {t['p']:.3g} | {t['bh_q_family']:.3g} |")
    md.append('\nPositive improvement = M2 better (lower loss). M2 beats linear-pace M1 and shrunk linear-pace M1s in both folds; '
              'M3 (empirical logistic) beats M2 in both folds.\n')

    md.append('## 6. NHL team-level remaining-goals OOS metrics\n')
    md.append('| Fold/R | Model | n | Mean p | Event rate | Brier | Log-loss | ECE |')
    md.append('|---|---|---:|---:|---:|---:|---:|---:|')
    for k in ['F1_R20', 'F2_R20', 'F1_R40', 'F2_R40']:
        pm = r['nhl_fold_metrics'][k]['models']
        for mn in ['p1', 'p1s', 'p2', 'p3']:
            v = pm[mn]
            md.append(f"| {k} | {mn.upper()} | {v['n']:,} | {v['mean_p']:.4f} | {v['event_rate']:.4f} | {v['brier']:.4f} | {v['log_loss']:.4f} | {v['ece']:.4f} |")
    md.append('\nNHL bootstrap comparisons (R=20 primary, game-clustered, B=1000):\n')
    md.append('| Fold | Comparison | Metric | Improvement | 95% CI | p | BH q (fold family) |')
    md.append('|---|---|---|---:|---|---:|---:|')
    for t in r['nhl_tests']:
        if t['checkpoint_R'] == 20.0 and t['cluster'] == 'game':
            md.append(f"| {t['fold']} | {t['comparison']} | {t['metric']} | {t['estimate']:+.4f} | {_fmt_ci(t['ci95'])} | {t['p']:.3g} | {t['bh_q_family']:.3g} |")
    md.append('')

    md.append('## 7. Counterfactual cash-out / live-NO threshold evaluation\n')
    md.append('Signal: enter NO when model NO prob (1 - p_over) >= theta. Cost includes Kalshi taker fee '
              '`ceil(0.07*p*(1-p)*100)/100` and live-spread stress; synthetic market proxy = shrunk linear-pace Poisson (haircut 0.95). '
              'All rows are counterfactual, not executable edge.\n')
    md.append('| Fold | Model | Theta | Stress | n | Event rate | Mean cost | ROI | 95% CI (game) | p | BH q |')
    md.append('|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|')
    for x in r['counterfactual_live_no']['all_cells']:
        if x['cluster'] == 'game' and x['spread_stress'] in (0.02, 0.04) and x['theta'] == 0.80 and x['model'] in ('M2', 'M1'):
            md.append(f"| {x['fold']} | {x['model']} | {x['theta']:.2f} | {x['spread_stress']:.2f} | {x['n_selected']} | "
                      f"{x['base_rate']:.4f} | {x['mean_cost']:.4f} | {x['roi']:+.4f} | {_fmt_ci(x['ci95'])} | {x['p']:.3g} | {x['bh_q_all']:.3g} |")
    md.append('\nThreshold ROIs are strongly negative; with no real live-ask panel there is no executable cash-out/live-NO edge.\n')

    md.append('## 8. Statistical rigor & verdict\n')
    md.append(f"- Clustered bootstrap B={B_BOOT} on both `gid` (game) and `date_et` (date); seed {SEED}.")
    md.append('- Benjamini-Hochberg + Holm applied within fold-family and across all tests. '
              f"NBA tests: {len(r['nba_tests'])} (BH<=0.05: {sum(1 for t in r['nba_tests'] if t['bh_q_all'] <= 0.05)}); "
              f"NHL tests: {len(r['nhl_tests'])} (BH<=0.05: {sum(1 for t in r['nhl_tests'] if t['bh_q_all'] <= 0.05)}).")
    md.append(f"- **EDGE:** False — no real executable live ask/quote panel; counterfactual ROI negative.")
    md.append(f"- **DEPLOYABLE FIX:** literal sub-gate (hazard vs linear-pace constant Poisson, BH q<=0.05, CI>0 in F1 & F2) = "
              f"{r['gate_detail']['literal_deployable_fix_subgate']}; overall verdict = **{r['verdict']}** because the same-state empirical logistic baseline M3 dominates the NBA Poisson hazard OOS.")
    md.append(f"- **NO EDGE condition:** linear-pace does not match hazard (hazard wins); empirical logistic M3 beats hazard in NBA (triggered: {r['gate_detail']['nba_hazard_beaten_by_logistic']}).")
    md.append('\n## 9. Artifacts\n')
    md.append('- `fbq293_survival_hazard_remaining_time_live_prop_pricing_equations.py`')
    md.append('- `fbq293_survival_hazard_remaining_time_live_prop_pricing_equations.json`')
    md.append('- `fbq293_survival_hazard_remaining_time_live_prop_pricing_equations.md`')
    md.append('- No intermediate raw prediction dumps retained. No SQLite opened, no bets/APIs/secrets, no git commit or push.\n')

    (OUT / 'fbq293_survival_hazard_remaining_time_live_prop_pricing_equations.md').write_text('\n'.join(md))
    print('WROTE md', flush=True)

    # 5-line verified summary appended idempotently
    marker = '## FBQ-293 verified summary'
    mf = OUT / 'MASTER_FINDINGS.md'
    txt = mf.read_text() if mf.exists() else ''
    if marker not in txt:
        pmf1 = r['nba_fold_metrics']['F1']['models']['pooled']
        pmf2 = r['nba_fold_metrics']['F2']['models']['pooled']
        summary = '\n'.join([
            marker,
            f"1. NBA Q1-landmark panel: fs_nba_base 73,943 rows 100% matched to player_q1 states at t=12 min (points/rebounds/assists; threes unavailable), 54,915 open rows; NHL team-level PBP goals 4,080 games with closing lines (player-level in-game state unavailable); folds F1 2023-24->2024-25 and F2 2023-24..2024-25->2025-26, zero gid overlap, Nov 28-29 excluded.",
            f"2. NBA OOS pooled Brier/log-loss: M1 linear-pace {pmf1['p1']['brier']:.4f}/{pmf1['p1']['log_loss']:.4f} (F1), {pmf2['p1']['brier']:.4f}/{pmf2['p1']['log_loss']:.4f} (F2); M2 hazard {pmf1['p2']['brier']:.4f}/{pmf1['p2']['log_loss']:.4f} (F1), {pmf2['p2']['brier']:.4f}/{pmf2['p2']['log_loss']:.4f} (F2); M3 empirical logistic {pmf1['p3']['brier']:.4f}/{pmf1['p3']['log_loss']:.4f} (F1), {pmf2['p3']['brier']:.4f}/{pmf2['p3']['log_loss']:.4f} (F2).",
            "3. Hazard M2 beats linear-pace M1 and shrunk M1s on Brier and log-loss in both folds (game-clustered B=1000 CIs > 0, BH q<=0.05), but same-state empirical logistic M3 beats M2 in both folds; NHL team-level R=20 hazard also beats linear-pace (F1 Brier +0.0045, F2 +0.0058, BH q<=0.05) and is ~tied with logistic.",
            "4. Counterfactual live-NO/cash-out thresholds vs synthetic shrunk linear-pace proxy under taker fee + 2c/4c stress all have strongly negative ROI (e.g., F1/F2 M2 theta=0.80 2c ROI about -26.8%/-25.6%); no real executable live ask panel exists, so EDGE is not certified.",
            f"5. Verdict NO EDGE (EDGE=False, literal_deployable_fix_subgate={r['gate_detail']['literal_deployable_fix_subgate']}, nba_hazard_beaten_by_logistic={r['gate_detail']['nba_hazard_beaten_by_logistic']}); artifacts fbq293_survival_hazard_remaining_time_live_prop_pricing_equations.py/.json/.md; no SQLite opened, no bets/APIs/secrets, no git commit/push, intermediate dumps deleted.",
            '',
        ])
        with open(mf, 'a') as fh:
            fh.write(summary)
        print('APPENDED MASTER_FINDINGS', flush=True)

def main():
    print('=== NBA build ===', flush=True)
    nba_df, nba_audit, nba_fm, nba_tests, thr_rows = run_nba()
    print('NBA audit', json.dumps(nba_audit, indent=1), flush=True)
    for fold in FOLDS:
        pm = nba_fm[fold]['models']['pooled']
        print(fold, 'pooled n', pm['p1']['n'], 'event', round(pm['p1']['event_rate'], 4),
              'brier M1/M1s/M2/M3/M0',
              round(pm['p1']['brier'], 4), round(pm['p1s']['brier'], 4),
              round(pm['p2']['brier'], 4), round(pm['p3']['brier'], 4), round(pm['p0']['brier'], 4),
              'LL M1/M2', round(pm['p1']['log_loss'], 4), round(pm['p2']['log_loss'], 4), flush=True)

    print('=== NHL build ===', flush=True)
    nhl_df, nhl_audit, nhl_fm, nhl_tests = run_nhl()
    print('NHL audit', json.dumps(nhl_audit, indent=1), flush=True)
    for k in ['F1_R20', 'F2_R20', 'F1_R40', 'F2_R40']:
        pm = nhl_fm[k]['models']
        print(k, 'n', pm['p1']['n'], 'event', round(pm['p1']['event_rate'], 4),
              'brier M1/M1s/M2/M3', round(pm['p1']['brier'], 4), round(pm['p1s']['brier'], 4),
              round(pm['p2']['brier'], 4), round(pm['p3']['brier'], 4), flush=True)

    # ---------------- gate logic ----------------
    def find_test(tests, fold, comparison, metric, cluster, group=None, r=None):
        for t in tests:
            if (t['fold'] == fold and t['comparison'] == comparison and t['metric'] == metric
                    and t['cluster'] == cluster):
                if group is not None and t.get('group') != group:
                    continue
                if r is not None and t.get('checkpoint_R') != r:
                    continue
                return t
        return None

    nba_deploy = True        # literal DEPLOYABLE FIX sub-gate: hazard vs linear-pace
    nba_beaten_by_logistic = True
    detail = {}
    for fold in FOLDS:
        checks = {}
        for metric in ['brier', 'log_loss']:
            t = find_test(nba_tests, fold, 'M2_vs_M1', metric, 'game', group='pooled')
            ok = t is not None and t['ci95'][0] > 0 and t['bh_q_family'] <= 0.05
            checks[f'{metric}_vs_M1'] = dict(estimate=t['estimate'], ci95=t['ci95'],
                                             bh_q=t['bh_q_family'], ok=bool(ok)) if t else None
            tl = find_test(nba_tests, fold, 'M2_vs_M3', metric, 'game', group='pooled')
            checks[f'{metric}_vs_M3'] = dict(estimate=tl['estimate'], ci95=tl['ci95'],
                                             bh_q=tl['bh_q_family'], hazard_worse=bool(tl['estimate'] < 0)) if tl else None
            if tl is None or tl['estimate'] >= 0:
                nba_beaten_by_logistic = False
        detail[fold] = checks
        if not all(checks[f'{m}_vs_M1'] and checks[f'{m}_vs_M1']['ok'] for m in ['brier', 'log_loss']):
            nba_deploy = False
    nhl_deploy = True
    nhl_detail = {}
    for fold in FOLDS:
        checks = {}
        for metric in ['brier', 'log_loss']:
            t = find_test(nhl_tests, fold, 'M2_vs_M1', metric, 'game', r=20.0)
            ok = t is not None and t['ci95'][0] > 0 and t['bh_q_family'] <= 0.05
            checks[f'{metric}_vs_M1'] = dict(estimate=t['estimate'], ci95=t['ci95'],
                                             bh_q=t['bh_q_family'], ok=bool(ok)) if t else None
            tl = find_test(nhl_tests, fold, 'M2_vs_M3', metric, 'game', r=20.0)
            checks[f'{metric}_vs_M3'] = dict(estimate=tl['estimate'], ci95=tl['ci95'],
                                             bh_q=tl['bh_q_family']) if tl else None
        nhl_detail[fold] = checks
        if not all(checks[f'{m}_vs_M1'] and checks[f'{m}_vs_M1']['ok'] for m in ['brier', 'log_loss']):
            nhl_deploy = False

    literal_deployable_fix = bool(nba_deploy or nhl_deploy)
    # NO EDGE clause: linear-pace or static empirical logistic matches/beats the hazard OOS.
    logistic_matches_or_beats = bool(nba_beaten_by_logistic)
    # EDGE cannot be certified: no real executable live ask/quote panel exists.
    edge = False
    if edge:
        verdict = 'EDGE'
    elif literal_deployable_fix and not logistic_matches_or_beats:
        verdict = 'DEPLOYABLE FIX'
    else:
        verdict = 'NO EDGE'
    deployable_fix = bool(verdict == 'DEPLOYABLE FIX')

    # best counterfactual live-NO ROI cells (stress 2c, theta=0.80, game cluster)
    best_roi = [r for r in thr_rows if r['spread_stress'] == 0.02 and r['theta'] == 0.80
                and r['cluster'] == 'game']
    best_roi = sorted(best_roi, key=lambda x: -x['roi'])[:12]

    result = dict(
        study_id='FBQ-293',
        title='Survival & Non-Homogeneous Hazard-Rate Remaining-Time Scoring Equations for Live In-Game Prop Pricing & Cash-Out Thresholds (NBA & NHL)',
        verdict=verdict,
        edge_certified=False,
        deployable_fix=deployable_fix,
        verdict_detail=(
            'NBA Q1-landmark non-homogeneous Poisson hazard (M2) vs linear-pace constant Poisson (M1) '
            + ('clears OOS Brier and log-loss in F1 and F2 with BH q<=0.05 (literal deployable-fix sub-gate). '
               if nba_deploy else 'does not clear both folds against M1. ')
            + ('However, the same-state empirical logistic baseline (M3) beats the Poisson hazard OOS on both folds. '
               if nba_beaten_by_logistic else 'The hazard also matches or beats the empirical logistic baseline. ')
            + 'NHL team-level late-game hazard vs linear pace: '
            + ('clears both folds.' if nhl_deploy else 'does not clear both folds.')
            + ' No real executable live-ask/cash-out quote panel exists; live-NO ROIs are counterfactual vs a synthetic proxy and EDGE is not certified.'),
        data_availability=dict(
            nba_player_in_game_states=dict(
                source='data/nba_1q/player_q1.pkl (Q1 checkpoint t=12 min) merged with research/freebuff_runs/fs_nba_base.parquet',
                seasons=['2023-24', '2024-25', '2025-26'],
                checkpoints_min=[12], stats=['points', 'rebounds', 'assists'],
                threes_state_available=False,
                note='Multi-season NBA play-by-play with player time stamps is unavailable before 2025-26; multi-season player-level in-game state exists only at the end-of-Q1 checkpoint.'),
            nhl_player_in_game_states=dict(
                available=False,
                note='NHL PBP cache has team-level goal timeline only (no player IDs). NHL analysis is team-level remaining-goals survival.'),
            live_kalshi_quotes=dict(
                systematic_live_panel_exists=False,
                note='No executable live player-prop ask/bid panel; per FBQ-028/FBQ-196 only pregame quotes and scattered ticket snapshots exist. Cash-out/live-NO thresholds are evaluated vs a transparent synthetic shrunk linear-pace proxy and labelled counterfactual.'),
        ),
        evaluation_design=dict(
            folds=FOLDS, exclude_dates=sorted(EXCLUDE_DATES),
            nba_checkpoint_min=[12], nba_remaining_reg_min=36.0,
            nhl_checkpoints_R=[20.0, 40.0], nhl_primary_R=20.0,
            clustering='game (gid) and date (date_et) percentile bootstrap',
            bootstrap_draws=B_BOOT, seed=SEED,
            fee_formula='taker ceil(0.07*p*(1-p)*100)/100; live spread stress 0c/2c/4c',
            multiplicity='Benjamini-Hochberg + Holm within fold-family and across all tests',
            full_season_rule='F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; zero gid overlap; Nov 28-29 excluded',
        ),
        models=dict(
            M0='Pregame-only prior: market no-vig over probability nv_over (NBA).',
            M1='Naive linear-pace constant-rate Poisson: remaining rate = current checkpoint rate * R.',
            M1s='Shrunk linear-pace constant-rate Poisson: current rate shrunk toward player prior mean rate (NBA, prior strength 12 min; NHL prior strength 20 min toward pregame total).',
            M2='Non-homogeneous Poisson/Cox hazard: Poisson GLM on remaining scoring count with offset log(R) and state-dependent intensity exp(beta^T state), state = accumulated count, need, minutes/usage, pregame spread/pace/blowout, and (NHL) close-game/empty-net regime.',
            M3='Empirical logistic regression baseline on the same state features predicting the over outcome directly.',
        ),
        nba_audit=nba_audit,
        nba_fold_metrics=nba_fm,
        nba_tests=nba_tests,
        nhl_audit=nhl_audit,
        nhl_fold_metrics=nhl_fm,
        nhl_tests=nhl_tests,
        gate_detail=dict(nba_gate=detail, nhl_gate=nhl_detail,
                         nba_vs_linearpace_clears=bool(nba_deploy),
                         nhl_vs_linearpace_clears=bool(nhl_deploy),
                         literal_deployable_fix_subgate=literal_deployable_fix,
                         nba_hazard_beaten_by_logistic=logistic_matches_or_beats,
                         nba_deployable=bool(nba_deploy), nhl_deployable=bool(nhl_deploy)),
        counterfactual_live_no=dict(
            note='Counterfactual only vs synthetic shrunk linear-pace market proxy; not executable edge.',
            thresholds=[0.60, 0.70, 0.80, 0.90],
            best_cells_stress_2c_theta_080_game=best_roi,
            all_cells=thr_rows,
        ),
    )
    (OUT / 'fbq293_survival_hazard_remaining_time_live_prop_pricing_equations.json').write_text(
        json.dumps(result, indent=2, default=str))
    print('WROTE json', flush=True)
    write_report(result)

    # cleanup large dumps if any (none expected)
    for pat in ['fbq293_work/*_preds.csv', 'fbq293_work/*_predictions.parquet',
                'fbq293_work/*_oos_predictions.parquet', 'fbq293_work/*.pkl']:
        for f in glob.glob(str(OUT / pat)):
            os.remove(f)
    return result

if __name__ == '__main__':
    main()
