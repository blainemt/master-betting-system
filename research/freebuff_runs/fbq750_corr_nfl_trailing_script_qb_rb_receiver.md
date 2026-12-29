# FBQ-750: NFL script-dependent QB, RB and receiver dependence

Generated: 2026-12-26T22:47:04.243397+00:00 | Verdict: **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

## 1. Objective and exact hypothesis tests

- **H1 (QB scramble + lead-RB rush, trailing script):** Pair = team-game QB1 rush-yards over and RB1 rush-yards over (both real-vig consensus_main). `trail_script` = pregame underdog (`team_spread > 0`, expected to trail). Primary model = Student-t copula on real-vig market marginals with `rho = tanh(a + b*trail_script)`; independent B1 = `p1*p2`. Also tested continuous `p_trail=Phi(team_spread/13.5)`, Gaussian copula, and fitted-marginal parent.
- **H2 (windy outdoor short-pass concentration / deep-target Gumbel):** Pair = QB1 passing-yards over (causal prior line from weekly passing-yards EWM, DNP excluded) and WR1 receiving-yards prop over. `short_x_windy = z(team_short_pass_rate_prior)*windy_outdoor`; `deep_x_windy = z(team_deep_pass_rate_prior)*windy_outdoor`; `windy_outdoor = outdoor & wind_mph>=10`. No historical QB-pass prop market exists locally, so H2 market baseline is hybrid (model QB marginal x real-vig WR marginal); no market ROI claim.
- **H3 (receiver milestone late + target concentration):** Pair = two same-team WR/TE receiving-yards props. `M_late = max_t exp(-|cum_prior-t|/s)*1[week>=15]` (yards milestones 500/1000/1500, s=100); `M_late_x_conc = M_late*(primary_target_share_ewm5 - teammate_target_share_ewm5)`. Primary model = Student-t copula `rho=tanh(a+b1*z_M_late+b2*z_interaction)`; expect b2<0; also team target HHI interaction.
- **Feature discovery (t2735u):** New causal PBP/market candidates were walk-forward tested individually with offset logistic models: short/deep pass rate, QB scramble rate, RB trailing rush share, team trailing pass slope, QB CPOE, QB EPA/dropback, team target HHI, WR short/deep target share, WR target share (all prior-games PBP), short-week x windy-outdoor physicality, and odds_hist line move/dispersion. BH+Holm correction is applied across every formal cell.

## 2. Data audit, split and guardrails

- Real-vig prop panel: raw=16396, valid main-line real-vig=16393 rows, 561 games, 145 ET dates, seasons={'2023': 4825, '2024': 5588, '2025': 5980}; date_clean vs ET gameday mismatches=0; Nov 28-29 ET rows=0.
- Pair panels: H1=1056 rows/558 games, H2=1113 rows/561 games, H3=9224 rows/560 games. Zero game overlap and strict chronology were asserted in both folds (F1 2023->2024, F2 2023-24->2025).
- PBP 2023-2026: games=1040, valid plays=127113; all PBP priors are strictly earlier games per team/player. `translated_main_fair` used=0; real-vig source `consensus_main` with `ask=1/over_decimal`, vig<=0.05; exact ceil taker fee definition present but no executable SGP quote -> no fee-adjusted ROI claim.
- Guardrails: no synthetic same-player SGP ask/product baseline; actual archived same-player 2-leg pair quotes matched=0; no maker ROI claim (shadow_sim NFL rows=0, dates=0, eligible=False); odds_hist.db and quote/results audits are read-only.

## 3. Conditional dependence descriptive table

| Panel | Subset | n | games | P(A) | P(B) | P(A&B) | mean indep B1 | phi | lift vs B1 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| H1 | overall | 1056 | 558 | 0.478 | 0.489 | 0.220 | 0.249 | -0.0560 | 0.882 |
| H1 | underdog=False | 528 | 528 | 0.494 | 0.477 | 0.231 | 0.249 | -0.0195 | 0.926 |
| H1 | underdog=True | 528 | 528 | 0.462 | 0.500 | 0.208 | 0.249 | -0.0912 | 0.837 |
| H2 | overall | 1113 | 561 | 0.521 | 0.496 | 0.334 | n/a | 0.3034 | n/a |
| H2 | windy_outdoor=0 | 895 | 450 | 0.540 | 0.504 | 0.346 | n/a | 0.2987 | n/a |
| H2 | windy_outdoor=1 | 218 | 111 | 0.445 | 0.463 | 0.284 | n/a | 0.3158 | n/a |
| H2 | short_pass>=med False | 556 | 407 | 0.507 | 0.486 | 0.318 | n/a | 0.2883 | n/a |
| H2 | short_pass>=med True | 557 | 407 | 0.535 | 0.506 | 0.350 | n/a | 0.3177 | n/a |
| H2 | deep_pass>=med False | 556 | 392 | 0.534 | 0.477 | 0.335 | n/a | 0.3208 | n/a |
| H2 | deep_pass>=med True | 557 | 391 | 0.508 | 0.515 | 0.334 | n/a | 0.2887 | n/a |
| H3 | overall | 9224 | 560 | 0.510 | 0.505 | 0.255 | 0.250 | -0.0124 | 1.017 |
| H3 | M_late>0.5=False | 8564 | 558 | 0.510 | 0.505 | 0.255 | 0.250 | -0.0128 | 1.017 |
| H3 | M_late>0.5=True | 660 | 97 | 0.508 | 0.505 | 0.255 | 0.251 | -0.0062 | 1.016 |
| H3 | lateM_conc>=med=False | 330 | 87 | 0.515 | 0.503 | 0.258 | 0.251 | -0.0062 | 1.027 |
| H3 | lateM_conc>=med=True | 330 | 91 | 0.500 | 0.506 | 0.252 | 0.250 | -0.0061 | 1.004 |

## 4. Walk-forward OOS joint loss (delta = baseline loss - model loss; positive = model better)

| Fold | Panel | Model | Comparator | Brier model | Brier delta | CI gid | CI date | LL model | LL delta | CI gid | CI date | BH q (LL) |
|---|---|---|---|---:|---:|---|---|---:|---:|---|---|---:|
| F1 | H1 | H1_CONST_T_MKT | B1_MKT | 0.1621 | +0.00154 | [-0.00019, +0.00307] | [+0.00015, +0.00302] | 0.5057 | +0.00419 | [-0.00051, +0.00844] | [+0.00037, +0.00823] | 0.445 |
| F1 | H1 | H1_COND_T_TRAIL_MKT | B1_MKT | 0.1617 | +0.00196 | [-0.00079, +0.00456] | [-0.00045, +0.00428] | 0.5044 | +0.00551 | [-0.00245, +0.01295] | [-0.00126, +0.01215] | 0.555 |
| F1 | H1 | H1_COND_T_PTRAIL_MKT | B1_MKT | 0.1621 | +0.00154 | [-0.00034, +0.00328] | [+0.00001, +0.00324] | 0.5058 | +0.00417 | [-0.00114, +0.00905] | [-0.00006, +0.00880] | 0.509 |
| F1 | H1 | H1_CONST_G_MKT | B1_MKT | 0.1621 | +0.00154 | [-0.00019, +0.00307] | [+0.00015, +0.00302] | 0.5057 | +0.00419 | [-0.00052, +0.00845] | [+0.00036, +0.00823] | 0.445 |
| F1 | H1 | H1_COND_G_TRAIL_MKT | B1_MKT | 0.1617 | +0.00196 | [-0.00080, +0.00456] | [-0.00045, +0.00427] | 0.5044 | +0.00551 | [-0.00245, +0.01295] | [-0.00126, +0.01215] | 0.555 |
| F1 | H1 | H1_CONST_T_FIT | PARENT_FIT | 0.1622 | +0.00030 | [-0.00154, +0.00199] | [-0.00114, +0.00187] | 0.5072 | -0.00017 | [-0.00616, +0.00550] | [-0.00498, +0.00508] | 0.958 |
| F1 | H1 | H1_COND_T_TRAIL_FIT | PARENT_FIT | 0.1619 | +0.00057 | [-0.00217, +0.00324] | [-0.00185, +0.00291] | 0.5087 | -0.00162 | [-0.01231, +0.00809] | [-0.00999, +0.00669] | 1.000 |
| F1 | H2 | H2_CONST_T_HYB | HYB_IND | 0.2305 | +0.00859 | [+0.00059, +0.01729] | [-0.00036, +0.01746] | 0.6531 | +0.02099 | [+0.00221, +0.04187] | [-0.00018, +0.04210] | 0.423 |
| F1 | H2 | H2_COND_T_SHORT_HYB | HYB_IND | 0.2305 | +0.00866 | [+0.00055, +0.01750] | [-0.00031, +0.01757] | 0.6530 | +0.02112 | [+0.00217, +0.04197] | [-0.00026, +0.04246] | 0.423 |
| F1 | H2 | H2_CONST_G_SHORT_HYB | HYB_IND | 0.2306 | +0.00857 | [+0.00056, +0.01729] | [-0.00040, +0.01743] | 0.6532 | +0.02092 | [+0.00205, +0.04172] | [-0.00027, +0.04206] | 0.423 |
| F1 | H2 | H2_COND_G_SHORT_HYB | HYB_IND | 0.2305 | +0.00863 | [+0.00050, +0.01750] | [-0.00034, +0.01756] | 0.6531 | +0.02105 | [+0.00213, +0.04194] | [-0.00034, +0.04247] | 0.423 |
| F1 | H2 | H2_CONST_GUMBEL_HYB | HYB_IND | 0.2305 | +0.00859 | [-0.00063, +0.01860] | [-0.00168, +0.01865] | 0.6531 | +0.02102 | [-0.00026, +0.04433] | [-0.00315, +0.04483] | 0.445 |
| F1 | H2 | H2_COND_GUMBEL_DEEP_HYB | HYB_IND | 0.2305 | +0.00867 | [-0.00126, +0.01940] | [-0.00174, +0.01938] | 0.6530 | +0.02115 | [-0.00164, +0.04653] | [-0.00328, +0.04616] | 0.445 |
| F1 | H2 | H2_CONST_T_FIT | PARENT_FIT | 0.2316 | +0.00735 | [-0.00037, +0.01593] | [-0.00127, +0.01593] | 0.6555 | +0.01884 | [+0.00033, +0.03952] | [-0.00113, +0.03942] | 0.432 |
| F1 | H2 | H2_COND_T_SHORT_FIT | PARENT_FIT | 0.2314 | +0.00750 | [-0.00043, +0.01600] | [-0.00118, +0.01625] | 0.6551 | +0.01919 | [+0.00008, +0.03981] | [-0.00119, +0.03984] | 0.443 |
| F1 | H2 | H2_CONST_GUMBEL_FIT | PARENT_FIT | 0.2318 | +0.00709 | [-0.00179, +0.01698] | [-0.00272, +0.01702] | 0.6559 | +0.01839 | [-0.00284, +0.04140] | [-0.00438, +0.04177] | 0.451 |
| F1 | H2 | H2_COND_GUMBEL_DEEP_FIT | PARENT_FIT | 0.2315 | +0.00738 | [-0.00214, +0.01762] | [-0.00273, +0.01790] | 0.6553 | +0.01905 | [-0.00359, +0.04382] | [-0.00448, +0.04363] | 0.451 |
| F1 | H3 | H3_CONST_T_MKT | B1_MKT | 0.1885 | -0.00003 | [-0.00027, +0.00020] | [-0.00031, +0.00023] | 0.5645 | -0.00007 | [-0.00072, +0.00053] | [-0.00083, +0.00063] | 1.000 |
| F1 | H3 | H3_COND_T_CONC_MKT | B1_MKT | 0.1884 | +0.00011 | [-0.00029, +0.00053] | [-0.00051, +0.00082] | 0.5642 | +0.00030 | [-0.00084, +0.00148] | [-0.00145, +0.00228] | 0.875 |
| F1 | H3 | H3_COND_T_HHI_MKT | B1_MKT | 0.1884 | +0.00013 | [-0.00031, +0.00054] | [-0.00049, +0.00082] | 0.5641 | +0.00036 | [-0.00083, +0.00148] | [-0.00134, +0.00229] | 0.875 |
| F1 | H3 | H3_CONST_G_MKT | B1_MKT | 0.1885 | -0.00003 | [-0.00027, +0.00020] | [-0.00031, +0.00023] | 0.5645 | -0.00007 | [-0.00071, +0.00053] | [-0.00083, +0.00063] | 1.000 |
| F1 | H3 | H3_COND_G_CONC_MKT | B1_MKT | 0.1884 | +0.00011 | [-0.00029, +0.00053] | [-0.00051, +0.00082] | 0.5642 | +0.00030 | [-0.00084, +0.00148] | [-0.00145, +0.00228] | 0.875 |
| F1 | H3 | H3_CONST_T_FIT | PARENT_FIT | 0.1892 | +0.00042 | [-0.00001, +0.00083] | [-0.00013, +0.00090] | 0.5665 | +0.00088 | [-0.00026, +0.00198] | [-0.00057, +0.00217] | 0.509 |
| F1 | H3 | H3_COND_T_CONC_FIT | PARENT_FIT | 0.1891 | +0.00051 | [+0.00001, +0.00100] | [-0.00021, +0.00124] | 0.5664 | +0.00101 | [-0.00037, +0.00232] | [-0.00096, +0.00298] | 0.528 |
| F2 | H1 | H1_CONST_T_MKT | B1_MKT | 0.1904 | -0.00065 | [-0.00245, +0.00104] | [-0.00229, +0.00077] | 0.5690 | -0.00181 | [-0.00680, +0.00288] | [-0.00641, +0.00214] | 1.000 |
| F2 | H1 | H1_COND_T_TRAIL_MKT | B1_MKT | 0.1920 | -0.00230 | [-0.00482, +0.00044] | [-0.00495, +0.00002] | 0.5738 | -0.00657 | [-0.01398, +0.00131] | [-0.01412, +0.00008] | 1.000 |
| F2 | H1 | H1_COND_T_PTRAIL_MKT | B1_MKT | 0.1909 | -0.00116 | [-0.00308, +0.00070] | [-0.00304, +0.00054] | 0.5705 | -0.00326 | [-0.00852, +0.00198] | [-0.00849, +0.00158] | 1.000 |
| F2 | H1 | H1_CONST_G_MKT | B1_MKT | 0.1904 | -0.00065 | [-0.00245, +0.00104] | [-0.00229, +0.00077] | 0.5690 | -0.00181 | [-0.00679, +0.00288] | [-0.00641, +0.00214] | 1.000 |
| F2 | H1 | H1_COND_G_TRAIL_MKT | B1_MKT | 0.1920 | -0.00230 | [-0.00482, +0.00044] | [-0.00495, +0.00002] | 0.5738 | -0.00657 | [-0.01398, +0.00131] | [-0.01412, +0.00007] | 1.000 |
| F2 | H1 | H1_CONST_T_FIT | PARENT_FIT | 0.1963 | -0.00144 | [-0.00325, +0.00027] | [-0.00311, -0.00001] | 0.5892 | -0.00593 | [-0.01166, -0.00035] | [-0.01163, -0.00107] | 1.000 |
| F2 | H1 | H1_COND_T_TRAIL_FIT | PARENT_FIT | 0.1976 | -0.00272 | [-0.00515, -0.00027] | [-0.00526, -0.00059] | 0.5935 | -0.01024 | [-0.01800, -0.00249] | [-0.01883, -0.00315] | 1.000 |
| F2 | H2 | H2_CONST_T_HYB | HYB_IND | 0.2034 | -0.00696 | [-0.01258, -0.00150] | [-0.01157, -0.00178] | 0.5966 | -0.01673 | [-0.02996, -0.00409] | [-0.02746, -0.00457] | 1.000 |
| F2 | H2 | H2_COND_T_SHORT_HYB | HYB_IND | 0.2034 | -0.00696 | [-0.01259, -0.00147] | [-0.01157, -0.00172] | 0.5965 | -0.01672 | [-0.02998, -0.00423] | [-0.02745, -0.00442] | 1.000 |
| F2 | H2 | H2_CONST_G_SHORT_HYB | HYB_IND | 0.2033 | -0.00687 | [-0.01249, -0.00139] | [-0.01152, -0.00169] | 0.5964 | -0.01654 | [-0.02960, -0.00391] | [-0.02729, -0.00445] | 1.000 |
| F2 | H2 | H2_COND_G_SHORT_HYB | HYB_IND | 0.2033 | -0.00687 | [-0.01248, -0.00137] | [-0.01151, -0.00167] | 0.5964 | -0.01653 | [-0.02973, -0.00404] | [-0.02731, -0.00429] | 1.000 |
| F2 | H2 | H2_CONST_GUMBEL_HYB | HYB_IND | 0.2060 | -0.00955 | [-0.01631, -0.00279] | [-0.01533, -0.00320] | 0.6022 | -0.02241 | [-0.03792, -0.00707] | [-0.03546, -0.00784] | 1.000 |
| F2 | H2 | H2_COND_GUMBEL_DEEP_HYB | HYB_IND | 0.2062 | -0.00974 | [-0.01653, -0.00294] | [-0.01544, -0.00331] | 0.6027 | -0.02284 | [-0.03866, -0.00765] | [-0.03584, -0.00812] | 1.000 |
| F2 | H2 | H2_CONST_T_FIT | PARENT_FIT | 0.2034 | -0.00827 | [-0.01390, -0.00287] | [-0.01301, -0.00307] | 0.5966 | -0.01940 | [-0.03241, -0.00670] | [-0.03033, -0.00752] | 1.000 |
| F2 | H2 | H2_COND_T_SHORT_FIT | PARENT_FIT | 0.2034 | -0.00826 | [-0.01389, -0.00281] | [-0.01301, -0.00301] | 0.5966 | -0.01938 | [-0.03235, -0.00661] | [-0.03024, -0.00745] | 1.000 |
| F2 | H2 | H2_CONST_GUMBEL_FIT | PARENT_FIT | 0.2064 | -0.01124 | [-0.01816, -0.00464] | [-0.01715, -0.00478] | 0.6030 | -0.02584 | [-0.04124, -0.01104] | [-0.03904, -0.01127] | 1.000 |
| F2 | H2 | H2_COND_GUMBEL_DEEP_FIT | PARENT_FIT | 0.2066 | -0.01143 | [-0.01847, -0.00480] | [-0.01735, -0.00492] | 0.6035 | -0.02628 | [-0.04190, -0.01104] | [-0.03939, -0.01155] | 1.000 |
| F2 | H3 | H3_CONST_T_MKT | B1_MKT | 0.1837 | +0.00005 | [-0.00020, +0.00028] | [-0.00025, +0.00032] | 0.5538 | +0.00013 | [-0.00054, +0.00076] | [-0.00067, +0.00085] | 0.875 |
| F2 | H3 | H3_COND_T_CONC_MKT | B1_MKT | 0.1837 | -0.00001 | [-0.00036, +0.00035] | [-0.00046, +0.00040] | 0.5540 | -0.00003 | [-0.00099, +0.00096] | [-0.00126, +0.00106] | 0.924 |
| F2 | H3 | H3_COND_T_HHI_MKT | B1_MKT | 0.1837 | -0.00001 | [-0.00037, +0.00035] | [-0.00046, +0.00039] | 0.5540 | -0.00004 | [-0.00102, +0.00095] | [-0.00127, +0.00103] | 0.932 |
| F2 | H3 | H3_CONST_G_MKT | B1_MKT | 0.1837 | +0.00005 | [-0.00020, +0.00028] | [-0.00025, +0.00032] | 0.5538 | +0.00013 | [-0.00054, +0.00076] | [-0.00067, +0.00085] | 0.875 |
| F2 | H3 | H3_COND_G_CONC_MKT | B1_MKT | 0.1837 | -0.00001 | [-0.00036, +0.00035] | [-0.00046, +0.00040] | 0.5540 | -0.00003 | [-0.00099, +0.00096] | [-0.00126, +0.00106] | 0.924 |
| F2 | H3 | H3_CONST_T_FIT | PARENT_FIT | 0.1835 | +0.00022 | [-0.00013, +0.00054] | [-0.00019, +0.00062] | 0.5531 | +0.00052 | [-0.00037, +0.00137] | [-0.00055, +0.00156] | 0.695 |
| F2 | H3 | H3_COND_T_CONC_FIT | PARENT_FIT | 0.1835 | +0.00018 | [-0.00022, +0.00057] | [-0.00034, +0.00062] | 0.5532 | +0.00043 | [-0.00064, +0.00150] | [-0.00090, +0.00166] | 0.809 |

- `B1_MKT` = independent product of real-vig consensus_main market marginals (H1/H3); `HYB_IND` = model QB marginal x real-vig WR marginal (H2, no QB pass prop market). `PARENT_FIT` = independent product of fitted marginal logistic models. `FIT` rows compare conditional copula on fitted marginals vs `PARENT_FIT`; `MKT/HYB` rows compare on market/hybrid marginals vs B1/HYB. Full cell list and params are in JSON.

## 5. Primary hypothesis checks and mechanism signs

- H1 vs B1_MKT: {"brier": {"F1": false, "F2": false, "both": false}, "logloss": {"F1": false, "F2": false, "both": false}, "any_metric_both": false}; vs PARENT_FIT: {"brier": {"F1": false, "F2": false, "both": false}, "logloss": {"F1": false, "F2": false, "both": false}, "any_metric_both": false}; trail coefficient signs (expect <0): {"F1": -0.3221951403850644, "F2": -0.26959271853445105}
- H2 short vs HYB: {"brier": {"F1": false, "F2": false, "both": false}, "logloss": {"F1": false, "F2": false, "both": false}, "any_metric_both": false}; vs PARENT_FIT: {"brier": {"F1": false, "F2": false, "both": false}, "logloss": {"F1": false, "F2": false, "both": false}, "any_metric_both": false}; short coeff signs (expect >0): {"F1": 0.05338977941185037, "F2": 0.014497321930625863}
- H2 deep Gumbel vs HYB: {"brier": {"F1": false, "F2": false, "both": false}, "logloss": {"F1": false, "F2": false, "both": false}, "any_metric_both": false}; vs PARENT_FIT: {"brier": {"F1": false, "F2": false, "both": false}, "logloss": {"F1": false, "F2": false, "both": false}, "any_metric_both": false}; deep coeff signs (expect >0): {"F1": -0.33352468845121386, "F2": -0.09166836154388798}
- H3 conc vs B1_MKT: {"brier": {"F1": false, "F2": false, "both": false}, "logloss": {"F1": false, "F2": false, "both": false}, "any_metric_both": false}; vs PARENT_FIT: {"brier": {"F1": false, "F2": false, "both": false}, "logloss": {"F1": false, "F2": false, "both": false}, "any_metric_both": false}; HHI vs B1_MKT: {"brier": {"F1": false, "F2": false, "both": false}, "logloss": {"F1": false, "F2": false, "both": false}, "any_metric_both": false}; conc coeff signs (expect <0): {"F1": 0.0210472891849704, "F2": 0.006082678846328115}

Fitted copula parameters (train folds):

| Fold | Panel | Model | Family | nu | w | train_nll |
|---|---|---|---|---:|---|---:|
| F1 | H1 | H1_CONST_T_MKT | t | 3.0 | [-0.12970974898196383] | 1.38186 |
| F1 | H1 | H1_COND_T_TRAIL_MKT | t | 3.0 | [0.01947194332149257, -0.3221951403850644] | 1.37544 |
| F1 | H1 | H1_COND_T_PTRAIL_MKT | t | 3.0 | [-0.015059590889615266, -0.24193501668109152] | 1.38084 |
| F1 | H1 | H1_CONST_G_MKT | gaussian | n/a | [-0.12968758121009932] | 1.38187 |
| F1 | H1 | H1_COND_G_TRAIL_MKT | gaussian | n/a | [0.019537970477754154, -0.32227593518209974] | 1.37545 |
| F1 | H1 | H1_CONST_T_FIT | t | 20.0 | [-0.14809527460557276] | 1.35343 |
| F1 | H1 | H1_COND_T_TRAIL_FIT | t | 3.0 | [-0.0034621012554188844, -0.32554016243318235] | 1.34718 |
| F1 | H2 | H2_CONST_T_HYB | t | 3.0 | [0.5837051433640894] | 1.29856 |
| F1 | H2 | H2_COND_T_SHORT_HYB | t | 3.0 | [0.5821767272545155, 0.05338977941185037] | 1.29845 |
| F1 | H2 | H2_CONST_G_SHORT_HYB | gaussian | n/a | [0.5808449510981379] | 1.29858 |
| F1 | H2 | H2_COND_G_SHORT_HYB | gaussian | n/a | [0.5793090900435466, 0.05395156470751394] | 1.29847 |
| F1 | H2 | H2_CONST_GUMBEL_HYB | gumbel | n/a | [-0.40806719690713933] | 1.29682 |
| F1 | H2 | H2_COND_GUMBEL_DEEP_HYB | gumbel | n/a | [-0.40963315855939547, -0.33352468845121386] | 1.29546 |
| F1 | H2 | H2_CONST_T_FIT | t | 20.0 | [0.5739914353139703] | 1.29680 |
| F1 | H2 | H2_COND_T_SHORT_FIT | t | 20.0 | [0.5724716549212543, 0.07482022540750752] | 1.29659 |
| F1 | H2 | H2_CONST_GUMBEL_FIT | gumbel | n/a | [-0.4294661677907501] | 1.29641 |
| F1 | H2 | H2_COND_GUMBEL_DEEP_FIT | gumbel | n/a | [-0.4288170301258405, -0.3524126209469757] | 1.29493 |
| F1 | H3 | H3_CONST_T_MKT | t | 20.0 | [-0.029343326831622038] | 1.38523 |
| F1 | H3 | H3_COND_T_CONC_MKT | t | 20.0 | [-0.02949687026169937, -0.0628689675359252, 0.0210472891849704] | 1.38473 |
| F1 | H3 | H3_COND_T_HHI_MKT | t | 20.0 | [-0.02950505848452645, -0.05829045318550137, 0.012197400318032401] | 1.38477 |
| F1 | H3 | H3_CONST_G_MKT | gaussian | n/a | [-0.02933303058838302] | 1.38523 |
| F1 | H3 | H3_COND_G_CONC_MKT | gaussian | n/a | [-0.029485128289596298, -0.0628555679611725, 0.021046401230095716] | 1.38473 |
| F1 | H3 | H3_CONST_T_FIT | t | 3.0 | [-0.05946638279982669] | 1.36381 |
| F1 | H3 | H3_COND_T_CONC_FIT | t | 3.0 | [-0.059338619103524226, -0.04145679600476512, 0.006024610756605082] | 1.36353 |
| F2 | H1 | H1_CONST_T_MKT | t | 5.0 | [-0.12652908625544368] | 1.38161 |
| F2 | H1 | H1_COND_T_TRAIL_MKT | t | 20.0 | [0.0005486277961356666, -0.26959271853445105] | 1.37710 |
| F2 | H1 | H1_COND_T_PTRAIL_MKT | t | 5.0 | [-0.00570353635156182, -0.2533993267202202] | 1.38048 |
| F2 | H1 | H1_CONST_G_MKT | gaussian | n/a | [-0.12650392696514745] | 1.38161 |
| F2 | H1 | H1_COND_G_TRAIL_MKT | gaussian | n/a | [0.0005662580888972622, -0.269550360038857] | 1.37710 |
| F2 | H1 | H1_CONST_T_FIT | t | 20.0 | [-0.13101825182311141] | 1.35750 |
| F2 | H1 | H1_COND_T_TRAIL_FIT | t | 20.0 | [-0.023013432958015546, -0.23190381837062257] | 1.35424 |
| F2 | H2 | H2_CONST_T_HYB | t | 3.0 | [0.4922973091380083] | 1.30426 |
| F2 | H2 | H2_COND_T_SHORT_HYB | t | 3.0 | [0.4919118279119249, 0.014497321930625863] | 1.30425 |
| F2 | H2 | H2_CONST_G_SHORT_HYB | gaussian | n/a | [0.48612622657102056] | 1.30454 |
| F2 | H2 | H2_COND_G_SHORT_HYB | gaussian | n/a | [0.4857568537784254, 0.014307074722378786] | 1.30454 |
| F2 | H2 | H2_CONST_GUMBEL_HYB | gumbel | n/a | [-0.5846320556526357] | 1.30650 |
| F2 | H2 | H2_COND_GUMBEL_DEEP_HYB | gumbel | n/a | [-0.5857613811704852, -0.09166836154388798] | 1.30639 |
| F2 | H2 | H2_CONST_T_FIT | t | 3.0 | [0.4907284828976469] | 1.30470 |
| F2 | H2 | H2_COND_T_SHORT_FIT | t | 3.0 | [0.49037244981449324, 0.014270867084538659] | 1.30469 |
| F2 | H2 | H2_CONST_GUMBEL_FIT | gumbel | n/a | [-0.5907975117204725] | 1.30702 |
| F2 | H2 | H2_COND_GUMBEL_DEEP_FIT | gumbel | n/a | [-0.5920362557511725, -0.10181338030256627] | 1.30688 |
| F2 | H3 | H3_CONST_T_MKT | t | 20.0 | [-0.029374355024225418] | 1.38520 |
| F2 | H3 | H3_COND_T_CONC_MKT | t | 20.0 | [-0.029432378937770894, -0.037648924621344435, 0.006082678846328115] | 1.38497 |
| F2 | H3 | H3_COND_T_HHI_MKT | t | 20.0 | [-0.029422335738415465, -0.03254438354515828, -0.0005422762066843431] | 1.38497 |
| F2 | H3 | H3_CONST_G_MKT | gaussian | n/a | [-0.029364524983896755] | 1.38520 |
| F2 | H3 | H3_COND_G_CONC_MKT | gaussian | n/a | [-0.02942305798472281, -0.037639788502784335, 0.006084135689107959] | 1.38497 |
| F2 | H3 | H3_CONST_T_FIT | t | 20.0 | [-0.04144685837927627] | 1.37638 |
| F2 | H3 | H3_COND_T_CONC_FIT | t | 20.0 | [-0.041336228490149986, -0.031061594527678694, 0.003303868150956422] | 1.37620 |

## 6. Feature discovery / candidate variable sweep (t2735u)

- New candidates tested per panel via walk-forward offset logistic on logit(baseline): 16 candidates (PBP scheme/shot-diet, coach/rotation, hidden box-score luck, schedule/physicality, odds_hist market microstructure, plus H3 milestone motivation). Total formal cells=324; positive BH q<=0.05=0; positive Holm q<=0.05=0.
- Best Brier cells: [{"fold": "F1", "panel": "H2", "model": "H2_COND_GUMBEL_DEEP_HYB", "comparator": "HYB_IND", "metric": "brier", "n": 381, "effect": 0.008674514436680726, "delta_gid": 0.008674514436680726, "ci95_gid": [-0.001258452973294275, 0.019404125459260537], "p_gid": 0.04295704295704296, "delta_date_et": 0.008674514436680726, "ci95_date_et": [-0.001735542770649264, 0.019384029856475006], "p_date_et": 0.059940059940059943, "q_bh": 0.4450549450549451, "q_holm": 1.0, "positive_sig_bh": false, "positive_sig_holm": false}, {"fold": "F1", "panel": "H2", "model": "H2_COND_T_SHORT_HYB", "comparator": "HYB_IND", "metric": "brier", "n": 381, "effect": 0.008659531215621788, "delta_gid": 0.008659531215621788, "ci95_gid": [0.000548959183952255, 0.017502385559942966], "p_gid": 0.016983016983016984, "delta_date_et": 0.008659531215621788, "ci95_date_et": [-0.00030527515782101183, 0.017565717250518448], "p_date_et": 0.027972027972027972, "q_bh": 0.42326903865365406, "q_holm": 1.0, "positive_sig_bh": false, "positive_sig_holm": false}, {"fold": "F1", "panel": "H2", "model": "H2_COND_G_SHORT_HYB", "comparator": "HYB_IND", "metric": "brier", "n": 381, "effect": 0.008633270790987807, "delta_gid": 0.008633270790987807, "ci95_gid": [0.0004991626836040228, 0.017504632952383473], "p_gid": 0.01898101898101898, "delta_date_et": 0.008633270790987807, "ci95_date_et": [-0.0003429547948954479, 0.01756097281123169], "p_date_et": 0.027972027972027972, "q_bh": 0.43156843156843155, "q_holm": 1.0, "positive_sig_bh": false, "positive_sig_holm": false}]
- Best log-loss cells: [{"fold": "F1", "panel": "H2", "model": "H2_COND_GUMBEL_DEEP_HYB", "comparator": "HYB_IND", "metric": "logloss", "n": 381, "effect": 0.02115380911198746, "delta_gid": 0.02115380911198746, "ci95_gid": [-0.0016438977031390492, 0.04652844037793961], "p_gid": 0.03796203796203796, "delta_date_et": 0.02115380911198746, "ci95_date_et": [-0.003277557380957069, 0.046160939473215507], "p_date_et": 0.04595404595404595, "q_bh": 0.4450549450549451, "q_holm": 1.0, "positive_sig_bh": false, "positive_sig_holm": false}, {"fold": "F1", "panel": "H2", "model": "H2_COND_T_SHORT_HYB", "comparator": "HYB_IND", "metric": "logloss", "n": 381, "effect": 0.021120254240190452, "delta_gid": 0.021120254240190452, "ci95_gid": [0.0021711836535458417, 0.04196846004283433], "p_gid": 0.013986013986013986, "delta_date_et": 0.021120254240190452, "ci95_date_et": [-0.00025816999493201935, 0.04245577200035167], "p_date_et": 0.028971028971028972, "q_bh": 0.42326903865365406, "q_holm": 1.0, "positive_sig_bh": false, "positive_sig_holm": false}, {"fold": "F1", "panel": "H2", "model": "H2_COND_G_SHORT_HYB", "comparator": "HYB_IND", "metric": "logloss", "n": 381, "effect": 0.021051913532220454, "delta_gid": 0.021051913532220454, "ci95_gid": [0.002126273076930107, 0.04194396408883857], "p_gid": 0.013986013986013986, "delta_date_et": 0.021051913532220454, "ci95_date_et": [-0.0003442105221395752, 0.0424702648582566], "p_date_et": 0.029970029970029972, "q_bh": 0.42326903865365406, "q_holm": 1.0, "positive_sig_bh": false, "positive_sig_holm": false}]

Candidate coefficient summary (fold parameters are in JSON):

| Fold | Panel | Candidate | Family | coef (first feature) |
|---|---|---|---|---:|
| F1 | H1 | H1_c_pbp_short_pass_rate_prior | scheme_shot_diet_geometry | 0.0525 |
| F1 | H1 | H1_c_pbp_deep_pass_rate_prior | scheme_shot_diet_geometry | 0.0691 |
| F1 | H1 | H1_c_pbp_qb_scramble_rate_prior | coach_rotation_microstructure | -0.0039 |
| F1 | H1 | H1_c_pbp_rb_trail_rush_share_prior | coach_rotation_microstructure | 0.0180 |
| F1 | H1 | H1_c_pbp_team_trail_pass_slope_prior | coach_rotation_microstructure | -0.1434 |
| F1 | H1 | H1_c_pbp_qb_cpoe_prior | opportunity_quality_hidden_boxscore_luck | 0.1085 |
| F1 | H1 | H1_c_pbp_qb_epa_prior | opportunity_quality_hidden_boxscore_luck | 0.1282 |
| F1 | H1 | H1_c_pbp_target_hhi_prior | coach_rotation_microstructure | -0.0276 |
| F1 | H1 | H1_c_pbp_wr_short_tgt_share_prior | scheme_shot_diet_geometry | -0.0317 |
| F1 | H1 | H1_c_pbp_wr_deep_tgt_share_prior | scheme_shot_diet_geometry | 0.0174 |
| F1 | H1 | H1_c_pbp_wr_target_share_prior | coach_rotation_microstructure | -0.0337 |
| F1 | H1 | H1_c_schedule_short_week_x_windy_outdoor | schedule_fatigue_physicality_context | 0.0279 |
| F1 | H1 | H1_c_mkt_line_move | market_microstructure | -0.1341 |
| F1 | H1 | H1_c_mkt_line_dispersion_last | market_microstructure | 0.0504 |
| F1 | H2 | H2_c_pbp_short_pass_rate_prior | scheme_shot_diet_geometry | 0.0117 |
| F1 | H2 | H2_c_pbp_deep_pass_rate_prior | scheme_shot_diet_geometry | 0.0573 |
| F1 | H2 | H2_c_pbp_qb_scramble_rate_prior | coach_rotation_microstructure | -0.0136 |
| F1 | H2 | H2_c_pbp_rb_trail_rush_share_prior | coach_rotation_microstructure | -0.0041 |
| F1 | H2 | H2_c_pbp_team_trail_pass_slope_prior | coach_rotation_microstructure | -0.0363 |
| F1 | H2 | H2_c_pbp_qb_cpoe_prior | opportunity_quality_hidden_boxscore_luck | 0.1270 |
| F1 | H2 | H2_c_pbp_qb_epa_prior | opportunity_quality_hidden_boxscore_luck | 0.1534 |
| F1 | H2 | H2_c_pbp_target_hhi_prior | coach_rotation_microstructure | 0.0963 |
| F1 | H2 | H2_c_pbp_wr_short_tgt_share_prior | scheme_shot_diet_geometry | 0.0120 |
| F1 | H2 | H2_c_pbp_wr_deep_tgt_share_prior | scheme_shot_diet_geometry | 0.0779 |
| F1 | H2 | H2_c_pbp_wr_target_share_prior | coach_rotation_microstructure | 0.1514 |
| F1 | H2 | H2_c_schedule_short_week_x_windy_outdoor | schedule_fatigue_physicality_context | -0.0676 |
| F1 | H2 | H2_c_mkt_line_move | market_microstructure | 0.1888 |
| F1 | H2 | H2_c_mkt_line_dispersion_last | market_microstructure | 0.1668 |
| F1 | H3 | H3_c_pbp_short_pass_rate_prior | scheme_shot_diet_geometry | -0.0669 |
| F1 | H3 | H3_c_pbp_deep_pass_rate_prior | scheme_shot_diet_geometry | 0.0047 |
| F1 | H3 | H3_c_pbp_qb_scramble_rate_prior | coach_rotation_microstructure | 0.0427 |
| F1 | H3 | H3_c_pbp_rb_trail_rush_share_prior | coach_rotation_microstructure | 0.0645 |
| F1 | H3 | H3_c_pbp_team_trail_pass_slope_prior | coach_rotation_microstructure | 0.0756 |
| F1 | H3 | H3_c_pbp_qb_cpoe_prior | opportunity_quality_hidden_boxscore_luck | 0.0361 |
| F1 | H3 | H3_c_pbp_qb_epa_prior | opportunity_quality_hidden_boxscore_luck | 0.0520 |
| F1 | H3 | H3_c_pbp_target_hhi_prior | coach_rotation_microstructure | 0.0067 |
| F1 | H3 | H3_c_pbp_wr_short_tgt_share_prior | scheme_shot_diet_geometry | -0.0556 |
| F1 | H3 | H3_c_pbp_wr_deep_tgt_share_prior | scheme_shot_diet_geometry | -0.0432 |
| F1 | H3 | H3_c_pbp_wr_target_share_prior | coach_rotation_microstructure | -0.0196 |
| F1 | H3 | H3_c_schedule_short_week_x_windy_outdoor | schedule_fatigue_physicality_context | -0.0134 |
| F1 | H3 | H3_c_mkt_line_move | market_microstructure | 0.1051 |
| F1 | H3 | H3_c_mkt_line_dispersion_last | market_microstructure | -0.0067 |
| F1 | H3 | H3_c_motivation_milestone_late | motivation | -0.0099 |
| F1 | H3 | H3_c_motivation_milestone_late_x_conc | motivation | -0.0253 |
| F2 | H1 | H1_c_pbp_short_pass_rate_prior | scheme_shot_diet_geometry | -0.0563 |
| F2 | H1 | H1_c_pbp_deep_pass_rate_prior | scheme_shot_diet_geometry | 0.1266 |
| F2 | H1 | H1_c_pbp_qb_scramble_rate_prior | coach_rotation_microstructure | -0.1011 |
| F2 | H1 | H1_c_pbp_rb_trail_rush_share_prior | coach_rotation_microstructure | 0.0466 |
| F2 | H1 | H1_c_pbp_team_trail_pass_slope_prior | coach_rotation_microstructure | -0.0878 |
| F2 | H1 | H1_c_pbp_qb_cpoe_prior | opportunity_quality_hidden_boxscore_luck | 0.0545 |
| F2 | H1 | H1_c_pbp_qb_epa_prior | opportunity_quality_hidden_boxscore_luck | 0.0351 |
| F2 | H1 | H1_c_pbp_target_hhi_prior | coach_rotation_microstructure | -0.0381 |
| F2 | H1 | H1_c_pbp_wr_short_tgt_share_prior | scheme_shot_diet_geometry | -0.0329 |
| F2 | H1 | H1_c_pbp_wr_deep_tgt_share_prior | scheme_shot_diet_geometry | -0.0184 |
| F2 | H1 | H1_c_pbp_wr_target_share_prior | coach_rotation_microstructure | -0.0332 |
| F2 | H1 | H1_c_schedule_short_week_x_windy_outdoor | schedule_fatigue_physicality_context | -0.0513 |
| F2 | H1 | H1_c_mkt_line_move | market_microstructure | -0.0933 |
| F2 | H1 | H1_c_mkt_line_dispersion_last | market_microstructure | 0.0192 |
| F2 | H2 | H2_c_pbp_short_pass_rate_prior | scheme_shot_diet_geometry | 0.0201 |
| F2 | H2 | H2_c_pbp_deep_pass_rate_prior | scheme_shot_diet_geometry | 0.0078 |
| F2 | H2 | H2_c_pbp_qb_scramble_rate_prior | coach_rotation_microstructure | 0.0480 |
| F2 | H2 | H2_c_pbp_rb_trail_rush_share_prior | coach_rotation_microstructure | -0.0105 |
| F2 | H2 | H2_c_pbp_team_trail_pass_slope_prior | coach_rotation_microstructure | 0.0196 |
| F2 | H2 | H2_c_pbp_qb_cpoe_prior | opportunity_quality_hidden_boxscore_luck | 0.0885 |
| F2 | H2 | H2_c_pbp_qb_epa_prior | opportunity_quality_hidden_boxscore_luck | 0.0352 |
| F2 | H2 | H2_c_pbp_target_hhi_prior | coach_rotation_microstructure | -0.0102 |
| F2 | H2 | H2_c_pbp_wr_short_tgt_share_prior | scheme_shot_diet_geometry | 0.0595 |
| F2 | H2 | H2_c_pbp_wr_deep_tgt_share_prior | scheme_shot_diet_geometry | 0.0673 |
| F2 | H2 | H2_c_pbp_wr_target_share_prior | coach_rotation_microstructure | 0.1039 |
| F2 | H2 | H2_c_schedule_short_week_x_windy_outdoor | schedule_fatigue_physicality_context | -0.0530 |
| F2 | H2 | H2_c_mkt_line_move | market_microstructure | 0.1377 |
| F2 | H2 | H2_c_mkt_line_dispersion_last | market_microstructure | 0.1635 |
| F2 | H3 | H3_c_pbp_short_pass_rate_prior | scheme_shot_diet_geometry | 0.0102 |
| F2 | H3 | H3_c_pbp_deep_pass_rate_prior | scheme_shot_diet_geometry | 0.0080 |
| F2 | H3 | H3_c_pbp_qb_scramble_rate_prior | coach_rotation_microstructure | 0.0710 |
| F2 | H3 | H3_c_pbp_rb_trail_rush_share_prior | coach_rotation_microstructure | 0.0250 |
| F2 | H3 | H3_c_pbp_team_trail_pass_slope_prior | coach_rotation_microstructure | 0.0766 |
| F2 | H3 | H3_c_pbp_qb_cpoe_prior | opportunity_quality_hidden_boxscore_luck | -0.0696 |
| F2 | H3 | H3_c_pbp_qb_epa_prior | opportunity_quality_hidden_boxscore_luck | -0.0453 |
| F2 | H3 | H3_c_pbp_target_hhi_prior | coach_rotation_microstructure | -0.0476 |
| F2 | H3 | H3_c_pbp_wr_short_tgt_share_prior | scheme_shot_diet_geometry | -0.0585 |
| F2 | H3 | H3_c_pbp_wr_deep_tgt_share_prior | scheme_shot_diet_geometry | -0.0506 |
| F2 | H3 | H3_c_pbp_wr_target_share_prior | coach_rotation_microstructure | -0.0484 |
| F2 | H3 | H3_c_schedule_short_week_x_windy_outdoor | schedule_fatigue_physicality_context | 0.0345 |
| F2 | H3 | H3_c_mkt_line_move | market_microstructure | 0.0671 |
| F2 | H3 | H3_c_mkt_line_dispersion_last | market_microstructure | 0.0326 |
| F2 | H3 | H3_c_motivation_milestone_late | motivation | -0.0559 |
| F2 | H3 | H3_c_motivation_milestone_late_x_conc | motivation | -0.0580 |

## 7. Strongest counterarguments and ROI / guardrail status

- **H1 counterargument:** pregame spread only proxies expected trailing; in-game trailing is endogenous and unavailable pregame. The observed descriptive phi is slightly more negative for underdogs (-0.091 vs -0.019), but this is weak and could reflect team-quality/pace confounding. The conditional Student-t copula must beat independent market marginals OOS in both folds; see Section 5.
- **H2 counterargument:** there is no historical QB passing prop market locally, so H2 is a hybrid predictive test only (no market ROI claim). Prior team short/deep rates are noisy and windy-outdoor samples are small; the joint dependence may be mostly mechanical game-environment correlation rather than a wind/deep-target Gumbel mechanism.
- **H3 counterargument:** milestone-late pairs are rare (M_late>0.5 rows=660 of 9224); round-number milestones are public. Descriptive phi is near zero overall and does not materially separate milestone/late or concentration subsets. Any fitted interaction is likely noise unless OOS both-fold significant.
- **ROI / dollar P&L:** INCONCLUSIVE / NOT CLAIMABLE. Local archived NFL combo rows=20, priced excl Nov 28-29 ET=8, leg-count distribution={"21": 1, "22": 2, "10": 1, "11": 2, "19": 1, "12": 1}, tickets with <=3 legs=0, matching same-player 2-leg pair quotes=0. Per guardrails, no independent-product or nth-root synthetic SGP ask was used as a baseline, so no fee-adjusted SGP ROI or dollar stake/P&L claim is made; this alone blocks EDGE.
- **F3 Dec-2026 audit:** quote_time_log global {"rows": 3085054, "tickers": 68805, "et_dates": 25}; NFL quote series=[{"sport": "NFL", "series": "KXNFLSPREAD", "market_type": "spread", "rows": 75352, "tickers": 1226, "et_dates": 13}, {"sport": "NFL", "series": "KXNFLTOTAL", "market_type": "total", "rows": 55746, "tickers": 912, "et_dates": 13}, {"sport": "NFL", "series": "KXNFLGAME", "market_type": "moneyline", "rows": 5868, "tickers": 96, "et_dates": 13}]; NFL player-prop quote rows=0; results.jsonl NFL rows=0; derived kalshi_2026 props part of clean=[{"market": "player_reception_yds", "rows": 1723, "settled": 0, "date_min": "2026-12-24T00:00:00", "date_max": "2026-12-28T00:00:00"}, {"market": "player_receptions", "rows": 989, "settled": 0, "date_min": "2026-12-24T00:00:00", "date_max": "2026-12-27T00:00:00"}, {"market": "player_rush_yds", "rows": 726, "settled": 0, "date_min": "2026-12-24T00:00:00", "date_max": "2026-12-28T00:00:00"}, {"market": "player_pass_yds", "rows": 287, "settled": 0, "date_min": "2026-12-24T00:00:00", "date_max": "2026-12-28T00:00:00"}] (settled=0). F3 market baseline unavailable; F3 certifiable=False. F1/F2 full-season folds are the primary tests.
- **Maker guardrail:** shadow_sim rows=9989, sport counts={"NBA": 5536, "NCAAB": 3889, "NHL": 564}, NFL rows=0, NFL dates=0, maker gate eligible=False; no maker claim.

## 8. Frozen evaluator, blind recompute and artifacts

- `frozen_evaluator.py` on temporary pooled OOS predictions (F1+F2, H1+H2+H3 primary conditional models): n=8133, hit_rate=0.2530, brier_model=0.1881, brier_market=0.1882, brier_skill_vs_market=0.0005, log_loss=0.5634, ece_10bin=0.0037, roi_post_fee(fair-basis diagnostic only)=-6.17%.
- Note: `p_market` in the prediction table is the B1/hybrid independent baseline probability, not an executable same-player SGP ask; frozen-evaluator ROI is therefore a fair-basis diagnostic and not a tradable ROI claim.
- `blind_recompute.py` claims path `frozen_evaluator_claims`: result=PROMOTE_OK, promotion_edge=PASS, n_recomputed=8133, split_status=CLEAN, blocks=[]. The blind tool's promotion_edge=PASS is its pooled Brier-skill check only (pooled skill ~+0.0005 vs independent baseline); it does not override the pre-registered walk-forward F1+F2 both-fold gate, where 0/324 formal cells are positive BH/Holm and H1/H2 fail in F2; study verdict remains NO EDGE.
- Temp frozen-eval prediction CSV was written for the evaluator and deleted after evaluation per disk hygiene (verdict is not a certified EDGE winner; no raw prediction dumps retained).
- Artifacts: `fbq750_corr_nfl_trailing_script_qb_rb_receiver.py`, `fbq750_corr_nfl_trailing_script_qb_rb_receiver.json`, `fbq750_corr_nfl_trailing_script_qb_rb_receiver.md`, 5-line verified summary appended to `MASTER_FINDINGS.md`.
- Inputs are read-only derived parquet/CSV/JSONL plus `data/odds_hist.db` opened with `?mode=ro`; zero SQLite writes, zero API calls, zero live wiring/bets/secrets, no git push.

## 9. Verdict detail

**NO EDGE** — EDGE=False because no executable same-player SGP quotes exist for H1/H2/H3 pair families (ROI gate INCONCLUSIVE) and F3 has no settled NFL prop panel. DEPLOYABLE_FIX=False based on both-fold OOS conditional-copula significance and mechanism sign. Strongest counterarguments are in Section 7. No prediction-accuracy claim is promoted beyond the walk-forward cells in Sections 4-5.
