# CLA-268 — Implementation prototype: "Practical rule from the experiments" (GB-145)

**Role:** Claude Architect, parallel worker 2 · **Written:** 2026-12-27, 8:56–9:35 AM PT · **Mode:** research, spec and prototype only
**Source section:** `research/discovery/all_sport_booster_universe.md`, lines 124–129 (the four-bullet rule)
**Earlier validation:** CLA-178 (walk-forward test of the rule) and CLA-211 (its follow-through, which executed the first audit prototype)
**Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB only. No database was opened, no quote request or order was sent, no production file was edited, nothing was committed.

---

## 0. Summary

1. **The rule is now a working four-stage prototype with shadow output.** Stage 1 labels every quoted leg. Stage 2 builds tickets by adding legs from new games first. Stage 3 judges each re-quote after an added leg. Stage 4 audits a ticket before the bet and attributes its misses afterwards. All four stages ran here as inline `jq` on data on disk. A Python port and unit tests were written beside the report but **could not be executed in this runner** (section 2.2).
2. **Tickets built by the rule survive as often as their mid prices say.** On 17 slates (Dec 3–26) the sequencer built 214 tickets of about 7 legs from 1,522 different NBA and NHL NO-ceiling legs. Legs hit 92.0% against a mean mid of 91.5%. Tickets came through clean 119 times against 115.8 expected (difference +1.5 points, date-clustered SE 3.2).
3. **Independence is a price rule, not an accuracy rule.** The same legs regrouped into single-game tickets survived at least as well: 132 clean of 213 against 121.7 expected (+4.8 points, SE 3.1). Add-on legs from a game already on the ticket hit 89.5% against an 89.4% mid (3,237 legs), the same as legs from new games (89.6% against 89.0%, 1,396 legs).
4. **The price side is where same-game adds lose.** On the 30 in-scope quote records from the Dec 26 experiment, the re-quote guard kept 12 of 13 clean new-game additions and none of 12 same-game additions. Same-game additions were paid 90.5% of their face multiple on average and lowered the quote 9 times in 12. This is one evening with most legs in play, so the guard measures the quote on the spot instead of applying a fixed haircut.
5. **Switching player when a rung is capped keeps leg quality.** As each player was used once per slate, the builder moved to other players. Mean leg probability fell from 95.3% on the first ticket to 89.6% on the seventh and later, and stayed calibrated (hit 96.0% down to 90.6%). The next tighter rung on the capped player has a lower probability by construction (mean mid 87.2% on the 54 cases this panel holds; CLA-262 measured an 81.3% hit rate on 1,291 cases).
6. **Padding with 98–99¢ legs buys survival per leg and loses it per dollar of payout.** At a fixed 1.5x posted target, tickets without padded legs survived 61.8% (6.1 legs) against 58.5% with them (7.7 legs).
7. **Protected YES floors need a 96¢ ask to count as secure.** From Dec 21, floors asked 96¢+ hit 91 of 91; floors asked 85–95¢ hit 84.0% then 85.6% in the two date halves against asks of 90¢. `*PROT` stays mandatory on every YES player prop; the 96¢ line only decides which floors the sequencer may use.
8. **On real tickets the rule explains half the losses.** Of 406 lost tickets (413 fully priced), 200 lost only on legs the rule would not have admitted. The admitted core of each ticket survived 71 times against 69.5 expected.
9. **Dabble:** all 78 graded-era slips already have exactly 16 legs and 77 have one leg per player. Legs from crowded events hit no worse than their engine probability. The prototype gives Dabble a compliance check only.
10. **Nothing is promoted.** Today's 11 shadow tickets (84 legs, written from quotes taken 6:08–8:13 AM PT) are the first forward day. Promotion tests are in section 10.
11. **Not shown:** NFL, NCAAF and MLB legs, and NBA/NHL team totals and spreads, are absent from the pre-game quote panel, so the ticket replay covers NBA and NHL player NO ceilings only (NCAAB game lines are shown separately).

---

## 1. What the rule says and what the prototype does with it

| GB-145 bullet | What earlier briefs found | Prototype component |
|---|---|---|
| Stack independent 85–99¢ legs from other sports or other games | Legs in the band hit their mid; legs from different games fail independently (CLA-178, CLA-211) | Stage 1 status `ADMIT`; stage 2 adds legs from new games first |
| Avoid legs from a game already on the ticket | No accuracy cost for other players in the same game; a price cost in the experiment that real fills under 25x did not show (CLA-175, CLA-178) | Stage 2 tier labels; same-game adds only when new games run out, and only through the stage 3 guard |
| Re-quote after each addition; check the best maker, especially at 99–100¢ | Untested forward; no quote log exists (CLA-211) | Stage 3 `requote_guard`, a pure function of the quote before and after the add |
| `*PROT` on every YES player prop; Protected Picks on | Protected floors below 95–96¢ under-hit their ask by about 6 points (CLA-211, CLA-262) | Stage 1 hard block on unprotected YES props; `PROT_FLOOR_SOFT` below 96¢; stage 4 blocks a ticket with Protected Picks off |

Standing rules are built in as hard checks: a capped player is replaced by a different player and never by a tighter rung; Dabble slips are exactly 16 legs; stakes are in dollars.

Terms used below:

- **Mid:** the average of bid and ask on the selected side. It is the prototype's leg probability, `p_leg`.
- **Unit:** one player in one game (or one line family in one game for team-level legs). **Ladder:** one unit, one stat, one side.
- **Posted multiple:** 1 divided by the product of the leg asks.
- **Cost ratio (`kappa`):** `ln(mid) / ln(ask)`. It is how much survival a leg costs per unit of payout it adds. A value of 1.25 means the leg costs 25% more survival than it pays.
- **Clean ticket:** every leg hit.

---

## 2. Data, tooling and what ran

### 2.1 Sources

All inputs are JSONL extracts written by earlier briefs. Each was read with inline `jq`.

| Source | Content | Rows used |
|---|---|---|
| `CLA-262_scripts/legs_panel.jsonl` | Last pre-game bid and ask per leg, Dec 3–26, with unit and ladder keys and graded outcome | 34,514 sides on 22 dates (NBA 16,725; NCAAB 14,626; NHL 2,971; NFL 192) |
| `CLA-262_scripts/legs_d27.jsonl` | Today's last pre-tip quote per leg, logged 6:08–8:13 AM PT | 1,295 sides, ungraded |
| `CLA-266_scripts/stage_a_rfq_marginal.jsonl` | The Dec 26 quote experiment, one row per added-leg variant with the base interpolated in time | 34 variants, 30 in scope (4 hold a soccer leg and are dropped) |
| `CLA-175_scripts/tl.jsonl` | Graded legs of real Kalshi combo tickets, Sep 23 – Dec 26 | 18,202 ticket-legs; 413 fully priced core-sport tickets |
| `CLA-111_scripts/wf_slips.jsonl` | Dabble 16-leg slips | 78 slips, 54 fully graded |

The Dec 26 rows that came from the 5:00 PM universe snapshot (`d26_res`) are left out of every replay because that snapshot includes games already in play. Dec 26 therefore rests on tracker quotes only.

### 2.2 What ran and what did not

- **Ran:** every number in this report comes from single-line `jq` programs executed in this session. The programs are saved as `.jq` files in `CLA-268_scripts/`.
- **Did not run:** `python3` is refused in this runner (`python3 -c "print(1)"` returned "requires approval"). `cla268_practical_rule.py` (596 lines, standard library only) and `tests/test_cla268_practical_rule.py` (27 test cases) were written against the `jq` outputs, which serve as fixtures, but neither has been executed. I read the port line by line against the `jq` programs and found no difference in thresholds, ordering or rounding; that is a review, not a test. Run `python3 -I -B -m unittest discover -s tests` from the scripts folder before any use. The serial runner had Python this morning (the CLA-267 folder holds bytecode), so that runner can do it.

### 2.3 Walk-forward design

- Every feature is computed from the last quote before the game starts. No outcome enters a feature.
- Thresholds are frozen at values set by earlier briefs: 85¢ and 99¢ (GB-145), width 4¢ (the gate's existing spread cap), cost ratio 1.25 (CLA-178, CLA-211), protected floor 96¢ (CLA-262, CLA-210). None was tuned here.
- Date blocks: B1 Dec 3–10, B2 Dec 11–17, B3 Dec 18–25, and Dec 26 on its own.
- The calibration test in 7.2 fits class offsets on strictly earlier dates and scores Dec 11 onward.
- Standard errors are clustered by game date.
- **Limit:** the earlier briefs that set the thresholds used overlapping dates. The replay is a check that the prototype behaves as specified on real quotes, not an independent validation. The independent test starts with today's shadow file (section 8.5).

---

## 3. Stage 1 — leg features and status

Input: one quote row per leg side with ticker, side, ask and bid, already parsed into `sport`, `cls`, `game`, `unit`, `ladder` by the CLA-262 vetting program (the Python port re-implements that parse).

| Field | Definition |
|---|---|
| `mid` | `(ask + bid) / 2`; null without a bid |
| `width` | `ask − bid` |
| `p_leg` | `mid` clamped to 0.01–0.995; `ask − 0.01` when there is no bid |
| `kappa` | `ln(mid) / ln(ask)`; null without a bid |
| `lift` | `1 / ask − 1`, the payout the leg adds at full credit |
| `maker_check` | `ask >= 0.985`; the re-quote must confirm the best maker still quotes |
| `status` | First match in the table below |
| `kalshi_ok` | `status == ADMIT` and sport is not NCAAB |

| Order | Status | Condition | Meaning for the builder |
|---|---|---|---|
| 1 | `BLOCK` | YES player prop on a non-protected series; NO side of a protected series; NO side on a YES-only event; non-core sport | Never placed. A standard YES prop is routed to its `*PROT` twin (CLA-261 `route_ticker`) and re-scored on the twin's quote |
| 2 | `NO_QUOTE` | No bid | Skip |
| 3 | `BELOW_BAND` | `ask < 0.85` | Not a booster leg |
| 4 | `ABOVE_BAND` | `ask > 0.99` | Adds no payout; can drive the best maker away |
| 5 | `WIDE` | `width > 0.04` | The ask overstates the leg (panel: ask 94.5¢, hit 89.2%) |
| 6 | `PAD` | `kappa > 1.25` | Hits at its mid but costs more survival than it pays. Allowed only when the caller asks for it (`include_pad`) |
| 7 | `PROT_FLOOR_SOFT` | Protected YES floor with `ask < 0.96` | Not counted as a secure leg |
| 8 | `ADMIT` | Everything else | Eligible |

With a 1¢ book the `PAD` line falls at a 98¢ ask (cost ratio 1.253); at 97¢ it is 1.170. With a 2¢ book it falls at 96¢, and with a 3¢ book at 94¢.

NCAAB is one of the six core sports and is scored by stage 1, but `kalshi_ok` is false for it because GB-145 line 13 records the owner's rule that NCAAB stays out of Kalshi parlay recommendations.

---

## 4. Stage 2 — the sequencer

```
sequence_tickets(legs, n_max=8, n_min=4, stake_usd=5.00,
                 base_legs=None, exposure=None, unit_cap=1,
                 allow_same_game=False, include_pad=False):
    pool  = legs with kalshi_ok (plus PAD when include_pad)
    reps  = safest rung of each ladder            # highest p_leg; ties by ticker
    units = safest rep of each unit               # one leg per player per ticket
    by game: order units by p_leg, highest first
    ticket j (j = 0, 1, 2, ...):
        take the j-th unit of every game that has one     # a used player is never reused:
                                                          # the next ticket switches player
        skip games already on base_legs (unless allow_same_game)
        skip units at their exposure cap; never substitute a tighter rung
        never add a leg on the same player and stat as a leg already held
        order by p_leg, keep the first n_max; drop the ticket if fewer than n_min
        for each step record: tier, posted multiple so far, survival so far,
                              requote_required = true, maker_check
    ticket fields: posted multiple, zone, expected paid multiple, survival at mids
                   and at asks, expected misses, stake and payout in dollars
```

Design choices and the evidence for each:

- **Safest rung only.** A ladder contributes its highest-probability admitted rung. Tighter rungs never enter the pool, so a capped player cannot be replaced by a tighter rung of the same player. This is the standing rule made structural.
- **New game first.** Costs nothing in accuracy (7.3, 7.6) and avoids the price charge seen in the experiment (7.7).
- **Rank by `p_leg`.** CLA-204 and CLA-207 found ranking by mid at least as good as ranking by edge or cost ratio. A lowest-ask-first order did better in this replay (7.5) and is carried as a shadow lead, not adopted.
- **Tiers** for a candidate against the legs already held: `NEW_GAME`; `SAME_GAME_OTHER_PLAYER`; `SAME_PLAYER_CROSS_STAT`; `SAME_PLAYER_SAME_STAT` (never added: CLA-211 showed a floor plus ceiling on one stat survives 6 points less than its asks imply, and a second same-side rung adds no information).
- **Known simplification.** A leg cut from ticket j by the `n_max` limit is not offered again to a later ticket. With a base ticket, `n_max` and `n_min` count added legs only, while the survival, multiple and flag fields cover base plus added legs.
- **Budget flag.** `EXP_MISS_OVER_0.69` marks a ticket whose expected misses exceed 0.69, the Poisson mean at which the chance of a clean ticket is one half.
- **Paid multiple.** Zone shares from CLA-178: 0.995 under 25x posted, 0.725 at 25–100x, 0.671 at 100–1,000x, 0.474 above. Every ticket the sequencer builds at 8 legs sits far inside the first zone (1.5–2.6x). CLA-266's finer form, a dollar floor of about $0.0015 per contract added to the product of asks, gives the same answer at these sizes (99.6–99.8% of the posted multiple).
- **Dollars.** `payout_if_hit_usd = stake / (P × (1 + 0.07 × (1 − P)))` with `P = 1 / expected paid multiple` (the all-in cost rule recorded by CLA-080). A $5.00 stake on today's first shadow ticket (posted 1.476x) pays $7.18.

---

## 5. Stage 3 — the re-quote guard

The guard is called by whichever role is authorised to request quotes. Research workers may not send them, so here it only replays stored records.

```
requote_guard(added, mult_before, mult_after, prev_best_maker_present, same_game,
              posted_before=None, posted_after=None):
    naive  = 1 / product(ask of added legs)
    if posted_before and posted_after are given:            # preferred: same-read control
        credit = (mult_after / posted_after) / (mult_before / posted_before)
        ratio  = credit * naive
    else:                                                   # fallback
        ratio  = mult_after / mult_before
        credit = ratio / naive
    # credit = share of the added leg's face odds actually paid
    flags:
        PAYOUT_DOWN        if ratio < 1
        ADD_UNDERPAID      if credit < 0.97
        BEST_MAKER_ABSENT  if the maker of the previous best quote did not quote
        NEAR_CERTAIN_LEG   if any added ask >= 0.985
        WIDE_ADDED_LEG     if any added leg's book is wider than 4 cents
        SAME_GAME_ADD      if any added leg shares a game with the ticket
    verdict:
        DROP_ADD  if ratio < 1 or credit < 0.95      # remove the leg, keep the previous ticket
        RECHECK   if credit < 0.97 or BEST_MAKER_ABSENT   # quote once more; drop if it repeats
        KEEP      otherwise
```

`posted_before` and `posted_after` are the posted multiples (1 ÷ product of leg asks) read in the same second as each quote. Dividing each quote by its own posted multiple removes the drift in the base legs' asks between the two reads. The base quote moved by up to 5% inside each round of the experiment, and CLA-265 found a base re-quote alone is not a stable control once games start, so the same-read form is the one to use live. Compare quotes from the same maker where possible; mixing makers produced a false haircut in CLA-265's first pass.

A dropped leg is replaced by the next candidate from a different game or player, never by a tighter rung.

---

## 6. Stage 4 — ticket audit and post-mortem

Per ticket, before the bet:

- Status of every leg (stage 1 statuses when a bid is known; with an ask only: `BLOCK_UNPROT`, `BELOW_BAND`, `ABOVE_BAND`, `PROT_FLOOR_SOFT`, `PAD_NOBID` at 97.5¢+, `ADMIT`).
- Counts: legs, games, extra same-game legs, legs by status.
- Posted multiple, zone, survival at asks, and survival of the admitted core (the product over `ADMIT` legs only).
- Verdict: `BLOCK` if any YES player prop is unprotected or Protected Picks is off; `ADVISE` if any leg is not `ADMIT`; otherwise `PASS`. In shadow mode the verdict is written and nothing is stopped.
- **Dabble mode** (`book = "dabble"`): `BLOCK` with `DABBLE_NOT_16` unless the slip has exactly 16 legs; flags `SAME_PLAYER_ON_SLIP` and `NON_CORE_SPORT`. No independence check, because none is supported by the data (7.10).

After settlement the same record takes `n_miss`, misses by status, `lost_only_on_nonadmit` (the ticket lost and no admitted leg missed) and `admit_core_hit`.

This audit does not replace `combo_rule_audit.v2` from CLA-211, which prices same-player ladders and corridors exactly. Run both: v2 for structural pairs, this one for rule status and miss attribution.

---

## 7. Results

### 7.1 Legs by status (graded panel, Dec 3–26)

| Status | Legs | Dates | Mean ask | Mean `p_leg` | Hit | Brier at `p_leg` | Brier at ask |
|---|---|---|---|---|---|---|---|
| `ADMIT` | 10,030 | 22 | 90.3 | 89.4 | 89.4 | 0.0936 | 0.0937 |
| `PAD` | 4,135 | 22 | 97.0 | 95.6 | 95.9 | 0.0385 | 0.0387 |
| `WIDE` | 1,944 | 21 | 94.5 | 88.1 | 89.2 | 0.0882 | 0.0987 |
| `BELOW_BAND` | 11,730 | 22 | 71.8 | 70.7 | 71.5 | 0.1897 | 0.1903 |
| `BLOCK` | 6,284 | 19 | 76.8 | 75.4 | 76.0 | 0.1485 | 0.1504 |

- This table alone includes the Dec 26 snapshot rows (1,757 sides); every later table excludes them.
- Admitted legs hit exactly their mid. Their ask is 0.9 points high.
- `PAD` legs hit 95.9% at a 97.0¢ ask: each returns 0.989 of stake at full credit, with a mean cost ratio of 1.63 against 1.11 for admitted legs.
- `WIDE` legs are the one group where the ask misleads badly (5.3 points above the hit rate). The mid corrects most of it.

### 7.2 Walk-forward calibration of admitted legs

Offsets `sum(hit − p_leg) / (n + 200)` by leg class from strictly earlier dates; scored from Dec 11.

| Pool | Block | Legs | Dates | Ask | `p_leg` | Hit | Hit − `p_leg` (SE) | Brier ask | Brier mid | Brier mid + offset |
|---|---|---|---|---|---|---|---|---|---|---|
| NBA + NHL | Dec 11–17 | 1,417 | 5 | 90.1 | 89.3 | 90.5 | +1.2 (1.0) | 0.0854 | 0.0856 | 0.0856 |
| NBA + NHL | Dec 18–25 | 1,567 | 5 | 90.1 | 89.3 | 89.6 | +0.3 (0.5) | 0.0913 | 0.0912 | 0.0912 |
| NBA + NHL | Dec 26 | 393 | 1 | 90.3 | 89.6 | 90.1 | +0.5 (—) | 0.0871 | 0.0872 | 0.0872 |
| NBA + NHL | all test | 3,377 | 11 | 90.1 | 89.3 | 90.0 | +0.7 (0.5) | 0.0883 | 0.0884 | 0.0884 |
| NCAAB | Dec 11–17 | 1,322 | 7 | 90.4 | 89.4 | 89.3 | −0.2 (0.5) | 0.0944 | 0.0943 | 0.0948 |
| NCAAB | Dec 18–25 | 1,481 | 5 | 90.9 | 90.0 | 89.9 | −0.1 (1.4) | 0.0899 | 0.0898 | 0.0901 |
| NCAAB | all test | 2,803 | 12 | 90.7 | 89.7 | 89.6 | −0.1 (0.7) | 0.0920 | 0.0919 | 0.0923 |

No offset improves on the plain mid. The mid and the ask are within 0.0001 Brier of each other; the mid is the better level.

Admitted NBA and NHL legs by ask band, all dates (every one is a player NO ceiling):

| Ask band | Legs | Ask | `p_leg` | Hit | Hit − `p_leg` (SE) |
|---|---|---|---|---|---|
| 85–89¢ | 2,374 | 87.1 | 86.3 | 86.1 | −0.2 (0.7) |
| 90–94¢ | 2,390 | 91.9 | 91.1 | 92.1 | +1.0 (0.5) |
| 95–99¢ | 518 | 95.6 | 95.0 | 94.8 | −0.2 (1.0) |

By class across all sports: NO ceilings +0.3 (SE 0.4, 5,282 legs); alt-spread NO −0.7 (0.7, 1,585); tail-total NO +0.8 (1.4, 1,309); total-floor YES −1.4 (1.4, 1,388); spread YES +2.5 (2.0, 266). The last four classes are NCAAB game lines.

### 7.3 Ticket replay: the rule against single-game stacking

For each slate the sequencer built tickets from admitted NBA and NHL legs (8 legs at most, 4 at least, each player used once per slate). "Same-game" takes the legs the rule used on that slate and regroups them into tickets drawn from one game each, different players.

| Policy | Tickets | Dates | Legs | Legs per ticket | Leg hit | Leg `p_leg` | Clean | Expected at mids | Expected at asks | Clean − expected (SE) | Mean posted | Return per $1 at posted |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Rule (one leg per game) | 214 | 17 | 1,522 | 7.1 | 92.0 | 91.5 | 119 (55.6%) | 115.8 | 122.3 | +1.5 (3.2) | 1.82x | $0.99 |
| Same-game regroup | 213 | 17 | 1,408 | 6.6 | 92.6 | 91.8 | 132 (62.0%) | 121.7 | 128.0 | +4.8 (3.1) | 1.70x | $1.03 |

The 1,522 rule legs are 1,085 NBA (hit 92.8% against 92.4%) and 437 NHL (90.2% against 89.4%). Leg Brier at `p_leg`: 0.0724.

By block:

| Block | Rule: tickets, clean / expected, difference (SE) | Same-game: tickets, clean / expected, difference (SE) |
|---|---|---|
| Dec 3–10 (7 dates) | 88, 44 / 45.0, −1.1 (3.2) | 89, 52 / 49.0, +3.3 (3.9) |
| Dec 11–17 (5) | 59, 37 / 33.3, +6.3 (5.2) | 55, 36 / 31.8, +7.7 (6.5) |
| Dec 18–25 (4) | 53, 30 / 30.3, −0.6 (11.4) | 54, 34 / 32.2, +3.4 (9.5) |
| Dec 26 (1) | 14, 8 / 7.2 | 15, 10 / 8.7 |

- Rule tickets survive as the product of their mids predicts, in every block.
- Same-game tickets survived more often than predicted in every block. The excess is not significant (z 1.5), but its sign is the opposite of what a "same-game legs fail together" story needs for a ticket to be hurt: when NO ceilings in one game miss together, fewer tickets die for the same number of missed legs.
- "Return per $1 at posted" assumes the full posted multiple and no fee. Kalshi's fee takes about 2% more on tickets of this size. No edge is claimed; the tickets are priced fairly at their mids.

NCAAB game lines, for information only (not eligible for Kalshi parlays under the owner's rule): 48 rule tickets on 19 dates, 367 legs, hit 93.5% against 93.5%, 30 clean against 29.1 expected.

### 7.4 What happens as players are used up

Rule tickets by build order within the slate. Ticket 0 takes the safest player in each game; ticket 1 the second safest; and so on.

| Ticket rank on the slate | Tickets | Legs | Mean `p_leg` | Hit | Clean / expected |
|---|---|---|---|---|---|
| 0 | 17 | 126 | 95.3 | 96.0 | 12 / 11.9 |
| 1–2 | 34 | 252 | 94.2 | 93.3 | 19 / 21.8 |
| 3–5 | 51 | 378 | 92.5 | 92.9 | 29 / 28.7 |
| 6+ | 112 | 766 | 89.6 | 90.6 | 59 / 53.4 |

Switching player costs about 0.7 points of leg probability per ticket rank over the first five ranks and stays calibrated throughout. The alternative, the next tighter rung on the player already used, appears only 54 times among admitted NBA and NHL legs (mean `p_leg` 87.2%, hit 90.7%), too few to compare. On NCAAB game lines the tighter rung of the best line hit 86.6% against a mid of 89.4% (277 legs), while the rule's legs hit 93.5%. CLA-262's larger test (1,291 capped rungs) put the gap at 13 points of hit rate, nearly all of it the lower probability of the tighter rung. Both agree with the standing rule.

### 7.5 Ticket size, padding and fixed payout targets

All rows use one leg per game and one use per player.

| Variant | Tickets | Legs per ticket | Leg hit / `p_leg` | Clean | Expected at mids | Clean − expected (SE) | Mean posted | Return per $1 at posted |
|---|---|---|---|---|---|---|---|---|
| Admitted, up to 4 legs | 214 | 4.0 | 92.6 / 92.3 | 161 (75.2%) | 156.0 | +2.3 (3.3) | 1.35x | $1.00 |
| Admitted, up to 8 legs | 214 | 7.1 | 92.0 / 91.5 | 119 (55.6%) | 115.8 | +1.5 (3.2) | 1.82x | $0.99 |
| Admitted, up to 12 legs | 214 | 9.3 | 91.7 / 91.1 | 98 (45.8%) | 94.1 | +1.8 (3.7) | 2.33x | $0.99 |
| Admitted + padded, up to 8 legs | 220 | 7.2 | 93.0 / 92.9 | 137 (62.3%) | 132.5 | +2.0 (3.4) | 1.63x | $0.97 |
| Target 1.5x, admitted, safest first | 199 | 6.1 | 92.1 / 92.1 | 123 (61.8%) | 120.7 | +1.1 (3.4) | 1.58x | $0.97 |
| Target 1.5x, admitted + padded | 188 | 7.7 | 93.3 / 93.4 | 110 (58.5%) | 111.0 | −0.6 (3.9) | 1.58x | $0.92 |
| Target 2.0x, admitted, safest first | 145 | 9.7 | 92.2 / 91.9 | 65 (44.8%) | 63.5 | +1.0 (4.0) | 2.12x | $0.95 |
| Target 2.0x, admitted + padded | 130 | 10.8 | 92.7 / 92.5 | 57 (43.8%) | 55.6 | +1.1 (4.8) | 2.11x | $0.92 |
| Target 2.0x, admitted, lowest ask first | 163 | 5.6 | 87.6 / 86.6 | 85 (52.1%) | 72.6 | +7.6 (3.5) | 2.14x | $1.11 |

- **Every build is calibrated.** Realized clean counts sit within 1 SE of the product of mids in eight of nine rows.
- **Padding.** With the same number of legs, admitting padded legs raises survival (62.3% against 55.6%) and lowers the payout (1.63x against 1.82x). At an equal payout target it lowers survival: 58.5% against 61.8% at 1.5x, and 43.8% against 44.8% at 2.0x, with 1.1–1.6 more legs. The default pool therefore excludes padded legs, and `include_pad` is there for a build whose only goal is the highest hit rate per leg.
- **Lowest ask first** reached 2.0x with 5.6 legs and survived 52.1% against 44.5% expected (z 2.2). Its legs (mean ask 87.4¢) out-hit their mid by 1.0 point in this sample, while 7.2 shows the 85–89¢ band at −0.2 across all admitted legs. Expected survival at mids is nearly the same for the two orders (44.5% against 43.8%). This is a lead for the shadow file, not a result.

### 7.6 Add-on legs by tier, given the base ticket

Base = the first rule ticket of each slate (17 bases). Candidates = the safest admitted rung of every other ladder on the slate.

| Tier | All: legs, hit / `p_leg`, difference (SE) | Base came through clean | Base lost |
|---|---|---|---|
| New game | 1,396; 89.6 / 89.0; +0.6 (0.8) | 733; 89.9 / 88.9; +1.0 (1.0) | 663; 89.3 / 89.1; +0.2 (1.6) |
| Same game, other player | 3,237; 89.5 / 89.4; +0.1 (0.5) | 2,103; 89.1 / 89.3; −0.2 (0.7) | 1,134; 90.3 / 89.5; +0.8 (0.7) |
| Same player, other stat | 189; 91.5 / 89.8; +1.7 (2.4) | 117; 94.9 / 89.7; +5.2 (1.7) | 72; 86.1 / 90.0; −3.9 (5.5) |

- A leg on another player in a game the ticket already holds hits its mid whether or not the base survives. There is no accuracy reason to avoid it.
- A second stat on a player already held moves with the base: 5.2 points above its mid when the base survived, 3.9 below when it lost. That is positive dependence, which helps a ticket slightly, and matches the pair results in CLA-211. The default sequencer still uses each player once, because the exposure cap requires it.

### 7.7 The re-quote guard on the Dec 26 quote records

30 in-scope variants (each adds one to three legs to the same four-leg base). The main columns use the same-read control (each quote divided by its own posted multiple, as recomputed in CLA-266); the last column shows the verdicts under the cruder control that interpolates the base quote in time.

| Tier before the quote | Variants | `KEEP` | `RECHECK` | `DROP_ADD` | Mean credit | Lowest credit | SD of credit | Quote went down | Reference maker absent | Time-interpolated control: `KEEP` / `RECHECK` / `DROP_ADD`, mean credit |
|---|---|---|---|---|---|---|---|---|---|---|
| New game, clean (ask under 98.5¢, book 4¢ or tighter) | 13 | 12 | 0 | 1 | 0.996 | 0.965 | 0.012 | 1 | 0 | 11 / 1 / 1, 0.999 |
| New game with a 99–100¢ leg | 5 | 1 | 1 | 3 | 0.964 | 0.914 | 0.037 | 3 | 2 | 2 / 1 / 2, 0.987 |
| Same game | 12 | 0 | 1 | 11 | 0.905 | 0.719 | 0.064 | 9 | 4 | 0 / 2 / 10, 0.928 |

- The tier that stage 2 assigns before any quote predicts the guard's verdict under either control: 12 of 13 clean new-game additions were kept (11 under the cruder control) and no same-game addition was.
- A 99–100¢ leg from a new game was kept once in five. It adds at most 1% of payout, so any shortfall turns the quote down. This is the GB-145 warning about near-certain legs, and it is why stage 1 sets `maker_check` at 98.5¢.
- **The control matters for single verdicts.** Five of the 30 change between the two controls (three toward `DROP_ADD`, two toward `KEEP`). The same-read control halves the spread of credit on clean new-game additions (SD 1.2 points against 2.1). A live guard must read the posted multiple in the same second as each quote.
- **Limits of this table:** one base ticket, one evening, 1–2 observations per leg type, and most legs were in play when quoted (CLA-175). Real fills under 25x posted showed almost no same-game charge (CLA-178: +0.6% of price per extra same-game leg, SE 0.3, 25 fills), while four in-play stacked fills from late Dec 26 paid 5–8% less per extra same-game leg (CLA-265). CLA-265 reads the same-game charge as an in-play effect; four tickets cannot settle that. The guard is specified so that the placer measures it at quote time; no fixed haircut is proposed.

### 7.8 Post-mortem of real tickets by rule status

413 fully priced core-sport tickets, $744.74 staked in total. The audit's verdicts on them: 253 `BLOCK` (each holds at least one unprotected YES player prop), 143 `ADVISE`, 17 `PASS`. By posted multiple: 64 under 25x, 77 at 25–100x, 160 at 100–1,000x, 112 above.

Ticket-leg rows, repeats included:

| Status | Ticket-legs | Mean ask | Hit | Share of all misses |
|---|---|---|---|---|
| `ADMIT` | 6,524 | 90.4 | 90.2 | 29.2% |
| `BELOW_BAND` | 3,203 | 77.4 | 75.4 | 36.0% |
| `BLOCK_UNPROT` (YES prop, not protected) | 3,028 | 83.4 | 82.9 | 23.6% |
| `PROT_FLOOR_SOFT` | 1,562 | 90.6 | 84.4 | 11.1% |
| `PAD_NOBID` (97.5¢+) | 270 | 98.5 | 100.0 | 0.0% |
| `ABOVE_BAND` | 11 | 100.0 | 100.0 | 0.0% |

By slate period:

| Period | Tickets | Staked | Legs per ticket | Admitted share of legs | Lost | Lost only on non-admitted legs | Tickets with 2+ admitted legs | Admitted core clean | Expected at asks |
|---|---|---|---|---|---|---|---|---|---|
| To Oct 31 | 27 | $88.70 | 20.1 | 10.7% | 25 | 22 | 7 | 4 | 3.3 |
| November | 133 | $187.90 | 31.2 | 36.6% | 130 | 79 | 74 | 23 | 20.2 |
| Dec 1–10 | 81 | $94.40 | 29.5 | 51.2% | 80 | 36 | 49 | 5 | 9.7 |
| Dec 11–20 | 61 | $96.20 | 39.4 | 68.7% | 60 | 15 | 47 | 4 | 5.7 |
| Dec 21–26 | 111 | $277.40 | 46.0 | 40.5% | 111 | 48 | 98 | 35 | 30.6 |
| All | 413 | $744.74 | — | — | 406 | 200 | 275 | 71 | 69.5 |

Period stakes are rounded to 10 cents.

- 200 of 406 lost tickets (49%) lost only on legs the rule would not admit. The other 206 also missed at least one admitted leg, which the rule cannot prevent: at 30–46 legs a ticket of 90¢ legs seldom survives.
- The admitted core of real tickets came through 71 times against 69.5 expected. The rule's legs behaved as priced on tickets that were placed, not only in my replay.
- In Dec 21–26 the soft protected floors are the largest non-admitted group (1,557 ticket-legs at a 90.6¢ ask hitting 84.4%).

### 7.9 Protected YES floors by ask, in date order

Unique protected YES legs from Dec 21 (778: 694 NBA, 84 NFL), first appearance.

| Ask band | Dec 21–23: legs, hit | Dec 24–26: legs, hit |
|---|---|---|
| under 85¢ | 130, 70.8% | 65, 73.8% |
| 85–89¢ | 128, 83.6% | 76, 82.9% |
| 90–95¢ | 184, 84.2% | 104, 87.5% |
| 96¢+ | 42, 100% (42 of 42) | 49, 100% (49 of 49) |

The 96¢ line separates the groups in both date halves. (I did not choose it blind on the first half; CLA-178 did choose a 95¢ line on Dec 21–23 alone, and it held on Dec 24–26.) Floors at 85–95¢ hit 84.0% then 85.6% against a mean ask near 90¢. The 96¢+ group's mean ask is 97.5¢, so about 2.3 misses were expected among 91 and none occurred; that is consistent with calibration, not evidence of an edge. Six dates in one week.

Consequence for the builder: a star floor below 96¢ is not dropped to a tighter rung. It is replaced by a different player's floor at 96¢+ or by a NO ceiling.

### 7.10 Dabble 16-leg slips

| Check | Result |
|---|---|
| Slips with exactly 16 legs | 78 of 78 |
| Slips with two legs on one player | 1 of 78 |
| Events per slip (mean) / most legs from one event (mean) | 8.0 / 4.1 |
| Fully graded slips | 54; mean hits 10.48 against a summed engine probability of 10.17 |
| Slips with 13+ hits / 16 hits | 14 / 0 |
| Legs from events holding 3+ of the slip's legs | 445; hit 62.7% against 61.7% |
| Other legs | 653; hit 69.1% against 66.1% |

Legs from crowded events hit their engine probability. Spreading a slip across more events would not have raised its hit count, so the prototype applies no independence rule to Dabble. What moves a slip is the probability of each leg, which is the subject of CLA-111 and CLA-262, not of this rule.

---

## 8. Shadow output

Four record types, all JSON lines, all written under `research/` and never read by a live path until promoted. Suggested location: `research/shadow/practical_rule/`.

### 8.1 `cla268.practical_rule.leg.v1` — one row per quoted leg side

Readers: parlay builder (pool and order), pre-bet audit (status lookup by ticker and side).

```json
{"schema": "cla268.practical_rule.leg.v1",
 "tk": "KXNBA3PT-26DEC27INDDEN-INDKOUBRE10-5", "sd": "no",
 "sport": "nba", "series": "KXNBA3PT", "stat": "3PT", "cls": "PROP_CEILING_NO",
 "game": "26DEC27INDDEN", "slate": "2026-12-27",
 "unit": "26DEC27INDDEN|INDKOUBRE10", "ladder": "26DEC27INDDEN|INDKOUBRE10|3PT|no",
 "player": "...", "thr": 5,
 "a": 0.96, "b": 0.95, "mid": 0.955, "width": 0.01, "p_leg": 0.955,
 "kappa": 1.1279, "lift": 0.0417,
 "status": "ADMIT", "hard_blocks": [], "maker_check": false, "kalshi_ok": true,
 "asof": "2026-12-27T08:13:11-08:00", "tip": "2026-12-27T15:00:00-08:00",
 "y": null, "source": "tracker_d27"}
```

Ticker, prices, status and cost ratio are from today's file; `player`, `asof` and `tip` are shown for layout.

### 8.2 `cla268.practical_rule.ticket.v1` — one row per sequenced ticket

Readers: parlay builder (the ordered add list), the placer's quote loop (one stage 3 call per step).

```json
{"schema": "cla268.practical_rule.ticket.v1",
 "ticket_id": "cla268|2026-12-27|INDEP|0", "mode": "shadow", "book": "kalshi",
 "slate": "2026-12-27", "policy": "NEW_GAME_FIRST_P_DESC", "cap_rank": 0,
 "protected_picks_required": true,
 "n_legs": 8, "n_games": 8, "n_same_game_extra": 0, "n_units": 8,
 "posted_mult": 1.4761, "zone": "SHORT", "expected_paid_share": 0.995, "expected_paid_mult": 1.4687,
 "p_survive_mid": 0.6495, "p_survive_ask": 0.6775, "exp_miss": 0.42,
 "stake_usd": 5, "payout_if_hit_usd": 7.18,
 "steps": [
   {"step": 1, "tk": "KXNBA3PT-26DEC27INDDEN-INDKOUBRE10-5", "sd": "no", "sport": "nba",
    "cls": "PROP_CEILING_NO", "game": "26DEC27INDDEN", "unit": "26DEC27INDDEN|INDKOUBRE10",
    "a": 0.96, "b": 0.95, "p_leg": 0.955, "kappa": 1.1279, "tier": "NEW_GAME",
    "posted_after": 1.0417, "p_survive_after": 0.955,
    "requote_required": true, "maker_check": false, "y": null}
 ],
 "flags": [], "settled": null, "n_miss": null, "ticket_hit": null}
```

This is today's first shadow ticket (first of eight steps shown). At a $5.00 stake it pays $7.18 if clean; at its mid survival of 64.95% the expected return is $4.66, so it is a fair-priced ticket less the ask-to-mid gap and the fee.

### 8.3 `cla268.practical_rule.requote.v1` — one row per added leg and quote

Reader: pre-bet audit. Writer: the order-authorised role only.

```json
{"schema": "cla268.practical_rule.requote.v1", "control": "same_read",
 "name": "R2_BASE+samegame_unprot_no_spread_chi245", "round": 2, "n_add": 1,
 "asks": [0.98], "same_game": true, "in_scope": true,
 "rho_before": 0.9631, "rho_after": 1.0438,
 "ratio": 0.942, "naive": 1.02, "credit": 0.923, "credit_time_control": 0.948,
 "flags": ["PAYOUT_DOWN", "ADD_UNDERPAID", "SAME_GAME_ADD"],
 "verdict": "DROP_ADD", "pre_tier": "SAME_GAME"}
```

This is a real row of `shadow_requote_replay_same_read.jsonl`. `rho` is the quoted price divided by the product of asks read at the same time (the posted multiple divided by the quoted multiple), so `credit = rho_before / rho_after`. In live use `name` becomes `ticket_id` plus `step`, and the row also carries `mult_before`, `mult_after`, both posted multiples, both read times, the number of quotes and the best maker's id.

### 8.4 `cla268.practical_rule.audit.v1` — one row per ticket or slip

Readers: pre-bet audit (verdict and flags), post-mortem (miss attribution), Dabble 16-leg builder (`book = "dabble"` rows).

```json
{"schema": "cla268.practical_rule.audit.v1",
 "ticket_id": "S2026...", "book": "kalshi", "mode": "shadow", "slate": "2026-12-26",
 "stake_usd": 2.50, "protected_picks": null,
 "n_legs": 46, "n_games": 14, "n_same_game_extra": 32,
 "status_counts": {"ADMIT": 19, "BELOW_BAND": 7, "ABOVE_BAND": 0, "BLOCK_UNPROT": 3,
                   "PROT_FLOOR_SOFT": 14, "PAD_NOBID": 3},
 "posted_mult": 412.0, "zone": "LONG", "p_survive_ask": 0.0024,
 "n_admit": 19, "p_survive_admit_core": 0.147,
 "verdict": "BLOCK", "flags": ["BELOW_BAND", "BLOCK_UNPROT", "PROT_FLOOR_SOFT", "PAD_NOBID"],
 "settled": true, "n_miss": 5, "miss_by_status": {"BELOW_BAND": 2, "PROT_FLOOR_SOFT": 3},
 "lost_only_on_nonadmit": true, "admit_core_hit": true}
```

The values in this example are made up to show the layout. A Dabble row adds `"book": "dabble"` and uses the flags `DABBLE_NOT_16`, `SAME_PLAYER_ON_SLIP`, `NON_CORE_SPORT`.

### 8.5 Today's shadow files and the registered forward test

- `shadow_legs_2026-12-27.jsonl`: 1,295 leg rows from quotes logged 6:08–8:13 AM PT, all before their games start. Status counts: `ADMIT` 359 (319 NBA NO ceilings, 40 NHL), `BELOW_BAND` 423, `BLOCK` 445 (standard YES props awaiting a protected twin), `PAD` 60, `WIDE` 8. The admitted legs span 19 games and 162 players.
- `shadow_tickets_2026-12-27.jsonl`: 11 tickets, 84 legs, each player used once. Ten tickets have 8 legs and one has 4. Posted multiples run 1.48x to 2.60x. At $5.00 each the shadow stake is $55.00; nothing was placed.
- **Registered before any result:** expected leg hits 76.9 of 84; expected clean tickets 5.7 of 11. Seventy-one or fewer leg hits (about 2.3 standard deviations low if legs were independent) counts against the sequencer. One slate cannot pass anything.

---

## 9. Unit-test examples

These are the cases in `tests/test_cla268_practical_rule.py`. Expected values were produced by the `jq` stages or worked by hand from the definitions.

Fixtures in `tests/`: 57 of today's quotes from 6 NBA and NHL games covering five statuses (27 `ADMIT`, 12 `BELOW_BAND`, 7 `BLOCK`, 6 `PAD`, 5 `WIDE`), which stage 2 turns into 3 six-leg tickets; the 30 in-scope quote records; and 6 real tickets (29 ticket-legs) whose audit verdicts are 1 `PASS`, 3 `ADVISE` and 2 `BLOCK`.

| Case | Input | Expected |
|---|---|---|
| Band edges | asks 0.84, 0.85, 0.99, 1.00 with a 1¢ book | `BELOW_BAND`, `ADMIT`, `PAD` (cost ratio 1.50), `ABOVE_BAND` |
| Padding line | ask 0.98 / bid 0.97; ask 0.97 / bid 0.96 | cost ratio 1.2532 → `PAD`; 1.1697 → `ADMIT` |
| Wide book | ask 0.94 / bid 0.89 | `WIDE` |
| Protected floor | protected YES at 0.95; at 0.96 (1¢ book) | `PROT_FLOOR_SOFT`; `ADMIT` |
| Unprotected YES prop | `KXNBA3PT` YES at 0.86 / 0.84 | `BLOCK`, `hard_blocks = ["yes_prop_without_prot"]` |
| Capped player | best unit in a game at its exposure cap | next unit in that game is taken; no tighter rung of the capped player appears |
| Same player and stat | base holds a rung; candidate is another rung on that stat | tier `SAME_PLAYER_SAME_STAT`; never added |
| Padded pool | a `PAD` leg in the pool | skipped by default; taken with `include_pad=True` |
| Sequencer parity | `tests/fixture_quotes.jsonl` | equals `tests/expected_stage2.jsonl` |
| Re-quote, same game | ratio 0.968, added ask 0.98 | credit 0.948; `DROP_ADD` |
| Re-quote, clean | ratio 1.0623, added ask 0.94, maker present | credit 0.9986; `KEEP` |
| Re-quote, maker gone | ratio 1.0166, added ask 0.99, maker absent | credit 1.0064; `RECHECK` |
| Re-quote, same-read control | quoted 1.3097x on 1.3106x posted, then 1.3193x on 1.3374x posted, added ask 0.98 | credit 0.987, ratio 1.007; `KEEP` |
| Audit parity | six real tickets in `tests/fixture_tickets.jsonl` | equals `tests/expected_audit.jsonl` |
| Dabble | slip of 15 legs; slip of 16 legs | `BLOCK` with `DABBLE_NOT_16`; `PASS` |
| Protected Picks off | any Kalshi ticket with `protected_picks=False` | `BLOCK` with `PROTECTED_PICKS_OFF` |

What the fixtures do not cover: base legs, the exposure cap, the same-read control, the Protected Picks flag and Dabble mode have no `jq` counterpart, so they rest on hand-worked cases only. The quote fixture also holds no ladder with two admitted rungs, so the safest-rung rule is exercised by the capped-player case alone.

---

## 10. Promotion criteria

Everything is shadow today. A component moves forward only on data dated after 2026-12-27.

| Component | Promote when | Kill when |
|---|---|---|
| Stage 1 status as the booster pool filter | 20 new slates: admitted legs hit within 1.0 point of `p_leg` (date-clustered SE 0.8 or less), and Brier at the mid no worse than at the ask | Admitted legs run more than 2.0 points under `p_leg` with z of −2.5 or lower |
| Stage 2 sequencer as the builder's add order | 20 new slates and 200+ shadow tickets: clean share within 6 points of mean `p_survive_mid` (two SEs at the 13-point date spread seen here), and rank 1–2 tickets hold mean `p_leg` of 92% or more | Clean share more than 8 points under expectation over the same sample |
| Team-level and protected legs in the pool | The tracker must first log NBA/NHL/NFL totals, spreads and `*PROT` quotes pre-game; then 500+ admitted legs of each kind on 10+ dates within 1.5 points of `p_leg` | — (cannot be tested from current files) |
| Protected floor line at 96¢ | 300 protected YES legs at 96¢+ on 10+ new dates hitting 95%+, and 300 at 85–95¢ running 3+ points under their ask with z of 2.5+ | Legs at 85–95¢ hit within 1.5 points of ask over that sample |
| Stage 3 re-quote guard | 100 before/after quote pairs on 5+ slates, each with the posted multiple read in the same second, pre-game legs only, collected by the order-authorised role: `DROP_ADD` on half or more of same-game adds and `KEEP` on 80%+ of clean new-game adds | The guard returns anything other than `KEEP` on under 2% of adds (nothing to catch), or same-game adds are kept as often as new-game adds |
| Lowest-ask-first order (lead from 7.5) | Repeats on 20 new slates: clean share above expectation with z of 2.5+, positive in both halves | Excess inside ±3 points |
| Stage 4 audit as a pre-bet gate | Already consistent with the standing rules for its two hard checks (unprotected YES prop, Protected Picks off). The soft flags stay advisory until the rows above pass | — |
| Dabble checks | No test needed; they restate the standing rule | — |

Sample-size note: clean-share differences had a date-clustered SE of 3.2 points on 17 dates, a spread of about 13 points per date. Twenty dates give an SE near 3 points, which is why the survival tests use a 6-point band.

---

## 11. Caveats

- **Coverage.** The Kalshi-eligible replay is NBA and NHL player NO ceilings. The quote panel holds no pre-game NBA/NHL/NFL team totals or spreads and no protected series, so "independent extreme tail totals" and "protected star floors" are tested only through placed tickets (7.8, 7.9), NCAAB game lines (7.2) and the quote experiment (7.7). NFL, NCAAF and MLB are not shown.
- **The replay tickets were never placed.** They use the last pre-game quote per leg. Size was not checked, and no fill or fee enters the return column.
- **Thresholds were set on overlapping dates** by earlier briefs. Dec 26 is one slate (14 tickets). Treat section 7 as a specification check; the forward clock starts today.
- **The quote-experiment table is 30 rows from one evening**, most with legs in play, and it reuses the per-variant ratios recomputed by CLA-266. It demonstrates the guard's logic; it does not validate its thresholds (0.95, 0.97), which are set by judgment.
- **Python was not executed.** The port and tests are unverified until someone runs them.
- **"Protected Picks" has two meanings on disk.** The ledger's flag counts `*PROT` legs; GB-145 line 9 uses the name for the one-miss collection (CLA-207). The audit takes `protected_picks` as an input and blocks when it is false; which meaning it carries is the owner's call.
- **Ungraded legs** (85 admitted legs in the panel) were dropped before tickets were built. That uses whether an outcome exists, not its value.
- **Ticket-leg rows in 7.8 repeat legs** across tickets from the same slate; the fold table counts tickets, which do not repeat.
- **Selection in 7.8 and 7.9.** Those are legs a builder chose, under builders that changed several times.

---

## 12. Files

All under `research/claude_architect/reports/CLA-268_scripts/`.

| File | Content |
|---|---|
| `stage1_leg_features.jq`, `stage2_sequencer.jq`, `stage2b_addon_tiers.jq`, `stage3_requote_guard.jq`, `stage4_ticket_audit.jq`, `stage4_ticket_postmortem.jq` | The stage programs as executed (single-line `jq`; paste inline, since `jq -f` is refused in this runner) |
| `replay_policies.jq`, `replay_metrics.jq`, `replay_variants.jq`, `bt_walkforward_calibration.jq`, `dabble_slip_audit.jq`, `prot_floor_bands.jq` | Backtest programs for sections 7.2–7.5, 7.9 and 7.10 |
| `stage1_legs_panel.jsonl` | 34,514 leg rows, Dec 3–26 (`leg.v1`, graded) |
| `replay_tickets.jsonl` | 537 replay tickets with legs and outcomes (214 rule, 213 same-game, 16 tighter-rung, 94 NCAAB) |
| `shadow_legs_2026-12-27.jsonl`, `shadow_tickets_2026-12-27.jsonl` | Today's shadow rows, ungraded |
| `stage3b_requote_guard_same_read.jq`, `shadow_requote_replay_same_read.jsonl` | The guard with the same-read control and its verdicts on the 30 in-scope quote records (`requote.v1`); this is the version reported in 7.7 |
| `shadow_requote_replay.jsonl` | The same 30 records under the time-interpolated control (`stage3_requote_guard.jq`) |
| `shadow_ticket_audit_replay.jsonl` | Audit rows for the 413 real tickets (`audit.v1`, settled) |
| `cla268_practical_rule.py` | Python port (standard library only). **Not executed** |
| `tests/` | Fixtures produced by the `jq` stages and `test_cla268_practical_rule.py`. **Not executed** |
| `README.md` | Commands to regenerate each output, and check values |

To grade today's shadow files once results post: join `shadow_tickets_2026-12-27.jsonl` steps to graded outcomes by `tk` and `sd`, fill `y`, `n_miss` and `ticket_hit`, and compare with the registered values in 8.5.
