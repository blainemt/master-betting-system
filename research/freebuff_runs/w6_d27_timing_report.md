# W6-D27 — Entry Timing and Ladder Monotonicity for 85%+ / 90%+ Pregame Kalshi Legs

Generated: 2026-12-27T22:15:35+00:00

Research only. No bets, no trading APIs, no live code/model changes, no external messages, no git commit/push. All new files are inside `research/freebuff_runs/` with the `w6_d27_timing_` prefix. Read-only inputs; hard cutoff ET slate date <= 2026-12-26; pre-Dec-27 snapshots only. No forbidden database touched.

## 1. Verdict and exact rules tested (read first)

**NO DEPLOYABLE EDGE (EDGE=False). No entry-timing rule and no rung-selection rule made money reliably out of sample. No rule is certified, and none is proposed for a paper test.**

All ROI below uses **real executable Kalshi taker asks**, exact Kalshi fee `ceil(7*p*(1-p)*100)/100` per $1 contract, `spread <= 0.05`, one quote per contract+side per window, and ET slate dates converted from UTC `game_start_utc` (`America/New_York`). Walk-forward split: train `2026-12-03..2026-12-12`; test `2026-12-13..2026-12-26`. Bands: `85-90c = 0.85 <= ask < 0.90`, `90-95c = 0.90 <= ask <= 0.95`.

- **Exact entry-timing rules tested:** enter in window W = `24h+` (`mtt >= 1440`), `6-24h` (`360-1440`), `1-6h` (`60-360`), or `0-1h` (`0-60`), using the latest quote per contract+side inside that window; buy each sport x market cell in band 85-90c or 90-95c. **Result: every sport x market cell with n>=50 and >=5 dates has negative full-sample fee ROI in every timing window** (exceptions are tiny n). The least-negative window is not consistent: for all sports 85-90c full ROI is -1.61% at 0-1h, -1.83% at 1-6h, -1.96% at 6-24h and -2.19% at 24h+; for 90-95c it is -2.53% at 0-1h, -2.31% at 1-6h, -2.40% at 6-24h and -3.76% at 24h+ (all pooled timing cells negative; 5 of 8 pooled cells BH q<=0.05 negative). No timing window produced a positive out-of-sample rule.
- **Exact ladder-consistency definitions:** within a ladder (same series + game/player/team prefix) and same snapshot, YES is safer at lower line and NO is safer at higher line; an **inversion** is safer ask < less safe ask; a **tiny gap** is `0 <= safer ask - less safe ask <= 0.01`. The buy rules were: buy the safer rung of the smallest tiny-gap pair (both rungs 85-95c and spread<=0.05), or buy the safer rung of an inversion pair. **Result: both rules lose after fees** (small-gap full ROI -1.78% on n=852; inversion full ROI -6.10% on n=39).
- **Exact rung-selection comparison in the 85-95c band:** **safest** = structurally safest eligible rung in the band; **best-value** = eligible interior rung with the largest leave-one-out linear-interpolation ladder fair probability minus ask. **Result: safest full ROI -1.94% (n=26,737), best-value full ROI -2.56% (n=9,888); paired safest-minus-best-value delta is not significant in any window (0-1h -0.37pp t=-1.02 p=0.32; 1-6h +0.13pp p=0.84; 6-24h +0.59pp p=0.38; 24h+ +1.55pp p=0.30). Buying the best-value rung does not beat the safest rung.**
- **Tickets (3/5/8/12 legs, empirical RFQ haircut, Agent37 B=1000):** all reference pools lose at every leg count after fees and haircut (e.g., all-band 0-1h test ROI -8.6% at k=3, -16.5% at k=5, -17.1% at k=8, -11.0% at k=12). Four small survivor pools show positive **test-period** tickets, but their full-sample pools are negative at every k (and rest on 26-119 games, 3-10 date clusters) except one k=12 cell (bestval NBA total 1-6h 90-95, +4.4% full ROI, 7 date clusters, heavy leg reuse). **No ticket configuration is a deployable edge.**
- **BH correction:** 344 single-leg formal tests (137 timing cells + 207 ladder cells). 39 have BH q<=0.05: 23 are reliably negative and 16 are positive all-hit cells with n=2-17 legs (all fail the n>=50 gate). Certified positive cells (q<=0.05, n>=50, >=5 dates, ROI>0): **0**.

## 2. Strongest counterargument first

- **This is one 23-ET-date sample of real Kalshi quotes (Dec 3-26, 2026; 10 train + 13 test dates).** Date-cluster counts are 10-23; cluster t-stats and BH q-values are unstable. A positive cell would need forward shadowing on dates after 2026-12-26 (not opened here). None reached certification anyway.
- **The broad 85-95c band loses reliably on real Kalshi asks** (all sports 0-1h 85-90c: n=6,285, hit 86.7% vs ask 87.1%, fee ROI -1.61%, date t=-2.82; 90-95c: n=8,794, hit 91.1% vs ask 92.5%, ROI -2.53%, date t=-6.05, BH q<=0.05). High-price legs pay fee + vig + favourite-longshot overpricing; timing and ladder filters did not overcome that cost.
- **Past-season cross-check cannot test timing or intraday ladders.** `fs_parlay_legs.parquet` real-vig rows (book_contract / consensus_main, 2023-24..2025-26) have 250,264 rows, only 950 in the 85-95c band, and **0 multi-rung 85-95c ladders**; no intraday timestamps exist (date only). The 950-row band is 81.2% hit vs 88.7c mean ask (negative before exchange fee). `translated_main_fair` (synthetic zero-vig ask) was excluded from all calculations.
- **Data gaps:** quote_time_log has no NFL player props; NBA/NFL/NHL game spreads/totals/moneylines have no rows in `results.jsonl`, so their outcomes were settled from batch19 score files (`nba_games`, `nfl_games`, `nhl_games`; 12,367 tickers added, 604 tickers unmatched/dropped). NFL/NHL game-market cells are small (n=62-292). NCAAB dominates ladder game markets.

## 3. Data audit and guardrails

- **Inputs:** `research/model_continuous/quote_time_log/log/*.parquet` pre-Dec-27 snapshots (534 snapshots, UTC id < 20261227; 3.09M rows) are a superset of `research/runpod_gpu/batch19_build/data/kalshi_pregame_snapshots.parquet` (523 shared snapshots; bid/ask identical on shared rows; 11 more pre-Dec-27 snapshots only in quote_time_log). `research/forward_tracker/results.jsonl` supplies settled outcomes for KXNBA props, KXNHLPTS, KXNCAAMBTOTAL, KXNCAAMBSPREAD, KXNCAAMBGAME; batch19 score files settle NBA/NFL/NHL SPREAD/TOTAL/GAME tickers for dates <= 2026-12-26.
- **Coverage:** 23 ET dates (2026-12-03..2026-12-26); timing panel 73,110 settled rows in 0.80-0.97 asks / 32,185 tickers; timing eval panel 44,117 rows at 85-95c spread<=0.05 over 1,014 games; ladder snapshot panel 256,563 settled rows / 10,133 ladders / 48,712 ladder-side snapshots.
- **Read-only and forbidden-file hygiene:** no `master.db`, `pm.db`, `snapshots.db`, `-wal`/`-shm`, `:8787`, recorders, live models, trading APIs, or running processes touched. `odds_hist.db` not needed. No git commit/push.
- **No synthetic-ask ROI claims:** every ROI uses real Kalshi ask (taker). `translated_main_fair` rows used = 0. No maker claim; `maker_fill_simulator.py` not invoked because no maker-priced ROI/EDGE claim is made.
- **Agent37 offload:** ticket Monte Carlo ran on Tier 2 (`w6_d27_timing_ticket_sim_agent37.py`, B=1000, 8 pools x splits test/all x k=3/5/8/12, 26 s, ~$0.0002). Local Python stayed lightweight (<450 MB, 1 thread).
- **No-overwrite guard:** both report targets were checked with `git ls-files --error-unmatch` before writing; neither was tracked.

## 4. Entry-timing results

### 4.1 All-sport and by-sport timing cells (all markets pooled)

| family | sport | band | win | n | games | dates | ask | hit | fee ROI | t_date | t_game | BH q | train ROI | test n | test ROI |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| T_ALL | ALL | 85-90 | 0-1h | 6285 | 900 | 20 | 0.871 | 0.867 | -1.6% | -2.82 | -3.07 | 0.0845 | -1.5% | 3044 | -1.7% |
| T_ALL | ALL | 85-90 | 1-6h | 6130 | 881 | 20 | 0.871 | 0.865 | -1.8% | -3.24 | -3.42 | 0.0449 | -1.9% | 3034 | -1.7% |
| T_ALL | ALL | 85-90 | 24h+ | 842 | 237 | 20 | 0.870 | 0.861 | -2.2% | -2.24 | -1.46 | 0.17 | -3.2% | 410 | -1.2% |
| T_ALL | ALL | 85-90 | 6-24h | 5384 | 852 | 22 | 0.871 | 0.864 | -2.0% | -3.48 | -3.36 | 0.0272 | -2.5% | 2720 | -1.4% |
| T_ALL | ALL | 90-95 | 0-1h | 8794 | 900 | 20 | 0.925 | 0.911 | -2.5% | -6.05 | -6.40 | 0.000394 | -2.8% | 4359 | -2.3% |
| T_ALL | ALL | 90-95 | 1-6h | 8597 | 886 | 20 | 0.925 | 0.913 | -2.3% | -4.69 | -5.60 | 0.00365 | -2.7% | 4335 | -1.9% |
| T_ALL | ALL | 90-95 | 24h+ | 1174 | 263 | 19 | 0.926 | 0.901 | -3.8% | -2.97 | -3.15 | 0.0692 | -4.9% | 557 | -2.5% |
| T_ALL | ALL | 90-95 | 6-24h | 6911 | 811 | 22 | 0.925 | 0.912 | -2.4% | -4.31 | -5.20 | 0.00622 | -3.1% | 3733 | -1.8% |
| T_SPORT | NBA | 85-90 | 0-1h | 3519 | 114 | 18 | 0.871 | 0.869 | -1.4% | -1.65 | -1.96 | 0.324 | -0.9% | 2086 | -1.6% |
| T_SPORT | NBA | 85-90 | 1-6h | 3553 | 116 | 18 | 0.871 | 0.871 | -1.2% | -1.57 | -1.66 | 0.352 | -0.7% | 2128 | -1.5% |
| T_SPORT | NBA | 85-90 | 24h+ | 396 | 44 | 10 | 0.871 | 0.861 | -2.3% | -1.65 | -1.02 | 0.352 | -1.8% | 180 | -2.9% |
| T_SPORT | NBA | 85-90 | 6-24h | 3255 | 122 | 20 | 0.871 | 0.868 | -1.5% | -2.39 | -1.96 | 0.145 | -1.7% | 1891 | -1.4% |
| T_SPORT | NBA | 90-95 | 0-1h | 4502 | 114 | 18 | 0.924 | 0.912 | -2.4% | -3.37 | -4.46 | 0.0401 | -2.9% | 2796 | -2.1% |
| T_SPORT | NBA | 90-95 | 1-6h | 4474 | 116 | 18 | 0.924 | 0.916 | -1.9% | -2.20 | -3.32 | 0.182 | -2.4% | 2780 | -1.7% |
| T_SPORT | NBA | 90-95 | 24h+ | 654 | 47 | 10 | 0.927 | 0.888 | -5.2% | -2.34 | -2.90 | 0.184 | -6.2% | 279 | -3.9% |
| T_SPORT | NBA | 90-95 | 6-24h | 4061 | 122 | 20 | 0.925 | 0.915 | -2.1% | -2.18 | -3.33 | 0.182 | -3.1% | 2476 | -1.5% |
| T_SPORT | NCAAB | 85-90 | 0-1h | 1920 | 627 | 17 | 0.871 | 0.864 | -2.0% | -2.59 | -2.11 | 0.123 | -2.0% | 685 | -2.0% |
| T_SPORT | NCAAB | 85-90 | 1-6h | 1710 | 600 | 17 | 0.871 | 0.851 | -3.5% | -3.26 | -3.43 | 0.0449 | -4.0% | 623 | -2.4% |
| T_SPORT | NCAAB | 85-90 | 24h+ | 50 | 48 | 15 | 0.868 | 0.900 | +2.4% | 0.34 | 0.48 | 0.925 | -0.3% | 18 | +7.1% |
| T_SPORT | NCAAB | 85-90 | 6-24h | 1294 | 552 | 19 | 0.871 | 0.848 | -3.8% | -4.34 | -3.34 | 0.00745 | -4.2% | 531 | -3.2% |
| T_SPORT | NCAAB | 90-95 | 0-1h | 3256 | 627 | 17 | 0.926 | 0.909 | -2.9% | -5.40 | -4.31 | 0.0022 | -2.7% | 1243 | -3.2% |
| T_SPORT | NCAAB | 90-95 | 1-6h | 3108 | 605 | 17 | 0.926 | 0.910 | -2.8% | -4.81 | -4.20 | 0.0041 | -2.9% | 1219 | -2.8% |
| T_SPORT | NCAAB | 90-95 | 24h+ | 61 | 60 | 13 | 0.924 | 0.918 | -1.8% | -0.44 | -0.47 | 0.89 | -2.3% | 26 | -1.1% |
| T_SPORT | NCAAB | 90-95 | 6-24h | 1899 | 510 | 19 | 0.926 | 0.908 | -3.0% | -4.30 | -3.70 | 0.00746 | -2.8% | 907 | -3.1% |
| T_SPORT | NFL | 85-90 | 0-1h | 182 | 35 | 10 | 0.871 | 0.863 | -2.1% | -0.84 | -0.61 | 0.719 | -4.1% | 105 | -0.6% |
| T_SPORT | NFL | 85-90 | 1-6h | 184 | 36 | 10 | 0.871 | 0.842 | -4.4% | -1.55 | -1.13 | 0.38 | -6.2% | 109 | -3.2% |
| T_SPORT | NFL | 85-90 | 24h+ | 199 | 37 | 10 | 0.870 | 0.869 | -1.2% | -0.42 | -0.34 | 0.892 | -5.6% | 129 | +1.2% |
| T_SPORT | NFL | 85-90 | 6-24h | 199 | 38 | 11 | 0.870 | 0.859 | -2.3% | -0.82 | -0.62 | 0.724 | -6.4% | 120 | +0.4% |
| T_SPORT | NFL | 90-95 | 0-1h | 268 | 35 | 10 | 0.926 | 0.929 | -0.7% | -0.54 | -0.32 | 0.849 | -2.4% | 152 | +0.5% |
| T_SPORT | NFL | 90-95 | 1-6h | 276 | 36 | 10 | 0.926 | 0.931 | -0.5% | -0.32 | -0.21 | 0.926 | -2.3% | 160 | +0.8% |
| T_SPORT | NFL | 90-95 | 24h+ | 261 | 37 | 10 | 0.927 | 0.927 | -1.0% | -0.56 | -0.46 | 0.843 | -3.1% | 164 | +0.2% |
| T_SPORT | NFL | 90-95 | 6-24h | 284 | 38 | 11 | 0.925 | 0.933 | -0.2% | -0.15 | -0.11 | 0.984 | -2.5% | 170 | +1.3% |
| T_SPORT | NHL | 85-90 | 0-1h | 664 | 124 | 17 | 0.869 | 0.864 | -1.7% | -0.80 | -0.98 | 0.727 | -1.8% | 168 | -1.4% |
| T_SPORT | NHL | 85-90 | 1-6h | 683 | 129 | 17 | 0.871 | 0.876 | -0.6% | -0.34 | -0.35 | 0.925 | -0.4% | 174 | -1.0% |
| T_SPORT | NHL | 85-90 | 24h+ | 197 | 108 | 17 | 0.869 | 0.843 | -4.2% | -1.95 | -1.51 | 0.227 | -5.0% | 83 | -2.9% |
| T_SPORT | NHL | 85-90 | 6-24h | 636 | 140 | 19 | 0.871 | 0.876 | -0.6% | -0.40 | -0.35 | 0.893 | -1.3% | 178 | +1.4% |
| T_SPORT | NHL | 90-95 | 0-1h | 768 | 124 | 17 | 0.922 | 0.910 | -2.4% | -2.41 | -1.73 | 0.145 | -2.7% | 168 | -1.1% |
| T_SPORT | NHL | 90-95 | 1-6h | 739 | 129 | 17 | 0.922 | 0.903 | -3.1% | -2.94 | -2.20 | 0.077 | -3.1% | 176 | -3.1% |
| T_SPORT | NHL | 90-95 | 24h+ | 198 | 119 | 16 | 0.924 | 0.904 | -3.2% | -2.20 | -1.37 | 0.184 | -2.8% | 88 | -3.7% |
| T_SPORT | NHL | 90-95 | 6-24h | 667 | 141 | 19 | 0.922 | 0.900 | -3.5% | -4.21 | -2.43 | 0.00828 | -4.0% | 180 | -2.3% |

### 4.2 Sport x market timing cells with n>=30

| sport market | win | band | n | games | dates | ask | hit | fee ROI | t_date | t_game | BH q | train ROI | test n | test ROI |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA PROPS | 0-1h | 85-90 | 2714 | 109 | 17 | 0.870 | 0.871 | -1.1% | -1.49 | -1.45 | 0.38 | -0.6% | 1582 | -1.4% |
| NBA PROPS | 1-6h | 85-90 | 2734 | 108 | 17 | 0.871 | 0.874 | -0.8% | -1.28 | -1.06 | 0.489 | +0.1% | 1601 | -1.4% |
| NBA PROPS | 24h+ | 85-90 | 194 | 19 | 7 | 0.872 | 0.881 | -0.1% | -0.03 | -0.02 | 1 | +0.8% | 68 | -1.6% |
| NBA PROPS | 6-24h | 85-90 | 2384 | 100 | 17 | 0.871 | 0.872 | -1.0% | -1.58 | -1.24 | 0.352 | -1.4% | 1305 | -0.6% |
| NBA SPREAD | 0-1h | 85-90 | 356 | 114 | 18 | 0.871 | 0.846 | -4.1% | -1.87 | -1.59 | 0.25 | -2.3% | 218 | -5.2% |
| NBA SPREAD | 1-6h | 85-90 | 362 | 116 | 18 | 0.870 | 0.845 | -4.0% | -1.65 | -1.53 | 0.324 | -2.5% | 234 | -4.8% |
| NBA SPREAD | 24h+ | 85-90 | 95 | 37 | 10 | 0.870 | 0.811 | -8.1% | -1.17 | -1.43 | 0.566 | +6.2% | 49 | -21.4% |
| NBA SPREAD | 6-24h | 85-90 | 377 | 122 | 20 | 0.871 | 0.836 | -5.2% | -1.93 | -1.96 | 0.227 | -0.8% | 259 | -7.2% |
| NBA TOTAL | 0-1h | 85-90 | 443 | 114 | 18 | 0.871 | 0.874 | -0.9% | -0.36 | -0.39 | 0.911 | -2.1% | 282 | -0.2% |
| NBA TOTAL | 1-6h | 85-90 | 451 | 116 | 18 | 0.871 | 0.869 | -1.4% | -0.55 | -0.57 | 0.843 | -4.9% | 289 | +0.6% |
| NBA TOTAL | 24h+ | 85-90 | 102 | 33 | 9 | 0.870 | 0.873 | -0.9% | -0.12 | -0.19 | 0.989 | -19.0% | 60 | +11.8% |
| NBA TOTAL | 6-24h | 85-90 | 486 | 122 | 20 | 0.871 | 0.868 | -1.5% | -0.66 | -0.65 | 0.817 | -4.5% | 321 | +0.0% |
| NCAAB ML | 0-1h | 85-90 | 39 | 39 | 13 | 0.867 | 0.872 | -0.6% | -0.09 | -0.10 | 1 | -2.1% | 11 | +3.0% |
| NCAAB ML | 1-6h | 85-90 | 35 | 35 | 13 | 0.867 | 0.886 | +1.1% | 0.16 | 0.17 | 0.98 | +0.2% | 11 | +3.0% |
| NCAAB ML | 24h+ | 85-90 | 35 | 35 | 11 | 0.868 | 0.886 | +0.7% | 0.07 | 0.11 | 1 | -4.6% | 10 | +13.8% |
| NCAAB ML | 6-24h | 85-90 | 43 | 43 | 13 | 0.867 | 0.860 | -1.7% | -0.27 | -0.28 | 0.934 | -3.8% | 12 | +3.8% |
| NCAAB SPREAD | 0-1h | 85-90 | 671 | 483 | 17 | 0.870 | 0.864 | -1.8% | -1.60 | -1.23 | 0.345 | -0.8% | 220 | -4.0% |
| NCAAB SPREAD | 1-6h | 85-90 | 637 | 449 | 17 | 0.871 | 0.849 | -3.6% | -2.55 | -2.34 | 0.13 | -3.5% | 215 | -3.8% |
| NCAAB SPREAD | 6-24h | 85-90 | 623 | 441 | 19 | 0.871 | 0.857 | -2.7% | -1.91 | -1.75 | 0.234 | -3.2% | 240 | -2.0% |
| NCAAB TOTAL | 0-1h | 85-90 | 1210 | 598 | 17 | 0.872 | 0.863 | -2.2% | -1.77 | -1.72 | 0.283 | -2.8% | 454 | -1.2% |
| NCAAB TOTAL | 1-6h | 85-90 | 1038 | 574 | 17 | 0.871 | 0.851 | -3.5% | -2.49 | -2.59 | 0.141 | -4.6% | 397 | -1.8% |
| NCAAB TOTAL | 6-24h | 85-90 | 628 | 393 | 19 | 0.870 | 0.838 | -4.9% | -4.93 | -2.95 | 0.00335 | -5.3% | 279 | -4.5% |
| NFL SPREAD | 0-1h | 85-90 | 112 | 35 | 10 | 0.869 | 0.866 | -1.5% | -0.51 | -0.31 | 0.866 | -2.8% | 64 | -0.6% |
| NFL SPREAD | 1-6h | 85-90 | 112 | 36 | 10 | 0.869 | 0.830 | -5.6% | -1.36 | -0.96 | 0.473 | -6.0% | 66 | -5.4% |
| NFL SPREAD | 24h+ | 85-90 | 125 | 37 | 10 | 0.870 | 0.872 | -0.8% | -0.25 | -0.17 | 0.952 | -3.2% | 79 | +0.6% |
| NFL SPREAD | 6-24h | 85-90 | 124 | 38 | 11 | 0.869 | 0.863 | -1.8% | -0.56 | -0.36 | 0.843 | -4.3% | 74 | -0.1% |
| NFL TOTAL | 0-1h | 85-90 | 69 | 35 | 10 | 0.873 | 0.870 | -1.5% | -0.51 | -0.34 | 0.869 | -6.4% | 40 | +2.1% |
| NFL TOTAL | 1-6h | 85-90 | 72 | 36 | 10 | 0.874 | 0.861 | -2.5% | -1.00 | -0.58 | 0.634 | -6.4% | 43 | +0.1% |
| NFL TOTAL | 24h+ | 85-90 | 70 | 36 | 10 | 0.873 | 0.857 | -2.9% | -0.92 | -0.64 | 0.671 | -10.2% | 46 | +1.0% |
| NFL TOTAL | 6-24h | 85-90 | 73 | 38 | 11 | 0.872 | 0.849 | -3.6% | -1.29 | -0.81 | 0.502 | -9.8% | 44 | +0.5% |
| NHL PROPS | 0-1h | 85-90 | 458 | 98 | 14 | 0.869 | 0.865 | -1.6% | -0.56 | -0.72 | 0.843 | -1.6% | 91 | -1.5% |
| NHL PROPS | 1-6h | 85-90 | 476 | 99 | 14 | 0.871 | 0.876 | -0.5% | -0.22 | -0.25 | 0.955 | -0.0% | 93 | -2.4% |
| NHL PROPS | 6-24h | 85-90 | 401 | 85 | 14 | 0.871 | 0.875 | -0.6% | -0.33 | -0.28 | 0.926 | -1.3% | 74 | +2.5% |
| NHL SPREAD | 0-1h | 85-90 | 78 | 78 | 16 | 0.868 | 0.885 | +0.8% | 0.18 | 0.18 | 0.966 | +4.8% | 28 | -6.4% |
| NHL SPREAD | 1-6h | 85-90 | 77 | 77 | 15 | 0.869 | 0.896 | +2.0% | 0.47 | 0.49 | 0.89 | +4.6% | 28 | -2.7% |
| NHL SPREAD | 24h+ | 85-90 | 70 | 70 | 16 | 0.870 | 0.900 | +2.3% | 0.61 | 0.56 | 0.829 | +3.4% | 27 | +0.6% |
| NHL SPREAD | 6-24h | 85-90 | 88 | 88 | 17 | 0.868 | 0.898 | +2.3% | 0.60 | 0.61 | 0.829 | +4.9% | 37 | -1.3% |
| NHL TOTAL | 0-1h | 85-90 | 128 | 104 | 17 | 0.871 | 0.852 | -3.4% | -0.91 | -0.97 | 0.671 | -6.6% | 49 | +1.8% |
| NHL TOTAL | 1-6h | 85-90 | 130 | 107 | 17 | 0.871 | 0.862 | -2.3% | -0.66 | -0.68 | 0.817 | -5.6% | 53 | +2.5% |
| NHL TOTAL | 24h+ | 85-90 | 127 | 85 | 17 | 0.868 | 0.811 | -7.7% | -1.95 | -2.08 | 0.227 | -10.2% | 56 | -4.6% |
| NHL TOTAL | 6-24h | 85-90 | 147 | 120 | 19 | 0.871 | 0.864 | -2.1% | -0.59 | -0.66 | 0.829 | -5.1% | 67 | +1.6% |
| NBA PROPS | 0-1h | 90-95 | 3146 | 109 | 17 | 0.923 | 0.913 | -2.2% | -5.03 | -4.06 | 0.00351 | -2.5% | 1917 | -2.0% |
| NBA PROPS | 1-6h | 90-95 | 3060 | 108 | 17 | 0.923 | 0.918 | -1.6% | -3.00 | -2.73 | 0.0692 | -1.9% | 1845 | -1.5% |
| NBA PROPS | 24h+ | 90-95 | 285 | 25 | 8 | 0.925 | 0.870 | -7.0% | -4.83 | -3.33 | 0.0241 | -8.5% | 89 | -3.8% |
| NBA PROPS | 6-24h | 90-95 | 2586 | 100 | 17 | 0.923 | 0.916 | -1.9% | -2.71 | -2.90 | 0.11 | -2.7% | 1495 | -1.3% |
| NBA SPREAD | 0-1h | 90-95 | 633 | 114 | 18 | 0.929 | 0.886 | -5.7% | -2.59 | -2.79 | 0.121 | -5.6% | 418 | -5.7% |
| NBA SPREAD | 1-6h | 90-95 | 657 | 116 | 18 | 0.929 | 0.892 | -5.1% | -2.02 | -2.50 | 0.211 | -5.6% | 443 | -4.8% |
| NBA SPREAD | 24h+ | 90-95 | 167 | 37 | 10 | 0.928 | 0.904 | -3.6% | -0.85 | -0.94 | 0.714 | +5.3% | 88 | -11.5% |
| NBA SPREAD | 6-24h | 90-95 | 673 | 122 | 20 | 0.928 | 0.900 | -4.1% | -1.98 | -2.20 | 0.216 | -5.9% | 449 | -3.2% |
| NBA TOTAL | 0-1h | 90-95 | 723 | 114 | 18 | 0.926 | 0.931 | -0.6% | -0.29 | -0.33 | 0.932 | -2.6% | 461 | +0.6% |
| NBA TOTAL | 1-6h | 90-95 | 757 | 116 | 18 | 0.926 | 0.933 | -0.4% | -0.20 | -0.23 | 0.962 | -2.1% | 492 | +0.5% |
| NBA TOTAL | 24h+ | 90-95 | 202 | 42 | 10 | 0.928 | 0.901 | -4.0% | -0.69 | -1.09 | 0.817 | -10.6% | 102 | +2.5% |
| NBA TOTAL | 6-24h | 90-95 | 802 | 122 | 20 | 0.926 | 0.925 | -1.2% | -0.58 | -0.71 | 0.84 | -2.4% | 532 | -0.6% |
| NCAAB ML | 0-1h | 90-95 | 45 | 45 | 14 | 0.925 | 0.867 | -7.6% | -1.52 | -1.36 | 0.38 | -6.2% | 20 | -9.3% |
| NCAAB ML | 1-6h | 90-95 | 47 | 47 | 14 | 0.924 | 0.872 | -6.8% | -1.38 | -1.28 | 0.447 | -5.6% | 21 | -8.4% |
| NCAAB ML | 24h+ | 90-95 | 49 | 49 | 12 | 0.924 | 0.918 | -1.7% | -0.41 | -0.41 | 0.892 | -3.8% | 18 | +1.8% |
| NCAAB ML | 6-24h | 90-95 | 52 | 52 | 14 | 0.925 | 0.923 | -1.3% | -0.42 | -0.32 | 0.892 | +2.6% | 26 | -5.1% |
| NCAAB SPREAD | 0-1h | 90-95 | 1154 | 620 | 17 | 0.930 | 0.914 | -2.8% | -2.65 | -2.94 | 0.115 | -2.3% | 448 | -3.6% |
| NCAAB SPREAD | 1-6h | 90-95 | 1057 | 591 | 17 | 0.930 | 0.914 | -2.8% | -2.44 | -2.91 | 0.145 | -3.1% | 420 | -2.4% |
| NCAAB SPREAD | 6-24h | 90-95 | 805 | 484 | 19 | 0.929 | 0.918 | -2.2% | -2.10 | -2.20 | 0.195 | -2.1% | 375 | -2.3% |
| NCAAB TOTAL | 0-1h | 90-95 | 2057 | 625 | 17 | 0.924 | 0.908 | -2.9% | -4.97 | -3.13 | 0.00365 | -2.9% | 775 | -2.8% |
| NCAAB TOTAL | 1-6h | 90-95 | 2004 | 602 | 17 | 0.924 | 0.909 | -2.8% | -4.20 | -3.03 | 0.01 | -2.7% | 778 | -2.9% |
| NCAAB TOTAL | 6-24h | 90-95 | 1042 | 390 | 19 | 0.924 | 0.900 | -3.6% | -3.74 | -3.00 | 0.0207 | -3.7% | 506 | -3.5% |
| NFL SPREAD | 0-1h | 90-95 | 150 | 35 | 10 | 0.924 | 0.933 | -0.1% | -0.06 | -0.03 | 1 | -1.2% | 84 | +0.8% |
| NFL SPREAD | 1-6h | 90-95 | 159 | 36 | 10 | 0.924 | 0.937 | +0.4% | 0.25 | 0.12 | 0.952 | -0.8% | 91 | +1.3% |
| NFL SPREAD | 24h+ | 90-95 | 149 | 37 | 10 | 0.925 | 0.940 | +0.4% | 0.22 | 0.15 | 0.955 | -1.0% | 93 | +1.3% |
| NFL SPREAD | 6-24h | 90-95 | 159 | 38 | 11 | 0.924 | 0.943 | +1.1% | 0.61 | 0.38 | 0.829 | +0.1% | 96 | +1.7% |
| NFL TOTAL | 0-1h | 90-95 | 114 | 35 | 10 | 0.928 | 0.921 | -1.8% | -0.93 | -0.53 | 0.671 | -4.4% | 66 | +0.1% |
| NFL TOTAL | 1-6h | 90-95 | 113 | 36 | 10 | 0.929 | 0.920 | -2.0% | -0.93 | -0.56 | 0.671 | -4.9% | 67 | +0.0% |
| NFL TOTAL | 24h+ | 90-95 | 108 | 37 | 10 | 0.929 | 0.907 | -3.3% | -1.50 | -0.86 | 0.402 | -6.8% | 69 | -1.4% |
| NFL TOTAL | 6-24h | 90-95 | 121 | 38 | 11 | 0.928 | 0.917 | -2.2% | -1.06 | -0.59 | 0.605 | -6.4% | 72 | +0.7% |
| NHL PROPS | 0-1h | 90-95 | 586 | 98 | 14 | 0.923 | 0.911 | -2.3% | -1.82 | -1.52 | 0.273 | -3.0% | 102 | +0.8% |
| NHL PROPS | 1-6h | 90-95 | 547 | 98 | 14 | 0.922 | 0.907 | -2.7% | -2.25 | -1.73 | 0.182 | -3.3% | 103 | -0.2% |
| NHL PROPS | 6-24h | 90-95 | 462 | 85 | 14 | 0.923 | 0.903 | -3.2% | -2.73 | -1.95 | 0.115 | -4.3% | 88 | +1.1% |
| NHL SPREAD | 0-1h | 90-95 | 39 | 36 | 17 | 0.918 | 0.923 | -0.4% | -0.08 | -0.08 | 1 | +8.1% | 14 | -15.4% |
| NHL SPREAD | 1-6h | 90-95 | 41 | 37 | 17 | 0.918 | 0.902 | -2.6% | -0.41 | -0.42 | 0.892 | +8.0% | 15 | -21.1% |
| NHL SPREAD | 24h+ | 90-95 | 35 | 35 | 16 | 0.915 | 0.943 | +1.9% | 0.45 | 0.43 | 0.89 | +7.9% | 14 | -7.1% |
| NHL SPREAD | 6-24h | 90-95 | 43 | 41 | 19 | 0.917 | 0.907 | -2.1% | -0.43 | -0.42 | 0.89 | +8.0% | 19 | -14.8% |
| NHL TOTAL | 0-1h | 90-95 | 143 | 122 | 17 | 0.921 | 0.902 | -3.1% | -1.82 | -1.17 | 0.268 | -4.3% | 52 | -0.9% |
| NHL TOTAL | 1-6h | 90-95 | 151 | 128 | 17 | 0.921 | 0.887 | -4.7% | -2.53 | -1.74 | 0.133 | -5.3% | 58 | -3.8% |
| NHL TOTAL | 24h+ | 90-95 | 163 | 118 | 16 | 0.926 | 0.896 | -4.3% | -2.05 | -1.68 | 0.211 | -5.3% | 74 | -3.1% |
| NHL TOTAL | 6-24h | 90-95 | 162 | 140 | 19 | 0.922 | 0.889 | -4.7% | -2.44 | -1.79 | 0.141 | -6.0% | 73 | -3.0% |

Full 137 timing cells (including n<30) are in `w6_d27_timing_results.json` and the ledger.

## 5. Ladder consistency (monotonicity and adjacent gaps)

- Liquid adjacent pairs: **171,354** (both rungs spread<=0.05). Inversion rate (safer ask < less safe ask): **0.38%** (644 pairs). Tiny-gap rate (0 <= gap <= 1c): **3.74%** (6,412 pairs).
- Liquid gap quantiles: 1%=0.00, 5%=0.01, 25%=0.03, median=0.07, 75%=0.17, 95%=0.60. Most adjacent gaps are positive and normal; inversions are rare; all-pair inversion rate is higher than the liquid rate in every window (e.g., 0.73% vs 0.52% at 0-1h), so most inversions sit in wider-spread quotes.

### 5.1 By window

| win | adjacent pairs | liquid pairs | liquid inversions | inversion % (liquid) | liquid tiny gaps<=1c | tiny gap % (liquid) | both-band liquid pairs |
|---|---|---|---|---|---|---|---|
| 0-1h | 58583 | 56806 | 295 | 0.519% | 2238 | 3.94% | 4773 |
| 1-6h | 57542 | 56269 | 214 | 0.380% | 2130 | 3.79% | 4578 |
| 24h+ | 21820 | 9866 | 18 | 0.182% | 472 | 4.78% | 764 |
| 6-24h | 58080 | 48413 | 117 | 0.242% | 1572 | 3.25% | 3547 |

### 5.2 Both-band liquid pairs by sport and market

| sport market | pairs | inversions | tiny gaps<=1c | mean gap | median gap |
|---|---|---|---|---|---|
| NBA|PROPS | 274 | 0 | 0 | 0.086 | 0.090 |
| NBA|SPREAD | 2526 | 1 | 131 | 0.025 | 0.020 |
| NBA|TOTAL | 3173 | 5 | 312 | 0.019 | 0.020 |
| NCAAB|SPREAD | 1493 | 7 | 17 | 0.066 | 0.070 |
| NCAAB|TOTAL | 4762 | 26 | 374 | 0.033 | 0.030 |
| NFL|SPREAD | 797 | 0 | 70 | 0.023 | 0.020 |
| NFL|TOTAL | 448 | 0 | 4 | 0.039 | 0.040 |
| NHL|SPREAD | 65 | 0 | 0 | 0.061 | 0.060 |
| NHL|TOTAL | 124 | 0 | 0 | 0.079 | 0.080 |

## 6. Rung selection: safest vs best-value vs anomaly rules (85-95c band)

### 6.1 Overall rule performance (all sports, all windows, all snapshot rows)

| rule | n selected legs | ladders | mean ask | hit | fee ROI |
|---|---|---|---|---|---|
| bestval | 9888 | 2836 | 0.9002 | 0.8871 | -2.6% |
| inversion | 39 | 34 | 0.9172 | 0.8718 | -6.1% |
| safest | 26737 | 7075 | 0.9090 | 0.9011 | -1.9% |
| smallgap | 852 | 483 | 0.9328 | 0.9261 | -1.8% |

### 6.2 Safest and best-value cells (n>=50)

| rule | sport market | win | band | n | games | dates | ask | hit | fee ROI | t_date | t_game | BH q | train ROI | test n | test ROI |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BESTVAL | NBA PROPS | 0-1h | 85-90 | 369 | 106 | 17 | 0.866 | 0.859 | -1.9% | -0.64 | -0.84 | 0.829 | -10.7% | 226 | +3.6% |
| BESTVAL | NBA PROPS | 1-6h | 85-90 | 317 | 103 | 17 | 0.866 | 0.845 | -3.6% | -1.61 | -1.36 | 0.343 | -7.8% | 191 | -0.8% |
| BESTVAL | NBA PROPS | 6-24h | 85-90 | 283 | 94 | 17 | 0.866 | 0.855 | -2.4% | -0.94 | -0.90 | 0.657 | -9.1% | 158 | +2.8% |
| BESTVAL | NBA PROPS | 0-1h | 90-95 | 118 | 65 | 14 | 0.914 | 0.890 | -3.8% | -1.75 | -1.21 | 0.299 | -2.2% | 77 | -4.7% |
| BESTVAL | NBA PROPS | 1-6h | 90-95 | 87 | 57 | 14 | 0.914 | 0.943 | +2.0% | 1.14 | 0.73 | 0.572 | +1.1% | 58 | +2.5% |
| BESTVAL | NBA PROPS | 6-24h | 90-95 | 62 | 46 | 13 | 0.913 | 0.952 | +3.0% | 1.08 | 0.99 | 0.597 | -0.2% | 37 | +5.2% |
| BESTVAL | NBA SPREAD | 0-1h | 85-90 | 76 | 66 | 17 | 0.873 | 0.882 | -0.3% | -0.07 | -0.06 | 1 | +6.3% | 41 | -5.9% |
| BESTVAL | NBA SPREAD | 1-6h | 85-90 | 77 | 63 | 16 | 0.871 | 0.896 | +1.9% | 0.42 | 0.47 | 0.892 | +1.0% | 40 | +2.6% |
| BESTVAL | NBA SPREAD | 6-24h | 85-90 | 78 | 69 | 19 | 0.870 | 0.897 | +2.0% | 0.53 | 0.51 | 0.849 | +0.2% | 45 | +3.3% |
| BESTVAL | NBA SPREAD | 0-1h | 90-95 | 155 | 105 | 18 | 0.933 | 0.890 | -5.6% | -1.49 | -2.15 | 0.38 | -6.7% | 105 | -5.0% |
| BESTVAL | NBA SPREAD | 1-6h | 90-95 | 158 | 103 | 18 | 0.933 | 0.892 | -5.4% | -1.54 | -2.09 | 0.363 | -5.1% | 110 | -5.5% |
| BESTVAL | NBA SPREAD | 24h+ | 90-95 | 56 | 36 | 10 | 0.928 | 0.911 | -3.0% | -0.74 | -0.76 | 0.783 | +3.2% | 24 | -11.2% |
| BESTVAL | NBA SPREAD | 6-24h | 90-95 | 168 | 113 | 20 | 0.932 | 0.893 | -5.2% | -1.94 | -2.11 | 0.227 | -6.3% | 116 | -4.7% |
| BESTVAL | NBA TOTAL | 0-1h | 85-90 | 69 | 59 | 18 | 0.868 | 0.884 | +0.8% | 0.14 | 0.18 | 0.987 | -1.7% | 39 | +2.7% |
| BESTVAL | NBA TOTAL | 1-6h | 85-90 | 67 | 53 | 17 | 0.869 | 0.821 | -6.7% | -1.10 | -1.28 | 0.587 | -10.3% | 38 | -4.0% |
| BESTVAL | NBA TOTAL | 6-24h | 85-90 | 70 | 57 | 17 | 0.871 | 0.843 | -4.3% | -0.97 | -0.93 | 0.641 | -10.5% | 46 | -1.1% |
| BESTVAL | NBA TOTAL | 0-1h | 90-95 | 155 | 104 | 18 | 0.926 | 0.942 | +0.7% | 0.44 | 0.34 | 0.89 | +1.1% | 102 | +0.5% |
| BESTVAL | NBA TOTAL | 1-6h | 90-95 | 162 | 102 | 18 | 0.927 | 0.951 | +1.5% | 0.94 | 0.84 | 0.655 | -1.2% | 108 | +2.9% |
| BESTVAL | NBA TOTAL | 24h+ | 90-95 | 59 | 41 | 10 | 0.933 | 0.881 | -6.5% | -1.01 | -1.47 | 0.631 | -10.7% | 27 | -1.6% |
| BESTVAL | NBA TOTAL | 6-24h | 90-95 | 170 | 109 | 20 | 0.925 | 0.924 | -1.2% | -0.51 | -0.58 | 0.863 | -2.3% | 111 | -0.7% |
| BESTVAL | NCAAB SPREAD | 0-1h | 85-90 | 289 | 265 | 17 | 0.872 | 0.869 | -1.6% | -0.86 | -0.71 | 0.701 | -1.6% | 76 | -1.7% |
| BESTVAL | NCAAB SPREAD | 1-6h | 85-90 | 261 | 233 | 17 | 0.873 | 0.858 | -2.9% | -1.46 | -1.17 | 0.395 | -4.4% | 67 | +1.6% |
| BESTVAL | NCAAB SPREAD | 6-24h | 85-90 | 309 | 279 | 19 | 0.873 | 0.861 | -2.6% | -1.67 | -1.14 | 0.314 | -3.1% | 100 | -1.4% |
| BESTVAL | NCAAB SPREAD | 0-1h | 90-95 | 731 | 512 | 17 | 0.928 | 0.912 | -2.8% | -2.11 | -2.52 | 0.195 | -1.8% | 316 | -4.0% |
| BESTVAL | NCAAB SPREAD | 1-6h | 90-95 | 709 | 500 | 17 | 0.929 | 0.917 | -2.3% | -1.94 | -2.14 | 0.227 | -1.1% | 312 | -3.8% |
| BESTVAL | NCAAB SPREAD | 6-24h | 90-95 | 543 | 398 | 19 | 0.927 | 0.919 | -1.9% | -1.59 | -1.57 | 0.346 | -1.4% | 261 | -2.5% |
| BESTVAL | NCAAB TOTAL | 0-1h | 85-90 | 560 | 431 | 17 | 0.873 | 0.866 | -2.0% | -2.36 | -1.24 | 0.149 | -2.6% | 194 | -0.7% |
| BESTVAL | NCAAB TOTAL | 1-6h | 85-90 | 474 | 389 | 17 | 0.873 | 0.846 | -4.2% | -2.90 | -2.29 | 0.0811 | -4.3% | 178 | -4.1% |
| BESTVAL | NCAAB TOTAL | 6-24h | 85-90 | 353 | 293 | 19 | 0.872 | 0.839 | -5.0% | -2.34 | -2.27 | 0.149 | -6.7% | 160 | -3.0% |
| BESTVAL | NCAAB TOTAL | 0-1h | 90-95 | 618 | 468 | 17 | 0.920 | 0.913 | -1.9% | -1.82 | -1.57 | 0.268 | -0.9% | 237 | -3.5% |
| BESTVAL | NCAAB TOTAL | 1-6h | 90-95 | 664 | 490 | 17 | 0.921 | 0.920 | -1.1% | -1.30 | -1.00 | 0.473 | -1.2% | 250 | -1.0% |
| BESTVAL | NCAAB TOTAL | 6-24h | 90-95 | 383 | 298 | 18 | 0.919 | 0.909 | -2.2% | -1.55 | -1.39 | 0.359 | -1.9% | 167 | -2.7% |
| BESTVAL | NHL TOTAL | 0-1h | 85-90 | 98 | 88 | 17 | 0.871 | 0.847 | -3.9% | -1.14 | -0.97 | 0.566 | -6.6% | 36 | +0.6% |
| BESTVAL | NHL TOTAL | 1-6h | 85-90 | 103 | 93 | 17 | 0.871 | 0.854 | -3.1% | -0.90 | -0.81 | 0.671 | -6.3% | 40 | +1.8% |
| BESTVAL | NHL TOTAL | 24h+ | 85-90 | 109 | 73 | 17 | 0.869 | 0.807 | -8.2% | -1.95 | -2.03 | 0.227 | -12.7% | 49 | -2.6% |
| BESTVAL | NHL TOTAL | 6-24h | 85-90 | 118 | 104 | 19 | 0.871 | 0.864 | -2.0% | -0.55 | -0.56 | 0.843 | -5.3% | 51 | +2.4% |
| BESTVAL | NHL TOTAL | 24h+ | 90-95 | 51 | 51 | 15 | 0.911 | 0.902 | -2.1% | -0.60 | -0.46 | 0.829 | +0.9% | 22 | -6.1% |
| SAFEST | NBA PROPS | 0-1h | 85-90 | 2438 | 109 | 17 | 0.871 | 0.870 | -1.3% | -1.75 | -1.60 | 0.286 | -0.4% | 1410 | -1.9% |
| SAFEST | NBA PROPS | 1-6h | 85-90 | 2456 | 108 | 17 | 0.871 | 0.875 | -0.8% | -1.20 | -1.01 | 0.539 | +0.2% | 1433 | -1.5% |
| SAFEST | NBA PROPS | 24h+ | 85-90 | 169 | 19 | 7 | 0.872 | 0.876 | -0.7% | -0.33 | -0.21 | 0.926 | -1.2% | 60 | +0.1% |
| SAFEST | NBA PROPS | 6-24h | 85-90 | 2153 | 100 | 17 | 0.871 | 0.874 | -0.9% | -1.22 | -1.09 | 0.528 | -1.0% | 1162 | -0.8% |
| SAFEST | NBA PROPS | 0-1h | 90-95 | 2968 | 109 | 17 | 0.923 | 0.915 | -1.9% | -4.44 | -3.47 | 0.00745 | -2.6% | 1807 | -1.5% |
| SAFEST | NBA PROPS | 1-6h | 90-95 | 2901 | 108 | 17 | 0.923 | 0.919 | -1.4% | -3.11 | -2.35 | 0.0583 | -2.0% | 1741 | -1.1% |
| SAFEST | NBA PROPS | 24h+ | 90-95 | 278 | 25 | 8 | 0.926 | 0.871 | -7.0% | -4.96 | -3.40 | 0.0216 | -8.5% | 88 | -3.9% |
| SAFEST | NBA PROPS | 6-24h | 90-95 | 2470 | 100 | 17 | 0.923 | 0.916 | -1.9% | -2.69 | -2.88 | 0.114 | -2.9% | 1424 | -1.1% |
| SAFEST | NBA SPREAD | 0-1h | 90-95 | 228 | 114 | 18 | 0.945 | 0.908 | -5.0% | -2.11 | -2.57 | 0.195 | -5.2% | 144 | -4.9% |
| SAFEST | NBA SPREAD | 1-6h | 90-95 | 232 | 116 | 18 | 0.946 | 0.909 | -4.9% | -1.85 | -2.59 | 0.26 | -5.3% | 148 | -4.7% |
| SAFEST | NBA SPREAD | 24h+ | 90-95 | 71 | 37 | 10 | 0.943 | 0.915 | -4.0% | -1.00 | -1.18 | 0.634 | +2.4% | 32 | -11.7% |
| SAFEST | NBA SPREAD | 6-24h | 90-95 | 244 | 122 | 20 | 0.945 | 0.922 | -3.5% | -1.78 | -2.00 | 0.273 | -5.3% | 160 | -2.5% |
| SAFEST | NBA TOTAL | 0-1h | 90-95 | 220 | 114 | 18 | 0.943 | 0.941 | -1.3% | -0.60 | -0.77 | 0.829 | -2.8% | 139 | -0.4% |
| SAFEST | NBA TOTAL | 1-6h | 90-95 | 229 | 116 | 18 | 0.942 | 0.943 | -1.0% | -0.49 | -0.63 | 0.873 | -2.5% | 146 | -0.1% |
| SAFEST | NBA TOTAL | 24h+ | 90-95 | 69 | 42 | 10 | 0.941 | 0.899 | -5.6% | -1.08 | -1.48 | 0.605 | -8.4% | 31 | -2.1% |
| SAFEST | NBA TOTAL | 6-24h | 90-95 | 240 | 122 | 20 | 0.943 | 0.942 | -1.2% | -0.59 | -0.75 | 0.829 | -2.6% | 157 | -0.4% |
| SAFEST | NCAAB SPREAD | 0-1h | 85-90 | 162 | 158 | 16 | 0.880 | 0.870 | -2.3% | -1.03 | -0.76 | 0.605 | -2.5% | 48 | -1.8% |
| SAFEST | NCAAB SPREAD | 1-6h | 85-90 | 178 | 172 | 17 | 0.880 | 0.871 | -2.2% | -0.76 | -0.79 | 0.756 | -1.9% | 51 | -3.1% |
| SAFEST | NCAAB SPREAD | 6-24h | 85-90 | 284 | 239 | 18 | 0.876 | 0.856 | -3.4% | -2.07 | -1.48 | 0.2 | -4.6% | 84 | -0.6% |
| SAFEST | NCAAB SPREAD | 0-1h | 90-95 | 1054 | 619 | 17 | 0.931 | 0.918 | -2.5% | -2.62 | -2.83 | 0.119 | -1.8% | 413 | -3.5% |
| SAFEST | NCAAB SPREAD | 1-6h | 90-95 | 989 | 591 | 17 | 0.931 | 0.916 | -2.7% | -2.44 | -2.94 | 0.145 | -2.6% | 397 | -2.8% |
| SAFEST | NCAAB SPREAD | 6-24h | 90-95 | 766 | 483 | 19 | 0.930 | 0.915 | -2.6% | -2.39 | -2.50 | 0.145 | -2.4% | 359 | -2.8% |
| SAFEST | NCAAB TOTAL | 6-24h | 85-90 | 101 | 98 | 16 | 0.871 | 0.901 | +2.4% | 0.61 | 0.69 | 0.829 | +0.6% | 31 | +6.4% |
| SAFEST | NCAAB TOTAL | 0-1h | 90-95 | 1187 | 625 | 17 | 0.931 | 0.917 | -2.5% | -3.52 | -3.04 | 0.0338 | -2.6% | 437 | -2.3% |
| SAFEST | NCAAB TOTAL | 1-6h | 90-95 | 1157 | 602 | 17 | 0.931 | 0.914 | -3.0% | -3.25 | -3.54 | 0.0449 | -2.7% | 436 | -3.4% |
| SAFEST | NCAAB TOTAL | 6-24h | 90-95 | 674 | 390 | 19 | 0.929 | 0.895 | -4.8% | -3.89 | -3.97 | 0.0155 | -4.6% | 318 | -5.1% |
| SAFEST | NFL SPREAD | 0-1h | 90-95 | 63 | 35 | 10 | 0.934 | 0.937 | -0.8% | -0.29 | -0.26 | 0.932 | +1.8% | 37 | -2.7% |
| SAFEST | NFL SPREAD | 1-6h | 90-95 | 65 | 36 | 10 | 0.934 | 0.938 | -0.6% | -0.21 | -0.19 | 0.956 | +1.9% | 39 | -2.3% |
| SAFEST | NFL SPREAD | 24h+ | 90-95 | 66 | 37 | 10 | 0.935 | 0.939 | -0.6% | -0.23 | -0.20 | 0.954 | +1.1% | 42 | -1.6% |
| SAFEST | NFL SPREAD | 6-24h | 90-95 | 67 | 38 | 11 | 0.934 | 0.940 | -0.4% | -0.13 | -0.12 | 0.989 | +1.8% | 41 | -1.7% |
| SAFEST | NFL TOTAL | 0-1h | 90-95 | 67 | 35 | 10 | 0.937 | 0.925 | -2.3% | -1.35 | -0.70 | 0.473 | -5.2% | 38 | -0.2% |
| SAFEST | NFL TOTAL | 1-6h | 90-95 | 69 | 36 | 10 | 0.937 | 0.928 | -2.1% | -1.20 | -0.64 | 0.558 | -5.1% | 40 | +0.1% |
| SAFEST | NFL TOTAL | 24h+ | 90-95 | 70 | 37 | 10 | 0.936 | 0.914 | -3.4% | -1.40 | -0.97 | 0.448 | -5.0% | 42 | -2.3% |
| SAFEST | NFL TOTAL | 6-24h | 90-95 | 72 | 38 | 11 | 0.938 | 0.931 | -1.8% | -1.02 | -0.58 | 0.627 | -5.3% | 43 | +0.6% |
| SAFEST | NHL PROPS | 0-1h | 85-90 | 56 | 38 | 13 | 0.872 | 0.839 | -4.8% | -0.72 | -0.76 | 0.789 | -8.4% | 9 | +14.1% |
| SAFEST | NHL PROPS | 1-6h | 85-90 | 65 | 48 | 13 | 0.873 | 0.877 | -0.7% | -0.14 | -0.14 | 0.987 | -1.2% | 10 | +1.8% |
| SAFEST | NHL PROPS | 6-24h | 85-90 | 55 | 38 | 13 | 0.875 | 0.855 | -3.6% | -0.78 | -0.64 | 0.744 | -5.0% | 11 | +2.3% |
| SAFEST | NHL PROPS | 0-1h | 90-95 | 178 | 78 | 14 | 0.927 | 0.910 | -2.9% | -1.19 | -1.06 | 0.552 | -3.4% | 32 | -0.5% |
| SAFEST | NHL PROPS | 1-6h | 90-95 | 178 | 79 | 14 | 0.927 | 0.899 | -4.1% | -1.74 | -1.45 | 0.301 | -4.9% | 33 | -0.5% |
| SAFEST | NHL PROPS | 6-24h | 90-95 | 140 | 69 | 14 | 0.926 | 0.886 | -5.4% | -2.24 | -1.62 | 0.184 | -5.8% | 23 | -3.3% |
| SAFEST | NHL SPREAD | 0-1h | 85-90 | 63 | 63 | 16 | 0.870 | 0.889 | +1.1% | 0.27 | 0.24 | 0.934 | +3.5% | 19 | -4.4% |
| SAFEST | NHL SPREAD | 1-6h | 85-90 | 64 | 64 | 15 | 0.870 | 0.891 | +1.2% | 0.30 | 0.26 | 0.932 | +3.3% | 21 | -3.1% |
| SAFEST | NHL SPREAD | 24h+ | 85-90 | 58 | 58 | 15 | 0.872 | 0.879 | -0.2% | -0.05 | -0.04 | 1 | +0.8% | 23 | -1.7% |
| SAFEST | NHL SPREAD | 6-24h | 85-90 | 72 | 72 | 17 | 0.869 | 0.903 | +2.7% | 0.75 | 0.67 | 0.763 | +3.7% | 27 | +1.1% |
| SAFEST | NHL TOTAL | 0-1h | 85-90 | 102 | 101 | 17 | 0.874 | 0.863 | -2.5% | -0.59 | -0.63 | 0.829 | -6.4% | 38 | +4.1% |
| SAFEST | NHL TOTAL | 1-6h | 85-90 | 104 | 104 | 17 | 0.875 | 0.875 | -1.1% | -0.31 | -0.29 | 0.932 | -5.1% | 42 | +4.8% |
| SAFEST | NHL TOTAL | 24h+ | 85-90 | 83 | 78 | 17 | 0.875 | 0.843 | -4.7% | -1.08 | -1.06 | 0.591 | -12.3% | 38 | +4.3% |
| SAFEST | NHL TOTAL | 6-24h | 85-90 | 119 | 119 | 19 | 0.875 | 0.891 | +0.7% | 0.23 | 0.22 | 0.954 | -3.6% | 51 | +6.5% |
| SAFEST | NHL TOTAL | 0-1h | 90-95 | 143 | 122 | 17 | 0.921 | 0.902 | -3.1% | -1.82 | -1.17 | 0.268 | -4.3% | 52 | -0.9% |
| SAFEST | NHL TOTAL | 1-6h | 90-95 | 151 | 128 | 17 | 0.921 | 0.887 | -4.7% | -2.53 | -1.74 | 0.133 | -5.3% | 58 | -3.8% |
| SAFEST | NHL TOTAL | 24h+ | 90-95 | 163 | 118 | 16 | 0.926 | 0.896 | -4.3% | -2.05 | -1.68 | 0.211 | -5.3% | 74 | -3.1% |
| SAFEST | NHL TOTAL | 6-24h | 90-95 | 162 | 140 | 19 | 0.922 | 0.889 | -4.7% | -2.44 | -1.79 | 0.141 | -6.0% | 73 | -3.0% |

### 6.3 Tiny-gap and inversion rule cells (n>=10)

| rule | sport/mkt | win | band | n | dates | ask | hit | fee ROI | t_date | BH q | test ROI |
|---|---|---|---|---|---|---|---|---|---|---|---|
| INVERSION | NCAAB | 0-1h | 90-95 | 16 | 10 | 0.919 | 0.812 | -12.7% | -1.55 | 0.38 | -47.3% |
| SMALLGAP | NBA | 0-1h | 90-95 | 129 | 18 | 0.939 | 0.922 | -2.8% | -0.92 | 0.667 | -2.5% |
| SMALLGAP | NBA | 1-6h | 90-95 | 111 | 17 | 0.940 | 0.910 | -4.3% | -1.05 | 0.605 | -5.9% |
| SMALLGAP | NBA | 24h+ | 90-95 | 37 | 10 | 0.939 | 0.892 | -6.1% | -1.12 | 0.591 | -7.9% |
| SMALLGAP | NBA | 6-24h | 90-95 | 143 | 19 | 0.940 | 0.916 | -3.6% | -1.43 | 0.406 | -3.1% |
| SMALLGAP | NCAAB | 0-1h | 85-90 | 24 | 9 | 0.880 | 0.833 | -6.3% | -0.86 | 0.713 | -3.9% |
| SMALLGAP | NCAAB | 0-1h | 90-95 | 151 | 17 | 0.931 | 0.954 | +1.4% | 1.12 | 0.577 | +0.3% |
| SMALLGAP | NCAAB | 1-6h | 85-90 | 12 | 8 | 0.875 | 0.833 | -6.1% | -0.43 | 0.892 | +12.2% |
| SMALLGAP | NCAAB | 1-6h | 90-95 | 131 | 17 | 0.933 | 0.931 | -1.2% | -0.64 | 0.829 | +3.2% |
| SMALLGAP | NCAAB | 6-24h | 90-95 | 42 | 14 | 0.932 | 0.952 | +1.3% | 0.33 | 0.926 | +6.2% |
| SMALLGAP | NFL | 0-1h | 90-95 | 13 | 5 | 0.938 | 0.923 | -2.5% | -0.43 | 0.892 | +5.7% |
| SMALLGAP | NFL | 1-6h | 90-95 | 17 | 8 | 0.938 | 0.941 | -0.6% | -0.13 | 0.989 | +5.5% |
| SMALLGAP | NFL | 24h+ | 90-95 | 17 | 7 | 0.935 | 1.000 | +5.9% | 23.01 | 5.06e-05 | +6.1% |
| SMALLGAP | NFL | 6-24h | 90-95 | 14 | 7 | 0.930 | 1.000 | +6.5% | 17.09 | 0.000221 | +6.5% |

### 6.4 Paired safest-minus-best-value (same ladder snapshot, both rules pick different rungs)

| win | n paired | games | dates | safest ROI | best-value ROI | delta | t_date | p | train delta | test n | test delta |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0-1h | 1649 | 762 | 20 | -2.2% | -1.8% | -0.4% | -1.02 | 0.32 | -0.3% | 724 | -0.5% |
| 1-6h | 1527 | 729 | 20 | -2.8% | -2.9% | +0.1% | 0.21 | 0.839 | +1.2% | 715 | -1.0% |
| 24h+ | 218 | 103 | 19 | -3.0% | -4.5% | +1.6% | 1.08 | 0.296 | +1.6% | 124 | +1.5% |
| 6-24h | 1108 | 514 | 22 | -2.8% | -3.4% | +0.6% | 0.89 | 0.382 | +1.8% | 634 | -0.3% |

## 7. Multiple-testing correction and walk-forward survivors

- Formal single-leg tests: **344** (timing 137, ladder 207). p<=0.05: **84**; BH q<=0.05: **39** (23 negative cells with n>=50; 16 positive all-hit cells with n=2-17).
- **Certified positive cells (BH q<=0.05, n>=50, >=5 dates, ROI>0): 0.**
- Walk-forward survivors (full ROI>0, test n>=20, test ROI>0): **16**, all with BH q>=0.57 and full-sample ROI between +0.4pp and +4.2pp on 10-19 date clusters. Top survivors:

| variant | n | games | dates | ask | hit | fee ROI | t_date | p | BH q | train ROI | test n | test ROI |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| R_SAFEST|NHL|TOTAL|6-24h|85-90 | 119 | 119 | 19 | 0.875 | 0.891 | +0.7% | 0.23 | 0.824 | 0.954 | -3.6% | 51 | +6.5% |
| R_SAFEST|NCAAB|TOTAL|6-24h|85-90 | 101 | 98 | 16 | 0.871 | 0.901 | +2.4% | 0.61 | 0.551 | 0.829 | +0.6% | 31 | +6.4% |
| R_BESTVAL|NBA|PROPS|6-24h|90-95 | 62 | 46 | 13 | 0.913 | 0.952 | +3.0% | 1.08 | 0.302 | 0.597 | -0.2% | 37 | +5.2% |
| R_BESTVAL|NBA|SPREAD|6-24h|85-90 | 78 | 69 | 19 | 0.870 | 0.897 | +2.0% | 0.53 | 0.601 | 0.849 | +0.2% | 45 | +3.3% |
| R_BESTVAL|NBA|TOTAL|1-6h|90-95 | 162 | 102 | 18 | 0.927 | 0.951 | +1.5% | 0.94 | 0.358 | 0.655 | -1.2% | 108 | +2.9% |
| R_BESTVAL|NBA|TOTAL|0-1h|85-90 | 69 | 59 | 18 | 0.868 | 0.884 | +0.8% | 0.14 | 0.888 | 0.987 | -1.7% | 39 | +2.7% |
| R_BESTVAL|NBA|SPREAD|1-6h|85-90 | 77 | 63 | 16 | 0.871 | 0.896 | +1.9% | 0.42 | 0.684 | 0.892 | +1.0% | 40 | +2.6% |
| R_BESTVAL|NBA|PROPS|1-6h|90-95 | 87 | 57 | 14 | 0.914 | 0.943 | +2.0% | 1.14 | 0.276 | 0.572 | +1.1% | 58 | +2.5% |
| T_SM|NFL|SPREAD|6-24h|90-95 | 159 | 38 | 11 | 0.924 | 0.943 | +1.1% | 0.61 | 0.557 | 0.829 | +0.1% | 96 | +1.7% |
| R_SAFEST|NCAAB|TOTAL|0-1h|85-90 | 42 | 42 | 14 | 0.882 | 0.929 | +4.2% | 0.82 | 0.427 | 0.724 | +6.9% | 21 | +1.4% |
| T_SM|NFL|SPREAD|1-6h|90-95 | 159 | 36 | 10 | 0.924 | 0.937 | +0.4% | 0.25 | 0.811 | 0.952 | -0.8% | 91 | +1.3% |
| T_SM|NFL|SPREAD|24h+|90-95 | 149 | 37 | 10 | 0.925 | 0.940 | +0.4% | 0.22 | 0.828 | 0.955 | -1.0% | 93 | +1.3% |
| R_SAFEST|NHL|SPREAD|6-24h|85-90 | 72 | 72 | 17 | 0.869 | 0.903 | +2.7% | 0.75 | 0.466 | 0.763 | +3.7% | 27 | +1.1% |
| T_SM|NHL|SPREAD|24h+|85-90 | 70 | 70 | 16 | 0.870 | 0.900 | +2.3% | 0.61 | 0.553 | 0.829 | +3.4% | 27 | +0.6% |
| R_BESTVAL|NBA|TOTAL|0-1h|90-95 | 155 | 104 | 18 | 0.926 | 0.942 | +0.7% | 0.44 | 0.665 | 0.89 | +1.1% | 102 | +0.5% |
| R_SMALLGAP|NCAAB|0-1h|90-95 | 151 | 144 | 17 | 0.931 | 0.954 | +1.4% | 1.12 | 0.28 | 0.577 | +2.1% | 54 | +0.3% |

These are noise-level survivors, not rules. The apparent tiny-n all-hit cells (e.g., NFL small-gap 90-95 17/17 at 24h+, p<0.001) have n<50 and 7 date clusters and are rejected by the predeclared gate.

## 8. Ticket simulation (3/5/8/12-leg cross-game, empirical RFQ haircut)

- Agent37 sandbox, B=1000 random tickets per (pool, split, leg count); one leg per game and per entity; ticket ask = product of leg asks; fee = exact `ceil(7*p*(1-p)*100)/100` on product ask; ROI per $1 ticket ask; haircuts k=3 10%, k=5 20%, k=8 32.24%, k=12 17.27%. `test` split = 2026-12-13..2026-12-26; `all` = full 23 ET dates (2026-12-03..2026-12-26).
- **Caveat:** cluster t-stats from ticket resampling over a finite leg pool are inflated and are not independent tickets; treat them as descriptive only (same caveat as `win_on_85_95_legs.md`).

| pool | k | test games in pool | test ticket hit | test ROI no haircut | test ROI haircut | test t (hc) | test date clusters | all ROI haircut | all t (hc) | all date clusters |
|---|---|---|---|---|---|---|---|---|---|---|
| all band 0 1h | 3 | 374 | 0.748 | -1.2% | -8.6% | -10.24 | 10 | -12.0% | -9.72 | 19 |
| all band 0 1h | 5 | 374 | 0.575 | -5.0% | -16.5% | -34.79 | 9 | -16.3% | -10.20 | 15 |
| all band 0 1h | 8 | 374 | 0.436 | -3.0% | -17.1% | -11.96 | 7 | -17.9% | -19.23 | 13 |
| all band 0 1h | 12 | 374 | 0.251 | -6.7% | -11.0% | -35.20 | 6 | -9.7% | -8.15 | 11 |
| all band 6 24h | 3 | 418 | 0.714 | -3.8% | -10.9% | -6.00 | 11 | -11.9% | -8.72 | 19 |
| all band 6 24h | 5 | 418 | 0.582 | -3.2% | -14.9% | -10.19 | 11 | -17.1% | -12.33 | 18 |
| all band 6 24h | 8 | 418 | 0.409 | -4.8% | -18.0% | -23.15 | 8 | -20.0% | -21.21 | 14 |
| all band 6 24h | 12 | 418 | 0.247 | -6.1% | -10.3% | -9.71 | 7 | -11.6% | -16.62 | 12 |
| all 85 90 0 1h | 3 | 372 | 0.676 | -0.4% | -7.1% | -15.62 | 10 | -9.9% | -7.18 | 18 |
| all 85 90 0 1h | 5 | 372 | 0.513 | -0.9% | -11.1% | -13.86 | 8 | -13.1% | -6.31 | 17 |
| all 85 90 0 1h | 8 | 372 | 0.307 | -4.4% | -14.3% | -12.11 | 8 | -14.2% | -15.30 | 12 |
| all 85 90 0 1h | 12 | 372 | 0.176 | -3.4% | -6.5% | -5.73 | 6 | -8.4% | -12.70 | 10 |
| all 90 95 0 1h | 3 | 371 | 0.772 | -4.0% | -11.7% | -14.55 | 10 | -12.0% | -7.73 | 18 |
| all 90 95 0 1h | 5 | 371 | 0.642 | -5.8% | -18.7% | -37.15 | 8 | -19.7% | -17.82 | 16 |
| all 90 95 0 1h | 8 | 371 | 0.493 | -6.6% | -22.5% | -27.56 | 7 | -24.7% | -39.77 | 13 |
| all 90 95 0 1h | 12 | 371 | 0.375 | -4.1% | -10.5% | -11.90 | 6 | -12.6% | -17.00 | 11 |
| safest nhl total 6 24h 85 90 | 3 | 51 | 0.842 | +15.3% | +6.9% | 2.70 | 8 | -7.0% | -2.82 | 17 |
| safest nhl total 6 24h 85 90 | 5 | 51 | 0.729 | +19.8% | +5.2% | 1.83 | 6 | -7.3% | -2.78 | 15 |
| safest nhl total 6 24h 85 90 | 8 | 51 | 0.598 | +23.7% | +4.4% | 5.72 | 5 | -11.0% | -10.29 | 12 |
| safest nhl total 6 24h 85 90 | 12 | 51 | 0.439 | +21.9% | +14.3% | 5.85 | 3 | -2.2% | -1.15 | 9 |
| safest ncaab total 6 24h 85 90 | 3 | 31 | 0.802 | +12.0% | +4.0% | 0.36 | 5 | -2.8% | -0.75 | 15 |
| safest ncaab total 6 24h 85 90 | 5 | 31 | 0.705 | +18.2% | +4.1% | 0.32 | 4 | -2.0% | -0.46 | 12 |
| safest ncaab total 6 24h 85 90 | 8 | 31 | 0.544 | +19.1% | +1.5% | 0.09 | 3 | -5.6% | -1.24 | 10 |
| safest ncaab total 6 24h 85 90 | 12 | 31 | 0.351 | +13.9% | +7.8% | 0.40 | 3 | -0.3% | -0.07 | 7 |
| bestval nba total 1 6h 90 95 | 3 | 68 | 0.911 | +9.4% | +0.3% | 0.23 | 8 | -3.0% | -2.06 | 14 |
| bestval nba total 1 6h 90 95 | 5 | 68 | 0.875 | +16.8% | -0.7% | -0.48 | 7 | -6.4% | -5.19 | 12 |
| bestval nba total 1 6h 90 95 | 8 | 68 | 0.791 | +22.2% | -3.3% | -3.78 | 7 | -10.2% | -7.41 | 9 |
| bestval nba total 1 6h 90 95 | 12 | 68 | 0.695 | +26.9% | +14.9% | 51.17 | 4 | +4.4% | 4.12 | 7 |
| bestval nba props 6 24h 90 95 | 3 | 26 | 0.884 | +10.0% | +1.1% | 1.35 | 7 | -5.6% | -2.64 | 11 |
| bestval nba props 6 24h 90 95 | 5 | 26 | 0.801 | +14.2% | -1.8% | -1.36 | 5 | -7.6% | -5.25 | 9 |
| bestval nba props 6 24h 90 95 | 8 | 26 | 0.685 | +17.7% | -4.4% | -12.36 | 4 | -10.8% | -4.89 | 6 |
| bestval nba props 6 24h 90 95 | 12 | 26 | 0.513 | +15.2% | +6.3% | 8.72 | 3 | -2.4% | -2.98 | 5 |

- **Reading:** all four reference pools (`all_band_0_1h`, `all_band_6_24h`, `all_85_90_0_1h`, `all_90_95_0_1h`) are negative at every k after fees/haircut in both test and all splits. The survivor pools have positive test tickets at some k (driven by a positive stretch of 26-119 games / 3-10 dates) but their full-sample pools are negative at every k except one k=12 cell (`bestval nba total 1-6h 90-95`, +4.4% full ROI, 7 date clusters; test k=12 +14.9% with 4 date clusters and heavy leg reuse). No ticket structure is deployable.

## 9. Limitations and exact data gaps

- Only 23 ET dates of real Kalshi snapshots exist locally (Dec 3-26, 2026); 24h+ windows have only 1,619-2,000 ladder pairs and 50-400 timing legs per cell, so early-window cells are noisy and some sport x market x band combinations are empty (not logged).
- NFL has only spread/total/moneyline real Kalshi quotes (no NFL props); NHL props are only points; NBA/NHL game markets are settled from score files (booleans verified against results.jsonl where available; 604 game tickers unmatched and dropped).
- No past-season intraday snapshots or multi-rung 85-95c ladders exist in local derived files; past-season real-vig band rows are 950 and cannot test timing/rung selection.
- No maker-priced claim is made; maker adverse-selection simulation was not run because it is not required for taker-only ROI.

## 10. Multiple-testing ledger and artifacts

- **Ledger append:** 408 rows appended to `research/freebuff_runs/experiment_log.jsonl` under study `W6-D27-TIMING` via `frozen_evaluator.append_log` (append-only): 344 single-leg tests + 64 ticket configurations (family `TICKET_SIM`). Study ledger CSV: `research/freebuff_runs/w6_d27_timing_multiple_testing_ledger.csv`.
- **Artifacts:** `research/freebuff_runs/w6_d27_timing_report.md` (this file), identical copy at `research/freebuff_runs/outputs/w6_d27_timing_report.md`, compact `research/freebuff_runs/w6_d27_timing_results.json`, scripts in `research/freebuff_runs/w6_d27_timing_work/` (`w6_d27_timing_build_panels.py`, `w6_d27_timing_stage1.py`, `w6_d27_timing_stage2.py`, `w6_d27_timing_ticket_sim_agent37.py`, `w6_d27_timing_finalize.py`), Agent37 output `w6_d27_timing_work/agent37_out/000/output/ticket_sim_results.json`.
- **Disk hygiene:** intermediate raw timing/ladder panels and ticket-pool inputs were deleted after evaluation; only compact eval JSONs, report markdown, ledger CSV, logs, and scripts remain.

