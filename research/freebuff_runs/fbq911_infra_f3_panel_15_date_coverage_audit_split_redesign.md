# FBQ-911: Dec-2026 quote_time_log/results coverage audit and canonical 15+ date split

Research run: 2026-12-28 PT. Research only. Read-only derived files. No SQLite database was opened or changed. No recorder, live model, port, trading API, running process, or git push was touched. All new files are inside `/workspace/master-betting/research/freebuff_runs/`. Local Python only read parquet/JSONL and wrote compact summaries (DuckDB single-thread, 1 GB cap, counts only).

## 1. Verdict and strongest counterargument

- **Verdict: DEPLOYABLE FIX** (`EDGE=False`, `DEPLOYABLE_FIX=True`). This is an infrastructure/split deliverable with **no ROI claim** and **no model fitted**.
- **Confidence:** High for coverage counts and split validity; split does not claim any ROI or model performance.
- **Strongest counterargument first:** A 4-date initial train (12-03..12-06) weakens fitted models, and a 3-fold rolling origin multiplies tested cells so multiplicity control (global BH/Holm across all cells and folds) must be applied; all dates sit in one holiday-heavy December window with no NCAAB props and only 16 NHL dates.
- **Gate check (canonical design B):** pooled OOS ET dates = 18 (>=15: True); target-prop OOS dates = 16; NBA dates = 15; NHL dates = 12; zero test-date overlap = True.
- **Parent fixed split fails the gate:** train 12-03..12-10 / test 12-11..12-27 has only 14 settled ET test dates (12 target-prop dates), below 15. That is the cap seen in FBQ-880/885/888/889.

## 2. Objective / hypothesis

- Parent diagnosis: FBQ-880/885/888/889 were capped at 11-14 OOS ET dates because the fixed 12-03..12-10 train split wastes coverage. Hypothesis: verified counts support a pre-registered split (shorter train or rolling origin) with >= 15 test ET dates and no leakage.

## 3. Coverage audit (ET slate dates, settled real-ask legs)

- Inputs: `research/model_continuous/quote_time_log/log/*.parquet` (589 snapshot files) joined to `research/forward_tracker/results.jsonl` (33,913 finalized yes/no tickers). Universe: pregame `ask_valid=true` legs, latest snapshot per ticker|side. No SQLite opened; `translated_main_fair` used = 0.
- Window: 2026-12-03..2026-12-27 ET. Settled ET dates: **22**; games: 836; legs: 67,431 (canonical: ask in [0.05,0.97], spread <= 0.05: 58,787). Date gaps with no games: 2026-12-15, 2026-12-20, 2026-12-24.
- **ET conversion check:** `et_date` = America/New_York date of `game_start_utc`; box-score date == ET date fraction = NBA 1.000 (256/256 games), NHL 1.000 (492/492 games). Latest settled ET date = 2026-12-27; Dec-28 games are unsettled at run time and excluded.
- **By sport (settled, pregame ask_valid):**

| sport | ET dates | games (canon) | legs | legs canon | target-prop legs |
|---|---|---|---|---|---|
| NBA | 19 | 129 | 33,129 | 30,687 | 15,030 |
| NHL | 16 | 117 | 5,158 | 5,096 | 5,158 |
| NCAAB | 19 | 590 | 29,144 | 23,004 | 0 |
| **Target props*** | **20** | 246 | 20,188 | 18,929 | 20,188 |

*Target props = NBA assists/threes + NHL points (the FBQ-889 universe). NFL has 2,282 pregame tickers in the quote log but zero finalized result joins.

- **Per ET date (legs, pregame ask_valid, latest snapshot):**

| ET date | NBA | NHL | NCAAB | total legs | canon legs | target legs | games |
|---|---|---|---|---|---|---|---|
| 2026-12-03 | 888 | 526 | 884 | 2,298 | 2,129 | 928 | 37 |
| 2026-12-04 | 572 | 182 | 676 | 1,430 | 1,333 | 440 | 23 |
| 2026-12-05 | 590 | 510 | 4,249 | 5,349 | 4,913 | 774 | 110 |
| 2026-12-06 | 1,724 | 266 | 1,343 | 3,333 | 3,045 | 1,074 | 40 |
| 2026-12-07 | 1,094 | 148 | 564 | 1,806 | 1,546 | 638 | 19 |
| 2026-12-08 | 629 | 406 | 1,737 | 2,772 | 2,477 | 688 | 50 |
| 2026-12-09 | 0 | 118 | 1,502 | 1,620 | 1,316 | 118 | 40 |
| 2026-12-10 | 3,652 | 498 | 666 | 4,816 | 4,534 | 2,190 | 39 |
| 2026-12-11 | 262 | 168 | 570 | 1,000 | 903 | 292 | 19 |
| 2026-12-12 | 2,154 | 550 | 3,884 | 6,588 | 5,880 | 1,550 | 97 |
| 2026-12-13 | 1,456 | 0 | 1,182 | 2,638 | 2,381 | 674 | 33 |
| 2026-12-14 | 0 | 0 | 440 | 440 | 137 | 0 | 13 |
| 2026-12-16 | 3,260 | 186 | 1,861 | 5,307 | 4,595 | 1,654 | 55 |
| 2026-12-17 | 802 | 350 | 564 | 1,716 | 1,586 | 720 | 22 |
| 2026-12-18 | 3,000 | 146 | 1,312 | 4,458 | 3,813 | 1,494 | 42 |
| 2026-12-19 | 0 | 0 | 2,441 | 2,441 | 733 | 0 | 30 |
| 2026-12-21 | 2,484 | 192 | 1,504 | 4,180 | 3,701 | 1,314 | 46 |
| 2026-12-22 | 764 | 0 | 3,293 | 4,057 | 3,383 | 338 | 56 |
| 2026-12-23 | 3,740 | 0 | 472 | 4,212 | 3,752 | 1,686 | 22 |
| 2026-12-25 | 1,426 | 0 | 0 | 1,426 | 1,373 | 626 | 5 |
| 2026-12-26 | 1,944 | 586 | 0 | 2,530 | 2,403 | 1,456 | 19 |
| 2026-12-27 | 2,688 | 326 | 0 | 3,014 | 2,854 | 1,534 | 19 |
| **Total** | **33,129** | **5,158** | **29,144** | **67,431** | **58,787** | **20,188** | **836** |

## 4. Historical seasons coverage (batch19 games parquet)

| sport | season | games | settled games | date range |
|---|---|---|---|---|
| NBA | 2023-24 | 1,216 | 1,216 | 2023-10-24..2024-04-14 |
| NBA | 2024-25 | 1,220 | 1,220 | 2024-10-22..2025-04-13 |
| NBA | 2025-26 | 1,212 | 1,212 | 2025-10-21..2026-04-12 |
| NBA | 2026-27 | 256 | 256 | 2026-11-18..2026-12-26 |
| NHL | 2023-24 | 1,312 | 1,312 | 2023-10-10..2024-04-18 |
| NHL | 2024-25 | 1,312 | 1,312 | 2024-10-04..2025-04-17 |
| NHL | 2025-26 | 1,320 | 1,320 | 2025-10-07..2026-09-30 |
| NHL | 2026-27 | 603 | 603 | 2026-10-01..2026-12-26 |

Box-score coverage is Dec-2026 partial only: NBA 2026-11-18..2026-12-26 (256 games), NHL 2026-10-16..2026-12-26 (492 games). Historical walk-forward seasons (train seasons < test season) are available for NBA 2024-25/2025-26 and NHL 2024-25/2025-26 with 2023-24 as the initial train season.

## 5. Why the parent fixed split cannot reach 15 test dates

- Fixed split test 2026-12-11..2026-12-27: **14 ET dates** (12 target-prop dates; NBA 12, NCAAB 11, NHL 8). Passes 15-date gate: **False**.
- Train-cutoff scan (train starts 12-03; test = dates after cutoff through 12-27):

| train_end | train dates | test dates | target-prop dates | NBA | NHL | NCAAB | test canon legs | test target legs |
|---|---|---|---|---|---|---|---|---|
| 2026-12-03 | 1 | 21 | 19 | 18 | 15 | 18 | 56,658 | 19,260 |
| 2026-12-04 | 2 | 20 | 18 | 17 | 14 | 17 | 55,325 | 18,820 |
| 2026-12-05 | 3 | 19 | 17 | 16 | 13 | 16 | 50,412 | 18,046 |
| 2026-12-06 | 4 | 18 | 16 | 15 | 12 | 15 | 47,367 | 16,972 |
| 2026-12-07 | 5 | 17 | 15 | 14 | 11 | 14 | 45,821 | 16,334 |
| 2026-12-08 | 6 | 16 | 14 | 13 | 10 | 13 | 43,344 | 15,646 |
| 2026-12-09 | 7 | 15 | 13 | 13 | 9 | 12 | 42,028 | 15,528 |
| 2026-12-10 | 8 | 14 | 12 | 12 | 8 | 11 | 37,494 | 13,338 |

- Read: the earliest cutoff that keeps an NBA target-prop test at >=15 dates (and gives 16 pooled target-prop dates) is **2026-12-06** (4 train dates). Cutoff 12-07 leaves exactly 15 pooled target-prop dates but only 14 NBA dates. NHL has only 16 settled dates in total, so an NHL-only study cannot keep a >=3-date train and reach 15 test dates; pool NHL dates with NBA/NCAAB or wait for more settled dates.

## 6. Pre-registered split designs (expected n per fold, counts only)

Canonical recommendation: **Design B** (expanding rolling-origin, 3 folds; each ET date is OOS exactly once). **Design A** is the single-fit fallback; **Design C** is the minimal 3-date train alternative. **OLD** is the parent split for comparison.

### Design B: rolling_origin_expanding_3fold

- Expanding rolling-origin, 3 folds; each ET date is OOS exactly once.
- OOS union: 18 ET dates, 626 games, 47,367 canonical legs, 16,972 target-prop legs (15,822 canonical); target-prop dates = 16. By sport dates: NBA 15, NHL 12, NCAAB 15. Overlapping test dates = 0.

| fold | train | test | test dates | test canon legs | target legs | target canon legs | NBA dates | NHL dates | NCAAB dates |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 2026-12-03..2026-12-06 | 2026-12-07..2026-12-13 | 7 | 19,037 | 6,150 | 5,842 | 6 | 6 | 7 |
| 2 | 2026-12-03..2026-12-13 | 2026-12-14..2026-12-19 | 5 | 10,864 | 3,868 | 3,467 | 3 | 3 | 5 |
| 3 | 2026-12-03..2026-12-19 | 2026-12-21..2026-12-27 | 6 | 17,466 | 6,954 | 6,513 | 6 | 3 | 3 |

### Design A: fixed_short_train_4date

- Single fixed split; train 12-03..12-06, test 12-07..12-27.
- OOS union: 18 ET dates, 626 games, 47,367 canonical legs, 16,972 target-prop legs (15,822 canonical); target-prop dates = 16. By sport dates: NBA 15, NHL 12, NCAAB 15. Overlapping test dates = 0.

| fold | train | test | test dates | test canon legs | target legs | target canon legs | NBA dates | NHL dates | NCAAB dates |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 2026-12-03..2026-12-06 | 2026-12-07..2026-12-27 | 18 | 47,367 | 16,972 | 15,822 | 15 | 12 | 15 |

### Design C: fixed_minimal_train_3date

- Single fixed split; train 12-03..12-05, test 12-06..12-27.
- OOS union: 19 ET dates, 666 games, 50,412 canonical legs, 18,046 target-prop legs (16,881 canonical); target-prop dates = 17. By sport dates: NBA 16, NHL 13, NCAAB 16. Overlapping test dates = 0.

| fold | train | test | test dates | test canon legs | target legs | target canon legs | NBA dates | NHL dates | NCAAB dates |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 2026-12-03..2026-12-05 | 2026-12-06..2026-12-27 | 19 | 50,412 | 18,046 | 16,881 | 16 | 13 | 16 |

### Design OLD: parent_fixed_train_to_dec10

- Parent fixed split (FBQ-880/885/888/889): train 12-03..12-10, test 12-11..12-27.
- OOS union: 14 ET dates, 478 games, 37,494 canonical legs, 13,338 target-prop legs (12,383 canonical); target-prop dates = 12. By sport dates: NBA 12, NHL 8, NCAAB 11. Overlapping test dates = 0.

| fold | train | test | test dates | test canon legs | target legs | target canon legs | NBA dates | NHL dates | NCAAB dates |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 2026-12-03..2026-12-10 | 2026-12-11..2026-12-27 | 14 | 37,494 | 13,338 | 12,383 | 12 | 8 | 11 |

### Canonical split artifacts and reuse

- Split JSON: `fbq911_canonical_dec2026_split.json` (schema `fbq911_canonical_split_v1`, frozen calendar ranges, per-date fold/role map for designs B/A/C/OLD, canonical filters).
- Date-fold CSV: `fbq911_canonical_dec2026_date_folds.csv` (et_date, design_B fold/role/train_end, design A/C role, and per-date counts).
- Reuse from Python:

```python
from fbq911_infra_f3_panel_15_date_coverage_audit_split_redesign import (
    load_canonical_split, assign_split, DESIGNS,
)
row = assign_split('2026-12-12', design='B')
# -> {'fold': 1, 'role': 'test', 'train_end': '2026-12-06'}
```

- Pre-registration rules: fit only on `et_date <= train_end`; score only `role == 'test'`; never move `test_end` after seeing outcomes; apply BH and Holm across every formal (sport, market, model, feature, fold, metric) cell; pooled OOS must use each date once. Minimum gate per cell remains n >= 50 bets over >= 15 ET dates with game- and ET-date-clustered 95% bootstrap CIs and fee-adjusted real-ask ROI beating B1 close and Kalshi mid on Brier/log-loss.

## 7. Gate / guardrails / hygiene

- **No ROI/EDGE claim:** no model was fitted, no outcome values were read, no bets were priced. Only counts of finalized yes/no tickers were used. `translated_main_fair` = 0. No maker-ROI claim, so no maker-fill simulation was needed.
- **ET guardrail:** all dates converted from UTC `game_start_utc` to America/New_York; box-score date equality verified at 1.000 for NBA and NHL.
- **Coverage guardrail:** uses the full multi-date quote_time_log + results.jsonl coverage (22 ET dates, 67,431 legs), not a single-date file.
- **No OOS predictions CSV:** this deliverable emits no `p_model` predictions, so the `_preds.csv` artifact is intentionally absent; no intermediate prediction dumps were created.
- **Next branches:** (1) rerun FBQ-885/888/889 on canonical Design B with global BH/Holm across folds using the 16 pooled target-prop OOS dates and NBA 15 OOS dates (NHL 12 pooled with NBA/NCAAB); (2) as Dec-28+ settlements arrive, keep the frozen split and report reserve dates separately, and build a longer-window split once >=25 settled ET dates exist.
