# GH-020: Simultaneous Kelly for Overlapping Parlay Tickets

Research only (derived parquet/CSV/JSONL; no SQLite, recorder, live process, API, bet, or raw prediction dumps).

## 1. Verdict and protocol
- Verdict: **NO EDGE**
- F3 coverage gate=PASS (ET dates=21, model_p ticker-sides=52713); F1 simultaneous ticket ROI=-0.100 (CI [-0.28693783031822445, 0.09532688357170135]); F2 ROI=-0.125 (CI [-0.2806281088387991, 0.03891826409878591]); F3 diagnostic ROI=0.542 (CI [-0.21499167927242266, 1.4770156653540742]); no robust positive OOS edge. Risk-reduction criteria (not met) do not establish a deployable edge.
- Caps: {'ticket': 0.05, 'leg': 0.12, 'game': 0.2, 'sport': 0.4, 'cluster': 0.25, 'total': 0.5}; MC S=1000; bootstrap B=2000; cluster threshold=0.25.
- Probabilities: raw causal model probabilities as supplied; no calibration fit or tuned alpha.
- F3 coverage gate: PASS (all-window ET dates=21, model_p ticker-sides=52713); selected F3 positive-edge tickers=6721 on 20 dates.

## 2. Inputs, causal folds, covariance and RFQ limitation
- Historical: `fs_parlay_legs.parquet`, real-vig `consensus_main` (NBA, normal p from causal f_mean/f_sd) and `book_game_contract` (NCAAB, f_p_model); `translated_main_fair` excluded.
- F1: test 2024-25 NBA (train covariance 2023-24). F2: test 2025-26 NBA+NCAAB (train 2023-24/2024-25; NCAAB 2024-25 only). F3: 2026-27 Dec real-Kalshi diagnostic, covariance trained on 2023-24..2025-26 historical fair residuals.
- RFQ: No prior-season RFQ combo fills exist; earliest credible RFQ rows are late 2026. Prior-date small-leg accepted-fill cuts are selected-fill biased and lack declined-quote denominator. F3 stress multiplies ticket cost by the prior small-leg median cut; it is not a prior-season censoring fit. Prior small-leg cuts n=8, median=1.08191; prior-season RFQ combo quotes available=False.
- F3 covariance NBA: same-player-cross-stat=0.163543, same-game-other=-0.00367388, cross-game=0.00120987
- F3 covariance NCAAB: same-player-cross-stat=0, same-game-other=0.100713, cross-game=0.000152133
- F3 covariance NFL: same-player-cross-stat=0.394713, same-game-other=0.031092, cross-game=0.00222912
- F3 covariance NHL: same-player-cross-stat=0.141979, same-game-other=0.0223826, cross-game=-0.00846233

## F1 results (2024-25; sports=['NBA'])
- Trades: dates=162, tickets=1266 (2-leg=746, 3-leg=520).
- simultaneous Kelly (caps): terminal=$0.935386 total_log=-6.97455 mean_log/date=-0.0430528 maxDD=0.999065 ruin=1 ROI=-0.25862 turnover=3.86305 tickets=1266
- independent 0.25x Kelly: terminal=$0.821863 total_log=-7.10394 mean_log/date=-0.0438515 maxDD=0.999178 ruin=1 ROI=-0.558118 turnover=1.79026 tickets=1266
- equal-weight 20%/slate: terminal=$0.812357 total_log=-7.11557 mean_log/date=-0.0439233 maxDD=0.999188 ruin=1 ROI=-0.277896 turnover=3.59555 tickets=1266
- flat 1% bankroll/ticket: terminal=$177.258 total_log=-1.73015 mean_log/date=-0.0106799 maxDD=0.822742 ruin=0 ROI=-0.123504 turnover=6.66169 tickets=1266
- flat $10/ticket ($1000 start): terminal=$0 total_log=-27.631 mean_log/date=-0.213202 maxDD=1 ruin=1 ROI=-0.113518 turnover=8.80917 tickets=1266
- simultaneous bootstrap: median terminal=$0.978288 CI=[0.785474, 306.702]; median maxDD=0.999107 CI=[0.966984, 0.999771]; ruin prob=0.5755 CI=[0, 1]; median ROI=-0.259187 CI=[-0.521041, 0.0635254]
- cap audit: all_respected=True max_total=0.24 max_ticket=0.05 max_leg=0.12 max_game=0.2 max_sport=0.24 max_cluster=0.24 opt_fail_dates=0 zero_stake_dates=0
- vs ind_kelly: dlog/date=0.000798675 CI=[-0.0314877, 0.0342807] p=0.936532; dTotalLog=0.129385 CI=[-4.41381, 3.41483]; maxDDred=0.000113523 CI=[-0.0324381, 0.021264]; ruinred=0 CI=[-1, 1]; dROI=0.299497 CI=[0.0312836, 0.526369]
- vs equal_weight: dlog/date=0.000870487 CI=[-0.0152159, 0.0162937] p=0.911544; dTotalLog=0.141019 CI=[-1.72555, 2.24916]; maxDDred=0.000123029 CI=[-0.00819436, 0.0147999]; ruinred=0 CI=[-1, 1]; dROI=0.0192756 CI=[-0.105776, 0.163563]
- vs flat_1pct: dlog/date=-0.0323728 CI=[-0.0546829, -0.00825549] p=0.009995; dTotalLog=-5.2444 CI=[-5.90108, -1.43146]; maxDDred=-0.176322 CI=[-0.365124, -0.0151516]; ruinred=-1 CI=[-1, 0]; dROI=-0.135117 CI=[-0.320832, 0.102425]
- vs flat_fixed: dlog/date=0.17015 CI=[-0.0366744, 0.1868] p=0.604698; dTotalLog=20.6565 CI=[-5.94125, 30.2615]; maxDDred=0.000935386 CI=[-0.541718, 0.00399483]; ruinred=0 CI=[-1, 1]; dROI=-0.145102 CI=[-0.372661, 0.325015]
- ticket ROI (price-cost, gid-boot) simultaneous_kelly: n=1266 games=233 point=-0.100477 CI=[-0.286938, 0.0953269] p2=0.308846
- ticket ROI (price-cost, gid-boot) ind_kelly: n=1266 games=233 point=-0.0816549 CI=[-0.261877, 0.0906263] p2=0.368816
- ticket ROI (price-cost, gid-boot) equal_weight: n=1266 games=233 point=-0.0947993 CI=[-0.268987, 0.0846273] p2=0.290855
- ticket ROI (price-cost, gid-boot) flat_1pct: n=1266 games=233 point=-0.0845263 CI=[-0.269829, 0.107121] p2=0.35982

## F2 results (2025-26; sports=['NBA', 'NCAAB'])
- Trades: dates=172, tickets=1925 (2-leg=1244, 3-leg=681).
- simultaneous Kelly (caps): terminal=$0.931007 total_log=-6.97924 mean_log/date=-0.040577 maxDD=0.999069 ruin=1 ROI=-0.490791 turnover=2.03563 tickets=1925
- independent 0.25x Kelly: terminal=$0.628406 total_log=-7.37232 mean_log/date=-0.0428624 maxDD=0.999372 ruin=1 ROI=-0.545648 turnover=1.83153 tickets=1925
- equal-weight 20%/slate: terminal=$0.948981 total_log=-6.96012 mean_log/date=-0.0404658 maxDD=0.999051 ruin=1 ROI=-0.45354 turnover=2.20278 tickets=1925
- flat 1% bankroll/ticket: terminal=$25.0777 total_log=-3.68578 mean_log/date=-0.0214289 maxDD=0.975369 ruin=0 ROI=-0.25238 turnover=3.86291 tickets=1925
- flat $10/ticket ($1000 start): terminal=$0 total_log=-27.631 mean_log/date=-0.200807 maxDD=1 ruin=1 ROI=-0.417171 turnover=2.3971 tickets=1925
- simultaneous bootstrap: median terminal=$0.984056 CI=[0.775872, 26.5825]; median maxDD=0.999031 CI=[0.984373, 0.999469]; ruin prob=0.5395 CI=[0, 1]; median ROI=-0.503863 CI=[-0.804486, -0.00283096]
- cap audit: all_respected=True max_total=0.25 max_ticket=0.05 max_leg=0.12 max_game=0.2 max_sport=0.24 max_cluster=0.25 opt_fail_dates=0 zero_stake_dates=0
- vs ind_kelly: dlog/date=0.00228535 CI=[-0.0187896, 0.022324] p=0.85957; dTotalLog=0.39308 CI=[-2.28146, 2.56376]; maxDDred=0.000302601 CI=[-0.0121211, 0.0111285]; ruinred=0 CI=[-1, 1]; dROI=0.054857 CI=[-0.215411, 0.271212]
- vs equal_weight: dlog/date=-0.000111175 CI=[-0.0214334, 0.0203838] p=0.975512; dTotalLog=-0.0191221 CI=[-2.98409, 2.21609]; maxDDred=-1.79741e-05 CI=[-0.0166115, 0.0111591]; ruinred=0 CI=[-1, 1]; dROI=-0.0372505 CI=[-0.250636, 0.23061]
- vs flat_1pct: dlog/date=-0.0191481 CI=[-0.0369112, -0.00100529] p=0.0349825; dTotalLog=-3.29347 CI=[-5.18474, -0.216891]; maxDDred=-0.0237 CI=[-0.139179, -0.000186855]; ruinred=-1 CI=[-1, 0]; dROI=-0.23841 CI=[-0.509535, 0.169195]
- vs flat_fixed: dlog/date=0.16023 CI=[-0.0257172, 0.177773] p=0.106947; dTotalLog=20.6518 CI=[-4.42336, 30.577]; maxDDred=0.000931007 CI=[-0.136469, 0.0141781]; ruinred=0 CI=[0, 1]; dROI=-0.0736191 CI=[-0.665021, 0.280199]
- ticket ROI (price-cost, gid-boot) simultaneous_kelly: n=1925 games=496 point=-0.124745 CI=[-0.280628, 0.0389183] p2=0.134933
- ticket ROI (price-cost, gid-boot) ind_kelly: n=1925 games=496 point=-0.145552 CI=[-0.273297, -0.0162564] p2=0.031984
- ticket ROI (price-cost, gid-boot) equal_weight: n=1925 games=496 point=-0.145093 CI=[-0.266521, -0.020843] p2=0.0249875
- ticket ROI (price-cost, gid-boot) flat_1pct: n=1925 games=496 point=-0.144053 CI=[-0.273992, -0.00668474] p2=0.0429785

## F3 results (2026-27_Dec_F3; sports=['NBA', 'NCAAB', 'NHL'])
- Trades: dates=20, tickets=298 (2-leg=204, 3-leg=94).
- simultaneous Kelly (caps): terminal=$1749.16 total_log=0.559136 mean_log/date=0.0279568 maxDD=0.677488 ruin=0 ROI=0.180374 turnover=4.15338 tickets=298
- independent 0.25x Kelly: terminal=$3089.26 total_log=1.12793 mean_log/date=0.0563966 maxDD=0.83025 ruin=0 ROI=0.355307 turnover=5.88016 tickets=298
- equal-weight 20%/slate: terminal=$4066.01 total_log=1.40266 mean_log/date=0.0701332 maxDD=0.454896 ruin=0 ROI=0.547219 turnover=5.6029 tickets=298
- flat 1% bankroll/ticket: terminal=$2347.32 total_log=0.853274 mean_log/date=0.0426637 maxDD=0.39344 ruin=0 ROI=0.394414 turnover=3.416 tickets=298
- flat $10/ticket ($1000 start): terminal=$2511.83 total_log=0.92101 mean_log/date=0.0460505 maxDD=0.414652 ruin=0 ROI=0.507324 turnover=2.98 tickets=298
- simultaneous bootstrap: median terminal=$1613.57 CI=[68.0515, 78681]; median maxDD=0.73826 CI=[0.4375, 0.95416]; ruin prob=0 CI=[0, 0]; median ROI=0.163975 CI=[-0.495632, 1.08517]
- cap audit: all_respected=True max_total=0.25 max_ticket=0.05 max_leg=0.12 max_game=0.18 max_sport=0.24 max_cluster=0.25 opt_fail_dates=0 zero_stake_dates=0
- vs ind_kelly: dlog/date=-0.0284398 CI=[-0.125058, 0.0762417] p=0.601699; dTotalLog=-0.568796 CI=[-2.62307, 1.54858]; maxDDred=0.152762 CI=[-0.142874, 0.28167]; ruinred=0 CI=[0, 0]; dROI=-0.174933 CI=[-0.567777, 0.301667]
- vs equal_weight: dlog/date=-0.0421764 CI=[-0.107234, 0.0325973] p=0.268866; dTotalLog=-0.843527 CI=[-2.21726, 0.621468]; maxDDred=-0.222592 CI=[-0.493493, -0.0775]; ruinred=0 CI=[0, 0]; dROI=-0.366846 CI=[-0.605406, -0.0403864]
- vs flat_1pct: dlog/date=-0.0147069 CI=[-0.0945481, 0.074467] p=0.732634; dTotalLog=-0.294138 CI=[-1.93661, 1.44842]; maxDDred=-0.284048 CI=[-0.502217, -0.111707]; ruinred=0 CI=[0, 0]; dROI=-0.21404 CI=[-0.451254, 0.0739664]
- vs flat_fixed: dlog/date=-0.0180937 CI=[-0.0996039, 0.17326] p=0.816592; dTotalLog=-0.361874 CI=[-1.99208, 3.46519]; maxDDred=-0.262836 CI=[-0.660072, 0.03528]; ruinred=0 CI=[0, 0]; dROI=-0.32695 CI=[-0.868069, 0.135143]
- ticket ROI (price-cost, gid-boot) simultaneous_kelly: n=298 games=93 point=0.542249 CI=[-0.214992, 1.47702] p2=0.202899
- ticket ROI (price-cost, gid-boot) ind_kelly: n=298 games=93 point=0.546048 CI=[-0.107927, 1.36509] p2=0.143928
- ticket ROI (price-cost, gid-boot) equal_weight: n=298 games=93 point=0.598041 CI=[-0.0825726, 1.38396] p2=0.09995
- ticket ROI (price-cost, gid-boot) flat_1pct: n=298 games=93 point=0.507324 CI=[-0.190723, 1.45562] p2=0.229885

## F3 RFQ small-leg haircut stress (diagnostic only)
- Cost multiplier = prior small-leg median cut 1.08191; no prior-season fill model; selected-fill biased; no prior-season RFQ combo quotes available.
- simultaneous Kelly (caps): terminal=$1230.9 total_log=0.20775 mean_log/date=0.0103875 maxDD=0.685295 ruin=0 ROI=0.0644324 turnover=3.58368 tickets=298
- independent 0.25x Kelly: terminal=$1664.2 total_log=0.509347 mean_log/date=0.0254673 maxDD=0.844769 ruin=0 ROI=0.148145 turnover=4.48347 tickets=298
- equal-weight 20%/slate: terminal=$2861.04 total_log=1.05118 mean_log/date=0.0525592 maxDD=0.47311 ruin=0 ROI=0.397324 turnover=4.68393 tickets=298
- flat 1% bankroll/ticket: terminal=$1819.37 total_log=0.598488 mean_log/date=0.0299244 maxDD=0.39711 ruin=0 ROI=0.268949 turnover=3.04655 tickets=298
- flat $10/ticket ($1000 start): terminal=$2171.75 total_log=0.775532 mean_log/date=0.0387766 maxDD=0.433356 ruin=0 ROI=0.393204 turnover=2.98 tickets=298
- RFQ-stress ticket ROI simultaneous_kelly: n=298 games=93 point=0.417825 CI=[-0.28025, 1.28046] p2=0.307846
- RFQ-stress ticket ROI ind_kelly: n=298 games=93 point=0.432004 CI=[-0.173981, 1.18534] p2=0.226887
- RFQ-stress vs ind_kelly: maxDDred=0.159474 CI=[-0.111347, 0.278105]; dROI=-0.0837126 CI=[-0.451926, 0.344417]
- RFQ-stress vs equal_weight: maxDDred=-0.212186 CI=[-0.466887, -0.0777673]; dROI=-0.332891 CI=[-0.557993, -0.0422888]
- RFQ-stress vs flat_1pct: maxDDred=-0.288186 CI=[-0.489939, -0.108576]; dROI=-0.204517 CI=[-0.418855, 0.0422378]
- RFQ-stress vs flat_fixed: maxDDred=-0.251939 CI=[-0.643495, 0.0541334]; dROI=-0.328772 CI=[-0.772904, 0.103686]

## Multiplicity (BH q / Holm p)
- Historical F1+F2 family n=40; F3 diagnostic family n=20.
- F1 ind_kelly d_log_growth_per_date: value=0.000798675 CI=[-0.0314877, 0.0342807] p=0.936532 BHq=1 Holmp=1
- F1 ind_kelly maxdd_reduction: value=0.000113523 CI=[-0.0324381, 0.021264] p=0.847576 BHq=1 Holmp=1
- F1 ind_kelly roi_diff: value=0.299497 CI=[0.0312836, 0.526369] p=0.0369815 BHq=0.228457 Holmp=1
- F1 equal_weight d_log_growth_per_date: value=0.000870487 CI=[-0.0152159, 0.0162937] p=0.911544 BHq=1 Holmp=1
- F1 equal_weight maxdd_reduction: value=0.000123029 CI=[-0.00819436, 0.0147999] p=0.9995 BHq=1 Holmp=1
- F1 equal_weight roi_diff: value=0.0192756 CI=[-0.105776, 0.163563] p=0.773613 BHq=1 Holmp=1
- F1 flat_1pct d_log_growth_per_date: value=-0.0323728 CI=[-0.0546829, -0.00825549] p=0.009995 BHq=0.133267 Holmp=0.37981
- F1 flat_1pct maxdd_reduction: value=-0.176322 CI=[-0.365124, -0.0151516] p=0.0009995 BHq=0.03998 Holmp=0.03998
- F1 flat_1pct roi_diff: value=-0.135117 CI=[-0.320832, 0.102425] p=0.235882 BHq=0.786274 Holmp=1
- F1 flat_fixed d_log_growth_per_date: value=0.17015 CI=[-0.0366744, 0.1868] p=0.604698 BHq=1 Holmp=1
- F1 flat_fixed maxdd_reduction: value=0.000935386 CI=[-0.541718, 0.00399483] p=0.608696 BHq=1 Holmp=1
- F1 flat_fixed roi_diff: value=-0.145102 CI=[-0.372661, 0.325015] p=0.504748 BHq=1 Holmp=1
- F2 ind_kelly d_log_growth_per_date: value=0.00228535 CI=[-0.0187896, 0.022324] p=0.85957 BHq=1 Holmp=1
- F2 ind_kelly maxdd_reduction: value=0.000302601 CI=[-0.0121211, 0.0111285] p=0.86057 BHq=1 Holmp=1
- F2 ind_kelly roi_diff: value=0.054857 CI=[-0.215411, 0.271212] p=0.65967 BHq=1 Holmp=1
- F2 equal_weight d_log_growth_per_date: value=-0.000111175 CI=[-0.0214334, 0.0203838] p=0.975512 BHq=1 Holmp=1
- F2 equal_weight maxdd_reduction: value=-1.79741e-05 CI=[-0.0166115, 0.0111591] p=0.92054 BHq=1 Holmp=1
- F2 equal_weight roi_diff: value=-0.0372505 CI=[-0.250636, 0.23061] p=0.76062 BHq=1 Holmp=1
- F2 flat_1pct d_log_growth_per_date: value=-0.0191481 CI=[-0.0369112, -0.00100529] p=0.0349825 BHq=0.228457 Holmp=1
- F2 flat_1pct maxdd_reduction: value=-0.0237 CI=[-0.139179, -0.000186855] p=0.03998 BHq=0.228457 Holmp=1
- F2 flat_1pct roi_diff: value=-0.23841 CI=[-0.509535, 0.169195] p=0.196902 BHq=0.716006 Holmp=1
- F2 flat_fixed d_log_growth_per_date: value=0.16023 CI=[-0.0257172, 0.177773] p=0.106947 BHq=0.427786 Holmp=1
- F2 flat_fixed maxdd_reduction: value=0.000931007 CI=[-0.136469, 0.0141781] p=0.102949 BHq=0.427786 Holmp=1
- F2 flat_fixed roi_diff: value=-0.0736191 CI=[-0.665021, 0.280199] p=0.276862 BHq=0.851882 Holmp=1
- F3 ind_kelly d_log_growth_per_date: value=-0.0284398 CI=[-0.125058, 0.0762417] p=0.601699 BHq=1 Holmp=1
- F3 ind_kelly maxdd_reduction: value=0.152762 CI=[-0.142874, 0.28167] p=0.366817 BHq=0.815148 Holmp=1
- F3 ind_kelly roi_diff: value=-0.174933 CI=[-0.567777, 0.301667] p=0.464768 BHq=0.929535 Holmp=1
- F3 equal_weight d_log_growth_per_date: value=-0.0421764 CI=[-0.107234, 0.0325973] p=0.268866 BHq=0.672164 Holmp=1
- F3 equal_weight maxdd_reduction: value=-0.222592 CI=[-0.493493, -0.0775] p=0.007996 BHq=0.07996 Holmp=0.151924
- F3 equal_weight roi_diff: value=-0.366846 CI=[-0.605406, -0.0403864] p=0.0269865 BHq=0.17991 Holmp=0.485757
- F3 flat_1pct d_log_growth_per_date: value=-0.0147069 CI=[-0.0945481, 0.074467] p=0.732634 BHq=1 Holmp=1
- F3 flat_1pct maxdd_reduction: value=-0.284048 CI=[-0.502217, -0.111707] p=0.001999 BHq=0.03998 Holmp=0.03998
- F3 flat_1pct roi_diff: value=-0.21404 CI=[-0.451254, 0.0739664] p=0.130935 BHq=0.523738 Holmp=1
- F3 flat_fixed d_log_growth_per_date: value=-0.0180937 CI=[-0.0996039, 0.17326] p=0.816592 BHq=1 Holmp=1
- F3 flat_fixed maxdd_reduction: value=-0.262836 CI=[-0.660072, 0.03528] p=0.087956 BHq=0.43978 Holmp=1
- F3 flat_fixed roi_diff: value=-0.32695 CI=[-0.868069, 0.135143] p=0.18091 BHq=0.603032 Holmp=1

## Maker adverse selection (shadow_sim.parquet via maker_fill_simulator.py)
- bid: n_fill=1260 E[y|fill]=0.526984 E[y|unfill]=0.502578 adverse_pp=2.44065
- bid+1c: n_fill=6686 E[y|fill]=0.502393 E[y|unfill]=0.512262 adverse_pp=-0.986852
- No maker-priced ROI/EDGE claim; maker adverse selection is reported for the required audit only.

## Guardrails and method
- real_vig_only_historical: translated_main_fair never used; historical NBA consensus_main, NCAAB book_game_contract only
- no_test_leakage: covariance, selection, ticket sizes and optimizer use training-season outcomes/covariance and causal model probabilities only; test outcomes used solely for realized bankroll evaluation
- nov28_29_excluded: RFQ prior cut filter and F3 date range exclude 2026-11-28/29 blackout (F3 starts 2026-12-03)
- et_slate_dates: F3 ET slate_date computed from game_start_utc -> America/New_York; historical date kept as supplied ET slate
- no_sqlite_opened: script reads parquet/csv/jsonl only; never opens odds_hist.db or any SQLite file
- no_raw_prediction_dumps: only JSON/MD artifacts and 5-line MASTER_FINDINGS append; no raw MC/ticket dumps retained
- maker_sim: maker_fill_simulator.py on fbq404_work/shadow_sim.parquet; no maker-priced ROI/EDGE claim
- no_live_actions: no bets, RFQs, trading APIs, live endpoints, secrets, recorder/process changes
- method: Octonion multikelly/simultaneous_cp.py (MIT) was reviewed for the expected-log-wealth objective; cvxpy is unavailable so the constrained concave program is solved with SciPy SLSQP analytic gradients. corr_legs.parquet and dabble_hedge_legs.csv were audited as auxiliary F3/current-season data but not used for historical training or fits. No prior-season RFQ combo fills exist; only F3 RFQ small-leg haircut stress is reported and no prior-season censoring model is fit.

## Artifacts
- `gh020_overlapping_ticket_simultaneous_kelly.py`
- `gh020_overlapping_ticket_simultaneous_kelly.json`
- `gh020_overlapping_ticket_simultaneous_kelly.md`
