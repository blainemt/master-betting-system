# Round 029 — can pregame team form or a goalie-vs-offense mismatch flag 9+ goal NHL blowups? Screen on random and SEL 2-game NHL all-NO stacks; freeze of the round-028 SEL rule
Paper only. Prereg: PREREG.md, committed 80b616074 (Dec 16 1:03 AM PT; the file says "~1:05", the commit time is the real one) before any round-029 signal was compared with outcomes. The same commit holds FREEZE_R028_SEL.md. Code: sig029.py (signals), run_r029.py (main seed 29, seeds 2901–2905). Output: results.txt, results.json, run.log. tickets.csv and seed_tickets.csv stay on disk, not committed. Data: round_028/sig028.py pool and flags; data/game_lines.db (game_events, game_results strictly before the date) and data/lineups.db (g1), both read-only. No fetches, quotes, previews, orders, sells or messages; snapshots.db, master.db, odds_hist.db and pm.db not opened. Blaine's 250x/500x/1000x targets are ideas being tested, not rules. A miss is a selection problem.

## Counterargument first
- **Everything is exposed.** 351 games with finals, 72 of them 9+ goals (20.5%). Dec 15 is not scored.
- **Recent form is short and noisy.** game_results only starts Oct 21, so BX needs 5 prior finals per team and is missing for the first ~2 weeks (293 of 351 games scored). Several of the worst busting games (Oct 28–Nov 3: BUF @ ANA 13, WPG @ TBL 10, PIT @ MTL 9, DAL @ WSH 11) have no signal at all.
- **The goalie quality proxy reuses DFO g1 by day,** with the same "Last Game" capture caveat as rounds 027–028.

## H1 — does the signal predict 9+ goal games? No (preregistered call: FAILS)
| signal | period | games (9+) | AUC for 9+ [CI] | 9+ rate, top third vs rest | Spearman with goals |
|---|---|---|---|---|---|
| **BX** recent-5 GF/GA (primary) | all | 293 (56) | **0.485 [0.419, 0.551]** | .168 vs .203, diff [−.119, +.058] | −0.010 [−0.105, +0.087] |
| BX | Oct–Nov | 193 (34) | 0.478 [0.385, 0.569] | .171 vs .179 | −0.036 |
| BX | Dec 1–14 | 100 (22) | 0.506 [0.404, 0.617] | .161 vs .246 | +0.042 |
| **MM** weak goalie vs strong offense | all | 293 (56) | 0.504 [0.424, 0.570] | .196 vs .189 | +0.037 [−0.056, +0.133] |
| MM | Oct–Nov / Dec | 193 / 100 | 0.519 / 0.483 | .182 vs .173 / .226 vs .217 | −0.005 / +0.122 [−0.009, +0.245] |
| BXS season-to-date | all | 293 (56) | 0.494 [0.424, 0.555] | .184 vs .195 | −0.019 |
- **No version beats a coin flip.** The top third by recent scoring had *fewer* 9+ games than the rest (16.8% vs 20.3%). The mismatch score is flat.
- The screen dropped 17 of 56 blowups (30%), about what removing a random third of games would do (34%). The blowups it kept: NJD @ STL 15 goals (BX 6.50, just under the cut), ANA @ STL 14, WSH @ CGY 13, SJS @ NYR 13 (BX 5.70, low), STL @ DAL 12 (Dec 12), TBL @ BUF 11, CHI @ CAR 11, WPG @ UTA 11, NJD @ NYR 11, MIN @ CBJ 11 (BX 5.40, low).
- Together with round 025 (pregame total, pace and goalie quality, |ρ| ≤ 0.05), every game-level pregame scoring signal on disk has now failed to predict NHL blowups.

## H2 — screen on tickets (run regardless, as preregistered)
Screen = drop BX top-third games. 38 dates where every primary arm had at least 2 games. Median games per date: random 8, screened random 5, SEL 4, screened SEL 4.
| arm | 250x hits (slates) | 250x R_adj [CI] | 500x hits (slates) | 500x R_adj | 1000x hits |
|---|---|---|---|---|---|
| NR random | 104 (11) | 5.00 [1.44, 9.42] | 55 (4) | 11.56 [1.23, 25.89] | 2 (1) |
| NRX random, screened | 104 (10) | 5.12 [1.42, 9.59] | 43 (3) | 10.10 | 0 |
| SS both SEL | 132 (5) | 6.51 [0.22, 15.70] | 34 (2) | 7.18 | 7 (1) |
| SSX both SEL, screened | 235 (4, all Oct–Nov) | 11.73 [0.10, 34.52] | 11 (1) | 2.61 | 0 |
Paired against the same arm without the screen ($1 P&L, same date and draw):
- **NRX − NR 250x (co-primary): +$0.95 [−4.22, +6.16] → INCONCLUSIVE.** Concentration markup +$0.71 [−3.14, +4.58]. Across 5 seeds: −1.10, −0.91, −0.34, +0.55, +0.23 → UNSTABLE. 1000x SIGN-STABLE-NEG (the screen removed the only 1000x hits).
- **SSX − SS 250x (co-primary): −$2.29 [−8.71, +1.31] → INCONCLUSIVE, negative in all 5 seeds** (−2.53 to −3.92). Pooled R_adj is higher for SSX only because its hits pile onto 4 October–November slates. 500x SIGN-STABLE-NEG (−5.48 to −7.64 every seed). 1000x SIGN-STABLE-NEG.
- **December: screened SEL had 0 hits at every band** (SS 54 / 31 / 7). The screen cut the games that cashed on Dec 12.
- MM screen (secondary): NRM − NR 250x +$0.52 [−2.30, +3.45]; 500x −$4.09 [−15.01, +0.06]; SSM − SS 250x −$0.48 [−2.12, +0.66]. Nothing.
- Built share stayed within −0.08 of unscreened, so buildability isn't the issue. The screen just doesn't pick the right games.

## Failure autopsy: which legs missed, why, and what would have avoided them
- **Screened SEL (SSX) 250x misses (3,914):** median 5 busted legs; 1.8% missed by exactly one and 8.1% by 2 or fewer. Screened random (NRX): median 6, 4.3% one-leg.
- **Single-leg killers (unique date and pair):**
  - Lucas Raymond 2+ points (.82, top line), DET @ TBL, 2 goals, BX 6.10: 4.
  - Egor Chinakhov 1+ assist (.82, PP2), OTT @ PIT, 5 goals: 4.
  - Sam Reinhart 2+ (.84, top line), FLA @ STL, 5 goals: 4.
  - Valeri Nichushkin 2+ (.91, PP2), CBJ @ NSH, 3 goals: 4.
  - Evan Bouchard 2+ (.80, PP defenseman), EDM @ SEA, 5 goals: 3.
  - Sebastian Aho 2+ (.81), TOR @ CAR, 7 goals: 3. William Nylander 2+ (.89), LAK @ TOR, 7 goals: 2. Mattias Ekholm 2+ (.93), Emil Heineman 1+ assist and Kyle Connor 2+: 2 each.
  - Raymond, Nichushkin and Chinakhov busted in quiet games (2–5 goals): one player's multi-point night. No game-level screen can remove those. Aho and Nylander sat in 7-goal games with MM 8.57 and 8.10 (the highest mismatch scores), but MM as a whole doesn't separate, so that's anecdote.
- **Most-busting games in screened stacks:** BUF @ ANA 13, PIT @ MTL 9, WPG @ TBL 10 and DAL @ WSH 11 (all Oct 28–Nov 3, no signal: too early for 5 prior finals); SJS @ NYR 13 (BX 5.70, below average); STL @ DAL 12 (Dec 12, BX 6.20); NJD @ STL 15 (BX 6.50); WSH @ CGY 13 (BX 5.50). The blowups mostly had ordinary or low pregame form numbers.
- **Where screened stacks cashed:** Nov 14 EDM @ TOR (1) + BUF @ DAL (2); Nov 19 LAK @ TOR (7) + EDM @ TBL (4); Nov 27 DET @ CBJ (2) + TOR @ BOS (4); Nov 28 TBL @ FLA (3) + NSH @ DET (5) or CGY @ NYR (1). These are the same slates that already cashed for unscreened SEL. The screen added no new cashing slates and removed December's.
- **What would have avoided the misses:** nothing on disk so far. Team recent goals for and against, season scoring, pregame total, pace and goalie quality all fail to separate 9+ goal games. The two kinds of miss are (a) game blowups that no pregame team number flags, and (b) a single star's 2-point night in a quiet game. The untested leads are in-game or near-tip information: confirmed starters near tip rather than morning DFO, and live game state. Using live game state would mean a cash-out or hedge strategy, not pregame selection.

## Verdict
- **No pregame signal tested here predicts 9+ goal NHL blowups.** Recent 5-game goals for and against: AUC 0.485 [0.419, 0.551]. Weak goalie vs strong offense: 0.504 [0.424, 0.570]. Season scoring: 0.494. That holds in both Oct–Nov and December.
- **Screening loud-looking games out of two-game NHL stacks doesn't help.** Random stacks: +$0.95 [−4.22, +6.16] at 250x, unstable across seeds. On the round-028 selected stacks it hurt: −$2.29 [−8.71, +1.31] at 250x, negative in every seed, and negative in every seed at 500x and 1000x. It also removed the December and 1000x cashes.
- Random 2-game NHL all-NO HY stacks remain the reference build: 250x 5.00 [1.44, 9.42], 3.61 [1.04, 6.80] under the concentration markup. The real price is untested.
- Confidence: moderate that these pregame team-form and goalie-mismatch signals don't predict blowups (consistent null across 3 signals and both periods, AUCs near 0.5). Low on any ticket effect.

## Ticket building
No live change. Paper guidance: don't screen NHL stack games by recent team scoring or goalie mismatch.

## Freeze
FREEZE_R028_SEL.md (commit 80b616074) freezes the round-028 SEL rule, the SS/S1/NR builds, seeds (2816; 2817–2821), the pass bar (SS − NR 250x CI lower > 0, at least 10 held-out dates) and the frozen code commits (sig028.py 329f0fbe7, run_r028.py 09566321c). Score it only on slates dated Dec 16 or later, once a settled pool with placement asks exists outside snapshots.db. Dec 15 is excluded. Known gap: DFO captures stop at Dec 12 03:44 UTC, so the goalie half of SEL can't be evaluated on new slates until DFO captures resume.

## Held-out
Held-out scored: 0 slates. Promotions: 0. The frozen arms are unchanged.

## Next test
Round 030: since no pregame number separates blowups, test whether **game concentration** can be reduced without losing reach. Rounds 025–029 show misses are whole loud games, and 2-game stacks put about 28–37 legs on one game. Compare 3- and 4-game NHL all-NO stacks at the same real 250x/500x payout (fewer legs per game, so one blowup costs fewer legs but still busts the ticket), paired against 2-game random on the same dates. Also count, for each 2-game miss, whether the bust was a full-game blowup (5+ busts in one game) or a single star leg in a quiet game. Single-star misses could be cut with a player-level 2+ points screen (for example, leaving out the top 2 players by points ask per game), checked at the leg level first. Separately, the freeze needs DFO captures to resume. That's a recorder or infra question for the main Grok Bot, not something this round touched.

VERDICT_SUMMARY: no pregame signal predicts 9+ goal NHL blowups — BX (recent-5 GF/GA) AUC 0.485 [0.419, 0.551] (Oct–Nov 0.478, Dec 0.506), top-third 9+ rate .168 vs .203; MM (goalie GA proxy + opp GF10) 0.504 [0.424, 0.570]; BXS 0.494; H1 FAILS; screen kept 39 of 56 blowups (≈ random third); NRX−NR 250x +$0.95 [−4.22, +6.16] INC, seeds UNSTABLE, 1000x SIGN-STABLE-NEG; SSX−SS 250x −$2.29 [−8.71, +1.31] INC but negative all 5 seeds, 500x/1000x SIGN-STABLE-NEG, December SSX 0 hits; misses = signal-less blowups (BUF@ANA 13, SJS@NYR 13, NJD@STL 15) or single star legs in quiet games (Raymond 2+ in 2-goal DET@TBL); round-028 SEL/SS/S1 frozen for post-Dec-15 slates (DFO captures must resume); exposed only; no ticket change; confidence: moderate (blowup signal null), low (ticket effect)
