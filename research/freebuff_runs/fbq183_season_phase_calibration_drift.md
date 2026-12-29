# FBQ-183 — Season-phase calibration drift across early, mid and late season

**Pillar:** calibration · **Study id:** FBQ-183 · **Date:** 2026-12-21
**Script:** `research/freebuff_runs/fbq183_season_phase_calibration_drift.py`
**Metrics:** `research/freebuff_runs/fbq183_season_phase_calibration_drift.json`
**Predictions:** `research/freebuff_runs/fbq183_season_phase_calibration_drift_preds.csv`
**Blind recompute:** `research/freebuff_runs/fbq183_season_phase_calibration_drift_blind_recompute.json` → **PROMOTE_OK**

## 1. Hypothesis

The mapping from a fair probability to the binary outcome drifts across the season: early-season
uncertainty (new rotations, small samples) and late-season rest/fatigue change calibration.
**Hypothesis:** recalibrating separately by season phase — early, mid, late — improves out-of-sample
proper scores (Brier and log-loss) versus a single global calibrator, across sports.

## 2. Data (all local, read-only)

| Input | Rows used | Notes |
|---|---|---|
| `fs_parlay_legs.parquet` | 949,971 | NBA/NCAAB/NFL/NHL alt-line legs, 2023-24..2025-26 |
| `fs_parlay_forward_legs.parquet` | 58,179 | 2026-27 YTD Nov + Dec 1-16, real `kalshi_ask` |
| **Total valid panel** | **1,008,150** | dropped 1,635 invalid/out-of-range rows; 184 rows on 2026-11-28/29 excluded |

Rows by sport: NBA 786,537 · NCAAB 118,421 · NFL 82,076 · NHL 21,116.
By season: 2023-24 282,345 · 2024-25 338,106 · 2025-26 329,520 · 2026-27 58,179.

Raw signal: `x = logit(clip(fair, 1e-4, 1-1e-4))`. Market price `p_market = ask`. Outcome `hit`.
Historical asks are translated-main-fair / consensus / book-contract **proxies** and can never earn EDGE;
only the 2026-27 forward `kalshi_ask` prices are executable.

**Phase definition (fixed from training seasons only, calendar-only):**
per sport, anchor = first game month/day and season span from the earliest training season
(NBA/NFL/NHL 2023-24; NCAAB 2024-25 because NCAAB lacks 2023-24). Cuts at span/3 and 2·span/3.

| Sport | Earliest season | Anchor | Span (d) | Early < | Late ≥ |
|---|---|---|---|---|---|
| NBA | 2023-24 | Oct 24 | 173 | 57.7 d | 115.3 d |
| NCAAB | 2024-25 | Nov 4 | 154 | 51.3 d | 102.7 d |
| NFL | 2023-24 | Sep 7 | 122 | 40.7 d | 81.3 d |
| NHL | 2023-24 | Oct 10 | 191 | 63.7 d | 127.3 d |

## 3. Folds (strict walk-forward, zero gid overlap, strict chronology)

| Fold | Train seasons | Test season | Sports | n_train | n_test | Test phases (early/mid/late) |
|---|---|---|---|---|---|---|
| F1 | 2023-24 | 2024-25 | NBA, NFL, NHL | 282,345 | 303,764 | 94,590 / 102,157 / 107,017 |
| F2 | 2023-24 + 2024-25 | 2025-26 | NBA, NCAAB, NFL, NHL | 620,451 | 329,520 | 112,420 / 113,919 / 103,181 |
| F3 | 2023-24..2025-26 | 2026-27 YTD (forward) | NBA, NCAAB, NHL | 867,895 | 58,179 | 53,288 / 0 / 4,891 |

NCAAB is excluded from F1 because it has no 2023-24 rows; NFL has no 2026-27 forward rows.
Chronology checked: F1 train max 2024-04-18 < test min 2024-09-05; F2 2025-04-17 < 2025-09-04;
F3 2026-04-16 < 2026-10-28. gid overlap = 0 in all folds. Pooled primary (F1+F2) = 633,284 rows.

Calibrator: logistic recalibration on `x` (Newton/IRLS, L2=1e-6, intercept unpenalised), fit on
each fold's train rows only. Variants (preregistered):
`base` (single global, baseline), `v_phase` (per-phase intercept+slope, **headline challenger**),
`v_phase_shift` (per-phase intercept, shared slope), `v_sport_base` (per-sport global),
`v_sport_phase` (per sport×phase).

## 4. OOS proper-score results (challenger − baseline; negative is better)

### 4.1 Headline `v_phase` vs `base`

| Slice | n | Base Brier | v_phase Brier | ΔBrier | ΔBrier CI (game) | ΔBrier CI (date) | ΔLogLoss | ΔLogLoss CI (game) |
|---|---|---|---|---|---|---|---|---|
| F1 2024-25 | 303,764 | 0.169361 | 0.169373 | +0.0000118 | [−0.0000068, +0.0000301] | [−0.0000104, +0.0000346] | +0.0000304 | [−0.0000397, +0.0001038] |
| F2 2025-26 | 329,520 | 0.176240 | 0.176255 | +0.0000144 | [+0.0000048, +0.0000243] | [+0.0000035, +0.0000257] | +0.0000596 | [+0.0000209, +0.0000971] |
| F3 2026-27 fwd | 58,179 | 0.155276 | 0.155277 | +0.0000009 | [−0.0000086, +0.0000105] | [−0.0000073, +0.0000092] | −0.0000382 | [−0.0000709, −0.0000048] |
| **Pooled F1+F2** | 633,284 | 0.172941 | 0.172954 | **+0.0000131** | [+0.0000031, +0.0000235] | [+0.0000010, +0.0000248] | **+0.0000456** | [+0.0000069, +0.0000832] |

The headline challenger **worsens** Brier and log-loss in F1, F2 and pooled; in F3 Brier is flat
and only log-loss improves slightly. No fold clears the every-fold gate.

### 4.2 Other variants vs `base`, pooled primary (F1+F2, n=633,284)

| Variant | Brier | ΔBrier | ΔBrier CI (game) | LogLoss | ΔLogLoss | ΔLogLoss CI (game) |
|---|---|---|---|---|---|---|
| base | 0.172941 | — | — | 0.514660 | — | — |
| v_phase | 0.172954 | +0.0000131 | [+0.0000031, +0.0000235] | 0.514706 | +0.0000456 | [+0.0000069, +0.0000832] |
| v_phase_shift | 0.172948 | +0.0000073 | [+0.0000014, +0.0000137] | 0.514678 | +0.0000174 | [−0.0000010, +0.0000347] |
| v_sport_base | 0.172941 | +0.0000009 | [−0.0000157, +0.0000168] | 0.514600 | −0.0000600 | [−0.0001057, −0.0000157] |
| v_sport_phase | 0.172956 | +0.0000154 | [−0.0000053, +0.0000350] | 0.514654 | −0.0000061 | [−0.0000720, +0.0000562] |

Frozen evaluator pooled primary (taker fee, contract stake): base Brier 0.172941, log-loss 0.514660,
ECE 0.010645, post-fee ROI −3.897% (same all-row buy-all ROI for every variant because ROI uses only
`p_market` and outcome). Headline v_phase ECE 0.010660. `v_sport_base` lowers ECE to 0.009404 and
improves log-loss, but still does not improve Brier in every fold and degrades sharply in F3
(ΔBrier +0.000719, ΔLogLoss +0.005756, CIs exclude 0 in the bad direction).

### 4.3 Phase and sport breakdown, pooled primary (`v_phase` vs `base`)

| Phase | n | ΔBrier | ΔBrier CI (game) | ΔLogLoss |
|---|---|---|---|---|
| early | 207,010 | +0.0000929 | [+0.0000678, +0.0001182] | +0.0002407 |
| mid | 216,076 | −0.0000507 | [−0.0000633, −0.0000373] | −0.0000850 |
| late | 210,198 | +0.0000002 | [−0.0000059, +0.0000067] | −0.0000123 |

| Sport | n | ΔBrier | ΔBrier CI (game) | ΔLogLoss |
|---|---|---|---|---|
| NBA | 530,266 | +0.0000142 | [+0.0000020, +0.0000264] | +0.0000502 |
| NCAAB | 33,944 | +0.0000076 | [−0.0000097, +0.0000257] | +0.0000356 |
| NFL | 56,818 | +0.0000039 | [−0.0000143, +0.0000216] | +0.0000078 |
| NHL | 12,256 | +0.0000233 | [−0.0000154, +0.0000583] | +0.0000476 |

The phase-specific fit helps only in the mid phase and hurts in the early phase; the pooled effect
is net worse. No sport shows a robust Brier gain.

### 4.4 Secondary NBA main-line panel (`fs_nba_base`, over/under sides, `v_phase` vs `base`)

| Fold | n | ΔBrier | ΔBrier CI (game) | ΔLogLoss | ΔLogLoss CI (game) |
|---|---|---|---|---|---|
| F1 2024-25 | 50,512 | +0.0000030 | [−0.0000524, +0.0000604] | −0.0000031 | [−0.0001363, +0.0001227] |
| F2 2025-26 | 47,950 | −0.0000390 | [−0.0000885, +0.0000127] | −0.0000907 | [−0.0002021, +0.0000214] |
| Pooled | 98,462 | −0.0000175 | [−0.0000561, +0.0000257] | −0.0000458 | [−0.0001292, +0.0000466] |

Point estimates slightly favour phase calibration on this NBA-only panel, but every CI includes 0
and F1 is not an improvement — not close to the gate.

## 5. 2026-27 YTD / Dec 1-16 2026 forward check (real Kalshi asks)

F3 forward panel (Nov + Dec 1-16 2026, n=58,179; NBA/NCAAB/NHL): base Brier 0.155276, log-loss
0.476745; v_phase Brier 0.155277, log-loss 0.476707. All-row post-fee ROI −3.6925%, cluster CI
[−4.396%, −2.979%] (same for all variants; negative).

Dec 1-16 2026 secondary zero-refit slice (n=23,049): base Brier 0.149834, log-loss 0.464564;
v_phase Brier 0.149834, log-loss 0.464557. All-row post-fee ROI −2.9358%, cluster CI
[−3.899%, −1.908%]. No refit on 2026-27 rows; this slice is never the sole gate.

Preregistered value-bet subset (`p_model > ask + taker fee`, headline): n=179 (≥50), post-fee ROI
−17.61%, cluster CI [−39.73%, +8.997%], p(ROI≤0)=0.898 — no executable edge.

## 6. Multiplicity

135 tests total: 108 paired Brier/log-loss tests (folds, pooled, phase and sport breakdowns, both
cluster types), 15 frozen-evaluator ROI tests, 12 secondary NBA main-line tests. BH and Holm applied
over all 135. Minimum BH q = 0.0674, minimum Holm p = 0.1349; **0 tests survive BH q ≤ 0.05 and
0 survive Holm ≤ 0.05**. Frozen evaluator ran 15 evaluations (all rc=0); blind recompute on the
headline pooled slice (n=633,284) returned **PROMOTE_OK** (all 5 claims MATCH, split CLEAN).

## 7. Verdict

**NO EDGE** (not a deployable fix).

- Every-fold + pooled gate (`deployable_fix`): **False** for all four challengers
  (`v_phase`, `v_phase_shift`, `v_sport_base`, `v_sport_phase`).
- The headline `v_phase` worsens Brier and log-loss in F1, F2 and pooled; both clustered CI
  upper bounds are > 0 there; BH q ≤ 0.05 is not met anywhere.
- Executable real-ask forward ROI is negative with CI entirely below 0, and the value-bet subset
  has a wide CI crossing 0. Historical prices are proxies and cannot earn EDGE.
- Blind recompute is PROMOTE_OK (numerical validation only).

**Why it missed:**
The phase-specific recalibration did not generalise: the early-season segment was systematically
mis-calibrated in the opposite direction from the training fit (ΔBrier +0.000093), offsetting the
mid-season gain (ΔBrier −0.000051); late season was essentially flat. The pooled signal is tiny
(~1e-5 Brier) and mostly reflects sport composition and market fair prices that are already nearly
calibrated, not a stable season-phase drift. On the 2026-27 forward panel the model saw mostly early
phase rows (53,288 of 58,179) and no mid rows, so a phase-specific fit could not help there, and the
executable asks carry vig/fees that swamp any calibration signal.

**Next hypothesis:**
Test a hierarchical/shrunk phase×sport calibration with a smooth day-of-season spline and
cross-season stability check, and only on markets/sports where training-season calibration shows a
persistent phase slope; require executable real-ask edge on a longer, market-matched 2026-27 panel
(not pooled game/spread/prop markets) before promoting.

## 8. Limitations

- Historical `ask` prices are translated/consensus/book proxies, not executable Kalshi asks; only
  the 2026-27 forward panel is executable.
- `fair` is 0.5 for many derived/consensus rows (e.g., NBA `consensus_main`, NFL/NHL/NCAAB book
  contracts), so the raw signal carries limited discrimination on a large share of rows.
- F3 covers only Oct 13–Dec 16 2026 and is dominated by early phase; mid/late 2026-27 are not
  observed yet. NFL has no 2026-27 forward rows.
- Phase definitions are calendar-based from one earliest season per sport; game-number-based phase
  could differ.
- ROI in frozen evaluator buys all rows; only the preregistered value-bet subset is selection-based.

## 5-line summary

1. **OOS metric:** multi-sport parlay legs, strict walk-forward F1/F2/F3 (n_test 303,764 / 329,520 / 58,179; pooled F1+F2 n=633,284); headline `v_phase` vs global `base` pooled ΔBrier +0.0000131, ΔLogLoss +0.0000456 (worse); F1 +0.0000118/+0.0000304, F2 +0.0000144/+0.0000596, F3 +0.0000009/−0.0000382.
2. **95% CI / multiplicity:** pooled ΔBrier game [3.1e-6, 2.35e-5], date [1.0e-6, 2.48e-5]; pooled ΔLogLoss game [6.9e-6, 8.32e-5], date [3.4e-6, 9.17e-5]; 135 tests, 0 BH q≤0.05, 0 Holm ≤0.05, min BH q=0.0674.
3. **Mechanism:** phase-specific logistic recalibration of logit(fair) across early/mid/late (calendar cuts fixed from earliest training season per sport); early phase worsens (+0.000093), mid improves (−0.000051), late flat; sport-only calibrator improves log-loss but fails Brier and degrades in F3.
4. **Verdict:** **NO EDGE**; not a deployable fix (every-fold/pooled gate false for all variants); forward real-ask ROI −3.69% CI [−4.40%,−2.98%], Dec 1-16 −2.94%, value-bet n=179 ROI −17.6% CI crosses 0; blind recompute PROMOTE_OK; frozen evaluator 15/15 rc=0.
5. **Why it missed / next:** no stable season-phase calibration drift survives OOS; Next hypothesis: shrunk phase×sport spline calibration on markets with persistent training-season phase slope, gated on executable real-ask edge. Artifacts: `fbq183_season_phase_calibration_drift.py/.json/.md`, `_preds.csv`, `fbq183_eval/`, `fbq183_work/`.
