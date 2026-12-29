# FBQ-690 — NHL Goalie Workload Fatigue (>=35 SA prior start, <=2-day rest) -> Alt-Total OVER & Opp Team-Total/Spread YES

Generated: 2026-12-26T06:13:09-05:00  |  Seed: 6902026  |  B=2000  |  Verdict: **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

Research only. Read-only derived parquet/pkl/json + existing modules; no bets/APIs/secrets/live wiring. CoS-064 guardrails: real-vig closing anchors only on F1/F2 (zero `translated_main_fair`); F3 real Kalshi asks (spread<=0.05, exact ceil taker fee, ET `slate_date`, DNP/scalar excluded); maker diagnostic via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` (zero target overlap; no maker claim).

## 1. Data & coverage

- Historical F1/F2 anchor: **3,932** real-vig closing games (['2023-24', '2024-25', '2025-26']); `translated_main_fair` rows used: **0**; workload merge coverage=1.0.
- F3 Dec-2026 real Kalshi tickers: **1,507** tickers / **1,353** band side legs / **16** ET dates (2026-12-03..2026-12-22) / **118** games. Global `quote_time_log` audit: {'n_files': 520, 'rows': 3012304, 'unique_legs': 66491, 'unique_games': 1094, 'et_dates': 24, 'date_min': '2026-12-03 00:00:00', 'date_max': '2026-12-26 00:00:00'}; `results.jsonl` audit: {'n_rows': 31540, 'unique_settled_dates': 24, 'date_min': '2026-12-02', 'date_max': '2026-12-26'}; 15+ ET-date / 23k+ leg coverage gate = **True**.
- F3 feature coverage: {"rows": 1507, "date_mismatch": 0, "game_map_missing": 0, "goalie_merge_ok": 1.0, "fatigue_any_share": 0.051095, "confirmed_pretip_team_rows": 44, "confirmed_pretip_games": 29, "confirmed_pretip_dates": ["2026-12-09", "2026-12-17", "2026-12-18", "2026-12-21", "2026-12-22"], "confirmed_name_match_rate": 1.0, "conf_ticker_share": 0.147313}
- Settlement validation (box final scores incl. OT/SO vs Kalshi settled JSON): {"total": {"n": 2679, "agree": 2679, "rate": 1.0}, "spread": {"n": 2255, "agree": 2255, "rate": 1.0}, "panel_total": {"n": 498, "agree": 498, "rate": 1.0}, "panel_spread": {"n": 320, "agree": 320, "rate": 1.0}}
- Strict pre-puck-drop CONFIRMED starter coverage: {'n_team_rows': 44, 'n_games': 29, 'dates': ['2026-12-09', '2026-12-17', '2026-12-18', '2026-12-21', '2026-12-22'], 'name_match_rate': 1.0, 'sources': ['dfo_1209_1539.html', 'near_tip'], 'note': 'strict captured_at < start_utc - 5min and status_updated_utc < start_utc - 5min'}

### Pre-registered ask/fair bands — counts

| Panel | Band | n | YES | NO | games | dates | total | spread | FATIGUE_ANY |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| HIST | 35_70 | 23,448 | 10,823 | 12,625 | 3,932 | 528 | 15,787 | 7,661 | 0 |
| HIST | 75_89 | 20,935 | 7,522 | 13,413 | 3,932 | 528 | 13,627 | 7,308 | 0 |
| F3 | 35_70 | 733 | 344 | 389 | 118 | 16 | 493 | 240 | 39 |
| F3 | 75_89 | 620 | 201 | 419 | 118 | 16 | 383 | 237 | 33 |

## 2. Method

- **Hypothesis:** A starting goalie who faced >=35 shots against in his previous start and returns on <=2 days rest has elevated goals-against risk; the candidate signal is `fatigue = prev_SA>=35 * prev_rest<=2`, interacted with opponent prior-season high-danger xGF/60 (Moneypuck) and opponent prior rolling shot volume.
- **B1_market_close (F1/F2):** real-vig closing total/over/ML anchors from `games_analysis.pkl`; market-anchored empirical residual distribution fit on train seasons only (OLS location on `close_tot` + `logit(close_p_over)` for total and `logit(close_p_ml)` + `close_tot` for margin; train empirical residual CDF for every alt line). `B1_cont` Gaussian strawman reported only as contrast.
- **B1_market_close (F3):** Kalshi de-vig mid fair probability (average of YES mid and 1-NO mid) with real asks for execution; band defined by real ask. Historical Kalshi mid does not exist locally, so the mandatory dual-baseline (B1_market_close AND Kalshi mid) on F1/F2 is unverifiable.
- **Features (strictly pre-tip causal):** goalie workload log from 2024-25..2026-27 cache and an identical 2023-24 reconstruction from `team_games.pkl` (starter identity + shotsAgainst); strictly prior-start shotsAgainst, rest days, 2/3/5-start SA means, prior save%, GSAA, high-SA counts, fatigue severity; causal team rolling window-10 pace/shots/allowed/PP/margin/rest/schedule; prior-season Moneypuck team xGF/60 and high-danger xGF/60 (season S uses file S-1; 2023-24 lacks a 2022-23 file so F1 learns from in-season workload + rolling shot threat only); creative t2735u interactions (fatigue x opp HD xGF, fatigue x opp shot volume/PP/pace, workload3 x rest inverse, SV decay x fatigue, high-SA3 x short-rest).
- **Models:** L2-regularized logistic offset model on `logit(B1_fair)` (λ=50), fit separately per market on ticker-level YES alt-rungs in the band-relevant probability range; `v690_trigger` uses only exact fatigue-trigger terms + line controls; `v690_workload` adds full causal goalie workload/recovery + opponent threat; `v690_full` adds team rolling context + creative t2735u interactions. Expanding WF: F1 2023-24 -> 2024-25, F2 2023-24..2024-25 -> 2025-26, F3 2023-24..2025-26 -> Dec-2026 real Kalshi asks. Zero gid overlap.
- **Arms:** ALL, YES, NO, FATIGUE_ANY (either starter fatigued), FATIGUE_TEAM (spread ticker team; total=any), HIGHSA_ANY (either prior start >=35 SA), SHORTREST_ANY (either rest<=2), F3 CONFIRMED_PRETIP (total=both starters; spread=ticker team starter).
- **Formal tests:** paired gid- and ET-date-clustered bootstrap (B=2000) on dBrier/dLogLoss (hist + F3), F3 taker ROI (cost=ask+ceil fee), hit_minus_ask, hit_minus_b1; BH and Holm multiplicity across all formal cells; n>=20 per cell.

## 3. Thesis descriptive (raw outcome vs fatigue trigger)

- Historical games: `{"fatigue_any": {"n_games": 351, "mean_total": 6.339031, "over_main_line_rate": 0.524217, "mean_margin": 0.270655}, "prev_ge35_any": {"n_games": 1239, "mean_total": 6.266344, "over_main_line_rate": 0.504439, "mean_margin": 0.154964}, "prev_le2_any": {"n_games": 1829, "mean_total": 6.185894, "over_main_line_rate": 0.494806, "mean_margin": 0.204483}, "no_fatigue": {"n_games": 3581, "mean_total": 6.172019, "over_main_line_rate": 0.486736}}`
- F3 games: `{"fatigue_any": {"n_tickers": 53, "mean_total": 6.45283, "over_main_rate": 0.490566, "n_games": 6}, "no_fatigue": {"n_tickers": 982, "mean_total": 6.443992, "over_main_rate": 0.625255, "n_games": 112}}`

## 4. Historical OOS results (F1/F2) vs B1_market_close

### F1 (['2023-24'] -> ['2024-25'])

| Band/Market | Model | Arm | n | B1 Brier | Model Brier | dBrier | CI(gid) | dBrier CI(date) | dLogLoss | q_bh(gid) |
|---|---|---|---:|---:|---:|---:|---|---|---:|---:|
| 35_70/spread | v690_trigger | ALL | 2,746 | 0.2349 | 0.2367 | -0.00179 | [-0.0035717325222905977, -1.830294794974722e-05] | [-0.0036731603230378287, 6.2502987739908e-05] | -0.00402 | 1.0000 |
| 35_70/spread | v690_trigger | YES | 1,092 | 0.2379 | 0.2400 | -0.00209 | [-0.004135585968117575, -8.18873367621442e-05] | [-0.004220530887689055, 0.0001149404246401491] | -0.00467 | 1.0000 |
| 35_70/spread | v690_trigger | FATIGUE_ANY | 205 | 0.2384 | 0.2437 | -0.00532 | [-0.017568085657773288, 0.006014913141805618] | [-0.01805018734624985, 0.0069078865075503666] | -0.01288 | 1.0000 |
| 35_70/spread | v690_trigger | FATIGUE_TEAM | 89 | 0.2473 | 0.2537 | -0.00638 | [-0.029174131780841873, 0.016002955232151596] | [-0.029825494929973596, 0.016668624712085] | -0.01729 | 1.0000 |
| 35_70/spread | v690_workload | ALL | 2,746 | 0.2349 | 0.2411 | -0.00610 | [-0.010208191052113156, -0.001981110148336046] | [-0.011294242492226875, -0.0016313165310601143] | -0.01456 | 1.0000 |
| 35_70/spread | v690_workload | YES | 1,092 | 0.2379 | 0.2444 | -0.00657 | [-0.011520600296704535, -0.0018133276733460185] | [-0.01197822068245257, -0.0017075540111806003] | -0.01568 | 1.0000 |
| 35_70/spread | v690_workload | FATIGUE_ANY | 205 | 0.2384 | 0.2397 | -0.00134 | [-0.01859482173932815, 0.014219499981498965] | [-0.01971028507483838, 0.016451902763278112] | -0.00431 | 1.0000 |
| 35_70/spread | v690_workload | FATIGUE_TEAM | 89 | 0.2473 | 0.2514 | -0.00412 | [-0.026846433319872104, 0.018384015851696644] | [-0.028596793563769634, 0.020038889629601465] | -0.01263 | 1.0000 |
| 35_70/spread | v690_full | ALL | 2,746 | 0.2349 | 0.2422 | -0.00724 | [-0.011791738215402693, -0.002887789804769022] | [-0.013009429561479071, -0.0022432135582752745] | -0.01738 | 1.0000 |
| 35_70/spread | v690_full | YES | 1,092 | 0.2379 | 0.2457 | -0.00783 | [-0.013077876586224235, -0.0027054064272406964] | [-0.014125666426253814, -0.0020908332286859684] | -0.01860 | 1.0000 |
| 35_70/spread | v690_full | FATIGUE_ANY | 205 | 0.2384 | 0.2395 | -0.00105 | [-0.01996325709461685, 0.015550315276013377] | [-0.021085125552356334, 0.01747064674879466] | -0.00656 | 1.0000 |
| 35_70/spread | v690_full | FATIGUE_TEAM | 89 | 0.2473 | 0.2508 | -0.00347 | [-0.034364047145392436, 0.02267346686189281] | [-0.036335279782262926, 0.025785152754965738] | -0.01784 | 1.0000 |
| 35_70/total | v690_trigger | ALL | 5,254 | 0.2465 | 0.2453 | 0.00116 | [-0.0018686003774676825, 0.004065767933645076] | [-0.0019433661567137132, 0.004409107890586135] | 0.00233 | 1.0000 |
| 35_70/total | v690_trigger | YES | 2,624 | 0.2462 | 0.2450 | 0.00117 | [-0.0018620120721075512, 0.004288047531525644] | [-0.0018329402001453076, 0.00437974608837428] | 0.00238 | 1.0000 |
| 35_70/total | v690_trigger | FATIGUE_ANY | 412 | 0.2445 | 0.2448 | -0.00026 | [-0.008090957720616443, 0.007738427573193384] | [-0.00817647278417449, 0.00799639732849442] | -0.00003 | 1.0000 |
| 35_70/total | v690_trigger | FATIGUE_TEAM | 412 | 0.2445 | 0.2448 | -0.00026 | [-0.008090957720616443, 0.007738427573193384] | [-0.00817647278417449, 0.00799639732849442] | -0.00003 | 1.0000 |
| 35_70/total | v690_workload | ALL | 5,254 | 0.2465 | 0.2542 | -0.00768 | [-0.01341772779516676, -0.002309575157599869] | [-0.01319548972146992, -0.0022798803747719823] | -0.02296 | 1.0000 |
| 35_70/total | v690_workload | YES | 2,624 | 0.2462 | 0.2539 | -0.00767 | [-0.013549831963747316, -0.0019315627356479494] | [-0.013411503684639248, -0.0023150641676151504] | -0.02290 | 1.0000 |
| 35_70/total | v690_workload | FATIGUE_ANY | 412 | 0.2445 | 0.2493 | -0.00475 | [-0.022428201325549672, 0.012280705239225283] | [-0.022195462089197832, 0.011386633091555057] | -0.00970 | 1.0000 |
| 35_70/total | v690_workload | FATIGUE_TEAM | 412 | 0.2445 | 0.2493 | -0.00475 | [-0.022428201325549672, 0.012280705239225283] | [-0.022195462089197832, 0.011386633091555057] | -0.00970 | 1.0000 |
| 35_70/total | v690_full | ALL | 5,254 | 0.2465 | 0.2558 | -0.00932 | [-0.015294565896657683, -0.0033566562756191715] | [-0.015334627520074393, -0.0036427667978532565] | -0.03024 | 1.0000 |
| 35_70/total | v690_full | YES | 2,624 | 0.2462 | 0.2555 | -0.00931 | [-0.01560694952362672, -0.003056564163124989] | [-0.015486397232793304, -0.0034269719995883917] | -0.03017 | 1.0000 |
| 35_70/total | v690_full | FATIGUE_ANY | 412 | 0.2445 | 0.2506 | -0.00608 | [-0.024428162527476094, 0.010954586363029756] | [-0.02458744080474037, 0.01193325631492225] | -0.01230 | 1.0000 |
| 35_70/total | v690_full | FATIGUE_TEAM | 412 | 0.2445 | 0.2506 | -0.00608 | [-0.024428162527476094, 0.010954586363029756] | [-0.02458744080474037, 0.01193325631492225] | -0.01230 | 1.0000 |
| 75_89/spread | v690_trigger | ALL | 2,219 | 0.1538 | 0.1540 | -0.00016 | [-0.0008760802928594667, 0.0005312187560530689] | [-0.0008305088794276529, 0.0005462829304949208] | -0.00049 | 1.0000 |
| 75_89/spread | v690_trigger | FATIGUE_ANY | 173 | 0.1579 | 0.1609 | -0.00301 | [-0.007970724211376986, 0.0017712932815852483] | [-0.007925993528861993, 0.0019872025685073766] | -0.00801 | 1.0000 |
| 75_89/spread | v690_trigger | FATIGUE_TEAM | 96 | 0.1686 | 0.1716 | -0.00296 | [-0.010010980215418462, 0.002918114652699414] | [-0.00969837898154674, 0.0035429040500014964] | -0.00927 | 1.0000 |
| 75_89/spread | v690_workload | ALL | 2,219 | 0.1538 | 0.1576 | -0.00381 | [-0.006684920878826953, -0.00106592033631918] | [-0.006963653340444158, -0.0008276100926788585] | -0.01015 | 1.0000 |
| 75_89/spread | v690_workload | FATIGUE_ANY | 173 | 0.1579 | 0.1640 | -0.00617 | [-0.0218972959916682, 0.008093941272294484] | [-0.022033174549976168, 0.008004706609863289] | -0.01617 | 1.0000 |
| 75_89/spread | v690_workload | FATIGUE_TEAM | 96 | 0.1686 | 0.1710 | -0.00239 | [-0.01055645953596656, 0.004451539225593577] | [-0.010762740077390068, 0.004795896696747931] | -0.00516 | 1.0000 |
| 75_89/spread | v690_full | ALL | 2,219 | 0.1538 | 0.1581 | -0.00426 | [-0.007286699478682089, -0.0013636759070833587] | [-0.007348867728520152, -0.0012923147577788066] | -0.01162 | 1.0000 |
| 75_89/spread | v690_full | FATIGUE_ANY | 173 | 0.1579 | 0.1624 | -0.00451 | [-0.02097360408459006, 0.010141140396454673] | [-0.020899066406838536, 0.010347340674950625] | -0.01381 | 1.0000 |
| 75_89/spread | v690_full | FATIGUE_TEAM | 96 | 0.1686 | 0.1713 | -0.00265 | [-0.01290501785933631, 0.006581567390437748] | [-0.014685447394689131, 0.006783020962600143] | -0.01133 | 1.0000 |
| 75_89/total | v690_trigger | ALL | 5,124 | 0.1576 | 0.1579 | -0.00027 | [-0.0015326568928414894, 0.000996029429305423] | [-0.0017112654524834893, 0.0011011174415124076] | -0.00085 | 1.0000 |
| 75_89/total | v690_trigger | YES | 2,562 | 0.1532 | 0.1521 | 0.00104 | [-0.00038688182927491187, 0.0025490605834534337] | [-0.0003798016837616463, 0.002562705484900274] | 0.00331 | 1.0000 |
| 75_89/total | v690_trigger | FATIGUE_ANY | 400 | 0.1295 | 0.1332 | -0.00368 | [-0.0074744016147343835, -0.0005028261895757034] | [-0.00747670317526555, -0.0003745563970363889] | -0.00781 | 1.0000 |
| 75_89/total | v690_trigger | FATIGUE_TEAM | 400 | 0.1295 | 0.1332 | -0.00368 | [-0.0074744016147343835, -0.0005028261895757034] | [-0.00747670317526555, -0.0003745563970363889] | -0.00781 | 1.0000 |
| 75_89/total | v690_workload | ALL | 5,124 | 0.1576 | 0.1618 | -0.00416 | [-0.007376602113201629, -0.0011826190125782754] | [-0.007060501961359984, -0.0016759359707071082] | -0.01242 | 1.0000 |
| 75_89/total | v690_workload | YES | 2,562 | 0.1532 | 0.1555 | -0.00228 | [-0.005349462987881897, 0.0008034125452772498] | [-0.005657506161831062, 0.0010563548550441768] | -0.00639 | 1.0000 |
| 75_89/total | v690_workload | FATIGUE_ANY | 400 | 0.1295 | 0.1429 | -0.01340 | [-0.02605253439526629, -0.004314398894058272] | [-0.02475454897173268, -0.004038721486578936] | -0.03836 | 1.0000 |
| 75_89/total | v690_workload | FATIGUE_TEAM | 400 | 0.1295 | 0.1429 | -0.01340 | [-0.02605253439526629, -0.004314398894058272] | [-0.02475454897173268, -0.004038721486578936] | -0.03836 | 1.0000 |
| 75_89/total | v690_full | ALL | 5,124 | 0.1576 | 0.1629 | -0.00532 | [-0.008936901787864276, -0.0019131586768879737] | [-0.008596670946994792, -0.0024467842239700222] | -0.01664 | 1.0000 |
| 75_89/total | v690_full | YES | 2,562 | 0.1532 | 0.1557 | -0.00249 | [-0.005709671023292518, 0.0008086527982705733] | [-0.006186483212185588, 0.0012441955681446195] | -0.00880 | 1.0000 |
| 75_89/total | v690_full | FATIGUE_ANY | 400 | 0.1295 | 0.1435 | -0.01408 | [-0.026573067412060298, -0.004939979674981446] | [-0.02533906042084082, -0.004964365041931627] | -0.04002 | 1.0000 |
| 75_89/total | v690_full | FATIGUE_TEAM | 400 | 0.1295 | 0.1435 | -0.01408 | [-0.026573067412060298, -0.004939979674981446] | [-0.02533906042084082, -0.004964365041931627] | -0.04002 | 1.0000 |

- B1_cont Gaussian strawman contrast: `{"35_70__total": {"n": 5254, "brier_b1_market_close": 0.24649, "brier_b1_cont_gaussian": 0.253941, "logloss_b1_market_close": 0.686102, "logloss_b1_cont_gaussian": 0.703088}, "35_70__spread": {"n": 2746, "brier_b1_market_close": 0.23495, "brier_b1_cont_gaussian": 0.244988, "logloss_b1_market_close": 0.662631, "logloss_b1_cont_gaussian": 0.687587}, "75_89__total": {"n": 5124, "brier_b1_market_close": 0.157614, "brier_b1_cont_gaussian": 0.162662, "logloss_b1_market_close": 0.493364, "logloss_b1_cont_gaussian": 0.521787}, "75_89__spread": {"n": 2219, "brier_b1_market_close": 0.153834, "brier_b1_cont_gaussian": 0.163791, "logloss_b1_market_close": 0.484999, "logloss_b1_cont_gaussian": 0.533131}}`

### F2 (['2023-24', '2024-25'] -> ['2025-26'])

| Band/Market | Model | Arm | n | B1 Brier | Model Brier | dBrier | CI(gid) | dBrier CI(date) | dLogLoss | q_bh(gid) |
|---|---|---|---:|---:|---:|---:|---|---|---:|---:|
| 35_70/spread | v690_trigger | ALL | 2,504 | 0.2215 | 0.2219 | -0.00039 | [-0.0015682650604438866, 0.0007305797335964824] | [-0.0015289866185145802, 0.0007001963412375221] | -0.00075 | 1.0000 |
| 35_70/spread | v690_trigger | YES | 891 | 0.2256 | 0.2265 | -0.00085 | [-0.002283495558102058, 0.000676677065646701] | [-0.002239761958979991, 0.0004997752716175488] | -0.00174 | 1.0000 |
| 35_70/spread | v690_trigger | FATIGUE_ANY | 167 | 0.2282 | 0.2240 | 0.00420 | [-0.0031358524505057496, 0.011508827661077246] | [-0.002144806753143889, 0.01107229238749589] | 0.00921 | 1.0000 |
| 35_70/spread | v690_trigger | FATIGUE_TEAM | 75 | 0.2035 | 0.2001 | 0.00340 | [-0.005300372435517584, 0.011552496303577393] | [-0.004260517461698425, 0.011153989946990812] | 0.00795 | 1.0000 |
| 35_70/spread | v690_workload | ALL | 2,504 | 0.2215 | 0.2209 | 0.00067 | [-0.0014153547170297248, 0.002813128197601878] | [-0.0017752196328443797, 0.003147076360117888] | 0.00147 | 1.0000 |
| 35_70/spread | v690_workload | YES | 891 | 0.2256 | 0.2252 | 0.00045 | [-0.002337094190803759, 0.003044688991128057] | [-0.0025545244968412984, 0.003371727505177598] | 0.00090 | 1.0000 |
| 35_70/spread | v690_workload | FATIGUE_ANY | 167 | 0.2282 | 0.2218 | 0.00633 | [-0.005469383573508828, 0.01832890324685777] | [-0.004286646167564864, 0.017771644824189227] | 0.01398 | 1.0000 |
| 35_70/spread | v690_workload | FATIGUE_TEAM | 75 | 0.2035 | 0.2028 | 0.00069 | [-0.012966528905332762, 0.014853608333986424] | [-0.011981407984861334, 0.013542895766654519] | 0.00348 | 1.0000 |
| 35_70/spread | v690_full | ALL | 2,504 | 0.2215 | 0.2218 | -0.00022 | [-0.002810038655817759, 0.002252276581816168] | [-0.002985606135795207, 0.0025278559140524256] | -0.00133 | 1.0000 |
| 35_70/spread | v690_full | YES | 891 | 0.2256 | 0.2260 | -0.00038 | [-0.0037418510514055595, 0.0027968752085998014] | [-0.003860907605471876, 0.0029977887915536884] | -0.00202 | 1.0000 |
| 35_70/spread | v690_full | FATIGUE_ANY | 167 | 0.2282 | 0.2369 | -0.00872 | [-0.0293383880001402, 0.009011986445074994] | [-0.030226969002800582, 0.00965220850751193] | -0.03112 | 1.0000 |
| 35_70/spread | v690_full | FATIGUE_TEAM | 75 | 0.2035 | 0.2113 | -0.00775 | [-0.02418230356284175, 0.008401099900426706] | [-0.023391807866651883, 0.008589542143430755] | -0.01421 | 1.0000 |
| 35_70/total | v690_trigger | ALL | 5,256 | 0.2465 | 0.2484 | -0.00191 | [-0.003779787195652084, -0.00021996057304956359] | [-0.003792646443135329, 3.147196945679024e-05] | -0.00393 | 1.0000 |
| 35_70/total | v690_trigger | YES | 2,625 | 0.2466 | 0.2485 | -0.00192 | [-0.0037663680507373748, -0.00014944148229380957] | [-0.003782120214629777, 3.660113230793573e-05] | -0.00394 | 1.0000 |
| 35_70/total | v690_trigger | FATIGUE_ANY | 356 | 0.2441 | 0.2412 | 0.00294 | [-0.006130773295291579, 0.011170314803483667] | [-0.006686735887822235, 0.012234280113817109] | 0.00580 | 1.0000 |
| 35_70/total | v690_trigger | FATIGUE_TEAM | 356 | 0.2441 | 0.2412 | 0.00294 | [-0.006130773295291579, 0.011170314803483667] | [-0.006686735887822235, 0.012234280113817109] | 0.00580 | 1.0000 |
| 35_70/total | v690_workload | ALL | 5,256 | 0.2465 | 0.2497 | -0.00317 | [-0.005689382142299063, -0.0005900889623844907] | [-0.005820354016584412, -0.0006038423634726772] | -0.00658 | 1.0000 |
| 35_70/total | v690_workload | YES | 2,625 | 0.2466 | 0.2497 | -0.00318 | [-0.005775780538918594, -0.0005779010870589487] | [-0.005786602509819318, -0.0006665459258167327] | -0.00660 | 1.0000 |
| 35_70/total | v690_workload | FATIGUE_ANY | 356 | 0.2441 | 0.2411 | 0.00305 | [-0.007799955419590077, 0.012966615001839238] | [-0.008541927936543356, 0.014683478071565236] | 0.00612 | 1.0000 |
| 35_70/total | v690_workload | FATIGUE_TEAM | 356 | 0.2441 | 0.2411 | 0.00305 | [-0.007799955419590077, 0.012966615001839238] | [-0.008541927936543356, 0.014683478071565236] | 0.00612 | 1.0000 |
| 35_70/total | v690_full | ALL | 5,256 | 0.2465 | 0.2520 | -0.00551 | [-0.008872370083660364, -0.002064961826104695] | [-0.009318462597581555, -0.0018790891552279713] | -0.01174 | 1.0000 |
| 35_70/total | v690_full | YES | 2,625 | 0.2466 | 0.2521 | -0.00550 | [-0.008821575412031839, -0.0021836033400186735] | [-0.009297397846194213, -0.001943298485253195] | -0.01171 | 1.0000 |
| 35_70/total | v690_full | FATIGUE_ANY | 356 | 0.2441 | 0.2438 | 0.00032 | [-0.016553618973929866, 0.01660478917469501] | [-0.017014175043035974, 0.01870391112729925] | -0.00051 | 1.0000 |
| 35_70/total | v690_full | FATIGUE_TEAM | 356 | 0.2441 | 0.2438 | 0.00032 | [-0.016553618973929866, 0.01660478917469501] | [-0.017014175043035974, 0.01870391112729925] | -0.00051 | 1.0000 |
| 75_89/spread | v690_trigger | ALL | 2,499 | 0.1509 | 0.1508 | 0.00007 | [-0.000409740157666336, 0.0005486638498908958] | [-0.00042070971551398456, 0.0005758042151506721] | 0.00044 | 1.0000 |
| 75_89/spread | v690_trigger | FATIGUE_ANY | 172 | 0.1630 | 0.1605 | 0.00247 | [-0.0009238851190930516, 0.005966510052757164] | [-0.0009245837663766876, 0.005731784391347579] | 0.00831 | 1.0000 |
| 75_89/spread | v690_trigger | FATIGUE_TEAM | 93 | 0.1359 | 0.1358 | 0.00009 | [-0.001967721581301443, 0.002010316638699782] | [-0.001604949923945617, 0.0017246575431944912] | 0.00096 | 1.0000 |
| 75_89/spread | v690_workload | ALL | 2,499 | 0.1509 | 0.1509 | -0.00006 | [-0.0009058498828041504, 0.0007967150807109943] | [-0.0009299092011079562, 0.0008292890020412927] | 0.00019 | 1.0000 |
| 75_89/spread | v690_workload | FATIGUE_ANY | 172 | 0.1630 | 0.1605 | 0.00248 | [-0.003074537322671583, 0.008666860895900354] | [-0.0027225466987163684, 0.008170888732236026] | 0.00918 | 1.0000 |
| 75_89/spread | v690_workload | FATIGUE_TEAM | 93 | 0.1359 | 0.1363 | -0.00048 | [-0.0060253927520041856, 0.005419387078243498] | [-0.005502404231802008, 0.004914105840730438] | 0.00161 | 1.0000 |
| 75_89/spread | v690_full | ALL | 2,499 | 0.1509 | 0.1511 | -0.00025 | [-0.001163110744814155, 0.0006648041469981749] | [-0.0013033061073430127, 0.0008286545519521253] | -0.00022 | 1.0000 |
| 75_89/spread | v690_full | FATIGUE_ANY | 172 | 0.1630 | 0.1622 | 0.00081 | [-0.0057872139964502585, 0.0075052008500704715] | [-0.005414562037755895, 0.007414699824030232] | 0.00596 | 1.0000 |
| 75_89/spread | v690_full | FATIGUE_TEAM | 93 | 0.1359 | 0.1365 | -0.00063 | [-0.01036857065984907, 0.009058404587993086] | [-0.009994624200264262, 0.009606928692096997] | 0.00495 | 1.0000 |
| 75_89/total | v690_trigger | ALL | 4,982 | 0.1474 | 0.1481 | -0.00077 | [-0.0014763325136719924, -7.619859469108936e-05] | [-0.001542384186258427, -2.1991935960998768e-05] | -0.00232 | 1.0000 |
| 75_89/total | v690_trigger | YES | 2,560 | 0.1335 | 0.1339 | -0.00036 | [-0.0010844316255099033, 0.00038405474047861223] | [-0.001033369197664878, 0.0003579566949421837] | -0.00084 | 1.0000 |
| 75_89/total | v690_trigger | FATIGUE_ANY | 332 | 0.1431 | 0.1437 | -0.00061 | [-0.004047290287308641, 0.002401313413017523] | [-0.004083197084555978, 0.002413702180405243] | -0.00116 | 1.0000 |
| 75_89/total | v690_trigger | FATIGUE_TEAM | 332 | 0.1431 | 0.1437 | -0.00061 | [-0.004047290287308641, 0.002401313413017523] | [-0.004083197084555978, 0.002413702180405243] | -0.00116 | 1.0000 |
| 75_89/total | v690_workload | ALL | 4,982 | 0.1474 | 0.1488 | -0.00147 | [-0.0024824058419252236, -0.0004206762200821177] | [-0.002526912004155443, -0.0004681983037884201] | -0.00433 | 1.0000 |
| 75_89/total | v690_workload | YES | 2,560 | 0.1335 | 0.1346 | -0.00108 | [-0.0022096028654386025, 2.3331005326835775e-05] | [-0.0021422454004086464, 3.430767742191569e-05] | -0.00291 | 1.0000 |
| 75_89/total | v690_workload | FATIGUE_ANY | 332 | 0.1431 | 0.1447 | -0.00160 | [-0.005551618091432801, 0.002131449240257799] | [-0.0057350541444082465, 0.0019599369321397415] | -0.00334 | 1.0000 |
| 75_89/total | v690_workload | FATIGUE_TEAM | 332 | 0.1431 | 0.1447 | -0.00160 | [-0.005551618091432801, 0.002131449240257799] | [-0.0057350541444082465, 0.0019599369321397415] | -0.00334 | 1.0000 |
| 75_89/total | v690_full | ALL | 4,982 | 0.1474 | 0.1500 | -0.00262 | [-0.00396739985965125, -0.0012670451617246923] | [-0.004101945522972741, -0.0012660541739063628] | -0.00759 | 1.0000 |
| 75_89/total | v690_full | YES | 2,560 | 0.1335 | 0.1353 | -0.00181 | [-0.003365461204856911, -0.000258896942550372] | [-0.0033698104722009207, -0.00029981232503495543] | -0.00447 | 1.0000 |
| 75_89/total | v690_full | FATIGUE_ANY | 332 | 0.1431 | 0.1480 | -0.00493 | [-0.011902458359415235, 0.0016207822929663151] | [-0.012397168880962381, 0.0019707847682407416] | -0.01065 | 1.0000 |
| 75_89/total | v690_full | FATIGUE_TEAM | 332 | 0.1431 | 0.1480 | -0.00493 | [-0.011902458359415235, 0.0016207822929663151] | [-0.012397168880962381, 0.0019707847682407416] | -0.01065 | 1.0000 |

- B1_cont Gaussian strawman contrast: `{"35_70__total": {"n": 5256, "brier_b1_market_close": 0.246535, "brier_b1_cont_gaussian": 0.252425, "logloss_b1_market_close": 0.686174, "logloss_b1_cont_gaussian": 0.699833}, "35_70__spread": {"n": 2504, "brier_b1_market_close": 0.221528, "brier_b1_cont_gaussian": 0.224916, "logloss_b1_market_close": 0.635053, "logloss_b1_cont_gaussian": 0.644502}, "75_89__total": {"n": 4982, "brier_b1_market_close": 0.147368, "brier_b1_cont_gaussian": 0.151474, "logloss_b1_market_close": 0.469448, "logloss_b1_cont_gaussian": 0.491259}, "75_89__spread": {"n": 2499, "brier_b1_market_close": 0.150876, "brier_b1_cont_gaussian": 0.159108, "logloss_b1_market_close": 0.479301, "logloss_b1_cont_gaussian": 0.5238}}`

## 5. Creative t2735u univariate WF scan (total alt-OVER 35-70 side)

| Feature | Fold | n | coef | dBrier | CI(gid) | dLogLoss | q_bh(gid) |
|---|---|---:|---:|---:|---|---:|---:|
| gw_fatigue_any_x_opp_hd | F1 | 2624 | 0.0000 | 0.00002 | [1.734516976646801e-07, 3.8001149220334654e-05] | 0.00004 | NA |
| gw_fatigue_any_x_opp_sog | F1 | 2624 | 0.0567 | 0.00069 | [0.00012298698260369644, 0.0012349517469106585] | 0.00140 | NA |
| gw_fatigue_h_x_opp_hd_h | F1 | 2624 | 0.0000 | 0.00002 | [7.675996780462259e-07, 3.768670909887667e-05] | 0.00004 | NA |
| gw_fatigue_a_x_opp_hd_a | F1 | 2624 | 0.0000 | 0.00002 | [1.728084823394428e-06, 3.801766505327636e-05] | 0.00004 | NA |
| gw_team_fat_x_opp_hd | F1 | 2624 | 0.0000 | 0.00002 | [3.567153975870746e-06, 3.925163870183003e-05] | 0.00004 | NA |
| gw_prev_sa_x_shortrest | F1 | 2624 | -0.0073 | -0.00003 | [-0.0001235288445619748, 5.642996780061687e-05] | -0.00007 | NA |
| gw_workload3_x_rest_inv | F1 | 2624 | 0.0017 | 0.00003 | [-5.662244269887207e-07, 5.368887879005043e-05] | 0.00006 | NA |
| gw_fatigue_x_pace | F1 | 2624 | 0.0574 | 0.00068 | [0.00012795654979574239, 0.001249667212985142] | 0.00139 | NA |
| gw_fatigue_x_pp | F1 | 2624 | 0.0579 | 0.00056 | [-4.082953846438078e-05, 0.001158728982971898] | 0.00112 | NA |
| gw_sv_decay_x_fatigue | F1 | 2624 | 0.0112 | 0.00015 | [2.8913054570327206e-05, 0.00025301239761976594] | 0.00029 | NA |
| gw_sa_high3_x_shortrest | F1 | 2624 | 0.0254 | 0.00026 | [-6.964209709860842e-06, 0.0005280390602373654] | 0.00053 | NA |
| gw_fatigue_x_opp_pp | F1 | 2624 | 0.0726 | 0.00081 | [0.00011590489969168222, 0.0015315138627385906] | 0.00166 | NA |
| gw_fatigue_any_x_opp_hd | F2 | 2625 | 0.0873 | -0.00053 | [-0.0015604054795957767, 0.0004979138706997247] | -0.00109 | NA |
| gw_fatigue_any_x_opp_sog | F2 | 2625 | 0.0750 | -0.00046 | [-0.0012268112686359526, 0.0002944296106508871] | -0.00093 | NA |
| gw_fatigue_h_x_opp_hd_h | F2 | 2625 | 0.0793 | 0.00010 | [-0.0006694565046233633, 0.0009042673396577035] | 0.00019 | NA |
| gw_fatigue_a_x_opp_hd_a | F2 | 2625 | 0.0268 | -0.00027 | [-0.0005988821197784732, 6.099895754603101e-05] | -0.00054 | NA |
| gw_team_fat_x_opp_hd | F2 | 2625 | 0.0873 | -0.00053 | [-0.0015810855721972606, 0.00042683754316170106] | -0.00109 | NA |
| gw_prev_sa_x_shortrest | F2 | 2625 | 0.0074 | -0.00001 | [-0.00010403821818766621, 7.665969026564809e-05] | -0.00003 | NA |
| gw_workload3_x_rest_inv | F2 | 2625 | 0.0110 | -0.00001 | [-0.00014554149788045212, 0.00012163301949230129] | -0.00003 | NA |
| gw_fatigue_x_pace | F2 | 2625 | 0.0744 | -0.00042 | [-0.001197688455932828, 0.0003089509417232105] | -0.00086 | NA |
| gw_fatigue_x_pp | F2 | 2625 | 0.0572 | -0.00031 | [-0.0009990308184874659, 0.00028649190132882906] | -0.00093 | NA |
| gw_sv_decay_x_fatigue | F2 | 2625 | 0.0372 | 0.00005 | [-0.00026249597338650607, 0.000378349989623898] | 0.00010 | NA |
| gw_sa_high3_x_shortrest | F2 | 2625 | 0.0401 | 0.00005 | [-0.0003348276600535956, 0.0004158184702848048] | 0.00010 | NA |
| gw_fatigue_x_opp_pp | F2 | 2625 | 0.0795 | -0.00048 | [-0.001252711336549326, 0.0003298384214616594] | -0.00097 | NA |

## 6. F3 Dec-2026 real Kalshi results (vs Kalshi mid + real asks)

- F3 study legs=1,353 / tickers=1,507 / games=118 / dates=16

| Band/Market | Model | Arm | n | dates | Kalshi mid Brier | Model Brier | dBrier | dBrier CI(gid) | dLogLoss | ROI(net ceil) | ROI CI(gid) | q_bh(gid) |
|---|---|---|---:|---:|---:|---:|---:|---|---:|---:|---|---:|
| 35_70/total | v690_trigger | ALL | 493 | 16 | 0.2372 | 0.2365 | 0.00065 | [-0.002122568506491055, 0.0035237477317933375] | 0.00139 | -0.0557 | [-0.07337462004004927, -0.040811360691398006] | 1.0000 |
| 35_70/total | v690_trigger | YES | 243 | 16 | 0.2353 | 0.2346 | 0.00069 | [-0.002138019321475125, 0.003494220963124616] | 0.00147 | 0.0068 | [-0.13997589363540944, 0.15056888637983287] | 1.0000 |
| 35_70/total | v690_trigger | FATIGUE_ANY | 25 | 5 | 0.2625 | 0.2456 | 0.01690 | [-0.0006635664628092456, 0.03643144399682379] | 0.03406 | -0.0991 | [-0.18699186991869923, -0.047619047619047644] | 1.0000 |
| 35_70/total | v690_trigger | FATIGUE_TEAM | 25 | 5 | 0.2625 | 0.2456 | 0.01690 | [-0.0006635664628092456, 0.03643144399682379] | 0.03406 | -0.0991 | [-0.18699186991869923, -0.047619047619047644] | 1.0000 |
| 35_70/total | v690_workload | ALL | 493 | 16 | 0.2372 | 0.2384 | -0.00126 | [-0.00459007420674082, 0.002190315070508518] | -0.00246 | -0.0557 | [-0.07337462004004927, -0.040811360691398006] | 1.0000 |
| 35_70/total | v690_workload | YES | 243 | 16 | 0.2353 | 0.2366 | -0.00133 | [-0.0046078735928595125, 0.0019752177739383874] | -0.00262 | 0.0068 | [-0.13997589363540944, 0.15056888637983287] | 1.0000 |
| 35_70/total | v690_workload | FATIGUE_ANY | 25 | 5 | 0.2625 | 0.2548 | 0.00775 | [-0.015201026578939122, 0.035590015077429316] | 0.01538 | -0.0991 | [-0.18699186991869923, -0.047619047619047644] | 1.0000 |
| 35_70/total | v690_workload | FATIGUE_TEAM | 25 | 5 | 0.2625 | 0.2548 | 0.00775 | [-0.015201026578939122, 0.035590015077429316] | 0.01538 | -0.0991 | [-0.18699186991869923, -0.047619047619047644] | 1.0000 |
| 35_70/total | v690_full | ALL | 493 | 16 | 0.2372 | 0.2386 | -0.00138 | [-0.00663363269096629, 0.0035675696782385526] | -0.00279 | -0.0557 | [-0.07337462004004927, -0.040811360691398006] | 1.0000 |
| 35_70/total | v690_full | YES | 243 | 16 | 0.2353 | 0.2368 | -0.00148 | [-0.006222968835761537, 0.0033835590202807475] | -0.00298 | 0.0068 | [-0.13997589363540944, 0.15056888637983287] | 1.0000 |
| 35_70/total | v690_full | FATIGUE_ANY | 25 | 5 | 0.2625 | 0.2452 | 0.01730 | [-0.027755016718608267, 0.07003331412492898] | 0.03470 | -0.0991 | [-0.18699186991869923, -0.047619047619047644] | 1.0000 |
| 35_70/total | v690_full | FATIGUE_TEAM | 25 | 5 | 0.2625 | 0.2452 | 0.01730 | [-0.027755016718608267, 0.07003331412492898] | 0.03470 | -0.0991 | [-0.18699186991869923, -0.047619047619047644] | 1.0000 |
| 35_70/spread | v690_trigger | ALL | 240 | 16 | 0.2361 | 0.2403 | -0.00419 | [-0.008913370134013231, 0.0004079687188336199] | -0.00880 | -0.0518 | [-0.09419289224924082, -0.008133555232071018] | 1.0000 |
| 35_70/spread | v690_trigger | YES | 101 | 16 | 0.2381 | 0.2428 | -0.00473 | [-0.010100141256101761, 0.00043217052857078805] | -0.00984 | -0.0005 | [-0.23595554672572844, 0.2564032862866768] | 1.0000 |
| 35_70/spread | v690_workload | ALL | 240 | 16 | 0.2361 | 0.2417 | -0.00558 | [-0.01292478463495846, 0.0019968410187568334] | -0.01187 | -0.0518 | [-0.09419289224924082, -0.008133555232071018] | 1.0000 |
| 35_70/spread | v690_workload | YES | 101 | 16 | 0.2381 | 0.2439 | -0.00582 | [-0.013619241345553063, 0.0017280055333359977] | -0.01214 | -0.0005 | [-0.23595554672572844, 0.2564032862866768] | 1.0000 |
| 35_70/spread | v690_full | ALL | 240 | 16 | 0.2361 | 0.2406 | -0.00446 | [-0.011900184534879189, 0.0036898319627394053] | -0.00941 | -0.0518 | [-0.09419289224924082, -0.008133555232071018] | 1.0000 |
| 35_70/spread | v690_full | YES | 101 | 16 | 0.2381 | 0.2429 | -0.00486 | [-0.013017036496398661, 0.003027405685933912] | -0.01009 | -0.0005 | [-0.23595554672572844, 0.2564032862866768] | 1.0000 |
| 75_89/total | v690_trigger | ALL | 383 | 16 | 0.1509 | 0.1506 | 0.00028 | [-0.000942946316071455, 0.0016539322244020775] | 0.00097 | -0.0296 | [-0.08337229020484331, 0.023087554810202797] | 1.0000 |
| 75_89/total | v690_trigger | YES | 201 | 16 | 0.1397 | 0.1396 | 0.00007 | [-0.0008194720891760239, 0.0011155181692012492] | 0.00043 | -0.0198 | [-0.09845052198148567, 0.05854508610300134] | 1.0000 |
| 75_89/total | v690_workload | ALL | 383 | 16 | 0.1509 | 0.1511 | -0.00019 | [-0.0019347047551893746, 0.0016479488665206198] | -0.00075 | -0.0296 | [-0.08337229020484331, 0.023087554810202797] | 1.0000 |
| 75_89/total | v690_workload | YES | 201 | 16 | 0.1397 | 0.1403 | -0.00068 | [-0.002265543328828927, 0.0009328956238260966] | -0.00193 | -0.0198 | [-0.09845052198148567, 0.05854508610300134] | 1.0000 |
| 75_89/total | v690_full | ALL | 383 | 16 | 0.1509 | 0.1514 | -0.00053 | [-0.003058438277557469, 0.0021728434732958862] | -0.00216 | -0.0296 | [-0.08337229020484331, 0.023087554810202797] | 1.0000 |
| 75_89/total | v690_full | YES | 201 | 16 | 0.1397 | 0.1409 | -0.00125 | [-0.003659911122574137, 0.0010370264800388905] | -0.00406 | -0.0198 | [-0.09845052198148567, 0.05854508610300134] | 1.0000 |
| 75_89/spread | v690_trigger | ALL | 237 | 16 | 0.1367 | 0.1358 | 0.00084 | [-0.0006507689303554438, 0.0023205349644355544] | 0.00236 | 0.0034 | [-0.05700366092005877, 0.05795208516260702] | 1.0000 |
| 75_89/spread | v690_workload | ALL | 237 | 16 | 0.1367 | 0.1356 | 0.00105 | [-0.0008772282210800815, 0.0028908352361876246] | 0.00353 | 0.0034 | [-0.05700366092005877, 0.05795208516260702] | 1.0000 |
| 75_89/spread | v690_full | ALL | 237 | 16 | 0.1367 | 0.1363 | 0.00037 | [-0.0017776576870969726, 0.0024786819594411367] | 0.00146 | 0.0034 | [-0.05700366092005877, 0.05795208516260702] | 1.0000 |

## 7. Maker fill-conditional diagnostic

- `{"available": true, "source": "fbq404_work/shadow_sim.parquet", "n_rows_total": 9989, "n_rows_nhl": 564, "nhl_series_counts": {"KXNHLPTS": 564}, "panel_tickers": 1507, "overlap_rows_nhl_panel": 0, "overlap_frac_nhl": 0.0, "target_series": ["KXNHLTOTAL", "KXNHLSPREAD"], "maker_claim_allowed": false, "note": "shadow_sim.parquet contains no KXNHLTOTAL/KXNHLSPREAD rows; zero overlap with the KXNHLTOTAL/KXNHLSPREAD panel. fill-conditional simulator executed on available NHL shadow legs (KXNHLPTS, diagnostic only). No maker ROI/EDGE claim.", "nhl_shadow_fill_conditional_diagnostic": {"bid": {"point": {"n": 564.0, "fill_rate": 0.171986, "y_all": 0.5, "y_fill": 0.350515, "adverse_vs_all": -0.149485, "adverse_vs_unfilled": -0.180534, "realized_minus_ask": -0.008138, "roi_uncond_ceil": -0.00371, "roi_fill_ceil": -0.153176, "roi_fill_fee0": -0.13221, "n_games": 33.0, "n_dates": 6.0, "close_price": 0.491862}, "ci_gid": {"n_clusters": 33, "fill_rate": [0.122674, 0.22109], "y_fill": [0.25287, 0.459776], "adverse_vs_all": [-0.24713, -0.040224], "roi_fill_ceil": [-0.328053, 0.026854]}, "ci_date": {"n_clusters": 6, "fill_rate": [0.122137, 0.210071], "y_fill": [0.214286, 0.455225], "adverse_vs_all": [-0.285714, -0.044775], "roi_fill_ceil": [-0.329422, -0.04126]}}, "bid1c": {"point": {"n": 564.0, "fill_rate": 0.317376, "y_all": 0.5, "y_fill": 0.418994, "adverse_vs_all": -0.081006, "adverse_vs_unfilled": -0.118668, "realized_minus_ask": -0.008138, "roi_uncond_ceil": -0.012363, "roi_fill_ceil": -0.06015, "roi_fill_fee0": -0.038585, "n_games": 33.0, "n_dates": 6.0, "close_price": 0.496259}, "ci_`

## 8. Multiplicity, gates & verdict

- Formal cells: **747**; BH q<=0.05 (gid/date): **0/0**; Holm <=0.05 (gid/date): **0/0**.
- Gates: EDGE=False, DEPLOYABLE_FIX=False, verdict=**NO EDGE**; hist_kalshi_mid_available=False, dual_baseline_verified=False; certified edge_hits=0, deployable_hits=0; candidate (dual-baseline unverified) edge=0, deploy=0.
- Gate note: Strict gate requires beating BOTH B1_market_close AND Kalshi mid OOS on F1/F2 (clustered 95% CI > 0, BH q<=0.05) AND positive net-of-fee F3 taker ROI (15+ ET dates, clustered 95% CI > 0, BH q<=0.05). Historical Kalshi mid is absent locally (quote_time_log starts Dec-2026); F1/F2 Kalshi-mid baseline is unverifiable, so EDGE/DEPLOYABLE_FIX cannot be certified -> NO EDGE.

## 9. Frozen evaluator + blind recompute

- Primary row variant: `FBQ690_F3_v690_full_35_70_ALL` (733 rows, 16 dates)
- frozen_evaluator: `{"preds_rows": 733, "variant": "FBQ690_F3_v690_full_35_70_ALL", "n_dates": 16, "metrics": {"n": 733, "n_priced": 733, "hit_rate": 0.510232, "roi_pre_fee": -0.027306, "roi_post_fee": -0.063673, "p_value_roi_post_fee_le0": 1.0, "brier_model": 0.239225, "brier_market": 0.236905, "brier_skill_vs_market": -0.009796, "log_loss": 0.67133}}`
- blind_recompute: `{"result": "REPRO_OK_NO_EDGE", "tol": 0.01, "n_recomputed": 733, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-22)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 733, "claimed": 733.0, "units": "count", "recomputed": 733, "diff": 0.0, "status": "MATCH"}, {"claim_path": "hit_rate", "metric": "hit_rate", "claimed_raw": 0.510232, "claimed": 0.510232, "units": "fraction", "recomputed": 0.510232, "diff": 0.0, "status": "MATCH"}, {"claim_path": "roi_post_fee", "metric": "roi_post_fee", "claimed_raw": -0.063673, "claimed": -0.063673, "units": "fraction", "recomputed": -0.063673, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier_model", "metric": "brier_model", "claimed_raw": 0.239225, "claimed": 0.239225, "units": "fraction", "recomputed": 0.239225, "diff": 0.0, "status": "MATCH"}], "blocks": [], "notes": ["split column 'split' has no recognizable train/test labels (labels seen: f3_oos)"]}`
- Temp prediction CSV/JSON deleted after evaluation.

## 10. Guardrail audit & limitations

- Real-vig closing anchors only for F1/F2; `translated_main_fair` rows used = 0; no synthetic-ask ROI claim.
- F3 uses real Kalshi asks from quote_time_log + results.jsonl, ET `slate_date` from game_start_utc, spread<=0.05, exact ceil taker fees, DNP/scalar excluded, Nov 28-29 excluded; full 15+ ET dates / 23k+ legs gate checked.
- Maker diagnostic ran `maker_fill_simulator.py` standardization on `fbq404_work/shadow_sim.parquet`; zero KXNHLTOTAL/KXNHLSPREAD overlap; no maker ROI claim. Fill-conditional diagnostic on available NHL shadow legs is labeled diagnostic only.
- Read-only derived files only; SQLite not opened/written; no live wiring/bets/APIs/secrets/git push.
- Strict confirmed pre-tip limitation: only a subset of F3 dates have pre-tip confirmed starter snapshots (near_tip JSONs + Dec 9 DFO rankings); other dates use retrospective box-score starter identity (CTK) as documented, and the F3 CONFIRMED_PRETIP arm isolates strictly confirmed legs.
- Historical F1/F2 have no real Kalshi alt-rung asks/mid; only B1_market_close (real-vig closing totals/ML) is available, so the strict dual-baseline (B1_market_close AND Kalshi mid) cannot be verified and EDGE/DEPLOYABLE_FIX is never certified.
- Strict pre-tip confirmed starter coverage is limited to F3 dates Dec 9, 17, 18, 21, 22 (near_tip + DFO Dec 9); other F3 and all historical games use retrospective box-score starter identity (CTK). The F3 CONFIRMED_PRETIP arm isolates strictly confirmed legs.
- 2023-24 goalie workload uses team_games.pkl goalie/goalie_sa reconstruction (no 2023-24 goalie_games JSON cache); mean goalie_sa and >=35 SA share are somewhat higher than 2024-26 cache, so F1 training sees a wider high-shot tail.
- Moneypuck prior-season opponent xGF/60 and high-danger xGF/60 are unavailable for 2023-24 (no 2022-23 file); F1 learns from causal in-season workload/rolling shot threat only and F2/F3 add prior-season HD xGF/60.
- F3 panel requires valid pregame quotes 5-240 min to tip with both sides and spread<=0.05; some dates/games lack qualifying snapshots; Kalshi has no standalone team-total series, so team-side YES is KXNHLSPREAD (wins by over 1.5/2.5) as the team-scoring/win-margin proxy.
- shadow_sim.parquet has zero KXNHLTOTAL/KXNHLSPREAD rows; maker adverse-selection cannot be evaluated for this panel and no maker claim is made (fill-conditional diagnostic on available NHL KXNHLPTS shadow legs is diagnostic only, <15 dates).
- 2023-24 games_analysis.pkl curated close/score fields used as real-vig historical anchor; no translated_main_fair rows loaded. F3 KXNHLTOTAL/KXNHLSPREAD outcomes are box-resolved and validated against Kalshi settled JSON (results.jsonl has only KXNHLPTS).

- Script: `research/freebuff_runs/fbq690_nhl_f3_goalie_workload_back_to_back_save_pct_decay.py`; metrics JSON: `fbq690_nhl_f3_goalie_workload_back_to_back_save_pct_decay.json`; report: `fbq690_nhl_f3_goalie_workload_back_to_back_save_pct_decay.md`.