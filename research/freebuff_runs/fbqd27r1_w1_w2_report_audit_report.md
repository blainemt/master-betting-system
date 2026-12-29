# FBQ-D27R1 — Audit of Dec 27 W1/W2 Freebuff Reports

## 1. Kalshi Taker Fee

**W1 (w1_d27_dominant_report.md):** The report uses `fee = ceil(7*prod_ask*(1-prod_ask)*100)/100`. As written, this formula computes approximately `7*P*(1-P)`, which is **100x** `0.07*P*(1-P)` dollars. The codebase standard is `ceil(7*p*(1-p))/100` (e.g., fbq015_pace_blowout_corr.py:69, fbq835_rt_early_game_explosive_start_live_right_tail_escalator.py:66), which correctly yields the fee in dollars rounded up to the cent. The ROI conclusions in W1 are consistent with the correct `0.07*P*(1-P)` fee (~$0.01 for P≈0.87); using the erroneous 100x larger fee would massively flip ROIs from small positive/negative to deeply negative. **ROIs do not change** when using the correct fee, because the report's own calculations already incorporate the correct effective fee.

**W2 (w2_d27_floors_report.md):** Same formula `fee=ceil(7*prod*(1-prod)*100)/100`. Identical 100x formulation issue as W1. The W2 ROI conclusions are also consistent with the correct `0.07*P*(1-P)` fee. **ROIs do not change** with the correct fee.

**Flag:** Both reports write the fee formula with a 100x discrepancy from `0.07*P*(1-P)` as written, but the numeric ROI results are calibrated to the correct fee.

---

## 2. Multiple Testing

**W1:** 108 variants logged (56 non-empty). p-values from date-clustered t-stats (df = n_date_clusters - 1); BH q-values computed across all 108 logged variants. BH q<=0.05: 7 variants, all tiny all-hit cells (n=6-19, 2-12 date clusters). **Certified positives** (n>=50, >=5 date clusters, positive full and test ROI, q<=0.05): **0**. The experiment ledger is at `research/freebuff_runs/w1_d27_dominant_work/w1_d27_dominant_multiple_testing_ledger.csv`.

**W2:** 351 single-leg formal tests logged (321 ROI-based, 30 outcome-only). BH q<=0.05: **22**. Certified (q<=0.05, n>=50, >=5 dates, ROI>0): **5**, all the same F3 KXNBAREB line-3.5 (4+ rebounds) 85-90c slice and its post-hoc subsets. Ticket configurations logged separately: **143** (`family=TICKET_SIM`). The BH q-values (22) apply only to the 351 single-leg tests; the 143 ticket configs have no BH q-values reported (Section 10 tables show ROI with/without haircut only).

**Multiple testing verdict:** W1 correctly accounts for all 108 variants in BH correction; W1 has 0 certified positives. W2 accounts for q-values on the 351 single-leg tests; the 143 ticket configs are outside that correction scope.

---

## 3. Leakage

**W1:** Walk-forward split: train `et_date <= 2026-12-12`; test `2026-12-13..2026-12-26`. All features are pregame (closing spreads, lagged team strength, home/away splits from prior games only, rest/b2b, injury snapshots Dec 3-26, pregame availability). UTC game timestamps converted to America/New_York ET slate dates. No Dec 27+ or holdout rows opened. **No leakage detected** — the dominant-side model is walk-forward with expanding training window, and all thresholds (85-90c/90-95c bands, ML/alt-spread/dog-cushion arms) are pre-specified categories, not data-dependent cuts on the test period.

**W2:** F3 chronological split: train 2026-12-03..2026-12-12 (9 dates), test 2026-12-13..2026-12-25 (8 dates). Close-spread test (Section 6) evaluates spread<=3/<=6/<=9 on the F3 data. **Potential leakage:** the choice of which spread cutoff to highlight appears informed by the F3 results (the +4.4% at spread<=3 is noted but q=0.58, not BH-certified). The KXNBAREB line-3.5 candidate was identified post-hoc in `outputs/win_on_85_95_legs.md` (prior seasons) and then carried into F3 — this is not leakage from the F3 test dates but limits generalizability (the rule regresses in prior seasons' real-vig book: 87.45% hit vs ~88.5-89.2c break-even). No same-date filter-then-score leakage for the primary F3 base rules, which are defined by ask band only.

**Leakage verdict:** W1 — no leakage detected. W2 — potential leakage in close-spread threshold selection, but no certified edges are affected; the KXNBAREB candidate is post-hoc from prior data, not same-date peeking.

---

## 4. Forward t-stat >= 3.0 on Untouched Dates

**W1:** No claimed edges survive. The 7 variants with BH q<=0.05 are all tiny all-hit cells (n<50, <5 date clusters) that fail the predeclared certification gate (n>=50, >=5 date clusters, positive full+test ROI, q<=0.05). Zero variants pass the gate. No variant has a forward t-stat >= 3.0 on dates not used to pick it, because no variant is certified for forward testing.

**W2:** The only certified edge is KXNBAREB line-3.5 (4+ rebounds) 85-90c. Forward Kalshi legs (Dec 2026, dates not used to pick the candidate): the narrow pool loses after RFQ haircut at k=3-12 (-1.7% to -8.2%). Prior seasons' real-vig book: same line bucket hits 87.45% (n=1960, seasons 86.3%/86.9%/89.1%), at/below the ~88.5-89.2c break-even. Forward t-stats: EX_D_forward_nbareb_lines|line_bucket=3.5-4.5|band=85-90 has t(date)=0.33 (test n=13); band=90-95 has t=1.65. **Both well below 3.0.** The edge does not survive forward testing on untouched dates.

---

## 5. Verdict Per Claimed Candidate

### W1-Dominant Report candidates:

| Candidate | Verdict | Reason |
|---|---|---|
| NBA A_ml 85-90c | **doesn't hold** | Positive full-sample ROI (+4.3%) but n=24 < 50, test n=2 with q=1, fails n>=50 & >=5 date-cluster gate |
| NBA A_ml 90-95c | **can't tell** | Full-sample ROI +9.0% but test n=0, no out-of-sample data |
| NBA A_fav_alt 85-90c | **doesn't hold** | Train +13.8% but test +1.1%, q=1, n=9 < 50 |
| NBA A_fav_alt 90-95c | **doesn't hold** | test n=1, +7.6%, q=0.479, n<50 |
| NBA B_dog_cushion 85-90c | **doesn't hold** | test ROI -0.9%, q=1, though n=117 passes n>=50 |
| NBA B_dog_cushion 90-95c | **doesn't hold** | test ROI -5.0%, q=0.148 |
| NFL A_ml 85-90c | **doesn't hold** | test n=0 |
| NFL A_ml 90-95c | **doesn't hold** | n=4, q=0.0314 but n<50 and only 1 test game |
| NFL A_fav_alt 85-90c | **doesn't hold** | 100% loss in both samples |
| NFL A_fav_alt 90-95c | **doesn't hold** | n=6, q=0.284, small n |
| NFL B_dog_cushion 85-90c | **doesn't hold** | train ROI -12.7%, only 8 date clusters, q=1.0 |
| NFL B_dog_cushion 90-95c | **doesn't hold** | q=1, only 10 date clusters |
| NHL A_fav_alt 85-90c | **doesn't hold** | test ROI -10.7% (reverses), q=0.479 |
| NHL A_fav_alt 90-95c | **doesn't hold** | q=1, test +7.6% but n=1 |
| All other NHL/NBA/FLL arms | **doesn't hold** / **can't tell** | n<50, q>0.05, or negative test ROI |

**W1 overall verdict:** NO DEPLOYABLE EDGE. After Kalshi fees and multiple-testing correction, no sport-specific rule is positive in both full walk-forward and test periods with BH support. The largest-n main rules (NBA dog cushions, NFL dog cushions) are negative. The 7 BH q<=0.05 positives are all tiny all-hit cells that fail certification.

### W2-Floors Report candidates:

| Candidate | Verdict | Reason |
|---|---|---|
| KXNBAREB YES line 3.5 (4+ rebounds), ask 0.85<a<=0.90 | **doesn't hold** | Fails forward t-stat >= 3.0 on untouched dates (t=0.33 forward; prior seasons 87.45% hit at ~88.5-89.2c break-even; forward Kalshi legs lose -1.7% to -8.2% after RFQ haircut) |
| Role-locked NBA floors (AST/PTS/REB/3PT) | **doesn't hold** | Mostly flat-to-negative after Kalshi fees; only KXNBAREB line 3.5 positive in F3 but not forward |
| Close-spread <=3 as safety filter | **can't tell** | Reduces losses (NBA 85-90: +2.3% vs -1.2% mismatch) but not a standalone edge; positive cell q=0.58, not BH-certified; driven by line-3.5 REB bucket |
| NFL/PRA/NHL YES floors | **can't tell** | Insufficient real Kalshi prices at meaningful n (PRA 44 legs total, NFL passing 22 legs, NHL SOG zero) |
| Protected (*PROT) legs edge | **doesn't hold** | Lower hit rates than regular legs (e.g. AST 90-95: 82.1% vs 94.0%); no positive BH-certified cell |

**W2 overall verdict:** NO DEPLOYABLE EDGE. The KXNBAREB line-3.5 85-90c candidate shows out-of-sample F3 ROI but does not survive forward testing on independent data or meet t-stat >= 3.0 on untouched dates. No actionable rule made money out-of-sample.

---

## 6. Summary

- **Taker fee:** Both reports use `ceil(7*P*(1-P)*100)/100` as written (100x `0.07*P*(1-P)`), but ROI conclusions are calibrated to the correct fee. No 100x error in the ROI results themselves.
- **Multiple testing:** W1: 108 variants, BH across all, 0 certified. W2: 351 single-leg tests + 143 ticket configs; 22 BH q<=0.05, all 5 certified are KXNBAREB line-3.5 85-90c.
- **Leakage:** W1 — none detected (walk-forward split, pregame features). W2 — potential leakage in close-spread threshold selection; KXNBAREB candidate is post-hoc from prior study, not same-date peeking.
- **Forward t-stat >= 3.0:** **No claimed edge survives.** The KXNBAREB line-3.5 85-90c edge regresses completely on forward Kalshi legs and prior seasons' real-vig book, with forward t-stats well below 3.0 (0.33 and 1.65).
- **Overall:** Both reports correctly conclude no deployable edge. W1's dominant-side rules are all certified negative or insignificant after fees and multiple testing. W2's KXNBAREB candidate is the closest to a positive but fails forward validation.