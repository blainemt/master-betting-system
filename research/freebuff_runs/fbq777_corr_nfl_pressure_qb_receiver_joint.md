# FBQ-777: NFL pass-rush pressure and the joint distribution of quarterback passing and receiver yards

Generated: 2026-12-27T06:30:27.494205+00:00 | Verdict: **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

## 1. Objective, hypotheses and strongest counterargument first

- **H1:** Against high-pressure defenses, QB passing yards and the top receiver's receiving yards fall together and their joint lower tail is heavier than constant dependence implies; prior opponent sack/hit pressure proxies drive this. Model: copula on (top receiver receiving-yards over from real-vig consensus_main, QB1 passing-yards over from a causal prior-line binary outcome) with `rho = tanh(a + b*z_opp_pressure)`. Sign expectation `b > 0` (higher pressure -> stronger positive dependence).
- **H2:** Own offensive-line pass-block quality offsets pressure, so the interaction of opponent pressure and own line quality predicts joint outcomes better than either alone. `rho = tanh(a + b1*z_pressure + b2*z_line + b3*z_pressure*z_line)` with `line_quality = -prior_sack_rate_allowed` (higher = better); expect `b1 > 0`, `b3 < 0`.
- **Feature discovery:** invented and walk-forward tested new trench variables from strictly prior PBP: 3rd-down pressure rate, quick-pass rate, neutral-script sack rate, deep-pass rate, sack-rate component, QB-hit-rate component, own QB-hit rate allowed, plus odds_hist receiver line move. Each was tested in a conditional copula and an offset-logistic pair model with BH/Holm correction across every formal cell.
- **Counterargument first (priced-in pressure):** pressure may already be priced into passing props through the closing line. The primary models condition on the real-vig receiver closing marginal, and a direct check tests whether pressure adds marginal information beyond the prop line: {"F1": {"recv_naive_logloss_delta": 0.0027281310337546882, "recv_naive_brier_delta": 0.001370207530615536, "recv_coef": 0.16674605249661165, "qb_naive_logloss_delta": -0.00027444435609547124, "qb_naive_brier_delta": -0.00013454274735527627, "qb_coef": 0.026480039734287503}, "F2": {"recv_naive_logloss_delta": -0.002109826989999175, "recv_naive_brier_delta": -0.0010515293741530929, "recv_coef": 0.15859716260200044, "qb_naive_logloss_delta": 0.00033637343006798215, "qb_naive_brier_delta": 0.00018628500121678493, "qb_coef": 0.02555921265774923}}. F1/F2 did not show a clean marginal edge beyond the receiver closing line; no historical QB-pass prop market exists locally, so the QB leg is a causal prior-line outcome and `B1_MKT` is a hybrid baseline (real-vig receiver marginal x fitted QB marginal), not an executable same-game SGP quote.

## 2. Data audit, split and guardrails

- Real-vig receiver prop panel: raw=6767, valid main-line real-vig=6727 rows, 558 games, 143 ET dates, seasons={2023: 2012, 2024: 2278, 2025: 2437}; date_clean vs ET gameday mismatches=0; Nov 28-29 ET rows excluded=40.
- Pair panel (top WR/TE per team by prior target share x QB1 causal prior-line passing): rows=1108, games=558, ET dates=143, seasons={2023: 345, 2024: 376, 2025: 387}. Zero game overlap and strict chronology asserted in both folds (F1 2023->2024, F2 2023-24->2025).
- PBP 2023-2026: games=1040, valid dropbacks=76842; all pressure/line priors are strictly earlier team games with shrinkage. `translated_main_fair` used=0; real-vig receiver source `consensus_main` with `ask=1/over_decimal`, vig<=0.05. FYI: no historical QB passing-yards prop market exists locally for 2023-2025, so the joint market baseline is a hybrid independent product and no SGP ROI claim is made.
- Guardrails: no synthetic same-game SGP ask/product baseline; archived NFL QB+receiver same-game pair quotes matched=0; no maker ROI claim (shadow_sim NFL rows=0, dates=0, eligible=False); odds_hist.db read-only; F3 Kalshi-mid gate INCONCLUSIVE (quote_time_log NFL player-prop keys=0, kalshi_2026 prop ET dates approx=5 <15, settled y=0).

## 3. Conditional dependence and joint tail descriptive table

| Subset | n | games | P(rec over) | P(qb over) | P(both over) | P(both under) | indep over | indep under | lift over | lift under | phi |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| overall | 1108 | 558 | 0.484 | 0.519 | 0.322 | 0.319 | 0.251 | 0.248 | 1.283 | 1.287 | 0.2850 |
| pressure_low | 554 | 401 | 0.471 | 0.532 | 0.323 | 0.319 | 0.251 | 0.247 | 1.288 | 1.292 | 0.2900 |
| pressure_high | 554 | 401 | 0.496 | 0.505 | 0.321 | 0.319 | 0.251 | 0.249 | 1.281 | 1.283 | 0.2817 |
| pressure_high_line_low | 302 | 266 | 0.490 | 0.536 | 0.331 | 0.305 | 0.263 | 0.236 | 1.260 | 1.289 | 0.2738 |
| pressure_high_line_high | 252 | 214 | 0.504 | 0.468 | 0.310 | 0.337 | 0.236 | 0.264 | 1.312 | 1.279 | 0.2948 |
| pressure_tercile_low | 370 | 307 | 0.462 | 0.519 | 0.305 | 0.324 | 0.240 | 0.259 | 1.273 | 1.253 | 0.2633 |
| pressure_tercile_mid | 369 | 302 | 0.480 | 0.534 | 0.333 | 0.320 | 0.256 | 0.243 | 1.302 | 1.318 | 0.3100 |
| pressure_tercile_high | 369 | 299 | 0.509 | 0.504 | 0.328 | 0.314 | 0.257 | 0.243 | 1.277 | 1.292 | 0.2845 |

## 4. Walk-forward OOS joint loss (delta = baseline loss - model loss; positive = model better)

Metrics: `brier_pair` and `logloss_pair` are on the joint both-over event; `logloss_joint4` is the 4-cell joint distribution log-loss.

| Fold | Model | Comparator | Metric | n | baseline | model | delta | CI gid | CI date | BH q | Holm q | sig BH |
|---|---|---|---|---:|---:|---:|---:|---|---|---:|---:|---|
| F1 | CONST_G | B1_MKT | brier_pair | 376 | 0.22856 | 0.22428 | +0.00428 | [-0.00484, +0.01295] | [-0.00450, +0.01330] | 0.559 | 1.000 | False |
| F1 | CONST_G | B1_MKT | logloss_pair | 376 | 0.64966 | 0.64005 | +0.00960 | [-0.01161, +0.02927] | [-0.01027, +0.03022] | 0.559 | 1.000 | False |
| F1 | CONST_G | B1_MKT | logloss_joint4 | 376 | 1.35410 | 1.32222 | +0.03188 | [-0.00674, +0.06796] | [+0.00649, +0.06253] | 0.383 | 1.000 | False |
| F1 | CONST_T | B1_MKT | brier_pair | 376 | 0.22856 | 0.22426 | +0.00430 | [-0.00482, +0.01292] | [-0.00436, +0.01318] | 0.559 | 1.000 | False |
| F1 | CONST_T | B1_MKT | logloss_pair | 376 | 0.64966 | 0.64001 | +0.00965 | [-0.01148, +0.02946] | [-0.01030, +0.03030] | 0.559 | 1.000 | False |
| F1 | CONST_T | B1_MKT | logloss_joint4 | 376 | 1.35410 | 1.32217 | +0.03194 | [-0.00668, +0.06818] | [+0.00630, +0.06260] | 0.383 | 1.000 | False |
| F1 | COND_P_G | B1_MKT | brier_pair | 376 | 0.22856 | 0.22467 | +0.00389 | [-0.00488, +0.01234] | [-0.00487, +0.01282] | 0.573 | 1.000 | False |
| F1 | COND_P_G | B1_MKT | logloss_pair | 376 | 0.64966 | 0.64081 | +0.00884 | [-0.01202, +0.02824] | [-0.01104, +0.02956] | 0.576 | 1.000 | False |
| F1 | COND_P_G | B1_MKT | logloss_joint4 | 376 | 1.35410 | 1.32226 | +0.03184 | [-0.00675, +0.06887] | [+0.00608, +0.06164] | 0.383 | 1.000 | False |
| F1 | COND_P_T | B1_MKT | brier_pair | 376 | 0.22856 | 0.22465 | +0.00391 | [-0.00486, +0.01242] | [-0.00481, +0.01279] | 0.573 | 1.000 | False |
| F1 | COND_P_T | B1_MKT | logloss_pair | 376 | 0.64966 | 0.64077 | +0.00889 | [-0.01198, +0.02817] | [-0.01092, +0.02964] | 0.576 | 1.000 | False |
| F1 | COND_P_T | B1_MKT | logloss_joint4 | 376 | 1.35410 | 1.32218 | +0.03192 | [-0.00661, +0.06875] | [+0.00619, +0.06189] | 0.383 | 1.000 | False |
| F1 | COND_PL_G | B1_MKT | brier_pair | 376 | 0.22856 | 0.22424 | +0.00432 | [-0.00480, +0.01305] | [-0.00458, +0.01370] | 0.559 | 1.000 | False |
| F1 | COND_PL_G | B1_MKT | logloss_pair | 376 | 0.64966 | 0.63987 | +0.00979 | [-0.01111, +0.02924] | [-0.01044, +0.03133] | 0.559 | 1.000 | False |
| F1 | COND_PL_G | B1_MKT | logloss_joint4 | 376 | 1.35410 | 1.32294 | +0.03116 | [-0.00767, +0.06805] | [+0.00484, +0.06111] | 0.389 | 1.000 | False |
| F1 | COND_PL_T | B1_MKT | brier_pair | 376 | 0.22856 | 0.22423 | +0.00433 | [-0.00476, +0.01304] | [-0.00442, +0.01367] | 0.559 | 1.000 | False |
| F1 | COND_PL_T | B1_MKT | logloss_pair | 376 | 0.64966 | 0.63984 | +0.00982 | [-0.01110, +0.02913] | [-0.01026, +0.03127] | 0.559 | 1.000 | False |
| F1 | COND_PL_T | B1_MKT | logloss_joint4 | 376 | 1.35410 | 1.32283 | +0.03127 | [-0.00776, +0.06800] | [+0.00502, +0.06126] | 0.389 | 1.000 | False |
| F1 | CONST_T_FIT | B1_MKT | brier_pair | 376 | 0.22856 | 0.22640 | +0.00216 | [-0.00735, +0.01112] | [-0.00766, +0.01165] | 0.748 | 1.000 | False |
| F1 | CONST_T_FIT | B1_MKT | logloss_pair | 376 | 0.64966 | 0.64445 | +0.00522 | [-0.01728, +0.02588] | [-0.01724, +0.02690] | 0.731 | 1.000 | False |
| F1 | CONST_T_FIT | B1_MKT | logloss_joint4 | 376 | 1.35410 | 1.33225 | +0.02530 | [-0.01902, +0.07079] | [-0.00883, +0.06506] | 0.559 | 1.000 | False |
| F1 | COND_P_T_FIT | B1_MKT | brier_pair | 376 | 0.22856 | 0.22684 | +0.00173 | [-0.00799, +0.01076] | [-0.00827, +0.01115] | 0.775 | 1.000 | False |
| F1 | COND_P_T_FIT | B1_MKT | logloss_pair | 376 | 0.64966 | 0.64534 | +0.00434 | [-0.01826, +0.02522] | [-0.01825, +0.02590] | 0.765 | 1.000 | False |
| F1 | COND_P_T_FIT | B1_MKT | logloss_joint4 | 376 | 1.35410 | 1.33202 | +0.02243 | [-0.02288, +0.06892] | [-0.01224, +0.06180] | 0.559 | 1.000 | False |
| F1 | COND_PL_T_FIT | B1_MKT | brier_pair | 376 | 0.22856 | 0.22623 | +0.00230 | [-0.00751, +0.01147] | [-0.00771, +0.01225] | 0.731 | 1.000 | False |
| F1 | COND_PL_T_FIT | B1_MKT | logloss_pair | 376 | 0.64966 | 0.64401 | +0.00558 | [-0.01737, +0.02676] | [-0.01692, +0.02828] | 0.731 | 1.000 | False |
| F1 | COND_PL_T_FIT | B1_MKT | logloss_joint4 | 376 | 1.35410 | 1.33342 | +0.02116 | [-0.02577, +0.06876] | [-0.01584, +0.06387] | 0.559 | 1.000 | False |
| F1 | COND_P_G | CONST_G | brier_pair | 376 | 0.22428 | 0.22467 | -0.00039 | [-0.00123, +0.00053] | [-0.00115, +0.00040] | 1.000 | 1.000 | False |
| F1 | COND_P_G | CONST_G | logloss_pair | 376 | 0.64005 | 0.64081 | -0.00076 | [-0.00258, +0.00125] | [-0.00236, +0.00098] | 1.000 | 1.000 | False |
| F1 | COND_P_G | CONST_G | logloss_joint4 | 376 | 1.32222 | 1.32226 | -0.00004 | [-0.00426, +0.00454] | [-0.00408, +0.00375] | 0.912 | 1.000 | False |
| F1 | COND_P_T | CONST_T | brier_pair | 376 | 0.22426 | 0.22465 | -0.00039 | [-0.00122, +0.00053] | [-0.00113, +0.00040] | 1.000 | 1.000 | False |
| F1 | COND_P_T | CONST_T | logloss_pair | 376 | 0.64001 | 0.64077 | -0.00076 | [-0.00257, +0.00124] | [-0.00235, +0.00098] | 1.000 | 1.000 | False |
| F1 | COND_P_T | CONST_T | logloss_joint4 | 376 | 1.32217 | 1.32218 | -0.00002 | [-0.00416, +0.00450] | [-0.00388, +0.00370] | 0.912 | 1.000 | False |
| F1 | COND_PL_G | CONST_G | brier_pair | 376 | 0.22428 | 0.22424 | +0.00004 | [-0.00110, +0.00125] | [-0.00102, +0.00111] | 0.846 | 1.000 | False |
| F1 | COND_PL_G | CONST_G | logloss_pair | 376 | 0.64005 | 0.63987 | +0.00018 | [-0.00232, +0.00284] | [-0.00210, +0.00251] | 0.806 | 1.000 | False |
| F1 | COND_PL_G | CONST_G | logloss_joint4 | 376 | 1.32222 | 1.32294 | -0.00072 | [-0.00693, +0.00541] | [-0.00592, +0.00512] | 0.964 | 1.000 | False |
| F1 | COND_PL_T | CONST_T | brier_pair | 376 | 0.22426 | 0.22423 | +0.00003 | [-0.00111, +0.00124] | [-0.00102, +0.00112] | 0.846 | 1.000 | False |
| F1 | COND_PL_T | CONST_T | logloss_pair | 376 | 0.64001 | 0.63984 | +0.00017 | [-0.00235, +0.00284] | [-0.00212, +0.00250] | 0.806 | 1.000 | False |
| F1 | COND_PL_T | CONST_T | logloss_joint4 | 376 | 1.32217 | 1.32283 | -0.00067 | [-0.00688, +0.00546] | [-0.00582, +0.00522] | 0.964 | 1.000 | False |
| F1 | COND_P_T_FIT | CONST_T_FIT | brier_pair | 376 | 0.22640 | 0.22684 | -0.00044 | [-0.00123, +0.00043] | [-0.00116, +0.00031] | 1.000 | 1.000 | False |
| F1 | COND_P_T_FIT | CONST_T_FIT | logloss_pair | 376 | 0.64445 | 0.64534 | -0.00089 | [-0.00259, +0.00101] | [-0.00240, +0.00073] | 1.000 | 1.000 | False |
| F1 | COND_P_T_FIT | CONST_T_FIT | logloss_joint4 | 376 | 1.33225 | 1.33202 | +0.00022 | [-0.00373, +0.00472] | [-0.00358, +0.00382] | 0.846 | 1.000 | False |
| F1 | COND_PL_T_FIT | CONST_T_FIT | brier_pair | 376 | 0.22640 | 0.22623 | +0.00017 | [-0.00119, +0.00154] | [-0.00114, +0.00147] | 0.756 | 1.000 | False |
| F1 | COND_PL_T_FIT | CONST_T_FIT | logloss_pair | 376 | 0.64445 | 0.64401 | +0.00043 | [-0.00244, +0.00336] | [-0.00247, +0.00329] | 0.748 | 1.000 | False |
| F1 | COND_PL_T_FIT | CONST_T_FIT | logloss_joint4 | 376 | 1.33225 | 1.33342 | -0.00118 | [-0.00808, +0.00597] | [-0.00678, +0.00518] | 1.000 | 1.000 | False |
| F1 | CONST_T_FIT | IND_FIT | brier_pair | 376 | 0.22924 | 0.22640 | +0.00283 | [-0.00602, +0.01112] | [-0.00569, +0.01163] | 0.643 | 1.000 | False |
| F1 | CONST_T_FIT | IND_FIT | logloss_pair | 376 | 0.65130 | 0.64445 | +0.00685 | [-0.01370, +0.02629] | [-0.01267, +0.02698] | 0.631 | 1.000 | False |
| F1 | CONST_T_FIT | IND_FIT | logloss_joint4 | 376 | 1.36449 | 1.33225 | +0.03225 | [-0.00671, +0.06819] | [+0.00544, +0.06426] | 0.383 | 1.000 | False |
| F1 | COND_P_T_FIT | IND_FIT | brier_pair | 376 | 0.22924 | 0.22684 | +0.00240 | [-0.00632, +0.01096] | [-0.00604, +0.01120] | 0.676 | 1.000 | False |
| F1 | COND_P_T_FIT | IND_FIT | logloss_pair | 376 | 0.65130 | 0.64534 | +0.00596 | [-0.01408, +0.02515] | [-0.01343, +0.02620] | 0.670 | 1.000 | False |
| F1 | COND_P_T_FIT | IND_FIT | logloss_joint4 | 376 | 1.36449 | 1.33202 | +0.03247 | [-0.00682, +0.06866] | [+0.00566, +0.06389] | 0.383 | 1.000 | False |
| F1 | COND_PL_T_FIT | IND_FIT | brier_pair | 376 | 0.22924 | 0.22623 | +0.00300 | [-0.00591, +0.01158] | [-0.00565, +0.01250] | 0.637 | 1.000 | False |
| F1 | COND_PL_T_FIT | IND_FIT | logloss_pair | 376 | 0.65130 | 0.64401 | +0.00729 | [-0.01352, +0.02724] | [-0.01207, +0.02932] | 0.628 | 1.000 | False |
| F1 | COND_PL_T_FIT | IND_FIT | logloss_joint4 | 376 | 1.36449 | 1.33342 | +0.03107 | [-0.00781, +0.06696] | [+0.00380, +0.06318] | 0.389 | 1.000 | False |
| F1 | CAND_DEP_opp_pressure_3rd_prior | B1_MKT | brier_pair | 376 | 0.22856 | 0.22431 | +0.00425 | [-0.00472, +0.01247] | [-0.00413, +0.01306] | 0.559 | 1.000 | False |
| F1 | CAND_DEP_opp_pressure_3rd_prior | B1_MKT | logloss_pair | 376 | 0.64966 | 0.64006 | +0.00959 | [-0.01121, +0.02930] | [-0.00963, +0.02986] | 0.559 | 1.000 | False |
| F1 | CAND_DEP_opp_pressure_3rd_prior | B1_MKT | logloss_joint4 | 376 | 1.35410 | 1.32050 | +0.03361 | [-0.00430, +0.06910] | [+0.00820, +0.06404] | 0.383 | 1.000 | False |
| F1 | CAND_DEP_opp_pressure_3rd_prior | CONST_T | brier_pair | 376 | 0.22426 | 0.22431 | -0.00005 | [-0.00047, +0.00039] | [-0.00050, +0.00044] | 0.963 | 1.000 | False |
| F1 | CAND_DEP_opp_pressure_3rd_prior | CONST_T | logloss_pair | 376 | 0.64001 | 0.64006 | -0.00006 | [-0.00097, +0.00090] | [-0.00102, +0.00100] | 0.945 | 1.000 | False |
| F1 | CAND_DEP_opp_pressure_3rd_prior | CONST_T | logloss_joint4 | 376 | 1.32217 | 1.32050 | +0.00167 | [-0.00045, +0.00394] | [-0.00054, +0.00393] | 0.391 | 1.000 | False |
| F1 | CAND_DEP_own_quick_pass_rate_prior | B1_MKT | brier_pair | 376 | 0.22856 | 0.22445 | +0.00411 | [-0.00490, +0.01264] | [-0.00449, +0.01287] | 0.559 | 1.000 | False |
| F1 | CAND_DEP_own_quick_pass_rate_prior | B1_MKT | logloss_pair | 376 | 0.64966 | 0.64042 | +0.00923 | [-0.01167, +0.02914] | [-0.01080, +0.02961] | 0.559 | 1.000 | False |
| F1 | CAND_DEP_own_quick_pass_rate_prior | B1_MKT | logloss_joint4 | 376 | 1.35410 | 1.32242 | +0.03168 | [-0.00653, +0.06750] | [+0.00622, +0.06202] | 0.383 | 1.000 | False |
| F1 | CAND_DEP_own_quick_pass_rate_prior | CONST_T | brier_pair | 376 | 0.22426 | 0.22445 | -0.00019 | [-0.00035, -0.00003] | [-0.00036, -0.00004] | 1.000 | 1.000 | False |
| F1 | CAND_DEP_own_quick_pass_rate_prior | CONST_T | logloss_pair | 376 | 0.64001 | 0.64042 | -0.00042 | [-0.00077, -0.00007] | [-0.00079, -0.00008] | 1.000 | 1.000 | False |
| F1 | CAND_DEP_own_quick_pass_rate_prior | CONST_T | logloss_joint4 | 376 | 1.32217 | 1.32242 | -0.00025 | [-0.00095, +0.00047] | [-0.00086, +0.00029] | 1.000 | 1.000 | False |
| F2 | CONST_G | B1_MKT | brier_pair | 387 | 0.18936 | 0.19820 | -0.00884 | [-0.01473, -0.00221] | [-0.01385, -0.00298] | 1.000 | 1.000 | False |
| F2 | CONST_G | B1_MKT | logloss_pair | 387 | 0.56478 | 0.58566 | -0.02088 | [-0.03504, -0.00452] | [-0.03275, -0.00689] | 1.000 | 1.000 | False |
| F2 | CONST_G | B1_MKT | logloss_joint4 | 387 | 1.35558 | 1.32576 | +0.02982 | [-0.00078, +0.06020] | [-0.00402, +0.06047] | 0.383 | 1.000 | False |
| F2 | CONST_T | B1_MKT | brier_pair | 387 | 0.18936 | 0.19823 | -0.00887 | [-0.01471, -0.00224] | [-0.01389, -0.00300] | 1.000 | 1.000 | False |
| F2 | CONST_T | B1_MKT | logloss_pair | 387 | 0.56478 | 0.58572 | -0.02094 | [-0.03504, -0.00467] | [-0.03285, -0.00700] | 1.000 | 1.000 | False |
| F2 | CONST_T | B1_MKT | logloss_joint4 | 387 | 1.35558 | 1.32604 | +0.02953 | [-0.00059, +0.05978] | [-0.00424, +0.06010] | 0.383 | 1.000 | False |
| F2 | COND_P_G | B1_MKT | brier_pair | 387 | 0.18936 | 0.19847 | -0.00910 | [-0.01527, -0.00215] | [-0.01430, -0.00315] | 1.000 | 1.000 | False |
| F2 | COND_P_G | B1_MKT | logloss_pair | 387 | 0.56478 | 0.58610 | -0.02132 | [-0.03601, -0.00436] | [-0.03368, -0.00715] | 1.000 | 1.000 | False |
| F2 | COND_P_G | B1_MKT | logloss_joint4 | 387 | 1.35558 | 1.32681 | +0.02877 | [-0.00141, +0.05946] | [-0.00556, +0.05981] | 0.383 | 1.000 | False |
| F2 | COND_P_T | B1_MKT | brier_pair | 387 | 0.18936 | 0.19852 | -0.00915 | [-0.01535, -0.00219] | [-0.01439, -0.00317] | 1.000 | 1.000 | False |
| F2 | COND_P_T | B1_MKT | logloss_pair | 387 | 0.56478 | 0.58621 | -0.02142 | [-0.03603, -0.00445] | [-0.03403, -0.00723] | 1.000 | 1.000 | False |
| F2 | COND_P_T | B1_MKT | logloss_joint4 | 387 | 1.35558 | 1.32716 | +0.02842 | [-0.00181, +0.05940] | [-0.00615, +0.05961] | 0.383 | 1.000 | False |
| F2 | COND_PL_G | B1_MKT | brier_pair | 387 | 0.18936 | 0.19856 | -0.00920 | [-0.01527, -0.00230] | [-0.01430, -0.00348] | 1.000 | 1.000 | False |
| F2 | COND_PL_G | B1_MKT | logloss_pair | 387 | 0.56478 | 0.58629 | -0.02150 | [-0.03583, -0.00513] | [-0.03333, -0.00821] | 1.000 | 1.000 | False |
| F2 | COND_PL_G | B1_MKT | logloss_joint4 | 387 | 1.35558 | 1.32610 | +0.02947 | [-0.00094, +0.06030] | [-0.00426, +0.06009] | 0.383 | 1.000 | False |
| F2 | COND_PL_T | B1_MKT | brier_pair | 387 | 0.18936 | 0.19863 | -0.00927 | [-0.01533, -0.00238] | [-0.01436, -0.00357] | 1.000 | 1.000 | False |
| F2 | COND_PL_T | B1_MKT | logloss_pair | 387 | 0.56478 | 0.58642 | -0.02164 | [-0.03592, -0.00522] | [-0.03347, -0.00830] | 1.000 | 1.000 | False |
| F2 | COND_PL_T | B1_MKT | logloss_joint4 | 387 | 1.35558 | 1.32647 | +0.02911 | [-0.00142, +0.05985] | [-0.00495, +0.05991] | 0.383 | 1.000 | False |
| F2 | CONST_T_FIT | B1_MKT | brier_pair | 387 | 0.18936 | 0.19849 | -0.00903 | [-0.01542, -0.00194] | [-0.01493, -0.00312] | 1.000 | 1.000 | False |
| F2 | CONST_T_FIT | B1_MKT | logloss_pair | 387 | 0.56478 | 0.58623 | -0.02126 | [-0.03590, -0.00429] | [-0.03481, -0.00754] | 1.000 | 1.000 | False |
| F2 | CONST_T_FIT | B1_MKT | logloss_joint4 | 387 | 1.35558 | 1.32869 | +0.01835 | [-0.01800, +0.05471] | [-0.01909, +0.05299] | 0.559 | 1.000 | False |
| F2 | COND_P_T_FIT | B1_MKT | brier_pair | 387 | 0.18936 | 0.19876 | -0.00931 | [-0.01581, -0.00209] | [-0.01540, -0.00315] | 1.000 | 1.000 | False |
| F2 | COND_P_T_FIT | B1_MKT | logloss_pair | 387 | 0.56478 | 0.58668 | -0.02171 | [-0.03672, -0.00434] | [-0.03579, -0.00732] | 1.000 | 1.000 | False |
| F2 | COND_P_T_FIT | B1_MKT | logloss_joint4 | 387 | 1.35558 | 1.32974 | +0.01624 | [-0.02165, +0.05323] | [-0.02220, +0.05091] | 0.573 | 1.000 | False |
| F2 | COND_PL_T_FIT | B1_MKT | brier_pair | 387 | 0.18936 | 0.19885 | -0.00940 | [-0.01590, -0.00232] | [-0.01542, -0.00356] | 1.000 | 1.000 | False |
| F2 | COND_PL_T_FIT | B1_MKT | logloss_pair | 387 | 0.56478 | 0.58684 | -0.02189 | [-0.03674, -0.00489] | [-0.03583, -0.00806] | 1.000 | 1.000 | False |
| F2 | COND_PL_T_FIT | B1_MKT | logloss_joint4 | 387 | 1.35558 | 1.32896 | +0.01424 | [-0.02623, +0.05371] | [-0.02430, +0.05137] | 0.611 | 1.000 | False |
| F2 | COND_P_G | CONST_G | brier_pair | 387 | 0.19820 | 0.19847 | -0.00027 | [-0.00082, +0.00035] | [-0.00080, +0.00029] | 1.000 | 1.000 | False |
| F2 | COND_P_G | CONST_G | logloss_pair | 387 | 0.58566 | 0.58610 | -0.00044 | [-0.00169, +0.00094] | [-0.00165, +0.00080] | 1.000 | 1.000 | False |
| F2 | COND_P_G | CONST_G | logloss_joint4 | 387 | 1.32576 | 1.32681 | -0.00105 | [-0.00415, +0.00228] | [-0.00435, +0.00191] | 1.000 | 1.000 | False |
| F2 | COND_P_T | CONST_T | brier_pair | 387 | 0.19823 | 0.19852 | -0.00029 | [-0.00087, +0.00036] | [-0.00085, +0.00029] | 1.000 | 1.000 | False |
| F2 | COND_P_T | CONST_T | logloss_pair | 387 | 0.58572 | 0.58621 | -0.00049 | [-0.00180, +0.00096] | [-0.00175, +0.00081] | 1.000 | 1.000 | False |
| F2 | COND_P_T | CONST_T | logloss_joint4 | 387 | 1.32604 | 1.32716 | -0.00112 | [-0.00433, +0.00238] | [-0.00458, +0.00196] | 1.000 | 1.000 | False |
| F2 | COND_PL_G | CONST_G | brier_pair | 387 | 0.19820 | 0.19856 | -0.00036 | [-0.00102, +0.00029] | [-0.00084, +0.00021] | 1.000 | 1.000 | False |
| F2 | COND_PL_G | CONST_G | logloss_pair | 387 | 0.58566 | 0.58629 | -0.00062 | [-0.00212, +0.00079] | [-0.00173, +0.00063] | 1.000 | 1.000 | False |
| F2 | COND_PL_G | CONST_G | logloss_joint4 | 387 | 1.32576 | 1.32610 | -0.00034 | [-0.00421, +0.00338] | [-0.00435, +0.00387] | 0.963 | 1.000 | False |
| F2 | COND_PL_T | CONST_T | brier_pair | 387 | 0.19823 | 0.19863 | -0.00040 | [-0.00109, +0.00026] | [-0.00089, +0.00019] | 1.000 | 1.000 | False |
| F2 | COND_PL_T | CONST_T | logloss_pair | 387 | 0.58572 | 0.58642 | -0.00070 | [-0.00226, +0.00078] | [-0.00183, +0.00061] | 1.000 | 1.000 | False |
| F2 | COND_PL_T | CONST_T | logloss_joint4 | 387 | 1.32604 | 1.32647 | -0.00042 | [-0.00441, +0.00348] | [-0.00460, +0.00401] | 0.964 | 1.000 | False |
| F2 | COND_P_T_FIT | CONST_T_FIT | brier_pair | 387 | 0.19849 | 0.19876 | -0.00027 | [-0.00085, +0.00035] | [-0.00082, +0.00028] | 1.000 | 1.000 | False |
| F2 | COND_P_T_FIT | CONST_T_FIT | logloss_pair | 387 | 0.58623 | 0.58668 | -0.00045 | [-0.00173, +0.00094] | [-0.00166, +0.00079] | 1.000 | 1.000 | False |
| F2 | COND_P_T_FIT | CONST_T_FIT | logloss_joint4 | 387 | 1.32869 | 1.32974 | -0.00105 | [-0.00410, +0.00232] | [-0.00430, +0.00193] | 1.000 | 1.000 | False |
| F2 | COND_PL_T_FIT | CONST_T_FIT | brier_pair | 387 | 0.19849 | 0.19885 | -0.00036 | [-0.00104, +0.00031] | [-0.00084, +0.00019] | 1.000 | 1.000 | False |
| F2 | COND_PL_T_FIT | CONST_T_FIT | logloss_pair | 387 | 0.58623 | 0.58684 | -0.00061 | [-0.00214, +0.00083] | [-0.00171, +0.00065] | 1.000 | 1.000 | False |
| F2 | COND_PL_T_FIT | CONST_T_FIT | logloss_joint4 | 387 | 1.32869 | 1.32896 | -0.00027 | [-0.00415, +0.00370] | [-0.00418, +0.00382] | 0.953 | 1.000 | False |
| F2 | CONST_T_FIT | IND_FIT | brier_pair | 387 | 0.18899 | 0.19849 | -0.00949 | [-0.01547, -0.00285] | [-0.01450, -0.00364] | 1.000 | 1.000 | False |
| F2 | CONST_T_FIT | IND_FIT | logloss_pair | 387 | 0.56396 | 0.58623 | -0.02227 | [-0.03657, -0.00599] | [-0.03452, -0.00796] | 1.000 | 1.000 | False |
| F2 | CONST_T_FIT | IND_FIT | logloss_joint4 | 387 | 1.35719 | 1.32869 | +0.02850 | [-0.00298, +0.05970] | [-0.00631, +0.05945] | 0.383 | 1.000 | False |
| F2 | COND_P_T_FIT | IND_FIT | brier_pair | 387 | 0.18899 | 0.19876 | -0.00977 | [-0.01587, -0.00293] | [-0.01505, -0.00356] | 1.000 | 1.000 | False |
| F2 | COND_P_T_FIT | IND_FIT | logloss_pair | 387 | 0.56396 | 0.58668 | -0.02271 | [-0.03775, -0.00591] | [-0.03532, -0.00818] | 1.000 | 1.000 | False |
| F2 | COND_P_T_FIT | IND_FIT | logloss_joint4 | 387 | 1.35719 | 1.32974 | +0.02746 | [-0.00367, +0.05887] | [-0.00753, +0.05947] | 0.383 | 1.000 | False |
| F2 | COND_PL_T_FIT | IND_FIT | brier_pair | 387 | 0.18899 | 0.19885 | -0.00986 | [-0.01597, -0.00306] | [-0.01489, -0.00405] | 1.000 | 1.000 | False |
| F2 | COND_PL_T_FIT | IND_FIT | logloss_pair | 387 | 0.56396 | 0.58684 | -0.02288 | [-0.03754, -0.00632] | [-0.03517, -0.00914] | 1.000 | 1.000 | False |
| F2 | COND_PL_T_FIT | IND_FIT | logloss_joint4 | 387 | 1.35719 | 1.32896 | +0.02823 | [-0.00364, +0.05973] | [-0.00690, +0.05873] | 0.383 | 1.000 | False |
| F2 | CAND_DEP_opp_pressure_3rd_prior | B1_MKT | brier_pair | 387 | 0.18936 | 0.19811 | -0.00875 | [-0.01475, -0.00190] | [-0.01384, -0.00282] | 1.000 | 1.000 | False |
| F2 | CAND_DEP_opp_pressure_3rd_prior | B1_MKT | logloss_pair | 387 | 0.56478 | 0.58520 | -0.02041 | [-0.03430, -0.00358] | [-0.03272, -0.00626] | 1.000 | 1.000 | False |
| F2 | CAND_DEP_opp_pressure_3rd_prior | B1_MKT | logloss_joint4 | 387 | 1.35558 | 1.32704 | +0.02854 | [-0.00050, +0.05868] | [-0.00428, +0.05864] | 0.383 | 1.000 | False |
| F2 | CAND_DEP_opp_pressure_3rd_prior | CONST_T | brier_pair | 387 | 0.19823 | 0.19811 | +0.00012 | [-0.00077, +0.00095] | [-0.00070, +0.00091] | 0.780 | 1.000 | False |
| F2 | CAND_DEP_opp_pressure_3rd_prior | CONST_T | logloss_pair | 387 | 0.58572 | 0.58520 | +0.00052 | [-0.00149, +0.00239] | [-0.00129, +0.00223] | 0.670 | 1.000 | False |
| F2 | CAND_DEP_opp_pressure_3rd_prior | CONST_T | logloss_joint4 | 387 | 1.32604 | 1.32704 | -0.00100 | [-0.00525, +0.00343] | [-0.00489, +0.00301] | 1.000 | 1.000 | False |
| F2 | CAND_DEP_own_quick_pass_rate_prior | B1_MKT | brier_pair | 387 | 0.18936 | 0.19806 | -0.00870 | [-0.01469, -0.00174] | [-0.01381, -0.00268] | 1.000 | 1.000 | False |
| F2 | CAND_DEP_own_quick_pass_rate_prior | B1_MKT | logloss_pair | 387 | 0.56478 | 0.58536 | -0.02057 | [-0.03474, -0.00411] | [-0.03260, -0.00631] | 1.000 | 1.000 | False |
| F2 | CAND_DEP_own_quick_pass_rate_prior | B1_MKT | logloss_joint4 | 387 | 1.35558 | 1.32465 | +0.03092 | [+0.00040, +0.06113] | [-0.00287, +0.06173] | 0.383 | 1.000 | False |
| F2 | CAND_DEP_own_quick_pass_rate_prior | CONST_T | brier_pair | 387 | 0.19823 | 0.19806 | +0.00017 | [-0.00014, +0.00051] | [-0.00015, +0.00044] | 0.559 | 1.000 | False |
| F2 | CAND_DEP_own_quick_pass_rate_prior | CONST_T | logloss_pair | 387 | 0.58572 | 0.58536 | +0.00037 | [-0.00031, +0.00111] | [-0.00031, +0.00099] | 0.559 | 1.000 | False |
| F2 | CAND_DEP_own_quick_pass_rate_prior | CONST_T | logloss_joint4 | 387 | 1.32604 | 1.32465 | +0.00139 | [-0.00010, +0.00293] | [-0.00000, +0.00264] | 0.383 | 1.000 | False |

## 5. Primary hypothesis checks and mechanism signs

- H1 vs B1_MKT: {"brier_pair": {"F1": false, "F2": false, "both": false}, "logloss_pair": {"F1": false, "F2": false, "both": false}, "logloss_joint4": {"F1": false, "F2": false, "both": false}, "any_metric_both": false}; H1 vs CONST_T: {"brier_pair": {"F1": false, "F2": false, "both": false}, "logloss_pair": {"F1": false, "F2": false, "both": false}, "logloss_joint4": {"F1": false, "F2": false, "both": false}, "any_metric_both": false}; H1 FIT vs CONST_T_FIT: {"brier_pair": {"F1": false, "F2": false, "both": false}, "logloss_pair": {"F1": false, "F2": false, "both": false}, "logloss_joint4": {"F1": false, "F2": false, "both": false}, "any_metric_both": false}
- H2 vs CONST_T: {"brier_pair": {"F1": false, "F2": false, "both": false}, "logloss_pair": {"F1": false, "F2": false, "both": false}, "logloss_joint4": {"F1": false, "F2": false, "both": false}, "any_metric_both": false}; H2 vs B1_MKT: {"brier_pair": {"F1": false, "F2": false, "both": false}, "logloss_pair": {"F1": false, "F2": false, "both": false}, "logloss_joint4": {"F1": false, "F2": false, "both": false}, "any_metric_both": false}; H2 FIT vs CONST_T_FIT: {"brier_pair": {"F1": false, "F2": false, "both": false}, "logloss_pair": {"F1": false, "F2": false, "both": false}, "logloss_joint4": {"F1": false, "F2": false, "both": false}, "any_metric_both": false}
- Fitted concentration/dependence coefficients: {"H1_pressure_coef_COND_P_T": {"F1": -0.07470656163080301, "F2": -0.0568325188252283, "expect": ">0"}, "H2_pressure_coef_COND_PL_T": {"F1": -0.07318952118637732, "F2": -0.05665846086412245, "expect": ">0"}, "H2_interaction_coef_COND_PL_T": {"F1": -0.017827740764733202, "F2": -0.0036421267287757818, "expect": "<0"}}; sign_ok_h1=False, sign_ok_h2=False
- New trench/candidate walk-forward results: formal_cells=236, positive BH q<=0.05=0, positive Holm q<=0.05=0. Top cells: [{"fold": "F1", "panel": "PRESSURE_QB_WR", "model": "CAND_DEP_opp_hit_rate_prior", "comparator": "B1_MKT", "metric": "logloss_joint4", "n": 376, "effect": 0.033745470494901494, "delta_gid": 0.033745470494901494, "ci95_gid": [-0.00233346792139094, 0.06783671948832848], "p_gid": 0.03196803196803197, "delta_date_et": 0.033745470494901494, "ci95_date_et": [0.009789726467828323, 0.0627714476271253], "p_date_et": 0.004995004995004995, "q_bh": 0.38311688311688313, "q_holm": 1.0, "positive_sig_bh": false, "positive_sig_holm": false}, {"fold": "F1", "panel": "PRESSURE_QB_WR", "model": "CAND_DEP_opp_pressure_3rd_prior", "comparator": "B1_MKT", "metric": "logloss_joint4", "n": 376, "effect": 0.03360511790980254, "delta_gid": 0.03360511790980254, "ci95_gid": [-0.004296268927084117, 0.06910110939807455], "p_gid": 0.04095904095904096, "delta_date_et": 0.03360511790980254, "ci95_date_et": [0.008199535468597294, 0.06404268672848754], "p_date_et": 0.005994005994005994, "q_bh": 0.38311688311688313, "q_holm": 1.0, "positive_sig_bh": false, "positive_sig_holm": false}, {"fold": "F1", "panel": "PRESSURE_QB_WR", "model": "CAND_DEP_opp_sack_neutral_prior", "comparator": "B1_MKT", "metric": "logloss_joint4", "n": 376, "effect": 0.03338564678081525, "delta_gid": 0.03338564678081525, "ci95_gid": [-0.004512100245557731, 0.06937185619488875], "p_gid": 0.04295704295704296, "delta_date_et": 0.03338564678081525, "ci95_date_et": [0.009031211556199927, 0.06383765159696048], "p_date_et": 0.005994005994005994, "q_bh": 0.38311688311688313, "q_holm": 1.0, "positive_sig_bh": false, "positive_sig_holm": false}, {"fold": "F1", "panel": "PRESSURE_QB_WR", "model": "COND_P_T_FIT", "comparator": "IND_FIT", "metric": "logloss_joint4", "n": 376, "effect": 0.03246957212863472, "delta_gid": 0.03246957212863472, "ci95_gid": [-0.006821028275401959, 0.06866135150256276], "p_gid": 0.04695304695304695, "delta_date_et": 0.03246957212863472, "ci95_date_et": [0.005655051968073301, 0.06389247896927369], "p_date_et": 0.012987012987012988, "q_bh": 0.38311688311688313, "q_holm": 1.0, "positive_sig_bh": false, "positive_sig_holm": false}]

Tail hit rates (empirical vs independence vs primary copula):

| Fold | Subset | Model | n | emp both over | emp both under | indep both over | indep both under | model both over | model both under | lift over | lift under |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 | overall | COND_P_T | 376 | 0.351 | 0.277 | 0.283 | 0.218 | 0.370 | 0.305 | 1.241 | 1.271 |
| F1 | pressure_high | COND_P_T | 195 | 0.374 | 0.262 | 0.279 | 0.222 | 0.359 | 0.302 | 1.342 | 1.179 |
| F1 | pressure_high_line_low | COND_P_T | 111 | 0.414 | 0.198 | 0.283 | 0.218 | 0.363 | 0.298 | 1.466 | 0.910 |
| F1 | pressure_high_line_high | COND_P_T | 84 | 0.321 | 0.345 | 0.274 | 0.227 | 0.354 | 0.307 | 1.174 | 1.522 |
| F1 | pressure_high | COND_PL_T | 195 | 0.374 | 0.262 | 0.279 | 0.222 | 0.360 | 0.303 | 1.342 | 1.179 |
| F1 | pressure_high_line_low | COND_PL_T | 111 | 0.414 | 0.198 | 0.283 | 0.218 | 0.370 | 0.306 | 1.466 | 0.910 |
| F2 | overall | COND_P_T | 387 | 0.264 | 0.346 | 0.286 | 0.214 | 0.359 | 0.287 | 0.921 | 1.617 |
| F2 | pressure_high | COND_P_T | 178 | 0.225 | 0.393 | 0.284 | 0.217 | 0.350 | 0.282 | 0.791 | 1.816 |
| F2 | pressure_high_line_low | COND_P_T | 105 | 0.257 | 0.419 | 0.291 | 0.209 | 0.357 | 0.275 | 0.883 | 2.001 |
| F2 | pressure_high_line_high | COND_P_T | 73 | 0.178 | 0.356 | 0.274 | 0.227 | 0.340 | 0.293 | 0.651 | 1.570 |
| F2 | pressure_high | COND_PL_T | 178 | 0.225 | 0.393 | 0.284 | 0.217 | 0.350 | 0.282 | 0.791 | 1.816 |
| F2 | pressure_high_line_low | COND_PL_T | 105 | 0.257 | 0.419 | 0.291 | 0.209 | 0.360 | 0.278 | 0.883 | 2.001 |

## 6. Audits, coverage limits and verification

- Combo receipts (`data/real_kalshi_combos.jsonl` read-only): lines=2131, NFL rows=42, priced=34, leg_counts={'None': 28, '15': 2, '14': 1, '16': 1, '40': 1, '32': 1}, matching same-game QB+receiver pair quotes=0. Combo ROI is INCONCLUSIVE (no priced QB+receiver pair quotes).
- F3: quote_time_log coverage keys=['NBA|moneyline', 'NBA|prop_assists', 'NBA|prop_points', 'NBA|prop_rebounds', 'NBA|prop_threes', 'NBA|spread', 'NBA|total', 'NCAAB|moneyline', 'NCAAB|spread', 'NCAAB|total', 'NFL|moneyline', 'NFL|spread', 'NFL|total', 'NHL|moneyline', 'NHL|prop_points', 'NHL|spread', 'NHL|total']; NFL player-prop keys=[]; derived kalshi_2026 props=[{"market": "player_reception_yds", "rows": 1723, "settled": 0, "games": 16, "date_min": "2026-12-24 00:00:00", "date_max": "2026-12-28 00:00:00"}, {"market": "player_receptions", "rows": 989, "settled": 0, "games": 14, "date_min": "2026-12-24 00:00:00", "date_max": "2026-12-27 00:00:00"}, {"market": "player_rush_yds", "rows": 726, "settled": 0, "games": 16, "date_min": "2026-12-24 00:00:00", "date_max": "2026-12-28 00:00:00"}, {"market": "player_pass_yds", "rows": 287, "settled": 0, "games": 16, "date_min": "2026-12-24 00:00:00", "date_max": "2026-12-28 00:00:00"}]; approx ET dates=5 (<15 gate), settled outcomes=0 -> F3 Kalshi-mid baseline INCONCLUSIVE.
- PFF snapshot audit: {"captured_at_utc": "2026-12-26T17:25:38.310232+00:00", "captured_at_pt": "2026-12-26T09:25:38.310232-08:00", "file_count": 5, "total_data_rows": 3224, "forward_games_available_after_capture": 0, "used_as_pregame_feature": false, "note": "no local game outcomes after 2026-12-26 09:25 PT capture; PFF snapshot audit only"}
- Maker simulation audit: shadow_sim rows=9989, sports={'NBA': 5536, 'NCAAB': 3889, 'NHL': 564}, NFL rows=0, dates=0, maker_gate_eligible=False -> no maker-ROI claim.
- Frozen evaluator: ran=True, rc=0, metrics={"n": 763, "hit_rate": 0.30668414154652685, "brier": 0.2113961061497146, "log_loss": 0.6130926084138556, "ece_10bin": 0.05792492710856382, "brier_model": 0.2113961061497146, "brier_market": 0.20867876530071797, "brier_skill_vs_market": -0.013021645231036327, "log_loss_market": 0.6066078041292332, "roi_pre_fee": 0.06783795694159812, "roi_post_fee": 0.012024098408157406, "roi_post_fee_boot95_cluster": [-0.09960272957052697, 0.12288444977820409], "p_value_roi_post_fee_le0": 0.43456543456543456, "cluster_col": "gid", "n_clusters": 385}; note: p_market is the independent B1_MKT baseline probability (real-vig receiver marginal x fitted QB marginal), not an executable same-game SGP ask; ROI is fair-basis diagnostic only.
- Blind recompute: {"ran": true, "returncode": 0, "result": "REPRO_OK_NO_EDGE", "reproduction_ok": true, "promotion_edge": "FAIL", "n_recomputed": 763, "blocks": [], "split_status": "CLEAN"}
- Stakes and profit/loss in dollars: INCONCLUSIVE (no archived priced same-game QB+receiver SGP quote; executable stake=$0.00, realized P/L=n/a). Fair-basis flat-$1 diagnostic on the hybrid baseline: n=763, ROI pre-fee=0.0678, ROI post-fee=0.0120 (not executable).
- OOS prediction CSV was generated for frozen_evaluator/blind_recompute and deleted after evaluation per non-EDGE disk hygiene; compact OOS summary is in the study JSON.

## 7. Why it missed / Next hypothesis

- **Why it missed:** conditional pressure/line-quality dependence did not beat both the real-vig-informed baseline and constant dependence out of sample with clustered CI and BH/Holm significance in both folds; the QB passing leg has no historical real-vig prop market locally, and F3 Kalshi player-prop coverage is below the 15-ET-date gate, so the EDGE/ROI gate cannot be cleared and any joint signal is at most a predictive diagnostic.
- **Next hypothesis:** build a real-vig QB passing-yards panel from odds_api_historical forward snapshots (multi-date capture, 15+ ET dates) and pair it with same-game receiver closes; test conditional pressure copula only when both legs have executable closing prices and an archived same-game SGP quote, plus a fill-conditional maker simulation on a populated shadow_sim NFL panel.

## 8. Artifacts

- `research/freebuff_runs/fbq777_corr_nfl_pressure_qb_receiver_joint.py`, `research/freebuff_runs/fbq777_corr_nfl_pressure_qb_receiver_joint.json`, `research/freebuff_runs/fbq777_corr_nfl_pressure_qb_receiver_joint.md`; research only, no DB writes/bets/APIs/secrets/live wiring/git push; non-EDGE raw prediction dump deleted.
