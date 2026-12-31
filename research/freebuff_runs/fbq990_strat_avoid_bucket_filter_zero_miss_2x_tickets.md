# FBQ-990: Do the GB-200 robust AVOID buckets raise zero-miss on ~2x tickets when stripped from every sport?

Generated: 2026-12-31T04:17:38.141176+00:00. Research only; no bets, no trading APIs, no live changes, no SQLite, no maker-ROI claim, no synthetic-ask ROI claim.

## Verdict and strongest counterargument

- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False). Confidence: moderate-high for NO EDGE on the primary 2026-27 discovery panel and F3 Dec-2026 check; moderate for holdout because the primary 85-95c extract has zero rows >= 2026-12-28 and the supplemental F3 holdout is only 2 ET dates / 5 tickets; multi-season real Kalshi 85-95c history is limited to NCAAB 2025-26 -> 2026-27.
- **Strongest counterargument first:** The market may already price these signals; exact Kalshi taker fees and bid-ask spread may exceed any remaining advantage; Blaine's selected legs are selection-biased toward high-ask favorites; the primary 85-95c extract has zero rows >= 2026-12-28.
- **Primary paired 2026-27 Kalshi 85-95c test:** n=191 paired sport-date tickets over 128 ET dates; unfiltered zero-miss 44.59% vs filtered 43.46%; paired zero-miss diff +1.05pp (date CI [-0.0573221409574468 , 0.07866559127822886], game CI [-0.05759162303664921 , 0.07853403141361257]), p_one=0.4102948525737131.
- **Fee-adjusted EV per $1:** unfiltered -0.0895 vs filtered -0.1323; paired EV diff -0.0249 (date CI [-0.1666277215587987, 0.11143220074585158], game CI [-0.15811455223941598, 0.10558258144882356]), p_one=0.6381809095452274.
- **Median payout (gross product 1/ask):** unfiltered 2.254x vs filtered 2.202x; equal-or-higher median payout condition met: **False**.
- **Season folds:** 3/6 evaluable folds positive on zero-miss; 3/6 positive on fee-adjusted EV. F3 Design B paired d_zm=-0.10344827586206896, d_ev=-0.24302976014460498.
- **Price-matched placebo:** actual zero-miss diff +1.05pp vs placebo mean +2.44pp (95th pct +6.28pp), p_filtered_gt_placebo=0.7761194029850746; EV placebo p=0.8159203980099502.

## Data, coverage and guardrails

- **Primary panel:** `research/gb200_zero_miss/inputs/kalshi_legs_85_95.csv.gz`, rows=50022 over 234 ET dates (2025-11-03..2026-12-26); sports {'NBA': 13615, 'NCAAB': 17478, 'NCAAF': 10816, 'NFL': 5910, 'NHL': 2203}; real Kalshi bid/ask, unique ticker-side=50022, quote_minutes_before_start min=0.42 (negative rows=0); outcome_hit rate=0.8874; translated_main_fair used=0.
- **Primary pool width/avoid:** width>5c rows=6439; AVOID-row share=0.6593; Primary extract holdout rows >= 2026-12-28: **0**.
- **F3 panel:** quote_time_log snapshots <= 2026-12-31T04:00Z (653 files) + results.jsonl; ET date from game_start_utc -> America/New_York; settled dedup legs=71813 over 22 ET dates; 85-95c band legs=15241 over 22 dates; coverage gate (>=15 dates, >=23k legs) = **True**.
- **Guardrails:** exact ceil taker fee ceil(0.07*p*(1-p)*100)/100; translated_main_fair used=0; no SQLite opened; ET slate dates only (UTC converted to ET, never sliced); DNP/void excluded; no maker-ROI claim; no same-game/executable combo ROI claim; product-of-asks ticket payout is a diagnostic proxy, not an executable Kalshi RFQ quote.
- **Holiday holdout exclusion:** 2026-11-28/29 never used for fitting (rule frozen from parent; no model fitted on outcome dates).

## Primary ticket test details

Deterministic ticket per (sport, ET slate date): candidates with 0.85 <= ask <= 0.95; one bottom-ask leg per game (lowest ask, tie-break ticker/side); require >=5 distinct games; select K=5 bottom-ask legs among distinct games. Unfiltered vs AVOID-filtered (exclude width>0.05 OR stat_family Total OR side yes OR 0.89<=ask<=0.91). Paired on sport-date when both arms form a ticket.

| Arm | Tickets | Dates | Zero-miss | Median payout | Mean EV/$1 |
|---|---:|---:|---:|---:|---:|
| Unfiltered | 231 | 161 | 44.59% | 2.228x | -0.0895 |
| AVOID-filtered | 191 | 128 | 43.46% | 2.202x | -0.1323 |

Per-sport paired results:

| Sport | Paired n | Zero-miss u | Zero-miss f | d_zm pp | d_ev | Median payout u/f |
|---|---:|---:|---:|---:|---:|---:|
| NBA | 39 | 33.33% | 35.90% | +2.56 | +0.0432 | 2.254/2.254 |
| NCAAB | 99 | 40.40% | 45.45% | +5.05 | +0.0360 | 2.228/2.078 |
| NCAAF | 20 | 55.00% | 40.00% | -15.00 | -0.3297 | 2.254/2.241 |
| NFL | 9 | 66.67% | 33.33% | -33.33 | -0.7188 | 2.254/2.254 |
| NHL | 24 | 45.83% | 54.17% | +8.33 | +0.1276 | 2.228/2.164 |

**G1-strict width<=0.05 sensitivity:** unfiltered n=220, filtered n=191, paired n=191; zero-miss diff -0.020942408376963352, EV diff -0.07847068528952415; median payout u/f 2.2537480887159766/2.2016400677356587.

Full-season folds:

| Fold | Paired n | Dates | ZM u | ZM f | d_zm pp | EV u | EV f | d_ev | Payout u/f |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NCAAB_2025-26 | 54 | 54 | 35.19% | 51.85% | +16.67 | -0.3063 | -0.0679 | +0.2383 | 2.079/1.869 |
| NCAAB_2026-27 | 45 | 45 | 46.67% | 37.78% | -8.89 | +0.0053 | -0.2014 | -0.2068 | 2.254/2.254 |
| NBA_2026-27 | 39 | 39 | 33.33% | 35.90% | +2.56 | -0.2836 | -0.2404 | +0.0432 | 2.254/2.254 |
| NCAAF_2026-27 | 20 | 20 | 55.00% | 40.00% | -15.00 | +0.1723 | -0.1574 | -0.3297 | 2.254/2.241 |
| NFL_2026-27 | 9 | 9 | 66.67% | 33.33% | -33.33 | +0.4377 | -0.2812 | -0.7188 | 2.254/2.254 |
| NHL_2026-27 | 24 | 24 | 45.83% | 54.17% | +8.33 | -0.0224 | +0.1052 | +0.1276 | 2.228/2.164 |

## AVOID bucket replication by sport (leg-level)

Gap = hit - mean real ask in probability points (pp); negative = AVOID direction. Every bucket-sport cell is in the global BH/Holm ledger.

| Bucket | Sport | n | Hit | Ask | Gap pp | Date CI pp | Game CI pp | p_one_lower | Folds negative/evaluable |
|---|---|---:|---:|---:|---:|---|---|---:|---:|
| width>5c | NBA | 403 | 89.58% | 90.17% | -0.59 | [-2.853189134256208, 1.8428618535230787] | [-3.5169861460012766, 2.3757870786516837] | 0.2966 | 2/3 |
| width>5c | NCAAB | 3235 | 86.52% | 90.87% | -4.35 | [-6.348218860787111, -2.64230352980353] | [-5.7646979755390095, -2.830852248845649] | 4.82e-05 | 4/4 |
| width>5c | NCAAF | 2771 | 83.94% | 90.74% | -6.80 | [-8.171281046792474, -5.448230390697866] | [-8.378878160714065, -5.269033620709528] | 1.369e-08 | 4/4 |
| width>5c | NFL | 19 | 94.74% | 89.26% | +5.47 | [0.12666666666666626, 13.00931818181818] | [-0.6861111111111117, 12.034999999999997] | 0.8874 | 0/0 |
| width>5c | NHL | 11 | 81.82% | 90.27% | -8.45 | [-41.13888888888887, 8.75] | [-39.24999999999999, 9.22531512605042] | 0.2252 | 0/0 |
| Totals | NBA | 4164 | 89.75% | 90.70% | -0.96 | [-2.9893694271080404, 0.6775619339608964] | [-2.7621235782024467, 0.8943998562529946] | 0.1603 | 3/3 |
| Totals | NCAAB | 9818 | 88.60% | 90.58% | -1.97 | [-3.0222746731689862, -1.0314967421740981] | [-2.860180392992617, -1.1234161863545307] | 0.0002922 | 4/4 |
| Totals | NCAAF | 4353 | 86.24% | 90.09% | -3.85 | [-4.98555960910562, -2.7577510427819187] | [-5.1590023357733825, -2.4691933041963416] | 5.809e-09 | 4/4 |
| Totals | NFL | 203 | 90.64% | 90.78% | -0.14 | [-4.150615029156123, 6.183881900341961] | [-6.186239495798319, 5.283779968297998] | 0.4699 | 2/2 |
| Totals | NHL | 824 | 88.96% | 89.75% | -0.79 | [-2.63534014204499, 1.2428447678447652] | [-2.777278774404882, 1.2063719512195106] | 0.2064 | 2/3 |
| side=yes | NBA | 4140 | 88.94% | 90.15% | -1.22 | [-3.3658766762936345, 0.4234724659023012] | [-2.8510155391655747, 0.28427210353581556] | 0.1066 | 3/3 |
| side=yes | NCAAB | 7067 | 88.65% | 90.66% | -2.00 | [-3.311619690849533, -0.7788790942781145] | [-3.0884290398062153, -0.8045466729661024] | 0.001259 | 4/4 |
| side=yes | NCAAF | 2758 | 85.61% | 90.06% | -4.46 | [-6.131359702647685, -2.4932883241049195] | [-6.552864506806431, -2.6383520742823077] | 2.805e-06 | 4/4 |
| side=yes | NFL | 672 | 90.48% | 88.45% | +2.03 | [-0.3150786766946014, 4.201974163717559] | [-0.44502651235427315, 4.5489118430455395] | 0.949 | 0/4 |
| side=yes | NHL | 403 | 87.84% | 88.16% | -0.32 | [-3.589405787128748, 2.8834265259197323] | [-3.7233930683554286, 2.8175840709603337] | 0.4292 | 2/3 |
| ask 0.89-0.91 | NBA | 3715 | 88.91% | 90.03% | -1.12 | [-2.468968578977168, -0.00395293329353262] | [-2.28334412380383, -0.07551608611928973] | 0.03228 | 3/3 |
| ask 0.89-0.91 | NCAAB | 4491 | 88.15% | 90.03% | -1.87 | [-2.7629215556927935, -0.9863222287339556] | [-2.984515370163438, -0.922132267699571] | 3.209e-05 | 4/4 |
| ask 0.89-0.91 | NCAAF | 2859 | 86.36% | 90.02% | -3.66 | [-5.11005566073911, -1.9762987677311117] | [-5.116292808017149, -2.1033606502005053] | 2.582e-05 | 4/4 |
| ask 0.89-0.91 | NFL | 1516 | 90.04% | 90.07% | -0.03 | [-1.7652512011457102, 1.5669088255028747] | [-1.6239275881078727, 1.489559804860156] | 0.4864 | 3/4 |
| ask 0.89-0.91 | NHL | 620 | 89.68% | 90.00% | -0.32 | [-3.3516444411807926, 2.360016823161186] | [-3.2144501497646574, 2.2234786038997605] | 0.4095 | 2/3 |

## F3 Dec-2026 secondary execution check

Canonical FBQ-911 Design B folds; train/test windows frozen. Panel build uses quote_time_log+results (full 15+ date Dec-2026 coverage gate = True). No fitting on Nov 28-29, 2026.

- Design B pooled paired tickets: n=29 over 16 ET dates; zero-miss u=58.62% vs f=48.28%, d_zm=-10.34pp (date CI [-0.28, 0.034482758620689655], game CI [-0.2413793103448276, 0.034482758620689655], p_one=0.9441).
- Design B EV/$1: u=+0.2634 vs f=+0.0203; d_ev=-0.2430 (date CI [-0.587751450910108, 0.04585007694157817], game CI [-0.5391223205395238, 0.04666647041387476], p_one=0.956); median payout u/f=2.254/2.254x.

| F3 Fold | Test dates | Paired n | ZM u | ZM f | d_zm pp | EV u | EV f | d_ev |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 2026-12-07..2026-12-13 | 13 | 46.15% | 46.15% | +0.00 | -0.0065 | -0.0455 | -0.0390 |
| 2 | 2026-12-14..2026-12-19 | 6 | 66.67% | 50.00% | -16.67 | +0.4377 | +0.0783 | -0.3594 |
| 3 | 2026-12-21..2026-12-27 | 10 | 70.00% | 50.00% | -20.00 | +0.5096 | +0.0711 | -0.4384 |

F3 AVOID bucket replication by sport (leg-level, settled 85-95c band; sports with settled band rows: ['NBA', 'NCAAB', 'NHL']; NFL had 0 settled band rows so no NFL F3 bucket cells):

| Bucket | Sport | n | Dates | Hit | Ask | Gap pp | Date CI pp | p_one_lower |
|---|---|---:|---:|---:|---:|---:|---|---:|
| width>5c | NBA | 466 | 19 | 88.63% | 90.10% | -1.47 | [-4.15, 1.20] | 0.1498 |
| width>5c | NCAAB | 255 | 18 | 88.24% | 90.63% | -2.40 | [-7.58, 2.72] | 0.1903 |
| width>5c | NHL | 11 | 4 | 81.82% | 90.27% | -8.45 | [-33.56, 8.75] | 0.2252 |
| Totals | NBA | 0 | — | — | — | — | — | — |
| Totals | NCAAB | 3746 | 19 | 89.19% | 90.51% | -1.32 | [-2.60, 0.22] | 0.03342 |
| Totals | NHL | 0 | — | — | — | — | — | — |
| side=yes | NBA | 2652 | 21 | 89.52% | 89.62% | -0.10 | [-1.13, 1.29] | 0.4359 |
| side=yes | NCAAB | 2350 | 19 | 89.49% | 90.59% | -1.10 | [-3.06, 0.91] | 0.1466 |
| side=yes | NHL | 1 | 1 | 100.00% | 86.00% | +14.00 | [14.00, 14.00] | NA |
| ask 0.89-0.91 | NBA | 2400 | 21 | 89.58% | 90.01% | -0.43 | [-1.45, 0.84] | 0.2243 |
| ask 0.89-0.91 | NCAAB | 1566 | 19 | 88.06% | 90.05% | -1.99 | [-3.05, -0.62] | 0.002091 |
| ask 0.89-0.91 | NHL | 428 | 18 | 89.02% | 90.07% | -1.05 | [-5.02, 2.34] | 0.3034 |

- F3 fold-train-only L2 logistic model vs Kalshi mid on Design B test dates: n=10973 rows / 16 dates; Brier delta model-mid +0.0009 (date CI [7.107859277619078e-05, 0.0016278077147047346], p_less=0.97); log-loss delta +0.0038 (date CI [0.0006341919984235204, 0.007202469898065959], p_less=0.9708). B1_market_close: NOT archived (unavailable).

## Historical multi-season and fixed-split check

- **NCAAB book_game_contract 2024-25 (real-vig book contract, ask!=fair; width unavailable):** ticket unfiltered n=74, filtered n=0, paired n=0; bucket cells: Totals n=0 gap=None; side=yes n=944 gap=-2.71; ask 0.89-0.91 n=196 gap=-1.68.
- **NCAAB book_game_contract 2025-26 (real-vig book contract, ask!=fair; width unavailable):** ticket unfiltered n=79, filtered n=0, paired n=0; bucket cells: Totals n=0 gap=None; side=yes n=939 gap=-1.58; ask 0.89-0.91 n=194 gap=-2.13.
- **NBA consensus_main 2023-24..2025-26 coverage:** not evaluable for 85-95c ticket buckets: too few high-ask rows and no Total market / no Kalshi bid-ask width; rows in 0.85-0.95=16, rows in 0.89-0.91=0.
- **NFL/NHL book_contract coverage:** rows in 0.85-0.95=934, by season={'2023-24': 905, '2024-25': 26, '2025-26': 3}; concentrated in 2023-24; later seasons too thin for multi-season folds.
- **2026-27 transfer:** frozen rule evaluated on primary Kalshi 2026-27 panel (above); no fitting on 2026-11-28/29.

## Holdout scoring (frozen once)

- Primary 85-95c extract holdout rows >= 2026-12-28: **0** (cannot score primary holdout).
- F3 quote-panel holdout (>= 2026-12-28): paired n=5 over 2 ET dates (['2026-12-28', '2026-12-29']); zero-miss u=80.00% vs f=80.00%; median payout u/f=2.254/2.228; d_zm=0.0; n<50/dates<15 -> cannot confirm EDGE.
- Selected real legs holdout (`real_distinct_legs.parquet` is_holdout=1, selection bias, fill price not ask): n=663, dates=2, hit=89.44%, price mean=89.40c. Bucket checks: Totals n=206 gap=1.14pp p=0.6335; side=yes n=395 gap=2.24pp p=0.7779; price 0.89-0.91 n=192 gap=0.31pp p=0.7582.
- Selected real ticket legs export holdout ET>=2026-12-28 (selection bias, fill price not ask): rows=3524, settled=3373, hit=91.22%. Bucket checks: Totals n=1005 gap=-2.44pp p=0.0581; side=yes n=2018 gap=1.59pp p=0.8431; fill 0.89-0.91 n=1102 gap=2.62pp p=0.8433.

## Mandatory autonomous feature discovery

Invented and strictly WF-tested 15 candidate variables (PBP + locally verified DuckDB-derived feature_mart tables); all finite p-values included in global BH/Holm. Sources and verified columns are recorded in JSON.

| Candidate | Category | Panel | Matched legs | OOS rows/dates | WF estimate pp | Date CI pp | Game CI pp | p_one_greater |
|---|---|---|---:|---|---:|---|---|---:|
| pbp_nfl_team_pass_oe_prior | coach/play-calling scheme | kalshi_nfl_85_95_matched_pbp | 4772 | 3843/24 | -1.4976863943029508 | [-4.077192918196272, 1.4188320156636702] | [-4.079494124506091, 1.3970569721093986] | 0.8363273453093812 |
| pbp_nfl_route_proxy_prior | opportunity/role | kalshi_nfl_85_95_matched_pbp | 4585 | 3697/24 | 0.2422386116221816 | [-2.2907447787290915, 2.9072841479031366] | [-1.8466893431514728, 2.6688381568604] | 0.3932135728542914 |
| pbp_nfl_adot_prior | scheme/shot-diet geometry | kalshi_nfl_85_95_matched_pbp | 3797 | 3067/24 | -0.8650404947850201 | [-2.9433009519606843, 1.072327757287458] | [-3.199524831982268, 1.7606957100645315] | 0.8143712574850299 |
| pbp_nfl_redzone_share_prior | opportunity quality | kalshi_nfl_85_95_matched_pbp | 4450 | 3591/23 | -0.0772306986220097 | [-3.8628627093649683, 2.8369262398104986] | [-3.107386954855547, 3.381621879428313] | 0.530938123752495 |
| pbp_nfl_snap_share_prior | rotation/physicality | kalshi_nfl_85_95_matched_pbp | 4772 | 3843/24 | -1.2945831222691453 | [-5.164024647566938, 1.6268380811513197] | [-3.9470000826829708, 1.5834516696557166] | 0.7944111776447106 |
| pbp_nfl_yac_per_rec_prior | hidden luck/YAC | kalshi_nfl_85_95_matched_pbp | 3555 | 2874/24 | -0.8001558386430411 | [-3.504266502236845, 1.9870718720090323] | [-3.621946430388401, 2.136841199369813] | 0.688622754491018 |
| pbp_nfl_rest_days_prior | schedule/fatigue | kalshi_nfl_85_95_matched_pbp | 4755 | 3843/24 | 0.6751383922010483 | [-2.2510687649920182, 3.341919615841813] | [-2.328614741556845, 4.078708992891366] | 0.31736526946107785 |
| pbp_nba_q1_minute_share_prior | coach/rotation microstructure | kalshi_nba_85_95_matched_pbp | 1395 | 1026/2 | -0.6180897646414888 | [-0.7041529092376542, 0.010364963503649467] | [-4.991102101954846, 3.1895144618383733] | 0.7385229540918163 |
| pbp_nba_usage_per_min_prior | opportunity quality | kalshi_nba_85_95_matched_pbp | 1395 | 1026/2 | -0.9610206524423841 | [-3.7102172636523787, 0.3264818075117366] | [-3.79007066055814, 1.8472387254281357] | 0.7425149700598802 |
| pbp_nba_three_rate_prior | scheme/shot-diet geometry | kalshi_nba_85_95_matched_pbp | 1389 | 1022/2 | -1.2371724137931035 | [-3.4920143495994886, -0.24905665950392467] | [-5.768753215486604, 2.539569174125917] | 1.0 |
| pbp_nba_stint_length_prior | rotation microstructure | kalshi_nba_85_95_matched_pbp | 1395 | 1026/2 | 1.4431162799550787 | [0.8661531690140846, 2.9919653291780284] | [-2.101037596690721, 5.163732228848634] | 0.001996007984031936 |
| duckdb_nba_mkt_vig_latest | market microstructure | nba_consensus_main_2023_24_2025_26_matched_prop_lines | 73733 | 49082/323 | -0.1325392769529983 | [-1.0299263312545779, 0.8206543306582169] | [-1.0370531600263537, 0.7348380049992385] | 0.6127744510978044 |
| duckdb_nba_mkt_book_disagreement | market microstructure/information | nba_consensus_main_2023_24_2025_26_matched_prop_lines | 67213 | 44848/323 | 0.5136347005506408 | [-0.5471676505090135, 1.589672462613927] | [-0.4558088195956585, 1.4777300438277507] | 0.15768463073852296 |
| duckdb_nba_mkt_n_books | market microstructure/liquidity | nba_consensus_main_2023_24_2025_26_matched_prop_lines | 73733 | 49082/323 | -0.09995767504987693 | [-1.1596567396802335, 0.8649989131537325] | [-1.226558944900989, 0.9048675027369057] | 0.5868263473053892 |
| duckdb_nba_mkt_hours_before_commence | market microstructure/timing | nba_consensus_main_2023_24_2025_26_matched_prop_lines | 73733 | 49082/323 | 0.29300101337216694 | [-0.61081251132789, 1.1273976969126414] | [-0.6710240842012705, 1.2473167397075517] | 0.25948103792415167 |

## Multiplicity

- Global ledger: 99 cells, 94 finite p-values, 5 not evaluable; BH q<=0.05: **11**, Holm<=0.05: **7**, min BH q=5.460904924290389e-07.
- Families: {'bucket_sport_primary_kalshi_85_95': 20, 'feature_discovery': 15, 'primary_ticket_season_fold': 12, 'bucket_sport_f3_dec2026_quote_log': 12, 'primary_ticket_sport': 10, 'historical_bucket_book_game_contract': 6, 'f3_design_b_fold': 6, 'holdout_selected_real_distinct': 3, 'holdout_selected_export': 3, 'primary_g1_narrow_sensitivity': 2, 'primary_ticket_contrast': 2, 'f3_design_b_contrast': 2, 'f3_g1_narrow_sensitivity': 2, 'f3_model_vs_mid': 2, 'holdout_f3_quote_panel': 2}. Includes all 20 primary bucket-sport cells, 12 F3 bucket-sport cells (NBA/NCAAB/NHL; NFL had 0 settled band rows), primary paired contrasts, season folds, F3 Design B contrasts/folds/model checks, holdout checks, historical bucket cells, and every invented feature candidate.

## Gate checks

- `n_paired_ge_50`: True
- `n_dates_ge_15`: True
- `primary_zero_miss_diff_positive`: True
- `primary_zero_miss_ci_date_lo_positive`: False
- `primary_zero_miss_ci_game_lo_positive`: False
- `primary_ev_filtered_positive`: False
- `primary_ev_diff_positive`: False
- `primary_ev_ci_date_lo_positive`: False
- `primary_ev_ci_game_lo_positive`: False
- `median_payout_condition_met`: False
- `consistent_direction_full_season_folds`: False
- `primary_zero_miss_bh_q_le_0.05`: False
- `primary_zero_miss_holm_le_0.05`: False
- `primary_ev_bh_q_le_0.05`: False
- `primary_ev_holm_le_0.05`: False
- `beats_price_matched_placebo_zm`: False
- `beats_price_matched_placebo_ev`: False
- `f3_model_beats_mid_brier`: False
- `f3_model_beats_mid_logloss`: False
- `model_beats_b1_market_close`: None
- `holdout_confirms`: False

## Limitations and next branches

- Primary 85-95c extract has 0 rows on/after 2026-12-28; official primary holdout is missing. Supplemental F3 quote-panel holdout has only 2 ET dates / 5 paired tickets and selected real-leg holdout is selection-biased.
- Real Kalshi 85-95c history is only NCAAB 2025-26 and 2026-27 fall; other sports have only 2026-27 partial. Multi-season real-vig consensus_main NBA has 16 rows in 0.85-0.95 and 0 in 0.89-0.91.
- Ticket payout/price = product of single-leg asks is a diagnostic proxy for a combo quote, not an executable Kalshi RFQ combo price; fees are exact taker ceil at the product price.
- PBP feature discovery coverage is partial: NFL matched 4772/5910 legs across 29 matched dates; NBA PBP spans 2026-12-20..26 with 1395 matched legs across 4 matched dates (only 2 OOS test dates); DuckDB market features use NBA consensus_main 2023-24..2025-26 (asks mostly below 0.85) and cannot be joined to 2026-27 fall Kalshi legs.
- B1_market_close full real-vig close is not archived for the F3 quote panel; only Kalshi mid is available for Brier/log-loss model check.
- **Next branch 1:** Wait for >=15 settled ET dates on/after 2026-12-28 with full real Kalshi 85-95c candidate legs and run the frozen primary paired test unchanged.
- **Next branch 2:** Test a different lever than stripping AVOID buckets: lower-ask balanced tickets or a calibrated leg-hit model trained only on pre-2026-11-28 real-vig rows, with executable combo quotes and fill-conditional maker simulation before any ROI claim.
