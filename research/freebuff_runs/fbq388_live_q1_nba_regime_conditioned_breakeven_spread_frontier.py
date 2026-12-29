"""FBQ-388: Live Q1-End NBA Regime-Conditioned Break-Even Spread Frontier &
Market-Efficiency Blend on FBQ-361 M_HYB (Blowout, B2B, Pace, Fav/Dog).

Research only. Read-only derived inputs (parquet/pkl); writes only inside
research/freebuff_runs/. No SQLite, no live APIs, no bets, no secrets, no git push.

FBQ-361's exact F1/F2 panel and M_HYB are reproduced by importing the
read-only reference module (fbq361_...py) and reusing build_nba_panel /
nba_models unchanged; this study adds (i) train-only environment/regime
conditioning features -> M_HYB_REG, and (ii) a 2D adversarial live-market
stress grid (market-maker efficiency blend w x executable ask half-spread s)
with exact break-even spread s*(regime, w) and clustered post-fee ROI.
"""
import importlib.util
import json
import zlib
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

ROOT = Path('/workspace/master-betting')
OUT = ROOT / 'research/freebuff_runs'
STUDY = 'fbq388_live_q1_nba_regime_conditioned_breakeven_spread_frontier'
REF_PATH = OUT / 'fbq361_live_nba_two_regime_foul_blowout_hazard_two_sided_scan.py'
FBQ361_JSON = OUT / 'fbq361_live_nba_two_regime_foul_blowout_hazard_two_sided_scan.json'

# ------------------------------------------------------------------ constants
SEED = 388388
B_BOOT = 1000
W_GRID = [0.0, 0.25, 0.50, 0.70, 0.85]
S_GRID = [0.0, 0.02, 0.04, 0.06, 0.08, 0.10]          # executable ask half-spread
FEE_TAKER = 0.07
FEE_MAKER = 0.0175
GATE_PROXIES = ['w0.50', 'NB2_BASE']                    # gate-2 market-maker proxies
GATE_SPREADS = [0.04, 0.06, 0.08, 0.10]                 # gate-2 spreads (>= 4c)
HOT_COLD_CUT = 0.5                                      # train-only standardized Q1 residual
BLOWOUT_LEAD = 10.0                                     # pregame |spread|>=8 & Q1 lead >= 10
CLOSE_CUT = 6.0
SPREAD_BUCKETS = [4.0, 8.0]                             # |S| <4, 4-8, >=8

REG_FEATS = ['b2b', 'b2b_x_q1min', 'spread_bucket_4_8', 'spread_bucket_ge8',
             'is_fav', 'implied_team_total_z', 'margin_x_spread', 'q1_z',
             'hot_q1', 'cold_q1', 'high_total']

REGIME_SLICES = [
    ('Blowout-Fav-HotQ1-NO', 'NO'),
    ('Blowout-Dog-ColdQ1-YES', 'YES'),
    ('B2B-Starter-NO', 'NO'),
    ('CloseGame-MeanRev-YES', 'YES'),
    ('CloseGame-MeanRev-NO', 'NO'),
    ('HighTotal-YES', 'YES'),
    ('LowTotal-NO', 'NO'),
]


def dseed(*parts):
    return SEED + (zlib.crc32('|'.join(str(p) for p in parts).encode('utf-8')) % 100000)


def load_ref():
    spec = importlib.util.spec_from_file_location('fbq361_ref', REF_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ------------------------------------------------------------- env features
def team_state_frames(ref):
    """Team-level Q1 signed margin and game totals from player_q1 (read-only)."""
    q = pd.read_pickle(ROOT / 'data/nba_1q/player_q1.pkl')
    q['gid_s'] = q['game_id'].astype(str)
    qd = q.drop_duplicates(['gid_s', 'player_id'])
    tp = qd.groupby(['gid_s', 'team_id'])['points'].sum().rename('q1_own').reset_index()
    tm = qd[['gid_s', 'team_id', 'team', 'home']].drop_duplicates(['gid_s', 'team_id'])
    tp = tp.merge(tm, on=['gid_s', 'team_id'])
    wide = tp.pivot_table(index='gid_s', columns='home', values='q1_own')
    wide = wide.rename(columns={1: 'q1_home', 0: 'q1_away'})
    margin = pd.DataFrame({
        'gid_s': wide.index,
        'home_i': 1,
        'q1_margin_signed': (wide['q1_home'] - wide['q1_away']).to_numpy(float),
    })
    margin = pd.concat([margin, pd.DataFrame({
        'gid_s': wide.index,
        'home_i': 0,
        'q1_margin_signed': (wide['q1_away'] - wide['q1_home']).to_numpy(float),
    })], ignore_index=True)
    fp = qd.groupby(['gid_s', 'team_id'])['full_points'].sum().groupby('gid_s').sum()
    return margin, fp.rename('game_total').to_dict()


def add_static_env(m, margin):
    m = m.copy()
    m['home_i'] = m['home'].astype(int)
    m = m.merge(margin, on=['gid_s', 'home_i'], how='left')
    m['spread_team'] = np.where(m['home_i'] == 1,
                                m['spread_proxy_home'].astype(float),
                                -m['spread_proxy_home'].astype(float))
    m['is_fav'] = (m['spread_team'] > 0).astype(float)
    m['q1_margin_signed'] = m['q1_margin_signed'].astype(float)
    m['b2b'] = m['b2b'].astype(float)
    m['b2b_x_q1min'] = m['b2b'] * m['q1_minutes'].astype(float)
    ab = m['spread_abs'].astype(float)
    m['spread_bucket'] = pd.cut(ab, [-np.inf, SPREAD_BUCKETS[0], SPREAD_BUCKETS[1], np.inf],
                                labels=['lt4', '4_8', 'ge8']).astype(str)
    m['spread_bucket_4_8'] = (m['spread_bucket'] == '4_8').astype(float)
    m['spread_bucket_ge8'] = (m['spread_bucket'] == 'ge8').astype(float)
    m['exp_q1'] = m['mean_stat'].astype(float) / 4.0     # 12/48 linear-pace Q1 expectation
    m['q1_resid'] = m['x_q1'].astype(float) - m['exp_q1']
    return m


def fit_fold_env(tr, te, game_total_map):
    """Train-only environment fits: implied team total, high/low pace, hot/cold Q1."""
    trg = tr.drop_duplicates('gid_s')[['gid_s', 'pace_game']].copy()
    trg['game_total'] = trg['gid_s'].map(game_total_map).astype(float)
    trg = trg.dropna()
    X = np.column_stack([np.ones(len(trg)), trg['pace_game'].to_numpy(float)])
    coef, *_ = np.linalg.lstsq(X, trg['game_total'].to_numpy(float), rcond=None)
    tr = tr.copy()
    te = te.copy()
    for df in (tr, te):
        egt = float(coef[0]) + float(coef[1]) * df['pace_game'].to_numpy(float)
        df['exp_game_total'] = egt
        df['implied_team_total'] = (egt + df['spread_team'].to_numpy(float)) / 2.0
        df['margin_x_spread'] = (df['q1_margin_signed'].to_numpy(float) *
                                 df['spread_team'].to_numpy(float))
    total_med = float(tr['exp_game_total'].median())
    for df in (tr, te):
        df['high_total'] = (df['exp_game_total'] >= total_med).astype(float)
        mu = float(tr['implied_team_total'].mean())
        sd = float(tr['implied_team_total'].std())
        sd = sd if sd > 1e-9 else 1.0
        df['implied_team_total_z'] = (df['implied_team_total'] - mu) / sd
    z = np.zeros(len(tr), dtype=float)
    zte = np.zeros(len(te), dtype=float)
    sds = {}
    for st in ['points', 'rebounds', 'assists']:
        mtr = (tr['stat'] == st).to_numpy()
        mte = (te['stat'] == st).to_numpy()
        sd = float(np.nanstd(tr.loc[mtr, 'q1_resid'].to_numpy(float)))
        if not np.isfinite(sd) or sd < 1e-9:
            sd = 1.0
        sds[st] = sd
        z[mtr] = tr.loc[mtr, 'q1_resid'].to_numpy(float) / sd
        zte[mte] = te.loc[mte, 'q1_resid'].to_numpy(float) / sd
    tr['q1_z'] = z
    te['q1_z'] = zte
    for df in (tr, te):
        df['hot_q1'] = (df['q1_z'] >= HOT_COLD_CUT).astype(float)
        df['cold_q1'] = (df['q1_z'] <= -HOT_COLD_CUT).astype(float)
    audit = dict(
        total_ols_coef=[float(coef[0]), float(coef[1])],
        train_games=int(len(trg)),
        exp_game_total_train_median=total_med,
        implied_team_total_train_sd=float(tr['implied_team_total'].std()),
        q1_resid_sd_by_stat={k: float(v) for k, v in sds.items()},
        hot_frac_train=float(tr['hot_q1'].mean()),
        cold_frac_train=float(tr['cold_q1'].mean()),
        high_total_frac_train=float(tr['high_total'].mean()),
        high_total_frac_test=float(te['high_total'].mean()),
    )
    return tr, te, audit


def regime_mask(df, name):
    fav = df['is_fav'].to_numpy(float) == 1
    sm = df['q1_margin_signed'].to_numpy(float)
    hot = df['hot_q1'].to_numpy(float) == 1
    cold = df['cold_q1'].to_numpy(float) == 1
    st = df['starter'].to_numpy(float) == 1
    b2b = df['b2b'].to_numpy(float) == 1
    ht = df['high_total'].to_numpy(float) == 1
    if name == 'Blowout-Fav-HotQ1-NO':
        return fav & (sm >= BLOWOUT_LEAD) & hot
    if name == 'Blowout-Dog-ColdQ1-YES':
        return (~fav) & (sm <= -BLOWOUT_LEAD) & cold
    if name == 'B2B-Starter-NO':
        return b2b & st
    if name == 'CloseGame-MeanRev-YES':
        return (np.abs(sm) <= CLOSE_CUT) & st & cold
    if name == 'CloseGame-MeanRev-NO':
        return (np.abs(sm) <= CLOSE_CUT) & st & hot
    if name == 'HighTotal-YES':
        return ht
    if name == 'LowTotal-NO':
        return ~ht
    raise KeyError(name)


def kalshi_fee(rate, price):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-9) / 100.0


def cluster_boot_ratio(num, den, idx):
    """Percentile bootstrap of sum(num)/sum(den) over precomputed cluster draws."""
    if len(num) == 0 or float(np.sum(den)) <= 0:
        return None
    point = float(np.sum(num) / np.sum(den))
    est = num[idx].sum(axis=1) / np.maximum(den[idx].sum(axis=1), 1e-12)
    lo, hi = np.quantile(est, [0.025, 0.975])
    pv = 2.0 * min((np.sum(est <= 0) + 1) / (len(est) + 1),
                   (np.sum(est >= 0) + 1) / (len(est) + 1))
    return dict(mean=point, ci95=[float(lo), float(hi)], p=float(min(1.0, pv)), est=est)


def bh_holm(pvals):
    p = np.asarray(pvals, dtype=float)
    n = len(p)
    order = np.argsort(p, kind='mergesort')
    q = np.empty(n)
    h = np.empty(n)
    raw_bh = np.array([min(1.0, p[i] * n / rank) for rank, i in enumerate(order, start=1)])
    qs = np.minimum.accumulate(raw_bh[::-1])[::-1]
    for rank, i in enumerate(order, start=1):
        q[i] = qs[rank - 1]
    prev = 0.0
    for rank, i in enumerate(order, start=1):
        val = max(prev, min(1.0, p[i] * (n - rank + 1)))
        prev = val
        h[i] = val
    return q.tolist(), h.tolist()


def add_bh(rows, idx_list, qkey='bh_q_family', hkey='holm_p_family'):
    if not idx_list:
        return
    q, h = bh_holm([rows[i]['p'] for i in idx_list])
    for i, qv, hv in zip(idx_list, q, h):
        rows[i][qkey] = float(qv)
        rows[i][hkey] = float(hv)


def breakeven(s_grid, roi, roi_draws=None):
    """Largest executable half-spread with ROI >= 0 (linear interpolation)."""
    roi = np.asarray(roi, dtype=float)
    if len(roi) == 0:
        return None, None, 'empty'
    if not np.isfinite(roi[0]):
        return None, None, 'undefined'
    if roi[0] < 0:
        return 0.0, [0.0, 0.0], 'negative_at_zero'
    if np.all(roi >= 0):
        return float(s_grid[-1]), [float(s_grid[-1])] * 2, 'right_censored'
    i = int(np.argmax(roi < 0))
    s0, s1 = float(s_grid[i - 1]), float(s_grid[i])
    r0, r1 = float(roi[i - 1]), float(roi[i])
    root = s0 + (0.0 - r0) * (s1 - s0) / (r1 - r0) if r1 != r0 else s0
    status = 'interpolated'
    ci = None
    if roi_draws is not None:
        roots = []
        for row in np.asarray(roi_draws, dtype=float):
            if row[0] < 0:
                roots.append(0.0)
                continue
            if np.all(row >= 0):
                roots.append(float(s_grid[-1]))
                continue
            j = int(np.argmax(row < 0))
            a, b = float(s_grid[j - 1]), float(s_grid[j])
            ra, rb = float(row[j - 1]), float(row[j])
            roots.append(a + (0.0 - ra) * (b - a) / (rb - ra) if rb != ra else a)
        ci = [float(x) for x in np.quantile(roots, [0.025, 0.975])]
    return float(root), ci, status


def side_prob(p_yes, side):
    p_yes = np.asarray(p_yes, dtype=float)
    return p_yes if side == 'YES' else 1.0 - p_yes


# ------------------------------------------------------------------ main run
def run():
    ref = load_ref()
    m_raw, panel_audit = ref.build_nba_panel()
    margin, game_total_map = team_state_frames(ref)
    m = add_static_env(m_raw, margin)
    assert m['q1_margin_signed'].notna().all(), 'missing signed Q1 margin'
    env_audit_static = dict(
        rows=int(len(m)),
        spread_team_mean=float(m['spread_team'].mean()),
        is_fav_frac=float(m['is_fav'].mean()),
        b2b_frac=float(m['b2b'].mean()),
        q1_margin_signed_mean=float(m['q1_margin_signed'].mean()),
        game_total_games=len(game_total_map),
    )

    ref361 = json.loads(FBQ361_JSON.read_text())
    repro = {}
    score_rows = []
    roi_rows = []
    fold_metrics = {}
    fold_diag = {}
    fold_env = {}
    frontier = {}

    for fold, spec in ref.FOLDS.items():
        tr_all = m[m['season'].isin(spec['train'])].copy()
        te_all = m[m['season'].isin(spec['test'])].copy()
        overlap_gid = len(set(tr_all['gid_s']) & set(te_all['gid_s']))
        overlap_date = len(set(tr_all['date_et']) & set(te_all['date_et']))
        assert overlap_gid == 0, f'{fold} gid overlap {overlap_gid}'
        assert overlap_date == 0, f'{fold} date overlap {overlap_date}'

        tr, te, env_aud = fit_fold_env(tr_all, te_all, game_total_map)
        fold_env[fold] = env_aud

        p_ot_train = float(tr.drop_duplicates('gid_s')['ot'].mean())
        res = ref.nba_models(tr, te, p_ot_train)

        # ---- exact FBQ-361 reproduction check (M_HYB pooled OOS) ----
        y_te = te['y'].to_numpy(float)
        p_hyb = np.clip(res['p_hyb_te'].astype(float), 1e-6, 1 - 1e-6)
        rb = ref.brier(p_hyb, y_te)
        ll = ref.logloss(p_hyb, y_te)
        ref_b = ref361['fold_metrics'][fold]['models']['pooled']['M_HYB']
        repro[fold] = dict(
            m_hyb_brier=rb, m_hyb_log_loss=ll,
            ref_brier=ref_b['brier'], ref_log_loss=ref_b['log_loss'],
            abs_diff_brier=abs(rb - ref_b['brier']),
            abs_diff_log_loss=abs(ll - ref_b['log_loss']),
            n_test=int(len(te)), n_train=int(len(tr)),
            gid_overlap=overlap_gid, date_overlap=overlap_date,
        )
        assert abs(rb - ref_b['brier']) < 1e-9, f'{fold} brier mismatch'
        assert abs(ll - ref_b['log_loss']) < 1e-9, f'{fold} logloss mismatch'

        # ---- M_HYB_REG: regime-conditioned logistic recalibration layer ----
        Xtr_5, Xte_5 = ref._design(tr, te, ref.NBA_FEATS_R1)
        Rtr = tr[REG_FEATS].to_numpy(float)
        Rte = te[REG_FEATS].to_numpy(float)
        Rtr_s, Rte_s = ref.std_fit(Rtr, Rte)
        Ztr = np.column_stack([ref._logit(res['p_two_tr']), Xtr_5, Rtr_s])
        Zte = np.column_stack([ref._logit(res['p_two_te']), Xte_5, Rte_s])
        clf_reg = LogisticRegression(C=1.0, max_iter=1000, solver='lbfgs')
        clf_reg.fit(Ztr, tr['y'].to_numpy(int))
        p_reg_tr = np.clip(clf_reg.predict_proba(Ztr)[:, 1], 1e-6, 1 - 1e-6)
        p_reg_te = np.clip(clf_reg.predict_proba(Zte)[:, 1], 1e-6, 1 - 1e-6)

        pred = pd.DataFrame({
            'gid': te['gid_s'].to_numpy(),
            'date_et': te['date_et'].to_numpy(),
            'stat': te['stat'].to_numpy(),
            'y': y_te,
            'P_LIN': np.clip(res['p_lin_te'].astype(float), 1e-6, 1 - 1e-6),
            'P_EB': np.clip(res['p_eb_te'].astype(float), 1e-6, 1 - 1e-6),
            'NB2_BASE': np.clip(res['p_nb2_te'].astype(float), 1e-6, 1 - 1e-6),
            'M_HYB': p_hyb,
            'M_HYB_REG': p_reg_te,
            'hot_q1': te['hot_q1'].to_numpy(float),
            'cold_q1': te['cold_q1'].to_numpy(float),
            'is_fav': te['is_fav'].to_numpy(float),
            'b2b': te['b2b'].to_numpy(float),
            'starter': te['starter'].to_numpy(float),
            'high_total': te['high_total'].to_numpy(float),
            'q1_margin_signed': te['q1_margin_signed'].to_numpy(float),
            'spread_abs': te['spread_abs'].to_numpy(float),
            'x_q1': te['x_q1'].to_numpy(float),
            'line': te['line'].to_numpy(float),
            'mean_stat': te['mean_stat'].to_numpy(float),
            'q1_minutes': te['q1_minutes'].to_numpy(float),
            'min_mean': te['min_mean'].to_numpy(float),
            'q1_margin': te['q1_margin'].to_numpy(float),
            'blowout12': te['blowout12'].to_numpy(int),
            'close6': te['close6'].to_numpy(int),
            'cold_start_x01': te['cold_start_x01'].to_numpy(int),
        })
        for nm in ['P_LIN', 'P_EB', 'NB2_BASE', 'M_HYB', 'M_HYB_REG']:
            pred[nm] = np.clip(pred[nm].to_numpy(float), 1e-6, 1 - 1e-6)

        fm = {
            'fold': fold, 'train_seasons': spec['train'], 'test_seasons': spec['test'],
            'n_train': int(len(tr)), 'n_test': int(len(te)),
            'n_games_test': int(te['gid_s'].nunique()),
            'n_dates_test': int(te['date_et'].nunique()),
            'gid_overlap': overlap_gid, 'date_overlap': overlap_date,
            'R_eff': res['R_eff'], 'audit': res['audit'], 'env': env_aud,
            'models': {},
        }
        for gname, gdf in [('pooled', pred)] + [
                (nm, pred[pred['stat'] == nm]) for nm in ['points', 'rebounds', 'assists']]:
            if len(gdf) < 50:
                continue
            yy = gdf['y'].to_numpy(float)
            gm = {}
            for mn in ['P_LIN', 'P_EB', 'NB2_BASE', 'M_HYB', 'M_HYB_REG']:
                pp = np.clip(gdf[mn].to_numpy(float), 1e-6, 1 - 1e-6)
                gm[mn] = dict(n=int(len(gdf)), event_rate=float(yy.mean()),
                              mean_p=float(pp.mean()), brier=ref.brier(pp, yy),
                              log_loss=ref.logloss(pp, yy),
                              ece=ref.ece_score(pp, yy, bins=10))
            fm['models'][gname] = gm

        # ---------------- score tests: M_HYB_REG vs M_HYB ----------------
        cl_cache = {}
        for ctype, ckey in [('game', 'gid'), ('date', 'date_et')]:
            codes, uniq = pd.factorize(pd.Series(pred[ckey].to_numpy()))
            k = len(uniq)
            rng = np.random.default_rng(dseed('IDX', fold, ctype))
            idx = rng.integers(0, k, size=(B_BOOT, k))
            cl_cache[ctype] = (codes, k, idx)

        yy = pred['y'].to_numpy(float)
        for metric in ['brier', 'log_loss']:
            pa = np.clip(pred['M_HYB_REG'].to_numpy(float), 1e-6, 1 - 1e-6)
            pb = np.clip(pred['M_HYB'].to_numpy(float), 1e-6, 1 - 1e-6)
            if metric == 'brier':
                la = (np.clip(pa, 0, 1) - yy) ** 2
                lb = (np.clip(pb, 0, 1) - yy) ** 2
            else:
                la = -(yy * np.log(pa) + (1 - yy) * np.log1p(-pa))
                lb = -(yy * np.log(pb) + (1 - yy) * np.log1p(-pb))
            diff = la - lb                       # <0 => M_HYB_REG better
            point = float(diff.mean())
            for ctype in ['game', 'date']:
                codes, k, idx = cl_cache[ctype]
                s = np.bincount(codes, weights=diff, minlength=k)
                ncl = np.bincount(codes, minlength=k).astype(float)
                est = s[idx].sum(axis=1) / ncl[idx].sum(axis=1)
                lo, hi = np.quantile(est, [0.025, 0.975])
                pv = 2.0 * min((np.sum(est <= 0) + 1) / (B_BOOT + 1),
                               (np.sum(est >= 0) + 1) / (B_BOOT + 1))
                score_rows.append(dict(
                    family='score_reg', test_id=f'{fold}|pooled|{metric}|{ctype}',
                    scope='pooled', fold=fold, metric=metric, cluster=ctype,
                    n=int(len(pred)), estimate=point,
                    ci95=[float(lo), float(hi)], p=float(min(1.0, pv)),
                    clusters=int(k), draws=B_BOOT,
                    convention='estimate = loss(M_HYB_REG) - loss(M_HYB); CI < 0 = REG better'))

        # regime-slice score tests (secondary family)
        for rname, rside in REGIME_SLICES:
            sel = regime_mask(te, rname)
            if sel.sum() < 50:
                continue
            sub = pred[sel]
            yys = sub['y'].to_numpy(float)
            for metric in ['brier', 'log_loss']:
                pa = np.clip(sub['M_HYB_REG'].to_numpy(float), 1e-6, 1 - 1e-6)
                pb = np.clip(sub['M_HYB'].to_numpy(float), 1e-6, 1 - 1e-6)
                if metric == 'brier':
                    la = (np.clip(pa, 0, 1) - yys) ** 2
                    lb = (np.clip(pb, 0, 1) - yys) ** 2
                else:
                    la = -(yys * np.log(pa) + (1 - yys) * np.log1p(-pa))
                    lb = -(yys * np.log(pb) + (1 - yys) * np.log1p(-pb))
                diff = la - lb
                point = float(diff.mean())
                for ctype, ckey in [('game', 'gid'), ('date', 'date_et')]:
                    codes, uniq = pd.factorize(pd.Series(sub[ckey].to_numpy()))
                    k = len(uniq)
                    if k < 2:
                        continue
                    rng = np.random.default_rng(dseed('SLICE', fold, rname, metric, ctype))
                    idx = rng.integers(0, k, size=(B_BOOT, k))
                    s = np.bincount(codes, weights=diff, minlength=k)
                    ncl = np.bincount(codes, minlength=k).astype(float)
                    est = s[idx].sum(axis=1) / ncl[idx].sum(axis=1)
                    lo, hi = np.quantile(est, [0.025, 0.975])
                    pv = 2.0 * min((np.sum(est <= 0) + 1) / (B_BOOT + 1),
                                   (np.sum(est >= 0) + 1) / (B_BOOT + 1))
                    score_rows.append(dict(
                        family='score_slices',
                        test_id=f'{fold}|{rname}|{metric}|{ctype}',
                        scope=rname, fold=fold, metric=metric, cluster=ctype,
                        n=int(sel.sum()), estimate=point,
                        ci95=[float(lo), float(hi)], p=float(min(1.0, pv)),
                        clusters=int(k), draws=B_BOOT,
                        convention='estimate = loss(REG) - loss(HYB); CI < 0 = REG better'))

        # ---------------- 2D live-market stress grid ----------------
        p_lin = pred['P_LIN'].to_numpy(float)
        p_hyb = pred['M_HYB'].to_numpy(float)
        p_eb = pred['P_EB'].to_numpy(float)
        p_nb2 = pred['NB2_BASE'].to_numpy(float)
        p_reg = pred['M_HYB_REG'].to_numpy(float)
        proxies = {f'w{w:.2f}': (1.0 - w) * p_lin + w * p_hyb for w in W_GRID}
        proxies['P_EB'] = p_eb
        proxies['NB2_BASE'] = p_nb2

        for rname, rside in REGIME_SLICES:
            base = regime_mask(te, rname)
            if base.sum() < 30:
                continue
            payoff_full = y_te if rside == 'YES' else 1.0 - y_te
            for sel_name in ['regime_only', 'model_gated']:
                if sel_name == 'regime_only':
                    sel_vec = base
                else:
                    gate = p_reg if rside == 'YES' else 1.0 - p_reg
                    sel_vec = np.zeros(len(pred), dtype=bool)
                proxy_iter = list(proxies.items())
                for pname, p_mkt in proxy_iter:
                    mid_full = p_mkt if rside == 'YES' else 1.0 - p_mkt
                    if sel_name == 'model_gated':
                        sel_vec = base & (gate >= mid_full)
                    n_sel = int(sel_vec.sum())
                    if n_sel < 30:
                        continue
                    sel_idx = np.where(sel_vec)[0]
                    pg = pred['gid'].to_numpy()[sel_idx]
                    pd_ = pred['date_et'].to_numpy()[sel_idx]
                    pay = payoff_full[sel_idx]
                    pms = mid_full[sel_idx]
                    cache = {}
                    for ctype, ckey in [('game', 'gid'), ('date', 'date_et')]:
                        cvals = pred[ckey].to_numpy()[sel_idx]
                        ucodes, _ = pd.factorize(pd.Series(cvals))
                        ksel = len(np.unique(ucodes))
                        rng = np.random.default_rng(
                            dseed('ROI2', fold, rname, sel_name, pname, ctype))
                        sidx = rng.integers(0, ksel, size=(B_BOOT, ksel))
                        cache[ctype] = (ucodes, ksel, sidx)
                    roi_by_s = []
                    draws_by_s = []
                    for s in S_GRID:
                        ask = np.clip(pms + s, 0.01, 0.99)
                        for fee_name, fee_rate in [('taker', FEE_TAKER),
                                                   ('maker', FEE_MAKER)]:
                            fee = kalshi_fee(fee_rate, ask)
                            cost = ask + fee
                            num = pay - cost
                            den = cost
                            row = dict(family='', test_id='', fold=fold,
                                       regime=rname, side=rside, selection=sel_name,
                                       proxy=pname, w=(None if pname in ('P_EB', 'NB2_BASE')
                                                       else float(pname[1:])),
                                       spread_half=s, fee_mode=fee_name,
                                       fee_rate=fee_rate, n_sel=n_sel,
                                       games_sel=int(pd.Series(pg).nunique()),
                                       dates_sel=int(pd.Series(pd_).nunique()),
                                       hit_rate=float(np.mean(pay)),
                                       mean_ask=float(np.mean(ask)),
                                       mean_model_p=float(np.mean(
                                           p_reg[sel_idx] if rside == 'YES'
                                           else 1 - p_reg[sel_idx])),
                                       mean_mkt_p=float(np.mean(pms)),
                                       roi=None, ci95=None, p=None, clusters=None,
                                       draws=B_BOOT)
                            cell_stats = {}
                            for ctype in ['game', 'date']:
                                ucodes, ksel, sidx = cache[ctype]
                                sn = np.bincount(ucodes, weights=num, minlength=ksel)
                                sd = np.bincount(ucodes, weights=den, minlength=ksel)
                                rb = cluster_boot_ratio(sn, sd, sidx)
                                if rb is None:
                                    continue
                                cell_stats[ctype] = rb
                                r2 = dict(row)
                                r2['cluster'] = ctype
                                r2['roi'] = rb['mean']
                                r2['ci95'] = rb['ci95']
                                r2['p'] = rb['p']
                                r2['clusters'] = int(ksel)
                                r2['test_id'] = (f"{fold}|{rname}|{sel_name}|{pname}|"
                                                f"{fee_name}|{s:.2f}|{ctype}")
                                roi_rows.append(r2)
                            if fee_name == 'taker' and 'game' in cell_stats:
                                roi_by_s.append(cell_stats['game']['mean'])
                                draws_by_s.append(cell_stats['game']['est'])
                    # break-even spread per (fold, regime, proxy, selection, taker)
                    if len(roi_by_s) == len(S_GRID):
                        be, be_ci, be_st = breakeven(
                            S_GRID, roi_by_s,
                            np.column_stack(draws_by_s) if draws_by_s else None)
                        key = f'{fold}|{rname}|{sel_name}|{pname}'
                        frontier[key] = dict(
                            fold=fold, regime=rname, side=rside, selection=sel_name,
                            proxy=pname, fee_mode='taker',
                            roi_by_spread=[float(x) for x in roi_by_s],
                            s_grid=list(S_GRID),
                            break_even_half_spread=be, break_even_ci95=be_ci,
                            break_even_status=be_st,
                            n_sel=n_sel, games_sel=int(pd.Series(pg).nunique()),
                            roi_at_4c=(float(roi_by_s[2]) if len(roi_by_s) > 2 else None),
                            roi_at_10c=float(roi_by_s[-1]))

        fold_metrics[fold] = fm
        fold_diag[fold] = res['audit']

    # ------------------------------------------------------ multiplicity
    score_reg_idx = [i for i, r in enumerate(score_rows) if r['family'] == 'score_reg']
    score_slc_idx = [i for i, r in enumerate(score_rows) if r['family'] == 'score_slices']
    add_bh(score_rows, score_reg_idx)
    add_bh(score_rows, score_slc_idx)

    gate_idx = [i for i, r in enumerate(roi_rows)
                if r['fee_mode'] == 'taker' and r['proxy'] in GATE_PROXIES
                and r['spread_half'] in GATE_SPREADS]
    other_idx = [i for i, r in enumerate(roi_rows) if i not in set(gate_idx)]
    for i in gate_idx:
        roi_rows[i]['family'] = 'roi_gate'
    for i in other_idx:
        roi_rows[i]['family'] = 'roi_frontier'
    add_bh(roi_rows, gate_idx)
    add_bh(roi_rows, other_idx)
    all_rows = score_rows + roi_rows
    q, h = bh_holm([r['p'] for r in all_rows])
    for r, qv, hv in zip(all_rows, q, h):
        r['bh_q_all'] = float(qv)
        r['holm_p_all'] = float(hv)

    # ------------------------------------------------------------- gates
    gate1_cells = {}
    gate1_pass = True
    for fold in ref.FOLDS:
        gate1_cells[fold] = {}
        for metric in ['brier', 'log_loss']:
            gate1_cells[fold][metric] = {}
            for ctype in ['game', 'date']:
                rr = [r for r in score_rows
                      if r['family'] == 'score_reg' and r['fold'] == fold
                      and r['metric'] == metric and r['cluster'] == ctype]
                if not rr:
                    gate1_cells[fold][metric][ctype] = dict(pass_gate=False, reason='missing')
                    gate1_pass = False
                    continue
                r = rr[0]
                ok = (r['estimate'] < 0 and r['ci95'][1] < 0 and
                      r['bh_q_family'] <= 0.05)
                gate1_cells[fold][metric][ctype] = dict(
                    estimate=r['estimate'], ci95=r['ci95'], p=r['p'],
                    bh_q_family=r['bh_q_family'], holm_p_family=r['holm_p_family'],
                    pass_gate=bool(ok))
                if not ok:
                    gate1_pass = False

    # gate 2: >= one regime, taker, proxy in {NB2_BASE, w0.50}, s>=4c, both folds,
    # both clusters ROI>0 CI>0, BH q<=0.05 (family roi_gate)
    key_map = {}
    for r in roi_rows:
        if r['family'] != 'roi_gate':
            continue
        k = (r['regime'], r['selection'], r['proxy'], r['spread_half'],
             r['fee_mode'], r['cluster'])
        key_map.setdefault(k, {})[r['fold']] = r
    gate2_cells = []
    for k, byf in key_map.items():
        if not all(f in byf for f in ref.FOLDS):
            continue
        ok = True
        detail = {}
        for f in ref.FOLDS:
            r = byf[f]
            cell_ok = (r['roi'] > 0 and r['ci95'][0] > 0 and r['bh_q_family'] <= 0.05)
            detail[f] = dict(roi=r['roi'], ci95=r['ci95'], p=r['p'],
                             bh_q_family=r['bh_q_family'], n_sel=r['n_sel'],
                             pass_gate=bool(cell_ok))
            if not cell_ok:
                ok = False
        if ok:
            gate2_cells.append(dict(regime=k[0], selection=k[1], proxy=k[2],
                                    spread_half=k[3], fee_mode=k[4], cluster=k[5],
                                    detail=detail))
    gate2_pass = len(gate2_cells) > 0

    deployable_fix = bool(gate1_pass)
    stress_survival = bool(gate2_pass)
    if deployable_fix and stress_survival:
        verdict = 'DEPLOYABLE FIX (COUNTERFACTUAL STRESS SURVIVAL)'
    elif deployable_fix:
        verdict = 'DEPLOYABLE FIX'
    elif stress_survival:
        verdict = 'EDGE (COUNTERFACTUAL STRESS SURVIVAL ONLY)'
    else:
        verdict = 'NO EDGE'

    # ------------------------------------------------------- F3 Dec-2026
    bcols = pd.read_parquet(OUT / 'fs_nba_base.parquet', columns=['season', 'date_et'])
    qall = pd.read_pickle(ROOT / 'data/nba_1q/player_q1.pkl')
    qall['date_s'] = qall['date'].astype(str)
    fwd = pd.read_parquet(OUT / 'fs_parlay_forward_legs.parquet',
                          columns=['sport', 'season', 'date', 'market', 'price_source',
                                   'ask', 'gid', 'player_key'])
    fwd_nba_dec = fwd[(fwd['sport'] == 'NBA') &
                      (fwd['date'].astype(str).str.startswith('2026-12'))]
    f30 = pd.read_parquet(OUT / 'fbq030_rows_dec2026.parquet')
    f3 = dict(
        status='not_estimable_no_dec2026_q1_checkpoint_state',
        fs_nba_base_seasons=sorted(bcols['season'].dropna().unique().tolist()),
        fs_nba_base_max_date=str(bcols['date_et'].max()),
        fs_nba_base_2026_27_rows=int((bcols['season'] == '2026-27').sum()),
        player_q1_max_date=str(qall['date_s'].max()),
        player_q1_dec2026_rows=int(qall['date_s'].str.startswith('2026-12').sum()),
        dec2026_kalshi_ask_rows_forward=int(len(fwd_nba_dec)),
        dec2026_kalshi_ask_sources=sorted(
            fwd_nba_dec['price_source'].dropna().unique().tolist()),
        dec2026_kalshi_ask_gids=int(fwd_nba_dec['gid'].nunique()),
        dec2026_q1_state_gids=int(len(set(
            fwd_nba_dec['gid'].astype(str)) & set(
            qall.loc[qall['date_s'].str.startswith('2026-12'),
                     'game_id'].astype(str)))),
        fbq030_dec2026_rows=int(len(f30)),
        fbq030_dec2026_has_player_key=bool('player' in f30.columns or
                                            'gid' in f30.columns),
        matched_rows_2026_27=0,
        note=('fs_nba_base has no 2026-27 rows (max date 2026-04-12) and '
              'player_q1 Q1 checkpoint state ends 2026-10-30, so there is no Q1 '
              'landmark state for Dec-2026. Dec-2026 Kalshi asks do exist '
              '(fs_parlay_forward_legs price_source=kalshi_ask, full-game '
              'player props only, no Q1 checkpoint/margin state and no join to '
              'player_q1 Q1 states; fbq030_rows_dec2026 has asks but no player/gid '
              'key). Zero temporal overlap -> F3 zero-refit sanity not estimable.'),
    )

    # -------------------------------------------------------------- result
    n_score = len(score_rows)
    n_roi = len(roi_rows)
    mult = dict(
        n_tests_total=int(len(all_rows)), n_score_tests=n_score, n_roi_cells=n_roi,
        n_score_reg=len(score_reg_idx), n_score_slices=len(score_slc_idx),
        n_roi_gate=len(gate_idx), n_roi_frontier=len(other_idx),
        n_bh_all_05=int(sum(1 for r in all_rows if r['bh_q_all'] <= 0.05)),
        n_holm_all_05=int(sum(1 for r in all_rows if r['holm_p_all'] <= 0.05)),
        n_bh_score_reg_05=int(sum(1 for i in score_reg_idx
                                  if score_rows[i]['bh_q_family'] <= 0.05)),
        n_bh_roi_gate_05=int(sum(1 for i in gate_idx
                                 if roi_rows[i]['bh_q_family'] <= 0.05)),
        min_bh_q_all=float(min(r['bh_q_all'] for r in all_rows)),
        min_holm_p_all=float(min(r['holm_p_all'] for r in all_rows)),
        min_bh_q_score_reg=float(min(score_rows[i]['bh_q_family']
                                     for i in score_reg_idx)),
        min_bh_q_roi_gate=float(min(roi_rows[i]['bh_q_family'] for i in gate_idx)),
    )

    best_frontier = sorted(
        [v for v in frontier.values() if v['break_even_half_spread'] is not None],
        key=lambda v: -(v['break_even_half_spread'] or 0))[:30]

    result = dict(
        study_id='FBQ-388',
        title=('Live Q1-End NBA Regime-Conditioned Break-Even Spread Frontier & '
               'Market-Efficiency Blend on FBQ-361 M_HYB (Blowout, B2B, Pace, Fav/Dog)'),
        generated='2026-12-23',
        verdict=verdict,
        deployable_fix=bool(deployable_fix),
        counterfactual_stress_survival=bool(stress_survival),
        edge_executable=False,
        gate_verdicts=dict(
            DEPLOYABLE_FIX=dict(
                passed=bool(deployable_fix),
                criteria=('M_HYB_REG beats unconditioned FBQ-361 M_HYB on pooled OOS '
                          'Brier AND log-loss in BOTH F1 and F2; estimate = loss(REG) - '
                          'loss(HYB); clustered 95% CI < 0 and BH q <= 0.05 for both '
                          'game and date clusters'),
                cells=gate1_cells,
            ),
            COUNTERFACTUAL_STRESS_SURVIVAL=dict(
                passed=bool(stress_survival),
                scope=('counterfactual stress grid, not live-ask-certified; no '
                       'executable live player-prop ask panel exists'),
                criteria=('at least one regime slice with positive post-fee taker ROI '
                          'against NB2_BASE or w=0.50 market-maker proxy at half-spread '
                          '>= 4c in BOTH F1 and F2; game- and date-clustered 95% CI > 0; '
                          'BH q <= 0.05 within pre-registered roi_gate family'),
                n_cells=int(len(gate2_cells)), cells=gate2_cells,
            ),
        ),
        data_audit=dict(
            source=('research/freebuff_runs/fs_nba_base.parquet + '
                    'data/nba_1q/player_q1.pkl (read-only)'),
            nba_audit=panel_audit, static_env=env_audit_static,
            f3_dec2026=f3,
            live_kalshi_quotes=dict(
                systematic_live_panel_exists=False,
                note=('no executable live player-prop ask/bid panel; all ROI cells are '
                      'counterfactual against transparent market-maker proxies '
                      '(P_LIN / P_EB / NB2_BASE / w-blends of P_LIN and M_HYB) with '
                      'exact Kalshi ceil fees.')),
        ),
        evaluation_design=dict(
            folds=ref.FOLDS,
            exclude_dates=sorted(ref.EXCLUDE_DATES),
            nov2829_exclusion='all calendar dates with month-day 11-28 or 11-29',
            bootstrap_draws=B_BOOT, seed=SEED,
            clustering='game (gid) and date (date_et) percentile bootstrap',
            w_grid=W_GRID, s_grid_half_spread=S_GRID,
            fee_formula=('taker ceil(0.07*p*(1-p)*100)/100; '
                         'maker ceil(0.0175*p*(1-p)*100)/100'),
            ask_construction=('ask_side = clip(p_mkt_side + s, 0.01, 0.99); '
                              'p_mkt(w) = (1-w)*P_LIN + w*M_HYB_base; '
                              'p_mkt_side = p_mkt for YES, 1-p_mkt for NO'),
            selections=dict(
                regime_only='trade every row of the regime slice (pure market-mispricing test)',
                model_gated=('within the regime slice, trade only when M_HYB_REG side '
                             'probability >= the market-maker mid (selection is '
                             'independent of s so ROI is monotone in s)')),
            break_even=('largest half-spread s with post-fee taker ROI >= 0; linear '
                        'interpolation between grid points; bootstrap CI from the same '
                        'cluster draws across the whole s curve; right-censored at 0.10'),
            multiplicity=('pre-registered families: score_reg (8), score_slices (56), '
                          'roi_gate (gate-2 cells), roi_frontier (all other ROI cells); '
                          'BH + Holm within family and over the full family'),
            regime_slices={k: v for k, v in REGIME_SLICES},
            reg_feats=REG_FEATS,
            hot_cold_cut=HOT_COLD_CUT,
        ),
        reproduction_fbq361=repro,
        models=dict(
            M_HYB='exact FBQ-361 M_HYB (M_TWO + logistic recalibration on logit(p_TWO) '
                  'and NBA_FEATS_R1 state features); reproduced bit-exact vs FBQ-361 JSON.',
            M_HYB_REG=('M_HYB plus train-only environment/regime conditioning features: '
                       'B2B, B2B x Q1 minutes, pregame |spread| buckets (4-8, >=8), '
                       'favorite status, implied team total z, Q1 margin x pregame spread '
                       'interaction, standardized Q1 output residual (hot/cold), '
                       'high/low implied game total.'),
            P_LIN='naive linear-pace Poisson (FBQ-361 market proxy)',
            P_EB='empirical-Bayes linear-pace Poisson (FBQ-361)',
            NB2_BASE='NB2 GLM with EB player dispersion (FBQ-361)',
            market_maker_blend='p_mkt(w) = (1-w)*P_LIN + w*M_HYB_base for w in W_GRID',
        ),
        fold_metrics=fold_metrics,
        fold_diagnostics=fold_diag,
        fold_env_fits=fold_env,
        multiplicity=mult,
        score_tests=score_rows,
        breakeven_frontier=dict(
            note=('counterfactual stress grid; not live-ask-certified'),
            n_cells=int(len(frontier)), cells=frontier,
            best_by_break_even=best_frontier,
        ),
        roi_cells=roi_rows,
    )
    (OUT / f'{STUDY}.json').write_text(
        json.dumps(ref._sanitize(result), indent=2, default=str))
    print('WROTE json', flush=True)
    write_report(result)
    return result


# ------------------------------------------------------------------- report
def _ci(ci):
    return 'n/a' if not ci else f'[{ci[0]:+.4f}, {ci[1]:+.4f}]'


def write_report(r):
    md = []
    na = r['data_audit']['nba_audit']
    gv = r['gate_verdicts']
    md.append('# FBQ-388 — Live Q1-End NBA Regime-Conditioned Break-Even Spread '
              'Frontier & Market-Efficiency Blend on FBQ-361 M_HYB\n')
    md.append(f"**Verdict: {r['verdict']}** — DEPLOYABLE_FIX="
              f"{r['deployable_fix']}, COUNTERFACTUAL_STRESS_SURVIVAL="
              f"{r['counterfactual_stress_survival']} (executable="
              f"{r['edge_executable']}). Full-family BH+Holm over "
              f"{r['multiplicity']['n_tests_total']} tests "
              f"({r['multiplicity']['n_score_tests']} OOS score tests + "
              f"{r['multiplicity']['n_roi_cells']} counterfactual ROI cells).\n")

    md.append('## 1. Data audit & FBQ-361 exact reproduction\n')
    md.append(f"- **Panel:** `fs_nba_base.parquet` {na['base_rows']:,} rows x "
              f"`data/nba_1q/player_q1.pkl` {na['q1_rows']:,} rows (Q1 checkpoint "
              f"t=12 min); open rows {na['rows_open']:,}, games {na['games']}, dates "
              f"{na['dates']}, seasons {na['seasons']}; Nov 28-29 excluded "
              f"({na['nov2829_dates_excluded']}).")
    md.append(f"- **Static environment:** spread_team mean "
              f"{r['data_audit']['static_env']['spread_team_mean']:.3f}, favorite "
              f"fraction {r['data_audit']['static_env']['is_fav_frac']:.3f}, B2B "
              f"fraction {r['data_audit']['static_env']['b2b_frac']:.3f}, team Q1 "
              f"margin mean {r['data_audit']['static_env']['q1_margin_signed_mean']:.2f}; "
              f"game totals derived from `player_q1` full-points sums for "
              f"{r['data_audit']['static_env']['game_total_games']} games.")
    md.append('- **Reproduction gate (asserted in code, tol 1e-9):**')
    md.append('| Fold | M_HYB Brier (this run) | FBQ-361 | M_HYB log-loss | FBQ-361 | '
              'train n | test n | gid overlap | date overlap |')
    md.append('|---|---:|---:|---:|---:|---:|---:|---:|---:|')
    for f, x in r['reproduction_fbq361'].items():
        md.append(f"| {f} | {x['m_hyb_brier']:.9f} | {x['ref_brier']:.9f} | "
                  f"{x['m_hyb_log_loss']:.9f} | {x['ref_log_loss']:.9f} | "
                  f"{x['n_train']:,} | {x['n_test']:,} | {x['gid_overlap']} | "
                  f"{x['date_overlap']} |")
    md.append('\n')

    md.append('## 2. Walk-forward folds\n')
    md.append('| Fold | Train seasons | Test season | Train n | Test n | Test games | '
              'Test dates | gid overlap | date overlap | R_eff |')
    md.append('|---|---|---|---:|---:|---:|---:|---:|---:|---:|')
    for f, fm in r['fold_metrics'].items():
        md.append(f"| {f} | {fm['train_seasons']} | {fm['test_seasons']} | "
                  f"{fm['n_train']:,} | {fm['n_test']:,} | {fm['n_games_test']} | "
                  f"{fm['n_dates_test']} | {fm['gid_overlap']} | {fm['date_overlap']} | "
                  f"{fm['R_eff']:.1f} |")
    md.append('\nNov 28-29 excluded from fitting and OOS (all calendar years); zero '
              'gid/date overlap asserted in code.\n')

    md.append('## 3. Train-only environment fits\n')
    md.append('| Fold | total OLS coef (a, b) | train games | exp game total median | '
              'implied team total sd | q1 resid sd (pts/reb/ast) | hot | cold | '
              'high-total (train/test) |')
    md.append('|---|---|---:|---:|---:|---|---:|---:|---|')
    for f, e in r['fold_env_fits'].items():
        sd = e['q1_resid_sd_by_stat']
        md.append(f"| {f} | {e['total_ols_coef'][0]:.2f}, {e['total_ols_coef'][1]:.3f} | "
                  f"{e['train_games']} | {e['exp_game_total_train_median']:.2f} | "
                  f"{e['implied_team_total_train_sd']:.3f} | "
                  f"{sd['points']:.2f}/{sd['rebounds']:.2f}/{sd['assists']:.2f} | "
                  f"{e['hot_frac_train']:.3f} | {e['cold_frac_train']:.3f} | "
                  f"{e['high_total_frac_train']:.3f}/{e['high_total_frac_test']:.3f} |")
    md.append('\nImplied team total = (train-fit expected game total from pregame pace + '
              'pregame expected team margin)/2; hot/cold Q1 = standardized Q1 output '
              'residual (train-only stat SD) >= +0.5 / <= -0.5.\n')

    md.append('## 4. Gate 1 — M_HYB_REG vs FBQ-361 M_HYB (pooled OOS)\n')
    md.append('Estimate = loss(M_HYB_REG) - loss(M_HYB); **CI < 0 = REG better**. '
              'BH within pre-registered `score_reg` family (8 tests).\n')
    md.append('| Fold | Metric | Cluster | n | delta | 95% CI | p | BH q | Holm | pass |')
    md.append('|---|---|---|---:|---:|---|---:|---:|---:|---|')
    for t in r['score_tests']:
        if t['family'] != 'score_reg':
            continue
        c = gv['DEPLOYABLE_FIX']['cells'][t['fold']][t['metric']][t['cluster']]
        md.append(f"| {t['fold']} | {t['metric']} | {t['cluster']} | {t['n']:,} | "
                  f"{t['estimate']:+.6f} | {_ci(t['ci95'])} | {t['p']:.4f} | "
                  f"{t['bh_q_family']:.4f} | {t['holm_p_family']:.4f} | "
                  f"{'YES' if c['pass_gate'] else 'NO'} |")
    md.append(f"\n**Gate DEPLOYABLE FIX passed = {gv['DEPLOYABLE_FIX']['passed']}** "
              f"(both folds, both metrics, both clusters: CI<0 and BH q<=0.05).\n")

    md.append('### 4b. Regime-slice score tests (secondary `score_slices` family)\n')
    md.append('| Fold | Slice | Metric | Cluster | n | delta | 95% CI | BH q |')
    md.append('|---|---|---|---|---:|---:|---|---:|')
    for t in r['score_tests']:
        if t['family'] != 'score_slices':
            continue
        if t['metric'] != 'brier' or t['cluster'] != 'game':
            continue
        md.append(f"| {t['fold']} | {t['scope']} | {t['metric']} | {t['cluster']} | "
                  f"{t['n']:,} | {t['estimate']:+.6f} | {_ci(t['ci95'])} | "
                  f"{t['bh_q_family']:.4f} |")
    md.append('')

    md.append('## 5. OOS calibration (pooled)\n')
    md.append('| Fold | Model | n | Event rate | Mean p | Brier | Log-loss | ECE |')
    md.append('|---|---|---:|---:|---:|---:|---:|---:|')
    for f, fm in r['fold_metrics'].items():
        gm = fm['models']['pooled']
        for mn in ['P_LIN', 'P_EB', 'NB2_BASE', 'M_HYB', 'M_HYB_REG']:
            x = gm[mn]
            md.append(f"| {f} | {mn} | {x['n']:,} | {x['event_rate']:.4f} | "
                      f"{x['mean_p']:.4f} | {x['brier']:.6f} | {x['log_loss']:.6f} | "
                      f"{x['ece']:.4f} |")
    md.append('')

    md.append('## 6. Break-even spread frontier s*(regime, market-maker proxy)\n')
    md.append('Counterfactual stress grid (explicitly **not live-ask-certified**). '
              'Ask side = clip(p_mkt_side + s, 0.01, 0.99); exact Kalshi taker ceil fee; '
              'selection = `model_gated` (M_HYB_REG side prob >= maker mid) unless noted. '
              's* = largest half-spread with post-fee taker ROI >= 0 '
              '(linear interpolation; `right_censored` means ROI still >= 0 at 10c, '
              'the grid maximum).\n')

    md.append('### 6a. s* matrix (model_gated, taker fee) — how far the edge survives '
              'as the maker gets smarter\n')
    proxies_order = ['w0.00', 'w0.25', 'w0.50', 'w0.70', 'w0.85', 'P_EB', 'NB2_BASE']
    cells = r['breakeven_frontier']['cells']
    for fold in ['F1', 'F2']:
        md.append(f'**{fold}** (values = s* in dollars; `>=0.10` = survives the full '
                  '10c grid)\n')
        md.append('| Regime | Side | ' + ' | '.join(proxies_order) + ' |')
        md.append('|---|---|' + '---:|' * len(proxies_order))
        for rname, rside in r['evaluation_design']['regime_slices'].items():
            row = [f'{rname}', rside]
            for px in proxies_order:
                v = cells.get(f'{fold}|{rname}|model_gated|{px}')
                if v is None:
                    row.append('n/a')
                    continue
                be = v['break_even_half_spread']
                row.append('>=0.10' if (be is not None and
                                        v['break_even_status'] == 'right_censored')
                           else ('n/a' if be is None else f'{be:.3f}'))
            md.append('| ' + ' | '.join(row) + ' |')
        md.append('')

    md.append('### 6b. Detail (model_gated, realistic/efficient proxies only)\n')
    md.append('| Fold | Regime | Side | Proxy | n | s* | s* 95% CI | '
              'ROI@0c | ROI@4c | ROI@10c | status |')
    md.append('|---|---|---|---|---:|---:|---|---:|---:|---:|---|')
    bf = [v for v in cells.values()
          if v['selection'] == 'model_gated' and
          v['proxy'] in ('w0.50', 'w0.70', 'w0.85', 'P_EB', 'NB2_BASE')]
    bf = sorted(bf, key=lambda v: (-(v['break_even_half_spread'] or -1),
                                   v['fold'], v['regime'], v['proxy']))
    for v in bf[:48]:
        roi = v['roi_by_spread']
        be = v['break_even_half_spread']
        be_s = 'n/a' if be is None else f'{be:.4f}'
        md.append(f"| {v['fold']} | {v['regime']} | {v['side']} | "
                  f"{v['proxy']} | {v['n_sel']:,} | {be_s} | "
                  f"{_ci(v['break_even_ci95'])} | {roi[0]:+.4f} | {roi[2]:+.4f} | "
                  f"{roi[-1]:+.4f} | {v['break_even_status']} |")
    md.append('\nFull grid (all proxies, both selections, both fee modes, both clusters) '
              'is in the JSON `breakeven_frontier.cells` and `roi_cells`.\n')

    md.append('## 7. Gate 2 — counterfactual stress survival (taker, s >= 4c)\n')
    md.append('Pre-registered `roi_gate` family = regime x {NB2_BASE, w0.50} x '
              's in {4c,6c,8c,10c} x F1/F2 x {game,date} x {regime_only, model_gated}, '
              'taker fee only.\n')
    md.append(f"- BH<=0.05 within `roi_gate`: {r['multiplicity']['n_bh_roi_gate_05']}/"
              f"{r['multiplicity']['n_roi_gate']}; min BH q="
              f"{r['multiplicity']['min_bh_q_roi_gate']:.6g}.")
    md.append(f"- Cells passing in BOTH folds with CI>0 and BH q<=0.05: "
              f"{len(gv['COUNTERFACTUAL_STRESS_SURVIVAL']['cells'])}.")
    md.append(f"**Gate COUNTERFACTUAL_STRESS_SURVIVAL passed = "
              f"{gv['COUNTERFACTUAL_STRESS_SURVIVAL']['passed']}**\n")
    if gv['COUNTERFACTUAL_STRESS_SURVIVAL']['cells']:
        md.append('| Regime | Selection | Proxy | s | Cluster | F1 ROI | F1 CI | '
                  'F1 BH q | F2 ROI | F2 CI | F2 BH q |')
        md.append('|---|---|---|---:|---|---:|---|---:|---:|---|---:|')
        for c in gv['COUNTERFACTUAL_STRESS_SURVIVAL']['cells'][:30]:
            d = c['detail']
            md.append(f"| {c['regime']} | {c['selection']} | {c['proxy']} | "
                      f"{c['spread_half']:.2f} | {c['cluster']} | "
                      f"{d['F1']['roi']:+.4f} | {_ci(d['F1']['ci95'])} | "
                      f"{d['F1']['bh_q_family']:.4f} | {d['F2']['roi']:+.4f} | "
                      f"{_ci(d['F2']['ci95'])} | {d['F2']['bh_q_family']:.4f} |")
        md.append('')
    else:
        md.append('\nNo regime slice survives the >=4c gate in both folds.\n')

    md.append('## 8. Multiplicity & verdicts\n')
    mult = r['multiplicity']
    md.append(f"- Full family: {mult['n_tests_total']} tests "
              f"({mult['n_score_tests']} score + {mult['n_roi_cells']} ROI); "
              f"BH<=0.05 {mult['n_bh_all_05']}, Holm<=0.05 {mult['n_holm_all_05']}; "
              f"min BH q={mult['min_bh_q_all']:.6g}, min Holm p="
              f"{mult['min_holm_p_all']:.6g}.")
    md.append(f"- `score_reg` BH<=0.05: {mult['n_bh_score_reg_05']}/"
              f"{mult['n_score_reg']} (min q={mult['min_bh_q_score_reg']:.6g}); "
              f"`roi_gate` BH<=0.05: {mult['n_bh_roi_gate_05']}/"
              f"{mult['n_roi_gate']} (min q={mult['min_bh_q_roi_gate']:.6g}).")
    md.append(f"- **F3 Dec-2026 zero-refit:** status="
              f"`{r['data_audit']['f3_dec2026']['status']}` — "
              f"{r['data_audit']['f3_dec2026']['note']}\n")

    md.append('## 9. Regime definitions (pre-registered)\n')
    for k, v in r['evaluation_design']['regime_slices'].items():
        md.append(f"- **{k}** -> buy {v}")
    md.append('')
    md.append(f"Features fed to the M_HYB recalibration layer: "
              f"{', '.join(r['evaluation_design']['reg_feats'])} "
              f"(all train-only fits; hot/cold cut = "
              f"{r['evaluation_design']['hot_cold_cut']}).\n")

    md.append('## 10. Artifacts & hygiene\n')
    md.append(f"- Script: `research/freebuff_runs/{STUDY}.py`")
    md.append(f"- JSON: `research/freebuff_runs/{STUDY}.json`")
    md.append(f"- Report: `research/freebuff_runs/{STUDY}.md`")
    md.append('- Read-only parquet/pkl inputs only; no SQLite opened; no bets/APIs/secrets/'
              'live processes; no raw prediction dumps written; no git push.')
    (OUT / f'{STUDY}.md').write_text('\n'.join(md) + '\n')
    print('WROTE md', flush=True)


def ref_summary(res):
    mult = res['multiplicity']
    return dict(
        verdict=res['verdict'],
        deployable=res['deployable_fix'],
        stress_survival=res['counterfactual_stress_survival'],
        tests=mult['n_tests_total'], bh05=mult['n_bh_all_05'],
        holm05=mult['n_holm_all_05'],
        score_reg_bh05=mult['n_bh_score_reg_05'],
        roi_gate_bh05=mult['n_bh_roi_gate_05'],
        repro={k: [v['m_hyb_brier'], v['m_hyb_log_loss']]
               for k, v in res['reproduction_fbq361'].items()},
    )


if __name__ == '__main__':
    res = run()
    print('SUMMARY', json.dumps(ref_summary(res), indent=1))
