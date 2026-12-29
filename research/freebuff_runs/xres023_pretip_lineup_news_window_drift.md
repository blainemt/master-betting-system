# XRES-023: Pre-tip lineup/news window price drift

Generated: 2026-12-21. Code: `xres023_pretip_lineup_news_window_drift.py`. Metrics: `xres023_pretip_lineup_news_window_drift.json`. Canonical headline predictions: `xres023_pretip_lineup_news_window_drift_preds.csv`.

**Verdict: NO EDGE.** No deployable fix: the primary challenger does not improve Brier or log-loss over the frozen baseline in every fold or pooled. Executable-price EDGE is structurally unavailable, since no local data holds timestamped Kalshi asks in the pre-tip window.

## 1. Hypothesis
Prices move most in the last hour before tip, when lineup and injury news arrives. If the prior-only model disagrees with the pre-window price, the last hour should move the price toward the model, and a model-blended entry price should score better than the frozen pre-window price.

## 2. Design (preregistered in the script header before test scoring)
- **Universe:** `fbq137_book_time_to_tip_calibration_consensus_export.csv`, NBA and NHL, snapshots with n_books>=2. 2026-11-28/29 excluded (0 rows present). One prop-line = (sport, season, event, player, market, line).
- **Pre snapshot (entry price `p_pre`):** mtt>=60 min, smallest mtt. **Late snapshot (`p_late`):** mtt<60, smallest mtt. The late snapshot is used only for the drift test and a non-tradeable reference, never as a model input.
- **Prior-only model `m`:** NBA `1 - Phi((line - mean_stat)/max(sd_stat,0.5))` from `fs_nba_base.parquet`. NHL `1 - PoissonCDF(floor(line); mu)`, `mu = rate60_prior * toi_prior/60`, from `fs_nhl_contracts_features.parquet`. Secondary NBA `m2 = prior_over_main`.
- **Baseline (frozen):** `p = p_pre`.
- **Challenger C1 (primary):** `p = p_pre + g*(m - p_pre)`, with g in {0, 0.05, ..., 1} chosen per sport per fold by minimum training-season log-loss.
- **C2 (secondary, NBA only):** same as C1 with `m2`.
- **Drift H1:** OLS slope of `(p_late - p_pre)` on `(m - p_pre)` on paired rows. Slope>0 means the last hour moves toward the model.
- **Rows:** identical across variants. Rows with a missing model input are dropped. Universe 3,445 prop-lines; 2,787 test rows.
- **Scoring:** over-frame Brier and log-loss. Paired difference = challenger - baseline (negative = challenger better). Game- and date-clustered bootstrap, B=2000, seed 20261221.
- **Multiplicity:** BH and Holm over 36 inferential tests in the script (C1 20, C2 6, drift 10), plus the frozen evaluator's study-level BH over 7 variants.

### Post-hoc addition (disclosed)
After the first full run, I added a placebo control to the drift test: the model `m` is permuted within each sport and fold. The reason is that `x = m - p_pre` and `Δ = p_late - p_pre` share the noisy `p_pre` term, which can produce a positive slope with no information. The first-run results were unchanged for every C1/C2 test. Drift q-values shifted slightly because the bootstrap RNG stream changed. The reported drift numbers are from the final run.

## 3. Data and coverage
- Pre-window snapshots are sparse. NHL 2023-24 has no pre-window rows at all, and NBA 2023-24 has only the 60-360 min bucket.
- NHL F1 therefore has zero training rows. It is marked **NOT_RUN** (preregistered minimum: 50 training rows).
- NBA has no 2026-27 rows in fbq137, so **NBA F3 is not testable**.
- Sportsbook consensus is a proxy price. It is not a Kalshi ask, so no result here can earn EDGE.

| Fold | Sport | Train | Test season | n_train | n_test | Paired (late present) | g (C1) | g (C2) | Status |
|---|---|---|---|---:|---:|---:|---:|---:|---|
| F1 | NBA | 2023-24 | 2024-25 | 380 | 691 | 575 | 0.35 | 0.25 | RUN |
| F2 | NBA | 2023-24, 2024-25 | 2025-26 | 1,071 | 971 | 965 | 0.10 | 0.10 | RUN |
| F3 | NBA | - | 2026-27 | - | 0 | - | - | - | NOT TESTABLE (no rows) |
| F1 | NHL | 2023-24 | 2024-25 | 0 | 278 | - | - | - | NOT_RUN (no train rows) |
| F2 | NHL | 2023-24, 2024-25 | 2025-26 | 278 | 514 | 507 | 0.00 | - | RUN |
| F3 | NHL | 2023-24..2025-26 | 2026-27 YTD (Oct 7-20) | 792 | 611 | 594 | 0.00 | - | RUN |

Zero gid overlap and train-before-test chronology asserted for every run fold. ALL F1 is NBA-only and ALL F3 is NHL-only.

## 4. Results: C1 (primary) vs frozen baseline, paired on identical rows
Δ = challenger - baseline; negative = challenger better. CIs are 95% bootstrap (B=2000). `p_c` = conservative one-sided p (max of game and date); q and Holm are over the 36-test family.

| Slice | n | Metric | Δ | Game 95% CI | Date 95% CI | p_c | BH q | Holm |
|---|---:|---|---:|---|---|---:|---:|---:|
| NBA F1 | 691 | Brier | +0.002255 | [-0.001178, +0.005596] | [-0.000871, +0.005510] | 0.908 | 1.000 | 1.000 |
| NBA F1 | 691 | log-loss | +0.004675 | [-0.002320, +0.011915] | [-0.002322, +0.012169] | 0.906 | 1.000 | 1.000 |
| NBA F2 | 971 | Brier | -0.000313 | [-0.001088, +0.000435] | [-0.001056, +0.000418] | 0.215 | 0.552 | 1.000 |
| NBA F2 | 971 | log-loss | -0.000630 | [-0.002139, +0.000875] | [-0.002039, +0.000784] | 0.215 | 0.552 | 1.000 |
| NBA POOLED | 1,662 | Brier | +0.000755 | [-0.000758, +0.002281] | [-0.000739, +0.002335] | 0.832 | 1.000 | 1.000 |
| NBA POOLED | 1,662 | log-loss | +0.001576 | [-0.001181, +0.004751] | [-0.001504, +0.004851] | 0.854 | 1.000 | 1.000 |
| NHL F2 | 514 | Brier / log-loss | 0.000000 | g=0 (identical to baseline) | - | 1.000 | 1.000 | 1.000 |
| NHL F3 (2026-27 YTD) | 611 | Brier / log-loss | 0.000000 | g=0 (identical to baseline) | - | 1.000 | 1.000 | 1.000 |
| NHL POOLED | 1,125 | Brier / log-loss | 0.000000 | g=0 | - | 1.000 | 1.000 | 1.000 |
| ALL F1 | 691 | Brier | +0.002255 | [-0.001088, +0.005798] | [-0.001062, +0.005709] | 0.908 | 1.000 | 1.000 |
| ALL F1 | 691 | log-loss | +0.004675 | [-0.002217, +0.011399] | [-0.002161, +0.011525] | 0.907 | 1.000 | 1.000 |
| ALL F2 | 1,485 | Brier | -0.000205 | [-0.000678, +0.000288] | [-0.000693, +0.000276] | 0.203 | 0.552 | 1.000 |
| ALL F2 | 1,485 | log-loss | -0.000412 | [-0.001370, +0.000554] | [-0.001398, +0.000568] | 0.211 | 0.552 | 1.000 |
| ALL F3 | 611 | Brier / log-loss | 0.000000 | g=0 | - | 1.000 | 1.000 | 1.000 |
| **ALL POOLED** | **2,787** | **Brier** | **+0.000450** | **[-0.000427, +0.001357]** | **[-0.000451, +0.001419]** | **0.839** | **1.000** | **1.000** |
| **ALL POOLED** | **2,787** | **log-loss** | **+0.000940** | **[-0.000866, +0.002824]** | **[-0.000855, +0.002903]** | **0.840** | **1.000** | **1.000** |

Headline (ALL POOLED): baseline Brier 0.245309 vs C1 0.245759. C1 is worse, not better.

### C2 (secondary, NBA only)
| Slice | n | Metric | Δ | Game 95% CI | Date 95% CI | BH q |
|---|---:|---|---:|---|---|---:|
| NBA F1 | 691 | Brier | +0.000794 | [-0.001838, +0.003495] | [-0.001851, +0.003420] | 1.000 |
| NBA F2 | 971 | Brier | -0.000472 | [-0.001354, +0.000365] | [-0.001317, +0.000469] | 0.527 |
| NBA POOLED | 1,662 | Brier | +0.000054 | [-0.001126, +0.001294] | [-0.001089, +0.001229] | 1.000 |

C2 log-loss is in the JSON; all C2 log-loss CIs also cross zero.

### Late-price reference (not tradeable; shows where information sits)
Late-consensus Brier minus pre-consensus Brier on the same props (negative = late is better calibrated):
- NBA POOLED: -0.00167, game CI [-0.00298, -0.00040].
- NBA F2: -0.00261, game CI [-0.00437, -0.00095].
- NHL POOLED: -0.00013, CI [-0.00079, +0.00055] (no information gain detected).

So the NBA last hour does carry information. A prior-only model does not capture it.

## 5. Drift H1 (slope of `p_late - p_pre` on `m - p_pre`, with placebo control)
| Slice | n (paired) | Slope | Game 95% CI | Placebo slope (permuted m) | Placebo game CI | p_c | BH q |
|---|---:|---:|---|---:|---|---:|---:|
| NBA F1 | 575 | +0.0190 | [-0.0005, +0.0399] | +0.0249 | [+0.0115, +0.0387] | 0.029 | 0.147 |
| NBA F2 | 965 | +0.0028 | [-0.0139, +0.0201] | +0.0160 | [+0.0062, +0.0267] | 0.360 | 0.810 |
| NBA POOLED | 1,540 | +0.0077 | [-0.0052, +0.0210] | +0.0174 | [+0.0097, +0.0262] | 0.114 | 0.513 |
| NHL F2 | 507 | +0.0107 | [+0.0018, +0.0189] | -0.0035 | [-0.0101, +0.0038] | 0.008 | 0.072 |
| **NHL F3 (2026-27 YTD)** | **594** | **+0.0163** | **[+0.0053, +0.0286]** | **+0.0017** | **[-0.0058, +0.0091]** | **0.001** | **0.012** |
| **NHL POOLED** | **1,101** | **+0.0140** | **[+0.0065, +0.0223]** | **+0.0034** | **[-0.0017, +0.0083]** | **<0.001** | **<0.001** |
| ALL F3 | 594 | +0.0163 | [+0.0052, +0.0284] | +0.0027 | [-0.0061, +0.0118] | 0.001 | 0.012 |
| ALL POOLED | 2,641 | +0.0103 | [+0.0015, +0.0189] | +0.0095 | [+0.0040, +0.0157] | 0.011 | 0.076 |

Reading: the NHL last hour moves prices toward the prior-only model. This clears the placebo in 2026-27 YTD and pooled. The NBA slope does not clear its placebo, so the apparent NBA drift is the mechanical artifact. None of the drift signals improves outcome prediction: C1 was not selected for NHL, and in NBA it is worse on pooled Brier.

## 6. 2026-27 YTD and Dec 2026 forward check
- **2026-27 YTD:** NHL F3 only (fbq137 2026-27 rows are Oct 7-20 2026). The C1 challenger chooses g=0, so it equals the baseline (Δ=0). The drift slope is positive and clears the placebo (Section 5). NBA 2026-27 is not testable.
- **Dec 2026 real-ask panel (`fs_parlay_forward_legs.parquet`):** NOT RUN. The file has one `ask` per leg with no quote or tip timestamp (columns: sport, season, raw_season, date, gid, entity, player_key, market, side, line, alt_dist, ask, fair, hit, price_source, f_p_model). It has no pre-window price, so C1 cannot be built without inventing a price. Excluded 2026-11-28/29 rows, which are not present in the fbq137 universe.

## 7. Frozen-evaluator results (canonical side-of-bet tables; sportsbook proxy prices; exact taker fee)
| Variant | n | Brier (model) | Brier (market) | Brier skill | Log-loss | ROI pre-fee | ROI post-fee | Post-fee ROI cluster CI | p(ROI<=0) |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|
| BASE_ALL | 2,787 | 0.24531 | 0.24531 | 0 | 0.68360 | -4.79% | -8.48% | [-12.10%, -4.87%] | 1.000 |
| C1_ALL (headline) | 2,787 | 0.24576 | 0.24531 | -0.00183 | 0.68454 | -2.88% | -6.62% | [-10.16%, -2.87%] | 1.000 |
| BASE_NBA | 1,662 | 0.24516 | 0.24516 | 0 | 0.68323 | -3.82% | -7.58% | [-12.53%, -2.18%] | 0.999 |
| C1_NBA | 1,662 | 0.24591 | 0.24516 | -0.00308 | 0.68480 | -0.63% | -4.46% | [-9.52%, +0.51%] | 0.959 |
| C2_NBA | 1,662 | 0.24521 | 0.24516 | -0.00022 | 0.68335 | +1.38% | -2.49% | [-7.79%, +2.74%] | 0.809 |
| BASE_NHL | 1,125 | 0.24553 | 0.24553 | 0 | 0.68414 | -6.21% | -9.80% | [-15.32%, -4.32%] | 1.000 |
| C1_NHL | 1,125 | 0.24553 | 0.24553 | 0 | 0.68414 | -6.21% | -9.80% | identical (g=0) | 1.000 |

Study-level evaluator multiplicity over these 7 variants: BH q = 1.0 for all.

The evaluator log now holds 7 XRES-023 rows. Their `p_value` values are the evaluator's ROI p-values, all >= 0.80 (smallest: C2_NBA 0.809). Cost: sportsbook proxies cannot earn EDGE, so these ROIs are descriptive only.

## 8. Blind recompute (headline)
`blind_recompute.py --preds xres023_pretip_lineup_news_window_drift_preds.csv --claimed <C1_ALL scalar metrics>`: **PROMOTE_OK**. 12/12 claims MATCH (n, hit_rate, brier, log_loss, ece_10bin, brier_model, brier_market, brier_skill_vs_market, roi_pre_fee, roi_post_fee, and the one-contract variants), split CLEAN. This only confirms the numbers reproduce. It is not a verdict.

Note on the claim file: a first attempt passed nested `calibration_bins` as claims and was BLOCKED (all mismatches were bin-level artifacts of my claim file). I regenerated the claim with scalar metrics only. The evaluator metrics were reused from the first run to avoid duplicate log rows.

## 9. Gate
- **DEPLOYABLE FIX:** FAIL. C1 is worse than baseline on ALL F1 (+0.00226 Brier) and ALL POOLED (+0.00045 Brier). ALL F2 improves (-0.00021) but its game CI upper bound is +0.00029 (not < 0). ALL F3 is a zero-difference no-op, which is not an improvement. No slice clears both CI conditions.
- **EDGE:** FAIL, structurally. Requires executable Kalshi asks with a pre-tip timestamp. None exist locally. Proxy ROI is negative after fees in every variant.
- **Sample:** not small for NBA pooled (n=1,662) or ALL pooled (n=2,787). NHL F1 is NOT_RUN for lack of pre-window training data.

**Verdict: NO EDGE** (no deployable fix; EDGE unavailable on proxies).

## 10. Multiplicity
- Script family: 36 inferential tests (C1 20, C2 6, drift 10). Conservative p = max(game, date). Holm and BH are in the JSON. All C1 BH q are >= 0.55 and mostly 1.0. Drift q is <=0.012 for NHL F3 (0.012), ALL F3 (0.012) and NHL POOLED (<0.001). ALL POOLED is q=0.076. These are hypothesis tests, not the gate; the placebo control explains the NBA slopes, and ALL POOLED does not clear its placebo.
- Evaluator family: 7 variants, study-level BH q = 1.0.
- Five C1 tests are exact zeros (NHL g=0). They are counted in the family and are conservative for BH.

## 11. Why it missed
1. The prior-only model (normal/Poisson from prior-season rates and minutes) is weaker than the consensus price. Training-season log-loss chooses g=0 for NHL and small g for NBA, so the blend barely moves the price.
2. The NBA last hour carries real information (late consensus Brier -0.00167 vs pre). That information is not in the prior-only model, so moving toward the model does not help outcome prediction.
3. The NHL last-hour drift toward the model is real (clears its placebo), but it is a drift in price, not a gain in outcome calibration. Drift direction alone is not an edge.
4. Pre-window snapshots are sparse, with no NHL 2023-24 pre-window rows, so F1 is NOT_RUN and NBA F1 trains on only 380 rows.
5. Sportsbook proxies cannot be traded at these prices.

## 12. Next hypothesis
Capture timestamped Kalshi bid/ask snapshots at mtt>=60 and again at mtt<60 for NHL props (where the placebo-controlled drift appears) and test whether the pre-window model-vs-ask gap predicts the last-hour ask move toward the model, scored at executable asks after the exact taker fee. Pre-register it before any capture.

## 13. Limitations
- Sportsbook consensus is a proxy. Kalshi prices are not timestamped in the pre-window, so ROI is not executable.
- The prior-only models are simple (normal and Poisson on prior rates and TOI). No lineup, injury, or matchup features are used, which is the very information the hypothesis is about.
- NBA 2026-27 is not testable; NHL F1 is not run.
- ESS001 descriptive (not gated): 584 ticker-sides with both windows in KXNBA/KXNHL series; mean late-minus-early `p_taker` +0.0129. These are transaction prints, not asks.
- The placebo control was added after the first run (disclosed in Section 2).

## 14. Five-line summary
1. OOS metric: ALL POOLED C1 Brier Δ=+0.000450 (n=2,787); baseline 0.245309 vs challenger 0.245759. Log-loss Δ=+0.000940.
2. 95% CI: ALL POOLED Brier game [-0.000427, +0.001357], date [-0.000451, +0.001419]; ALL F2 Brier game [-0.000678, +0.000288].
3. Mechanism: pre-tip prior-only model blended with the entry price; NHL last-hour drift toward the model clears a permutation placebo (2026-27 YTD slope +0.0163 vs placebo +0.0017), but it does not improve outcome prediction.
4. Verdict: NO EDGE (no deployable fix; EDGE structurally unavailable, sportsbook proxies only); blind recompute PROMOTE_OK on the headline numbers.
5. Artifacts: `xres023_pretip_lineup_news_window_drift.{md,json,py}`, `xres023_pretip_lineup_news_window_drift_preds.csv`; experiment_log holds 7 XRES-023 rows.

**Why it missed:** the prior-only model is weaker than the book price, the late-hour information is outside the model, and the NHL drift is a price drift rather than a calibration gain.

**Next hypothesis:** pre-register and capture timestamped Kalshi asks before and after tip for NHL props, then test model-vs-ask gap convergence at executable prices after exact taker fees.
