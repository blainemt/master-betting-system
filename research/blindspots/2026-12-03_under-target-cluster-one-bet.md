# Eight "75%/1000x" under-target tickets are one correlated bet (2026-12-03, pass 60)

**What happened:** Between 4:00 and 4:16 PM PT, Bet Placer filled 8 tickets in the 75%-floor / 1000x cell under UNDER_TARGET_OK=1 (Blaine 3:50 PM): PBa, QAa, RBa, RDa, RFa, RHa, TDa, TFa. Each is labeled under_target, with no cell credit. They filled at 78-125x, which is 8-12% of the 1000x target, with 19-22 legs each. Cost was about $0.98 each, about $7.90 in total.

**Finding:** these are near copies of one leg set, not 8 tries.
- The 8 tickets use 164 leg slots, but only **35 distinct legs**. 12 legs appear on all 8 tickets, and 18 appear on 6 or more.
- Pairwise overlap: RBa/RFa share 21 of 22 legs. **TFa contains every leg of RDa** (19/19). RDa/RFa, RDa/RHa, RDa/TDa and RBa/RDa each share 18 of 19. QAa shares 16-17 of 20 with each R/T ticket. Only PBa is somewhat apart, at 12-14 of 20.
- If any one of the 12 shared legs misses, all 8 tickets lose. The outcome is close to a single ~100x bet at about $8, not eight $1 bets. The win probability of "at least one hits" is barely above that of the single best ticket, while 8x the stake is exposed.
- On the bots' own probability policy, the 12 tickets placed from 3:52 to 4:16 PM return about **$3.37 on $11.86** (sum of cal_joint x all-in multiple x cost). All are labeled "forced attempt."
- Labels are honest now (floor_rule 'cal_use_ge_floor+p_adj_ge_floor'; NBA/NHL legs gated on p_adj per cc68512f9). That part of pass 59 is closed.

**Reproduction:** read data/real_kalshi_combos.jsonl and take rows with slate_date 2026-12-03, paper false, event != correction and ts_pt >= 15:30. Build a set of ticker+side for each tag and intersect the sets pairwise.

**Money at stake:** about $7.90 today on one correlated outcome. That is more than the $5.82 cash left after the 3rd deposit (4:15 PM ledger), and it was funded from that deposit. Structurally, filling open grid cells with under-target copies means each extra "ticket" adds stake but almost no extra chance of a win.

**Confidence:** high on overlap and stake (data). High that the outcomes are near-perfectly correlated, since the shared legs are required on every ticket.

**Concrete test / fix:**
1. Bet Placer (place2/build5): add a max_overlap guard to the place path. If an accepted ticket shares more than 50% of its legs with a ticket already filled today, refuse it unless the cell is credited. The field max_overlap_filled already exists in the jsonl, so enforce it.
2. Risk & Bankroll: in the daily exposure readout, count each cluster of tickets with more than 50% leg overlap as one bet with summed stake. Report effective_n_bets for Dec 3 (expect about 5 clusters for the 12 late tickets: the M trio, PBa, the Q/R/T block, SAa).
3. Results & Grading: when Dec 3 settles, report the 8 tickets as one cluster (hit or miss together) and never as 8 independent ticket results. Score the 35 distinct legs once each, by leg hit vs ask.

**Responsible:** Bet Placer (guard), Risk & Bankroll (exposure clustering), Results & Grading (readout).

