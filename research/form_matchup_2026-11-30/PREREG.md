# PREREG: form and matchup coefficients vs real Kalshi asks

- Date locked: 2026-11-30 (America/Los_Angeles)
- Status: paper only. No bets, no RFQs, no production promote.
- Do not change `R_prod`, `FITTED_MARKUP`, Bet Placer, live daemons, live DBs, or `supervisor.sh`.
- Do not rewrite frozen PREREGs (`holdout_2026-11-29/PREREG.md`, `live_clock_2026-11-29/PREREG.md`).
- Do not rewrite `data/cbb/*`. Stay out of `research/alt_factors_2026-11-30/` and `research/cbb_track_2026-11-30/`.
- Do not open Nov 28–29 paper-trial `leg_grades` or Nov 29 live ticket settlements to fit or choose a rule. Drop every row with event date 2026-11-28 or 2026-11-29 from fitting, selection, kill/survive decisions, and primary metrics. Do not use 2026-11-30 (partial / in-progress) rows either.
- This document is locked before any outcome-based scoring of the coefficients below. Inventory counts below are sample sizes, date ranges, and quote timing only. They are not hit rates.

## Question

Do pre-tip hot/cold streak (recent-form) multipliers and player/team matchup coefficients improve forecasts of Kalshi-priced player props and alt game lines, out of sample, relative to the live ask and relative to the frozen `R_prod` blend?

Two-sided: form may be momentum or mean-reversion. The sign is estimated only on pre-2026-27 history (or is blocked if that history is missing). It is not chosen on the holdout.

## Overlap audit (mandatory; do not redo or re-slice)

Already tested / dead, not repeated as the same test:

- `research/nba_factors/RESULTS.md` S15 3P-LUCKY threes under: −5.6% [−11.5, 0.5]; S16 3P-UNLUCKY threes over: −9.6% [−15.2, −3.9]. Both failed. Raw 3P% luck is refuted.
- Edge-lab / `NEGATIVE_RESULTS.md`: F1/F3 hot/cold stat z-score *reversals*; R-DVP / R-PACE *offset models*; pseudo-line rest/travel/pace/DVP covariance tests. Those were different decision rules (reversal screens or offset models), mostly vs closes/pseudo-lines, not a shrunk multi-window form multiplier or a single-coefficient adjustment scored vs 2026-27 Kalshi asks.
- `research/nba_factors/FEATURES.md` already defines as-of `dvp_posg_*`, `dvp_arch_*`, `ot_pace`, and `three_luck`. Oct 21 NBA factor round went 0/38 vs real closes. This study scores a declared adjustment against *Kalshi asks*, not the same close-side screens.
- Backlog B-FORM-01 is still listed as untested as a Kalshi-ask feature (two-sided, several windows). B-MAT / P7 matchup work has several *specific* tested-null interactions in Codex rounds (NHL block counts, 3PA-share × opponent share, offensive-rebound × defensive glass). Those exact interactions are not re-run. This study uses the declared DVP / pace / matchup-rate coefficients below.
- `research/mass_search/data/k_legs.parquet` is selected at ask in [0.05, 0.90] only. It cannot support any safe-leg or 0.90–0.99 calibration claim. High-ask (0.90–0.99) is a reporting slice only, from `research/strategy_lab/exp43_cache`, dates 2026-11-06..2026-11-27, read-only, Nov 28–30 excluded. Exp43 published performance numbers are *not* used to choose a coefficient or a rule.
- Coaching tendencies, player fatigue / B2B / travel / altitude, garbage-time and blowout-rest risk, and second-order combos of those, are another executor’s family (`research/alt_factors_2026-11-30/`). NCAAB is another executor (`research/cbb_track_2026-11-30/`). This study does not test those families and does not write into those directories.
- Shot-quality expected-3PM luck: `data/raw/nba_tracking` has been archived to Drive (note dated 2026-11-22); no local shot-chart / shot-xy files were found. This variant is **blocked-no-data** and is killed. It is not in the test count. Do not re-test raw 3P% luck (already refuted).

Richer specification allowed here (not a re-slice of F1/F3 or R-DVP): minutes-weighted multi-window form with shrinkage to a season/career baseline, plus opponent DVP / pace / allowed-rate as additive logit adjustments, scored OOS vs real Kalshi asks and vs frozen `R_prod`.

## Frozen `R_prod` (do not change)

From `data/engine/alt_ladder_v1.json` `leg_prob` and `engine/alt_ladder.py`:

- `p_R = w * p_model + (1 - w) * ask`, except when `p_model >= 0.95` the ask is used.
- Weights `w`: NBA prop 0.13; NHL prop 0.35; NFL prop 0.0; all game-line cells 0.0.

Comparators on every scored leg: the raw ask, and `p_R` (using the existing `model_p` / `model_prob` when present; if model probability is missing, `p_R` equals the ask and the vs-`R_prod` comparison is labeled non-evidence for that slice).

## Real-priced sample (verified 2026-11-30, before scoring)

All counts below exclude event dates 2026-11-28, 2026-11-29, and 2026-11-30.

### A. Player props and NFL alt lines: `research/mass_search/data/k_legs.parquet`

- Full file: 62,442 legs, 279 games, 19 calendar days 2026-11-06..2026-11-28. Every row has `tts_h > 0` (min 0.985 h), so every ask is timed before start. `quote_age_min` is populated (min 0). Ask range [0.05, 0.90]. `y` is present on all rows; it is not used until scoring, and Nov 28 rows are dropped before scoring.
- Nov 28 in the file (excluded): 2,568 legs, 18 games (NBA 1,690; NHL 878).
- Holdout-eligible remainder: **59,874 legs, 261 games, 18 days, 2026-11-06..2026-11-27**.

| Pool | League | Markets | Legs | Games | Days | Date range | Ask range | Pre-start? |
|---|---|---|---:|---:|---:|---|---|---|
| P1 | NBA | props (PTS, REB, AST, 3PT, PRA; main+alt) | 45,540 | 125 | 17 | 2026-11-06..11-27 | [0.05, 0.90] | yes, all `tts_h>0` |
| P2 | NHL | player_points main+alt | 8,710 | 122 | 16 | 2026-11-06..11-27 | [0.05, 0.90] | yes |
| P3 | NFL | rec yds, recs, rush yds, pass yds; main+alt | 4,524 | 14 | 7 | 2026-11-15..11-27 | [0.05, 0.90] | yes |
| P6-k | NFL | SPREAD/TOTAL main+alt | 1,100 | 14 | 7 | 2026-11-15..11-27 | [0.05, 0.90] | yes |

P3 has only 7 days and 14 games: **too short for promotion** (rule below). Report only, label non-evidence for a survive/fail verdict.

Ticker families in k_legs (league confirmed from `family` / `league`): NBA `player_points`, `player_rebounds`, `player_assists`, `player_threes`, `player_points_rebounds_assists`; NHL `player_points` only; NFL `player_reception_yds`, `player_receptions`, `player_rush_yds`, `player_pass_yds`, `SPREAD`, `TOTAL`. No NBA or NHL game lines live in k_legs.

### B. Alt game lines: `research/grok_work/alt_ladder_2026-11-23/rungs_scored.parquet`

- Family `game` only: **13,663 rungs, 227 events, 25 dates, 2026-10-21..2026-11-22**. All `mins_before > 0` (min 15.6 min). No Nov 28–29 rows. Asks are Kalshi asks. Model flag `has_model` is present.

| Pool | League | Markets | Rungs | Events | Dates | Date range | Ask range | Pre-start? |
|---|---|---|---:|---:|---:|---|---|---|
| P4 | NBA | SPREAD, TOTAL (ML secondary) | 9,804 | 121 | 21 | 2026-10-21..11-22 | [0.043, 0.963] | yes, all |
| P5 | NHL | SPREAD, TOTAL (ML secondary) | 1,543 | 77 | 19 | 2026-10-21..11-22 | [0.043, 0.953] | yes, all |
| P6-r | NFL | SPREAD, TOTAL (ML secondary) | 2,316 | 29 | 9 | 2026-10-22..11-22 | [0.043, 0.953] | yes, all |

Primary game-line markets are SPREAD and TOTAL (alt rungs included). ML is a pre-declared reporting slice, not in the FDR family.

P6 is the deduped union of P6-k and P6-r on (`event` / game, market, line, side). After union, apply the too-short rule. If `n_days < 14` or `n_games < 15`, P6 is non-evidence for promotion.

`data/game_lines.db` and `research/mass_search/data/g_lines.parquet` are book / nflverse / ESPN closes, **not** Kalshi. They may be used only to *fit* coefficients on pre-2026-27 history. Those fit diagnostics are not promotion evidence.

Other quote dumps (for example `research/grok_work/nba_edge_2026-11-24/ladder_nba.parquet`) are ungraded snapshots. They are not a scored sample unless a row can be joined to a pre-start ask and a later settlement already in the custodied files above. Do not grade new live tickets.

### C. High-ask reporting slice (not for selection)

`research/strategy_lab/exp43_idea59_highask.py` and `exp43_cache` cover Kalshi prop sides with ask in [0.90, 0.99], event dates 2026-11-06..2026-11-30, quotes in the last 60 minutes before start, market open before tip. Reuse **read-only**. Keep only event dates 2026-11-06..2026-11-27. This slice is reporting-only (price band [0.90, 0.99]). It is not in the FDR family and is not used to fit or choose a coefficient. If the cache cannot be filtered to those dates without ambiguity, drop the slice and label it blocked.

### D. Feature history (inputs, not Kalshi prices)

- NBA boxes: `data/raw/nba_v2/box` 2,686 games, dates 2023-10-24..2026-11-22; plus `data/raw/nba_box` 147 games 2026-11-11..2026-12-01 (use only games that finished *before* the target tip; do not use 2026-11-28, 2026-11-29, or future/in-progress games as feature inputs for a later holdout leg). `data/nba_factors/player_features.pkl` has 79,146 rows, 2023-10-24..2026-10-20, and already carries as-of DVP and pace. Rebuild or extend features so Nov 2026 holdout legs have strictly pre-tip inputs. **No local 2021–22 NBA boxes.** Primary NBA history window is **2023-24 and 2024-25 regular seasons, plus 2025-26 through 2026-06-30**, i.e. all local pre-2026-27 history. The 2021+ request is honored where history exists; it does not for NBA boxes here.
- NHL boxes: `data/raw/nhl_v2/box` 1,445 games, 2023-10-10..2026-10-30; `data/raw/nhl_box` 434 games 2026-09-29..2026-11-30 (same pre-tip / date-exclusion rule). Primary NHL history window: local pre-2026-27 games (2023-24 and 2024-25, plus 2025-26 through 2026-06-30).
- NFL: `data/raw/nfl_box` is archived to Drive. Local weekly stats found: `data/raw/nfl_v4/stats_player_week_2026.csv` and 2026 rosters/snaps; snap counts 2020–2026 in `data/raw/nfl_v2`. Pre-2026-27 NFL *player stat* history is not obviously present as weekly box files. Codex must audit replay pickles and any other local nflverse files. If a timestamp-safe pre-2026-27 player-game stat panel cannot be built, **all NFL prop form and matchup coefficients are blocked-no-data** (no fitting on the 2026-27 holdout). Snap counts alone are not enough for a stat-form coefficient.
- Primary defender / on-ball matchup: audit `data/raw/matchup_O2/pbp` and any local lineup/on-off files. If they cannot produce a strictly pre-tip primary-defender or position-on-court allowed rate, **M-DEF is blocked-no-data**.

Where no real Kalshi ask exists, results are **non-evidence**.

## Coefficient definitions (information strictly before tip)

Let `t` be tip-off of the scored game. Every input uses only games with start time `< t`. No same-game pbp, no in-progress minutes, no later injuries.

Shrinkage (fixed, all form coefficients):

- `recent` = mean of the target rate over the last `W` *prior* appearances with playing time > 0 (props) or official games (teams).
- Equal-weight (`EQ`): simple mean of per-game rates (per-minute or per-snap/TOI rate when exposure exists; otherwise per-game total).
- Minutes-weighted (`MW`): exposure-weighted mean of the same rate (NBA minutes, NHL TOI, NFL snaps if present else attempted/play-level exposure). For team game lines, `MW` means possessions-weighted (or minutes-weighted) mean of pace-adjusted margin / team rate; `EQ` is one game, one vote.
- `baseline` = season-to-date rate before `t`, shrunk toward a career (or prior-season) rate with pseudo-count `k_career = 10` appearances. If season appearances before `t` are `< 15`, the career/prior-season rate is the baseline.
- `shrunk_recent = (n_eff * recent + k_win * baseline) / (n_eff + k_win)`, with `k_win = 10` appearance-equivalents. For `MW`, `n_eff` is exposure / typical exposure (NBA: minutes / 24; NHL: TOI minutes / 15; NFL: snaps / 40; teams: possessions / league-average possessions). For `EQ`, `n_eff` is the number of prior games used.
- `z = shrunk_recent / max(baseline, eps) - 1`, a multiplicative residual. `eps` is 0.05 of a typical per-game mean for that stat (fixed from pre-2026-27 league means; not from the holdout).
- Minimum coverage: at least `max(2, floor(W/2))` prior appearances in the window and a defined baseline. Otherwise the coefficient is missing and that leg is dropped *for that coefficient only* (do not impute zero).

Target rates:

- Props: the marketed stat (points, rebounds, assists, threes, PRA, NHL points, NFL rec yds / recs / rush yds / pass yds). PRA uses the sum rate. NHL points = goals + assists.
- Team form for spreads: pace-adjusted pre-tip net rating residual (or margin per 100 possessions). For totals: recent team pace and recent team scoring rate, combined as one totals-form z by averaging the two z-scores with equal weight (declared; not tuned).

### Prop form coefficients (8)

| ID | Window W | Weight | Role |
|---|---:|---|---|
| F-EQ-3 | 3 | equal | grid |
| F-EQ-5 | 5 | equal | grid |
| F-EQ-10 | 10 | equal | grid |
| F-EQ-20 | 20 | equal | grid |
| F-MW-3 | 3 | minutes/exposure | grid |
| F-MW-5 | 5 | minutes/exposure | grid |
| F-MW-10 | 10 | minutes/exposure | **PRIMARY form** |
| F-MW-20 | 20 | minutes/exposure | grid |

### Prop matchup coefficients (3 + optional + blocked)

- **M-DVP (PRIMARY matchup):** opponent’s as-of allowed rate to the player’s position group on this stat, divided by the league position-group mean, minus 1. As-of EWMA half-life 15 games, pseudo-count 5, same grouping idea as `dvp_posg_*` in `FEATURES.md` (G/F/C or sport analogue: NHL F/D; NFL skill position groups WR/TE, RB, QB). Built only from games `< t`.
- **M-PACE:** opponent (and for totals-like props, opponent × team) as-of pace / league pace, minus 1. Half-life 15, pseudo-count 5.
- **M-RATE:** opponent’s as-of allowed rate of *this exact stat* to this position group (not a generic rating), / league, minus 1. Same EWMA. This is the “matchup-specific allowed rate.” If it is collinear with M-DVP for a family (same series), keep the definition and still score it; note the dependence.
- **X-PRIM:** product of F-MW-10 and M-DVP, both already centered as z. One interaction, not a search over pairs.
- **M-DEF:** primary-defender or on-court position-group defense. Test only if the audit in §D succeeds. Otherwise **blocked-no-data**, excluded from the test count.
- **SQ-3PM:** blocked-no-data (no local shot location). Excluded from the test count. Do not substitute raw 3P% luck.

### Game-line form / matchup (11)

| ID | Definition | Role |
|---|---|---|
| TF-EQ-3/5/10/20 | Team form, equal-game weights, windows 3,5,10,20 | grid; **PRIMARY form = TF-EQ-10** |
| TF-MW-3/5/10/20 | Team form, possessions-weighted, same windows | grid |
| TM-DEF | Opponent as-of defensive rating / league, minus 1 (spreads and totals) | **PRIMARY matchup** |
| TM-PACE | Opponent as-of pace / league, minus 1 (especially totals; still scored on spreads) | grid |
| TX-PRIM | TF-EQ-10 × TM-DEF | one interaction |

Do not add coach-habit, fatigue, B2B, travel, altitude, garbage-time, or blowout-rest features.

## How a coefficient becomes a probability

One coefficient at a time (no kitchen-sink in this look, except the single pre-registered interaction).

1. Fit on **pre-2026-27** games only (all local history with game date `< 2026-10-01`; NBA/NHL 2026-27 tip-off is late October). Allowed train outcomes: official box results. Allowed train prices for a *side* model: book closes from `game_lines.db` / `g_lines.parquet` if needed to build a train probability, labeled “book-close fit, not Kalshi.” Do not use 2026-27 Kalshi `y` to fit slope, window, shrinkage, or sign.
2. Model: `logit(p_base) + beta * z`. For props, `p_base` is a form/matchup-free shrinkage projection at the Kalshi line (season/career rate, exposure projection if available, no recent-window, no DVP/pace). If a line and a count/Gaussian convert-to-probability already exist in-repo, use that conversion; do not invent a new one and tune it on the holdout. If `p_base` cannot be built, fall back to the stored `model_p` only for the *incremental* secondary report, and mark the primary Base-B test blocked for that slice.
3. `beta` is a single logit slope, two-sided, estimated by log-loss minimization on train, game-clustered. Freeze `beta` before opening holdout `y`.
4. Holdout: `p_adj = invlogit(logit(p_base) + beta_hat * z)`, clipped to (0.001, 0.999). For a NO side already stored as the NO ask, keep the file’s side convention (`k_legs.side`, `y` aligned to that side).
5. Secondary (not in FDR): the incremental test `logit(model_p) + gamma * z` with `gamma` also frozen on train only, compared to `model_p` and to `p_R`. This answers whether the coefficient adds anything to the current model.

If train history is missing, the coefficient is **blocked-no-data**. Do not set beta from the holdout. Do not default beta to 1 and call it a pass.

## Pools, metrics, looks, multiplicity, kill rule

**Pools:** P1 NBA props; P2 NHL props; P3 NFL props; P4 NBA alt game lines (SPREAD+TOTAL); P5 NHL alt game lines; P6 NFL alt game lines (union). ML and high-ask and main-vs-alt splits are reporting slices only.

**Primary metrics (all on the holdout, game-clustered):**

- Brier and log loss of `p_adj` vs the ask (as a constant forecast equal to `ask`) and vs `p_R`.
- Hit minus ask, in percentage points, for the stored side, overall and in pre-declared ask bands: [0.05, 0.50), [0.50, 0.70), [0.70, 0.90], plus reporting-only [0.90, 0.99] from exp43.
- 90% CI from 2,000 game-clustered bootstrap replicates (resample games, keep all legs in a drawn game). Report n_legs, n_games, n_days, and effective n (n_games / (1 + (m_bar - 1) * rho) or a design-effect estimate from the bootstrap). Legs in the same game are correlated; do not treat n_legs as independent.

**Looks:** this report is **Look 1**, a single declared look. Look 2 is reserved for a later season window after more 2026-27 games settle and is not opened here. No peeks, no refits, no extra windows.

**Multiple testing:** Benjamini-Hochberg FDR 0.10, **within each pool separately**.

- Props pools (P1–P3): 12 tests = 8 form + M-DVP + M-PACE + M-RATE + X-PRIM. M-DEF is added to that pool’s count only if the audit unblocks it *before* scoring (declare the addition in the run log; if discovered after seeing y, it stays blocked).
- Game-line pools (P4–P6): 11 tests = 8 team-form + TM-DEF + TM-PACE + TX-PRIM.

The test statistic for BH is the game-clustered two-sided p-value for Brier(ask) − Brier(p_adj) > 0 (better Brier than the ask). Report the CI regardless.

**Survive (promotion-eligible in this paper only; still no production change):** all of:

- `n_ask > 0`
- `n_games >= 15` and `n_days >= 14` in that pool (else **non-evidence / too short**, no verdict)
- BH-accepted in its pool at FDR 0.10
- 90% game-clustered CI for Brier(ask) − Brier(p_adj) excludes 0 and the point estimate is positive
- Built only from pre-tip inputs

Beating `p_R` is required for a *recommendation to prefer p_adj over the frozen blend*, but the formal promotion-vs-ask gate is the list above (per standing promotion rule: only OOS winners vs the ask with n_ask > 0 count). If a coefficient survives vs the ask but is worse than `p_R` on Brier point estimate, status is **survived-vs-ask / do-not-replace-R_prod**.

**Failed:** scored, enough sample, and does not meet survive.

**Blocked-no-data:** missing timestamp-safe inputs or missing train history.

**Non-evidence:** no real Kalshi ask, or too short, or model/ask missing so the comparison cannot be made.

**Kill rule:** no production wire; no change to `R_prod`. A failed or blocked coefficient is not reused as a “close enough” rule. Do not drop losers and re-search windows. Look 2, if ever run, uses this same locked grid.

## Fit / score split

- Train / coefficient estimation: game date `< 2026-10-01` (pre-2026-27).
- Holdout score: 2026-27 Kalshi legs in §A–§B with event date `<= 2026-11-27` and pre-start asks, excluding 2026-11-28 and 2026-11-29 by construction.
- Do not use holdout residuals to pick W, weights, k, bands, or beta.

## Delivery

- Write scored tables and a blunt recommendation to `research/form_matchup_2026-11-30/REPORT.md`.
- Every coefficient in the grid gets a status: survived / failed / blocked-no-data / non-evidence (and the survived-vs-ask / do-not-replace-R_prod tag when needed).
- Verify every number from files. State confidence (high / moderate / low).
- Python lives in files under this directory, not shell heredocs. Grep new Python for ` ind` (allow independent, index, individual). Network calls need timeouts. Never `git add -A`, never push, never amend. Commit only this directory’s new files with `git add -- <paths>` then `git commit --only <paths>`.

---

## Addendum (locked 2026-11-30, still before holdout scoring)

Reason: Grok Bot relayed that Blaine asked why every test is only vs Kalshi. This addendum adds two *separate* questions for every form window and every matchup coefficient, with their own metrics and their own multiple-testing families. It does not change the locked grid, shrinkage, windows, pools, date cuts, Nov 28–29 exclusion, or the production kill rule. No outcomes were used to write this.

### The two questions (report them separately; do not collapse into one verdict)

1. **Is it real?** Does the coefficient have signal on the *actual result* (the player stat, the team score/margin, or the rung hit), by itself, with no market price in the comparison? In sample (train, pre-2026-27) and out of sample (2026-27 through 2026-11-27 only). Does it add information over a plain ratings / season-rate baseline? This question does *not* require a Kalshi ask. Prefer the official-result sample, which is larger than the priced subset.

2. **Is it priced in?** Among the same frozen coefficients, is any real signal already in the Kalshi (or, in train, book-close) price? That is the predictive power of the coefficient for `actual − market price` (binary: `y − ask`; continuous residual after the market implied mean when a line exists). Report this even when question 1 fails, but interpret “priced in” only when question 1 shows a real OOS factor. A factor that is real OOS and has no residual vs the ask is **real, already priced in**. A factor that is real OOS and still predicts `y − ask` (or improves Brier vs the ask) is **real, not fully priced in**. A factor that is not real OOS is **not a priced-in debate**.

Promotion into production still requires question 2’s original gate (OOS winner vs the ask, `n_ask > 0`, sample floors, BH). A “yes, it is real” on question 1 alone is not a promote.

### Question 1 — is it real? (no market in the comparison)

**Samples**

- In-sample: official games with date `< 2026-10-01`, strictly pre-tip features. No 2026-27 rows. This is descriptive. It is *not* in any FDR family and cannot “survive.”
- OOS official-result sample (primary for question 1): 2026-27 games with event date `<= 2026-11-27`, same Nov 28–29–30 exclusion, features known before tip. Includes games that have no Kalshi ask. If a Kalshi-priced subset exists, also report question 1 on that subset as a sensitivity, not as a second search.
- Pools for question 1 follow the same sport split: P1 NBA player stats for the marketed families (PTS, REB, AST, 3PT, PRA) on official boxes; P2 NHL player points; P3 NFL player receiving/rushing/passing stats if local boxes exist; P4 NBA team games (margin / total points); P5 NHL team games; P6 NFL team games. If a pool has no official results or no timestamp-safe features, it is blocked-no-data or non-evidence, same labels as the body.

**Baseline (plain ratings / season-rate, no form window, no matchup coefficient)**

The same `p_base` / expected-stat baseline already defined in the body: season/career shrunk rate (and a simple team rating or season net-rating / season scoring rate for game lines). No recent-window, no DVP, no pace mismatch, no interaction. Do not put the market ask into this baseline.

**Primary metric (OOS, frozen `beta` from train only)**

- Incremental OOS log-likelihood (or log loss, sign-consistent) of `baseline + beta * z` versus `baseline` alone: `ΔLL = LL_full − LL_base` (higher is better). For binary rung hits, this is log loss on `p_base` vs `p_adj` with no ask. For raw stats, use an appropriate frozen likelihood (Gaussian on the residual, or Poisson / negative binomial on counts if that converter is already in-repo; do not tune a new likelihood on the holdout).
- 90% game-clustered bootstrap CI on OOS `ΔLL` (or on mean per-game `ΔLL`), 2,000 resamples, same clustering rule as the body. Also report effective n.
- Effect size: game-clustered slope of `(actual − baseline_expectation)` on `z`, in stat units (or on `y − p_base` for binary, in probability points), with 90% CI, in-sample and OOS, clearly labeled.

**Secondary metric:** OOS Brier of `p_adj` vs `p_base` when the outcome is a rung or a line conversion; in-sample `ΔLL` and in-sample slope, labeled in-sample only.

**Question-1 survive (scientific only; still no production change):** OOS official-result sample has `n_games >= 15` and `n_days >= 14`; BH-accepted in Family A (below); 90% CI for OOS `ΔLL` excludes 0 in the improvement direction. Otherwise failed / blocked-no-data / non-evidence with the same meanings as the body (too short remains non-evidence, no verdict).

### Question 2 — is it priced in? (market residual)

This is the body’s original Kalshi comparison, now named and interpreted separately.

- Primary priced-in tests stay on the Kalshi pre-start samples in §A–§B (and the book-close train residual is descriptive only, never promotion evidence).
- Primary metrics remain: Brier and log loss of `p_adj` vs the ask and vs `p_R`; hit minus ask by the declared bands; plus the game-clustered slope of `(y − ask)` on `z` (and on the baseline residual), 90% CI. The slope on `(y − ask)` is the direct “does it predict actual minus market” test.
- Survive-vs-ask is unchanged from the body (including `n_ask > 0`, sample floors, Family B BH, CI on Brier(ask) − Brier(`p_adj`)). Beating `p_R` still governs only the “replace / join `R_prod`” recommendation.
- If question 1 survives and question 2 does not (CI for Brier improvement vs ask includes 0, or `(y − ask)` slope CI includes 0, after Family B), label **real, already priced in**.
- If both survive, label **real, not fully priced in**.
- If question 1 fails, label **not real (OOS)** and do not call it priced in.
- If there is no real Kalshi ask, question 2 is **non-evidence** even when question 1 can be answered.

### Multiple testing (two families, same accounting)

Benjamini-Hochberg FDR 0.10, **within each pool**, **separately for each question**. Do not pool question 1 and question 2 into one family (they answer different things). In-sample tests are not in either family.

- **Family A (is it real, OOS `ΔLL` vs baseline):** same coefficient counts as the body — 12 tests in prop pools (8 form + M-DVP + M-PACE + M-RATE + X-PRIM; plus M-DEF only if unblocked *before* scoring), 11 tests in game-line pools (8 team-form + TM-DEF + TM-PACE + TX-PRIM). The p-value is the game-clustered two-sided test of OOS `ΔLL = 0`.
- **Family B (is it priced in, OOS vs ask):** unchanged from the body. The p-value is the game-clustered two-sided test of Brier(ask) − Brier(`p_adj`) = 0. Also report the `(y − ask)` slope and its CI; that slope is not a second search and is not given its own extra FDR family.

Look count is still **Look 1** only. No new windows, no new coefficients, no refit after seeing either family’s outcomes.

### Delivery addition

`REPORT.md` must have two distinct sections and two status tables, one for “is it real” and one for “is it priced in,” then a short join table with the four labels: real / not real / real-and-priced-in / real-and-not-priced-in (or blocked / non-evidence). Do not lead with a single mixed verdict.
