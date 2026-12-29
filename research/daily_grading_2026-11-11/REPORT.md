# Daily grading report — Nov 11, 2026 (Nov 10 PT slate)

Run by Grok Bot on the box, 8:13–8:55 AM PT. No Codex. No orders/RFQs/real-money actions. Frozen forecasts (24,539 rows), v1 lists (187) and 169 real-bet/slip files verified unchanged by streaming hash (audit_2026-11-11.json preserved=True). Backup: /workspace/backups/master-betting/master.db.bak-20261111-preloop (VACUUM INTO, quick_check ok).

## Services / feeds
- ensure_running.sh no-op; app :8787 HTTP 200 with scheduler; recorder, kalshi refresh loop, watchdog, dabble_1q_capture, capture_game_lines, stall watchdog all up. Disk 41 GB free (before backup).
- Scheduler iterate ran 8:22 AM PT (no lock error today; an older Nov 10 "database is locked" tick traceback remains in app.log).
- Nov 10 snapshots (13 games): T-6h 15,748 / T-2h 18,260 / T-60m 17,159 / T-15m 18,962 / T-3m 12,741 line rows. All slots for all games except T-3m missed on 3 late West games (LAC@PHX, MIA@UTA, OKC@POR). Errors = known set: DraftKings blocked source, RotoWire lineup/skater matching + date mismatch, one Kalshi TLS timeout, Bovada/Dabble "no matched contracts" (1-2).
- Forecast close capture: only 2 of 1,876 Nov 9–10 graded forecasts got a paired same-strike real-book close (strike mismatch; not synthesized). Open item.
- NHL pregame=1 after-tip quotes (audit 21f30406): 1,084 Kalshi + 6 DraftKings NHL rows. Verified excluded from every close/CLV path used here (latest_captures drops Kalshi and any quote fetched_at >= start; CLV/blend/reliability require shown_at < start). quotes table not edited.

## Grading
- App picks Nov 10, unique pregame contracts: 1,484W/1,253L = 54.2% (284 pending) vs mean model 56.5% / market no-vig 57.1%. NBA 52.6% (model 55.9%, mkt 54.7%), NHL 58.2% (model 57.9%, mkt 61.5%). Dabble 56.9% (model 56.5%), Kalshi 49.4%, Underdog 69.2%.
- 0 extra supported grades, 0 Kalshi exact settlements (57 unresolved), daily_top50 --grade 0 new legs: Nov 10 v1 lists are all empty (Props50/Alt50/Unders gates; All100 blocked by expired registry since Nov 6).
- Real Kalshi Nov 10: 6 tickets, 0/6, −$5.91 (reused overnight forensics 7f628864, not redone).
- Dabble: FIX — grader used a stale Nov 3 pick_log/event snapshot, so newer-schema slips without event_id stayed unresolved. Fresh per-run snapshot now: Nov 6 relook16 8/16 L; Nov 10 all 5 slips lost: delivered16 13/16, replace_stutzle_roslovic 15/16 (unplaceable per notes), rebuild_1539 10/16 (the one offered after), alt12 9/12, highp6 5/6. Unique Nov 10 Dabble legs 29W/11L (72.5%) vs ~61% market fair.

## Post-mortem (postmortem_2026-11-10.md, dabble_postmortem_2026-11-11.md)
- Confident pregame 80%+: 56W/3L/2 null. Misses: Isaiah Collier PRA under 18.5/20.5 (24 min vs 15.6 prior — minutes), Neal Pionk SOG u3.5 (noise).
- Dabble misses: mostly noise; Desmond Bane/Derrick White minutes. Structural: VJ Edgecombe Less 3.5 AST (model 54%, market 62%, actual 5) was reused in 4 of 5 slips; Jaquez Less 1.5 threes in 2. Same "shared leg" failure as the Kalshi trio. Recommendation (not applied, builder rule): no leg reuse across same-night slips/tickets and drop legs where model and market disagree by ≥8–10pp either direction.
- Kalshi stacks (from 7f628864): evening trio shared 3 busted legs; legs where model beat market by ≥10pp hit 50% (n=34).
- Less board / Best20 / frozen v1: none for Nov 10.

## Model / calibrator
- Base v3 kept (gate failed: diff −0.00019, upper +0.00015, 59 games/5 dates). 54,281 leg-day outcomes.
- cal_blend_v1-refit-2026-11-11: 18,067 rows, live=True; every forward night N≥30 beats raw (Nov 10 LL 0.6547→0.6487). vs real market +0.0014 (CI −0.0026..+0.0058): not better than market.
- New diagnostic: walk-forward Platt on frozen NBA *_v2 forecasts — slopes 0.05 (points_v2), 0.07 (rebounds_v2), 0.44 (assists_v2), 0.53 (threes_v2); OOS LL gains −0.076 / −0.060 / −0.038 (naive CIs exclude 0). Their 95+ bucket: N=200 cumulative forecasts nba, pred 98.0% vs hit 82.5%; points_v2 95+ hit 61%, rebounds_v2 57%. Not deployed (frozen research forecasts; would need real-line gate). v1 NBA and NHL models are fine.
- Signal clues: none promoted. Labs R14 NOT_GO; paper angles still collecting.

## CLV (real same-line closes)
All N=23,656/236 games −0.82pp (CI −0.93..−0.73). NBA −0.70, NHL −1.18, NFL −0.33. Lean≥0.10 −0.27pp (CI −0.63..+0.03). No positive CLV.

## Reliability (model_calibration.{md,json})
37,068 model-source rows. Notability cell: pick_log NBA 80–90 N=448, pred 84.9%, hit 77.2%, priced N=367 Wilson lower 70.5% > BE 61.3%. By venue: Underdog paper gap-scan rebounds (artifact-flagged) 88.9% vs BE 53%; ex-Underdog N=212 hit 65.6% (58.9–71.6%) vs BE 67.2% (below); Kalshi 88.0% vs BE 86.3%; Dabble 48.3% vs BE 52.6%.

## NOTABLE
- (a) Technically YES / substantively NO (Underdog artifact rows).
- (b) NO.
- (c) YES, unchanged from yesterday: expired probability registry (since Nov 6 4 PM PT) keeps All100/v1 lists empty, which needs a registry re-publication decision. New minor items: forecast close capture 2/1,876; NBA *_v2 forecasters badly overconfident.
