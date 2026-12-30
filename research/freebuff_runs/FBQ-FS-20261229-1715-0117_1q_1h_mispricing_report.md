# FBQ-FS-20261229-1715-0117 — 1q 1h mispricing (ALL sports): new walk-forward context variants and extended near-miss / inverse check

**Verdict: NO DEPLOYABLE EDGE (WATCH only).** `EDGE=False`, `DEPLOYABLE_FIX=False`.
Research only. No orders, bets, trading APIs, live-model edits, DB writes, or git commit/push.

## 1. Hypothesis, audit rows and new predeclared variants
- Family `1q_1h_mispricing` (ledger name `1q_1h_period_markets`); best prior variant
  `NBA 1H TEAMTOTAL YES 85-90c (MA-01)`. Prior family runs (1733-0021, 2322-0045 v1/v2,
  0502-0054, 1534-0093) tested price bands 70-97c, pooled cells, adjacent strikes, opening
  full-game line context, half-quarter 1H~1Q coherence, fine spread/lag bins, tail bands,
  schedule rest, tip slot/weekend, variance-scaling residual, team-sum basis, open share,
  and boundary near-miss bands 82-85 / 90-92.
- **6 untested audit rows** in the family: FBQ-296 (NFL pre-kickoff), FBQ-336 (multi-stream
  escape), FBQ-381 (live Q3/Q4 blowout), FBQ-516 (early-period non-sqrt(t) variance scaling),
  FBQ-537 and SCOUT-399 (live 1H->2H). These need live in-game capture or NFL props and are out
  of scope for the frozen pregame period panel. This run extends the pregame period-market
  branch with new context variants instead.
- **New predeclared real-ask variants (41 formal cells in `Q1`–`Q6`):**
  - **Q1 half_split_skew (8):** NBA same-game `log(med_1H_TOTAL / med_2H_TOTAL)` implied
    first-half vs second-half total skew; train-median split on NBA 1H TOTAL and NBA 1H
    TEAMTOTAL 85-90c legs, both sides.
  - **Q2 tt_ratio_skew (4):** NBA same-game `log(home 1H TEAMTOTAL median / away 1H TEAMTOTAL
    median)` implied team strength split; train-median split on NBA 1H TEAMTOTAL 85-90c legs,
    both sides.
  - **Q3 period_sum_open_ctx (8):** NBA market-implied `(med_1H_TOTAL + med_2H_TOTAL -
    opening consensus full-game total)` period-sum vs opener residual; train-median split on
    NBA 1H TOTAL and NBA 1H TEAMTOTAL 85-90c legs, both sides.
  - **Q4 ladder_width_ctx (5 passed min-n of 12 possible):** game-level median quoted bid-ask
    spread of the same-game period TOTAL ladder (market width, distinct from own-leg spread
    bins); train-median split on NBA 1H TOTAL, NBA 1Q TOTAL and NHL 1P TOTAL 85-90c legs,
    both sides.
  - **Q5 home_away_ctx (4):** NBA 1H TEAMTOTAL 85-90c legs split by deterministic home vs away
    event role (distinct from prior opening-line favourite role).
  - **Q6 boundary_nearmiss_ext (12):** NEW narrow near-miss bands `80-82c` and `92-95c` just
    outside the 85-90c target window, both sides, exact same-ticker inverse.
- Data limitation persists: Kalshi has no `KXNBA1QTEAMTOTAL` family in the frozen panel; 1Q is
  tested via NBA 1Q TOTAL (game total) as the early-period proxy.

## 2. Data, leakage and guardrails
- Source: real Kalshi pre-tip top-of-book quotes (`periods/snapshots.json` + `mk_*.json`,
  read-only): **79,340 raw ticker rows, 49 ET dates (2026-11-06..2026-12-26)**; 61,484 rows
  after bid-ask <=5c filter; 58,370 early-period two-side legs.
- ET event date derived from `tip_ts` UTC -> `America/New_York` for context joins (no raw UTC
  date slicing). Full-game context uses **opening consensus lines only**
  (`consensus_games.parquet`): join coverage 663/663 games (100%); home/away map 663/663.
- Context feature coverage: half-split 200 games (38,067 rows), team-total ratio 203 games
  (38,508 rows), period-sum vs opener 200 games (38,067 rows), game ladder width 990
  game-period ladders (29,185 rows).
- Max date 2026-12-26; Nov 28-29 excluded (rows present=0); `quote_ts < tip_ts` true for 100%
  of rows; `0 < bid <= ask < 1` true for 100% of rows; spread <=5c.
- Real asks/bids only; no `translated_main_fair`/zero-vig synthetic asks; exact Kalshi taker
  fee `ceil(0.07*p*(1-p)*100)/100`; no maker-priced ROI/EDGE claim (no maker simulator needed
  because no maker claim is made).
- 3 expanding ET-date OOS folds: F1 train<=11-30 / test 12-01..12-10; F2 train<=12-10 /
  test 12-11..12-18; F3 train<=12-18 / test 12-19..12-26.
- All context thresholds fitted on train dates <=2026-11-30 only: half-split medians
  (NBA 1H TOTAL 0.0413, 1H TEAMTOTAL 0.0440), tt-ratio median (NBA 1H TEAMTOTAL -0.00226),
  period-sum vs opener medians (NBA 1H TOTAL -0.5635, 1H TEAMTOTAL -0.2552), ladder-width
  medians (NBA 1H TOTAL 0.0300, NBA 1Q TOTAL 0.0200, NHL 1P TOTAL 0.0100). Home/away role is
  a deterministic pre-tip schedule label.

## 3. Out-of-sample results (real asks, exact fee)
| family | variant | n_oos | dates | mean ask | hit | hit−price pp | OOS ROI | date t | game t | BH q | exact-inverse ROI |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| boundary_nearmiss_ext | NBA\|1Q\|TOTAL\|80-82\|NO\|nearmiss_boundary | 45 | 20 | 0.805 | 0.9111 | +10.64 | +10.24% | +5.41 | 2.02 | 0.00066 | -55.97% |
| half_split_skew | NBA\|1H\|TEAMTOTAL\|85-90\|YES\|half_low | 111 | 17 | 0.873 | 0.9369 | +6.43 | +6.15% | +2.05 | 2.34 | 0.251 | -54.79% |
| period_sum_open_ctx | NBA\|1H\|TOTAL\|85-90\|YES\|psum_high | 89 | 21 | 0.871 | 0.9213 | +5.06 | +4.59% | +0.75 | 0.85 | 0.841 | -47.52% |
| home_away_ctx | NBA\|1H\|TEAMTOTAL\|85-90\|YES\|away | 135 | 24 | 0.871 | 0.9185 | +4.73 | +4.19% | +1.26 | 1.46 | 0.567 | -46.61% |
| tt_ratio_skew | NBA\|1H\|TEAMTOTAL\|85-90\|YES\|ttratio_high | 154 | 21 | 0.872 | 0.9156 | +4.35 | +3.79% | +0.45 | 2.15 | 0.841 | -43.43% |
| half_split_skew | NBA\|1H\|TOTAL\|85-90\|YES\|half_low | 81 | 19 | 0.870 | 0.9136 | +4.31 | +3.64% | +2.21 | 0.71 | 0.251 | -46.77% |
| half_split_skew | NBA\|1H\|TOTAL\|85-90\|NO\|half_high | 91 | 24 | 0.870 | 0.9121 | +4.23 | +3.62% | +0.64 | 1.16 | 0.841 | -39.99% |
| boundary_nearmiss_ext | NBA\|1H\|TOTAL\|80-82\|YES\|nearmiss_boundary | 61 | 21 | 0.806 | 0.8525 | +4.69 | +3.16% | -0.08 | 0.58 | 0.841 | -34.37% |
| period_sum_open_ctx | NBA\|1H\|TEAMTOTAL\|85-90\|YES\|psum_low | 145 | 22 | 0.873 | 0.9103 | +3.74 | +3.08% | +1.40 | 1.91 | 0.567 | -40.89% |
| boundary_nearmiss_ext | NBA\|1H\|TEAMTOTAL\|92-95\|YES\|nearmiss_boundary | 99 | 20 | 0.928 | 0.9596 | +3.14 | +2.25% | +1.99 | 1.32 | 0.251 | -56.80% |
| period_sum_open_ctx | NBA\|1H\|TOTAL\|85-90\|NO\|psum_high | 79 | 20 | 0.869 | 0.8987 | +2.99 | +2.25% | +0.87 | 0.30 | 0.809 | -32.31% |
| boundary_nearmiss_ext | NBA\|1H\|TEAMTOTAL\|80-82\|YES\|nearmiss_boundary | 68 | 20 | 0.805 | 0.8382 | +3.35 | +1.60% | +0.46 | 0.18 | 0.841 | -31.38% |

- **All 41 formal new variants:** mean OOS ROI **-0.89%**, 19/41 positive, mean hit−price
  +0.35pp, mean exact-inverse ROI -21.16%; **BH q<=0.05: 1 of 41**; **certified gate-pass
  rows: 0**. Family means: boundary_nearmiss_ext -0.70% (6/12 positive), half_split_skew
  -0.68% (3/8), period_sum_open_ctx -0.90% (3/8), home_away_ctx -0.20% (3/4), tt_ratio_skew
  -0.11% (3/4), ladder_width_ctx -2.88% (1/5). Q4 had only 5 cells that passed the min-n
  OOS filter (n>=30, dates>=6); the other width cells had too few legs.
- **Lone BH-significant cell is a fragile small-sample near-miss artifact, not certified:**
  `NBA|1Q|TOTAL|80-82|NO|nearmiss_boundary` has OOS n=45 (<50 gate), 20 dates, 45 games, mean
  ask 0.8047, hit 0.9111 (+10.64pp), ROI +10.24%, date-cluster t=5.41 (p=1.6e-05), BH
  q=0.00066, game-cluster t=2.02, train n=42 ROI +9.34% (t=2.91), folds F1 +20.74% /
  F2 -1.52% / F3 +11.02% (2/3 positive), full sample n=87 ROI +9.80% (t=5.52), exact inverse
  ROI -55.97% (inverse hit 8.89%). It fails the certification gate on n<50; note the prior
  wider 80-85 NO band was -0.59% (n=131, t=0.17), so the effect is threshold-fragile ->
  WATCH / forward-shadow only.
- **MA-01 benchmark reproduction** (`NBA|1H|TEAMTOTAL|85-90|YES`): OOS n=265, 24 dates,
  mean ask 0.8714, hit 0.9019 (+3.05pp), ROI **+2.35%**, date t=0.27, game t=1.34, folds
  F1 +1.36% / F2 +1.86% / F3 +3.65%, train n=40 ROI +5.59%, exact inverse ROI -35.60% —
  exact reproduction of prior runs (2322-0045 / 0502-0054 / 1534-0093). Not certified.
- Other 85-90 base cells: NBA 1H TOTAL YES -1.16% (t -0.14), NO -0.50% (t 0.05);
  NBA 1Q TOTAL YES +1.16% (t -0.69), NO -5.20% (t 0.12); NHL 1P TOTAL YES -7.30% (t -1.16);
  NHL 1P TOTAL NO failed the n>=30 OOS filter and was not logged.

## 4. Near-miss lines, exact inverse side and walk-forward selector
- **Extended boundary near-miss (Q6 new bands 80-82 / 92-95):** 12 cells; mean OOS ROI
  **-0.70%** (6/12 positive); mean exact-inverse OOS ROI **-26.43%**. Best: the lone
  BH-significant `NBA|1Q|TOTAL|80-82|NO` cell (+10.24%, t=5.41, n=45, inverse -55.97%);
  next `NBA|1H|TOTAL|80-82|YES` +3.16% (t=-0.08, q=0.841, inverse -34.37%) and
  `NBA|1H|TEAMTOTAL|92-95|YES` +2.25% (t=1.99, q=0.251, inverse -56.80%).
- **Prior boundary near-miss reproduction (82-85 / 90-92):** 13 cells; top were
  `NHL|1P|TOTAL|82-85|YES` +7.74% (t=0.77, inverse -49.42%) and
  `NBA|1H|TOTAL|82-85|NO` +3.88% (t=1.98, inverse -38.03%); the rest were mostly negative.
  All 25 near-miss cells (new + reproduced) have mean OOS ROI **-0.80%**, 12/25 positive,
  mean exact-inverse ROI **-24.16%**.
- **Exact same-ticker inverse** (YES at ask p <-> NO at 1-bid on the same contract) is
  strongly negative in nearly every cell because it pays the spread plus a second taker fee;
  any high-vs-inverse gap is a price-band/vig effect, not a two-way mispricing.
- **Strict walk-forward train-only top-8 selector on the extended boundary grid:**
  F1 n=116 ROI -0.02% (t=0.98, inverse -21.49%); F2 n=224 ROI -2.03% (t=-1.22, inverse
  -16.99%); F3 n=278 ROI -3.39% (t=-0.41, inverse -11.11%). Train-selected cells lost or
  were flat in every OOS fold, confirming the hindsight-selection trap in near-miss grids.

## 5. Calibration (OOS pooled early legs, exact ask/bid)
| side | band | n | mean price | hit | hit−price pp | ROI post-fee | Brier |
|---|---|---:|---:|---:|---:|---:|---:|
| YES | 70-75 | 429 | 0.719 | 0.7529 | +3.35 | +1.84% | 0.1876 |
| YES | 75-80 | 421 | 0.771 | 0.8029 | +3.17 | +1.44% | 0.1590 |
| YES | 80-85 | 541 | 0.823 | 0.8336 | +1.09 | -0.50% | 0.1386 |
| YES | 85-87 | 312 | 0.854 | 0.8590 | +0.47 | -0.62% | 0.1209 |
| YES | 87-90 | 401 | 0.880 | 0.8878 | +0.76 | -0.27% | 0.0995 |
| YES | 90-93 | 410 | 0.910 | 0.9220 | +1.20 | +0.22% | 0.0723 |
| YES | 93-95 | 257 | 0.935 | 0.9533 | +1.81 | +0.85% | 0.0450 |
| NO | 70-75 | 1104 | 0.720 | 0.6920 | -2.77 | -6.34% | 0.2130 |
| NO | 75-80 | 1063 | 0.769 | 0.7526 | -1.68 | -4.55% | 0.1863 |
| NO | 80-85 | 1109 | 0.821 | 0.8088 | -1.26 | -3.27% | 0.1551 |
| NO | 85-87 | 501 | 0.855 | 0.8523 | -0.30 | -1.49% | 0.1257 |
| NO | 87-90 | 857 | 0.881 | 0.8740 | -0.67 | -1.86% | 0.1100 |
| NO | 90-93 | 1389 | 0.915 | 0.9078 | -0.76 | -1.88% | 0.0836 |
| NO | 93-95 | 368 | 0.940 | 0.9321 | -0.79 | -1.87% | 0.0634 |

- Early 85-95 YES legs are close to calibrated in hit rate but post-fee ROI is negative in
  the core 80-87c bands (-0.50% to -0.62%); NO-side ROI is negative across all bands
  (-1.49% to -6.34%). Fee/spread consumes any small raw edge.
- **Logistic calibration diagnostic** (pooled NBA 1H TOTAL+TEAMTOTAL 85-90c legs with both
  context features, train n=205, OOS n=852): price-only OOS Brier 0.11059; price+context
  Brier 0.11077 (**+0.00018 worse**); `half_split` coefficient z=-0.14 (p=0.89);
  `period_sum_open` coefficient z=0.63 (p=0.53). Context features add no reliable OOS
  predictive power.

## 6. Multiple testing, leakage checks, disposition
- **Multiple-testing ledger:** 65 rows in
  `FBQ-FS-20261229-1715-0117_1q_1h_mispricing_multiple_testing_ledger.csv`
  (41 formal new Q1-Q6 + 7 base 85-90 reproduction + 13 prior near-miss 82-85/90-92
  reproduction + 1 MA-01 reproduction + 3 walk-forward selector folds). BH applied over all
  41 formal new OOS date-cluster p-values; 1 q<=0.05; 0 certified gate-pass rows.
- **Leakage checks:** max ET date 2026-12-26; Nov 28-29 rows 0; `quote_ts < tip_ts` all
  True; `bid <= ask` all True; event ET date via tip_ts UTC -> America/New_York; context join
  663/663 games using opening lines only (no closing lines); thresholds train-only
  <=2026-11-30; real ask/bid only; `synthetic_ask_used=False`; no maker ROI claim; no
  protected DB opened; no post-quote context; period ladders from same pre-tip quote panel.
- **Compute:** full run on Agent37 Tier 2 batch `2172f28821054c2497a0a3ac849f9104`
  (4 vCPU / 8 GB, job 49.5 s, runtime 66.5 s, ~$0.00244); local Python only lightweight
  reporting/formatting.
- **Disk hygiene:** no raw prediction CSV/parquet dumps were created (only compact result
  JSON, ledger CSV, summary/report md, script); shared input parquets untouched; prior family
  reports and ledgers were not modified.
- **No-overwrite guard:** all three target outputs checked with `git ls-files --error-unmatch`
  and filesystem existence before write (all absent/untracked). New files use versioned names.
- **Disposition:** No variant promoted. Read-only research artifact. Keep MA-01
  (`NBA 1H TEAMTOTAL YES 85-90c`) and the fragile BH-significant near-miss cell
  `NBA 1Q TOTAL 80-82 NO` as WATCH forward-shadow only on ET dates after 2026-12-26 with a
  pre-registered BH across the full grid; never quote full-sample ROI without OOS folds and
  the exact-inverse side.

## 7. Files
- `research/freebuff_runs/FBQ-FS-20261229-1715-0117_1q_1h_mispricing_report.md` (this report)
- `research/freebuff_runs/FBQ-FS-20261229-1715-0117_1q_1h_mispricing_results.json` (consolidated results)
- `research/freebuff_runs/FBQ-FS-20261229-1715-0117_1q_1h_mispricing_multiple_testing_ledger.csv` (all variants)
- `research/freebuff_runs/fbq_fs_20261229_1715_0117_work/` (study script, Agent37 outputs, run log)
