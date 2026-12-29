# FBQ-038 — Sealed Pre-Registered Forward-Test Design: Date-Clustered Power Analysis for Leg Filters

**Verdict: DEPLOYABLE FIX.** The pre-registration protocol (minimum slates, O'Brien-Fleming looks, kill rules) is fully specified and its date-clustered test is empirically calibrated on held-out season templates (FPR within nominal ±2pp in 8/9 primary validations). No leg filter earns EDGE: all historical slices use proxy prices and are negative vs ask; Dec 2026 real-ask slices sit far below the required slates. DEPLOYABLE FIX = binding forward-test protocol, not a betting edge.

## Hypothesis

FBQ-024: real-ticket NO miss0 +5.90pp (n=105) was date-driven (Dec 10+16 = 56/105 legs, all hits; excluding both +1.96pp, n=49; held-out baseline -0.75pp, n=399). If leg outcomes correlate within date/game, effective n is dates, not legs, and 16-day windows are far too small to confirm +2pp. This study estimates intra-date/intra-game ICC per sport×season×filter, computes date-clustered slates-needed for +1/+2/+3/+6pp at 80% power (α=0.05 two-sided), quantifies best-of-K selection FPR after 16 slates, and seals a pre-registration template validated walk-forward.

## Data

- Primary: `fs_parlay_legs.parquet` (949971 rows after excluding 2026-11-28/29: 0 excluded there, 184 in forward file), proxy asks (`translated_main_fair`/`book_contract`/`consensus_main`/`book_game_contract`) — labelled proxies throughout; proxy ROI never earns EDGE. Columns used: sport, season, date, gid, side, ask, fair→p_model, hit, f_prior_miss, alt_dist.

- Secondary (zero-refit sanity only): `fs_parlay_forward_legs.parquet` Dec 1–16 2026 `kalshi_ask` (24064 legs) and `fbq024_dec_legs.parquet` (selected/non-selected NO miss0, real asks). Never split Dec 1–16 into train/test.

- Fees: exact Kalshi taker fee per $1 contract `ceil(7*a*(1-a))/100`; ROI1 = Σ(y−a−fee)/Σ(a+fee). CIs: date- and game-clustered bootstrap, B=2000. BH+Holm over all 30 registered real-data edge tests (incl. Dec slices).

## Folds (primary walk-forward)

Train 2023-24 → test 2024-25; train 2023-24+2024-25 → test 2025-26 (NCAAB: train 2024-25 → test 2025-26 only, no 2023-24 season on disk). Zero gid overlap within sport verified per fold (`fold_checks` in JSON: all clean=True). Variance components for S_proto come from train only; test-season templates (asks/cluster sizes) are used only to simulate the held-out FPR/power of the train-derived protocol.

SLATE = a date with ≥1 leg passing the registered filter. 16 slates ≈ a 16-day window only if the filter fires daily.

## Results — ICC (pooled seasons; full per-season table in JSON)

| sport | filter | n | dates | legs/date | tau_date | tau_gamew | ICC_date | ICC_game | DEFF@mean m |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | NO_miss0 | 48411 | 467 | 103.7 | 0.0253 | 0.0302 | 0.0126 | 0.0306 | 2.29 |
| NBA | NO_highalt2 | 316818 | 476 | 665.6 | 0.0249 | 0.0320 | 0.0056 | 0.0149 | 4.73 |
| NBA | ask8095 | 224386 | 476 | 471.4 | 0.0185 | 0.0205 | 0.0030 | 0.0068 | 2.43 |
| NBA | NO_miss0_ask8095 | 6877 | 454 | 15.1 | 0.0682 | 0.0679 | 0.0386 | 0.0768 | 1.55 |
| NBA | NO_all | 463141 | 476 | 973.0 | 0.0255 | 0.0334 | 0.0044 | 0.0120 | 5.29 |
| NFL | NO_miss0 | 0 | 0 | — | — | — | — | — | not estimable |
| NFL | NO_highalt2 | 12071 | 145 | 83.2 | 0.0448 | 0.0755 | 0.0084 | 0.0324 | 1.69 |
| NFL | ask8095 | 1925 | 101 | 19.1 | 0.0000 | 0.0465 | -0.0047 | 0.0067 | 0.92 |
| NFL | NO_miss0_ask8095 | 0 | 0 | — | — | — | — | — | not estimable |
| NFL | NO_all | 41038 | 145 | 283.0 | 0.0495 | 0.0767 | 0.0101 | 0.0343 | 3.84 |
| NHL | NO_miss0 | 0 | 0 | — | — | — | — | — | not estimable |
| NHL | NO_highalt2 | 0 | 0 | — | — | — | — | — | not estimable |
| NHL | ask8095 | 427 | 86 | 5.0 | 0.0904 | 0.0000 | 0.0623 | 0.0593 | 1.25 |
| NHL | NO_miss0_ask8095 | 0 | 0 | — | — | — | — | — | not estimable |
| NHL | NO_all | 10151 | 291 | 34.9 | 0.0738 | 0.0034 | 0.0232 | 0.0233 | 1.79 |
| NCAAB | NO_miss0 | 0 | 0 | — | — | — | — | — | not estimable |
| NCAAB | NO_highalt2 | 0 | 0 | — | — | — | — | — | not estimable |
| NCAAB | ask8095 | 2808 | 280 | 10.0 | 0.0000 | 0.0000 | -0.0045 | 0.0000 | 0.96 |
| NCAAB | NO_miss0_ask8095 | 0 | 0 | — | — | — | — | — | not estimable |
| NCAAB | NO_all | 34143 | 298 | 114.6 | 0.0218 | 0.1524 | 0.0021 | 0.1047 | 1.24 |

NO_miss0 is undefined outside NBA (f_prior_miss all-NaN there); NO_highalt2 is near-empty in NHL/NCAAB. ICCs look small (0.001–0.08) but DEFF = 1+(m−1)·ICC ranges 0.68–5.88 across estimable sport×season×filter cells at historical legs/date, so naive leg-count CIs understate SEs by up to √5.88.

## Results — slates needed (pooled templates, MC reps=2000, date-clustered t, α=0.05 two-sided, 80% power)

| slice | legs/date (med) | tau_d | +1pp nom (eff) S80 | +2pp S80 | +3pp S80 | +6pp S80 | power@16 (+2pp) | power@7 (+2pp) | analytic S80 (+2pp) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA_NO_miss0 | 103.7 (94) | 0.025 | 68.7 (0.913396) | 22.9 | 12.1 | ≤7 | 0.705 | 0.4805 | 20.7 |
| NBA_NO_miss0_ask8095_ticket | 15.1 (10) | 0.068 | >384 (1.0) | 278.5 | 109.5 | 18.0 | 0.2315 | 0.214 | 256.5 |
| NBA_NO_highalt2 | 665.6 (686) | 0.025 | 85.4 (0.978947) | 24.9 | 13.2 | ≤7 | 0.6055 | 0.3025 | 20.4 |
| NBA_ask8095 | 471.4 (490) | 0.018 | 63.8 (1.0) | 17.7 | 10.1 | ≤7 | 0.7625 | 0.3565 | 14.5 |
| NFL_NO_highalt2 | 83.2 (32) | 0.045 | >384 (1.0) | 170.4 | 76.4 | 20.0 | 0.1585 | 0.1215 | 158.4 |
| NFL_ask8095 | 19.1 (8) | 0.000 | >384 (1.0) | 148.1 | 63.3 | 16.1 | 0.1895 | 0.13 | 139.0 |
| NHL_NOall | 34.9 (34) | 0.074 | >384 (0.999993) | 246.0 | 110.9 | 29.3 | 0.105 | 0.067 | 237.1 |
| NHL_ask8095 | 5.0 (5) | 0.090 | >384 (1.0) | >384 | 204.0 | 42.3 | 0.143 | 0.146 | 482.8 |
| NCAAB_NOall | 114.6 (89) | 0.022 | 273.2 (1.0) | 71.5 | 32.2 | 11.3 | 0.2695 | 0.1345 | 67.7 |
| NCAAB_ask8095 | 10.0 (8) | 0.000 | >384 (1.0) | 188.0 | 78.5 | 18.5 | 0.166 | 0.1225 | 177.0 |

Ticket-realistic NBA slice (NO miss0 & ask 0.80–0.95, ~15 legs/date like Dec selected): S80(+2pp)=278.5 slates, S80(+1pp)=>384, S80(+6pp)=18.0; power at 16 slates for +2pp is only 0.2315. Historical-universe NBA NO_miss0 (~104 legs/date, asks≈0.97) cannot even express +6pp (effective +6pp nominal = 2.31 pp after clipping at 1) — its S80(+2pp)=22.9 is a universe-density number, NOT a ticket-deployment number. Tau×1.5 sensitivity (ticket): S80(+2pp)=377.6.

## Results — real-data edge tests per season + pooled OOS (proxy prices unless Dec)

| variant | n | dates | hit% | edge pp | edge 95% CI date | edge 95% CI game | ROI1 post-fee | p (date-t) | BH q |
|---|---:|---:|---:|---:|---|---|---:|---:|---:|
| NBA_NO_miss0_test2024-25 | 15586 | 162 | 94.78 | -2.47 | [-3.2155000000000005, -1.7909000000000002] | [-3.0604, -1.8922999999999999] | -3.54% | 0 | 0.000 |
| NBA_NO_miss0_test2025-26 | 13737 | 161 | 95.16 | -2.38 | [-2.8872, -1.9068999999999998] | [-2.9053, -1.8627] | -3.44% | 0 | 0.000 |
| NBA_NO_miss0_pooledOOS | 29323 | 323 | 94.96 | -2.43 | [-2.9009, -2.0084999999999997] | [-2.8183, -2.0244] | -3.50% | 0 | 0.000 |
| NBA_NO_miss0_ask8095_test2024-25 | 1975 | 158 | 85.52 | -5.63 | [-8.3663, -3.0352] | [-7.9458, -3.5318] | -7.24% | 2.6e-05 | 0.000 |
| NBA_NO_miss0_ask8095_test2025-26 | 1484 | 155 | 86.25 | -5.32 | [-7.5628, -3.0484] | [-7.582999999999999, -2.9475000000000002] | -6.85% | 1.1e-05 | 0.000 |
| NBA_NO_miss0_ask8095_pooledOOS | 3459 | 313 | 85.83 | -5.50 | [-7.201499999999999, -3.8811] | [-7.140499999999999, -3.8612] | -7.07% | 0 | 0.000 |
| NBA_NO_highalt2_test2024-25 | 110295 | 162 | 86.05 | -0.89 | [-1.3088, -0.45030000000000003] | [-1.3101, -0.5099] | -2.50% | 5.4e-05 | 0.000 |
| NBA_NO_highalt2_test2025-26 | 106715 | 161 | 86.14 | -0.69 | [-1.1426, -0.259] | [-1.1434, -0.25270000000000004] | -2.28% | 0.002107 | 0.004 |
| NBA_NO_highalt2_pooledOOS | 217010 | 323 | 86.09 | -0.79 | [-1.0811, -0.49300000000000005] | [-1.0975000000000001, -0.48589999999999994] | -2.40% | 0 | 0.000 |
| NBA_ask8095_test2024-25 | 78295 | 162 | 86.99 | -0.67 | [-1.0335, -0.3124] | [-1.0168, -0.33549999999999996] | -2.08% | 0.000435 | 0.001 |
| NBA_ask8095_test2025-26 | 75045 | 161 | 87.32 | -0.32 | [-0.6665, 0.0005] | [-0.6681999999999999, 0.0103] | -1.69% | 0.06439 | 0.097 |
| NBA_ask8095_pooledOOS | 153340 | 323 | 87.16 | -0.50 | [-0.7372, -0.2429] | [-0.747, -0.25370000000000004] | -1.89% | 0.000108 | 0.000 |
| NFL_NO_highalt2_test2024-25 | 3722 | 51 | 53.65 | -3.53 | [-5.8508, -1.0253] | [-5.623, -1.5306] | -9.29% | 0.007481 | 0.014 |
| NFL_NO_highalt2_test2025-26 | 3878 | 48 | 52.53 | -0.75 | [-2.4382, 0.8876999999999999] | [-2.8681, 1.1729] | -4.98% | 0.4037 | 0.466 |
| NFL_NO_highalt2_pooledOOS | 7600 | 99 | 53.08 | -2.11 | [-3.7197, -0.6371] | [-3.5059, -0.6773] | -7.16% | 0.008434 | 0.015 |
| NFL_ask8095_test2024-25 | 746 | 50 | 71.58 | -10.27 | [-13.8035, -6.61] | [-14.0739, -6.387099999999999] | -14.32% | 2e-06 | 0.000 |
| NFL_ask8095_test2025-26 | 7 | 7 | 100.00 | +15.22 | [12.6184, 17.8003] | [12.8168, 17.7606] | +16.00% | 5.8e-05 | 0.000 |
| NFL_ask8095_pooledOOS | 753 | 57 | 71.85 | -10.04 | [-13.416, -6.0918] | [-13.9813, -6.392499999999999] | -14.03% | 2e-06 | 0.000 |
| NHL_NO_all_test2024-25 | 3035 | 96 | 52.39 | -1.95 | [-4.2334, 0.43670000000000003] | [-4.326499999999999, 0.4053] | -7.01% | 0.1093 | 0.156 |
| NHL_NO_all_test2025-26 | 3093 | 92 | 54.64 | +0.07 | [-2.0348, 2.1260999999999997] | [-2.165, 2.2974] | -3.41% | 0.9472 | 0.947 |
| NHL_NO_all_pooledOOS | 6128 | 188 | 53.52 | -0.93 | [-2.5282, 0.6760999999999999] | [-2.5322999999999998, 0.5867] | -5.19% | 0.2551 | 0.306 |
| NHL_ask8095_test2024-25 | 12 | 6 | 75.00 | -11.28 | [-56.3181, 8.1668] | [-56.508100000000006, 8.5251] | -14.48% | 0.5528 | 0.592 |
| NHL_ask8095_test2025-26 | 2 | 2 | 100.00 | +17.62 | [15.2439, 20.0] | [15.2439, 20.0] | +19.22% | 0.1201 | 0.164 |
| NHL_ask8095_pooledOOS | 14 | 8 | 78.57 | -7.15 | [-39.8078, 10.264199999999999] | [-38.650600000000004, 9.623] | -9.84% | 0.6232 | 0.645 |
| NCAAB_NO_all_test2025-26 | 16972 | 147 | 43.53 | -2.31 | [-3.0861, -1.5464] | [-3.1325, -1.5091] | -8.88% | 0 | 0.000 |
| NCAAB_ask8095_test2025-26 | 1400 | 139 | 85.93 | -1.76 | [-3.6603999999999997, 0.0729] | [-3.5398, 0.1291] | -3.33% | 0.06376 | 0.097 |

Every historical slice is negative vs proxy ask (edge <0, ROI1<0); pooled NBA NO_miss0 headline: edge -2.43pp, ROI1 -3.50% (see JSON `headline_claim` for frozen-evaluator flat-$1 numbers). No slice passes EDGE gates (proxy prices bar EDGE in any case).

## Walk-forward FPR validation (train taus → test templates)

| slice | fold | test | S_proto (+2pp train, ≥32) | FPR@S_proto | FPR@16 | power@S_proto (+2pp sim) | in [3%,7%]? | tau_d train→test |
|---|---|---|---:|---:|---:|---:|---|---:|
| NBA_NO_miss0 | WF1 | 2024-25 | 32 | 0.071 | 0.0725 | 0.915 | False | 0.024→0.030 |
| NBA_NO_miss0 | WF2 | 2025-26 | 32 | 0.059 | 0.067 | 0.917 | True | 0.027→0.022 |
| NBA_NO_miss0_ask8095_ticket | WF1 | 2024-25 | 185 | 0.050 | 0.082 | 0.738 | True | 0.055→0.081 |
| NBA_NO_miss0_ask8095_ticket | WF2 | 2025-26 | 232 | 0.052 | 0.0965 | 0.755 | True | 0.065→0.080 |
| NFL_NO_highalt2 | WF1 | 2024-25 | 113 | 0.045 | 0.06 | 0.720 | True | 0.036→0.058 |
| NFL_NO_highalt2 | WF2 | 2025-26 | 159 | 0.059 | 0.0635 | 0.793 | True | 0.047→0.034 |
| NHL_NOall | WF1 | 2024-25 | 223 | 0.052 | 0.05 | 0.697 | True | 0.076→0.080 |
| NHL_NOall | WF2 | 2025-26 | 245 | 0.050 | 0.043 | 0.768 | True | 0.078→0.064 |
| NCAAB_NOall | WF1 | 2025-26 | 69 | 0.054 | 0.049 | 0.811 | True | 0.022→0.021 |

Pass rule (pre-specified): ≥8/9 primary validations in [3%,7%] and max FPR ≤9% → True (8/9 in band, max 0.071). At S=16 the same test runs hot (FPR 4.3–9.7%, mean 6.5%; see FPR@16) — the quantitative reason 16-slate windows cannot seal a filter.

## Dec 2026 forward sanity check (zero-refit, real asks)

| variant | n | dates | hit% | edge pp | edge 95% CI date | edge 95% CI game | ROI1 post-fee | p (date-t) | BH q |
|---|---:|---:|---:|---:|---|---|---:|---:|---:|
| DEC2026_selected_NO_miss0_real | 105 | 7 | 96.19 | +5.90 | [1.2529000000000001, 8.754199999999999] | [2.4223000000000003, 8.8095] | +5.32% | 0.03968 | 0.066 |
| DEC2026_nonselected_NO_miss0_real | 399 | 11 | 91.73 | -0.75 | [-2.4107, 1.6650000000000003] | [-3.4711, 2.1302000000000003] | -1.94% | 0.5036 | 0.560 |
| DEC2026_forward_NBA_NO_ask8095_real | 2845 | 12 | 86.57 | -1.60 | [-3.4686000000000003, 0.6492] | [-2.9349, -0.17570000000000002] | -3.06% | 0.1944 | 0.243 |
| DEC2026_forward_pooled_NO_ask8095_real | 6605 | 16 | 87.16 | -1.27 | [-2.6637999999999997, 0.28900000000000003] | [-2.3092, -0.21450000000000002] | -2.67% | 0.1483 | 0.193 |

Dec selected NO miss0 reproduces FBQ-024 (+5.90pp, n=105, 7 dates) but 7 dates is ≪ S80(+2pp)=278.5 and ≪ even S80(+6pp)=18.0 for the ticket slice — the Dec window is a sanity check with power 0.214 for +2pp at 7 slates, not a confirmation. Excluding Dec 10+16 leaves n=49 (FBQ-024). Forward Dec NO ask80–95 slices are negative vs real asks and likewise below S_min.

## Multiplicity — "pick the best filter after 16 slates"

Gaussian-copula FWER for max-|Z| over K filters (ρ=0 independent = upper bound; ρ=0.5 overlapping filters). Analytic independent FWER = 1−0.95^K.

| slice | S | ρ | K=10 FWER (E[max edge]) | K=50 FWER | K=200 FWER |
|---|---:|---:|---:|---:|---:|
| NBA_NO_miss0_ask8095_ticket | S16 | 0.0 | 0.403 (+4.40pp) | 0.924 | 1.000 |
| NBA_NO_miss0_ask8095_ticket | S32 | 0.0 | 0.403 (+3.11pp) | 0.924 | 1.000 |
| NBA_NO_miss0_ask8095_ticket | S16 | 0.5 | 0.281 (+3.12pp) | 0.620 | 0.905 |
| NBA_NO_miss0_ask8095_ticket | S32 | 0.5 | 0.281 (+2.20pp) | 0.620 | 0.905 |
| NBA_NO_miss0 | S16 | 0.0 | 0.403 (+0.89pp) | 0.924 | 1.000 |
| NBA_NO_miss0 | S32 | 0.0 | 0.403 (+0.63pp) | 0.924 | 1.000 |
| NBA_NO_miss0 | S16 | 0.5 | 0.281 (+0.63pp) | 0.620 | 0.905 |
| NBA_NO_miss0 | S32 | 0.5 | 0.281 (+0.45pp) | 0.620 | 0.905 |

At K=200 the independent-filter FWER is ≈1.0 and the expected best spurious edge after 16 ticket slates is several pp — the FBQ-024 +5.90pp pattern is entirely consistent with best-of-many selection on a handful of dates. Bonferroni α/K and Holm are mandatory; interim best-picks invalidate a registration.

## Sealed pre-registration template (full JSON in `pre_registration_template`)

- Example filter (NBA ticket): `{"sport": "NBA", "family": "NO_miss0_ask80_95", "side": "NO", "f_prior_miss_max": 0.0, "ask_min": 0.8, "ask_max": 0.95, "price_source_required": "kalshi_ask", "legs": "all legs passing filter on a slate; slate=date with >=1 selected leg", "fee": "ceil(7*a*(1-a))/100 dollars per $1-face contract, taker"}` sha256 `c0f044f2a3b0a2ee…`

- Minimum slates (train 2023-24+2024-25 analytic, floored at 32): +1pp=1015, +2pp=232, +3pp=94, +6pp=32.

- Looks: 4 O'Brien-Fleming (Lan–DeMets) at 25/50/75/100% of S_min(+2pp), z-boundaries [4.34, 2.96, 2.36, 2.02] (cumulative α computed 0.0494).

- Kill rules: futility if conditional power (+2pp) <20% at look≥2, or upper 95% date CI <+1pp at ≥50% info; drift pause if trailing-16 median legs/slate <50% of train or >5% legs not `kalshi_ask`.

- Success only at a boundary crossing on executable asks with date-clustered CIs >0 (edge and post-fee ROI1), n≥50, BH q≤0.05 across registered variants.

## Verdict

**DEPLOYABLE FIX.** Protocol validated walk-forward and fully specified; no filter edge (proxy negatives + underpowered Dec real-ask sanity). Frozen evaluator run on all 30 variants; blind_recompute on headline slice: PROMOTE_OK (n=29323). Artifacts: `fbq038_forward_test_power.py/.json/.md`, `fbq038_forward_test_power_preds.csv`, `fbq038_work/variant_preds/`.

## Limitations

- Historical asks are proxies (translated_main_fair/book_contract/consensus_main); power/FPR use asks as the price scale, so slates-needed transfer to executable Kalshi asks only if ask distributions and legs/slate are similar. Dec real-ask sanity slices are the executable-price check and are far below S_min.

- Probability-scale date/game shocks with mean-preserving bias correction; nominal +6pp is capped by ask (effective delta reported). Normal/Binomial group generation approximates Poisson-binomial within groups via group-mean p.

- tau estimates are moment estimators on residuals; S>=32 floor and tau_x1.5 sensitivity guard against under-estimated cluster variance. Families undefined/insufficient for a sport (e.g. NO_miss0 outside NBA, NHL ask8095 historical n=427) are reported as not estimable, not zero.

- Multiplicity FWER uses a Gaussian copula for filter test statistics (rho=0 upper bound, rho=0.5 intermediate); real overlapping filters lie between.

- fbq029_oos_predictions.parquet was not used for fitting (fs_parlay is the canonical panel; fbq029 folds are a prior study's calibrated variants).


## 5-line summary

1. OOS metric: pooled walk-forward NBA NO_miss0 (proxy) edge -2.43pp, ROI1 -3.50%, n=29323, 323 dates; ticket slice S80(+2pp)=278.5 slates (power@16=0.2315).

2. 95% CI: headline edge date-cluster [-2.9009, -2.0084999999999997]pp, game [-2.8183, -2.0244]pp; BH q=0.0 over 30 tests.

3. Mechanism: date/game shocks (tau_d up to ~7pp on ticket legs) + best-of-K selection after 16 slates (FWER→1 at K=200 independent) manufacture +6pp mirages; effective n is dates.

4. Verdict: DEPLOYABLE FIX — sealed protocol (S_min≥32 floor, OBF-4 looks, kill rules) calibrated 8/9 folds in [3%,7%]; no EDGE (proxies negative, Dec real asks underpowered).

5. Artifacts: fbq038_forward_test_power.md/.json/.py, fbq038_forward_test_power_preds.csv (blind PROMOTE_OK).
