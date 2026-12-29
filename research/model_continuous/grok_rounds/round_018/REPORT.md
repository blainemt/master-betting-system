# Round 018 — ticket-level test of "NO on high alternate lines" vs tickets mixed with NHL assists NO
Paper only. Prereg: PREREG.md, committed 9d4b83427 before any ticket was built. Code: run_r018.py (results.txt, tickets.csv, run.log). Data: round_017/rows_exposed.csv, already on disk, no new fetch. Idea from Blaine at 11:12 PM PT, treated as an idea to test.

## Counterargument first
- **All EXPOSED** (Oct 9 – Dec 14). Held-out Dec 15 onward is not scored.
- **The tickets are random draws across a whole slate, not Blaine's builds.** His three cash-outs were stacked in 1–3 games. These paper tickets average about 22 legs spread over the slate's games, so same-game correlation is mostly absent here.
- **"High alternate line" is proxied by the threshold**: NBA points 20+, NBA threes 3+, NHL points 2+. Season averages were not joined, so a 20+ points line is not "high" for every player.
- **Every build hit less often than its ask product.** A 0.810 [0.665, 0.969], M1 0.707, M2 0.757, X 0.641. Paper P&L per $1 ticket, before combo markup and fees: A −$0.19, M1 −$0.29, M2 −$0.24, X −$0.36. The high-alt build loses less, but it still loses.
- **The H1 edge is concentrated in the first half of the sample.** Mean slate hit rate, Oct 9 – Nov 10: A .0775 vs M1 .0575. Nov 11 – Dec 14: A .0745 vs M1 .0742, and M2 .0769 is slightly above A. By slate, A beat M1 on 34 slates, lost on 22, and tied on 7.
- Cash-out value was not scored, because in-game price paths are not on disk.

## Setup
Eligible legs: NO ask .80–.97, quote age <= 3 h, one rung per player (the rung closest to .88). 23,670 legs. HIGH-ALT pool A: 15,301 legs. NHL assists: 6,086 legs. 63 slates with at least 40 A legs, 200 tickets per build per slate. Tickets add legs until the multiple is at least 10x and are kept only if it is at most 50x.

| build | tickets | legs/ticket | hit rate | mean implied | hit/implied (slate CI) | $1 P&L/ticket |
|---|---|---|---|---|---|---|
| A: high-alt NO only | 12,600 | 21.5 | .0760 | .0938 | 0.810 [0.665, 0.969] | −$0.189 |
| M1: high-alt + NHL assists, natural mix | 12,600 | 22.1 | .0663 | .0937 | 0.707 [0.591, 0.828] | −$0.294 |
| M2: high-alt with 25% NHL assists forced (5.9 of 22.1 legs) | 12,400 | 22.1 | .0709 | .0937 | 0.757 [0.621, 0.906] | −$0.242 |
| X: all eligible NO, any threshold | 12,600 | 21.8 | .0600 | .0936 | 0.641 [0.529, 0.761] | −$0.361 |

## Tests
- **H1: hit(A) − hit(M1) = +0.97pp [+0.19, +1.88]**, slate-clustered. SUPPORTED (exposed) by the preregistered rule.
- **H2: hit(A) − hit(M2) = +0.51pp [−0.33, +1.36].** INCONCLUSIVE.

## Leg level (context, post hoc)
One rung per player, .80–.97:
- A pool: y−ask −1.35pp.
- NHL assists: −2.05pp (1+ assists −3.63pp on wider books, spread 6.2c; 2+ assists −1.65pp).
- Leg difference A − assists: +0.70pp, game CI [−0.13, +1.54].
- Low rungs outside A (for example NBA points 15 or lower, threes 1+–2+, NHL points 1+): −4.32pp. This fits X being the weakest build, and it fits the "high alt" part of the idea better than the "no assists" part.
This agrees with round 017: at the same price, NHL assists NO legs are not clearly worse than the comparison legs.

## Verdict
Mixed. H1 is SUPPORTED on exposed data: high-alt-only tickets hit 7.60% vs 6.63% for the natural mix with NHL assists. H2 is INCONCLUSIVE: against tickets with 25% assists forced in, the gap is +0.51pp with a CI that spans 0. The H1 gap disappears in the second half of the sample. Every build, including A, hits below its implied chance. The reference build X, which includes low rungs, is the weakest, which hints that avoiding low alternate rungs matters more than avoiding assists.

## Ticket building
No live ticket change from this exposed result. Candidate for the Dec 15–21 held-out: high-alt NO builds vs mixed builds, ideally also stacked within 1–3 games like Blaine's tickets, plus a check of low-rung NO legs. Promotions: 0.

## Exposed vs held-out
Exposed: 50,200 paper tickets over 63 slates. Held-out: 0. Frozen forward held-out: Dec 15–21, same code, once those dates are settled and added to the round_017 rows.

VERDICT_SUMMARY: ticket-level NO on high alt lines (exposed, 63 slates, ~22-leg 10–50x paper tickets drawn across slates): A hit .0760 vs M1 (natural mix with NHL assists) .0663, H1 +0.97pp [+0.19, +1.88] SUPPORTED exposed; vs M2 (25% assists forced) .0709, H2 +0.51pp [−0.33, +1.36] INCONCLUSIVE; H1 gap vanishes in second half (A .0745 vs M1 .0742); all builds below implied (A hit/implied 0.810 [0.665, 0.969], X low-rungs 0.641); cash-out value not scored (no in-game paths on disk); no ticket change; held-out frozen Dec 15–21; confidence: low-moderate
