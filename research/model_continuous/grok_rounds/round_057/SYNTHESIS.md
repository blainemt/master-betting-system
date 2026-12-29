# Round 057 synthesis (paper only, no new scoring)
Written Dec 16 2026 ~5:00 AM PT. Sources: EXPONENTIAL_LOOP.md ledger (as of 3c64944ce), round 043–056 reports, round_053/INVENTORY.md, and file modification times of capture outputs (read-only). No slate was scored, nothing on Dec 15 or later was scored, no frozen rule was scored. No capture or process started or restarted. No protected database opened.

## 1. Ledger status, L01–L32
Status words follow the ledger. Where the ledger says SURVIVING for a pricing fact or a negative finding, the table says so; none of those is a betting edge.

| id | claim | current status | one-line reason |
|---|---|---|---|
| L01 | high-alt NO tickets beat the natural mix | REVERSED (parked) | gap vanished in the second half (018) |
| L02 | low rungs hurt NO stacks | SURVIVING (negative finding) | low-rung NO legs hit below ask; builds still dead after markup (021) |
| L03 | combo markup about 1.53x, rising with legs | SURVIVING (pricing fact) | makers charge over the product of asks; later refined by L14 |
| L04 | fewer lower-ask legs beat many-leg builds at 50x | FRAGILE | 043: lowest-asks-first at 2-game 50x +0.01 [−0.21, +0.21]; rollover −0.02 [−0.81, +0.68] |
| L05 | CM real 1000x CI > 1 | REVERSED (seed) | reseeded CI includes 1 (023) |
| L06 | big-band edge is same-game NHL correlation | SURVIVING as mechanism; FRAGILE as relative candidate; parked with NHL | 1-game > 2-game at 5x only under cheap per-game charge; single game cannot build 50x+; quiet-slate tilt is outcome-only |
| L07 | 2-game NHL all-NO stacks above implied at 50x–500x | INCONCLUSIVE; parked with NHL | second-half only; 2-game 50x on 6+ game slates 2.60 [1.03, 4.37], falls to 0.80 without Nov 28 and Dec 5 (052) |
| L08 | spreading to 3/4 games hurts at 250x/500x | SURVIVING (direction); upper bands INCONCLUSIVE | 3-game 500x and 4-game 1000x point estimates above 1 but CIs include 1; few-night, second-half |
| L09 | pregame quiet-night / off-game / blowup signals | DEAD (parked) | no pregame feature separates hit dates (052) |
| L10 | dropping repeat-killer roles | DEAD | builds rarely; trims empty or worse |
| L11 | same-player PTS+AST NO legs co-cash | SURVIVING (mechanism) | lift 1.070 [1.060, 1.081] |
| L12 | makers charge less for repeated players | REVERSED as support | sign only after controls; treat pairs term as unknown |
| L13 | $0.001 minimum combo price | REVERSED | sub-$0.001 fills genuine |
| L14 | markup rises smoothly as combos get cheaper, jump below q = 0.001 | SURVIVING (pricing fact) | default pricing for 1000x |
| L15 | pairs-first beats tier-1-first at 500x/1000x/100x | REVERSED | near zero with pairs term 0 (041) |
| L16 | 2-game 50x pairs-first | REVERSED (fair pricing, 047) | +$0.68 only if overlap is free; −0.16 [−0.48, +0.13] under half-lift charge; pass 158 |
| L17 | pairs-first loses at 250x | SURVIVING (negative) | stays negative with pairs term 0 |
| L18 | 3-game is the 500x shape at realistic markup | SURVIVING (buildability) | builds 96% vs 5% |
| L19 | one leg per player vs tier-1-first at 2-game 50x/100x | PARKED (046) | no gain; 100x worse |
| L20 | one leg per player with more games | PARKED (046) | at or below its own price; seeds flip |
| L21 | pairs with both legs ≤ .90 first | REVERSED (044) | does not beat pairs above .90 |
| L22 | repeat killers | DEAD (parked, 044) | two nulls; killers did not persist; explained by L24 |
| L23 | pricing-supported shape (≤ 3 legs per game, ~10 games) | SURVIVING (negative) | 50x 0.24–0.51, far below implied |
| L24 | early-season asks under-priced busts more | SURVIVING (descriptive) | first-half excess ~+3.5 pts, ~0 in second half; explains faded trims |
| L25 | single-game 5x pairs-first | REVERSED (fair pricing) | −0.08 [−0.15, −0.02] under half-lift charge |
| L26 | legs-per-game markup for NHL concentration | UNKNOWN | no NHL-only concentrated fills; ANCH10H kept as adverse |
| L27 | held-out scoring availability (NHL) | OPEN (blocked) | no forward NHL points + assists capture (Blindspots 159) |
| L28 | NBA points + threes high-alt NO parlays | REFUTED (exposed) | 10x–1000x below 1 after markup; OXWOEE-shape stacks below 1; points 21+ alone below 1 |
| L29 | forward capture availability outside NHL | OPEN | no near-tip NBA prop asks after Dec 13 in file sources; NCAAB captured now but not an edge after markup |
| L30 | cash-out / early sale | CLOSED (untestable) | no combo bid or combinable leg bid paths on exposed slates |
| L31 | real-fill low payout band | REFUTED (settlement) | ≤ 5x R 0.75 [0.24, 1.37]; no settled win above 5x |
| L32 | NFL yardage/receptions NO parlays, Nov 22 shape | REFUTED (exposed); 50x+ not buildable | FIT 4x 0.49 [0.29, 0.69], 10x 0.27 [0.10, 0.51] |

Summary: 0 SUPPORTED edges. Open leads: L07 (NHL, parked, inconclusive), L27 and L29 (data availability). Closed or dead: L09, L10, L22, L30. Parked: L01, L06 (NHL), L07 (NHL), L19, L20.

## 2. What the loop learned since round 042 about Blaine's targets

**50x, with rollover.** No 50x build beat its price after markup and stress. The best NHL cell, 2-game 50x on 6+ game slates in the second half, is 2.60 [1.03, 4.37], but it is second-half only and falls to 0.80 without Nov 28 and Dec 5. Pairs-first at 2-game 50x reversed under fair pricing. Rollover: 50x two-day rollovers cash on only 6 of 42 date pairs, so rollover tests cannot separate builds (043: −0.02 [−0.81, +0.68]; 044 PAIRLO vs tier-1-first +0.70 [−0.00, +1.50] only if overlap is free, −0.36 under a correlation charge). Rollover remains unproven and data-thin.

**100x.** NHL 2-game 100x on 6+ game slates looked promising but is second-half dependent, with Dec 12 and Dec 5 carrying most hits. NBA points + threes and points 21+ slate-wide parlays are far below 1 at 100x (0 hits for points 21+). NFL Nov 22 shape cannot reach 100x.

**250x, 500x, 1000x.** NHL upper bands have point estimates above 1 on some shapes (4-game 1000x), but intervals include 1 and hits sit on a few second-half nights, mostly quieter-scoring ones (outcome only). NBA and NCAAB upper bands are below 1 or do not build. NFL NO shape cannot build 50x+.

**High-alt NO style.** High-alt NO legs are close to fair one at a time in some groups (NBA points 21+, NFL receiving yards and receptions) but below the ask in others (NBA threes at every rung, NBA points up to 20, low rungs). Even where legs are fair, parlays lose after markup because small per-leg gaps and player-level variation compound over 20–60 legs, and markup adds 20–60%.

**Blaine's own tickets.** OT736F (NBA + NHL points, all NO), PKOKQD (NBA threes, all NO) and OXWOEE (one NBA game, mixed stats, all NO) were sold early for profit on Dec 15 and later settled yes. Their shapes match families that are below 1 on exposed history (NBA points + threes, OXWOEE-shape stacks). Across real fills before Dec 15, 12 of 376 won or were sold for profit; on settlement, no fill above 5x won; 50x–1000x fills had 0 settled wins, and the 5 sold for profit there all later settled NO. The early-sale profits cannot be studied without price paths (L30 closed). So the recorded wins look like good outcomes, not evidence of a priced edge; this is not proof either way for any single ticket.

**Overall.** Since round 042, every apparent lift has failed pricing, top-date, half, or seed checks. Markup and same-game concentration are the main reasons parlays fall below the product of asks. No pregame feature found so far separates winning nights.

## 3. What would let the research get better

**Missing forward captures**
- NHL points + assists, placement-time, slate-wide, pregame: none exists (L27, Blindspots 159). Requirements are in round_051/CAPTURE_REQUIREMENTS.md. Without it, NHL leads cannot get a held-out score.
- NBA props near tip (points, threes, assists, rebounds): file sources have near-tip asks only through Dec 13. The quote-time log has been idle since Dec 15 21:40 PT. overconf_fwd planned a Dec 16 3 PM PT NBA capture that keeps only contracts with a model probability. Not checked here (skipped by instruction).

**Captured now (file times checked 4:54 AM PT)**
- NCAAB capture: running, last write Dec 16 04:39 PT; KXNCAAMBGAME, SPREAD, TOTAL, 1H series. NCAAB alt NO parlays were about 1.05 before markup and below 1 after (054).
- quant_eq_r2 capture: writing Dec 16 04:35 PT; NBA, NFL, NHL team totals and NHL spreads for Dec 16–21. Not player props.
- Not writing: quote-time log (last Dec 15 21:40 PT), overconf_fwd forward captures (last Dec 15 20:34 PT), forward tracker log (last Dec 15 21:19 PT).

**Untested ideas that are not just re-slices**
1. Forward, held-out scoring of a frozen rule once placement-time asks exist for new slates (NBA props near tip, or NHL points + assists). This is the only route to an independent check.
2. Team totals NO/YES alt parlays from the quant_eq_r2 capture: not tested in grok rounds; needs exposed history to design and forward data to check. Style fit is partial (team totals, not player props).
3. Cash-out: only if a non-protected source of combo bids or full leg bid paths appears; otherwise closed.
4. Real-fill learning beyond settlement: the sale outcomes suggest early sale matters, but price paths are missing.
Not worth more scoring on exposed slates: NHL re-slices, NBA rung re-slices, NFL NO shape variants, low-band real-fill stacks.

## 4. Recommendation
Pause scoring on exposed slates until forward data exists. Reasons: every family tested since round 042 failed the battery; the round 056 next tests are all park or watch; exposed slates have been scored many hundreds of times, so new in-sample lifts would be weak evidence. The next useful step is data, not scoring: placement-time, near-tip, slate-wide pregame asks for NBA props and NHL points + assists on future slates, then one frozen-rule score per family. Whether to start such a capture is an operator decision; nothing was started here. If rounds continue meanwhile, limit them to synthesis, inventory, or frozen-rule proposals, not new scoring.
