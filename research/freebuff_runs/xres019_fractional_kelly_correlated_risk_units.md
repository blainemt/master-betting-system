# XRES-019: Fractional Kelly sizing with correlated same-game legs as one risk unit

Verdict: **NO EDGE**

## 1. Hypothesis
Fractional Kelly (1/2, 1/4) sized on fee-adjusted edge, with all legs on the same game grouped into one risk unit, gives better log growth and smaller drawdowns than flat $1 stakes or full Kelly.

## 2. Data
| Input | Use | Status |
|---|---|---|
| `fs_parlay_legs.parquet` NBA, `consensus_main` | primary walk-forward stream (player props) | **PROXY asks** (book consensus, not Kalshi) |
| `fs_parlay_legs.parquet` NCAAB, `f_p_model` + `book_game_contract` | secondary zero-refit stream | **PROXY asks**; `f_p_model` provenance not verified here |
| `fs_parlay_forward_legs.parquet` (`kalshi_ask`) | forward sanity, zero refit | **real Kalshi asks**; file spans 2026-10-13..2026-12-16 (task named Dec 1-16, subset reported) |
| `fbq137...csv`, `ess001_trades.parquet`, `data/odds_hist.db`, `data/real_kalshi_combos.jsonl` | not used | Not needed given the derived panels; no SQLite opened, no master/pm/snapshots touched |

Rows dated 2026-11-28/29 are excluded (none present in the NBA/NCAAB panels; excluded from forward).
Bet cost: `c = ask + ceil(7*a*(1-a))/100` per $1 contract. A leg qualifies iff `p_model > c` and `c < 1`.
Staking: B0 = $1,000 per season. Kelly fraction `f = (p-c)/(1-c)`, times 1, 1/2 or 1/4. Grouped rule: a game's total fraction is capped at its largest single-leg fraction. Flat grouped: $1 per game, split across its legs. Ruin = bankroll <= 50% of B0 at any point.

## 3. Folds
- **F1** train 2023-24 (49,424 legs, 423 gids) -> test 2024-25 (50,512 legs, 439 gids). gid overlap 0.
- **F2** train 2023-24 + 2024-25 (99,936 legs, 862 gids) -> test 2025-26 (47,950 legs, 435 gids). gid overlap 0.
- Model: LightGBM, fixed hyperparameters (300 trees, lr 0.03, 31 leaves, min_child 200), 69 features. No tuning on test seasons.
- Held-out Brier, model vs ask proxy: F1 0.24581 vs 0.24588; F2 0.24533 vs 0.24650. The model is essentially at the market.
- NCAAB (2024-25, 2025-26) and forward are zero refit.
- 2026-27 NBA YTD is not in the historical panel (it ends 2026-04-16); the forward file covers 2026-27 YTD.

## 4. Results (qualifying legs; bootstrap 95% CIs, 1,000 draws, game and date clusters)

### 4a. Edge (fee-adjusted ROI, spec definition `sum(y-a-fee)/sum(a+fee)`)
| Slice | price | n legs / groups | ROI post-fee | game CI | date CI | hit rate (game CI) |
|---|---|---|---|---|---|---|
| NBA 2024-25 (F1) | proxy | 4,633 / 439 | -7.34% | [-9.90, -4.75] | [-9.89, -4.82] | 0.526 [0.511, 0.541] |
| NBA 2025-26 (F2) | proxy | 1,239 / 435 | -5.81% | [-10.96, -0.91] | [-10.65, -0.91] | 0.542 [0.512, 0.572] |
| **NBA pooled OOS** | proxy | 5,872 / 874 | **-7.01%** | [-9.16, -4.79] | [-9.44, -4.84] | 0.530 [0.517, 0.542] |
| NCAAB 2024-25 | proxy | 11,492 / 5,763 | -7.70% | [-9.67, -5.95] | [-9.46, -5.97] | 0.510 [0.499, 0.520] |
| NCAAB 2025-26 | proxy | 11,821 / 5,748 | -8.88% | [-10.56, -7.10] | [-10.56, -7.15] | 0.514 [0.504, 0.524] |
| NCAAB pooled | proxy | 23,313 / 11,511 | -8.30% | [-9.52, -6.99] | [-9.49, -7.10] | 0.512 [0.505, 0.519] |
| **Forward 2026-27 YTD** | **real kalshi_ask** | 19,235 / 1,889 | **-4.18%** | [-6.42, -1.82] | [-6.50, -1.98] | 0.623 [0.607, 0.638] |

- Forward Oct 13-Nov 30 ROI is -4.29%; the Dec 1-16 subset (n = 6,399) is -3.95%.
- Frozen-harness ROI (flat $1 per bet, `frozen_evaluator.py`) for NBA pooled: -7.68% (row bootstrap CI [-9.90, -5.36]; cluster CI [-10.09, -5.46]). The two definitions differ only in the denominator. Both are negative.
- Edge buckets (`p - c`): no monotone improvement. NBA pooled 0-2c -7.0% (n 3,699), 2-5c -6.6% (1,799), 5-10c -9.5% (351), 10c+ -11.1% (23). Larger model "edge" loses more.

### 4b. Sizing paths, per season and pooled (realized path; ruin probability from bootstrap, game clusters)
Terminal bankroll from <redacted>; max drawdown in $; log growth = ln(B_T/B0).

**NBA 2024-25 (F1)**
| policy | terminal $ | log growth [game CI] | max DD $ | ruin P |
|---|---|---|---|---|
| flat ungrouped | 618 | -0.481 [-0.702, -0.310] | 387 | 0.034 |
| flat grouped | 965 | -0.036 [-0.049, -0.023] | 36 | 0.000 |
| full Kelly ungrouped | 0 | -27.6 (floored) | 1,048 | 1.000 |
| full Kelly grouped | 2 | -6.10 [-8.51, -3.87] | 1,059 | 1.000 |
| 1/2 Kelly ungrouped | 0 | -13.06 | 1,070 | 1.000 |
| 1/2 Kelly grouped | 57 | -2.87 [-4.06, -1.77] | 984 | 1.000 |
| 1/4 Kelly ungrouped | 3 | -5.92 | 1,044 | 1.000 |
| 1/4 Kelly grouped | 248 | -1.39 [-1.98, -0.84] | 787 | 1.000 |

**NBA 2025-26 (F2)**
| policy | terminal $ | log growth [game CI] | max DD $ | ruin P |
|---|---|---|---|---|
| flat ungrouped | 927 | -0.076 [-0.140, -0.006] | 78 | 0.000 |
| flat grouped | 964 | -0.036 [-0.058, -0.011] | 37 | 0.000 |
| full Kelly ungrouped | 110 | -2.21 [-4.16, 0.09] | 1,237 | 0.931 |
| full Kelly grouped | 244 | -1.41 [-2.49, -0.19] | 918 | 0.892 |
| 1/2 Kelly ungrouped | 390 | -0.94 [-1.92, 0.21] | 790 | 0.707 |
| 1/2 Kelly grouped | 517 | -0.66 [-1.20, -0.06] | 563 | 0.464 |
| 1/4 Kelly ungrouped | 650 | -0.43 [-0.93, 0.15] | 441 | 0.175 |
| 1/4 Kelly grouped | 727 | -0.32 [-0.58, -0.02] | 313 | 0.001 |

**NBA pooled OOS (F1 then F2 chained)**
| policy | terminal $ | log growth [game CI] | max DD $ | ruin P |
|---|---|---|---|---|
| flat ungrouped | 545 | -0.607 [-0.890, -0.382] | 460 | 0.282 |
| flat grouped | 929 | -0.073 [-0.103, -0.046] | 71 | 0.000 |
| full Kelly ungrouped | 0 | -27.6 | 1,048 | 1.000 |
| full Kelly grouped | 0.5 | -7.51 [-10.15, -5.00] | 1,060 | 1.000 |
| 1/2 Kelly ungrouped | 0 | -14.0 | 1,070 | 1.000 |
| 1/2 Kelly grouped | 29 | -3.53 [-4.82, -2.30] | 1,004 | 1.000 |
| 1/4 Kelly ungrouped | 2 | -6.35 | 1,045 | 1.000 |
| 1/4 Kelly grouped | 180 | -1.71 [-2.35, -1.10] | 837 | 0.998 |

**NCAAB** (secondary, proxy asks): every Kelly policy and flat ungrouped is ruined. Flat grouped reaches $504 (2024-25) and $429 (2025-26) per season, with ruin P 0.50 and 0.91 respectively. Pooled chained path: every policy ruined.

**Forward 2026-27 YTD (real Kalshi asks, mixed NBA/NCAAB/NHL)**: flat grouped $912 (max DD $97); flat ungrouped $58 (ruin P 0.985); all Kelly policies ruined (ruin P = 1.00).

## 5. Multiplicity
- 280 bootstrap contrast tests (7 slices x 40 contrasts: Kelly vs flat and grouped vs ungrouped, on log growth and max DD, game and date clusters), plus 7 frozen-evaluator variants logged to `experiment_log.jsonl` (`study_id = XRES-019`). Counts are recorded in the JSON.
- Benjamini-Hochberg: 45 tests at q <= 0.05. These are almost entirely grouped-vs-ungrouped and Kelly-vs-flat contrasts on losing streams, which is a mechanical exposure effect (see Section 6).
- Holm: 0 tests at p <= 0.05. Minimum Holm p = 0.28.
- Bootstrap p-values have a floor of 1/1001.

## 6. Verdict
**NO EDGE.** The verdict rule is: EDGE or DEPLOYABLE FIX requires a real-ask slice whose fee-adjusted ROI CI lower bound is above zero with BH q <= 0.05. No slice meets it. Every qualifying stream has an upper CI bound below zero, including the real-ask forward panel. The blind recompute on the headline slice (NBA pooled, frozen harness) returned PROMOTE_OK (returncode 0, all claims MATCH).

The ordering on losing streams is the expected one: lower Kelly fraction loses less, grouping loses less, flat loses less. That confirms the sizing machinery works mechanically, but none of the policies produces positive growth. The "better than flat" conclusion does not hold. Flat grouped beats Kelly only because it bets fewer dollars into a negative-EV stream.

**Why it missed:**
1. No positive effective-cost edge exists in the stream. Model Brier is within 0.001 of the ask proxy (NBA), and qualifying legs lose -4% to -9% after fees on both proxy and real asks.
2. Selecting on `p - c > 0` picks the legs where the model is most wrong (winner's curse). Larger model edges lose more in every bucket.
3. Kelly needs a true edge. Applied to a noisy one, it only amplifies the loss. Grouping caps exposure but cannot make a losing stream profitable.
4. NCAAB `f_p_model` is an unverified producer output on proxy prices; it cannot establish an edge.
5. The NBA walk-forward used proxy consensus asks, not Kalshi executable prices.

**Next hypothesis:** Shrink model probabilities toward the ask, `p_s = ask + lambda*(p - ask)`, with lambda chosen only on the prior season. Trade a bucket only if its prior-season fee-adjusted ROI is positive. Test fractional Kelly with same-game grouping only on that subset, and only after real Kalshi NBA prop asks are joined (currently not available in the historical panel).

## 7. Limitations
- NBA prices are `consensus_main` proxies, not Kalshi. Proxy ROI cannot earn EDGE, so this study cannot establish an executable edge in either direction.
- NCAAB `f_p_model` provenance is unverified. It is zero-refit and has no prior-season calibration.
- Walk-forward fitting covers NBA only; the forward file is 16 days (mixed sports) and sanity-only.
- Settlement is sequential within a date (same-day compounding approximation).
- Ruin probability is the share of cluster-resampled paths that touch <= 50% of B0. Log growth is floored at -27.6 for paths that hit zero.
- Grouped-vs-ungrouped results mix risk-unit grouping with lower dollars at risk.
- Evaluator counts are per bet set. The sizing policies share the same bet set, so the frozen harness cannot distinguish them; sizing contrasts are evaluated only by the bootstrap.

## 8. Summary (5 lines)
1. OOS metric: NBA pooled fee-adjusted ROI -7.01% (n = 5,872 qualifying legs, 874 games); flat-grouped log growth -0.073 vs full-Kelly ungrouped ruin 100%.
2. 95% CI: game [-9.16%, -4.79%], date [-9.44%, -4.84%]; forward real-ask ROI -4.18% [-6.42%, -1.82%].
3. Mechanism: no positive fee-adjusted edge; Kelly fractions amplify losses, grouping only cuts dollars at risk.
4. Verdict: NO EDGE; 45 BH q<=0.05 hits, 0 Holm p<=0.05 of 280 contrasts (+7 evaluator variants).
5. Artifacts: `xres019_fractional_kelly_correlated_risk_units.{py,json,md}`, `_preds.csv` (8 MB), `xres019_eval/` (7 frozen-eval JSONs and blind claim file).

Why it missed: no fee-adjusted positive edge exists to size. Next hypothesis: prior-season shrinkage of p toward ask, then Kelly with grouping, on real Kalshi NBA asks.
