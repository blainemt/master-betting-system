# CLA-679 v2 port notes

These notes are the packaging fork's desk-check of `cla679_rfq_live_gate_v2.py` and `test_cla679_rfq_live_gate_v2.py` against the CLA-679 spec. **Neither file has been run, because python3 was refused in this runner.** The test file holds 54 tests, and each one was traced by hand against the code. The float values at the boundaries were worked out by hand: 0.95 − 0.90 gives 4.99999…, 0.86 − 0.90 gives −4.0000…04, and 0.95 − 0.93 gives 1.99999…. All of them land on the strict side because of `EPS` (or `round(·, 6)`).

## Spec ambiguities and how the port resolves them

1. **A missing `start_source` is treated as untrusted.** If a trusted lookup for the game is supplied, the port uses it. Otherwise the clock check is NOT_EVALUATED and the ticket DEFERs.
   - The Dec 27 and D28 placement records have no `start_source` key at all. Replaying them faithfully needs a trusted-start lookup, such as D28_OPEN's Odds API starts or the tracker tip.
   - Without that lookup, every ticket would DEFER.
2. **A series the port doesn't recognise is treated as a player prop**, so the NO and *PROT rules fail closed. Pass `is_player` explicitly to override this. The team series are GAME, SPREAD, TOTAL, TEAMTOTAL and their variants.
3. **The ticket mapping for leg states the spec doesn't place:**
   - A W-layer BLOCK (spread of 5c or more) becomes ticket TRIM, meaning "drop or swap the wide leg".
   - An N- or S-layer SWAP becomes ticket DEFER, meaning "rebuild with the swap, then re-RFQ".
   - Only a B-layer SWAP or BLOCK makes the ticket REBUILD.
4. **Boundaries the spec doesn't list are put on the stricter side**, with one exception:
   - Injury snapshot age ≥ 180 min is stale.
   - Any leg with m ≥ 720 DEFERs. An earliest leg with m ≥ 480 WARNs.
   - The exception is the hidden budget. It TRIMs only when H > −ln 0.70, so Π anchor/ask = 0.70 exactly passes.
   - Posted TRIMs only when it is strictly above 3,000x.
   - A quote of exactly 0.5 × target passes.
5. **Out or Doubtful means SWAP even when the snapshot is stale.** Stale news is never allowed to clear a player who was ruled out.
6. **Dabble:**
   - Core-6 and player-NO apply. NCAAB is allowed.
   - The *PROT rules are skipped, because Dabble has no *PROT markets.
   - There are no RFQ, re-read or ticket-economics checks.
   - A W leg without a Kalshi quote is NOT_EVALUATED, never BLOCK.
7. **Steam needs `mid_now` and `mid_at_build`.** If either is missing, steam is NOT_EVALUATED, which becomes REQUOTE for a booster. An unabsorbed move of exactly −4 pp gives REQUOTE before 20 min of waiting and SWAP at 20 min or later.
   - A steam move fully absorbed by a Kalshi drop of 5c or more still trips the K-layer REQUOTE. That re-quote happens at the new mid, which is the intended behaviour.
8. **The PT hour (NHL Dabble at 2:30 PM PT, `hour_pt`) uses fixed UTC−8.** That is correct for December slates only.
9. **A re-read that covers no ticket leg DEFERs** (CLA-639 desk-check item 3). So does a re-read with no `age_s`, which also no longer crashes.
10. **EV per $1 all-in is `quote_mult × Π anchor × (1 − fee/stake)`.** A missing fee is taken as 0.
11. **`trim_plan` drops legs by `ln(ask/anchor) / (−ln ask)`, highest first,** but only while the posted multiple stays at or above the target. If the budget still fails, it returns a greedy two-ticket split, balanced on log-multiple.

## Defects or limits in the main thread's jq replay (`v2_replay_67.json`)

1. **The window uses only the earliest leg (`mts_min`).** As a result DEFER_EARLY_12H never fired. D28_OPEN's earliest leg is at 397.7 min, but most of its legs are 12 h or more out. The port DEFERs on any leg with m ≥ 720, so D28_OPEN becomes DEFER rather than TRIM or WARN on the live layer.
2. **`mts_min` is not clock-corrected.** That is harmless for D26–D28_OPEN (README §14). It would be wrong for a D28_CONV-type wave, where the recorded start runs 3 h late and the horizon is overstated.
3. **No N, S or re-read layer was modelled.**
   - The records carry injury labels, but no snapshot ages. So the port's N layer would REQUOTE every *PROT YES leg, and the whole ticket would DEFER.
   - None of the rows carries a re-read, so every ticket would also DEFER.
   - A faithful v2 replay of these records therefore DEFERs everywhere, apart from the REBUILD and REFUSE cases. The replay is a census of the build and cost layers only.
4. **The width order differs between the jq and the port.** In the jq, WIDTH_NOT_EVALUATED (no bids) takes precedence over the hidden-budget TRIM. In the port, a missing bid means hidden = 0 plus a WARN.
5. **REFUSE_QUOTE merges three kinds of reason.** It combines the quote-below-floor reasons, the DOMINATED strings (5 strings across 4 tickets, per the desk-check) and nothing for the curve outlier. The count of 9 is of distinct tickets.
6. **The build label reports only the first failure.** REBUILD_SO takes priority over REBUILD_PROT96, so the 24 standing-order tickets may also carry *PROT under 96c. The 43 is a lower bound for the *PROT under 96c class.
7. **Player NO comes from CLA-639's 596-leg count.** That count misses the `KXNBA2DPROT`/`KXNBA3DPROT` tickers (614 with them, per the desk-check). The ticket-level REBUILD_SO count is probably unchanged, because those tickets already had other player NO legs.
