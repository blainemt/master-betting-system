# FBQ-725 FBQ-674 C2 covariate-dependent ZINB and Hurdle-NB2 for skewed low-count props

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False, coverage_gate=True)

## Verdict reasons
- Primary baseline tests: 64 formal tests vs B1_market_close fair (F1/F2) and Kalshi mid/ask (F3), BH q<=0.05: 4; tests meeting all beat criteria: 4.
- F3 post-fee real-ask taker ROI pass (model p_side > ask+fee, n>=50, clustered 95% CI lower>0, BH q<=0.05): 0 of 2 primary model overall cells.
- Deployable-fix cells (both F1/F2 B1 fair and F3 mid+ask beaten on Brier+logloss after clustered CI and BH): 0; EDGE cells: 0.
- F3 coverage gate: True (15 ET dates, 23122 eligible NBA-prop side rows; raw binary rows=23122, raw ET dates=15, spread<=0.05 and ask_valid filters applied).
- Creative variables were not selected for promotion unless both F1 and F2 improved on both metrics after BH: creative_selected=False.
- No maker-ROI, fill, or deployment claim is made; fail-closed unless every gate clears.

## Data and guardrails
- Historical source: `fs_parlay_legs.parquet` real-vig `consensus_main` YES main-line rows; base rows=73943, consensus_main matched=73943, translated_main_fair used=0 (present 631421), synthetic alt p_implied used=0.
- Historical eligible after min prior games>=3: 72692 rows; base DNP rows excluded=0 (min actual minutes=1.0); over semantics hit==over=1.0000; actual count agreement=1.0000.
- F3 source: `f3_audit.parquet` selected from quote_time_log snapshots; NBA props eligible side rows=23122, unique tickers=11566, ET dates=15, snapshot meta exact match=23122/23122.
- F3 exclusions: Nov28-29=0, scalar results=387, DNP=0, box-unmatched=0; ask_valid and spread<=0.05 required; exact fees ceil(7*p*(1-p))/100.
- F3 historical feature match rows=21453 (0.928); unmatched historical players filled with train medians and flagged by name: aday mara, aj dybantsa, allen graves, baba miller, bennett stirtz, brayden burries, cameron boozer, carter bryant, charles bassey, christian anderson, daniel gafford, darius acuff....
- Feature set: base covariates ['f_mean', 'f_sd', 'f_cv', 'f_role_min', 'f_starter', 'f_pf36', 'f_pace', 'f_blowout', 'f_brate', 'f_line_rel']; creative candidates ['cr_foul_trouble', 'cr_contact_fouls', 'cr_oreb_matchup'] from local PBP-derived physicality tables; ET dates via America/New_York; no read-writes to SQLite.

## Model and anchor
- Count models: covariate-dependent ZINB (logistic structural-zero part, NB2 conditional part) and Hurdle-NB2 (logistic hurdle, zero-truncated NB2 positive part), fitted by L-BFGS-B with Torch autograd MLE.
- Mean anchor: reference NB2 dispersion r_ref fitted self-consistently on training rows; log mean anchored by inverting the market main-line fair/mid through the reference NB2 CDF; covariate log-mean shifts have strong ridge penalty; zero/dispersion slopes ridge-penalized.
- Ridge penalties: zero slopes=1000.0, mean slopes=100000.0, dispersion slopes=1000.0; bootstrap B=2000.

## Walk-forward fold sizes and fits
| fold | stat | train seasons | n train | n test | test dates | test games | r_ref | anchor mean train | anchor mean test |
|---|---|---|---|---|---|---|---|---|---|
| F1 | pts | 2023-24 | 6094 | 6553 | 162 | 439 | 9.4994 | 13.924 | 13.425 |
| F1 | reb | 2023-24 | 6120 | 6461 | 161 | 437 | 23.2146 | 5.053 | 5.039 |
| F1 | ast | 2023-24 | 5857 | 6295 | 161 | 437 | 22.0499 | 3.226 | 3.133 |
| F1 | tpm | 2023-24 | 5466 | 5919 | 161 | 438 | 20.8657 | 1.702 | 1.731 |
| F2 | pts | 2023-24,2024-25 | 12647 | 6385 | 161 | 435 | 9.1710 | 13.683 | 13.634 |
| F2 | reb | 2023-24,2024-25 | 12581 | 6239 | 161 | 435 | 22.3509 | 5.049 | 4.993 |
| F2 | ast | 2023-24,2024-25 | 12152 | 5734 | 161 | 435 | 24.7706 | 3.172 | 3.282 |
| F2 | tpm | 2023-24,2024-25 | 11385 | 5569 | 161 | 435 | 21.1290 | 1.717 | 1.729 |
| F3 | pts | 2023-24,2024-25,2025-26 | 19032 | 6047 | 15 | 89 | 9.1873 | 13.666 | 14.540 |
| F3 | reb | 2023-24,2024-25,2025-26 | 18820 | 6521 | 15 | 89 | 21.2151 | 5.034 | 5.251 |
| F3 | ast | 2023-24,2024-25,2025-26 | 17886 | 4484 | 15 | 89 | 24.8086 | 3.208 | 3.944 |
| F3 | tpm | 2023-24,2024-25,2025-26 | 16954 | 6070 | 15 | 89 | 19.5657 | 1.723 | 1.877 |

## Primary OOS metric tests
| fold | stat | model | metric | baseline | n | model | base | delta | CI_gid | CI_date | p_gid | BH q | beat |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | pts | ZINB | brier | B1_fair | 6553 | 0.24893 | 0.24907 | -0.00014 | [-0.00048, +0.00019] | [-0.00047, +0.00021] | 0.2149 | 0.9455 | False |
| F1 | pts | ZINB | logloss | B1_fair | 6553 | 0.69100 | 0.69129 | -0.00029 | [-0.00097, +0.00039] | [-0.00096, +0.00043] | 0.1974 | 0.9306 | False |
| F1 | pts | HURDLE | brier | B1_fair | 6553 | 0.24917 | 0.24907 | +0.00010 | [-0.00026, +0.00045] | [-0.00024, +0.00045] | 0.7056 | 1 | False |
| F1 | pts | HURDLE | logloss | B1_fair | 6553 | 0.69148 | 0.69129 | +0.00019 | [-0.00054, +0.00091] | [-0.00048, +0.00086] | 0.7011 | 1 | False |
| F1 | reb | ZINB | brier | B1_fair | 6461 | 0.24630 | 0.24627 | +0.00003 | [-0.00015, +0.00019] | [-0.00016, +0.00020] | 0.6177 | 1 | False |
| F1 | reb | ZINB | logloss | B1_fair | 6461 | 0.68571 | 0.68566 | +0.00005 | [-0.00031, +0.00039] | [-0.00032, +0.00039] | 0.6247 | 1 | False |
| F1 | reb | HURDLE | brier | B1_fair | 6461 | 0.24672 | 0.24627 | +0.00044 | [+0.00013, +0.00080] | [+0.00011, +0.00082] | 0.9955 | 1 | False |
| F1 | reb | HURDLE | logloss | B1_fair | 6461 | 0.68687 | 0.68566 | +0.00121 | [+0.00023, +0.00234] | [+0.00024, +0.00236] | 0.995 | 1 | False |
| F1 | ast | ZINB | brier | B1_fair | 6295 | 0.24458 | 0.24475 | -0.00017 | [-0.00028, -0.00006] | [-0.00028, -0.00005] | 0.001999 | 0.04398 | True |
| F1 | ast | ZINB | logloss | B1_fair | 6295 | 0.68220 | 0.68254 | -0.00034 | [-0.00056, -0.00010] | [-0.00058, -0.00011] | 0.002999 | 0.04948 | True |
| F1 | ast | HURDLE | brier | B1_fair | 6295 | 0.24522 | 0.24475 | +0.00047 | [-0.00025, +0.00118] | [-0.00014, +0.00108] | 0.9105 | 1 | False |
| F1 | ast | HURDLE | logloss | B1_fair | 6295 | 0.68355 | 0.68254 | +0.00101 | [-0.00049, +0.00255] | [-0.00033, +0.00241] | 0.9035 | 1 | False |
| F1 | tpm | ZINB | brier | B1_fair | 5919 | 0.23829 | 0.23836 | -0.00007 | [-0.00018, +0.00003] | [-0.00017, +0.00003] | 0.1054 | 0.6377 | False |
| F1 | tpm | ZINB | logloss | B1_fair | 5919 | 0.66889 | 0.66903 | -0.00014 | [-0.00034, +0.00007] | [-0.00034, +0.00006] | 0.1159 | 0.6377 | False |
| F1 | tpm | HURDLE | brier | B1_fair | 5919 | 0.23913 | 0.23836 | +0.00077 | [+0.00002, +0.00151] | [+0.00005, +0.00149] | 0.9765 | 1 | False |
| F1 | tpm | HURDLE | logloss | B1_fair | 5919 | 0.67071 | 0.66903 | +0.00168 | [+0.00003, +0.00342] | [-0.00001, +0.00329] | 0.977 | 1 | False |
| F2 | pts | ZINB | brier | B1_fair | 6385 | 0.24954 | 0.24948 | +0.00005 | [-0.00032, +0.00041] | [-0.00031, +0.00042] | 0.6022 | 1 | False |
| F2 | pts | ZINB | logloss | B1_fair | 6385 | 0.69222 | 0.69212 | +0.00010 | [-0.00058, +0.00078] | [-0.00060, +0.00083] | 0.6032 | 1 | False |
| F2 | pts | HURDLE | brier | B1_fair | 6385 | 0.24974 | 0.24948 | +0.00026 | [-0.00014, +0.00065] | [-0.00016, +0.00067] | 0.909 | 1 | False |
| F2 | pts | HURDLE | logloss | B1_fair | 6385 | 0.69263 | 0.69212 | +0.00052 | [-0.00024, +0.00130] | [-0.00025, +0.00131] | 0.907 | 1 | False |
| F2 | reb | ZINB | brier | B1_fair | 6239 | 0.24641 | 0.24664 | -0.00023 | [-0.00043, -0.00001] | [-0.00043, -0.00002] | 0.01649 | 0.1361 | False |
| F2 | reb | ZINB | logloss | B1_fair | 6239 | 0.68593 | 0.68639 | -0.00046 | [-0.00087, -0.00007] | [-0.00088, -0.00007] | 0.01499 | 0.1361 | False |
| F2 | reb | HURDLE | brier | B1_fair | 6239 | 0.24683 | 0.24664 | +0.00019 | [-0.00012, +0.00051] | [-0.00013, +0.00053] | 0.8831 | 1 | False |
| F2 | reb | HURDLE | logloss | B1_fair | 6239 | 0.68697 | 0.68639 | +0.00058 | [-0.00021, +0.00138] | [-0.00023, +0.00141] | 0.9295 | 1 | False |
| F2 | ast | ZINB | brier | B1_fair | 5734 | 0.24450 | 0.24470 | -0.00020 | [-0.00037, -0.00003] | [-0.00039, -0.00001] | 0.01199 | 0.1319 | False |
| F2 | ast | ZINB | logloss | B1_fair | 5734 | 0.68209 | 0.68250 | -0.00041 | [-0.00076, -0.00007] | [-0.00078, -0.00001] | 0.009995 | 0.1319 | False |
| F2 | ast | HURDLE | brier | B1_fair | 5734 | 0.24554 | 0.24470 | +0.00085 | [+0.00028, +0.00148] | [+0.00025, +0.00150] | 0.999 | 1 | False |
| F2 | ast | HURDLE | logloss | B1_fair | 5734 | 0.68445 | 0.68250 | +0.00195 | [+0.00063, +0.00337] | [+0.00066, +0.00327] | 0.9975 | 1 | False |
| F2 | tpm | ZINB | brier | B1_fair | 5569 | 0.23978 | 0.23997 | -0.00020 | [-0.00032, -0.00007] | [-0.00032, -0.00007] | 0.0009995 | 0.03298 | True |
| F2 | tpm | ZINB | logloss | B1_fair | 5569 | 0.67232 | 0.67273 | -0.00040 | [-0.00067, -0.00015] | [-0.00065, -0.00017] | 0.0009995 | 0.03298 | True |
| F2 | tpm | HURDLE | brier | B1_fair | 5569 | 0.24004 | 0.23997 | +0.00006 | [-0.00061, +0.00077] | [-0.00064, +0.00074] | 0.5532 | 1 | False |
| F2 | tpm | HURDLE | logloss | B1_fair | 5569 | 0.67293 | 0.67273 | +0.00021 | [-0.00129, +0.00177] | [-0.00134, +0.00171] | 0.5992 | 1 | False |
| F3 | pts | ZINB | brier | mid | 6047 | 0.14391 | 0.14254 | +0.00137 | [+0.00045, +0.00242] | [+0.00059, +0.00239] | 0.9985 | 1 | False |
| F3 | pts | ZINB | logloss | mid | 6047 | 0.45666 | 0.45082 | +0.00584 | [+0.00206, +0.00975] | [+0.00276, +0.00978] | 0.9995 | 1 | False |
| F3 | pts | ZINB | brier | ask | 6047 | 0.14391 | 0.14265 | +0.00127 | [+0.00034, +0.00226] | [+0.00049, +0.00224] | 0.9965 | 1 | False |
| F3 | pts | ZINB | logloss | ask | 6047 | 0.45666 | 0.45125 | +0.00542 | [+0.00160, +0.00928] | [+0.00224, +0.00930] | 0.998 | 1 | False |
| F3 | pts | HURDLE | brier | mid | 6047 | 0.14377 | 0.14254 | +0.00123 | [+0.00026, +0.00224] | [+0.00049, +0.00230] | 0.9945 | 1 | False |
| F3 | pts | HURDLE | logloss | mid | 6047 | 0.45618 | 0.45082 | +0.00536 | [+0.00190, +0.00909] | [+0.00221, +0.00907] | 0.9975 | 1 | False |
| F3 | pts | HURDLE | brier | ask | 6047 | 0.14377 | 0.14265 | +0.00113 | [+0.00018, +0.00207] | [+0.00039, +0.00219] | 0.99 | 1 | False |
| F3 | pts | HURDLE | logloss | ask | 6047 | 0.45618 | 0.45125 | +0.00494 | [+0.00134, +0.00874] | [+0.00202, +0.00886] | 0.999 | 1 | False |
| F3 | reb | ZINB | brier | mid | 6521 | 0.13164 | 0.13164 | -0.00000 | [-0.00026, +0.00028] | [-0.00023, +0.00022] | 0.4783 | 1 | False |
| F3 | reb | ZINB | logloss | mid | 6521 | 0.42459 | 0.42470 | -0.00011 | [-0.00109, +0.00092] | [-0.00090, +0.00074] | 0.4168 | 1 | False |
| F3 | reb | ZINB | brier | ask | 6521 | 0.13164 | 0.13177 | -0.00013 | [-0.00040, +0.00015] | [-0.00034, +0.00008] | 0.1629 | 0.8271 | False |
| F3 | reb | ZINB | logloss | ask | 6521 | 0.42459 | 0.42528 | -0.00069 | [-0.00178, +0.00032] | [-0.00157, +0.00020] | 0.09245 | 0.6377 | False |
| F3 | reb | HURDLE | brier | mid | 6521 | 0.13185 | 0.13164 | +0.00021 | [-0.00022, +0.00064] | [-0.00012, +0.00060] | 0.8321 | 1 | False |
| F3 | reb | HURDLE | logloss | mid | 6521 | 0.42569 | 0.42470 | +0.00100 | [-0.00077, +0.00277] | [-0.00056, +0.00263] | 0.8736 | 1 | False |
| F3 | reb | HURDLE | brier | ask | 6521 | 0.13185 | 0.13177 | +0.00008 | [-0.00033, +0.00053] | [-0.00025, +0.00046] | 0.6277 | 1 | False |
| F3 | reb | HURDLE | logloss | ask | 6521 | 0.42569 | 0.42528 | +0.00041 | [-0.00128, +0.00205] | [-0.00111, +0.00202] | 0.6812 | 1 | False |
| F3 | ast | ZINB | brier | mid | 4484 | 0.12613 | 0.12607 | +0.00006 | [-0.00021, +0.00034] | [-0.00023, +0.00025] | 0.6537 | 1 | False |
| F3 | ast | ZINB | logloss | mid | 4484 | 0.40991 | 0.40968 | +0.00022 | [-0.00061, +0.00108] | [-0.00061, +0.00085] | 0.6737 | 1 | False |
| F3 | ast | ZINB | brier | ask | 4484 | 0.12613 | 0.12619 | -0.00005 | [-0.00032, +0.00021] | [-0.00033, +0.00015] | 0.3433 | 1 | False |
| F3 | ast | ZINB | logloss | ask | 4484 | 0.40991 | 0.41047 | -0.00057 | [-0.00146, +0.00038] | [-0.00160, +0.00017] | 0.1114 | 0.6377 | False |
| F3 | ast | HURDLE | brier | mid | 4484 | 0.12701 | 0.12607 | +0.00094 | [-0.00001, +0.00185] | [+0.00018, +0.00161] | 0.9745 | 1 | False |
| F3 | ast | HURDLE | logloss | mid | 4484 | 0.41411 | 0.40968 | +0.00443 | [+0.00028, +0.00852] | [+0.00127, +0.00707] | 0.983 | 1 | False |
| F3 | ast | HURDLE | brier | ask | 4484 | 0.12701 | 0.12619 | +0.00083 | [-0.00013, +0.00175] | [+0.00006, +0.00148] | 0.954 | 1 | False |
| F3 | ast | HURDLE | logloss | ask | 4484 | 0.41411 | 0.41047 | +0.00364 | [-0.00055, +0.00765] | [+0.00027, +0.00643] | 0.9535 | 1 | False |
| F3 | tpm | ZINB | brier | mid | 6070 | 0.13381 | 0.13369 | +0.00013 | [-0.00002, +0.00027] | [-0.00000, +0.00027] | 0.9475 | 1 | False |
| F3 | tpm | ZINB | logloss | mid | 6070 | 0.42787 | 0.42743 | +0.00044 | [-0.00008, +0.00098] | [+0.00000, +0.00090] | 0.953 | 1 | False |
| F3 | tpm | ZINB | brier | ask | 6070 | 0.13381 | 0.13380 | +0.00001 | [-0.00013, +0.00016] | [-0.00013, +0.00017] | 0.5737 | 1 | False |
| F3 | tpm | ZINB | logloss | ask | 6070 | 0.42787 | 0.42789 | -0.00002 | [-0.00059, +0.00049] | [-0.00046, +0.00047] | 0.4423 | 1 | False |
| F3 | tpm | HURDLE | brier | mid | 6070 | 0.13738 | 0.13369 | +0.00369 | [+0.00217, +0.00510] | [+0.00271, +0.00476] | 1 | 1 | False |
| F3 | tpm | HURDLE | logloss | mid | 6070 | 0.43977 | 0.42743 | +0.01234 | [+0.00721, +0.01744] | [+0.00938, +0.01581] | 1 | 1 | False |
| F3 | tpm | HURDLE | brier | ask | 6070 | 0.13738 | 0.13380 | +0.00358 | [+0.00217, +0.00498] | [+0.00261, +0.00450] | 1 | 1 | False |
| F3 | tpm | HURDLE | logloss | ask | 6070 | 0.43977 | 0.42789 | +0.01188 | [+0.00675, +0.01686] | [+0.00891, +0.01523] | 1 | 1 | False |

## F3 post-fee taker ROI (real Kalshi asks; exact ceil fee)
| model | scope | n trades | games | dates | hit | avg ask | ROI | CI_gid | CI_date | p_gid | BH q | pass |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ZINB | ALL | 1542 | 89 | 15 | 0.3852 | 0.4069 | -0.0892 | [-0.14195, -0.03981] | [-0.12842, -0.05181] | 0.9995 | 1 | False |
| ZINB | pts | 1430 | 89 | 15 | 0.3664 | 0.3849 | -0.0863 | [-0.14166, -0.03426] | [-0.13110, -0.04323] | 0.9995 | nan | False |
| ZINB | reb | 97 | 55 | 14 | 0.6186 | 0.6968 | -0.1305 | [-0.25247, -0.01643] | [-0.24149, -0.01872] | 0.9895 | nan | False |
| ZINB | ast | 15 | 14 | 8 | 0.6667 | 0.6300 | +0.0381 | [-0.19835, +0.26730] | [-0.17857, +0.27430] | 0.3608 | nan | False |
| ZINB | tpm | 0 | 0 | 0 | NA | NA | NA | NA | NA | NA | NA | False |
| HURDLE | ALL | 4764 | 89 | 15 | 0.4429 | 0.4512 | -0.0486 | [-0.07502, -0.02214] | [-0.06801, -0.03310] | 1 | 1 | False |
| HURDLE | pts | 1504 | 89 | 15 | 0.3438 | 0.3502 | -0.0596 | [-0.11733, +0.00025] | [-0.12200, -0.00936] | 0.9735 | nan | False |
| HURDLE | reb | 460 | 88 | 15 | 0.3870 | 0.4022 | -0.0689 | [-0.15208, +0.00698] | [-0.14477, +0.00961] | 0.9615 | nan | False |
| HURDLE | ast | 944 | 89 | 15 | 0.3962 | 0.4010 | -0.0437 | [-0.10001, +0.01307] | [-0.09191, -0.00067] | 0.929 | nan | False |
| HURDLE | tpm | 1856 | 89 | 15 | 0.5609 | 0.5706 | -0.0414 | [-0.07193, -0.00973] | [-0.06295, -0.02014] | 0.9965 | nan | False |
| ZINB_CREATIVE | ALL | 1554 | 89 | 15 | 0.3874 | 0.4001 | -0.0680 | [-0.11775, -0.01662] | [-0.10952, -0.03257] | 0.9965 | nan | False |
| ZINB_CREATIVE | pts | 1433 | 89 | 15 | 0.3615 | 0.3753 | -0.0758 | [-0.13248, -0.02435] | [-0.12011, -0.03982] | 0.999 | nan | False |
| ZINB_CREATIVE | reb | 98 | 53 | 15 | 0.6837 | 0.6942 | -0.0329 | [-0.16933, +0.09506] | [-0.13916, +0.08690] | 0.6702 | nan | False |
| ZINB_CREATIVE | ast | 23 | 18 | 10 | 0.7391 | 0.6952 | +0.0450 | [-0.14257, +0.20780] | [-0.12302, +0.17618] | 0.2859 | nan | False |
| ZINB_CREATIVE | tpm | 0 | 0 | 0 | NA | NA | NA | NA | NA | NA | NA | False |

## Creative candidate-variable screening (ZINB CREATIVE minus BASE)
| fold | stat | metric | delta | CI_gid | CI_date | p_gid | BH q | beats base |
|---|---|---|---|---|---|---|---|---|
| F1 | pts | brier | -0.00000 | [-0.00006, +0.00005] | [-0.00006, +0.00005] | 0.4183 | 0.5584 | False |
| F1 | pts | logloss | -0.00001 | [-0.00012, +0.00009] | [-0.00012, +0.00010] | 0.4188 | 0.5584 | False |
| F1 | reb | brier | -0.00001 | [-0.00005, +0.00003] | [-0.00005, +0.00003] | 0.3643 | 0.5584 | False |
| F1 | reb | logloss | -0.00002 | [-0.00009, +0.00006] | [-0.00009, +0.00006] | 0.3618 | 0.5584 | False |
| F1 | ast | brier | -0.00002 | [-0.00006, +0.00003] | [-0.00006, +0.00003] | 0.2419 | 0.5584 | False |
| F1 | ast | logloss | -0.00003 | [-0.00012, +0.00006] | [-0.00012, +0.00005] | 0.2489 | 0.5584 | False |
| F1 | tpm | brier | +0.00002 | [-0.00002, +0.00005] | [-0.00002, +0.00005] | 0.8381 | 0.919 | False |
| F1 | tpm | logloss | +0.00004 | [-0.00003, +0.00010] | [-0.00003, +0.00010] | 0.8491 | 0.919 | False |
| F2 | pts | brier | +0.00004 | [-0.00002, +0.00009] | [-0.00002, +0.00010] | 0.919 | 0.919 | False |
| F2 | pts | logloss | +0.00008 | [-0.00003, +0.00018] | [-0.00004, +0.00019] | 0.912 | 0.919 | False |
| F2 | reb | brier | -0.00001 | [-0.00008, +0.00006] | [-0.00008, +0.00006] | 0.3523 | 0.5584 | False |
| F2 | reb | logloss | -0.00003 | [-0.00016, +0.00011] | [-0.00017, +0.00011] | 0.3778 | 0.5584 | False |
| F2 | ast | brier | -0.00007 | [-0.00013, -0.00000] | [-0.00013, -0.00000] | 0.02449 | 0.2939 | False |
| F2 | ast | logloss | -0.00013 | [-0.00027, -0.00001] | [-0.00026, +0.00000] | 0.02099 | 0.2939 | False |
| F2 | tpm | brier | -0.00001 | [-0.00004, +0.00002] | [-0.00004, +0.00003] | 0.3138 | 0.5584 | False |
| F2 | tpm | logloss | -0.00002 | [-0.00008, +0.00005] | [-0.00009, +0.00006] | 0.3038 | 0.5584 | False |
| F3 | pts | brier | -0.00004 | [-0.00010, +0.00002] | [-0.00012, +0.00004] | 0.1404 | 0.5584 | False |
| F3 | pts | logloss | -0.00019 | [-0.00044, +0.00002] | [-0.00047, +0.00006] | 0.04448 | 0.3558 | False |
| F3 | reb | brier | -0.00002 | [-0.00009, +0.00005] | [-0.00009, +0.00004] | 0.2439 | 0.5584 | False |
| F3 | reb | logloss | -0.00007 | [-0.00030, +0.00017] | [-0.00030, +0.00013] | 0.2814 | 0.5584 | False |
| F3 | ast | brier | -0.00004 | [-0.00010, +0.00001] | [-0.00010, +0.00000] | 0.07596 | 0.3646 | False |
| F3 | ast | logloss | -0.00013 | [-0.00032, +0.00005] | [-0.00034, +0.00002] | 0.07496 | 0.3646 | False |
| F3 | tpm | brier | +0.00002 | [-0.00002, +0.00006] | [-0.00001, +0.00005] | 0.8611 | 0.919 | False |
| F3 | tpm | logloss | +0.00004 | [-0.00008, +0.00017] | [-0.00006, +0.00014] | 0.7336 | 0.919 | False |

## F3 tail-rung diagnostics (market mid 0.15-0.35 or 0.75-0.92)
- Secondary family: 32 tests, 32 with n>=2; BH q<=0.05: 0; meeting all beat criteria: 0.
| stat | model | metric | baseline | n | model | base | delta | CI_gid | CI_date | p_gid | BH q | beat |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| pts | ZINB | brier | mid | 3588 | 0.15235 | 0.15023 | +0.00212 | [+0.00096, +0.00330] | [+0.00118, +0.00331] | 1 | 1 | False |
| pts | ZINB | logloss | mid | 3588 | 0.48155 | 0.47407 | +0.00748 | [+0.00327, +0.01188] | [+0.00379, +0.01168] | 1 | 1 | False |
| pts | ZINB | brier | ask | 3588 | 0.15235 | 0.15032 | +0.00203 | [+0.00088, +0.00328] | [+0.00105, +0.00317] | 0.9995 | 1 | False |
| pts | ZINB | logloss | ask | 3588 | 0.48155 | 0.47431 | +0.00725 | [+0.00288, +0.01159] | [+0.00355, +0.01198] | 0.9995 | 1 | False |
| pts | HURDLE | brier | mid | 3588 | 0.15215 | 0.15023 | +0.00191 | [+0.00083, +0.00302] | [+0.00100, +0.00304] | 0.9995 | 1 | False |
| pts | HURDLE | logloss | mid | 3588 | 0.48086 | 0.47407 | +0.00679 | [+0.00272, +0.01097] | [+0.00324, +0.01104] | 1 | 1 | False |
| pts | HURDLE | brier | ask | 3588 | 0.15215 | 0.15032 | +0.00182 | [+0.00070, +0.00290] | [+0.00090, +0.00307] | 1 | 1 | False |
| pts | HURDLE | logloss | ask | 3588 | 0.48086 | 0.47431 | +0.00655 | [+0.00258, +0.01074] | [+0.00306, +0.01087] | 0.9995 | 1 | False |
| reb | ZINB | brier | mid | 3677 | 0.14630 | 0.14628 | +0.00002 | [-0.00028, +0.00033] | [-0.00033, +0.00035] | 0.5292 | 1 | False |
| reb | ZINB | logloss | mid | 3677 | 0.46439 | 0.46431 | +0.00008 | [-0.00102, +0.00126] | [-0.00107, +0.00120] | 0.5492 | 1 | False |
| reb | ZINB | brier | ask | 3677 | 0.14630 | 0.14643 | -0.00012 | [-0.00048, +0.00026] | [-0.00053, +0.00032] | 0.2524 | 1 | False |
| reb | ZINB | logloss | ask | 3677 | 0.46439 | 0.46445 | -0.00006 | [-0.00134, +0.00118] | [-0.00143, +0.00129] | 0.4603 | 1 | False |
| reb | HURDLE | brier | mid | 3677 | 0.14655 | 0.14628 | +0.00027 | [-0.00025, +0.00078] | [-0.00017, +0.00072] | 0.8556 | 1 | False |
| reb | HURDLE | logloss | mid | 3677 | 0.46534 | 0.46431 | +0.00103 | [-0.00077, +0.00284] | [-0.00062, +0.00266] | 0.8691 | 1 | False |
| reb | HURDLE | brier | ask | 3677 | 0.14655 | 0.14643 | +0.00013 | [-0.00039, +0.00070] | [-0.00031, +0.00060] | 0.6787 | 1 | False |
| reb | HURDLE | logloss | ask | 3677 | 0.46534 | 0.46445 | +0.00089 | [-0.00104, +0.00292] | [-0.00090, +0.00258] | 0.8051 | 1 | False |
| ast | ZINB | brier | mid | 2293 | 0.14451 | 0.14445 | +0.00006 | [-0.00024, +0.00036] | [-0.00021, +0.00024] | 0.6532 | 1 | False |
| ast | ZINB | logloss | mid | 2293 | 0.46212 | 0.46192 | +0.00020 | [-0.00078, +0.00120] | [-0.00055, +0.00080] | 0.6542 | 1 | False |
| ast | ZINB | brier | ask | 2293 | 0.14451 | 0.14474 | -0.00023 | [-0.00061, +0.00013] | [-0.00053, +0.00005] | 0.1044 | 1 | False |
| ast | ZINB | logloss | ask | 2293 | 0.46212 | 0.46299 | -0.00087 | [-0.00211, +0.00043] | [-0.00204, +0.00035] | 0.1009 | 1 | False |
| ast | HURDLE | brier | mid | 2293 | 0.14542 | 0.14445 | +0.00097 | [-0.00031, +0.00218] | [+0.00012, +0.00181] | 0.9405 | 1 | False |
| ast | HURDLE | logloss | mid | 2293 | 0.46471 | 0.46192 | +0.00279 | [-0.00111, +0.00690] | [-0.00009, +0.00556] | 0.9185 | 1 | False |
| ast | HURDLE | brier | ask | 2293 | 0.14542 | 0.14474 | +0.00068 | [-0.00055, +0.00192] | [-0.00018, +0.00153] | 0.8596 | 1 | False |
| ast | HURDLE | logloss | ask | 2293 | 0.46471 | 0.46299 | +0.00172 | [-0.00255, +0.00575] | [-0.00122, +0.00462] | 0.8006 | 1 | False |
| tpm | ZINB | brier | mid | 3516 | 0.14904 | 0.14893 | +0.00012 | [-0.00008, +0.00031] | [-0.00007, +0.00031] | 0.8711 | 1 | False |
| tpm | ZINB | logloss | mid | 3516 | 0.47001 | 0.46967 | +0.00034 | [-0.00034, +0.00101] | [-0.00022, +0.00097] | 0.8411 | 1 | False |
| tpm | ZINB | brier | ask | 3516 | 0.14904 | 0.14894 | +0.00011 | [-0.00016, +0.00036] | [-0.00008, +0.00036] | 0.7796 | 1 | False |
| tpm | ZINB | logloss | ask | 3516 | 0.47001 | 0.46961 | +0.00040 | [-0.00051, +0.00129] | [-0.00044, +0.00144] | 0.8146 | 1 | False |
| tpm | HURDLE | brier | mid | 3516 | 0.15298 | 0.14893 | +0.00406 | [+0.00213, +0.00583] | [+0.00273, +0.00533] | 1 | 1 | False |
| tpm | HURDLE | logloss | mid | 3516 | 0.48168 | 0.46967 | +0.01201 | [+0.00635, +0.01751] | [+0.00857, +0.01517] | 1 | 1 | False |
| tpm | HURDLE | brier | ask | 3516 | 0.15298 | 0.14894 | +0.00405 | [+0.00215, +0.00596] | [+0.00280, +0.00525] | 1 | 1 | False |
| tpm | HURDLE | logloss | ask | 3516 | 0.48168 | 0.46961 | +0.01207 | [+0.00643, +0.01750] | [+0.00857, +0.01562] | 1 | 1 | False |

## Ladder inversion diagnostics (P(YES) nonincreasing in line)
| fold | model | featureset | stat | ladders | adjacent pairs | model inversions | model rate | ladders with inversion | market inversions | market rate |
|---|---|---|---|---|---|---|---|---|---|---|
| F1 | HURDLE | BASE | ast | 0 | 0 | 0 | NA | 0 | 0 | NA |
| F1 | HURDLE | BASE | pts | 0 | 0 | 0 | NA | 0 | 0 | NA |
| F1 | HURDLE | BASE | reb | 0 | 0 | 0 | NA | 0 | 0 | NA |
| F1 | HURDLE | BASE | tpm | 0 | 0 | 0 | NA | 0 | 0 | NA |
| F1 | ZINB | BASE | ast | 0 | 0 | 0 | NA | 0 | 0 | NA |
| F1 | ZINB | BASE | pts | 0 | 0 | 0 | NA | 0 | 0 | NA |
| F1 | ZINB | BASE | reb | 0 | 0 | 0 | NA | 0 | 0 | NA |
| F1 | ZINB | BASE | tpm | 0 | 0 | 0 | NA | 0 | 0 | NA |
| F1 | ZINB | CREATIVE | ast | 0 | 0 | 0 | NA | 0 | 0 | NA |
| F1 | ZINB | CREATIVE | pts | 0 | 0 | 0 | NA | 0 | 0 | NA |
| F1 | ZINB | CREATIVE | reb | 0 | 0 | 0 | NA | 0 | 0 | NA |
| F1 | ZINB | CREATIVE | tpm | 0 | 0 | 0 | NA | 0 | 0 | NA |
| F2 | HURDLE | BASE | ast | 0 | 0 | 0 | NA | 0 | 0 | NA |
| F2 | HURDLE | BASE | pts | 0 | 0 | 0 | NA | 0 | 0 | NA |
| F2 | HURDLE | BASE | reb | 0 | 0 | 0 | NA | 0 | 0 | NA |
| F2 | HURDLE | BASE | tpm | 0 | 0 | 0 | NA | 0 | 0 | NA |
| F2 | ZINB | BASE | ast | 0 | 0 | 0 | NA | 0 | 0 | NA |
| F2 | ZINB | BASE | pts | 0 | 0 | 0 | NA | 0 | 0 | NA |
| F2 | ZINB | BASE | reb | 0 | 0 | 0 | NA | 0 | 0 | NA |
| F2 | ZINB | BASE | tpm | 0 | 0 | 0 | NA | 0 | 0 | NA |
| F2 | ZINB | CREATIVE | ast | 0 | 0 | 0 | NA | 0 | 0 | NA |
| F2 | ZINB | CREATIVE | pts | 0 | 0 | 0 | NA | 0 | 0 | NA |
| F2 | ZINB | CREATIVE | reb | 0 | 0 | 0 | NA | 0 | 0 | NA |
| F2 | ZINB | CREATIVE | tpm | 0 | 0 | 0 | NA | 0 | 0 | NA |
| F3 | HURDLE | BASE | ast | 710 | 1224 | 0 | 0.0000 | 0 | 0 | 0.0000 |
| F3 | HURDLE | BASE | pts | 1110 | 1843 | 0 | 0.0000 | 0 | 0 | 0.0000 |
| F3 | HURDLE | BASE | reb | 1128 | 2115 | 0 | 0.0000 | 0 | 0 | 0.0000 |
| F3 | HURDLE | BASE | tpm | 940 | 2022 | 3 | 0.0015 | 3 | 0 | 0.0000 |
| F3 | ZINB | BASE | ast | 710 | 1224 | 0 | 0.0000 | 0 | 0 | 0.0000 |
| F3 | ZINB | BASE | pts | 1110 | 1843 | 0 | 0.0000 | 0 | 0 | 0.0000 |
| F3 | ZINB | BASE | reb | 1128 | 2115 | 0 | 0.0000 | 0 | 0 | 0.0000 |
| F3 | ZINB | BASE | tpm | 940 | 2022 | 0 | 0.0000 | 0 | 0 | 0.0000 |
| F3 | ZINB | CREATIVE | ast | 710 | 1224 | 0 | 0.0000 | 0 | 0 | 0.0000 |
| F3 | ZINB | CREATIVE | pts | 1110 | 1843 | 0 | 0.0000 | 0 | 0 | 0.0000 |
| F3 | ZINB | CREATIVE | reb | 1128 | 2115 | 0 | 0.0000 | 0 | 0 | 0.0000 |
| F3 | ZINB | CREATIVE | tpm | 940 | 2022 | 0 | 0.0000 | 0 | 0 | 0.0000 |

## F3 coverage by series
| series | stat | quoted rows | tickers | ET dates | settled binary rows | ask_valid rows | spread<=0.05 rows |
|---|---|---|---|---|---|---|---|
| KXNBA3PT | tpm | 6070 | 3036 | 15 | 6070 | 6070 | 6070 |
| KXNBAAST | ast | 4484 | 2243 | 15 | 4484 | 4484 | 4484 |
| KXNBAPTS | pts | 6047 | 3025 | 15 | 6047 | 6047 | 6047 |
| KXNBAREB | reb | 6521 | 3262 | 15 | 6521 | 6521 | 6521 |

## Gate cells
| model | stat | deployable_fix_cell | roi_pass | edge_cell |
|---|---|---|---|---|
| ZINB | pts | False | False | False |
| ZINB | reb | False | False | False |
| ZINB | ast | False | False | False |
| ZINB | tpm | False | False | False |
| HURDLE | pts | False | False | False |
| HURDLE | reb | False | False | False |
| HURDLE | ast | False | False | False |
| HURDLE | tpm | False | False | False |

## Why it missed / next hypothesis
- Why it missed: Market-anchored ZINB produced only small main-line improvements (F1 AST and F2 TPM Brier/logloss) that did not survive the full multi-stat/fold/F3 gate; Hurdle-NB2 was generally worse than the fair/mid baselines.
- Why it missed: F3 historical priors do not capture current-season/current-game role and usage; pts and Hurdle tpm were material losers vs Kalshi mid/ask.
- Why it missed: No base model produced positive post-fee F3 taker ROI, and physicality creative candidates did not beat base ZINB after 24-test BH screening.
- Next hypothesis: Add current-season/current-game role, minutes, injury and pace updates (or walk-forward refitting closer to the quote date) and model market-consistent conditional rung ladders; only then revisit fee-adjusted taker selection.

## Limits / not executed
- F3 has no local settled real-ask prop coverage for NBA STL/BLK, NHL SOG, NFL REC/TD; NHL PTS has only 14 ET dates (<15).
- F1/F2 real-vig alt-line consensus is unavailable in fs_parlay_legs (consensus_main is main-line only); synthetic fs_nba_base alt p_implied columns were not used.
- F3 has no NFL prop tickers/settlements; F3 NHL prop coverage is below the 15-date gate; model scoring is NBA props only.
- Tactical PBP table stops at 2025-26 and is unavailable for Dec-2026 transfer; only PBP-derived physicality prior features available across all folds were used as creative candidates.
- No maker-ROI or execution/slippage claim is made; taker ROI uses real Kalshi asks and exact ceil(7*p*(1-p))/100 fees without fill improvement.
- F1/F2 alternative synthetic alt-line diagnostics were not used for any ROI or EDGE claim; no maker fill-conditional ROI claim was made.
- Predictions: `research/freebuff_runs/fbq725_fbq674_c2_covariate_dependent_zinb_hurdle_skewed_low_count_props_preds.csv`; metrics: `research/freebuff_runs/fbq725_fbq674_c2_covariate_dependent_zinb_hurdle_skewed_low_count_props.json`.
