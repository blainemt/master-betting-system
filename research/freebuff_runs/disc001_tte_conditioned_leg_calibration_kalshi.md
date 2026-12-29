# DISC-001: Time-to-tip conditioned calibration of Kalshi sports legs

**Verdict: INCONCLUSIVE** — coverage gap (required quote timestamps and scheduled tip times are missing for 100% of multi-season legs; pre-registered stop threshold is >20%). No calibration map was fit.

## Scope and hard rules
- Research only; all databases opened read-only with URI `?mode=ro`.
- No recorder, live process, trading API, or git action touched.
- New outputs written only in `research/freebuff_runs/`:
  - `disc001_tte_conditioned_leg_calibration.py`
  - `disc001_tte_conditioned_leg_calibration.json`
  - `disc001_tte_conditioned_leg_calibration_kalshi.md`
- No raw prediction CSV/parquet dumps were created, so no disk cleanup was needed.

## Pre-registered test plan and stop rule
The hypothesis required bucket-level calibration (minutes-to-tip `<60`, `60-360`, `>360`) fitted on seasons 2024-25 and 2025-26, then scored out-of-sample on 2026-27 and the Dec 1-16 2026 real-ask window, with strict walk-forward splits, game-clustered 95% CIs, BH/Holm correction, `n_days >= 14`, production-baseline comparison, and fee/RFQ-haircut survival. The plan also states: **if timestamps or tip times are missing for more than 20% of legs, stop and report the coverage gap instead.**

## Coverage audit

| Source | Legs / rows | Quote timestamp coverage | Scheduled tip coverage | Missing either | Dates / seasons |
|---|---:|---:|---:|---:|---|
| `fs_parlay_legs.parquet` (historical fit panel) | 949,971 | 0.000% | 0.000% | 100.000% | 2023-24, 2024-25, 2025-26 |
| `fs_parlay_forward_legs.parquet` (2026-27 forward) | 59,814 | 0.000% | 0.000% | 100.000% | 2026-10-13 to 2026-12-16 (57 dates) |
| `fbq024_dec_legs.parquet` (Dec 1-16 real asks) | 7,210 | 0.000% | 0.000% | 100.000% | 2026-12-01 to 2026-12-16 (15 dates) |
| `ncaab_legs.parquet` (NCAAB `lag_min` proxy) | 51,799 | n/a (only minutes-to-tip proxy) | 31.926% have `lag_min` | 68.075% | 2026-11-01 to 2026-12-16 |
| `data/leg_prob_sidecar.jsonl` | 174,015 | 99.485% (`computed_at`) | 100.000% (`tip`) | 0.505% | 2026-12-03 to 2026-12-14 only |
| `ess001_trades.parquet` (Kalshi trade tape) | 733,561 | 100.000% (`trade_ts`) | 0.000% (no tip column; `close_time` is market close/settlement) | 100.000% | 2025-04-17 to 2026-12-17 |

### Required fit seasons (2024-25 and 2025-26)
- `2024-25`: 338,106 legs; quote timestamp column: **none**; tip-time column: **none**; missing either: **100%**.
- `2025-26`: 329,520 legs; quote timestamp column: **none**; tip-time column: **none**; missing either: **100%**.
- Combined required fit population: **667,626 legs; 0 legs (0.000%) with both quote timestamp and scheduled tip; 100.000% missing.**

### Forward and Dec 2026 evaluation windows
- `2026-27` forward panel: 59,814 legs, 57 dates, no quote-timestamp or tip-time column. Its `price_source` is `kalshi_ask`, but the file stores only the day, not the quote time or scheduled tip.
- `Dec 1-16 2026` real-ask window: 7,210 legs across 15 dates; no quote-timestamp or tip-time column.
- NCAAB `ncaab_legs.parquet`: `lag_min` exists for 16,537 of 16,537 FWD legs (all Dec 1-16 2026), but **0 of 35,262** NOV legs (Nov 1-30). Overall missing rate is 68.075%, above the 20% gate, and it contains no 2024-25 or 2025-26 fit rows.
- `leg_prob_sidecar.jsonl` is the only derived file with both fields, but it covers only 2026-12-03 to 2026-12-14 (single window, 16,231 tickers). It cannot supply the required 2024-25 and 2025-26 fit seasons or the full 2026-27 evaluation season.

### Read-only database audit (metadata only)
- `master.db` Kalshi quotes: `fetched_at` from `2026-10-21T03:33:17.927951+00:00` to `2026-12-17T18:57:00.500617+00:00`, 829 event ids. This is only the 2026-27 window; there are no 2024-25 or 2025-26 Kalshi quote rows.
- `snapshots.db` `kalshi_ladder_snapshot`: first row `2026-10-21T19:06:30.073636+00:00` (start `2026-10-21T23:00:00+00:00`), last row `2026-12-17T19:19:48.154668+00:00` (start `None`). Again only 2026-27, no 2024-25/2025-26 history.
- `odds_hist.db` events: NBA 2023-10-24 to 2026-04-12, NFL 2023-09-08 to 2026-01-05, NHL 2023-10-10 to 2026-10-21; these are book commence times, not Kalshi quote timestamps, and cover no NCAAB Kalshi legs.

### Kalshi trade tape (`ess001_trades.parquet`)
- 733,561 rows across 596 market ids, dates 2025-04-17T04:46:19.745289Z to 2026-12-17T03:49:57Z.
- Rows before 2025-04-17: **0**; rows in the 2024-25 regular-season window (2024-10-01 to 2025-04-15): **0**. The tape starts after the 2024-25 regular season.
- It carries `trade_ts` (trade time) and `close_time` (market close/settlement), not a scheduled tip. No column identifies the scheduled game start, so minutes-to-tip cannot be computed without an unverified external join.

## Why the study stopped
The pre-registered coverage gate is **>20% missing timestamps or tip times**. On the required multi-season fit panel the missing rate is **100%** (quote timestamp absent, tip time absent), and on the combined forward/Dec evaluation panels it is also **100%**. The only partial time-to-tip proxy (NCAAB `lag_min`) covers one sport and one Dec 2026 split (31.9% of that file overall), not the 2024-25 and 2025-26 fit seasons. Therefore no calibration map was fitted, no Brier or fee-adjusted ROI was computed, no BH/Holm tests were run, and no `n_days`/CI gate was reached. Reporting a fitted result from the single Dec 2026 window would violate the required multi-season walk-forward design and the pre-registered stop rule.

## Why it missed
No existing multi-season Kalshi leg export has both the quote timestamp and the scheduled tip. The 2024-25 and 2025-26 historical panels have 0/667,626 legs with either field; the only timestamp+tip file (leg_prob_sidecar) covers Dec 3-14 2026; the NCAAB lag_min proxy covers only the Dec 1-16 2026 FWD split (16,537/51,799 rows, 31.9%).

## Next hypothesis
Build a read-only quote-timestamp + scheduled-tip export for Kalshi sports legs across full seasons (join Kalshi quote snapshots to event start_utc and score settled outcomes), then repeat the time-to-tip bucketed calibration test with strict season walk-forward and game-clustered CIs. Until that panel has >=80% coverage on 2024-25 and 2025-26, test time-to-tip calibration only as a clearly labeled single-window Dec 2026 NCAAB diagnostic.

## Artifact pointers
- Coverage metrics JSON: `research/freebuff_runs/disc001_tte_conditioned_leg_calibration.json`
- Reproducible audit script: `research/freebuff_runs/disc001_tte_conditioned_leg_calibration.py`
- Report: `research/freebuff_runs/disc001_tte_conditioned_leg_calibration_kalshi.md`
