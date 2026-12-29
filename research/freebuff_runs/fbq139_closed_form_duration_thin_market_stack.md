# FBQ-139 — Closed-form (2p discrete-Weibull) duration weight gated to thin NHL markets, vs FBQ-092 hazard

Generated: 2026-12-17 (PT). Runtime of final script run: ~21 s. Research only; no SQLite access; no bets or trading APIs.

**Verdict: NO EDGE** (gate not passed; the gated model is worse than EW pooled and in F1 and F3).

## 1. Hypothesis
FBQ-111's 2-parameter discrete Weibull duration weight (q, beta), applied as the survival term only in thin NHL markets (books <= train median, where FBQ-106 localised the hazard gain), should reproduce at least 80% of FBQ-092's pooled gain over the EW baseline, with a negative dBrier in every walk-forward fold. FBQ-111 failed its reproduction gate pooled-wide (share 0.242).

Pre-registration: `PREREG` dict in `fbq139_closed_form_duration_thin_market_stack.py` (variants, thin rule, gate G1-G3, verdict rules, multiplicity) was written into the script before the final run. Disclosure: I had already read the FBQ-111, FBQ-106 and FBQ-092 reports, which report results on the same test seasons. The design is therefore not blind to those seasons. No parameter was tuned on test results; the only post-run change was a bootstrap bug fix (section 9).

## 2. Data and leakage controls
- Outcome and panel: `fs_nhl_contracts_features.parquet` (14,298 NHL main-line contracts, points + sog; 2026-11-28/29 excluded, 0 rows dropped in these dates). Rows with over_decimal <= 1 dropped (none).
- Duration panel: `fs_nhl_dataset.parquet` via the FBQ-092 builder `prepare_nhl()` (160,757 player-game rows after exclusion; 1,253 players). Regime = prior-only rolling-5 TOI band; event = regime change at the next same-season game; season-end rows right-censored.
- Thin-market flag: `books` column of the contract (1..10 books). Threshold = median of `books` over the TRAIN rows of each fold (value 4.0 in all three folds). thin = books <= median; liquid = books > median. Test rows are classified with the train threshold.
- Price for ROI: book proxy `1/over_decimal` (labelled PROXY). Proxy ROI cannot earn EDGE.
- Features are pregame: S(t) uses completed prior games only; `actual`, `y`, `actual_book`, `close_*` outcome fields are never features (the EW features come from the FBQ-092 builder, which is unchanged).
- `f_p_model`, `f_p_market` not used anywhere.
- Parquet inputs read only. No `*.db` file touched.

## 3. Folds (strict walk-forward, zero gid overlap)
| Fold | Train seasons | Test season | n test | n thin (test) | thin train n | Weibull q | Weibull beta |
|---|---|---|---:|---:|---:|---:|---:|
| F1 | 2023-24 | 2024-25 | 3,035 | 1,862 | 2,329 | 0.776535 | 0.60575 |
| F2 | 2023-24..2024-25 | 2025-26 | 3,093 | 1,910 | 4,191 | 0.762741 | 0.596359 |
| F3 | 2023-24..2025-26 | 2026-27 YTD | 4,147 | 3,571 | 6,101 | 0.756926 | 0.59468 |

Pooled OOS = F1 + F2 + F3 stacked (n = 10,275; 7,343 thin). The Weibull is fit on train-season observed durations only; the logistic hazard and EW model are fit on the same train rows.

## 4. Variants (all registered; ROI identical across variants by construction)
- `market_only`: market_p, no fitted terms.
- `baseline_ew` (comparator): market-offset logistic, FBQ-092 EW form features, all train rows.
- `logistic_hazard_092`: as EW + FBQ-092 logistic-hazard S terms, all rows (ungated reference).
- `weibull_2p_ungated`: as EW + FBQ-111 2p Weibull S terms, all rows (FBQ-111 reproduction).
- `ew_thin_gated` (control): EW features fit on thin train rows only; thin test rows use it; liquid rows = baseline_ew.
- `logistic_thin_gated`: FBQ-092 S fit on thin train rows only; liquid rows = baseline_ew.
- **`weibull_thin_gated` (PRIMARY)**: FBQ-111 2p Weibull S fit on thin train rows only; thin test rows; liquid rows = baseline_ew.
- `weibull_thin_plainoffset` (sensitivity): as primary, liquid rows = market_p.

## 5. Results: per season and pooled OOS
Brier-score deltas vs baseline_ew (negative = better). 95% CIs are percentile intervals from 1,000 game-clustered and date-clustered bootstrap draws.

| Slice | Variant | dBrier vs EW (all rows) [game CI] [date CI] | q_BH | Holm |
|---|---|---|---:|---:|
| F1 2024-25 | logistic_hazard_092 | -0.001416 [-0.00213, -0.00072] [-0.00208, -0.00077] | 0.0031 | 0.0144 |
| F1 2024-25 | weibull_2p_ungated | -0.000093 [-0.00026, 0.00007] [-0.00026, 0.00009] | 0.6169 | 1.0 |
| F1 2024-25 | **weibull_thin_gated** | **+0.002040 [0.00102, 0.00308] [0.00105, 0.00309]** | 0.0036 | 0.0269 |
| F2 2025-26 | logistic_hazard_092 | -0.000351 [-0.00086, 0.00016] [-0.00085, 0.00016] | 0.4698 | 1.0 |
| F2 2025-26 | weibull_2p_ungated | -0.000106 [-0.00036, 0.00014] [-0.00035, 0.00014] | 0.6807 | 1.0 |
| F2 2025-26 | **weibull_thin_gated** | **-0.000392 [-0.00128, 0.00046] [-0.00127, 0.00055]** | 0.6807 | 1.0 |
| F3 2026-27 YTD | logistic_hazard_092 | -0.000169 [-0.00059, 0.00023] [-0.00042, 0.00018] | 0.6847 | 1.0 |
| F3 2026-27 YTD | weibull_2p_ungated | -0.000208 [-0.00046, 0.00005] [-0.00033, -0.00002] | 0.3049 | 1.0 |
| F3 2026-27 YTD | **weibull_thin_gated** | **+0.000764 [-0.00021, 0.00170] [-0.00003, 0.00143]** | 0.3165 | 1.0 |
| **Pooled** | logistic_hazard_092 | **-0.000592 [-0.00089, -0.00029] [-0.00091, -0.00031]** | 0.0036 | 0.0409 |
| **Pooled** | weibull_2p_ungated | **-0.000143 [-0.00028, -0.00002] [-0.00025, -0.00002]** | 0.1499 | 1.0 |
| **Pooled** | **weibull_thin_gated (PRIMARY)** | **+0.000793 [0.00029, 0.00140] [0.00029, 0.00132]** | 0.0368 | 0.9631 |
| Pooled | ew_thin_gated (control) | +0.000662 [0.00017, 0.00115] [0.00011, 0.00113] | 0.0646 | 1.0 |
| Pooled | logistic_thin_gated | +0.000306 [-0.00030, 0.00095] [-0.00030, 0.00086] | 0.6741 | 1.0 |
| Pooled | weibull_thin_plainoffset | -0.000476 [-0.00141, 0.00047] [-0.00143, 0.00033] | 0.6630 | 1.0 |

Pooled absolute Brier: market_only 0.238629; baseline_ew 0.241970; logistic_hazard_092 0.241378; weibull_2p_ungated 0.241827; weibull_thin_gated 0.242763.

Per-season primary Brier (thin rows only): F1 +0.003325 [0.00177, 0.00515]; F2 -0.000634 [-0.00213, 0.00075]; F3 +0.000887 [-0.00025, 0.00202]; pooled +0.001110 [0.00032, 0.00193].

### Pre-registered gate (primary = weibull_thin_gated)
| Gate | Criterion | Result | Pass |
|---|---|---|---|
| G1 | dBrier vs EW < 0 in every fold | F1 +0.00204, F2 -0.00039, F3 +0.00076 | **FAIL** |
| G2 | pooled reproduction share of FBQ-092 gain >= 0.80 | share = -1.339 [game -3.43, -0.39], [date -2.95, -0.46] (negative: the primary moves against the FBQ-092 gain) | **FAIL** |
| G3 | pooled dBrier vs EW game-CI upper < 0 AND BH q <= 0.05 | CI upper +0.00140; q 0.0368 (significant, but in the harmful direction) | **FAIL** (CI test) |

Seasonal SD of dBrier vs EW: primary 0.00122; FBQ-092 0.00067; 2p ungated 0.00006.

### Diagnostics (paired, registered)
| Comparison (same rows) | Slice | Pooled [game CI] | F1 | F2 | F3 |
|---|---|---|---|---|---|
| weibull_thin_gated - ew_thin_gated (Weibull term inside thin markets) | thin | +0.000184 [-0.00011, 0.00047] | +0.001413 | -0.000157 | -0.000275 |
| weibull_thin_gated - logistic_thin_gated | thin | +0.000681 [0.00019, 0.00116] | +0.00267 | +0.00034 | -0.00018 |
| weibull_2p_ungated - baseline_ew | all | -0.000143 [-0.00027, -0.00001] | -0.000093 | -0.000106 | -0.000208 |
| weibull_2p_ungated - baseline_ew | thin / liquid | thin -0.000178 [-0.00033, -0.00003]; liquid -0.000056 [-0.00028, 0.00017] | | | |
| market_only - baseline_ew (exploratory) | all | -0.003341 [-0.00478, -0.00183]; BH q 0.0029 | -0.008119 [-0.01193, -0.00440] | -0.001199 [-0.00339, 0.00080] | -0.001442 [-0.00293, 0.00017] |

## 6. Dec 1-16 2026 forward sanity check
**Not run.** `fs_parlay_forward_legs.parquet` (kalshi_ask legs) has only sport, season, date, gid, player_key, market, side, line, alt_dist, ask, fair, hit, price_source, f_p_model. It has no `pid`, books count, TOI, or regime covariates, so the frozen F3 model cannot be scored zero-refit on it. Building a name-to-pid join into the NHL TOI panel was out of scope for the 45-minute budget. Consequently no forward ROI or Brier is reported for this study.

## 7. Multiplicity
- Registered tests in this script: m = 228 (all variants, folds, pooled, thin/liquid subsets, dBrier and dLL vs EW, ROI proxy, paired diagnostics), including the discarded control and sensitivity variants.
- BH: min q = 0.00288; 34 tests with q <= 0.05. Holm: min p = 0.00607; 14 tests with Holm <= 0.05.
- Holm for the primary's pooled dBrier vs EW = 0.963 (not significant after correction, and in the wrong direction).
- Frozen evaluator: `frozen_evaluator.py eval --study-id FBQ-139` run for all 8 variants with `--status discard`; rows appended to `experiment_log.jsonl` by the tool (that file already had other agents' uncommitted changes; not committed by me).
- blind_recompute on the primary pooled slice: PROMOTE_OK (n 10,275, Brier 0.242763 and log_loss 0.678426 match exactly; ROI claimed -0.137888 vs recomputed -0.142062 within the 0.005 tolerance; see section 9 on the fee convention). The PROMOTE_OK result verifies arithmetic only; it does not make the claim an edge.

## 8. Verdict
**NO EDGE.** Per the pre-registered rules:
- The gated 2p-Weibull model does not pass G1 (positive dBrier in F1 and F3), G2 (share of the FBQ-092 gain is negative, not >= 0.80) or G3 (CI upper bound positive).
- DEPLOYABLE FIX is not met because G1-G3 are not all satisfied.
- EDGE is impossible on this data: all ROI uses book-price proxies (identical -0.14 across variants, negative post-fee).
- Answer to the question: **no**. The simpler gated model does not pass the reproduction gate that FBQ-111 missed; it is worse than the EW comparator pooled, and its share of the FBQ-092 gain is negative.

## 9. Why it worked or failed
1. **The gain was not localised to thin markets.** The ungated FBQ-111 2p Weibull gain is -0.000143 pooled (share 0.24, matching FBQ-111's 0.242). It is split across thin (-0.000178) and liquid (-0.000056) rows with no separation. The FBQ-092 logistic gain is similar in liquid rows (-0.000526). FBQ-106's localisation was for its own hazard form and its own tertile thinness bins; it does not carry over to a books-median gate on this contract panel.
2. **The gate halves the training data.** Thin-only fits use 2,329 train rows in F1 (one season). The thin-only EW control alone is +0.00117 worse than EW in F1 (game CI [+0.00023, +0.00218]). Most of the primary's F1 harm is attributable to that data loss plus the Weibull term.
3. **The Weibull term adds harm inside thin markets in F1 and is neutral elsewhere.** Paired against the thin-only EW control, the Weibull term is +0.00141 in F1, -0.00016 in F2 and -0.00028 in F3 (pooled +0.00018, CI includes 0). With beta about 0.6 and q about 0.76, the continuation curve is close to flat across rows, so the weight is mostly a nearly constant scale. That is why its seasonal SD is tiny (0.00006), but tiny variance here reflects little signal, not stable signal.
4. **Stability premise fails.** The hypothesis that the 2p Weibull is "more stable across seasons" holds only in the trivial sense that it has almost no effect. The FBQ-092 hazard's gain concentrates in F1 (-0.00142), which is the pattern FBQ-111 and FBQ-092 both reported as fading in later seasons.
5. **EW comparator is weak.** Plain market beats the EW form model on all rows (pooled -0.00334 [-0.00478, -0.00183], BH q 0.0029; F1 -0.00812 with CI excluding 0; F2 and F3 negative but CIs include 0). Gated variants that keep EW on liquid rows inherit that weakness, and the "dBrier vs EW" metric is measuring against a comparator that is itself worse than the market. This is a limitation of the EW baseline, not a finding for FBQ-139.

## 10. Limitations
- Historical prices are book proxies (`1/over_decimal`). ROI cannot establish edge; the Dec 2026 real-ask check was not run (section 6).
- The F3 season is partial (2026-27 YTD, through 2026-10-20 for contracts).
- The thin threshold (train median of books = 4) is a single pre-registered cut; alternatives (tertiles as in FBQ-106) were not registered, so no threshold search was done.
- The Weibull is fit on NHL TOI regime durations from `fs_nhl_dataset`, which is a different universe from the contract rows; the mapping relies on the FBQ-092 pid/gid join.
- Bootstrap CIs use 1,000 draws.
- Bug fix during the run: the first run used `m092.boot_cluster_ratio` for the reproduction-share CI, which clamps the denominator to be positive; with a negative FBQ-092 denominator this produced meaningless intervals (around 1e12). It was replaced by an unclamped cluster bootstrap (`unclamped_ratio_ci`). The point estimate (-1.339) was unaffected. The final results are from the corrected run.
- ROI convention: the frozen evaluator's dollar-stake ROI (-0.14206) differs from this script's per-contract ROI (-0.13789). Both are negative and both are proxies; neither affects the verdict.

## 11. Five-line summary
1. OOS metric: pooled walk-forward (n=10,275) gated 2p-Weibull dBrier vs EW +0.000793 (game CI [+0.00029, +0.00140]; date CI [+0.00029, +0.00132]); FBQ-092 hazard -0.000592; ungated 2p -0.000143.
2. Gate: G1 fails (F1 +0.00204, F3 +0.00076); reproduction share -1.34 vs >=0.80 required; BH q 0.0368 but Holm 0.963; m=228 registered tests, min BH q 0.00288.
3. Mechanism: the 2p Weibull gain is not localised to thin markets, and the thin-only refit loses about half the training data; the Weibull term is nearly flat (beta about 0.6), so it adds noise, not signal, inside thin markets.
4. Verdict: NO EDGE (proxy prices only; frozen_evaluator logged for all 8 variants; blind_recompute PROMOTE_OK for arithmetic only).
5. Artifacts: `research/freebuff_runs/fbq139_closed_form_duration_thin_market_stack.{md,json,py}`, `fbq139_closed_form_duration_thin_market_stack_preds.csv`, `fbq139_work/` (per-variant preds, eval JSON/logs, blind_recompute.txt).
