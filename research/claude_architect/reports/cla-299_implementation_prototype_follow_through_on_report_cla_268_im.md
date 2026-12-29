# CLA-299 — Follow-through on CLA-268: the "Practical rule from the experiments" prototype (GB-145), version 2

**Role:** Claude Architect, parallel worker 5 · **Written:** 2026-12-27, 2:06–2:28 PM PT · **Mode:** research, spec and prototype only
**Parent report:** `cla-268_implementation_prototype_practical_rule_from_the_experiments.md` (written 8:56–9:35 AM PT the same day)
**Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB only. No database was opened, no quote request or order was sent, no production file was edited, nothing was committed. No result for any game dated December 27 or later was opened.

---

## 0. Summary

CLA-268 turned the four-bullet GB-145 rule into a four-stage prototype (label legs, sequence tickets, judge re-quotes, audit tickets). It left six items open. This brief closes five of them and reports the sixth as blocked.

1. **The sequencer had a real defect, now fixed.** In CLA-268 a leg cut from a ticket by the 8-leg cap was never offered to a later ticket. The version 2 sequencer offers it again. On the same 17 slates (Dec 3–26) it builds **328 tickets from 2,445 legs, against 214 tickets from 1,522 legs**, and uses 95% of the admitted players instead of 59%.
2. **The extra tickets are calibrated.** Version 2 legs hit 91.3% against a mean mid of 90.7% (Brier 0.0783 at the mid and at the ask). Tickets came through clean 169 times against 163.1 expected at mids (+1.8 points, date-clustered SE 2.1). The gain in leg quality at an equal ticket count is small (+0.2 to +0.6 points of leg probability); the main gain is 114 more tickets from the same pool.
3. **The "lowest ask first" lead from CLA-268 is not supported.** It was +7.6 points of clean tickets (z 2.2). It is +13.2 and +8.9 in the first two date blocks and −0.7 and −2.3 in the last two. Under the fixed sequencer it falls to +3.3 (z 1.3). Fifteen ticket policies have now been tested across the two briefs; none clears the multiple-testing bar (z 2.94) or the standing promotion bar (forward t of 3.0).
4. **The 96¢ line for protected YES floors does not rest on two dates.** In the 85–95¢ band, placed protected floors hit 4.5 to 7.0 points under their ask on every date that has 46 or more legs (Dec 21, 23, 25, 26). Pooled: 492 legs, hit 84.6% against a 90.1¢ ask. Floors asked 96¢ or more hit 91 of 91. A second ledger agrees on the three large dates it covers.
5. **One audit number separates the real tickets that won from those that did not.** Of 413 fully priced real tickets, 379 carried two or more expected misses at their own asks. They took $673.00 of the $744.67 staked and returned $0: no win in any of five periods, against 4.4 expected at asks in total. The other 34 tickets won 7 times and returned $59.06 on $71.67. Version 2 of the audit writes this count on every ticket as `exp_miss` with the flag `EXP_MISS_GE_2`.
6. **The fixture gaps are closed in `jq`.** Capped rungs, capped players, base tickets, same-game adds, the same-read re-quote control, the Protected Picks switch and Dabble's 16-leg check now each have an executed `jq` stage and a fixture. A capped rung removes the whole player; the tighter rung is never offered (section 3.2).
7. **The forward test is registered but cannot be graded by a research worker.** The standing order says results for games from December 27 onward are not to be opened for research. Today's version 2 shadow file holds 21 tickets and 162 legs (expected leg hits 145.9, expected clean tickets 9.6). It stays ungraded until the owner says otherwise.
8. **Python still has not run.** `python3` is refused in this runner. The version 2 port and its tests are written against the `jq` outputs and are unexecuted (section 2.2).
9. **Nothing is promoted.** Every component stays in shadow. Promotion tests are in section 11.

**Not shown:** NFL, NCAAF and MLB legs, and NBA/NHL team totals and spreads, are still absent from the pre-game quote panel. The ticket replay therefore covers NBA and NHL player NO ceilings only, as in CLA-268. Protected floors are tested only through placed tickets.

---

## 1. What CLA-268 left open and what was done

| Open item in CLA-268 | Work here | Outcome | Section |
|---|---|---|---|
| Legs cut by the 8-leg cap were not offered again ("known simplification") | Rewrote stage 2 to re-offer them; replayed both versions | 328 tickets against 214; calibrated | 3 |
| Lowest-ask-first lead (z 2.2) carried as a shadow lead | By block, leave-one-date-out, under the fixed sequencer, and a decomposition | Not supported | 4 |
| Protected floor line at 96¢; a later brief (CLA-277) reported the haircut rests on Dec 21–22 | By date, in two ledgers | Holds on every date with 46+ legs | 5 |
| Real-ticket post-mortem explained half the losses | Added expected misses to the audit | 379 of 413 tickets had 2+ expected misses and returned $0 | 6 |
| No `jq` counterpart for base legs, exposure caps, same-read control, Protected Picks flag, Dabble mode; no ladder with two admitted rungs in the fixture | Wrote the stages and fixtures; ran them | All run in `jq` | 3.2, 7, 10 |
| Forward test registered on the Dec 27 shadow file | Not graded (standing order). Version 2 tickets registered beside it | Waiting on the owner | 9 |
| Python port never executed | Still not executed; version 2 port written; CLA-268 port desk-checked | See 10.4 | 2.2, 10 |

Terms used below:

- **Mid:** the average of bid and ask on the selected side. It is the leg probability, `p_leg`.
- **Unit:** one player in one game. **Ladder:** one unit, one stat, one side. **Safest rung:** the rung of a ladder with the highest `p_leg`.
- **Admitted leg:** stage 1 status `ADMIT` (ask 85–99¢, book 4¢ or tighter, cost ratio 1.25 or less, not blocked) on a sport other than NCAAB.
- **Clean ticket:** every leg hit. **Expected misses:** the sum over legs of one minus the leg probability.
- **Posted multiple:** 1 divided by the product of the leg asks.
- **Build rank:** the order in which tickets are built on a slate; rank 0 is built first.

---

## 2. Data, tooling and what ran

### 2.1 Sources

All inputs are extracts written by earlier briefs, read with inline `jq`.

| Source | Content | Rows used |
|---|---|---|
| `CLA-268_scripts/stage1_legs_panel.jsonl` | Stage 1 leg rows, Dec 3–26, last pre-game bid and ask, graded | 34,514 rows; 2,587 admitted units on 19 slates after dropping ungraded rows and the Dec 26 5:00 PM snapshot rows |
| `CLA-268_scripts/shadow_legs_2026-12-27.jsonl` | Today's stage 1 rows from quotes logged 6:08–8:13 AM PT | 1,295 rows, 162 admitted units, ungraded |
| `CLA-175_scripts/tl.jsonl` | Graded legs of real Kalshi combo tickets, Sep 23 – Dec 26 | 413 fully priced core-sport tickets; 778 unique protected YES legs from Dec 21 |
| `research/loss_autopsy/legs_all.jsonl` | Second ledger of placed legs, Dec 1–25 | 1,257 protected rows; used as a cross-check in section 5 |

### 2.2 What ran and what did not

- **Ran:** every number in this report comes from single-line `jq` programs executed in this session. Version 1 numbers were reproduced first (214 tickets, 119 clean against 115.8; lowest-ask-first 85 against 72.6 on 163 tickets) and match CLA-268.
- **Did not run:** `python3 -c "print(1)"` was refused ("requires approval"). `cla299_practical_rule_v2.py` and `tests/test_cla299_practical_rule_v2.py` are written against the `jq` outputs and have **not been executed**. The saved `.jq` files are copies of the programs that ran; they cannot be executed from a file in this runner (`jq -f` is refused), so each copy is a transcription.
- CLA-268's Python port also remains unexecuted. Section 10.4 gives the result of a second desk check.

### 2.3 Walk-forward design

- Every feature is the last quote before the game starts. No outcome enters a feature.
- No threshold was tuned here. Band 85–99¢, width 4¢, cost ratio 1.25, protected floor 96¢, ticket size 4–8 legs and the miss budget of 0.69 are CLA-268's values. The two-expected-miss line is CLA-277's. The 6¢ protected-floor haircut is CLA-269's.
- Date blocks as in CLA-268: Dec 3–10, Dec 11–17, Dec 18–25, and Dec 26 alone.
- Standard errors are clustered by game date unless a binomial error is named.
- **Limit:** these are the same dates the thresholds were set on. Sections 3–6 check that the logic behaves as specified and that CLA-268's leads survive closer inspection. They are not independent validation. That starts with the shadow file in section 9.

---

## 3. Stage 2, version 2 — the sequencer that re-offers cut legs

### 3.1 The defect and the fix

CLA-268 built ticket *j* from the *j*-th safest player of every game, then kept the best 8. On a 14-game slate that discards 6 players per ticket, and they were never used again.

Version 2 keeps a queue per game. Each round takes the player at the head of every queue, keeps the best 8, and removes only those 8. The other heads stay at the front for the next round.

```
sequence_tickets_v2(rows):                      # rows = stage 1 leg rows + optional config row
    cfg   = defaults {n_max 8, n_min 4, stake_usd 5.00, unit_cap 1, include_pad false,
                      allow_same_game false, capped [], exposure {}, base [], max_tickets 0}
    base  = leg rows named in cfg.base           # legs already on the ticket
    pool  = rows with kalshi_ok (plus PAD rows when include_pad), not NCAAB
    per slate:
        rep(ladder) = safest rung of each ladder; count its tighter rungs
        rep(unit)   = the ladder rep with the highest p_leg       # one leg per player
        skip a unit, with a reason, when
            ON_BASE       its player is already on the base ticket
            UNIT_AT_CAP   cfg.exposure[unit] >= unit_cap
            RUNG_AT_CAP   its safest rung is listed in cfg.capped
        # a skipped unit contributes nothing: its tighter rungs are never offered
        tier(unit) = SAME_GAME_OTHER_PLAYER if its game is on the base, else NEW_GAME
        drop SAME_GAME units unless allow_same_game
        queue(game) = its units by p_leg, highest first (ties by ticker)
        repeat:
            heads = first unit of every non-empty queue
            L     = NEW_GAME heads by p_leg, then SAME_GAME heads by p_leg; keep n_max
            stop if len(L) < n_min, or max_tickets reached (1 when a base is given)
            emit ticket (base + L); remove only the units in L from their queues
    also emit one summary row per slate: pool size, skipped units with reasons, units unused
```

What stays the same as CLA-268: one leg per game per ticket, each player used once per slate, safest rung only, ranking by mid, the miss-budget flag at 0.69 expected misses, zone shares for the paid multiple, and dollars for stake and payout.

### 3.2 The capped-rung rule

The standing rule is: when a safer ceiling rung is at its exposure cap, switch player; never move to a tighter rung on the same player. Version 1 could only cap a whole player. Version 2 also accepts a list of capped rungs (`capped`, entries of the form `ticker|side`).

When a player's safest rung is on that list, the player is skipped for the slate. The skip row records `tighter_rungs_not_offered`, the number of tighter admitted rungs on that ladder that were left alone. The queue then offers the next player in the same game. Section 10.1 shows this on a real ladder from today's quotes (Oubre's three-pointer ceiling: the 5+ rung at a 95.5% mid capped, the 4+ rung at 89.5% not offered, Siakam taken instead).

### 3.3 Replay, both versions, same pool

Pool: admitted NBA and NHL legs, graded, Dec 3–26, without the Dec 26 5:00 PM snapshot rows. Up to 8 legs, at least 4, each player used once per slate.

| Sequencer | Tickets | Dates | Legs | Share of 2,587 admitted units used | Leg hit | Leg mid | Leg ask | Brier at mid | Brier at ask | Clean | Expected at mids | Expected at asks | Clean − expected (SE) | Mean posted | Return per $1 at posted |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Version 1 (CLA-268) | 214 | 17 | 1,522 | 59% | 92.0 | 91.5 | 92.2 | 0.0724 | 0.0723 | 119 (55.6%) | 115.8 | 122.3 | +1.5 (3.2) | 1.82x | $0.99 |
| Version 2 (re-offer) | 328 | 17 | 2,445 | 95% | 91.3 | 90.7 | 91.5 | 0.0783 | 0.0783 | 169 (51.5%) | 163.1 | 173.4 | +1.8 (2.1) | 2.01x | $0.98 |

- Version 2 tickets survive as the product of their mids predicts. Dropping any one date leaves the z-score between 0.3 and 1.2.
- "Return per $1 at posted" assumes the full posted multiple and no fee. No edge is claimed. The tickets are fairly priced at their mids.
- Of the 142 unused units, 66 sit on two slates (Dec 9 and Dec 22) with admitted legs in fewer than 4 games, and 76 are left at the end of the other slates when fewer than 4 games still have a player.
- All 2,445 version 2 legs are different legs (each player once per slate).

By block, version 2:

| Block | Tickets | Legs | Leg hit / mid | Clean / expected | Difference (SE) |
|---|---|---|---|---|---|
| Dec 3–10 (7 dates) | 133 | 1,003 | 89.6 / 90.3 | 60 / 63.2 | −2.4 (2.3) |
| Dec 11–17 (5) | 89 | 651 | 92.8 / 90.8 | 50 / 45.3 | +5.3 (4.3) |
| Dec 18–25 (4) | 78 | 571 | 92.1 / 91.4 | 44 / 41.4 | +3.4 (6.4) |
| Dec 26 (1) | 28 | 220 | 92.7 / 90.6 | 15 / 13.3 | +6.2 (—) |

By sport and ask band, version 2 legs:

| Group | Legs | Ask | Mid | Hit | Brier at mid |
|---|---|---|---|---|---|
| NBA | 1,414 | 92.6 | 91.9 | 92.7 | — |
| NHL | 1,031 | 90.0 | 89.1 | 89.4 | — |
| Ask 85–89¢ | 648 | 87.4 | 86.6 | 86.6 | 0.1164 |
| Ask 90–94¢ | 1,359 | 92.1 | 91.3 | 92.5 | 0.0694 |
| Ask 95–97¢ | 438 | 95.7 | 95.0 | 94.7 | 0.0497 |

### 3.4 What re-offering buys

By build rank on the slate:

| Build rank | Version 1: tickets, legs, mid, hit, clean / expected | Version 2: tickets, legs, mid, hit, clean / expected |
|---|---|---|
| 0 | 17, 126, 95.3, 96.0, 12 / 11.9 | 17, 126, 95.3, 96.0, 12 / 11.9 |
| 1–2 | 34, 252, 94.2, 93.3, 19 / 21.8 | 34, 252, 94.3, 93.3, 19 / 22.0 |
| 3–5 | 51, 378, 92.5, 92.9, 29 / 28.7 | 51, 378, 92.9, 92.1, 29 / 29.7 |
| 6–9 | 66, 480, 90.4, 90.6, 32 / 32.0 | 66, 486, 91.3, 92.0, 35 / 34.1 |
| 10+ | 46, 286, 88.1, 90.6, 27 / 21.3 | 160, 1,203, 88.6, 89.9, 74 / 65.4 |

The first K tickets of each slate, both versions:

| First K tickets per slate | Tickets | Version 1: mean mid, expected clean, clean | Version 2: mean mid, expected clean, clean |
|---|---|---|---|
| K = 5 | 85 | 93.8, 53.3, 51 | 94.0, 54.1, 51 |
| K = 8 | 136 | 92.9, 79.5, 79 | 93.2, 81.7, 80 |
| K = 12 | 198 | 91.8, 107.9, 112 | 92.4, 112.1, 115 |

- The first ticket of a slate is identical in both versions.
- At an equal number of tickets, re-offering raises the mean leg probability by 0.2 points at K = 5 and 0.6 at K = 12. That is worth 0.8 to 4.2 more expected clean tickets. The realized difference (0 to 3 tickets) is inside the noise.
- The larger effect is depth. Version 1 ran out of tickets while 41% of admitted players were unused. Version 2 builds 8 to 36 tickets per slate (mean 19.3), and the late ones remain calibrated (rank 10+: hit 89.9% against 88.6%).
- Late tickets are riskier by construction. 146 of the 328 version 2 tickets carry more than 0.69 expected misses and are flagged. The builder should take tickets in build order and stop at the flag unless the request asks for more.

Misses per version 2 ticket: none on 169, one on 116, two on 35, three on 6, four on 2. So 116 of the 159 lost tickets (73%) lost by a single leg.

---

## 4. The "lowest ask first" lead: not supported

CLA-268 section 7.5 reported that ordering legs by lowest ask reached a 2.0x target with 5.6 legs and came through clean 52.1% of the time against 44.5% expected (z 2.2). It carried this as a lead for the shadow file. Four checks:

| Build | Tickets | Leg hit / mid | Clean / expected at mids | Difference (SE), z | z range when any one date is dropped | By block: Dec 3–10, Dec 11–17, Dec 18–25, Dec 26 |
|---|---|---|---|---|---|---|
| Lowest ask first, 2.0x target, version 1 (the CLA-268 lead) | 163 | 87.6 / 86.6 | 85 / 72.6 | +7.6 (3.5), 2.2 | 1.7 to 2.4 | +13.2, +8.9, −0.7, −2.3 |
| Same, version 2 sequencer | 360 | 87.5 / 87.3 | 173 / 161.0 | +3.3 (2.5), 1.3 | 0.9 to 1.9 | +2.9, +7.2, −0.9, +5.1 |
| Lowest ask first, 8 legs, version 1 | 214 | 88.0 / 87.3 | 98 / 84.9 | +6.1 (2.5), 2.4 | 2.1 to 2.6 | +8.2, +8.9, −1.8, +10.8 |
| Same, version 2 sequencer | 324 | 88.0 / 87.8 | 143 / 126.2 | +5.2 (2.5), 2.1 | 1.7 to 2.7 | +5.2, +7.9, +0.6, +9.2 |
| Safest first, 8 legs, version 2 (for comparison) | 328 | 91.3 / 90.7 | 169 / 163.1 | +1.8 (2.1), 0.9 | 0.3 to 1.2 | −2.4, +5.3, +3.4, +6.2 |

1. **It fades in time.** The original lead is +13.2 and +8.9 points in the first two blocks and slightly negative in the last two. The Dec 26 block is one slate.
2. **It shrinks when the sequencer defect is removed.** With re-offering, the same order and target gives +3.3 points (z 1.3) on more than twice the tickets.
3. **The legs barely beat their mid.** They hit 0.2 to 1.0 points above it. Rescaling every leg's miss probability so that expected misses equal actual misses explains 13% to 37% of the ticket excess across the four lowest-ask builds, so most of it is not leg accuracy.
4. **Where the excess comes from.** For the original lead, 12.4 tickets above expectation:
   - 4.6 come from the legs missing slightly less often than their mids say (114 misses against 122.6 expected);
   - 1.9 come from good and bad dates (misses concentrated on some slates);
   - 5.9 come from misses landing together on the same tickets within a date. The ratio of observed to expected variance of misses per ticket is 1.11 for this build and 1.09–1.14 for the other lowest-ask builds, against 0.94–1.01 for safest-first builds. On 163 tickets a ratio of 1.11 is about one standard error above 1, before any allowance for date clustering.

**Verdict:** a z of 2.2, from one of nine variants in CLA-268, that halves under a corrected builder and is absent in the later half of the sample, is noise until shown otherwise. Counting this brief, 15 ticket policies have been tested; the two-sided 5% bar across 15 tests is z 2.94, and the standing promotion bar is a forward t of 3.0. The lead stays in the ledger as tested and unconfirmed. The version 2 sequencer does not use it. Safest-first remains the order.

One practical point survives: tickets of 85–89¢ legs are calibrated too (the 648 version 2 legs in that band hit 86.6% against an 86.6% mid), so a request for a higher multiple can be met with fewer, cheaper legs without a calibration penalty. That is a pricing choice, not an edge.

---

## 5. Protected YES floors: the 96¢ line by date

CLA-268 set `PROT_FLOOR_SOFT` for protected YES floors asked under 96¢. A later brief the same morning (CLA-277) found that, across all placed protected floors under 96¢, the shortfall sat on Dec 21–22 and nearly vanished on Dec 23–26. If that held inside the 85–95¢ band, the 96¢ line would be a two-date artefact. It does not hold there.

Unique protected YES legs on real tickets from Dec 21, first appearance (`CLA-175_scripts/tl.jsonl`):

| Date | 85–95¢: legs, ask, hit, hit − ask | 96¢+: legs, hit | Under 85¢: legs, ask, hit |
|---|---|---|---|
| Dec 21 | 182, 90.0, 83.0, −7.0 | 9, 9 of 9 | 101, 79.6, 71.3 |
| Dec 22 | 9, 90.7, 88.9, −1.8 | — | 9, 82.1, 88.9 |
| Dec 23 | 121, 90.2, 85.1, −5.1 | 33, 33 of 33 | 20, 82.9, 60.0 |
| Dec 24 | — | — | 2, 81.5, 50.0 |
| Dec 25 | 48, 90.2, 85.4, −4.8 | 7, 7 of 7 | 25, 81.7, 76.0 |
| Dec 26 | 132, 90.1, 85.6, −4.5 | 42, 42 of 42 | 38, 80.3, 73.7 |

Pooled by band:

| Ask band | Legs | Dates | Ask | Hit | Hit − ask | Binomial SE | Date-clustered SE | Brier at ask | Brier at ask − 6¢ |
|---|---|---|---|---|---|---|---|---|---|
| 85–95¢ | 492 (450 NBA, 42 NFL) | 5 | 90.1 | 84.6 | −5.6 | 1.6 | 0.7 | 0.1337 | 0.1306 |
| 96¢+ | 91 (83 NBA, 8 NFL) | 4 | 97.5 | 100.0 | +2.5 | — | 0.3 | 0.0008 | 0.0074 |
| Under 85¢ | 195 (161 NBA, 34 NFL) | 6 | 80.5 | 71.8 | −8.7 | 3.2 | 1.9 | 0.2077 | 0.2009 |

- In the 85–95¢ band the shortfall is 4.5 to 7.0 points on each of the four dates with 46 or more legs. NBA floors hit 85.3% against 90.2¢; the 42 NFL floors hit 76.2% against 89.2¢.
- The date-clustered error rests on five dates and is too small to trust; the binomial error gives z = −3.4. Either way the sign is the same on every large date.
- A 6¢ haircut improves the Brier score below 96¢ and worsens it at 96¢ and above. The audit therefore applies it only to `PROT_FLOOR_SOFT` legs (section 6).
- The 96¢+ group hit 91 of 91 at a mean ask of 97.5¢, where about 2.3 misses were expected. That is consistent with calibration and is not evidence of an edge.

Cross-check in the second ledger (`research/loss_autopsy/legs_all.jsonl`, unique protected YES legs, which ends Dec 25):

| Date | 85–95¢: legs, ask, hit | 96¢+: legs, hit |
|---|---|---|
| Dec 21 | 187, 89.9, 83.4 | 7, 100% |
| Dec 22 | 9, 90.7, 88.9 | — |
| Dec 23 | 106, 90.3, 84.9 | 30, 100% |
| Dec 25 | 46, 89.6, 87.0 | 4, 100% |

The two ledgers agree. CLA-277's finding is reproduced when floors under 85¢ are included: in this second ledger the Dec 25 sub-85¢ floors hit 84.6% against 81.8¢ (13 legs), which pulls the "all floors under 96¢" gap toward zero on the later dates. Inside the band that the 96¢ line actually reclassifies, the shortfall is present on every date.

**What this means for the builder:** the rule from CLA-268 stands. `*PROT` stays mandatory on every YES player prop. A protected floor under 96¢ is not counted as a secure leg. It is replaced by another player's floor at 96¢ or more, or by a NO ceiling, never by a tighter rung on the same player.

**Limits:** six dates in one week; these are legs a builder chose; 92% of the band is NBA.

---

## 6. Stage 4, version 2 — the audit with an expected-miss count

### 6.1 The rule

For each ticket the audit computes a probability per leg and sums the expected misses:

- `p_leg` (the mid) when a bid is known;
- ask − 6¢ for a `PROT_FLOOR_SOFT` leg (section 5; the value is CLA-269's);
- ask − 1¢ when only an ask is stored.

Verdicts:

- `BLOCK` only for the standing rules: a hard-blocked leg (unprotected YES player prop, NO side of a protected series, non-core sport); Protected Picks off; a Dabble slip that does not have exactly 16 legs.
- `ADVISE` for any soft flag: `EXP_MISS_OVER_0.69`, `EXP_MISS_GE_2`, `PROTECTED_PICKS_UNKNOWN`, a repeated player, or any leg whose status is not `ADMIT`.
- `PASS` otherwise.

In shadow mode the verdict is written and nothing is stopped.

### 6.2 What two expected misses meant on real tickets

413 fully priced core-sport tickets, Sep 23 – Dec 26. Expected misses here use the asks alone (the ledger stores no bid), so they are a lower bound.

| Expected misses at asks | Tickets | Mean legs | Staked | Wins | Expected wins at asks | Returned | Mean misses, actual / expected |
|---|---|---|---|---|---|---|---|
| Under 0.69 | 8 | 4.9 | $8.94 | 2 | 4.89 | $4.03 | 0.88 / 0.47 |
| 0.69 to 2 | 26 | 13.8 | $62.73 | 5 | 5.53 | $55.03 | 1.58 / 1.47 |
| 2 to 4 | 97 | 24.5 | $187.13 | 0 | 3.45 | $0.00 | 3.33 / 3.20 |
| 4 or more | 282 | 41.9 | $485.88 | 0 | 0.91 | $0.00 | 6.45 / 5.86 |
| **Under 2** | 34 | — | $71.67 | 7 | 10.42 | $59.06 | — |
| **2 or more** | 379 | — | $673.00 | 0 | 4.36 | $0.00 | 5.65 / 5.18 |

By period, tickets with 2 or more expected misses:

| Period | Tickets | Staked | Wins | Expected wins at asks | Tickets under 2: count, staked, wins, returned |
|---|---|---|---|---|---|
| To Oct 31 | 19 | $61.50 | 0 | 0.10 | 8, $27.21, 2, $35.65 |
| November | 121 | $169.14 | 0 | 1.46 | 12, $18.77, 3, $14.86 |
| Dec 1–10 | 75 | $88.18 | 0 | 0.67 | 6, $6.21, 1, $1.89 |
| Dec 11–20 | 59 | $88.74 | 0 | 0.98 | 2, $7.50, 1, $6.66 |
| Dec 21–26 | 105 | $265.44 | 0 | 1.16 | 6, $11.99, 0, $0.00 |

- 92% of tickets and 90% of dollars went to tickets with two or more expected misses. None won, in any period.
- At their asks 4.4 winners were expected. The chance of none, if the asks were exact, is about 1%. The asks are not exact: these tickets missed 9% more legs than their asks imply (2,141 against 1,961.5), which is the ask-to-mid gap plus the soft protected floors of section 5.
- Twenty-two of the 379 lost by exactly one leg.
- The tickets under two expected misses returned $0.82 per $1 staked on 34 tickets, with 7 wins against 10.4 expected at asks. That is a small sample and it is not a profit; it is the only part of the book that returned anything.
- By leg count the picture is the same: 8 legs or fewer returned $34.77 on $48.09 (20 tickets, 3 wins); 9–20 legs returned $11.57 on $167.73 (97 tickets, 2 wins); 21 legs or more returned $12.72 on $528.86 (296 tickets, 2 wins).

This agrees with CLA-277's replay on a smaller ticket set (309 tickets with 2+ expected misses, $526.16 staked, $0 back). The line at 2 was set there on overlapping tickets, so this table is a confirmation on a wider sample, not an independent test.

**What it means for the builder:** every ticket the version 2 sequencer builds sits under 1.3 expected misses (0.23 to 1.27 across the 328 replay tickets; today's 21 run from 0.42 to 1.19). A request for a large multiplier should be met by more small tickets, not by one long ticket. That choice is the owner's; the audit only writes the number.

### 6.3 Dabble

Dabble mode is unchanged from CLA-268 in substance: `BLOCK` with `DABBLE_NOT_16` unless the slip has exactly 16 legs; `BLOCK` with `NON_CORE_SPORT`; `ADVISE` with `SAME_PLAYER_ON_SLIP`. It now also writes `exp_hits`, the sum of the leg probabilities supplied by the 16-leg builder. No independence check is applied, because CLA-268 section 7.10 found none is supported. These checks now run as a `jq` stage with fixtures (section 10.3).

---

## 7. Stage 3, version 2 — the re-quote guard as a pure function

No new quote records exist (research workers may not send quote requests), so the guard's thresholds are untested beyond CLA-268's 30 records from one evening. The change here is to the interface. CLA-268's `jq` stage read a precomputed credit from another brief's file. Version 2 takes one generic row per added leg and computes everything itself:

```
input:  {id, added: [{tk, ask, bid, same_game}], mult_before, mult_after,
         posted_before, posted_after, prev_best_maker_present}

naive  = 1 / product(added asks)
if posted_before and posted_after are present:           # same-read control (preferred)
    credit = (mult_after / posted_after) / (mult_before / posted_before)
    ratio  = credit * naive
else:                                                    # before/after control
    ratio  = mult_after / mult_before
    credit = ratio / naive
verdict = DROP_ADD  if ratio < 1 or credit < 0.95
          RECHECK   if credit < 0.97 or the previous best maker is absent
          KEEP      otherwise
next_action = REPLACE_WITH_NEXT_PLAYER_NEVER_TIGHTER_RUNG | REQUOTE_ONCE_THEN_DROP | CONTINUE
```

`posted_before` and `posted_after` are the posted multiples read in the same second as each quote. Flags are unchanged: `PAYOUT_DOWN`, `ADD_UNDERPAID`, `BEST_MAKER_ABSENT`, `NEAR_CERTAIN_LEG` (added ask 98.5¢ or more), `WIDE_ADDED_LEG`, `SAME_GAME_ADD`.

Two findings from the same day bear on how much this guard will fire:

- Real fills under 25x posted pay the product of the asks (CLA-311: median fill-to-posted ratio 1.00 to 1.05 under 25x). Every ticket the sequencer builds posts under 4x. So on pre-game, new-game adds the guard should return `KEEP` almost always.
- That is why the promotion test in section 11 includes a kill line: if the guard returns anything other than `KEEP` on fewer than 2% of adds, it has nothing to catch and should be removed.

---

## 8. Shadow output

Five record types, JSON lines, written under `research/` and read by no live path until promoted. The stage 1 leg row is unchanged (`cla268.practical_rule.leg.v1`).

### 8.1 `cla299.practical_rule.cfg.v1` — optional config row appended to the leg rows

Writer: the parlay builder. It tells the sequencer what is already held and what is capped.

```json
{"schema": "cla299.practical_rule.cfg.v1",
 "n_max": 8, "n_min": 4, "stake_usd": 5.00, "unit_cap": 1, "max_tickets": 0,
 "include_pad": false, "allow_same_game": false,
 "capped": ["KXNBA3PT-26DEC27INDDEN-INDKOUBRE10-5|no"],
 "exposure": {"26DEC27INDDEN|INDPSIAKAM43": 1},
 "base": [{"tk": "KXNBAPTS-26DEC27ATLSAS-ATLDDANIELS5-20", "sd": "no"}]}
```

Any field may be omitted. `capped` lists rungs at their exposure cap; `exposure` counts tickets already holding a player; `base` lists legs already on the ticket being extended.

### 8.2 `cla299.practical_rule.ticket.v2` — one row per sequenced ticket

Readers: parlay builder (ordered add list), the placer's quote loop (one stage 3 call per step).

```json
{"schema": "cla299.practical_rule.ticket.v2",
 "ticket_id": "cla299|2026-12-27|REOFFER|0", "mode": "shadow", "book": "kalshi",
 "slate": "2026-12-27", "policy": "NEW_GAME_FIRST_P_DESC_REOFFER", "build_rank": 0,
 "protected_picks_required": true,
 "n_base": 0, "n_added": 8, "n_legs": 8, "n_games": 8, "n_same_game_extra": 0, "n_units": 8,
 "posted_mult": 1.4761, "zone": "SHORT", "expected_paid_share": 0.995, "expected_paid_mult": 1.4687,
 "p_survive_mid": 0.6495, "p_survive_ask": 0.6775, "exp_miss": 0.42,
 "stake_usd": 5, "payout_if_hit_usd": 7.18,
 "base": [],
 "steps": [
   {"step": 1, "tk": "KXNBA3PT-26DEC27INDDEN-INDKOUBRE10-5", "sd": "no", "sport": "nba",
    "cls": "PROP_CEILING_NO", "game": "26DEC27INDDEN", "unit": "26DEC27INDDEN|INDKOUBRE10",
    "a": 0.96, "b": 0.95, "p_leg": 0.955, "kappa": 1.1279,
    "tier": "NEW_GAME", "game_rank": 0,
    "posted_after": 1.0417, "p_survive_after": 0.955,
    "requote_required": true, "maker_check": false, "y": null}
 ],
 "flags": [], "settled": null, "n_miss": null, "ticket_hit": null}
```

This is today's first version 2 shadow ticket (first of eight steps shown). New against version 1: `build_rank`, `n_base`, `n_added`, `base`, and per step `tier` (`NEW_GAME` or `SAME_GAME_OTHER_PLAYER`) and `game_rank` (0 = the safest player in that game; a higher number means earlier players were used or skipped). With a base ticket, the multiples, survival and flags cover base plus added legs. New flag: `HAS_SAME_GAME_ADD`.

### 8.3 `cla299.practical_rule.seqmeta.v1` — one row per slate

Reader: pre-bet audit. It proves that a capped rung led to a player switch.

```json
{"schema": "cla299.practical_rule.seqmeta.v1", "slate": "2026-12-27",
 "cfg": {"n_max": 8, "n_min": 4, "stake_usd": 5, "unit_cap": 1, "include_pad": false,
         "allow_same_game": false, "capped": ["KXNBA3PT-26DEC27INDDEN-INDKOUBRE10-5|no"],
         "exposure": {}, "base": [], "max_tickets": 0},
 "pool_units": 51, "units_skipped": 1,
 "skips": [{"unit": "26DEC27INDDEN|INDKOUBRE10", "game": "26DEC27INDDEN", "reason": "RUNG_AT_CAP",
            "safest_tk": "KXNBA3PT-26DEC27INDDEN-INDKOUBRE10-5", "sd": "no",
            "tighter_rungs_not_offered": 1}],
 "tickets": 4, "legs_used": 30, "units_unused": 20}
```

This is the summary row of the capped-rung scenario in section 10.1 (`tests/expected_stage2_v2_S1.jsonl`), with `cfg` written out in full.

### 8.4 `cla299.practical_rule.requote.v2` — one row per added leg and quote

Reader: pre-bet audit. Writer: the order-authorised role only.

```json
{"schema": "cla299.practical_rule.requote.v2", "id": "same_game_same_read_drop",
 "control": "same_read", "n_add": 1, "asks": [0.92], "same_game": true,
 "naive": 1.087, "ratio": 1.0248, "credit": 0.9429,
 "flags": ["ADD_UNDERPAID", "SAME_GAME_ADD"],
 "verdict": "DROP_ADD", "next_action": "REPLACE_WITH_NEXT_PLAYER_NEVER_TIGHTER_RUNG"}
```

A real row of `tests/expected_requote_v2.jsonl`. In live use `id` is `ticket_id` plus `step`, and the row should also carry both quoted multiples, both posted multiples, both read times and the best maker's id.

### 8.5 `cla299.practical_rule.audit.v2` — one row per ticket or slip

Readers: pre-bet audit (verdict and flags), post-mortem, Dabble 16-leg builder (`book = "dabble"` rows).

```json
{"schema": "cla299.practical_rule.audit.v2", "ticket_id": "T05_exp_miss_ge_2",
 "book": "kalshi", "mode": "shadow", "slate": "2026-12-27",
 "stake_usd": 2.5, "protected_picks": true,
 "n_legs": 25, "n_games": 25, "n_units_repeated": 0,
 "status_counts": {"ADMIT": 25},
 "exp_miss": 2.25, "exp_hits": 22.75, "p_clean": 0.0946, "posted_mult": 9.2145,
 "hard_flags": [], "flags": ["EXP_MISS_GE_2"], "verdict": "ADVISE"}
```

A real row of `tests/expected_audit_v2.jsonl`. `hard_flags` are the standing-rule blocks; `flags` are advisory. After settlement the post-mortem fields of CLA-268's `audit.v1` (`n_miss`, `miss_by_status`, `lost_only_on_nonadmit`, `admit_core_hit`) are appended unchanged.

---

## 9. Today's shadow file and the forward test

### 9.1 The standing order blocks grading

CLA-268 registered a forward test on its Dec 27 shadow tickets and wrote "to grade today's shadow files once results post…". The standing research-promotion order says: do not open results for games from December 27, 2026 onward for research. A research worker therefore may not grade either shadow file. I did not open any Dec 27 result. Grading needs the owner's explicit go-ahead, or a holdout process that the owner defines.

### 9.2 Version 2 tickets registered beside CLA-268's

`shadow_tickets_v2_2026-12-27.jsonl` was built at about 2:12 PM PT from `CLA-268_scripts/shadow_legs_2026-12-27.jsonl` only. That input was written at 9:11 AM PT from quotes logged 6:08–8:13 AM PT, all before their games. Some of today's games had started by 2:12 PM; no quote, score or result from after 8:13 AM was read. Nothing was placed.

| Quantity | Version 1 (CLA-268) | Version 2 |
|---|---|---|
| Tickets | 11 | 21 (19 of 8 legs, one of 6, one of 4) |
| Legs | 84 | 162, every admitted player once |
| Posted multiples | 1.48x to 2.60x | 1.48x to 3.27x |
| Expected leg hits | 76.9 | 145.9 (SD 3.8 if legs are independent) |
| Expected clean tickets | 5.7 at mids | 9.56 at mids, 10.28 at asks |
| Example stake at $5.00 each | $55.00 | $105.00 |
| First 8 tickets | — | 64 legs, 59.6 expected hits, 4.52 expected clean |

Registered before any result: 137 or fewer leg hits out of 162 (about 2.3 standard deviations low) counts against the version 2 sequencer. The two files draw on the same 162 players, so they are one test, not two. One slate cannot pass anything.

Tickets 7 through 19 carry more than 0.69 expected misses (0.70 to 1.19) and are flagged. The last ticket has 4 legs and 0.66.

---

## 10. Unit-test examples

Fixtures are in `CLA-299_scripts/tests/`. Every expected file was produced by the `jq` stage it tests.

### 10.1 Stage 2 scenarios

Leg fixture: `fixture_legs_v2.jsonl`, 159 of today's stage 1 rows from 9 games (121 `ADMIT`, 14 `PAD`, 12 `BELOW_BAND`, 7 `BLOCK`, 5 `WIDE`; 51 admitted units). It adds three games to CLA-268's fixture so that six ladders hold two admitted rungs, which CLA-268's fixture lacked.

Each scenario is the leg fixture plus one config row (`tests/cfg_S1.json` … `cfg_S6.json`), run through the stage 2 program; the output is `tests/expected_stage2_v2_S<n>.jsonl`. All seven were executed and checked with `jq`.

| Scenario | Config | Result | Check |
|---|---|---|---|
| S0 defaults | none | 4 tickets (8, 8, 8, 6 legs), 30 of 51 units used. Ticket 0: posted 1.6074x, survival at mids 0.5898, pays $7.79 on $5.00. Ticket 1: 1.9555x, 0.4735, $9.41, flagged over the miss budget | No player appears twice; no ticket holds two legs from one game |
| S1 rung at cap | `capped`: Oubre three-pointers NO 5+ (mid 95.5%) | Oubre skipped with `RUNG_AT_CAP`, `tighter_rungs_not_offered` 1. Ticket 0 takes Siakam NO 5+ (94.5%) from that game; posted 1.6244x, survival 0.5837 | No step in any ticket holds an Oubre leg; the 4+ rung (89.5%) is never offered |
| S2 player at cap | `exposure`: Siakam at 1 | Siakam skipped with `UNIT_AT_CAP`. Ticket 0 unchanged from S0; ticket 1 takes Nesmith rebounds NO 8+ from that game | No step holds a Siakam leg |
| S3 base ticket | `base`: Oubre NO 5+ and Daniels points NO 20+ | 1 ticket: 2 base legs + 7 added, 9 games. Posted 1.7472x, survival 0.5338, expected misses 0.605. Both base players listed as `ON_BASE` | No added leg from either base game; every tier `NEW_GAME` |
| S4 base, same-game adds allowed | S3 plus `allow_same_game` | 1 ticket: 2 base + 8 added, 9 games. Step 8 is Siakam NO 5+, tier `SAME_GAME_OTHER_PLAYER`. Posted 1.8392x, survival 0.5044 | The same-game add comes last; flag `HAS_SAME_GAME_ADD` |
| S5 padded legs allowed | `include_pad` | Pool grows to 54 units; 5 tickets, 36 legs. Ticket 0 holds 6 padded legs: posted 1.3588x, survival 0.6627 | Padded legs enter only with the switch |
| S6 small tickets | `n_max` 4, `max_tickets` 3 | 3 tickets of 4 legs: posted 1.2149x, 1.2408x, 1.2408x; survival 0.8059, 0.7849, 0.7766 | Exactly 3 tickets |

In S0, 21 units go unused because only three of the nine games have more than three admitted players; a fifth ticket would have fewer than 4 games to draw on.

### 10.2 Stage 3 cases (`fixture_requote_v2.jsonl` → `expected_requote_v2.jsonl`, executed)

| Case | Input | Control | Naive | Ratio | Credit | Flags | Verdict |
|---|---|---|---|---|---|---|---|
| `same_read_keep` | 1.3097x on 1.3106x posted, then 1.3193x on 1.3374x posted; added ask 0.98 | same read | 1.0204 | 1.0073 | 0.9871 | — | `KEEP` |
| `payout_down_drop` | 2.000x → 1.936x; added ask 0.98, same game | before/after | 1.0204 | 0.9680 | 0.9486 | `PAYOUT_DOWN`, `ADD_UNDERPAID`, `SAME_GAME_ADD` | `DROP_ADD` |
| `clean_keep` | 2.000x → 2.1246x; added ask 0.94 | before/after | 1.0638 | 1.0623 | 0.9986 | — | `KEEP` |
| `maker_gone_recheck` | 2.000x → 2.0332x; added ask 0.99; previous best maker absent | before/after | 1.0101 | 1.0166 | 1.0064 | `BEST_MAKER_ABSENT`, `NEAR_CERTAIN_LEG` | `RECHECK` |
| `underpaid_recheck` | 2.000x → 2.140x; added ask 0.90 | before/after | 1.1111 | 1.0700 | 0.9630 | `ADD_UNDERPAID` | `RECHECK` |
| `wide_leg_keep` | 2.000x → 2.120x; added ask 0.94 over a 0.89 bid | before/after | 1.0638 | 1.0600 | 0.9964 | `WIDE_ADDED_LEG` | `KEEP` |
| `same_game_same_read_drop` | 2.000x on 2.020x posted, then 2.050x on 2.196x posted; added ask 0.92, same game | same read | 1.0870 | 1.0248 | 0.9429 | `ADD_UNDERPAID`, `SAME_GAME_ADD` | `DROP_ADD` |
| `two_adds_keep` | 2.000x → 2.180x; added asks 0.95 and 0.96 | before/after | 1.0965 | 1.0900 | 0.9941 | — | `KEEP` |

The seventh case is the one the same-read control exists for: the quote rose (ratio above 1), yet the added leg was paid only 94% of its face odds.

### 10.3 Stage 4 cases (`fixture_tickets_v2.jsonl` → `expected_audit_v2.jsonl`, executed)

| Ticket | Input | Expected misses | Hard flags | Flags | Verdict |
|---|---|---|---|---|---|
| `T01_kalshi_pass` | 4 admitted legs at a 93% mid, Protected Picks on | 0.28 | — | — | `PASS` |
| `T02_protected_picks_off` | same, Protected Picks off | 0.28 | `PROTECTED_PICKS_OFF` | — | `BLOCK` |
| `T03_protected_picks_unknown` | same, flag missing | 0.28 | — | `PROTECTED_PICKS_UNKNOWN` | `ADVISE` |
| `T04_unprotected_yes_prop` | 3 admitted legs + a standard-series YES prop | 0.36 | `HARD_BLOCKED_LEG` | — | `BLOCK` |
| `T05_exp_miss_ge_2` | 25 admitted legs at 91% | 2.25 | — | `EXP_MISS_GE_2` | `ADVISE` |
| `T06_exp_miss_over_budget` | 9 admitted legs at 91% | 0.81 | — | `EXP_MISS_OVER_0.69` | `ADVISE` |
| `T07_soft_protected_floor` | 3 admitted legs + a protected floor asked 90¢ (scored at 84%) | 0.37 | — | `PROT_FLOOR_SOFT` | `ADVISE` |
| `T08_same_unit_repeat` | 4 legs, two on one player | 0.27 | — | `SAME_UNIT_REPEAT` | `ADVISE` |
| `T09_dabble_15` | Dabble slip of 15 legs | — | `DABBLE_NOT_16` | — | `BLOCK` |
| `T10_dabble_16` | Dabble slip of 16 legs, 16 players | — | — | — | `PASS` |
| `T11_dabble_repeat_player` | Dabble slip of 16 legs, one player twice | — | — | `SAME_PLAYER_ON_SLIP` | `ADVISE` |
| `T12_dabble_non_core` | Dabble slip of 16 legs, one soccer leg | — | `NON_CORE_SPORT` | — | `BLOCK` |

### 10.4 Python port and the desk check of CLA-268's port

**Version 2 port.** `cla299_practical_rule_v2.py` (512 lines, standard library only) holds `jq_round`, `sequence_tickets_v2`, `requote_guard_v2`, `audit_ticket_v2` and a command line (`--stage2 FILE [--cfg FILE]`, `--stage3 FILE`, `--stage4 FILE`). `tests/test_cla299_practical_rule_v2.py` has 30 test methods:

- equality with the seven stage 2 scenario files, the 8 re-quote rows and the 12 audit rows (floats within 1e-4, everything else exact);
- the scenario checks of 10.1;
- four hand-built cases, one of them a five-game pool in which the leg cut by the ticket-size cap leads the next ticket.

Neither file has been executed. Run `python3 -I -B -m unittest discover -s tests` from the scripts folder before any use. A failure means the port is wrong, not the `jq`.

**One defect found and fixed during this brief.** The first run of the audit stage echoed an explicit Protected Picks value of `false` as `null` in its output row. The verdict was already `BLOCK`, but the record was misleading. The stage, its expected file and the port now echo the value as given (`T02_protected_picks_off` shows `false`). The port line was changed by hand after it was written, so it is the least-reviewed line in the file.

**Desk check of CLA-268's port.** A second reader (the fork of this session) read `sequence_tickets`, `requote_guard`, `audit_ticket` and their helpers in `CLA-268_scripts/cla268_practical_rule.py` in full against the four version 1 `jq` stage files. It found no logic defect on the default paths: thresholds, sort keys, product order, rounding and verdict order match. This is a review, not a test. Six things for whoever first runs it:

1. `requote_guard` returns `control` and omits `name`, `round` and `in_scope`, which the `jq` rows carry. A whole-row comparison with `expected_requote.jsonl` would fail; the test file was not read far enough to say whether it compares whole rows.
2. The version 1 audit rows carry no `protected_picks` field in either the `jq` stage or the port, although CLA-268's section 8.4 example shows one. Version 2 writes it.
3. With `base_legs`, version 1 emits a ticket on every round, each sharing the same base. Version 2 emits one.
4. In version 1's Dabble check, two legs with no `player` field compare equal and raise `SAME_PLAYER_ON_SLIP`. Version 2 ignores missing players.
5. Version 1's Dabble sport list also accepts the labels `cbb` and `cfb`. Version 2 accepts only `nba`, `nfl`, `nhl`, `ncaab`, `ncaaf`, `mlb`; the Dabble builder must use those six labels or a college leg will be blocked as non-core.
6. The version 1 `jq` audit drops women's college basketball legs before grouping a ticket; its port leaves that filter to the caller.

---

## 11. Promotion criteria

Everything is shadow. A component moves forward only on data dated after 2026-12-27, opened with the owner's permission, and only after the owner has seen it. Any claim of an edge needs a forward t-statistic of 3.0 or more. The rows below that say "structural" claim no edge; their test is that the output stays calibrated.

| Component | Promote when | Kill when |
|---|---|---|
| Version 2 sequencer as the builder's add order (structural) | 20 new slates and 300+ shadow tickets: clean share within 5 points of mean `p_survive_mid` (two SEs at the spread seen here), tickets at build rank 10+ within 6 points, and every capped rung in `seqmeta` followed by a different player | Clean share more than 7 points under expectation over the same sample, or any ticket holding a tighter rung of a capped player |
| Expected-miss count in the pre-bet audit (structural) | Python port executed and equal to the `jq` fixtures; then 100 new tickets with the count logged before placement. `EXP_MISS_GE_2` becomes a hard stop only if the owner decides so | Tickets with 2+ expected misses win at or above their ask-implied rate over 200 new tickets |
| Protected floor line at 96¢ | Unchanged from CLA-268: 300 protected YES legs at 96¢+ on 10+ new dates hitting 95%+, and 300 at 85–95¢ running 3+ points under their ask with z of 2.5+ | Legs at 85–95¢ hit within 1.5 points of ask over that sample |
| 6¢ haircut on soft protected floors (audit only) | Brier at ask − 6¢ below Brier at ask on 300 new 85–95¢ legs across 10+ dates | Brier at ask is lower on that sample |
| Re-quote guard, version 2 interface | Unchanged from CLA-268: 100 before/after quote pairs on 5+ slates with same-second posted multiples, pre-game legs only, collected by the order-authorised role | Anything other than `KEEP` on under 2% of adds, or same-game adds kept as often as new-game adds |
| Lowest-ask-first order | Only if it repeats on 20 new slates with a forward t of 3.0+, positive in both halves | Excess inside ±3 points. Until then: not used |
| Team totals, spreads and protected legs in the sequencer pool | The tracker must first log NBA/NHL/NFL totals, spreads and `*PROT` quotes pre-game; then 500+ admitted legs of each kind on 10+ dates within 1.5 points of `p_leg` | — (cannot be tested from current files) |
| Dabble checks | No test needed; they restate the standing rule | — |

---

## 12. Multiple-testing ledger

Saved as `CLA-299_scripts/multiple_testing_ledger.jsonl`. CLA-268 tested nine ticket policies. This brief adds five and re-scores one.

| Version | New here | Tickets | Clean − expected (SE) | z | Status |
|---|---|---|---|---|---|
| Re-offer sequencer, safest first, 8 legs | yes | 328 | +1.8 (2.1) | 0.9 | Structural fix; shadow default |
| Re-offer, safest first, 2.0x target | yes | 204 | +3.4 (3.1) | 1.1 | Replay only (see caveats) |
| Re-offer, lowest ask first, 8 legs | yes | 324 | +5.2 (2.5) | 2.1 | Unconfirmed |
| Re-offer, lowest ask first, 2.0x target | yes | 360 | +3.3 (2.5) | 1.3 | Unconfirmed |
| Version 1, lowest ask first, 8 legs | yes | 214 | +6.1 (2.5) | 2.4 | Unconfirmed |
| Version 1, lowest ask first, 2.0x target | re-scored | 163 | +7.6 (3.5) | 2.2 | CLA-268 lead; unconfirmed |
| Audit flag `EXP_MISS_GE_2` | yes (line from CLA-277) | 379 | 0 wins against 4.36 at asks | — | Structural; shadow |
| Protected floor 96¢ line, by date | re-test | 492 legs | −5.6 points (binomial SE 1.6) | −3.4 | Holds in sample; one week |

Policies tested to date on this panel: 15. Two-sided 5% bar across 15 tests: z 2.94. None passes. The holdout (results from December 27 onward) is untouched.

---

## 13. Caveats

- **Coverage is unchanged from CLA-268.** The sequencer replay is NBA and NHL player NO ceilings. No pre-game quotes for NFL, NCAAF, MLB, team totals, spreads or protected series are in the panel, so independent tail-total boosters are not tested here at all, and protected floors only through placed tickets.
- **Same dates as the thresholds.** Nothing in sections 3–6 is out of sample. Dec 26 is one slate.
- **The replay tickets were never placed.** They use the last pre-game quote per leg. Size was not checked and no fill or fee enters the return column. Kalshi's fee takes about 2% more on tickets of this size.
- **Section 6 uses asks only** and tickets a builder chose under builders that changed several times. The two-miss line was set on overlapping tickets by CLA-277.
- **Section 5 is one week** of placed protected floors, 92% NBA in the 85–95¢ band. The date-clustered error there rests on five dates.
- **The fixed-payout target is not part of the version 2 stage.** In the replay, the re-offer builder with a 2.0x target and safest-first order stops a slate at the first ticket whose safest legs cannot reach the target (tickets on 9 dates against 13 for version 1). The saved stage builds by leg count only.
- **Capped rungs are skipped by player.** If a player's safest rung on his best ladder is capped, the player is dropped for the slate even when another stat of his is uncapped. That is a strict reading of "switch players".
- **"Protected Picks" still has two meanings on disk** (CLA-268 section 11). The audit takes the flag as an input, blocks when it is false and advises when it is missing. Under the one-miss meaning, note that 116 of the 159 lost version 2 replay tickets lost by a single leg; what that is worth depends on terms this brief has not seen.
- **Python was not executed**, here or in CLA-268.
- **Sport labels.** The version 2 audit recognises only the six labels `nba`, `nfl`, `nhl`, `ncaab`, `ncaaf`, `mlb`. A leg labelled any other way is treated as non-core and blocks the ticket or slip.
- **The `.jq` files are transcriptions** of the programs that ran, since a file cannot be executed in this runner.

---

## 14. Files

All under `research/claude_architect/reports/CLA-299_scripts/`.

| File | Content |
|---|---|
| `stage2_sequencer_v2.jq` | Version 2 sequencer as executed (single-line `jq`; paste inline). Input: `leg.v1` rows plus an optional `cfg.v1` row. Output: `ticket.v2` and `seqmeta.v1` rows |
| `stage3_requote_guard_v2.jq`, `stage4_ticket_audit_v2.jq` | Version 2 guard and audit as executed |
| `replay_v1_v2_build.jq`, `replay_v1_v2_metrics.jq`, `replay_dependence_check.jq` | Replay builder for the eight ticket policies, the scoring pass, and the decomposition of section 4 |
| `prot_floor_by_date_tl.jq`, `prot_floor_by_date_legs_all.jq`, `real_ticket_exp_miss_buckets.jq` | Programs for sections 5 and 6 |
| `replay_v2_tickets.jsonl` | 1,952 replay tickets with legs and outcomes, eight policies (both sequencer versions, two orders, 8-leg and 2.0x-target builds) |
| `replay_stage2_v2_panel.jsonl` | The saved stage 2 program run on the graded panel: 328 `ticket.v2` rows and 19 `seqmeta.v1` rows (parity check: 169 clean, 163.09 expected) |
| `shadow_tickets_v2_2026-12-27.jsonl` | Today's 21 version 2 shadow tickets and one summary row, **ungraded** |
| `multiple_testing_ledger.jsonl` | The rows of section 12 |
| `cla299_practical_rule_v2.py` | Python port (standard library only). **Not executed** |
| `tests/` | `fixture_legs_v2.jsonl` and scenario config and expected files for stage 2; `fixture_requote_v2.jsonl` / `expected_requote_v2.jsonl`; `fixture_tickets_v2.jsonl` / `expected_audit_v2.jsonl`; `test_cla299_practical_rule_v2.py` (**not executed**) |
| `README.md` | Commands to regenerate each output, and check values |

Inputs read and not changed: `CLA-268_scripts/stage1_legs_panel.jsonl`, `CLA-268_scripts/shadow_legs_2026-12-27.jsonl`, `CLA-268_scripts/tests/expected_stage1.jsonl`, `CLA-175_scripts/tl.jsonl`, `research/loss_autopsy/legs_all.jsonl`.
