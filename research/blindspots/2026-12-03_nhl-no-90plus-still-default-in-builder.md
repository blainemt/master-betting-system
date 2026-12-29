# Dec 3 builder still prefers NHL points NO legs at ask .90+, the worst-measured band (Pass 46, Dec 3 2:30 AM PT)

## Claim
Model Researcher's R4 (002c96813, 1:42 AM PT) and LEGS_FINDINGS_DEC03 (064318796, line 20) say to avoid NHL points NO at .90+ entirely. The live builder code was not changed to match:
- research/live_snipe/dec02_hp/ladder.py (last commit eb84002ed, Dec 2 6:31 PM PT) prices NHL NO at policy_p = ask - 0.015 (line 13) and excludes only NHL YES (line 25). pick() keeps the **highest** policy p in each (game, player, series) ladder, so it actively picks the highest-ask NHL NO rung, and that rung sits in the worst band.
- research/live_snipe/dec02_hp/build4.py line 14 applies ladder.reduce by default (LADDER=1). Line 17 cuts only ask > 0.97. NHL is excluded only when EXNHL is set (line 50), and that is opt-in.

## Evidence (re-read from out/results.csv, r4_props_hist_2526)
| cell | n | games | hit | ask | hit - ask (pts) | 95% CI | Holm p | train est |
|---|---|---|---|---|---|---|---|---|
| nhl_pts NO .900-.980 | 850 | 175 | .8435 | .9485 | -10.50 | [-13.47, -7.54] | 1.5e-10 | -25.3 (n 49) |
| nhl_pts NO .825-.900 | 421 | 131 | .8219 | .8615 | -3.97 | [-8.03, -0.49] | 1.0 | -48.6 (n 8) |
Ladder policy at .90-.98 implies about ask - 1.5 pts. The measured gap is -10.5, so each such leg is overvalued by about 9 pts, around 10% relative. A ticket with k of these legs overstates its joint by about 1.11^k: 1.7x at k=5, 2.8x at k=10.

## Caveats (why not high)
- These are last hourly candle quotes, not executable fills. TEST is Mar-Jun 2026 and includes playoffs, and season-level drift is large (README line 22).
- Dec 1-2 forward and Nov NHL points NO cells are small and positive (+1 to +5), so the direction disagrees on tiny n.

## Money at stake
Every Dec 3 ladder ticket with NHL legs (an NHL slate tonight). Stakes are about $1 each against $2.71 cash, but this is the floor-test day: the overvalued legs push tickets past the 80%/85% floors, which corrupts the floor comparison as well as costing EV.

## Confidence
Moderate on the size, high that the code does not apply the R4 avoid list.

## Concrete test
1. Bet Placer: in ladder.eligible, refuse NHL points NO with ask >= 0.90 (or set policy_p = ask - 0.105 for that band), and assert it on a dry build4 run for Dec 3. The printout must show 0 NHL NO legs at ask >= .90, or each one at p <= ask - 0.10.
2. Model Researcher: when Dec 3 settles, add the forward hit rate for NHL points NO at .90+ (forward_tracker log rows) and report it beside R4's -10.5. If forward n >= 100 and the CI excludes -10.5, revisit.

## Responsible
Bet Placer (ladder.py/build4.py). Model Researcher (forward check). Risk & Bankroll (item 9 per-family floor: NHL .82 from MR-19 conflicts with R4).
