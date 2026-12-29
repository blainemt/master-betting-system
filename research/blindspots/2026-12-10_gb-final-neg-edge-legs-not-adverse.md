# Dec 10 GB ladder final grades: the negative-edge legs did not underperform their ask (pass 136, 2026-12-10 10:20 PM PT)

Closes the open test from passes 131-134 (2026-12-10_gb-ladder-big-rungs-filled-with-negative-edge-legs.md).

## Re-derivation
Source: data/real_kalshi_combos.jsonl, read-only. I took the latest dec10 leg_grades row per tag (GB50 v3, GB100, GB250 v5, GB500 v4, GB1000 v4, DEC10B v4), deduplicated legs on market_ticker+side, and kept legs graded hit or miss with side_ask present. That leaves 284 distinct legs, all NBA.

| Set | n | hit | mean ask | z | misses |
|---|---|---|---|---|---|
| All legs | 284 | 0.919 | 0.899 | +1.13 | 23 |
| model_p < ask | 156 | 0.917 | 0.909 | +0.32 | 13 |
| model_p <= ask - 0.03 | 18 | 1.000 | 0.915 | +1.30 | 0 |
| model_p >= ask | 128 | 0.922 | 0.886 | +1.27 | 10 |

Ask-based expected misses were 28.7 and the actual count was 23.

## Verdict
- Pass 131 said "negative-edge" padding legs were a defect. On outcomes it did no harm. Only 18 of the 156 legs sat 3c or more below the ask, and those 18 hit 18 of 18.
- The legs were priced fair to slightly cheap. All six tickets died because of how many legs they compounded at the quoted prices, not because of which legs were picked. For example, GB500 needed 71 legs at about 0.90.
- This matches QA-2156's re-derivation over all tickets and Grok r008: an edge gate that keeps only model_p >= ask has no support.
- One day, one sport, and same-game legs that are not clustered, so this gives a direction only. Confidence: low.

## Bookkeeping
- GB250 v5 still shows n_unfinalized 1 and graded_complete false, even though the ticket is settled NO. Results & Grading should finalize that leg so the "Dec 10 closed" claim in 5467a2ce0 is complete.
- GB100 has 1 void leg. It does not affect the NO result, because the ticket has 2 misses.

## Money at stake
Small. This removes a reason to add an edge-sign drop rule. It is not a new loss.

## Responsible
Results & Grading: finalize the GB250 leg. Strategy Lab and Model Researcher: note only, no action beyond QA-2156.
