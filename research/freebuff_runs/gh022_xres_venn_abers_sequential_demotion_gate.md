# GH-022 — Venn-Abers lower-bound anytime-valid keep/test/switch and demotion gate for prop-parlay legs

**Verdict: NO EDGE** (pre-registered rule `NO_EDGE` hit; `EDGE`=False, `DEPLOYABLE_FIX`=False).

Source: GitHub Code Scout 2026-12-25 (`research/discovery/github_scout/2026-12-25.md`), repos `ip200/venn-abers` and `mickmov3s/parlayresearchlab` (license NOASSERTION, not vendored; kill-switch concept re-implemented from scratch). Machine-readable results: `gh022_xres_venn_abers_sequential_demotion_gate.json`. Code: `gh022_venn_abers_sequential_gate.py`, independent check `gh022_blind_recompute.py` (+ `gh022_blind_recompute.json`), sensitivity `gh022_xres_venn_abers_sequential_demotion_gate_sens_minslates10.json`.

## 1. Data and guardrails (verified)

| Item | Value |
|---|---|
| Input | `slq037_pools.parquet` (read-only; no SQLite touched) |
| OOS folds | F1 = 2024-25 (198 ET dates), F2 = 2025-26 (196), F3 = 2026-27-Dec (18) |
| real-vig consensus rows (F1+F2) | 232,884 over 394 ET dates (`consensus_main`, `book_contract`, `book_game_contract`) |
| real Kalshi rows (F3) | 53,206 over 18 ET dates (NBA 15 dates / 23,122 legs) |
| `translated_main_fair` rows | 0 (asserted in code) |
| Nov 28–29 rows in F1–F3 | 0 (exclusion is vacuous for this pool) |
| Date basis | `date` = upstream `slate_date` (UTC `game_start_utc` converted to America/New_York in FBQ-399) |
| Calibration semantics | `p_cal` = P(hit) for the row's side (corr with hit 0.35 YES / 0.35 NO) |
| VA structure | upstream point = (p0+p1)/2, low = min(p0,p1) ⇒ half-width = p_cal − p_low, p_high = 2·p_cal − p_low (p_low ≤ p_cal on all 286,090 rows) |

Discrepancies vs the brief: the brief's F3 count (20 ET dates) does not match the pool (18). The pool's 232,884 / 394 figures match F1+F2 real-vig rows. No maker-priced ROI/EDGE claim is made, so `maker_fill_simulator.py` / `shadow_sim.parquet` were not needed and were not run.

## 2. Method

- **Venn-Abers uncertainty:** reused the walk-forward VA outputs already in the pool (FBQ-399; expanding-season train, no re-fit here). Uncertainty is the interval [p_low, p_high] from the (p0,p1) pair. Caveat: the upstream calibration split is hashed on gid|side|line|date (game-level), not strictly date-clustered. The 2022-23 season is not in the pool.
- **Take rules (ex-ante, per leg, 1 contract):** VA-LB takes if `p_low − ask − fee > 0`; POINT takes if `p_cal − ask − fee > 0`. Fee = `ceil(0.07·p·(1−p)·100)/100`, applied uniformly to all sources (conservative for consensus rows).
- **Cells:** source × sport × market × side × ask band {[0,.25),[.25,.5),[.5,.75),[.75,1]}; 133 cells.
- **Anytime-valid gate (per cell × season, reset each season):** XRES-LIVE mixture betting martingale (BET_QS = .10/.30/.60/1.00, λ=q·0.99/m), Ville-valid over prefixes, α = 0.05, grid-inverted to lower/upper confidence bounds on the per-date mean statistic. States: TEST (w=0) → ON (L>0, w=1) → SHRINK (L<0, w=0.5) → PAUSE (U<0, w=0, absorbing). MIN_SLATES = 20. Weights use only prior dates (causal).
- **Arms:** `VA_LB_ROI_gated` (primary; uncertainty-aware take rule, ROI statistic), `POINT_LL_gated` (point-calibrated log-loss gate, baseline; statistic = logloss(ask) − logloss(p_cal)), `POINT_ROI_gated`, `VA_LB_LL_gated`, plus ungated take-rule arms.
- **Inference:** date-clustered bootstrap, B = 2000 (pooled ROI CIs; per-cell p-values from Poisson-weighted cell-date clusters). BH and Holm over cells with ≥30 taken legs.
- **Nulls (R = 200 replays):** NA = hit ~ Bernoulli(ask) (no edge over market); NB = hit ~ Bernoulli(p_cal) (model calibrated).
- **Blind recomputation:** 28 headline checks in DuckDB SQL (separate fee/ROI/Brier/log-loss code). All 28 match the numpy pipeline to < 1e-9.

## 3. Results

### 3a. Ungated take rules (the sets a gate would be deciding over)

| Source | Arm | Taken legs | Post-fee ROI | 95% CI (date-clustered, B=2000) | Pre-fee ROI | Predicted edge (p−ask−fee) | Realized net | Brier p vs ask | LL p vs ask |
|---|---|---|---|---|---|---|---|---|---|
| real-vig consensus (F1+F2) | POINT | 4,049 | −7.38% | [−10.02%, −4.70%] | −4.03% | +1.14c | −4.17c | 0.2188 vs 0.2163 | 0.6223 vs 0.6160 |
| real-vig consensus (F1+F2) | VA_LB | 3,579 | −8.06% | [−11.12%, −4.92%] | −4.35% | +1.14c | −4.30c | 0.2382 vs 0.2356 | 0.6681 vs 0.6625 |
| Kalshi F3 (18 dates) | POINT | 21,369 | −2.62% | [−3.29%, −1.97%] | −0.77% | +2.27c | −1.99c | 0.1379 vs 0.1359 | 0.4473 vs 0.4351 |
| Kalshi F3 (18 dates) | VA_LB | 19,467 | −2.72% | [−3.46%, −1.96%] | −0.82% | +2.11c | −2.05c | 0.1411 vs 0.1393 | 0.4535 vs 0.4435 |

Season split (post-fee ROI): consensus F1 −8.3% (POINT) / −8.7% (VA); F2 −6.0% / −7.1%; Kalshi F3 −2.6% / −2.7%. VA-LB take set is a subset of POINT's (p_low ≤ p_cal), so VA is strictly more selective and still loses money.

Cell-level (ungated, cells with ≥30 taken legs): consensus 13 tested, 0 BH q≤0.05, 0 Holm; Kalshi F3 47 tested, 0 BH, 0 Holm.

### 3b. Gated arms (the gate's actual decisions)

| Source | Arm | Cells eligible (≥20 active dates) | Cells ever ON | Gated post-fee ROI | Notes |
|---|---|---|---|---|---|
| real-vig consensus | VA_LB_ROI_gated | 12 | 0 | no legs taken | gate never promoted |
| real-vig consensus | POINT_LL_gated (baseline) | 12 | 0 | no legs taken | |
| Kalshi F3 | all gated arms | 0 (18 dates < 20) | 0 | no legs taken | gate cannot run on 18 dates |

Sensitivity MIN_SLATES = 10 (`…_sens_minslates10.json`): Kalshi F3 eligible = 48 cell-seasons, promotions = 0 for every arm; consensus eligible = 16, promotions = 0.

### 3c. Null streams: false-switch and power (mean fraction of eligible cells ever promoted; P(any cell promoted) in brackets; R=200)

| Arm | NA (no edge), consensus | NA, Kalshi F3 | NB (model calibrated), consensus | NB, Kalshi F3 |
|---|---|---|---|---|
| POINT_ROI_gated | 0.25% [3%] | 0 | 0.71% [8%] | 0 |
| VA_LB_ROI_gated | 0.46% [5%] | 0 | 0.96% [11%] | 0 |
| POINT_LL_gated | 0 | 0 | 0 | 0 |
| VA_LB_LL_gated | 0 | 0 | 0 | 0 |

Monte Carlo SE on P(any) ≈ 1.5 percentage points (R=200). The VA-LB gate did **not** reduce false promotions relative to the point-calibrated ROI gate (5% vs 3%, within MC error). The log-wealth-based LL gates never reach ON. Power is very low: even when the model is calibrated, ≤11% of replays promote any cell.

### 3d. Expected log-wealth (realized proxy, f = 0.05 per date, ungated)

Consensus: POINT −0.0039/date (total −1.34); VA −0.0045/date (total −1.56). Kalshi F3: POINT −0.0013/date (total −0.023); VA −0.0014/date (total −0.025). Gated arms have zero weighted stake, so their log-wealth is 0.

## 4. Interpretation

1. **The take rule carries a systematic winner's curse.** On taken legs the model predicts +1.1c to +2.3c per contract net of fee, but realized net is −2c to −4c on both sources. Selection on `p − ask − fee > 0` picks up calibration noise. The Brier and log-loss of p are worse than the ask's on the same legs (e.g. 0.1411 vs 0.1393 on Kalshi F3).
2. **The VA lower bound does not fix the bleed.** It removes ~10–15% of taken legs, but the remaining legs are no better: consensus post-fee ROI is −8.1% (VA) vs −7.4% (POINT), and Kalshi is −2.7% vs −2.6%. Both are below zero with CI upper bounds < 0 on both sources.
3. **The anytime gate has essentially no power here.** It never promotes on real data, which is the correct behaviour when no segment has positive evidence. It cannot separate a true edge from a null in this sample. Kalshi F3 (18 dates) cannot satisfy MIN_SLATES = 20 at all.
4. **Demotion/kill-switch value is unmeasurable.** With zero promotions there is no post-promotion bleed to compare (max drawdown is undefined in both arms).

## 5. Verdict and rule check

Pre-registered rules (coded in the script, `RESULTS["verdict"]`):

- `EDGE`: gated VA-LB Kalshi post-fee CI lower > 0, ≥1 BH cell, NA P(any) ≤ 0.05 → **False** (no gated legs; no BH cells).
- `DEPLOYABLE_FIX`: gated VA-LB Kalshi CI lower > 0 and NA P(any) no worse than POINT → **False**.
- `NO_EDGE`: VA-LB ungated post-fee ROI CI upper < 0 on both sources → **True** (−4.9% and −2.0%).

**NO EDGE.** The Venn-Abers lower-bound take rule and the anytime gate do not produce a deployable filter. The Kalshi-executable set (F3, 18 dates) loses ~2.7% post-fee, and consensus loses ~8%. The gate itself is safe (low false-switch) but has no power to find an edge that is not there.

## 6. Limitations and deviations (disclosed)

- VA was not re-fit here; the pool's walk-forward VA is reused (game-hash calibration split, not date-clustered). 2022-23 is absent.
- Anytime bound is a grid-inverted mixture martingale. An EB (Maurer–Pontil) variant was tried first and was too conservative to promote anything; it was replaced before the final run.
- Null replays R = 200 (not 2000); bootstrap B = 2000 as specified.
- Kalshi F3 has 18 ET dates (brief says 20), so no gate promotion is possible under MIN_SLATES = 20 (and none under 10).
- Consensus/book rows are not executable Kalshi prices; they are reported separately and not used for deployment claims.
- Third-party code: none vendored. The parlayresearchlab repo is NOASSERTION-licensed and was not used as code.
- MASTER_FINDINGS.md has other agents' uncommitted edits; this study only appends its own 5-line summary.

## 7. Reproduce

```
python3 research/freebuff_runs/gh022_venn_abers_sequential_gate.py          # GH022_R_NULL=200 default
GH022_MIN_SLATES=10 GH022_TAG=sens_minslates10 GH022_R_NULL=100 python3 research/freebuff_runs/gh022_venn_abers_sequential_gate.py
python3 research/freebuff_runs/gh022_blind_recompute.py
```
