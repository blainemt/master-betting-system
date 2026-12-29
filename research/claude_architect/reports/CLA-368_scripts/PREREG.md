# CLA-368 pre-registration (written before any ticket outcome was computed)

Written 2026-12-27, about 6:12 PM PT (box clock), after `profile.py` and before `analyze.py` was
first run. (The first draft of this line said "about 6:20 PM"; that was a guess and was corrected
from the `date` output. Nothing else in this file was changed after the first run.)

## What had been seen when this was written

`profile.py` printed, for every split, the row counts by sport and leg type, the quote-width
distribution, and **leg-level hit rate against ask by quote-width bucket** (train, test and holdout).
So the leg-level fact "wide quotes hit far below their ask in all three splits" was already known.
No ticket-level number, no per-pool number and no per-size number had been computed.
Earlier briefs on this same file (CLA-366, CLA-367) and on real fills (CLA-311) were known in outline:
all three killed their idea; CLA-311 found broad small tickets lose about 2% per leg.

## Fixed definitions

- Splits: train <= 2026-09-30; test 2026-10-01..2026-11-30; holdout 2026-12-01..2026-12-26.
- Leg profit per $1 contract = hit - ask - 0.07*ask*(1-ask). Calibration gap = hit - ask.
- Ticket: k legs (k = 3, 5, 8) from one date, at most one leg per game. Wins only if all legs hit.
- Fair price A = product of asks. Payout multiple = haircut / A, haircut in {1.00, 0.90, 0.80}.
- Return per $1 staked:
  - no fee: win * haircut / A - 1
  - per-leg fee stress: win * haircut / product(ask_i + 0.07*ask_i*(1-ask_i)) - 1
  - (sensitivity only, haircut 1.00) one combo fee: win / (A + 0.07*A*(1-A)) - 1
- 2,000 tickets per size per date on every date that has at least k games in the pool
  (drawn with a generator seeded by seed 368, the date, the size and the variant tag only).
- Selection:
  - RANDOM: k distinct games uniformly, then one leg uniformly inside each game. (Primary.)
  - RANDOM_LEGW: games drawn in proportion to their leg counts (equivalent to shuffling the
    date's legs and keeping the first k from distinct games). Sensitivity.
  - SAFEST: each game's highest-ask leg, then the k games with the highest such ask; all ties
    broken at random, so 2,000 draws average over tie-breaks. No width tie-break.
- Pools (14): ALL, TIGHT5, TIGHT2, GAME, GAME_T5, ML, ML_T5, PLAYER, PL_YES, PL_NO, ASK85_89,
  ASK90_95, NO_NCAAB, NO_NCAAB_T5 (`cla368_lib.py`, `POOLS`). Every filter uses quote-time fields only.
- Ticket SE: clustered by date (tickets on a date share legs and games). Leg SE: clustered by
  game and by date, larger one reported.
- Variant count: 14 pools x 3 sizes x 3 selections = 126 rules. Each is priced 7 ways
  (3 haircuts x 2 fee modes + the combo-fee sensitivity) = 882 priced variants, each reported on
  3 splits. Every one goes in the ledger.

## Decision rule

Headline pricing cell = haircut 1.00 with the per-leg fee stress (the most favourable realistic
cell: real fills under 25x came at about the product of asks, and a fee is charged).

1. Train-chosen rule = the rule with the highest train t-stat in the headline cell among rules
   with at least 30 train dates.
2. NOMINATE-FOR-FORWARD-PAPER only if the train-chosen rule has train mean > 0, test mean > 0
   with t >= 2.0, and holdout mean > 0, all in the headline cell. Otherwise KILL.
3. Any other rule with test t >= 3.5 (Bonferroni for 126 rules at 5% two-sided) and holdout
   mean > 0 in the headline cell is listed as a lead, not nominated by this brief.
4. A positive result only at "no fee" is not a nomination: no-fee is a reference, not a tradeable
   price.

## Known limits fixed in advance

- Train is thin and unlike the rest: 2,929 of 50,022 rows, mostly NCAAB moneylines, no NBA or NHL,
  player legs on 2 dates only. Pools with fewer than 30 train dates cannot be chosen on train.
- The file has no depth or size, so "ask" may be a stale offer on an empty book.
- Mirror rows exist (the YES of one team and the NO of the other on the same moneyline). With one
  leg per game they cannot both be on a ticket, but they weight that event double inside a game.
