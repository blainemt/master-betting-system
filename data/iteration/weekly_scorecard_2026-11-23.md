# Weekly scorecard — 2026-11-16 to 2026-11-22 (due 2026-11-23 PT)

Missing data stays missing. Cumulative current reports may include later results.

**Official frozen v1 lists (W–L; pending, push, void)**

| Date | All100 NBA | All100 NFL | All100 NHL | All100 MLB | Props50 NBA | Props50 NFL | Props50 NHL | Props50 MLB | Alt50 all | Alt50 NBA | Alt50 NFL | Alt50 NHL | Daily50 | Best20 | Unders |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026-11-16 | missing | missing | missing | missing | empty | empty | empty | empty | empty | empty | empty | empty | missing | missing | empty |
| 2026-11-17 | missing | missing | missing | missing | empty | empty | empty | empty | empty | empty | empty | empty | missing | missing | empty |
| 2026-11-18 | missing | missing | missing | missing | empty | empty | empty | empty | empty | empty | empty | empty | missing | missing | empty |
| 2026-11-19 | missing | missing | missing | missing | empty | empty | empty | empty | empty | empty | empty | empty | missing | missing | empty |
| 2026-11-20 | missing | missing | missing | missing | empty | empty | empty | empty | empty | empty | empty | empty | missing | missing | empty |
| 2026-11-21 | missing | missing | missing | missing | empty | empty | empty | empty | empty | empty | empty | empty | missing | missing | empty |
| 2026-11-22 | missing | missing | missing | missing | empty | empty | empty | empty | empty | empty | empty | empty | missing | missing | empty |

Source: `data/master.db` v1 snapshots and daily_top50 grades/voids; missing means no v1 snapshot, empty means a recorded zero-row snapshot.

**Real Kalshi** (ledger by placement date; exact-ticker settlements separately by settlement date)
- 2026-11-21: 6 ledger tickets; pending 6; 3 matched to finalized exact-ticker settlement records: KXMVECROSSCATEGORY-S2026BAA2PWKP7ZSZNZOS-B5Q3YO7EX=NO, KXMVECROSSCATEGORY-S2026ZOXBF2RK2KOVBLM7-H5O4XJQ5M=NO, KXMVECROSSCATEGORY-S2026UNUOTTNSCTACZ6WM-C3DZHV3RT=NO.
- Settlement exports: 13 unique exact tickers settled in week; no 13; net for 13 with complete amounts $-18.9465.
- Settlement results include tickets absent from the ledger and can overlap ledger placements; they are not an additional placement cohort. Unexported settlements and week placement P&L: missing.

**Dabble delivered slips** (graded; source `data/iteration/dabble_2026-11-23/dabble_slips_summary.json`, through 2026-11-22)
- 2026-11-18_allsport16_best_1104 [delivered]: 14/16 active, full-hit status L.
- 2026-11-19_allsport16_best_1100 [delivered]: 15/16 active, full-hit status L.
- 2026-11-20_allsport16_best_1058 [delivered]: 11/16 active, full-hit status L.
- 2026-11-21_allsport16_best_1057 [delivered]: 14/16 active, full-hit status L.
- 2026-11-22_allsport16_best_1059 [delivered]: 16/16 active, full-hit status W.
- Report placement basis: Blaine says every delivered slip was placed; file-only revisions and candidate pools separately labeled. Status L means not a full hit; Hedge partial payouts and actual stake/return require receipts.

**Model calibration (cumulative, model-source only; generated 2026-11-23T19:00:32.934037+00:00, not a historical week-end snapshot)**: 69214 rows.
- pick_log NBA rebounds @Underdog 80-90: N=300, priced N=300, priced hit 87.7%, priced Wilson lower 83.5% vs break-even 52.8%; pred 85.3%; dates 2026-10-29, 2026-11-22.
- pick_log NBA all markets 80-90: N=690, priced N=570, priced hit 75.8%, priced Wilson lower 72.1% vs break-even 58.7%; pred 84.9%; dates 2026-10-21, 2026-11-22.
- pick_log NBA all markets 90-95: N=362, priced N=262, priced hit 92.0%, priced Wilson lower 88.1% vs break-even 59.2%; pred 92.4%; dates 2026-10-21, 2026-11-22.
- The daily log flags an Underdog flat-price cohort as an artifact; a nominal comparison is not proof of an edge (`data/iteration/daily_log.md`).

**CLV** (current cumulative `clv_report.json`; report coverage date missing): N=42798, games=424, mean -0.89pp, 95% CI -0.96pp to -0.83pp.

**Versions**
- Changelog: 2026-11-17T16:40:28.141141+00:00: candidate failed significance gate (mean diff -0.00043, 95% upper +0.00004, 87 games, 6 slate date(s)), kept v3; 78211 graded legs, 23521 evaluation legs.
- Changelog: 2026-11-18T16:42:02.154607+00:00: promoted v4; 79750 graded legs, 20696 evaluation legs.
- Changelog: 2026-11-19T16:44:01.252227+00:00: candidate failed significance gate (mean diff -0.00000, 95% upper +0.00006, 95 games, 7 slate date(s)), kept v4; 83240 graded legs, 22012 evaluation legs.
- Changelog: 2026-11-20T16:43:10.115321+00:00: candidate failed significance gate (mean diff -0.00006, 95% upper +0.00004, 99 games, 7 slate date(s)), kept v4; 86492 graded legs, 20720 evaluation legs.
- Changelog: 2026-11-21T16:52:24.218022+00:00: candidate failed significance gate (mean diff -0.00024, 95% upper +0.00028, 101 games, 7 slate date(s)), kept v4; 89066 graded legs, 20699 evaluation legs.
- Changelog: 2026-11-22T17:12:45.221178+00:00: candidate failed significance gate (mean diff -0.00037, 95% upper +0.00019, 106 games, 8 slate date(s)), kept v4; 93714 graded legs, 21978 evaluation legs.
- Fit logs: 2026-11-19: live=False, N=27152; 2026-11-21: live=False, N=28860; 2026-11-22: live=False, N=30460.

**Angles / paper status** (latest review on or before week end: `data/iteration/angles_review_2026-11-15.json`; may be stale)
- R14 go=[], promoted=[], flags=OFF; forward status=PAPER_MONITORING, settled=2, pending=12.
- paper:dabble_floor: missing; N=missing, go=missing.
- paper:gap_scan: missing; N=missing, go=missing.
- paper:kalshi_alt: paper: collecting evidence; N=19, go=False.
- paper:kalshi_alt_parlay: paper: collecting evidence; N=1, go=False.
- paper:news_lag: paper: collecting evidence; N=0, go=False.
- paper:news_opp: paper: collecting evidence; N=0, go=False.
- paper:nfl_alt_dist: paper: collecting evidence; N=0, go=False.
- paper:nfl_resid: stop: clear failure; N=291, go=False.
- paper:nhl_sog_b2b_under: paper: collecting evidence; N=90, go=False.
- paper:nhl_sog_early: stop: clear failure; N=238, go=False.
- paper:pinnacle_vs_dabble: stop: clear failure; N=259, go=False.

**Grading run failures** (run dates in week and the following Monday; `status.txt`)
- 2026-11-21: iterate rc=1; retry log exists, outcome not inferred.
- 2026-11-23: iterate rc=124 (following Monday).
- Status missing or no rc: 2026-11-16, 2026-11-17, 2026-11-18; absence is not a successful run.
