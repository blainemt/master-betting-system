# CLA-903 — Walk-forward validation, pass 4: receiver drops, contested targets and route role

**Catalog item:** NFL-11 (`research/discovery/niche_micro_stats_catalog.md:49`). **Author:** Claude Architect, Worker 4. **Date:** 2026-12-30 (PT). **Mode:** research only. No production change, no bets, no RFQs; every stake in this report is $0.

**Verdict: REJECT for live use. Nothing is promoted.** Four forward cells are pre-registered at $0 (§8.4), and one new data pipeline (weekly differencing of the PFF snapshot) is specified so that charted drops become testable in the 2027 season.

Evidence labels: **[M]** measured in this session from files on disk; **[R]** taken from an earlier report; **[D]** derived by arithmetic from [M] or [R] numbers.

---

## 1. Summary

Six earlier NFL-11 briefs are on disk (CLA-137, 227, 322, 416, 508, 601). This pass repeats none of them. It adds five things they could not or did not do.

1. **First charted per-game drops.** A second PFF snapshot (captured Dec 27, 06:47 PT, before any Dec 27 kickoff) now sits beside the Dec 26 one. Their difference isolates the two Dec 26 games exactly: only CIN, IND, MIN and WAS rows changed, plus one 1-target correction for CHI [M]. In those games drops were 4 of 103 targets (3.9%) and 4 of 26 incompletions (15%). Season to date they are 594 of 13,531 targets (4.4%) and 14.7% of incompletions [M].
2. **Drops explain none of the real floor misses.** On the Dec 26 Kalshi ladder, 15 YES floors quoted at a mid of 85c or more went 10 for 15 (66.7% against a mean mid of 87.7%). All 5 misses were target-volume misses by receivers who ran 20 to 23 routes. Charted drops involved: 0 of 5. Contested incompletions involved: 0 of 5 [M].
3. **The role flags look strong on NO yardage ceilings, and the strength is hindsight.** Combining the three earlier shadow leads (deep role, part-time, low relative catch) gives a flagged-minus-unflagged gap of −2.2 ± 0.5 points (z −4.4) on 6,834 tight NO yardage legs, 2023–26. When each season's flag set is chosen from earlier seasons only, the gap falls to between −0.4 ± 0.6 and −1.8 ± 0.7 (z −0.7 to −2.6), and which end you get turns on a 0.1-point change in the selection cut [M]. The deep-against-shallow split did not exist in 2023–24 (+0.3 ± 1.1) and appears only in 2025–26 (−4.2 ± 1.1) [M].
4. **One part survives honest selection, below the bar.** Part-time or low-relative-catch receivers were negative in all four seasons. With 2023–24 as discovery, the 2025–26 gap is −2.0 ± 1.0 (z −2.0) on 693 flagged legs [M]. A walk-forward probability offset built from it does not improve Brier score (t −0.3) [M].
5. **Seven new pre-registered hypotheses, zero passes.** Weather × role (four), role change (two) and team depth of target × tail totals (one): none reached z 1.96 in its registered direction [M].

**90%+ YES floors and protected star floors:** calibrated before and after every split tried here; no tag moves them. **NO ceilings:** receptions null; yardage carries the tags in §5. **Tail-total and tail-spread boosters:** null. **Dabble 16-leg slips:** still no graded Dabble receiving legs on disk, so untested. **Combo multiplier efficiency:** nothing here changes which legs are worth their price; the existing 96c rule for `*PROT` YES floors is again consistent with the Dec 26 ladder.

---

## 2. Data, holdout and tooling

| Source | Content | Use |
|---|---|---|
| `CLA-601_scripts/legs601.jsonl` | 34,428 walk-forward WR/TE legs, 2023 to week 16 of 2026, ten classes; `p` = stored CLA-081 M2 rung probability; role flags under prior-season cuts; as-of twins `tw`; same-game line `act` | Main panel [R] |
| `data/raw/nfl_games.csv` | Schedule: roof, game-time temperature and wind, closing spread and total, scores | Weather and tail-total tests [M] |
| `data/_guardian_paid_feeds/pff/2026-12-26` and `/2026-12-27` `receiving_summary.csv` | Season-to-date charted receiving, 496 and 498 players | Differencing [M] |
| `data/raw/weekend_football/20261226T1820/*.json` | Kalshi `KXNFLREC` / `KXNFLRECYDS` quotes, captured Dec 26 10:25 PT | Dec 26 ladder: 448 quotes, 30 players [M] |
| `CLA-416_scripts/espn_rec_box_dec25_26.jsonl` | ESPN receiving box, Dec 25–26 | Grading [R] |

**Holdout.** No result of a game played on Dec 27, 2026 or later was read. The leg panel ends with Dec 25 games. Schedule rows are filtered to `gameday < 2026-12-27` before any score is used. The Dec 27 PFF file was checked against the Dec 26 file: the only teams with changed rows are the four that played on Dec 26. **The Dec 28 and Dec 29 PFF snapshots exist and were not opened**, because they contain Dec 27+ results.

**Missing since the earlier briefs.** Several large extracts cited by CLA-137, 227 and 416 (`jr.jsonl`, `wf_legs.jsonl`, `rec_legs_l8.jsonl`, `dec26_universe_sides.jsonl`) are no longer in their folders. `legs601.jsonl` carries everything needed from them; the Dec 26 ladder was rebuilt from the raw capture.

**Tooling.** Python and DuckDB needed approval in this runner and did not run. Every number came from inline single-line `jq` programs; the prototype in §8 is unexecuted. Programs and outputs are in `CLA-903_scripts/` (README there).

**Baseline calibration of the panel [M]** (Brier of a constant at the cell hit rate in brackets):

| Class | Legs | Hit | Rated | Brier |
|---|---:|---:|---:|---:|
| YES floor, 2+ receptions rung, rated 0.90+ | 1,665 | 93.9% | 94.0% | 0.0564 (0.0570) |
| YES floor, yardage, rated 0.90+ | 1,626 | 94.0% | 94.2% | 0.0567 (0.0566) |
| Protected star floor, receptions, rated 0.95+ | 798 | 96.5% | 97.0% | 0.0338 (0.0339) |
| Protected star floor, yardage, rated 0.95+ | 804 | 94.8% | 95.8% | 0.0495 (0.0495) |
| NO ceiling, tightest rung rated 0.90+, receptions | 6,948 | 93.7% | 93.9% | 0.0585 (0.0589) |
| NO ceiling, tightest rung rated 0.90+, yardage | 6,834 | 93.7% | 94.0% | 0.0589 (0.0592) |

---

## 3. Test A — charted drops from snapshot differencing

### 3.1 Method and cleanliness check

Per player: `Dec 27 value − Dec 26 value` for targets, receptions, drops, contested targets, contested receptions, routes, slot, wide and inline snaps. Of 498 players, 45 rows changed: CIN 11, IND 11, MIN 11, WAS 11, CHI 1 (targets −1, a chart correction) [M]. PFF receptions match the ESPN box exactly (77 of 77); PFF targets are 103 against ESPN's 108 [M]; the likely reason is that PFF leaves some uncatchable throws out of the target count (not verified here).

### 3.2 What a game of charted data looks like

| Quantity | Dec 26, two games | Season to Dec 26 |
|---|---:|---:|
| Targets | 103 | 13,531 |
| Receptions | 77 | 9,487 |
| Incompletions | 26 | 4,044 |
| Drops (share of targets) | 4 (3.9%) | 594 (4.4%) |
| Drops, share of incompletions | 15.4% | 14.7% |
| Contested targets (share of targets) | 16 (15.5%) | 2,307 (17.0%) |
| Contested catch rate | 8 of 16 | 52.5% |
| Failed contested, share of incompletions | 30.8% | 27.1% |
| Other incompletions (uncatchable, defended, thrown away) | 53.8% | 58.2% |
| Routes run; targets per route | 578; 0.178 | 76,116; 0.178 |

The four Dec 26 drops: one each by two running backs, one tight end (who still had 7 catches for 83 yards) and one reserve wide receiver with 2 targets [M].

**Reading.** A receiver with 6 targets expects 0.26 drops. Moving from the league drop rate (5.9% of catchable balls) to a poor 10% adds about 0.2 drops a game [D]. That cannot move a 2-catch or 15-yard floor by a measurable amount, which matches CLA-137's persistence finding (next-game r 0.07) from the opposite direction.

### 3.3 Dec 26 quoted ladder against the Kalshi mid

448 quotes on 30 players; 415 graded after dropping three players who did not play and quotes without a two-sided market [M].

| Leg set | Legs | Players | Hit | Mean price |
|---|---:|---:|---:|---:|
| YES floor, mid ≥ 0.85 | 15 | 8 | 66.7% | 87.7% |
| … receptions | 7 | 7 | 71.4% | 89.1% |
| … yardage | 8 | 8 | 62.5% | 86.4% |
| YES floor, mid ≥ 0.90 | 2 | 2 | 100% | 92.5% |
| NO ceiling, YES mid ≤ 0.15 | 153 | 27 | 98.7% | 93.0% |
| NO ceiling, YES mid ≤ 0.10 | 115 | 27 | 98.3% | 94.7% |
| NO ceiling, tightest per player-market | 52 | 27 | 98.1% | 89.2% |

**Miss attribution with charted data [M].**

| Missed leg (mid) | Game line | Routes | Drops | Contested incompletions | Cause |
|---|---|---:|---:|---:|---|
| CIN WR, 3+ receptions (0.855) | 1 catch on 2 targets | 23 | 0 | 0 | Volume |
| CIN WR, 30+ yards (0.88) | 3 yards | 23 | 0 | 0 | Volume |
| WAS WR, 2+ receptions (0.88) | 1 catch on 1 target | 20 | 0 | 0 | Volume |
| WAS WR, 15+ yards (0.85) | 7 yards | 20 | 0 | 0 | Volume |
| CIN WR, 50+ yards (0.865) | 5 catches on 5 targets, 30 yards | 23 | 0 | 0 | Yards per catch |

All three receivers ran a full route load. The targets did not come. Route participation was present and did not protect the floor; drops and contested catches played no part. The two NO misses were one WAS receiver's 103 yards on 6 targets (as-of depth 9.8, route rate 93%, drop rate 2.2%: no tag would have flagged him) [M].

**As-of charted traits (Dec 26 snapshot is truly as-of for these games) [M].** No YES floor at 85c+ was quoted on any receiver with a drop rate of 8% or more, so the "high-drop floor" cell has no supply. YES floors on receivers with a contested-target share of 20%+ went 2 of 6 against 8 of 9 for the rest; that is three players against five and is an anecdote. NO ceilings: flagged (depth ≥ 12, or route rate < 60%, or drop rate ≥ 8%) 73 of 73; unflagged 73 of 75.

Two games, one slate: every cell in §3.3 is descriptive.

---

## 4. Test B — weather × role (pre-registered)

Stated before the data was read. Wind ≥ 15 mph or temperature ≤ 32°F in an outdoor or open-roof game. Game-time readings stand in for forecasts, so any effect found would be an upper bound. The stored model already holds a wind flag and an indoor term; this tests the interaction with role only.

| Hypothesis | Cell | Legs (games) | Hit | Rated | Gap ± SE | Result |
|---|---|---:|---:|---:|---:|---|
| H-W1a: wind lifts deep-role NO yardage ceilings | deep, wind ≥ 15 | 98 (40) | 94.9% | 94.0% | +0.9 ± 2.1 | Right sign, null |
| H-W1b: wind hurts deep-role YES yardage floors | deep, wind ≥ 15 | 17 (13) | 94.1% | 94.5% | −0.4 ± 5.7 | Null |
| H-W2: bad weather hurts low-catch YES floors | low relative catch, wind or cold | 1–2 per cell | — | — | — | Untestable |
| H-W3: wind hurts all YES floors | receptions | 60 (39) | 93.3% | 93.6% | −0.3 ± 3.2 | Null |
| | yardage | 51 (34) | 96.1% | 94.5% | +1.6 ± 2.7 | Null |
| H-W3 (cold) | receptions | 40 (20) | 97.5% | 94.1% | +3.4 ± 2.3 | Wrong sign |
| | yardage | 36 (21) | 97.2% | 94.4% | +2.8 ± 2.7 | Wrong sign |

Deep-role NO yardage ceilings by condition: calm −1.5 ± 0.8 (1,120), indoor −1.2 ± 0.9 (763), unknown −2.4 ± 1.4 (405), wind +0.9 ± 2.1 (98), cold +1.4 ± 3.1 (68). Wind and cold together against the rest: +2.7 ± 1.9 (z 1.45) [D]. The sign fits the mechanism (deep balls need good conditions); the evidence does not reach significance. Weather is missing for 105 of 150 outdoor 2026 games, so a live version would need a forecast feed.

---

## 5. Test C — role flags on NO ceilings: dose-response, then honest selection

### 5.1 Dose-response (in sample, all four seasons)

Gap = hit rate − rated, tight NO yardage ceilings, team-game clustered SE [M].

| Depth of target (8-game window) | Legs | Gap | | Snap share | Legs | Gap | | Relative catch rate | Legs | Gap |
|---|---:|---:|---|---|---:|---:|---|---|---:|---:|
| < 6 | 1,121 | +1.1 ± 0.6 | | < 35% | 177 | −2.2 ± 2.0 | | < −8 pts | 497 | −2.8 ± 1.3 |
| 6–8 | 1,352 | +1.2 ± 0.6 | | 35–50% | 606 | −2.0 ± 1.1 | | −8 to −3 | 1,462 | −0.8 ± 0.7 |
| 8–10 | 1,215 | −1.2 ± 0.7 | | 50–65% | 1,616 | +0.1 ± 0.6 | | −3 to +3 | 2,855 | +0.2 ± 0.4 |
| 10–12 | 1,311 | −0.3 ± 0.7 | | 65–80% | 2,344 | −0.4 ± 0.5 | | +3 to +8 | 1,533 | −0.2 ± 0.6 |
| 12–14 | 1,151 | −1.4 ± 0.8 | | 80%+ | 2,004 | +0.2 ± 0.5 | | > +8 | 487 | +0.6 ± 1.0 |
| 14+ | 684 | −2.0 ± 1.0 | | | | | | | | |

Flag count gradient: 0 flags +0.8 ± 0.4 (3,497 legs); 1 flag −1.1 ± 0.5 (2,751); 2 flags −2.5 ± 1.2 (535); 3 flags −4.2 ± 4.1 (51). Flagged legs: 92.6% against 94.0% rated, Brier 0.0680; unflagged 94.7% against 93.9%, Brier 0.0503.

The same tables for NO reception ceilings are flat (flagged −0.4, unflagged −0.1; contrast −0.3 ± 0.6). The effect is yardage only, and for wide receivers only (WR contrast −2.6 ± 0.6; TE −1.0 ± 1.0).

**Not a rung artifact.** Within each rung the contrast holds: NO 75+ flagged −1.3 ± 0.7 against unflagged +1.0 ± 0.7; NO 100+ −0.7 against +0.1; NO 125+ −1.6 ± 1.0 against +1.4 ± 0.6 [M].

**It fades where we would bet.** Among legs rated 0.95+ the contrast is −0.7 ± 0.8. And as a selector it loses to the rating itself: the 3,497 unflagged legs hit 94.7%; the 3,497 highest-rated legs (rated ≥ 0.9416) hit 95.3% [M].

### 5.2 Week-clustered contrast and the selection problem

Flagged-minus-unflagged gap, clustered on season-week [M]:

| Test | Flagged legs | Contrast ± SE | z |
|---|---:|---:|---:|
| Three-flag union, 2023–26 | 3,337 | −2.2 ± 0.5 | −4.4 |
| Three-flag union, 2024–26 | 2,441 | −2.2 ± 0.6 | −3.7 |
| By season 2023 / 2024 / 2025 / 2026 | 896 / 901 / 767 / 773 | −1.9 / −0.8 / −2.8 / −3.3 | — |

That −4.4 is not usable. The three flags, and the direction "deep is bad, shallow is fine", were chosen in CLA-137 after seeing all four seasons. The per-season single-flag gaps show what a forecaster would have known at each point [M]:

| Flag | 2023 | 2024 | 2025 | 2026 |
|---|---:|---:|---:|---:|
| Deep | −1.7 ± 1.0 | −0.2 ± 0.9 | −1.1 ± 1.1 | −2.8 ± 1.2 |
| Shallow | −1.6 ± 1.1 | −0.9 ± 1.0 | +1.6 ± 0.8 | +3.1 ± 0.8 |
| Part-time | −2.9 ± 2.1 | −2.1 ± 2.0 | −3.2 ± 2.1 | −0.3 ± 1.9 |
| Low relative catch | −2.3 ± 1.9 | −2.0 ± 1.8 | −1.0 ± 1.8 | −2.2 ± 2.0 |
| High yards after catch | −3.2 ± 1.3 | −0.2 ± 1.0 | +1.0 ± 1.0 | +0.6 ± 1.0 |

After 2023, all five flags were negative, shallow as much as deep. After 2024, deep stood at −0.9 pooled and shallow at −1.2.

**Selection-honest walk-forward.** For each test season, flag a leg if it carries any flag whose pooled gap over *earlier seasons only* was −1.0 or worse. That rule picks all five flags for 2024; shallow, part-time, low relative catch and high YAC for 2025; part-time and low relative catch for 2026.

| Test season | Flagged | Unflagged | Contrast ± SE |
|---|---:|---:|---:|
| 2024 | 1,469 | 304 | −0.8 ± 1.1 |
| 2025 | 1,045 | 688 | +0.2 ± 1.2 |
| 2026 | 339 | 1,170 | −0.8 ± 1.5 |
| **Pooled 2024–26** | 2,853 | 2,162 | **−0.4 ± 0.6 (z −0.7)** |

**Sensitivity to the cut.** Deep misses the −1.0 cut by a hair in both later seasons (pooled earlier-season gaps of −0.94 and −0.99 [D]), so the result was re-run at two other cuts [M]:

| Selection cut | Flags chosen for 2024 / 2025 / 2026 | Contrast by season | Pooled 2024–26 | z |
|---|---|---|---:|---:|
| −0.9 | all five / all five / deep, part-time, low catch | −0.8 / −1.1 / −3.3 | −1.8 ± 0.7 | −2.6 |
| −1.0 | all five / all but deep / part-time, low catch | −0.8 / +0.2 / −0.8 | −0.4 ± 0.6 | −0.7 |
| −1.75 | part-time, low catch, high YAC / part-time, low catch / same | −0.6 / −3.2 / −0.8 | −1.4 ± 0.6 | −2.3 |

A result that moves from z −0.7 to z −2.6 on a 0.1-point change in the cut is not robust, and no version reaches −3.0.

**Deep against shallow** (legs carrying one or the other): 2023–24 contrast +0.3 ± 1.1; 2025–26 contrast −4.2 ± 1.1 (z −3.8, post hoc split). The depth gradient in §5.1 is a two-season pattern. It may be a real change in how yardage tails behave or in how the stored model fits later folds; it may be noise. It was not predictable from the first two seasons.

**Part-time or low relative catch** (the two flags any 2023 or 2023–24 discovery would have kept):

| Window | Flagged | Flagged gap | Contrast ± SE | z |
|---|---:|---:|---:|---:|
| 2023 | 343 | −3.0 | −2.3 ± 1.6 | −1.4 |
| 2024 | 372 | −1.9 | −1.9 ± 1.1 | −1.7 |
| 2025 | 354 | −2.1 | −3.2 ± 1.2 | −2.7 |
| 2026 | 339 | −0.6 | −0.8 ± 1.5 | −0.5 |
| Out of sample, 2025–26 | 693 | −1.3 ± 0.9 | −2.0 ± 1.0 | −2.0 |
| All four seasons | 1,408 | −1.9 ± 0.7 | −2.0 ± 0.7 | −2.9 |

On NO reception ceilings the same flag reads −1.7 ± 0.7 out of sample and −0.9 ± 0.7 over all seasons.

### 5.3 Walk-forward probability offset

Logit offsets for flagged and unflagged legs, fitted on seasons before the test season, scored on 2024, 2025 and 2026 [M]. Change in Brier × 10⁴ (negative is better), week-clustered:

| Class | 2024 | 2025 | 2026 | Pooled | t |
|---|---:|---:|---:|---:|---:|
| NO yardage ceilings (5,015 test legs) | +1.3 ± 2.0 | −0.2 ± 1.3 | −2.3 ± 1.5 | −0.3 ± 1.0 | −0.3 |
| NO reception ceilings (5,128) | −1.3 ± 0.7 | +6.2 ± 1.2 | −0.0 ± 0.4 | +1.7 ± 0.7 | +2.4 (worse) |

Pooled test legs, yardage: flagged hit 92.8%, rated 93.9%, offset 92.2%; unflagged hit 94.9%, rated 93.8%, offset 93.9%. A one-point calibration shift at 94% is worth about 1 × 10⁻⁴ of Brier, inside the noise; Brier cannot see it. The hit-rate contrast in §5.2 is the sharper instrument, and it says z −2.0.

### 5.4 YES floors under the same flags

| Class | Flagged legs | Hit vs rated | Unflagged legs | Hit vs rated |
|---|---:|---|---:|---|
| YES floor, receptions | 377 | 93.1% vs 93.0% | 1,288 | 94.2% vs 94.3% |
| YES floor, yardage | 550 | 92.9% vs 93.7% | 1,076 | 94.5% vs 94.4% |
| Star floor, receptions | 122 | 95.1% vs 96.9% | 676 | 96.7% vs 97.1% |
| Star floor, yardage | 203 | 93.6% vs 95.7% | 601 | 95.2% vs 95.8% |

No cell is two standard errors from its rating. Deep-role yardage floors by season: +2.0, −2.0, −6.3, +0.3. One depth cell looks striking and is not: yardage floors on receivers with depth under 6 hit 81 of 82 against 93.4% rated; the exact binomial tail is 0.025, about z 2.0 [D].

---

## 6. Test D — role change (pre-registered)

Role change = last game's snap share minus the 8-game window share. The stored model already holds a snap trend and last snap share as main effects.

| Hypothesis | Cell | Legs | Gap ± SE | Result |
|---|---|---:|---:|---|
| H-R1: shrinking role (≤ −15 pts) hurts YES floors | receptions | 75 | +0.7 ± 2.5 | Wrong sign, null |
| | yardage | 81 | +1.1 ± 2.4 | Wrong sign, null |
| H-R2: growing role (≥ +15 pts) hurts NO ceilings | receptions | 860 | −1.7 ± 0.9 | Right sign, z −1.9 |
| | yardage | 840 | −1.0 ± 0.9 | Right sign, z −1.1 |

Post hoc: NO yardage ceilings are below rating at both ends (shrinking −1.6 ± 0.9, growing −1.0 ± 0.9) and above it when the role is flat (+0.7 ± 0.5, 2,205 legs). An unstable role may widen the outcome distribution in both directions. Logged as a shadow field, not a rule.

---

## 7. Test E — tail-total and tail-spread boosters (pre-registered)

**H-T1:** games between two deep-throwing offenses have fatter total tails, so tail-total boosters hit less. Team twin = target-share-weighted 8-game depth of target of the team's WR/TE in the panel (covers 59% of team target share); game value = mean of the two teams. 977 games, 2023 to Dec 26, 2026 [M].

| Combined depth tercile | Games | NO Over (close + 13.5) | YES Over (close − 13.5) | Favourite within spread + 13.5 | Favourite within spread + 20.5 | SD of total − close |
|---|---:|---:|---:|---:|---:|---:|
| Shallow third (< 9.26) | 325 | 83.7% | 88.0% | 83.4% | 94.2% | 12.8 |
| Middle | 326 | 81.9% | 85.3% | 82.8% | 92.0% | 13.7 |
| Deep third (≥ 10.16) | 326 | 84.0% | 88.0% | 83.1% | 93.3% | 12.4 |
| All | 977 | 83.2% | 87.1% | 83.1% | 93.1% | 13.0 |

With prior-season cuts on 2024–26 (721 games): deep third 83.7% / 86.2% / 92.9% on 196 games; shallow third 84.0% / 88.4% / 94.9% on 275. Each tercile rate carries about ±2 points. **H-T1 is rejected**: the deep third has the narrowest total error, not the widest. Receiver role says nothing about tail totals or tail spreads. CLA-137's one watch cell (both teams catching cold, favourite within spread + 21: 318 of 328) is unchanged and untested here; its inputs were among the missing extracts.

---

## 8. Deliverables

### 8.1 Feature definitions

| Field | Definition | As-of rule |
|---|---|---|
| `adot8` | Air yards ÷ targets over the player's last 8 games (same or previous season); needs ≥ 4 games and ≥ 15 targets | Games strictly before kickoff |
| `snsh8` | Mean offensive snap share over the same window | Same |
| `crel8` | Catch rate minus the depth-expected catch rate, relative to team-mates (CLA-137 definition) | Same |
| `part` | `snsh8` below the 10th percentile of earlier seasons, by position | Cuts from seasons before the test season |
| `lowrel` | `crel8` below the 10th percentile of earlier seasons | Same |
| `deep` / `shallow` | `adot8` top / bottom third of earlier seasons, by position | Same |
| `tag_pl` | `part or lowrel` (the selection-honest tag, §5.2) | — |
| `role_chg` | Last-game snap share − `snsh8`; `unstable` when the absolute value is ≥ 0.15 | Same |
| `g_routes`, `g_targets`, `g_drops`, `g_ctgt`, `g_crec`, `g_slot`, `g_wide` | Weekly charted counts = PFF snapshot after the week − snapshot before it | See guards below |
| `drop_rate_asof` | `(drops + 0.059 × 140) ÷ (receptions + drops + 140)` from the snapshot captured before kickoff. The prior weight 140 catchable balls follows from CLA-137's block-to-block correlation of 0.18 at roughly 30 catchable balls per block [D] | Snapshot time < kickoff |
| `ct_share_asof` | Contested targets ÷ targets, same snapshot, shrunk to 0.17 with weight 60 targets | Same |

**Differencing guards (fail closed):**
1. Both snapshots must be captured before the first kickoff of the next slate; otherwise the difference mixes two slates.
2. Only teams that played between the two captures may change. Any other team's row moving by more than 1 target marks the pair `late_correction` and the pair is skipped.
3. A player's `player_game_count` may rise by 0 or 1. Anything else marks the row `count_jump`.
4. Negative differences in targets, routes or drops mark the row `negative_delta`.

### 8.2 Prototype (Python, unexecuted)

```python
import csv

LEAGUE_DROP, K_DROP = 0.059, 140.0      # shrinkage prior, see 8.1
LEAGUE_CT, K_CT = 0.17, 60.0
NUM = ["targets", "receptions", "drops", "contested_targets",
       "contested_receptions", "routes", "slot_snaps", "wide_snaps",
       "player_game_count"]

def load(path):
    with open(path, newline="") as fh:
        return {r["player_id"]: r for r in csv.DictReader(fh)}

def f(row, key):
    try:
        return float(row.get(key) or 0)
    except ValueError:
        return 0.0

def weekly_diff(prev_path, cur_path, teams_played):
    """Charted per-week counts. teams_played: PFF team codes that played
    between the two capture times."""
    prev, cur = load(prev_path), load(cur_path)
    rows, late = [], False
    for pid, c in cur.items():
        p = prev.get(pid, {})
        d = {k: f(c, k) - f(p, k) for k in NUM}
        if not any(d.values()):
            continue
        flag = "ok"
        if c["team_name"] not in teams_played:
            if abs(d["targets"]) > 1:
                late = True
            flag = "late_correction"
        elif d["player_game_count"] not in (0.0, 1.0):
            flag = "count_jump"
        elif min(d["targets"], d["routes"], d["drops"]) < 0:
            flag = "negative_delta"
        rows.append({"player_id": pid, "team": c["team_name"],
                     "position": c["position"], "flag": flag, **d})
    return {"pair_ok": not late, "rows": rows}

def asof_rates(snapshot_row):
    rec, drops = f(snapshot_row, "receptions"), f(snapshot_row, "drops")
    tgt, ct = f(snapshot_row, "targets"), f(snapshot_row, "contested_targets")
    return {
        "drop_rate_asof": (drops + LEAGUE_DROP * K_DROP) / (rec + drops + K_DROP),
        "ct_share_asof": (ct + LEAGUE_CT * K_CT) / (tgt + K_CT),
    }

def role_tags(adot8, snsh8, crel8, last_snap, cuts):
    """cuts: dict from earlier seasons only, by position."""
    part = snsh8 is not None and snsh8 < cuts["snsh_p10"]
    lowrel = crel8 is not None and crel8 < cuts["crel_p10"]
    return {
        "part": part, "lowrel": lowrel, "tag_pl": part or lowrel,
        "deep": adot8 is not None and adot8 >= cuts["adot_p67"],
        "shallow": adot8 is not None and adot8 <= cuts["adot_p33"],
        "unstable": (last_snap is not None and snsh8 is not None
                     and abs(last_snap - snsh8) >= 0.15),
    }

def miss_attribution(market, rung, g):
    """Post-mortem label for a missed YES floor. g: weekly charted row + box."""
    if g["targets"] <= 2 or g["targets"] < 0.6 * g["usual_targets"]:
        return "volume"
    if market == "rec" and g["receptions"] + g["drops"] >= rung:
        return "drop"
    if market == "rec" and g["receptions"] + (g["contested_targets"]
                                              - g["contested_receptions"]) >= rung:
        return "contested"
    return "yards_per_catch" if market == "recy" else "catch_other"
```

The tags never change a probability, a gate or a stake. The only behavioural use allowed in shadow is a tie-break inside an existing rule: when a NO yardage ceiling's safer rung is at its exposure cap and the builder switches to a different player (never to a tighter rung), it may prefer a candidate without `tag_pl`. That preference is logged, not enforced.

### 8.3 Shadow output schema `cla903.nfl11.wk.v1`

One row per quoted receiving leg per capture:

```json
{
  "schema": "cla903.nfl11.wk.v1",
  "captured_at_utc": "2027-09-12T15:25:00Z",
  "ticker": "KXNFLRECYDS-27SEP12AAABBB-AAAPLAYER11-100",
  "side": "no",
  "protected": false,
  "kickoff_utc": "2027-09-12T17:00:00Z",
  "bid": 0.92, "ask": 0.94, "mid": 0.93, "width": 0.02,
  "model_p": 0.941,
  "player_id": "00-0000000", "position": "WR", "team": "AAA",
  "adot8": 13.1, "snsh8": 0.44, "crel8": -0.09, "role_chg": 0.02,
  "part": false, "lowrel": true, "deep": true, "shallow": false,
  "tag_pl": true, "unstable": false,
  "drop_rate_asof": 0.064, "ct_share_asof": 0.21,
  "pff_snapshot_date": "2027-09-11", "pff_pair_ok": true,
  "wind_forecast_mph": 9, "temp_forecast_f": 71, "roof": "outdoors",
  "result": null, "graded_at_utc": null,
  "g_targets": null, "g_routes": null, "g_drops": null,
  "g_ctgt": null, "g_crec": null, "miss_label": null
}
```

`result`, the `g_*` fields and `miss_label` are filled after settlement from the next snapshot pair. YES player props appear only as `*PROT` tickers with `protected: true`.

### 8.4 Promotion and kill criteria (forward, against the Kalshi mid)

| ID | Claim | Promote when | Kill when |
|---|---|---|---|
| P1 | `tag_pl` NO yardage ceilings at mid ≥ 0.90 hit below their mid | Flagged legs ≥ 2.0 points below mid, week-clustered t ≤ −3.0, on ≥ 1,400 flagged player-game legs over ≥ 30 weeks; unflagged within ±1.5 of mid | Gap inside ±1.0 after 700 flagged legs |
| P2 | Deep-role NO yardage ceilings hit below shallow-role ones | 2027–28 contrast ≤ −2.5 with t ≤ −3.0 | 2027 contrast ≥ −1.0 |
| P3 | Charted `drop_rate_asof` top decile lowers `*PROT` YES floors at mid ≥ 0.96 | Gap ≤ −3 points, t ≤ −3.0, ≥ 300 legs, after ≥ 8 clean weekly pairs | Week-to-week correlation of per-game drop rate below 0.10 over the first 8 pairs |
| P4 | Unstable role widens NO yardage tails | Both ends ≥ 1.5 below mid, pooled t ≤ −3.0, ≥ 1,500 legs | Either end at or above mid after 800 legs |

All four run at $0. Every variant goes in the multiple-testing ledger. One untouched holdout stays in force: Dec 27, 2026 onward.

### 8.5 Time to a decision [D]

Per-leg SD at a 94% base is 0.2375. Legs needed for t = 3.0 at a true gap δ: `(0.7125 ÷ δ)²`.

| Claim | Gap assumed | Legs needed | Supply | Earliest decision |
|---|---:|---:|---|---|
| `tag_pl`, full-sample gap | 1.9 pts | 1,406 | ~350 model legs a season | 4 seasons against the model |
| `tag_pl`, out-of-sample gap | 1.3 pts | 3,004 | same | 8.5 seasons |
| Deep vs shallow, 2025–26 size | 4.2 pts, SE ~1.5 a season | — | ~1,100 legs a season | t 2.8 after 2027, 4.0 after 2028 |
| Fresh vacancy × team-total drop (CLA-601) | 3.9 pts | 334 | 56 legs a season | 6 seasons |

Against the Kalshi mid, supply is larger if every game is captured: Dec 26 showed 27 quoted players in two games, so roughly 1,800 flagged-or-not player-games a season per market. P1 could then close in about two seasons. None of these can reach the bar during the 2026 playoffs.

---

## 9. Leg-type scorecard for this pass

| Leg type | Result |
|---|---|
| 90%+ YES floors (`*PROT`) | Calibrated (93.9% vs 94.0%; 94.0% vs 94.2%). No weather, role-change or flag split moves them. Real ladder: floors under 90c went 8 of 13; the two at 90c+ hit |
| Protected star floors | 96.5% vs 97.0% and 94.8% vs 95.8%; flagged cells within noise |
| Right-tail breakouts | The mirror of §5: part-time and low-catch receivers breached their tight yardage ceiling 7.8% of the time against 5.9% rated (1,408 legs, all four seasons). Shadow only |
| NO ceilings | Receptions null. Yardage: `tag_pl` −2.0 ± 1.0 out of sample; offset fails Brier |
| Tail-total / tail-spread boosters | Null (§7) |
| Dabble 16-leg slips | No graded Dabble receiving legs on disk; untested. A slip stays exactly 16 legs |
| Combo multiplier efficiency | No new lever. Selecting by rating beats selecting by flag (§5.1) |
| Pre-bet audit | Add the §8.3 fields to the quote capture; display only |
| Post-mortem audit | `miss_label` from charted weekly counts replaces the box-score guess; first labelled slate is Dec 26 (5 of 5 non-catch causes) |

---

## 10. Multiple testing and limitations

- **Looks this pass:** about 490 cells. Pre-registered directional tests: 13 cells across 7 hypotheses; 0 passed at z 1.96. Across the NFL-11 briefs the count is above 1,200 (CLA-137, 508 and 601 alone report about 650), which puts a Bonferroni bar near z 4.1 [D].
- The only number above that bar (−4.4, §5.2) used flags and a direction chosen on the same seasons. Its selection-honest versions run from −0.7 to −2.6.
- **Everything in §4–§7 is against the stored model, not the market.** The only market comparison is two games on one day.
- Weather readings are game-time, not forecasts, and are missing for most of 2026.
- The team depth twin in §7 covers 59% of team targets (WR and TE in the panel only).
- The Dec 26 ladder was captured about three hours before the first of its two kickoffs; mids may have moved.
- Clustered standard errors understate uncertainty in cells that hit near 100%; exact binomial tails are used where quoted.
- The prototype in §8.2 has not been run.

---

## 11. Files

`research/claude_architect/reports/CLA-903_scripts/`:

| File | Rows | Content |
|---|---:|---|
| `legs903.jsonl` | 34,428 | `legs601` slimmed, plus roof, temperature, wind and weather bucket `wx` |
| `pffd.jsonl` | 498 | Per player: Dec 26 as-of charted totals `a{}` and Dec 26-game differences `d*` |
| `dec26_ladder.jsonl` | 448 | Kalshi receiving quotes for the two Dec 26 games + box outcome + charted game line + as-of traits |
| `games903.jsonl` | 977 | Game table: closing total and spread, result, each team's as-of depth twin |
| `t1_weather_role.json` | 4 | Weather × role cells |
| `t2_dec26_cells.json` | 1 | Dec 26 ladder cells and miss lists |
| `t4_dose_response.json` | 4 | Depth, snap-share, catch and role-change bins; flags by season |
| `t6_union_wf.json`, `t6b_union_cells.json` | 2 + 2 | Walk-forward offsets; flag-count gradient, same-size comparison |
| `t7_contrast.json` | 2 | Week-clustered contrasts, rung check, five flags by season |
| `t8_selection_honest.json` | 2 | Selection-honest walk-forward; deep vs shallow by period |
| `t8b_selection_sensitivity.json` | 1 | The same contrast at selection cuts −0.9 and −1.75; hit rates for the part-time or low-catch tag |
| `t9_tail_totals.json` | 1 | Tail-total and tail-spread rates by depth tercile |
| `README.md` | — | Programs as run |
