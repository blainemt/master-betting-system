# DISC-007: Volume-weighted vs count-weighted leg calibration gaps (arXiv 2612.15568 thin-market sign-flip test)

**Verdict: NO EDGE** — Weighting bucket-level calibration gaps by traded contract volume does change gap *size* substantially (mean |gap| across cells with n≥5 rises from 0.070 count-weighted to 0.161 volume-weighted), and it changes the *sign* in 2 of 21 train cells, but both flips sit in thin cells whose date-clustered CIs span zero, so the thin-market sign-flip claim does not robustly hold on our legs. Out of sample the weighting choice matters decisively in the *opposite* direction from the paper's promise: count-weighted frozen gaps beat volume-weighted frozen gaps on Brier on both windows (W2 Dec 1–23: 0.13420 vs 0.15862, Δ = −0.02442, date CI [−0.02876, −0.01970], BH q = 0 in 6/6 family cells, all consistent with count). However **both** frozen-gap schemes significantly degrade Brier versus the production raw-ask baseline (count −0.00690 [−0.00787, −0.00589]; volume −0.03132 [−0.03594, −0.02653]), and no bucket survives taker fees with a positive fee-adjusted ROI CI (pooled fee ROI count −0.106, volume −0.110; RFQ −0.151/−0.155). Keep the current production baseline (raw ask); do not adopt volume-weighted gap adjustments, and do not adopt count-weighted gap adjustments either. No ROI/EDGE claim is made.

## Scope and hard rules

- Research only. No bets, no trading API, no live model/recorder/refresh loop/watchdog/port 8787/running process touched, no secret/env file read, no git commit/push, no queue edit, no DB write (all reads are parquet/json/jsonl; no SQLite needed for this study).
- All new files are inside `research/freebuff_runs/`: this report, the script, one compact JSON, one 359-row CSV panel. No `data/` file was created or modified; nothing was deleted.
- New files (verified not git-tracked, so no overwrite guard concern): `disc007_volume_weighted_vs_count_weighted_leg_ca.py`, `disc007_volume_weighted_vs_count_weighted_leg_ca.json`, `disc007_train_panel.csv`, this report.
- Guardrail 1 (no synthetic-ask ROI): no `translated_main_fair` row is used anywhere. Train prices are real executed trade prices from `ess001_trades.parquet`; test prices are real Kalshi asks from `quote_time_log`.
- Guardrail 2 (ET slate dates / F3 coverage): ET conversion via `America/New_York` on `game_start_utc`; test joins the full multi-date `quote_time_log` (525 snapshot files) against `research/forward_tracker/results.jsonl` (31,153 settled tickers). No single-date `real_kalshi_combos.jsonl`, no UTC `[:10]` slicing. Full-December F3 gate: 20 ET dates, 28,827 valid tickers / 57,566 valid sides → **PASS**.
- Guardrail 3 (maker adverse selection): not triggered — ROI is taker-side only.
- No Nov 28–29 fitting/scoring: train window ends 2026-06-30; both test windows are December 2026.
- Method note (bug found and fixed before final run): the tape's `side` column is the **maker's** side (`ess001_build_trades.py`), so the trade's YES price is `p_taker` when `side == 'no'` else `1 − p_taker`. The first run used the inverted conversion and produced impossible gaps (bucket 0.90–0.94 gap ≈ −0.92, gap-adjusted Brier ≈ 0.36); after the fix, `E[hit | yes_px ∈ [0.90, 0.94)) = 0.906` on 24,857+ trades, confirming the conversion. All numbers below are from the corrected run.

## 1. Coverage audit

| Panel | Rows | Games | ET dates | Range | Mean price | Mean hit |
|---|---:|---:|---:|---|---:|---:|
| Train sports tape rows (pre-filter) | 587,234 | — | — | tape first close 2025-04-16 | — | — |
| **Train markets (slate ≤ 2026-06-30)** | **359** | **359** | **200** | 2025-04-16 → 2026-06-05 | 0.5379 | 0.5682 |
| — NBA (KXNBAGAME+KXNBAPTS+KXNBAREB) | 198 | | | | | |
| — NHL | 75 | | | | | |
| — NCAAB | 50 | | | | | |
| — NFL | 36 | | | | | |
| Train price source: early window (mtt ≥ 120) | 353 | | | | | |
| Train price source: mid fallback (30–120) | 6 | | | | | |
| **Test W1 Dec 1–16 2026** | **37,962 legs** | 618 | **12** | 2026-12-03 → 2026-12-16 | — | — |
| **Test W2 Dec 1–23 2026** | **56,145 legs** | 853 | **17** | 2026-12-03 → 2026-12-23 | — | — |

- Tape starts 2025-04-16, so season 2024-25 contributes only its playoff tail (35 train markets); 130 sports markets with close after 2026-06-30 were excluded as post-window. Seasons present: 2024-25, 2025-26.
- Test snapshot rule mirrors `score_quote_log.py`: among `minutes_to_tip ∈ [5, 240]`, take the snapshot closest to 30 minutes (ties → later); gates: pregame, `ask_valid`, `bid > 0`, `ask ∈ (0, 1)`, `spread ≤ 0.05`, `mtt > 5`.
- W1 has only 12 ET dates because `quote_time_log` starts 2026-12-03 (no Dec 1–2 files) and has no 2026-12-15 file → **W1 fails the `n_days ≥ 14` gate**; W2 (17 dates) passes. Both windows are reported; only W2 is pass-gate eligible.
- December snapshot coverage (full gate): 20 ET dates, 28,827 unique valid tickers.

## 2. Method (frozen before the run)

- **Train:** one leg per cached market (`ess001_cache/markets/*_{hist,settled}.json`), sports series only (`KXNBAGAME/KXNHLGAME/KXNFLGAME/KXNCAAMBGAME/KXNBAPTS/KXNBAREB`), slate date ∈ [2024-09-01, 2026-06-30]. Leg price = contracts-VWAP of the trade YES price over trades with `minutes_to_close ≥ 120` (fallback 30–120); leg hit = `result == 'yes'` from market metadata; leg volume = `volume_fp` from metadata. Buckets: `<0.50`, `0.50–0.80`, `0.80–0.90`, `0.90–0.94`, `0.94–0.98`, `0.98–1.00`.
- **Frozen gaps:** `gap_count = mean(hit − price)` (equal weight per leg), `gap_vol = Σ v·(hit−p) / Σ v` (volume weight), per bucket pooled and per sport×bucket cell. Uncertainty: game- and date-clustered percentile bootstrap, B = 2,000, seed 20261226.
- **Prediction:** `p = clip(ask ± frozen side_gap)` (sign flips for `no` side), capped to (0,1). Only the sign/magnitude of the frozen bucket gap enters; no refit on test.
- **Test metrics:** Brier per scheme vs the raw ask baseline; Δ = Brier_count − Brier_vol (negative ⇒ count better); date-clustered and game-clustered CIs, two-sided p; volume-weighted-Brier and 90%+ subsets as sensitivities. BH q and Holm p across the sport×bucket family where cells have test legs and train n ≥ 5.
- **Fee/RFQ diagnostic:** bet only when `side_gap > fee`, fee = `ceil(0.07·p·(1−p)·100)/100`; RFQ applies `H = 0.95` haircut. Taker-side probability diagnostic; no ROI/EDGE claim.
- **Pass gate:** a single weighting scheme must beat the other on OOS Brier with a date CI excluding zero on a `n_days ≥ 14` window, have ≥1 BH-surviving cell consistent with the pooled winner, **not degrade versus the production raw-ask baseline**, and show ≥1 surviving bucket with positive fee-adjusted ROI whose date CI excludes zero.

## 3. Train gaps: count vs volume (n = 359 markets)

### Pooled by bucket

| Bucket | n | gap_count [95% CI] | gap_vol [95% CI] | Sign flip |
|---|---:|---|---|---|
| <0.50 | 158 | +0.043 [−0.022, +0.113] | +0.077 [−0.124, +0.313] | no |
| 0.50–0.80 | 146 | +0.036 [−0.040, +0.110] | −0.063 [−0.264, +0.142] | **yes** |
| 0.80–0.90 | 33 | −0.061 [−0.217, +0.064] | −0.269 [−0.544, +0.115] | no |
| 0.90–0.94 | 7 | +0.076 [+0.069, +0.084] | +0.071 [+0.069, +0.074] | no |
| 0.94–0.98 | 5 | +0.047 [+0.037, +0.055] | +0.052 [+0.043, +0.055] | no |
| 0.98–1.00 | 10 | +0.014 [+0.012, +0.015] | +0.013 [+0.011, +0.018] | no |

- The pooled sign flip (0.50–0.80) has both CIs spanning zero. The tight positive CIs in the 0.90+ buckets come from tiny cells where every market resolved YES (7/5/10 markets) — lucky-sample artifacts, not underpricing evidence.
- **Volume weighting more than doubles mean |gap|:** 0.070 → 0.161 across the 11 cells with n ≥ 5 (pooled-bucket means 0.046 → 0.091). Volume weights concentrate each cell on its 1–3 largest-volume markets, making frozen gaps noisier and more extreme.

### Cells with train n ≥ 5 (date-clustered CIs)

| Sport | Bucket | n | gap_count [CI] | gap_vol [CI] | Flip |
|---|---|---:|---|---|---|
| NBA | <0.50 | 88 | +0.080 [−0.002, +0.170] | +0.168 [−0.158, +0.465] | no |
| NBA | 0.50–0.80 | 79 | −0.011 [−0.112, +0.086] | −0.235 [−0.429, +0.101] | no |
| NBA | 0.80–0.90 | 21 | −0.140 [−0.355, +0.050] | −0.350 [−0.689, +0.147] | no |
| NBA | 0.98–1.00 | 6 | +0.013 [+0.011, +0.016] | +0.013 [+0.011, +0.015] | no |
| NCAAB | <0.50 | 26 | −0.021 [−0.170, +0.144] | −0.145 [−0.328, +0.476] | no |
| NCAAB | 0.50–0.80 | 14 | +0.226 [−0.002, +0.386] | +0.310 [+0.009, +0.393] | no |
| NFL | <0.50 | 17 | −0.012 [−0.161, +0.146] | −0.016 [−0.161, +0.229] | no |
| NFL | 0.50–0.80 | 14 | −0.010 [−0.305, +0.274] | +0.057 [−0.335, +0.355] | **yes** |
| NHL | <0.50 | 27 | +0.020 [−0.165, +0.195] | +0.131 [−0.197, +0.376] | no |
| NHL | 0.50–0.80 | 39 | +0.079 [−0.066, +0.213] | −0.196 [−0.435, +0.101] | **yes** |
| NHL | 0.80–0.90 | 7 | +0.157 [+0.142, +0.178] | +0.152 [+0.139, +0.179] | no |

- **2 of 21 cells flip sign** (NFL 0.50–0.80, NHL 0.50–0.80). In both, the count and volume CIs individually span zero, so neither the flip nor either level is established. The paper's thin-market sign-flip prediction is therefore *not* confirmed on this panel — at most suggestive in NHL 0.50–0.80 where the volume gap (−0.196) is driven by a handful of heavy markets.
- Season split (pooled, all buckets): 2024-25 n=35 → count +0.118 / vol −0.176 (opposite signs, playoffs-only sample); 2025-26 n=324 → count +0.021 / vol −0.003. The count/volume disagreement is a small-sample phenomenon that shrinks in the large season.
- Trade-level sensitivity (gap computed per trade instead of per market): signs shift again in several cells (e.g. NBA <0.50: market-level count +0.080 vs trade-level −0.002; NCAAB <0.50: −0.021 vs +0.030), confirming that bucket gaps at these sample sizes are dominated by level-of-aggregation noise, not a stable weighting-dependent structure.

## 4. Out-of-sample Brier (frozen gaps applied to real asks)

| Window | Dates | Legs | Brier raw | Brier count | Brier vol | Δ count−vol [date CI] | p2 |
|---|---:|---:|---:|---:|---:|---|---:|
| W1 Dec 1–16 | 12 (<14, not gate-eligible) | 37,962 | 0.12710 | 0.13431 | 0.15762 | −0.02331 [−0.02875, −0.01824] | 0.000 |
| **W2 Dec 1–23** | **17 (≥14)** | **56,145** | **0.12730** | **0.13420** | **0.15862** | **−0.02442 [−0.02876, −0.01970]** | **0.000** |

- W2 game-clustered CI: [−0.02617, −0.02247] — the count-beats-volume result is robust to clustering choice. Both windows agree in sign and magnitude.
- **Both schemes degrade versus production:** Δ vs raw ask, W2: count −0.00690 [−0.00787, −0.00589]; volume −0.03132 [−0.03594, −0.02653] (W1: −0.00721 / −0.03053, same signs). The winning scheme is *significantly worse* than doing nothing.
- Sensitivities all agree: on the volume-weighted-Brier evaluation, count 0.2079 vs volume 0.2388, Δ −0.03088 [−0.03973, −0.02311]. On 90%+ legs (n = 10,568, 17 dates): raw 0.06435 < count 0.06584 < vol 0.07340, Δ count−vol −0.00756 [−0.00938, −0.00584]. Gap defined on 86.3% of W2 legs (rest: no frozen train cell).
- **Mechanism:** volume weighting collapses each train cell onto its 1–3 largest-volume markets (mean |gap| 0.161 vs 0.070), so the frozen adjustment is both larger and less representative; applying it to every test ask amplifies error. Count weighting's smaller frozen gaps still degrade Brier, just less.

## 5. Sport × bucket cells (W2), BH/Holm family

6 of 6 family cells survive BH at q ≤ 0.05 (min q = 0.000; Holm ≤ 0.001), **all consistent with the pooled winner (count)**:

| Sport | Bucket | train n | test legs | Δ Brier count−vol [date CI] | q |
|---|---|---:|---:|---|---:|
| NBA | 0.50–0.80 | 79 | 4,056 | −0.06250 [−0.07023, −0.05353] | 0.000 |
| NBA | 0.80–0.90 | 21 | 3,756 | −0.10706 [−0.11555, −0.10045] | 0.000 |
| NBA | <0.50 | 88 | 17,275 | −0.02237 [−0.02382, −0.02055] | 0.000 |
| NCAAB | 0.50–0.80 | 14 | 3,975 | −0.02720 [−0.02933, −0.02419] | 0.000 |
| NCAAB | <0.50 | 26 | 15,103 | −0.00926 [−0.01264, −0.00692] | 0.000 |
| NHL | <0.50 | 27 | 4,149 | −0.01820 [−0.02236, −0.01380] | 0.000 |

W1 shows the same 6 cells with the same signs (not gate-eligible: 12 dates). No cell shows volume-weighted gaps transferring better.

## 6. Fee / RFQ survival (taker-side diagnostic; no ROI/EDGE claim)

| Window | Scheme | n bets | Dates | Hit rate | Gross ROI | Fee ROI [date CI] | Fee ROI + RFQ |
|---|---|---:|---:|---:|---:|---|---:|
| W2 | count | 22,176 | 17 | 0.448 | −0.055 | −0.106 [−0.146, −0.065] | −0.151 |
| W2 | volume | 24,361 | 17 | 0.430 | −0.058 | −0.110 [−0.150, −0.071] | −0.155 |
| W1 | count | 15,047 | 12 | 0.471 | −0.044 | −0.094 [−0.144, −0.048] | −0.140 |
| W1 | volume | 16,397 | 12 | 0.451 | −0.051 | −0.102 [−0.149, −0.056] | −0.146 |

- Every surviving cell is negative after fees; the least-bad cell (NCAAB 0.50–0.80, both schemes) is −0.029 with CI [−0.060, +0.013] — includes zero, so it does not clear the gate either. The bet sets for the two schemes mostly coincide (both gaps exceed the fee in the same legs), but the realized hit rates are below break-even everywhere: freezing these gaps into a bet rule loses money after the 7% taker fee and loses more with the 5% RFQ haircut.
- **Zero buckets survive fees under either weighting scheme.**

## 7. Pass gate and why NO EDGE

Pass-gate checklist (W2, the gate-eligible window):

1. Single scheme beats the other on OOS Brier, date CI excludes zero — **PASS** (count, Δ −0.02442, CI [−0.02876, −0.01970]; same on W1).
2. ≥1 BH-surviving cell consistent with the pooled winner — **PASS** (6 cells, q = 0).
3. Winner does not degrade versus the production raw-ask baseline — **FAIL** (count −0.00690 [−0.00787, −0.00589]; the CI is entirely below zero).
4. ≥1 surviving bucket with positive fee-adjusted ROI, date CI excluding zero — **FAIL** (all cells negative; pooled −0.106).

Why NO EDGE rather than DEPLOYABLE FIX or INCONCLUSIVE:

- The weighting question itself is answered decisively but *against* the hypothesis: count-weighted frozen gaps transfer strictly better than volume-weighted ones on both windows with tight CIs, and volume weighting more than doubles mean |gap| in train while its OOS Brier degradation versus the raw-ask baseline is ~4.5× count's (−0.0313 vs −0.0069). The Kampakis thin-market volume-weighting sign flip appears in only 2/21 cells, both with CIs spanning zero — not a robust phenomenon on 359 sports legs.
- Even the winning scheme (count) is significantly worse than the current production raw ask, so there is nothing to deploy under either weighting; the honest fix is to keep production as-is.
- Not INCONCLUSIVE: both windows agree in sign, both date- and game-clustered CIs exclude zero, BH is fully consistent, and the F3 coverage gate passes (20 dates, 28,827 tickers). W1's 12-date shortfall is a log-coverage artifact (no Dec 1–2 or Dec 15 snapshot files), and W2 supplies the gate-eligible replication.

Guardrail attestations: (1) no synthetic-ask ROI — real trade prices in train, real asks in test, no `translated_main_fair` anywhere; (2) ET slate dates via `America/New_York` on `game_start_utc`, full `quote_time_log` + `results.jsonl` multi-date joins, F3 gate PASS, no single-date combos file, no UTC `[:10]`; (3) maker fill sim not triggered — taker-fee ROI only. No Nov 28–29 data in train or test. Disk: new artifacts < 1 MB; pre-existing `ess001_cache` (554 MB) untouched.

## Artifacts

- Script: `research/freebuff_runs/disc007_volume_weighted_vs_count_weighted_leg_ca.py`
- Results JSON: `research/freebuff_runs/disc007_volume_weighted_vs_count_weighted_leg_ca.json`
- Train panel: `research/freebuff_runs/disc007_train_panel.csv` (359 rows)
- Inputs (read-only): `ess001_trades.parquet`, `ess001_cache/markets/*_{hist,settled}.json`, `research/model_continuous/quote_time_log/log/*.parquet`, `research/forward_tracker/results.jsonl`
- Source: `research/discovery/2026-12-26_discovery.md` line 15 (arXiv 2612.15568, Kampakis)
