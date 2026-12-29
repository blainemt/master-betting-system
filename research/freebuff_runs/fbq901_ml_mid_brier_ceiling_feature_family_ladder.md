# FBQ-901: Mid Brier Ceiling — Feature-Family Ladder over logit(mid)

Research only. Read-only shared inputs; no SQLite DB written (odds_hist.db read-only via ?mode=ro); new files only inside `research/freebuff_runs/`. No bets/RFQs/trading API calls, no live model/daemon edits, no git commit/push. Heavy model fits, bootstrap loops, ROI grid and feature sweeps ran on Agent37 Tier 2 cloud sandboxes; local Python built compact inputs, ran frozen_evaluator/blind_recompute checks and formatted this report.

Generated: 2026-12-29T00:12:06.770075+00:00

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

## 0. Strongest counterargument first

- Kalshi pregame mid is already close to the information frontier: the best family model (best_family=book_disagreement) has test Brier 0.13574861753352632 vs Kalshi mid 0.13570803020055283 and base logit(mid) 0.13570115156326193; the fixed test window 2026-12-11..2026-12-27 has only 14 settled ET dates (<15), so the EDGE date gate cannot be met by construction, and no family clears global BH/Holm on Brier/log-loss or fee-adjusted ROI.
- Explicit confidence: high for NO EDGE on OOS fee-adjusted ROI and on family Brier gains beyond Kalshi mid in this Dec-2026 window; moderate for feature-discovery nulls because pro-league box/injury/book coverage is partial (NCAAB has no box/injury tables locally).
- Test ET dates: 14 (2026-12-11, 2026-12-12, 2026-12-13, 2026-12-14, 2026-12-16, 2026-12-17, 2026-12-18, 2026-12-19, 2026-12-21, 2026-12-22, 2026-12-23, 2026-12-25, 2026-12-26, 2026-12-27); EDGE gate requires >=15 ET dates, n>=50 bets, fee-adjusted ROI >0 at real Kalshi asks with game- and ET-date-clustered 95% CI lower bounds >0, BH q<=0.05 and Holm, and beating B1_market_close and Kalshi mid on Brier/log-loss.

## 1. Verified data, guardrails, fixed split

| input (read-only derived) | verified rows / note |
|---|---|
| `quote_time_log` + `results.jsonl` full F3 settled audit | 67455 side-legs, 33736 tickers, 22 ET dates (2026-12-03 00:00:00..2026-12-27 00:00:00); gate(>=15 dates, >=23k legs)=True |
| analysis panel (spread<=0.05, 0.05<ask<0.99, served model_p, <= 2026-12-27) | 54265 rows, 22 ET dates; train 20259 rows (2026-12-10), test 34006 rows (2026-12-11..2026-12-27) |
| `kalshi_pregame_snapshots.parquet` / `book_game_snapshots_dec.parquet` / `sharp_event_odds.parquet` | audited read-only; game h2h book consensus + prop close consensus used for B1/book_disagreement; no translated_main_fair rows used |
| `nba_games`/`nhl_games`/`nfl_games`, `nba_box_player_games`, `nhl_box_player_games`, `nba_injury_snapshots` | feature sources only, strict prior-date causal joins |
| historical analog | `research/game_sim/stage/nba_hist_legs.parquet` / `nhl_hist_legs.parquet` 2023-24..2025-26 (closing consensus `fair` base); book disagreement from `data/odds_hist.db` prop_lines read-only |

- **Guardrails:** exact taker fee `ceil(0.07*p*(1-p)*100)/100`; real Kalshi asks only; spread<=0.05; DNP/void excluded via settled yes/no; `translated_main_fair` rows used=0; no maker-ROI claim; no naive independent product baseline; no nth-root smear; ET slate dates from `game_start_utc`; chronological expanding WF; game- and ET-date-clustered CIs; BH and Holm across every p-value cell; Nov 28-29 rows=0.

- **Split:** train `slate_date <= 2026-12-10`; test `slate_date >= 2026-12-11` expanding by ET date; train/test game overlap=0 by construction; test dates=['2026-12-11', '2026-12-12', '2026-12-13', '2026-12-14', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-19', '2026-12-21', '2026-12-22', '2026-12-23', '2026-12-25', '2026-12-26', '2026-12-27'].
- **Family feature non-null coverage (analysis panel):** {'inj_status_sev': 36112, 'inj_listed': 36112, 'inj_snap_status_sev': 31043, 'inj_log_days_since_item': 14481, 'inj_new_news_24h': 31043, 'inj_changes_7d': 31043, 'bk_dispersion': 17092, 'bk_log_nbooks': 17092, 'bk_fair_gap': 2098, 'sch_rest_days': 36112, 'sch_b2b': 36112, 'sch_games7': 36112, 'sch_rest_adv': 33223, 'box_stat_mean5': 35866, 'box_stat_trend': 35466, 'box_stat_ge_line5': 35866, 'box_min_mean5': 35866, 'box_min_cv5': 35712, 'box_min_trend': 35466, 'box_starter_rate5': 30919, 'box_dnp_rate5': 30919, 'box_proj_minus_min5': 30919, 'cand_opp_pace10': 33223, 'cand_shot_diet_eff': 35866, 'cand_stat_ge_line5': 35866, 'cand_minutes_cv5': 35712}

## 2. Methods

- **Base model:** `p = sigmoid(a*logit(mid)+c)` fitted by ridge logistic (l2=1e-6) on train dates only; expanding WF by ET slate_date (each test date fitted on all strictly earlier dates).
- **Families (one at a time on top of base):** `injury_timing` (quote injury status + NBA injury snapshot status/recency/shock/7-day changes, strict snap_ts<=quote time), `book_disagreement` (cross-book devigged probability dispersion, log book count, consensus-fair minus Kalshi mid; pro game-winner rows are absent from the model_p-served analysis panel, so coverage comes from sharp player-prop closes from 12-15/16: 17,092 rows line-agnostic dispersion/n_books and 2,098 rows line-matched for fair_gap/B1), `schedule` (rest days, back-to-back, games last 7, rest advantage from games tables on ET dates), `box_form` (trailing-5 stat mean/trend/empirical line-hit rate, minutes/TOI mean/CV/trend, starter rate, DNP rate, proj_minutes minus box minutes; strict prior-date box tables).
- **Placebo:** for every family, feature columns game-block permuted within series and price-aligned by mid, then refit through the same expanding WF; also price-matched placebo ROI for each family.
- **Feature discovery candidates:** `cand_opp_pace10`: opponent trailing-10 total points/goals before slate date (scheme/pace matchup; games tables); `cand_shot_diet_eff`: NBA trailing-5 3PM*3/PTS share or NHL trailing-5 SOG per minute (scheme/shot-diet geometry; box tables); `cand_stat_ge_line5`: empirical share of last 5 played games where player stat >= current Kalshi line (opportunity quality/hidden luck; box tables); `cand_minutes_cv5`: coefficient of variation of minutes/TOI over last 5 played games (coach/rotation microstructure; box tables).
- **Metrics:** paired Brier/log-loss deltas with ET-date-clustered bootstrap 95% CIs (B=1500) and p-values; BH q and Holm across every delta/ROI/candidate/historical cell in one global ledger; ROI per contract at real Kalshi ask with fee, game- and ET-date-clustered bootstrap CIs; B1_market_close comparison on covered rows.
- **Historical analog:** season walk-forward (train prior seasons < test season; test seasons 2024-25 and 2025-26), base logistic on logit(closing consensus fair), same family ladder where historical features exist (injury timing unavailable historically), plus 2 new historical candidates (NBA form z-score and minutes CV).

## 3. Primary test-window metrics (expanding WF, fixed split)

| model | n | hit | mean_p | Brier | logloss | Brier vs mid | logloss vs mid |
|---|---|---|---|---|---|---|---|
| MID | 34006 | 0.5119 | 0.5118 | 0.13571 | 0.43346 | +0.00000 | +0.00000 |
| ASK | 34006 | 0.5119 | 0.5215 | 0.13583 | 0.43403 | +0.00012 | +0.00057 |
| BASE_MID_LOGIT | 34006 | 0.5119 | 0.5119 | 0.13570 | 0.43350 | -0.00001 | +0.00004 |
| SERVED_MODEL | 34006 | 0.5119 | 0.5111 | 0.14199 | 0.45454 | +0.00629 | +0.02107 |
| FAM_injury_timing | 34006 | 0.5119 | 0.5119 | 0.13602 | 0.43446 | +0.00031 | +0.00100 |
| FAM_book_disagreement | 34006 | 0.5119 | 0.5119 | 0.13575 | 0.43362 | +0.00004 | +0.00016 |
| FAM_schedule | 34006 | 0.5119 | 0.5119 | 0.13577 | 0.43375 | +0.00006 | +0.00028 |
| FAM_box_form | 34006 | 0.5119 | 0.5119 | 0.13587 | 0.43407 | +0.00016 | +0.00061 |
| PLAC_injury_timing | 34006 | 0.5119 | 0.5119 | 0.13579 | 0.43382 | +0.00009 | +0.00036 |
| PLAC_book_disagreement | 34006 | 0.5119 | 0.5120 | 0.13577 | 0.43384 | +0.00007 | +0.00038 |
| PLAC_schedule | 34006 | 0.5119 | 0.5119 | 0.13576 | 0.43374 | +0.00005 | +0.00027 |
| PLAC_box_form | 34006 | 0.5119 | 0.5120 | 0.13582 | 0.43396 | +0.00011 | +0.00050 |

### Paired family delta cells (negative = model better; global BH/Holm; family-only Holm shown)

| cell | family | model | baseline | metric | n | delta | date-CI95 | p | q_BH(global) | Holm(global) | Holm(family-only) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| injury_timing_vs_base_brier | injury_timing | FAM_injury_timing | BASE_MID_LOGIT | brier | 34006 | +0.00031 | [-0.00004, +0.00078] | 0.093 | 0.495 | 1.000 | 1.000 |
| injury_timing_vs_mid_brier | injury_timing | FAM_injury_timing | MID | brier | 34006 | +0.00031 | [-0.00006, +0.00074] | 0.096 | 0.495 | 1.000 | 1.000 |
| injury_timing_vs_base_logloss | injury_timing | FAM_injury_timing | BASE_MID_LOGIT | logloss | 34006 | +0.00096 | [+0.00002, +0.00219] | 0.043 | 0.420 | 1.000 | 0.682 |
| injury_timing_vs_mid_logloss | injury_timing | FAM_injury_timing | MID | logloss | 34006 | +0.00100 | [+0.00004, +0.00213] | 0.047 | 0.420 | 1.000 | 0.700 |
| book_disagreement_vs_base_brier | book_disagreement | FAM_book_disagreement | BASE_MID_LOGIT | brier | 34006 | +0.00005 | [-0.00011, +0.00022] | 0.632 | 0.999 | 1.000 | 1.000 |
| book_disagreement_vs_mid_brier | book_disagreement | FAM_book_disagreement | MID | brier | 34006 | +0.00004 | [-0.00013, +0.00022] | 0.658 | 0.999 | 1.000 | 1.000 |
| book_disagreement_vs_base_logloss | book_disagreement | FAM_book_disagreement | BASE_MID_LOGIT | logloss | 34006 | +0.00012 | [-0.00027, +0.00062] | 0.609 | 0.999 | 1.000 | 1.000 |
| book_disagreement_vs_mid_logloss | book_disagreement | FAM_book_disagreement | MID | logloss | 34006 | +0.00016 | [-0.00036, +0.00071] | 0.589 | 0.999 | 1.000 | 1.000 |
| schedule_vs_base_brier | schedule | FAM_schedule | BASE_MID_LOGIT | brier | 34006 | +0.00007 | [-0.00010, +0.00027] | 0.582 | 0.999 | 1.000 | 1.000 |
| schedule_vs_mid_brier | schedule | FAM_schedule | MID | brier | 34006 | +0.00006 | [-0.00009, +0.00025] | 0.514 | 0.999 | 1.000 | 1.000 |
| schedule_vs_base_logloss | schedule | FAM_schedule | BASE_MID_LOGIT | logloss | 34006 | +0.00025 | [-0.00025, +0.00088] | 0.462 | 0.999 | 1.000 | 1.000 |
| schedule_vs_mid_logloss | schedule | FAM_schedule | MID | logloss | 34006 | +0.00028 | [-0.00013, +0.00077] | 0.253 | 0.712 | 1.000 | 1.000 |
| box_form_vs_base_brier | box_form | FAM_box_form | BASE_MID_LOGIT | brier | 34006 | +0.00017 | [-0.00004, +0.00032] | 0.104 | 0.495 | 1.000 | 1.000 |
| box_form_vs_mid_brier | box_form | FAM_box_form | MID | brier | 34006 | +0.00016 | [-0.00005, +0.00033] | 0.120 | 0.495 | 1.000 | 1.000 |
| box_form_vs_base_logloss | box_form | FAM_box_form | BASE_MID_LOGIT | logloss | 34006 | +0.00057 | [-0.00014, +0.00121] | 0.123 | 0.495 | 1.000 | 1.000 |
| box_form_vs_mid_logloss | box_form | FAM_box_form | MID | logloss | 34006 | +0.00061 | [-0.00025, +0.00141] | 0.172 | 0.586 | 1.000 | 1.000 |
| base_vs_mid_brier | base | BASE_MID_LOGIT | MID | brier | 34006 | -0.00001 | [-0.00006, +0.00005] | 0.799 | 0.999 | 1.000 | nan |
| base_vs_ask_brier | base | BASE_MID_LOGIT | ASK | brier | 34006 | -0.00013 | [-0.00019, -0.00005] | 0.001 | 0.120 | 0.120 | nan |
| base_vs_mid_logloss | base | BASE_MID_LOGIT | MID | logloss | 34006 | +0.00004 | [-0.00020, +0.00029] | 0.787 | 0.999 | 1.000 | nan |
| base_vs_ask_logloss | base | BASE_MID_LOGIT | ASK | logloss | 34006 | -0.00053 | [-0.00078, -0.00024] | 0.004 | 0.120 | 0.352 | nan |

### Feature-discovery candidate cells (new causal candidates, expanding WF)

| cell | n | delta | date-CI95 | p | q_BH(global) | Holm(global) |
|---|---|---|---|---|---|---|
| cand_opp_pace10_vs_base_brier | 34006 | +0.00005 | [-0.00002, +0.00011] | 0.125 | 0.495 | 1.000 |
| cand_opp_pace10_vs_mid_brier | 34006 | +0.00004 | [-0.00002, +0.00011] | 0.156 | 0.585 | 1.000 |
| cand_shot_diet_eff_vs_base_brier | 34006 | +0.00001 | [-0.00001, +0.00004] | 0.317 | 0.865 | 1.000 |
| cand_shot_diet_eff_vs_mid_brier | 34006 | +0.00001 | [-0.00006, +0.00007] | 0.922 | 0.999 | 1.000 |
| cand_stat_ge_line5_vs_base_brier | 34006 | +0.00009 | [-0.00002, +0.00019] | 0.083 | 0.495 | 1.000 |
| cand_stat_ge_line5_vs_mid_brier | 34006 | +0.00008 | [-0.00004, +0.00020] | 0.220 | 0.676 | 1.000 |
| cand_minutes_cv5_vs_base_brier | 34006 | +0.00002 | [+0.00000, +0.00004] | 0.017 | 0.240 | 1.000 |
| cand_minutes_cv5_vs_mid_brier | 34006 | +0.00001 | [-0.00005, +0.00008] | 0.702 | 0.999 | 1.000 |

## 4. Fee-adjusted taker ROI at real Kalshi asks and pass/fail gate

| cell | model | threshold | n | dates | ROI | date-CI95 | game-CI95 | p(ROI<=0) | q_BH | Holm |
|---|---|---|---|---|---|---|---|---|---|---|
| ROI_BASE_MID_LOGIT_th0.0 | BASE_MID_LOGIT | 0.0 | 0 | 0 | — | — | — | — | — | — |
| ROI_BASE_MID_LOGIT_th0.005 | BASE_MID_LOGIT | 0.005 | 0 | 0 | — | — | — | — | — | — |
| ROI_BASE_MID_LOGIT_th0.01 | BASE_MID_LOGIT | 0.01 | 0 | 0 | — | — | — | — | — | — |
| ROI_BASE_MID_LOGIT_th0.02 | BASE_MID_LOGIT | 0.02 | 0 | 0 | — | — | — | — | — | — |
| ROI_BASE_MID_LOGIT_th0.03 | BASE_MID_LOGIT | 0.03 | 0 | 0 | — | — | — | — | — | — |
| ROI_FAM_injury_timing_th0.0 | FAM_injury_timing | 0.0 | 1505 | 12 | -0.0693 | [-0.1196, -0.0137] | [-0.1280, -0.0173] | 0.995 | 0.999 | 1.000 |
| ROI_FAM_injury_timing_th0.005 | FAM_injury_timing | 0.005 | 1505 | 12 | -0.0693 | [-0.1196, -0.0137] | [-0.1280, -0.0173] | 0.995 | 0.999 | 1.000 |
| ROI_FAM_injury_timing_th0.01 | FAM_injury_timing | 0.01 | 1505 | 12 | -0.0693 | [-0.1196, -0.0137] | [-0.1280, -0.0173] | 0.995 | 0.999 | 1.000 |
| ROI_FAM_injury_timing_th0.02 | FAM_injury_timing | 0.02 | 1377 | 12 | -0.0773 | [-0.1337, -0.0204] | [-0.1329, -0.0212] | 0.999 | 0.999 | 1.000 |
| ROI_FAM_injury_timing_th0.03 | FAM_injury_timing | 0.03 | 1022 | 12 | -0.0550 | [-0.1307, +0.0257] | [-0.1227, +0.0156] | 0.894 | 0.999 | 1.000 |
| ROI_PLAC_injury_timing_th0 | PLAC_injury_timing | 0.0 | 495 | 12 | -0.0638 | [-0.1061, -0.0163] | [-0.1047, -0.0198] | 0.994 | 0.999 | 1.000 |
| ROI_FAM_book_disagreement_th0.0 | FAM_book_disagreement | 0.0 | 462 | 7 | -0.0539 | [-0.1779, -0.0241] | [-0.1179, -0.0009] | 0.987 | 0.999 | 1.000 |
| ROI_FAM_book_disagreement_th0.005 | FAM_book_disagreement | 0.005 | 462 | 7 | -0.0539 | [-0.1779, -0.0241] | [-0.1179, -0.0009] | 0.987 | 0.999 | 1.000 |
| ROI_FAM_book_disagreement_th0.01 | FAM_book_disagreement | 0.01 | 462 | 7 | -0.0539 | [-0.1779, -0.0241] | [-0.1179, -0.0009] | 0.987 | 0.999 | 1.000 |
| ROI_FAM_book_disagreement_th0.02 | FAM_book_disagreement | 0.02 | 378 | 7 | -0.0650 | [-0.3091, -0.0065] | [-0.1424, -0.0036] | 0.979 | 0.999 | 1.000 |
| ROI_FAM_book_disagreement_th0.03 | FAM_book_disagreement | 0.03 | 224 | 7 | -0.0726 | [-0.1770, +0.0755] | [-0.1982, +0.0437] | 0.906 | 0.999 | 1.000 |
| ROI_PLAC_book_disagreement_th0 | PLAC_book_disagreement | 0.0 | 464 | 9 | -0.0538 | [-0.0987, -0.0093] | [-0.1333, +0.0207] | 0.985 | 0.999 | 1.000 |
| ROI_FAM_schedule_th0.0 | FAM_schedule | 0.0 | 507 | 9 | -0.0856 | [-0.1606, +0.0086] | [-0.1608, -0.0122] | 0.961 | 0.999 | 1.000 |
| ROI_FAM_schedule_th0.005 | FAM_schedule | 0.005 | 507 | 9 | -0.0856 | [-0.1606, +0.0086] | [-0.1608, -0.0122] | 0.961 | 0.999 | 1.000 |
| ROI_FAM_schedule_th0.01 | FAM_schedule | 0.01 | 507 | 9 | -0.0856 | [-0.1606, +0.0086] | [-0.1608, -0.0122] | 0.961 | 0.999 | 1.000 |
| ROI_FAM_schedule_th0.02 | FAM_schedule | 0.02 | 356 | 8 | -0.1139 | [-0.2077, -0.0001] | [-0.2081, -0.0122] | 0.975 | 0.999 | 1.000 |
| ROI_FAM_schedule_th0.03 | FAM_schedule | 0.03 | 182 | 6 | -0.1304 | [-0.2714, +0.0056] | [-0.2846, +0.0207] | 0.949 | 0.999 | 1.000 |
| ROI_PLAC_schedule_th0 | PLAC_schedule | 0.0 | 338 | 11 | -0.0530 | [-0.0772, -0.0001] | [-0.1137, +0.0050] | 0.975 | 0.999 | 1.000 |
| ROI_FAM_box_form_th0.0 | FAM_box_form | 0.0 | 2320 | 12 | -0.0176 | [-0.0340, +0.0031] | [-0.0472, +0.0098] | 0.951 | 0.999 | 1.000 |
| ROI_FAM_box_form_th0.005 | FAM_box_form | 0.005 | 2320 | 12 | -0.0176 | [-0.0340, +0.0031] | [-0.0472, +0.0098] | 0.951 | 0.999 | 1.000 |
| ROI_FAM_box_form_th0.01 | FAM_box_form | 0.01 | 2320 | 12 | -0.0176 | [-0.0340, +0.0031] | [-0.0472, +0.0098] | 0.951 | 0.999 | 1.000 |
| ROI_FAM_box_form_th0.02 | FAM_box_form | 0.02 | 2043 | 12 | -0.0160 | [-0.0359, +0.0081] | [-0.0462, +0.0131] | 0.911 | 0.999 | 1.000 |
| ROI_FAM_box_form_th0.03 | FAM_box_form | 0.03 | 1329 | 12 | -0.0145 | [-0.0332, +0.0131] | [-0.0548, +0.0242] | 0.870 | 0.999 | 1.000 |
| ROI_PLAC_box_form_th0 | PLAC_box_form | 0.0 | 737 | 12 | -0.0476 | [-0.0794, -0.0147] | [-0.0820, -0.0138] | 0.997 | 0.999 | 1.000 |

- **Gate checks:** {
 "test_dates": 14,
 "need_dates_ge_15": false,
 "any_roi_ci_gt0": false,
 "any_roi_n_ge_50_dates_ge_15": false,
 "any_roi_sig_holm": false,
 "best_family": "book_disagreement",
 "best_family_brier": 0.13574861753352632,
 "mid_brier": 0.13570803020055283,
 "base_brier": 0.13570115156326193,
 "deployable_fix_candidates": {
  "injury_timing": false,
  "book_disagreement": false,
  "schedule": false,
  "box_form": false
 },
 "deployable_fix": false,
 "edge": false
}
- **B1_market_close comparison on covered rows:** [
 {
  "model": "BASE_MID_LOGIT",
  "baseline": "B1_market_close",
  "n": 2098,
  "n_dates": 8,
  "delta_brier": -0.0003490187211652127,
  "delta_logloss": -0.0008958841768515489,
  "ci_brier": [
   -0.0018984448953309509,
   0.0010496580527767044
  ],
  "ci_logloss": [
   -0.0044201528424283225,
   0.0022825238104282907
  ],
  "brier_model": 0.2205151238578529,
  "brier_b1": 0.22086414257901812
 },
 {
  "model": "FAM_injury_timing",
  "baseline": "B1_market_close",
  "n": 2098,
  "n_dates": 8,
  "delta_brier": 0.0013588306679175708,
  "delta_logloss": 0.003034585346540552,
  "ci_brier": [
   -0.0016967219162469312,
   0.004756847595256906
  ],
  "ci_logloss": [
   -0.004048565566803994,
   0.010449195855864523
  ],
  "brier_model": 0.22222297324693568,
  "brier_b1": 0.22086414257901812
 },
 {
  "model": "FAM_book_disagreement",
  "baseline": "B1_market_close",
  "n": 2098,
  "n_dates": 8,
  "delta_brier": 4.234808624188242e-05,
  "delta_logloss": 9.142895415032215e-05,
  "ci_brier": [
   -0.0008126618574257002,
   0.0009443824657831811
  ],
  "ci_logloss": [
   -0.0019121523528461185,
   0.0020961348564305124
  ],
  "brier_model": 0.22090649066526,
  "brier_b1": 0.22086414257901812
 },
 {
  "model": "FAM_schedule",
  "baseline": "B1_market_close",
  "n": 2098,
  "n_dates": 8,
  "delta_brier": -0.00029659878869546795,
  "delta_logloss": -0.000780741414994276,
  "ci_brier": [
   -0.0017984992615304332,
   0.001587600381948941
  ],
  "ci_logloss": [
   -0.004418366882714277,
   0.0033029853755890764
  ],
  "brier_model": 0.22056754379032265,
  "brier_b1": 0.22086414257901812
 },
 {
  "model": "FAM_box_form",
  "baseline": "B1_market_close",
  "n": 2098,
  "n_dates": 8,
  "delta_brier": 0.0006442815944931601,
  "delta_logloss": 0.0013026223853602795,
  "ci_brier": [
   -0.0019151706212646258,
   0.002977870659861621
  ],
  "ci_logloss": [
   -0.004497836722981788,
   0.006607238020063582
  ],
  "brier_model": 0.2215084241735113,
  "brier_b1": 0.22086414257901812
 }
]

## 5. Historical analog (2023-24..2025-26, closing consensus base)

### NBA (n=147886, test rows=98462, test seasons=['2024-25', '2025-26'], book-disagreement coverage=146610)

| model | n | Brier | logloss |
|---|---|---|---|
| BASE_CONSENSUS_LOGIT | 98462 | 0.24501 | 0.68298 |
| CONSENSUS_FAIR | 98462 | 0.24505 | 0.68309 |
| ASK | 98462 | 0.24618 | 0.68538 |
| FAM_schedule | 98462 | 0.24488 | 0.68272 |
| FAM_box_form | 98462 | 0.24489 | 0.68275 |
| FAM_book_disagreement | 98462 | 0.24483 | 0.68262 |
| CAND_cand_hist_form_z | 98462 | 0.24501 | 0.68298 |
| CAND_cand_hist_min_cv | 98462 | 0.24475 | 0.68246 |

### NHL (n=20302, test rows=12256, test seasons=['2024-25', '2025-26'], book-disagreement coverage=20100)

| model | n | Brier | logloss |
|---|---|---|---|
| BASE_CONSENSUS_LOGIT | 12256 | 0.24269 | 0.67827 |
| CONSENSUS_FAIR | 12256 | 0.24255 | 0.67799 |
| ASK | 12256 | 0.24373 | 0.68043 |
| FAM_schedule | 12256 | 0.24228 | 0.67743 |
| FAM_box_form | 12256 | 0.24385 | 0.68077 |
| FAM_book_disagreement | 12256 | 0.24218 | 0.67723 |

| sport | family | metric | baseline | n | delta | date-CI95 | p | q_BH(hist) | Holm(hist) |
|---|---|---|---|---|---|---|---|---|---|
| NBA | schedule | brier | BASE_CONSENSUS_LOGIT | 98462 | -0.00013 | [-0.00029, +0.00004] | 0.147 | 0.439 | 1.000 |
| NBA | schedule | brier | CONSENSUS_FAIR | 98462 | -0.00018 | [-0.00037, +0.00003] | 0.087 | 0.400 | 1.000 |
| NBA | schedule | logloss | BASE_CONSENSUS_LOGIT | 98462 | -0.00026 | [-0.00062, +0.00010] | 0.130 | 0.439 | 1.000 |
| NBA | schedule | logloss | CONSENSUS_FAIR | 98462 | -0.00036 | [-0.00079, +0.00006] | 0.100 | 0.400 | 1.000 |
| NBA | box_form | brier | BASE_CONSENSUS_LOGIT | 98462 | -0.00011 | [-0.00033, +0.00010] | 0.330 | 0.659 | 1.000 |
| NBA | box_form | brier | CONSENSUS_FAIR | 98462 | -0.00016 | [-0.00039, +0.00009] | 0.220 | 0.543 | 1.000 |
| NBA | box_form | logloss | BASE_CONSENSUS_LOGIT | 98462 | -0.00023 | [-0.00065, +0.00021] | 0.285 | 0.598 | 1.000 |
| NBA | box_form | logloss | CONSENSUS_FAIR | 98462 | -0.00033 | [-0.00079, +0.00014] | 0.167 | 0.439 | 1.000 |
| NBA | book_disagreement | brier | BASE_CONSENSUS_LOGIT | 98462 | -0.00018 | [-0.00031, -0.00003] | 0.025 | 0.210 | 0.949 |
| NBA | book_disagreement | brier | CONSENSUS_FAIR | 98462 | -0.00022 | [-0.00039, -0.00006] | 0.005 | 0.070 | 0.210 |
| NBA | book_disagreement | logloss | BASE_CONSENSUS_LOGIT | 98462 | -0.00036 | [-0.00063, -0.00009] | 0.012 | 0.131 | 0.487 |
| NBA | book_disagreement | logloss | CONSENSUS_FAIR | 98462 | -0.00046 | [-0.00083, -0.00010] | 0.005 | 0.070 | 0.210 |
| NHL | schedule | brier | BASE_CONSENSUS_LOGIT | 12256 | -0.00042 | [-0.00140, +0.00070] | 0.447 | 0.853 | 1.000 |
| NHL | schedule | brier | CONSENSUS_FAIR | 12256 | -0.00028 | [-0.00137, +0.00078] | 0.554 | 0.970 | 1.000 |
| NHL | schedule | logloss | BASE_CONSENSUS_LOGIT | 12256 | -0.00085 | [-0.00307, +0.00137] | 0.472 | 0.862 | 1.000 |
| NHL | schedule | logloss | CONSENSUS_FAIR | 12256 | -0.00056 | [-0.00289, +0.00172] | 0.669 | 1.000 | 1.000 |
| NHL | box_form | brier | BASE_CONSENSUS_LOGIT | 12256 | +0.00115 | [-0.00019, +0.00249] | 0.105 | 0.400 | 1.000 |
| NHL | box_form | brier | CONSENSUS_FAIR | 12256 | +0.00129 | [+0.00005, +0.00261] | 0.040 | 0.280 | 1.000 |
| NHL | box_form | logloss | BASE_CONSENSUS_LOGIT | 12256 | +0.00249 | [-0.00056, +0.00526] | 0.090 | 0.400 | 1.000 |
| NHL | box_form | logloss | CONSENSUS_FAIR | 12256 | +0.00278 | [-0.00006, +0.00560] | 0.055 | 0.330 | 1.000 |
| NHL | book_disagreement | brier | BASE_CONSENSUS_LOGIT | 12256 | -0.00051 | [-0.00111, +0.00016] | 0.147 | 0.439 | 1.000 |
| NHL | book_disagreement | brier | CONSENSUS_FAIR | 12256 | -0.00037 | [-0.00104, +0.00031] | 0.272 | 0.598 | 1.000 |
| NHL | book_disagreement | logloss | BASE_CONSENSUS_LOGIT | 12256 | -0.00105 | [-0.00237, +0.00032] | 0.160 | 0.439 | 1.000 |
| NHL | book_disagreement | logloss | CONSENSUS_FAIR | 12256 | -0.00077 | [-0.00207, +0.00057] | 0.277 | 0.598 | 1.000 |

| sport | candidate | metric | n | delta | date-CI95 | p |
|---|---|---|---|---|---|---|
| NBA | cand_hist_form_z | brier | 98462 | -0.00000 | [-0.00003, +0.00002] | 0.772 |
| NBA | cand_hist_min_cv | brier | 98462 | -0.00026 | [-0.00042, -0.00010] | 0.005 |

## 6. Multiplicity and pass/fail gate

- Global ledger: 132 cells across panel+historical; kinds={'delta': 56, 'delta_b1': 10, 'roi': 24, 'hist_cand': 2, 'hist': 24, 'hist_roi': 16}; global BH q<=0.05=0; Holm<=0.05=0; beneficial both=0.
- EDGE=False reason: test window has 14 settled ET dates (<15); no ROI cell passes game+date CI lower>0 with BH/Holm and n>=50/>=15 dates; no family beats B1 and Kalshi mid on Brier/log-loss after global Holm.
- DEPLOYABLE_FIX=False: family calibration/process candidates={'injury_timing': False, 'book_disagreement': False, 'schedule': False, 'box_form': False} (requires both Brier and logloss vs mid with global Holm<=0.05, BH<=0.05 and date-CI upper<0).
- **Frozen evaluator / blind recompute:** frozen_evaluator on primary (best-family) OOS test table (real Kalshi ask, taker fee) reported {"n": 34006, "hit_rate": 0.5118802564253367, "brier": 0.13574861753352632, "log_loss": 0.4336245336657058, "brier_model": 0.13574861753352632, "brier_market": 0.13582628359701232, "brier_skill_vs_market": 0.000571804377100027, "roi_pre_fee": -0.04493411334670841, "roi_post_fee": -0.08047583418392275, "roi_post_fee_boot95_cluster": [-0.09829258566993536, -0.06228642665879066], "p_value_roi_post_fee_le0": 1.0, "cluster_col": "game_id", "n_clusters": 480}; blind_recompute result=PROMOTE_OK (reproduction_ok=True, brier_skill_vs_market=0.000571804377100027, n_recomputed=34006). Note: blind_recompute PROMOTE_OK/reproduction PASS means the claimed numbers reproduced; the mechanical brier_skill vs ask is only +0.000572 and the OOS fee-adjusted ROI is negative with clustered CI below zero, so the predeclared EDGE gates (BH/Holm, n>=50 over >=15 ET dates, clustered ROI CI>0, beats B1 and Kalshi mid) still fail and the verdict remains NO EDGE.
- **Next branches if NO EDGE:** (1) expand the Dec-2026 settled test window to >=15 ET dates with completed results and test whether partial-coverage families (book disagreement prop closes, NBA injury timing) add Brier beyond mid on covered subsets; (2) test cross-market relative value / line-shopping and maker fill adverse selection with the reusable maker_fill_simulator against raw shadow quotes, where price rather than probability accuracy is the target.

## 7. Artifacts and hygiene

- Report: `/workspace/master-betting/research/freebuff_runs/fbq901_ml_mid_brier_ceiling_feature_family_ladder.md`; metrics JSON: `/workspace/master-betting/research/freebuff_runs/fbq901_ml_mid_brier_ceiling_feature_family_ladder.json`; script: `/workspace/master-betting/research/freebuff_runs/fbq901_ml_mid_brier_ceiling_feature_family_ladder.py`. No `_preds.csv` is kept because the verdict is NO EDGE; transient OOS prediction tables used for frozen_evaluator/blind_recompute were deleted. All intermediate panels/agent37 outputs/worker files are removed from `research/freebuff_runs/fbq901_work/`; shared input parquets and other studies untouched; no existing study report overwritten; MASTER_FINDINGS append-only.

