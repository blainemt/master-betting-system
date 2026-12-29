# Sibling ideas: margin thresholds, key numbers, and "markets may price it smoothly"

Same family as the region-beta note: counterintuitive coach or player behavior that changes at a *threshold* (score margin, clock, down-and-distance), while a Kalshi alt spread, alt total, or live mid might treat that input as a smooth ladder. Each item has a testable prediction and the data it needs. None of these has been scored against Kalshi asks in this folder. Not bets.

The three marked **[SL prereg]** are the ones in `PREREG_SL.md`.

Dedupe, up front:

- Lawson, Rubenstein, Ehrlich, Paul, Sanders & Weinbach (SSRN 7442632, in FINDINGS): 4th-down *coach aggression* and closing totals going over. Different mechanism (who the coach is, not the current margin). Do not resubmit that paper as a new idea.
- Scout YL35 FG-attempt/make bump (FINDINGS #, kicker points): kick *distance*, not score margin.
- Exp 51 (IDEA-82/83): NBA alt ladder looked roughly Gaussian, no hit-minus-ask edge by distance. Different sport; NFL has discrete key-number mass that NBA scoring does not.
- IDEA-69: thin vs liquid *CBB* rungs.
- Schwartz, Van Ness & Van Ness (2011, SSRN 1941008): college football *spreads cluster* at 3 and 7 and those lines are more accurate. Related, but CFB and about the main spread, not Kalshi alt-rung calibration.
- P7 / B-MAT-04 two-point dependence: NBA threes, not NFL PATs.

## Key-number and margin-threshold ideas

1. **[SL prereg] Key-number mass vs a smooth Kalshi alt-spread / alt-total ladder (3, 6, 7, 8).** 2021–2025 REG final margins: 3 in 14.64% of games (199/1,359), 6 in 6.84% (93), 7 in 7.73% (105), 8 in 4.34% (59), 4 in 5.08% (69). Prediction: the implied probability gap between adjacent `KXNFLSPREAD` rungs ("wins by over X.5" vs "over (X+1).5") should equal the chance the team wins by exactly (X+1), after fees. If the book is a smooth interpolation, those gaps will be too small at 3 and 7 and maybe 6, and too large at 4 and 5. One mid-market CHI–DET snapshot (2026-11-19, not a close) already showed 8–9 cent gaps at 2.5→3.5 and 5–6 cents at 6.5→7.5, so Kalshi is not completely naive — the test is *calibration of the bump*, including 6 vs 8, and the same question on `KXNFLTOTAL`. Data: stamped pre-tip Kalshi asks on the alt ladder; nflverse finals. Historical alt-ask coverage may be thin; this is mostly a forward test.

2. **[SL prereg] Late lead buckets 1–3 vs 4–6 vs 7–8: trailing 4th-down go, FG vs TD, win rate.** Numbers are in `NOTE.md`. Prediction: live Kalshi ML / spread / total (and pregame alts for games likely to sit in a 1–3 state) should move *discontinuously* when the margin is 3 vs 4, not 3 vs 2 or 5 vs 6. Down 1–3 late, scores are FG-heavy (only 34.2% of TD-or-FG outcomes are TDs); down 4–8 they are TD-heavy (87%). Data: nflverse PBP (already measured historically); live or last-pregame Kalshi asks; optional next-score markets if Kalshi lists them.

3. **[SL prereg] Region-beta scoring mix is not monotonic in the deficit.** Go rate jumps once at "FG no longer ties," then flattens. FG rate *rises again* in the 9–16 bucket (17.4% vs 8.1% at 4–8). Pass rate peaks at 9–16 (86.5%), not at 17–24. Prediction: a live total or team-total priced as a smooth function of current deficit will mis-state the FG/TD mix and the variance (mild deficit = more FGs, fewer possessions wasted on 4th-down goes; two-score deficit = more passing and a mixed FG-then-TD script). Data: same PBP; live `KXNFLTOTAL` / team totals / any "next score type" market.

4. **PAT / 2-point chart cliffs, and the unused "stay up 3" tactic.** Late 2021–2025 REG: pre-try +1 or +5 or −2 or −5 → 100% two-point tries (small but complete cells: 39, 26, 33, 27). Pre-try +3 → 0/57 two-point tries (everyone kicks to go up 4). Pre-try +2 or +6 → almost always kick. Prediction: after a Q4 TD that lands on one of these cliffs, the *next* state (up 3 vs 4, or 6 vs 7) is almost deterministic given the try type, so the live spread should jump to the post-try key number, not halfway. Also a direct test of the reel: "decline the XP to stay at 3" is not what teams do; if someone wants to bet that they will start, that is a different, low-base-rate test. Data: PBP PAT/2-pt flags; live spread/ML in the 30–60 seconds after a TD, if we have a clock-aligned book.

5. **Leading team skipping a late FG when up 1–3.** In FG range, leaders went for it on 24.7% of late 4th downs when up 1–3 (n=77) vs 9.9% when up 7–8 (n=71). The 2026 Lions 4th-and-4 at the Bears' 33, up 3, is one play in this cell (they failed; Chicago won). Prediction: when a leader *goes* instead of kicking to 6 or 7, live totals and the opponent's win mid should move more than a "failed 4th down, still up 3" model that ignores the missed chance to lock a two-score lead. Data: PBP; live asks around those 4th downs. n will be small; report power honestly.

6. **Exact-3 finishes after a team is up 3 with ≤ 2:00 and the opponent has (or will have) the ball.** Prediction: a large share of those games end 3 or go to OT, because the trailing team is playing for a FG (40.8% go rate even in the last two minutes when down 1–3, vs 100% when down 4–6). Pregame alt-spread mass at 3 should be higher in games whose projected late script is "one-score game" than a spread-only model implies. Data: PBP game states; pregame `KXNFLSPREAD` 2.5/3.5 rungs, maybe grouped by a simple close-spread or wp band.

7. **Totals variance by late margin bucket (state-dependent, not coach-level).** Down 4–8, teams go for it and throw; that adds possessions and missed-4th turnovers. Down 1–3, they kick. Prediction: remaining scoring variance and the over frequency on *live* totals differ across those states by more than a smooth clock-and-margin total expects. Related to Lawson et al. but the treatment is the *current deficit*, not the coach's season go rate. Data: PBP remaining points; live totals. Keep the Lawson test in its own box.

8. **Live price reaction when a score *crosses* a key number (3→4, 6→7, 7→8) in Q4.** Prediction: the change in Kalshi ML / spread / total around a PAT that moves the lead from 3 to 4 should be larger than the change around a meaningless XP (say, 10 to 11), and larger than a linear-in-margin interpolation between those two states. Data: clock-aligned live quotes, which we may not have historically. If we don't, prereg a forward capture and do not back-fill from memory.

9. **Kickoff policy by margin (onside, squib, deep) after a late score.** Prediction: onside rate should jump when the kicking team is down 8+ or 9–16 with little clock, not when down 3. If a live total or "next score team" mid doesn't move after an onside setup, that's a miss. Data: nflverse kickoff type / onside flags; live markets. Confirm the flags before claiming a number.

10. **Prevent defense when up 8+ (or 14+) in the last 5:00.** Soft coverage, more yards, sometimes a late garbage TD or two that a live under still needs to worry about. Prediction: opponent passing yards and late TDs are higher than a "blowout, game over" live under implies; player props for the trailing QB/WR can clear in garbage time. Data: PBP EPA/yards allowed when leading by 8+ late; live totals and any remaining player props. Garbage-time props are a known armchair idea; only interesting if we can show the *live* ask is still priced like a normal game.

## Same shape, other sports or clocks

11. **NCAAB: foul when up 3 (or up 2) in the last 30 seconds, vs a smooth live spread/total.** Ezekowitz (Harvard SAC, 2010) and later Zapata–Hall-style shot-clock × game-clock cells already study the coaching rule. Prediction: college live Kalshi midpoints may not jump when a team starts intentional fouling (bonus FTs, clock stop, two- vs three-point deficit). Data: ESPN or Synergy-style PBP we already collect for CBB; live `KXNCAAMBSPREAD` / totals. Web Research Scout was pulling some of this literature on 2026-12-01; coordinate so we don't write the same prereg twice.

12. **NHL: goalie-pull timing by deficit and clock, vs a smooth live moneyline.** Pull-when-down-1 with 1:30 left is a different state from down 2 with 1:30 left (empty-net variance, next-goal rates). Prediction: live NHL ML/totals that interpolate "time remaining × deficit" too smoothly will misprice the minute the goalie actually leaves. Data: NHL official PBP (we have a 2026 slice in `data_dig/clean`); live Kalshi NHL if listed. Same Scout overlap warning.

13. **NBA: foul-up-3 / Hack-a-whoever, and late intentional-foul scripts.** Prediction: live spread and total should react to the *start* of a foul script, not only to each made FT. Data: NBA PBP (data_dig has ESPN and stats PBP through 2026-11-30); live Kalshi NBA game markets.

14. **"Play for OT" vs go-for-the-win when down 3 (NFL) or 2–3 (NBA/NCAAB) with one possession left.** Prediction: the FG-to-tie rate (NFL) or two-for-tie vs three-for-win (NBA) is a cliff, so OT-or-not markets and alt totals (which include or exclude OT depending on the contract — *read the terms*) can be off if they use a smooth last-possession scoring model. Data: PBP plus contract language for each sport's total.

## Nearby ideas from the same reel / account (not preregistered here)

15. **nfl__aj's other cited reels — "Injuries aren't random," "NFL offenses are using star receivers completely wrong."** These are sibling *sources*, not margin-threshold ideas. Scout was asked to hunt them. Do not log them as tested here. If they come back with a claim, they need their own note and a Kalshi-ask test.

16. **Coach conservatism when *barely ahead* (run rate, punt rate, prevent) vs when barely behind.** Some of this is already in the leading-team 4th-down table in `NOTE.md`. A pregame version would use a coach's historical "protect a 1-score lead" rate as a feature for alt totals (lower variance) and for unders in likely one-score games. Overlaps Lawson et al.; only pursue as a *lead-protection* feature if it still predicts after the coach's overall 4th-down rate is in the model.
