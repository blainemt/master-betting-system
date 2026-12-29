# Daily grading report — Nov 10, 2026 (catch-up: Nov 6–9 PT slates)

Run by Grok Bot on the box, 8:12–8:45 AM PT. No Codex CLI/supervisor launched. No orders, RFQs, deposits or real-money actions. Frozen forecasts, v1 lists, data/real_bets and Dabble slip files verified unchanged by streaming hash (audit_2026-11-10.json: preserved=True). Pre-run backup: /workspace/backups/master-betting/master.db.bak-20261110-preloop (VACUUM INTO, quick_check ok).

## Services / feed health
- app.py (:8787, HTTP 200, SCHEDULER default 1, scheduler thread alive), recorder.run --loop, kalshi_refresh_loop, ops watchdog, dabble_1q_capture, capture_game_lines all running. ensure_running.sh no-op.
- Nov 9 PT slate (12 games): line_snapshot T-6h 15,768 / T-2h 18,526 / T-60m 18,960 / T-15m 19,898 / T-3m 15,737. T-3m captured for 9/12 games (misses BUF@MIN, SA@PHX, PHI@VAN) — big improvement vs 1/14 on Nov 5. Rows still accruing this morning (11.5k line rows since 4 AM PT).
- Nov 6: all slots present except T-3m (11/12 missing). Nov 7: only early T-6h/T-2h (box froze 08:16 PT). Nov 8: zero captures (freeze). No backfill attempted.
- Errors (Nov 9): DraftKings intentional "blocked source"; RotoWire lineup "no matched published starters"/date mismatch; one FanDuel news TLS timeout. Same known set as prior days.
- NEW: probability registry honest-selected-20261105-v3 expired 2026-11-06 16:00 PT (valid_until). Since then top_lists rejects every All100 row ("registry_expired_or_evaluation_not_started"), so no All100 v1 lists froze for Nov 8/9/10. Props50/Unders/Alt50 v1 remain empty (long-standing Dabble strike/eligibility gates). Renewal needs a new registry publication (previously Codex research); not done by this run.

## Grading
- Scheduler iteration ran 8:19 AM PT (models/iterate.py inside app): graded pending picks/forecasts/lists. This run added 4 extra supported app grades (4W), 0 Kalshi exact-contract settlements (56 unresolved, no saved settlement), 0 new frozen-list grades on explicit `python3 -m daily_top50 --grade`.
- App picks, unique contracts by PT slate: Nov 6 1637W/1490L (52.4%), 334 pending, 103 void; Nov 7 395W/320L (55.2%); Nov 8 10W/19L (freeze, 30 rows); Nov 9 1582W/1309L (54.7%), 403 pending. Nov 6–9 total 3,624W/3,138L (53.6%). By venue: Dabble 56.5%, Kalshi 48.2%, Underdog 79.7% (paper gap-scan), Bovada 50.7%.
- Finished-event unresolved app rows overall: 8,157 (NBA 5,426 / NHL 1,599 / NFL 1,132) — unsupported stats/participation; never inferred.
- Closes: 16 of 1,794 graded Nov 6–9 forecasts got captured same-line closes; 1,778 unavailable (freeze gap). Pick-level closes refreshed by pick_tracking.
- Frozen v1: Nov 6 All100 NBA 71–16 (3 pending), NHL 19–11; Nov 7 All100 NBA 59–9 (2 pending), NHL 18–11 (1 pending). No v1 lists for Nov 8; Nov 9 only empty Props50/Unders/Alt50.
- Real bets: no Kalshi fills Nov 6–9 (Nov 6 today-only batch blocked by gates, $0; Nov 9 one-off for Nov 10 blocked, 0 fills, $0). Dabble: Nov 6 delivered16 4W/12L (loss); offered White/RJ variant 5/16 (not placed); relook16 unresolved (candidate, badges pending). Dollar P&L unknown (no stake/payout receipt).

## Post-mortem (postmortem_2026-11-0{6,7,8,9}.md, dabble_postmortem_2026-11-10.md)
- Confident pregame 80%+: Nov 6 70W/11L (causes: minutes/TOI 9, noise 1, model bias 1); Nov 7 2W/0L; Nov 8 none; Nov 9 45W/10L (minutes/TOI 7, noise 3 — Shead x3 36 min vs 22.6 prior, Battle, Kalkbrenner, G. Allen x2). Frozen v1 80%+: Nov 6 40W/5L, Nov 7 13W/3L.
- Systematic check of the minutes/TOI pattern: across all confident NBA 80%+ pregame since Oct 28, Unders by prior expected minutes: <20 min 88.7% (N=62), 20–26 min 79.7% (N=118, raw pred 88.7%, calibrated 78.8%), 26+ 88.5% (N=252). The 20–26 band is overconfident in raw Model % but the calibrator already corrects it; no separate code fix justified.
- Dabble Nov 6 slip: 11 of 15 NBA Less legs lost on a slate where all app Dabble NBA unders hit 57.8% (vs 63% norm) — slip-level noise plus same-game stacking (4 legs BOS@CHA). Assists Less hit hardest. Less board/Kalshi stacks: no frozen Less rows and no real Kalshi stacks in window.
- Cross-slate clue: NBA Dabble Unders beat raw model by ~+4.5pp on most nights; Overs lag ~−2pp (consistent with the under|nba Platt term).

## Model / calibrator
- Base model: v3 retained (candidate failed significance gate: mean diff −0.00006, 95% upper +0.00035, 56 games, 5 slate dates). 50,252 leg-day outcomes, 11,763 eval legs; blended hit 54.40% vs predicted 53.99%; LL 0.6726. No promotion/rollback.
- fit_cal_blend.py: cal_blend_v1-refit-2026-11-10, 16,918 rows, live=FALSE. 13/14 forward nights beat raw; Nov 8 holdout (8 rows, 6 events, freeze artifact) failed (LL raw 0.656 vs cal 0.724). Pooled forward vs raw LL −0.0197 (CI −0.0259 to −0.0134); vs real market +0.0023 (CI −0.0021 to +0.0067). Strict gate kept unchanged → app Calibrated % now equals raw Model % until a refit passes every night. Registered in registry.json/CHANGELOG.
- Signal clues: 14 eligible / 14 evaluated; "blowout via spread" NBA points/rebounds/assists/threes are diagnostic BH survivors (4 date clusters, low confidence, synthetic −110 comparison) — same as Nov 6; not deployed.
- Labs: R14 NOT_GO, no FDR survivors, flags OFF. Paper angles: nfl_resid / nhl_sog_early / pinnacle_vs_dabble stopped (clear failure); nhl_sog_b2b_under collecting (N=65). No new edge.

## CLV (real captured same-line closes)
All N=22,022 / 223 games, −0.80pp (CI −0.91 to −0.71). NBA −0.68pp, NHL −1.16pp, NFL −0.33pp. Lean ≥0.10 cohort N=1,488: −0.25pp (CI −0.62 to +0.06). No positive CLV.

## Reliability (model_calibration.{md,json}, model-source only)
34,018 rows (forecasts 15,567 / lists 1,335 / pick_log 17,028 / real_kalshi 88). pick_log NBA 80–90: N=424, pred 84.8%, hit 75.9%; priced N=353 hit 74.2%, Wilson lower 69.4% vs BE 61.4% → passes the stated test. BUT by venue: Underdog paper gap-scan rebounds-unders (all flagged dist:artifact, interpolated Pinnacle fair) N=144 hit 87.5% vs BE 53.2%; Kalshi N=89 87.6% vs BE 86.7% (no edge); Dabble N=120 48.3% vs BE 52.6% (below BE). Excluding the Underdog artifact rows the bucket is below break-even. pick_log NBA 90–95: priced N=149 (below 200), hit 91.3%, lower 85.6% vs BE 63.3% (same Underdog-heavy mix).

## NOTABLE
- (a) Technically YES / substantively NO — see reliability. Not executable evidence.
- (b) NO.
- (c) YES — (1) expired probability registry blocks All100 lists since Nov 6 4 PM PT; (2) calibrated blend went offline under the strict every-night rule because of the 8-row Nov 8 freeze night.
