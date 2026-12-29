# SLQ-059 — FBQ-494 NBA 1Q/1H Variance-Scaling Alt-Ladder Localization, 1Q/1H-vs-FG Correlation Budgeting, and Early-Settlement Capital Velocity

**Research only. Read-only inputs. No bets, APIs, live wiring, DB writes, or git actions.**

## Strongest counterargument (tested head-on)

Even if FBQ-494's variance-scaling recalibration is a real model fix, it need not be a tradable edge: (1) at real Kalshi asks the period model still has to clear bid-ask spread plus the exact taker fee; (2) FBQ-494's largest alpha gaps sit on alt rungs where period liquidity/depth is unmeasured (single 2h-pre-tip snapshot, no sizes) and may be worse than the top-of-book spread suggests; (3) no maker fill data exists for NBA 1Q/1H/FG (shadow_sim overlap is zero), so any maker-based rescue is untestable; (4) sequential early-settlement capital velocity cannot create positive EV under martingale/EV conservation—it only changes how often capital is exposed; and (5) 1Q/1H residuals are strongly correlated with the full-game outcome, so treating them as independent diversifiers overstates risk capacity. The tests below evaluate each counterargument directly on real asks/outcomes and on synthetic staking-geometry stress.

## Data, guardrails, and metadata

- **Study:** `SLQ-059` | seed=59059494 | bootstrap B=2000 | block=5 days
- **F3 real Kalshi period panel:** n=7,525 legs, 118 games, 18 ET dates, 2026-12-03..2026-12-23; excluded Nov 28-29.
- **Metadata (XRES-031):** train_seasons=['2023-24', '2024-25'], test_seasons=['2024-25', '2025-26', 'F3_2026-12'], date_min=2026-12-03, date_max=2026-12-23, n_days=18, n=7525.
- **F1/F2 historical panel:** n=3,692 rows (1Q estimable; 1H F1/F2 not estimable because 2023-24/2024-25 1H team scores are absent).
- **Fee:** exact taker `ceil(0.07*ask*(1-ask)*100)/100`. **Price sources:** real Kalshi period asks (F3), real full-game closing lines (F1/F2); zero-vig `translated_main_fair` never used for ROI/EDGE.
- **Maker audit:** `Zero overlap with NBA 1Q/1H/FG game spreads/totals; no maker ROI/EDGE claim is possible or made. Simulator invoked for coverage audit only.` (shadow rows=9989, NBA period/FG overlap series=0; fill_bid=0.126, fill_1c=0.251 reference only).

## 1) Liquidity / friction audit: NBA 1Q/1H vs full game

Period quotes come from `periods/snapshots.json` (one top-of-book quote per ticker at tip-2h, **no sizes**). Full-game quotes come from `quote_time_log` (~26 snapshots/ticker; sizes available).

| scope | price band | n | dates | mean spread | median spread | p90 spread | mean fee@mid | mean friction (half-spread+fee) | depth? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| PERIOD_1Q_1H_at_tip_minus_2h | 05-35 | 10,791 | 44 | 0.0223 | 0.0200 | 0.0400 | 0.0147 | 0.0259 | False |
| PERIOD_1Q_1H_at_tip_minus_2h | 35-70 | 5,288 | 44 | 0.0168 | 0.0100 | 0.0300 | 0.0200 | 0.0284 | False |
| PERIOD_1Q_1H_at_tip_minus_2h | 70-90 | 2,345 | 44 | 0.0243 | 0.0200 | 0.0400 | 0.0157 | 0.0278 | False |
| PERIOD_1Q_1H_at_tip_minus_2h | ALL | 20,137 | 44 | 0.0218 | 0.0200 | 0.0400 | 0.0158 | 0.0267 | False |
| FG_nearest_tip_minus_2h | 05-35 | 4,158 | 19 | 0.0193 | 0.0100 | 0.0300 | 0.0138 | 0.0234 | True |
| FG_nearest_tip_minus_2h | 35-70 | 2,157 | 18 | 0.0184 | 0.0100 | 0.0200 | 0.0200 | 0.0292 | True |
| FG_nearest_tip_minus_2h | 70-90 | 848 | 18 | 0.0204 | 0.0200 | 0.0300 | 0.0161 | 0.0264 | True |
| FG_nearest_tip_minus_2h | ALL | 7,622 | 19 | 0.0190 | 0.0100 | 0.0300 | 0.0156 | 0.0250 | True |
| FG_closing_all_tickers_nearest_tip | 05-35 | 4,163 | 19 | 0.0190 | 0.0100 | 0.0300 | 0.0138 | 0.0233 | True |
| FG_closing_all_tickers_nearest_tip | 35-70 | 2,144 | 18 | 0.0174 | 0.0100 | 0.0200 | 0.0200 | 0.0287 | True |
| FG_closing_all_tickers_nearest_tip | 70-90 | 855 | 18 | 0.0198 | 0.0100 | 0.0300 | 0.0162 | 0.0261 | True |
| FG_closing_all_tickers_nearest_tip | ALL | 7,622 | 19 | 0.0184 | 0.0100 | 0.0300 | 0.0156 | 0.0248 | True |

- Period vs FG nearest-2h mean spread ratio (ALL): **1.15×**; vs FG closing: **1.18×**. Period top-of-book spreads are wider than FG closing but comparable to FG at tip-2h; period has no depth/size fields and only one snapshot, so true executable depth and quote decay cannot be measured.
- FG quote cadence: median snapshots/ticker=26.0, median gap=49.3 min (p90=63.1 min). Period source provides one quote at tip-2h and does not expose bid/ask sizes.
- FG close freshness caveat: 28/236 closing main legs (14/118 games) only have >4h-pre-tip quotes (mostly ~18-21h); 2 have 45c spread. Velocity eligibility excludes stale/wide FG quotes; liquidity audit retains them and flags this as a depth/freshness limitation.

## 2) F1/F2 walk-forward alt-rung probability gap vs naive sqrt(t)

Table shows `VAR_T2735U` mean absolute model-vs-naive probability gap at signed z offsets of the naive sqrt(t) line; gap is computed at each z on the naive sigma grid and compared to a 2c friction benchmark (see liquidity audit for band-specific friction).

| fold | market | z | n games | n dates | mean abs gap (model-naive) | frac abs gap>2c | mean sigma ratio model/naive | gid CI | p(gid) | q_bh | q_holm |
|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|
| F1 | total | -2.0 | 1230 | 164 | 0.0208 | 59.92% | 0.804 | [0.0205, 0.0211] | 0.0010 | 0.0010 | 0.1919 |
| F1 | total | -1.5 | 1230 | 164 | 0.0354 | 93.50% | 0.804 | [0.0349, 0.0360] | 0.0010 | 0.0010 | 0.1919 |
| F1 | total | -1.0 | 1230 | 164 | 0.0481 | 97.48% | 0.804 | [0.0473, 0.0489] | 0.0010 | 0.0010 | 0.1919 |
| F1 | total | -0.5 | 1230 | 164 | 0.0397 | 93.50% | 0.804 | [0.0389, 0.0404] | 0.0010 | 0.0010 | 0.1919 |
| F1 | total | +0.5 | 1230 | 164 | 0.0397 | 93.50% | 0.804 | [0.0390, 0.0404] | 0.0010 | 0.0010 | 0.1919 |
| F1 | total | +1.0 | 1230 | 164 | 0.0481 | 97.48% | 0.804 | [0.0473, 0.0489] | 0.0010 | 0.0010 | 0.1919 |
| F1 | total | +1.5 | 1230 | 164 | 0.0354 | 93.50% | 0.804 | [0.0349, 0.0360] | 0.0010 | 0.0010 | 0.1919 |
| F1 | total | +2.0 | 1230 | 164 | 0.0208 | 59.92% | 0.804 | [0.0205, 0.0211] | 0.0010 | 0.0010 | 0.1919 |
| F2 | total | -2.0 | 1231 | 165 | 0.0215 | 67.18% | 0.809 | [0.0213, 0.0217] | 0.0010 | 0.0010 | 0.1919 |
| F2 | total | -1.5 | 1231 | 165 | 0.0359 | 98.38% | 0.809 | [0.0355, 0.0363] | 0.0010 | 0.0010 | 0.1919 |
| F2 | total | -1.0 | 1231 | 165 | 0.0479 | 99.35% | 0.809 | [0.0473, 0.0485] | 0.0010 | 0.0010 | 0.1919 |
| F2 | total | -0.5 | 1231 | 165 | 0.0388 | 98.21% | 0.809 | [0.0383, 0.0393] | 0.0010 | 0.0010 | 0.1919 |
| F2 | total | +0.5 | 1231 | 165 | 0.0388 | 98.21% | 0.809 | [0.0383, 0.0394] | 0.0010 | 0.0010 | 0.1919 |
| F2 | total | +1.0 | 1231 | 165 | 0.0479 | 99.35% | 0.809 | [0.0473, 0.0485] | 0.0010 | 0.0010 | 0.1919 |
| F2 | total | +1.5 | 1231 | 165 | 0.0359 | 98.38% | 0.809 | [0.0355, 0.0363] | 0.0010 | 0.0010 | 0.1919 |
| F2 | total | +2.0 | 1231 | 165 | 0.0215 | 67.18% | 0.809 | [0.0212, 0.0217] | 0.0010 | 0.0010 | 0.1919 |
| F1 | spread | -2.0 | 1230 | 164 | 0.0113 | 6.59% | 1.086 | [0.0110, 0.0116] | 0.0010 | 0.0010 | 0.1919 |
| F1 | spread | -1.5 | 1230 | 164 | 0.0166 | 38.78% | 1.086 | [0.0161, 0.0171] | 0.0010 | 0.0010 | 0.1919 |
| F1 | spread | -1.0 | 1230 | 164 | 0.0192 | 49.02% | 1.086 | [0.0187, 0.0197] | 0.0010 | 0.0010 | 0.1919 |
| F1 | spread | -0.5 | 1230 | 164 | 0.0139 | 22.36% | 1.086 | [0.0136, 0.0143] | 0.0010 | 0.0010 | 0.1919 |
| F1 | spread | +0.5 | 1230 | 164 | 0.0139 | 22.36% | 1.086 | [0.0135, 0.0143] | 0.0010 | 0.0010 | 0.1919 |
| F1 | spread | +1.0 | 1230 | 164 | 0.0192 | 49.02% | 1.086 | [0.0187, 0.0198] | 0.0010 | 0.0010 | 0.1919 |
| F1 | spread | +1.5 | 1230 | 164 | 0.0166 | 38.78% | 1.086 | [0.0161, 0.0171] | 0.0010 | 0.0010 | 0.1919 |
| F1 | spread | +2.0 | 1230 | 164 | 0.0113 | 6.59% | 1.086 | [0.0109, 0.0116] | 0.0010 | 0.0010 | 0.1919 |
| F2 | spread | -2.0 | 1231 | 165 | 0.0119 | 3.09% | 1.095 | [0.0115, 0.0122] | 0.0010 | 0.0010 | 0.1919 |
| F2 | spread | -1.5 | 1231 | 165 | 0.0174 | 45.09% | 1.095 | [0.0169, 0.0179] | 0.0010 | 0.0010 | 0.1919 |
| F2 | spread | -1.0 | 1231 | 165 | 0.0202 | 59.30% | 1.095 | [0.0196, 0.0207] | 0.0010 | 0.0010 | 0.1919 |
| F2 | spread | -0.5 | 1231 | 165 | 0.0146 | 17.87% | 1.095 | [0.0143, 0.0149] | 0.0010 | 0.0010 | 0.1919 |
| F2 | spread | +0.5 | 1231 | 165 | 0.0146 | 17.87% | 1.095 | [0.0142, 0.0150] | 0.0010 | 0.0010 | 0.1919 |
| F2 | spread | +1.0 | 1231 | 165 | 0.0202 | 59.30% | 1.095 | [0.0197, 0.0207] | 0.0010 | 0.0010 | 0.1919 |
| F2 | spread | +1.5 | 1231 | 165 | 0.0174 | 45.09% | 1.095 | [0.0169, 0.0179] | 0.0010 | 0.0010 | 0.1919 |
| F2 | spread | +2.0 | 1231 | 165 | 0.0119 | 3.09% | 1.095 | [0.0115, 0.0122] | 0.0010 | 0.0010 | 0.1919 |

- Full grid: tests=192, BH<=0.05=192, Holm<=0.05=0. The gap is a model recalibration, not an ask-relative edge; 1H F1/F2 cannot be estimated from available historical team scores.

## 3) F3 real-ask taker ROI arms by z band & spread/pace regimes

Flat 1-contract taker policy on the model-favored side only when strict positive model edge after exact fee; regimes split at spread<=1c vs >1c and pace terciles. Cluster bootstrap on gid and ET date.

Top arms by ROI (n>=20; full table in JSON):

| arm | n | games | dates | avg ask | hit | ROI | gid CI | date CI | p_gid | p_date | q_bh_min | status |
|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---|
| model_edge / z+2.0 / pace_low | 26 | 15 | 8 | 0.116 | 0.192 | 0.5244 | [-0.5671, 2.3964] | [-1.0000, 2.4195] | 0.4578 | 0.4238 | 0.8362 | TOO SHORT |
| model_edge / z+2.0 / spread_wide>1c | 29 | 24 | 11 | 0.210 | 0.310 | 0.4129 | [-0.1667, 1.4957] | [-0.2022, 1.1117] | 0.2219 | 0.1939 | 0.8116 | TOO SHORT |
| naive_edge_control / z-1.5 / pace_high | 34 | 19 | 12 | 0.076 | 0.118 | 0.3699 | [-0.6795, 1.8371] | [-0.6826, 2.2866] | 0.5757 | 0.5797 | 0.8854 | TOO SHORT |
| model_edge / z+2.0 / pace_high | 22 | 16 | 10 | 0.097 | 0.136 | 0.2766 | [-1.0000, 2.5165] | [-1.0000, 3.0192] | 0.7046 | 0.6977 | 0.8895 | TOO SHORT |
| model_edge / z+2.0 / ALL | 68 | 43 | 15 | 0.156 | 0.191 | 0.1515 | [-0.3098, 0.8869] | [-0.3797, 0.5675] | 0.6327 | 0.5607 | 0.8854 | ok |
| model_edge / z-1.5 / pace_high | 37 | 18 | 11 | 0.843 | 0.946 | 0.1094 | [0.0721, 0.2076] | [0.0699, 0.2489] | 0.0010 | 0.0010 | 0.0129 | TOO SHORT |
| model_edge / z-1.5 / spread_wide>1c | 61 | 37 | 13 | 0.841 | 0.934 | 0.0985 | [0.0742, 0.1431] | [0.0737, 0.1615] | 0.0010 | 0.0010 | 0.0129 | TOO SHORT |
| model_edge / z-1.5 / ALL | 83 | 44 | 15 | 0.850 | 0.940 | 0.0930 | [0.0757, 0.1257] | [0.0741, 0.1361] | 0.0010 | 0.0010 | 0.0129 | ok |
| model_edge / z+1.5 / pace_low | 170 | 38 | 13 | 0.519 | 0.576 | 0.0888 | [-0.0505, 0.2482] | [-0.0572, 0.2949] | 0.2349 | 0.2799 | 0.8116 | TOO SHORT |
| model_edge / z-1.0 / spread_wide>1c | 352 | 104 | 18 | 0.378 | 0.423 | 0.0855 | [-0.0674, 0.2451] | [-0.0550, 0.2093] | 0.2609 | 0.2249 | 0.8116 | ok |
| model_edge / z-1.5 / pace_mid | 26 | 15 | 8 | 0.878 | 0.962 | 0.0832 | [0.0758, 0.0892] | [0.0753, 0.0875] | 0.0010 | 0.0010 | 0.0129 | TOO SHORT |
| model_edge / z-1.0 / pace_mid | 182 | 39 | 14 | 0.479 | 0.533 | 0.0823 | [-0.0545, 0.2296] | [-0.0447, 0.2708] | 0.2329 | 0.2029 | 0.8116 | ok |

- Full grid: arms=84, tests=168, BH<=0.05=14, Holm<=0.05=0; arms with both gid and date 95% CI > 0: **6**; positive-ROI BH<=0.05 arms: **6**, negative-ROI BH<=0.05 arms: **1**.

**Positive-ROI arms passing BH<=0.05** (all are the isolated z=-1.5 model-edge high-price total cluster):

| arm | n | games | dates | avg ask | hit | ROI | gid CI | date CI | p_gid | p_date | BH q | Holm q | status |
|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---|
| model_edge / z-1.5 / ALL | 83 | 44 | 15 | 0.850 | 0.940 | 0.0930 | [0.0757, 0.1257] | [0.0741, 0.1361] | 0.0010 | 0.0010 | 0.0129 | 0.1679 | ok |
| model_edge / z-1.5 / spread_tight<=1c | 22 | 20 | 10 | 0.875 | 0.955 | 0.0786 | [0.0685, 0.0870] | [0.0686, 0.0902] | 0.0010 | 0.0010 | 0.0129 | 0.1679 | TOO SHORT |
| model_edge / z-1.5 / spread_wide>1c | 61 | 37 | 13 | 0.841 | 0.934 | 0.0985 | [0.0742, 0.1431] | [0.0737, 0.1615] | 0.0010 | 0.0010 | 0.0129 | 0.1679 | TOO SHORT |
| model_edge / z-1.5 / pace_low | 20 | 11 | 7 | 0.826 | 0.900 | 0.0759 | [0.0496, 0.0903] | [0.0554, 0.0982] | 0.0020 | 0.0010 | 0.0129 | 0.1679 | TOO SHORT |
| model_edge / z-1.5 / pace_mid | 26 | 15 | 8 | 0.878 | 0.962 | 0.0832 | [0.0758, 0.0892] | [0.0753, 0.0875] | 0.0010 | 0.0010 | 0.0129 | 0.1679 | TOO SHORT |
| model_edge / z-1.5 / pace_high | 37 | 18 | 11 | 0.843 | 0.946 | 0.1094 | [0.0721, 0.2076] | [0.0699, 0.2489] | 0.0010 | 0.0010 | 0.0129 | 0.1679 | TOO SHORT |

- Isolated z=-1.5 arm detail: n=83 trades, 44 games, 15 dates, profit=$6.64 on cost=$71.36, ROI=9.30%. Composition:

| period | market | side | n | avg ask | hit | avg p_model | avg edge | ROI |
|---|---|---|---:|---:|---:|---:|---:|---:|
| 1H | total | no | 6 | 0.057 | 0.167 | 0.916 | 0.0174 | 150.00% |
| 1H | total | yes | 58 | 0.910 | 1.000 | 0.933 | 0.0126 | 8.70% |
| 1Q | total | yes | 19 | 0.916 | 1.000 | 0.936 | 0.0097 | 7.95% |

- Caveat: High-price period totals (avg ask ~0.85); isolated z=-1.5 arm survives BH q=0.013 but fails Holm q=0.168; no maker/depth data; 18-date panel.

## 4) 1Q/1H vs FG residual correlation structure, variance decomposition, and correlation-budgeted allocation

Residuals are actual minus naive linear period share (0.25 for 1Q, 0.50 for 1H/2H) of the full-game line; spreads use home margin and expected home margin = -spread_line. Tail dependence is 20% tail conditional same-tail probability.

| season | market | q1-fg Pearson | q1-fg Spearman | q1-fg tail | q1-h1 Pearson | h1-fg Pearson | q1-1H? |
|---|---|---:|---:|---:|---:|---:|---|
| 2023-24 | spread | 0.424 | 0.406 | 0.398 | NA | NA | n=1231 |
| 2023-24 | total | 0.493 | 0.485 | 0.409 | NA | NA | n=1231 |
| 2024-25 | spread | 0.415 | 0.400 | 0.384 | NA | NA | n=1230 |
| 2024-25 | total | 0.420 | 0.407 | 0.382 | NA | NA | n=1230 |
| 2025-26 | spread | 0.443 | 0.412 | 0.387 | 0.661 | 0.656 | n=1231 |
| 2025-26 | total | 0.487 | 0.478 | 0.450 | 0.725 | 0.659 | n=1231 |
| F3_2026-27 | spread | 0.406 | 0.398 | 0.346 | 0.649 | 0.681 | n=118 |
| F3_2026-27 | total | 0.454 | 0.453 | 0.462 | 0.690 | 0.658 | n=118 |

Variance decomposition (exact residual identity: FG_res = Q1_res + Q2_res + H2_res):

| season | market | scope | n | Var Q1 | Var Q2 | Var H2/Rest | Var FG | Var inflation FG vs indep | 1H infl vs indep | corr(Q1,Q2) | corr(Q1,H2) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2023-24 | total | 2-component Q1+Rest_FG (1H unavailable) | 1231 | 65.5539 | NA | 238.2462 | 314.2726 | 1.0345 | NA | NA | NA |
| 2023-24 | spread | 2-component Q1+Rest_FG (1H unavailable) | 1231 | 69.4611 | NA | 158.0101 | 184.5341 | 0.8112 | NA | NA | NA |
| 2024-25 | total | 2-component Q1+Rest_FG (1H unavailable) | 1230 | 64.8094 | NA | 255.8789 | 310.0384 | 0.9668 | NA | NA | NA |
| 2024-25 | spread | 2-component Q1+Rest_FG (1H unavailable) | 1230 | 68.8633 | NA | 159.5342 | 184.1423 | 0.8062 | NA | NA | NA |
| 2025-26 | total | 3-component Q1+Q2+H2 | 1231 | 67.0543 | 69.9026 | 190.0225 | 335.6634 | 1.0266 | 1.0703 | 0.0703 | 0.0107 |
| 2025-26 | spread | 3-component Q1+Q2+H2 | 1231 | 67.6803 | 70.6714 | 114.5555 | 193.8962 | 0.7667 | 0.8971 | -0.1029 | -0.1121 |
| F3_2026-27 | total | 3-component Q1+Q2+H2 | 118 | 80.3518 | 64.3870 | 166.5747 | 293.5498 | 0.9429 | 0.8227 | -0.1784 | 0.0193 |
| F3_2026-27 | spread | 3-component Q1+Q2+H2 | 118 | 75.3279 | 69.7616 | 126.2098 | 235.1390 | 0.8667 | 0.7949 | -0.2052 | -0.0662 |

Correlation-budgeted ERC allocation across 1Q / 1H / FG residual legs (weights sum to 1; independent ERC uses diagonal covariance; dependent ERC uses empirical covariance):

| season | market | legs | corr 1Q-1H | corr 1Q-FG | corr 1H-FG | weights indep | weights corr-budget | weight shift 1H | var reduction vs equal-weight | var reduction vs indep ERC |
|---|---|---|---:|---:|---:|---|---|---:|---:|---:|
| 2023-24 | total | 1Q+FG | NA | 0.493 | NA | [0.628, 0.372] | [0.610, 0.390] | NA | 18.81% | -3.28% |
| 2023-24 | spread | 1Q+FG | NA | 0.424 | NA | [0.581, 0.419] | [0.571, 0.429] | NA | 8.41% | -1.14% |
| 2024-25 | total | 1Q+FG | NA | 0.420 | NA | [0.628, 0.372] | [0.612, 0.388] | NA | 19.71% | -2.90% |
| 2024-25 | spread | 1Q+FG | NA | 0.415 | NA | [0.581, 0.419] | [0.571, 0.429] | NA | 8.57% | -1.13% |
| 2025-26 | total | 1Q+1H+FG | 0.725 | 0.487 | 0.659 | [0.425, 0.327, 0.248] | [0.412, 0.321, 0.267] | -0.006 | 12.03% | -2.81% |
| 2025-26 | spread | 1Q+1H+FG | 0.661 | 0.443 | 0.656 | [0.397, 0.324, 0.279] | [0.392, 0.316, 0.292] | -0.008 | 6.04% | -0.85% |
| F3_2026-27 | total | 1Q+1H+FG | 0.690 | 0.454 | 0.658 | [0.396, 0.347, 0.257] | [0.391, 0.335, 0.274] | -0.013 | 8.62% | -1.86% |
| F3_2026-27 | spread | 1Q+1H+FG | 0.649 | 0.406 | 0.681 | [0.392, 0.340, 0.268] | [0.392, 0.326, 0.282] | -0.014 | 7.26% | -0.97% |

## 5) Early-settlement capital velocity into West-Coast waves

- Dates: 18 ET dates (2026-12-03..2026-12-23); waves: W1_EAST tip<=19:30 ET, W2_MID 19:30<tip<=21:30, W3_WEST tip>21:30 ET.
- Period eligible legs (positive model edge after fee): 4,262/7,525; FG main legs fresh/eligible: 208/236 (excluded stale/wide: 28; stale>240m=28, spread>5c=2; eligible FG games=104/118).
- Eligible period legs by wave: {'W1_EAST': 2319, 'W2_MID': 1475, 'W3_WEST': 468}; FG by wave: {'W1_EAST': 110, 'W2_MID': 72, 'W3_WEST': 26}.
- Median settlement duration: 1Q=49.8 min, 1H=95.5 min; FG assumed 150 min. Forced-1H diagnostic global median 1H duration=95.5 min.

Variant mechanics: flat 1-contract discrete cash ledger, settlement-gated release, skip on insufficient cash; period legs chosen by FBQ-494 model positive edge; FG main YES legs traded with no FBQ-494 FG model. SYNTH scenarios are staking stress only.

| scenario | B0 | variant | legs | trades | skipped | turnover | total profit | profit/B0 | ROI on turnover | boot 95% CI (profit/B0) | p(two) | BH q |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|
| REAL_ASK_edge0 | 25 | V0_FG_SIMULTANEOUS | 208 | 81.0 | 127.0 | 42.52 | -24.520 | -0.9808 | -0.5767 | [-1.8034, -0.1680] | 0.0100 |  |
| REAL_ASK_edge0 | 100 | V0_FG_SIMULTANEOUS | 208 | 208.0 | 0.0 | 109.35 | -65.350 | -0.6535 | -0.5976 | [-0.8049, -0.5160] | 0.0010 |  |
| SYNTH_edge2pp | 25 | V0_FG_SIMULTANEOUS | 208 | 208.0 | 0.0 | 109.35 | -0.600 | -0.0240 | -0.0055 | [-0.0912, 0.0376] | 0.4888 |  |
| SYNTH_edge4pp | 25 | V0_FG_SIMULTANEOUS | 208 | 208.0 | 0.0 | 109.35 | 4.050 | 0.1620 | 0.0370 | [0.0624, 0.2508] | 0.0010 |  |
| REAL_ASK_edge0 | 25 | V1_EAST_FG_TO_WEST_FG | 136 | 78.0 | 58.0 | 40.96 | -24.960 | -0.9984 | -0.6094 | [-1.5642, -0.4444] | 0.0010 |  |
| REAL_ASK_edge0 | 100 | V1_EAST_FG_TO_WEST_FG | 136 | 136.0 | 0.0 | 71.45 | -43.450 | -0.4345 | -0.6081 | [-0.5607, -0.3183] | 0.0010 |  |
| SYNTH_edge2pp | 25 | V1_EAST_FG_TO_WEST_FG | 136 | 136.0 | 0.0 | 71.45 | -0.450 | -0.0180 | -0.0063 | [-0.0968, 0.0744] | 0.7066 |  |
| SYNTH_edge4pp | 25 | V1_EAST_FG_TO_WEST_FG | 136 | 136.0 | 0.0 | 71.45 | 2.400 | 0.0960 | 0.0336 | [0.0196, 0.1848] | 0.0160 |  |
| REAL_ASK_edge0 | 25 | V1_FG_FORCED_1H_SETTLE | 136 | 78.0 | 58.0 | 40.96 | -24.960 | -0.9984 | -0.6094 | [-1.5642, -0.4444] | 0.0010 |  |
| REAL_ASK_edge0 | 100 | V1_FG_FORCED_1H_SETTLE | 136 | 136.0 | 0.0 | 71.45 | -43.450 | -0.4345 | -0.6081 | [-0.5607, -0.3183] | 0.0010 |  |
| SYNTH_edge2pp | 25 | V1_FG_FORCED_1H_SETTLE | 136 | 136.0 | 0.0 | 71.45 | -0.450 | -0.0180 | -0.0063 | [-0.0968, 0.0744] | 0.7066 |  |
| SYNTH_edge4pp | 25 | V1_FG_FORCED_1H_SETTLE | 136 | 136.0 | 0.0 | 71.45 | 2.400 | 0.0960 | 0.0336 | [0.0196, 0.1848] | 0.0160 |  |
| REAL_ASK_edge0 | 25 | V2_EAST_1H_TO_WEST_FG | 1478 | 284.0 | 1194.0 | 116.00 | -25.000 | -1.0000 | -0.2155 | [-2.4769, 0.2184] | 0.1579 |  |
| REAL_ASK_edge0 | 100 | V2_EAST_1H_TO_WEST_FG | 1478 | 1300.0 | 178.0 | 591.11 | -64.110 | -0.6411 | -0.1085 | [-0.9144, -0.3517] | 0.0010 |  |
| SYNTH_edge2pp | 25 | V2_EAST_1H_TO_WEST_FG | 1478 | 939.3 | 538.7 | 407.96 | 1.587 | 0.0635 | 0.0039 | [-0.0700, 0.2453] | 0.5037 |  |
| SYNTH_edge4pp | 25 | V2_EAST_1H_TO_WEST_FG | 1478 | 1126.2 | 351.8 | 495.49 | 26.814 | 1.0726 | 0.0541 | [0.7187, 1.4859] | 0.0010 |  |
| REAL_ASK_edge0 | 25 | V2_NO_ROLLOVER | 1452 | 448.0 | 1004.0 | 175.00 | -25.000 | -1.0000 | -0.1429 | [-2.1337, 0.1052] | 0.0830 |  |
| REAL_ASK_edge0 | 100 | V2_NO_ROLLOVER | 1452 | 1328.0 | 124.0 | 597.94 | -43.940 | -0.4394 | -0.0735 | [-0.7894, -0.0657] | 0.0270 |  |
| SYNTH_edge2pp | 25 | V2_NO_ROLLOVER | 1452 | 908.5 | 543.5 | 391.38 | 2.625 | 0.1050 | 0.0067 | [-0.0555, 0.3086] | 0.2819 |  |
| SYNTH_edge4pp | 25 | V2_NO_ROLLOVER | 1452 | 1096.0 | 355.9 | 480.52 | 27.178 | 1.0871 | 0.0566 | [0.7167, 1.5078] | 0.0010 |  |
| REAL_ASK_edge0 | 25 | V3_EAST_1Q_TO_MID_TO_WEST | 1425 | 322.0 | 1103.0 | 161.99 | -24.990 | -0.9996 | -0.1543 | [-1.8549, -0.1552] | 0.0340 |  |
| REAL_ASK_edge0 | 100 | V3_EAST_1Q_TO_MID_TO_WEST | 1425 | 1393.0 | 32.0 | 720.98 | -42.980 | -0.4298 | -0.0596 | [-0.7659, -0.0443] | 0.0310 |  |
| SYNTH_edge2pp | 25 | V3_EAST_1Q_TO_MID_TO_WEST | 1425 | 1086.0 | 339.1 | 551.79 | -2.994 | -0.1198 | -0.0054 | [-0.4711, 0.2396] | 0.5427 |  |
| SYNTH_edge4pp | 25 | V3_EAST_1Q_TO_MID_TO_WEST | 1425 | 1277.4 | 147.6 | 655.36 | 21.235 | 0.8494 | 0.0324 | [0.6259, 1.0568] | 0.0010 |  |

Key velocity / decomposition comparisons vs controls (EV = total_profit/B0; positive delta means variant beats control):

| scenario | B0 | comparison | delta EV | 95% CI | p | q_bh | q_holm | 2*Delta_control | passes noise gate |
|---|---:|---|---:|---|---:|---:|---:|---:|---|
| REAL_ASK_edge0 | 25 | V1_EAST_FG_TO_WEST_FG vs V0_FG_SIMULTANEOUS | -0.0176 | [-0.4816, +0.4036] | 0.9465 | 1.0000 | 1.0000 | 0.1919 | False |
| REAL_ASK_edge0 | 25 | V2_EAST_1H_TO_WEST_FG vs V0_FG_SIMULTANEOUS | -0.0192 | [-0.8780, +0.8348] | 0.9825 | 1.0000 | 1.0000 | 0.1919 | False |
| REAL_ASK_edge0 | 25 | V3_EAST_1Q_TO_MID_TO_WEST vs V0_FG_SIMULTANEOUS | -0.0188 | [-0.2776, +0.2324] | 0.8886 | 1.0000 | 1.0000 | 0.1919 | False |
| REAL_ASK_edge0 | 25 | V1_FG_FORCED_1H_SETTLE vs V0_FG_SIMULTANEOUS | -0.0176 | [-0.4816, +0.4036] | 0.9465 | 1.0000 | 1.0000 | 0.1919 | False |
| REAL_ASK_edge0 | 25 | V2_NO_ROLLOVER vs V0_FG_SIMULTANEOUS | -0.0192 | [-0.7597, +0.8745] | 0.9335 | 1.0000 | 1.0000 | 0.1919 | False |
| REAL_ASK_edge0 | 25 | V1_FG_FORCED_1H_SETTLE vs V1_EAST_FG_TO_WEST_FG | +0.0000 | [+0.0000, +0.0000] | 1.0000 | 1.0000 | 1.0000 | 0.1159 | False |
| REAL_ASK_edge0 | 25 | V2_EAST_1H_TO_WEST_FG vs V2_NO_ROLLOVER | +0.0000 | [-0.5897, +0.5810] | 0.9775 | 1.0000 | 1.0000 | 0.4562 | False |
| REAL_ASK_edge0 | 100 | V1_EAST_FG_TO_WEST_FG vs V0_FG_SIMULTANEOUS | +0.2190 | [+0.1268, +0.3333] | 0.0010 | 0.0052 | 0.0840 | 0.0716 | True |
| REAL_ASK_edge0 | 100 | V2_EAST_1H_TO_WEST_FG vs V0_FG_SIMULTANEOUS | +0.0124 | [-0.3558, +0.3754] | 0.9405 | 1.0000 | 1.0000 | 0.0716 | False |
| REAL_ASK_edge0 | 100 | V3_EAST_1Q_TO_MID_TO_WEST vs V0_FG_SIMULTANEOUS | +0.2237 | [-0.1477, +0.6324] | 0.2979 | 0.6950 | 1.0000 | 0.0716 | True |
| REAL_ASK_edge0 | 100 | V1_FG_FORCED_1H_SETTLE vs V0_FG_SIMULTANEOUS | +0.2190 | [+0.1268, +0.3333] | 0.0010 | 0.0052 | 0.0840 | 0.0716 | True |
| REAL_ASK_edge0 | 100 | V2_NO_ROLLOVER vs V0_FG_SIMULTANEOUS | +0.2141 | [-0.2454, +0.6602] | 0.3598 | 0.8169 | 1.0000 | 0.0716 | True |
| REAL_ASK_edge0 | 100 | V1_FG_FORCED_1H_SETTLE vs V1_EAST_FG_TO_WEST_FG | +0.0000 | [+0.0000, +0.0000] | 1.0000 | 1.0000 | 1.0000 | 0.0565 | False |
| REAL_ASK_edge0 | 100 | V2_EAST_1H_TO_WEST_FG vs V2_NO_ROLLOVER | -0.2017 | [-0.3611, -0.0908] | 0.0010 | 0.0052 | 0.0840 | 0.1717 | False |
| SYNTH_edge2pp | 25 | V1_EAST_FG_TO_WEST_FG vs V0_FG_SIMULTANEOUS | +0.0060 | [-0.0704, +0.0896] | 0.8966 | 1.0000 | 1.0000 | 0.0296 | False |
| SYNTH_edge2pp | 25 | V2_EAST_1H_TO_WEST_FG vs V0_FG_SIMULTANEOUS | +0.0875 | [-0.0495, +0.2634] | 0.2899 | 0.6950 | 1.0000 | 0.0296 | True |
| SYNTH_edge2pp | 25 | V3_EAST_1Q_TO_MID_TO_WEST vs V0_FG_SIMULTANEOUS | -0.0958 | [-0.4710, +0.2753] | 0.6447 | 1.0000 | 1.0000 | 0.0296 | False |
| SYNTH_edge2pp | 25 | V1_FG_FORCED_1H_SETTLE vs V0_FG_SIMULTANEOUS | +0.0060 | [-0.0704, +0.0896] | 0.8966 | 1.0000 | 1.0000 | 0.0296 | False |
| SYNTH_edge2pp | 25 | V2_NO_ROLLOVER vs V0_FG_SIMULTANEOUS | +0.1290 | [-0.0251, +0.3132] | 0.1199 | 0.3358 | 1.0000 | 0.0296 | True |
| SYNTH_edge2pp | 25 | V1_FG_FORCED_1H_SETTLE vs V1_EAST_FG_TO_WEST_FG | +0.0000 | [+0.0000, +0.0000] | 1.0000 | 1.0000 | 1.0000 | 0.0305 | False |
| SYNTH_edge2pp | 25 | V2_EAST_1H_TO_WEST_FG vs V2_NO_ROLLOVER | -0.0415 | [-0.1057, +0.0186] | 0.1879 | 0.4642 | 1.0000 | 0.0792 | False |
| SYNTH_edge4pp | 25 | V1_EAST_FG_TO_WEST_FG vs V0_FG_SIMULTANEOUS | -0.0660 | [-0.1348, +0.0172] | 0.1069 | 0.3098 | 1.0000 | 0.0421 | False |
| SYNTH_edge4pp | 25 | V2_EAST_1H_TO_WEST_FG vs V0_FG_SIMULTANEOUS | +0.9106 | [+0.5617, +1.3091] | 0.0010 | 0.0052 | 0.0840 | 0.0421 | True |
| SYNTH_edge4pp | 25 | V3_EAST_1Q_TO_MID_TO_WEST vs V0_FG_SIMULTANEOUS | +0.6874 | [+0.4379, +0.9300] | 0.0010 | 0.0052 | 0.0840 | 0.0421 | True |
| SYNTH_edge4pp | 25 | V1_FG_FORCED_1H_SETTLE vs V0_FG_SIMULTANEOUS | -0.0660 | [-0.1348, +0.0172] | 0.1069 | 0.3098 | 1.0000 | 0.0421 | False |
| SYNTH_edge4pp | 25 | V2_NO_ROLLOVER vs V0_FG_SIMULTANEOUS | +0.9251 | [+0.5707, +1.3401] | 0.0010 | 0.0052 | 0.0840 | 0.0421 | True |
| SYNTH_edge4pp | 25 | V1_FG_FORCED_1H_SETTLE vs V1_EAST_FG_TO_WEST_FG | +0.0000 | [+0.0000, +0.0000] | 1.0000 | 1.0000 | 1.0000 | 0.0342 | False |
| SYNTH_edge4pp | 25 | V2_EAST_1H_TO_WEST_FG vs V2_NO_ROLLOVER | -0.0145 | [-0.0466, +0.0165] | 0.3878 | 0.8573 | 1.0000 | 0.1252 | False |

- Full comparison grid: comparisons=84, BH<=0.05=17, Holm<=0.05=0. Delta_control is the adapted XRES-033 start-date noise floor (95th pct of max-min daily EV spread across offsets, windows 3/5/7 on 18 dates); promotion requires `EV_variant - EV_control > 2*Delta_control` AND multiplicity pass.
- Reading the real-outcome gate passes: the relative-delta gate passes only at B0=100 for V1 vs V0 and V1_FG_FORCED_1H_SETTLE vs V0; both variants still lose money in absolute terms. V1 beats V0 because it excludes Mid FG legs (V1 has 136 legs vs V0 208); forcing East FG settlement to the 1H duration changes nothing (V1_FORCED == V1), so this is subset selection, not an early-settlement velocity lift. V2 rolling into West FG is significantly worse than V2_NO_ROLLOVER at B0=100 (-0.2017 EV), because West FG real-ask legs are negative-EV drags. SYNTH +2pp/+4pp gate passes are geometry-only and not real-edge evidence.

## 6) Multiplicity / power / TOO SHORT flags

- F1/F2 grid: n_tests=192, BH<=0.05=192, Holm<=0.05=0
- F3 taker arm grid: n_tests=168, BH<=0.05=14, Holm<=0.05=0
- Velocity grid: n_comparisons=84, BH<=0.05=17, Holm<=0.05=0
- F3 arms flagged TOO SHORT (n_days<14): 34 / 84. F3 has 18 ET dates; overall n_days>=14 meets minimum coverage, but sub-arms with few dates are explicitly flagged.

## 7) Verdict, confidence, and limitations

- **Verdict:** `ISOLATED BH-PASSING HIGH-PRICE TOTAL ARM; NO DEPLOYABLE EDGE (FAILS HOLM; DEPTH/MAKER UNTESTABLE; REAL VELOCITY LOSES)`
- **Summary:** F1/F2 confirms the variance-scaling gap is large in model space and BH-significant (Holm fails); in F3 real-ask taker arms 14 arm-cluster tests across 7 arms pass BH<=0.05: 6 positive-ROI arms are all the same isolated z=-1.5 high-price total cluster (n=83 trades, ROI=0.09304932735426007, BH q=0.013, Holm q=0.168) and 1 arm is negative-ROI; 6 arms have both gid/date 95% CI > 0. REAL velocity comparisons passing noise+multiplicity gate = 2 (relative delta >0 with both variants still negative absolute EV; V1/FORCED beat V0 by avoiding Mid FG drag, while V1_FORCED exactly equals V1); every REAL velocity cell loses money (best profit/B0=-0.4298), and V2 rolling into West FG is worse than V2_NO_ROLLOVER (-0.2017 EV at B0=100). SYNTH +2pp/+4pp promotions are geometry-only. Broad real-ask monetization is not established; the isolated high-price arm is short-panel/Holm-fragile, high-price/capital-intensive, and depth/maker-unverified.
- **Confidence:** Model-space variance-scaling recalibration: moderate-high (replicates FBQ-494 F1/F2; F1/F2 gap deterministic/BH-only, Holm fails). Broad real-ask taker monetization: NO, moderate-high confidence (most arms negative/fail full grid; 18 dates, low power). Isolated z=-1.5 high-price total arm: low-moderate (BH q=0.013 and both cluster CIs >0, but Holm q=0.168, only 83 trades/15 dates, mostly 1H/1Q totals at ask ~0.85, no depth/maker data, one small-ask outlier contributes materially). Liquidity/depth: low-moderate (period has no size and one snapshot; 28/236 FG closing legs stale/14 games). Correlation/variance decomposition: moderate (F3 n=118 games; hist 1H limited to 2025-26; ERC weights shift only ~1-2pp and do not reduce variance vs equal-weight by much). Velocity geometry: moderate for synthetic stress, low for profit claims (short panel, FG settlement assumed, stale/wide FG excluded).

### Limitations / honest nulls
- F3 window has only 18 ET dates (>=14 minimum but short for tail/velocity claims); sub-arms with <14 dates are flagged TOO SHORT.
- Period snapshots have no depth/size and one quote per ticker at tip-2h; the liquidity audit measures top-of-book spread only, not executable depth or quote path.
- 1H historical F1/F2 is not estimable because 2023-24 and 2024-25 1H team scores are absent locally; 1H correlation uses only 2025-26 hist plus F3 games.
- FG settlement in velocity simulation is assumed tip+2.5h (documented) because actual FG settlement timestamps are not in the closing panel; period settlement uses actual close_ts.
- Maker ROI is not measurable: shadow_sim.parquet has zero overlap with NBA 1Q/1H/FG game markets; no maker claim is made.
- Velocity bootstrap resamples daily P&L ledgers on shared date index paths rather than re-solving the cash controller on every resampled path; paired deltas use shared paths but pathwise cash constraints are approximated.
- Synthetic +2pp/+4pp scenarios are geometry/EV-conservation stress tests only, averaged over 20 seeded Bernoulli draws; they are NOT realized edge claims.
- Full-grid BH/Holm covers all requested grids; p-value resolution is limited by B=2000 and 18 date clusters.

### Artifacts
- Script: `slq059_fbq494_nba_1q_1h_variance_scaling_alt_ladder_correlation_early_settlement_velocity.py`; JSON: `slq059_fbq494_nba_1q_1h_variance_scaling_alt_ladder_correlation_early_settlement_velocity.json`; MD: `slq059_fbq494_nba_1q_1h_variance_scaling_alt_ladder_correlation_early_settlement_velocity.md`; cached panels under `research/freebuff_runs/slq059_work/`.
