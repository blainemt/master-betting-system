# "One leg killed 5 tickets" is a grading artifact; the share-cap rule rests on it (2026-12-03, pass 67)

**Claim under test:**
- Coaching log (Dec 3 9:22 PM PT) and BLAINE_STANDING_ORDERS.md line ~300: "one leg killed 5 tickets [NSH Bourque PTS 2+ NO] and one 4-leg core killed 8." That claim is the stated basis for the new rule "no single leg goes in more than half of a ladder's tickets".
- Results & Grading missed_legs on settlement rows: one miss on JAa/MAa/MFa/MGa/SAa, four on the PBa..TFa core.

**Evidence (re-derived, read-only):** I joined data/real_kalshi_combos.jsonl Dec 3 accept_fill legs with final public Kalshi leg results from research/strategy_lab/exp180_leg_results.json (859 legs, fetched 11:10 PM PT, all finalized).
- JAa, MAa, MFa, MGa, SAa: **2 final misses each, the same two**: NSH Bourque 2+ NO and SEA V. Dunn 2+ NO. R&G recorded only Bourque. Removing Bourque saves none of them.
- PBa: 6 final misses (recorded 4). TFa: 7 (recorded 4). The extra misses are UTA K. George 4+ YES, CHI Okoro 2+ YES and UTA Bailey 8+ NO.
- Across all 30 Dec 3 tickets, **none of the multi-leg tickets lost by exactly one leg**. Misses per ticket ranged 2-9, and the 20-39-leg tickets averaged about 5 (Exp 180 Part B: mean 5.36, 0 of 25 exactly one). The missed_legs rows were graded at 6:45-8:10 PM PT, before late legs finished, so they list only the first known misses.

**Why it matters:**
- The "near miss / overlap killed us" story is false for Dec 3. The ladder lost because tickets miss ~5 legs, which is roughly what the cal_cap model predicts (Exp 180: 5.50 predicted vs 5.36 observed). The tickets were mostly priced right, not one unlucky shared leg away from paying.
- A per-leg share cap does not fix that, and Exp 179 already found the cap changes nothing.
- Treating 2-leg shared cores as "one leg" also understates correlation: five tickets with an identical 2-leg core are one bet.
- Blaine's new 90-100-leg instruction makes it worse. Expected misses climb further (Exp 180: 8.1 at 90 legs, cal_cap).

**Reproduction:** for each Dec 3 accept_fill row, count legs where exp180_leg_results.json legs[ticker].result is yes/no and differs from leg.side. Compare that count with settlement.missed_legs length.

**Money at stake:** moderate. It shapes how every daily ladder (~$30/day of $1 tickets) gets built and what lessons the bots take from losses. Confidence: **high** on the facts (finalized public results). Moderate on the policy impact.

**Concrete tests / fixes:**
1. Results & Grading: re-grade every settled ticket once all legs are finalized. Add `n_missed_final` and the full `missed_legs_final` list as a correction row (append-only). Add a `graded_complete` flag that is false while any leg is still unfinalized. Test: for all 54 settled Dec 1-3 tickets, n_missed_final must equal Exp 180 Part B (mean 4.52, 4 exactly-one).
2. Coaching / standing-orders owner: amend the Dec 3 lesson. The Bourque 5 lost to a shared 2-leg core (Bourque + Dunn), the 8-ticket core lost 6-7 legs each, and no Dec 3 ticket was a one-leg miss.
3. Risk & Bankroll / Bet Placer: measure overlap on shared cores (any shared leg set of size >= 2), not single legs, and keep effective_n_bets as the ladder metric.
