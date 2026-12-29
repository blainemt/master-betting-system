# FBQ-313 — Packaging FBQ-296's NFL <1h Conformal-Abstain Edge: Ticket Architecture Comparison

**Verdict: EDGE**  
**Generated:** 2026-12-23T15:29:07.848005+00:00  
**Seeds:** 20261223; bootstrap B=1000 over NFL game-days; exact taker/maker fees; BH + Holm across full family of 1440 tests.

## Hypothesis & design
FBQ-296 proved ~800 NFL `<1h` traded legs per season earn +10.8% (F1) / +15.3% (F2) taker ROI with a large ask-gap cushion. FBQ-303 showed the $1-minimum integer overbet blocks a $10 bankroll on standard singles. This study simulates 5 ticket architectures from the reproduced FBQ-296 strictly-OOS NFL `<1h` traded stream:
- (A) Fractional-Kelly singles at 0.25x / 0.50x
- (B) Same-slate cross-game K=2 combos at 0.25x / 0.50x
- (C) Same-slate cross-game K=3 combos at 0.25x / 0.50x
- (D) Wave-staggered 10am PT -> 1pm PT -> SNF rollover (0.25x)
- (E) Staggered K=3 (distinct waves, SNF/MNF anchor) with SLQ-017 final-leg partial hedge (0.25x)

Grid: `B0 in {$10, $25, $50, $100, $500}`, exact $1 integer contracts, Kalshi taker fee `ceil(0.07*p*(1-p)*100)/100` and maker stress `ceil(0.0175*p*(1-p)*100)/100`, RFQ haircut `H in {0.85, 0.90, 0.9660}` for combos (cost/contract = `prod(leg asks)/H + fee`; singles H=1).

## 1. FBQ-296 replication (strict chronological OOS)
| Fold | zone n | router traded n | NFL <1h n_opp | NFL <1h n_traded | ROI | date 95% CI | gid 95% CI | hit rate | mean ask |
|---|---:|---:|---:|---:|---:|---|---|---:|---:|
| F1 | 118647 | 13445 | 12150 | 811 | +10.79% | [+2.25%, +19.39%] | [+2.66%, +18.49%] | 0.637 | 0.555 |
| F2 | 117930 | 11583 | 13992 | 838 | +15.30% | [+6.85%, +23.77%] | [+5.89%, +23.70%] | 0.647 | 0.541 |

Zero gid overlap between train and test and no Nov 28-29 rows were asserted in both folds. Wave counts: F1={'early_10am_pt': 555, 'mnf': 108, 'other': 80, 'late_1pm_pt': 68}, F2={'early_10am_pt': 605, 'other': 96, 'late_1pm_pt': 74, 'mnf': 63}.

## 2. Empirical RFQ haircut calibration (`real_kalshi_combos.jsonl`, read-only)
| Bin | n | median H | q25 | q75 |
|---|---:|---:|---:|---:|
| K2 | 1 | 0.9854 | 0.9854 | 0.9854 |
| K3 | 0 | NA | NA | NA |
| K2_3 | 1 | 0.9854 | 0.9854 | 0.9854 |
| K4_6 | 0 | NA | NA | NA |
| all | 194 | 0.5873 | 0.4346 | 0.7644 |

Primary stress grid uses H in [0.85, 0.9, 0.966] as specified; empirical cross-category medians are reference. Late-stage hedge spread uses empirical NFL ask-over-fair median = 0.0333.

## 3. Architecture results (top cells by mean log-growth per fold, taker and maker)
### F1 — top 12 cells
| Variant | Fee | B0 | H | n_tickets | ROI | Mean log growth | 95% CI (date) | BH q | P(ruin) | P(10x) | P(100x) | Term W | vs A_0.50 diff CI |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---|
| A_0.50 | maker | $500 | 1.0000 | 811 | +15.26% | +3.811 | [+1.052, +6.576] | 0.02636 | 0.000 | 0.890 | 0.323 | 22604.28 | [+0.000, +0.000] |
| A_0.50 | maker | $100 | 1.0000 | 811 | +15.31% | +3.769 | [+0.909, +6.679] | 0.02378 | 0.000 | 0.880 | 0.304 | 4333.11 | [+0.000, +0.000] |
| A_0.50 | maker | $50 | 1.0000 | 797 | +15.31% | +3.701 | [+0.648, +6.457] | 0.02906 | 0.000 | 0.879 | 0.311 | 2024.49 | [+0.000, +0.000] |
| A_0.50 | taker | $500 | 1.0000 | 810 | +16.03% | +3.500 | [+0.616, +6.418] | 0.03596 | 0.000 | 0.839 | 0.260 | 16556.62 | [+0.000, +0.000] |
| A_0.50 | maker | $25 | 1.0000 | 711 | +15.51% | +3.496 | [+0.678, +6.214] | 0.02636 | 0.000 | 0.856 | 0.231 | 824.60 | [+0.000, +0.000] |
| A_0.50 | taker | $100 | 1.0000 | 801 | +16.11% | +3.469 | [+0.721, +6.159] | 0.03786 | 0.000 | 0.817 | 0.236 | 3210.49 | [+0.000, +0.000] |
| A_0.50 | taker | $50 | 1.0000 | 788 | +16.21% | +3.416 | [+0.750, +6.113] | 0.02378 | 0.000 | 0.848 | 0.218 | 1521.97 | [+0.000, +0.000] |
| A_0.50 | taker | $25 | 1.0000 | 695 | +16.37% | +3.249 | [+0.785, +5.609] | 0.03166 | 0.000 | 0.815 | 0.156 | 644.27 | [+0.000, +0.000] |
| D_rollover_0.25 | maker | $500 | 1.0000 | 811 | +17.97% | +3.232 | [+1.210, +5.418] | 0.01078 | 0.000 | 0.820 | 0.110 | 12670.28 | [-1.728, +0.624] |
| D_rollover_0.25 | maker | $100 | 1.0000 | 811 | +18.07% | +3.169 | [+1.248, +5.252] | 0.01078 | 0.000 | 0.817 | 0.088 | 2377.25 | [-1.804, +0.698] |
| A_0.25 | maker | $500 | 1.0000 | 811 | +18.16% | +3.113 | [+1.137, +5.249] | 0.01078 | 0.000 | 0.794 | 0.089 | 11243.58 | [-1.867, +0.457] |
| D_rollover_0.25 | maker | $50 | 1.0000 | 811 | +18.22% | +3.105 | [+1.123, +5.194] | 0.01388 | 0.000 | 0.818 | 0.088 | 1115.08 | [-1.712, +0.741] |

### F2 — top 12 cells
| Variant | Fee | B0 | H | n_tickets | ROI | Mean log growth | 95% CI (date) | BH q | P(ruin) | P(10x) | P(100x) | Term W | vs A_0.50 diff CI |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---|
| B_K2_0.50 | maker | $50 | 0.9660 | 350 | +83.18% | +7.813 | [+3.680, +12.352] | 0.006818 | 0.000 | 1.000 | 0.938 | 123577.59 | [-2.594, +4.437] |
| B_K2_0.50 | maker | $100 | 0.9660 | 350 | +83.18% | +7.800 | [+3.851, +12.295] | 0.006818 | 0.000 | 0.999 | 0.940 | 244171.70 | [-2.526, +4.368] |
| B_K2_0.50 | maker | $500 | 0.9660 | 350 | +83.17% | +7.793 | [+3.905, +12.016] | 0.006818 | 0.000 | 0.999 | 0.948 | 1211754.05 | [-2.482, +4.241] |
| B_K2_0.50 | maker | $25 | 0.9660 | 350 | +83.17% | +7.667 | [+3.517, +11.878] | 0.006818 | 0.000 | 0.998 | 0.933 | 53398.91 | [-2.379, +4.179] |
| B_K2_0.50 | taker | $100 | 0.9660 | 278 | +91.80% | +7.286 | [+3.373, +11.125] | 0.006818 | 0.000 | 0.996 | 0.917 | 145915.38 | [-2.851, +3.464] |
| B_K2_0.50 | taker | $50 | 0.9660 | 278 | +91.82% | +7.281 | [+3.616, +11.772] | 0.006818 | 0.000 | 0.996 | 0.921 | 72596.49 | [-2.642, +3.462] |
| B_K2_0.50 | taker | $500 | 0.9660 | 278 | +91.79% | +7.276 | [+3.414, +11.310] | 0.006818 | 0.000 | 0.994 | 0.892 | 722687.52 | [-2.989, +3.379] |
| B_K2_0.50 | taker | $25 | 0.9660 | 278 | +91.82% | +7.177 | [+3.629, +11.466] | 0.006818 | 0.000 | 0.999 | 0.917 | 32717.70 | [-2.505, +3.299] |
| B_K2_0.50 | maker | $10 | 0.9660 | 350 | +83.09% | +7.133 | [+3.198, +12.082] | 0.006818 | 0.000 | 0.997 | 0.900 | 12530.82 | [-2.718, +3.872] |
| A_0.50 | taker | $500 | 1.0000 | 834 | +18.22% | +6.880 | [+3.459, +9.868] | 0.006818 | 0.000 | 0.996 | 0.920 | 486198.26 | [+0.000, +0.000] |
| A_0.50 | taker | $25 | 1.0000 | 791 | +18.24% | +6.865 | [+3.863, +9.989] | 0.006818 | 0.000 | 1.000 | 0.939 | 23955.31 | [+0.000, +0.000] |
| A_0.50 | maker | $500 | 1.0000 | 838 | +14.47% | +6.860 | [+3.451, +10.121] | 0.006818 | 0.000 | 0.996 | 0.918 | 476884.04 | [+0.000, +0.000] |

## 4. Best-by-variant summary (taker, H per grid, selected B0 points)
| Fold | Variant | Fee | B0 | H | n | ROI | Mean log growth | P(ruin) | P(10x) | P(100x) | Term W |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 | A_0.25 | taker | $50 | 1.0000 | 811 | +20.41% | +2.607 | 0.000 | 0.664 | 0.020 | 677.82 |
| F1 | A_0.50 | taker | $50 | 1.0000 | 788 | +16.21% | +3.416 | 0.000 | 0.848 | 0.218 | 1521.97 |
| F1 | B_K2_0.25 | taker | $50 | 0.9000 | 106 | +46.78% | +1.013 | 0.000 | 0.016 | 0.000 | 137.65 |
| F1 | B_K2_0.50 | taker | $50 | 0.9000 | 106 | +38.26% | +1.775 | 0.000 | 0.299 | 0.007 | 295.16 |
| F1 | C_K3_0.25 | taker | $50 | 0.9000 | 120 | +38.20% | +0.763 | 0.000 | 0.028 | 0.000 | 107.21 |
| F1 | C_K3_0.50 | taker | $50 | 0.9000 | 120 | +32.40% | +1.174 | 0.000 | 0.188 | 0.006 | 161.83 |
| F1 | D_rollover_0.25 | taker | $50 | 1.0000 | 811 | +20.38% | +2.670 | 0.000 | 0.689 | 0.027 | 722.11 |
| F1 | E_staggerK3_hedge_0.25 | taker | $50 | 0.9000 | 65 | +57.73% | +0.549 | 0.000 | 0.000 | 0.000 | 86.60 |
| F2 | A_0.25 | taker | $50 | 1.0000 | 836 | +31.07% | +5.974 | 0.000 | 1.000 | 0.867 | 19657.77 |
| F2 | A_0.50 | taker | $50 | 1.0000 | 809 | +18.23% | +6.849 | 0.000 | 1.000 | 0.928 | 47123.34 |
| F2 | B_K2_0.25 | taker | $50 | 0.9000 | 195 | +123.61% | +3.655 | 0.000 | 0.899 | 0.208 | 1933.34 |
| F2 | B_K2_0.50 | taker | $50 | 0.9000 | 195 | +113.22% | +6.282 | 0.000 | 0.996 | 0.844 | 26746.24 |
| F2 | C_K3_0.25 | taker | $50 | 0.9000 | 157 | +209.20% | +2.691 | 0.000 | 0.647 | 0.141 | 737.41 |
| F2 | C_K3_0.50 | taker | $50 | 0.9000 | 157 | +259.31% | +3.763 | 0.004 | 0.794 | 0.427 | 2154.45 |
| F2 | D_rollover_0.25 | taker | $50 | 1.0000 | 836 | +30.87% | +6.159 | 0.000 | 1.000 | 0.892 | 23652.88 |
| F2 | E_staggerK3_hedge_0.25 | taker | $50 | 0.9000 | 45 | +100.75% | +1.067 | 0.000 | 0.009 | 0.000 | 145.35 |

## 5. Multiplicity, gates and verdict
- Full family: **1440** tests (all log-growth positivity, ROI date/gid, paired dominance vs A_0.50); BH q<=0.05: **522**; Holm q<=0.05: **0**; min BH q: 0.006817826723039992.
- **EDGE gate** (positive post-fee ROI in both folds with date & gid 95% CI > 0 and BH q <= 0.05): **True** (8 cells).
- **DEPLOYABLE FIX gate** (significant OOS improvement over A_0.50 baseline in both folds, BH q <= 0.05): **False** (0 cells).
- **Verdict: EDGE**.

| Variant | Fee | B0 | H | F1 ROI | F2 ROI | F1 q_date | F2 q_date |
|---|---|---:|---:|---:|---:|---:|---:|
| B_K2_0.25 | taker | $25 | 0.8500 | +52.67% | +128.75% | 0.04961 | 0.006818 |
| B_K2_0.25 | taker | $50 | 0.8500 | +58.35% | +131.96% | 0.04585 | 0.006818 |
| B_K2_0.25 | taker | $25 | 0.9000 | +41.87% | +116.04% | 0.04961 | 0.006818 |
| E_staggerK3_hedge_0.25 | taker | $10 | 0.9000 | +50.69% | +109.40% | 0.03401 | 0.04431 |
| B_K2_0.25 | maker | $25 | 0.9660 | +30.10% | +108.38% | 0.03596 | 0.04585 |
| E_staggerK3_hedge_0.25 | maker | $10 | 0.8500 | +53.38% | +97.24% | 0.02378 | 0.02038 |
| E_staggerK3_hedge_0.25 | maker | $10 | 0.9000 | +50.18% | +102.57% | 0.02906 | 0.02636 |
| E_staggerK3_hedge_0.25 | maker | $10 | 0.9660 | +57.53% | +102.35% | 0.01078 | 0.03596 |

## 6. F3 Dec-2026 zero-refit check
- Zero-refit F3 Dec-2026 NFL <1h real-ask sanity check unavailable: odds_hist.db has no NFL prop_lines snapshots after 2026-01-04, and fs_parlay_forward_legs.parquet contains no NFL rows; fs_nfl_forward_legs.csv has no snapshot/window schema and ask equals market-implied side probability (same limitation as FBQ-296/FBQ-311).

## 7. Limitations
- Wave rollover early_10am_pt -> late_1pm_pt is evaluated as a sequential bankroll model; at strict <1h pre-kickoff entry (3:25pm ET for 4:25pm ET late games) early games are not yet final, so only early/late -> SNF/MNF rollover is strictly executable.
- Combos are formed deterministically from the FBQ-296 traded leg stream by edge score with distinct gids per ticket; combo fill price uses the Kalshi RFQ haircut grid applied to the product of leg ask proxies (real order-book combo quotes are not in the historical leg panel).
- Historical leg asks are consensus no-vig plus recorded Kalshi markup proxies (same as FBQ-296), not executable order-book prints.
- Bootstrap P(ruin) and P(reach 10x/100x) resample date clusters with replacement and compound the resampled date log-growth path; they describe sampling variability of the test-season path, not a new-season forecast.
- F3 Dec-2026 zero-refit NFL <1h check unavailable (no NFL snapshots after 2026-01-04; no NFL forward legs in forward parquet).

Research only: `data/odds_hist.db` read-only (`?mode=ro`); no database writes; no bets/RFQs/live endpoints/secrets; no raw prediction dumps retained.
