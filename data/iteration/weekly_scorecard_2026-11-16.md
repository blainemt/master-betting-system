# Weekly scorecard — 2026-11-09 to 2026-11-15 (due 2026-11-16 PT)

Missing data stays missing. Cumulative current reports may include later results.

**Official frozen v1 lists (W–L; pending, push, void)**

| Date | All100 NBA | All100 NFL | All100 NHL | All100 MLB | Props50 NBA | Props50 NFL | Props50 NHL | Props50 MLB | Alt50 all | Alt50 NBA | Alt50 NFL | Alt50 NHL | Daily50 | Best20 | Unders |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026-11-09 | missing | missing | missing | missing | empty | empty | empty | empty | empty | empty | empty | empty | missing | missing | empty |
| 2026-11-10 | missing | missing | missing | missing | empty | empty | empty | empty | empty | empty | empty | empty | missing | missing | empty |
| 2026-11-11 | missing | missing | missing | missing | empty | empty | empty | empty | empty | empty | empty | empty | missing | missing | empty |
| 2026-11-12 | missing | missing | missing | missing | empty | empty | empty | empty | empty | empty | empty | empty | missing | missing | empty |
| 2026-11-13 | missing | missing | missing | missing | empty | empty | empty | empty | empty | empty | empty | empty | missing | missing | empty |
| 2026-11-14 | missing | missing | missing | missing | empty | empty | empty | empty | empty | empty | empty | empty | missing | missing | empty |
| 2026-11-15 | missing | missing | missing | missing | empty | empty | empty | empty | empty | empty | empty | empty | missing | missing | empty |

Source: `data/master.db` v1 snapshots and daily_top50 grades/voids; missing means no v1 snapshot, empty means a recorded zero-row snapshot.

**Real Kalshi** (ledger by placement date; exact-ticker settlements separately by settlement date)
- No matching placements recorded in the available ledger; complete placement coverage is unknown.
- Settlement exports: 45 unique exact tickers settled in week; no 44, yes 1; net for 45 with complete amounts $-76.1288.
- Settlement results include tickets absent from the ledger and can overlap ledger placements; they are not an additional placement cohort. Unexported settlements and week placement P&L: missing.

**Dabble delivered slips** (graded; source `data/iteration/dabble_2026-11-20/dabble_slips_summary.json`, through 2026-11-19)
- 2026-11-10_delivered12_alt_1551 [delivered_alt]: 9/12 active, full-hit status L.
- 2026-11-10_delivered16 [delivered]: 13/16 active, full-hit status L.
- 2026-11-10_delivered16_rebuild_1539 [delivered_rebuild]: 10/16 active, full-hit status L.
- 2026-11-10_delivered16_replace_stutzle_roslovic [delivered_replacement]: 15/16 active, full-hit status L.
- 2026-11-10_delivered6_highp_1551 [delivered_highp6]: 5/6 active, full-hit status L.
- 2026-11-11_dabble16_model_0850 [delivered]: 11/16 active, full-hit status L (1 unresolved).
- 2026-11-12_delivered16 [delivered]: 12/16 active, full-hit status L.
- 2026-11-13_delivered16 [delivered]: 9/16 active, full-hit status L (1 unresolved).
- 2026-11-14_delivered16 [delivered]: 15/16 active, full-hit status L.
- 2026-11-14_delivered16_rebuild_1400 [delivered_rebuild]: 10/16 active, full-hit status L.
- 2026-11-15_allsport16_best_1106 [delivered]: 15/16 active, full-hit status L.
- 2026-11-15_nfl16 [delivered]: 12/16 active, full-hit status L.
- 2026-11-15_nfl16_best [delivered]: 14/16 active, full-hit status L.
- Report placement basis: Blaine says every delivered slip was placed; file-only revisions and candidate pools separately labeled. Status L means not a full hit; Hedge partial payouts and actual stake/return require receipts.

**Model calibration (cumulative, model-source only; generated 2026-11-23T19:00:32.934037+00:00, not a historical week-end snapshot)**: 69214 rows.
- pick_log NBA rebounds @Underdog 80-90: N=300, priced N=300, priced hit 87.7%, priced Wilson lower 83.5% vs break-even 52.8%; pred 85.3%; dates 2026-10-29, 2026-11-22.
- pick_log NBA all markets 80-90: N=690, priced N=570, priced hit 75.8%, priced Wilson lower 72.1% vs break-even 58.7%; pred 84.9%; dates 2026-10-21, 2026-11-22.
- pick_log NBA all markets 90-95: N=362, priced N=262, priced hit 92.0%, priced Wilson lower 88.1% vs break-even 59.2%; pred 92.4%; dates 2026-10-21, 2026-11-22.
- The daily log flags an Underdog flat-price cohort as an artifact; a nominal comparison is not proof of an edge (`data/iteration/daily_log.md`).

**CLV** (current cumulative `clv_report.json`; report coverage date missing): N=42798, games=424, mean -0.89pp, 95% CI -0.96pp to -0.83pp.

**Versions**
- Changelog: 2026-11-09T17:03:38.116835+00:00: candidate failed significance gate (mean diff -0.00015, 95% upper +0.00006, 51 games, 4 slate date(s)), kept v3; 45306 graded legs, 12897 evaluation legs.
- Changelog: 2026-11-10T16:19:31.964458+00:00: candidate failed significance gate (mean diff -0.00006, 95% upper +0.00035, 56 games, 5 slate date(s)), kept v3; 50252 graded legs, 11763 evaluation legs.
- Changelog: 2026-11-10: cal_blend_v1-refit-2026-11-10; live=False (was live=True at the 2026-11-06 refit). 16,918 model-source contracts; 13/14 forward nights beat raw Brier AND LL; Nov 8 PT holdout (N=8 rows, 6 events — box freeze) failed (LL raw 0.656 vs cal 0.724). Pooled forward vs raw LL −0.0197 (95% CI −0.0259 to −0.0134); vs real market +0.0023 (CI −0.0021 to +0.0067). Strict every-night gate applied unchanged; app Calibrated % now equals raw Model %. Base model remains v3; original forecasts/lists unchanged.
- Changelog: 2026-11-10 (later, Grok Bot): cal_blend_v1-refit-2026-11-10 enabled under a documented minimum-sample exception (MIN_NIGHT_N=30). Nov 8 (n=8, box freeze) is recorded as 'insufficient sample' and excluded from the every-night pass gate; the other 13 forward nights all beat raw Brier and log loss, so live=True. Coefficients were not refit. Canonical/sealed forecast files were not changed. Base model remains v3.
- Changelog: 2026-11-11T16:22:26.190953+00:00: candidate failed significance gate (mean diff -0.00019, 95% upper +0.00015, 59 games, 5 slate date(s)), kept v3; 54281 graded legs, 13122 evaluation legs.
- Changelog: 2026-11-11 (Grok Bot daily run): cal_blend_v1-refit-2026-11-11, 18,067 model-source contracts, live=True: every forward night with N>=30 beat raw Brier AND log loss (Nov 8 n=8 recorded as insufficient sample). Pooled forward vs raw LL -0.0188 (CI -0.0247 to -0.0129); vs real market +0.0014 (CI -0.0026 to +0.0058) — no market superiority. Nov 10 holdout LL raw 0.6547 -> cal 0.6487. Diagnostic only (not deployed): walk-forward Platt on frozen NBA *_v2 forecasts shows slopes 0.05-0.44 and OOS LL gains (points_v2 -0.076, rebounds_v2 -0.060, assists_v2 -0.038); forecast_tailcal_2026-11-11.json. Base model v3 retained; frozen forecasts unchanged.
- Changelog: 2026-11-12T16:19:35.607030+00:00: candidate failed significance gate (mean diff -0.00079, 95% upper +0.00019, 63 games, 5 slate date(s)), kept v3; 59945 graded legs, 14329 evaluation legs.
- Changelog: 2026-11-13T16:27:17.236096+00:00: candidate failed significance gate (mean diff -0.00018, 95% upper +0.00030, 67 games, 6 slate date(s)), kept v3; 63514 graded legs, 17520 evaluation legs.
- Changelog: 2026-11-13 (Grok Bot daily run): cal_blend_v1-refit-2026-11-13, 20,737 rows, live=False (Nov 11 holdout still fails; Nov 12 passes). v3 kept. Slip-rule change: drop any leg with model ≥ market + 8 pts on all slips/lists (not just Kalshi); evidence pick_log model≥80% props gap≥8 hit 56% (n=296) vs gap<8 90% (n=353), Oct–Nov 12, every period. No app-code or frozen-forecast changes.
- Changelog: 2026-11-15T17:02:20.397324+00:00: candidate failed significance gate (mean diff -0.00034, 95% upper +0.00008, 80 games, 6 slate date(s)), kept v3; 72301 graded legs, 24064 evaluation legs.
- Fit logs: 2026-11-10: live=False, N=16918; 2026-11-11: live=True, N=18067; 2026-11-12: live=False, N=19628; 2026-11-13: live=False, N=20737; 2026-11-14: live=False, N=22008; 2026-11-15: live=False, N=23292.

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
- No nonzero rc in available status files.
- Status missing or no rc: 2026-11-09, 2026-11-10, 2026-11-11, 2026-11-12, 2026-11-13, 2026-11-14, 2026-11-15, 2026-11-16; absence is not a successful run.
