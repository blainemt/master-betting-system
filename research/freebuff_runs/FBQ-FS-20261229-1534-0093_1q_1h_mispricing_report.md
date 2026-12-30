# FBQ-FS-20261229-1534-0093 — 1q 1h mispricing (ALL sports): new walk-forward variants, boundary near-miss bands and inverse side

**Verdict: NO DEPLOYABLE EDGE (WATCH only).** `EDGE=False`, `DEPLOYABLE_FIX=False`.
Research only. No orders, bets, trading APIs, live-model edits, DB writes, or git commit/push.

## 1. Hypothesis, audit rows and new predeclared variants
- Family `1q_1h_mispricing` (ledger name `1q_1h_period_markets`); best prior variant
  `NBA 1H TEAMTOTAL YES 85-90c (MA-01)`. Prior runs (1733-0021, 2322-0045 v1/v2, 0502-0054)
  tested price bands 70-97c, spread/lag conditionals, adjacent strikes, full-game open-line
  parity, half-quarter median coherence and low/tail bands.
- **6 untested audit rows** in the family: FBQ-296 (NFL pre-kickoff), FBQ-336 (multi-stream
  escape), FBQ-381 (live Q3/Q4 blowout), FBQ-516 (early-period non-sqrt(t) variance scaling),
  FBQ-537 and SCOUT-399 (live 1H->2H). Most need live in-game capture or NFL props and are out
  of scope for the frozen pregame period panel; the FBQ-516 variance-scaling flavor is tested
  here as P3.
- **New predeclared real-ask variants (88 formal cells in `P1`–`P6`):**
  - **P1 rest_ctx (26):** early 85-90c legs split by pre-tip schedule rest:
    `b2b` (rest<=1d) vs `rest2p` (>=2d); `short` (<=2d) vs `rested` (>=3d). Team-specific rest
    for TEAMTOTAL/SPREAD/WINNER; game-min rest for TOTAL.
  - **P2 tip_slot_ctx (23):** ET tip slot `early` (<=18:30) vs `late`; ET `weekend` vs `weekday`.
  - **P3 variance_dist_ctx (12):** NBA same-game ladder-implied `sigma_1H/sigma_1Q` log residual
    from sqrt(t) scaling (`log(sigma_1H/sigma_1Q) - 0.5*ln(2)`); train-median split on NBA 1H
    TOTAL, NBA 1Q TOTAL, NBA 1H TEAMTOTAL 85-90c legs, both sides.
  - **P4 tt_sum_basis_ctx (8):** NBA same-game sum of home+away 1H TEAMTOTAL implied medians
    minus 1H TOTAL implied median (internal cross-market consistency, not full-game parity);
    train-median split on NBA 1H TEAMTOTAL and 1H TOTAL 85-90c legs, both sides.
  - **P5 open_share_ctx (6):** implied period median / full-game **opening** total share,
    train-median split, on NBA 1H TOTAL and NHL 1P TOTAL 85-90c legs (new cells; prior 0502
    tested only NBA 1H TEAMTOTAL and 1Q TOTAL parity), both sides.
  - **P6 boundary_nearmiss (13):** narrow boundary near-miss bands `82-85c` and `90-92c` just
    outside the 85-90c target window, both sides, exact same-ticker inverse.
- Data limitation persists: Kalshi has no `KXNBA1QTEAMTOTAL` family in the frozen panel; 1Q is
  tested via NBA 1Q TOTAL (game total) as the early-period proxy.

## 2. Data, leakage and guardrails
- Source: real Kalshi pre-tip top-of-book quotes (`periods/snapshots.json` + `mk_*.json`,
  read-only): **79,340 raw ticker rows, 49 ET dates (2026-11-06..2026-12-26)**; 61,484 rows
  after bid-ask <=5c filter; 58,370 early-period two-side legs.
- ET event date derived from `tip_ts` UTC -> `America/New_York` for context joins (no raw UTC
  date slicing). Full-game context uses **opening consensus lines only** (`consensus_games.parquet`);
  join coverage 663/663 games (100%). Schedule rest coverage 100%.
- Max date 2026-12-26; Nov 28-29 excluded (rows present=0); `quote_ts < tip_ts` true for 100% of
  rows; `0 < bid <= ask < 1` true for 100% of rows; spread <=5c.
- Real asks/bids only; no `translated_main_fair`/zero-vig synthetic asks; exact Kalshi taker fee
  `ceil(0.07*p*(1-p)*100)/100`; no maker-fill or maker-priced ROI/EDGE claim (no maker simulator
  needed because no maker claim is made).
- 3 expanding ET-date OOS folds: F1 train<=11-30 / test 12-01..12-10; F2 train<=12-10 /
  test 12-11..12-18; F3 train<=12-18 / test 12-19..12-26.
- All thresholds fitted on train dates <=2026-11-30 only: var_dist medians (NBA 1H TOTAL
  0.00126, 1Q TOTAL 0.00426, 1H TEAMTOTAL 0.00465); ttsum basis medians (NBA 1H TEAMTOTAL
  -0.109, 1H TOTAL -0.144); open-share medians (NBA 1H TOTAL 0.5103, NHL 1P TOTAL 0.2730).
  Rest/tip/weekend labels are deterministic pre-tip schedule/time labels.

## 3. Out-of-sample results (real asks, exact fee)
| family | variant | n_oos | dates | mean ask | hit | hit−price pp | OOS ROI | date t | BH q | exact-inverse ROI |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rest_ctx | NBA\|1H\|TOTAL\|85-90\|YES\|rest_b2b | 41 | 11 | 0.871 | 0.9512 | +8.02 | +7.91% | +5.46 | 0.0122 | -64.45% |
| tip_slot_ctx | NBA\|1H\|TEAMTOTAL\|85-90\|NO\|tip_slot_early | 39 | 7 | 0.870 | 0.9487 | +7.90 | +7.77% | +2.92 | 0.302 | -63.95% |
| boundary_nearmiss | NHL\|1P\|TOTAL\|82-85\|YES\|nearmiss_boundary | 56 | 20 | 0.834 | 0.9107 | +7.70 | +7.74% | +0.77 | 0.903 | -49.42% |
| rest_ctx | NHL\|1P\|TOTAL\|85-90\|YES\|rest_b2b | 30 | 15 | 0.861 | 0.9333 | +7.27 | +7.09% | +1.93 | 0.539 | -56.89% |
| rest_ctx | NBA\|1Q\|TOTAL\|85-90\|YES\|rest_b2b | 31 | 8 | 0.873 | 0.9355 | +6.26 | +5.78% | +1.10 | 0.869 | -60.37% |
| tt_sum_basis_ctx | NBA\|1H\|TEAMTOTAL\|85-90\|YES\|basis_high | 89 | 19 | 0.873 | 0.9326 | +6.00 | +5.64% | +0.86 | 0.903 | -52.64% |
| variance_dist_ctx | NBA\|1Q\|TOTAL\|85-90\|YES\|var_low | 37 | 17 | 0.871 | 0.9189 | +4.81 | +4.26% | +2.71 | 0.302 | -45.94% |
| boundary_nearmiss | NBA\|1H\|TOTAL\|82-85\|NO\|nearmiss_boundary | 90 | 24 | 0.832 | 0.8778 | +4.59 | +3.88% | +1.98 | 0.527 | -38.03% |
| tip_slot_ctx | NBA\|1H\|TEAMTOTAL\|85-90\|YES\|weekend_weekday | 187 | 18 | 0.871 | 0.9144 | +4.36 | +3.83% | +0.76 | 0.903 | -43.72% |
| tip_slot_ctx | NBA\|1H\|TEAMTOTAL\|85-90\|YES\|tip_slot_late | 221 | 24 | 0.871 | 0.9140 | +4.28 | +3.75% | +1.03 | 0.869 | -42.17% |
| tip_slot_ctx | NBA\|1Q\|TOTAL\|85-90\|YES\|tip_slot_late | 116 | 23 | 0.870 | 0.9138 | +4.34 | +3.71% | +0.40 | 0.903 | -45.41% |
| rest_ctx | NBA\|1H\|TOTAL\|85-90\|NO\|rest_rested | 55 | 9 | 0.867 | 0.9091 | +4.20 | +3.60% | +0.04 | 0.903 | -40.62% |

- **All 88 formal variants:** mean OOS ROI **-1.36%**, 32/88 positive; **BH q<=0.05: 1 of 88**;
  **certified gate-pass rows: 0**. Family means: rest_ctx -1.18% (10/26 positive), tip_slot_ctx
  -1.85% (8/23), variance_dist_ctx -1.00% (4/12), tt_sum_basis_ctx -0.55% (3/8), open_share_ctx
  -3.01% (1/6), boundary_nearmiss -0.88% (6/13).
- **Lone BH-significant cell is a fragile small-sample artifact, not certified:**
  `NBA|1H|TOTAL|85-90|YES|rest_b2b` has OOS n=41 / 11 dates / 34 games, mean ask 0.8710,
  hit 0.9512 (+8.02pp), ROI +7.91%, date-cluster t=5.46 (p=0.00014), but game-cluster t=1.46,
  train n=55 ROI **-2.99%**, full-sample n=96 ROI +1.66% (t=0.04), exact inverse ROI -64.45%
  (inverse hit 4.88%), BH q=0.0122. It fails the certification gate (n<50, negative train ROI)
  and is driven by a small number of dates/games -> WATCH/forward-shadow only.
- **MA-01 benchmark reproduction** (`NBA|1H|TEAMTOTAL|85-90|YES`): OOS n=265, 24 dates,
  mean ask 0.8714, hit 0.9019 (+3.05pp), ROI **+2.35%**, date t=0.27, game t=1.34, folds
  F1 +1.36% / F2 +1.86% / F3 +3.65%, train n=40 ROI +5.59%, exact inverse ROI -35.60% —
  exact reproduction of prior runs (2322-0045 / 0502-0054). Not certified.
- Other 85-90 base cells: NBA 1H TOTAL YES -1.16% (t -0.14), NO -0.50% (t 0.05);
  NBA 1Q TOTAL YES +1.16% (t -0.69), NO -5.20% (t 0.12); NHL 1P TOTAL YES -7.30% (t -1.16);
  NHL 1P TOTAL NO failed the n>=30 OOS filter and was not logged.

## 4. Calibration (OOS pooled early legs, exact ask/bid)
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

- Early 85-95 YES legs are close to calibrated in hit rate but post-fee ROI is negative in the
  core 80-87c bands (-0.50% to -0.62%); NO-side ROI is negative across all bands (-1.49% to
  -6.34%). Fee/spread consumes any small raw edge.
- **Logistic calibration diagnostic** (early 85-90c legs pooled, price + context, train n=1,605,
  OOS n=2,071): price-only OOS Brier 0.11347; price+context Brier 0.11360 (**+0.00013 worse**);
  `ttsum_basis` coefficient z=0.96 (p=0.34). Context features add no reliable OOS predictive power.

## 5. Boundary near-miss lines, exact inverse side and walk-forward selector
- **Boundary near-miss (P6, bands 82-85 / 90-92):** 13 cells; mean OOS ROI **-0.88%** (6/13
  positive); mean exact-inverse OOS ROI **-22.06%**. Best: `NHL|1P|TOTAL|82-85|YES` +7.74%
  (t=0.77, q=0.903, inverse -49.42%); `NBA|1H|TOTAL|82-85|NO` +3.88% (t=1.98, q=0.527,
  inverse -38.03%). No boundary near-miss cell certifies.
- **Exact same-ticker inverse** (YES at ask p <-> NO at 1-bid on the same contract) is strongly
  negative in nearly every cell because it pays the spread plus a second taker fee plus ~6-10%
  fee capital drag on low-price legs; any high-vs-inverse gap is a price-band/vig effect, not a
  two-way mispricing (paired date t is large but economically unattractive).
- **Strict walk-forward train-only top-8 selector on P6 boundary cells:**
  F1 n=99 ROI -3.62% (inverse -9.49%); F2 n=129 ROI -1.74% (inverse -15.55%);
  F3 n=161 ROI -2.95% (inverse -9.85%). Top train cells lost in every OOS fold, confirming the
  hindsight-selection trap in near-miss grids.

## 6. Multiple testing, leakage checks, disposition
- **Multiple-testing ledger:** 99 rows in
  `FBQ-FS-20261229-1534-0093_1q_1h_mispricing_multiple_testing_ledger.csv`
  (88 formal P1-P6 + 7 base 85-90 reproduction + 1 MA-01 reproduction + 3 selector folds).
  BH applied over all 88 formal OOS date-cluster p-values; 1 q<=0.05; 0 certified gate-pass rows.
- **Leakage checks:** max ET date 2026-12-26; Nov 28-29 rows 0; `quote_ts < tip_ts` all True;
  `bid <= ask` all True; event ET date via tip_ts UTC -> America/New_York; context join 663/663
  games using opening lines only (no closing lines); thresholds train-only <=2026-11-30;
  real ask/bid only; `synthetic_ask_used=False`; no maker ROI claim; no protected DB opened;
  no post-quote context.
- **Compute:** full run on Agent37 Tier 2 batch `eb46f413a0f6484a9cc49da214af9915`
  (2 vCPU / 4 GB, job 59.3 s, ~$0.00032); local Python only lightweight formatting/reporting.
- **Disk hygiene:** no raw prediction CSV/parquet dumps were created (only compact result JSON,
  ledger CSV, summary/report md, script); shared input parquets untouched.
- **No-overwrite guard:** all three target outputs checked with `git ls-files --error-unmatch`
  and filesystem existence before write (all absent/untracked). Prior family reports and ledgers
  were not modified.
- **Disposition:** No variant promoted. Read-only research artifact. Keep MA-01
  (`NBA 1H TEAMTOTAL YES 85-90c`) and the fragile `NBA 1H TOTAL 85-90 YES rest_b2b` cell as
  WATCH forward-shadow only on ET dates after 2026-12-26 with pre-registered BH across the
  full grid; never quote full-sample ROI without OOS folds and exact-inverse side.

## 7. Files
- `research/freebuff_runs/FBQ-FS-20261229-1534-0093_1q_1h_mispricing_report.md` (this report)
- `research/freebuff_runs/FBQ-FS-20261229-1534-0093_1q_1h_mispricing_results.json` (consolidated results)
- `research/freebuff_runs/FBQ-FS-20261229-1534-0093_1q_1h_mispricing_multiple_testing_ledger.csv` (all variants)
- `research/freebuff_runs/fbq_fs_20261229_1534_0093_work/` (study script, Agent37 outputs, run log)
