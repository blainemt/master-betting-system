# Round 030 — spread the stack: 3- and 4-game vs 2-game NHL all-NO HY stacks; classify 2-game misses; top-2 PTS 2+ players at the leg level
Paper only. Prereg: PREREG.md, committed 42e04a2e8 (Dec 16 1:08 AM PT; the file says "~1:10", the commit time is the real one) before any round-030 ticket was built or any outcome split by the top-2 flag. Code: sig030.py (top-2 flag), run_r030.py (main seed 30, seeds 3001–3005). Output: results.txt, results.json, run.log. tickets.csv and seed_tickets.csv stay on disk, not committed. Data: round_028/sig028.py pool (354 eligible games, 10,528 HY legs, Oct 21 – Dec 14); round_017 rows for PTS 2+ asks; game_lines.db results, read-only. No fetches, quotes, previews, orders, sells or messages; no recorder or capture touched; snapshots.db, master.db, odds_hist.db and pm.db not opened. Dec 15 and the frozen round-028 held-out rule were not scored. Blaine's 250x/500x/1000x targets are ideas being tested, not rules. A miss is a selection problem.

## Counterargument first
- **Everything is exposed.** 37 dates with at least 4 eligible games (Oct 22 – Dec 14).
- **The 2-game "edge" this round measures against is itself unproven.** It's exposed, it rests on 10 hitting slates at 250x, and its real price is untested. The concentration markup is extrapolated past the largest same-game fill (31 legs in one game).
- **G3/G4 vs G2 pairs on the same date and draw index, but each arm draws its own games.** The pairing removes date effects, not game effects.

## H1 — spreading the stack across more games: worse at 250x and 500x (primary REFUTED)
| arm | band | built | legs (max in one game) | hits (slates) | R_adj [CI] | R_adj conc. markup [CI] |
|---|---|---|---|---|---|---|
| G2 two games | 250x | .61 | 52.4 (28.7) | 118 (10) | 5.39 [1.60, 10.02] | 3.90 [1.16, 7.26] |
| G2 | 500x | .29 | 59.8 (32.4) | 41 (4) | 7.82 [0.62, 18.86] | 5.48 [0.44, 13.15] |
| G2 | 1000x | .09 | 66.5 (35.6) | 2 (1) | 2.55 [0.00, 9.55] | 1.74 [0.00, 6.47] |
| G3 three games | 250x | 1.00 | 41.0 (16.4) | 55 (9) | 1.57 [0.37, 3.41] | 1.32 [0.31, 2.88] |
| G3 | 500x | .98 | 50.9 (20.0) | 46 (8) | 2.65 [0.46, 6.04] | 2.18 [0.38, 4.99] |
| G3 | 1000x | .91 | 60.9 (23.6) | 33 (6) | 4.07 [0.40, 10.22] | 3.28 [0.32, 8.24] |
| G4 four games | 250x | 1.00 | 35.1 (11.4) | 29 (8) | 0.85 [0.29, 1.55] | 0.76 [0.26, 1.38] |
| G4 | 500x | 1.00 | 41.0 (13.1) | 19 (7) | 1.10 [0.23, 2.26] | 0.97 [0.21, 2.01] |
| G4 | 1000x | 1.00 | 48.6 (15.3) | 19 (6) | 2.17 [0.46, 4.26] | 1.91 [0.41, 3.75] |
Paired $1 P&L vs G2 (same date and draw, both built):
- **G3 − G2 250x (primary): −$3.28 [−7.01, −0.65] → REFUTED.** Concentration markup −$2.10 [−4.69, −0.32]. Seeds: −2.93 to −4.59 in all 5 → SIGN-STABLE-NEG (pooled G3 1.70 [0.44, 3.40] vs G2 5.94 [2.05, 10.66]).
- G3 500x: −$4.24 [−9.20, −0.18] REFUTED, SIGN-STABLE-NEG. G4 250x: −$4.08 [−8.18, −0.79] REFUTED, SIGN-STABLE-NEG. G4 500x: −$5.91 [−14.58, +0.03], SIGN-STABLE-NEG.
- **1000x is different (secondary).** G3 builds a real 1000x on 91% of draws vs G2's 9%, and hits on 6 slates vs 1. Paired on the few draws where both built: +$2.62 [0.00, +9.79] INCONCLUSIVE. Seeds UNSTABLE (+6.41, −3.88, −2.43, +7.96, +7.55), pooled G3 1000x 5.13 [0.90, 10.99] vs G2 2.26 [0.00, 8.20]. G4 1000x pooled 1.96 [0.16, 4.58].
- **By period.** Oct–Nov: G3 250x R 0.55 and G4 0.52, vs G2 4.97. December: G3 250x 3.69, 500x 6.59 and 1000x 9.68 (3–4 slates), vs G2 5.87 / 11.37 / 5.00.
- **What this says:** the 2-game edge comes from concentration. When an NHL game stays quiet, its 25–35 NO legs cash together, and Kalshi prices them as if independent. Spreading the same payout over 3–4 games gives up that shared quiet-game bonus faster than it lowers blowup exposure. At 250x and 500x, two games is the right shape. At 1000x, two games can rarely build the ticket at all (9%). Three games builds it 91% of the time, with hits on more slates, so 3-game 1000x is the open lead.

## H2 — what kills 2-game tickets
| arm | band | misses | BLOWUP (a game with 5+ busts) | STAR-QUIET (≤2 busts, games ≤5 goals) | OTHER |
|---|---|---|---|---|---|
| G2 | 250x | 4,411 | 1,965 (44.5%) | 266 (6.0%) | 2,180 (49.4%) |
| G2 | 500x | 2,130 | 1,054 (49.5%) | 150 (7.0%) | 926 (43.5%) |
| G3 | 250x / 500x | 7,333 / 7,182 | 28.9% / 39.7% | 1.7% / 1.4% | 69.4% / 58.9% |
| G4 | 250x / 500x | 7,371 / 7,381 | 11.2% / 19.9% | 1.4% / 0.9% | 87.3% / 79.1% |
- **About half of 2-game misses are one game blowing up. Only 6–7% are a single star leg in a quiet game.** The rest (OTHER) are 3–4 busts spread over both games, or 1–2 busts in a 6+ goal game.
- In G3/G4, misses move from "one game blew up" to "busts spread across several games": more games means more games that each have to stay quiet.
- Top-2 players are *under*-represented among 2-game star-quiet busts: 29 of 379 busted legs (7.7%) vs 12.4% of legs on those tickets at 250x, and 3 of 200 (1.5%) vs 11.8% at 500x. Star-quiet killers are mostly depth and PP2 legs, not the game's top two scorers.

## H3 — leg level: top-2 players per game by PTS 2+ price — does NOT separate (gate not met, no drop test)
| group | n | NO win | mean ask | R [CI] |
|---|---|---|---|---|
| top-2 | 1,372 | .858 | .890 | 0.964 [0.937, 0.990] |
| rest | 9,156 | .889 | .904 | 0.983 [0.972, 0.994] |
| other TOP (first-line/PP1, not top-2) | 4,416 | .893 | .902 | 0.990 [0.976, 1.003] |
| non-TOP | 4,865 | .885 | .905 | 0.978 [0.963, 0.991] |
- top-2 / rest **0.981 [0.956, 1.004]** (doesn't clear 1). top-2 / other-TOP 0.974 [0.949, 0.999] (just clears). The prereg needed both, so **no separation**, and the drop-top-2 stack test wasn't run.
- **Overlap with round 026:** 91% of top-2 legs are TOP legs, but only 22% of TOP legs are top-2. Round 026 found TOP as a whole priced fairly against the refill legs (0.998). Here, the top-2 slice of TOP leans about 2–3% worse than the rest of TOP. That's a narrow lead inside a fair group. Dropping all TOP removed 54% of legs and couldn't build. Dropping top-2 would remove 13%.
- By family: top-2 AST 2+ / rest 0.963 [0.932, 0.995] (n 686). Top-2 PTS 3+ / rest 1.023 [0.992, 1.056] (n 636), pointing the other way. Top-2 PTS 2+ 0.799 [0.601, 1.004] (n 48, too few). Secondary cuts, exploratory.

## Failure autopsy: which legs missed, why, and what would have avoided them
- **2-game blowups that killed the most tickets (250x):** NYR @ DET Dec 11, 9 goals, 102 tickets; NJD @ NYR Dec 7, 11 goals, 101; TBL @ STL Dec 13, 9 goals, 95; SJS @ LAK Nov 4, 9 goals, 89 (also 92 at 500x); PHI @ WSH Oct 28, 7 goals, 65; SEA @ ANA Dec 4, 11 goals, 61. Rounds 025, 028 and 029 found no pregame signal for these. Spreading over more games didn't help either (H1).
- **2-game star-quiet killers (250x / 500x):**
  - Egor Chinakhov 1+ assist (.82, PP2), OTT @ PIT Nov 14, 5 goals: 7 / 3.
  - Emil Heineman 1+ assist (.88, low-usage), NYI @ PHI Nov 28, 3 goals: 7 / 4.
  - Owen Power 2+ (.90, PP defenseman), ANA @ BUF Dec 12, 5 goals: 7 / 8.
  - Roman Kantserov 2+ (.83, TOP), CHI @ SEA, 4 goals: 6.
  - Evan Bouchard 2+ and 3+ (.80/.91, PP defenseman), EDM @ SEA Nov 28: 6 each. Both rungs busted together, a correlated pair on the same player.
  - Valeri Nichushkin 2+ (.91, PP2), CBJ @ NSH, 3 goals: 6 / 4.
  - Ben Hutton 1+ assist (.93, non-PP defenseman), NYI @ PHI: 5 / 3.
  - Nils Hoglander 1+ assist (.81, PP2): 4 / 3. Lucas Raymond 2+ (.82, TOP), DET @ TBL, 2 goals: 4.
  - Only Stamkos (500x, 3) was a top-2 player. Star-quiet misses come from depth, PP2 and defensemen at least as much as stars. Their legs were priced .81–.93 and lost to one point in a quiet game. That's ordinary variance at those prices, and nothing on disk flags them.
- **3- and 4-game 1-bust killers:** Kyle Connor 2+ (.87, top-2), UTA @ WPG, 6 goals: 16 at G3 250x, 15 at 500x. Nick Paul 1+ assist (.82, PP2), TOR @ NYI: 11–13. Connor Brown 2+ (.87, TOP), CBJ @ NJD, 5 goals: 8–11. Plus Shea Theodore 2+, Dylan Cozens 2+, Sebastian Aho 2+ (top-2) and Kent Johnson 2+. With 3–4 games, a single bust lands on a different leg each time. No role or top-2 pattern stands out.
- **Where 3/4-game stacks cashed:** every game at 1–5 goals. Nov 23 ANA @ SEA (5) + CGY @ OTT (3) + LAK @ MTL (3) or CBJ @ NJD (5); Nov 10 MIN @ MTL (3) + FLA @ CBJ (5) + WSH @ OTT (5) (+ NSH @ LAK 3); Nov 27 DET @ CBJ (2) + TOR @ BOS (4) + VGK @ SJS (5); Nov 28 TBL @ FLA (3) + WPG @ NJD (3) + CGY @ NYR (1).
- **What would have avoided the misses:** for 250x/500x, staying at 2 games rather than spreading out. That doesn't avoid a miss, but it keeps the concentration that the cashes depend on. For the blowup half: nothing pregame found yet. For star-quiet: not a top-2 filter. A narrower lead is not stacking two rungs of the same player (Bouchard 2+ and 3+ both on one ticket). The current pool already keeps one rung per player per series, but PTS and AST on the same player still co-bust. That's untested.

## Verdict
- **Spreading NHL all-NO stacks over 3 or 4 games makes 250x and 500x worse, not better.** G3 vs G2 at 250x: −$3.28 per $1 [−7.01, −0.65], REFUTED, negative in every seed. G4 is worse still. The 2-game edge comes from same-game concentration.
- **At 1000x, 3 games is a lead, not a result.** It builds 91% of the time vs 9% for 2 games and hits on 6 slates vs 1. Pooled over seeds it's 5.13 [0.90, 10.99] times fair vs 2.26 for 2 games, but the paired difference is unstable across seeds and rests on few slates.
- **2-game misses: 45–50% one game blowing up, 6–7% a single leg in a quiet game, the rest spread busts.**
- **The top-2 scorers per game are not clearly worse NO legs** (0.981 [0.956, 1.004] vs the rest), so leaving them out wasn't tested. They were rarely the star-quiet killers.
- Confidence: moderate-high that spreading hurts at 250x/500x (REFUTED, all seeds). Low on 3-game 1000x. Moderate that the top-2 filter isn't a lever.

## Ticket building
No live change. Paper guidance: for NHL all-NO stacks at 250x/500x, keep 2 games. Don't spread to 3–4. At 1000x, 2 games rarely builds. 3-game 1000x is the next thing to check, not a rule.

## Held-out
Held-out scored: 0 slates. Dec 15 and the frozen round-028 rule not scored. Promotions: 0.

## Next test
Round 031: **3-game NHL all-NO at real 1000x vs 2-game at 500x,** at equal stake, on the same dates. Is the broader reach worth it? That means paired $1 P&L, slate-dropout (leave-one-slate-out), seeds, and the concentration markup. Also, at the leg level, a **same-player co-bust check**: when a player has both a PTS and an AST NO leg in the pool, do they bust together more than their prices imply? If so, cap each player to one leg per ticket and test it paired on 2-game 250x/500x. The real Kalshi price on these long stacks is still the deciding unknown, and it needs Blaine's go-ahead. Not requested.

VERDICT_SUMMARY: spreading NHL all-NO HY stacks over more games HURTS at 250x/500x — G3−G2 250x −$3.28 [−7.01, −0.65] REFUTED (conc −2.10 [−4.69, −0.32]), 500x −4.24 [−9.20, −0.18], G4−G2 250x −4.08 [−8.18, −0.79], all SIGN-STABLE-NEG (pooled G3 250x 1.70 vs G2 5.94); 1000x lead: G3 builds .91 vs .09, hits 6 slates vs 1, pooled 5.13 [0.90, 10.99] vs 2.26, paired +2.62 [0, +9.79] UNSTABLE; 2-game misses 44.5% BLOWUP / 6.0% STAR-QUIET / 49.4% OTHER (250x); top-2 PTS 2+ players top2/rest 0.981 [0.956, 1.004], /otherTOP 0.974 [0.949, 0.999] → no separation, no drop test; top-2 under-represented in star-quiet busts (7.7% vs 12.4%); exposed only; no ticket change; confidence: moderate-high (spread hurts), low (3-game 1000x lead)
