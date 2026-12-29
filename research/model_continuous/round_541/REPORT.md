# Round 541 report — same-player cross-market bivariate Gaussian copula on multi-season NBA/NHL/NFL prop pairs

**Date:** 2026-12-26 PT
**Work item:** Queue order / HARD RULE 2026-12-26 PT option (1). With CURRENT 9 and CURRENT 10 OPEN / WAITING (no unioned historical-tier ledger; no new eligible live-clock capture), P1–P6 BLOCKED/DONE (P1 locked, not picked), the Nov 29 holdout at 0 qualifying held-out OOS, round 450 CBB sealed, and no newly settled real-ask slice on disk (settled real-Kalshi files end 26DEC25; Dec 24 scored by round 540; Dec 25 by rounds 532/534/539; Dec 26 not yet settled), this round ran the first **full-season multi-season walk-forward bivariate copula count decomposition** on same-player same-game prop pairs from the NBA, NHL and NFL closing-line panels.

**Pre-registration:** [PREREG.md](PREREG.md). **Status:** PARTIAL — all 3 pre-registered looks show the copula beating the independence product of closing marginals OOS in joint Brier, with 0 promotions. **Exposed historical bookmaker-close proxy rows only: 0 real-Kalshi comparisons, 0 held-out OOS, 0 promotions.**

## Strongest counterargument to this round's result (lead)

The baseline is a **strawman**: it is the algebraic product of two marginal bookmaker no-vig probabilities, **not** a real same-game-parlay (SGP), bookmaker joint, or Kalshi combo quote. When same-player stat pairs are truly positively dependent (they are: fitted latent ρ 0.12–0.83, stable across seasons), a copula anchored at the *same* marginals mechanically improves joint probability scores over independence — that is the definition of the model, not evidence of market mispricing. Any real joint quote already embeds correlation and vig, so this result **does not show an edge over any executable price, any real Kalshi ask, or any bookmaker joint quote**. It only shows that the closing marginals are not jointly coherent under independence. Additional limits: the comparator panel is a bookmaker-close proxy (no Kalshi ask involved); the seasons are already settled and exposed; and the marginal probabilities themselves are slightly miscalibrated (mean ~0.49 vs realized ~0.48) in both models equally.

## Queue and data checks

- `research/forward_tracker/results.jsonl` (mtime 2026-12-26 02:05 PT) ends at `26DEC25`; `research/strategy_lab/chalk_capture/data/settled.jsonl` max date code is 26DEC25 (32 `26DEC24` + 1,353 `26DEC25` tickers); Dec 26 `quote_time_log` snapshots are pregame only. **No fresh settled real-ask slice is scoreable this round.**
- CURRENT 9 / CURRENT 10 remain **OPEN / WAITING**. P1 stays locked BLOCKED and was not picked.
- Sample id **`cross_market_copula_joint_fs_wf_2023_2026`**: ledger capacity checked before outcomes (existing 0 / planned 3 / remaining 3); 3 rows registered in `LOOK_LEDGER.jsonl` (round 541).

## What was tried

Per [PREREG.md](PREREG.md): build same-player same-game market pairs anchored at each market's closing main-line no-vig probability (`nv_over` for NBA; `market_p` on `modal == True` main-line rows for NHL/NFL):

- **NBA** (`fs_nba_base.parquet`): `PTS×REB` (19,041 pairs), `PTS×AST` (18,155), `REB×AST` (18,097); folds 2023-24→2024-25 and 2023-24..24-25→2025-26.
- **NHL** (`fs_nhl_contracts_features.parquet`): `PTS×SOG` (5,649 pairs); folds 2023-24→2024-25, +24-25→2025-26, +25-26→2026-27.
- **NFL** (`fs_nfl_contracts_features.parquet`): primary `REC×RECYDS` (6,389 pairs); folds 2023→2024, +2024→2025. Other NFL pairs descriptive only.

**Models (same marginals):** baseline = independence product of the two closing marginals; challenger = bivariate Gaussian copula (bivariate probit) `P11 = Φ₂(Φ⁻¹(p_A), Φ⁻¹(p_B); ρ)`, with `ρ` fitted by **training-only** MLE on the 2×2 over/under joint cells and `Φ₂` computed by Gauss–Legendre quadrature (max abs error vs scipy `multivariate_normal.cdf`: 2.2e-16). **Scores:** proper joint scoring on the 4-cell distribution — joint Brier `Σ_c (P_c − Y_c)²` and joint log-loss of the realized cell. Δ = copula − independence; negative = copula better. Game-cluster bootstrap (2,000 draws, seed 20261241), Holm across the 3 looks. All inputs read-only; no real Kalshi ask used. All numbers verified by [verify_round541.py](verify_round541.py): **64/64 checks PASS** ([verification.json](verification.json)).

## Results

### Registered looks (joint Brier Δ = copula − independence; exposed)

| Look | n rows / games | ΔBrier | 95% CI | raw p | Holm p | Brier cop vs indep | Δlog-loss (descr.) |
|---|---:|---:|---|---:|---:|---|---:|
| `nba_pairs_joint_brier_copula_minus_indep` | 36,657 / 872 | **−0.003124** | [−0.003842, −0.002422] | 3.15e-17 | **6.3e-17** | 0.740509 vs 0.743634 | −0.006556 [−0.008010, −0.005098] |
| `nhl_points_sog_joint_brier_copula_minus_indep` | 4,221 / 284 | **−0.004039** | [−0.006180, −0.001861] | 0.000252 | **0.000252** | 0.733810 vs 0.737849 | −0.008799 [−0.013304, −0.004250] |
| `nfl_rec_recyds_joint_brier_copula_minus_indep` | 4,506 / 388 | **−0.089990** | [−0.097191, −0.082428] | 1.06e-119 | **3.17e-119** | 0.653491 vs 0.743482 | −0.199503 [−0.216454, −0.182447] |

All 3 looks meet the pre-registered paper-only shape criterion: CI strictly below 0, Holm p ≤ 0.05, same sign in every fold, and the same sign in the descriptive log-loss Δ. **No promotion.**

### Fitted latent dependence (training-only MLE)

| Pair | ρ fold 1 | ρ fold 2 | ρ fold 3 |
|---|---:|---:|---:|
| NBA PTS×REB | 0.2901 | 0.2627 | — |
| NBA PTS×AST | 0.1379 | 0.1208 | — |
| NBA REB×AST | 0.1918 | 0.1793 | — |
| NHL PTS×SOG | 0.2622 | 0.2312 | 0.2400 |
| NFL REC×RECYDS | 0.8265 | 0.8143 | — |
| NFL REC×RUSHYDS (descr.) | −0.0518 | −0.0140 | — |
| NFL RECYDS×RUSHYDS (descr.) | 0.0417 | 0.0840 | — |

Dependence is stable across chronological folds. As a sanity check, the two low-dependence NFL pairs give null joint-Brier deltas (REC×RUSHYDS +0.000138 [−0.000505, +0.000750]; RECYDS×RUSHYDS −0.000273 [−0.001408, +0.000839]), so the method does not manufacture gains where dependence is near zero.

### Per pair × fold (descriptive joint Brier Δ, cluster bootstrap)

- **NBA:** all 6 pair×fold deltas negative: PTS×REB −0.0050 [−0.007147, −0.002756] / −0.0055 [−0.007599, −0.003475]; PTS×AST −0.0009 [−0.002003, +0.000200] / −0.0018 [−0.002777, −0.000760]; REB×AST −0.0024 [−0.003798, −0.000983] / −0.0031 [−0.004435, −0.001591].
- **NHL PTS×SOG:** −0.0036 [−0.007689, +0.000325] / −0.0053 [−0.009028, −0.001472] / −0.0034 [−0.007302, +0.000604].
- **NFL REC×RECYDS:** −0.0826 [−0.093628, −0.071783] / −0.0968 [−0.107017, −0.086560].

### Descriptive checks

- **Both-over event Brier** (P11 vs realized): NBA +0.000066 [−0.000285, +0.000401]; NHL +0.000349 [−0.000707, +0.001338]; NFL −0.018153 [−0.022680, −0.014038]. CIs cross zero for NBA/NHL (not a registered look).
- **Cell means, realized vs models (primary rows):** NBA realized [0.2604, 0.2240, 0.2210, 0.2945] vs copula [0.2781, 0.2203, 0.2168, 0.2849] vs independence [0.2466, 0.2517, 0.2482, 0.2535]; NHL realized [0.2540, 0.2066, 0.2284, 0.3111] vs copula [0.2779, 0.2024, 0.2224, 0.2973] vs independence [0.2404, 0.2399, 0.2599, 0.2598]; NFL realized [0.3819, 0.0912, 0.1085, 0.4183] vs copula [0.3962, 0.0960, 0.1046, 0.4032] vs independence [0.2465, 0.2457, 0.2542, 0.2536].
- **Vs training-empirical constant cell frequencies** (descriptive): copula is better in all three sports (NBA −0.005879 [−0.006941, −0.004801]; NHL −0.010524 [−0.014137, −0.006903]; NFL −0.007062 [−0.009175, −0.005077]), so the gain is not a constant-cell artifact.
- **All-sports pooled primary rows** (descriptive, cluster by sport+gid): n = 45,384 rows / 1,544 games, ΔBrier −0.011834 [−0.013173, −0.010530], Δlog-loss −0.025922 [−0.028872, −0.023061]; Brier copula 0.731246 vs independence 0.743080.

### What this means

For same-player cross-market prop pairs, the product of closing no-vig marginals systematically misstates the joint: it understates both-win and both-lose cells (e.g., NFL REC×RECYDS realized both-win 0.382 vs independence 0.246, both-lose 0.418 vs 0.253). A training-fitted Gaussian copula reallocates mass onto the diagonal and scores better OOS in every sport and fold. That is a joint-dependence fact useful for any builder that multiplies marginal legs across two stats of the same player without a correlation adjustment — it is **not** a market edge, because no real joint or Kalshi SGP quote was tested.

## What was promoted

**Nothing.** No model, calibrator, blend, threshold or production file changed. No bets, orders, RFQs, spending, Firecrawl use, live-database writes or daemon changes. 0 promotions.

## What to do next

1. **Do not rescore this sample id.** `cross_market_copula_joint_fs_wf_2023_2026` has 3 of 3 looks used and is closed for this specification.
2. **Do not cite this as a beat-ask edge.** It compares copula vs independence on bookmaker-close marginals; no Kalshi ask and no joint quote were involved.
3. **Next real test for the dependence finding:** score the copula-implied joint against **actual Kalshi same-game / same-player combo or multi-leg asks** on a fresh prospectively frozen cohort (one canonical side per contract, pre-registered before settlement), and/or add a correlation-aware joint probability to parlay builders' paper win-chance with the frozen ρ table, then validate on post-Dec-26 forward-tracker legs once they settle.
4. **Wait for post-Dec-26 settled data** for the queue-top real-ask shadow validation (`results.jsonl` still ends 26DEC25) and the new `alt_dist-v1` NFL alt-rung prospective score (lead from round 540).
5. CURRENT 9 and CURRENT 10 remain OPEN / WAITING; P1 stays locked BLOCKED.

Files: [PREREG.md](PREREG.md), [score_round541.py](score_round541.py), [result.json](result.json), [verify_round541.py](verify_round541.py), [verification.json](verification.json), [score.out](score.out), [verify.out](verify.out). Look-ledger rows: `cross_market_copula_joint_fs_wf_2023_2026` (3 looks, round 541; 64/64 verification checks PASS).

VERDICT_SUMMARY: PARTIAL with 3 pre-registered full-season walk-forward bivariate Gaussian copula looks on same-player cross-market prop pairs scored on 45,384 exposed historical bookmaker-close-proxy rows across 3 sports (NBA 36,657 rows/872 games, NHL points×SOG 4,221/284, NFL receptions×receiving yards 4,506/388; 0 real-Kalshi asks) and 0 promotions — all 3 copula-vs-independence joint Brier deltas are significantly below 0: NBA −0.003124 [−0.003842, −0.002422] (Holm p 6.3e-17; Brier copula 0.740509 vs independence 0.743634), NHL −0.004039 [−0.006180, −0.001861] (Holm p 0.000252; 0.733810 vs 0.737849), NFL −0.089990 [−0.097191, −0.082428] (Holm p 3.17e-119; 0.653491 vs 0.743482) — joint log-loss deltas same sign in every sport and fold, training-fitted latent dependence stable across seasons (NBA ρ 0.12–0.29, NHL 0.23–0.26, NFL receptions×receiving yards 0.81–0.83; low-dependence NFL pairs null), pooled descriptive ΔBrier −0.011834 [−0.013173, −0.010530], 64/64 verification checks PASS, 0 real-Kalshi comparisons, 0 held-out OOS, 0 clock snapshots, 0 promotions (lead counterargument: independence of marginal bookmaker no-vig probabilities is a strawman baseline, not a joint/SGP quote, so this shows marginals are not jointly coherent under independence and is not an edge over any executable price); confidence: high (in the arithmetic, counts, fold discipline, rho stability and verification), moderate (in the general claim across these three sports/seasons/bookmaker-close panel), low (in any tradable-edge claim, which this round did not test)
