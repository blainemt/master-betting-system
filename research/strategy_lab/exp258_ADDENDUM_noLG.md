# Exp 258 ADDENDUM — leg_grades dependency audit and no-leg_grades reruns (written 12:40 PM PT Dec 9 2026)
Separate file. No frozen file was edited. Spec: exp256_SPEC_spread_filter.md (Exp 257 audit, Exp 258 reruns). Hashes: exp257_SHA256.txt. Loader: exp258_noLG_loader.py (never reads row_type leg_grades; legs from placement receipts / placed files / jsonl placed rows / Exp 237 Kalshi API legs with candle asks; outcomes from Kalshi public results; model_p/p_cal from placement files via ticket id or own >=95% leg-set overlap).
Reruns ran in a scratch copy (/tmp/s/nr, exp217_lib.combos() drops leg_grades rows, lg_latest() returns the clean loader). Outputs copied to exp258_rerun_outputs/noLG_*.json. Old numbers are from the frozen result files.
Caveat on every diff below: the rerun is today's data (tracker/results caches updated since Dec 8), so a small part of any change is data drift, not only the leg_grades removal. Tracker-only cells came out identical, so drift is small.

## Exp 257 audit: what leg_grades was (350 rows, appended Dec 8 9:56-10:19 PM PT)
- Outcomes: 8,947 of 8,947 graded leg instances agree with the Kalshi public result (0 disagreements; 62 void with no public result). So leg_grades did NOT corrupt any settlement.
- Prices (side_ask): on shared legs 6,392 equal, 254 differ (mean abs diff 1.72c, max 27c), 62 legs have a price ONLY in leg_grades; the clean loader prices 1,752 legs leg_grades did not (clean 8,661 priced legs of 8,970 vs leg_grades 6,934 of 9,009). 247 shared legs have no price in either.
- Coverage: clean 334 tickets / 938 games vs leg_grades 350 tickets / 985 games (16 tickets, 302 instances, 263 unique legs only in leg_grades; 10 tickets have a different leg set).
- model_p: leg_grades 5,155 legs vs clean 4,187 (p_cal 1,884 vs 1,889). This is the main thing the clean loader cannot fully reproduce (leg_grades linked placement files with a looser rule).
- Row filters: 350/350 leg_grades rows pass an "event is None and legs is a list" filter (they have no event key) and any "has legs" filter; 0/350 pass the Exp 176/177/183/211 forward-logger filters (they need ts_pt/placed_at, filled_allin_mult or an event).

## Affected / not affected
| Exp | Used leg_grades as | Rerun without | Verdict change |
|---|---|---|---|
| 233, 237, 241, 239, 240, 242, 244-247, 250-252, 254-256 | not at all (own loaders, API/candles/public GET) | n/a | none (clean) |
| 249 | outcomes/prices | already redone as 249b (commit 1bff66a1b) | corrected earlier |
| 253 | skipped by loader | n/a | clean |
| 176/177/183/209/211 forward loggers, 217 forward ledger | row filters exclude them; ledger LG arm has n_legs 0 so far | not needed | none; WARNING: exp217_forward_ledger LG arm will read leg_grades rows if the append script adds new ones |
| 211 IDEA-281 Dec 8 LOOK (frozen one-shot) | outcomes (leg_grades) | not rerunnable; outcomes re-verified: 339/339 unique legs on the 10 frozen-list tickets match the Kalshi public result; Dec 8 asks equal in 637/637 instances; list prices came from the frozen list | none (high confidence) |
| 217 retro | universe/outcomes/asks/model_p | rerun | V1p_LG FLIPS (below); rest same direction |
| 217 desc_overunder | universe | rerun | none (CBB totals unders Dec 8: n 24->28, +9.5->+10.0pp; same story) |
| 218 | LG_exDec8 universe | rerun | no edge before or after; band .50-.70 mean flips sign |
| 219 SL / 220 / 221 | universe | rerun | no verdict change |
| 222 | tracker only | rerun | identical |
| 223 twins | ticket legs | rerun | PASS retained, weaker Holm |
| 224 | ticket legs | rerun | KILL retained |
| 227, 231 | leg_grades only as a p_cal source | rerun | identical (231: 6,923 -> 6,953 near-tip legs with p_cal, no cell changes) |
| 248 | membership: the 247 "scout-graded" tickets and all reuse counts came from leg_grades | rerun as 258b (V1/V2) | Headline does NOT reproduce |

## Headline old -> new
- Exp 217 B (date ranges shown; n_days<14 = TOO SHORT):
  - IDEA285_LG_exDec8: +3.04pp CI [-2.15, 8.02] n 1449, 19 days (2026-11-04..12-04) -> +3.44pp [-2.94, 9.56] n 1118, 15 days. Not significant either way.
  - V2_LG (model_p-ask>.05 removal): +1.32 [-2.87, 5.50] n 2932 -> +0.04 [-5.10, 4.89] n 2445, 16 days. Null both.
  - V1p_LG (p<ask-.02 removal, removed-leg e): -0.29pp [-1.90, 1.48], p one-sided .382, n 2932, 20 days -> -4.37pp [-7.25, -1.51], p .001, n 2450, 16 days (2026-11-04..12-04), Holm among 6: 1.0 -> 0.006. FLIPS. Cause not resolved: model fields cover 84% of legs (vs 100% of priced legs before), the first-non-null model_p/ask now comes from different placement files and candle asks, and the leg universe grew from 4,141 to 5,381 priced legs. I do not trust either number. Not frozen, no V-308a run; treat as an unreplicated in-sample lead (confidence low) and test on a separate slice before anything.
  - Ticket-level cap (C2): 341 tickets, 6 won, 27 would have won with cap -> 334 tickets, 5 won, 30 with cap.
- Exp 218 R1/V288a band .50-.70 LG ex Dec 8: +2.43pp [-2.23, 7.23] n 387, 21 days (10-21..12-04), p .141 -> -3.11pp [-6.96, 0.73] n 758, 43 days (10-04..12-04), p .94. The old mild positive was a coverage artifact (leg_grades priced only from Oct 21); no edge.
- Exp 219 SL lift Dec 3-4 (2 days): +0.98 [-3.77, 6.41] -> +0.98 [-4.10, 6.57]. V289a model-source coverage 47 -> 0 of 485 picked legs (not reproducible without leg_grades metadata).
- Exp 220 R12 lift: -4.49 [-9.38, 2.15] n 555 -> -3.59 [-7.91, 2.15] n 647 (Dec 3-8, TOO SHORT). R1 identical.
- Exp 221: eligible legs 1,679 -> 2,008; no feature clears Holm (f4_spread min Holm p .585 -> 1.0).
- Exp 223: tickets 53 -> 49, PASS retained, Holm p .004 -> .012. Exp 224: 53 -> 49 tickets, KILL retained (Holm p .292/.9815 -> .284/.9795).
- Exp 248 (IDEA scout #251 leg reuse): old A (ask<.80, reuse>=3) hit-ask -11.61pp [-24.88, 1.27] n 61, 12 dates; B -8.90 [-22.57, 4.46]; spec curve 14/15 negative, 1 CI<0; verdict INCONCLUSIVE (UNDERPOWERED). Rerun 258b V2 (exclude legs on the 109 receipt/placed-file tickets): A -2.75pp [-10.57, 4.82] n 157, 23 dates (2026-10-04..11-28); B -1.71 [-10.45, 6.39]; spec curve 18 cells, 11 negative, 0 with CI<0, range -5.48..+5.53; INCONCLUSIVE. V1 (no exclusion): A -2.88 [-10.34, 4.28] n 172; B -1.85 [-10.01, 5.98]. The -11.6pp cell came from a slice defined by which tickets leg_grades could not price; it does not survive on the larger clean slice (effect about -2 to -3pp, CI covers 0). The scout's reuse claim is not supported by our data.

## Rules going forward
- Treat leg_grades rows as a convenience copy only; every Strategy Lab loader now has a clean path (exp258_noLG_loader.clean_latest) and Exp 249b/253/256 use it.
- Open item for the owner of exp217_lib: its combos() still returns leg_grades rows; exp217_forward_ledger reads them. Not edited (frozen).
