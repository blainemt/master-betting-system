# FBQ-034 — Fee drag by price band and maker vs taker execution on real-ask legs

**Verdict: NO EDGE.** **Gate: FAIL.** **Blind recompute on headline slice: PROMOTE_OK** (arithmetic verified; not an edge).

Every number below is produced by `frozen_evaluator.py` (HARNESS_VERSION `frozen_evaluator/1.0.0`) from canonical
prediction CSVs saved under `research/freebuff_runs/`. All 101 variants tried are appended to `experiment_log.jsonl`
by the evaluator; none were hand-edited. Fees are the exact cent-rounded Kalshi schedule
`ceil(rate * C * p * (1-p) * 100)/100` dollars per order at a flat-$1 stake (`C = 1/p`).

## 1. Question and hypothesis

The Dec-16 frozen audit found that exact taker fees removed ~1–4 ROI points and flipped near-zero pre-fee results
negative (FBQ-002 NBA YES kept-10% +1.44% → +0.28%; FBQ-022 NBA M1 +2.72% → −0.99%). Hypothesis tested here:
because the per-order taker fee rounds up to the next cent, fee drag as a share of stake is smallest for
high-probability legs (`p >= 0.90`) and for zero-fee resting maker orders on standard series; restricting to those
bands/execution modes might let a small calibration advantage survive, while maker-fee (0.0175) and combo (0.035)
maker series supposedly do not help parlays.

**Outcome:** the *mechanism* is confirmed (taker drag is ~0.97pp in `p>=0.90` bands versus ~2pp across the whole book,
and standard maker is exactly free), but the *edge* is not: every high-probability band has **negative pre-fee ROI**
on real asks, so removing the fee cannot make it positive. No variant clears the CI/multiplicity gate.

## 2. Data, split, and pre-registration

* **Real-ask source:** `fs_parlay_forward_legs.parquet` (59,814 rows, `price_source = kalshi_ask`, 2026-10-13 → 2026-12-16).
  Canonical columns: `outcome = hit`, `date`, `gid`, `p_market = ask`, `p_model = Platt-calibrated f_p_model`.
* **Fixed split:** fit on 2026-11-01 → 2026-12-08 inclusive, **excluding 2026-11-28 and 2026-11-29** (n = 48,217 after
  dropping missing `f_p_model`/`ask`); test on 2026-12-10 → 2026-12-16 (n = 8,660). The gap day 2026-12-09 is untouched.
* **Calibration:** one Platt logistic fit on `[logit(f_p_model), logit(ask)] → hit` on the calibration window only.
  Coefficients `[0.0298, 0.8641]`, intercept `0.00109`. Brier on calibration: ask `0.15668`, Platt `0.15663`
  (Brier skill ≈ +0.0003), raw `f_p_model` `0.16895`. The market price already dominates the signal.
* **Selection rule (pre-registered):** choose `tau` from `{0, 0.01, 0.02, 0.03, 0.05}` maximizing calibration-window
  pre-fee ROI subject to `n >= 100`. **All thresholds have negative calibration pre-fee ROI** (−1.97% at `tau=0`,
  −2.99% at `0.01`, −9.67% at `0.02`, −23.81% at `0.03`; `0.05` selects n=0). Recorded signal =
  `NO_POSITIVE_CAL_SIGNAL`, so `tau* = 0` (buy a leg only when calibrated model ≥ ask) is the pre-registered selection.
  Exploratory `topq` (top quartile of `p_cal − ask` within band) was added afterwards, logged, and multiplicity-counted.
* **Bands on ask of the side bought:** `all` [0.01,0.999), `b80_90` [0.80,0.90), `b90_95` [0.90,0.95),
  `b95_100` [0.95,0.999), `hi90` [0.90,0.999). **Sides:** YES, NO.
  **Executions:** `taker` (0.07), `maker_std` (0), `maker_fee` (0.0175), `maker_combo` (0.035).
* Real Kalshi asks only; historical full-season parquet legs are used for the primary walk-forward, not for the Dec gate.

## 3. Fee drag table — full Dec 1–16 2026 real-ask forward holdout (zero-refit)

Exact evaluator ROI, all legs in each band (no side selection), flat $1 per leg. `drag = pre − post` in ROI points.
CI is the game/leg-cluster (`gid`) percentile bootstrap 95% interval on post-fee ROI.

| Band (ask) | n | mean ask | taker pre → post (drag) | maker/standard post (drag) | maker-fee 0.0175 post (drag) | combo 0.035 post (drag) | taker 95% CI |
|---|---:|---:|---|---|---|---|---|
| all [0.01,1) | 22,891 | 0.783 | −1.06% → **−3.03%** (1.97pp) | −1.06% (0.00) | −2.07% (1.01pp) | −2.35% (1.29pp) | [−4.30, −1.82] |
| b80_90 [0.80,0.90) | 5,654 | 0.850 | −2.01% → **−3.49%** (1.48pp) | −2.01% (0.00) | −2.98% (0.97pp) | −2.98% (0.97pp) | [−4.69, −2.22] |
| b90_95 [0.90,0.95) | 3,758 | 0.921 | −1.06% → **−2.04%** (0.98pp) | −1.06% (0.00) | −2.04% (0.98pp) | −2.04% (0.98pp) | [−3.03, −1.02] |
| b95_100 [0.95,1) | 3,213 | 0.971 | −2.11% → **−3.07%** (0.97pp) | −2.11% (0.00) | −3.07% (0.97pp) | −3.07% (0.97pp) | [−4.32, −1.89] |

**Reading the table**

* Taker drag is indeed smallest at high prices (~0.97pp for `>=0.90`) and roughly twice as large across the whole
  book (1.97pp). The cent-rounding explanation holds: at `p≈0.95`, `ceil(0.07·(1/p)·p(1−p)·100) = 1¢` per $1 stake,
  i.e. ~1% regardless of the exact rate.
* **Zero-fee standard maker is the only execution that removes the drag** (post = pre exactly, drag = 0).
* **Maker-fee (0.0175) and combo (0.035) do not rescue high-prob legs:** in both `>=0.90` bands their post-fee ROI
  equals the taker ROI to the cent (0.98/0.97pp drag), because the rounded fee is the same 1¢. They give only
  ~0.5–1pp of relief in the 0.80–0.90 band, never enough to overcome the negative gross ROI. This directly
  confirms the "combo maker fees do not help parlays" part of the hypothesis.
* Crucially, **pre-fee ROI is negative in every band**, so a fee reduction cannot manufacture an edge — it only
  limits the loss. The best pre-fee cell (`b90_95`, −1.06%) is already below zero.

## 4. Dec 10–16 gate (primary pass/fail gate) — band × side × execution

Canonical gate CSVs use the `fbq034_test_preds` prefix with band/side suffixes: the base files hold the
calibration-selected (`sel`) legs and the files with the `all` suffix hold all legs; exploratory files with the
`topq` suffix are also saved. Game-clustered CI on post-fee ROI.

Representative rows (full 72-variant table is in `fbq034_fee_drag_price_band_maker.json` → `gate.variants`):

| Variant | n | pre | taker post | taker game-clustered 95% CI | verdict |
|---|---:|---:|---:|---|---|
| gate_all_YES_sel_taker | 519 | +5.40% | **+0.87%** | [−16.11%, +17.97%] | FAIL (CI spans 0) |
| gate_all_NO_sel_taker | 203 | +5.58% | +1.10% | [−25.42%, +26.48%] | FAIL (CI spans 0) |
| gate_all_YES_alllegs_taker | 3,431 | +1.53% | −0.72% | [−4.99%, +3.48%] | FAIL |
| gate_all_YES_sel_maker_std | 519 | +5.40% | +5.40% | [−12.33%, +23.27%] | FAIL (CI; fill-contingent) |
| gate_hi90_YES_alllegs_taker | 793 | −2.14% | −3.11% | [−6.08%, −0.27%] | FAIL (negative, CI<0) |
| gate_hi90_NO_alllegs_taker | 1,973 | −2.03% | −3.00% | [−4.39%, −1.49%] | FAIL (negative, CI<0) |
| gate_b95_100_YES_alllegs_taker | 264 | −3.77% | −4.72% | [−10.25%, +0.09%] | FAIL |
| gate_hi90_YES_topq_taker | 199 | −3.45% | −4.40% | [−10.71%, +0.70%] | FAIL |
| gate_b95_100_NO_topq_taker | 233 | −0.72% | −1.70% | [−3.57%, −0.39%] | FAIL |

* No `sel` (model ≥ ask) rows exist in the `>=0.90` bands: the Platt-calibrated model assigns lower probability than
  the ask to essentially all high-prob legs. The hypothesis's "small calibration advantage" is absent on real asks.
* The only positive taker point estimates are the small `sel` slices (n=519 / 203). Their **calibration-window**
  pre-fee ROI at the same `tau` was **negative** (−1.97%), so the test-window positivity is selection noise, not a
  stable signal. Their game-clustered CIs span zero and effective cluster n is ~97 / ~57.
* Maker-standard positives (`+5.40%`, `+4.56%`) are exactly the pre-fee numbers and are **contingent on fill**;
  see §7. They cannot pass without a fill-probability adjustment.
* Headline gate check (`gate_all_YES_sel_taker`, the pre-registered taker variant with the best post-fee point):
  n=519 (≥50 ✓), post-fee ROI +0.87% (>0 ✓), game-clustered CI lower bound −16.11% (**✗**), one-sided
  bootstrap p = 0.460, **BH q = 1.000** (**✗**). Blind recompute PROMOTE_OK. **2 of 4 numeric criteria met → FAIL.**

## 5. Full-season primary window — strict multi-season walk-forward

Source `fs_parlay_legs.parquet` (seasons 2023-24 / 2024-25 / 2025-26) plus 2026-27 YTD real-ask forward legs.
Model column `fair` (de-vigged; Brier 0.17424 vs ask 0.17459 on 949,971 legs), Platt-fitted on earlier seasons only.
`frozen_evaluator.py check-split` confirmed all three folds CLEAN with **no shared `gid`**:
2024-25 train_max 2024-04-18 < test_min 2024-09-05 (n 282,345→338,106);
2025-26 train_max 2025-04-17 < test_min 2025-09-04 (n 620,451→329,520);
2026-27 YTD train_max 2026-11-27 < test_min 2026-12-01 (n 35,058→22,891, Nov 28–29 excluded).
2026-27 YTD uses `f_p_model` in place of `fair` (the only available model field for those rows).

| Fold / slice | n | pre | exact taker post | taker game-clustered 95% CI | maker/standard post |
|---|---:|---:|---:|---|---:|
| test 2024-25 (train 2023-24) | 338,106 | −2.51% | **−4.96%** | [−5.23, −4.70] | −2.51% |
| test 2025-26 (train 2023-24..24-25) | 329,520 | −2.40% | **−4.87%** | [−5.14, −4.62] | −2.40% |
| test 2026-27 YTD (train Nov 2026) | 22,891 | −1.06% | **−3.03%** | [−4.30, −1.82] | −1.06% |
| **pooled OOS, raw ask** | 690,517 | −2.41% | **−4.85%** | [−5.05, −4.67] | −2.41% |
| pooled, ask + spread q75 (+0.0275) | 690,517 | −6.14% | −8.36% | [−8.55, −8.17] | −6.14% |
| pooled, ask + spread q90 (+0.0350) | 690,517 | −7.07% | −9.23% | [−9.42, −9.04] | −7.07% |
| pooled, maker/combo 0.035 raw | 690,517 | −2.41% | −3.89% | [−4.08, −3.71] | — |

Taker fee drag on pooled OOS is **2.44 ROI points** (−2.41% → −4.85%), and the cluster CI upper bound is below zero
in every fold and stress band. Empirical ask-transfer stress (the q75/q90 of `ask − fair` on the full-season legs;
median spread is 0 and q75/q90 are 0.0275/0.035) adds a further **3.7–4.7 points** of loss. No per-season fold has a
positive post-fee point estimate. **The full-season primary window is unambiguously NO EDGE.**

## 6. Secondary forward sanity check (Dec 1–16, zero-refit)

Reported side-by-side with the primary window in §3/§4: buy-all Dec 1–16 legs at the same calibration fit gives
taker post-fee ROI **−3.03%** [−4.30, −1.82], n=22,891; maker/standard −1.06% [−2.35, +0.18]; high-prob
`>=0.90` taker ROI −2.04% to −3.07% with CI upper bounds below zero. This matches the pooled full-season sign
and magnitude and was **not** used as a 7-day train/test gate. It is consistent with the coordinator's earlier
frozen audit (FBQ-004 NCAAB real ask −3.12% post-fee in the ask≥0.90 band; MU-001 real-ask forward −3.45%).

## 7. Maker fills — why maker positives cannot pass

`rfq_fills.csv` has 165 records (164 `credible=True`); `pct_posted_size_filled` is reported for 90 rows, mean
**1.00**; median fill price 0.006 and median all-in multiple 156x. **Every record is a multi-leg combo/RFQ parlay
fill**, not a resting single-leg standard-series maker fill. These are ex-post fills (survivorship): the file gives
**no unconditional fill probability** for a resting maker order. Under the brief's rule ("assume fill only if
documented"), maker/standard positives (`+5.40%`, `+4.56%`, `+5.58%`) are labelled
**CONTINGENT_ON_FILL** and are not eligible to pass. Even if they filled, their game-clustered CIs span zero and
BH q = 1.0; a fill haircut (p_fill < 1) would scale them toward zero.

## 8. Blind recomputation and multiplicity

* `python3 blind_recompute.py --preds fbq034_test_preds_all_YES.csv --claimed fbq034_work/blind_claims.json
  --claims-path headline --liquidity taker --fee-series standard` → **PROMOTE_OK**, n=519, split CLEAN, all six
  numeric claims (n, hit_rate, brier, brier skill, pre/post ROI) matched within tol 0.005. This verifies the
  reported numbers are reproducible; it does **not** override the ROI/CI gate.
* `frozen_evaluator.py multiplicity --study-id FBQ-034 --scope study`: **101 distinct variants tried** (all logged,
  including discards/crashes by construction), status counts keep=101/discard=0/crash=0. Minimum BH q = **1.000**;
  **zero** BH-significant variants at α=0.05. With p(ROI≤0) ≥ 0.46 even for the best taker slice and m=101,
  no pre-registered variant could clear BH q ≤ 0.05.

## 9. DEPLOYABLE FIX assessment

The fee-drag table **does change execution choice with exact-schedule evidence**, so it is reported as a
**conditional execution fix, not an alpha edge**:

1. If a leg must be traded, prefer a **resting maker order on the standard series (fee 0)** over a taker order;
   this removes the entire 0.97–1.97pp taker drag shown in §3. This is contingent on actually being filled (§7),
   and the underlying gross ROI is still negative on real asks.
2. Do **not** expect relief from maker-fee (0.0175) or combo (0.035) series at `p >= 0.90`: cent-rounding makes
   their fee identical to taker (1¢ per $1), so they neither help parlays nor single high-prob legs.
3. Favour high-probability legs if forced to trade purely on fee grounds (halved taker drag), but this is a
   loss-minimisation choice — the `>=0.90` bands carry **negative** pre-fee ROI, so they are not a deployable edge.

There is **no** execution change that turns any evaluated real-ask slice into a positive, statistically certified
post-fee edge.

## 10. Hard-limits compliance

Read-only SQLite was never opened; no `*.db`, WAL/SHM, `master.db`, `pm.db`, `snapshots.db`, recorder, port 8787,
refresh loop, watchdog, live daemon, or `fb_*` tmux session was touched. No bets, RFQs, or trading endpoints were
called. `frozen_evaluator.py`, `blind_recompute.py`, `experiment_log.jsonl` and `queue.json` were not hand-edited;
all log rows were appended by the evaluator. No secrets were read or printed. All new files are under
`research/freebuff_runs/`; intermediate parquet/CSV files were deleted after evaluation (peak intermediate well
under 200 MB). No git commit or push was made.

## 11. Artifacts

* `fbq034_fee_drag_price_band_maker.md` (this file), `.json` (full machine-readable report).
* Canonical gate prediction CSVs: all 18 files are listed under `gate.prediction_csvs` in the JSON; they use the
  `fbq034_test_preds` filename prefix with band and side suffixes.
* Canonical fee-drag prediction CSVs: 4 files using the `fbq034_drag_preds` filename prefix.
* Per-variant evaluator outputs: 101 JSON files under `fbq034_work/eval/`.
* `fbq034_work/gate_results.json`, `fbq034_work/gate_topq_results.json`, `fbq034_work/drag_results.json`,
  `fbq034_work/fullseason_results.json`, `fbq034_work/multiplicity.json`, `fbq034_work/blind_recompute.json`;
  driver `fbq034_study.py`, report builder `fbq034_report.py`.

**Final verdict: NO EDGE.** (Fee-drag table reported as DEPLOYABLE FIX = conditional execution choice only.)
