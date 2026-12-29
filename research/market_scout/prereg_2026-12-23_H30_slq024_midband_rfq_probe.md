# Preregistration H30 (BP-56): Live Zero-Spend RFQ Maker Correlation Pricing on SLQ-024 Mid-Band NBA Same-Player NO Clusters

Preregistered Dec 23 2026 6:08 PM PT by Kalshi Market Scout **BEFORE** any mid-band (`0.45–0.65`) NBA same-player NO RFQ probes exist.

## 1. Question
When Bet Placer queries live Kalshi combo RFQs (zero-spend, quote-only, delete after 10–12s) on SLQ-024 / FBQ-308 / FBQ-310's **actual study band (`side_ask in [0.45, 0.65]`)**, do competing Kalshi makers absorb `alpha_corr <= 0.25` (keeping SLQ-024 inside its feasible compounding frontier), or do they price correlation at `alpha_corr >= 0.75` (killing the strategy just like FBQ-190)?

## 2. Exact Probe Design (BP-56, zero-spend, n = 12 single-core + 2 stacked)
All legs must be **NO** side with live `side_ask` strictly in **[0.45, 0.65]** (every single leg checked; reject any leg outside `[0.45, 0.65]`), pregame NBA same-player prop markets, distinct players across games:
- **Group A (n = 4):** 2-leg `pts+tpm` NO (`KXNBAPTS` NO + `KXNBA3PT` NO), target `p_post in [0.20, 0.42]`.
- **Group B (n = 4):** 3-leg `pts+reb+tpm` NO (`KXNBAPTS` + `KXNBAREB` + `KXNBA3PT`), target `p_post in [0.09, 0.27]`.
- **Group C (n = 4):** 4-leg `pts+reb+ast+tpm` NO (`KXNBAPTS` + `KXNBAREB` + `KXNBAAST` + `KXNBA3PT`), target `p_post in [0.04, 0.18]`.
- **Group D (n = 2, optional diagnostic):** C2 cross-game stack = two distinct Group A 2-leg cores combined into a 4-leg combo (tests whether makers apply correlation pricing to stacked cores too).

Log to `research/market_scout/bp56_slq024_midband_rfq_probes.jsonl` using the exact BP-55 schema (including `all_quotes`, `maker_yes_bid_dollars`, `maker_no_bid_dollars`, `side_ask`, `quoted_price`, `fee_dollars`, `all_in_dollars`, `rfq_deleted_status`).

## 3. Primary Estimands & Pre-Committed Decision Rules
For each group, compute median pre-fee `fill_fair_prefee = p_post / best_yask`, median all-in `fill_fair_allin = p_post / all_in_px`, median `alpha_corr_prefee = log(best_yask / p_post) / log(J_ref)` (using FBQ-308/FBQ-190 empirical OOS lift `J_ref`: 2-leg `pts+tpm` UU `J_ref = 1.566`, 3-leg `pts+reb+tpm` UUU `J_ref` from FBQ-308, 4-leg `pts+reb+ast+tpm` UUUU `J_ref` from FBQ-308), and `ybid > p_post` count.

### Kill / Pass Gates (per group)
- **PASS (deployable candidate):** Median `fill_fair_prefee >= h_crit` (SLQ-024 break-even: **0.675** for 2-leg `pts+tpm`, **0.580** for 3-leg `pts+reb+tpm`, **0.479** for 4-leg `pts+reb+ast+tpm`) **AND** median `alpha_corr_prefee <= 0.35` **AND** at least 3/4 probes in the group clear `h_crit`.
- **KILL (dead at live quotes):** Median `fill_fair_prefee < h_crit` **OR** median `alpha_corr_prefee >= 0.75` **OR** <= 1/4 probes clear `h_crit`.
- **INCONCLUSIVE (needs larger n = 12 per group):** Falls between PASS and KILL.

## 4. Hard Limits
Zero spend: every RFQ deleted after polling quotes; verify cash balance unchanged before/after. No live bets until H30 passes.
