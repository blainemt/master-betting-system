# Round 546 — Trivariate Gaussian copula on same-player three-market prop triples (full-season multi-season walk-forward, bookmaker-close proxy)

**Date:** 2026-12-26 PT
**Work item:** Queue-top HARD RULE 2026-12-26 PT option (1) — full-season multi-season walk-forward discrete/copula decomposition. CURRENT 9 and CURRENT 10 are OPEN / WAITING with no new scoreable data; P1–P6 are BLOCKED/DONE (P1 locked, not picked); Nov 29 holdout has 0 qualifying held-out OOS; round 450 CBB is sealed; **no post-Dec-25 settled real-Kalshi data is on disk** (`research/forward_tracker/results.jsonl` mtime 2026-12-26 02:05 PT ends `26DEC25`; `strategy_lab/chalk_capture/data/settled.jsonl` max date code `26DEC25`; `data/raw/nba_v2/updates/2026-12-26/` latest daily file is `2026-12-25.json`). This round therefore tested the first **trivariate (8-cell, three-market, same-player) Gaussian copula** over multi-season NBA and NFL closing-line prop panels, pre-registered before scoring as sample `trivariate_copula_same_player_fs_wf_2023_2026` (3 looks).

## Strongest counterargument first

**This is a joint-dependence fact against a strawman baseline, not an edge over any executable price.** The comparator is the product of three closing no-vig bookmaker marginals. Real same-game parlay / correlated-combo prices already incorporate positive dependence, and this round has **0 real Kalshi asks, 0 joint/SGP quotes, 0 held-out OOS and 0 prospective legs**. The gains are also concentrated in **mechanically related same-player markets**: points × threes (ρ ≈ 0.71, because made threes are points) and NFL receptions × receiving yards (ρ ≈ 0.77–0.78, because catches accumulate yards), while the least mechanical NBA triple (rebounds, assists, threes) barely moves (ΔBrier −0.00215). The fitted dependence is stable across seasons, so this is essentially "same-player counting stats covary and bookmaker marginals are not jointly coherent under independence", not a discoverable mispricing. Both models use the same marginals and **leave the same marginal overpricing unfixed** (realized over rates are 1.5–2.4 pp below mean no-vig over probabilities across combos). Anyone quoting a real 3-leg combo at independence would be wrong, but no such executable quote was tested. A secondary caveat: these same seasons and many of the same pairwise markets were already exposed in rounds 541–543; the trivariate sample is new but the underlying panel is not held out.

## What was tested

- **Panel and construction:** `research/freebuff_runs/fs_nba_base.parquet` (73,943 rows, 1,297 games, seasons 2023-24..2025-26) and `research/freebuff_runs/fs_nfl_contracts_features.parquet` (41,038 rows, 561 games, modal main-line rows only: 16,396). Read-only. Each triple is one `(gid, pid, season)` with all three specified markets present at the closing main line (`line`), realized `y_i = 1(actual_i > line_i)`, marginal `p_i` = closing no-vig over probability (`nv_over` for NBA; `market_p` for NFL). Preflight verified 0 nulls in required columns, 0 duplicate `(gid, pid, market)`, 0 ties `actual == line`, and 0 mismatches between `y` and the source over flag over all rows.
- **NBA triples:** PRA = points/rebounds/assists; PRT = points/rebounds/threes; PAT = points/assists/threes; RAT = rebounds/assists/threes. **NFL:** REC = receptions/reception_yds/rush_yds. NHL has only two same-player markets (points, SOG), so no NHL triple.
- **Chronological folds (game-disjoint asserted; same folds as rounds 536–543):** NBA fold 1 train 2023-24 → test 2024-25; fold 2 train 2023-24 + 2024-25 → test 2025-26. NFL fold 1 train 2023 → test 2024; fold 2 train 2023 + 2024 → test 2025.
- **Baseline:** independence product of the three closing marginals on the 8 over/under cells. **Challenger:** trivariate Gaussian copula with the same marginals and latent correlation matrix `R`; each pairwise `ρ_ij ∈ [−0.95, 0.95]` fitted by training-only bivariate MLE; nearest-correlation projection only if `R` was not positive definite. No test outcomes entered any `ρ`.
- **Scores:** 8-cell joint Brier `Σ_c (P_c − Y_c)^2` and joint log-loss `−log clip(P_realized, 1e-6, 1−1e-6)`. Negative Δ = copula better than independence.
- **Numerical method:** bivariate normal CDF via 24-node Gauss–Legendre Plackett integral; trivariate normal CDF by conditioning on leg 3 (192-node outer quadrature in `u = Φ(z)`, 96-node inner bivariate quadrature). Preflight vs `scipy.stats.multivariate_normal.cdf`: max abs error 2.2e-16 (bivariate), **7.04e-7** (trivariate); at ρ=0 cells matched independence to 4.5e-16; marginal recovery error 2.2e-16; **0 clipped cell probabilities** on all scored rows. All 10 fitted correlation matrices were positive definite without projection (raw min eigenvalue 0.2161–0.8067).

## Data counts

| Sample | Combo/group | 2023-24 / 2023 | 2024-25 / 2024 | 2025-26 / 2025 | Test triples | Test games |
|---|---|---:|---:|---:|---:|---:|
| NBA | PRA | 6,121 (423 g) | 6,252 (437 g) | 5,705 (435 g) | 11,957 | 872 |
| NBA | PRT | 5,686 | 5,832 | 5,497 | 11,329 | 871 |
| NBA | PAT | 5,478 | 5,737 | 5,208 | 10,945 | 871 |
| NBA | RAT | 5,483 | 5,712 | 5,187 | 10,899 | 871 |
| NFL | REC | 479 (173 g) | 611 (192 g) | 649 (194 g) | 1,260 | 386 |

Look 3 pools PRT + PAT + RAT: **33,173 test triple-rows / 871 unique games** (rows repeat across combos within player-games; clustered by `gid`). PREREG preflight listed 872 games for this pooled look; the exact union is **871** because 2025-26 PRA has 435 test games while PRT/PAT/RAT each have 434. Row counts are unchanged. Total exposed test triple-rows across all combos and the NFL = **46,390** (NBA 45,130 across four combos; NFL 1,260).

## Registered looks (all three pre-registered, 2,000-draw game-cluster bootstrap, seed 20261246, Holm across 3)

| Look | n / games | ΔBrier (copula − independence) | 95% cluster CI | raw p | Holm p | Brier copula vs indep | Δ log-loss [95% CI] |
|---|---:|---:|---|---:|---:|---|---|
| NBA PRA triple | 11,957 / 872 | **−0.004452** | [−0.005559, −0.003328] | 5.71e-15 | 5.71e-15 | 0.865670 vs 0.870122 | −0.017693 [−0.021690, −0.013526] |
| NFL REC triple | 1,260 / 386 | **−0.037307** | [−0.044154, −0.030205] | 2.15e-26 | 4.30e-26 | 0.831466 vs 0.868774 | −0.161894 [−0.191738, −0.131499] |
| NBA non-PRA triples (PRT+PAT+RAT) | 33,173 / 871 | **−0.023807** | [−0.025250, −0.022402] | 7.24e-233 | 2.17e-232 | 0.842141 vs 0.865948 | −0.099417 [−0.105524, −0.093547] |

**Decision-rule check:** each registered look has CI strictly below 0, Holm p ≤ 0.05, the same negative sign in **both** folds and negative descriptive joint log-loss Δ with CI below 0. Under the pre-registered rule, **all three looks are paper-only shape results** (copula improves on independence). No promotion follows.

## Per-fold and per-combo descriptives

- **NBA PRA:** fold 1 n=6,252/437 games ΔBrier −0.003922 [−0.005484, −0.002314]; fold 2 n=5,705/435 ΔBrier −0.005033 [−0.006585, −0.003459]; game-equal fold means −0.003976 / −0.004627. Δlog-loss −0.016801 / −0.018672.
- **NFL REC:** fold 1 n=611/192 ΔBrier −0.033886 [−0.044411, −0.023224]; fold 2 n=649/194 ΔBrier −0.040529 [−0.049784, −0.030879]; game-equal −0.033885 / −0.040395. Δlog-loss −0.146133 / −0.176731.
- **NBA non-PRA pool:** fold 1 n=17,281/437 ΔBrier −0.022609 [−0.024562, −0.020572]; fold 2 n=15,892/434 ΔBrier −0.025110 [−0.027286, −0.022814]; game-equal −0.022681 / −0.024784. Δlog-loss −0.095415 / −0.103769.
- **Per NBA combo:** PRT −0.035725 [−0.037930, −0.033563] (n=11,329); PAT −0.033031 [−0.035121, −0.030972] (n=10,945); **RAT only −0.002155 [−0.002952, −0.001385]** (n=10,899). The mechanical points × threes dependence drives almost all non-PRA gain.
- **All-sports descriptive pool** (NBA PRA + NFL REC, 1,258 sport-game clusters): ΔBrier −0.007584 [−0.008830, −0.006282], Δlog-loss −0.031440 [−0.036403, −0.026302]; not a registered look.

## Fitted dependence (training-only pairwise composite MLE)

| Combo | Fold 1 (ρ12, ρ13, ρ23) | Fold 2 (ρ12, ρ13, ρ23) | Min eigenvalue f1 / f2 |
|---|---|---|---:|
| PRA (pts, reb, ast) | (0.2922, 0.1380, 0.1903) | (0.2620, 0.1204, 0.1786) | 0.7012 / 0.7290 |
| PRT (pts, reb, 3PM) | (0.2864, **0.7072**, 0.1600) | (0.2517, **0.7174**, 0.1326) | 0.2805 / 0.2721 |
| PAT (pts, ast, 3PM) | (0.1405, **0.7078**, 0.0562) | (0.1213, **0.7158**, 0.0690) | 0.2871 / 0.2823 |
| RAT (reb, ast, 3PM) | (0.1927, 0.1599, 0.0574) | (0.1799, 0.1298, 0.0684) | 0.7759 / 0.8067 |
| NFL REC (rec, rec_yds, rush_yds) | (**0.7831**, −0.0555, −0.0217) | (**0.7626**, −0.0151, 0.0563) | 0.2161 / 0.2341 |

Dependence is highly stable between folds. A training-only full 3-parameter joint MLE sensitivity on NBA PRA (fast 64×32 quadrature) converged (17/18 iterations), returned the same parameters as the pairwise-composite fit to ≥9 decimals, λ_min 0.7012/0.7290, and identical test ΔBrier −0.003922 / −0.005033. Round 541's bivariate NBA pairs were only PTS×REB, PTS×AST and REB×AST (ρ 0.12–0.29); the triple-complete PRA fits here reproduce those values closely (PTS×REB 0.2922/0.2620 vs 0.2901/0.2627; PTS×AST 0.1380/0.1204 vs 0.1379/0.1208; REB×AST 0.1903/0.1786 vs 0.1918/0.1793). The large points × threes dependence (≈0.71) is new to this round's threes triples.

## Calibration descriptives (not registered looks)

- **All-three-over event** (cell 111): realized 0.1471 (PRA), 0.1706 (NFL), 0.1656 (non-PRA); independence predicts 0.1225 / 0.1211 / 0.1189; trivariate copula predicts 0.1691 / 0.1871 / 0.1848. The copula overpredicts the all-over cell too, just less than independence underpredicts it. Event Brier Δ (descriptive): PRA −0.000089 [−0.000679, +0.000486] (null); NFL −0.002257 [−0.005028, +0.000567] (null); non-PRA −0.002594 [−0.003403, −0.001834].
- **At-least-two-over event:** realized 0.4857 / 0.4778 / 0.4704; copula 0.4955 / 0.4953 / 0.4896; independence 0.4950 / 0.4924 / 0.4875. Event Brier Δ CIs cross 0 for all three samples.
- **Marginal overpricing remains in both models** (mean no-vig p vs realized over rate): PRA legs (0.5002 vs 0.4858; 0.4947 vs 0.4820; 0.4951 vs 0.4815); non-PRA legs (0.4983 vs 0.4828; 0.4947 vs 0.4796; 0.4821 vs 0.4581); NFL legs (0.4945 vs 0.4730; 0.5003 vs 0.4833; 0.4900 vs 0.4690). The copula improves joint allocation but does not fix marginal bias.
- **Training-empirical constant-cell baseline:** copula beats it too — PRA −0.004295 [−0.005180, −0.003445], NFL −0.006267 [−0.009241, −0.003378], non-PRA −0.008398 [−0.009526, −0.007348]; descriptive only.

## What this means / limitations

1. The 8-cell joint distribution of closing bookmaker no-vig marginals for same-player prop triples is **not** the independence product; adding a stable training-fitted trivariate Gaussian copula improves proper joint scores out of sample across two chronological seasons in every sample and fold.
2. The effect order matches mechanical dependence: points × threes (ρ ≈ 0.71) and receptions × receiving yards (ρ ≈ 0.77) dominate; rebounds/assists/threes (ρ ≤ 0.19) has a tiny but statistically nonzero gain.
3. This does **not** show a profitable or executable edge. Real joint/SGP prices were not in the data; bookmaker prop marginals may themselves come from a coherent joint model while standalone quotes are not individually coherent, so beating a naive product is expected. Pair/triple rows are repeated within games (handled by game clustering, 872 games, not 11,957 independent units), though the game-equal sensitivities keep the same sign.
4. No real Kalshi prices, no joint Kalshi combo asks, no live or prospective data; the sample is historical and exposed. Any builder correlation use should treat these ρ values as descriptive starting values, not validated parameters for pricing.

## What was promoted

**Nothing.** No model, calibrator, blend, threshold, production file, daemon, order, bet or RFQ changed. 0 promotions.

## What to do next

1. Do not rescore `trivariate_copula_same_player_fs_wf_2023_2026` (3 of 3 looks used). Treat this as a closed exposed diagnostic.
2. The real pending test remains scoring frozen copula-implied joint probabilities against **actual Kalshi same-game/same-player combo or SGP asks** on a prospectively frozen post-Dec-26 cohort (one canonical side per contract, pre-registered before settlement, exact ceil fee), once `results.jsonl` settles. No such quote panel is on disk this round.
3. For paper parlay/SGP win-chance, the useful numbers are the stable same-player dependencies: points × threes ρ ≈ +0.71, NFL receptions × receiving yards ρ ≈ +0.77, NBA points/rebounds/assists ρ 0.12–0.29, rebounds/assists/threes ρ 0.06–0.19; do not use independence for same-player legs if a joint estimate is needed. This is calibration only, not an edge.
4. Do not infer anything about Kalshi asks or available prices from this round; wait for fresh post-Dec-25/26 settled real-Kalshi data for the queue-top shadow validation and the `alt_dist-v1` NFL prospective test.
5. CURRENT 9 / CURRENT 10 remain OPEN / WAITING; P1 stays locked BLOCKED.

## Verification and counts

- [verify_round546.py](verify_round546.py): **246/246 checks PASS** ([verification.json](verification.json)).
- Preflight checks all pass: bivariate CDF max error 2.2e-16, trivariate CDF max error 7.04e-7 vs SciPy, ρ=0 cell equality 4.5e-16, marginal recovery 2.2e-16; 0 clipped cells; independent SciPy re-check of cells at all 10 fitted R < 5e-5 max diff.
- All 10 training-fitted `R` matrices PD with no projection (min eig 0.2161–0.8067); game-disjoint train/test verified; 0 duplicate/ties/mismatch rows in source panels.
- **46,390 exposed historical bookmaker-close-proxy test triple-rows** (NBA 45,130 across four combos / up to 872 games; NFL 1,260 / 386 games); **0 real-Kalshi comparisons**, **0 prospective legs**, **0 held-out OOS**, **0 clock snapshots**, **0 promotions**.
- Look ledger: 3 rows registered under `trivariate_copula_same_player_fs_wf_2023_2026` in `research/model_continuous/LOOK_LEDGER.jsonl`; `LOOK_COUNTS.md` render was not refreshed because the shared `look_ledger.py --render` currently crashes on pre-existing zero-width rows from `nightly_2026-12-09` (not modified by this round).
- Files: `PREREG.md`, `score_round546.py`, `result.json`, `verify_round546.py`, `verification.json`, `REPORT.md`.

## Confidence

- **High** in the arithmetic, counts, model math, quadrature accuracy, fold discipline, rho reproduction and verification.
- **Moderate** in the general claim that the fitted trivariate copula captures stable same-player dependence for these seasons/bookmaker-close panel; high in the narrower mechanical facts (points × threes, receptions × receiving yards).
- **Low** in any tradable-edge, real-ask, SGP-pricing or production claim — this round tested none of those; the independence baseline is not an executable quote.

VERDICT_SUMMARY: PARTIAL with 3 pre-registered full-season multi-season walk-forward trivariate Gaussian copula looks on same-player three-market prop triples scored on 46,390 exposed historical bookmaker-close-proxy test triple-rows (NBA 45,130 across four combos: PRA 11,957/872 games, PRT 11,329/871, PAT 10,945/871, RAT 10,899/871; NFL 1,260/386; 0 real-Kalshi asks) and 0 promotions — **all 3 registered looks meet the pre-registered paper-only shape criterion** (ΔBrier copula − independence): NBA PRA −0.004452 [−0.005559, −0.003328] (Holm p 5.71e-15; Brier 0.865670 vs 0.870122), NFL REC −0.037307 [−0.044154, −0.030205] (Holm p 4.30e-26; 0.831466 vs 0.868774), NBA non-PRA pooled −0.023807 [−0.025250, −0.022402] (Holm p 2.17e-232; 0.842141 vs 0.865948), same sign in every fold and in joint log-loss; gains concentrated in mechanical points × threes (ρ ≈ 0.71) and receptions × receiving yards (ρ ≈ 0.77), while rebounds/assists/threes is tiny (−0.002155); all 10 fitted correlation matrices positive definite without projection, training-only rho stable across folds, 0 clipped cells, 33,173 non-PRA rows in 871 games (preflight expected 872; disclosed), 3 ledger rows registered, verification 246/246 checks PASS, 0 real-Kalshi comparisons, 0 held-out OOS, 0 clock snapshots, 0 promotions (lead counterargument: independence of closing no-vig marginals is a strawman baseline, not a real joint/SGP quote; no executable price was tested, triple-rows repeat within games, and both models share the same marginal overpricing — the result is a stable same-player dependence fact, not an edge over any executable price); confidence: high in arithmetic/counts/numerics/verification, moderate in the general dependence claim, low in any tradable-edge claim.
