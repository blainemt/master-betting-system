# Round 543 report — same-game cross-player cross-market bivariate Gaussian copula on multi-season NBA/NHL/NFL prop pairs

**Date:** 2026-12-26 PT
**Work item:** Queue order / HARD RULE 2026-12-26 PT option (1). With CURRENT 9 and CURRENT 10 OPEN / WAITING (no unioned historical-tier ledger; no new eligible live-clock capture), P1–P6 BLOCKED/DONE (P1 locked, not picked), the Nov 29 holdout at 0 qualifying held-out OOS, round 450 CBB sealed, and no newly settled real-ask slice on disk (settled real-Kalshi files end 26DEC25; Dec 24 scored by round 540; Dec 25 by rounds 532/534/539; Dec 26 games in progress at 3:34 PM PT), this round ran the **same-game cross-player cross-market bivariate Gaussian copula decomposition** — the last untested quadrant of the same-game 2×2 (same/different player × same/different market) after round 541 (same-player cross-market) and round 542 (cross-player same-market).

**Pre-registration:** [PREREG.md](PREREG.md). **Status:** PARTIAL — 1 of 3 pre-registered looks (NBA) shows the copula beating the independence product of the closing marginals OOS in joint Brier by a tiny amount driven entirely by same-team pairs; the NHL and NFL looks are null; 0 promotions. **Exposed historical bookmaker-close proxy pair-rows only: 0 real-Kalshi comparisons, 0 held-out OOS, 0 promotions.**

## Strongest counterargument to this round's result (lead)

The result is **tiny and structurally biased toward a positive finding**. The independence baseline is a **strawman**: it is the algebraic product of two marginal bookmaker no-vig probabilities, **not** a real same-game-parlay (SGP), bookmaker joint, or Kalshi combo quote. Whenever any real pairwise dependence exists, a copula anchored at the *same* marginals mechanically beats independence — that is the definition of the model, not evidence of market mispricing. The NBA effect is minuscule: ΔBrier −0.000032 (Brier 0.739925 vs 0.739957, a 0.004% relative change); fitted NBA same-team ρ magnitudes are only 0.01–0.06. Three further limits:
1. **Pseudo-replication:** pair-rows are not independent. Each player-market entry appears in many pairs inside one game, so the headline `n = 992,483` is not 992k independent observations; effective units are about the game counts (873 / 284 / 387). The game-cluster bootstrap accounts for this, but the p-value is small because there are many games, not because the effect is large.
2. **Marginals are miscalibrated in both models:** on NBA test pairs mean realized both-over is 0.2268 vs implied 0.2427 (copula) / 0.2430 (independence); realized both-under 0.2724 vs 0.2568 / 0.2571. Most of the cell-level gap is **not** dependence — the marginals over-predict "over" — and the copula cannot fix that (it moves only the diagonal by a fraction of a percent). NHL realized both-over 0.2045 vs 0.2243 / 0.2234; NFL 0.2293 vs 0.2446 / 0.2456.
3. **No executable price:** no Kalshi ask or joint quote was tested. This does not show an edge over any price, and the historical seasons are already settled and exposed.

## Queue and data checks

- `research/forward_tracker/results.jsonl` (mtime 2026-12-26 02:05 PT) ends at `26DEC25`; **0** `26DEC26` tickers. `research/strategy_lab/chalk_capture/data/settled.jsonl` max date code is 26DEC25 (32 `26DEC24` + 1,353 `26DEC25` tickers); **0** `26DEC26`. At 3:34 PM PT on Dec 26 the Dec 26 games are in progress and not final. **No fresh settled real-ask slice is scoreable this round.**
- CURRENT 9 / CURRENT 10 remain **OPEN / WAITING**. P1 stays locked BLOCKED and was not picked. November 29 holdout: 0 qualifying held-out OOS. Round 450 CBB stays sealed.
- Sample id **`cross_player_cross_market_copula_fs_wf_2023_2026`**: ledger capacity checked before outcomes (existing 0 / planned 3 / remaining 3); 3 rows registered in `LOOK_LEDGER.jsonl` (round 543).
- This sample is **different** from round 541's closed `cross_market_copula_joint_fs_wf_2023_2026` (same player, two different markets) and round 542's closed `same_game_cross_player_copula_fs_wf_2023_2026` (two different players, same market). Here the pair is **two different players and two different markets**.

## What was tried

Per [PREREG.md](PREREG.md), all numbers verified by [verify_round543.py](verify_round543.py): **113/113 checks PASS** ([verification.json](verification.json), independent 42-node-group re-fit max ρ diff printed in `verify.out`, independent 48-node quadrature, scipy cross-check ≤ 1e-6).

**Pairs** (unordered same-game row pairs with distinct player **and** distinct market; orientation A = alphabetically earlier market; `relationship` = same-team or opponent):

| Sport | Market rows | Total pairs | Test pairs | Test games | Market pairs |
|---|---:|---:|---:|---:|---|
| NBA | 73,943 rows, 1,297 games, 4 markets | 1,504,930 | 992,483 | 873 | assists×points 258,238; assists×rebounds 256,377; assists×threes 231,117; points×rebounds 271,584; points×threes 244,769; rebounds×threes 242,845 |
| NHL | 12,866 modal rows, 389 games, 2 markets | 102,489 | 79,321 | 284 | points×SOG 102,489 |
| NFL | 16,396 modal rows, 561 games, 3 markets | 146,591 | 105,936 | 387 | rec_yds×receptions 73,025; rec_yds×rush_yds 37,772; receptions×rush_yds 35,794 |

Chronological folds: NBA train 2023-24→test 2024-25, +24-25→test 2025-26; NHL 3 folds to test 2024-25/2025-26/2026-27; NFL train 2023→test 2024, +2024→test 2025. Train/test games disjoint in every fold/group.

**Models (same marginals):** baseline = independence product of the two closing main-line probabilities; challenger = bivariate Gaussian copula (bivariate probit) `P11 = Φ₂(Φ⁻¹(p_a), Φ⁻¹(p_b); ρ)`, with `ρ` fitted by **training-only** composite (pairwise) MLE on the 2×2 over/under cells within each sport × fold × relationship × market-pair group (42 groups: NBA 24, NHL 6, NFL 12). **Scores:** proper joint scoring on the 4-cell vector — joint Brier `Σ_c (P_c − Y_c)²` and joint log-loss of the realized cell. Δ = copula − independence; negative = copula better. Game-cluster bootstrap (2,000 draws, seed 20265431), Holm across the 3 looks. All inputs read-only; no real Kalshi ask used.

## Results

### Registered looks (joint Brier Δ = copula − independence; exposed bookmaker-close proxy)

| Look | n pairs / games | ΔBrier | 95% CI | raw p | Holm p | Brier cop vs indep | Δlog-loss (descr.) |
|---|---:|---:|---|---:|---:|---|---:|
| `nba_cross_player_cross_market_joint_brier_copula_minus_indep` | 992,483 / 873 | **−0.000032** | [−0.000044, −0.000019] | 8.20e-07 | **2.46e-06** | 0.739925 vs 0.739957 | −0.000069 [−0.000093, −0.000042] |
| `nhl_cross_player_cross_market_joint_brier_copula_minus_indep` | 79,321 / 284 | +0.000029 | [−0.000006, +0.000068] | 0.118 | **0.237** | 0.729789 vs 0.729760 | +0.000077 [+0.000008, +0.000152] |
| `nfl_cross_player_cross_market_joint_brier_copula_minus_indep` | 105,936 / 387 | +0.000008 | [−0.000030, +0.000045] | 0.665 | **0.665** | 0.743426 vs 0.743417 | +0.000018 [−0.000062, +0.000094] |

Pre-registered paper-only shape criterion (CI strictly below 0, Holm p ≤ 0.05, same sign in every fold, descriptive log-loss same sign):
- **NBA — meets** (both folds negative: −0.0000207 CI [−0.0000388, −0.0000021] n=519,066/438 games and −0.0000447 CI [−0.0000611, −0.0000280] n=473,417/435 games; log-loss negative with CI below 0).
- **NHL — does not** (CI crosses 0; fold signs +0.000044 / −0.000015 / +0.000047; descriptive log-loss significantly positive = copula slightly worse; Holm 0.237).
- **NFL — does not** (null; fold 1 +0.0000045, fold 2 +0.0000118; log-loss CI crosses 0; Holm 0.665).
- **No promotion.** Meets the shape criterion as a tiny paper-only dependence fact, not an edge.

### Where the gain comes from — relationship split (descriptive, game-cluster bootstrap)

| Sport | Relationship | n pairs / games | ΔBrier | 95% CI | p | Δlog-loss | Hit joint |
|---|---|---:|---:|---|---:|---:|---:|
| NBA | same-team | 466,230 / 873 | **−0.000068** | [−0.000092, −0.000044] | 8.0e-08 | −0.000140 [−0.000189, −0.000091] | 0.2273 |
| NBA | opponent | 526,253 / 870 | −0.000001 | [−0.000010, +0.000008] | 0.864 | −0.000006 [−0.000024, +0.000012] | 0.2264 |
| NHL | same-team | 37,922 / 284 | +0.000056 | [−0.000010, +0.000121] | 0.087 | +0.000130 [+0.000010, +0.000252] | 0.2053 |
| NHL | opponent | 41,399 / 284 | +0.000005 | [−0.000032, +0.000044] | 0.816 | +0.000029 [−0.000048, +0.000114] | 0.2037 |
| NFL | same-team | 49,936 / 387 | +0.000021 | [−0.000051, +0.000087] | 0.550 | +0.000029 [−0.000113, +0.000165] | 0.2276 |
| NFL | opponent | 56,000 / 384 | −0.000003 | [−0.000041, +0.000034] | 0.890 | +0.000008 [−0.000071, +0.000084] | 0.2307 |

**The registered NBA gain is entirely same-team pairs.** Opponent pairs are indistinguishable from independence in all three sports (all CIs cross 0). Pooled over all sports: same-team n=554,088 ΔBrier −0.000051 [−0.000074, −0.000029] (p 1.0e-05); opponent n=623,652 ΔBrier −0.0000006 [−0.0000096, +0.0000080] (p 0.891).

### NBA market-pair split (descriptive, pooled folds)

| Relation × market pair | n | ΔBrier | 95% CI | p | Δlog-loss |
|---|---:|---:|---|---:|---:|
| same-team points×threes | 76,322 | **−0.000190** | [−0.000262, −0.000109] | 1.1e-06 | −0.000389 |
| same-team assists×threes | 71,387 | **−0.000140** | [−0.000250, −0.000033] | 0.012 | −0.000265 |
| same-team assists×points | 80,031 | −0.000063 | [−0.000129, −0.000001] | 0.048 | −0.000130 |
| same-team assists×rebounds | 78,904 | −0.000027 | [−0.000051, −0.000001] | 0.037 | −0.000068 |
| same-team points×rebounds | 84,393 | −0.000003 | [−0.000028, +0.000023] | 0.810 | −0.000011 |
| same-team rebounds×threes | 75,193 | +0.000005 | [−0.000014, +0.000024] | 0.606 | +0.000001 |
| opponent points×rebounds | 95,216 | −0.000021 | [−0.000040, −0.0000005] | 0.039 | −0.000046 |
| all other 5 opponent market pairs | 419,428 | CIs all cross 0 | — | ≥ 0.32 | mixed |

Six NBA same-team market pairs are individually small; three have CIs below 0 and three do not. The single opponent pair with CI below 0 (points×rebounds, −0.000021) is a descriptive exception, not a registered look.

### Fitted training-only latent dependence ρ (stability across folds)

| Sport | Relationship / market pair | Fold 1 | Fold 2 | Fold 3 |
|---|---|---:|---:|---:|
| NBA | same-team assists×points | +0.0404 | +0.0323 | — |
| NBA | same-team assists×threes | +0.0609 | +0.0482 | — |
| NBA | same-team points×threes | −0.0368 | −0.0407 | — |
| NBA | same-team assists×rebounds | −0.0103 | −0.0155 | — |
| NBA | same-team points×rebounds | −0.0146 | −0.0140 | — |
| NBA | same-team rebounds×threes | −0.0113 | −0.0079 | — |
| NBA | opponent pairs (6 market pairs) | −0.020 to +0.0094 | −0.014 to +0.0042 | — |
| NHL | same-team points×SOG | −0.0119 | +0.0040 | +0.0176 |
| NHL | opponent points×SOG | +0.0155 | +0.0059 | +0.0001 |
| NFL | same-team receptions×rush yds | −0.0380 | −0.0252 | — |
| NFL | same-team rec yds×receptions | −0.0138 | −0.0222 | — |
| NFL | same-team rec yds×rush yds | +0.0038 | −0.0160 | — |
| NFL | opponent pairs (3 market pairs) | −0.010 to +0.0193 | −0.010 to +0.003 | — |

Dependence is weak: all |ρ| ≤ 0.06. In NBA same-team pairs the signs are stable across folds (assists×points and assists×threes positive; points×threes negative); NHL and NFL ρ are near zero and fold signs mostly flip. No strong cross-player cross-market dependence exists in these closing-line panels.

### Descriptive checks

- **Game-equal sensitivity** (average per-game mean Δ, each game weighted equally): NBA −0.000029 [−0.000048, −0.000007] (p 0.0047); NHL +0.000022 [−0.000014, +0.000063] (p 0.262); NFL +0.000008 [−0.000032, +0.000047] (p 0.696). Same sign and magnitude as the pair-weighted results, so deep-rotation games do not drive the result.
- **Vs training-empirical constant cell frequencies** (descriptive): copula beats the constant-cell baseline in all three sports (NBA −0.008884 [−0.009934, −0.007742]; NHL −0.015026 [−0.018835, −0.011018]; NFL −0.006653 [−0.008572, −0.004823]), so the gain is not a constant-cell artifact.
- **Both-over event Brier** (descriptive, not a registered look): NBA −0.000014 [−0.000025, −0.000004] (CI below 0); NHL +0.000040 [+0.000019, +0.000062] (CI above 0, copula worse); NFL −0.000042 [−0.000069, −0.000015] (CI below 0) — note the NFL both-over cell improves while the full NFL 4-cell look is null.
- **Cell means, realized vs models (all test pairs):** NBA realized [0.2268, 0.2562, 0.2446, 0.2724] vs copula [0.2427, 0.2539, 0.2466, 0.2568] vs independence [0.2430, 0.2536, 0.2463, 0.2571]; NHL realized [0.2045, 0.2215, 0.2757, 0.2983] vs copula [0.2243, 0.2237, 0.2737, 0.2782] vs independence [0.2234, 0.2246, 0.2746, 0.2773]; NFL realized [0.2293, 0.2593, 0.2420, 0.2694] vs copula [0.2446, 0.2539, 0.2482, 0.2533] vs independence [0.2456, 0.2529, 0.2471, 0.2544]. In every sport the realized both-over cell is below both models and the realized both-under cell above it, because the marginals over-predict "over". The copula moves cells only slightly (≤ 0.001 on mean cells) — it does not fix marginal miscalibration.
- **All-sports pooled** (descriptive, cluster by sport+gid): n=1,177,740 pairs / 1,544 sport-games, ΔBrier −0.000024 [−0.000036, −0.000013], Δlog-loss −0.000051 [−0.000074, −0.000028]; Brier copula 0.739557 vs independence 0.739582.

### What this means

For **two different players in two different markets** in the same game, the product of closing no-vig marginals is close to jointly coherent in all three sports:
- **NBA same-team pairs** carry the only stable (if tiny) signal: weak positive dependence for assists×points (+0.03 to +0.04) and assists×threes (+0.05 to +0.06), weak negative dependence for points×threes (−0.04), so the copula gives a small but fold-stable joint Brier gain on same-team pairs (−0.000068); overall NBA look −0.000032.
- **Opponent pairs** (all sports) and **all NHL and NFL pairs** show no detectable dependence beyond independence (CIs cross 0; NHL is slightly worse on log-loss).
- This is far smaller than round 541's **same-player cross-market** copula gains (NBA −0.0031, NHL −0.0040, NFL −0.0900) and comparable to or smaller than round 542's **cross-player same-market** gains (NBA −0.000084, NHL −0.000854, NFL null). The 2×2 is now complete: dependence is material only when the **same player** appears in both legs (especially NFL receptions × receiving yards); across different players it is weak and limited to same-team NBA pairs.

## What was promoted

**Nothing.** No model, calibrator, blend, threshold or production file changed. No bets, orders, RFQs, spending, Firecrawl use, live-database writes or daemon changes. 0 promotions.

## What to do next

1. **Do not rescore this sample id.** `cross_player_cross_market_copula_fs_wf_2023_2026` has 3 of 3 looks used and is closed for this specification.
2. **Do not cite this as a beat-ask edge.** It compares copula vs independence on bookmaker-close marginals; no Kalshi ask and no joint quote were involved.
3. **If a builder uses cross-player legs in a parlay:** the only cross-player cross-market dependence found is weak NBA same-team (|ρ| ≤ 0.06: assists-to-score positive, points-threes negative). A builder paper win-chance correction should use the frozen ρ table from this round, not a blanket same-game haircut for opponent pairs, NHL, or NFL.
4. **Next real test:** score the copula-implied joint against **actual Kalshi same-game / multi-leg combo asks** on a fresh prospectively frozen cohort (one canonical side per contract, pre-registered before settlement, exact ceil fee), once post-Dec-26 forward-tracker legs settle.
5. **Wait for post-Dec-26 settled data** for the queue-top real-ask shadow validation (`results.jsonl` still ends 26DEC25) and the new `alt_dist-v1` NFL alt-rung prospective score (lead from round 540).
6. CURRENT 9 and CURRENT 10 remain OPEN / WAITING; P1 stays locked BLOCKED.

Files: [PREREG.md](PREREG.md), [score_round543.py](score_round543.py), [result.json](result.json), [verify_round543.py](verify_round543.py), [verification.json](verification.json), [score.out](score.out), [verify.out](verify.out). Look-ledger rows: `cross_player_cross_market_copula_fs_wf_2023_2026` (3 looks, round 543; 113/113 verification checks PASS).

VERDICT_SUMMARY: PARTIAL with 3 pre-registered full-season walk-forward bivariate Gaussian copula looks on same-game cross-player cross-market prop pairs scored on 1,177,740 exposed historical bookmaker-close-proxy pair-rows across 3 sports (NBA 992,483 pairs/873 games, NHL 79,321/284, NFL 105,936/387; 0 real-Kalshi asks) and 0 promotions — 1 of 3 looks (NBA) meets the pre-registered shape criterion by a tiny amount driven entirely by same-team pairs: NBA ΔBrier −0.000032 [−0.000044, −0.000019] (Holm p 2.46e-06; Brier copula 0.739925 vs independence 0.739957; same-team −0.000068, opponent −0.000001), NHL null +0.000029 [−0.000006, +0.000068] (Holm p 0.237; log-loss slightly worse), NFL null +0.000008 [−0.000030, +0.000045] (Holm p 0.665), pooled same-team −0.000051 [−0.000074, −0.000029] vs pooled opponent −0.0000006 [−0.000010, +0.000008], fitted |ρ| ≤ 0.06 everywhere, game-equal sensitivity same sign (NBA −0.000029), 113/113 verification checks PASS, 0 real-Kalshi comparisons, 0 held-out OOS, 0 clock snapshots, 0 promotions (lead counterargument: independence of marginal bookmaker no-vig probabilities is a strawman baseline, not a joint/SGP quote; the effect is minuscule, pair-rows are pseudo-replicated within games, and both models leave the same marginal miscalibration unfixed, so this is a joint-dependence fact and not an edge over any executable price); confidence: high (in the arithmetic, counts, fold discipline, rho reproduction and verification), moderate (in the general claim across these three sports/seasons/bookmaker-close panel), low (in any tradable-edge claim, which this round did not test)
