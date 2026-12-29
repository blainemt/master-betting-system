# Exp 302 SPEC — out-of-sample pairs-first vs tier-1-first, NHL 2-game 50x, pairs markup term = 0 (paper only)
Written 5:55 AM PT Dec 16 2026 (Strategy Lab routine), before any held-out data exists or is looked at. Exploratory, hash-locked; not a formal prereg. Prompted by Coach (CHECKLIST, 3:35 AM PT Dec 16).

## Question
Does the round-037 lead (2-game 50x, all-pairs-first PAIR beats tier-1-first BASE, +$1.08 [+0.12, +2.54] in-sample) hold on NHL slates never used in any fit, when the same-player pairs markup term is 0?
In-sample status (not re-scored here): round 041 ZERO +$0.68 [+0.04, +1.60], FIT +$0.94, but +$0.07 under the correlation charge; EXPONENTIAL_LOOP L15 is REVERSED for 3-game 500x/1000x and 2-game 100x. The strongest prior is that this lead is noise or markup-driven.

## Frozen design
- Builder and pool rules: exactly round_041/run_r041.py, markup ZERO (SMOOTH+KINK refit on round_033/fills_sides.csv, pairs coefficient e = 0, all other coefficients as fitted on fills dated before Dec 15 2026). Job: 2-game 50x, payout band [40, 64]. Slates with >= 3 eligible games. 200 draws/date, 30 attempts, same games per draw across arms. Main seed 41.
- Holdout: NHL slates dated Dec 15 2026 PT or later. Every slate on or before Dec 14 is exposed and excluded.
- Asks: slate-wide pregame KXNHLPTS and KXNHLAST asks from plain files (never master.db, odds_hist.db, pm.db, snapshots.db or box-store snaps), ask age within the in-sample window (round_051/CAPTURE_REQUIREMENTS.md). Results from Kalshi public GET market data.
- Primary (1 cell): date-equal mean of the date-mean paired $1 PAIR − BASE difference (both built), date bootstrap 2,000, seed 30201.
- Call: PASS if CI lower > 0; KILL if point <= 0; else INCONCLUSIVE. EMPTY if < 500 matched tickets or < 3 hit dates in either arm.
- Gate (one look): >= 10 held-out slates with >= 3 eligible games, full capture and settled results. Reported beside it, deciding nothing: 6+ game slates only, FIT markup, CORR markup, seeds 4101-4105.
- m: +1 cell at the look only.

## Data status at writing (verified this run)
research/model_continuous/quote_time_log/log has 315 snapshots; the last with any KXNHLPTS row is snap_20261214T0030Z (Dec 13 4:30 PM PT); none has KXNHLAST. No other plain-file NHL PTS+AST pregame capture exists (EXPONENTIAL_LOOP L27, Blindspots 159). So 0 held-out slates are scorable now. This test cannot start until an operator starts a slate-wide NHL points+assists pregame capture. The scorer (exp302_oos_pairs.py) only checks availability and refuses; the scoring code will be written and hash-locked here before the gate is reached.
