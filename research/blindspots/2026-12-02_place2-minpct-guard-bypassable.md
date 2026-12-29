# place2 quote guard still lets an env var accept 14%-of-posted fills

Pass 43, 2026-12-02 7:30 PM PT (America/Los_Angeles). Read-only. Responsible: Codex Manager (CM-14 place2 guards), Bet Placer.

## Claim
Standing order (6:30 PM PT Dec 2, coaching) says: "a minimum accepted quote (MINQ / >=60% of posted) that an env override of MINPCT can never bypass." The CM-14 guard shipped in 8e6242ffc (research/live_snipe/dec02_hp/guards.py) does not do that:
- PCT_DEFAULT = 0.40 (line 10), not 0.60.
- quote_policy (lines 75-83) still accepts any MINPCT from the env. It only requires MINQ ≥ 1.0 and --wait ≥ 30 s. ready_to_accept then needs only 2 distinct quotes.
- MINQ=1 is a meaningless floor on a 300x+ ticket.

## Reproduction (pure functions, no API)
`cd research/live_snipe/dec02_hp && python3 -c "import guards as g; p=g.quote_policy({'MINPCT':'0.05','MINQ':'1'},30); print(g.quote_ok(357,2559.5,p), g.ready_to_accept(31,['a','b'],1,p))"`
Output: `[] True`. LLa's 357x on 2,559.5x posted (14%) passes, and so does Va's 719/3908 (18%). The same holds with MINQ=300. test_guards.py only covers "MINQ missing" and "wait too short." It never asserts that a lowered MINPCT is refused.

## Money at stake
Va (EV 0.11 at policy pricing) and LLa (EV 0.13 at the ask product) both lost about 85-90% of their EV to the maker. That's about $0.9 per ticket each time this path is used, and the forced-attempt program places several tickets a night. Small dollars, but it's the exact failure the standing order was written to stop.

## Confidence
High. Reproduced on the committed code.

## Concrete test
Make MINPCT a floor that only goes up: minpct = max(env MINPCT, 0.60). Drop the "lowered" path entirely, or gate it on a named one-ticket Blaine authorization file, not an env var. Add a test asserting that quote_policy({'MINPCT':'0.05','MINQ':'1'},60) still yields minpct ≥ 0.60, and that quote_ok(357,2559.5,p) is non-empty.
