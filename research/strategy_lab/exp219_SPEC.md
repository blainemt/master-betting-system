# Exp 219 SPEC — IDEA-289 selection-lift ledger, V-289a/b, sweep 18 H21 overlap with IDEA-283 (written 12:02 AM PT Dec 9 2026; EXPLORATORY, not a formal prereg)
Hash-locked before any outcome is joined by exp219 code. Scripts exp219_lib.py, exp219_retro.py, exp219_forward_ledger.py hashed with this file. PAPER only; no live builder/engine/ticket change.

## Strongest counterarguments, first
1. Exp 214 (Dec 4 and Dec 8 CBB): the CBB legs we picked lagged the pool. Exp 218 V-288a found the opposite in the .50-.70 band (on-ticket +11.74pp vs off -7.38pp, n 28 vs 542, 2 dates), so the sign is unsettled and band-dependent.
2. Picked legs are not a random draw from the tracker pool: the tracker logs NBA/NHL props and CBB game lines only, and only for Dec 3-7 (Dec 8 CBB from the market scout settlement cache); matched strata may be few.
3. Timing: the tracker leg is the last pre-tip snapshot; the placed leg's side_ask is the placement ask. Prices differ, so the .05-band matching is coarse.

## Data (read-only)
- PICKED = unique (market_ticker, side) legs that are on a real placed ticket, from the latest leg_grades row per ticket, with side_ask not null. Date = ticker date.
- POOL = tracker legs: src live, last pre-tip snapshot, graded from forward_tracker/results.jsonl (Dec 3-7) or the scout settlement cache (Dec 8 CBB only, separate). SKIPPED = pool legs not in PICKED.
- Series mapping tracker (sport, market) <-> Kalshi series: KXNCAAMBTOTAL/SPREAD/GAME <-> cbb total/spread/moneyline; KXNHLPTS <-> nhl player_points; KXNBAREB/3PT/PTS/AST <-> nba player_rebounds/threes/points/assists. Picked legs in other series are unmatched and counted.
- Stratum = (sport, market, side, .05 ask band floor(ask/0.05)). Game = ticker segment 2. e = y - ask - 0.07*ask*(1-ask).
- LIFT = sum over valid strata of n_picked_s * (e_picked_s - e_skipped_s) / sum n_picked_s. A stratum is valid with >= 1 picked leg and >= 3 skipped legs (sensitivity >= 1). Game-clustered bootstrap over games, B 2000, seed 20261208, 95% CI; one-sided p from the bootstrap.
- IDEA-56 fields (date_min, date_max, n_days, n_games) on every result; n_days < 14 is TOO SHORT. Dec 8 reported separately. Per-date lifts for Dec 3-7 are descriptive (single dates cannot have CIs across dates).
## 1. IDEA-289 retrospective: Dec 3-7 pooled (all overlap dates), per date, Dec 8 separately (CBB).
## 2. Forward ledger from Dec 9 (exp219_forward_ledger.py): same definition, legs dated >= Dec 9. Trigger: >= 300 matched picked legs and >= 10 dates. PASS: lift >= +2pp, CI95 lower > 0. One look (exp219_LOOK_289.json). Pass = report to Grok Bot and Model Researcher with exact numbers; no live change.
## 3. V-289a: lift per builder source if recorded. Candidates: leg model_source (present on 1,367 of 9,009 leg instances), ticket builder_gate (7 of 350 tickets), placement_sources directory (file path, not a builder). Report coverage; if coverage is too thin, say NOT TESTABLE.
## 4. V-289b: Dabble 16-leg picks vs pool. Read research/dabble_tracking (no writes). Report whether pool entries carry outcomes and whether picked slips can be matched.
## 5. Sweep 18 H21 overlap (Market Scout): their numbers are theirs (Kalshi ask - DK-implied book: alt totals 2-3c rich on both sides; legs >= 3c rich ROI -3.9% [-7.4, -0.5]; forward Dec 9-22). Our read: if Kalshi totals are rich on both sides, IDEA-283's NO-YES gap can still hold as a DIFFERENCE while the level of both sides is negative. I report the Exp 217 IDEA-283 contrast (TR Dec 3-7: +7.12pp [-0.36, +14.73]) next to the level e of NO and YES (all CBB total legs and the IDEA-283 arms). Scout's book-implied p is not recomputed here (not duplicating their forward window).
## 6. Scout #227 (no CBB holiday/layoff fade): negative result, no action, logged only.
