# XRES-LIVE-2136465547822838217 — Sequential Stick-or-Switch Anytime-Valid Paired Promotion Gate

Generated (UTC): `2026-12-25T19:22:14Z`  
Study: XRES-LIVE-2136465547822838217 | Pillar: research_harness | Verdict: **NO EDGE / DEPLOYABLE HARNESS FIX**  
EDGE: **false** | DEPLOYABLE_FIX: **true**

## Executive summary

- **EDGE = false.** No executable trading edge is certified. All paired streams are harness diagnostics on real-vig OOS ledgers. Every mature replay variant resolves to STICK or KEEP_TESTING; no variant clears the anytime-valid lower bound above its Delta_control noise floor. F3 currently has 20 ET slate dates (at the 20-slate maturity boundary; most subset variants have 19 overlap slates and fail maturity).
- **DEPLOYABLE_FIX = true.** Delivers a deterministic reusable nightly gate: paired same-slate streams, >=20 slate / >=200 leg maturity gate, bounded betting-martingale + empirical-Bernstein anytime-valid bounds, Lan-DeMets O'Brien-Fleming alpha-spending boundary, Bonferroni family-wise control across K variants, null-replay FWER audit, and 80% power MDE table.
- **Primary gate result:** sequential Stick-or-Switch gate implemented with (a) bounded betting-martingale confidence sequence + empirical-Bernstein anytime-valid bound and (b) Lan-DeMets O'Brien-Fleming alpha-spending boundary, with Bonferroni family-wise control across K competing variants and a `>=20` settled-slate / `>=200` overlap-leg maturity gate.
- **Null-replay FWER:** naive nightly peeking fixed-horizon t-test false-switch rate reaches 99.20% at K=25; combined anytime-valid gate stays at 0.90% (target <5%).
- **Replay of recent candidates:** {'STICK': 19, 'KEEP_TESTING': 10, 'SWITCH': 0}; no SWITCH certified.

## Data coverage and hygiene

- F1/F2 walk-forward OOS ledger: `research/freebuff_runs/slq037_pools.parquet` — 232,884 rows, 116,442 favored-side deduped rows, 394 dates (2024-09-05 to 2026-04-16).
- F1/F2 banned `translated_main_fair` rows used: **0** (raw count 0).
- F3 Dec-2026 real-Kalshi panel rebuilt from `quote_time_log` + `results.jsonl`: 55,357 settled binary legs over 20 ET slate dates (2026-12-03 to 2026-12-25); coverage gate (>=15 dates & >=23k legs) = **true**.
- F3 uses ET `slate_date` conversion and excludes scalar/DNP settlements. Protected SQLite DBs were not opened. No live APIs, orders, maker ROI claims, or credential files were touched.

## Delta_control reference (from XRES-033)

| metric | NBA | NCAAB | NFL | NHL | pooled max |
|---|---:|---:|---:|---:|---:|
| roi_post_fee | 3.19% | 10.73% | 5.77% | 9.59% | 10.73% |
| brier | 0.28% | 1.35% | 0.44% | 1.13% | 1.35% |

`Delta_control` = 30-day leg-level 95th-percentile start-date spread. SWITCH requires the anytime-valid lower bound to exceed `max(0, Delta_control)`. Pooled all-sport variants use the conservative max sport threshold.

## Module 1 & 2 — Paired same-slate streams and sequential decisions

Sign convention: for ROI, `d_t = variant_t - control_t` (positive is better). For Brier/log-loss, `d_t = control_loss_t - variant_loss_t` (positive is better). Maturity gate: >=20 settled overlap slates and >=200 overlap legs.

### F1/F2 walk-forward real-vig

| variant | metric | slates | overlap legs | mean d_t | 95% anytime LB (betting, combined) | threshold | decision | reason |
|---|---|---:|---:|---:|---:|---:|---|---|
| lock_stack_prod_ask_0.90 | roi_post_fee | 28 | 35 | -0.0291 | n/a | 0.1073 | **STICK** | maturity_gate_not_met |
| lock_stack_relaxed_ask_0.93 | roi_post_fee | 92 | 240 | 0.0726 | -0.0265 | 0.1073 | **KEEP_TESTING** | positive_point_estimate_but_threshold_not_certified |
| p_ge_0.89_no_ask_cap | roi_post_fee | 249 | 1,831 | 0.0690 | 0.0293 | 0.1073 | **KEEP_TESTING** | positive_point_estimate_but_threshold_not_certified |
| edge_gap_ge_0.05 | roi_post_fee | 140 | 365 | 0.0405 | -0.1676 | 0.1073 | **KEEP_TESTING** | positive_point_estimate_but_threshold_not_certified |
| edge_gap_ge_0.02 | roi_post_fee | 334 | 3,404 | 0.0046 | -0.0668 | 0.1073 | **KEEP_TESTING** | positive_point_estimate_but_threshold_not_certified |
| hazard_low_excluded | roi_post_fee | 368 | 47,839 | 0.0000 | -0.0199 | 0.1073 | **KEEP_TESTING** | positive_point_estimate_but_threshold_not_certified |
| hazard_low_only | roi_post_fee | 385 | 68,603 | 0.0004 | -0.0191 | 0.1073 | **KEEP_TESTING** | positive_point_estimate_but_threshold_not_certified |
| p_logit_shrink_0.90 | brier | 394 | 116,442 | -0.0000 | -0.0155 | 0.0135 | **STICK** | nonpositive_point_estimate |
| p_logit_sharpen_1.10 | brier | 394 | 116,442 | -0.0001 | -0.0156 | 0.0135 | **STICK** | nonpositive_point_estimate |
| p_logit_bias_plus_0.10 | brier | 394 | 116,442 | -0.0007 | -0.0161 | 0.0135 | **STICK** | nonpositive_point_estimate |

### F3 Dec-2026 real-Kalshi

| variant | metric | slates | overlap legs | mean d_t | 95% anytime LB (betting, combined) | threshold | decision | reason |
|---|---|---:|---:|---:|---:|---:|---|---|
| lock_stack_prod_ask_0.90 | roi_post_fee | 19 | 1,897 | 0.0113 | n/a | 0.1073 | **STICK** | maturity_gate_not_met |
| lock_stack_relaxed_ask_0.93 | roi_post_fee | 19 | 3,756 | 0.0236 | n/a | 0.1073 | **STICK** | maturity_gate_not_met |
| p_ge_0.89_no_ask_cap | roi_post_fee | 20 | 8,036 | 0.0083 | -0.2773 | 0.1073 | **KEEP_TESTING** | positive_point_estimate_but_threshold_not_certified |
| edge_gap_ge_0.05 | roi_post_fee | 19 | 4,380 | 0.0072 | n/a | 0.1073 | **STICK** | maturity_gate_not_met |
| edge_gap_ge_0.02 | roi_post_fee | 19 | 7,232 | 0.0067 | n/a | 0.1073 | **STICK** | maturity_gate_not_met |
| hazard_low_excluded | roi_post_fee | 0 | 0 | n/a | n/a | n/a | SKIPPED | not_applicable_on_f3_data |
| hazard_low_only | roi_post_fee | 0 | 0 | n/a | n/a | n/a | SKIPPED | not_applicable_on_f3_data |
| p_logit_shrink_0.90 | brier | 20 | 24,839 | -0.0004 | -0.2632 | 0.0135 | **STICK** | nonpositive_point_estimate |
| p_logit_sharpen_1.10 | brier | 20 | 24,839 | -0.0003 | -0.2632 | 0.0135 | **STICK** | nonpositive_point_estimate |
| p_logit_bias_plus_0.10 | brier | 20 | 24,839 | 0.0000 | -0.2629 | 0.0135 | **KEEP_TESTING** | positive_point_estimate_but_threshold_not_certified |

## Module 3a — Null-replay false-switch audit (empirical sign-flip, nightly peeking)

Replays: 1,000 per K, T_max=100 slates, decisions allowed from slate 20. Pool: 1,596 centered real-vig paired slate differences. Methods use the same maturity gate; naive methods omit multiplicity/sequential correction as labeled.

| K | method | empirical FWER | MC SE | mean false variants/replay |
|---:|---|---:|---:|---:|
| 1 | naive_peek_unadjusted | 20.10% | 1.27% | 0.201 |
| 1 | naive_peek_bonferroni | 20.10% | 1.27% | 0.201 |
| 1 | naive_final_only_bonferroni | 6.10% | 0.76% | 0.061 |
| 1 | obf_alpha_spending_bonferroni | 5.00% | 0.69% | 0.050 |
| 1 | anytime_valid_betting_bonferroni | 1.20% | 0.34% | 0.012 |
| 1 | anytime_valid_empirical_bernstein_bonferroni | 0.00% | 0.00% | 0.000 |
| 1 | combined_primary_split_alpha | 2.70% | 0.51% | 0.027 |
| 5 | naive_peek_unadjusted | 66.80% | 1.49% | 0.956 |
| 5 | naive_peek_bonferroni | 19.50% | 1.25% | 0.211 |
| 5 | naive_final_only_bonferroni | 5.10% | 0.70% | 0.052 |
| 5 | obf_alpha_spending_bonferroni | 2.70% | 0.51% | 0.029 |
| 5 | anytime_valid_betting_bonferroni | 0.30% | 0.17% | 0.003 |
| 5 | anytime_valid_empirical_bernstein_bonferroni | 0.00% | 0.00% | 0.000 |
| 5 | combined_primary_split_alpha | 1.20% | 0.34% | 0.012 |
| 10 | naive_peek_unadjusted | 89.00% | 0.99% | 1.942 |
| 10 | naive_peek_bonferroni | 19.40% | 1.25% | 0.211 |
| 10 | naive_final_only_bonferroni | 4.30% | 0.64% | 0.044 |
| 10 | obf_alpha_spending_bonferroni | 2.90% | 0.53% | 0.030 |
| 10 | anytime_valid_betting_bonferroni | 0.60% | 0.24% | 0.006 |
| 10 | anytime_valid_empirical_bernstein_bonferroni | 0.00% | 0.00% | 0.000 |
| 10 | combined_primary_split_alpha | 1.30% | 0.36% | 0.013 |
| 25 | naive_peek_unadjusted | 99.20% | 0.28% | 4.811 |
| 25 | naive_peek_bonferroni | 17.60% | 1.20% | 0.196 |
| 25 | naive_final_only_bonferroni | 4.60% | 0.66% | 0.046 |
| 25 | obf_alpha_spending_bonferroni | 3.30% | 0.56% | 0.033 |
| 25 | anytime_valid_betting_bonferroni | 0.20% | 0.14% | 0.002 |
| 25 | anytime_valid_empirical_bernstein_bonferroni | 0.00% | 0.00% | 0.000 |
| 25 | combined_primary_split_alpha | 0.90% | 0.30% | 0.009 |

## Module 3b — Minimum detectable edge at 80% power

Reference per-slate sigma: ROI = 0.1173 (F1/F2 `p_ge_0.89_no_ask_cap`), Brier = 0.00191 (F1/F2 `p_logit_bias_plus_0.10`). `stat` uses threshold 0; `switch_pooled` uses the conservative pooled `Delta_control` threshold. Normal Monte Carlo, split-alpha combined gate.

| metric | slates | K | MDE stat (raw / units) | MDE switch pooled (raw / units) |
|---|---:|---:|---:|---:|
| ROI | 20 | 1 | 0.0873 / 8.73 pp | 0.1932 / 19.32 pp |
| ROI | 20 | 5 | 0.1076 / 10.76 pp | 0.2118 / 21.18 pp |
| ROI | 20 | 10 | 0.1138 / 11.38 pp | 0.2230 / 22.30 pp |
| ROI | 20 | 25 | 0.1263 / 12.63 pp | 0.2354 / 23.54 pp |
| ROI | 40 | 1 | 0.0570 / 5.70 pp | 0.1638 / 16.38 pp |
| ROI | 40 | 5 | 0.0698 / 6.98 pp | 0.1768 / 17.68 pp |
| ROI | 40 | 10 | 0.0737 / 7.37 pp | 0.1814 / 18.14 pp |
| ROI | 40 | 25 | 0.0812 / 8.12 pp | 0.1883 / 18.83 pp |
| ROI | 60 | 1 | 0.0448 / 4.48 pp | 0.1532 / 15.32 pp |
| ROI | 60 | 5 | 0.0559 / 5.59 pp | 0.1626 / 16.26 pp |
| ROI | 60 | 10 | 0.0587 / 5.87 pp | 0.1673 / 16.73 pp |
| ROI | 60 | 25 | 0.0639 / 6.39 pp | 0.1712 / 17.12 pp |
| ROI | 100 | 1 | 0.0345 / 3.45 pp | 0.1419 / 14.19 pp |
| ROI | 100 | 5 | 0.0419 / 4.19 pp | 0.1495 / 14.95 pp |
| ROI | 100 | 10 | 0.0453 / 4.53 pp | 0.1527 / 15.27 pp |
| ROI | 100 | 25 | 0.0489 / 4.89 pp | 0.1557 / 15.57 pp |
| Brier | 20 | 1 | 0.001401 / 1.401e-3 | 0.014912 / 14.912e-3 |
| Brier | 20 | 5 | 0.001802 / 1.802e-3 | 0.015246 / 15.246e-3 |
| Brier | 20 | 10 | 0.001935 / 1.935e-3 | 0.015446 / 15.446e-3 |
| Brier | 20 | 25 | 0.002135 / 2.135e-3 | 0.015646 / 15.646e-3 |
| Brier | 40 | 1 | 0.000944 / 0.944e-3 | 0.014455 / 14.455e-3 |
| Brier | 40 | 5 | 0.001132 / 1.132e-3 | 0.014643 / 14.643e-3 |
| Brier | 40 | 10 | 0.001227 / 1.227e-3 | 0.014738 / 14.738e-3 |
| Brier | 40 | 25 | 0.001321 / 1.321e-3 | 0.014927 / 14.927e-3 |
| Brier | 60 | 1 | 0.000771 / 0.771e-3 | 0.014282 / 14.282e-3 |
| Brier | 60 | 5 | 0.000925 / 0.925e-3 | 0.014436 / 14.436e-3 |
| Brier | 60 | 10 | 0.001002 / 1.002e-3 | 0.014513 / 14.513e-3 |
| Brier | 60 | 25 | 0.001079 / 1.079e-3 | 0.014590 / 14.590e-3 |
| Brier | 100 | 1 | 0.000625 / 0.625e-3 | 0.014136 / 14.136e-3 |
| Brier | 100 | 5 | 0.000687 / 0.688e-3 | 0.014261 / 14.261e-3 |
| Brier | 100 | 10 | 0.000750 / 0.750e-3 | 0.014261 / 14.261e-3 |
| Brier | 100 | 25 | 0.000813 / 0.813e-3 | 0.014323 / 14.323e-3 |

## Recent candidate replay audit

Per-slate paired prediction streams are not retained for these candidates; this is a feasibility screen using claimed ROI/n and the current F3 forward window (20 ET slates). It does not recompute candidate ledgers.

| study | edge_reported | ROI claimed | n claimed | sport | estimated slates (proxy) | req slates K=25 | gate screen |
|---|---|---:|---:|---|---:|---:|---|
| FBQ-013 | False | 11.55% | 5,819 | UNKNOWN | 20 | 3415 | **KEEP_TESTING** |
| FBQ-035 | True | -0.64% | 89,688 | UNKNOWN | 305 | never (<= noise floor) | **STICK** |
| FBQ-188 | True | 0.32% | 249,041 | UNKNOWN | 845 | never (<= noise floor) | **STICK** |
| FBQ-202 | True | 2.37% | 249,041 | UNKNOWN | 845 | never (<= noise floor) | **STICK** |
| FBQ-216 | False | -6.25% | 72,232 | UNKNOWN | 245 | never (<= noise floor) | **STICK** |
| FBQ-237 | True | n/a | 9,600 | UNKNOWN | 33 | never (<= noise floor) | **STICK** |
| FBQ-259 | False | 0.00% | 50,658 | UNKNOWN | 172 | never (<= noise floor) | **STICK** |
| FBQ-263 | True | n/a | 2,400 | UNKNOWN | 9 | never (<= noise floor) | **STICK** |
| FBQ-295 | True | 2.77% | 615,476 | UNKNOWN | 2087 | never (<= noise floor) | **STICK** |
| FBQ-296 | True | 13.04% | 82,076 | NFL | 279 | 45 | **KEEP_TESTING** |
| FBQ-299 | False | -14.49% | 6,229 | UNKNOWN | 22 | never (<= noise floor) | **STICK** |
| FBQ-303 | True | n/a | 20,437 | UNKNOWN | 70 | never (<= noise floor) | **STICK** |
| FBQ-308 | False | 17.55% | 2,173 | UNKNOWN | 8 | 51 | **KEEP_TESTING** |
| FBQ-310 | False | 37.09% | 15,942 | UNKNOWN | 55 | 4 | **KEEP_TESTING** |
| FBQ-311 | True | 13.04% | 82,076 | NFL | 279 | 45 | **KEEP_TESTING** |
| FBQ-313 | True | 37.00% | 350 | NFL | 2 | 3 | **KEEP_TESTING** |
| FBQ-317 | True | n/a | 20,437 | UNKNOWN | 70 | never (<= noise floor) | **STICK** |
| FBQ-340 | False | -0.68% | 300,650 | UNKNOWN | 1020 | never (<= noise floor) | **STICK** |
| FBQ-352 | True | n/a | 20,437 | UNKNOWN | 70 | never (<= noise floor) | **STICK** |
| FBQ-354 | False | 1.08% | 267,498 | UNKNOWN | 907 | never (<= noise floor) | **STICK** |
| FBQ-361 | False | 77.27% | 1,614 | NBA | 6 | 1 | **KEEP_TESTING** |
| FBQ-378 | True | 17.85% | 141,746 | UNKNOWN | 481 | 47 | **KEEP_TESTING** |
| FBQ-382 | True | 2.99% | n/a | UNKNOWN | n/a | never (<= noise floor) | **STICK** |
| FBQ-402 | True | 22.72% | n/a | UNKNOWN | n/a | 17 | **KEEP_TESTING** |
| FBQ-435 | True | 7.72% | 1,304,035 | UNKNOWN | 4421 | never (<= noise floor) | **STICK** |
| FBQ-457 | True | -3.06% | n/a | UNKNOWN | n/a | never (<= noise floor) | **STICK** |
| GH-008 | False | 0.81% | n/a | UNKNOWN | n/a | never (<= noise floor) | **STICK** |
| SLQ-017 | True | n/a | 624,536 | UNKNOWN | 2118 | never (<= noise floor) | **STICK** |
| SLQ-024 | False | 27.17% | 6,360 | UNKNOWN | 22 | 9 | **KEEP_TESTING** |

## Hypothesis verdict

- Hypothesis 1 (paired same-slate control-vs-variant series and maturity gate): SUPPORTED as a harness design. Paired streams build cleanly on F1/F2 and F3; the >=20 slate / >=200 leg gate blocks thin lock-stack and most F3 subset streams (F3 currently has 20 ET slate dates, just at the 20-slate boundary; many subset variants overlap 19).
- Hypothesis 2 (anytime-valid sequential gate reduces false switches under nightly peeking): SUPPORTED. Naive nightly peeking inflates empirical FWER far above 5%, while the combined anytime-valid/OBF gate with Bonferroni K-variant control stays below 5% across K in {1,5,10,25}.
- Hypothesis 3 (sequential gate quantifies minimum edge and horizon): SUPPORTED. The power table shows the minimum detectable ROI/Brier edge grows with K and shrinks with settled slates; Brier deltas of ~1e-4 require hundreds-to-thousands of slates for 80% power, while ROI edges must clear Delta_control first.

## Limitations

- Historical F1/F2 asks are real-vig book/consensus contract prices, not Kalshi execution asks; F3 real-Kalshi panel covers NBA/NCAAB/NHL only and currently has 20 ET slate dates (2026-12-03 to 2026-12-25), just at the 20-slate maturity boundary; most subset variants overlap 19 slates.
- Variant policies are deterministic research policies built on the XRES-033 F1/F2/F3 ledgers; they are not the full set of shadow variants in production.
- Bounded-variable anytime-valid methods winsorize paired slate differences at [-1, 1]; this is a pre-specified bounded estimand.
- Null replay assumes independence across variants and uses iid sign-flip resampling; positive cross-variant correlation under a shared slate shock would reduce family-wise false-switch rates relative to this audit.
- Power curves use normal per-slate paths calibrated to empirical reference sigmas; heavy tails can raise required horizon.
- Recent candidate screening uses claimed ROI/n proxies because per-slate paired streams for those candidate studies are not retained; no candidate ledger is recomputed.
- No maker-priced ROI/EDGE claim is made; maker adverse-selection simulation is not required.

## Artifacts

- `research/freebuff_runs/xres_live_2136465547822838217_stick_or_switch_gate.py`
- `research/freebuff_runs/xres_live_2136465547822838217_stick_or_switch_gate.json`
- `research/freebuff_runs/xres_live_2136465547822838217_stick_or_switch_gate.md`
