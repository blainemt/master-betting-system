# CLA-110: NHL goalie confirmation and backup-goalie tail risk for totals and skater legs

- **Author:** Claude Architect (Worker 5). **Date:** 2026-12-26 PT. **Type:** research, specification and prototype only.
- **Nothing was changed outside `research/claude_architect/reports/`.** No SQLite database was opened, no production file was edited, no order or RFQ was sent, no daemon was touched, nothing was committed or pushed. Files written: this report and `CLA-110_scripts/`.
- **Labels:** **[M]** measured in this session from files on disk; **[R]** read from an existing repo document; **[D]** arithmetic on measured values; **[H]** proposal or judgment, not tested forward.
- **Tooling:** Python and DuckDB are refused in this runner, so every [M] number was computed with inline `jq`. The Odds API parquet (the only multi-season sharp alt-total history) could not be read. The Python in `CLA-110_scripts/` is a prototype and was **not executed**.
- **Code references** are to `research/live_snipe/preplacement_gate.py` at 4,060 lines and `research/live_snipe/tail_total_boosters.py` at 1,281 lines, as read at 8:54 PM PT.

---

## 0. Read this first

1. **One backup goalie does not change the total.** With exactly one backup starting, NO Over 9.5 hit 92.9% (862 games) against 93.2% with none (1,870 games). Mean total 6.15 against 6.17. **[M]** §3.1
2. **Two backups do, on the raw count, but the effect is fading and is not proven.** With both starters backups, NO Over 9.5 hit 86.4% (118 games, 95% interval 79.1 to 91.5) against 93.1% otherwise (z = 2.1). By season the dual-backup bust rate was 18.4%, 12.5% and 4.8%. A table that knows the configuration did not beat the plain base rate out of sample (Brier +0.00002 ± 0.00017 on 1,666 games). **[M]** §3.2, §3.5
3. **The whole distribution moves in dual-backup games, not just the 9.5 rung.** Mean total 6.77 against 6.16, variance 6.72 against 5.26, and the share of games with 11 or more goals 11.0% against 4.3%. Moving up to the 10.5 rung does not escape the problem. **[M]** §3.1
4. **A backup costs his own team about a tenth of a goal.** +0.11 ± 0.06 goals against, relative to the team's own prior average. His share of 6-plus-goal nights is 10.7% against 8.8%. Coaches pull a backup less often (3.4% against 5.5%), so a bad night runs longer. **[M]** §3.3, §3.4
5. **Third-string and rookie starters have not been a tail risk.** Starters with under 10 starts in the log allowed 3.09 goals against 3.15 for the rest, and 6-plus goals 6.1% of the time against 9.7% (164 team-games). **[M]** §3.3
6. **Before confirmation, a dual-backup game is rarely foreseeable.** Schedule and usage alone put the dual-backup chance at 4% for a typical game and above 20% for only 22 of 1,666 games. The exception is a team on the second night of a back-to-back whose No.1 played the first night: the No.1 starts again 8.5% of the time. **[M]** §4.2
7. **Waiting for confirmation is worth roughly 0.15 to 0.9 points of booster hit rate.** About 0.15 to 0.3 points from refusing dual-backup games and up to 0.6 points more if weak confirmed pairs are dropped as well. The pre-confirmation version of the weak-pair flag separates nothing (7.2% against 7.2%), so that part needs the names. **[D]** §4.3
8. **For skater points, the backup label is not a signal at 1+ and 2+.** Against a backup, 2+ points came 0.2 ± 1.2 points more often than the player's own ladder. Real Kalshi NO 2+ legs returned +0.9 ± 2.4 against a backup and +1.1 ± 1.6 otherwise. **[M]** §5.1, §5.3
9. **The 3+ points rung is the exception, weakly.** Against a backup, 3+ points came 1.3 ± 0.6 points more often than the ladder, and 39 real Kalshi NO 3+ legs against backups hit 79.5% at an average ask of 90.6¢. Both samples are small. **[M]** §5.1, §5.3
10. **For shots, the schedule matters and the goalie does not.** Teams on the second night of a back-to-back allowed 0.88 ± 0.23 more shots over three seasons. Skaters facing them cleared 3+ shots 3.0 ± 0.9 points more often and 4+ shots 2.2 ± 0.8 points more often. This is known a day ahead and needs no goalie confirmation. **[M]** §5.4
11. **Goalie quality offsets learned in November did not help in December.** A weak-goalie offset for 2+ points, +4.1 points in training, made December Brier worse by 0.00007 ± 0.00016. Quality stays a veto flag for the worst band only, not a probability input. **[M]** §5.2
12. **Rules.** The existing gate stays as it is: T-90 window and both goalies Confirmed (BP-85), dual-backup veto (BP-88). This report adds a shadow layer: a planning screen from the schedule, a probability table by goalie state, a "switch player" rule for NO 3+ points against a backup, a shot-ceiling adjustment against second-night opponents, and a measured relaxation ("Likely allowed off a back-to-back") for the owner to decide after the shadow sample in §10. **[H]** §6

**No edge over the market is claimed.** Nothing here was tested against a sharp alt-total price. The findings are about hit rate and calibration.

---

## 1. Scope and standing rules

- Sport: NHL only, inside the six core sports (NBA, NFL, NHL, NCAAB, NCAAF, MLB). No soccer, tennis, UFC or other sport appears in this spec.
- Markets: Kalshi `KXNHLTOTAL` NO at rung 10 or higher (Over 9.5 and up), Kalshi `KXNHLPTS` legs, and NHL skater legs on Dabble slips.
- Every Kalshi parlay keeps Protected Picks enabled. `*PROT` stays mandatory on every YES player prop. There is no NHL `*PROT` series **[R: CLA-084 §1]**, so no YES NHL skater prop goes on a Kalshi parlay; the Kalshi skater legs discussed here are NO legs.
- Dabble slips are always exactly 16 legs. When a rule below removes a leg, it is replaced with a different player; the slip never shrinks.
- If a safer ceiling rung is at its exposure cap, switch to a different player (or, for a total, a different game). Never drop to a tighter rung.
- True hit probability and calibration rank above quote EV. Stakes and caps are in dollars.
- Gates already in production that this report must respect **[R]**:
  - BP-85 (`preplacement_gate.py`, owner instruction of Dec 26): placement only inside T-90, and both starting goalies CONFIRMED for every NHL game on a Kalshi slip. Fail-closed.
  - BP-88 (`tail_total_boosters.py`): NHL rung 10 or higher, consensus total at most 6.0, both goalies confirmed, and a veto when both starters are backups. Backup = games played under 0.50 of the team's busiest goalie in the Evolving-Hockey file.
  - BP-87: a NO leg sits on at most one ticket per slate (`MAX_TICKETS_PER_NO_LEG_SLATE = 1`). Its rung limits cover NBA rebounds and points only; NHL NO legs are not rung-limited.

---

## 2. Data, definitions and leak control

### 2.1 Sources

| Source | Content | Used for |
|---|---|---|
| `CLA-060_scripts/goalie_games.jsonl` (from `research/nhl/goalie_features_cache/`) | 6,804 goalie game rows, 2024-25 to Dec 22 2026: starter flag, shots, goals against, ice time | Starter, role, quality, relief |
| `CLA-084_scripts/feat.jsonl` | Exact final scores (empty-net and shootout goal included), overtime flag, last-10 scoring form | Totals |
| `CLA-083_scripts/nhl_legs.jsonl` | Skater rung legs, Nov 12 to Dec 22 2026, with a closed-form ladder probability from each player's own prior window | Skater outcomes |
| `CLA-060_scripts/ft_legs.jsonl`, `ft_results.jsonl` | Kalshi NHL points legs from the forward tracker with the last pre-game ask, Dec 3 to 22 | Real legs against price |
| `CLA-073_scripts/nhl_espn_odds.jsonl` | DraftKings game total, Nov 27 to Dec 21 (139 games matched) | Market check |
| `CLA-094_scripts/slate_2026-12-26.jsonl` | Tonight's goalie names and statuses | Worked example |
| `data/_guardian_paid_feeds/evolving_hockey/2026-12-26/` | One snapshot of goalie games played (the production role source) | Role definition only |
| CLA-060 report §2 | Status accuracy and timing on 60 graded team-sides | Quoted, not re-measured |

New extracts are in `CLA-110_scripts/` (`tg.jsonl` per team-game, `gm.jsonl` per game, `sk_legs.jsonl`); the README there gives the programs.

### 2.2 Definitions

- **Rolling No.1.** The goalie with the most starts in the team's previous 10 games this season, ties to the most recent start.
- **Backup (builder definition).** The starter's appearances this season before the game, divided by the largest appearance count on his team, is under 0.50. Undefined until the team's busiest goalie has 5 appearances. This is the as-of version of the production rule, which reads the same ratio from the Evolving-Hockey snapshot.
- **Season-share classes.** Starter's starts this season ÷ team games so far: 55% or more, 35 to 55%, 10 to 35%, under 10%.
- **Pre-game quality `q`.** `(goals against before + 600 × league rate) / (shots against before + 600)` over all the goalie's earlier rows in the log. The league rate is a running value from earlier games only. `q` includes the defence in front of the goalie; it is not a pure goalie number.
- **Schedule slot.** `L2n1`: second night of a back-to-back and the No.1 started the first night. `L2o`: second night, someone else started the first. `L1`: first night (the team plays again tomorrow). `none`: neither.
- **Bust.** The Over hit, so the NO leg lost.
- **Ladder residual.** For a skater rung, the outcome (1 or 0) minus the ladder probability built from that player's previous 20 games **[R: CLA-083]**. Averaging it over a group removes player mix.
- **± x** is one standard error. Skater errors are clustered by date, real-leg errors by game, Brier differences by date.

### 2.3 Leak control

- Every goalie and team feature is built from games before the one scored. State is updated only after a game's row is written.
- The starter used for "confirmed" tables is the goalie who actually started. In live use that is known only once confirmed, which is the point of the comparison with the pre-confirmation tables.
- Walk-forward tests train on earlier seasons (totals, starter prediction) or earlier dates (skaters) and score later ones.
- The experience count starts in October 2024, so experience bands use 2025-26 onward.
- The trap recorded in CLA-060 §3.5 (whole-season labels inflate goalie effects two to four times) was avoided by construction.

### 2.4 Sample sizes

| Table | Unit | n |
|---|---|---:|
| Totals by configuration | Games with 5 or more earlier team games on both sides, 2024-25 to Dec 22 2026 | 2,965 |
| Team side | Team-games with 10 or more earlier games | 5,486 |
| Starter prediction, walk-forward | Team-games in 2025-26 and 2026-27 | 3,504 |
| Totals, walk-forward | Games in 2025-26 and 2026-27 | 1,666 to 1,740 |
| Skater ladder | Skater-games, Nov 12 to Dec 22 2026 | 9,875 |
| Real Kalshi points legs | Graded legs with a pre-game ask | 1,809 |

---

## 3. Game totals by goalie configuration [M]

### 3.1 The full distribution

Share of games at or above each total, by the number of starters who are not their team's main goalie. Three definitions are shown because the answer depends on how strict "backup" is.

| Definition | Non-main starters | Games | Mean | Variance | 8+ | 9+ | 10+ | 11+ | 12+ | NO Over 9.5 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| All games | | 2,965 | 6.20 | 5.29 | 25.2% | 17.3% | 7.0% | 4.5% | 1.5% | 93.0% |
| Not the rolling No.1 | 0 | 916 | 6.17 | 5.18 | 25.3% | 18.8% | 7.0% | 4.1% | 1.0% | 93.0% |
| | 1 | 1,479 | 6.14 | 5.15 | 23.5% | 14.9% | 6.4% | 4.5% | 1.6% | 93.6% |
| | 2 | 570 | 6.39 | 5.77 | 29.1% | 21.2% | 8.9% | 5.1% | 2.3% | 91.1% |
| Season start share under 35% | 0 | 1,410 | 6.15 | 5.16 | 24.5% | 17.5% | 6.5% | 4.0% | 1.1% | 93.5% |
| | 1 | 1,087 | 6.14 | 5.34 | 24.3% | 15.7% | 7.0% | 4.6% | 1.9% | 93.0% |
| | 2 | 221 | 6.47 | 6.30 | 29.4% | 23.1% | 10.4% | 8.1% | 2.3% | 89.6% |
| Builder backup (appearance share under 0.50) | 0 | 1,870 | 6.17 | 5.19 | 24.5% | 17.5% | 6.8% | 4.1% | 1.3% | 93.2% |
| | 1 | 862 | 6.15 | 5.40 | 25.1% | 15.4% | 7.1% | 4.9% | 1.9% | 92.9% |
| | 2 | 118 | 6.77 | 6.72 | 34.7% | 27.1% | 13.6% | 11.0% | 4.2% | 86.4% |

Readings:

- **One non-main starter changes nothing** under any definition. The mean total is flat (6.14 to 6.15 against 6.15 to 6.17).
- **Two non-main starters raise every tail share**, and the stricter the definition the larger the rise: bust rate 8.9%, 10.4%, 13.6%.
- Under the builder definition the dual-backup games score 0.61 ± 0.24 goals more **[D]** and have a wider spread. The 11+ share is 2.6 times the rest (13 of 118 against 4.3%), so NO Over 10.5 falls to 89.0% in these games, from 95.7%.
- Dual-backup games are 4.1% of games (118 of 2,850 with both roles known).

### 3.2 How solid is the dual-backup effect

| Check | Result |
|---|---|
| Bust rate, dual backup against the rest | 16 of 118 (13.6%, Wilson 95% 8.5 to 20.9) against 188 of 2,732 (6.9%, 6.0 to 7.9); z = 2.09 |
| By season, dual backup | 2024-25: 9 of 49 (18.4%). 2025-26: 6 of 48 (12.5%). 2026-27: 1 of 21 (4.8%) |
| By season, two non-No.1 starters | 13.5% (207), 7.5% (254), 3.7% (109) |
| By recent scoring form (`sc10` at 6.4 or more) | Dual: 13.9% high form, 13.0% low form. Not a scoring-form effect |
| Late season (either team past 70 games) | Dual: 3 of 18 late, 13 of 100 earlier. Not a rested-starters-in-April effect |
| Both teams on a second night | 20 dual-backup games, 0 busts, mean total 6.05 |
| Neither or one team on a second night | 98 dual-backup games, 16 busts (16.3%) |
| Pre-game quality of the pair (`q` sum) | Dual 0.2032, rest 0.1984. Dual pairs are slightly weaker on paper |
| Weak pair without dual backup (both `q` at 0.104 or more) | 14 of 196 (7.1%), the same as the rest (6.9%) |

What the mechanism can explain **[D]**:

- One backup adds 0.11 ± 0.06 goals against for his own team (§3.3). Two would add about 0.21 goals to the game.
- The 9.5 rung moves 6 to 10 points per goal of mean total. Lower bound: the Poisson density at nine goals (7.6%) times the measured rung factor of 0.75 **[R: CLA-084 §3.2]**. Upper bound: the share of games that end on exactly nine goals (10.3%).
- So the mechanism predicts a rise in the bust rate of about 1.3 to 2.2 points for two backups, and about half that for one. The measured rise is 6.7 points for two and 0.3 for one.

My reading: the direction is real (three definitions agree, and the team-side numbers support it), the raw size is inflated by chance, and the best single number sits between the two. I use **90.0% for NO Over 9.5 in a confirmed dual-backup game** against 93.4% for a clean game. That is a judgment **[H]**, between the mechanism (about 91%) and the raw rate (86.4%).

### 3.3 One team's goals against, by who starts

5,486 team-games with 10 or more earlier games. "Residual" is exact goals against minus the team's own average before the game, so team strength is removed.

| Starter | Team-games | Goals against | Residual | Save rate | 5+ against | 6+ against | 7+ against | Starter pulled |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| All | 5,486 | 3.09 | +0.01 ± 0.02 | .8968 | 20.8% | 9.2% | 3.2% | 5.2% |
| Season start share 55% or more | 2,507 | 3.01 | −0.03 ± 0.04 | .8993 | 18.9% | 8.8% | 3.2% | 5.9% |
| 35 to 55% | 1,439 | 3.16 | +0.04 ± 0.05 | .8938 | 21.5% | 8.3% | 2.7% | 4.9% |
| 10 to 35% | 1,283 | 3.17 | +0.07 ± 0.05 | .8952 | 23.3% | 10.8% | 3.9% | 4.4% |
| Under 10% | 257 | 3.09 | −0.07 ± 0.11 | .8985 | 22.2% | 9.7% | 2.7% | 3.1% |
| Rolling No.1 | 3,055 | 3.06 | −0.02 ± 0.03 | .8976 | 19.8% | 8.8% | 3.2% | 6.5% |
| Not the No.1 | 2,431 | 3.14 | +0.04 ± 0.04 | .8959 | 22.0% | 9.7% | 3.2% | 3.5% |
| Builder starter | 4,436 | 3.07 | −0.01 ± 0.03 | .8973 | 20.1% | 8.8% | 3.1% | 5.6% |
| Builder backup | 1,050 | 3.20 | +0.10 ± 0.06 | .8950 | 23.7% | 10.7% | 3.8% | 3.5% |
| Second night, not the No.1 | 610 | 3.23 | +0.15 ± 0.07 | .8959 | 24.6% | 11.0% | 4.1% | 2.6% |
| Second night, No.1 in net | 263 | 3.02 | −0.06 ± 0.11 | .8997 | 19.0% | 9.5% | 3.8% | 5.7% |
| Starter also started yesterday | 67 | 3.30 | +0.22 ± 0.22 | .8901 | 23.9% | 13.4% | 4.5% | 7.5% |
| 14 or more days since last appearance | 276 | 3.14 | +0.04 ± 0.11 | .8970 | 22.5% | 9.4% | 3.3% | 3.6% |
| Under 10 starts in the log (2025-26 on) | 164 | 3.09 | −0.08 ± 0.14 | .8995 | 25.0% | 6.1% | 1.2% | 3.0% |
| Unexpected: No.1 share 70% or more, no back-to-back, No.1 sat | 695 | 3.03 | −0.04 ± 0.07 | .8989 | 19.0% | 9.1% | 3.2% | 2.6% |

Readings:

- **Backup minus starter (builder definition): +0.11 ± 0.06 goals, and +1.9 points on the 6-plus tail (10.7% against 8.8%).** Small, and in the expected direction.
- **The worst identifiable cell is the second night with a non-No.1 goalie:** +0.15 ± 0.07 goals and an 11.0% share of 6-plus nights. Part of that is the tired team in front of him: those teams also allow more shots (§5.4).
- **Inexperience is not the risk.** Starters under a 10% season share, starters with under 10 logged starts, and goalies idle for two weeks all sit at or below the average. A season-debut starter (77 team-games) allowed 3.18 goals.
- **A surprise rest for a busy No.1 costs nothing measurable** (−0.04 ± 0.07).
- A goalie starting on consecutive nights looks worse (+0.22), but on 67 starts the error is as large as the effect.

### 3.4 Pulled starters

- A relief goalie appeared in 325 of 2,965 games (11.0%). Those games hold 72 of the 209 Over 9.5 results (34.4%): 22.2% of relief games went over 9.5 against 5.2% of the rest. This conditions on the outcome and is not a pre-game signal.
- **Pre-game quality does not predict a pull.** Starters in the best, middle and worst third of `q` were pulled 5.3%, 4.6% and 5.4% of the time.
- **Role does, in the wrong direction for a NO leg.** Builder starters were pulled in 5.5% of starts, backups in 3.4% (5.6% and 3.5% on the §3.3 sample, which needs 10 earlier team games instead of 5). When a backup is left in, his 6-plus rate is 9.8% against 6.5% for a starter who is left in. The coach is saving the No.1, so the backup absorbs the bad night. This is the one structural reason the backup tail is fatter.

### 3.5 Walk-forward tests

**Test A: does knowing the configuration improve the Over probability?** Folds 2025-26 and 2026-27; rates learned on earlier seasons; the dual-backup rate shrunk with 50 pseudo-games. "Confirmed" uses the actual starters. "Unconfirmed" uses only schedule and usage: `p = r_rest + P(dual) × (r_dual − r_rest)`.

| Rung | Test games | Over rate | Brier, base rate | Confirmed minus base | Unconfirmed minus base | Confirmed minus unconfirmed |
|---|---:|---:|---:|---:|---:|---:|
| Over 8.5 | 1,666 | 18.2% | 0.14956 | −0.00012 ± 0.00028 | +0.00011 ± 0.00006 | −0.00023 ± 0.00027 |
| Over 9.5 | 1,666 | 7.3% | 0.06788 | +0.00002 ± 0.00017 | +0.00005 ± 0.00003 | −0.00003 ± 0.00017 |
| Over 10.5 | 1,666 | 5.1% | 0.04908 | +0.00010 ± 0.00016 | +0.00006 ± 0.00003 | +0.00004 ± 0.00016 |

Negative is better. Nothing here differs from zero.

Hit rate and calibration of the confirmed table on the 9.5 rung:

| Test group | Games | Predicted bust | Actual bust | NO Over 9.5 hit |
|---|---:|---:|---:|---:|
| Dual backup, 2025-26 | 48 | 12.6% | 12.5% | 87.5% |
| Dual backup, 2026-27 | 21 | 12.6% | 4.8% | 95.2% |
| Other games, 2025-26 | 1,139 | 6.4% | 6.8% | 93.2% |
| Other games, 2026-27 | 458 | 6.6% | 8.3% | 91.7% |

The dual-backup rate learned on 2024-25 held in 2025-26 and failed in 2026-27 on 21 games.

**Test B: does knowing the names improve the expected total?** One-variable regressions of the final total, fitted on earlier seasons, scored by mean squared error on the test season.

| Predictor | 2025-26 (1,225 games) | 2026-27 (515 games) |
|---|---:|---:|
| Constant (training mean) | 5.276 | 5.490 |
| Confirmed starters' quality sum | 5.237 | 5.421 |
| Expected quality before confirmation (probability-weighted No.1 and alternate) | 5.229 | 5.460 |
| No.1 goalies assumed to start | 5.237 | 5.454 |

- Goalie quality explains under 1.3% of the variance of the total in either form.
- The confirmed version beat the pre-confirmation version by 0.7% in 2026-27 and lost to it by 0.2% in 2025-26.
- The "news" at confirmation (confirmed quality minus expected) has a standard deviation of 0.0058 goals per shot summed over both sides. At 27.5 shots that is 0.16 goals nominally, and 0.06 to 0.10 goals at the fitted slopes (11 to 17 goals per unit instead of 27.5). On the 9.5 rung that is about half a point to a point and a half of probability for a one-sigma surprise **[D]**.

**Test C: the weak-pair flag, confirmed against unconfirmed.** Cut at the 80th percentile of the training seasons (0.2041 and 0.2055). League quality drifted, so the flag caught 33% of test games instead of 20%.

| Flag built from | Flagged games | Bust | Other games | Bust | Difference |
|---|---:|---:|---:|---:|---:|
| Confirmed starters | 569 | 8.4% | 1,171 | 6.6% | 1.9 ± 1.4 points |
| Expected quality before confirmation | 609 | 7.2% | 1,131 | 7.2% | 0.0 |

The confirmed flag separates a little (z = 1.4). The pre-confirmation flag separates nothing. This is the clearest evidence in the report that the names carry information the schedule does not, and it is weak.

### 3.6 Calibrated NO probabilities by goalie state

| State at placement | NO Over 9.5 | NO Over 10.5 | NO Over 11.5 | Basis |
|---|---:|---:|---:|---|
| Both confirmed, not a weak pair, not dual backup ("clean") | 0.934 | 0.959 | 0.985 | 1,171 walk-forward test games (77 and 48 busts); 11.5 from all games **[M]** |
| Both confirmed, weak pair (`q` sum at 0.205 or more) | 0.916 | 0.928 | 0.980 | 569 test games (48 and 41 busts); 11.5 is a judgment **[M] [H]** |
| Both confirmed, dual backup | 0.900 | 0.925 | 0.975 | Raw 0.864, 0.890, 0.958 on 118 games, shrunk toward the mechanism (§3.2) **[H]** |
| Not both confirmed | clean − P(dual) × (clean − dual), capped at the weak-pair value when the expected pair is weak | same form | same form | Mixture **[D]** |

For comparison, the all-game rate over four seasons is 92.6% **[R: CLA-084 §3.1]**.

### 3.7 Market check

- **DraftKings game total, 139 games, Nov 27 to Dec 21.** Mean line 6.20 with no non-No.1 starter (40 games), 6.21 with one (69), 6.30 with two (30). With builder backups: 6.22 (100), 6.26 (33), 6.17 (6). Only two line values occur (5.5 on 38 games, 6.5 on 101), so this is coarse. The line does track pre-game quality: correlation 0.35 with the `q` sum.
- **Settled Kalshi total legs.** Only 15 NO legs at the 9.5 rung joined to a configuration (14 hit, mean ask 91.1¢). No reading is possible.
- **Earlier studies with real closing prices** found that goalie, back-to-back, empty-net and special-teams models add nothing to the market's own alt-total price **[R: CLA-084 §0]**. Nothing here contradicts that.

---

## 4. The unconfirmed state

### 4.1 How reliable the status label is [R: CLA-060 §2]

| Measure | Value |
|---|---|
| Named goalie started, status Confirmed at about T-55 | 40 of 40 (error 0% to 8.8%) |
| Status Likely | 13 of 14 (the miss was on a back-to-back) |
| Status Unconfirmed | 6 of 6 |
| Named goalie changed between the first snapshot of the day and T-55 | 6 of 60 (10%) |
| Named goalie changed between a projection one to three days out and game-day noon | 3 of 22 (13.6%) |
| Status mix at about T-55 | Confirmed 67%, Likely 25%, Unconfirmed 8% |
| Games with both goalies Confirmed at T-55 (the BP-85 test) | 16 of 38 (42%) |
| Games with no Unconfirmed side at T-55 | 32 of 38 (84%) |
| Median time a Confirmed status was posted | 7.4 hours before puck drop |

New in this session **[M]**: on the 60 graded sides the status label says little about the role. Confirmed sides were the rolling No.1 in 21 of 40 and a builder backup in 7 of 40; Likely sides 7 of 14 and 2 of 14; Unconfirmed sides 3 of 6 and 0 of 6. "Unconfirmed" does not mean "backup".

### 4.2 Predicting the starter from schedule and usage [M]

5,966 team-games, 2024-25 to Dec 22 2026.

| Schedule slot | Team-games | No.1 starts | A builder backup starts | Goals against | 6+ against | Shots against |
|---|---:|---:|---:|---:|---:|---:|
| No back-to-back | 4,098 | 62.1% | 15.6% | 3.06 | 8.4% | 27.5 |
| First night (plays tomorrow) | 929 | 55.0% | 18.6% | 3.16 | 10.9% | 28.0 |
| Second night, No.1 played the first | 671 | 8.5% | 44.3% | 3.28 | 12.1% | 28.7 |
| Second night, someone else played the first | 268 | 81.7% | 17.0% | 3.03 | 9.0% | 27.7 |

Split by the No.1's share of the last 10 starts:

| Slot | Share 80% or more | 60 to 70% | 50% or less |
|---|---|---|---|
| No back-to-back: No.1 starts / backup starts | 72.8% / 20.8% | 66.6% / 13.6% | 36.1% / 16.3% |
| First night | 63.8% / 26.2% | 57.2% / 16.1% | 35.9% / 15.8% |
| Second night, No.1 played the first | 10.9% / 67.8% | 6.7% / 43.9% | 8.9% / 14.4% |
| Second night, someone else played the first | 96.2% / 3.8% | 84.7% / 14.1% | 57.5% / 40.0% |

Walk-forward score of this table as a predictor of "the No.1 starts" (cells also split on whether the No.1 started the previous game; rates from earlier seasons, shrunk with 20 pseudo-rows):

| Test season | Team-games | No.1 start rate | Brier, base rate | Brier, table |
|---|---:|---:|---:|---:|
| 2025-26 | 2,464 | 54.1% | 0.2499 | 0.2049 |
| 2026-27 | 1,040 | 54.6% | 0.2481 | 0.2005 |

| Predicted band | Team-games | Mean prediction | Actual |
|---|---:|---:|---:|
| Under 20% | 237 | 14.1% | 5.5% |
| 20 to 40% | 614 | 32.8% | 28.3% |
| 40 to 60% | 315 | 52.7% | 54.0% |
| 60 to 80% | 2,221 | 68.1% | 65.2% |
| 80% or more | 117 | 81.0% | 83.8% |

- The table cuts Brier by 18 to 19% and is calibrated within 5 points except in the lowest band, where the shrinkage holds it too high (the No.1 almost never starts both nights).
- **Even at its best the schedule leaves a third of starts unknown.** The largest band predicts 68% and gets 65%. The goalie page is far better: about 10% wrong early and under 2% wrong at T-55 (§4.1).

Probability that both starters are backups, from the product of the two sides' cell rates (walk-forward, 1,666 test games):

| Predicted dual-backup chance | Games | Mean prediction | Actual dual backup | Over 9.5 |
|---|---:|---:|---:|---:|
| Under 2% | 357 | 1.6% | 2.2% | 8.4% |
| 2 to 5% | 1,001 | 3.1% | 2.6% | 7.0% |
| 5 to 10% | 247 | 7.2% | 8.9% | 8.5% |
| 10 to 20% | 39 | 12.6% | 7.7% | 0.0% |
| 20% or more | 22 | 30.0% | 45.5% | 4.5% |

Mean prediction 3.9%, actual 4.1%. The top band is 1.3% of games. The Over 9.5 column shows no trend, which matches Test A.

### 4.3 What an unconfirmed goalie costs each leg [D]

The correct pre-confirmation probability is the mixture over who might start. Waiting does not change the average outcome; it lets the builder drop the worst configurations. The value of waiting is the share of games dropped times the gap.

| Leg | Bad configuration | Share of games | Gap in probability points | Gain in hit rate from waiting |
|---|---|---:|---:|---:|
| NO Over 9.5 | Dual backup | 4.1% | 3.4 (judged) to 6.7 (raw) | 0.14 to 0.28 |
| NO Over 9.5 | Weak confirmed pair | about 33% | 1.9 ± 1.4 | up to 0.6 if all are dropped |
| NO 2+ points | Named goalie wrong | 2 to 10% | 1.4 to 2.1, sign unknown | 0.1 to 0.2 **[R: CLA-060 §4.5]** |
| NO 3+ points | A backup starts | 14 to 68% by slot | 1.3 (all skaters) to 2.3 (top tier) | 0.2 to 1.6 |
| Shot legs | none | | | 0 |

In dollars: a 93.4% leg contributes its probability as a factor to the ticket. One point of leg probability is 1.07% of the ticket's expected return, about **11 cents per $10 staked**. Refusing a dual-backup booster is worth about 36 cents per $10 on the tickets it affects. The average gain from waiting on the goalie, across all booster tickets, is 2 to 9 cents per $10.

For scale, CLA-060 measured a 3.5 ± 0.4 point lower ask on NO 2+ points legs inside three hours of puck drop than six or more hours out **[R]**. Price timing is worth several times what goalie confirmation is worth. Both point the same way: place late.

---

## 5. Skater points and shots [M]

### 5.1 Ladder residual by opposing goalie

9,875 skater-games, Nov 12 to Dec 22 2026. Each cell is the class residual minus the non-class residual, in probability points. "Top tier" is a prior-window mean of 0.6 points or more (3,136 skater-games) or 2 shots or more (2,613).

All skaters (base rates: 1+ points 36.4%, 2+ 9.2%, 3+ 2.1%; 2+ shots 43.8%, 3+ 22.2%, 4+ 10.0%, 5+ 4.0%; 1+ goals 16.0%):

| Leg event | Not the No.1 (4,538) | Builder backup (1,552) | Weak quality, `q` ≥ 0.1083 (1,485) | Strong quality, `q` ≤ 0.0947 (2,212) | Second night and not the No.1 (1,141) | Under 10 logged starts (528) |
|---|---:|---:|---:|---:|---:|---:|
| 1+ points | −0.9 ± 1.1 | +1.3 ± 1.7 | +3.5 ± 1.8 | −1.7 ± 1.5 | −1.6 ± 1.7 | −3.2 ± 3.2 |
| 2+ points | −0.6 ± 0.7 | +0.2 ± 1.2 | +2.5 ± 1.1 | −1.9 ± 0.8 | −0.3 ± 0.9 | −1.9 ± 1.7 |
| 3+ points | +0.3 ± 0.3 | **+1.3 ± 0.6** | +1.5 ± 0.6 | −0.5 ± 0.3 | +0.7 ± 0.4 | −0.6 ± 0.5 |
| 1+ goals | −0.3 ± 0.7 | +0.5 ± 0.9 | +2.1 ± 0.9 | −1.2 ± 0.9 | +0.2 ± 0.9 | −1.4 ± 1.5 |
| 2+ shots | +0.3 ± 0.8 | +1.8 ± 1.2 | +2.1 ± 1.2 | −1.9 ± 1.0 | +1.4 ± 1.3 | +2.5 ± 1.7 |
| 3+ shots | +1.4 ± 0.8 | +1.2 ± 1.1 | +0.5 ± 1.2 | −1.9 ± 1.1 | **+3.0 ± 0.9** | +1.4 ± 1.7 |
| 4+ shots | +0.8 ± 0.6 | +0.6 ± 0.9 | +0.2 ± 0.8 | −1.4 ± 0.7 | **+2.2 ± 0.8** | +0.9 ± 1.2 |
| 5+ shots | +0.5 ± 0.5 | +0.1 ± 0.6 | +0.5 ± 0.6 | −0.2 ± 0.4 | +1.3 ± 0.6 | +0.7 ± 0.9 |

Top-tier skaters (base rates: 1+ points 52.9%, 2+ 18.3%, 3+ 5.2%; 3+ shots 40.7%, 4+ 21.8%):

| Leg event | Not the No.1 | Builder backup | Weak quality | Strong quality | Second night and not the No.1 | Under 10 logged starts |
|---|---:|---:|---:|---:|---:|---:|
| 1+ points | −1.7 ± 1.9 | −0.1 ± 2.8 | +3.1 ± 2.5 | +2.3 ± 2.3 | +0.7 ± 3.3 | −10.1 ± 6.2 |
| 2+ points | −0.7 ± 1.7 | −0.7 ± 2.7 | **+6.2 ± 2.6** | −3.3 ± 1.8 | +1.1 ± 2.1 | −7.2 ± 2.9 |
| 3+ points | +0.8 ± 0.9 | +2.3 ± 1.7 | +2.6 ± 1.4 | −0.1 ± 1.0 | +2.1 ± 1.1 | −1.0 ± 1.5 |
| 3+ shots | +1.0 ± 1.9 | +2.9 ± 2.4 | −1.9 ± 2.7 | −0.2 ± 2.0 | +5.0 ± 2.6 | +4.2 ± 4.9 |
| 4+ shots | +1.4 ± 1.7 | +3.0 ± 2.5 | −1.3 ± 2.3 | −1.9 ± 1.6 | +3.7 ± 2.1 | +2.9 ± 3.6 |

Readings:

- **The starter-or-backup label moves 1+ and 2+ points by nothing measurable.** This repeats CLA-060 (−0.5 ± 1.5) on a different baseline.
- **3+ points against a builder backup is up 1.3 ± 0.6** on a 2.1% base (3.2% against 1.9%). This fits §3.3 and §3.4: the backup's 6-plus nights are more frequent and he is left in for them. It is one cell of about 80, so treat it as a lead.
- **Quality shows the familiar pattern:** more points against the weak band, fewer against the strong band, largest for top-tier 2+ (+6.2 ± 2.6, the same size CLA-060 found).
- **Shots respond to the back-to-back, not to quality or label.**
- **Inexperienced starters allowed fewer points than the ladder expected** (about 29 starts; too few to use, but it rules out a "rookie in net" bonus for YES legs).
- About 80 cells were examined. Four would pass |z| ≥ 2 by chance. About ten do, and most sit in two coherent groups (quality with points, second night with shots).

### 5.2 Walk-forward: November offsets scored on December

Class offsets learned on legs before Dec 1 and applied to 5,563 skater-games from Dec 1 to 22. The comparison arm is the ladder plus one global offset.

| Leg event | Class | November offset | December: class skater-games | Actual | Ladder + global | Ladder + class offset | Brier change |
|---|---|---:|---:|---:|---:|---:|---:|
| 1+ points | Weak quality | +6.9 | 844 | 37.0% | 36.1% | 42.0% | +0.00047 ± 0.00038 |
| 2+ points | Weak quality | +4.1 | 844 | 10.2% | 9.2% | 12.7% | +0.00007 ± 0.00016 |
| 3+ points | Weak quality | +2.5 | 844 | 2.6% | 2.3% | 4.4% | +0.00003 ± 0.00005 |
| 2+ points | Builder backup | +1.6 | 901 | 8.7% | 9.6% | 10.9% | +0.00007 ± 0.00005 |
| 3+ points | Builder backup | +2.0 | 901 | 2.7% | 2.4% | 4.0% | +0.00001 ± 0.00004 |
| 1+ points | Opponent on second night | −6.2 | 816 | 40.8% | 36.6% | 31.4% | +0.00124 ± 0.00031 |
| 2+ points | Opponent on second night | −4.6 | 816 | 11.8% | 9.4% | 6.1% | +0.00053 ± 0.00013 |
| 3+ shots | Opponent on second night | +0.7 | 816 | 25.7% | 21.6% | 22.1% | −0.00005 ± 0.00002 |
| 4+ shots | Opponent on second night | +1.1 | 816 | 13.2% | 9.7% | 10.6% | −0.00008 ± 0.00003 |
| 5+ shots | Opponent on second night | +0.5 | 816 | 5.4% | 3.9% | 4.3% | −0.00002 ± 0.00001 |

Base Brier: 1+ points 0.2129, 2+ points 0.0778, 3+ points 0.0186, 3+ shots 0.1539, 4+ shots 0.0829, 5+ shots 0.0357. Negative is better.

- **No goalie offset for points improved December.** The weak-quality offset was right in sign and too large. The backup offset for 3+ points was right in sign (2.7% against 2.4%) and also too large.
- **The points offset against second-night opponents flipped sign** between November and December. It is noise at this sample size.
- **Only the shot offsets against second-night opponents improved Brier**, by a tiny amount with a consistent sign across three rungs. In December those opponents allowed 3+ shots 4.1 points above the ladder.

### 5.3 Real Kalshi points legs against the last pre-game ask

1,809 graded legs, Dec 3 to 22, joined to the opposing starter. Errors are clustered by game.

| Leg | Opposing starter | Legs | Games | Hit rate | Mean ask | Hit minus ask |
|---|---|---:|---:|---:|---:|---:|
| NO 2+ | Builder backup | 227 | 24 | 85.5% | 84.6¢ | +0.9 ± 2.4 |
| NO 2+ | Not a backup | 1,069 | 80 | 85.3% | 84.2¢ | +1.1 ± 1.6 |
| NO 2+ | Not the No.1 | 607 | 62 | 85.3% | 83.9¢ | +1.4 ± 1.8 |
| NO 2+ | Rolling No.1 | 689 | 63 | 85.3% | 84.6¢ | +0.8 ± 2.0 |
| NO 2+ | Weak quality | 175 | 20 | 81.7% | 81.4¢ | +0.4 ± 3.5 |
| NO 2+ | Second night and not the No.1 | 124 | 13 | 83.1% | 82.7¢ | +0.3 ± 3.0 |
| NO 3+ | Builder backup | 39 | 18 | 79.5% | 90.6¢ | −11.1 ± 7.6 |
| NO 3+ | Not a backup | 173 | 67 | 89.0% | 90.5¢ | −1.5 ± 2.9 |
| NO 3+ | Second night and not the No.1 | 17 | 10 | 76.5% | 89.6¢ | −13.1 ± 10.0 |
| NO 1+ | Not the No.1 | 136 | 51 | 68.4% | 71.3¢ | −2.9 ± 4.3 |
| NO 1+ | Rolling No.1 | 119 | 51 | 64.7% | 71.9¢ | −7.2 ± 4.6 |

- **NO 2+: the price already reflects whatever the goalie is worth.** Hit rate, ask and the gap are the same with and without a backup. Against weak goalies the ask is 3.3 points lower and the hit rate 4.2 points lower, so the gap to the ask is about the same.
- **NO 3+ against a backup lost 11 points to the ask on 39 legs.** The ask did not move for the backup (90.6¢ against 90.5¢) while the hit rate did. The difference from the other legs is 9.6 ± 8.1 points, so this is not established. It agrees in direction with §5.1 and §3.3.
- The tracker logs only legs that pass its model floor, so these are hit rates for a selected set **[R: CLA-060 §8]**. No tracker shot legs exist for the NHL, so §5.4 has no real-price check.

### 5.4 Shots and the back-to-back

| Team state | Team-games | Shots against | Residual against the team's own prior mean |
|---|---:|---:|---:|
| Not on a second night | 4,613 | 27.55 | −0.41 ± 0.09 |
| Second night | 873 | 28.41 | +0.47 ± 0.21 |
| Second night with a non-No.1 goalie | 610 | 28.59 | +0.66 ± 0.26 |
| Builder backup in net, any night | 1,050 | 28.01 | +0.08 ± 0.20 |
| Builder starter in net | 4,436 | 27.61 | −0.36 ± 0.09 |

(The residuals are measured against a prior shrunk to 28 shots, which sits slightly above the league mean; the differences between rows are what matter.)

- A team on the second night allows **0.88 ± 0.23 more shots** than otherwise, over three seasons.
- That is a 3.2% rise in shot volume. For an average skater it implies about +1.5 points on 3+ shots and +0.9 on 4+; for a high-volume skater about +2 on each **[D, Poisson approximation]**. The six-week skater table (§5.1) shows +3.0 and +2.2, a little above the implied size.
- The goalie label adds little once the back-to-back is counted. The signal is the tired team, and the schedule gives it a day ahead.

---

## 6. Confirmation-timing rules

**Status of each rule.** "Binding" means already enforced in production and unchanged by this report. "Shadow" means logged only, with no effect on any ticket until §10 is met and the owner approves. Nothing below relaxes BP-85.

### 6.1 Timeline

| Time to puck drop | What is known | What the builder does |
|---|---|---|
| T-24 h to T-6 h | Schedule slot, No.1 share, each goalie's role and quality. Early projections are wrong about one time in ten | **Plan only.** Compute the dual-backup chance per game and rank booster games. Apply the shot adjustment (S4), which needs nothing more. No orders (BP-85a) |
| T-6 h to T-90 | Morning-skate confirmations arrive (median 7.4 h before) | Still no orders. Re-rank when a named goalie changes. Log "would place" rows in shadow |
| T-90 to T-20 | Status snapshot: 67% Confirmed, 25% Likely, 8% Unconfirmed | **Placement window.** Rules T1 to T6 and S1 to S6 apply. Use a snapshot no older than 10 minutes |
| Inside T-20 | Late scratches | No new NHL legs unless a fresh snapshot shows both goalies Confirmed |

### 6.2 NO Over 9.5 boosters

| Rule | Text | Status | Basis |
|---|---|---|---|
| T1 | Place only inside T-90 with both starting goalies CONFIRMED | Binding (BP-85, BP-88) | Owner instruction |
| T2 | Both confirmed starters are backups: no booster from this game at any rung. Take the next-ranked different game. Never drop to the 8.5 rung | Binding as a veto (BP-88). The "any rung" and "different game" wording is this spec | §3.1: 86.4% against 93.1%; the 10.5 rung falls to 89.0% |
| T3 | A starter with no role (season debut, or missing from the vendor file) counts as a backup for T2 | Shadow. Changes production behaviour, where "unknown" never triggers the veto | 77 debut starts in three seasons, 20 this season; CLA-094 found the gap |
| T4 | Weak confirmed pair (`q` sum at 0.205 or more): use 0.916, pay at most 91¢, half the dollar cap | Shadow | §3.5 Test C: 8.4% against 6.6% |
| T5 | A named goalie changed inside T-120: re-evaluate from a fresh snapshot. If the new goalie is not Confirmed, hold | Shadow (BP-85 already blocks a non-Confirmed side) | 2 of 6 same-day changes were detected inside T-60 **[R]** |
| T6 | Planning screen: a game whose dual-backup chance is 0.20 or more goes to the bottom of the plan | Shadow | §4.2: 22 of 1,666 games, 45.5% became dual backup |
| T7 | **Proposal for the owner, shadow until §10:** allow a booster when one side is LIKELY, provided that side is on neither night of a back-to-back, no change occurred inside T-120, no side is UNCONFIRMED, and the dual-backup chance is under 0.20 | Proposal | The rule passes 84% of games instead of 42% **[R]**; measured cost under 0.3 points (§4.3); the one Likely miss in 14 was on a back-to-back |
| T8 | An UNCONFIRMED side inside T-90: no booster | Binding | BP-85 |

Why T7 is worth the owner's time: with 7.4 games a night and 42% passing, about three games clear the current gate, below the four booster slots CLA-084 allows per slate. The evidence here says the goalie names move the 9.5 rung by a fraction of a point. The current rule is still the safer choice while only 14 Likely sides have been graded.

### 6.3 Skater legs

| Rule | Text | Status | Basis |
|---|---|---|---|
| S1 | Kalshi skater legs: inside T-90 and both goalies CONFIRMED | Binding (BP-85) | Owner instruction |
| S2 | The starter-or-backup label is neither a gate nor a probability input for 1+ and 2+ points legs, on either side | Shadow guidance | §5.1, §5.3 |
| S3 | NO 3+ points: the opposing goalie must be CONFIRMED and not a backup (appearance share 0.50 or more). Otherwise switch to a different player. Do not move to a tighter rung on the same player | Shadow veto | §5.1 (+1.3 ± 0.6), §5.3 (79.5% at 90.6¢ on 39 legs), §3.4 |
| S4 | Shot ceilings (NO 3+, 4+, 5+ shots, and Dabble "Less" on shots) against a team on the second night of a back-to-back: lower the NO probability by 2.0, 1.5 and 1.0 points. No boost for YES 2+ shots (+1.4 ± 1.3) | Shadow adjustment | §5.4; needs no confirmation |
| S5 | NO 2+ points on a top-tier skater against a goalie in the weak band (`q` ≥ 0.1083): switch player. If the opposing goalie is not CONFIRMED, test both candidate goalies and use the weaker | Shadow veto, same as CLA-060 Rule 5 with the unconfirmed case added | §5.1 (+6.2 ± 2.6); §5.2 shows it must not be a probability offset |
| S6 | Facing a backup or an inexperienced goalie is never a reason to add a YES leg | Shadow guidance | §5.1: 1+ points +1.3 ± 1.7 against a backup, −3.2 ± 3.2 against an inexperienced starter |
| S7 | Quote NO skater legs between T-90 and T-20 | Binding in part (BP-85a) | Ask 3.5 ± 0.4 points lower late **[R: CLA-060 §4.1]** |
| S8 | Dabble slips: the same S3 to S6 flags apply to NHL legs. A flagged leg is replaced by a different player so the slip stays at exactly 16 legs | Shadow | Standing rule |

### 6.4 Dollar caps

These sit on top of CLA-084 §8.3 ($15 combined stake per booster game, at most 4 booster games per slate) and BP-87 (one ticket per NO leg per slate).

| Goalie state at placement | Combined stake on tickets carrying this game's booster | Tickets |
|---|---:|---:|
| Both confirmed, clean | up to $15.00 | up to 2, on different rungs |
| Both confirmed, weak pair (T4) | up to $7.50 | 1 |
| One side LIKELY under T7, only after the owner approves a pilot | up to $5.00 | 1 |
| Dual backup, or any UNCONFIRMED side | $0 | 0 |

| Skater leg state | Stake |
|---|---|
| NO 3+ points against a backup or a non-confirmed goalie (S3) | $0 on that player; move the slot to another player |
| NO 2+ points, top-tier skater against the weak band (S5) | $0 on that player; move the slot |
| Shot ceiling against a second-night opponent (S4) | Existing cap, with the adjusted probability used for ranking and sizing |
| All other NHL skater legs | Existing caps unchanged |

When a cap is reached, the next choice is a different game or a different player. A tighter rung on the same game or player is never the fallback.

### 6.5 Tonight's slate as a worked example

Statuses are from the CLA-094 slate extract of the near-tip sidecar. Role and quality are as of Dec 22 **[M]**. No team played on Dec 24 or 25, so no side was on a second night. These games are not graded here; this shows what the rules say, not how the games went.

| Game (PT start) | Away goalie: status, share, `q` | Home goalie: status, share, `q` | `q` sum | BP-85 | T7 would allow | State | NO Over 9.5 `p_cal` |
|---|---|---|---:|---|---|---|---:|
| TBL@FLA 3:00 | Likely, 1.00, .0886 | Confirmed, 1.00, .1057 | .1943 | Hold | Yes | Mixture, clean | 0.934 |
| NYI@BOS 4:00 | Confirmed, 0.54, .1054 | Confirmed, 0.44 (backup), .0950 | .2004 | Pass | | One backup: clean | 0.934 |
| NJD@BUF 4:00 | Confirmed, 1.00, .0915 | Likely, 0.67, .1054 | .1969 | Hold | Yes | Mixture, clean | 0.934 |
| TOR@MTL 4:00 | Likely, 0.95, .0925 | Confirmed, 0.65, .1026 | .1951 | Hold | Yes | Mixture, clean | 0.934 |
| PIT@CAR 4:00 | Confirmed, 1.00, .1146 (weak) | Likely, 1.00, .1001 | .2147 | Hold | Yes | Weak pair | 0.916 |
| DET@NSH 4:00 | Confirmed, 0.37 (backup), .0960 | Likely, 1.00, .1028 | .1988 | Hold | Yes | Mixture, clean | 0.933 |
| WPG@MIN 4:00 | Confirmed, 1.00, .1068 | Confirmed, 1.00, .0946 | .2014 | Pass | | Clean | 0.934 |
| CBJ@WSH 5:00 | Confirmed, 0.95, .0946 | Confirmed, 1.00, .0939 | .1885 | Pass | | Clean | 0.934 |
| VAN@CGY 7:00 | Likely, 1.00, .1129 (weak) | Confirmed, 1.00, .1004 | .2133 | Hold | Yes | Weak pair | 0.916 |
| UTA@LAK 7:00 | Unconfirmed, 1.00, .1030 | Unconfirmed, 0.71, .0974 | .2004 | Hold | No | Mixture, clean | 0.933 |
| VGK@SJS 7:00 | Likely, 0.95, .1031 | Confirmed, 0.59, .1061 | .2092 | Hold | Yes | Weak pair | 0.916 |

- Three of 11 games pass the binding gate. Ten of 11 would pass T7.
- A confirmed starter on one side sets the dual-backup chance to zero, so those games sit at the clean value. DET@NSH (a confirmed backup facing a Likely starter) has a 2% chance and UTA@LAK (both Unconfirmed) 3%, which is where the 0.933 comes from.
- No game is a dual backup. Two games have one backup, which §3.1 says is harmless for the total.
- Blaine's slip J433D7LNP carries NO Over 9.5 on CBJ@WSH, UTA@LAK, VAN@CGY and VGK@SJS **[R: CLA-084 §1]**. Under this spec CBJ@WSH is clean at 0.934; VAN@CGY and VGK@SJS are weak pairs at 0.916 with a Likely side; UTA@LAK has both sides Unconfirmed and would be held. The product of the four `p_cal` values is 0.731, against 0.761 for four clean games.
- For S5, top-tier skaters facing Pittsburgh's and Vancouver's named starters (`q` 0.1146 and 0.1129) would be switched out of NO 2+ points legs.

---

## 7. Feature definitions

All features use only rows dated before the game. `tg.jsonl` in `CLA-110_scripts/` holds every one of them for 2024-25 to Dec 22 2026.

| Feature | Definition | Known from |
|---|---|---|
| `slot` | `L2n1` if the team played yesterday and its rolling No.1 started that game; `L2o` if it played yesterday and another goalie started; `L1` if it plays tomorrow; else `none` | Schedule, T-24 h |
| `n1id`, `n1share` | Goalie with the most starts in the team's previous 10 games this season (ties to the most recent start), and his share of those starts | Box scores, T-24 h |
| `band` | `hi` if `n1share` ≥ 0.8, `mid` if above 0.5, else `lo` | T-24 h |
| `p_n1`, `p_bk` | Probability the No.1 starts, and that a builder backup starts, from the §4.2 table by `slot` and `band` | T-24 h |
| `p_bk_side` | Chance this side's starter is a backup given the status: the named goalie's role (1 or 0) if CONFIRMED; `0.9 × role + 0.1 × p_bk` if LIKELY (a Likely name started 13 of 14 times); `p_bk` if UNCONFIRMED or unnamed | Status feed |
| `p_dual` | `p_bk_side(home) × p_bk_side(away)`. Before any status exists this is `p_bk(home) × p_bk(away)` | T-24 h, then refreshed |
| `gp_share` | Named goalie's appearances this season ÷ the largest appearance count on his team; null until that count is 5 | Needs the name |
| `role` | `starter` if `gp_share` ≥ 0.50, `backup` if below, `unknown` if null or the goalie has no appearance. `unknown` counts as backup in T2 | Needs the name |
| `q` | `(GA_before + 600 × league rate) / (SA_before + 600)` over the goalie's earlier rows; running league rate | Needs the name |
| `q_alt` | `q` of the team's other plausible starter (the No.1 if the named goalie is not him; otherwise the most recent other starter) | T-24 h |
| `gq`, `weak_pair` | `q(home) + q(away)`; weak when ≥ 0.205. Re-derive the cut each season as the 80th percentile of earlier seasons | Needs both names |
| `weak_goalie` | `q` ≥ 0.1083 (cut from CLA-083) | Needs the name |
| `dual_backup` | Both sides CONFIRMED and both roles `backup` or `unknown` | Needs both names |
| `status`, `status_ts`, `changed_inside_120` | DailyFaceoff or sidecar label, its timestamp, and whether the named goalie differs from the one named 120 minutes before puck drop | Status feed |
| `opp_second_night` | The opposing team's `slot` is `L2n1` or `L2o` | Schedule, T-24 h |
| `top_tier` | Skater's prior-20 mean of 0.6 points or more (points legs) or 2 shots or more (shot legs) | Box scores |

Thresholds in one place: backup share 0.50; weak pair 0.205; weak goalie 0.1083; planning screen 0.20; change window 120 minutes; snapshot age 10 minutes; placement window T-90 to T-20; shot shifts −2.0, −1.5, −1.0 points at 3+, 4+, 5+.

---

## 8. Pseudocode

The full prototype with a self-test is `CLA-110_scripts/cla110_goalie_risk_proto.py` (**not executed here**). Its logic:

```
for each NHL game on the slate, at each refresh:
    for each side:
        slot, band      <- schedule and last-10 starters
        p_n1, p_bk      <- table lookup (section 4.2)
        named, status   <- status feed (CONFIRMED | LIKELY | UNCONFIRMED)
        role, q         <- as-of appearance share and shrunk goals against per shot of the named goalie
        q_alt           <- the other plausible starter's q
        p_bk_side       <- role (1/0) if CONFIRMED; 0.9*role + 0.1*p_bk if LIKELY; p_bk otherwise
    p_dual   = p_bk_side(home) * p_bk_side(away)
    both_conf = both statuses CONFIRMED
    dual     = both_conf and both roles in {backup, unknown}
    gq       = q(home) + q(away)

    # game total, NO side, rung r in {10, 11, 12}
    (clean, weak, dualp) = P_NO_OVER[r]
    if both_conf:
        p_cal = dualp if dual else (weak if gq >= 0.205 else clean)
    else:
        p_cal = clean - p_dual * (clean - dualp)
        if gq >= 0.205: p_cal = min(p_cal, weak)
    binding_hold = minutes_to_puck > 90 or not both_conf or dual
    tier_b       = minutes_to_puck <= 90 and not dual and p_dual < 0.20
                   and no side UNCONFIRMED and not changed_inside_120
                   and the LIKELY side is on neither night of a back-to-back
    decision = HOLD if binding_hold else READY        # READY still passes BP-85 and BP-88
    write shadow row (section 9), including would_place_tier_b = tier_b

    # skater legs in this game
    for each candidate leg (market, side, rung, skater):
        opp = the other team's side block
        if market == points and side == NO:
            if rung >= 3 and (opp.role in {backup, unknown} or opp.status != CONFIRMED):
                flag "switch player"
            if rung == 2 and skater.top_tier:
                q_used = opp.q if opp.status == CONFIRMED else max(opp.q, opp.q_alt)
                if q_used >= 0.1083: flag "switch player"
        if market == shots and side == NO and opp.slot in {L2n1, L2o}:
            p_shift = {3: -2.0, 4: -1.5, 5: -1.0}[rung]      # probability points
        write shadow row
```

Golden values for the self-test, all from this session's `jq` runs: `p_dual` for two `L2n1`/`hi` sides = 0.4597; for two `none`/`mid` sides = 0.0185; a clean confirmed game at rung 10 = 0.934; a Likely-plus-Confirmed game with `p_dual` 0.04 = 0.9326.

---

## 9. Shadow-output schema

One JSON row per game per leg per refresh, appended to `research/live_snipe/boosters/shadow/nhl_goalie_risk_shadow.jsonl` (proposed path, beside CLA-084's shadow file). Every game is logged, including held and vetoed ones, so the vetoes themselves can be graded.

| Field | Type | Content |
|---|---|---|
| `schema` | string | `cla110.v1` |
| `ts_utc`, `slate_date`, `game_id`, `event_code`, `start_utc` | string | Refresh time and game identity |
| `minutes_to_puck`, `snapshot_age_min` | number | Timing of this row and age of the status snapshot |
| `home`, `away` | object | `team, goalie_named, goalie_id, status, status_ts, changed_inside_120, slot, band, p_n1, p_bk, role, gp_share, is_n1, q, q_alt, log_starts` |
| `p_dual`, `gq`, `weak_pair`, `dual_backup` | number, number, bool, bool | Game-level goalie state |
| `leg_type` | string | `total_no`, `pts_no`, `sog_no`, `dabble_less` |
| `ticker`, `rung`, `side`, `player_id`, `top_tier` | mixed | Leg identity |
| `ask`, `bid` | number | Side quote at the refresh |
| `p_cal_base`, `p_cal_goalie`, `p_shift_pts` | number | Probability before and after the goalie rules, and any shot shift |
| `decision` | string | `READY`, `HOLD`, `SWITCH_PLAYER`, `REFUSE` |
| `would_place_tier_b` | bool | T7 result |
| `reasons` | array of string | Rule codes that fired |
| `stake_cap_usd` | number | Cap from §6.4 |
| `graded` | object, filled after the game | `starter_home, starter_away, named_correct_home, named_correct_away, relief_home, relief_away, total_final, leg_result` |

Example row:

```json
{"schema":"cla110.v1","ts_utc":"2026-12-27T02:10:00Z","slate_date":"2026-12-26","game_id":"2026020609",
 "event_code":"26DEC26VANCGY","start_utc":"2026-12-27T03:00:00Z","minutes_to_puck":50,"snapshot_age_min":4,
 "away":{"team":"VAN","goalie_named":"Leevi Merilainen","status":"LIKELY","changed_inside_120":false,
         "slot":"none","band":"mid","p_n1":0.666,"p_bk":0.136,"role":"starter","gp_share":1.0,"is_n1":true,
         "q":0.1129,"q_alt":null,"log_starts":55},
 "home":{"team":"CGY","goalie_named":"Dustin Wolf","status":"CONFIRMED","changed_inside_120":false,
         "slot":"none","band":"lo","p_n1":0.361,"p_bk":0.163,"role":"starter","gp_share":1.0,"is_n1":true,
         "q":0.1004,"q_alt":null,"log_starts":128},
 "p_dual":0.0,"gq":0.2133,"weak_pair":true,"dual_backup":false,
 "leg_type":"total_no","ticker":"KXNHLTOTAL-26DEC26VANCGY-10","rung":10,"side":"no","ask":null,"bid":null,
 "p_cal_base":0.934,"p_cal_goalie":0.916,"p_shift_pts":0.0,
 "decision":"HOLD","would_place_tier_b":true,
 "reasons":["goalies_not_both_confirmed (BP-85b)","weak_pair"],"stake_cap_usd":0.0,"graded":null}
```

The ask, bid and `q_alt` are null in this example because no quote or alternate was read in this session.

---

## 10. Promotion criteria

Each rule is promoted on its own test. Pass probabilities are exact binomial sums **[M]**. Until a test passes, the rule only writes shadow rows.

| Rule | Test on graded shadow rows | Chance of passing if the truth is… | If it passes |
|---|---|---|---|
| T7, status accuracy | 100 LIKELY sides, on neither night of a back-to-back, graded against the box score; at most 5 wrong names | 2% wrong: 98.5%. 7% wrong: 29%. 10% wrong: 5.8%. 15% wrong: 0.2% | Go to the leg test |
| T7, leg outcome | 200 NO Over 9.5 shadow legs on games that T7 allows and BP-85 holds; at most 16 busts | 6.9% bust: 78%. 10%: 21%. 12%: 4.6% | Put T7 to the owner with both results. A $5, one-ticket pilot (§6.4) is the suggested first step |
| T2, keep the hard veto | Next 60 confirmed dual-backup games (about 45 occur per season); 7 or more busts | 13.6% bust: 72%. 9%: 29%. 6.9%: 12% | Keep the veto. With 6 or fewer, change it to the 0.900 demotion |
| T3, unknown counts as backup | No outcome test. Promote once the shadow log shows at least 10 games where it changed the verdict and each was a true debut or a missing vendor row | | Send to the Bet Placer as a correctness fix |
| T4, weak pair | 300 confirmed weak-pair games and 600 others; weak-pair bust rate higher by at least 1.0 point | True gap 1.9 points: about 68% (normal approximation). No true gap: about 30% | Use 0.916 and the 91¢ ceiling for sizing |
| S3, NO 3+ against a backup | 150 real NO 3+ legs against a confirmed backup; at most 128 hits (85.3%) | 79.5% hit: 97%. 87%: 31%. 89%: 10% | Make S3 a placement rule |
| S4, shot shift | 800 skater-games against second-night opponents; 3+ shots rate above the ladder by at least 1.5 points, and the Brier change against the unadjusted ladder at or below zero with a date-clustered error | | Apply the shifts to ranking |
| S5, weak goalie | 300 top-tier NO 2+ legs against the weak band; hit rate below the calibrated probability by at least 2 points | | Make S5 a placement rule (same trigger as CLA-060 Rule 5) |
| All | Calibration of `p_cal_goalie` on READY booster rows: mean probability within 2 points of the hit rate on 300 rows, and Brier no worse than the base-rate Brier plus 0.0005 | | Required before any dollar cap in §6.4 is raised |

Stop rule: if any 30 consecutive READY boosters hit under 85%, freeze the shadow tiers and re-run §3 with the new games before continuing.

At about 7.4 games a night, 300 READY booster rows take roughly three months at the current pass rate. The 100 LIKELY sides arrive in about six weeks (25% of about 15 sides a night, less the 31% on either night of a back-to-back). The export of the pre-tip goalie log proposed in CLA-060 §9 would supply the status history in one step.

---

## 11. Limits

- **No sharp alt-total price was read.** Every totals result is a hit rate. Whether a book already prices a dual-backup game cannot be answered here. The DraftKings check covers 139 games with two line values.
- **The dual-backup effect is unstable:** 18.4%, 12.5% and 4.8% by season, 118 games in all, and no out-of-sample Brier gain. The 0.900 probability is a judgment between two estimates.
- **Status history is 60 graded sides** from CLA-060. The Likely error rate is known only to within 1% and 32%. T7 rests on this.
- **Skater results cover six weeks of one season** (9,875 skater-games; the real-leg tables 1,809 legs). About 80 class-by-rung cells were examined. The 3+ points and weak-goalie findings would not survive a strict multiple-comparison correction; the second-night shot finding has three seasons of team data behind it.
- **`q` is not a pure goalie measure.** It is goals against per shot behind a particular defence, shrunk. A goalie who changed teams carries his old defence in it.
- **Roles are as-of rebuilds, not the vendor file.** The production loader reads games played from one Evolving-Hockey snapshot. The two should agree on the day, but this was checked only by definition, not row by row.
- **The comment on `NHL_BACKUP_GP_SHARE` in `tail_total_boosters.py` says 40% while the constant is 0.50.** All numbers here use 0.50.
- **Team goals against in §3.3 are exact finals,** so they include empty-net goals that no goalie faced (about 0.2 per team-game).
- **The mechanism arithmetic in §3.2 and §5.4 uses Poisson approximations** with a measured rung factor. It is for scale only.
- **The prototype was not run.** Its self-test values were computed by hand from the `jq` tables.
- **Tonight's games are not graded** in this report.

---

## 12. Reproduction

Everything is in `research/claude_architect/reports/CLA-110_scripts/`; `README.md` there gives the extract programs in full and the method of each pass.

| File | Rows | Content |
|---|---:|---|
| `tg.jsonl` | 6,448 | Team-games with strictly pre-game goalie features and exact results |
| `gm.jsonl` | 3,223 | Games with both sides' features |
| `sk_legs.jsonl` | 79,000 | Skater rung legs used in §5 |
| `sk_by_goalie.jsonl` | 112 | §5.1 output |
| `sk_wf.jsonl` | 48 | §5.2 output |
| `cla110_goalie_risk_proto.py` | | Prototype, not executed |
| `README.md` | | Programs, field notes, traps |

Check values: the rolling No.1 started 55.9% of 5,968 team-games, 29.4% on a second night and 62.1% with no back-to-back, matching CLA-060 §2.4. NO Over 9.5 hit 93.0% on the 2,965 games used here, against 92.6% on all 4,535 games in CLA-084 (which also covers 2023-24 and the first five games of each team's season).
