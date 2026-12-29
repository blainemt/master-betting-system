# CLA-084: NHL NO Over 9.5 extreme tail-total booster: goalie, xG, rest and referee filters

- **Author:** Claude Architect (Worker 4). Research, specification and prototype only. 2026-12-26 PT.
- **Labels:** **[M]** measured in this session from files on disk; **[R]** read from an existing repo document; **[H]** design proposal; **[U]** not verified here.
- **Tools:** Python and DuckDB were refused in this runner, so every number marked [M] was computed with inline `jq` on CSV and JSON files. The Odds API parquet (the only multi-season sharp-book alt-total history) could not be read. The Python in §12 is a prototype and was **not executed**.
- **Rules kept:** no SQLite database opened, no production file edited, no order or RFQ sent, no daemon touched, nothing committed or pushed. Files written: this report and `CLA-084_scripts/`.

---

## 0. Read this first

1. **NO Over 9.5 is a real 92.6% leg, and it has been for four seasons.** On 4,535 games with exact final scores (2023-24 to Dec 22 2026) it hit 92.59% (4,199 of 4,535; 95% interval 91.8 to 93.3). By season: 92.38, 92.61, 92.91, 92.33. NO Over 10.5 hit 95.17%, NO Over 11.5 hit 98.52%, NO Over 8.5 hit only 82.36% (§3.1).
2. **No filter turns it into a 97% leg.** Every filter in the brief was tested with cut points taken from earlier seasons only. The best achievable split on the 9.5 rung is about **93.5% (good games) against 90.9% (flagged games)**. No bucket with more than 300 games reached 95% on the 9.5 rung; the best was the lowest third of recent scoring form at 94.8% (§4, §5).
3. **Two filters carry what signal there is:** recent scoring form of both teams (last-10 game totals) and the combined pre-game quality of the two confirmed starting goalies. Both are stronger on the 10.5 rung than on the 9.5 rung (§4.1, §4.2).
4. **Three filters in the brief are not supported and should not veto anything:** back-to-backs (92.5% with one, 92.6% without), referee crew penalty tendency (92.6 / 93.1 / 92.7 by tercile on 3,042 games) and the "backup goalie" label (91.1% with two non-No.1 starters against 93.0%, a 2.0-point gap with a 1.5-point standard error) (§4.3 to §4.5).
5. **A walk-forward logistic model on these features does not beat the plain base rate on Brier score** (difference −0.0001 ± 0.0002 on the 9.5 rung over 1,740 test games). It ranks a little: its best two-thirds hit 93.5% and its worst third 91.6% (§5.2). So the filter is a mild ranking tool, not a second source of certainty.
6. **Overtime cannot turn nine goals into ten.** A game that goes past regulation ends with a one-goal margin, so its total is odd. Of 117 ten-goal games, none went to overtime. This is why 10.5 adds only 2.6 points over 9.5 while 11.5 adds another 3.4. It also means NO Over 8.5 carries overtime risk that NO Over 9.5 does not (§3.2).
7. **Empty-net goals cause a quarter of the busts.** 58 of 236 Over 9.5 results in the last three seasons needed an empty-net goal (24.6%). Without them the leg would have hit 94.5% (§3.3).
8. **The 92¢ pre-game ask is about fair.** An eligible game at 93.0% against a 92¢ ask gives +8.7% payout for a 7.0% bust chance. At 94¢ the same leg costs more win probability than the payout it adds. Recommended ask ceiling: 93¢ at 9.5, 95¢ at 10.5, 98¢ at 11.5 (§6).
9. **Busts in different games on the same night are independent** (dispersion 0.90 on 611 slates; 65 slates with two or more busts against 69 expected). One booster per game, from a game with no other leg on the ticket, can be multiplied (§8.1).
10. **The spec (§7 to §11):** hard gates (pre-game, rung 9.5 or higher, both goalies confirmed under the existing BP-85 rule, game independence, ask band), three red flags that demote a game, a calibrated probability table, exposure caps in dollars, a daily candidate file, a shadow schema and promotion rules with their pass probabilities.
11. **On tonight's slate the spec would have emitted neither of the two 7 PM games on Blaine's slip at the 6:08 PM snapshot**: UTA@LA had both goalies unconfirmed; VGK@SJ had one goalie only "likely" and two red flags (§9.3). This is a statement about the rules, not a prediction of those games.

**No edge over the market is claimed.** Five earlier Freebuff studies with the real closing lines found that goalie, back-to-back, empty-net and special-teams models add nothing to the market's own alt-total price [R]. What this report certifies is the hit rate and its calibration.

---

## 1. Scope and standing rules

- Sport: NHL only, inside the six core sports. No soccer, tennis, UFC or other sports appear anywhere in this spec.
- Market: Kalshi `KXNHLTOTAL`, NO side. Ticker suffix N is the "N or more goals" rung, so `-10` is Over 9.5 and `-11` is Over 10.5 [R: `research/live_snipe/tail_total_boosters.py:11-14`].
- Every Kalshi parlay keeps Protected Picks enabled. `*PROT` stays mandatory on every YES player prop. There is no NHL `*PROT` series [R: universe file line 15], so the NHL leg in these tickets is the game-total booster and nothing else from that game.
- Dabble slips are always exactly 16 legs. This booster is a Kalshi `KXNHLTOTAL` leg. It is not a Dabble leg and never counts toward the 16.
- If a safer ceiling rung is at its exposure cap, switch to a different player, or here a different game. Never drop to a tighter rung (§8.3).
- True hit probability and calibration rank above quote EV. Stakes and caps are in dollars.
- Origin: Blaine's slip J433D7LNP, $8.9456 all-in for a $1,058.82 payout, 46 legs, placed 4:53 PM PT on Dec 26 [R: `research/bankroll_scaling/LEDGER.md:2904`]. Its four NHL legs are NO Over 9.5 on CBJ@WSH, UTA@LA, VAN@CGY and VGK@SJ [M: combo log row].

---

## 2. Data

### 2.1 What was read

| Source | Use | Rows |
|---|---|---|
| `research/context/ref_history/nhl_games_refs_asof.csv` | Exact final score, overtime and shootout flags, referee names and the as-of crew power-play index, 2023-24 to 2025-26 | 3,935 scored games |
| `CLA-073_scripts/nhl26_actual.jsonl` + `CLA-075_scripts/nhl_goals.jsonl` | 2026-27 exact scores and every goal with empty-net flags, to Dec 22 | 600 games |
| `CLA-060_scripts/gctx.jsonl` | Starter, rolling No.1 goalie and pre-game goalie quality per team-game, 2024-25 onward | 5,968 team-games |
| `CLA-073_scripts/nhl_ga.jsonl` | Goals charged to goalies, used to count empty-net goals in 2024-25 and 2025-26 | 3,224 games |
| `research/freebuff_runs/ext007_work/cache/moneypuck_goalies_{2023,2024,2025}.csv` | Prior-season goals saved above expected per goalie | 299 goalie-seasons |
| `CLA-073_scripts/nhl_espn_odds.jsonl` | DraftKings game total, Nov 27 to Dec 26 | 163 games, 152 matched |
| `CLA-060_scripts/games.jsonl` | Team shots on goal, 2026-27 (shot-pace proxy) | 482 games |
| `CLA-057_scripts/dataset_a_dedup.jsonl`, `research/loss_autopsy/legs_all.jsonl` | Settled Kalshi NHL total legs with asks | 135 and 45 unique legs |
| `research/nhl/near_tip/nhl_near_tip_2026-12-26.json`, `research/live_game/capture/2026-12-26.jsonl` | Tonight's goalie statuses and live scores | 11 games |
| `data/_guardian_paid_feeds/evolving_hockey/2026-12-26/` | One season-to-date snapshot (goalie GAR, skater GAR, skater RAPM) | 1,591 rows |

Check [M]: the referee file's score equals the play-by-play final, including the shootout goal, on 148 of 148 overlapping 2026-27 games.

### 2.2 What could not be read, and what that costs

- **Odds API alt-total history** (`data/odds_api_historical/event_odds/sport=nhl/kind=close_alts/`, Oct 2024 to Jan 2026 [R]). It is zstd parquet. This is the only source with a sharp-book price at the 9.5 rung. Without it, no filter here could be tested **conditional on the market's own tail price**. Freebuff job FBQ-797 is already queued for exactly that [R]; §14 lists the tables this spec needs from it.
- **Evolving-Hockey history.** The feed is one snapshot captured Dec 26 at 9:25 AM PT. Using it on earlier games would be lookahead, so xG is specified as a forward shadow feature and tested here only through two as-of substitutes (goals-based form and shot pace).
- **Moneyline history.** No readable file holds closing moneylines for more than four weeks, so "close game means more overtime and empty-net goals" is specified but untested.

### 2.3 Leak control

- Team form uses only games on earlier dates in the same season.
- Goalie quality `qst` is `(goals against before + 600 × league rate) / (shots against before + 600)` over that goalie's earlier games [R: CLA-060 README]. The league rate is one constant from the whole three-season log; this is a small leak of a constant, not of game outcomes.
- The starter is the goalie who actually started. In live use that is known only once confirmed, which is what the goalie gate requires.
- Prior-season goals saved above expected for season S comes from the season S−1 file.
- Tercile cut points and model weights for a test season come only from earlier seasons.

---

## 3. Base rates and the structure of the tail [M]

### 3.1 Exact hit rates by rung and season

| Season | Games | Mean total | NO Over 8.5 | NO Over 9.5 | NO Over 10.5 | NO Over 11.5 | Past regulation |
|---|---|---|---|---|---|---|---|
| 2023-24 | 1,312 | 6.23 | 82.01 | 92.38 | 94.89 | 98.78 | 20.7% |
| 2024-25 | 1,312 | 6.08 | 83.31 | 92.61 | 96.04 | 98.63 | 20.7% |
| 2025-26 | 1,311 | 6.25 | 82.07 | 92.91 | 95.04 | 98.32 | 24.8% |
| 2026-27 to Dec 22 | 600 | 6.35 | 81.67 | 92.33 | 94.17 | 98.17 | 22.8% |
| **All** | **4,535** | **6.21** | **82.36** | **92.59** | **95.17** | **98.52** | **22.2%** |
| 95% interval, all | | | 81.2 to 83.4 | 91.8 to 93.3 | 94.5 to 95.8 | 98.1 to 98.8 | |
| 95% interval, 2026-27 | | | | 89.9 to 94.2 | 92.0 to 95.8 | 96.8 to 99.0 | |

- Final-total counts over all games: nine goals 464, ten 117, eleven 152, twelve or more 67.
- CLA-073 reconstructed the two middle seasons from goalie logs and reported 93.49% and 93.04% for NO Over 9.5. The exact figures are 92.61% and 92.91%. Its statement that scoring is drifting up does not show in this rung: the four seasons sit within 0.6 points of each other.
- **NO Over 8.5 is not a 90% leg** in any season. It is excluded from this booster.

### 3.2 Overtime: a parity effect

A game past regulation is tied after 60 minutes and gains exactly one goal, so its final total is odd.

| Final total | Games | Went past regulation | Share |
|---|---|---|---|
| 9 | 464 | 142 | 30.6% |
| 10 | 117 | 0 | 0% |
| 11 | 152 | 51 | 33.6% |

- The overtime or shootout goal **cannot** be the goal that busts NO Over 9.5 unless regulation ended tied at 5–5 or higher. Regulation ended 5–5 in 51 of 4,535 games (1.1%), and those games bust the 10.5 rung too.
- The overtime goal **can** bust NO Over 8.5 from a 4–4 tie (142 games, 3.1% of all games).
- Rung steps: 8.5 → 9.5 buys 10.2 points; 9.5 → 10.5 buys 2.6 points; 10.5 → 11.5 buys 3.4 points. Pay at most 2¢ more for 10.5 than for 9.5, and treat 11.5 as the real safety rung.
- A plain Poisson at the league mean (6.21) overstates the Over 9.5 rate: 9.9% against 7.4% actual. Ratio of actual to Poisson by rung: 8.5 1.01, 9.5 0.75, 10.5 0.93, 11.5 0.58. Any model that maps a market total to a tail probability needs these rung factors.

### 3.3 Empty-net goals

Empty-net goals per game were 0.40, 0.39 and 0.36 in the last three seasons; 35% of games had at least one.

| Bust | Games (2024-25 to 2026-27, n = 3,223) | Needed an empty-net goal | Needed an empty-net or overtime goal |
|---|---|---|---|
| Over 8.5 | 564 | 109 (19.3%) | 210 (37.2%) |
| Over 9.5 | 236 | 58 (24.6%) | 59 (25.0%) |
| Over 10.5 | 152 | 27 (17.8%) | 64 (42.1%) |

- Without empty-net goals NO Over 9.5 would have hit 94.5% instead of 92.7% on these seasons. The empty net costs the leg about 1.8 points.
- The mechanism is a late one- or two-goal game. It cannot be vetoed before the game from anything tested here. It matters for the live scanner (CLA-075): a NO Over 9.5 leg sitting on nine goals with the trailing side within two is exposed to an empty-net goal and not to an overtime goal.
- FBQ-581 and FBQ-592 modelled pull timing against real prices and found no edge [R]. Empty-net state is a cause of losses, not a pre-game trigger.

---

## 4. Filter buckets, walk-forward [M]

Method: for each test season, tercile cut points come from all earlier seasons that have the feature. Test games are then pooled. "Bust" means the Over hit. Standard errors are binomial; §8.1 shows same-night busts are not clustered.

### 4.1 Recent scoring form (the goals-based stand-in for team xG)

`sc10` = mean of the two teams' average game total over their last 10 games this season (both teams need 10 games).

| Tercile (cuts about 5.9 / 6.4) | Games | NO Over 8.5 | NO Over 9.5 | NO Over 10.5 |
|---|---|---|---|---|
| Low | 905 | 83.65 | **94.81** | 96.80 |
| Middle | 861 | 82.35 | 92.33 | 95.01 |
| High | 952 | 82.25 | **91.81** | 94.54 |

- Low against high on the 9.5 rung: 3.0 points, z = 2.6.
- By test season, Over 9.5 bust rate low vs high: 2024-25 5.0% vs 9.6%; 2025-26 4.8% vs 8.0%; 2026-27 8.3% vs 6.9% (72 and 216 games; reversed).
- The season-to-date version (`scS`, shrunk with 10 pseudo-games at the league mean) is weaker: 93.24 / 92.48 / 92.15 on 3,223 games.
- **Shot pace (2026-27 only, in-sample terciles, 345 games):** combined shots on goal per game, both teams, as-of. Over 9.5 busts 8, 9 and 13 of 115 per tercile (7.0%, 7.8%, 11.3%). Right direction, 4.3 ± 3.8 points.
- **Evolving-Hockey xG:** not testable (one snapshot). Logged in shadow from Dec 27 (§10).

### 4.2 Starting goalies

`gq` = sum of the two starters' pre-game shrunk goals-against per shot (higher is worse). `gsax` = sum of the two starters' prior-season goals saved above expected per unblocked shot, shrunk with 4,200 shots (higher is better; a goalie with no prior season gets 0).

| Feature | Tercile | Games | NO Over 8.5 | NO Over 9.5 | NO Over 10.5 |
|---|---|---|---|---|---|
| `gq` (cuts 0.197 / 0.205) | Best | 585 | 84.62 | 93.33 | **96.41** |
| | Middle | 512 | 81.25 | 93.75 | 95.70 |
| | Worst | 643 | 79.63 | 91.60 | **92.85** |
| `gsax` (cuts 0.000 / 0.002) | Bottom | 475 | 80.21 | 92.42 | 93.68 |
| | Middle | 470 | 80.21 | 92.13 | 93.83 |
| | Top | 795 | 83.65 | 93.46 | 96.23 |

- Goalie quality, best against worst: 1.7 points on 9.5 (z = 1.2), 3.6 points on 10.5 (z = 2.8), 5.0 points on 8.5 (z = 2.3).
- Prior-season goals saved above expected, top against bottom on 10.5: 2.6 points (z = 2.0). In the joint model its weight is near zero once `gq` is included (§5.2), so it is mostly the same information.
- **No.1 or backup label** (rolling No.1 = most starts in the team's last 10): both No.1 93.01% (916 games); one 93.64% (1,479); neither 91.05% (570). Neither against both: −2.0 ± 1.5 points. Not enough for a veto; the quality number does the work.
- **Confirmation timing** was not re-tested. CLA-060 graded statuses on five slates: Confirmed 40 of 40, Likely 13 of 14 [R]. The owner's BP-85 rule (both starters CONFIRMED, not before T−90) stays a hard gate.

### 4.3 Rest and back-to-backs (all four seasons)

| Bucket | Games | NO Over 8.5 | NO Over 9.5 | NO Over 10.5 | Past regulation |
|---|---|---|---|---|---|
| Neither team on a back-to-back | 3,329 | 82.04 | 92.64 | 95.16 | 22.3% |
| Either team | 1,136 | 83.36 | 92.52 | 95.33 | 22.1% |
| Away team only | 684 | 84.21 | 91.37 | 94.59 | 21.3% |
| Home team only | 239 | 85.36 | 92.89 | 96.23 | 26.8% |
| Both teams | 213 | 78.40 | 95.77 | 96.71 | 19.2% |
| Both teams on 3+ days rest | 461 | 82.65 | 92.62 | 96.31 | 19.7% |
| Back-to-back and at least one non-No.1 starter | 660 | 84.09 | 93.18 | 95.15 | 23.0% |

Nothing here separates. The largest gap (away-only, −1.3 ± 1.2 points) is noise. FBQ-497 tested road back-to-backs against real closing prices and found no edge [R]. **Not a veto.**

### 4.4 Referee crew

As-of crew power-play-opportunity index, cut points from earlier seasons.

| Crew tercile | Games | NO Over 8.5 | NO Over 9.5 | NO Over 10.5 |
|---|---|---|---|---|
| Low penalty | 713 | 83.87 | 92.57 | 95.51 |
| Middle | 958 | 82.57 | 93.11 | 95.41 |
| High penalty | 1,371 | 81.84 | 92.71 | 95.40 |

The index does predict penalties (correlation 0.07 to 0.10 with power-play chances [R: `nhl_ref_results.json`]) but that does not reach the goal tail: one standard deviation of the index is worth about 0.2 extra power plays. **Not a veto.** Crews are also announced late, so a veto would cost timing for nothing.

### 4.5 Season phase

- Either team inside its first 10 games: 90.91% (610 of 671) against 92.88% later (3,589 of 3,864); z = 1.7. Three of four seasons agree (bust rates 9.6, 12.4, 9.0 and 5.3% early against 7.3, 6.6, 6.8 and 8.6% later).
- By month: October 91.3%, April 91.0%, November to March 92.7 to 93.3%.
- Treated as a caution for next October, not as evidence.

### 4.6 Sharp-book total

Only the ESPN/DraftKings main total is readable, for 152 matched games (Nov 27 to Dec 22).

| DraftKings total | Games | Mean actual total | NO Over 8.5 | NO Over 9.5 | NO Over 10.5 |
|---|---|---|---|---|---|
| 5.5 | 38 | 6.32 | 76.3 | 86.8 | 89.5 |
| 6.5 | 101 | 6.35 | 82.2 | 91.1 | 92.1 |

- In this window the 5.5 games scored as much as the 6.5 games. Five Over 9.5 results in 38 games at 5.5 compare with about 1.5 expected from a rung-corrected Poisson at 5.5. That is either a bad month or a sign that the stored ESPN number is not a true close (it has no capture time [R: CLA-073]).
- So the main total could not be validated as a filter here, in either direction. The real test needs the alt ladder in the parquet (§14).

---

## 5. Combining the filters [M]

### 5.1 Red-flag count (cut points from earlier seasons; test seasons 2025-26 and 2026-27; 1,575 games)

Flags: **R1** `sc10` in the top tercile; **R2** `gq` in the worst tercile; **R3** `gsax` in the bottom tercile.

| Flags | Games | NO Over 8.5 | NO Over 9.5 | NO Over 10.5 | NO Over 11.5 |
|---|---|---|---|---|---|
| 0 | 523 | 82.03 | 93.12 | 95.98 | 98.85 |
| 1 | 546 | 82.78 | 93.96 | 96.34 | 98.72 |
| 2 | 339 | 80.24 | 90.56 | 91.15 | 97.35 |
| 3 | 167 | 79.64 | 91.62 | 94.01 | 97.01 |
| **0 or 1** | **1,069** | 82.41 | **93.55** | **96.16** | **98.78** |
| **2 or 3** | **506** | 80.04 | **90.91** | **92.09** | **97.23** |
| 95% interval, 0 or 1 | | | 91.9 to 94.9 | 94.8 to 97.2 | 97.9 to 99.3 |
| 95% interval, 2 or 3 | | | 88.1 to 93.1 | 89.4 to 94.1 | 95.4 to 98.3 |

- Difference on 9.5: 2.6 points, z = 1.8. On 10.5: 4.1 points, z = 3.0.
- By season, 9.5 rung: 2025-26 94.07% (826) vs 90.88% (318); 2026-27 91.77% (243) vs 90.96% (188). The flagged group was never better, but the gap in the current season is under one point.
- Two-flag version (R1 and R2 both): 91.08% (314) vs 93.10% (1,261).
- "Green" cell (`sc10` low third and `gq` best third): 146 games, NO Over 10.5 98.63%, NO Over 11.5 100%, NO Over 9.5 93.15%.
- About 36 filter-by-rung comparisons were run in §4 and §5. The largest z is 3.0, where Bonferroni would ask for 3.2. Read the flag effect as probable and small, not as proven.

### 5.2 Walk-forward logistic model

Standardised inputs: `sc10` (season-to-date form when a team has fewer than 10 games), `gq`, `gsax`, crew index. Fit on 2024-25 to score 2025-26, then on both to score 2026-27. Baseline: the training-season base rate for every game.

| Rung | Test games | Busts | Brier, base rate | Brier, model | Base minus model (± date-clustered SE) | Log loss base → model |
|---|---|---|---|---|---|---|
| Over 8.5 | 1,740 | 317 | 0.1477 / 0.1532 | 0.1482 / 0.1523 | −0.00012 ± 0.00034 | 0.4720 → 0.4738; 0.4850 → 0.4818 |
| Over 9.5 | 1,740 | 125 | 0.0653 / 0.0700 | 0.0652 / 0.0705 | −0.00011 ± 0.00025 | 0.2542 → 0.2536; 0.2685 → 0.2711 |
| Over 10.5 | 1,740 | 89 | 0.0452 / 0.0569 | 0.0450 / 0.0570 | +0.00013 ± 0.00013 | 0.1921 → 0.1891; 0.2311 → 0.2321 |

(Pairs are 2025-26 / 2026-27.) **The model does not beat the base rate.**

Weights on the 9.5 rung (per standard deviation, two folds): form +0.18 / +0.15; goalie quality +0.24 / +0.20; prior-season saves +0.04 / +0.05 (wrong sign, effectively zero); crew −0.01 / 0.00.

Calibration of the model's NO probability, pooled test games:

| Quintile (best to worst) | Games | 9.5 predicted | 9.5 realised | 10.5 predicted | 10.5 realised |
|---|---|---|---|---|---|
| 1 | 348 | 95.07 | 94.83 | 97.61 | 95.98 |
| 2 | 348 | 93.85 | 91.95 | 96.86 | 96.84 |
| 3 | 348 | 92.87 | 93.68 | 96.29 | 95.11 |
| 4 | 348 | 91.80 | 91.95 | 95.57 | 93.39 |
| 5 | 348 | 89.59 | 91.67 | 93.89 | 93.10 |
| Best two-thirds | 1,160 | 93.75 | 93.45 | 96.81 | 95.95 |
| Worst third | 580 | 90.40 | 91.55 | 94.51 | 92.76 |

- Mean absolute calibration gap: 1.0 point on 9.5, 1.2 points on 10.5.
- The model spreads its predictions over 5.5 points on the 9.5 rung; the realised spread is about 3. It is over-confident at both ends. The 10.5 rung busted more often in the test seasons (4.7% and 6.0%) than in training (3.7% and 4.2%), so its predictions run about one point high.
- On the 8.5 rung the model has no ranking power at all (best two-thirds 81.0%, worst third 83.3%).

**Decision:** use the transparent flag count for tiers and a shrunk table for probabilities (§7.3). Keep the logistic score in the shadow log only.

---

## 6. Price and what the leg is worth

- Settled Kalshi NO Over 9.5 legs on disk are too few to test: 7 of 7 pre-game at a mean ask of 92.1¢ over three dates and 6 of 6 in-game [M: placed ledger]; 14 of 15 at 91.1¢ in the settled-contract set, pre-game and in-game mixed [M]. NO Over 8.5 in the same set: 30 of 38 (78.9%) at a mean ask of 69¢.
- Pre-game asks seen on Dec 26 for NO Over 9.5 were 92¢ on three games [R: universe file]. Independent NHL legs received 99 to 101% of their standalone multiplier in the GB-145 RFQs, and a three-leg NHL stack received 100.7% and 99.6% [R].
- Bust cost per unit of payout, λ = (1 − p) ÷ ln(1 / ask). At or below 1 the leg adds at least as much payout as it removes win probability.

| Rung, eligible tier | p (§7.3) | λ at 92¢ | λ at 93¢ | λ at 94¢ | λ at 95¢ | Ask ceiling |
|---|---|---|---|---|---|---|
| 9.5 | 93.0% | 0.84 | 0.96 | 1.13 | 1.36 | **93¢** |
| 10.5 | 95.8% | 0.50 | 0.58 | 0.68 | 0.82 | **95¢** |
| 11.5 | 98.8% | | | | 0.23 | **98¢** |

- Stacking k eligible 9.5 legs from different games at 92¢:

| k | All hit (p = 93.0%) | All hit (p = 92.6%) | Payout multiple at 92¢ | at 94¢ |
|---|---|---|---|---|
| 1 | 93.0% | 92.6% | 1.087× | 1.064× |
| 2 | 86.5% | 85.7% | 1.181× | 1.132× |
| 3 | 80.4% | 79.4% | 1.284× | 1.204× |
| 4 | 74.8% | 73.5% | 1.396× | 1.281× |

Four NHL boosters, as on J433D7LNP, lift the payout by about 40% and remove about a quarter of the ticket's win probability. At 92¢ that is roughly a fair trade (expected-value ratio 1.03 to 1.04 before fees). At 94¢ it is a losing trade (0.96).

---

## 7. Filter specification v1 [H, thresholds from M]

### 7.1 Feature definitions

| Field | Definition | Source | Known by |
|---|---|---|---|
| `sc10` | Mean of both teams' average game total (both sides' goals, including the overtime or shootout goal) over each team's last 10 games this season. Null if either team has fewer than 10 | NHL box scores | Morning |
| `scS` | Mean of both teams' `(season total goals in their games + 10 × league mean) / (games + 10)` | Box scores | Morning |
| `gq` | Sum over the two confirmed starters of `(GA_before + 600 × 0.1003) / (SA_before + 600)`, all earlier games in the goalie log | `goalie_features_cache` | Goalie confirmation |
| `gsax` | Sum over the two starters of prior-season `(xGoals − goals) / (unblocked shots + 4,200)`, all situations; 0 if no prior season | MoneyPuck season file | Goalie confirmation |
| `n1` | Count of starters who are their team's rolling No.1 (most starts in last 10) | Goalie log | Goalie confirmation |
| `early` | Either team has played fewer than 10 games this season | Schedule | Morning |
| `b2b_home`, `b2b_away`, `crew_idx` | Back-to-back flags and as-of crew index | Schedule, `research/context` | Logged only |
| `mkt_total`, `mkt_over_novig`, `p_alt_novig` | Sharp-book main total, de-vigged over probability, and the de-vigged NO probability at the rung from the alt ladder (Pinnacle first, else consensus) | Odds API live pulls | T−90 onward |
| `eh_xg_sum` | Sum of both teams' Evolving-Hockey xGF/60 + xGA/60 (CLA-049 §3.1 formulas), from a snapshot captured before the slate | Paid feed | Morning |

Cut points for the rest of 2026-27, from all games to Dec 22: `sc10` 5.95 / 6.45; `gq` 0.1970 / 0.2051; `gsax` 0.0000 / 0.0022. Refit each July from completed seasons only.

### 7.2 Gates, flags and tiers

**Hard gates (any failure = not emitted):**

| Code | Gate | Basis |
|---|---|---|
| H1 | Series `KXNHLTOTAL`, NO side, rung 9.5 or higher. Rung 8.5 and lower never | §3.1 |
| H2 | Pre-game: decision time at least 5 minutes before puck drop. Live markets belong to CLA-075 | CLA-073 §7.2 |
| H3 | Both starting goalies CONFIRMED and decision time not before T−90 (BP-85, unchanged) | Owner rule |
| H4 | Independence (§8.2) | §8.1 |
| H5 | Ask at or below the ceiling (9.5: 93¢, 10.5: 95¢, 11.5: 98¢), and side spread at most 4¢ | §6, BP-87 |
| H6 | Ask not below the floor (9.5: 88¢, 10.5: 91¢, 11.5: 95¢). A cheaper pre-game ask means the market sees a scoring game this model does not | [H] |
| H7 | Tier lower bound for the rung is at least 90% (§7.3) | Brief |
| H8 | Feature freshness: both teams' box scores present through their previous game; goalie log updated through yesterday | [H] |

**Red flags (demote):** R1 `sc10 ≥ 6.45`; R2 `gq ≥ 0.2051`; R3 `gsax < 0`; R4 `early`.

**Tiers:**
- **A (green):** no red flag, `sc10 < 5.95` and `gq < 0.1970`. Prefer the 10.5 rung when listed within 2¢ of 9.5.
- **ELIGIBLE:** at most one of R1 to R3, and not R4.
- **DEMOTED:** two or more of R1 to R3, or R4. Not emitted at 9.5 or 10.5. Emitted at 11.5 only. Otherwise take a different game.

**Logged, never a veto (tested and not supported):** back-to-back, rest, referee crew, backup label.

**Shadow, pending FBQ-797:** `mkt_total ≥ 7.0`, or `p_alt_novig` below 0.90, would demote; today they are logged with the candidate and do not change its tier.

### 7.3 Probability table

Walk-forward cell rates (§5.1) are shrunk halfway to the four-season base rate, because the flags were chosen after seeing pooled results and the current-season gap is small. Lower bounds are the unshrunk Wilson bounds of the measured cells.

| Tier | Rung | `p_cal` | Lower bound | Emitted |
|---|---|---|---|---|
| ELIGIBLE (and A) | 9.5 | 93.0% | 91.9% | Yes |
| ELIGIBLE (and A) | 10.5 | 95.8% | 94.8% | Yes |
| ELIGIBLE (and A) | 11.5 | 98.8% | 97.9% | Yes |
| DEMOTED | 9.5 | 91.7% | 88.1% | No |
| DEMOTED | 10.5 | 93.8% | 89.4% | No |
| DEMOTED | 11.5 | 98.0% | 95.4% | Yes |
| No features (fallback) | 9.5 / 10.5 / 11.5 | 92.6 / 95.2 / 98.5% | 91.8 / 94.5 / 98.1% | Only if H3 passes |

The engine never reports a number above these. A model output of 97% on a 9.5 leg is a bug.

### 7.4 Veto list

| Veto | Status |
|---|---|
| Rung 8.5 or lower as a booster | ENFORCE |
| Any in-play market | ENFORCE |
| Either goalie not CONFIRMED, or before T−90 | ENFORCE (existing) |
| Another leg from the same game on the ticket; two rungs of one game | ENFORCE |
| Ask above ceiling or below floor; spread above 4¢ | ENFORCE |
| Two or more of R1 to R3 at the 9.5 or 10.5 rung | ENFORCE as demotion (cost: about a third of games; never better than unflagged in either test season) |
| Either team inside its first 10 games, at the 9.5 rung | ENFORCE from October 2027 |
| Stale features | ENFORCE |
| Market total 7.0 or higher; alt-ladder NO probability under 90% | SHADOW |
| Evolving-Hockey xG sum in the slate's top five (the BP-88 rule) | SHADOW |
| Close moneyline (overtime and empty-net exposure) | SHADOW |
| Back-to-back, referee crew, backup label | NOT SUPPORTED: log only |

---

## 8. Independence and exposure [M for 8.1; H for the rest]

### 8.1 Evidence

| Bust event | Slates | Bust rate | Dispersion (1.0 = independent) | Slates with 2+ busts: observed / expected |
|---|---|---|---|---|
| Over 8.5 | 611 | 17.64% | 0.891 | 227 / 224.3 |
| Over 9.5 | 611 | 7.41% | 0.896 | 65 / 69.2 |
| Over 10.5 | 611 | 4.83% | 0.951 | 33 / 34.2 |

No same-night clustering. Probabilities of boosters from different games multiply.

### 8.2 Independence rules

1. One booster per game. Rungs of the same game are nested, never two of them.
2. The booster's game has **no other leg on the ticket**: no skater prop, goalie prop, moneyline, puck line, team total or period market from either team.
3. No two boosters on a ticket share a team (automatic on one slate; applies to multi-day tickets).
4. At most **4** NHL total boosters per ticket (block hit rate about 75%).
5. Across sports, each booster still needs its own game; the cross-sport count is CLA-087's.

### 8.3 Exposure caps across tickets (per slate)

One game's booster on five tickets is one bet: it kills all five together 7% of the time.

| Cap | Value | Reason |
|---|---|---|
| Per game, all rungs together | Tickets carrying that game's booster: at most **$15** of combined stake and at most **2 tickets** | One bust must not take out the day's ladder |
| Ladder tickets (100x / 250x / 500x / 1000x) | Each uses a different first-choice booster game while inventory allows; no game on more than 2 of the 4 | Same |
| Per slate | At most **4** distinct NHL booster games in use | With 4 games, at least one bust occurs 26% of nights |
| Per ticket | At most 4 NHL boosters; a ticket with stake above $10 takes at most 2 | Keeps the block above 85% on larger stakes |
| Capped rung | When a game's cap is reached, take the next-ranked **different game**. Never move down to that game's 8.5 rung. Moving up to its 10.5 or 11.5 rung does not create new room, because the cap is per game | Standing rule |

Reference: Blaine's slip staked $8.95; the ledger showed $394.48 cash that evening [R]. The dollar caps should be reviewed if the typical daily stake moves well away from about $50.

---

## 9. Daily candidate format [H]

### 9.1 File and timing

- Path: `research/live_snipe/boosters/nhl_total_candidates_<YYYY-MM-DD>.jsonl`, plus a markdown view of the same rows.
- Morning pass (10:00 AM PT): team features, provisional tier with the expected starters, status `PENDING_GOALIES`.
- Refresh every 15 minutes from T−120; a row becomes `READY` only inside T−90 with both goalies CONFIRMED and a live quote inside the ask band.
- Ranking: tier A first, then ELIGIBLE by `p_cal − ask` descending, then by lower ask.

### 9.2 Markdown view

| Rank | Game (PT start) | Rung | Ask | `p_cal` (LB) | Tier | Flags | Goalies | Form `sc10` | `gq` | Status | Cap room |
|---|---|---|---|---|---|---|---|---|---|---|---|

### 9.3 Worked example: the two 7:00 PM PT games on Blaine's slip, Dec 26

Inputs are stale by design of the files: team form and goalie logs end Dec 22. Each named goalie's quality value is the one on his latest row in that file (matched by NHL player id). `gsax` was not computed for this example.

| Game | Rung | Ask (5:00 PM) | Tier | Flags | Goalies at 6:08 PM (T−52) | `sc10` | `gq` | Status |
|---|---|---|---|---|---|---|---|---|
| UTA @ LA | 9.5 | 92¢ | ELIGIBLE on flags | R1 at the cut (6.45: UTA 5.7, LA 7.2) | Vejmelka UNCONFIRMED, Forsberg UNCONFIRMED | 6.45 | 0.200 | **BLOCKED (H3)** |
| VGK @ SJ | 9.5 | 92¢ | DEMOTED | R1 (6.70: VGK 6.2, SJ 7.2), R2 (0.2095) | Hill LIKELY, Nedeljkovic CONFIRMED | 6.70 | 0.2095 | **BLOCKED (H3) and DEMOTED** |

- The slip was placed at 4:53 PM PT, 127 minutes before these games, which is also before the BP-85 window opens.
- From the live tape at 6:53 PM PT [M]: PIT@CAR finished 8–2, a ten-goal game (it is not on the slip; it was one of the universe file's 94¢ examples). CBJ@WSH, which is on the slip, showed 5–3 (eight goals) and was not final on the latest row; the tape's period field for that game looked stale, so its true state is unknown. The other three slip games had no rows on the tape yet.
- One ten-goal game among 11 on a slate is ordinary: at 7.4% per game, at least one occurs on 57% of 11-game nights.

### 9.4 Record

```json
{"schema":"nhl_total_booster/1","slate_date":"2026-12-27","generated_pt":"2026-12-27T15:40:00-08:00",
 "game_id":"2026020612","away":"UTA","home":"LAK","start_utc":"2026-12-28T03:00:00Z","minutes_to_start":80,
 "ticker":"KXNHLTOTAL-26DEC27UTALA-10","side":"no","rung":9.5,
 "quote":{"ask":0.92,"bid":0.90,"spread":0.02,"quote_ts":"2026-12-27T15:39:41-08:00"},
 "goalies":{"away":{"name":"...","id":0,"status":"CONFIRMED","status_ts":"..."},"home":{"name":"...","id":0,"status":"CONFIRMED","status_ts":"..."}},
 "features":{"sc10":6.10,"scS":6.22,"gq":0.1992,"gsax":0.0011,"n1":2,"early":false,
             "b2b_home":false,"b2b_away":false,"crew_idx":null,
             "mkt_total":6.5,"mkt_over_novig":0.47,"p_alt_novig":null,"eh_xg_sum":null,
             "features_asof":"2026-12-26"},
 "flags":{"R1":false,"R2":false,"R3":false,"R4":false,"n_red":0},
 "tier":"ELIGIBLE","p_cal":0.930,"p_lb":0.919,"p_base":0.9259,"p_logit_shadow":0.934,
 "hit_minus_ask":0.010,"lambda":0.84,"payout_lift":1.087,
 "gates":{"H1":true,"H2":true,"H3":true,"H4":null,"H5":true,"H6":true,"H7":true,"H8":true},
 "status":"READY","veto_reasons":[],
 "exposure":{"game_stake_used_usd":0.00,"game_stake_cap_usd":15.00,"tickets_used":0,"tickets_cap":2},
 "spec_version":"cla084-v1"}
```

`H4` is null in the candidate file because independence depends on the ticket; the builder sets it when it picks legs.

---

## 10. Shadow output schema [H]

One row per game per rung per refresh, appended to `research/live_snipe/boosters/shadow/nhl_total_shadow.jsonl`. Every game on the slate is logged, including vetoed and demoted games, so the vetoes themselves can be graded.

| Field | Type | Note |
|---|---|---|
| `slate_date`, `game_id`, `away`, `home`, `start_utc` | string | |
| `rung` | number | 9.5, 10.5, 11.5 (8.5 logged for reference, never emitted) |
| `obs_ts`, `minutes_to_start` | string, number | Every refresh; the grader uses the last row before T−5 and the first READY row |
| `ask`, `bid`, `spread` | number or null | Kalshi NO side |
| `goalie_away_status`, `goalie_home_status`, `goalie_away_id`, `goalie_home_id` | string, int | |
| `sc10`, `scS`, `gq`, `gsax`, `n1`, `early` | number, bool | §7.1 |
| `b2b_home`, `b2b_away`, `crew_idx`, `crew_names` | bool, number, string | Logged only |
| `mkt_total`, `mkt_over_novig`, `p_alt_novig`, `alt_book` | number, string | Shadow veto inputs |
| `ml_fav_novig` | number | Close-game shadow feature |
| `eh_xg_sum`, `eh_snapshot_ts` | number, string | Snapshot must predate the slate |
| `R1`..`R4`, `n_red`, `tier` | bool, int, string | |
| `p_cal`, `p_lb`, `p_logit_shadow` | number | |
| `status`, `veto_reasons` | string, list | |
| `features_asof`, `spec_version` | string | |
| Graded later: `final_total`, `reg_total`, `went_ot`, `en_goals`, `hit`, `bust_needed_en` | number, bool | From the box score and play-by-play |
| Graded later: `starter_away_id_actual`, `starter_home_id_actual` | int | Checks the confirmation |

Nightly grader output: hit rate by tier and rung; Brier and log loss of `p_cal`, of `ask`, of `p_alt_novig` and of `p_logit_shadow`; calibration by tier; hit rate of each shadow veto's flagged group against its unflagged group.

---

## 11. Promotion criteria [H; pass probabilities M]

Unit: one game (the first READY row). About 7.4 games are played per slate and about two-thirds are unflagged, so expect up to 5 eligible games a night before the goalie and price gates, and 300 graded games by about early March 2027.

**Certify the ELIGIBLE 9.5 tier as "92% or better":** 300 graded eligible games with at least 276 hits.

| True hit rate | 88% | 90% | 91.5% | 92.6% | 93.5% | 95% |
|---|---|---|---|---|---|---|
| Chance of passing (300, 276+) | 2% | 14% | 43% | 70% | 88% | 99% |
| Chance of passing a stricter 400, 370+ | 0% | 5% | 27% | 58% | 82% | 99% |

**Calibration condition:** realised hit rate within 2.5 points of the mean `p_cal` for the tier, and the Brier score of `p_cal` no worse than the Brier score of the ask on the same games.

**Kill switch:** suspend the 9.5 rung if the first 150 eligible games have 133 or fewer hits (or the first 100 have 88 or fewer).

| True hit rate | 88% | 90% | 92.6% | 93.5% |
|---|---|---|---|---|
| Chance the 150-game kill fires | 64% | 33% | 5% | 2% |
| Chance the 100-game kill fires | 55% | 30% | 7% | 3% |

**Promote a shadow veto to ENFORCE** (market total, alt-ladder probability, xG sum, close moneyline): at least 150 flagged and 300 unflagged graded games, flagged hit rate at least 2 points lower, the same sign in each calendar month with 40 or more flagged games, and, where FBQ-797 has delivered, the same sign conditional on the alt price.

**Retire the red-flag demotion** if, after 300 eligible and 150 demoted graded games, the demoted 9.5 hit rate is not below the eligible one.

**Refit** cut points and the tier table each July from completed seasons; never mid-season.

---

## 12. Prototype [H; not executed in this runner]

Saved as `CLA-084_scripts/nhl_no_over_booster_proto.py`. Pure functions, no network, no database, no order code.

```python
CUTS = {"sc10_hi": 6.45, "sc10_lo": 5.95, "gq_hi": 0.2051, "gq_lo": 0.1970, "gsax_lo": 0.0}
LG_GA_PER_SHOT = 0.1003
P_CAL = {("ELIGIBLE", 9.5): 0.930, ("ELIGIBLE", 10.5): 0.958, ("ELIGIBLE", 11.5): 0.988,
         ("DEMOTED", 9.5): 0.917, ("DEMOTED", 10.5): 0.938, ("DEMOTED", 11.5): 0.980}
P_LB = {("ELIGIBLE", 9.5): 0.919, ("ELIGIBLE", 10.5): 0.948, ("ELIGIBLE", 11.5): 0.979,
        ("DEMOTED", 9.5): 0.881, ("DEMOTED", 10.5): 0.894, ("DEMOTED", 11.5): 0.954}
ASK_MAX = {9.5: 0.93, 10.5: 0.95, 11.5: 0.98}
ASK_MIN = {9.5: 0.88, 10.5: 0.91, 11.5: 0.95}

def team_last10(totals):            # totals: this season's earlier game totals, oldest first
    return sum(totals[-10:]) / 10.0 if len(totals) >= 10 else None

def goalie_q(ga_before, sa_before):
    return (ga_before + 600 * LG_GA_PER_SHOT) / (sa_before + 600)

def gsax_prior(xg, goals, unblocked):   # prior-season row or None
    return 0.0 if xg is None else (xg - goals) / (unblocked + 4200.0)

def flags(sc10, gq, gsax, early):
    r1 = sc10 is not None and sc10 >= CUTS["sc10_hi"]
    r2 = gq is not None and gq >= CUTS["gq_hi"]
    r3 = gsax is not None and gsax < CUTS["gsax_lo"]
    return {"R1": r1, "R2": r2, "R3": r3, "R4": bool(early), "n_red": int(r1) + int(r2) + int(r3)}

def tier(f, sc10, gq):
    if f["R4"] or f["n_red"] >= 2:
        return "DEMOTED"
    if f["n_red"] == 0 and sc10 is not None and sc10 < CUTS["sc10_lo"] and gq is not None and gq < CUTS["gq_lo"]:
        return "A"
    return "ELIGIBLE"

def evaluate(game, quote, rung, minutes_to_start, fresh):
    reasons = []
    if rung not in ASK_MAX:
        reasons.append("H1_rung_below_9.5")
    if minutes_to_start < 5:
        reasons.append("H2_not_pregame")
    if not (game["away_status"] == "CONFIRMED" and game["home_status"] == "CONFIRMED") or minutes_to_start > 90:
        reasons.append("H3_goalies_bp85")
    if not fresh:
        reasons.append("H8_stale_features")
    f = flags(game["sc10"], game["gq"], game["gsax"], game["early"])
    t = tier(f, game["sc10"], game["gq"])
    key = ("DEMOTED" if t == "DEMOTED" else "ELIGIBLE", rung)
    p, lb = P_CAL.get(key), P_LB.get(key)
    if lb is None or lb < 0.90:
        reasons.append("H7_lower_bound_below_90")
    ask, bid = quote.get("ask"), quote.get("bid")
    if ask is None or rung not in ASK_MAX:
        reasons.append("H5_no_quote")
    else:
        if ask > ASK_MAX[rung] or (bid is not None and ask - bid > 0.04):
            reasons.append("H5_ask_or_spread")
        if ask < ASK_MIN[rung]:
            reasons.append("H6_market_disagrees")
    return {"tier": t, "flags": f, "p_cal": p, "p_lb": lb, "status": "READY" if not reasons else "BLOCKED",
            "veto_reasons": reasons, "hit_minus_ask": None if (p is None or ask is None) else round(p - ask, 4)}

def pick_for_ticket(cands, ticket_games, exposure, stake_usd, max_legs=4):
    """cands: READY rows sorted by rank. exposure: {game_id: {"stake": usd, "tickets": n}}."""
    out, used = [], set(ticket_games)
    limit = 2 if stake_usd > 10 else max_legs
    for c in cands:
        g = c["game_id"]
        e = exposure.get(g, {"stake": 0.0, "tickets": 0})
        if g in used or e["tickets"] >= 2 or e["stake"] + stake_usd > 15.0:
            continue                      # capped: move to a different game, never a lower rung
        out.append(c); used.add(g)
        if len(out) >= limit:
            break
    return out
```

---

## 13. What this means for the existing BP-88 builder [M against R]

`research/live_snipe/tail_total_boosters.py` (1,281 lines at commit e5fe9f6c9, unchanged in the working tree during this session; read only). Findings for the owner and the Bet Placer; nothing was edited.

| BP-88 NHL rule (line) | Finding here | Suggested change |
|---|---|---|
| Rung 9.5 or higher (35) | Supported: 8.5 is an 82% leg | Keep |
| Consensus total at most 6.0 (36) | Not validated: on 139 lined games the 5.5 group hit 86.8% and the 6.5 group 91.1% | Move to shadow until the alt-ladder test (§14) |
| Minimum model probability 0.80, minimum side ask 0.85 (44–45) | Too loose for a "90%+" booster | Use the §7.3 table and the §7.2 ask band |
| Dual-backup veto (792) | 91.1% against 93.0%, −2.0 ± 1.5 | Replace with the goalie-quality flag R2 |
| High-penalty crew veto (40–42, 931) | 92.6 / 93.1 / 92.7 by tercile on 3,042 games | Remove as a veto; keep logging |
| xG top-five veto (39) | Untestable; goals-based form gives z = 2.6 | Shadow; add R1 |
| No back-to-back rule | Correct | None |
| No per-game cap across tickets | Missing | Add §8.3 |

---

## 14. Follow-up jobs

FBQ-797 (queued) owns the price test. This spec needs four tables from it, all walk-forward by season:

1. De-vigged sharp alt-ladder NO probability at 9.5, 10.5 and 11.5 against outcomes, in bins of 88–90, 90–92, 92–94, 94–96 and 96+. This decides whether `p_alt_novig` replaces the §7.3 table.
2. Hit rate at each rung by main closing total (5.5, 6.0, 6.5, 7.0+) on all lined games since 2023-24. This settles the BP-88 total rule and the §4.6 anomaly.
3. R1, R2, R3 and the two-or-more rule **conditional on the alt price** (flagged minus unflagged inside each price bin). If the gaps vanish, the flags only repeat the market and the demotion can be dropped wherever a sharp alt price exists.
4. Empty-net and overtime bust shares by closing moneyline band, to test the close-game shadow feature.

Also: a daily Evolving-Hockey capture so `eh_xg_sum` builds an as-of history (CLA-049 ticket list), and the 2026-27 referee file refreshed past Oct 20 scores (its 2026 rows stop carrying scores there).

---

## 15. Caveats

1. **No market-conditional test.** Every bucket here is unconditional. The market may already price form and goalie quality, in which case the flags pick games whose asks are also lower.
2. **Small effects, many looks.** The strongest results are z = 2.6 to 3.0 across roughly 36 comparisons, and the current season shows the weakest gaps. The tier table is shrunk halfway for this reason.
3. **Tier probabilities** come from the same test seasons that ranked the flags. Cut points were out of sample; the choice of which flags to combine was not.
4. **Current-season sample.** 2026-27 has 600 games to Dec 22; games of Dec 23 to 26 are not in the files.
5. **Goalie feature timing.** The backtest uses the actual starter. A wrong confirmation would feed the wrong goalie; CLA-060 found 40 of 40 Confirmed statuses correct on five slates.
6. **Kalshi price evidence is thin:** 13 placed NO Over 9.5 legs and 15 settled contracts. The 92¢ figure is a three-game observation from one night.
7. **DraftKings totals** come from ESPN fields with no capture time.
8. **Rung availability.** FBQ-797's brief says December ladders list rungs up to 9.5 [R]; the settled set does contain `-11` and `-14` tickers [M], possibly added in play. The 10.5 and 11.5 rows of this spec apply only when those rungs are listed pre-game.
9. **Prototype code was not run.** `jq` programs behind every [M] number are in `CLA-084_scripts/README.md`.

---

## Appendix: files in `CLA-084_scripts/`

| File | Rows | Content |
|---|---|---|
| `g_hist.jsonl` | 3,935 | Exact game table 2023-24 to 2025-26 |
| `g_2026.jsonl` | 600 | Exact 2026-27 game table with empty-net and regulation goal counts |
| `mp_goalies.jsonl` | 299 | MoneyPuck all-situation goalie seasons |
| `feat.jsonl` | 4,535 | One row per game with as-of features |
| `wf_lr.jsonl` | 6 weight rows + 5,220 prediction rows | Walk-forward logistic output |
| `nhl_no_over_booster_proto.py` | | §12 prototype, not executed |
| `README.md` | | Programs and field notes |
