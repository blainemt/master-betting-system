# PREREG: NBA alt-game-line factor families (2026-11-30)

Written and to be committed **before** any new look at 2026-27 holdout outcomes, coefficients, hit rates, or model scores. Inventory and the already-published Nov 23 TEST recompute are in `DATA_AUDIT.md`. Paper only. No bets, RFQs, or production changes.

Trigger: Grok Bot relaying Blaine, Nov 30 2026 — test new pregame factor families on **alt game lines** (alt spreads, alt totals, team totals), not props; score OOS against real Kalshi alt prices. Addendum (same night): also score each factor against actual results on its own, separate from the Kalshi comparison. Report **“is it real”** and **“is it priced in”** as two questions.

## 0. Two questions (answered separately for every testable family)

**Q-A. Is it real?**
Does the pregame factor have a signal on the actual game outcome, ignoring whether the market prices it?

- Outcomes: game margin (home minus away) for spread-related families; game total points for total-related families; a minutes-related outcome only for blowout-rest / minutes-load families, and only if that minutes outcome is taken from a *later* game than the games used to build the feature (no same-game leakage).
- Report the coefficient (or standardized effect), game-clustered 95% CI, and whether the CI excludes 0: **in sample** (training window) and **out of sample** (2026-27 holdout, primary dates defined below).
- Incremental value over a plain ratings/baseline model (B0): OOS score difference (Gaussian log-likelihood or RMSE for continuous margin/total; Brier/log loss if a probability is produced) and/or a likelihood-ratio versus B0, with a game-clustered bootstrap CI on the OOS score difference.
- In-sample significance alone is **not** evidence that the factor is real for promotion or for Q-B. Q-A is “real” only if the **OOS** CI for the effect, or for the incremental score versus B0, excludes 0 in the predeclared direction or as a two-sided test as specified in §5.

**Q-B. Is it priced in?**
Conditional on the factor existing as a pregame number, does it still add information about outcomes *beyond the market price*?

- Evaluated only on 2026-27 rungs with a real timed Kalshi ask (`n_ask > 0`), primary dates defined below.
- If Q-A is not real OOS, Q-B is recorded as **no priced-in question** (nothing reliable to be priced). Do not hunt for a market residual of a null factor.
- If Q-A is real OOS: test whether the factor (or the B0+factor model) beats the plain ask and the frozen R_prod mapping on rung hit/Brier/log loss, and whether it predicts the residual of the outcome after the ask (e.g. coefficient of the factor in a game-clustered regression of `y - ask` or of a logit residual). Game-clustered 95% CI.
- Labels: **priced in** if Q-A is real OOS and the residual-versus-ask tests are consistent with 0 (CI includes 0 on incremental Brier/log loss and on the residual coefficient). **Not fully priced in** if those residual tests exclude 0 after the multiple-testing rule in §6. **Unpriced / market-worse** is a special case of not fully priced in, and is the only path that can meet the promotion rule.

Promotion uses **only Q-B**, and only OOS winners versus the ask with `n_ask > 0`. A factor that is real but priced in is a scientific finding, not a betting edge, and is not promoted.

## 1. Scope and overlap

Target contracts: Kalshi alt **spreads** and alt **totals** (YES/NO sides as offered). Not player props. Not moneylines as a primary target.

**Team totals: blocked-no-data.** No `KX*TEAMTOTAL` series in `kalshi_ladder_snapshot` (17 series total; game-line series are only KXNBASPREAD, KXNBATOTAL, KXNFLSPREAD, KXNFLTOTAL, KXNHLSPREAD, KXNHLTOTAL). No team-total market in `pick_log`.

Primary league: **NBA**, because the factor store (`data/nba_factors/team_games.pkl`) is NBA-only and starts 2023-10-24 (not 2021). NFL/NHL equivalents of coaching tendencies, rotation depth, minutes load, altitude, and garbage-time rates are **blocked-no-data** in this stream (no matching leak-free store). NFL rest fields in `game_lines.db` `game_context` are basic rest, already in the mass-search / nflverse grain; they are not re-sliced here.

Do not repeat `research/nba_factors` prop-vs-close tests (0/38, including failed S15/S16). Applying pregame team features to **game margin/total** and to **Kalshi alt rungs** is a different target, not a re-slice of those prop tests. Do not open or use Nov 28–29 paper-trial `leg_grades` or Nov 29 live ticket settlements to fit or choose a rule. Do not rewrite frozen PREREGs (`holdout_2026-11-29/PREREG.md`, `live_clock_2026-11-29/PREREG.md`). Do not change `R_prod`, `FITTED_MARKUP`, Bet Placer, live daemons, live DBs, or `supervisor.sh`. Do not write under `research/cbb_track_2026-11-30/`. Do not rewrite `data/cbb/*`. `exp43_cache` is props dated 2026-11-06..2026-11-30 and is not used.

## 2. Factor families and blocked items

All features used as predictors must be knowable from information **strictly before tip** of the game being predicted. Trailing rates use only **prior** games for that team (and opponent). Same-game box, PBP, final margin, and current-game minutes are forbidden as features. 2026-27 trailing features may be rolled forward from earlier boxes/schedules only with a date cutoff before tip; if a required prior-game box cannot be built leak-free, that family’s 2026-27 score is **blocked-no-data** (in-sample Q-A may still be reported as non-promotable).

### F1 — Coaching tendencies (one primary model)

Testable members, taken from already-built trailing columns in `team_games.pkl` (home and away, pregame):

- Pace: `t_pace`
- Blowout-rest habits: `t_pull_when_leading`, `t_q4_lead_starter_min`
- Rotation depth: `t_rot10`, `t_top8share`, `t_bench_share`

**Blocked-no-data:** official timeout habits (no timeout-event PBP on disk). Clock-specific late-game fouling rates (no event-level PBP with clock and fouls on disk). `t_fta_drawn` is a season foul/FTA rate, not late-game fouling, and is **not** substituted in.

Primary F1 specification: a single linear (or Gaussian) model of the outcome on B0 plus the six testable trailing features above (home minus away or home+away as predeclared in the script, standardized on the training window only). No stepwise selection.

### F2 — Fatigue (one primary model)

- Back-to-backs and rest: `b2b`, `rest_days`, `three_in_four`, `rest_adv` (and opponent counterparts already in the store)
- Minutes load, pregame: team-aggregated prior minutes (`min_last7` / starter-minute EWMA from *prior* player-games, if joinable without current-game minutes). If that join cannot be built leak-free, minutes load is blocked and F2 continues with schedule fatigue only, noted in the report.
- Travel: `travel_miles`, `tz_shift`
- Altitude: `altitude_visitor`, `altitude_second_night`

Primary F2 specification: B0 plus this predeclared schedule/load list, standardized on train only. No search over cuts.

### F3 — Garbage-time and blowout-rest *risk* (one primary model)

- Historical rates: `t_garbage_game`, `t_blowout_game` (prior games only)
- Pregame blowout risk: a function of B0’s pregame mean margin (absolute expected margin or P(|margin| ≥ 15) from B0). **Not** the realized final margin.

Primary F3 specification: B0 plus those three pregame numbers.

### F4 — Second-order combinations (fixed list of four, not a search)

Products of already-defined pregame features, each in B0 plus that one interaction (and its main effects), scored as a family after a single joint test as well:

- F4a: short rest (`b2b` or `rest_days` ≤ 1) × high trailing pace (`t_pace` above the training median)
- F4b: `altitude_visitor` × (`b2b` or `travel_miles`)
- F4c: B0 favorite (expected margin sign/size) × `t_pull_when_leading` of the expected leader
- F4d: thin rotation (low `t_rot10`, below training median) × (`b2b` or high minutes load)

F4’s primary report is the family joint test (4 interactions). Individual interactions are descriptive, not extra promotion looks.

## 3. Windows, holdout, and excluded dates

- **Training window (feature coefficients and B0):** NBA games in the factor store with dates from 2023-10-24 through the end of 2025-26 (store dates through 2026-10-20, excluding any 2026-27 regular-season games if present). The requested 2021+ window is truncated to what exists (2023-24 onward). Walk-forward by season is allowed for B0 ratings (train on strictly earlier seasons or strictly earlier games). No 2026-27 outcome enters any fit or any choice of specification, threshold, or family winner.
- **Holdout:** 2026-27 NBA regular season only (Pacific game dates starting 2026-10-21).
- **Primary OOS dates:** holdout minus **2026-11-28 and 2026-11-29 PT**. Those two dates are not used to fit, to choose a family, to set a threshold, or to compute the primary CI. They may be scored later in a locked appendix only after every choice is frozen, and that appendix cannot change Q-A, Q-B, or promotion.
- Kalshi asks exist only in 2026-27, so Q-B has no pre-2026-27 Kalshi sample. Do not fit a new ask-blend on 2026-27.

## 4. Baselines

- **B0 (ratings/baseline):** a pregame model of expected home margin and expected total using only team ratings (or trailing offensive/defensive means), home advantage, and no F1–F4 situational features. Coefficients/ratings use only information before the game. This is the Q-A comparison model.
- **B_ask:** last Kalshi yes-ask (and the complementary no-ask) on the rung, last snapshot ≥ 15 minutes before start, dropping implied prices ≤ 0.03 or ≥ 0.97 (placeholders). One row per `leg_key` from `pick_log` (fallback: last qualifying `kalshi_ladder_snapshot` quote). This is the primary Q-B market.
- **B_Rprod:** the **frozen** production mapping in `data/engine/alt_ladder_v1.json`. For `nba|game`, `w=0`, so R_prod = ask. Report it as a named baseline (it will match B_ask). A secondary, non-promotable column may apply the frozen unpromoted Benter `blend` coefficients from that same file without refitting.

To attach a continuous B0 (or B0+factor) distribution to a Kalshi rung, convert the predicted margin or total distribution into a rung probability with a predeclared Gaussian (or historically calibrated) residual scale **fit on the training window only**.

## 5. Metrics, clustering, and looks

**Q-A metrics (game level):**

- Coefficient on the outcome and game-clustered 95% CI (cluster = game; two team-rows from the same game are not independent — use one game-level row).
- Incremental OOS log-likelihood (or RMSE) of B0+family versus B0, with game-clustered bootstrap CI (10,000 resamples, or 2,000 if compute-bound; say which). Q-A “real” if this OOS incremental-score CI excludes 0 (two-sided 95%).
- Report effective n (number of games, and a design-effect / cluster-adjusted note). Legs or team-rows must not be treated as independent.

**Q-B metrics (rung level, clustered by game):**

- Brier and log loss (probabilities clipped to [0.001, 0.999]) for B0+family versus B_ask and versus B_Rprod.
- Hit minus ask on all primary rungs, and on the predeclared secondary slice with ask ≥ 0.75 (the Nov 23 bar). The 75%+ slice is **descriptive** and is not used to pick a family or to promote.
- Residual test: game-clustered coefficient of the family score in a regression of outcome residual after the ask.
- Q-B “not fully priced in” if Q-A is real and the OOS incremental Brier (or log loss) versus the ask has a game-clustered 95% CI that excludes 0 in favor of the factor model.

**Looks (fixed):** four family tests (F1, F2, F3, F4) × two questions (Q-A incremental vs B0; Q-B incremental vs ask, only if Q-A is real). That is at most eight primary confirmatory tests. Apply Benjamini-Yekutieli or Bonferroni at family-wise alpha 0.05 over the confirmatory tests that are actually run, and report raw CIs as well. No additional cuts, sports, or bands are confirmatory.

**Kill rule:** If Q-A OOS incremental CI includes 0, stop (not real; Q-B = no priced-in question). If Q-A is real and Q-B versus-ask CI includes 0, label priced in and do not promote. If the factor model is OOS *worse* than the ask (incremental Brier CI entirely on the worse side), kill that family for betting and do not flip signs after seeing results.

## 6. Promotion rule

Promote nothing unless **all** of the following hold on **primary OOS dates**:

1. Q-A is real OOS after multiple-testing.
2. Q-B is not fully priced in: B0+family beats the **ask** on Brier **and** log loss, game-clustered 95% CI excludes 0, `n_ask > 0`.
3. n_games in that cell is reported; correlations of rungs within a game are handled by clustering. Untimed or in-sample results are non-evidence.
4. No production file is changed in this stream even if (1)–(3) hold; a pass is a paper recommendation only.

The Nov 23 recomputed bar (NBA 75%+ game rungs in that study’s TEST: hit 0.806798 vs mean ask 0.868912, 559 rungs, 27 games) is a **context benchmark**, not a promotion gate. Beating that historical overprice is neither necessary nor sufficient.

## 7. Implementation constraints

- Write Python to files; run from files; grep new files for ` ind` (allow independent, index, individual).
- Any network call has a timeout; no unbounded live fetch. Prefer local files only.
- Verify every number from files; no fabricated counts. State confidence (high / moderate / low).
- Commit only paths under `research/alt_factors_2026-11-30/` with `git add -- <paths>` then `git commit --only <paths>`. Never `git add -A`, never amend, never push, never stage or restore another lane’s files.
- Deliver `REPORT.md` with scored results, blocked-no-data list, both questions per family, n_ask, CIs, and a blunt recommendation.

## 8. What this prereg is not

This prereg does not claim an edge. It does not authorize bets. It does not change R_prod. Seeing the published Nov 23 overprice or the 2023-26 prop-factor failures is not a peek at this stream’s 2026-27 factor-vs-outcome or factor-vs-ask results.
