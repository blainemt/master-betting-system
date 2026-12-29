# DISC-010: Venue-halt risk in fractional-Kelly sizing ($10 to $1M ladders)

**Verdict: NO EDGE** (no DEPLOYABLE FIX. The only cap the P5 rule selects is the grid floor, it is not halt-specific, and it is not robust across edge scenarios.)

Source: research/discovery/2026-12-27_discovery.md; experiments entry `venue_halt_kelly_drawdown_policy`.
Work dir: research/freebuff_runs/disc010_work/ (prep script, Agent37 sim, summary, raw outputs, all under 10 MB).
Study run: 2026-12-27. No databases were opened. Heavy compute ran on Agent37 (4 jobs, total est. cost about $0.04). Local work was limited to input prep and summaries.

## 1. Question and hypothesis

Does a Poisson venue-halt hazard, added to the compounding simulator, lower median terminal wealth and raise ruin for 250x-1000x ladders more than for singles? If so, is there a stake cap below the current Kelly fraction that maximizes 5th-percentile wealth, robustly across edge scenarios?

**Result:** the direction is opposite for ladders, and halts barely move singles. The cap that maximizes P5 is the smallest in the grid under every edge scenario. It works by betting less, not by hedging halts.

## 2. Data and admissibility

| Pool | Source | Legs | Dates | Admissible (n_days >= 14) |
|---|---|---|---|---|
| NBA consensus_main, 2023-24 | fs_parlay_legs.parquet (real-vig book consensus ask, `hit`) | 49,162 | 152 | yes |
| NBA consensus_main, 2024-25 | same | 50,022 | 161 | yes |
| NBA consensus_main, 2025-26 | same | 47,096 | 159 | yes |
| Kalshi real asks, Dec 2026 | fbq404_work/shadow_sim.parquet | 9,989 | 10 | **no** (forward, descriptive only) |

- Translated_main_fair rows (synthetic ask == fair) were excluded and never used for ROI or EDGE claims.
- Nov 28-29 were excluded, following the FBQ-303 convention. Nothing was fitted on them.
- The leg `date` key was used as pre-built. No raw UTC `[:10]` slicing was done here. The ET basis of that key was not re-verified.
- Realized hit minus ask on the consensus pool is about **-3.4 pp in every season**. The REAL scenario is therefore the empirically relevant one, and it is negative.
- The Dec-2026 tape is below the 14-date minimum and below the 23k-leg F3 coverage guard. It is reported as inadmissible.
- Maker-priced ROI was not claimed, so the maker adverse-selection simulator was not required.

## 3. Halt hazard (dated events, Bayesian prior)

| Date | State | Event | Class | Verified |
|---|---|---|---|---|
| 2026-06-29 | MI | TRO vs Kalshi sports contracts | halt | **no** (PDF not machine-readable; cited in discovery) |
| 2026-12-14 | MA | SJC upholds injunction barring sports event contracts; stay lifted | halt | **yes** (ABC News, WGBH) |
| 2026-12-02 | NY | Court bars sales to under-21 users | age restriction, not a halt | no (Reuters returned HTTP 401) |
| 2026-12-03 | CA | AG lawsuit | lawsuit, not a halt | no |

- Fit window 2026-01-01 to 2026-11-30 (47.7 weeks), using events before the cut 2026-12-01. Gamma(0.5, 52-week) prior, k=1.
- **Posterior lambda = 0.0150 per week (0.79 per year).**
- Walk-forward test, Dec 1-27 (3.7 weeks): expected 0.056 events, observed 1 (MA). The calibrated hazard underpredicts. Halt rates are weakly identified with two events.
- Grid: lambda in {0, 0.015 (calibrated), 0.05, 0.25 per week (severe, about 13 per year)}, with duration 30 days or permanent. The permanent case is the most adverse. Venue-wide halts have zero observed events, so they are covered only by the severe grid rows.

## 4. Simulator design

Extends the FBQ-303 / FBQ-012 architecture rules with a halt process. Per day, from the real asks:

- **S025, S050:** fractional Kelly singles (0.25x, 0.50x), with a per-day total-stake cap C in {0.5%, 1%, 2%, 5%, 10%, 25%} of bankroll.
- **P8, P10:** fixed-fraction 8-leg and 10-leg ladders (2% and 1% of bankroll), built from legs with ask in [0.45, 0.55]. Payoff is about 256x and 1024x.
- Sizing belief = ask + 2 pp (the claimed edge). Taker fee = cent-ceiling (0.07 p(1-p)). Optional RFQ haircut of 0 or 1c added to cost.
- Edge scenarios on real asks: E0, E1, E2 (true p = ask + e, synthetic Bernoulli with a Gaussian-copula day shock rho = 0.02), E4 (+4 pp, supplementary stress only), and REAL (realized hits of the drawn date).
- Halts: Poisson onset, no new bets while halted. On the onset day the in-flight stake is unwound at a 5% exit haircut.
- Paths: N = 4000, horizon T = 365 days, day draws bootstrapped by slate date. Common random numbers across configs. Ruin = wealth below 10% of start. Results are reported as wealth ratios.
- Baseline (assumed production): 0.25x fractional-Kelly singles, cap 25%, no halt. The current production cap was not in the derived files.

## 5. Results (OOS seasons 2024-25 and 2025-26, haircut 0, cap 25%)

Median terminal log-wealth / P5 terminal wealth ratio / P(ruin, wealth < 0.10):

| Arch | Edge | No halt | Cal. halt, 30d | Cal. halt, permanent | Severe 0.25/wk, permanent |
|---|---|---|---|---|---|
| S025 | E0 | -0.023 / 0.864 / 0.000 | -0.021 / 0.867 / 0.000 | -0.010 / 0.881 / 0.000 | 0.000 / 0.965 / 0.000 |
| S025 | E2 | +0.021 / 0.906 / 0.000 | +0.019 / 0.907 / 0.000 | +0.011 / 0.917 / 0.000 | +0.001 / 0.972 / 0.000 |
| S025 | REAL | -0.088 / 0.818 / 0.000 | -0.083 / 0.823 / 0.000 | -0.055 / 0.836 / 0.000 | -0.002 / 0.958 / 0.000 |
| S050 | E2 | +0.036 / 0.815 / 0.000 | +0.034 / 0.819 / 0.000 | +0.019 / 0.836 / 0.000 | +0.002 / 0.943 / 0.000 |
| P8 | E0 | -4.39 / 0.001 / 0.906 | -4.24 / 0.001 / 0.885 | -2.83 / 0.001 / 0.641 | -0.26 / 0.255 / 0.008 |
| P8 | E2 | -3.08 / 0.001 / 0.808 | -3.03 / 0.002 / 0.784 | -1.86 / 0.003 / 0.556 | -0.24 / 0.274 / 0.007 |
| P8 | REAL | -7.37 / 0.001 / 1.000 | -7.29 / 0.001 / 1.000 | -6.49 / 0.001 / 0.780 | -0.36 / 0.194 / 0.015 |
| P10 | E0 | -2.01 / 0.026 / 0.640 | -2.30 / 0.026 / 0.630 | -1.64 / 0.026 / 0.388 | -0.16 / 0.468 / 0.000 |
| P10 | E2 | -1.81 / 0.026 / 0.528 | -1.76 / 0.026 / 0.522 | -1.33 / 0.026 / 0.321 | -0.15 / 0.475 / 0.000 |

Halt damage, defined as the paired change in mean terminal log-wealth versus no halt. Season-clustered 95% CI over OOS seasons, base cap:

- **Singles, calibrated halt (30d):** E0 +0.0011 [0.0006, 0.0017]; E1 -0.0002 [-0.0004, 0.0000]; E2 -0.0014 [-0.0023, -0.0005]; REAL +0.0048 [0.0024, 0.0073]. Negligible.
- **Singles, severe permanent:** E2 -0.0174 [-0.0281, -0.0067]; E4 -0.058 [-0.092, -0.024]; E0 +0.0225 [0.010, 0.035]. Costs about 1.7% log-wealth only when the edge is positive.
- **Ladders, calibrated halt (30d):** E2 P8 +0.178 [0.169, 0.187]; E0 P8 +0.240. The halt improves ladder wealth by cutting exposure to a negative- or zero-drift ladder.

## 6. Cap selection (walk-forward, pre-registered)

- Selection rule: maximize P5 terminal wealth on 2023-24, then evaluate on 2024-25 and 2025-26.
- **Result:** the selected cap is 0.5% (the grid floor) for every edge scenario, every halt scenario, and both singles architectures, at haircut 0. The OOS P5 gain over the 25% baseline is positive with season-cluster CIs excluding zero (for example E2 S025 cal_perm +0.055 [0.045, 0.065]).
- **Degeneracy:** the P5-maximizing cap bets less, not smarter. It cuts OOS mean terminal log-wealth at E2 from +0.019 to +0.006 (S025), and at E4 from +0.062 to +0.020. The growth-optimal cap is 0.5% at E0, E1, and REAL, but 5% (S025) and 10% (S050) at E2 and E4. No single cap is robust for both criteria.
- Halts do not change the P5-optimal cap. The cap benefit does not depend on the halt process.
- Caps at or above 10% never bind, because Kelly stakes are small. The effective grid is 0.5%, 1%, 2%, and 5%.
- At 1c RFQ haircut, +2 pp belief no longer clears fee plus haircut. Singles place zero bets (log-wealth exactly 0), and the cap tie-break defaults to 25%. The singles program does not survive the haircut.

## 7. Statistics and multiple testing

- Halt-damage family: 4,320 admissible tests (3 seasons x 2 haircuts x 5 edges x 4 archs x 6 caps x 6 halt scenarios). Path-level p-values: BH q <= 0.05 for 3,024 tests, Holm <= 0.05 for 2,900.
- **Caveat:** path-level standard errors reflect Monte Carlo precision (N = 4000), not between-season uncertainty. These counts are not the inferential basis. The inferential basis is the season-clustered CIs, which rest on only three seasons and are coarse.
- Ruin is uninformative for singles (zero in every cell), because their per-day stake is small. The ladder-ruin comparison is valid only in direction.

## 8. Fee and RFQ haircut survival

- Taker fee with cent ceiling absorbs most of the +2 pp belief at mid-prices (median fee 2c). Only 0.04% of legs have positive Kelly under the belief. Singles are fee-gated.
- At a 1c haircut, singles place no bets. Ladders are unaffected by Kelly, but they remain volatile with EV at or below zero.
- Dec-2026 Kalshi forward (10 dates, inadmissible): descriptive only. Kalshi asks are more dispersed, and realized outcomes were negative for singles (REAL mean log-wealth -2.99 at 25% cap) and for ladders (-7.37). Not used for verdict.

## 9. Verdict criteria

DEPLOYABLE FIX requires a halt-aware cap that is robust across edge scenarios and beats the baseline out of sample. Evaluation:

1. Cap robust across E0, E1, E2 (and REAL): **met only trivially** (grid floor). Not halt-specific, and it costs growth at E2 and E4.
2. OOS P5 gain with season-cluster CI > 0: **met**, but by betting less.
3. Growth-optimal cap consistent across edges: **not met** (0.5% at E0/E1/REAL, 5-10% at E2/E4).
4. Halt-specific benefit (halt changes the optimal cap or cuts ladder ruin in a way a cap fixes): **not met**. Halts cut ladder ruin (for example P8 E0 0.906 to 0.641 at calibrated permanent halt), but the same benefit comes from reduced exposure, and they do not change the optimal cap.
5. Survives a 1c haircut: **not met** (singles have no trades).

No EDGE is established. The halt hypothesis is rejected in direction for 250x-1000x ladders. Halts have negligible impact on singles at the calibrated hazard.

## 10. Limitations and open items

- Halt hazard is weakly identified: two halt-class events in 2026, one of which (MI) is unverified. The venue-wide hazard is unobserved, and the grid is a sensitivity, not an estimate.
- Only NBA consensus data are in the derived pools. Other sports are not covered.
- The sizing belief is fixed at +2 pp. A belief fit on training data was not tested.
- Within-day correlation rho = 0.02 is assumed, not estimated.
- Cent-ceiling taker fee is modelled. Maker fees and fill risk are not modelled, and no maker claims are made.
- The production baseline (0.25x, 25% cap) is an assumption. The current production cap is not in the derived files.
- Season-level inference uses three clusters, which is coarse.
- Ruin is defined as wealth below 10% of start, not below $1.
- Memory note: MemAvailable was about 2.4 GiB at the end of the run, below the 3 GiB control-plane guard. Local work was light and no new heavy local jobs were started.
- Not verified: NY (Reuters HTTP 401), CA (not fetched), MI (PDF unreadable). WA and OH rulings listed in the experiments file had no dates and were excluded.

## 11. Files

- disc010_work/prep_disc010_inputs.py (input prep, local)
- disc010_work/agent37_in/disc010_sim.py (Agent37 sim)
- disc010_work/jobs.json, disc010_work/agent37_run.log, disc010_work/agent37_out/ (raw job outputs)
- disc010_work/summarize_disc010.py, disc010_work/summary.json (walk-forward, BH/Holm, CIs)
- disc010_work/agent37_in/halt_events.json, pool_meta.json (hazard and pool metadata)

No git commit or push. No existing tracked report was overwritten. No live process, recorder, or port was touched. No bets were placed.
