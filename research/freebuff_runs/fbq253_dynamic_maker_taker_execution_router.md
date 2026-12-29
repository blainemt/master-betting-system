# FBQ-253 — Ask-Gap & Toxicity-Aware Dynamic Execution Router

**Verdict: NO EDGE**  
**Generated:** 2026-12-23T08:10:58.798282+00:00  
**Seeds:** 20261222; bootstrap B=1000; date- and gid-clustered 95% percentile CIs.

## Hypothesis
Pure taker (killed by wide ask gaps) and pure maker (killed by adverse selection) are both suboptimal static policies. A dynamic execution router choosing `argmax_a EV(a)` over `{TAKER, MAKER_1C_IMPROVE, MAKER_AT_BID, ABSTAIN}` with abstention floor `EV_min >= 0` should dominate both static policies OOS.

## Data & fixed split
- Read-only `data/odds_hist.db` (`URI mode=ro`): 678,533 prop_lines rows; 18,047 paired early/mid→late transitions (36,094 offset-expanded training rows).
- Conformal/epistemic-gated universe from `fs_parlay_legs.parquet` (FBQ-217 prior-fit CatBoost + isotonic + one-sided 90% conformal gate, universe = `p_low > ask`). p_cal = p_low (conservative).
- Models fitted strictly on training seasons: (a) logistic `P_fill(offset, spread, p_band, sport)`; (b) ridge `E[AS | dispersion, sharp_soft_gap, p_band, sport]` per offset on filled transitions.
- Features at leg level from odds_hist cross-book snapshots: dispersion = cross-book no-vig std (c), spread = cross-book no-vig range (c), sharp_soft_gap = sharp(betonlineag,bovada) − retail(draftkings,fanduel,betmgm) no-vig (c).
- Data limitation: paired odds_hist snapshots start Jan-2025, so F1 training (2023-24) has 0 transition rows and uses a fixed cold-start prior (P_fill 0.20/0.10, AS 1c/2c+1.5c, no test leakage); F2 trains on 2024-25 pairs (4,628 offset rows).
- Fees: taker `ceil(0.07*p*(1-p)*100)/100`; maker stress `ceil(0.0175*p*(1-p)*100)/100`. Nov 28-29 excluded; zero gid overlap; strict chronological order asserted.
- Maker realized metrics use fill-weighted, adverse-selection-adjusted expected profit from fitted P_fill and fitted AS with actual outcomes (`profit = P_fill*(hit − q − fee_maker − E[AS|features])`, `capital = P_fill*(q + fee_maker)`); log-wealth uses 1% fractional stake per leg.

## Gate quality
- F1: train=111,699, test=118,647, lenient universe n=32,464, primary (net-fee) n=13,445, train transitions=0, mean P_fill(1c)=0.200, P_fill(2c)=0.100, pred AS(1c)=0.0250, AS(2c)=0.0350
- F2: train=230,346, test=117,930, lenient universe n=30,878, primary (net-fee) n=11,583, train transitions=4,628, mean P_fill(1c)=0.488, P_fill(2c)=0.327, pred AS(1c)=0.0332, AS(2c)=0.0422

## OOS execution results (fill-weighted realized, exact fees)
| Fold | Policy | n | n traded | % TAKER | % MAKER_1C | % MAKER_BID | % ABSTAIN | ROI | ROI date 95% CI | ROI gid 95% CI | ROI p | BH q | LW mean | LW date 95% CI | LW gid 95% CI | LW p | Sharpe |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|---:|---:|---|---|---|---:|---:|
| F1 | TAKER | 32464 | 32464 | 100.0 | 0.0 | 0.0 | 0.0 | -1.74% | [-0.0294, -0.0068] | [-0.0283, -0.0060] | 0.999 | 1.000 | -0.000206 | [-0.0003, -0.0001] | [-0.0003, -0.0001] | 1.000 | -3.77 |
| F1 | MAKER_1C_IMPROVE | 32464 | 32464 | 0.0 | 100.0 | 0.0 | 0.0 | -2.56% | [-0.0371, -0.0124] | [-0.0381, -0.0143] | 1.000 | 1.000 | -0.000058 | [-0.0001, -0.0000] | [-0.0001, -0.0000] | 1.000 | -5.12 |
| F1 | MAKER_AT_BID | 32464 | 32464 | 0.0 | 0.0 | 100.0 | 0.0 | -2.60% | [-0.0381, -0.0134] | [-0.0373, -0.0149] | 1.000 | 1.000 | -0.000030 | [-0.0000, -0.0000] | [-0.0000, -0.0000] | 1.000 | -5.12 |
| F1 | DYNAMIC_ROUTER | 32464 | 13445 | 41.4 | 0.0 | 0.0 | 58.6 | -1.16% | [-0.0285, +0.0053] | [-0.0293, +0.0060] | 0.905 | 1.000 | -0.000060 | [-0.0001, +0.0000] | [-0.0001, +0.0000] | 0.947 | -1.82 |
| F2 | TAKER | 30878 | 30878 | 100.0 | 0.0 | 0.0 | 0.0 | -0.17% | [-0.0126, +0.0086] | [-0.0123, +0.0093] | 0.601 | 1.000 | -0.000050 | [-0.0002, +0.0001] | [-0.0002, +0.0001] | 0.795 | -1.00 |
| F2 | MAKER_1C_IMPROVE | 30878 | 30878 | 0.0 | 100.0 | 0.0 | 0.0 | -2.07% | [-0.0322, -0.0096] | [-0.0311, -0.0091] | 1.000 | 1.000 | -0.000115 | [-0.0002, -0.0001] | [-0.0002, -0.0001] | 1.000 | -4.66 |
| F2 | MAKER_AT_BID | 30878 | 30878 | 0.0 | 0.0 | 100.0 | 0.0 | -1.88% | [-0.0303, -0.0067] | [-0.0299, -0.0079] | 0.999 | 1.000 | -0.000071 | [-0.0001, -0.0000] | [-0.0001, -0.0000] | 1.000 | -4.26 |
| F2 | DYNAMIC_ROUTER | 30878 | 11583 | 37.5 | 0.0 | 0.0 | 62.5 | +0.21% | [-0.0195, +0.0233] | [-0.0188, +0.0234] | 0.430 | 1.000 | -0.000004 | [-0.0001, +0.0001] | [-0.0001, +0.0001] | 0.528 | -0.10 |
| F3 | TAKER | 774 | 774 | 100.0 | 0.0 | 0.0 | 0.0 | +0.14% | [-0.0236, +0.0312] | [-0.0442, +0.0460] | 0.453 | 1.000 | -0.000000 | [-0.0003, +0.0003] | [-0.0005, +0.0005] | 0.502 | -0.01 |
| F3 | MAKER_1C_IMPROVE | 774 | 774 | 0.0 | 100.0 | 0.0 | 0.0 | -1.75% | [-0.0399, +0.0108] | [-0.0625, +0.0274] | 0.895 | 1.000 | -0.000093 | [-0.0002, +0.0001] | [-0.0003, +0.0001] | 0.910 | -5.19 |
| F3 | MAKER_AT_BID | 774 | 774 | 0.0 | 0.0 | 100.0 | 0.0 | -1.49% | [-0.0380, +0.0105] | [-0.0623, +0.0331] | 0.881 | 1.000 | -0.000056 | [-0.0001, +0.0000] | [-0.0002, +0.0001] | 0.899 | -4.59 |
| F3 | DYNAMIC_ROUTER | 774 | 253 | 32.7 | 0.0 | 0.0 | 67.3 | +0.61% | [-0.0538, +0.0663] | [-0.0632, +0.0652] | 0.374 | 1.000 | +0.000017 | [-0.0002, +0.0002] | [-0.0002, +0.0002] | 0.408 | 0.62 |

## Dynamic router vs static policies (paired cluster bootstrap)
| Fold | Comparison | ΔROI | ΔROI date CI | ΔROI gid CI | ΔROI p | BH q | ΔLW | ΔLW date CI | ΔLW p | BH q |
|---|---|---:|---|---|---:|---:|---:|---|---:|---:|
| F1 | ROUTER − TAKER | +0.58% | [-0.0046, +0.0160] | [-0.0048, +0.0163] | 0.134 | 0.483 | +0.000148 | [+0.0001, +0.0002] | 0.001 | 0.011 |
| F1 | ROUTER − MAKER_1C_IMPROVE | +1.41% | [+0.0039, +0.0244] | [+0.0027, +0.0248] | 0.004 | 0.028 | -0.000002 | [-0.0001, +0.0001] | 0.519 | 1.000 |
| F1 | ROUTER − MAKER_AT_BID | +1.45% | [+0.0043, +0.0251] | [+0.0039, +0.0259] | 0.003 | 0.024 | -0.000030 | [-0.0001, +0.0000] | 0.820 | 1.000 |
| F2 | ROUTER − TAKER | +0.38% | [-0.0112, +0.0194] | [-0.0119, +0.0186] | 0.321 | 1.000 | +0.000047 | [-0.0000, +0.0001] | 0.088 | 0.375 |
| F2 | ROUTER − MAKER_1C_IMPROVE | +2.28% | [+0.0074, +0.0370] | [+0.0075, +0.0386] | 0.003 | 0.024 | +0.000111 | [+0.0001, +0.0002] | 0.001 | 0.011 |
| F2 | ROUTER − MAKER_AT_BID | +2.09% | [+0.0070, +0.0352] | [+0.0064, +0.0354] | 0.001 | 0.011 | +0.000067 | [+0.0000, +0.0001] | 0.008 | 0.043 |

## F3 zero-refit Dec 2026 real-ask sensitivity
- Universe n=774 (NBA/NHL player props, gate `f_p_model − 1.645·SE_F2 > real ask`; margin=0.00822); transition models and feature thresholds frozen from F2; odds_hist cross-book features unavailable in Dec 2026 → training medians used.
- Router OOS ROI=+0.61%, date CI=[-0.0538, +0.0663]; Taker ROI=+0.14%; Maker-1c ROI=-1.75%.

## Verdict & gate
- DEPLOYABLE FIX = False; EDGE = False; **NO EDGE**.
- Deployable notes: F1 router vs TAKER fail: roi_ci=[-0.004620538239311657, 0.016028702077990495] q=0.483, lw_ci=[7.22135466702118e-05, 0.00022965037850191216] q=0.011; F1 router vs MAKER_1C_IMPROVE fail: roi_ci=[0.0038699834230233963, 0.02443236481245493] q=0.028, lw_ci=[-5.601453104477841e-05, 5.312152920777204e-05] q=1.000; F1 router vs MAKER_AT_BID fail: roi_ci=[0.004284820335941533, 0.0251127677575709] q=0.024, lw_ci=[-8.965224033476138e-05, 3.4115419112842624e-05] q=1.000; F2 router vs TAKER fail: roi_ci=[-0.011240537111714981, 0.019448356200980618] q=1.000, lw_ci=[-2.382680947287612e-05, 0.00011767821416161672] q=0.375
- Edge notes: F1 router ROI ci=[-0.028451304377833383, 0.005265474339695103] q=1.0; F2 router ROI ci=[-0.019512552053151735, 0.023287989819991632] q=1.0
- Multiplicity family size = 64 tests (BH + Holm applied across all policies, folds, metrics, and router-vs-static contrasts).
- Why it missed: static taker and maker both lose to fees/adverse selection after the fitted AS adjustment. The router never selected MAKER because fitted E[AS] (2.5-4.2c) exceeded the 1c fee gap over the conservative conformal lower-bound edge, so it reduced to fee-filtered TAKER and did not significantly beat TAKER on ROI in either fold.
- Next hypothesis: a maker router needs a per-leg closing-line fill/markout ground truth (exact-line quotes) and a less conservative edge estimate so the maker vs taker boundary is identifiable.
- Research only: `data/odds_hist.db` opened read-only (`?mode=ro`); no database writes, no bets/RFQs/live endpoints, no secrets; raw prediction dumps not retained.
