# FBQ-795 — Sequential Bayesian updating of minutes and usage after dated injury news before tip

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

## Strongest counterargument first

Markets reprice dated injury news quickly; the update is compared with prices observed after the news (decision ~9-10 min pre-tip historically, ~20 min pre-tip for F3), so any apparent calibration gain may remove noise rather than beat the post-news market. Static averages may already implicitly contain teammate-out effects, and with/without minus sharing could be confounded by coaching/rotation endogeneity.

## Data, split and guardrails

- Historical NBA props: 73,146 OOS-eligible rows across seasons {'2023-24': 24582, '2024-25': 25016, '2025-26': 23548} (472 ET dates, 1,284 games); source real-vig consensus_main (translated_main_fair rows used = 0).
- F3 Dec-2026 real Kalshi props: 12,981 scored rows over 16 ET dates (104 games); full quote_time_log+results audit legs=1351021, tickers=30952, ET dates=20, gate(15+ dates/23k+ tickers)=True; zero-refit frozen prior-season fit; excluded unmatched-box/DNP-check rows=705.
- ET slate dates used (UTC to America/New_York), Nov 28-29 excluded from fitting and scoring, DNP scalar settlements excluded, same-game box/PBP stats lagged strictly prior, box stats prior-only, exact ceil taker fees ceil(7*p*(1-p))/100, spread <= 0.05; SQLite opened=False, paid-feed snapshots used=False; no maker-ROI claim.

News coverage (out teammate listed before decision time):

| fold | rows | dates | out-news rows | out-news share | mean out_share | mean news age min | off/ext |
|---|---:|---:|---:|---:|---:|---:|---|
| F1 | 25,016 | 161 | 24,718 | 0.9881 | 0.3885 | 24.8 | 24980/0 |
| F2 | 23,548 | 159 | 23,189 | 0.9848 | 0.3488 | 12.6 | 23390/0 |
| F3 | 12,981 | 16 | 12,184 | 0.9386 | 0.2612 | 20.6 | 6263/6718 |

## Method

Static prior: recency-weighted (tau=60d) prior games shrunk to prior-season and expanding position-group priors. Sequential Bayesian update: for every teammate listed Out with news timestamp <= decision time, pair-level with/without minutes and per-minute usage splits from strictly prior games shrink hierarchically toward the player any-teammate-out split and then toward a structural proportional minute-replacement prior (zero usage-shift prior). Primary candidate: market-logit offset + static z + delta z (market + sequential update); static, pure calibrated, and pure Bayes arms reported alongside. Fixed split F1: 2023-24 -> 2024-25; F2: 2023-24+2024-25 -> 2025-26; F3: prior seasons -> 2026-27 Dec-2026 Kalshi panel. Zero train/test gid overlap. Hyperparameters fixed a priori (no test tuning).

## Out-of-sample calibration vs dual baselines (walk-forward)

| fold | arm | n | Brier | log-loss | ECE-10 |
|---|---|---:|---:|---:|---:|
| F1 | market | 25,016 | 0.24477 | 0.68245 | 0.0158 |
| F1 | static_pure | 25,016 | 0.24724 | 0.68759 | 0.0139 |
| F1 | bayes_pure | 25,016 | 0.24809 | 0.68930 | 0.0082 |
| F1 | resid_static | 25,016 | 0.24446 | 0.68180 | 0.0071 |
| F1 | resid_bayes | 25,016 | 0.24467 | 0.68223 | 0.0077 |
| F1 | resid_bayes_only | 25,016 | 0.24457 | 0.68203 | 0.0037 |
| F2 | market | 23,548 | 0.24538 | 0.68381 | 0.0165 |
| F2 | static_pure | 23,548 | 0.24756 | 0.68825 | 0.0045 |
| F2 | bayes_pure | 23,548 | 0.24827 | 0.68968 | 0.0018 |
| F2 | resid_static | 23,548 | 0.24510 | 0.68324 | 0.0052 |
| F2 | resid_bayes | 23,548 | 0.24512 | 0.68327 | 0.0046 |
| F2 | resid_bayes_only | 23,548 | 0.24518 | 0.68339 | 0.0011 |
| F3 | market | 12,981 | 0.13530 | 0.43300 | 0.0082 |
| F3 | static_pure | 12,981 | 0.18799 | 0.56345 | 0.2049 |
| F3 | bayes_pure | 12,981 | 0.20428 | 0.59902 | 0.2035 |
| F3 | resid_static | 12,981 | 0.13564 | 0.43465 | 0.0170 |
| F3 | resid_bayes | 12,981 | 0.13563 | 0.43458 | 0.0164 |
| F3 | resid_bayes_only | 12,981 | 0.13554 | 0.43400 | 0.0149 |

Paired primary-vs-market and primary-vs-static tests (clustered bootstrap, lower Brier/log-loss better):

| fold | comparison | cell | metric | delta | n | gid 95% CI | date 95% CI | p_raw | BH q |
|---|---|---|---|---:|---:|---|---|---:|---:|
| F1 | primary_vs_market | ALL | brier | -0.00010 | 25,016 | [-0.0004, 0.0002] | [-0.0004, 0.0002] | 0.5814 | 0.7686 |
| F1 | primary_vs_market | PTS | brier | -0.00012 | 6,499 | [-0.0006, 0.0004] | [-0.0006, 0.0004] | 0.6513 | 0.8159 |
| F1 | primary_vs_market | REB | brier | 0.00035 | 6,405 | [-0.0005, 0.0012] | [-0.0005, 0.0012] | 0.4496 | 0.6515 |
| F1 | primary_vs_market | AST | brier | -0.00025 | 6,241 | [-0.0005, -0.0000] | [-0.0005, -0.0000] | 0.0420 | 0.2106 |
| F1 | primary_vs_market | TPM | brier | -0.00039 | 5,871 | [-0.0010, 0.0002] | [-0.0009, 0.0002] | 0.1778 | 0.3467 |
| F1 | primary_vs_market | OUT_NEWS | brier | -0.00009 | 24,718 | [-0.0004, 0.0002] | [-0.0004, 0.0003] | 0.5974 | 0.7746 |
| F1 | primary_vs_static_resid | ALL | brier | 0.00021 | 25,016 | [0.0001, 0.0003] | [0.0001, 0.0003] | 0.0020 | 0.0258 |
| F1 | primary_vs_static_resid | PTS | brier | 0.00004 | 6,499 | [-0.0001, 0.0002] | [-0.0001, 0.0002] | 0.5574 | 0.7468 |
| F1 | primary_vs_static_resid | REB | brier | 0.00067 | 6,405 | [0.0004, 0.0010] | [0.0004, 0.0010] | 0.0020 | 0.0258 |
| F1 | primary_vs_static_resid | AST | brier | 0.00002 | 6,241 | [-0.0000, 0.0001] | [-0.0000, 0.0001] | 0.4356 | 0.6486 |
| F1 | primary_vs_static_resid | TPM | brier | 0.00009 | 5,871 | [-0.0000, 0.0002] | [-0.0000, 0.0002] | 0.1099 | 0.2732 |
| F1 | primary_vs_static_resid | OUT_NEWS | brier | 0.00022 | 24,718 | [0.0001, 0.0003] | [0.0001, 0.0003] | 0.0020 | 0.0258 |
| F2 | primary_vs_market | ALL | brier | -0.00026 | 23,548 | [-0.0005, 0.0001] | [-0.0006, 0.0000] | 0.1019 | 0.2732 |
| F2 | primary_vs_market | PTS | brier | 0.00004 | 6,286 | [-0.0004, 0.0004] | [-0.0004, 0.0005] | 0.9191 | 0.9845 |
| F2 | primary_vs_market | REB | brier | -0.00019 | 6,140 | [-0.0009, 0.0005] | [-0.0009, 0.0005] | 0.6553 | 0.8159 |
| F2 | primary_vs_market | AST | brier | -0.00023 | 5,638 | [-0.0006, 0.0001] | [-0.0006, 0.0002] | 0.2178 | 0.4015 |
| F2 | primary_vs_market | TPM | brier | -0.00071 | 5,484 | [-0.0012, -0.0002] | [-0.0012, -0.0002] | 0.0160 | 0.1238 |
| F2 | primary_vs_market | OUT_NEWS | brier | -0.00026 | 23,189 | [-0.0006, 0.0001] | [-0.0005, 0.0000] | 0.1019 | 0.2732 |
| F2 | primary_vs_static_resid | ALL | brier | 0.00002 | 23,548 | [-0.0000, 0.0000] | [-0.0000, 0.0000] | 0.2078 | 0.3857 |
| F2 | primary_vs_static_resid | PTS | brier | 0.00000 | 6,286 | [-0.0000, 0.0000] | [-0.0000, 0.0000] | 0.9471 | 1.0000 |
| F2 | primary_vs_static_resid | REB | brier | 0.00006 | 6,140 | [-0.0000, 0.0001] | [-0.0000, 0.0001] | 0.0699 | 0.2732 |
| F2 | primary_vs_static_resid | AST | brier | 0.00000 | 5,638 | [-0.0000, 0.0000] | [-0.0000, 0.0000] | 0.8252 | 0.9396 |
| F2 | primary_vs_static_resid | TPM | brier | 0.00001 | 5,484 | [-0.0000, 0.0001] | [-0.0000, 0.0001] | 0.8571 | 0.9626 |
| F2 | primary_vs_static_resid | OUT_NEWS | brier | 0.00002 | 23,189 | [-0.0000, 0.0000] | [-0.0000, 0.0000] | 0.2058 | 0.3857 |
| F3 | primary_vs_market | ALL | brier | 0.00033 | 12,981 | [-0.0000, 0.0007] | [-0.0000, 0.0007] | 0.0779 | 0.2732 |
| F3 | primary_vs_market | PTS | brier | 0.00019 | 3,437 | [-0.0002, 0.0006] | [-0.0001, 0.0005] | 0.3916 | 0.6099 |
| F3 | primary_vs_market | REB | brier | 0.00044 | 3,631 | [-0.0004, 0.0013] | [-0.0002, 0.0014] | 0.2617 | 0.4489 |
| F3 | primary_vs_market | AST | brier | 0.00014 | 2,544 | [-0.0003, 0.0006] | [-0.0002, 0.0004] | 0.5534 | 0.7468 |
| F3 | primary_vs_market | TPM | brier | 0.00049 | 3,369 | [-0.0001, 0.0011] | [-0.0000, 0.0010] | 0.0739 | 0.2732 |
| F3 | primary_vs_market | OUT_NEWS | brier | 0.00032 | 12,184 | [-0.0000, 0.0007] | [-0.0001, 0.0007] | 0.1039 | 0.2732 |
| F3 | primary_vs_static_resid | ALL | brier | -0.00002 | 12,981 | [-0.0000, 0.0000] | [-0.0000, 0.0000] | 0.0639 | 0.2732 |
| F3 | primary_vs_static_resid | PTS | brier | -0.00000 | 3,437 | [-0.0000, 0.0000] | [-0.0000, 0.0000] | 0.9650 | 1.0000 |
| F3 | primary_vs_static_resid | REB | brier | -0.00003 | 3,631 | [-0.0001, -0.0000] | [-0.0001, -0.0000] | 0.0080 | 0.0722 |
| F3 | primary_vs_static_resid | AST | brier | 0.00000 | 2,544 | [-0.0000, 0.0000] | [-0.0000, 0.0000] | 0.9011 | 0.9729 |
| F3 | primary_vs_static_resid | TPM | brier | -0.00002 | 3,369 | [-0.0001, 0.0000] | [-0.0001, 0.0000] | 0.2458 | 0.4297 |
| F3 | primary_vs_static_resid | OUT_NEWS | brier | -0.00001 | 12,184 | [-0.0000, 0.0000] | [-0.0000, 0.0000] | 0.1818 | 0.3470 |

## Feature discovery: new candidate variables (strict walk-forward OOS)

Candidates: rotation-microstructure role-share (`c_rot_role_share`), box shot-diet/opportunity efficiency (`c_opportunity_eff`), schedule/fatigue physicality interaction (`c_fatigue_out`), injury-news recency/market micro-timing (`c_news_recency`). Each fitted as a market-logit residual feature on training seasons only and scored on test seasons.

| fold | candidate | beta | train coverage | test coverage | dBrier ALL | n | gid CI | date CI | BH q |
|---|---|---:|---:|---:|---:|---:|---|---|---:|
| F1 | c_rot_role_share | -0.0079 | 0.963 | 0.988 | -0.00022 | 25,016 | [-0.0005, 0.0000] | [-0.0005, 0.0000] | 0.2732 |
| F1 | c_opportunity_eff | -0.0248 | 0.953 | 0.988 | -0.00022 | 25,016 | [-0.0005, 0.0000] | [-0.0005, 0.0000] | 0.2753 |
| F1 | c_fatigue_out | -0.0057 | 0.160 | 0.153 | -0.00021 | 25,016 | [-0.0004, 0.0000] | [-0.0005, 0.0000] | 0.2732 |
| F1 | c_news_recency | 0.0183 | 0.963 | 0.988 | -0.00020 | 25,016 | [-0.0005, 0.0000] | [-0.0004, 0.0001] | 0.2732 |
| F2 | c_rot_role_share | -0.0097 | 0.976 | 0.985 | -0.00027 | 23,548 | [-0.0005, -0.0000] | [-0.0005, -0.0000] | 0.1843 |
| F2 | c_opportunity_eff | -0.0189 | 0.971 | 0.984 | -0.00021 | 23,548 | [-0.0004, 0.0001] | [-0.0005, 0.0000] | 0.2961 |
| F2 | c_fatigue_out | -0.0059 | 0.156 | 0.142 | -0.00028 | 23,548 | [-0.0005, -0.0000] | [-0.0005, -0.0000] | 0.1676 |
| F2 | c_news_recency | 0.0097 | 0.976 | 0.985 | -0.00025 | 23,548 | [-0.0005, 0.0000] | [-0.0005, 0.0000] | 0.2707 |
| F3 | c_rot_role_share | -0.0072 | 0.979 | 0.939 | 0.00015 | 12,981 | [-0.0001, 0.0003] | [-0.0000, 0.0003] | 0.2961 |
| F3 | c_opportunity_eff | -0.0072 | 0.975 | 0.939 | 0.00017 | 12,981 | [-0.0000, 0.0004] | [0.0000, 0.0004] | 0.2753 |
| F3 | c_fatigue_out | -0.0086 | 0.152 | 0.084 | 0.00015 | 12,981 | [-0.0001, 0.0003] | [0.0000, 0.0003] | 0.3071 |
| F3 | c_news_recency | 0.0028 | 0.979 | 0.939 | 0.00016 | 12,981 | [-0.0001, 0.0004] | [-0.0000, 0.0003] | 0.2961 |

## Fee-adjusted execution / ROI at real asks

Selection: taker side with model edge >= 0.02 at real ask after exact ceil fee; historical real-vig consensus_main asks, F3 real Kalshi yes/no asks; spread <= 0.05; flat one-contract dollar stakes; clustered bootstrap 95% CIs.

| fold | model | cell | bets n | staked $ | profit $ | ROI | gid 95% CI | date 95% CI | BH q |
|---|---|---|---:|---:|---:|---:|---|---|---:|
| F1 | primary | ALL | 408 | 231.73 | -11.73 | -0.0506 | [-0.1295, 0.0255] | [-0.1361, 0.0405] | 0.5183 |
| F1 | primary | PTS | 19 | 10.33 | -4.33 | -0.4192 | [-0.6935, -0.1730] | [-0.7021, 0.0921] | 0.2926 |
| F1 | primary | REB | 388 | 220.75 | -7.75 | -0.0351 | [-0.1141, 0.0436] | [-0.1177, 0.0521] | 0.6732 |
| F1 | primary | AST | 0 | 0.00 | 0.00 | n/a | n/a | n/a | n/a |
| F1 | primary | TPM | 1 | 0.65 | 0.35 | 0.5335 | [0.5335, 0.5335] | [0.5335, 0.5335] | 1.0000 |
| F1 | primary | OUT_NEWS | 408 | 231.73 | -11.73 | -0.0506 | [-0.1289, 0.0299] | [-0.1330, 0.0365] | 0.4247 |
| F2 | primary | ALL | 89 | 50.73 | -1.73 | -0.0341 | [-0.2005, 0.1607] | [-0.2128, 0.1781] | 0.9396 |
| F2 | primary | PTS | 1 | 0.56 | -0.56 | -1.0000 | [-1.0000, -1.0000] | [-1.0000, -1.0000] | 1.0000 |
| F2 | primary | REB | 88 | 50.17 | -1.17 | -0.0234 | [-0.1987, 0.1727] | [-0.2079, 0.1921] | 0.9755 |
| F2 | primary | AST | 0 | 0.00 | 0.00 | n/a | n/a | n/a | n/a |
| F2 | primary | TPM | 0 | 0.00 | 0.00 | n/a | n/a | n/a | n/a |
| F2 | primary | OUT_NEWS | 89 | 50.73 | -1.73 | -0.0341 | [-0.2215, 0.1380] | [-0.2149, 0.1421] | 0.8796 |
| F3 | primary | ALL | 386 | 312.20 | -7.20 | -0.0231 | [-0.0787, 0.0262] | [-0.0760, 0.0240] | 0.6013 |
| F3 | primary | PTS | 0 | 0.00 | 0.00 | n/a | n/a | n/a | n/a |
| F3 | primary | REB | 383 | 309.88 | -6.88 | -0.0222 | [-0.0810, 0.0312] | [-0.0740, 0.0247] | 0.6492 |
| F3 | primary | AST | 0 | 0.00 | 0.00 | n/a | n/a | n/a | n/a |
| F3 | primary | TPM | 3 | 2.32 | -0.32 | -0.1379 | [-1.0000, 0.2658] | [-1.0000, 0.2658] | 0.7468 |
| F3 | primary | OUT_NEWS | 371 | 299.72 | -4.72 | -0.0157 | [-0.0704, 0.0422] | [-0.0710, 0.0309] | 0.8159 |

## Multiplicity, frozen evaluator and blind recompute

- Global multiplicity across 271 tests (246 score, 25 ROI): BH q<=0.05 count=22, Holm q<=0.05 count=0.

- Frozen evaluator (F3 primary chosen-side panel, taker, exact ceil): n=12684, brier=0.135992, brier_market=0.135689, brier_skill_vs_market=-0.002233, log_loss=0.435217, roi_post_fee=-0.030661.

- Blind recompute: result=REPRO_OK_NO_EDGE, reproduction_ok=True, promotion_edge=FAIL; numbers recomputed from raw F3 predictions only.


## Gate and decision

- Coverage gate: F3 scored ET dates=16 (>=15 required), dated news all folds=True, F3 coverage audit gate passed.
- Dual-baseline score pass by fold (F1/F2 vs real-vig B1_market_close; F3 vs Kalshi mid): {'F1': False, 'F2': False, 'F3': False}; every-cell score pass=False; ROI every-cell pass=False.
- Strongest counterargument: markets already reprice dated injury news by decision time; the comparison is against post-news market prices, not pre-news prices. Parent FBQ-751 was INCONCLUSIVE because player substitution history was missing for F1/F2; this study rebuilds causal box with/without splits for all folds, so folds are estimable.
- **Decision: NO EDGE**. EDGE requires simultaneous significant OOS improvement vs BOTH B1_market_close (F1/F2) and Kalshi mid (F3) across every cell tested and positive exact-fee real-ask taker ROI with cluster-CI lower bounds >0, BH q<=0.05 and >=50 bets; otherwise NO EDGE. No profitable-ROI or maker-ROI claim is made in the absence of the gate.

## Artifacts and hygiene

- Study script: `fbq795_prob_sequential_bayes_injury_news_minutes.py`
- Compact metrics/audit JSON: `fbq795_prob_sequential_bayes_injury_news_minutes.json`
- Report: `fbq795_prob_sequential_bayes_injury_news_minutes.md`
- Prep helper retained in `fbq795_work/make_inputs.py` (compact input panels only, no raw prediction dumps).
- Verified 5-line summary appended to `MASTER_FINDINGS.md`.

- OOS prediction panel removed after token evaluation per disk-hygiene rule for non-winner raw prediction dumps; only compact eval JSON, report and scripts remain.

- No bets, RFQs, trading APIs, secrets, live-model wiring, or git push; read-only inputs only.

