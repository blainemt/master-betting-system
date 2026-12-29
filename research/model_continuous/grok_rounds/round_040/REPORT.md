# Round 040 — 500x/1000x pairs without small slates and with equal weight per date; top-line pairs ≤ .93; pregame closing-total quiet-night signal
Paper only. Prereg: PREREG.md (with tq040.py), committed 9c22bed48 (Dec 16 2:25 AM PT) before any build, score or signal-vs-outcome comparison. Code: run_r040.py (tickets; results_tickets.txt/json, run.log), run_r040_c.py (signal; results_c.txt/json, run_c.log), explore040_c.py (explore040_c.txt, post-hoc). Free plain-curl ESPN summary fetches (29 games without a pregame capture, all HTTP 200): espn_fill_totals.json, espn_fetch.log, missing_gids.txt. tickets.csv and seed_tickets.csv local only. Markup: SMOOTH+KINK. No paid fetches, quotes, previews, orders, sells or messages; no recorder or capture touched or restarted; snapshots.db, master.db, odds_hist.db, pm.db not opened. Dec 15 and later not scored; no frozen rule scored.

## Counterargument first
- **The 1000x result is barely supported.** CI lower bound +$0.001, only 4 hit dates across both arms, and Dec 12 carries 75%. It passes the preregistered bar, but it is the weakest possible pass.
- **The preregistered quiet-game score was badly scaled.** TQ = line − P(under) puts every 5.5 line a full goal below every 6.5 line, whatever the price. A post-hoc Poisson-implied expected total fixes that and reaches the same answer (below), but the primary test itself used the weaker score.
- **The closing total doesn't even predict goals here** (ρ +0.004 primary, +0.021 Poisson-implied), so it can't flag quiet nights in this sample. That is a property of NHL totals over 37–44 dates, not proof that no pregame quiet signal exists.
- Validity line in the signal output was fixed after the first run (missing goals made it print nan); no analysis change.

## Part A — tickets on slates with ≥ 4 eligible games, equal weight per date (seed 40, 37 dates)
| shape | arm | built | legs | pairs | hit rate (hits, dates) | median pay | R_adj [CI] |
|---|---|---|---|---|---|---|---|
| 3-game 500x | tier-1-first | 0.95 | 57.0 | 13.9 | 0.48% (34, 5) | 408 | 1.98 [0.30, 4.48] |
| 3-game 500x | **all pairs first** | 0.95 | 60.2 | 28.6 | **0.71% (50, 11)** | 414 | **2.96 [0.96, 6.14]** |
| 3-game 500x | top-line pairs ≤ .93 first | 0.95 | 55.0 | 15.6 | 0.45% (32, 8) | 410 | 1.87 [0.52, 3.64] |
| 3-game 1000x | tier-1-first | 0.65 | 79.4 | 26.9 | 0.39% (19, 4) | 814 | 3.22 [0.18, 7.43] |
| 3-game 1000x | all pairs first | 0.66 | 78.1 | 36.0 | 0.47% (23, 4) | 814 | 3.84 [0.17, 9.06] |
| 3-game 500x | all pairs, quiet-total games | 0.96 | 59.9 | 28.5 | 0.90% (50, 6) | 415 | 3.78 [0.81, 7.75] |

| comparison | date-equal diff | call | ticket-weighted | seeds 4001–4005 | leave-one-date-out | top date |
|---|---|---|---|---|---|---|
| **500x all pairs − tier-1** | **+$0.96 [+0.26, +1.77]** | **SUPPORTED** | +$1.01 [+0.29, +1.89] | +0.81 to +1.47, 5/5 | [+0.73, +1.05] | Dec 12, 26% |
| **1000x all pairs − tier-1** | **+$0.49 [+0.001, +1.35]** | **SUPPORTED (barely)** | +$0.69 [+0.001, +1.87] | +0.37 to +1.10, 5/5 | [+0.13, +0.50] | Dec 12, 75% |
| 500x top-line ≤ .93 pairs − tier-1 | −$0.09 [−0.86, +0.50] | INCONCLUSIVE | −$0.09 | −0.01 to −0.29 | flips | Dec 12 |
| 500x top-line ≤ .93 − all pairs (secondary) | −$1.05 [−2.42, −0.10] | REFUTED | −$1.10 | −1.07 to −1.48, 5/5 | [−1.13, −0.49] | — |
| 500x quiet-total games − random games (secondary) | +$0.04 [−3.33, +3.83] | INCONCLUSIVE | — | — | — | — |

- **With Nov 9 and every 3-game slate gone, and each date weighted equally, the 3-game 500x pairs edge holds:** +$0.96 per $1, hits on 11 dates vs 5, no single date over 26%. It's smaller than round 038/039's +$4.8 (that was mostly Nov 9), but broader.
- **3-game 1000x pairs edge is now supported, but thin** (4 hit dates, Dec 12 75%).
- **Restricting to top-line pairs with both rungs ≤ .93 throws the edge away** (−$1.05 vs all pairs). The gain needs the full set of pairs, including power-play defense pairs and some high-ask rungs, at 500x.

## Part C — pregame closing total vs pair cashing
- **PRIMARY:** ρ(TQ, pair return) +0.007 [−0.087, +0.100] over 324 games → **NO SIGNAL.** Bottom-third TQ vs rest 0.998 [0.967, 1.029].
- With 29 games filled from ESPN: ρ −0.011 [−0.099, +0.077], NO SIGNAL.
- By line: 5.5 lines pair return 1.015 (6.52 goals), 6.5 lines 1.038 (6.39 goals).
- Slate level (44 dates): ρ +0.260 [−0.071, +0.566], wrong direction if anything.
- Nov 9 was the 41st-quietest of 44 slates by total (all three lines 6.5) yet the lowest-scoring; Dec 12's quiet games (EDM@OTT 1 goal, WSH@COL 2, PIT@TBL 3) had ordinary lines.
- Post-hoc Poisson-implied expected total (349 games): ρ with pair return −0.005 [−0.091, +0.082]; with actual goals +0.021 [−0.072, +0.119].
- Picking the 3 games from the lower half of the slate's totals changed nothing (+$0.04 [−3.33, +3.83]).
- Goalie confirmations: no new free source was fetched this round; the on-disk DFO goalie flags (SEL) already tested null in round 039 (ρ −0.020).

## Who missed
Same repeat killers: Marner 2+ PTS at .84, Celebrini 2+ at .84, LaCombe 2+ at .87, Gostisbehere 2+ at .86, Adam Fox 2+ at .80, plus pairs builds' high-ask rungs (Leo Carlsson 3+ at .93, Gritsyuk 2+ at .96).

## Verdict
- **The 3-game 500x pairs-first edge survives without the small quiet slate:** +$0.96 [+0.26, +1.77] per $1 on 37 four-plus-game slates with equal date weight, 5/5 seeds, hits on 11 dates, no date over 26%.
- **3-game 1000x pairs-first is supported but thin:** +$0.49 [+0.001, +1.35], Dec 12 75%.
- **Top-line pairs ≤ .93 only is worse than all pairs** (−$1.05 [−2.42, −0.10]).
- **Closing totals don't predict quiet nights or pair cashing** (ρ +0.007 [−0.087, +0.100]); in this sample they don't predict goals either.
- Confidence: moderate on 3-game 500x pairs (broad, seed- and LOSO-stable); low on 1000x; moderate on no total signal.

## Ticket building
No live change. Paper guidance: 500x as 3-game all-pairs-first is the strongest big-payout build so far; 1000x 3-game all-pairs-first is a thin lead; don't filter games by closing total.

## Held-out
Held-out scored: 0 slates. Promotions: 0. Frozen and waiting: round-028 SEL; round-036 3-game 1000x pairs; round-037 2-game 50x/100x pairs and 50x rollover; round-038 3-game 500x pairs (its in-sample number should now be read as about +$1, not +$5).

## Next test
Round 041: since no pregame scoring signal has worked (totals, form, goalies), try one inside the pair legs: the gap between a player's PTS and AST NO asks (players whose assist rung is priced much tighter than points may co-cash more), and pair stacking limited to players on the same team (same-team pairs should co-cash more on quiet team nights). Test at 3-game 500x on ≥ 4-game slates with equal date weight. Also score the four frozen rules as soon as a Dec 16+ settled pool with placement asks and resumed DFO captures exists.

VERDICT_SUMMARY: without <4-game slates and with equal date weight, 3-game 500x pairs-first − tier-1-first +$0.96 [+0.26, +1.77] SUPPORTED (5/5 seeds, 11 vs 5 hit dates, top date 26%, R 2.96 vs 1.98); 3-game 1000x pairs +$0.49 [+0.001, +1.35] SUPPORTED barely (4 hit dates, Dec 12 75%); top-line pairs ≤.93 − tier-1 −$0.09 INC and − all pairs −$1.05 [−2.42, −0.10]; closing total vs pair return ρ +0.007 [−0.087, +0.100] NO SIGNAL (ESPN-filled −0.011; Poisson λ −0.005; total doesn't predict goals ρ +0.02); quiet-total game choice +$0.04 [−3.33, +3.83]; exposed only; no ticket change; confidence: moderate (500x pairs, no total signal), low (1000x)
