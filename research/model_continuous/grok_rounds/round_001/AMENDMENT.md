# AMENDMENT to round 001 (written 2026-12-09 ~9:43 PM PT, before the amended run)

**Error found by me in my own round 001.** PREREG and REPORT said every row was the "last pre-tip snapshot (median ~0.8 h before tip)". That is true only for my Dec 9 rows. The Dec 3-8 rows come from `nightly_2026-12-09/health_tracker_rows_refreshed.csv.gz`, whose `logged_at` is a **median ~19.8 h (IQR 10.8-23.8 h) before tip** (checked: `tip - logged_at` by date). So `run_r001.py` mixed ~20-hour-old asks (Dec 3-8) with last-pre-tip asks (Dec 9). The "Dec 9 looks fine, Dec 4-8 look terrible" pattern, and the ratios 0.40 / 0.31, partly reflect stale early asks, not the asks you could have taken near tip.

How I found it: round 002's independent pass (last pre-tip snapshot for all seven dates, all log legs) gave a far smaller ask-band shortfall (-1.5pp for ask .90-.95, [-3.3, +0.2]) than round 001 (-7 to -8pp).

Disclosure: I have seen round 002's aggregate last-snapshot results before this amendment, so the amended run is not blind; it is exposed like the original.

## Amended definition (only the data source changes; rules, K, band, seeds, quantities, decision rules identical to PREREG.md)
Rows for ALL seven tip dates (Dec 3-9 PT) come from `research/forward_tracker/log.jsonl` last pre-tip snapshot per leg, finalized yes/no from Kalshi public results, via `../heldout_r001.py --from 2026-12-03 --to 2026-12-09 --out round_001/amended_lastsnap`. That script runs Q1 (random one-leg-per-game tickets, K=12 and 16) and the date-bootstrap ratio; the R_ask/R_model/R_gap single-ticket rules, Q2 and Q4 are re-run by `run_r001_amended.py` on `amended_lastsnap/rows.csv`. The original `results.json`/`REPORT.md` figures are kept in the repo as the **early-snapshot (~20 h lead) result for Dec 3-8 + last-snapshot for Dec 9** and must be read that way. The REPORT's verdict is rewritten from the amended run.

## Timestamp correction
I mis-stated clock times in some headers: PREREG.md says "~9:50 PM PT" and round_002/PREREG.md says "~10:30 PM PT". The git commit times are authoritative: round 001 PREREG committed 9:37 PM PT, round 002 PREREG 9:40 PM PT, this AMENDMENT 9:43 PM PT (box clock, `git log`). Ordering claims (PREREG committed before the run) are unaffected.
