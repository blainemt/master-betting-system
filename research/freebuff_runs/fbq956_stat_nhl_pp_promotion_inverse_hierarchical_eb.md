# FBQ-956: NHL power-play promotion reversals: preregistered unders with hierarchical empirical-Bayes role-change decay

Run date: 2026-12-29. Research only: no bets, no trading/RFQ APIs, no DB writes, no secrets, no live edits, no git push. All new files are inside `research/freebuff_runs/`.

**Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`; confidence: moderate-high). Direction and primary under rule were frozen in `fbq956_preregistration.json` before scoring.

## 0. Bottom line (strongest counterargument first)
1. **Strongest counterargument:** PP deployment changes are public and may be fully priced within a game; fees and spread can exceed any remaining edge. The data support this: the preregistered primary under cell on real-vig consensus main lines (player points: n=233, 72 ET dates, 129 games) has post-fee ROI **+1.38%** with game-clustered 95% CI [-12.54%, +14.47%] and ET-date CI [-10.00%, +18.63%] (BH q=1.00000, Holm p=1.00000; price-matched placebo p=0.14770). Shots-on-goal secondary: n=389, ROI +0.85%, game CI [-8.06%, +10.48%], date CI [-8.33%, +12.97%], BH q=1.00000, Holm p=1.00000. Neither market passes the EDGE gate.
2. **Hypothesis result:** promotion-active unders do not deliver a reliable post-fee edge. Points fold ROI: F1:2024-25: n=57, ROI=+7.93%; F2:2025-26: n=45, ROI=+22.67%; F3:2026-27: n=131, ROI=-8.96%; SOG fold ROI: F1:2024-25: n=89, ROI=+17.16%; F2:2025-26: n=106, ROI=+4.75%; F3:2026-27: n=194, ROI=-8.71%. Model M2_EB_controls beats the real-vig B1 close on Brier/log-loss: points=False, SOG=False; beats Kalshi mid: False.
3. **Multiplicity:** 124 ledger tests; BH<=0.05 count=0, Holm<=0.05 count=0; min BH q=0.78455, min Holm p=1.00000.
4. **Dec-2026 F3 Kalshi KXNHLPTS (Design B):** full QTL coverage 20 ET dates, 7114 tickers, 205946 rows; results.jsonl all-sport Dec 35508 tickers / 25 dates; full coverage gate=True. Box-graded main-line panel 2444 rows / 128 games / 17 ET dates; Design B test dates 13 (2026-12-07, 2026-12-08, 2026-12-09, 2026-12-10, 2026-12-11, 2026-12-12, 2026-12-13, 2026-12-16, 2026-12-17, 2026-12-18, 2026-12-21, 2026-12-22, 2026-12-26), test rows 1804, promo5+not-rising test rows 21. Primary under cell n=21, dates=10, ROI +13.53%, game CI [-24.67%, +53.69%], date CI [-24.15%, +55.11%]. Models vs Kalshi mid: M2_EB_controls Brier -0.00178, log-loss -0.00385.
   - F3 test panel has 13 ET dates (<15 gate); F3 execution check is under-powered and is secondary. F3 full-coverage gate check is separate.

## 1. Data, splits, and guardrails
- **Outcomes / PP state:** `ext007_work/nhl_outcomes.parquet`, 163241 skater-game rows, seasons {'2023-24': 47221, '2024-25': 47225, '2025-26': 47231, '2026-27': 21564}, range ['2023-10-10', '2026-12-22']. Strictly prior PP state built by sorting per player; `pp_share = clip(cur_pp_toi/cur_toi,0,1)`; promotion event `pp_share_last2 - pp_share_base10 >= 0.10 AND pp_share_last2 >= 0.15` (last 2 completed games minus prior 10 games before them); active window `promo5` = event in the player's last 5 completed games, attached via `merge_asof` backward with `allow_exact_matches=False`. 6024 promotion events across 614 players and 33 teams; next-game persistence rate +39.18%.
- **Shot attempts (pregame):** `nhl_feat.parquet` `adv_icf60_5` / `adv_icf60_10`. Leakage sanity: same-game corr with y_sog 0.31769, next-game 0.31535, previous-game 0.58158 (n=161808). `shot_not_rising = adv_icf60_5 <= adv_icf60_10`; fallback to outcome SOG rate when missing.
- **Historical real-vig panel (points):** matched rows 6757, seasons {'2023-24': 1615, '2024-25': 1484, '2025-26': 1518, '2026-27': 2140}, 305 ET dates, 389 games, promo5 rows 1516, promo5+not-rising rows 790, shot feature available +99.45%, spread<=0.05 rows 2153, Nov28-29 rows 0. Consensus meta: {'raw_rows': 23032, 'valid_rows': 23032, 'dedup_rows': 23032, 'books': 10, 'consensus_rows': 7892, 'nbooks_ge2': 7107, 'spread_le_005': 2205}. Rebuilt real-vig consensus corr vs stored fs `market_p` 0.99998, MAE 0.00006. `translated_main_fair` rows used = 0.
- **Historical real-vig panel (sog):** matched rows 5915, seasons {'2023-24': 1527, '2024-25': 1377, '2025-26': 1366, '2026-27': 1645}, 305 ET dates, 389 games, promo5 rows 1413, promo5+not-rising rows 745, shot feature available +99.49%, spread<=0.05 rows 3578, Nov28-29 rows 0. Consensus meta: {'raw_rows': 41796, 'valid_rows': 41796, 'dedup_rows': 32430, 'books': 12, 'consensus_rows': 7021, 'nbooks_ge2': 6219, 'spread_le_005': 3771}. Rebuilt real-vig consensus corr vs stored fs `market_p` 0.99987, MAE 0.00011. `translated_main_fair` rows used = 0.
- **Fixed splits:** historical expanding walk-forward [('F1', ['2023-24'], '2024-25'), ('F2', ['2023-24', '2024-25'], '2025-26'), ('F3', ['2023-24', '2024-25', '2025-26'], '2026-27')]; zero game overlap checked per fold (see JSON folds). Dec-2026 F3 uses `fbq911_canonical_dec2026_split.json` Design B folds; never fitted on Nov 28-29, 2026.
- **Guardrails:** only read-only SQLite `data/odds_hist.db?mode=ro` with `PRAGMA query_only=ON`; no `master.db`/`pm.db`/`snapshots.db`; no translated_main_fair rows; exact ceil fee `ceil(0.07*p*(1-p)*100)/100`; spread <= 0.05; DNP/void excluded; no maker-ROI claim; no same-game combo ROI; no bets/APIs/secrets.

## 2. Preregistered primary under rule (historical WF)
| Market | Cell | n | Dates | Games | Mean ask | Hit rate | ROI pre-fee | ROI post-fee | Game CI | Date CI | p_game | p_date |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|
| points | P1_primary_notrising_under | 233 | 72 | 129 | 0.52611 | +55.36% | +5.23% | +1.38% | [-12.54%, +14.47%] | [-10.00%, +18.63%] | 0.39061 | 0.38062 |
| points | P1_primary_notrising_over | 233 | 72 | 129 | 0.51074 | +44.64% | -12.61% | -15.90% | [-29.50%, -1.94%] | [-31.48%, -3.23%] | 0.99001 | 0.99600 |
| points | promo5_all_under | 454 | 97 | 169 | 0.52557 | +52.86% | +0.58% | -3.10% | [-11.97%, +5.87%] | [-10.59%, +5.72%] | 0.76024 | 0.76523 |
| points | promo5_rising_under | 221 | 71 | 124 | 0.52500 | +50.23% | -4.33% | -7.84% | [-19.88%, +4.24%] | [-21.19%, +2.68%] | 0.90310 | 0.92707 |
| points | promo3_notrising_under | 140 | 54 | 96 | 0.52285 | +55.71% | +6.56% | +2.63% | [-13.32%, +17.69%] | [-12.97%, +23.35%] | 0.37163 | 0.37562 |
| points | promo5_t05_notrising_under | 497 | 115 | 190 | 0.53099 | +52.92% | -0.34% | -3.96% | [-13.57%, +4.83%] | [-11.69%, +5.01%] | 0.81219 | 0.82218 |
| points | nonpromo_all_under | 1273 | 171 | 251 | 0.56007 | +55.07% | -1.68% | -5.06% | [-9.83%, +0.33%] | [-10.90%, -0.38%] | 0.96703 | 0.98302 |
| sog | P1_primary_notrising_under | 389 | 116 | 183 | 0.51273 | +53.73% | +4.79% | +0.85% | [-8.06%, +10.48%] | [-8.33%, +12.97%] | 0.41658 | 0.45055 |
| sog | P1_primary_notrising_over | 389 | 116 | 183 | 0.51930 | +46.27% | -10.89% | -14.20% | [-23.12%, -5.51%] | [-26.19%, -3.75%] | 1.00000 | 1.00000 |
| sog | promo5_all_under | 707 | 145 | 224 | 0.51343 | +54.74% | +6.61% | +2.62% | [-3.61%, +9.57%] | [-4.00%, +11.00%] | 0.19181 | 0.20080 |
| sog | promo5_rising_under | 318 | 108 | 163 | 0.51427 | +55.97% | +8.84% | +4.77% | [-4.49%, +14.50%] | [-5.05%, +14.22%] | 0.15884 | 0.16284 |
| sog | promo3_notrising_under | 238 | 82 | 132 | 0.51076 | +57.98% | +13.52% | +9.25% | [-1.47%, +20.90%] | [-3.63%, +23.08%] | 0.05594 | 0.08092 |
| sog | promo5_t05_notrising_under | 855 | 181 | 263 | 0.51539 | +52.16% | +1.21% | -2.57% | [-8.83%, +3.29%] | [-8.14%, +3.60%] | 0.82118 | 0.79121 |
| sog | nonpromo_all_under | 2011 | 200 | 282 | 0.51815 | +51.32% | -0.96% | -4.64% | [-8.29%, -0.78%] | [-7.93%, -1.28%] | 0.99001 | 0.99800 |

## 3. EB model proper scores and feature discovery
Pregame model uses offset `logit(market_p)` with L2-regularized controls; EB persistence is beta-binomial hierarchical shrinkage league -> team -> player, fitted only on promotion events in each training fold.

| Market | Model | n | Brier model | Brier market | ΔBrier vs market | p_date | LogLoss model | LogLoss market | ΔLogLoss vs market | p_date |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| points | M0_market | 5142 | 0.23391 | 0.23391 | 0.00000 | 1.00000 | 0.65970 | 0.65970 | 0.00000 | 1.00000 |
| points | M1_EB_min | 5142 | 0.23405 | 0.23391 | -0.00014 | 0.58841 | 0.65996 | 0.65970 | -0.00025 | 0.56943 |
| points | M2_EB_controls | 5142 | 0.23515 | 0.23391 | -0.00124 | 0.93007 | 0.66233 | 0.65970 | -0.00262 | 0.93906 |
| points | FT_C1_eb_team_persist | 5142 | 0.23484 | 0.23391 | -0.00093 | 0.86913 | 0.66168 | 0.65970 | -0.00198 | 0.87612 |
| points | FT_C2_pp_toi_per_shift_jump | 5142 | 0.23536 | 0.23391 | -0.00145 | 0.94406 | 0.66277 | 0.65970 | -0.00307 | 0.96404 |
| points | FT_C3_opp_pens_drawn | 5142 | 0.23515 | 0.23391 | -0.00124 | 0.94705 | 0.66229 | 0.65970 | -0.00259 | 0.95604 |
| points | FT_C4_promo_x_b2b | 5142 | 0.23540 | 0.23391 | -0.00148 | 0.96503 | 0.66297 | 0.65970 | -0.00327 | 0.96603 |
| points | FT_C5_iff_share_jump | 5142 | 0.23529 | 0.23391 | -0.00138 | 0.94206 | 0.66260 | 0.65970 | -0.00290 | 0.95405 |
| sog | M0_market | 4388 | 0.24658 | 0.24658 | 0.00000 | 1.00000 | 0.68627 | 0.68627 | 0.00000 | 1.00000 |
| sog | M1_EB_min | 4388 | 0.24672 | 0.24658 | -0.00014 | 0.55544 | 0.68663 | 0.68627 | -0.00036 | 0.58641 |
| sog | M2_EB_controls | 4388 | 0.24760 | 0.24658 | -0.00101 | 0.89011 | 0.68842 | 0.68627 | -0.00214 | 0.89810 |
| sog | FT_C1_eb_team_persist | 4388 | 0.24775 | 0.24658 | -0.00116 | 0.93906 | 0.68872 | 0.68627 | -0.00244 | 0.93706 |
| sog | FT_C2_pp_toi_per_shift_jump | 4388 | 0.24760 | 0.24658 | -0.00102 | 0.90010 | 0.68842 | 0.68627 | -0.00215 | 0.90410 |
| sog | FT_C3_opp_pens_drawn | 4388 | 0.24764 | 0.24658 | -0.00106 | 0.93906 | 0.68847 | 0.68627 | -0.00220 | 0.94206 |
| sog | FT_C4_promo_x_b2b | 4388 | 0.24764 | 0.24658 | -0.00106 | 0.92108 | 0.68851 | 0.68627 | -0.00224 | 0.91608 |
| sog | FT_C5_iff_share_jump | 4388 | 0.24782 | 0.24658 | -0.00124 | 0.94206 | 0.68888 | 0.68627 | -0.00261 | 0.94406 |

Feature-discovery candidates added to M2_EB_controls (all in BH/Holm):
- points `C1_eb_team_persist` (eb_team): ΔBrier vs M2 0.00031 (p_date 0.01898), ΔLogLoss 0.00064 (p_date 0.01998).
- points `C2_pp_toi_per_shift_jump` (pp_toi_per_shift_jump): ΔBrier vs M2 -0.00021 (p_date 0.82817), ΔLogLoss -0.00045 (p_date 0.85714).
- points `C3_opp_pens_drawn` (opp_pens_drawn): ΔBrier vs M2 -0.00000 (p_date 0.53247), ΔLogLoss 0.00004 (p_date 0.47153).
- points `C4_promo_x_b2b` (promo5_x_b2b): ΔBrier vs M2 -0.00024 (p_date 0.87712), ΔLogLoss -0.00064 (p_date 0.91009).
- points `C5_iff_share_jump` (iff_share_jump): ΔBrier vs M2 -0.00014 (p_date 0.80020), ΔLogLoss -0.00027 (p_date 0.79221).
- sog `C1_eb_team_persist` (eb_team): ΔBrier vs M2 -0.00015 (p_date 0.97103), ΔLogLoss -0.00030 (p_date 0.96803).
- sog `C2_pp_toi_per_shift_jump` (pp_toi_per_shift_jump): ΔBrier vs M2 -0.00000 (p_date 0.51748), ΔLogLoss -0.00001 (p_date 0.48851).
- sog `C3_opp_pens_drawn` (opp_pens_drawn): ΔBrier vs M2 -0.00004 (p_date 0.56144), ΔLogLoss -0.00005 (p_date 0.51049).
- sog `C4_promo_x_b2b` (promo5_x_b2b): ΔBrier vs M2 -0.00005 (p_date 0.79820), ΔLogLoss -0.00009 (p_date 0.78921).
- sog `C5_iff_share_jump` (iff_share_jump): ΔBrier vs M2 -0.00023 (p_date 0.98801), ΔLogLoss -0.00046 (p_date 0.98801).

## 4. Residual event study (hit over minus market)
| points | Cell | n | Dates | Hit over | Market p | Residual over | Game CI | Date CI | p_game | p_date |
|---|---|---:|---:|---:|---:|---:|---|---|---:|---:|
| points | promo5_notrising | 233 | 72 | +44.64% | +49.10% | -4.46% | [-11.75%, +2.86%] | [-13.39%, +1.73%] | 0.87113 | 0.91309 |
| points | promo5_all | 454 | 97 | +47.14% | +49.15% | -2.02% | [-6.88%, +2.53%] | [-6.88%, +2.02%] | 0.79421 | 0.82218 |
| points | promo5_rising | 221 | 71 | +49.77% | +49.21% | +0.56% | [-5.66%, +7.08%] | [-5.37%, +7.33%] | 0.41758 | 0.38661 |
| points | nonpromo_all | 1273 | 171 | +44.93% | +46.01% | -1.08% | [-4.01%, +1.95%] | [-3.89%, +2.26%] | 0.76324 | 0.74825 |
| sog | Cell | n | Dates | Hit over | Market p | Residual over | Game CI | Date CI | p_game | p_date |
|---|---|---:|---:|---:|---:|---:|---|---|---:|---:|
| sog | promo5_notrising | 389 | 116 | +46.27% | +50.31% | -4.04% | [-8.64%, +0.73%] | [-10.27%, +1.07%] | 0.95604 | 0.92807 |
| sog | promo5_all | 707 | 145 | +45.26% | +50.26% | -5.00% | [-8.70%, -1.60%] | [-9.87%, -1.49%] | 1.00000 | 0.99101 |
| sog | promo5_rising | 318 | 108 | +44.03% | +50.19% | -6.17% | [-11.34%, -1.21%] | [-11.24%, -1.00%] | 0.99201 | 0.99201 |
| sog | nonpromo_all | 2011 | 200 | +48.68% | +49.92% | -1.24% | [-3.37%, +0.87%] | [-3.11%, +0.60%] | 0.89311 | 0.90609 |

## 5. Dec-2026 F3 Kalshi execution check
- QTL snapshot files 609; raw rows 205946; tickers 7114; ET dates 20. Dedup ticker-sides 14223. Main line tickers 3016, dist {'0.5': 2880, '1.5': 136}; box matched frac +81.10%; box vs results agreement 0.60834 (n=424).
- Panel rows 2444, games 128, ET dates 17 (2026-12-03, 2026-12-04, 2026-12-05, 2026-12-06, 2026-12-07, 2026-12-08, 2026-12-09, 2026-12-10, 2026-12-11, 2026-12-12, 2026-12-13, 2026-12-16, 2026-12-17, 2026-12-18, 2026-12-21, 2026-12-22, 2026-12-26); promo5 rows 68; promo5+not-rising rows 34; shot feature available +0.00%; B1 close keys 1638 over 9 dates, F3 rows with B1 867.
- Fold 1: train 2026-12-03..2026-12-06 (n=640) -> test 2026-12-07..2026-12-13 (n=908, dates=['2026-12-07', '2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13']), promo5+not-rising=16.
- Fold 2: train 2026-12-03..2026-12-13 (n=1548) -> test 2026-12-14..2026-12-19 (n=367, dates=['2026-12-16', '2026-12-17', '2026-12-18']), promo5+not-rising=3.
- Fold 3: train 2026-12-03..2026-12-19 (n=1915) -> test 2026-12-21..2026-12-27 (n=529, dates=['2026-12-21', '2026-12-22', '2026-12-26']), promo5+not-rising=2.
- Primary cell on F3 (Kalshi real asks, spread<=0.05, exact fee): n=21, dates=10, ROI post-fee +13.53%, game CI [-24.67%, +53.69%], date CI [-24.15%, +55.11%].
- F3 M1_EB_min vs Kalshi mid: ΔBrier -0.00112 (p_date 0.86314), ΔLogLoss -0.00240 (p_date 0.87612); vs B1 close subset n=867: ΔBrier -0.00207, ΔLogLoss -0.00414.
- F3 M2_EB_controls vs Kalshi mid: ΔBrier -0.00178 (p_date 0.97602), ΔLogLoss -0.00385 (p_date 0.98002); vs B1 close subset n=867: ΔBrier -0.00077, ΔLogLoss -0.00145.

## 6. Verdict logic, limitations, and next branches
- **EDGE gate:** ROI>0, both cluster CI lower bounds >0, BH q<=0.05 and Holm<=0.05, n>=50 over >=15 ET dates, consistent direction across full-season folds, and model beats both B1_market_close and Kalshi mid on Brier and log-loss. Points: {"edge": false, "deployable_fix": false, "gate_roi": false, "gate_folds_consistent": false, "fold_positive": "2/3", "gate_model_beats_b1_close": false, "gate_model_beats_kalshi_mid": false, "roi": 0.013802463313552529, "roi_ci_game_low": -0.1253567839917895, "roi_ci_date_low": -0.09998163324337846, "bh_q": 1.0, "holm_p": 1.0, "n": 233, "n_dates": 72, "placebo_p": 0.14770459081836326}.
- **SOG secondary:** {"edge": false, "deployable_fix": false, "gate_roi": false, "gate_folds_consistent": false, "fold_positive": "2/3", "gate_model_beats_b1_close": false, "gate_model_beats_kalshi_mid": false, "roi": 0.00852444836785456, "roi_ci_game_low": -0.08060557936336393, "roi_ci_date_low": -0.0833474430471269, "bh_q": 1.0, "holm_p": 1.0, "n": 389, "n_dates": 116, "placebo_p": 0.2694610778443114}.
- **Limitations:** historical real-vig panel samples ~1 game per date (~96 games/season; 14 dates in 2026-27 through 2026-10-20), modal main line only; consensus best asks across books may not be simultaneously executable; odds snapshots are not tick-level; promotion events are rare; F3 Kalshi covers points only and box-graded test dates may be <15; bootstrap CIs reflect cluster resampling, not model-selection uncertainty; no maker-ROI claim; `research/feature_mart/pbp` covers only 21 games (2026-03-28/29) so shot attempts come from derived `ext007_work/nhl_feat.parquet` (verified pregame).
- **Next branches:** (i) pre-register and forward-paper-track the fixed under cell on Kalshi KXNHLPTS and KXNHLSOG over >=15 settled ET dates with real asks before drawing ROI conclusions; (ii) obtain multi-season shift-level PBP and injury snapshots to test whether faster promotion decay (age 0-1) and shot-attempt acceleration interact with pricing, and test a PP-unit linemate spillover cell.

## 7. Artifacts
- Report: `research/freebuff_runs/fbq956_stat_nhl_pp_promotion_inverse_hierarchical_eb.md`
- Metrics: `research/freebuff_runs/fbq956_stat_nhl_pp_promotion_inverse_hierarchical_eb.json`
- Script: `research/freebuff_runs/fbq956_stat_nhl_pp_promotion_inverse_hierarchical_eb.py`
- Preregistration: `research/freebuff_runs/fbq956_preregistration.json`
- OOS predictions CSV kept: False
