# DISC-008: Learn-Then-Test risk-controlled leg-filter selection with a fixed familywise error budget across seasons

**Verdict: NO EDGE** — The Learn-Then-Test (LTT) fixed-sequence selector at FWER δ = 0.05 does select strictly fewer filters than BH on the Dec 2026 forward sample (1 vs 3 of 48), but the single LTT-selected filter has **negative post-fee ROI on real Kalshi asks** (−2.84% per $1 staked, date-clustered 95% CI [−5.07%, −0.21%], BH q = 1.000), while the 3-filter BH set has a higher mean ROI (−0.90%) and a lower false-selection rate (0.67 vs 1.00). Under the strict finite-sample Hoeffding–Bentkus p-values used by LTT for risk control, **zero of 48 filters** are selected by either LTT or BH. No filter in the 48-filter zoo has a positive lower 95% CI on post-fee ROI, none survives BH/Holm on Dec test ROI (0/48), and the 5% RFQ payout haircut turns every positive point ROI negative. The hypothesis of "no loss in realized post-fee ROI" and "lower false-selection rate with equal ROI" is rejected; the filter zoo is confirmed over-selected against executable prices.

## 1. Scope, hard rules, and guardrails

- Research only. No bets, no trading APIs, no queue/live-model/recorder/refresh-loop/watchdog/port-8787/other-agent process touched, no credentials or environment variables read, no git commit/push. All new files are inside `research/freebuff_runs/` (main script, compact JSON report, `disc008_work/` probes and run log; 788 KB of intermediates).
- Read-only SQLite: `data/odds_hist.db` opened only with URI `file:/workspace/master-betting/data/odds_hist.db?mode=ro` for a coverage probe (689,912 `prop_lines` rows, 2023-09-08 → 2026-10-21, NBA/NFL/NHL; 65 distinct NBA line values across games but **only the main line per player-game**, so no historical real-vig alt-line book ask exists). No DB was written, vacuumed, or checkpointed. Panels are existing derived parquet files.
- **Guardrail 1 (no synthetic-ask ROI/EDGE claims):** `translated_main_fair` (`fair == ask`, zero-vig; 431,804 calibration rows) is used **only** to define/calibrate filter thresholds via a zero-vig calibration score `hit − fair`; **no ROI or EDGE claim is made from any zero-vig row**. Real-vig `consensus_main` (98,462 rows, `fair == ask` rate 0.0000) is reported as a separate selection sensitivity, and all frozen test scoring uses real Kalshi asks (`price_source == 'kalshi_ask'` in `fs_parlay_forward_legs.parquet`, and `f3_panel.parquet` sourced from `quote_time_log` + `results.jsonl`). Zero `translated_main_fair` rows enter the Dec test panels.
- **Guardrail 2 (ET slate dates & full F3 coverage):** No raw UTC `[:10]` slicing on box or quote files. F3 coverage audit converts `game_start_utc` → `America/New_York` before taking the slate date: 482,440 valid settled side-quote rows, 29,469 unique legs, 935 games, **20 ET dates (2026-12-03 → 2026-12-25)**, coverage gate (≥15 dates, ≥23k legs) = True. Primary Dec 1–16 real-ask NBA panel has **13 ET dates** (12 valid dates have NaN asks), so it fails the strict `n_days >= 14` gate; the pre-registered F3 extension over Dec 3–25 has **17 ET dates** and is reported head-to-head with identical frozen filter sets. No single-date `real_kalshi_combos.jsonl` slice is used. `nba_box_2026.parquet` `slate_date` and `fs_parlay_forward_legs.parquet` `date` are both ET game dates; box-derived hit reconstruction agrees with panel `hit` on 99.80% of Dec NBA legs.
- **Guardrail 3 (maker adverse selection):** No maker-priced ROI or EDGE claim is made; all claims are taker real-ask only, so `maker_fill_simulator.py` is not required.
- **No Nov 28–29 fitting or scoring:** Calibration uses 2024-25 + 2025-26 seasons only; test windows start 2026-12-01 (F3 starts 2026-12-03); 11-28/11-29 excluded everywhere.
- Compute efficiency: single local Python + NumPy + pandas + DuckDB script (~30 s end-to-end), printing only compact JSON summaries.

## 2. Data and coverage

| Panel | Rows | ET dates | Games | Ask source | Mean ask | Mean hit | Role |
|---|---:|---:|---:|---|---:|---:|---|
| Calibration real-vig `consensus_main`, 2024-25+2025-26 | 98,462 | 323 | 874 | real book decimal implied (`fair != ask`) | 0.534 | 0.500 | real-vig selection sensitivity & WF 24→25 |
| Calibration zero-vig `translated_main_fair`, 2024-25+2025-26 | 431,804 | 323 | 874 | zero-vig proxy (`fair == ask`) | 0.8091 | 0.8065 | filter threshold calibration ONLY (no ROI claim) |
| Primary Dec 1–16 `kalshi_ask` NBA, ask ∈ [0.70,0.98] | 6,694 / 7,160 total | 13 | 87 | real Kalshi ask | 0.844 | 0.831 | frozen test |
| F3 Dec 3–25 NBA real-ask extension | 28,233 side rows / 14,126 tickers | 17 | — | real Kalshi ask (`spread <= 0.05`) | ~0.50 | — | `n_days >= 14` robustness |

Eligibility for filter scoring: `ask ∈ [0.70, 0.98]`, `n_prior >= 5` strictly prior games, valid causal features. F3 extension uses rung index − 1 as a monotone proxy for `alt_dist` (noted in JSON).

## 3. Method

**Strictly causal shared features.** Box histories from `fs_nba_base.parquet` (2023-24..2025-26) and `fbq704_work_v2/nba_box_2026.parquet` (2026-10-20..2026-12-25) are concatenated, deduplicated by `(pk, date)`, and sorted. For each player-date, all features use only the **last 24 strictly prior played games**: `minutes_cushion = pct_min24`, `prior_miss` = fraction of prior games failing the side's threshold `ceil(line)` (`YES: stat >= line`, `NO: stat < line`), `stat_z = (stat_mean_24 − ceil(line)) / max(stat_sd_24, 1)`. Identical code runs on calibration and Dec test.

**Frozen 48-filter zoo** (defined a priori across the four requested dimensions; 20 single-dimension, 16 two-way, 12 three/four-way):
- `stat`: PTS / AST / REB / TPM / NO_TPM / ALL
- `alt rung`: `alt_dist <= {0, 1, 2, 5}`
- `prior-miss`: `prior_miss <= {0.05, 0.10, 0.15, 0.20, 0.25}`
- `minutes cushion`: `pct_min24 >= {0.50, 0.65, 0.75, 0.85, 0.90}`
- composites including `PROD_ZOO` = `ask>=0.80 & prior_miss<=0.15 & minutes_cushion>=0.65 & alt_dist<=5`, plus `Z_M05 = stat_z >= 0.5`.

**Risk control and p-values.** For each filter j, the null is `H_j: E[hit − ask − fee] <= 0` (selecting j is a false selection). Two p-value families are computed on calibration seasons:
1. **HB (finite-sample, primary LTT guarantee):** per-date cluster mean edge `c_d` (dates with ≥5 legs), loss `ℓ_d = (1 − c_d)/2 ∈ [0,1]`, risk tolerance `α = 0.5`. `p_j = min(exp(−n h₁(R̂∧0.5, 0.5)), e·P(Bin(n,0.5) ≤ ceil(n R̂)))`, valid under date-cluster independence (Angelopoulos et al., LTT Proposition 1); n = 323 calibration dates.
2. **CLT (asymptotically valid, power comparison):** one-sided game-clustered (`gid`, n = 874) and date-clustered (`date`, n = 323) cluster-robust z-tests, which LTT permits for large samples.

**Selectors at δ = 0.05:** LTT fixed-sequence multi-start (Algorithm 1, 8 starts, per-start threshold 0.00625, a priori ordering by structural strictness), LTT Bonferroni (`p <= 0.05/48`), BH (FDR 0.05), and Holm (FWER 0.05). All selected sets are then frozen and scored once on Dec 2026.

**Test metrics.** Exact Kalshi taker fee `ceil(0.07·p·(1−p)·100)/100`; per-$1-staked post-fee ROI `mean(hit − ask − fee)`; date-clustered bootstrap B = 4,000 (seed 20261226) for 95% CIs and one-sided p-values; BH/Holm across all 48 test ROI p-values; RFQ haircut sensitivity `mean(H·hit − ask − fee)` for H = 0.95, 0.90. False-selection rate on test = fraction of selected filters with point ROI ≤ 0.

## 4. Calibration selection (2024-25 + 2025-26)

| Calibration panel | p-value mode | LTT fixed-seq | LTT Bonferroni | BH (0.05) | Holm (0.05) |
|---|---|---:|---:|---:|---:|
| Zero-vig proxy (threshold calibration) | HB date (finite-sample) | **0** | **0** | **0** | **0** |
| Zero-vig proxy | CLT date | 1 | 3 | 3 | 3 |
| Zero-vig proxy | CLT game (`gid`) | **1** | 3 | 3 | 3 |
| Real-vig `consensus_main` | HB date | 0 | 0 | 0 | 0 |
| Real-vig `consensus_main` | CLT date / gid | 0 | 0 | 0 | 0 |

- Finite-sample HB p-values range from 0.9319 to 1.0000 on the proxy panel (min detectable cluster mean edge under HB + Bonferroni at n = 323 dates is ~20 pp; ~12 pp at n = 874 games), so the LTT finite-sample guarantee rejects the entire zoo. This is a genuine power limitation of HB date clustering at realistic 1–2 pp leg edges, not a computational artifact.
- Under CLT p-values, BH/Holm/LTT-Bonferroni all select `YES_PMISS15` (p_gid = 2.14e-30, calibration proxy edge +2.19 pp), `Z_M05` (p_gid = 2.95e-16, +1.53 pp), `REB_PMISS15_MINCUSH65` (p_gid = 4.53e-4, +0.70 pp); LTT fixed-sequence selects only `Z_M05`. **The finite-sample LTT selector is strictly more conservative than BH (1 < 3)**, as hypothesized.
- Real-vig `consensus_main` selects 0 filters under every mode (min p_gid = 0.713); historical real-vig main lines at ask ∈ [0.70, 0.98] show no positive filter edge.
- Strict walk-forward 2024-25 → 2025-26 on real-vig `consensus_main`: 0 filters selected on 2024-25 under all four selectors and all p-value modes (so no promoted filter to score in 2025-26).

## 5. Frozen Dec 1–16 2026 real-ask results (13 ET dates, 5,972 ask ∈ [0.70,0.98] legs)

| Frozen set (proxy CLT-gid calibration) | # selected | Mean post-fee ROI | Mean edge vs ask | False-selection rate | # lower CI ≤ 0 | # BH-sig ROI |
|---|---:|---:|---:|---:|---:|---:|
| LTT fixed-sequence | **1** | **−2.84%** | −1.53 pp | **1.00** | 1 | 0 |
| LTT Bonferroni | 3 | −0.90% | +0.29 pp | 0.67 | 3 | 0 |
| BH | 3 | −0.90% | +0.29 pp | 0.67 | 3 | 0 |
| Holm | 3 | −0.90% | +0.29 pp | 0.67 | 3 | 0 |
| LTT fixed-sequence (HB finite-sample) | 0 | — | — | — | — | — |

Individual selected filters on real Kalshi asks (exact fees, date-clustered 95% CIs):

| Filter | n legs | Mean ask | Hit rate | Edge vs ask | Post-fee ROI [95% CI] | BH q | RFQ H=0.95 ROI |
|---|---:|---:|---:|---:|---|---:|---:|
| `Z_M05` (LTT fixed-seq) | 1,538 | 0.8553 | 0.8401 | −1.53 pp | **−2.84% [−5.07%, −0.21%]** | 1.000 | −7.04% |
| `YES_PMISS15` (BH) | 828 | 0.8793 | 0.8865 | +0.72 pp | −0.44% [−2.86%, +1.79%] | 1.000 | −4.88% |
| `REB_PMISS15_MINCUSH65` (BH) | 540 | 0.8943 | 0.9111 | +1.68 pp | +0.57% [−2.32%, +2.25%] | 1.000 | −3.99% |

Best of all 48 filters on Dec test was `REB_PMISS15_MINCUSH65` at +0.57% with CI including zero, q_BH = 1.000 (Holm = 1.000), and **0/48** filters have a positive lower CI on ROI or survive BH/Holm. Every positive point ROI dies under the 5% RFQ haircut (best H=0.95 ROI = −3.99%).

**Production-baseline comparison** (same Dec 1–16 real-ask panel):

| Baseline | n legs | Mean ask | Hit rate | Post-fee ROI [95% CI] | H=0.95 ROI |
|---|---:|---:|---:|---|---:|
| Unfiltered high-ask [0.70,0.98] | 5,972 | 0.8444 | 0.8309 | −2.74% [−4.07%, −1.41%] | −6.90% |
| Production composite `PROD_ZOO` | 1,697 | 0.9028 | 0.9057 | −0.77% [−2.49%, +0.53%] | −5.30% |
| Ask ≥ 0.90 (production cap95 slice) | 1,923 | 0.9328 | 0.9116 | −3.12% [−4.84%, −1.25%] | −7.68% |

The production 0.94–0.95 ask cap is a probability-calibration rule and does not change the executable ask, so the ask≥0.90 slice still has significantly negative post-fee ROI. LTT fixed-sequence is worse than both the unfiltered pool and `PROD_ZOO`; BH/LTT-Bonferroni are statistically tied with `PROD_ZOO` (all CIs include zero).

## 6. Full F3 Dec 3–25 robustness (`n_days >= 14`, identical frozen filter sets)

Full F3 real-ask NBA panel: 28,233 side rows / 14,126 tickers / 17 ET dates.

| Frozen set | # selected | Mean post-fee ROI | False-selection rate | Best individual filter [95% CI] |
|---|---:|---:|---:|---|
| LTT fixed-sequence (`Z_M05`) | 1 | −2.18% | 1.00 | `Z_M05`: −2.18% [−3.60%, −0.63%], q = 1.000 |
| LTT Bonferroni / BH / Holm | 3 | −0.86% | 0.67 | `REB_PMISS15_MINCUSH65`: +0.44% [−1.58%, +2.11%], q = 1.000, H=0.95 −4.12% |

Direction and significance are unchanged on ≥14 ET dates with full F3 coverage.

## 7. Mechanism and conclusion

On 2024-25 + 2025-26 zero-vig proxy legs, several tight filters appear to have large positive calibration margins (`YES_PMISS15` +2.19 pp, `Z_M05` +1.53 pp) because the zero-vig fair is miscalibrated on selected high-ask alt-rung cells; CLT p-values with 431k legs make those deviations look overwhelming. On executable Dec 2026 Kalshi asks, the same filters lose 0.7–1.5 pp versus ask and another ~1.1–1.4 pp to exact taker fees. The single most "significant" calibration filter (`Z_M05`) is the worst performer out of sample, so stricter FWER control improves filter *count* (1 vs 3) but *worsens* realized ROI and false-selection rate. The finite-sample HB LTT guarantee is honest but too conservative at 323 date clusters to certify any of the 48 filters. This is a negative result: the current leg-filter zoo is over-selected relative to real-vig executable prices, and neither LTT nor BH rescues positive post-fee ROI.

Next step (not executed): apply the same LTT machinery directly to a multi-season real-vig executable ask tape with ≥15 ET dates per season so finite-sample HB p-values are evaluated on the actual taker price rather than a zero-vig proxy; until then, do not deploy filter-threshold selection from zero-vig calibration scores.

## 8. Artifacts

- `research/freebuff_runs/disc008_learn_then_test_leg_filter_selection.py` (reproducible single script, ~30 s)
- `research/freebuff_runs/disc008_learn_then_test_leg_filter_selection.json` (full p-values, selected sets, per-filter test CIs, F3 coverage audit)
- `research/freebuff_runs/disc008_work/` (small probe scripts, read-only `odds_hist` closing aggregate parquet, run log)
