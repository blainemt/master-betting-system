"""Render the audit's frozen result files, without rerunning or selecting models."""
import csv
import gzip
import json
from pathlib import Path

OUT = Path(__file__).resolve().parent


def read(name):
    return json.loads((OUT/name).read_text())


def pct(p):
    return f'{p*100:.2f}%'


def table(headers, rows):
    return '\n'.join(['| '+' | '.join(headers)+' |', '| '+' | '.join(['---']*len(headers))+' |']+
                     ['| '+' | '.join(map(str, r))+' |' for r in rows])


h, f = read('historical_metrics.json'), read('graded_metrics.json')
incident, attribution = read('nov2_regrades.json'), read('prior_attribution.json')
coverage, gate = read('coverage.json'), read('promotion_gate.json')
rows = []
for cohort, result, groups in [('Historical 2025–26', h, ['overall', 'experience', 'stat']),
                              ('Graded venue contracts', f, ['overall', 'side', 'experience', 'stat', 'venue'])]:
    for group in groups:
        for name, scores in result[group].items():
            a, b = scores['before'], scores['after']
            rows.append([cohort, name, a['n'], f"{a['brier']:.5f} → {b['brier']:.5f}",
                         f"{a['logloss']:.5f} → {b['logloss']:.5f}",
                         f"{pct(a['ece'])} → {pct(b['ece'])}", pct(a['hit_rate'])])
summary = table(['Cohort', 'Slice', 'N', 'Brier before → after', 'Log loss before → after', 'ECE before → after', 'Recorded-side hit rate'], rows)

all_buckets = []
for cohort, result in [('historical_2025_26', h), ('graded_contracts', f)]:
    all_buckets.extend(dict(cohort_set=cohort, **r) for r in result['calibration_buckets'])
with (OUT/'calibration_buckets.csv').open('w') as file:
    writer = csv.DictWriter(file, fieldnames=list(all_buckets[0]), lineterminator='\n')
    writer.writeheader()
    writer.writerows(all_buckets)

with gzip.open(OUT/'graded_predictions.jsonl.gz', 'rt') as file:
    graded = [json.loads(line) for line in file]
with gzip.open(OUT/'historical_predictions.jsonl.gz', 'rt') as file:
    historical = [json.loads(line) for line in file]


def aggregate_buckets(records):
    rows = []
    for method in ('before', 'after'):
        for label, lo, hi in [('<50', 0, .5), ('50–59', .5, .6), ('60–69', .6, .7),
                              ('70–79', .7, .8), ('80–89', .8, .9), ('90+', .9, 1.01)]:
            rs = [r for r in records if lo <= r[method] < hi]
            if not rs:
                continue
            import math
            p = [max(1e-8, min(1-1e-8, r[method])) for r in rs]
            y = [r['y'] for r in rs]
            n = len(rs)
            rows.append([method, label, n, pct(sum(p)/n), pct(sum(y)/n),
                         f'{sum((a-b)**2 for a,b in zip(p,y))/n:.5f}',
                         f'{sum(-b*math.log(a)-(1-b)*math.log1p(-a) for a,b in zip(p,y))/n:.5f}'])
    return table(['Model', 'P bucket', 'N', 'Mean P', 'Hit rate', 'Brier', 'Log loss'], rows)


incident_table = table(['Player / Less strike', 'Total / current / prior-season N', 'Old → new mean', 'Projected 3PA × 3P%',
                        'Less raw before → after', 'Less v1-policy before → after', 'More after'],
                       [[f"{r['player']} / {r['strike']}", f"{r['history_total_n']} / {r['history_current_n']} / {r['history_previous_n']}",
                         f"{r['old_mean']:.3f} → {r['new_mean']:.3f}",
                         f"{r['projected_three_attempts']:.2f} × {pct(r['projected_three_pct'])}",
                         f"{pct(r['before_under_raw'])} → {pct(r['after_under_raw'])}",
                         f"{pct(r['before_under_policy'])} → {pct(r['after_under_policy'])}",
                         pct(r['after_more_raw'])] for r in incident])
shrink_table = table(['Player', 'Own weighted 3PM/min', 'Pooled role 3PM/min', 'Prior weight', 'Change to chain mean'],
                     [[r['player'], f"{r['weighted_own_threes_per_minute']:.4f}",
                       f"{r['pooled_role_threes_per_minute']:.4f}", pct(r['generic_prior_fraction']),
                       f"{r['shrink_delta_makes']:+.3f}"] for r in attribution])

report = f"""# NBA new-player prior audit — November 2, 2026

**Decision: do not promote `{gate['candidate_version']}`.** The requested hierarchy is implemented and backtested. Pooled proper scores improve slightly, but the historical confidence interval includes no improvement; forward calibration and verified-rookie calibration are inadequate. No active policy, daily predictions, frozen lists, real-bet files, recorder or service was changed by this audit. Work is local only.

This independent audit uses distinct files because another Codex process was already developing `models/nba_hierarchical.py` in the same workspace. Its candidate, artifacts and any separate parlay work are not the model evaluated here.

## What the original model actually uses

`models/history_metadata.py:from_rows` sets `history_n` and `sample_size` to distinct **same-season** appearances. It deliberately leaves `rookie=None`. Six is not proof of a six-game model or of rookie status. The served per-market `sample_n` is 100 for Cade and Bane (a capped feature), and six for Yaxel. Strictly before Nov 2, the independently scheduled archive has 202 Cade appearances, 199 Bane appearances, and six Yaxel appearances. Last-season coverage is 64, 82, and zero respectively.

`models/v2/nba/features.py:load_games` joins cached NBA boxes to completed regular-season schedules, excludes the Cup championship and non-NBA teams, skips DNP/zero-minute rows, deduplicates game IDs, and orders dates. `build` and `build3` form every feature on a date before adding any result from that date. Historical rosters/injuries are not fabricated. This audit adds `three_attempts` to the parser; existing feature columns and deployed coefficients stay unchanged.

The ordinary v2 features use last-25 rates with 150 league-rate pseudo-minutes, last-five rates with 100 pseudo-minutes, L3/5/10/25 minute summaries, usage and opponent-position features. These windows cross season boundaries. `V3State.make3` adds last-60 appearance EWMA rates (half-lives 3/7/14) with **150 pooled position × starter-role pseudo-minutes**, plus EWMA minutes. The pooled role includes earlier completed seasons; its own seed is 100 minutes at a generic stat rate. There is no player-specific last-season anchor, college/draft profile, or 3PA feature in the served design.

The selected points/rebounds families are `v3_glm_empirical`; assists/threes are `v3_glm`. A multiplicative GLM corrects the seven-appearance-half-life minutes × rate chain using 70 pregame columns. Points/rebounds use empirical joint count residuals; assists/threes use NB2 count dispersion. Threes models **made threes directly**. A frozen train-only threes correction adds a very small minutes-trend correction. Availability/vacated features are quarantined; blowout minute adjustment was disabled in the incident prediction.

PRA selects `p0_minutes_rate150_nb2_empirical`: L5 mean minutes times **all available career** PRA per-minute production plus 150 pseudo-minutes at `.75`. Its docstring says “same-season rate, prior-season anchor,” but its implementation does neither split. PRA residuals are fitted on actual joint PRA, not by adding independent marginal variances. Selected artifacts train through 2026-04-13.

`engine/conservative_review.py` is a decision overlay, not a fitted forecaster. For NBA it computes `min(raw, .5+.8*(raw-.5), ceiling)`; threes cap at .79, points at .64, PRA uses .5 shrink weight and .69 cap. It applies to both directions, with no explicit Under coefficient. `today_build.py` ranks eligible candidates by this value and stops at at most 16; its .65 Dabble floor allows only raw threes probabilities at least .6875. Over and Under values under this one-sided conservative map do not generally sum to one; proper-score tables below use the complementary raw predictive distributions.

## Is there an Under bias?

There is a real **new-player small-sample problem**, but the claim that veterans have no prior history is false. The generic shrinkage can depress a high-volume shooter's rate; its direction depends on the player's rate relative to the pool. Reconstructing the exact v3 chain before its fitted GLM correction gives:

{shrink_table}

About half of Yaxel's rate chain comes from the generic forward/starter prior. Bane's chain is pulled down by .162 makes; Cade's is pulled **up** by .062. These are chain attributions, not changes to the final nonlinear GLM forecast. Older minutes in the EWMA also dilute recent starting roles: original minute projections were 31.29 Cade, 32.56 Bane and 31.66 Yaxel; recent-start projections are 33.14, 36.32 and 31.32.

The historical baseline selects Under on 90,277/131,120 synthetic player-stat lines (68.85%); those Unders predict 62.13% and hit 62.13%. This count alone is not miscalibration: count distributions are skewed and synthetic lines sit above a floored recent mean. On the graded cohort baseline Unders predict 60.74% and hit 64.97%; there is no evidence of blanket Under overconfidence there. The new candidate's rookie ECE is **10.76%**, worse than baseline 6.76%, despite a tiny proper-score improvement. Sparse rookies remain unresolved.

## Implemented challenger

`models/nba_hierarchical_audit.py` freezes position × usage × 3PA archetypes from 2023–24 player-season rates. Sparse bins back off within the same position, never to an all-player league average. Usage and 3PA bins at prediction use only prior appearances. Missing attempt counts remain unknown, not zero. A supplied college/draft profile can provide translated NBA rates only with a source and a strictly prior `asof`; no college statistics were invented or used in this run.

For each player, per-minute current-season points/rebounds/assists rates blend with that player's last-season NBA rates. Current weight is `n_current/(n_current + min(20,n_previous))`; last-season rates retain a role-prior regularizer weighted by `n_previous/(n_previous+8)`. With no previous-season NBA data the role prior receives eight equivalent games. A returning veteran without last-season appearances uses the role prior, rather than treating absent games as zero production. The prior weight is explicit in each output.

Minutes use the last five current-season appearances, preferentially recent starts when the player is still starting and has at least two such starts, with a three-appearance half-life. Previous-season minutes are fallback only. Threes project per-minute 3PA separately, then multiply projected attempts by a beta-smoothed current/previous-role shooting percentage (80 prior attempts, with previous-player accuracy regularized by 30 role attempts). Count dispersion is fitted per stat on 2024–25 residuals; PRA uses the joint observed sum. The candidate changes neither deployed pickle contracts nor original coefficients. All zero-history projections require a known position; a small game count never assigns rookie status.

## Evaluation design and coverage

The source archive has 3,782 independently verified completed NBA games: 1,230 in each of 2023–24, 2024–25 and 2025–26, plus 92 in 2026–27 through the cached date. Archetypes use only 2023–24; dispersion uses only 2024–25. The one prespecified challenger is evaluated on 2025–26 (26,224 player-games × five stats = 131,120 rows) and on graded venue contracts with box calendar dates strictly before 2026-11-02. This conservative calendar cutoff also excludes any late prior-evening games dated Nov 2 in UTC; it is not a claim that every PT-Nov-1 outcome is covered. Historical baseline families are refitted before 2025–26; the 2026-fitted serving artifacts are never scored as out-of-sample on their own training seasons. Historical lines are `floor(prior L10 mean)+.5`, not executable sportsbook contracts. The repo has previously examined 2025–26; this is a chronological diagnostic holdout, not an untouched validation set.

Read-only extraction covers 83,989 NBA Dabble/Kalshi `pick_log` captures, 22,909 frozen-list rows and five saved slip rows. It considers all five requested NBA markets. Reasons for exclusions are fully counted in `coverage.json`: 40,678 unsupported-market rows, 38,787 nonbinary/ungraded/void/push rows, 312 captures without proof of pregame timing (including the saved slip rows, whose prediction timestamps are not independently verified), 20,164 repeated contract captures, 514 invalid/missing probabilities, 16 missing completed player boxes and 21 incident/future rows. These counts are sequential and disjoint. There are 6,411 unique valid graded contracts before the history join; 219 lack the strict three-prior-appearance baseline panel, leaving **6,192 paired contracts: 5,608 Dabble and 584 Kalshi over eight outcome dates**. Saved final-box grades and recorded grades must agree; missing participants/DNPs are not assigned fabricated zeroes.

For historical cohorts, no-prior-NBA players are labeled `unknown_new_to_local_NBA`, not automatically called rookies. Cached roster `debutYear` or explicit zero years of experience provides evaluation-only rookie evidence for 191 current-season contracts; historical rookie labels are incomplete. Later roster data is used only to label evaluation slices, never to predict a historical game. Current-season rookie/veteran tables are therefore separated from historical NBA-new/veteran tables. First-three-appearance comparisons remain outside the paired baseline panel; the exclusions are reported, not treated as successes.

Each pair keeps the original contract side; its outcome cannot change when a projection changes. Hit-rate changes in probability buckets reflect changed allocation. Historical independent decision hit rate (each model choosing its own side) is **59.80% → 60.07%**. Proper scores are side-invariant at complementary half-point lines. At integer strikes predictions are conditioned on no push and actual pushes are excluded. Repeated captures and opposite-side/venue exposures are not independent: confidence intervals resample complete outcome dates.

## Before / after

{summary}

Historical date-cluster Δ log loss (after minus before): **−0.000217**, 95% CI **[−0.002445, +0.001978]**, 166 dates. Graded contracts: **−0.002434**, CI **[−0.018639, +0.009767]**, only eight dates. Improvements are not established statistically. Recorded logged probabilities, kept as a separate mixed/older-model diagnostic, score Brier .23140 and log loss .65423; the controlled comparison uses replayed frozen served families on the same contracts.

The aggregate improvement hides regressions: graded assists log loss rises .61858 → .64926, Kalshi .34258 → .34558, and historical NBA-new .65759 → .65839. Candidate historical points/rebounds/assists also regress. Threes improves in both cohorts, but aggregate rookie calibration worsens and no separate threes promotion was selected or tuned after opening the test set.

### Graded calibration buckets

{aggregate_buckets(graded)}

### Historical calibration buckets

{aggregate_buckets(historical)}

The complete **before/after × bucket × Over/Under × rookie/veteran/unknown** table, including N, mean probability, hit rate, Brier, log loss and ECE, is `calibration_buckets.csv`. `graded_metrics.json` and `historical_metrics.json` also give each side, experience group, stat and venue. Brier/log-loss rows are paired; bucketing itself can move contracts between rows.

## Requested Nov 2 threes legs, strictly pregame re-grade

{incident_table}

The candidate still favors **Less** on all three. Cade's and Bane's reported four makes would lose their Less legs; those results come from Blaine's report, not an independently final cached incident box. Yaxel's “2+” was live information and does not establish final loss of Less 2.5. Live Nov 2 outcomes are excluded from priors, dispersion fitting, testing and promotion decisions. The saved `today_slips.json` contains all three requested threes lines in `dabble_candidates`; only Yaxel is in its `dabble_selected` array. Bane's selected row there is assists, and Cade is absent. The distinct slip Blaine describes is not silently substituted for that saved selection.

These probabilities are an honest pregame reconstruction, not a fitted explanation that forces the eventual winners to More. In particular, weighting Bane's much larger previous season more heavily lowers his new projection despite stronger recent-start minutes. A future role-change prior needs independent evidence and validation; the reported four cannot become that evidence retrospectively.

## Promotion and verification

The prespecified gate (`evaluation_spec.json`) requires both proper scores to improve on both cohorts, a strictly favorable historical date-cluster log-loss interval, forward ECE ≤4%, at least 50 verified rookie contracts, and no side log-loss regression >.005. The challenger fails **historical confidence interval** and **forward ECE (4.65%)**. Rookie ECE of 10.76% and stat/venue regressions add substantive reasons to withhold it. The active review version remains `codex-conservative-2026-11-02-v1`; `today_slips` generation was not switched or rerun. The JSON candidate explicitly records `promotion_status=research_only`.

Meaningful unit/regression checks passed: **31 tests plus five subtests**, covering future/same-date exclusion, duplicate games, historical player anchors, separate attempt/accuracy behavior, recent starts and bench changes, missing attempts, position priors, joint PRA, normalized count mass, and existing P0/history/shrink behavior. Saved-receipt validation also passes all 11 checks: timing, incident exclusion, binary box outcomes, bucket coverage, candidate status, baseline artifact hashes and real-bet preservation. The protected-file receipt checks 256 files present at the start. No real-bet file changed. Nineteen existing list outputs changed concurrently in this shared repo (current/future dates and rerenders); this audit never wrote those files and did not restore them. Their exact paths and hashes are recorded in `protected_verification.json`. Historical lists through Nov 1 did not change. These externally observed differences prevent a blanket claim that the entire lists directory stayed byte-identical. No push, wager, service restart or recorder restart is part of this work.

Reproduce from the repository root:

```sh
OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 python3 research/codex_fix_newplayers_2026-11-02/independent_audit/evaluate.py
OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 python3 research/codex_fix_newplayers_2026-11-02/independent_audit/diagnose.py
python3 research/codex_fix_newplayers_2026-11-02/independent_audit/write_report.py
python3 research/codex_fix_newplayers_2026-11-02/independent_audit/verify.py
python3 -m pytest -q tests/test_nba_hierarchical_audit.py tests/test_p0.py tests/test_history_freeze.py tests/test_model_shrink.py
```

The graded DB and recorder continue to change externally. This run preserves the original pick extract, baseline artifact hashes, specifications, candidate JSON, paired prediction receipts, complete metrics and gate decision. A later extraction can have different coverage without making this run's frozen receipts disappear.
"""
(OUT/'REPORT.md').write_text(report)
print(OUT/'REPORT.md')
