# FBQ-714 — Glosten-Milgrom Adverse-Selection Decomposition (alpha, beta) by Time-to-Tip & Cross-Book Dispersion

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False); generated 2026-12-26T18:41:49.144134+00:00; seed 7142026; B=2000.

Research only. No bets, no trading APIs, no database writes, no live wiring, no secrets printed, no git push. All artifacts under `research/freebuff_runs/`.

## 1. Bottom line & promotion gate
- F3 real Kalshi coverage: 960,959 quote rows, 58,873 legs, 20 ET dates (2026-12-03..2026-12-25), 937 games; coverage gate (>=15 dates, >=23k legs) = True.
- `translated_main_fair` rows used = 0; F3 real Kalshi bid/ask only; F1/F2 real-vig ['book_contract', 'book_game_contract', 'consensus_main'] only.
- ET `slate_date` = America/New_York date of `game_start_utc`; Nov 28-29 excluded; DNP/scalar/void excluded.
- Gate: low-alpha window cuts adverse selection Delta_AS >= 30% (BH q<=0.05) AND positive fill-conditional net maker ROI vs Kalshi mid on >=15 ET dates (CI>0, both gid and date): AS reduction pass ids=['ASRED|W1_gt6h_vs_W3|L_bid|gid', 'ASRED|W1_gt6h_vs_W3|L_1c|gid']; maker ROI pass arms=[]; maker BH ROI pass=[].
- Formal multiplicity: 130 tests, BH q<=0.05: 69, Holm q<=0.05: 0.

## 2. Glosten-Milgrom decomposition (F3 quote updates)
Definition: `u_t = mid_t - mid_{t-1}` over consecutive pregame snapshots (dt 1-180m, spread<=0.05). `alpha = sum(u*g)/sum(u^2)`, `g = hit - mid_{t-1}` (permanent/informed/adverse-selection share); `beta = -sum(u_t*u_{t+1})/sum(u_t^2)` (inventory/transitory reversal share); `gamma = 1 - alpha - beta` (order-processing/noise).

| cell | n_upd | alpha | alpha gid CI | beta | beta gid CI | gamma |
|---|---:|---:|---|---:|---|---:|
| ALL | 878187 | 0.9400 | [0.6980412680954708, 1.1776340977174773] | 0.1060 | [0.08742234999548591, 0.12495221791015992] | -0.0460 |
| WIN/W1_gt6h | 306552 | 0.9169 | [0.5190396290717265, 1.322995736441917] | 0.0922 | [0.06642275711563898, 0.12061777567676307] | -0.0091 |
| WIN/W2_2_6h | 357565 | 0.3990 | [-0.041552337913311484, 0.8218285984470604] | 0.1628 | [0.14879689540802296, 0.17673593226338974] | 0.4382 |
| WIN/W3_30_120m | 159004 | 1.2769 | [0.7277450680997546, 1.901784380760432] | 0.0718 | [0.04055967888499156, 0.10793034883551127] | -0.3487 |
| WIN/W4_lt30m | 55066 | 1.3073 | [0.6041234710475639, 1.9420427043870698] | nan | [None, None] | nan |
| SPORT/NBA/W1_gt6h | 184472 | 0.6230 | [0.02037516841249239, 1.2087243318273522] | 0.1121 | [0.08226190911716397, 0.1495441970989205] | 0.2649 |
| SPORT/NCAAB/W1_gt6h | 107414 | 1.2260 | [0.7086672616668035, 1.8235644831937965] | 0.0582 | [0.025610797775779494, 0.10001915679421676] | -0.2842 |
| SPORT/NHL/W1_gt6h | 14666 | 1.9594 | [0.4306705207031398, 3.5915454455264393] | 0.2165 | [0.17599975289999314, 0.25369928331222513] | -1.1758 |
| SPORT/NBA/W2_2_6h | 199152 | 0.4064 | [-0.049155352633265405, 0.8364432109951914] | 0.1809 | [0.16227454851391887, 0.20063393637256344] | 0.4127 |
| SPORT/NCAAB/W2_2_6h | 129522 | 0.2372 | [-0.8707191977937481, 1.325222255484471] | 0.1244 | [0.10296013123282188, 0.14637682912253738] | 0.6384 |
| SPORT/NHL/W2_2_6h | 28891 | 1.1519 | [-0.25956886496337656, 2.620544654538938] | 0.1521 | [0.12560877396067616, 0.1793117705931808] | -0.3040 |
| SPORT/NBA/W3_30_120m | 80739 | 1.2286 | [0.6070215521130403, 1.9852229653448983] | 0.0769 | [0.03583649883435075, 0.13078710014470638] | -0.3055 |
| SPORT/NCAAB/W3_30_120m | 66143 | 1.5339 | [0.2982826943713351, 2.7706584832011454] | 0.0408 | [0.002650066900987952, 0.07739123577823906] | -0.5748 |
| SPORT/NHL/W3_30_120m | 12122 | 0.1778 | [-1.6471851855245876, 2.1090903346617416] | 0.2236 | [0.18781264618150295, 0.25726888073334037] | 0.5985 |
| SPORT/NBA/W4_lt30m | 26767 | 1.4651 | [0.6386012042574953, 2.0907980328821543] | nan | [None, None] | nan |
| SPORT/NCAAB/W4_lt30m | 24144 | 0.8239 | [-0.7393873396291936, 2.304894085547962] | nan | [None, None] | nan |
| SPORT/NHL/W4_lt30m | 4155 | 2.0216 | [-0.8904079835367906, 4.792958685519488] | nan | [None, None] | nan |
| SPB/1c/W1_gt6h | 97704 | 1.2713 | [0.5381896468432485, 1.99981598240829] | 0.0740 | [0.023455236728270896, 0.17050180473195345] | -0.3453 |
| SPB/2c/W1_gt6h | 83519 | 0.3360 | [-0.48221721638240894, 1.1691163560488695] | 0.1010 | [0.08251025307282085, 0.12139441326881478] | 0.5630 |
| SPB/3-5c/W1_gt6h | 125329 | 0.9123 | [0.4827830906430582, 1.3798488717146986] | 0.1002 | [0.07002127881723441, 0.14204235174938634] | -0.0126 |
| SPB/1c/W2_2_6h | 175698 | 0.3126 | [-0.3512488651382982, 1.024085600513438] | 0.1253 | [0.10996629384927736, 0.14150197438576445] | 0.5621 |
| SPB/2c/W2_2_6h | 103858 | 0.2324 | [-0.42656190444136893, 0.9089086560150743] | 0.1699 | [0.14571603948703682, 0.19189863255193076] | 0.5977 |
| SPB/3-5c/W2_2_6h | 78009 | 0.7135 | [-0.08365722416505053, 1.4842887102874898] | 0.2160 | [0.19219195775729128, 0.23968447657081676] | 0.0705 |
| SPB/1c/W3_30_120m | 79198 | 1.2677 | [0.49992809759589735, 2.0235745433612933] | 0.0525 | [0.024121366474614853, 0.08597801831008153] | -0.3202 |
| SPB/2c/W3_30_120m | 44963 | 1.1605 | [0.27050706884937825, 2.0980022052126124] | 0.0736 | [0.040485995515505746, 0.10759946256667208] | -0.2340 |
| SPB/3-5c/W3_30_120m | 34843 | 1.3834 | [0.734684467614048, 2.4121867072951377] | 0.0958 | [0.040449062840753953, 0.17733710976331266] | -0.4792 |
| SPB/1c/W4_lt30m | 24121 | 1.4030 | [0.42676897177030154, 2.285925636000504] | nan | [None, None] | nan |
| SPB/2c/W4_lt30m | 17730 | 1.2907 | [0.21746432732812343, 2.319647947381197] | nan | [None, None] | nan |
| SPB/3-5c/W4_lt30m | 13215 | 1.2199 | [0.08359019992753536, 2.023808197724788] | nan | [None, None] | nan |
| DISP/low/W1_gt6h | 106992 | 0.9383 | [0.44735950470110175, 1.3704094267538] | 0.1085 | [0.05421719047927927, 0.19316962974957128] | -0.0468 |
| DISP/high/W1_gt6h | 188974 | 0.8875 | [0.33507696648893537, 1.4447273727439613] | 0.0829 | [0.05759813819331856, 0.10741902516259894] | 0.0296 |
| DISP/low/W2_2_6h | 132037 | -0.0134 | [-0.6097430481093772, 0.638464480614684] | 0.2020 | [0.186251852885153, 0.21848242409635554] | 0.8114 |
| DISP/high/W2_2_6h | 208299 | 0.6203 | [0.03891523455816087, 1.1935232615146774] | 0.1429 | [0.12560920570383188, 0.1614268450875698] | 0.2367 |
| DISP/low/W3_30_120m | 66033 | 0.8931 | [0.08431332397575543, 1.6593050976392665] | 0.1198 | [0.08165980482445408, 0.15981416427983106] | -0.0128 |
| DISP/high/W3_30_120m | 86280 | 1.4631 | [0.805023883180263, 2.3061845841264144] | 0.0507 | [0.019023985418149165, 0.08930742766290613] | -0.5139 |
| DISP/low/W4_lt30m | 23209 | 1.0478 | [0.010424990214157027, 1.8580484713244825] | nan | [None, None] | nan |
| DISP/high/W4_lt30m | 29658 | 1.5001 | [0.6158696171302954, 2.2932979669929834] | nan | [None, None] | nan |

Gamma in the GM decomposition is the residual after alpha and beta; alpha is the adverse-selection (permanent information) share.

## 3. Fill-conditional maker simulation (F3 real Kalshi, >=15 ET dates)
Strict fill rule: `future_min_ask <= L` with L = bid or passive-capped bid+1c; maker fee `ceil(0.0175*p*(1-p)*100)/100`, taker fee `ceil(0.07*p*(1-p)*100)/100`; unfilled = no position. Maker claims use real F3 quotes with full 15+ ET dates (CoS-064 Guardrail 3); `shadow_sim.parquet` is 10-date diagnostic only.

| arm | n | fill | y_fill | y_all | AS | roi_fill | roi gid CI | roi date CI | d_vs_mid | d_vs_mid gid CI | dates |
|---|---:|---:|---:|---:|---:|---:|---|---|---|---|---:|---:|
| MAKER/W1_gt6h/ALL/L_bid | 44729 | 0.277 | 0.481 | 0.496 | -0.0157 | -0.0325 | [-0.051039515908405365, -0.014147819503304617] | [-0.05298046572876005, -0.009204368877302709] | 0.0280 | [0.027293848452955745, 0.028906396240364916] | 20 |
| MAKER/W1_gt6h/ALL/L_1c | 44729 | 0.462 | 0.489 | 0.496 | -0.0075 | -0.0343 | [-0.04587959018231875, -0.02225553723382549] | [-0.04529997595828552, -0.021649343594980084] | 0.0166 | [0.016275169612298353, 0.017062390414677466] | 20 |
| MAKER/W2_2_6h/ALL/L_bid | 52544 | 0.202 | 0.468 | 0.498 | -0.0307 | -0.0327 | [-0.05202492047535365, -0.01265238687931766] | [-0.05228333063899821, -0.013139811457479925] | 0.0254 | [0.024706882137009143, 0.026222148086005544] | 18 |
| MAKER/W2_2_6h/ALL/L_1c | 52544 | 0.344 | 0.475 | 0.498 | -0.0236 | -0.0331 | [-0.046370718955986524, -0.01942816382127725] | [-0.04703002303722504, -0.0193394475297807] | 0.0161 | [0.015724361173748758, 0.016476973610620258] | 18 |
| MAKER/W3_30_120m/ALL/L_bid | 56248 | 0.064 | 0.459 | 0.499 | -0.0396 | -0.0585 | [-0.09020663311652789, -0.024965494309321774] | [-0.08676366474827518, -0.03032931508184639] | 0.0243 | [0.023330061825138082, 0.025363572682163632] | 18 |
| MAKER/W3_30_120m/ALL/L_1c | 56248 | 0.127 | 0.467 | 0.499 | -0.0313 | -0.0515 | [-0.07483480054008908, -0.028286342098956634] | [-0.06965012200330147, -0.03354806103516687] | 0.0152 | [0.014628965855606569, 0.015683839843243143] | 18 |
| MAKER/W1_gt6h/Z3/L_bid | 3280 | 0.430 | 0.462 | 0.499 | -0.0366 | -0.0727 | [-0.13209868801431368, -0.015234690574381798] | [-0.12525223770570684, -0.022373398308551142] | 0.0322 | [0.03021533076570969, 0.034125617123249165] | 20 |
| MAKER/W1_gt6h/Z3/L_1c | 3280 | 0.543 | 0.468 | 0.499 | -0.0308 | -0.0696 | [-0.115867468620892, -0.02273128343116986] | [-0.11190586516619117, -0.02578435669533289] | 0.0250 | [0.02379971298341749, 0.026292135445561398] | 20 |

### Adverse-selection reduction tests (vs W3 30-120m reference = latest fill-observable window, same limit)
Note: W4 (<30m) has exactly one snapshot per ticker-side in the ~30m quote cadence and zero strictly-future pre-tip asks, so W4 maker fill simulation is structurally empty; W3 entry quotes are filled by the observed <30m snapshot. W4 GM quote-update alpha is still estimated (beta needs a next pre-tip snapshot and is n/a for W4).
| test | ref AS | win AS | delta AS | reduction ratio | 95% CI (gid) | p | BH q | Holm q |
|---|---:|---:|---:|---:|---|---:|---:|---:|
| ASRED/W1_gt6h_vs_W3/L_bid/gid | -0.0396 | -0.0157 | 0.0239 | 0.604 | [0.0029251887967049073, 0.044914829056057065] | 0.0125 | 0.024241610538014574 | 1.0 |
| ASRED/W2_2_6h_vs_W3/L_bid/gid | -0.0396 | -0.0307 | 0.0089 | 0.225 | [-0.011595303186484131, 0.029014856266189628] | 0.1969 | 0.341296018657338 | 0.06496751624187906 |
| ASRED/W1_gt6h_vs_W3/L_1c/gid | -0.0313 | -0.0075 | 0.0238 | 0.761 | [0.007936232723264927, 0.03973125852924792] | 0.0005 | 0.0010151174412793603 | 1.0 |
| ASRED/W2_2_6h_vs_W3/L_1c/gid | -0.0313 | -0.0236 | 0.0076 | 0.244 | [-0.00751782753131796, 0.02292250679296827] | 0.1659 | 0.2941097019058039 | 1.0 |

### shadow_sim.parquet diagnostic (10 ET dates < 15; not claim-eligible)
- rows=9989, dates=10 (2026-12-08..2026-12-21), diagnostic_only=True; raw shadow_quotes.db not opened (offloaded).
- ALL|L_bid: n=9989 fill=0.126 AS=0.021327905140098524 roi_fill=-0.009738565015733835 ci_gid=[-0.05656747788733537, 0.04331734230375589]
- Z3_35_65c|L_bid: n=1701 fill=0.205 AS=-0.0025796184800016553 roi_fill=-0.003857891403236032 ci_gid=[-0.1465649338760334, 0.12338421943980325]
- ALL|L_1c: n=9989 fill=0.251 AS=0.004710604312271327 roi_fill=-0.017817406117155973 ci_gid=[-0.049284475261992075, 0.014846743835492521]
- Z3_35_65c|L_1c: n=1701 fill=0.297 AS=-0.01257734239032371 roi_fill=-0.027821688270629148 ci_gid=[-0.12858144882257913, 0.06696004748016911]

## 4. Creative variables (t2735u, chronological expanding-threshold tests)
- CV1_xrung_disp: cross-rung same-ladder prior quote-velocity std (yes-side, causal at entry).
- CV2_quote_vol3: std of last up to 3 own quote updates (prior snapshots, causal at entry).
- CV3_imbalance: |yes_bid_size - yes_ask_size|/(sum) order-book imbalance at entry.
Walk-forward cutoffs use strictly earlier ET dates (evaluate on dates[3:], >=15 ET dates per window).

| cell | low AS | low roi_fill | low n/dates | high AS | high roi_fill | high n/dates |
|---|---:|---:|---|---:|---:|---|
| CV1_xrung_disp/W1_gt6h | -0.0804077121938705 | -0.09334233673161633 | 2667/16 | 0.017438243612740323 | 0.05188188323705538 | 1998/17 |
| CV1_xrung_disp/W3_30_120m | -0.032086319605799885 | -0.03528071138118135 | 21994/15 | -0.023235184709204937 | -0.05102655034130487 | 20576/15 |
| CV2_quote_vol3/W1_gt6h | -0.01514025541457037 | -0.03642264718604227 | 9260/15 | -0.01316531644285085 | -0.03771283208862744 | 6016/15 |
| CV2_quote_vol3/W3_30_120m | -0.038189030077721675 | -0.03768152976494558 | 23563/15 | -0.028378234076501807 | -0.055559174377317354 | 22546/15 |
| CV3_imbalance/W1_gt6h | -0.009571308985920401 | -0.030392706539573343 | 20244/17 | -0.008565659596954656 | -0.03475309861553581 | 18140/17 |
| CV3_imbalance/W3_30_120m | -0.029476933606288225 | -0.04501322658060657 | 21871/15 | -0.03341061981538185 | -0.047853278778180415 | 25691/15 |

- CV|CV1_xrung_disp|W1_gt6h|delta_AS_low_minus_high|gid: point=-0.09784595580661082 CI=[-0.1758801908359024, -0.028223157282845003] p=0.0024987506246876563 BH q=0.0049217815334756864 Holm q=0.06496751624187906
- CV|CV1_xrung_disp|W1_gt6h|low_roi_fill_gt0|gid: point=-0.09334233673161633 CI=[-0.18107465592152594, -0.022027895507212535] p=0.992503748125937 BH q=1.0 Holm q=1.0
- CV|CV1_xrung_disp|W3_30_120m|delta_AS_low_minus_high|gid: point=-0.008851134896594948 CI=[-0.040241969528272914, 0.024466424272629378] p=0.2893553223388306 BH q=0.48225887056471767 Holm q=0.06496751624187906
- CV|CV1_xrung_disp|W3_30_120m|low_roi_fill_gt0|gid: point=-0.03528071138118135 CI=[-0.07309072968514772, 0.003453459253116626] p=0.9585207396301849 BH q=1.0 Holm q=1.0
- CV|CV2_quote_vol3|W1_gt6h|delta_AS_low_minus_high|gid: point=-0.00197493897171952 CI=[-0.022948252166771908, 0.01904875207134275] p=0.4097951024487756 BH q=0.6576958434363065 Holm q=0.06496751624187906
- CV|CV2_quote_vol3|W1_gt6h|low_roi_fill_gt0|gid: point=-0.03642264718604227 CI=[-0.05784869446783806, -0.01667838205540597] p=1.0 BH q=1.0 Holm q=1.0
- CV|CV2_quote_vol3|W3_30_120m|delta_AS_low_minus_high|gid: point=-0.009810796001219868 CI=[-0.03660856304576586, 0.01802377040246101] p=0.239880059970015 BH q=0.40499230904028505 Holm q=0.06496751624187906
- CV|CV2_quote_vol3|W3_30_120m|low_roi_fill_gt0|gid: point=-0.03768152976494558 CI=[-0.06902769768502896, -0.005117571309012647] p=0.9880059970014993 BH q=1.0 Holm q=1.0
- CV|CV3_imbalance|W1_gt6h|delta_AS_low_minus_high|gid: point=-0.0010056493889657458 CI=[-0.015360471626672369, 0.012880671362840691] p=0.4592703648175912 BH q=0.728111553979108 Holm q=1.0
- CV|CV3_imbalance|W1_gt6h|low_roi_fill_gt0|gid: point=-0.030392706539573343 CI=[-0.04507040028421096, -0.015954310022636295] p=1.0 BH q=1.0 Holm q=1.0
- CV|CV3_imbalance|W3_30_120m|delta_AS_low_minus_high|gid: point=0.003933686209093623 CI=[-0.022112942537493463, 0.02891900248454304] p=0.6031984007996002 BH q=0.9335213345708098 Holm q=0.06496751624187906
- CV|CV3_imbalance|W3_30_120m|low_roi_fill_gt0|gid: point=-0.04501322658060657 CI=[-0.08071313129926477, -0.0077618811837991] p=0.9910044977511244 BH q=1.0 Holm q=0.06496751624187906

## 5. Historical F1/F2 real-vig walk-forward (B1_market_close baseline)
| fold | train | test | n_test | dates | gids | delta Brier (model-B1) | gid CI | date CI | delta logloss | gid CI | ROI all taker proxy | ROI gated (n) |
|---|---|---|---:|---:|---:|---:|---|---|---:|---|---|---|
| F1 | 2023-24 | 2024-25 | 116868 | 198 | 6408 | 0.00001 | [-2.3180803720409817e-05, 4.819118249417323e-05] | [-2.765245855031071e-05, 5.1285055241240525e-05] | 0.00002 | [-6.444084383154434e-05, 9.331009261405313e-05] | -0.0930 | -0.08612391628959902 (62) |
| F2 | 2023-24,2024-25 | 2025-26 | 115568 | 196 | 6360 | -0.00002 | [-5.651820014810939e-05, 1.3732758631005975e-05] | [-5.491302364729375e-05, 9.91237839902869e-06] | -0.00010 | [-0.0002124364220142593, 1.631502550490412e-05] | -0.0927 | 0.027923009441415902 (3) |

Notes: F1/F2 real-vig rows carry closing consensus_main/book prices only (no intraday quote trajectory locally), so the GM time-to-tip decomposition is estimable only on F3 real Kalshi quotes; F1/F2 tests use spread-based alpha proxy (low_spread = train-median split) and walk-forward logistic model vs B1_market_close. Zero gid overlap verified in both folds.

## 6. F3 causal OOS model vs Kalshi mid/ask
- n=47562, dates=15 (2026-12-06..2026-12-25), gids=660
- Brier model=0.12757 vs mid=0.12759 vs ask=0.12769; delta vs mid=-0.00002 gid CI=[-5.923136459929368e-05, 2.6882286000898702e-05] date CI=[-4.5845796049240515e-05, 1.3151693786929958e-05] p=0.23638180909545228
- logloss model=0.41031 vs mid=0.41036; delta=-0.00005 gid CI=[-0.00023277403532957639, 0.00015489018530952695] p=0.33033483258370816
- taker ROI all at ask=-0.0440 gid CI=[-0.044474166799241696, -0.0435427269611286]; model-gated (p_model-ask-fee>0) n=0 ROI=None gid CI=[None, None] date CI=[None, None]; gate2 (p_model-mid>0) n=24082 ROI=-0.02176516427671364 gid CI=[-0.028528296350173527, -0.015281586035683546] date CI=[-0.027207288386918813, -0.01716205111105151]

## 7. Frozen evaluator + blind recompute
- frozen_evaluator ran=True; variants=['HIST_F1_B1_close', 'HIST_F2_B1_close', 'F3_W3_mid', 'F3_W3_ask']; blind_recompute (on F3 W3 vs Kalshi mid)={"result": "PROMOTE_OK", "preds": "/workspace/master-betting/research/freebuff_runs/fbq714_work/pred_tmp/tmp_preds_F3_blind.csv", "reproduction_ok": true, "promotion_edge": "PASS", "brier_skill_vs_market": 0.00013652218137172323, "preds_sha256": "c461f78ca953e6b03522198ca4fdd0f0099fbbd0e263f4625e56558f1dcc5721", "claimed": "/workspace/master-betting/research/freebuff_runs/fbq714_work/pred_tmp/tmp_
- Dual baseline: F3 model delta Brier/logloss vs Kalshi mid is reported above (fair benchmark); the frozen-evaluator ask variant treats executable Kalshi ask as p_market, so its Brier skill vs ask is not a vs-mid claim.
- frozen HIST_F1_B1_close: n=116868, brier=0.23842794781721408, brier_skill_vs_market=-5.312091882547776e-05, roi_post_fee=-0.04444874001736782, roi_cluster_ci=[-0.04621512028096615, -0.04245600171430825]
- frozen HIST_F2_B1_close: n=115568, brier=0.24035923699623532, brier_skill_vs_market=8.936017283767139e-05, roi_post_fee=-0.0430081874262416, roi_cluster_ci=[-0.04494838408755057, -0.0411859690748493]
- frozen F3_W3_mid: n=47562, brier=0.12757271614822502, brier_skill_vs_market=0.00013652218137172323, roi_post_fee=-0.05383711154054096, roi_cluster_ci=[-0.07438891674359362, -0.030878125858061493]
- frozen F3_W3_ask: n=47562, brier=0.12757271614822502, brier_skill_vs_market=0.0009188536446834705, roi_post_fee=-0.09309183652259828, roi_cluster_ci=[-0.11067829734391858, -0.0739025020256418]
- Temporary prediction CSVs deleted after evaluation per disk-hygiene rule (non-winning study; no raw preds kept).

## 8. Mechanism, counterargument, verdict
- Mechanism: alpha is the permanent/adverse-selection share of quote updates; beta the transitory/inventory reversal share; gamma the residual order-processing/noise share. The hypothesis was that early time-to-tip windows (>6h) have lower alpha and therefore lower fill-conditional adverse selection and positive maker ROI vs Kalshi mid.
- Counterargument tested head-on: early windows may show lower alpha/noise but also wider/sparser books; the gate requires both Delta_AS reduction >=30% (BH q<=0.05) and positive fill-conditional net maker ROI vs mid with positive gid- and date-clustered CIs over >=15 ET dates.
- Reading note: AS = y_fill - y_all is negative when fills are adversely selected; a positive Delta_AS reduction means AS moves toward zero (less negative). The maker arm `d_fill_vs_mid` (maker fill ROI minus Kalshi-mid taker ROI on the same filled legs) is mechanically positive because mid sits between bid and ask; the stricter gate uses absolute net maker ROI_fill > 0 with gid and date CIs > 0.
- GM finding: alpha is lowest in 2-6h (W2=0.3990) vs <30m (W4=1.3073); W2-vs-W4 alpha difference gid CI=[0.0880385652522355, 1.6363216146321338], BH q=0.03534997207278714; W1 >6h alpha CI is wide, so the low-alpha effect is clearest in the 2-6h window. Gamma is the residual and can be negative when alpha+beta>1 in finite samples.
- Maker finding: despite W1 ADVERSE-SELECTION REDUCTION passing for bid (ratio=0.604) and bid+1c (ratio=0.761), absolute fill-conditional net maker ROI is -0.0325 (bid, gid CI [-0.051039515908405365, -0.014147819503304617]) and -0.0343 (bid+1c, gid CI [-0.04587959018231875, -0.02225553723382549]); both CIs are below 0, so the promotion bar fails.
- Result: AS reduction pass ids=['ASRED|W1_gt6h_vs_W3|L_bid|gid', 'ASRED|W1_gt6h_vs_W3|L_1c|gid']; maker ROI pass arms=[]; verdict=NO EDGE.

## 9. Limitations
- quote_time_log cadence is ~30 min, so sub-30m microstructure and queue position are coarse; the >6h window has 20 ET dates but sparse fills.
- F1/F2 historical real-vig data carry closing prices only (no intraday quote trajectory), so GM time-to-tip decomposition is F3-only; F1/F2 tests are cross-sectional spread-proxy and model calibration checks.
- `cross-book dispersion` is proxied on F3 by model-book vs Kalshi-book disagreement (|model_p-mid|) because odds_hist.db has no Dec-2026 snapshot coverage; the maker arms also stratify by Kalshi spread bucket (1c/2c/3-5c).
- shadow_sim.parquet has 10 ET dates (<15) and raw shadow_quotes.db is offloaded; it is diagnostic only and supports no maker claim.
- Historical NCAAB real-vig data exists for 2024-25/2025-26 only (not 2023-24); F1 NCAAB test has no 2023-24 train rows.

## 10. Artifacts
- Script: `fbq714_slq075_c1_glosten_milgrom_adverse_selection_time_to_tip_maker_window.py`
- Metrics JSON: `fbq714_slq075_c1_glosten_milgrom_adverse_selection_time_to_tip_maker_window.json`
- Report: `fbq714_slq075_c1_glosten_milgrom_adverse_selection_time_to_tip_maker_window.md`
- 5-line verified summary appended to `MASTER_FINDINGS.md`
- Per-row OOS pred CSVs were built only as temp files for frozen_evaluator/blind_recompute and deleted after (non-winning study; disk-hygiene rule).

### Guardrails
- CoS-064 G1: zero translated_main_fair rows; real-vig/real-ask only; exact Kalshi ceil fees; spread<=0.05; DNP/scalar/void excluded.
- CoS-064 G2: ET slate_date from UTC game_start_utc on all joins; full 15+ ET-date F3 coverage verified.
- CoS-064 G3: fill-conditional maker simulation across full F3 >=15 ET dates using maker_fill_simulator.py conventions; shadow_sim.parquet diagnostic only (10 dates); raw shadow_quotes.db absent and never searched/written.
- No SQLite writes; no live/API/secrets; no git commit/push.
