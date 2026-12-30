# FBQ-921: Rescore date-gated cells on canonical FBQ-911 Design B folds

Research run: 2026-12-28 PT. Research only. Read-only derived inputs (parquet/JSONL/parent JSONs); no SQLite database opened or changed; no bets, RFQs, trading APIs, live models/processes touched. All new files are inside `research/freebuff_runs/`.

## 1. Verdict and strongest counterargument

- **Verdict: DEPLOYABLE FIX** (EDGE=False, DEPLOYABLE_FIX=True). Confidence: high against EDGE (low prior of flips; all parent point estimates were negative).
- **Strongest counterargument first:** the parents' cells were negative on 11-14 ET dates and were only date-gated; moving to Design B (20 OOS calendar dates, 3 rolling-origin folds) increases the sample modestly but also multiplies tested cells across folds, so the low prior of a flip remains. Remaining risk: a genuinely positive cell near zero could be missed if the refit-on-fold-train windows (4-11 train dates) under-fit it; the global BH/Holm table still treats every cell, pair, and metric as a separate test.
- Global multiplicity: **486 tests**; BH q<=0.05: 23 (beneficial 23); Holm<=0.05: 0 (beneficial 0); min BH q=0.03515879331548868; min Holm q=0.6067415730337079.
- EDGE cells meeting ALL gates: **0** ([]). Positive point-estimate ROI/diff cells: 124.
- Design B gate: 3 expanding rolling-origin folds (train 12-03..06/13/19 -> test 12-07..13/14..19/21..27), each ET date OOS exactly once; frozen split has 20 OOS calendar dates (2026-12-07..2026-12-27, 12-20 gap); data-present ET dates per parent are 15-18 and shown in each section; zero train/test game overlap by construction; no Nov 28-29 fitting; F3 full coverage gate = True.

## 2. Objective and plan

- Parent diagnosis (FBQ-911): FBQ-896/904/915/917 (and late buckets of FBQ-910) reported fixed test windows of 11-14 ET dates (<15 gate).
- This study re-evaluates the frozen cell definitions and frozen model/optimizer specs on the canonical Design B folds: fit only on each fold's train window, score only each fold's test dates, pool each ET date once. Real Kalshi asks, exact taker fee ceil(0.07*p*(1-p)*100)/100, spread <= 0.05, DNP excluded. Historical panels use real-vig consensus_main only (0 translated_main_fair rows).
- One global BH/Holm table across every cell, arm, metric and new feature test; every ROI cell compared to a price-matched placebo.

## 3. Parent date-gate audit

| parent | parent verdict | parent test dates | cells failing >=15-date gate | total cells |
|---|---|---|---|---|
| FBQ-896 | NO EDGE | 12 | 17/25 | 25 |
| FBQ-904 | NO EDGE | 14 | 90/90 | 90 |
| FBQ-910 | NO EDGE | late/mid 12; early 15 | 30/34 | 34 |
| FBQ-915 | NO EDGE | 12 | 27/27 | 27 |
| FBQ-917 | NO EDGE | 14 | 48/48 | 48 |

All parent cells were negative or non-significant in addition to the date gate; the full cell-level audit is in the JSON (`parent_audit`).

## 4. Design B rescore results by parent (fee-adjusted real-ask ROI, dollar-weighted)

### 4.1 FBQ-915 (NBA PTS main-line, real Kalshi asks)

- F3 Design B test rows: n=1487 over 15 ET dates; ask35-70 cell test dates=14.

| cell | model | arm | n | dates | ROI | date CI | game CI | p | placebo ROI | BH q |
|---|---|---|---:|---:|---:|---|---|---:|---:|---:|
| F3_ALL_PTS_OVER | BASE | ALL | 1487 | 15 | -7.81% | [-0.12050984926931294, -0.03929544901862968] | [-0.11786830796767898, -0.04070307411640889] | 1.000 | NA | -
| F3_ALL_PTS_OVER | BASE | EDGE0 | 361 | 13 | -4.27% | [-0.10787783131443256, 0.03136957808805452] | [-0.12783360364648244, 0.05064599489368245] | 0.894 | -0.0887 | -
| F3_ALL_PTS_OVER | BASE | EDGE2 | 191 | 10 | -2.93% | [-0.09581255790716012, 0.07638278745764358] | [-0.15204833209855342, 0.09566405805302367] | 0.758 | -0.0853 | -
| F3_ALL_PTS_OVER | C_INTERACTION | ALL | 1487 | 15 | -7.81% | [-0.11507079631918483, -0.03994392379570953] | [-0.11707995628586575, -0.03642080476244992] | 1.000 | NA | -
| F3_ALL_PTS_OVER | C_INTERACTION | EDGE0 | 415 | 15 | -5.21% | [-0.11334486208121773, 0.010448231983643292] | [-0.13918323491460852, 0.029602303722535604] | 0.957 | -0.0848 | -
| F3_ALL_PTS_OVER | C_INTERACTION | EDGE2 | 222 | 12 | -10.03% | [-0.17983834069604737, -0.037281554059269376] | [-0.21927835242533156, 0.003475523109400997] | 0.999 | -0.0670 | -
| F3_ALL_PTS_OVER | FULL | ALL | 1487 | 15 | -7.81% | [-0.12059030947691378, -0.03710006791076903] | [-0.11695846819817209, -0.03920408441457619] | 1.000 | NA | -
| F3_ALL_PTS_OVER | FULL | EDGE0 | 488 | 15 | -6.74% | [-0.12791760285420586, -0.014757924249118115] | [-0.13347881609455642, -0.00015542738212408525] | 0.994 | -0.0628 | -
| F3_ALL_PTS_OVER | FULL | EDGE2 | 311 | 15 | -5.60% | [-0.11975229477737133, 0.01727981712577008] | [-0.14284660012317354, 0.034801236477817354] | 0.932 | -0.0707 | -
| F3_ASK35_70 | BASE | ALL | 279 | 14 | -12.14% | [-0.2540557803923314, -0.003614821666554856] | [-0.2391506836000777, -0.007555282555282575] | 0.981 | NA | -
| F3_ASK35_70 | BASE | EDGE0 | 54 | 7 | -11.28% | [-0.23021158850686937, 0.07170286408964878] | [-0.4324047181021566, 0.22785503255075318] | 0.929 | -0.1455 | -
| F3_ASK35_70 | BASE | EDGE2 | 36 | 5 | -17.13% | [-0.5283018867924528, -0.02614867561899184] | [-0.6434589242258958, 0.2971941623252011] | 0.999 | -0.1457 | -
| F3_ASK35_70 | C_INTERACTION | ALL | 279 | 14 | -12.14% | [-0.25875709856439993, 0.010224468232076941] | [-0.22913447685316526, -0.0049722898724245896] | 0.977 | NA | -
| F3_ASK35_70 | C_INTERACTION | EDGE0 | 60 | 7 | -21.39% | [-0.4101321114830381, -0.0725754052587032] | [-0.5061074458991173, 0.10877607721190524] | 0.994 | -0.1436 | -
| F3_ASK35_70 | C_INTERACTION | EDGE2 | 38 | 5 | -25.29% | [-0.6240601503759399, -0.05163329820864057] | [-0.7014969899903822, 0.1485743587146438] | 0.994 | -0.1475 | -
| F3_ASK35_70 | FULL | ALL | 279 | 14 | -12.14% | [-0.25863827506970744, -0.003575132714797166] | [-0.24785957188385552, -0.010208546293715065] | 0.979 | NA | -
| F3_ASK35_70 | FULL | EDGE0 | 69 | 8 | -18.68% | [-0.47641935106836963, 0.026826046428526918] | [-0.45893760637925807, 0.11901133817686615] | 0.959 | -0.1411 | -
| F3_ASK35_70 | FULL | EDGE2 | 54 | 6 | -20.66% | [-0.5681381957773511, 0.042016806722689114] | [-0.5414999804578413, 0.1393637263773462] | 0.939 | -0.1105 | -
| F3_STARTER_OVER | BASE | ALL | 174 | 14 | -12.21% | [-0.2460530844522442, 0.0038052941464074156] | [-0.2603462438745089, 0.019089922510170894] | 0.969 | NA | -
| F3_STARTER_OVER | BASE | EDGE0 | 48 | 9 | -21.32% | [-0.3904956913590007, 0.021111482730255704] | [-0.4455459267340455, 0.017464062425993455] | 0.963 | -0.0610 | -
| F3_STARTER_OVER | BASE | EDGE2 | 43 | 9 | -17.97% | [-0.3206795321341025, 0.025393716005210124] | [-0.42327097742209624, 0.07691938657223307] | 0.959 | -0.0369 | -
| F3_STARTER_OVER | C_INTERACTION | ALL | 174 | 14 | -12.21% | [-0.24419816968301436, 0.00993296205458521] | [-0.25355690535937186, 0.008547081753386167] | 0.967 | NA | -
| F3_STARTER_OVER | C_INTERACTION | EDGE0 | 48 | 9 | -21.32% | [-0.40502331082776094, 0.01597019477972897] | [-0.4455459267340455, 0.029800189321257595] | 0.960 | -0.0610 | -
| F3_STARTER_OVER | C_INTERACTION | EDGE2 | 43 | 9 | -17.97% | [-0.32180460511329406, 0.03433956418381589] | [-0.429830633316916, 0.08065342630291787] | 0.952 | -0.0369 | -
| F3_STARTER_OVER | FULL | ALL | 174 | 14 | -12.21% | [-0.24887689144874778, 0.014584289631957374] | [-0.26273192086163827, -0.004523031981590954] | 0.979 | NA | -
| F3_STARTER_OVER | FULL | EDGE0 | 49 | 9 | -22.51% | [-0.40222032450896666, 0.00857922861345397] | [-0.47767900428563115, 0.0030147075530799414] | 0.973 | -0.0619 | -
| F3_STARTER_OVER | FULL | EDGE2 | 45 | 9 | -19.90% | [-0.36847841139671134, 0.04559788931361133] | [-0.4418398659045458, 0.046967098295845236] | 0.952 | -0.0894 | -

- Primary cell model vs baselines: {"primary_cell": "F3_ASK35_70", "primary_model": "C_INTERACTION", "beats_mid_brier": false, "beats_mid_logloss": false, "beats_b1_close_brier": false, "beats_b1_close_logloss": false, "scores": {"vs_mid": {"d_brier": 0.004568197580256636, "d_ll": 0.010378715603707655, "ci_date_brier": [-0.0013483877369803656, 0.010545175600206022], "ci_date_ll": [-0.0028285392833716934, 0.024129897247705055]}, "vs_b1": {"n": 137, "d_brier": 0.007586660005298007, "d_ll": 0.017183233028573525, "ci_date_brier": [-0.004950128660404097, 0.018827540551809623], "ci_date_ll": [-0.01035751414563959, 0.04247537136272355]}}, "beats_both_point": false, "beats_both": false}

### 4.2 FBQ-896 (NBA REB Kalshi, real asks)

- Design B OOS test legs: 7912 / 15 ET dates / 115 games.

| core cell | n | dates | ROI | date CI | game CI | p | placebo ROI |
|---|---:|---:|---:|---|---|---:|---:|
| rung=LOW<=5.5|arm=0|side=yes | 75 | 3 | 2.40% | [-0.2941176470588234, 0.3138686131386861] | [-0.11760622527224851, 0.18057141928534282] | 0.376 | -0.0398 |
| rung=LOW<=5.5|arm=0|side=no | 75 | 3 | -15.05% | [-0.5744680851063829, 0.1990407673860911] | [-0.3522965955363127, 0.04358645824435512] | 0.954 | -0.0728 |
| rung=LOW<=5.5|arm=1|side=yes | 2367 | 15 | -5.17% | [-0.07128728922605454, -0.03038797303205794] | [-0.0783162953166622, -0.02485215702941278] | 1.000 | -0.0339 |
| rung=LOW<=5.5|arm=1|side=no | 2367 | 15 | -4.40% | [-0.07200348934054014, -0.01434649435520534] | [-0.08154505695061565, -0.008169081534844186] | 1.000 | -0.0666 |
| rung=MID6.5-8.5|arm=0|side=yes | 25 | 3 | -8.59% | [-1.0, 0.8867924528301887] | [-0.6282527881040891, 0.6329889980683627] | 0.717 | -0.0828 |
| rung=MID6.5-8.5|arm=0|side=no | 25 | 3 | -3.98% | [-0.24812030075187969, 0.07526881720430108] | [-0.24517555615116585, 0.13052415210688587] | 0.841 | -0.0391 |
| rung=MID6.5-8.5|arm=1|side=yes | 848 | 15 | -12.43% | [-0.1869149353481293, -0.04282357722038684] | [-0.21891832248123683, -0.03266495543003103] | 0.998 | -0.0935 |
| rung=MID6.5-8.5|arm=1|side=no | 848 | 15 | -2.38% | [-0.04621511546001635, -0.006941276796242373] | [-0.04924013495642385, -0.00039141685373668574] | 0.997 | -0.0238 |
| rung=HIGH9.5-10.5|arm=0|side=yes | 9 | 2 | -22.48% | [-1.0, -0.004975124378109596] | [-1.0, 1.0618556701030928] | 1.000 | -0.0432 |
| rung=HIGH9.5-10.5|arm=0|side=no | 9 | 2 | 1.01% | [-0.06976744186046513, 0.14068441064638784] | [-0.5433789954337899, 0.4327087932735216] | 0.437 | -0.0224 |
| rung=HIGH9.5-10.5|arm=1|side=yes | 281 | 15 | 1.32% | [-0.14169767445742623, 0.2063880539584993] | [-0.1518803436327477, 0.18211346488741845] | 0.440 | -0.1111 |
| rung=HIGH9.5-10.5|arm=1|side=no | 281 | 15 | -7.69% | [-0.15340961792071595, -0.01288653155038067] | [-0.14738578857673418, -0.013029950063419848] | 0.993 | -0.0328 |
| rung=EXTREME>=11.5|arm=0|side=yes | 11 | 2 | -53.70% | [-1.0, -0.48717948717948717] | [-1.0, 1.608695652173913] | 1.000 | -0.1062 |
| rung=EXTREME>=11.5|arm=0|side=no | 11 | 2 | 5.93% | [0.04166666666666671, 0.06382978723404255] | [-0.3506493506493506, 0.21422376409366864] | 0.314 | -0.0338 |
| rung=EXTREME>=11.5|arm=1|side=yes | 340 | 15 | -15.64% | [-0.3287865915533454, 0.051349431485263226] | [-0.4032736012574419, 0.13995365695066064] | 0.934 | -0.1535 |
| rung=EXTREME>=11.5|arm=1|side=no | 340 | 15 | -1.91% | [-0.063001407597481, 0.019087736065841784] | [-0.07897995632010057, 0.03907280909306449] | 0.826 | -0.0267 |

| feature cell | n | dates | diff ROI high-low | date CI | game CI | p | placebo p |
|---|---:|---:|---:|---|---|---:|---:|
| feature=teammate_pressure|side=yes|high_vs_low | 621 | 15 | 0.2609 | [0.03828956355753748, 0.5090661478886602] | [-0.169913047319197, 0.6873192635973809] | 0.121 | 0.150 |
| feature=teammate_pressure|side=no|high_vs_low | 621 | 15 | -0.0503 | [-0.12688087594274713, 0.01622479686608324] | [-0.15713358664566707, 0.060685991313293206] | 0.936 | 0.270 |
| feature=team_top2_reb_share|side=yes|high_vs_low | 621 | 15 | 0.0154 | [-0.4761541092684578, 0.34871859680149825] | [-0.29292055934426336, 0.3765676266133906] | 0.473 | 0.960 |
| feature=team_top2_reb_share|side=no|high_vs_low | 621 | 15 | 0.0307 | [-0.05776246679466979, 0.14004640862617257] | [-0.0847905683517388, 0.13860943870053266] | 0.316 | 0.460 |
| feature=player_reb_cv|side=yes|high_vs_low | 621 | 15 | -0.1516 | [-0.5126221321822376, 0.14804864488048824] | [-0.5604929606227249, 0.23564721575060688] | 0.813 | 0.340 |
| feature=player_reb_cv|side=no|high_vs_low | 621 | 15 | 0.0423 | [-0.057653161659992055, 0.15619326989409094] | [-0.08848337530119833, 0.1852217328677998] | 0.268 | 0.255 |
| feature=opp_reb_allowed_sd|side=yes|high_vs_low | 621 | 15 | -0.1648 | [-0.5657010437540101, 0.29948933047964754] | [-0.5620541099226696, 0.2088263353913204] | 0.809 | 0.330 |
| feature=opp_reb_allowed_sd|side=no|high_vs_low | 621 | 15 | 0.1050 | [-0.039210531756058535, 0.27636306496906077] | [-0.012757501268094213, 0.21717587912354824] | 0.076 | 0.070 |

- MODEL_POS_EDGE: n=2826, dates=15, ROI=-0.09490440510959122, date CI=[-0.12067927963797682, -0.06794950589013346], game CI=[-0.1291727482377876, -0.05825309378622512], placebo ROI=-0.043707692289481355.
- NB2 model vs baselines: {"vs_mid": {"n": 7906, "d_brier": 0.007499288858570276, "d_ll": 0.022485869919390573, "ci_date_brier": [0.005207322713380673, 0.01067482055362952], "ci_date_ll": [0.015043299030959342, 0.032608426195058354]}, "vs_b1": {"n": 92, "d_brier": 0.021378499830404275, "d_ll": 0.05852814738222711, "ci_date_brier": [-0.027501397848371956, 0.1021527763989782], "ci_date_ll": [-0.06265224675063404, 0.2569339800481672]}}

### 4.3 FBQ-910 (Kalshi moneyline calibration/tail fade)

- Design B OOS dates by window: {'early': 18, 'mid': 16, 'late': 16, 'final30': 15, 'final15': 10}.

| cell | n | dates | ROI fee | date CI | game CI | p | placebo ROI |
|---|---:|---:|---:|---|---|---:|---:|
| tail_fade|late|T=0.10|no_of_longshot | 48 | 8 | -97.87% | [-1.0, -0.9292209610042901] | [-1.0, -0.9357181882506784] | 1.000 | -0.3598 |
| tail_fade|late|T=0.15|no_of_longshot | 70 | 8 | -90.98% | [-0.9674037856252813, -0.8083923977046581] | [-0.9700823856142542, -0.8339873226682766] | 1.000 | -0.3082 |
| tail_fade|late|T=0.20|no_of_longshot | 100 | 12 | -80.40% | [-0.9168310293759668, -0.5993550319136457] | [-0.8816516925597541, -0.7149107173780029] | 1.000 | -0.3575 |
| tail_fade|late|T=0.20|favorite_yes | 99 | 12 | 0.13% | [-0.04267066946829583, 0.043670863776047154] | [-0.0556737111153097, 0.05630749628716888] | 0.479 | -0.2408 |
| tail_fade|late|T=0.25|no_of_longshot | 127 | 12 | -74.42% | [-0.8615703046583472, -0.5599678450244371] | [-0.8226814242432905, -0.6451060094932668] | 1.000 | -0.2238 |
| tail_fade|late|T=0.30|no_of_longshot | 162 | 14 | -64.87% | [-0.7710394636601674, -0.45475966383276334] | [-0.7380623566912853, -0.5624240502230402] | 1.000 | -0.2831 |
| tail_fade|final30|T=0.10|no_of_longshot | 47 | 7 | -97.82% | [-1.0, -0.9210279145104968] | [-1.0, -0.9342951769861659] | 1.000 | -0.2150 |
| tail_fade|final30|T=0.15|no_of_longshot | 69 | 8 | -90.84% | [-0.9755908155822385, -0.8060879318624767] | [-0.9697247219674828, -0.8456456411849355] | 1.000 | -0.2365 |
| tail_fade|final30|T=0.20|no_of_longshot | 99 | 12 | -80.18% | [-0.9133108985957823, -0.6041077532700384] | [-0.8900621129597514, -0.7126888824012922] | 1.000 | -0.2293 |
| tail_fade|final30|T=0.25|no_of_longshot | 126 | 12 | -74.19% | [-0.8605008218041688, -0.5335235163705379] | [-0.8221198272106686, -0.6637765233641779] | 1.000 | -0.2792 |
| tail_fade|final30|T=0.30|no_of_longshot | 160 | 13 | -64.42% | [-0.7564043946558905, -0.456739224397537] | [-0.7348178512649379, -0.559349176463583] | 1.000 | -0.1940 |
| tail_fade_sport|late|T=0.20|NBA | 11 | 5 | -3.33% | [-0.4100294985250737, 0.18114714163914222] | [-0.2545459180205288, 0.18790496760259182] | 0.689 | -0.0333 |
| tail_fade_sport|late|T=0.20|NCAAB | 84 | 8 | -93.61% | [-0.9818361734998828, -0.8892955829894176] | [-0.9746937143842542, -0.8711493792758586] | 1.000 | -0.2840 |
| model_edge|early|p_bucket | 1286 | 18 | 13.97% | [0.006125659322540968, 0.3125297430059434] | [0.07890170243225465, 0.19743060944076268] | 0.017 | -0.1027 |
| model_edge|early|p_global | 1253 | 18 | 13.54% | [0.019633532827637176, 0.3001409011428214] | [0.0829119515026783, 0.1963960402994832] | 0.013 | -0.1237 |
| model_edge_raw|early|p_bucket | 1340 | 18 | 12.44% | [0.008600892860432197, 0.2836407768607521] | [0.06556761012764775, 0.1826494776902162] | 0.020 | -0.0688 |
| model_edge|mid|p_bucket | 975 | 16 | 21.08% | [0.05508554836881285, 0.40332790108373345] | [0.13861610969981408, 0.28929961581160235] | 0.003 | -0.0538 |
| model_edge|mid|p_global | 952 | 16 | 21.18% | [0.06869116890620225, 0.40466572093450975] | [0.13433032759909092, 0.2877399990319325] | 0.002 | -0.0724 |
| model_edge_raw|mid|p_bucket | 1021 | 16 | 19.17% | [0.07023936466123865, 0.35168309167611367] | [0.1179760981375881, 0.27488240952746884] | 0.003 | -0.0604 |
| model_edge|late|p_bucket | 989 | 16 | 22.86% | [0.060404142120632075, 0.44343965601834023] | [0.1526413654569832, 0.3165111767091201] | 0.005 | -0.2010 |
| model_edge|late|p_global | 965 | 16 | 22.69% | [0.05632024091594292, 0.4250118409648327] | [0.15000901721320134, 0.3075845240583932] | 0.002 | -0.1824 |
| all_legs|early | 2182 | 18 | -4.37% | [-0.04506425537311964, -0.04238323208218407] | [-0.044260719630206044, -0.04306644435772818] | 1.000 | -0.0437 |
| all_legs|mid | 1796 | 16 | -4.29% | [-0.04385905687280179, -0.04182767968152199] | [-0.04358229546691053, -0.04226744318231539] | 1.000 | -0.0429 |
| all_legs|late | 1832 | 16 | -4.28% | [-0.04375215805889592, -0.0418993412191972] | [-0.0434938678840486, -0.042087721221961506] | 1.000 | -0.0428 |
| all_legs|final30 | 1822 | 15 | -4.28% | [-0.04374528886733898, -0.04194548935921564] | [-0.043465883517477315, -0.042113254026572476] | 1.000 | -0.0428 |
| all_legs|final15 | 40 | 10 | -4.58% | [-0.04761904761904764, -0.0421455938697318] | [-0.04761904761904764, -0.0421455938697318] | 1.000 | -0.0458 |

- Late-window bucket calibration vs baselines: {"mid|brier": 0.02554014963332088, "mid|logloss": 0.8910423049621896, "b1_hit_p|brier": 0.07594239878450253, "b1_hit_p|logloss": 1.532114733643848}

### 4.4 FBQ-917 (combo band-mix product cells, analytic band means + light empirical)

| regime | builder | dates | ROI (date-equal) | date CI | game CI | p | vs placebo delta |
|---|---|---:|---:|---|---|---:|---:|
| M100_batch100 | optimizer | 18 | 0.20% | [-0.32493592162352636, 0.4541922126411235] | [12.556539716750455, 19.13868965692991] | 0.568 | 0.1912 |
| M100_batch100 | naive_mid_only | 18 | -17.32% | [-0.24410518035687673, -0.10942280856548835] | [13.407713328318321, 39.785830855896585] | 1.000 | 0.0160 |
| M100_batch100 | naive_high_only | 18 | 186.19% | [-0.2330558648658943, 5.714101311870839] | [60.46686903561788, 84.31124102862269] | 0.177 | 2.0511 |
| M100_batch100 | naive_mid_high_50 | 18 | -14.92% | [-0.24331277038884264, -0.031687280958669115] | [5.417906501250117, 15.416898968570088] | 0.993 | 0.0400 |
| M100_single | optimizer | 18 | -49.39% | [-0.6352970323331758, -0.29246301642869393] | [2.640202796992603, 5.033011674217991] | 1.000 | 0.0651 |
| M100_single | naive_mid_only | 18 | -55.19% | [-0.5886783574035424, -0.5170877704699028] | [3.2490562473253064, 9.133475113688972] | 1.000 | 0.0071 |
| M100_single | naive_high_only | 18 | 45.85% | [-0.586025821852088, 2.3291120817460973] | [28.084205965929172, 39.13450087121207] | 0.347 | 1.0176 |
| M100_single | naive_mid_high_50 | 18 | -54.26% | [-0.5939906444945402, -0.47630375527362123] | [2.417123262846257, 7.733707450671088] | 1.000 | 0.0164 |
| M1000_batch100 | optimizer | 18 | 20.05% | [-0.36867055176493846, 0.9670593563573759] | [113.02937656906131, 201.76489886602272] | 0.377 | 0.4611 |
| M1000_batch100 | naive_mid_only | 18 | -23.86% | [-0.3293531650483548, -0.14871761668520977] | [360.53495299681344, 1007.5108044901543] | 1.000 | 0.0220 |
| M1000_batch100 | naive_high_only | 18 | 1116.06% | [-0.2641179180211804, 33.036076112516] | [896.1154180068919, 1778.0600213925109] | 0.105 | 11.4212 |
| M1000_batch100 | naive_mid_high_50 | 18 | -17.35% | [-0.3265185679068158, 0.04065504964091453] | [58.97314286278052, 277.6712770644588] | 0.951 | 0.0872 |
| M1000_single | optimizer | 18 | -88.06% | [-0.9360027768904197, -0.7961859171175476] | [6.787586142820478, 12.07458772151924] | 1.000 | 0.0447 |
| M1000_single | naive_mid_only | 18 | -92.31% | [-0.9321203478858883, -0.9145758526525355] | [35.85702327228831, 103.16296521449944] | 1.000 | 0.0022 |
| M1000_single | naive_high_only | 18 | 14.36% | [-0.9245524628867671, 2.2069109931929365] | [78.72609667206787, 149.58955949217227] | 0.301 | 1.0689 |
| M1000_single | naive_mid_high_50 | 18 | -91.61% | [-0.9312156695210643, -0.8954428345854186] | [2.508407237777402, 12.639678505568302] | 1.000 | 0.0092 |

| empirical ticket cell | n bets | dates | ROI | date CI | p_pos |
|---|---:|---:|---:|---|---:|
| M100_batch100|optimizer | 640 | 16 | -57.80% | [-1.0, 0.4469621639506729] | 0.910 |
| M100_batch100|placebo_analytic | 680 | 17 | -49.79% | [-1.0, 0.09830762282283499] | 0.946 |
| M100_single|optimizer | 640 | 16 | -77.06% | [-1.0, -0.43410981698149304] | 1.000 |
| M100_single|placebo_analytic | 680 | 17 | -47.96% | [-0.7810862395926319, -0.17270561911696392] | 1.000 |
| M1000_batch100|optimizer | 560 | 14 | -100.00% | [-1.0, -1.0] | 1.000 |
| M1000_batch100|placebo_analytic | 680 | 17 | -100.00% | [-1.0, -1.0] | 1.000 |
| M1000_single|optimizer | 560 | 14 | -84.13% | [-1.0, -0.4871492656123622] | 1.000 |
| M1000_single|placebo_analytic | 680 | 17 | -86.61% | [-1.0, -0.573136296020008] | 1.000 |

### 4.5 FBQ-904 (combo batched-contract fee amortization frontier)

- Design B valid rows=60654, dates=22; 90 (M x mix x C) cells rescored. Top 10 by ROI (if any positive):

| cell | dates | ROI (date-equal) | date CI | game CI | p | vs placebo delta |
|---|---:|---:|---|---|---:|---:|
| M1000_mix0.00_C500 | 18 | -2.94% | [-0.4106415869064085, 0.44164227458277316] | [724.2220694121721, 1093.6911037615587] | 0.567 | 0.9706 |
| M1000_mix0.00_C100 | 18 | -6.33% | [-0.4219084880134429, 0.3733035588722934] | [541.1065782600867, 719.9576879387827] | 0.643 | 0.9367 |
| M100_mix0.00_C500 | 18 | -11.36% | [-0.3502046869964202, 0.14427371327010455] | [53.3705667051025, 73.61380255693246] | 0.811 | 0.8864 |
| M10_mix1.00_C500 | 18 | -11.69% | [-0.18708465397600155, -0.05246365571516585] | [0.22479982614976474, 0.7346932216687978] | 1.000 | 0.0086 |
| M10_mix1.00_C100 | 18 | -11.72% | [-0.18646402353451105, -0.053348654838400206] | [0.23604522865054053, 0.7536294599698808] | 1.000 | 0.0088 |
| M100_mix0.00_C100 | 18 | -11.74% | [-0.3461317326071244, 0.15886246344147464] | [52.65653558193061, 72.49026069952089] | 0.808 | 0.8826 |
| M10_mix1.00_C25 | 18 | -11.84% | [-0.18578720596197393, -0.05654027508826836] | [0.23668692943423453, 0.7392890605529078] | 1.000 | 0.0088 |
| M10_mix1.00_C10 | 18 | -11.96% | [-0.1902994620581716, -0.05592788242594138] | [0.22911042640535986, 0.7058669560346202] | 1.000 | 0.0111 |
| M10_mix0.75_C500 | 18 | -12.27% | [-0.1916945438999344, -0.06402803154938395] | [0.19562043900911066, 0.6691198732653454] | 1.000 | 0.0028 |
| M10_mix0.75_C100 | 18 | -12.31% | [-0.19139520142339037, -0.06370204518756309] | [0.1868054129539304, 0.6795988989442818] | 1.000 | 0.0030 |

## 5. Feature discovery (4 NEW candidates, strict WF OOS + BH/Holm)

New candidates defined from local box/team tables (strictly prior games):
- `F_MIN_VOL10`: player prior-10 played-game minutes volatility (std of minutes)
- `F_PTS_PM_MOM`: player prior-5 minus prior-10 mean points per minute (short-term form)
- `F_OPP_DEF_FTA100`: opponent team prior-10 free throws allowed per 100 opponent possessions
- `F_TOP2_SHARE5`: team prior-5 mean top-2 player share of team player points

| fold/universe | candidate | n_test | dBrier | dLogLoss | date CI dLL | p_cons | ROI |
|---|---|---:|---:|---:|---|---:|---:|
| F1 (hist) | F_MIN_VOL10 | 6492 | 0.0003 | 0.0006 | [3.3003561525966346e-05, 0.0012238803136971586] | 0.984 | - |
| F1 (hist) | F_PTS_PM_MOM | 6492 | 0.0001 | 0.0003 | [-0.00017588668328846337, 0.0006679128842108267] | 0.890 | - |
| F1 (hist) | F_OPP_DEF_FTA100 | 6492 | 0.0000 | 0.0000 | [-0.00011866591512059222, 0.00017167301461217262] | 0.633 | - |
| F1 (hist) | F_TOP2_SHARE5 | 6492 | -0.0000 | -0.0000 | [-0.00018873273877800716, 0.00012112551568446681] | 0.332 | - |
| F2 (hist) | F_MIN_VOL10 | 6274 | -0.0000 | -0.0000 | [-0.00022326945291905277, 0.00010365009789515247] | 0.290 | - |
| F2 (hist) | F_PTS_PM_MOM | 6274 | -0.0000 | -0.0000 | [-0.0001720475291285718, 9.778810002170519e-05] | 0.327 | - |
| F2 (hist) | F_OPP_DEF_FTA100 | 6274 | 0.0001 | 0.0001 | [-6.202219887039061e-05, 0.0002723534822269077] | 0.915 | - |
| F2 (hist) | F_TOP2_SHARE5 | 6274 | -0.0000 | -0.0000 | [-0.0001335248742931242, 0.00012289291438251576] | 0.491 | - |
| F3 Design B | F_MIN_VOL10 | 1487 | 0.0000 | 0.0000 | [-0.0005342434545404947, 0.000505161918759686] | 0.516 | -7.81% |
| F3 Design B | F_PTS_PM_MOM | 1487 | 0.0003 | 0.0007 | [-0.00022065212577591884, 0.0016276530013886149] | 0.943 | -7.81% |
| F3 Design B | F_OPP_DEF_FTA100 | 1487 | 0.0013 | 0.0032 | [0.0006699190698044193, 0.0061918935429502425] | 0.998 | -7.81% |
| F3 Design B | F_TOP2_SHARE5 | 1487 | 0.0000 | 0.0001 | [-0.00012038209946198776, 0.0002893463583655085] | 0.744 | -7.81% |

## 6. Global multiplicity, positive-point cells, and gates

- Global ledger: 486 tests; families: {"designB_915_score_vs_mid": 18, "designB_915_score_vs_b1_close": 18, "designB_915_increment_vs_base": 48, "designB_915_roi": 27, "designB_896_core": 16, "designB_896_feature": 8, "designB_896_model_select": 1, "designB_896_score_vs_mid": 2, "designB_896_score_vs_b1_close": 2, "designB_910_score_delta": 30, "designB_910_roi": 30, "designB_910_vs_placebo": 30, "designB_917_analytic": 20, "designB_917_vs_placebo": 16, "designB_917_empirical": 8, "designB_917_vs_placebo_emp": 4, "designB_904_roi": 90, "designB_904_vs_placebo": 90, "feature_hist_increment_vs_base": 16, "feature_f3_increment_vs_base": 8, "feature_f3_roi": 4}
- BH q<=0.05: 23 total, 23 beneficial; Holm<=0.05: 0 total, 0 beneficial.
- Positive point-estimate ROI/diff cells (all checked against Design B gates):
  - FBQ-896|rung=LOW<=5.5|arm=0|side=yes|roi: n=75, dates=3, estimate=0.02396514161220042, date CI=[-0.2941176470588234, 0.3138686131386861], game CI=[-0.11760622527224851, 0.18057141928534282], q_bh=1.0, q_holm=1.0, placebo=-0.03981348413930221
  - FBQ-896|rung=HIGH9.5-10.5|arm=0|side=no|roi: n=9, dates=2, estimate=0.010101010101010095, date CI=[-0.06976744186046513, 0.14068441064638784], game CI=[-0.5433789954337899, 0.4327087932735216], q_bh=1.0, q_holm=1.0, placebo=-0.022440367609319545
  - FBQ-896|rung=HIGH9.5-10.5|arm=1|side=yes|roi: n=281, dates=15, estimate=0.013241220495106476, date CI=[-0.14169767445742623, 0.2063880539584993], game CI=[-0.1518803436327477, 0.18211346488741845], q_bh=1.0, q_holm=1.0, placebo=-0.11112685013183127
  - FBQ-896|rung=EXTREME>=11.5|arm=0|side=no|roi: n=11, dates=2, estimate=0.05932203389830509, date CI=[0.04166666666666671, 0.06382978723404255], game CI=[-0.3506493506493506, 0.21422376409366864], q_bh=1.0, q_holm=1.0, placebo=-0.03382610994180158
  - FBQ-896|feature=teammate_pressure|side=yes|high_vs_low|roi_diff: n=621, dates=15, estimate=0.2608987550272714, date CI=[0.03828956355753748, 0.5090661478886602], game CI=[-0.169913047319197, 0.6873192635973809], q_bh=1.0, q_holm=1.0, placebo=None
  - FBQ-896|feature=team_top2_reb_share|side=yes|high_vs_low|roi_diff: n=621, dates=15, estimate=0.015445858433397186, date CI=[-0.4761541092684578, 0.34871859680149825], game CI=[-0.29292055934426336, 0.3765676266133906], q_bh=1.0, q_holm=1.0, placebo=None
  - FBQ-896|feature=team_top2_reb_share|side=no|high_vs_low|roi_diff: n=621, dates=15, estimate=0.030693996460221383, date CI=[-0.05776246679466979, 0.14004640862617257], game CI=[-0.0847905683517388, 0.13860943870053266], q_bh=1.0, q_holm=1.0, placebo=None
  - FBQ-896|feature=player_reb_cv|side=no|high_vs_low|roi_diff: n=621, dates=15, estimate=0.042343062243773225, date CI=[-0.057653161659992055, 0.15619326989409094], game CI=[-0.08848337530119833, 0.1852217328677998], q_bh=1.0, q_holm=1.0, placebo=None
  - FBQ-896|feature=opp_reb_allowed_sd|side=no|high_vs_low|roi_diff: n=621, dates=15, estimate=0.10503019019556964, date CI=[-0.039210531756058535, 0.27636306496906077], game CI=[-0.012757501268094213, 0.21717587912354824], q_bh=0.860726417559446, q_holm=1.0, placebo=None
  - FBQ-910|tail_fade|late|T=0.20|favorite_yes|roi: n=99, dates=12, estimate=0.0013204225352112743, date CI=[-0.04267066946829583, 0.043670863776047154], game CI=[-0.0556737111153097, 0.05630749628716888], q_bh=1.0, q_holm=1.0, placebo=-0.2407570422535211
  - FBQ-910|tail_fade|late|T=0.20|favorite_yes|minus_placebo: n=99, dates=12, estimate=0.24207746478873238, date CI=[0.13832259491363483, 0.29922506382021874], game CI=[0.13259156495491847, 0.34949759720401924], q_bh=0.03515879331548868, q_holm=1.0, placebo=None
  - FBQ-910|tail_fade_sport|late|T=0.20|NBA|minus_placebo: n=11, dates=5, estimate=1.3877787807814457e-17, date CI=[-0.35377358490566035, 0.2538612463401535], game CI=[-0.32188841201716734, 0.32224281902913976], q_bh=1.0, q_holm=1.0, placebo=None
  - FBQ-910|model_edge|early|p_bucket|roi: n=1286, dates=18, estimate=0.1397492551638639, date CI=[0.006125659322540968, 0.3125297430059434], game CI=[0.07890170243225465, 0.19743060944076268], q_bh=0.24504613522916352, q_holm=1.0, placebo=-0.10267669632288366
  - FBQ-910|model_edge|early|p_bucket|minus_placebo: n=398, dates=18, estimate=0.04537178726753457, date CI=[-0.1142233541898472, 0.18294920323376931], game CI=[-0.060136108715642414, 0.16654530063034095], q_bh=1.0, q_holm=1.0, placebo=None
  - FBQ-910|model_edge|early|p_global|roi: n=1253, dates=18, estimate=0.13540621865596789, date CI=[0.019633532827637176, 0.3001409011428214], game CI=[0.0829119515026783, 0.1963960402994832], q_bh=0.22307648172585923, q_holm=1.0, placebo=-0.12370547399567544
  - FBQ-910|model_edge|early|p_global|minus_placebo: n=431, dates=18, estimate=0.12499117158401846, date CI=[-0.002212258075891342, 0.281649928762021], game CI=[0.0256559141092152, 0.22994255677858721], q_bh=0.4152538561856366, q_holm=1.0, placebo=None
  - FBQ-910|model_edge_raw|early|p_bucket|roi: n=1340, dates=18, estimate=0.12440508921291642, date CI=[0.008600892860432197, 0.2836407768607521], game CI=[0.06556761012764775, 0.1826494776902162], q_bh=0.27725219871642504, q_holm=1.0, placebo=-0.06879061657948964
  - FBQ-910|model_edge|mid|p_bucket|roi: n=975, dates=16, estimate=0.21075722181072298, date CI=[0.05508554836881285, 0.40332790108373345], game CI=[0.13861610969981408, 0.28929961581160235], q_bh=0.06220401894278767, q_holm=1.0, placebo=-0.053817875007533315
  - FBQ-910|model_edge|mid|p_bucket|minus_placebo: n=258, dates=16, estimate=0.035001505386965726, date CI=[-0.07955768173729844, 0.1934246302494217], game CI=[-0.09512104364268152, 0.16983707063699446], q_bh=1.0, q_holm=1.0, placebo=None
  - FBQ-910|model_edge|mid|p_global|roi: n=952, dates=16, estimate=0.21184406082085283, date CI=[0.06869116890620225, 0.40466572093450975], game CI=[0.13433032759909092, 0.2877399990319325], q_bh=0.03515879331548868, q_holm=1.0, placebo=-0.07235621521335808
  - FBQ-910|model_edge|mid|p_global|minus_placebo: n=281, dates=16, estimate=0.11717847178213706, date CI=[-0.09776766504625473, 0.4112622875908835], game CI=[-0.03418281008966874, 0.2478357836700635], q_bh=1.0, q_holm=1.0, placebo=None
  - FBQ-910|model_edge_raw|mid|p_bucket|roi: n=1021, dates=16, estimate=0.19174861051731507, date CI=[0.07023936466123865, 0.35168309167611367], game CI=[0.1179760981375881, 0.27488240952746884], q_bh=0.06220401894278767, q_holm=1.0, placebo=-0.060369710741263925
  - FBQ-910|model_edge_raw|mid|p_bucket|minus_placebo: n=248, dates=16, estimate=0.048712336184751015, date CI=[-0.0991466377168392, 0.21317121738510583], game CI=[-0.08552137192920002, 0.18637228802955536], q_bh=1.0, q_holm=1.0, placebo=None
  - FBQ-910|model_edge|late|p_bucket|roi: n=989, dates=16, estimate=0.2286127741679198, date CI=[0.060404142120632075, 0.44343965601834023], game CI=[0.1526413654569832, 0.3165111767091201], q_bh=0.08664131209888282, q_holm=1.0, placebo=-0.20098340503995085
  - FBQ-910|model_edge|late|p_bucket|minus_placebo: n=252, dates=16, estimate=0.18075584498938196, date CI=[0.01401775810112053, 0.31846944147330347], game CI=[0.042024589238371345, 0.3074410440972303], q_bh=0.24504613522916352, q_holm=1.0, placebo=None
  - FBQ-910|model_edge|late|p_global|roi: n=965, dates=16, estimate=0.22694147119107264, date CI=[0.05632024091594292, 0.4250118409648327], game CI=[0.15000901721320134, 0.3075845240583932], q_bh=0.03515879331548868, q_holm=1.0, placebo=-0.1823784245530539
  - FBQ-910|model_edge|late|p_global|minus_placebo: n=276, dates=16, estimate=0.21414942172197493, date CI=[0.061272204489847465, 0.3814817611042365], game CI=[0.06518791628282215, 0.35704112657539205], q_bh=0.03515879331548868, q_holm=1.0, placebo=None
  - FBQ-910|model_edge_raw|late|p_bucket|roi: n=1038, dates=16, estimate=0.20664050068950884, date CI=[0.06828943410955025, 0.38628057428485935], game CI=[0.1348174098373307, 0.28637174196746484], q_bh=0.08664131209888282, q_holm=1.0, placebo=-0.20308315370043767
  - FBQ-910|model_edge_raw|late|p_bucket|minus_placebo: n=230, dates=16, estimate=0.17636815839905495, date CI=[-0.07734736144158062, 0.30676372876594915], game CI=[0.048093822644931, 0.3106160659880004], q_bh=0.8637876266828013, q_holm=1.0, placebo=None
  - FBQ-910|model_edge|final30|p_bucket|roi: n=983, dates=15, estimate=0.22292702440139434, date CI=[0.07445106570768717, 0.42295491838870586], game CI=[0.1416921636296812, 0.29768503110298405], q_bh=0.03515879331548868, q_holm=1.0, placebo=-0.17191941663576812
  - FBQ-910|model_edge|final30|p_bucket|minus_placebo: n=251, dates=15, estimate=0.1642858288495086, date CI=[0.012585527555098817, 0.30219308745068635], game CI=[0.04120944347149185, 0.30224968053111717], q_bh=0.26162278555348933, q_holm=1.0, placebo=None
  - FBQ-910|model_edge|final30|p_global|roi: n=960, dates=15, estimate=0.22398669953563033, date CI=[0.07222330767589662, 0.42335909578078873], game CI=[0.1454159700596177, 0.30748627445013216], q_bh=0.03515879331548868, q_holm=1.0, placebo=-0.1467157765500307
  - FBQ-910|model_edge|final30|p_global|minus_placebo: n=274, dates=15, estimate=0.17255164281142887, date CI=[0.03685182719819157, 0.3140881700796379], game CI=[0.01778341915006551, 0.31006986177975676], q_bh=0.2425956738768719, q_holm=1.0, placebo=None
  - FBQ-910|model_edge_raw|final30|p_bucket|roi: n=1032, dates=15, estimate=0.2011851693671088, date CI=[0.06113548561274258, 0.35209681955644434], game CI=[0.12690535551677384, 0.276241922721935], q_bh=0.06220401894278767, q_holm=1.0, placebo=-0.19089593474542826
  - FBQ-910|model_edge_raw|final30|p_bucket|minus_placebo: n=229, dates=15, estimate=0.1775157482337375, date CI=[-0.009226860496582404, 0.31491738915654666], game CI=[0.034493400194237286, 0.3192793386141011], q_bh=0.4468867676679218, q_holm=1.0, placebo=None
  - FBQ-917|M100_batch100|optimizer|roi: n=3958, dates=18, estimate=0.0020360747694002724, date CI=[-0.32493592162352636, 0.4541922126411235], game CI=[12.556539716750455, 19.13868965692991], q_bh=1.0, q_holm=1.0, placebo=None
  - FBQ-917|M100_batch100|naive_high_only|roi: n=10769, dates=18, estimate=1.8619058325307902, date CI=[-0.2330558648658943, 5.714101311870839], game CI=[60.46686903561788, 84.31124102862269], q_bh=1.0, q_holm=1.0, placebo=None
  - FBQ-917|M100_single|naive_high_only|roi: n=10769, dates=18, estimate=0.45854615517893005, date CI=[-0.586025821852088, 2.3291120817460973], game CI=[28.084205965929172, 39.13450087121207], q_bh=1.0, q_holm=1.0, placebo=None
  - FBQ-917|M1000_batch100|optimizer|roi: n=3535, dates=18, estimate=0.2004761244884645, date CI=[-0.36867055176493846, 0.9670593563573759], game CI=[113.02937656906131, 201.76489886602272], q_bh=1.0, q_holm=1.0, placebo=None
  - FBQ-917|M1000_batch100|naive_high_only|roi: n=10769, dates=18, estimate=11.160557211622546, date CI=[-0.2641179180211804, 33.036076112516], game CI=[896.1154180068919, 1778.0600213925109], q_bh=1.0, q_holm=1.0, placebo=None
- EDGE gate (ROI>0 + both CI low>0 + BH/Holm + n>=50 + >=15 dates + model beats B1/mid): passed by 0 cells.
- DEPLOYABLE_FIX evidence cells: ['FBQ-910|tail_fade|late|T=0.20|favorite_yes|minus_placebo', 'FBQ-910|model_edge|late|p_global|minus_placebo', 'FBQ-904|M10_mix0.00_C1|minus_placebo', 'FBQ-904|M10_mix0.00_C5|minus_placebo', 'FBQ-904|M10_mix0.00_C10|minus_placebo', 'FBQ-904|M10_mix0.00_C25|minus_placebo', 'FBQ-904|M10_mix0.00_C100|minus_placebo', 'FBQ-904|M10_mix0.00_C500|minus_placebo', 'FBQ-904|M100_mix0.00_C1|minus_placebo', 'FBQ-904|M100_mix0.00_C5|minus_placebo', 'FBQ-904|M100_mix0.00_C10|minus_placebo', 'FBQ-904|M100_mix0.00_C25|minus_placebo', 'FBQ-904|M100_mix0.00_C100|minus_placebo', 'FBQ-904|M100_mix0.00_C500|minus_placebo', 'FBQ-904|M1000_mix0.00_C5|minus_placebo', 'FBQ-904|M1000_mix0.00_C10|minus_placebo', 'FBQ-904|M1000_mix0.00_C25|minus_placebo', 'FBQ-904|M1000_mix0.00_C100|minus_placebo', 'FBQ-904|M1000_mix0.00_C500|minus_placebo'].

## 7. Why it missed / next branches

- **Why NO EDGE:** on canonical Design B every rescued parent cell remains negative or statistically indistinguishable from zero after exact fees; no cell reaches the EDGE gates (positive ROI with both clustered CI lower bounds >0, BH/Holm <=0.05, n>=50 over >=15 ET dates, and beating B1_market_close and Kalshi mid on Brier/logloss). The increased Design B date count removes the date-gate blocker but does not create a positive edge.
- **Next branch 1:** extend the frozen Design B split to reserve dates as they settle (2026-12-28+) and repeat the powered check on the few cells with the least-negative point estimates, keeping the global BH/Holm ledger.
- **Next branch 2:** use the 4 new candidate features that show non-negative walk-forward increments (if any) inside a single pre-registered NBA PTS model with a price-matched placebo and a longer multi-season real-vig archive; do not add variables per-sweep without global multiplicity control.

## 8. Guardrails

- Parent cells read from frozen parent `.json`; no parent report overwritten. No SQLite DB opened (`translated_main_fair` used = 0; historical consensus_main only; F3 real Kalshi asks only).
- ET slate dates converted from UTC `game_start_utc` to America/New_York; no UTC date slicing on box-score JSONs. F3 uses the full multi-date `quote_time_log` + `results.jsonl` panel (22 ET dates, 33,724+ joined legs).
- Exact taker fee `ceil(0.07*p*(1-p)*100)/100`; spread <= 0.05; DNP excluded; no maker-ROI claim; no naive SGP product baseline; no nth-root smear; no bets/RFQs/trading APIs/secrets; no live process touched; no git push.
- No OOS predictions CSV is kept (verdict is not EDGE or DEPLOYABLE FIX).
- Artifacts: script `research/freebuff_runs/fbq921_infra_rescore_date_gated_cells_on_design_b.py`; metrics JSON + report MD as above.
