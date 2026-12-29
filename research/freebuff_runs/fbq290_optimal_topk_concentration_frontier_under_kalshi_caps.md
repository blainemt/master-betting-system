# FBQ-290 — Optimal Top-K Slate Concentration Frontier Under Kalshi Per-Market Caps

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).

## 1. Question and design
Test whether steeper Top-K slate concentration (`K in {1,2,3,5,8}`) and an adaptive rank-decay edge floor `e_min(r)=e0+c*(r-1)` improve OOS daily log-wealth over FBQ-265-style naive Top-5 under Kalshi per-market caps.

- **Folds:** chronological walk-forward F1=2024-25, F2=2025-26 (`gid` overlap=0; Nov 28-29 excluded). F3=Dec-2026 forward legs with real Kalshi asks, zero-refit descriptive sanity only.
- **Main panel:** 32,247 positive-edge legs after exact taker fee; date counts {'F1': 167, 'F2': 168}. NBA/NHL/NFL from `fbq014_oos_selected.parquet`; NCAAB from `fs_parlay_scored_ncaab.parquet` (`p_provided_model` fillna `p_prior`).
- **VETO30:** FBQ-259 dispersion thresholds applied with `std_p <= threshold`; missing `std_p`/NCAAB kept. Kept 30,711 legs (95.2% of positive-edge panel); NBA/NHL/NFL dispersion coverage 100%.
- **Fees:** taker `ceil(0.07*p*(1-p)*100)/100`; maker stress `ceil(0.0175*p*(1-p)*100)/100` (same taker-positive leg universe).
- **Policies:** fractional Kelly `lambda=0.25`, `W_max=0.10`, per-leg cap `min(C_max/B, lambda*f)`, sequential water-fill by rank; selected effective prefix ends when cumulative weight reaches `W_max`. Policies: TopK K=1,2,3,5,8 plus tuned rank-decay; base `FLOOR=0.005`, `MAX_RANK=8`. Baseline is paired Top-5 under the same config/rank key (for `rank_key=edge` this is FBQ-265 naive Top-5).
- **Rank keys:** descending net edge, or descending Sharpe score `edge/sqrt(max(p*(1-p),1e-9))`.
- **Grid:** 2 folds x 2 fees x 2 filters x 2 rank keys x 4 bankrolls ($100/$1k/$10k/$25k) x 3 caps ($50/$250/$1k) x 6 policies = **1152 cells**, with **192 naive Top-5 baselines**. F3: **144 cells** and 24 baselines.
- **Inference:** B=1,000 shared date multinomial resamples and cached within-day game multinomial resamples; policy own gids for absolute CIs, paired union gids for difference game bootstrap; BH+Holm over date, game, and combined families (absolute families: 1,152 hypotheses per cluster; difference families: 960 hypotheses per cluster).

## 2. Audit and replication
| Fold | NBA | NCAAB | NFL | NHL | Total | Dates |
|---|---|---|---|---|---|---|
| F1 | 5,231 | 11,350 | 980 | 677 | 18,238 | 167 |
| F2 | 1,436 | 11,636 | 441 | 496 | 14,009 | 168 |

VETO30 kept counts: F1|NBA 4,529/5,231; F1|NCAAB 11,350/11,350; F1|NFL 966/980; F1|NHL 677/677; F2|NBA 630/1,436; F2|NCAAB 11,636/11,636; F2|NFL 436/441; F2|NHL 487/496.

Equal-weight per-leg realized ROI by edge rank (taker, full, floor 0.5%; rank 1/2/3/4/5):
- F1: r1=-20.33% (n=167); r2=+3.85% (n=167); r3=-12.44% (n=167); r4=-16.69% (n=167); r5=-26.31% (n=165).
- F2: r1=-5.67% (n=168); r2=-6.72% (n=167); r3=+0.16% (n=164); r4=-9.73% (n=164); r5=-16.34% (n=162).

- **2023-24 prior-model proxy (F1 rank-decay tuning):** rows NBA 259,527, NHL 8,046, NFL 25,258; positive-edge taker NBA 82,139, NHL 2,406, NFL 9,594. NCAAB and 2023-24 VETO30 thresholds unavailable; F1 proxy tuning uses full filter.
- **F3 Dec-2026 real-ask panel:** 23,807 rows with `f_p_model` over 16 dates; rows {'NBA': 7146, 'NCAAB': 16294, 'NHL': 367}; positive-edge taker 6,399 ({'NBA': 200, 'NCAAB': 6199}); floor-eligible 5,956 ({'NBA': 132, 'NCAAB': 5824}). No 2026-27 VETO30 thresholds (odds_hist ends Oct-2026).

## 3. Tuning of adaptive rank-decay
- F1 (96 configs): top selected pairs e0=0.05, c=0.1 x72, e0=0.03, c=0.1 x12, e0=0.005, c=0.01 x6, e0=0.02, c=0.01 x6; mean tuning score 0.000942/day.
- F2 (96 configs): top selected pairs e0=0.03, c=0.0025 x26, e0=0.005, c=0.02 x24, e0=0.05, c=0.1 x24, e0=0.03, c=0.1 x16, e0=0.03, c=0.005 x4, e0=0.01, c=0.005 x2; mean tuning score -0.010461/day.
- F1 tuning uses the 2023-24 prior-model proxy (full filter only), and F2 tuning uses the F1 actual panel with matching filter; F3 carries F2 (`taker/full`) pairs forward zero-refit. The F1 proxy repeatedly selects the extreme grid corner `e0=0.05, c=0.1` (72/96 configs), collapsing rank-decay toward sparse high-floor Top-1 bets rather than a smooth interior decay.

## 4. Main F1/F2 results
- **All 1152 main cells have negative mean daily log-wealth** (range -0.022518 to -0.000045; positive cells=0). Absolute BH+Holm significant positive cells: 0 (date and game); min absolute raw p date=0.5824, game=0.6214.

Headline cell: $25k bankroll, $250 cap, taker fee, full filter, edge rank.
| Fold | Policy | Mean daily log | Naive-5 | Diff | Diff CI 95% date | Diff CI 95% game | BH q date | BH q game | e0,c |
|---|---|---|---|---|---|---|---|---|---|
| F1 | topk_1 | -0.00208 | -0.00734 | 0.00525 | [0.00203, 0.00851] | [0.00283, 0.00814] | 0.0526 | 0.0081 | — |
| F1 | topk_2 | -0.00177 | -0.00734 | 0.00557 | [0.00293, 0.00826] | [0.00345, 0.00801] | 0.0400 | 0.0081 | — |
| F1 | topk_3 | -0.00311 | -0.00734 | 0.00423 | [0.00204, 0.00639] | [0.00256, 0.00621] | 0.0400 | 0.0081 | — |
| F1 | topk_5 | -0.00734 | -0.00734 | 0.00000 | [0.00000, 0.00000] | [0.00000, 0.00000] | 1.0000 | 1.0000 | — |
| F1 | topk_8 | -0.01017 | -0.00734 | -0.00284 | [-0.00546, -0.00020] | [-0.00536, -0.00042] | 1.0000 | 1.0000 | — |
| F1 | rank_decay | -0.00921 | -0.00734 | -0.00187 | [-0.00429, 0.00046] | [-0.00410, 0.00037] | 1.0000 | 1.0000 | 0.02, 0.01 |
| F2 | topk_1 | -0.00061 | -0.00435 | 0.00374 | [0.00072, 0.00685] | [0.00146, 0.00647] | 0.0989 | 0.0081 | — |
| F2 | topk_2 | -0.00139 | -0.00435 | 0.00296 | [0.00000, 0.00553] | [0.00099, 0.00511] | 0.1458 | 0.0081 | — |
| F2 | topk_3 | -0.00150 | -0.00435 | 0.00285 | [0.00085, 0.00482] | [0.00127, 0.00446] | 0.0585 | 0.0081 | — |
| F2 | topk_5 | -0.00435 | -0.00435 | 0.00000 | [0.00000, 0.00000] | [0.00000, 0.00000] | 1.0000 | 1.0000 | — |
| F2 | topk_8 | -0.00721 | -0.00435 | -0.00286 | [-0.00533, -0.00044] | [-0.00518, -0.00076] | 1.0000 | 1.0000 | — |
| F2 | rank_decay | -0.00141 | -0.00435 | 0.00294 | [0.00035, 0.00561] | [0.00096, 0.00512] | 0.1191 | 0.0132 | 0.03, 0.1 |

Same headline cell with Sharpe rank key (`edge/sqrt(p(1-p))`).
| Fold | Policy | Mean daily log | Naive-5 | Diff | Diff CI 95% date | Diff CI 95% game | BH q date | BH q game | e0,c |
|---|---|---|---|---|---|---|---|---|---|
| F1 | topk_1 | -0.00147 | -0.00692 | 0.00545 | [0.00206, 0.00900] | [0.00318, 0.00819] | 0.0480 | 0.0081 | — |
| F1 | topk_2 | -0.00164 | -0.00692 | 0.00528 | [0.00260, 0.00818] | [0.00329, 0.00754] | 0.0400 | 0.0081 | — |
| F1 | topk_3 | -0.00353 | -0.00692 | 0.00339 | [0.00107, 0.00575] | [0.00186, 0.00520] | 0.0480 | 0.0081 | — |
| F1 | topk_5 | -0.00692 | -0.00692 | 0.00000 | [0.00000, 0.00000] | [0.00000, 0.00000] | 1.0000 | 1.0000 | — |
| F1 | topk_8 | -0.01062 | -0.00692 | -0.00370 | [-0.00637, -0.00089] | [-0.00629, -0.00126] | 1.0000 | 1.0000 | — |
| F1 | rank_decay | -0.00229 | -0.00692 | 0.00463 | [0.00183, 0.00767] | [0.00251, 0.00693] | 0.0480 | 0.0081 | 0.05, 0.1 |
| F2 | topk_1 | -0.00055 | -0.00470 | 0.00415 | [0.00141, 0.00724] | [0.00219, 0.00660] | 0.0526 | 0.0081 | — |
| F2 | topk_2 | -0.00081 | -0.00470 | 0.00389 | [0.00135, 0.00655] | [0.00212, 0.00590] | 0.0526 | 0.0081 | — |
| F2 | topk_3 | -0.00227 | -0.00470 | 0.00243 | [0.00056, 0.00428] | [0.00093, 0.00404] | 0.0692 | 0.0132 | — |
| F2 | topk_5 | -0.00470 | -0.00470 | 0.00000 | [0.00000, 0.00000] | [0.00000, 0.00000] | 1.0000 | 1.0000 | — |
| F2 | topk_8 | -0.00764 | -0.00470 | -0.00294 | [-0.00513, -0.00080] | [-0.00524, -0.00088] | 1.0000 | 1.0000 | — |
| F2 | rank_decay | -0.00136 | -0.00470 | 0.00334 | [0.00074, 0.00592] | [0.00146, 0.00551] | 0.0585 | 0.0132 | 0.03, 0.1 |

Concentration relative improvement is real in the paired comparison but not deployable: tighter K=1/K=2/K=3 beats naive Top-5 in 162/480 config pairs in both folds, and 59/480 pass both-fold date+game 95% CI > 0 (all 59 also have game-cluster BH q<=0.05 in both folds). None passes date-cluster BH q<=0.05 in both folds; none passes Holm. At the headline $25k/$250 cell, F1 Top-2 beats Top-5 by +0.00557/day (date CI [0.00293, 0.00826], game CI [0.00345, 0.00801], BH q date 0.0400 / game 0.0081), but F2 Top-2 is +0.00296/day (date CI [0.00000, 0.00553], BH q date 0.1458); F2 Top-3 is +0.00285/day (date CI [0.00085, 0.00482], BH q date 0.0585). Sharpest paired example by minimum-fold diff: taker/full/sharpe/$10k/$250 Top-1, F1 diff +0.00926/day (date CI [0.00251, 0.01636], BH q date 0.0526, game 0.0132), F2 +0.00640/day (date CI [0.00101, 0.01223], BH q date 0.1002, game 0.0172).

Best absolute cell by fold: F1 maker/veto30/sharpe/Top-1 $25k/$50 mean -0.000206/day (date CI [-0.00050, 0.00008], game CI [-0.00021, -0.00021], weighted ROI -0.1021); F2 maker/full/sharpe/Top-2 $25k/$50 mean -0.000045/day (date CI [-0.00046, 0.00043], game CI [-0.00029, 0.00019], weighted ROI -0.0103). Top-8/rank-decay often trail Top-5; in F1 Top-3 beat Top-5 in 94/96 configs but still lost money.

## 5. F3 Dec-2026 zero-refit descriptive check
- 144 F3 cells; mean of cell means -0.00479/day; 76/144 have positive mean daily log (edge rank 4/72; sharpe rank 72/72).
- Best F3 cell: sharpe/Top-3 $25k/$1k mean 0.00890/day (date CI [-0.02958, 0.04483], game CI [-0.00457, 0.02096]), weighted ROI +12.04%, 48 legs over 16 active days. Top-3/5/8 tie at this cap because 3 legs of cap 0.04 exhaust `W_max=0.10`.
- F3 inference: absolute BH q<=0.05 date=0/144, game=51/144 (date CIs all straddle zero; min date BH q=0.754); difference vs Top-5 BH q<=0.05 date=0, game=0 (min diff date p=0.281). F3 is dominated by NCAAB and is zero-refit/small-sample, not certified.

## 6. Multiplicity and gates
- Main grid absolute families: date BH q<=0.05=0, Holm=0; game BH q<=0.05=0, Holm=0; min absolute p date=0.5824, game=0.6214.
- Main grid policy-minus-Top-5 families (960 tests/cluster): raw p min date=0.0010, game=0.0010; BH q<=0.05 date=40, game=236; Holm q<=0.05 date=0, game=0; min BH q date=0.0400, game=0.0081.
- Gate counts: EDGE date+game CI pass=0, EDGE full gate=0, DEPLOYABLE_FIX CI-only pairs=59, DEPLOYABLE_FIX BH gate=0, Holm gate=0.
- **Verdict: NO EDGE** — EDGE=False, DEPLOYABLE_FIX=False. The relative Top-K improvement is not certified after date-cluster multiplicity, and no policy/cell achieves positive absolute OOS mean daily log-wealth in both folds.

## 7. Interpretation and limits
- The frontier results reject the deployable hypothesis under this panel/fee/cap regime: reducing Top-K breadth from 5 to 1-3 avoids the negative realized rank-4/5 legs (rank ROI ranks 4-5 are negative in both folds) and often improves daily log-wealth versus naive Top-5, especially at larger bankroll/smaller caps where caps bind; however all absolute mean daily log-wealth remains negative, and the F1/F2 date-clustered evidence is not jointly significant after BH/Holm. F1 and F2 rank ROI are inconsistent (F1 rank2 +3.85%, F2 rank3 +0.16%; ranks 4-5 negative in both), so concentration is a relative loss-mitigation effect, not an absolute edge.
- Adaptive rank-decay does not dominate fixed Top-K. On the F1 2023-24 prior-model proxy it collapses to `e0=0.05,c=0.1` (sparse Top-1-like high-floor trades); on F2 tuned from F1 it selects heterogeneous pairs and remains negative in absolute terms. F3 sharpe-ranked cells are positive in all 72 descriptive cells but have wide date CIs and no BH-significant date/diff result.
- Limits: NBA/NHL/NFL F1/F2 prices are best-available retail book prices (Kalshi ask unavailable in those files); NCAAB uses `p_provided_model` fillna `p_prior`; F1 rank-decay tuning proxy lacks NCAAB and 2023-24 VETO30 thresholds; F3 is 16 dates, NCAAB-heavy, no VETO30, with zero-refit F2 parameters; game-cluster absolute CIs degenerate for single-gid days (Top-1) and the date cluster is the binding uncertainty; allocation is myopic per day with fixed fractional Kelly lambda=0.25 and W_max=0.10; maker stress reuses the taker-positive panel. No bets/APIs/secrets, no DB writes, no prediction dumps, no git commit/push.

**Artifacts:** `fbq290_optimal_topk_concentration_frontier_under_kalshi_caps.py`, `.json`, `.md`; read-only `odds_hist.db` `prop_lines` (mode=ro) only; new files under `research/freebuff_runs/`.
