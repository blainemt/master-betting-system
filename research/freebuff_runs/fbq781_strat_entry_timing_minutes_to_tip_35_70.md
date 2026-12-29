# FBQ-781: Entry timing by minutes to tip for 35-70c legs
**Study:** FBQ-781
**Generated:** 2026-12-26 22:00:05 PT

## Strongest Counterargument First
- Quote snapshots are not executable fills. Spreads widen early and displayed asks can be stale or thin.
- Fee-adjusted taker ROI at the real ask is negative on the pooled 35-70c band across every
  horizon: the ask carries vig, and any horizon difference is small relative to the ~2c fee floor.
- Horizon differences on matched ticker-sides can be liquidity/selection artifacts, not edge.
- No open book snapshots exist for 2024-25 or 2025-26 in local historical data, so the requested
  historical opening-vs-close book analogue is INCONCLUSIVE (open data starts 2026-12-15).
- With no probability forecast, a pure timing rule cannot beat Kalshi mid on Brier/log-loss
  (candidate mid equals Kalshi mid), so the dual-baseline EDGE gate cannot pass.

## Verdict
- **Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`).
- F3 coverage gate: 20 ET dates (>=15 required) -> PASS; 30952 joined tickers / 61904 ticker-sides / 938 games in quote_time_log + results.jsonl.
- F3 35-70c spread<=0.06 panel: 24734 horizon rows, 6541 ticker-sides, 18 ET dates.
- Historical open/close analogue (2024-25/2025-26): **INCONCLUSIVE** (open snapshots exist only from 2026-12-15 onward; none for 2024-25/2025-26). Dec-2026 NBA descriptive book open-vs-close is reported below.
- Real-vig `translated_main_fair` rows excluded by construction; F3 uses real Kalshi asks/mids.

## CoS-064 Guardrails
1. Ban synthetic-ask ROI: only real-vig `consensus_main` (F1/F2) and real Kalshi asks (F3); exact taker fee `ceil(7*p*(1-p))/100`, band 35-70c, spread <= 0.06, scalar/void excluded.
2. ET slate_date from UTC `game_start_utc` via America/New_York; F3 uses full multi-date quote_time_log + results.jsonl (>=15 ET dates).
3. No maker-ROI claim; `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` is reported descriptively only (no maker edge claim).
4. No SGP/RFQ nth-root smearing and no naive pA*pB baseline.

## Data & Fixed Split
- F3: Dec-2026 `quote_time_log/log/*.parquet` joined by ticker to `research/forward_tracker/results.jsonl` (finalized yes/no only); side-specific ask in [0.35, 0.70], spread <= 0.06, pregame, bid>0, ask<1.
- Horizons: nearest snapshot within tolerance: T360 target 360m +/-60m; T240 target 240m +/-45m; T120 target 120m +/-30m; T60 target 60m +/-20m; T15 target 15m +/-10m.
- F1: train 2023-24 -> test 2024-25 (gid overlap 0); F2: train 2023-24+2024-25 -> test 2025-26 (gid overlap 0); real-vig `consensus_main` only (NBA only available; other sports INCONCLUSIVE for F1/F2).
- Nov 28-29 excluded from fitting and scoring.
- Historical book analogue: `data/odds_api_historical/event_odds/sport=*/kind=open|close`.

## F3 Fee-Adjusted Taker ROI at Real Ask by Horizon
| Horizon | n | Hit | Avg Ask | Avg Mid | Avg Spread | Fee ROI | gid 95% CI | date 95% CI | p_le0 | BH q | P&L $10/leg |
|---|---|---|---|---|---|---|---|---|---|---|---|
| T360 | 4294 | 55.05% | 0.5536 | 0.5460 | 0.0152 | -4.01% | [-5.24%, -2.81%] | [-5.35%, -2.89%] | 1.0000 | 1.0000 | $-2162.36 |
| T240 | 4987 | 54.76% | 0.5517 | 0.5446 | 0.0142 | -4.22% | [-5.43%, -3.13%] | [-5.19%, -3.37%] | 1.0000 | 1.0000 | $-2457.92 |
| T120 | 5482 | 54.27% | 0.5481 | 0.5412 | 0.0137 | -4.47% | [-5.54%, -3.40%] | [-5.62%, -3.50%] | 1.0000 | 1.0000 | $-2826.22 |
| T60 | 5643 | 54.39% | 0.5477 | 0.5410 | 0.0134 | -4.21% | [-5.24%, -3.20%] | [-5.47%, -3.23%] | 1.0000 | 1.0000 | $-2763.85 |
| T15 | 4328 | 53.88% | 0.5466 | 0.5396 | 0.0141 | -4.91% | [-6.07%, -3.78%] | [-5.80%, -4.08%] | 1.0000 | 1.0000 | $-2314.16 |

Stakes: flat $10 per leg; total stake and P&L in dollars in metrics JSON. All fee-adjusted taker ROIs at the ask are negative.

### By Sport and Series (cells with n>=50)
| Scope | Horizon | n | Hit | Avg Ask | Fee ROI | gid CI | date CI | BH q |
|---|---|---|---|---|---|---|---|---|
| sport=NBA | T360 | 1988 | 57.65% | 0.5730 | -2.80% | [-4.79%, -0.80%] | [-5.02%, -1.01%] | 1.0000 |
| sport=NCAAB | T360 | 1978 | 52.63% | 0.5324 | -4.73% | [-6.19%, -3.35%] | [-5.90%, -3.55%] | 1.0000 |
| sport=NHL | T360 | 328 | 53.96% | 0.5629 | -7.43% | [-12.31%, -2.90%] | [-10.95%, -2.64%] | 1.0000 |
| series=KXNBA3PT | T360 | 448 | 58.71% | 0.5889 | -3.59% | [-8.55%, 0.71%] | [-8.51%, 0.38%] | 1.0000 |
| series=KXNBAAST | T360 | 399 | 57.39% | 0.5622 | -1.41% | [-4.98%, 2.37%] | [-5.57%, 2.23%] | 1.0000 |
| series=KXNBAPTS | T360 | 571 | 56.92% | 0.5666 | -2.97% | [-6.50%, 0.66%] | [-6.21%, 0.09%] | 1.0000 |
| series=KXNBAREB | T360 | 570 | 57.72% | 0.5747 | -2.94% | [-6.93%, 0.93%] | [-6.13%, 0.38%] | 1.0000 |
| series=KXNCAAMBGAME | T360 | 105 | 53.33% | 0.5238 | -1.93% | [-7.12%, 2.82%] | [-4.86%, 1.54%] | 1.0000 |
| series=KXNCAAMBSPREAD | T360 | 922 | 53.04% | 0.5311 | -3.77% | [-5.63%, -1.87%] | [-5.99%, -1.82%] | 1.0000 |
| series=KXNCAAMBTOTAL | T360 | 951 | 52.16% | 0.5346 | -5.96% | [-8.04%, -3.97%] | [-8.28%, -3.66%] | 1.0000 |
| series=KXNHLPTS | T360 | 328 | 53.96% | 0.5629 | -7.43% | [-12.41%, -2.66%] | [-11.03%, -2.78%] | 1.0000 |
| sport=NBA | T240 | 2087 | 57.26% | 0.5731 | -3.46% | [-5.55%, -1.25%] | [-5.27%, -2.14%] | 1.0000 |
| sport=NCAAB | T240 | 2525 | 52.75% | 0.5324 | -4.50% | [-5.70%, -3.31%] | [-5.28%, -3.59%] | 1.0000 |
| sport=NHL | T240 | 375 | 54.40% | 0.5633 | -6.73% | [-11.27%, -2.41%] | [-9.92%, -3.07%] | 1.0000 |
| series=KXNBA3PT | T240 | 483 | 58.80% | 0.5885 | -3.37% | [-7.82%, 0.82%] | [-8.70%, 0.80%] | 1.0000 |
| series=KXNBAAST | T240 | 425 | 57.88% | 0.5598 | -0.17% | [-3.98%, 3.85%] | [-3.47%, 3.28%] | 1.0000 |
| series=KXNBAPTS | T240 | 601 | 55.91% | 0.5660 | -4.60% | [-8.08%, -1.00%] | [-7.37%, -2.13%] | 1.0000 |
| series=KXNBAREB | T240 | 578 | 56.92% | 0.5773 | -4.71% | [-8.89%, -0.61%] | [-7.91%, -1.47%] | 1.0000 |
| series=KXNCAAMBGAME | T240 | 134 | 52.24% | 0.5213 | -3.50% | [-7.64%, 0.38%] | [-7.51%, -0.23%] | 1.0000 |
| series=KXNCAAMBSPREAD | T240 | 1189 | 52.48% | 0.5295 | -4.50% | [-6.13%, -2.83%] | [-6.34%, -2.90%] | 1.0000 |
| series=KXNCAAMBTOTAL | T240 | 1202 | 53.08% | 0.5364 | -4.60% | [-6.40%, -2.81%] | [-6.19%, -2.55%] | 1.0000 |
| series=KXNHLPTS | T240 | 375 | 54.40% | 0.5633 | -6.73% | [-11.37%, -2.39%] | [-9.86%, -2.69%] | 1.0000 |
| sport=NBA | T120 | 2088 | 56.75% | 0.5700 | -3.82% | [-6.05%, -1.58%] | [-6.26%, -1.88%] | 1.0000 |
| sport=NCAAB | T120 | 2983 | 52.53% | 0.5312 | -4.71% | [-5.80%, -3.66%] | [-5.54%, -3.81%] | 1.0000 |
| sport=NHL | T120 | 411 | 54.26% | 0.5586 | -6.23% | [-10.27%, -2.40%] | [-9.34%, -2.88%] | 1.0000 |
| series=KXNBA3PT | T120 | 475 | 58.74% | 0.5890 | -3.55% | [-8.22%, 0.70%] | [-8.63%, 0.03%] | 1.0000 |
| series=KXNBAAST | T120 | 421 | 57.24% | 0.5542 | -0.30% | [-4.34%, 3.63%] | [-4.17%, 3.42%] | 1.0000 |
| series=KXNBAPTS | T120 | 616 | 55.84% | 0.5646 | -4.47% | [-8.13%, -0.95%] | [-8.15%, -0.62%] | 1.0000 |
| series=KXNBAREB | T120 | 576 | 55.73% | 0.5719 | -5.85% | [-10.30%, -1.52%] | [-10.51%, -1.77%] | 1.0000 |
| series=KXNCAAMBGAME | T120 | 176 | 51.70% | 0.5253 | -5.19% | [-9.44%, -1.30%] | [-8.03%, -2.16%] | 1.0000 |
| series=KXNCAAMBSPREAD | T120 | 1420 | 52.32% | 0.5285 | -4.60% | [-6.16%, -3.06%] | [-6.20%, -3.13%] | 1.0000 |
| series=KXNCAAMBTOTAL | T120 | 1387 | 52.85% | 0.5349 | -4.75% | [-6.47%, -3.15%] | [-6.18%, -2.99%] | 1.0000 |
| series=KXNHLPTS | T120 | 411 | 54.26% | 0.5586 | -6.23% | [-10.32%, -2.61%] | [-9.41%, -2.74%] | 1.0000 |
| sport=NBA | T60 | 2213 | 55.99% | 0.5652 | -4.33% | [-6.29%, -2.48%] | [-6.69%, -2.50%] | 1.0000 |
| sport=NCAAB | T60 | 3022 | 53.08% | 0.5328 | -3.99% | [-5.15%, -2.86%] | [-5.09%, -3.09%] | 1.0000 |
| sport=NHL | T60 | 408 | 55.39% | 0.5633 | -5.03% | [-9.06%, -0.77%] | [-7.46%, -2.37%] | 1.0000 |
| series=KXNBA3PT | T60 | 492 | 57.32% | 0.5808 | -4.60% | [-8.85%, -0.50%] | [-9.64%, -0.80%] | 1.0000 |
| series=KXNBAAST | T60 | 451 | 56.10% | 0.5515 | -1.84% | [-5.24%, 1.52%] | [-5.98%, 1.24%] | 1.0000 |
| series=KXNBAPTS | T60 | 655 | 54.96% | 0.5628 | -5.69% | [-9.50%, -2.21%] | [-8.61%, -2.73%] | 1.0000 |
| series=KXNBAREB | T60 | 615 | 55.93% | 0.5653 | -4.44% | [-8.09%, -0.88%] | [-8.14%, -0.88%] | 1.0000 |
| series=KXNCAAMBGAME | T60 | 178 | 51.69% | 0.5253 | -5.22% | [-9.59%, -1.08%] | [-7.82%, -2.34%] | 1.0000 |
| series=KXNCAAMBSPREAD | T60 | 1444 | 52.56% | 0.5293 | -4.30% | [-5.90%, -2.69%] | [-5.78%, -2.92%] | 1.0000 |
| series=KXNCAAMBTOTAL | T60 | 1400 | 53.79% | 0.5375 | -3.52% | [-5.26%, -1.88%] | [-5.38%, -1.82%] | 1.0000 |
| series=KXNHLPTS | T60 | 408 | 55.39% | 0.5633 | -5.03% | [-9.54%, -0.89%] | [-7.39%, -2.44%] | 1.0000 |
| sport=NBA | T15 | 1571 | 55.00% | 0.5626 | -5.61% | [-7.65%, -3.65%] | [-7.78%, -3.57%] | 1.0000 |
| sport=NCAAB | T15 | 2417 | 53.04% | 0.5338 | -4.23% | [-5.63%, -2.85%] | [-5.47%, -2.99%] | 1.0000 |
| sport=NHL | T15 | 340 | 54.71% | 0.5635 | -6.24% | [-10.92%, -1.71%] | [-9.37%, -3.09%] | 1.0000 |
| series=KXNBA3PT | T15 | 340 | 53.82% | 0.5732 | -9.27% | [-14.61%, -4.52%] | [-14.20%, -4.92%] | 1.0000 |
| series=KXNBAAST | T15 | 332 | 54.82% | 0.5480 | -3.48% | [-7.07%, 0.26%] | [-7.64%, 0.66%] | 1.0000 |
| series=KXNBAPTS | T15 | 452 | 55.53% | 0.5630 | -4.75% | [-8.79%, -0.87%] | [-8.39%, -1.21%] | 1.0000 |
| series=KXNBAREB | T15 | 447 | 55.48% | 0.5651 | -5.17% | [-9.09%, -1.03%] | [-8.87%, -1.32%] | 1.0000 |
| series=KXNCAAMBGAME | T15 | 129 | 51.94% | 0.5261 | -4.90% | [-10.29%, -0.04%] | [-9.05%, -0.89%] | 1.0000 |
| series=KXNCAAMBSPREAD | T15 | 1184 | 52.45% | 0.5289 | -4.45% | [-6.15%, -2.77%] | [-6.26%, -2.93%] | 1.0000 |
| series=KXNCAAMBTOTAL | T15 | 1104 | 53.80% | 0.5400 | -3.93% | [-5.97%, -1.87%] | [-5.90%, -1.97%] | 1.0000 |
| series=KXNHLPTS | T15 | 340 | 54.71% | 0.5635 | -6.24% | [-10.87%, -1.88%] | [-9.48%, -2.94%] | 1.0000 |

## Pairwise Horizon Comparison on Same Ticker-Sides
| Pair | Scope | n | Cost Diff (earlier-later) | 95% CI (gid / date) | ROI earlier | ROI later | ROI diff | p cheaper | BH q |
|---|---|---|---|---|---|---|---|---|---|
| T360-T240 | POOLED | 4053 | 0.0006 | [0.0003, 0.0008] / [0.0003, 0.0008] | -3.90% | -3.81% | -0.09% | 1.0000 | 1.0000 |
| T360-T120 | POOLED | 3934 | 0.0009 | [0.0007, 0.0012] / [0.0006, 0.0012] | -4.01% | -3.85% | -0.16% | 1.0000 | 1.0000 |
| T360-T60 | POOLED | 3731 | 0.0013 | [0.0009, 0.0017] / [0.0009, 0.0016] | -4.00% | -3.79% | -0.21% | 1.0000 | 1.0000 |
| T360-T15 | POOLED | 3005 | 0.0012 | [0.0008, 0.0017] / [0.0008, 0.0016] | -4.80% | -4.59% | -0.21% | 1.0000 | 1.0000 |
| T240-T120 | POOLED | 4757 | 0.0004 | [0.0002, 0.0006] / [0.0001, 0.0007] | -4.18% | -4.11% | -0.07% | 1.0000 | 1.0000 |
| T240-T60 | POOLED | 4504 | 0.0008 | [0.0005, 0.0011] / [0.0005, 0.0012] | -4.00% | -3.86% | -0.14% | 1.0000 | 1.0000 |
| T240-T15 | POOLED | 3482 | 0.0007 | [0.0003, 0.0012] / [0.0002, 0.0012] | -5.07% | -4.95% | -0.12% | 1.0000 | 1.0000 |
| T120-T60 | POOLED | 5120 | 0.0004 | [0.0001, 0.0006] / [0.0002, 0.0006] | -4.50% | -4.43% | -0.06% | 1.0000 | 1.0000 |
| T120-T15 | POOLED | 3834 | 0.0003 | [0.0000, 0.0007] / [0.0000, 0.0006] | -5.33% | -5.27% | -0.06% | 0.9865 | 1.0000 |
| T60-T15 | POOLED | 4109 | -0.0001 | [-0.0004, 0.0002] / [-0.0004, 0.0001] | -5.21% | -5.23% | 0.02% | 0.2099 | 1.0000 |

Interpretation: negative cost diff means the earlier horizon is cheaper on the same ticker-sides. No pair reaches a significant cheaper-after-fee claim (all BH q > 0.05).

## Chronological ET-Date Split (Select Earlier, Score Later)
- ET dates: 18 (gate >=15: True); train dates (9): 2026-12-03, 2026-12-04, 2026-12-05, 2026-12-06, 2026-12-07, 2026-12-08, 2026-12-09, 2026-12-10, 2026-12-11; OOS dates (9): 2026-12-12, 2026-12-13, 2026-12-16, 2026-12-17, 2026-12-18, 2026-12-21, 2026-12-22, 2026-12-23, 2026-12-25.
- Selected horizon on train by best fee ROI: **T60** (train ROI -3.85%). OOS ROI -4.46%, gid CI [-5.72%, -3.17%], date CI [-5.61%, -3.55%], p_le0 1.0000, n=3298.
| Horizon | Train ROI | OOS ROI |
|---|---|---|
| T360 | -4.63% | -3.54% |
| T240 | -4.21% | -4.22% |
| T120 | -4.66% | -4.33% |
| T60 | -3.85% | -4.46% |
| T15 | -4.42% | -5.29% |
- Score `T360_vs_T15` (OOS matched n=1568): d_brier=0.0001 CI gid [-0.0017, 0.0021] date [-0.0020, 0.0016], d_ll=0.0002 CI gid [-0.0036, 0.0043] date [-0.0044, 0.0034].
- Score `T120_vs_T15` (OOS matched n=1568): d_brier=-0.0004 CI gid [-0.0022, 0.0011] date [-0.0021, 0.0012], d_ll=-0.0009 CI gid [-0.0045, 0.0022] date [-0.0044, 0.0025].
- Candidate timing probability equals Kalshi mid at the same snapshot, so vs Kalshi mid d_brier=d_ll=0 by construction; a pure timing rule cannot beat Kalshi mid on score.

## Feature Discovery (New Candidate Variables, Strict Walk-Forward OOS, BH/Holm)
- F3 matched 5-horizon panel: 2925 ticker-sides across 18 ET dates. New microstructure variables: `drift_mid` = mid(T60)-mid(T360), `spread_change` = spread(T360)-spread(T60), `depth_imb` = side order-book depth imbalance at T120. Walk-forward: train on all earlier dates, test next date; baseline = Kalshi mid at T120.
| Test | n | d_Brier | Brier gid/date p | BH q Brier | d_LL | LL gid/date p | BH q LL | Holm q LL |
|---|---|---|---|---|---|---|---|---|
| drift_mid_360_60 | 2747 | 0.00196 | 0.9995 | 0.9995 | 0.00415 | 0.9995 | 0.9995 | 1.0000 |
| spread_change_360_60 | 2747 | 0.00082 | 0.9445 | 0.9995 | 0.00176 | 0.9440 | 0.9995 | 1.0000 |
| depth_imbalance_T120 | 2747 | 0.00064 | 0.8456 | 0.9995 | 0.00146 | 0.8546 | 0.9995 | 1.0000 |
| combined_3 | 2747 | 0.00186 | 0.9910 | 0.9995 | 0.00399 | 0.9915 | 0.9995 | 1.0000 |
| Feature ROI half | n | Avg Ask | Hit | Fee ROI | gid CI | date CI | BH q |
|---|---|---|---|---|---|---|---|
| drift_mid high | 1701 | 0.5447 | 54.85% | -2.86% | [-6.83%, 1.17%] | [-6.91%, 0.84%] | 1.0000 |
| drift_mid low | 1046 | 0.5501 | 52.29% | -8.27% | [-14.74%, -2.41%] | [-13.68%, -2.59%] | 1.0000 |
| spread_change high | 2272 | 0.5476 | 54.71% | -3.61% | [-5.16%, -1.98%] | [-5.11%, -2.07%] | 1.0000 |
| spread_change low | 475 | 0.5427 | 49.89% | -11.33% | [-16.48%, -6.25%] | [-17.37%, -5.17%] | 1.0000 |
| depth_imb high | 1382 | 0.5544 | 56.58% | -1.48% | [-6.00%, 2.90%] | [-6.09%, 2.72%] | 1.0000 |
| depth_imb low | 1365 | 0.5390 | 51.14% | -8.52% | [-13.11%, -3.86%] | [-13.23%, -3.41%] | 1.0000 |

### F1/F2 Feature Discovery (Box/Odds Schedule & Opportunity Features)
- New variables: `sched_fatigue` = f_b2b + f_three_in_four - 0.5*f_rest_days - 0.5*f_opp_b2b; `usage_quality` = f_pct_min24 + f_prior_over - 1.0. Walk-forward F1/F2, baseline = real-vig consensus_main `fair`.
| Fold | Model | n | d_Brier | p_cons Brier | BH q Brier | d_LL | p_cons LL | BH q LL | Holm q |
|---|---|---|---|---|---|---|---|---|---|
| F1 | sched_fatigue | 49712 | -0.00003 | 0.3323 | 0.3568 | -0.00006 | 0.3283 | 0.3568 | 1.0000 |
| F1 | usage_quality | 49712 | -0.00003 | 0.3423 | 0.3568 | -0.00006 | 0.3388 | 0.3568 | 1.0000 |
| F1 | combined_2 | 49712 | -0.00003 | 0.3568 | 0.3568 | -0.00006 | 0.3508 | 0.3568 | 1.0000 |
| F2 | sched_fatigue | 47368 | -0.00004 | 0.2674 | 0.3568 | -0.00007 | 0.2744 | 0.3568 | 1.0000 |
| F2 | usage_quality | 47368 | -0.00004 | 0.2494 | 0.3568 | -0.00007 | 0.2544 | 0.3568 | 1.0000 |
| F2 | combined_2 | 47368 | -0.00004 | 0.2464 | 0.3568 | -0.00007 | 0.2539 | 0.3568 | 1.0000 |

## F1/F2 Real-Vig B1_market_close Benchmark (consensus_main, 35-70c)
| Season | Scope | n | Hit | Avg Ask | Avg Fair | Fee ROI | gid CI | date CI | BH q | P&L $10/leg |
|---|---|---|---|---|---|---|---|---|---|---|
| 2023-24 | POOLED | 48753 | 49.89% | 0.5333 | 0.4989 | -9.83% | [-9.89%, -9.77%] | [-9.89%, -9.77%] | 1.0000 | $-49151.54 |
| 2024-25 | POOLED | 49712 | 49.90% | 0.5333 | 0.4991 | -9.81% | [-9.86%, -9.75%] | [-9.86%, -9.75%] | 1.0000 | $-49659.59 |
| 2025-26 | POOLED | 47368 | 49.91% | 0.5331 | 0.4991 | -9.76% | [-9.83%, -9.70%] | [-9.83%, -9.70%] | 1.0000 | $-47085.75 |
- Real-vig `consensus_main` 35-70c exists only for NBA in fs_parlay_legs; NFL/NHL/NCAAB folds are INCONCLUSIVE (no real-vig consensus_main rows).

## Historical Open vs Close Book Analogue
- Requested 2024-25/2025-26 open-vs-close: **INCONCLUSIVE**. open snapshots exist only from 2026-12-15 onward; none for 2024-25/2025-26.
- NBA `kind=open` min snapshot_ts = 2026-12-15T04:10:36Z.
  - nba: files=85, n=114367, min=2026-12-15T04:10:36Z, max=2026-12-26T13:05:36Z
  - nfl: files=22, n=31661, min=2026-12-15T21:55:37Z, max=2026-12-23T00:55:36Z
  - nhl: files=76, n=12325, min=2026-12-15T00:05:36Z, max=2026-12-26T02:55:36Z
  - ncaab: files=0, n=None, min=None, max=None
- Descriptive Dec-2026 NBA player-prop matched open/close book pairs (p_open 35-70%): n=37557 lines across 85 events; avg p_open=0.5314, p_close=0.5312, mean p_close-p_open=-0.00022 (event-cluster 95% CI [-0.00032, -0.00012], p_le0=1.0000); avg open-close gap 794.7 min. No outcomes joined; descriptive only.

## Maker Fill-Conditional Simulation (Descriptive Only, No Maker-ROI Claim)
- Scope ALL (n=9989):
  - [bid] fill_rate=12.61%, adverse_vs_all=2.13%, roi_fill_ceil_descriptive=-2.28%
  - [bid1c] fill_rate=25.11%, adverse_vs_all=0.47%, roi_fill_ceil_descriptive=-2.89%
  - [mid] fill_rate=26.16%, adverse_vs_all=0.30%, roi_fill_ceil_descriptive=-3.33%
- Scope ASK_35_70 (n=2246):
  - [bid] fill_rate=19.37%, adverse_vs_all=-1.07%, roi_fill_ceil_descriptive=-2.90%
  - [bid1c] fill_rate=28.85%, adverse_vs_all=-2.26%, roi_fill_ceil_descriptive=-5.21%
  - [mid] fill_rate=29.16%, adverse_vs_all=-2.49%, roi_fill_ceil_descriptive=-5.67%
- No maker-ROI claim is made in this study.

## Pass/Fail Gate Check
- EDGE requires: dual-baseline OOS Brier/log-loss beat (B1_market_close F1/F2 AND Kalshi mid F3) AND fee-adjusted taker ROI at real ask > 0 with game+date clustered 95% CI lower > 0 and BH q <= 0.05, n>=50.
  - Positive F3 real-ask ROI cells passing CI/q: 0.
  - F3 candidate score wins vs Kalshi mid: 0. F1/F2 candidate score wins vs B1_market_close: 0.
  - Result: **NO EDGE**.

## SLQ-007 Five-Point Summary
1. Verdict **NO EDGE**; strongest counterargument is negative real-ask ROI and non-executable snapshots.
2. F3 35-70c spread<=0.06 coverage: 18 ET dates, 6541 ticker-sides, 24734 horizon rows; F3 gate PASS.
3. Best pooled horizon fee ROI: T360 -4.01% (CI lower -5.35%, BH q 1.0000); all pooled fee ROIs negative.
4. New-variable walk-forward tests (BH/Holm): F3 4 tests, F1/F2 6 tests; no dual-baseline score win improves enough for EDGE.
5. Historical 2024-25/2025-26 open-vs-close book analogue INCONCLUSIVE (no open snapshots before 2026-12-15); F1/F2 real-vig benchmark NBA only (fee ROI ~-9.83%); maker sim descriptive only; read-only inputs throughout.

## Artifacts
- Report: `fbq781_strat_entry_timing_minutes_to_tip_35_70.md`
- Metrics: `fbq781_strat_entry_timing_minutes_to_tip_35_70.json`
- OOS predictions: `fbq781_strat_entry_timing_minutes_to_tip_35_70_preds.csv` (rows=100378)
- Script: `fbq781_strat_entry_timing_minutes_to_tip_35_70.py`
- Intermediate prediction/work parquet deleted after run (disk hygiene).

