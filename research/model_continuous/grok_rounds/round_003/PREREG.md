# Grok round 003 PREREG — do CBB total OVERS (YES) really run below the ask? (falsification of round 002's "soft family" claim)

Written 2026-12-10 ~1:27 AM PT by Grok, BEFORE run_r003.py ran on any data. Paper only. No DB access. Round 450 sealed capture not opened.

## Claim under test (round 002 interpretation)
"The shortfall Blaine's losing tickets show is mostly legs from the soft families (CBB total overs −3.5 to −4.3 points)." Round 002 saw CBB total YES −3.5pp [−7.5, 0.0] at ask .90–.95 only. This round checks it across the ask range tickets actually use and against the opposite side.

## Cohort (print tip − logged_at first)
research/forward_tracker/log.jsonl, last snapshot strictly before tip per leg; sport ncaab, market total; ask 0.75–0.97; bid present; ask − bid ≤ 0.05 (tight book). Results: forward_tracker/results.jsonl (cache) plus grok_dec09_scoring/dec09_results.json; any leg still missing → Kalshi public API (finalized yes/no only). Void/scalar dropped. Cohort lead (tip − logged_at) is printed; legs with lead > 3 h are reported separately and excluded from the primary set (round 001 lesson).

## Exposed window: tip dates 2026-12-03 .. 2026-12-09 PT
Partly EXPOSED (round 002 already saw the .90–.95 slice). exposed_n only.
## Held-out window (frozen NOW): tip dates 2026-12-10 .. 2026-12-16 PT, scored by a later round with the same script (--from/--to), no changes.

## Quantities (game-clustered bootstrap over (date, game), 5,000 draws, seed 20261210)
Q1: mean(y − ask) for YES (overs) and NO (unders), primary set.
Q2: difference D = mean(y−ask | YES) − mean(y−ask | NO), bootstrap CI.
Q3: same by ask band (.75–.85, .85–.90, .90–.95, .95–.97) and by date, descriptive only.
Q4: mean(y − mid) for YES (spread check, as in round 002).

## Decision rules
- Exposed: claim SURVIVES if Q1 YES CI is entirely below 0 AND Q2 CI entirely below 0; WEAK if only point estimates are negative; FALSIFIED if Q1 YES CI includes 0 and point estimate ≥ −1pp.
- Held-out (Dec 10–16, need ≥ 5 dates with ≥ 100 YES legs total): pass = Q1 YES CI entirely below 0. Only a held-out pass can be cited to change ticket building (e.g. down-weighting CBB overs). No production change this round.

## Counterarguments to lead the report
Exposed; 7 dates; tracker rows are a selected universe; last snapshot ≠ placement quote; over/under on the same game are near-mirrors (YES and NO of one strike are not independent; different strikes of one game are correlated) so game clustering is essential; a few high-scoring nights can drive the whole result.
