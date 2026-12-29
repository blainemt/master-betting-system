# FBQ-363: Coach Stint/Substitution Schedules & Blowout Garbage-Time Minutes Mixture Model (NBA)

- **Verdict:** **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)
- **Generated:** 2026-12-23T12:16:35-0800
- **Mechanism:** team (= coach proxy) rotation/hazard parameters from prior games + 3-component minutes mixture (normal / blowout pull-or-garbage / OT) convolved with NB2/ZINB per-minute stat distributions; zero tabular GBDT, zero FBQ-316 recycling.

## 1. Data & coverage audit

- Historical panel: `fs_nba_base.parquet` rows=73146, seasons={'2024-25': 25016, '2023-24': 24582, '2025-26': 23548}, gids=1284; Nov 28-29 excluded.
- Player-games for priors: `data/nba_factors/player_features.pkl` rows=78215; team-games: `data/nba_factors/team_games.pkl` rows=7302.
- Coach identity: **no coach id field exists in local table schemas**; franchise team is used as the coach proxy (30 teams), with per-team shrunk pull thresholds and prior team OT/blowout/Q4 rates.
- PBP (substitution events) coverage: 1237 games (2025-26), 76705 substitution events, median stint interval=110.0s; Q4 starter-pull median seconds remaining {'close_lt8': 320.0, 'mid_8_15': 278.0, 'blow_ge15': 241.0}.
- Dec-2026 real Kalshi panel: `data/real_kalshi_combos.jsonl` Dec-2026 NBA legs, settled from `data/raw/nba_box/`, DNP excluded, live excluded, spread<=0.05 filter. Liquid settleable legs n=202.

## 2. Structural parameters (estimated on each fold's training seasons only)

- **F1** train=['2023-24']: beta_ot=[-3.204, -0.022, 3.233], beta_blow=[-0.359, -0.0, 0.21], s_star_league=20.00, c_start=-0.470, c_bench=0.697, blow_rate_train=0.432, ot_rate_train=0.038; dispersion={'pts': 8.0, 'reb': 50.0, 'ast': 20.0, 'tpm': 30.0}, pi={'pts': 0.058, 'reb': 0.0, 'ast': 0.0, 'tpm': 0.006}.
- **F2** train=['2023-24', '2024-25']: beta_ot=[-3.165, -0.007, 2.018], beta_blow=[-0.454, 0.013, 0.223], s_star_league=20.00, c_start=-0.316, c_bench=0.409, blow_rate_train=0.437, ot_rate_train=0.042; dispersion={'pts': 8.0, 'reb': 50.0, 'ast': 30.0, 'tpm': 30.0}, pi={'pts': 0.06, 'reb': 0.0, 'ast': 0.0, 'tpm': 0.0}.

## 3. Out-of-sample head-to-head vs closing market B1 and rolling-average baseline

| Fold | Model | n | Brier model | Brier market | LL model | LL market | dBrier | dBrier gid CI95 | dBrier date CI95 | dLL | dLL gid CI95 | dLL date CI95 |
|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|---|---|
| F1 | MIX (structural) | 332797 | 0.13813 | 0.12957 | 0.41891 | 0.39692 | +0.00857 | [+0.00751, +0.00971] | [+0.00738, +0.00990] | +0.02199 | [+0.01860, +0.02529] | [+0.01840, +0.02605] |
| F1 | RA (rolling-avg) | 332797 | 0.13826 | 0.12957 | 0.41953 | 0.39692 | +0.00869 | [+0.00762, +0.00981] | [+0.00737, +0.01000] | +0.02261 | [+0.01938, +0.02605] | [+0.01891, +0.02695] |
| F2 | MIX (structural) | 314936 | 0.14339 | 0.13066 | 0.43496 | 0.40000 | +0.01273 | [+0.01149, +0.01397] | [+0.01136, +0.01391] | +0.03496 | [+0.03118, +0.03865] | [+0.03135, +0.03842] |
| F2 | RA (rolling-avg) | 314936 | 0.14354 | 0.13066 | 0.43577 | 0.40000 | +0.01288 | [+0.01165, +0.01420] | [+0.01161, +0.01407] | +0.03577 | [+0.03211, +0.03950] | [+0.03233, +0.03904] |

### Structural mixture vs rolling-average baseline (same NB2/ZINB convolution, single normal minutes component)

| Fold | MIX dBrier vs B1 | RA dBrier vs B1 | MIX dBrier - RA dBrier | MIX dLL - RA dLL |
|---|---:|---:|---:|---:|
| F1 | +0.00857 | +0.00869 | -0.00013 | -0.00062 |
| F2 | +0.01273 | +0.01288 | -0.00015 | -0.00081 |

### Tail ECE (market-implied 80-99% band) and rung split

| Fold | tail n | tail ECE model | tail ECE market | tail Brier model | tail Brier market | main n | main dBrier | alt n | alt dBrier |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 | 110608 | 0.04058181596028522 | 0.009535244478789093 | 0.09614286682529262 | 0.09067958263916599 | 49872 | +0.01518 | 282925 | +0.00740 |
| F2 | 105046 | 0.04951302838232412 | 0.008379190728778982 | 0.09675341051986627 | 0.08912197009563183 | 46898 | +0.02263 | 268038 | +0.01099 |

## 4. Multiplicity family (BH / Holm)

- Tests: 20, BH q<=0.05: 0, Holm q<=0.05: 0, min BH q=1.0.
| test | estimate | p | q_BH | p_Holm |
|---|---:|---:|---:|---:|
| F1|market|dBrier_gid | 0.008565637642003387 | 1.0 | 1.0 | 1.0 |
| F1|market|dBrier_date | 0.008565637642003387 | 1.0 | 1.0 | 1.0 |
| F1|market|dLogLoss_gid | 0.02199057909529844 | 1.0 | 1.0 | 1.0 |
| F1|market|dLogLoss_date | 0.02199057909529844 | 1.0 | 1.0 | 1.0 |
| F1|RA|dBrier_gid | 0.008691675215555979 | 1.0 | 1.0 | 1.0 |
| F1|RA|dBrier_date | 0.008691675215555979 | 1.0 | 1.0 | 1.0 |
| F1|RA|dLogLoss_gid | 0.02261093644672524 | 1.0 | 1.0 | 1.0 |
| F1|RA|dLogLoss_date | 0.02261093644672524 | 1.0 | 1.0 | 1.0 |
| F2|market|dBrier_gid | 0.012725152557389421 | 1.0 | 1.0 | 1.0 |
| F2|market|dBrier_date | 0.012725152557389421 | 1.0 | 1.0 | 1.0 |
| F2|market|dLogLoss_gid | 0.03495978360571288 | 1.0 | 1.0 | 1.0 |
| F2|market|dLogLoss_date | 0.03495978360571288 | 1.0 | 1.0 | 1.0 |
| F2|RA|dBrier_gid | 0.01287877307138879 | 1.0 | 1.0 | 1.0 |
| F2|RA|dBrier_date | 0.01287877307138879 | 1.0 | 1.0 | 1.0 |
| F2|RA|dLogLoss_gid | 0.03576934437659774 | 1.0 | 1.0 | 1.0 |
| F2|RA|dLogLoss_date | 0.03576934437659774 | 1.0 | 1.0 | 1.0 |
| F3|primary|roi_date | None | 1.0 | 1.0 | 1.0 |
| F3|primary|roi_gid | None | 0.6023976023976024 | 1.0 | 1.0 |
| F3|supplemental|roi_date | None | 0.8201798201798202 | 1.0 | 1.0 |
| F3|supplemental|roi_gid | None | 0.9230769230769231 | 1.0 | 1.0 |

## 5. Zero-refit Dec-2026 real Kalshi ceil-fee ask check

- Primary strict panel (real_kalshi_combos Dec-2026 NBA single-stat, settled by box, DNP excluded, spread<=0.05, non-live): n=202, legs with model edge (p_model>ask+fee)=74.
- Primary model-selected ROI (exact taker fee ceil(0.07*p*(1-p)*100)/100): ROI=-0.00015382248884788504, n_traded=74, n_dates_selected=1, n_games_selected=3, date CI95=[-0.00015382248884788843, -0.00015382248884788843], gid CI95=[-0.039665970772442626, 0.1157601115760111].
- Note: selected legs fall on 1 date cluster(s); the date bootstrap CI is degenerate when all selected legs share one date, so rely on the game-clustered CI.
- Primary all-liquid-legs descriptive ROI: 0.00724998616414853 (n=202, date CI95=[0.007249986164148536, 0.007249986164148536], gid CI95=[-0.12023460410557187, 0.09746537758035011]).
- Supplemental F3 panel (`fs_parlay_forward_legs.parquet`, Dec-2026 NBA kalshi_ask, ask==fair, no spread column): n=6994, model Brier vs market Brier=0.14978520000402218 vs 0.1404886336925035, model-selected ROI=-0.015273118915415095.
- Note: the local Dec-2026 forward parquet has ask==fair and no bid/ask spread; the strict spread<=0.05 filter is enforced only on the primary `data/real_kalshi_combos.jsonl` panel where bid/ask are stored.

## 6. Pass/fail gate

- F1 beats market Brier & log-loss (both cluster CIs <0, BH/Holm q<=0.05): False
- F2 beats market Brier & log-loss (both cluster CIs <0, BH/Holm q<=0.05): False
- Dec-2026 real Kalshi ROI >0 with CI>0: False
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).

## 7. Limitations

- No coach identity column exists in local schemas; franchise team (30) is used as a coach proxy with shrunk per-team pull thresholds and prior team OT/blowout/Q4 rates.
- PBP substitution events (summary_slim) cover 2025-26 (1237 games) only; F1/F2 structural parameters are estimated from box-score/team_games rotation summaries in their training seasons, PBP is used as a coverage/validation audit and for F3 priors, not to fit F2 test-season predictions.
- Historical market B1 is the consensus no-vig / rung implied probability in fs_nba_base (not executable Kalshi order-book ask); historical ROI is not part of the gate.
- Dec-2026 strict Kalshi panel is limited to settled single-stat legs whose game box score exists in data/raw/nba_box (dates 2026-12-17 and 2026-12-21); spread<=0.05 is ask-bid from stored real Kalshi legs; DNP and live legs are excluded.
- The larger fs_parlay_forward_legs NBA Dec-2026 panel stores ask==fair and has no bid/ask spread; it is reported as supplemental only.
- Missed/uncaptured PBP for 2023-24/2024-25 means baseline stint duration is proxied by starter_min/4.5 from team box summaries (validated against 2025-26 PBP median stint interval).
