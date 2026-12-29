"""Phase 5 player-performance matchup features: full multi-season walk-forward evaluation vs market.
Market dataset: research/freebuff_runs/fs_nba_base.parquet (same NBA consensus main-line rows used by the Dec 16
edge-breakthrough m4 blend study; nv_over = de-vigged consensus over probability; po/pu = vigged).
Folds (no gid overlap; strictly chronological): F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26.
Per stat (pts, reb, ast, tpm) and fold:
  MKT  : p = nv_over (raw de-vigged market)
  B1   : logistic(a + b*logit(nv_over)) fit on train  (market recalibrated, B1_mkt)
  FAM  : B1 + standardized family features (L2 logistic, C fixed 0.5, no tuning on test)
Inference: game-clustered bootstrap (2000 reps) of mean per-row loss difference; one-sided p = share of reps >= 0.
Holm across all primary (family x stat) tests. Standalone stat model + blend weight mirrors m4 (logistic on
[logit p_stat, logit p_mkt] fit on train).
"""
import pandas as pd, numpy as np, os, json, sys
from scipy.stats import norm
from scipy.special import logit, expit
from sklearn.linear_model import LogisticRegression, Ridge
H = os.path.dirname(os.path.abspath(__file__)); C = os.path.join(H, 'cache')
RNG = np.random.default_rng(20261217)
STATS = ['pts', 'reb', 'ast', 'tpm']
FOLDS = [(['2023-24'], '2024-25'), (['2023-24', '2024-25'], '2025-26')]
def load():
    b = pd.read_parquet('/workspace/master-betting/research/freebuff_runs/fs_nba_base.parquet',
        columns=['gid', 'pid', 'date_et', 'season', 'stat', 'line', 'nv_over', 'po', 'pu', 'over', 'actual', 'mean_stat', 'sd_stat', 'min_mean', 'n_prior'])
    b['gid'] = b.gid.astype(str); b['pid'] = b.pid.astype(str)
    f1 = pd.read_parquet(os.path.join(C, 'f1_player_game.parquet')); f1 = f1.drop(columns=['team', 'date', 'season'])
    f23 = pd.read_parquet(os.path.join(C, 'f23_player_game.parquet')).drop(columns=['team', 'opp', 'home'])
    d = b.merge(f1, on=['gid', 'pid'], how='left').merge(f23, on=['gid', 'pid'], how='left')
    d['sd_stat'] = d.sd_stat.fillna(d.groupby('stat').sd_stat.transform('median')); d['mean_stat'] = d.mean_stat.fillna(d.line)
    d['min_mean'] = d.min_mean.fillna(d.min_mean.median()); d = d[d.actual.notna() & d.nv_over.notna()].copy()
    d['cov_f1'] = d.n_reg.notna(); d['cov_f23'] = d.team_spread.notna()
    return d
PRIMARY = {'F1pre': {'pts': 'boost_pts', 'reb': 'boost_reb', 'ast': 'boost_ast', 'tpm': 'boost_tpm'},
           'F2': {s: 'b8_st' for s in ['pts', 'reb', 'ast', 'tpm']},
           'F3': {'pts': 'rim_x_rate', 'reb': 'dreb_x_oppmiss', 'ast': 'opp_ast_fgm', 'tpm': 't3_x_rate'}}
def feats(d, fam, s):
    if fam.startswith('P_'):  # parsimonious: one theory-chosen primary feature per family x stat
        return feats(d, fam[2:], s)[[PRIMARY[fam[2:]][s]]]
    if fam.startswith('R_'):  # same features, strong L2 (C=0.02)
        return feats(d, fam[2:], s)
    sd = d.sd_stat.clip(lower=0.5)
    F = {}
    if fam in ('F1pre', 'F1or'):
        f = 'pre' if fam == 'F1pre' else 'or'
        m = {'pts': ['pts', 'usg'], 'reb': ['reb', 'dreb', 'oreb'], 'ast': ['ast', 'usg'], 'tpm': ['tpm']}[s]
        for x in m: F[f'boost_{x}'] = d[f'boost_{x}_{f}'] / sd
        F['boost_min'] = d[f'boost_min_{f}'] / 10; F['d_vac_min'] = d[f'd_vac_min_{f}'] / 30
        F['d_vac_usg'] = d[f'd_vac_usg_{f}'] / 15; F['d_nout'] = d[f'd_nout_{f}']
        F['samepos_vac'] = d[f'vac_min_samepos_{f}'] / 30
    if fam == 'F2':
        ts = d.team_spread; ab = ts.abs(); st = d.starter_rate10.fillna(0.5); mm = d.min_mean / 36
        b8 = (ab - 8).clip(lower=0); b12 = (ab - 12).clip(lower=0); fav = (ts < 0).astype(float)
        F.update(b8_st=b8 * st, b12_st=b12 * st, b8_bench=b8 * (1 - st), b8_mm=b8 * mm, b8_fav_st=b8 * fav * st,
                 ab_st=ab * st, tot_dev=(d.total - 225) / 10, tot_dev_mm=(d.total - 225) / 10 * mm, ts=ts / 10)
    if fam == 'F3':
        rs, ts3, fr = d.p_rim_share, d.p_3pa_share, d.p_fta_rate
        if s == 'pts':
            F.update(rim_x_rate=rs * d.def_rim_rate_dev, rim_x_fg=rs * d.def_rim_fg_dev, t3_x_rate=ts3 * d.def_3pa_rate_dev,
                     t3_x_fg=ts3 * d.def_3p_fg_dev, ft_x_rate=fr * d.def_fta_rate_dev, ft_x_ref=fr * d.ref_fta, ft_x_pf=fr * d.def_pf_pg_dev,
                     rim_rate=d.def_rim_rate_dev, rim_fg=d.def_rim_fg_dev, ref_fta=d.ref_fta)
        if s == 'tpm':
            F.update(t3_rate=d.def_3pa_rate_dev, t3_fg=d.def_3p_fg_dev, t3_x_rate=ts3 * d.def_3pa_rate_dev, mid_rate=d.def_mid_rate_dev)
        if s == 'reb':
            F.update(dreb_x_oppmiss=d.p_dreb_pm * d.off_miss_pg_dev, dreb_x_opporeb=d.p_dreb_pm * d.def_oreb_pct_dev,
                     oreb_x_ownmiss=d.p_oreb_pm * d.own_miss_pg_dev, oreb_x_oppdreb=d.p_oreb_pm * d.def_dreb_pct_dev,
                     oppmiss=d.off_miss_pg_dev, opp_dreb=d.def_dreb_pct_dev, ref_pf=d.ref_pf)
        if s == 'ast':
            F.update(opp_ast_fgm=d.def_ast_per_fgm_dev, opp_rim_fg=d.def_rim_fg_dev, opp_3p_fg=d.def_3p_fg_dev, opp_rim_rate=d.def_rim_rate_dev)
    if fam == 'COMB':
        for g in ('F1pre', 'F2', 'F3'):
            for k, v in feats(d, g, s).items(): F[g + ':' + k] = v
    return pd.DataFrame(F, index=d.index).astype(float)
def ll(p, y): p = np.clip(p, 1e-6, 1 - 1e-6); return -(y * np.log(p) + (1 - y) * np.log(1 - p))
def fitpred(tr, te, cols_tr, cols_te, C_=0.5):
    # market logit is scaled x20 so the L2 penalty effectively applies only to the matchup features (not the market slope)
    Xtr = np.c_[20 * logit(np.clip(tr.nv_over, .01, .99))]; Xte = np.c_[20 * logit(np.clip(te.nv_over, .01, .99))]
    if cols_tr is not None:
        mu, sdv = cols_tr.mean(), cols_tr.std().replace(0, 1)
        A = ((cols_tr - mu) / sdv).clip(-5, 5).fillna(0).values; B = ((cols_te - mu) / sdv).clip(-5, 5).fillna(0).values
        Xtr = np.c_[Xtr, A]; Xte = np.c_[Xte, B]
    m = LogisticRegression(C=C_, max_iter=2000).fit(Xtr, tr.over)
    return m.predict_proba(Xte)[:, 1], m
def boot(diff, gid, B=2000):
    g = pd.Series(diff).groupby(pd.Series(gid).values); s = g.sum().values; n = g.size().values
    idx = RNG.integers(0, len(s), (B, len(s)))
    bm = s[idx].sum(1) / n[idx].sum(1)
    return float(diff.mean()), float(np.percentile(bm, 2.5)), float(np.percentile(bm, 97.5)), float(max((bm >= 0).mean(), 1 / B))
def stat_model(tr, te, Ftr, Fte):
    # standalone projection (no market input): mean_stat + ridge on features; p via normal with train-scaled sd
    r_tr = tr.actual - tr.mean_stat
    if Ftr is not None:
        mu, sdv = Ftr.mean(), Ftr.std().replace(0, 1)
        A = ((Ftr - mu) / sdv).clip(-5, 5).fillna(0).values; Bm = ((Fte - mu) / sdv).clip(-5, 5).fillna(0).values
        rg = Ridge(alpha=10).fit(A, r_tr); proj_tr = tr.mean_stat + rg.predict(A); proj_te = te.mean_stat + rg.predict(Bm)
    else:
        proj_tr, proj_te = tr.mean_stat, te.mean_stat
    sc = np.std((tr.actual - proj_tr) / tr.sd_stat.clip(lower=0.5))
    pst = lambda d, pr: np.clip(1 - norm.cdf((d.line - pr) / (d.sd_stat.clip(lower=0.5) * sc)), .01, .99)
    p_tr, p_te = pst(tr, proj_tr), pst(te, proj_te)
    X = lambda d, p: np.c_[logit(p), logit(np.clip(d.nv_over, .01, .99))]
    lr = LogisticRegression(C=1.0).fit(X(tr, p_tr), tr.over)
    w = lr.coef_[0]; wm = float(abs(w[0]) / (abs(w[0]) + abs(w[1])))
    lr2 = LogisticRegression(C=1.0).fit(X(te, p_te), te.over); w2 = lr2.coef_[0]  # diagnostic only (fit on test)
    return dict(mae_proj=float(np.mean(np.abs(te.actual - proj_te))), rmse_proj=float(np.sqrt(np.mean((te.actual - proj_te) ** 2))),
                mae_line=float(np.mean(np.abs(te.actual - te.line))), rmse_line=float(np.sqrt(np.mean((te.actual - te.line) ** 2))),
                blend_w_model_trainfit=wm, blend_w_model_testfit_diag=float(abs(w2[0]) / (abs(w2[0]) + abs(w2[1]))),
                brier_pstat=float(np.mean((p_te - te.over) ** 2)), brier_blend=float(np.mean((lr.predict_proba(X(te, p_te))[:, 1] - te.over) ** 2)))
def bands(p, y, pm):
    e = [0, .35, .45, .55, .65, 1.01]; out = []
    for lo, hi in zip(e[:-1], e[1:]):
        k = (p >= lo) & (p < hi)
        if k.sum(): out.append(dict(band=f'{lo:.2f}-{hi:.2f}', n=int(k.sum()), mean_p=float(p[k].mean()), mean_mkt=float(pm[k].mean()), hit=float(y[k].mean())))
    return out
def main():
    d = load()
    cov = d.groupby('season').agg(rows=('gid', 'size'), games=('gid', 'nunique'), cov_f1=('cov_f1', 'mean'), cov_f23=('cov_f23', 'mean')).reset_index()
    print(cov.to_string())
    fams = ['F1pre', 'F1or', 'F2', 'F3', 'COMB', 'P_F1pre', 'P_F2', 'P_F3', 'R_F1pre', 'R_F2', 'R_F3', 'R_COMB']
    preds = []; res = {'coverage': cov.to_dict('records'), 'cells': [], 'stat_model': [], 'coefs': []}
    for s in STATS:
        ds = d[d.stat == s]
        for tr_s, te_s in FOLDS:
            tr = ds[ds.season.isin(tr_s)]; te = ds[ds.season == te_s]
            assert not set(tr.gid) & set(te.gid) and tr.date_et.max() < te.date_et.min()
            out = te[['gid', 'date_et', 'season', 'over', 'nv_over']].copy(); out['stat'] = s
            out['p_B1'], _ = fitpred(tr, te, None, None)
            res['stat_model'].append(dict(stat=s, fold=te_s, family='base', **stat_model(tr, te, None, None)))
            for fam in fams:
                Ftr, Fte = feats(tr, fam, s), feats(te, fam, s)
                out['p_' + fam], m = fitpred(tr, te, Ftr, Fte, 0.02 if fam.startswith('R_') else 0.5)
                res['coefs'].append(dict(stat=s, fold=te_s, family=fam, coef=dict(zip(['logit_mkt'] + list(Ftr.columns), map(float, m.coef_[0])))))
                if not fam.startswith('R_'): res['stat_model'].append(dict(stat=s, fold=te_s, family=fam, **stat_model(tr, te, Ftr, Fte)))
            preds.append(out)
    P = pd.concat(preds); P.to_parquet(os.path.join(H, 'oos_predictions.parquet'))
    y = P.over.values
    for fam in ['B1'] + fams:
        for s in STATS + ['ALL']:
            for fold in ['2024-25', '2025-26', 'pooled']:
                k = np.ones(len(P), bool)
                if s != 'ALL': k &= (P.stat == s).values
                if fold != 'pooled': k &= (P.season == fold).values
                pf_, pm, pb, yy, g = P['p_' + fam].values[k], P.nv_over.values[k], P.p_B1.values[k], y[k], P.gid.values[k]
                cell = dict(family=fam, stat=s, fold=fold, n=int(k.sum()), games=int(len(set(g))),
                            brier=float(np.mean((pf_ - yy) ** 2)), brier_mkt=float(np.mean((pm - yy) ** 2)),
                            ll=float(ll(pf_, yy).mean()), ll_mkt=float(ll(pm, yy).mean()))
                for ref, pr in (('mkt', pm), ('B1', pb)):
                    if fam == 'B1' and ref == 'B1': continue
                    for met, f in (('brier', lambda p: (p - yy) ** 2), ('ll', lambda p: ll(p, yy))):
                        m_, lo, hi, p = boot(f(pf_) - f(pr), g)
                        cell[f'd{met}_vs_{ref}'] = m_; cell[f'd{met}_vs_{ref}_ci'] = [lo, hi]; cell[f'p_{met}_vs_{ref}'] = p
                if fold == 'pooled' and s == 'ALL': cell['bands'] = bands(pf_, yy, pm)
                res['cells'].append(cell)
    # Holm over ALL tested variants (12 families/variants x 4 stats = 48), pooled, dBrier vs B1
    prim = [c for c in res['cells'] if c['family'] in fams and c['stat'] in STATS and c['fold'] == 'pooled']
    ps = sorted([(c['p_brier_vs_B1'], i) for i, c in enumerate(prim)]); M = len(ps); run = 0
    for r, (p, i) in enumerate(ps):
        run = max(run, min(1, (M - r) * p)); prim[i]['holm_p_brier_vs_B1'] = run
    for c in prim:
        fl = [x for x in res['cells'] if x['family'] == c['family'] and x['stat'] == c['stat'] and x['fold'] != 'pooled']
        c['gate'] = bool(c['dbrier_vs_mkt'] < 0 and c['dll_vs_mkt'] < 0 and c['dbrier_vs_B1'] < 0 and c['dll_vs_B1'] < 0
                         and c['dbrier_vs_B1_ci'][1] < 0 and c['dbrier_vs_mkt_ci'][1] < 0 and all(x['dbrier_vs_B1'] < 0 and x['dbrier_vs_mkt'] < 0 for x in fl)
                         and c['holm_p_brier_vs_B1'] < 0.05)
    res['holm_m'] = M
    json.dump(res, open(os.path.join(H, 'results.json'), 'w'), indent=1, default=float)
    T = pd.DataFrame([{k: v for k, v in c.items() if k != 'bands'} for c in res['cells']])
    T.to_csv(os.path.join(H, 'cells.csv'), index=False)
    cols = ['family', 'stat', 'fold', 'n', 'dbrier_vs_mkt', 'dbrier_vs_B1', 'dll_vs_B1', 'p_brier_vs_B1']
    print(T[T.stat == 'ALL'][cols].to_string())
    print(pd.DataFrame(prim)[['family', 'stat', 'dbrier_vs_mkt', 'dbrier_vs_B1', 'dbrier_vs_B1_ci', 'dll_vs_B1', 'holm_p_brier_vs_B1', 'gate']].to_string())
if __name__ == '__main__': main()
