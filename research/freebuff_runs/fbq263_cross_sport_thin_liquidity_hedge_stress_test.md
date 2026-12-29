## FBQ-263 — Cross-sport & thin-liquidity stress test of late-stage hedging (2026-12-23)

### Objective / hypothesis
FBQ-237 proved late-stage hedging is a DEPLOYABLE FIX on NBA using pregame single-leg asks. This study tests whether NBA, NHL, and NCAAB staggered high-multiple tickets survive real execution friction: empirical ask-gap / bid-ask slippage, partial maker fill rates `q_fill < 1`, and taker fallback on unfilled orders.

### Empirical friction calibration
- Historical `fs_parlay_legs` ask-gap (`ask - fair`) by sport and tier (all available seasons, Nov 28-29 excluded):

| Sport | Tier | n | median ask-gap | mean | q25 | q75 |
|---|---|---|---|---|---|---|
| NBA | prop | 779307 | 0.0000 | 0.0065 | 0.0000 | 0.0000 |
| NCAAB | game | 68286 | 0.0238 | 0.0256 | 0.0235 | 0.0240 |
| NHL | prop | 20302 | 0.0340 | 0.0333 | 0.0278 | 0.0381 |

- Dec-2026 real-ask forward panel (`ask - f_p_model`) by sport and tier:

| Sport | Tier | n | median ask-minus-model | mean | q25 | q75 |
|---|---|---|---|---|---|---|
| NBA | prop | 7146 | 0.0035 | 0.0045 | -0.0010 | 0.0081 |
| NCAAB | game | 51051 | 0.0121 | 0.0038 | -0.0516 | 0.0691 |
| NHL | game | 68 | 0.0000 | -0.0010 | -0.0179 | 0.0160 |
| NHL | prop | 776 | 0.0000 | -0.0044 | -0.0268 | 0.0150 |

- `real_kalshi_combos.jsonl` quote-implied spread (1 - yes_bid - no_bid over 50 vault quote snapshots): median 0.0725, mean 0.2336.
- Sport median ask-gap used for the empirical gate: NBA=0.0000, NHL=0.0340, NCAAB=0.0238.

### Data, ticket construction, and friction grid
- Read-only legs: `fs_parlay_legs.parquet` (NBA 779,307; NCAAB 68,286 settled legs) and `fs_nhl_dataset.parquet` (full-slate NHL prior-rate prop legs; `fs_parlay_legs` NHL covers only one game per date). Start times from `fs_nhl_dataset.parquet` (NHL), `fs_ncaab_features.parquet` (NCAAB), and `odds_hist.db` (`mode=ro`, NBA `events.commence_time`).
- NBA: usable legs 770828, seasons ['2023-24', '2024-25', '2025-26'], tickets 7200; qualifying final games {'2023-24': 48, '2024-25': 46, '2025-26': 60}.
- NHL: usable legs 558948, seasons ['2023-24', '2024-25', '2025-26'], tickets 7117; qualifying final games {'2023-24': 586, '2024-25': 598, '2025-26': 591}.
- NCAAB: usable legs 67332, seasons ['2024-25', '2025-26'], tickets 4483; qualifying final games {'2024-25': 3641, '2025-26': 3665}.
- Tickets: earlier same-date games tip >= 2.5 h before final game; earlier legs conditioned on having won and sampled to land the multiple within [0.65, 1.5]x targets [20, 50, 100, 250, 500, 1000]; leg K is an unresolved side with market-fair `p` and observed `y`. `x = payout/bankroll_before_stake` with $10 stake on $100 bankroll.
- Friction grid: extra slippage `slip in {0,1,2,4,6}c` and `q_fill in {0,0.3,0.5,0.7,1.0}`. Maker order rests at `1-p_final` + maker fee; unfilled orders (prob `1-q_fill`) fall back to taker at `min(1,(1-p_final)+slip)` + taker fee. Expected log-growth averages maker/taker branches; `s = clip(Kelly(p,c_eff,x),0,s_max)`.

### Break-even frontiers (mean dLogW)

Note: `slip*` is capped at 0.60 (mean dLogW stays positive at the 0.60 cap in every historical cell); `q_fill* = 0` means taker fallback alone remains positive.

| Sport | Fold | Empirical gap | q_fill* at gap | dlogw(q0) | dlogw(q1) | slip* (q=0) | slip* (q=0.3) | slip* (q=0.5) |
|---|---|---|---|---|---|---|---|---|
| NBA | F1 | 0.0000 | 0.0000 | +0.1869 | +0.1921 | 0.6000 | 0.6000 | 0.6000 |
| NBA | F2 | 0.0000 | 0.0000 | +0.2071 | +0.2130 | 0.6000 | 0.6000 | 0.6000 |
| NHL | F1 | 0.0340 | 0.0000 | +0.1359 | +0.1745 | 0.6000 | 0.6000 | 0.6000 |
| NHL | F2 | 0.0340 | 0.0000 | +0.1323 | +0.1702 | 0.6000 | 0.6000 | 0.6000 |
| NCAAB | F1 | 0.0238 | 0.0000 | +0.2307 | +0.2619 | 0.6000 | 0.6000 | 0.6000 |
| NCAAB | F2 | 0.0238 | 0.0000 | +0.2238 | +0.2541 | 0.6000 | 0.6000 | 0.6000 |

### Empirical-slippage gate cells (dLogW vs ride, date/game clustered 95% CIs)

| Sport | Fold | q_fill | n | dLogW | Date CI | Game CI | BH q | Holm q | Pass |
|---|---|---|---|---|---|---|---|---|---|
| NBA | F1 | 0.0 | 2400 | +0.1869 | [+0.1658, +0.2088] | [+0.1672, +0.2075] | +0.0000 | +0.0000 | True |
| NBA | F2 | 0.0 | 2400 | +0.2071 | [+0.1839, +0.2302] | [+0.1860, +0.2279] | +0.0000 | +0.0000 | True |
| NBA | F1 | 0.3 | 2400 | +0.1884 | [+0.1682, +0.2112] | [+0.1686, +0.2094] | +0.0000 | +0.0000 | True |
| NBA | F2 | 0.3 | 2400 | +0.2088 | [+0.1872, +0.2334] | [+0.1867, +0.2308] | +0.0000 | +0.0000 | True |
| NBA | F1 | 0.5 | 2400 | +0.1894 | [+0.1686, +0.2128] | [+0.1689, +0.2100] | +0.0000 | +0.0000 | True |
| NBA | F2 | 0.5 | 2400 | +0.2100 | [+0.1868, +0.2344] | [+0.1889, +0.2327] | +0.0000 | +0.0000 | True |
| NHL | F1 | 0.0 | 2374 | +0.1359 | [+0.1271, +0.1451] | [+0.1274, +0.1444] | +0.0000 | +0.0000 | True |
| NHL | F2 | 0.0 | 2379 | +0.1323 | [+0.1230, +0.1410] | [+0.1229, +0.1413] | +0.0000 | +0.0000 | True |
| NHL | F1 | 0.3 | 2374 | +0.1471 | [+0.1381, +0.1567] | [+0.1381, +0.1563] | +0.0000 | +0.0000 | True |
| NHL | F2 | 0.3 | 2379 | +0.1432 | [+0.1342, +0.1530] | [+0.1342, +0.1529] | +0.0000 | +0.0000 | True |
| NHL | F1 | 0.5 | 2374 | +0.1547 | [+0.1455, +0.1644] | [+0.1457, +0.1642] | +0.0000 | +0.0000 | True |
| NHL | F2 | 0.5 | 2379 | +0.1508 | [+0.1413, +0.1607] | [+0.1413, +0.1600] | +0.0000 | +0.0000 | True |
| NCAAB | F1 | 0.0 | 2234 | +0.2307 | [+0.2144, +0.2479] | [+0.2156, +0.2467] | +0.0000 | +0.0000 | True |
| NCAAB | F2 | 0.0 | 2249 | +0.2238 | [+0.2064, +0.2422] | [+0.2088, +0.2390] | +0.0000 | +0.0000 | True |
| NCAAB | F1 | 0.3 | 2234 | +0.2397 | [+0.2236, +0.2568] | [+0.2243, +0.2560] | +0.0000 | +0.0000 | True |
| NCAAB | F2 | 0.3 | 2249 | +0.2326 | [+0.2126, +0.2505] | [+0.2172, +0.2491] | +0.0000 | +0.0000 | True |
| NCAAB | F1 | 0.5 | 2234 | +0.2459 | [+0.2289, +0.2635] | [+0.2297, +0.2619] | +0.0000 | +0.0000 | True |
| NCAAB | F2 | 0.5 | 2249 | +0.2386 | [+0.2196, +0.2574] | [+0.2221, +0.2550] | +0.0000 | +0.0000 | True |

### Grid sensitivity (mean dLogW, date-clustered CI)

| Sport | Fold | slip | q=0.0 | q=0.3 | q=0.5 | q=0.7 | q=1.0 |
|---|---|---|---|---|---|---|---|
| NBA | F1 | 0c | +0.187 [+0.167, +0.209] | +0.188 [+0.167, +0.211] | +0.189 [+0.167, +0.212] | +0.190 [+0.169, +0.214] | +0.192 [+0.171, +0.215] |
| NBA | F1 | 1c | +0.179 [+0.158, +0.201] | +0.183 [+0.162, +0.204] | +0.185 [+0.164, +0.209] | +0.188 [+0.168, +0.211] | +0.192 [+0.171, +0.216] |
| NBA | F1 | 2c | +0.171 [+0.152, +0.193] | +0.177 [+0.159, +0.200] | +0.181 [+0.161, +0.202] | +0.185 [+0.165, +0.207] | +0.192 [+0.172, +0.213] |
| NBA | F1 | 4c | +0.158 [+0.139, +0.176] | +0.167 [+0.149, +0.187] | +0.174 [+0.153, +0.195] | +0.181 [+0.160, +0.202] | +0.192 [+0.172, +0.214] |
| NBA | F1 | 6c | +0.146 [+0.128, +0.165] | +0.158 [+0.139, +0.178] | +0.167 [+0.148, +0.187] | +0.176 [+0.155, +0.197] | +0.192 [+0.171, +0.216] |
| NBA | F2 | 0c | +0.207 [+0.184, +0.231] | +0.209 [+0.185, +0.232] | +0.210 [+0.187, +0.234] | +0.211 [+0.190, +0.236] | +0.213 [+0.190, +0.237] |
| NBA | F2 | 1c | +0.198 [+0.176, +0.221] | +0.202 [+0.181, +0.226] | +0.205 [+0.184, +0.230] | +0.208 [+0.185, +0.232] | +0.213 [+0.189, +0.236] |
| NBA | F2 | 2c | +0.190 [+0.168, +0.211] | +0.196 [+0.174, +0.219] | +0.201 [+0.179, +0.223] | +0.205 [+0.183, +0.228] | +0.213 [+0.190, +0.236] |
| NBA | F2 | 4c | +0.174 [+0.154, +0.194] | +0.185 [+0.165, +0.207] | +0.192 [+0.171, +0.214] | +0.200 [+0.178, +0.223] | +0.213 [+0.190, +0.238] |
| NBA | F2 | 6c | +0.160 [+0.141, +0.178] | +0.174 [+0.154, +0.195] | +0.184 [+0.163, +0.204] | +0.195 [+0.174, +0.217] | +0.213 [+0.190, +0.238] |
| NHL | F1 | 0c | +0.168 [+0.158, +0.178] | +0.170 [+0.160, +0.180] | +0.171 [+0.162, +0.182] | +0.173 [+0.163, +0.183] | +0.175 [+0.165, +0.185] |
| NHL | F1 | 1c | +0.158 [+0.149, +0.167] | +0.163 [+0.153, +0.173] | +0.166 [+0.156, +0.176] | +0.169 [+0.159, +0.180] | +0.175 [+0.164, +0.185] |
| NHL | F1 | 2c | +0.149 [+0.140, +0.158] | +0.156 [+0.146, +0.166] | +0.161 [+0.152, +0.171] | +0.167 [+0.157, +0.177] | +0.175 [+0.164, +0.185] |
| NHL | F1 | 4c | +0.131 [+0.122, +0.139] | +0.143 [+0.134, +0.153] | +0.152 [+0.142, +0.162] | +0.161 [+0.151, +0.171] | +0.175 [+0.164, +0.185] |
| NHL | F1 | 6c | +0.114 [+0.106, +0.122] | +0.130 [+0.122, +0.139] | +0.143 [+0.134, +0.153] | +0.155 [+0.146, +0.165] | +0.175 [+0.164, +0.185] |
| NHL | F2 | 0c | +0.164 [+0.154, +0.174] | +0.166 [+0.156, +0.176] | +0.167 [+0.157, +0.177] | +0.168 [+0.158, +0.178] | +0.170 [+0.161, +0.181] |
| NHL | F2 | 1c | +0.154 [+0.145, +0.164] | +0.159 [+0.149, +0.169] | +0.162 [+0.152, +0.172] | +0.165 [+0.155, +0.176] | +0.170 [+0.160, +0.181] |
| NHL | F2 | 2c | +0.145 [+0.135, +0.155] | +0.152 [+0.143, +0.162] | +0.157 [+0.147, +0.167] | +0.162 [+0.152, +0.172] | +0.170 [+0.160, +0.181] |
| NHL | F2 | 4c | +0.127 [+0.119, +0.136] | +0.140 [+0.130, +0.149] | +0.148 [+0.139, +0.158] | +0.157 [+0.147, +0.167] | +0.170 [+0.160, +0.182] |
| NHL | F2 | 6c | +0.110 [+0.102, +0.119] | +0.127 [+0.118, +0.137] | +0.139 [+0.130, +0.149] | +0.151 [+0.142, +0.161] | +0.170 [+0.161, +0.181] |
| NCAAB | F1 | 0c | +0.253 [+0.235, +0.270] | +0.256 [+0.237, +0.273] | +0.257 [+0.239, +0.274] | +0.259 [+0.242, +0.277] | +0.262 [+0.244, +0.280] |
| NCAAB | F1 | 1c | +0.243 [+0.227, +0.260] | +0.249 [+0.232, +0.267] | +0.253 [+0.235, +0.269] | +0.256 [+0.238, +0.274] | +0.262 [+0.244, +0.279] |
| NCAAB | F1 | 2c | +0.234 [+0.217, +0.250] | +0.242 [+0.225, +0.259] | +0.248 [+0.230, +0.264] | +0.253 [+0.236, +0.270] | +0.262 [+0.243, +0.279] |
| NCAAB | F1 | 4c | +0.216 [+0.200, +0.231] | +0.229 [+0.213, +0.246] | +0.238 [+0.221, +0.255] | +0.248 [+0.229, +0.266] | +0.262 [+0.243, +0.280] |
| NCAAB | F1 | 6c | +0.199 [+0.184, +0.214] | +0.217 [+0.200, +0.232] | +0.229 [+0.213, +0.245] | +0.242 [+0.225, +0.259] | +0.262 [+0.244, +0.280] |
| NCAAB | F2 | 0c | +0.245 [+0.225, +0.266] | +0.248 [+0.228, +0.267] | +0.250 [+0.230, +0.269] | +0.251 [+0.231, +0.271] | +0.254 [+0.234, +0.275] |
| NCAAB | F2 | 1c | +0.236 [+0.218, +0.256] | +0.241 [+0.222, +0.260] | +0.245 [+0.224, +0.264] | +0.249 [+0.228, +0.267] | +0.254 [+0.233, +0.274] |
| NCAAB | F2 | 2c | +0.227 [+0.208, +0.246] | +0.235 [+0.216, +0.253] | +0.240 [+0.221, +0.258] | +0.246 [+0.225, +0.266] | +0.254 [+0.233, +0.275] |
| NCAAB | F2 | 4c | +0.210 [+0.192, +0.227] | +0.223 [+0.203, +0.241] | +0.231 [+0.213, +0.251] | +0.240 [+0.221, +0.259] | +0.254 [+0.235, +0.273] |
| NCAAB | F2 | 6c | +0.193 [+0.175, +0.209] | +0.210 [+0.192, +0.227] | +0.222 [+0.204, +0.240] | +0.235 [+0.216, +0.253] | +0.254 [+0.235, +0.274] |

### Dec-2026 real-ask forward sanity (zero-refit, date-stagger proxy)

| Sport | n | gap | q_fill | dLogW | Date CI | Game CI |
|---|---|---|---|---|---|---|
| NBA | 1200 | 0.0000 | 0.0 | +0.1660 | [+0.1337, +0.1950] | [+0.1244, +0.2101] |
| NBA | 1200 | 0.0000 | 0.3 | +0.1669 | [+0.1345, +0.1966] | [+0.1252, +0.2131] |
| NBA | 1200 | 0.0000 | 0.5 | +0.1675 | [+0.1359, +0.1970] | [+0.1263, +0.2130] |
| NHL | 702 | 0.0340 | 0.0 | +0.1387 | [+0.0956, +0.1866] | [+0.0868, +0.1916] |
| NHL | 702 | 0.0340 | 0.3 | +0.1467 | [+0.1045, +0.1996] | [+0.0963, +0.2021] |
| NHL | 702 | 0.0340 | 0.5 | +0.1525 | [+0.1035, +0.2068] | [+0.0975, +0.2102] |
| NCAAB | 1197 | 0.0238 | 0.0 | +0.1925 | [+0.1630, +0.2221] | [+0.1627, +0.2230] |
| NCAAB | 1197 | 0.0238 | 0.3 | +0.2003 | [+0.1687, +0.2328] | [+0.1684, +0.2332] |
| NCAAB | 1197 | 0.0238 | 0.5 | +0.2058 | [+0.1738, +0.2395] | [+0.1736, +0.2389] |

### Pass/fail gate and verdict
- Gate: At empirical median sport-specific ask-gap and realistic maker fill rates q_fill <= 0.5 (q in {0.0,0.3,0.5}), late-stage hedging stays strictly positive (dLogW date- and game-clustered 95% CI lower bounds > 0 and BH q <= 0.05) in BOTH F1 and F2 in at least 2 sports.
- Sports passing all gate q values in both folds: **3/3**; BH<=0.05 tests 252/252; Holm<=0.05 tests 252/252.
- **Verdict: DEPLOYABLE FIX** (EDGE=True, DEPLOYABLE FIX=True).

### Limitations
- NCAAB fs_parlay_legs has only 2024-25 and 2025-26, so NCAAB F1 train set is empty; the closed-form hedge rule has no fitted parameters.
- NBA fs_parlay_legs contains only player props (no NBA game ML/spread legs), so the NBA tier is prop-only.
- NHL fs_parlay_legs covers only one game per date, so full-slate NHL historical legs are built from fs_nhl_dataset prior-rate Poisson prop probabilities (4 markets per player-game) with observed outcomes; NHL ask-gap friction still uses the measured fs_parlay_legs NHL median.
- Historical ask-gap (ask - fair) is the empirical friction proxy; forward Dec-2026 ask - model gap is reported separately.
- Dec-2026 forward panel has no tip times in the allowed derived files; same-date games are used as a date-stagger proxy and this panel is strictly a zero-refit secondary sanity check.
- Hedge price uses market no-vig fair probability plus slippage and exact Kalshi fees; adverse selection beyond the modeled slippage is not separately estimated.

### Artifacts
- `research/freebuff_runs/fbq263_cross_sport_thin_liquidity_hedge_stress_test.py`, `.json`, `.md`; no raw prediction dumps retained.
