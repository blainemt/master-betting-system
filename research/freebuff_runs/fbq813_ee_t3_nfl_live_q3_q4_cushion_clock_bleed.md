# FBQ-813: EE all-sport boosters T3 — NFL live Q3/Q4 cushion boosters (clock-bleed under totals, two-score lead spread cushions, prevent-defense veto, weather lock-in)

Research only. Paper only. Zero live wiring, zero bets/orders/API calls/RFQs, no secrets read or printed, no recorder or live process touched. All new files were written inside `research/freebuff_runs/`. SQLite was not opened (all inputs are CSV/JSON/Parquet). Generated: 2026-12-27T11:47:20.023199Z

**Verdict: INCONCLUSIVE** (`EDGE=False`, `DEPLOYABLE_FIX=False`).

## 0. Strongest counterargument first

- **Live NFL ladder prices exist for only ONE ET slate date (2026-12-13) and 12 games.** The full Q3/Q4 85-98c band on that day is 311 unique contract-sides from 811 batch-rung-side observations across 12 games. That is 1 ET date vs the 15-date floor and 1 date gives no date-cluster CI (cluster count 1). A single-date 100% hit rate on correlated 92-93c legs is not surprising: if each of 8 independent games has true hit probability 0.92, the chance all 8 hit is about 0.51. No live ROI or EDGE claim can be made from one date.
- **F1/F2 and historical F3 live folds are not estimable.** The live capture starts 2026-12-09; no live game-state rows or live NFL Kalshi ladder prices exist for 2023-24, 2024-25 or 2025-26. In addition, the documented `nfl_situation` field is an empty object in all 4,714 rows that contain it (and null in 46); possession/down/distance come from ESPN `sb_situation`, which has down/distance on 2,177 of 2,199 Q3/Q4 rows and possession on 2,030 of them.
- **The market already prices the cushion and the frozen state model does not beat Kalshi mid.** On the only priced date, the frozen state-normal model has worse Brier than Kalshi mid on every primary cell (for spread_lead_hold_two_score n=66, Brier model 0.0266 vs mid 0.0087, dBrier(mid-model)=-0.01789). High-ask booster legs need hit rate above ask+fee (~93-94c); on one date all spread cushion legs hit, but that is sampling noise, and the price-matched placebo has the same 100% hit profile.
- **The veto and weather mechanisms are not identified.** The prevent-defense state was rare on 2026-12-13: in the unique view the two-score total-under cell has n_veto=6 and n_unveto=24, and both cells hit 100% (no loss to remove). Temp and wind are missing for all Dec-2026 NFL rows in `data/raw/nfl_games.csv` (captured temp non-null=0/23, wind non-null=0/23); weather can only be tested by roof (outdoors/open vs dome/closed), with only 5 dome/closed games captured in December. Outcome-only across all 23 games: a Q3/Q4 two-score lead was held (leader won) in 15 games at rate 86.67%, but the lead was preserved (final margin >= original lead) in only 53.33%; TB@BAL led by 9 in Q4 and lost.
- **Feature discovery does not rescue the live claim.** Five strictly-prior candidate variables (prior-season team pass share, pace, EPA/play; rest-days difference; outdoor roof; division game) tested walk-forward on the surrogate game-total-under target vs the real-vig B1 alternate-total ladder do not beat B1 out of sample: fold best dBrier(B1-model) across F1/F2/F3 are -0.01141, 0.00119, 0.00054. The target is a full-game surrogate, not a live cushion leg, and no BH-significant feature add-on was found.

## 1. Data, coverage and guardrails

- **Live game state (`research/live_game/capture/`, daily JSONL files for 2026-12-09 through 2026-12-26, read-only):** 4,760 NFL rows across 23 games and 8 ET dates (2026-12-10, 2026-12-13, 2026-12-14, 2026-12-17, 2026-12-19, 2026-12-21, 2026-12-25, 2026-12-26); 2,199 Q3/Q4 rows; `nfl_situation` non-empty rows=0 (empty dict=4,714, null=46); `sb_situation` Q3/Q4 down/distance present on 2,177/2,199, possession present on 2,030; malformed JSON lines skipped=24; capture vs nfl_games final score mismatches=0. ET dates use America/New_York conversion of `start_utc`, not UTC slicing.
- **Live NFL Kalshi ladder (`research/live_game/capture/joined_ladder/`, read-only):** NFL batches exist only in `batches_2026-12-13.jsonl` (178 SPREAD/TOTAL batches, 128 aligned to a Q3/Q4 state; median state-batch lag 18.8 s, max 46.3 s). Candidate sides use real Kalshi asks in [0.85,0.98], ask-bid spread <= 0.06, both YES/NO sides, graded by final score on `nfl_games.csv` matched by ESPN event id and cross-checked with capture finals. All Q3/Q4 candidates: 811 all-batch rows / 311 unique (game,ticker,side) rows; games=12; ET dates=['2026-12-13']. Snapshot-attached view (for coverage only): 324 fresh NFL attachments, 246 with a Q3/Q4 state.
- **Pregame Kalshi F3 coverage audit (`research/model_continuous/quote_time_log/log/`, read-only):** NFL rows=147,262, tickers=2,234, ET dates=13 (2026-12-03..2026-12-27), series={'KXNFLSPREAD': {'rows': 80944, 'tickers': 1226, 'et_dates': 13, 'date_min': '2026-12-03', 'date_max': '2026-12-27'}, 'KXNFLTOTAL': {'rows': 60002, 'tickers': 912, 'et_dates': 13, 'date_min': '2026-12-03', 'date_max': '2026-12-27'}, 'KXNFLGAME': {'rows': 6316, 'tickers': 96, 'et_dates': 13, 'date_min': '2026-12-03', 'date_max': '2026-12-27'}}. `research/forward_tracker/results.jsonl` has 31,540 rows and 0 NFL (KXNFL*) rows; it settles NBA/NHL/NCAAB only. F3 coverage gate (15+ ET dates, 23k+ legs) = **False** for both the pregame NFL panel (13 dates, 2,234 tickers) and the live panel (1 date, 12 games, 311 unique legs).
- **`fs_parlay_legs.parquet` audit:** total rows=949,971; translated_main_fair rows=631,421 (banned, used=0); NFL rows=82,076 (561 games), all book_contract props; NFL spread/total market rows=0; NFL real-vig 85-98c spread/total rows=0; NFL translated_main_fair rows=0. No synthetic-ask row is used anywhere.
- **Real-vig B1_market_close source (`data/odds_api_historical/event_odds/sport=nfl/kind=close_alts/`, read-only):** 801 files / 882,944 rows; alternate_totals rows=458,466; valid book-point rows after vig filter (vig<=0.15, median 0.0632 )= 226,234; main-total events=778; matched REG games=752 by season {'2024': 272, '2025': 272, '2026': 208}; point vs nfl_games total_line median diff 0.5 (<=1 pt share 99.47%). B1 is the median de-vig p(under) across books at the main total point. 2023-24 real-vig closes are absent from this source; training folds use `nfl_games.csv` closing total + over/under odds de-vig (single-book) as the training anchor.
- **Weather audit:** Dec-2026 REG games temp non-null=0/51, wind non-null=0/51, roof non-null=51/51; captured games roof counts={'outdoors': 18, 'dome': 4, 'closed': 1}. Weather lock-in is therefore tested with roof only; temp/wind cold-wind lock-in is INCONCLUSIVE (field absent for the winter capture).
- **Guardrails:** exact ceil taker fee `ceil(7*p*(1-p)*100)/100`; spread <= 0.06; real Kalshi ask; DNP/scalar settlements not applicable (game-line rungs settle on final score, half-point lines no push); ET slate dates; Nov 28-29 excluded from all fits/scores; paid feeds not used; no maker-ROI claim (no maker simulation run because no maker claim is made); no bets/APIs/secrets/recorders/live models touched; no existing git-tracked report overwritten.

## 2. Fixed split and fold status

| Fold | Definition | Status | Reason |
|---|---|---|---|
| F1 | train 2023-24 -> test 2024-25 | INCONCLUSIVE | No live-state capture and no live NFL Kalshi ladder prices before Dec 2026; live cushion legs cannot be scored. |
| F2 | train 2023-24+2024-25 -> test 2025-26 | INCONCLUSIVE | Same: no historical live NBA/NFL state or live prices; `nfl_situation` absent/empty. |
| F3 live | frozen prior fit -> Dec-2026 live real-ask check | INCONCLUSIVE | 1 ET date (2026-12-13), 12 games, 1 date cluster; 15-date gate False, 50-bet per-cell gate False for primary two-score cells; Kalshi mid baseline computed but no model win. |
| Historical surrogate | F1/F2/F3 game total under vs B1 alt-total ladder (2023-24..2026-27 YTD) | Evaluated | Used only for new-feature discovery; not a live cushion-leg target. |

## 3. Live 85-98c booster accounting (2026-12-13, single date, descriptive)

Primary accounting uses unique (game,ticker,side) first-qualifying-batch rows; the all-batch sensitivity is in the JSON. All cells below are Q3/Q4, side ask 0.85-0.98, ask-bid<=0.06, exact ceil fee, one $1-face contract per row; stake=cost=ask+fee, P&L=hit-cost, ROI=P&L/stake (dollars per $1 staked). `p_model` is a frozen state-normal model (remaining-time sigma; no market price input). `mid`=(bid+ask)/2.

| Cell (unique) | n | games | ET dates | hit | mean ask | hit-ask | fee | ROI | game-cluster 95% CI | blowup | Brier model | Brier mid | dBrier mid-model |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|
| total_under_all_Q3Q4 | 67 | 11 | 1 | 0.9104 | 0.9163 | -0.0058 | 0.0100 | -1.71% | [-0.14143,+0.07843] | 0.0896 | 0.0898 | 0.0778 | -0.01197 |
| total_under_two_score | 30 | 5 | 1 | 1.0000 | 0.9140 | 0.0860 | 0.0100 | 8.23% | [+0.06825,+0.09345] | 0.0000 | 0.0106 | 0.0107 | 0.00006 |
| total_under_two_score_clockbleed | 8 | 2 | 1 | 1.0000 | 0.9375 | 0.0625 | 0.0100 | 5.54% | NA | 0.0000 | 0.0032 | 0.0061 | 0.00294 |
| total_under_two_score_unvetoed | 24 | 4 | 1 | 1.0000 | 0.9150 | 0.0850 | 0.0100 | 8.11% | [+0.07047,+0.08696] | 0.0000 | 0.0095 | 0.0105 | 0.00104 |
| total_under_two_score_vetoed | 6 | 2 | 1 | 1.0000 | 0.9100 | 0.0900 | 0.0100 | 8.70% | NA | 0.0000 | 0.0150 | 0.0111 | -0.00389 |
| total_under_two_score_outdoor | 30 | 5 | 1 | 1.0000 | 0.9140 | 0.0860 | 0.0100 | 8.23% | [+0.06825,+0.09244] | 0.0000 | 0.0106 | 0.0107 | 0.00006 |
| total_under_two_score_indoor | 0 | 0 | 0 | NA | NA | NA | NA | NA | NA | NA | NA | NA | NA |
| spread_lead_hold_all_Q3Q4 | 128 | 12 | 1 | 1.0000 | 0.9227 | 0.0773 | 0.0100 | 7.21% | [+0.06417,+0.07975] | 0.0000 | 0.0327 | 0.0090 | -0.02371 |
| spread_lead_hold_two_score | 66 | 8 | 1 | 1.0000 | 0.9223 | 0.0777 | 0.0100 | 7.26% | [+0.06075,+0.08584] | 0.0000 | 0.0266 | 0.0087 | -0.01789 |
| spread_lead_hold_two_score_clockbleed | 16 | 2 | 1 | 1.0000 | 0.9281 | 0.0719 | 0.0100 | 6.60% | NA | 0.0000 | 0.0241 | 0.0076 | -0.01653 |
| spread_lead_hold_two_score_unvetoed | 53 | 8 | 1 | 1.0000 | 0.9172 | 0.0828 | 0.0100 | 7.86% | [+0.06961,+0.09044] | 0.0000 | 0.0325 | 0.0096 | -0.02291 |
| spread_lead_hold_two_score_vetoed | 13 | 4 | 1 | 1.0000 | 0.9431 | 0.0569 | 0.0100 | 4.92% | [+0.03926,+0.08865] | 0.0000 | 0.0025 | 0.0051 | 0.00258 |
| spread_lead_hold_two_score_outdoor | 54 | 6 | 1 | 1.0000 | 0.9239 | 0.0761 | 0.0100 | 7.08% | [+0.05682,+0.08603] | 0.0000 | 0.0310 | 0.0084 | -0.02269 |
| spread_lead_hold_two_score_indoor | 12 | 2 | 1 | 1.0000 | 0.9150 | 0.0850 | 0.0100 | 8.11% | NA | 0.0000 | 0.0065 | 0.0102 | 0.00373 |
| spread_leader_yes_hold_two_score | 63 | 8 | 1 | 1.0000 | 0.9195 | 0.0805 | 0.0100 | 7.58% | [+0.06191,+0.09275] | 0.0000 | 0.0277 | 0.0091 | -0.01859 |
| spread_trailer_no_cushion_two_score | 3 | 2 | 1 | 1.0000 | 0.9800 | 0.0200 | 0.0100 | 1.01% | NA | 0.0000 | 0.0039 | 0.0007 | -0.00319 |
| spread_blowout_cap_two_score | 16 | 7 | 1 | 1.0000 | 0.9294 | 0.0706 | 0.0100 | 6.45% | [+0.04868,+0.08334] | 0.0000 | 0.0313 | 0.0084 | -0.02291 |

**All-batch sensitivity (811 rows, clustered by game and 1 date; primary gate cells):**

| Cell (all batches) | n | games | hit | ask | hit-ask | fee | ROI | blowup | Brier model | Brier mid | dBrier mid-model |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| total_under_all_Q3Q4 | 179 | 11 | 0.9385 | 0.9323 | 0.0063 | 0.0100 | -0.40% | 0.0615 | 0.0614 | 0.0554 | -0.00603 |
| total_under_two_score | 80 | 6 | 1.0000 | 0.9347 | 0.0653 | 0.0100 | 5.85% | 0.0000 | 0.0067 | 0.0070 | 0.00032 |
| total_under_two_score_clockbleed | 8 | 2 | 1.0000 | 0.9375 | 0.0625 | 0.0100 | 5.54% | 0.0000 | 0.0032 | 0.0061 | 0.00294 |
| spread_lead_hold_all_Q3Q4 | 301 | 12 | 1.0000 | 0.9338 | 0.0662 | 0.0100 | 5.95% | 0.0000 | 0.0198 | 0.0069 | -0.01298 |
| spread_lead_hold_two_score | 164 | 8 | 1.0000 | 0.9346 | 0.0654 | 0.0100 | 5.86% | 0.0000 | 0.0147 | 0.0065 | -0.00821 |
| spread_lead_hold_two_score_clockbleed | 22 | 3 | 1.0000 | 0.9259 | 0.0741 | 0.0100 | 6.85% | 0.0000 | 0.0201 | 0.0079 | -0.01223 |
| spread_blowout_cap_two_score | 50 | 8 | 1.0000 | 0.9284 | 0.0716 | 0.0100 | 6.56% | 0.0000 | 0.0224 | 0.0078 | -0.01459 |

**Veto comparison (unique view) and price-matched placebo (same market + 1c ask bin):**

| Cell / comparison | n | games | hit | ask | ROI | blowup | note |
|---|---:|---:|---:|---:|---:|---:|---|
| total_under_two_score vetoed | 6 | - | 1.0000 | 0.9100 | 8.70% | 0.0000 | blowup_diff=0.0000; ROI_diff=0.59% |
| total_under_two_score unvetoed | 24 | - | 1.0000 | 0.9150 | 8.11% | 0.0000 | same cell without prevent-defense veto |
| total_under_two_score placebo price-matched | 81 | 10 | 0.9012 | 0.9172 | -2.80% | 0.0988 | same market/1c ask-bin, outside cell |
| spread_lead_hold_two_score vetoed | 13 | - | 1.0000 | 0.9431 | 4.92% | 0.0000 | blowup_diff=0.0000; ROI_diff=-2.93% |
| spread_lead_hold_two_score unvetoed | 53 | - | 1.0000 | 0.9172 | 7.86% | 0.0000 | same cell without prevent-defense veto |
| spread_lead_hold_two_score placebo price-matched | 127 | 12 | 0.9921 | 0.9211 | 6.55% | 0.0079 | same market/1c ask-bin, outside cell |

Notes: all-hit cells have zero losses, so the veto cannot reduce blowup on this date. Weather lock-in in the live band is only roof-split (outdoor vs indoor/closed); in the unique view there are no indoor two-score total-under rows, and indoor spread lead-hold rows are n=12 from 2 games. See outcome-only table for the roof split across all Dec-2026 games.

## 4. Outcome-only lock-in rates (all Dec-2026 live NFL games, no live prices)

- **Q3/Q4 two-score lead (|margin|>=9) first state, game-level:** n=15 games across 4 ET dates. Leader won 86.67%; lead preserved (final margin >= original lead) 53.33%; mean remaining points 18.00; under final_total < current_total+7.5 13.33% and +10.5 26.67%.
- **Veto/clock/weather splits (game-level two-score first state):** veto n=1 hold=100.00%; no-veto n=14 hold=85.71%; leader-rush-last n=1 hold=100.00%; outdoor n=11 hold=81.82%; dome/closed n=4 hold=100.00%; Q4 two-score n=4 hold=75.00% preserved=25.00%.
- **Total lock-in from Q4 states (first Q4 state and first Q4 state with <=300 s left):**

| Window | n games | ET dates | mean remaining pts | under +3.5 | under +7.5 | under +10.5 | under +14.5 |
|---|---:|---:|---:|---:|---:|---:|---:|
| first_q4 | 21 | 6 | 13.86 | 4.76% | 23.81% | 42.86% | 61.90% |
| q4_last5 | 21 | 6 | 7.90 | 23.81% | 57.14% | 76.19% | 85.71% |

- **Q4 last-5-min splits:** two-score n=11 under+7.5=54.55%; no-two-score n=10 under+7.5=60.00%; leader-rush-last n=6 under+7.5=83.33%; veto n=2; outdoor n=16 under+7.5=56.25%; dome/closed n=5 under+7.5=60.00%.

## 5. Feature discovery (new strictly-prior candidate variables)

- **Mechanism surrogate target:** game total under the main consensus total line, F1 train 2023-24 -> test 2024-25, F2 train 2023-24+2024-25 -> test 2025-26, F3 frozen 2023-24..2025-26 fit -> test 2026-27 YTD; Nov 28-29 excluded. Test baseline is real-vig B1 alt-total consensus (median de-vig across books at the main total point, nbooks>=4). Training anchor uses `nfl_games.csv` closing total de-vig because 2023-24 real-vig closes are not in the historical parquet.
- **New variables:** {'f_pass_avg': 'team_pass_share_prior (PBP team pass rate, prior season)', 'f_pace_avg': 'team_pace_prior (PBP plays/game, prior season)', 'f_epa_diff': 'offense_epa_diff_prior (PBP EPA/play, prior season)', 'f_rest_diff': 'rest_days_diff (schedule/fatigue)', 'f_outdoor': 'outdoor_roof (weather, binary roof)', 'f_div': 'division_game (motivation)'}; plus combined 5-variable model. Anchored offset logistic (L2=20) with market logit offset; strict chronological folds; zero gid overlap in every fold; paired Brier/log-loss deltas with game- and date-cluster bootstrap CIs; BH/Holm across all tests.

| Fold | Feature | n_train | n_test | test dates | B1 Brier | model Brier | dBrier(B1-model) | dLogLoss(B1-model) | CI gid dBrier | CI date dBrier |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| F1 | f_pass_avg | 270 | 268 | 56 | 0.2505 | 0.2566 | -0.00613 | -0.01234 | [-0.01147,-0.00050] | [-0.01209,-0.00047] |
| F1 | f_pace_avg | 270 | 268 | 56 | 0.2505 | 0.2557 | -0.00529 | -0.01063 | [-0.01003,-0.00060] | [-0.01019,-0.00077] |
| F1 | f_epa_diff | 270 | 268 | 56 | 0.2505 | 0.2556 | -0.00513 | -0.01031 | [-0.01047,-0.00005] | [-0.01029,-0.00012] |
| F1 | f_rest_diff | 270 | 268 | 56 | 0.2505 | 0.2585 | -0.00806 | -0.01628 | [-0.01524,-0.00103] | [-0.01737,-0.00009] |
| F1 | f_outdoor | 270 | 268 | 56 | 0.2505 | 0.2555 | -0.00506 | -0.01016 | [-0.00970,-0.00005] | [-0.01009,-0.00027] |
| F1 | f_div | 270 | 268 | 56 | 0.2505 | 0.2550 | -0.00449 | -0.00903 | [-0.00958,+0.00080] | [-0.00970,+0.00094] |
| F2 | f_pass_avg | 535 | 268 | 55 | 0.2501 | 0.2500 | 0.00012 | 0.00023 | [-0.00032,+0.00053] | [-0.00024,+0.00049] |
| F2 | f_pace_avg | 535 | 268 | 55 | 0.2501 | 0.2500 | 0.00009 | 0.00018 | [-0.00020,+0.00038] | [-0.00013,+0.00036] |
| F2 | f_epa_diff | 535 | 268 | 55 | 0.2501 | 0.2510 | -0.00083 | -0.00165 | [-0.00185,+0.00025] | [-0.00202,+0.00042] |
| F2 | f_rest_diff | 535 | 268 | 55 | 0.2501 | 0.2489 | 0.00119 | 0.00238 | [+0.00002,+0.00239] | [+0.00000,+0.00235] |
| F2 | f_outdoor | 535 | 268 | 55 | 0.2501 | 0.2500 | 0.00018 | 0.00035 | [-0.00073,+0.00099] | [-0.00072,+0.00103] |
| F2 | f_div | 535 | 268 | 55 | 0.2501 | 0.2517 | -0.00158 | -0.00316 | [-0.00371,+0.00057] | [-0.00353,+0.00050] |
| F3 | f_pass_avg | 806 | 198 | 44 | 0.2510 | 0.2508 | 0.00016 | 0.00031 | [-0.00142,+0.00176] | [-0.00143,+0.00170] |
| F3 | f_pace_avg | 806 | 198 | 44 | 0.2510 | 0.2504 | 0.00053 | 0.00105 | [-0.00051,+0.00161] | [-0.00054,+0.00154] |
| F3 | f_epa_diff | 806 | 198 | 44 | 0.2510 | 0.2509 | 0.00007 | 0.00014 | [-0.00158,+0.00176] | [-0.00119,+0.00123] |
| F3 | f_rest_diff | 806 | 198 | 44 | 0.2510 | 0.2529 | -0.00199 | -0.00401 | [-0.00654,+0.00241] | [-0.00843,+0.00418] |
| F3 | f_outdoor | 806 | 198 | 44 | 0.2510 | 0.2507 | 0.00023 | 0.00047 | [-0.00158,+0.00211] | [-0.00126,+0.00177] |
| F3 | f_div | 806 | 198 | 44 | 0.2510 | 0.2504 | 0.00054 | 0.00108 | [-0.00059,+0.00164] | [-0.00042,+0.00146] |

| Fold | ALL_5 combined | n_test | B1 Brier | model Brier | dBrier | dLogLoss |
|---|---|---:|---:|---:|---:|---:|
| F1 | ALL_5 | 268 | 0.2505 | 0.2619 | -0.01141 | -0.02320 |
| F2 | ALL_5 | 268 | 0.2501 | 0.2510 | -0.00083 | -0.00166 |
| F3 | ALL_5 | 198 | 0.2510 | 0.2541 | -0.00315 | -0.00638 |

No feature model beats B1 out of sample on both Brier and log-loss with both clustered CI lower bounds >0 and BH q<=0.05. This surrogate cannot establish a live cushion-leg edge; it only shows that the new pregame scheme/fatigue/weather/motivation variables do not add OOS scoring-suppression edge beyond the real-vig closing total.

## 6. Baselines, multiplicity and gates

- **Baselines:** F1/F2 real-vig B1_market_close exists for the surrogate game-total panel (Brier B1 F1=0.2505, F2=0.2501, F3=0.2510; n_test=268/268/198); live cushion F1/F2 are INCONCLUSIVE (no historical live state/prices). F3 live baseline Kalshi mid is computed on every cell; the frozen state model has worse Brier than mid and no positive dual-baseline CI.
- **Multiplicity:** formal tests ledger=75 (valid p=69, BH q<=0.05=15, Holm p<=0.05=0); families={'feature_discovery_surrogate': 42, 'live_score_vs_kalshi_mid': 18, 'live_cell_roi': 15}. BH-significant tests: 15. No BH-passing cell satisfies the >=50-bet + 15-ET-date + both-cluster-lower>0 + dual-baseline gates.
- **Pass/fail gate:** EDGE=False, DEPLOYABLE_FIX=False, verdict=**INCONCLUSIVE**. F3 live coverage gate (15+ ET dates)=False; historical live folds available=False; 50-bet gate on primary two-score cells=False; dual baseline score/ROI pass cells=[]; veto blowup pass tests=[]. Per the pass/fail gate, missing live coverage forces INCONCLUSIVE rather than a NO EDGE claim on the live F1/F2/F3 cushion legs.

## 7. Artifacts, verification and hygiene

- **Artifacts:** `research/freebuff_runs/fbq813_ee_t3_nfl_live_q3_q4_cushion_clock_bleed.py`, `research/freebuff_runs/fbq813_ee_t3_nfl_live_q3_q4_cushion_clock_bleed.md`, `research/freebuff_runs/fbq813_ee_t3_nfl_live_q3_q4_cushion_clock_bleed.json`; append-only summary in `research/freebuff_runs/MASTER_FINDINGS.md`.
- **Frozen evaluator:** ran=True rc=0 on the 311 unique Dec-13 candidate legs (p_market=real ask, p_model=frozen state-normal, outcome=hit, date=ET date, gid=event_id, fold=F3_live_dec13); metrics={"n": 311, "brier": 0.048202207306402185, "brier_model": 0.048202207306402185, "brier_market": 0.030638906752411578, "brier_skill_vs_market": -0.573235223303397, "log_loss": 0.2179381491654969, "log_loss_market": 0.14455668370325084, "roi_pre_fee": 0.05739888670924908, "roi_post_fee": 0.04613028079076336, "roi_one_contract_post_fee": 0.04483808469415998, "hit_rate": 0.9710610932475884, "pnl_post_fee_usd": 14.501053766576462, "p_value_roi_post_fee_le0": 0.001996007984031936}; blind_recompute=REPRO_OK_NO_EDGE rc=0.
- **Disk hygiene:** the raw OOS prediction CSV dump and `fbq813_work/` temp files were deleted after frozen_evaluator/blind_recompute because the verdict is not EDGE or DEPLOYABLE FIX; no shared input parquet/CSV/JSON was touched. No existing git-tracked report was overwritten. `nfl_games.csv`, live capture files and all recorder/live processes were untouched.
- **Read-only compliance:** SQLite not opened; no DB writes; no recursive grep/find over `data/` or *.db; no bets/orders/APIs/RFQs; no secrets read/printed; no git commit/push.

