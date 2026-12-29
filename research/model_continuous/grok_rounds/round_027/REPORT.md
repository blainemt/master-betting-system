# Round 027 — player-level pregame "off game" signals (line move, back-to-back, opposing goalie, recent form) at the leg level; trim gated on separation; drop-F_PP2 exploratory
Paper only. Prereg: PREREG.md, committed 8713920c6 (Dec 16 12:55 AM PT; the file says "~1:05", the commit time is the real one) before any outcome was split by a round-027 signal. Only a no-outcome coverage check ran first. Code: sig027.py (signals), run_r027.py (main seed 27, seeds 2701–2705). Output: results.txt, results.json, run.log, explore_game_goals.txt (post-hoc, exploratory). tickets.csv and seed_tickets.csv stay on disk, not committed. Data: round_017/rows_exposed.csv (HY NHL pool via round_026 setup; Kalshi PTS 1+ settlements for form); data/lineups.db and data/game_lines.db opened read-only (mode=ro). No fetches, no quotes, no orders, no sells, no messages, no paid data; snapshots.db not opened. Blaine's 50x–1000x targets and his "who has an off game" idea are being tested, not treated as rules. A miss is a selection problem.

## Counterargument first
- **Everything is EXPOSED.** 10,528 eligible HY NHL legs, 50 dates (Oct 21 – Dec 14). Dec 15 is not scored (no placement asks outside snapshots.db).
- **About half the DFO captures are "Last Game" lineups, not projected lineups.** So "line move" and "opposing goalie" partly describe the previous game, not tonight's. A projected-source-only rerun is reported below; it didn't change anything.
- **Form uses Kalshi-listed games only** (PTS 1+ settlements), and needs at least 8 prior listed games, so it's missing for 16% of legs and is noisier than real box scores.
- **The signal groups are small.** Demoted 487 legs, promoted 600, back-to-back 1,388.

## Stage 1 — leg level: NO signal clearly separates (gate not met, Stage 2 not run)
R = NO wins / Σ NO ask. Ratio of R, with date-clustered 95% CI and Bonferroni 99.17% CI (6 contrasts):
| contrast | n | ratio | 95% CI | Bonferroni CI | off-game direction? |
|---|---|---|---|---|---|
| Demoted / unchanged line | 487 / 8,692 | 0.984 | [0.941, 1.024] | [0.923, 1.035] | opposite |
| Promoted / unchanged | 600 / 8,692 | 1.014 | [0.979, 1.047] | [0.968, 1.055] | opposite |
| Team on back-to-back / rested | 1,388 / 8,907 | 1.020 | [0.988, 1.042] | [0.977, 1.050] | as expected |
| Opposing backup goalie / usual starter | 2,635 / 6,419 | 1.018 | [0.997, 1.038] | [0.989, 1.046] | **opposite** |
| Cold (last 5 ≤ season −20 pts) / neutral | 1,168 / 6,493 | 1.020 | [0.992, 1.049] | [0.983, 1.057] | as expected |
| Hot / neutral | 1,199 / 6,493 | 0.992 | [0.966, 1.019] | [0.956, 1.027] | as expected |
- **Line moves don't help.** Demoted players' NO legs did slightly *worse* than unchanged (0.984), and promoted players' slightly better (1.014). Projected-source captures only: demoted 0.995 [0.929, 1.050], promoted 1.002 [0.961, 1.040]. The market already reacts to line changes, or the DFO captures lag them.
- **Back-to-back and cold form lean the right way, by about 2%, but neither clears 1.** By family, back-to-back AST 1+ is 1.082 [1.01, 1.19] (n 115) and cold AST 2+ is 1.032 [1.00, 1.06]. Those are secondary cuts among many, so they're leads, not findings.
- **Opposing backup goalie points the wrong way for the idea.** Legs against a backup did *better* for NO (1.018; PTS 2+ 1.036 [1.01, 1.06]). Projected-source goalie only: 0.999 [0.970, 1.023]. 0 points in last 5 listed games: 0.981 [0.931, 1.032] (n 368), no help. Opponent on back-to-back: 1.019 [0.974, 1.047].
- Every group sits within about ±2% of the others. None is clearly mispriced. Kalshi's player NO prices already absorb these public signals, at least at this sample size.

## Exploratory: drop second-power-play-unit forwards (XP2), round 026's weakest role
| build | band | built | tickets | hits (slates) | R_adj [CI] | R_adj conc. markup |
|---|---|---|---|---|---|---|
| NR random 2-game | 250x | .62 | 6,036 | 152 (12) | 5.22 [1.38, 9.95] | 3.79 [1.00, 7.24] |
| NR | 500x | .28 | 2,766 | 52 (5) | 7.80 [0.62, 18.42] | 5.47 [0.43, 12.90] |
| NR | 1000x | .11 | 1,070 | 3 (1) | 2.31 [0.00, 9.64] | 1.56 [0.00, 6.62] |
| XP2 drop F_PP2 | 250x | .17 | 1,677 | 26 (4) | 3.21 [0.25, 8.72] | 2.33 [0.18, 6.31] |
| XP2 | 500x / 1000x | .05 / .02 | 453 / 173 | 0 / 0 | 0.00 | 0.00 |
- Paired against NR on the same pairs: 250x −$0.78 [−5.11, +2.85] INCONCLUSIVE; built share −0.44 at 250x, −0.24 at 500x, −0.09 at 1000x. Seeds 2701–2705: 250x diffs −0.21, −0.65, −1.13, +0.60, −0.04, pooled XP2 3.45 [0.46, 9.43] vs NR 4.53 [1.43, 8.27] → **SIGN-STABLE-NEG**. 500x and 1000x XP2: 0 hits in every seed.
- **Dropping PP2 forwards hurts.** Like round 026's drop-TOP build, it removes too many legs. A two-game pool can then rarely reach 250x+, and when it does, it hasn't cashed.

## Failure autopsy: which legs missed, why, and what would have avoided them
- **NR 250x misses (5,884):** median 5 busted legs; only 4.0% missed by exactly 1 and 11.3% by 2 or fewer. Each signal group's share of busts tracks its share of legs. Demoted 5.6% of busts vs 4.6% of legs. Promoted 4.7% vs 5.8%. Back-to-back 14.8% vs 15.6%. Hot 12.9% vs 11.4%. Cold 11.6% vs 11.1%. Opposing usual starter 67.1% vs 63.1%; backup 19.5% vs 23.6%. At 500x, usual-starter legs are 70.5% of busts vs 61.1% of legs.
- **Single-leg killers (1-bust misses, unique date and pair), with their flags:**
  - Valeri Nichushkin 2+ points (.91, PP2 forward, unchanged line, rested, opposing usual starter, **cold**): 8 at 250x, 4 at 500x. Cold form flagged him as a *good* NO, and he busted anyway.
  - Owen Power 2+ (.90, PP defenseman, unchanged, rested, opposing backup, neutral): 6 + 6.
  - Steven Stamkos 2+ (.90, top line, unchanged, rested, opposing backup, **hot**): 6 + 7. Hot form would have flagged him. But hot legs overall were only 0.992 of neutral, so trimming them all would also drop cashing legs.
  - Connor Brown 2+ (.87, top line, neutral): 4 + 4. Kyle Connor 2+ (.87, top line, opposing backup): 4. Ty Dellandrea 1+ assist (.87, low-usage): 4 + 2. Egor Chinakhov 1+ assist (.82, PP2): 3 + 3. Nils Hoglander 1+ assist (.81, PP2): 3 + 2.
  - Every single-leg killer was on an **unchanged line**, and all but one were **rested**. None of the four player signals would have reliably cut them.
- **Why they missed:** as in rounds 025 and 026, misses are whole loud games (median 5 busts), not one bad player. The legs bust together when their game scores.
- **What signal would have avoided them:** not line moves, rest, recent form or the goalie flag at the player level. The one lead is at the game level. **Post-hoc, not preregistered** (explore_game_goals.txt): games where either side's DFO goalie wasn't that team's usual starter averaged 5.95 actual goals (146 games) vs 6.75, a difference of −0.80 [−1.30, −0.27]. Games with a team on a back-to-back averaged 6.00 vs 6.52 (74 games), [−0.99, +0.00]. That fits the leg-level lean (back-to-back and backup legs slightly better for NO). It conflicts with round 025's null on the projected goalie, which defined the goalie signal differently. It has to be preregistered and tested before anyone uses it.

## Verdict
- **No player-level pregame off-game signal separates at the leg level.** Line moves, team back-to-back, opposing goalie and recent form all land within about ±2%, with every Bonferroni CI covering 1. Line moves and the opposing-goalie flag point the opposite way from the idea. Per the prereg, Stage 2 (trimming stacks by a signal) was not run.
- **Dropping second-power-play-unit forwards hurts big NHL stacks** (exploratory). It builds 250x on 17% of pairs vs 62%, and it never cashed 500x or 1000x across 6 seeds (SIGN-STABLE-NEG at 250x).
- **Random 2-game NHL all-NO HY stacks remain the strongest big-multiple build on paper:** 250x R_adj 5.22 [1.38, 9.95] main seed, 4.53 [1.43, 8.27] pooled seeds; under the concentration markup 3.79 [1.00, 7.24]. Hits come from 12 slates, and the real price on these stacks is untested.
- Confidence: moderate that these four player-level signals are not usable selection levers on Kalshi NHL NO legs. Low on the game-level goalie and back-to-back lead (post-hoc).

## Ticket building
No live change. Paper guidance: don't trim NHL all-NO stacks by line moves, rest, recent form or opposing goalie at the player level, and don't drop PP2 forwards. Player-level selection hasn't beaten random. Game choice is where the cashes come from.

## Held-out
Held-out scored: 0 slates (no Dec 15+ pool with placement asks on disk). Promotions: 0. The frozen arms are unchanged.

## Next test
Round 028: **game-level selection by backup goalie and back-to-back** for 2-game NHL all-NO stacks, preregistered fresh. Pick game pairs where at least one team starts a non-usual goalie and/or is on a back-to-back. Check actual goals first, with projected-source captures only and with "Last Game" captures only, because the round 025 goalie null used a different definition. Then score paired against random 2-game NHL stacks at real 250x/500x/1000x, with seeds and concentration-markup sensitivity. Guard against early-season confounding by splitting Oct–Nov vs Dec. A real quote on a long 2-game NHL stack is still the deciding unknown, and it needs Blaine's go-ahead. Not requested.

VERDICT_SUMMARY: player-level pregame off-game signals do NOT separate at the leg level — demoted/unch 0.984 [0.941, 1.024], promoted/unch 1.014 [0.979, 1.047], team B2B/rest 1.020 [0.988, 1.042], opp backup/usual goalie 1.018 [0.997, 1.038] (opposite of idea), cold/neutral 1.020 [0.992, 1.049], hot/neutral 0.992 [0.966, 1.019]; all Bonferroni CIs cover 1, so Stage 2 trim not run (prereg gate); XP2 drop F_PP2 (exploratory) 250x paired −$0.78 [−5.11, +2.85], built .17 vs .62, 0 hits at 500x/1000x, seeds SIGN-STABLE-NEG; NR 250x 5.22 [1.38, 9.95], seeds 4.53 [1.43, 8.27], conc 3.79 [1.00, 7.24]; misses are whole loud games (median 5 busts), single-leg killers all on unchanged lines; post-hoc lead: backup-goalie games 5.95 vs 6.75 goals (−0.80 [−1.30, −0.27]) → round 028 prereg; exposed only; no ticket change; confidence: moderate (player signals null), low (game-level goalie/B2B lead)
