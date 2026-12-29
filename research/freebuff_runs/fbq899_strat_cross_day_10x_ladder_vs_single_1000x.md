# FBQ-899 — Three-day 10x->100x->1000x rollover ladder vs one-day 1000x combo (fees, RFQ haircut, Monte Carlo)

Research only. No bets, no RFQs, no trading API calls, no DB writes, no live/model changes, no git push. Read-only shared inputs; new files only inside `research/freebuff_runs/`. ET slate dates (`game_start_utc` -> America/New_York). Cutoff `slate_date <= 2026-12-27` (latest settled ET date in `results.jsonl`; Dec-28 games were still live/unsettled at run time).
Generated: 2026-12-28T23:56:54.422946+00:00

## Verdict — NO EDGE

- **Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`). Confidence: high against EDGE (all OOS fee-adjusted real-ask ROI cells negative; test window 14 ET dates < 15-date gate; single 1000x net multiple capped ~91x by $0.01 ceil fee; ladder P(1000x) > 0 but haircut-contingent and still negative EV)
- **Strongest counterargument first:** Three RFQ haircuts and three fee events should bury the ladder, and both architectures are negative EV absent edge. The data confirm the negative EV, and they also expose a structural fee-floor obstacle for the one-day combo: under the exact per-contract ceil taker fee any ticket priced <=~0.14 pays $0.01/contract, so a one-day 1000x combo (train product ask ~0.00116, k=9) has all-in cost C~0.01116 and nets at most ~89.6x; because C=A+0.01>0.01, net 1000x is impossible for the single combo in every per-contract-ceiling MC cell (P(net 1000x)=0), while batched-order fee sensitivity gives single P(1000x)=2.47e-04 vs ladder 1.56e-04. A three-day ladder of ~10x stage tickets (gross ask ~0.10) pays the same 1c fee on a ~10c contract and can reach net 1000x when per-stage cost <=0.10; under the per-contract ceiling fee it dominates the single ticket on P(1000x) and EV at h=0 (single EV is always ≈0.10, ROI ≈-90%), but that dominance is an artifact of the 1c-per-contract floor: under batched-order fees the single ticket beats the ladder k=3 on both P(1000x) (2.47e-04 vs 1.56e-04) and EV (0.8487 vs 0.7318) at h=0. Under the ceiling fee the ladder P(1000x) at the SLQ-086 shrunk h=0.2507 falls to 4.0e-06 for k=3 stages (vs 9.9e-05 for net-10x k=4 stages; EV 0.3252 vs 0.2655). SLQ-086 K=2-8 is TOO SHORT (primary n=0), the test window has 14 ET dates (<15), and every OOS real-ask ROI cell is negative; the ladder hypothesis is directionally supported mechanically, but there is no betting edge and DEPLOYABLE_FIX=False.

### Structural fee-floor finding (most important mechanical result)

- Under the exact per-contract ceil taker fee, any ticket priced <=~0.14 pays $0.01/contract, so a single one-day 1000x combo (A~0.001) has C=A+0.01>=0.011 and nets at most 89.6x at the primary k=9 ticket (grid max 100.0x as A->0; under the ceiling fee C>=A+0.01>0.01, so net >100x - let alone net 1000x - is impossible for the single combo). Reaching net 1000x requires a voluntary gross product ask <=~0.0001 (much longer ticket) while the one-cent floor still caps net below 100x. A 3-stage ladder can reach net 1000x with per-stage C<=0.10 (net >=10x/stage, e.g. gross A<=0.09 with the 1c fee). Under a batched-order fee sensitivity (where the 1c floor is amortized across the order) the single combo does pass net 1000x in a small fraction of Monte Carlo paths (~2e-4 at edge0, h=0), unlike the exact per-contract ceiling fee.
- Under the exact per-contract ceil taker fee the one-day 1000x combo cannot reach a net 1000x bankroll multiple: its all-in cost is C=A+0.01, so net = 1/C < 100x strictly (≈89.6x at the primary k=9 ticket A≈0.00116; it approaches 100x only as A→0; numeric grid max 100.0x). The only architecture that can reach the fixed net-1000x target is the staged ladder, and only when each stage's all-in cost is <=0.10 (net >=10x/stage, e.g. gross product ask <=0.09 with the 1c fee). Whether the ladder clears that bar depends on the leg-price distribution and the RFQ haircut; under the batched-order fee sensitivity (amortized 1c floor) the single combo does reach net 1000x in a small fraction of paths (~2e-4 at edge0, h=0) and then has higher P(1000x) and EV than the 3-stage gross ladder, so the ladder's ceiling-fee advantage is contingent on the per-contract 1c floor.

## 1. Data audit and guardrails

- **F3 real-Kalshi panel** (`quote_time_log` latest pregame snapshot per ticker+side, `pregame=true`, `ask_valid=true`, `minutes_to_tip>0`; `game_start_utc` -> ET `slate_date`; settled by `results.jsonl`; core sports; cutoff 2026-12-27): **67,455 settled side-legs / 33,736 tickers / 22 ET dates (2026-12-03..2026-12-27)**; sports {'NBA': 33131, 'NCAAB': 29166, 'NHL': 5158}.
- **Analysis universe** (spread<=0.05, ask 0.05..0.99): 60,654 side-legs; **train** 21,843 legs / 8 ET dates (2026-12-03..2026-12-10); **test** 38,811 legs / 14 ET dates (2026-12-11..2026-12-27); train/test game overlap = 0; Nov 28-29 rows = 0. **Test has 14 ET dates (<15 EDGE gate).**
- **F3 coverage gate (CoS-064 guardrail 2):** quote_time_log 588 files, 3,363,718 raw snapshot rows (parquet metadata); settled joined F3 panel 67,455 side-legs / 33,736 tickers / 22 ET dates (2026-12-03..2026-12-27); `results.jsonl` 34,399 rows (33,925 settled tickers; quote∩results matched tickers 33,736); gate_15_et_dates=True, gate_23k_legs=True -> **PASS**.
- **Historical real-vig panel:** `fs_parlay_legs.parquet`, `price_source=='consensus_main'` only (NBA): 146,287 valid legs / 472 dates / 1284 games; seasons {'2024-25': 50028, '2023-24': 49163, '2025-26': 47096}; `translated_main_fair` rows used = 0 (banned).
- **Guardrails:** exact taker fee `ceil(7*p*(1-p) - 1e-12)/100 dollars per $1-face contract (codebase standard)`; spread <= 0.05; DNP/void excluded (only settled yes/no); ET slate-date joins only (no UTC date slicing); no naive independent product used as SGP *price* baseline; no nth-root smear; **no maker-ROI claim** (taker-only, maker_fill_simulator not invoked; shadow_sim not needed); no SQLite opened; no bets/APIs/secrets; no git-tracked report overwritten.

## 2. Per-leg drag by price band (F3 real Kalshi asks, test window)

Loss per $1-payout contract = `ask - hit + fee`; ROI = `(hit - ask - fee)/ask`. `half_spread=(ask-bid)/2`; `mid=ask-half_spread`.

- **Test overall:** n=38,811, 14 ET dates, 578 games; mean ask 0.5318, hit 0.5222, overpay 0.0095, half-spread 0.0099, fee 0.0144, **ROI -9.31%** (date t -12.09, date-boot95 [-10.94%, -7.99%], game t -10.09).
- **Train overall:** n=21,843, mean ask 0.5280, hit 0.5181, ROI -9.87%.

| band | n | ask | hit | ask-hit | half-spread | fee | ROI | t_date |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 05-10 | 3,160 | 0.076 | 0.068 | 0.0083 | 0.0107 | 0.0100 | -24.64% | -4.03 |
| 10-15 | 4,803 | 0.124 | 0.110 | 0.0138 | 0.0103 | 0.0100 | -20.38% | -6.30 |
| 15-20 | 2,543 | 0.174 | 0.177 | -0.0031 | 0.0101 | 0.0147 | -6.35% | -2.36 |
| 20-25 | 2,613 | 0.219 | 0.199 | 0.0201 | 0.0101 | 0.0200 | -18.18% | -3.82 |
| 25-30 | 2,250 | 0.270 | 0.243 | 0.0266 | 0.0093 | 0.0200 | -17.46% | -6.51 |
| 30-35 | 1,484 | 0.316 | 0.291 | 0.0248 | 0.0093 | 0.0200 | -14.40% | -4.57 |
| 35-40 | 552 | 0.374 | 0.375 | -0.0007 | 0.0087 | 0.0200 | -5.45% | -1.05 |
| 40-45 | 496 | 0.418 | 0.381 | 0.0371 | 0.0083 | 0.0200 | -13.89% | -2.43 |
| 45-50 | 369 | 0.468 | 0.472 | -0.0031 | 0.0068 | 0.0200 | -3.63% | -1.01 |
| 50-55 | 315 | 0.522 | 0.502 | 0.0207 | 0.0062 | 0.0200 | -7.72% | -2.41 |
| 55-60 | 493 | 0.577 | 0.590 | -0.0131 | 0.0071 | 0.0200 | -1.30% | -0.37 |
| 60-65 | 636 | 0.632 | 0.619 | 0.0125 | 0.0084 | 0.0200 | -5.10% | -1.79 |
| 65-70 | 1,054 | 0.684 | 0.669 | 0.0149 | 0.0083 | 0.0200 | -5.07% | -2.98 |
| 70-75 | 2,117 | 0.731 | 0.741 | -0.0096 | 0.0088 | 0.0200 | -1.40% | -1.17 |
| 75-80 | 2,367 | 0.781 | 0.795 | -0.0140 | 0.0096 | 0.0200 | -0.77% | -1.10 |
| 80-85 | 3,495 | 0.827 | 0.810 | 0.0171 | 0.0099 | 0.0146 | -3.80% | -5.62 |
| 85-90 | 3,706 | 0.881 | 0.876 | 0.0056 | 0.0100 | 0.0100 | -1.77% | -5.07 |
| 90-95 | 4,099 | 0.929 | 0.920 | 0.0091 | 0.0104 | 0.0100 | -2.05% | -4.59 |
| 95-100 | 2,612 | 0.976 | 0.969 | 0.0067 | 0.0121 | 0.0100 | -1.72% | -4.35 |

Game-equal weighted pool summaries used by architecture selection (test):

| pool | n | dates | games | ask (gw) | mid (gw) | hit (gw) | ask geom (gw) |
|---|---:|---:|---:|---:|---:|---:|---:|
| mid | 2,865 | 14 | 479 | 0.4765 | 0.4684 | 0.4713 | 0.4662 |
| high | 8,528 | 14 | 558 | 0.9032 | 0.8918 | 0.8947 | 0.9027 |
| all | 38,811 | 14 | 578 | 0.5443 | 0.5335 | 0.5346 | 0.4009 |

## 3. SLQ-086 haircut curve (verified input)

- File: `research/freebuff_runs/slq086_empirical_multileg_rfq_haircut_curve_2_to_8_legs_breakeven_frontier.json` (verified, 11 primary cells / 7 30-min sensitivity cells).
- **Status:** SLQ-086 2-8 leg haircut curve is TOO SHORT (primary <=10 min gate n=0 for K=2-8; 30-min sensitivity n=1 for K=2,5,7; replacement table recommended_for_use=False). Used only as a sensitivity grid; central placeholder h=0.2507 is the SLQ-086 shrunk level.
- Key inputs: SLQ-086 shrunk K=2-8 h=0.25065369013167893, shrunk K=9-12 h=0.25065369013167893, K=13-17 primary mean h=0.4455107240951542, shrunk K=18-28 h=0.23293941431681756, K=29+ mean h=0.25836335664406684, FBQ-706 2-leg exact reference h=0.0249.
- All primary K=2-8 cells TOO SHORT = True; any replacement recommended for use = False. Because the curve cannot pin a point estimate, the Monte Carlo uses the sensitivity grid h ∈ [0.0, 0.0249, 0.05, 0.1, 0.15, 0.2, 0.2507, 0.3] and flags all P(1000x) magnitudes as haircut-contingent.

| K bucket | n (10min) | n_days | h mean | h shrunk | status |
|---|---:|---:|---:|---:|---|
| 2 | 0 | 0 | n/a | 0.2507 | TOO SHORT (n=0) |
| 3 | 0 | 0 | n/a | 0.2507 | TOO SHORT (n=0) |
| 4 | 0 | 0 | n/a | 0.2507 | TOO SHORT (n=0) |
| 5 | 0 | 0 | n/a | 0.2507 | TOO SHORT (n=0) |
| 6 | 0 | 0 | n/a | 0.2507 | TOO SHORT (n=0) |
| 7 | 0 | 0 | n/a | 0.2507 | TOO SHORT (n=0) |
| 8 | 0 | 0 | n/a | 0.2507 | TOO SHORT (n=0) |
| 9-12 | 0 | 0 | n/a | 0.2507 | TOO SHORT (n=0) |
| 13-17 | 2 | 1 | 0.4455 | 0.2831 | TOO SHORT |
| 18-28 | 12 | 4 | 0.2182 | 0.2329 | TOO SHORT |
| 29+ | 14 | 5 | 0.2584 | 0.2584 | TOO SHORT |

## 4. Architecture rule (train-selected, FBQ-880 convention)

- Train game-equal mean asks: mid (35-65c) 0.4717, high (85-95c) 0.9030, all 0.5344.
- Rule: choose k and (km, kh) minimizing `|km*log(ask_mid)+kh*log(ask_high) - log(1/M)|` on train. Primary mix = pure mid (1.0). Fee-compensated net-10x stage builder: smallest k with `C_stage=A+fee(A) <= 0.10`.

| target | mix | k (km/kh) | train A | fee | C | net mult | all-band placebo k |
|---|---|---|---:|---:|---:|---:|---:|
| 10x | 0.00 | 23 (0/23) | 0.09575 | 0.010 | 0.10575 | 9.46x | 4 |
| 10x | 0.50 | 6 (3/3) | 0.07729 | 0.010 | 0.08729 | 11.46x | 4 |
| 10x | 0.75 | 4 (3/1) | 0.09479 | 0.010 | 0.10479 | 9.54x | 4 |
| 10x | 1.00 | 3 (3/0) | 0.10496 | 0.010 | 0.11496 | 8.70x | 4 |
| 1000x | 0.00 | 68 (0/68) | 0.00097 | 0.010 | 0.01097 | 91.14x | 11 |
| 1000x | 0.50 | 17 (8/9) | 0.00098 | 0.010 | 0.01098 | 91.08x | 11 |
| 1000x | 0.75 | 12 (9/3) | 0.00085 | 0.010 | 0.01085 | 92.15x | 11 |
| 1000x | 1.00 | 9 (9/0) | 0.00116 | 0.010 | 0.01116 | 89.63x | 11 |

- **Pre-registered primary cells (pure mid):** single 1000x → k=9 '(9/0)', train A=0.00116, C=0.01116, net cap 89.63x; ladder gross-matched 10x stage → k=3 (3/0), train A=0.10496, C=0.11496, net 8.70x/stage (cum 658.1x); ladder fee-compensated net-10x → k=4 (4/0), train A=0.04951, C=0.05951, net 16.80x/stage (cum 4744.1x).

## 5. Monte Carlo bankroll paths (NumPy, $1 start, integer contracts)

- Paths: 1,000,000 per primary cell (secondary sensitivity 500,000); chunked <512 MB RAM. Start bankroll <redacted>; integer contracts `N=floor(B/C)`; all-in each stage; $1 payout per winning contract. Regimes: `edge0` (p_leg=mid), `f3_posterior` (logistic train calibration + F3 test date-cluster residual posterior), `edge0_ask` (optimistic p_leg=ask).

F3 posterior calibration by band (test window, game-equal weights):

| band | train n | test n | test ask | test mid | test hit | p_cal mean | resid mean | edge vs ask | delta CI95 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| mid | 1,424 | 2,865 | 0.4765 | 0.4684 | 0.4713 | 0.4662 | 0.0052 | -0.0052 | [-0.0040, 0.0124] |
| high | 4,913 | 8,528 | 0.9032 | 0.8918 | 0.8947 | 0.8964 | -0.0018 | -0.0085 | [-0.0101, 0.0073] |
| all | 21,843 | 38,811 | 0.5443 | 0.5335 | 0.5346 | 0.5344 | 0.0001 | -0.0097 | [-0.0018, 0.0016] |

- **Headline (ceiling fee, roll-all, h=0):** single 1000x P(1000x net)=0.00e+00, EV=0.1014, ruin=0.9989; ladder k=3 P(1000x net)=1.07e-04, EV=0.6542, ruin=0.9930; ladder net-10x k=4 P(1000x net)=1.13e-04, EV=0.4503. F3-posterior h=0: single P(1000x)=0.00e+00 EV=0.1005; ladder k=3 P(1000x)=1.01e-04 EV=0.6568. At SLQ-086 shrunk h=0.2507 (F3 posterior): ladder k=3 P(1000x)=4.00e-06 EV=0.3252.

**Primary cells — roll-all (always roll after a win), fee modes:**

Selected h grid; per-contract ceil fee is the guardrail primary; batched-order fee is the FBQ-880 branch-1 sensitivity.

| arch | regime | fee | h | P(all hit) | P(1000x net) | P(100x net) | EV ($ per $1) | ruin P(B<$1) | median B | p95 B |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| single_1000x | edge0 | ceil | 0.0000 | 1.13e-03 | 0.00e+00 | 0.00e+00 | 0.1014 | 0.9989 | 0.005683 | 0.01069 |
| single_1000x | edge0 | ceil | 0.2507 | 1.13e-03 | 0.00e+00 | 0.00e+00 | 0.0974 | 0.9989 | 0.00584 | 0.01118 |
| single_1000x | edge0 | batched | 0.0000 | 1.13e-03 | 2.47e-04 | 1.13e-03 | 0.8487 | 0.9989 | 0.0004936 | 0.001951 |
| single_1000x | edge0 | batched | 0.2507 | 1.13e-03 | 1.26e-04 | 1.12e-03 | 0.6362 | 0.9989 | 0.000647 | 0.002599 |
| single_1000x | f3_posterior | ceil | 0.0000 | 1.12e-03 | 0.00e+00 | 0.00e+00 | 0.1005 | 0.9989 | 0.005631 | 0.0107 |
| single_1000x | f3_posterior | ceil | 0.2507 | 1.12e-03 | 0.00e+00 | 0.00e+00 | 0.0964 | 0.9989 | 0.005819 | 0.01116 |
| single_1000x | f3_posterior | batched | 0.0000 | 1.12e-03 | 2.34e-04 | 1.12e-03 | 0.8185 | 0.9989 | 0.0004935 | 0.001973 |
| single_1000x | f3_posterior | batched | 0.2507 | 1.12e-03 | 1.10e-04 | 1.12e-03 | 0.6136 | 0.9989 | 0.0006613 | 0.002694 |
| single_1000x | edge0_ask | ceil | 0.0000 | 1.25e-03 | 0.00e+00 | 0.00e+00 | 0.1112 | 0.9988 | 0.005599 | 0.01073 |
| single_1000x | edge0_ask | ceil | 0.2507 | 1.25e-03 | 0.00e+00 | 0.00e+00 | 0.1066 | 0.9988 | 0.005783 | 0.01126 |
| single_1000x | edge0_ask | batched | 0.0000 | 1.25e-03 | 2.73e-04 | 1.25e-03 | 0.9131 | 0.9988 | 0.0004959 | 0.002005 |
| single_1000x | edge0_ask | batched | 0.2507 | 1.25e-03 | 1.42e-04 | 1.24e-03 | 0.6844 | 0.9988 | 0.0006643 | 0.002657 |
| ladder_10x_gross | edge0 | ceil | 0.0000 | 1.10e-03 | 1.07e-04 | 1.09e-03 | 0.6542 | 0.9930 | 0.03687 | 0.09563 |
| ladder_10x_gross | edge0 | ceil | 0.2507 | 1.10e-03 | 6.00e-06 | 9.35e-04 | 0.3238 | 0.9924 | 0.04693 | 0.1249 |
| ladder_10x_gross | edge0 | batched | 0.0000 | 1.10e-03 | 1.56e-04 | 1.09e-03 | 0.7318 | 0.9927 | 0.03626 | 0.08762 |
| ladder_10x_gross | edge0 | batched | 0.2507 | 1.10e-03 | 1.10e-05 | 9.68e-04 | 0.3442 | 0.9925 | 0.04541 | 0.1187 |
| ladder_10x_gross | f3_posterior | ceil | 0.0000 | 1.13e-03 | 1.01e-04 | 1.13e-03 | 0.6568 | 0.9929 | 0.0368 | 0.09561 |
| ladder_10x_gross | f3_posterior | ceil | 0.2507 | 1.13e-03 | 4.00e-06 | 9.52e-04 | 0.3252 | 0.9924 | 0.04748 | 0.1261 |
| ladder_10x_gross | f3_posterior | batched | 0.0000 | 1.13e-03 | 1.58e-04 | 1.13e-03 | 0.7342 | 0.9929 | 0.03669 | 0.0874 |
| ladder_10x_gross | f3_posterior | batched | 0.2507 | 1.13e-03 | 8.00e-06 | 9.80e-04 | 0.3451 | 0.9924 | 0.04475 | 0.1177 |
| ladder_10x_gross | edge0_ask | ceil | 0.0000 | 1.28e-03 | 1.21e-04 | 1.27e-03 | 0.7498 | 0.9923 | 0.03682 | 0.09638 |
| ladder_10x_gross | edge0_ask | ceil | 0.2507 | 1.28e-03 | 3.00e-06 | 1.08e-03 | 0.3655 | 0.9916 | 0.048 | 0.1271 |
| ladder_10x_gross | edge0_ask | batched | 0.0000 | 1.28e-03 | 1.74e-04 | 1.28e-03 | 0.8373 | 0.9922 | 0.03705 | 0.08819 |
| ladder_10x_gross | edge0_ask | batched | 0.2507 | 1.28e-03 | 8.00e-06 | 1.12e-03 | 0.3889 | 0.9918 | 0.04495 | 0.1209 |
| ladder_10x_netfees | edge0 | ceil | 0.0000 | 1.14e-04 | 1.13e-04 | 1.14e-04 | 0.4503 | 0.9976 | 0.01888 | 0.04665 |
| ladder_10x_netfees | edge0 | ceil | 0.2507 | 1.14e-04 | 7.60e-05 | 1.14e-04 | 0.2342 | 0.9975 | 0.02351 | 0.05975 |
| ladder_10x_netfees | edge0 | batched | 0.0000 | 1.14e-04 | 1.13e-04 | 1.14e-04 | 0.6647 | 0.9972 | 0.015 | 0.04565 |
| ladder_10x_netfees | edge0 | batched | 0.2507 | 1.14e-04 | 8.50e-05 | 1.14e-04 | 0.2985 | 0.9971 | 0.01996 | 0.05753 |
| ladder_10x_netfees | f3_posterior | ceil | 0.0000 | 1.33e-04 | 1.28e-04 | 1.33e-04 | 0.5185 | 0.9976 | 0.01876 | 0.04688 |
| ladder_10x_netfees | f3_posterior | ceil | 0.2507 | 1.33e-04 | 9.90e-05 | 1.33e-04 | 0.2655 | 0.9974 | 0.02329 | 0.06051 |
| ladder_10x_netfees | f3_posterior | batched | 0.0000 | 1.33e-04 | 1.30e-04 | 1.34e-04 | 0.7489 | 0.9972 | 0.015 | 0.0454 |
| ladder_10x_netfees | f3_posterior | batched | 0.2507 | 1.33e-04 | 1.05e-04 | 1.34e-04 | 0.3333 | 0.9970 | 0.01979 | 0.05789 |
| ladder_10x_netfees | edge0_ask | ceil | 0.0000 | 1.20e-04 | 1.18e-04 | 1.20e-04 | 0.5141 | 0.9974 | 0.01843 | 0.04653 |
| ladder_10x_netfees | edge0_ask | ceil | 0.2507 | 1.20e-04 | 9.60e-05 | 1.20e-04 | 0.2657 | 0.9972 | 0.02325 | 0.06001 |
| ladder_10x_netfees | edge0_ask | batched | 0.0000 | 1.20e-04 | 1.19e-04 | 1.21e-04 | 0.7610 | 0.9970 | 0.01526 | 0.04619 |
| ladder_10x_netfees | edge0_ask | batched | 0.2507 | 1.20e-04 | 1.04e-04 | 1.20e-04 | 0.3384 | 0.9968 | 0.01981 | 0.05796 |

**Stopping-option policies for the ladder (primary gross-matched k=3 mid stage, ceiling fee, h=0 and h=0.2507):**

| arch | regime | h | policy | P(1000x net) | EV ($ per $1) | EV net | ruin P(B<$1) |
|---|---|---:|---|---:|---:|---:|---:|
| ladder_10x_gross | edge0 | 0.0000 | roll_all | 1.07e-04 | 0.6542 | -0.3458 | 0.9930 |
| ladder_10x_gross | edge0 | 0.0000 | stop_after_1 | 0.00e+00 | 0.8658 | -0.1342 | 0.8971 |
| ladder_10x_gross | edge0 | 0.0000 | stop_after_2 | 0.00e+00 | 0.7445 | -0.2555 | 0.9798 |
| ladder_10x_gross | edge0 | 0.0000 | bank_half_each | 0.00e+00 | 0.7809 | -0.2191 | 0.8915 |
| ladder_10x_gross | edge0 | 0.2507 | roll_all | 6.00e-06 | 0.3238 | -0.6762 | 0.9924 |
| ladder_10x_gross | edge0 | 0.2507 | stop_after_1 | 0.00e+00 | 0.6801 | -0.3199 | 0.8971 |
| ladder_10x_gross | edge0 | 0.2507 | stop_after_2 | 0.00e+00 | 0.4627 | -0.5373 | 0.9792 |
| ladder_10x_gross | edge0 | 0.2507 | bank_half_each | 0.00e+00 | 0.5324 | -0.4676 | 0.8910 |
| ladder_10x_gross | f3_posterior | 0.0000 | roll_all | 1.01e-04 | 0.6568 | -0.3432 | 0.9929 |
| ladder_10x_gross | f3_posterior | 0.0000 | stop_after_1 | 0.00e+00 | 0.8707 | -0.1293 | 0.8954 |
| ladder_10x_gross | f3_posterior | 0.0000 | stop_after_2 | 0.00e+00 | 0.7499 | -0.2501 | 0.9793 |
| ladder_10x_gross | f3_posterior | 0.0000 | bank_half_each | 0.00e+00 | 0.7855 | -0.2145 | 0.8897 |
| ladder_10x_gross | f3_posterior | 0.2507 | roll_all | 4.00e-06 | 0.3252 | -0.6748 | 0.9924 |
| ladder_10x_gross | f3_posterior | 0.2507 | stop_after_1 | 0.00e+00 | 0.6834 | -0.3166 | 0.8954 |
| ladder_10x_gross | f3_posterior | 0.2507 | stop_after_2 | 0.00e+00 | 0.4653 | -0.5347 | 0.9789 |
| ladder_10x_gross | f3_posterior | 0.2507 | bank_half_each | 0.00e+00 | 0.5351 | -0.4649 | 0.8893 |
| ladder_10x_netfees | edge0 | 0.0000 | roll_all | 1.13e-04 | 0.4503 | -0.5497 | 0.9976 |
| ladder_10x_netfees | edge0 | 0.0000 | stop_after_1 | 0.00e+00 | 0.7686 | -0.2314 | 0.9518 |
| ladder_10x_netfees | edge0 | 0.0000 | stop_after_2 | 2.00e-06 | 0.6067 | -0.3933 | 0.9931 |
| ladder_10x_netfees | edge0 | 0.0000 | bank_half_each | 4.50e-05 | 0.6469 | -0.3531 | 0.9494 |
| ladder_10x_netfees | edge0 | 0.2507 | roll_all | 7.60e-05 | 0.2342 | -0.7658 | 0.9975 |
| ladder_10x_netfees | edge0 | 0.2507 | stop_after_1 | 0.00e+00 | 0.6128 | -0.3872 | 0.9518 |
| ladder_10x_netfees | edge0 | 0.2507 | stop_after_2 | 0.00e+00 | 0.3880 | -0.6120 | 0.9927 |
| ladder_10x_netfees | edge0 | 0.2507 | bank_half_each | 1.00e-05 | 0.4587 | -0.5413 | 0.9492 |
| ladder_10x_netfees | f3_posterior | 0.0000 | roll_all | 1.28e-04 | 0.5185 | -0.4815 | 0.9976 |
| ladder_10x_netfees | f3_posterior | 0.0000 | stop_after_1 | 0.00e+00 | 0.7738 | -0.2262 | 0.9510 |
| ladder_10x_netfees | f3_posterior | 0.0000 | stop_after_2 | 1.00e-06 | 0.6236 | -0.3764 | 0.9930 |
| ladder_10x_netfees | f3_posterior | 0.0000 | bank_half_each | 5.20e-05 | 0.6706 | -0.3294 | 0.9487 |
| ladder_10x_netfees | f3_posterior | 0.2507 | roll_all | 9.90e-05 | 0.2655 | -0.7345 | 0.9974 |
| ladder_10x_netfees | f3_posterior | 0.2507 | stop_after_1 | 0.00e+00 | 0.6165 | -0.3835 | 0.9510 |
| ladder_10x_netfees | f3_posterior | 0.2507 | stop_after_2 | 0.00e+00 | 0.3973 | -0.6027 | 0.9928 |
| ladder_10x_netfees | f3_posterior | 0.2507 | bank_half_each | 4.00e-06 | 0.4706 | -0.5294 | 0.9485 |

**Haircut sensitivity (ceiling fee, roll-all; P(1000x net) / EV / ruin by h):**

| arch | regime | h=0.0000 | h=0.0249 | h=0.0500 | h=0.1000 | h=0.1500 | h=0.2000 | h=0.2507 | h=0.3000 |
|---|---|---|---|---|---|---|---|---|---|
| single_1000x | edge0 | 0.00e+00 / 0.101 / 1.00 | 0.00e+00 / 0.101 / 1.00 | 0.00e+00 / 0.101 / 1.00 | 0.00e+00 / 0.100 / 1.00 | 0.00e+00 / 0.099 / 1.00 | 0.00e+00 / 0.098 / 1.00 | 0.00e+00 / 0.097 / 1.00 | 0.00e+00 / 0.096 / 1.00 |
| single_1000x | f3_posterior | 0.00e+00 / 0.101 / 1.00 | 0.00e+00 / 0.100 / 1.00 | 0.00e+00 / 0.100 / 1.00 | 0.00e+00 / 0.099 / 1.00 | 0.00e+00 / 0.098 / 1.00 | 0.00e+00 / 0.097 / 1.00 | 0.00e+00 / 0.096 / 1.00 | 0.00e+00 / 0.095 / 1.00 |
| ladder_10x_gross | edge0 | 1.07e-04 / 0.654 / 0.99 | 8.30e-05 / 0.615 / 0.99 | 6.50e-05 / 0.576 / 0.99 | 3.50e-05 / 0.503 / 0.99 | 1.70e-05 / 0.436 / 0.99 | 1.20e-05 / 0.377 / 0.99 | 6.00e-06 / 0.324 / 0.99 | 1.00e-06 / 0.281 / 0.99 |
| ladder_10x_gross | f3_posterior | 1.01e-04 / 0.657 / 0.99 | 8.20e-05 / 0.617 / 0.99 | 7.00e-05 / 0.577 / 0.99 | 4.20e-05 / 0.504 / 0.99 | 1.60e-05 / 0.438 / 0.99 | 9.00e-06 / 0.378 / 0.99 | 4.00e-06 / 0.325 / 0.99 | 3.00e-06 / 0.281 / 0.99 |
| ladder_10x_netfees | edge0 | 1.13e-04 / 0.450 / 1.00 | 1.11e-04 / 0.426 / 1.00 | 1.09e-04 / 0.400 / 1.00 | 1.02e-04 / 0.353 / 1.00 | 9.60e-05 / 0.310 / 1.00 | 8.70e-05 / 0.271 / 1.00 | 7.60e-05 / 0.234 / 1.00 | 7.00e-05 / 0.202 / 1.00 |
| ladder_10x_netfees | f3_posterior | 1.28e-04 / 0.519 / 1.00 | 1.28e-04 / 0.489 / 1.00 | 1.27e-04 / 0.459 / 1.00 | 1.26e-04 / 0.404 / 1.00 | 1.21e-04 / 0.354 / 1.00 | 1.09e-04 / 0.308 / 1.00 | 9.90e-05 / 0.266 / 1.00 | 8.10e-05 / 0.228 / 1.00 |

**Price-matched placebo and mix sensitivity (roll-all, ceiling fee, key h):**

| arch | mix | regime | h | k | P(all hit) | P(1000x net) | EV | ruin |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| ladder_10x_gross | 0.00 | edge0 | 0.0000 | 23 | 3.20e-04 | 3.60e-05 | 0.3038 | 0.9971 |
| ladder_10x_gross | 0.00 | edge0 | 0.0500 | 23 | 3.20e-04 | 1.80e-05 | 0.2727 | 0.9972 |
| ladder_10x_gross | 0.00 | edge0 | 0.2507 | 23 | 3.20e-04 | 0.00e+00 | 0.1742 | 0.9969 |
| ladder_10x_gross | 0.00 | f3_posterior | 0.0000 | 23 | 4.56e-04 | 8.20e-05 | 0.4269 | 0.9965 |
| ladder_10x_gross | 0.00 | f3_posterior | 0.0500 | 23 | 4.56e-04 | 2.80e-05 | 0.3796 | 0.9966 |
| ladder_10x_gross | 0.00 | f3_posterior | 0.2507 | 23 | 4.56e-04 | 0.00e+00 | 0.2290 | 0.9965 |
| ladder_10x_gross | 0.50 | edge0 | 0.0000 | 6 | 3.82e-04 | 1.98e-04 | 0.5228 | 0.9960 |
| ladder_10x_gross | 0.50 | edge0 | 0.0500 | 6 | 3.82e-04 | 1.60e-04 | 0.4606 | 0.9956 |
| ladder_10x_gross | 0.50 | edge0 | 0.2507 | 6 | 3.82e-04 | 4.40e-05 | 0.2641 | 0.9957 |
| ladder_10x_gross | 0.50 | f3_posterior | 0.0000 | 6 | 5.08e-04 | 2.60e-04 | 0.6463 | 0.9957 |
| ladder_10x_gross | 0.50 | f3_posterior | 0.0500 | 6 | 5.08e-04 | 2.20e-04 | 0.5713 | 0.9956 |
| ladder_10x_gross | 0.50 | f3_posterior | 0.2507 | 6 | 5.08e-04 | 4.80e-05 | 0.3219 | 0.9954 |
| ladder_10x_gross | 0.75 | edge0 | 0.0000 | 4 | 8.08e-04 | 2.02e-04 | 0.6729 | 0.9941 |
| ladder_10x_gross | 0.75 | edge0 | 0.0500 | 4 | 8.08e-04 | 1.44e-04 | 0.5912 | 0.9939 |
| ladder_10x_gross | 0.75 | edge0 | 0.2507 | 4 | 8.08e-04 | 2.40e-05 | 0.3343 | 0.9936 |
| ladder_10x_gross | 0.75 | f3_posterior | 0.0000 | 4 | 8.10e-04 | 1.52e-04 | 0.6212 | 0.9940 |
| ladder_10x_gross | 0.75 | f3_posterior | 0.0500 | 4 | 8.10e-04 | 1.00e-04 | 0.5456 | 0.9940 |
| ladder_10x_gross | 0.75 | f3_posterior | 0.2507 | 4 | 8.10e-04 | 1.40e-05 | 0.3089 | 0.9936 |
| placebo_ladder_10x | 1.00 | edge0 | 0.0000 | 4 | 5.64e-04 | 4.60e-05 | 0.2212 | 0.9976 |
| placebo_ladder_10x | 1.00 | edge0 | 0.0500 | 4 | 5.64e-04 | 4.20e-05 | 0.1996 | 0.9977 |
| placebo_ladder_10x | 1.00 | edge0 | 0.2507 | 4 | 5.64e-04 | 1.80e-05 | 0.1204 | 0.9976 |
| placebo_ladder_10x | 1.00 | f3_posterior | 0.0000 | 4 | 5.90e-04 | 4.40e-05 | 0.2400 | 0.9975 |
| placebo_ladder_10x | 1.00 | f3_posterior | 0.0500 | 4 | 5.90e-04 | 4.40e-05 | 0.2138 | 0.9975 |
| placebo_ladder_10x | 1.00 | f3_posterior | 0.2507 | 4 | 5.90e-04 | 1.80e-05 | 0.1289 | 0.9975 |
| placebo_ladder_netfees | 1.00 | edge0 | 0.0000 | 5 | 8.40e-05 | 1.00e-05 | 0.0565 | 0.9992 |
| placebo_ladder_netfees | 1.00 | edge0 | 0.0500 | 5 | 8.40e-05 | 1.00e-05 | 0.0510 | 0.9992 |
| placebo_ladder_netfees | 1.00 | edge0 | 0.2507 | 5 | 8.40e-05 | 6.00e-06 | 0.0326 | 0.9993 |
| placebo_ladder_netfees | 1.00 | f3_posterior | 0.0000 | 5 | 8.40e-05 | 6.00e-06 | 0.0504 | 0.9993 |
| placebo_ladder_netfees | 1.00 | f3_posterior | 0.0500 | 5 | 8.40e-05 | 6.00e-06 | 0.0453 | 0.9993 |
| placebo_ladder_netfees | 1.00 | f3_posterior | 0.2507 | 5 | 8.40e-05 | 6.00e-06 | 0.0314 | 0.9993 |
| placebo_single_1000x | 1.00 | edge0 | 0.0000 | 11 | 9.94e-04 | 0.00e+00 | 0.0495 | 0.9990 |
| placebo_single_1000x | 1.00 | edge0 | 0.0500 | 11 | 9.94e-04 | 0.00e+00 | 0.0487 | 0.9990 |
| placebo_single_1000x | 1.00 | edge0 | 0.2507 | 11 | 9.94e-04 | 0.00e+00 | 0.0452 | 0.9990 |
| placebo_single_1000x | 1.00 | f3_posterior | 0.0000 | 11 | 1.04e-03 | 0.00e+00 | 0.0500 | 0.9990 |
| placebo_single_1000x | 1.00 | f3_posterior | 0.0500 | 11 | 1.04e-03 | 0.00e+00 | 0.0492 | 0.9990 |
| placebo_single_1000x | 1.00 | f3_posterior | 0.2507 | 11 | 1.04e-03 | 0.00e+00 | 0.0455 | 0.9990 |
| single_1000x | 0.00 | edge0 | 0.0000 | 68 | 4.62e-04 | 0.00e+00 | 0.0470 | 0.9995 |
| single_1000x | 0.00 | edge0 | 0.0500 | 68 | 4.62e-04 | 0.00e+00 | 0.0468 | 0.9995 |
| single_1000x | 0.00 | edge0 | 0.2507 | 68 | 4.62e-04 | 0.00e+00 | 0.0459 | 0.9995 |
| single_1000x | 0.00 | f3_posterior | 0.0000 | 68 | 5.44e-04 | 0.00e+00 | 0.0546 | 0.9995 |
| single_1000x | 0.00 | f3_posterior | 0.0500 | 68 | 5.44e-04 | 0.00e+00 | 0.0544 | 0.9995 |
| single_1000x | 0.00 | f3_posterior | 0.2507 | 68 | 5.44e-04 | 0.00e+00 | 0.0533 | 0.9995 |
| single_1000x | 0.50 | edge0 | 0.0000 | 17 | 8.02e-04 | 0.00e+00 | 0.0753 | 0.9992 |
| single_1000x | 0.50 | edge0 | 0.0500 | 17 | 8.02e-04 | 0.00e+00 | 0.0748 | 0.9992 |
| single_1000x | 0.50 | edge0 | 0.2507 | 17 | 8.02e-04 | 0.00e+00 | 0.0727 | 0.9992 |
| single_1000x | 0.50 | f3_posterior | 0.0000 | 17 | 8.60e-04 | 0.00e+00 | 0.0795 | 0.9991 |
| single_1000x | 0.50 | f3_posterior | 0.0500 | 17 | 8.60e-04 | 0.00e+00 | 0.0790 | 0.9991 |
| single_1000x | 0.50 | f3_posterior | 0.2507 | 17 | 8.60e-04 | 0.00e+00 | 0.0766 | 0.9991 |
| single_1000x | 0.75 | edge0 | 0.0000 | 12 | 8.00e-04 | 0.00e+00 | 0.0757 | 0.9992 |
| single_1000x | 0.75 | edge0 | 0.0500 | 12 | 8.00e-04 | 0.00e+00 | 0.0754 | 0.9992 |
| single_1000x | 0.75 | edge0 | 0.2507 | 12 | 8.00e-04 | 0.00e+00 | 0.0734 | 0.9992 |
| single_1000x | 0.75 | f3_posterior | 0.0000 | 12 | 7.96e-04 | 0.00e+00 | 0.0754 | 0.9992 |
| single_1000x | 0.75 | f3_posterior | 0.0500 | 12 | 7.96e-04 | 0.00e+00 | 0.0750 | 0.9992 |
| single_1000x | 0.75 | f3_posterior | 0.2507 | 12 | 7.96e-04 | 0.00e+00 | 0.0730 | 0.9992 |

## 6. Empirical real-ask ticket check (F3 Dec-2026 test window, one leg per game)

Sampled distinct-game, distinct-entity tickets from real F3 test legs (no synthetic fair rows); $1 integer-contract bankroll; haircut h applied to product leg asks (P=A/(1-h)).

| sample | h | n | dates/blocks | A mean | hit | C mean | ROI per cost | PnL per $1 | PnL CI | P(1000x) | P(ruin) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|
| stage_10x_k3 | 0.0000 | 3000 | 14 | 0.10861 | 0.1077 | 0.11941 | -13.54% | -0.1308 | [-25.93%, -0.12%] | 0.00e+00 | 0.892 |
| stage_10x_k3 | 0.2507 | 3000 | 14 | 0.10861 | 0.1077 | 0.15773 | -34.32% | -0.3218 | [-44.69%, -24.47%] | 0.00e+00 | 0.892 |
| stage_net10x_k4 | 0.0000 | 3000 | 14 | 0.05167 | 0.0490 | 0.06167 | -24.21% | -0.2361 | [-42.53%, -4.20%] | 0.00e+00 | 0.951 |
| stage_net10x_k4 | 0.2507 | 3000 | 14 | 0.05167 | 0.0490 | 0.07904 | -40.65% | -0.3918 | [-55.24%, -25.08%] | 0.00e+00 | 0.951 |
| single_1000x_k9 | 0.0000 | 3000 | 13 | 0.00125 | 0.0010 | 0.01125 | -91.58% | -0.9108 | [-100.00%, -82.83%] | 0.00e+00 | 0.999 |
| single_1000x_k9 | 0.2507 | 3000 | 13 | 0.00125 | 0.0010 | 0.01167 | -91.98% | -0.9144 | [-100.00%, -83.59%] | 0.00e+00 | 0.999 |
| ladder_3day_seq (k=3) | 0.0000 | 3600 | 12 | n/a | 8.33e-04 | n/a | n/a | -0.6619 | [-94.28%, -23.45%] | 0.00e+00 | 0.994 |
| ladder_3day_seq (k=3) | 0.2507 | 3600 | 12 | n/a | 8.33e-04 | n/a | n/a | -0.8069 | [-93.12%, -61.93%] | 0.00e+00 | 0.991 |

Realized hit rates are small at 1000x (few/no hits in 3000 tickets), so the empirical cells confirm negative fee-adjusted ROI but cannot by themselves certify P(1000x) with tight CIs; the MC propagates the pooled leg-level distribution.

## 7. Historical seasons walk-forward (real-vig consensus_main, NBA)

| test season | train seasons | train ask | k_stage | k_single | stage A | stage C | single A | single C | single EV | single ROI [CI] | ladder net mult | ladder P(all hit) | ladder EV | ladder ROI [CI] |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---|
| 2024-25 | ['2023-24'] | 0.5281 | 4 | 11 | 0.0777 | 0.0877 | 0.00089 | 0.01089 | 0.0393 | -96.07% [-96.15%, -95.96%] | 1481.3x | 2.10e-04 | 0.3104 | -68.96% [-69.40%, -68.48%] |
| 2025-26 | ['2023-24', '2024-25'] | 0.5281 | 4 | 11 | 0.0777 | 0.0877 | 0.00089 | 0.01089 | 0.0396 | -96.04% [-96.12%, -95.94%] | 1482.0x | 2.12e-04 | 0.3139 | -68.61% [-69.10%, -68.16%] |

- Historical real-vig mid-band legs: per-leg hit ≈ fair (market-calibrated) and ask is above fair by the vig; per-leg ROI ≈ -10.5%. Both architectures have negative EV; the ladder EV is far less negative because the 1c ceil fee is 10% of a ~0.09-0.10 stage ticket vs ~1000% of a ~0.001 single ticket. A distinct-game single-day k=11 ticket is not constructible on the historical panel (max 5-6 games/date); 36-39 dates/season have >=4 games for the 10x stage.
- Empirical historical stage ticket sample (k=4 mid, one leg/game): n=2500 / 73 dates, hit 0.0540, A 0.0779, C 0.0879, ROI -40.12% [-52.05%, -27.98%].

## 8. Feature discovery (>=2 new candidate variables, strict WF OOS + BH/Holm)

New candidate variables built from local box/schedule/snapshot tables (strictly prior information, no leakage):

- `pregame_quote_count`: nonnull 67,455/67,455 (100.0%); mean 20.337691794529686, p10 4.0, p90 33.0.
- `slate_leg_depth`: nonnull 67,455/67,455 (100.0%); mean 3525.684915869839, p10 1392.0, p90 5059.0.
- `team_rest_days`: nonnull 35,239/67,455 (52.2%); mean 2.5881835466386676, p10 2.0, p90 4.0.
- `player_minutes_cv5`: nonnull 31,727/67,455 (47.0%); mean 0.13694052385264696, p10 0.05397806622800488, p90 0.24618298195866548.
- `team_3p_point_share_form5`: nonnull 23,311/67,455 (34.6%); mean 0.003354978146466331, p10 -0.02805271256033043, p90 0.037941769702571626.

Definitions: `pregame_quote_count` = number of pregame snapshots (kalshi_pregame_snapshots) for ticker+side (market microstructure/attention); `slate_leg_depth` = settled valid legs on that ET slate (opportunity breadth); `team_rest_days` = days since the team's previous NBA/NHL game from schedules (fatigue/physicality); `player_minutes_cv5` = CV of NBA player minutes over prior 5 games (rotation microstructure); `team_3p_point_share_form5` = trailing-5 minus trailing-10 NBA team 3-point point share (shot-diet geometry).

- WF tests: 102 cells (84 calibration, 18 selection; 126 cells skipped for <120 train rows); fixed train 12-03..12-10 and daily expanding; test 12-11..12-27 (14 ET dates). WF logistic hit~logit(ask)+winsorized(z(-3,3)) feature; cells with <120 train rows skipped.
- Best beneficial calibration cell (most negative mean delta): `slate_leg_depth` / expanding / high / logloss_ask = -0.000368 (t=-0.7281706529852103, p=0.4794207770086386); BH q=0.6246124354890787, Holm=1.0. BH q<=0.05 calibration cells: beneficial 3, harmful 12; selection cells with p<=0.05: 0 -> no feature gives a material beneficial calibration win after multiplicity.
- Best selection cell by realised ROI: `team_3p_point_share_form5` / expanding / high n=1432 ROI -1.00% vs placebo -2.15% (p=0.2733333333333333); no cell is positive after multiplicity.

Largest calibration improvements (most negative mean delta; negative = feature model beats logit(ask) baseline):

| scheme | feature | sample | metric | dates | mean delta | t | p | BH q | Holm |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| expanding | slate_leg_depth | high | logloss_ask | 14 | -0.000368 | -0.73 | 0.4794 | 0.6246124354890787 | 1.0 |
| fixed | slate_leg_depth | high | logloss_ask | 14 | -0.000293 | -0.56 | 0.5836 | 0.7003488701264505 | 1.0 |
| fixed | team_rest_days | mid | logloss_ask | 11 | -0.000289 | -0.92 | 0.3798 | 0.5602185457701297 | 1.0 |
| expanding | team_3p_point_share_form5 | high | logloss_ask | 11 | -0.000264 | -0.47 | 0.6489 | 0.7467040570391015 | 1.0 |
| fixed | player_minutes_cv5 | high | logloss_ask | 12 | -0.000134 | -1.00 | 0.3396 | 0.538240052369799 | 1.0 |
| fixed | team_rest_days | mid | brier_ask | 11 | -0.000121 | -3.80 | 0.0035 | 0.02258823022272993 | 0.25169742248184773 |
| expanding | player_minutes_cv5 | high | logloss_ask | 12 | -0.000109 | -0.50 | 0.6259 | 0.7403749534616474 | 1.0 |
| fixed | slate_leg_depth | mid | logloss_ask | 14 | -0.000056 | -1.14 | 0.2753 | 0.4884860093416365 | 1.0 |

Selection cells (top quartile vs price-matched placebo within date x 5c ask bin; top 8 by p):

| scheme | feature | band | n | dates | obs ROI | placebo ROI | p |
|---|---|---|---:|---:|---:|---:|---:|
| fixed | player_minutes_cv5 | high | 1173 | 12 | -3.73% | -2.08% | 0.1133 |
| expanding | player_minutes_cv5 | high | 1261 | 12 | -3.46% | -2.13% | 0.1600 |
| expanding | team_3p_point_share_form5 | high | 1432 | 10 | -1.00% | -2.15% | 0.2733 |
| expanding | pregame_quote_count | high | 1116 | 8 | -1.39% | -2.44% | 0.3133 |
| expanding | player_minutes_cv5 | mid | 303 | 12 | -2.57% | -6.92% | 0.4533 |
| fixed | pregame_quote_count | high | 957 | 8 | -1.60% | -2.19% | 0.6267 |
| expanding | team_rest_days | high | 851 | 6 | -3.14% | -2.51% | 0.6600 |
| fixed | team_rest_days | high | 215 | 4 | -2.96% | -2.29% | 0.7067 |

## 9. Brier / log-loss gate

- Calibrated logistic (hit ~ logit(ask)) on test: Brier model 0.13331 vs mid 0.13327 vs ask 0.13338; logloss model 0.42602 vs mid 0.42580 vs ask 0.42635.
- Beats Kalshi mid on both Brier and log-loss = False. B1_market_close: INCONCLUSIVE: no full real-vig consensus_main baseline for Dec-2026 Kalshi prop legs (historical consensus_main exists only through 2025-26; sharp_event_odds NBA player_* close lines cover only 2026-12-16..27 partial subset and were not merged); Kalshi-mid comparison fails. -> gate False.

## 10. Multiple testing + gates

- Ledger: 115 tests with finite p; global BH q<=0.05: 23; global Holm: 12; family BH: 24; family Holm: 17. Global-Holm passes by family: {'calibration_gate': 0, 'empirical_f3_contrast': 0, 'empirical_f3_roi': 1, 'feature_calib': 7, 'feature_selection': 0, 'historical_wf': 4}.
- Top global-Holm cells (all are either harmful feature deltas or significantly negative ROI; none is a positive-ROI/edge cell):
  - historical_wf | 2024-25_single_roi | mid | roi_vs_0 | point -0.9606792721390925 | p 0.0 | global Holm 0.0
  - historical_wf | 2025-26_single_roi | mid | roi_vs_0 | point -0.9603578091576723 | p 0.0 | global Holm 0.0
  - historical_wf | 2024-25_ladder_roi | mid | roi_vs_0 | point -0.6896270679367626 | p 1.9649474166324852e-218 | global Holm 2.2203905807947082e-216
  - historical_wf | 2025-26_ladder_roi | mid | roi_vs_0 | point -0.6861186157089284 | p 4.085512395914552e-214 | global Holm 4.575773883424298e-212
  - empirical_f3_roi | single_1000x_k9 | real_ask | roi_vs_0 | point -0.9157920835650143 | p 1.0115741156454668e-10 | global Holm 1.1228472683664682e-08
  - feature_calib | team_3p_point_share_form5 | all | brier_ask | point 7.327531181205321e-05 | p 2.6477225308321864e-08 | global Holm 2.912494783915405e-06
- Positive-ROI/positive-edge betting cells passing global BH+Holm: 0 (all empirical F3 ticket ROI cells and historical WF ROI cells are negative).
- EDGE gate components: OOS n>=50 & >=15 ET dates = False (test has 14 ET dates); OOS fee-adjusted ROI>0 with game- & ET-date-clustered 95% CI lower bound>0 = False; BH q<=0.05 & Holm = False; model beats Kalshi mid & B1_market_close on Brier/log-loss = False. -> **EDGE=False**, **DEPLOYABLE_FIX=False**.

## 11. Why it missed EDGE / next branches

- **Why NO EDGE:** The ladder is mechanically superior to the one-day 1000x combo under the exact per-contract ceil fee (single combo: all-in C=A+0.01>0.01 so net 1000x is impossible, P(net 1000x)=0 in all ceiling-fee MC cells; batched-order sensitivity: single P(1000x)=2.47e-04 EV=0.8487 vs ladder k=3 P(1000x)=1.56e-04 EV=0.7318 - both still negative EV), but neither architecture has positive expected value: edge0/F3-posterior h=0 EV is deeply negative for both (single EV 0.1014/0.1005 ≈ ROI -90%; ladder k=3 EV 0.6542/0.6568 ≈ ROI -35%/-34%; ladder net-10x k=4 EV 0.4503/0.5185 ≈ ROI -55%/-48%), and worsens as h rises (h=0.2507 F3-posterior: ladder k=3 EV 0.3252 ≈ -68%, net-10x k=4 EV 0.2655 ≈ -74%), every OOS F3 real-ask ticket ROI cell is negative, no new WF feature passes BH/Holm for selection ROI, the SLQ-086 2-8 leg haircut curve is TOO SHORT (primary n=0; 30-min n=1) so the ladder P(1000x) magnitude is haircut-contingent, the fixed test window has only 14 ET dates (<15), and the calibrated leg model does not beat Kalshi mid on Brier/log-loss and has no B1_market_close baseline.
- **Next branch 1:** Forward paper-test the 3-stage fee-compensated net-10x ladder (k=4 mid stages, cost<=0.10/stage) vs the one-day 1000x combo over >=15 new settled ET dates, recording actual RFQ fills to extend the SLQ-086 haircut curve for K=2-8 and verify net multiples.
- **Next branch 2:** Pre-register and test a 2-stage 10x->100x ladder (fewer haircuts, option to stop at 100x) with a real-ask fee-inclusive target-multiplier builder, plus the batched-order fee scenario where the 1c per-contract floor is amortized.

## 12. Artifacts and hygiene

- Report: `/workspace/master-betting/research/freebuff_runs/fbq899_strat_cross_day_10x_ladder_vs_single_1000x.md`; metrics: `/workspace/master-betting/research/freebuff_runs/fbq899_strat_cross_day_10x_ladder_vs_single_1000x.json`; script: `/workspace/master-betting/research/freebuff_runs/fbq899_strat_cross_day_10x_ladder_vs_single_1000x.py`.
- OOS predictions kept: **False** (verdict NO EDGE); `/workspace/master-betting/research/freebuff_runs/fbq899_strat_cross_day_10x_ladder_vs_single_1000x_preds.csv` not written. Intermediate dumps deleted/none created; no shared input parquet deleted; no git-tracked report overwritten; no git commit/push.

