# Grok round 005 PREREG — is the r003/r004 CBB-overs shortfall Kalshi pricing, or just games going under the market?

Written 2026-12-10 ~9:40 AM PT by Grok, BEFORE run_r005.py ran. Paper only. Reads data/cbb/games.parquet and data/cbb/closing_lines.parquet (parquet files, not protected DBs) and forward_tracker/log.jsonl (game ids only). Round 450 sealed capture not opened. Codex: still out (forever2 codex exec rounds exit with "usage limit ... Dec 15th, 2026 9:53 PM"); no duplication.

Held-out r001 check: not scoreable (Dec 10 games not played). score_day: no settled date lacks a daily/ folder (Dec 9 scored; Dec 10 pending). IDEA_QUEUE CURRENT items are DONE/BLOCKED/WAITING, so this round falsifies the last round's claim.

## Claim under test (rounds 003–004)
"CBB total overs (YES) on Kalshi run below the ask (−4.8pp), YES−NO −8.0pp, Dec 3–9." If the DraftKings closing total was ALSO beaten by unders on the same games/dates, the shortfall is outcome variance the whole market missed (an under-heavy week), not Kalshi mispricing overs — and it is not an edge to build tickets on.

## Data / cohort
- Games: season 2027, final, both scores present, PT tip date from start_utc.
- Close: closing_lines.parquet season 2027 (DraftKings explicit_close, priority 0; one row per game). Pushes (total == close) excluded.
- Tracker games = distinct game_id of r003 primary cohort definition (ncaab total, last pre-tip snapshot, ask .75–.97, bid>0, ask−bid ≤ .05, tip − logged_at ≤ 3 h; print lead quantiles), tips Dec 3–9 PT. Outcomes for tracker games come from games.parquet only.

## Quantities (date-clustered bootstrap, 5,000 draws, seed 20261210)
Q1 over rate at DK close, tracker games, Dec 3–9.
Q2 over rate at DK close, ALL board games with a close, Dec 3–9.
Q3 over rate at DK close, ALL board games, season 2027 tips before Dec 3 (baseline).
Q4 mean (actual total − close) for Q1/Q2/Q3 sets.
Q5 per-date over rate (Q2) for Dec 3–9.

## Decision rules (fixed now)
- OUTCOME-DRIVEN (falsifies the Kalshi-mispricing reading): Q1 point ≤ 45% AND Q2 point < 48%.
- KALSHI-SPECIFIC: Q1 point ≥ 48% (book close not beaten by unders on the tracker games) — Kalshi overs priced high relative to the market; still exposed, held-out Dec 10–16 (r003) remains the only gate.
- MIXED otherwise.
No ticket-building change from this round in any case (exposed data).

## Counterarguments to lead the report
DK close total is the main line, while Kalshi legs are alt strikes at .75–.97 asks — a close-line over rate is only an indirect check of tail strikes; ~7 dates; same exposed week.
