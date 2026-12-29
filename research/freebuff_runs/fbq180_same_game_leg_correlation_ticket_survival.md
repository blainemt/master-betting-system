# FBQ-180: Same-game leg correlation and ticket survival for 25x-1000x tickets

**Study:** FBQ-180 | **Pillar:** correlations | **Verdict: NO EDGE**

## Hypothesis
Legs from the same game are correlated, so independence overstates (or misstates) ticket hit probability. A same-game correlation adjustment — an empirical pair-lift log-linear (copula-like) correction — predicts realized 25x-1000x parlay survival better than independence, and capping same-game legs improves realized survival per dollar. Preregistered before scoring any test season: per-leg win probability `fair`, executable price `ask` (proxy in historical seasons; real Kalshi ask only in the forward panel), K=12 legs initially and adaptively grown/shrunk to a posted multiple in `[40,200]` (final filter `[25,1000]`), concentration levels by distinct games `{high:2, med:6, low:12}`, weekly slates, lift shrinkage 250 pair-pseudo-observations toward lift=1, minimum 50 pairs per category, B=1200 clustered bootstrap. Variants `V0_indep` (frozen baseline), `V1_samegame` (primary challenger, same-game pairs only), `V2_allpairs` (control: all pairs incl. cross-game). Capping policy C1 rebuilds each high ticket with at most 3 legs per game.

## Data
- `fs_parlay_legs.parquet`: 949,971 legs; eligible rows (`ask`,`fair` in `[0.45,0.995]`, `hit` in `{0,1}`) = 894,045 (265,923 / 317,322 / 310,800 by 2023-24 / 2024-25 / 2025-26). Main-line YES/NO + alt-line rungs across NBA, NCAAB, NFL, NHL.
- `fair` is calibrated on eligible legs: ask-binned hit rates `[0.515,0.671,0.824,0.941]` vs mean fair `[0.514,0.667,0.824,0.956]`; `f_p_model` covers only 7% of historical rows and is unusable there.
- Historical prices are sportsbook/proxy (`translated_main_fair`, `consensus_main`, `book_contract`, `book_game_contract`) and can never earn EDGE. `fs_parlay_forward_legs.parquet` carries the only real Kalshi asks (`price_source=kalshi_ask`, 2026-10-28..2026-12-16, 59,814 rows).
- `corr_*` outputs reused as prior evidence (not as test-season inputs): `corr_pair_stats.csv`, `corr_oos_stats.csv`, `corr_rfq_concentration.csv`, `corr_rfq_results.json`. Prior finding: same-player ladder lifts are firm (YES/YES ~1.09, NO/NO ~1.05, YES/NO ~0.94), teammate/opponent same-game lifts ~1.0, and RFQ concentration (`conc_max_game`) is negatively associated with `fill_fair_a` (Spearman -0.393, p=3.0e-7) — consistent with a market haircut on concentrated tickets.
- Lift table re-fit on training seasons only (no test outcome, zero `gid` overlap). Example F1 (train 2023-24): NBA `same_player/yes_yes` 1.096 (n=7,959), `same_player/no_no` 1.057 (n=17,463), `same_player/yes_no` 0.938 (n=24,510), `same_game_diffplayer` 0.998–1.002, `cross_game` ~1.0. Categories with n<50 collapse to lift=1.
- Rows dated 2026-11-28/29 excluded from all fitting. No SQLite, no network, no live models, no betting/order/RFQ calls. All writes under `research/freebuff_runs/`.

## Folds (strict seasonal walk-forward, zero gid overlap)
| Fold | Train | Test | n train legs | n test legs | test games | test dates | train max | test min | gid overlap |
|---|---|---|---:|---:|---:|---:|---|---|---:|
| F1 | 2023-24 | 2024-25 | 265,923 | 317,322 | 6,491 | 200 | 2024-04-18 | 2024-09-05 | 0 |
| F2 | 2023-24 + 2024-25 | 2025-26 | 583,245 | 310,800 | 6,470 | 198 | 2025-04-17 | 2025-09-04 | 0 |
| F3 YTD | all historical | 2026-27 forward legs | 894,045 | 54,940 | 1,909 | 45 | 2026-04-16 | 2026-10-28 | 0 (zero refit) |
| Dec check | (zero refit) | 2026-12-01..16 real ask | — | 22,186 | 652 | 16 | — | 2026-12-01 | — |

Tickets per slice: F1/F2 high=1,320, med=1,320, low=888/835, high_cap=1,292/1,301; F3 YTD high=295, med=318, low=320, high_cap=318; Dec high/med/low=117/120/120. Median posted multiple ~45–57 (high), ~147 (med), ~505 (low).

## Results per season + pooled (OOS)
Paired differences are challenger minus baseline (negative = challenger better). CIs are 95% game-clustered (primary-game gid) and date-clustered bootstrap (B=1,200). `ratio` = realized hit rate / mean independence probability.

| Slice | level | n | hit | mean p_indep | ratio | pair_share | Brier base→V1 | dBrier [game CI; date CI] | dLogLoss [game CI; date CI] | ROI post-fee |
|---|---|---:|---:|---:|---:|---:|---|---|---|---:|
| 2024-25 | high | 1,320 | 0.0205 | 0.0134 | 1.52 | 0.504 | 0.01997→0.01996 | -0.0000117 [-0.000049,+0.000027]; [-0.000049,+0.000027] | -0.000558 [-0.00152,+0.00055]; [-0.00164,+0.00050] | +0.180 |
| 2024-25 | med | 1,320 | 0.0045 | 0.0050 | 0.92 | 0.117 | 0.00450→0.00450 | +0.0000001 [-0.000001,+0.000001]; [-0.000001,+0.000001] | -0.000052 [-0.00010,-0.00000]; [-0.00010,-0.00001] | -0.489 |
| 2024-25 | low | 888 | 0.0000 | 0.0024 | 0.00 | 0.025 | 0.00002→0.00002 | -0.0000001 [-0.000000,+0.000000]; [-0.000000,+0.000000] | -0.000020 [-0.00005,+0.00000]; [-0.00005,+0.00000] | -1.000 |
| 2025-26 | high | 1,320 | 0.0174 | 0.0137 | 1.27 | 0.502 | 0.01700→0.01698 | -0.0000207 [-0.000058,+0.000011]; [-0.000059,+0.000014] | -0.000477 [-0.00134,+0.00042]; [-0.00137,+0.00034] | -0.124 |
| 2025-26 | med | 1,320 | 0.0015 | 0.0050 | 0.30 | 0.116 | 0.00153→0.00152 | -0.0000058 [-0.000012,+0.000005]; [-0.000012,+0.000003] | -0.000806 [-0.00158,+0.00058]; [-0.00166,+0.00066] | -0.807 |
| 2025-26 | low | 835 | 0.0060 | 0.0027 | 2.18 | 0.024 | 0.00590→0.00590 | -0.0000003 [-0.000001,+0.000000]; [-0.000001,+0.000000] | -0.000044 [-0.00011,+0.00000]; [-0.00011,+0.00000] | +0.563 |
| pooled | med | 7,003 | 0.0090 | 0.0076 | 1.18 | 0.240 | 0.00881→0.00880 | -0.0000072 [-0.000017,+0.000003]; [-0.000017,+0.000003] | -0.000365 [-0.00067,+0.00004]; [-0.00069,+0.00004] | -0.333 |

No slice has both cluster CI upper bounds <0 on dBrier **and** dLogLoss. The control `V2_allpairs` is worse in the forward panel (F3 med dBrier +0.0184, game CI [+0.0059,+0.0360]) because cross-game lifts are estimated on very sparse samples and compound across many pairs — reinforcing that only same-game dependence is worth adjusting, and even that adjustment is not significant.

Frozen evaluator (canonical one-contract per $1-stake ticket rows): pooled V1 n=7,003, Brier 0.008804, log-loss 0.045731, ECE 0.001817, ROI post-fee -0.3331 (p(ROI<=0)=0.984); pooled V0 Brier 0.008811, log-loss 0.046095. Blind recomputation of the pooled headline returned **PROMOTE_OK** (6/6 claims matched, split CLEAN, SHA `aaa1a7f66a3e8d60...`).

## Capping same-game legs (policy C1)
| Fold | uncapped high survival | capped survival | ROI high | ROI capped | cap-minus-high survival [game CI; date CI] | pair_share coef (cluster-robust, game / date p) |
|---|---:|---:|---:|---:|---|---|
| 2024-25 | 0.0205 | 0.0039 | +0.180 | -0.565 | -0.0166 [-0.0254,-0.0088]; [-0.0251,-0.0082] | -0.0258 (p=0.95 / 0.95) |
| 2025-26 | 0.0174 | 0.0031 | -0.124 | -0.484 | -0.0143 [-0.0217,-0.0071]; [-0.0227,-0.0070] | -0.0505 (p=0.64 / 0.75) |
| 2026-27 YTD | 0.0305 | 0.0157 | +0.365 | -0.285 | -0.0149 [-0.0399,+0.0073]; [-0.0511,+0.0171] | -0.0396 (p=0.90 / 0.96) |

The raw cap comparison is confounded: rebuilt tickets have different leg mixes/multiples (capped median multiple far above uncapped). In the price-controlled regression `y ~ 1 + p_indep + pair_share + 1(max_game>3)`, the `pair_share` coefficient is negative (concentration lowers survival) but not significant in any fold (p=0.64–0.96), and `max_game>3` is likewise insignificant. Capping does **not** improve realized survival per dollar; if anything, concentrated tickets survive slightly *more* than independence predicts (high ratio 1.27–1.83). This is directionally consistent with the positive same-player pair lifts and contradicts the "cap improves survival" hypothesis.

## 2026-27 YTD / Dec 2026 forward check (real Kalshi asks, zero refit)
| Slice | n | hit | Brier base→V1 | dBrier [game CI; date CI] | ROI post-fee [game CI; date CI] | ROI p<=0 | n games |
|---|---:|---:|---|---|---|---:|---:|
| 2026-27 YTD high | 295 | 0.0305 | 0.02953→0.02956 | +0.0000259 [-0.000269,+0.000268]; [-0.000023,+0.000089] | +0.365 [-0.441,+1.291]; [-0.845,+1.935] | 0.371 | 46 |
| 2026-27 YTD med | 318 | 0.0252 | 0.02458→0.02650 | +0.0019184 [-0.000178,+0.005098]; [-0.000233,+0.004804] | +0.338 [-0.485,+1.402]; [-0.450,+1.344] | 0.266 | — |
| 2026-27 YTD low | 320 | 0.0187 | 0.01836→0.01854 | +0.0001769 [+0.000013,+0.000386]; [+0.000000,+0.000416] | -0.136 [-0.849,+0.650]; [-0.840,+0.656] | 0.666 | — |
| 2026-12 real ask high | 117 | 0.0427 | 0.04069→0.04070 | +0.0000050 [-0.000460,+0.000405]; [-0.000081,+0.000063] | +0.414 [-1.000,+2.045]; [-1.000,+2.375] | 0.366 | 18 |
| 2026-12 real ask med | 120 | 0.0333 | 0.03239→0.03135 | -0.0010413 [-0.004194,+0.000905]; [-0.002688,+0.000122] | +0.668 [-0.661,+2.428]; [-1.000,+2.122] | 0.245 | — |
| 2026-12 real ask low | 120 | 0.0250 | 0.02422→0.02459 | +0.0003686 [-0.000030,+0.000889]; [-0.000041,+0.000885] | +0.027 [-1.000,+1.312]; [-1.000,+1.184] | 0.514 | — |

The challenger is *not* better out-of-time (F3 med/low dBrier positive, cross-game control strongly worse), and every real-ask ROI interval includes 0 with n≤318. This is a secondary zero-refit sanity check, never the sole gate.

## Multiplicity
- 58 internal tests (dBrier/dLogLoss improvements per variant × fold × level, cap survival, price-controlled concentration, pooled). Best BH q=0.446 (Holm min 0.92); **no** test reaches q≤0.05.
- Frozen evaluator study log: 38 variants tried (all `discard`, 0 crashes), Bonferroni threshold 0.00132.
- Fee: exact Kalshi taker `ceil(7*a*(1-a))/100` per contract bought; ROI = `sum(y-a-fee)/sum(a+fee)` on flat-$1 tickets.

## Verdict
**NO EDGE.** The DEPLOYABLE FIX gate fails: the primary challenger does not improve both Brier and log-loss in every fold and pooled (F3 is worse), no slice has both game- and date-clustered 95% CI upper bounds <0 on the paired difference, and all BH q≥0.45. The EDGE gate also fails: although some real-ask forward slices have positive point ROI, every clustered CI includes 0, n≤318, and BH q>0.05. `blind_recompute` returned PROMOTE_OK, but that only verifies arithmetic, not significance.

### Why it worked / failed
Same-player same-stat-ladder pairs really are positively dependent (train lifts ~1.05–1.09, cross-game ~1.0), and concentrated tickets do survive more than independence predicts (ratio ~1.3–1.8). But the pairwise log-lift correction is tiny at ticket level (log-lift summed over pairs), so it moves Brier by only ~1e-5–1e-3 and is swamped by the binomial noise of ~1–4% hit rates. The forward panel reverses the sign (cross-game lifts estimated on sparse forward data compound upward), and price-controlled concentration effects are insignificant. The market's RFQ haircut on concentrated tickets already reflects this dependence, so there is no exploitable mispricing at executable prices.

### Next hypothesis
Replace the per-pair log-lift approximation with a single equicorrelated Gaussian copula fitted jointly to all same-game legs of a player/game on training seasons, and test whether it calibrates the **conditional** survival of already-hit legs in live in-game tickets (where dependence is much larger than at pregame). Pair it with a Kalshi quote-quality test: does the RFQ haircut on concentrated tickets exceed the copula-implied survival boost on real asks, net of fee?

### Limitations
- Ticket simulation is synthetic: weekly slates and adaptive multiples approximate, but do not reproduce, real RFQ leg selection or in-game timing.
- Only ~1–4% of tickets survive, so paired proper-score differences have large relative noise despite 7,003 pooled rows.
- Cross-game lift estimates (esp. NHL/NFL) are sparse (n<50 → lift=1), limiting `V2_allpairs` interpretability.
- Historical prices are proxies; only 2026-12 real asks are executable, with small n and wide CIs.
- Price-controlled regression suffers near-collinearity between `pair_share` and `max_game>3`, inflating standard errors.
- Why it missed: the same-game dependence that exists is small at pregame and already priced into RFQ haircuts; a tiny pair-lift correction cannot survive clustered bootstrap and BH correction.
- Next hypothesis: fit a joint same-game copula and test in-game conditional survival against the real Kalshi RFQ haircut net of fee.

## Five-line summary
1. FBQ-180 simulated 25x–1000x tickets from `fs_parlay_legs` across strict seasonal folds and fit same-game empirical pair lifts on training seasons only.
2. The same-game pair-lift challenger slightly improved pooled Brier/log-loss but was inconsistent by fold and worse out-of-time; no cluster CI upper bound was <0 and all BH q≥0.45.
3. Concentrated tickets survived ~1.3–1.8× independence, but after controlling for price the concentration effect was insignificant, so capping same-game legs did not improve survival per dollar.
4. Real-Kalshi-ask forward slices had positive point ROI in some bands but CIs including 0, n≤318, and BH q>0.05; `blind_recompute` returned PROMOTE_OK.
5. Verdict NO EDGE: the RFQ haircut already prices same-game dependence, leaving no exploitable executable mispricing.
