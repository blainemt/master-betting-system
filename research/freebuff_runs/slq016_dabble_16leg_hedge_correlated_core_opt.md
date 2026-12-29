# SLQ-016 — Dabble 16-leg Hedge optimization with FBQ-190 correlated cores and SLQ-008 shrinkage

Research only. No SQLite database, recorder, live process, venue API, or credential file was opened or touched. Inputs were read-only derived files: `fs_nba_base.parquet`, `fs_nfl_contracts_features.parquet`, `data/real_bets/dabble_ledger.csv`, `data/real_bets/dabble_slips_summary.json`, `data/dabble_payouts.json`, and parent study JSONs (`fbq010`, `fbq018`, `fbq190`, `slq008`). All outputs are in `research/freebuff_runs/`.

## 0. Verdict, strongest counterargument, confidence (read first)

**Verdict: NO EDGE. DEPLOYABLE FIX: no.**  
Confidence: **moderate** on the OOS hit-tier and break-even math; **low** on whether any Dabble multiplier applies live.

**Strongest counterargument (tested, and it mostly wins):**
1. Positive same-player correlation raises `P(S=16)` slightly and raises low-hit tail mass, but it does not lift the mid-tiers (`S=13..15`) reliably. In the independence-counterfactual test (same leg marginals, no dependence), same-player `OO` cores **reduce** Hedge EV every time (pooled `dE = -0.06` to `-0.12`; e.g. `A2_m4_OO` M* = 2.68), and same-game different-player `OO` pairs reduce it more (`A3_m8_OO` M* = 5.36). Only the `UU` cores show positive `dE`, and part of that is **marginal under-side bias** in the panels (`hit_over` in NBA is 47.7% vs no-vig `p_over` 49.4%, so the under side hits 52.3%), not a pure correlation edge.
2. Dabble cuts the multiplier when high-probability/correlated legs are added. Real ledger evidence: observed app all-hit scales (`multiplier / 10000`) across 13 recorded/mapped entries are **min 0.03, median 0.10, q75 0.70, max 2.38; 54% are <= 0.10**; the 7 FBQ-010 mapped slips are `[0.03, 0.03, 0.05, 0.05, 0.10, 0.45, 1.00]`. Any Hedge EV computed on the unreduced 10000x table is phantom EV without a live quote.
3. The only construction with positive static-table Hedge EV in both NBA folds and pooled OOS is `A1_ind_top` (16 highest-position probability cross-game legs). Pooled `M* = 0.072` (95% CI `[0.038, 0.281]`), i.e. Dabble only needs a ~93% multiplier cut to erase it. That cut is **at or above** the observed 0.03-0.10 scale for high-prob slips. It also fails in NFL F2 (`M* = 0.681`, BH `q = 1.0`) and is marginal in NFL F1 (`M* = 0.318`, `q = 0.021`). No construction passes in all folds with a safe margin above observed live scales.
4. All-In EV is negative at the 1500x 16-leg baseline in almost every fold/variant (`A1_ind_top` pooled `-0.52`; only NBA F2 reaches `+0.38`). All-In is not a rescue path.

**Only `M*` is scientifically valid without live Dabble quote capture.** With ~93% multiplier cuts observed on high-prob slips, `A1_ind_top` has no certified live edge.

## 1. Observed Dabble payout audit (read-only)

Source: `data/real_bets/dabble_ledger.csv` + `data/real_bets/dabble_slips_summary.json`.

- Ledger: **391 rows, 24 slips, 7 dates (2026-10-21 to 2026-11-02)**. Result counts: win 215, loss 172, void 3, unresolved 1. **Flag: TOO SHORT (n_days = 7 < 14).**
- 16-leg slips: **16** (20-leg/14-leg/unresolved rows excluded from the tier audit). `full_winners`: **0**.
- Observed 16-leg hit-tier → standard table return matches the published `hedge["16"]` table on **every** slip:

| Hits | Misses | n slips | Observed return x | Published table x | Match |
|---:|---:|---:|---:|---:|---|
| 14 | 2 | 2 | 20 | 20 | yes |
| 13 | 3 | 1 | 8 | 8 | yes |
| 12 | 4 | 2 | 3 | 3 | yes |
| 11 | 5 | 1 | 1 | 1 | yes |
| 10 | 6 | 3 | 0.5 | 0.5 | yes |
| <=9 | >=7 | 7 | 0 | 0 | yes |
| 15 | 1 | 0 | — | 250 | no observation |
| 16 | 0 | 0 | — | 10000 | no observation |

- Realized standard-table gross return on the 16-leg slips: **mean 3.53x** (ROI +253%), **median 0.50x**. It is driven entirely by **two 14/16 slips paying 20x each**; there were zero 15/16 or 16/16 hits. With n_days = 7 this is not evidence of edge.
- Observed app multipliers saved in slip titles (16-leg): 1000, 1000, 2500, 7000, 23768, 13528 → scales 0.10, 0.10, 0.25, 0.70, 2.38, 1.35. Combined with FBQ-010's 7 mapped ledger slips (scales 0.03-1.00): n=13, median 0.10, 54% <= 0.10.
- Actual app multiplier was not saved for most slips; the ledger's `standard_table_return_x` is the unadjusted table value, not the live payout.

## 2. Method

**Panels (leak-free, season walk-forward).**
- NBA: `fs_nba_base.parquet` main line per `gid/pid/stat`, `p_over = nv_over`, `hit = over`. Seasons 2023-24 (423 games/153 dates), 2024-25 (439/162), 2025-26 (435/161).
- NFL: `fs_nfl_contracts_features.parquet`, `modal == True` main lines, no-vig `p_over = (1/over_dec)/(1/over_dec+1/under_dec)`, `hit = y`. Seasons 2023 (173/46), 2024 (193/51), 2025 (195/48).
- Nov 28-29 excluded (none present in these historical panels).
- Folds: **F1** test 2024-25 NBA / 2024 NFL (train 2023-24 / 2023); **F2** test 2025-26 NBA / 2025 NFL (train 2023-24+2024-25 / 2023+2024). Pooled F1, F2 and ALL also reported.

**Slates.** A single date in these panels has only 1-6 NBA games (mean 2.7) and <=10 NFL games, so a same-day 16-distinct-game slip cannot be built. A slate is therefore a **disjoint chronological block of >=16 games** within a sport-season. This is the smallest leak-free slate that supports A0/A1 cross-game legs; it is a proxy for a real single-day Dabble slip (stated limitation).

**Constructions per slate** (deterministic rule + **200 fixed-seed random draws**, seed 16016):
- `A0_ind_50`: 16 legs from 16 distinct games, closest to 50/50, favorite side.
- `A1_ind_top`: 16 legs from 16 distinct games, highest favorite-side probability.
- `A2_m_OO/UU` (m in 2,4,6,8): m same-player 2-leg main-line cores (two stats, same gid/pid) both over or both under, from distinct games, + `16-2m` independent legs from unused games.
- `A3_m_OO/UU` (m in 2,4,6,8): m same-game different-player 2-leg pairs, both over or both under, + `16-2m` independent legs.
- SLQ-008 walk-forward shrinkage: gamma fit on training seasons only (loss `p_side^gamma`), then checked OOS.

**Payouts and break-even.** Hedge 16-leg table by misses: `{0:10000, 1:250, 2:20, 3:8, 4:3, 5:1, 6:0.5}`. `E_table = E[payout(S)]`; `EV(M) = M * E_table - 1`; exact break-even `M* = 1 / E_table`. All-In 16-leg has no published tier (table stops at 12 legs = 1500x): baseline 1500x, with 10000x top-tier sensitivity. M grid `{0.25, 0.40, 0.55, 0.70, 0.85, 1.00}`.

**Inference.** Slate-clustered bootstrap (B=1000) over the disjoint chronological blocks, 95% percentile CIs; one-sided p for Hedge `EV(M=1) <= 0`; BH and Holm over **all 18 constructions x 7 slices = 126 tests**.

**SLQ-008 gamma check.** Fitted `gamma`: NBA F1 0.985, NBA F2 0.985, NFL F1 0.968, NFL F2 0.974. Test-seed calibration: NBA mean `p_side` 0.548 vs hit 0.553 (raw gap -0.50pp; gamma gap ~0.0pp); NFL F2 0.527 vs 0.545 (raw -1.79pp; gamma -0.91pp). On these no-vig main-line panels the leg model is already nearly calibrated, so shrinkage changes little and selection rankings are unchanged (monotone map).

## 3. Slice metadata (date_min/date_max/n_days/n)

`n` = 16-leg slips evaluated per construction (1 deterministic + 200 random draws per slate).

| Slice | date_min | date_max | n_days | n_slates | n slips per construction | flag |
|---|---|---|---:|---:|---:|---|
| NBA_F1 (test 2024-25) | 2024-10-22 | 2025-04-13 | 162 | 27 | 5,427 | OK |
| NBA_F2 (test 2025-26) | 2025-10-21 | 2026-04-12 | 161 | 27 | 5,427 | OK |
| NFL_F1 (test 2024) | 2024-09-05 | 2025-01-05 | 51 | 12 | 2,412 | OK |
| NFL_F2 (test 2025) | 2025-09-04 | 2026-01-04 | 48 | 12 | 2,412 | OK |
| POOLED_F1 | 2024-09-05 | 2025-04-13 | 183 | 39 | 7,839 | OK |
| POOLED_F2 | 2025-09-04 | 2026-04-12 | 181 | 39 | 7,839 | OK |
| POOLED_ALL | 2024-09-05 | 2026-04-12 | 364 | 78 | 15,678 | OK |

Real Dabble ledger slice: 2026-10-21 to 2026-11-02, n_days = 7 → **TOO SHORT**.

## 4. OOS hit-tier distributions and Hedge EV/M* (POOLED_ALL, 78 slates)

| Construction | P(S=13) | P(S=14) | P(S=15) | P(S=16) | E_table | M* [95% CI] | Hedge EV M=1 | BH q |
|---|---:|---:|---:|---:|---:|---|---:|---:|
| A0_ind_50 | 0.00950 | 0.00179 | 0.00045 | 0.00006 | 1.071 | 0.934 [0.413, 2.651] | +0.071 | 1.000 |
| A1_ind_top | 0.10811 | 0.06404 | 0.03023 | 0.00032 | 13.975 | **0.072 [0.038, 0.281]** | +12.975 | 0.000 |
| A2_m2_OO | 0.00925 | 0.00185 | 0.00051 | 0.00000 | 0.448 | 2.234 [1.866, 2.697] | -0.552 | 1.000 |
| A2_m2_UU | 0.01231 | 0.00223 | 0.00013 | 0.00006 | 1.048 | 0.954 [0.426, 2.661] | +0.048 | 1.000 |
| A2_m4_OO | 0.00925 | 0.00210 | 0.00026 | 0.00000 | 0.374 | 2.676 [2.293, 3.131] | -0.626 | 1.000 |
| A2_m4_UU | 0.01384 | 0.00376 | 0.00089 | 0.00013 | 1.941 | 0.515 [0.258, 1.605] | +0.941 | 1.000 |
| A2_m6_OO | 0.00989 | 0.00242 | 0.00070 | 0.00000 | 0.497 | 2.011 [1.636, 2.508] | -0.503 | 1.000 |
| A2_m6_UU | 0.01754 | 0.00440 | 0.00064 | 0.00019 | 2.584 | 0.387 [0.195, 1.546] | +1.584 | 0.655 |
| A2_m8_OO | 0.00963 | 0.00300 | 0.00032 | 0.00000 | 0.404 | 2.474 [1.953, 3.155] | -0.596 | 1.000 |
| A2_m8_UU | 0.02315 | 0.00740 | 0.00172 | 0.00019 | 2.987 | 0.335 [0.179, 0.915] | +1.987 | 0.216 |
| A3_m2_OO | 0.00651 | 0.00166 | 0.00032 | 0.00000 | 0.352 | 2.838 [2.328, 3.446] | -0.648 | 1.000 |
| A3_m2_UU | 0.00963 | 0.00249 | 0.00038 | 0.00000 | 0.468 | 2.138 [1.812, 2.521] | -0.532 | 1.000 |
| A3_m4_OO | 0.00523 | 0.00102 | 0.00000 | 0.00000 | 0.219 | 4.572 [4.124, 5.111] | -0.781 | 1.000 |
| A3_m4_UU | 0.01244 | 0.00344 | 0.00089 | 0.00006 | 1.300 | 0.769 [0.374, 1.798] | +0.300 | 1.000 |
| A3_m6_OO | 0.00459 | 0.00083 | 0.00013 | 0.00000 | 0.220 | 4.552 [3.570, 5.747] | -0.780 | 1.000 |
| A3_m6_UU | 0.01722 | 0.00466 | 0.00019 | 0.00006 | 1.225 | 0.816 [0.394, 1.868] | +0.225 | 1.000 |
| A3_m8_OO | 0.00287 | 0.00057 | 0.00013 | 0.00000 | 0.187 | 5.355 [3.952, 7.350] | -0.813 | 1.000 |
| A3_m8_UU | 0.01939 | 0.00472 | 0.00102 | 0.00006 | 1.497 | 0.668 [0.348, 1.400] | +0.497 | 1.000 |

**Key tier facts.** Across every correlated construction, `P(S=16)` is **~0.0000-0.0003** — the 10000x top tier barely moves (e.g. `A2_m8_UU` +0.0002 in Pooled ALL, CI lower bound 0). Correlation shifts mass mainly into `S=13` and below, not into the 15/16 tiers. Hedge EV gains for `UU` variants (M* 0.34-0.52) come from higher marginal under hit rate plus fat tails, and none survive BH except `A1_ind_top`.

**Per-fold M* for key constructions** (Hedge EV at M=1 in parentheses):

| Slice | A0_ind_50 | A1_ind_top | A2_m8_OO | A2_m8_UU |
|---|---|---|---|---|
| NBA_F1 | 2.679 (-0.63) | 0.045 (+21.20), q<0.001 | 2.850 (-0.65) | 0.371 (+1.70), q=1.0 |
| NBA_F2 | 0.443 (+1.26), q=1.0 | 0.062 (+15.13), q<0.001 | 3.340 (-0.70) | 0.220 (+3.54), q=1.0 |
| NFL_F1 | 1.990 (-0.50) | 0.318 (+2.14), q=0.021 | 2.004 (-0.50) | 0.794 (+0.26), q=1.0 |
| NFL_F2 | 1.845 (-0.46) | 0.681 (+0.47), q=1.0 | 1.504 (-0.34) | 0.534 (+0.87), q=0.655 |
| POOLED_F1 | 2.421 (-0.59) | 0.061 (+15.33), q<0.001 | 2.523 (-0.60) | 0.443 (+1.26), q=1.0 |
| POOLED_F2 | 0.579 (+0.73), q=1.0 | 0.086 (+10.62), q<0.001 | 2.428 (-0.59) | 0.269 (+2.72), q=0.457 |
| POOLED_ALL | 0.934 (+0.07), q=1.0 | 0.072 (+12.97), q<0.001 | 2.474 (-0.60) | 0.335 (+1.99), q=0.216 |

**M-sweep for POOLED_ALL EV(M):** `A1_ind_top` EV is +2.49 at M=0.25, +4.59 at 0.40, +6.69 at 0.55, +8.78 at 0.70, +10.88 at 0.85, +12.97 at 1.00 (zero-cross at M* = 0.072). `A0_ind_50` stays negative until M=0.85 and reaches only +0.07 at M=1.00. `A2_m8_UU` reaches zero at M=0.335 and `A2_m4_OO` at M=2.676. All 40/126 variant-slice tests have M* < 1, but only 6 tests pass BH<=0.05 (all `A1_ind_top`) and 5 pass Holm (all `A1_ind_top`, q<0.001 / min p<0.001).

**All-In (1500x baseline).** Pooled EV at M=1: `A0` -0.90, `A1` -0.52 (NBA F2 +0.38), `A2_m8_UU` -0.71, all other correlated variants -0.9 to -1.0. Break-even M* All-In is 2.09 for `A1_ind_top` and 3.5-10.5 for others (at 10000x top-tier sensitivity All-In is still negative except `A1` NBA F2). Correlation raises `P(S=16)` by at most ~0.0003, which is insufficient to make All-In positive at 1500x.

**Correlation effect vs independence counterfactual** (`dE = actual E_table - same-marginal independence E_table`, POOLED_ALL):
- `A2_m4_OO` dE = -0.12 (CI [-0.18,-0.05]); `A2_m8_OO` dE = -0.08 (CI [-0.16,+0.03]); `A2_m2_OO` -0.06. Same-game `A3_m8_OO` dE = -0.17.
- `A2_m4_UU` dE = +1.37 (CI [+0.03,+3.29]); `A2_m8_UU` dE = +2.34 (CI [+0.36,+4.72]). This is confounded with NBA under-side realized hit rate 52.3% vs no-vig under prob 50.6% (panel `hit_over` 47.7% vs no-vig `p_over` 49.4%).
- `A1_ind_top` cross-game legs are independent by design; its realized dE = -11.84 (CI [-22.62,+2.64], includes 0), consistent with tail sampling noise; in NFL_F2 dE = -8.64 (CI [-10.47,-6.71]) reflects small-sample tail under-hit of the selected favorite legs.

## 5. Matched-$1 head-to-head: Dabble 16-leg Hedge vs FBQ-190 2-leg Kalshi cores

Definition: $1 flat stake per slate on each side. Kalshi: equal-$ across all same-player 2-leg cores (OO and UU) in the slate, contract cost `prod_p / H` plus exact cent-rounded fee (maker 0.0175, taker 0.07), return `hit / cost - 1`. P(zero-return month) = fraction of calendar months with mean slate return <= 0. log-wealth = mean `log(1 + r/100)` for a flat $1 stake on a $100 bankroll; final bankroll = `100 * prod(1 + r/100)`. Kalshi prices are **no-vig consensus proxies** (forward real-ask data only from Oct 21 2026), so proxy results cannot certify live EDGE without executable quotes.

**POOLED_ALL (78 slates)**

| Strategy | ROI per $1 | Sharpe/slate | P(zero-return month) | log-wealth/slate | Final bankroll from <redacted> | ruin slates |
|---|---:|---:|---:|---:|---:|---:|
| Dabble A0 M=1.00 | -0.647 | -0.84 | 0.94 | -0.0065 | 60.1 | 56 |
| Dabble A1 M=1.00 | +11.795 | 0.246 | 0.00 | +0.0689 | 21,628.8 | 9 |
| Dabble A1 M=0.70 | +7.956 | 0.237 | 0.12 | +0.0508 | 5,250.4 | 9 |
| Dabble A1 M=0.40 | +4.118 | 0.214 | 0.44 | +0.0294 | 989.0 | 9 |
| Dabble A1 M=0.25 | +2.199 | 0.183 | 0.56 | +0.0167 | 367.7 | 9 |
| Kalshi 2-leg H=0.65 maker | -0.221 | -2.95 | 1.00 | -0.0022 | 84.1 | — |
| Kalshi 2-leg H=0.80 maker | -0.047 | -0.52 | 0.75 | -0.0005 | 96.4 | — |
| Kalshi 2-leg H=0.90 maker | +0.068 | 0.66 | 0.31 | +0.0007 | 105.4 | — |
| Kalshi 2-leg H=0.95 maker | +0.125 | 1.152 | 0.00 | +0.0012 | 110.2 | — |
| Kalshi 2-leg H=0.95 taker | +0.085 | 0.815 | 0.06 | +0.0008 | 106.8 | — |

Per-fold Kalshi maker H=0.95: NBA_F1 +5.4% (Sharpe 1.89, P0m 0.0), NBA_F2 +6.5% (1.73, 0.0), NFL_F1 +26.4% (3.48, 0.0), NFL_F2 +27.9% (5.48, 0.0). Dabble A1 at M=1: NBA_F1 +2100% (Sharpe 0.32, P0m 0.14), NBA_F2 +1191% (0.25, 0.14), NFL_F1 +217% (0.71, 0.0), NFL_F2 +46% (0.20, 0.25); at M=0.25 NFL_F1 is -20.8% and NFL_F2 -63.5%. Full grids for all 18 variants x 6 M and all 7 H maker/taker are in the JSON.

**Reading:** At the unreduced table, Dabble `A1_ind_top` has much higher ROI and log-wealth than Kalshi cores but lower Sharpe and higher ruin/months-negative counts (single large payouts on a small slate count). At the observed live scale range (~0.03-0.10), Dabble `A1` crosses below zero near M*=0.072 pooled; Kalshi H=0.95 remains positive (proxy). Kalshi proxy H=0.90-0.95 is the only side with smooth, non-ruin returns, and still depends on executable Kalshi quotes.

## 6. Canonical OOS ticket summaries: frozen_evaluator + blind_recompute

Canonical ticket table: one row per slate x construction (deterministic 16-leg slip), pooled OOS seasons (2024-25 + 2025-26 NBA, 2024 + 2025 NFL). Outcome = 1 if the slip achieved `S >= 13` (pays 8x+ in the Hedge table); `p_model = p_market =` independence Poisson-binomial `P(S>=13)` from the slip's leg no-vig probabilities. **This is a binary hit-tier calibration check, not the Dabble Hedge tier EV** (tier EV is in sections 4-5).

| Table | n | hit_rate | Brier | log-loss | ROI post-fee (binary) | blind_recompute |
|---|---:|---:|---:|---:|---:|---|
| Primary (`A1_ind_top`) | 78 | 0.2051 | 0.15756 | 0.49425 | +0.0857 (boot95 [-0.384, +0.634]) | **PROMOTE_OK** |
| All variants | 1,404 | 0.0598 | 0.05330 | 0.20674 | -0.1226 | **PROMOTE_OK** |

Raw prediction CSVs were deleted after the evaluator and blind-recompute runs; only compact eval/claims JSONs remain. `frozen_evaluator.py`, `blind_recompute.py`, and `experiment_log.jsonl` were not hand-edited; evaluator ran with `--no-log`.

## 7. Caveats / what cannot be certified

1. **Live multiplier unverified.** All `M*` values assume the full static 10000x table. Observed real Dabble app scales cluster near 0.03-0.10 (median 0.10; high-prob slips 0.03-0.10). Live quote capture is required for any EDGE claim.
2. **Real ledger is TOO SHORT** (7 dates < 14) and saves the actual app multiplier for few slips; realized +253% table ROI is two lucky 14/16 slips.
3. **Slate proxy.** Panels contain only 1-6 NBA games/date, so cross-game 16-leg slips are built on 16-game chronological blocks, not single-day slates.
4. **All-In 16-leg table** is not published (cap 12 legs); 1500x baseline is an assumption, 10000x sensitivity reported.
5. **Kalshi comparison uses proxy no-vig prices** with assumed haircut H; real RFQ/ticket data exists only from Oct 21 2026 onward, so proxy results cannot certify live EDGE without executable Kalshi quotes.
6. **UU lift is partly marginal bias**: NBA over-side realizes 47.7% vs no-vig 49.4%; under-side legs hit 52.3%. This is not evidence of a durable construction edge.
7. Gamma fits are ~0.97-0.99, so SLQ-008 shrinkage is negligible on these no-vig panels; this contrasts with archived overconfident leg-model logs and limits direct transfer.

## 8. Artifacts

- `slq016_dabble_16leg_hedge_correlated_core_opt.py` — full study script (reproducible, seed 16016).
- `slq016_dabble_16leg_hedge_correlated_core_opt.json` — all metrics, CIs, grids, audit, verdict.
- `slq016_eval_primary.json`, `slq016_eval_all_variants.json` — frozen_evaluator outputs.
- `slq016_claims_primary.json`, `slq016_claims_all_variants.json` — blind_recompute claim inputs.
- `slq016_blind_recompute_primary.json`, `slq016_blind_recompute_all_variants.json` — blind_recompute outputs (PROMOTE_OK arithmetic gate only, not EDGE).
- 5-point entry appended to `MASTER_FINDINGS.md`.
