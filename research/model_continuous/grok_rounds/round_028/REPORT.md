# Round 028 — game-level selection by non-usual goalie and back-to-back for 2-game NHL all-NO HY stacks
Paper only. Prereg: PREREG.md, committed 329f0fbe7 (Dec 16 12:59 AM PT; the file says "~1:10", the commit time is the real one) before any round-028 outcome was computed. Only a no-outcome coverage check ran first. Code: sig028.py (game flags), run_r028.py (main seed 28, seeds 2801–2805). Output: results.txt, results.json, run.log. tickets.csv and seed_tickets.csv stay on disk, not committed. Data: round_017/rows_exposed.csv through round_027/sig027.py; data/lineups.db and data/game_lines.db opened read-only. No fetches, quotes, previews, orders, sells or messages; snapshots.db, master.db, odds_hist.db and pm.db not opened. Blaine's 250x/500x/1000x targets and "who has an off game" are ideas being tested, not rules. A miss is a selection problem.

## Counterargument first
- **This re-tests the same exposed games where round 027 found the lead after the fact.** "Replicates" here means the lead holds up under a cleaner definition. It does **not** mean independent confirmation.
- **The flag is common.** 55% of games have a non-usual goalie by this definition (193 of 351 with results), and 62% are selected (SEL = non-usual goalie or back-to-back). So it's a mild tilt, not a sharp filter.
- **About half the DFO captures are "Last Game" lineups.** There, a "non-usual goalie" means the previous game was started by someone other than the usual starter, not a confirmed backup tonight. No confirmed-starter data is on disk.
- **The stack results rest on a handful of slates.** SS 250x hits fall on 5 slates, NR on 11. Dec 12 and Nov 28 carry most of the high-band hits.

## Reconciling with round 025
Round 025's goalie signal was a goals-against quality score for the projected starter, using only the earliest same-day capture (102 games). Its backup flag was secondary and never reported. Round 027's flag came from the legs (each leg's opposing goalie, latest capture within 3 days). This round flags both teams per game. It agrees with round 027's flag on 87% of games, and round 027's version reproduces at 5.95 vs 6.75 goals. So round 025 found that goalie *quality* doesn't predict goals. That doesn't contradict "a non-usual starter in the lineup means fewer goals". The two are different signals.

## H1 — actual goals first: the lead REPLICATES on the same data (preregistered call)
Flagged vs not, mean actual goals, date-clustered 95% CI:
| flag | all | Oct–Nov | Dec 1–14 |
|---|---|---|---|
| SEL (goalie or back-to-back) | 6.19 vs 6.79, **−0.60 [−1.18, −0.05]** (219/132) | −0.64 [−1.43, +0.21] | −0.52 [−1.12, +0.16] |
| Non-usual goalie (any capture) | 6.18 vs 6.70, −0.53 [−1.08, +0.02] | −0.48 [−1.22, +0.32] | −0.65 [−1.25, +0.05] |
| Projected-lineup captures only | 6.33 vs 6.86, −0.53 [−1.52, +0.37] (125/49) | −0.52 | −0.55 (25/9) |
| "Last Game" captures only | 6.31 vs 7.02, −0.70 [−1.33, −0.03] (105/58) | −0.42 [−1.27, +0.70] | −1.36 [−2.40, −0.17] |
| Same-day captures (round 025's capture rule) | 6.20 vs 7.27, −1.07 [−2.22, +0.21] (74/41) | −1.18 | n/a (3 games) |
| Back-to-back | 5.97 vs 6.54, −0.57 [−1.06, −0.01] | **−0.80 [−1.40, −0.19]** | **+0.01 [−0.86, +0.86]** |
- Every goalie version points the same way, about −0.5 to −1.1 goals, in both periods. Most individual CIs touch 0.
- **Back-to-back is entirely an October–November effect.** In December it's zero.
- **The market already prices most of it.** At the leg level, the ratio of NO wins to NO price in SEL games vs other games is 1.006 [0.980, 1.032]. Fewer goals, but the NO legs in those games are priced to match.

## H2 — tickets: SS (both games selected) vs random 2-game NHL, same date and draw
43 dates with at least 2 selected games (Oct 21 – Dec 14). R_adj = hits / Σ(1/payout) after the round-021 markup; conc = round-025 concentration markup.
| arm | band | built | hits (slates) | R_adj [CI] | R_adj conc [CI] |
|---|---|---|---|---|---|
| NR random | 250x | .58 | 111 (11) | 4.58 [1.39, 8.44] | 3.32 [1.00, 6.10] |
| NR | 500x | .28 | 40 (4) | 6.80 [0.49, 15.66] | 4.76 [0.34, 10.98] |
| NR | 1000x | .10 | 1 (1) | 0.96 [0.00, 3.74] | 0.64 [0.00, 2.52] |
| **SS both selected** | 250x | .56 | 137 (5) | 5.89 [0.50, 14.09] | 4.26 [0.36, 10.18] |
| SS | 500x | .24 | 39 (2) | 7.84 [0.00, 25.25] | 5.49 [0.00, 17.61] |
| SS | 1000x | .09 | 6 (1) | 6.59 [0.00, 26.53] | 4.40 [0.00, 17.85] |
| BKS both non-usual goalie | 250x / 500x / 1000x | .56 / .26 / .09 | 129 (4) / 31 (1) / 3 (1) | 5.73 / 5.88 / 3.36 | |
| S1 one selected + one random | 250x / 500x / 1000x | .58 / .28 / .10 | 142 (9) / 55 (4) / 9 (1) | 5.88 [1.63, 11.46] / 9.61 / 8.84 | 4.25 [1.18, 8.33] |
Paired $1 P&L vs NR (both built):
- **SS 250x (primary): +$1.22 [−2.13, +5.91] → INCONCLUSIVE.** With the concentration markup it's +$0.87 [−1.61, +4.33].
- SS 500x: +$4.50 [−2.43, +18.32]. SS 1000x: +$5.00 [0.00, +38.78] (6 hits, all one slate). Both INCONCLUSIVE.
- BKS 250x +$0.80 [−2.37, +5.00]; BKS 1000x −$2.52. S1 250x +$1.53 [−0.98, +4.67]; S1 500x +$5.56 [0.00, +17.63]. All INCONCLUSIVE.
- Built share matches random (within −0.04), so selection doesn't cost buildability. That's unlike rounds 026 and 027.
- **Seeds 2801–2805, SS − NR:** 250x +0.66 to +0.88 in 4 of 5 seeds, pooled SS 6.15 [0.37, 14.28] vs NR 5.60 [1.67, 10.28] → **SIGN-STABLE** (positive but small and wide). 500x and 1000x UNSTABLE.
- **By period:** Oct–Nov 250x SS 7.05 (4 slates) vs NR 3.44 (6 slates). December 250x SS 4.40 (1 slate) vs NR 6.14 (5 slates). At 500x/1000x the December edge is one slate (Dec 12). No period shows a clean, consistent edge.
- **Concentration, not breadth.** SS hit more tickets on fewer slates: it cashes big when the selected games are quiet, and it misses whole slates that random catches.

## Failure autopsy: which legs missed, why, and what would have avoided them
- **SS 250x misses (4,680):** median 6 busted legs; 4.3% missed by exactly one leg and 11.4% by 2 or fewer. NR is about the same (median 6, 5.3% one-leg).
- **Single-leg killers in selected games (unique date and pair):** Steven Stamkos 2+ points (.90, top line), NSH @ SEA (5 goals), 8 at 250x and 8 at 500x. Owen Power 2+ (.90, PP defenseman), ANA @ BUF (5 goals), 7 + 7. Lucas Raymond 2+ (.82, top line), DET @ TBL (2 goals), 4: he busted in a 2-goal game. Egor Chinakhov 1+ assist (.82, PP2), OTT @ PIT (5 goals), 3 + 3. Emil Heineman 1+ assist (.88), NYI @ PHI (3 goals, goalie and back-to-back both flagged), 3. Also Kucherov 2+ (.80), Halliday 1+ assist (.80), Nylander 2+ (.89), Verhaeghe 2+, Stankoven 2+ and Guenther 2+, 2 each.
- **Why:** most misses are one selected game that went loud anyway. The selected games that busted the most were BUF @ ANA (13 goals), WSH @ SEA (9), PIT @ MTL (9), WPG @ TBL (10) and ANA @ STL (14), all flagged for a non-usual goalie. The flag lowers the average by about half a goal, but plenty of flagged games still go to 9–14. Single-leg killers like Raymond (in a 2-goal game) and Heineman (in a 3-goal game) were one player's point in a quiet game. No game-level flag avoids those.
- **What would have avoided them:** not this flag alone. The cashes came where both games ended with about 1–5 goals: Nov 14 EDM @ TOR (1) + BUF @ DAL (2); Nov 28 TBL @ FLA (3) + NSH @ DET (5) or CGY @ NYR (1); Dec 12 PIT @ TBL (3) + VAN @ LAK (5) or WSH @ COL (2). The missing signal is still something that predicts 9+ goal games. The non-usual goalie flag moves the average but doesn't screen out blowups.

## Verdict
- **Goals: the lead holds up on the same data.** Games with a non-usual goalie or a back-to-back average about 0.6 fewer goals, −0.60 [−1.18, −0.05], in the same direction in both periods. The back-to-back part is October–November only. Because this is the same data where the lead was found, it isn't independent proof.
- **Tickets: picking both stack games from those games is not a proven edge.** At 250x, +$1.22 per $1 ticket [−2.13, +5.91], INCONCLUSIVE. It's positive in 4 of 5 reruns, but on fewer hitting slates than random. 500x and 1000x are INCONCLUSIVE and rest on 1–2 slates.
- **Kalshi's NO prices in those games already reflect most of the lower scoring** (leg ratio 1.006 [0.980, 1.032]).
- Random 2-game NHL all-NO HY stacks remain the reference build: 250x 4.58 [1.39, 8.44] here, 5.60 [1.67, 10.28] pooled over seeds, 3.32 [1.00, 6.10] under the concentration markup.
- Confidence: moderate on the goals relationship (consistent direction, re-test on same data). Low on any ticket edge from it.

## Ticket building
No live change. Paper guidance: a non-usual-goalie game is a mild plus for an NHL all-NO stack (about half a goal quieter), but it doesn't screen out blowups. Don't pick stack games on it alone.

## Held-out
Held-out scored: 0 slates (no Dec 15+ pool with placement asks on disk). Promotions: 0. The frozen arms are unchanged.

## Next test
Round 029: **freeze the SEL rule and the S1/SS stack builds now, and score them only on slates after Dec 15**, once a settled pool with placement asks exists outside snapshots.db. That's the only way to get an independent read on this lead. Meanwhile, on exposed data, look for a pregame signal of **9+ goal blowups**, since that is what kills both SS and NR tickets. Candidates are both teams' recent goals-for/against form (game_results, strictly prior) and a weak-goalie-vs-strong-offense mismatch. Score it as a game-level screen on top of SEL, paired against random. A real quote on a long 2-game NHL stack is still the deciding unknown, and it needs Blaine's go-ahead. Not requested.

VERDICT_SUMMARY: game-level non-usual-goalie/back-to-back selection (SEL) — goals REPLICATE on same exposed data: 6.19 vs 6.79, −0.60 [−1.18, −0.05], Oct–Nov −0.64, Dec −0.52; goalie flag −0.53 [−1.08, +0.02] (Last-Game captures −0.70 [−1.33, −0.03], projected −0.53 [−1.52, +0.37]); B2B −0.80 [−1.40, −0.19] Oct–Nov only, Dec +0.01; leg R SEL/non 1.006 [0.980, 1.032] (priced in); tickets SS−NR 250x +$1.22 [−2.13, +5.91] INCONCLUSIVE (primary), 500x +4.50 [−2.43, +18.32], 1000x +5.00 [0, +38.78] one slate; seeds 250x SIGN-STABLE (4/5, pooled SS 6.15 vs NR 5.60), 500x/1000x UNSTABLE; SS hits on 5 slates vs NR 11; misses still whole loud flagged games (BUF@ANA 13g, ANA@STL 14g); exposed only, not independent; no ticket change; confidence: moderate (goals link), low (ticket edge)
