from pathlib import Path
import json
import pandas as pd
P=(Path(__file__).resolve().parents[2]/'research/bench_side');r=json.loads((P/'results.json').read_text());g=pd.read_csv(P/'games.csv');h=pd.read_csv(P/'team_halves.csv')
r['reason']='Half-profile association retained as exploratory; exact bench mechanism and profitability untestable: bench-to-end mapping and contemporaneous half-market lines unavailable. Exact historical coaching era unverified and not covered. No market betting rule derived.'
r['scoring_proxy']['limitation']='No closing market; half totals are scoring proxies, not betting lines. 1H orientation is available by halftime for 2H forecasting; pregame availability for 1H is UNKNOWN. Full-game proxy excludes OT.'
r['scoring_proxy']['followup_status']='Arena/orientation allocation was added after viewing initial results; its same-holdout improvement is exploratory and needs a fresh season.'
r['odds_audit']['cached_audit']=json.loads((P/'cached_odds_audit.json').read_text())
r['holdout_only_arenas']=g[~g.arena_id.isin(g[g.season.eq(2022)].arena_id)].groupby(['arena_id','arena']).size().reset_index(name='n_games').to_dict('records')
r['verdicts']={'physical_end_points_shooting':'rejected as a stable predictive clue in this test','arena_orientation_half_profile':'kept as exploratory observational clue','exact_bench_mechanism':'untestable','profitable_market_betting_rule':'untestable'}
for a in r['scoring_proxy']['arena_orientation_half_allocation_holdout'].values():a['note']='Proxy targets. 1H mode is retrospective for 1H; available by halftime for 2H. Added after initial output: exploratory.'
(P/'results.json').write_text(json.dumps(r,indent=2,allow_nan=False)+'\n')
ss=r['scoring_proxy'];pooled=[a for a in r['hypotheses'] if a['arena_id']=='POOLED'];profiles=[a for a in r['hypotheses'] if a['variant']=='total_half_profile']
passing=[a for a in r['hypotheses'] if a['fdr_pass']];retained=[a for a in passing if a['verdict']=='kept_observational_only'];pp=next(a for a in pooled if a['variant']=='total_half_profile')
text=f'''# NBA bench-side clue: results

**Verdict: keep the arena/orientation half-scoring profile as an exploratory clue; profitability and the exact bench mechanism are UNTESTABLE.** Stable physical-end shooting advantages are rejected in this test. This is a modern replication of an old anecdote, not a test of the guest's actual historical wagers.

The episode and claim are documented in [SOURCE.md](SOURCE.md): Haralabos Voulgaris, My First Million #674, February 7, 2025. The reported market is combined half-game totals, particularly second-half overs. Exact wording is from a third-party transcript; audio verification, specific arenas and precise historical seasons remain UNKNOWN. No team-total or full-game edge was verified from the source.

## Data and design

- Fit **2022–23**, holdout **2023–24**, 1,230 regular-season games each: **{r['n_games']:,} games, {r['n_team_halves']:,} team-halves, {r['n_shots']:,} FG attempts**, {r['n_3p_attempts']:,} 3P attempts, {r['arenas']} actual venue IDs. All games joined and passed validation; no exclusions.
- Mirrored NBA CDN full-court PBP provides attack end, score and shooting; shotdetail supplies home/away/date; ESPN supplies venue. Legacy shot coordinates are basket-normalized and were not used to label ends. Opposing teams attack opposite ends and reverse at halftime. Minimum modal-side agreement {r['minimum_side_agreement']:.2%}; short-shot x/end consistency {r['minimum_coordinate_agreement']:.2%}.
- Feed left/right is **not a verified bench label or fixed building compass direction**. Bench mapping and coordinate orientation stability across games are UNKNOWN. Venue names are ESPN's present labels; arena IDs define groups. Shared Los Angeles venue is one arena. Alternate/neutral venues remain in descriptive data.
- **28 venues** have at least 10 training games in each orientation; five training venues fail this minimum, and two venues appear only in the holdout. All 35 appear in descriptive outputs.
- For physical-end effects, regress paired home/visitor half contrasts on home-first direction, allowing an arena-specific home/half intercept. This distinguishes a basket/end effect from a fixed first/second-half difference. For the total profile, regress **D = regulation 2H total − 1H total** on home-right-first, with venue intercepts pooled. No end/bench inference is made from modal arena choice.
- HC3 robust OLS; one game per observation. Benjamini–Hochberg q=.10 across **{len(r['hypotheses'])} tests** = (28 arenas + pooled) × (points, FG%, 3P%, total-half profile). {len(passing)} training hypotheses pass; {len(retained)} also retain sign and improve frozen-model holdout MSE. No separate holdout significance requirement was imposed. [Full hypotheses and CIs](hypotheses.csv).
- The arena effects do **not** control visiting coach/team or injuries, lineup changes, tactical changes or schedule composition. Results are associations and cannot identify the claimed cause. No model was selected on holdout hit rate.

## Effect sizes and out-of-sample validation

Positive physical effects mean right minus left per team-half. FG and 3P effects below are **percentage points** from paired team-half fractions, not pooled shot-weighted rates. Total profile effects mean D(home-right-first) − D(home-left-first). Positive MSE lift is improvement; units are outcome units squared.

| Pooled variant | Train effect | Train BH q | Holdout effect | Holdout MSE lift | Verdict |
|---|---:|---:|---:|---:|---|
'''
for a in pooled:
 scale=100 if a['variant'] in ['physical_fg','physical_3p'] else 1
 text+=f"| {a['variant']} | {a['train_effect']*scale:+.3f} | {a['q_value']:.5g} | {a['oos_effect']*scale:+.3f} | {a['oos_mse_lift']*scale*scale:+.4f} | {a['verdict']} |\n"
text+=f'''
Pooled eligible-venue N is **{pp['train_n_games']} train / {pp['test_n_games']} holdout games**. Total-profile train 95% CI [{pp['train_ci95'][0]:.2f}, {pp['train_ci95'][1]:.2f}], holdout CI [{pp['oos_ci95'][0]:.2f}, {pp['oos_ci95'][1]:.2f}]. Frozen profile regression reduces holdout MSE by **{pp['oos_mse_relative_lift']:.2%}** versus its arena-intercept baseline. A −5.35-point profile difference would correspond to opposite ±2.68-point half allocations **if expected full-game scoring were held constant**; it is not a −5.35-point full-game effect. Direction signs vary by arena, consistent with the need to map local benches rather than use one league-wide left/right rule.

The four arena-level physical points/FG hypotheses that pass training FDR (Dallas and New Orleans) all reverse sign and worsen MSE in holdout. No physical 3P hypothesis passes training FDR.

### Arena-specific half profiles

These are raw arena orientation associations, potentially confounded by the visiting teams that choose orientation. Every tested arena is shown; untested small/one-sided venues are in results.json and the venue inventory below.

| Arena (current ESPN label) | N train/test | Train ΔD pts | BH q | Holdout ΔD pts | OOS MSE lift | FDR + OOS |
|---|---:|---:|---:|---:|---:|---|
'''
for a in sorted(profiles,key=lambda a:a['arena']):
 if a['arena_id']=='POOLED':continue
 text+=f"| {a['arena']} | {a['train_n_games']}/{a['test_n_games']} | {a['train_effect']:+.2f} | {a['q_value']:.4f} | {a['oos_effect']:+.2f} | {a['oos_mse_lift']:+.2f} | {'retained observational' if a['verdict']=='kept_observational_only' else 'rejected'} |\n"
text+='''
## Scoring proxy versus market odds

The read-only database contains October 2026 NBA events/quotes, not the study seasons. Cached historical ESPN scoreboards and summaries also lack odds (see cached_odds_audit.json). **No matching historical closing game totals, team totals, 1H totals or 2H totals were available.** No archived odds were represented as closing prices without a timestamp.

Baseline: training-season ridge regression, alpha=50, team offense/opponent defense, home advantage and half indicator; frozen for the later season. No holdout outcome updates. The first augmentation adds shrunk arena/end scoring residuals. It fails across every scoring target:

| Holdout scoring target | N | Baseline MAE | End-adjusted MAE | Baseline MSE | End-adjusted MSE |
|---|---:|---:|---:|---:|---:|
'''
for name,a in ss['holdout'].items():text+=f"| {name} | {a['n']} | {a['baseline_mae']:.3f} | {a['side_augmented_mae']:.3f} | {a['baseline_mse']:.3f} | {a['side_augmented_mse']:.3f} |\n"
text+='''
A follow-up augmentation uses arena × first-half orientation residuals, shrunk by 20 games, to allocate predicted full-game scoring between halves while preserving its sum. **This was added after the initial results were inspected; its same-holdout improvement is exploratory and needs a fresh season.** It is closer to the podcast's half-profile claim than the simple physical-end correction.

| Holdout regulation half total | N | Baseline MAE | Profile-adjusted MAE | Baseline MSE | Adjusted MSE | Relative MSE lift |
|---|---:|---:|---:|---:|---:|---:|
'''
for name,a in ss['arena_orientation_half_allocation_holdout'].items():text+=f"| {name} | {a['n']} | {a['baseline_mae']:.3f} | {a['augmented_mae']:.3f} | {a['baseline_mse']:.3f} | {a['augmented_mse']:.3f} | {a['relative_mse_lift']:.2%} |\n"
text+='''
Mean absolute half-total prediction change is 1.430 points. Full-game expected points are unchanged by the allocation model. 1H mode is observed retrospectively for a 1H prediction; pregame availability is UNKNOWN. The first-half orientation is observable by halftime for a 2H forecast. No actual market price comparison or profit calculation follows from either proxy. Second-half analysis here excludes overtime; a real bet's settlement rule must be verified.

**Betting rule: none derived against an observed market. Hit rate: UNKNOWN/null. ROI: UNKNOWN/null.** The requested 52.4% reference is approximately the 52.381% break-even rate at −110 with no pushes. Predicting a synthetic baseline cannot establish beating that rate at sportsbook lines. This study neither verifies nor disproves the guest's claimed profits.

## Descriptive scoring and shooting

| Season | Games | Mean 1H combined pts | Mean regulation 2H combined pts | Mean OT pts per game |
|---|---:|---:|---:|---:|
'''
for a in r['descriptive']:text+=f"| {a['season']}–{str(a['season']+1)[2:]} | {a['n_games']} | {a['mean_1h']:.3f} | {a['mean_2h_regulation']:.3f} | {a['mean_ot_points_per_game']:.3f} |\n"
text+='''
Raw pooled splits below are descriptive, shot weighted for shooting, and do not distinguish end from half/team mix. All arena × half × end splits (points, FG%, 3P%, counts) are in [descriptive_splits.csv](descriptive_splits.csv).

| Season | End | Team-halves | Pts/team-half | FG% | 3P% |
|---|---|---:|---:|---:|---:|
'''
for (season,side),a in h.groupby(['season','side']):text+=f"| {season} | {side} | {len(a)} | {a.points.mean():.3f} | {100*a.fgm.sum()/a.fga.sum():.3f} | {100*a.fg3m.sum()/a.fg3a.sum():.3f} |\n"
text+='''
### Venue inventory

| Arena ID | Current name | Games train/test |
|---|---|---:|
'''
for (aid,arena),a in g.groupby(['arena_id','arena']):text+=f"| {aid} | {arena} | {int(a.season.eq(2022).sum())}/{int(a.season.eq(2023).sum())} |\n"
text+='''
## Reproduction and validation

Use python3 with numpy, pandas, scipy, scikit-learn and requests. From /workspace/mb-iter:

```sh
python3 models/lab_bench_side/download_venues.py
python3 models/lab_bench_side/analyze.py
python3 models/lab_bench_side/report.py
python3 models/lab_bench_side/verify.py
```

The four NBA archives are retained alongside the report; [manifest.json](manifest.json) contains exact source URLs, byte counts and SHA256 hashes. Only two seasons and 14 sequential monthly ESPN requests were downloaded, with one-second spacing. Two denied direct CDN probes were not retried; three exploratory ESPN date-range probes returned 400. No paid API or mass game-by-game requests. Downloader reuses cached months. Statistical code uses numpy OLS and explicit HC3 covariance; statsmodels is not required. [validation.json](validation.json) records independent score/count/orientation, BH, and regression checks, all passed. Scripts, data and reports only write within the authorized directories. No database writes or git mutations were performed.

Artifacts: results.json (all numerical tests and verdicts), hypotheses.csv (116 tests), games.csv (2,460 games), team_halves.csv (9,840 observations), descriptive_splits.csv (all arena/pooled splits), half_profile_predictions.csv (frozen predictions), cached_odds_audit.json and SOURCE.md.
'''
(P/'RESULTS.md').write_text(text)
print('Wrote RESULTS.md and updated results.json; retained observational hypotheses:',len(retained))
