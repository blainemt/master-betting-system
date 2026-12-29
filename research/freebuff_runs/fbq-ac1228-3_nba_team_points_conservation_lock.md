# FBQ-AC1228-3 — NBA Team-Points Conservation Lock (AP-2026-12-27-1215 / CoS-058)

**Verdict: NO EDGE.** No look reaches a positive, multiplicity-surviving effect. Across 44 historical walk-forward looks, the best cluster t-stat is -1.08, and every trigger-YES rule is negative after fees. In the Dec-2026 real-ask window (F3) the trigger sample is 6 games; no claim can be made from it. NCAAB is blocked (no PTS ladder data; see §6).

No orders were placed. No protected DB was opened. No live model or production code was edited. Nothing was committed or pushed.

## 1. What was tested

Thesis: when a top-usage player is scratched or minutes-capped after the pregame line, team points implied by the game total and spread (TI) must still be scored. The remaining active players should therefore exceed their pregame ladder means, and YES on their overs should win.

Pipeline:
- **TI (team implied points):** ESPN pregame total and home spread, with ET slate dates derived from UTC `start_utc` (America/New_York). Home TI = (total − home_spread)/2; away TI = (total + home_spread)/2.
- **Scratch trigger:** a player in the team's previous-game rotation (minutes ≥ 15) who is absent or 0 minutes this game, and whose prior mean minutes ≥ 24 (top-usage).
- **Pregame player mean:** shrunk prior pts/min (pseudo-count 60 min, prior 0.47 pts/min) × prior 10-game minutes, using `shift(1)` only.
- **Conservation projection:** μ*_j = μ_j × TI / Σ_active μ. Variant: minutes reallocation, μ_min,j = rate_j × prior_min_j × (1 + scratched_min / active_min).
- **Targets:** y = 1{pts > line} on the book main line (`fs_pts_players`, 1,297 games matched to ESPN).
- **Walk-forward:** F1 train 2023-24 → test 2024-25; F2 train 2023-24..2024-25 → test 2025-26.
- **Models:** B1 (book no-vig `nv_over`), NB count on μ* (dispersion r fit on train: 6.05 for F1, 5.74 for F2), NB on minutes-reallocated mean, LightGBM (300 trees, 8 leaves, 50 min child).
- **Price:** book over price `po` as a **proxy**, with Kalshi taker fee ceil(0.07·p·(1−p)·100)/100 per contract. Historical results are diagnostic only (see §5).

## 2. Historical results (multi-season, Agent37 run, 2023-24..2025-26)

Source: `agent37_out/000/output/summary.json`, `rule_table.csv`, `oos_predictions.parquet`, `team_game_conservation.parquet`.

**Conservation diagnostics (7,128 team-games; 2,070 trigger team-games):**

| Check | All | Trigger | No trigger |
|---|---:|---:|---:|
| Realized team pts − TI (mean) | +0.17 | +0.40 | +0.08 |
| Active players realized − μ_active (mean pts) | — | **+10.4** | +3.3 |

Read: ESPN-implied totals are well calibrated (mean realized − TI residual +0.17 pts). Reallocation does occur: active players in trigger games beat their prior means by about 7 extra points. The conservation law is not the problem.

**Trigger YES, fold-level (book-proxy price):**

| Fold | Rule | n | Hit | Mean price | Fee-adj ROI | Cluster t |
|---|---|---:|---:|---:|---:|---:|
| F1 | B1 (no-vig), all triggers | 1,495 | 49.4% | 53.3¢ | −10.6% | −5.08 |
| F1 | NB(μ*), all | 1,495 | 49.4% | 53.3¢ | −10.6% | −5.37 |
| F1 | NB(μ*), edge ≥ 0.03 | 1,082 | 49.1% | 53.3¢ | −11.2% | −4.27 |
| F1 | Minutes-realloc, edge ≥ 0.03 | 700 | 48.9% | 53.3¢ | −11.7% | −3.34 |
| F1 | LightGBM, edge ≥ 0.03 | 261 | 47.1% | 53.0¢ | −14.3% | −2.86 |
| F2 | B1 (no-vig), all triggers | 1,269 | 47.8% | 53.3¢ | −13.6% | −6.30 |
| F2 | NB(μ*), all | 1,269 | 47.8% | 53.3¢ | −13.6% | −6.24 |
| F2 | Minutes-realloc, edge ≥ 0.05 | 465 | 43.0% | 53.3¢ | −22.3% | −5.54 |
| F2 | LightGBM, edge ≥ 0.03 | 137 | 46.7% | 53.9¢ | −16.4% | −2.14 |

**Baselines (same folds):**
- Non-trigger overs: F1 hit 48.0% vs 53.5¢ (ROI −13.5%); F2 hit 48.9% vs 53.3¢ (ROI −11.5%).
- Diagnostic NO side on triggers (B1): F1 hit 50.6% vs 53.5¢ (ROI −8.9%); F2 52.3% vs 53.4¢ (ROI −5.7%).

**Multiplicity:** 44 looks (models × folds × subsets × deltas). Largest cluster t = −1.08 (LightGBM, F2, delta 0.05). No look is positive. BH q-values are small only for negative-direction tests, which means the book-proxy overs are reliably losing, not that the trigger has edge.

## 3. Why it missed (exact)

1. **The reallocation is already priced into the line.** `fs_pts_players.lead_min` has median 9.37 minutes (IQR 9.35–9.37) between line capture and tip. By that time the scratch is public and absorbed. The over hit rate in trigger games (49.4%, 47.8%) is no higher than in non-trigger games (48.0%, 48.9%). The +7-point excess realized by active players is therefore already in the line. This matches CoS-058 Part 2B (closing lines reprice shock/lineup news).
2. **The naive conservation projection overshoots.** Scaling every active player's mean by TI/Σμ implies a mean scale of roughly 1.4–1.5 (estimated from the mean TI and μ_active values), and the unallocated gap averages 35 points. Realized reallocation was roughly +10 points. Projections are over-allocated, so NB and LightGBM shift probability up in the wrong places. The minutes-realloc variant overshoots as well.
3. **Book-proxy price structure is structurally negative for overs.** Over prices sit at about 53.3¢ against no-vig 50¢, and non-trigger overs hit 48–49%. The proxy ROI is about −10% to −14% before any model. A trigger rule must clear that vig first.
4. **Sample power.** Even the strongest historical slice (LightGBM, delta ≥ 0.05, F2) has n = 71 with a CI spanning zero. The data cannot support a t ≥ 3 promotion bar on any rule family.

## 4. Real-ask window (F3, Dec 2026) — descriptive only

Source: `f3_out/f3_summary.json`, `f3_looks.csv`, `f3_price_bands.csv`, `f3_trigger_rungs.csv`. Asks are the latest pre-tip YES/NO quotes from `kalshi_pregame_snapshots` (KXNBAPTS, KXNBATOTAL, KXNBASPREAD). Labels are Kalshi settled results (`kalshi_pts_settled`). Box: `nba_box_player_games` (Nov 18 – Dec 26).

| Look | n | Games | Dates | Hit | Mean ask | Fee-adj ROI | 95% CI (game cluster) |
|---|---:|---:|---:|---:|---:|---:|---|
| Trigger, all rungs, YES | 139 | 6 | 5 | 43.2% | 44.9¢ | −7.2% | [−20.5%, +7.0%] |
| Trigger, lowest-ask rung per player | 38 | 6 | 5 | 10.5% | 12.5¢ | −22.6% | [−81%, +49%] |
| Trigger, ask ≥ 85¢ | 12 | 6 | 5 | 100% | 90.6¢ | +9.2% | degenerate (n too small) |
| Trigger, NB edge ≥ 0.03 vs ask | 56 | 4 | 3 | 35.7% | 36.6¢ | −6.6% | [−14.3%, +5.4%] |
| Trigger, NB edge ≥ 0.03 vs Kalshi mid | 59 | 4 | 3 | 39.0% | 38.0¢ | −1.7% | [−10.6%, +12.9%] |
| Non-trigger, all rungs, YES | 2,368 | 52 | 11 | 42.1% | 42.5¢ | −4.6% | [−9.2%, −0.7%] |

Dual baseline: Kalshi mid (bid+ask)/2. B1 for Dec was not computed in this pass (sharp Dec player props exist in `sharp_event_odds` but were not joined).

**Read:** the ask ≥ 85¢ "all wins" row is an artifact of 12 rungs in 6 games, which is why its cluster CI is degenerate. It is not evidence. The cheap-rung YES is overpriced (10.5% hit vs 12.5¢). The NB edge rows are noise at n = 56 to 59.

**Coverage gate fails:** the F3 real-ask set has 11 dates and 2,566 settled ladder rows. The CoS-064 gate requires 15+ dates and 23k+ legs, and the trigger subset itself is 6 games. This window cannot support any promotion claim.

## 5. Guardrail compliance

- **Synthetic asks banned:** `fs_parlay_legs` / `translated_main_fair` was not used. No ROI claim rests on fair == ask rows.
- **Real asks only for F3:** Kalshi asks for Dec 2026. Historical rules use book-proxy prices and are labelled as such.
- **ET slate dates:** ESPN dates are derived from UTC `start_utc` in America/New_York. The `date` fields of `nba_q1_player` and the Dec box are NBA stats dates (ET) and were used as given. Documented as an assumption.
- **Maker claims:** none made, so the FBQ-400 maker simulator was not run. Note: `research/freebuff_runs/maker_fill_simulator.py` and `fbq404_work/shadow_sim.parquet` were located only partially (the parquet exists; the script does not). No maker-priced ROI/EDGE is reported.
- **Protected DBs:** no `master.db`, `pm.db`, `snapshots.db`, `kalshi`, or live recorder files were opened. `odds_hist.db` was opened only to check its schema (read-only) and was not used for analysis.
- **Fees:** cent-rounded Kalshi taker formula, ceil(0.07·p·(1−p)·100)/100 per contract. No 100x error.
- **Compute plane:** MemAvailable was about 2.0 GB at session start (below the 3 GiB guard). The GBDT/NB walk-forward ran on Agent37 (`agent37_runner.py run-batch`, 8 GB sandbox, batch `e012c90e835445bfb2fe4bd1d7093b46`, success). Local work was limited to light prep and the F3 summary (under 100 MB total; `/workspace` artifacts about 11 MB).
- **Holdout:** no data dated Dec 27, 2026 or later was used.

## 6. NCAAB

Blocked. Kalshi pregame snapshots carry `KXNCAAMBTOTAL`, `KXNCAAMBSPREAD`, and `KXNCAAMBGAME`, but no NCAAB player PTS ladder series. No NCAAB player-points history was found in the pipeline to pair with those lines. NCAAB was not evaluated.

## 7. Red-team (Maya) checks

- **Leakage:** `shift(1)` on all player features; rotation sets come from the previous game. The scratch definition uses post-scratch box information, which is valid only if the trigger is known before the ask is taken. The book-line subset captured about 9 minutes before tip, so historically the trigger is observed after most repricing. This is the key caveat, and it cuts against the thesis.
- **ESPN totals/spreads** carry no capture timestamp. The 2023-26 TI series is therefore a possible leak-optimistic input. Realized conservation (+0.17) suggests it is close to unbiased, which limits the leak concern.
- **Dec KXNBATOTAL/SPREAD** medians use linear interpolation at 0.50. Coarse strikes make the median noisy.

## 8. Next branch that would beat this

1. **Timestamped pre-scratch capture.** Edge can exist only if the Kalshi PTS ask is captured before the scratch is public. Required: injury/lineup feed timestamps and sub-minute quote snapshots for the same games. Test: YES on remaining active players' lowest-ask rungs, using only quotes taken before the lineup timestamp, with F3 coverage of 15+ dates.
2. **NO side on over-biased ladders.** Non-trigger overs hit 42–48% across windows, so the under side of PTS ladders is the more promising diagnostic. Pre-register NO on Kalshi asks, multi-season once real asks accumulate.
3. **Minutes-based conservation with role-ladder calibration.** Replace the proportional μ* scale with an explicit minutes-and-usage reallocation calibrated on the 2023-26 reallocation residuals (+7 pts excess). Gate on out-of-sample calibration before any ROI claim.
4. **Real-ask accumulation.** The bottleneck is data: only Dec 2026 has Kalshi PTS asks. Continue logging KXNBAPTS latest asks and settlements until F3 coverage reaches 15+ dates and 23k+ legs.

## 9. Files

- Scripts: `research/freebuff_runs/fbq_ac1228_3_work/prep_inputs.py`, `prep_dec_kalshi.py`, `hist_conservation_wf.py` (Agent37), `dec_f3_real_ask_eval.py`
- Inputs (derived, small): `research/freebuff_runs/fbq_ac1228_3_work/inputs/`
- Agent37 outputs: `research/freebuff_runs/fbq_ac1228_3_work/agent37_out/000/output/` (`rule_table.csv`, `summary.json`, `oos_predictions.parquet`, `team_game_conservation.parquet`)
- F3 outputs: `research/freebuff_runs/fbq_ac1228_3_work/f3_out/`
