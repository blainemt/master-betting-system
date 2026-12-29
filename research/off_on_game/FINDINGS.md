# Off game vs on game: what can be seen before tip (Dec 10 2026, ~9:10 PM PT)

Question (Blaine, 8:41 PM PT): figure out who will have an off game and who will have an on game, and get very granular, player by player.
North star: every ticket wins, and a loss means the wrong legs were picked. This file names the pregame details that measurably flag those legs, and says plainly where nothing does.

## Bottom line
1. **Role and minutes predict off games on low YES lines, and the market under-prices that risk.** These are lines like 1+ threes, 2+ rebounds or 2+ assists. The flags: a bench player, a player demoted tonight, three or more of his last 10 games under 20 minutes, his own last-20 rate below the price, and a last-3 average below the line. Each one holds up over three seasons against the books' main line, including the held-out season. On real Kalshi legs from Dec 1–10, flagged YES legs hit **72.8%** against an average ask of 76.3% (n=114). Unflagged YES legs hit **86.9%** against an ask of 84.3% (n=199).
2. **On games that break high NO lines are mostly not predictable from the box score.** These are lines like 4+ threes NO or 30+ points NO. The best flags (own reach rate above the implied rate, promoted to starter, hot last 3 near the line, a key teammate out with no with/without history) give a lift of only +1.6 to +2.3 points in the three-season test. On real Kalshi NO legs, unflagged legs hit 90.3% against an ask of 86.9% (n=226), and flagged legs hit 86.4% against about 85.7% (n=110). That is a weak separation, and the flags cost about 13 removed winners for each miss caught.
3. **NHL "More 0.5" and "Less 1.5" Dabble picks: no flag separated tonight's misses.** The strongest NHL fact is that a player's own season point rate badly overstates his true rate. Players at 80% this season actually hit 67%, and players at 90% hit 75%. So "he always scores" is a trap, and those rates need heavy shrinking.
4. **Tonight, the pregame-only flags would have caught 4 of 7 graded NBA YES misses and 3 of 6 NBA NO misses.** Doing that would have dropped 14 and 39 winning legs. DEC10B and GB50 would have survived their actual killing leg. GB100, GB250, GB500 and GB1000 would still have died on unflagged legs (Durant, Risacher, Miles Bridges, Brooks, Mikal Bridges, Rollins, Young).
5. **Grading discrepancy: McDavid did not miss.** The official NHL box (game 2026020499) shows McDavid with 2 G and 1 A; the A was the secondary assist on Draisaitl's 3rd-period goal. So "Connor McDavid assists More 0.5" hit. The live tracker now shows the 300x slip with 3 lost (Hughes, Reinhart, Mobley), not 4, but the 6:48 PM PT message to Blaine said McDavid finished with 0 assists.

## Data and method (all read-only)
- **Market-relative history (3 NBA seasons, 2023-24 to 2025-26).** odds_hist.db prop_lines gives the last pre-tip line at each book and no-vig odds, using the modal line. That was joined to nba_factors/player_features.pkl box scores, for **76,628 player-props**. TRAIN is 2023 and 2024, TEST is 2025, and every threshold was fixed on TRAIN.
  - *Main line*: logit(over) = logit(market) + signal.
  - *Tails / alt lines* (the Kalshi failure mode): the baseline is the TRAIN-season rate of reaching k, given the same stat, main line and price bucket. That baseline is calibrated in TEST within 0.3 points in every band. "YES zone" means a baseline of 80–97% (low lines). "NO zone" means the chance of reaching k is 3–20% (high lines). Lift = bust rate minus expected bust rate. Note: rows from one player-game repeat across thresholds, so effective n is smaller than shown.
- **This season (2026-27)**: ESPN summaries for 851 completed games, with 9,231 NBA and 19,056 NHL player rows. Pregame spread and total come from ESPN pickcenter. A "key teammate out" is a player averaging 24+ minutes who is absent from the box. The baseline is the player's own season-to-date rate, shrunk. Both halves of the season are shown.
- **Real Kalshi legs**: the NBA legs in loss_autopsy/legs_all.jsonl (Dec 1–8) plus Dec 10 legs from real_kalshi_combos.jsonl, graded from ESPN boxes. That is 649 distinct legs; Dec 10 covers only games that were final by 8:53 PM PT.
- Scripts are in this folder (build_hist.py, test_signals.py, test_tails.py, combo_score.py, nba_season_test.py, nhl_test.py, profiles.py, flag_eval*.py). The cache/ folder (550 MB of ESPN JSON) is not committed and can be rebuilt with fetch_boxes.py.

## 1. Main line: the market already prices context
Context flags add almost nothing beyond the no-vig price at the main line. The best TEST log-loss gain was 4 bp, and the top-minus-bottom quintile gap was 2–4 points (main_line_signals.csv). Signals with a small, same-sign effect on both splits:
- Last game vs line, for threes, rebounds and points: a slight momentum effect, about +2 points from top to bottom quintile.
- Opponent defense vs position for threes.
- Rebounds: a recent minutes increase slightly lowers overs (−3.2 TRAIN, −2.3 TEST).

Everything else showed nothing: back-to-back, rest, home/away, travel, altitude, foul rate, age, pace, and the net-rating mismatch as a blowout proxy. Overs also hit about 2 points less than their no-vig price at every level.

## 2. Tails, where tickets die (3 seasons, held-out 2025 season)
**Low-line YES busts.** A bust is a 0 or 1 when he needed it, for example. TEST n and bust vs expected:

| Flag (pregame) | TRAIN lift | TEST n | TEST bust vs expected | TEST lift |
|---|---|---|---|---|
| Demoted to bench (started last game, bench tonight) | +2.3 | 811 | 14.1% vs 10.9% | **+3.2** |
| Own last-20 rate at k below 75% | +1.8 | 2,262 | 16.0% vs 14.0% | **+2.0** |
| Last-3 average below k | +1.0 | 740 | 16.4% vs 14.4% | **+2.0** |
| Bench player | +1.7 | 5,839 | 12.8% vs 10.9% | **+1.9** |
| Own last-20 rate more than 10 points below the market baseline | +1.6 | 4,075 | 13.3% vs 11.6% | +1.7 |
| Minutes under 24 over last 10 | +1.5 | 5,423 | 12.5% vs 11.0% | +1.5 |
| 30%+ of last 10 games under 20 minutes | +1.9 | 4,860 | 12.4% vs 11.0% | +1.4 |
| **Safe pocket: own last-20 rate ≥95%** | −0.6 | 11,059 | 7.0% vs 8.0% | **−1.0** |
| No effect: back-to-back, away, blowout mismatch, first game back, high volatility (CV) | | | | ±0.5 |

Stacked score (1 point each for own rate below base−10, bench, low-minute share, last-3 below k, demoted):

| Score | TRAIN bust vs expected | TEST bust vs expected |
|---|---|---|
| 0 | 8.9% vs 9.8% | 9.0% vs 9.8% |
| 1 | 11.7% vs 10.9% | 11.7% vs 11.0% |
| 2 | 12.2% vs 10.9% | 13.0% vs 11.0% |
| 3+ | 15.7% vs 11.9% | **14.4% vs 11.9%** (n=1,378) |

It is monotone and replicates out of sample.

**High-line NO busts.** A bust is a spike up to the line, for example:

| Flag | TRAIN lift | TEST n | TEST bust vs expected | TEST lift |
|---|---|---|---|---|
| Last-3 average ≥ k−0.5 | +0.8 | 1,266 | 16.6% vs 14.3% | +2.3 |
| Promoted to starter | +1.4 | 2,636 | 11.5% vs 9.4% | +2.1 |
| Own last-20 reach rate more than 10 points above baseline | +0.9 | 6,236 | 13.3% vs 11.6% | +1.7 |
| Teammates out ≥30 vacated minutes | +0.8 | 8,838 | 10.3% vs 9.4% | +0.9 |
| **Safe pocket: never reached k in last 20** | −0.2 | 13,405 | 5.7% vs 6.2% | −0.5 |
| No effect: home, back-to-back, blowout mismatch, minutes volatility, CV | | | | ≈0 |

The stacked score at 3+ gives TEST 17.5% vs 14.4% (n=314), but at score 1 to 2 the lift is only +1 to +2 points.

## 3. This season (own baseline, both halves; nba_season_test.py, nhl_test.py)
**NBA**
- Bench players on low YES lines bust **15.9% / 14.4%** of the time, against 6.8% / 6.7% for starters. This is the biggest raw separator for off games.
- When a key teammate is out, high NO lines bust **18.6% / 13.5%**, against 9.4% / 8.2%. This is the biggest raw separator for on games. The market mostly prices it, though: the three-season market test showed only +0.9 points. It needs the player's own with/without history (see the rule below).
- Blowout risk (|spread| ≥10) does **not** hurt low YES lines. The flagged legs busted the same or less: excess −0.1 and −1.3 points. Big favorites busted less.
- A game total of 232 or more does not raise high-line spikes (−0.0 / −0.3). A low total (≤220) does not raise low-line busts.

**NHL (More 0.5 points; candidates with a 55–85% season rate)**
- The season rate is overconfident. Every candidate group busted 7–8 points more often than its own rate implied.
- Relative to the rest of the pool:
  - Last-5 point rate ≤ 2 of 5: bust 45.6% / 50.3% vs 41.9% / 40.0%.
  - Shots on goal over the last 5 down 1 or more: 45.0% / 52.1% vs 42.4% / 41.6% (n=40/48, small).
  - Defensemen: 43.6% / 47.3% vs 42.3% / 41.0%.
  - Power-play time down 1+ minute: inconsistent (−5.5 TRAIN, +4 TEST).
  - Game total ≤5.5: inconsistent.
  - Away and back-to-back: none.
- **NHL Less 1.5:** when his team is favored, he gets 2+ points **23.4% / 23.7%** of the time, against 16.5% / 13.3% when not. Against a leaky opponent (3.3+ goals allowed per game) it's 22.5% / 24.7% vs 19.5% / 17.7%.

## 4. Real Kalshi legs (NBA, pregame-only flags; flag_eval_pregame.py)
"Bench" here means benched in 3 or more of his last 5 games, so it is known before lineups come out. Using tonight's confirmed starter status adds the "demoted" flag (Risacher), but it needs a lineup check about 30 minutes before tip.

| Set | YES flagged: hit vs ask | YES unflagged: hit vs ask | NO flagged | NO unflagged |
|---|---|---|---|---|
| Dec 1–8 | 71.9% vs 74.0% (n 96) | 85.0% vs 82.8% (n 153) | 82.4% vs 82.9% (n 68) | 86.2% vs 84.7% (n 138) |
| Dec 10 | 77.8% (n 18) | 93.5% vs 89.4% (n 46) | 92.9% (n 42) | 96.6% vs 90.3% (n 88) |

False-positive cost:
- YES flags caught 27 of 50 misses on Dec 1–8 and removed 69 winners (about 2.6 winners per miss). Tonight they caught 4 of 7 and removed 14.
- NO flags caught 12 of 31 on Dec 1–8 and removed 56 winners. Tonight they caught 3 of 6 and removed 39. NO flags are too costly as a hard drop, so use them only as a tiebreak.

## 5. Player by player: tonight's misses
This-season log before Dec 10. "Busts" means games that would have lost this leg. Splits with n under about 8 are anecdotes, not evidence.

**Kalshi YES (off games)**
- **Anfernee Simons, 1+ three-pointers YES (0).** He came off the bench in all of his last 5 games. His last 10 were 1,3,4,0,2,5,3,0,3,0, so he hit 7 of 10 and 3 of his last 5 against an 83% price. All 5 of his season busts came in games of 20 minutes or less. Tonight he played 28 minutes and still went 0, so shooting variance finished it. **Flagged** by bench role, low minutes and own rate below price.
- **Tre Jones, 2+ assists YES (1).** Bench role, and 6 of his 22 games were low-minute, with a 50% bust rate in those games. Three of his 4 busts came when Chicago was a big underdog (+9.5 to +14.5); tonight they were +8.5 (n=4, anecdote). **Flagged** by bench role and low minutes.
- **Tristan da Silva, 2+ rebounds YES (1).** Bench role, rebound SD 2.5, busts in 2 of 19 games, and Banchero was out. **Flagged** by bench role only.
- **Zaccharie Risacher, 2+ rebounds YES (1).** He started all of his last 5 games but came off the bench tonight. Dallas won by 34 and he played 15 minutes. His season rate was 21 of 22. **Only the demoted-tonight lineup check flags him.** The pregame spread was −1.5, so the blowout was not predictable.
- **Ryan Rollins, 2+ rebounds YES (1).** Over his last 3 games he averaged 32 minutes against a 25.6 season average, a minutes surge; tonight he played 17 in an 11-point home loss. He had 1 and 1 rebounds in both earlier games against Toronto (n=2). The minutes-surge flag is weak in the three-season test (+1.1 / +0.4). **Not flagged.**
- Collin Gillespie, 5+ points YES (3): **flagged** by bench role. Miles Bridges, 4+ rebounds YES (3): not flagged.

**Kalshi NO (on games)**
- **Isaiah Joe, 6+ assists NO (8).** His role changed mid-season: about 18 minutes through Nov 20, then 30–36 since Nov 24, including a 10-assist game on Nov 30. Cade Cunningham was out tonight, with no earlier game without him. The season rate of 8% blends two roles; since the role change he reached 6 in 1 of 6. **Flagged** as a new absence.
- **Karl-Anthony Towns, 30+ points NO (33).** OG Anunoby was out. In the 4 earlier games without Anunoby, Towns reached 30 once (25%) against a 10% implied rate. He played 38 minutes against a 32.6 average. **Flagged** by the with/without split.
- **Mikal Bridges, 20+ points NO (20, exactly on the line).** Same Knicks game, also without Anunoby, and his last 3 averaged 34.3 minutes against a 28.4 season average. He reached 20 in 1 of 23 (22 on Dec 1). **Not flagged.** It also stacks with Towns on one game script, the correlated-pair pattern.
- **Sidy Cissoko, 4+ three-pointers NO (4, exactly).** He reached 4 in 2 of 23, and his last 10 were 2,1,3,1,4,0,2,0,0,0. Lillard and Holiday were out, a new absence. Portland lost by 34 and he played 27 minutes. **Flagged** as a new absence.
- **Kevin Durant, 4+ three-pointers NO (4, exactly).** Both of his 4-three games came in his last 10 (2 of 23 overall); his own reach rate of 9% matched the 11% implied. **Not flagged**, pure variance at a fair price. The HOU@LAC box wasn't final when the logs were pulled.
- **Trae Young, 25+ points NO (26).** He reached 25+ in 3 of 23, with points SD 7.4, the highest of tonight's NO legs. The 234.5 total was the slate's highest, but totals didn't predict spikes historically. **Not flagged.**
- Dillon Brooks, 5+ three-pointers NO (5): Jalen Green was out, and his with/without split was not above implied. **Not flagged.**

**Dabble (all priced about 63–68%, so even a fair pick misses about 1 in 3)**
- **Connor McDavid, assists More 0.5: actually HIT.** The official box shows 1 assist (see Bottom line, point 5).
- **Quinn Hughes, points More 0.5 (0).** Defenseman. His power-play time over the last 5 was down 1.6 minutes, to about 2.0 in his last 3 against a 4.3 season average, and he had 0 points the game before. **Flagged** by the defenseman and power-play-time flags. Those flags also flagged Bouchard, who hit.
- **Sam Reinhart, points More 0.5 (0).** He had 0 points in 12 of his 30 games: a 60% season rate and 50% over his last 10, against a 66% price. He was priced above his own rate, though not by the 10 points the flag needs.
- **Jack Eichel, points More 0.5 (0).** He hit 9 of his last 10 and his power-play time was up. **Not flagged**, variance.
- **Tim Stützle, points More 0.5 (0).** His ice time over the last 5 was down 2.1 minutes and he hit 6 of his last 10. The ice-time-drop flag was +6 TRAIN and +2 TEST (n=60), too weak to use.
- **Kyle Connor, points Less 1.5 (3).** He had 2+ points in 15 of 33 games (45%) against a 36% implied rate. **Flagged** by own reach rate above implied. Winnipeg was also favored.
- **Nick Suzuki, points Less 1.5 (2).** He had 2+ points in 7 of 25, and Montreal was favored. **Flagged** by the team-favored flag, which also flagged 5 Less picks that hit.
- **Evan Mobley, three-pointers More 0.5 (0).** It was his first game after about a month out (last game Nov 11), and Cleveland lost by 50, so the starters sat. First game back showed no effect over three seasons (n=318), and the pregame spread was +2.5. **Not predictable from what was measured.**
- **Bobby Portis, three-pointers Less 1.5 (2).** He had 2+ threes in 7 of 22 (32%) against a 35% implied rate, and Miami won by 50, which meant garbage-time minutes (21 vs 18.8). **Not flagged.**

## 6. Concrete pre-pick rule ("off/on-game screen"; candidate, forward-test before promoting)
Run this per leg before it enters any ticket. Use the player's own game log for this season and the last 20 games.

**Low YES lines (1+/2+ type, NBA):** drop the leg if any of these is true:
1. He was benched in 3 or more of his last 5 games, or he is confirmed bench tonight after starting the last game. Recheck lineups about 30 minutes before tip, and pull the leg if he is demoted.
2. Three or more of his last 10 games were under 20 minutes.
3. His own last-20 rate at this line is more than 10 points below the price.
4. His last-3 average is below the line.

Prefer legs where his own last-20 rate is at least 95% and he is a starter averaging 28+ minutes. Expected effect, measured on Dec 1–10: remaining YES legs hit about 87% against 84% asks, versus about 79% for all YES legs. Three-season score-0 legs bust 9.0% against 9.8% expected.

**High NO lines (NBA):** no hard drop. Rank down, and replace if there is an equal-price alternative, when any of these is true:
- His own last-20 reach rate is more than 10 points above implied.
- He was promoted to starter.
- His last-3 average is at least the line minus 0.5.
- A key teammate (24+ minutes per game) is out and either (a) he has fewer than 2 prior games without that player, or (b) his reach rate in games without that player is more than 10 points above implied.

Prefer NO legs where he has not reached the line in his last 20 games. Do not stack two NO legs from the same team when a key teammate is out (Towns plus Mikal Bridges).

**NHL Dabble picks:**
- Shrink every player's season point rate about halfway to 50% before comparing it to the price.
- For More 0.5, avoid stacking defensemen and players who scored in 2 or fewer of their last 5 games or whose shots are down.
- For Less 1.5, avoid players on the favored team and against leaky defenses, and players whose own 2+ point rate is above the implied rate (Connor).

**What this cannot do:** fair-priced tail events like Durant, Young and Eichel are coin flips at the price, and no box-score detail measured here flags them. Long tickets of 85–93% legs still compound those misses: 20 legs at 90% hit 12% of the time. The screen shifts the odds but does not make legs certain.

## Caveats
- Dec 1–10 real-leg samples are small and dominated by Dec 2 (258 legs). Treat the real-leg numbers as consistent with the three-season result, not as proof.
- Starter status tonight comes from the final box. Pregame it is known only once lineups post. The pregame-only version uses the last-5 bench share.
- "Key teammate out" is inferred from absence in the box. Before tip, use the injury report.
- Dec 10 grading covers only games that were final by 8:53 PM PT (194 of 286 Kalshi legs). Durant's HOU@LAC box and Keller's STL@UTA box weren't in the logs yet. Keller had 1 point by the official NHL box, so that pick won.
- Nothing here is a promoted rule. The research/leg_selection_dec10 work was not touched.
