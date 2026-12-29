# Daily grading report — Nov 13, 2026 (Nov 12 PT slate, incl. NFL TNF WAS@NYG)

Run by Grok Bot on the box, 8:17–8:45 AM PT. No Codex, no orders/RFQs/messages. Backup data/master.db.bak-20261113-midloop (sqlite online backup taken after the extended-grading stage, which only appended grades; Nov 12 pre-loop backup kept). Frozen forecasts (30,619 rows), v1 lists (196) and 189 real-bet/slip files verified unchanged (audit_2026-11-13.json).

## Services / feeds
- App :8787 HTTP 200 (SCHEDULER defaults to 1, env unset); recorder, watchdog, dabble_1q, game-lines capture running since Nov 10. No restart.
- Nov 12 PT slate: 16 games (4 NBA, 11 NHL, 1 NFL), all final. Slate-window rows: line_snapshot 153,770, kalshi ladder 213,155, injury 7,639, lineup 2,718, event 54, goalie 66.
- Pregame line rows by slot: T-6h 15,227 / T-2h 17,618 / T-60m 19,236 / T-15m 19,218 / T-3m 2,868. T-3m missed 13/16 games (only DET@FLA, WAS@NYG, NYI@LAK); recurring scheduler gap.
- Failing feeds (25 errors): DraftKings blocked by policy (all leagues/slots); RotoWire NBA lineups "no matched published starters"/"date mismatch" (10 news runs); one Pinnacle NHL TLS timeout. App log: one Nov 12 NHL pregame-freeze tick hit "database is locked" (other NHL slots froze 100% verified); intermittent Kalshi/ESPN timeouts.
- Leftover worker: research/overnight_nov3/megaparlay_round_56/followup.py (pid 2911327, since Nov 10) still running; not touched.

## Grading
- Extended grading appended 4,584 supported app grades (2,597 W / 1,891 L / 96 void) across finished events; 13,017 unresolved reviewed (unsupported markets / no box stat). Frozen top50: 0 legs (no frozen v1 lists; registry expired Nov 6). Pending Kalshi: 0 changes. Forecast closes: 0 of 2,373 fillable.
- App pick_log Nov 12 slate, binary with model_prob (3,139 rows): hit 55.7% vs model 56.7% (market 55.3%). Dabble NHL 57.2%/57.8% (1,647), Dabble NBA 56.2%/55.9% (1,247), Dabble NFL 33.3%/52.1% (129, TNF), Kalshi NBA 37.9%/36.4% (29), Kalshi NFL 43.8%/51.6% (16). Buckets: 70-80 62.9% vs 72.5% (229); 80-90 44.1% vs 83.4% (34); 90+ 94.1% vs 92.2% (17). 577 rows ungraded.
- Kalshi: the 3 real Nov 12 tickets all lost; already post-mortemed in 903ff67d/11a10062 (not duplicated). Tracking vs new rules in rules_track/.
- Dabble: delivered 16 (Nov 12) 12/16: misses Spence, Protas, Forsling less 0.5 pts (noise, each got 1 pt), Grayson Allen less 3.5 reb (minutes 34 vs 26.5). Normal more/less cumulative less 58.9% (n 355).

## Post-mortem (Nov 12) — confident pregame 80%+
33 picks: 24W / 8L / 1 ungraded (Schmaltz SOG). Misses (Model / Cal / Book / actual / cause):
- J.J. McCarthy U210.5 pass yds 81/57/51, 293, model bias (gap 31)
- Stefon Diggs U4.5 rec 86/56/58, 6, model bias
- Malachi Fields U2.5 rec 82/55/60, 3, model bias
- Isaiah Likely U4.5 rec 82/56/52, 9, model bias
- Coby White U21.5 PRA 82/60/51, 27, model bias
- RJ Barrett U9.5 reb 90/89/89, 14, noise
- Jaden McDaniels U8.5 reb 86/87/87, 9, noise
- Christian Anderson U1.5 threes 81/75/—, 3, minutes (18 vs 12.4)
Systematic cause: all 5 "model bias" misses had model ≥22 pts over the book. Cumulative pick_log (Oct 1–Nov 12, model ≥80% props, dedup by contract): gap<8 n=353 hit 89.8% (model 88.3%, mkt 88.0%); gap 8–15 n=54 75.9%; gap≥15 n=242 54.1% vs model 85.1% vs mkt 57.6%. Holds in every period (Oct, Nov1-5, Nov6-11, Nov12: gap≥8 hit 56/58/70/58% vs model ~85%). The calibrated blend already pulls these to ~56%; the raw model % is what misleads. See rules_track/gap_confident.json.

## Model / calibration
- iterate.py (scheduler + pipeline 8:27 AM): candidate failed gate (mean diff -0.00018, 95% upper +0.00030, 67 games, 6 dates); v3 kept, no rollback.
- cal_blend_v1-refit-2026-11-13 (20,737 rows): Nov 12 holdout passes (LL 0.6877→0.6732, beats market 0.6757), but Nov 11 still fails (gate needs every night N≥30) → live=False. Pooled vs raw -0.0169 [-0.0224,-0.0116]; vs real market +0.0010 [-0.0024,+0.0045].
- Reliability (model-only, 44,199 legs). Forecast NBA 80-90 85.8% vs 84.5% (583), NBA 95+ 81.4% vs 98.0% (274, overconfident), NHL 80-90 82.2% vs 84.6% (867). pick_log NBA 80-90 78.3% vs 84.9% (502, overconfident), NHL 80-90 57.4% vs 83.4% (122), NFL 80-90 64.4% vs 83.9% (73). Alt lines (lists/Kalshi): hit ≥ model but below price BE (no edge).
- Tail calibration (forecast_tailcal_2026-11-13): walk-forward Platt on NBA *_v2 forecasts improves OOS LL −0.03 to −0.09 (95+ raw bucket hit 57–87% vs 98% pred). Not deployed: frozen forecasts untouched, and the cal blend (the live calibrator path) already covers this; no base-model version change since nothing beats v3 on real lines.
- CLV: n 27,275 mean −0.85pp [−0.94, −0.77], 27% positive; NBA −0.73, NHL −1.18, NFL −0.36. Lean slope +0.023 [+0.008, +0.036].
- Labs: r14 no go/FDR; 18 snapshot clues evaluated, 4 diagnostic BH survivors (NBA "blowout via spread" ×4, lift vs internal baseline only, not vs real prices), low confidence, not promoted. Paper angles: nfl_resid, nhl_sog_early, pinnacle_vs_dabble stopped (clear failure); nhl_sog_b2b_under collecting (n 90, CLV win 58% [47,69], ROI CI crosses 0).

## Pre-registered tests
- Nov 12 tests were graded last night (4fd59f49: all null/FAIL) and ticket rules OOS (fe194743). H-GAP/H-JOINT/H-CEIL start Nov 13+; H_role awaits Nov 13 finals. Nothing else due.
- Descriptive Nov 12 ticket tracking (rules_track/nov12_tickets_vs_rules.json): tickets were built before the rules; 44 of 51 legs were under 75%; Kalshi-ask joint chances 0.83%/0.38%/0.13% (expected wins 0.013), so 0/3 is as priced.

## Rule change
- Extend the Kalshi gap drop (model ≥ market + 8 pts) to every slip/list leg (Dabble included, using the book no-vig as the market), and never call a pick "confident 80%+" on raw model % when model − book ≥ 8 pts; use the calibrated % instead. Why: gap≥8 legs at model 80%+ hit 56% (n=296), at the market price, in every period; gap<8 hit 90% as predicted. App code not changed (running app untouched); applied as a slip-building rule.

## NOTABLE
- (a) NO. pick_log NBA 80-90 (N=502, LB 74.5% > BE 60.6%) is NOT calibrated (78.3% vs 84.9% predicted, CI upper 81.7%) and is a venue mix (Underdog/Kalshi receipts). Forecast NBA 80-90 is calibrated but only 151 rows priced.
- (b) NO. CLV significantly negative; no OOS edge vs real lines; clue survivors are baseline-relative.
- (c) YES, minor: registry honest-selected expired Nov 6 (no frozen v1 lists → best20/Less-board grading n=0); T-3m capture missed 13/16 games; DraftKings blocked; RotoWire NBA lineups failing.
