# Round 031 — 3-game NHL all-NO at real 1000x vs 2-game at 500x (equal $1 stake); same-player PTS + AST NO pairs at the leg level
Paper only. Prereg: PREREG.md, committed e1f3eae3c (Dec 16 1:11 AM PT; the file says "~1:13", the commit time is the real one) before any round-031 ticket was built or any pair outcome computed. Code: run_r031.py (main seed 31, seeds 3101–3105). Output: results.txt, results.json, run.log. tickets.csv and seed_tickets.csv stay on disk, not committed. Data: round_028/sig028.py pool (354 eligible games, 10,528 HY legs, Oct 21 – Dec 14); game_lines.db results, read-only. No fetches, quotes, previews, orders, sells or messages; no recorder or capture touched; snapshots.db, master.db, odds_hist.db and pm.db not opened. Dec 15 and the frozen round-028 rule were not scored. Blaine's 500x/1000x targets are ideas being tested, not rules. A miss is a selection problem.

## Counterargument first
- **Everything is exposed,** and the hits sit on few slates. G2@500x hits fall on 5 dates, G3@1000x on 5. Dec 12 alone carries 16 of G3's 30 hits and 25 of G2@500x's 50.
- **The "real" payout uses the round-021 markup fit** (log M = 0.143 + 0.0097 × legs). It was fit on real fills with at most 23 legs from one NHL game. Whether Kalshi charges extra for same-player or same-game correlation on 60-leg stacks is still unknown. The H2 finding below makes that question sharper.
- **One game (Nov 6 ANA @ CGY) has no final score in game_results.** Its legs still settle on Kalshi results, but its goals are missing from the autopsy.

## H2 — same-player PTS + AST NO legs (checked first): they win and bust TOGETHER, which helps all-NO stacks; cap test not run (preregistered gate)
4,063 player-games have both a PTS and an AST NO leg in the pool (77% of legs).
- **Lift R_pair / (R_PTS × R_AST) = 1.070 [1.060, 1.081].** The pair cashes about 7% more often than two independent legs at those prices would. R_pair is 1.030, vs R_PTS 0.985 and R_AST 0.978.
- **When one busts, the other usually follows:** P(AST busts | PTS busts) 0.534 vs 0.108 unconditional; P(PTS busts | AST busts) 0.623 vs 0.126; P(both bust | at least one) 0.404.
- By rung: PTS 2+ & AST 2+ lift 1.077 [1.062, 1.095] (both-bust 7.2% vs 0.9% if independent); PTS 3+ & AST 2+ 1.068 [1.054, 1.085]; PTS 2+ & AST 1+ 1.037 [1.018, 1.058].
- **Why this matters:** the legs are nested (2+ assists means 2+ points), so they're strongly correlated. On a ticket priced as independent legs, correlation raises the chance that all legs cash together. Bouchard's 2+ and 3+ busting together is the downside of the same correlation that makes the pair cash together more often than priced.
- **Capping each player at one leg would remove the most favorable structure in the pool.** Lift is above 1, not below, so per the prereg the cap test was not run. It would also cut 39% of the pool, the kind of cut that failed to build in rounds 026–027.
- **Caveat:** this is the same mechanism as the same-game concentration edge. If Kalshi's combo pricing already charges for same-player overlap, the edge is gone. Only a real quote can settle that.

## H1 — 3-game 1000x vs 2-game 500x at equal $1 stake: INCONCLUSIVE, leaning against on built tickets
43 dates with at least 3 eligible games (Oct 22 – Dec 14).
| arm | built | legs (max in one game) | hits (slates) | R_adj [CI] | R_adj conc. markup [CI] |
|---|---|---|---|---|---|
| G2 @ 250x | .64 | 51.5 (28.2) | 136 (12) | 5.16 [1.80, 9.14] | 3.75 [1.31, 6.62] |
| G2 @ 500x | .30 | 58.2 (31.6) | 50 (5) | 8.09 [0.54, 17.86] | 5.70 [0.38, 12.56] |
| G2 @ 1000x | .10 | 63.9 (34.6) | 2 (1) | 1.84 [0.00, 6.91] | 1.26 [0.00, 4.74] |
| **G3 @ 1000x** | **.92** | 60.4 (23.4) | 30 (5) | 3.14 [0.43, 7.15] | 2.53 [0.34, 5.76] |
Paired $1 P&L, G3@1000x minus the comparator (date-clustered 95%):
- **Primary, G3@1000x − G2@500x where both built: −$2.61 [−6.93, +0.55] → INCONCLUSIVE.** Concentration markup −$1.21 [−4.49, +1.34]. Leave-one-slate-out: −3.08 to −1.16, no sign flip. Without Nov 23 the gap shrinks most, but it stays negative. Seeds: −0.32, −1.89, +1.89, +0.92, −1.12 → UNSTABLE (pooled G3@1000x 4.50 [0.73, 9.70] vs G2@500x 6.69 [0.74, 14.58]).
- **Equal stake per attempt (unbuilt ticket = no bet): −$0.14 [−1.45, +1.33]** (conc +$0.03 [−1.09, +1.47]). Leave-one-slate-out −0.68 to +0.22; dropping Nov 23 flips it positive. Seeds per attempt: +1.12, +0.86, +2.87, +2.56, +0.42, all positive, but the main seed is −0.14. G3's advantage per attempt comes from building 92% of the time vs 30%.
- **G3@1000x − G2@1000x where both built: +$4.54 [0.00, +14.75]** (conc +$4.07 [0.00, +13.55]), INCONCLUSIVE. Seeds both-built +1.93, −1.71, +0.82, +1.86, +0.04 → SIGN-STABLE (4 of 5, pooled 4.50 vs 3.21). Per attempt +1.43 to +4.31 in all 5. **If the target is 1000x, three games beats two.** Two games rarely builds 1000x (10%) and hit on one slate.
- **By period:** Oct–Nov G3@1000x R 1.13 (7 hits, 2 slates) vs G2@500x 6.39 (22, 2 slates). December G3@1000x 6.82 (23 hits, 3 slates) vs G2@500x 10.24 (28, 3 slates). G3@1000x is weaker in both periods on a per-ticket basis.
- **Plain reading:** when both are buildable, a 2-game 500x ticket has been the better $1 than a 3-game 1000x ticket on these dates. 3-game 1000x is buildable almost every night, and it's the better way to reach 1000x than 2 games. Neither difference is statistically settled.

## Failure autopsy: which legs missed, why, and what would have avoided them
- **G3@1000x misses (7,904):** median 7 busted legs; 2.1% missed by exactly one and 5.5% by 2 or fewer. 46.5% had one game with 5+ busts. 32% of busted legs were same-player double busts (both a player's PTS and AST legs). Every ticket had same-player pairs, 15.6 per ticket on average.
  - **Blowup games that killed the most:** SEA @ CGY Oct 30, 8 goals, 177 tickets; NJD @ NYR Dec 7, 11 goals, 153; ANA @ CGY Nov 6 (no final on disk), 152; NYR @ DET Dec 11, 9 goals, 150; TOR @ SEA Oct 28, 9 goals, 142; SJS @ LAK Nov 4, 9 goals, 134.
  - **Single-leg killers:** Connor Brown 2+ (.87, TOP), CBJ @ NJD Nov 23, 5 goals: 12. Kyle Connor 2+ (.87, TOP), UTA @ WPG Nov 23, 6 goals: 11. Dylan Cozens 2+ (.87), TBL @ OTT Dec 5, 4 goals: 7. Ty Dellandrea 1+ assist (.87), NYI @ SJS: 6. Sebastian Aho 2+ (.81), TOR @ CAR Dec 5, 7 goals: 5. Kantserov 2+ (.83): 4. Nichushkin 2+ (.91): 4. Rantanen 2+ (.84): 3.
  - **Two-bust near misses:** Brown 2+ and Connor 2+ together, 8 (both Nov 23, on cashing slates). Farabee 2+ + Strome 2+ (CGY @ DET): 5. Tavares 2+ + Marchenko 2+ (VGK @ TOR): 5. Foerster 1+ assist + Reinhart 2+: 4.
- **G2@500x misses (2,510):** median 6 busts; 5.8% one-leg; 43.7% blowups; 38.9% of busted legs were same-player doubles.
  - **Blowups:** SJS @ LAK Nov 4 (9 goals) 88; NYR @ DET Dec 11 (9) 72; COL @ TOR Nov 10 (9) 50; DET @ FLA Nov 2 (8) 44; WPG @ ANA Dec 6 (7) 43.
  - **Single-leg killers:** Steven Stamkos 2+ (.90), NSH @ SEA Dec 12, 5 goals: 9. Owen Power 2+ (.90), ANA @ BUF Dec 12, 5 goals: 6. Connor Brown 2+: 4. Chinakhov 1+ assist (.82): 3. Nichushkin 2+: 3. Near misses: Heineman 1+ assist + Hutton 1+ assist (NYI @ PHI, 3 goals): 4. Rantanen 2+ + Montour 2+ (DAL @ SEA): 3.
- **Why:** the same two patterns as rounds 029–030. Either a whole game goes loud (about 45% of misses), or one or two .81–.91 legs lose to a single multi-point night on a slate that otherwise cashed (Nov 23 Brown and Connor; Dec 12 Stamkos and Power). Same-player double busts are about a third of busted legs. That's the correlation from H2 showing up on the downside, but it's the same correlation that makes those players' legs cash together on quiet nights. Capping wouldn't have saved these tickets. A Brown 2+ bust kills the ticket with or without his AST leg on it.
- **Where tickets cashed:** every game at 1–5 goals. G3: Nov 23 CGY @ OTT (3) + LAK @ MTL (3) + ANA @ SEA (5); Nov 28 WPG @ NJD (3) + CGY @ NYR (1) + OTT @ CAR (5) or TBL @ FLA (3). G2: Nov 23 CGY @ OTT + ANA @ SEA; Nov 28 TBL @ FLA (3) + CGY @ NYR (1) / NSH @ DET (5) / OTT @ CAR (5); Dec 5 PHI @ MIN (3) + CBJ @ NSH (3).
- **What would have avoided them:** nothing found on disk. Pregame game signals (rounds 025, 028, 029), player usage, form and role (026, 027, 030), game spread (030), and same-player capping (031) have all failed to cut misses without cutting cashes. The edge, if real, is in which games stay quiet, and that hasn't been predictable pregame.

## Verdict
- **Same-player PTS + AST NO legs cash together about 7% more than their separate prices imply** (lift 1.070 [1.060, 1.081]). That helps an all-NO stack, so capping a player to one leg would hurt. The cap test wasn't run.
- **3-game 1000x vs 2-game 500x at $1:** −$2.61 [−6.93, +0.55] when both build, −$0.14 [−1.45, +1.33] per attempt. INCONCLUSIVE, with no sign flip in leave-one-slate-out on built tickets. Seeds are unstable built-to-built and positive per attempt.
- **For a 1000x target, 3 games beats 2:** builds 92% vs 10%, +$4.54 [0.00, +14.75] where both built, positive in 4 of 5 seeds (SIGN-STABLE).
- Confidence: high that same-player NO legs are positively correlated (tight CI). Low on any 1000x vs 500x edge. Everything is exposed, and a few slates carry the hits.

## Ticket building
No live change. Paper guidance: if a 1000x NHL all-NO ticket is wanted, three games is the shape that can be built and has done better than two. For the best $1 per ticket on paper, two-game 500x still leads when it can be built. Don't cap players to one leg.

## Held-out
Held-out scored: 0 slates. Dec 15 and the frozen round-028 rule not scored. Promotions: 0.

## Next test
The one unknown every NHL stack result now hinges on is whether Kalshi's combo price charges for same-game and same-player correlation on 50–70 leg stacks. Every paper edge in rounds 024–031 assumes it doesn't, beyond the fitted markup. On exposed data, round 032 would refit the markup on real fills with a **same-player pair count** term next to the same-game term (round 025's concentration fit, now with pairs). That shows whether past fills with more same-player overlap cost more. If they do, re-price NR and G3@1000x with it. A live quote on one 2-game NHL stack would settle it directly, but that needs Blaine's go-ahead and has not been requested.

VERDICT_SUMMARY: same-player PTS+AST NO legs win/bust together — lift 1.070 [1.060, 1.081] (P(AST bust | PTS bust) .534 vs .108), which HELPS all-NO stacks, so the one-leg-per-player cap was not run (gate); 3-game 1000x vs 2-game 500x at $1: both-built −$2.61 [−6.93, +0.55] INC (conc −1.21 [−4.49, +1.34]), LOSO −3.08..−1.16 no flip, seeds UNSTABLE; per attempt −$0.14 [−1.45, +1.33] INC, seeds all positive; G3@1000x vs G2@1000x +$4.54 [0, +14.75] INC, seeds SIGN-STABLE (builds .92 vs .10); G3@1000x R_adj 3.14 [0.43, 7.15] on 5 slates (Dec 12 = 16 of 30 hits); misses ~46% blowups, 32–39% of busted legs are same-player doubles; exposed only; no ticket change; confidence: high (pair correlation), low (1000x vs 500x)
