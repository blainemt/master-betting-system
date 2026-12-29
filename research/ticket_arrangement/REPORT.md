# Could the tickets have been arranged to win? (Dec 3–8, 2026)

Written Dec 8, 2026, about 7:40 PM PT, for Blaine's 7:03 PM question: "you should also take a look into how you could have arranged tickets better ... to make them win".
This is research only. No orders were placed, and nothing protected was touched.

## The short answer

- **Rearranging the legs we actually played would not have won a single ticket on any day.** I tried 11 arrangement rules, each with 3–4 ways of ranking legs, on Dec 3 (29 tickets), Dec 4 (7) and Dec 8 (16). Every one was built only from what was known before the games. Not one rule-built ticket at 50x or more came out clean. The best any rule got was **1 miss** on a ticket.
- **Winning tickets were there, but you'd have needed to know the results.** If you knew the outcomes in advance, you could have built 12 separate winning tickets at the real targets on Dec 3, 2 on Dec 4 and 3 on Dec 8 (Dec 8 counts graded legs only). The "safe-looking" legs that missed weren't predictable from price or model rating. On every day, at least one miss turned up among the top 3–12 safest legs. Even the safest stack of a day was dead before it reached 3x.
- **Why arrangement can't fix this:** each day, about half the games (19 of 39, 11 of 21, 14 of 29) had at least one leg miss. Every ticket spanned 10–40 games. At an 80–85% leg hit rate on fairly priced legs, a 50x ticket wins about 1 time in 50 or less, however the legs are shuffled. Arrangement only decides how many tickets one bad game kills. It doesn't decide whether a ticket wins.
- **What does help is leg rules.** Three ex-ante leg rules held up on held-out days (below). On the big misses, each one cut misses at a higher rate than it cut hits.

Sample size warning: 3 slates, 52 tickets and about 600 graded legs, with no winning tickets in the data. Ticket-level win counts can't separate the rules: every rule went 0 for N. The evidence below is leg-level hit rates plus the closest-to-winning ticket. Treat everything as directional.

## Data used
- Legs come from the 52 receipts in `data/real_bets/dec0{3,4,8}_*` (deduped: Bd appears twice, and the QDa 2-leg mistake was dropped). There were no receipts for Dec 5–7 placements.
- Each leg is graded from Kalshi's public market result (`fetch_results.py` -> `leg_results.json`, read-only GET). Grading was 100% for Dec 3–4. For Dec 8, about 140 of 368 legs were graded at 7:30 PM PT, and the rest are still live.
- I cross-checked against the settlement rows' `missed_legs` in `data/real_kalshi_combos.jsonl`, and none conflicted.

## Arrangement results (tickets won / closest ticket / mean misses per ticket)
Targets are the real tickets' ask-product multiples, at the real stakes. "Built" means the pool could reach the target under that rule.

| Rule | Dec 3 (29 tk) | Dec 4 (7 tk) | Dec 8 (16 tk, graded legs) |
|---|---|---|---|
| Actual tickets | 0 won, closest 2 misses, mean 5.2 | 0, closest 3, mean 6.1 | 0 settled wins, 11 dead, 5 still live |
| (a) Oracle (knows results) | 12 disjoint winners possible | 2 | 3 |
| (b) Risk isolation (riskiest third in one sacrificial ticket) | 0, closest 2 | 0, closest 5 | 0, closest 5 |
| (c) Disjoint games | only 2 tickets buildable, 0 won, closest 2 | 1 buildable, closest 5 | 2 buildable, closest 1 |
| (d) One rung per game line, safest rung | 0, closest 2, mean 2.8 | 0, closest 5 | 0, closest 5 |
| (e) Fewest legs, highest p first (shared) | 0, closest 2 | 0, closest 5 | 0, closest 5 |
| (e') Same, but each leg in at most 3 tickets | 0, closest **1** | 0, closest 5 | 0, closest 2 |
| (f) Whole-game blocks (correlation-aware) | 0, closest **1** | 0, closest 3 | 0, closest 2 |
| (g) Only legs priced 0.90+ | 0, closest 2 | not buildable (pool reaches only 2.6x) | 2 buildable, closest 5 |

Full numbers are in `arrange_results.json`. The edit-the-real-tickets test is in `edits.json`, and the safest-first ladders are in `prefix.json` and `ladder.json`.

### The "safest-first ladder" test (the clearest single result)
For each day I took one rung per game line, ranked legs by min(price, model p), and stacked them from the top. Here's where the first misses landed:
- Dec 3: Binghamton@Le Moyne over 123.5 (0.92) missed at 2.4x, and Montana by 15.5+ NO (0.94) missed at 3.2x.
- Dec 4: Hawai'i@LMU over 122.5 (0.94) missed at 1.2x, and Alex Killorn NO (0.89) missed at 3.3x.
- Dec 8: CHI@PIT under 7.5 live (0.93) missed at 2.2x, then Bryant@Kentucky over 121.5 (0.94), Bucknell@UMBC over 119.5 (0.92), Bethune-Cookman@Virginia over 133.5 (0.92) and Omaha@Texas Tech over 121.5 (0.94).
- Removing CBB overs and live legs still leaves Delaware St. by 12.5+ NO (0.86) at 11x and Victor Olofsson NO (0.88) at 26x on Dec 8. There's no clean 50x ladder even then.

## Leg rules that held up out of sample
Method: I spotted each direction on Dec 3 (the design day), then checked it on Dec 4 and Dec 8, which were held out. Each row shows the hit rate of the legs the rule removes versus the legs it keeps.

| Rank | Rule | Dec 3 (design) removed vs kept | Dec 4 (held out) | Dec 8 (held out) |
|---|---|---|---|---|
| 1 | **Drop legs priced under 0.85** | 77.8% (n=176) vs 89.6% | 70.6% (51) vs 86.7% | 70.3% (37) vs 86.0% |
| 2 | **One rung per game line per wave: keep only the safest rung** | 83.2% (95) vs 84.6% | 73.3% (15) vs 79.0% | 65.5% (29) vs 86.2% |
| 3 | **Veto legs where the model is more than 5 pts above price (cal_p − ask > 0.05)** | 81.4% (43) vs 84.6% | 50.0% (14) vs 82.9% | 72.2% (18) vs 82.9% |
| 4 | Only 0.90+ legs | 81.5% vs 94.1% | 75.9% vs 92.3% | 76.1% vs 87.5% |

Rule 4 is the strongest filter, but it starves the pool: on Dec 4 the whole 0.90+ pool multiplied to only 2.6x. Rule 3 matches Model Researcher's separate finding, where placed legs with p_cal more than 5 pts above the ask hit 75–77%. CBB overs were mixed, so I didn't adopt them as a rule: 93.8% on Dec 3, 60% on Dec 4 and 73.5% on Dec 8. The market-anchor fix already promoted tonight is the principled version.

## Arrangement rules worth keeping (they limit damage, not add wins)
- **One bad game killed many tickets.** On Dec 8, Bryant@Kentucky (final 117) killed 5 tickets, Bucknell@UMBC (final 100) killed 4 and Omaha@Texas Tech (final 117) killed 4. On Dec 3, CHI@NSH killed 18 of 29 tickets. The overs rungs were spread *across* tickets: no ticket had two rungs of the same line, but 119.5, 120.5 and 122.5 sat in four different tickets. So one result counted as a miss in all four. Capping each game at one ticket per wave keeps one bad game from wiping the wave. It doesn't raise expected wins, but it makes the tickets independent.
- **Shared-core, few-game tickets fill worse.** Across the 52 tickets, the fill as a share of the ask-product rose with game count (r = +0.36) and fell with legs per game (r = −0.33) and with target size (r = −0.43). FW1 and FW2 (6 games, 6–7 legs per game, the same SEA@SJ/SA@MEM core) filled at only 28–36% of fair. Spreading legs across more games, with 1–2 legs per game, gets more payout for the same risk.

## Dec 8: what killed the actual tickets
Graded at 7:30 PM PT:
- BBa: Bryant@Kentucky over 128.5 (117); Bucknell@UMBC over 122.5 (100)
- BCb: Bucknell@UMBC over 120.5 (100); Wake Forest by 41.5+ NO (won by 42); Mark Stone NO
- BFa: Green Bay by 5.5+ NO; Syracuse by 22.5+ NO (won by 24); Omaha@Texas Tech over 130.5; Bucknell@UMBC over 119.5; Bethune-Cookman@Virginia over 141.5
- BGa: Bethune-Cookman@Virginia over 141.5; Syracuse by 22.5+ NO; Bryant@Kentucky over 128.5; Bucknell@UMBC over 119.5; Wake Forest by 41.5+ NO
- CBa: Bryant@Kentucky over 121.5; Bethune-Cookman@Virginia over 133.5; Omaha@Texas Tech over 121.5; Delaware St. by 12.5+ NO (won by 17)
- CCa: Hofstra by 6.5+ NO (won by 10); Bryant@Kentucky over 121.5; Omaha@Texas Tech over 121.5; Wake Forest by 41.5+ NO
- DAa: Bryant@Kentucky over 121.5; Omaha@Texas Tech over 121.5; Delaware St. by 12.5+ NO
- BAa: Seth Jarvis NO; Evansville by 5.5+ NO (won by 9); Mark Stone NO; Brady Tkachuk NO; Gabriel Vilardi NO
- HAa: Paul George 10+ YES (9); Victor Olofsson NO; Nick Suzuki NO; Matthew Tkachuk NO
- QBa: Bradley by 1.5+ YES (lost by 10)
- FX1: CHI@PIT over 7.5 NO (live at 3-0, game went over)
- Still alive: FW1, FW2, FW3, FX2, FX3

**What would have saved them:** removing all CBB game lines from the early wave, either into one sacrificial ticket or out entirely, would have left 7 of the 10 early tickets with no misses so far. Those are BBa, BFa, BGa, CBa, CCa, DAa and QBa, but their remaining multiples are only 1–20x. This needs hindsight: CBB legs hit *better* than average on Dec 3 (86%), so no Dec 3–4 rule flags them. Rule 3 (the gap veto) would have caught Bucknell@UMBC (model 0.988 vs price 0.88–0.92), Syracuse NO and Mark Stone NO. Rule 2 (one safest rung per wave) would have kept one Bucknell rung instead of three.

## Counterfactual winning tickets for Dec 8
These are hindsight only: built from legs that hit, one rung per line, using only legs we actually played. No pre-game rule produces them, so they show what was available, not a strategy.

**About 50x, 52 legs (54.6x by ask), 25 games**
- Penn St. to win NO (live)
- PHI@WPG over 9.5 goals NO (live)
- ANA@OTT over 9.5 goals NO (live)
- Winnipeg to win YES (live)
- BOS@FLA over 13.5 goals NO (live)
- NYR@CAR over 7.5 goals NO (live)
- East Tennessee St. by 22.5+ NO
- Boston U by 7.5+ NO
- Denver@Kansas City over 120.5 YES
- Minnesota by 5.5+ NO
- Mississippi Valley St.@UConn over 120.5 YES
- Illinois@Minnesota over 137.5 YES
- Alabama by 5.5+ NO
- Monmouth by 18.5+ NO
- Binghamton@Delaware St. over 113.5 YES
- Penn St. by 8.5+ NO
- Loyola Maryland by 11.5+ NO
- Kansas City by 18.5+ NO
- Jayson Tatum 4+ YES
- Derrick White 5+ NO
- Zuby Ejiofor 8+ NO
- UConn by 23.5+ YES
- Hofstra by 11.5+ NO
- George Mason by 47.5+ NO
- Montreal to win NO (live)
- Pittsburgh by 2.5+ NO (live)
- Nickeil Alexander-Walker YES
- Sam Hauser 6+ NO
- La Salle@Monmouth over 126.5 YES
- Virginia by 50.5+ NO
- Texas Tech by 15.5+ YES
- Belmont@UAB over 126.5 YES
- Morgan St.@George Mason over 119.5 YES
- Nebraska@Penn St. over 129.5 YES
- Paul George 1+ YES
- Aaron Wiggins 1+ YES
- Jayson Tatum 1+ YES
- Payton Pritchard YES (0.92 rung)
- UAB by 21.5+ NO
- Hofstra@Columbia over 113.5 YES
- Wake Forest by 7.5+ YES
- Presbyterian@ETSU over 114.5 YES
- VGK@MTL over 9.5 goals NO (live)
- Kingston Flemings YES
- Providence by 39.5+ NO
- Bucknell by 11.5+ NO
- Neemias Queta 12+ NO
- Jack Eichel 3+ NO
- Mark Scheifele 3+ NO
- Christian Dvorak NO
- Tyson Foerster 2+ NO
- Payton Pritchard YES (0.89 rung)

**About 100x, 28 legs (104x by ask), 17 games, no overlap with the 50x ticket**
- James Hagens 2+ NO
- Zuby Ejiofor 2+ NO
- Syracuse by 26.5+ NO
- Evansville by 10.5+ NO
- Casey Mittelstadt NO
- Colgate@Syracuse over 124.5 YES
- Green Bay by 10.5+ NO
- Green Bay@Bradley over 118.5 YES
- Alabama@Houston over 139.5 YES
- Illinois to win YES
- BOS@ATL over 222.5 NO (live)
- Kentucky by 40.5+ NO
- Fairfield@Providence over 123.5 YES
- Loyola Maryland@Manhattan over 128.5 YES
- Charlie McAvoy 2+ NO
- Boston by 8.5+ YES (live)
- Josh Morrissey 2+ NO
- Morgan Geekie 2+ NO
- Matvei Michkov 2+ NO
- Wagner@St. John's over 128.5 YES
- Cornell to win YES
- J.T. Miller 2+ NO
- Shane Pinto 2+ NO
- Beckett Sennecke NO
- Leo Carlsson 2+ NO
- Dylan Larkin 2+ NO
- Jake Sanderson 2+ NO
- Hampton@Wake Forest over 129.5 YES

Notice that several of tonight's misses had a safer sibling rung that hit. Syracuse by 26.5+ NO hit where 22.5+ missed. Evansville by 10.5+ NO hit where 5.5+ missed. Green Bay by 10.5+ NO hit where 5.5+ missed. Wake Forest by 7.5+ YES hit where 41.5+ NO missed. Each time, the hitting rung was the deeper alt toward the safe side, which is Blaine's 5:11 PM rule.

## Changes for Bet Placer, ranked by evidence
1. **Price floor 0.85 on every leg, with no exceptions for "market_fallback" or live legs.** When the pool can't reach the target above 0.85, lower that ticket's target instead of relaxing the floor. This is the best out-of-sample rule: removed legs hit 70–78% versus 86–90% for kept legs, on all three days.
2. **One rung per game line per wave, the safest rung, and each game line in at most one ticket per wave.** Don't spread 119.5, 120.5 and 122.5 of the same total across tickets. The rungs that weren't the safest hit 73% and 66% on the held-out days.
3. **Gap veto at 5 pts: drop a leg when cal_p − ask > 0.05.** Removed legs hit 50% and 72% on the held-out days, versus 83% kept. This matches Model Researcher's next lead (tighten the veto from 15 to 5 pts).
4. **Spread tickets across more games, with 1–2 legs per game, and no shared core across a wave.** This is for fill quality and independence, not win rate.
5. **Live legs need a real cushion.** CHI@PIT under 7.5 at 3-0 after two periods lost.

## Honest limits
- 3 slates, 0 winning tickets, and Dec 8 only partly graded. No rule can be shown to *win tickets* yet. The leg-level gaps on rules 1 and 3 are consistent in direction on all three days, but each held-out cell has n = 14–51.
- The "oracle" uses hindsight and is an upper bound, not a strategy.
- The dollar figures in `arrange_results.json` count an unbuildable ticket as stake kept. That's not a win, so I didn't rank rules on dollars.

## Files
- `fetch_results.py` (read-only Kalshi GETs, cached to `leg_results.json`)
- `pool.py`, `feats.py`, `arrange.py`, `signals.py`, `prefix.py`, `ladder.py`, `edits.py`
- Outputs: `arrange_results.json`, `signals.json`, `prefix.json`, `ladder.json`, `edits.json`
- Rerun after the Dec 8 legs settle: `python3 fetch_results.py && python3 arrange.py && python3 signals.py && python3 edits.py`
