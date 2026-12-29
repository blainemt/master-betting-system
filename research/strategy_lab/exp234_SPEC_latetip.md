# Exp 234 SPEC (full spec written 8:08 AM PT Dec 9 2026; number claimed by stub): IDEA-306 scout #243 late tips on the Oct 21 - Dec 2 ladder snapshots
Number note: the brief said 233; 232 was already taken by the scout237 run, so placed-leg veto = 233 and late tips = 234. Paper only. Script exp234_latetip.py (score). Outputs exp234_latetip_results.json/.md. Hash-locked in exp234_SHA256.txt BEFORE scoring.
## Scout #243 definition (research/web_scout/scout243_tip_hour.py, read only)
Near-tip legs: last tracker row per (ticker, side) with 0 < lead <= 3h; keep sides with 0 < bid < ask < 1 and mid = (bid+ask)/2 >= 0.75; tip windows by ET tip hour (ET = UTC-5): before 7pm, 7-9pm, 9-10:30pm, 10:30pm+. Scout output (Dec 3-9 tracker): hit-mid before 7pm +0.2pp, 7-9pm +0.5, 9-10:30pm +1.9 (n 928, 42 games), 10:30pm+ n 26.
## Data
exp229_data/neartip_snapshots.json (Exp 229 extract of data/snapshots.db kalshi_ladder_snapshot, read-only, last snapshot 0<lead<=3h, start_utc in [2026-10-21, 2026-12-03T00:00Z), NBA/NHL/NFL ladders, no CBB) and outcomes from exp229_data/event_results.jsonl (Kalshi public GET cache; result yes/no only; scalar/other excluded). No DB access needed. Snapshots are ticker-level with yes and no bid/ask; each side with mid >= .75 is a leg (at most one side per ticker qualifies).
Date = PT date of start_utc. Game = ticker segment 2.
## Metrics
e at ask after fee = y - a - 0.07a(1-a) (cents); hit-mid (pp) for comparison with the scout. Game- and date-clustered bootstrap 2000, seed 20261209. Per window (4 scout buckets), per league, and LATE = tip >= 9pm ET (9-10:30 plus 10:30+) vs EARLY = tip < 9pm ET.
## Kill rule (pre-stated)
KILLED if the late-window e point estimate <= 0. Primary late window = tip >= 9pm ET; scout bucket 9-10:30pm ET reported with the same rule. Otherwise NOT KILLED, lead only, needs forward. Nothing is promoted.
## m
Starts 3,855 (3,843 + Exp 233's 12 in-sample cells). Cells counted by registry.
## Counterarguments stated before running
No CBB in this slice (the scout sample was mostly CBB); ladders: many rungs of one player per game; recorder cadence differs; late-night tips are mostly West-Coast games with different sports mix.
