# Dec 3 floor test (70/75/80/85) will not be scoreable as built (Pass 44, Dec 3 12:35 AM PT)

## Claim
The Dec 3 model-floor test (Blaine Dec 2 10:41 PM PT) is scored by Strategy Lab's hash-locked Exp 151 scorer (research/strategy_lab/exp151_floor_tier_score.py). As of commit 3c0b8409f (12:24 AM PT Dec 3):
1. **No placement code writes the ticket-level fields the scorer needs.** `grep -rln 'model_floor\|target_multiple' research/live_snipe scripts --include='*.py'` returns 0 files. The scorer reads model_floor / floor_tier / leg_floor (ALIASES_FLOOR, line 38) and target_multiple / target_mult / aim_mult (line 39). With none present, every Dec 3 ticket falls into `construction_floor_MISSING` (line 605), so the primary 70/75/80/85 table is empty.
   - research/forward_tracker/logger.py has a `model_floor` field, but it is a leg-level tag with values 80/75/<75 on model_p. It does not use the 70/75/80/85 ticket scheme and does not join to tickets. It cannot stand in for the ticket field.
2. **The NO-leg ask is still wrong at the writer.** research/live_snipe/dec02_hp/place2.py line 113 (and place.py line 95) still store `yes_ask_dollars` / `yes_bid_dollars` in `ask_at_place` / `bid_at_place` for every leg. I verified this by reading the line this pass. Exp 151's `ask_of` (lines 171-176) reads `ask_at_place` first for NO legs too. Strategy Lab's IDEA-212 audit measured a mean error of 0.628 on 131 of 131 Dec 2 NO legs, and on Dec 2 data the error flips the min-ask >= .80 class on 2 of 18 tickets. The fixed wrapper exp154_exp151_addendum.py exists but nothing makes it the scorer of record.

## Evidence / reproduction (read-only)
- `sed -n 113p research/live_snipe/dec02_hp/place2.py` shows `l['ask_at_place']=float(m['yes_ask_dollars'])` with no side branch.
- `sed -n 171,176p research/strategy_lab/exp151_floor_tier_score.py` shows ask_at_place first for side == no.
- grep (above): 0 writers of model_floor / target_multiple.
- research/strategy_lab/IDEA212_ASK_SIDE_AUDIT_2026-12-03.md, rows for Exp 151 and the wrapper.
- The gate itself is fine: scripts/placer_gate.py takes asks from preplacement_check.ASK_FIELDS = (fill_ask, market_ask, ask, ask_now, live_ask, price). ask_at_place is not in that list, and `ask`/`live_ask` are side-correct on 131 of 131 legs. guards.price_ok only checks YES legs. **So placement decisions are not affected. Only the test's grading is.**

## Money at stake
Direct cash today is small: <redacted> cash, <redacted> floor, about $1 tickets. The real cost is that Dec 3 is the only planned day for the floor test. If it runs unscoreable, the 70/75/80/85 choice that will size later, larger tickets is made with no data, or with data where the NO-leg asks are corrupted. Pass 42 and Pass 43 already showed that the floor question carries the most money in the near term (the 80% floor selected legs that hit 73%).

## Confidence
High. Both facts were read directly from code at HEAD.

## Concrete test (must pass before the first Dec 3 placement)
1. Bet Placer: build one dry (paper) Dec 3 ticket through the real placer path that contains at least one NO leg. Assert the receipt has `model_floor` in {0.70, 0.75, 0.80, 0.85} and `target_multiple` set. For each NO leg, assert |ask_at_place - no_ask| <= 0.01, or write a separate side-correct field and leave ask_at_place out.
2. Strategy Lab: run exp154_exp151_addendum.py, or a re-frozen scorer with a side-correct ask_of committed under a new hash before any Dec 3 ticket settles, on that dry receipt. Required result: n_scoreable = 1, floor != MISSING, and NO-leg ask equal to the live NO ask within 1c.
3. If step 1 fails at first tip, log model_floor and target_multiple as an append-only `ticket_meta` jsonl row keyed by ticker, written at placement time and not afterwards, and make the scorer join on it.

## Responsible
Bet Placer (writer fields and NO-side ask). Strategy Lab (which scorer is of record). Results & Grading (join at settlement).
