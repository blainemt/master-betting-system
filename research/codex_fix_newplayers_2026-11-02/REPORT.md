# NBA new-player prior repair and normal-line Kalshi replay — 2026-11-02

**Decision: do not promote `nba-hierarchical-attempts-2026-11-02-v2`.** The candidate improves average posted-prop Brier and log loss, but the paired intervals include no improvement, only 8 dates are available, and Kalshi/assists regress. Rookie calibration is still insufficient. The active review policy remains `codex-conservative-2026-11-02-v1`. No orders or service restarts were made.

The earlier independent audit is preserved in [independent_audit/REPORT.md](independent_audit/REPORT.md). It evaluates a different hierarchical candidate and controlled V3 replay; its results are not pooled with the candidate or Kalshi replay here. Both evaluations reject promotion.

## Diagnosis

`history_n=6` is not the full modeling sample. [models/history_metadata.py](../../models/history_metadata.py) deliberately reports same-season positive-minute appearances; `sample_n` in each market reports the capped modeling history. The captured prediction has `sample_n=100` for Cade and Bane and `sample_n=6` for Yaxel. Across Dabble candidates the current-season counts include 2, 4, 5, 6, 7 and unknown, rather than six for everybody. Small NBA history is real for Yaxel; the claim that all veterans have no prior is false.

| Player | All earlier NBA appearances | Last-season NBA games | Current-season games | Served market sample_n |
|---|---:|---:|---:|---:|
| Cade Cunningham | 202 | 64 | 6 | 100 |
| Desmond Bane | 199 | 82 | 6 | 100 |
| Yaxel Lendeborg | 6 | 0 | 6 | 6 |

The actual prediction path is `models/registry.py` → `models/v2/runtime.py` → captured daily NBA PMFs. Daily generation loads all locally verified regular-season seasons, uses date-batched state and the selected saved artifacts. [incumbent_artifacts.json](incumbent_artifacts.json) records the actual unpickled model classes, offsets, inputs and training cutoffs:

| Market | Selected family / probability distribution | History and prior construction |
|---|---|---|
| Points | `v3_glm_empirical`; empirical count residual distribution | 7-appearance-half-life minutes × shrunk per-minute rate, with GLM correction and additional 3/14-half-life, usage, pace and position features |
| Rebounds | `v3_glm_empirical`; empirical count residual distribution | Same feature/history architecture as points |
| Assists | `v3_glm`; NB2, alpha 0.103941 | Same feature/history architecture; directly models assists |
| Threes | `v3_glm`; NB2, alpha 0.144004 | Same feature/history architecture; directly models makes, with no 3PA × accuracy chain |
| PRA | `p0_minutes_rate150_nb2_empirical`; empirical count residuals on the joint sum | L5 minutes × (all earlier P+R+A + 150 × .75)/(all earlier minutes + 150); no explicit season separation |

In [V3State](../../models/v2/nba/v3_features.py), the shrink target is position × historical starting role, not a single league mean. It pools all earlier box rows in that group with a 100-minute default anchor (points .46, rebounds .18, assists .11, threes .05 per minute). The player rate uses up to 60 earlier appearances, appearance decay at half-lives 3/7/14 and 150 prior minutes. Histories persist across seasons; calendar offseason length does not reset the appearance decay. The GLM offsets actually selected are `points_chain_h7`, `rebounds_chain_h7`, `assists_chain_h7`, `threes_chain_h7`; the final mean can move either way after its correction.

[p0.nba_features](../../models/v2/market/p0.py) has a misleading “same-season / prior-season anchor” docstring: its NBA implementation sums all supplied history and uses fixed defaults. It does not implement the separate own-player previous-season anchor that the comment suggests. PRA uses that helper. [models/nba.py](../../models/nba.py), the older fallback, does use L10 mean minutes and L25 per-minute rates with 150 minutes of league shrink. Its runtime league aggregate includes the full loaded archive, so blindly replaying that runtime at historical dates would leak future league totals; this experiment reconstructs running earlier-date totals instead.

Role shrink can lower a high-volume shooter, but that does not explain every Under. Isolating the served V3 rate shrink before its GLM correction gives:

| Player | Own decayed 3PM/min | Role prior 3PM/min | Prior weight | Mean change caused by rate shrink |
|---|---:|---:|---:|---:|
| Desmond Bane | 0.08466 | 0.06828 | 30.34% | -0.162 threes |
| Cade Cunningham | 0.06193 | 0.06828 | 31.19% | +0.062 threes |
| Yaxel Lendeborg | 0.06229 | 0.05373 | 49.92% | -0.135 threes |

Thus shrink pushes Bane and Yaxel down, while it pushes Cade slightly up. Yaxel has roughly half his effective rate weight in a broad forward/starter prior that lacks shooting volume. [history_diagnosis.json](history_diagnosis.json) preserves the calculation and each player’s six recent attempts/makes/minutes.

The selector adds an Under concentration: 14 of the 16 archived selections are Less. The conservative policy compresses probabilities above .5, caps points at .64, then the Dabble selector requires .65. Consequently no points leg can qualify there. The function also preserves probabilities below .5 unchanged, so the two displayed side estimates need not sum to one. These are decision estimates, not a calibrated two-sided distribution. A few missed Unders do not establish a universal Under forecasting bias: on the full graded sample, saved Unders actually won more often than their mean saved probability. Direction and bucket results below distinguish selection concentration from calibration.

## Implemented candidate

[models/nba_hierarchical.py](../../models/nba_hierarchical.py) implements `nba-hierarchical-attempts-2026-11-02-v2` as an isolated research model. For each rate:

```text
r_new = (n_current * current_per_minute_rate + k * player_prior_rate) / (n_current + k)
k = min(20, previous_season_games), or 8 archetype games if no previous NBA season
mu_threes = projected_minutes * blended_3PA_per_minute * posterior_3P_percentage
```

The own last-season rate receives only 60 minutes of peer smoothing. A newcomer prior pools up to 20 earlier-season peers of the same position, nearest by usage-opportunities per 36 and 3PA per 36; peers are exposure-capped and similarity weighted. Usage is a box-score proxy (FGA + .44 FTA + turnovers), not measured possession share. There is no league-average fallback. A timestamped, translated draft/college rate profile is supported, but no unverified college translations were invented; this run uses role archetypes. Without role/minute evidence or eligible position peers, it declines to project.

Minutes use the last five appearances, restricting to recent starts when at least three are starts and at least two of the last three are starts. They do not use the target game’s minutes or starter flag. 3P accuracy has a beta prior: up to 200 prior attempts for veterans, 50 for newcomer peers. Current attempts update accuracy separately from volume. The count distribution moment-matches NB attempt thinning plus beta accuracy uncertainty; it is an approximation, not an exact beta/NB mixture. PRA variance is fitted to observed joint P+R+A, preserving aggregate covariance rather than summing independent variances. Strict integer Less excludes push mass.

Dispersion fits use Oct–Dec 2024; monotone side-consistent logistic calibration uses Jan–Apr 2025. Shapes, priors and the calibration are frozen before the Oct 2025–Nov 2026 test. The test does not tune them on Nov 2 outcomes. Artifact timing is checked at scoring time. These are chronological retrospective tests on an archive already used in other repository research, not a newly blind prospective holdout.

## Out-of-sample results

The box archive contains 3,782 completed regular-season games across 2023–26 season starts. The paired historical test contains 140,560 market/player-game observations (28,112 player-games, five markets) over 179 UTC dates. Its strikes are **synthetic** floor(L10 mean)+.5, with a fixed incumbent-favorite side. Before is a refitted v1 recipe, not a reconstruction of the served historical V3 family. This cannot establish Kalshi profit or serving-V3 superiority.

For real posted props, all stored Dabble/Kalshi pick rows and every frozen-list version/grade are scanned read-only. Earliest proven pregame binary contracts are deduplicated by venue, event, normalized player, market, side and line. Final box statistics independently verify saved grades. Other sports and unsupported markets are inventoried, not scored by an NBA model. Pushes, voids, missing probabilities/history, pending boxes and unproven timing are excluded explicitly. Nov 2 date and later rows are held out of this evaluation. A saved Nov 1 slip without an original issuance timestamp is inventoried but excluded rather than assigning it an invented timestamp. See [graded_inventory.json](graded_inventory.json), [graded_file_inventory.json](graded_file_inventory.json) and [graded_source_extract.jsonl.gz](graded_source_extract.jsonl.gz).

There are 6,206 paired posted contracts, across only 8 UTC dates. Before uses the saved model probability from its original source; it is not retrospectively recomputed. These contracts include both sides and overlapping list sources, which are correlated; the bootstrap clusters entire dates. Frozen lists are inputs only and were not rewritten. Binary scoring is conditional on playing and on graded support; it does not estimate availability/DNP probabilities.

| Cohort | n | Fixed-contract hit rate | Brier before → after | Log loss before → after | ECE before → after |
|---|---:|---:|---:|---:|---:|
| Historical pseudo lines; refitted v1 recipe | 140,560 | 58.76% | 0.23752 → 0.23145 | 0.66732 → 0.65328 | 1.76% → 1.32% |
| Historical new_no_prior_nba | 16,120 | 57.83% | 0.23968 → 0.23263 | 0.67214 → 0.65522 | 3.27% → 0.57% |
| Historical veteran | 124,440 | 58.88% | 0.23725 → 0.23129 | 0.66669 → 0.65302 | 1.59% → 1.47% |
| All paired posted Dabble/Kalshi props | 6,206 | 60.76% | 0.23198 → 0.22790 | 0.65550 → 0.64687 | 4.75% → 4.20% |
| Dabble | 5,662 | 58.81% | 0.24423 → 0.23885 | 0.68357 → 0.67147 | 5.39% → 4.44% |
| Kalshi | 544 | 81.07% | 0.10452 → 0.11395 | 0.36337 → 0.39084 | 5.18% → 10.06% |
| over | 2,425 | 54.14% | 0.23799 → 0.23112 | 0.66881 → 0.65187 | 8.07% → 3.70% |
| under | 3,781 | 65.01% | 0.22813 → 0.22584 | 0.64696 → 0.64367 | 6.92% → 6.90% |
| confirmed_rookie | 245 | 59.18% | 0.23460 → 0.22510 | 0.65790 → 0.63879 | 4.98% → 5.64% |
| confirmed_veteran | 4,955 | 60.71% | 0.22978 → 0.22668 | 0.65022 → 0.64520 | 4.53% → 4.15% |
| unknown | 1,006 | 61.43% | 0.24218 → 0.23459 | 0.68092 → 0.65709 | 8.63% → 7.11% |
| player_assists | 1,177 | 63.72% | 0.21810 → 0.22523 | 0.62411 → 0.64407 | 4.47% → 5.08% |
| player_points | 1,399 | 56.97% | 0.24261 → 0.23405 | 0.67952 → 0.65778 | 9.12% → 5.29% |
| player_points_rebounds_assists | 1,335 | 57.00% | 0.25300 → 0.24233 | 0.70601 → 0.68195 | 8.28% → 3.84% |
| player_rebounds | 1,291 | 63.36% | 0.22725 → 0.22151 | 0.64378 → 0.63293 | 5.02% → 5.90% |
| player_threes | 1,004 | 64.24% | 0.21159 → 0.21149 | 0.60672 → 0.60624 | 2.60% → 3.98% |

Hit rate stays fixed in these paired comparisons because the contract/side/outcome is fixed. Changes in bucket membership are reported separately. ECE uses ten equal-width bins. “Confirmed rookie” requires earlier same-season roster experience=0; veteran requires experience>0. Unknown remains unknown. The large historical newcomer group means no earlier NBA season in the archive, not proof of rookie eligibility.

Posted paired Brier gain: 0.00408, 95% date-cluster interval [-0.00087, 0.00878]. Log-loss gain: 0.00862, interval [-0.00342, 0.02145]. Positive gain is better. Historical pseudo-line gains are 0.00608 Brier and 0.01404 log loss, but those have a different baseline and market construction.

The uncalibrated hierarchical candidate is also preserved (`after_raw`) so improvements from the probability correction are not attributed solely to the prior. Per-market, per-side and per-rookie-status/observed-history calibration and hit rates are in [calibration.csv](calibration.csv), including historical synthetic and posted cohorts. Aggregate posted bucket results follow:

| Version | Probability bucket | n | Mean p | Hit rate | Brier | Log loss |
|---|---|---:|---:|---:|---:|---:|
| before | 0-10% | 13 | 7.31% | 30.77% | 0.26941 | 0.87231 |
| before | 10-20% | 65 | 16.03% | 32.31% | 0.24723 | 0.72018 |
| before | 20-30% | 181 | 25.62% | 46.41% | 0.28987 | 0.78617 |
| before | 30-40% | 312 | 35.46% | 45.83% | 0.25874 | 0.71187 |
| before | 40-50% | 712 | 45.64% | 54.07% | 0.25563 | 0.70450 |
| before | 50-60% | 2703 | 54.87% | 58.23% | 0.24390 | 0.68090 |
| before | 60-70% | 1179 | 64.47% | 63.87% | 0.22912 | 0.65058 |
| before | 70-80% | 462 | 74.05% | 69.70% | 0.21337 | 0.61909 |
| before | 80-90% | 310 | 84.90% | 78.39% | 0.16935 | 0.52179 |
| before | 90-100% | 269 | 94.76% | 89.96% | 0.09091 | 0.32932 |
| after | 0-10% | 1 | 9.80% | 100.00% | 0.81366 | 2.32312 |
| after | 10-20% | 9 | 17.23% | 22.22% | 0.17551 | 0.53898 |
| after | 20-30% | 49 | 26.63% | 42.86% | 0.27256 | 0.74918 |
| after | 30-40% | 260 | 36.11% | 46.92% | 0.25711 | 0.70789 |
| after | 40-50% | 1604 | 46.36% | 52.00% | 0.25270 | 0.69857 |
| after | 50-60% | 2451 | 54.46% | 58.34% | 0.24386 | 0.68079 |
| after | 60-70% | 940 | 64.09% | 64.26% | 0.22989 | 0.65237 |
| after | 70-80% | 426 | 74.91% | 78.64% | 0.16798 | 0.51875 |
| after | 80-90% | 343 | 84.46% | 89.80% | 0.09445 | 0.34054 |
| after | 90-100% | 123 | 94.35% | 92.68% | 0.07051 | 0.37731 |

The independently retained audit provides an additional controlled serving-family comparison, using its own uncalibrated hierarchical candidate and different rate/accuracy regularization. Its historical test is 2025–26 only, and its real-line baseline replays frozen served families rather than using the saved logged probabilities. Its sample and estimand differ, so these rows are deliberately separate:

| Independent audit cohort | n | Fixed-contract hit rate | Brier before → after | Log loss before → after | ECE before → after |
|---|---:|---:|---:|---:|---:|
| Independent historical serving-family recipe | 131,120 | 59.80% | 0.23441 → 0.23371 | 0.66053 → 0.66032 | 1.13% → 3.58% |
| Independent controlled posted-contract replay | 6,192 | 60.97% | 0.23056 → 0.22793 | 0.65176 → 0.64933 | 4.69% → 4.65% |

That audit also fails its confidence/calibration gates and reports rookie ECE worsening to 10.76%. Its original report, source receipts, model and tests remain available unchanged under `independent_audit`; its candidate was not substituted into the parlay experiment.

## Nov 2 incident legs

These are retrospective reforecasts using only dates before Nov 2, not bets or a new live slip. The reported Cade and Bane threes legs occur in `dabble_candidates`, but neither is in the archived `dabble_selected`; Bane’s selected leg is assists. The report therefore evaluates the exact user-reported threes contracts explicitly rather than silently substituting the latest selected slip. All 16 archived selected legs are separately re-graded in [nov2_regraded.json](nov2_regraded.json).

| Player / Less line | Old raw p / policy p | New calibrated Less p | New More p | Mean old → new | New minutes | New 3PA × 3P% | Outcome evidence |
|---|---:|---:|---:|---:|---:|---:|---|
| Cade Cunningham 2.5 | 68.57% / 64.86% | 65.79% | 34.21% | 1.968 → 1.983 | 33.2 | 5.81 × 34.10% | User reported 4: Less loses |
| Desmond Bane 3.5 | 68.26% / 64.61% | 71.87% | 28.13% | 2.825 → 2.482 | 35.0 | 6.45 × 38.51% | User reported 4: Less loses |
| Yaxel Lendeborg 2.5 | 74.28% / 69.42% | 66.01% | 33.99% | 1.731 → 1.973 | 32.6 | 5.53 × 35.68% | User reported 2+ live; final unknown |

The corrected model does **not** justify an automatic More flip on Yaxel. Its pregame More estimate is still below 50%. Nor does a last-season blend automatically raise every veteran: Bane’s previous-season shooting volume is below his hot six-game current sample, so the explicit blend lowers his mean. That is a substantive limitation of the requested prior rule, not a reason to tune it retrospectively until the known outcome looks favorable.

## Kalshi normal-line challenge

The read-only ladder extract contains 282,646 NBA snapshots. `game_lines.db` contains game moneylines/spreads/totals and **zero Kalshi rows**, so it cannot supply historical player-prop asks. In-play `live_snipe` scans are inventoried separately and excluded from pregame probability calibration. Existing combo fills/grades are read only as observational evidence. Exact extracts and outputs: [kalshi_quote_extract.jsonl.gz](kalshi_quote_extract.jsonl.gz), [kalshi_candidates.jsonl.gz](kalshi_candidates.jsonl.gz), [kalshi_replays.json](kalshi_replays.json), [kalshi_metrics.json](kalshi_metrics.json).

A normal line is the closest available Kalshi rung to a previously captured balanced Dabble main line, with the same scheduled event, player and stat, at most 2.5 points or 1 count away. This is explicitly a nearest normal rung, not an assertion that Kalshi labels its own main lines. A separately labelled closest-to-50%-market-price rung is only a proxy on dates without a sportsbook reference. Each normal candidate has a 25–75¢ ask and at least a 3 percentage-point model-minus-ask gap. The selector uses one player once, at most two legs per event, 8–15 legs, and product-of-ask indicative gross return 500–1000x. It may return no feasible combo.

For every slate, all prices and main-line references must be captured before a single decision time, 30 minutes before the earliest scheduled start. The historical availability replay allows quotes up to 24 hours old; it does not assume they remained executable. The ready builder defaults to 15 minutes. DNP/missing outcomes do not remove candidates before selection; a known losing leg resolves the conjunction, otherwise missing/scalar outcomes remain unresolved. No target minutes, starters or final statistics enter the selector.

| Strategy | Slates scanned | Feasible combos | Wins / resolved | Hit rate | Equal-unit hypothetical ROI |
|---|---:|---:|---:|---:|---:|
| Normal main-reference rungs, 8–15 legs | 13 | 2 | 0 / 2 | 0.00% | -100.00% |
| Market-center proxy, 8–15 legs | 13 | 5 | 0 / 5 | 0.00% | -100.00% |
| 40 easy Yes alts, same ≥3pp edge rule | 13 | 0 | 0 / 0 | — | — |
| 40 easy Yes alts, edge rule relaxed | 13 | 3 | 0 / 3 | 0.00% | -100.00% |

Those are the same payout target and recorded quote universe. The unconstrained-edge 40-leg arm is a labelled padding comparison, not a proposed value strategy. Because feasible dates differ, this is not a balanced randomized head-to-head test; the per-date receipts show the overlap. The normal strategy has only 2 resolved trials after exact scheduled-fixture matching. Zero wins is entirely compatible with a rare fair 500–1000x event, so these results establish neither positive expected value nor statistical inferiority. The per-leg evidence is more informative:

| Normal-line probability source | Side observations | Mean p | Hit rate | Brier | Log loss |
|---|---:|---:|---:|---:|---:|
| Kalshi normalized paired asks | 1504 | 50.00% | 50.00% | 0.24279 | 0.67856 |
| Candidate, all normal sides | 1504 | 50.00% | 50.00% | 0.24858 | 0.69092 |
| Candidate, normal Over | 752 | 47.57% | 47.47% | 0.24858 | 0.69092 |
| Candidate, normal Under | 752 | 52.43% | 52.53% | 0.24858 | 0.69092 |
| Candidate, selected normal-combo legs | 16 | 61.72% | 37.50% | 0.28435 | 0.76891 |

Both sides of each normal contract are included, so pooled hit/mean probabilities of 50% are a mathematical consequence, not calibration proof. There are half as many distinct contracts as side observations. Candidate probabilities score worse than the paired-price benchmark on normal lines, and the selected apparent-edge legs are overconfident. Detailed probability buckets and sides are in [kalshi_calibration.csv](kalshi_calibration.csv). No validated main-line edge is established.

**Pricing limitation:** product of asks is not an executable combo price. Every simulated multiplier/ROI is labelled hypothetical; a 5% stake-surcharge sensitivity is included, not represented as the current exchange fee formula. Correlation within a game is not estimated from these few slates. Product model probabilities assume independence and are accompanied by broad joint probability bounds. No historical RFQ for a newly selected combo exists. The already-recorded Oct 31 40-leg D800 combo had an actual 0.0011 quoted price (~909x before fees), versus a 0.0004147 product of asks (~2412x). Its receipt/official grades show a loss, ROI −100%; that one observational result is not a matched counterfactual.

## Builder and reproducibility

[build_normal_combo.py](build_normal_combo.py) is a standalone stdlib CLI with no network, credentials or order-code imports. It accepts an explicit candidate schema, rejects unverified main lines, stale/started quotes and nonpositive model edge, enforces player/game constraints and returns either a paper combo or an explicit infeasibility result. It uses a bounded deterministic beam search, not an exact optimizer. Production-mode inputs require `calibration_status=validated`; the current candidate is deliberately research-only.

```bash
python3 research/codex_fix_newplayers_2026-11-02/build_normal_combo.py candidates.json --output combo.json

# Reproduce the archived Nov 2 preview, allowing research-only probabilities:
python3 research/codex_fix_newplayers_2026-11-02/build_normal_combo.py \
  research/codex_fix_newplayers_2026-11-02/today_normal_candidates.json \
  --as-of '2026-11-02T22:33:46.004929+00:00' --max-age-minutes 60 --research-only \
  --output research/codex_fix_newplayers_2026-11-02/today_normal_combo_reproduced.json
```

The captured Nov 2 example returns 8 legs and an indicative 989.3x product multiplier. It is an archived paper preview, not a current actionable quote. [today_normal_combo.json](today_normal_combo.json) contains every leg, model p, exact side and Kalshi ask. The default current-time invocation must not be used to revive this archived quote.

```bash
python3 research/codex_fix_newplayers_2026-11-02/backtest.py
python3 research/codex_fix_newplayers_2026-11-02/kalshi_backtest.py
python3 research/codex_fix_newplayers_2026-11-02/write_report.py
python3 -m pytest -q tests/test_nba_hierarchical.py tests/test_conservative_review.py
```

Saved metrics/receipts are the exact reported run; reruns consult read-only local data and may see subsequently recorded grades. The code writes only this research directory. The test run passed 35 tests, covering own-season weighting, newcomer peers, no league fallback, attempt/accuracy separation, recent starts, date leakage, artifact cutoffs, integer push handling, stale/unvalidated candidate rejection, payout bounds, duplicate-player/event constraints and selection independence from outcomes.

## Promotion gate and preservation

The candidate is not wired into `today_slips` generation because the promotion condition failed. Required posted evidence is still missing: both paired score intervals must show improvement over enough independent dates, newcomer calibration must hold, and important market/venue cohorts must avoid material regression. The exact failures in [promotion.json](promotion.json) are:

- `fewer_than_30_independent_posted_prop_dates`
- `brier_improvement_not_established_on_posted_props`
- `logloss_improvement_not_established_on_posted_props`
- `new_player_posted_sample_too_short`
- `venue:Kalshi:material_logloss_regression`
- `market:player_assists:material_logloss_regression`
- `confirmed_rookie_calibration_ECE_above_5_points`
- `needs_fresh_forward_confirmation_before_serving`

Further work should collect a prospective unchanged-policy record at real normal-line asks, validate the rookie/role priors and separately calibrate the selected edge region. The existing evidence does not authorize promotion of either the NBA policy or the 500–1000x combo strategy.

Protected hashes are recorded in [protected_before.json](protected_before.json) and [protected_verification.json](protected_verification.json). No task command writes `data/real_bets` or `data/lists`. All real-bet files and primary frozen JSON lists match their initial hashes. With the existing services continuing, 19 rendered list artifacts changed during the run; those observed changes are recorded and were neither restored nor included in this commit. All 22 checked serving artifacts match. Existing unrelated workspace/index changes, including any independent audit artifacts, are excluded from this local commit. The original app/recorder PIDs and start times are recorded; port 8787 and the recorder were not restarted. No real bets or pushes were made.
