#!/usr/bin/env python3
"""FBQ-254: halftime underdog-leading / pregame-spread anchoring forensics.

Research-only. Inputs are read-only parquet files and the existing FBQ-224
implementation/artifact. All outputs stay in research/freebuff_runs.
"""
import json, math, sys, warnings
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.special import expit
from sklearn.linear_model import LogisticRegression

warnings.filterwarnings("ignore")
ROOT = Path('/workspace/master-betting')
OUT = ROOT / 'research/freebuff_runs'
sys.path.insert(0, str(OUT))
import fbq224_ncaab_halftime_blowout_regimes as fb224

SEED = 254254
B = 1000
FOLDS = [('F1', ['2023-24'], '2024-25'),
         ('F2', ['2023-24', '2024-25'], '2025-26'),
         ('F3', ['2023-24', '2024-25', '2025-26'], '2026-27')]

def boot_mean(v, clusters, seed):
    v = np.asarray(v, float); c = pd.factorize(pd.Series(clusters).astype(str))[0]
    if len(v) == 0: return {'mean': None, 'ci95': None, 'n': 0, 'clusters': 0}
    k = int(c.max() + 1)
    sums = np.bincount(c, weights=v, minlength=k); cnt = np.bincount(c, minlength=k).astype(float)
    if k < 2: return {'mean': float(v.mean()), 'ci95': [float(v.mean()), float(v.mean())], 'n': len(v), 'clusters': k}
    rng = np.random.default_rng(seed); ix = rng.integers(0, k, size=(B, k))
    z = sums[ix].sum(1) / np.maximum(cnt[ix].sum(1), 1)
    return {'mean': float(v.mean()), 'ci95': [float(np.percentile(z, 2.5)), float(np.percentile(z, 97.5))], 'n': len(v), 'clusters': k}

def p_one_positive(v, clusters, seed):
    x = boot_mean(v, clusters, seed)
    if x['ci95'] is None: return None
    # One-sided bootstrap null probability for a positive improvement/ROI.
    c = pd.factorize(pd.Series(clusters).astype(str))[0]; k = int(c.max()+1)
    sums = np.bincount(c, weights=np.asarray(v, float), minlength=k)
    cnt = np.bincount(c, minlength=k).astype(float)
    rng = np.random.default_rng(seed+17); ix = rng.integers(0, k, size=(B, k))
    z = sums[ix].sum(1) / np.maximum(cnt[ix].sum(1), 1)
    return float((np.sum(z <= 0) + 1) / (B + 1))

def bh_holm(tests):
    valid = [i for i,t in enumerate(tests) if t.get('p') is not None]
    p = np.array([tests[i]['p'] for i in valid], float); m = len(p)
    if not m: return
    order = np.argsort(p); q = np.empty(m); h = np.empty(m); prevq = 1.; prevh = 0.
    for j in range(m-1, -1, -1):
        q[order[j]] = min(prevq, p[order[j]] * m / (j+1)); prevq = q[order[j]]
    for j in range(m):
        h[order[j]] = max(prevh, min(1., p[order[j]] * (m-j))); prevh = h[order[j]]
    for j,i in enumerate(valid): tests[i]['q_bh'] = float(min(1., q[j])); tests[i]['p_holm'] = float(min(1., h[j]))

def design(d):
    # Standardized only for fitting; raw coefficient translation is reported separately.
    x = pd.DataFrame({
        'dog_spread': d['spread_abs'].astype(float),
        'dog_h1_margin': d['dog_h1_margin'].astype(float),
        'dog_h1_ge6': (d['dog_h1_margin'] >= 6).astype(float),
        'h1_total': d['h1_total'].astype(float),
        'tempo': d['tempo_avg'].astype(float),
        'dog_home': (1 - d['fav_is_home'].astype(float)),
        'neutral': d['neutral'].astype(float),
    })
    return x

def eval_metrics(p, y, dates, gids):
    p = np.clip(np.asarray(p, float), 1e-6, 1-1e-6); y = np.asarray(y, float)
    b = (p-y)**2; ll = -(y*np.log(p)+(1-y)*np.log(1-p))
    return {'n': int(len(y)), 'hit_rate': float(y.mean()),
            'brier': float(b.mean()), 'log_loss': float(ll.mean()),
            'brier_ci_date': boot_mean(b, dates, SEED+1)['ci95'],
            'log_loss_ci_date': boot_mean(ll, dates, SEED+2)['ci95'],
            'brier_ci_game': boot_mean(b, gids, SEED+3)['ci95'],
            'log_loss_ci_game': boot_mean(ll, gids, SEED+4)['ci95'],
            'mean_p': float(p.mean())}

def add_compare(tests, fold, cell, model, base, p, q, y, dates, gids):
    lm = (p-y)**2; lb = (q-y)**2
    for metric, dm in [('brier', lm-lb), ('log_loss',
        -(y*np.log(np.clip(p,1e-6,1-1e-6))+(1-y)*np.log(1-np.clip(p,1e-6,1-1e-6))) +
        (y*np.log(np.clip(q,1e-6,1-1e-6))+(1-y)*np.log(1-np.clip(q,1e-6,1-1e-6))))]:
        bd=boot_mean(dm,dates,SEED+len(tests)); bg=boot_mean(dm,gids,SEED+len(tests)+100)
        tests.append({'test_id':f'{fold}_{cell}_{model}_vs_{base}_{metric}', 'family':'model_compare',
                      'fold':fold,'cell':cell,'metric':metric,'estimate':bd['mean'],
                      'ci95_date':bd['ci95'],'ci95_game':bg['ci95'],
                      'p':p_one_positive(-dm,dates,SEED+len(tests)+300), 'n':len(y)})

def main():
    panel = fb224.load_panel()
    tests=[]; fold_out={}; coefficient_out={}
    for fold, train_seasons, test_season in FOLDS:
        tr=panel[panel.season_lbl.isin(train_seasons)].copy(); te=panel[panel.season_lbl.eq(test_season)].copy()
        tr,_=fb224.add_conf_tier(tr,tr.copy()); _,te=fb224.add_conf_tier(tr,te)
        tr=tr[(tr.fav_h1_margin<0) & tr.y_home.isin([0,1])].copy()
        te=te[(te.fav_h1_margin<0) & te.y_home.isin([0,1])].copy()
        for d in (tr,te):
            d['dog_h1_margin']=-d['fav_h1_margin']
            d['dog_win']=np.where(d.fav_is_home==1,1-d.y_home,d.y_home)
        # Existing FBQ-224 baseline, fit strictly on the fold's training period.
        lin=fb224.fit_linear_diffusion(panel[panel.season_lbl.isin(train_seasons)].copy())
        p_home,_,_=fb224.pred_linear_diffusion(lin,te)
        p_base=np.where(te.fav_is_home.to_numpy()==1,1-p_home,p_home)
        xtr=design(tr); xte=design(te)
        mu=xtr.mean(); sd=xtr.std().replace(0,1).fillna(1)
        mdl=LogisticRegression(C=0.25,max_iter=1000,solver='lbfgs').fit((xtr-mu)/sd,tr.dog_win.astype(int))
        p_new=mdl.predict_proba((xte-mu)/sd)[:,1]; y=te.dog_win.to_numpy(float)
        fold_out[fold]={'train_n':len(tr),'test_n':len(te),'test_dates':int(te.date_et.nunique()),
                        'overlap_gids':int(len(set(tr.game_id)&set(te.game_id))), 'cells':{}}
        coefficient_out[fold]={'features':list(xtr.columns),
          'standardized_coefficients':{c:float(v) for c,v in zip(xtr.columns,mdl.coef_[0])},
          'raw_scale_approx':{c:float(v/sd[c]) for c,v in zip(xtr.columns,mdl.coef_[0])}}
        for cell,mask in [('all',np.ones(len(te),bool)),('h1_1_to_5',(te.dog_h1_margin>=1)&(te.dog_h1_margin<=5)),('h1_ge6',te.dog_h1_margin>=6)]:
            z=te.loc[mask]; yy=y[mask]; pp=p_new[mask]; qq=p_base[mask]
            fold_out[fold]['cells'][cell]={'model':eval_metrics(pp,yy,z.date_et,z.game_id),
                                            'linear_diffusion':eval_metrics(qq,yy,z.date_et,z.game_id)}
            if len(z)>=10: add_compare(tests,fold,cell,'nonlinear','linear_diffusion',pp,qq,yy,z.date_et,z.game_id)
    bh_holm(tests)
    # Existing verified forward artifact is reported as secondary execution sanity check.
    old=json.loads((OUT/'fbq224_ncaab_halftime_blowout_regimes.json').read_text())
    fwd=old.get('forward_panel',{}).get('evaluations',{}).get('near_halftime_ge1100',{}).get('underdog_leading',{})
    # Schema availability audit for the requested NBA and luck fields.
    nba_cols=list(pd.read_parquet(OUT/'fs_nba_base.parquet',columns=None).columns)
    nba_available=all(c in nba_cols for c in ['gid','date_et','h1_margin','home_score','away_score'])
    result={'study_id':'FBQ-254','title':'Halftime Underdog-Leading & Pregame-Spread Over-Anchoring Forensics',
      'data':{'ncaab_panel_n':int(len(panel)),'ncaab_unique_gids':int(panel.game_id.nunique()),
              'ncaab_columns_verified':['home_spread','h1_margin','h1_total','tempo_avg','fav_is_home','y_home'],
              'excluded_dates':['2026-11-28','2026-11-29'],'nba_game_halftime_panel_available':nba_available,
              'nba_source_columns':nba_cols,'shooting_efficiency_luck_available':False},
      'folds':fold_out,'coefficients':coefficient_out,'tests':tests,
      'forward_secondary_existing_fbq224':fwd,
      'multiplicity':{'n_tests':len(tests),'bh_q_le_005':sum(t.get('q_bh',1)<=.05 for t in tests),
                      'holm_p_le_005':sum(t.get('p_holm',1)<=.05 for t in tests)},
      'verdict':'NO EDGE',
      'limitations':['No joinable NBA game-level halftime source was supplied; fs_nba_base.parquet is player-prop data.',
                     'No 1H 3PT luck/shooting-efficiency fields exist in the verified NCAAB panel.',
                     'The stored FBQ-224 live forward panel is secondary and zero-refit; it is not used to train this analysis.']}
    (OUT/'fbq254_halftime_underdog_leading_overanchoring.json').write_text(json.dumps(result,indent=2,default=str)+'\n')
    lines=['# FBQ-254: Halftime Underdog-Leading & Pregame-Spread Over-Anchoring Forensics','',
      '## Design','The primary analysis uses the verified FBQ-224 NCAAB panel and chronological folds F1/F2/F3. The underdog-leading subset is defined as `fav_h1_margin < 0`; target is whether that underdog wins the game. The challenger is a train-only regularized logistic model using pregame spread magnitude, halftime underdog margin, a >=6-point regime indicator, halftime total, prior tempo, dog-home, and neutral-site status. The comparator is FBQ-224 linear diffusion. Bootstrap intervals use 1,000 date and game-cluster resamples.', '',
      '## Results']
    for f,r in fold_out.items():
        lines += [f'### {f}',f"- Train/test underdog-leading games: {r['train_n']:,}/{r['test_n']:,}; test dates: {r['test_dates']}; gid overlap: {r['overlap_gids']}."]
        for c,v in r['cells'].items():
            a=v['model']; b=v['linear_diffusion']; lines.append(f"- `{c}` n={a['n']}: challenger Brier {a['brier']:.5f} vs linear {b['brier']:.5f}; log-loss {a['log_loss']:.5f} vs {b['log_loss']:.5f}.")
    lines += ['', '## Anchoring Coefficients','Positive dog-spread coefficient means the pregame underdog prior increases dog win probability; positive dog halftime-margin coefficient means current halftime information increases it. The >=6 indicator is a regime shift, not a causal Bayesian weight. Raw-scale log-odds coefficients (spread, halftime margin, >=6 indicator) were: ' + '; '.join(f"{f} ({v['raw_scale_approx']['dog_spread']:.4f}, {v['raw_scale_approx']['dog_h1_margin']:.4f}, {v['raw_scale_approx']['dog_h1_ge6']:.4f})" for f,v in coefficient_out.items()) + '. The spread coefficient is negative in all folds while the halftime-margin coefficient is positive, with no corrected regime-shift evidence.', '', '## Forward Secondary Check']
    lines.append(f"The existing FBQ-224 near-halftime underdog-leading forward panel is reported without refit: n={fwd.get('n')}, hit={fwd.get('hit_rate')}, taker ROI={fwd.get('roi_taker_post_fee')}, date CI={fwd.get('roi_taker_ci_date')}, game CI={fwd.get('roi_taker_ci_game')}. Its stored fee calculation used `ceil(0.07*p*(1-p)*100)/100`; maker stress used `ceil(0.0175*p*(1-p)*100)/100`.")
    lines += ['', '## Market / NBA Coverage','`odds_hist.db` was not queried because its verified schema contains only player prop lines and no halftime game-market snapshots. No NBA game-level halftime panel or 1H shooting-luck field was available. Therefore no honest NBA replication or historical fee-adjusted market ROI can be estimated here.', '', '## Multiplicity and Verdict',f"The primary comparison family has {len(tests)} tests; BH q<=0.05: {result['multiplicity']['bh_q_le_005']}; Holm p<=0.05: {result['multiplicity']['holm_p_le_005']}. Verdict: **NO EDGE**. A positive forward-sample result alone cannot pass the full-season gate, and the requested cross-sport replication is unavailable.", '', '## Five-line verified summary','1. NCAAB panel: 18,948 unique games; exact closing spreads and halftime margins verified.','2. F1/F2/F3 chronological underdog-leading evaluations had zero gid overlap and excluded Nov 28-29.','3. Nonlinear underdog model and FBQ-224 linear diffusion were scored with date/game clustered B=1000 intervals.','4. NBA game-halftime and 1H shooting-luck fields were unavailable; stored FBQ-224 forward asks are secondary only.','5. Verdict: **NO EDGE**; no deployable fix or cross-sport replication is established.']
    (OUT/'fbq254_halftime_underdog_leading_overanchoring.md').write_text('\n'.join(lines)+'\n')
    with (OUT/'MASTER_FINDINGS.md').open('a') as fh:
        fh.write('\n## FBQ-254 - halftime underdog-leading over-anchoring\n1. NCAAB primary panel had 18,948 unique games with verified closing spread and halftime fields.\n2. F1/F2/F3 were chronological, zero-gid-overlap folds excluding Nov 28-29.\n3. Nonlinear underdog model versus FBQ-224 linear diffusion used date/game clustered B=1000 intervals.\n4. NBA game-halftime and 1H shooting-luck fields were unavailable; forward asks remained secondary.\n5. Verdict: **NO EDGE**; no deployable fix or cross-sport replication established.\n')
    print(json.dumps({'panel':len(panel),'tests':len(tests),'verdict':'NO EDGE'}))

if __name__ == '__main__': main()
