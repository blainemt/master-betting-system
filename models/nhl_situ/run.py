"""Run the frozen nhl_situ study. `--smoke` = 2023-24 training season only (debug; no confirmatory numbers)."""
import json, sys, math
from pathlib import Path
OUT = Path(__file__).resolve().parents[2] / "research/nhl_factors"
import numpy as np, pandas as pd
from sklearn.linear_model import PoissonRegressor
from models.nhl_situ import analysis as A
from models.nhl_situ.parse import ROOT

SMOKE = '--smoke' in sys.argv


def sa_model(g):
    """Standalone team-goal Poisson; fit on seasons < S. Adds lam_sa_h/a and q per season."""
    lg = 3.05
    def shr(x, n): w = np.minimum(n, 29) / (np.minimum(n, 29) + 15); return np.log(w * x.fillna(lg) + (1 - w) * lg)
    g['att_h'] = shr(g.gf_h, g.n_prior_h); g['att_a'] = shr(g.gf_a, g.n_prior_a)
    g['def_h'] = shr(g.ga_h_ew, g.n_prior_h); g['def_a'] = shr(g.ga_a_ew, g.n_prior_a)
    reg_h = g.gf_h_fin - ((g.so_h) & (g.gf_h_fin > g.ga_h_fin)).astype(int); reg_a = g.ga_h_fin - ((g.so_h) & (g.ga_h_fin > g.gf_h_fin)).astype(int)
    g['reg_h'], g['reg_a'] = reg_h, reg_a
    g['lam_sa_h'] = np.nan; g['lam_sa_a'] = np.nan; g['q'] = np.nan
    for S in sorted(g.season.unique()):
        tr = g[(g.season < S)] if S > 2023 else g[(g.season == 2023) & (g.date < '2023-12-01')]
        Xh = np.column_stack([np.ones(len(tr)), tr.att_h, tr.def_a]); Xa = np.column_stack([np.zeros(len(tr)), tr.att_a, tr.def_h])
        m = PoissonRegressor(alpha=0, max_iter=500).fit(np.vstack([Xh, Xa]), np.concatenate([tr.reg_h, tr.reg_a]))
        te = g.season == S
        g.loc[te, 'lam_sa_h'] = m.predict(np.column_stack([np.ones(te.sum()), g.loc[te, 'att_h'], g.loc[te, 'def_a']]))
        g.loc[te, 'lam_sa_a'] = m.predict(np.column_stack([np.zeros(te.sum()), g.loc[te, 'att_a'], g.loc[te, 'def_h']]))
        ot = tr[tr.ot]; g.loc[te, 'q'] = (ot.gf_h_fin > ot.ga_h_fin).mean() if len(ot) else .5
    return g


def main():
    g = A.load_games()
    # keep final scores separately (gf_h etc. are EW features in team_feats? no: tf has gf EW; merged tg gf overwrote) -> rebuild
    tg = pd.read_pickle(f'{ROOT}/projection_cache/nhl_situ/team_games.pkl'); hh = tg[tg.home][['gid', 'gf', 'ga']].rename(columns={'gf': 'gf_h_fin', 'ga': 'ga_h_fin'})
    g = g.merge(hh, on='gid')
    g['y_ml'] = (g.gf_h_fin > g.ga_h_fin).astype(float); g['margin'] = g.gf_h_fin - g.ga_h_fin; g['total'] = g.gf_h_fin + g.ga_h_fin
    g['ot'] = g.ot_h
    g = g.rename(columns={'ga_h': 'ga_h_ew', 'ga_a': 'ga_a_ew'})
    g = g[g.n_prior_h.notna()]
    if SMOKE: g = g[g.season == 2023]
    g = g.reset_index(drop=True)
    g = sa_model(g)
    # market-anchored λ
    lam = [A.solve_ma(r.close_p_ml, r.close_p_over, r.close_tot, r.q) if np.isfinite([r.close_p_ml, r.close_p_over, r.close_tot]).all() else (np.nan, np.nan) for r in g.itertuples()]
    g['lam_h'] = [x[0] for x in lam]; g['lam_a'] = [x[1] for x in lam]
    g['cl'] = g.date
    g.to_pickle(OUT / 'games_analysis.pkl')
    res = dict(meta=dict(games=len(g), games_with_close=int(g.close_p_ml.notna().sum()), by_season=g.groupby('season').close_p_ml.apply(lambda s: [int(len(s)), int(s.notna().sum())]).to_dict(),
                         refs_cov=float(g.ref_rate_h.notna().mean())), tests={}, models={}, gaps={}, calib={}, ladder={}, open_close={})
    # ---------------- single-factor game tests
    F = A.game_factors(g)
    for k, (mk, f, dr) in F.items():
        p, y, dp, dn = A.market_cols(g, mk)
        df = pd.DataFrame(dict(r=y - p, y=y, p=p, dpos=dp, dneg=dn, season=g.season, cl=g.cl))
        s = f * (dr if dr else 1)
        t = A.corr_test(df.loc[(g.date >= '2023-11-01').values], s[(g.date >= '2023-11-01').values], two_sided=dr == 0)
        t25 = A.corr_test(df.loc[(g.season >= 2025).values], s[(g.season >= 2025).values], two_sided=dr == 0)
        t['all_period_p'] = t.get('p'); t['p'] = t25.get('p')
        t['selection2024'] = A.corr_test(df.loc[(g.season == 2024).values], s[(g.season == 2024).values], two_sided=dr == 0)
        t.update(market=mk, dir=dr, y2025=t25, paper=A.paper_factor(df, s) if not SMOKE else None)
        # secondary: open→close move toward signed side
        po, _, dpo, dno = A.market_cols(g, mk, 'open')
        mv = pd.DataFrame(dict(r=p - po, cl=g.cl))
        t['open_close'] = A.corr_test(mv, s)
        res['tests'][k] = t
        print(k, mk, t['n'], t.get('corr'), t.get('p'), flush=True)
    # ---------------- props
    d = A.load_props()
    if SMOKE: d = d[d.season == 2023]
    d = d.reset_index(drop=True)
    PF = A.prop_factors(d, g)
    d['cl'] = d.gid
    for k, (mk, f, dr) in PF.items():
        z = d[d.mkt == mk]
        df = pd.DataFrame(dict(r=z.y - z.market_p, y=z.y, p=z.market_p, dpos=z.med_over, dneg=z.med_under, season=z.season, cl=z.cl))
        s = f[z.index] * dr
        t = A.corr_test(df, s); t25 = A.corr_test(df[(z.season >= 2025).values], s[(z.season >= 2025).values])
        t['all_period_p'] = t.get('p'); t['p'] = t25.get('p')
        t['selection2024'] = A.corr_test(df[(z.season == 2024).values], s[(z.season == 2024).values])
        t.update(market=mk, dir=dr, y2025=t25, paper=A.paper_factor(df, s) if not SMOKE else None)
        res['tests'][k] = t
        print(k, mk, t['n'], t.get('corr'), t.get('p'), flush=True)
    if SMOKE:
        print(json.dumps(res['meta'])); return
    # ---------------- combined models
    gfe = [c for c in g.columns if c.endswith(('_h', '_a')) and c.split('_')[0] in ('rest', 'b2b', 'three', 'tz', 'east', 'travel', 'trip', 'homecoming', 'backup', 'goalie', 'g', 'pdo10', 'sh10', 'shot', 'comeback', 'pull', 'en', 'ppg', 'pens', 'block', 'hits', 'fo', 'miss', 'bottom', 'ref', 'rink', 'divisional')]
    gfe = [c for c in gfe if g[c].dtype != object and c not in ('goalie_h', 'goalie_a') and not c.startswith(('gf', 'ga'))]
    res['meta']['game_features'] = gfe
    for mk in ('ML', 'TOT', 'PL'):
        p, y, dp, dn = A.market_cols(g, mk)
        df = pd.concat([g[gfe], pd.DataFrame(dict(p=p, y=y, dpos=dp, dneg=dn, season=g.season, cl=g.cl))], axis=1).dropna(subset=['p', 'y']).reset_index(drop=True)
        C = A.choose_C(df, gfe)
        df['ridge'] = A.walk_forward(df, gfe, 'ridge', C); df['gbm'] = A.walk_forward(df, gfe, 'gbm')
        if mk == 'ML':
            df = df.merge(g[['p_dummy']] if False else pd.DataFrame(), how='left', left_index=True, right_index=True) if False else df
        for c in ('ridge', 'gbm'):
            res['models'][f'C-{mk}-{c.upper()}'] = dict(C=C if c == 'ridge' else None, test=A.dll_test(df, c), paper=A.paper_model(df, c))
            res['gaps'][f'{mk}-{c}'] = A.gap_buckets(df, c); res['calib'][f'{mk}-{c}'] = A.calib_bins(df[df.season >= 2025][c], df[df.season >= 2025].y)
        res['calib'][f'{mk}-market'] = A.calib_bins(df[df.season >= 2025].p, df[df.season >= 2025].y)
        print(mk, res['models'][f'C-{mk}-RIDGE']['test'], res['models'][f'C-{mk}-GBM']['test'], flush=True)
    # standalone model on ML/TOT/PL, gap buckets
    sa_rows = []
    for r in g.itertuples():
        if not np.isfinite([r.lam_sa_h, r.lam_sa_a]).all(): sa_rows.append({}); continue
        L = A.ladder(A.joint(r.lam_sa_h, r.lam_sa_a), r.q); sa_rows.append(L)
    SA = pd.DataFrame(sa_rows, index=g.index)
    sa_ml = SA['home_win']
    sa_tot = pd.Series([SA.loc[i, f'tot_over_{t}'] if isinstance(t, float) and np.isfinite(t) and f'tot_over_{t}' in SA.columns else np.nan for i, t in zip(g.index, g.close_tot)], index=g.index)
    sa_pl = pd.Series([(SA.loc[i, 'home_margin_gt_1.5'] if fh else 1 - SA.loc[i, 'home_margin_gt_-1.5']) if fh in (True, False) and 'home_margin_gt_1.5' in SA.columns else np.nan for i, fh in zip(g.index, g.close_pl_fav_home)], index=g.index)
    for mk, col in (('ML', sa_ml), ('TOT', sa_tot), ('PL', sa_pl)):
        p, y, dp, dn = A.market_cols(g, mk)
        df = pd.DataFrame(dict(sa=col, p=p, y=y, dpos=dp, dneg=dn, season=g.season, cl=g.cl)).dropna(subset=['p', 'y'])
        res['gaps'][f'{mk}-standalone'] = A.gap_buckets(df, 'sa'); res['calib'][f'{mk}-standalone'] = A.calib_bins(df[df.season >= 2025].sa, df[df.season >= 2025].y)
        res['models'][f'SA-{mk}'] = dict(test=A.dll_test(df.rename(columns={'sa': 'sa'}), 'sa'), paper=A.paper_model(df, 'sa'))
    # ladder calibration: MA vs SA at alt thresholds, 2024 and 2025+
    MA = pd.DataFrame([A.ladder(A.joint(r.lam_h, r.lam_a), r.q) if np.isfinite([r.lam_h, r.lam_a]).all() else {} for r in g.itertuples()], index=g.index)
    Y = pd.DataFrame([A.outcomes_ladder(r) for r in pd.DataFrame(dict(gf_h=g.gf_h_fin, ga_h=g.ga_h_fin)).itertuples()], index=g.index)
    for name, P in (('MA', MA), ('SA', SA)):
        for per, m in (('2024', g.season == 2024), ('2025+', g.season >= 2025)):
            ok = m & P.notna().all(axis=1) & MA.notna().all(axis=1)
            pv = P[ok].values.ravel(); yv = Y.loc[ok, P.columns].values.ravel()
            brier = {c: float(((P.loc[ok, c] - Y.loc[ok, c]) ** 2).mean()) for c in P.columns}
            hi = pv >= 0.8; lo = pv <= 0.2
            res['ladder'][f'{name}-{per}'] = dict(games=int(ok.sum()), brier_mean=float(np.mean(list(brier.values()))), brier=brier,
                                                 bins=A.calib_bins(pv, yv, edges=(0.5, 0.6, 0.7, 0.8, 0.85, 0.9, 0.95, 1.0001)),
                                                 legs_ge80=dict(n=int(hi.sum() + lo.sum()), pred=float(np.concatenate([pv[hi], 1 - pv[lo]]).mean()), hit=float(np.concatenate([yv[hi], 1 - yv[lo]]).mean())))
    # dispersion check of team regulation goals vs SA λ (earlier-season fitted)
    z = g[g.season >= 2024].dropna(subset=['lam_sa_h'])
    resid = np.concatenate([(z.reg_h - z.lam_sa_h) ** 2 / z.lam_sa_h, (z.reg_a - z.lam_sa_a) ** 2 / z.lam_sa_a])
    res['meta']['pearson_dispersion_2024plus'] = float(resid.mean())
    # ---------------- props combined + gap buckets incl. projection-v4 C1/C2
    pfe = ['t_rink_sog', 'oz_share', 't_miss_toi_F', 't_miss_toi_D', 'pp_share5', 'pp_promo', 't_ref_rate', 'o_block_rate', 'o_goalie_b2b', 'impl_vs_form', 'team_impl',
           't_bottom_share', 't_divisional', 't_east_shift', 't_tz_shift', 't_b2b', 'o_b2b', 't_rest', 'o_rest', 't_travel_km', 't_trip_idx', 'o_backup', 'o_pdo10', 't_pdo10',
           'o_hits', 't_comeback', 'o_shot_minus_goal', 't_shot_minus_goal']
    for mk in ('SOG', 'PTS'):
        z = d[d.mkt == mk].copy()
        df = pd.concat([z[pfe].astype(float), pd.DataFrame(dict(p=z.market_p, y=z.y.astype(float), dpos=z.med_over, dneg=z.med_under, season=z.season, cl=z.cl, C1=z.C1, C2=z.C2))], axis=1).reset_index(drop=True)
        C = A.choose_C(df, pfe)
        df['ridge'] = A.walk_forward(df, pfe, 'ridge', C); df['gbm'] = A.walk_forward(df, pfe, 'gbm')
        for c in ('ridge', 'gbm'):
            res['models'][f'C-{mk}-{c.upper()}'] = dict(C=C if c == 'ridge' else None, test=A.dll_test(df, c), paper=A.paper_model(df, c))
        for c in ('ridge', 'gbm', 'C1', 'C2'):
            res['gaps'][f'{mk}-{c}'] = A.gap_buckets(df, c); res['calib'][f'{mk}-{c}'] = A.calib_bins(df[df.season >= 2025][c], df[df.season >= 2025].y)
        res['calib'][f'{mk}-market'] = A.calib_bins(df[df.season >= 2025].p, df[df.season >= 2025].y)
        print(mk, res['models'][f'C-{mk}-RIDGE']['test'], res['models'][f'C-{mk}-GBM']['test'], flush=True)
    # ---------------- FDR + GO
    ps = {k: v.get('p') for k, v in res['tests'].items()}
    ps.update({k: v['test'].get('p') for k, v in res['models'].items() if k.startswith('C-')})
    q = A.bh({k: p if p is not None else 1.0 for k, p in ps.items()})
    for k, v in list(res['tests'].items()) + [(k, v) for k, v in res['models'].items() if k.startswith('C-')]:
        v['q'] = q.get(k)
        pap = v.get('paper') or {}
        a = pap.get('all', {}); b = pap.get('y2025', {})
        est25 = (v.get('y2025') or {}).get('corr') if k in res['tests'] else v['test'].get('dll')
        v['GO'] = bool(v['q'] is not None and v['q'] < 0.10 and est25 is not None and est25 > 0 and a.get('n', 0) >= 200 and a.get('roi_ci', [-1])[0] > 0 and (b.get('roi') or -1) > 0)
    res['family_size'] = len([p for p in ps.values() if p is not None])
    json.dump(res, open(OUT / 'round1.json', 'w'), indent=1, default=lambda o: None if (isinstance(o, float) and not math.isfinite(o)) else (o.item() if hasattr(o, 'item') else str(o)))
    print('GO:', [k for k, v in list(res['tests'].items()) + list(res['models'].items()) if v.get('GO')])

if __name__ == '__main__':
    main()
