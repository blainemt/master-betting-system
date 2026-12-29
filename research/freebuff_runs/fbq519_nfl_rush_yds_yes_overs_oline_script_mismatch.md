# FBQ-519: NFL Rushing Yards YES Overs: O-Line Run-Block / Stuff-Rate Mismatch x Heavy-Favorite Positive Game Script

Research only. Zero live wiring. Read-only derived parquet/raw PBP files only; no SQLite opened, no bets/orders/API calls, no git commit/push.

Generated: 2026-12-25T08:44:25.048946+00:00

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)
- F1 & F2 OOS calibration beat B1_market_close with clustered CI + BH q<=0.05 for 0 formal cells: False.
- Dec-2026 real Kalshi NFL prop F3 coverage gate: False (settled KXNFL prop legs=0, settled ET dates=0); F3 real-ask ROI pass=False.

## 1. Coverage and guardrails
- `quote_time_log`: 2,951,200 rows / 65,198 unique legs across 23 ET `slate_date` dates (2026-12-03..2026-12-25); by sport={'NBA': 1325132, 'NCAAB': 1201110, 'NHL': 308424, 'NFL': 116534}; NRL/NFL prop rows=0 (NFL total rows=116534, series={'KXNCAAMBTOTAL': 606782, 'KXNCAAMBSPREAD': 490432, 'KXNBA3PT': 252406, 'KXNBAREB': 243486, 'KXNBAPTS': 223096, 'KXNBASPREAD': 211530, 'KXNBAAST': 190926, 'KXNBATOTAL': 185948, 'KXNHLPTS': 161574, 'KXNCAAMBGAME': 103896, 'KXNHLTOTAL': 88110, 'KXNFLSPREAD': 64118, 'KXNFLTOTAL': 47424, 'KXNHLSPREAD': 39160, 'KXNHLGAME': 19580, 'KXNBAGAME': 17740, 'KXNFLGAME': 4992}); Nov 28-29 ET rows=0.
- `results.jsonl`: 30,799 rows / 30,799 tickers (yes=11902, no=18532); KXNFL rows=0.
- Dec-2026 week-16 Kalshi NFL rush prop snapshot in clean parquet: rows=726, events=16, ET dates=5 ['2026-12-24', '2026-12-25', '2026-12-26', '2026-12-27', '2026-12-28']; valid ask & spread<=0.05 rows=490; main 35-65c rows=153, alt 75-89c rows=54; settled outcomes in results.jsonl=0, clean actual notna=0.
- Historical book panel (2023-2025, real-vig consensus closing lines): raw rows=10105, base valid=10105, tight spread<=0.05 & Nov 28-29 excluded=9899 rows / 3201 player-games; dropped spread>0.05=149, Nov 28-29=58; by season={'2023': 2912, '2024': 3203, '2025': 3784}.
- Bands: main 35-65c rows=9357 (by season {'2023': 2642, '2024': 2945, '2025': 3770}); alt-floor 75-89c rows=0 (by season {'2023': 0, '2024': 0, '2025': 0}; market_p-band rows=0). Historical alt-floor band has 0 rows after the spread<=0.05 real-ask filter; Dec-2026 real-ask alt rows exist but are ungraded.
- Primary modeled panel: valid rows=9899, main-band rows=9357 / 3166 player-games; mean ask=0.5309, mean B1_market_close=0.4983; new PBP prior merge coverage={'off_stuff1_rate_prior': 0.9754194720530085, 'off_ypc_prior': 0.9754194720530085, 'def_stuff1_rate_prior': 0.9754194720530085, 'def_ypc_allowed_prior': 0.9754194720530085, 'def_light_box_rate_prior': 0.9754194720530085, 'def_two_high_rate_prior': 0.9754194720530085, 'off_4q_lead7_rush_share_prior': 0.8660895586192155, 'def_workload_prior4': 0.9754194720530085}.
- CoS-064 Guardrail 1: zero `translated_main_fair` / zero-vig synthetic rows used; only real-vig book consensus closing lines and ungraded real Kalshi asks (coverage audit only); exact ceil taker fee applied to executable asks; spread<=0.05; DNP/invalid excluded.
- CoS-064 Guardrail 2: ET `slate_date` used for Dec-2026 quote snapshots (start_utc -> America/New_York; clean date matches); Nov 28-29 excluded; full quote_time_log + results.jsonl coverage audited above (NFL props absent/ungraded).
- CoS-064 Guardrail 3: `maker_fill_simulator.py` run against `fbq404_work/shadow_sim.parquet`; no NFL rows -> no maker-ROI claim is made.

## 2. Features and walk-forward splits
- Strictly causal new PBP team priors (raw play_by_play CSV.GZ 2023-2025 + pbp_participation parquet 2023-2025, prior games only via pooled last-8-game shift(1) ratios): stuffed rate (<=0/<=1 yd), YPC, rush EPA, success, explosive, clean-run rate, early-down/light-box/heavy-box YPC; opponent stuff forced, YPC/EPA/success/explosive allowed, light-box rate (defenders_in_box<=6), two-high shell rate (COVER_2/4/6/2_MAN), two-high pass EPA allowed, 4-game defensive workload; prior 4Q lead-7 rush share/carries; heavy-favorite spread<=-4.5; stuff/YP C mismatch, light-box x 2-high, heavy-fav x stuff/script interactions; creative t2735u interactions.
- Feature sets: BASE (53), OLINE (+15), SCRIPT (+13), T2735U (+10); model variants RAW (Ridge expected yards -> empirical ratio residual survival -> Platt) and ANCHOR (plus logistic blend on logit(B1_market_close) & logit(p_raw) fit on train).
- F1: train [2023] (n=2912) -> test 2024 (n=3203, main-band n=2945); train_max=2024-01-07 < test_min=2024-09-05; gid overlap=0.
- F2: train [2023, 2024] (n=6115) -> test 2025 (n=3784, main-band n=3770); train_max=2025-01-05 < test_min=2025-09-04; gid overlap=0.
- F3 (multi-season chronological expanding WF (4 date blocks)): F3_B1: train=2912 test_main=1524 gid_overlap=0; F3_B2: train=4610 test_main=1421 gid_overlap=0; F3_B3: train=6115 test_main=1928 gid_overlap=0; F3_B4: train=8050 test_main=1842 gid_overlap=0

## 3. Walk-forward calibration and taker ROI vs B1_market_close (main 35-65c band)
| fold | feature_set | model | n | dBrier [gid CI] | q_BH | dLogLoss [gid CI] | q_BH | ROI sel n | ROI post-fee [gid CI] | q_BH |
|---|---|---|---:|---|---:|---|---:|---:|---|---:|
| F1 | BASE | RAW | 2945 | 0.0046 [-0.0002, 0.0094] | 1.000 | 0.0100 [-0.0003, 0.0210] | 1.000 | 189 | -18.99% [-35.64%, -2.13%] | 1.000 |
| F1 | BASE | ANCHOR | 2945 | 0.0012 [-0.0017, 0.0041] | 1.000 | 0.0026 [-0.0033, 0.0089] | 1.000 | 64 | -17.76% [-46.64%, +10.08%] | 1.000 |
| F1 | OLINE | RAW | 2945 | 0.0042 [-0.0003, 0.0086] | 1.000 | 0.0087 [-0.0005, 0.0184] | 1.000 | 183 | -23.36% [-39.51%, -6.88%] | 1.000 |
| F1 | OLINE | ANCHOR | 2945 | 0.0011 [-0.0016, 0.0037] | 1.000 | 0.0022 [-0.0032, 0.0078] | 1.000 | 57 | -20.52% [-51.88%, +8.52%] | 1.000 |
| F1 | SCRIPT | RAW | 2945 | 0.0043 [-0.0004, 0.0087] | 1.000 | 0.0088 [-0.0006, 0.0188] | 1.000 | 198 | -20.72% [-36.48%, -4.48%] | 1.000 |
| F1 | SCRIPT | ANCHOR | 2945 | 0.0012 [-0.0017, 0.0039] | 1.000 | 0.0024 [-0.0033, 0.0084] | 1.000 | 78 | -8.57% [-32.60%, +16.20%] | 1.000 |
| F1 | T2735U | RAW | 2945 | 0.0044 [-0.0002, 0.0088] | 1.000 | 0.0091 [-0.0002, 0.0190] | 1.000 | 198 | -21.65% [-37.55%, -5.25%] | 1.000 |
| F1 | T2735U | ANCHOR | 2945 | 0.0013 [-0.0016, 0.0039] | 1.000 | 0.0026 [-0.0030, 0.0085] | 1.000 | 78 | -8.57% [-32.60%, +16.20%] | 1.000 |
| F2 | BASE | RAW | 3770 | 0.0008 [-0.0022, 0.0040] | 1.000 | 0.0017 [-0.0051, 0.0079] | 1.000 | 72 | -22.90% [-45.69%, +0.20%] | 1.000 |
| F2 | BASE | ANCHOR | 3770 | -0.0004 [-0.0018, 0.0010] | 1.000 | -0.0009 [-0.0039, 0.0020] | 1.000 | 0 | n/a [n/a, n/a] | 1.000 |
| F2 | OLINE | RAW | 3770 | 0.0008 [-0.0022, 0.0037] | 1.000 | 0.0016 [-0.0048, 0.0074] | 1.000 | 75 | -22.98% [-46.46%, -0.70%] | 1.000 |
| F2 | OLINE | ANCHOR | 3770 | -0.0004 [-0.0018, 0.0010] | 1.000 | -0.0008 [-0.0038, 0.0019] | 1.000 | 0 | n/a [n/a, n/a] | 1.000 |
| F2 | SCRIPT | RAW | 3770 | 0.0008 [-0.0022, 0.0038] | 1.000 | 0.0017 [-0.0047, 0.0074] | 1.000 | 80 | -17.90% [-38.29%, +3.81%] | 1.000 |
| F2 | SCRIPT | ANCHOR | 3770 | -0.0004 [-0.0018, 0.0010] | 1.000 | -0.0008 [-0.0038, 0.0019] | 1.000 | 0 | n/a [n/a, n/a] | 1.000 |
| F2 | T2735U | RAW | 3770 | 0.0010 [-0.0021, 0.0041] | 1.000 | 0.0021 [-0.0043, 0.0080] | 1.000 | 81 | -21.58% [-41.14%, +0.22%] | 1.000 |
| F2 | T2735U | ANCHOR | 3770 | -0.0003 [-0.0018, 0.0012] | 1.000 | -0.0006 [-0.0038, 0.0023] | 1.000 | 0 | n/a [n/a, n/a] | 1.000 |
| F3 | BASE | RAW | 6715 | 0.0024 [-0.0002, 0.0050] | 1.000 | 0.0052 [-0.0004, 0.0105] | 1.000 | 218 | -19.39% [-33.89%, -5.02%] | 1.000 |
| F3 | BASE | ANCHOR | 6715 | 0.0007 [-0.0008, 0.0021] | 1.000 | 0.0014 [-0.0015, 0.0042] | 1.000 | 33 | -46.28% [-76.27%, -15.21%] | 1.000 |
| F3 | OLINE | RAW | 6715 | 0.0021 [-0.0003, 0.0046] | 1.000 | 0.0044 [-0.0006, 0.0094] | 1.000 | 218 | -22.65% [-36.69%, -8.43%] | 1.000 |
| F3 | OLINE | ANCHOR | 6715 | 0.0006 [-0.0008, 0.0019] | 1.000 | 0.0012 [-0.0015, 0.0037] | 1.000 | 31 | -48.92% [-79.64%, -16.84%] | 1.000 |
| F3 | SCRIPT | RAW | 6715 | 0.0022 [-0.0003, 0.0047] | 1.000 | 0.0045 [-0.0005, 0.0095] | 1.000 | 238 | -18.74% [-32.77%, -4.43%] | 1.000 |
| F3 | SCRIPT | ANCHOR | 6715 | 0.0006 [-0.0008, 0.0020] | 1.000 | 0.0012 [-0.0015, 0.0039] | 1.000 | 39 | -34.89% [-63.13%, -6.42%] | 1.000 |
| F3 | T2735U | RAW | 6715 | 0.0022 [-0.0003, 0.0048] | 1.000 | 0.0046 [-0.0005, 0.0098] | 1.000 | 239 | -20.79% [-35.18%, -6.47%] | 1.000 |
| F3 | T2735U | ANCHOR | 6715 | 0.0006 [-0.0008, 0.0020] | 1.000 | 0.0012 [-0.0016, 0.0039] | 1.000 | 39 | -34.89% [-63.13%, -6.42%] | 1.000 |

## 4. Creative t2735u univariate WF candidate scan (anchored logit with market + candidate; main band)
| candidate | fold | n | dBrier [gid CI] | q_BH | dLogLoss [gid CI] | q_BH |
|---|---|---:|---|---:|---|---:|
| off_stuff1_rate_prior | F1 | 2945 | -0.0000 [-0.0018, 0.0018] | 1.000 | -0.0001 [-0.0037, 0.0037] | 1.000 |
| off_stuff1_rate_prior | F2 | 3770 | -0.0001 [-0.0013, 0.0012] | 1.000 | -0.0001 [-0.0027, 0.0025] | 1.000 |
| off_ypc_prior | F1 | 2945 | -0.0001 [-0.0020, 0.0018] | 1.000 | -0.0002 [-0.0040, 0.0038] | 1.000 |
| off_ypc_prior | F2 | 3770 | -0.0002 [-0.0014, 0.0011] | 1.000 | -0.0003 [-0.0029, 0.0023] | 1.000 |
| def_stuff1_rate_prior | F1 | 2945 | 0.0000 [-0.0017, 0.0019] | 1.000 | 0.0001 [-0.0036, 0.0040] | 1.000 |
| def_stuff1_rate_prior | F2 | 3770 | -0.0002 [-0.0014, 0.0009] | 1.000 | -0.0004 [-0.0026, 0.0018] | 1.000 |
| def_ypc_allowed_prior | F1 | 2945 | -0.0006 [-0.0022, 0.0009] | 1.000 | -0.0013 [-0.0043, 0.0019] | 1.000 |
| def_ypc_allowed_prior | F2 | 3770 | 0.0006 [-0.0008, 0.0019] | 1.000 | 0.0011 [-0.0017, 0.0039] | 1.000 |
| stuff_edge | F1 | 2945 | -0.0002 [-0.0019, 0.0016] | 1.000 | -0.0003 [-0.0038, 0.0033] | 1.000 |
| stuff_edge | F2 | 3770 | -0.0004 [-0.0015, 0.0008] | 1.000 | -0.0008 [-0.0031, 0.0016] | 1.000 |
| ypc_edge | F1 | 2945 | -0.0004 [-0.0018, 0.0010] | 1.000 | -0.0008 [-0.0038, 0.0022] | 1.000 |
| ypc_edge | F2 | 3770 | 0.0001 [-0.0010, 0.0013] | 1.000 | 0.0002 [-0.0022, 0.0025] | 1.000 |
| def_light_box_rate_prior | F1 | 2945 | 0.0001 [-0.0017, 0.0020] | 1.000 | 0.0003 [-0.0034, 0.0043] | 1.000 |
| def_light_box_rate_prior | F2 | 3770 | -0.0002 [-0.0013, 0.0009] | 1.000 | -0.0004 [-0.0026, 0.0018] | 1.000 |
| def_two_high_rate_prior | F1 | 2945 | -0.0001 [-0.0019, 0.0019] | 1.000 | -0.0001 [-0.0040, 0.0038] | 1.000 |
| def_two_high_rate_prior | F2 | 3770 | -0.0003 [-0.0014, 0.0008] | 1.000 | -0.0006 [-0.0029, 0.0016] | 1.000 |
| off_4q_lead7_rush_share_prior | F1 | 2945 | 0.0004 [-0.0018, 0.0027] | 1.000 | 0.0009 [-0.0035, 0.0054] | 1.000 |
| off_4q_lead7_rush_share_prior | F2 | 3770 | -0.0000 [-0.0013, 0.0013] | 1.000 | -0.0000 [-0.0027, 0.0025] | 1.000 |
| def_workload_prior4 | F1 | 2945 | 0.0001 [-0.0019, 0.0022] | 1.000 | 0.0002 [-0.0038, 0.0045] | 1.000 |
| def_workload_prior4 | F2 | 3770 | -0.0002 [-0.0014, 0.0010] | 1.000 | -0.0004 [-0.0029, 0.0020] | 1.000 |
| off_early_ypc_prior | F1 | 2945 | 0.0001 [-0.0019, 0.0020] | 1.000 | 0.0002 [-0.0037, 0.0044] | 1.000 |
| off_early_ypc_prior | F2 | 3770 | -0.0002 [-0.0015, 0.0012] | 1.000 | -0.0003 [-0.0029, 0.0023] | 1.000 |
| t2735_stuff_x_lightbox | F1 | 2945 | -0.0002 [-0.0019, 0.0016] | 1.000 | -0.0004 [-0.0038, 0.0032] | 1.000 |
| t2735_stuff_x_lightbox | F2 | 3770 | -0.0000 [-0.0011, 0.0011] | 1.000 | -0.0001 [-0.0024, 0.0021] | 1.000 |
| t2735_rb_share_x_oline | F1 | 2945 | -0.0002 [-0.0019, 0.0016] | 1.000 | -0.0004 [-0.0039, 0.0032] | 1.000 |
| t2735_rb_share_x_oline | F2 | 3770 | -0.0001 [-0.0014, 0.0012] | 1.000 | -0.0002 [-0.0029, 0.0024] | 1.000 |
| t2735_rb_carry_lead7_x_stuff | F1 | 2945 | -0.0005 [-0.0023, 0.0013] | 1.000 | -0.0010 [-0.0048, 0.0028] | 1.000 |
| t2735_rb_carry_lead7_x_stuff | F2 | 3770 | 0.0005 [-0.0011, 0.0021] | 1.000 | 0.0011 [-0.0022, 0.0044] | 1.000 |
| t2735_early_ypc_x_fav | F1 | 2945 | 0.0010 [-0.0008, 0.0028] | 1.000 | 0.0020 [-0.0016, 0.0057] | 1.000 |
| t2735_early_ypc_x_fav | F2 | 3770 | -0.0001 [-0.0014, 0.0012] | 1.000 | -0.0002 [-0.0028, 0.0025] | 1.000 |

## 5. Multiplicity, frozen evaluator, blind recompute and maker diagnostic
- Formal tests=132; BH q<=0.05=0; Holm q<=0.05=0; B=2000 game/ET-date clustered bootstrap.
- Frozen evaluator (primary F2 T2735U|ANCHOR, p_market=executable real ask): metrics={'n': 3770, 'hit_rate': 0.48673740053050396, 'brier': 0.24938384125215055, 'brier_model': 0.24938384125215055, 'brier_market': 0.25178252944457935, 'brier_skill_vs_market': 0.009526825382683235, 'log_loss': 0.6919292776589627, 'log_loss_market': 0.6967217635411567, 'ece_10bin': 0.004695086556880911, 'roi_pre_fee': -0.0893075040919093, 'roi_post_fee': -0.12387158350447677, 'roi_one_contract_post_fee': -0.12229100683211601, 'p_value_roi_post_fee_le0': 1.0}; blind_recompute=PROMOTE_OK, split={'status': 'CLEAN', 'checks': ['dates parseable (2025-09-04 .. 2026-01-04)', 'train rows precede predictions: train_max 2025-01-05 00:00:00+00:00 < test_min 2025-09-04 00:00:00+00:00']}, blocks=[].
- Shadow maker diagnostic: ok=True, shadow rows=9989, sports={'NBA': 5536, 'NCAAB': 3889, 'NHL': 564}, dates=10, NFL rows=0 -> maker_pass=False; no maker-ROI claim.

## 6. Verdict, why it missed, next hypothesis
- Gate: hist_score_pass=False; F3 Dec-2026 real-ask settled leg gate=False; F3 real-ask ROI pass=False -> NO EDGE.
- Why it missed: the clean leak-free multi-season market close already prices most rush-yard signal; strictly prior team stuff/light-box/2-high/game-script features do not clear the clustered Brier/log-loss and multiplicity hurdle, and Dec-2026 NFL prop real asks are ungraded (0 settled KXNFL rows), so the F3 real-ask ROI gate cannot be met. Historical 75-89c alt-floor quotes fail the spread<=0.05 real-ask filter (0 rows), leaving only 35-65c main-band tests.
- Next hypothesis: re-run the same causal O-line stuff/light-box/script features after Dec-2026 week-16 Kalshi NFL prop markets settle and add multi-date Dec-2026/Jan-2027 real-ask settlements plus an NFL shadow fill-conditional maker panel; test whether clean 2-high/light-box participation features survive against the live Kalshi ask rather than the book close.

## 7. Artifacts and compliance
- Script: `research/freebuff_runs/fbq519_nfl_rush_yds_yes_overs_oline_script_mismatch.py`
- Metrics JSON: `research/freebuff_runs/fbq519_nfl_rush_yds_yes_overs_oline_script_mismatch.json`
- Report: `research/freebuff_runs/fbq519_nfl_rush_yds_yes_overs_oline_script_mismatch.md`
- Temp prediction/claims dumps were created only for frozen_evaluator + blind_recompute and deleted after verification; no raw prediction dump remains (verdict is not EDGE).
- Read-only inputs only; zero SQLite databases opened (derived parquet + raw PBP only); no live wiring, no bets, no API calls, no secrets, no git commit/push.
