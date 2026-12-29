# CLA-523: Cross-sport transfer of PP1 time-on-ice share (catalog NHL-04)

Worker 6, Claude Architect parallel worker. Written December 28, 2026, 00:33–01:15 PT.

This brief is research, spec and prototype only. It places no bets, sends no RFQs, edits no production code and touches no SQLite database. Every graded row is dated December 26, 2026 or earlier, so the December 27+ holdout stays sealed. All computation was done in inline jq, because `python3` needs approval in this runner. The scripts, extracts and programs are in `research/claude_architect/reports/CLA-523_scripts/` (see its `README.md`).

---

## 0. Verdict

| Sport | Analog of "PP1 time-on-ice share" | Data on the box | Tested here? | Result | Status |
|---|---|---|---|---|---|
| **NHL** (source) | PP share. **New here:** the mirror, PK1 (penalty-kill) share | ESPN per-skater PP, SH and EV seconds for 317 games | Six earlier briefs (CLA-152, 242, 337, 338, 340, 431) plus a **new PK-mirror test** | PP share is real (r 0.88 game to game) but **already priced** by the Kalshi mid. The **same-unit dependence** rule holds (phi 0.18; NO pairs miss together 1.58× as often as independence implies). **PK mirror is null:** PK-only skaters' points NO legs at 85c+ hit 91.1% against a 91.5% mid (79 legs), and the production pmf is calibrated on them (1+ point: 26.3% realised, 25.8% predicted, 1,399 skater-games) | Keep the CLA-337 exposure rule. **No leg-probability use.** PK share retired |
| **NBA** | **Closing-lineup share**: the share of the team's competitive (non-garbage) fourth-quarter seconds a player is on the floor, and its **tilt** against overall floor share | CLA-117 lineup stints, 344 games; 13,591 graded Kalshi NBA legs, Dec 3–25 | **Yes, new** | Persists weakly (r 0.43 vs 0.88 for NHL PP share; tilt r 0.25). **No minutes mechanism**: tilt does not predict tonight's minutes, even in close games (r −0.04). Eight walk-forward offset fits against the mid: best z 2.32, walk-forward Brier change −0.0001 at most. **No teammate dependence** for closer pairs (r −0.01 NO, +0.02 YES). Dabble null | **Null. Do not add.** One shadow note on Protected legs below 96c, which the existing 96c rule already blocks |
| **NCAAB** | Closing-lineup share (as in NBA); team-level closing concentration | ESPN play-by-play with substitutions, 2,757 games; no Kalshi NCAAB player props; NCAAB excluded from live tickets | No (spec only) | Not built. The NBA null and NCAAB's exclusion from live tickets make it low value | **Low priority**; spec in §6 |
| **NFL** | State-conditional snap share: red-zone (done in CLA-505), two-minute or hurry-up, third down / passing down | `snap_counts_*.csv` (overall share only); play-by-play gz unreadable here | No (cites CLA-505) | Red-zone share was null in four briefs; overall opportunity share subsumes it | **Spec only**; third-down RB share is the one untested variant |
| **NCAAF** | Red-zone / short-yardage carry share | Box only; Kalshi has no NCAAF player-prop series | No | Not testable for legs | **Dead end for legs** |
| **MLB** | High-leverage relief share (closer/setup innings share), and lineup-slot PA share | `research/mlb_specialist/data/box_bat` is empty; off-season | No | Not testable now | **Spec only** for 2027 (outs, K, hits and total-bases floors) |

**Bottom line.** The PP1 idea means a scarce, high-leverage deployment state that a model built on overall usage could misprice. It does not transfer as a leg-probability edge in any sport where it can be measured. In NHL the Kalshi mid already prices PP share. NBA's nearest analog, closing-lineup share, is too unstable to carry information (r 0.43) and does not move minutes or leg outcomes. The NHL mirror, penalty-kill share, is priced by both the mid and the production model.

The one part of NHL-04 that holds up is **dependence**: players who share the same PP unit move together. That does **not** transfer to NBA closers (residual correlation about 0). So NHL same-unit exposure grouping should stay sport-specific and should not be copied to NBA "closing five" groupings.

**Multiple-testing ledger: 69 selection tests in this brief** (§10), plus 23 labelled mechanism diagnostics. **Promotions: 0.**

---

## 1. Mechanism being transferred

In NHL, PP1 time-on-ice share is

`PPS_i = (seconds skater i is on ice at 5v4 or 5v3 for his team) / (team power-play seconds)`.

The catalog idea (NHL-04) runs as follows. Power play is a small share of game time but a large share of scoring. First-unit membership is a coach's decision that is sticky, and in NHL it is very sticky. A points or shots model built on total TOI or season rates might under-rate PP1 skaters on YES floors and over-rate them on NO ceilings.

Stated generally:

> **State-conditional deployment hypothesis.** For player *i* on team *k*, let `Z_i` be his share of the team's seconds in a scarce, high-leverage state (power play, close-game crunch time, red zone, save situation). Let `S_i` be his share of all team seconds. The **tilt** `Z_i − S_i` measures how much the coach privileges him beyond his overall role. The hypothesis is that as-of `Z_i` and tilt predict tonight's stat floor and ceiling outcomes beyond overall usage and beyond the Kalshi mid.

For each sport:

| Sport | Scarce state | `Z_i` (state share) | `S_i` (overall share) | Mirror / inverse (EE² axis 3) |
|---|---|---|---|---|
| NHL | Man advantage | PP seconds / team PP seconds | TOI / game seconds | **PK share**: SH seconds / (team SH seconds / 4) |
| NBA | Competitive fourth quarter (closing lineup) | (Q4 seconds − garbage seconds) / (720 − team garbage seconds) | floor seconds / game seconds | Garbage-time share (CLA-117: null) |
| NCAAB | Last 8:00 of the second half within 10 points | same construction | same | Bench-heavy blowout share (CLA-160/161: null) |
| NFL | Red zone; two-minute drill; third down | state snaps with *i* / team state snaps | offensive snap share | Early-down-only role (RB1 who leaves on 3rd down) |
| NCAAF | Red zone / short yardage | carries inside the 10 / team carries inside the 10 | carry share | n/a |
| MLB | Leverage index ≥ 1.5 innings; lineup slots 1–4 | high-LI innings / team high-LI innings; PA share by slot | innings share; PA share | Low-leverage mop-up share |

Why it should transfer: in every sport a coach rations a scarce, high-value state, and the people he picks are a persistent signal of trust.

Why it might not: (a) in NHL the state share is a stable label (r 0.88), whereas in basketball close-game rotation shifts with fouls, matchups and score, so the label may be noise; (b) markets price players off realised per-game outputs, which already contain the state-share effect; (c) any effect is volume, and volume is the most-priced part of a prop.

---

## 2. Data used (all read-only, all dated Dec 26 or earlier)

| Source (existing extract) | Rows used | Dates | Use |
|---|---|---|---|
| `CLA-117_scripts/stints.jsonl` (lineup stints from ESPN play-by-play) | 7,605 NBA player-games, 344 games | Oct 20 – Dec 25 PT | Closing share, overall share; within 1 minute of the box on 99.5% |
| `CLA-346_scripts/legs346.jsonl` | 13,591 NBA Kalshi legs (13,215 panel; 376 Protected YES) | Dec 3 – 25 (Protected Dec 21 – 25) | Leg outcomes, ask, bid |
| `CLA-161_scripts/dabble_nba161.jsonl` | 476 graded Dabble NBA legs (352 with features) | Oct 21 – Dec | Dabble accuracy |
| `CLA-152_scripts/espn_games_grading.jsonl` | 11,412 NHL skater-games, 317 games | Oct 28 – Dec 26 | PP and SH seconds |
| `CLA-242_scripts/shadow_legs_all.jsonl` | 2,871 graded NHL points, goals and assists legs (Dec 27 rows dropped) | Dec 1 – 26 | Kalshi NHL leg outcomes |
| `CLA-152_scripts/prodj.jsonl` | 10,708 production NHL shots and points pmfs | Oct 28 – Dec 17 | Production baseline |

**Leakage control.** Every feature is built from games whose Pacific slate date is strictly earlier than the leg's slate date, using a last-10 window that needs at least 5 games with a defined share. Tercile cut points were fixed on pre-panel rows only (`sd < 2026-12-03`, n 2,254). The walk-forward fits train on dates before D and score D, starting at the ninth date.

**Known gaps.** The ESPN NBA summary folder holds 344 of about 457 games, so as-of windows skip missing games. ESPN NHL summaries are missing for Dec 12–15 and Dec 18–22. Kalshi has no NHL `*PROT` series, so every NHL YES player prop is blocked by the Protected Picks standing order.

---

## 3. Results by sport

### 3.1 NHL (source sport): what six earlier briefs established

These results come from the earlier reports and memory notes. They were not re-run here.

- **The label is real.** The prior 10-game PP share predicts tonight's at r 0.88, and the PP1 label is right 89% of the time (CLA-152/242). A first-unit skater records 1+ point in 55.1% of games against 23.9% for skaters off the power play (CLA-337).
- **It is priced.** The slope of NO-leg hit on PP share against the Kalshi mid is +0.06 ± 0.30. No walk-forward class, band or role-change offset beats the mid or the production model on Brier (CLA-152, 242, 337, 338). Only an own-rate ladder with no PP term runs 2–6 points high at 90%+ for PP skaters, which is a model-construction trap, not a market edge.
- **Dependence holds.** First-unit mates' 2+ point games co-occur at phi 0.18 (6.57% against 3.73% under independence). Same-unit Kalshi NO pairs both miss 1.58× as often as the mids imply. Same-side pairs hit together more than the product; opposite-side pairs hit together less (CLA-338: YES 1+ with NO 2+ at 0.936 ± 0.009 of the product). Exposure rule `cla337.v1`: one NHL player-points NO per parlay, and the team-date is one exposure group.
- **Tail totals.** Expected PP seconds correlate 0.07 with realised PP seconds, and expected PP goals do not move 10+ goal games (CLA-152, 340). PP share therefore gives no tail-total booster.
- **Post-mortem.** PP1 NO misses are team 4+ goal nights (79% of misses against 34% of hits). Tickets lose on leg count, not on PP share (CLA-431).

### 3.2 NHL mirror (new): penalty-kill share

The mirror hypothesis: a skater who eats PK minutes (PK1) logs heavy TOI that produces almost no offence. A model or market anchored on TOI would therefore over-rate PK-only skaters' YES floors and under-rate their NO ceilings.

Features: `pk10` is the last-10 mean of `sh / (team Σsh / 4)`, and `pp10` is the same for PP with 5 skaters. Classes were pre-set before looking: **PK-only** (`pk10 ≥ 0.40`, `pp10 < 0.25`), **PK+PP** (two-way), **PP-only**, **neither**. PK-only skaters average 19.0 TOI minutes and 0.39 points a game; 117 of their 225 real legs are on defencemen (76 players).

**Kalshi points NO legs against the mid** (tracked Dec 3–21 plus the Dec 26 forward panel; one leg per player-game in almost every cell):

| Region | Class | n | Hit % | Mid % | z |
|---|---|---|---|---|---|
| 85c+ | PK-only | 79 | 91.1 | 91.5 | −0.11 |
| 85c+ | PK+PP | 144 | 88.9 | 89.2 | −0.11 |
| 85c+ | PP-only | 592 | 89.0 | 89.4 | −0.27 |
| 85c+ | neither | 149 | 95.3 | 91.1 | +1.82 |
| under 85c | PK-only | 89 | 68.5 | 71.5 | −0.63 |
| under 85c | PK+PP | 138 | 79.7 | 77.9 | +0.52 |
| under 85c | PP-only | 762 | 77.8 | 76.1 | +1.10 |
| under 85c | neither | 112 | 74.1 | 70.6 | +0.82 |

**Placed NO legs against the ask** (Dec 1–22): every cell with 8 or more legs is within |z| 1.4. Goals NO on PK-only skaters went 92.5% against 91.1 (40 legs). Points NO on PK-only went 81.3% against 84.3 (16). Assists NO on PK+PP went 75.0% against 89.6 (8), which is consistent with CLA-337's assists-NO-on-PP1 shadow veto and is not a new finding.

**Production pmf** (10,708 skater-games, 33 dates; realised against predicted):

| Class | n (players) | 1+ pt hit / p | 2+ SOG hit / p | 3+ SOG hit / p | Points mean real / exp | SOG mean real / exp |
|---|---|---|---|---|---|---|
| PK-only | 1,399 (157) | 26.3 / 25.8 | 34.2 / 32.5 | 13.7 / 12.7 | 0.307 / 0.302 | 1.23 / 1.18 |
| PK+PP | 514 (73) | **51.2 / 45.3** | 58.2 / 53.0 | 28.4 / 28.9 | **0.714 / 0.618** | 1.91 / 1.86 |
| PP-only | 2,735 (278) | 49.5 / 46.6 | 59.4 / 56.9 | 34.6 / 33.2 | 0.713 / 0.653 | 2.07 / 2.05 |
| neither | 2,466 (331) | 25.1 / 23.8 | 29.6 / 29.6 | 12.3 / 11.3 | 0.291 / 0.278 | 1.12 / 1.10 |

How I read this:

1. **The mirror is null.** The production pmf is calibrated on PK-only skaters (+0.5 points on 1+ point), and the mid is calibrated on their legs (−0.4). PK minutes do not fool either baseline, because both price points per game, not TOI.
2. **A production-model note, not a leg edge.** The production pmf under-forecasts *two-way* (PK+PP) skaters' 1+ point by 5.9 points (z ≈ +2.7 unclustered, 73 players), against 2.9 for PP-only. These are the top-minute stars. The Kalshi mid on the same class is exact (88.9 against 89.2 at 85c+). This repeats CLA-152's finding that the production model under-weights PP role a little. It matters only if the production probability, not the mid, ever feeds a gate. Under the current `min(model, mid)` anchor the shortfall is already conservative for NO legs.
3. **NHL YES floors cannot be used anyway:** there is no `*PROT` NHL series.

### 3.3 NBA (new): closing-lineup share

Definitions:

- Closing share `cs = (Q4 seconds − garbage seconds) / (720 − team garbage seconds)` for one game. It is null when fewer than 120 competitive Q4 seconds remain. Garbage time follows CLA-117's rule: fourth quarter, margin 25, 20 or 10 by clock, two or fewer starters on the floor, and it never ends.
- `cs10` is the last-10 mean (5+ defined games needed). `os10` is the last-10 mean of on-floor seconds over game seconds. `tilt = cs10 − os10`.
- The universe is players with `mn10 ≥ 15` minutes. Mean `cs` is 0.548 and SD(tilt) is 0.112. Pre-panel tercile cuts are tilt −0.033 / +0.059 and `cs10` 0.468 / 0.632.

**Persistence and mechanism** (3,801 player-games, 324 players, Oct 30 – Dec 25):

| Quantity | r |
|---|---|
| `cs10` → tonight's `cs` | **0.425** (last 3: 0.390) |
| `os10` → tonight's `os` | 0.712 |
| tilt → tonight's tilt | 0.253 |
| tilt → tonight's minutes minus `mn10`, all games | −0.019 |
| same, close games (\|final margin\| ≤ 8, n 1,743) | −0.036 |
| same, blowouts (\|margin\| ≥ 15, n 965) | −0.016 |

Closing share is less than half as persistent as NHL PP share (0.43 against 0.88) and less persistent than plain minutes share (0.71). Being a "closer" earns no extra minutes in tonight's close game once last-10 minutes are known. The volume channel that makes PP1 matter in hockey does not exist here.

**Kalshi legs against the mid by tilt tercile** (z unclustered; ladders put several legs on one player-game, so the true z is smaller):

| Leg set | n | T1 (low tilt) hit / mid | T2 | T3 (closer) | All z |
|---|---|---|---|---|---|
| NO, 85c+ | 3,997 | 91.9 / 90.9 (z 1.14) | 91.1 / 91.0 (0.14) | 91.5 / 90.9 (0.89) | 1.26 |
| NO, under 85c | 4,114 | 76.8 / 75.1 (1.46) | 73.4 / 74.7 (−1.04) | 74.1 / 75.2 (−1.05) | −0.42 |
| YES, 85c+ | 1,716 | 89.5 / 89.8 (−0.24) | 92.6 / 89.7 (2.13) | 91.3 / 89.6 (1.42) | 1.95 |
| YES, under 85c | 2,810 | 73.8 / 75.3 (−1.03) | 77.9 / 75.9 (1.37) | 75.8 / 75.9 (−0.10) | 0.13 |
| Protected YES, 85c+ (vs ask) | 279 | **81.5 / 92.0 (−3.75)** | 90.6 / 91.2 (−0.19) | 85.3 / 90.5 (−1.82) | −3.30 |
| Protected YES, under 85c (vs ask) | 75 | 80.0 / 80.5 | 58.8 / 77.7 | 84.8 / 82.0 | −0.70 |

None of the panel rows is monotone in tilt.

**Walk-forward offset logistic** (`logit P = logit(mid) + a + b·x`, date-clustered SE, 17 dates; walk-forward from date 9):

| Side | Region | Feature | n | b ± se | z | WF n | Brier mid | Brier WF |
|---|---|---|---|---|---|---|---|---|
| YES | 85c+ | tilt | 1,716 | +0.140 ± 0.084 | 1.66 | 1,189 | 0.0813 | 0.0813 |
| YES | 85c+ | cs10 | 1,716 | +0.090 ± 0.081 | 1.11 | 1,189 | 0.0813 | 0.0816 |
| YES | under 85c | tilt | 2,810 | +0.091 ± 0.039 | **2.32** | 1,898 | 0.1826 | 0.1825 |
| YES | under 85c | cs10 | 2,810 | +0.009 ± 0.039 | 0.22 | 1,898 | 0.1826 | 0.1828 |
| NO | 85c+ | tilt | 3,997 | +0.013 ± 0.082 | 0.16 | 2,734 | 0.0771 | 0.0773 |
| NO | 85c+ | cs10 | 3,997 | +0.022 ± 0.043 | 0.52 | 2,734 | 0.0771 | 0.0772 |
| NO | under 85c | tilt | 4,114 | −0.049 ± 0.041 | −1.20 | 2,769 | 0.1816 | 0.1818 |
| NO | under 85c | cs10 | 4,114 | −0.027 ± 0.022 | −1.23 | 2,769 | 0.1816 | 0.1818 |

The signs are consistent (a closer goes over a little more often: + on YES, − on NO). But the best fit gains 0.0001 Brier on one leg set and loses on the other seven, and z 2.32 is far below the 69-test bar (§10).

**Protected drill (post-hoc, so it does not count as evidence).** The low-tilt Protected result sits almost entirely inside the band the standing rules already block:

| Ask band | T1 legs (player-games) hit / ask | T2 | T3 |
|---|---|---|---|
| 85–96c | 75 (56): **77.3 / 90.7** | 74 (47): 89.2 / 90.2 | 93 (63): 83.9 / 89.9 |
| 96c+ | 17: 100 / 97.7 | 11: 100 / 97.5 | 9: 100 / 97.4 |

By date the T1 85c+ cell runs: Dec 21 75.0% (32 legs), Dec 22 100% (4), Dec 23 81.8% (44), Dec 25 91.7% (12). Points is the worst market at 66.7% (18), then assists 77.8% (18) and rebounds 87.5% (56).

This is the known "Protected YES below 96c fails" pattern (CLA-276/296: −6 points). All three terciles fail in the 85–96c band, T2 least. Every 96c+ Protected leg hit. **Nothing new survives the 96c rule.** I log it as a shadow tag only (`PROT_LOW_CLOSER_SUB96`) so that, if the 96c floor is ever relaxed, the tag shows whether low-tilt players should keep the stricter floor.

### 3.4 NBA foresight check (realised margin; mechanism only, not a selector)

If closers matter, the effect should show up in games that really were close. It does not:

| Side, game type | T1 hit / mid | T2 | T3 |
|---|---|---|---|
| YES, close (\|margin\| ≤ 6) | 85.1 / 80.8 | 80.0 / 80.5 | 83.7 / 81.2 |
| YES, blowout (≥ 15) | 75.9 / 81.2 | 80.2 / 81.5 | 76.7 / 81.3 |
| NO, close | 84.2 / 83.2 | 80.1 / 83.0 | 82.0 / 83.4 |
| NO, blowout | 84.7 / 82.7 | 84.6 / 82.2 | 86.8 / 83.4 |

Blowouts hurt YES legs and help NO legs in every tercile (the known garbage-time effect, CLA-117). In close games, low-tilt players' YES legs did *better* than closers'. There is no closer channel to exploit, even with perfect knowledge of the script.

### 3.5 NBA same-team dependence (the part that held up in NHL)

Panel legs at 80c+, one leg per player, side and date. Correlation of residuals (`y − mid`) for same-team, same-side pairs:

| Side | Pair type (closer = `cs10 ≥ 0.632`) | Pairs | r | Both missed / expected |
|---|---|---|---|---|
| NO | closer + closer | 605 | −0.012 | 1 / 2.2 |
| NO | mixed | 1,530 | −0.008 | 5 / 5.9 |
| NO | neither | 1,036 | +0.038 | 6 / 4.3 |
| YES | closer + closer | 547 | +0.017 | 6 / 5.3 |
| YES | mixed | 1,146 | −0.002 | 11 / 12.4 |
| YES | neither | 664 | −0.019 | 6 / 8.3 |

NBA "closing five" mates are independent at the mid. This matches CLA-346, where teammates' 85c+ legs were independent. **Do not port the NHL same-unit exposure group to NBA closers.** The NBA exposure risk is the game script (blowout), and that is already covered by the spread and game caps.

### 3.6 NBA Dabble (352 graded legs with features, against Dabble fair `pf`)

| Side | T1 | T2 | T3 |
|---|---|---|---|
| less | 62.7 / 65.8 (75 legs, z −0.59) | 64.0 / 67.4 (100, −0.76) | 68.9 / 66.7 (103, +0.51) |
| more | 67.9 / 56.5 (28, +1.22) | 54.5 / 59.4 (22, −0.47) | 66.7 / 56.7 (24, +0.99) |

Null. Every cell is far below the 90% per-leg accuracy a 16-leg Dabble slip needs, and closing share does not lift any of them.

### 3.7 NCAAB (spec only)

- **Analog:** closing share over the last 8:00 of the second half (and overtime) while the margin is 10 or less. The tilt is defined the same way as in NBA.
- **Data:** `data/cbb/summaries/*.json` hold ESPN play-by-play with substitutions for 2,757 games. CLA-069's `pbp_game_2027.jsonl` has player minutes but no per-half state, so a stint rebuild like CLA-117's is needed. It is roughly one background `cat … | jq -c` pass of under two minutes.
- **Expected effect on leg hit probability:** none for player legs, because Kalshi lists no NCAAB player props and NCAAB is excluded from live tickets. At team level, a team whose closing minutes are concentrated in 2–3 high-FT-rate guards may produce more late intentional-foul points. That would be a tail-total over channel, already partly covered by CLA-344's whistle tail lead (z 2.4) and CLA-518's FT-drawing work.
- **Why low priority:** the NBA mechanism failed (§3.3–3.4); college rotations are noisier still (CLA-161: bench-minute persistence r 0.12); and nothing can be bet live.

### 3.8 NFL (spec; cites CLA-505)

- **Analogs:** red-zone snap share (null in CLA-134, 224, 319, 413 and 505); **two-minute / hurry-up snap share**; **third-down snap share for RBs** (the "passing-down back" is the cleanest PP1-like rationed role in football).
- **Data:** `data/raw/nfl_v2/snap_counts_20xx.csv` gives overall offensive snap share only. The situational splits need `play_by_play_*.csv.gz` (unreadable here: `zgrep`/`gunzip` denied) or FTN participation data, which sits outside the repo.
- **Expected effect:** third-down RB share should raise receptions and receiving-yards floors and lower rushing-yards ceilings for the same overall snap share. That is a *direction* (tilt) effect, the one variant CLA-505 did not test. Kalshi NFL player props at 85c+ are mostly anytime-TD NO and yardage NO; the expected lift is at most 1–2 points on RB receptions NO legs.
- **Mechanism risk:** books price receptions directly off target share, which already absorbs passing-down role. Prior: null.

### 3.9 NCAAF (dead end for legs)

There is no participation data and no Kalshi NCAAF player-prop series. A team-level red-zone carry concentration could only feed tail totals, and CLA-505 rated that low. Note also the trap that NCAAF box rushing includes sacks (CLA-503).

### 3.10 MLB (spec for 2027)

- **Analogs:** (a) **high-leverage relief share**, a reliever's share of team innings at leverage index 1.5 or more (closer or setup); (b) **lineup-slot PA share**, PA share by batting-order slot (slots 1–4 get about 0.11 more PA per slot step than slot 9).
- **Data:** `research/mlb_specialist/data/box_bat` is empty and it is the off-season. The specialist's K and outs backtests (`research/mlb_specialist/backtests/*.json`) do not carry reliever-leverage fields.
- **Expected effect:** lineup slot is the largest volume lever in MLB props (hits, total bases, runs, RBI floors), and books already price it from the posted lineup, so expect null against the close. A late-scratch slot move (for example 2nd to 6th) between line release and first pitch is the only window where the price could lag, like CLA-114's injury-news latency (Kalshi 10–20 minutes behind ESPN). High-leverage relief share matters for pitcher-outs NO legs on openers and bullpen games, which is a small market.

---

## 4. Impact on each production lane

| Lane | Effect of this brief | Action |
|---|---|---|
| Protected star floors (NBA `*PROT` YES) | Low closing-share tilt is weakest below 96c (77.3% against 90.7), but the existing 96c+ floor already blocks that band, and every 96c+ leg hit | **No change.** Shadow tag `PROT_LOW_CLOSER_SUB96` only |
| Right-tail breakouts (YES ceilings) | NBA tilt slope +0.09 (z 2.3) on YES under 85c, with no walk-forward gain; NHL top-PP-share SOG breakout lead stays at z 2.24 (CLA-505) | Shadow ranking only |
| Independent extreme tail-total and spread boosters | No sport's state share moves tail totals: NHL expected PP seconds r 0.07 with realised; NBA tilt does not move minutes in close games | **None** |
| Dabble 16-leg accuracy | NBA null (§3.6); NHL "less" on PP1 skaters 65.8% against 81.8% off-PP (CLA-431), still the only Dabble-relevant PP fact | Keep CLA-337's Dabble shadow veto on PP1/unknown "less"; nothing new |
| Combo multiplier efficiency | NHL same-unit pairs are dependent (count as one exposure); NBA closer pairs are independent | Keep `cla337.v1` NHL grouping; **do not** extend it to NBA |
| Pre-bet and post-mortem audit | PK-class and closing-share tags give post-mortem attribution only | Add the shadow fields in §7 to the post-mortem join, `LOG_ONLY` |

Stakes do not change. Nothing here alters a dollar amount on any ticket.

---

## 5. Exact feature definitions

All features are as of the slate date: only games with a Pacific slate date strictly before the leg's slate date count. The window is the last 10 games played, and a feature is null if fewer than 5 games define it.

**NHL**
- `pp_share_g = min(1, PP_sec_i / (Σ_team PP_sec / 5))`, defined if `Σ_team PP_sec / 5 ≥ 30`.
- `pk_share_g = min(1, SH_sec_i / (Σ_team SH_sec / 4))`, defined if `Σ_team SH_sec / 4 ≥ 30`.
- `pp10`, `pk10` are the last-10 means. Class: `PK_ONLY` if `pk10 ≥ 0.40 and pp10 < 0.25`; `TWO_WAY` if `pk10 ≥ 0.40 and pp10 ≥ 0.25`; `PP_ONLY` if `pp10 ≥ 0.25`; else `NEITHER`.
- `pp1_unit_key`, `p_first_unit_tonight` and the exposure group come from CLA-242 (`nhl:pp1:<date>:<team>`).

**NBA**
- Garbage time per CLA-117 (Q4 only; margin ≥ 25 with more than 9:00 left, ≥ 20 with 6:00–9:00, ≥ 10 with 6:00 or less, and two or fewer starters on the floor; once on, stays on).
- `cs_g = (Q4_sec_i − garbage_sec_i) / (720 − game_garbage_sec)`, defined if the denominator is 120 or more.
- `os_g = floor_sec_i / game_sec` (2,880 plus 300 per OT).
- `cs10`, `os10` are last-10 means; `tilt = cs10 − os10`; `closer = cs10 ≥ 0.632` (pre-panel top tercile).
- Tilt terciles: `T1 < −0.0333 ≤ T2 < 0.0592 ≤ T3`.

**NCAAB (spec):** `cs_g` over second-half seconds after 8:00 remaining (plus OT) while `|margin| ≤ 10`, over the team's seconds in that state. Defined if 120 s or more.

**NFL (spec):** `third_down_share = snaps_i on 3rd/4th down / team 3rd/4th-down offensive snaps`; `two_min_share` is the same for snaps in the last 2:00 of each half. Tilt against overall offensive snap share. Window: last 4 games (snap-share stability peaks there, CLA-505).

**MLB (spec):** `hili_share = innings_i with LI ≥ 1.5 / team innings with LI ≥ 1.5`, over the last 15 team games. `slot_pa_share` is the player's expected PA from the posted slot (lookup of league PA by slot and team runs environment) against his last-15 mean PA.

---

## 6. Test plan per sport (pre-registered for any rerun)

Common rules: chronological walk-forward by slate date; baseline is the Kalshi mid (or the Dabble fair price); offset logistic with a date-clustered sandwich; report n, hit rate, calibration by decile, Brier and log loss against the baseline; split into halves; Bonferroni across every look in the ledger.

| Sport | Hypothesis (falsifiable) | Primary metric | Kill criterion | Earliest data |
|---|---|---|---|---|
| NHL | PK share has no effect on points/SOG legs beyond the mid | Brier difference on 85c+ points NO legs | Already met: retire PK share | done |
| NHL | Same-unit dependence persists forward | Both-miss ratio of same-unit NO pairs vs independence on forward dates | Ratio CI includes 1.0 over 10+ forward dates | forward from Dec 27 holdout (sealed until Blaine opens it) |
| NBA | Closing-share tilt adds Brier against the mid | WF Brier on 85c+ YES and NO | Already met: no gain on 8 fits; retire | done |
| NBA | Low tilt marks weak Protected legs at 96c+ | 96c+ Protected hit rate T1 vs T2/T3 | Fewer than 3 T1 misses in 150 forward T1 legs → drop tag | Forward shadow |
| NCAAB | Team closing concentration in high-FT guards lifts late FT points | Late (last 2:00) FT points against the closing total residual | \|z\| < 2 on 1,500 games | 2,757 summaries now |
| NFL | RB third-down share tilt predicts receptions floors beyond target share | Offset logistic on receptions legs against the book or Kalshi mid | \|z\| < 3 or no WF gain | Needs play-by-play participation (outside the repo) |
| NCAAF | n/a | n/a | n/a | not testable |
| MLB | Late lineup-slot moves are priced with a lag | Kalshi hits/TB leg mid move after lineup post vs lag | Mid moves within 5 minutes of the lineup post | 2027 season |

---

## 7. Shadow output schema (zero-dollar)

One row per leg per slate, schema `cla523.pp1x.v1`, `LOG_ONLY`. These fields never change a gate decision or a stake.

```json
{
  "schema_version": "cla523.pp1x.v1",
  "sport": "nba | nhl",
  "slate_date": "YYYY-MM-DD",
  "ticker": "KX…",
  "side": "yes | no",
  "is_prot": true,
  "player_id": "ESPN id",
  "feature_asof": "YYYY-MM-DD (last game used)",
  "n_window": 10,
  "nba_cs10": 0.61, "nba_os10": 0.66, "nba_tilt": -0.05, "nba_tilt_tercile": "T1|T2|T3", "nba_closer": false,
  "nhl_pp10": 0.71, "nhl_pk10": 0.05, "nhl_pk_class": "PK_ONLY|TWO_WAY|PP_ONLY|NEITHER",
  "nhl_exposure_group": "nhl:pp1:YYYY-MM-DD:TEAM",
  "tags": ["PROT_LOW_CLOSER_SUB96"],
  "prob_anchor": "mid",
  "leg_adjust_pp": 0.0,
  "action": "NONE",
  "promoted": false,
  "result": null
}
```

Tag rules:
- `PROT_LOW_CLOSER_SUB96`: NBA, `is_prot`, side YES, ask under 0.96, `nba_tilt_tercile == "T1"`. Currently blocked anyway by the 96c rule. The tag exists to measure the band if that rule changes.
- `NHL_SAME_UNIT`: two legs on one ticket with the same `nhl_exposure_group`. This is the CLA-337 rule, restated so the post-mortem join can count them.

---

## 8. Prototype (Python, written by hand and **never executed**, because python3 needs approval in this runner)

Run `--selftest` before any use. It reads JSONL only and touches no database.

```python
#!/usr/bin/env python3
"""cla523_pp1x_shadow.py: shadow-only state-share tags (NBA closing share, NHL PP/PK share).
LOG_ONLY. Never changes a gate decision or a stake. Never opens SQLite."""
import json, sys, argparse
from collections import defaultdict

T1_CUT, T3_CUT, CLOSER_CUT = -0.0333, 0.0592, 0.632
PK_CUT, PP_CUT = 0.40, 0.25

def nba_game_row(st):
    """st: CLA-117 stint row. Returns closing share cs and overall share os."""
    gl = st["ngsec"] + st["gsec"]
    tq = 720 - st["gsec"]
    cs = (st["q4"] - st["gs"]) / tq if tq >= 120 else None
    return {"id": st["id"], "sd": st["sd"], "sec": st["sec"], "cs": cs, "os": st["sec"] / gl}

def window(hist, slate_date, k=10):
    return [h for h in hist if h["sd"] < slate_date and h["sec"] > 0][-k:]

def nba_features(hist, slate_date):
    p = window(hist, slate_date)
    pc = [h["cs"] for h in p if h["cs"] is not None]
    if len(pc) < 5:
        return None
    cs10 = sum(pc) / len(pc)
    os10 = sum(h["os"] for h in p) / len(p)
    tilt = cs10 - os10
    terc = "T1" if tilt < T1_CUT else ("T2" if tilt < T3_CUT else "T3")
    return {"nba_cs10": cs10, "nba_os10": os10, "nba_tilt": tilt,
            "nba_tilt_tercile": terc, "nba_closer": cs10 >= CLOSER_CUT, "n_window": len(p)}

def nhl_team_shares(skaters):
    """skaters: list of dicts with t, pp, sh (seconds) for one game."""
    tot = defaultdict(lambda: [0.0, 0.0])
    for s in skaters:
        tot[s["t"]][0] += s["pp"]; tot[s["t"]][1] += s["sh"]
    out = []
    for s in skaters:
        tpp, tsh = tot[s["t"]][0] / 5, tot[s["t"]][1] / 4
        out.append({**s, "pps": min(1, s["pp"] / tpp) if tpp >= 30 else None,
                         "pks": min(1, s["sh"] / tsh) if tsh >= 30 else None})
    return out

def nhl_class(pp10, pk10):
    if pp10 is None or pk10 is None:
        return None
    if pk10 >= PK_CUT:
        return "TWO_WAY" if pp10 >= PP_CUT else "PK_ONLY"
    return "PP_ONLY" if pp10 >= PP_CUT else "NEITHER"

def tags_for(leg, feats):
    t = []
    if (leg["sport"] == "nba" and leg.get("is_prot") and leg["side"] == "yes"
            and leg.get("ask") is not None and leg["ask"] < 0.96
            and feats and feats.get("nba_tilt_tercile") == "T1"):
        t.append("PROT_LOW_CLOSER_SUB96")
    return t

def shadow_row(leg, feats):
    return {"schema_version": "cla523.pp1x.v1", **{k: leg.get(k) for k in
            ("sport", "slate_date", "ticker", "side", "is_prot", "player_id")},
            **(feats or {}), "tags": tags_for(leg, feats), "prob_anchor": "mid",
            "leg_adjust_pp": 0.0, "action": "NONE", "promoted": False, "result": None}

def selftest():
    st = {"id": "1", "sd": "2026-12-01", "sec": 2000, "q4": 600, "gs": 0, "ngsec": 2880, "gsec": 0}
    r = nba_game_row(st); assert abs(r["cs"] - 600 / 720) < 1e-9 and abs(r["os"] - 2000 / 2880) < 1e-9
    st2 = dict(st, gs=120, gsec=240, ngsec=2640); r2 = nba_game_row(st2)
    assert abs(r2["cs"] - 480 / 480) < 1e-9
    hist = [dict(r, sd=f"2026-11-{d:02d}") for d in range(10, 20)]
    f = nba_features(hist, "2026-12-01"); assert f["n_window"] == 10 and f["nba_closer"]
    assert nba_features(hist[:4], "2026-12-01") is None
    assert nba_features(hist, "2026-11-10") is None  # strictly prior only
    g = nhl_team_shares([{"t": "A", "pp": 100, "sh": 0}] * 5 + [{"t": "A", "pp": 0, "sh": 60}] * 4)
    assert abs(g[0]["pps"] - 1.0) < 1e-9 and abs(g[5]["pks"] - 1.0) < 1e-9
    assert nhl_class(0.1, 0.5) == "PK_ONLY" and nhl_class(0.5, 0.5) == "TWO_WAY"
    leg = {"sport": "nba", "is_prot": True, "side": "yes", "ask": 0.92}
    assert tags_for(leg, {"nba_tilt_tercile": "T1"}) == ["PROT_LOW_CLOSER_SUB96"]
    assert tags_for(dict(leg, ask=0.97), {"nba_tilt_tercile": "T1"}) == []
    row = shadow_row(leg, {"nba_tilt_tercile": "T1"})
    assert row["action"] == "NONE" and row["leg_adjust_pp"] == 0.0 and not row["promoted"]
    print("selftest ok")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--stints"); ap.add_argument("--legs"); ap.add_argument("--out")
    a = ap.parse_args()
    if a.selftest:
        selftest(); sys.exit(0)
    hist = defaultdict(list)
    for line in open(a.stints):
        s = json.loads(line); hist[s["id"]].append(nba_game_row(s))
    for v in hist.values():
        v.sort(key=lambda h: h["sd"])
    with open(a.out, "w") as fo:
        for line in open(a.legs):
            leg = json.loads(line)
            if leg.get("slate_date", "9999") >= "2026-12-27":
                continue  # holdout sealed
            f = nba_features(hist.get(leg.get("player_id"), []), leg["slate_date"]) if leg["sport"] == "nba" else None
            fo.write(json.dumps(shadow_row(leg, f)) + "\n")
```

Note: `stints.jsonl` carries UTC `d`. The `sd` Pacific slate date must be derived first, as `README` step 1 does.

---

## 9. Exploration and contrarian notes (Sora to Maya)

- **Dead end, logged:** "rationed high-leverage state share" is a hockey-specific stable label. In basketball the closing five is decided game by game (r 0.43), so the label carries almost no forward information. Maya's check: the YES-under-85c z 2.32 is one of 69 looks, and its walk-forward Brier gain is 0.0001.
- **Contrarian hypothesis 1 (survival / hazard):** the NBA failure suggests modelling the *hazard of being pulled* in the fourth quarter as a function of live margin and foul count, not a pre-game share. That is a live-state lane (CLA-117 found the score-only garbage flag fires late in 88 of 130 games), not a pre-game leg rule. Queue for Devon only if the live lane reopens.
- **Contrarian hypothesis 2 (option-style):** in NHL, same-unit dependence means a ticket holding two PP1 mates' NO ceilings is short a "team-explodes" option. CLA-431 found 79% of PP1 NO misses on team 4+ goal nights. A single NHL team-total YES leg at a high threshold might hedge inside the same parlay structure, but Protected Picks and the parlay format make the hedge leg carry its own miss chance. Paper only.
- **Contrarian hypothesis 3 (game theory, MLB 2027):** managers hold closers for save situations, so a closer's appearance probability is a step function of the run differential after 8 innings. Books price reliever outs off the season average. Test in 2027 whether Kalshi reliever props exist at all before building anything.
- **Maya's flags on this brief:** (1) the tercile z values are not clustered on ladder rungs; the fit z values are date-clustered. (2) The Protected drill is post-hoc and inside an already-blocked band. (3) The NHL production PK+PP gap (+5.9 points) is unclustered on 73 players and the mid prices it.

---

## 10. Multiple-testing ledger and promotion criteria

**Looks counted in this brief (selection tests):**

| Block | Tests |
|---|---|
| NBA tilt tercile cells (6 leg sets × 3) | 18 |
| NBA offset logistic fits (2 sides × 2 regions × 2 features) | 8 |
| NBA same-team pair correlations | 6 |
| NBA Dabble tercile cells | 6 |
| NHL PK-class cells vs mid | 8 |
| NHL PK-class placed cells vs ask | 11 |
| NHL PK-class production cells (4 × 3 events) | 12 |
| **Total** | **69** |

Mechanism diagnostics, not used for selection: 5 persistence correlations and 18 foresight cells. The Bonferroni two-sided bar at 69 looks is |z| ≥ 3.38. No pre-registered test reaches it with clustering. The unclustered −3.75 is a Protected cell whose band the 96c rule already excludes.

**Promotion criteria (all required; unchanged standing rules plus this brief's):**
1. Forward clustered t ≥ 3.0 on dates Blaine releases from the December 27+ holdout, with the feature frozen as defined in §5.
2. A walk-forward Brier gain against the Kalshi mid on 85c+ legs, positive in both halves.
3. A single-contract paper test first, and every version counted in the ledger.
4. Protected Picks on every Kalshi parlay; `*PROT` on every YES player prop; no player NO ceiling traps; if a safer rung is capped, switch players, never tighten the rung; Dabble slips exactly 16 legs; NCAAB stays off live tickets.
5. Blaine sees the result and says yes before anything reaches live parlays, Dabble or model code.

**Current state: nothing qualifies. Promotions: 0.**

---

## 11. Reproducibility

Every number above comes from the jq programs in `CLA-523_scripts/README.md`, run over the extracts listed in §2. Result files: `res_nba_fit523.jsonl`, `res_nba_dabble523.json`, `res_nhl_pk_prod523.jsonl`. The tercile, foresight, pair and NHL cell tables were printed by the README steps 6, 8, 9 and 13 and copied here verbatim. Golden values to check a rerun:

- `pg523.jsonl` 7,605 rows; `asof523.jsonl` 5,086; `legs523.jsonl` 13,591 (13,174 with tilt).
- `nhl_sg523.jsonl` 11,412; `nhl_legs523.jsonl` 2,871 (2,793 with `pk10`).
- Persistence: r 0.425 / 0.712 / 0.253.
- Fit YES under 85c tilt: b 0.0911, se 0.0393.

No production file was read or edited for this brief.
