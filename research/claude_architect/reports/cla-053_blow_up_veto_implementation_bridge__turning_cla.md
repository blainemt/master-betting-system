# CLA-053 — Blow-Up Veto Implementation Bridge: turning the CLA-007 lock-first survival spec into gate checks

**Author:** Claude Architect (Worker 4) · **Date:** Sat Dec 26 2026 (PT) · **Status:** research and spec only. No production file was edited, no database was opened, no daemon was touched, nothing was placed, nothing was pushed. Code in this report is proposed text.

---

## Executive summary

1. **Ship all six vetoes as a logged shadow stage first. Only two of them have evidence that would justify blocking, and only for lock tickets.** I tested each veto condition on 12,637 graded pregame NBA legs (17 dates, Dec 3–25) joined to the last forecast snapshot before tip and to 344 box scores. Results below are hit rate minus ask, flagged versus unflagged, with date-clustered jackknife standard errors.

| Veto | Flag tested | Share of legs flagged | Flagged minus unflagged (hit − ask) | Verdict |
|---|---|---|---|---|
| Fragile ceiling NO | Fails the last-20-game ceiling test of CLA-007 §6.5 | 86% of lock-band NO legs fail | Pass legs **+2.6pp ± 1.1** better (96.1% hit vs 93.8% ask, n=280) | Candidate lock-eligibility rule |
| Minutes volatility | NO leg, last-10 minutes SD ≥ 5.7 | 26% of NO legs at ask 0.85–0.97 | **−3.5pp ± 1.0** (87.4% hit vs 90.5% ask, n=985) | Candidate block for lock NO legs |
| Injury uncertainty | ≥ 1 unresolved 20-minute player in the game | 30% | −0.6pp ± 1.2 (NO), +0.2pp ± 1.5 (YES) | No mean effect; fatter per-game tail. Log and warn |
| Blowout bench risk | YES leg, underdog by 8+ or blowout prob ≥ 0.30 | 10% and 27% of YES legs | +1.7pp ± 3.1 and +3.3pp ± 2.0 (wrong sign) | Log only; no pregame signal |
| High-variance stats | Threes; high coefficient of variation | — | Threes NO +1.5pp ± 1.2; high-CV legs at or above ask | Log only; existing vetoes already cover the family |
| Goalie unconfirmed | Either starter not CONFIRMED | — | Not testable here | Already enforced fail-closed (BP-85); add reason codes and an age check |

2. **A new owner rule (BP-87) landed in the gate while this report was being written, and it overlaps the ceiling veto.** At 3:17 PM PT another process added BP-87 to the working tree of both production files (not committed; I did not touch them). Its rule 3 allows an NBA rebounds or points NO leg only at a fixed rung (16+ rebounds, 35+ points) with ask and model both at 0.92 or higher. On the panel that passes **3 of 4,282** rebounds and points NO legs, and none of the 370 placed on Dec 26. It also refuses the 146 lock-band legs that pass the player-relative ceiling test and hit 96.6% against a 93.9% ask. With threes NO already vetoed at 0.80+, the only NO legs left at lock prices are assists, which ran 1.7pp under their ask (n=451). §3A has the numbers; the recommendation is to shadow-log the player-relative test alongside BP-87, not to change BP-87.
3. **The CLA-007 ceiling veto has now had its first test, and it is the strongest positive result.** CLA-007 could not reach game logs. With box scores, NO legs priced 0.90–0.97 that pass the empirical veto (line above the L20 max, never reached, at most one near miss, 12+ games) hit 96.1% against a 93.8% ask. Legs that fail hit 92.3% against 92.7%. Only 13.8% of lock-band NO legs pass, about 16 per slate date.
4. **Minutes volatility is a new finding and it is one-sided.** NO legs on players whose last-10 minutes SD is 5.7 or more hit 3.1pp under their ask; YES legs show nothing (−0.4pp ± 2.0). Mechanism check: 40% of NO misses came with the player logging 4+ minutes above projection, and those legs missed 17.6% of the time against 7.7% otherwise.
5. **The injury-uncertainty veto does not pick losers on average.** The market prices unresolved starters correctly in this sample. What changes is dispersion: per-game excess miss rate has an SD of 5.6pp in flagged games against 4.1pp in clean games, and games with a 10pp+ excess were 2 of 34 against 1 of 75. That is a variance rule for long tickets, not an edge rule, and the report scopes it that way.
6. **Protected Picks remove about one tenth of a YES leg's failure mass and nothing else.** BP-87 makes protected YES the default ticket strategy, so this is now the main case. Of 153 YES misses at ask 0.85–0.97, 15 (9.8%) came with the player logging under half his projected minutes; 107 (69.9%) came with normal minutes. A protected YES leg therefore earns a survival credit of at most 0.7pp and keeps every performance veto. On Dec 26, 297 protected YES leg-placements averaged a 0.938 ask; the three protected tickets had ask products of 0.40%, 0.17% and 0.07%.
7. **Dec 26 replay.** All four NO legs graded as losses so far (Clingan 14+ reb, Dybantsa 25+ pts, Reid 25+ pts, Daniels 12+ reb) fail the ceiling veto and sit in injury-flagged games. That is weak evidence on its own, because 93.7% of the day's NO placements fail the ceiling veto and 72.9% of matched legs were injury-flagged at fill time.
8. **The code change is small and cannot block in shadow mode.** One new pure module (`research/live_snipe/blowup_veto.py`), one feature builder, a 25-line hook in `validate_pregame_ticket`, and pass-through parameters in `scripts/place_combo.py`. Default mode is `off`; `shadow` writes warnings and metrics only, and the hook discards any refusal or exception from the stage while in that mode. §7 has the diffs, §8 has 31 test cases, §9 has the rollout with pre-registered promotion and kill criteria.
9. **Everything quantitative here is exploratory.** Seventeen December dates, about 70 contrasts examined, thresholds chosen after looking. Only the minutes-volatility result is near a multiplicity-adjusted bar. §9.4 gives the number of fresh dates each rule needs.

---

## 0. Scope, labels and session limits

**Status.** Spec and implementation bridge. The only files written are this report and derived extracts under `research/claude_architect/reports/CLA-053_scripts/`.

**Two code states are referenced, because the production files changed during the session.**

| State | `preplacement_gate.py` | `place_combo.py` | Used for |
|---|---|---|---|
| HEAD `eeba3693c`, as read at about 3:05 PM PT | 3,451 lines | 2,362 lines | Every line number in §1 and §4 |
| Working tree after 3:17–3:18 PM PT (uncommitted BP-87 edit by another process; file times 15:17:59 and 15:18:09) | 3,975 lines (+524) | 2,439 lines (+77) | The diff anchors in §7.2 and §7.3, and §3A |

I did not modify either file; `git diff --stat` shows the 601 added lines and they carry BP-87 comments dated 3:08 PM PT. BP-87 inserted code inside `validate_pregame_ticket` and at the end of the gate file, so line numbers above about 2,060 in the gate differ between the two states. I read the BP-87 block only in part (gate lines 2350–2411, 3486–3555 and 3798–3877). CLA-007 cited HEAD `51733de8d`, which predates both BP-85 and BP-87.

**Evidence labels** (same as CLA-007).

| Label | Meaning |
|---|---|
| **[V]** | Verified by reading the cited file or code in this session |
| **[X]** | Exploratory computation run in this session on derived files that earlier studies have already examined. Descriptive, not out-of-sample |
| **[C]** | Closed-form arithmetic |
| **[H]** | Hypothesis or design choice that must pass §9 before it is trusted |
| **[P]** | Prior from general knowledge or another report, not checked here |

**Terms.** A NO leg on "N+" wins when the stat is N − 1 or lower. *Band* means 0.85 ≤ ask < 0.97; *lock band* means 0.90 ≤ ask < 0.97. *Unresolved* means a forecast status of Questionable or Day-To-Day (the only non-final statuses present in the December forecast files; Doubtful and GTD are included in the rule for completeness). *u* is the count of other unresolved players in the leg's game who are projected for 20+ minutes.

**Data used.** Derived files only: `research/forward_tracker/log.jsonl` and `results.jsonl`; `data/predictions/nba_2026-12-*.json` (126 files, 31,760 player-snapshot rows); `data/raw/nba_v2/summary/*.json` (344 final games, Oct 20 – Dec 25, 7,606 player box rows); `data/real_kalshi_combos.jsonl` (Dec 26 rows only); `research/nhl/near_tip/nhl_near_tip_2026-12-26.json`. No SQLite file, WAL or SHM file was opened.

**Session limits.**

- Python and DuckDB were not available in this runner. Every number was computed with `jq` over JSON and JSONL; the programs are reproducible from Appendix B. There is no bootstrap: uncertainty is a delete-one-date jackknife over the 17 tip dates, reported as ± one standard error.
- The odds parquet files were not read, so nothing here uses sportsbook lines.
- The box-score set covers 344 games, roughly three quarters of the season to date, so "last 20 games" means the last 20 available games.
- One Dec 26 ledger row (`blaine_manual_20261226_VKA5VBCUX`) has a non-string ticker and was skipped by the replay.

---

## 1. What the gate already does about each blow-up source [V]

| Brief item | Existing check | File and line | Gap this report fills |
|---|---|---|---|
| Injury uncertainty | Own player or same-team starter Out in forecast but not in the fresh pull, and the reverse (late scratch) | `scripts/place_combo.py:775-823` | Looks only at *Out*. A Questionable or Day-To-Day starter who is assumed to play is invisible (CLA-007 hole 2) |
| | Forecast fetched at most 90 minutes before tip | `scripts/place_combo.py:825-851` | Covers the forecast, not the injury snapshot the forecast used |
| | BP-85 late-news gate: placement inside T−90, newest injury report issued inside that window and at most 120 minutes old | `preplacement_gate.py:3335-3451` | Checks that a report exists and is fresh. It does not read the statuses |
| Minutes volatility | None | — | New |
| Blowout bench risk | None in the gate. `engine/blowout.py` adjusts the forecast (CLA-021) | — | New, log only |
| Goalie unconfirmed | Both NHL starters must be CONFIRMED, fail-closed, owner override only | `preplacement_gate.py:3323-3332`, `:3435-3441` | No reason-code family, no age check on the goalie observation, no distinction by leg type |
| High-variance stats | KXNBA3PT NO at ask or mid ≥ 0.80 refused (BP-59); CoS-094 low-count NO quarantine | `preplacement_gate.py:336-350`, `:1813` | Steals, blocks and combined stocks are not classed |
| Fragile ceiling NO | At HEAD: none (`model_p ≥ 0.80` and `model_p ≥ ask` only). In the working tree since 3:17 PM PT: BP-87 rule 3, a fixed-rung rule for rebounds and points NO (§3A) | `preplacement_gate.py:2114`, `:2123-2132`; working tree `:3507-3517`, `:3804-3839` | New: the player-relative CLA-007 §6.5 veto, logged alongside BP-87 |
| Protected Picks | YES legs are moved to `*PROT` when the market is supplied; unmodeled PROT YES filler is refused | `place_combo.py:1111-1147`; `preplacement_gate.py:379-381`, `:2134-2136` | No rule says what protection does and does not excuse |

Two facts about the code shape the design:

- The gate module "makes NO network calls, places NO orders, and writes NO files" (`preplacement_gate.py:3-5`). The veto logic therefore stays pure and reads precomputed features; the shadow log is written by the caller.
- `GateResult.warn` never changes `allowed` (`preplacement_gate.py:177-179`). Shadow mode uses only `warn` and `metrics`, so it cannot block by construction.

---

## 2. Evidence: each veto condition tested on graded legs [X]

### 2.1 Panel

- **Base.** Last pre-tip snapshot per (ticker, side) from the forward tracker, NBA only: 14,341 graded legs over 17 tip dates, the same count CLA-007 reports.
- **Forecast join.** Each leg is joined, by game id and player name, to the newest prediction file fetched before that game's tip: 13,215 legs match (92.1%). Snapshot age at tip: minimum 14 minutes, median 45, maximum 83. After the spread ≤ 0.05 filter: **12,637 legs** (8,140 NO, 4,497 YES); 5,767 in the band.
- **Box join.** 10,685 of the 13,215 legs have the realized box line. The realized stat agrees with the settled result on 10,683 of them, which validates both joins. 11,918 legs have 12 or more prior games available.
- **Metric.** Hit rate minus mean ask. The comparison "flagged minus unflagged" is the difference of that quantity between the two groups.

### 2.2 Injury uncertainty (unresolved starters in the game)

109 games; 34 had at least one unresolved 20-minute player at the last pre-tip snapshot. 30.5% of legs sit in such a game.

| Side | u | n | Hit | Ask | Hit − ask |
|---|---|---|---|---|---|
| NO | 0 | 5,634 | 83.7% | 84.0% | −0.3 |
| NO | 1 | 1,791 | 83.5% | 84.3% | −0.8 |
| NO | 2+ | 715 | 83.1% | 84.3% | −1.2 |
| YES | 0 | 3,161 | 81.5% | 82.3% | −0.9 |
| YES | 1 | 967 | 82.6% | 82.1% | +0.5 |
| YES | 2+ | 369 | 78.9% | 82.6% | −3.7 |

| Contrast (flagged minus unflagged) | Difference | ± SE | n flagged |
|---|---|---|---|
| NO, any unresolved player in game | −0.6pp | 1.2 | 2,506 |
| NO, band only | +0.1pp | 1.4 | 1,219 |
| NO, unresolved **teammate** | −1.6pp | 1.3 | 1,293 |
| NO, unresolved opponent | +1.0pp | 1.6 | 1,353 |
| NO assists, unresolved teammate | −3.4pp | 2.2 | 249 |
| NO rebounds, unresolved opponent | −0.6pp | 2.7 | 355 |
| YES, any unresolved player in game | +0.2pp | 1.5 | 1,336 |
| NO, gate-eligible legs only (model ≥ 0.80, model and calibrated p ≥ ask) | +1.9pp | 1.7 | 484 |
| NO, ask 0.70–0.85 | −1.0pp | 2.0 | 969 |

Readings:

- No contrast reaches two standard errors. The direction is as expected for NO legs with an unresolved teammate (−1.6pp) and largest for assists, but the sample cannot separate it from zero.
- Among gate-eligible NO legs the flagged group did slightly *better*. The veto would not have improved the mean hit rate of what the gate passes.
- The leg's own status (102 NO and 65 YES legs with the player himself listed) shows +1.8pp and +3.0pp, on tiny samples.

**The tail is different.** Per game, band legs, excess miss rate = (misses − Σ(1 − ask)) / legs:

| Games | n games | Legs | Miss rate | Expected | SD of excess | p95 excess | Max excess | Games with excess ≥ 10pp |
|---|---|---|---|---|---|---|---|---|
| No unresolved starter | 75 | 3,951 | 10.4% | 9.8% | 4.1pp | 7.0pp | 13.5pp | 1 (1.3%) |
| ≥ 1 unresolved starter | 34 | 1,816 | 9.9% | 9.8% | 5.6pp | 8.6pp | 16.7pp | 2 (5.9%) |

Legs per game are equal in the two groups (53), so the variance ratio of 1.87 is not a sample-size artefact. It rests on 34 games and three blow-up games in total, so it is suggestive only.

**Mechanism.** Realized minus projected minutes, one row per player-game:

| Group | n | SD | P(≥ +4 min) | P(≥ +6 min) | P(≤ −6 min) | P(< half of projection) |
|---|---|---|---|---|---|---|
| No unresolved player in game | 719 | 5.5 | 23.2% | 12.1% | 11.7% | 1.9% |
| Unresolved teammate | 185 | 6.0 | 27.0% | 16.8% | 12.4% | 3.8% |
| Unresolved opponent only | 170 | 6.1 | 22.9% | 11.2% | 15.9% | 1.8% |

An unresolved teammate raises the chance of a 6-minute overshoot from 12.1% to 16.8% (difference 4.7pp, SE 3.0pp). The direction supports the CLA-007 story; the size is not established.

**Conclusion.** Unresolved starters are a dispersion risk, priced correctly on average. The veto belongs on tickets whose objective is survival, as a per-game information gate, and it should be logged everywhere else.

### 2.3 Minutes volatility

Feature: sample SD of the player's minutes over his last 10 available games before tip (at least 5 required). Panel quantiles: 3.1 / 3.8 / 4.6 / 5.7 / 7.2 minutes at the 10th / 25th / 50th / 75th / 90th percentile.

| Side | L10 minutes SD | n | Hit | Ask | Hit − ask |
|---|---|---|---|---|---|
| NO | < 3.8 | 936 | 91.1% | 90.3% | +0.8 |
| NO | 3.8–5.7 | 1,933 | 90.7% | 90.5% | +0.2 |
| NO | 5.7–7.2 | 645 | 87.4% | 90.5% | −3.1 |
| NO | ≥ 7.2 | 340 | 87.4% | 90.4% | −3.1 |
| YES | < 3.8 | 530 | 90.8% | 89.8% | +0.9 |
| YES | 3.8–5.7 | 961 | 88.9% | 89.7% | −0.8 |
| YES | 5.7–7.2 | 235 | 88.9% | 89.7% | −0.7 |
| YES | ≥ 7.2 | 131 | 89.3% | 89.6% | −0.3 |

- NO legs, SD ≥ 5.7 against the rest: **−3.5pp ± 1.0** (985 against 2,869 legs). A t interval on 16 degrees of freedom is −5.6 to −1.4.
- YES legs: −0.4pp ± 2.0. Nothing.
- The model rates both NO groups the same (0.873 to 0.877), and so does the market (0.904 to 0.905). Neither prices minutes volatility on the NO side.

Things that do **not** work as a minutes-risk proxy:

| Candidate | Result |
|---|---|
| Projected minutes level (< 22, 22–28, 28–33, ≥ 33) | NO: −0.9, −1.3, +0.6, −1.3. No pattern |
| Projection drift before tip | The tracker's projected minutes changed for fewer than 5% of 1,587 player-games (largest move 1.4 minutes). Unusable |
| Forecast history under 15 games | NO +0.7 (n=230); YES −3.6 (n=95). Too small |
| Snapshot older than 60 minutes at tip | NO −0.2 ± 1.5; YES −1.4 ± 1.3 |

### 2.4 Blowout bench risk

Inputs are the forecast's own `blowout_prob` and signed `blowout_spread` (positive read as underdog; this sign convention is inferred from two examples, not from the code).

| Side | Group | n | Hit − ask |
|---|---|---|---|
| YES | Underdog by 8+ | 169 | +1.3 |
| YES | Favourite by 8+ | 282 | +2.6 |
| YES | Spread inside ±8 | 1,199 | −1.2 |
| YES | Blowout prob ≥ 0.35 | 261 | +2.1 |
| NO | Underdog by 8+ | 297 | −0.9 |
| NO | Favourite by 8+ | 627 | +0.1 |
| NO | Blowout prob ≥ 0.35 | 536 | −0.8 |

Contrasts: YES underdog 8+ against the rest +1.7pp ± 3.1; YES blowout prob ≥ 0.30 +3.3pp ± 2.0; NO favourite 8+ +0.7pp ± 1.5. The YES results have the wrong sign for a bench-risk veto.

Realized state does matter: 20.9% of YES misses happened in games decided by 20 or more, against 14.5% of all YES legs. That matches CLA-021, which found a 5–11pp effect once the blowout is known and none from the pregame spread (ΔBrier +0.00000). A pregame blowout veto has no support. The flag is kept as a logged column because the live cash-out work needs it.

### 2.5 Goalie unconfirmed

No outcome test was possible: the NBA panel has no NHL legs and CLA-013 reports that the served NHL model has no opposing-goalie input and is uncertified. What is known:

- A starter-to-backup swap is worth about 0.1 goals, 0.5–1pp on a skater points leg [P, CLA-013]. That is below fee plus half-spread for skater props and material for goalie saves, team totals and game lines.
- The gate already refuses any NHL game whose two starters are not both CONFIRMED [V]. On Dec 26 at 3:04 PM PT the near-tip file showed 11 games: 2 with both starters CONFIRMED, 5 with one side still LIKELY, 4 not yet refreshed. TBL@FLA (3:00 PM PT start) still had one LIKELY starter in its 2:05 PM snapshot. The existing gate binds often.
- `load_repo_nhl_goalies` keeps the newest observation per game but the gate never checks how old it is (`preplacement_gate.py:3244-3249`, `:3435-3441`).

### 2.6 High-variance stats

| Side | Stat | n (band) | Hit | Ask | Hit − ask |
|---|---|---|---|---|---|
| NO | Points | 1,062 | 89.0% | 90.4% | −1.4 |
| NO | Rebounds | 935 | 90.3% | 90.3% | 0.0 |
| NO | Assists | 773 | 89.0% | 90.6% | −1.6 |
| NO | Threes | 1,126 | 91.0% | 90.5% | +0.5 |
| YES | Points | 397 | 86.9% | 88.8% | −1.8 |
| YES | Rebounds | 701 | 90.0% | 90.1% | −0.1 |
| YES | Assists | 408 | 89.7% | 90.5% | −0.8 |
| YES | Threes | 365 | 91.0% | 89.1% | +1.8 |

By forecast coefficient of variation (SD / mean), band legs:

| Side | CV < 0.45 | CV 0.45–0.75 | CV ≥ 0.75 |
|---|---|---|---|
| NO | −3.5 (n=194) | −0.6 (n=2,418) | 0.0 (n=1,284) |
| YES | −4.5 (n=189) | −0.2 (n=1,495) | +3.3 (n=187) |

- The high-variance stat in this panel (threes) and the high-CV legs are at or above their ask. The legs that underperform are the *low*-CV ones, which are mostly high-scorer points lines. Points NO against the other stats: −1.2pp ± 0.7.
- Low-count NO rungs (threes 2+ to 5+, assists 4+ and 6+, rebounds 4+ and 6+) are within 2pp of their ask in every cell.
- Steals, blocks and combined stocks are not in the tracker, so the family the brief most likely means is untested here.

A blanket high-variance veto would remove legs that are doing fine. The existing 3PT NO veto and CoS-094 quarantine stay as they are; this report adds only a logged class for steals, blocks and stocks and a lock-class exclusion for them [H].

### 2.7 Fragile ceiling NO

**(a) Line distance from the forecast mean.** z = (N − 0.5 − mean) / SD for a NO leg. The largest z in the panel is 1.93 and the 90th percentile is 1.42, which restates CLA-007 §6.8: no pool leg has its line above the model's own 95th percentile.

| z (band NO legs) | n | Hit | Ask | Model | Hit − ask |
|---|---|---|---|---|---|
| < 0.6 | 134 | 82.8% | 86.8% | 72.8% | −4.0 |
| 0.6–0.8 | 339 | 87.3% | 87.4% | 79.1% | −0.1 |
| 0.8–1.0 | 716 | 85.9% | 88.5% | 83.6% | −2.6 |
| 1.0–1.2 | 930 | 89.9% | 90.0% | 87.0% | −0.1 |
| 1.2–1.4 | 836 | 92.2% | 91.6% | 89.9% | +0.6 |
| 1.4–1.6 | 545 | 92.5% | 92.6% | 92.2% | −0.2 |
| ≥ 1.6 | 396 | 93.2% | 93.4% | 94.1% | −0.2 |

z < 1.0 against the rest: −2.2pp ± 1.0. These are legs the market prices at 0.87–0.89 and the model at 0.73–0.84; the existing negative-edge gate already refuses them. The flag is logged but adds nothing new.

**(b) The CLA-007 empirical ceiling veto (first test).** For a NO leg on N+, with L20 = the last 20 available games of 10+ minutes:

```
V1  N - 1 >= M20 + beta        M20 = L20 max; beta = 1 for points, else 0
V2  R20(N) == 0  and  NM20(N) <= 1     reaches of N; reaches of N - delta (delta 3 for points, else 1)
V3  n20 >= 12
```

| Ask range | Group | n | Hit | Ask | Hit − ask | Pass minus fail |
|---|---|---|---|---|---|---|
| 0.90–0.97 | Pass | 280 | 96.1% | 93.8% | +2.2 | **+2.6pp ± 1.1** |
| 0.90–0.97 | Fail | 1,756 | 92.3% | 92.7% | −0.4 | |
| 0.85–0.97 | Pass | 336 | 94.3% | 92.8% | +1.5 | +2.2pp ± 1.1 |
| 0.85–0.97 | Fail | 3,180 | 89.5% | 90.2% | −0.6 | |
| All asks | Pass | 521 | 93.9% | 93.9% | 0.0 | +0.3pp ± 1.0 |
| All asks | Fail | 6,805 | 83.1% | 83.4% | −0.3 | |

Parts of the rule, lock band:

| Cut | n | Hit − ask |
|---|---|---|
| R20 = 0 | 568 | +1.3 |
| R20 = 1 | 739 | −0.9 |
| R20 = 2 | 433 | −0.2 |
| R20 ≥ 3 | 296 | −0.1 |
| R20 = 0 and NM20 = 0 | 120 | +1.1 |
| R20 = 0 and NM20 = 1 | 172 | +2.7 |
| R20 = 0 and NM20 = 2 | 145 | +0.8 |
| R20 = 0 and NM20 ≥ 3 | 131 | +0.3 |
| V1 alone, pass | 541 | +1.4 |
| V1 alone, fail | 1,495 | −0.5 |

Measured against the E2 endpoint CLA-007 pre-registered (§12.2):

| E2 criterion | Result here | Met in this sample? |
|---|---|---|
| Pass − fail ≥ +2pp, interval excluding 0 | +2.6pp, t interval +0.3 to +4.9 | Yes, narrowly |
| Pass legs hit ≥ ask − 0.5pp | +2.2pp above ask | Yes |
| M20 exceeded in ≤ 7% of games | 152 of 3,458 player-game-stats = 4.4% (ties or above 8.2%; exchangeable benchmark 5.7% at the mean of 16.6 games) | Yes |

Cautions:

- The step is at "never reached in L20" against "reached at least once"; one, two or three reaches look the same. The whole effect is 568 legs.
- The advantage vanishes when all asks are pooled. It belongs to the 0.85–0.97 range and should not be extended outside it.
- In the cheap band (ask 0.70–0.85) reach history separates nothing: −1.2, +0.6, −0.7, +0.2 for R20 = 0, 1, 2, 3+.
- CLA-007 W43 and §2.2 (e) found reach history weak as a probability. This result uses it as an eligibility screen inside a narrow price range, which is the use CLA-007 allowed. It is still one look at exposed data.
- The YES mirror fails. YES legs that cleared the line in every L20 game: −0.6pp (n=285) against −0.1pp for the rest; difference −0.5pp ± 1.5. The floor version stays a logged column.
- Only 13.8% of lock-band NO legs pass (280 of 2,036, about 16 per date). As an eligibility rule it shrinks the lock pool by a factor of seven.

### 2.8 Where the misses come from

Band legs with a box line. This is realized-state attribution; none of it is knowable before tip.

**YES legs: 1,493 legs, 153 misses (10.2%).**

| Realized minutes against projection | Legs | Misses | Miss rate | Share of all YES misses |
|---|---|---|---|---|
| Under half of projection (exit-type) | 24 (1.6%) | 15 | 62.5% | 9.8% |
| 6+ below projection, at least half | 141 | 31 | 22.0% | 20.3% |
| Within 6 of projection, or above | 1,328 | 107 | 8.1% | 69.9% |

63.4% of YES misses fell short by exactly one unit.

**NO legs: 3,175 legs, 315 misses (9.9%).**

| Realized state | Legs | Misses | Miss rate | Share of all NO misses |
|---|---|---|---|---|
| 4+ minutes above projection | 720 (22.7%) | 127 | 17.6% | 40.3% |
| Less than 4 above | 2,455 | 188 | 7.7% | 59.7% |
| Overtime game | 53 (1.7%) | 4 | 7.5% | 1.3% |

44.1% of NO misses landed exactly on the line and 67.0% within one unit above it. Overtime shows no effect on 53 legs, so the overtime mixture in CLA-007 §6.4 has no support yet.

### 2.9 Multiplicity

About 70 contrasts were computed. Four reach two standard errors: minutes volatility on NO legs (3.5 SE), the ceiling veto (2.4 SE in the lock band, 2.0 in the band), line distance z < 1.0 (2.2 SE) and the already-known gap effect. With 70 looks, three or four at 2 SE are expected by chance. Only the minutes-volatility result has a nominal p-value (about 0.003) near a Bonferroni bar of 0.0007. Nothing here is certified.

---

## 3. Dec 26 replayed through the six flags [X]

Inputs: the 23 Dec 26 `combo_fill` rows with NBA player-prop legs in `data/real_kalshi_combos.jsonl` (855 leg-placements, 222 unique legs), the newest forecast snapshot fetched before each ticket's fill time, and box scores through Dec 25. 726 leg-placements (84.9%) match a forecast row.

| Flag | Leg-placements flagged | Base |
|---|---|---|
| Injury uncertainty, u ≥ 1 | 529 (72.9%) | 726 matched |
| Injury uncertainty, u ≥ 2 | 327 (45.0%) | 726 matched |
| Minutes volatility (NO, SD ≥ 5.7) | 142 (34.4%) | 413 NO |
| Ceiling veto: pass | 26 (6.3%) | 413 NO |
| Ceiling veto: fail | 387 (93.7%) | 413 NO |
| Line within 1 SD (z < 1.0) | 43 | 413 NO |
| TRAP_NO (ask 0.70–0.85, gap ≥ 5pp) | 60 | 413 NO |
| BLIND (gap ≥ 12pp) | 4 | 855 |
| Protected YES legs | 297 (107 unique) | 855 |

The four NO legs the ledger has graded as lost:

| Leg | Ask | Final | u (who) | L10 minutes SD | L20 max | Reaches in L20 | Ceiling veto |
|---|---|---|---|---|---|---|---|
| Clingan 14+ reb NO | 0.76 | 14 (on the line) | 2 (Davis, George; opponents) | 3.8 | 18 | 2 | Fail |
| Dybantsa 25+ pts NO | 0.73 | 25 (on the line) | 2 (Davis, George; teammates) | 2.1 | 25 | 1 | Fail |
| Naz Reid 25+ pts NO | 0.80 | 31 | 1 (G. Allen; teammate) | 4.2 | 28 | 3 | Fail |
| Dyson Daniels 12+ reb NO | 0.85 | 14 | 1 (G. Allen; opponent) | 3.8 | 16 | 2 | Fail |

- This settles two items CLA-007 listed as unverified: the finals were 14 rebounds and 25 points, both exactly on the line, and both players had already reached the line inside their last 20 games.
- All four fail the ceiling veto and all four sit in injury-flagged games. With base rates of 93.7% and 72.9%, four of four would happen by chance 77% and 28% of the time [C]. This is consistent with the rules, not confirmation of them.
- None of the four is a minutes-volatility leg.
- **Flag rate depends on when you place.** 72.9% of matched leg-placements were injury-flagged at fill time (9:16 AM to 2:20 PM PT) against 30.5% on the panel, which is measured at a median of 45 minutes before tip. The two samples differ in date as well as timing, so the split between "early placement" and "busy injury day" is not identified. Either way, an enforced injury veto at morning fill times would have flagged most of the slate.

---

## 3A. BP-87, which landed during this session, measured on the same panel [V for the rule, X for the numbers]

**What it is.** A comment block dated Dec 26 3:08 PM PT (`ask-aph7iq`) and four fail-closed checks, on by default through `enforce_bp87_slate_guards=True` (working tree `preplacement_gate.py:2066`, `:2355-2382`, `:3489-3975`):

| Rule | Content |
|---|---|
| 1 | Default ticket strategy is `protected_yes_star_floor` |
| 2 | A NO leg may be on at most one ticket per slate; protected and standard count as the same leg |
| 3 | A `KXNBAREB` NO leg needs rung ≥ 16, a `KXNBAPTS` NO leg needs rung ≥ 35, and both need side ask ≥ 0.92 and `model_p` ≥ 0.92. Reason `bp87_no_not_extreme_tail` |
| 4 | A leg may not take the opposite side of a leg of the same player, game and series on another same-slate ticket |

Its header gives the trigger: Dyson Daniels 12+ rebounds NO was on seven busted tickets and Naz Reid 25+ points NO on two.

**Rule 3 on the panel** (NO legs on rebounds or points, spread ≤ 0.05, 17 dates):

| Group | n | Hit | Ask | Hit − ask |
|---|---|---|---|---|
| All rebounds and points NO legs | 4,282 | — | — | — |
| Pass rule 3 | **3** (all points, one per date on three dates) | 3 of 3 | 93.7% | — |
| Ask and model ≥ 0.92, rung below the fixed minimum | 373 | 94.9% | 95.6% | −0.7 |
| Rung at or above the minimum, ask or model below 0.92 | 170 | 82.4% | 84.8% | −2.5 |
| Neither | 3,736 | 82.1% | 82.2% | −0.1 |

Lock band (ask 0.90–0.97), 12+ prior games, same legs split by the player-relative ceiling test of §2.7:

| BP-87 rule 3 | Ceiling test | n | Hit | Ask | Hit − ask |
|---|---|---|---|---|---|
| Fail | Pass | 146 | 96.6% | 93.9% | +2.6 |
| Fail | Fail | 870 | 92.2% | 92.6% | −0.4 |
| Pass | either | 3 | 3 of 3 | — | — |

Readings:

- **Rule 3 is close to a ban.** It passes 0.07% of rebounds and points NO legs in the panel and none of the 370 placed on Dec 26 (258 rebounds, 112 points). The forecast never serves a model probability of 0.95 or more, so a passing leg needs a model between 0.92 and 0.95 on a very high rung.
- **A high fixed rung is not a safe leg by itself.** The 173 legs at 16+ rebounds or 35+ points hit 82.7% against an 85.0% ask. Those rungs exist only for the players most likely to reach them. Safety is relative to the player, which is what the L20 test measures.
- **The rule refuses the best NO legs the panel contains.** The 146 legs that pass the ceiling test hit 96.6%. That is one exploratory look, and it is the same evidence as §2.7, not an independent confirmation.
- **What NO supply remains.** Threes NO at 0.80+ is already vetoed (1,619 panel legs), so at lock prices the remaining NO legs are assists: 451 legs, 91.4% hit against a 93.1% ask (−1.7pp). A builder that still wants NO legs will be pushed into the stat that did worst against its price.
- **Rule 2.** On Dec 26, 82 of the 85 unique NO legs were on more than one ticket. Rule 2 is stricter than the family cap of two that CLA-007 §8 proposed and it makes that proposal moot for NO legs.

**What this report does about it.** BP-87 is an owner directive and nothing here weakens it. The ceiling codes of §4.2 are logged for every NO leg, including legs BP-87 refuses, so that after the shadow period the owner can compare a fixed-rung rule with a player-relative one on fresh outcomes (decision D6 in §10). Because builders will stop proposing rebounds and points NO legs, the nightly grading job must score the whole slate pool, not only attempted tickets (§9.2).

---

## 4. Veto specification

### 4.1 Decision model

Each check produces zero or more *hits*. A hit is `{code, leg_index, ticker, side, detail}`. What a hit does depends on the mode and on the ticket class from CLA-007 §10.

| Mode | Effect |
|---|---|
| `off` (module default) | Stage does not run. Gate output is byte-identical to today |
| `shadow` | Every hit becomes a `warn` and a row in `metrics["blowup_veto"]`. `allowed` never changes |
| `enforce_lock` | Hits with action `block` fail a `LOCK_FIRST` ticket. All other tickets behave as in `shadow` |
| `enforce` | Hits fail the ticket according to the class column below |

Actions: **block** (ticket refused when enforced), **warn** (logged and shown on the preflight, never refuses), **log** (metrics only).

### 4.2 Conditions, thresholds, reason codes

All reason strings are emitted as `blowup_veto:<code> (<detail>)`, prefixed `[shadow]` in shadow mode.

**BV-1 Injury uncertainty**

| Code | Condition | Threshold | Lock | Value | Evidence |
|---|---|---|---|---|---|
| `bv_inj_own_unresolved` | The leg's own player has status Questionable, Doubtful or GTD | exact status match, case-insensitive | block | block | Existing pool rule (`slate_planner.py:1082-1093`, as cited by CLA-007; not re-read here) made a gate rule; panel n=167, no signal |
| `bv_inj_own_dtd` | Own player is Day-To-Day | — | block | warn | [H] |
| `bv_inj_vacancy_team` | NO leg on points, assists, threes or PRA; at least one *other same-team* player unresolved and projected ≥ 20 min | u_team ≥ 1 | block | warn | −1.6pp ± 1.3; both Dec 26 points busts |
| `bv_inj_vacancy_game` | NO leg on rebounds; at least one other unresolved ≥ 20-min player on *either* team | u_game ≥ 1 | block | warn | −0.6pp ± 2.7; Clingan |
| `bv_inj_vacancy_multi` | Any leg; u_game ≥ 2 | 2 | block | warn | Per-game excess SD 5.6 vs 4.1pp |
| `bv_inj_return_risk` | YES leg; a same-team player who is Out in the forecast is not Out in the fresh pull | — | block | block | Already enforced as `stale_injury_forecast_out_not_in_fresh_pull`; mapped for one vocabulary |
| `bv_inj_snapshot_stale` | Freshness failure, §4.3 | — | block | warn | Fail-closed for survival tickets |

Direction matters. A teammate who sits helps a YES leg and hurts a NO leg on a usage stat; a teammate who returns does the reverse. The vacancy codes therefore apply to NO legs, and the YES-side risk is the return case.

**BV-2 Minutes volatility**

| Code | Condition | Threshold | Lock | Value | Evidence |
|---|---|---|---|---|---|
| `bv_min_vol_high` | NO leg; SD of minutes over the last 10 available games | ≥ 5.7 min | block | warn, and `p_surv` −0.03 | −3.5pp ± 1.0 |
| `bv_min_history_short` | Fewer than 5 games in the L10 window | < 5 | block | log | Missing-data rule |
| `bv_min_role_new` | Forecast `history_n` < 15 or `cold_start` true | 15 | warn | log | YES −3.6pp, n=95 |

The −0.03 penalty is the measured shortfall, rounded, applied to the CLA-007 `p_surv` score so that Value tickets rank these legs honestly. YES legs are exempt because they show no effect.

**BV-3 Blowout bench risk**

| Code | Condition | Threshold | Lock | Value | Evidence |
|---|---|---|---|---|---|
| `bv_blowout_dog_floor` | YES leg; player's team is an underdog | spread ≥ +8.0 | log | log | +1.7pp ± 3.1 (no support) |
| `bv_blowout_prob_high` | YES leg; forecast `blowout_prob` | ≥ 0.30 | log | log | +3.3pp ± 2.0 (wrong sign) |

Logged only, so the live cash-out and checkpoint work has the column. Kill rule in §9.3.

**BV-4 Goalie unconfirmed (NHL)**

| Code | Condition | Threshold | Lock | Value | Evidence |
|---|---|---|---|---|---|
| `bv_goalie_unconfirmed` | Either starter not CONFIRMED for a game on the ticket | status ≠ CONFIRMED | block | block | Existing BP-85 rule; alias of `nhl_starting_goalies_unconfirmed` |
| `bv_goalie_obs_stale` | Newest goalie observation for the game is older than the cap at placement | > 60 min | block | warn | [H]; the gate has no age check today |
| `bv_goalie_changed` | Confirmed starter differs from the starter named in the forecast | name mismatch | block | warn | Inactive until the NHL forecast carries a goalie field (CLA-013 §1.4) |
| `bv_goalie_likely_skater_prop` | Skater-prop leg; one starter LIKELY, the other CONFIRMED | — | log | log | For the study in §9.3; does not relax BP-85 |

BP-85 is an owner directive and stays fail-closed. `bv_goalie_likely_skater_prop` only records how many skater legs the hard rule is refusing, so the owner can decide later whether skater props need it (a swap is worth under 1pp on them [P]).

**BV-5 High-variance stats**

| Code | Condition | Threshold | Lock | Value | Evidence |
|---|---|---|---|---|---|
| `bv_hivar_series` | Base series in the high-variance list | `KXNBASTL`, `KXNBABLK`, `KXNBASTOCK` (configurable) | block | log | Untested; [H] |
| `bv_hivar_3pt_no` | Alias of the BP-59 veto | NO, ask or mid ≥ 0.80 | block | block | Already enforced |
| `bv_lowcv_points` | Points leg with forecast CV < 0.45 | 0.45 | log | log | −3.5 / −4.5pp, n≈190 each; post-hoc |

**BV-6 Fragile ceiling NO**

| Code | Condition | Threshold | Lock | Value | Evidence |
|---|---|---|---|---|---|
| `bv_ceiling_reached_l20` | NO leg; player reached N in his last 20 | R20 ≥ 1 | block | log | Lock band −1.9pp ± 1.2 |
| `bv_ceiling_below_l20_max` | N − 1 < M20 + β | β: points 1, else 0 | block | log | V1 alone +1.4 vs −0.5 |
| `bv_ceiling_near_miss` | Reaches of N − δ in L20 | NM20 ≥ 2 (δ: points 3, else 1) | block | log | +2.0 vs +0.6 inside R20 = 0 |
| `bv_ceiling_history_short` | n20 < 12 | 12 | block | log | V3 |
| `bv_ceiling_line_within_1sd` | z < 1.0 | 1.0 | log | log | −2.2pp ± 1.0; overlaps negative-edge gate |
| `bv_floor_missed_l20` | YES leg; missed N in any L20 game | ≥ 1 | log | log | −0.5pp ± 1.5 (no support) |

The ceiling codes apply only when 0.85 ≤ ask < 0.97. Outside that range they are logged and never block.

**Cross-cutting**

| Code | Condition | Lock | Value |
|---|---|---|---|
| `bv_features_missing` | No feature record for the leg | block | warn |
| `bv_features_stale` | Feature record older than its cap (§4.3) | block | warn |
| `bv_prot_credit_applied` | Protected YES leg received the exit credit (§5) | log | log |
| `bv_prot_premium_over_cap` | Protected ask minus standard ask above cap | log | log |

### 4.3 Data inputs and freshness

| Input | Source (derived file) | Fields | Freshness requirement at placement | On failure |
|---|---|---|---|---|
| Player statuses | `data/predictions/nba_<date>*.json` | `players[*].injury_effective_status`, `team`, `event_id`, `projected_minutes`, top-level `fetched_at` | Forecast injury snapshot ≤ 30 min old **and** not older than the newest file in `research/availability/snapshots/<date>/` | `bv_inj_snapshot_stale` |
| Official report | `research/availability/snapshots/<date>/nba_official_*`, `nba_inj_<HHMM>PT.json` (already read by `load_repo_injury_reports`) | edition time | Existing BP-85 rule: issued inside T−90, ≤ 120 min old | existing `late_injury_report_*` |
| Minutes and stat history | `data/raw/nba_v2/summary/*.json`, flattened to `research/blowup_veto/box_flat.jsonl` | per game: minutes, points, rebounds, assists, threes, starter, date | Flat file rebuilt after the previous night's last final; must contain every final game dated before the slate day that is on disk | `bv_features_stale` |
| Forecast distribution | prediction JSON `markets[*].mean`, `predictive_sd`, `pmf` | — | Same file as statuses | `bv_features_missing` |
| Blowout | prediction JSON `blowout_prob`, `blowout_spread`, `blowout_asof` | — | ≤ 6 h | log only |
| Goalies | `research/nhl/near_tip/nhl_near_tip_<date>.json`, `research/nhl/pregame_<date>/dfo_goalies_<mmdd>.html` (already read by `load_repo_nhl_goalies`) | `games[*].{away,home}_goalie.status`, `snapshot_pt` | Observation ≤ 60 min old | `bv_goalie_obs_stale` |
| Quote | leg `side_ask`, `side_bid`, `quote_ts` | — | Existing quote-age and spread rules | existing |
| Protection | leg `protected_picks`, `*PROT` series, `std_ticker` | — | — | — |

Why 30 minutes for statuses: the panel's snapshots were a median of 45 minutes old at tip and the gate already forces placement inside T−90, so a 30-minute cap is achievable with one extra forecast refresh. It is a design choice [H]; the panel shows no hit-rate cost from snapshots older than 60 minutes (§2.3).

All features are computed by one builder (§7.3) into one sidecar per slate, so the gate reads a dict and does no I/O.

---

## 5. How vetoes interact with Protected Picks

### 5.1 What protection covers [V, from CLA-038 §2 and CLA-037]

A protected prop pays the pre-tip fair price when the player enters in the first half, never enters after halftime, and has not already cleared the line. A player who is inactive or never takes the court voids to fair price on the *standard* market too. Protection does not cover blowout benching, foul trouble, a minutes restriction, an exit after the player appears in the second half, a teammate's status, or a bad night.

### 5.2 How much failure mass that is [X, C]

- YES legs at ask 0.85–0.97: 10.2% miss. 1.6% of those legs had the player under half his projected minutes, and 62.5% of them missed, which is 1.0pp of the 10.2pp (9.8% of misses).
- CLA-037's population exit rate implies 1.56% per leg (1 − (1 − 0.395)^(1/32)), which matches the 1.6% measured here from a different source.
- CLA-037 estimates protection removes about 71% of exit losses (a factor of 3.5). Applied to 1.0pp that is **0.7pp per leg at most**.
- So a protected YES leg at a 0.90 ask moves from about 89.8% to at most 90.5% survival. The other 90% of its failure mass, 107 of 153 misses with normal minutes and 31 more with a moderate shortfall, is untouched.
- On Dec 26 the three protected tickets held 99, 113 and 126 legs at a mean ask of 0.935–0.941; their ask products were 0.40%, 0.17% and 0.07%. Protection cannot make tickets of that length survive.
- The ledger shows a mean `model_p` of 0.915 against the mean ask of 0.938 on those 297 leg-placements. I did not investigate how they cleared the negative-edge check.

### 5.3 The rule

A protected YES leg gets exactly two concessions and no others.

| # | Concession | Size | Applies to |
|---|---|---|---|
| P1 | Exit credit in the survival score: `p_surv_prot = min(p_surv + 0.007, p_mkt + 0.007)` | +0.7pp, never more | Ranking and ticket survival products only. It cannot lift a leg over an eligibility floor |
| P2 | `bv_inj_own_dtd` downgrades from block to warn in the Lock class | — | Own player Day-To-Day only, because a first-half re-injury is the covered event |

| Veto | Standard YES | Protected YES | Reason |
|---|---|---|---|
| `bv_inj_own_unresolved` (Q / Doubtful / GTD) | block | **block** | If ruled out, both markets void. If he plays limited minutes, that is performance risk and is not covered |
| `bv_inj_own_dtd` | block (Lock), warn (Value) | **warn (both)** | P2 |
| `bv_inj_return_risk` | block | **block** | A returning teammate lowers usage; not covered |
| `bv_inj_vacancy_*` | not applicable to YES | not applicable | A sitting teammate helps a YES leg |
| `bv_inj_vacancy_multi` | block (Lock), warn (Value) | **same** | Game-level information risk |
| `bv_min_*` | as §4.2 | **same** | Minutes restrictions and role changes are not covered |
| `bv_blowout_*` | log | **log** | Benching is explicitly excluded from protection |
| `bv_hivar_*`, `bv_floor_*`, `bv_lowcv_points` | as §4.2 | **same** | Performance risk |
| TRAP, BLIND, STEAM (CLA-007 §7) | as CLA-007 | **same** | Model and price disagreement is unrelated to exits |
| Freshness and missing-feature codes | as §4.2 | **same** | |

Three further rules:

1. **Protection is never switched off by a veto.** BP-85 makes protected YES the default and CLA-038 §7 handles expensive cells by replacing the leg. A veto hit on a protected leg means "replace this leg", never "use the standard market".
2. **Protection premium is logged, not vetoed.** `bv_prot_premium_over_cap` fires when the protected ask exceeds the standard ask by more than 2.0c [H]. CLA-038 measured +3.19c on NBA YES pairs against a fair value near 0.5c, so most legs will fire; the log exists to size the cost, and the cap is an owner decision (§10, D3).
3. **A protected leg is never a lock by virtue of protection.** `is_lock_leg` already refuses unmodeled protected filler (`preplacement_gate.py:371-375`). The Lock class additionally requires the leg to pass every veto above; CLA-037 found no protected YES bucket that realized 95%.

NO legs are never protected (`place_combo.py:1087-1091`), so BV-2 and BV-6, the two vetoes with evidence, are unaffected by protection.

---

## 6. Architecture

```
prediction JSON ─┐
box summaries    ├─► scripts/build_blowup_features.py        (new, offline, derived files only)
near-tip goalies ┘        │  research/blowup_veto/features/<date>_<HHMM>PT.json   {leg_key: feature record}
                          ▼
ticket builder attaches leg["bv"] = feature record, or passes blowup_features={leg_key: record}
                          ▼
scripts/place_combo.py ──► research/live_snipe/preplacement_gate.validate_pregame_ticket
                               └─► research/live_snipe/blowup_veto.validate_blowup_veto   (new, pure)
                          ▼
place_combo appends hits to research/blowup_veto/shadow_log.jsonl   (shadow and enforce modes)
                          ▼
scripts/grade_blowup_shadow.py joins results nightly ─► research/blowup_veto/daily/<date>.md
```

Design rules: the veto module is pure; a missing or stale feature is itself a hit; `off` is the module default so every existing test passes unchanged; nothing in this report changes `p_cal`, the negative-edge gate, Rule 7, the stake cap or the CoS-094 quarantine.

### 6.1 Feature record (one per leg)

```json
{
  "leg_key": "KXNBAREB-26DEC26PORWAS-PORDCLINGAN23-14|no",
  "built_at": "2026-12-26T09:05:00-08:00",
  "stat": "reb", "line_n": 14, "side": "no",
  "own_status": "Not listed", "injury_asof": "2026-12-26T08:45:46-08:00",
  "u_team": 0, "u_game": 2, "unresolved": ["anthony davis", "kyshawn george"],
  "return_risk": [],
  "proj_min": 28.5, "min_sd10": 3.8, "min_n10": 10, "history_n": 30, "cold_start": false,
  "n20": 20, "m20_max": 18, "r20": 2, "nm20": 4, "m20_min": 5,
  "mean": 10.07, "sd": 4.09, "z": 0.84, "cv": 0.41,
  "blowout_prob": 0.276, "blowout_spread": 6.5, "blowout_asof": "2026-12-26T08:40:00-08:00",
  "box_asof": "2026-12-26T03:30:00Z",
  "goalie": null,
  "std_ask": null
}
```

Values shown are the real Dec 26 values for the Clingan leg (last 20 games: maximum 18 rebounds, minimum 5, two games at 14+, four at 13+). Only the `blowout_asof` and `built_at` times are placeholders.

---

## 7. Proposed code (text only; nothing below has been applied)

### 7.1 New file `research/live_snipe/blowup_veto.py`

```python
"""CLA-053 blow-up veto. Pure checks on caller-supplied leg dicts and feature records.

No network, no file writes, no orders. In mode "shadow" every hit is a warning:
the returned GateResult.allowed is always True.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Mapping, Optional, Sequence

BV_VERSION = "cla053_blowup_veto_v1"
MODES = ("off", "shadow", "enforce_lock", "enforce")

UNRESOLVED_HARD = frozenset({"questionable", "doubtful", "gtd", "game-time decision"})
UNRESOLVED_SOFT = frozenset({"day-to-day"})
NBA_STATS = frozenset({"pts", "reb", "ast", "tpm", "pra"})   # injury, minutes and ceiling checks are NBA-only
USAGE_STATS = frozenset({"pts", "ast", "tpm", "pra"})
MINVOL_SD = 5.7
MINVOL_MIN_GAMES = 5
ROLE_NEW_HISTORY = 15
CEIL_MIN_GAMES = 12
CEIL_BETA = {"pts": 1}
CEIL_NM_MAX = 1
CEIL_ASK_LO, CEIL_ASK_HI = 0.85, 0.97
FRAGILE_Z = 1.0
LOWCV = 0.45
BLOWOUT_DOG_SPREAD = 8.0
BLOWOUT_PROB = 0.30
MAX_INJ_AGE_MIN = 30.0
MAX_GOALIE_AGE_MIN = 60.0
MAX_FEATURE_AGE_MIN = 120.0
PROT_EXIT_CREDIT = 0.007
PROT_PREMIUM_CAP = 0.02
HIVAR_SERIES = ("KXNBASTL", "KXNBABLK", "KXNBASTOCK")

# code -> (action for LOCK_FIRST, action for every other class)
ACTIONS = {
    "bv_features_missing":         ("block", "warn"),
    "bv_features_stale":           ("block", "warn"),
    "bv_inj_snapshot_stale":       ("block", "warn"),
    "bv_inj_own_unresolved":       ("block", "block"),
    "bv_inj_own_dtd":              ("block", "warn"),
    "bv_inj_vacancy_team":         ("block", "warn"),
    "bv_inj_vacancy_game":         ("block", "warn"),
    "bv_inj_vacancy_multi":        ("block", "warn"),
    "bv_inj_return_risk":          ("block", "block"),
    "bv_min_vol_high":             ("block", "warn"),
    "bv_min_history_short":        ("block", "log"),
    "bv_min_role_new":             ("warn", "log"),
    "bv_blowout_dog_floor":        ("log", "log"),
    "bv_blowout_prob_high":        ("log", "log"),
    "bv_goalie_unconfirmed":       ("block", "block"),
    "bv_goalie_obs_stale":         ("block", "warn"),
    "bv_goalie_changed":           ("block", "warn"),
    "bv_goalie_likely_skater_prop": ("log", "log"),
    "bv_hivar_series":             ("block", "log"),
    "bv_lowcv_points":             ("log", "log"),
    "bv_ceiling_reached_l20":      ("block", "log"),
    "bv_ceiling_below_l20_max":    ("block", "log"),
    "bv_ceiling_near_miss":        ("block", "log"),
    "bv_ceiling_history_short":    ("block", "log"),
    "bv_ceiling_line_within_1sd":  ("log", "log"),
    "bv_floor_missed_l20":         ("log", "log"),
    "bv_prot_credit_applied":      ("log", "log"),
    "bv_prot_premium_over_cap":    ("log", "log"),
}


def _f(v: Any) -> Optional[float]:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if x == x and abs(x) != float("inf") else None


def _age_min(ts: Any, now: datetime) -> Optional[float]:
    if not isinstance(ts, str) or not ts.strip():
        return None
    try:
        dt = datetime.fromisoformat(ts.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        return None
    return (now - dt).total_seconds() / 60.0


def _series(leg: Mapping[str, Any]) -> str:
    s = str(leg.get("series") or leg.get("series_ticker") or "").upper()
    if not s:
        s = str(leg.get("ticker") or leg.get("market_ticker") or "").split("-")[0].upper()
    return s


def is_protected_yes(leg: Mapping[str, Any]) -> bool:
    prot = leg.get("protected_picks") is True or _series(leg).endswith("PROT")
    return prot and str(leg.get("side") or "").strip().lower() == "yes"


def evaluate_leg(leg: Mapping[str, Any], feat: Optional[Mapping[str, Any]], *,
                 now: datetime) -> list:
    """Return a list of hits ({"code", "detail"}) for one leg. Never raises on bad input."""
    hits: list = []

    def hit(code: str, detail: str = "") -> None:
        hits.append({"code": code, "detail": detail})

    if not isinstance(feat, Mapping):
        hit("bv_features_missing")
        return hits
    side = str(leg.get("side") or "").strip().lower()
    prot = is_protected_yes(leg)
    stat, n = feat.get("stat"), _f(feat.get("line_n"))
    ask = _f(leg.get("side_ask") if leg.get("side_ask") is not None else leg.get("ask"))

    age = _age_min(feat.get("built_at"), now)
    if age is None or age > MAX_FEATURE_AGE_MIN:
        hit("bv_features_stale", f"built_at age={age}")
    is_nba = stat in NBA_STATS          # NHL and NFL legs skip BV-1, BV-2 and BV-6
    inj_age = _age_min(feat.get("injury_asof"), now)
    if is_nba and (inj_age is None or inj_age > MAX_INJ_AGE_MIN):
        hit("bv_inj_snapshot_stale", f"injury_asof age={inj_age}")

    # BV-1 injury uncertainty
    own = str(feat.get("own_status") or "").strip().lower()
    if own in UNRESOLVED_HARD:
        hit("bv_inj_own_unresolved", own)
    elif own in UNRESOLVED_SOFT:
        hit("bv_inj_own_dtd", "protected" if prot else "standard")
    u_team, u_game = int(feat.get("u_team") or 0), int(feat.get("u_game") or 0)
    who = ",".join(feat.get("unresolved") or [])
    if side == "no" and stat in USAGE_STATS and u_team >= 1:
        hit("bv_inj_vacancy_team", f"u_team={u_team} {who}")
    if side == "no" and stat == "reb" and u_game >= 1:
        hit("bv_inj_vacancy_game", f"u_game={u_game} {who}")
    if u_game >= 2:
        hit("bv_inj_vacancy_multi", f"u_game={u_game} {who}")
    if side == "yes" and feat.get("return_risk"):
        hit("bv_inj_return_risk", ",".join(feat["return_risk"]))

    # BV-2 minutes volatility (NO side only: YES legs show no effect)
    sd10, n10 = _f(feat.get("min_sd10")), int(feat.get("min_n10") or 0)
    if not is_nba:
        pass
    elif n10 < MINVOL_MIN_GAMES or sd10 is None:
        hit("bv_min_history_short", f"min_n10={n10}")
    elif side == "no" and sd10 >= MINVOL_SD:
        hit("bv_min_vol_high", f"min_sd10={sd10:.1f}")
    hn = _f(feat.get("history_n"))
    if feat.get("cold_start") is True or (hn is not None and hn < ROLE_NEW_HISTORY):
        hit("bv_min_role_new", f"history_n={hn}")

    # BV-3 blowout (logged only)
    bs, bp = _f(feat.get("blowout_spread")), _f(feat.get("blowout_prob"))
    if side == "yes" and bs is not None and bs >= BLOWOUT_DOG_SPREAD:
        hit("bv_blowout_dog_floor", f"spread={bs:+.1f}")
    if side == "yes" and bp is not None and bp >= BLOWOUT_PROB:
        hit("bv_blowout_prob_high", f"blowout_prob={bp:.2f}")

    # BV-4 goalie (NHL legs carry feat["goalie"])
    g = feat.get("goalie")
    if isinstance(g, Mapping):
        a, h = str(g.get("away_status") or "").upper(), str(g.get("home_status") or "").upper()
        if a != "CONFIRMED" or h != "CONFIRMED":
            hit("bv_goalie_unconfirmed", f"away={a or 'UNKNOWN'} home={h or 'UNKNOWN'}")
            if g.get("skater_prop") is True and {a, h} == {"CONFIRMED", "LIKELY"}:
                hit("bv_goalie_likely_skater_prop")
        g_age = _age_min(g.get("as_of"), now)
        if g_age is None or g_age > MAX_GOALIE_AGE_MIN:
            hit("bv_goalie_obs_stale", f"as_of age={g_age}")
        if g.get("forecast_starter") and g.get("confirmed_starter") \
                and g["forecast_starter"] != g["confirmed_starter"]:
            hit("bv_goalie_changed", f"{g['forecast_starter']} -> {g['confirmed_starter']}")

    # BV-5 high-variance stats
    base = _series(leg)
    base = base[:-4] if base.endswith("PROT") else base
    if base in HIVAR_SERIES:
        hit("bv_hivar_series", base)
    cv = _f(feat.get("cv"))
    if stat == "pts" and cv is not None and cv < LOWCV:
        hit("bv_lowcv_points", f"cv={cv:.2f}")

    # BV-6 fragile ceiling NO / floor YES
    n20 = int(feat.get("n20") or 0)
    r20, nm20, m20 = _f(feat.get("r20")), _f(feat.get("nm20")), _f(feat.get("m20_max"))
    in_band = ask is not None and CEIL_ASK_LO <= ask < CEIL_ASK_HI
    if is_nba and side == "no" and n is not None and in_band:
        if n20 < CEIL_MIN_GAMES:
            hit("bv_ceiling_history_short", f"n20={n20}")
        else:
            if r20 is not None and r20 >= 1:
                hit("bv_ceiling_reached_l20", f"r20={int(r20)}")
            if m20 is not None and (n - 1) < m20 + CEIL_BETA.get(stat, 0):
                hit("bv_ceiling_below_l20_max", f"line={int(n)} m20={int(m20)}")
            if nm20 is not None and nm20 > CEIL_NM_MAX:
                hit("bv_ceiling_near_miss", f"nm20={int(nm20)}")
    z = _f(feat.get("z"))
    if side == "no" and z is not None and z < FRAGILE_Z:
        hit("bv_ceiling_line_within_1sd", f"z={z:.2f}")
    if is_nba and side == "yes" and n20 >= CEIL_MIN_GAMES and r20 is not None and r20 < n20:
        hit("bv_floor_missed_l20", f"cleared {int(r20)}/{n20}")

    # Protected Picks: credit and premium are logged; nothing is waived here except P2 below
    if prot:
        hit("bv_prot_credit_applied", f"+{PROT_EXIT_CREDIT}")
        std_ask = _f(feat.get("std_ask"))
        if ask is not None and std_ask is not None and ask - std_ask > PROT_PREMIUM_CAP:
            hit("bv_prot_premium_over_cap", f"premium={ask - std_ask:+.3f}")
    return hits


def action_for(code: str, *, ticket_class: Optional[str], protected_yes: bool) -> str:
    lock_a, other_a = ACTIONS.get(code, ("log", "log"))
    act = lock_a if ticket_class == "LOCK_FIRST" else other_a
    if code == "bv_inj_own_dtd" and protected_yes:      # concession P2
        act = "warn"
    return act


def validate_blowup_veto(ticket: Mapping[str, Any], legs: Optional[Sequence[Any]] = None, *,
                         mode: str = "off", ticket_class: Optional[str] = None,
                         features: Optional[Mapping[str, Any]] = None,
                         now: Optional[datetime] = None):
    from research.live_snipe.preplacement_gate import GateResult, leg_key
    res = GateResult(stage="blowup_veto")
    if mode not in MODES:
        res.warn(f"blowup_veto: unknown mode {mode!r}; treated as off")
        mode = "off"
    res.metrics.update({"bv_version": BV_VERSION, "bv_mode": mode, "bv_ticket_class": ticket_class})
    if mode == "off":
        return res
    ref = now or datetime.now(timezone.utc)
    if ref.tzinfo is None:
        ref = ref.replace(tzinfo=timezone.utc)
    tclass = ticket_class or ticket.get("ticket_class")
    rows, would_block = [], 0
    for i, leg in enumerate(list(legs if legs is not None else (ticket.get("legs") or []))):
        if not isinstance(leg, Mapping):
            continue
        key = leg_key(leg)
        feat = leg.get("bv") if isinstance(leg.get("bv"), Mapping) else (features or {}).get(key)
        prot = is_protected_yes(leg)
        for h in evaluate_leg(leg, feat, now=ref):
            act = action_for(h["code"], ticket_class=tclass, protected_yes=prot)
            rows.append({"leg_index": i, "leg_key": key, "code": h["code"],
                         "detail": h["detail"], "action": act, "protected_yes": prot})
            msg = f"blowup_veto:{h['code']} (leg[{i}] {key}; {h['detail']})"
            enforced = mode == "enforce" or (mode == "enforce_lock" and tclass == "LOCK_FIRST")
            if act == "block":
                would_block += 1
                if enforced:
                    res.fail(msg)
                else:
                    res.warn("[shadow] " + msg)
            elif act == "warn":
                res.warn(("" if enforced else "[shadow] ") + msg)
    res.metrics["bv_hits"] = rows
    res.metrics["bv_would_block_legs"] = would_block
    res.metrics["bv_would_block_ticket"] = would_block > 0
    return res
```

### 7.2 Diff against `research/live_snipe/preplacement_gate.py`

Anchors are for the working tree that contains BP-87 (3,975 lines). At HEAD the same context sits 6 lines earlier in the signature and 35 lines earlier at the end of the function, without the BP-87 parameters.

```diff
@@ validate_pregame_ticket signature (working tree: ends at line 2067) @@
     load_slate_history: Optional[bool] = None,
     max_tickets_per_no_leg: int = 1,  # BP-87 MAX_TICKETS_PER_NO_LEG_SLATE
     enforce_bp87_slate_guards: bool = True,
+    blowup_veto_mode: Optional[str] = None,          # CLA-053: None -> ticket field -> "off"
+    blowup_features: Optional[Mapping[str, Any]] = None,
+    ticket_class: Optional[str] = None,
 ) -> GateResult:

@@ end of validate_pregame_ticket, after the BP-85 block (working tree line 2410), before `return res` (line 2411) @@
         for _k, _v in _ln.metrics.items():
             res.metrics[_k] = _v
+
+    # CLA-053 blow-up veto. Default off. "shadow" adds warnings and metrics only.
+    _bv_mode = blowup_veto_mode if blowup_veto_mode is not None else ticket.get("blowup_veto_mode")
+    _bv_mode = _bv_mode or "off"
+    res.metrics["blowup_veto_mode"] = _bv_mode
+    if _bv_mode != "off":
+        try:
+            from research.live_snipe.blowup_veto import validate_blowup_veto
+            _bv = validate_blowup_veto(
+                ticket, legs, mode=_bv_mode,
+                ticket_class=ticket_class or ticket.get("ticket_class"),
+                features=blowup_features if blowup_features is not None else ticket.get("blowup_features"),
+                now=late_news_now if late_news_now is not None else oos_now,
+            )
+            if _bv_mode != "shadow":            # shadow can never add a refusal, even if the module is wrong
+                for _r in _bv.reasons:
+                    res.fail(_r)
+            elif _bv.reasons:
+                res.warn("blowup_veto: shadow stage returned reasons; ignored")
+            res.warnings.extend(w for w in _bv.warnings if w not in res.warnings)
+            res.metrics["blowup_veto"] = _bv.metrics
+        except Exception as _bv_exc:            # a broken shadow stage must not stop a placement
+            if _bv_mode != "shadow":
+                raise
+            res.warn(f"blowup_veto: shadow stage error ignored ({type(_bv_exc).__name__})")
     return res
```

The stage runs whether or not earlier checks failed, so a ticket that BP-87 or any other rule refuses still has its veto hits recorded. `validate_all` forwards `**kwargs` to `validate_pregame_ticket` (line 3069 at HEAD), so it needs no change. `GATE_VERSION` should move to a new value in the same commit so receipts record which gate produced them.

### 7.3 Diff against `scripts/place_combo.py`

Anchors are for the working tree that contains BP-87 (2,439 lines). I read this function at HEAD (signature 1507–1580, gate call 1776–1809, verdict handling 1827); the working-tree positions below come from a search for the same lines, and the BP-87 keyword arguments now in that call were not read.

```diff
@@ place_combo signature (working tree: ends at line 1612) @@
     slate_combos_path: Optional[Union[str, Path]] = None,
     load_slate_history: Optional[bool] = None,
+    blowup_veto_mode: Optional[str] = None,           # CLA-053
+    blowup_features: Optional[Mapping[str, Any]] = None,
+    ticket_class: Optional[str] = None,
+    blowup_shadow_log_path: Optional[Union[str, Path]] = None,
 ) -> PlaceComboResult:

@@ the _ppg_pregame(...) call (working tree: its late_news_repo_root argument is line 1885) @@
             late_news_repo_root=late_news_repo_root,
+            blowup_veto_mode=blowup_veto_mode,
+            blowup_features=blowup_features,
+            ticket_class=ticket_class,

@@ after the gate verdict is read, before the refusal return (working tree line 1904) @@
         _pp_reasons = [r for r in _pp.reasons if r != "single_leg_not_a_parlay"]
+        # CLA-053: persist veto decisions. Written only for live calls or when a path is given,
+        # so the "writes happen only when live=True" contract of place_combo still holds.
+        _bv_m = _pp.metrics.get("blowup_veto") or {}
+        if _bv_m.get("bv_hits") is not None and (live or blowup_shadow_log_path is not None) \
+                and not os.environ.get("PYTEST_CURRENT_TEST"):
+            _bv_path = Path(blowup_shadow_log_path) if blowup_shadow_log_path is not None \
+                else REPO_ROOT / "research" / "blowup_veto" / "shadow_log.jsonl"
+            try:
+                _bv_path.parent.mkdir(parents=True, exist_ok=True)
+                with _bv_path.open("a", encoding="utf-8") as _fh:
+                    _fh.write(json.dumps({
+                        "ts": (now or datetime.now(timezone.utc)).isoformat(),
+                        "ticket_id": ticket_id, "placer": placer, "live": live, "dry_run": dry_run,
+                        "slate_date": _pp_ticket.get("slate_date"), "ticket_class": ticket_class,
+                        "bv_version": _bv_m.get("bv_version"), "bv_mode": _bv_m.get("bv_mode"),
+                        "gate_allowed": not bool(_pp_reasons),
+                        "would_block_ticket": _bv_m.get("bv_would_block_ticket"),
+                        "would_block_legs": _bv_m.get("bv_would_block_legs"),
+                        "n_legs": len(rows), "hits": _bv_m.get("bv_hits"),
+                        "legs": [{"leg_key": f"{(l.get('ticker') or l.get('market_ticker') or '').upper()}|{leg_side(l)}",
+                                  "side_ask": l.get("side_ask", l.get("ask")), "model_p": l.get("model_p"),
+                                  "p_cal": l.get("p_cal", l.get("cal_p")),
+                                  "protected_picks": is_protected_pick_leg(l)}
+                                 for l in rows if isinstance(l, Mapping)],
+                    }, default=str) + "\n")
+            except OSError as _bv_exc:      # a log failure must never change the placement decision
+                result.notes.append(f"blowup_veto shadow log error: {type(_bv_exc).__name__}")
```

Three things for the implementer to confirm before relying on this hunk: the name of the repository-root constant in `place_combo.py` (the module already defines `COMBOS_JSONL`; I did not read its definition), that `timezone` is imported there alongside `datetime`, and that `leg_side` in that module accepts the row shape used here (it is defined at line 1024).

`build_arg_parser` gains `--blowup-veto-mode {off,shadow,enforce_lock,enforce}` (default `shadow` once Stage S1 starts) and `--blowup-features <path>`.

### 7.4 New file `scripts/build_blowup_features.py` (outline)

```python
"""Build the CLA-053 feature sidecar for one slate. Reads derived files only."""
# inputs : --date YYYY-MM-DD  --pool research/slate_planner/<date>_leg_pool.csv (or a ticket JSON)
#          data/predictions/nba_<date>.json, research/blowup_veto/box_flat.jsonl,
#          research/nhl/near_tip/nhl_near_tip_<date>.json
# output : research/blowup_veto/features/<date>_<HHMM>PT.json  {leg_key: record of section 6.1}

STAT_OF = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm", "KXNBAPRA": "pra"}
UNRESOLVED = {"questionable", "doubtful", "day-to-day", "gtd"}

def flatten_box(summary_dir, out_path): ...
    # one row per player-game with didNotPlay false: game id, date, team, name, starter,
    # MIN, PTS, REB, AST, made threes ("3PT" is "made-attempted"); final games only

def player_features(history, stat, line_n, tip_utc):
    prior = [g for g in history if g["date"] < tip_utc]                  # strictly before tip
    l20 = [g for g in prior if g["min"] >= 10][-20:]
    l10 = prior[-10:]
    delta = 3 if stat == "pts" else 1
    return {
        "n20": len(l20),
        "m20_max": max((g[stat] for g in l20), default=None),
        "m20_min": min((g[stat] for g in l20), default=None),
        "r20": sum(g[stat] >= line_n for g in l20),
        "nm20": sum(g[stat] >= line_n - delta for g in l20),
        "min_n10": len(l10),
        "min_sd10": statistics.stdev(g["min"] for g in l10) if len(l10) >= 5 else None,
    }

def game_features(forecast, player_key):
    me = forecast["players"][player_key]
    others = [p for k, p in forecast["players"].items()
              if k != player_key and p.get("event_id") == me.get("event_id")
              and str(p.get("injury_effective_status") or "").lower() in UNRESOLVED
              and (p.get("projected_minutes") or 0) >= 20]
    return {"own_status": me.get("injury_effective_status"),
            "u_game": len(others),
            "u_team": sum(p.get("team") == me.get("team") for p in others),
            "unresolved": sorted(p.get("display", "").lower() for p in others),
            "injury_asof": forecast.get("fetched_at"),
            "proj_min": me.get("projected_minutes"), "history_n": me.get("history_n"),
            "cold_start": me.get("cold_start"),
            "blowout_prob": me.get("blowout_prob"), "blowout_spread": me.get("blowout_spread"),
            "blowout_asof": me.get("blowout_asof")}
```

`r20` for a YES leg is the count of L20 games at or above the line, so "cleared every game" is `r20 == n20`. `return_risk` comes from comparing the forecast's Out list with the newest injury snapshot, the same comparison `check_leg_prechecks` already makes. The builder must refuse to write when the newest box game on disk is older than the previous slate day.

### 7.5 New file `scripts/grade_blowup_shadow.py` (outline)

Joins `shadow_log.jsonl` to settled results by ticker and side, de-duplicates to unique (slate date, leg key), and writes `research/blowup_veto/daily/<date>.md` plus `research/blowup_veto/graded_legs.jsonl` with one row per unique leg: codes fired, action, ask, model, result, realized minutes when available. No database access; results come from `research/forward_tracker/results.jsonl` and the graded rows in `data/real_kalshi_combos.jsonl`.

---

## 8. Test cases

Proposed file `tests/test_blowup_veto.py`. Every case builds a leg and a feature record; `now` is fixed. "Base" is the Clingan record of §6.1 with fresh timestamps.

### 8.1 Mode and invariants

| # | Setup | Expected |
|---|---|---|
| T01 | Mode `off`, any hits | Result has no reasons, no warnings, `bv_hits` absent |
| T02 | `validate_pregame_ticket` on every existing fixture with the new parameters omitted | Output identical to today; all tests in `tests/test_preplacement_gate.py` and `tests/test_preplacement_gate_bp59.py` pass unchanged |
| T03 | Mode `shadow`, ticket with five blocking hits | `allowed` is True, every message starts with `[shadow] blowup_veto:`, `bv_would_block_ticket` is True |
| T04 | Mode `shadow`, same ticket through `validate_pregame_ticket` | Verdict equals the verdict with mode `off`; only warnings and metrics differ |
| T05 | Mode `enforce_lock`, `ticket_class="VALUE_FIRST"`, blocking hit | `allowed` is True, hit is a shadow warning |
| T06 | Mode `enforce_lock`, `ticket_class="LOCK_FIRST"`, blocking hit | `allowed` is False, reason starts with `blowup_veto:` |
| T07 | Unknown mode string | Treated as `off` with one warning |
| T08 | Leg without a feature record | `bv_features_missing`; block in Lock, warn in Value |
| T09 | `built_at` 3 hours old | `bv_features_stale` |
| T10 | `injury_asof` 45 minutes old | `bv_inj_snapshot_stale`; at 29 minutes, no hit |
| T10b | Mode `shadow`; `validate_blowup_veto` monkeypatched to raise, then to return a result with a reason | `validate_pregame_ticket` returns the same verdict as mode `off` plus one warning in each case. In mode `enforce` the exception propagates |

### 8.2 The six vetoes

| # | Setup | Expected codes |
|---|---|---|
| T11 | Dec 26 Clingan 14+ reb NO: ask 0.76, u_game 2, u_team 0, r20 2, m20_max 18, min_sd10 3.8, z 0.84 | `bv_inj_vacancy_game`, `bv_inj_vacancy_multi`, `bv_ceiling_line_within_1sd`. No ceiling block codes, because the ask is below 0.85 |
| T12 | Same leg with ask 0.90 (nm20 4) | Adds `bv_ceiling_reached_l20`, `bv_ceiling_below_l20_max` (13 < 18) and `bv_ceiling_near_miss` (4 > 1) |
| T13 | Dec 26 Dybantsa 25+ pts NO: ask 0.73, u_team 2, u_game 2, n20 19, r20 1, nm20 2, m20_max 25, min_sd10 2.1, z 0.89 | `bv_inj_vacancy_team`, `bv_inj_vacancy_multi`, `bv_ceiling_line_within_1sd` |
| T14 | Points NO, u_team 0, u_game 1 (opponent only) | No vacancy code |
| T15 | Rebounds NO, u_game 1 (opponent) | `bv_inj_vacancy_game` |
| T16 | Points YES, u_team 2, u_game 2 | Of the injury codes, `bv_inj_vacancy_multi` only (no team vacancy code on YES) |
| T17 | Own status Questionable, standard YES and protected YES | `bv_inj_own_unresolved`, action block in both |
| T18 | Own status Day-To-Day, Lock class: standard YES against protected YES | block against warn (concession P2) |
| T19 | NO leg, min_sd10 5.7 against 5.6 | `bv_min_vol_high` against nothing |
| T20 | YES leg, min_sd10 9.0 | No `bv_min_vol_high` |
| T21 | min_n10 = 4 | `bv_min_history_short` |
| T22 | YES leg, spread +8.0; then blowout_prob 0.30 | `bv_blowout_dog_floor`; `bv_blowout_prob_high`; action log in every class and mode |
| T23 | NHL leg, away LIKELY, home CONFIRMED, skater prop | `bv_goalie_unconfirmed` and `bv_goalie_likely_skater_prop` |
| T24 | NHL leg, both CONFIRMED, observation 61 minutes old | `bv_goalie_obs_stale` only |
| T25 | Series `KXNBASTOCKPROT`, YES | `bv_hivar_series` (base series after stripping PROT) |
| T26 | Lock-band NO: line 16, m20_max 15, r20 0, nm20 1, n20 14, points line 30 with m20_max 29 | Rebounds leg: no ceiling code. Points leg: `bv_ceiling_below_l20_max` (29 < 29 + 1) |
| T27 | Lock-band NO: r20 0, nm20 2 | `bv_ceiling_near_miss` |
| T28 | Lock-band NO: n20 = 11 | `bv_ceiling_history_short` only |

### 8.3 Protected Picks and logging

| # | Setup | Expected |
|---|---|---|
| T29 | Protected YES, ask 0.94, std_ask 0.91 | `bv_prot_credit_applied` and `bv_prot_premium_over_cap`; both log; no other code changes compared with the same leg unprotected |
| T30 | `place_combo` dry run with `blowup_shadow_log_path=tmp_path/"s.jsonl"` and `PYTEST_CURRENT_TEST` cleared | Exactly one JSON line with `gate_allowed`, `would_block_ticket`, `hits`, `legs`; the placement decision is the same as with mode `off`. A write error adds a note and does not change the decision |

### 8.4 Sample pytest code

```python
from datetime import datetime, timezone
from research.live_snipe.blowup_veto import evaluate_leg, validate_blowup_veto

NOW = datetime(2026, 12, 26, 17, 20, tzinfo=timezone.utc)
FRESH = {"built_at": "2026-12-26T17:05:00+00:00", "injury_asof": "2026-12-26T17:00:00+00:00"}
CLINGAN = {"ticker": "KXNBAREB-26DEC26PORWAS-PORDCLINGAN23-14", "side": "no", "side_ask": 0.76, "model_p": 0.8251}
CLINGAN_F = dict(FRESH, stat="reb", line_n=14, own_status="Not listed", u_team=0, u_game=2,
                 unresolved=["anthony davis", "kyshawn george"], min_sd10=3.8, min_n10=10,
                 history_n=30, n20=20, m20_max=18, r20=2, nm20=4, z=0.84, cv=0.41)


def codes(leg, feat):
    return {h["code"] for h in evaluate_leg(leg, feat, now=NOW)}


def test_t11_clingan_flags():
    assert codes(CLINGAN, CLINGAN_F) == {
        "bv_inj_vacancy_game", "bv_inj_vacancy_multi", "bv_ceiling_line_within_1sd"}


def test_t12_clingan_in_lock_band_fails_ceiling():
    got = codes(dict(CLINGAN, side_ask=0.90), CLINGAN_F)
    assert {"bv_ceiling_reached_l20", "bv_ceiling_below_l20_max", "bv_ceiling_near_miss"} <= got


def test_t03_shadow_never_blocks():
    t = {"legs": [dict(CLINGAN, side_ask=0.90, bv=CLINGAN_F)], "ticket_class": "LOCK_FIRST"}
    res = validate_blowup_veto(t, mode="shadow", now=NOW)
    assert res.allowed is True and res.reasons == []
    assert res.metrics["bv_would_block_ticket"] is True
    assert all(w.startswith("[shadow] blowup_veto:") for w in res.warnings)


def test_t06_enforce_lock_blocks_lock_ticket_only():
    legs = [dict(CLINGAN, side_ask=0.90, bv=CLINGAN_F)]
    assert validate_blowup_veto({"legs": legs}, mode="enforce_lock",
                                ticket_class="LOCK_FIRST", now=NOW).allowed is False
    assert validate_blowup_veto({"legs": legs}, mode="enforce_lock",
                                ticket_class="VALUE_FIRST", now=NOW).allowed is True
```

A replay test (`tests/test_blowup_veto_dec26_replay.py`) should load a frozen copy of the 23 Dec 26 tickets and their feature records and assert the flag counts of §3. Those counts were produced with `jq`; the Python builder must reproduce them, and a mismatch is a bug in one or the other.

---

## 9. Shadow-mode rollout

### 9.1 Stages

| Stage | Entry condition | What runs | Blocking? |
|---|---|---|---|
| **S0 Unwired** | Now | Builder, veto module, unit tests, Dec 26 replay. Nothing imported by the gate | No |
| **S1 Shadow** | Every test in §8 green; replay reproduces §3; owner sign-off on the hook | Gate called with `blowup_veto_mode="shadow"` on every placement and dry run; hits logged; nightly grading | **No.** Enforced by T03, T04 and by the hook in §7.2, which discards any refusal and swallows any exception from the stage while the mode is `shadow` |
| **S2 Lock-only enforce** | A veto passes its promotion test in §9.3; owner sign-off per code | `enforce_lock`: codes that passed keep `block` in the Lock column, every other code is demoted to `warn` | Lock tickets only |
| **S3 Value penalties** | S2 stable for 10 slate dates | `p_surv` penalty for `bv_min_vol_high`; warnings printed on Value preflights | No refusals added for Value |

S1 changes no placement decision, so the cost of running it is zero and it can start as soon as the tests pass.

### 9.2 What is logged

One line per gate call in `research/blowup_veto/shadow_log.jsonl`:

| Field | Meaning |
|---|---|
| `ts`, `ticket_id`, `placer`, `slate_date`, `ticket_class`, `live`, `dry_run` | Call identity |
| `bv_version`, `bv_mode` | Rule version and mode. Any threshold change bumps the version and restarts the clock |
| `gate_allowed` | What the gate actually decided |
| `would_block_ticket`, `would_block_legs` | What enforcement would have decided |
| `hits[]` | `leg_index`, `leg_key`, `code`, `detail`, `action`, `protected_yes` |
| `legs[]` | `leg_key`, `side_ask`, `model_p`, `p_cal`, `protected_picks` for every leg, flagged or not, so the unflagged comparison group is in the same file |

**Pool-level scoring.** Attempted tickets are a selected sample, and after BP-87 they will contain almost no rebounds or points NO legs. The nightly job therefore also runs `evaluate_leg` over every leg of the slate pool (`research/slate_planner/<date>_leg_pool.csv`) using the feature sidecar built nearest to T−60, and writes those rows to `research/blowup_veto/pool_log/<date>.jsonl` with `source: "pool"`. Promotion tests in §9.3 use the pool rows; the ticket rows are for the "which leg killed the ticket" view.

The nightly report (`research/blowup_veto/daily/<date>.md`) shows, per code: legs flagged, share of unique legs, hit rate, mean ask, hit minus ask, the same for unflagged legs, the cumulative difference with a date-clustered interval, and tickets that would have been refused. It also lists, for every busted ticket, which missed legs carried which codes and whether a flagged leg was the only miss.

### 9.3 Pre-registered promotion and kill criteria

Unit of analysis: unique (slate date, leg key). Uncertainty: date-clustered bootstrap, 2,000 resamples. Primary family: P1–P3, Holm at 0.05. Everything else is secondary, Benjamini–Hochberg at q = 0.10. All data must post-date the commit that freezes `BV_VERSION`.

| ID | Code family | Metric | Promote to Lock block if | Kill (demote to log) if |
|---|---|---|---|---|
| P1 | `bv_min_vol_high` | Hit − ask, flagged minus unflagged, NO legs at ask 0.85–0.97 | ≤ −2.0pp with the interval excluding 0 | Interval upper bound > 0 after 45 slate dates |
| P2 | Ceiling pass (no `bv_ceiling_*` block code) | Hit − ask, pass minus fail, NO legs at ask 0.90–0.97 | ≥ +2.0pp, interval excluding 0, pass legs hit ≥ ask − 0.5pp, M20 exceeded ≤ 7% | Interval lower bound < 0 after 95 slate dates, or pass share under 8% |
| P3 | `bv_inj_vacancy_*` | (a) per-game excess-miss SD, flagged against clean games; (b) share of busted tickets whose *only* miss was a flagged leg | (a) ratio ≥ 1.25 with interval excluding 1, **and** (b) above the flagged share of legs | (a) interval includes 1 after 60 slate dates |
| S1 | `bv_blowout_*` | Hit − ask, flagged minus unflagged, YES | Never promoted from pregame data | Stays log; after 30 dates with no negative difference, drop from the preflight |
| S2 | `bv_goalie_likely_skater_prop` | Count of skater legs refused by BP-85 only for a LIKELY starter; their hit − ask when later placed or paper-tracked | Informational for owner decision D2 | — |
| S3 | `bv_hivar_series` | Hit − ask on steals, blocks, stocks legs | ≤ −2.0pp, interval excluding 0 | Interval includes 0 after 300 legs |
| S4 | `bv_lowcv_points`, `bv_floor_missed_l20`, `bv_ceiling_line_within_1sd`, `bv_min_role_new` | Hit − ask difference | Not eligible for promotion in this version | — |
| S5 | Protected exit credit | Share of protected YES misses with realized minutes under half of projection | Credit stays at 0.007 if the share is 5–15% | Recompute the credit if outside that range after 150 protected misses |

Guardrails that apply at every stage:

- **Shadow never blocks.** Any occurrence of a `blowup_veto:` string in `PlaceComboResult.reasons` while the mode is `shadow` is a P0 defect; the nightly report checks for it.
- **Veto-rate alarm.** If more than 60% of unique NBA legs on a slate carry a `block` action for Value tickets, or more than 97% of lock-band NO legs fail the ceiling, the report prints an alarm. On Dec 26 the injury flag alone covered 72.9% of matched leg-placements.
- **No retuning mid-test.** Thresholds are constants in `blowup_veto.py`; a change bumps `BV_VERSION` and the affected test restarts.
- **Rollback.** Set the mode to `off`. No data migration, no state.

### 9.4 How long shadow must run [C, from the panel standard errors]

Standard errors scale with one over the square root of the number of slate dates; 80% power at two-sided 5% needs the true effect to be 2.8 standard errors.

| Rule | Panel SE on 17 dates | Dates needed if the true effect equals the observed one | Dates needed if the true effect is half |
|---|---|---|---|
| Minutes volatility (−3.5pp) | 1.0pp | 11 | 44 |
| Ceiling veto (+2.6pp) | 1.1pp | 24 | 95 |
| Injury vacancy, to detect a 3pp mean effect | 1.4pp | 29 | — |

First-look effects usually shrink, so plan on the right-hand column: roughly 7 weeks of NBA slates for P1 and a full half-season for P2. P2 can be shortened by back-filling the ceiling features on 2024-25 and 2025-26 outcomes inside the walk-forward folds of CLA-007 §12.1, which needs sportsbook ladders (FB-LF-1, FB-LF-3) and no Kalshi prices. P3 (a) needs about 60 dates because it is a variance comparison across roughly 6 games per date.

### 9.5 Tickets

| ID | Owner | Deliverable | Acceptance |
|---|---|---|---|
| OC-BV-1 | OpenCode | `research/live_snipe/blowup_veto.py` and `tests/test_blowup_veto.py` as a patch for review | T01–T29 pass; no existing test changes |
| OC-BV-2 | OpenCode | Gate hook (§7.2) and `place_combo` pass-through and log (§7.3) | T02, T04, T30 pass; default-off output identical on all existing fixtures |
| OC-BV-3 | OpenCode | `scripts/build_blowup_features.py` and the flat box file | Reproduces the §3 counts on the frozen Dec 26 fixture; refuses to run on stale box data |
| OC-BV-4 | OpenCode | `scripts/grade_blowup_shadow.py` and the daily report | Report for a replayed Dec 26 matches §3; no database access |
| FB-BV-1 | Freebuff | Independent Python recompute of §2 with a date-clustered bootstrap | Tables within rounding of this report, or a written discrepancy list |
| FB-BV-2 | Freebuff | Back-fill ceiling and minutes-volatility features on the CLA-007 folds F1 and F2 | P1 and P2 metrics per fold with intervals |
| FB-BV-3 | Freebuff | Positions for players in the forecast file, so `bv_inj_vacancy_game` can be restricted to bigs | Position coverage ≥ 95% of 20-minute players |

---

## 10. Interactions, conflicts and owner decisions

**With existing gates.**

- The negative-edge gate, model floor, wave exposure cap, CoS-094 quarantine and BP-59 3PT veto are unchanged and run first. The veto stage runs last and only adds.
- BP-85 already refuses early placement and unconfirmed goalies. The veto stage reads statuses where BP-85 reads timestamps; the two do not overlap. `bv_goalie_unconfirmed` is an alias and never fires without the BP-85 reason also firing.
- `check_leg_prechecks` in `place_combo.py` keeps its Out-versus-fresh-pull comparison. `bv_inj_return_risk` is the same condition seen from the YES side; when both fire, the existing refusal is the operative one.
- BP-87 (working tree, §3A) runs before the veto stage. Its rule 3 refuses nearly every rebounds and points NO leg, so in enforce modes the ceiling and minutes-volatility codes will mostly act on assists NO legs and on whatever BP-87 lets through. Its rule 2 (one ticket per NO leg) replaces the two-ticket family cap CLA-007 proposed for NO legs. Its rule 1 makes protected YES the default, which is the class §5 covers.
- CLA-007 flags (TRAP, BLIND, STEAM, family cap) are separate modules in that spec. This report does not re-specify them. The panel confirms BLIND: 292 legs with a 12pp+ gap hit 64.0% against a 61.0% ask and a 78.9% model.

**With standing orders.**

- Rule 7 (no per-game leg cap) is untouched. The vacancy codes are an information gate on a game's injury state, the same framing CLA-007 §7.3 used.
- Protected YES by default (BP-85) is honoured: no veto ever routes a leg back to the standard market.

**Decisions for the owner.**

| # | Decision | Why it needs one | Recommendation |
|---|---|---|---|
| D1 | Start S1 (shadow) now | It adds an import and a log write to the placement path | Yes. It cannot change a verdict |
| D2 | Whether skater props need both goalies CONFIRMED | BP-85 is an explicit directive; a swap is worth under 1pp on skater legs [P] | Keep BP-85 as is; revisit with the S2 count after 30 NHL slate dates |
| D3 | A cap on the protection premium | CLA-038 measured +3.19c against roughly 0.5c of value | Log at 2.0c in shadow; decide after the twin-quote study in CLA-038 §8 |
| D4 | Enforce the ceiling veto for Lock tickets before P2 completes | It shrinks the lock pool to about 16 NO legs per date | No. Wait for P2 or the F1/F2 back-fill |
| D5 | Whether a Value ticket should ever be refused for injury vacancy | The panel shows no mean cost; Dec 26 shows 73% of legs flagged at morning fill times | No. Warn only; the real lever is placing closer to tip, which BP-85 already forces |
| D6 | Fixed rungs (BP-87 rule 3) or a player-relative ceiling test for rebounds and points NO | Rule 3 passes 3 of 4,282 panel legs and refuses 146 lock-band legs that hit 96.6% against a 93.9% ask; the player-relative test rests on one exploratory look | Keep BP-87 as issued. Log the ceiling test on the full pool; revisit when P2 has its fresh dates or the F1/F2 back-fill is done |
| D7 | Assists NO as the remaining NO supply | After BP-87 and the 3PT veto, lock-priced NO legs are assists, which ran 1.7pp under ask (n=451, no interval computed) | Watch it in the shadow report before building NO-heavy tickets from assists |

---

## 11. Not verified, and other risks

- **Everything in §2 is exploratory.** Seventeen December dates already used by other studies; about 70 contrasts; thresholds (5.7 minutes, 20 minutes, the 0.85–0.97 range) chosen after looking. The 5.7 cut is the sample's 75th percentile.
- **No independent recompute.** All figures come from `jq`. The joins were validated one way only (realized stat against settlement, 10,683 of 10,685). FB-BV-1 exists to redo this in Python.
- **Jackknife, not bootstrap.** Seventeen clusters give wide and somewhat unstable errors; t intervals on 16 degrees of freedom are quoted where an interval is given.
- **Box coverage.** 344 of roughly 457 games. L20 and L10 windows skip the missing games, which makes them longer in calendar time than intended. 8,470 legs have 12–19 prior games and 3,448 have 20.
- **Name matching.** 7.9% of tracker legs did not match a forecast row and 15% of Dec 26 leg-placements did not. Unmatched legs are excluded, not treated as clean.
- **Forecast snapshot as the injury source.** Statuses come from the prediction file, not from the official report. A status that changed between the last snapshot and tip is not seen; that is the Dec 26 failure itself, and the panel cannot measure how often it happens.
- **Spread sign.** `blowout_spread` positive is read as underdog from two examples. If the sign is reversed, the two spread rows in §2.4 swap labels; the conclusion (no signal) is the same.
- **Positions.** The forecast file has no position field, so the rebound vacancy code counts any unresolved 20-minute player, not bigs only.
- **NHL.** No NHL outcome was analysed. The goalie codes are reason-code plumbing around an existing rule plus one untested age cap.
- **Steals, blocks, stocks, PRA.** Not in the tracker; `bv_hivar_series` is untested.
- **Protected Picks.** The 0.7pp credit combines a measured exit-type share (15 of 153 misses) with CLA-037's coverage factor, which that report labels a prior. How a scalar-settled protected leg flows through a combo payout is unconfirmed (CLA-037 §13). The protected legs' own outcomes on Dec 26 were not graded when this was written.
- **Dec 26 replay.** Fill times come from `ts_pt`; one ticket was skipped; four graded misses is the whole outcome sample.
- **Code not run.** The Python in §7 and §8 was written, not executed. Three names in the `place_combo` hunk must be confirmed (noted in §7.3).
- **Production files changed under this report.** BP-87 was written into `preplacement_gate.py` and `place_combo.py` by another process at 3:17–3:18 PM PT, about 12 minutes after I read them. I read only part of it. §1 and §4 describe the gate at HEAD; anything BP-87 changed outside the lines listed in §0 is not reflected. Whether BP-87 ships with tests, and whether the existing gate tests still pass with it, was not checked.
- **BP-87 numbers in §3A** use the tracker's threshold as the rung and its `model_p`; the gate reads the rung from the ticker suffix and the leg's own `model_p`. These should agree but the mapping was not verified leg by leg.
- **Correlation.** Ticket-level statements use independent products. Same-game dependence is the subject of CLA-002.

---

## Appendix A — thresholds

| Symbol | Value | Used by | Status |
|---|---|---|---|
| Unresolved statuses | Questionable, Doubtful, GTD (hard); Day-To-Day (soft) | BV-1 | [V] vocabulary in forecast files: Not listed, Out, Day-To-Day, Questionable, Suspension |
| Vacancy minutes | projected ≥ 20 | BV-1 | [H], from CLA-007 §7.3 |
| Multi-vacancy | u_game ≥ 2 | BV-1 | [H]; Dec 26 busts had u = 2 |
| Injury snapshot age | ≤ 30 min | BV-1 | [H] |
| Minutes SD window | last 10 available games, ≥ 5 required | BV-2 | [X] |
| Minutes SD cut | ≥ 5.7 min | BV-2 | [X] sample 75th percentile; −3.5pp ± 1.0 |
| Value penalty | `p_surv` − 0.03 | BV-2 | [X] measured shortfall |
| New role | `history_n` < 15 or `cold_start` | BV-2 | [X] weak |
| Blowout underdog | spread ≥ +8.0 | BV-3 | [X] no support; log |
| Blowout probability | ≥ 0.30 | BV-3 | [X] no support; log |
| Goalie status | both CONFIRMED | BV-4 | [V] existing BP-85 |
| Goalie observation age | ≤ 60 min | BV-4 | [H] |
| High-variance series | `KXNBASTL`, `KXNBABLK`, `KXNBASTOCK` | BV-5 | [H]; series names from CLA-038 |
| Low-CV points | CV < 0.45 | BV-5 | [X] post-hoc; log |
| Ceiling window | last 20 available games with ≥ 10 min | BV-6 | CLA-007 §6.1 |
| V1 margin β | points 1, others 0 | BV-6 | CLA-007 §6.5 |
| V2 | R20 = 0 and NM20 ≤ 1 (δ: points 3, others 1) | BV-6 | CLA-007 §6.5; [X] +2.6pp ± 1.1 for V1–V3 jointly |
| V3 | n20 ≥ 12 | BV-6 | CLA-007 §6.5 |
| Ceiling ask range | 0.85 ≤ ask < 0.97 | BV-6 | [X] effect absent outside it |
| Line distance | z < 1.0 | BV-6 | [X] −2.2pp ± 1.0; log |
| Protected exit credit | +0.007, capped at `p_mkt` + 0.007 | §5 | [X] and [P] |
| Protection premium cap | 0.02 | §5 | [H]; log |
| Feature age | ≤ 120 min | all | [H] |

## Appendix B — reproduction

All extracts are under `research/claude_architect/reports/CLA-053_scripts/`.

| File | Rows | How it was built |
|---|---|---|
| `nba_last_pretip.jsonl` | 15,666 | NBA rows of `research/forward_tracker/log.jsonl` with `logged_at < tip`, last row per `leg` |
| `nba_panel.jsonl` | 14,341 | Joined to `results.jsonl` on ticker, results yes or no; `hit = (result == side)` |
| `fc_rows.jsonl` | 31,760 | One row per player per `data/predictions/nba_2026-12-*.json`: date, fetch time, event id, team, effective status, projected minutes, blowout fields, history count, and (mean, SD) per market |
| `nba_panel_vf.jsonl` | 14,341 (13,215 matched) | Panel joined to the newest forecast snapshot fetched before tip, de-duplicated by player; adds u_team, u_game, z |
| `box_rows.jsonl` | 7,606 | One row per player who played in each final game of `data/raw/nba_v2/summary/*.json` |
| `nba_panel_box.jsonl` | 13,215 | Adds n20, M20, R20, NM20, L10 minutes SD, realized minutes and stat, periods, final margin |
| `pm_range.jsonl` | 1,587 | Minimum and maximum pre-tip projected minutes per player-game in the tracker |
| `d26_rows.jsonl`, `d26_replay.jsonl` | 31, 26 | Dec 26 ledger rows (fills and grading rows) and the per-ticket replay with leg-level flags |

Definitions used in every table: spread filter `ask − bid ≤ 0.05`; hit − ask = (Σ hit − Σ ask) / n; jackknife SE = sqrt((G − 1)/G · Σ(θ₍₋d₎ − mean θ)²) over the G = 17 tip dates, where θ is the flagged-minus-unflagged difference recomputed without date d.
