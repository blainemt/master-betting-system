"""Summarize saved evaluations without refitting or re-evaluating the holdout."""
import json,hashlib
from pathlib import Path
import numpy as np,pandas as pd
from train_eval import HERE,ART,CACHE,metrics,features

def main():
 p=HERE/'results.json';r=json.loads(p.read_text());r['methodology']={'holdout':'NFL 2025; NBA/NHL 2025-26. Current 2026 season never scored or used for tuning.','cv':'Expanding season windows after first three seasons; those first three alone determine Elo K/home advantage. Pooling uses earlier out-of-fold predictions, never in-sample fits.','elo':'Margin-of-victory log multiplier, favorite adjustment, home advantage and 75% season retention. K/home advantage tuned on third season only. Retention fixed a priori.','pool':'LogisticRegression C=100 on market and model logits plus intercept; coefficient CI 250 paired date-clustered bootstrap refits. Improvement/ROI CIs 1000 date-cluster resamples.','selection':'CV log loss chooses model family. Betting edge threshold from 2/4/6/8/10 percentage points maximizes CV ROI subject to 50 bets; fallback 10%. CV betting is optimistic because threshold selection and reporting share CV.','betting':'Flat 1u and quarter Kelly, per-bet cap 2% bankroll; daily stakes share pre-date bankroll. Pushes return stake with zero profit and count as bets. ROI is flat profit / units wagered; no bankroll-based flat ROI reported. No execution, limits or slippage assumptions.','prices':'Actual paired American prices where available; absent spread/total juice assumes -110 on both sides. NHL ambiguous one-sided total juice deliberately unused.','daily':'Elo deployment uses saved early-season parameters and all strictly prior cached results. No claim of daily market blend without a verified closing quote. GLM selected in some retrospective markets remains the retrospective choice; daily output deliberately identifies Elo.','limits':'Sources designate odds as closing but individual quote timestamps and execution are not independently verifiable. Missing prices are not imputed for moneylines. Franchise abbreviation changes may reset NFL team history. Per-game scoring rates are not possession-adjusted offensive/defensive efficiencies. Coefficient and profit CIs are not adjusted for family/threshold selection or multiple testing.'}
 # Independent causal test: an earlier same-day result must not affect another game's features.
 toy=pd.DataFrame([dict(id='1',date='2020-01-01',season=2019,home='A',away='B',hs=20,aws=10,neutral=False),dict(id='2',date='2020-01-02',season=2019,home='A',away='C',hs=20,aws=10,neutral=False),dict(id='3',date='2020-01-02',season=2019,home='A',away='D',hs=20,aws=10,neutral=False)])
 f=features(toy,'nfl',(20,65,.75));changed=toy.copy();changed.loc[1,'hs']=200;g=features(changed,'nfl',(20,65,.75));check=bool(f.loc[2,'elo_home']==g.loc[2,'elo_home'] and f.loc[2,'h_off']==g.loc[2,'h_off']);assert check
 rows=[];bets=[];blend=[]
 for league,lr in r['leagues'].items():
  lr['holdout_season']='2025' if league=='nfl' else '2025-26'
  for market,mr in lr['markets'].items():
   if 'families' not in mr:continue
   cv=pd.read_csv(ART/f'{league}_{market}_cv.csv');v=cv[cv.market.notna()];a=mr['blend_analysis'];hc=a.get('holdout')
   if len(v):mr['families']['market']={'cv':metrics(v.y,v.market),'holdout':hc['market'] if hc else None,'notes':'Available-price rows only; compare matched blend_analysis metrics for paired inference.'}
   if a.get('cv'):mr['families']['blend']={'cv':a['cv']['blend'],'holdout':hc['blend'] if hc else None,'notes':'CV starts only when earlier OOF predictions exist for pooling.'}
   mr['source_validation']={'spread_bounds':[-40,40] if league=='nba' else ([-3,3] if league=='nhl' else None),'total_bounds':[100,350] if league=='nba' else ([2,15] if league=='nhl' else None),'closing_timestamps':'source-designated closing only; individual quote timestamps unavailable','nhl_zero_spreads':'rejected as placeholders'};mr['leakage_checks']=[c for c in mr['leakage_checks'] if c['name']!='same_date_result_perturbation'];mr['leakage_checks'].append({'name':'same_date_result_perturbation','passed':check,'result':'Changed score in earlier-index same-date synthetic game; later same-date Elo and rolling points unchanged.'})
   for family,fr in mr['families'].items():
    c=fr['cv'];h=fr.get('holdout');rows.append(f"| {league.upper()} | {market} | {family}{' *' if family==mr['chosen'] else ''} | {c['n']} | {c['logloss']:.4f} | {c['brier']:.4f} | {h['n'] if h else '—'} | {format(h['logloss'],'.4f') if h else '—'} |")
   if a.get('b') is not None:
    a['information_beyond_market']={phase:('not_evaluable' if not a.get(phase) else ('positive_logloss_evidence' if a[phase]['logloss_improvement']['lo']>0 else 'not_demonstrated')) for phase in ['cv','holdout']}
    for phase in ['cv','holdout']:
     z=a.get(phase)
     if z:
      ci=z['logloss_improvement'];blend.append(f"| {league.upper()} | {market} | {phase} | {a['b']:.3f} [{a['b_ci'][0]:.3f}, {a['b_ci'][1]:.3f}] | {z['market']['logloss']:.4f} | {z['blend']['logloss']:.4f} | {ci['diff']:.4f} [{ci['lo']:.4f}, {ci['hi']:.4f}] |")
   for phase in ['cv','holdout']:
    z=mr.get('betting',{}).get(phase)
    if z:
     roi='—' if z['roi'] is None else f"{100*z['roi']:.2f}%";ci=z.get('roi_ci');ci='—' if not ci else f"[{100*ci['lo']:.2f}%, {100*ci['hi']:.2f}%]";bets.append(f"| {league.upper()} | {market} | {phase} | {mr['betting']['threshold']:.0%} | {z['bets']} | {roi} | {ci} | {z['flat_max_drawdown_units']:.2f}u | {100*z['quarter_kelly_return']:.2f}% | {100*z['quarter_kelly_max_drawdown']:.2f}% |")
 p.write_text(json.dumps(r,indent=2,allow_nan=False))
 text='''# Game-line experiments

This run does not establish a profitable edge over closing markets. NFL model coefficients and held-out log-loss improvements are inconclusive; NBA/NHL historical closing prices stop in June 2022, so their 2025-26 market/blend/betting holdout is unavailable. An unavailable holdout is not a positive result.

Run from repository root:

```bash
python3 models/v2/games/fetch.py
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 models/v2/games/train_eval.py
python3 models/v2/games/report.py
python3 models/v2/games/predict_daily.py --date 2026-10-21
```

`train_eval.py` is a complete fixed experiment: do not rerun it to tune against the saved holdout. `report.py` only summarizes already saved metrics; it does not re-evaluate predictions. Required libraries: requests, numpy, pandas, scipy, scikit-learn, xgboost and lightgbm.

## Design

The user game-line specification replaces CONTRACT.md's player-count targets and distribution scoring. The contract's expanding-window, strict date cutoff, holdout and honesty rules remain in effect. Existing v1 league models predict player props, so there is no compatible v1 game baseline to invent. Elo is the declared game baseline. Logistic GLM, XGBoost, LightGBM and an equal probability ensemble are compared. Simpler models are selected whenever CV log loss favors them.

Elo includes log margin of victory, a favorite adjustment, home advantage and 75% season retention. K and home advantage are selected using only the first three seasons; retention is fixed. Point-in-time features are Elo difference, rest (capped at 14 days), back-to-back status, prior-20 points scored/allowed and win fraction, plus neutral venue. Those are per-game scoring rates, not possession-adjusted ratings. Closing handicap/total is included only as the target's threshold. Moneyline is never a team feature. Teams are snapshotted together before any results from that date update ratings or rolling histories.

CV is expanding by season, beginning after the three early seasons. The last complete season, NFL 2025 and NBA/NHL 2025-26, is excluded from every family, coefficient, threshold and hyperparameter choice. Only chosen family and Elo baseline holdout metrics are reported. Pool coefficients are trained on earlier season out-of-fold model probabilities; final coefficients use pre-holdout out-of-fold probabilities. The model coefficient b is conditional on a freely fitted market coefficient and intercept, so a blend improvement can also reflect market recalibration.

Daily output uses the saved Elo parameters and prior completed results. Its `model` field accurately says `elo`; it does not deploy an unverified market blend. Retrospective selected GLMs and trees are saved in artifacts for inspection. NFL recent history comes from the supplied schedule snapshot; NBA/NHL are refreshed from cached public endpoints. A stale NFL snapshot limits future forecasts after this run.

## Forecast scores

Lower is better. Asterisk identifies CV choice. Market rows may have fewer games; blend_analysis contains the directly comparable paired subset. Only chosen family and Elo are scored on the holdout; market/blend also scored where closing prices exist. No comparable v1 game forecast exists.

| League | Market | Family | CV n | CV log loss | CV Brier | Holdout n | Holdout log loss |
|---|---|---|---:|---:|---:|---:|---:|
'''+ '\n'.join(rows)+'''

## Information beyond the market

Positive improvement means blend beats market; intervals are date-clustered 95% bootstrap CIs (1,000 resamples). b intervals use 250 date-clustered coefficient refits. Coefficients are fit on pre-holdout OOF forecasts. CV blend scores are themselves season-forward. Intervals do not account for family selection or multiple testing.

| League | Market | Split | b [95% CI] | Market log loss | Blend log loss | Improvement [95% CI] |
|---|---|---|---:|---:|---:|---:|
'''+ '\n'.join(blend)+'''

## Betting simulation

Edges are probability minus implied probability at the actual available side price. Threshold maximizes CV ROI among 2/4/6/8/10 percentage points with at least 50 bets, otherwise 10%. Because the threshold is selected and summarized on the same CV seasons, CV ROI is optimistic and descriptive. Holdout thresholds are frozen. Pushes count toward stakes/bets with zero return. Missing spread/total juice assumes -110; moneylines are never synthesized. NHL archive zero puck-line placeholders and implausible values are rejected; valid nonzero puck lines are used where available. Flat drawdown uses units; Kelly results start from a bankroll of one, staking quarter Kelly capped at 2% per bet. Same-date bets share the day's initial bankroll. Zero bets means undefined ROI, shown as a dash.

| League | Market | Split | Threshold | Bets | Flat ROI | ROI 95% CI | Flat max DD | Quarter-Kelly return | Kelly max DD |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
'''+ '\n'.join(bets)+'''

## Leakage and limitations

All stored feature-as-of dates are asserted strictly before each game date, rather than merely sampled. A separate score perturbation test verifies that same-date results do not alter another same-date forecast. No same-game box scores are inputs. Shuffled-label logistic sanity results and base-rate log loss are stored per market. A >0.03 log-loss gain over Elo triggers a dominant standardized-GLM-feature removal diagnostic. Calibration tables use ten probability bins and are in results.json. Pushes and tied moneylines are omitted from binary scores and model training, but included as zero-return simulated bets.

Archive validation found swapped spread/total values. NBA handicaps outside ±40 and totals outside [100,350] are rejected; NHL zero handicaps, handicaps outside ±3 and totals outside [2,15] are rejected. The affected NBA spread/total CV evaluations were recomputed after this data correction; no moneyline holdout was re-evaluated and no spread/total holdout odds exist to revisit. Closing provenance is source-level: nfldata documentation and explicit archive closing fields. Individual quote timestamps, book identity, stale prices, execution limits and upstream data rights cannot be independently verified. NFL franchise code changes can reset team history; no travel, injuries or lineups are modeled. There is no possession adjustment. Missing-price seasons cannot support market or betting claims. A synthetic symmetric -110 spread/total market probability is 0.5, not a reconstructed bookmaker forecast. NHL ambiguous one-sided total juice is ignored. Calibration and bootstrap diagnostics are descriptive and not a guarantee of profit.

See [ODDS_SOURCES.md](ODDS_SOURCES.md) for every attempted source, license caveats and coverage. Raw responses remain cached; results and saved models are reproducible from those snapshots. No repository files outside the assigned output/data directories were edited.
'''
 (HERE/'README.md').write_text(text)
 manifest={str(p.relative_to(CACHE)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(CACHE.glob('*')) if p.is_file()};(HERE/'source_manifest.json').write_text(json.dumps(manifest,indent=2));print('Updated README, market-family summaries, leakage diagnostic and source manifest')
if __name__=='__main__':main()
