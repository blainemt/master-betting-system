# Compliance check: tickets placed after Dec 8 3:42 PM PT (Correlation Analyst, Dec 9 2026 PT)
Rules checked: (1) at most 3 tickets per distinct leg per slate; (2) a leg enters a ticket only if its calibrated p is above its ask. Source: `data/real_kalshi_combos.jsonl` (`leg_grades`, accept_fill, `dec08_hp/pp3.py` rows), script `compliance2.py`. Paper analysis only.

## Tickets after the cut (7), all lost
| Ticket | Placed (PT) | Legs | Hit / miss | Max tickets per leg (that ticket's legs, Dec 8 slate) | Legs with calibrated p logged | Calibrated p > ask |
|---|---|---|---|---|---|---|
| QBa | 4:36 PM | 22 | 13 / 9 | 3 | 22 of 22 | 0 of 22 (mean cal 0.763 vs mean ask 0.782; joint cal 0.0019 vs joint ask 0.0034) |
| FW1 | 6:02 PM | 42 | 40 / 2 | 6 | 3 of 42 | 2 of 3 |
| FW2 | 6:05 PM | 36 | 35 / 1 | 6 | 3 of 36 | 2 of 3 |
| FW3 | 6:10 PM | 34 | 32 / 2 | 6 | 3 of 34 | 2 of 3 |
| FX1 | 6:21 PM | 77 | 71 / 6 | 3 | 0 of 77 | not logged |
| FX2 | 6:58 PM | 47 | 42 / 5 | 3 | 0 of 47 | not logged |
| FX3 | 7:00 PM | 34 | 30 / 4 | 3 | 0 of 34 | not logged (live in-game legs, ask only) |

## Rule 1: 3 tickets per leg
- Among the seven post-cut tickets, no leg appears in more than 3 of them (max 3; QBa max 2).
- Counting all 16 tickets placed on Dec 8 (the slate), one leg exceeded the cap: `KXNCAAMBSPREAD-26DEC08SUUWASH-WASH32:no` (Washington -32 spread NO) was on 6 tickets: BBa 2:04 PM, BGa 2:24 PM, DAa 3:06 PM (before the cut) and FW1, FW2, FW3 (6:02–6:10 PM). FW1–FW3 therefore broke the cap on that one leg (4th–6th ticket). The leg hit. Dec 8 distinct legs: 367; 188 used once, 92 twice, 86 three times, 1 six times.
- Verdict: cap followed on 4 of 7 post-cut tickets (QBa, FX1–3); FW1–3 each carried one over-cap leg (1 of 34–42 legs).

## Rule 2: calibrated p beats ask
- Auditable only on 31 of 292 post-cut legs (QBa's 22 plus 9 on FW tickets); the other 261 FW/FX legs have an ask but no calibrated p in the ticket log, so the rule cannot be confirmed or refuted for them.
- QBa: violated on all 22 legs (21 legs had cal 0.02 below the ask, one equal). Result: 13 hit / 9 missed vs 4.8 expected misses at ask. It lost on NCAAB total YES legs (tickers IUINKSU-161, JKSTTEX-145, NWSTGC-134, PURWIS-131, SDAKMONT-128 and others) plus BRAD +2 spread YES.
- FW tickets: the 6 FW legs with calibrated p above ask all hit (calibrated 0.866 vs ask 0.835 average, n 6, too few to read); 25 legs with cal <= ask hit 16 of 25 (64%) across the post-cut group (mostly QBa).
- Pre-cut Dec 8 tickets (9) for contrast: all 344 legs had cal <= ask (mean cal 0.832 vs ask 0.869), hit rate 0.811, 65 misses vs 44.9 expected at ask.

## How the post-cut tickets did
- All 7 lost. Priced legs: 292 slots, 263 hit (90.1%) vs mean ask 0.898; 29 misses vs 29.7 expected at ask (on 162 distinct legs: 18 misses vs 17.6 expected). So leg pricing was about right; the tickets are 22–77 legs long, so joint win probability was small by construction (QBa naive calibrated joint 0.19%).
- Shared misses: Dvassell (SAS) steals 3+ NO missed in all three FW tickets; SEA/SJ NHL goal/assist NO legs (Melanson goal, Dunn goal, Graf and McElebrini assists) missed across FW/FX tickets; NCAAB spread legs (Arkansas -26 NO, DePaul -21 NO) missed on FX tickets. Concentration is still visible: 3 of 7 tickets lost to the same steals leg, 5 of 6 FW/FX tickets (all but FW2) lost at least one of the same SEA/SJ NHL legs.
