# FBQ-968: NHL cross-team stack: opposing goalie saves over with skater SOG overs versus market pricing

**Verdict: INCONCLUSIVE (EDGE=False, DEPLOYABLE_FIX=False; confidence: High that the required priced pair cannot be tested locally: odds_hist prop_lines and every other checked local quote source have zero NHL goalie-saves markets (0 paired ET dates vs required 15). Moderate on the descriptive empirical dependence result (2 full seasons + partial 2026-27, no prices).)**
**Run:** 2026-12-30T04:59:38.848794+00:00. Research only: no bets, no trading APIs, no DB writes, no live edits, no git push.

## 0. Bottom line (strongest counterargument first)

1. **Strongest counterargument:** the market may already price the cross-team mechanical link (every opposing SOG is a save or a goal), and fees plus spread may exceed any remaining advantage. The decisive blocker is stronger: **no NHL goalie-saves market exists in odds_hist or any checked local quote source**.
2. **Primary gate fails immediately:** `data/odds_hist.db` `prop_lines` for NHL has `player_shots_on_goal` (41,796 rows / 305 UT dates) and `player_points` (23,032 rows), but **0 goalie-saves rows**. Paired goalie-saves + skater-SOG price dates = **0 < 15**. Under the brief's stop rule the pricing/ROI test is **INCONCLUSIVE**; no synthetic prices, no `translated_main_fair`, no ROI or EDGE claim.
3. **Other local quote sources agree:** parent contracts_lines has only player_points and player_shots_on_goal; Kalshi combo legs/legs_all/real_kalshi_combos/quote_time_log/results have NHL series KXNHLPTS, KXNHLGOAL, KXNHLAST, KXNHLTOTAL, KXNHLSPREAD, KXNHLGAME (and KXNHLTEAMTOTAL/KXNHL1PSPREAD in combos) - no saves or SOG series. `research/strategy_lab/shadow_quotes.db` is 0 bytes, so no maker-fill claim is made.
4. **Empirical dependence is positive and directionally stable across the 2 full seasons + partial 2026-27 (descriptive, unpriced):** saves and opposing ex-ante top-1 shooter SOG are positively correlated; joint over (saves>=25 & top1 SOG>=3) exceeds the independent product consistently. This is mechanical expectation, not an edge proof because no saves price exists to compare against.
5. **Unpriced feature check:** 2 of 7 strict-prior candidates pass BH q<=0.05 and Holm<=0.05; diagnostic only, no executable ROI.
6. **Dec-2026 F3 canonical Design B:** global coverage gate = PASS (21 ET dates / 32217 joined tickers). Joined NHL series is KXNHLPTS only; no saves/SOG tickers -> F3 **INCONCLUSIVE** for this pair.
7. **Two next branches:** (i) obtain paired saves+SOG real quotes on >=15 ET dates and run the frozen fee-adjusted OOS ROI test; (ii) build a full-season shift/PBP panel with starting goalie and game-state context to test dependence heterogeneity once saves lines exist.

## 1. Data and market audit (verified, read-only)

| Source | Verified result |
|---|---|
| `data/odds_hist.db` prop_lines (URI `?mode=ro`, PRAGMA query_only=ON) | NHL markets: player_shots_on_goal rows=41796 players=542 events=389 dates=2023-10-10..2026-10-21; player_points rows=23032 players=729 events=389 dates=2023-10-10..2026-10-21. saves_market_rows=0, sog_market_rows=41796 |
| `research/feature_mart/prop_lines/sport=icehockey_nhl/part-0.parquet` | markets=player_shots_on_goal (n=41796, dates=305, 2023-10-10..2026-10-20), player_points (n=23032, dates=305, 2023-10-10..2026-10-20); has_saves=False |
| `research/freebuff_runs/fs_nhl_work/contracts_lines.parquet` | markets=player_points (n=7572, dates=305, 2023-10-10..2026-10-20), player_shots_on_goal (n=6726, dates=305, 2023-10-10..2026-10-20); has_saves=False |
| Kalshi `kalshi_combo_legs.parquet` (NHL) | series=KXNHLPTS (1837), KXNHLGOAL (1030), KXNHLAST (266), KXNHLTOTAL (234), KXNHLSPREAD (210), KXNHLGAME (89); has_saves_or_sog=False |
| `data/real_kalshi_combos.jsonl` | NHL series=KXNBA3PT (170), KXNBA3PTPROT (164), KXNBAAST (36), KXNBAASTPROT (32), KXNBAGAME (28), KXNBAPTS (21), KXNBATEAMTOTAL (20), KXNBASPREAD (17), KXNCAAMBGAME (15), KXNBAREBPROT (15), KXNBAREB (13), KXNBAPTSPROT (11), KXNHLSPREAD (9), KXNHLGOAL (7), KXNHLPTS (7), KXNBA1HSPREAD (7), KXNCAAMBSPREAD (5), KXNBATOTAL (5), KXNFLRECYDS (4), KXNBASTL (4); lines_containing_SAVE=7 (none are saves markets) |
| `research/model_continuous/quote_time_log/log/*.parquet` | NHL series in F3 window: KXNHLPTS (2416 tickers / 15 dates); global coverage={'tickers': 32217, 'dates': 21, 'mn': Timestamp('2026-12-03 00:00:00'), 'mx': Timestamp('2026-12-26 00:00:00')} |
| `research/strategy_lab/shadow_quotes.db` | size=0 bytes (empty; no maker-ROI claim) |
| `research/forward_tracker/results.jsonl` | finalized joined tickers in F3 window; only NHL series present is KXNHLPTS |

## 2. Preregistered primary gate (from brief)

Preregistration before scoring: primary test would pair goalie-saves over with opposing skater SOG over, price with real-vig consensus / real Kalshi asks, exact ceil taker fee, spread<=0.05, and require fee-adjusted OOS ROI > 0 with both game- and ET-date-clustered 95% bootstrap CI lower bounds > 0, BH q<=0.05, Holm<=0.05, n>=50 over >=15 ET dates, consistent direction across folds, and Brier/log-loss beats B1_market_close and Kalshi mid versus a price-matched placebo.
**Gate 1 result:** paired price ET dates = 0 < 15 required. **Stop: INCONCLUSIVE** on pricing/ROI.
No real-vig saves price exists, so the B1_market_close / Kalshi-mid comparison, BH/Holm across traded cells, and fee-adjusted ROI are not computable without inventing prices. No prediction CSV is written.

## 3. Empirical dependence by season (descriptive, unpriced actuals)

Data: 2024-25 and 2025-26 goalie-games from `research/analysis/nhl_goalies.pkl` (1,312 games each), 2026-27 from `nhl_goalies.pkl` through 2026-10-20 plus `fs_nhl_work/box_goalies.parquet` for 2026-10-21..2026-12-22. Overlap audit: {'overlap_team_games': 58, 'saves_exact_match_rate': 0.9827586206896551, 'sa_exact_match_rate': 0.9827586206896551}. Opposing skater: ex-ante top-1 by strictly-prior `sog_rate60_prior` with `n_prior>=3` from `fs_nhl_work/panel.parquet`. Nov 28-29, 2026 excluded (30 rows); rows=6410, games=3205, ET dates=426; missing top1=2.

| Season | Team-games | Games | Dates | Mean saves | Mean opp top1 SOG | Pearson r (top1) [game CI; date CI] | Pearson r (team SOG) | Spearman rho | P(saves>=25) | P(top1 SOG>=3) | Joint P | Independent product | Joint/Product [game CI; date CI] | P(saves>=25|top1>=3) vs <3 |
|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---|---|
| 2024-25 | 2624 | 1312 | 178 | 24.68 | 2.68 | 0.2682 [0.2310, 0.3059; 0.2316, 0.3032] | 0.8437 | 0.2717 | 0.5000 | 0.4832 | 0.2896 | 0.2416 | 1.1987 [1.1594, 1.2404; 1.1594, 1.2400] | 59.94% vs 40.71% (diff 0.1923) |
| 2025-26 | 2624 | 1312 | 167 | 24.16 | 2.66 | 0.2422 [0.2041, 0.2820; 0.2032, 0.2783] | 0.8494 | 0.2414 | 0.4718 | 0.4882 | 0.2710 | 0.2303 | 1.1764 [1.1350, 1.2193; 1.1412, 1.2134] | 55.50% vs 39.24% (diff 0.1626) |
| 2026-27 | 1160 | 580 | 81 | 23.70 | 2.62 | 0.2444 [0.1873, 0.2981; 0.1867, 0.3010] | 0.8505 | 0.2326 | 0.4569 | 0.4716 | 0.2578 | 0.2155 | 1.1964 [1.1290, 1.2691; 1.1269, 1.2705] | 54.66% vs 37.68% (diff 0.1698) |
| pooled_2024-25..2026-27 | 6408 | 3204 | 426 | 24.29 | 2.66 | 0.2536 [0.2289, 0.2773; 0.2295, 0.2774] | 0.8476 | 0.2520 | 0.4806 | 0.4831 | 0.2762 | 0.2322 | 1.1894 [1.1626, 1.2165; 1.1664, 1.2152] | 57.17% vs 39.55% (diff 0.1762) |

**Stability check:** r(2024-25) - r(2025-26) = 0.0260 (game-bootstrap 95% CI [-0.0285, 0.0770]); sign consistency positive across seasons = True. Positive dependence is mechanical (more opposing shots create more save chances); this does not show the market misprices it.

## 4. Mandatory feature discovery (unpriced dependence diagnostic)

Because no saves price exists, no priced sweep is possible. As a diagnostic, 7 strict-prior candidates were WF-tested on the joint-over target `1(saves>=25 & opposing top-1 SOG>=3)` across folds F1 (train 2024-25 -> test 2025-26) and F2 (train 2024-25+2025-26 -> test 2026-27), with 2026-12-22 max date and Nov 28-29 excluded. Baseline = independence product from training marginals. Univariate logistic models, pooled OOS, game- and ET-date-clustered bootstrap 95% CIs, BH/Holm across the 7 candidates. Diagnostic only.

| Candidate (verified panel column) | n OOS | dBrier vs independence | Game CI95 | Date CI95 | bootstrap p (one-sided) | BH q | Holm p | Promoted |
|---|---:|---:|---|---|---:|---:|---:|---|
| opp_top1_rate60_prior | 3784 | +0.00242 | [+0.00076, +0.00414] | [+0.00074, +0.00406] | 0.0035 | 0.0122 | 0.0245 | True |
| opp_team_sog_f10 | 3784 | +0.00139 | [-0.00023, +0.00310] | [-0.00027, +0.00296] | 0.0470 | 0.1096 | 0.2349 | False |
| goal_team_sog_a10 | 3784 | +0.00224 | [+0.00070, +0.00383] | [+0.00070, +0.00378] | 0.0035 | 0.0122 | 0.0245 | True |
| g_close_tot | 3784 | +0.00030 | [-0.00123, +0.00189] | [-0.00115, +0.00172] | 0.3293 | 0.3558 | 1.0000 | False |
| g_close_p_ml | 3784 | +0.00033 | [-0.00095, +0.00156] | [-0.00095, +0.00148] | 0.2924 | 0.3558 | 1.0000 | False |
| goal_goalie_b2b | 3784 | +0.00021 | [-0.00106, +0.00149] | [-0.00105, +0.00137] | 0.3558 | 0.3558 | 1.0000 | False |
| goal_travel_km | 3784 | +0.00033 | [-0.00095, +0.00161] | [-0.00096, +0.00147] | 0.2924 | 0.3558 | 1.0000 | False |
| FULL_7 | 3784 | +0.00405 | [+0.00209, +0.00608] | [+0.00220, +0.00587] | 0.0010 | n/a | n/a | False |

**Result:** 2 of 7 candidates pass BH q<=0.05 and Holm<=0.05. Fold details are in the JSON. All candidates come from verified `fs_nhl_work/panel.parquet` strictly-prior columns; local `feature_mart/pbp` covers only 2 dates (21 games), so it cannot support multi-season WF feature tests.

## 5. Dec-2026 F3 canonical Design B (secondary execution check)

Canonical split loaded from `research/freebuff_runs/fbq911_canonical_dec2026_split.json` (design=B, audit_window={'start': '2026-12-03', 'end': '2026-12-27'}). Global F3 joined coverage (quote_time_log x finalized results, ET dates 2026-12-03..2026-12-26, UTC->America/New_York): {'tickers': 32217, 'dates': 21, 'mn': Timestamp('2026-12-03 00:00:00'), 'mx': Timestamp('2026-12-26 00:00:00')}; global gate=True. NHL joined series: [{'series': 'KXNHLPTS', 'tickers': 2416, 'dates': 15, 'mn': Timestamp('2026-12-03 00:00:00'), 'mx': Timestamp('2026-12-26 00:00:00')}]. No goalie-saves or skater-SOG tickers exist in the quote log or settled results, so the canonical Design B folds contain 0 eligible saves+SOG pairs. **F3 is INCONCLUSIVE for this pair** (not a coverage pass for this market because the market itself is absent).

## 6. Guardrails and artifacts

- SQLite opened only read-only (`file:...?mode=ro`, `PRAGMA query_only=ON`); no writes/vacuum/checkpoint. No recorder, port 8787, daemon, or live model touched.
- No `translated_main_fair` or synthetic-ask rows; no ROI/EDGE claim; no maker claim (`shadow_quotes.db` 0 bytes); no bets/APIs; no secrets printed.
- All dates converted to America/New_York ET; Nov 28-29, 2026 excluded from fit; Dec 27+ holdout not read.
- No prediction CSV written because verdict is INCONCLUSIVE (kept only for EDGE or DEPLOYABLE FIX).
- JSON: `research/freebuff_runs/fbq968_corr_nhl_goalie_saves_vs_opponent_skater_sog_stack.json`; script: `research/freebuff_runs/fbq968_corr_nhl_goalie_saves_vs_opponent_skater_sog_stack.py`.

