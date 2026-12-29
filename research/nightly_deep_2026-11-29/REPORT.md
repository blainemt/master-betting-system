# Nightly deep pass — 2026-11-29 PT

No model or policy was promoted or rolled back. The strongest new warning is a worsening in the reconstructed NBA spread model; its production mapping remains ask-only, and this diagnostic cannot justify reverting that mapping. Other new warning slices below are exploratory, with multiple correlated quotes and no claim of independent certification.

## Grading

The November 28 paper candidates were frozen at 11:00:46 a.m. PT, before the alt-ladder mapping was committed at 1:54:27 p.m. PT. The paper directory had no November 28 `leg_grades` file. We used its existing public-market grading method in [grade_paper.py](grade_paper.py) to refresh exact ticker statuses, writing only in this research folder. At 1:02 a.m. PT on November 29, the public endpoint returned all 1,583 requested tickers: 1,144 winning, 1,424 losing, and 254 void candidate-side rows. The ticker-selected policy used in prior calibration work keeps the highest-model-p side per ticker after excluding nonbinary settlements: 1,440 unique ticker-side observations. Both sides were captured originally, so these are selected, correlated paper observations, not 2,568 independent bets. Exact statuses and settlement timestamps are in [paper_nov28_grades.json.gz](paper_nov28_grades.json.gz).

For each retained row, the table recomputes the current `data/engine/alt_ladder_v1.json` `leg_prob` mapping from its saved raw p and recorded same-side ask. This is a counterfactual mapping applied to saved paper forecasts, not proof that the mapped probabilities were issued on those tickets. A negative loss difference favors the mapping; clipping to [0.001, 0.999] is used for log loss. Intervals use 10,000 paired game-cluster bootstrap draws (seed 20261129); all games are on one date, so a date-cluster interval is not estimable. These rows were exposed during this audit and are not an independent pre-registered Nov 28 validation set. Scores are descriptive; repeated market-specific tests are unadjusted.

| Sport / market, paper | Legs / games | Mapping − ask Brier [95% game CI] | Mapping − ask log loss [95% game CI] |
|---|---:|---:|---:|
| nba / player_assists | 163 / 5 | +0.00150 [+0.00021, +0.00275] | +0.00396 [+0.00080, +0.00720] |
| nba / player_points | 201 / 5 | -0.00108 [-0.00317, +0.00126] | -0.00375 [-0.00893, +0.00264] |
| nba / player_points_rebounds_assists | 140 / 5 | +0.00020 [-0.00175, +0.00227] | +0.00004 [-0.00441, +0.00501] |
| nba / player_rebounds | 210 / 5 | -0.00080 [-0.00175, +0.00005] | -0.00164 [-0.00430, +0.00084] |
| nba / player_threes | 229 / 5 | +0.00015 [-0.00032, +0.00062] | +0.00061 [-0.00122, +0.00273] |
| nhl / player_points | 497 / 13 | -0.00165 [-0.00339, -0.00014] | -0.00496 [-0.00953, -0.00074] |

The NBA assists subset is worse than the ask on both scores with game-cluster intervals above zero, but it contains only five games and was identified after the fact; it is a monitoring flag, not an independently established segment failure.

The [bankroll ledger](../bankroll_scaling/LEDGER.md), [graded ticket records](../strategy_lab/real_legs_graded.json), and [refreshed NHL settlement receipts](../model_continuous/round_18/results_refreshed.json) supply a separate, ticket-associated cohort. These asks are recorded estimates, not separately verified leg fills. Deduplicate by exact ticker and side; use the refreshed settlement when present. This cohort overlaps paper legs and must not be added to them. NBA and NHL game-line mapping is exactly the ask, by configuration. CFB/CBB tickets are not represented in the alt-ladder `leg_prob` mapping and cannot be called that mapping's output. No qualifying NFL November 28 game legs were found in this ticket extract. Reported p may originate in a different runtime path, so these are current-rule replays, not authenticated issued mapping values.

| Sport / market, ticket-associated | Legs / games | Mapping − ask Brier [95% game CI] | Mapping − ask log loss [95% game CI] |
|---|---:|---:|---:|
| nba / GAME:KXNBASPREAD | 8 / 4 | +0.00000 [+0.00000, +0.00000] | +0.00000 [+0.00000, +0.00000] |
| nba / GAME:KXNBATEAMTOTAL | 5 / 3 | +0.00000 [+0.00000, +0.00000] | +0.00000 [+0.00000, +0.00000] |
| nba / GAME:KXNBATOTAL | 9 / 5 | +0.00000 [+0.00000, +0.00000] | +0.00000 [+0.00000, +0.00000] |
| nba / PROP:KXNBAREB | 1 / 1 | -0.00007 — | -0.00064 — |
| nhl / GAME:KXNHLSPREAD | 6 / 6 | +0.00000 [+0.00000, +0.00000] | +0.00000 [+0.00000, +0.00000] |
| nhl / PROP:player_points | 170 / 13 | -0.00178 [-0.00313, -0.00011] | -0.00661 [-0.01089, -0.00143] |

The public exchange results above are read-only settlement data; no live recorder database was opened. The saved historical game-line extract also contains recorder-observed quotes and final-score-derived labels. Its `date` is Pacific game date. The original November 28 scores were not independently preregistered by this pass before play. The earlier game-line preregistration was committed November 28 at 6:25 p.m. PT, after some games began, and its authors identify the replay as exposed; it cannot turn the full November 28 slate into an independent prospective holdout.

## Health/Rollbacks

The table uses the latest seven **observed game dates** and the preceding seven, where available; they need not be consecutive calendar days. `Mapping` applies today's configuration to the stored paper p, including dates before the November 28 promotion; `reconstructed` is a retrospective date-batched price-free game-line replay, not the live mapping; `college` uses the saved retrospective 2026–27 replay. All market baselines below are same-side recorded asks, not mids or fees. The college replay is YES-side quote data and stops on November 27. A separate [coverage check](college_coverage.json) found Nov 28 quotes for 11 CFB and 20 CBB games, but zero of those games match either saved replay forecasts or the Nov 28 v2 shadow freeze by game ID, so their settlements cannot extend this matched forecast series. Game-line data include the latest finalized games in the saved November 28 extraction, whose scheduled games had pending results at extraction. Paper input includes the new November 28 binary grades above; NFL paper grades end November 27. CIs are 3,000 percentile bootstrap draws over game dates; prior-vs-latest resamples nonoverlapping dates separately. Few dates, changing quote composition, and duplicate strikes make these exploratory. Detailed date lists, sample sizes, all CIs, input hashes, and difference tests are in [analysis_results.json](analysis_results.json).

| Scope | Latest n; dates | Latest model−ask Brier [95% date CI] | Latest model−ask LL [95% date CI] | Previous n; Brier / LL |
|---|---:|---:|---:|---:|
| college_replay / cbb / spread | 3,845; 2026-11-21–2026-11-27 | +0.01070 [+0.00445, +0.01701] | +0.02879 [+0.01162, +0.04496] | 3,553; +0.01398 / +0.03998 |
| college_replay / cbb / total | 5,416; 2026-11-21–2026-11-27 | +0.00513 [+0.00022, +0.00886] | +0.01482 [+0.00298, +0.02446] | 4,774; +0.00449 / +0.00860 |
| college_replay / cbb / winner | 592; 2026-11-21–2026-11-27 | +0.01670 [+0.00654, +0.02576] | +0.04406 [+0.01721, +0.06830] | 531; +0.00599 / +0.02863 |
| college_replay / cfb / spread | 2,268; 2026-11-18–2026-11-27 | +0.00769 [+0.00503, +0.02849] | +0.02308 [+0.01749, +0.06167] | 3,404; +0.01397 / +0.03326 |
| college_replay / cfb / total | 1,577; 2026-11-18–2026-11-27 | +0.00395 [-0.02317, +0.01113] | +0.01229 [-0.05952, +0.03063] | 2,261; +0.01610 / +0.03798 |
| college_replay / cfb / winner | 154; 2026-11-18–2026-11-27 | +0.01433 [+0.00791, +0.06497] | +0.03544 [+0.01206, +0.17160] | 229; +0.01350 / +0.02738 |
| paper / nba / prop | 10,145; 2026-11-21–2026-11-28 | -0.00024 [-0.00049, +0.00007] | -0.00074 [-0.00140, +0.00011] | 10,324; +0.00005 / +0.00001 |
| paper / nfl / game | 602; 2026-11-15–2026-11-27 | +0.00000 [+0.00000, +0.00000] | +0.00000 [+0.00000, +0.00000] | — |
| paper / nfl / prop | 2,605; 2026-11-15–2026-11-27 | +0.00000 [+0.00000, +0.00000] | +0.00000 [+0.00000, +0.00000] | — |
| paper / nhl / prop | 2,537; 2026-11-21–2026-11-28 | -0.00031 [-0.00112, +0.00045] | -0.00146 [-0.00366, +0.00094] | 2,295; -0.00025 / -0.00087 |
| reconstructed / nba / SPREAD | 3,164; 2026-11-21–2026-11-28 | +0.02509 [+0.01215, +0.03789] | +0.05765 [+0.02315, +0.08952] | 3,420; -0.00359 / -0.01007 |
| reconstructed / nba / TOTAL | 2,784; 2026-11-21–2026-11-28 | +0.01655 [-0.00681, +0.04231] | +0.04360 [-0.02485, +0.12159] | 3,016; +0.01242 / +0.03209 |
| reconstructed / nhl / SPREAD | 464; 2026-11-21–2026-11-28 | +0.00499 [-0.00140, +0.01133] | +0.01258 [-0.00392, +0.02964] | 392; +0.00275 / +0.00542 |
| reconstructed / nhl / TOTAL | 1,044; 2026-11-21–2026-11-28 | -0.00060 [-0.00354, +0.00492] | +0.00006 [-0.00676, +0.01379] | 882; +0.00218 / +0.00325 |

**Flags:** reconstructed NBA spreads are worse than their previous window by +0.02868 Brier [+0.00803, +0.05260] and +0.06772 log loss [+0.00950, +0.13145]; latest window also loses to the ask on both scores. CBB winner/spread/total and CFB winner/spread replay intervals are above zero vs ask for both losses; these are previously exposed retrospective forecast diagnostics. CFB totals and NHL game lines do not show a clear loss against ask in the latest interval. These per-cell findings are not adjusted for the many health checks.

The separately recomputed expanding-window paper blend fits on strictly earlier paper dates, with a five-date minimum, and predicts each subsequent date. It is historical walk-forward, but exposed and not an independently preregistered prospective test. Its latest NBA props are -0.00021 Brier and -0.00065 LL vs ask over 10,145 legs; NHL props -0.00027 and -0.00125 over 2,537. NFL props over its two eligible evaluation dates (576 legs) are +0.00337 Brier [+0.00044, +0.00482], +0.00897 LL [+0.00193, +0.01246]; flag this unstable fitted challenger, not the deployed ask-only NFL mapping. NFL game lines have 127 evaluation observations and equal the ask by construction. No NBA/NHL game-line paper folds are available. Full folds and weights are in [walkforward_results.json](walkforward_results.json).

For a narrower post-promotion check, [post_promotion_results.json](post_promotion_results.json) requires pre-start saved forecasts/quotes and start and actual settlement after commit `dbe84858f`. It has 943 NBA props / 5 games (mapping−ask Brier -0.00008 [-0.00102, +0.00095]; LL -0.00033 [-0.00253, +0.00227]) and 466 NHL props / 12 games (Brier -0.00183 [-0.00357, -0.00025]; LL -0.00526 [-0.00988, -0.00074]). Fifty-five candidate-side rows failed the timing criteria. The underlying paper forecast was frozen before promotion and the mapped outputs were recomputed later, not independently recorded after promotion. Neither cell shows significantly worse mapping-vs-ask scores, and this exposed sample does not establish a post-promotion degradation requiring rollback.

**Decision:** no rollback. The current legacy configuration history was checked; deleting `leg_prob` would reinstate an older blend and is not justified by evidence on an exposed raw-model replay. The independent calibration registry currently advertises zero operational certificates. No prospective qualifying evidence found in the checked game-line and college preregistrations establishes an eligible winner: the former is retrospective and its validation predates/overlaps preregistration, the latter expressly disclaims sealed custody. The recent continuous-research reports separately identify no qualifying post-freeze holdout games; its frozen folder was not opened or changed.

## Calibration refits/preregs

[CALIBRATION_PREREG.md](CALIBRATION_PREREG.md) and [frozen_refits.json](frozen_refits.json) were committed at 1:00:08 a.m. PT on November 29, before today's games. After discovering fresh November 28 paper settlements, [CALIBRATION_PREREG_V2.md](CALIBRATION_PREREG_V2.md) and [frozen_refits_v2.json](frozen_refits_v2.json) were separately committed before today's games. Each freezes the exact formula, input hashes, timing rules, paired losses, minimum support, and multiple-testing correction. V2 adds an extra correction across the two frozen sets. These fits are in-sample candidates, not promotions. The v2 fit uses 190 selected NBA ≥95% paper props across 40 games and 407 NFL 80–<90% props across 14 games; its intercept/slope are 0.055453/0.902558 and 0.091749/0.860159. NBA game spread/total model weights are 0.00/0.00; NHL spread/total weights 0.16/0.98, all fitted to the saved reconstructed rows through November 28. NBA weights equal the production ask-only rule. NHL weights are in-sample fits and have no prospective evidence of improvement. Input reconstruction provenance and unavailable forward model captures remain material limitations.

## Experiment

[EXPERIMENT_PREREG.md](EXPERIMENT_PREREG.md), committed 12:57:43 a.m. PT November 29, freezes the backlog's road-trip finale × early-tip interaction for NBA totals, with prior-date-only fitting, recorded pregame Kalshi quotes, game-cluster inference, and Holm correction. It specifies both directions and a forward promotion gate; it does not use basic rest alone. The preregistered historical test cannot validly run on the available game-line extract: [coverage audit](experiment_coverage.json) finds 231 quoted NBA total games, but 0 own-game schedule records and 0 next-game schedule records carry an update time preceding the selected quote. Updates are not proof of original receipt even if they precede a quote. The schedule extract ends Nov 28, and 216 have a next-game record in that extract. Therefore there are zero verified prequote own-and-next records in this source, no legitimate interaction test or corrected p-value, and no promotion. This does not prove no other archived schedule snapshot exists. Keep the rule as a forward prereg; collect independently timestamped next-schedule and venue data, as well as an exact-side model/ask pair, before scoring.

Verification: `verify.py` independently rechecked the frozen candidate hash, each binary settlement and timestamp, grading counts, unique-ticker count, and all analysis input hashes. All checks passed. Scripts ran with a single BLAS thread and `nice`; no bets, orders, spending, Firecrawl calls, daemon changes, live database writes, or pushes were made.

NIGHTLY_SUMMARY: promoted=none; rolled_back=none; flagged=NBA reconstructed spreads, NBA paper assists, NFL fitted prop blend, CBB and CFB replay cells; key_learning=NBA reconstructed spreads worsened versus the prior window by +0.02868 Brier [0.00803, 0.05260] and +0.06772 log loss [0.00950, 0.13145]; confidence=moderate
