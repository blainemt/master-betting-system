# FBQ-948: NHL back-to-back SOG unders: does the residual exist at opening prices or only at closing prices?

Run date: 2026-12-29. Research only: no bets, no RFQs/trading APIs, no DB writes, no secrets, no live edits, no git push. All new files are inside `research/freebuff_runs/`.

**Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`; confidence: moderate). **Dec-2026 Kalshi SOG F3: INCONCLUSIVE** (no Kalshi NHL SOG series exists; KXNHLPTS is a points market).

## 0. Bottom line (strongest counterargument first)

1. **Strongest counterargument:** the market may already price back-to-back fatigue at the opening quote, and the fee+spread wedge may exceed any remaining timing residual. The open executable cell is also small: only 29 B2B under bets over 14 ET dates with nbooks>=2 and cross_spread<=0.05 (need n>=50 and >=15 dates for EDGE).

2. **Primary timing test P1 (preregistered):** on the matched same-line consensus panel (n=149 B2B player-games, 20 games, 20 ET dates; seasons 2024-25..2026-27), the B2B under residual is 0.0792 at open and 0.0827 at close; D = open minus close = -0.0036 (game CI [-0.0072, +0.0009], ET-date CI [-0.0075, +0.0009]; p game/date = 0.948/0.926; non-B2B price-matched placebo p=0.998). Positive D means open under residual exceeds close, i.e. p_under_close > p_under_open.

3. **Residual levels by stage (B2B, nbooks>=2 consensus panel):** open residual 0.0792 (n=149, CI game [+0.0113, +0.1466]), mid 0.0797 (n=149), close 0.0827 (n=149); B2B minus non-B2B residual at open/mid/close = open 0.0410, mid 0.0466, close 0.0443.

4. **Executable ROI (exact taker fee, nbooks>=2, cross_spread<=0.05):** open B2B under ROI +4.02% (n=29, 14 dates; game CI [-25.45%, +32.99%], date CI [-25.96%, +33.84%]; placebo p=0.429); mid +12.74% (n=81); close +3.02% (n=96).

5. **Why it missed and next branches:** the B2B under residual is already present at opening quotes and does not shrink toward close (D open-minus-close = -0.0036), and the executable open cell is underpowered; the opening quotes cover only 100 of 389 events (1,124 matched player-games, 2024-25..2026-27; 2023-24 has no open snapshots), and no Kalshi NHL SOG market exists. Next branches: (i) collect/provide a longer opening-to-close real-vig panel with >=50 eligible B2B bets over >=15 dates and an executable Kalshi/other SOG market; (ii) test timing of fatigue with a maker-fill adverse-selection simulation on a real SOG shadow/quote panel once available (no maker claim here).

## 1. Data verification and guardrails

| Input | Verified content / use |
|---|---|
| `data/odds_hist.db?mode=ro` (`player_shots_on_goal`) | raw=41796, valid=41796, events=389, players=542, books=12, ET dates 2023-10-10..2026-10-20; snapshot hours quantiles [0.09, 0.15611111111111112, 0.3061111111111111, 6.073333333333333, 24.073333333333334]. Real-vig de-vig only; translated_main_fair used=0. |
| Triple-snapshot events (open/mid/close) | events=100, rows=17589, player-games=1610, events by season {'2024-25': 22, '2025-26': 38, '2026-27': 40}, stage rows {'open': 2421, 'mid': 7364, 'close': 7804}. Only 100/389 events have open+close snapshots. |
| Matched open+close panel | player-games=1124, events=100, games=100, ET dates=74, seasons {'2024-25': 281, '2025-26': 494, '2026-27': 349}, B2B {'0': 907, '1': 217}; same main line open=close fraction 0.932; ET date odds vs fs match 1.0000; B2B fs vs schedule agree 1.0000; integer-line pushes excluded=0. |
| Primary panel (same line, nbooks>=2 open+close) | n=611, B2B n=149, B2B games=20, B2B dates=20, seasons {'2024-25': 150, '2025-26': 397, '2026-27': 64}. |
| Opening eligibility | open nbooks>=2 n=633; open nbooks>=2 & cross_spread<=0.05 n=126 (B2B n=29, dates=14); close eligible B2B n=137, dates=26. |
| `nhl_games.parquet` (local verified full table) | rows=4547, team-games=9094, dates 2023-10-10..2026-12-26; start_utc non-null=493 with ET date match 1.0000; `research/feature_mart/pbp/nhl_games.parquet` only 21 rows over ['2026-03-28', '2026-03-29'], so full local table used. |
| `nhl_box_history.parquet` + batch19 box | {'box_rows': 163637, 'box_dates_min': '2023-10-10', 'box_dates_max': '2026-12-26'} |
| `fs_nhl_contracts_features.parquet` | modal SOG rows=5996; outcomes and prior features joined on event_id/player. |

**Guardrails:** `translated_main_fair` used=0; historical prices are real-vig consensus/book quotes from read-only `data/odds_hist.db`; exact taker fee `ceil(7*p*(1-p)*100)/100`; spread<=0.05 for ROI cells; DNP/void/unmatched excluded; UTC timestamps converted to America/New_York ET `date_et` before joins; strict walk-forward season folds with zero game overlap; no Nov 28-29 fitting; no maker-ROI claim; no DB writes; no secrets/bets/APIs; no tracked report overwritten.

## 2. Primary timing test and residual levels

Primary P1: same-line, nbooks>=2 open+close, B2B, pooled 2024-25..2026-27. Under residual = mean(y_under - p_under_market), positive = unders underpriced. Timing contrast D = open residual minus close residual.

| Test | n | dates | games | mean open resid | mean close resid | D (open-close) | CI game | CI date | p game | p date |
|---|---|---|---|---|---|---|---|---|---|---|
| P1 B2B open minus close | 149 | 20 | 20 | 0.0792 | 0.0827 | -0.0036 | [-0.0072, +0.0009] | [-0.0075, +0.0009] | 0.948 | 0.926 |

| Stage | B2B n | dates | B2B under residual | CI game | CI date | p game/date | over residual | nonB2B residual | B2B minus nonB2B |
|---|---|---|---|---|---|---|---|---|---|
| open | 149 | 20 | 0.0792 | [+0.0113, +0.1466] | [+0.0051, +0.1500] | 0.012/0.018 | -0.0792 | 0.0382 | 0.0410 |
| mid | 149 | 20 | 0.0797 | [+0.0061, +0.1469] | [+0.0074, +0.1514] | 0.017/0.020 | -0.0797 | 0.0331 | 0.0466 |
| close | 149 | 20 | 0.0827 | [+0.0130, +0.1517] | [+0.0110, +0.1515] | 0.014/0.012 | -0.0827 | 0.0384 | 0.0443 |

| Timing contrast | B2B n | dates | mean diff residual | CI game | CI date | p game/date | nonB2B mean diff | nonB2B p game/date |
|---|---|---|---|---|---|---|---|---|
| open_minus_close | 149 | 20 | -0.0036 | [-0.0076, +0.0016] | [-0.0074, +0.0010] | 0.926/0.933 | -0.0003 | 0.611/0.569 |
| open_minus_mid | 149 | 20 | -0.0005 | [-0.0031, +0.0021] | [-0.0032, +0.0022] | 0.667/0.683 | 0.0012 | 0.128/0.113 |
| mid_minus_close | 149 | 20 | -0.0030 | [-0.0061, +0.0002] | [-0.0060, +0.0002] | 0.964/0.966 | -0.0015 | 0.995/0.994 |

Price-matched non-B2B placebo timing contrast: mean D=-0.0002, permutation p=0.998 (n_perm=500).

Season-by-season B2B residual and open-close timing:

| Season | Stage | n | dates | under residual | CI game | p game/date |
|---|---|---|---|---|---|---|
| 2024-25 | open B2B | 16 | 3 | -0.1876 | [-0.3168, -0.0048] | 1.000/1.000 |
| 2024-25 | mid B2B | 16 | 3 | -0.1861 | [-0.3272, -0.0045] | 1.000/1.000 |
| 2024-25 | close B2B | 16 | 3 | -0.1896 | [-0.3362, -0.0050] | 1.000/1.000 |
| 2025-26 | open B2B | 121 | 15 | 0.0984 | [+0.0333, +0.1680] | 0.006/0.004 |
| 2025-26 | mid B2B | 121 | 15 | 0.0993 | [+0.0233, +0.1705] | 0.004/0.001 |
| 2025-26 | close B2B | 121 | 15 | 0.1037 | [+0.0297, +0.1694] | 0.005/0.003 |
| 2026-27 | open B2B | 12 | 2 | 0.2410 | [+0.1789, +0.3032] | 0.001/0.001 |
| 2026-27 | mid B2B | 12 | 2 | 0.2360 | [+0.1757, +0.2963] | 0.001/0.001 |
| 2026-27 | close B2B | 12 | 2 | 0.2344 | [+0.1704, +0.2983] | 0.001/0.001 |

| Season | Open-close B2B D | n | CI game | CI date | p game/date |
|---|---|---|---|---|---|
| 2024-25 | 0.0020 | 16 | [-0.0132, +0.0194] | [-0.0132, +0.0194] | 0.365/0.360 |
| 2025-26 | -0.0053 | 121 | [-0.0091, -0.0006] | [-0.0091, -0.0003] | 0.985/0.981 |
| 2026-27 | 0.0067 | 12 | [+0.0048, +0.0085] | [+0.0048, +0.0085] | 0.001/0.001 |

Spread<=0.05 subset robustness (nbooks>=2 and cross_spread<=0.05 both stages): open B2B residual 0.0423 (n=22); mid B2B residual 0.0402 (n=22); close B2B residual 0.0391 (n=22); open-close D 0.0032 (n=22).

## 3. Line-change vs price-change decomposition

Across all 1124 matched open+close player-games, main line changed in 6.8% (76) of rows. Primary test restricts to same-line pairs to isolate price timing; line-change rows are decomposed below.

| Subset | n | B2B n | line change mean | open B2B residual | close B2B residual |
|---|---|---|---|---|---|
| same_line | 1048 | 201 | 0.000 | 0.0565 | 0.0590 |
| line_change | 76 | 16 | -0.053 | 0.1116 | 0.1370 |

On same-line pairs the outcome cancels and open-minus-close residual equals mean(p_under_close - p_under_open). Line moves are mostly 1.5<->2.5 changes at thinly quoted open snapshots.

## 4. Executable ROI cells (real prices, exact ceil taker fee, spread<=0.05)

| Stage | Side | n | dates | games | hit under | mean ask | ROI pre-fee | ROI post-fee | CI game | CI date | p game/date | placebo p ROI |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| open | under B2B | 29 | 14 | 14 | 0.517 | 0.477 | +8.38% | +4.02% | [-25.45%, +32.99%] | [-25.96%, +33.84%] | 0.366/0.380 | 0.429 |
| open | under nonB2B | 93 | 26 | 27 | 0.409 | 0.513 | -20.28% | -23.27% | [-41.26%, -5.09%] | [-43.58%, -3.44%] | 0.996/0.991 | - |
| mid | under B2B | 81 | 19 | 19 | 0.593 | 0.506 | +17.20% | +12.74% | [-9.14%, +31.99%] | [-7.67%, +33.33%] | 0.125/0.125 | 0.124 |
| mid | under nonB2B | 289 | 46 | 47 | 0.533 | 0.515 | +3.55% | -0.33% | [-10.07%, +9.95%] | [-10.03%, +9.00%] | 0.528/0.558 | - |
| close | under B2B | 96 | 18 | 18 | 0.542 | 0.506 | +7.09% | +3.02% | [-14.82%, +19.03%] | [-14.20%, +18.53%] | 0.386/0.352 | 0.389 |
| close | under nonB2B | 305 | 46 | 47 | 0.528 | 0.513 | +2.94% | -0.92% | [-10.81%, +9.87%] | [-9.75%, +8.25%] | 0.580/0.568 | - |

Season executable B2B under ROI:

| Season | Stage | n | dates | ROI post-fee | CI game | CI date | p game/date |
|---|---|---|---|---|---|---|---|
| 2024-25 | open | 5 | 2 | -60.20% | [-100.00%, -51.58%] | [-100.00%, -51.58%] | 1.000/1.000 |
| 2024-25 | mid | 9 | 2 | -57.85% | [-64.58%, -47.98%] | [-64.58%, -47.98%] | 1.000/1.000 |
| 2024-25 | close | 6 | 2 | -100.00% | [-100.00%, -100.00%] | [-100.00%, -100.00%] | 1.000/1.000 |
| 2025-26 | open | 18 | 10 | +4.34% | [-26.45%, +32.94%] | [-29.57%, +32.58%] | 0.377/0.385 |
| 2025-26 | mid | 62 | 15 | +17.17% | [-3.35%, +39.76%] | [-3.64%, +38.62%] | 0.054/0.052 |
| 2025-26 | close | 80 | 14 | +4.66% | [-10.33%, +20.41%] | [-11.08%, +20.91%] | 0.285/0.279 |
| 2026-27 | open | 6 | 2 | +52.36% | [+35.93%, +86.08%] | [+35.93%, +86.08%] | 0.001/0.001 |
| 2026-27 | mid | 10 | 2 | +48.15% | [+43.55%, +53.06%] | [+43.55%, +53.06%] | 0.001/0.001 |
| 2026-27 | close | 10 | 2 | +48.33% | [+46.93%, +50.71%] | [+46.93%, +50.71%] | 0.001/0.001 |

**Gate checks for EDGE:** roi_positive=True, ci_game_lb_positive=False, ci_date_lb_positive=False, bh_q_le_005=False, holm_q_le_005=False, n_ge_50=False, dates_ge_15=False, season_direction_consistent=False, beats_b1_close_brier_logloss=False, beats_kalshi_mid_brier_logloss=False, no_kalshi_sog_series=True, f3_sog_inconclusive=True. **Primary panel adequate (n>=50, dates>=15): True.**

## 5. Opposite-side alternative (over)

Preregistered opposite-side test: over residual = -under residual. B2B open over residual=-0.0792, close=-0.0827; open-minus-close over timing contrast=0.0036 (same magnitude, opposite sign of P1). No positive over-side edge is claimed.

## 6. Feature discovery (WF OOS, all candidates in BH/Holm)

Strict season walk-forward on close-consensus SOG panel: OOS n=4367, dates=202, games=284; folds {'2024-25': {'train_n': 1522, 'test_n': 1373, 'train_seasons': ['2023-24'], 'success': True}, '2025-26': {'train_n': 2895, 'test_n': 1361, 'train_seasons': ['2023-24', '2024-25'], 'success': True}, '2026-27': {'train_n': 4256, 'test_n': 1633, 'train_seasons': ['2023-24', '2024-25', '2025-26'], 'success': True}}. Market close Brier=0.2466, logloss=0.6863; M_CTRL Brier=0.2468, logloss=0.6867.

| Candidate | n | dBrier vs ctrl | CI game | p game/date | dLogloss vs ctrl | CI game | p game/date |
|---|---|---|---|---|---|---|---|
| C1_mkt_p_dispersion | 4367 | -0.00010 | [-0.00032, +0.00009] | 0.845/0.812 | -0.00022 | [-0.00064, +0.00020] | 0.849/0.828 |
| C2_mkt_nbooks | 4367 | -0.00008 | [-0.00039, +0.00022] | 0.707/0.740 | -0.00017 | [-0.00076, +0.00044] | 0.733/0.731 |
| C3_mkt_vig | 4367 | -0.00004 | [-0.00040, +0.00032] | 0.594/0.598 | -0.00008 | [-0.00080, +0.00060] | 0.565/0.633 |
| C4_sched_games_6d | 4367 | -0.00018 | [-0.00061, +0.00022] | 0.798/0.815 | -0.00040 | [-0.00121, +0.00049] | 0.830/0.849 |
| C5_player_sog_std10 | 4367 | -0.00003 | [-0.00017, +0.00010] | 0.690/0.693 | -0.00007 | [-0.00034, +0.00019] | 0.709/0.726 |
| C6_player_sog_trend_5v20 | 4367 | +0.00003 | [-0.00002, +0.00008] | 0.127/0.074 | +0.00006 | [-0.00004, +0.00017] | 0.116/0.084 |

All six candidate variables are included in the global multiplicity ledger; none is promoted unless BH and Holm q<=0.05.

## 7. Dec-2026 Kalshi F3 audit

- **Coverage audit:** quote_time_log files=605, rows=3482394, snapshots=605, distinct tickers=79614, snapshot ET dates=24 (2026-12-03..2026-12-29); results rows=35508 (finalized=35005); joined finalized tickers=34816 over 23 ET dates (2026-12-03..2026-12-28); full F3 coverage gate=True.

- **Kalshi NHL series in quote_time_log:** ['KXNHLGAME', 'KXNHLPTS', 'KXNHLSPREAD', 'KXNHLTOTAL']; SOG/SHOT series found=[]; results NHL series={'KXNHLPTS': 2768}; SOG-result tickers=0. Canonical FBQ-911 Design B folds are present (3 folds). **SOG F3 status: INCONCLUSIVE_NO_KALSHI_SOG_SERIES** (no executable Kalshi SOG market; no synthetic prices substituted).

## 8. Multiplicity, verdict, artifacts, guardrails

- **Multiplicity:** 73 tests in ledger (conservative p = max game/date p); BH q<=0.05 count=11, Holm q<=0.05 count=0, min BH q=0.0104, min Holm q=0.0729, min p=0.0010.

- **Verdict:** NO EDGE (EDGE=False, DEPLOYABLE_FIX=False; confidence moderate). F3 SOG: INCONCLUSIVE_NO_KALSHI_SOG_SERIES.

- **Why no EDGE:** the B2B under residual is already positive at the opening quote and does not increase toward close (P1 D=-0.0036, CIs span 0, p game/date 0.948/0.926); the opening executable B2B under cell has n=29 over 14 ET dates (below n>=50 and dates>=15) with ROI CI spanning 0; Holm q<=0.05 count=0; and no Kalshi SOG market exists for F3.

- **Artifacts:** `research/freebuff_runs/fbq948_env_nhl_b2b_sog_open_to_close_timing.py`, `.json`, `.md`, `fbq948_preregistration.json`; preds CSV kept=False (verdict not EDGE/DEPLOYABLE FIX); no intermediate raw prediction dumps written/kept; no tracked report overwritten; MASTER_FINDINGS appended only; read-only inputs; no bets/APIs/secrets/live edits/git push.

- **Next branches:** (i) extend the real-vig open-to-close SOG panel to >=50 eligible B2B bets over >=15 ET dates and add an executable Kalshi/other SOG market with full F3 coverage; (ii) test B2B timing with fill-conditional maker simulation once a real SOG shadow/quote panel exists (no maker claim in this study).
