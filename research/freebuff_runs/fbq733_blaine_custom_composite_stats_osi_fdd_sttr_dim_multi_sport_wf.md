# FBQ-733 — Blaine Custom Composite Stats (t3016u): OSI, FDD, STTR & DIM Cross-Sport Walk-Forward Test

Generated: 2026-12-26T20:08:20Z | Verdict: **NO EDGE** (EDGE=False) | B=2000 clustered bootstrap

Research only. Zero live wiring, zero bets/orders/APIs/secrets; no SQLite opened (derived parquet/pkl/json only). CoS-064 guardrails: real-vig consensus / real Kalshi asks only (`translated_main_fair` rows used=0), ET `slate_date` joins everywhere, full F3 coverage gate, `spread<=0.05`, DNP/scalar-void excluded, exact Kalshi ceil fee `ceil(7*p*(1-p))/100`, maker simulation uses fill-conditional adverse selection (`shadow_sim.parquet`).

## 1. Composite definitions (strictly causal, point-in-time rolling)
- **OSI (Opportunity Stability Index)** = `minutes_floor * role_consistency / (1 + foul_risk + blowout_pull_risk)`; floor = prior-window mean minus 0.5 SD of minutes/TOI/snap share; role_consistency = 1/(1+CV); NBA/NCAAB minutes + foul rate, NHL TOI + low-TOI rate, NFL snap share + spread blowout risk.
- **FDD (Fatigue & Disruption Debt)** = prior 10-day load (games/minutes/snaps) + travel + timezone + B2B/3-in-4 + altitude, multiplied by age factor (actual age NBA/NHL, roster age NCAAB, experience proxy NFL).
- **STTR (Skew & Tail-Trap Ratio)** = `(prior_mean - prior_median) / typical_error`, typical_error = prior SD of the relevant stat (points/rebounds/assists/threes or points/SOG or rec/rec-yards/rush-yards or team total/margin).
- **DIM (Desperation & Incentive Multiplier)** = playoff_race_swing (causal prior standings rank vs cutoff, games remaining) + draft_pick_ownership (late-season low-rank tank proxy) + contract_incentive_proxy (rotation insecurity × experience).
- **Creative t2735u candidates:** `cr1 = OSI/(1+FDD)` (stability under fatigue), `cr2 = STTR*DIM` (tail-trap under desperation), `cr3` = sport-specific blowout-pull/role-insecurity interaction (NBA: prior blowout rate × (1-pct_min24); NHL: low-TOI rate × B2B; NFL: low-snap rate × short rest; NCAAB: prior blowout rate × (1-role consistency)).
- **Models:** ablation offset logistic regressions M_OSI / M_FDD / M_STTR / M_DIM, joint M_JOINT (all 4), M_CREATIVE (+cr1..cr3), and LightGBM joint GBDT models M_GBDT_JOINT / M_GBDT_CRE. All fits anchored on logit(market probability); chronological expanding folds only.

## 2. Data, coverage and guardrails
- Global quote_time_log audit: files=526, pregame rows=3,050,728, unique legs=68,665, ET dates=25 (2026-12-03..2026-12-27); results.jsonl rows=31,540, settled=31,153; full F3 coverage gate=True (>=15 ET dates, >=23k legs/settled); Nov 28-29 excluded; UTC timestamps converted to America/New_York ET; `translated_main_fair` rows used=0.
- **NBA_PROPS** historical OOS panel: rows=73,734, seasons={2023: 24651, 2024: 25219, 2025: 23864}.
- **NHL_PROPS** historical OOS panel: rows=9,663, seasons={2023: 3555, 2024: 3020, 2025: 3088}.
- **NFL_PROPS** historical OOS panel: rows=37,663, seasons={2023: 10838, 2024: 12384, 2025: 14441}.
- **NCAAB_TEAM** historical OOS panel: rows=27,625, seasons={2024: 4862, 2025: 11512, 2026: 11251}.
- **NFL_TEAM** historical OOS panel: rows=1,632, seasons={2023: 544, 2024: 544, 2025: 544}.
- **NBA_F3_PROPS** Dec-2026 real Kalshi ask panel: rows=26,267, ET dates=17, markets={'player_rebounds': 7309, 'player_points': 7009, 'player_threes': 6807, 'player_assists': 5142}.
- **NHL_F3_PROPS** Dec-2026 real Kalshi ask panel: rows=4,187, ET dates=14, markets={'points': 4187}.
- **NCAAB_F3_TEAM** Dec-2026 real Kalshi ask panel: rows=20,646, ET dates=19, markets={'total': 11359, 'spread': 9287}.
- **NFL_F3_TEAM** Dec-2026 real Kalshi ask panel: rows=0, ET dates=0, markets={}.
- NFL F3 note: `results.jsonl` has 0 settled KXNFL tickers in Dec-2026, so NFL F3 team markets cannot be scored (not testable; fail-closed for that panel).

## 3. Historical OOS walk-forward (F1/F2) — pooled ALL-market cells
| Panel | Fold | Model | n | dBrier_improve | CI_date | dLogLoss_improve | q_BH | p_Holm | pass_BH |
|---|---|---|---:|---:|---|---:|---:|---:|---|
| NBA_PROPS | F1 | M_OSI | 25219 | +0.00013 | [-0.00012, 0.00039] | +0.00029 | 0.404 | 1.000 | False |
| NBA_PROPS | F1 | M_FDD | 25219 | +0.00009 | [-0.00017, 0.00036] | +0.00020 | 0.575 | 1.000 | False |
| NBA_PROPS | F1 | M_STTR | 25219 | +0.00016 | [-0.00009, 0.00040] | +0.00033 | 0.324 | 1.000 | False |
| NBA_PROPS | F1 | M_DIM | 25219 | +0.00009 | [-0.00021, 0.00039] | +0.00021 | 0.617 | 1.000 | False |
| NBA_PROPS | F1 | M_JOINT | 25219 | +0.00015 | [-0.00017, 0.00048] | +0.00032 | 0.474 | 1.000 | False |
| NBA_PROPS | F1 | M_CREATIVE | 25219 | +0.00008 | [-0.00022, 0.00040] | +0.00018 | 0.749 | 1.000 | False |
| NBA_PROPS | F1 | M_GBDT_JOINT | 25219 | -0.00343 | [-0.00430, -0.00261] | -0.00732 | 0.000 | 0.000 | False |
| NBA_PROPS | F1 | M_GBDT_CRE | 25219 | -0.00350 | [-0.00439, -0.00261] | -0.00749 | 0.000 | 0.000 | False |
| NBA_PROPS | F2 | M_OSI | 23864 | +0.00028 | [0.00004, 0.00053] | +0.00059 | 0.062 | 1.000 | False |
| NBA_PROPS | F2 | M_FDD | 23864 | +0.00026 | [0.00001, 0.00051] | +0.00053 | 0.091 | 1.000 | False |
| NBA_PROPS | F2 | M_STTR | 23864 | +0.00023 | [-0.00006, 0.00051] | +0.00048 | 0.173 | 1.000 | False |
| NBA_PROPS | F2 | M_DIM | 23864 | +0.00028 | [0.00004, 0.00053] | +0.00058 | 0.055 | 1.000 | False |
| NBA_PROPS | F2 | M_JOINT | 23864 | +0.00024 | [-0.00008, 0.00054] | +0.00050 | 0.181 | 1.000 | False |
| NBA_PROPS | F2 | M_CREATIVE | 23864 | +0.00021 | [-0.00012, 0.00053] | +0.00044 | 0.333 | 1.000 | False |
| NBA_PROPS | F2 | M_GBDT_JOINT | 23864 | -0.00175 | [-0.00245, -0.00105] | -0.00365 | 0.000 | 0.000 | False |
| NBA_PROPS | F2 | M_GBDT_CRE | 23864 | -0.00207 | [-0.00281, -0.00136] | -0.00431 | 0.000 | 0.000 | False |
| NHL_PROPS | F1 | M_OSI | 3020 | -0.00024 | [-0.00166, 0.00127] | -0.00052 | 0.882 | 1.000 | False |
| NHL_PROPS | F1 | M_FDD | 3020 | -0.00003 | [-0.00141, 0.00135] | -0.00008 | 0.985 | 1.000 | False |
| NHL_PROPS | F1 | M_STTR | 3020 | -0.00012 | [-0.00140, 0.00126] | -0.00027 | 0.913 | 1.000 | False |
| NHL_PROPS | F1 | M_DIM | 3020 | -0.00022 | [-0.00196, 0.00145] | -0.00050 | 0.862 | 1.000 | False |
| NHL_PROPS | F1 | M_JOINT | 3020 | -0.00065 | [-0.00259, 0.00120] | -0.00138 | 0.617 | 1.000 | False |
| NHL_PROPS | F1 | M_CREATIVE | 3020 | -0.00017 | [-0.00184, 0.00164] | -0.00036 | 0.917 | 1.000 | False |
| NHL_PROPS | F1 | M_GBDT_JOINT | 3020 | -0.00556 | [-0.00862, -0.00254] | -0.01214 | 0.000 | 0.000 | False |
| NHL_PROPS | F1 | M_GBDT_CRE | 3020 | -0.00550 | [-0.00860, -0.00232] | -0.01207 | 0.002 | 0.468 | False |
| NHL_PROPS | F2 | M_OSI | 3088 | +0.00048 | [-0.00062, 0.00147] | +0.00103 | 0.478 | 1.000 | False |
| NHL_PROPS | F2 | M_FDD | 3088 | +0.00088 | [-0.00004, 0.00176] | +0.00187 | 0.117 | 1.000 | False |
| NHL_PROPS | F2 | M_STTR | 3088 | +0.00060 | [-0.00032, 0.00148] | +0.00129 | 0.348 | 1.000 | False |
| NHL_PROPS | F2 | M_DIM | 3088 | +0.00090 | [-0.00014, 0.00191] | +0.00192 | 0.164 | 1.000 | False |
| NHL_PROPS | F2 | M_JOINT | 3088 | +0.00038 | [-0.00082, 0.00165] | +0.00085 | 0.673 | 1.000 | False |
| NHL_PROPS | F2 | M_CREATIVE | 3088 | +0.00026 | [-0.00128, 0.00166] | +0.00040 | 0.850 | 1.000 | False |
| NHL_PROPS | F2 | M_GBDT_JOINT | 3088 | -0.00263 | [-0.00590, 0.00066] | -0.00547 | 0.207 | 1.000 | False |
| NHL_PROPS | F2 | M_GBDT_CRE | 3088 | -0.00332 | [-0.00687, 0.00015] | -0.00699 | 0.114 | 1.000 | False |
| NFL_PROPS | F1 | M_OSI | 12384 | -0.00023 | [-0.00082, 0.00040] | -0.00049 | 0.548 | 1.000 | False |
| NFL_PROPS | F1 | M_FDD | 12384 | -0.00040 | [-0.00128, 0.00049] | -0.00082 | 0.475 | 1.000 | False |
| NFL_PROPS | F1 | M_STTR | 12384 | -0.00036 | [-0.00109, 0.00036] | -0.00074 | 0.447 | 1.000 | False |
| NFL_PROPS | F1 | M_DIM | 12384 | -0.00013 | [-0.00069, 0.00043] | -0.00029 | 0.763 | 1.000 | False |
| NFL_PROPS | F1 | M_JOINT | 12384 | -0.00044 | [-0.00130, 0.00038] | -0.00091 | 0.393 | 1.000 | False |
| NFL_PROPS | F1 | M_CREATIVE | 12384 | -0.00107 | [-0.00209, -0.00004] | -0.00221 | 0.082 | 1.000 | False |
| NFL_PROPS | F1 | M_GBDT_JOINT | 12384 | -0.00772 | [-0.01030, -0.00510] | -0.01642 | 0.000 | 0.000 | False |
| NFL_PROPS | F1 | M_GBDT_CRE | 12384 | -0.00821 | [-0.01098, -0.00535] | -0.01763 | 0.000 | 0.000 | False |
| NFL_PROPS | F2 | M_OSI | 14441 | -0.00023 | [-0.00073, 0.00022] | -0.00047 | 0.438 | 1.000 | False |
| NFL_PROPS | F2 | M_FDD | 14441 | -0.00035 | [-0.00096, 0.00022] | -0.00069 | 0.346 | 1.000 | False |
| NFL_PROPS | F2 | M_STTR | 14441 | -0.00007 | [-0.00057, 0.00044] | -0.00013 | 0.884 | 1.000 | False |
| NFL_PROPS | F2 | M_DIM | 14441 | -0.00035 | [-0.00070, -0.00002] | -0.00071 | 0.066 | 1.000 | False |
| NFL_PROPS | F2 | M_JOINT | 14441 | -0.00042 | [-0.00109, 0.00026] | -0.00084 | 0.335 | 1.000 | False |
| NFL_PROPS | F2 | M_CREATIVE | 14441 | -0.00051 | [-0.00125, 0.00026] | -0.00103 | 0.271 | 1.000 | False |
| NFL_PROPS | F2 | M_GBDT_JOINT | 14441 | -0.00549 | [-0.00824, -0.00269] | -0.01150 | 0.000 | 0.000 | False |
| NFL_PROPS | F2 | M_GBDT_CRE | 14441 | -0.00549 | [-0.00806, -0.00289] | -0.01171 | 0.000 | 0.000 | False |
| NCAAB_TEAM | F1 | M_OSI | 11512 | -0.00025 | [-0.00050, 0.00000] | -0.00050 | 0.104 | 1.000 | False |
| NCAAB_TEAM | F1 | M_FDD | 11512 | -0.00033 | [-0.00075, 0.00014] | -0.00066 | 0.237 | 1.000 | False |
| NCAAB_TEAM | F1 | M_STTR | 11512 | -0.00022 | [-0.00054, 0.00010] | -0.00044 | 0.294 | 1.000 | False |
| NCAAB_TEAM | F1 | M_DIM | 11512 | -0.00013 | [-0.00035, 0.00009] | -0.00025 | 0.369 | 1.000 | False |
| NCAAB_TEAM | F1 | M_JOINT | 11512 | -0.00054 | [-0.00099, -0.00003] | -0.00109 | 0.078 | 1.000 | False |
| NCAAB_TEAM | F1 | M_CREATIVE | 11512 | -0.00056 | [-0.00117, 0.00013] | -0.00112 | 0.178 | 1.000 | False |
| NCAAB_TEAM | F1 | M_GBDT_JOINT | 11512 | -0.00330 | [-0.00424, -0.00230] | -0.00673 | 0.000 | 0.000 | False |
| NCAAB_TEAM | F1 | M_GBDT_CRE | 11512 | -0.00461 | [-0.00585, -0.00332] | -0.00951 | 0.000 | 0.000 | False |
| NCAAB_TEAM | F2 | M_OSI | 11251 | -0.00016 | [-0.00026, -0.00005] | -0.00031 | 0.010 | 1.000 | False |
| NCAAB_TEAM | F2 | M_FDD | 11251 | -0.00009 | [-0.00022, 0.00004] | -0.00018 | 0.271 | 1.000 | False |
| NCAAB_TEAM | F2 | M_STTR | 11251 | -0.00005 | [-0.00017, 0.00008] | -0.00010 | 0.548 | 1.000 | False |
| NCAAB_TEAM | F2 | M_DIM | 11251 | -0.00002 | [-0.00021, 0.00016] | -0.00004 | 0.913 | 1.000 | False |
| NCAAB_TEAM | F2 | M_JOINT | 11251 | -0.00009 | [-0.00031, 0.00014] | -0.00018 | 0.576 | 1.000 | False |
| NCAAB_TEAM | F2 | M_CREATIVE | 11251 | -0.00020 | [-0.00050, 0.00010] | -0.00041 | 0.295 | 1.000 | False |
| NCAAB_TEAM | F2 | M_GBDT_JOINT | 11251 | -0.00278 | [-0.00393, -0.00159] | -0.00568 | 0.000 | 0.000 | False |
| NCAAB_TEAM | F2 | M_GBDT_CRE | 11251 | -0.00329 | [-0.00439, -0.00214] | -0.00670 | 0.000 | 0.000 | False |
| NFL_TEAM | F1 | M_OSI | 544 | -0.00380 | [-0.00833, 0.00035] | -0.00772 | 0.130 | 1.000 | False |
| NFL_TEAM | F1 | M_FDD | 544 | -0.00211 | [-0.00563, 0.00143] | -0.00424 | 0.358 | 1.000 | False |
| NFL_TEAM | F1 | M_STTR | 544 | -0.00325 | [-0.00683, 0.00005] | -0.00653 | 0.110 | 1.000 | False |
| NFL_TEAM | F1 | M_DIM | 544 | -0.00587 | [-0.01115, -0.00073] | -0.01184 | 0.059 | 1.000 | False |
| NFL_TEAM | F1 | M_JOINT | 544 | -0.00651 | [-0.01208, -0.00129] | -0.01330 | 0.033 | 1.000 | False |
| NFL_TEAM | F1 | M_CREATIVE | 544 | -0.00695 | [-0.01255, -0.00162] | -0.01427 | 0.035 | 1.000 | False |
| NFL_TEAM | F1 | M_GBDT_JOINT | 544 | -0.00252 | [-0.00637, 0.00093] | -0.00506 | 0.261 | 1.000 | False |
| NFL_TEAM | F1 | M_GBDT_CRE | 544 | -0.00252 | [-0.00620, 0.00091] | -0.00506 | 0.248 | 1.000 | False |
| NFL_TEAM | F2 | M_OSI | 544 | +0.00074 | [-0.00118, 0.00330] | +0.00149 | 0.673 | 1.000 | False |
| NFL_TEAM | F2 | M_FDD | 544 | -0.00050 | [-0.00425, 0.00317] | -0.00102 | 0.845 | 1.000 | False |
| NFL_TEAM | F2 | M_STTR | 544 | -0.00111 | [-0.00267, 0.00021] | -0.00223 | 0.170 | 1.000 | False |
| NFL_TEAM | F2 | M_DIM | 544 | -0.00053 | [-0.00178, 0.00078] | -0.00105 | 0.513 | 1.000 | False |
| NFL_TEAM | F2 | M_JOINT | 544 | -0.00168 | [-0.00552, 0.00265] | -0.00336 | 0.505 | 1.000 | False |
| NFL_TEAM | F2 | M_CREATIVE | 544 | -0.00140 | [-0.00573, 0.00301] | -0.00279 | 0.601 | 1.000 | False |
| NFL_TEAM | F2 | M_GBDT_JOINT | 544 | -0.00106 | [-0.00433, 0.00272] | -0.00213 | 0.651 | 1.000 | False |
| NFL_TEAM | F2 | M_GBDT_CRE | 544 | -0.00251 | [-0.00638, 0.00153] | -0.00510 | 0.310 | 1.000 | False |

- Historical ROI (taker ceil fee on real reference-side ask: NBA consensus ask po, NHL/NFL real-vig book_contract over implied, NCAAB closing consensus ask) cells are included in the formal multiplicity table (families `hist_roi`, cells: all, ask_35_70, main_35_70, alt_35_70, alt).

## 4. F3 zero-refit Dec-2026 real Kalshi asks/mids
### NBA_F3_PROPS
| Market | Model | n | dates | dBrier_improve vs mid | CI_date | dLogLoss_improve | q_BH | p_Holm |
|---|---|---:|---:|---:|---|---:|---:|---:|
| ALL | M_OSI | 26267 | 17 | -0.00013 | [-0.00033, 0.00005] | -0.00042 | 0.272 | 1.000 |
| player_assists | M_OSI | 5142 | 17 | -0.00006 | [-0.00027, 0.00015] | -0.00015 | 0.680 | 1.000 |
| player_points | M_OSI | 7009 | 17 | -0.00003 | [-0.00033, 0.00021] | -0.00013 | 0.913 | 1.000 |
| player_rebounds | M_OSI | 7309 | 17 | -0.00000 | [-0.00032, 0.00027] | -0.00015 | 1.000 | 1.000 |
| player_threes | M_OSI | 6807 | 17 | -0.00041 | [-0.00074, -0.00003] | -0.00121 | 0.073 | 1.000 |
| ALL | M_FDD | 26267 | 17 | -0.00013 | [-0.00032, 0.00004] | -0.00045 | 0.218 | 1.000 |
| player_assists | M_FDD | 5142 | 17 | -0.00015 | [-0.00035, 0.00015] | -0.00046 | 0.386 | 1.000 |
| player_points | M_FDD | 7009 | 17 | -0.00001 | [-0.00029, 0.00021] | -0.00008 | 0.989 | 1.000 |
| player_rebounds | M_FDD | 7309 | 17 | +0.00006 | [-0.00029, 0.00033] | -0.00001 | 0.835 | 1.000 |
| player_threes | M_FDD | 6807 | 17 | -0.00044 | [-0.00074, -0.00010] | -0.00130 | 0.035 | 1.000 |
| ALL | M_STTR | 26267 | 17 | -0.00017 | [-0.00036, -0.00000] | -0.00060 | 0.093 | 1.000 |
| player_assists | M_STTR | 5142 | 17 | -0.00031 | [-0.00056, -0.00003] | -0.00107 | 0.068 | 1.000 |
| player_points | M_STTR | 7009 | 17 | -0.00003 | [-0.00029, 0.00019] | -0.00012 | 0.956 | 1.000 |
| player_rebounds | M_STTR | 7309 | 17 | -0.00003 | [-0.00045, 0.00028] | -0.00029 | 0.913 | 1.000 |
| player_threes | M_STTR | 6807 | 17 | -0.00035 | [-0.00071, 0.00006] | -0.00107 | 0.164 | 1.000 |
| ALL | M_DIM | 26267 | 17 | -0.00016 | [-0.00036, 0.00002] | -0.00052 | 0.158 | 1.000 |
| player_assists | M_DIM | 5142 | 17 | -0.00016 | [-0.00033, 0.00010] | -0.00047 | 0.303 | 1.000 |
| player_points | M_DIM | 7009 | 17 | -0.00006 | [-0.00037, 0.00020] | -0.00025 | 0.777 | 1.000 |
| player_rebounds | M_DIM | 7309 | 17 | +0.00004 | [-0.00024, 0.00025] | -0.00003 | 0.882 | 1.000 |
| player_threes | M_DIM | 6807 | 17 | -0.00046 | [-0.00085, -0.00005] | -0.00137 | 0.055 | 1.000 |
| ALL | M_JOINT | 26267 | 17 | -0.00021 | [-0.00041, -0.00003] | -0.00073 | 0.039 | 1.000 |
| player_assists | M_JOINT | 5142 | 17 | -0.00028 | [-0.00074, 0.00017] | -0.00098 | 0.344 | 1.000 |
| player_points | M_JOINT | 7009 | 17 | -0.00005 | [-0.00040, 0.00021] | -0.00021 | 0.848 | 1.000 |
| player_rebounds | M_JOINT | 7309 | 17 | -0.00010 | [-0.00046, 0.00020] | -0.00047 | 0.628 | 1.000 |
| player_threes | M_JOINT | 6807 | 17 | -0.00045 | [-0.00078, -0.00005] | -0.00136 | 0.071 | 1.000 |
| ALL | M_CREATIVE | 26267 | 17 | -0.00017 | [-0.00036, -0.00000] | -0.00058 | 0.089 | 1.000 |
| player_assists | M_CREATIVE | 5142 | 17 | -0.00015 | [-0.00063, 0.00034] | -0.00056 | 0.694 | 1.000 |
| player_points | M_CREATIVE | 7009 | 17 | -0.00003 | [-0.00033, 0.00022] | -0.00013 | 0.923 | 1.000 |
| player_rebounds | M_CREATIVE | 7309 | 17 | -0.00002 | [-0.00034, 0.00023] | -0.00023 | 0.949 | 1.000 |
| player_threes | M_CREATIVE | 6807 | 17 | -0.00048 | [-0.00074, -0.00014] | -0.00143 | 0.012 | 1.000 |
| ALL | M_GBDT_JOINT | 26267 | 17 | -0.04554 | [-0.04868, -0.04248] | -0.11649 | 0.000 | 0.000 |
| ALL | M_GBDT_CRE | 26267 | 17 | -0.04615 | [-0.04923, -0.04302] | -0.11788 | 0.000 | 0.000 |

| Model | ROI cell | n | dates | hit | avg_ask | ROI_net_fee | CI_date | q_BH |
|---|---|---:|---:|---:|---:|---:|---|---:|
| M_OSI | all_valid | 26267 | 17 | 0.4980 | 0.5079 | -0.0901 | [-0.11144, -0.06748] | 0.000 |
| M_OSI | ask_35_70 | 2035 | 17 | 0.5523 | 0.5608 | -0.0555 | [-0.06958, -0.04080] | 0.000 |
| M_OSI | main_35_70 | 1965 | 17 | 0.5496 | 0.5588 | -0.0555 | [-0.07161, -0.04035] | 0.000 |
| M_OSI | alt_35_70 | 70 | 11 | 0.6286 | 0.6161 | -0.0567 | [-0.12687, 0.09377] | 0.435 |
| M_OSI | model_edge_pos | 1296 | 17 | 0.5324 | 0.5458 | -0.0837 | [-0.14005, -0.02088] | 0.018 |
| M_OSI | edge_35_70 | 456 | 17 | 0.5614 | 0.5893 | -0.0903 | [-0.14873, -0.03046] | 0.007 |
| M_FDD | all_valid | 26267 | 17 | 0.4980 | 0.5079 | -0.0901 | [-0.11084, -0.06757] | 0.000 |
| M_FDD | ask_35_70 | 2035 | 17 | 0.5523 | 0.5608 | -0.0555 | [-0.06963, -0.04167] | 0.000 |
| M_FDD | main_35_70 | 1965 | 17 | 0.5496 | 0.5588 | -0.0555 | [-0.07154, -0.03993] | 0.000 |
| M_FDD | alt_35_70 | 70 | 11 | 0.6286 | 0.6161 | -0.0567 | [-0.12333, 0.07943] | 0.446 |
| M_FDD | model_edge_pos | 1271 | 17 | 0.5287 | 0.5397 | -0.0691 | [-0.13293, -0.01098] | 0.047 |
| M_FDD | edge_35_70 | 437 | 17 | 0.5629 | 0.5993 | -0.1008 | [-0.17295, -0.03003] | 0.012 |
| M_STTR | all_valid | 26267 | 17 | 0.4980 | 0.5079 | -0.0901 | [-0.11104, -0.06852] | 0.000 |
| M_STTR | ask_35_70 | 2035 | 17 | 0.5523 | 0.5608 | -0.0555 | [-0.06939, -0.04105] | 0.000 |
| M_STTR | main_35_70 | 1965 | 17 | 0.5496 | 0.5588 | -0.0555 | [-0.07199, -0.04062] | 0.000 |
| M_STTR | alt_35_70 | 70 | 11 | 0.6286 | 0.6161 | -0.0567 | [-0.12621, 0.08546] | 0.429 |
| M_STTR | model_edge_pos | 1279 | 17 | 0.5152 | 0.5371 | -0.1118 | [-0.15467, -0.05845] | 0.000 |
| M_STTR | edge_35_70 | 382 | 17 | 0.5628 | 0.5941 | -0.1082 | [-0.19213, -0.01151] | 0.077 |
| M_DIM | all_valid | 26267 | 17 | 0.4980 | 0.5079 | -0.0901 | [-0.11108, -0.06813] | 0.000 |
| M_DIM | ask_35_70 | 2035 | 17 | 0.5523 | 0.5608 | -0.0555 | [-0.06965, -0.04189] | 0.000 |
| M_DIM | main_35_70 | 1965 | 17 | 0.5496 | 0.5588 | -0.0555 | [-0.07204, -0.03999] | 0.000 |
| M_DIM | alt_35_70 | 70 | 11 | 0.6286 | 0.6161 | -0.0567 | [-0.12359, 0.08503] | 0.449 |
| M_DIM | model_edge_pos | 1285 | 17 | 0.5105 | 0.5403 | -0.1083 | [-0.15761, -0.05158] | 0.000 |
| M_DIM | edge_35_70 | 437 | 17 | 0.5675 | 0.6080 | -0.1074 | [-0.18157, -0.02672] | 0.025 |
| M_JOINT | all_valid | 26267 | 17 | 0.4980 | 0.5079 | -0.0901 | [-0.11106, -0.06788] | 0.000 |
| M_JOINT | ask_35_70 | 2035 | 17 | 0.5523 | 0.5608 | -0.0555 | [-0.06931, -0.04125] | 0.000 |
| M_JOINT | main_35_70 | 1965 | 17 | 0.5496 | 0.5588 | -0.0555 | [-0.07067, -0.03996] | 0.000 |
| M_JOINT | alt_35_70 | 70 | 11 | 0.6286 | 0.6161 | -0.0567 | [-0.12784, 0.08488] | 0.446 |
| M_JOINT | model_edge_pos | 2150 | 17 | 0.5409 | 0.5500 | -0.0567 | [-0.08968, -0.02934] | 0.002 |
| M_JOINT | edge_35_70 | 587 | 17 | 0.5843 | 0.5930 | -0.0623 | [-0.13266, 0.00108] | 0.107 |
| M_CREATIVE | all_valid | 26267 | 17 | 0.4980 | 0.5079 | -0.0901 | [-0.11170, -0.06813] | 0.000 |
| M_CREATIVE | ask_35_70 | 2035 | 17 | 0.5523 | 0.5608 | -0.0555 | [-0.06886, -0.04204] | 0.000 |
| M_CREATIVE | main_35_70 | 1965 | 17 | 0.5496 | 0.5588 | -0.0555 | [-0.07151, -0.04054] | 0.000 |
| M_CREATIVE | alt_35_70 | 70 | 11 | 0.6286 | 0.6161 | -0.0567 | [-0.12429, 0.07333] | 0.449 |
| M_CREATIVE | model_edge_pos | 2039 | 17 | 0.5493 | 0.5543 | -0.0541 | [-0.09522, -0.01137] | 0.033 |
| M_CREATIVE | edge_35_70 | 514 | 17 | 0.6070 | 0.5986 | -0.0284 | [-0.09326, 0.04627] | 0.514 |

### NHL_F3_PROPS
| Market | Model | n | dates | dBrier_improve vs mid | CI_date | dLogLoss_improve | q_BH | p_Holm |
|---|---|---:|---:|---:|---|---:|---:|---:|
| ALL | M_OSI | 4187 | 14 | -0.00057 | [-0.00144, 0.00024] | -0.00156 | 0.244 | 1.000 |
| points | M_OSI | 4187 | 14 | -0.00057 | [-0.00146, 0.00019] | -0.00156 | 0.253 | 1.000 |
| ALL | M_FDD | 4187 | 14 | -0.00057 | [-0.00165, 0.00047] | -0.00149 | 0.419 | 1.000 |
| points | M_FDD | 4187 | 14 | -0.00057 | [-0.00164, 0.00046] | -0.00149 | 0.390 | 1.000 |
| ALL | M_STTR | 4187 | 14 | -0.00024 | [-0.00097, 0.00046] | -0.00058 | 0.616 | 1.000 |
| points | M_STTR | 4187 | 14 | -0.00024 | [-0.00095, 0.00044] | -0.00058 | 0.563 | 1.000 |
| ALL | M_DIM | 4187 | 14 | -0.00050 | [-0.00146, 0.00036] | -0.00132 | 0.398 | 1.000 |
| points | M_DIM | 4187 | 14 | -0.00050 | [-0.00142, 0.00035] | -0.00132 | 0.356 | 1.000 |
| ALL | M_JOINT | 4187 | 14 | -0.00114 | [-0.00253, 0.00013] | -0.00330 | 0.142 | 1.000 |
| points | M_JOINT | 4187 | 14 | -0.00114 | [-0.00253, 0.00022] | -0.00330 | 0.149 | 1.000 |
| ALL | M_CREATIVE | 4187 | 14 | +0.00009 | [-0.00071, 0.00088] | +0.00020 | 0.913 | 1.000 |
| points | M_CREATIVE | 4187 | 14 | +0.00009 | [-0.00073, 0.00090] | +0.00020 | 0.897 | 1.000 |
| ALL | M_GBDT_JOINT | 4187 | 14 | -0.01830 | [-0.02241, -0.01346] | -0.05361 | 0.000 | 0.000 |
| ALL | M_GBDT_CRE | 4187 | 14 | -0.01755 | [-0.02117, -0.01320] | -0.05179 | 0.000 | 0.000 |

| Model | ROI cell | n | dates | hit | avg_ask | ROI_net_fee | CI_date | q_BH |
|---|---|---:|---:|---:|---:|---:|---|---:|
| M_OSI | all_valid | 4187 | 14 | 0.4994 | 0.5088 | -0.0922 | [-0.13556, -0.04785] | 0.000 |
| M_OSI | ask_35_70 | 397 | 14 | 0.5516 | 0.5656 | -0.0440 | [-0.09806, 0.00354] | 0.127 |
| M_OSI | main_35_70 | 395 | 14 | 0.5519 | 0.5650 | -0.0428 | [-0.09728, 0.00862] | 0.170 |
| M_OSI | model_edge_pos | 890 | 14 | 0.7191 | 0.7318 | -0.0549 | [-0.09682, -0.01584] | 0.021 |
| M_OSI | edge_35_70 | 224 | 14 | 0.6295 | 0.6577 | -0.0717 | [-0.15249, 0.01339] | 0.180 |
| M_FDD | all_valid | 4187 | 14 | 0.4994 | 0.5088 | -0.0922 | [-0.13711, -0.04997] | 0.000 |
| M_FDD | ask_35_70 | 397 | 14 | 0.5516 | 0.5656 | -0.0440 | [-0.09713, 0.00501] | 0.139 |
| M_FDD | main_35_70 | 395 | 14 | 0.5519 | 0.5650 | -0.0428 | [-0.09856, 0.00378] | 0.150 |
| M_FDD | model_edge_pos | 1190 | 14 | 0.7487 | 0.7533 | -0.0397 | [-0.07738, -0.00591] | 0.053 |
| M_FDD | edge_35_70 | 259 | 14 | 0.6216 | 0.6583 | -0.0832 | [-0.15712, -0.01595] | 0.010 |
| M_STTR | all_valid | 4187 | 14 | 0.4994 | 0.5088 | -0.0922 | [-0.13465, -0.04904] | 0.002 |
| M_STTR | ask_35_70 | 397 | 14 | 0.5516 | 0.5656 | -0.0440 | [-0.09595, 0.00464] | 0.139 |
| M_STTR | main_35_70 | 395 | 14 | 0.5519 | 0.5650 | -0.0428 | [-0.09729, 0.00684] | 0.148 |
| M_STTR | model_edge_pos | 684 | 14 | 0.6857 | 0.7044 | -0.0638 | [-0.12388, -0.00830] | 0.055 |
| M_STTR | edge_35_70 | 240 | 14 | 0.6292 | 0.6577 | -0.0713 | [-0.15397, 0.00306] | 0.123 |
| M_DIM | all_valid | 4187 | 14 | 0.4994 | 0.5088 | -0.0922 | [-0.13314, -0.04616] | 0.000 |
| M_DIM | ask_35_70 | 397 | 14 | 0.5516 | 0.5656 | -0.0440 | [-0.09611, 0.00327] | 0.123 |
| M_DIM | main_35_70 | 395 | 14 | 0.5519 | 0.5650 | -0.0428 | [-0.09872, 0.00666] | 0.150 |
| M_DIM | model_edge_pos | 1098 | 14 | 0.7395 | 0.7445 | -0.0416 | [-0.07780, -0.00771] | 0.039 |
| M_DIM | edge_35_70 | 259 | 14 | 0.6216 | 0.6583 | -0.0832 | [-0.15875, -0.01350] | 0.014 |
| M_JOINT | all_valid | 4187 | 14 | 0.4994 | 0.5088 | -0.0922 | [-0.13476, -0.04818] | 0.002 |
| M_JOINT | ask_35_70 | 397 | 14 | 0.5516 | 0.5656 | -0.0440 | [-0.09574, 0.00390] | 0.128 |
| M_JOINT | main_35_70 | 395 | 14 | 0.5519 | 0.5650 | -0.0428 | [-0.09837, 0.00476] | 0.152 |
| M_JOINT | model_edge_pos | 1505 | 14 | 0.7741 | 0.7797 | -0.0362 | [-0.06592, -0.00663] | 0.037 |
| M_JOINT | edge_35_70 | 259 | 14 | 0.6216 | 0.6583 | -0.0832 | [-0.16384, -0.01482] | 0.007 |
| M_CREATIVE | all_valid | 4187 | 14 | 0.4994 | 0.5088 | -0.0922 | [-0.13537, -0.04897] | 0.000 |
| M_CREATIVE | ask_35_70 | 397 | 14 | 0.5516 | 0.5656 | -0.0440 | [-0.09748, 0.00395] | 0.139 |
| M_CREATIVE | main_35_70 | 395 | 14 | 0.5519 | 0.5650 | -0.0428 | [-0.09773, 0.00701] | 0.169 |
| M_CREATIVE | model_edge_pos | 698 | 14 | 0.7822 | 0.7679 | -0.0095 | [-0.05377, 0.03361] | 0.751 |
| M_CREATIVE | edge_35_70 | 165 | 14 | 0.6667 | 0.6572 | -0.0179 | [-0.11755, 0.06671] | 0.866 |

### NCAAB_F3_TEAM
| Market | Model | n | dates | dBrier_improve vs mid | CI_date | dLogLoss_improve | q_BH | p_Holm |
|---|---|---:|---:|---:|---|---:|---:|---:|
| ALL | M_OSI | 20646 | 19 | +0.00001 | [-0.00004, 0.00007] | +0.00001 | 0.862 | 1.000 |
| spread | M_OSI | 9287 | 19 | -0.00000 | [-0.00005, 0.00004] | -0.00001 | 0.972 | 1.000 |
| total | M_OSI | 11359 | 19 | +0.00002 | [-0.00005, 0.00012] | +0.00003 | 0.783 | 1.000 |
| ALL | M_FDD | 20646 | 19 | +0.00014 | [0.00007, 0.00021] | +0.00038 | 0.000 | 0.000 |
| spread | M_FDD | 9287 | 19 | +0.00008 | [0.00001, 0.00016] | +0.00024 | 0.035 | 1.000 |
| total | M_FDD | 11359 | 19 | +0.00018 | [0.00007, 0.00030] | +0.00048 | 0.014 | 1.000 |
| ALL | M_STTR | 20646 | 19 | -0.00001 | [-0.00012, 0.00008] | +0.00002 | 0.897 | 1.000 |
| spread | M_STTR | 9287 | 19 | -0.00002 | [-0.00018, 0.00013] | +0.00001 | 0.949 | 1.000 |
| total | M_STTR | 11359 | 19 | -0.00001 | [-0.00012, 0.00008] | +0.00002 | 0.913 | 1.000 |
| ALL | M_DIM | 20646 | 19 | -0.00009 | [-0.00025, 0.00003] | -0.00029 | 0.261 | 1.000 |
| spread | M_DIM | 9287 | 19 | -0.00016 | [-0.00045, 0.00009] | -0.00049 | 0.334 | 1.000 |
| total | M_DIM | 11359 | 19 | -0.00003 | [-0.00011, 0.00004] | -0.00013 | 0.429 | 1.000 |
| ALL | M_JOINT | 20646 | 19 | +0.00004 | [-0.00016, 0.00022] | +0.00012 | 0.778 | 1.000 |
| spread | M_JOINT | 9287 | 19 | -0.00010 | [-0.00047, 0.00015] | -0.00027 | 0.601 | 1.000 |
| total | M_JOINT | 11359 | 19 | +0.00016 | [0.00001, 0.00031] | +0.00045 | 0.078 | 1.000 |
| ALL | M_CREATIVE | 20646 | 19 | +0.00014 | [-0.00011, 0.00033] | +0.00038 | 0.385 | 1.000 |
| spread | M_CREATIVE | 9287 | 19 | +0.00014 | [-0.00020, 0.00042] | +0.00034 | 0.468 | 1.000 |
| total | M_CREATIVE | 11359 | 19 | +0.00013 | [-0.00018, 0.00038] | +0.00042 | 0.503 | 1.000 |
| ALL | M_GBDT_JOINT | 20646 | 19 | -0.12777 | [-0.13207, -0.12384] | -0.30176 | 0.000 | 0.000 |
| ALL | M_GBDT_CRE | 20646 | 19 | -0.12786 | [-0.13243, -0.12398] | -0.30194 | 0.000 | 0.000 |

| Model | ROI cell | n | dates | hit | avg_ask | ROI_net_fee | CI_date | q_BH |
|---|---|---:|---:|---:|---:|---:|---|---:|
| M_OSI | all_valid | 20646 | 19 | 0.4971 | 0.5071 | -0.1269 | [-0.14644, -0.11046] | 0.000 |
| M_OSI | ask_35_70 | 2571 | 19 | 0.5333 | 0.5336 | -0.0455 | [-0.05588, -0.03537] | 0.000 |
| M_OSI | main_35_70 | 1449 | 19 | 0.5300 | 0.5314 | -0.0469 | [-0.05889, -0.03196] | 0.000 |
| M_OSI | alt_35_70 | 1122 | 19 | 0.5374 | 0.5364 | -0.0437 | [-0.06487, -0.02197] | 0.000 |
| M_FDD | all_valid | 20646 | 19 | 0.4971 | 0.5071 | -0.1269 | [-0.14557, -0.11085] | 0.000 |
| M_FDD | ask_35_70 | 2571 | 19 | 0.5333 | 0.5336 | -0.0455 | [-0.05589, -0.03498] | 0.000 |
| M_FDD | main_35_70 | 1449 | 19 | 0.5300 | 0.5314 | -0.0469 | [-0.05950, -0.03122] | 0.000 |
| M_FDD | alt_35_70 | 1122 | 19 | 0.5374 | 0.5364 | -0.0437 | [-0.06498, -0.02115] | 0.002 |
| M_STTR | all_valid | 20646 | 19 | 0.4971 | 0.5071 | -0.1269 | [-0.14618, -0.11080] | 0.000 |
| M_STTR | ask_35_70 | 2571 | 19 | 0.5333 | 0.5336 | -0.0455 | [-0.05603, -0.03498] | 0.000 |
| M_STTR | main_35_70 | 1449 | 19 | 0.5300 | 0.5314 | -0.0469 | [-0.05938, -0.03096] | 0.000 |
| M_STTR | alt_35_70 | 1122 | 19 | 0.5374 | 0.5364 | -0.0437 | [-0.06606, -0.02161] | 0.000 |
| M_DIM | all_valid | 20646 | 19 | 0.4971 | 0.5071 | -0.1269 | [-0.14522, -0.11043] | 0.000 |
| M_DIM | ask_35_70 | 2571 | 19 | 0.5333 | 0.5336 | -0.0455 | [-0.05615, -0.03515] | 0.000 |
| M_DIM | main_35_70 | 1449 | 19 | 0.5300 | 0.5314 | -0.0469 | [-0.05932, -0.03237] | 0.000 |
| M_DIM | alt_35_70 | 1122 | 19 | 0.5374 | 0.5364 | -0.0437 | [-0.06576, -0.02172] | 0.002 |
| M_DIM | model_edge_pos | 310 | 18 | 0.4548 | 0.5049 | -0.1271 | [-0.32393, 0.03568] | 0.248 |
| M_DIM | edge_35_70 | 184 | 18 | 0.4565 | 0.5255 | -0.1753 | [-0.37233, -0.02105] | 0.059 |
| M_JOINT | all_valid | 20646 | 19 | 0.4971 | 0.5071 | -0.1269 | [-0.14648, -0.10857] | 0.000 |
| M_JOINT | ask_35_70 | 2571 | 19 | 0.5333 | 0.5336 | -0.0455 | [-0.05596, -0.03551] | 0.000 |
| M_JOINT | main_35_70 | 1449 | 19 | 0.5300 | 0.5314 | -0.0469 | [-0.05899, -0.03019] | 0.000 |
| M_JOINT | alt_35_70 | 1122 | 19 | 0.5374 | 0.5364 | -0.0437 | [-0.06473, -0.02101] | 0.000 |
| M_JOINT | model_edge_pos | 355 | 18 | 0.4789 | 0.5035 | -0.0947 | [-0.26450, 0.05043] | 0.294 |
| M_JOINT | edge_35_70 | 194 | 18 | 0.5103 | 0.5272 | -0.0826 | [-0.26393, 0.04826] | 0.350 |
| M_CREATIVE | all_valid | 20646 | 19 | 0.4971 | 0.5071 | -0.1269 | [-0.14717, -0.11105] | 0.000 |
| M_CREATIVE | ask_35_70 | 2571 | 19 | 0.5333 | 0.5336 | -0.0455 | [-0.05565, -0.03505] | 0.000 |
| M_CREATIVE | main_35_70 | 1449 | 19 | 0.5300 | 0.5314 | -0.0469 | [-0.05922, -0.03173] | 0.000 |
| M_CREATIVE | alt_35_70 | 1122 | 19 | 0.5374 | 0.5364 | -0.0437 | [-0.06647, -0.02036] | 0.002 |
| M_CREATIVE | model_edge_pos | 543 | 19 | 0.5359 | 0.5009 | +0.0517 | [-0.06891, 0.14490] | 0.457 |
| M_CREATIVE | edge_35_70 | 267 | 19 | 0.5506 | 0.5239 | +0.0229 | [-0.10655, 0.13042] | 0.857 |

- **NFL_F3_TEAM**: no settled quotes -> not testable.
## 5. Maker fill-conditional adverse-selection simulation (shadow_sim.parquet)
- shadow_sim rows=9989, games=435, ET dates=10 (<15 required -> diagnostic only; maker gate cannot qualify).
- Ask-crosses-bid pre-tip rows=1260, E[y | ask_crosses_bid_pretip]=0.526984126984127, mean ask=0.5346984126984127.
| Cell | n | fill_rate | adverse_vs_all | ROI_fill_ceil | dates | pass_15 |
|---|---:|---:|---:|---:|---:|---|
| KXNBA3PT_yes_bid | 691 | 0.11577424023154848 | -0.00808610709117219 | -0.06256812731632876 | 9 | False |
| KXNBA3PT_yes_bid+1c | 691 | 0.26049204052098407 | -0.017808329313394378 | -0.041372351160443986 | 9 | False |
| KXNBA3PT_no_bid | 692 | 0.05202312138728324 | -0.03853564547206162 | -0.09200968523002424 | 9 | False |
| KXNBA3PT_no_bid+1c | 692 | 0.21676300578034682 | -0.02853564547206161 | -0.05646469113961373 | 9 | False |
| KXNBAAST_yes_bid | 490 | 0.15714285714285714 | 0.029499072356215184 | 0.07262569832402233 | 9 | False |
| KXNBAAST_yes_bid+1c | 490 | 0.2897959183673469 | -0.0023282552457603023 | 0.0348650979425896 | 9 | False |
| KXNBAAST_no_bid | 490 | 0.08571428571428572 | -0.05102040816326531 | -0.13043478260869565 | 9 | False |
| KXNBAAST_no_bid+1c | 490 | 0.25918367346938775 | -0.045958540896673616 | -0.09252318011442104 | 9 | False |
| KXNBAPTS_yes_bid | 740 | 0.2418918918918919 | 0.0385701343801903 | -0.06316668212596234 | 9 | False |
| KXNBAPTS_yes_bid+1c | 740 | 0.37972972972972974 | 0.03660190439549871 | -0.04085473198567353 | 9 | False |
| KXNBAPTS_no_bid | 740 | 0.08243243243243244 | 0.017478954364200272 | -0.02565768106528096 | 9 | False |
| KXNBAPTS_no_bid+1c | 740 | 0.21891891891891893 | 0.038021354688021425 | -0.008955223880597026 | 9 | False |
| KXNBAREB_yes_bid | 846 | 0.16548463356973994 | 0.05060790273556226 | 0.012744651797906228 | 9 | False |
| KXNBAREB_yes_bid+1c | 846 | 0.3061465721040189 | 0.024932227059886625 | -0.01360968909976277 | 9 | False |
| KXNBAREB_no_bid | 847 | 0.07319952774498228 | -0.06074570590699624 | -0.14529914529914534 | 9 | False |
| KXNBAREB_no_bid+1c | 847 | 0.2066115702479339 | 0.0015584415584415368 | -0.045127534336167445 | 9 | False |
| KXNCAAMBGAME_yes_bid | 207 | 0.08695652173913043 | -0.17391304347826086 | -0.06029757243539547 | 10 | False |
| KXNCAAMBGAME_yes_bid+1c | 207 | 0.09178743961352658 | -0.20900076277650648 | -0.09842223891810664 | 10 | False |
| KXNCAAMBGAME_no_bid | 181 | 0.08839779005524862 | 0.13017955801104972 | -0.047619047619047616 | 10 | False |
| KXNCAAMBGAME_no_bid+1c | 181 | 0.09392265193370165 | 0.17062073448163798 | 0.04712041884816757 | 10 | False |
| KXNCAAMBSPREAD_yes_bid | 863 | 0.13557358053302435 | 0.12363946083528932 | 0.18293902032655787 | 10 | False |
| KXNCAAMBSPREAD_yes_bid+1c | 863 | 0.253765932792584 | 0.0875781097054451 | 0.11408199643493762 | 10 | False |
| KXNCAAMBSPREAD_no_bid | 880 | 0.14659090909090908 | 0.08472515856236784 | 0.04745894219578429 | 10 | False |
| KXNCAAMBSPREAD_no_bid+1c | 880 | 0.24772727272727274 | 0.034799833194328555 | -0.015625000000000007 | 10 | False |
| KXNCAAMBTOTAL_yes_bid | 871 | 0.1079219288174512 | 0.12042895180399149 | 0.14169215086646272 | 10 | False |
| KXNCAAMBTOTAL_yes_bid+1c | 871 | 0.18484500574052812 | 0.05884576163615751 | 0.06514738667327222 | 10 | False |
| KXNCAAMBTOTAL_no_bid | 887 | 0.1262683201803833 | -0.16953213077790308 | -0.14893617021276598 | 10 | False |
| KXNCAAMBTOTAL_no_bid+1c | 887 | 0.24689966178128522 | -0.13813943671397616 | -0.10588708057062492 | 10 | False |
| KXNHLPTS_yes_bid | 282 | 0.20921985815602837 | -0.12880153864647192 | -0.5447647951441578 | 6 | False |
| KXNHLPTS_yes_bid+1c | 282 | 0.3723404255319149 | -0.05906788247213779 | -0.23761118170266834 | 6 | False |
| KXNHLPTS_no_bid | 282 | 0.1347517730496454 | -0.03266144083613287 | 0.03819058212829068 | 6 | False |
| KXNHLPTS_no_bid+1c | 282 | 0.2624113475177305 | 0.0007667241709795602 | 0.014415376401494916 | 6 | False |
| ALL_yes_bid | 4990 | 0.1531062124248497 | 0.03214072123304201 | 0.011083948448959234 | 10 | False |
| ALL_yes_bid+1c | 4990 | 0.27374749498997997 | 0.013348512544855473 | 0.0013060513713539406 | 10 | False |
| ALL_no_bid | 4999 | 0.09921984396879376 | -0.006058469758467799 | -0.044943820224719114 | 10 | False |
| ALL_no_bid+1c | 4999 | 0.22844568913782756 | -0.009539911484923946 | -0.04255693618219579 | 10 | False |

## 6. Strongest counterargument tested head-on
- **Counterargument:** market close / Kalshi mid already prices all public box-score, rest, travel and standings information; any apparent composite lift is noise or overfitting to the training seasons, and the expensive December slate makes the seasonal DIM near-constant.
- **Tests:** (1) offset logistic anchored on market logit (incremental, not replacement); (2) two chronological folds with zero gid overlap; (3) within-market feature-permutation placebo on F2 (5 permutations, M_JOINT) checking whether the real OOS dBrier beats the 95th percentile of the placebo distribution; (4) exact taker ceil-fee ROI on real asks; (5) F3 composite dispersion diagnostics (DIM variance in December).
- Placebo NBA_PROPS F2 M_JOINT: real_dBrier=0.0002420317081627089, placebo_mean=0.00017541459687838896, placebo_p95=0.0002412266624658637, real_beats_placebo_p95=True.
- Placebo NHL_PROPS F2 M_JOINT: real_dBrier=0.0003831447611225791, placebo_mean=0.0004653965220466231, placebo_p95=0.0008172416669851752, real_beats_placebo_p95=False.
- Placebo NFL_PROPS F2 M_JOINT: real_dBrier=-0.0004212769069503208, placebo_mean=-0.00036698636832686887, placebo_p95=-0.00023842224727153844, real_beats_placebo_p95=False.
- Placebo NCAAB_TEAM F2 M_JOINT: real_dBrier=-9.184202312175671e-05, placebo_mean=-0.00017657339985275693, placebo_p95=-5.7573600290100653e-05, real_beats_placebo_p95=False.
- Placebo NFL_TEAM F2 M_JOINT: real_dBrier=-0.0016795408598283554, placebo_mean=-0.0010631708243053065, placebo_p95=-0.00035575927584499136, real_beats_placebo_p95=False.
- F3 composite dispersion: {"NBA_F3_PROPS": {"osi": {"std": 5.448025332572709, "p10": 9.269002868029313, "p50": 17.277543900266345, "p90": 23.63014467889682}, "fdd": {"std": 0.42146429516291817, "p10": 1.0075308926990354, "p50": 1.4486494420457126, "p90": 2.1772208706171408}, "sttr": {"std": 0.22721721066251876, "p10": -0.20801257358446104, "p50": 0.0874074820122097, "p90": 0.36346951968922964}, "dim": {"std": 0.10325015803455942, "p10": 0.0, "p50": 0.03666666666666665, "p90": 0.24166666666666667}, "cr1": {"std": 2.2714600250528334, "p10": 3.62423369398401, "p50": 6.731554364917924, "p90": 9.607153126703533}, "cr2": {"std": 0.03212847214264294, "p10": -0.00923680656821791, "p50": 0.0, "p90": 0.0412948320967011}, "cr3": {"std": 0.09403199644590304, "p10": 0.0, "p50": 0.029999999999999992, "p90": 0.18000000000000002}}, "NHL_F3_PROPS": {"osi": {"std": 4.095717274111807, "p10": 8.897947881661628, "p50": 14.345097544843599, "p90": 19.529601824284015}, "fdd": {"std": 0.24762584354559597, "p10": 0.032280746666666665, "p50": 0.04961786666666667, "p90": 0.79913376}, "sttr": {"std": 0.36592082255255737, "p10": -0.2535462764185549, "p50": 0.2656844656620285, "p90": 0.7071067811865483}, "dim": {"std": 0.025258167798379083, "p10": 0.0, "p50": 0.0, "p90": 0.05654189138906791}, "cr1": {"std": 4.315451283365791, "p10": 7.0082559943079445, "p50": 13.139386077183936, "p90": 18.16723103478238}, "cr2": {"std": 0.0110618375478408, "p10": 0.0, "p50": 0.0, "p90": 0.014330449798426213}, "cr3": {"std": 0.039240504304562475, "p
- OOS residual decile diagnostics (top-minus-bottom decile mean of y - p_market): {"NBA_PROPS": {"osi": 0.02045, "fdd": -0.0135, "sttr": -0.01157, "dim": -0.00516, "cr1": 0.02584, "cr2": -0.00413, "cr3": -0.00771}, "NHL_PROPS": {"osi": -0.00161, "fdd": 0.03126, "sttr": 0.02157, "dim": -0.01154, "cr1": -0.04802, "cr2": 0.03764, "cr3": -0.00014}, "NFL_PROPS": {"osi": 0.04663, "fdd": -3e-05, "sttr": 0.0128, "dim": 0.01631, "cr1": 0.04701, "cr2": -0.00503, "cr3": 0.00277}, "NCAAB_TEAM": {"osi": 0.00416, "fdd": -0.00343, "sttr": 0.01925, "dim": 0.03291, "cr1": 0.02134, "cr2": 0.01131, "cr3": 0.00637}, "NFL_TEAM": {"osi": -0.03895, "fdd": -0.03391, "sttr": 0.00208, "dim": -0.07311, "cr1": -0.06578, "cr2": -0.00937, "cr3": 0.02687}}

## 7. Multiplicity, verification and gates
- Formal tests: 764; BH q<=0.05 pass=10; Holm pass=2; by family={'f3_roi': 132, 'f3_score': 80, 'hist_roi': 228, 'hist_score': 288, 'maker_roi': 36}.
- Per-composite gates: {"M_OSI": {"composite": "osi", "hist_pass_panels": [], "f3_pass_panels": [], "f3_roi_pass_panels": [], "edge_panels": [], "fix_panels": [], "EDGE": false, "DEPLOYABLE_FIX": false}, "M_FDD": {"composite": "fdd", "hist_pass_panels": [], "f3_pass_panels": ["NCAAB_F3_TEAM"], "f3_roi_pass_panels": [], "edge_panels": [], "fix_panels": [], "EDGE": false, "DEPLOYABLE_FIX": false}, "M_STTR": {"composite": "sttr", "hist_pass_panels": [], "f3_pass_panels": [], "f3_roi_pass_panels": [], "edge_panels": [], "fix_panels": [], "EDGE": false, "DEPLOYABLE_FIX": false}, "M_DIM": {"composite": "dim", "hist_pass_panels": [], "f3_pass_panels": [], "f3_roi_pass_panels": [], "edge_panels": [], "fix_panels": [], "EDGE": false, "DEPLOYABLE_FIX": false}}
- Gates: {"verdict": "NO EDGE", "EDGE": false, "DEPLOYABLE_FIX": false, "f3_coverage_gate": true, "maker_gate_pass": false, "composites": {"M_OSI": {"composite": "osi", "hist_pass_panels": [], "f3_pass_panels": [], "f3_roi_pass_panels": [], "edge_panels": [], "fix_panels": [], "EDGE": false, "DEPLOYABLE_FIX": false}, "M_FDD": {"composite": "fdd", "hist_pass_panels": [], "f3_pass_panels": ["NCAAB_F3_TEAM"], "f3_roi_pass_panels": [], "edge_panels": [], "fix_panels": [], "EDGE": false, "DEPLOYABLE_FIX": false}, "M_STTR": {"composite": "sttr", "hist_pass_panels": [], "f3_pass_panels": [], "f3_roi_pass_panels": [], "edge_panels": [], "fix_panels": [], "EDGE": false, "DEPLOYABLE_FIX": false}, "M_DIM": {"composite": "dim", "hist_pass_panels": [], "f3_pass_panels": [], "f3_roi_pass_panels": [], "edge_panels": [], "fix_panels": [], "EDGE": false, "DEPLOYABLE_FIX": false}}, "nfl_f3_note": "results.jsonl contains 0 settled KXNFL tickers -> NFL_F3_TEAM not testable"}
- Frozen evaluator (primary F3 NBA props M_JOINT): ran=True, n=26267, brier_model=0.13609917773385705, brier_market=0.13588580823847415, roi_post_fee=-0.03835511012815615; blind_recompute ran=True, rc=0; tmp preds deleted=True; preds_csv written=True, deleted=True.

## 8. Verdict
- **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False). No individual composite (OSI, FDD, STTR, DIM) improves OOS log-loss and beats both B1_market_close (F1/F2) and Kalshi mid/ask (F3) with game/date-clustered 95% CI > 0 and BH/Holm q<=0.05, and no real-ask cell has positive post-fee ROI with 95% CI > 0; fail-closed to NO EDGE.

## 9. Artifacts and compliance
- Script: `research/freebuff_runs/fbq733_blaine_custom_composite_stats_osi_fdd_sttr_dim_multi_sport_wf.py`
- Metrics: `research/freebuff_runs/fbq733_blaine_custom_composite_stats_osi_fdd_sttr_dim_multi_sport_wf.json`
- Report: `research/freebuff_runs/fbq733_blaine_custom_composite_stats_osi_fdd_sttr_dim_multi_sport_wf.md`
- OOS predictions CSV: `research/freebuff_runs/fbq733_blaine_custom_composite_stats_osi_fdd_sttr_dim_multi_sport_wf_preds.csv` (deleted per disk hygiene (verdict not EDGE/DEPLOYABLE FIX))
- Read-only derived inputs only; zero SQLite opened; no live wiring, bets, trading APIs, credential reads, recorder/daemon touching, or git push.