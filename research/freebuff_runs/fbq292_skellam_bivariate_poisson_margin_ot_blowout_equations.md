# FBQ-292: Heteroskedastic Skellam & Bivariate-Poisson Margin Equations for OT & Blowout Tail Pricing

- Generated (UTC): 2026-12-23T12:10:47+00:00
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE FIX=False)
- Multiplicity: 118 tests, BH q<=0.05: 0, Holm p<=0.05: 0
- Bootstrap B=1000, seed=20261223; paired date- and game(gid)-clustered 95% CIs.

## 1. Data & Fixed Splits
- F1: train 2023-24 -> test 2024-25; F2: train 2023-24..2024-25 -> test 2025-26; zero gid overlap required and verified; Nov 28-29 excluded.
- NHL: spread_f=logit(closing home ML); total_f=closing game total. NBA: spread_f=pregame prior-rating spread_proxy_home; total_f=pregame prior-pace average (odds_hist.db has prop lines only, no game spread/total).
- `data/odds_hist.db` was opened read-only (`mode=ro`) only to confirm schema; it has no game spread/total fields.
- NHL regulation scores (`reg_h`, `reg_a`) and OT flag from `research/nhl_factors/games_analysis.pkl`; NBA OT label from `periods>4` and final margin from `team_games.pkl` (non-OT games equal regulation margin).

### Game counts and base rates
| sport|season | n games | P(OT) | P(Blowout) |
|---|---|---|---|
| NBA|2023-24 | 420 | 0.0381 | 0.3238 |
| NBA|2024-25 | 431 | 0.0464 | 0.3086 |
| NBA|2025-26 | 423 | 0.0496 | 0.3641 |
| NHL|2023-24 | 1295 | 0.2077 | 0.4201 |
| NHL|2024-25 | 1298 | 0.2057 | 0.4006 |
| NHL|2025-26 | 1286 | 0.2481 | 0.3927 |
| NHL|2026-27 | 148 | 0.2297 | 0.3986 |

## 2. Game-Level OOS Calibration: Analytical vs Logistic Spread Baselines
Analytical = train-fitted heteroskedastic Skellam margin equation (NHL exact Skellam/bivariate-Poisson; NBA heteroskedastic Skellam, Gaussian variant also reported). Baselines: B1 logistic on |spread|; B2 logistic on |spread|+total; B3 logistic on signed spread+|spread|+total.

| fold|sport | outcome | rate | Analytical Skellam Brier / LL | B2 Brier / LL | dBrier(Sk-B2) [gid CI] | dLL(Sk-B2) [gid CI] | q_BH Brier |
|---|---|---|---|---|---|---|---|---|
| F1|NHL | OT | 0.2057 | 0.16361 / 0.50889 | 0.16350 / 0.50857 | -0.00011 [-0.00093, +0.00074] | -0.00032 [-0.00277, +0.00218] | 0.9305 |
| F1|NHL | Blowout | 0.4006 | 0.24097 / 0.67498 | 0.24049 / 0.67401 | -0.00048 [-0.00125, +0.00029] | -0.00098 [-0.00256, +0.00060] | 0.9730 |
| F1|NBA | OT | 0.0464 | 0.04438 / 0.18957 | 0.04441 / 0.18990 | +0.00003 [-0.00005, +0.00010] | +0.00033 [-0.00099, +0.00139] | 0.8977 |
| F1|NBA | Blowout | 0.3086 | 0.21369 / 0.61835 | 0.21212 / 0.61496 | -0.00156 [-0.00330, +0.00009] | -0.00338 [-0.00718, +0.00012] | 0.9730 |
| F2|NHL | OT | 0.2481 | 0.18791 / 0.56418 | 0.18800 / 0.56454 | +0.00009 [-0.00043, +0.00060] | +0.00035 [-0.00122, +0.00196] | 0.8977 |
| F2|NHL | Blowout | 0.3927 | 0.23814 / 0.66924 | 0.23828 / 0.66951 | +0.00013 [-0.00053, +0.00078] | +0.00027 [-0.00110, +0.00161] | 0.8977 |
| F2|NBA | OT | 0.0496 | 0.04719 / 0.19766 | 0.04721 / 0.19779 | +0.00002 [-0.00022, +0.00021] | +0.00013 [-0.00340, +0.00284] | 0.8977 |
| F2|NBA | Blowout | 0.3641 | 0.22759 / 0.64811 | 0.22891 / 0.65032 | +0.00132 [-0.00083, +0.00357] | +0.00221 [-0.00238, +0.00700] | 0.8977 |

### Fitted equation parameters (train-only)
- F1|NHL: S mapping bS=[1.7719956765740241, 0.014866515475644842], T mapping bT=[0.4020770584846652, 3.725951517115993], logV params=[2.055983691663101, 0.0036247993020816754, -0.15984953022054058], theta_ot_sk=1.5261, theta_blow_sk=1.0701, mean shared-pace lambda3=0.0037, train margin var=8.761, train mean T=6.212.
- F1|NBA: S mapping bS=[0.705611986026931, 0.07689648917023356], T mapping bT=[5.799237885287135, -356.30175409867564], logV params=[5.337063981025793, 0.011741608672359703, -0.006974858351658371], theta_ot_sk=1.5405, theta_blow_sk=0.8743, mean shared-pace lambda3=9.8009, train margin var=256.735, train mean T=227.973.
- F2|NHL: S mapping bS=[1.7011115834458754, 0.08048938910609926], T mapping bT=[0.3851556678251487, 3.7833732062139775], logV params=[2.045364767654008, 0.18556357735252924, -0.17116578439337815], theta_ot_sk=1.4995, theta_blow_sk=1.0596, mean shared-pace lambda3=0.0026, train margin var=8.530, train mean T=6.124.
- F2|NBA: S mapping bS=[0.7053000683044159, -0.27900152088639335], T mapping bT=[6.032103280823185, -380.2809845603332], logV params=[5.292669722650118, 0.009618617519719444, 0.006491164013690959], theta_ot_sk=1.6621, theta_blow_sk=0.8793, mean shared-pace lambda3=13.1195, train margin var=247.743, train mean T=225.804.

## 3. Downstream Player-Prop Tail Calibrator (p>=0.85 NO rungs)
Legs from `fs_parlay_legs.parquet` filtered to side=NO and fair>=0.85, Nov 28-29 excluded. M1 = logistic calibration on logit(fair)+|spread|+total (raw spread/total). M2 = M1 + analytical P_eq(OT) + P_eq(Blowout). Tail ECE is 10-bin ECE on these tail rows. ROI is post-fee taker ROI on rows where model probability > ask + taker fee (edge-selected), with exact `ceil(0.07*p*(1-p)*100)/100` fees.

| fold|sport | n (games) | hit | variant | log-loss | tail ECE | dLL vs M1 [gid CI] | q_BH dLL | edge n | taker ROI [date CI] [gid CI] | q_BH ROI |
|---|---|---|---|---|---|---|---|---|---|---|---|
| F1|NBA | 51054 (431) | 0.9056 | M1_raw_spread_total | 0.30489 | 0.00450 | NA  | NA | 0 | NA NA NA | NA |
| F1|NBA | 51054 (431) | 0.9056 | M2_analytical_skellam | 0.30491 | 0.00455 | -0.00003 [-0.00006, +0.00000] | 0.9730 | 0 | NA NA NA | NA |
| F1|NBA | 51054 (431) | 0.9056 | M2_analytical_gaussian | 0.30491 | 0.00455 | -0.00003 [-0.00007, +0.00000] | 0.9730 | 0 | NA NA NA | NA |
| F1|NBA | 51054 (431) | 0.9056 | M3_analytical_only | 0.30497 | 0.00547 | -0.00009 [-0.00025, +0.00005] | 0.9730 | 0 | NA NA NA | NA |
| F1|NHL | 2 | - | - | - | - | - | - | - | - | - |
| F1|POOLED | 51056 (433) | 0.9056 | M1_raw_spread_total | 0.30488 | 0.00509 | NA  | NA | 0 | NA NA NA | NA |
| F1|POOLED | 51056 (433) | 0.9056 | M2_analytical_skellam | 0.30488 | 0.00445 | -0.00000 [-0.00008, +0.00008] | 0.9305 | 3 | NA NA NA | NA |
| F2|NBA | 48247 (423) | 0.9052 | M1_raw_spread_total | 0.30678 | 0.00323 | NA  | NA | 0 | NA NA NA | NA |
| F2|NBA | 48247 (423) | 0.9052 | M2_analytical_skellam | 0.30679 | 0.00325 | -0.00001 [-0.00006, +0.00003] | 0.9305 | 21 | 0.03177 [+0.03177, +0.03177] [+0.03177, +0.03177] | 0.0942 |
| F2|NBA | 48247 (423) | 0.9052 | M2_analytical_gaussian | 0.30679 | 0.00324 | -0.00001 [-0.00006, +0.00003] | 0.9305 | 21 | 0.03177 [+0.03177, +0.03177] [+0.03177, +0.03177] | 0.0942 |
| F2|NBA | 48247 (423) | 0.9052 | M3_analytical_only | 0.30679 | 0.00246 | -0.00001 [-0.00011, +0.00009] | 0.9305 | 8 | NA NA NA | NA |
| F2|NHL | 0 | - | - | - | - | - | - | - | - | - |
| F2|POOLED | 48247 (423) | 0.9052 | M1_raw_spread_total | 0.30679 | 0.00297 | NA  | NA | 0 | NA NA NA | NA |
| F2|POOLED | 48247 (423) | 0.9052 | M2_analytical_skellam | 0.30676 | 0.00314 | +0.00003 [-0.00003, +0.00008] | 0.8977 | 0 | NA NA NA | NA |

All-rows post-fee taker ROI (bet every p>=0.85 NO rung), for reference:
- F1|NBA: -0.03017 (n=51054)
- F1|POOLED: -0.03001 (n=51056)
- F2|NBA: -0.03012 (n=48247)
- F2|POOLED: -0.03005 (n=48247)

## 4. Pass/Fail Gate
- **EDGE**: analytical-adjusted model positive post-fee taker ROI with date & game CI>0 and BH q<=0.05 in BOTH F1 and F2 -> FAIL (0 qualifying cells).
- **DEPLOYABLE FIX**: analytical Skellam beats spread+total baseline on OOS OT/blowout Brier AND downstream tail log-loss in BOTH folds (BH q<=0.05) -> FAIL.
- **Verdict: NO EDGE**.

## 5. Notes / Limits
- NHL p>=0.85 NO rungs are almost absent outside 2023-24 (253 rows in 2023-24, 2 in 2024-25, 0 in 2025-26), so NHL downstream F2 cannot be evaluated; NHL game-level OT/blowout calibration is evaluated in both folds.
- 2026-27 NBA props are not present in the frozen inputs; no F3 forward evaluation is reported.
- All models are fitted on train seasons only; calibrator features use only same-game pregame/fitted analytical values.
- No bets, trading APIs, recorder processes, or production files were touched; no raw prediction dumps retained.
