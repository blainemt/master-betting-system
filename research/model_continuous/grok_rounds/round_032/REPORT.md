# Round 032 — refit the Kalshi combo markup with a same-player overlap term; does more same-player overlap cost more?
Paper only. Prereg: PREREG.md, committed cb0c1eb89 (Dec 16 1:16 AM PT; the file says "~1:17", the commit time is the real one) before any fit with a same-player term. Code: prep032.py (rebuild of the round-021 fill set plus structure counts), run_r032.py. Output: results.txt, results.json, run.log, fills_struct.csv (on disk). Data: data/real_kalshi_combos.jsonl (read-only); round_021/combos_markup.csv only to confirm the rebuild; round_031/tickets.csv for the paper stacks. No fetches, quotes, previews, orders, sells or messages; no recorder or capture touched; snapshots.db, master.db, odds_hist.db and pm.db not opened. Dec 15 and the frozen round-028 rule not scored.

## Counterargument first
- **No real fill contains the pair type the paper stacks are built on.** 0 of the 236 priced fills, and 0 combos anywhere in the file, put the same NHL player on both a PTS and an AST leg. The overlap that does exist in fills is mostly **NBA** players across stats (points, rebounds, assists, threes), plus some NHL assists + goals. All of it is cross-stat (320 excess legs). 59 of the repeated-player groups mix YES and NO legs. So any coefficient here describes a different structure from an NHL PTS+AST NO pair.
- **Overlap and concentration move together.** Pairs correlate 0.76 with max legs in one game. The fits below separate them only statistically, on 34 fills with overlap.
- **The paper stacks sit far outside the fill range on concentration:** 28–35 legs in one game, vs a fill maximum of 31 (5 fills have 25+). The pairs term is extrapolated too.

## Coverage
- 236 fills on 35 dates (Oct 21 – Dec 12), rebuilt with identical M and leg counts to round 021. Geo-mean M 1.532.
- **34 of 236 fills (14%) have at least one repeated player.** They hold 404 excess legs. Among fills with overlap, the median is 8 excess legs and the maximum 34. 16 fills have overlap on at least 25% of their legs.
- Fills with overlap are concentrated: median 16 legs from one game, median 40.5 legs, 20 of 34 contain NHL legs.

## Fit: adding overlap makes the concentration term larger and gives overlap a NEGATIVE coefficient (preregistered call: CHEAPER)
Round-025 form refit on the same fills: log M = 0.099 + 0.0063 legs [+0.0007, +0.0138] + 0.0156 maxgame [−0.0015, +0.0329] + 0.098 hasNHL [−0.104, +0.277]. It reproduces round 025.
| term | with pairs term | 95% CI (date-clustered) |
|---|---|---|
| const | +0.048 | [−0.107, +0.195] |
| legs | +0.0062 | [+0.0008, +0.0138] |
| maxgame | **+0.0294** | [+0.0054, +0.0490] |
| hasNHL | +0.099 | [−0.102, +0.280] |
| **pairs** | **−0.0174** | **[−0.0389, −0.0024]** |
- Per 10 excess legs, the markup multiplies by ×0.84 [×0.68, ×0.98]. The CI sits below 1, so **CHEAPER**: fills with more same-player overlap cost *less*, once legs, concentration and NHL are held fixed.
- Pair share (pairs / legs): −1.106 [−2.230, −0.268]. Same direction.
- NHL-containing fills only (124 fills, 20 with overlap): pairs −0.0199 [−0.0720, −0.0064]. Same direction.
- Raw comparison, not adjusted: fills with overlap have a *higher* geo-mean M (1.73 vs 1.50), because they're more concentrated. Within concentration bands, overlap fills are slightly cheaper: maxgame < 10, 1.31 (n 9) vs 1.48 (n 189); 10–19, 1.71 (n 15) vs 1.92 (n 13). All 10 fills with maxgame 20+ have overlap (geo-mean 2.28).
- **Reading:** when legs share a game, Kalshi charges more (the concentration term nearly doubles once overlap is separated out). When those same-game legs are the same player repeated, part of that charge comes back. That's consistent with a maker treating repeated-player legs as dependent rather than stacking the full same-game charge on each.

## Re-pricing the paper stacks (run because the term cleared the preregistered rule)
pairs_ticket = players on the ticket with both a PTS and an AST leg. Means: G2 250x 16.5, G2 500x 19.7, G2 1000x 22.0, G3 1000x 15.6.
R_adj = hits / Σ(1/payout), date-clustered CI:
| stack | round-021 markup | round-025 concentration | pairs fit, point | pairs fit, CI low (most negative) | pairs fit, CI high |
|---|---|---|---|---|---|
| 2-game G2 250x | 5.16 [1.57, 9.42] | 3.75 [1.15, 6.83] | **3.57 [1.10, 6.50]** | 5.04 [1.54, 9.21] | 2.78 [0.86, 5.06] |
| 2-game G2 500x | 8.09 [0.50, 18.28] | 5.70 [0.35, 12.84] | 5.48 [0.34, 12.42] | 8.25 [0.51, 19.12] | 4.07 [0.25, 9.18] |
| 2-game G2 1000x | 1.84 [0.00, 7.04] | 1.26 [0.00, 4.81] | 1.21 [0.00, 4.79] | 1.85 [0.00, 7.72] | 0.87 [0.00, 3.33] |
| 3-game G3 1000x | 3.14 [0.42, 7.15] | 2.53 [0.34, 5.78] | 2.54 [0.34, 5.84] | 3.32 [0.44, 7.64] | 2.01 [0.27, 4.58] |
- **At the point estimate the paper edge survives, close to the round-025 concentration pricing.** G2 250x is 3.57 [1.10, 6.50], G2 500x 5.48 and G3 1000x 2.54, all above 1 on points. The 250x lower bound is 1.10.
- **The overlap discount roughly cancels the larger concentration charge.** The pairs fit's maxgame term is +0.0294 vs +0.0156, and the negative pairs term offsets it at ~16–22 pairs per ticket. Net markup is similar to round 025.
- At the least favorable end of the pairs CI, G2 250x falls to 2.78 [0.86, 5.06], still above 1 on points but with the lower bound below 1. G2 1000x falls below 1 on points (0.87).
- Every CI of R_adj is wide and rests on 5–12 hitting slates.

## Verdict
- **Fills with more same-player overlap do not cost more. Adjusted for concentration, they cost less:** pairs −0.0174 [−0.0389, −0.0024] per excess leg, ×0.84 per 10 pairs. Same direction with pair share and on NHL-containing fills.
- **The concentration charge is larger than round 025 estimated once overlap is separated:** maxgame +0.0294 [+0.0054, +0.0490] vs +0.0156.
- **The paper edge on 2-game NHL stacks and 3-game 1000x survives at the point estimate**, about the same as under the round-025 concentration markup. It isn't confirmed at the unfavorable end for 250x.
- **This doesn't settle the real price of these stacks.** The overlap in fills is mostly NBA cross-stat, often mixed YES/NO, and never an NHL PTS+AST NO pair. A real quote on one 2-game NHL stack is still the deciding unknown, and it needs Blaine's go-ahead. Not requested.
- Confidence: low-moderate that overlap doesn't add markup (only 34 fills with overlap, strong collinearity, different pair types). Low on the size of the paper edge.

## Ticket building
No live change. Paper guidance unchanged: keep same-player PTS+AST pairs in NHL all-NO stacks. They cash together more than priced (round 031), and the fill markup shows no extra charge for repeated-player legs.

## Held-out
Held-out scored: 0 slates. Promotions: 0.

## Next test
Round 033: check whether the concentration charge depends on **side**. Split the maxgame term into same-game NO legs and same-game YES legs, since the paper stacks are all NO and the overlap fills mix sides. Use the same 236 fills, preregistered. If the all-NO concentration charge is lower, re-price the 2-game NHL stacks with it. Also log the G3@1000x vs G2@500x comparison under whichever markup is best supported. Separately, the frozen round-028 rule still needs DFO captures to resume before held-out scoring.

VERDICT_SUMMARY: same-player overlap does NOT add markup — pairs coefficient −0.0174 [−0.0389, −0.0024] per excess leg (×0.84 [×0.68, ×0.98] per 10), CHEAPER; pairshare −1.106 [−2.230, −0.268]; NHL-only fills −0.0199 [−0.0720, −0.0064]; concentration term rises to +0.0294 [+0.0054, +0.0490] once overlap is separated; 34/236 fills have repeated players (median 8, max 34 excess legs; corr with maxgame 0.76); 0 fills contain an NHL PTS+AST same-player pair; re-priced G2 250x 3.57 [1.10, 6.50] (r025 3.75), 500x 5.48, G3 1000x 2.54 — paper edge survives at point; least favorable pairs CI: G2 250x 2.78 [0.86, 5.06]; overlap in fills is mostly NBA cross-stat; exposed only; no ticket change; confidence: low-moderate (overlap term), low (edge size)
