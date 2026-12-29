# FBQ-768: Current-role ZIP, ZINB and NB2 count models

**Generated:** 2026-12-27T00:52:37Z | **Verdict:** **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

Research only. Read-only inputs; zero SQLite writes; zero bets/APIs/live wiring; no maker-ROI claim.

## 1. Objective & Hypothesis
- **FBQ-725 diagnosis H1:** Hierarchical current-season NB2 dispersion state (causal prior same-season games + shrinkage to prior-season player dispersion + stat prior) improves count log-loss over static historical dispersion, primarily on F3 Dec-2026.
- **FBQ-725 diagnosis H2:** ZIP/ZINB zero probability depending on prior bench-stint patterns predicts low-count assists/3PM better than a constant zero component; blocks checked on a no-price pseudo-line mechanism panel (blocks have no local prop lines).
- **FBQ-727 diagnosis H1:** Empirical-Bayes shrinkage of market residuals (probability residual y - p_market, shrunk by prior-game reliability and sample size) yields incremental information beyond raw market residuals.
- **FBQ-727 diagnosis H2:** Shrinkage strength based on role changes (minutes/starter/PBP substitution hook changes from prior games) adapts faster than split-half reliability alone.
- Strongest counterargument tested: all role/dispersion/zero/residual information is already reflected in the market, and any gain is overfitting. Evidence: market-anchored count models, real-vig/Kalshi baselines, parent ablation comparisons, clustered CIs, BH/Holm, and permuted-feature placebo negative controls.

## 2. Data & Guardrails
- Historical panel: `fs_nba_base.parquet` real-vig consensus_main (`nv_over`==consensus fair max diff <3e-8; `po`==consensus ask); eligible rows=72946 seasons={'2023-24': 24521, '2024-25': 24979, '2025-26': 23446} stats={'pts': 19133, 'reb': 18935, 'ast': 17850, 'tpm': 17028}; translated_main_fair rows used=0 (present 631421); Nov28-29 excluded=797; DNP excluded=0; spread>0.05 excluded=200.
- Box / PBP causal features: box played rows=89048 games=4146 seasons={'2023-24': 26309, '2024-25': 26231, '2025-26': 26565, '2026-27': 9943}; box feature merge hist=1.000; PBP parsed games=1573 subs=90956 player-games=33923; PBP by season={'2023-24': 0, '2024-25': 0, '2025-26': 1231, '2026-27': 342}.
- F3 Dec-2026 panel: `f3_audit.parquet` NBA props rows=23122 tickers=11566 ET dates=15 games=89 sides={'yes': 11566, 'no': 11556}; meta match=1.000; pid match=1.000; box feature match=1.000; DNP excluded=0; Nov28-29 excluded=0; scalar excluded=387.
- F3 global coverage: quote_time_log files=536 pregame rows=3101490 unique legs=68872 ET dates=25; results.jsonl Dec-2026 rows=31540 over 24 dates; coverage gate=True.
- Market microstructure: `data/odds_hist.db` opened read-only URI (`?mode=ro`); prop_lines NBA groups=78934; hist coverage=1.000; unavailable on Dec-2026 F3 (odds_hist ends 2026-04).
- Guardrails: ET slate dates (box date_et / F3 game_date_pt); exact ceil taker fee `ceil(7*p*(1-p))/100`; taker-only; zero translated_main_fair usage; no maker claim; no SQLite writes; no live/model/API/secrets/bets.

## 3. Method
- **Causal role/dispersion state:** for each player-stat and row, strictly prior same-season box games give current-season NB2 moment dispersion `r_hat_cs` and zero rate; hierarchical log dispersion `f_logr_cs = (n_cs*log r_hat_cs + 5*log r_prior_player)/(n_cs+5)` where `r_prior_player` is prior-season pooled player dispersion or stat-level prior. No same-game or future information; lagged box/PBP.
- **Bench-stint zero features:** prior-5 bench rate, prior same-season zero rate, prior-5 zero rate, minutes drop vs prior-season mean, consecutive bench games, last-game starter flag.
- **Market residual EB features:** probability residual `y - p_market`; causal prior-all mean residual, prior within-season residual and prior-season residual; EB-shrunk with `w = r_xx * n/(n+10)` (split-half reliability from prior seasons); role-change variant blends current-season and historical residual with role-change weights and effective shrinkage `k_eff = 10*exp(-0.7*role_change)`.
- **Count models:** market-anchored NB2/ZINB/ZIP fitted by Torch autograd L-BFGS-B; log-mean anchor inverts fair/mid probability through the NB2 CDF; static historical dispersion baseline has fitted constant dispersion initialized at train `r_ref`; H1 adds dispersion linear predictor on `f_logr_cs`; H2 adds zero-logit bench features vs constant zero; ZIP replaces NB2 conditional with Poisson. Ridge penalties zero=20, mean=100, dispersion=20.
- **Splits:** strict chronological F1 (train 2023-24 -> test 2024-25), F2 (train 2023-24+2024-25 -> test 2025-26), F3 frozen prior-season fit (2023-26) -> Dec-2026 / 2026-27. B=2000 gid/date clustered bootstrap; BH and Holm corrections per formal family.
- **t2735u feature discovery:** 7 new candidate variables across rotation (box bench/minutes and PBP hook/close-share), shot diet (3PA share), hidden box-score luck (FG% deviation), schedule/fatigue load, and market microstructure (odds_hist book line dispersion); strict WF OOS, PBP candidates on within-2025-26 WF and F3 because PBP starts 2025-26.
- **Blocks:** no local block prop lines; box-only causal pseudo-line mechanism test (no price, no ROI/EDGE claim).

## 4. Fold Sizes and Fits
| fold | stat | train seasons | n train | n test | test dates | test games | r_ref | anchor mu train | anchor mu test |
|---|---|---|---|---|---|---|---|---|---|
| F1 | pts | 2023-24 | 6348 | 6499 | 161 | 435 | 9.5865 | 13.938 | 13.417 |
| F1 | reb | 2023-24 | 6392 | 6403 | 160 | 433 | 22.5525 | 5.058 | 5.043 |
| F1 | ast | 2023-24 | 6066 | 6214 | 160 | 433 | 23.4249 | 3.238 | 3.137 |
| F1 | tpm | 2023-24 | 5715 | 5863 | 160 | 434 | 20.9863 | 1.701 | 1.731 |
| F2 | pts | 2023-24,2024-25 | 12847 | 6286 | 159 | 428 | 9.2083 | 13.695 | 13.622 |
| F2 | reb | 2023-24,2024-25 | 12795 | 6140 | 159 | 428 | 22.1137 | 5.052 | 4.993 |
| F2 | ast | 2023-24,2024-25 | 12280 | 5570 | 159 | 428 | 24.5378 | 3.185 | 3.310 |
| F2 | tpm | 2023-24,2024-25 | 11578 | 5450 | 159 | 428 | 20.9524 | 1.716 | 1.732 |
| F3 | pts | 2023-24,2024-25,2025-26 | 19133 | 6047 | 15 | 89 | 9.1950 | 13.672 | 14.539 |
| F3 | reb | 2023-24,2024-25,2025-26 | 18935 | 6521 | 15 | 89 | 21.0451 | 5.037 | 5.252 |
| F3 | ast | 2023-24,2024-25,2025-26 | 17850 | 4484 | 15 | 89 | 24.7145 | 3.224 | 3.945 |
| F3 | tpm | 2023-24,2024-25,2025-26 | 17028 | 6070 | 15 | 89 | 19.3566 | 1.723 | 1.877 |

- Fit diagnostics: hyp fits=120 non-success=5; cand fits=64 non-success=0; mean fit=0.49s max=14.27s.

## 5. Primary OOS Results (B=2000 clustered bootstrap; negative delta = beats baseline)
| fold | model | stat | metric | baseline | n | model | base | delta | CI_gid | CI_date | q_BH | q_Holm | beat |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | NB2_ROLE_R | pts | brier | market_fair | 6499 | 0.25079 | 0.24906 | +0.00173 | [+0.00067,+0.00279] | [+0.00067,+0.00284] | 1.0000 | 0.4898 | False |
| F1 | NB2_ROLE_R | pts | logloss | market_fair | 6499 | 0.69475 | 0.69126 | +0.00349 | [+0.00137,+0.00561] | [+0.00135,+0.00570] | 1.0000 | 0.4898 | False |
| F1 | NB2_ROLE_R | pts | brier | parent_NB2_STATIC | 6499 | 0.25079 | 0.25062 | +0.00016 | [-0.00045,+0.00076] | [-0.00041,+0.00077] | 1.0000 | 0.4898 | False |
| F1 | NB2_ROLE_R | pts | logloss | parent_NB2_STATIC | 6499 | 0.69475 | 0.69443 | +0.00033 | [-0.00089,+0.00149] | [-0.00088,+0.00150] | 1.0000 | 0.4898 | False |
| F1 | NB2_ROLE_R | reb | brier | market_fair | 6403 | 0.24635 | 0.24629 | +0.00006 | [-0.00049,+0.00058] | [-0.00044,+0.00057] | 1.0000 | 0.4898 | False |
| F1 | NB2_ROLE_R | reb | logloss | market_fair | 6403 | 0.68579 | 0.68568 | +0.00011 | [-0.00105,+0.00123] | [-0.00094,+0.00119] | 1.0000 | 0.4898 | False |
| F1 | NB2_ROLE_R | reb | brier | parent_NB2_STATIC | 6403 | 0.24635 | 0.24648 | -0.00013 | [-0.00032,+0.00007] | [-0.00031,+0.00007] | 0.5069 | 0.4898 | False |
| F1 | NB2_ROLE_R | reb | logloss | parent_NB2_STATIC | 6403 | 0.68579 | 0.68605 | -0.00026 | [-0.00066,+0.00013] | [-0.00066,+0.00017] | 0.4775 | 0.4898 | False |
| F1 | NB2_ROLE_R | ast | brier | market_fair | 6214 | 0.24463 | 0.24485 | -0.00022 | [-0.00077,+0.00034] | [-0.00082,+0.00034] | 0.7930 | 0.4898 | False |
| F1 | NB2_ROLE_R | ast | logloss | market_fair | 6214 | 0.68229 | 0.68275 | -0.00046 | [-0.00157,+0.00068] | [-0.00164,+0.00068] | 0.8516 | 0.4898 | False |
| F1 | NB2_ROLE_R | ast | brier | parent_NB2_STATIC | 6214 | 0.24463 | 0.24476 | -0.00013 | [-0.00027,+0.00001] | [-0.00026,-0.00000] | 0.2422 | 0.4898 | False |
| F1 | NB2_ROLE_R | ast | logloss | parent_NB2_STATIC | 6214 | 0.68229 | 0.68256 | -0.00026 | [-0.00053,+0.00001] | [-0.00053,+0.00001] | 0.1866 | 0.4898 | False |
| F1 | NB2_ROLE_R | tpm | brier | market_fair | 5863 | 0.23898 | 0.23820 | +0.00077 | [+0.00004,+0.00144] | [+0.00012,+0.00146] | 1.0000 | 0.4898 | False |
| F1 | NB2_ROLE_R | tpm | logloss | market_fair | 5863 | 0.67033 | 0.66871 | +0.00162 | [+0.00016,+0.00297] | [+0.00028,+0.00297] | 1.0000 | 0.4898 | False |
| F1 | NB2_ROLE_R | tpm | brier | parent_NB2_STATIC | 5863 | 0.23898 | 0.23918 | -0.00020 | [-0.00040,-0.00001] | [-0.00039,-0.00002] | 0.1440 | 0.4898 | False |
| F1 | NB2_ROLE_R | tpm | logloss | parent_NB2_STATIC | 5863 | 0.67033 | 0.67077 | -0.00044 | [-0.00082,-0.00004] | [-0.00085,-0.00003] | 0.1278 | 0.4898 | False |
| F2 | NB2_ROLE_R | pts | brier | market_fair | 6286 | 0.25004 | 0.24953 | +0.00051 | [-0.00018,+0.00120] | [-0.00016,+0.00123] | 1.0000 | 0.4898 | False |
| F2 | NB2_ROLE_R | pts | logloss | market_fair | 6286 | 0.69324 | 0.69221 | +0.00103 | [-0.00034,+0.00244] | [-0.00038,+0.00240] | 1.0000 | 0.4898 | False |
| F2 | NB2_ROLE_R | pts | brier | parent_NB2_STATIC | 6286 | 0.25004 | 0.25013 | -0.00009 | [-0.00057,+0.00040] | [-0.00058,+0.00042] | 1.0000 | 0.4898 | False |
| F2 | NB2_ROLE_R | pts | logloss | parent_NB2_STATIC | 6286 | 0.69324 | 0.69343 | -0.00019 | [-0.00117,+0.00079] | [-0.00119,+0.00086] | 1.0000 | 0.4898 | False |
| F2 | NB2_ROLE_R | reb | brier | market_fair | 6140 | 0.24627 | 0.24655 | -0.00029 | [-0.00083,+0.00021] | [-0.00080,+0.00024] | 0.6215 | 0.4898 | False |
| F2 | NB2_ROLE_R | reb | logloss | market_fair | 6140 | 0.68562 | 0.68622 | -0.00059 | [-0.00162,+0.00046] | [-0.00165,+0.00050] | 0.6073 | 0.4898 | False |
| F2 | NB2_ROLE_R | reb | brier | parent_NB2_STATIC | 6140 | 0.24627 | 0.24641 | -0.00014 | [-0.00029,+0.00000] | [-0.00029,+0.00000] | 0.1751 | 0.4898 | False |
| F2 | NB2_ROLE_R | reb | logloss | parent_NB2_STATIC | 6140 | 0.68562 | 0.68591 | -0.00028 | [-0.00056,+0.00000] | [-0.00056,+0.00000] | 0.1645 | 0.4898 | False |
| F2 | NB2_ROLE_R | ast | brier | market_fair | 5570 | 0.24420 | 0.24453 | -0.00032 | [-0.00092,+0.00030] | [-0.00096,+0.00030] | 0.6601 | 0.4898 | False |
| F2 | NB2_ROLE_R | ast | logloss | market_fair | 5570 | 0.68149 | 0.68215 | -0.00065 | [-0.00181,+0.00058] | [-0.00187,+0.00059] | 0.6471 | 0.4898 | False |
| F2 | NB2_ROLE_R | ast | brier | parent_NB2_STATIC | 5570 | 0.24420 | 0.24418 | +0.00003 | [-0.00007,+0.00012] | [-0.00008,+0.00013] | 1.0000 | 0.4898 | False |
| F2 | NB2_ROLE_R | ast | logloss | parent_NB2_STATIC | 5570 | 0.68149 | 0.68144 | +0.00006 | [-0.00014,+0.00025] | [-0.00017,+0.00027] | 1.0000 | 0.4898 | False |
| F2 | NB2_ROLE_R | tpm | brier | market_fair | 5450 | 0.24012 | 0.24040 | -0.00028 | [-0.00081,+0.00024] | [-0.00082,+0.00025] | 0.6392 | 0.4898 | False |
| F2 | NB2_ROLE_R | tpm | logloss | market_fair | 5450 | 0.67301 | 0.67360 | -0.00060 | [-0.00165,+0.00053] | [-0.00177,+0.00052] | 0.6295 | 0.4898 | False |
| F2 | NB2_ROLE_R | tpm | brier | parent_NB2_STATIC | 5450 | 0.24012 | 0.24029 | -0.00017 | [-0.00027,-0.00007] | [-0.00028,-0.00007] | 0.0086 | 0.4898 | True |
| F2 | NB2_ROLE_R | tpm | logloss | parent_NB2_STATIC | 5450 | 0.67301 | 0.67337 | -0.00036 | [-0.00057,-0.00015] | [-0.00057,-0.00015] | 0.0047 | 0.5407 | True |
| F3 | NB2_ROLE_R | pts | brier | mid | 6047 | 0.14446 | 0.14254 | +0.00192 | [+0.00066,+0.00324] | [+0.00095,+0.00299] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R | pts | logloss | mid | 6047 | 0.45896 | 0.45082 | +0.00814 | [+0.00329,+0.01292] | [+0.00459,+0.01278] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R | pts | brier | ask | 6047 | 0.14446 | 0.14265 | +0.00181 | [+0.00060,+0.00306] | [+0.00091,+0.00290] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R | pts | logloss | ask | 6047 | 0.45896 | 0.45125 | +0.00772 | [+0.00269,+0.01262] | [+0.00409,+0.01204] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R | pts | brier | parent_NB2_STATIC | 6047 | 0.14446 | 0.14346 | +0.00100 | [-0.00014,+0.00215] | [+0.00002,+0.00224] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R | pts | logloss | parent_NB2_STATIC | 6047 | 0.45896 | 0.45380 | +0.00516 | [+0.00116,+0.00928] | [+0.00162,+0.00915] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R | reb | brier | mid | 6521 | 0.13210 | 0.13164 | +0.00046 | [-0.00044,+0.00135] | [-0.00018,+0.00119] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R | reb | logloss | mid | 6521 | 0.42701 | 0.42470 | +0.00232 | [-0.00101,+0.00583] | [-0.00017,+0.00561] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R | reb | brier | ask | 6521 | 0.13210 | 0.13177 | +0.00033 | [-0.00058,+0.00124] | [-0.00030,+0.00114] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R | reb | logloss | ask | 6521 | 0.42701 | 0.42528 | +0.00173 | [-0.00163,+0.00520] | [-0.00084,+0.00495] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R | reb | brier | parent_NB2_STATIC | 6521 | 0.13210 | 0.13206 | +0.00004 | [-0.00017,+0.00024] | [-0.00018,+0.00023] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R | reb | logloss | parent_NB2_STATIC | 6521 | 0.42701 | 0.42687 | +0.00014 | [-0.00084,+0.00114] | [-0.00087,+0.00100] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R | ast | brier | mid | 4484 | 0.12669 | 0.12607 | +0.00061 | [-0.00031,+0.00152] | [-0.00032,+0.00130] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R | ast | logloss | mid | 4484 | 0.41283 | 0.40968 | +0.00315 | [-0.00031,+0.00676] | [-0.00005,+0.00584] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R | ast | brier | ask | 4484 | 0.12669 | 0.12619 | +0.00050 | [-0.00040,+0.00145] | [-0.00044,+0.00121] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R | ast | logloss | ask | 4484 | 0.41283 | 0.41047 | +0.00236 | [-0.00112,+0.00629] | [-0.00089,+0.00521] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R | ast | brier | parent_NB2_STATIC | 4484 | 0.12669 | 0.12667 | +0.00001 | [-0.00013,+0.00016] | [-0.00012,+0.00014] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R | ast | logloss | parent_NB2_STATIC | 4484 | 0.41283 | 0.41269 | +0.00014 | [-0.00066,+0.00098] | [-0.00065,+0.00086] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R | tpm | brier | mid | 6070 | 0.13465 | 0.13369 | +0.00096 | [-0.00003,+0.00205] | [-0.00007,+0.00220] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R | tpm | logloss | mid | 6070 | 0.43109 | 0.42743 | +0.00366 | [-0.00065,+0.00795] | [-0.00091,+0.00921] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R | tpm | brier | ask | 6070 | 0.13465 | 0.13380 | +0.00084 | [-0.00013,+0.00187] | [-0.00019,+0.00211] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R | tpm | logloss | ask | 6070 | 0.43109 | 0.42789 | +0.00320 | [-0.00080,+0.00747] | [-0.00116,+0.00887] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R | tpm | brier | parent_NB2_STATIC | 6070 | 0.13465 | 0.13470 | -0.00006 | [-0.00016,+0.00004] | [-0.00017,+0.00005] | 0.6052 | 0.4898 | False |
| F3 | NB2_ROLE_R | tpm | logloss | parent_NB2_STATIC | 6070 | 0.43109 | 0.43130 | -0.00021 | [-0.00065,+0.00024] | [-0.00075,+0.00021] | 0.7120 | 0.4898 | False |
| F1 | NB2_ROLE_R_FULL | pts | brier | market_fair | 6499 | 0.25063 | 0.24906 | +0.00157 | [+0.00052,+0.00258] | [+0.00063,+0.00252] | 1.0000 | 0.4898 | False |
| F1 | NB2_ROLE_R_FULL | pts | logloss | market_fair | 6499 | 0.69443 | 0.69126 | +0.00317 | [+0.00120,+0.00528] | [+0.00114,+0.00513] | 1.0000 | 0.4898 | False |
| F1 | NB2_ROLE_R_FULL | pts | brier | parent_NB2_STATIC | 6499 | 0.25063 | 0.25062 | +0.00000 | [-0.00062,+0.00064] | [-0.00062,+0.00065] | 1.0000 | 0.4898 | False |
| F1 | NB2_ROLE_R_FULL | pts | logloss | parent_NB2_STATIC | 6499 | 0.69443 | 0.69443 | -0.00000 | [-0.00119,+0.00126] | [-0.00128,+0.00119] | 1.0000 | 0.4898 | False |
| F1 | NB2_ROLE_R_FULL | pts | brier | ablation_NB2_ROLE_R | 6499 | 0.25063 | 0.25079 | -0.00016 | [-0.00049,+0.00015] | [-0.00050,+0.00017] | 0.6532 | 0.4898 | False |
| F1 | NB2_ROLE_R_FULL | pts | logloss | ablation_NB2_ROLE_R | 6499 | 0.69443 | 0.69475 | -0.00033 | [-0.00098,+0.00029] | [-0.00097,+0.00037] | 0.6953 | 0.4898 | False |
| F1 | NB2_ROLE_R_FULL | reb | brier | market_fair | 6403 | 0.24644 | 0.24629 | +0.00015 | [-0.00036,+0.00068] | [-0.00037,+0.00066] | 1.0000 | 0.4898 | False |
| F1 | NB2_ROLE_R_FULL | reb | logloss | market_fair | 6403 | 0.68598 | 0.68568 | +0.00029 | [-0.00070,+0.00128] | [-0.00072,+0.00135] | 1.0000 | 0.4898 | False |
| F1 | NB2_ROLE_R_FULL | reb | brier | parent_NB2_STATIC | 6403 | 0.24644 | 0.24648 | -0.00004 | [-0.00028,+0.00020] | [-0.00027,+0.00020] | 1.0000 | 0.4898 | False |
| F1 | NB2_ROLE_R_FULL | reb | logloss | parent_NB2_STATIC | 6403 | 0.68598 | 0.68605 | -0.00007 | [-0.00056,+0.00043] | [-0.00055,+0.00039] | 1.0000 | 0.4898 | False |
| F1 | NB2_ROLE_R_FULL | reb | brier | ablation_NB2_ROLE_R | 6403 | 0.24644 | 0.24635 | +0.00009 | [-0.00009,+0.00026] | [-0.00008,+0.00028] | 1.0000 | 0.4898 | False |
| F1 | NB2_ROLE_R_FULL | reb | logloss | ablation_NB2_ROLE_R | 6403 | 0.68598 | 0.68579 | +0.00019 | [-0.00019,+0.00056] | [-0.00020,+0.00056] | 1.0000 | 0.4898 | False |
| F1 | NB2_ROLE_R_FULL | ast | brier | market_fair | 6214 | 0.24469 | 0.24485 | -0.00016 | [-0.00072,+0.00041] | [-0.00073,+0.00044] | 1.0000 | 0.4898 | False |
| F1 | NB2_ROLE_R_FULL | ast | logloss | market_fair | 6214 | 0.68242 | 0.68275 | -0.00033 | [-0.00148,+0.00078] | [-0.00150,+0.00085] | 0.9407 | 0.4898 | False |
| F1 | NB2_ROLE_R_FULL | ast | brier | parent_NB2_STATIC | 6214 | 0.24469 | 0.24476 | -0.00007 | [-0.00025,+0.00012] | [-0.00023,+0.00009] | 0.8516 | 0.4898 | False |
| F1 | NB2_ROLE_R_FULL | ast | logloss | parent_NB2_STATIC | 6214 | 0.68242 | 0.68256 | -0.00013 | [-0.00052,+0.00024] | [-0.00045,+0.00021] | 0.8470 | 0.4898 | False |
| F1 | NB2_ROLE_R_FULL | ast | brier | ablation_NB2_ROLE_R | 6214 | 0.24469 | 0.24463 | +0.00007 | [-0.00007,+0.00021] | [-0.00007,+0.00020] | 1.0000 | 0.4898 | False |
| F1 | NB2_ROLE_R_FULL | ast | logloss | ablation_NB2_ROLE_R | 6214 | 0.68242 | 0.68229 | +0.00013 | [-0.00017,+0.00043] | [-0.00014,+0.00039] | 1.0000 | 0.4898 | False |
| F1 | NB2_ROLE_R_FULL | tpm | brier | market_fair | 5863 | 0.23895 | 0.23820 | +0.00074 | [+0.00005,+0.00143] | [+0.00003,+0.00146] | 1.0000 | 0.4898 | False |
| F1 | NB2_ROLE_R_FULL | tpm | logloss | market_fair | 5863 | 0.67027 | 0.66871 | +0.00156 | [+0.00011,+0.00310] | [+0.00007,+0.00312] | 1.0000 | 0.4898 | False |
| F1 | NB2_ROLE_R_FULL | tpm | brier | parent_NB2_STATIC | 5863 | 0.23895 | 0.23918 | -0.00023 | [-0.00054,+0.00007] | [-0.00054,+0.00007] | 0.4164 | 0.4898 | False |
| F1 | NB2_ROLE_R_FULL | tpm | logloss | parent_NB2_STATIC | 5863 | 0.67027 | 0.67077 | -0.00050 | [-0.00119,+0.00017] | [-0.00118,+0.00017] | 0.3406 | 0.4898 | False |
| F1 | NB2_ROLE_R_FULL | tpm | brier | ablation_NB2_ROLE_R | 5863 | 0.23895 | 0.23898 | -0.00003 | [-0.00021,+0.00016] | [-0.00021,+0.00015] | 1.0000 | 0.4898 | False |
| F1 | NB2_ROLE_R_FULL | tpm | logloss | ablation_NB2_ROLE_R | 5863 | 0.67027 | 0.67033 | -0.00006 | [-0.00046,+0.00035] | [-0.00043,+0.00031] | 1.0000 | 0.4898 | False |
| F2 | NB2_ROLE_R_FULL | pts | brier | market_fair | 6286 | 0.24994 | 0.24953 | +0.00041 | [-0.00027,+0.00114] | [-0.00031,+0.00109] | 1.0000 | 0.4898 | False |
| F2 | NB2_ROLE_R_FULL | pts | logloss | market_fair | 6286 | 0.69304 | 0.69221 | +0.00083 | [-0.00056,+0.00227] | [-0.00061,+0.00217] | 1.0000 | 0.4898 | False |
| F2 | NB2_ROLE_R_FULL | pts | brier | parent_NB2_STATIC | 6286 | 0.24994 | 0.25013 | -0.00019 | [-0.00075,+0.00037] | [-0.00071,+0.00034] | 0.8782 | 0.4898 | False |
| F2 | NB2_ROLE_R_FULL | pts | logloss | parent_NB2_STATIC | 6286 | 0.69304 | 0.69343 | -0.00039 | [-0.00150,+0.00071] | [-0.00144,+0.00068] | 0.8470 | 0.4898 | False |
| F2 | NB2_ROLE_R_FULL | pts | brier | ablation_NB2_ROLE_R | 6286 | 0.24994 | 0.25004 | -0.00010 | [-0.00032,+0.00012] | [-0.00031,+0.00011] | 0.7514 | 0.4898 | False |
| F2 | NB2_ROLE_R_FULL | pts | logloss | ablation_NB2_ROLE_R | 6286 | 0.69304 | 0.69324 | -0.00020 | [-0.00062,+0.00023] | [-0.00062,+0.00023] | 0.7336 | 0.4898 | False |
| F2 | NB2_ROLE_R_FULL | reb | brier | market_fair | 6140 | 0.24628 | 0.24655 | -0.00028 | [-0.00078,+0.00027] | [-0.00081,+0.00026] | 0.6549 | 0.4898 | False |
| F2 | NB2_ROLE_R_FULL | reb | logloss | market_fair | 6140 | 0.68564 | 0.68622 | -0.00057 | [-0.00170,+0.00049] | [-0.00161,+0.00051] | 0.6215 | 0.4898 | False |
| F2 | NB2_ROLE_R_FULL | reb | brier | parent_NB2_STATIC | 6140 | 0.24628 | 0.24641 | -0.00013 | [-0.00029,+0.00002] | [-0.00029,+0.00003] | 0.2603 | 0.4898 | False |
| F2 | NB2_ROLE_R_FULL | reb | logloss | parent_NB2_STATIC | 6140 | 0.68564 | 0.68591 | -0.00026 | [-0.00056,+0.00003] | [-0.00059,+0.00007] | 0.2422 | 0.4898 | False |
| F2 | NB2_ROLE_R_FULL | reb | brier | ablation_NB2_ROLE_R | 6140 | 0.24628 | 0.24627 | +0.00001 | [-0.00009,+0.00010] | [-0.00008,+0.00009] | 1.0000 | 0.4898 | False |
| F2 | NB2_ROLE_R_FULL | reb | logloss | ablation_NB2_ROLE_R | 6140 | 0.68564 | 0.68562 | +0.00002 | [-0.00017,+0.00020] | [-0.00017,+0.00019] | 1.0000 | 0.4898 | False |
| F2 | NB2_ROLE_R_FULL | ast | brier | market_fair | 5570 | 0.24411 | 0.24453 | -0.00041 | [-0.00107,+0.00022] | [-0.00108,+0.00023] | 0.4986 | 0.4898 | False |
| F2 | NB2_ROLE_R_FULL | ast | logloss | market_fair | 5570 | 0.68131 | 0.68215 | -0.00084 | [-0.00216,+0.00054] | [-0.00216,+0.00051] | 0.5592 | 0.4898 | False |
| F2 | NB2_ROLE_R_FULL | ast | brier | parent_NB2_STATIC | 5570 | 0.24411 | 0.24418 | -0.00006 | [-0.00020,+0.00008] | [-0.00020,+0.00008] | 0.7806 | 0.4898 | False |
| F2 | NB2_ROLE_R_FULL | ast | logloss | parent_NB2_STATIC | 5570 | 0.68131 | 0.68144 | -0.00013 | [-0.00044,+0.00016] | [-0.00042,+0.00016] | 0.7598 | 0.4898 | False |
| F2 | NB2_ROLE_R_FULL | ast | brier | ablation_NB2_ROLE_R | 5570 | 0.24411 | 0.24420 | -0.00009 | [-0.00022,+0.00004] | [-0.00022,+0.00003] | 0.4525 | 0.4898 | False |
| F2 | NB2_ROLE_R_FULL | ast | logloss | ablation_NB2_ROLE_R | 5570 | 0.68131 | 0.68149 | -0.00018 | [-0.00045,+0.00007] | [-0.00044,+0.00005] | 0.4856 | 0.4898 | False |
| F2 | NB2_ROLE_R_FULL | tpm | brier | market_fair | 5450 | 0.24016 | 0.24040 | -0.00025 | [-0.00075,+0.00028] | [-0.00079,+0.00027] | 0.7859 | 0.4898 | False |
| F2 | NB2_ROLE_R_FULL | tpm | logloss | market_fair | 5450 | 0.67308 | 0.67360 | -0.00053 | [-0.00161,+0.00066] | [-0.00167,+0.00063] | 0.7502 | 0.4898 | False |
| F2 | NB2_ROLE_R_FULL | tpm | brier | parent_NB2_STATIC | 5450 | 0.24016 | 0.24029 | -0.00014 | [-0.00027,-0.00001] | [-0.00027,-0.00001] | 0.1227 | 0.4898 | False |
| F2 | NB2_ROLE_R_FULL | tpm | logloss | parent_NB2_STATIC | 5450 | 0.67308 | 0.67337 | -0.00029 | [-0.00055,-0.00001] | [-0.00056,-0.00003] | 0.1384 | 0.4898 | False |
| F2 | NB2_ROLE_R_FULL | tpm | brier | ablation_NB2_ROLE_R | 5450 | 0.24016 | 0.24012 | +0.00003 | [-0.00004,+0.00011] | [-0.00004,+0.00011] | 1.0000 | 0.4898 | False |
| F2 | NB2_ROLE_R_FULL | tpm | logloss | ablation_NB2_ROLE_R | 5450 | 0.67308 | 0.67301 | +0.00007 | [-0.00007,+0.00022] | [-0.00008,+0.00021] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R_FULL | pts | brier | mid | 6047 | 0.14454 | 0.14254 | +0.00200 | [+0.00071,+0.00334] | [+0.00101,+0.00312] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R_FULL | pts | logloss | mid | 6047 | 0.45939 | 0.45082 | +0.00857 | [+0.00366,+0.01357] | [+0.00484,+0.01280] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R_FULL | pts | brier | ask | 6047 | 0.14454 | 0.14265 | +0.00189 | [+0.00055,+0.00321] | [+0.00089,+0.00305] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R_FULL | pts | logloss | ask | 6047 | 0.45939 | 0.45125 | +0.00815 | [+0.00331,+0.01314] | [+0.00447,+0.01251] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R_FULL | pts | brier | parent_NB2_STATIC | 6047 | 0.14454 | 0.14346 | +0.00108 | [-0.00010,+0.00233] | [-0.00007,+0.00251] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R_FULL | pts | logloss | parent_NB2_STATIC | 6047 | 0.45939 | 0.45380 | +0.00560 | [+0.00145,+0.01006] | [+0.00158,+0.01002] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R_FULL | pts | brier | ablation_NB2_ROLE_R | 6047 | 0.14454 | 0.14446 | +0.00008 | [-0.00025,+0.00040] | [-0.00033,+0.00043] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R_FULL | pts | logloss | ablation_NB2_ROLE_R | 6047 | 0.45939 | 0.45896 | +0.00043 | [-0.00064,+0.00156] | [-0.00080,+0.00166] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R_FULL | reb | brier | mid | 6521 | 0.13203 | 0.13164 | +0.00039 | [-0.00048,+0.00124] | [-0.00030,+0.00119] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R_FULL | reb | logloss | mid | 6521 | 0.42677 | 0.42470 | +0.00207 | [-0.00129,+0.00581] | [-0.00062,+0.00536] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R_FULL | reb | brier | ask | 6521 | 0.13203 | 0.13177 | +0.00026 | [-0.00059,+0.00115] | [-0.00040,+0.00115] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R_FULL | reb | logloss | ask | 6521 | 0.42677 | 0.42528 | +0.00149 | [-0.00196,+0.00520] | [-0.00135,+0.00471] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R_FULL | reb | brier | parent_NB2_STATIC | 6521 | 0.13203 | 0.13206 | -0.00003 | [-0.00025,+0.00020] | [-0.00023,+0.00016] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R_FULL | reb | logloss | parent_NB2_STATIC | 6521 | 0.42677 | 0.42687 | -0.00010 | [-0.00121,+0.00096] | [-0.00119,+0.00087] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R_FULL | reb | brier | ablation_NB2_ROLE_R | 6521 | 0.13203 | 0.13210 | -0.00007 | [-0.00023,+0.00010] | [-0.00024,+0.00010] | 0.7930 | 0.4898 | False |
| F3 | NB2_ROLE_R_FULL | reb | logloss | ablation_NB2_ROLE_R | 6521 | 0.42677 | 0.42701 | -0.00024 | [-0.00090,+0.00041] | [-0.00087,+0.00039] | 0.8574 | 0.4898 | False |
| F3 | NB2_ROLE_R_FULL | ast | brier | mid | 4484 | 0.12673 | 0.12607 | +0.00065 | [-0.00022,+0.00159] | [-0.00021,+0.00137] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R_FULL | ast | logloss | mid | 4484 | 0.41307 | 0.40968 | +0.00339 | [-0.00028,+0.00727] | [+0.00021,+0.00619] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R_FULL | ast | brier | ask | 4484 | 0.12673 | 0.12619 | +0.00054 | [-0.00038,+0.00145] | [-0.00035,+0.00127] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R_FULL | ast | logloss | ask | 4484 | 0.41307 | 0.41047 | +0.00260 | [-0.00102,+0.00631] | [-0.00071,+0.00556] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R_FULL | ast | brier | parent_NB2_STATIC | 4484 | 0.12673 | 0.12667 | +0.00005 | [-0.00017,+0.00027] | [-0.00015,+0.00028] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R_FULL | ast | logloss | parent_NB2_STATIC | 4484 | 0.41307 | 0.41269 | +0.00038 | [-0.00065,+0.00143] | [-0.00047,+0.00145] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R_FULL | ast | brier | ablation_NB2_ROLE_R | 4484 | 0.12673 | 0.12669 | +0.00004 | [-0.00015,+0.00022] | [-0.00013,+0.00024] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R_FULL | ast | logloss | ablation_NB2_ROLE_R | 4484 | 0.41307 | 0.41283 | +0.00024 | [-0.00052,+0.00102] | [-0.00050,+0.00113] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R_FULL | tpm | brier | mid | 6070 | 0.13466 | 0.13369 | +0.00098 | [+0.00002,+0.00197] | [-0.00000,+0.00217] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R_FULL | tpm | logloss | mid | 6070 | 0.43111 | 0.42743 | +0.00368 | [-0.00043,+0.00806] | [-0.00092,+0.00909] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R_FULL | tpm | brier | ask | 6070 | 0.13466 | 0.13380 | +0.00086 | [-0.00006,+0.00190] | [-0.00016,+0.00215] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R_FULL | tpm | logloss | ask | 6070 | 0.43111 | 0.42789 | +0.00322 | [-0.00073,+0.00750] | [-0.00125,+0.00849] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R_FULL | tpm | brier | parent_NB2_STATIC | 6070 | 0.13466 | 0.13470 | -0.00004 | [-0.00017,+0.00007] | [-0.00017,+0.00007] | 0.8516 | 0.4898 | False |
| F3 | NB2_ROLE_R_FULL | tpm | logloss | parent_NB2_STATIC | 6070 | 0.43111 | 0.43130 | -0.00019 | [-0.00074,+0.00033] | [-0.00088,+0.00031] | 0.8516 | 0.4898 | False |
| F3 | NB2_ROLE_R_FULL | tpm | brier | ablation_NB2_ROLE_R | 6070 | 0.13466 | 0.13465 | +0.00002 | [-0.00005,+0.00008] | [-0.00005,+0.00008] | 1.0000 | 0.4898 | False |
| F3 | NB2_ROLE_R_FULL | tpm | logloss | ablation_NB2_ROLE_R | 6070 | 0.43111 | 0.43109 | +0.00002 | [-0.00025,+0.00029] | [-0.00033,+0.00032] | 1.0000 | 0.4898 | False |
| F1 | ZINB_CONST | pts | brier | market_fair | 6499 | 0.25243 | 0.24906 | +0.00337 | [+0.00187,+0.00481] | [+0.00200,+0.00479] | 1.0000 | 0.4898 | False |
| F1 | ZINB_CONST | pts | logloss | market_fair | 6499 | 0.69811 | 0.69126 | +0.00685 | [+0.00386,+0.00979] | [+0.00378,+0.00962] | 1.0000 | 0.4898 | False |
| F1 | ZINB_CONST | pts | brier | parent_NB2_STATIC | 6499 | 0.25243 | 0.25062 | +0.00181 | [+0.00114,+0.00245] | [+0.00112,+0.00247] | 1.0000 | 0.4898 | False |
| F1 | ZINB_CONST | pts | logloss | parent_NB2_STATIC | 6499 | 0.69811 | 0.69443 | +0.00369 | [+0.00232,+0.00506] | [+0.00228,+0.00513] | 1.0000 | 0.4898 | False |
| F1 | ZINB_CONST | reb | brier | market_fair | 6403 | 0.24648 | 0.24629 | +0.00019 | [-0.00037,+0.00076] | [-0.00030,+0.00068] | 1.0000 | 0.4898 | False |
| F1 | ZINB_CONST | reb | logloss | market_fair | 6403 | 0.68605 | 0.68568 | +0.00037 | [-0.00075,+0.00152] | [-0.00065,+0.00136] | 1.0000 | 0.4898 | False |
| F1 | ZINB_CONST | reb | brier | parent_NB2_STATIC | 6403 | 0.24648 | 0.24648 | +0.00000 | [-0.00000,+0.00001] | [-0.00000,+0.00001] | 1.0000 | 0.4898 | False |
| F1 | ZINB_CONST | reb | logloss | parent_NB2_STATIC | 6403 | 0.68605 | 0.68605 | +0.00001 | [-0.00000,+0.00002] | [-0.00000,+0.00002] | 1.0000 | 0.4898 | False |
| F1 | ZINB_CONST | ast | brier | market_fair | 6214 | 0.24476 | 0.24485 | -0.00009 | [-0.00062,+0.00044] | [-0.00064,+0.00050] | 1.0000 | 0.4898 | False |
| F1 | ZINB_CONST | ast | logloss | market_fair | 6214 | 0.68256 | 0.68275 | -0.00019 | [-0.00132,+0.00093] | [-0.00139,+0.00094] | 1.0000 | 0.4898 | False |
| F1 | ZINB_CONST | ast | brier | parent_NB2_STATIC | 6214 | 0.24476 | 0.24476 | +0.00000 | [-0.00000,+0.00000] | [-0.00000,+0.00000] | 1.0000 | 0.4898 | False |
| F1 | ZINB_CONST | ast | logloss | parent_NB2_STATIC | 6214 | 0.68256 | 0.68256 | +0.00000 | [-0.00000,+0.00001] | [-0.00000,+0.00001] | 1.0000 | 0.4898 | False |
| F1 | ZINB_CONST | tpm | brier | market_fair | 5863 | 0.23918 | 0.23820 | +0.00097 | [+0.00031,+0.00165] | [+0.00032,+0.00166] | 1.0000 | 0.4898 | False |
| F1 | ZINB_CONST | tpm | logloss | market_fair | 5863 | 0.67076 | 0.66871 | +0.00205 | [+0.00067,+0.00345] | [+0.00070,+0.00334] | 1.0000 | 0.4898 | False |
| F1 | ZINB_CONST | tpm | brier | parent_NB2_STATIC | 5863 | 0.23918 | 0.23918 | -0.00000 | [-0.00004,+0.00004] | [-0.00004,+0.00004] | 1.0000 | 0.4898 | False |
| F1 | ZINB_CONST | tpm | logloss | parent_NB2_STATIC | 5863 | 0.67076 | 0.67077 | -0.00000 | [-0.00008,+0.00008] | [-0.00008,+0.00008] | 1.0000 | 0.4898 | False |
| F2 | ZINB_CONST | pts | brier | market_fair | 6286 | 0.25148 | 0.24953 | +0.00195 | [+0.00086,+0.00298] | [+0.00090,+0.00300] | 1.0000 | 0.4898 | False |
| F2 | ZINB_CONST | pts | logloss | market_fair | 6286 | 0.69614 | 0.69221 | +0.00393 | [+0.00181,+0.00611] | [+0.00181,+0.00614] | 1.0000 | 0.4898 | False |
| F2 | ZINB_CONST | pts | brier | parent_NB2_STATIC | 6286 | 0.25148 | 0.25013 | +0.00134 | [+0.00073,+0.00196] | [+0.00075,+0.00195] | 1.0000 | 0.4898 | False |
| F2 | ZINB_CONST | pts | logloss | parent_NB2_STATIC | 6286 | 0.69614 | 0.69343 | +0.00271 | [+0.00154,+0.00400] | [+0.00140,+0.00394] | 1.0000 | 0.4898 | False |
| F2 | ZINB_CONST | reb | brier | market_fair | 6140 | 0.24641 | 0.24655 | -0.00014 | [-0.00065,+0.00037] | [-0.00068,+0.00042] | 0.9617 | 0.4898 | False |
| F2 | ZINB_CONST | reb | logloss | market_fair | 6140 | 0.68592 | 0.68622 | -0.00030 | [-0.00133,+0.00078] | [-0.00142,+0.00082] | 0.9445 | 0.4898 | False |
| F2 | ZINB_CONST | reb | brier | parent_NB2_STATIC | 6140 | 0.24641 | 0.24641 | +0.00001 | [+0.00000,+0.00001] | [+0.00000,+0.00001] | 1.0000 | 0.4898 | False |
| F2 | ZINB_CONST | reb | logloss | parent_NB2_STATIC | 6140 | 0.68592 | 0.68591 | +0.00001 | [+0.00001,+0.00002] | [+0.00001,+0.00002] | 1.0000 | 0.4898 | False |
| ... | ... | ... | ... | ... | ... | ... | ... | ... | ... | ... | ... | ... | ... |

### Pooled ALL-stat cells (diagnostic, also included in multiplicity)
| fold | model | metric | baseline | n | model | base | delta | CI_gid | CI_date | q_BH | beat |
|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | NB2_ROLE_R | brier | market_fair | 24979 | 0.24534 | 0.24475 | +0.00059 | [+0.00020,+0.00101] | [+0.00021,+0.00097] | 1.0000 | False |
| F1 | NB2_ROLE_R | logloss | market_fair | 24979 | 0.68362 | 0.68242 | +0.00120 | [+0.00040,+0.00206] | [+0.00042,+0.00201] | 1.0000 | False |
| F1 | NB2_ROLE_R | brier | parent_NB2_STATIC | 24979 | 0.24534 | 0.24542 | -0.00007 | [-0.00025,+0.00012] | [-0.00025,+0.00011] | 0.8237 | False |
| F1 | NB2_ROLE_R | logloss | parent_NB2_STATIC | 24979 | 0.68362 | 0.68377 | -0.00015 | [-0.00054,+0.00023] | [-0.00051,+0.00022] | 0.8199 | False |
| F2 | NB2_ROLE_R | brier | market_fair | 23446 | 0.24536 | 0.24544 | -0.00008 | [-0.00040,+0.00026] | [-0.00042,+0.00027] | 1.0000 | False |
| F2 | NB2_ROLE_R | logloss | market_fair | 23446 | 0.68375 | 0.68393 | -0.00017 | [-0.00085,+0.00048] | [-0.00084,+0.00052] | 0.9775 | False |
| F2 | NB2_ROLE_R | brier | parent_NB2_STATIC | 23446 | 0.24536 | 0.24546 | -0.00009 | [-0.00025,+0.00005] | [-0.00026,+0.00006] | 0.5250 | False |
| F2 | NB2_ROLE_R | logloss | parent_NB2_STATIC | 23446 | 0.68375 | 0.68395 | -0.00020 | [-0.00050,+0.00012] | [-0.00051,+0.00012] | 0.5250 | False |
| F3 | NB2_ROLE_R | brier | mid | 23122 | 0.13495 | 0.13395 | +0.00100 | [+0.00048,+0.00154] | [+0.00062,+0.00151] | 1.0000 | False |
| F3 | NB2_ROLE_R | logloss | mid | 23122 | 0.43369 | 0.42933 | +0.00435 | [+0.00221,+0.00652] | [+0.00273,+0.00634] | 1.0000 | False |
| F3 | NB2_ROLE_R | brier | ask | 23122 | 0.13495 | 0.13406 | +0.00089 | [+0.00035,+0.00147] | [+0.00049,+0.00139] | 1.0000 | False |
| F3 | NB2_ROLE_R | logloss | ask | 23122 | 0.43369 | 0.42988 | +0.00380 | [+0.00167,+0.00607] | [+0.00214,+0.00582] | 1.0000 | False |
| F3 | NB2_ROLE_R | brier | parent_NB2_STATIC | 23122 | 0.13495 | 0.13469 | +0.00026 | [-0.00004,+0.00056] | [-0.00004,+0.00061] | 1.0000 | False |
| F3 | NB2_ROLE_R | logloss | parent_NB2_STATIC | 23122 | 0.43369 | 0.43233 | +0.00136 | [+0.00020,+0.00259] | [+0.00032,+0.00258] | 1.0000 | False |
| F1 | ZINB_BENCH | brier | market_fair | 24979 | 0.24565 | 0.24475 | +0.00090 | [+0.00046,+0.00135] | [+0.00044,+0.00134] | 1.0000 | False |
| F1 | ZINB_BENCH | logloss | market_fair | 24979 | 0.68425 | 0.68242 | +0.00183 | [+0.00096,+0.00275] | [+0.00090,+0.00271] | 1.0000 | False |
| F1 | ZINB_BENCH | brier | parent_NB2_STATIC | 24979 | 0.24565 | 0.24542 | +0.00024 | [+0.00009,+0.00038] | [+0.00008,+0.00039] | 1.0000 | False |
| F1 | ZINB_BENCH | logloss | parent_NB2_STATIC | 24979 | 0.68425 | 0.68377 | +0.00048 | [+0.00020,+0.00079] | [+0.00019,+0.00078] | 1.0000 | False |
| F2 | ZINB_BENCH | brier | market_fair | 23446 | 0.24571 | 0.24544 | +0.00027 | [-0.00008,+0.00063] | [-0.00009,+0.00063] | 1.0000 | False |
| F2 | ZINB_BENCH | logloss | market_fair | 23446 | 0.68445 | 0.68393 | +0.00053 | [-0.00020,+0.00127] | [-0.00016,+0.00131] | 1.0000 | False |
| F2 | ZINB_BENCH | brier | parent_NB2_STATIC | 23446 | 0.24571 | 0.24546 | +0.00025 | [+0.00010,+0.00040] | [+0.00011,+0.00039] | 1.0000 | False |
| F2 | ZINB_BENCH | logloss | parent_NB2_STATIC | 23446 | 0.68445 | 0.68395 | +0.00050 | [+0.00021,+0.00079] | [+0.00022,+0.00079] | 1.0000 | False |
| F3 | ZINB_BENCH | brier | mid | 23122 | 0.13479 | 0.13395 | +0.00084 | [+0.00029,+0.00146] | [+0.00036,+0.00155] | 1.0000 | False |
| F3 | ZINB_BENCH | logloss | mid | 23122 | 0.43296 | 0.42933 | +0.00362 | [+0.00138,+0.00587] | [+0.00173,+0.00642] | 1.0000 | False |
| F3 | ZINB_BENCH | brier | ask | 23122 | 0.13479 | 0.13406 | +0.00073 | [+0.00014,+0.00130] | [+0.00027,+0.00138] | 1.0000 | False |
| F3 | ZINB_BENCH | logloss | ask | 23122 | 0.43296 | 0.42988 | +0.00307 | [+0.00086,+0.00530] | [+0.00108,+0.00561] | 1.0000 | False |
| F3 | ZINB_BENCH | brier | parent_NB2_STATIC | 23122 | 0.13479 | 0.13469 | +0.00010 | [-0.00007,+0.00028] | [-0.00008,+0.00030] | 1.0000 | False |
| F3 | ZINB_BENCH | logloss | parent_NB2_STATIC | 23122 | 0.43296 | 0.43233 | +0.00063 | [-0.00011,+0.00136] | [+0.00002,+0.00133] | 1.0000 | False |
| F1 | ZIP_BENCH | brier | market_fair | 24979 | 0.24806 | 0.24475 | +0.00330 | [+0.00264,+0.00395] | [+0.00265,+0.00395] | 1.0000 | False |
| F1 | ZIP_BENCH | logloss | market_fair | 24979 | 0.68927 | 0.68242 | +0.00685 | [+0.00549,+0.00822] | [+0.00550,+0.00822] | 1.0000 | False |
| F1 | ZIP_BENCH | brier | parent_NB2_STATIC | 24979 | 0.24806 | 0.24542 | +0.00264 | [+0.00209,+0.00313] | [+0.00211,+0.00315] | 1.0000 | False |
| F1 | ZIP_BENCH | logloss | parent_NB2_STATIC | 24979 | 0.68927 | 0.68377 | +0.00550 | [+0.00439,+0.00661] | [+0.00442,+0.00656] | 1.0000 | False |
| F2 | ZIP_BENCH | brier | market_fair | 23446 | 0.24788 | 0.24544 | +0.00244 | [+0.00182,+0.00305] | [+0.00183,+0.00302] | 1.0000 | False |
| F2 | ZIP_BENCH | logloss | market_fair | 23446 | 0.68893 | 0.68393 | +0.00500 | [+0.00375,+0.00629] | [+0.00381,+0.00625] | 1.0000 | False |
| F2 | ZIP_BENCH | brier | parent_NB2_STATIC | 23446 | 0.24788 | 0.24546 | +0.00242 | [+0.00187,+0.00299] | [+0.00185,+0.00300] | 1.0000 | False |
| F2 | ZIP_BENCH | logloss | parent_NB2_STATIC | 23446 | 0.68893 | 0.68395 | +0.00498 | [+0.00385,+0.00611] | [+0.00385,+0.00607] | 1.0000 | False |
| F3 | ZIP_BENCH | brier | mid | 23122 | 0.13818 | 0.13395 | +0.00423 | [+0.00330,+0.00519] | [+0.00336,+0.00547] | 1.0000 | False |
| F3 | ZIP_BENCH | logloss | mid | 23122 | 0.46119 | 0.42933 | +0.03186 | [+0.02551,+0.03819] | [+0.02601,+0.03854] | 1.0000 | False |
| F3 | ZIP_BENCH | brier | ask | 23122 | 0.13818 | 0.13406 | +0.00412 | [+0.00320,+0.00509] | [+0.00322,+0.00535] | 1.0000 | False |
| F3 | ZIP_BENCH | logloss | ask | 23122 | 0.46119 | 0.42988 | +0.03131 | [+0.02480,+0.03794] | [+0.02611,+0.03831] | 1.0000 | False |
| F3 | ZIP_BENCH | brier | parent_NB2_STATIC | 23122 | 0.13818 | 0.13469 | +0.00349 | [+0.00268,+0.00432] | [+0.00264,+0.00454] | 1.0000 | False |
| F3 | ZIP_BENCH | logloss | parent_NB2_STATIC | 23122 | 0.46119 | 0.43233 | +0.02887 | [+0.02323,+0.03465] | [+0.02367,+0.03476] | 1.0000 | False |
| F1 | NB2_RES_EB | brier | market_fair | 24979 | 0.24545 | 0.24475 | +0.00070 | [+0.00025,+0.00117] | [+0.00027,+0.00112] | 1.0000 | False |
| F1 | NB2_RES_EB | logloss | market_fair | 24979 | 0.68384 | 0.68242 | +0.00142 | [+0.00045,+0.00233] | [+0.00048,+0.00232] | 1.0000 | False |
| F1 | NB2_RES_EB | brier | parent_NB2_STATIC | 24979 | 0.24545 | 0.24542 | +0.00003 | [-0.00011,+0.00017] | [-0.00011,+0.00017] | 1.0000 | False |
| F1 | NB2_RES_EB | logloss | parent_NB2_STATIC | 24979 | 0.68384 | 0.68377 | +0.00007 | [-0.00020,+0.00035] | [-0.00022,+0.00036] | 1.0000 | False |
| F2 | NB2_RES_EB | brier | market_fair | 23446 | 0.24548 | 0.24544 | +0.00004 | [-0.00031,+0.00039] | [-0.00034,+0.00042] | 1.0000 | False |
| F2 | NB2_RES_EB | logloss | market_fair | 23446 | 0.68400 | 0.68393 | +0.00008 | [-0.00064,+0.00079] | [-0.00067,+0.00083] | 1.0000 | False |
| F2 | NB2_RES_EB | brier | parent_NB2_STATIC | 23446 | 0.24548 | 0.24546 | +0.00003 | [-0.00006,+0.00012] | [-0.00006,+0.00012] | 1.0000 | False |
| F2 | NB2_RES_EB | logloss | parent_NB2_STATIC | 23446 | 0.68400 | 0.68395 | +0.00006 | [-0.00014,+0.00024] | [-0.00013,+0.00024] | 1.0000 | False |
| F3 | NB2_RES_EB | brier | mid | 23122 | 0.13471 | 0.13395 | +0.00076 | [+0.00022,+0.00132] | [+0.00021,+0.00141] | 1.0000 | False |
| F3 | NB2_RES_EB | logloss | mid | 23122 | 0.43234 | 0.42933 | +0.00301 | [+0.00114,+0.00494] | [+0.00114,+0.00527] | 1.0000 | False |
| F3 | NB2_RES_EB | brier | ask | 23122 | 0.13471 | 0.13406 | +0.00064 | [+0.00011,+0.00117] | [+0.00012,+0.00125] | 1.0000 | False |
| F3 | NB2_RES_EB | logloss | ask | 23122 | 0.43234 | 0.42988 | +0.00246 | [+0.00053,+0.00435] | [+0.00051,+0.00484] | 1.0000 | False |
| F3 | NB2_RES_EB | brier | parent_NB2_STATIC | 23122 | 0.13471 | 0.13469 | +0.00002 | [-0.00004,+0.00008] | [-0.00006,+0.00007] | 1.0000 | False |
| F3 | NB2_RES_EB | logloss | parent_NB2_STATIC | 23122 | 0.43234 | 0.43233 | +0.00002 | [-0.00019,+0.00023] | [-0.00030,+0.00021] | 1.0000 | False |
| F1 | NB2_RES_ROLE | brier | market_fair | 24979 | 0.24542 | 0.24475 | +0.00066 | [+0.00022,+0.00111] | [+0.00021,+0.00111] | 1.0000 | False |
| F1 | NB2_RES_ROLE | logloss | market_fair | 24979 | 0.68378 | 0.68242 | +0.00136 | [+0.00044,+0.00230] | [+0.00046,+0.00223] | 1.0000 | False |
| F1 | NB2_RES_ROLE | brier | parent_NB2_STATIC | 24979 | 0.24542 | 0.24542 | +0.00000 | [-0.00013,+0.00013] | [-0.00014,+0.00014] | 1.0000 | False |
| F1 | NB2_RES_ROLE | logloss | parent_NB2_STATIC | 24979 | 0.68378 | 0.68377 | +0.00001 | [-0.00025,+0.00027] | [-0.00028,+0.00029] | 1.0000 | False |
| F2 | NB2_RES_ROLE | brier | market_fair | 23446 | 0.24554 | 0.24544 | +0.00010 | [-0.00025,+0.00045] | [-0.00026,+0.00047] | 1.0000 | False |
| F2 | NB2_RES_ROLE | logloss | market_fair | 23446 | 0.68412 | 0.68393 | +0.00019 | [-0.00053,+0.00094] | [-0.00059,+0.00094] | 1.0000 | False |
| F2 | NB2_RES_ROLE | brier | parent_NB2_STATIC | 23446 | 0.24554 | 0.24546 | +0.00008 | [-0.00001,+0.00018] | [-0.00001,+0.00017] | 1.0000 | False |
| F2 | NB2_RES_ROLE | logloss | parent_NB2_STATIC | 23446 | 0.68412 | 0.68395 | +0.00017 | [-0.00001,+0.00036] | [-0.00002,+0.00036] | 1.0000 | False |
| F3 | NB2_RES_ROLE | brier | mid | 23122 | 0.13472 | 0.13395 | +0.00077 | [+0.00023,+0.00130] | [+0.00025,+0.00141] | 1.0000 | False |
| F3 | NB2_RES_ROLE | logloss | mid | 23122 | 0.43243 | 0.42933 | +0.00310 | [+0.00107,+0.00521] | [+0.00115,+0.00551] | 1.0000 | False |
| F3 | NB2_RES_ROLE | brier | ask | 23122 | 0.13472 | 0.13406 | +0.00066 | [+0.00011,+0.00120] | [+0.00011,+0.00129] | 1.0000 | False |
| F3 | NB2_RES_ROLE | logloss | ask | 23122 | 0.43243 | 0.42988 | +0.00255 | [+0.00062,+0.00454] | [+0.00057,+0.00500] | 1.0000 | False |
| F3 | NB2_RES_ROLE | brier | parent_NB2_STATIC | 23122 | 0.13472 | 0.13469 | +0.00003 | [-0.00001,+0.00008] | [-0.00002,+0.00009] | 1.0000 | False |
| F3 | NB2_RES_ROLE | logloss | parent_NB2_STATIC | 23122 | 0.43243 | 0.43233 | +0.00011 | [-0.00006,+0.00027] | [-0.00011,+0.00030] | 1.0000 | False |

## 6. Hypothesis Verdicts
- Formal hypothesis tests: 960; beat all gate criteria: 152; ROI pass cells: 0; candidate beats: 90; placebo beats (should be ~0): 50.
- Deployable cells (F1/F2 market+parent Brier+logloss beat + F3 mid/ask/parent beat): 0 [].
- EDGE cells (deployable + positive F1/F2/F3 fee-adjusted ROI with both cluster CI lower>0, n>=50, BH q<=0.05): 0 [].
- Hypothesis-level outcomes are reported separately in JSON (`hypothesis_score_tests`, `cell_summary`, `top_hypothesis_market_deltas`).

## 7. F3 Post-Fee Taker ROI (real Kalshi asks; exact ceil fee; ask 20-85c)
| model | fold | scope | n trades | hit | avg ask | total stake $ | total P/L $ | ROI | CI_gid | CI_date | q_BH | pass |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NB2_ROLE_R | F1 | ALL | 76 | 0.4474 | 0.5163 | 39.24 | -6.76 | -0.1722 | [-0.36699,+0.04247] | [-0.37373,+0.02599] | 1.0 | False |
| NB2_ROLE_R | F2 | ALL | 17 | 0.5882 | 0.5265 | 8.95 | +0.71 | +0.0792 | [-0.38155,+0.53140] | [-0.38840,+0.54648] | 1.0 | False |
| NB2_ROLE_R | F3 | ALL | 2517 | 0.6551 | 0.6687 | 1683.05 | -78.72 | -0.0468 | [-0.07512,-0.02087] | [-0.06897,-0.02407] | 1.0 | False |
| NB2_ROLE_R_FULL | F1 | ALL | 49 | 0.4898 | 0.5230 | 25.63 | -2.61 | -0.1018 | [-0.35304,+0.14805] | [-0.37365,+0.14353] | 1.0 | False |
| NB2_ROLE_R_FULL | F2 | ALL | 6 | 0.6667 | 0.4567 | 2.74 | +1.14 | +0.4160 | [-0.36961,+1.14732] | [-0.35538,+1.12923] | 0.6431545183583508 | False |
| NB2_ROLE_R_FULL | F3 | ALL | 2608 | 0.6653 | 0.6768 | 1765.13 | -76.20 | -0.0432 | [-0.06862,-0.01725] | [-0.06768,-0.01958] | 1.0 | False |
| ZINB_CONST | F1 | ALL | 1181 | 0.4682 | 0.5325 | 628.85 | -99.47 | -0.1582 | [-0.21098,-0.10707] | [-0.21252,-0.10167] | 1.0 | False |
| ZINB_CONST | F2 | ALL | 485 | 0.5052 | 0.5281 | 256.11 | -20.81 | -0.0812 | [-0.16922,+0.00304] | [-0.16937,+0.00332] | 1.0 | False |
| ZINB_CONST | F3 | ALL | 2407 | 0.6830 | 0.7011 | 1687.43 | -85.70 | -0.0508 | [-0.08164,-0.02202] | [-0.08490,-0.02334] | 1.0 | False |
| ZINB_BENCH | F1 | ALL | 858 | 0.4697 | 0.5314 | 455.90 | -70.06 | -0.1537 | [-0.21138,-0.09207] | [-0.21814,-0.08756] | 1.0 | False |
| ZINB_BENCH | F2 | ALL | 216 | 0.5139 | 0.5151 | 111.27 | -4.59 | -0.0412 | [-0.17361,+0.08338] | [-0.17835,+0.10431] | 1.0 | False |
| ZINB_BENCH | F3 | ALL | 2396 | 0.6953 | 0.7089 | 1698.52 | -74.52 | -0.0439 | [-0.07139,-0.01509] | [-0.07288,-0.01898] | 1.0 | False |
| ZIP_CONST | F1 | ALL | 3673 | 0.4835 | 0.5373 | 1973.39 | -270.85 | -0.1373 | [-0.16368,-0.10911] | [-0.16354,-0.11019] | 1.0 | False |
| ZIP_CONST | F2 | ALL | 3824 | 0.4916 | 0.5363 | 2050.96 | -247.44 | -0.1206 | [-0.15014,-0.09175] | [-0.14878,-0.08958] | 1.0 | False |
| ZIP_CONST | F3 | ALL | 4264 | 0.7519 | 0.7619 | 3248.93 | -118.13 | -0.0364 | [-0.05228,-0.02138] | [-0.05497,-0.02251] | 1.0 | False |
| ZIP_BENCH | F1 | ALL | 3759 | 0.4884 | 0.5385 | 2024.12 | -263.30 | -0.1301 | [-0.15652,-0.10444] | [-0.15417,-0.10388] | 1.0 | False |
| ZIP_BENCH | F2 | ALL | 3976 | 0.4930 | 0.5368 | 2134.14 | -253.66 | -0.1189 | [-0.14588,-0.09142] | [-0.14810,-0.09058] | 1.0 | False |
| ZIP_BENCH | F3 | ALL | 4270 | 0.7496 | 0.7594 | 3242.51 | -116.89 | -0.0360 | [-0.05205,-0.02096] | [-0.05236,-0.02165] | 1.0 | False |
| NB2_RES_RAW | F1 | ALL | 158 | 0.4810 | 0.5154 | 81.43 | -8.59 | -0.1055 | [-0.25327,+0.04490] | [-0.24994,+0.03858] | 1.0 | False |
| NB2_RES_RAW | F2 | ALL | 14 | 0.4286 | 0.5564 | 7.79 | -2.07 | -0.2657 | [-0.77567,+0.22255] | [-0.67012,+0.18756] | 1.0 | False |
| NB2_RES_RAW | F3 | ALL | 2331 | 0.6555 | 0.6635 | 1546.63 | -59.91 | -0.0387 | [-0.06954,-0.00921] | [-0.07503,-0.00498] | 1.0 | False |
| NB2_RES_EB | F1 | ALL | 233 | 0.4635 | 0.5168 | 120.41 | -17.07 | -0.1418 | [-0.25999,-0.02258] | [-0.25825,-0.02370] | 1.0 | False |
| NB2_RES_EB | F2 | ALL | 14 | 0.2857 | 0.5089 | 7.12 | -3.40 | -0.4778 | [-0.90219,+0.02391] | [-0.89398,+0.00092] | 1.0 | False |
| NB2_RES_EB | F3 | ALL | 2368 | 0.6541 | 0.6644 | 1573.19 | -66.14 | -0.0420 | [-0.07174,-0.01329] | [-0.07483,-0.00822] | 1.0 | False |
| NB2_RES_ROLE | F1 | ALL | 227 | 0.4581 | 0.5157 | 117.07 | -17.61 | -0.1505 | [-0.28331,-0.01325] | [-0.28743,-0.01170] | 1.0 | False |
| NB2_RES_ROLE | F2 | ALL | 21 | 0.4286 | 0.5203 | 10.93 | -2.35 | -0.2148 | [-0.58821,+0.18520] | [-0.58413,+0.15583] | 1.0 | False |
| NB2_RES_ROLE | F3 | ALL | 2364 | 0.6548 | 0.6648 | 1571.51 | -65.42 | -0.0416 | [-0.07238,-0.01108] | [-0.07785,-0.00603] | 1.0 | False |

## 8. t2735u Feature Discovery Candidates
| fold | candidate model | stat | metric | baseline | n | delta | CI_gid | CI_date | q_BH | q_Holm | beat |
|---|---|---|---|---|---|---|---|---|---|---|---|
| F2 | CAND_cr_diet_3pa_share | ast | logloss | market_fair | 5570 | -0.00077 | [-0.00216,+0.00048] | [-0.00211,+0.00058] | 0.4479 | 0.1779 | False |
| F2 | CAND_cr_luck_fg_dev | ast | logloss | market_fair | 5570 | -0.00072 | [-0.00191,+0.00054] | [-0.00201,+0.00054] | 0.5053 | 0.1779 | False |
| F2 | CAND_cr_sched_min_load3 | ast | logloss | market_fair | 5570 | -0.00069 | [-0.00191,+0.00061] | [-0.00196,+0.00058] | 0.5081 | 0.1779 | False |
| F2 | CAND_cr_rot_bench_box | ast | logloss | market_fair | 5570 | -0.00065 | [-0.00188,+0.00065] | [-0.00199,+0.00068] | 0.5338 | 0.1779 | False |
| F2 | CAND_cr_mkt_book_disp | ast | logloss | market_fair | 5570 | -0.00061 | [-0.00177,+0.00061] | [-0.00185,+0.00062] | 0.5327 | 0.1779 | False |
| F2 | CAND_cr_diet_3pa_share | reb | logloss | market_fair | 6140 | -0.00052 | [-0.00162,+0.00059] | [-0.00165,+0.00070] | 0.5648 | 0.1779 | False |
| F2_PBP | CAND_cr_rot_pbp_close | reb | logloss | market_fair | 2346 | -0.00051 | [-0.00245,+0.00138] | [-0.00243,+0.00143] | 0.8171 | 0.1779 | False |
| F2_PBP | CAND_cr_rot_pbp_hook | reb | logloss | market_fair | 2346 | -0.00051 | [-0.00242,+0.00134] | [-0.00253,+0.00160] | 0.8220 | 0.1779 | False |
| F2 | CAND_cr_mkt_book_disp | tpm | logloss | market_fair | 5450 | -0.00048 | [-0.00173,+0.00075] | [-0.00172,+0.00083] | 0.6208 | 0.1779 | False |
| F2 | CAND_cr_mkt_book_disp | reb | logloss | market_fair | 6140 | -0.00042 | [-0.00150,+0.00064] | [-0.00148,+0.00070] | 0.6630 | 0.1779 | False |
| F2 | CAND_cr_diet_3pa_share | ast | brier | market_fair | 5570 | -0.00038 | [-0.00102,+0.00024] | [-0.00104,+0.00027] | 0.4425 | 0.1779 | False |
| F2 | CAND_cr_luck_fg_dev | ast | brier | market_fair | 5570 | -0.00036 | [-0.00098,+0.00022] | [-0.00099,+0.00026] | 0.3986 | 0.1779 | False |
| F2 | CAND_cr_sched_min_load3 | ast | brier | market_fair | 5570 | -0.00034 | [-0.00095,+0.00026] | [-0.00096,+0.00028] | 0.5053 | 0.1779 | False |
| F2 | CAND_cr_luck_fg_dev | tpm | logloss | market_fair | 5450 | -0.00033 | [-0.00151,+0.00083] | [-0.00155,+0.00079] | 0.8220 | 0.1779 | False |
| F2 | CAND_cr_rot_bench_box | ast | brier | market_fair | 5570 | -0.00033 | [-0.00095,+0.00028] | [-0.00099,+0.00031] | 0.5338 | 0.1779 | False |
| F1 | CAND_cr_luck_fg_dev | ast | logloss | market_fair | 6214 | -0.00032 | [-0.00142,+0.00086] | [-0.00149,+0.00088] | 0.8220 | 0.1779 | False |
| F2 | CAND_cr_luck_fg_dev | reb | logloss | market_fair | 6140 | -0.00031 | [-0.00130,+0.00082] | [-0.00134,+0.00078] | 0.8141 | 0.1779 | False |
| F2 | CAND_cr_mkt_book_disp | ast | brier | market_fair | 5570 | -0.00031 | [-0.00089,+0.00028] | [-0.00090,+0.00028] | 0.5338 | 0.1779 | False |
| F2 | CAND_cr_diet_3pa_share | tpm | logloss | market_fair | 5450 | -0.00029 | [-0.00141,+0.00082] | [-0.00142,+0.00087] | 0.8276 | 0.1779 | False |
| F2_PBP | CAND_cr_rot_pbp_close | reb | brier | market_fair | 2346 | -0.00025 | [-0.00115,+0.00066] | [-0.00124,+0.00073] | 0.8220 | 0.1779 | False |
| F2_PBP | CAND_cr_rot_pbp_hook | reb | brier | market_fair | 2346 | -0.00025 | [-0.00120,+0.00066] | [-0.00125,+0.00075] | 0.8263 | 0.1779 | False |
| F2 | CAND_cr_diet_3pa_share | reb | brier | market_fair | 6140 | -0.00025 | [-0.00081,+0.00031] | [-0.00081,+0.00034] | 0.5849 | 0.1779 | False |
| F2 | CAND_cr_sched_min_load3 | tpm | logloss | market_fair | 5450 | -0.00024 | [-0.00135,+0.00092] | [-0.00134,+0.00091] | 0.9082 | 0.1779 | False |
| F2 | CAND_cr_mkt_book_disp | tpm | brier | market_fair | 5450 | -0.00022 | [-0.00084,+0.00041] | [-0.00083,+0.00036] | 0.6771 | 0.1779 | False |
| F1 | CAND_cr_rot_bench_box | ast | logloss | market_fair | 6214 | -0.00021 | [-0.00144,+0.00093] | [-0.00150,+0.00104] | 0.9031 | 0.1779 | False |
| F2 | CAND_cr_mkt_book_disp | reb | brier | market_fair | 6140 | -0.00020 | [-0.00072,+0.00034] | [-0.00072,+0.00035] | 0.6630 | 0.1779 | False |
| F2 | CAND_cr_rot_bench_box | reb | logloss | market_fair | 6140 | -0.00020 | [-0.00138,+0.00100] | [-0.00142,+0.00103] | 0.9400 | 0.1779 | False |
| F1 | CAND_cr_mkt_book_disp | ast | logloss | market_fair | 6214 | -0.00018 | [-0.00134,+0.00104] | [-0.00138,+0.00112] | 0.9462 | 0.1779 | False |
| F1 | CAND_cr_luck_fg_dev | ast | brier | market_fair | 6214 | -0.00015 | [-0.00072,+0.00041] | [-0.00074,+0.00044] | 0.8263 | 0.1779 | False |
| F2 | CAND_cr_luck_fg_dev | tpm | brier | market_fair | 5450 | -0.00015 | [-0.00071,+0.00042] | [-0.00072,+0.00045] | 0.8220 | 0.1779 | False |
- Candidate sweep: 400 formal tests; beat all gate criteria=90. PBP hook/close candidates are F2-within-2025-26 and F3 only (PBP starts 2025-26; F1/F2 fixed folds inconclusive). `cr_mkt_book_disp` is F1/F2 only (odds_hist has no 2026-27 rows; F3 inconclusive).

## 9. Placebo Negative Controls
| fold | model | stat | metric | baseline | n | delta | CI_gid | q_BH | beat |
|---|---|---|---|---|---|---|---|---|---|
| F1 | PLACEBO_NB2_ROLE_R | ast | brier | market_fair | 6214 | -0.00009 | [-0.00063,+0.00045] | 1.0000 | False |
| F1 | PLACEBO_NB2_ROLE_R | ast | logloss | market_fair | 6214 | -0.00020 | [-0.00133,+0.00098] | 1.0000 | False |
| F1 | PLACEBO_NB2_ROLE_R | ast | brier | parent_NB2_STATIC | 6214 | -0.00000 | [-0.00007,+0.00006] | 1.0000 | False |
| F1 | PLACEBO_NB2_ROLE_R | ast | logloss | parent_NB2_STATIC | 6214 | -0.00001 | [-0.00014,+0.00011] | 1.0000 | False |
| F1 | PLACEBO_NB2_ROLE_R | tpm | brier | market_fair | 5863 | +0.00098 | [+0.00022,+0.00166] | 1.0000 | False |
| F1 | PLACEBO_NB2_ROLE_R | tpm | logloss | market_fair | 5863 | +0.00206 | [+0.00060,+0.00347] | 1.0000 | False |
| F1 | PLACEBO_NB2_ROLE_R | tpm | brier | parent_NB2_STATIC | 5863 | +0.00000 | [-0.00000,+0.00000] | 1.0000 | False |
| F1 | PLACEBO_NB2_ROLE_R | tpm | logloss | parent_NB2_STATIC | 5863 | +0.00000 | [-0.00000,+0.00000] | 1.0000 | False |
| F2 | PLACEBO_NB2_ROLE_R | ast | brier | market_fair | 5570 | -0.00036 | [-0.00096,+0.00027] | 0.5992 | False |
| F2 | PLACEBO_NB2_ROLE_R | ast | logloss | market_fair | 5570 | -0.00073 | [-0.00191,+0.00049] | 0.5992 | False |
| F2 | PLACEBO_NB2_ROLE_R | ast | brier | parent_NB2_STATIC | 5570 | -0.00001 | [-0.00003,+0.00001] | 0.7431 | False |
| F2 | PLACEBO_NB2_ROLE_R | ast | logloss | parent_NB2_STATIC | 5570 | -0.00002 | [-0.00007,+0.00003] | 0.7431 | False |
| F2 | PLACEBO_NB2_ROLE_R | tpm | brier | market_fair | 5450 | -0.00012 | [-0.00068,+0.00043] | 1.0000 | False |
| F2 | PLACEBO_NB2_ROLE_R | tpm | logloss | market_fair | 5450 | -0.00027 | [-0.00138,+0.00086] | 1.0000 | False |
| F2 | PLACEBO_NB2_ROLE_R | tpm | brier | parent_NB2_STATIC | 5450 | -0.00002 | [-0.00004,+0.00001] | 0.5992 | False |
| F2 | PLACEBO_NB2_ROLE_R | tpm | logloss | parent_NB2_STATIC | 5450 | -0.00003 | [-0.00009,+0.00003] | 0.5992 | False |

## 10. Blocks Pseudo-Line Mechanism (no price; mechanism only)
- Blocks mechanism unavailable/error: {'error': "'line'"}

## 11. Guardrail / Verification Notes
- F3 coverage gate=True; F3 rows=23122 over 15 ET dates; results Dec-2026 rows=31540.
- No translated_main_fair used; all historical baselines/asks are real-vig consensus_main; F3 baselines are real Kalshi mid/asks.
- No maker-ROI claim: shadow_quotes.db is 0 bytes; shadow_sim.parquet covers 10 dates (<15); maker_fill_simulator not invoked because no maker ROI claim is made.
- frozen_evaluator ran=True rc=0 n=23122 brier_model=0.13495109643823455 brier_market=0.13394898905803995 log_loss=0.43368746913655404 blind_recompute={'rc': 0, 'result': 'REPRO_OK_NO_EDGE'}.
- Artifacts: `fbq768_prob_current_role_zip_zinb_counts.py`, `fbq768_prob_current_role_zip_zinb_counts.json`, `fbq768_prob_current_role_zip_zinb_counts.md`, `fbq768_prob_current_role_zip_zinb_counts_preds.csv` (primary model NB2_ROLE_R, one row per OOS eval row; intermediate variant dumps deleted); 5-line MASTER_FINDINGS append; no git commit/push.
