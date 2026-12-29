# FBQ-698 — Podcast Alpha Batch 2/6: Analytics/Film Scheme & Play-Type Matchup Features

Generated: 2026-12-26T12:21:58Z | Verdict: **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False) | B=500 clustered bootstrap

Research only. Zero live wiring, zero bets/API/secrets; no SQLite opened (derived parquet/jsonl/gz only). CoS-064 guardrails: real-vig consensus_main only (0 `translated_main_fair` rows), ET `game_date_pt` joins, full F3 audit, no maker claim.

## 1. Deliverable: corpus mining
- Assigned batch `category == analytics_film`: **78 episodes / 752,924 words**, shows: Dunc'd On (Nate Duncan) (8), Pro Football Focus (8), Thinking Basketball (7), Thinking Basketball (podcast feed) (7), Reception Perception (Matt Harmon) (7), The Athletic Football Show (7), Establish The Run (6), The Hockey PDOcast (6), The Hockey PDOcast (podscripts) (6), Effectively Wild (podscripts) (5), The Athletic Football Show (podscripts) (5), The Sota Pod (4)
- Scheme/matchup passages extracted across **72** episodes; theme occurrences: man_zone_wr=112, nba_pnr_coverage=352, scheme_playtype=179, yprr_target_share=114, nhl_goalie_pp=222.
- Idea ledger: `research/discovery/podcast_alpha/freebuff_extracts/fbq698_podcast_analytics_scheme_matchup_extraction.jsonl` — **25** ideas; status counts: TESTED-NO-EDGE=10, NOT-TESTABLE-YET=15.
- Every ledger row has episode_id, URL, show, claim paraphrase, quote passage, feature definition, test status, and metrics or missing-data reason.

## 2. Testable scheme features
### 2a. NFL player man/zone splits × opponent coverage rate (primary)
- Data: nflverse participation 2023-2025 (`MAN_COVERAGE`/`ZONE_COVERAGE`) joined to PBP targets and offense_players; clean panel `fs_nfl_contracts_features_clean.parquet` (30264 rows after spread<=0.05, seasons {'2023': 9299, '2024': 10165, '2025': 10800}).
- Features: strictly prior-8 player games man/zone target share and YPRR proxy, prior-6 opponent man/zone rate; coverage=0.999, mean man target-share edge=0.0083.
- Expanding walk-forward OOS: F1 train 2023 -> test 2024; F2 train 2023-24 -> test 2025. Baseline = B1_market_close (real-vig consensus_main `market_p`); clustered bootstrap gid/date CIs; BH across all formal cells.

| Variant | Market | Fold | n | dBrier vs B1 | CI_gid | dBrier_p | dLogLoss | q_BH |
|---|---|---|---:|---:|---|---:|---:|---:|
| V1_role | player_reception_yds | F1 | 6735 | 0.00022 | [-0.0014563108161371886, 0.0021089683251069844] | 0.800 | 0.00035 | 0.952 |
| V2_mz_main | player_reception_yds | F1 | 6735 | 0.00017 | [-0.0011001591449800554, 0.0013461875446616476] | 0.824 | 0.00030 | 0.952 |
| V3_mz_inter | player_reception_yds | F1 | 6735 | 0.00024 | [-0.0011986162309692656, 0.0015000171816609877] | 0.792 | 0.00041 | 0.952 |
| V5_mz_full | player_reception_yds | F1 | 6735 | 0.00064 | [-0.0014298500456894321, 0.002626185154961036] | 0.600 | 0.00125 | 0.952 |
| V1_role | player_receptions | F1 | 3430 | 0.00156 | [-8.254164215675585e-05, 0.0033519279718509606] | 0.068 | 0.00324 | 0.422 |
| V2_mz_main | player_receptions | F1 | 3430 | 0.00120 | [-0.00019868528369350726, 0.00250020203621572] | 0.080 | 0.00257 | 0.422 |
| V3_mz_inter | player_receptions | F1 | 3430 | 0.00137 | [8.077943060390435e-05, 0.0026772069460399422] | 0.036 | 0.00294 | 0.422 |
| V5_mz_full | player_receptions | F1 | 3430 | 0.00097 | [-0.0009609324092668992, 0.003094355638392311] | 0.252 | 0.00206 | 0.693 |
| V1_role | player_reception_yds | F2 | 7824 | 0.00050 | [-0.0009155499880142075, 0.0018999981784667767] | 0.496 | 0.00099 | 0.952 |
| V2_mz_main | player_reception_yds | F2 | 7824 | 0.00009 | [-0.0007456735836468854, 0.000856268613073694] | 0.896 | 0.00017 | 0.952 |
| V3_mz_inter | player_reception_yds | F2 | 7824 | 0.00075 | [-4.0361601656767534e-05, 0.0015558256366968507] | 0.076 | 0.00150 | 0.422 |
| V5_mz_full | player_reception_yds | F2 | 7824 | 0.00034 | [-0.0015711678813141695, 0.002034111429454346] | 0.652 | 0.00069 | 0.952 |
| V1_role | player_receptions | F2 | 2976 | -0.00006 | [-0.0013966168788103596, 0.0012776561967230342] | 0.908 | -0.00014 | 0.952 |
| V2_mz_main | player_receptions | F2 | 2976 | 0.00100 | [0.00014916603585620668, 0.001904288071978789] | 0.020 | 0.00203 | 0.320 |
| V3_mz_inter | player_receptions | F2 | 2976 | 0.00048 | [-5.254876408393812e-05, 0.0010000388590149863] | 0.076 | 0.00097 | 0.422 |
| V5_mz_full | player_receptions | F2 | 2976 | 0.00121 | [-0.0006150343195223544, 0.003061606220252167] | 0.212 | 0.00243 | 0.672 |

- No NFL variant beats B1 on both F1 and F2 for either market: `nfl_hist_passing_variants=[]`. Best cells are near zero or negative only in one fold (not robust).
- NFL F3: derived 2026 Kalshi rows=3725, settled=0, dates=5 (2026-12-24..28); quote_time_log + results.jsonl NFL props=0 (series KXNFLSPREAD/TOTAL/GAME only). F3 NFL gate fails; no ROI claim.

### 2b. NHL opponent backup goalie × B2B (goalie/PP context)
- Data: `fs_nhl_contracts_features.parquet` (14150 rows after spread<=0.05; opp_backup rate=0.332; b2b_backup rate=0.087); F3 `KXNHLPTS` real asks via quote_time_log ET date + results.jsonl + team_goalie_flags cache.

| Variant | Market | Fold | n | dBrier vs market | CI_gid | dBrier_p | dLogLoss | q_BH |
|---|---|---|---:|---:|---|---:|---:|---:|
| N1_goalie | player_points | F1 | 1393 | 0.00060 | [-0.0023916038360549197, 0.00363646121161976] | 0.656 | 0.00148 | 0.952 |
| N2_goalie_role | player_points | F1 | 1393 | 0.00089 | [-0.0021021729904459217, 0.0043910735049918406] | 0.556 | 0.00226 | 0.952 |
| N4_b2b_backup_only | player_points | F1 | 1507 | 0.00105 | [-0.0011438470135570664, 0.003107540887059077] | 0.356 | 0.00218 | 0.768 |
| N5_role | player_points | F1 | 1507 | 0.00116 | [-0.000969987880617566, 0.0035711756945080403] | 0.324 | 0.00250 | 0.768 |
| N1_goalie | player_shots_on_goal | F1 | 1387 | -0.00011 | [-0.002122923572242883, 0.0018384973438188125] | 0.904 | -0.00018 | 0.952 |
| N2_goalie_role | player_shots_on_goal | F1 | 1387 | 0.00157 | [-0.0012335209452758364, 0.004308831031695882] | 0.224 | 0.00341 | 0.672 |
| N4_b2b_backup_only | player_shots_on_goal | F1 | 1525 | -0.00098 | [-0.002344195281527595, 0.00048548997390830727] | 0.176 | -0.00196 | 0.672 |
| N5_role | player_shots_on_goal | F1 | 1525 | 0.00074 | [-0.000990736328997689, 0.002563411243699616] | 0.340 | 0.00161 | 0.768 |
| N1_goalie | player_points | F2 | 1453 | 0.00012 | [-0.0025319389108159488, 0.002951015325807952] | 0.996 | 0.00019 | 0.996 |
| N2_goalie_role | player_points | F2 | 1453 | 0.00133 | [-0.0017198267966853156, 0.004216533979719262] | 0.368 | 0.00258 | 0.768 |
| N4_b2b_backup_only | player_points | F2 | 1566 | -0.00145 | [-0.0025388257112488747, -0.00037306783127225284] | 0.008 | -0.00309 | 0.192 |
| N5_role | player_points | F2 | 1566 | 0.00014 | [-0.0017416932915999908, 0.0018612197977208697] | 0.840 | 0.00006 | 0.952 |
| N1_goalie | player_shots_on_goal | F2 | 1412 | 0.00069 | [-0.002752003444766806, 0.0037061840670502156] | 0.704 | 0.00156 | 0.952 |
| N2_goalie_role | player_shots_on_goal | F2 | 1412 | 0.00114 | [-0.002699457039887699, 0.004042562913846134] | 0.524 | 0.00247 | 0.952 |
| N4_b2b_backup_only | player_shots_on_goal | F2 | 1526 | -0.00051 | [-0.001809962610415972, 0.0008502770035015856] | 0.456 | -0.00107 | 0.912 |
| N5_role | player_shots_on_goal | F2 | 1526 | 0.00029 | [-0.0010464473437539167, 0.0019160739711973009] | 0.704 | 0.00053 | 0.952 |

- F3 KXNHLPTS: quote_time_log pregame dates=16, valid legs=10531, settled valid legs=4195, settled ET dates=14 (<15 gate); model dBrier vs Kalshi mid=0.00034 (p_date=0.0).
- F3 target ROI (net exact ceil fee): b2b_backup_yes: n=86, dates=8, ROI=-0.1654754818908458; opp_backup_yes: n=377, dates=14, ROI=-0.11944780524151566; b2b_backup_no: n=112, dates=8, ROI=-0.044435163991881944; all_yes: n=841, dates=14, ROI=-0.10755005268648808

### 2c. NBA PnR coverages (drop/switch/ICE/hedge)
- NOT-TESTABLE-YET. True coverage labels require Synergy/Second Spectrum tracking; `data/raw/nba_tracking` contains only: ['ARCHIVED_TO_DRIVE.md'].
- Existing local proxy columns from `nba_tactical_features.parquet` (79105 rows) are box/PBP-based only (9 `tb_nba_opp_*` columns); true PnR ball-handler vs coverage-type matchups are missing.

## 3. F3 & guardrail audit
- Global Dec-2026 F3 coverage: quote_time_log files=520, pregame rows=3012304, unique legs=66491, ET dates=24 (2026-12-03..2026-12-26); results.jsonl rows=31540 / settled dates=24.
- Full F3 coverage gate (15+ ET dates, 23k+ legs) = **True**; Nov 28-29 excluded; no UTC date slicing; `translated_main_fair` rows used = 0; historical Kalshi mid unavailable -> F1/F2 dual-baseline gate not satisfiable (reported).
- Maker claim: none; maker_fill_simulator not invoked. No live wiring/bets/APIs/secrets/tracked edits.

## 4. Pass/fail gate
- EDGE=False, DEPLOYABLE_FIX=False -> **NO EDGE**. Neither NFL player man/zone interactions nor NHL backup/B2B goalie context beats the real-vig B1 baseline across F1 and F2 with clustered CI and BH q<=0.05, and F3 real-ask net-of-fee ROI target cells are negative / unavailable.
- Frozen evaluator: ran=True, n=20965, brier_model=0.24528492997954793, brier_market=0.2448587190489699, BSS=-0.0017406402035975432; blind_recompute=REPRO_OK_NO_EDGE. Intermediates deleted.

## 5. Artifacts
- Script: `research/freebuff_runs/fbq698_podcast_analytics_scheme_matchup_extraction.py`
- Metrics: `research/freebuff_runs/fbq698_podcast_analytics_scheme_matchup_extraction.json`
- Report: `research/freebuff_runs/fbq698_podcast_analytics_scheme_matchup_extraction.md`
- Idea ledger: `research/discovery/podcast_alpha/freebuff_extracts/fbq698_podcast_analytics_scheme_matchup_extraction.jsonl`
- 5-line verified summary appended to `research/freebuff_runs/MASTER_FINDINGS.md`.
