# Grok round 001 PREREG — do 12- and 16-leg Kalshi tickets hit as often as the product of their asks says?

Written 2026-12-09 ~9:50 PM PT by Grok (Codex out of usage until Dec 15 9:53 PM PT; Blaine 9:31 PM PT: "just use grok"). Paper only. No bets, orders, RFQs, production changes, DB writes. Runs *before* any ticket-level outcome in this round has been computed.
Source of the assignment: round_494 PROMPT item "pick the top scoreable item", plus Blaine's Dec 8 7:19 PM PT redirect to 10x–50x tickets with ~12–20 of the highest-probability legs, which makes joint-hit calibration of high-ask legs the live question. Not a new factor; it is a ticket-level calibration check of existing p and ask.

## Honest status of the data (read first)
- Every outcome in this sample is **exposed**: Dec 3–8 tracker rows were examined by many earlier rounds (HEALTH.md, MR-40..MR-47) and Dec 9 CBB legs were examined tonight by MR-46/MR-47 and by me (leg-level only, see ../../grok_dec09_scoring/). The Marquette miss in DEC09A is known to me. So this round counts as **exposed_n only; held-out OOS = 0**. It cannot promote anything.
- Not opened: round 450's sealed CBB capture, Nov 29 live-ticket settlements. Not used.
- Tracker rows are *selected* (max(model_p, cal_p) >= .70 etc.), last pre-tip snapshot (median ~0.8 h before tip), not a closing line. Rows: Dec 3–8 from `research/model_continuous/nightly_2026-12-09/health_tracker_rows_refreshed.csv.gz` (columns p = recorded calibrated model p, ask = exact-side ask, y = settled outcome, date = tip date); Dec 9 from `../../grok_dec09_scoring/dec09_scored_rows.json` (same definitions: cal_p fallback model_p; finalized yes/no only; scalar and unfinalized excluded; 37 Dec 9 legs in SJ@LA and Hawaii Hilo@Hawaii were still unfinalized).

## Universe
Sports ncaab (moneyline, spread, total) and nhl player_points; NBA props are in Dec 3–8 rows but excluded (no Dec 9 NBA rows, and keeps the universe identical across days). Eligible leg: 0.80 <= ask <= 0.95, p and y present. Eligible days: 2026-12-03 .. 2026-12-09 (7 dates). One leg per game per ticket (the rule's best leg in that game; ties by ticker string).

## Frozen ticket rules (K = 12 and K = 16, both run; K<=number of eligible games that date else date skipped for that K)
- R_ask: rank eligible games' best leg by ask descending (market's most confident legs).
- R_model: rank by p descending.
- R_gap: rank by p − ask descending (model's biggest claimed edge), requires p > ask else not eligible.
- R_rand: random one-leg-per-game draws (the baseline for market-implied joint probability).
For R_ask/R_model/R_gap the ticket is the top K games by the rule's score, one ticket per date per K. For R_rand, 4,000 random K-game subsets per date per K with one uniformly random eligible leg per chosen game (seed 20261209).

## Quantities (all per ticket; date-clustered bootstrap, 5,000 resamples of dates, seed 20261209; only 7 dates so CIs are wide and say so)
Q1 (primary) realized all-hit frequency vs implied joint: for R_rand, F_real = mean over tickets of 1[all legs hit], per date; F_ask = mean of Π ask; F_p = mean of Π p. Report pooled-over-dates means (each date equal weight) of F_real, F_ask, F_p and ratio F_real/F_ask with date-bootstrap 95% CI.
Q2 expected-miss bias: for each rule's single frozen ticket, (observed misses − Σ(1−ask)) and (observed misses − Σ(1−p)) per ticket, mean over dates + CI.
Q3 dispersion: per date, misses for R_rand tickets; compare the variance of misses across tickets within a date to the independent Poisson-binomial variance Σ ask(1−ask); date-level ratio, pooled mean + CI. (>1 = legs co-move within a date; common-shock risk.)
Q4 does leg count cost: ratio F_real/F_ask for K=12 vs K=16 (difference with CI).
Q5 rule comparison: mean realized all-hit (single frozen ticket per date, 0/1) for R_ask, R_model, R_gap, with the explicit warning that 7 dates give at most 7 tickets per rule and cannot rank rules; hit-share of legs (misses/K) is reported instead as the usable rule metric.

## Decision rules (preregistered)
- "Asks overstate joint hit probability" if the date-bootstrap CI for F_real/F_ask (K=12) is entirely below 1.0. "Asks are about right" if it contains 1.0. "Asks understate" if entirely above 1.0.
- "Same-day legs co-move" if the Q3 pooled ratio CI is entirely above 1.0.
- No rule is promoted or recommended as a production change from this round regardless of outcome; any ticket-building implication is reported as a hypothesis for a held-out test beginning with the next settled slate after this PREREG commit (Dec 10 tip dates and later), using the same frozen rules.
- If Q1 shows overstatement, the next-slate test (frozen now): same universe, R_rand and R_ask at K=12, score F_real/F_ask on Dec 10–16 tip dates (held-out OOS, because rules and parameters are frozen before those games and their p and ask are logged by the tracker pre-tip).

## Counterarguments I will lead the report with
1. Seven dates, one early-season regime, one slate (Dec 5) is ~120 of ~330 eligible games; date-bootstrap on 7 clusters is unreliable.
2. Tracker rows are selected and the last pre-tip snapshot; a different snapshot gives different asks.
3. Joint probability under random legs is not what a built ticket does (builder picks 12–20 legs by its own rule and also faces quote-vs-ask differences).
4. Dec 9 contains 41 games only (late games unfinalized), selected by finish time.
