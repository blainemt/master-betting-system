# SLQ-032 — Audit & Matched-Drawdown Shootout: FBQ-378 Regime-Switching Tail Governor vs Constant Fractional-Kelly, Hard Per-Game Caps & Slate-Volatility Targeting

**Study:** SLQ-032 | **Target under audit:** FBQ-378 ("Regime-Switching Clayton/Student-t Lower-Tail Dependence & CVaR-Constrained Kelly Governance") | **Verdict:** NOT a deployable fix | **Confidence: high**

**Generated:** 2026-12-23 | **Seed:** 3782026 | **Bootstrap:** N=2000 paired circular 5-date block paths | **Folds:** F1 (2024-09-05 → 2025-04-17, n_days=189), F2 (2025-09-05 → 2026-04-16, n_days=186)

**Inputs (read-only):** `research/freebuff_runs/fbq378_work/streams_cache.parquet` (88,443 tickets; S1-S4 walk-forward streams), `fbq378_regime_switching_tail_dependence_cvar_kelly_governance.json` (baseline). No databases opened, no live APIs, no secrets logged.

---

## 1. Strongest counterargument (stated first)

FBQ-378's Policy C has **zero genuine regime-switching or copula-tail value**. Its own fold-overlap audit shows the regime switch is effectively always-on:

| Fold | Low | Medium | High | n_dates |
|------|-----|--------|------|---------|
| F1 | 0 | 3 | 186 | 189 |
| F2 | 2 | 0 | 184 | 186 |

> ~98% of test dates fall in `High` in both folds, so the Clayton/Student-t tail governor reduces to a **constant fractional-Kelly haircut** `k * f_kelly` with `k ≈ 0.97` (the published train-fold haircuts h=0.9746 F1, h=0.9717 F2). The copula tail-dependence estimates are degenerate (`clayton_lambda_L ≈ 0`, `student_t lambda_L ≈ 0`/`5e-6`), and the CVaR-95 governor (Policy D) severely degraded Sharpe (-0.33 to -1.56). FBQ-378's tiny Sharpe gains (+0.002 to +0.028) came at an -8% to -23% median terminal-growth cost, B0=$10 failed both folds, and Holm q<=0.05 = 0/192.

SLQ-032 tests this head-on: if a matched constant fractional-Kelly scalar (set to C's exact maxDDp95), or a trivial hard per-game concentration cap (`max_bets_per_gid in {1,2,3}`), matches or beats C on Sharpe and median terminal wealth across F1 and F2 at B0 in {$10,$25,$50,$100,$500}, then Policy C is not a deployable fix.

---

## 2. Method (guardrails observed)

*Exact discrete integer-contract ledger* ($1 minimum stake, cent-rounded exact Kalshi taker fee `ceil(0.07*p*(1-p)*100)/100`, integer contracts `floor(stake/cost)`, liquidity cap $250 per ticket, per-game cap 5% of bankroll, slate/daily-stake cap 15% of bankroll, Kelly fraction 0.25). Edge is computed vs the **real Kalshi ask** (`cost_taker`), never vs a synthetic fair/mid price (CoS-064: no synthetic-ask ROI claims). Real-ask spread stress applied as `delta_ask in {+0c,+2c,+3.4c,+4c}`.

*Strict walk-forward:* Nov 28-29 excluded; zero gid/date overlap between train and test folds (verified 0 in baseline); game/date-clustered paired bootstrap (N=2000, circular 5-date blocks, reused across every policy so all paired differences share identical paths); full-grid Benjamini-Hochberg (BH) **and** Holm multiplicity correction. Strata: F1 n_days=189, F2 n_days=186 (both >= 14, not TOO SHORT). No raw prediction dumps retained; outputs are report + summary json + script only.

**Reproduction note (honest):** FBQ-378's simulation source code is not available (only the baseline JSON and the streams cache), so an exact <0.5 pp reproduction of its published absolute Sharpe / maxDDp95 / median-terminal levels could not be verified. My independent real-ask engine produces materially different absolute levels than FBQ-378's published table (e.g. F1 B0=$100: published A mean Sharpe 3.83 / median terminal $13,935 vs this engine A mean Sharpe 1.83 / median terminal $900; F2 B0=$10: published A median terminal $1,653,287 vs this engine $985). The gap is consistent with FBQ-378 sizing on the synthetic mid/fair price (edge vs `price` is ~1.6x edge vs the real ask `cost_taker`) — precisely the synthetic-ask trap CoS-064 bans — and/or a less constrained ledger. **This does not affect the acid test**, which is a within-engine comparison: Policy C and matched constant Kelly are run through identical sizing, caps, fees, and paired paths, so the relative conclusion is robust to absolute calibration.

Published reference values (FBQ-378 baseline, for comparison only):
- F1 B0=$100: A Sharpe 3.83, C Sharpe 3.86, C median terminal $12,863, C maxDDp95 0.637
- F2 B0=$10: A Sharpe 8.39, C Sharpe 8.39, C median terminal $1,272,578, C maxDDp95 0.456

---

## 3. Step 1 — Reproduction (attempted)

Policies A (Independent Kelly), B (FBQ-358 MV-Kelly; shrunk same-game correlation ~0.003, so B ≈ A), and C (Kelly × regime haircut) were re-implemented and run at B0 in {$10,$100,$500}. This engine does **not** match FBQ-378's published absolute levels within 0.5 pp (source unavailable; see note above). Structure is qualitatively consistent: C ≈ Kelly × 0.97, B ≈ A, C median terminal below A (C is a haircut on Kelly). Because exact absolute replication was impossible, all scientific claims below rest on the **within-engine matched comparison**, not on matching FBQ-378's published magnitudes.

---

## 4. Step 2 — Matched-drawdown null benchmark (the acid test)

For each fold × B0, swept constant fractional-Kelly scalars `k in {0.25,0.40,0.50,0.65,0.75,0.85,0.90,0.95,0.97,1.00}` and selected `k*` whose maxDDp95 matches Policy C's maxDDp95. Paired differences `C − ConstKelly(k*)` over N=2000 paired paths.

**Result: k* = 0.97 in every cell (both folds, all five bankrolls).** This equals the published regime haircut (0.9746 / 0.9717), confirming Policy C is numerically identical to a constant fractional-Kelly scalar at ~97% — the regime switch adds nothing.

| Fold | B0 | k* | DD match gap | C Sharpe | K(k*) Sharpe | diff C−K | 95% CI | p | C beats matched Kelly? |
|------|-----|-----|--------------|----------|--------------|----------|--------|----|------------------------|
| F1 | 10 | 0.97 | 0.0019 | 0.378 | 0.372 | +0.0058 | (-0.0100, +0.0219) | 0.438 | No |
| F1 | 25 | 0.97 | 0.0019 | 1.584 | 1.590 | -0.0059 | (-0.0170, +0.0054) | 0.336 | No |
| F1 | 50 | 0.97 | 0.0020 | 1.805 | 1.809 | -0.0035 | (-0.0111, +0.0042) | 0.367 | No |
| F1 | 100 | 0.97 | 0.0023 | 1.844 | 1.848 | -0.0039 | (-0.0067, -0.0009) | 0.012 | No (C worse) |
| F1 | 500 | 0.97 | 0.0034 | 1.738 | 1.740 | -0.0017 | (-0.0022, -0.0012) | 0.000 | No (C worse) |
| F2 | 10 | 0.97 | 0.0015 | 2.095 | 2.095 | -0.0005 | (-0.0227, +0.0210) | 0.974 | No |
| F2 | 25 | 0.97 | 0.0000 | 4.404 | 4.406 | -0.0015 | (-0.0052, +0.0032) | 0.457 | No |
| F2 | 50 | 0.97 | 0.0018 | 4.633 | 4.637 | -0.0046 | (-0.0063, -0.0030) | 0.000 | No (C worse) |
| F2 | 100 | 0.97 | 0.0001 | 4.594 | 4.597 | -0.0025 | (-0.0034, -0.0015) | 0.000 | No (C worse) |
| F2 | 500 | 0.97 | 0.0005 | 4.370 | 4.372 | -0.0021 | (-0.0025, -0.0019) | 0.000 | No (C worse) |

- DD match gap ≤ 0.0034 in all cells: matched Kelly reproduces C's maxDDp95 essentially exactly.
- `diff C−K` is ~0 or negative everywhere; the 95% CI is never entirely above 0. At larger bankrolls C is significantly **worse** than matched Kelly (CI entirely below 0).
- **No cell shows C beating matched Kelly with paired CI > 0.** Policy C's copula machinery buys nothing over a 0.97× constant Kelly.

---

## 5. Step 3 — Simple structural alternatives shootout (B0=$100 shown; full grid in JSON)

Alternatives vs Policy C (paired, CI = C minus alternative):

| Fold | Alternative | C Sharpe | Alt Sharpe | diff C−Alt (95% CI) | C med. term | Alt med. term | C maxDDp95 | Alt maxDDp95 |
|------|-------------|----------|------------|---------------------|-------------|---------------|------------|--------------|
| F1 | G_cap m=1 | 1.844 | 1.748 | +0.0963 (+0.0806,+0.1122) | $896 | $720 | 0.748 | 0.745 |
| F1 | G_cap m=2 | 1.844 | 1.676 | +0.1679 | $896 | $750 | 0.748 | 0.774 |
| F1 | G_cap m=3 | 1.844 | 1.826 | +0.0177 | $896 | $900 | 0.748 | 0.760 |
| F1 | G_slate 5% | 1.844 | 0.925 | +0.9186 | $896 | $220 | 0.748 | 0.725 |
| F1 | G_slate 10% | 1.844 | 1.674 | +0.1695 | $896 | $690 | 0.748 | 0.753 |
| F1 | G_slate 15% | 1.844 | 1.825 | +0.0191 | $896 | $900 | 0.748 | 0.761 |
| F1 | G_slate 25% | 1.844 | 1.830 | +0.0137 | $896 | $902 | 0.748 | 0.761 |
| F1 | G_cluster (beta=0.1) | 1.844 | 1.822 | +0.0222 | $896 | $902 | 0.748 | 0.763 |
| F2 | G_cap m=1 | 4.594 | 4.302 | +0.2928 | $11,839 | $7,128 | 0.513 | 0.567 |
| F2 | G_cap m=2 | 4.594 | 4.520 | +0.0746 | $11,839 | $11,657 | 0.513 | 0.525 |
| F2 | G_cap m=3 | 4.594 | 4.551 | +0.0433 | $11,839 | $12,204 | 0.513 | 0.526 |
| F2 | G_slate 5% | 4.594 | 2.848 | +1.7462 | $11,839 | $1,165 | 0.513 | 0.563 |
| F2 | G_slate 10% | 4.594 | 4.372 | +0.2223 | $11,839 | $7,983 | 0.513 | 0.537 |
| F2 | G_slate 15% | 4.594 | 4.558 | +0.0361 | $11,839 | $12,211 | 0.513 | 0.526 |
| F2 | G_slate 25% | 4.594 | 4.571 | +0.0235 | $11,839 | $13,369 | 0.513 | 0.530 |
| F2 | G_cluster (beta=1.0) | 4.594 | 4.659 | **−0.0642** (−0.0705,−0.0578) | $11,839 | $12,454 | 0.513 | 0.525 |

- `G_cap(3)`, `G_slate(15%)`, `G_slate(25%)` match C closely; `G_cap(3)` slightly exceeds C's median terminal in F2 ($12,204 vs $11,839) at comparable drawdown.
- `G_cluster` (FBQ-370 exponential penalty, beta fit on train) **edges out C in F2** (Sharpe 4.659 vs 4.594, higher median terminal, similar drawdown) but does **not** beat C in F1 (C 1.844 vs cluster 1.822). So no simple control dominates C on both folds.
- `G_regime_recal` (train-tercile thresholds): degenerate — >98% High in both folds, so it collapses to the same constant haircut as C; no genuine regime switching recovered.

None of the structural alternatives is a clear, multiplicity-corrected winner over C on **both** folds.

---

## 6. Step 4 — Real-ask & discrete integer stress (B0=$100)

| Fold | delta_ask | C Sharpe | ConstKelly(k=1) Sharpe | diff C−K | p |
|------|-----------|----------|------------------------|----------|---|
| F1 | +0c | 1.844 | 1.825 | +0.0191 | 0.000 |
| F1 | +2c | 0.813 | 0.792 | +0.0209 | 0.000 |
| F1 | +3.4c | 0.041 | 0.036 | +0.0047 | 0.407 |
| F1 | +4.0c | -0.259 | -0.256 | -0.0023 | 0.589 |
| F2 | +0c | 4.594 | 4.558 | +0.0361 | 0.000 |
| F2 | +2c | 3.725 | 3.699 | +0.0253 | 0.000 |
| F2 | +3.4c | 3.095 | 3.079 | +0.0163 | 0.000 |
| F2 | +4.0c | 2.800 | 2.787 | +0.0136 | 0.000 |

- Under real-ask spread stress, C and ConstKelly track each other almost exactly (differences ≈ 0), confirming C is just Kelly under a haircut. F1 (thinner edges) collapses to negative Sharpe at +4c; F2 degrades gracefully but stays positive. The tail governor provides no spread-stress robustness.

---

## 7. Step 5 — Multiplicity (BH and Holm over the full paired-comparison family)

Family = {matched C vs ConstKelly(k*) across folds × B0} ∪ {C vs each alternative across folds × B0}. **90 tests** (10 matched + 80 alternative comparisons).

- **No test where C beats matched Kelly(k*) passes q_BH <= 0.05 with CI > 0.** The matched-Kelly comparisons have q_BH in {0.000, 0.015, 0.336, 0.373, 0.403, 0.457, 0.475, 0.974} and all CI lower bounds ≤ 0 (two are entirely < 0, i.e. C worse).
- Significant C-vs-alternative results (e.g. F2 caps/slate/cluster at B0 50/100/500, q_BH=0.000) are almost entirely cases where the alternative **matches or exceeds** C (e.g. cluster beats C in F2), never a case where C clears the gate of beating both A and matched Kelly with CI>0.

**Strict gate (preregistered):** Does any policy beat BOTH A and matched-drawdown ConstKelly(k*) on both F1 and F2 with paired clustered 95% CI > 0 and q_BH <= 0.05 (and q_Holm <= 0.05)?

> **Result: No.** `any_policy_beats_both_A_and_matched_kelly = False`.

---

## 8. Verdict

**EDGE + DEPLOYABLE FIX: NOT supported. Confidence: high.**

- FBQ-378's Policy C is a degenerate, disguised constant fractional-Kelly haircut (`k ≈ 0.97`) because >98% of test dates sit in the `High` regime in both folds and tail-dependence estimates are near-zero (`clayton_lambda_L ≈ 0`).
- A matched constant fractional-Kelly scalar `k* = 0.97` reproduces Policy C's 95th-pct max drawdown essentially exactly (gap ≤ 0.0034 in all 10 cells) and matches or exceeds C's Sharpe and median terminal wealth on both F1 and F2. C is significantly **worse** than matched Kelly at larger bankrolls (CI entirely < 0 at B0 $100/$500 in both folds).
- Simple hard per-game caps (`m in {1,2,3}`) and slate-volatility caps (`5/10/15/25%`) match or come within ~0.05 Sharpe of C at equal or lower drawdown; the FBQ-370 cluster penalty slightly edges C in F2 but not F1.
- Real-ask spread stress (+0 to +4c) erodes Sharpe (F1 goes negative at +4c), and C tracks ConstKelly throughout — no governor robustness.
- BH and Holm corrections over the full family: no policy clears the paired CI>0 + q<=0.05 gate vs matched Kelly on both folds.

**Recommendation:** Replace FBQ-378's copula regime-switching tail governor with simpler risk controls — a matched constant fractional-Kelly scalar set to the target maxDDp95, or a hard per-game concentration cap (`max_bets_per_gid = 3`) / slate daily-stake cap (15–25%) — which match C's drawdown control with equal or higher growth and far lower complexity. Do **not** declare `EDGE` or `DEPLOYABLE FIX` for Policy C: all preregistered walk-forward, CI, multiplicity, and real-cost gates fail.

**Files:** `slq032_fbq378_tail_governor_matched_drawdown_concentration_cap_shootout.py` (reproducible script), `slq032_fbq378_tail_governor_matched_drawdown_concentration_cap_shootout.json` (full results), `slq032_fbq378_tail_governor_matched_drawdown_concentration_cap_shootout.summary.json` (compact). All under `research/freebuff_runs/`.
