Matchup Engineer | Updated 2026-12-25 00:29 PST | CoS-071 / FBQ-458 2026-27 F3 NBA physicality backfill shipped (2023-10-24..2026-12-25, 89,225x39 full / 10,120x39 2026-27 slice, 0.00% nulls, 0 live wiring)
Zero-leakage verified: mutation_test_max_diff=0.0 on BOTH 2025-26 (2026-04-12, 79,105 rows) & 2026-27 (2026-12-23, 89,048 rows); FBQ-458 F3 real-Kalshi join jumped 0.00% -> 100.00% (26,842/26,842 all; 8,429/8,429 high-band) via (slate_date, pid)
Dec 25 Christmas Day 5-game pre-tip slate ready (177 players, 5 games, all 10 teams: SA@NY, MIA@BOS, PHI@LAL, OKC@MIN, DEN@GS; strictly date < 2026-12-25 priors); handoff at research/matchup_features/physicality/HANDOFF_COS071_F3.md

## Nightly forward score 2026-12-25 09:00 PST
- p3_forward.py --refresh-logs on settled Dec 8+ Dabble NBA/NHL rows. --fetch-nhl-toi was requested but fetch_nhl_toi.py failed: NHL stats API HTTP 400 {"message":"Unsupported request (SEASON)"}. Existing scratch_nhl_toi.csv.gz already runs through 2026-12-22 (600 games). NHL schedule shows no games Dec 23-25, so the TOI log is current through the last played date. Scored with --refresh-logs on that cache.
- Settled forward rows unchanged vs 2026-12-24: 9864 (NBA 7307, NHL 2557). No settled Dabble NBA/NHL rows on Dec 24; Dec 25 Christmas slate is unsettled.
- NHL team match on scored nhl_b2b rows: 1461/1479 = 98.78% (near 100%). B2B positives among matched: 104.
- Gates unchanged, all PENDING, 5 evaluable nights each (G3 needs 7):
  - nba_form_ewm3: n=4691, evaluable 5, G1 false, G2 true, G3 false, PENDING
  - nba_b2b: n=4944, evaluable 5, G1 false, G2 false, G3 false, PENDING
  - nhl_b2b_side: n=1479, evaluable 5, G1 false, G2 false, G3 false, PENDING
  - nhl_points_under_cal: n=320, evaluable 5, G1 false, G2 false, G3 false, PENDING
- NCAAB altitude-host totals forward watch (p4_ncaab_alt_forward.py): 19 settled games, 11 nights, 6 settled altitude games missing a close. Verdict PENDING (needs >=150 settled and >=25 nights). Last scored altitude night 2026-12-22; next altitude-host games 2026-12-28. games.parquet and closing_lines.parquet updated 2026-12-25 08:42/08:43 PT. Frozen rule unchanged.
- No gate-status change, no term at 7 evaluable nights, no FORWARD PASS/FAIL/INCONCLUSIVE. Quiet.

## Nightly forward score 2026-12-26 09:07 PST
- p3_forward.py --refresh-logs --fetch-nhl-toi was attempted. fetch_nhl_toi.py failed again: NHL stats API HTTP 400 {"message":"Unsupported request (SEASON)"}. Scored afterward with --refresh-logs on the existing scratch_nhl_toi.csv.gz, which runs through 2026-12-22 (600 games). NHL schedule API shows no games Dec 23-25 (next slate Dec 26, not yet played), so the TOI log is current through the last played date.
- Settled forward rows: 10713 (NBA 8156, NHL 2557), up from 9864. New settled NBA rows are the Dec 25 Christmas slate. No new settled NHL rows.
- NHL team match on scored nhl_b2b rows: 1461/1479 = 98.78% (near 100%). B2B positives among matched: 104.
- Gates unchanged, all PENDING. NBA terms now 6 evaluable nights, NHL terms still 5 (G3 needs 7):
  - nba_form_ewm3: n=5225, evaluable 6, G1 false, G2 true, G3 false, PENDING. Dec 25 night n=534 fail.
  - nba_b2b: n=5523, evaluable 6, G1 false, G2 false, G3 false, PENDING. Dec 25 night n=579 fail.
  - nhl_b2b_side: n=1479, evaluable 5, G1 false, G2 false, G3 false, PENDING
  - nhl_points_under_cal: n=320, evaluable 5, G1 false, G2 false, G3 false, PENDING
- NCAAB altitude-host totals forward watch (p4_ncaab_alt_forward.py): 19 settled games, 11 nights, 6 settled altitude games missing a close. Verdict PENDING (needs >=150 settled and >=25 nights). Last scored altitude night 2026-12-22; no altitude-host games Dec 23-25; next altitude-host games 2026-12-28. games.parquet and closing_lines.parquet updated 2026-12-26 05:41 PT. Frozen rule unchanged.
- No gate-status change, no term at 7 evaluable nights, no FORWARD PASS/FAIL/INCONCLUSIVE. Quiet.
