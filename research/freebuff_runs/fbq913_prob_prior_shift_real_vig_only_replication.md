# FBQ-913: Replicate the 90%+ prior shift on real-vig-only legs (child of DISC-012)

**Verdict: INCONCLUSIVE** — confidence **HIGH for the real-vig testable panels; the strict parent `consensus_main` filter cannot support a historical replication (15 rows at ask>=0.90).** Strongest counterargument first: DISC-012's improvement was produced by zero-vig `translated_main_fair` (`fair == ask`) rows; on real-vig 90%+ legs the prior shift has no reliable advantage and no fee-adjusted real-ask ROI. The strict historical `consensus_main` arm has only 15 ask>=0.90 rows total (13 test rows in 2024-25, zero in 2025-26), so the pre-registered >=2-season calibration gate cannot be met literally. An expanded real-vig book-consensus alternate-line proxy passes one of two seasons (2025-26), while the Dec-2026 real-Kalshi panels (fixed 14-date split and 18-date rolling-origin fallback) both fail: p_shift ECE/Brier CIs include 0 or worsen, and every fee-adjusted real-ask take/all-row ROI is <= 0 with CI lower bound <= 0. EDGE=False, DEPLOYABLE_FIX=False.

## Scope and hard rules

- Research only. No bets, no trading/quote/RFQ API calls, no live model/recorder/refresh loop/watchdog/port 8787/other process touched, no credential read/print/write, no git commit or push, no overwrite of any git-tracked report.
- Read-only inputs only. `data/odds_hist.db` was opened only through SQLite URI `file:...?mode=ro` with `PRAGMA query_only=ON` for a coverage count; no database was modified. No other SQLite database was opened; no `*.db-wal`/`*.db-shm` was opened. `data/real_kalshi_combos.jsonl` was not modified.
- All new files are inside `research/freebuff_runs/`: this report, the compact metrics JSON, the script, and small panel caches in `fbq913_work/`. No prediction CSV was kept because the verdict is not EDGE or DEPLOYABLE FIX.
- Guardrail 1 (no synthetic-ask ROI claims): `translated_main_fair` rows used in any metric/ROI claim = **0**. All historical DISC-012 rows with `price_source` not in `{consensus_main, kalshi_ask}` were dropped; all Kalshi forward metrics use real Kalshi asks with `ask - bid <= 0.05` and exact taker fee `ceil(0.07*p*(1-p)*100)/100`. No maker-ROI claim is made and the maker fill simulator was not needed.
- Guardrail 2 (ET slate dates / F3 coverage): all timestamps are converted to `America/New_York` ET `slate_date` (not UTC `[:10]`). F3 uses the full multi-date `research/model_continuous/quote_time_log/log/*.parquet` joined to `research/forward_tracker/results.jsonl` (27 ET dates, 67,431 settled legs), not a single-date `real_kalshi_combos.jsonl` slice.
- No Nov 28-29 2026 fitting or scoring: both dates are excluded (`bad_dates_present = []`).
- No naive independent SGP product and no nth-root RFQ smear. No maker-priced ROI or EDGE claim. No live/production code changed.

## 1. Coverage and dropped-row audit

### 1.1 Strict parent filter (DISC-012 historical panel, `fs_parlay_legs.parquet`)

| `price_source` | Total rows | ask>=0.90 rows | Dates | Games | Mean ask | Mean hit | ask-hit | fair==ask share |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `translated_main_fair` (BANNED) | 631,421 | 203,342 | 476 | 1,297 | 0.9570 | 0.9409 | +1.61 pp | 1.000 |
| `book_game_contract` (proxy) | 68,286 | 2,331 | 256 | 2,331 | 0.9525 | 0.9421 | +1.04 pp | 0.000 |
| `book_contract` (proxy) | 102,378 | 316 | 97 | 102 | 0.9397 | 0.9082 | +3.14 pp | 0.000 |
| `consensus_main` (real vig) | 147,886 | **15** | 15 | 15 | 0.9684 | 1.0000 | -3.16 pp | 0.000 |
| **Total ask>=0.90** | **206,004** | **206,004** | — | — | — | — | — | — |

- **Kept under strict filter:** 15 `consensus_main` ask>=0.90 rows (2 in 2023-24, 13 in 2024-25; both in NBA `tpm` NO; 0 in 2025-26).
- **Dropped as non-real-vig:** **205,989** ask>=0.90 rows (203,342 `translated_main_fair` + 2,331 `book_game_contract` + 316 `book_contract`).
- **Forward Kalshi file coverage:** 58,179 valid forward legs; 18,500 ask>=0.90 rows before spread/date filters. `data/odds_hist.db` coverage probe (read-only): 689,912 `prop_lines` and 7,275 `events` across NFL/NBA/NHL (coverage counts only; not used to fit or score).

### 1.2 Panel K: Dec-2026 real Kalshi asks (`quote_time_log` + `results.jsonl`)

- 591 quote parquet files; 152,397 latest pregame ask-valid rows; 34,399 lines in `results.jsonl`; 33,913 finalized yes/no tickers; **67,431 settled legs joined** across **27 ET dates** (2026-12-03 -> 2026-12-27), satisfying the full F3 gate (>=15 dates and >=23k legs). Not a single-date `real_kalshi_combos.jsonl` slice.
- After ask>=0.90, spread<=0.05, settled-result, and Nov 28-29 exclusion: **11,811 legs**, **948 games**, **27 ET dates**. Dropped by spread > 0.05: 1,269; DNP excluded: 0 (box matched NBA 4,540 / NHL 718 legs; unmatched 407 / 65; box coverage ends 2026-12-26 so 2026-12-27 prop legs have no box match and are kept).
- By sport (ask>=0.90 final): NBA 4,947 legs / 129 games / 19 dates, mean ask 0.9351, hit 0.9250 (+1.01 pp); NCAAB 6,081 / 702 / 19, mean ask 0.9495, hit 0.9369 (+1.26 pp); NHL 783 / 117 / 16, mean ask 0.9269, hit 0.9272 (-0.03 pp).
- Fixed split: train 2026-12-03..12-10 = 4,237 legs; test 2026-12-11..2026-12-27 = **7,574 legs / 557 games / 14 ET dates**. The fixed test window has only 14 settled ET dates (Dec 15, 20 and 24 have no settled ask>=0.90 legs), one below the 15-date requirement. A pre-specified chronological 3-fold rolling-origin fallback (`DESIGNB`: train through 12-06/12-13/12-19; test 12-07..13 / 12-14..19 / 12-21..27) supplies **9,481 test legs / 714 games / 18 ET dates** with zero game overlap.

### 1.3 Panel S: expanded real-vig book-consensus alternate lines (`sharp_event_odds.parquet`)

Because strict `consensus_main` lacks historical 90%+ rows, an additional real-vig-only panel was built from real bookmaker offers with vig (latest snapshot per book/market/outcome/line, implied probability, median across >=3 books, alternate spreads/totals for NBA/NHL/NFL, graded against the local games tables with ET slate dates). It is labelled **real-vig book consensus on offered alternate lines**, **NOT** parent `consensus_main` and **NOT** a Kalshi ask; no Kalshi fee or ROI is claimed for it.

- Raw consensus ask>=0.90 rows: 28,258; matched to local games: 93.75%; pushes dropped: 1,767; final: **26,093 legs**, 4,889 games, 2024-09-05 -> 2026-12-26.
- Seasons: 2024-25 = 6,416; 2025-26 = 11,421; 2026-27 = 8,256. Sports: NBA 14,153; NFL 7,280; NHL 4,660. `translated_main_fair` rows used = 0; no Nov 28-29 rows.

## 2. Method

- **Pre-registered walk-forward blocks.** Strict parent filter: `STRICT_NBA_2024-25` (train 2023-24 = 2 rows, test 2024-25 = 13 rows), `STRICT_NBA_2025-26` (train 2023-24+2024-25 = 15 rows, test 2025-26 = 0), plus the two dropped parent blocks (`STRICT_NCAAB_2025-26_book_proxy`, `STRICT_NCAAB_2026-27_fwd_kalshi_ask` with no strict-filter training data). Expanded real-vig book consensus: `SHARP_BOOK_2025-26` (train 2024-25, test 2025-26), `SHARP_BOOK_2026-27` (train 2024-25+2025-26, test 2026-27). Real Kalshi asks: `KALSHI_DEC2026_FIXED` (train 12-03..12-10, test 12-11..12-27) and `KALSHI_DEC2026_DESIGNB` (3-fold rolling-origin fallback).
- **Selection / raw probability.** ask>=0.90 and <1.0; raw `p = ask`; settled binary hit; spread<=0.05 for Kalshi; DNP/zero-minute excluded where box matches; all probabilities clipped to [0.01, 0.99].
- **Base-rate prior shift (reused from DISC-012).** Per training season, compute `base_rate` and `mean_p_train` by sport x market x side (min n=100; fallback side, then sport). Fit `lambda` on training 90%+ rows by log-loss, bounded [0, 3]; Brier-optimal `lambda` and `lambda=1` are sensitivities. `p_shift = clip(p + lambda * (base_rate - mean_p_train), 0.01, 0.99)`.
- **Controls.** Platt (`logit(p) = a + b*logit(ask)`, log-loss fit), isotonic regression on the 1-cent ask grid, production `cap95 = min(p, 0.95)` and `cap94`.
- **Metrics.** ECE90 = `|mean(pred) - mean(hit)|` on the 90%+ selected rows (primary), fixed-bin ECE (diagnostic), Brier, log-loss, calibration gap.
- **Uncertainty / multiplicity.** 5,000-replicate bootstrap, seed 20261228; date-cluster primary, game-cluster secondary. Two-sided bootstrap p-values; BH q and Holm p. Primary family = 8 tests (4 main blocks x ECE90/Brier, p_shift vs raw); secondary family = 140 contrasts; per-block/pool diagnostics = 32 tests; feature family = 16 tests. Strict-filter blocks have no primary q because they are underpowered/excluded from the 4-block primary family.
- **Fee-adjusted ROI.** Exact taker fee `ceil(0.07*ask*(1-ask)*100)/100`, cost = ask + fee; post-fee ROI on all rows and on take rows where `p_model > ask + fee`; RFQ-95 sensitivity (5% payout haircut); game- and date-clustered ROI CIs; price-matched within-sport take-cell placebo (200 draws). No ROI on zero-vig or book-consensus panels.
- **Feature discovery.** 16 new candidate variables WF-tested with a logistic incremental model (`a + b*logit(ask) + c*feature`) against a recalibrated ask-only baseline, date-clustered Brier/log-loss deltas and BH/Holm: schedule/fatigue/form/line-distance features from local games tables (`rest_diff`, `team_b2b`, `form_diff`, `margin_diff`, `line_dist` in two book-consensus blocks) and market-microstructure features from the Dec-2026 Kalshi quote log (`ask_drift`, `spread`, `log_volume`, `log_oi`, `log_minutes`, `log_nsnaps`). Box tables were used for DNP exclusion; no box/PBP feature improved OOS proper scores.

## 3. Results

### 3.1 Pre-registered calibration gate (p_shift vs raw)

Positive delta = candidate improves. Gate: ECE90 and Brier delta > 0 with date-cluster 95% CI lower > 0, p2 <= 0.05, primary BH q <= 0.05, n >= 50 and >=14 ET dates, in >=2 seasons.

| Block | Source | n_train / n_test | Test dates / games | `lambda` | Raw ECE90 / Brier | p_shift ECE90 / Brier | dECE90 [95% CI], q | dBrier [95% CI], q | Block pass |
|---|---|---:|---:|---:|---|---|---|---|---|
| `STRICT_NBA_2024-25_consensus_main` | real-vig `consensus_main` | 2 / 13 | 13 / 13 | 1.854 | 3.405 pp / 0.001608 | 1.222 pp / 0.000166 | +2.182 pp [+1.213, +3.145], q not powered | +0.001442 [+0.000687, +0.002279], q not powered | No (n=13, <50/14d) |
| `STRICT_NBA_2025-26_consensus_main` | real-vig `consensus_main` | 15 / 0 | — | — | — | — | — | — | No (empty test) |
| `STRICT_NCAAB_2026-27_fwd_kalshi_ask` | real Kalshi (test only) | 0 / 16,080 | — | — | — | — | — | — | No (no strict-filter training rows) |
| `STRICT_NCAAB_2025-26_book_proxy` | dropped book proxy | 0 / 0 | — | — | — | — | — | — | No (dropped) |
| `SHARP_BOOK_2025-26` | real-vig book consensus alt lines | 6,416 / 11,421 | 198 / 1,895 | 0.991 | 3.588 pp / 0.109141 | 0.026 pp / 0.107879 | +3.562 pp [+1.843, +3.590], q=0.0032 | +0.001262 [+0.000594, +0.001940], q=0.0032 | **Yes** |
| `SHARP_BOOK_2026-27` | real-vig book consensus alt lines | 17,837 / 8,256 | 94 / 829 | 1.005 | 3.149 pp / 0.083532 | 0.540 pp / 0.082752 | +2.610 pp [+0.144, +3.703], q=0.1109 | +0.000781 [-0.000153, +0.001744], q=0.1408 | No (Brier CI spans 0; BH q > .05) |
| `KALSHI_DEC2026_FIXED` | real Kalshi asks | 4,237 / 7,574 | 14 / 557 | 1.118 | 0.904 pp / 0.061605 | 0.483 pp / 0.061804 | +0.421 pp [-0.829, +1.375], q=0.496 | -0.000199 [-0.000499, +0.000028], q=0.141 | No (14 dates <15; Brier worse; CIs span 0) |
| `KALSHI_DEC2026_DESIGNB` | real Kalshi asks (3-fold) | — / 9,481 | 18 / 714 | per-fold | 1.000 pp / 0.062812 | 0.251 pp / 0.062910 | +0.749 pp [-0.229, +1.294], q=0.185 | -0.000097 [-0.000253, +0.000060], q=0.248 | No |

- **Strict real-vig consensus_main + real Kalshi replication: 0 of 2 required seasons** (only 1 underpowered 13-row block; no second season data).
- **Expanded real-vig book-consensus proxy: 1 of 2 seasons passes** (`SHARP_BOOK_2025-26` only); `SHARP_BOOK_2026-27` passes neither BH-gated ECE nor Brier. The pass gate (`distinct_seasons_pass >= 2`) is **False**.
- On the one passing expanded block, `p_shift` also edges out Platt/isotonic/cap95 on Brier (0.107879 vs 0.107961 / 0.107962 / 0.109110); on the 2026-27 block Platt (0.082608) and isotonic (0.082584) beat p_shift (0.082752) on Brier, and isotonic (0.636 pp) beats p_shift ECE (0.540 pp) only on Brier while p_shift has lower ECE.
- On the Dec-2026 real-ask fixed block, Platt Brier 0.061570, isotonic 0.061601, raw 0.061605 and p_shift 0.061804; Kalshi mid Brier 0.061487 / log-loss 0.237124 is better than p_shift (0.061804 / 0.239603) and raw (0.061605 / 0.238114). B1_market_close is unavailable for the 90%+ Kalshi population (no full real-vig main-line close matched to NBA/NHL prop alt rungs and NCAAB spread/total), so the dual-baseline EDGE gate cannot be satisfied.
- **Secondary Kalshi by sport (fixed split):** NBA n=3,637 (12 dates): raw ECE 0.968 / Brier 0.068534; p_shift 0.034 / 0.068543; Platt 0.169 / 0.068469; cap95 0.411 / 0.068528. NCAAB n=3,562 (11 dates): raw 1.217 / 0.056425; p_shift 0.219 / 0.056651; Platt 0.104 / 0.056311; isotonic 0.096 / 0.056223. NHL n=375 (8 dates): raw 2.688 / 0.043611; p_shift 5.218 / 0.045611; raw and cap95 are better than p_shift.

### 3.2 Fee-adjusted ROI at real Kalshi asks

| Block / subset | Model / rule | n | ET dates | Post-fee ROI | Date-cluster 95% CI | Game-cluster 95% CI | BH q / Holm | Placebo mean ROI [CI], p |
|---|---|---:|---:|---:|---|---|---|---|---|
| `KALSHI_DEC2026_FIXED` all | p_shift / all | 7,574 | 14 | -2.00% | [-2.60%, -1.35%] | [-2.76%, -1.31%] | 1.0 / 1.0 | not applicable (population) |
| `KALSHI_DEC2026_FIXED` take | p_shift / `p>ask+fee` | 634 | 14 | -0.95% | [-2.94%, +1.17%] | [-3.31%, +1.17%] | 1.0 / 1.0 | -1.96% [-3.46%, -0.27%], p=0.328 |
| `KALSHI_DEC2026_NBA` take | p_shift / `p>ask+fee` | 422 | 12 | -0.84% | [-3.32%, +1.83%] | [-3.59%, +1.63%] | 1.0 / 1.0 | -3.17% [-5.41%, -0.59%], p=0.090 |
| `KALSHI_DEC2026_NCAAB` take | p_shift / `p>ask+fee` | 212 | 11 | -1.15% | [-5.76%, +4.24%] | [-5.62%, +2.55%] | 1.0 / 1.0 | +0.61% [-1.64%, +2.78%], p=0.100 |
| `KALSHI_DEC2026_NHL` all | p_shift / all | 375 | 8 | +1.80% | [-1.46%, +4.29%] | [-1.06%, +4.35%] | 0.608 / 1.0 | not applicable; no take rows |

- No real-ask ROI cell has a date- or game-cluster 95% CI lower bound > 0; no ROI cell reaches BH q <= 0.05 and Holm; none reaches the >=50-bet / >=15-ET-date / dual-baseline EDGE gate. Take-cell placebos do not show positive selection edge (the fixed-split pooled take placebo is more negative than the model, and the NCAAB take cell is negative with placebo positive).
- RFQ-95 sensitivity and post-fee edge: on the fixed Kalshi test panel, all-row gross edge is -0.904 pp, post-fee edge -1.904 pp, and RFQ-95 post-fee edge -6.569 pp. `p_shift` takes 634 rows (8.37%) where `p > ask + fee`; their post-fee ROI is -0.95% (date CI [-2.94%, +1.17%]) and RFQ-95 post-fee ROI is -5.90% (CI [-7.79%, -3.89%]). Raw, Platt, isotonic and cap95 take zero rows on this fixed block (all mean model edges negative). No maker-ROI claim is made and no maker simulator is required.

### 3.3 Feature discovery (16 WF OOS candidates; BH/Holm across all 16)

No candidate improves OOS Brier or log-loss after BH/Holm. The only BH-significant Brier entries are **negative** (features that worsen the recalibrated ask baseline):

| Block | Feature | n_train / n_test | dBrier [95% CI], p2 | BH q / Holm | Direction |
|---|---|---:|---|---:|---|
| `SHARP_BOOK_2026-27` | `rest_diff` | 17,837 / 8,256 | -0.0000255 [-0.0000495, -0.0000082], p=0.0012 | 0.016 / 0.019 | worsens |
| `KALSHI_DEC2026_FIXED` | `spread` | 4,237 / 7,574 | -0.0001125 [-0.0001839, -0.0000396], p=0.0020 | 0.016 / 0.030 | worsens |
| `SHARP_BOOK_2025-26` | `rest_diff` | 6,416 / 11,421 | +0.0000019 [-0.0000007, +0.0000047], p=0.138 | 0.350 / 1.0 | insignificant |
| `SHARP_BOOK_2025-26` | `team_b2b` / `form_diff` / `margin_diff` / `line_dist` | 6,416 / 11,421 | all dBrier <= 0; p >= 0.30 | q >= 0.539 / Holm 1.0 | no gain |
| `SHARP_BOOK_2026-27` | `team_b2b` / `form_diff` / `margin_diff` / `line_dist` | 17,837 / 8,256 | all p >= 0.51 | q >= 0.597 / Holm 1.0 | no gain |
| `KALSHI_DEC2026_FIXED` | `ask_drift`, `log_volume`, `log_oi`, `log_minutes`, `log_nsnaps` | 4,237 / 7,574 | all p >= 0.040 but q >= 0.205 after BH; `ask_drift`/`log_volume`/`log_oi` dBrier negative | q >= 0.205 / Holm >= 0.560 | no gain |

Feature ledger: 16 tests; BH q <= 0.05 for 2 (both worsening features), Holm <= 0.05 for 2; **0 beneficial**. This sweep therefore produces no deployable new variable.

## 4. Interpretation / failure analysis

1. **The parent's NBA historical pass is not real-vig.** The 2023-26 NBA `translated_main_fair` rows have `ask == fair` on 100% of 631,421 rows; under strict `price_source == consensus_main`, only 15 ask>=0.90 rows remain across all historical seasons (2 in 2023-24, 13 in 2024-25; none in 2025-26). The literal two-season replication is impossible with the strict filter; the 13-row 2024-25 block is directionally positive but cannot power the gate.
2. **Real-vig book-consensus proxy partially supports the mechanism but does not replicate across two seasons.** `SHARP_BOOK_2025-26` shows a large ECE90 and Brier improvement (3.56 pp ECE, 0.00126 Brier, BH q=0.0032) driven by the real-vig book consensus being overconfident (mean ask 0.9128 vs hit 0.8769). `SHARP_BOOK_2026-27` shows the same direction in ECE90 (2.61 pp) but fails BH (q=0.111), and its Brier CI spans 0; Platt and isotonic beat p_shift on Brier. This is not enough to certify the prior shift as a deployable method, and this panel is not the strict `consensus_main` population.
3. **Dec-2026 real Kalshi asks show no reliable prior-shift gain.** On the fixed 14-date test split, p_shift cuts ECE90 from 0.904 pp to 0.483 pp but worsens Brier by 0.000199 and log-loss by 0.00149; ECE/Brier CIs include 0 and BH q is 0.14-0.50. The 18-date rolling-origin fallback has the same pattern (ECE improves +0.749 pp but CI includes 0; Brier worsens -0.000097). The fixed test window is one date short of the 15-date requirement; extending the fallback does not rescue it.
4. **No fee-adjusted real-ask edge.** At 90%+ prices the exact taker fee (~1.0 pp) plus spread eats any sub-1 pp calibration gain. All-row post-fee ROI is -2.00% on the fixed split; take cells are -0.84% to -1.15% with CIs spanning 0 and no BH/Holm support; the only positive all-row ROI is NHL +1.80% on 8 dates and 375 rows, CI spans 0 and BH q=0.608. No price-matched placebo shows positive take-cell selection advantage.
5. **Dual baseline unavailable.** No full real-vig `consensus_main` close exists for the Kalshi 90%+ population (NBA/NHL prop alt rungs + NCAAB spread/total). `Kalshi mid` is available and beats p_shift on both Brier and log-loss in the fixed test panel; B1_market_close cannot be evaluated, so the EDGE gate would be false even without the ROI failure.
6. **F3 coverage is satisfied; guardrails are met.** Full multi-date F3 coverage is 27 ET dates / 67,431 settled legs, not single-date. `translated_main_fair` rows used = 0; ET conversion is used for Kalshi and sharp commence times and box dates match NBA/NHL game-date sets; no Nov 28-29 rows; no SQLite writes; no API/bet calls; no maker claim.

## 5. Verdict and next branches

**Verdict: INCONCLUSIVE** (EDGE=False, DEPLOYABLE_FIX=False). Confidence: **HIGH for the real-vig testable panels**; the strict parent `consensus_main` filter cannot support a historical replication (15 rows at ask>=0.90). Strongest counterargument confirmed: once the zero-vig `translated_main_fair` rows are removed, the strict historical pass has no statistical support, and the real-Kalshi Dec-2026 panel shows no reliable Brier/log-loss gain and no fee-adjusted ROI.

**Two next branches:**
1. **Accumulate a real-vig historical 90%+ panel with >=2 full seasons.** Build a multi-book closing consensus `main` archive on the exact Kalshi 90%+ leg definitions (including NBA/NHL prop alt rungs and NCAAB spreads/totals), with ET slate dates and result joins, so the strict `consensus_main` filter has enough rows to run the pre-registered two-season gate instead of the 15-row historical probe.
2. **Extend the Dec-2026 real-Kalshi panel to >=15 settled test ET dates with full B1 close coverage.** Run the same prior-shift/Platt/isotonic/cap95 comparison against matched real-vig close and Kalshi mid on the same legs, with pre-registered fee-aware ROI and a price-matched placebo, before considering any production calibration change. (Secondary: test market-class-specific priors on NCAAB spreads/totals once historical NCAAB rows exist; the current global constant shift is not evidence of a market-class prior effect.)

## 6. Reproduction and artifacts

- Script: `research/freebuff_runs/fbq913_prob_prior_shift_real_vig_only_replication.py` (includes strict filter audit, Panel K construction from `quote_time_log` + `results.jsonl`, Panel S construction from `sharp_event_odds.parquet`, DISC-012 modeling reuse, clustered bootstraps, BH/Holm, ROI/placebo, and 16 feature tests).
- Metrics JSON: `research/freebuff_runs/fbq913_prob_prior_shift_real_vig_only_replication.json` (compact metrics, coverage audits, block tests, multiplicity, ROI cells, pass/edge gates, verdict).
- Working panel caches: `research/freebuff_runs/fbq913_work/panel_k_90.parquet`, `panel_s_90.parquet`, `sharp_cons90_raw.parquet` (small; no prediction CSV kept because verdict is not EDGE/DEPLOYABLE FIX).
- Runtime settings: 5,000-replicate bootstrap, seed 20261228, ask>=0.90, spread<=0.05, exact taker fee, RFQ-95 sensitivity; no live/live-model files or DBs modified; no commit/push; target report and JSON verified not git-tracked before creation.
