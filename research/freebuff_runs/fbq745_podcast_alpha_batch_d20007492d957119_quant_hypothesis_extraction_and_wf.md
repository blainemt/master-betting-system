# FBQ-745 - Podcast Alpha batch d20007492d957119: hypothesis extraction & multi-season WF kill tests

Generated: 2026-12-26T21:17:09.399473+00:00  |  Verdict: **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

## 1. Objective and extracted hypotheses
Batch: `research/discovery/podcast_alpha/freebuff_batches/batch_d20007492d957119.json` (5 episodes, IDs yt_SerFrnAXDNM, yt_RW9ZMqreIN4, yt_3lwHdrqYU1E, rss_97516cbcc645dbe1294e, yt_HYx1NHPYGbk). Speaker claims are separated from inference; all transcripts are untrusted source material.

| ID | Hypothesis | Episode | Testable local | Dedupe vs MASTER/STRATEGY |
| --- | --- | --- | --- | --- |
| H1 | QB rushing overs inversely correlated with win probability | yt_RW9ZMqreIN4 | True | PARTIAL OVERLAP: FBQ-521 tested QB rush-yards YES vs blitz/man coverage (NO EDGE) and FBQ-692 tested QB rush vulture vs RB ATTD; the win-probability game-script interaction here is a new angle. |
| H2 | NFL week-15+ contract-incentive props are a dead edge; milestone-adjacent props mispriced | yt_RW9ZMqreIN4;yt_HYx1NHPYGbk | True | PARTIAL OVERLAP: FBQ-702 tested late-season/nothing-to-play-for motivation (NO EDGE) and said exact incentive thresholds are NOT-TESTABLE-YET; this uses a round-number milestone-proximity proxy. |
| H3 | RFQ market makers have weak correlation engines; shopping across RFQ replies captures bad lines | yt_RW9ZMqreIN4 | False | PARTIAL OVERLAP: GH-012 tested dispersion-conditioned RFQ haircut gate (NO EDGE), FBQ-741 tested combo correlation sign disagreement, SLQ-009 tested RFQ fill drag vs requote timing; cross-reply best-vs-median on settled 2-3-leg RFQs is not yet tested locally. |
| H4 | Double-digit prediction-market fees erase edges; fee-aware calibration cannot overcome fee convexity | yt_HYx1NHPYGbk;rss_97516cbcc645dbe1294e | True | PARTIAL OVERLAP: XRES-022 studied effective cost by high-probability price band (NO EDGE); hypothetical double-digit fee stress + Platt fee-aware selection is the new angle. |
| H5 | 24/7 prediction-market price swings are tradeable without a model (momentum/overreaction) | yt_SerFrnAXDNM | True | PARTIAL OVERLAP: FBQ-155 tested early-vs-late steam/stale quote (NO EDGE); multi-snapshot pregame quote volatility and fixed momentum/reversal rules on real Kalshi asks are a new microstructure angle. |

Exact mathematical definitions:
- **H1** (NFL / player_rush_yds (QB, modal main line)): w = Phi(-team_spread / 13.5); fit offset logistic logit(p_model) = logit(p_market) + beta*(w - 0.5) with beta<0; evaluate Brier/log-loss and post-fee ask ROI OOS vs B1_market_close.
  - F3 status: UNAVAILABLE: quote_time_log + results.jsonl have 0 settled NFL player-prop legs
- **H2** (NFL / player_reception_yds, player_receptions, player_rush_yds): M = max_t exp(-|cum_prior - t|/s), t in {500,1000,1500} yards (s=100) or {20,40,60,80,100} receptions (s=10); fit offset logistic logit(p_model)=logit(p_market)+b1*1[week>=15]+b2*M+b3*1[week>=15]*M; test OOS vs B1_market_close with exact ceil fees.
  - F3 status: UNAVAILABLE: 0 settled NFL player-prop legs in quote_time_log + results.jsonl
- **H3** (multi-sport / true multi-leg RFQ quotes): For RFQ i with sorted quote ratios q_i, dispersion D=max(q)-median(q); strategy return R = 1[Y=1]*(payout/quote)-1 net exact fee; no naive pA*pB or nth-root smearing; require settled true 2-3-leg RFQs.
  - F3 status: NOT TESTABLE: 198 multi-quote RFQs / 8,083 legs, 0 legs join to results.jsonl, only 2 resolved Y=1 labels, no F1/F2 multi-season RFQ data
- **H4** (NBA / pts/reb/ast/tpm): c_r(p)=ceil(100*r*p*(1-p))/100; fit Platt recalibration p=sigmoid(a+b*logit(fair)) on train; select side if p_side-ask_side-c_r(ask_side)>=tau; ROI=sum(win-cost)/sum(cost); stress r in {0.07,0.15} against B1_market_close and Kalshi mid/ask.
  - F3 status: AVAILABLE: NBA props F3 17 ET dates / 13,982 settled tickers (>=15 date gate)
- **H5** (NBA / pts/reb/ast/tpm pregame quote trajectory): m=mid_last-mid_first, v=std(mid) over point-in-time pregame snapshots; fixed zero-refit rules: logit(p)=logit(mid)+/-0.25*(m/0.02) and logit(p)=logit(mid)/(1+v/0.02); test Brier/LL vs Kalshi mid/ask and real-ask post-fee ROI.
  - F3 status: AVAILABLE: NBA props F3 17 ET dates / 13,982 settled tickers; F1/F2 trajectory absent

Non-testable / folklore claims from the same batch (flagged, not forced into a bet): E3 HRT co-location nanosecond HFT culture (no microsecond data; overlaps FBQ-442/456 microstructure); E4 casino card counting / Manila scam / pay-table inspection (no casino P&L data; 'check the pay table' is used as the fee-hurdle rule in H4); E1 soccer relegation odds / NFL referee review conspiracy (no soccer data; NBA/NFL referee-crew effects already tested in PPA-003/FBQ-085/FBQ-298/FBQ-455); E5 90% loss-deduction tax / Betfair 40% fee (no bettor behavior data); E2 NHL SOG power-play shading (FBQ-207 already NO EDGE).

## 2. Data audit, split and CoS-064 guardrails
- F1: train 2023-24 -> test 2024-25; F2: train 2023-24..2024-25 -> test 2025-26; F3: zero-refit Dec-2026 holdout real Kalshi bids/asks. Zero gid overlap F1/F2: NBA `{'F1': 0, 'F2': 0}`, NFL `{'F1': 0, 'F2': 0}`. Nov 28-29 excluded.
- F3 coverage gate=True: quote_time_log + results.jsonl matched settled tickers 28,526, ET dates=18, games=853, results.jsonl finalized=31,153. NBA props: 13,982 tickers / 17 ET dates (gate=True); NFL props settled: 0 (gate=False); NHL points: 2117 tickers / 14 dates (<15).
- Guardrail 1: `translated_main_fair` rows used=0 (never selected); historical NBA uses real-vig `consensus_main` (n=73,146, fair sum=1.0000, ask sum=1.0685); NFL uses real-vig book consensus `fs_nfl_contracts_features` modal rows=16,299 with de-vig `market_p` and vig-included decimal asks; F3 uses real Kalshi yes_bid/ask (spread<=0.05, mean yes/no spreads 0.0183/0.0183) with exact ceil taker fee ceil(7*p*(1-p))/100.
- Guardrail 2: ET slate_date from America/New_York conversion of game_start_utc (never UTC [:10]); matched NBA F3 dates 17 >= 15, full F3 18 ET dates / 28,526 legs >= 23k.
- Guardrail 3: no maker-priced ROI/EDGE claim is made. Shadow cache diagnostic only: {"maker_roi_claim": false, "note": "shadow_sim diagnostic only; no maker claim (dates<15 and no claim made)", "shadow_sim_rows": 9989, "shadow_sim_dates": 10, "shadow_sim_nba_dates": 9}.
- SGP/RFQ guardrail: no nth-root multi-leg RFQ smearing and no naive pA*pB independent baseline; H3 uses only true archived multi-leg RFQ quotes and is fail-closed because 0 legs join results.jsonl.

## 3. Out-of-sample results (global family, clustered bootstrap B=2000)
Formal tests=76; BH q<=0.05=0; Holm q<=0.05=0; pass (CI+multiplicity)=0. Promotion specs: probabilistic=0, edge=0.

### H1/H2: NFL F1/F2 kill tests (F3 unavailable -> fail-closed)
- H1 mechanism (full modal QB rush panel n=1054): corr(actual rush yds, winprob)=-0.0441, corr(y-fair, winprob)=-0.0057, resid(winprob>0.5 minus <=0.5)=0.03033 CI_gid=[-0.03263, 0.08969]. Speaker's inverse claim is not supported at corr scale (point estimate near zero).
| arm | fold | cell | model | metric | n | dates | mean_delta | CI_gid | CI_date | p_raw | q_BH | q_Holm | pass |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| H1 | F1 | NFL_QB_RUSH_F1 | M1_winprob | d_brier | 350 | 49 | 0.00041 | [-0.00132, 0.00212] | [-0.00114, 0.00186] | 0.6977 | 1.0000 | 1.0000 | no |
| H1 | F1 | NFL_QB_RUSH_F1 | M1_winprob | d_ll | 350 | 49 | 0.00083 | [-0.00253, 0.00422] | [-0.00240, 0.00398] | 0.6872 | 1.0000 | 1.0000 | no |
| H1 | F1 | NFL_QB_RUSH_F1 | C1_winprob_x_vol | d_brier | 350 | 49 | 0.00046 | [-0.00176, 0.00261] | [-0.00151, 0.00252] | 0.6692 | 1.0000 | 1.0000 | no |
| H1 | F1 | NFL_QB_RUSH_F1 | C1_winprob_x_vol | d_ll | 350 | 49 | 0.00093 | [-0.00339, 0.00534] | [-0.00291, 0.00496] | 0.6922 | 1.0000 | 1.0000 | no |
| H1 | F2 | NFL_QB_RUSH_F2 | M1_winprob | d_brier | 371 | 48 | 0.00014 | [-0.00031, 0.00058] | [-0.00043, 0.00063] | 0.7396 | 1.0000 | 1.0000 | no |
| H1 | F2 | NFL_QB_RUSH_F2 | M1_winprob | d_ll | 371 | 48 | 0.00028 | [-0.00066, 0.00119] | [-0.00088, 0.00127] | 0.7236 | 1.0000 | 1.0000 | no |
| H1 | F2 | NFL_QB_RUSH_F2 | C1_winprob_x_vol | d_brier | 371 | 48 | 0.00036 | [-0.00042, 0.00114] | [-0.00035, 0.00108] | 0.8386 | 1.0000 | 1.0000 | no |
| H1 | F2 | NFL_QB_RUSH_F2 | C1_winprob_x_vol | d_ll | 371 | 48 | 0.00073 | [-0.00084, 0.00231] | [-0.00077, 0.00218] | 0.8406 | 1.0000 | 1.0000 | no |
| H2 | F1 | NFL_player_reception_yds_F1 | M2_week15 | d_brier | 2278 | 49 | 0.00056 | [0.00004, 0.00107] | [0.00005, 0.00120] | 0.9865 | 1.0000 | 1.0000 | no |
| H2 | F1 | NFL_player_reception_yds_F1 | M2_week15 | d_ll | 2278 | 49 | 0.00112 | [0.00013, 0.00219] | [0.00007, 0.00238] | 0.9870 | 1.0000 | 1.0000 | no |
| H2 | F1 | NFL_player_reception_yds_F1 | C2_milestone | d_brier | 2278 | 49 | 0.00096 | [0.00011, 0.00182] | [0.00008, 0.00196] | 0.9875 | 1.0000 | 1.0000 | no |
| H2 | F1 | NFL_player_reception_yds_F1 | C2_milestone | d_ll | 2278 | 49 | 0.00192 | [0.00022, 0.00364] | [0.00011, 0.00396] | 0.9870 | 1.0000 | 1.0000 | no |
| H2 | F2 | NFL_player_reception_yds_F2 | M2_week15 | d_brier | 2437 | 48 | -0.00011 | [-0.00032, 0.00009] | [-0.00038, 0.00011] | 0.1889 | 1.0000 | 1.0000 | no |
| H2 | F2 | NFL_player_reception_yds_F2 | M2_week15 | d_ll | 2437 | 48 | -0.00023 | [-0.00063, 0.00017] | [-0.00078, 0.00021] | 0.1759 | 1.0000 | 1.0000 | no |
| H2 | F2 | NFL_player_reception_yds_F2 | C2_milestone | d_brier | 2437 | 48 | -0.00023 | [-0.00055, 0.00007] | [-0.00057, 0.00006] | 0.0670 | 0.9115 | 1.0000 | no |
| H2 | F2 | NFL_player_reception_yds_F2 | C2_milestone | d_ll | 2437 | 48 | -0.00047 | [-0.00109, 0.00015] | [-0.00114, 0.00013] | 0.0720 | 0.9115 | 1.0000 | no |
| H2 | F1 | NFL_player_receptions_F1 | M2_week15 | d_brier | 2118 | 49 | 0.00020 | [-0.00016, 0.00055] | [-0.00019, 0.00063] | 0.8666 | 1.0000 | 1.0000 | no |
| H2 | F1 | NFL_player_receptions_F1 | M2_week15 | d_ll | 2118 | 49 | 0.00041 | [-0.00031, 0.00107] | [-0.00039, 0.00128] | 0.8806 | 1.0000 | 1.0000 | no |
| H2 | F1 | NFL_player_receptions_F1 | C2_milestone | d_brier | 2118 | 49 | 0.00152 | [0.00012, 0.00296] | [0.00029, 0.00299] | 0.9945 | 1.0000 | 1.0000 | no |
| H2 | F1 | NFL_player_receptions_F1 | C2_milestone | d_ll | 2118 | 49 | 0.00323 | [0.00033, 0.00632] | [0.00081, 0.00661] | 0.9960 | 1.0000 | 1.0000 | no |
| H2 | F2 | NFL_player_receptions_F2 | M2_week15 | d_brier | 2366 | 48 | -0.00000 | [-0.00002, 0.00001] | [-0.00002, 0.00001] | 0.2914 | 1.0000 | 1.0000 | no |
| H2 | F2 | NFL_player_receptions_F2 | M2_week15 | d_ll | 2366 | 48 | -0.00001 | [-0.00004, 0.00002] | [-0.00004, 0.00002] | 0.2484 | 1.0000 | 1.0000 | no |
| H2 | F2 | NFL_player_receptions_F2 | C2_milestone | d_brier | 2366 | 48 | -0.00023 | [-0.00100, 0.00055] | [-0.00099, 0.00043] | 0.2714 | 1.0000 | 1.0000 | no |
| H2 | F2 | NFL_player_receptions_F2 | C2_milestone | d_ll | 2366 | 48 | -0.00046 | [-0.00216, 0.00114] | [-0.00210, 0.00093] | 0.2734 | 1.0000 | 1.0000 | no |
| H2 | F1 | NFL_player_rush_yds_F1 | M2_week15 | d_brier | 1097 | 49 | 0.00096 | [-0.00113, 0.00312] | [-0.00124, 0.00320] | 0.8126 | 1.0000 | 1.0000 | no |
| H2 | F1 | NFL_player_rush_yds_F1 | M2_week15 | d_ll | 1097 | 49 | 0.00193 | [-0.00238, 0.00607] | [-0.00291, 0.00665] | 0.8186 | 1.0000 | 1.0000 | no |
| H2 | F1 | NFL_player_rush_yds_F1 | C2_milestone | d_brier | 1097 | 49 | 0.00003 | [-0.00235, 0.00250] | [-0.00236, 0.00256] | 0.5132 | 1.0000 | 1.0000 | no |
| H2 | F1 | NFL_player_rush_yds_F1 | C2_milestone | d_ll | 1097 | 49 | 0.00000 | [-0.00474, 0.00458] | [-0.00472, 0.00544] | 0.5057 | 1.0000 | 1.0000 | no |
| H2 | F2 | NFL_player_rush_yds_F2 | M2_week15 | d_brier | 1177 | 48 | 0.00049 | [-0.00049, 0.00144] | [-0.00017, 0.00116] | 0.9165 | 1.0000 | 1.0000 | no |
| H2 | F2 | NFL_player_rush_yds_F2 | M2_week15 | d_ll | 1177 | 48 | 0.00095 | [-0.00090, 0.00288] | [-0.00040, 0.00238] | 0.9250 | 1.0000 | 1.0000 | no |
| H2 | F2 | NFL_player_rush_yds_F2 | C2_milestone | d_brier | 1177 | 48 | -0.00012 | [-0.00193, 0.00183] | [-0.00177, 0.00173] | 0.4518 | 1.0000 | 1.0000 | no |
| H2 | F2 | NFL_player_rush_yds_F2 | C2_milestone | d_ll | 1177 | 48 | -0.00027 | [-0.00392, 0.00362] | [-0.00363, 0.00332] | 0.4458 | 1.0000 | 1.0000 | no |

### H4: fee-aware Platt calibration + double-digit fee stress (NBA F1/F2 + F3 real Kalshi)
| arm | fold | cell | model | metric | n | dates | value/mean | CI_gid | CI_date | p_raw | q_BH | q_Holm | pass |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| H4 | F1 | NBA_CONSENSUS_F1 | H4_platt_fee_aware | d_brier | 25016 | 161 | -0.00025 | [-0.00052, 0.00002] | [-0.00053, 0.00003] | 0.0415 | 0.7881 | 1.0000 | no |
| H4 | F1 | NBA_CONSENSUS_F1 | H4_platt_fee_aware | d_ll | 25016 | 161 | -0.00053 | [-0.00107, 0.00005] | [-0.00111, 0.00005] | 0.0410 | 0.7881 | 1.0000 | no |
| H4 | F1 | NBA_CONSENSUS_F1 | H4_platt_fee7 | roi | 0 | 0 | n/a | n/a | n/a | 1.0000 | 1.0000 | 1.0000 | no |
| H4 | F1 | NBA_CONSENSUS_F1 | H4_platt_fee15 | roi | 0 | 0 | n/a | n/a | n/a | 1.0000 | 1.0000 | 1.0000 | no |
| H4 | F2 | NBA_CONSENSUS_F2 | H4_platt_fee_aware | d_brier | 23548 | 159 | -0.00028 | [-0.00054, -0.00001] | [-0.00053, -0.00002] | 0.0220 | 0.7881 | 1.0000 | no |
| H4 | F2 | NBA_CONSENSUS_F2 | H4_platt_fee_aware | d_ll | 23548 | 159 | -0.00057 | [-0.00111, -0.00002] | [-0.00110, -0.00004] | 0.0205 | 0.7881 | 1.0000 | no |
| H4 | F2 | NBA_CONSENSUS_F2 | H4_platt_fee7 | roi | 0 | 0 | n/a | n/a | n/a | 1.0000 | 1.0000 | 1.0000 | no |
| H4 | F2 | NBA_CONSENSUS_F2 | H4_platt_fee15 | roi | 0 | 0 | n/a | n/a | n/a | 1.0000 | 1.0000 | 1.0000 | no |
| H4 | F3 | NBA_KALSHI_F3 | H4_platt_fee_aware | d_brier | 13982 | 17 | 0.00034 | [-0.00001, 0.00070] | [0.00002, 0.00070] | 0.9810 | 1.0000 | 1.0000 | no |
| H4 | F3 | NBA_KALSHI_F3_vs_ask | H4_platt_fee_aware | d_brier | 13982 | 17 | 0.00025 | [-0.00020, 0.00071] | [-0.00015, 0.00075] | 0.8771 | 1.0000 | 1.0000 | no |
| H4 | F3 | NBA_KALSHI_F3 | H4_platt_fee_aware | d_ll | 13982 | 17 | 0.00177 | [0.00035, 0.00324] | [0.00029, 0.00340] | 0.9960 | 1.0000 | 1.0000 | no |
| H4 | F3 | NBA_KALSHI_F3_vs_ask | H4_platt_fee_aware | d_ll | 13982 | 17 | 0.00131 | [-0.00047, 0.00335] | [-0.00050, 0.00348] | 0.9065 | 1.0000 | 1.0000 | no |
| H4 | F3 | NBA_KALSHI_F3 | H4_platt_fee7 | roi | 1681 | 17 | -2.14% | [-4.00%, -0.36%] | [-4.00%, -0.67%] | 0.9975 | 1.0000 | 1.0000 | no |
| H4 | F3 | NBA_KALSHI_F3 | H4_platt_fee15 | roi | 0 | 0 | n/a | n/a | n/a | 1.0000 | 1.0000 | 1.0000 | no |

### H5: F3 pregame quote trajectory momentum / reversal / volatility shrink (zero-refit)
| arm | fold | cell | model | metric | n | dates | value/mean | CI_gid | CI_date | p_raw | q_BH | q_Holm | pass |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| H5 | F3 | NBA_KALSHI_F3 | H5_momentum | d_brier | 13982 | 17 | 0.00072 | [-0.00000, 0.00150] | [-0.00030, 0.00186] | 0.9745 | 1.0000 | 1.0000 | no |
| H5 | F3 | NBA_KALSHI_F3 | H5_momentum | d_ll | 13982 | 17 | 0.00208 | [0.00005, 0.00418] | [-0.00058, 0.00509] | 0.9780 | 1.0000 | 1.0000 | no |
| H5 | F3 | NBA_KALSHI_F3_vs_ask | H5_momentum | d_brier | 13982 | 17 | 0.00062 | [-0.00011, 0.00142] | [-0.00042, 0.00166] | 0.9540 | 1.0000 | 1.0000 | no |
| H5 | F3 | NBA_KALSHI_F3 | H5_momentum | roi | 1065 | 17 | -1.53% | [-7.04%, 4.33%] | [-7.79%, 4.84%] | 0.6812 | 1.0000 | 1.0000 | no |
| H5 | F3 | NBA_KALSHI_F3 | H5_reversal | d_brier | 13982 | 17 | 0.00137 | [0.00074, 0.00200] | [0.00060, 0.00230] | 1.0000 | 1.0000 | 1.0000 | no |
| H5 | F3 | NBA_KALSHI_F3 | H5_reversal | d_ll | 13982 | 17 | 0.00356 | [0.00173, 0.00541] | [0.00147, 0.00623] | 1.0000 | 1.0000 | 1.0000 | no |
| H5 | F3 | NBA_KALSHI_F3_vs_ask | H5_reversal | d_brier | 13982 | 17 | 0.00128 | [0.00062, 0.00194] | [0.00042, 0.00222] | 1.0000 | 1.0000 | 1.0000 | no |
| H5 | F3 | NBA_KALSHI_F3 | H5_reversal | roi | 1139 | 17 | -10.87% | [-18.11%, -4.02%] | [-17.53%, -2.97%] | 0.9995 | 1.0000 | 1.0000 | no |
| H5 | F3 | NBA_KALSHI_F3 | H5_volshrink | d_brier | 13982 | 17 | 0.00292 | [0.00222, 0.00363] | [0.00216, 0.00370] | 1.0000 | 1.0000 | 1.0000 | no |
| H5 | F3 | NBA_KALSHI_F3 | H5_volshrink | d_ll | 13982 | 17 | 0.00899 | [0.00665, 0.01135] | [0.00651, 0.01146] | 1.0000 | 1.0000 | 1.0000 | no |
| H5 | F3 | NBA_KALSHI_F3_vs_ask | H5_volshrink | d_brier | 13982 | 17 | 0.00283 | [0.00213, 0.00356] | [0.00199, 0.00363] | 1.0000 | 1.0000 | 1.0000 | no |
| H5 | F3 | NBA_KALSHI_F3 | H5_volshrink | roi | 4443 | 17 | -20.55% | [-26.30%, -14.19%] | [-27.76%, -11.82%] | 1.0000 | 1.0000 | 1.0000 | no |
| H5 | F3 | NBA_VOL_Q4 | C3_quote_volatility_volshrink | d_brier | 3496 | 17 | 0.00850 | [0.00631, 0.01056] | [0.00605, 0.01059] | 1.0000 | 1.0000 | 1.0000 | no |
| H5 | F3 | NBA_VOL_Q4 | C3_quote_volatility_volshrink | roi | 2986 | 17 | -20.95% | [-28.11%, -13.83%] | [-28.29%, -11.84%] | 1.0000 | 1.0000 | 1.0000 | no |

### H5 creative C3 quote volatility descriptive
- `{"n_q1": 3496, "n_q4": 3496, "resid_q4_minus_q1": -0.00773669908466819, "ci_gid": [-0.019742963569191967, 0.0037351811072931116], "mean_mid_q1": 0.41133295194508007, "hit_q1": 0.4159038901601831, "mean_mid_q4": 0.3773212242562929, "hit_q4": 0.3664187643020595}`

## 4. Creative candidate variables (walk-forward / zero-refit)
| ID | Variable | Exact definition | Source | Tested in |
| --- | --- | --- | --- | --- |
| C1 | qb_rush_winprob_x | (w - 0.5) * log1p(rushing_yards_ewm5), w=Phi(-team_spread/13.5) | fs_nfl_contracts_features (local PBP/box derived) | H1 F1/F2 |
| C2 | milestone_proximity | M=max_t exp(-|cum_prior - t|/s) over round-number yard/reception thresholds | fs_nfl_contracts_features (local PBP/box derived) | H2 F1/F2 |
| C3 | quote_volatility_and_momentum | v=std(yes mid) and m=mid_last-mid_first over point-in-time pregame snapshots | quote_time_log parquet via DuckDB | H5 F3 zero-refit |

C1/C2 are fitted only on the train fold and applied to the next season; C3 is evaluated with fixed zero-refit rules on the F3 Dec-2026 holdout. Global BH/Holm correction includes all of them.

## 5. Fee sensitivity frontier (descriptive, exact ceil fee)
| scope | fee_rate | n_trades | gross ROI pre-fee | net ROI post-fee | mean edge after fee |
| --- | --- | --- | --- | --- | --- |
| H4_hist_F1 | 0.0 | 0 | n/a | n/a | n/a |
| H4_hist_F1 | 0.035 | 0 | n/a | n/a | n/a |
| H4_hist_F1 | 0.07 | 0 | n/a | n/a | n/a |
| H4_hist_F1 | 0.1 | 0 | n/a | n/a | n/a |
| H4_hist_F1 | 0.15 | 0 | n/a | n/a | n/a |
| H4_hist_F1 | 0.2 | 0 | n/a | n/a | n/a |
| H4_F3 | 0.0 | 7534 | -0.32% | -0.32% | 0.02177 |
| H4_F3 | 0.035 | 4792 | -0.14% | -1.40% | 0.01511 |
| H4_F3 | 0.07 | 1681 | -1.00% | -2.14% | 0.01354 |
| H4_F3 | 0.1 | 217 | -1.62% | -2.71% | 0.01120 |
| H4_F3 | 0.15 | 0 | n/a | n/a | n/a |
| H4_F3 | 0.2 | 0 | n/a | n/a | n/a |

The fee frontier tests the E5 claim that double-digit fees erase edges: selected legs are chosen with the fee-aware edge threshold at each rate. No rate yields a positive executable post-fee edge in F1/F2 or F3.

## 6. H3 RFQ/SGP line-shopping audit (fail-closed)
- `{"status": "NOT_TESTABLE_FAIL_CLOSED", "rfq_quotes_total": 272, "multi_quote_rfqs": 198, "multi_quote_median_dispersion_max_minus_median_over_median": 0.8538857542151721, "multi_quote_dispersion_p90": 6.271301247771836, "lpe_rfqs": 202, "lpe_legs": 8083, "lpe_legs_joined_to_results_jsonl": 0, "lpe_fully_resolved_rfqs": 0, "lpe_resolved_Y_counts": {"0.0": 127, "nan": 73, "1.0": 2}, "f1_f2_multi_season_rfq": false, "f3_rfq_specific_et_dates_settled": 0, "reason": "0 legs of lpe_rfq_dataset/rfq_quotes join results.jsonl; only 2 RFQs have Y=1; most RFQs have 16-68 legs (not 2-3-leg SGPs); no multi-season RFQ history. Fail-closed NO EDGE / not promotable."}`

## 7. Dual-baseline verdict and strongest counterargument
- Dual-baseline: B1_market_close (real-vig fair) on F1/F2 and Kalshi mid/ask on F3. No hypothesis strictly beats BOTH baselines in both F1 and F2 with BH/Holm q<=0.05 and positive post-fee ROI. H1/H2 fail closed because F3 has 0 settled NFL props; H3 is not testable (0 settled RFQ leg joins); H4/H5 have F3 real-ask data (17 ET dates, 13,982 tickers) but no F1/F2+F3 dual pass.
- Strongest counterargument tested: H1's inverse game-script claim (weak corr ~0, no OOS Brier/LL improvement); H4's double-digit fee stress (even 0% fee gross ROI is negative on selected trades); H5's momentum/overreaction (fixed rules do not beat Kalshi mid/ask; volatility quartiles show no meaningful residual edge).
- Fail-closed: no arm passes the global BH/Holm gate and clustered positive CIs; verdict is NO EDGE.

## 8. Frozen evaluator and blind recompute
- Primary F3 panel: F3_NBA_H4_PLATT_FEE_AWARE (NBA props, n=13982); frozen metrics={"brier": 0.13532299086937233, "brier_market": 0.13498547239307682, "brier_model": 0.13532299086937233, "brier_skill_vs_market": -0.002500405934889427, "hit_rate": 0.3981547704191103, "log_loss": 0.433806591465618, "n": 13982, "p_value_roi_post_fee_le0": 0.999000499750125, "roi_post_fee": -0.0374032885983212}; blind result=REPRO_OK_NO_EDGE.
- Temp per-row prediction dumps were deleted after evaluation per disk hygiene (verdict is not EDGE/DEPLOYABLE FIX; no raw preds retained).

## 9. Artifacts and guardrails
- Script: `research/freebuff_runs/fbq745_podcast_alpha_batch_d20007492d957119_quant_hypothesis_extraction_and_wf.py`
- Metrics JSON: `research/freebuff_runs/fbq745_podcast_alpha_batch_d20007492d957119_quant_hypothesis_extraction_and_wf.json`
- Report: `research/freebuff_runs/fbq745_podcast_alpha_batch_d20007492d957119_quant_hypothesis_extraction_and_wf.md`
- Read-only derived parquet/json/jsonl inputs only; zero SQLite files opened/written; zero live wiring/APIs/bets/secrets; no git commit/push. All new files under research/freebuff_runs/.

