# DREAM H1: PROT-slice veto/reprice on Kalshi high-price legs (chronological walk-forward)

**Study ID:** `00_FBQ-DREAM-20261230-T1-prot-slice-veto-reprice`  
**Harness study_id:** `DREAM-H1-PROT-VETO`  
**Owners:** Devon (builder/prototype run); Maya (red-team audit checklist below)  
**Status:** research only; no live orders, no API calls, no bet placement.  
**Executed (PT):** 2026-12-30

**Pre-registration lineage:** Pre-registration written 2026-12-28 (cell grid unchanged); first executed 2026-12-29 under 00_FBQ-DREAM-20261229-T1-prot-slice-veto-reprice; re-executed 2026-12-30 under the 2026-12-30 dream-pass queue with identical cells and split.

## Verdict

**NO EDGE / INCONCLUSIVE** (the pre-registered pass gate was not met).

On the held-out walk-forward test panel the PROT slice returned -7.55% net of exact taker fees at ask (n = 779), versus -2.72% for the all-leg baseline (n = 3290).
Best pre-registered cell by post-fee ROI: **C07_REPRICE_CAL_H03** at -1.19% (date-cluster 95% CI [-2.57%, +0.39%]).
Gate conditions passed: ROI>0=False, date-cluster CI lower>0=False, BH q<=0.05=False, n>=50=True, blind PROMOTE_OK=False; blind_recompute returned `REPRO_OK_NO_EDGE`.

## Objective and hypothesis

The loss_autopsy feature queue slice `kalshi/PROT` (feature_improvement_queue.jsonl, id 0731a3db8fef8315)
flags PROT-protected legs as overpriced (7d anchor 2026-12-25: n = 733, hit 0.8226 vs ask-implied 0.881;
flags hit_rate_significantly_below_price and cumulative_surplus_leakage). Hypothesis: a pre-registered
veto or probability haircut on this slice improves fee-adjusted EV vs taking all legs, out-of-sample.

## Data and fixed chronological split

- **Split (ET slate dates only):** train through 2026-12-12; walk-forward test 2026-12-13 through 2026-12-26;
  2026-12-27 and later sealed and excluded. ET date = Kalshi event date parsed from ticker
  (for example 26DEC21 -> 2026-12-21), not a raw UTC timestamp slice.
- **Evaluation panel:** distinct placed Kalshi ticket legs reconstructed read-only from
  `data/real_kalshi_combos.jsonl`, receipts, archived leg_grades and results using
  `research/loss_autopsy/pm_kalshi.py` and deduplicated with `pm_common.py` by (platform, ticker, side).
  Test panel rows with real recorded entry side ask 0 < ask < 1 and settled hit/miss: **n = 3290**
  (779 PROT legs, 2511 non-PROT legs; 11 ET test dates).
- **Ask source:** recorded Kalshi entry side ask from placement ledger / archived leg_grades
  (ask_source counts in test panel: ledger:ask=40, ledger:side_ask=3235, ledger:yes_ask=15). No translated_main_fair or synthetic zero-vig rows.
- **PROT slice ask coverage:** 958 PROT settled legs fall in the test window by ET date;
  779 have a valid recorded ask; 177 lack a recorded entry ask (top unpriced ET date 2026-12-20, n = 91) and
  2 have an invalid ask; those legs are excluded from evaluated cells.
- **F3 coverage audit (Guardrail 2, quote_time_log + results.jsonl):** 3666992 quote rows,
  81686 unique tickers over 28 ET dates (all); restricted to ET <= 2026-12-26: 136560 ticker-side legs /
  68254 tickers over 24 ET dates; joined to settled results (yes/no): 32229 settled tickers,
  64488 settled ticker-side legs over 21 ET dates (2026-12-03..2026-12-26). Gate 15+ ET dates and 23k+ legs: PASS.
- **F3 panel cross-check:** `research/freebuff_runs/fbq917_work/f3_panel.parquet` has 64441 rows (ET <= 2026-12-26),
  32229 tickers, 21 ET dates (2026-12-03..2026-12-26), and **0 PROT rows**.
- **PROT series are absent from quote_time_log:** 0 rows with series matching PROT;
  1120 ticker matches are all player-name PROTAS rows in KXNHLPTS (1120 rows). PROT-slice inference
  therefore uses the placed-ticket ledger with its real recorded entry asks, not a single-date
  slice; the multi-date F3 coverage gate is satisfied separately above.
- **Context-only standard-series high-price check (not a pre-registered cell):** in f3_panel
  test dates 2026-12-13..2026-12-25, legs with ask >= 0.80 have n = 10811, hit rate 0.8923, mean ask 0.9034,
  mean (hit minus ask) -0.0111.
- **Maker check (Guardrail 3):** shadow_sim.parquet has 9989 rows and 0 PROT rows; no maker-priced
  claim is made. This study is taker-only with exact standard Kalshi fees.

## Slice evidence reproduction

- Reconstructed 2026-12-25 window 2026-12-19..2026-12-25: n = 733, hits 603, hit rate 0.82265, ask-predicted 0.88097 (ask n = 569),
  model_p n = 202, cal_use n = 569, flags ['hit_rate_significantly_below_price', 'cumulative_surplus_leakage'].
  (The task brief recorded the 2026-12-25 7d PROT slice as n = 733, hit 0.8226, ask ~0.881;
  the current append-only ledger reconstruction above is the executed baseline.)
- `research/loss_autopsy/calibration_leakage_ledger.json` 7d PROT slice: n = 806, hit rate 0.8275,
  ask-predicted 0.8851 (ask n = 642), flags ['hit_rate_significantly_below_price', 'cumulative_surplus_leakage'].
- `research/loss_autopsy/counterfactuals_all.jsonl`: 20430 rows, 304 PROT rows (types {'missed_leg': 304}).

## Pre-registered cells and train-window slice stats

Pre-registered before evaluation in `dream_h1_prot_slice_veto_reprice_prereg.json`: 12 fixed cells, no fitted parameters.
Pre-2026-12-13 PROT slice (derived train window): n = 18 settled legs with ask, hits 9, hit rate 0.5000, mean ask 0.7156,
mean ask-minus-hit +0.2156. The train slice is too small to fit a parameter, so rules are structural and fixed.

| Cell | Rule | n kept | PROT kept | Non-PROT kept | hit rate | ROI pre-fee | ROI post-fee |
|---|---|---:|---:|---:|---:|---:|---:|
| C01_TAKE_ALL_BASELINE | baseline comparator (take all legs) | 3290 | 779 | 2511 | 0.8647 | -1.43% | -2.72% |
| C02_VETO_PROT_ALL | primary veto rule (drop all PROT legs) | 2511 | 0 | 2511 | 0.8750 | +0.10% | -1.23% |
| C03_VETO_PROT_ASK_GE_080 | veto PROT legs with ask >= 0.80 | 2556 | 45 | 2511 | 0.8705 | -0.20% | -1.53% |
| C04_VETO_PROT_ASK_GE_085 | veto PROT legs with ask >= 0.85 | 2703 | 192 | 2511 | 0.8639 | -0.68% | -2.04% |
| C05_VETO_PROT_ASK_GE_090 | veto PROT legs with ask >= 0.90 | 2909 | 398 | 2511 | 0.8622 | -0.89% | -2.23% |
| C06_PROT_SLICE_ONLY | slice diagnostic comparator (PROT legs only) | 779 | 779 | 0 | 0.8318 | -6.33% | -7.55% |
| C07_REPRICE_CAL_H03 | cal_use probability haircut 0.03 on PROT slice | 2515 | 4 | 2511 | 0.8751 | +0.13% | -1.19% |
| C08_REPRICE_CAL_H05 | cal_use probability haircut 0.05 on PROT slice | 2513 | 2 | 2511 | 0.8750 | +0.11% | -1.21% |
| C09_REPRICE_MODEL_H00 | model_p positive-edge reference (zero haircut) on PROT slice | 2561 | 50 | 2511 | 0.8735 | -0.07% | -1.39% |
| C10_REPRICE_MODEL_H03 | model_p probability haircut 0.03 on PROT slice | 2526 | 15 | 2511 | 0.8741 | +0.01% | -1.31% |
| C11_REPRICE_MODEL_H05 | model_p probability haircut 0.05 on PROT slice | 2514 | 3 | 2511 | 0.8747 | +0.07% | -1.25% |
| C12_PROT_ONLY_REPRICE_MODEL_H00 | PROT-only model_p positive-edge diagnostic | 50 | 50 | 0 | 0.8000 | -8.33% | -9.60% |

## Out-of-sample test metrics (date-cluster inference)

Each cell is evaluated as a whole kept portfolio: flat $1 per leg, taker, exact standard Kalshi fee,
cluster bootstrap 95% CI and one-sided p-value for ROI <= 0 clustered by ET date (11 test dates).
Multiplicity: Benjamini-Hochberg over all 12 pre-registered cells logged to the harness.

| Cell | n | Brier | Log loss | ROI post-fee | Date-cluster 95% CI | p (ROI<=0) | BH q | Label sanity |
|---|---:|---:|---:|---:|---|---:|---:|---|
| C01_TAKE_ALL_BASELINE | 3290 | 0.1116 | 0.3742 | -2.72% | [-3.99%, -0.87%] | 0.9985 | 1.0000 | OK |
| C02_VETO_PROT_ALL | 2511 | 0.1039 | 0.3540 | -1.23% | [-2.57%, +0.29%] | 0.9450 | 1.0000 | OK |
| C03_VETO_PROT_ASK_GE_080 | 2556 | 0.1065 | 0.3601 | -1.53% | [-2.84%, +0.21%] | 0.9570 | 1.0000 | OK |
| C04_VETO_PROT_ASK_GE_085 | 2703 | 0.1112 | 0.3721 | -2.04% | [-3.38%, -0.35%] | 0.9895 | 1.0000 | OK |
| C05_VETO_PROT_ASK_GE_090 | 2909 | 0.1129 | 0.3769 | -2.23% | [-3.51%, -0.48%] | 0.9925 | 1.0000 | OK |
| C06_PROT_SLICE_ONLY | 779 | 0.1366 | 0.4395 | -7.55% | [-9.29%, -5.10%] | 1.0000 | 1.0000 | OK |
| C07_REPRICE_CAL_H03 | 2515 | 0.1038 | 0.3538 | -1.19% | [-2.57%, +0.39%] | 0.9325 | 1.0000 | OK |
| C08_REPRICE_CAL_H05 | 2513 | 0.1038 | 0.3539 | -1.21% | [-2.57%, +0.32%] | 0.9430 | 1.0000 | OK |
| C09_REPRICE_MODEL_H00 | 2561 | 0.1051 | 0.3571 | -1.39% | [-2.76%, +0.08%] | 0.9675 | 1.0000 | OK |
| C10_REPRICE_MODEL_H03 | 2526 | 0.1046 | 0.3558 | -1.31% | [-2.73%, +0.22%] | 0.9510 | 1.0000 | OK |
| C11_REPRICE_MODEL_H05 | 2514 | 0.1041 | 0.3544 | -1.25% | [-2.65%, +0.32%] | 0.9435 | 1.0000 | OK |
| C12_PROT_ONLY_REPRICE_MODEL_H00 | 50 | 0.1634 | 0.5137 | -9.60% | [-13.57%, -2.33%] | 1.0000 | 1.0000 | OK |

## Primary cell and blind recompute

Primary cell: **C02_VETO_PROT_ALL** (primary veto rule (drop all PROT legs)): n = 2511, hit rate 0.8750, Brier 0.1039, log loss 0.3540, ROI pre-fee +0.10%,
ROI post-fee -1.23%, date-cluster 95% CI [-2.57%, +0.29%], p = 0.9450, BH q = 1.0000.

`research/freebuff_runs/blind_recompute.py` on the primary per-row prediction table (deleted after this run)
returned **REPRO_OK_NO_EDGE** with exit code 0, reproduction_ok = True, promotion_edge = FAIL,
brier_skill_vs_market = 0.000000, label_sanity = OK, split status = CLEAN, n_recomputed = 2511.
No model probability is claimed (p_model equals the market ask), so Brier skill vs market is zero by construction.

## Gate assessment (pre-registered pass gate)

| Condition | Requirement | Result |
|---|---|---|
| OOS net fee-adjusted EV | roi_post_fee > 0 for some pre-registered cell | FAIL (best cell C07_REPRICE_CAL_H03: -1.19%) |
| Date-cluster 95% CI lower | lower bound > 0 | FAIL (best lower -2.57%) |
| Multiplicity | BH q <= 0.05 over <= 12 cells | FAIL (min q 1.0000, m = 12) |
| Sample size | n >= 50 | PASS |
| Blind recompute | exits PROMOTE_OK | FAIL (primary result REPRO_OK_NO_EDGE) |

Overall: **NO EDGE**.

## Red-team checklist (Maya)

- [x] Split strictly chronological: train through 2026-12-12, test 2026-12-13..2026-12-26 ET event dates; 2026-12-27+ sealed and excluded; no post-tip data or holdout leakage.
- [x] Exact standard Kalshi taker fee applied by frozen_evaluator (ceil-cent formula, flat $1 stake); no maker fill assumption and no maker claim (shadow_sim has 0 series-PROT rows).
- [x] Multiplicity controlled: 12 pre-registered cells, all evaluated and logged, BH q from frozen_evaluator multiplicity; min q = 1.0000.
- [x] frozen_evaluator.py and blind_recompute.py rerun on the primary cell; blind result REPRO_OK_NO_EDGE (promotion_edge = FAIL; not promotable unless PROMOTE_OK with positive post-fee edge).
- [x] Real Kalshi asks only; no translated_main_fair; ET slate-date joins only; full multi-date F3 coverage audit reported; PROT absence from quote_time_log disclosed.

## Limitations

- PROT-series quotes do not exist in quote_time_log or f3_panel (0 rows), so the PROT slice can only be evaluated from the placed-ticket ledger with its recorded entry asks; 177 PROT settled test legs have no recorded entry ask and cannot be priced.
- The PROT test panel covers 6 ET dates (2026-12-21, 2026-12-22, 2026-12-23, 2026-12-24, 2026-12-25, 2026-12-26); the date-cluster bootstrap has 11 clusters overall for the all-leg universe.
- The task brief's motivating 7d evidence overlaps the test window; the haircut grid {0.00, 0.03, 0.05} is fixed from that brief as prior context, not fitted on test outcomes; pre-12-13 PROT train n = 18 is too small for parameter fitting.
- This is a leg-level post-mortem of placed legs (flat $1 each), not a ticket-level Dabble format simulation; ticket correlation and the bet placer's actual parlay construction are not re-simulated.
- No cell is a certified EDGE; the best pre-registered cell (C07_REPRICE_CAL_H03) returns -1.19% net of exact fees and no date-cluster 95% CI lower bound is above zero.

## Artifacts and disk hygiene

- Report: `research/freebuff_runs/dream_h1_prot_slice_veto_reprice.md`
- Metrics: `research/freebuff_runs/dream_h1_prot_slice_veto_reprice.json`
- Script: `research/freebuff_runs/dream_h1_prot_slice_veto_reprice.py`
- Pre-registration: `research/freebuff_runs/dream_h1_prot_slice_veto_reprice_prereg.json`
- Evaluator / blind gate: `research/freebuff_runs/frozen_evaluator.py`, `research/freebuff_runs/blind_recompute.py`
- All temporary per-row prediction tables and temporary claim files were deleted after frozen_evaluator and blind_recompute; no raw prediction dump remains.

