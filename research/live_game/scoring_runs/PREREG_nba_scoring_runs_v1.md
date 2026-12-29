# PREREG: NBA scoring-run prediction v1 (two-stage)

**Written:** 2026-12-25, about 7:30 PM PT, by Live-Game Model (executor). Paper only.
**Trigger:** Blaine, 7:12 PM PT Dec 25 (relayed by Grok Bot, ask-li5xbl): "a model to predict when NBA teams are about to go on a scoring run (e.g., 10–0 / 12–2 burst over the next 3–5 minutes, like OKC just did vs MIN)", testing lineup net-rating differential / imminent rotation flips, foul trouble & bonus, live-ball turnover clusters, shot-quality vs actual-FG lag, and fatigue / timeout stint length, out of sample, and whether it gives real live spread/ML/total edge vs Kalshi live pricing.
**Status at writing:** no Stage 1 or Stage 2 result had been computed. A parser dry-run on 8 games (to check the code runs) printed per-game target rates for those 8 games only. No model had been fit.
**Related prior work:** XRES-016 / XRES-025 asked whether live markets *overreact after* a run. Both were INCONCLUSIVE (XRES-016: n=41, trade-tape proxy prices; XRES-025: no live state joined). This study asks the opposite-direction question: can the run itself be *predicted before* it happens, and does that prediction beat the live Kalshi ask.

## 1. Data inventory (verified from files on 2026-12-25, read-only)

| Source | Games | Dates | Format |
|---|---:|---|---|
| `data/nba_factors/summary_slim/*.json` | 1,237 files = 1,231 NBA 2025-26 games + 4 All-Star/exhibition games (STARS/STRIPES/WORLD, excluded) + 2 games of 2026-27 (also in the full set) | 2025-10-21 to 2026-10-20 UTC | Slim ESPN PBP: play keys `p, c, t, x, h, a, tm, ath`. **No wallclock. No x/y coordinates** (shot distance only from "N-foot" text: 150,601 of 209,108 shot attempts). |
| `data/raw/nba_v2/summary/*.json` | 342 | 2026-10 to 2026-12 | Full ESPN summary: `plays[]` with `wallclock`, `coordinate{x,y}`, `pointsAttempted`, participants, substitutions; boxscore `starter` flags. |
| `research/nba_specialist/blowout_mixture/cache/summary/` | 275, 93 not in raw | 2026-27 | Full ESPN summary |
| `research/live_game/forward/*/espn_summary/` | 33, 20 not in the two above | Dec 22–25 2026 (+2 earlier) | Full ESPN summary, gzipped |
| **Union of full 2026-27 summaries** | **455** (all `season.type == 2`, regular season) | PT dates 2026-10-20 to 2026-12-25 | |
| 2023-24 and 2024-25 full summaries | **0 on disk now** | — | `INVENTORY.md` (Nov 30) recorded 2,630 summaries covering 2023-24 and 2024-25 in `data/raw/nba_v2/summary/`. That folder now holds only 342 files, all 2026-27. Not in the Nov 15 Drive archive manifest. Cause not investigated. |

Total usable games loaded by `study_phase1.py`: **1,686** = 1,231 (2025-26 slim) + 455 (2026-27 full). 0 load failures.

**Kalshi live-priced overlap.** The frozen `clock_emp_v1` forward set is **146 NBA games** (union of event ids across `forward/2026-12-09`, `ladder_2026-12-10`, `ladder_2026-12-15/candle_grid_rows`, `dec16`, `dec17_22`, `dec23`, `dec25` row files), PT dates 2026-12-01 to 2026-12-25. **All 146 have full ESPN PBP with wallclock on disk.** The Stage 2 pool (2026-27 games with PT date on/after 2026-12-01) has 152 games; the 6 extra (`401937080`, `401937096`–`401937099`, `401937117`, Dec 6–11) are not in the graded forward set.
- Price timing: from Dec 11 onward the forward rows come from Kalshi 1-minute candlesticks (`end_period_ts` step 60 s), sampled on a grid of about 28–32 timestamps per game. Dec 1–9 rows come from sparse `master.db` quote batches (median 9 timestamps per game, range 3–18). Dec 10 rows come from `snapshots.db` ladder batches.
- Alignment key: `play_wallclock` of the last play at or before the price timestamp is already stored on the forward rows.

## 2. Feature-feasibility audit (Blaine's five families)

| Family | Directly available | Reconstructible | Missing / caveat |
|---|---|---|---|
| 1. Lineup net-rating differential / imminent rotation flips | No on-court field per play. Substitutions ("X enters the game for Y", `ath`/`participants` = [in, out]) and starters are present: full summaries have exactly 10 `starter:true` in 455/455 games; slim has 10 starters in `player_features.pkl` for 1,232/1,237 files. | 5-man lineups from starters + substitutions. Script flag `lineup_ok` (no substitution inconsistency, 5 per side at the end): 1,652 / 1,686 games OK (train 720/725, valid 505/506, oos1 284/303, stage2 143/152). Player strength = prior-games-only shrunk on-court plus/minus per 48 min, computed from the same PBP. Rotation proxies: starters on floor, seconds since last substitution. | **No RAPM, EPM, DARKO or on/off table on disk** (`player_features.pkl` has box `pm` only; `athletes/` has bio data). "Imminent" rotation is only proxied by time since last sub and starters on floor; no coach rotation schedule exists. Lineup reconstruction fails more often in 2026-27 (28 of 455). |
| 2. Foul trouble & bonus | Foul events with the fouling player (`participants`), types Personal/Shooting/Loose Ball/Take/Flagrant/Offensive foul. | Player foul counts, on-court players in trouble, team fouls per period, bonus approximation (>= 5 team fouls in period, or >= 2 in the last 2:00). | Bonus is not a feed field ("bonus" appears in 0 play texts). Offensive fouls are logged twice ("Offensive Foul" + "Offensive Foul Turnover"); the duplicate is dropped. Technical fouls are not counted as team fouls here. |
| 3. Live-ball turnover clusters | Turnover types (Bad Pass, Lost Ball, Out of Bounds, Shot Clock, Traveling, Offensive Foul Turnover, ...). Steals appear in text "(X steals)": 7,434 of 13,703 turnover-like plays in full summaries; 20,772 of 35,789 in slim. | Live-ball = turnover with a steal in the text; everything else = dead-ball. Counts in the last 120 s and 300 s per team. | Steals are a proxy for live-ball; some live-ball turnovers without a credited steal will be classed dead-ball. |
| 4. Shot quality vs actual FG lag | Full 2026-27: `coordinate{x,y}` on 79,955 / 79,955 non-FT shooting plays, `pointsAttempted`. Slim 2025-26: "N-foot" distance and three-point flag only. | Zone buckets rim / paint / mid / three, expected points per zone fit on TRAIN only (train values: rim 1.79, paint 1.089, mid 0.97, three 1.082). Lag = sum(expected − actual) over each team's FGA in the last 180 s. | No shot-quality model (no defender distance, no tracking). Zone-average xP only. Slim and full use different distance sources, so zone definitions differ slightly across seasons. |
| 5. Fatigue / timeout stint length | Timeouts (`Full Timeout`; 5,010 in full, 13,301 in slim), substitutions, clock. | Continuous time on floor per on-court player (mean/max current stint), seconds since last timeout, seconds since last dead ball, team back-to-back from the schedule of loaded games. | No player tracking load data. Game-clock stint length ignores real-time stoppages. |

Baseline inputs: score margin (team perspective), seconds left in regulation, period, possession (approximate, from last possession-changing event), margin change over the last 120 s and 300 s, pregame team strength (difference of each team's average margin over its prior 20 loaded games), total points so far.

## 3. Decision states and targets (leakage-free)

- **Decision states:** every 30 s of game clock from elapsed 120 s through elapsed 2,820 s (1:00 left in Q4). One row per team per state ("team" perspective). 182 rows per game.
- **State at t** uses only plays with elapsed game time <= t.
- **Forward window** (t, t+W], W in {180 s, 300 s} of game clock, **regulation only**. Windows that would run past 2,880 s are truncated at the end of regulation and flagged `censored_W = 1`; they stay in the primary analysis (the run can still happen in the remaining time). OT plays are not used for features or targets.
- Let dh, da = points scored by home, away in the window up to a future play u.
  - `run8_W` (team): max over u in (t, t+W] of (team points − opponent points since t) >= 8.
  - `run10_W`: same with >= 10.
  - `burst100_W`: exists u with team points >= 10 and opponent points = 0 since t (a 10–0 burst).
  - `burst122_W`: exists u with team points >= 12 and opponent points <= 2 since t (a 12–2 burst).
- **Primary target: `run8_300`.** All others are secondary and reported with the same procedure.
- Quarter boundaries: windows run across quarter breaks on the continuous elapsed clock.

## 4. Splits (chronological, fixed)

| Split | Games | Definition |
|---|---:|---|
| TRAIN | 725 | 2025-26 slim, tip before 2026-02-01 UTC |
| VALID | 506 | 2025-26 slim, tip on/after 2026-02-01 UTC (through Apr 2026) |
| STAGE 1 OOS | 303 | 2026-27 full, PT date before 2026-12-01 |
| STAGE 2 pool | 152 (146 with Kalshi live prices) | 2026-27 full, PT date on/after 2026-12-01 |

- Hyperparameters are fixed (L2 logistic regression, C = 1.0, standardized features). VALID is used only to report stability.
- Final Stage 1 models are refit on TRAIN + VALID, then scored once on STAGE 1 OOS and on the Stage 2 pool.
- Player ratings, team priors, and zone xP for a game use only earlier games (zone xP: TRAIN only).

## 5. Stage 1: play-by-play predictability

- Models: baseline; baseline + each family (F1 lineup, F2 fouls/bonus, F3 turnovers, F4 shot lag, F5 fatigue); baseline + ALL; ALL minus each family.
- Metrics: Brier, log loss, AUROC. Differences are model minus baseline (negative = better), with 90% game-clustered bootstrap intervals (1,000 draws, seed 7).
- **Stage 1 pass:** baseline+ALL beats baseline on the primary target `run8_300` in STAGE 1 OOS with the 90% CI upper bound of dBrier < 0 **and** the 90% CI upper bound of dLogLoss < 0.
- Report ablation: which families add value (baseline+Fi vs baseline) and which are needed (ALL vs ALL_minus_Fi).

## 6. Stage 2: edge vs live Kalshi prices (146 games, Dec 1–25 2026)

Only run if Stage 1 passes. Otherwise Stage 2 is descriptive only.

- **Price alignment (zero look-ahead):** for each Kalshi price timestamp T, the model state is the last play with `wallclock <= T`. The price is the YES ask at T (candle close or batch quote as stored in the forward rows). Rows with ask <= 0.01 or >= 0.99 are excluded, as in the forward grading.
- **Model mapping (fixed now):**
  - Fit on TRAIN + VALID only: a multinomial/ordinal model of the home-minus-away margin change and a model of total points from t to the end of regulation, using baseline features plus the frozen Stage 1 run probabilities (`p_all` for home and away `run8_300`, `run8_180`). Remaining-game distribution from these gives P(YES) for each KXNBAGAME, KXNBASPREAD and KXNBATOTAL contract and line. OT is handled as in `clock_emp_v1` grading (final result includes OT).
  - Reference model: the same mapping using baseline features only (no run probabilities), to separate the value of the run features from the value of the mapping.
- **Metrics:** Brier and log loss, model minus Kalshi ask, 90% game-clustered bootstrap CI, by market (ML, SPREAD, TOTAL) and pooled.
- **Paper PnL:** frozen rule "YES if model >= ask + 0.03" (same as `clock_emp_v1`), $1 per contract, taker fee `ceil(0.07*ask*(1-ask)*100)/100` per contract, 90% game-clustered CI.
- **Stage 2 pass:** on the pooled 146 games, the 90% CI upper bound of (model − ask) Brier < 0 and of log loss < 0, **and** after-fee paper PnL per contract has a 90% CI lower bound > 0, **and** the run-augmented model beats the baseline-only mapping on Brier.

## 7. Kill criteria and promotion gate

- **Kill** if Stage 1 fails on the primary target: the five families do not improve OOS prediction of scoring runs beyond score, clock, possession, recent margin and pregame strength.
- **Kill** if Stage 1 passes but Stage 2 fails: predictable runs are already priced by Kalshi.
- **Promotion** requires Stage 1 pass AND Stage 2 pass, plus a later confirmation on games after 2026-12-25 that were not used here. Nothing is promoted on this sample alone.
- Live in-game legs stay UNMODELED regardless, until a live model beats the ask on a game-clustered interval.

## 8. Known limitations

- Only one prior season of PBP is on disk (2025-26); 2023-24 and 2024-25 PBP are missing locally.
- Stage 2 has 146 games, and the Dec 1–9 subset has sparse price timestamps.
- The Stage 2 outcomes are already known to this lane from earlier grading, so the frozen design is the only protection against tuning.
- Slim 2025-26 PBP has no wallclock; Stage 1 uses game clock only, which is fine for targets but means no real-time features.
