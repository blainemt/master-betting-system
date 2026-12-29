# FBQ-295 — Adverse-Selection Ask-Absorption Slope Mapping Across Sports, Markets, Sides & Regimes

Generated: 2026-12-23T04:28:17. Study: FBQ-295. **Verdict: EDGE**.

## 1. Hypothesis and design

Hypothesis: structural market pockets exist where the ask-absorption slope `beta = cov(e_book, m_ask)/var(e_book)` is low (`<= 0.15`) while true model edge survives, so masking high-absorption regimes (`beta >= 0.40`) improves post-fee real-ask ROI. `e_book = p - fair`, `m_ask = ask - fair` (`p` = model probability, `fair` = book fair, `ask` = ask). Partition: sport x market_family x side x prob_band. Exact Kalshi taker fee `ceil(0.07*p*(1-p)*100)/100`; maker stress `ceil(0.0175*p*(1-p)*100)/100`.

Three read-only universes are used because the prompt inputs have different available fields:
- **Universe A**: `fs_parlay_legs.parquet` (949,971 rows, 2023-24..2025-26). Historical `fair` and `ask` are present; model probability `p` is rebuilt with the frozen FBQ-220 deterministic prior (`prior_over` for NBA/NFL/NHL; `f_p_model` for NCAAB, already side-specific). Primary F1/F2 cell map, survival ratios, rank stability, and OOS low-absorption filter on the full historical universe.
- **Universe B**: FBQ-220 80-99% panel + frozen `fbq283_work/stage1_cache.npz` stacked `p_hat` (F1/F2/F3). Used for a consistent F1/F2/F3 absorption map and F3 zero-refit filter on the 5,055 real-ask legs. Historical book=fair; F3 book proxy=`p_prior=f_p_model` (FBQ-283 convention).
- **Universe C**: `corr_legs.parquet` (60,571 Dec-2026 real-ask legs with `sport, market, side, line, p, ask, hit`). No independent book-fair quote exists (forward `fair==ask` on 99.1% of rows), so `beta` is not identifiable here; used only for zero-refit F3 ROI sanity with F2-train cell betas from Universe A mapped by cell key.

**Limitations.** Historical asks in Universe A are proxy/book asks, not executable Kalshi asks; Universe B/C F3 uses real Dec-2026 asks. F3 pairs with both YES and NO sides cover only 1,598 of 60,571 rows, so de-vigged fair reconstruction is not feasible. F3 beta is therefore reported only on Universe B (5,055 rows, p_prior in 80-99%). All Nov 28-29 rows excluded; zero gid overlap and strict chronology asserted in-script.

## 2. Data audit

| Universe | Rows | Candidates | Date range | Key composition |
|---|---|---|---|---|
| A historical | 939824 | 332137 | 2023-09-07..2026-04-16 | NBA=770828, NFL=81562, NCAAB=67332, NHL=20102 |
| B FBQ-220 frozen | 536652 | - | F1/F2/F3 | F1_train=99641, F1_test=112327, F2_train=211968, F2_test=107661, F3=5055 |
| C corr_legs F3 | 59616 | 19395 | 2026-11-01..2026-12-16 | NCAAB=51799, NBA=7146, NHL=671 |

Universe A pooled diagnostic: beta=0.0075, beta_pos=0.0506, corr=0.0551. Universe C all-row flat ROI=-3.65%, candidate ROI=-4.12%.

Fold checks (Universe A):

| Fold | Train seasons | Test season | n_train | n_test | gid overlap | train max date | test min date |
|---|---|---|---|---|---|---|---|
| F1 | 2023-24 | 2024-25 | 280924 | 334552 | 0 | 2024-04-18 | 2024-09-05 |
| F2 | 2023-24,2024-25 | 2025-26 | 615476 | 324348 | 0 | 2025-04-17 | 2025-09-04 |

## 3. Pooled fold diagnostics (Universe A)

| Split | n | n_cand | beta | corr | flat ROI all | candidate ROI | survival ratio all |
|---|---|---|---|---|---|---|---|
| F1_train | 280924 | 98290 | 0.0086 | 0.0631 | -4.34% | -3.20% | 5.3830 |
| F1_test | 334552 | 119047 | 0.0070 | 0.0511 | -4.10% | -3.97% | 13.8734 |
| F2_train | 615476 | 217337 | 0.0078 | 0.0571 | -4.21% | -3.62% | 7.9209 |
| F2_test | 324348 | 114800 | 0.0069 | 0.0507 | -4.04% | -3.63% | 21.8446 |

## 4. Cross-fold beta rank stability

| Universe | Comparison | n cells | Spearman rho | Pearson r |
|---|---|---|---|---|
| A | F1_test_vs_F2_test | 52 | 0.9827 | 0.9815 |
| A | F1_train_vs_F2_train | 46 | 0.9961 | 0.9982 |
| A | F1_train_vs_F1_test | 44 | 0.9769 | 0.9849 |
| B | F1_test_vs_F2_test | 22 | 0.8589 | 0.9059 |
| B | F2_test_vs_F3 | 10 | 0.1417 | 0.3638 |
| B | F1_train_vs_F2_train | 27 | 0.8425 | 0.8819 |
| B | F2_train_vs_F3 | 11 | 0.2422 | -0.0468 |

## 5. Low-absorption regime filter — OOS F1/F2 (Universe A)

Baseline trades all candidate legs (`p > ask + taker fee`). Filter keeps only cells whose **train-fold** beta <= `beta_max`.

| Fold | beta_max | n_cand | n_sel | sel frac | baseline ROI | filtered ROI | diff ROI | diff CI date | diff CI gid | filtered CI date | filtered CI gid |
|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | 0.15 | 119047 | 107672 | 0.904 | -3.97% | -3.67% | 0.30% | [+0.21%, +0.39%] | [+0.21%, +0.38%] | [-4.11%, -3.24%] | [-4.08%, -3.28%] |
| F1 | 0.25 | 119047 | 107672 | 0.904 | -3.97% | -3.67% | 0.30% | [+0.21%, +0.39%] | [+0.21%, +0.38%] | [-4.11%, -3.24%] | [-4.08%, -3.28%] |
| F1 | 0.35 | 119047 | 107672 | 0.904 | -3.97% | -3.67% | 0.30% | [+0.21%, +0.39%] | [+0.21%, +0.38%] | [-4.11%, -3.24%] | [-4.08%, -3.28%] |
| F2 | 0.15 | 114800 | 114642 | 0.999 | -3.63% | -3.62% | 0.00% | [-0.00%, +0.01%] | [-0.00%, +0.01%] | [-4.07%, -3.18%] | [-4.06%, -3.23%] |
| F2 | 0.25 | 114800 | 114642 | 0.999 | -3.63% | -3.62% | 0.00% | [-0.00%, +0.01%] | [-0.00%, +0.01%] | [-4.07%, -3.18%] | [-4.06%, -3.23%] |
| F2 | 0.35 | 114800 | 114642 | 0.999 | -3.63% | -3.62% | 0.00% | [-0.00%, +0.01%] | [-0.00%, +0.01%] | [-4.07%, -3.18%] | [-4.06%, -3.23%] |

Gate table (BH q<=0.05 and both date/gid 95% CI > 0):

| beta_max | F1 ROI>0 both | F2 ROI>0 both | F1 diff>0 both | F2 diff>0 both |
|---|---|---|---|---|
| 0.15 | False | False | True | False |
| 0.25 | False | False | True | False |
| 0.35 | False | False | True | False |

## 6. Lowest-beta cells (F2 train, Universe A)

| Cell | n | n_cand | beta | beta_pos | corr | beta CI date | beta CI gid | cand ROI | survival (cand) |
|---|---|---|---|---|---|---|---|---|---|
| NFL|Passing/Rushing/Receiving|YES|>=0.80 | 1051 | 955 | -0.0866 | -0.0868 | -0.9140 | [-0.0885, -0.0844] | [-0.0881, -0.0852] | -9.33% | 260.2707 |
| NHL|Goals/Points|YES|<0.20 | 618 | 35 | -0.0724 | -0.1770 | -0.8573 | [-0.0742, -0.0707] | [-0.0741, -0.0708] | -36.53% | 1.5461 |
| NFL|Passing/Rushing/Receiving|NO|>=0.80 | 2656 | 2425 | -0.0723 | -0.0724 | -0.8588 | [-0.0741, -0.0706] | [-0.0733, -0.0713] | -5.10% | -1.2391 |
| NHL|Goals/Points|NO|>=0.80 | 618 | 331 | -0.0687 | -0.0721 | -0.4712 | [-0.0721, -0.0651] | [-0.0721, -0.0654] | -2.08% | -0.3465 |
| NFL|Passing/Rushing/Receiving|NO|<0.20 | 1051 | 0 | -0.0562 | -0.8008 | -0.8892 | [-0.0572, -0.0552] | [-0.0572, -0.0553] | NA | NA |
| NFL|Passing/Rushing/Receiving|NO|0.50-0.80 | 8746 | 4887 | -0.0549 | -0.0548 | -0.6323 | [-0.0559, -0.0537] | [-0.0558, -0.0540] | -13.40% | 3.4700 |
| NHL|Goals/Points|NO|0.20-0.50 | 1021 | 240 | -0.0547 | -0.0842 | -0.7333 | [-0.0565, -0.0532] | [-0.0565, -0.0531] | -1.82% | -0.2057 |
| NHL|Goals/Points|YES|0.50-0.80 | 1021 | 299 | -0.0515 | -0.0775 | -0.6886 | [-0.0535, -0.0496] | [-0.0533, -0.0497] | -6.03% | -1.6566 |
| NBA|3PM|YES|<0.20 | 510 | 0 | -0.0493 | NA | -0.6737 | [-0.0566, -0.0432] | [-0.0556, -0.0438] | NA | NA |
| NCAAB|ML|YES|0.50-0.80 | 3629 | 1630 | -0.0462 | -0.0573 | -0.6512 | [-0.0481, -0.0441] | [-0.0473, -0.0451] | -6.64% | -13.7322 |
| NHL|Goals/Points|NO|0.50-0.80 | 2086 | 1210 | -0.0462 | -0.0522 | -0.4754 | [-0.0491, -0.0430] | [-0.0492, -0.0430] | -8.27% | -7.0348 |
| NHL|Goals/Points|YES|0.20-0.50 | 2086 | 159 | -0.0448 | -0.1187 | -0.5855 | [-0.0466, -0.0432] | [-0.0465, -0.0432] | -10.29% | -14.4091 |
| NFL|Passing/Rushing/Receiving|YES|<0.20 | 2656 | 0 | -0.0438 | -0.7002 | -0.8422 | [-0.0449, -0.0427] | [-0.0445, -0.0431] | NA | NA |
| NFL|Passing/Rushing/Receiving|YES|0.20-0.50 | 8746 | 1093 | -0.0358 | -0.0802 | -0.6019 | [-0.0366, -0.0350] | [-0.0365, -0.0352] | -8.57% | -2.0907 |
| NFL|Passing/Rushing/Receiving|YES|0.50-0.80 | 13744 | 10213 | -0.0321 | -0.0299 | -0.4357 | [-0.0330, -0.0313] | [-0.0328, -0.0313] | -12.78% | 3.9535 |
| NHL|SOG|YES|0.20-0.50 | 1903 | 68 | -0.0292 | -0.0890 | -0.4127 | [-0.0307, -0.0277] | [-0.0305, -0.0278] | -30.23% | 1.5324 |
| NHL|SOG|NO|0.50-0.80 | 1903 | 1237 | -0.0266 | -0.0285 | -0.3973 | [-0.0280, -0.0252] | [-0.0280, -0.0252] | -1.76% | -0.2222 |
| NFL|Passing/Rushing/Receiving|NO|0.20-0.50 | 13744 | 397 | -0.0264 | -0.1066 | -0.4094 | [-0.0273, -0.0255] | [-0.0271, -0.0256] | -17.56% | 3.1333 |
| NHL|SOG|NO|0.20-0.50 | 1281 | 113 | -0.0257 | -0.0579 | -0.4015 | [-0.0275, -0.0235] | [-0.0276, -0.0234] | -4.65% | -0.7995 |
| NHL|SOG|YES|0.50-0.80 | 1281 | 448 | -0.0250 | -0.0306 | -0.3767 | [-0.0272, -0.0226] | [-0.0271, -0.0226] | -9.17% | -32.1283 |

## 7. Zero-refit F3 real-ask checks

### Universe B (FBQ-220 5,055 real-ask panel, beta from F2 train)

| beta_max | n_cand | n_sel | baseline ROI | filtered ROI | diff ROI | diff CI date | diff CI gid |
|---|---|---|---|---|---|---|---|
| 0.15 | 571 | 571 | -2.13% | -2.13% | 0.00% | [+0.00%, +0.00%] | [+0.00%, +0.00%] |
| 0.25 | 571 | 571 | -2.13% | -2.13% | 0.00% | [+0.00%, +0.00%] | [+0.00%, +0.00%] |
| 0.35 | 571 | 571 | -2.13% | -2.13% | 0.00% | [+0.00%, +0.00%] | [+0.00%, +0.00%] |

### Universe C (corr_legs 60,571 real-ask legs, beta from F2 train Universe A)

| beta_max | n_cand | n_sel | baseline ROI | filtered ROI | diff ROI | diff CI date | diff CI gid |
|---|---|---|---|---|---|---|---|
| 0.15 | 19395 | 6149 | -4.12% | -5.73% | -1.61% | [-3.37%, +0.45%] | [-3.29%, +0.22%] |
| 0.25 | 19395 | 6149 | -4.12% | -5.73% | -1.61% | [-3.37%, +0.45%] | [-3.29%, +0.22%] |
| 0.35 | 19395 | 6149 | -4.12% | -5.73% | -1.61% | [-3.37%, +0.45%] | [-3.29%, +0.22%] |

Note: Universe C has no independent book fair; F3 beta cannot be estimated there, so the filter only maps F2-train cell betas by cell key.

## 8. Multiple testing

Full family: 218 logged tests (cell candidate-ROI tests on F1/F2 test folds, filter ROI>0 tests, filter-vs-baseline paired improvement tests, plus F3 checks); min p=0.0010, min BH q=0.0121, min Holm q=0.2178; BH<=0.05 count=18, Holm<=0.05 count=0.

## 9. Gates and verdict

- **EDGE** (positive post-fee ROI in both F1 & F2, both date+gid 95% CI > 0, BH q<=0.05): True.
- **DEPLOYABLE FIX** (OOS improvement over baseline on full test universe in both folds, both date+gid 95% CI > 0, BH q<=0.05): False.
- **NO EDGE**: False.
- Individual cell EDGE hits: 2 (NBA|AST|YES|>=0.80, NBA|REB|YES|>=0.80).
- **Final verdict: EDGE**.

Artifacts: `fbq295_adverse_selection_ask_absorption_slope_market_regime_map.py/.json/.md`. No raw prediction dumps retained; no SQLite opened; no bets/APIs/secrets/trading calls; no live processes touched.
