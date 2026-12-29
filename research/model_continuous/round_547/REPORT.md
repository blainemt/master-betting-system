# Round 547 — Quadrivariate Gaussian copula on same-player four-market NBA prop quads (full-season multi-season walk-forward, bookmaker-close proxy)

**Date:** 2026-12-26 PT
**Work item:** Queue-top HARD RULE 2026-12-26 PT option (1) — full-season multi-season walk-forward copula decomposition. CURRENT 9 and CURRENT 10 are OPEN / WAITING with no new scoreable data; P1–P6 are BLOCKED/DONE (P1 locked, not picked); the Nov 29 holdout has 0 qualifying held-out OOS; round 450 CBB is sealed; **no post-Dec-25 settled real-Kalshi data is on disk** (`research/forward_tracker/results.jsonl` mtime 2026-12-26 02:05 PT ends `26DEC25`; `data/raw/nba_v2/updates/2026-12-26/` latest daily file is `2026-12-25.json`). This round tested the first **quadrivariate (16-cell, four-market, same-player) Gaussian copula** on NBA points/rebounds/assists/threes quads, pre-registered before scoring as sample `quadrivariate_copula_same_player_nba_fs_wf_2023_2026` (3 looks). Heavy scoring ran off-box on Agent37 per CoS-108 (16 shards, all succeeded, estimated cost $0.0102; local host only merged JSON, ran the small cluster bootstrap, registered looks and verified).

## Strongest counterargument first

**This is a joint-dependence fact against a strawman baseline, not an edge over any executable price.** The comparator is the product of four closing no-vig bookmaker marginals. Real same-game parlay / correlated-combo prices already incorporate positive dependence, and this round has **0 real Kalshi asks, 0 joint/SGP quotes, 0 held-out OOS and 0 prospective legs**. The gain is dominated by the **mechanically related points × threes pair** (ρ ≈ 0.71, because made threes are points) and ordinary physical counting-stat correlations; both models use the same marginals and **leave the same marginal overpricing unfixed** (realized over rates are 1.5–2.4 pp below mean no-vig over probabilities in all four markets). Quad rows repeat within 871 games (handled by game clustering; the game-equal sensitivity keeps the same sign). The same seasons and the same markets were already exposed in rounds 541–543 and 546; only the 4-market complete-quad subset and the 16-cell joint are new. Anyone pricing a real 4-leg same-player combo at independence would be wrong, but no such executable quote was tested. A secondary caveat: SciPy's randomized-QMC 4D normal CDF carries ~1e-5 per-cell noise (max orthant-sum error 3.0e-5, 0 clipped cells), which is small relative to the ~0.019 Brier effect.

## What was tested

- **Panel:** `research/freebuff_runs/fs_nba_base.parquet` (73,943 rows, 1,297 games, seasons 2023-24..2025-26; bookmaker-close no-vig proxy; read-only). One row per `(gid, pid, market)` at the closing main half-integer line `line` with realized `actual` and closing no-vig over probability `nv_over`. Preflight: 0 nulls, 0 duplicate `(gid, pid, market)`, 0 ties `actual == line`, 0 `over`-flag mismatches (73,943 rows).
- **Quads:** one `(gid, pid, season)` with all four markets present: points (p1), rebounds (p2), assists (p3), threes (p4). Total **16,370 quads / 1,294 games** (2023-24 5,474/423; 2024-25 5,710/437; 2025-26 5,186/434); 0 duplicate `(gid, pid)`, 0 ties, 0 shared `gid` across seasons. `y_i = 1(actual_i > line_i)`; cell = `8*y1 + 4*y2 + 2*y3 + y4`.
- **Chronological folds (game-disjoint):** fold 1 train 2023-24 (5,474) → test 2024-25 (5,710 / 437 games); fold 2 train 2023-24 + 2024-25 (11,184) → test 2025-26 (5,186 / 434 games). Test total **10,896 quads / 871 games**.
- **Baseline:** independence product of the four closing marginals on the 16 over/under cells. **Challenger:** quadrivariate Gaussian copula anchored at the same marginals; 6 pairwise latent correlations fit by training-only bivariate composite MLE; 4×4 `R` assembled and checked PD. No test outcome entered any `ρ`.
- **Scores:** 16-cell joint Brier, 16-cell joint log-loss, and all-4-over event (cell 1111) Brier. Negative Δ = copula better than independence.

## Data counts

| Season | Quad rows | Games | Fold role |
|---|---:|---:|---|
| 2023-24 | 5,474 | 423 | train f1 / train f2 |
| 2024-25 | 5,710 | 437 | test f1 |
| 2025-26 | 5,186 | 434 | test f2 |
| **Total** | **16,370** | **1,294** | |

## Registered looks (all three pre-registered; 2,000-draw game-cluster bootstrap, seed 20261247, Holm across 3)

| Look | n / games | Δ (copula − independence) | 95% cluster CI | raw p | Holm p | Copula vs independence |
|---|---:|---:|---|---:|---:|---|
| Joint 16-cell Brier | 10,896 / 871 | **−0.019161** | [−0.020428, −0.017817] | 5.96e-184 | 1.19e-183 | 0.912907 vs 0.932067 |
| Joint 16-cell log-loss | 10,896 / 871 | **−0.153023** | [−0.162065, −0.143234] | 3.23e-217 | 9.69e-217 | 2.577322 vs 2.730345 |
| All-4-over event Brier | 10,896 / 871 | **−0.001357** | [−0.002136, −0.000609] | 4.42e-4 | 4.42e-4 | 0.091093 vs 0.092450 |

**Decision-rule check:** every registered look has its CI strictly below 0, Holm p ≤ 0.05, and the same negative sign in **both** folds. Joint Brier and joint log-loss also agree in sign (both negative). Under the pre-registered rule, **all three looks are paper-only shape results** (the quadrivariate copula improves on independence). **No promotion follows.**

## Per-fold and event descriptives (not registered looks)

- **Fold 1 (2024-25):** n=5,710 / 437 games; ΔBrier −0.017978 [−0.019767, −0.016188]; Δlog-loss −0.147243 [−0.160073, −0.134402]; Δevent4 −0.001221 [−0.002242, −0.000160]; game-equal ΔBrier −0.017865 [−0.019814, −0.016024].
- **Fold 2 (2025-26):** n=5,186 / 434 games; ΔBrier −0.020463 [−0.022357, −0.018507]; Δlog-loss −0.159387 [−0.173008, −0.145203]; Δevent4 −0.001508 [−0.002580, −0.000406]; game-equal ΔBrier −0.019922 [−0.021943, −0.017968].
- **Game-equal sensitivity pooled** (871 games weighted equally): ΔBrier −0.018890 [−0.020334, −0.017514].
- **All-4-over event (cell 1111):** realized 0.101322; independence predicts 0.059068; quadrivariate copula predicts 0.122626 (it overpredicts the all-over cell too, but less than independence underpredicts it). Event Brier 0.091093 (copula) vs 0.092450 (independence).
- **At-least-3-of-4-over event (descriptive):** realized 0.335720; copula 0.354291; independence 0.302067; ΔBrier −0.000771 [−0.001606, +0.000084], p 0.082 (CI crosses 0).
- **Training-empirical constant cell-frequency baseline (descriptive):** copula minus per-fold training-empirical constant-cell Brier −0.005310 [−0.006056, −0.004558].
- **Marginal overpricing remains in both models** (mean no-vig p vs realized over rate): points 0.50012 vs 0.48458; rebounds 0.49452 vs 0.47981; assists 0.49508 vs 0.48027; threes 0.48225 vs 0.45833. The copula improves joint allocation but does not fix marginal bias.

## Fitted dependence (training-only pairwise composite MLE)

| Pair | Fold 1 ρ | Fold 2 ρ |
|---|---:|---:|
| points × rebounds | 0.2904 | 0.2517 |
| points × assists | 0.1406 | 0.1215 |
| points × threes | **0.7074** | **0.7158** |
| rebounds × assists | 0.1911 | 0.1789 |
| rebounds × threes | 0.1595 | 0.1296 |
| assists × threes | 0.0562 | 0.0678 |
| min eigenvalue of 4×4 R | 0.2774 | 0.2727 |

Both 4×4 correlation matrices were positive definite **without projection** (projected = false). The three NBA pairs shared with round 546's PRA triple fit closely (fold 1: 0.2904/0.1406/0.1911 vs 546's 0.2922/0.1380/0.1903; fold 2: 0.2517/0.1215/0.1789 vs 546's 0.2620/0.1204/0.1786), as expected — the same underlying markets, on the quad-complete subset.

## What this means / limitations

1. The 16-cell joint distribution of closing bookmaker no-vig marginals for same-player four-market quads is **not** the independence product; a stable training-fitted quadrivariate Gaussian copula improves proper joint scores out of sample in both chronological seasons and in the all-4-over event.
2. The effect order matches mechanical dependence: points × threes (ρ ≈ 0.71) dominates; rebounds × threes, rebounds × assists and points pairs are moderate (0.13–0.29); assists × threes is near zero (0.06–0.07).
3. This does **not** show a profitable or executable edge. Real joint/SGP prices were not in the data; bookmaker prop marginals may themselves come from a coherent joint model while standalone quotes are not individually coherent, so beating a naive product is expected. Rows repeat within games (871 game clusters, not 10,896 independent units), though game-equal sensitivities keep the same sign.
4. No real Kalshi prices, no joint Kalshi combo asks, no live or prospective data; the sample is historical and exposed. Any builder correlation use should treat these ρ values as descriptive starting values, not validated parameters for pricing.

## What was promoted

**Nothing.** No model, calibrator, blend, threshold, production file, daemon, order, bet or RFQ changed. 0 promotions.

## What to do next

1. Do not rescore `quadrivariate_copula_same_player_nba_fs_wf_2023_2026` (3 of 3 looks used). Treat it as a closed exposed diagnostic.
2. The real pending test remains scoring frozen copula-implied joint probabilities against **actual Kalshi same-game/same-player combo or SGP asks** on a prospectively frozen post-Dec-26 cohort (one canonical side per contract, pre-registered before settlement, exact ceil fee), once `results.jsonl` settles. No such quote panel is on disk this round.
3. For paper parlay/SGP win-chance, the useful stable same-player dependence numbers are: points × threes ρ ≈ +0.71, points × rebounds 0.25–0.29, rebounds × assists 0.18–0.19, rebounds × threes 0.13–0.16, points × assists 0.12–0.14, assists × threes 0.06–0.07; do not use independence for same-player legs if a joint estimate is needed. This is calibration only, not an edge.
4. Wait for fresh post-Dec-25/26 settled real-Kalshi data for the queue-top shadow validation and the `alt_dist-v1` NFL prospective test; CURRENT 9 / CURRENT 10 remain OPEN / WAITING; P1 stays locked BLOCKED.

## Verification and counts

- [verify_round547.py](verify_round547.py): **151/151 checks PASS** ([verification.json](verification.json)).
- Numerical diagnostics: 0 clipped cells; max orthant-sum error 3.03e-5; max marginal recovery error 2.53e-5; raw cell probabilities in [0.000131, 0.242067]. High-precision (`abseps=1e-10`, `maxpts=200000`) spot recomputation on 8 deterministic test rows: orthant-sum error 5.57e-7, marginal error 5.52e-7, max per-row Brier diff 1.99e-5, log-loss diff 6.98e-5, p(cell 1111) diff 4.82e-6, P(≥3-over) diff 5.26e-6.
- Both 4×4 `R` matrices positive definite without projection; rho identical across all 16 shards; train/test game-disjoint verified; 0 duplicate/ties/mismatch rows in the source panel.
- **10,896 exposed historical bookmaker-close-proxy test quad-rows / 871 games**; **0 real-Kalshi comparisons**, **0 prospective legs**, **0 held-out OOS**, **0 clock snapshots**, **0 promotions**.
- Look ledger: 3 rows registered under `quadrivariate_copula_same_player_nba_fs_wf_2023_2026` in `research/model_continuous/LOOK_LEDGER.jsonl` (`look_count` = 3, closed).
- Off-box execution (CoS-108): Agent37 selftest (job 5.6s, est. $0.00065) + 16-shard run (all 16 succeeded; job 20.5–35.3s each; est. total $0.0102), input `fs_nba_base.parquet` only. Local host ran only the merge/bootstrap/verify (light).
- Files: `PREREG.md`, `score_round547_worker.py`, `merge_round547.py`, `result.json`, `verify_round547.py`, `verification.json`, `REPORT.md`, `agent37_run/`, `agent37_selftest/`.

## Confidence

- **High** in the arithmetic, counts, fold discipline, rho reproduction, numerical diagnostics and verification.
- **Moderate** in the general claim that the fitted quadrivariate copula captures stable same-player dependence for these seasons on this bookmaker-close panel; high in the narrower mechanical facts (points × threes ≈ 0.71, other pairs 0.06–0.29).
- **Low** in any tradable-edge, real-ask, SGP-pricing or production claim — this round tested none of those; the independence baseline is not an executable quote.

VERDICT_SUMMARY: PARTIAL with 3 pre-registered full-season multi-season walk-forward quadrivariate Gaussian copula looks on same-player four-market NBA prop quads (points, rebounds, assists, threes) scored on 10,896 exposed historical bookmaker-close-proxy test quad-rows / 871 games (fold 1 5,710/437, fold 2 5,186/434; total panel 16,370 quads / 1,294 games; 0 real-Kalshi asks) and 0 promotions — **all 3 registered looks meet the pre-registered paper-only shape criterion** (Δ copula − independence): joint 16-cell Brier −0.019161 [−0.020428, −0.017817] (Holm p 1.19e-183; 0.912907 vs 0.932067), joint 16-cell log-loss −0.153023 [−0.162065, −0.143234] (Holm p 9.69e-217; 2.577322 vs 2.730345), all-4-over event Brier −0.001357 [−0.002136, −0.000609] (Holm p 4.42e-4; 0.091093 vs 0.092450), same negative sign in every fold and game-equal sensitivity −0.018890 [−0.020334, −0.017514]; both 4×4 correlation matrices positive definite without projection (min eig 0.2774/0.2727), training-only rho stable across folds and dominated by mechanical points × threes (≈0.71; other pairs 0.06–0.29), 0 clipped cells, max orthant-sum error 3.03e-5, 151/151 verification checks PASS, 0 real-Kalshi comparisons, 0 held-out OOS, 0 clock snapshots, 0 promotions (lead counterargument: independence of closing no-vig marginals is a strawman baseline, not a real joint/SGP quote; no executable price was tested, quad-rows repeat within games, and both models share the same 1.5–2.4 pp marginal overpricing — the result is a stable same-player dependence fact, not an edge over any executable price); confidence: high in arithmetic/counts/rho/verification, moderate in the general dependence claim, low in any tradable-edge claim.
