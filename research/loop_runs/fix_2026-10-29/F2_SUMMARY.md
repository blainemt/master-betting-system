# F2 — completed-date calibration and selection audit

**No promotion. Current live Model %, leg eligibility, and combo builders remain unchanged.** No candidate establishes both required loss gains on its intended affected cohort with valid current-incumbent provenance. No PROMOTED changelog line or kill switch was added.

All test events have PT dates before 2026-10-29. October 29 misses supplied motivation only. The fixed protocol and implementation corrections are in F2_PREREG.md. Expanding earlier-date residual fits use minimum five earlier games, G/(G+20) shrinkage, ±.10 cap, and [.001,.999] probability bounds. All paired score intervals resample whole games for 4,000 draws (seed 102902). Positive gain favors the candidate. Intervals condition on the already-fitted chronological forecasts and omit refit uncertainty. Empty or one-game panels have no defensible CI. October dates were reused in earlier research; this is chronological replay, not fresh blind evidence.

## Prior measured dead ends and pivot

Searched NEGATIVE_RESULTS.md, iteration/CHANGELOG.md, and loop_runs/*/*_SUMMARY.md before testing all five requested ideas. W29 broad soft-price bands, W36 fitted blowout/minutes mixture, W44 same-game correlation/caps, and B6 Less correlation already failed. These were not retuned. F2 instead measured the actual C2 goal-book formula, fixed earlier-date residual corrections per leg type, and fixed selection diagnostics. Previous floor/calibration provenance limits remain binding.

## Affected-cohort score gates

| Cohort | Rows / games | Model → candidate | Hit | Brier gain [95% CI] | Log-loss gain [95% CI] |
|---|---:|---:|---:|---|---|
| no_goal | 46 / 4 | 71.86% → 72.87% | 76.09% | +0.000752 [-0.000999, +0.003036] | +0.001760 [-0.002418, +0.006420] |
| alt_game_lines | 986 / 32 | 79.34% → 78.67% | 81.95% | +0.001909 [-0.004062, +0.007243] | +0.008200 [-0.020447, +0.031742] |
| current_B1_floors_retrospective | 2256 / 14 | 42.16% → 40.84% | 39.72% | +0.000568 [-0.000414, +0.001542] | +0.001169 [-0.004513, +0.005787] |
| B1 soft85 affected | 150 / 14 | 89.10% → 88.12% | 90.67% | -0.000405 [-0.001765, +0.000798] | -0.001352 [-0.007914, +0.005019] |
| B1 numeric live90 affected | 8 / 8 | 93.68% → 90.87% | 87.50% | +0.004385 [-0.005499, +0.022142] | +0.026099 [-0.035074, +0.139454] |

Probability-only changes keep the same test contracts and therefore the same realized hit before/after: no-goal affected 35/46 (76.09%); alt-line affected 808/986 (81.95%); B1 soft85 affected 136/150 (90.67%). Selection effects are reported separately below.

The 4,045-row floor panel is the current B1 50/50 blend of B1_predictions.current_live and book, rather than the obsolete unblended baseline. Its fitted floor artifact may include evaluated dates; it is explicitly retrospective and cannot authorize promotion. The relevant soft85 cohort is 270 rows / 25 games; affected subset is 150 / 14. Numeric live90 is only the probability/ask gate (20 / 17), not certified historical injury, floor-eligibility, freshness, or spread/minutes admission.

## NHL anytime-goal NO

C2 Model is an arithmetic mean of Pinnacle/DraftKings two-way no-vig goal probabilities plus FanDuel one-way goal implied probability /1.07, complemented to NO. Calling the entire blend two-way no-vig is inaccurate. F2 reconstructs it with synchronized same-book pairs and latest pregame quotes. The original builder groups latest sides independently and used a morning quote window; this is a stricter as-of reconstruction, not a recovered original served forecast. No builder, placing script, or authenticated module was executed.

Graded history: 197 player-games / 18 games; Model 72.26%, realized 75.13%; hit minus Model +2.87pp, 95% game CI [-3.04pp, +8.76pp]. This does not support general downward shrinkage of no-goal Model %.

| Fixed cohort | Rows / games | Model | Realized hit | Hit − Model 95% game CI |
|---|---:|---:|---:|---|
| model85 | 1 / 1 | 88.49% | 100.00% | N/A |
| defense | 7 / 7 | 78.23% | 85.71% | [-21.60pp, +23.38pp] |
| low_toi | 49 / 17 | 76.62% | 83.67% | [-3.92pp, +16.26pp] |
| underdog | 85 / 18 | 73.55% | 77.65% | [-7.03pp, +13.99pp] |
| two_way_only | 0 / 0 | N/A | N/A | N/A |

Prior position and TOI use earlier-date ESPN/native NHL boxes, explicit native player IDs and cached full-name mapping; last-five TOI needs three earlier games. Unknown roles remain unknown. No target-game TOI or final team score was used as a predictor. Two synchronized requested two-way books are unavailable together in the graded cohort (n=0); most usable incumbent blends are one paired book plus FanDuel. Low-TOI and defense filters do not prove positive calibration residual. The defense subgroup has favorable loss gains for the global shrink model on only 7 rows, but the preregistered global correction fails; a newly chosen defense-only correction would be a post-outcome parameter choice and is not promoted. Model≥.85 has one game, so its apparent 100% hit rate cannot establish a robust eligibility rule.

## Alt spreads and alt totals

C1 fixed formulas are reconstructed from paired pregame sportsbook main-line proxies: NBA Normal SD 13 spread /17 total, NFL 13.5, NHL Poisson total and ML-matched Skellam spread. Positive-handicap spreads represent NO on the other team covering a large spread; totals use Under on an alternate total above the main. Pushes and integer NHL main totals are excluded. Quotes must precede start; anchors must be at or before the retained contract quote. Main-line proxy uses latest pairs per book, same-time strike nearest .5, then modal strike across books and median no-vig. These are distribution reconstructions, not certified served forecasts.

| Cohort | Rows / games | Model → candidate | Hit | Brier gain [95% CI] | Log-loss gain [95% CI] |
|---|---:|---:|---:|---|---|
| nba:alt_spread | 853 / 36 | 80.61% → 77.81% | 75.15% | -0.000917 [-0.005314, +0.003687] | +0.001797 [-0.015173, +0.020830] |
| nba:alt_total | 514 / 36 | 78.26% → 81.75% | 87.94% | +0.004766 [-0.003013, +0.010969] | +0.011854 [-0.030566, +0.039008] |
| nfl:alt_spread | 20 / 1 | 73.70% → 73.70% | 85.00% | +0.000000 N/A | +0.000000 N/A |
| nfl:alt_total | 7 / 1 | 74.99% → 74.99% | 85.71% | +0.000000 N/A | +0.000000 N/A |
| nhl:alt_spread | 36 / 18 | 83.53% → 82.04% | 69.44% | +0.006349 [+0.000201, +0.013057] | +0.013929 [-0.001008, +0.030075] |
| nhl:alt_total | 55 / 18 | 77.49% → 77.43% | 78.18% | -0.000238 [-0.000864, +0.000409] | -0.000756 [-0.002370, +0.000849] |

No alt type clears both score CIs. NHL spread improves Brier but its log-loss interval crosses zero. NFL has one final game and no earlier five-game fit. No cross-sport shrink factor was inferred from pooled results.

## Player floors and pregame risk

B1 soft85 reliability and risk strata (Model≥.85, ask .80–.97) are more relevant than arbitrary high rungs. No extra blowout or minutes threshold was selected from outcomes. Existing live 28-minute and 10.5-spread gates remain.

| Cohort | Rows / games | Model → candidate | Hit | Brier gain [95% CI] | Log-loss gain [95% CI] |
|---|---:|---:|---:|---|---|
| floor:soft85:spread8 | 71 / 6 | 89.36% → 88.84% | 90.14% | +0.000218 [-0.001307, +0.001783] | +0.003451 [-0.005274, +0.012718] |
| floor:soft85:emin28 | 81 / 24 | 89.10% → 88.71% | 86.42% | -0.000626 [-0.001697, +0.000555] | -0.003070 [-0.007780, +0.001888] |
| floor:soft85:emin30 | 114 / 25 | 88.93% → 88.54% | 88.60% | -0.000224 [-0.001335, +0.001142] | -0.001471 [-0.006058, +0.003903] |

| Soft cohort / type | Rows / games | Model | Hit | Hit − Model 95% game CI |
|---|---:|---:|---:|---|
| nba:floor_assists | 63 / 24 | 90.47% | 85.71% | [-11.68pp, +1.99pp] |
| nba:floor_points | 40 / 19 | 88.30% | 95.00% | [+0.10pp, +11.75pp] |
| nba:floor_rebounds | 133 / 25 | 89.45% | 90.98% | [-5.51pp, +7.04pp] |
| nba:floor_threes | 34 / 21 | 87.89% | 85.29% | [-12.31pp, +6.80pp] |

All-floor threshold strata, complementary strata, date-specific metrics, and fits are retained in F2_results.json. The fitted blowout mixture itself was already a measured dead end and was not repeated. Missing historical eligibility and role confirmations prevent a certified served floor-gate replay.

## Simulated Best 20 / selection hit rates

Top min(20, available) per PT date, Model-descending, one/player or one game-line family/event; baseline cap three/game. Fixed variants cap one/two per game, two/team, min85, defense, low prior TOI, earlier-date type residual below −3pp exclusion, or shrink ranking. This is a probability-ranked numerical diagnostic, not the production EV-ranked combo builder or a reproduction of full historical Best20 admission. Availability changes are explicit; a one-leg result is not relabeled a Best20.

| Panel / rule | Incumbent n / hit | Candidate n / hit | Hit gain 95% paired game CI |
|---|---:|---:|---|
| no_goal / shrink | 38 / 84.21% | 38 / 84.21% | [+0.00pp, +0.00pp] |
| no_goal / cap1 | 38 / 84.21% | 18 / 66.67% | [-31.87pp, -5.56pp] |
| no_goal / cap2 | 38 / 84.21% | 32 / 84.38% | [-4.44pp, +6.01pp] |
| no_goal / team2 | 38 / 84.21% | 38 / 84.21% | [+0.00pp, +0.00pp] |
| no_goal / min85 | 38 / 84.21% | 1 / 100.00% | [+5.13pp, +28.95pp] |
| no_goal / exclude_bad_type | 38 / 84.21% | 38 / 84.21% | [+0.00pp, +0.00pp] |
| no_goal / defense | 38 / 84.21% | 7 / 85.71% | [-33.75pp, +27.03pp] |
| no_goal / low_toi | 38 / 84.21% | 35 / 82.86% | [-15.28pp, +10.84pp] |
| alt_game_lines / shrink | 80 / 96.25% | 80 / 97.50% | [-0.18pp, +4.14pp] |
| alt_game_lines / cap1 | 80 / 96.25% | 55 / 92.73% | [-8.13pp, -0.50pp] |
| alt_game_lines / cap2 | 80 / 96.25% | 80 / 96.25% | [+0.00pp, +0.00pp] |
| alt_game_lines / team2 | 80 / 96.25% | 55 / 90.91% | [-11.12pp, -0.86pp] |
| alt_game_lines / min85 | 80 / 96.25% | 80 / 96.25% | [+0.00pp, +0.00pp] |
| alt_game_lines / exclude_bad_type | 80 / 96.25% | 70 / 95.71% | [-5.83pp, +4.61pp] |
| alt_game_lines / defense | 80 / 96.25% | 0 / N/A | N/A |
| alt_game_lines / low_toi | 80 / 96.25% | 0 / N/A | N/A |
| current_B1_floors_retrospective / shrink | 46 / 97.83% | 46 / 97.83% | [-0.48pp, +0.51pp] |
| current_B1_floors_retrospective / cap1 | 46 / 97.83% | 25 / 96.00% | [-5.75pp, +0.00pp] |
| current_B1_floors_retrospective / cap2 | 46 / 97.83% | 44 / 97.73% | [-0.77pp, +0.56pp] |
| current_B1_floors_retrospective / team2 | 46 / 97.83% | 0 / N/A | N/A |
| current_B1_floors_retrospective / min85 | 46 / 97.83% | 46 / 97.83% | [+0.00pp, +0.00pp] |
| current_B1_floors_retrospective / exclude_bad_type | 46 / 97.83% | 46 / 97.83% | [-6.00pp, +6.52pp] |
| current_B1_floors_retrospective / defense | 46 / 97.83% | 0 / N/A | N/A |
| current_B1_floors_retrospective / low_toi | 46 / 97.83% | 0 / N/A | N/A |

Selection intervals resample the union of games in both selected pools, preserving paired wins and denominators even for dropped games. Empty-bootstrap denominators are omitted. Sparse/one-game candidate cohorts cannot support a practical rule despite occasional favorable conditional intervals. No selection-only rule changes probabilities, so its hit-rate gain alone does not satisfy the mandatory both-loss gate. No goal/team restriction, cap, or per-type exclusion qualifies.

## Combo size, payout and joint calibration

Each size is formed before inspecting that slate’s outcomes. Products assume independence; products of shrunk marginals are also uncalibrated joints. **Joint-calibrated probability is unavailable**, because W44/B6 did not validate a joint model. We report products versus actual all-hit instead of calling them joint-calibrated. Assumed price is ask-product ×2.460746537486523, bounded below by .0005; fill>$1 is infeasible. This historical haircut is not an executable combo quote and excludes fees. Short-stack probability wins can coexist with infeasible price assumptions. Only feasible stacks enter prior-date size choice, with two earlier slates required.

| Panel / min Model / max 3 per game | Legs | Available slates / feasible | Product / shrunk product | Realized all-hit | Connected-slate 95% hit CI |
|---|---:|---:|---:|---:|---|
| no_goal / .75 | 2 | 2 / 0 | 65.75% / 66.57% | 0.00% | [0.00%, 0.00%] |
| no_goal / .75 | 3 | 2 / 0 | 52.46% / 53.44% | 0.00% | [0.00%, 0.00%] |
| no_goal / .75 | 4 | 2 / 0 | 41.64% / 42.68% | 0.00% | [0.00%, 0.00%] |
| no_goal / .75 | 5 | 2 / 1 | 32.72% / 33.76% | 0.00% | [0.00%, 0.00%] |
| no_goal / .75 | 10 | 1 / 1 | 9.15% / 10.40% | 0.00% | N/A |
| alt_game_lines / .85 | 2 | 4 / 0 | 94.63% / 88.44% | 100.00% | [100.00%, 100.00%] |
| alt_game_lines / .85 | 3 | 4 / 0 | 91.34% / 83.67% | 75.00% | [25.00%, 100.00%] |
| alt_game_lines / .85 | 4 | 4 / 0 | 87.87% / 80.20% | 50.00% | [0.00%, 100.00%] |
| alt_game_lines / .85 | 5 | 4 / 0 | 84.33% / 76.81% | 50.00% | [0.00%, 100.00%] |
| alt_game_lines / .85 | 10 | 4 / 0 | 67.39% / 62.33% | 50.00% | [0.00%, 100.00%] |
| alt_game_lines / .85 | 20 | 4 / 3 | 37.24% / 35.48% | 50.00% | [0.00%, 100.00%] |
| alt_game_lines / .75 | 2 | 4 / 0 | 94.63% / 88.44% | 100.00% | [100.00%, 100.00%] |
| alt_game_lines / .75 | 3 | 4 / 0 | 91.34% / 83.67% | 75.00% | [25.00%, 100.00%] |
| alt_game_lines / .75 | 4 | 4 / 0 | 87.87% / 80.20% | 50.00% | [0.00%, 100.00%] |
| alt_game_lines / .75 | 5 | 4 / 0 | 84.33% / 76.81% | 50.00% | [0.00%, 100.00%] |
| alt_game_lines / .75 | 10 | 4 / 0 | 67.39% / 62.33% | 50.00% | [0.00%, 100.00%] |
| alt_game_lines / .75 | 20 | 4 / 3 | 37.24% / 35.48% | 50.00% | [0.00%, 100.00%] |
| current_B1_floors_retrospective / .85 | 2 | 3 / 0 | 91.83% / 89.41% | 100.00% | [100.00%, 100.00%] |
| current_B1_floors_retrospective / .85 | 3 | 3 / 0 | 87.04% / 84.97% | 100.00% | [100.00%, 100.00%] |
| current_B1_floors_retrospective / .85 | 4 | 3 / 0 | 81.95% / 79.47% | 100.00% | [100.00%, 100.00%] |
| current_B1_floors_retrospective / .85 | 5 | 3 / 0 | 76.84% / 74.63% | 100.00% | [100.00%, 100.00%] |
| current_B1_floors_retrospective / .85 | 10 | 2 / 0 | 56.25% / 52.88% | 50.00% | [0.00%, 100.00%] |
| current_B1_floors_retrospective / .85 | 20 | 2 / 2 | 26.61% / 23.88% | 50.00% | [0.00%, 100.00%] |

Game-overlapping multi-game stacks are connected by slate, so stack intervals resample whole slate components, not legs or overlapping tickets. Only 2–4 slates exist per configuration; percentile intervals can be degenerate at 100% and do not certify reliability. Different sizes sometimes have different available dates and must not be compared as matched trials. Complete cap-one/two/three simulations, joint Brier/log-loss CIs and prior-date chosen sizes are in JSON. No reliable size-versus-payout optimum is identified, and no independent joint-calibration claim is made.

## Real-combo records (descriptive only)

Only past files were read. The ledger supplies 93 graded contracts; missing grades remain unknown. Saved original Model products do not represent the current B1 incumbent and are never fitted or pooled into OOS tests.

| Historical file | Legs | Ledger-graded | Locked misses | All hit |
|---|---:|---:|---:|---:|
| data/real_bets/kalshi_bet4_2026-10-21_legs.json | 4 | 0 | 0 | unknown |
| data/real_bets/kalshi_bet5_2026-10-21_legs.json | 9 | 0 | 0 | unknown |
| data/real_bets/kalshi_bet6_2026-10-21_legs.json | 5 | 0 | 0 | unknown |
| data/real_bets/kalshi_bet7_2026-10-21_legs.json | 4 | 0 | 0 | unknown |
| data/real_bets/kalshi_bet8_2026-10-21_legs.json | 5 | 0 | 0 | unknown |
| data/real_bets/kalshi_combo2_2026-10-21_legs.json | 14 | 0 | 0 | unknown |
| data/real_bets/kalshi_combo3_2026-10-21_legs.json | 11 | 0 | 0 | unknown |
| data/real_bets/kalshi_combo_2026-10-21_legs.json | 43 | 0 | 0 | unknown |
| data/real_bets/kalshi_live_soft_2026-10-28_legs.json | 20 | 20 | 5 | 0 |
| data/real_bets/kalshi_longshot_833_2026-10-28_legs.json | 2 | 0 | 0 | unknown |
| data/real_bets/kalshi_soft_pg_2026-10-28_legs.json | 42 | 42 | 13 | 0 |
| data/real_bets/kalshi_soft_stack_2026-10-28_legs.json | 42 | 42 | 1 | 0 |

Cached legacy postmortem portfolio: 117 settlements before Oct29 PT, 1 YES outcomes. These older mixed-sport portfolios lack the current per-leg Model/eligibility and independent event-exposure panel. They are descriptive loss history, not calibration data for current B1 or proof that shorter stacks improve payout-adjusted return. Only local cached JSON was read; no portfolio API was called.


The files labeled live/just-started are not evidence for a pregame correction. Partial Oct21 postmortems were not treated as final results. Oct28 real stacks contain 1/42, 13/42 and 5/20 ledger-locked misses; these establish failed stacks but cannot identify an optimal number of legs from three overlapping selections.

## What remains untested

No background test is still running at completion. A fresh forward test still needs exact served B1/no-goal/alt Model versions, synchronized book pairs, pregame eligibility and role/TOI, retained team/game identity and executable combo quotes across many new PT dates. Goal-book two-way-only calibration, NHL SOG B1 risk, NFL alt shrink and an independently joint-calibrated size optimizer remain unestablished; missing data were not invented. Freeze the F2 formulas rather than retuning these reused dates.

## Validation and exact changed files

Reproduce: `OPENBLAS_NUM_THREADS=1 python3 research/loop_runs/fix_2026-10-29/f2_audit.py`, then `python3 research/loop_runs/fix_2026-10-29/f2_report.py`. Full suite: see F2_pytest.log. Seven research safeguard tests cover earlier-date/type isolation, whole-game bootstrap, same-time pairs, tip embargo/PT dates, unavailable cohorts, paired dropped games and mixed Kalshi price encoding.

No live code, list, DB row, real-bet file, routine, cron or process was altered by F2. No network, order, RFQ, authenticated Kalshi call, paid Odds API call, commit or push was performed. Source SQLite access is only `file:...?mode=ro` on master.db; snapshots.db and odds_hist.db were not opened by the evaluation runner. The initial inventory inspected all three through mode=ro. Existing unrelated workspace modifications were preserved.

- `research/NEGATIVE_RESULTS.md`
- `tests/test_f2_audit.py`
- `research/loop_runs/fix_2026-10-29/F2_PREREG.md`
- `research/loop_runs/fix_2026-10-29/f2_audit.py`
- `research/loop_runs/fix_2026-10-29/f2_report.py`
- `research/loop_runs/fix_2026-10-29/F2_predictions.json`
- `research/loop_runs/fix_2026-10-29/F2_results.json`
- `research/loop_runs/fix_2026-10-29/F2_run.log`
- `research/loop_runs/fix_2026-10-29/F2_pytest.log`
- `research/loop_runs/fix_2026-10-29/F2_SUMMARY.md`

Full required command: `python3 -m pytest -q tests/ -p no:cacheprovider`. Result: **1507 passed, 1 skipped, 58 subtests passed in 125.70s (0:02:05)**.
