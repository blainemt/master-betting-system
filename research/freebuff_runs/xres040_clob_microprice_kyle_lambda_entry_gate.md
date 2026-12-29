# XRES-040 - CLOB Volume-Weighted Microprice, Kyle's Lambda & Adverse-Selection Entry Gate on Kalshi Pregame vs. Live Sports Books

Source: https://x.com/0xQuantropic/status/2136860648357122387 | https://x.com/0xOPgg_/status/2136812072361205765

Mode: research only. Read-only quote/settlement/tape inputs; no SQLite opened or written; no bets, trading APIs, live wiring, recorders, daemons, secrets, or git commit/push. All new files are under `research/freebuff_runs/`.

**VERDICT: NO EDGE.** No variant passes the PASS gate. V4 combined cuts candidate volume to 15.2% (starves executable volume by more than 50%) and keeps negative out-of-sample net ROI. The burst-free sub-variant V4_core is +0.10% taker-ask ROI but its cluster t-statistic is 0.05 (below 2.0), it retains only 21.9% of candidates, and its maker adverse-selection improvement is not significant. V1 and V2 significantly reduce taker losses versus the baseline (BH q = 0.003) but net OOS ROI remains negative. The live in-game L2 regime is not estimable from the local archive.

## 1. Data, coverage and regime availability

- Quote archive: `research/model_continuous/quote_time_log/log/*.parquet`; 3,074,300 raw rows, 530 snapshots, 2026-12-03 to 2026-12-26. Real Kalshi yes/no quotes only; translated-source rows dropped = 0.
- Settled pregame panel after filters (ask_valid, 0<bid<=ask<1, spread<=5c for entries, ET slate date from `game_start_utc` via America/New_York, Nov 28-29 excluded, yes/no settlements only): 1,340,176 rows across 20 ET dates (2026-12-03 to 2026-12-25).
- Entries selected: 109,148 ticker-sides across 18 ET dates: 52,972 Pregame T-180 (>30m) and 56,176 Late Pregame T-15 (0-30m). Model_p coverage = 86.27%; model-positive (model_p > mid) = 43.14% of selected entries (47,081 candidates).
- Universe: NBA|prop_assists=10,600, NBA|prop_points=14,282, NBA|prop_rebounds=15,292, NBA|prop_threes=14,160, NCAAB|moneyline=1,414, NCAAB|spread=20,928, NCAAB|total=24,320, NHL|prop_points=8,152. NBA/NHL game lines and all NFL are not in the settled model_p join; they are not estimable here.
- Quote cadence: median gap between entry and next snapshot = 39.3 min. Entry strata have future snapshots only in Pregame T-180; Late Pregame entries are the last pre-tip snapshot, so maker-fill and post-entry markouts are not estimable there.
- Live inventory: quote_time_log live rows = 0 (all rows pregame=True). Joined live ladders exist for 5 dates (2026-12-09, 2026-12-10, 2026-12-11, 2026-12-12, 2026-12-13), 1,391 batches, 26,953 rungs, but 0 rungs carry bid/ask sizes and the live game-line quotes carry no model_p. Live L2 microprice/Kyle/depth-pull entry gate: **NOT ESTIMABLE**.

### Folds (strict chronological, ET slate dates)

| Fold | Train | Test dates | Pregame candidates | Late-pregame candidates | Pregame dates | Pregame games |
|---|---|---|---:|---:|---:|---:|
| F1 | F1 (descriptive) | Dec 3-10 | 9,893 | 10,573 | 8 | 326 |
| F2 | F1 | Dec 11-17 | 6,989 | 7,749 | 5 | 198 |
| F3 | F1+F2 | Dec 18-25 | 4,601 | 7,276 | 5 | 136 |

## 2. Microstructure features and proxies

- **Volume-weighted microprice**: `P_micro = (Bid*AskSize + Ask*BidSize)/(BidSize+AskSize)` using side-specific top-of-book prices and displayed sizes; `S_micro = P_micro - mid` (cents). V1 requires `model_p - P_micro > 0` and `S_micro > 0` (buy-side upward pressure).
- **L2 VWAP for target sizes ($5, $25, $100, $250)**: the archive stores only top-of-book sizes, so the primary VWAP is exact at the best ask and extrapolates unobserved deeper levels at +1c steps with flat size equal to the displayed top ask size (cap 0.995). Sensitivity uses geometric decay 0.5 per level. Mean VWAP($25) minus ask = 4.98c; median top-of-book fill fraction for $25 = 68.2%; 4.8% of $25 orders hit the 0.995 cap. V2 requires `model_p > VWAP_25 + exact taker fee`.
- **Kyle's lambda (snapshot-cadence proxy)**: per ticker-side, tick-rule signed flow `Q = sign(dmid) * max(dvol,0)/1000` and rolling regression `dmid = lambda*Q + eps` over the last 4 valid snapshot transitions (~2h). Fragile regime = `lambda > train-fold p85` AND `R^2 > 0.15`. Train-only p85 thresholds: Pregame F2 3.333 / F3 3.000; Late Pregame F2 2.425 / F3 2.291. Lambda is non-null for 19.0% of Pregame and 37.5% of Late Pregame model-positive entries (many tickers have fewer than 2 prior transitions).
- **Burst/cascade and depth-pull proxies**: burst flag = snapshot volume increment > 2x trailing 4-snapshot mean OR Fano branching proxy > 0.8; depth-pull = top-of-book depth drop >40% with matching volume change <10% of pulled contracts (top-1 only; top-3 is not in the archive). Rates among pooled OOS candidates: Pregame depth-pull 16.1%, burst 22.5%, fragile lambda 2.6%; Late Pregame 27.9%, 37.2%, 5.5%.
- **Trade-tape diagnostics (`ess001_trades.parquet`)**: 733,561 non-block prints, 596 tickers, 8 series, 2025-04-17 to 2026-12-17. Trade-level 60s/300s Kyle's lambda and Hawkes clustering were computed, but overlap with the Dec-2026 entry universe is only 20 entries across 5 tickers and `lambda_300s` is null on the overlap; tape Hawkes proxies saturate >0.8 (92-100% of tickers per series) because prints are sparse and bursty. Tape features are diagnostic only and are not used in any formal gate.

## 3. Walk-forward evaluation and baselines

- Candidate universe: model_p not null and `model_p > mid` (naive midprice model-positive). Variants are causal gates on the same entry snapshot; no model refit. Thresholds for V3 are fit only on prior folds (F1 -> F2; F1+F2 -> F3).
- **Variants**: B0 baseline (all candidates); V1 microprice fair-edge gate; V2 L2 VWAP($25) net-of-fee gate; V3 lambda+depth-pull+burst adverse-selection veto; V4 = V1 & V2 & not V3; V4_core = V1 & V2 & not (fragile lambda or depth pull), burst veto removed (sensitivity). V2 size sensitivity at $5/$100/$250 is reported separately.
- **Execution models**: (a) taker at real Kalshi ask + exact ceil taker fee (0.07); (b) taker at L2 VWAP($25) + exact taker fee; (c) passive maker at bid, filled only if strict future minimum ask <= bid before tip (`maker_fill_simulator` rule), exact ceil maker fee (0.0175). Fill-conditional ROI, fill rate, unconditional EV and fill adverse selection are reported separately. No synthetic/ask-translated rows are used.
- **Markouts**: +30m and +60m nearest-snapshot mid markouts are computed. 15s/30s/60s/120s/300s markouts are **NOT ESTIMABLE** from the ~30-40 minute quote archive (median next-snapshot gap 39.3 min); the 30m markout is the closest available proxy for the requested 120s adverse-selection markout and is labelled as such. Late Pregame has no post-entry snapshot markout and no maker-fill simulation.
- **Inference**: game- and ET-date-clustered bootstrap (B=1000) for ROI(variant)-ROI(baseline) deltas and ROI<=0; cluster t-statistics; BH and Holm multiplicity over 40 formal OOS tests; pass^2 = improvement in both F2 and F3; log-wealth at f=1% bankroll per trade and peak-to-trough max drawdown.

## 4. Results - Pregame T-180 (>30m), pooled OOS F2+F3

Pooled OOS: 11,590 model-positive candidates, 10 dates, 334 games. Gate rates: V1 48.47%, V2 54.50%, fragile lambda 2.61%, depth-pull 16.14%, burst 22.54%.

### 4.1 Taker execution (real ask and L2 VWAP25), equal 1 contract per entry

| Variant | n | Retention | Hit | Ask ROI | Ask dROI CI (game) | p(delta<=0) | t(game) | t(date) | VWAP25 ROI | +30m mid markout (c) |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|
| B0_baseline | 11,590 | 100.00% | 0.454 | -4.46% | [0.0000%, 0.0000%] | 1.000 | -3.98 | -4.27 | -12.12% | 0.03 |
| V1_microprice_gate | 5,618 | 48.47% | 0.492 | -2.36% | [0.3857%, 3.8024%] | 0.012 | -1.56 | -1.63 | -13.53% | 0.11 |
| V2_l2_vwap_net_gate | 6,317 | 54.50% | 0.496 | -2.42% | [0.4120%, 3.5539%] | 0.009 | -1.56 | -2.03 | -3.49% | 0.01 |
| V3_lambda_depthpull_veto | 7,343 | 63.36% | 0.446 | -5.45% | [-2.4637%, 0.4037%] | 0.929 | -4.33 | -4.28 | -13.43% | 0.04 |
| V4_combined | 1,759 | 15.18% | 0.558 | -2.27% | [-1.1260%, 5.6230%] | 0.106 | -1.06 | -0.79 | -4.02% | 0.12 |
| V4_core_no_burst | 2,541 | 21.92% | 0.562 | 0.10% | [1.7500%, 7.4876%] | 0.002 | 0.05 | 0.04 | -1.51% | 0.11 |

Baseline notation: `dROI` compares the variant with B0 on the same fold/pooled universe; B0 is the reference row. V1 and V2 significantly reduce taker-ask losses (V1 delta +2.10pp, game CI [+0.39, +3.80]pp, p=0.012; V2 delta +2.04pp, p=0.009) and V2's VWAP gate cuts VWAP25 losses from -12.12% to -3.49% (delta +8.63pp, p=0.001), but absolute net OOS ROI stays negative in every case. V3 is worse than baseline. V4 and V4_core improve relative ROI but fail the absolute-ROI, t-stat and volume-retention gates. Taker-ask log-wealth (f=1% per selected trade) and max drawdown: B0 -13.95 / 100.0%; V1 -3.73 / 99.1%; V2 -5.17 / 99.7%; V3 -9.90 / 100.0%; V4 -0.84 / 67.0%; V4_core -0.37 / 69.3%.

### 4.2 Passive maker at bid (strict pre-tip future min ask <= bid hair-cut, maker fee 0.0175)

| Variant | n | Fills | Fill rate | y_all | y_fill | ROI fill | Uncond EV (c/entry) | AS hit vs all (pp) | AS markout30 (c) | t fill (game) | log growth | max drawdown |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B0_baseline | 11,590 | 1,992 | 17.19% | 0.454 | 0.431 | -5.33% | -0.42 | -2.24 | -0.84 | -2.00 | -2.351 | 92.8% |
| V1_microprice_gate | 5,618 | 742 | 13.21% | 0.492 | 0.505 | -0.62% | -0.04 | 1.34 | -0.81 | -0.16 | -0.202 | 45.4% |
| V2_l2_vwap_net_gate | 6,317 | 1,334 | 21.12% | 0.496 | 0.478 | -2.59% | -0.27 | -1.77 | -0.79 | -0.81 | -0.829 | 64.3% |
| V3_lambda_depthpull_veto | 7,343 | 1,061 | 14.45% | 0.446 | 0.410 | -7.03% | -0.45 | -3.59 | -0.83 | -1.96 | -1.581 | 79.4% |
| V4_combined | 1,759 | 228 | 12.96% | 0.558 | 0.570 | -0.73% | -0.05 | 1.19 | -0.75 | -0.12 | 0.106 | 18.0% |
| V4_core_no_burst | 2,541 | 399 | 15.70% | 0.562 | 0.551 | 0.69% | 0.06 | -1.06 | -0.79 | 0.15 | 0.078 | 26.7% |

Baseline maker fills are adverse-selected: fill rate 17.2%, hit rate on fills 43.1% vs 45.4% all entries (AS hit -2.24pp); filled trades earn -5.33% net of maker fee. V4's point estimates look better on fills (fill rate 13.0%, y_fill 57.0%, AS hit +1.19pp) but only 228 fills, ROI_fill -0.73%, t_fill(game) -0.12, and its markout30 AS improvement (-0.75c vs baseline -0.84c) is small and not significant. V4_core has 399 fills, ROI_fill +0.69%, t_fill 0.14 and AS markout30 -0.79c; it fails the volume and t-stat gates.

### 4.3 Fold consistency (pass^2)

| Variant | Taker ask ROI F1 | F2 | F3 | Pass^2 ask | Taker VWAP25 ROI F1 | F2 | F3 | Maker ROI fill F1 | F2 | F3 | Maker AS markout30 F1 | F2 | F3 |
|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B0_baseline | -4.52% | -5.58% | -2.66% | no | -13.67% | -12.88% | -10.91% | -0.28% | -7.27% | -2.69% | -0.91 | -0.88 | -0.80 |
| V1_microprice_gate | -4.97% | -3.65% | -0.08% | yes | -18.07% | -13.75% | -13.16% | 0.69% | -1.85% | 1.00% | -0.84 | -0.87 | -0.73 |
| V2_l2_vwap_net_gate | -3.30% | -4.14% | 0.30% | yes | -4.08% | -5.07% | -1.01% | -1.46% | -4.98% | 0.56% | -0.83 | -0.82 | -0.74 |
| V3_lambda_depthpull_veto | -4.38% | -6.27% | -3.98% | no | -13.41% | -13.92% | -12.56% | 2.04% | -9.84% | -2.70% | -0.95 | -0.84 | -0.80 |
| V4_combined | -4.11% | -4.99% | 3.33% | yes | -5.23% | -6.35% | 0.75% | -0.86% | -2.47% | 1.52% | -0.81 | -0.77 | -0.71 |
| V4_core_no_burst | -5.37% | -2.31% | 4.44% | yes | -6.44% | -3.60% | 2.23% | -4.02% | 0.25% | 1.23% | -0.78 | -0.82 | -0.75 |

Fold-level deltas (variant - baseline) in both F2 and F3 are positive in taker-ask ROI for V1, V2 and V4/V4_core, but F2/F3 net ROI stays negative for V1/V2 and the pooled cluster t-statistics are not >= 2.0. V4's maker default final fold is positive but F1/F2 are negative, and the F2/F3 maker fill counts are small (127 and 101 fills).

### 4.4 Late Pregame (0-30m) pooled OOS F2+F3

Pooled OOS: 15,025 model-positive candidates, 10 dates, 395 games. Maker-fill and +30m markouts are not estimable here (last pre-tip snapshot).

| Variant | n | Retention | Hit | Ask ROI | Ask dROI CI (game) | p(delta<=0) | t(game) | t(date) | VWAP25 ROI |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|
| B0_baseline | 15,025 | 100.00% | 0.434 | -5.38% | [0.0000%, 0.0000%] | 1.000 | -5.44 | -9.58 | -17.87% |
| V1_microprice_gate | 6,929 | 46.12% | 0.446 | -4.50% | [-0.5240%, 2.4945%] | 0.135 | -3.51 | -3.53 | -22.64% |
| V2_l2_vwap_net_gate | 7,599 | 50.58% | 0.473 | -3.78% | [0.2803%, 3.0253%] | 0.010 | -2.69 | -3.80 | -4.83% |
| V3_lambda_depthpull_veto | 6,210 | 41.33% | 0.434 | -4.55% | [-0.8547%, 2.4992%] | 0.157 | -3.60 | -4.06 | -16.41% |
| V4_combined | 1,288 | 8.57% | 0.518 | -2.34% | [-1.2497%, 7.4165%] | 0.086 | -0.93 | -1.14 | -4.03% |
| V4_core_no_burst | 2,564 | 17.06% | 0.527 | -2.45% | [0.0923%, 6.1016%] | 0.023 | -1.24 | -1.17 | -3.89% |

Late Pregame mirrors Pregame: V2 improves both ask and VWAP25 ROI relative to baseline (ask delta +1.60pp, p=0.010; VWAP25 delta +13.04pp, p=0.001) but net OOS ROI stays negative; V4 retention is only 8.6% (86% volume starvation). No late-pregame variant passes the gate, and the V4_core taker ROI is -2.45%.

### 4.5 V2 target-size sensitivity (Pregame T-180 pooled OOS)

| V2 size | n | Retention | Ask ROI | VWAP25 ROI | p(delta ask) | p(delta VWAP25) |
|---|---:|---:|---:|---:|---:|---:|
| $5 | 7,489 | 64.62% | -2.70% | -6.11% | 0.003 | 0.001 |
| $25 (primary) | 6,317 | 54.50% | -2.42% | -3.49% | 0.009 | 0.001 |
| $100 | 4,891 | 42.20% | -2.33% | -2.60% | 0.020 | 0.001 |
| $250 | 3,847 | 33.19% | -2.38% | -2.46% | 0.049 | 0.001 |

Larger target sizes keep fewer candidates (retention 42% at $100, 33% at $250); all sizes remain net-negative on OOS ROI.

## 5. Multiplicity, frozen evaluator, blind recompute and sanctioned maker audit

- Multiplicity over 40 formal OOS tests (regime x variant x execution): minimum BH q = 0.0033; the lowest-q tests are the V2/V4/V4_core/V2-size taker-VWAP25 delta-ROI improvements (all p_cons=0.001, q=0.0033, Holm=0.040). These are improvements relative to the negative baseline, not positive absolute ROI; no test supports an EDGE claim.
- Frozen evaluator (canonical flat-$1 taker-ask, exact fees; OOS Pregame F2+F3). Flat-$1 stake weights low-priced entries more heavily than the equal-1-contract ROI above, so absolute ROI is more negative: 

| Variant | n | Hit | Brier | Log-loss | ROI post-fee | Cluster 95% CI | p(ROI<=0) |
|---|---:|---:|---:|---:|---:|---|---:|
| B0_baseline | 11590 | 0.454 | 0.1370 | 0.4414 | -9.01% | [-13.6529%, -4.2401%] | 1.000 |
| V1_microprice_gate | 5618 | 0.492 | 0.1468 | 0.4678 | -3.64% | [-10.2169%, 3.4574%] | 0.846 |
| V2_l2_vwap_net_gate | 6317 | 0.496 | 0.1556 | 0.4919 | -5.73% | [-11.6590%, 0.2507%] | 0.968 |
| V3_lambda_depthpull_veto | 7343 | 0.446 | 0.1288 | 0.4214 | -10.22% | [-15.6560%, -4.4145%] | 1.000 |
| V4_combined | 1759 | 0.558 | 0.1635 | 0.5159 | -2.77% | [-10.3402%, 5.0136%] | 0.757 |

- Blind recompute on V4 OOS predictions: **PROMOTE_OK** (exit 0). Metrics reproduce exactly; the blind gate notes `brier_skill_vs_market = -0.062` (model does not beat market price on Brier), so the study is not promotable.
- Guardrail 3: `maker_fill_simulator.py` was run against `fbq404_work/shadow_sim.parquet` (9,989 rows, 10 ET dates; ET slate_date recomputed from tip_ts, 9 rows differ; 10 dates < 15-date coverage gate, diagnostic only):

| Ask band | Policy | n | Fills | Fill rate | y_fill | AS hit vs all (pp) | AS game CI (pp) | ROI fill (maker fee) | ROI game CI |
|---|---|---:|---:|---:|---:|---:|---|---:|---|
| ALL | bid | 9,989 | 1,260 | 12.61% | 0.527 | 2.13 | [-1.56, 5.21] | -0.97% | [-5.7945%, 3.9139%] |
| ALL | bid1c | 9,989 | 2,508 | 25.11% | 0.510 | 0.47 | [-1.99, 2.62] | -1.78% | [-5.0534%, 1.2278%] |
| <15c | bid | 1,695 | 103 | 6.08% | 0.107 | 2.13 | [-3.69, 8.67] | 3.58% | [-53.6995%, 71.2374%] |
| <15c | bid1c | 1,695 | 333 | 19.65% | 0.096 | 1.06 | [-1.81, 3.46] | -5.85% | [-38.3278%, 21.5653%] |
| 15-40c | bid | 2,657 | 347 | 13.06% | 0.254 | 1.20 | [-4.22, 6.30] | -6.85% | [-28.4632%, 13.4138%] |
| 15-40c | bid1c | 2,657 | 707 | 26.61% | 0.245 | 0.31 | [-2.97, 3.54] | -7.38% | [-20.9328%, 6.0394%] |
| 40-70c | bid | 1,763 | 347 | 19.68% | 0.545 | -0.84 | [-7.31, 6.54] | 0.17% | [-11.2047%, 13.2955%] |
| 40-70c | bid1c | 1,763 | 497 | 28.19% | 0.535 | -1.78 | [-6.37, 3.43] | -2.59% | [-10.8203%, 6.9931%] |
| >70c | bid | 3,874 | 463 | 11.95% | 0.812 | -3.69 | [-6.92, -0.67] | -0.20% | [-4.4932%, 4.0234%] |
| >70c | bid1c | 3,874 | 971 | 25.06% | 0.833 | -1.58 | [-3.78, 0.40] | -0.05% | [-3.5169%, 3.1529%] |

Shadow ALL/bid fill rate 12.6%, E[y|fill] 0.527, AS vs all +2.13pp (game CI [-1.56, +5.21]pp), ROI fill -0.97%. Our panel's strict future-min-ask rule on Pregame T-180 gives baseline fill rate 17.2%, E[y|fill] 0.431 vs E[y|all] 0.454 (AS -2.24pp) and 30m fill markout AS -0.84c. The fill haircut and adverse selection are therefore priced explicitly; no maker ROI/EDGE claim is made.

## 6. PASS/FAIL promotion verdict

Gate (predeclared): PASS only if V4 or a sub-variant (a) improves net OOS ROI versus baseline in both F2 and F3 and pooled with cluster p<=0.05 and conservative t>=2.0 after realistic fill-rate/fee haircut, (b) reduces 120s adverse-selection markout (proxy: 30m fill markout AS) across folds, (c) retains >=50% of executable candidate volume, and (d) clears BH q<=0.05. 120s markout and live L2 are not estimable from the local archive; the 30m proxy is used and live is excluded from any pass.

| Variant | Fail reasons | Pass? |
|---|---|---|
| V1 microprice gate | Taker ask ROI -2.36% (t -1.56); maker fill ROI -0.62% (t -0.16); retention 48.5% (<50% by a small margin); delta vs baseline significant but absolute ROI negative | NO |
| V2 L2 VWAP net gate | Taker ask ROI -2.42% (t -1.56); VWAP25 ROI -3.49% (t -2.28); maker fill ROI -2.59%; retention 54.5%; absolute ROI negative | NO |
| V3 lambda+depth-pull veto | Taker ask ROI -5.45% (worse than baseline); maker fill ROI -7.03%; AS markout not improved across folds | NO |
| V4 combined | Retention 15.2% (starves volume by 84.8%); taker ask ROI -2.27% (delta-ROI CI [-1.13, +5.62]pp vs baseline, p=0.106/0.138; t -1.06); maker fill ROI -0.73% (t -0.12, 228 fills); AS markout improvement not significant | NO |
| V4_core (no burst) | Taker ask ROI +0.10% with cluster t 0.05 (<2.0); retention 21.9% (<50%); maker fill ROI +0.69% (t 0.14, 399 fills) | NO |
| Any late-pregame variant | All ask/VWAP25 ROI negative; V4 retention 8.6%; maker not estimable | NO |
| Live in-game L2 | Not estimable (0 live quote rows; joined live ladders have no sizes and no model_p) | NOT ESTIMABLE |

**Final verdict: NO EDGE.** The microstructure gates demonstrably improve execution quality versus naive midprice entry (V1/V2 reduce taker losses; V2's VWAP net-of-fee gate removes the worst depth-cost entries), but none turns net OOS ROI positive with statistical significance while keeping executable volume. The combined V4 gate is too selective and starves volume, and the live regime cannot be tested on the local archive.

## 7. Caveats and limitations

- 15s/30s/60s/120s/300s post-fill markouts: quote archive cadence is ~30-40 min (median next-snapshot gap 39.3 min); nearest snapshot markouts are +30m and +60m.
- true 60s/300s Kyle's lambda on the full entry universe: tape overlap is 20 entries / 5 tickers and lambda_300s is null; formal lambda is a snapshot-cadence (last 4 transitions ~2h) tick-rule proxy.
- full-depth L2 ladder: archive stores top-of-book sizes only; L2 VWAP for $5/$25/$100/$250 is top-of-book-exact plus flat-depth (+1c step, top-size per level) extrapolation, with conservative decay=0.5 sensitivity.
- top-3 depth-pull: only top-of-book sizes exist; depth-pull is top-of-book (>40% drop without matching volume).
- live in-game regime: quote_time_log has 0 live rows; joined live ladders (5 dates, 26,953 rungs) have no sizes and no model_p.
- NBA/NHL game lines and NFL: no model_p / settled join in this archive (universe is NBA/NHL props and NCAAB game lines).
- The quote archive is ~30-40 minute snapshots (median next-snapshot gap 39.3 min), not an L2 tick stream; queue position, cancels, and top-3 depth are not observable. L2 VWAP and depth-pull are therefore explicit proxies, and all snapshot-level lambda/R^2 values use tick-rule signed volume over ~2h windows rather than 60s/300s trade regressions.
- The shadow maker audit covers 10 ET dates (<15-date guardrail coverage); it is secondary and is not used for any claim. The 9 slate_date rows that differed from the original UTC-derived date were recomputed in ET.
- The model_p signal is from the archive serving adapter; `model_p` is side-specific. Its mean calibration matches realized hit rates (yes 0.3848 vs 0.3852; no 0.6152 vs 0.6148), but the model does not beat the market on Brier in the frozen evaluator.
- No NBA/NHL game lines, NFL, or live in-game model_p are available; results apply to NBA/NHL player props and NCAAB game lines in Dec 2026.
- All results are paper simulation only; no orders were placed and no trading APIs were called.

## 8. Reproduction and artifacts

- Scripts: `research/freebuff_runs/xres040_work/build_panel.py`, `tape_micro.py`, `analysis.py`, `make_report.py`.
- Compact outputs: `research/freebuff_runs/xres040_clob_microprice_kyle_lambda_entry_gate.md`, `research/freebuff_runs/xres040_clob_microprice_kyle_lambda_entry_gate.json`, `research/freebuff_runs/xres040_work/eval/*.eval.json`, `build_summary.json`, `tape_summary.json`.
- Raw prediction CSVs and intermediate panel parquets were deleted after the frozen evaluator/blind recompute completed; no shared input parquet/database or other-study file was modified.
- Safety: no SQLite database/WAL opened or written; no live processes touched; no bets or trading APIs; no credentials read; no git commit/push.
