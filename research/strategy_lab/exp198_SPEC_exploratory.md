# Exp 198 SPEC (exploratory, hash-locked BEFORE any run): IDEA-260 do misses cluster by game? + per-game-cap what-if
Claimed Fri Dec 4 2026 ~11:09 AM PT (box clock; real time in exp198_SHA256_spec.txt). Paper only. TEST ONLY. m stays 333 structural (exploratory).

## Standing-order conflict, stated plainly
BLAINE_STANDING_ORDERS Rule 7 (update): "Any leg count, many legs, no per-game cap". The per-game cap what-if below CONFLICTS with that order. It is a hypothetical test on the existing Dec 1-3 tickets, run on the box only. The live builder, tickets and daily_plan are NOT touched and nothing is placed or changed. Nothing is admitted.

## Pre-seen disclosure
Before this spec I looked only at counts: 54 graded tickets (Exp 197 join), 808 unique (ticker, side) legs, 84 games, series mix (NBA PTS/AST/REB/3PT 419 legs, NHL PTS 183, CBB TOTAL/SPREAD/GAME 206), no y conflicts across tickets, 54 legs with differing cal across tickets. No overdispersion or what-if number had been computed.

## Data (read-only; no network, no DB, no recursive grep of data/)
- Reuse exp197_lib.load() (SHA in exp197_SHA256.txt): receipts (data/real_bets/*.json) joined to missed_legs_final_regrade rows in data/real_kalshi_combos.jsonl. Voided legs excluded. Hit y: 0 if the (ticker, side) is in missed_legs_final else 1.
- PRIMARY population: UNIQUE legs (ticker, side) across all 54 graded multi-leg tickets, game dates Dec 1-3. q_i = 1 - cal_i where cal_i = mean of the receipt cal (cal_use else cal_p) over the tickets that carry the leg. Miss m_i = 1 - y_i.
- Game cluster = the ticker's event token (second '-' part, e.g. 26DEC03NYIPHI), so props and lines of one game share a key.
- Sport from the series prefix: KXNBA* = NBA, KXNHL* = NHL, KXNCAAMB* = CBB. Type: PROP = player series (PTS, AST, REB, 3PT); LINE = TOTAL, SPREAD, GAME. In this data props vs lines is perfectly confounded with sport (NBA/NHL are all props, CBB all lines); I say so and report it as such.
- SECONDARY (descriptive, never counts toward the bar): chalk_capture settled legs (exp194_lib.load_legs, ask >= .90, binary, game dates with every captured ticker settled). Chalk rows carry NO cal p, so q = 1 - market mid ((ask+bid)/2), NOT cal p; it is a market-price expectation test on a different population, used only to get more games and a props-vs-lines split inside the same sport. Read-only; chalk_capture data is not committed.

## Statistics
Per game g: K_g = sum of misses, E_g = sum q, V_g = sum q(1-q).
- R = sum_g (K_g - E_g)^2 / sum_g V_g. Independent and calibrated gives E[R] = 1; R > 1 = misses cluster by game (or cal is biased).
- R_c (bias-centered): replace E_g by E_g + delta * n_g, delta = (sum K - sum E) / sum n, same denominator. This removes a level miscalibration so R_c isolates clustering. Report both; the bar uses R.
- Game bootstrap CI: resample games with replacement, B = 2000, seed 20261204, percentile 95%.
- Also: mean pair-correlation proxy = (R_c - 1) * sum V / sum_g sum_{i != j} sqrt(V_i V_j) is NOT used (skipped). Instead report top-3 games' share of sum (K-E)^2 and R with the top 1 and top 3 games removed (descriptive).
- Breakouts: all; by sport (NBA, NHL, CBB); by type (PROP, LINE); sport x type cells. A cell with < 10 games or < 30 unique legs reports pending (no CI).
- IDEA-56 fields on every row: n_unique_legs, n_games, n_days, date_min, date_max, TOO SHORT (n_days < 14). Extra label TOO FEW GAMES (n_games < 100). TOO THIN: CI width on R > 1.0.

## Bar (PRIMARY pooled unique legs only)
R > 1.5 AND CI lower > 1 AND n_games >= 100. Expect n_games = 84 < 100, so the verdict is capped at TOO SHORT / TOO FEW GAMES whatever R is; the point estimate and CI are still reported. Fewer than 100 games can only ever give PENDING or NOT-MET, never PASS.

## What-if: per-game leg cap on the existing 54 tickets (TEST ONLY)
For each ticket (ticket-leg rows from the join, voided excluded), group legs by game; keep the top CAP legs per game by cal (descending; ties by earlier leg position), CAP in {2, 3}, and compare with the original ticket.
Per ticket: modelled P(all hit) = prod cal (independence, as the builder prices); realized all-hit = all kept legs y = 1; multiplier proxy = prod (1/ask) over kept legs (leg asks as on the receipt; the real RFQ combo price is NOT re-quoted, so this is a proxy, and I also report the receipt-stated multiplier for the original as an audit). Realized original wins come from the regrade rows (won).
Report for original / cap 3 / cap 2, over all 54 tickets and over the 30 floor-tier subset: tickets changed, mean legs kept, sum modelled P(all hit) (expected wins), realized wins, geometric-mean and median multiplier ratio capped/original, mean modelled EV/$ at ask (prod cal/ask), and P(wins >= realized) under independent Poisson-binomial tickets (tickets share legs and games, so that p is only indicative). 54 tickets with few wins is TOO THIN by construction.
No selection of a cap from the result; no builder change; no admission.

## Frozen outputs
exp198_lib.py, exp198_analysis.py, exp198_analysis_results.json, exp198_analysis_run.log, exp198_ADDENDUM_1.md, exp198_SUMMARY.txt, exp198_SHA256_spec.txt, exp198_SHA256_scripts.txt, exp198_SHA256.txt. No forward ledger unless the data supports one (decided in the addendum; a ledger needs >= 100 test games, i.e. several days).

## Bookkeeping
EXPERIMENT_LOG.md, LARGE_PARLAY_EDGE.md, EXPERIMENT_CYCLE_NOTE.md (plus the requested low-priority queue line for Scouts #201-#204: longshot legs only; NBA far-over line-split to be judged on Brier plus a significance test, not the raw gap). git add -N then git commit --only my files; never push; never stage exp22_scout40_results.json; no chalk_capture data committed.
