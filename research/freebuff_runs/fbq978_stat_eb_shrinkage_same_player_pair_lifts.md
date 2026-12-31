# FBQ-978: Empirical-Bayes shrinkage of same-player stat-pair lifts by player archetype

**Verdict: NO EDGE. Confidence: moderate-high.**

**Strongest counterargument first:** the market may already price same-player dependence, and single-leg fees and spread may exceed any remaining advantage. Same-game products of single-leg asks are diagnostics, not executable combo ROI. This study has no real executable same-player 2-stat combo quote panel: the 2,867 logged Kalshi combo records contain 301 same-player multi-stat groups, but a logged placed-combo file is not a synchronized two-leg bid/ask panel. Every ROI number below is therefore a product-of-single-leg-asks diagnostic and cannot support an EDGE claim.

## Preregistered test

The preregistered primary test was fixed before scoring (plan recorded in `fbq978_work/preregistration.json`; the write path was corrected before any model scoring ran): compare out-of-sample joint-hit log-loss of the empirical-Bayes (EB) archetype-shrunk player-pair lift against the raw player-pair lift, with `delta = mean(logloss_raw - logloss_EB)` positive meaning EB is better.

- **Panel:** NBA historical multi-season walk-forward, real-vig `consensus_main` only, both over-over and under-under directions, all six pairs among `pts/reb/ast/tpm`.
- **Folds:** train 2023-24 -> test 2024-25; train 2023-24..2024-25 -> test 2025-26. Zero train/test game overlap in every fold.
- **Archetypes:** fitted only on seasons strictly before the test season; prior mean minutes terciles x prior usage `(pts+ast+reb)/max(min,1)` median split, six archetypes plus Unknown for fewer than three prior played games.
- **EB:** `b = q1*q2` from consensus fair prices; raw lift `(k+0.5)/(B+0.5)` with pooled fallback; archetype mean `mu=(sum k + 10*L_pool)/(sum B + 10)`; beta-binomial `k_g ~ BetaBinom(n_g, p_g)` with `p_g = L_g*b_bar_g`, prior `Beta(kappa*p0_g, kappa*(1-p0_g))`, `p0_g = clip(mu_arch*b_bar_g)`, and kappa by marginal-likelihood grid on training groups; posterior lift `((k + kappa*p0)/(n + kappa))/b_bar`.
- **Pass gate:** delta > 0, both game- and ET-date-clustered 95% bootstrap CIs lower bounds > 0, and global BH q <= 0.05 and Holm <= 0.05.
- **EB-specific DEPLOYABLE FIX rule:** primary significant **and EB not worse than the pooled pair-direction lift** **and** NBA fold direction consistency **and** NHL direction replication.

## Data verification

| Input | Verified coverage / check |
|---|---|
| NBA historical legs (`fbq_ac1230_2_work/hist_panel.parquet`) | 73,146 NBA consensus_main legs matched 100% to `nba_box` (box date match 100%, zero DNP/zero-minute legs remained, 0 `translated_main_fair` rows); 209,626 same-player pair rows over 471 ET dates, 1,283 games, 564 players; seasons 2023-24 70,708 / 2024-25 72,232 / 2025-26 66,686. |
| NBA prop microstructure (`research/feature_mart/prop_lines/sport=basketball_nba`) | latest pregame snapshot, modal line, books >=1; 99.996% match to historical pair legs. |
| NHL historical legs (`fs_nhl_contracts_features.parquet`) | 12,773 real-vig book-contract legs after main-line dedupe (modal desc, books desc, abs(market_p-0.5) asc), 11,210 pairs over 302 ET dates, 386 games, 468 players; seasons 2023-24 2,824 / 2024-25 2,568 / 2025-26 2,616 / 2026-27 partial 3,202 (14 dates); outcome_match filtered true; 0 `translated_main_fair` rows. |
| Box panels (`nba_box.parquet`, `nhl_box.parquet`) | NBA 89,425 played player-games; NHL 162,317 rows. Prior-only features computed by expanding player game order, no test-date leakage. |
| PBP (`research/feature_mart/pbp/`) | NBA only 6 ET dates 2026-12-20..26, 1,111 played player-game rows; NHL PBP only 2 dates, no same-player pairs. PBP candidates tested only where prior-day coverage exists. |
| Dec-2026 F3 quote log x finalized results (`results.jsonl`) | Global F3 coverage gate PASSED: 24 ET dates 2026-12-03..29, 1,603,891 pregame ask-valid snapshot legs, 37,522 tickers, 1,090 games; NBA prop series subset 21 ET dates, 714,452 legs, 18,213 tickers, 142 games. Canonical test panel restricted to 2026-12-03..27; no fits on Nov 28-29, 2026. |
| F3 synchronized same-player pair panel | 46,639 raw pair legs (100% matched to box on ET slate date); 44,132 retained after excluding DNP/zero-minute and box-settlement-inconsistent legs (box settlement consistency 97.8%: ast 98.0%, pts 97.6%, reb 97.4%, tpm 98.3%); 16,026 latest-snapshot player-pair-direction rows over 18 ET dates, 121 games, 269 players; primary ask band [0.20,0.80] has 9,120 rows. |
| B1 close proxy (`gh039_work/inputs/sharp_cons_f3.parquet`) | only 2026-12-15..26, 17,930 rows; matched only 8.4% of F3 primary-band pairs (670 rows). Coverage <50% -> B1 comparison coverage gate fails. |
| Real Kalshi combos (`data/real_kalshi_combos.jsonl`) | 2,867 records, 1,508 with legs, 332 parsed same-game legs, 301 same-player multi-stat groups; logged placed combos only, not a synchronized quote panel; no executable same-player 2-stat pair asks for these pairs. |

**Guardrails:** no SQLite database was opened or written; zero `translated_main_fair` rows used; exact taker fee `ceil(0.07*p*(1-p)*100)/100`; spread <= 0.05; UTC timestamps converted to America/New_York ET slate dates before box joins; DNP/void excluded; no maker-ROI claim and no maker simulator claim; no bets, trading APIs, recorder, daemon or live-model edits; `data/real_kalshi_combos.jsonl` read only and not modified.

## Primary NBA result

OOS pooled across both folds: 138,918 pair-direction rows over 319 ET dates and 862 games. Observed joint hit rate was 0.2897 versus independence `mean(b)=0.2501` (observed lift 1.159x).

| Model | Mean p | Log-loss | Brier | ECE (10 bins) |
|---|---:|---:|---:|---:|
| Raw player lift `p_raw` | 0.2866 | 0.61155 | 0.20858 | 0.0478 |
| EB archetype-shrunk `p_eb` | 0.2912 | 0.59181 | 0.20164 | 0.0040 |
| Pooled pair-direction lift `p_pooled` | 0.2912 | 0.59130 | 0.20143 | 0.0016 |
| Paired global lift `p_global` | 0.2908 | 0.59538 | 0.20313 | 0.0021 |

| Contrast (positive = first-named newer model better) | Delta log-loss / Brier | Game-cluster 95% CI | ET-date-cluster 95% CI | p (max of clusters) |
|---|---:|---|---|---:|
| EB vs raw, log-loss | **+0.01975** | [0.01783, 0.02159] | [0.01777, 0.02187] | 0.0005 |
| EB vs raw, Brier | **+0.00694** | [0.00625, 0.00766] | [0.00616, 0.00770] | 0.0005 |
| EB vs pooled, log-loss | **-0.000498** | [-0.000889, -0.000112] | [-0.000894, -0.000096] | 0.993 |
| EB vs pooled, Brier | -0.000210 | [-0.000371, -0.000052] | [-0.000382, -0.000040] | 0.994 |
| EB vs global pooled lift, log-loss | +0.00358 | [0.00289, 0.00426] | [0.00292, 0.00428] | 0.0005 |
| Raw vs pooled, log-loss | -0.02025 | [-0.02228, -0.01836] | [-0.02235, -0.01811] | 1.000 |

The preregistered primary gate for **EB vs raw** passes: BH q = 0.00142 and Holm = 0.0455 in the global 91-row ledger, both cluster CIs are well above zero, and both under and over directions agree (under +0.01963, over +0.01987; both p=0.0005).

| Fold | Test rows | ET dates | Game overlap | kappa | Mean shrink weight | EB vs raw log-loss | EB vs pooled log-loss |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2024-25 | 72,232 | 160 | 0 | 8,000 (grid ceiling) | 0.002 | +0.02403 (p=0.0005) | -0.000568 |
| 2025-26 | 66,686 | 159 | 0 | 8,000 (grid ceiling) | 0.003 | +0.01510 (p=0.0005) | -0.000423 |

Unseen player-pair shares were 12.1% and 11.2%; Unknown-archetype shares were 8.9% and 8.5%. Note kappa hit the upper grid bound (8,000), so EB is already shrinking almost all the way to the archetype-mean model and still trails the simpler pooled pair-direction lift.

## Why the verdict is NO EDGE rather than DEPLOYABLE FIX

EB beats raw player lifts strongly and consistently, but the archetype-shrunk estimates are slightly **worse** than a single pooled lift per pair x direction: EB vs pooled log-loss delta = -0.000498 (game CI [-0.000889, -0.000112], date CI [-0.000894, -0.000096]), and pooled also wins on Brier (-0.000210) and ECE (0.0016 vs 0.0040). The preregistered DEPLOYABLE FIX rule explicitly required EB not to be worse than pooled, so it fails. The real finding is that raw player-pair lifts are noisy and overconfident, and almost all of the gain comes from shrinkage to the pair-direction pooled lift, not from the player-archetype layer. EDGE is impossible without real same-player 2-stat combo quotes; product-of-single-leg-asks ROI is diagnostic only.

## NHL replication

OOS pooled across three folds: 8,386 pair-direction rows over 200 ET dates and 282 games; observed joint hit 0.2826 vs independence `mean(b)=0.2501` (lift 1.130x).

| Model | Mean p | Log-loss | Brier | ECE |
|---|---:|---:|---:|---:|
| Raw `p_raw` | 0.2814 | 0.63459 | 0.21474 | 0.0819 |
| EB `p_eb` | 0.2890 | 0.58901 | 0.20025 | 0.0178 |
| Pooled `p_pooled` | 0.2886 | 0.58827 | 0.19996 | 0.0175 |

| Contrast | Delta | Game CI | Date CI | p |
|---|---:|---|---|---:|
| EB vs raw log-loss | **+0.04558** | [0.03796, 0.05293] | [0.03526, 0.05701] | 0.0005 |
| EB vs raw Brier | +0.01449 | [0.01205, 0.01696] | [0.01098, 0.01819] | 0.0005 |
| EB vs pooled log-loss | -0.000746 | [-0.00148, -0.000009] | [-0.001467, -0.000023] | 0.9785 |
| Raw vs pooled log-loss | -0.04632 | [-0.05421, -0.03851] | [-0.05898, -0.03557] | 1.000 |

Folds: 2024-25 EB vs raw +0.04671 (kappa 75), 2025-26 +0.04840 (kappa 100), 2026-27 partial 14 ET dates +0.04236 (kappa 200). All three folds had zero train/test game overlap and agree in direction; under +0.05217 and over +0.03898. EB still loses narrowly to pooled in every NHL fold and overall. So the direction replicates, but the archetype layer adds no value over pooled in NHL either.

## Dec-2026 F3 canonical Design B execution check (secondary, diagnostic)

Canonical Design B folds from `fbq911_canonical_dec2026_split.json` were fitted only on each fold's earlier training dates plus historical 2023-26 NBA pairs; the frozen 2023-26 model was also scored as a diagnostic. Primary ask band [0.20,0.80] OOS has 7,929 pair-direction rows over **14 ET dates** and 107 games (canonical test window 12-07..13, 12-14..19, 12-21..27; no NBA pair rows on 12-26; 14 dates is one short of the 15-date EDGE requirement). All-valid-ask sensitivity has 14,114 rows over the same 14 dates.

Primary-band calibration:

| Model | Mean p | Log-loss | Brier | ECE |
|---|---:|---:|---:|---:|
| Raw `p_raw` | 0.2717 | 0.5774 | 0.1788 | 0.0419 |
| EB `p_eb` (Design B refit) | 0.2738 | 0.5175 | 0.1703 | 0.0176 |
| Pooled `p_pooled` | 0.2752 | 0.5171 | 0.1701 | 0.0211 |
| Global pooled `p_global` | 0.2735 | 0.5159 | 0.1693 | 0.0138 |
| Frozen EB `p_eb_frozen` | 0.2979 | 0.7608 | 0.2489 | 0.1768 |

Primary-band contrasts: EB vs raw log-loss +0.05992 (game CI [0.04350, 0.07694], date CI [0.03845, 0.08285], p=0.0005), Brier +0.00850; EB vs pooled log-loss -0.000457 (CI spans zero, p=0.765); EB vs global pooled -0.00161 (p=0.874). Fold EB-vs-raw log-loss deltas: fold1 (6 dates, 2,868 rows) +0.05111; fold2 (3 dates, 1,884) +0.05186; fold3 (5 dates, 3,177) +0.07265; EB vs pooled is negative in all three folds (-0.00032, -0.00027, -0.00069). The frozen 2023-26 model is badly miscalibrated on Dec-2026 (ECE 0.177), confirming that fold-refitting on earlier Dec dates is necessary; even so EB does not beat pooled.

Against market/Kalshi and B1:

- Primary band model vs Kalshi mid product `b`: log-loss +0.00250 (CI [-0.00084, 0.00614], p=0.124), Brier +0.00043 (p=0.347) - positive point estimate but not significant.
- All-valid asks model vs mid: log-loss -0.01609 (CI [-0.02243, -0.01013], p=1.000), Brier -0.00191; the model is worse than mid outside the primary ask band.
- B1 close subset: only 670 rows (8.4% coverage); EB is worse than B1 on log-loss (-0.00972) and Brier (-0.00463). Coverage gate fails.

### Fee-adjusted ROI diagnostic (NOT executable combo ROI)

Using the exact fee `ceil(0.07*p*(1-p)*100)/100` on the product of single-leg asks, selected when `p_model > ask_product + fee` (diagnostic only; single-leg products of asks are not real combo quotes):

| Diagnostic selection | n | ET dates | Hit rate | Mean cost | ROI | Game CI | Date CI | p |
|---|---:|---:|---:|---:|---:|---|---|---:|
| EB selected | 3,384 | 14 | 0.3534 | 0.3160 | +11.85% | [7.30%, 16.39%] | [7.58%, 17.72%] | 0.0005 |
| Raw selected | 3,681 | 14 | 0.3230 | 0.2896 | +11.53% | [6.60%, 16.32%] | [6.27%, 15.74%] | 0.0005 |
| Pooled selected | 3,329 | 14 | 0.3617 | 0.3212 | +12.59% | [8.40%, 16.84%] | [9.17%, 17.06%] | 0.0005 |
| All primary-band pairs | 7,929 | 14 | 0.2739 | 0.2609 | +5.00% | [1.00%, 8.95%] | [1.60%, 8.90%] | 0.005 |
| Price-matched placebo selected | 3,394 | 14 | 0.3276 | 0.3147 | +4.11% | [-0.52%, 9.08%] | [-1.55%, 9.34%] | 0.068 |

Price-matched placebo: `L_eb` permuted within fold x ask-product decile bins; EB beats placebo on log-loss by +0.00800 (game CI [0.00385, 0.01248], date CI [0.00272, 0.01364], p=0.0005). The EB selection diagnostic ROI looks positive, but it is a product-of-single-leg-asks diagnostic, not executable same-game combo ROI; it also has only 14 ET dates (<15), and the model fails the B1 comparison and all-valid-ask mid comparison. **EDGE gate: FAIL** (see metrics `f3_gate_checks`; `real_combo_quote_panel_available=false`, `product_of_asks_is_diagnostic_only=true`, `dates_primary_band_ge_15=false`, `b1_coverage_ge_50=false`, `model_beats_b1_brier=false`, `model_beats_b1_logloss=false`).

## Mandatory autonomous feature discovery

All 16 preregistered candidates were tested with strict expanding-ET-date walk-forward logistic incremental tests on `logit(p_eb)` (intercept-only base recalibration vs base + standardized feature). All 16 are in the global BH/Holm ledger; **0 of 16 promoted** (all BH/Holm = 1.0; every delta was <= 0 or effectively zero, p >= 0.56).

| Candidate | Theme | Verified source columns | Strict WF panel (n rows / test dates) | Delta log-loss | p_cons | BH q / Holm |
|---|---|---|---:|---:|---:|---:|
| pbp_q1_share_prior | coach/rotation microstructure | `nba_player_box`: q1_minutes, minutes_box, did_not_play | 2,932 / 3 | -0.00064 | 0.890 | 1.0 / 1.0 |
| pbp_q4_share_prior | coach/rotation microstructure | `nba_player_box`: q4_minutes, minutes_box, did_not_play | 2,932 / 3 | -0.00130 | 0.991 | 1.0 / 1.0 |
| pbp_stint_rate_prior | coach/rotation microstructure | `nba_stints`: game_id, player_id (count of stint rows); `nba_player_box`: minutes_box | 2,932 / 3 | -0.00073 | 0.866 | 1.0 / 1.0 |
| pbp_usage_rate_prior | opportunity volume | `nba_player_box`: usage_proxy_per_min | 2,932 / 3 | -0.00044 | 0.963 | 1.0 / 1.0 |
| pbp_3pa_share_prior | scheme/shot-diet geometry | `nba_player_box`: tpa, fga | 2,926 / 3 | -0.00208 | 1.000 | 1.0 / 1.0 |
| box_minutes_cv_prior | role stability | `nba_box`: min, dnp | 134,820 / 310 | -0.00001 | 0.906 | 1.0 / 1.0 |
| box_starter_rate_prior | coach/rotation role | `nba_box`: starter, dnp | 138,666 / 318 | -0.00040 | 0.996 | 1.0 / 1.0 |
| box_minutes_trend5_prior | rotation trend/fatigue | `nba_box`: min, date_et, dnp | 138,666 / 318 | -0.00042 | 0.996 | 1.0 / 1.0 |
| box_usage_cv_prior | opportunity volatility | `nba_box`: pts, reb, ast, min | 134,820 / 310 | -0.00001 | 0.925 | 1.0 / 1.0 |
| box_rest_days_prior | schedule/fatigue micro-context | `nba_box`: date_et, dnp | 137,862 / 316 | -0.00001 | 0.811 | 1.0 / 1.0 |
| prop_n_books_avg | market microstructure/liquidity | `prop_lines`: book, snapshot_ts, is_pregame | 138,726 / 318 | -0.00005 | 0.940 | 1.0 / 1.0 |
| prop_vig_avg | market microstructure/price efficiency | `prop_lines`: vig, book | 138,726 / 318 | -0.00000 | 0.562 | 1.0 / 1.0 |
| prop_hours_avg | market timing/freshness | `prop_lines`: hours_before_commence, is_pregame | 138,078 / 317 | -0.00003 | 0.907 | 1.0 / 1.0 |
| ks_spread_avg | market microstructure/spread | `quote_time_log`: yes_ask, yes_bid, no_ask, no_bid | 13,564 / 13 | -0.00034 | 0.975 | 1.0 / 1.0 |
| ks_log_volume_avg | market attention/liquidity | `quote_time_log`: volume | 13,564 / 13 | -0.00016 | 0.850 | 1.0 / 1.0 |
| ks_minutes_to_tip | market timing/freshness | `quote_time_log`: minutes_to_tip | 13,564 / 13 | -0.00009 | 0.897 | 1.0 / 1.0 |

Why so flat: the EB/pooled lift already absorbs most of the joint-level calibration; the box/prop candidates add no incremental info over it, PBP only covers 6 ET dates in Dec-2026 (prior-day features leave 3 strict-WF test dates), and quote-log microstructure is near the market baseline. No candidate is promoted.

## Multiple-testing ledger

91 test rows in `fbq978_work/multiple_testing_ledger.csv`, with global BH/Holm across all core contrasts, fold/direction checks, F3 diagnostics, ROI diagnostics and all 16 feature candidates: 33 rows BH q <= 0.05, 32 rows Holm <= 0.05. The primary NBA EB-vs-raw row has BH q = 0.00142 and Holm = 0.0455. The EB-vs-pooled row has negative delta and q = 1.0. All 16 feature candidates have q = 1.0.

## Verdict, confidence and next branches

**NO EDGE (moderate-high confidence).** The data are adequate for the preregistered test (NBA 138,918 OOS rows/319 ET dates, zero game overlap, NHL replicating across three folds, F3 14 dates/7,929 primary-band rows). EB shrinkage beats raw player lifts strongly and replicates everywhere, but the simpler pooled pair-direction lift is slightly better on log-loss, Brier and ECE in NBA, NHL and F3; the EB-not-worse-than-pooled gate fails. EDGE is impossible because no real executable same-player 2-stat combo quote panel exists and products of single-leg asks are diagnostics only; the B1 comparison is coverage-limited (<50%) and also favors B1 on the small matched subset.

**Next branches:**
1. Collect >=15 ET dates of real synchronized same-game two-stat combo/RFQ asks for the same-player stat pairs and test break-even markup directly against the pooled-lift (and EB-shrunk) joint probabilities; this tests whether the market leaves any executable edge after combo fees/spread.
2. Extend the shift/stint-level PBP coverage beyond 6 NBA / 2 NHL ET dates to full seasons (and add NHL PBP) so rotation/pre-shot-diet microstructure candidates can be tested on adequate multi-season samples; also investigate the 2.2% Kalshi-settlement vs box-stat mismatch before any F3 execution use.

## Artifacts and cleanup

- Report: `research/freebuff_runs/fbq978_stat_eb_shrinkage_same_player_pair_lifts.md`
- Metrics: `research/freebuff_runs/fbq978_stat_eb_shrinkage_same_player_pair_lifts.json` (compact; includes all fold, direction, F3, B1, ROI, placebo, feature and gate details)
- Script: `research/freebuff_runs/fbq978_stat_eb_shrinkage_same_player_pair_lifts.py`
- Work files: `fbq978_work/preregistration.json`, `fbq978_work/multiple_testing_ledger.csv`
- No `_preds.csv` kept: verdict is NO EDGE (preds CSV is kept only for EDGE or DEPLOYABLE FIX).
- No intermediate prediction dumps were written or left behind; no study report was overwritten (target paths were untracked before writing); no shared input parquets were modified.
