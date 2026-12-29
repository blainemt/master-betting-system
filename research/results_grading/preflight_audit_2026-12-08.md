# Pre-Flight audit, Dec 8 2026 slate (partial: updated 6:15 PM PT)

Source: research/preflight/REJECT_LOG.jsonl (Dec 8 rows: 121 CAUTION, 6 SWAP, 4 DROP; 8 swapped) and research/preflight/2026-12-08_{BAa,BBa,BCb,BFa,BGa,CBa,CCa,DAa,HAa}.md. Leg results from Kalshi market results. QBa, FW1, FW2 have no Pre-Flight file.

Caveat: the Pre-Flight per-ticket logs were generated at 3:41 PM PT, after BAa-DAa had already filled (1:55-3:06 PM PT), so for those tickets Pre-Flight was a post-hoc review, not a gate.

## False rejects (rejected/swapped legs that hit)
- None so far. The DROP/SWAP legs with Kalshi tickers (Martone 1+/2+ NO, CCa/candidate pool) are still pending; 7 reject-log rows have no Kalshi ticker and cannot be graded automatically.

## False passes (passed Pre-Flight, then missed)
| Ticket | Leg | Side | Verdict | Final |
|---|---|---|---|---|
| BBa | Bucknell@UMBC Over 122.5 | yes | PASS* | total 100 |
| BCb | Bucknell@UMBC Over 120.5 | yes | PASS* | total 100 |
| BFa | Bucknell@UMBC Over 119.5 | yes | PASS* | total 100 |
| BGa | Bucknell@UMBC Over 119.5 | yes | PASS* | total 100 |
| BFa | Bethune-Cookman@Virginia Over 141.5 | yes | PASS* | total 112 |
| BGa | Bethune-Cookman@Virginia Over 141.5 | yes | PASS* | total 112 |
| CBa | Bethune-Cookman@Virginia Over 133.5 | yes | PASS* | total 112 |

CAUTION legs that missed (flagged, but not rejected): BAa Evansville by 6+ NO (won by 9); BFa/BGa Syracuse by 23+ NO (won by 24); CCa Hofstra by 7+ NO (won by 10). All 4 carried the "raw model vs cal >10 pt shrink" caution.

## Counts so far (leg-slots across the 9 tickets with Pre-Flight files)
- PASS/PASS*: 59 hit, 7 missed, 192 pending
- CAUTION: 13 hit, 4 missed, 69 pending
- DROP (placed anyway): 1 pending
- UNVERIFIED (any check unverified, mostly "NCAAB: no injury/lineup feed"): 68 hit, 11 missed, 192 pending. Every Dec 8 miss so far had an UNVERIFIED check.

---

# Update 7:02 PM PT Dec 8 2026 (after CBa, DAa, HAa settled)

Sources: research/preflight/REJECT_LOG.jsonl (131 Dec 8 rows: 121 CAUTION, 6 SWAP, 4 DROP) and research/preflight/2026-12-08_{BAa,BBa,BCb,BFa,BGa,CBa,CCa,DAa,HAa}.md. Leg results come from public Kalshi market results, pulled 7:01 PM PT. Pre-Flight table rows were matched by position to the placed-file legs; all 345 leg-slots matched on name and side (0 mismatches). QBa, FW1-3 and FX1-3 have no Pre-Flight file.

## False rejects (dropped or swapped legs that hit)
- 0.
- The DROP legs with Kalshi tickers are both Porter Martone (PHI) points NO, 1+ and 2+ (candidate pool, swapped=true). Both markets are still inactive with an empty result, so they can't be graded yet.
- The 6 SWAP rows are Dabble slip C/D original legs. They have no Kalshi ticker, so they can't be graded from Kalshi.
- The placed DROP leg, CCa leg 7 Martone 2+ NO, is also still inactive.

## False passes (passed Pre-Flight, then missed)
27 leg-slots across 21 PASS* and 6 CAUTION (16 distinct leg-markets):

| Ticket | Leg | Side | Verdict | Final (Kalshi expiration value) |
|---|---|---|---|---|
| BAa | Evansville by 6+ NO | no | CAUTION | Evansville won by 9 |
| BAa | Vilardi 2+ points NO | no | CAUTION | 2 points |
| BBa | Bryant@Kentucky Over 128.5 | yes | PASS* | total 117 |
| BBa | Bucknell@UMBC Over 122.5 | yes | PASS* | total 100 |
| BCb | Bucknell@UMBC Over 120.5 | yes | PASS* | total 100 |
| BCb | Wake Forest by 42+ NO | no | PASS* | Wake won by 42 |
| BFa | Syracuse by 23+ NO | no | CAUTION | Syracuse won by 24 |
| BFa | Omaha@Texas Tech Over 130.5 | yes | PASS* | total 117 |
| BFa | Bucknell@UMBC Over 119.5 | yes | PASS* | total 100 |
| BFa | Bethune-Cookman@Virginia Over 141.5 | yes | PASS* | total 112 |
| BGa | Bethune-Cookman@Virginia Over 141.5 | yes | PASS* | total 112 |
| BGa | Syracuse by 23+ NO | no | CAUTION | Syracuse won by 24 |
| BGa | Bryant@Kentucky Over 128.5 | yes | PASS* | total 117 |
| BGa | Bucknell@UMBC Over 119.5 | yes | PASS* | total 100 |
| BGa | Wake Forest by 42+ NO | no | PASS* | Wake won by 42 |
| CBa | Bryant@Kentucky Over 121.5 | yes | PASS* | total 117 |
| CBa | Bethune-Cookman@Virginia Over 133.5 | yes | PASS* | total 112 |
| CBa | Omaha@Texas Tech Over 121.5 | yes | PASS* | total 117 |
| CBa | Delaware St. by 13+ NO | no | PASS* | Delaware St. won by 17 |
| CCa | Hofstra by 7+ NO | no | CAUTION | Hofstra won by 10 |
| CCa | Bryant@Kentucky Over 121.5 | yes | PASS* | total 117 |
| CCa | Omaha@Texas Tech Over 121.5 | yes | PASS* | total 117 |
| CCa | Wake Forest by 42+ NO | no | PASS* | Wake won by 42 |
| DAa | Bryant@Kentucky Over 121.5 | yes | PASS* | total 117 |
| DAa | Omaha@Texas Tech Over 121.5 | yes | PASS* | total 117 |
| DAa | Delaware St. by 13+ NO | no | PASS* | Delaware St. won by 17 |
| HAa | Paul George 10+ points YES | yes | CAUTION | 9 points |

No plain PASS leg has missed so far (PASS: 9 hit, 33 pending).

## Counts (leg-slots, 9 tickets with Pre-Flight files, 345 slots)
| Verdict | Hit | Missed | Pending |
|---|---|---|---|
| PASS | 9 | 0 | 33 |
| PASS* | 80 | 21 | 115 |
| CAUTION | 33 | 6 | 47 |
| DROP (placed anyway) | 0 | 0 | 1 |

Change since 6:15 PM: false passes went from 11 (7 PASS* + 4 CAUTION) to 27 (21 PASS* + 6 CAUTION). New finalized misses: Delaware St. by 13+ NO, Omaha@Texas Tech Over 121.5 and 130.5, Bryant@Kentucky Over 121.5 and 128.5, Wake Forest by 42+ NO, Vilardi 2+ NO, Paul George 10+ YES.

## UNVERIFIED checks (counted separately)
- Leg-slots with an UNVERIFIED check (mostly "NCAAB: no injury/lineup feed"): 98 hit, 25 missed, 148 pending.
- Leg-slots with no UNVERIFIED check: 24 hit, 2 missed, 48 pending. The 2 misses are Vilardi 2+ NO (CAUTION: weak opp goalie Woll) and Paul George 10+ YES (CAUTION: NBA YES CLV loses to close).
- Reject log: 66 of 131 rows mention UNVERIFIED.
- So 25 of the 27 missed leg-slots carried an UNVERIFIED check. Every NCAAB miss is UNVERIFIED because Pre-Flight has no NCAAB injury/lineup feed.


---

# Update 7:20 PM PT Dec 8 2026 (after QBa, FX1 settled)

QBa and FX1 have no Pre-Flight per-ticket file and none of their legs appear in REJECT_LOG.jsonl, so Pre-Flight never gated them. Their 4 missed legs are ungated misses, not false passes:
- QBa Bradley by 2+ YES (0.52): Green Bay won 70-60.
- QBa UTRGV@Texas State Over 116.5 (0.93): total 108. (Pre-Flight had CAUTIONed the same game's Over 125.5/128.5 on BBa/BCb/BFa, with UNVERIFIED "NCAAB: no injury/lineup feed" and raw-vs-cal shrink >10 pts.)
- QBa UTSA@SMU Over 155.5 (0.61): total 149.
- FX1 CHI@PIT Under 7.5 goals (live_ingame, 0.93): final 5-3 = 8.

Counts unchanged from the 7:02 PM update: false rejects 0; false passes 27 leg-slots (21 PASS*, 6 CAUTION). New ungated misses: 4 (QBa 3, FX1 1). Gap: tickets placed by the 6-7 PM waves (QBa, FW1-3, FX1-3) bypassed Pre-Flight entirely.


---

# Update 9:15 PM PT Dec 8 2026 (after FX2, FX3 settled)

FX2 and FX3 have no Pre-Flight per-ticket file, and their missed leg (Maine@DePaul DePaul by 21+ NO, KXNCAAMBSPREAD-26DEC08MEDEP-DEP21, live_ingame) is not in REJECT_LOG.jsonl. That makes 2 more ungated miss slots (6 so far: QBa 3, FX1 1, FX2 1, FX3 1). False rejects: still 0. False passes: still 27 leg-slots.


---

# Final update 10:25 PM PT Dec 8 2026 (all Dec 8 legs finalized; FW1, FW2, FW3 settled)

Every leg on all 16 Dec 8 tickets is now finalized on Kalshi. Counts below are recomputed from the latest leg_grades rows, matched to the Pre-Flight per-ticket tables by market type, line and side (NCAAB) or player name (props). Confidence: moderate, because 92 leg-slots on the 9 Pre-Flight tickets could not be matched one-to-one to a Pre-Flight row (most are NCAAB totals whose placed line differs from the line Pre-Flight checked).

## False rejects: 0
- The only DROP verdict on a placed ticket (CCa Porter Martone 2+ points NO) graded void, so it is neither a false reject nor a false pass.
- The SWAP rows in REJECT_LOG.jsonl are Dabble slips (dabbleC/D_1530), not Kalshi tickets, so they are not graded here.

## False passes (9 Pre-Flight tickets, final)
| Verdict | Hit | Missed |
|---|---|---|
| PASS | 36 | 6 |
| PASS* | 124 | 23 |
| CAUTION | 51 | 12 |
| DROP (placed anyway) | 0 | 0 (1 void) |
| Not matched to a Pre-Flight row | 68 | 24 |

- False passes: 41 matched leg-slots (6 PASS, 23 PASS*, 12 CAUTION), plus 24 missed leg-slots that could not be matched to a Pre-Flight row.
- The 6 plain-PASS misses are all NHL points NO: BAa Brady Tkachuk (3 pts), BAa Seth Jarvis (2), HAa Matthew Tkachuk (3), HAa Jack Drury (1+ line, had 1), HAa Nick Suzuki (2), HAa Victor Olofsson (2).

## UNVERIFIED checks (counted separately, matched slots only)
- With an UNVERIFIED check: 159 hit, 32 missed.
- Without: 52 hit, 9 missed, 1 void.

## Tickets that skipped Pre-Flight (ungated misses, final)
7 tickets, 29 missed leg-slots: QBa 9, FX1 6, FX2 5, FX3 4, FW1 2, FW2 1, FW3 2.
- FW1/FW2/FW3 shared miss: Devin Vassell 3+ steals NO (0.86, market_fallback); Vassell had 3.
- FW1: Jacob Melanson 1+ goal NO (0.93, market_fallback); he scored. FW3: Vince Dunn 1+ goal NO (0.85, market_fallback); he scored.

