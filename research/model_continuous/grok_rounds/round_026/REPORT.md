# Round 026 — player level: drop first-line / PP1 forwards from 2-game NHL all-NO stacks, refill with low-usage forwards and non-PP defensemen
Paper only. Prereg: PREREG.md, committed 8a65d633b (Dec 16 12:49 AM PT; the file says "~12:55", the commit time is the real one) before any ticket was built or any outcome split by role. Only a no-outcome coverage check ran first. Code: run_r026.py (main seed 26, seeds 2601–2605). Output: results.txt, results.json, autopsy_nr.txt (exploratory NR miss breakdown), run.log; tickets.csv and seed_tickets.csv stay on disk, not committed. Data: round_017/rows_exposed.csv; data/lineups.db and data/game_lines.db opened read-only (mode=ro). Roles come from each player's latest DFO capture before tip and within 3 days of it, so they're pregame only (median 20.7 h before tip). Markup: round 021 fit (primary), plus round 025 concentration fit as sensitivity. No fetches, no quotes, no orders, no sells, no messages. Blaine's 250x/500x/1000x targets and his "who has an off game" idea are being tested, not treated as rules. A miss is a selection problem.

## Counterargument first
- **Everything is EXPOSED.** That's 49 dates (Oct 21 – Dec 14) and 354 eligible NHL games (both teams had a pregame DFO capture). October coverage is thin (26% of leg rows), and Nov–Dec is 98%. DFO captures stop on Dec 11 (Dec 12 03:43Z), so Dec 12–14 roles are 1–3 days stale. Dec 15 is NOT scored: no placement asks exist outside snapshots.db.
- **The round 025 bust list was a base rate, not a signal.** TOP skaters (first-line or PP1 forwards) make up 54% of the HY NHL legs (5,663 of 10,528) and 52% of the legs on random 250x tickets. Kalshi mostly lists props for top players, so TOP legs dominate both the busts and the cashes.
- **Hits are slate-clustered.** NR 250x hits fall on 12 slates. Dec 12 alone carries most of them, and the 1000x hits all come from one pair (WSH @ COL + VAN @ LAK, Dec 12).

## H1 — leg level by role (checked first): roles do NOT separate
R = NO wins / Σ NO ask, date-clustered 95% CI:
| role | n | NO win | mean ask | R [CI] |
|---|---|---|---|---|
| TOP (F1 or PP1 forward) | 5,663 | .885 | .900 | 0.984 [0.969, 0.997] |
| F_PP2 (f2–f4 on PP2) | 1,846 | .879 | .908 | **0.968 [0.948, 0.986]** (worst) |
| F_LOW (f2–f4, no PP) | 479 | .887 | .896 | 0.991 [0.954, 1.028] |
| D_PP | 2,093 | .887 | .905 | 0.980 [0.958, 1.001] |
| D_NOPP | 288 | .878 | .900 | 0.976 [0.935, 1.021] |
| REFILL (F_LOW + D_NOPP) | 767 | .884 | .897 | 0.985 [0.957, 1.014] |
- **TOP / REFILL = 0.998 [0.968, 1.029] → H1 INCONCLUSIVE.** It sits right on 1, so TOP legs are not more bust-prone per dollar of price. TOP / non-TOP is 1.006 [0.991, 1.021].
- By family: TOP PTS 2+ 0.996 [0.98, 1.02]; TOP AST 2+ 0.978 [0.96, 0.99]; F_PP2 PTS 2+ 0.971 [0.95, 0.99]; F_PP2 AST 1+ 0.941 [0.89, 1.00]; D_NOPP AST 1+ 0.949 [0.88, 1.03]. Every group is at or slightly under its price. None sits clearly above it.
- **The market already prices usage.** A depth player's 1+ assist NO is priced lower, so it busts at about the same rate per dollar as a top-liner's 2+ points NO.

## H2 — tickets at real post-markup payouts (main seed 26)
| build | band | built | legs (max in one game) | TOP/REF legs | hits (slates) | R_adj [CI] | $1 P&L [CI] | R_adj conc. markup [CI] |
|---|---|---|---|---|---|---|---|---|
| NR random 2-game | 250x | .61 | 51.9 (28.4) | 27.1/4.9 | 125 (12) | 4.34 [1.32, 8.12] | +$3.35 [+0.33, +7.15] | 3.14 [0.95, 5.89] |
| NR | 500x | .27 | 58.9 (31.9) | 29.3/7.0 | 40 (4) | 6.23 [0.23, 15.61] | +$5.22 [−0.77, +14.62] | 4.38 [0.16, 10.95] |
| NR | 1000x | .11 | 66.8 (36.1) | 31.7/10.2 | 2 (1) | 1.59 [0.00, 6.70] | +$0.63 [−1.00, +5.81] | 1.08 [0.00, 4.55] |
| **DP drop TOP + refill** | 250x | **.01** | 48.7 | 0/19 | 0 (0) on 57 tickets | 0.00 | −$1.00 | 0.00 |
| DP | 500x / 1000x | **.00 / .00** | — | — | — | — | — | — |
| DS refill only | all | .00 | — | — | — | — | — | — |
| TF TOP legs first (contrast) | 250x | .61 | 52.5 | 33.4/3.9 | 138 (12) | 4.82 [1.88, 8.34] | +$3.85 [+0.91, +7.37] | 3.50 [1.36, 6.07] |
| TF | 500x | .27 | 59.3 | 34.4/6.0 | 44 (5) | 6.88 [0.77, 16.60] | +$5.86 [−0.23, +15.59] | 4.84 [0.54, 11.64] |
| TF | 1000x | .11 | 67.1 | 35.8/9.3 | 2 (1) | 1.61 [0.00, 6.72] | +$0.61 [−1.00, +5.74] | 1.09 [0.00, 4.60] |
- **DP − NR (primary, 250x):** only 57 pairs built, with 0 vs 0 hits and a diff of $0.00. That's INCONCLUSIVE in form, but really **NOT BUILDABLE**: built share was −0.60 [−0.70, −0.51] against NR at 250x, −0.27 at 500x and −0.11 at 1000x.
- **Why it can't build:** a median game has 30 HY legs. Only 13 are non-TOP, and only **2 are REFILL** (F_LOW or D_NOPP). Two games give about 26 non-TOP legs, and 250x after markup needs about 50 legs.
- **TF − NR:** 250x +$0.50 [−0.19, +1.15], 500x +$0.64 [−0.01, +1.38], 1000x −$0.02 [−0.07, 0.00]. All INCONCLUSIVE. The point estimates lean **the opposite way from the idea**: front-loading TOP legs did as well as random or slightly better.
- **Seeds 2601–2605:** DP built 0 tickets at 500x and 1000x in every seed and had 0 hits at 250x. NR pooled 250x 4.47 [1.47, 8.09], 500x 5.89 [0.66, 14.31], 1000x 1.58 [0.00, 6.49]. 250x call: SIGN-STABLE-NEG (DP 0 hits). 500x and 1000x can't be called because DP had no tickets.
- **Concentration markup (round 025 fit) applies here,** since these are 2-game NHL stacks with 28–36 legs in one game. It cuts NR to 3.14 / 4.38 / 1.08 at 250x / 500x / 1000x. That's still above 1 on points at 250x, with the CI lower bound at 0.95. It's extrapolated past the largest same-game fill (31 legs in one game), so it isn't a real price.

## Failure autopsy: which legs missed, why, and what would have avoided them
- **DP's 57 tickets (all 250x):** busted legs were D_PP 114, F_LOW 57 and F_PP2 57 (ticket-weighted). Median 4 busts, with no 1-bust misses. The named busts were Lane Hutson 2+ points (.82/.85, D_PP, PP1 quarterback), Timo Meier 2+ (.89, F_PP2) and Kevin Stenlund 1+ assist (.90, F_LOW). Dropping TOP pushed the stacks onto PP defensemen and PP2 forwards, which are no safer (R 0.980 and 0.968).
- **NR misses (exploratory, autopsy_nr.txt):** each role's share of busts matches its share of legs. At 250x, TOP is 51.4% of busts against 52.3% of legs. D_PP is 20.5% of busts and F_PP2 18.7%. The median miss had 5 busted legs, 3.8% missed by exactly 1 and 11.5% by 2 or fewer. So misses are whole loud games, not one bad player.
- **Single-leg killers on NR 250x/500x** (1-bust misses, unique date/pair): Owen Power 2+ (.90, D_PP) 7+8, Steven Stamkos 2+ (.90, TOP) 5+9, Connor Brown 2+ (.87, TOP) 4+4, Kyle Connor 2+ (.87, TOP) 4, Egor Chinakhov 1+ assist (.82, F_PP2) 3+3, Nils Hoglander 1+ assist (.81, F_PP2) 3+2, Emil Heineman 1+ assist (.81/.88, F_LOW) 6. They come from every role. Usage role would not have avoided them.
- **Where stacks cashed:** pairs where both games finished with about 1–5 goals, for example Dec 12 EDM @ OTT (1 goal) + PIT @ TBL (3), and WSH @ COL (2) + VAN @ LAK (5, cashed 1000x). Also Nov 23 CGY @ OTT (3) + ANA @ SEA (5), and Nov 4 OTT @ BUF (3) + CGY @ SEA (3). The cashes were driven by the games, not by the players chosen.
- **What signal would have avoided the misses:** not lineup role. Not the game total, pace or goalie either (round 025). The misses track actual game goals (round 025: busted-leg share ρ +0.695 with goals). Both pregame layers tested so far, game lines and usage role, have failed to predict which games stay quiet. The player-level signals still untested are form, fatigue, line changes and the opposing goalie as actually confirmed.

## Verdict
- **Dropping first-line and PP1 forwards does NOT improve NHL big stacks. Such a ticket mostly can't be built at all.** At the leg level, TOP legs are priced as fairly as the refill legs (ratio 0.998 [0.968, 1.029]). At the ticket level, the drop-and-refill build reached 250x on 1% of pairs, against 61% for random, and never reached 500x or 1000x. The 57 tickets it did build had 0 hits.
- The round 025 bust list (Hutson, Kaprizov, Rantanen and others) reflected TOP legs being 54% of the pool, not those legs being mispriced.
- **Random 2-game NHL all-NO HY stacks remain the strongest big-multiple build on paper:** 250x 4.34 [1.32, 8.12], 5 seeds pooled 4.47 [1.47, 8.09]. Under the concentration markup it's 3.14 [0.95, 5.89]. That's 12 slates, on an untested real price.
- Confidence: moderate that usage role is not a selection lever here (flat leg R, structural infeasibility, consistent across seeds). Low on the size of any NR edge.

## Ticket building
No live change. Paper guidance: don't exclude top-line or PP1 skaters from NHL all-NO stacks. Their legs are fairly priced, and big NHL stacks need them to reach 250x+. If anything, F_PP2 legs (PP2 forwards, R 0.968 [0.948, 0.986]) are the weakest role on price. That's an exploratory lead, not a rule.

## Held-out
Held-out scored: 0 slates (no Dec 15+ pool with placement asks on disk). Promotions: 0. The frozen arms are unchanged.

## Next test
Round 027: **player-level "off game" signals at the leg level first,** using pregame data on disk only:
1. Line movement between DFO captures: demoted (F1→F2/F3 or off PP1) versus promoted versus unchanged.
2. Team back-to-back.
3. Opposing projected goalie (DFO g1) versus that team's usual starter.
4. The player's recent points rate versus the season rate implied by the line (game_lines/ESPN history, read-only).
Check leg R by each signal. Only if a signal separates at the leg level (CI clear of 1), test a light trim, such as swapping out F_PP2 and flagged legs, on random 2-game NHL stacks at real 250x/500x/1000x, paired with NR. Also: score the frozen held-out arms once a settled Dec 15+ pool with placement asks is on disk. A real quote on a concentrated 2-game NHL stack is still the deciding unknown, and it needs Blaine's go-ahead. Not requested.

VERDICT_SUMMARY: dropping first-line/PP1 forwards (TOP) from 2-game NHL all-NO HY stacks does NOT help — leg R TOP 0.984 [0.969, 0.997] vs REFILL (F_LOW+D_NOPP) 0.985 [0.957, 1.014], ratio 0.998 [0.968, 1.029] INC; F_PP2 weakest 0.968 [0.948, 0.986]; DP (drop TOP, refill) builds 250x on 1% of pairs vs NR 61% (built diff −0.60 [−0.70, −0.51]), 0 at 500x/1000x, 0 hits on 57 tickets — median game has 30 HY legs, 13 non-TOP, 2 REFILL; TOP-first contrast vs NR 250x +$0.50 [−0.19, +1.15], 500x +$0.64 [−0.01, +1.38] INC (leans against the idea); NR 250x R_adj 4.34 [1.32, 8.12], seeds pooled 4.47 [1.47, 8.09], concentration markup 3.14 [0.95, 5.89]; busts by role ∝ leg share (TOP 51% of busts / 52% of legs), misses are whole loud games (median 5 busts); round 025 bust list was base rate; Dec 15 not scored; exposed only; no ticket change; confidence moderate (role null), low (NR edge size)
