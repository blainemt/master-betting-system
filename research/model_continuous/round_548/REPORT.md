# Round 548 — Covariate-conditional same-player Gaussian copula dependence (pregame closing-line covariate), NBA/NFL multi-season walk-forward

**Strongest counterargument first.** The two "wins" are microscopic: a **0.000873 Brier** (0.09 pp) improvement on NBA points × threes and **0.000365 Brier** (0.04 pp) on NFL receptions × receiving yards, at Brier levels of 0.673 and 0.653. That is far smaller than the same models' shared marginal overpricing (1.0–2.4 pp on the same test rows) and orders of magnitude below any spread or fee. The comparator is a **constant-ρ Gaussian copula on the same closing bookmaker no-vig marginals**, not a real joint/SGP quote, not a bookmaker joint price, and not a real Kalshi ask. There are **0 real-Kalshi comparisons** here. The result says at most that same-player dependence is mildly non-constant with the anchor market's closing line, and that a constant ρ from rounds 541–547 was already nearly adequate. It is **not** a tradable edge, not OOS, and not a promotion.

## What was done

Queue-top **HARD RULE 2026-12-26 PT option (1)**: full-season multi-season walk-forward on the NBA/NFL closing-line prop panels (bookmaker-close proxy). No new settled post-Dec-25 real-Kalshi data exists on disk (`research/forward_tracker/results.jsonl` mtime 2026-12-26 02:05 PT ends `26DEC25`; no `26DEC26` settled tickers), so prospective Dec 26 shadow validation is not scoreable; Dec 24/25 and Dec 3–25 slices were already scored by rounds 532/534/539/540/544/545 and rescoring them would violate HARD RULE 2026-12-22. CURRENT 9 and CURRENT 10 remain OPEN / WAITING; P1–P6 are BLOCKED or DONE (P1 locked BLOCKED, not picked); the Nov 29 holdout has 0 qualifying held-out OOS; round 450 CBB stays sealed.

**Question tested (new):** does the same-player Gaussian copula correlation ρ vary with a pregame closing-line volume covariate — and does a conditional-ρ copula beat a **constant-ρ copula on the same marginals** out of sample? New sample id `conditional_copula_same_player_fs_wf_2023_2026` (existing 0 looks / 3 planned / 3 remaining, verified before scoring). Rounds 541–543/546/547 tested constant-ρ copulas **against independence**; no prior round fitted conditional ρ or scored conditional-vs-constant.

- Challenger: bivariate `ρ(z) = tanh(β0 + β1·z)` (and for the PRA triple, three pairwise `ρ_ij(z)` assembled into a per-row 3×3 correlation matrix), fitted by training-only bivariate/composite MLE on the observed cells, anchored at each market's exact closing no-vig main-line marginal. Covariate `z` = training-standardized closing main line of the anchor market (points line for both NBA looks; receptions line for the NFL look).
- Baseline: the same Gaussian copula with constant ρ on the same marginals (round 541/546 construction).
- Folds (train → test, game-disjoint): NBA 2023-24 → 2024-25 and 2023-24+2024-25 → 2025-26; NFL 2023 → 2024 and 2023+2024 → 2025.
- Scores: proper joint cell Brier and log-loss. Inference: 2,000-draw game-cluster bootstrap (seed 20261248), Holm across 3 looks.

## Registered look results (exposed bookmaker-close proxy; 0 real Kalshi asks)

| Look | Test rows / games | ΔBrier (cond − const) | 95% CI | Raw p | Holm p | Brier cond vs const | Δ log-loss |
|---|---:|---:|---|---:|---:|---:|---:|
| `nba_pts_x_3pm_biv_joint_brier_cond_minus_const` | 11,470 / 872 | **−0.000873** | [−0.001402, −0.000326] | 0.00151 | **0.00453** | 0.672585 vs 0.673458 | −0.002861 [−0.004299, −0.001375] |
| `nba_pra_trivar_joint_brier_cond_minus_const` | 11,957 / 872 | **−0.000167** | [−0.000350, +0.000020] | 0.0703 | **0.0703** | 0.865502 vs 0.865670 | −0.000600 [−0.001311, +0.000104] |
| `nfl_rec_x_recyds_biv_joint_brier_cond_minus_const` | 4,506 / 388 | **−0.000365** | [−0.000663, −0.000070] | 0.0152 | **0.0303** | 0.653127 vs 0.653491 | −0.001166 [−0.002080, −0.000267] |

**Outcome against the pre-registered decision rule (paper-only shape result: CI strictly below 0, Holm p ≤ 0.05, same negative sign in every fold, joint log-loss negative):**

- **NBA points × threes bivariate: meets the paper-only shape criterion.** Fold 1 (5,897 rows / 438 games) −0.000428 [−0.001233, +0.000402]; fold 2 (5,573 / 434) −0.001344 [−0.002028, −0.000620]; game-equal sensitivity −0.000874 [−0.001450, −0.000295].
- **NFL receptions × receiving yards bivariate: meets the paper-only shape criterion.** Fold 1 (2,151 / 193) −0.000273 [−0.000599, +0.000064]; fold 2 (2,355 / 195) −0.000448 [−0.000910, +0.000049]; game-equal −0.000347 [−0.000683, −0.000030]. Both individual fold CIs cross 0.
- **NBA PRA trivariate: no demonstrated difference** (CI crosses 0; Holm p 0.0703). Fold 1 −0.000127 [−0.000378, +0.000121], fold 2 −0.000211 [−0.000495, +0.000079]; joint log-loss CI crosses 0. Descriptive game-equal sensitivity −0.000213 [−0.000409, −0.000018].

## Fitted dependence (training-only; descriptive)

- **NBA points × threes:** β0 0.8968 / 0.9147, β1 **−0.1818 / −0.1517** (fold 1 / fold 2). Implied ρ at z = −2 / 0 / +2: **0.851 / 0.715 / 0.488** (fold 1) and **0.839 / 0.723 / 0.545** (fold 2); constant ρ 0.7082 / 0.7184. Dependence is stronger for low-points-line players and falls with the points line; stable sign and size across folds.
- **NFL receptions × receiving yards:** β0 1.1779 / 1.1425, β1 **−0.0499 / −0.0819**. ρ at z = −2 / 0 / +2: 0.856 / 0.827 / 0.793 (fold 1) and 0.863 / 0.815 / 0.753 (fold 2); constant ρ 0.8265 / 0.8143. Small downward tilt with the receptions line.
- **NBA PRA:** points × assists ρ falls with the points line (0.1385 → 0.0256 at z = +2, fold 1; 0.1210 → 0.0010, fold 2; β1 −0.0569 / −0.0603); points × rebounds mild decline (β1 −0.0300 / −0.0278); rebounds × assists flat (β1 +0.0117 / −0.0079). Constant pair ρ (0.2922 / 0.1380 / 0.1903 fold 1; 0.2620 / 0.1204 / 0.1786 fold 2) reproduces round 546's PRA fits to <1e-12 (verifier check <1e-6); constant 3×3 raw min eigenvalues 0.7012 / 0.7290, not projected.
- **Shared marginal calibration (both models, unchanged):** realized over rates are below mean no-vig marginals in every market — NBA PRA realized 0.4858 / 0.4820 / 0.4815 vs mean p 0.5002 / 0.4947 / 0.4951 (1.3–1.5 pp); NBA points × threes realized 0.4845 vs 0.4999 (−1.5 pp), 0.4581 vs 0.4817 (−2.4 pp); NFL realized 0.4731 vs 0.4922 (−1.9 pp), 0.4905 vs 0.5007 (−1.0 pp). Conditioning ρ does not touch this overpricing.

## Numerical diagnostics and verification

- **0 clipped cells** in all three looks; **0 per-row correlation-matrix repairs** (all per-row 3×3 matrices positive definite without shrinkage); max marginal-recovery error 2.22e-16 (PRA) and 0.0 (bivariate); max orthant-sum error 1.11e-16; all 10 conditional optimizer fits converged (`cond_success=True` everywhere).
- [verify_round548.py](verify_round548.py): **175/175 checks PASS** ([verification.json](verification.json)) — counts, fold splits, arithmetic, deterministic bootstrap and Holm reproduction, look-ledger rows, constant-fit reproduction vs round 546, diagnostics bounds, and high-precision (`scipy.stats.multivariate_normal.cdf`, `abseps=1e-9/1e-11`) spot recomputation of bivariate and trivariate joint scores on deterministic sample rows.
- Off-box execution (CoS-108): Agent37 self-test (job 19.0s, est. $0.00127) + 16-shard run (16/16 succeeded, all deleted, cleanup_errors empty; job 14.8–26.8s each; est. total $0.03051), inputs `fs_nba_base.parquet` and `fs_nfl_contracts_features.parquet` only. A first 16-shard attempt had 15/16 shards succeed and one sandbox (`shard-4`) create/cleanup failure with no output; its 15 partial outputs were discarded (not committed), `agent37_runner.py cleanup` was run, and the batch was rerun cleanly into `agent37_run/`. Local host ran only the light merge/bootstrap/verify.
- **Exposed historical bookmaker-close proxy rows: 11,470 + 11,957 + 4,506 = 27,933 look-rows (2,132 game-look clusters); 0 real-Kalshi comparisons, 0 prospective legs, 0 held-out OOS, 0 clock snapshots, 0 promotions.**
- Look ledger: 3 rows registered under `conditional_copula_same_player_fs_wf_2023_2026` (`look_count` = 3, closed).

## What this means

1. Same-player dependence on this bookmaker-close panel is **mildly line-dependent**: the points × threes correlation is clearly higher at low points lines (ρ ≈ 0.85 at z = −2) and lower at high lines (ρ ≈ 0.49–0.55 at z = +2), with a consistent negative slope in both NBA folds; the NFL receptions × receiving-yards tilt is much smaller.
2. That line dependence buys only **0.04–0.09 pp** of joint Brier out of sample over a constant-ρ copula; the NBA PRA triple shows no demonstrated gain (CI crosses 0). Practical implication: the **constant-ρ tables from rounds 541–547 remain adequate** for descriptive/paper parlay joint use; conditioning on the line is optional and negligible for pricing.
3. This is **not an edge over any executable price**. No real Kalshi ask, no joint/SGP quote, and no bookmaker joint price was tested; the comparator is the same copula with a constant ρ on the same marginals. Both models leave the 1.0–2.4 pp marginal overpricing unfixed. Rows repeat within games (cluster bootstrap used; game-equal sensitivities agree).

## What was promoted

**Nothing.** No model, calibrator, blend, threshold, production file, daemon, order, bet or RFQ changed. **0 promotions.**

## What to do next

1. Do not rescore `conditional_copula_same_player_fs_wf_2023_2026` (3 of 3 looks used). Treat it as a closed exposed diagnostic.
2. The real pending test is unchanged: score the frozen copula-implied joint against **actual Kalshi same-game/same-player combo or SGP asks** on a prospectively frozen post-Dec-26 cohort (one canonical side per contract, pre-registered before settlement, exact ceil fee), once `research/forward_tracker/results.jsonl` settles new dates. No such quote panel or settled `26DEC26` data is on disk this round.
3. For paper parlay/SGP win-chance, keep the constant same-player ρ table (NBA points × threes ≈ 0.71; other pairs 0.06–0.29; NFL receptions × receiving yards ≈ 0.81–0.83); optionally note the mild line tilt (NBA points × threes ρ ≈ 0.85 at very low lines down to ≈ 0.50 at very high lines) as a descriptive refinement, not a validated parameter.
4. Wait for fresh post-Dec-25/26 settled real-Kalshi data for the queue-top shadow validation and the NFL `alt_dist-v1` prospective test; CURRENT 9 / CURRENT 10 remain OPEN / WAITING; P1 stays locked BLOCKED.

## Confidence

- **High** in the arithmetic, counts, fold discipline, deterministic bootstrap/Holm reproduction, rho reproduction, numerical diagnostics and verification (175/175 pass).
- **Moderate** in the general claim that NBA points × threes dependence declines with the points line and that NFL receptions × receiving yards declines slightly with the receptions line on this panel; high in the narrow fact that estimated slopes have the same sign across both folds.
- **Low** in any tradable-edge, real-ask, SGP-pricing or production claim — none was tested, and the measured Brier gains are negligible.

VERDICT_SUMMARY: PARTIAL with 3 pre-registered full-season multi-season walk-forward covariate-conditional same-player Gaussian copula looks (conditional ρ(z) = tanh(β0+β1·z) on the training-standardized closing anchor-market line vs constant-ρ copula on the same closing no-vig marginals) scored on 27,933 exposed historical bookmaker-close-proxy test rows — NBA points×threes 11,470 rows/872 games ΔBrier −0.000873 [−0.001402, −0.000326] (Holm p 0.00453; 0.672585 vs 0.673458; Δlog-loss −0.002861; β1 −0.1818/−0.1517, ρ 0.851→0.488 from z=−2 to z=+2), NFL receptions×receiving yards 4,506/388 ΔBrier −0.000365 [−0.000663, −0.000070] (Holm p 0.0303; 0.653127 vs 0.653491; β1 −0.0499/−0.0819), and NBA PRA triple 11,957/872 ΔBrier −0.000167 [−0.000350, +0.000020] (Holm p 0.0703, CI crosses 0, no demonstrated difference) — the two bivariate looks meet the paper-only shape criterion (same negative sign in both folds, negative joint log-loss) while the trivariate look is null; 0 clipped cells, 0 correlation repairs, constant PRA ρ reproduces round 546 to <1e-12, 175/175 verification checks PASS, 0 real-Kalshi comparisons, 0 held-out OOS, 0 clock snapshots, 0 promotions (lead counterargument: the gains are 0.04–0.09 pp Brier over a constant-ρ copula on the same bookmaker marginals, the comparator is not a real joint/SGP quote or any executable price, and both models leave the same 1.0–2.4 pp marginal overpricing unfixed — a mild dependence-moderation fact, not an edge); confidence: high in arithmetic/counts/rho/verification, moderate in the general line-dependence claim, low in any tradable-edge claim.
