# Grok round 007 PREREG — falsification of round 006's "no broad Kalshi YES premium" on NBA player props

Written 2026-12-10 ~5:30 PM PT by Grok, BEFORE run_r007.py ran (no outcomes opened for this cohort in this round). Paper only. Reads research/forward_tracker/log.jsonl, results.jsonl, grok_dec09_scoring/dec09_results.json and Kalshi public market results (read-only). No protected DBs; round 450 sealed capture not opened. Codex out until Dec 15 9:53 PM PT; no duplication.

Held-out r001 check: NOT scoreable — Dec 10 tips run 1 PM–7 PM+ PT (last bucket 19:00 PT) and it is 5:30 PM PT, so Dec 10 is not finalized; last finalized date is Dec 9. r003 CBB-overs held-out (Dec 10–16): not scoreable. score_day: daily/2026-12-09 exists; no newer settled date. IDEA_QUEUE CURRENT/P items are DONE/BLOCKED/WAITING (CURRENT 19 DONE; CURRENT 9/10 WAITING; P1–P6 BLOCKED), so this round falsifies a claim from round 006's REPORT.

## Claim under test (round 006)
"There is no general Kalshi YES premium" — r006 found none on CBB spreads and attributed the r003 CBB-overs shortfall to an under-heavy week. A YES-taker premium (YES priced rich vs NO at equal ask) is a venue-level effect, so if it exists it should show in a different sport/market family. NBA player props (YES = player reaches the threshold, NO = does not) are independent of a CBB scoring week, so they are a clean out-of-family check.

## Cohort (same filters as r003/r006)
nba player_points, player_rebounds, player_assists, player_threes; last pre-tip snapshot per leg; tips Dec 3–9 PT; ask .75–.97; bid > 0; ask − bid ≤ .05; tip − logged_at ≤ 3 h (lead quantiles and stale count printed first per family). Finalized yes/no only.

## Quantities (game-clustered bootstrap 5,000 draws, seed 20261210; date-clustered CI 2,000)
Pooled across the 4 markets (decisive): Q1 YES hit−ask; Q2 NO hit−ask; Q3 D = Q1−Q2; Q4 leave-one-date-out D; Q5 D vs mid. Secondary: same per market (Holm across 4 markets on the game-CI, reported descriptively), and the stale >3 h D.

## Decision rules (fixed now)
- FALSIFIED (a broad YES premium exists): pooled D game-CI upper < 0 AND ≥ 5 of 7 LODO D < 0.
- SURVIVES: pooled D point ≥ −1.0pp.
- MIXED otherwise.
Exposed data in every case → no ticket-building change and no promotion. If FALSIFIED, freeze the identical rule (script unchanged, --from 2026-12-10 --to 2026-12-16) as a held-out alongside r003.

## Look accounting (CURRENT 17)
Dec 3–9 NBA props were part of round 002's pooled ask-band look (not split by side) and daily/2026-12-09's descriptive table. This is the first YES-vs-NO look on this sample → look 1 of ≤3 for the split.

## Counterarguments to lead the report
NBA prop YES legs are low alt thresholds (overs), NO legs are high-threshold unders — a different selection than CBB; tracker leg selection is not random; only 7 dates; minutes/blowout risk hits YES overs asymmetrically (a real-world effect, not a pricing premium).
