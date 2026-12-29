# FBQ-814: NCAAB live 2H cushion boosters (state-only + 5-date price snapshot, v3 corrected accounting)

**Verdict: INCONCLUSIVE (live NCAAB prices exist only for 5 ET dates; fails F3 15-date gate and live dual-baseline gate; no ROI/EDGE claim).**

## Strongest counterargument first
- Even when a leader/cushion looks locked, intentional fouling, FT parades, overtime, and endgame variance can blow up unders/spreads; the market likely already prices these states. Our corrected 5-date live-price accounting is near/below zero after exact taker fees, with only 5 date clusters and no live Kalshi-mid/B1 baseline. Any all-win subcell is repeated snapshots of a handful of games, not evidence of edge.

## Price availability gate (required)
- Joined ladder batches contain no NCAAB (leagues only NHL/NBA/NFL).
- NCAAB live Kalshi candles exist: 458 files, breakdown={'GAME': 146, 'SPREAD': 146, 'TEAMTOTAL': 20, 'TOTAL': 146}.
- Scored forward panel `research/live_game/ncaab_forward/forward_score_rows.jsonl.gz`: rows=221296, candle_grid=193378, stored_quotes=27918, series={'KXNCAAMBGAME': 11486, 'KXNCAAMBSPREAD': 75642, 'KXNCAAMBTOTAL': 107530, 'KXNCAAMBTEAMTOTAL': 26638}.
- Complete paired YES/NO snapshots: 96689 all periods; 38464 in period 2 (2H); unpaired keys=0, y inconsistencies=0.
- Forward date coverage: PT=['2026-12-11', '2026-12-12', '2026-12-13', '2026-12-14', '2026-12-15'], ET=['2026-12-11', '2026-12-12', '2026-12-13', '2026-12-14', '2026-12-15']; PT->ET date mismatches=944 pairs (ticker-date mismatches=32 of 96689 checked). ET dates are used for slate joins.
- Derived market audit: spread = ask_YES + ask_NO - 1. All pairs: {'n': 96689, 'min': 0.010000000000000009, 'p50': 0.020000000000000018, 'p75': 0.050000000000000044, 'p95': 0.26, 'max': 0.98, 'mean': 0.061109123064671284, 'frac_le_0.05': 0.7564045548097509, 'frac_le_0.06': 0.7861183795467943, 'frac_negative': 0.0}; 2H pairs: {'n': 38464, 'min': 0.010000000000000009, 'p50': 0.020000000000000018, 'p75': 0.06000000000000005, 'p95': 0.31999999999999984, 'max': 0.98, 'mean': 0.07330490848585691, 'frac_le_0.05': 0.7199459234608985, 'frac_le_0.06': 0.7505459650582362, 'frac_negative': 0.0}.
- **Gate result: only 5 ET dates (<15), so the live F3 coverage gate FAILS.** The quote_time_log+results.jsonl join is pregame-only (see below) and cannot price live 2H states; no live B1/Kalshi-mid baseline exists for these snapshots. No ROI/EDGE claim.

## Quote_time_log + results F3 coverage audit (pregame panel)
- quote_time_log NCAAB rows=1201126, pregame true rows=1201126 (all pregame); NCAAB series=[{'series': 'KXNCAAMBTOTAL', 'rows': 606782, 'tickers': 12730, 'pt_dates': 19, 'min_pt_date': '2026-12-03', 'max_pt_date': '2026-12-23', 'pregame_rows': 606782}, {'series': 'KXNCAAMBSPREAD', 'rows': 490432, 'tickers': 10371, 'pt_dates': 19, 'min_pt_date': '2026-12-03', 'max_pt_date': '2026-12-23', 'pregame_rows': 490432}, {'series': 'KXNCAAMBGAME', 'rows': 103912, 'tickers': 1558, 'pt_dates': 21, 'min_pt_date': '2026-12-03', 'max_pt_date': '2026-12-28', 'pregame_rows': 103912}].
- Global quote_time_log+results settled tickers=30964 across 20 ET dates; NCAAB settled tickers=14590 across 19 ET dates, series=[{'series': 'KXNCAAMBTOTAL', 'tickers': 7569, 'pt_dates': 19}, {'series': 'KXNCAAMBSPREAD', 'tickers': 6595, 'pt_dates': 19}, {'series': 'KXNCAAMBGAME', 'tickers': 426, 'pt_dates': 20}].
- NCAAB high-ask NO band ask .85-.98: spread<=.05 rows=67922, spread<=.06 rows=77149; YES band <=.05 rows=34568.
- Coverage passes as a **pregame** panel, but all rows have pregame=True; it does not provide live 2H quotes for this study.

## Data: live scoreboard state-only
- Capture: 17 files, NCAAB rows=70251 (bad JSON skipped=24); games=594, final games=592, OT games=29.
- ET slate_date range: 2026-12-09..2026-12-23 (15 dates). 2H snapshots (1-min dedup, period==2): 9360.
- Capture final vs fs_ncaab_features overlap games=297, score mismatches=0. NCAAB capture `sb_situation` non-null rows=0 (no direct team-foul field).

## Spread/leader cushion lock-in (state-only; NOT ROI)
Leader at snapshot eventually wins; no market line. Wilson 95% CI; game-dedup sensitivity in JSON.

| window | margin>= | n | games | dates | leader_win_rate | 95% CI | blowup_rate |
|---|---:|---:|---:|---:|---:|---|---:|
| 0-5min | 20 | 1013 | 274 | 15 | 1.000 | [0.996, 1.000] | 0.000 |
| 0-5min | 15 | 1299 | 342 | 15 | 1.000 | [0.997, 1.000] | 0.000 |
| 0-5min | 10 | 1599 | 421 | 15 | 0.999 | [0.995, 1.000] | 0.001 |
| 10-15min | 20 | 725 | 190 | 12 | 1.000 | [0.995, 1.000] | 0.000 |
| 10-15min | 15 | 1041 | 258 | 13 | 1.000 | [0.996, 1.000] | 0.000 |
| 10-15min | 10 | 1418 | 353 | 13 | 0.982 | [0.973, 0.987] | 0.018 |
| 15-20min | 20 | 601 | 157 | 13 | 1.000 | [0.994, 1.000] | 0.000 |
| 15-20min | 15 | 864 | 229 | 14 | 0.991 | [0.982, 0.995] | 0.009 |
| 15-20min | 10 | 1305 | 329 | 14 | 0.971 | [0.960, 0.979] | 0.029 |
| 5-10min | 20 | 903 | 222 | 12 | 1.000 | [0.996, 1.000] | 0.000 |
| 5-10min | 15 | 1153 | 274 | 12 | 1.000 | [0.997, 1.000] | 0.000 |
| 5-10min | 10 | 1494 | 356 | 12 | 0.993 | [0.988, 0.996] | 0.007 |

## Totals/pace cushion (state-only; NOT ROI)
`under_vs_pace` = final total <= pace-projected total at snapshot. No live line/ask in this table; live line-relative cells are below.

| window | margin>= | pace<= | n | games | under_vs_pace | mean overrun pts |
|---|---:|---:|---:|---:|---:|---:|
| 0-5min | 15 | 3.0 | 58 | 22 | 0.414 | 3.92 |
| 0-5min | 15 | None | 1299 | 342 | 0.525 | 0.56 |
| 0-5min | 10 | 3.0 | 77 | 32 | 0.351 | 4.77 |
| 0-5min | 10 | None | 1599 | 421 | 0.484 | 1.17 |
| 10-15min | 15 | 2.8 | 44 | 17 | 0.000 | 16.71 |
| 10-15min | 15 | 3.0 | 103 | 39 | 0.039 | 14.25 |
| 10-15min | 15 | None | 1041 | 258 | 0.323 | 4.66 |
| 10-15min | 10 | 2.8 | 72 | 24 | 0.000 | 18.16 |
| 10-15min | 10 | 3.0 | 153 | 54 | 0.026 | 15.79 |
| 10-15min | 10 | None | 1418 | 353 | 0.311 | 5.32 |
| 5-10min | 15 | 2.8 | 33 | 10 | 0.030 | 11.05 |
| 5-10min | 15 | 3.0 | 67 | 22 | 0.090 | 8.23 |
| 5-10min | 15 | None | 1153 | 274 | 0.402 | 2.23 |
| 5-10min | 10 | 2.8 | 49 | 14 | 0.020 | 15.35 |
| 5-10min | 10 | 3.0 | 104 | 33 | 0.067 | 11.18 |
| 5-10min | 10 | None | 1494 | 356 | 0.358 | 3.46 |

## Intentional-foul / late scoring blowup proxies (no direct fouls)
- Old-style full-2H vs last-2min proxy: 106/547 games (19.38%); mean last2m=4.82 pts/min vs 2H=4.00.
- Direct limitation: `sb_situation` is null on all NCAAB capture rows and no team-foul field exists; the tables below are scoring-rate/margin-collapse proxies, not foul counts.

### Last-4-minute window, by lead at window start
| lead bucket | n games | dates | blown (final) | blown (reg) | collapse>=6 | collapse>=10 | foul proxy | mean late/mid rate | mean late pts/min | mean mid-2H pts/min |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0-5 | 98 | 12 | 0.316 | 0.194 | 0.184 | 0.071 | 0.163 | 1.20 | 4.35 | 3.66 |
| 5-10 | 91 | 12 | 0.044 | 0.033 | 0.088 | 0.011 | 0.275 | 1.31 | 4.93 | 3.71 |
| 10-15 | 70 | 15 | 0.014 | 0.000 | 0.071 | 0.014 | 0.229 | 1.21 | 4.70 | 3.87 |
| 15+ | 286 | 14 | 0.000 | 0.000 | 0.077 | 0.010 | 0.077 | 1.04 | 4.09 | 4.04 |

### Last-2-minute window, by lead at window start
| lead bucket | n games | dates | blown (final) | blown (reg) | collapse>=6 | collapse>=10 | foul proxy | mean late/mid rate | mean late pts/min | mean mid-2H pts/min |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0-5 | 95 | 12 | 0.189 | 0.095 | 0.116 | 0.021 | 0.326 | 1.51 | 5.33 | 3.66 |
| 5-10 | 92 | 13 | 0.011 | 0.011 | 0.011 | 0.000 | 0.370 | 1.71 | 6.11 | 3.83 |
| 10-15 | 62 | 15 | 0.000 | 0.000 | 0.032 | 0.016 | 0.323 | 1.41 | 5.65 | 4.54 |
| 15+ | 294 | 14 | 0.000 | 0.000 | 0.020 | 0.000 | 0.109 | 1.05 | 4.13 | 4.01 |

## Feature discovery v3 (walk-forward, multiplicity)
- Historical halftime-state tests (F1/F2/F3, regulation only, Nov 28-29 excluded) + live expanding-date 2H tests: formal tests=18, BH q<=0.05 improvements=6, Holm improvements=5.
- New historical features (strictly prior/halftime-known): new1 pace-dev x big-lead, new2 leader-continuity x |lead|, new3 halftime points per predicted possession; live ex-ante features: cushion_erosion, margin_slope_5min.
- B1 real-vig context joined for F1 test season 2025 and F2 test season 2026 only (7 context records); F3 B1 rows available=0, Kalshi live mid baseline available=False. B1 is pregame close, not a simultaneous halftime line; context only, not an executable dual-baseline pass.
- Full per-test delta Brier/logloss, date-cluster bootstrap CI, BH/Holm and B1 context in JSON `feature_discovery_v3`.

## Live 5-date booster accounting v3 (corrected, DESCRIPTIVE ONLY, NOT EDGE)
- Flags: derived mid/spread available=True; spread<=0.05 gate verifiable=True; 15+ ET dates met=False. Exact fee per contract; ROI per $1 staked = mean((y-cost)/cost); portfolio ROI in JSON.

| pooled definition | n | games | dates | hit | mean ask | derived spread | hit-ask | ROI/$1 staked | blowup |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| pooled_game_spread_cushion10 | 1296 | 138 | 5 | 0.945 | 0.950 | 0.016 | -0.005 | -0.0157 | 0.055 |
| pooled_game_spread_cushion15 | 277 | 96 | 5 | 0.949 | 0.964 | 0.016 | -0.014 | -0.0253 | 0.051 |
| pooled_total_under_cushion10 | 2724 | 134 | 5 | 0.897 | 0.935 | 0.019 | -0.039 | -0.0523 | 0.103 |
| pooled_total_over_cushion10 | 330 | 68 | 4 | 0.921 | 0.952 | 0.017 | -0.031 | -0.0432 | 0.079 |
| pooled_all_cushion10 | 4350 | 143 | 5 | 0.913 | 0.941 | 0.018 | -0.028 | -0.0407 | 0.087 |
| pooled_game_spread_cushion10_veto_pace_ge1.3_removed | 901 | 136 | 5 | 0.956 | 0.950 | 0.016 | +0.006 | -0.0045 | 0.044 |
| pooled_game_spread_cushion10_veto_erosion_ge5_removed | 960 | 131 | 5 | 0.945 | 0.948 | 0.015 | -0.003 | -0.0144 | 0.055 |
| pooled_game_spread_cushion10_veto_both_removed | 664 | 125 | 5 | 0.955 | 0.949 | 0.015 | +0.006 | -0.0038 | 0.045 |
| placebo_game_spread_no_cushion | 12 | 8 | 3 | 0.917 | 0.917 | 0.029 | +0.000 | -0.0056 | 0.083 |
| placebo_total_under_no_cushion | 0 | - | - | - | - | - | - | - | - |
| pooled_spread06_sensitivity | 1296 | 138 | 5 | 0.945 | 0.950 | 0.016 | -0.005 | -0.0157 | 0.055 |

- Pooled GAME/SPREAD cushion>=10 date-clustered 95% CI (5 date clusters): ROI/$1=-0.01565545551458666, CI=[-0.05298969792264768, 0.021678786893474366]. CI crosses zero / negative; <15 dates, no live dual baseline.
- BH screen across 49 cells (n>=30; game-effective screen only, NOT a pass): min q=0.3096727874764299; profitable n>=50 cells=5.
- Top corrected cells by ROI/$1 staked (descriptive; repeated snapshots and 5 dates only):

| series_side | window | cushion>= | n | games | dates | hit | mean ask | spread | hit-ask | ROI/$1 | blowup |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| GAME_YES | 15-20min | 5 | 74 | 39 | 5 | 0.973 | 0.920 | 0.010 | +0.053 | +0.0474 | 0.027 |
| GAME_NO | 10-15min | 5 | 37 | 23 | 5 | 0.973 | 0.925 | 0.010 | +0.048 | +0.0421 | 0.027 |
| GAME_YES | 15-20min | 10 | 45 | 25 | 5 | 0.956 | 0.924 | 0.010 | +0.032 | +0.0237 | 0.044 |
| SPREAD_NO | 0-5min | 10 | 41 | 37 | 4 | 1.000 | 0.973 | 0.020 | +0.027 | +0.0175 | 0.000 |
| TOTAL_OVER | 10-15min | 15 | 93 | 28 | 4 | 0.978 | 0.956 | 0.017 | +0.023 | +0.0138 | 0.022 |
| TOTAL_OVER | 0-5min | 5 | 70 | 50 | 5 | 0.971 | 0.955 | 0.018 | +0.017 | +0.0085 | 0.029 |
| SPREAD_YES | 15-20min | 10 | 102 | 35 | 5 | 0.951 | 0.935 | 0.015 | +0.016 | +0.0041 | 0.049 |
| SPREAD_YES | 15-20min | 5 | 217 | 65 | 5 | 0.940 | 0.926 | 0.016 | +0.014 | +0.0025 | 0.060 |
| SPREAD_NO | 10-15min | 10 | 631 | 121 | 5 | 0.954 | 0.946 | 0.016 | +0.008 | -0.0019 | 0.046 |
| SPREAD_NO | 5-10min | 5 | 687 | 123 | 5 | 0.942 | 0.937 | 0.016 | +0.005 | -0.0047 | 0.058 |

Caveats:
- Only 5 ET dates in live NCAAB forward panel; fails the F3 >=15 ET-date gate (quote_time_log+results.jsonl is pregame-only).
- No live B1_market_close real-vig or Kalshi-mid baseline for these live rows.
- Derived mid/spread comes from paired YES/NO asks in candle_grid; no independent live bid feed is used; implied bid=1-ask_NO.
- Cushion is oriented to the bought side: GAME=backed margin; SPREAD=backed margin vs line-0.5; TOTAL=projected_total at state pace vs line-0.5.
- Date-clustered CI has only 5 date clusters; repeated same-game snapshots are correlated; game-first sensitivity is reported per cell.
- TOTAL projected final uses state-only linear pace (state_total * 2400 / elapsed_game_sec); it is not a market-implied live total.
- GAME duplicate equivalent contracts (home YES vs away NO) are canonicalized to cheapest ask; SPREAD/TOTAL rungs remain distinct contracts.
- Exact ceil taker fee per contract = ceil(7*p*(1-p))/100; ROI per $1 staked = mean((y-cost)/cost), portfolio ROI also reported.
- No maker-fill simulation: raw shadow_quotes.db was offloaded; standardized shadow_sim.parquet (9,989 rows) exists but is not a live 2H quote panel and no maker claim is made.
- Descriptive snapshot only; NOT an EDGE/DEPLOYABLE FIX claim.

## Walk-forward p_model (capture scoreboard snapshots, state-only)
- expanding by ET slate_date; bands sec[0,300,600,900,1200+] x abs_margin[0,5,10,15,20,30,inf]; Laplace (w+1)/(n+2); first ET date p=0.5, excluded from OOS Brier.
- OOS rows (excluding first ET date)=8271; Brier p_model=0.0807 vs flat 0.5=0.2500 (flat is not a market baseline).

## Guardrails / what was NOT claimed
- No synthetic-ask ROI; no translated_main_fair ROI (631,421 translated_main_fair rows in fs_parlay_legs globally, used=0); no real-vig live consensus baseline claimed.
- Live Kalshi asks used only for descriptive 5-date snapshot; no ROI/EDGE/DEPLOYABLE claim.
- No maker-ROI claim; raw shadow_quotes.db was offloaded, standardized shadow_sim.parquet exists (9,989 rows) but no live maker simulation was run.
- ET slate dates via America/New_York; Nov 28-29 excluded in historical fits; exact ceil taker fee; derived spread<=0.05; no SQLite opened/written; no bets/RFQs; no live models/recorders touched; no git commit/push.

## Forward shadow spec
- **needed**: Live NCAAB Kalshi total/spread ladder quotes with both YES/NO asks (implied bid/mid) joined to live_state_v1 at each snapshot; 15+ ET slate dates.
- **decision_time**: Each 2H scoreboard snapshot (1-min dedup) with line-relative cushion>=10, ask 0.85-0.98, derived spread<=0.05, non-degenerate.
- **label**: Contract settlement y with exact line semantics: SPREAD wins if backed margin > line-0.5; TOTAL YES over if final total > line-0.5; GAME if backed team wins.
- **evaluation**: F3-only forward shadow: log ask_yes, ask_no, derived spread/mid at snapshot; taker fee-adjusted ROI per $1 staked; date/game clustered CI; BH across declared cells; dual baseline vs live Kalshi mid and B1 real-vig where available; maker sim only via maker_fill_simulator.py on standardized shadow_sim if a maker claim is ever made.
- **veto**: Intentional-foul blowup veto: suppress under/leader-cushion on late scoring acceleration (last4m rate >1.5x mid-2H and >=10 pts) or margin collapse risk; capture has no direct team-foul field.

## Verdict
**INCONCLUSIVE** — Live NCAAB Kalshi candles exist for only 5 ET dates (2026-12-11..15; 193,378 candle_grid rows = 96,689 paired YES/NO snapshots, 38,464 pairs in period 2) and fail the 15+ ET-date F3 gate; there is no live B1/Kalshi-mid baseline and quote_time_log+results.jsonl is pregame-only. Paired asks DO allow derived mid/spread (spread<=0.05 verifiable) and proper line-relative cushion accounting. Under this corrected accounting, pooled 2H cushion boosters (ask .85-.98, derived spread<=.05, cushion>=10) have fee-adjusted ROI per $1 staked near/below zero with 5-date clustered CI crossing zero; no cell survives BH (screen only) and placebos/vetoes do not establish edge. Historical halftime feature tests are outcome-only; B1 context for F1/F2 is pregame, not a simultaneous halftime line, and F3 has no B1; no executable EDGE/DEPLOYABLE claim. No maker-ROI claim (raw shadow_quotes.db was offloaded; standardized shadow_sim.parquet exists but no live maker simulation invoked).
