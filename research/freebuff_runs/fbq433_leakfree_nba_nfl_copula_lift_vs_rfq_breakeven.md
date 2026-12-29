# FBQ-433 — Leak-Free Pregame Gaussian/Student-t/Clayton/Gumbel Copulas for NBA & NFL Stack Pairs vs Kalshi Same-Game RFQ Cut

**Verdict:** **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).

**Strongest counterargument (lead):** Kalshi RFQ market makers may already tax same-game positive stacks: the empirical same-game RFQ cut benchmark comes only from large multi-leg pregame fills (no 2-leg all-same-game pregame quote exists; median n_legs~34.0, NBA same-game pair-weighted median cut~1.987 vs cross-game~1.833). NBA pregame close total/implied team total are missing; NFL exact QB pass-yds prop and NFL F3 player-prop quotes are absent; historical consensus/book rows have no Kalshi bid/ask spread. Any copula Brier lift therefore may not clear a multi-leg RFQ markup hurdle, and any positive unadjusted cell is fragile.

## 1. Gate and headline
- Real-vig NBA walk-forward F1 (2023-24 -> 2024-25), F2 (2023-24..2024-25 -> 2025-26), and zero-refit F3 Dec-2026 real Kalshi (quote_time_log + results.jsonl, ET slate dates) were evaluated with game+date clustered bootstrap B=2000, BH and Holm multiplicity correction.
- Deployable calibration hypotheses: 0; EDGE ROI wins: 0; ROI family size: 32.
- Edge criterion: positive selected net combo ROI after empirical same-game RFQ cut + exact ceil taker fee in F1 and F2 with both BH and Holm q<=0.05 and both cluster CIs >0, plus positive F3 ROI with both cluster CIs >0 (n_trades>=30).
- Confidence levels: 95% percentile bootstrap CIs (game-clustered and date-clustered separately); p_composite=max(p_gid,p_date); loss p is one-sided H0: model-independence diff>=0; ROI p is one-sided H0: ROI<=0.

## 2. Data, coverage, and guardrail audit
- NBA historical real-vig consensus_main main rung (alt_dist=0): raw main-line rows=147886, base join match=1.0, paired-side rows=73146, DNP dropped=0, Nov 28-29 excluded rows=1594; translated_main_fair rows used=0.
- NBA liquidity: NBA historical consensus_main: best-line overround proxy best_po+best_pu-1 <= 0.05 (no Kalshi bid/ask spread exists historically); F3 real Kalshi ask-bid <= 0.05; primary pass legs=50263 / games=1279; strict 2*(ask-fair)<=0.05 pass legs=1933 / games=964.
- NBA pregame features: spread=spread_proxy_home (pregame rating-based spread proxy); pace=pace_game; close_total=MISSING from fs_nba_base (no total_line; f_total NaN); implied_team_total=MISSING from fs_nba_base. Strata: NBA: scoring-env fast if pace_game>=100.7 (F3 total_line>=222.5) else slow; spread close if |spread|<=6.0 else blowout; primary counts={'fast_blowout': 14275, 'slow_blowout': 13511, 'slow_close': 11706, 'fast_close': 10771}.
- NFL: market counts={'player_reception_yds': 21145, 'player_rush_yds': 10105, 'player_receptions': 9788}; pass-yds prop present=False; exact QB pass-yds + WR1 rec-yds = UNTESTABLE (no real-vig passing-yards prop quotes/lines). historical book_contract main-line rows=32792, join match=1.0, strict spread<=0.05 pass legs=377 / games=264 (zero QB-WR1 pairs); NFL panel labeled exploratory and excluded from EDGE gates.
- NFL pregame features available: {'close_total': 'total_line', 'spread': 'team_spread/abs_spread', 'implied_team_total': 'team_implied_total', 'pace_proxy': 'team_pass_rate_ewm5'}; strata=NFL: high_total if total_line>=43.5 else low_total; close if abs_spread<=4.0 else blowout; counts={'high_total_close': 4778, 'high_total_blowout': 4587, 'low_total_close': 3845, 'low_total_blowout': 3089}.
- F3 Dec-2026 real Kalshi: quote_time_log sports=[{'sport': 'NBA', 'rows': 1267142, 'snapshots': 457, 'series_n': 7}, {'sport': 'NCAAB', 'rows': 1201110, 'snapshots': 454, 'series_n': 3}, {'sport': 'NFL', 'rows': 108098, 'snapshots': 308, 'series_n': 3}, {'sport': 'NHL', 'rows': 308424, 'snapshots': 430, 'series_n': 4}]; quote_time_log Dec ET dates={'NBA': {'n_dec_et_dates': 19, 'date_min': '2026-12-03', 'date_max': '2026-12-25'}, 'NCAAB': {'n_dec_et_dates': 20, 'date_min': '2026-12-03', 'date_max': '2026-12-23'}, 'NFL': {'n_dec_et_dates': 11, 'date_min': '2026-12-03', 'date_max': '2026-12-25'}, 'NHL': {'n_dec_et_dates': 19, 'date_min': '2026-12-03', 'date_max': '2026-12-22'}}; results binary tickers=30434 (scalar dropped=365); NBA prop rows after DNP=26817 across ET dates=16 (2026-12-03..2026-12-23), games=104, date coverage gate ok=True; box UTC->ET dates=22, DNP matched dropped=0, injury out dropped=0; F3 main-line legs=5060.
- F3 NFL: quote_time_log NFL series only ['KXNFLGAME', 'KXNFLSPREAD', 'KXNFLTOTAL']; NFL player-prop quote rows=0; NFL F3 pair families UNMATCHED.
- Empirical RFQ cuts from data/real_kalshi_combos.jsonl: qualifying pregame fills=224; all-same-game fills=1; two-leg all-same-game fills=0; n_legs quantiles=[14.3, 21.0, 34.0, 48.25, 67.70000000000002]; definition=cut_obs = RFQ fill yes_price / product(leg side asks); pregame fills only; Nov 28-29 and in-game rows excluded; no 2-leg all-same-game pregame RFQ fill exists in the log..
  - NBA same-game pair-weighted cut: n_combos=168, weighted median=1.987, combo-CI=[1.6501103536555932, 3.5451448034265685], date-CI=[1.5315450553645262, 2.7421746219750487], q25/q75=1.387/3.989, unweighted combo median=1.559 combo-CI=[1.4614009278512305, 1.7509128302749692]; cross-game weighted median=1.833 combo-CI=[1.6105857798745613, 2.2245468642188464] date-CI=[1.5257994528642045, 2.5602830306678013]; same-minus-cross weighted median=0.154.
  - NFL same-game pair-weighted cut: n_combos=10, weighted median=1.366, combo-CI=[0.9639098172204196, 5.98452864681645], date-CI=[0.9639098172204196, 1.9894433878748228], q25/q75=0.964/1.989, unweighted combo median=1.203 combo-CI=[0.9703715745935118, 2.0425206425339737]; cross-game weighted median=1.601 combo-CI=[0.9703715745935118, 5.98452864681645] date-CI=[0.9639098172204196, 1.9894433878748228]; same-minus-cross weighted median=-0.235.

## 3. Pair/triple family definitions and OOS design
- `nba_ast_pts_teammate` (L2): NBA same-team primary AST + top-2 PTS teammates.
- `nba_pts_pts_opposite` (L2): NBA opposite-team top-2 PTS pace-coupled.
- `nba_reb_reb_teammate` (L2): NBA same-team top-2 REB cannibalization.
- `nba_ast_pts_pts_teammate` (L3): NBA same-team primary AST + two PTS teammates.
- `nfl_qb_rush_wr1_rec_teammate` (L2): NFL same-team QB rush-yds + WR1 rec-yds (closest real-vig proxy; pass-yds prop absent).
- `nfl_wr1_wr2_rec_teammate` (L2): NFL same-team WR1 + WR2 rec-yds.
- `nfl_qb_wr1_wr2_rush_rec_rec` (L3): NFL same-team QB rush-yds + WR1 + WR2 rec-yds.
- Pair/triple direction cases: NBA/NFL 2-leg evaluated as YES/YES and NO/NO; 3-leg as YES (all-over/all-side) and NO (all-under).
- Marginals are real-vig fair side probabilities (NBA consensus_main, NFL book_contract); copula models are Gaussian, Student-t (df in 3/5/10), Clayton, Gumbel, fit strictly on train seasons within leak-free pregame strata; independence is the marginal-product baseline. F3 is zero-refit applying final historical-within-stratum parameters.
- F1/F2 pregame strata for NBA use pace_game/total proxy and |spread|; NFL uses close total and |spread|. NBA close total and implied team total are absent from fs_nba_base and documented as missing.

## 4. OOS joint Brier / log-loss and fee-adjusted RFQ ROI (NBA primary, gate-eligible)
Each row is a cell (family/direction/model). dBrier = copula minus independence (negative is better); dLL = copula minus independence log-loss. CIs are 95% game-clustered / date-clustered bootstrap intervals. p_comp=max(p_gid,p_date) one-sided; BH/Holm adjusted across all evaluated copula tests.
### F1 (NBA primary; showing top 12 of 32 cells by Brier p_composite; full grid in JSON)
| Family | Dir | Model | n | dBrier [gidCI / dateCI] | Brier p | BH q | Holm q | dLL [gidCI / dateCI] | LL p | LL BH | LL Holm |
|---|---|---|---:|---|---:|---:|---:|---|---:|---:|---:|
| nba_reb_reb_teammate | YES/YES | gaussian | 854 | -0.00145 [-0.0028,-0.0001] / [-0.0027,-0.0002] | 0.0140 | 0.5856 | 1.0000 | -0.00402 [-0.0077,-0.0004] / [-0.0074,-0.0006] | 0.0120 | 0.5937 | 1.0000 |
| nba_reb_reb_teammate | YES/YES | student_t | 854 | -0.00145 [-0.0028,-0.0001] / [-0.0027,-0.0002] | 0.0140 | 0.5856 | 1.0000 | -0.00401 [-0.0077,-0.0004] / [-0.0074,-0.0006] | 0.0125 | 0.5937 | 1.0000 |
| nba_pts_pts_opposite | NO/NO | gaussian | 1714 | -0.00069 [-0.0015,0.0002] / [-0.0016,0.0002] | 0.0610 | 0.5856 | 1.0000 | -0.00178 [-0.0040,0.0004] / [-0.0040,0.0005] | 0.0625 | 0.5937 | 1.0000 |
| nba_pts_pts_opposite | NO/NO | student_t | 1714 | -0.00069 [-0.0015,0.0002] / [-0.0016,0.0002] | 0.0620 | 0.5856 | 1.0000 | -0.00178 [-0.0040,0.0005] / [-0.0041,0.0005] | 0.0630 | 0.5937 | 1.0000 |
| nba_pts_pts_opposite | NO/NO | gumbel | 1714 | -0.00063 [-0.0015,0.0002] / [-0.0015,0.0002] | 0.0700 | 0.5856 | 1.0000 | -0.00164 [-0.0038,0.0005] / [-0.0038,0.0005] | 0.0730 | 0.5937 | 1.0000 |
| nba_pts_pts_opposite | NO/NO | clayton | 1714 | -0.00063 [-0.0015,0.0002] / [-0.0015,0.0002] | 0.0730 | 0.5856 | 1.0000 | -0.00162 [-0.0038,0.0006] / [-0.0038,0.0005] | 0.0755 | 0.5937 | 1.0000 |
| nba_reb_reb_teammate | YES/YES | gumbel | 854 | -0.00029 [-0.0011,0.0005] / [-0.0012,0.0006] | 0.2639 | 0.8717 | 1.0000 | -0.00081 [-0.0030,0.0012] / [-0.0031,0.0014] | 0.2449 | 0.9643 | 1.0000 |
| nba_reb_reb_teammate | YES/YES | clayton | 854 | -0.00021 [-0.0011,0.0006] / [-0.0011,0.0007] | 0.3168 | 0.8774 | 1.0000 | -0.00060 [-0.0028,0.0014] / [-0.0029,0.0016] | 0.3038 | 0.9879 | 1.0000 |
| nba_ast_pts_teammate | NO/NO | gumbel | 1101 | -0.00005 [-0.0018,0.0018] / [-0.0019,0.0019] | 0.4893 | 0.9614 | 1.0000 | -0.00018 [-0.0045,0.0044] / [-0.0048,0.0048] | 0.4838 | 0.9940 | 1.0000 |
| nba_ast_pts_teammate | NO/NO | gaussian | 1101 | -0.00004 [-0.0018,0.0018] / [-0.0019,0.0019] | 0.4928 | 0.9614 | 1.0000 | -0.00016 [-0.0045,0.0045] / [-0.0048,0.0049] | 0.4853 | 0.9940 | 1.0000 |
| nba_ast_pts_teammate | NO/NO | student_t | 1101 | -0.00003 [-0.0018,0.0018] / [-0.0019,0.0020] | 0.4943 | 0.9614 | 1.0000 | -0.00015 [-0.0045,0.0045] / [-0.0048,0.0049] | 0.4878 | 0.9940 | 1.0000 |
| nba_ast_pts_teammate | NO/NO | clayton | 1101 | -0.00002 [-0.0018,0.0018] / [-0.0019,0.0019] | 0.4988 | 0.9614 | 1.0000 | -0.00012 [-0.0045,0.0045] / [-0.0048,0.0048] | 0.4923 | 0.9940 | 1.0000 |

### F2 (NBA primary; showing top 12 of 32 cells by Brier p_composite; full grid in JSON)
| Family | Dir | Model | n | dBrier [gidCI / dateCI] | Brier p | BH q | Holm q | dLL [gidCI / dateCI] | LL p | LL BH | LL Holm |
|---|---|---|---:|---|---:|---:|---:|---|---:|---:|---:|
| nba_ast_pts_pts_teammate | NO | clayton | 345 | -0.00191 [-0.0044,0.0004] / [-0.0042,0.0003] | 0.0490 | 0.5856 | 1.0000 | -0.00774 [-0.0176,0.0015] / [-0.0169,0.0011] | 0.0415 | 0.5937 | 1.0000 |
| nba_ast_pts_pts_teammate | NO | gaussian | 345 | -0.00185 [-0.0043,0.0004] / [-0.0041,0.0003] | 0.0495 | 0.5856 | 1.0000 | -0.00750 [-0.0173,0.0017] / [-0.0166,0.0012] | 0.0480 | 0.5937 | 1.0000 |
| nba_ast_pts_pts_teammate | NO | student_t | 345 | -0.00186 [-0.0043,0.0004] / [-0.0041,0.0003] | 0.0495 | 0.5856 | 1.0000 | -0.00752 [-0.0174,0.0017] / [-0.0166,0.0012] | 0.0485 | 0.5937 | 1.0000 |
| nba_ast_pts_pts_teammate | NO | gumbel | 345 | -0.00203 [-0.0049,0.0006] / [-0.0047,0.0005] | 0.0585 | 0.5856 | 1.0000 | -0.00814 [-0.0194,0.0025] / [-0.0186,0.0020] | 0.0560 | 0.5937 | 1.0000 |
| nba_ast_pts_teammate | NO/NO | clayton | 1180 | -0.00103 [-0.0024,0.0004] / [-0.0024,0.0004] | 0.0740 | 0.5856 | 1.0000 | -0.00256 [-0.0060,0.0010] / [-0.0062,0.0011] | 0.0800 | 0.5937 | 1.0000 |
| nba_ast_pts_teammate | NO/NO | gaussian | 1180 | -0.00102 [-0.0024,0.0004] / [-0.0024,0.0004] | 0.0770 | 0.5856 | 1.0000 | -0.00252 [-0.0060,0.0010] / [-0.0061,0.0012] | 0.0855 | 0.5937 | 1.0000 |
| nba_ast_pts_teammate | NO/NO | student_t | 1180 | -0.00102 [-0.0024,0.0004] / [-0.0024,0.0004] | 0.0780 | 0.5856 | 1.0000 | -0.00252 [-0.0060,0.0010] / [-0.0061,0.0012] | 0.0860 | 0.5937 | 1.0000 |
| nba_ast_pts_teammate | NO/NO | gumbel | 1180 | -0.00101 [-0.0024,0.0004] / [-0.0024,0.0004] | 0.0800 | 0.5856 | 1.0000 | -0.00249 [-0.0059,0.0010] / [-0.0061,0.0012] | 0.0885 | 0.5937 | 1.0000 |
| nba_pts_pts_opposite | NO/NO | gaussian | 1666 | -0.00039 [-0.0010,0.0002] / [-0.0010,0.0002] | 0.1114 | 0.5856 | 1.0000 | -0.00103 [-0.0026,0.0006] / [-0.0027,0.0006] | 0.1069 | 0.5937 | 1.0000 |
| nba_pts_pts_opposite | NO/NO | student_t | 1666 | -0.00039 [-0.0010,0.0002] / [-0.0010,0.0002] | 0.1124 | 0.5856 | 1.0000 | -0.00103 [-0.0026,0.0006] / [-0.0027,0.0006] | 0.1084 | 0.5937 | 1.0000 |
| nba_pts_pts_opposite | NO/NO | gumbel | 1666 | -0.00039 [-0.0010,0.0002] / [-0.0010,0.0002] | 0.1129 | 0.5856 | 1.0000 | -0.00103 [-0.0026,0.0005] / [-0.0027,0.0006] | 0.1094 | 0.5937 | 1.0000 |
| nba_pts_pts_opposite | NO/NO | clayton | 1666 | -0.00039 [-0.0010,0.0002] / [-0.0010,0.0002] | 0.1179 | 0.5856 | 1.0000 | -0.00102 [-0.0026,0.0006] / [-0.0027,0.0006] | 0.1154 | 0.5937 | 1.0000 |

### F3 (NBA primary; showing top 12 of 32 cells by Brier p_composite; full grid in JSON)
| Family | Dir | Model | n | dBrier [gidCI / dateCI] | Brier p | BH q | Holm q | dLL [gidCI / dateCI] | LL p | LL BH | LL Holm |
|---|---|---|---:|---|---:|---:|---:|---|---:|---:|---:|
| nba_reb_reb_teammate | NO/NO | gaussian | 208 | -0.00084 [-0.0021,0.0003] / [-0.0020,0.0002] | 0.0870 | 0.5856 | 1.0000 | -0.00151 [-0.0043,0.0016] / [-0.0043,0.0014] | 0.1709 | 0.7939 | 1.0000 |
| nba_reb_reb_teammate | NO/NO | student_t | 208 | -0.00064 [-0.0018,0.0005] / [-0.0018,0.0007] | 0.1654 | 0.7444 | 1.0000 | -0.00139 [-0.0040,0.0013] / [-0.0042,0.0019] | 0.1844 | 0.8298 | 1.0000 |
| nba_ast_pts_teammate | NO/NO | student_t | 277 | -0.00091 [-0.0031,0.0013] / [-0.0023,0.0006] | 0.2219 | 0.8717 | 1.0000 | -0.00172 [-0.0066,0.0032] / [-0.0048,0.0014] | 0.2564 | 0.9643 | 1.0000 |
| nba_ast_pts_pts_teammate | NO | student_t | 69 | -0.00245 [-0.0086,0.0032] / [-0.0080,0.0027] | 0.2389 | 0.8717 | 1.0000 | -0.00368 [-0.0176,0.0086] / [-0.0160,0.0082] | 0.3268 | 0.9879 | 1.0000 |
| nba_ast_pts_pts_teammate | NO | clayton | 69 | -0.00291 [-0.0108,0.0044] / [-0.0100,0.0036] | 0.2549 | 0.8717 | 1.0000 | -0.00432 [-0.0215,0.0114] / [-0.0205,0.0105] | 0.3363 | 0.9879 | 1.0000 |
| nba_pts_pts_opposite | YES/YES | clayton | 416 | -0.00020 [-0.0008,0.0003] / [-0.0008,0.0002] | 0.2579 | 0.8717 | 1.0000 | -0.00057 [-0.0031,0.0015] / [-0.0029,0.0009] | 0.3483 | 0.9879 | 1.0000 |
| nba_pts_pts_opposite | YES/YES | gaussian | 416 | -0.00022 [-0.0009,0.0004] / [-0.0009,0.0002] | 0.2659 | 0.8717 | 1.0000 | -0.00040 [-0.0037,0.0023] / [-0.0035,0.0016] | 0.4293 | 0.9940 | 1.0000 |
| nba_ast_pts_teammate | YES/YES | clayton | 277 | -0.00032 [-0.0013,0.0006] / [-0.0013,0.0006] | 0.2729 | 0.8730 | 1.0000 | 0.00056 [-0.0036,0.0046] / [-0.0031,0.0041] | 0.6332 | 0.9940 | 1.0000 |
| nba_ast_pts_teammate | NO/NO | clayton | 277 | -0.00087 [-0.0035,0.0018] / [-0.0027,0.0010] | 0.2789 | 0.8730 | 1.0000 | -0.00162 [-0.0074,0.0044] / [-0.0055,0.0022] | 0.3113 | 0.9879 | 1.0000 |
| nba_ast_pts_pts_teammate | NO | gaussian | 69 | -0.00183 [-0.0075,0.0033] / [-0.0071,0.0030] | 0.2894 | 0.8774 | 1.0000 | -0.00177 [-0.0146,0.0095] / [-0.0141,0.0097] | 0.4223 | 0.9940 | 1.0000 |
| nba_ast_pts_pts_teammate | NO | gumbel | 69 | -0.00142 [-0.0066,0.0031] / [-0.0063,0.0030] | 0.3158 | 0.8774 | 1.0000 | -0.00051 [-0.0121,0.0098] / [-0.0118,0.0103] | 0.5052 | 0.9940 | 1.0000 |
| nba_pts_pts_opposite | YES/YES | gumbel | 416 | -0.00019 [-0.0010,0.0005] / [-0.0009,0.0003] | 0.3393 | 0.9220 | 1.0000 | 0.00003 [-0.0040,0.0033] / [-0.0037,0.0026] | 0.5407 | 0.9940 | 1.0000 |

### Fee-adjusted RFQ ROI (NBA eligible)
Selected trade rule: p_model > clip(q_legs*Cmed,0.01,0.99) + exact ceil taker fee; net ROI denominator = sum(cost). Cmed is the NBA same-game pair-weighted median empirical RFQ cut. Selected-trade n across all eligible cells ranges 0..10 (minimum gate n_trades=30); selected ROI is insufficient/None where n<30. Unconditional ROI (all pairs in the cell at Cmed) is shown below; top 8 cells per fold by unconditional ROI, full grid in JSON.
| Fold | Family | Dir | Model | n_test | n_sel | pass rate [gid/date CI] | ROI sel | ROI all [gid/date CI] p/BH/Holm |
|---|---|---|---|---:|---:|---|---|---|
| F1 | nba_ast_pts_teammate | NO/NO | gaussian | 1101 | 0 | 0.0154 [0.0140,0.0169] / [0.0139,0.0170] | insufficient (n=0) | -0.5048 [-0.5571,-0.4579] / [-0.5559,-0.4532] p=1.0000 BH=1.0000 Holm=1.0000 |
| F1 | nba_ast_pts_teammate | NO/NO | student_t | 1101 | 0 | 0.0155 [0.0140,0.0170] / [0.0139,0.0171] | insufficient (n=0) | -0.5048 [-0.5571,-0.4579] / [-0.5559,-0.4532] p=1.0000 BH=1.0000 Holm=1.0000 |
| F1 | nba_ast_pts_teammate | NO/NO | clayton | 1101 | 0 | 0.0158 [0.0144,0.0174] / [0.0143,0.0175] | insufficient (n=0) | -0.5048 [-0.5571,-0.4579] / [-0.5559,-0.4532] p=1.0000 BH=1.0000 Holm=1.0000 |
| F1 | nba_ast_pts_teammate | NO/NO | gumbel | 1101 | 0 | 0.0152 [0.0138,0.0167] / [0.0137,0.0168] | insufficient (n=0) | -0.5048 [-0.5571,-0.4579] / [-0.5559,-0.4532] p=1.0000 BH=1.0000 Holm=1.0000 |
| F1 | nba_ast_pts_pts_teammate | NO | gaussian | 244 | 0 | 0.0458 [0.0384,0.0533] / [0.0382,0.0534] | insufficient (n=0) | -0.5269 [-0.6644,-0.3885] / [-0.6710,-0.3773] p=1.0000 BH=1.0000 Holm=1.0000 |
| F1 | nba_ast_pts_pts_teammate | NO | student_t | 244 | 0 | 0.0457 [0.0383,0.0532] / [0.0381,0.0533] | insufficient (n=0) | -0.5269 [-0.6644,-0.3885] / [-0.6710,-0.3773] p=1.0000 BH=1.0000 Holm=1.0000 |
| F1 | nba_ast_pts_pts_teammate | NO | clayton | 244 | 0 | 0.0460 [0.0385,0.0535] / [0.0384,0.0535] | insufficient (n=0) | -0.5269 [-0.6644,-0.3885] / [-0.6710,-0.3773] p=1.0000 BH=1.0000 Holm=1.0000 |
| F1 | nba_ast_pts_pts_teammate | NO | gumbel | 244 | 0 | 0.0542 [0.0453,0.0631] / [0.0452,0.0632] | insufficient (n=0) | -0.5269 [-0.6644,-0.3885] / [-0.6710,-0.3773] p=1.0000 BH=1.0000 Holm=1.0000 |
| F2 | nba_ast_pts_pts_teammate | NO | gaussian | 345 | 0 | 0.0191 [0.0166,0.0214] / [0.0168,0.0214] | insufficient (n=0) | -0.4559 [-0.5823,-0.3219] / [-0.5831,-0.3218] p=1.0000 BH=1.0000 Holm=1.0000 |
| F2 | nba_ast_pts_pts_teammate | NO | student_t | 345 | 0 | 0.0191 [0.0166,0.0215] / [0.0168,0.0214] | insufficient (n=0) | -0.4559 [-0.5823,-0.3219] / [-0.5831,-0.3218] p=1.0000 BH=1.0000 Holm=1.0000 |
| F2 | nba_ast_pts_pts_teammate | NO | clayton | 345 | 0 | 0.0190 [0.0165,0.0213] / [0.0166,0.0213] | insufficient (n=0) | -0.4559 [-0.5823,-0.3219] / [-0.5831,-0.3218] p=1.0000 BH=1.0000 Holm=1.0000 |
| F2 | nba_ast_pts_pts_teammate | NO | gumbel | 345 | 0 | 0.0265 [0.0230,0.0297] / [0.0232,0.0298] | insufficient (n=0) | -0.4559 [-0.5823,-0.3219] / [-0.5831,-0.3218] p=1.0000 BH=1.0000 Holm=1.0000 |
| F2 | nba_ast_pts_teammate | NO/NO | gaussian | 1180 | 0 | 0.0028 [0.0026,0.0031] / [0.0026,0.0031] | insufficient (n=0) | -0.5173 [-0.5692,-0.4685] / [-0.5695,-0.4662] p=1.0000 BH=1.0000 Holm=1.0000 |
| F2 | nba_ast_pts_teammate | NO/NO | student_t | 1180 | 0 | 0.0029 [0.0026,0.0031] / [0.0026,0.0031] | insufficient (n=0) | -0.5173 [-0.5692,-0.4685] / [-0.5695,-0.4662] p=1.0000 BH=1.0000 Holm=1.0000 |
| F2 | nba_ast_pts_teammate | NO/NO | clayton | 1180 | 0 | 0.0026 [0.0024,0.0028] / [0.0024,0.0028] | insufficient (n=0) | -0.5173 [-0.5692,-0.4685] / [-0.5695,-0.4662] p=1.0000 BH=1.0000 Holm=1.0000 |
| F2 | nba_ast_pts_teammate | NO/NO | gumbel | 1180 | 0 | 0.0029 [0.0027,0.0032] / [0.0027,0.0032] | insufficient (n=0) | -0.5173 [-0.5692,-0.4685] / [-0.5695,-0.4662] p=1.0000 BH=1.0000 Holm=1.0000 |
| F3 | nba_ast_pts_teammate | NO/NO | gaussian | 277 | 0 | 0.0326 [0.0311,0.0341] / [0.0312,0.0343] | insufficient (n=0) | -0.4097 [-0.4792,-0.3421] / [-0.4616,-0.3656] p=1.0000 BH=1.0000 Holm=1.0000 |
| F3 | nba_ast_pts_teammate | NO/NO | student_t | 277 | 0 | 0.0335 [0.0317,0.0355] / [0.0315,0.0357] | insufficient (n=0) | -0.4097 [-0.4792,-0.3421] / [-0.4616,-0.3656] p=1.0000 BH=1.0000 Holm=1.0000 |
| F3 | nba_ast_pts_teammate | NO/NO | clayton | 277 | 0 | 0.0348 [0.0334,0.0361] / [0.0328,0.0369] | insufficient (n=0) | -0.4097 [-0.4792,-0.3421] / [-0.4616,-0.3656] p=1.0000 BH=1.0000 Holm=1.0000 |
| F3 | nba_ast_pts_teammate | NO/NO | gumbel | 277 | 0 | 0.0318 [0.0301,0.0339] / [0.0302,0.0339] | insufficient (n=0) | -0.4097 [-0.4792,-0.3421] / [-0.4616,-0.3656] p=1.0000 BH=1.0000 Holm=1.0000 |
| F3 | nba_ast_pts_pts_teammate | YES | gaussian | 69 | 0 | 0.0415 [0.0245,0.0597] / [0.0284,0.0580] | insufficient (n=0) | -0.4480 [-1.0000,0.2036] / [-1.0000,0.2840] p=0.9150 BH=1.0000 Holm=1.0000 |
| F3 | nba_ast_pts_pts_teammate | YES | student_t | 69 | 0 | 0.0653 [0.0440,0.0876] / [0.0454,0.0889] | insufficient (n=0) | -0.4480 [-1.0000,0.2036] / [-1.0000,0.2840] p=0.9150 BH=1.0000 Holm=1.0000 |
| F3 | nba_ast_pts_pts_teammate | YES | clayton | 69 | 0 | 0.0141 [0.0069,0.0221] / [0.0071,0.0243] | insufficient (n=0) | -0.4480 [-1.0000,0.2036] / [-1.0000,0.2840] p=0.9150 BH=1.0000 Holm=1.0000 |
| F3 | nba_ast_pts_pts_teammate | YES | gumbel | 69 | 10 | 0.1562 [0.1070,0.2135] / [0.0987,0.2180] | insufficient (n=10) | -0.4480 [-1.0000,0.2036] / [-1.0000,0.2840] p=0.9150 BH=1.0000 Holm=1.0000 |

## 5. NFL exploratory status (not gate-eligible)
- Exact hypothesis `NFL QB pass-yds + WR1 rec-yds` is UNTESTABLE in allowed real-vig inputs: fs_parlay_legs.parquet and fs_nfl_contracts_features.parquet contain no QB passing-yards prop market (markets: {'player_reception_yds': 21145, 'player_rush_yds': 10105, 'player_receptions': 9788}); fs_nfl_dataset.parquet has no passing_yards prop quotes; raw nfl_week csv has passing_yards outcomes but no prop lines/quotes. Closest real-vig available proxy is QB rush-yds + WR1 rec-yds, which under strict 5c spread has zero pairs and is reported exploratory only.
- Exploratory Gaussian Brier/log-loss results on full book_contract main-line panel (liquidity-exception, not eligible for EDGE gates):
| Family | Dir | Fold | n | dBrier [gid/date] | Brier p | BH q | Holm q | dLL [gid/date] | LL p | LL BH | LL Holm |
|---|---|---|---:|---|---:|---:|---:|---|---:|---:|---:|
| nfl_qb_rush_wr1_rec_teammate | NO/NO | F1 | 349 | -0.00008 [-0.0021,0.0020] / [-0.0027,0.0026] | 0.4793 | 0.9614 | 1.0000 | -0.00007 [-0.0052,0.0052] / [-0.0068,0.0070] | 0.5087 | 0.9940 | 1.0000 |
| nfl_qb_rush_wr1_rec_teammate | YES/YES | F1 | 349 | -0.00002 [-0.0022,0.0021] / [-0.0025,0.0026] | 0.5152 | 0.9614 | 1.0000 | -0.00004 [-0.0057,0.0054] / [-0.0066,0.0067] | 0.5157 | 0.9940 | 1.0000 |
| nfl_qb_wr1_wr2_rush_rec_rec | NO | F1 | 347 | -0.00136 [-0.0032,0.0007] / [-0.0031,0.0005] | 0.1014 | 0.5856 | 1.0000 | -0.00669 [-0.0159,0.0038] / [-0.0157,0.0030] | 0.1149 | 0.5937 | 1.0000 |
| nfl_qb_wr1_wr2_rush_rec_rec | YES | F1 | 347 | 0.00106 [-0.0008,0.0029] / [-0.0013,0.0035] | 0.8586 | 0.9935 | 1.0000 | 0.00514 [-0.0045,0.0148] / [-0.0070,0.0177] | 0.8386 | 0.9940 | 1.0000 |
| nfl_wr1_wr2_rec_teammate | NO/NO | F1 | 373 | -0.00114 [-0.0046,0.0022] / [-0.0047,0.0025] | 0.2664 | 0.8717 | 1.0000 | -0.00323 [-0.0132,0.0065] / [-0.0135,0.0072] | 0.2679 | 0.9643 | 1.0000 |
| nfl_wr1_wr2_rec_teammate | YES/YES | F1 | 373 | 0.00320 [-0.0001,0.0068] / [-0.0004,0.0071] | 0.9705 | 0.9935 | 1.0000 | 0.00924 [-0.0002,0.0193] / [-0.0009,0.0202] | 0.9710 | 0.9940 | 1.0000 |
| nfl_qb_rush_wr1_rec_teammate | NO/NO | F2 | 369 | 0.00108 [-0.0008,0.0026] / [-0.0007,0.0028] | 0.8861 | 0.9935 | 1.0000 | 0.00276 [-0.0020,0.0068] / [-0.0017,0.0072] | 0.8851 | 0.9940 | 1.0000 |
| nfl_qb_rush_wr1_rec_teammate | YES/YES | F2 | 369 | -0.00139 [-0.0032,0.0004] / [-0.0033,0.0003] | 0.0645 | 0.5856 | 1.0000 | -0.00383 [-0.0087,0.0009] / [-0.0087,0.0006] | 0.0530 | 0.5937 | 1.0000 |
| nfl_qb_wr1_wr2_rush_rec_rec | NO | F2 | 368 | 0.00104 [-0.0006,0.0027] / [-0.0003,0.0024] | 0.9345 | 0.9935 | 1.0000 | 0.00543 [-0.0029,0.0142] / [-0.0018,0.0124] | 0.9320 | 0.9940 | 1.0000 |
| nfl_qb_wr1_wr2_rush_rec_rec | YES | F2 | 368 | -0.00052 [-0.0019,0.0011] / [-0.0018,0.0009] | 0.2544 | 0.8717 | 1.0000 | -0.00258 [-0.0096,0.0055] / [-0.0091,0.0048] | 0.2579 | 0.9643 | 1.0000 |
| nfl_wr1_wr2_rec_teammate | NO/NO | F2 | 383 | 0.00147 [-0.0002,0.0031] / [0.0002,0.0028] | 0.9870 | 0.9935 | 1.0000 | 0.00407 [-0.0005,0.0087] / [0.0005,0.0077] | 0.9870 | 0.9940 | 1.0000 |
| nfl_wr1_wr2_rec_teammate | YES/YES | F2 | 383 | -0.00109 [-0.0026,0.0005] / [-0.0026,0.0005] | 0.0930 | 0.5856 | 1.0000 | -0.00298 [-0.0072,0.0014] / [-0.0071,0.0015] | 0.0930 | 0.5937 | 1.0000 |

### NFL exploratory fee-adjusted ROI summary (not gate-eligible)
- Because the NFL panel fails the strict 5c liquidity filter (median overround ~0.067) and has no F3 real-ask panel, no NFL ROI is used for EDGE; selected and unconditional ROI with CIs/p/BH/Holm remain in JSON under `cells` with `gate_eligible=false`.


## 6. Empirical RFQ cut comparison and break-even cut*
- `cut*` solves p_copula > clip(q_legs*cut,0.01,0.99) + exact ceil_fee(price). Pass rate is the same-game pair-weighted empirical cut fraction <= per-row cut*.
- NBA empirical same-game cut benchmark is from multi-leg pregame fills; no 2-leg all-same-game pregame quote exists in the log. Same-game vs cross-game pair-weighted cuts are close, so the empirical hurdle is approximate; this is a central limitation.
- Selected-trade ROI uses the NBA same-game pair-weighted median cut; full pass-rate sensitivity is in JSON.

## 7. Maker adverse-selection guardrail
- No maker-priced ROI or EDGE claim is made. `research/strategy_lab/shadow_quotes.db` is absent; `research/freebuff_runs/fbq404_work/shadow_sim.parquet` exists (NBA/NHL/NCAAB). CoS-064 Guardrail 3 therefore does not gate any claim; all ROI claims are taker exact-fee sensitivity only.

## 8. Limitations / strongest counterargument
- **Empirical RFQ benchmark:** all qualifying pregame fills are large multi-leg combos (median n_legs ~34.0); there is no clean 2-leg all-same-game pregame quote, and same-game pair-weighted cuts ~1.987 are close to cross-game cuts ~1.833. Kalshi RFQ market makers may tax same-game positive stacks in a way this sample cannot identify.
- **NBA feature gap:** fs_nba_base lacks pregame close total and implied team total; NBA strata use pregame pace_game and spread_proxy_home (F3 uses KXNBATOTAL/KXNBASPREAD proxy lines). NFL clear total/spread/implied/pace features are available only in the exploratory panel.
- **NFL:** exact QB pass-yds prop market is absent; closest QB rush-yds + WR1 rec-yds proxy fails strict historical 5c spread (zero pairs) and NFL F3 player-prop quotes are absent. NFL results are exploratory and not eligible for gates.
- **Liquidity:** historical consensus/book rows have no Kalshi bid/ask spread; NBA uses best-line overround proxy <=0.05, NFL full panel has median overround ~0.067 and is not gate-eligible; strict F3 Kalshi ask-bid<=0.05 is applied.
- **Multiplicity:** BH/Holm are applied over the full evaluated grid (NBA primary + F3 + NFL exploratory); positive unadjusted cells are not claimed as significant.

## 9. Artifacts
- Code: `fbq433_leakfree_nba_nfl_copula_lift_vs_rfq_breakeven.py`; metrics JSON: `fbq433_leakfree_nba_nfl_copula_lift_vs_rfq_breakeven.json`; report: `fbq433_leakfree_nba_nfl_copula_lift_vs_rfq_breakeven.md`.
- Raw prediction dump was deleted after frozen_evaluator/blind_recompute; compact eval JSONs remain under `fbq433_work/eval/`.

