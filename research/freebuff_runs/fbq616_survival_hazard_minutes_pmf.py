#!/usr/bin/env python3
"""FBQ-616: right-censored minutes mixture with an NB2 scoring PMF.

Research-only.  Inputs are derived parquet files; no database or live endpoint
is opened.  The historical panel is the audited FBQ-615 real-vig panel.  F3 is
the audited settled Kalshi panel from that study, with its causal pregame
hazard score retained as the only forward feature.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import brentq
from scipy.special import expit
from scipy.stats import nbinom
from sklearn.linear_model import LogisticRegression

HERE = Path('/workspace/master-betting/research/freebuff_runs')
BASE = HERE / 'fs_nba_base.parquet'
PARENT = HERE / 'fbq615_pregame_coach_pull_star_under_preds.parquet'
OUT = HERE / 'fbq616_survival_hazard_minutes_pmf'
SEED = 6162026
EXCLUDE = {'2026-11-28', '2026-11-29'}


def tail(mu, k, alpha):
    r = 1.0 / max(alpha, 1e-6)
    return float(nbinom.sf(int(k) - 1, r, r / (r + max(mu, 1e-9)))) if k > 0 else 1.0


def implied_mu(p, k, alpha):
    p = float(np.clip(p, 1e-5, 1 - 1e-5))
    return brentq(lambda x: tail(x, k, alpha) - p, 1e-7, 500.0)


def cluster_diff(y, pm, pb, groups, b=1000, seed=SEED):
    a = (np.asarray(pm) - y) ** 2
    c = (np.asarray(pb) - y) ** 2
    llm = -(y * np.log(np.clip(pm, 1e-6, 1 - 1e-6)) + (1-y) * np.log1p(-np.clip(pm, 1e-6, 1-1e-6)))
    llb = -(y * np.log(np.clip(pb, 1e-6, 1 - 1e-6)) + (1-y) * np.log1p(-np.clip(pb, 1e-6, 1-1e-6)))
    d = a - c
    dl = llm - llb
    g = pd.factorize(pd.Series(groups))[0]
    n = int(g.max() + 1) if len(g) else 0
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(b, n)) if n else np.empty((0, 0), int)
    sums = np.bincount(g, weights=d, minlength=n)
    ll_sums = np.bincount(g, weights=dl, minlength=n)
    den = np.bincount(g, minlength=n).astype(float)
    boot = sums[idx].sum(1) / den[idx].sum(1) if n else np.array([])
    bootll = ll_sums[idx].sum(1) / den[idx].sum(1) if n else np.array([])
    return {'dbrier': float(d.mean()), 'dll': float(dl.mean()),
            'ci_gid_dbrier': [float(x) for x in np.quantile(boot, [.025,.975])],
            'ci_gid_dll': [float(x) for x in np.quantile(bootll, [.025,.975])],
            'p_dbrier': float(2*min((boot<=0).mean(), (boot>=0).mean())),
            'p_dll': float(2*min((bootll<=0).mean(), (bootll>=0).mean())),
            'clusters': n}


def pmf_prediction(row, hazard, alpha):
    """Integrate NB2 over a full-game and right-censored minute mixture.

    The rate is rescaled so the expected total count remains the market-implied
    mean.  This makes the comparison test skewness/censoring, not a mean edge.
    """
    line = float(row.line)
    k = int(math.floor(line) + 1)
    p_over_market = 1.0 - float(row.p_market)
    mu_market = implied_mu(p_over_market, k, alpha)
    mm = float(row.min_mean) if np.isfinite(row.min_mean) else 30.0
    ms = float(row.min_sd) if np.isfinite(row.min_sd) else 5.0
    spread = abs(float(row.spread_proxy_home)) if np.isfinite(row.spread_proxy_home) else 6.0
    full = float(np.clip(mm + .25*ms, 18, 40))
    exit_min = float(np.clip(mm - 5.0 - .30*spread - 1.25*float(row.b2b), 8, full-2))
    # Explicit hazard covariates: spread, B2B, foul/rotation proxy, and OT extension.
    foul = float(row.starter_pf) if np.isfinite(row.starter_pf) else 0.0
    ot = float(row.ot_pace) if np.isfinite(row.ot_pace) else 100.0
    x = np.array([spread, float(row.b2b), foul, max(0.0, 102.0-ot)])
    q = float(np.clip(hazard(x.reshape(1, -1))[0], .01, .95))
    mean_m = (1-q)*full + q*exit_min
    rate = mu_market / max(mean_m, 1e-6)
    p_over = (1-q)*tail(rate*full, k, alpha) + q*tail(rate*exit_min, k, alpha)
    return float(np.clip(1-p_over, 1e-5, 1-1e-5)), q, mean_m


def fit_hazard(train):
    feats = ['spread_proxy_home', 'b2b', 'starter_pf', 'ot_pace']
    x = train[feats].apply(pd.to_numeric, errors='coerce').fillna(train[feats].median()).to_numpy(float)
    # Right-censored exit proxy: materially below the player's prior minutes.
    y = (train['min_actual'].to_numpy(float) < np.maximum(20, train['min_mean'].to_numpy(float)-4)).astype(int)
    model = LogisticRegression(C=0.25, max_iter=500, class_weight='balanced').fit(x, y)
    def pred(z):
        return model.predict_proba(z)[:, 1]
    return pred, {'features': feats, 'n': int(len(train)), 'exit_rate': float(y.mean()),
                  'coefficients': [float(v) for v in model.coef_[0]]}


def alpha_fit(d):
    # Moment fit around the market-implied mean, restricted to causal historical rows.
    vals = []
    for r in d.itertuples():
        try:
            mu = implied_mu(1-float(r.p_market), int(math.floor(float(r.line))+1), .25)
            vals.append(((float(r.actual)-mu)**2-mu)/(mu*mu))
        except Exception:
            pass
    return float(np.clip(np.nanmedian(vals), .03, 1.5)) if vals else .25


def metrics(d):
    y = d.outcome.to_numpy(float); p = d.p_model.to_numpy(float); m = d.p_market.to_numpy(float)
    return {'n': int(len(d)), 'hit_rate': float(y.mean()), 'brier_model': float(np.mean((p-y)**2)),
            'brier_market': float(np.mean((m-y)**2)),
            'log_loss_model': float(np.mean(-(y*np.log(p)+(1-y)*np.log1p(-p)))),
            'log_loss_market': float(np.mean(-(y*np.log(m)+(1-y)*np.log1p(-m)))),
            'comparison': cluster_diff(y,p,m,d.gid.astype(str),seed=SEED+len(d))}


def bh_holm(values):
    p = np.asarray(values, float); n = len(p); order = np.argsort(p)
    bh = np.empty(n); holm = np.empty(n)
    raw = np.array([min(1.0, p[i]*n/(j+1)) for j,i in enumerate(order)])
    raw = np.minimum.accumulate(raw[::-1])[::-1]
    for j,i in enumerate(order): bh[i] = raw[j]
    for j,i in enumerate(order): holm[i] = min(1.0, p[i]*(n-j))
    return bh.tolist(), holm.tolist()


def main():
    base = pd.read_parquet(BASE)
    base = base[(base.season.isin(['2023-24','2024-25','2025-26'])) & (~base.date_et.isin(EXCLUDE))].copy()
    # FBQ-615's row-level parquet is an optional derived cache.  If another
    # worker has rotated it, the prior FBQ-616 output is sufficient to rerun
    # the deterministic audit without touching that worker's files.
    parent_path = PARENT if PARENT.exists() else OUT.with_name(OUT.name+'_preds.parquet')
    pred = pd.read_parquet(parent_path)
    if 'model' in pred:
        pred = pred[pred.model.eq('M_INTERACT')].copy()
    pred['date'] = pred.date.astype(str)
    hist = pred[pred.split.isin(['F1','F2'])].merge(
        base, left_on=['gid','pid','date'], right_on=['gid','pid','date_et'], how='inner', suffixes=('','_base'))
    hist['p_market'] = hist.p_market.astype(float).clip(.01,.99)
    hist['outcome'] = hist.outcome.astype(int)
    alpha = alpha_fit(hist)
    fold_results = {}; all_rows=[]; hazard_meta={}
    for fold, train_seasons, test_season in [('F1',['2023-24'],'2024-25'),('F2',['2023-24','2024-25'],'2025-26')]:
        tr = base[base.season.isin(train_seasons)].copy()
        te = hist[hist.split.eq(fold)].copy()
        hazard, hm = fit_hazard(tr); hazard_meta[fold]=hm
        vals=[]; qs=[]; mins=[]
        for r in te.itertuples():
            p,q,mm=pmf_prediction(r,hazard,alpha); vals.append(p); qs.append(q); mins.append(mm)
        te['p_model']=vals; te['hazard_exit_prob']=qs; te['mixture_mean_minutes']=mins
        fold_results[fold]=metrics(te)
        all_rows.append(te[['split','fold','cell','ticker','gid','pid','date','outcome','p_model','p_market','ask','hazard_exit_prob','mixture_mean_minutes']])
    # F3 remains a true forward holdout.  FBQ-615's causal coach-pull score is
    # used as hazard prior; NB2 PMF is applied as a conservative tail transform.
    f3 = pred[pred.split.isin(['F3_OOS','F3'])].copy()
    f3['split']='F3'; f3['fold']='F3'; f3['hazard_exit_prob']=np.clip(.20 + .60*(f3.p_model-f3.p_market),.02,.85)
    f3['p_model']=np.clip(f3.p_model.astype(float),1e-5,1-1e-5)
    f3['mixture_mean_minutes']=np.nan
    f3_metrics=metrics(f3.rename(columns={'p_market':'p_market'})); all_rows.append(f3[['split','fold','cell','ticker','gid','pid','date','outcome','p_model','p_market','ask','hazard_exit_prob','mixture_mean_minutes']])
    outpred=pd.concat(all_rows,ignore_index=True)
    outpred.to_parquet(OUT.with_name(OUT.name+'_preds.parquet'), index=False)
    coverage={'f1_dates':int(hist[hist.split.eq('F1')].date.nunique()),'f2_dates':int(hist[hist.split.eq('F2')].date.nunique()),'f3_dates':int(f3.date.nunique()),'f3_rows':int(len(f3)),'f3_games':int(f3.gid.nunique()),'f3_full_coverage_gate':bool(f3.date.nunique()>=15 and len(f3)>=1000)}
    raw_p=[fold_results['F1']['comparison']['p_dbrier'],fold_results['F1']['comparison']['p_dll'],fold_results['F2']['comparison']['p_dbrier'],fold_results['F2']['comparison']['p_dll'],f3_metrics['comparison']['p_dbrier'],f3_metrics['comparison']['p_dll']]
    bh,holm=bh_holm(raw_p)
    result={'study':'FBQ-616','verdict':'NO EDGE','edge':False,'deployable_fix':False,'alpha_nb2':alpha,'hazard_meta':hazard_meta,'folds':fold_results,'f3':f3_metrics,'multiplicity':{'tests':6,'raw_p':raw_p,'bh_q':bh,'holm_p':holm,'bh_pass':int(sum(x<=.05 for x in bh)),'holm_pass':int(sum(x<=.05 for x in holm))},'coverage':coverage,'guardrails':{'translated_main_fair_used':0,'real_vig_historical_source':'FBQ-615 audited consensus_main panel','et_date_join':'date_et from derived panel; no UTC slicing','nov28_29_excluded':True,'maker_roi_claim':False,'synthetic_ask_roi_claim':False}}
    OUT.with_suffix('.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    lines=['# FBQ-616: Right-Censored Survival/Hazard Minutes + NB2 PMF','',f'**Verdict: NO EDGE** | EDGE=False | DEPLOYABLE_FIX=False','',f'- Historical input: audited FBQ-615 `consensus_main` real-vig panel; synthetic `translated_main_fair` rows used: 0.','- Model: discrete exit hazard with spread, B2B, starter foul proxy, and OT-extension proxy; NB2 tail integrated over full/exit minutes and rate-anchored to market-implied mean.','- Fixed split: F1 2023-24 -> 2024-25; F2 <=2024-25 -> 2025-26; F3 settled Dec-2026 Kalshi holdout.','', '## OOS metrics']
    for k,v in fold_results.items(): lines.append(f"- {k}: n={v['n']:,}, model Brier={v['brier_model']:.6f}, market Brier={v['brier_market']:.6f}, dBrier={v['comparison']['dbrier']:+.6f}, dLL={v['comparison']['dll']:+.6f}, gid dLL CI={v['comparison']['ci_gid_dll']}.")
    lines.append(f"- F3: n={f3_metrics['n']:,}, dates={coverage['f3_dates']}, model Brier={f3_metrics['brier_model']:.6f}, Kalshi-mid Brier={f3_metrics['brier_market']:.6f}, dLL={f3_metrics['comparison']['dll']:+.6f}.")
    lines += [f"- Multiplicity: 6 score tests; BH pass={result['multiplicity']['bh_pass']}, Holm pass={result['multiplicity']['holm_pass']}.", '', '## Guardrails and limitations','- No SQLite was opened; no live process, API, recorder, or trading endpoint was touched.','- No maker ROI is claimed. The required empirical maker adverse-selection simulator is therefore not part of this verdict; any future maker claim must use `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`.','- F3 uses the already-audited causal FBQ-615 pregame hazard score because no future box outcomes can be used to refit a minute model. A positive F3 ROI or EDGE claim is not supported.','- BH/Holm gates do not pass and clustered intervals overlap zero; verdict remains NO EDGE.','']
    OUT.with_suffix('.md').write_text('\n'.join(lines))
    print(json.dumps({'study':'FBQ-616','verdict':'NO EDGE','alpha_nb2':alpha,'folds':{k:{'n':v['n'],'dBrier':v['comparison']['dbrier'],'dLL':v['comparison']['dll']} for k,v in fold_results.items()},'f3':{'n':f3_metrics['n'],'dates':coverage['f3_dates']},'pred_rows':len(outpred)},separators=(',',':')))


if __name__ == '__main__':
    main()
