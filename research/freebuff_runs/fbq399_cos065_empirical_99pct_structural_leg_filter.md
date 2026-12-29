# FBQ-399 / CoS-065 Track 3 #5: Empirical 99%+ Structural Leg Filter

**Verdict: DEPLOYABLE FIX** (EDGE=False, DEPLOYABLE_FIX=True)

## Objective

Audit <=12 pre-registered structural zero-bust filter families across YES and NO sides (Venn-Abers lower confidence bounds, line z-score, low dispersion Var/Mean, role-player minutes/usage ceilings, high-volume starter floors, discrete support boundaries, low OT/blowout hazard, spread <= 0.05, DNP scalar-settlement exclusion) to identify a verified `>=95%-99%` empirical hit-rate universe that beats closing asks net of fees on F1, F2 and 15+ date Dec-2026 F3.

## Data & Guardrails

- Historical real-vig legs (`fs_parlay_legs.parquet`, sources ['consensus_main', 'book_contract', 'book_game_contract']; `translated_main_fair` excluded (631421 rows)): n=315237, dates=584, gids=13466; Nov 28-29 excluded (3262 rows); historical real-vig ask-fair>0.08 outlier guard excluded (21 rows); DNP joins excluded (30 rows: {'NBA_min_le0': 0, 'NBA_join_matched_frac': 1.0, 'NHL_toi_le0': 0, 'NHL_join_matched_frac': 1.0, 'NFL_snaps_le0': 30, 'NFL_join_matched_frac': 1.0}).
- Historical bands: band80 n=6309 (YES=4120, NO=2189), band90 n=2269 (YES=1966, NO=303).
- Dec-2026 F3 real Kalshi (`quote_time_log` snapshots + `results.jsonl`): results rows=28643, binary tickers=28327, scalar/DNP result tickers excluded=316; settled binary target-series legs=53206 on 18 ET slate dates (2026-12-03..2026-12-22); DNP scalar settlements excluded by binary-result gating; spread<=0.05.
- F3 bands: band80 n=17349 (YES=5484, NO=11865), band90 n=9136 (YES=2622, NO=6514); band80 mean fair=0.8858, hit=0.8875, bust=0.1125; band90 hit=0.9255, bust=0.0745.
- Maker sim: `shadow_quotes.db` read-only (`?mode=ro`), matched tickers=5413, quotes rows=899046, sim rows=10223.
- F1 (`2023-24 -> 2024-25`) and F2 (`2023-24..2024-25 -> 2025-26`) expanding walk-forward, zero gid overlap; F3 zero-refit on full history. Causal prior-date player/team/league features (UTC timestamps converted to ET slate dates). Venn-Abers calibrated p_cal/p_low from a logistic model fit on prior seasons (polynomial features: logit fair/ask, side, ask-fair, alt distance, z_line, log Var/Mean, zero mass, usage, hazard, prior_n, sport-market dummies). B=1000 game/date clustered bootstrap; BH+Holm per metric family. No raw prediction dumps.

## 1. Pre-Registered Structural Filter Families (<=12)

All family metrics below are restricted to the target ask band [0.80, 0.99) so that 0.99+ near-certainties and sub-0.80 lottery tickets cannot mask the 88-94c edge question.

| Family | Side | Definition |
|---|---|---|
| YES_VA95 | YES | YES; Venn-Abers lower confidence bound p_low >= 0.95 |
| YES_VA99 | YES | YES; Venn-Abers p_low >= 0.99 (ceiling tier) |
| YES_Z_DISP | YES | YES; z_line >= 2.5 AND Var/Mean <= 1.2 AND prior_n >= 3 |
| YES_STARTER_FLOOR | YES | YES; high-volume starter floor (NBA min_mean>=28 & pct_min24>=0.70; NHL TOI>=17.5 & pct_toi18>=0.50; NFL snap>=0.70 & ewm5_usage>=5.0) AND (z_line>=1.5 OR prior zero mass <= 0.10) |
| YES_DISCRETE_HAZARD | YES | YES; discrete support boundary (player prop line<=2.5, prior zero mass<=0.10) AND low OT/blowout hazard |
| YES_POCKET | YES | YES; composite: p_low>=0.95 & z_line>=2.5 & Var/Mean<=1.2 & low hazard |
| NO_VA95 | NO | NO; Venn-Abers lower confidence bound p_low >= 0.95 |
| NO_VA99 | NO | NO; Venn-Abers p_low >= 0.99 (ceiling tier) |
| NO_Z_DISP | NO | NO; z_line >= 2.5 AND Var/Mean <= 1.2 AND prior_n >= 3 |
| NO_ROLE_CEILING | NO | NO; role-player minutes/usage ceiling (NBA min_mean<=24 & pct_min24<=0.40; NHL TOI<=15.5 & pct_toi18<=0.25; NFL snap<=0.55 or ewm5_usage<=3.0) AND (prior zero mass>=0.25 OR low hazard) |
| NO_DISCRETE_HAZARD | NO | NO; discrete support boundary (player prop line<=2.5, prior zero mass>=0.25) AND low OT/blowout hazard |
| NO_POCKET | NO | NO; composite: p_low>=0.95 & z_line>=2.5 & Var/Mean<=1.2 & low hazard |

## 2. Causal Structural Feature Distributions

Low OT/blowout hazard is a prior team-game rate threshold at the historical median: NBA share of team games with |margin|<=5 OR >=15 <= 0.57; NHL share with |margin|<=1 OR >=3 <= 0.81; NFL |spread| in [2.5, 9.0]; NCAAB line-distance rules (total near prior mean, spread 3.5-12.5, moneyline fair 0.15-0.35 from 0.50).

| Dataset | Sport|Market | n | prior_n>=3 | z_line>=2.5 | med Var/Mean | Var/Mean<=1.2 | med zero | med usage | low hazard | starter | role ceil | discrete |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| hist | NBA|ast | 35988 | 0.915 | 0.001 | 1.154 | 0.505 | 0.083 | 27.57 | 0.439 | 0.449 | 0.179 | 0.575 |
| F3 | NBA|ast | 4484 | 0.922 | 0.028 | 1.235 | 0.438 | 0.048 | 29.46 | 0.431 | 0.556 | 0.059 | 0.222 |
| hist | NBA|pts | 38282 | 0.917 | 0.001 | 2.978 | 0.031 | 0.000 | 27.12 | 0.439 | 0.425 | 0.199 | 0.003 |
| F3 | NBA|pts | 6047 | 0.916 | 0.011 | 2.940 | 0.010 | 0.000 | 28.58 | 0.424 | 0.489 | 0.097 | 0.000 |
| hist | NBA|reb | 37876 | 0.917 | 0.002 | 1.236 | 0.424 | 0.000 | 27.18 | 0.440 | 0.429 | 0.199 | 0.225 |
| F3 | NBA|reb | 6521 | 0.920 | 0.008 | 1.312 | 0.327 | 0.008 | 28.12 | 0.436 | 0.467 | 0.111 | 0.199 |
| hist | NBA|tpm | 34146 | 0.914 | 0.000 | 1.112 | 0.546 | 0.231 | 27.53 | 0.440 | 0.450 | 0.188 | 0.908 |
| F3 | NBA|tpm | 6070 | 0.919 | 0.023 | 1.170 | 0.531 | 0.202 | 28.76 | 0.427 | 0.511 | 0.091 | 0.549 |
| hist | NCAAB|moneyline | 22056 | 1.000 | 0.000 | 1.183 | 0.704 | NA | 68.88 | 0.393 | 0.000 | 0.000 | 0.000 |
| F3 | NCAAB|moneyline | 840 | 1.000 | 0.000 | 1.233 | 0.000 | NA | 68.88 | 0.381 | 0.000 | 0.000 | 0.000 |
| hist | NCAAB|spread | 22618 | 1.000 | 0.000 | 1.183 | 0.704 | NA | 68.88 | 0.577 | 0.000 | 0.000 | 0.000 |
| F3 | NCAAB|spread | 11774 | 1.000 | 0.000 | 1.233 | 0.000 | NA | 68.88 | 0.307 | 0.000 | 0.000 | 0.000 |
| hist | NCAAB|total | 22658 | 1.000 | 0.000 | 2.459 | 0.000 | NA | 68.88 | 0.952 | 0.000 | 0.000 | 0.000 |
| F3 | NCAAB|total | 13229 | 1.000 | 0.002 | 2.503 | 0.000 | NA | 68.88 | 0.615 | 0.000 | 0.000 | 0.000 |
| hist | NFL|player_reception_yds | 41992 | 0.975 | 0.001 | 20.660 | 0.000 | 0.061 | 0.66 | 0.756 | 0.342 | 0.352 | 0.007 |
| hist | NFL|player_receptions | 19462 | 0.977 | 0.001 | 1.263 | 0.408 | 0.059 | 0.66 | 0.753 | 0.336 | 0.349 | 0.484 |
| hist | NFL|player_rush_yds | 20078 | 0.967 | 0.003 | 19.408 | 0.001 | 0.017 | 0.58 | 0.752 | 0.185 | 0.516 | 0.028 |
| hist | NHL|player_points | 10533 | 0.983 | 0.001 | 0.971 | 0.879 | 0.511 | 18.33 | 0.614 | 0.548 | 0.151 | 0.993 |
| F3 | NHL|player_points | 4241 | 0.983 | 0.004 | 0.988 | 0.955 | 0.531 | 18.05 | 0.575 | 0.503 | 0.192 | 0.983 |
| hist | NHL|player_shots_on_goal | 9548 | 0.984 | 0.000 | 1.086 | 0.726 | 0.108 | 18.35 | 0.615 | 0.554 | 0.159 | 0.877 |

## 3. OOS Metrics by Fold and Family (Target Ask Band [0.80, 0.99))

### F1 (target_n=2719, target hit=0.8385, band90_n=937, band90 hit=0.9402, band90 bust=0.0598)

| Family | n | YES/NO | mean ask | mean p_cal | realized hit | realized-ask | bust | taker ROI | ROI CI(game,date) |
|---|---:|---|---:|---:|---:|---:|---:|---:|---|
| YES_VA95 | 449 | 449/0 | 0.9702 | 0.9817 | 0.9688 | -0.0014 | 0.0312 | -0.0117 | [-0.0295, +0.0041]; [-0.0300, +0.0037] |
| YES_VA99 | 0 | 0/0 | NA | NA | NA | NA | NA | NA | NA |
| YES_Z_DISP | 0 | 0/0 | NA | NA | NA | NA | NA | NA | NA |
| YES_STARTER_FLOOR | 92 | 92/0 | 0.8169 | 0.7482 | 0.6848 | -0.1321 | 0.3152 | -0.1823 | [-0.2914, -0.0672]; [-0.3151, -0.0517] |
| YES_DISCRETE_HAZARD | 43 | 43/0 | 0.8124 | 0.7478 | 0.7442 | -0.0682 | 0.2558 | -0.1066 | [-0.2712, +0.0384]; [-0.2896, +0.0905] |
| YES_POCKET | 0 | 0/0 | NA | NA | NA | NA | NA | NA | NA |
| NO_VA95 | 3 | 0/3 | 0.9721 | 0.9835 | 1.0000 | +0.0279 | 0.0000 | NA | NA |
| NO_VA99 | 0 | 0/0 | NA | NA | NA | NA | NA | NA | NA |
| NO_Z_DISP | 1 | 0/1 | 0.8077 | 0.7846 | 1.0000 | +0.1923 | 0.0000 | NA | NA |
| NO_ROLE_CEILING | 214 | 0/214 | 0.8352 | 0.7825 | 0.8084 | -0.0268 | 0.1916 | -0.0506 | [-0.1215, +0.0180]; [-0.1263, +0.0114] |
| NO_DISCRETE_HAZARD | 90 | 0/90 | 0.8474 | 0.7891 | 0.8222 | -0.0252 | 0.1778 | -0.0469 | [-0.1515, +0.0509]; [-0.1475, +0.0490] |
| NO_POCKET | 0 | 0/0 | NA | NA | NA | NA | NA | NA | NA |

**F1 leg-count availability per night and implied parlay survival (selected legs):**

| Family | nights with any | mean/night | median | min | max | nights>=2 | nights>=3 | implied 2-leg [date CI; game CI] | implied 3-leg [date CI; game CI] | empirical 2-leg date-CI (n) | empirical 3-leg date-CI (n) |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|---|
| YES_VA95 | 103/198 | 2.27 | 1.0 | 0 | 33 | 85 | 63 | 0.9386 [[+0.9077, +0.9684]; [+0.9044, +0.9691]] | 0.9093 [[+0.8647, +0.9530]; [+0.8601, +0.9540]] | 0.9239 [+0.8773, +0.9702] (1275) | 0.8753 [+0.7916, +0.9558] (2133) |
| YES_VA99 | 0 | NA | NA | NA | NA | 0 | 0 | NA | NA | NA | NA |
| YES_Z_DISP | 0 | NA | NA | NA | NA | 0 | 0 | NA | NA | NA | NA |
| YES_STARTER_FLOOR | 26/198 | 0.46 | 0.0 | 0 | 7 | 18 | 16 | 0.4689 [[+0.3436, +0.6225]; [+0.3468, +0.5988]] | 0.3211 [[+0.2014, +0.4912]; [+0.2042, +0.4634]] | 0.4899 [+0.3021, +0.6962] (149) | 0.3551 [+0.1694, +0.6667] (138) |
| YES_DISCRETE_HAZARD | 20/198 | 0.22 | 0.0 | 0 | 6 | 9 | 7 | 0.5538 [[+0.3460, +0.8186]; [+0.3663, +0.7511]] | 0.4121 [[+0.2035, +0.7406]; [+0.2217, +0.6510]] | 0.4634 [+0.2131, +0.8711] (41) | 0.1600 [+0.0000, +0.8889] (25) |
| YES_POCKET | 0 | NA | NA | NA | NA | 0 | 0 | NA | NA | NA | NA |
| NO_VA95 | 3/198 | 0.02 | 0.0 | 0 | 1 | 0 | 0 | NA | NA | NA | NA |
| NO_VA99 | 0 | NA | NA | NA | NA | 0 | 0 | NA | NA | NA | NA |
| NO_Z_DISP | 1/198 | 0.01 | 0.0 | 0 | 1 | 0 | 0 | NA | NA | NA | NA |
| NO_ROLE_CEILING | 86/198 | 1.08 | 0.0 | 0 | 13 | 36 | 20 | 0.6535 [[+0.5520, +0.7475]; [+0.5674, +0.7393]] | 0.5283 [[+0.4101, +0.6463]; [+0.4274, +0.6356]] | 0.6634 [+0.5242, +0.7870] (407) | 0.5378 [+0.3571, +0.7286] (688) |
| NO_DISCRETE_HAZARD | 64/198 | 0.45 | 0.0 | 0 | 6 | 19 | 4 | 0.6760 [[+0.5366, +0.8187]; [+0.5455, +0.8080]] | 0.5559 [[+0.3931, +0.7407]; [+0.4029, +0.7263]] | 0.8333 [+0.4615, +0.9630] (24) | NA (6) |
| NO_POCKET | 0 | NA | NA | NA | NA | 0 | 0 | NA | NA | NA | NA |

### F2 (target_n=1877, target hit=0.8817, band90_n=921, band90 hit=0.9403, band90 bust=0.0597)

| Family | n | YES/NO | mean ask | mean p_cal | realized hit | realized-ask | bust | taker ROI | ROI CI(game,date) |
|---|---:|---|---:|---:|---:|---:|---:|---:|---|
| YES_VA95 | 428 | 428/0 | 0.9733 | 0.9769 | 0.9626 | -0.0106 | 0.0374 | -0.0212 | [-0.0412, -0.0041]; [-0.0433, -0.0018] |
| YES_VA99 | 0 | 0/0 | NA | NA | NA | NA | NA | NA | NA |
| YES_Z_DISP | 0 | 0/0 | NA | NA | NA | NA | NA | NA | NA |
| YES_STARTER_FLOOR | 0 | 0/0 | NA | NA | NA | NA | NA | NA | NA |
| YES_DISCRETE_HAZARD | 0 | 0/0 | NA | NA | NA | NA | NA | NA | NA |
| YES_POCKET | 0 | 0/0 | NA | NA | NA | NA | NA | NA | NA |
| NO_VA95 | 0 | 0/0 | NA | NA | NA | NA | NA | NA | NA |
| NO_VA99 | 0 | 0/0 | NA | NA | NA | NA | NA | NA | NA |
| NO_Z_DISP | 0 | 0/0 | NA | NA | NA | NA | NA | NA | NA |
| NO_ROLE_CEILING | 27 | 0/27 | 0.8471 | 0.7951 | 0.8148 | -0.0323 | 0.1852 | -0.0552 | [-0.2407, +0.1091]; [-0.2418, +0.1045] |
| NO_DISCRETE_HAZARD | 12 | 0/12 | 0.8499 | 0.7984 | 0.6667 | -0.1833 | 0.3333 | NA | NA |
| NO_POCKET | 0 | 0/0 | NA | NA | NA | NA | NA | NA | NA |

**F2 leg-count availability per night and implied parlay survival (selected legs):**

| Family | nights with any | mean/night | median | min | max | nights>=2 | nights>=3 | implied 2-leg [date CI; game CI] | implied 3-leg [date CI; game CI] | empirical 2-leg date-CI (n) | empirical 3-leg date-CI (n) |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|---|
| YES_VA95 | 108/196 | 2.18 | 1.0 | 0 | 16 | 81 | 62 | 0.9266 [[+0.8885, +0.9624]; [+0.8910, +0.9584]] | 0.8920 [[+0.8374, +0.9442]; [+0.8410, +0.9382]] | 0.9120 [+0.8479, +0.9631] (1238) | 0.8668 [+0.7427, +0.9629] (2260) |
| YES_VA99 | 0 | NA | NA | NA | NA | 0 | 0 | NA | NA | NA | NA |
| YES_Z_DISP | 0 | NA | NA | NA | NA | 0 | 0 | NA | NA | NA | NA |
| YES_STARTER_FLOOR | 0 | NA | NA | NA | NA | 0 | 0 | NA | NA | NA | NA |
| YES_DISCRETE_HAZARD | 0 | NA | NA | NA | NA | 0 | 0 | NA | NA | NA | NA |
| YES_POCKET | 0 | NA | NA | NA | NA | 0 | 0 | NA | NA | NA | NA |
| NO_VA95 | 0 | NA | NA | NA | NA | 0 | 0 | NA | NA | NA | NA |
| NO_VA99 | 0 | NA | NA | NA | NA | 0 | 0 | NA | NA | NA | NA |
| NO_Z_DISP | 0 | NA | NA | NA | NA | 0 | 0 | NA | NA | NA | NA |
| NO_ROLE_CEILING | 26/196 | 0.14 | 0.0 | 0 | 2 | 1 | 0 | 0.6639 [[+0.4275, +0.8668]; [+0.4444, +0.9273]] | 0.5410 [[+0.2795, +0.8070]; [+0.2963, +0.8930]] | NA (1) | NA (0) |
| NO_DISCRETE_HAZARD | 12/196 | 0.06 | 0.0 | 0 | 1 | 0 | 0 | NA | NA | NA | NA |
| NO_POCKET | 0 | NA | NA | NA | NA | 0 | 0 | NA | NA | NA | NA |

### F3 (target_n=17349, target hit=0.8875, band90_n=9136, band90 hit=0.9255, band90 bust=0.0745)

| Family | n | YES/NO | mean ask | mean p_cal | realized hit | realized-ask | bust | taker ROI | ROI CI(game,date) |
|---|---:|---|---:|---:|---:|---:|---:|---:|---|
| YES_VA95 | 1229 | 1229/0 | 0.9541 | 0.9742 | 0.9406 | -0.0135 | 0.0594 | -0.0247 | [-0.0425, -0.0078]; [-0.0405, -0.0077] |
| YES_VA99 | 0 | 0/0 | NA | NA | NA | NA | NA | NA | NA |
| YES_Z_DISP | 11 | 11/0 | 0.8918 | 0.9292 | 0.9091 | +0.0173 | 0.0909 | NA | NA |
| YES_STARTER_FLOOR | 1250 | 1250/0 | 0.8823 | 0.9085 | 0.8800 | -0.0023 | 0.1200 | -0.0154 | [-0.0377, +0.0077]; [-0.0344, +0.0111] |
| YES_DISCRETE_HAZARD | 456 | 456/0 | 0.8880 | 0.9128 | 0.8509 | -0.0371 | 0.1491 | -0.0543 | [-0.0813, -0.0263]; [-0.0785, -0.0241] |
| YES_POCKET | 0 | 0/0 | NA | NA | NA | NA | NA | NA | NA |
| NO_VA95 | 4475 | 0/4475 | 0.9539 | 0.9758 | 0.9408 | -0.0131 | 0.0592 | -0.0242 | [-0.0331, -0.0164]; [-0.0293, -0.0205] |
| NO_VA99 | 0 | 0/0 | NA | NA | NA | NA | NA | NA | NA |
| NO_Z_DISP | 223 | 0/223 | 0.9403 | 0.9675 | 0.9552 | +0.0149 | 0.0448 | 0.0050 | [-0.0223, +0.0295]; [-0.0150, +0.0248] |
| NO_ROLE_CEILING | 596 | 0/596 | 0.8954 | 0.9328 | 0.8826 | -0.0129 | 0.1174 | -0.0264 | [-0.0584, +0.0042]; [-0.0500, -0.0016] |
| NO_DISCRETE_HAZARD | 949 | 0/949 | 0.8831 | 0.9206 | 0.8872 | +0.0042 | 0.1128 | -0.0080 | [-0.0353, +0.0202]; [-0.0358, +0.0144] |
| NO_POCKET | 62 | 0/62 | 0.9519 | 0.9776 | 0.9516 | -0.0003 | 0.0484 | -0.0108 | [-0.0749, +0.0387]; [-0.0753, +0.0393] |

**F3 leg-count availability per night and implied parlay survival (selected legs):**

| Family | nights with any | mean/night | median | min | max | nights>=2 | nights>=3 | implied 2-leg [date CI; game CI] | implied 3-leg [date CI; game CI] | empirical 2-leg date-CI (n) | empirical 3-leg date-CI (n) |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|---|
| YES_VA95 | 18/18 | 68.28 | 57.0 | 4 | 173 | 18 | 18 | 0.8847 [[+0.8555, +0.9130]; [+0.8528, +0.9139]] | 0.8322 [[+0.7912, +0.8724]; [+0.7875, +0.8736]] | 0.8694 [+0.8435, +0.8997] (2451) | 0.8182 [+0.7837, +0.8583] (3009) |
| YES_VA99 | 0 | NA | NA | NA | NA | 0 | 0 | NA | NA | NA | NA |
| YES_Z_DISP | 8/18 | 0.61 | 0.0 | 0 | 3 | 2 | 1 | NA | NA | NA | NA |
| YES_STARTER_FLOOR | 15/18 | 69.44 | 42.5 | 0 | 198 | 15 | 15 | 0.7744 [[+0.7472, +0.8167]; [+0.7417, +0.8110]] | 0.6815 [[+0.6459, +0.7380]; [+0.6387, +0.7304]] | 0.7946 [+0.7555, +0.8388] (1563) | 0.7131 [+0.6680, +0.7821] (1157) |
| YES_DISCRETE_HAZARD | 14/18 | 25.33 | 15.0 | 0 | 80 | 14 | 14 | 0.7240 [[+0.6856, +0.7704]; [+0.6794, +0.7652]] | 0.6160 [[+0.5677, +0.6762]; [+0.5601, +0.6694]] | 0.7350 [+0.6887, +0.7851] (1117) | 0.6292 [+0.5449, +0.7071] (631) |
| YES_POCKET | 0 | NA | NA | NA | NA | 0 | 0 | NA | NA | NA | NA |
| NO_VA95 | 18/18 | 248.61 | 230.5 | 5 | 534 | 18 | 18 | 0.8851 [[+0.8745, +0.8929]; [+0.8703, +0.8991]] | 0.8327 [[+0.8178, +0.8438]; [+0.8118, +0.8526]] | 0.8823 [+0.8680, +0.8971] (2455) | 0.8244 [+0.8065, +0.8428] (2996) |
| NO_VA99 | 0 | NA | NA | NA | NA | 0 | 0 | NA | NA | NA | NA |
| NO_Z_DISP | 16/18 | 12.39 | 9.0 | 0 | 32 | 15 | 15 | 0.9123 [[+0.8795, +0.9460]; [+0.8644, +0.9577]] | 0.8714 [[+0.8248, +0.9200]; [+0.8037, +0.9373]] | 0.9266 [+0.9058, +0.9503] (1104) | 0.8767 [+0.8323, +0.9268] (1233) |
| NO_ROLE_CEILING | 16/18 | 33.11 | 31.0 | 0 | 75 | 16 | 16 | 0.7789 [[+0.7427, +0.8134]; [+0.7287, +0.8306]] | 0.6874 [[+0.6401, +0.7336]; [+0.6221, +0.7569]] | 0.7820 [+0.7338, +0.8278] (1858) | 0.7022 [+0.6425, +0.7620] (1934) |
| NO_DISCRETE_HAZARD | 16/18 | 52.72 | 42.0 | 0 | 130 | 16 | 16 | 0.7872 [[+0.7462, +0.8209]; [+0.7406, +0.8308]] | 0.6985 [[+0.6446, +0.7437]; [+0.6373, +0.7572]] | 0.7821 [+0.7485, +0.8161] (1698) | 0.6859 [+0.6293, +0.7364] (1509) |
| NO_POCKET | 15/18 | 3.44 | 3.0 | 0 | 11 | 13 | 10 | 0.9056 [[+0.7900, +1.0000]; [+0.7864, +1.0000]] | 0.8617 [[+0.7022, +1.0000]; [+0.6974, +1.0000]] | 0.9402 [+0.8313, +1.0000] (117) | 0.9383 [+0.7183, +1.0000] (162) |

## 4. Bust-Rate Reduction in >=90% Band vs Unfiltered Baseline

Artifact bust reduction = baseline band90 bust rate - selected band90 bust rate (positive = fewer busts). Tests use game- and date-clustered B=1000 bootstrap, BH q per metric family.

| Fold | Family | n_sel | baseline n | base mean ask | sel mean ask | baseline bust | selected bust | reduction | CI95 game | CI95 date | BH q game | BH q date |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|
| F1 | YES_VA95 | 449 | 937 | 0.9497 | 0.9702 | 0.0598 | 0.0312 | +0.0286 | [+0.0129, +0.0435] | [+0.0115, +0.0454] | 0.0044 | 0.0063 |
| F1 | NO_ROLE_CEILING | 20 | 937 | 0.9497 | 0.9368 | 0.0598 | 0.0000 | +0.0598 | [+0.0449, +0.0757] | [+0.0430, +0.0756] | 0.0044 | 0.0044 |
| F2 | YES_VA95 | 428 | 921 | 0.9496 | 0.9733 | 0.0597 | 0.0374 | +0.0223 | [+0.0061, +0.0383] | [+0.0073, +0.0387] | 0.0137 | 0.0063 |
| F3 | YES_VA95 | 1229 | 9136 | 0.9381 | 0.9541 | 0.0745 | 0.0594 | +0.0151 | [-0.0002, +0.0303] | [+0.0024, +0.0283] | 0.0579 | 0.0147 |
| F3 | YES_STARTER_FLOOR | 527 | 9136 | 0.9381 | 0.9260 | 0.0745 | 0.0740 | +0.0005 | [-0.0234, +0.0221] | [-0.0168, +0.0185] | 0.6012 | 0.6020 |
| F3 | YES_DISCRETE_HAZARD | 219 | 9136 | 0.9381 | 0.9280 | 0.0745 | 0.0822 | -0.0077 | [-0.0418, +0.0281] | [-0.0505, +0.0352] | 0.7363 | 0.6813 |
| F3 | NO_VA95 | 4475 | 9136 | 0.9381 | 0.9539 | 0.0745 | 0.0592 | +0.0153 | [+0.0099, +0.0214] | [+0.0087, +0.0205] | 0.0044 | 0.0044 |
| F3 | NO_Z_DISP | 196 | 9136 | 0.9381 | 0.9509 | 0.0745 | 0.0510 | +0.0235 | [-0.0107, +0.0525] | [+0.0014, +0.0433] | 0.1227 | 0.0462 |
| F3 | NO_ROLE_CEILING | 313 | 9136 | 0.9381 | 0.9322 | 0.0745 | 0.0671 | +0.0074 | [-0.0215, +0.0347] | [-0.0081, +0.0283] | 0.4217 | 0.2784 |
| F3 | NO_DISCRETE_HAZARD | 403 | 9136 | 0.9381 | 0.9283 | 0.0745 | 0.0868 | -0.0123 | [-0.0444, +0.0150] | [-0.0455, +0.0200] | 0.7942 | 0.7942 |
| F3 | NO_POCKET | 62 | 9136 | 0.9381 | 0.9519 | 0.0745 | 0.0484 | +0.0262 | [-0.0361, +0.0748] | [-0.0413, +0.0724] | 0.2784 | 0.2784 |

## 5. Realized-Ask and Taker-ROI Tests (Clustered CI, BH/Holm)

| Fold | Family | Metric | Cluster | n | estimate | CI95 | p | BH q | Holm p |
|---|---|---|---|---:|---:|---|---:|---:|---:|
| F1 | YES_VA95 | realized_minus_ask | game | 449 | -0.00137 | [-0.01708, +0.01430] | 0.9690 | 0.9690 | 1.0000 |
| F1 | YES_VA95 | realized_minus_ask | date | 449 | -0.00137 | [-0.01863, +0.01328] | 0.9011 | 0.9690 | 1.0000 |
| F1 | YES_STARTER_FLOOR | realized_minus_ask | game | 92 | -0.13210 | [-0.22160, -0.03824] | 0.0060 | 0.0450 | 0.1678 |
| F1 | YES_STARTER_FLOOR | realized_minus_ask | date | 92 | -0.13210 | [-0.23563, -0.02456] | 0.0160 | 0.0799 | 0.3996 |
| F1 | YES_DISCRETE_HAZARD | realized_minus_ask | game | 43 | -0.06825 | [-0.20132, +0.06183] | 0.2957 | 0.6673 | 1.0000 |
| F1 | YES_DISCRETE_HAZARD | realized_minus_ask | date | 43 | -0.06825 | [-0.23643, +0.09860] | 0.4236 | 0.7060 | 1.0000 |
| F1 | NO_ROLE_CEILING | realized_minus_ask | game | 214 | -0.02675 | [-0.08217, +0.02472] | 0.3337 | 0.6673 | 1.0000 |
| F1 | NO_ROLE_CEILING | realized_minus_ask | date | 214 | -0.02675 | [-0.08805, +0.02532] | 0.3616 | 0.6734 | 1.0000 |
| F1 | NO_DISCRETE_HAZARD | realized_minus_ask | game | 90 | -0.02520 | [-0.11249, +0.05114] | 0.5794 | 0.8961 | 1.0000 |
| F1 | NO_DISCRETE_HAZARD | realized_minus_ask | date | 90 | -0.02520 | [-0.11821, +0.05387] | 0.5974 | 0.8961 | 1.0000 |
| F2 | YES_VA95 | realized_minus_ask | game | 428 | -0.01065 | [-0.02916, +0.00574] | 0.2158 | 0.5744 | 1.0000 |
| F2 | YES_VA95 | realized_minus_ask | date | 428 | -0.01065 | [-0.03056, +0.00787] | 0.3177 | 0.6673 | 1.0000 |
| F2 | NO_ROLE_CEILING | realized_minus_ask | game | 27 | -0.03229 | [-0.21368, +0.10513] | 0.7592 | 0.9135 | 1.0000 |
| F2 | NO_ROLE_CEILING | realized_minus_ask | date | 27 | -0.03229 | [-0.18061, +0.09231] | 0.7013 | 0.9135 | 1.0000 |
| F3 | YES_VA95 | realized_minus_ask | game | 1229 | -0.01354 | [-0.02998, +0.00133] | 0.0759 | 0.2531 | 1.0000 |
| F3 | YES_VA95 | realized_minus_ask | date | 1229 | -0.01354 | [-0.02869, +0.00211] | 0.0759 | 0.2531 | 1.0000 |
| F3 | YES_STARTER_FLOOR | realized_minus_ask | game | 1250 | -0.00227 | [-0.02227, +0.01836] | 0.8112 | 0.9360 | 1.0000 |
| F3 | YES_STARTER_FLOOR | realized_minus_ask | date | 1250 | -0.00227 | [-0.01949, +0.02036] | 0.7612 | 0.9135 | 1.0000 |
| F3 | YES_DISCRETE_HAZARD | realized_minus_ask | game | 456 | -0.03708 | [-0.06159, -0.01060] | 0.0080 | 0.0480 | 0.2078 |
| F3 | YES_DISCRETE_HAZARD | realized_minus_ask | date | 456 | -0.03708 | [-0.05835, -0.01116] | 0.0060 | 0.0450 | 0.1678 |
| F3 | NO_VA95 | realized_minus_ask | game | 4475 | -0.01309 | [-0.02050, -0.00551] | 0.0020 | 0.0300 | 0.0599 |
| F3 | NO_VA95 | realized_minus_ask | date | 4475 | -0.01309 | [-0.01791, -0.00953] | 0.0020 | 0.0300 | 0.0599 |
| F3 | NO_Z_DISP | realized_minus_ask | game | 223 | +0.01489 | [-0.01299, +0.04027] | 0.2218 | 0.5744 | 1.0000 |
| F3 | NO_Z_DISP | realized_minus_ask | date | 223 | +0.01489 | [-0.00032, +0.03113] | 0.0579 | 0.2483 | 1.0000 |
| F3 | NO_ROLE_CEILING | realized_minus_ask | game | 596 | -0.01285 | [-0.04290, +0.01450] | 0.3816 | 0.6734 | 1.0000 |
| F3 | NO_ROLE_CEILING | realized_minus_ask | date | 596 | -0.01285 | [-0.03291, +0.00801] | 0.2298 | 0.5744 | 1.0000 |
| F3 | NO_DISCRETE_HAZARD | realized_minus_ask | game | 949 | +0.00417 | [-0.02055, +0.02808] | 0.7453 | 0.9135 | 1.0000 |
| F3 | NO_DISCRETE_HAZARD | realized_minus_ask | date | 949 | +0.00417 | [-0.01982, +0.02318] | 0.7413 | 0.9135 | 1.0000 |
| F3 | NO_POCKET | realized_minus_ask | game | 62 | -0.00032 | [-0.06112, +0.04569] | 0.9610 | 0.9690 | 1.0000 |
| F3 | NO_POCKET | realized_minus_ask | date | 62 | -0.00032 | [-0.06343, +0.04618] | 0.9690 | 0.9690 | 1.0000 |
| F1 | YES_VA95 | taker_roi | game | 449 | -0.01172 | [-0.02950, +0.00406] | 0.1558 | 0.2922 | 1.0000 |
| F1 | YES_VA95 | taker_roi | date | 449 | -0.01172 | [-0.02995, +0.00370] | 0.1339 | 0.2869 | 1.0000 |
| F1 | YES_STARTER_FLOOR | taker_roi | game | 92 | -0.18234 | [-0.29137, -0.06721] | 0.0020 | 0.0120 | 0.0599 |
| F1 | YES_STARTER_FLOOR | taker_roi | date | 92 | -0.18234 | [-0.31514, -0.05168] | 0.0040 | 0.0200 | 0.0999 |
| F1 | YES_DISCRETE_HAZARD | taker_roi | game | 43 | -0.10662 | [-0.27122, +0.03840] | 0.1998 | 0.3218 | 1.0000 |
| F1 | YES_DISCRETE_HAZARD | taker_roi | date | 43 | -0.10662 | [-0.28963, +0.09051] | 0.3836 | 0.5231 | 1.0000 |
| F1 | NO_ROLE_CEILING | taker_roi | game | 214 | -0.05056 | [-0.12149, +0.01800] | 0.1518 | 0.2922 | 1.0000 |
| F1 | NO_ROLE_CEILING | taker_roi | date | 214 | -0.05056 | [-0.12626, +0.01145] | 0.1299 | 0.2869 | 1.0000 |
| F1 | NO_DISCRETE_HAZARD | taker_roi | game | 90 | -0.04691 | [-0.15145, +0.05090] | 0.3556 | 0.5081 | 1.0000 |
| F1 | NO_DISCRETE_HAZARD | taker_roi | date | 90 | -0.04691 | [-0.14750, +0.04898] | 0.3437 | 0.5081 | 1.0000 |
| F2 | YES_VA95 | taker_roi | game | 428 | -0.02121 | [-0.04116, -0.00412] | 0.0140 | 0.0466 | 0.3077 |
| F2 | YES_VA95 | taker_roi | date | 428 | -0.02121 | [-0.04328, -0.00175] | 0.0360 | 0.1035 | 0.7552 |
| F2 | NO_ROLE_CEILING | taker_roi | game | 27 | -0.05517 | [-0.24074, +0.10911] | 0.5135 | 0.6162 | 1.0000 |
| F2 | NO_ROLE_CEILING | taker_roi | date | 27 | -0.05517 | [-0.24178, +0.10450] | 0.5035 | 0.6162 | 1.0000 |
| F3 | YES_VA95 | taker_roi | game | 1229 | -0.02467 | [-0.04250, -0.00777] | 0.0060 | 0.0225 | 0.1439 |
| F3 | YES_VA95 | taker_roi | date | 1229 | -0.02467 | [-0.04051, -0.00774] | 0.0060 | 0.0225 | 0.1439 |
| F3 | YES_STARTER_FLOOR | taker_roi | game | 1250 | -0.01538 | [-0.03769, +0.00771] | 0.1898 | 0.3218 | 1.0000 |
| F3 | YES_STARTER_FLOOR | taker_roi | date | 1250 | -0.01538 | [-0.03442, +0.01112] | 0.2038 | 0.3218 | 1.0000 |
| F3 | YES_DISCRETE_HAZARD | taker_roi | game | 456 | -0.05431 | [-0.08128, -0.02633] | 0.0020 | 0.0120 | 0.0599 |
| F3 | YES_DISCRETE_HAZARD | taker_roi | date | 456 | -0.05431 | [-0.07851, -0.02409] | 0.0020 | 0.0120 | 0.0599 |
| F3 | NO_VA95 | taker_roi | game | 4475 | -0.02421 | [-0.03314, -0.01637] | 0.0020 | 0.0120 | 0.0599 |
| F3 | NO_VA95 | taker_roi | date | 4475 | -0.02421 | [-0.02933, -0.02048] | 0.0020 | 0.0120 | 0.0599 |
| F3 | NO_Z_DISP | taker_roi | game | 223 | +0.00501 | [-0.02225, +0.02949] | 0.6913 | 0.7407 | 1.0000 |
| F3 | NO_Z_DISP | taker_roi | date | 223 | +0.00501 | [-0.01500, +0.02479] | 0.5734 | 0.6616 | 1.0000 |
| F3 | NO_ROLE_CEILING | taker_roi | game | 596 | -0.02637 | [-0.05843, +0.00417] | 0.0899 | 0.2248 | 1.0000 |
| F3 | NO_ROLE_CEILING | taker_roi | date | 596 | -0.02637 | [-0.05003, -0.00158] | 0.0380 | 0.1035 | 0.7592 |
| F3 | NO_DISCRETE_HAZARD | taker_roi | game | 949 | -0.00797 | [-0.03529, +0.02017] | 0.6174 | 0.6860 | 1.0000 |
| F3 | NO_DISCRETE_HAZARD | taker_roi | date | 949 | -0.00797 | [-0.03584, +0.01439] | 0.4755 | 0.6162 | 1.0000 |
| F3 | NO_POCKET | taker_roi | game | 62 | -0.01084 | [-0.07486, +0.03865] | 0.7772 | 0.7772 | 1.0000 |
| F3 | NO_POCKET | taker_roi | date | 62 | -0.01084 | [-0.07529, +0.03931] | 0.7173 | 0.7420 | 1.0000 |

## 6. F3 Real Kalshi Fill-Conditional Maker Simulation (`shadow_quotes.db` ?mode=ro)

**fill_at_L** (strict min side ask <= bid L): n=10223, fill_rate=0.3138, E[y|fill]=0.5411, E[y|no_fill]=0.4892, E[y|all]=0.5055, adverse_selection=+0.0356.

- maker ROI all filled (maker_fee0): n_filled=3208, mean_L=0.5297, hit=0.5411, ROI=+0.0215, CI game=[-0.0046, +0.0466], CI date=[+0.0003, +0.0405], p game=0.1339, p date=0.0500
- maker ROI all filled (maker_fee_stress_1.75c): n_filled=3208, mean_L=0.5297, hit=0.5411, ROI=+0.0027, CI game=[-0.0242, +0.0276], CI date=[-0.0195, +0.0229], p game=0.7932, p date=0.7373

Conditional fill rate P(fill | bid, spread, time_to_tip):

- bid_bucket: (-0.001, 0.8]: n=7658, fill=0.339, y|fill=0.462; (0.8, 0.85]: n=722, fill=0.307, y|fill=0.806; (0.85, 0.9]: n=1007, fill=0.258, y|fill=0.904; (0.9, 0.96]: n=734, fill=0.176, y|fill=0.938; (0.96, 1.0]: n=102, fill=0.029, y|fill=1.000
- spread_bucket: (-0.001000001, 0.01]: n=1065, fill=0.341, y|fill=0.336; (0.01, 0.02]: n=5309, fill=0.409, y|fill=0.555; (0.02, 0.03]: n=2636, fill=0.192, y|fill=0.610; (0.03, 0.05]: n=1213, fill=0.139, y|fill=0.598
- ttt_bucket: (240.0, 1000000000.0]: n=10223, fill=0.314, y|fill=0.541

**fill_at_L_plus_1c** (strict min side ask <= bid L+1c): n=10223, fill_rate=0.7885, E[y|fill]=0.5066, E[y|no_fill]=0.5014, E[y|all]=0.5055, adverse_selection=+0.0011.

- maker ROI all filled (maker_fee0): n_filled=8061, mean_L=0.5008, hit=0.5066, ROI=+0.0117, CI game=[+0.0046, +0.0184], CI date=[+0.0068, +0.0169], p game=0.0040, p date=0.0020
- maker ROI all filled (maker_fee_stress_1.75c): n_filled=8061, mean_L=0.5008, hit=0.5066, ROI=-0.0082, CI game=[-0.0150, -0.0013], CI date=[-0.0129, -0.0027], p game=0.0260, p date=0.0060

Conditional fill rate P(fill | bid, spread, time_to_tip):

- bid_bucket: (-0.001, 0.8]: n=7658, fill=0.815, y|fill=0.395; (0.8, 0.85]: n=722, fill=0.776, y|fill=0.839; (0.85, 0.9]: n=1007, fill=0.710, y|fill=0.898; (0.9, 0.96]: n=734, fill=0.642, y|fill=0.924; (0.96, 1.0]: n=102, fill=0.735, y|fill=1.000
- spread_bucket: (-0.001000001, 0.01]: n=1065, fill=0.989, y|fill=0.277; (0.01, 0.02]: n=5309, fill=0.941, y|fill=0.530; (0.02, 0.03]: n=2636, fill=0.603, y|fill=0.559; (0.03, 0.05]: n=1213, fill=0.347, y|fill=0.603
- ttt_bucket: (240.0, 1000000000.0]: n=10223, fill=0.789, y|fill=0.507

### Family-selected F3 maker results (fill_at_L, fee0 primary)

| Family | n matched | n filled | fill rate | y|fill | adverse sel | ROI fee0 | CI game fee0 | CI date fee0 | ROI stress 1.75c |
|---|---:|---:|---:|---:|---:|---:|---|---|---:|
| YES_VA95 | 234 | 29 | 0.124 | 0.931 | -0.0006 | +0.0011 | [-0.1157, +0.0761] | [-0.1190, +0.0739] | -0.0096 |
| YES_VA99 | 0 | 0 | NA | NA | NA | NA | NA | NA | NA |
| YES_Z_DISP | 3 | 1 | 0.333 | 0.000 | -0.6667 | NA | [NA, NA] | [NA, NA] | NA |
| YES_STARTER_FLOOR | 559 | 168 | 0.301 | 0.851 | -0.0200 | -0.0016 | [-0.0698, +0.0625] | [-0.0685, +0.0395] | -0.0133 |
| YES_DISCRETE_HAZARD | 177 | 45 | 0.254 | 0.778 | -0.0301 | -0.0838 | [-0.2445, +0.0837] | [-0.1583, +0.0447] | -0.0955 |
| YES_POCKET | 0 | 0 | NA | NA | NA | NA | NA | NA | NA |
| NO_VA95 | 450 | 84 | 0.187 | 0.940 | -0.0040 | +0.0153 | [-0.0597, +0.0801] | [-0.0492, +0.0721] | +0.0045 |
| NO_VA99 | 0 | 0 | NA | NA | NA | NA | NA | NA | NA |
| NO_Z_DISP | 25 | 4 | 0.160 | 1.000 | +0.0000 | NA | [NA, NA] | [NA, NA] | NA |
| NO_ROLE_CEILING | 67 | 16 | 0.239 | 0.875 | +0.0093 | NA | [NA, NA] | [NA, NA] | NA |
| NO_DISCRETE_HAZARD | 97 | 15 | 0.155 | 0.933 | +0.0674 | NA | [NA, NA] | [NA, NA] | NA |
| NO_POCKET | 8 | 0 | 0.000 | NA | NA | NA | [NA, NA] | [NA, NA] | NA |

Family-selected maker ROI test rows (clustered CI, BH q):

| Family | Fill tag | Fee | Cluster | n filled | ROI | CI95 | p | BH q |
|---|---|---|---|---:|---:|---|---:|---:|
| YES_VA95 | fill_at_L | maker_fee0 | game | 29 | +0.0011 | [-0.1157, +0.0761] | 0.8991 | 0.9950 |
| YES_VA95 | fill_at_L | maker_fee0 | date | 29 | +0.0011 | [-0.1190, +0.0739] | 0.9690 | 0.9950 |
| YES_VA95 | fill_at_L | maker_fee_stress_1.75c | game | 29 | -0.0096 | [-0.1215, +0.0656] | 0.8172 | 0.9950 |
| YES_VA95 | fill_at_L | maker_fee_stress_1.75c | date | 29 | -0.0096 | [-0.1134, +0.0629] | 0.8452 | 0.9950 |
| YES_VA95 | fill_at_L_plus_1c | maker_fee0 | game | 167 | +0.0031 | [-0.0356, +0.0378] | 0.8432 | 0.9950 |
| YES_VA95 | fill_at_L_plus_1c | maker_fee0 | date | 167 | +0.0031 | [-0.0322, +0.0381] | 0.8791 | 0.9950 |
| YES_VA95 | fill_at_L_plus_1c | maker_fee_stress_1.75c | game | 167 | -0.0075 | [-0.0488, +0.0265] | 0.7373 | 0.9950 |
| YES_VA95 | fill_at_L_plus_1c | maker_fee_stress_1.75c | date | 167 | -0.0075 | [-0.0412, +0.0316] | 0.6494 | 0.9950 |
| YES_STARTER_FLOOR | fill_at_L | maker_fee0 | game | 168 | -0.0016 | [-0.0698, +0.0625] | 0.9950 | 0.9950 |
| YES_STARTER_FLOOR | fill_at_L | maker_fee0 | date | 168 | -0.0016 | [-0.0685, +0.0395] | 0.9930 | 0.9950 |
| YES_STARTER_FLOOR | fill_at_L | maker_fee_stress_1.75c | game | 168 | -0.0133 | [-0.0852, +0.0491] | 0.6793 | 0.9950 |
| YES_STARTER_FLOOR | fill_at_L | maker_fee_stress_1.75c | date | 168 | -0.0133 | [-0.0768, +0.0262] | 0.6134 | 0.9950 |
| YES_STARTER_FLOOR | fill_at_L_plus_1c | maker_fee0 | game | 415 | +0.0147 | [-0.0287, +0.0523] | 0.5075 | 0.9950 |
| YES_STARTER_FLOOR | fill_at_L_plus_1c | maker_fee0 | date | 415 | +0.0147 | [-0.0120, +0.0371] | 0.3057 | 0.9950 |
| YES_STARTER_FLOOR | fill_at_L_plus_1c | maker_fee_stress_1.75c | game | 415 | +0.0031 | [-0.0367, +0.0429] | 0.8551 | 0.9950 |
| YES_STARTER_FLOOR | fill_at_L_plus_1c | maker_fee_stress_1.75c | date | 415 | +0.0031 | [-0.0238, +0.0238] | 0.8831 | 0.9950 |
| YES_DISCRETE_HAZARD | fill_at_L | maker_fee0 | game | 45 | -0.0838 | [-0.2445, +0.0837] | 0.3477 | 0.9950 |
| YES_DISCRETE_HAZARD | fill_at_L | maker_fee0 | date | 45 | -0.0838 | [-0.1583, +0.0447] | 0.1379 | 0.8677 |
| YES_DISCRETE_HAZARD | fill_at_L | maker_fee_stress_1.75c | game | 45 | -0.0955 | [-0.2516, +0.0618] | 0.2358 | 0.9670 |
| YES_DISCRETE_HAZARD | fill_at_L | maker_fee_stress_1.75c | date | 45 | -0.0955 | [-0.1751, +0.0104] | 0.0819 | 0.6553 |
| YES_DISCRETE_HAZARD | fill_at_L_plus_1c | maker_fee0 | game | 132 | -0.1000 | [-0.1753, -0.0404] | 0.0060 | 0.0599 |
| YES_DISCRETE_HAZARD | fill_at_L_plus_1c | maker_fee0 | date | 132 | -0.1000 | [-0.1666, -0.0400] | 0.0020 | 0.0400 |
| YES_DISCRETE_HAZARD | fill_at_L_plus_1c | maker_fee_stress_1.75c | game | 132 | -0.1115 | [-0.1817, -0.0469] | 0.0020 | 0.0400 |
| YES_DISCRETE_HAZARD | fill_at_L_plus_1c | maker_fee_stress_1.75c | date | 132 | -0.1115 | [-0.1936, -0.0482] | 0.0060 | 0.0599 |
| NO_VA95 | fill_at_L | maker_fee0 | game | 84 | +0.0153 | [-0.0597, +0.0801] | 0.5854 | 0.9950 |
| NO_VA95 | fill_at_L | maker_fee0 | date | 84 | +0.0153 | [-0.0492, +0.0721] | 0.6733 | 0.9950 |
| NO_VA95 | fill_at_L | maker_fee_stress_1.75c | game | 84 | +0.0045 | [-0.0723, +0.0683] | 0.8312 | 0.9950 |
| NO_VA95 | fill_at_L | maker_fee_stress_1.75c | date | 84 | +0.0045 | [-0.0590, +0.0674] | 0.9291 | 0.9950 |
| NO_VA95 | fill_at_L_plus_1c | maker_fee0 | game | 277 | +0.0131 | [-0.0244, +0.0453] | 0.4575 | 0.9950 |
| NO_VA95 | fill_at_L_plus_1c | maker_fee0 | date | 277 | +0.0131 | [-0.0416, +0.0493] | 0.5574 | 0.9950 |
| NO_VA95 | fill_at_L_plus_1c | maker_fee_stress_1.75c | game | 277 | +0.0023 | [-0.0320, +0.0365] | 0.8511 | 0.9950 |
| NO_VA95 | fill_at_L_plus_1c | maker_fee_stress_1.75c | date | 277 | +0.0023 | [-0.0483, +0.0374] | 0.8172 | 0.9950 |
| NO_ROLE_CEILING | fill_at_L_plus_1c | maker_fee0 | game | 49 | -0.0246 | [-0.1543, +0.0728] | 0.6893 | 0.9950 |
| NO_ROLE_CEILING | fill_at_L_plus_1c | maker_fee0 | date | 49 | -0.0246 | [-0.1461, +0.0610] | 0.6454 | 0.9950 |
| NO_ROLE_CEILING | fill_at_L_plus_1c | maker_fee_stress_1.75c | game | 49 | -0.0360 | [-0.1493, +0.0671] | 0.5514 | 0.9950 |
| NO_ROLE_CEILING | fill_at_L_plus_1c | maker_fee_stress_1.75c | date | 49 | -0.0360 | [-0.1537, +0.0527] | 0.4575 | 0.9950 |
| NO_DISCRETE_HAZARD | fill_at_L_plus_1c | maker_fee0 | game | 67 | +0.0611 | [-0.0189, +0.1355] | 0.1518 | 0.8677 |
| NO_DISCRETE_HAZARD | fill_at_L_plus_1c | maker_fee0 | date | 67 | +0.0611 | [-0.0547, +0.1333] | 0.2338 | 0.9670 |
| NO_DISCRETE_HAZARD | fill_at_L_plus_1c | maker_fee_stress_1.75c | game | 67 | +0.0494 | [-0.0358, +0.1217] | 0.2418 | 0.9670 |
| NO_DISCRETE_HAZARD | fill_at_L_plus_1c | maker_fee_stress_1.75c | date | 67 | +0.0494 | [-0.0662, +0.1194] | 0.3017 | 0.9950 |

## 7. Gate Evaluation

EDGE requires, for a family, across F1, F2 and F3: target n>=20, realized hit>=0.95, realized-ask>0, AND positive real-ask taker ROI with both game/date clustered CI lower>0 and BH q<=0.05 (F3 may instead pass via fill_at_L fee0 maker ROI both clusters CI>0 & q<=0.05). DEPLOYABLE FIX requires significant >=90% band bust reduction vs baseline in both F1 and F2 (both game/date clusters CI>0, BH q<=0.05).

| Family | F1 pass | F2 pass | F3 pass | Bust-fix F1/F2 | Ceiling>=99 | EDGE | DEPLOYABLE FIX |
|---|---|---|---|---|---|---|---|
| YES_VA95 | False | False | False | True/True | False | False | True |
| YES_VA99 | False | False | False | False/False | False | False | False |
| YES_Z_DISP | False | False | False | False/False | False | False | False |
| YES_STARTER_FLOOR | False | False | False | False/False | False | False | False |
| YES_DISCRETE_HAZARD | False | False | False | False/False | False | False | False |
| YES_POCKET | False | False | False | False/False | False | False | False |
| NO_VA95 | False | False | False | False/False | False | False | False |
| NO_VA99 | False | False | False | False/False | False | False | False |
| NO_Z_DISP | False | False | False | False/False | False | False | False |
| NO_ROLE_CEILING | False | False | False | True/False | False | False | False |
| NO_DISCRETE_HAZARD | False | False | False | False/False | False | False | False |
| NO_POCKET | False | False | False | False/False | False | False | False |

**Interpretation:** `YES_VA95` is the only family that passes the DEPLOYABLE FIX gate: it significantly cuts `>=90%` band bust rate vs the unfiltered baseline in F1 and F2 (game/date clusters, BH q<=0.05). However it fails EDGE in every fold because realized hit < mean ask and taker/maker ROI are not significantly positive; the bust reduction is largely a selection into ~0.97 mean-ask legs rather than net-of-fee edge. No family reaches the >=99% ceiling tier in all folds.

Detailed family gate cells (hit>=0.95, realized>ask, taker-sig, maker-sig):

| Family | Fold | n | hit | realized-ask | hit>=.95 | realized>ask | taker sig | maker sig |
|---|---|---:|---:|---:|---|---|---|---|
| YES_VA95 | F1 | 449 | 0.9688 | -0.0014 | True | False | False | False |
| YES_VA95 | F2 | 428 | 0.9626 | -0.0106 | True | False | False | False |
| YES_VA95 | F3 | 1229 | 0.9406 | -0.0135 | False | False | False | False |
| YES_VA99 | F1 | 0 | NA | NA | False | False | False | False |
| YES_VA99 | F2 | 0 | NA | NA | False | False | False | False |
| YES_VA99 | F3 | 0 | NA | NA | False | False | False | False |
| YES_Z_DISP | F1 | 0 | NA | NA | False | False | False | False |
| YES_Z_DISP | F2 | 0 | NA | NA | False | False | False | False |
| YES_Z_DISP | F3 | 11 | 0.9091 | +0.0173 | False | False | False | False |
| YES_STARTER_FLOOR | F1 | 92 | 0.6848 | -0.1321 | False | False | False | False |
| YES_STARTER_FLOOR | F2 | 0 | NA | NA | False | False | False | False |
| YES_STARTER_FLOOR | F3 | 1250 | 0.8800 | -0.0023 | False | False | False | False |
| YES_DISCRETE_HAZARD | F1 | 43 | 0.7442 | -0.0682 | False | False | False | False |
| YES_DISCRETE_HAZARD | F2 | 0 | NA | NA | False | False | False | False |
| YES_DISCRETE_HAZARD | F3 | 456 | 0.8509 | -0.0371 | False | False | False | False |
| YES_POCKET | F1 | 0 | NA | NA | False | False | False | False |
| YES_POCKET | F2 | 0 | NA | NA | False | False | False | False |
| YES_POCKET | F3 | 0 | NA | NA | False | False | False | False |
| NO_VA95 | F1 | 3 | 1.0000 | +0.0279 | False | False | False | False |
| NO_VA95 | F2 | 0 | NA | NA | False | False | False | False |
| NO_VA95 | F3 | 4475 | 0.9408 | -0.0131 | False | False | False | False |
| NO_VA99 | F1 | 0 | NA | NA | False | False | False | False |
| NO_VA99 | F2 | 0 | NA | NA | False | False | False | False |
| NO_VA99 | F3 | 0 | NA | NA | False | False | False | False |
| NO_Z_DISP | F1 | 1 | 1.0000 | +0.1923 | False | False | False | False |
| NO_Z_DISP | F2 | 0 | NA | NA | False | False | False | False |
| NO_Z_DISP | F3 | 223 | 0.9552 | +0.0149 | True | True | False | False |
| NO_ROLE_CEILING | F1 | 214 | 0.8084 | -0.0268 | False | False | False | False |
| NO_ROLE_CEILING | F2 | 27 | 0.8148 | -0.0323 | False | False | False | False |
| NO_ROLE_CEILING | F3 | 596 | 0.8826 | -0.0129 | False | False | False | False |
| NO_DISCRETE_HAZARD | F1 | 90 | 0.8222 | -0.0252 | False | False | False | False |
| NO_DISCRETE_HAZARD | F2 | 12 | 0.6667 | -0.1833 | False | False | False | False |
| NO_DISCRETE_HAZARD | F3 | 949 | 0.8872 | +0.0042 | False | True | False | False |
| NO_POCKET | F1 | 0 | NA | NA | False | False | False | False |
| NO_POCKET | F2 | 0 | NA | NA | False | False | False | False |
| NO_POCKET | F3 | 62 | 0.9516 | -0.0003 | True | False | False | False |

## 8. Limitations

- Historical `fs_parlay_legs.parquet` has no bid column; the exact `spread <= 0.05` liquidity filter is applied to F3 real Kalshi `ask - bid`. For historical real-vig consensus rows we apply only an outlier guard `ask - fair <= 0.08` (ask-fair includes vig, not pure spread) so that legitimate 88-94c consensus legs (especially high-vig NFL/NHL NO props) are not discarded.
- Historical NCAAB real-vig legs begin in 2024-25, so F1 trains without NCAAB rows; F1 NCAAB Venn-Abers calibration is extrapolated from NBA/NFL/NHL.
- F3 settled binary results only cover NBA props, NHL points and NCAAB game/spread/total (no NFL/NHL SOG settled results in `results.jsonl`); families that exclude NCAAB (starter/role/discrete) therefore have thin or empty F3 coverage by construction.
- `shadow_quotes.db` starts in Dec-2026 and does not cover every F3 slate date, so maker sim coverage is a subset of F3 settled legs.
- No live wiring, no bets, no RFQ/Kalshi order calls, no writes outside `research/freebuff_runs/`.

## 9. Artifacts & Hygiene

- Script: `fbq399_cos065_empirical_99pct_structural_leg_filter.py`; JSON: `fbq399_cos065_empirical_99pct_structural_leg_filter.json`; Report: `fbq399_cos065_empirical_99pct_structural_leg_filter.md`.
- Read-only derived parquet inputs and read-only SQLite `?mode=ro` on `shadow_quotes.db`; no `master.db`/`pm.db`/`snapshots.db`/WAL/SHM access; no raw prediction dumps retained; no bets/APIs/secrets/live processes.
