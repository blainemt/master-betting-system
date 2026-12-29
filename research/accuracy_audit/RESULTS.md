# Accuracy audit results

No change shipped. Results are retrospective and cached-only. Raw probabilities and the Model % label remain unchanged.

## Frozen production evidence

Raw pick rows: 44870; results: {'loss': 262, 'win': 404, 'unresolved': 44204}. After exact-contract earliest-capture deduplication: 6097; binary model-scored: 599; verified pregame: 0.
List grades: 0; list-row void records: 237. Ticket result counts: [{'result': None, 'n': 103}].

Pick-level start_utc is missing on legacy grades. Event-table starts recover timing: the scored legacy captures are post-start and cannot validate pregame probability calibration.

| Cohort | N | Brier | Log-loss | ECE |
|---|---:|---:|---:|---:|
| league:nba | 230 | 0.2246928159616688 | 0.6414841437220379 | 0.07075872153395486 |
| league:nhl | 369 | 0.22990706345037035 | 0.6519485759484552 | 0.04085696722729203 |
| league,market:nba|PROP:player_assists | 60 | 0.2088438886339386 | 0.6091194034334908 | 0.12745827228756246 |
| league,market:nba|PROP:player_points | 60 | 0.22091983317598618 | 0.6343600301601843 | 0.10719479458330948 |
| league,market:nba|PROP:player_rebounds | 60 | 0.23380911534119667 | 0.6605114411065628 | 0.09253255534047435 |
| league,market:nba|PROP:player_threes | 50 | 0.23729954884233062 | 0.6660380114810891 | 0.06250047912992789 |
| league,market:nhl|PROP:player_shots_on_goal | 369 | 0.22990706345037035 | 0.6519485759484552 | 0.04085696722729203 |
| league,model_version:nba|nan | 230 | 0.2246928159616688 | 0.6414841437220379 | 0.07075872153395486 |
| league,model_version:nhl|nan | 369 | 0.22990706345037035 | 0.6519485759484552 | 0.04085696722729203 |

Timing after event-table join: {'start_known_n': 599, 'captured_after_start_n': 599, 'shown_range': ['2026-10-21T06:11:05.452024+00:00', '2026-10-21T06:11:05.452024+00:00'], 'start_range': ['2026-10-20T19:00:00+00:00', '2026-10-21T02:45:00+00:00']}. Frozen-pick reliability tables with bucket N are in results.json under frozen.groups; model/blended/market scores are under probability_fields. Post-start captures prevent a valid pregame promotion experiment.

## Chronological research experiments

Only primary scored-cache dates enter this audit. Earlier primary dates fit calibrators, middle dates select one candidate, and latest dates evaluate it. Cached recipe selection occurred in the earlier secondary block. Every market has its own split; rows sharing a date remain together. Inputs retain cached pregame/as-of guards. C1 is a research baseline, not the current served Model %. Candidate test tables are diagnostic; only the validation-selected candidate is eligible for consideration.

| Sport / market | Test N | Baseline Brier | Selected Brier | Baseline log-loss | Selected log-loss | Baseline ECE | Selected ECE | Selected candidate | Metric gate |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| nba|assists | 1444 | 0.258609 | 0.242623 | 0.732850 | 0.678543 | 0.082482 | 0.026997 | market_blend_0.75 | True |
| nba|points | 3245 | 0.256609 | 0.236303 | 0.742549 | 0.665035 | 0.089534 | 0.013549 | market_blend_0.75 | False |
| nba|rebounds | 2143 | 0.248957 | 0.235669 | 0.702540 | 0.663841 | 0.059684 | 0.011804 | market_blend_0.75 | False |
| nba|threes | 1307 | 0.245434 | 0.234385 | 0.690357 | 0.661205 | 0.060974 | 0.018447 | market_blend_0.75 | False |
| nfl|receiving_yards | 1516 | 0.253096 | 0.246524 | 0.700521 | 0.686161 | 0.083171 | 0.043871 | recency_beta | False |
| nfl|receptions | 620 | 0.244150 | 0.239354 | 0.686932 | 0.671603 | 0.054019 | 0.040995 | market_blend_0.75 | False |
| nfl|rushing_yards | 777 | 0.262357 | 0.248593 | 0.727761 | 0.690265 | 0.093924 | 0.025937 | market_blend_0.75 | False |
| nhl|points | 2371 | 0.227417 | 0.230281 | 0.646421 | 0.654413 | 0.020830 | 0.047739 | recency_beta | False |
| nhl|sog | 2023 | 0.250432 | 0.246731 | 0.695271 | 0.686646 | 0.051036 | 0.017162 | lagged_opponent_context | False |

Even a metric-gate pass is not a shipping decision: served-model equivalence is missing. Full train/validation/test dates, all candidate metrics, market no-vig comparisons and reliability buckets are in results.json.

## Ranked descriptive error concentrations

Market totals ranked by bucket squared-bias cost (N times within-decile squared mean bias). Log-loss cost is N times Bernoulli KL between realized bucket rate and mean prediction. These are optimistic bucket-constant oracle diagnostics; within-bucket variation prevents interpreting them as exact attainable score reductions. Slices overlap; do not add their costs.

| Market | N | Brier | Log-loss | Squared-bias cost | KL cost |
|---|---:|---:|---:|---:|---:|
| nba|points | 3245 | 0.256609 | 0.742549 | 49.816114 | 172.623003 |
| nba|assists | 1444 | 0.258609 | 0.732850 | 22.441092 | 69.203383 |
| nba|rebounds | 2143 | 0.248957 | 0.702540 | 17.924349 | 56.821499 |
| nfl|rushing_yards | 777 | 0.262357 | 0.727761 | 17.860949 | 43.477704 |
| nfl|receiving_yards | 1516 | 0.253096 | 0.700521 | 15.405762 | 33.651029 |
| nba|threes | 1307 | 0.245434 | 0.690357 | 10.627552 | 29.316983 |
| nhl|sog | 2023 | 0.250432 | 0.695271 | 9.111826 | 20.307521 |
| nfl|receptions | 620 | 0.244150 | 0.686932 | 4.081185 | 11.309006 |
| nhl|points | 2371 | 0.227417 | 0.646421 | 1.456183 | 3.885684 |

Market ranking by log-loss bucket KL cost: nba|points, nba|assists, nba|rebounds, nfl|rushing_yards, nfl|receiving_yards, nba|threes, nhl|sog, nfl|receptions, nhl|points.

Largest non-total slices (diagnostic associations, not independent causes):

| Market / slice | N | Squared-bias cost | KL cost |
|---|---:|---:|---:|
| nba|points / low_strike:above_1.5 | 3245 | 49.816114 | 172.623003 |
| nba|points / missed_previous:0.0 | 3072 | 49.753803 | 171.589039 |
| nba|points / stale_player_prior:under_14_or_missing | 3212 | 49.157250 | 171.176535 |
| nba|points / model_favored_side | 3245 | 48.633164 | 170.274666 |
| nba|points / month:2026-03 | 2266 | 41.151194 | 145.725284 |
| nba|points / prior_strength_gap:[10.0, inf) | 2237 | 33.908006 | 111.063065 |
| nba|points / signed_depth:[1.0, inf) | 338 | 30.527042 | 128.048866 |
| nba|points / line_kind:modal_book_line | 1244 | 30.121713 | 92.457711 |
| nba|points / role_change:smaller_or_missing | 2576 | 27.903924 | 90.107101 |
| nba|points / line_kind:nonmodal_book_line | 2001 | 25.593702 | 93.091340 |
| nba|points / role_change:absolute_change_at_least_3_exposure_units | 669 | 25.246438 | 89.953255 |
| nba|assists / stale_player_prior:under_14_or_missing | 1436 | 22.516456 | 69.360818 |
| nba|assists / missed_previous:0.0 | 1369 | 21.639534 | 66.889242 |
| nba|assists / low_strike:above_1.5 | 1300 | 21.476937 | 67.274240 |
| nba|assists / model_favored_side | 1444 | 21.173398 | 66.489660 |
| nba|assists / month:2026-03 | 1007 | 18.637394 | 57.091259 |
| nba|rebounds / low_strike:above_1.5 | 2105 | 18.160485 | 57.081394 |
| nfl|rushing_yards / low_strike:above_1.5 | 758 | 17.633848 | 42.951343 |
| nba|rebounds / model_favored_side | 2143 | 17.405919 | 55.769104 |
| nba|rebounds / stale_player_prior:under_14_or_missing | 2123 | 16.985238 | 54.609712 |

## Existing cached backtests (separate evidence)

These saved aggregate results were read from models/backtest files, not refit or promoted. They cover different probabilities and often pseudo lines or conditional-on-playing targets; they are not additional independent validation of the cache experiment.

| Saved model | Target | N | Brier | Log-loss | Baseline Brier | Baseline log-loss |
|---|---|---:|---:|---:|---:|---:|
| nba_points | Over floor(last-10 mean)+0.5 (pseudo line) | 15722 | 0.2487 | 0.6909 | 0.2498 | 0.6934 |
| nba_rebounds | Over floor(last-10 mean)+0.5 (pseudo line) | 15722 | 0.2424 | 0.6781 | 0.2462 | 0.6865 |
| nba_assists | Over floor(last-10 mean)+0.5 (pseudo line) | 15722 | 0.2387 | 0.6702 | 0.2438 | 0.6832 |
| nba_threes | Over floor(last-10 mean)+0.5 (pseudo line) | 15722 | 0.2146 | 0.6181 | 0.2149 | 0.614 |
| nfl_wr6 | ≥6 targets, conditional on playing | 5109 | 0.1438 | 0.4407 | 0.1514 | 0.4698 |
| nfl_wr_rec | Over floor(last-8 mean)+0.5 (pseudo line) | 7375 | 0.2331 | 0.6583 | 0.2358 | 0.6656 |
| nfl_wr_yds | Over round(last-8 mean)+0.5 (pseudo line) | 7375 | 0.2391 | 0.6712 | 0.237 | 0.6669 |
| nfl_qb_yds | Over round(last-8 mean)+0.5 (pseudo line) | 1696 | 0.241 | 0.6745 | 0.2503 | 0.6938 |
| nhl_sog_1_5 | Over 1.5 | 52521 | 0.2151 | 0.62 | 0.222 | 0.6353 |
| nhl_sog_2_5 | Over 2.5 | 52521 | 0.1496 | 0.4647 | 0.1534 | 0.4762 |
| nhl_sog_3_5 | Over 3.5 | 52521 | 0.0822 | 0.2856 | 0.0842 | 0.2944 |

## Failed and blocked fixes

- nba|assists: failed metric gate: beta, recency_beta, isotonic, market_blend_0.25, market_blend_0.5, cached_nb, cached_poisson, opportunity_gamma_mixture, lagged_opponent_context; diagnostic passes (not promoted): market_blend_0.75.
- nba|points: failed metric gate: beta, recency_beta, isotonic, market_blend_0.25, market_blend_0.5, market_blend_0.75, cached_nb, cached_poisson, opportunity_gamma_mixture, lagged_opponent_context; diagnostic passes (not promoted): none.
- nba|rebounds: failed metric gate: beta, recency_beta, isotonic, market_blend_0.25, market_blend_0.5, market_blend_0.75, cached_nb, cached_poisson, opportunity_gamma_mixture, lagged_opponent_context; diagnostic passes (not promoted): none.
- nba|threes: failed metric gate: beta, recency_beta, isotonic, market_blend_0.25, market_blend_0.5, market_blend_0.75, cached_nb, cached_poisson, opportunity_gamma_mixture, zero_inflated_poisson, lagged_opponent_context; diagnostic passes (not promoted): none.
- nfl|receiving_yards: failed metric gate: beta, recency_beta, isotonic, market_blend_0.25, market_blend_0.5, market_blend_0.75, cached_nb, cached_poisson, lagged_opponent_context; diagnostic passes (not promoted): none.
- nfl|receptions: failed metric gate: beta, recency_beta, isotonic, market_blend_0.25, market_blend_0.5, market_blend_0.75, cached_nb, cached_poisson, lagged_opponent_context; diagnostic passes (not promoted): none.
- nfl|rushing_yards: failed metric gate: beta, recency_beta, isotonic, market_blend_0.25, market_blend_0.5, market_blend_0.75, cached_nb, cached_poisson, lagged_opponent_context; diagnostic passes (not promoted): none.
- nhl|points: failed metric gate: beta, recency_beta, isotonic, market_blend_0.25, market_blend_0.5, market_blend_0.75, cached_nb, cached_poisson, lagged_opponent_context; diagnostic passes (not promoted): zero_inflated_poisson.
- nhl|sog: failed metric gate: beta, recency_beta, isotonic, market_blend_0.25, market_blend_0.5, cached_nb, cached_poisson, zero_inflated_poisson, lagged_opponent_context; diagnostic passes (not promoted): market_blend_0.75.

Minutes/opportunity gamma mixtures fit pooled exposure variance on unique earlier training player-games; they do not model individual minute ceilings or role mixtures. Cached NB/Poisson and a fitted zero-inflated count candidate were tested where applicable. Recency-weighted beta is probability calibration, not a refitted player prior. Lagged opponent-context correction does not establish a true pace adjustment. A full recency-weighted player-prior refit and explicit possession-pace correction remain untested without rebuilding validated point-in-time panels.

## Known weak spots and missing coverage

NBA alt spreads, PRA, NFL TDs and other NFL markets outside the cached yardage/reception panels have no comparable scored panel here. They cannot inherit successful prop calibrations. NBA points/rebounds/assists/threes, NHL points/SOG and NFL receiving/rushing yards/receptions are reported individually above. Nonmodal book lines are not guaranteed deep alt lines; signed depth is measured relative to the cached projected mean, not a reconstructed main line.

The user-supplied hung-line examples are not independently reproduced as exact matched cohorts. Test-slice reliability tables expose high-probability bins without claiming those exact figures. The existing tail-calibration builder was reviewed as code rather than rerun because it writes shared production artifacts.

Cached Kalshi ladder snapshots: 24844, capture range ['2026-10-21T19:06:30.073636+00:00', '2026-10-22T00:13:48.787820+00:00']. Frozen matched settled Kalshi rows: 0. Full paired scores are in results.json. A current ladder price alone cannot answer whether low-strike Model % or Kalshi is better calibrated; an aligned historical settled cohort is required. Ask prices include spread and are not no-vig.

Minutes/role: report pregame role-change, prior absence and stale-prior slices. Rookies with no prior history are filtered out by cache construction/as-of guards, so this is not a validated rookie cohort. Early-season month slices are present but may have no final-test overlap. Injury multiplier: current engine.tail_runtime.adjust returns prob = play_prob × p_if_plays. Resolved-only scoring excludes voids/DNPs, making that unconditional win probability a different estimand from P(win | plays). The audit does not silently relabel either. Missing graded injury histories prevent an outcome-based multiplier assessment.

Blowout/garbage time: prior strength-gap slices are associations only; no possession-level garbage-time labels were available. Same-game parlays: multiplying marginal probabilities does not establish joint calibration. Ticket settlement coverage above limits any measured correlation claim. No parlay fix shipped.

The separate pm.db historical alt tables have 0 markets and 0 prices. Historical NBA/NHL tables classified as props contain these ticker families: [{'prefix': 'KXNBAGAMEHIGHSCORE', 'n': 9}, {'prefix': 'KXNBASERIESGAMES', 'n': 45}, {'prefix': 'KXNHLGOAL', 'n': 46483}, {'prefix': 'KXNHLPLAYOFFGOALS', 'n': 40}, {'prefix': 'KXNHLPSEASONGOALS', 'n': 17}]. These include series lengths, game high scorers and goals rather than an aligned NBA rebound/threes low-strike cohort. They cannot settle the requested low-strike calibration comparison.

## Current production calibration path

Current fitted artifact coverage: {'nba|player_points': {'book_strike': True, 'market_blend': True}, 'nba|player_rebounds': {'book_strike': True, 'market_blend': True}, 'nba|player_assists': {'book_strike': True, 'market_blend': True}, 'nba|player_threes': {'book_strike': True, 'market_blend': True}, 'nhl|player_shots_on_goal': {'book_strike': False, 'market_blend': True}}. There is no fitted NFL map and no fitted NHL-points map in this artifact. NHL points and NFL remain raw under this artifact. A cross-market proxy would require a league book-strike map; the current NHL artifact has only a market-blend map. NBA alt spreads bypass the player-prop tail adjustment.

top_lists.py and alt50.py call engine.tail_runtime.adjust. It applies an exact-market blend when available, a book-strike beta map otherwise, a cross-market closest-to-half proxy when the market has no fitted map, and a play-probability multiplier. A measured Kalshi far-over shift can replace the over-side book map. Unknown play probability falls back to conditional p_if_plays in top_lists.py. These code paths require separate frozen-forecast cohorts; cached C1 cannot validate them. engine.tailcal.run accepts actual-strike changes using log-loss alone and refits accepted maps using all act rows, including the examined season; that earlier promotion rule does not meet this task’s stricter untouched-test Brier/reliability requirement. No existing artifact was altered.

## Per-sport readiness

- NBA: research-test N=8139, C1 Brier=0.253154, log-loss=0.721912; matched market Brier=0.236607, log-loss=0.665752. Not ready for a new production promotion: served-path equivalence and independent frozen pregame validation are missing.
- NFL: research-test N=2913, C1 Brier=0.253662, log-loss=0.704895; matched market Brier=0.247966, log-loss=0.688995. Not ready for a new production promotion: served-path equivalence and independent frozen pregame validation are missing.
- NHL: research-test N=4394, C1 Brier=0.238013, log-loss=0.668912; matched market Brier=0.233623, log-loss=0.659020. Not ready for a new production promotion: served-path equivalence and independent frozen pregame validation are missing.

## Reproduce

`OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -m models.accuracy.audit`

`OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -m pytest -q models/accuracy/test_audit.py tests/test_tail_runtime.py tests/test_pick_tracking.py`

Source caches and shared calibration artifacts are read-only. Live recorder tables can grow between runs; panel hashes and preregistration hash are recorded in results.json. Validation output is recorded separately in validation.json.

## Limitations

- C1 cached projections are research forecasts, not historical served Model %. Primary-only split avoids reusing secondary recipe-selection rows; prior research already exposed these outcomes.
- Scored panels originate from odds_hist paired cached contracts and played-only outcome joins; missing DNP/scratch rows cause survivor bias.
- Pick-level timestamps are missing on legacy grades; joined event starts identify post-start captures. Those retrospective grades cannot establish pregame forecast skill.
- Bucket costs are descriptive oracle calibration diagnostics, overlap across slices, and cannot be summed as independent causal error sources.
- No possession pace, pregame injury-status history aligned to frozen graded rows, complete rookies/no-history cohort, or joint settled parlay cohort is available in these panels.
- Opponent opportunity and strength are lagged context proxies; they do not identify causal pace or garbage-time effects.
- Closing odds are captured proxies rather than guaranteed official closing markets. NFL closing-context features can postdate prop snapshots.
- No production changes: cache C1 differs from current served probabilities, and this retrospective audit cannot establish production-equivalent uplift.

## A2: served-path calibration

No production change shipped. Model % remains unchanged. The live raw adapter reads daily P0 distributions, whereas C1 is a different projection_v4 research model. Missing NFL/NHL-points tail maps therefore do not establish C1 equivalence. Exact historical daily replay is unavailable on this cohort. Exact-strike retained current-family OOF replay is shown separately; it lacks historical signal/vacated corrections and quantile export details. Older-family arrays are rejected for empirical NBA points/rebounds.

Current incumbent maps were fit using the evaluation season. Their test scores below are retrospective incumbent comparisons, not proof the existing map holds up out-of-sample. No promotion can use these cohorts without resolving daily-input provenance and incumbent contamination.

| Market | Eligible C1 N | Exact daily N | OOF replay N | Served-family replay = C1 fraction | Counterfactual adjust(C1) = C1 fraction |
|---|---:|---:|---:|---:|---:|
| nba / assists | 8701 | 0 | 2653 | 0.0 | 0.0 |
| nba / points | 16776 | 0 | 0 | missing | 0.0 |
| nba / rebounds | 10905 | 0 | 0 | missing | 0.0 |
| nba / threes | 7372 | 0 | 3244 | 0.0 | 0.0 |
| nfl / receiving_yards | 7824 | 0 | 277 | 0.0 | 1.0 |
| nfl / receptions | 2976 | 0 | 1204 | 0.0 | 1.0 |
| nfl / rushing_yards | 3784 | 0 | 116 | 0.0 | 1.0 |
| nhl / points | 3807 | 0 | 1566 | 0.0 | 1.0 |
| nhl / sog | 3433 | 0 | 1525 | 0.0 | 0.0 |

Raw-family differences arise before tail adjustment. NBA and NHL SOG additionally use current market-blend maps on matched strikes. Counterfactual identity in raw NFL/NHL points means only that adjust leaves C1 unchanged when given C1; it does not mean the live adapter emits C1. All scoring targets are over-side p_if_plays, before the play multiplier, excluding pushes.

### Exact-strike current-family replay test scores

| Market | N | Selected | Baseline Brier | After Brier | Baseline LL | After LL | Baseline ECE | After ECE | LL gain CI | Metric pass |
|---|---:|---|---:|---:|---:|---:|---:|---:|---|---|
| nba / assists | 493 | market_blend_0.75 | 0.239224 | 0.240356 | 0.671413 | 0.673668 | 0.041843 | 0.044464 | [-0.00604761436191068, 0.0017583514128440654] | False |
| nba / points | | missing exact current-family raw historical inputs | | | | | | | | |
| nba / rebounds | | missing exact current-family raw historical inputs | | | | | | | | |
| nba / threes | 642 | served | 0.236958 | 0.236958 | 0.666293 | 0.666293 | 0.033818 | 0.033818 | [0.0, 0.0] | False |
| nfl / receiving_yards | | minimum N/class guard failed | | | | | | | | |
| nfl / receptions | 265 | market_blend_0.75 | 0.240318 | 0.243126 | 0.675037 | 0.679209 | 0.090161 | 0.057521 | [-0.014338815588757336, 0.005340102182482135] | False |
| nfl / rushing_yards | | minimum N/class guard failed | | | | | | | | |
| nhl / points | 318 | beta | 0.244556 | 0.242807 | 0.682771 | 0.679082 | 0.074835 | 0.019369 | [-0.007798887019418739, 0.014628552173324795] | False |
| nhl / sog | 300 | beta | 0.244675 | 0.245819 | 0.682496 | 0.684930 | 0.028719 | 0.063683 | [-0.0055728867998891315, 0.0007052801060900538] | False |

### Test reliability

bucket is the equal-width probability decile index; pred and hit are means within that forecast’s bucket. Rebinning can change N. Counterfactual tables cover markets whose current-family replay is missing; they are explicitly diagnostic.

| Evidence | Market | Forecast | Bucket | N | Pred | Hit |
|---|---|---|---:|---:|---:|---:|
| current-family OOF | nba / assists | served baseline | 2 | 28 | 0.282477 | 0.321429 |
| current-family OOF | nba / assists | served baseline | 3 | 158 | 0.357117 | 0.379747 |
| current-family OOF | nba / assists | served baseline | 4 | 189 | 0.448450 | 0.370370 |
| current-family OOF | nba / assists | served baseline | 5 | 115 | 0.547983 | 0.539130 |
| current-family OOF | nba / assists | served baseline | 6 | 3 | 0.604200 | 0.666667 |
| current-family OOF | nba / assists | market_blend_0.75 | 2 | 10 | 0.294845 | 0.300000 |
| current-family OOF | nba / assists | market_blend_0.75 | 3 | 140 | 0.354396 | 0.371429 |
| current-family OOF | nba / assists | market_blend_0.75 | 4 | 202 | 0.445929 | 0.371287 |
| current-family OOF | nba / assists | market_blend_0.75 | 5 | 137 | 0.547385 | 0.518248 |
| current-family OOF | nba / assists | market_blend_0.75 | 6 | 4 | 0.603715 | 0.500000 |
| C1 counterfactual only | nba / points | served baseline | 2 | 651 | 0.279308 | 0.288786 |
| C1 counterfactual only | nba / points | served baseline | 3 | 455 | 0.322161 | 0.327473 |
| C1 counterfactual only | nba / points | served baseline | 4 | 1448 | 0.466156 | 0.465470 |
| C1 counterfactual only | nba / points | served baseline | 5 | 691 | 0.524034 | 0.535456 |
| C1 counterfactual only | nba / points | market_blend_0.5 | 2 | 465 | 0.287115 | 0.277419 |
| C1 counterfactual only | nba / points | market_blend_0.5 | 3 | 603 | 0.319285 | 0.316750 |
| C1 counterfactual only | nba / points | market_blend_0.5 | 4 | 1430 | 0.468100 | 0.458042 |
| C1 counterfactual only | nba / points | market_blend_0.5 | 5 | 747 | 0.522068 | 0.543507 |
| C1 counterfactual only | nba / rebounds | served baseline | 1 | 1 | 0.151253 | 0.000000 |
| C1 counterfactual only | nba / rebounds | served baseline | 2 | 269 | 0.277376 | 0.275093 |
| C1 counterfactual only | nba / rebounds | served baseline | 3 | 629 | 0.348402 | 0.352941 |
| C1 counterfactual only | nba / rebounds | served baseline | 4 | 725 | 0.448965 | 0.453793 |
| C1 counterfactual only | nba / rebounds | served baseline | 5 | 506 | 0.540684 | 0.551383 |
| C1 counterfactual only | nba / rebounds | served baseline | 6 | 13 | 0.615502 | 0.692308 |
| C1 counterfactual only | nba / rebounds | market_blend_0.75 | 2 | 181 | 0.288545 | 0.237569 |
| C1 counterfactual only | nba / rebounds | market_blend_0.75 | 3 | 656 | 0.348667 | 0.349085 |
| C1 counterfactual only | nba / rebounds | market_blend_0.75 | 4 | 782 | 0.448496 | 0.450128 |
| C1 counterfactual only | nba / rebounds | market_blend_0.75 | 5 | 520 | 0.536343 | 0.553846 |
| C1 counterfactual only | nba / rebounds | market_blend_0.75 | 6 | 4 | 0.621443 | 0.250000 |
| current-family OOF | nba / threes | served baseline | 2 | 51 | 0.282380 | 0.215686 |
| current-family OOF | nba / threes | served baseline | 3 | 218 | 0.351613 | 0.385321 |
| current-family OOF | nba / threes | served baseline | 4 | 149 | 0.448166 | 0.489933 |
| current-family OOF | nba / threes | served baseline | 5 | 184 | 0.553507 | 0.532609 |
| current-family OOF | nba / threes | served baseline | 6 | 40 | 0.627673 | 0.650000 |
| current-family OOF | nba / threes | served | 2 | 51 | 0.282380 | 0.215686 |
| current-family OOF | nba / threes | served | 3 | 218 | 0.351613 | 0.385321 |
| current-family OOF | nba / threes | served | 4 | 149 | 0.448166 | 0.489933 |
| current-family OOF | nba / threes | served | 5 | 184 | 0.553507 | 0.532609 |
| current-family OOF | nba / threes | served | 6 | 40 | 0.627673 | 0.650000 |
| C1 counterfactual only | nfl / receiving_yards | served baseline | 1 | 9 | 0.172275 | 0.111111 |
| C1 counterfactual only | nfl / receiving_yards | served baseline | 2 | 43 | 0.258883 | 0.325581 |
| C1 counterfactual only | nfl / receiving_yards | served baseline | 3 | 190 | 0.358917 | 0.426316 |
| C1 counterfactual only | nfl / receiving_yards | served baseline | 4 | 473 | 0.453653 | 0.422833 |
| C1 counterfactual only | nfl / receiving_yards | served baseline | 5 | 498 | 0.547523 | 0.433735 |
| C1 counterfactual only | nfl / receiving_yards | served baseline | 6 | 232 | 0.639644 | 0.560345 |
| C1 counterfactual only | nfl / receiving_yards | served baseline | 7 | 55 | 0.742017 | 0.454545 |
| C1 counterfactual only | nfl / receiving_yards | served baseline | 8 | 12 | 0.840305 | 0.500000 |
| C1 counterfactual only | nfl / receiving_yards | served baseline | 9 | 4 | 0.918279 | 1.000000 |
| C1 counterfactual only | nfl / receiving_yards | beta | 4 | 1187 | 0.471699 | 0.418703 |
| C1 counterfactual only | nfl / receiving_yards | beta | 5 | 319 | 0.519722 | 0.539185 |
| C1 counterfactual only | nfl / receiving_yards | beta | 6 | 10 | 0.637596 | 0.800000 |
| current-family OOF | nfl / receptions | served baseline | 0 | 1 | 0.084929 | 1.000000 |
| current-family OOF | nfl / receptions | served baseline | 1 | 4 | 0.144626 | 0.250000 |
| current-family OOF | nfl / receptions | served baseline | 2 | 18 | 0.254903 | 0.277778 |
| current-family OOF | nfl / receptions | served baseline | 3 | 60 | 0.361909 | 0.450000 |
| current-family OOF | nfl / receptions | served baseline | 4 | 108 | 0.451747 | 0.342593 |
| current-family OOF | nfl / receptions | served baseline | 5 | 53 | 0.538196 | 0.471698 |
| current-family OOF | nfl / receptions | served baseline | 6 | 18 | 0.649305 | 0.722222 |
| current-family OOF | nfl / receptions | served baseline | 7 | 3 | 0.744478 | 0.666667 |
| current-family OOF | nfl / receptions | market_blend_0.75 | 2 | 1 | 0.294150 | 0.000000 |
| current-family OOF | nfl / receptions | market_blend_0.75 | 3 | 44 | 0.374585 | 0.295455 |
| current-family OOF | nfl / receptions | market_blend_0.75 | 4 | 118 | 0.450055 | 0.398305 |
| current-family OOF | nfl / receptions | market_blend_0.75 | 5 | 92 | 0.544091 | 0.489130 |
| current-family OOF | nfl / receptions | market_blend_0.75 | 6 | 10 | 0.630437 | 0.600000 |
| C1 counterfactual only | nfl / rushing_yards | served baseline | 0 | 8 | 0.066627 | 0.250000 |
| C1 counterfactual only | nfl / rushing_yards | served baseline | 1 | 24 | 0.146136 | 0.625000 |
| C1 counterfactual only | nfl / rushing_yards | served baseline | 2 | 40 | 0.254163 | 0.500000 |
| C1 counterfactual only | nfl / rushing_yards | served baseline | 3 | 105 | 0.364174 | 0.428571 |
| C1 counterfactual only | nfl / rushing_yards | served baseline | 4 | 188 | 0.452853 | 0.462766 |
| C1 counterfactual only | nfl / rushing_yards | served baseline | 5 | 273 | 0.548915 | 0.611722 |
| C1 counterfactual only | nfl / rushing_yards | served baseline | 6 | 103 | 0.636630 | 0.543689 |
| C1 counterfactual only | nfl / rushing_yards | served baseline | 7 | 24 | 0.734386 | 0.208333 |
| C1 counterfactual only | nfl / rushing_yards | served baseline | 8 | 10 | 0.826933 | 0.700000 |
| C1 counterfactual only | nfl / rushing_yards | served baseline | 9 | 2 | 0.973221 | 0.500000 |
| C1 counterfactual only | nfl / rushing_yards | market_blend_0.75 | 1 | 1 | 0.147486 | 0.000000 |
| C1 counterfactual only | nfl / rushing_yards | market_blend_0.75 | 2 | 1 | 0.290917 | 1.000000 |
| C1 counterfactual only | nfl / rushing_yards | market_blend_0.75 | 3 | 44 | 0.364465 | 0.477273 |
| C1 counterfactual only | nfl / rushing_yards | market_blend_0.75 | 4 | 573 | 0.465400 | 0.523560 |
| C1 counterfactual only | nfl / rushing_yards | market_blend_0.75 | 5 | 152 | 0.521980 | 0.519737 |
| C1 counterfactual only | nfl / rushing_yards | market_blend_0.75 | 6 | 5 | 0.619606 | 0.600000 |
| C1 counterfactual only | nfl / rushing_yards | market_blend_0.75 | 7 | 1 | 0.795232 | 1.000000 |
| current-family OOF | nhl / points | served baseline | 2 | 21 | 0.272151 | 0.428571 |
| current-family OOF | nhl / points | served baseline | 3 | 68 | 0.351233 | 0.264706 |
| current-family OOF | nhl / points | served baseline | 4 | 91 | 0.451400 | 0.494505 |
| current-family OOF | nhl / points | served baseline | 5 | 85 | 0.551483 | 0.470588 |
| current-family OOF | nhl / points | served baseline | 6 | 48 | 0.629923 | 0.562500 |
| current-family OOF | nhl / points | served baseline | 7 | 5 | 0.718789 | 0.600000 |
| current-family OOF | nhl / points | beta | 2 | 30 | 0.270394 | 0.366667 |
| current-family OOF | nhl / points | beta | 3 | 79 | 0.351581 | 0.354430 |
| current-family OOF | nhl / points | beta | 4 | 104 | 0.447665 | 0.451923 |
| current-family OOF | nhl / points | beta | 5 | 90 | 0.546723 | 0.544444 |
| current-family OOF | nhl / points | beta | 6 | 15 | 0.626541 | 0.466667 |
| current-family OOF | nhl / sog | served baseline | 3 | 51 | 0.372124 | 0.372549 |
| current-family OOF | nhl / sog | served baseline | 4 | 147 | 0.451680 | 0.448980 |
| current-family OOF | nhl / sog | served baseline | 5 | 92 | 0.546347 | 0.467391 |
| current-family OOF | nhl / sog | served baseline | 6 | 10 | 0.606685 | 0.700000 |
| current-family OOF | nhl / sog | beta | 2 | 3 | 0.279801 | 0.666667 |
| current-family OOF | nhl / sog | beta | 3 | 57 | 0.358944 | 0.403509 |
| current-family OOF | nhl / sog | beta | 4 | 119 | 0.450561 | 0.411765 |
| current-family OOF | nhl / sog | beta | 5 | 95 | 0.544959 | 0.452632 |
| current-family OOF | nhl / sog | beta | 6 | 26 | 0.614761 | 0.692308 |

### Counterfactual C1 comparison (not served Model %)

| Market | N | Selected | Brier before / after | LL before / after | ECE before / after |
|---|---:|---|---|---|---|
| nba / assists | 1444 | market_blend_0.75 | 0.242917 / 0.241810 | 0.679511 / 0.676712 | 0.019238 / 0.016142 |
| nba / points | 3245 | market_blend_0.5 | 0.235740 / 0.235662 | 0.663808 / 0.663630 | 0.005385 / 0.011228 |
| nba / rebounds | 2143 | market_blend_0.75 | 0.235024 / 0.234991 | 0.662441 / 0.662412 | 0.006315 / 0.009970 |
| nba / threes | 1307 | market_blend_0.75 | 0.233597 / 0.233664 | 0.659482 / 0.659645 | 0.014923 / 0.022382 |
| nfl / receiving_yards | 1516 | beta | 0.253096 / 0.246385 | 0.700521 / 0.685874 | 0.083171 / 0.046662 |
| nfl / receptions | 620 | market_blend_0.75 | 0.244150 / 0.239193 | 0.686932 / 0.671287 | 0.054019 / 0.032370 |
| nfl / rushing_yards | 777 | market_blend_0.75 | 0.262357 / 0.250755 | 0.727761 / 0.694581 | 0.093924 / 0.051209 |
| nhl / points | 2371 | market_blend_0.25 | 0.227417 / 0.227363 | 0.646421 / 0.646214 | 0.020830 / 0.036602 |
| nhl / sog | 2023 | served | 0.244748 / 0.244748 | 0.682539 / 0.682539 | 0.019098 / 0.019098 |

### Selection, failures and incumbent refits

- nba / assists: Retained chosen-family OOF exact-strike replay; historical daily signal/vacated adjustments and export quantization not retained. Not exact served-input proof. Validation chose market_blend_0.75; failed test gates: brier, log_loss, ece, bootstrap. Promotion blocked by provenance/contamination.
  Train-only incumbent refit market_blend: test N=493, Brier=0.239786, LL=0.672497, ECE=0.061332.
  Train-only incumbent refit book_strike_beta: test N=493, Brier=0.241160, LL=0.675310, ECE=0.072856.
- nba / points: Current empirical distribution has no saved per-fold probability arrays; older NB arrays rejected. missing exact current-family raw historical inputs.
- nba / rebounds: Current empirical distribution has no saved per-fold probability arrays; older NB arrays rejected. missing exact current-family raw historical inputs.
- nba / threes: Retained chosen-family OOF exact-strike replay; historical daily signal/vacated adjustments and export quantization not retained. Not exact served-input proof. Validation chose served; failed test gates: brier, log_loss, bootstrap. Promotion blocked by provenance/contamination.
  Train-only incumbent refit market_blend: test N=642, Brier=0.236946, LL=0.666221, ECE=0.039164.
  Train-only incumbent refit book_strike_beta: test N=642, Brier=0.236896, LL=0.666453, ECE=0.033020.
- nfl / receiving_yards: Retained chosen-family OOF exact-strike replay; historical daily signal/vacated adjustments and export quantization not retained. Not exact served-input proof. minimum N/class guard failed.
- nfl / receptions: Retained chosen-family OOF exact-strike replay; historical daily signal/vacated adjustments and export quantization not retained. Not exact served-input proof. Validation chose market_blend_0.75; failed test gates: brier, log_loss, bootstrap. Promotion blocked by provenance/contamination.
- nfl / rushing_yards: Retained chosen-family OOF exact-strike replay; historical daily signal/vacated adjustments and export quantization not retained. Not exact served-input proof. minimum N/class guard failed.
- nhl / points: Retained chosen-family OOF exact-strike replay; historical daily signal/vacated adjustments and export quantization not retained. Not exact served-input proof. Validation chose beta; failed test gates: bootstrap. Promotion blocked by provenance/contamination.
- nhl / sog: Retained chosen-family OOF exact-strike replay; historical daily signal/vacated adjustments and export quantization not retained. Not exact served-input proof. Validation chose beta; failed test gates: brier, log_loss, ece, bootstrap. Promotion blocked by provenance/contamination.

### Missing markets and updated per-sport readiness

- nfl / passing_yards: No comparable cached exact-contract scored panel; cached contract N=0.
- nfl / targets6: No comparable cached exact-contract scored panel; cached contract N=0.
- nba / alt_spreads: No comparable scored panel; NBA game fallback is retired by models.v2.runtime.RETIRED_GAME_LEAGUES and game_model.win_prob. Historical retired artifacts cannot stand in for current served Model %. Playerless game rows bypass tail adjustment.; cached contract N=not established.
- NBA: exact-strike current-family replay N=5897; selected metric passes=0. Not ready for promotion: historical daily input equivalence is missing; existing fitted maps include examined seasons where present. New frozen pregame evidence is required.
- NFL: exact-strike current-family replay N=1597; selected metric passes=0. Not ready for promotion: historical daily input equivalence is missing; existing fitted maps include examined seasons where present. New frozen pregame evidence is required.
- NHL: exact-strike current-family replay N=3091; selected metric passes=0. Not ready for promotion: historical daily input equivalence is missing; existing fitted maps include examined seasons where present. New frozen pregame evidence is required.

Full date splits, source hashes, every validation/test candidate score, reliability, bootstrap and refit diagnostics are in results_a2.json. Candidates retain train-only fits. No prior audit recomputation, Odds API calls, orders, commits or process changes.

Reproduce: `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -m models.accuracy.served_a2`. Tests: `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -m pytest -q tests/test_tail_runtime.py models/accuracy`.

Validation: 24 passed. Production artifact hash unchanged: True.
