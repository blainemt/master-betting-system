# Round 025 — can the pregame total, the goalie and pace pick the NHL games where an all-NO stack cashes? + real price of same-game NHL stacks
Paper only. Prereg: PREREG.md, committed 2a86f6450 (Dec 16 12:41 AM PT) before any ticket was built or any outcome by signal was looked at. Code: run_r025.py (main seed 25, seeds 2501–2505), autopsy_r025.py (re-runs the preregistered autopsy on 2-game tickets; run_r025.py had filtered it to 1-game tickets, which never build). Output: results.txt, results.json, autopsy.txt, games.csv, run.log; tickets.csv and seed_tickets.csv stay on disk, not committed. Data: round_017/rows_exposed.csv; data/game_lines.db and data/lineups.db opened read-only (mode=ro); data/real_kalshi_combos.jsonl plus round_021/combos_markup.csv. Markup: round 021 fit, log M = 0.143 + 0.0097 × legs. No fetches, no quotes, no orders, no sells, no messages. Blaine's 250x/500x/1000x targets are an idea being tested, not a rule. A miss is a selection problem.

## Counterargument first
- **Everything is EXPOSED.** Selection arms cover 52 dates (Oct 21 – Dec 14; lines start Oct 21) and 384 NHL games. Dec 15 NOT scored: rows_exposed.csv and daily/ end Dec 14. round_017's settled JSONs do hold Dec 15 settlements, but with no placement-time asks; those exist only in snapshots.db, which is off limits. Nothing fetched.
- **Hits are extremely slate-clustered.** The random NHL comparator's 250x hits sit on 10 slates and its 1000x hits on 1. Dec 12 alone carries most of the 500x hits. Every ticket CI is wide.
- **Signal data is thin.** DraftKings totals are only 5.5 or 6.5, from ESPN's "open" field captured after the fact. DFO goalies are morning projections, captured before tip for only 102 games, and stop Dec 11.
- **A one-game NHL stack can't reach 250x.** The pool tops out at 48 legs per game (median 29). So "1–2 games" is really 2 games, and a 2-game 250x ticket uses about 52 of the ~60 legs in the two games. That's basically *every* leg in both games staying NO.

## H1 — game level: does the signal pick quiet games? No.
Spearman of each pregame signal with **actual total goals** (date-clustered CI):
| signal | n | Spearman | quiet-tercile goals vs loud |
|---|---|---|---|
| T (open total + novig shift) | 381 | +0.013 [−0.078, +0.104] | 6.28 vs 6.60 |
| P (prior pace) | 327 | −0.040 [−0.120, +0.049] | 6.49 vs 6.31 |
| G (projected-goalie GA proxy) | 99 | −0.033 [−0.196, +0.147] | 6.53 vs 6.12 |
| Q (combined) | 381 | −0.045 [−0.130, +0.055] | 6.54 vs 6.25 |
5.5-total games averaged 6.57 goals (n 96) against 6.34 for 6.5-total games (n 288). Zero busted legs in 12.5% vs 17.0% of games, leg R 0.966 vs 0.985. In this sample the total pointed slightly the wrong way.

All-NO stack survival, quiet tercile vs loud tercile, lowest-ask-first K legs from one game, R = hits / Σ product of asks:
| signal | K=10 ratio quiet/loud | K=20 ratio quiet/loud |
|---|---|---|
| T | 0.92 [0.59, 1.39] | 0.70 [0.41, 1.13] |
| P | 0.65 [0.38, 1.05] | 0.92 [0.46, 1.68] |
| G | 0.30 [0.05, 0.75] REFUTED | 0.26 [0.00, 1.01] |
| Q | 0.62 [0.39, 0.94] REFUTED | **0.61 [0.33, 1.02] (prereg primary: INCONCLUSIVE, leaning wrong way)** |
Leg-level R was flat (ratios 0.98–1.00). The market doesn't price these games differently either: mean NO ask 0.904 quiet vs 0.902 loud. Quiet-Q games actually lost slightly more NO legs (NO win 87.6% vs 89.0%).

## H2 — tickets at real post-markup payouts (main seed 25)
| build | band | built | legs | hits (slates) | R_adj [CI] | $1 P&L [CI] |
|---|---|---|---|---|---|---|
| QS quiet stack (Q) | 250x | .31 | 52.8 | 22 (1) | 1.40 [0.00, 4.64] | +$0.39 [−1.00, +3.63] |
| QS | 500x | .13 | 59.7 | 0 | 0.00 | −$1.00 |
| QS | 1000x | .06 | 66.7 | 0 | 0.00 | −$1.00 |
| NR random NHL games | 250x | .30 | 51.7 | 74 (10) | 4.86 [1.44, 9.39] | +$3.84 [+0.42, +8.39] |
| NR | 500x | .14 | 58.9 | 28 (5) | 8.01 [0.73, 19.91] | +$6.95 [−0.28, +18.72] |
| NR | 1000x | .05 | 66.7 | 2 (1) | 3.24 [0.00, 12.86] | +$2.44 [−1.00, +12.59] |
| QT total only | 250x / 500x / 1000x | .31 / .13 / .06 | 53–67 | 0 / 0 / 0 | 0 | −$1.00 |
| QP pace only | 250x / 500x / 1000x | .28 / .13 / .05 | 52–68 | 49 (2) / 0 / 0 | 3.54 [0, 9.38] / 0 / 0 | |
| QG goalie only | 250x / 500x / 1000x | .11 / .04 / .00 | 55–63 | 0 / 0 / — | 0 | |
| LS loudest by Q | 250x / 500x / 1000x | .34 / .16 / .08 | 52–66 | 164 (2) / 21 (1) / 2 (1) | 9.57 [0, 25.7] / 5.16 [0, 17.2] / 2.08 [0, 6.65] | |
Paired against NR on the same draws ($1 P&L diff):
- **QS − NR (primary):** 250x −$3.54 [−9.81, +2.32]; 500x −$10.08 [−28.99, 0.00]; 1000x 0 vs 0 hits. All INCONCLUSIVE, with every point negative.
- **QT − NR:** 250x −$4.68 [−9.91, −0.94] and 500x −$12.59 [−33.16, −0.45], both **REFUTED**.
- Others: QP −$1.01 [−7.99, +5.10] at 250x. LS +$4.56 [−2.77, +15.48] at 250x. Both INCONCLUSIVE.
- Built share matched NR (QS within ±0.01), except QG, which built far less (−0.19) because of goalie coverage.

**Seeds 2501–2505:** QS R_adj at 250x 0.92–1.07 against NR 4.31–5.18, and 0.00 at 500x and 1000x in every seed. The paired diff was negative in 5 of 5 seeds at 250x and 500x. Pooled at 250x: QS 0.96 [0.00, 3.19] vs NR 4.68 [1.73, 8.40]. At 500x: QS 0.00 vs NR 6.20 [1.02, 13.07]. Call: **SIGN-STABLE-NEG**. Quiet selection loses to random games.

Sensitivity (round 024 concentration markup, same tickets re-priced): NR 250x 3.37 [1.00, 6.49], 500x 5.19 [0.48, 12.90], 1000x 1.96 [0.00, 7.84].

## Failure autopsy: which games and legs failed, and what would have avoided them
- **QS picked the wrong games.** 56% of its picks were 5.5-total games (25% of the pool). Those picks averaged 6.52 goals and 3.9 busted legs per game, against 6.40 and 3.4 for all games. Only 9 of 66 picks (13.6%) had zero busted legs, against 15.9% of all games. Examples: NYR @ DET Dec 11 (5.5 total, 9 goals, 12 of 32 legs busted), MIN @ CBJ Dec 10 (5.5 total, 11 goals), TBL @ STL Dec 13 (5.5 total, 9 goals, 7 of 34 busted). QS's only hitting slate was Dec 7.
- **Misses weren't near-misses.** The median missed QS ticket had 7 busted legs. Only 2.3% missed by exactly 1 leg, and 6.5% by 2 or fewer.
- **Busting legs by family** (ticket-weighted): PTS 2+ 15,984; AST 2+ 10,109; AST 1+ 7,441; PTS 3+ 3,203. By ask band: .80–.88 202, .88–.97 166. Most frequent busting legs included Alex Newhook AST 1+ (.81), Jake Sanderson PTS 2+ (.86), Kaprizov PTS 2+/3+, Rantanen PTS 3+ (.93), Lane Hutson PTS 2+ and Tyler Seguin PTS 1+/2+ (all in autopsy.txt). That's top-line and power-play-1 skaters.
- **Where random stacks cashed:** two games that each finished 1–6 goals with 0–1 busted legs. Examples: VAN @ LAK + WSH @ COL Dec 12 (5 and 2 goals, 0 busted, cashed 1000x); CGY @ OTT + ANA @ SEA Nov 23; OTT @ BUF + CGY @ SEA Nov 4 (3 goals each). Most were 6.5-total games.
- **What signal would have avoided the misses:** none of the pregame candidates tested. Busted-leg share correlates +0.695 with actual goals, but only −0.03 to −0.07 with total, pace, goalie, combined Q, favourite strength, mean ask and legs per game (exploratory). The quiet game is real but not predictable from game-level lines. The next lever is **player-level**: the bust list is top-line and power-play-1 skaters.

## H3 — real price of same-game NHL stacks
Of 236 priced fills, 24 have 5+ legs in one NHL game, 10 have 10+, 4 have 15+ and 2 have 20+. **None has 25+.** The most legs in one NHL game in any fill is 23, in a 77-leg, 28-game ticket on Dec 8. The fills inside 1–2 games top out at 10 legs. **No real fill looks like a 50–70 leg, 2-game NHL stack**, so these tickets have no real price yet.

Concentration fit (prereg threshold met, 24 fills): log M = 0.099 + 0.0063 legs + **0.0156 max-legs-in-one-game (se 0.0056)** + 0.098 hasNHL. Concentration raises the markup, and the effect is significant. At 60 legs with 30 in one game, M is about 2.83, against 2.06 from the round 021 fit (about ×1.37). At 60 in one game, M is 4.53. Both are extrapolated past a max of 31. At ×1.37, NR 250x would fall to roughly 3.5 and 1000x to roughly 2.4, still above 1 on points. A market maker who priced the full same-game correlation would take more. **One real quote on a concentrated 2-game NHL stack is still the deciding unknown, and it needs Blaine's go-ahead. Not requested.**

## Verdict
- **Quiet-game selection by pregame total, goalie and pace does NOT pick the NHL games where an all-NO stack cashes.** None of the signals predicts actual goals (|ρ| ≤ 0.05). The quiet stack lost to random games at every band and in every seed: QS 500x/1000x had 0 hits in 6 seeds, the total-only build was REFUTED against random at 250x and 500x, and the game-level Q K=10 survival ratio was 0.62 [0.39, 0.94].
- **Random 2-game NHL-only HY stacks stay the strongest big-multiple build on paper:** 250x 4.86 [1.44, 9.39], seeds pooled 4.68 [1.73, 8.40]. That's slate-clustered (10 slates) and on an untested price.
- For Blaine's 250x/500x/1000x idea, the path is still 2-game NHL all-NO stacks. Picking *which games* needs a player-level or in-day signal, not the total line.
- Confidence: moderate that total, pace and goalie don't help (consistent across signals, seeds and levels). Low on the size of any NR edge.

## Ticket building
No live change. Paper guidance: don't pick NHL stack games by low total, pace or projected goalie. 1-game NHL stacks can't reach 250x. Big NHL stacks need 2 games.

## Held-out
Held-out scored: 0 slates (no Dec 15+ pool with placement asks on disk). Promotions: 0. The frozen arms (round 001, round 022, round 023 HY addendum) are unchanged.

## Next test
Round 026, player-level: **drop the bust-prone skaters.** Using lineups.db roles (DFO F1 line, PP1 unit, read-only, pregame captures only), test an NHL 2-game HY stack that excludes PP1 and first-line forwards' PTS 2+ and AST legs, then refills from lower-usage players and defensemen without a PP role. Compare it with NR at real 250x/500x/1000x, paired on the same game pairs, with leg-level R by role first. Also: score the frozen held-out arms once a complete settled Dec 15+ pool with placement asks is on disk. The real-quote step on a concentrated 2-game NHL stack stays pending Blaine's go-ahead.

VERDICT_SUMMARY: quiet-game selection by pregame total/goalie/pace does NOT pick NHL games where all-NO stacks cash — no signal predicts actual goals (Spearman T +0.013 [−0.078, +0.104], P −0.040, G −0.033, Q −0.045 [−0.130, +0.055]); game-level Q quiet/loud survival K10 0.62 [0.39, 0.94] REFUTED, K20 0.61 [0.33, 1.02] INC; QS vs random NHL games paired $1 P&L 250x −3.54 [−9.81, +2.32], 500x −10.08 [−28.99, 0], 1000x 0 v 0 hits (INC, all negative), QT−NR REFUTED at 250x/500x, seeds SIGN-STABLE-NEG (QS 500x/1000x 0 hits in 6 seeds); random 2-game NHL HY 250x R_adj 4.86 [1.44, 9.39] (10 slates), seeds pooled 4.68 [1.73, 8.40]; 1-game NHL can't reach 250x; busts are top-line/PP1 PTS 2+ and AST legs, misses median 7 busted legs; real fills max 23 legs in one NHL game, 0 with 25+, concentration markup +0.0156/leg-in-game (se 0.0056) → ~×1.37 at 30/game, still no real price for 2-game NHL stacks; Dec 15 not scored; exposed only; no ticket change; confidence moderate (selection null), low (NR edge size)
