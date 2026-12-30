# FBQ-AC1229-2 — Close-Distilled Leg Probability Model Study

- **Date:** 2026-12-29
- **Task:** Train leg probability models using Kalshi CLOSE mid as a denoised/distillation target (entry-time features only), test calibration vs raw `model_p` / entry mid / B1, test fee-adjusted taker/maker gates at real asks, and test 35–70c hidden locks. (AP-2026-12-29-0820)
- **Verdict:** **DEPLOYABLE FIX (calibration only; NO EXECUTABLE EDGE)**
  - `EDGE = False`
  - `DEPLOYABLE_FIX = True` (calibration only: use a calibrated / mid-anchored probability instead of raw `model_p`; do **not** trade the close-level gate)
- **Next branch:** **Residual close-drift model** — target `close_mid - entry_mid` (logit difference) rather than the close level, with chronological holdout + game/date-clustered bootstrap + BH/Holm; pursue only if residual edge clears spread + exact fees after correction.

## 1. Headline Results

1. **Calibration (Test 1) — close distillation beats raw `model_p` but only ties entry mid.**
   - Kalshi Dec-2026 holdout (ET dates 2026-12-11..2026-12-26, cutoff 2026-12-26), YES side, ask 0.35–0.95: `n=6,491`, 501 games, 13 dates.
     - `D_close_cal`: Brier **0.1650**, log-loss **0.5053**, ECE10 **0.0076**, mean pred 0.745 vs hit 0.741.
     - `entry_mid`: Brier **0.1651**, log-loss **0.5053**, ECE10 **0.0069**.
     - `raw model_p` (common subset `n=4,404`): Brier **0.1791**, log-loss **0.5540**, ECE10 **0.0448**, mean pred 0.730 vs hit 0.740.
     - `D_close_cal − raw_model_p` (common `n=4,404`): ΔBrier **-0.01129** (95% CI -0.01773 to -0.00560; p<0.0005, BH q<0.0005), Δlog-loss **-0.04169** (CI -0.06424 to -0.02158; BH q<0.0005).
     - `D_close_cal − entry_mid` (`n=6,491`): ΔBrier **-0.00006** (CI -0.00031 to +0.00018; p=0.555, BH q=0.639); Δlog-loss **-0.00006** (p=0.855, q=0.888). **No incremental calibration gain beyond mid.**
     - B1 subset (`n=454` legs / 81 games / 8 dates; partial coverage only): `D_close_cal` Brier 0.2302 vs B1 0.2285 (ΔBrier +0.00169, CI -0.00181 to +0.00651; p=0.308, q=0.411); Δlog-loss +0.00363 (p=0.324, q=0.418). **No evidence distillation beats real-vig sharp close.**
     - Historical analog (`n=5,627`, 100 events, 66 dates; canonical 2025-12-01..2026-04 holdout): `D_close_cal` Brier **0.2440** vs `entry_fair` **0.2442** (ΔBrier -0.00013, CI -0.00037 to +0.00010; p=0.267, q=0.388; Δlog-loss -0.00027, p=0.277); beats `first_fair` (Δ -0.00417, q<0.0005), `raw_price` (Δ -0.00121, q<0.0005) and placebo (Δ -0.00601, q<0.0005), but not entry consensus fair or sharp fair after BH (vs `sharp_fair` Δ -0.00036, p=0.039, q=0.066).
     - Multi-season walk-forward pooled (`n=12,987`, 193 games, 111 dates, 3 non-overlapping test windows): `D_close_cal` Brier 0.2461 vs `entry_fair` 0.2460 (ΔBrier +0.00013, CI -0.00020 to +0.00044; p=0.437, q=0.530; Δlog-loss +0.00029, p=0.410); beats `first_fair` (Δ -0.00232, q=0.002), `raw_price` (Δ -0.00102, q<0.0005), and placebo (Δ -0.00388, q<0.0005).
2. **Taker gate (Test 2) — no executable edge.**
   - `D_close_cal` fee-adjusted gate (`pred − ask − exact ceil taker fee > 0`) selects **0 / 6,491** YES 35–95c legs; max predicted edge is **−0.00068** (mean pred 0.745). The gate is negative for every leg.
   - Same gate selects **0 / 1,703** YES 35–70c legs; **3 / 16,164** all-sides 35–95c legs (ROI +33.3%, n=3, p=0.565, q=0.721). All-price YES gate selects 3 / 17,364 legs (near-zero-ask artifacts, ROI −100%).
   - Raw `model_p` gate trades but loses: YES 35–95c n=1,383, ROI **-2.70%** (CI -8.55% to +2.77%; p=0.308, q=0.543); YES 35–70c n=520, ROI +1.19% (CI -8.60% to +10.89%; p=0.774); YES all prices n=3,735, ROI **-7.72%** (CI -12.68% to -2.50%; p=0.004, q=0.018); all sides all prices gate ROI is negative (n=7,449, p<0.01 after BH).
   - `Y_head` and `MT_blend` gates are also negative after fees (YES all prices ROI -10.38% and -12.40% respectively; BH-significant negative for outcome head; all sides all prices `MT_blend` ROI −3.96%, q=0.022).
   - **Maker simulation (mandatory FBQ-400 simulator):** negative in both shadow anchor and own panel:
     - Shadow anchor (`fbq404_work/shadow_sim.parquet`, 9,989 rows, 10 dates, 435 games): L_bid fill 12.6%, maker ROI **-0.97%** (CI -6.23% to +3.74%; p=0.672); L_1c fill 25.1%, ROI **-1.78%** (CI -5.27% to +1.58%; p=0.885).
     - Own test panel (all sides 35–95c, 16,164 legs, 13 dates, 511 games): L_bid fill 24.2%, hit 0.712 vs all 0.767 (adverse selection -5.5pp; vs mid -1.7pp), maker ROI **-2.48%** (CI -5.21% to +0.25%; p=0.985); L_1c fill 38.7%, ROI **-1.62%** (CI -3.55% to +0.20%; p=0.964). Fee-positive gated cells remain negative (L_bid -1.99%; L_1c -0.28%; neither significant positive).
3. **Hidden locks (Test 3) — zero D_close_cal legs.**
   - In YES 0.35–0.70 (`n=1,703`), `D_close_cal` gate `pred_close >= ask + 0.15` selects **0 legs** (also 0 on all-sides 35–70c). `D_close_raw`, `MT_blend`, `entry_mid` and `B1` also select **0**.
   - Raw `model_p` selects 251/1,703 (14.7%): mean pred 0.786, ask 0.558, fee 0.020, empirical hit **0.586** (95% CI 0.489–0.687), mean `y − ask − fee` +0.0081, ROI **+1.41%** (CI -15.28% to +18.29%; p=0.890, BH q=0.939) — not significant.
   - `Y_head`: 6 legs, hit 0.500, ROI -1.64% (p=0.939). Oracle close: only 2 legs (diagnostic only; hit 1.000, ROI +69.49%, q<0.0005; not a deployable signal).
4. **Multiple testing:** 271 tests total (families: 160 Test-1 calibration, 74 Test-2 gate, 6 Test-3 hidden-lock, 14 own-maker, 14 shadow-maker, 3 historical gate diagnostic). BH and Holm applied within every family and globally. **No positive executable trading test survives BH/Holm at 5%.** The only BH-positive gate/hidden results are negative gate ROI for raw/outcome models (losses) and the n=2 oracle-close hidden-lock diagnostic. The oracle-close gate on YES all prices is +7.15% (CI −1.25% to +14.92%; p=0.096, BH q=0.273) and on all sides all prices +4.10% (CI −0.18% to +8.67%; p=0.059, q=0.199) — even perfect knowledge of the future close mid does not survive multiplicity or conservative CIs.

## 2. Data & Audit

| Check | Result |
|---|---|
| Kalshi quote panel source | `research/freebuff_runs/fbq950_work/quotes_compact.parquet` (derived from `quote_time_log` + `results.jsonl`) |
| Full quote rows / yes tickers / ET dates | 1,578,500 yes rows / 71,215 tickers / 24 ET dates (2026-12-03..2026-12-27) |
| Settled Kalshi panel (cutoff ET date ≤ 2026-12-26) | 28,200 yes tickers / 56,400 side legs / 21 ET dates (2026-12-03..2026-12-26); hard cutoff 2026-12-26, 2026-12-27 excluded |
| Coverage guardrail (≥15 dates, ≥23k legs) | PASS (`full_f3_coverage_15dates_23klegs = True`) |
| Kalshi train/test split | train ET ≤ 2026-12-10 (21,672 legs), test ET ≥ 2026-12-11 (34,728 legs); zero date overlap |
| Historical panel (derived from `odds_hist.db`, read-only) | 26,796 rows / 16,286 canonical entry+close rows; seasons 2024-25 & 2025-26; dates 2025-01-01..2026-04-16 (2023-24 excluded: single-snapshot events cannot form entry→close) |
| Historical holdout | train ET < 2025-12-01 (17,144 rows); test canonical ET ≥ 2025-12-01 (5,627 band 35–95c rows, 66 dates, 100 events) |
| B1 sharp-close audit | 866 / 29,433 Kalshi tickers matched; 454 test YES 35–95c legs (81 games / 8 dates); partial coverage |
| No synthetic-ask rows | PASS — no `translated_main_fair`; Kalshi uses real asks, historical uses real-vig consensus |
| ET join guardrail | PASS — `et_date` already derived from `game_start_utc → America/New_York`; no UTC `[:10]` slicing |

## 3. Methods (final run)

- **Close-distillation heads:** LightGBM cross-entropy regressor on `close_mid` (Kalshi) / `close_fair` (historical) and binary outcome head on `y`; Platt calibration fit on 5-fold game-grouped out-of-fold train predictions; `MT_blend` blends the calibrated logits with train-OOF log-loss weight (Kalshi w=0.55; historical w=1.00); placebo shuffles close within ET date, refits 3 seeds, and flows through the same heads/calibration.
- **Features (entry-time only):** entry ask/mid, model_p, spread, bid/ask size and `ask_size_share`/book imbalance, line and line move, volume/OI and changes, minutes-to-tip/first-snapshot timing, injury/proj-minutes/role/rest/position (where present), sport/series/market type. Close fields are targets only, never features.
- **Inference:** 2,000-replicate game- and date-clustered bootstrap; conservative CI = union of gid/date CIs; p = max of gid/date two-sided bootstrap p; BH and Holm within family and globally across all tests.
- **Fees:** exact Kalshi ceil fee per contract (`ceil(rate * p * (1-p) * 100)/100`): taker 7%, maker 1.75%. Maker-priced claims use mandatory `research/freebuff_runs/fbq667_work/maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` and on the standardized own test panel, with strict future-min-ask crossing (L_bid and L+1c).
- **Walk-forward:** historical expanding-window folds with zero-overlap test windows: WF1 train <2025-05-01 → test 2025-09-01..2025-12-01; WF2 train <2025-12-01 → test 2025-12-01..2026-02-01; WF3 train <2026-02-01 → test ≥2026-02-01.

### Test 1 calibration detail (primary universes)

| Dataset / universe | Model | n | Brier | Log-loss | ECE10 | Mean pred | Hit |
|---|---:|---:|---:|---:|---:|---:|---:|
| Kalshi YES 35–95c (`n=6,491`) | `D_close_cal` | 6,491 | 0.1650 | 0.5053 | 0.0076 | 0.745 | 0.741 |
| Kalshi YES 35–95c (`n=6,491`) | `entry_mid_p` | 6,491 | 0.1651 | 0.5053 | 0.0069 | 0.742 | 0.741 |
| Kalshi YES 35–95c (`n=6,491`) | `D_close_raw` | 6,491 | 0.1650 | 0.5052 | 0.0092 | 0.741 | 0.741 |
| Kalshi YES 35–95c (`n=6,491`) | `D_placebo_cal` | 6,491 | 0.2502 | 0.6935 | 0.2411 | 0.500 | 0.741 |
| Kalshi YES 35–95c (`n=6,491`) | `raw_model_p` | 4,404 | 0.1791 | 0.5540 | 0.0448 | 0.730 | 0.740 |
| Kalshi YES 35–95c (`n=6,491`) | `Y_head` | 6,491 | 0.1668 | 0.5103 | 0.0171 | 0.729 | 0.741 |
| Kalshi YES 35–95c (`n=6,491`) | `MT_blend` | 6,491 | 0.1652 | 0.5058 | 0.0085 | 0.738 | 0.741 |
| Kalshi YES 35–95c (`n=6,491`) | `oracle_close_p_diagnostic` | 6,491 | 0.1640 | 0.5024 | 0.0078 | 0.742 | 0.741 |
| Kalshi all sides 35–95c (`n=16,164`) | `D_close_cal` | 16,164 | 0.1531 | 0.4766 | 0.0078 | 0.767 | 0.767 |
| Kalshi all sides 35–95c (`n=16,164`) | `entry_mid_p` | 16,164 | 0.1532 | 0.4768 | 0.0069 | 0.764 | 0.767 |
| Kalshi all sides 35–95c (`n=16,164`) | `D_placebo_cal` | 16,164 | 0.2500 | 0.6931 | 0.2671 | 0.500 | 0.767 |
| Historical canonical 35–95c (`n=5,627`) | `D_close_cal` | 5,627 | 0.2440 | 0.6810 | 0.0217 | 0.510 | 0.511 |
| Historical canonical 35–95c (`n=5,627`) | `entry_fair_p` | 5,627 | 0.2442 | 0.6813 | 0.0152 | 0.510 | 0.511 |
| Historical canonical 35–95c (`n=5,627`) | `first_fair_p` | 5,048 | 0.2487 | 0.6905 | 0.0153 | 0.501 | 0.511 |
| Historical canonical 35–95c (`n=5,627`) | `raw_price_p` | 5,627 | 0.2452 | 0.6834 | 0.0334 | 0.545 | 0.511 |
| Historical canonical 35–95c (`n=5,627`) | `sharp_fair_p` | 3,689 | 0.2424 | 0.6776 | 0.0258 | 0.514 | 0.516 |
| Historical canonical 35–95c (`n=5,627`) | `D_placebo_cal` | 5,627 | 0.2500 | 0.6932 | 0.0111 | 0.500 | 0.511 |

Walk-forward folds (band 35–95c):

| Fold | Train rows | Test band n | Games | Dates | D_close_cal Brier | entry_fair Brier | Placebo Brier |
|---|---:|---:|---:|---:|---:|---:|---:|
| WF1 (`2025-05-01` → `2025-09-01..2025-12-01`) | 4,526 | 7,360 | 93 | 45 | 0.2477 | 0.2474 | 0.2500 |
| WF2 (`2025-12-01` → `2025-12-01..2026-02-01`) | 17,144 | 3,939 | 63 | 34 | 0.2447 | 0.2447 | 0.2500 |
| WF3 (`2026-02-01` → `2026-02-01..2099-01-01`) | 23,954 | 1,688 | 37 | 32 | 0.2427 | 0.2428 | 0.2500 |
| Pooled | — | 12,987 | 193 | 111 | 0.2461 | 0.2460 | 0.2500 |

Sports breakdown (Brier `D_close_cal`): Kalshi YES 35–95c — NBA n=3,358 vs entry mid Δ -0.00007 (p=0.319), vs raw model_p Δ -0.00819 (BH q=0.036); NCAAB n=3,050 vs mid Δ -0.00004 (p=0.842), vs raw Δ -0.01579 (q=0.039); NHL n=83 vs mid Δ -0.00053 (p=0.298). Historical by sport: NBA n=2,726 vs entry fair Δ -0.00042 (p=0.043, q=0.069); NFL n=2,087 Δ +0.00017; NHL n=814 Δ +0.00004. After Holm across all tests, main calibration contrasts vs raw model_p/placebo/first fair/raw price remain significant; no sport slice or mid contrast survives Holm.

### Test 2 / maker / hidden-lock tables

| Gate / cell | n gate / eval | Coverage | Hit | Mean ask | Mean fee | ROI | 95% CI (conservative) | p (max gid/date) |
|---|---:|---:|---:|---:|---:|---:|---|---:|
| D_close_cal YES 35–95c taker t>0 | 0 / 6,491 | 0.0% | — | — | — | — | — | — |
| D_close_cal YES 35–70c taker t>0 | 0 / 1,703 | 0.0% | — | — | — | — | — | — |
| D_close_cal all sides 35–95c taker t>0 | 3 / 16,164 | 0.02% | 0.667 | 0.480 | 0.020 | +33.3% | −100% to +117.4% | 0.565 |
| raw model_p YES 35–95c taker t>0 | 1,383 / 6,491 | 21.3% | 0.742 | 0.746 | 0.017 | −2.70% | −8.55% to +2.77% | 0.308 (BH q=0.543) |
| raw model_p YES 35–70c taker t>0 | 520 / 1,703 | 30.5% | 0.633 | 0.605 | 0.020 | +1.19% | −8.60% to +10.89% | 0.774 (BH q=0.819) |
| raw model_p YES all-price taker t>0 | 3,735 / 17,364 | 21.5% | 0.355 | 0.370 | 0.014 | **−7.72%** | −12.68% to −2.50% | 0.004 (BH q=0.019) |
| Y_head YES all-price taker t>0 | 3,220 / 17,364 | 18.5% | 0.256 | 0.271 | 0.014 | **−10.38%** | −17.20% to −4.55% | 0.003 (q=0.016) |
| MT_blend YES all-price taker t>0 | 648 / 17,364 | 3.7% | 0.307 | 0.336 | 0.015 | **−12.40%** | −21.45% to −3.17% | 0.006 (q=0.022) |
| Oracle close YES all-price taker t>0 (diagnostic) | 947 / 17,364 | 5.5% | 0.527 | 0.476 | 0.015 | +7.15% | −1.25% to +14.92% | 0.096 (BH q=0.273) |
| Oracle close all-sides all-price taker t>0 (diagnostic) | 2,362 / 34,728 | 6.8% | 0.610 | 0.571 | 0.015 | +4.10% | −0.18% to +8.67% | 0.059 (q=0.199) |
| Maker own L_bid 35–95c | 3,904 fills / 16,164 | 24.2% fill | 0.712 | 0.779 (mean L=0.748) | 0.010 | −2.48% | −5.21% to +0.25% | 0.985 |
| Maker own L_1c 35–95c | 6,252 fills / 16,164 | 38.7% fill | 0.749 | 0.779 (mean L=0.755) | 0.010 | −1.62% | −3.55% to +0.20% | 0.964 |
| Maker own fee-positive gate L_bid | 1,854 fills / 10,908 | 17.0% fill | 0.728 | 0.797 | 0.010 | −1.99% | −5.78% to +1.64% | 0.857 |
| Maker own fee-positive gate L_1c | 1,593 fills / 6,529 | 24.4% fill | 0.752 | 0.789 | 0.010 | −0.28% | −3.63% to +3.23% | 0.552 |
| Maker own 35–70c L_bid | 1,198 fills / 3,614 | 33.2% fill | 0.495 | 0.540 | 0.010 | −5.73% | −12.49% to +0.90% | 0.972 |
| Maker own 35–70c L_1c | 1,527 fills / 3,614 | 42.3% fill | 0.510 | 0.540 | 0.010 | −4.09% | −9.50% to +1.30% | 0.941 |
| Shadow anchor L_bid overall | 1,260 fills / 9,989 | 12.6% fill | 0.527 | 0.514 (mean L=0.497) | 0.010 | −0.97% | −6.23% to +3.74% | 0.672 |
| Shadow anchor L_1c overall | 2,508 fills / 9,989 | 25.1% fill | 0.510 | 0.514 (mean L=0.502) | 0.010 | −1.78% | −5.27% to +1.58% | 0.885 |
| Hidden lock D_close_cal YES 35–70c gap≥15c | 0 / 1,703 | 0.0% | — | — | — | — | — | — |
| Hidden lock raw model_p YES 35–70c gap≥15c | 251 / 1,703 | 14.7% | 0.586 | 0.558 | 0.020 | +1.41% | −15.28% to +18.29% | 0.890 (BH q=0.939) |
| Hidden lock Y_head YES 35–70c gap≥15c | 6 / 1,703 | 0.4% | 0.500 | 0.488 | 0.020 | −1.64% | −100% to +156% | 0.939 |

Maker note: own-panel filled-cohort adverse selection is **-5.5pp** for L_bid (fill hit 0.712 vs all 0.767) and **-1.8pp** for L_1c; own 35–70c maker ROI is -5.73% (L_bid) / -4.09% (L_1c). Own hidden-lock maker gate (`pred − L − maker fee ≥ 0.15`, asks 35–70c) selects only 38 L_bid / 36 L_1c rows and gets **0 fills** in both. Shadow anchor and own simulator outputs include fill-conditional adverse selection (`adv_vs_mid_filled` = -0.14%/-0.20% shadow; own −1.72%/−0.65%). Historical gate diagnostic: D_close_cal 0/5,627 legs; raw model_p 2 legs ROI −100%; Y_head 916 legs ROI −10.80% (BH q=0.0045); placebo 1,165 legs ROI −6.22% (q=0.043).

## 4. Guardrail Audit (CoS-064 + task rules)

- **No `translated_main_fair` / synthetic zero-vig:** PASS — not read; Kalshi uses real asks; historical uses real-vig consensus; raw price vs fair separated.
- **ET conversion + full F3 coverage:** PASS — no UTC date slicing; `quotes_compact` has 24 ET dates / 71,215 tickers / 1,578,500 yes quote rows; settled panel has 21 ET dates / 28,200 yes tickers (56,400 side legs) within the hard 2026-12-26 cutoff, clearing 15+ dates and 23k+ legs.
- **Maker-priced claims must use FBQ-400 simulator:** PASS — ran `fbq667_work/maker_fill_simulator.py` on mandatory `fbq404_work/shadow_sim.parquet` (9,989 rows, 10 dates, 435 games) and on own standardized test panel (16,164 rows, 13 dates, 511 games), strict future-min-ask crossing rule, exact ceil maker 1.75% and taker 7%, fill adverse selection measured. Negative in every cell.
- **Read-only DBs / no live changes:** PASS — parquet/JSONL read only (historical panel is derived from `odds_hist.db`; no DB writes); no bets, APIs, secrets, recorders, live model edits, git commit/push.
- **No-overwrite guard:** PASS — `git ls-files --error-unmatch` confirmed the report path was untracked; final paths were free/untracked.
- **Disk hygiene:** PASS — intermediate prediction and panel dumps removed after evaluation; only compact eval JSONs, audit JSONs, scripts, and logs remain in `research/freebuff_runs/fbq_ac1229_2_work/`.

## 5. Limitations

- Settled Kalshi Dec-2026 holdout contains only NBA/NHL player props and NCAAB game lines; no settled NFL and no settled NBA/NHL game lines in the 6h entry join, so gate results do not generalize to those markets.
- B1 real-vig close coverage is thin (454 test YES band legs; 8 dates, props only; no NCAAB/game lines), so the B1 comparison is low-power and cannot rule out a small B1 advantage.
- Historical `odds_hist` entry-to-close panel covers 2024-25 and 2025-26 only (2023-24 has single-snapshot events and cannot form entry→close); historical gate is a book-price proxy diagnostic, not executable Kalshi trading.
- Kalshi has a single chronological split (train ≤ Dec 10, test ≥ Dec 11) due to a short Dec-2026 sample; multi-season zero-overlap walk-forward is on the historical panel. Close-distilled predictions essentially collapse to the entry mid, so fee/spread dominates any remaining residual.

## 6. Verdict & Next Branch

**Verdict: DEPLOYABLE FIX (calibration only; NO EXECUTABLE EDGE).**  
Close distillation is a strong denoiser/calibrator relative to raw `model_p` (Kalshi common-subset Brier 0.1650 vs 0.1791; BH q<0.0005; same direction in historical and walk-forward), but it adds nothing over entry mid and produces **zero** fee-adjusted taker/hidden-lock legs on the distilled model; maker simulation is negative after adverse selection. Deploy only as a calibration fix: replace raw `model_p` in fair-value/EV contexts with a mid-anchored/Platt-calibrated probability (or simply the book mid), not as a trading signal.

**Next branch:** Residual close-drift branch (not direct close-level distillation): model the target close_mid - entry_mid (logit difference) using pre-entry quote path/orderbook imbalance, volume/OI, injury/lineup/rest/role and model-vs-mid features, with chronological holdout + game/date cluster bootstrap, BH/Holm, and an oracle ceiling; pursue only if the predicted residual clears full taker/maker fees and spread after multiplicity correction. Otherwise retire close-level distillation as a trading signal and keep the calibrated/mid-anchored probability for fair-value display only.

## 7. Artifacts

- Final report: `research/freebuff_runs/fbq_ac1229_2_close_distilled_leg_model.md`
- Final JSON: `research/freebuff_runs/fbq_ac1229_2_close_distilled_leg_model.json`
- Work scripts & compact eval JSONs: `research/freebuff_runs/fbq_ac1229_2_work/` (`prep_kalshi.py`, `prep_hist.py`, `build_b1.py`, `analysis.py`, `write_final_report.py`; `analysis_results.json`, `analysis.log`, `hist_prep_audit.json`, `kalshi_prep_audit.json`, `b1_audit.json`). Intermediate parquet/prediction dumps were removed per disk hygiene; shared input parquets untouched.
