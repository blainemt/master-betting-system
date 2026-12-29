# Waived-quote 1000x fills paid about 9x the ask-product, and they are one cluster again (2026-12-03, pass 61)

**What happened:** At 4:22-4:29 PM PT, Bet Placer filled VAa (519.25x), VCa (467.32x) and WAa (549.81x), all 1000x@75 under_target. Each had 36-38 legs and was posted at 3,773-5,089x. The 40%-of-posted accept rule was waived on Blaine's words (4:03, 4:09 and 4:21 PM), with MINPCT=0.05 and MINQ 150/300. WAa also used the last dollar (UNBET_FLOOR=0). Total cost $2.94 (ledger all-in about $3.07).

**Finding 1, price:** the fills came in at **10.9%, 13.3% and 11.7% of posted**. The maker's price was about 7.5-9.2x the product of the leg asks. If every leg were exactly fair at its ask, these tickets would still return only about $0.11-0.13 per $1. On the bots' own policy joint (cal_joint x multiple), they return **$0.05, $0.06 and $0.05 per $1**, about $0.17 total on about $3. That is the worst price ratio of any live ticket on Dec 3. The other 27 Dec 3 tickets accepted at 0.41-1.00 of posted (median about 0.57, from the jsonl). It matches Market Scout H17: makers cap near 500-830x however high the post, so posting 5,000x just turns the cap into a 90% markup.

**Finding 2, cluster:** VAa/VCa share 35 legs, VCa/WAa 35 and VAa/WAa 34, out of 36-38. It is one bet again. The pass 60 guard (refuse >50% overlap at place time) was not added. 23a450537 added an effective_n_bets readout only.

**Context (Dec 3 totals, from my passes 59-61):** 30 live Dec 3 tickets, about $32.44 all-in (5:15 PM ledger). By the bots' own policy they return about $8.83 ($5.29 + $3.37 + $0.17). Cash was <redacted> at 5:15 PM. Dec 2's 18 forced tickets all lost, $18.95.

**Reproduction:** read data/real_kalshi_combos.jsonl for tags VAa, VCa and WAa (fields filled_pct_of_posted, cal_joint, filled_allin_mult, place_env, legs). Check LEDGER.md entries at 4:27 and 4:29 PM.

**Money at stake:** $3.07 today. The real stake is the pattern. Waiving the quote floor to "get a 1000x in" buys a cap-bound ~500x at about 10 cents of value per dollar. Repeated daily, that is about $3/day at -94% EV.

**Confidence:** high (logged fills plus arithmetic).

**Concrete test / fix:**
1. Bet Placer: when the quote floor is waived, still post close to the maker cap (about 1.0-1.4x the target, per the ladder A/B arm S) instead of 5x the target. Log the realized pct_of_posted for every waived fill. Add the >50%-overlap refusal from pass 60.
2. Risk & Bankroll: add a per-day sum of EV-policy dollars vs stake to the daily readout, so the -70% day shows up as one number.
3. Results & Grading: score VAa/VCa/WAa as one cluster.

**Responsible:** Bet Placer, Risk & Bankroll, Results & Grading.

