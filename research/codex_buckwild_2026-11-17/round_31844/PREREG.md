# Round 31844 — NCAAB shared-score covariance equation

Frozen 2026-12-10 8:34 PM PT, before reading any game scores from the selected evaluation seasons.

## Head-coach review and queue

R31843 correctly avoided reopening the pre-Dec 9 coefficient gate or the already-scored clock, reliability, quant, and NHL studies. Its quant disposition was too broad: the archived `k_legs` price-pair audit cannot validate reconstructed served probabilities, but that does not block a separate historical equation test with published closing lines and a frozen score-distribution model. This round takes that remaining path and will report it as exposed historical model evidence, with no claim against Kalshi or executable prices.

Five candidate drills were considered:

1. **Selected — NCAAB cross-market score dependence:** a shared game-level scoring shock may make both teams beat their spread/total-implied team scores more or less often than an independence equation predicts. This is a fixed joint-probability equation for B-MAT-10 (cross-market consistency), using the score-covariance mechanism in IDEAS_BANK.md's “team total × spread dispersion” idea. Its direction is two-sided.
2. NBA component points and PRA under joint probability: excluded because the related `nba|player_points10_pra_under20_joint|conditional_component_interval` sample/family is closed after R27863–R27865.
3. NHL common-pace score equation: excluded as a duplicate of R31839's exposed shared-pace NHL equation and the newly frozen forward Skellam work.
4. Alt-line fatigue/form coefficients: defer to their Dec 9 forward preregs; fewer than the required settled dates/games/legs are available tonight.
5. Historical 70–90% player-line haircut or NHL v3: already completed in this queue cycle; no rescore or new variant.

The selected test has available, season-separated scores and closes, a distinct sport/target/equation family, and a direct connection to cross-market joint pricing. It is the highest-value eligible test in the quant queue; it is not a pricing or execution test.

## Hypothesis and equation

Idea source: `research/codex_buckwild_2026-11-17/IDEAS_BANK.md`, B-MAT-10 (cross-market consistency) and the two-sided team-total/spread-dispersion idea. Family: `ncaab|joint_implied_team_totals|score_residual_covariance`. Sample: `NCAAB-JOINT-IMPLIED-TOTALS-2024TRAIN-2025-2026TEST`.

For each completed game with an ESPN BET `explicit_close` total (T) and home spread (S), set the market-implied home and away score thresholds to (m_H=(T-S)/2) and (m_A=(T+S)/2). Define the synthetic binary outcome (Y=1) only when the final home score is strictly greater than (m_H) **and** the final away score is strictly greater than (m_A). These are derived thresholds, not separately listed team-total contracts.

Use all eligible 2024 games only to fit the two residual means, the two residual variances, and the home/away residual covariance, where residuals are final team scores minus (m_H,m_A). Freeze those five parameters. On held-out seasons 2025 and 2026, compare:

- **Baseline:** independent normal home/away score residuals with the frozen train-season means and marginal variances; joint probability is the product of the two marginal over probabilities.
- **Candidate:** the same frozen means and marginal variances, with the frozen train-season covariance in the bivariate normal; joint probability is the corresponding bivariate-normal upper-tail probability.

For integer-valued final points, each strict-over threshold is evaluated at the continuity boundary `ceil(m) - 0.5`. Probabilities are clipped only for log loss to `[1e-6, 1-1e-6]`. The candidate differs from baseline only through the shared residual covariance. The estimate is not clamped positive: positive, zero, or negative covariance is possible.

## Frozen data, split, and scoring

- Read only `data/cbb/games.parquet` and `data/cbb/closing_all_books.parquet`, matched by exact `game_id`.
- Use only `season` labels 2024 (fit), 2025 and 2026 (held-out); exclude season 2027 entirely. Require `final == true`, non-neutral or neutral games as recorded, `phase == explicit_close`, `book == ESPN BET`, one unique game row, and nonmissing total and home spread. No alternate source fallback or line selection is allowed.
- The input coverage audit used line metadata only and found 5,054, 5,761 and 1,238 complete ESPN BET line rows for seasons 2024, 2025 and 2026, respectively. It did not inspect scores. Require at least 500 scored games in each held-out season and 2,000 pooled held-out games; otherwise abort without relaxing the protocol.
- Primary endpoint: pooled 2025+2026 binary Brier and log loss, candidate minus independence baseline. Report seasons separately as descriptive replication cells. One observation per game; the bootstrap cluster is the game.
- Use 10,000 paired whole-game bootstrap draws, seed 31844, percentile 95% CIs, centered two-sided plus-one bootstrap p-values, and Holm correction across the two primary metrics. The model passes this historical screen only if both score differences are negative and both Holm p-values are below .05.
- Report training covariance and correlation, held-out season counts and joint hit rates, means, Brier/log loss, paired deltas, CIs and Holm p-values. No subgroup searches, alternate covariance estimates, refits on held-out outcomes, line-source swaps, thresholds, or reruns.

## Limits and custody

This is a retrospective, exposed historical test. The closing-line archive is a sportsbook source (ESPN BET), not a Kalshi quote, and its capture timestamp does not authenticate availability before tip. No ask, fees, depth, fills, ROI, parlay payout, promotion or live wiring is tested. The bivariate normal is a simple score-residual equation; any gain does not establish an executable edge or a well-calibrated full score distribution.

The family was checked in `research/codex_manager/look_ledger/RULES.md`, `FROZEN_LOOKS.jsonl`, and `research/model_continuous/look_ledger/ledger.json` before registration. No matching NCAAB joint-implied-team-total covariance look was found; this is registered as its first identified family look. The sample excludes the current 2026–27 season and the named sealed forward pools. Register before reading evaluation scores. No live DB, placement code, protected process, or real-bet file is in scope.

## Execution addendum — 2026-12-10 8:47 PM PT

The first committed scorer invocation reached the registered 2025/2026 evaluation, computed the frozen predictions and paired metrics in memory, then raised an `IndexError` while assembling descriptive season cells: pandas group labels were used as positional NumPy indices. The exception occurred before the predictions CSV or metrics JSON was written. Only the traceback was visible; no score value was emitted or inspected. This is a technical failure, not a result or a new look.

One retry is allowed only to complete the same registered look. The correction maps seasons to row positions independently of the DataFrame index. The data sources, eligible games, training season, fitted equation, event, thresholds, bootstrap, metrics and decision rule remain exactly as originally registered. No model choice, filter, or parameter may change. If the corrected run fails, stop and mark the look aborted; do not retry again.
