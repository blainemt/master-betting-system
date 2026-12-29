# FBQ-638 — NHL Special-Teams Net-xG Differential × Opposing Goalie High-Danger Rebound-Control Rate -> KXNHLTOTAL & Team-Total Alt Rungs

**Study:** FBQ-638  |  **Generated:** 2026-12-25T23:22:22-05:00  |  **Seed:** 6382026  |  **Bootstrap B:** 2000

## Verdict: **NO EDGE**

- EDGE = False  |  DEPLOYABLE_FIX = False
- F3 coverage gate (15+ ET dates / 23k+ legs) = True
- Historical Kalshi mid available = False  | strict dual-baseline pass = False
- Formal tests = 1132 | q_BH(gid)<=0.05 = 0 | q_BH(date)<=0.05 = 0 | Holm(gid)<=0.05 = 0
- Strict dual-baseline gate (Blindspots Pass 178) requires beating BOTH B1_market_close AND Kalshi mid OOS on F1 & F2 plus real-ask F3 ROI. Historical F1/F2 panels have real-vig B1 close but NO Kalshi bid/ask mid, so hist_dual_baseline_pass=False and EDGE/DEPLOYABLE_FIX cannot pass regardless of B1 deltas. Maker claims impossible: shadow_sim has zero KXNHLTOTAL/KXNHLSPREAD rows.

## 1. Hypothesis & Features

Causal special-teams and goalie rebound-control features:

- **PP xGF/60 (prior season):** Moneypuck 5on4 team OnIce_F_xGoals per 60 (player-level ratio; EB-shrunk toward season mean).
- **PK xGA/60 (prior season):** Moneypuck 4on5 team OnIce_A_xGoals per 60.
- **Expected penalties:** causal rolling (window=10, strictly prior team games) penalties taken and drawn per game -> expected PP opportunities for each side.
- **Goalie high-danger rebound-allowance:** prior-season Moneypuck goalie rebounds/unblocked shot, high-danger shot share, hd_reb_allow = reb_rate*hd_share, (xRebounds-rebounds)/shots rebound control, HD xG/60; EB-shrunk.
- **In-season causal update (all folds):** rolling PP GF / PK GA per game, penalties taken/drawn, shots, save%, goalie SV%/GSAA/backup flags.

### t2735u creative candidate variables tested
- f_st_total_xg = expected PP opportunities x matchup PP/PK xG/60
- f_st_net_home = (PP xGF60_h + PK xGA60_a) - (PP xGF60_a + PK xGA60_h)
- f_pp_opps_total = expected total PP opportunities from rolling penalties drawn/taken
- f_pp_opps_team = team net PP opportunities matchup edge
- f_disc_team = team net discipline (drawn - taken) edge
- f_g_reb_rate_avg / f_g_hd_reb_allow_avg = goalie rebound-control exposure
- f_g_reb_ctrl_avg = (xRebounds - rebounds)/shots rebound control
- f_cr_st_xg_x_reb = expected ST xG x goalie HD rebound-allowance
- f_cr_pens_x_reb = expected penalties x goalie HD rebound-allowance
- f_cr_pp_x_opp_reb = team PP attack x opposing goalie HD rebound-allowance
- f_cr_st_net_x_reb_adv = ST net edge x goalie rebound-control edge
- f_cr_pace_x_st_xg = game pace x expected ST xG
- f_cr_rest_x_pens / f_cr_b2b_x_pens = schedule fatigue x expected penalties
- f_cr_goalie_reb_x_close = goalie rebound exposure x close-game rate
- f_cr_pp_mismatch = |PP xGF60_h - PK xGA60_a| + |PP xGF60_a - PK xGA60_h|
- f_cr_drawn_taken_ratio = total penalties drawn / taken ratio

## 2. Data Coverage & Guardrails

- Historical games = 3,932 across seasons ['2023-24', '2024-25', '2025-26']
- F3 tickers = 1,507 | band side legs = 1,122 | games = 118 | ET dates = 16 (2026-12-03..2026-12-22)
- translated_main_fair rows used = 0 (banned)
- Nov 28-29 excluded = True
- F3 coverage gate = True
- F1/F2 baseline: real-vig B1_market_close from games_analysis.pkl (close_tot/close_p_over/close_p_ml). Historical Kalshi mid does NOT exist locally -> strict dual-baseline flagged unverifiable on F1/F2.
- F3 baseline: Kalshi de-vig mid (average YES mid and 1-NO mid); execution asks with spread<=0.05 and exact ceil taker fee.
- Global F3 audit: {"quote_time_log": {"n_files": 517, "rows": 3005612, "unique_legs": 66294, "unique_games": 1094, "et_dates": 24, "date_min": "2026-12-03 00:00:00", "date_max": "2026-12-26 00:00:00"}, "results_jsonl": {"n_rows": 30802, "unique_settled_dates": 23, "date_min": "2026-12-02", "date_max": "2026-12-25"}, "by_sport": [{"sport": "NBA", "legs": 32302, "et_dates": 20}, {"sport": "NCAAB", "legs": 24655, "et_dates": 20}, {"sport": "NHL", "legs": 7516, "et_dates": 20}, {"sport": "NFL", "legs": 1821, "et_dates": 12}], "full_f3_coverage_gate": true}
- Feature coverage: {"rows": 1507, "goalie_merge_ok": 1.0, "gsax_prior_nonzero": 0.991374, "confirmed_pretip_team_rows": 44, "confirmed_pretip_games": 29, "confirmed_pretip_dates": ["2026-12-09", "2026-12-17", "2026-12-18", "2026-12-21", "2026-12-22"], "confirmed_name_match_rate": 1.0, "conf_ticker_share": 0.147313, "backup_any_share": 0.642336, "date_mismatch": 0, "game_map_missing": 0}
- Settlement validation: {"total": {"n": 1735, "agree": 1735, "rate": 1.0}, "spread": {"n": 1536, "agree": 1536, "rate": 1.0}, "panel_total": {"n": 498, "agree": 498, "rate": 1.0}, "panel_spread": {"n": 320, "agree": 320, "rate": 1.0}}

## 3. Historical F1/F2 OOS Results (vs B1_market_close)

| Fold | Band/Market | Model | Arm | n | Brier B1 | Brier Model | dBrier | dLogLoss | q_BH gid |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| F1 | 35_70__spread | v638_pmf | ALL | 2746 | 0.23495 | 0.30876 | -0.07381 | -0.39042 | 1.0 |
| F1 | 35_70__spread | v638_pmf | YES | 1092 | 0.23786 | 0.31713 | -0.07927 | -0.41927 | 1.0 |
| F1 | 35_70__spread | v638_pmf | NO | 1654 | 0.23303 | 0.30324 | -0.07021 | -0.37137 | 1.0 |
| F1 | 35_70__spread | v638_pmf | ST_NET_HIGH | 1454 | 0.23756 | 0.34931 | -0.11174 | -0.65763 | 1.0 |
| F1 | 35_70__spread | v638_pmf | PEN_HIGH | 877 | 0.23400 | 0.32934 | -0.09534 | -0.53963 | 1.0 |
| F1 | 35_70__spread | v638_pmf | REB_HIGH | 106 | 0.22654 | 0.29767 | -0.07114 | -0.33926 | 1.0 |
| F1 | 35_70__spread | v638_pmf | EDGE_POS | 1409 | 0.23303 | 0.30858 | -0.07555 | -0.41952 | 1.0 |
| F1 | 35_70__spread | v638_st | ALL | 2746 | 0.23495 | 0.24313 | -0.00818 | -0.02155 | 1.0 |
| F1 | 35_70__spread | v638_st | YES | 1092 | 0.23786 | 0.24725 | -0.00939 | -0.02400 | 1.0 |
| F1 | 35_70__spread | v638_st | NO | 1654 | 0.23303 | 0.24041 | -0.00739 | -0.01992 | 1.0 |
| F1 | 35_70__spread | v638_st | ST_NET_HIGH | 1454 | 0.23756 | 0.25011 | -0.01255 | -0.03438 | 1.0 |
| F1 | 35_70__spread | v638_st | PEN_HIGH | 877 | 0.23400 | 0.24985 | -0.01585 | -0.04109 | 1.0 |
| F1 | 35_70__spread | v638_st | REB_HIGH | 106 | 0.22654 | 0.22875 | -0.00221 | -0.00716 | 1.0 |
| F1 | 35_70__spread | v638_st | EDGE_POS | 1237 | 0.23394 | 0.24463 | -0.01069 | -0.02836 | 1.0 |
| F1 | 35_70__spread | v638_st_goalie | ALL | 2746 | 0.23495 | 0.24129 | -0.00634 | -0.01683 | 1.0 |
| F1 | 35_70__spread | v638_st_goalie | YES | 1092 | 0.23786 | 0.24560 | -0.00773 | -0.01978 | 1.0 |
| F1 | 35_70__spread | v638_st_goalie | NO | 1654 | 0.23303 | 0.23845 | -0.00543 | -0.01488 | 1.0 |
| F1 | 35_70__spread | v638_st_goalie | ST_NET_HIGH | 1454 | 0.23756 | 0.24704 | -0.00948 | -0.02613 | 1.0 |
| F1 | 35_70__spread | v638_st_goalie | PEN_HIGH | 877 | 0.23400 | 0.24811 | -0.01411 | -0.03647 | 1.0 |
| F1 | 35_70__spread | v638_st_goalie | REB_HIGH | 106 | 0.22654 | 0.22479 | +0.00175 | +0.00416 | 1.0 |
| F1 | 35_70__spread | v638_st_goalie | EDGE_POS | 1209 | 0.23379 | 0.24255 | -0.00877 | -0.02320 | 1.0 |
| F1 | 35_70__spread | v638_creative | ALL | 2746 | 0.23495 | 0.27434 | -0.03939 | -0.11987 | 1.0 |
| F1 | 35_70__spread | v638_creative | YES | 1092 | 0.23786 | 0.27952 | -0.04166 | -0.12744 | 1.0 |
| F1 | 35_70__spread | v638_creative | NO | 1654 | 0.23303 | 0.27092 | -0.03789 | -0.11488 | 1.0 |
| F1 | 35_70__spread | v638_creative | ST_NET_HIGH | 1454 | 0.23756 | 0.28541 | -0.04784 | -0.16874 | 1.0 |
| F1 | 35_70__spread | v638_creative | PEN_HIGH | 877 | 0.23400 | 0.28957 | -0.05556 | -0.17778 | 1.0 |
| F1 | 35_70__spread | v638_creative | REB_HIGH | 106 | 0.22654 | 0.25864 | -0.03211 | -0.09321 | 1.0 |
| F1 | 35_70__spread | v638_creative | EDGE_POS | 1305 | 0.23469 | 0.27534 | -0.04065 | -0.13026 | 1.0 |
| F1 | 35_70__total | v638_pmf | ALL | 5254 | 0.24649 | 0.32377 | -0.07728 | -0.23849 | 1.0 |
| F1 | 35_70__total | v638_pmf | YES | 2624 | 0.24619 | 0.32375 | -0.07756 | -0.23917 | 1.0 |
| F1 | 35_70__total | v638_pmf | NO | 2630 | 0.24679 | 0.32378 | -0.07699 | -0.23781 | 1.0 |
| F1 | 35_70__total | v638_pmf | ST_NET_HIGH | 2642 | 0.24676 | 0.32534 | -0.07858 | -0.22917 | 1.0 |
| F1 | 35_70__total | v638_pmf | PEN_HIGH | 1669 | 0.24643 | 0.33907 | -0.09264 | -0.29545 | 1.0 |
| F1 | 35_70__total | v638_pmf | REB_HIGH | 232 | 0.24747 | 0.31724 | -0.06977 | -0.20863 | 1.0 |
| F1 | 35_70__total | v638_pmf | EDGE_POS | 2515 | 0.24611 | 0.32699 | -0.08088 | -0.24939 | 1.0 |
| F1 | 35_70__total | v638_st | ALL | 5254 | 0.24649 | 0.26407 | -0.01758 | -0.03937 | 1.0 |
| F1 | 35_70__total | v638_st | YES | 2624 | 0.24619 | 0.26393 | -0.01774 | -0.03970 | 1.0 |
| F1 | 35_70__total | v638_st | NO | 2630 | 0.24679 | 0.26420 | -0.01741 | -0.03904 | 1.0 |
| F1 | 35_70__total | v638_st | ST_NET_HIGH | 2642 | 0.24676 | 0.26587 | -0.01912 | -0.04226 | 1.0 |
| F1 | 35_70__total | v638_st | PEN_HIGH | 1669 | 0.24643 | 0.27139 | -0.02496 | -0.05641 | 1.0 |
| F1 | 35_70__total | v638_st | REB_HIGH | 232 | 0.24747 | 0.25813 | -0.01065 | -0.02272 | 1.0 |
| F1 | 35_70__total | v638_st | EDGE_POS | 2357 | 0.24580 | 0.26553 | -0.01973 | -0.04413 | 1.0 |
| F1 | 35_70__total | v638_st_goalie | ALL | 5254 | 0.24649 | 0.26415 | -0.01766 | -0.03941 | 1.0 |
| F1 | 35_70__total | v638_st_goalie | YES | 2624 | 0.24619 | 0.26400 | -0.01782 | -0.03973 | 1.0 |
| F1 | 35_70__total | v638_st_goalie | NO | 2630 | 0.24679 | 0.26428 | -0.01749 | -0.03909 | 1.0 |
| F1 | 35_70__total | v638_st_goalie | ST_NET_HIGH | 2642 | 0.24676 | 0.26605 | -0.01929 | -0.04243 | 1.0 |
| F1 | 35_70__total | v638_st_goalie | PEN_HIGH | 1669 | 0.24643 | 0.27107 | -0.02464 | -0.05518 | 1.0 |
| F1 | 35_70__total | v638_st_goalie | REB_HIGH | 232 | 0.24747 | 0.25966 | -0.01218 | -0.02625 | 1.0 |
| F1 | 35_70__total | v638_st_goalie | EDGE_POS | 2344 | 0.24602 | 0.26586 | -0.01984 | -0.04425 | 1.0 |
| F1 | 35_70__total | v638_creative | ALL | 5254 | 0.24649 | 0.25462 | -0.00813 | -0.01752 | 1.0 |
| F1 | 35_70__total | v638_creative | YES | 2624 | 0.24619 | 0.25444 | -0.00826 | -0.01778 | 1.0 |
| F1 | 35_70__total | v638_creative | NO | 2630 | 0.24679 | 0.25479 | -0.00800 | -0.01726 | 1.0 |
| F1 | 35_70__total | v638_creative | ST_NET_HIGH | 2642 | 0.24676 | 0.25655 | -0.00980 | -0.02083 | 1.0 |
| F1 | 35_70__total | v638_creative | PEN_HIGH | 1669 | 0.24643 | 0.25684 | -0.01041 | -0.02227 | 1.0 |
| F1 | 35_70__total | v638_creative | REB_HIGH | 232 | 0.24747 | 0.25432 | -0.00685 | -0.01476 | 1.0 |
| F1 | 35_70__total | v638_creative | EDGE_POS | 2238 | 0.24618 | 0.25574 | -0.00955 | -0.02057 | 1.0 |
| F1 | 80_90__spread | v638_pmf | ALL | 1375 | 0.13212 | 0.23107 | -0.09895 | -0.26751 | 1.0 |
| F1 | 80_90__spread | v638_pmf | NO | 1375 | 0.13212 | 0.23107 | -0.09895 | -0.26751 | 1.0 |
| F1 | 80_90__spread | v638_pmf | ST_NET_HIGH | 679 | 0.13300 | 0.31330 | -0.18030 | -0.48544 | 1.0 |
| F1 | 80_90__spread | v638_pmf | PEN_HIGH | 431 | 0.15087 | 0.28735 | -0.13648 | -0.37887 | 1.0 |

Best historical cells by dBrier (descriptive, n>=20):
- F2 35_70__spread v638_pmf REB_HIGH n=139 dBrier=+0.02183 dLL=+0.04761 q=1.0
- F2 35_70__spread v638_st_goalie REB_HIGH n=139 dBrier=+0.00903 dLL=+0.02003 q=1.0
- F2 80_90__spread v638_st_goalie REB_HIGH n=96 dBrier=+0.00890 dLL=+0.02841 q=1.0
- F2 35_70__spread v638_creative REB_HIGH n=139 dBrier=+0.00746 dLL=+0.01682 q=1.0
- F2 80_90__spread v638_creative REB_HIGH n=96 dBrier=+0.00737 dLL=+0.02489 q=1.0
- F2 80_90__spread v638_st REB_HIGH n=96 dBrier=+0.00475 dLL=+0.01563 q=1.0
- F1 80_90__spread v638_st REB_HIGH n=66 dBrier=+0.00429 dLL=+0.01162 q=1.0
- F2 35_70__total v638_pmf REB_HIGH n=300 dBrier=+0.00401 dLL=+0.00781 q=1.0
- F1 80_90__spread v638_st_goalie REB_HIGH n=66 dBrier=+0.00375 dLL=+0.01052 q=1.0
- F2 35_70__spread v638_st REB_HIGH n=139 dBrier=+0.00332 dLL=+0.00731 q=1.0

## 4. F3 Dec-2026 Real Kalshi Ask Results (vs Kalshi mid + real ask execution)

| Band/Market | Model | Arm | n | dates | Taker ROI (ceil) | dBrier vs mid | dLogLoss vs mid | q_BH gid |
|---|---|---|---:|---:|---:|---:|---:|---:|
| 35_70__total | v638_pmf | ALL | 488 | 16 | -0.05806 | -0.00215 | -0.00423 | 1.0 |
| 35_70__total | v638_pmf | YES | 242 | 16 | +0.00476 | -0.00176 | -0.00334 | 1.0 |
| 35_70__total | v638_pmf | NO | 246 | 16 | -0.12371 | -0.00253 | -0.00510 | 1.0 |
| 35_70__total | v638_pmf | ST_NET_HIGH | 133 | 14 | -0.05713 | -0.00122 | -0.00270 | 1.0 |
| 35_70__total | v638_pmf | PEN_HIGH | 407 | 16 | -0.05551 | -0.00314 | -0.00624 | 1.0 |
| 35_70__total | v638_pmf | REB_HIGH | 44 | 10 | -0.04762 | -0.01392 | -0.02896 | 1.0 |
| 35_70__total | v638_pmf | EDGE_POS | 149 | 16 | -0.05838 | -0.00539 | -0.01082 | 1.0 |
| 35_70__total | v638_st | ALL | 488 | 16 | -0.05806 | +0.00104 | +0.00214 | 1.0 |
| 35_70__total | v638_st | YES | 242 | 16 | +0.00476 | +0.00094 | +0.00192 | 1.0 |
| 35_70__total | v638_st | NO | 246 | 16 | -0.12371 | +0.00113 | +0.00236 | 1.0 |
| 35_70__total | v638_st | ST_NET_HIGH | 133 | 14 | -0.05713 | +0.00049 | +0.00110 | 1.0 |
| 35_70__total | v638_st | PEN_HIGH | 407 | 16 | -0.05551 | +0.00094 | +0.00194 | 1.0 |
| 35_70__total | v638_st | REB_HIGH | 44 | 10 | -0.04762 | +0.00123 | +0.00245 | 1.0 |
| 35_70__total | v638_st | EDGE_POS | 34 | 10 | -0.14237 | -0.00347 | -0.00701 | 1.0 |
| 35_70__total | v638_st_goalie | ALL | 488 | 16 | -0.05806 | +0.00179 | +0.00375 | 1.0 |
| 35_70__total | v638_st_goalie | YES | 242 | 16 | +0.00476 | +0.00121 | +0.00249 | 1.0 |
| 35_70__total | v638_st_goalie | NO | 246 | 16 | -0.12371 | +0.00236 | +0.00499 | 1.0 |
| 35_70__total | v638_st_goalie | ST_NET_HIGH | 133 | 14 | -0.05713 | -0.00636 | -0.01338 | 1.0 |
| 35_70__total | v638_st_goalie | PEN_HIGH | 407 | 16 | -0.05551 | +0.00093 | +0.00205 | 1.0 |
| 35_70__total | v638_st_goalie | REB_HIGH | 44 | 10 | -0.04762 | +0.01029 | +0.02061 | 1.0 |
| 35_70__total | v638_st_goalie | EDGE_POS | 184 | 16 | +0.01388 | +0.00084 | +0.00175 | 1.0 |
| 35_70__total | v638_creative | ALL | 488 | 16 | -0.05806 | -0.00113 | -0.00225 | 1.0 |
| 35_70__total | v638_creative | YES | 242 | 16 | +0.00476 | -0.00154 | -0.00311 | 1.0 |
| 35_70__total | v638_creative | NO | 246 | 16 | -0.12371 | -0.00074 | -0.00140 | 1.0 |
| 35_70__total | v638_creative | ST_NET_HIGH | 133 | 14 | -0.05713 | -0.00949 | -0.01951 | 1.0 |
| 35_70__total | v638_creative | PEN_HIGH | 407 | 16 | -0.05551 | -0.00211 | -0.00430 | 1.0 |
| 35_70__total | v638_creative | REB_HIGH | 44 | 10 | -0.04762 | -0.00877 | -0.01868 | 1.0 |
| 35_70__total | v638_creative | EDGE_POS | 175 | 16 | -0.03677 | -0.00321 | -0.00654 | 1.0 |
| 35_70__spread | v638_pmf | ALL | 230 | 16 | -0.05315 | -0.02385 | -0.05434 | 1.0 |
| 35_70__spread | v638_pmf | YES | 101 | 16 | -0.00045 | -0.02599 | -0.05874 | 1.0 |
| 35_70__spread | v638_pmf | NO | 129 | 16 | -0.08156 | -0.02217 | -0.05089 | 1.0 |
| 35_70__spread | v638_pmf | ST_NET_HIGH | 58 | 14 | -0.03757 | +0.02402 | +0.05179 | 1.0 |
| 35_70__spread | v638_pmf | PEN_HIGH | 193 | 16 | -0.06720 | -0.02294 | -0.05329 | 1.0 |
| 35_70__spread | v638_pmf | REB_HIGH | 20 | 10 | -0.07919 | -0.03168 | -0.07319 | 1.0 |
| 35_70__spread | v638_pmf | EDGE_POS | 118 | 16 | -0.09459 | -0.02465 | -0.05657 | 1.0 |
| 35_70__spread | v638_st | ALL | 230 | 16 | -0.05315 | -0.00019 | -0.00036 | 1.0 |
| 35_70__spread | v638_st | YES | 101 | 16 | -0.00045 | +0.00052 | +0.00130 | 1.0 |
| 35_70__spread | v638_st | NO | 129 | 16 | -0.08156 | -0.00075 | -0.00167 | 1.0 |
| 35_70__spread | v638_st | ST_NET_HIGH | 58 | 14 | -0.03757 | +0.01013 | +0.02155 | 1.0 |
| 35_70__spread | v638_st | PEN_HIGH | 193 | 16 | -0.06720 | +0.00135 | +0.00274 | 1.0 |
| 35_70__spread | v638_st | REB_HIGH | 20 | 10 | -0.07919 | +0.00258 | +0.00589 | 1.0 |
| 35_70__spread | v638_st | EDGE_POS | 44 | 15 | +0.10579 | +0.00753 | +0.01622 | 1.0 |
| 35_70__spread | v638_st_goalie | ALL | 230 | 16 | -0.05315 | +0.00177 | +0.00372 | 1.0 |
| 35_70__spread | v638_st_goalie | YES | 101 | 16 | -0.00045 | +0.00267 | +0.00575 | 1.0 |
| 35_70__spread | v638_st_goalie | NO | 129 | 16 | -0.08156 | +0.00106 | +0.00213 | 1.0 |
| 35_70__spread | v638_st_goalie | ST_NET_HIGH | 58 | 14 | -0.03757 | +0.01197 | +0.02532 | 1.0 |
| 35_70__spread | v638_st_goalie | PEN_HIGH | 193 | 16 | -0.06720 | +0.00365 | +0.00755 | 1.0 |
| 35_70__spread | v638_st_goalie | REB_HIGH | 20 | 10 | -0.07919 | -0.00307 | -0.00673 | 1.0 |
| 35_70__spread | v638_st_goalie | EDGE_POS | 41 | 14 | +0.22724 | +0.01341 | +0.02862 | 1.0 |
| 35_70__spread | v638_creative | ALL | 230 | 16 | -0.05315 | +0.00065 | +0.00122 | 1.0 |
| 35_70__spread | v638_creative | YES | 101 | 16 | -0.00045 | +0.00117 | +0.00232 | 1.0 |
| 35_70__spread | v638_creative | NO | 129 | 16 | -0.08156 | +0.00024 | +0.00036 | 1.0 |
| 35_70__spread | v638_creative | ST_NET_HIGH | 58 | 14 | -0.03757 | +0.00671 | +0.01403 | 1.0 |
| 35_70__spread | v638_creative | PEN_HIGH | 193 | 16 | -0.06720 | +0.00195 | +0.00386 | 1.0 |
| 35_70__spread | v638_creative | REB_HIGH | 20 | 10 | -0.07919 | -0.01533 | -0.03284 | 1.0 |
| 35_70__spread | v638_creative | EDGE_POS | 36 | 15 | +0.10759 | +0.00316 | +0.00665 | 1.0 |
| 80_90__total | v638_pmf | ALL | 257 | 16 | -0.00716 | -0.00083 | -0.00179 | 1.0 |
| 80_90__total | v638_pmf | YES | 151 | 16 | -0.01157 | -0.00072 | -0.00122 | 1.0 |
| 80_90__total | v638_pmf | NO | 106 | 16 | -0.00078 | -0.00099 | -0.00260 | 1.0 |
| 80_90__total | v638_pmf | ST_NET_HIGH | 69 | 14 | -0.03798 | -0.00059 | +0.00042 | 1.0 |

Best F3 cells by taker ROI (descriptive, n>=20):
- 35_70__spread v638_st_goalie EDGE_POS n=41 dates=14 roi=+0.22724 dBrier=+0.01341 q=1.0
- 80_90__total v638_pmf EDGE_POS n=21 dates=11 roi=+0.11111 dBrier=+0.00717 q=1.0
- 35_70__spread v638_creative EDGE_POS n=36 dates=15 roi=+0.10759 dBrier=+0.00316 q=1.0
- 35_70__spread v638_st EDGE_POS n=44 dates=15 roi=+0.10579 dBrier=+0.00753 q=1.0
- 80_90__spread v638_pmf ST_NET_HIGH n=40 dates=13 roi=+0.02820 dBrier=+0.00066 q=1.0
- 80_90__spread v638_st ST_NET_HIGH n=40 dates=13 roi=+0.02820 dBrier=-0.00144 q=1.0
- 80_90__spread v638_st_goalie ST_NET_HIGH n=40 dates=13 roi=+0.02820 dBrier=-0.00162 q=1.0
- 80_90__spread v638_creative ST_NET_HIGH n=40 dates=13 roi=+0.02820 dBrier=-0.00647 q=1.0
- 80_90__total v638_creative EDGE_POS n=48 dates=14 roi=+0.02264 dBrier=+0.00125 q=1.0
- 80_90__total v638_pmf PEN_HIGH n=214 dates=16 roi=+0.01769 dBrier=-0.00151 q=1.0

## 5. Multiplicity & Inference

- Formal cells: {'n_tests': 1132, 'n_q_bh_gid_le05': 0, 'n_q_bh_date_le05': 0, 'n_holm_gid_le05': 0, 'n_holm_date_le05': 0, 'n_q_fam_gid_le05': 0, 'n_sig_any': 0}
- B=2000 game-id and ET-date clustered bootstrap 95% CIs; BH and Holm applied across all formal cells and within family.

## 6. Maker Fill-Conditional Simulation (CoS-064 Guardrail 3)

- {"available": true, "source": "fbq404_work/shadow_sim.parquet", "n_rows_total": 9989, "n_rows_nhl": 564, "nhl_series_counts": {"KXNHLPTS": 564}, "panel_tickers": 1507, "overlap_rows_nhl_panel": 0, "overlap_rows_kxnhl_game_series": 0, "overlap_frac_nhl": 0.0, "target_series": ["KXNHLTOTAL", "KXNHLSPREAD"], "maker_claim": false, "note": "shadow_sim.parquet has zero KXNHLTOTAL/KXNHLSPREAD rows; zero overlap with this study's game-line panel. Fill-conditional maker_fill_simulator was run per CoS-064 Guardrail 3; no maker-priced ROI/EDGE claim is made.", "generic_shadow_cell": {"n": 9989, "n_fill": 1260, "fill_rate": 0.12613875262789068, "y_all": 0.5056562218440285, "y_fill": 0.526984126984127, "adverse_vs_all": 0.021327905140098524, "roi_fill_ceil": -0.009738565015733835, "roi_uncond_ceil": -0.002454857675528264, "p_roi_fill_pos_gid": 0.6416791604197901}}

## 7. Frozen Evaluator & Blind Recompute

- frozen_evaluator: {"preds_rows": 718, "variant": "FBQ638_F3_v638_creative_35_70_ALL", "n_dates": 16, "metrics": {"n": 718, "n_priced": 718, "hit_rate": 0.5055710306406686, "roi_pre_fee": -0.028871068234093678, "roi_post_fee": -0.06534600545840498, "p_value_roi_post_fee_le0": 1.0, "brier_model": 0.23823168297727823, "brier_market": 0.23774540389972146, "brier_skill_vs_market": -0.0020453774061679475, "log_loss": 0.6692460819321299}}
- blind_recompute: {"result": "REPRO_OK_NO_EDGE", "tol": 0.01, "n_recomputed": 718, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-22)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 718, "claimed": 718.0, "units": "count", "recomputed": 718, "diff": 0.0, "status": "MATCH"}, {"claim_path": "hit_rate", "metric": "hit_rate", "claimed_raw": 0.5055710306406686, "claimed": 0.5055710306406686, "units": "fraction", "recomputed": 0.5055710306406686, "diff": 0.0, "status": "MATCH"}, {"claim_path": "roi_post_fee", "metric": "roi_post_fee", "claimed_raw": -0.06534600545840498, "claimed": -0.06534600545840498, "units": "fraction", "recomputed": -0.06534600545840498, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier_model", "metric": "brier_model", "claimed_raw": 0.23823168297727823, "claimed": 0.23823168297727823, "units": "fraction", "recomputed": 0.23823168

## 8. Guardrails & Limitations

- translated_main_fair_rows_used: 0
- realvig_f1_f2_anchor: games_analysis.pkl close_tot/close_p_over/close_p_ml
- f3_real_asks: quote_time_log KXNHLTOTAL/KXNHLSPREAD spread<=0.05 exact ceil taker fee
- f3_mid_baseline: Kalshi de-vig mid average(YES mid, 1-NO mid)
- f3_full_coverage_gate: True
- et_slate_date_joins: True
- nov28_29_excluded: True
- maker_fill_simulator_run: True
- maker_claim: False
- sqlite_opened: False
- live_wiring: False
- temp_preds_deleted: True

- Historical F1/F2 panels have real-vig B1_market_close only; no Kalshi bid/ask mid exists locally, so strict dual-baseline (B1 AND Kalshi mid) cannot pass on F1/F2.
- Prior-season Moneypuck team ST xG / goalie rebound-control aggregates are only available for 2023-24..2025-26 caches -> F1 (test 2024-25 uses 2023-24 prior) has them, but F1 training 2023-24 lacks a 2022-23 prior (features filled at league mean, so F1 learns from causal in-season rolling PP/PK goals & penalty rates); F2/F3 learn prior-season ST xG and goalie rebound features.
- Moneypuck goalie cache lacks shot-level rebound coordinates; hd_reb_allow = rebound_rate x high-danger shot share is a disclosed proxy.
- F3 Kalshi quote panel has 16 ET dates (2026-12-03..2026-12-22) and 1,507 tickers; shadow_sim.parquet has zero KXNHLTOTAL/KXNHLSPREAD rows so maker claims are impossible.

_Runtime: 30.2 s. Temp prediction dumps deleted._
