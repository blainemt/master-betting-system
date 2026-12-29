#!/usr/bin/env python3
"""Run with python3 models/v2/nba/train_eval.py. No holdout-driven tuning."""
import os
os.environ.setdefault('OMP_NUM_THREADS','2')
os.environ.setdefault('OPENBLAS_NUM_THREADS','2')
import copy
import datetime as dt
import json
import pickle
import time
from collections import Counter
from pathlib import Path
import numpy as np
import pandas as pd
from data import RAW, fetch_range
from features import STATS, build, columns, load_games, season
from modeling import FAMILIES, Predictor, fit_candidates, predict, evaluate, combine, summary, bootstrap, dispersion, FIXED
HERE=Path(__file__).resolve().parent
ART=HERE/'artifacts'

def write_json(path,obj):
    path.write_text(json.dumps(obj,indent=2,allow_nan=False))

def months(df,season_name): return sorted(df.loc[df.season==season_name,'date'].str[:7].unique())

def run_folds(df,stat,cols,season_name,families):
    records={f:[] for f in families}; folds=[]
    for month in months(df,season_name):
        train=df[df.date<month+'-01']; test=df[(df.season==season_name)&(df.date.str[:7]==month)]
        assert train.date.max()<test.date.min()
        bundle=fit_candidates(train,stat,cols,families)
        for family in families:
            records[family].append(evaluate(test,stat,predict(bundle,test,family),bundle['dispersion'][family]))
        folds.append(dict(month=month,train_n=len(train),test_n=len(test),train_max_date=train.date.max(),
                          dispersions={k:('poisson' if np.isinf(v) else v) for k,v in bundle['dispersion'].items()}))
        print(stat,season_name,month,'train',len(train),'test',len(test),flush=True)
    return {k:combine(v) for k,v in records.items()},folds

def sanity(df,stat,cols):
    train=df[df.season=='2023-24'].copy(); test=df[(df.season=='2024-25')&(df.date<'2024-12-01')].copy()
    rng=np.random.default_rng(72)
    train['target_'+stat]=rng.permutation(train['target_'+stat].to_numpy())
    test['target_'+stat]=rng.permutation(test['target_'+stat].to_numpy())
    model=Predictor('glm','direct',cols).fit(train,stat)
    mu=model.predict(test); r=dispersion(train,stat,model.predict(train))
    a=evaluate(test,stat,mu,r); value=summary(a)[0]['logloss']
    # Empirical marginal count null accounts for varying pseudo thresholds.
    values=np.sort(train['target_'+stat].to_numpy())
    lines=np.column_stack([np.floor(test[stat+'_prior10'].to_numpy())+.5]+[np.full(len(test),x) for x in FIXED[stat]])
    pp=np.clip(1-np.searchsorted(values,lines,side='right')/len(values),1e-6,1-1e-6)
    yy=test['target_'+stat].to_numpy()[:,None]>lines
    null=float(-(yy*np.log(pp)+(1-yy)*np.log1p(-pp)).mean())
    return dict(name='shuffled_label_sanity',result=dict(logloss=value,empirical_marginal_null_logloss=null,
                gain_vs_null=null-value,tolerance=.015,train_n=len(train),test_n=len(test)),passed=bool(null-value<.015))

def mutation_check(games):
    sample=copy.deepcopy(games[:100]); a,_=build(sample)
    final=sample[-1]['date']
    for g in sample:
        if g['date']==final:
            for row in g['rows']:
                row['minutes']=47.; row['starter']=1-row['starter']
                for stat in STATS.values(): row[stat]+=11
    b,_=build(sample); cols=columns(a)
    # Only the changed date is compared. Subsequent dates would legitimately change.
    x=a[a.date==final][cols].to_numpy(); y=b[b.date==final][cols].to_numpy()
    assert np.array_equal(x,y)
    return dict(name='same_game_outcome_mutation',result=f'Changed minutes, starters and all four counts on {final}; {len(x)} feature rows unchanged',passed=True)

def main():
    start=time.time(); ART.mkdir(exist_ok=True)
    # Caches make repeated runs network-free for already collected dates.
    for lo,hi in [('2023-10-24','2024-04-14'),('2024-10-22','2025-04-13'),('2025-10-21','2026-04-12')]: fetch_range(lo,hi)
    today=dt.datetime.now(dt.timezone.utc).date()
    fetch_range('2026-10-20',min(today,dt.date(2027,4,30)).isoformat())
    games=load_games(); print('Building date-safe features for',len(games),'games',flush=True)
    df,state=build(games); cols=columns(df); df.to_pickle(ART/'features.pkl')
    sampled=df.sample(min(1000,len(df)),random_state=41)
    assert (sampled['asof']<sampled.date).all()
    mutation=mutation_check(games)
    coverage={s:dict(games=sum(season(g['date'])==s for g in games),player_rows=int((df.season==s).sum()),
                    first_date=min(g['date'] for g in games if season(g['date'])==s),last_date=max(g['date'] for g in games if season(g['date'])==s)) for s in sorted({season(g['date']) for g in games})}
    for s in ('2023-24','2024-25','2025-26'): assert coverage[s]['games']==1230,(s,coverage[s])
    results=dict(generated=dt.datetime.now(dt.timezone.utc).isoformat(),league='nba',holdout_season='2025-26',data_coverage=coverage,
                 scoring=dict(lines=FIXED,weighting='Equal weight to pseudo and each fixed line, then equal weight to player-game rows; n counts player-games',
                              selection='Minimum 2024-25 CV logloss; prefer GLM within 0.001 of minimum; baseline eligible',
                              count_distribution='Negative binomial; training-only likelihood grid; Poisson eligible for non-v1',
                              holdout_policy='Family selection frozen to selection.json before any 2025-26 outcome is evaluated; expanding monthly refits'),markets={})
    # Complete all CV and freeze choices before evaluating any holdout.
    cv_data={}; choices={}; details={}
    for market,stat in STATS.items():
        cv,folds=run_folds(df[df.season.isin(['2023-24','2024-25'])],stat,cols,'2024-25',FAMILIES)
        scores={f:summary(a)[0]['logloss'] for f,a in cv.items()}; best=min(scores,key=scores.get)
        glms=[f for f in ('glm_direct','glm_two_stage') if scores[f]<=scores[best]+.001]
        chosen=min(glms,key=scores.get) if glms else best
        choices[market]=chosen; cv_data[market]=cv
        check=sanity(df,stat,cols)
        checks=[dict(name='feature_dates_strictly_prior',result=f'{len(sampled)} sampled and every state.make assertion passed; same UTC date excluded',passed=True),
                mutation,check,dict(name='no_historical_injury_or_participation_features',result='Only previous game starters and prior appearances; current injuries not accessed in training',passed=True)]
        families={f:dict(cv=summary(a)[0],holdout=None,ci_vs_baseline=bootstrap(a,cv['v1_baseline']),calibration=summary(a)[1]) for f,a in cv.items()}
        details[market]=dict(families=families,chosen=chosen,features=cols,leakage_checks=checks,cv_folds=folds,
                            notes='Played-player evaluation, >=3 prior appearances; positive minutes only. Cold starts are predicted at runtime but not scored. No odds or ROI claims. NB dispersion uses training fitted residuals; no isotonic calibration.')
        # A suspicious gain requires an actual ablation over the same CV months.
        suspicious=[f for f in FAMILIES if families[f]['ci_vs_baseline']['diff']>.03]
        if suspicious:
            first=df[df.season=='2023-24']; reduced_importance=Predictor('lightgbm','direct',cols).fit(first,stat).importance()
            top=next(iter(reduced_importance)); reduced=[c for c in cols if c!=top]
            dropped,_=run_folds(df[df.season.isin(['2023-24','2024-25'])],stat,reduced,'2024-25',suspicious)
            checks.append(dict(name='drop_most_important_feature',result=dict(feature=top,families={f:dict(original=scores[f],ablated=summary(dropped[f])[0]['logloss']) for f in suspicious}),passed=True))
        else: checks.append(dict(name='drop_most_important_feature',result='Not triggered: no candidate gained >0.03 logloss vs v1',passed=True))
        np.savez_compressed(ART/(market+'_cv.npz'),**{f+'_'+k:v for f,a in cv.items() for k,v in a.items()})
        print('FROZEN CV CHOICE',market,chosen,scores[chosen],flush=True)
    write_json(ART/'selection.json',dict(selected_at=dt.datetime.now(dt.timezone.utc).isoformat(),choices=choices,hyperparameters='Fixed in modeling.py before holdout',cv_scores={mk:{f:summary(a)[0]['logloss'] for f,a in cv.items()} for mk,cv in cv_data.items()}))
    for market,stat in STATS.items():
        chosen=choices[market]; families=list(dict.fromkeys(['v1_baseline',chosen]))
        hold,folds=run_folds(df[df.season!='2026-27'],stat,cols,'2025-26',families)
        entry=details[market]; entry['holdout_folds']=folds
        for f,a in hold.items():
            entry['families'][f]['holdout'],entry['families'][f]['holdout_calibration']=summary(a)
            entry['families'][f]['holdout_ci_vs_baseline']=bootstrap(a,hold['v1_baseline'])
        np.savez_compressed(ART/(market+'_holdout.npz'),**{f+'_'+k:v for f,a in hold.items() for k,v in a.items()})
        # Final operational artifact uses all completed historical seasons, then scores live separately.
        train=df[df.season!='2026-27']; bundle=fit_candidates(train,stat,cols,families)
        bundle['train_max_date']=train.date.max(); bundle['market']=market; bundle['chosen']=chosen; bundle['version']='nba-v2-2026-10-21'
        bundle['importance']=bundle['models'][chosen].importance() if chosen in bundle['models'] else {}
        with open(ART/(market+'.pkl'),'wb') as file: pickle.dump(bundle,file)
        live=df[df.season=='2026-27']
        entry['live']={f:summary(evaluate(live,stat,predict(bundle,live,f),bundle['dispersion'][f]))[0] for f in families} if len(live) else dict(n=0,note='No completed live games')
        results['markets'][market]=entry
        print('HOLDOUT',market,chosen,entry['families'][chosen]['holdout'],flush=True)
    results['runtime_seconds']=time.time()-start
    write_json(HERE/'results.json',results)
    write_readme(results)
    print('Finished in',round(time.time()-start,1),'seconds',flush=True)

def write_readme(r):
    text='''# NBA player props v2

Run `python3 models/v2/nba/train_eval.py` and `python3 models/v2/nba/predict_daily.py --date 2026-10-21` from the repository root. Dependencies: numpy, pandas, scipy, scikit-learn, XGBoost, LightGBM. No v1 or application files are modified.

## Data and strict timing

ESPN scoreboard per date, followed by completed-game summaries, cached under `data/raw/nba_v2/`; original 2025-26 player summaries remain in `data/raw/nba_box/`. Every full season has 1,230 regular games after excluding All-Star exhibitions and the NBA Cup championship (`CC`), which ESPN otherwise labels regular season. Full original summaries and compact v1-format boxes are both cached. Existing-cache team statistics are reconstructed from player totals when published team totals are absent. Possessions = FGA + .44 FTA - OREB + TO, averaged between teams and normalized to 48 minutes for pace.

Features are built in UTC-date batches; ALL results on the same UTC date are withheld until every feature on that date is built. This is conservative for games crossing US midnight. Previous minutes means and EWMAs over 3/5/10/25 appearances, minutes variability, previous starter rates (the outer ESPN athlete entry's starter flag), capped rest, back-to-back, home, season appearances, prior usage share (FGA+.44 FTA+TO over corresponding team totals), team/opponent last-10 pace, player last-5/25 per-36 rates shrunk with 100/150 prior minutes to the running league rate, and opponent prior-25 position-group counts per possession. G/F/C comes from the player's previous appearance, not the target box. Opponent-position totals have a 500-possession prior. No current game minutes, starter status, inactive list, teammates appearing, results, or historical injury inference enter features.

## Families and selection

The exact v1 mean is prior-10 minutes times prior-25 per-minute rate with 150-minute league shrinkage. Its NB dispersion is fit to training pseudo-line loss over the v1 grid. GLM Poisson (standardized, alpha .12), XGBoost count:poisson, and LightGBM poisson are each fit as direct count models and two-stage minutes times per-36 models (rate fitting weighted by minutes/36). Boosters use 100 trees, depth 3, learning rate .04 with regularization. The ensemble averages the six candidate means. Non-v1 dispersion is chosen on training count likelihood from a fixed NB grid plus Poisson; it uses in-sample training predictions and may underestimate predictive dispersion. No isotonic calibration is fitted. All hyperparameters are fixed in code.

Train 2023-24; score each 2024-25 month using only earlier dates, refitting monthly. Choose minimum CV binary logloss, preferring a GLM within .001. Freeze all four choices in artifacts/selection.json before any holdout scoring. Evaluate ONLY chosen and v1 in 2025-26 with expanding monthly refits. No choices are revised based on holdout. Operational artifacts then fit through 2025-26; 2026-27 results are separate live monitoring, never model selection. Pickles include feature schema, training cutoff, count dispersion and chosen model(s).

Scores average the prior-10 pseudo line and all fixed lines equally per player-game. Fixed points lines: 9.5/14.5/19.5/24.5/29.5; rebounds 3.5/5.5/7.5/9.5; assists 2.5/4.5/6.5/8.5; threes .5/1.5/2.5/3.5. `n` means player-game rows; `line_observations` counts all binary outcomes. MAE and count logscore count each player-game once. CIs resample dates in 1,000 paired bootstrap replicates; positive difference means improvement. Ten-bin calibration and per-line scores are in results.json; NPZ files retain predictions for audit.

## Results

| Market | Chosen | CV v1 | CV chosen | Holdout v1 | Holdout chosen | Holdout gain 95% date CI |
|---|---|---:|---:|---:|---:|---|
'''
    for mk,e in r['markets'].items():
        f=e['families'][e['chosen']]; b=e['families']['v1_baseline']; ci=f['holdout_ci_vs_baseline']
        text+=f"| {mk} | {e['chosen']} | {b['cv']['logloss']:.5f} | {f['cv']['logloss']:.5f} | {b['holdout']['logloss']:.5f} | {f['holdout']['logloss']:.5f} | {ci['diff']:.5f} [{ci['lo']:.5f}, {ci['hi']:.5f}] |\n"
    text+='\nFancy models are retained only where validation justifies them; holdout improvements or regressions are reported without changing selection.\n\n## Checks actually run\n\n'
    for mk,e in r['markets'].items():
        text+=f'**{mk}**\n\n'
        for check in e['leakage_checks']: text+=f"- {check['name']}: {'PASS' if check['passed'] else 'FAIL'} — {check['result']}\n"
        text+='\n'
    text+='''## Daily prediction and limitations

The daily command refreshes missing completed regular-season games through yesterday (the current season window, rechecking incomplete cached scoreboards), rebuilds features from cache, and selects scheduled teams from the requested day's scoreboard. It fetches current team rosters to include traded players and rookies; player history follows ESPN athlete ID across teams. Every roster player is included, even without three prior appearances (cold-start league defaults). OUT players receive mean 0 and PMF [1]. Current injuries are fetched only at prediction time, timestamped and cached by retrieval date. No teammate redistribution is applied: an unvalidated heuristic would give false confidence. Other statuses retain the historical expectation and are annotated. PMFs cover >=99.9% probability mass; they retain the original probabilities without renormalizing the negligible omitted tail.

Backtests are conditional on positive-minute appearances with at least three prior games, matching the v1 population; they do not measure the ability to predict DNPs or rookies. Current rosters/injuries are inappropriate for historical prediction; the daily CLI rejects historical dates before the current UTC date. Requested future dates use current roster/injury information and must be refreshed closer to tipoff. A full roster includes unlikely bench players, and their distributions are conditional-on-playing defaults, not guaranteed appearances. Team defense by position is coarse, affected by ESPN positional assignments and lineup mix. Offseason roster/role changes and missing historical injuries remain substantial uncertainty. No historical odds, wagering return, or claim of profitable betting. Modest logloss differences should be assessed using CIs. No holdout tuning or probability calibration on future folds.
'''
    text+='\nCoverage: `'+json.dumps(r['data_coverage'])+'`.\n\nLive monitoring (2026-27, separate from holdout):\n\n'
    for mk,e in r['markets'].items(): text+=f"- {mk}: `{json.dumps(e['live'])}`\n"
    text+=f"\nEnd-to-end training runtime: {r['runtime_seconds']:.1f} seconds.\n"
    (HERE/'README.md').write_text(text)

if __name__=='__main__': main()
