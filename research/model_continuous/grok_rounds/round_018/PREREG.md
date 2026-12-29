# Round 018 PREREG — ticket-level test of "NO on high alternate lines" (Blaine, Dec 15 11:12 PM PT)
Written 2026-12-15 ~11:55 PM PT, before any ticket was built or scored. Paper only. Idea to test, not a rule.

## Why
research/model_continuous/grok_rounds/NEXT_TEST_HIGH_ALT_NO.md: Blaine said "the no on high alt lines I think is the way to go, how I won those 3 slips today". OT736F, PKOKQD and OXWOEE were all NO on high alternate lines (NBA points, NBA threes, NHL points 2+/3+), each leg about 80%+, and were cashed out. The queued test: paper tickets built only from NO on high alternate lines, each leg about 80% or higher, 10-50x, with no NHL assists NO, compared against tickets that mixed in NHL assists NO. Round 014 found high-line NBA points NO legs hit about at the ask, and round 017 found NHL assists NO legs hit about like same-price NBA points / threes / NHL points NO legs. So this round tests the ticket-level build.

## Data (frozen, already on disk, no new fetch)
- research/model_continuous/grok_rounds/round_017/rows_exposed.csv: every settled Kalshi market in KXNBAPTS, KXNBA3PT, KXNHLPTS, KXNHLAST, regular season Oct 9 - Dec 14 2026, with the last pre-tip NO ask / bid / mid (1-min candle at or before tip - 5 min) and the settled result. y = 1 if the NO leg won.
- EXPOSED: all of it. Held-out: Dec 15 onward (not scored).
- NBA assists are not in this file, so the "NBA assists if well above average" part is not tested.
- Cash-out value needs in-game price paths, which are not on disk (round_017 saved only the pre-tip quote). Cash-out value is NOT scored this round.

## Definitions
- Leg price = NO ask. Eligible leg: NO ask in [0.80, 0.97], quote age <= 3 h.
- HIGH-ALT pool ("A"): NBA points NO with threshold >= 20; NBA threes NO with threshold >= 3; NHL points NO with threshold >= 2. (Thresholds stand in for "high alternate line"; season averages are not joined.)
- ASSISTS pool: NHL assists NO, 1+ and 2+ (3+ included if eligible).
- One leg per player per game per market: if several rungs of the same player are eligible, keep the rung whose NO ask is closest to 0.88 (ties -> higher threshold).
- Slate = ET date. Only slates with at least 40 A legs.

## Ticket builds (per slate, 200 tickets per build, seed 18)
Target multiple 10-50x on the ask product: add legs until 1 / prod(NO ask) >= 10, stop; keep the ticket if the multiple is <= 50 (otherwise discard). Legs drawn uniformly without replacement from the slate pool.
- A: all legs from the HIGH-ALT pool.
- M1: HIGH-ALT pool plus NHL assists, mixed naturally (draw from the union).
- M2: same as A, but 25% of legs (rounded) are forced to be NHL assists NO, the rest HIGH-ALT (mimics the Dec 15 losing tickets).
- X (reference): all eligible NO legs from the four series regardless of threshold, no assists restriction.

## Outcomes
- Ticket hit = every leg won. Report hit rate, mean ask-implied chance (prod NO ask), and hit / implied.
- Paper P&L per $1 ticket at the ask product (pays 1/prod if hit), before combo markup and fees.

## Tests (slate-clustered bootstrap over dates, 4,000 reps, seed 18)
- H1: hit rate of A minus hit rate of M1 > 0.
- H2: hit rate of A minus hit rate of M2 > 0.
- SUPPORTED (exposed) if the difference > 0 with 95% CI lower bound > 0 for that H. FALSIFIED if the CI upper bound < 0. Otherwise INCONCLUSIVE.
- Also report each build's hit / implied, to see whether any build beats its own prices.
- No ticket change from an exposed result alone. Promotions: 0.
