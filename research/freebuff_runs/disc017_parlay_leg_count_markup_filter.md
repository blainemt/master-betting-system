# DISC-017 — Realized Combo Leg-Count Markup as a Walk-Forward Ticket Filter

**Date:** 2026-12-30 (America/Los_Angeles)  
**Status:** Research only; no bets, no live model/production changes, no SQLite DB opened, no writes outside `research/freebuff_runs/`.

**Verdict: INCONCLUSIVE**

The study cannot pass its pre-registered gates: (1) strict multi-season combo-fill walk-forward is impossible because real Kalshi combo fills with leg details exist only for a partial 2026 sample, and (2) the strict FBQ-033 price-band guard leaves only **9 qualifying slates** (all-legs-covered, n>=50 cells; 11 slates in any-cell sensitivity), below the required 30. Chronological 2026-only walk-forward folds show no robust, statistically supported ROI improvement from a leg-count cap; the one positive point estimate comes from 5 capped test tickets on 4 dates and remains deeply negative in absolute ROI.

---

## 1. Hypothesis and pre-registered test

Test whether leg-count markup on realized Kalshi combo fills supports a frozen, walk-forward leg-count cap that improves held-out **fee-adjusted ROI**, subject to the FBQ-033 price-band set guard.

Pre-registered pass rule:
- Strict multi-season walk-forward fit/evaluation (no fitting on Nov 28–29).
- Date-clustered 95% bootstrap CI lower bound > 0 on capped-vs-unfiltered ROI improvement.
- Multiple-testing correction (BH + Holm).
- Improvement survives fee/RFQ-haircut variants.
- Improvement over current production baseline.
- At least **30 qualifying slates** in the FBQ-033 price-band set; otherwise report **INCONCLUSIVE** rather than EDGE.

Matched fills: one ticket outcome per row; `fill_price` = realized combo fill price per $1 payout; `all_hit` = 1 if all legs settled hit; `allin_mandated` = fill + mandated taker fee `ceil(0.07 * p * (1-p) * 100)/100`; `fill_cost`/`fill_stake` in the panel are dollar-weighted fill records, while ticket-level ROI below uses the per-contract normalizations used in the FBQ-849 reference core definition.

---

## 2. Data and guardrail audit

### 2.1 Core panel
Source chain: `data/real_kalshi_combos.jsonl` (fills/grades/settlements) + extracted `data/kalshi_combo_legs.parquet` (`research/runpod_gpu/batch19_build/batch19_payload.tgz`), plus existing derived F3 panel.

| Metric | Value |
|---|---:|
| Total combo rows in panel | 555 |
| Combos with fill price | 528 |
| Combos with complete leg asks | 410 |
| Combos with settlement/grading | 451 |
| **Core analysis combos** (fill + complete asks + settled) | **321** |
| Core distinct ET slate dates | 41 |
| Core date range (ET) | 2026-10-21 to 2026-12-25 |
| Core leg rows | 10,371 |
| Core Nov 28–29 rows (excluded from fitting) | 25 |
| Pre-2026 combo fill timestamp rows | 0 |
| Combo timestamp year counts | `{2026: 2710}` across 1,587 dated rows |
| `fs_parlay_legs` seasons available | 2023-24, 2024-25, 2025-26 (single-leg consensus/book asks only; **no combo fill prices**) |

**Multi-season gate:** FAIL. `fs_parlay_legs` provides multi-season single-leg asks but no combo fill prices; `kalshi_combo_legs` / `real_kalshi_combos.jsonl` only contain 2026 combo fills. Therefore a strict N-2 → N-1 → N cross-season walk-forward is impossible. Only chronological within-2026 date-block walk-forward is reported below.

### 2.2 Guardrail compliance (CoS-064)
- **No zero-vig ROI claims:** FBQ-033 price-band cells were reconstructed only from `fs_parlay_legs` rows with `price_source != 'translated_main_fair'` (one-vig/real-ask sources `consensus_main`, `book_contract`, `book_game_contract`). Of 949,971 rows, 631,421 `translated_main_fair` rows were excluded, leaving 318,550 real-vig rows. No ROI/edge claim uses `translated_main_fair`.
- **ET date handling:** all ticket date joins use `slate_date` in America/New_York ET; `slate_date` matches `fill_date_et` across all 41 core dates; F3 panel ET-date check passed on every row. No raw UTC `[:10]` slicing was used.
- **F3 coverage:** `disc016_work/f3_selected.parquet` has 125,324 rows, 32,288 distinct leg tickers, 22 ET dates (2026-12-03 to 2026-12-27), passing the 15+ date / 23k+ leg gate. The panel is multi-date `quote_time_log` + `results.jsonl` derived, not single-date `real_kalshi_combos.jsonl`. Combo tickers are not F3 leg tickers; overlap is measured at the leg level (Section 3).
- **No maker ROI claims:** all ROI is fill/taker based with mandated fee; no `maker_fill_simulator` claim is made.

---

## 3. FBQ-033 price-band guard

FBQ-033 artifact was not present locally; the guard was reconstructed as sport × market × side × ask-band cells from the real-vig `fs_parlay_legs` panel using six bands `[0,.5), [.5,.7), [.7,.8), [.8,.9), [.9,.95), [.95,1]`. There are 92 total cells; 72 have cell n>=50 (strict covered-cell set). Of core combo legs, 69.8% map to an `fs_parlay_legs` sport×market key; 24.7% fall in an n>=50 covered cell and 31.9% in any non-empty cell.

| Guard definition | Tickets | Slates | Hits | Post-fee ROI |
|---|---:|---:|---:|---:|
| **Strict: all legs in covered cells (n>=50)** | **21** | **9** | 0 | -1.0000 |
| All legs in any non-empty cell | 25 | 11 | 1 | -0.1094 |
| Sensitive: any leg in covered cell (n>=50) | 242 | 37 | 4 | -0.5357 |
| Sensitive: any leg in any non-empty cell | 262 | 39 | 4 | -0.5919 |
| All legs in F3 real-ask panel | 56 | 8 | 0 | -1.0000 |
| Sensitive: any leg in F3 panel | 151 | 14 | 1 | -0.8517 |

**Guard result:** Under the pre-registered strict interpretation (**all legs must be in the FBQ-033 covered set**), only 9 slates qualify (11 with any-cell cells), far below 30. The lenient any-leg sensitivity reaches 37/39 slates but is not a ticket-in-set test (it lets tickets with unmapped legs pass), and still has negative ROI. Independently, all-leg F3 overlap gives only 8 slates. Per the task rule, this alone mandates **INCONCLUSIVE**.

---

## 4. Descriptive markup and ROI

### 4.1 Leg-count bins (core n=321, 41 ET dates; post-fee mandated)

| Leg-count bin | Tickets | Slates | Median legs | Median markup (fill / product asks) | Aggregate markup | Median fill | Median product ask | Hits | Post-fee ROI |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2–3 | 6 | 4 | 2.5 | 1.0109 | 1.0076 | 0.2920 | 0.2903 | 1 | -0.5137 |
| 4–6 | 7 | 4 | 4.0 | 1.0027 | 1.0181 | 0.3410 | 0.3401 | 2 | -0.2277 |
| 7–10 | 16 | 12 | 9.0 | 1.0478 | 0.9562 | 0.0160 | 0.0140 | 1 | -0.6507 |
| 11–20 | 80 | 27 | 16.0 | 1.2334 | 1.1589 | 0.00965 | 0.00696 | 0 | -1.0000 |
| 21–30 | 55 | 22 | 25.0 | 1.6002 | 1.3290 | 0.00910 | 0.00426 | 2 | -0.1544 |
| 31–40 | 70 | 21 | 35.0 | 2.0391 | 1.3358 | 0.00670 | 0.00267 | 0 | -1.0000 |
| 41–50 | 39 | 21 | 45.0 | 1.6298 | 1.6499 | 0.00580 | 0.00298 | 0 | -1.0000 |
| 51+ | 48 | 17 | 66.5 | 2.1150 | 1.8238 | 0.00215 | 0.00114 | 0 | -1.0000 |

Core aggregate post-fee ROI = **-0.6677** with only **6 hits in 321 tickets** (fill-price mean/median skewed by an extreme 889.7 markup; use medians/logs). Median markup rises from ~1.00–1.05 for 2–10 leg tickets to 1.23 at 11–20 and 1.60–2.12 for 21+ legs. Longer tickets are cheaper in absolute fill price and more overpriced relative to the product of leg asks.

### 4.2 Same-game structure

| Modal-game share | Tickets | Slates | Median legs | Median markup | Hits | Post-fee ROI |
|---|---:|---:|---:|---:|---:|---:|
| 0–0.25 | 207 | 31 | 33.0 | 1.4861 | 2 | -0.7398 |
| 0.25–0.5 | 86 | 21 | 27.0 | 1.6786 | 3 | -0.5927 |
| 0.5–0.75 | 22 | 11 | 25.5 | 1.7173 | 0 | -1.0000 |
| >0.75 | 6 | 4 | 3.5 | 1.0475 | 1 | -0.0915 |

Tickets with any same-game pair (295 tickets, 39 slates) had median markup 1.5653, ROI -0.6154, 6 hits; the 26 tickets with no same-game pair had median markup 1.0975, ROI -1.0000, 0 hits.

### 4.3 Date-clustered log-markup regressions (core)

| Model | Term | Coef | Cluster SE | p (two-sided) |
|---|---|---:|---:|---:|
| legs only | const | -0.7486 | 0.2910 | 0.0101 |
|  | log(n_legs) | **0.4185** | **0.0980** | **1.95e-05** |
| + log(product ask) | const | -0.8460 | 0.2528 | 0.0008 |
|  | log(n_legs) | 0.0492 | 0.0769 | 0.5224 |
|  | log(product ask) | -0.2425 | 0.0434 | 2.28e-08 |
| + modal-game share | log(n_legs) | 0.1107 | 0.0936 | 0.2372 |
|  | modal-game share | 0.8778 | 0.3151 | 0.0053 |
|  | log(product ask) | -0.2510 | 0.0449 | 2.25e-08 |
| + same-game-pair share | log(n_legs) | 0.0832 | 0.0892 | 0.3508 |
|  | same-game-pair share | 0.7966 | 0.3549 | 0.0248 |
|  | log(product ask) | -0.2483 | 0.0452 | 3.74e-08 |

Unconditionally, markup increases strongly with leg count (elasticity 0.42, p<1e-4). Conditional on product asks, the residual leg-count slope is small and insignificant, while same-game concentration remains positive. This is consistent with much of raw leg-count markup being mediated by lower product-ask prices on longer combos.

---

## 5. Chronological walk-forward cap evaluation (2026-only)

Because multi-season fills do not exist, folds are chronological date blocks within 2026. Nov 28–29 are excluded from both training and test. Cap selection rule frozen before looking at test: among candidate leg caps, maximize training aggregate post-fee ROI subject to >=20 retained training tickets and >=5 training dates; ties choose the smaller cap. Both test windows retain at least 14 distinct ET dates. Fold 1 and Fold 2 test windows overlap (Fold 1 includes Fold 2's dates), so they are two expanding walk-forward evaluations, not independent replications.

### 5.1 Fold 1 — train dates before Nov 16; test Nov 16–Dec 25

- Train: 88 tickets, 15 dates, 2 hits, ROI -0.5956. Train curve fit: log markup = -0.6042 + 0.3962*log(n_legs) (date-cluster SE 0.0981, p=5.35e-05).
- Selected cap: **n_legs <= 15** (train retained 32 tickets, 13 dates, 2 hits, ROI -0.3948).
- Test: 208 tickets, 24 dates, 4 hits.

| Metric | Unfiltered | Capped n<=15 |
|---|---:|---:|
| Test tickets | 208 | 32 |
| Test slates with tickets | 24 | 13 |
| Hits | 4 | 2 |
| Post-fee ROI | -0.6670 | -0.6696 |
| Date-cluster 95% CI | [-1.0000, -0.2765] | [-1.0000, -0.2175] |
| Bootstrap p(ROI > 0) | 1.0000 | 0.9935 |

Improvement (cap - unfiltered): **-0.0026**, 95% date-cluster CI **[-0.4303, +0.3766]**, one-sided bootstrap p(diff>0) = **0.4958** (BH q = 0.6717; Holm p = 1.0). Placebo threshold p = 0.5962; label-shuffle p = 0.4738.

Fee/haircut variants (cap vs unfiltered ROI):

| Variant | Unfiltered | Capped | Cap beats unfiltered? |
|---|---:|---:|---|
| Mandated taker fee | -0.6670 | -0.6696 | No |
| Actual recorded fee | -0.6091 | -0.6565 | No |
| Mandated fee + 1c RFQ haircut | -0.7162 | -0.6862 | Yes |
| 5% payout haircut | -0.6837 | -0.6861 | No |
| Pre-fee (fill price only) | -0.5903 | -0.6437 | No |

### 5.2 Fold 2 — train dates before Dec 03; test Dec 03–Dec 25

- Train: 139 tickets, 25 dates, 5 hits, ROI -0.5048. Train curve fit: log markup = -0.9079 + 0.5036*log(n_legs) (date-cluster SE 0.1070, p=2.54e-06).
- Selected cap: **n_legs <= 10** (train retained 23 tickets, 12 dates, 3 hits, ROI -0.3513).
- Test: 157 tickets, 14 dates, 1 hit.

| Metric | Unfiltered | Capped n<=10 |
|---|---:|---:|
| Test tickets | 157 | 5 |
| Test slates with tickets | 14 | 4 |
| Hits | 1 | 1 |
| Post-fee ROI | -0.8542 | -0.5714 |
| Date-cluster 95% CI | [-1.0000, -0.5579] | [-1.0000, +0.8337] |
| Bootstrap p(ROI > 0) | 1.0000 | 0.8811 |

Improvement (cap - unfiltered): **+0.2829**, 95% date-cluster CI **[-0.0000, +2.0971]**, one-sided bootstrap p(diff>0) = **0.3600** (BH q = 0.6480; Holm p = 1.0). The lower CI bound is 0.0 (not >0), and only 1,985 of 2,000 bootstrap draws contained a capped ticket; the point estimate is based on 5 tickets/4 slates, with one winning ticket driving it. Placebo threshold p = 0.0460; label-shuffle p = 0.0360 (exploratory; not robust to the primary paired bootstrap / multiplicity and still absolute ROI -0.57).

Fee/haircut variants (cap vs unfiltered ROI):

| Variant | Unfiltered | Capped | Cap beats unfiltered? |
|---|---:|---:|---|
| Mandated taker fee | -0.8542 | -0.5714 | Yes |
| Actual recorded fee | -0.8179 | -0.5674 | Yes |
| Mandated fee + 1c RFQ haircut | -0.8814 | -0.5804 | Yes |
| 5% payout haircut | -0.8615 | -0.5928 | Yes |
| Pre-fee (fill price only) | -0.8084 | -0.5522 | Yes |

All variants are still deeply negative absolute ROI, and the apparent cap advantage depends on one 9-leg hit among 5 retained tickets.

### 5.3 Production baseline comparison

- **Current production/reference baseline:** unfiltered ticket flow (no leg-count cap). Neither fold shows a statistically supported beat over this baseline: Fold 1 slightly worse, Fold 2 point-positive but CI includes 0 and p=0.36.
- **FBQ-009 published markup formula** (`0.7613 - 0.1130*max_game_legs + 0.1332*log(n_legs) - 0.2737*log(posted_mult)`) applied out-of-sample: Fold 1 log-markup RMSE 2.3841 / MAE 1.8008; Fold 2 RMSE 2.4327 / MAE 1.8681. The train-fitted leg-only log-markup curve had Fold 1 RMSE 0.7339 / MAE 0.5256 and Fold 2 RMSE 0.7244 / MAE 0.5595 on the same test windows. The published FBQ-009 baseline is a poor log-markup fit on these realized fills; the leg-count curve fits markup better, but a markup fit does not translate into positive or reliably improved fee-adjusted ROI with a cap.

---

## 6. Multiplicity ledger

Nine tests were logged across walk-forward cap performance and markup regressions.

| Family | Test | Stat | p | BH q | Holm p |
|---|---|---:|---:|---:|---:|
| WF cap improvement | Fold 1 | -0.0026 | 0.4958 | 0.6717 | 1.0000 |
| WF cap ROI>0 | Fold 1 | -0.6696 | 0.9935 | 0.9935 | 1.0000 |
| WF cap improvement | Fold 2 | +0.2829 | 0.3600 | 0.6480 | 1.0000 |
| WF cap ROI>0 | Fold 2 | -0.5714 | 0.8811 | 0.9912 | 1.0000 |
| Markup slope | legs only | +0.4185 | 1.95e-05 | 0.0002 | 0.0002 |
| Markup slope | legs + product ask | +0.0492 | 0.5224 | 0.6717 | 1.0000 |
| Markup slope | legs + modal-game + product | +0.1107 | 0.2372 | 0.6480 | 1.0000 |
| Markup slope | legs + same-game-pair + product | +0.0832 | 0.3508 | 0.6480 | 1.0000 |
| Markup same-game | same-game-pair share | +0.7966 | 0.0248 | 0.1116 | 0.1983 |

Only the unconditional leg-count slope survives BH/Holm; none of the cap ROI/improvement tests do.

---

## 7. Interpretation and decision

1. **Realized markup does rise with leg count** in this partial 2026 core: median markup ~1.01–1.05 at 2–10 legs versus 1.60–2.12 at 21+ legs; log-markup elasticity with log(n_legs) is 0.42 (p=1.95e-05) unconditionally. After controlling for product ask and same-game concentration, the residual leg-count elasticity falls to 0.05–0.11 and is insignificant.
2. **A frozen leg-count cap does not robustly improve held-out fee-adjusted ROI.** Fold 1 improvement is slightly negative; Fold 2 improvement is positive only because cap<=10 keeps one 9-leg winner among 5 tickets across 4 slates, with CI lower bound 0 and p=0.36, and is not supported by the primary paired bootstrap after multiple-testing correction. Even the capped ROIs remain negative (-0.67, -0.57) and the core sample has only 6 winning tickets in total.
3. **The strict FBQ-033 guard fails** (9 qualifying slates vs required 30; 11 in any-cell sensitivity), and **multi-season walk-forward is impossible** with available combo fills. F3 passes its coverage gate (22 dates, 32,288 tickers), but all-leg F3 overlap covers only 8 slates and any-leg 14, also below 30 at the ticket level.
4. **Do not deploy any leg-count cap from this evidence.** To make a definitive EDGE/DEPLOYABLE test possible, the required inputs are: multi-season real combo fills with leg-level asks (multiple completed seasons), a recoverable/pre-registered FBQ-033 cell artifact, at least 30 qualifying held-out slates under the strict all-leg definition, and a test window with enough capped tickets/hits to avoid single-ticket dominance.

---

## 8. Reproducibility

All new files are inside `research/freebuff_runs/` (intermediates total ~776 KB):
- Script: `research/freebuff_runs/disc017_parlay_leg_count_markup_filter.py`
- JSON: `research/freebuff_runs/disc017_parlay_leg_count_markup_filter.json`
- Report: `research/freebuff_runs/disc017_parlay_leg_count_markup_filter.md`
- Panel builder: `research/freebuff_runs/disc017_work/build_panel.py`
- Panel inputs: `research/freebuff_runs/disc017_work/disc017_panel.parquet`, `research/freebuff_runs/disc017_work/disc017_legs.parquet`, `research/freebuff_runs/disc017_work/data/kalshi_combo_legs.parquet`
- Existing read-only inputs: `data/real_kalshi_combos.jsonl`, `research/freebuff_runs/fs_parlay_legs.parquet`, `research/freebuff_runs/disc016_work/f3_selected.parquet`

No existing committed report was overwritten; target paths were checked `git ls-files --error-unmatch` and were absent before writing. No DB was opened, no live trading/recorder process was touched, and no secret/env var was read.
