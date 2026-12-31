# FBQ-999 — Dabble 16-leg Hedge with a Kalshi hedge on the weakest leg versus holding or cashing out

**Verdict: NO EDGE.** Confidence: high against a fee-adjusted EDGE for the standard 16-leg Hedge table on F3 real Kalshi asks; moderate overall because actual Dabble correlated-slip multipliers and actual cash-out/hedge execution at scale are unavailable. H2 is **INCONCLUSIVE** (no live quote panel) and H3 is **INCONCLUSIVE for generalization** (13 binary matched tickets over 3 ET dates).

- **Generated:** 2026-12-31T07:13:55Z by the Agent37 rerun; final artifacts assembled on 2026-12-31T07:14Z (research only; no bets, no API calls, no SQLite/DB writes, no live files touched).
- **Strongest counterargument first:** the weakest-leg hedge **does** reduce the preregistered “severe-half” loss indicator (`net <= -0.5`) by **9.55 percentage points** (76.93% -> 67.39%; ET-date CI [4.24, 14.87]pp, game CI [3.66, 15.13]pp, zero of 600 bootstrap draws crossed zero), so a risk-averse bettor could value the lower frequency of large net losses even without positive EV. That result does **not** rescue the strategy: the reduction comes entirely from flipping 6-miss, **0.5x-payout** slips from `-0.50` to slightly above `-0.50`; the **payout-zero total-loss rate is unchanged at 59.66%**, average P&L in those total-loss states worsens from `-$1.000` to `-$1.022` per $1 stake, and the hedge costs **$0.810 per slip on average**. The less-negative aggregate ROI shown below (`-15.68%` vs `-24.77%`) is denominator dilution from adding hedge outlay, not improved dollars: paired mean net P&L changes by **-$0.036** per $1 original Dabble stake. There is no positive-ROI or cheaper-loss-protection result, and the real cash-out sample is too small to prove cash-outs beat this hedge.

## 1. Preregistered primary test and design

Preregistered in `research/freebuff_runs/fbq999_work/preregistration.json` (file mtime 2026-12-31T07:07:34Z, before scoring; its timestamp field was corrected to that mtime):

- **Primary hypothesis (H1):** hedge only the highest-risk (lowest pregame market mid) leg of a 16-leg Dabble Hedge slip by buying **N=1** opposite-side Kalshi contract per $1 Dabble stake at the real ask plus exact taker fee `ceil(0.07 * p * (1 - p) * 100) / 100`; compare fee-adjusted OOS ROI and paired net P&L versus holding the unhedged Dabble slip.
- **Payout table:** Dabble US 16-leg Hedge standard table from `data/dabble_payouts.json`: 0 misses 10000x, 1:250x, 2:20x, 3:8x, 4:3x, 5:1x, 6:0.5x, 7+ misses 0x.
- **Slip construction:** per ET date and sport, draw a deterministic pool of up to 20 eligible paired-side picks (pregame market mid 0.20-0.80, asks executable 0.05-0.92, spread <=0.05, real YES/NO pairs, spread between ask and mid <=0.05); 20 slips per date-sport for F3, 16 unique contracts per slip, at least two games/teams, one stat per player for props, no void/scalar outcomes. Weakest leg = lowest pregame market mid.
- **Primary metric:** fee-adjusted realized OOS ROI (`sum P&L / sum outlay`) and paired change in net P&L per $1 original Dabble stake, with game-anchor- and ET-date-clustered 95% bootstrap CIs (600 resamples). Secondary: severe-half rate (`net <= -0.5`), total-loss rate (`Dabble payout == 0`), severity in total-loss states, and cost per unit severe-half reduction.
- **Secondary cells:** notional N in {0.5, 1, 2} on weakest 1 leg; weakest 2 legs at N=1; weakest leg ranked by frozen `model_p`; per-sport NBA/NCAAB/NHL; historical transfer folds F1 (fit 2023-24 -> test 2024-25) and F2 (fit through 2024-25 -> test 2025-26) using real-vig consensus/book paired sides as price proxy, 10 slips per date-sport.
- **Guardrails:** no `translated_main_fair`; UTC converted to `America/New_York` ET dates; real asks/fees only for F3; no maker-ROI claim; no Nov 28-29, 2026 fitting; all invented features in the global multiplicity ledger; no bets/API/SQLite/live changes.

## 2. Data coverage and integrity

- **F3 real-ask panel:** derived panel `research/freebuff_runs/fbq945_work/f3_dec2026_legs.parquet`: **37,485 ticker-side rows**, 19,101 tickers, **20 ET dates** 2026-12-03..2026-12-27, 94% `model_p` non-null, built from 656 `quote_time_log` files (3,846,254 pregame rows, `pregame_false=0`) plus 38,257 `results.jsonl` lines. Coverage gate (15+ dates and 23k+ legs) = **PASS**.
- **F3 filtered pool:** 36,768 candidate side rows -> **7,049 chosen-side contracts** across 20 dates (NBA 3,924; NCAAB 2,383; NHL 742). Slip panel: **880 slips across 19 ET dates and 98 anchor games** (NBA 280 slips/14 dates; NCAAB 340/17; NHL 260/13). Mean model-implied unhedged payout = **0.6823x** per $1; realized hit counts ranged 3-14 (no 15/16-hit slips), with 59.66% payout-zero slips.
- **Historical transfer panel:** `fs_parlay_legs.parquet` filtered to real-vig consensus/book rows (non-`translated_main_fair`): 318,550 candidate side rows -> 151,351 chosen-side contracts over 590 dates (NBA 73,235; NCAAB 30,781; NFL 37,678; NHL 9,657). F1 test 2024-25: 3,440 slips / 181 dates / 555 games; F2 test 2025-26: 3,490 slips / 180 dates / 576 games. Historical NHL has only one game per date, so the two-team restriction is relaxed for historical NHL only (flagged here).
- **Cash-out ledger:** `data/real_kalshi_combos.jsonl` read only: 34 close rows, **23 with `closed_pt`**; 18 matched to settlement (10 yes, 3 no, 5 scalar, 5 unmatched). Binary matched sample for H3 = **13 tickets across 3 ET dates** (2026-12-27, 12-29, 12-30; 10 on 12-30). Do not treat this as powered.
- **Live state:** `live_states_preholdout.jsonl` has 110,341 rows over 18 dates (2026-12-09..12-27) with scores/period/clock only, no prices. `quote_time_log` contains pregame rows only -> no sequential live hedge pricing.
- **Missing not used:** `research/freebuff_runs/fbq404_work/shadow_sim.parquet` is absent (directory empty); no maker-ROI claim is made so this does not block the study.

## 3. H1 — Primary F3 result (real Kalshi asks, standard Dabble 16-leg Hedge table)

| Cell | n slips / dates | Mean cost per $1 stake | Realized agg ROI (fee-adj.) | ROI 95% CI ET-date | ROI 95% CI game | Mean P&L per $1 stake | Delta P&L vs unhedged |
|---|---:|---:|---:|---|---|---:|---:|
| Unhedged Dabble | 880 / 19 | $0.000 | -24.77% | [-55.64%, +11.20%] | [-52.67%, +7.76%] | -$0.2477 | — |
| **H1: hedge weakest 1, N=1** | **880 / 19** | **$0.810** | **-15.68%** | **[-35.37%, +6.38%]** | **[-31.87%, +3.49%]** | **-$0.2839** | **-$0.0361** (date CI [-0.1228, +0.0458]; game CI [-0.1351, +0.0604]) |
| Hedge weakest 1, N=0.5 | 880 / 19 | $0.405 | -18.92% | [-43.03%, +8.03%] | [-39.56%, +5.51%] | -$0.2658 | -$0.0181 |
| Hedge weakest 1, N=2 | 880 / 19 | $1.620 | -12.21% | [-28.65%, +4.99%] | [-24.55%, +1.46%] | -$0.3200 | -$0.0723 |
| Hedge weakest 2, N=1 each | 880 / 19 | $1.598 | -13.99% | [-27.41%, +1.94%] | [-24.92%, -0.80%] | -$0.3635 | -$0.1157 |
| Hedge weakest by frozen `model_p` | 880 / 19 | $0.774 | -11.98% | [-32.23%, +9.55%] | [-27.29%, +6.37%] | -$0.2126 | +$0.0351 (not significant, p=0.477; model is worse calibrated than market) |

- **Primary H1 fails every absolute-ROI condition:** hedged aggregate ROI is **-15.68%** (both cluster CI lower bounds deeply negative), primary ROI bootstrap p(one-sided `P<=0`) = **0.937**, BH q = **1.0**, Holm = **1.0**. Unhedged ROI is also negative (-24.77%). The paired net-P&L difference is **-$0.0361** per slip, with CI spanning zero; only the post-hoc model-ranked cell has a positive sample delta (+$0.0351) and it is insignificant, uncalibrated, and still has -12% absolute ROI.
- **ROI denominator caveat:** each hedge adds ~$0.81 to outlay on a $1 Dabble stake. A fixed negative dollar P&L divided by a larger outlay looks like a smaller loss percentage, but the dollar result worsens: expected net per $1 original stake goes from **-$0.3177 unhedged to -$0.3466 hedged**. N=2 lowers the reported ROI more via outlay dilution while worsening mean P&L to -$0.3200.
- **Severe-half vs total loss:** severe-half rate improves **76.93% -> 67.39%** (reduction 9.55pp; date CI [4.24, 14.87]pp; game CI [3.66, 15.13]pp; 0/600 bootstrap draws <=0); cost is **$8.49 per 1.00 unit of reduction, or $0.81 per slip for the observed 9.5pp shift**. But payout-zero total-loss rate is **identical at 59.66%**, and mean net P&L within total-loss states is **-$1.022 vs -$1.000 unhedged**. The entire severe-half improvement comes from 6-miss 0.5x-payout slips whose hedged net clears the `-0.50` cutoff; 7+ miss slips still pay zero on Dabble and are not rescued.
- **Per-sport F3 (weakest-1 N=1):**

| Sport | slips / dates | Unhedged ROI | Hedged ROI | Mean cost | Realized delta P&L | Model expected payout |
|---|---:|---:|---:|---:|---:|---:|
| NBA | 280 / 14 | -35.36% | -21.70% | $0.815 | -$0.0403 | 0.9481 |
| NCAAB | 340 / 17 | -30.29% | -20.10% | $0.804 | -$0.0596 | 0.5874 |
| NHL | 260 / 13 | -6.15% | -3.45% | $0.812 | -$0.0009 | 0.5202 |

No sport cell is positive; even NBA's high model-implied unhedged payout (0.948x) realized -35.4% on its 280-slip sample. Sample sizes per sport are modest (13-17 dates), so per-sport cells are secondary.

## 4. H1 — Historical transfer folds (real-vig proxy, not real Kalshi asks)

| Fold | n slips / dates / games | Unhedged ROI | Hedged weakest-1 N=1 ROI | Realized delta P&L | Severe-half unhedged -> hedged | Payout-zero rate | Model expected payout |
|---|---:|---:|---:|---:|---:|---:|---:|
| F1 test 2024-25 (all sports) | 3,440 / 181 / 555 | -70.28% | -47.20% | -$0.0953 (date CI [-0.1394, -0.0528]) | 91.45% -> 88.40% | 78.98% (unchanged) | 0.5287 |
| F2 test 2025-26 (all sports) | 3,490 / 180 / 576 | -63.45% | -39.27% | -$0.0282 (date CI [-0.0736, +0.0131]) | 87.68% -> 83.78% | 73.78% (unchanged) | 0.5211 |

Both folds are negative absolute ROI and both show the hedge **worsening** mean P&L; F1's negative delta is nominally significant (p=0.0 in 600-resample bootstrap, BH/Holm significant), F2's CI spans zero. F2 by sport hedged ROI is also negative everywhere (NBA -38.9%, NCAAB -49.5%, NFL -14.8%, NHL -32.1%). The historical price proxy is real-vig consensus/book, not executable Kalshi asks, so magnitudes are not directly comparable to F3, but the direction is consistent across 6,930 historical slips and 361 test dates: no fold produces a positive hedged ROI.

## 5. H2 — Sequential hedges after early legs settle: INCONCLUSIVE

No timestamped live quote panel exists locally. `quote_time_log` is pregame-only (`pregame_false=0` across 3,846,254 rows), and `live_states_preholdout.jsonl` has scores/period/clock only. Pricing sequential post-settlement hedges with pregame quotes would inject stale-quote leakage, so H2 is marked **INCONCLUSIVE**, not tested with invalid prices.

## 6. H3 — Cash-out proceeds versus holding to settlement (descriptive only)

Among 23 close rows with `closed_pt`, 13 binary-settled tickets matched are usable for exit-minus-hold (3 cash-outs better, 10 worse):

- Mean exit-minus-hold = **-$76.81** per ticket; median = **-$0.67**; sum = **-$998.49** over $46.85 total stake. Exit proceeds sum $871.92 vs hypothetical hold proceeds $1,870.41.
- The mean is dominated by two 2026-12-27 win tickets sold far below their eventual $1 settlement (exit-minus-hold -$798.10 and -$205.84). Median and ticket-level CI show the fragility: ticket-cluster 95% CI [-$215.17, +$1.98], p_two=0.153; ET-date-cluster 95% CI [-$501.97, +$5.94], p_two=0.483.
- Split by settlement: 3/3 “no” settlements favored cashing out (+$5.94, +$6.29, +$14.06); 7/10 “yes” settlements favored holding (including large misses); 5 scalar and 5 unmatched rows excluded from the binary test. With only 3 binary ET dates (and 10/13 tickets on 2026-12-30), this is **INCONCLUSIVE for generalization** and cannot establish that cash-outs dominate the hedge.

## 7. Feature discovery (strict walk-forward, all 28 cells in BH/Holm)

Seven invented candidates from verified local PBP/prior tables (NBA `fs_nba_base.parquet`, `landmarks.parquet`, `priors.parquet`), tested train 2023-24 -> test 2024-25 and train 2023-24..2024-25 -> test 2025-26; metric is delta Brier/log-loss of logistic `market logit + candidate` vs `market logit` base. Negative delta = better.

| Candidate | Coverage | Median dBrier | Median dLogLoss | Folds improving (Brier) | Min p (date) | Promoted |
|---|---:|---:|---:|---:|---:|---|
| `pbp_stint_vol_prior20` | 0.823 | +1.89e-5 | +3.94e-5 | 0/2 | 0.633 | No |
| `pbp_early_foul_rate_prior20` | 0.823 | +1.46e-5 | +2.99e-5 | 0/2 | 0.0167 | No |
| `pbp_close_game_share_prior20` | 0.823 | +3.86e-6 | +7.33e-6 | 1/2 | 0.707 | No |
| `pbp_blowout_share_prior20` | 0.823 | -1.62e-6 | -3.78e-6 | 1/2 | 0.167 | No |
| `pbp_box_min_prior20` | 0.823 | +3.93e-5 | +7.91e-5 | 1/2 | 0.170 | No |
| `pbp_q4_min_prior20` | 0.823 | -2.85e-5 | -5.78e-5 | 1/2 | 0.183 | No |
| `pbp_pts_vol_prior20` | 0.983 | +1.90e-7 | +4.69e-6 | 1/2 | 0.0167 | No |

No candidate replicated an improvement in both folds with corrected significance. The only fold-level improvement with p=0.0167 (`pbp_pts_vol_prior20`, F1) reversed to worse in F2; `pbp_early_foul_rate_prior20` was significantly **worse** in F2. 0/28 cells survive BH/Holm and 0/7 candidates are promoted.

## 8. Frozen model calibration (F3 vs Kalshi mid)

On 35,109 F3 rows with non-null model_p (93.76% coverage, 20 ET dates):

- Brier: model **0.14086** vs Kalshi mid **0.13469**, delta **+0.00617** (ET-date 95% CI [0.00446, 0.00807], game [0.00407, 0.00798], both worse).
- Log-loss: model **0.45115** vs mid **0.43092**, delta **+0.02023** (date [0.01401, 0.02670], game [0.01341, 0.02618], both worse).
- `B1_market_close`: **INCONCLUSIVE / unavailable** — no Dec-2026 consensus closing baseline locally. Because the frozen model is worse than Kalshi mid and no B1 close exists, the calibration gate fails/incomplete in both cases.

## 9. Multiplicity and pass/fail gate

- **Global ledger:** **187 tests** across H1 F3 real asks (45), historical transfer (110), H3 (2), features (28), and F3 calibration (2). BH q<=0.05: **11**; Holm<=0.05: **11**; none is a primary/hedged F3 ROI or positive-EV test. The nominal survivors are 8 historical paired delta-net tests (hedging worsens net), 2 calibration-worse tests, and 1 F3 **severe-half reduction** test. Primary ROI test has p_one=0.937, BH q=1.0, Holm=1.0.

| Gate condition | Result |
|---|---|
| Fee-adjusted OOS ROI at real prices > 0 | **FAIL** — primary -15.68% (unhedged -24.77%) |
| Both ET-date and game 95% CI lower bounds > 0 | **FAIL** — -35.37% date, -31.87% game |
| BH q <= 0.05 and Holm <= 0.05 for primary | **FAIL** — both 1.0 |
| n >= 50 slips over >= 15 ET dates | **PASS** — 880 slips / 19 ET dates |
| Consistent direction across full-season folds | **FAIL** — F1 and F2 hedged ROI both negative |
| Beats Kalshi mid on Brier and log-loss | **FAIL** — both deltas positive (worse) |
| Both `B1_market_close` and Kalshi-mid comparison | **FAIL/INCONCLUSIVE** — B1 close unavailable |
| Deployable-fix gate (severe reduction + cost <= $0.05/stake + fold consistency) | **FAIL** — cost ~$0.81/stake; total-loss rate unchanged; folds negative |

**Decision: NO EDGE.** The hedged strategy is unambiguously negative-EV at real F3 prices, negative in both historical transfer folds, and fails every positive-ROI gate. The only positive statistical result (severe-half indicator) reflects a threshold classification shift on 6-miss partial payouts, not protection against total loss, and costs ~80 cents per $1 Dabble stake. No DEPLOYABLE FIX is justified.

## 10. Limitations

- **Standard table only:** Dabble’s real same-game correlated multiplier / adjusted payout can only reduce the standard 16-leg Hedge payouts modeled here; actual adjusted returns remain unavailable, making these ROI estimates an optimistic upper bound.
- **Simulated slips, not actual Dabble tickets:** 880 F3 slips and 6,930 historical slips are constructed deterministically from real quoted legs/results; real Dabble ticket fills and actual returns are unavailable. Real logged 16-leg tickets in parent studies showed multipliers far below the standard all-hit table.
- **F3 is short-sample and non-stationary:** 19 ET dates and 98 anchor games for primary; per-sport cells 13-17 dates; extreme 16-leg payouts make realized ROI noisy (no 15/16-hit slips occurred in F3 sample).
- **Historical transfer uses proxy prices:** consensus/book real-vig pairs, not executable Kalshi asks; 2023-24 is absent from historical legs, so F1/F2 test only 2024-25 and 2025-26. Historical NHL uses a relaxed one-game/two-team rule.
- **H2 unpriceable:** no live timestamped Kalshi quotes; any sequential hedge result from pregame quotes would be stale. **H3 underpowered:** 13 binary tickets over 3 ET dates; dominated by two large winners; excludes scalar/unmatched outcomes.
- **No B1 close baseline** for Dec-2026; no maker-ROI claim; no API/bets/DB writes; no SQLite accessed; no tracked outputs overwritten and no git commit/push.

## 11. Next branches

1. **Live sequential hedge panel (H2):** start logging timestamped Kalshi bid/ask for every open leg as games progress; replay post-settlement sequential hedging on >=15 dates without stale pregame quotes.
2. **Matched real cash-out evidence (H3):** collect complete real close rows with settlement, close fee treatment, side, and stake across >=15 ET dates, including scalar outcomes, before claiming cash-outs or rehedges dominate.
3. **Real Dabble correlated multipliers and fills:** obtain in-app adjusted 16-leg Hedge multipliers and actual settlement returns; re-run the same 880-slip gate on realized Dabble payouts.
4. **If risk reduction is the goal, price it explicitly:** a weakest-leg hedge is an insurance purchase costing ~$0.81 per $1 stake with no EV edge; do not deploy as a return strategy unless an explicit risk budget justifies the premium, and re-check whether a cheaper structural stop (smaller Dabble stake, fewer legs, or no-play) dominates it.

## 12. Artifacts

- Report: `research/freebuff_runs/fbq999_strat_dabble16_kalshi_hedge_cashout.md`
- Metrics JSON: `research/freebuff_runs/fbq999_strat_dabble16_kalshi_hedge_cashout.json` (includes preregistration, coverage, all cells, H2/H3, feature discovery, 187-test ledger, gate, verdict)
- Script: `research/freebuff_runs/fbq999_strat_dabble16_kalshi_hedge_cashout.py` (compiled; Agent37 rerun 74.4 s job, no API/SQLite/live access)
- OOS predictions CSV: `research/freebuff_runs/fbq999_strat_dabble16_kalshi_hedge_cashout_preds.csv` (37,485 F3 rows; p_model, p_market, ask, outcome, ET date, game, ticker, side, sport)
- Work/prereg/inputs: `research/freebuff_runs/fbq999_work/` (preregistration, 7.4 MB input bundle, Agent37 logs/results under `agent37_out/`)

**Five-line summary**
1. Verdict **NO EDGE** (confidence high against a standard-table ROI edge; moderate overall due to missing correlated multipliers/live quotes).
2. Primary F3: 880 slips/19 ET dates, real Kalshi asks; hedged ROI **-15.68%**, paired net **-$0.036/slip** vs unhedged, mean hedge cost **$0.810**; both cluster CIs span negative; primary p=0.937, BH/Holm=1.0.
3. Severe-half rate fell 76.93% -> 67.39% (9.55pp; cost $8.49 per 1.00 unit), but **payout-zero rate stayed 59.66%** and total-loss-state mean P&L worsened to -$1.022; the shift is only 6-miss 0.5x payouts.
4. Historical F1/F2: 6,930 slips/361 dates; hedged ROI -47.2%/-39.3% and delta P&L -$0.095/-$0.028, both negative; H2 INCONCLUSIVE (no live quotes), H3 INCONCLUSIVE (13 binary tickets/3 ET dates, mean exit-minus-hold -$76.81, median -$0.67).
5. Model calibration failed vs Kalshi mid (dBrier +0.00617, dLogLoss +0.02023); 7/7 invented PBP features not promoted; 187 tests with 11 BH/Holm survivors, none positive F3 ROI; artifacts written without overwriting tracked files or committing.
