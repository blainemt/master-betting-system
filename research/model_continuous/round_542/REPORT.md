# Round 542 report — same-game cross-player bivariate Gaussian copula on multi-season NBA/NHL/NFL prop pairs

**Date:** 2026-12-26 PT
**Work item:** Queue order / HARD RULE 2026-12-26 PT option (1). With CURRENT 9 and CURRENT 10 OPEN / WAITING (no unioned historical-tier ledger; no new eligible live-clock capture), P1–P6 BLOCKED/DONE (P1 locked, not picked), the Nov 29 holdout at 0 qualifying held-out OOS, round 450 CBB sealed, and no newly settled real-ask slice on disk (settled real-Kalshi files end 26DEC25; Dec 24 scored by round 540; Dec 25 by rounds 532/534/539; Dec 26 games are not settled), this round ran the first **full-season multi-season walk-forward bivariate Gaussian copula decomposition on same-game cross-player (two different players) same-market prop pairs** from the NBA, NHL and NFL closing-line panels.

**Pre-registration:** [PREREG.md](PREREG.md). **Status:** PARTIAL — 2 of 3 pre-registered looks (NBA, NHL) show the copula beating the independence product of the closing marginals OOS in joint Brier by a very small amount driven entirely by same-team pairs; the NFL look is null; 0 promotions. **Exposed historical bookmaker-close proxy pair-rows only: 0 real-Kalshi comparisons, 0 held-out OOS, 0 promotions.**

## Strongest counterargument to this round's result (lead)

The result is **tiny and structurally biased toward a positive finding**. The independence baseline is a **strawman**: it is the algebraic product of two marginal bookmaker no-vig probabilities, **not** a real same-game-parlay (SGP), bookmaker joint, or Kalshi combo quote. Whenever any real pairwise dependence exists, a copula anchored at the *same* marginals mechanically beats independence — that is the definition of the model, not evidence of market mispricing. The effect sizes are minuscule: NBA ΔBrier −0.000084 (Brier 0.740195 vs 0.740279, a 0.01% relative change; fitted teammate ρ only −0.007 to −0.059) and NHL ΔBrier −0.000854 (driven by NHL teammate points ρ +0.17 to +0.19); NFL is null (+0.000022, CI crosses 0). Three further limits:
1. **Pseudo-replication:** pair-rows are not independent. Each player appears in many pairs inside one game, so the headline `n = 332,253` is not 332k independent observations; effective units are about the game counts (874 / 284 / 387). The game-cluster bootstrap accounts for this, but the p-values are still only small because there are many games, not because the effect is large.
2. **Marginals are miscalibrated in both models:** on NBA test pairs mean closing `p` 0.4934 vs realized 0.4773 (NHL 0.4673 vs 0.4411; NFL 0.4958 vs 0.4877), so the realized cell frequencies differ from both models' implied cell means mainly because the marginals over-predict "over". The copula cannot fix that; it only corrects the residual dependence (NBA realized both-over 0.2253 vs same-team 0.2217 / opponent 0.2285). Most of the cell-level gap is **not** dependence.
3. **No executable price:** no Kalshi ask or joint quote was tested. This does not show an edge over any price, and the historical seasons are already settled and exposed.

## Queue and data checks

- `research/forward_tracker/results.jsonl` (mtime 2026-12-26 02:05 PT) ends at `26DEC25` (741 `26DEC25` rows); **0** `26DEC26` tickers. `research/strategy_lab/chalk_capture/data/settled.jsonl` max date code is 26DEC25 (32 `26DEC24` + 1,353 `26DEC25`); **0** `26DEC26`. Dec 26 `quote_time_log` snapshots through `2026-12-26T22:00Z` are pregame (today's lists show first tips 3:00 PM PT NBA / 5:00 PM PT NFL). **No fresh settled real-ask slice is scoreable this round.**
- CURRENT 9 / CURRENT 10 remain **OPEN / WAITING**. P1 stays locked BLOCKED and was not picked. November 29 holdout: 0 qualifying held-out OOS. Round 450 CBB stays sealed.
- Sample id **`same_game_cross_player_copula_fs_wf_2023_2026`**: ledger capacity checked before outcomes (existing 0 / planned 3 / remaining 3); 3 rows registered in `LOOK_LEDGER.jsonl` (round 542).
- This sample is **different** from round 541's closed `cross_market_copula_joint_fs_wf_2023_2026` (same player, two different markets). Here the pair is **two different players, same game, same market** — never a same-player pair.

## What was tried

Per [PREREG.md](PREREG.md), all numbers verified by [verify_round542.py](verify_round542.py): **97/97 checks PASS** ([verification.json](verification.json), independent 48-node re-fit max ρ diff 3.47e-11, scipy cross-check 1.1e-16).

**Pairs** (all unordered same-game same-market player pairs, per `(sport, gid, market)`; `relationship` = same-team or opponent):

| Sport | Market rows | Total pairs | Test pairs | Test games | Same-team / opponent (test) |
|---|---:|---:|---:|---:|---|
| NBA | 73,943 rows, 1,297 games, 4 markets | 503,468 | 332,253 | 874 | 155,980 / 176,273 |
| NHL | 12,866 modal rows, 389 games, 2 markets | 105,136 | 81,887 | 284 | 39,198 / 42,689 |
| NFL | 16,396 modal rows, 561 games, 3 markets | 81,260 | 58,569 | 387 | 26,896 / 31,673 |

Chronological folds: NBA train 2023-24→test 2024-25, +24-25→test 2025-26; NHL 3 folds to test 2024-25/2025-26/2026-27; NFL train 2023→test 2024, +2024→test 2025. Train/test games disjoint in every fold.

**Models (same marginals):** baseline = independence product of the two closing main-line probabilities; challenger = bivariate Gaussian copula (bivariate probit) `P11 = Φ₂(Φ⁻¹(p_A), Φ⁻¹(p_B); ρ)`, with `ρ` fitted by **training-only** composite (pairwise) MLE on the 2×2 over/under cells within each sport × fold × relationship × market group (40 groups). **Scores:** proper joint scoring on the 4-cell vector — joint Brier `Σ_c (P_c − Y_c)²` and joint log-loss of the realized cell. Δ = copula − independence; negative = copula better. Game-cluster bootstrap (2,000 draws, seed 20265421), Holm across the 3 looks. All inputs read-only; no real Kalshi ask used.

## Results

### Registered looks (joint Brier Δ = copula − independence; exposed bookmaker-close proxy)

| Look | n pairs / games | ΔBrier | 95% CI | raw p | Holm p | Brier cop vs indep | Δlog-loss (descr.) |
|---|---:|---:|---|---:|---:|---|---:|
| `nba_cross_player_joint_brier_copula_minus_indep` | 332,253 / 874 | **−0.000084** | [−0.000109, −0.000059] | 1.65e-11 | **4.96e-11** | 0.740195 vs 0.740279 | −0.000168 [−0.000217, −0.000117] |
| `nhl_cross_player_joint_brier_copula_minus_indep` | 81,887 / 284 | **−0.000854** | [−0.001260, −0.000445] | 3.04e-05 | **6.09e-05** | 0.722004 vs 0.722857 | −0.001540 [−0.002340, −0.000768] |
| `nfl_cross_player_joint_brier_copula_minus_indep` | 58,569 / 387 | +0.000022 | [−0.000037, +0.000084] | 0.481 | **0.481** | 0.743402 vs 0.743380 | +0.000033 [−0.000084, +0.000157] |

Pre-registered paper-only shape criterion (CI strictly below 0, Holm p ≤ 0.05, same sign in every fold, descriptive log-loss same sign):
- **NBA — meets** (both folds negative: −0.0000955 CI [−0.000124, −0.000066] and −0.0000724 CI [−0.000112, −0.000031]; log-loss negative).
- **NHL — meets** (all 3 folds negative: −0.001181, −0.001139, −0.000516, fold 3 CI crosses 0; log-loss negative).
- **NFL — does not** (null; fold 1 +0.000057, fold 2 −0.000009; log-loss CI crosses 0; Holm 0.481).
- **No promotion.** Meets the shape criterion as a tiny paper-only dependence fact, not an edge.

### Where the gain comes from — relationship split (descriptive, game-cluster bootstrap)

| Sport | Relationship | n pairs / games | ΔBrier | 95% CI | p | Δlog-loss |
|---|---|---:|---:|---|---:|---:|
| NBA | same-team | 155,980 / 874 | **−0.000187** | [−0.000238, −0.000137] | 7.7e-13 | −0.000382 |
| NBA | opponent | 176,273 / 871 | +0.000006 | [−0.000007, +0.000020] | 0.383 | +0.000021 |
| NHL | same-team | 39,198 / 284 | **−0.001825** | [−0.002737, −0.000937] | 5.0e-05 | −0.003153 |
| NHL | opponent | 42,689 / 284 | +0.000038 | [−0.000104, +0.000185] | 0.608 | −0.000058 |
| NFL | same-team | 26,896 / 387 | +0.000091 | [−0.000017, +0.000203] | 0.102 | +0.000173 |
| NFL | opponent | 31,673 / 384 | −0.000037 | [−0.000109, +0.000037] | 0.332 | −0.000086 |

**The registered gains are entirely same-team pairs.** Opponent pairs are indistinguishable from independence in all three sports (all CIs cross 0). Pooled over all sports: same-team n=222,074 ΔBrier −0.000442 [−0.000615, −0.000280] (p 2.1e-07); opponent n=250,635 ΔBrier +0.000006 [−0.000021, +0.000037] (p 0.673).

### Fitted training-only latent dependence ρ (stability across folds)

| Sport | Relationship / market | Fold 1 | Fold 2 | Fold 3 |
|---|---|---:|---:|---:|
| NBA | same-team points | −0.0518 | −0.0589 | — |
| NBA | same-team rebounds | −0.0256 | −0.0381 | — |
| NBA | same-team assists | −0.0279 | −0.0440 | — |
| NBA | same-team threes | −0.0068 | −0.0112 | — |
| NBA | opponent points | +0.0178 | +0.0052 | — |
| NBA | opponent rebounds / assists / threes | +0.0150 / +0.0124 / +0.0116 | +0.0086 / +0.0099 / +0.0053 | — |
| NHL | same-team points | +0.1699 | +0.1887 | +0.1944 |
| NHL | same-team SOG | +0.0317 | +0.0506 | +0.0397 |
| NHL | opponent points | −0.0177 | −0.0257 | −0.0338 |
| NHL | opponent SOG | +0.0025 | −0.0153 | −0.0188 |
| NFL | same-team receptions | +0.0190 | −0.0049 | — |
| NFL | same-team rec yds | −0.0466 | −0.0262 | — |
| NFL | same-team rush yds | −0.0317 | −0.0157 | — |
| NFL | opponent receptions / rec yds / rush yds | −0.0076 / +0.0172 / −0.0574 | −0.0115 / +0.0168 / −0.0398 | — |

Dependence is weak but sign-stable in the two sports with a same-team signal: **NHL same-team points are positively dependent (ρ +0.17 to +0.19, stable over 3 folds)**; **NBA same-team pairs are weakly negatively dependent (ρ −0.007 to −0.059)**. NFL ρ magnitudes are all ≤ 0.06 (fold signs flip on same-team receptions +0.019 → −0.005; same-team rec yds −0.047 → −0.026; same-team rush yds −0.032 → −0.016). Per relationship × market descriptive ΔBrier shows the same concentration: NHL same-team points n=23,174 ΔBrier −0.003113 [−0.004606, −0.001625]; NBA same-team points n=42,971 ΔBrier −0.000418 [−0.000546, −0.000287]; all opponent markets across all 3 sports and the NFL same-team pooled look have CIs that cross 0 (one descriptive exception, not a registered look: NFL same-team receptions n=11,561 ΔBrier +0.000102 [+0.000026, +0.000174], copula slightly worse).

### Descriptive checks

- **Game-equal sensitivity** (average per-game mean Δ, each game weighted equally): NBA −0.000096 [−0.000138, −0.000056] (p 7e-06); NHL −0.000970 [−0.001365, −0.000592] (p 1e-06); NFL +0.000010 [−0.000056, +0.000074] (p 0.767). Same sign and magnitude as the pair-weighted results, so deep-rotation games do not drive the result.
- **Vs training-empirical constant cell frequencies** (descriptive): copula beats the constant-cell baseline in all three sports (NBA −0.008643 [−0.009767, −0.007512]; NHL −0.020047 [−0.025363, −0.014959]; NFL −0.007068 [−0.008971, −0.005122]), so the gain is not a constant-cell artifact.
- **Both-over event Brier** (descriptive, not a registered look): NBA −0.000063 [−0.000080, −0.000044] (CI below 0); NHL +0.000115 [−0.000088, +0.000320] (crosses 0); NFL −0.000033 [−0.000067, +0.0000004] (crosses 0).
- **Cell means, realized vs models (all test pairs):** NBA realized [0.2253, 0.2521, 0.2529, 0.2698] vs copula [0.2418, 0.2516, 0.2514, 0.2552] vs independence [0.2434, 0.2500, 0.2498, 0.2568]; NHL realized [0.2040, 0.2372, 0.2413, 0.3176] vs copula [0.2255, 0.2418, 0.2384, 0.2943] vs independence [0.2183, 0.2490, 0.2457, 0.2870]; NFL realized [0.2324, 0.2554, 0.2444, 0.2678] vs copula [0.2447, 0.2511, 0.2514, 0.2528] vs independence [0.2461, 0.2497, 0.2501, 0.2541]. In every sport the realized both-over cell is below the copula cell, and the realized both-under cell above it, because the marginals over-predict "over" (NBA mean p 0.4934 vs realized 0.4773; NHL 0.4673 vs 0.4411; NFL 0.4958 vs 0.4877). The copula moves cells only slightly (≤ 0.002 in NBA) — it does not fix marginal miscalibration.
- **All-sports pooled** (descriptive, cluster by sport+gid): n=472,709 pairs / 1,545 sport-games, ΔBrier −0.000205 [−0.000281, −0.000126], Δlog-loss −0.000381 [−0.000526, −0.000237]; Brier copula 0.737441 vs independence 0.737645.

### What this means

For two **different players in the same game, same market**, the product of closing no-vig marginals is close to jointly coherent in most cells and sports:
- **NHL teammates' points** (same team, `player_points`) are genuinely positively dependent (ρ ≈ +0.18), so multiplying the two marginal legs understates the both-hit probability; the copula gives a small but fold-stable joint Brier gain (−0.001825 on same-team pairs, −0.003113 on same-team points).
- **NBA teammates** are weakly negatively dependent (ρ ≈ −0.01 to −0.06), so the product slightly overstates both-over; gain tiny (−0.000187 on same-team pairs).
- **Opponent pairs** (all sports) and **all NFL pairs** show no detectable dependence beyond independence (CIs cross 0; NFL registered look null; only NFL same-team receptions shifts slightly the wrong way). Multiplying same-game opposite-team legs is approximately fine, and NFL same-game player pairs need no correlation adjustment.
- This is far smaller than round 541's **same-player cross-market** copula gains (NBA −0.0031, NHL −0.0040, NFL −0.0900).

## What was promoted

**Nothing.** No model, calibrator, blend, threshold or production file changed. No bets, orders, RFQs, spending, Firecrawl use, live-database writes or daemon changes. 0 promotions.

## What to do next

1. **Do not rescore this sample id.** `same_game_cross_player_copula_fs_wf_2023_2026` has 3 of 3 looks used and is closed for this specification.
2. **Do not cite this as a beat-ask edge.** It compares copula vs independence on bookmaker-close marginals; no Kalshi ask and no joint quote were involved.
3. **If a builder uses same-game legs:** the only material cross-player dependence found is NHL same-team points (ρ ≈ +0.18) and weak negative NBA same-team (ρ ≈ −0.03 to −0.06). A builder paper win-chance correction should use those frozen ρ values, not a blanket same-game haircut for opponent pairs or NFL.
4. **Next real test:** score the cross-player copula-implied joint against **actual Kalshi same-game / multi-leg combo asks** on a fresh prospectively frozen cohort (one canonical side per contract, pre-registered before settlement, exact ceil fee), once post-Dec-26 forward-tracker legs settle.
5. **Wait for post-Dec-26 settled data** for the queue-top real-ask shadow validation (`results.jsonl` still ends 26DEC25) and the new `alt_dist-v1` NFL alt-rung prospective score (lead from round 540).
6. CURRENT 9 and CURRENT 10 remain OPEN / WAITING; P1 stays locked BLOCKED.

Files: [PREREG.md](PREREG.md), [score_round542.py](score_round542.py), [result.json](result.json), [verify_round542.py](verify_round542.py), [verification.json](verification.json), [score.out](score.out), [verify.out](verify.out). Look-ledger rows: `same_game_cross_player_copula_fs_wf_2023_2026` (3 looks, round 542; 97/97 verification checks PASS).

VERDICT_SUMMARY: PARTIAL with 3 pre-registered full-season walk-forward bivariate Gaussian copula looks on same-game cross-player same-market prop pairs scored on 472,709 exposed historical bookmaker-close-proxy pair-rows across 3 sports (NBA 332,253 pairs/874 games, NHL 81,887/284, NFL 58,569/387; 0 real-Kalshi asks) and 0 promotions — 2 of 3 looks beat the independence product of closing marginals in joint Brier by a tiny amount driven entirely by same-team pairs: NBA ΔBrier −0.000084 [−0.000109, −0.000059] (Holm p 4.96e-11; Brier copula 0.740195 vs independence 0.740279; same-team −0.000187, opponent +0.000006), NHL −0.000854 [−0.001260, −0.000445] (Holm p 6.09e-05; 0.722004 vs 0.722857; same-team points ρ +0.17 to +0.19, same-team −0.001825, opponent +0.000038), NFL null +0.000022 [−0.000037, +0.000084] (Holm p 0.481), opponent pairs null in all sports (pooled same-team −0.000442 [−0.000615, −0.000280] vs pooled opponent +0.000006 [−0.000021, +0.000037]), game-equal sensitivity same sign (NBA −0.000096, NHL −0.000970, NFL +0.000010), 97/97 verification checks PASS, 0 real-Kalshi comparisons, 0 held-out OOS, 0 clock snapshots, 0 promotions (lead counterargument: independence of marginal bookmaker no-vig probabilities is a strawman baseline, not a joint/SGP quote; the effect is minuscule, pair-rows are pseudo-replicated within games, and both models leave the same marginal miscalibration unfixed, so this is a joint-dependence fact and not an edge over any executable price); confidence: high (in the arithmetic, counts, fold discipline, rho reproduction and verification), moderate (in the general claim across these three sports/seasons/bookmaker-close panel), low (in any tradable-edge claim, which this round did not test)
