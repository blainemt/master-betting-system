from pathlib import Path
import json
here=Path(__file__).resolve().parent;r=json.loads((here/'results.json').read_text())
s='''# NHL skater props v2

Run from the repository root:

```sh
python3 models/v2/nhl/fetch.py
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 models/v2/nhl/train_eval.py
python3 models/v2/nhl/predict_daily.py --date 2026-10-21
```

All fetches are public, cached in `data/raw/nhl_v2/`, with at most six concurrent requests. Existing api-web boxscores are read from `data/raw/nhl_box/`. The stats REST timeonice and summary reports work without authentication; shiftcharts are unnecessary. Season queries silently truncate at 10,000 rows, so the final fetch uses 200-game partitions and stable gameId/playerId pagination. Old truncated discovery caches are retained but never used by training.

Features include prior 3/5/10/20-game outcome means and EWMAs, season means, v1 shrunken last-10 means, prior TOI and PP TOI, PP share, shots and points per 60, PP points share, position, home status, season/career games played, team and opponent prior 10/20 shots/goals for and against, team goalie save percentage, and rest/back-to-back flags. Rolling windows cross season boundaries; season means and v1 features reset at the season boundary. EWMAs use the preceding 100 appearances, initialized to fixed priors. Cold starts use fixed defaults. Player/team history is explicitly filtered to dates strictly less than the target date.

Goalie features aggregate saves and shots faced by the opposing team's goalies over its preceding 20 games, shrunk by 90 saves / 100 shots. Actual same-game starter identity is never a feature. Position and team membership come from boxscore metadata, assumed knowable pregame; outcomes and minutes from that boxscore only update history after prediction features are built. Models are conditional on playing positive TOI; they do not model scratches or injuries.

Families: exact v1 shrunken Poisson SOG baseline and refitted v1 Poisson GLM; standardized ridge Poisson GLM with new features; NB2 log-link IRLS with training-only moment dispersion; XGBoost count:poisson; LightGBM poisson; and an equally weighted mean ensemble of the four new models. Ensemble NB dispersion is half the NB GLM training estimate. Points uses an explicitly labelled v1 analogue with a fixed 0.45 prior and weight 10 because the original v1 implements only SOG. Tree settings and regularization are fixed in code. Selection minimizes pooled CV binary log loss, preferring the Poisson GLM if within 0.001 of the best family.

Expanding monthly validation covers 2024–25, initially training on 2023–24. Selection and settings are frozen before the 2025–26 holdout is evaluated; only baseline and chosen family receive holdout metrics. Saved operational models then refit on all data through 2025–26. Live 2026–27 evaluation uses those frozen pre-live models with rolling prior-date features. The daily artifacts use the same pre-live models. Live outcomes are never used to select a family.

Isotonic calibration is evaluated as a separate probability-only ensemble diagnostic, fitting only on earlier completed CV folds; the first month uses uncalibrated probabilities. It is not eligible for selection because one pooled calibrator across several lines does not define a coherent count PMF. Saved selected models always supply a full Poisson or NB count distribution. Daily PMFs cover at least 99.995% mass.

Binary scores pool the pseudo line floor(prior-10 mean)+0.5 and fixed SOG lines 1.5/2.5/3.5 or points lines 0.5/1.5 equally. Each line also has separate scores in results.json. Log loss and Brier are lower-is-better; count log score is mean log probability, higher-is-better. MAE evaluates predicted means. Confidence intervals are paired date-clustered bootstrap intervals (1,000 resamples); positive baseline-minus-family differences favor the family. They do not adjust for model selection.

'''
s+='Data coverage: '+json.dumps(r['data_coverage'])+'\n\n'
for key,m in r['markets'].items():
 s+=f'## {key}\n\nChosen: **{m["chosen"]}**.\n\n| Family | CV log loss | CV Brier | CV count log score | CV MAE | Gain 95% CI | Holdout log loss | Live log loss |\n|---|---:|---:|---:|---:|---|---:|---:|\n'
 for k,f in m['families'].items():
  cv=f['cv'];ci=f['ci_vs_baseline'];ho=f.get('holdout');live=f.get('live');s+=f'| {k} | {cv["logloss"]:.5f} | {cv["brier"]:.5f} | {cv["count_logscore"]:.5f} | {cv["mae"]:.4f} | {ci["diff"]:.5f} [{ci["lo"]:.5f}, {ci["hi"]:.5f}] | '+(f'{ho["logloss"]:.5f}' if ho else '—')+' | '+(f'{live["logloss"]:.5f}' if live else '—')+' |\n'
 s+='\nLeakage checks:\n\n'
 for check in m['leakage_checks']:s+=f'- {check["name"]}: {"PASS" if check["passed"] else "FAIL"}. {json.dumps(check["result"])}\n'
 s+='\nEarlier-fold isotonic diagnostic: '+json.dumps(m['isotonic_diagnostic'])+'\n\n'
 if m['chosen'] in ('glm_poisson','v1_glm','v1_baseline','negbin_glm'):s+='The tree/ensemble families did not justify selection over the chosen simpler model under the predefined rule.\n\n'
s+='''## Operational limitations

No bookmaker lines, prices, starting-goalie announcements, injuries, confirmed combinations, or scratches are supplied. Daily candidates come from dated-game teams and their season roster endpoint; historical roster snapshots are not guaranteed by NHL, and all roster skaters can include inactive players. The season roster endpoint supplies full display names. Opponent and team context for a traded player follows the target-game team; player history follows the player ID. Missing supplemental stats default to zero, and coverage is reported. Daily refresh gets completed boxscores strictly before the target date and no later than yesterday; it does not retrain the frozen model. Future dates use all available earlier history. Cached schedules are immutable; delete a dated cache manually if an official reschedule must be reflected. No empirical claim of beating a baseline should be inferred where the date-clustered interval includes zero. Distribution assumptions may miss tail dependence, changing roles, and overdispersion. Results provide forecasting comparisons, not estimates of betting profit.
'''
(here/'README.md').write_text(s)
