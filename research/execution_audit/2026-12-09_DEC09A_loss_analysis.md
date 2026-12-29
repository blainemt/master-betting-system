# DEC09A loss analysis (Kalshi Market Scout, 2026-12-10)

Ticket: KXMVECROSSCATEGORY-S2026CIKNXQW24SW57SAF-HRLV5F5D7, 7-leg CBB alt-spread NO parlay, placed 14:22 PT Dec 9, $1.0476 all-in for 2.11 contracts at 0.479 YES. Fill/fair 1.038 (see 2026-12-09.md). Lost $1.05. Source: data/real_kalshi_combos.jsonl final regrade row dec09_DEC09A_HRLV5F5D7_final_regrade.

Missed leg (1 of 7): KXNCAAMBSPREAD-26DEC09UNHMARQ-MARQ50 NO (Marquette not to win by more than the 50 strike). Regrade expiration_value 51; the leg settled against NO. (expiration_value semantics are not consistent across the 6 hit legs, e.g. CSN11 NO hit with value 14, so the exact margin is unverified; check the box score before citing it.)
- Price: NO ask 0.89. Model p 0.929 (p_cal 0.929). Closing book p 0.9246 (1 book). Ask/book 0.963, so Kalshi was about 3.5c cheaper than the book on this leg. The leg was not mispriced against us.
- Why it missed: a tail blowout in a big mismatch. By the book, this leg had about a 7.5% chance of losing. No price or execution error.
- The other 6 legs hit: CSN11, BYU21, GONZ58, UTAH32, XAV49, MURR68 (all NO).

Would a rule have avoided it? No current rule would have. Candidate to test out of sample, not adopted:
- H23 (proposed): for CBB alt-spread NO legs with a strike of 40 or more, the model and book probabilities are overconfident. CBB blowout tails are fat in big-spread mismatches.
- Test: across every logged CBB alt-spread NO leg with strike >= 40 settled Dec 10-23, using all logged quotes as shadow legs and not only placed tickets, compare the mean of p_cal against the realized hit rate. Flag if realized is below mean p_cal by more than 1 binomial SE at n >= 40. Fix to test if flagged: shrink p_cal toward the ask by 25% on those legs, or drop them from max-payout builds.
- Owner: Model Researcher for the calibration check. Market Scout will score H23 on or after Dec 24 if no one else does.

Confidence: one loss is noise. This note records the miss for the ledger. It is not evidence against the build.
