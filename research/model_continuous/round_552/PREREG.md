# Round 552 preregistration — full-season multi-season walk-forward test of a closing no-vig main-line over-bias shift on NBA/NFL/NHL prop panels

**Written:** 2026-12-27 ~03:45 PT, after metadata-only preflight and before any outcome-rate, fit or score computation for this round.

## Queue assignment check (before scoring)

- **CURRENT 9** stays **OPEN / WAITING** — no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/` (same check as rounds 536–551).
- **CURRENT 10** stays **OPEN / WAITING** — no newly established eligible live-clock capture (`research/model_continuous/live_clock_2026-11-29/output.json` stays `blocked_no_eligible_join`).
- **P1** is locked **BLOCKED** and is **not** picked. **P2–P6** are DONE, BLOCKED or time-gated. CURRENT 4/5/6/8/13/14/15/19 are DONE, BLOCKED or time-gated.
- November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stays sealed (not opened).
- **No fresh settled real-Kalshi per-leg slice is scoreable this round:**
  - `research/forward_tracker/results.jsonl` mtime 2026-12-26 02:05 PT ends `26DEC25`, 0 `26DEC26` rows; `chalk_capture/data/settled.jsonl` ends `26DEC25`.
  - The Dec 26, 2026 PT `quote_time_log` slice is fully scored: round 549 scored the 1,281 forward-tracker tickers; round 550 scored the 901 residual quote-log tickers with a valid served `model_p` (887 settled); round 551 documents that the remaining 742 unscored Dec 26 tickers have null `model_p` / missing `model_source`.
  - The Dec 25, 2026 PT quote-log slice is fully scored by rounds 532, 534, 539 (chalk-settled) and 551 (residual ESPN-settled). Dec 24 is scored (round 540). Dec 18/21/22/23 residuals are scored (round 544). Dec 19/21/22 forward-tracker legs are scored (round 510). Dec 23 is scored (round 521).
  - The newest `quote_time_log` snapshot `snap_20261227T0540Z.parquet` (Dec 26 21:40 PT) contains only `game_date_pt` 2026-12-27/28 rows (unplayed at 03:20 PT Dec 27). The Dec 27 slate has not started.
  - **OPEN Scout leads:** #225 lacks an authenticated prequote bookmaker main-spread source; #397 (NBA after OT), #398 (NFL/NHL discrete-boundary masses), #399 (NBA halftime 3PT) have no scoreable fresh settled real-Kalshi per-leg panel; #400 NCAAB KenPom experience holdout starts Dec 27 (unsettled); rounds 541–548 copula-vs-joint-quote leads need a real joint/SGP quote panel not on disk; round 540's `alt_dist-v1` NFL serve lead was already exposed-scored descriptively in round 550's Dec 26 residual slice and is not rescored.
- **Chosen work:** HARD RULE 2026-12-26 PT option (1) / the primary Dec 16 standing order — a **full-season multi-season walk-forward** on the read-only closing-line prop panels. Rescoring earlier real-Kalshi cohorts would violate HARD RULE 2026-12-22 (>20% leg overlap / zero newly settled dates).
- `research/model_continuous/round_552/` had no earlier PREREG / REPORT / script work; nothing was left to finish.

## Hypothesis and strongest counterargument

Rounds 546, 547 and 548 all reported that the closing bookmaker **no-vig main-line "over" probability is persistently above the realized over rate** (1.0–2.4 pp; e.g. round 547 points 0.50012 vs 0.48458, rebounds 0.49452 vs 0.47981, assists 0.49508 vs 0.48027, threes 0.48225 vs 0.45833), and that **both** the independence-product and copula models left this shared marginal overpricing unfixed. This round asks the natural next question, which no prior round has pre-registered: is this closing no-vig over-bias **stable enough out of season to correct**? Specifically, does a **training-only scalar logit shift** of the over probability (`p_cal = sigmoid(logit(p_raw) + δ)`, one δ per sport fitted on earlier seasons) improve out-of-season Brier and log-loss versus the raw closing no-vig probability on the same rows?

**Lead counterargument (pre-registered, decisive for interpretation):** the comparator is the **closing bookmaker no-vig consensus**, the sharpest public forecast on these panels, not a Kalshi ask and not a weak model. A constant shift can only win if the over-side shading is a stable book-maker bias across seasons. Earlier rounds' **calibrated baseline** (`y ~ 1 + logit(p) + line`) already partially absorbed this and beat the raw closing line by only ~0.0001 Brier on NBA in round 533 (and lost on NFL in round 531), so any gain here is expected to be **tiny** (order 0.0002–0.0005 Brier at most). Rows repeat within games (player props in the same game share pace/outcome; cluster bootstrap required). The 2026-27 NHL fold is only 14 dates (Oct 7–20, 96 games) and is a partial season. **No real Kalshi ask is involved, no promotion is possible, and this cannot be a tradable edge.**

## Data (read-only; no writes outside this round folder and the look ledger)

1. `research/freebuff_runs/fs_nba_base.parquet` (sha256 `c19cd1c262c41a56a3c8ba1a50432c3805b70bd526dcd621ae429879d9366c07`) — 73,943 rows, 1,297 games, seasons 2023-24 (24,712), 2024-25 (25,256), 2025-26 (23,975); one row per `(gid, pid, market)` at the main half-integer line for markets `player_points`, `player_rebounds`, `player_assists`, `player_threes`; `p_raw = nv_over` (closing bookmaker no-vig over probability); `y = 1(actual > line)`. Preflight: 0 nulls in `line, nv_over, actual`; all `nv_over` in (0,1); 0 ties `actual == line`; 0 `over` mismatches.
2. `research/freebuff_runs/fs_nfl_contracts_features.parquet` (sha256 `f4b065cf799e8d8273f0ed84dd427124ba2aef4e4bc1689c42370219ab33b4b5`) — rows with `modal == True` only: 16,396 rows (2023: 4,826; 2024: 5,590; 2025: 5,980); markets `player_receptions`, `player_reception_yds`, `player_rush_yds`; `p_raw = market_p`; `y` = 1(actual > modal_line), equals `actual > line` on all rows; 0 nulls, 0 out-of-range, 0 ties.
3. `research/freebuff_runs/fs_nhl_contracts_features.parquet` (sha256 `bf6628b787084935e59563bf37ed83cde1d3259be184ddb3bdb8fed305911d46`) — rows with `modal == True` only: 12,866 rows (2023-24: 3,206; 2024-25: 2,890; 2025-26: 2,924; 2026-27: 3,846; 2026-27 dates 2026-10-07..2026-10-20 only); markets `player_points`, `player_shots_on_goal`; `p_raw = market_p`; `y` = 1(actual > line); 0 nulls, 0 out-of-range, 0 ties.

**Metadata-only fold table (preflight; no outcome rates computed):**

| Sport | Fold | Test season | Train seasons | Test rows | Test games |
|---|---:|---|---|---:|---:|
| NBA | 1 | 2024-25 | 2023-24 | 25,256 | 439 |
| NBA | 2 | 2025-26 | 2023-24, 2024-25 | 23,975 | 435 |
| NFL | 1 | 2024 | 2023 | 5,590 | 193 |
| NFL | 2 | 2025 | 2023, 2024 | 5,980 | 195 |
| NHL | 1 | 2024-25 | 2023-24 | 2,890 | 96 |
| NHL | 2 | 2025-26 | 2023-24, 2024-25 | 2,924 | 92 |
| NHL | 3 | 2026-27 | 2023-24, 2024-25, 2025-26 | 3,846 | 96 |

Expected pooled test rows: **NBA 49,231 / 874 games**, **NFL 11,570 / 388 games**, **NHL 9,660 / 284 games**; total **70,461** exposed bookmaker-close-proxy test rows. Train/test game sets are disjoint in every fold (verified: 0 shared `gid`).

## Models (pre-registered; zero outcome information from the test season enters any fit)

- **Baseline (raw closing no-vig main-line probability):** `p_raw` clipped to `[1e-6, 1 − 1e-6]` only for the logit in the challenger; scored as-is.
- **Challenger (registered):** one scalar **logit shift per sport**, `p_cal = sigmoid(logit(p_raw) + δ_sport)`, with δ fitted by training-only binomial maximum likelihood over all training rows of that sport (pooled across markets and across the fold's training seasons); no line, market or other covariate enters the shift. Convex 1-D objective solved to gradient < 1e-10.
- **Descriptive only (NOT registered looks):** per-market δ per fold; full Platt calibration `p = sigmoid(a + b·logit(p_raw))` per sport×fold; per-market Platt; realized over rate vs mean raw `p_raw`; per-fold and per-market ΔBrier.

**Proper scores per test row:** Brier `(p − y)^2`; log-loss `−[y ln p + (1−y) ln(1−p)]` with p clipped at `1e-6` for log only. Δ per row = challenger − baseline (**negative = calibrated better**).

## Registered looks (3; all exposed bookmaker-close proxy) — new sample `closing_novig_overbias_shift_fs_wf_2023_2027`

Capacity checked before scoring: `look_ledger.look_count('closing_novig_overbias_shift_fs_wf_2023_2027')` = **0**; `check_planned_looks({...: 3})` = existing 0 / planned 3 / remaining 3.

1. `nba_closing_overbias_shift_dBrier` — pooled NBA test rows (folds 1+2, 49,231 rows / 874 games; 4 markets), mean ΔBrier (shifted − raw closing).
2. `nfl_closing_overbias_shift_dBrier` — pooled NFL test rows (folds 1+2, 11,570 rows / 388 games; 3 markets), mean ΔBrier.
3. `nhl_closing_overbias_shift_dBrier` — pooled NHL test rows (folds 1+2+3, 9,660 rows / 284 games; 2 markets), mean ΔBrier.

**Inference:** 2,000-draw **game-cluster (`gid`)** bootstrap of the row-mean Δ (cluster sums / cluster counts), seed 20261222, 95% percentile CI; raw two-sided normal-approx p from bootstrap SD; Holm adjustment across the 3 looks. Pooled Δlog-loss per sport reported with the same bootstrap (co-primary descriptive, not a separate look). Per-fold sign must match the pooled sign for a "shape result".

## Decision rule

- **No promotion, no production change, no model edit regardless of sign.** No real Kalshi ask and no held-out post-T0 leg is involved.
- A registered look is a **paper-only calibration-shape result** only if its ΔBrier 95% CI lies strictly below 0 AND Holm p ≤ 0.05 AND the per-fold ΔBrier signs all match (negative), with pooled Δlog-loss also negative. Any CI crossing 0 is **no demonstrated difference**; CI strictly above 0 is **significantly worse**.
- `exposed_n` (rows scored on historical bookmaker-close proxy) = 70,461; **real-Kalshi comparisons = 0; held-out OOS = 0; clock snapshots = 0; promotions = 0.**
- Paper only. No bets, orders, RFQs, spending, Firecrawl use, live-database writes, or changes outside this round folder, the queue status lines, the look ledger and the backlog append.
- Off-box scoring per CoS-108: compact CSV extracts of the three panels go to Agent37; only light extraction/merge/verification runs locally.
