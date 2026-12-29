# CLA-029: NCAAF Bowl Opt-Out, Transfer-Portal Attrition and Motivation Nonlinearity Model

## Executive summary

1. **Nothing here is validated. Wire nothing.** The repo holds no tested bowl, opt-out, portal or coaching-change effect. Both existing CFB game models lost to the Kalshi midpoint in every cell, and the one bowl study (FBQ-743) ended NO EDGE.
2. **The market prices quarterback absence heavily, and mostly early.** In the 20 played 2026 bowls I could match, the line moved 4.4 points (95% CI 2.9 to 6.3) against the team whose top quarterback did not play. Each other missing skill starter moved it about 0.6 points (CI includes zero). Together they explain about half the variance of bowl line moves.
3. **Timing is the only open door.** About 2.5 of those 4.4 points were priced before Dec 11. But 1.3 points (CI 0.04 to 2.6) arrived in the last 24 hours, nearly all inside the last 6. Three of 17 games with a true near-kickoff close moved 3+ points on game day.
4. **Bowl results cannot certify an edge; line moves can.** Margin-versus-spread SD is about 15.6 points, so 400 team-games detect only a 1.9-point bias. The remaining line move has a measured SD of 1.4 to 1.6 points, so 100 flagged team-games detect about 0.4 points.
5. **The model is a market-anchored adjustment, not a new game model.** It outputs a mean shift, a variance multiplier and a CFB key-number margin distribution. Inputs are a depth-decay unit loss (convex in the number of departures), a separate QB downgrade, coaching flux, motivation terms and a hazard for absences not yet announced.
6. **Key-number hooks are a tie-break, not an edge.** Kalshi prices the 3 and 7 atoms about right (5.4c against 6.0% realised; 4.9c against 4.7%). At real asks in the 70-90c band, all twelve hook cells I tested returned +0.1% or worse after fees. The house-preferred favourite −2.5 leg was the worst large cell (hit 72.5% at a 78.8c ask).
7. **Line drift is mixed, not one-directional.** Over multi-day spans a move tends to continue (slope 0.38 to 0.50, CI excludes zero). In the last 24 hours games that had already moved 1.5+ points mostly gave some back (0 continued, 4 to 5 of 6 reversed). Both rest on one exposed season.
8. **Three capture gaps are time-critical.** No timestamped availability log exists. The odds harvester's NCAAF window ends today (Dec 26) with 35 of 57 bowl events not yet played. The Kalshi bowl ladder logger's last pass was Dec 24 14:33 PT, and no Dec 25-26 files exist.
9. **Five data defects found** in the harvested odds and ESPN fields, including home/away swaps (2 of 57 events), kickoff times rewritten after the fact (18 of 57) and two books frozen on a wrong line (§3.6).
10. **Not verified:** the run has no web access by design, so portal-window dates, Odds API history depth and every position-value prior are unverified and labelled as such.

**Author:** Claude (Chief Quant and Pre-Live Auditor). **Date:** 2026-12-26 PT. **Type:** research and spec only. No production file, database, service or git state was touched.

**Evidence labels**

| Label | Meaning |
|---|---|
| **[V]** | Read in a repo file this pass (path and line given) |
| **[Q]** | Quoted from a committed study that I read but did not re-run |
| **[Q¹]** | Quoted in the first pass of this brief; not re-read in this pass |
| **[C]** | Computed this pass from a derived parquet, jsonl or csv file, read-only |
| **[D]** | Hand arithmetic on [V], [Q] or [C] numbers |
| **[H]** | Hypothesis or design proposal |
| **[P]** | Prior value I chose; no estimate exists |
| **[U]** | Outside fact from memory, not verified |

---

## 1. Scope, and what changed in this pass

This is the second pass on the brief. The first pass wrote a full report, then the session ended on a rate-limit error. This pass re-read the cited source lines, recomputed every number, and added §3.2, §3.4, §3.5 and most of §3.6.

**Corrections to the first-pass report**

| First pass said | Now |
|---|---|
| "2026 bowl lines moved a lot and in one direction" | Mixed: multi-day continuation, last-day partial reversal (§3.3) |
| Line-move SD "roughly 2 to 2.5 points", inferred | Measured: 2.0 over the whole tracked window; 1.4 to 1.6 for the move remaining from T−96h onward (§3.3) |
| Favourite's line crossed 3 in 5 events | 7 events under a stated definition; the count depends on the definition (§3.3) |
| No favourite reversed | None reversed first-to-last; one game flipped favourite twice (§3.3) |
| A 3-point unpriced shift turns an 80% leg into 74.6% | 74.2% (exact Normal; the first figure was a linear approximation) [D] |
| Kalshi fee formula at `frozen_evaluator.py:13-16` | Lines 14-17 [V] |
| Atom table on 17,439 rungs | Recomputed with Nov 28-29 excluded, as house rules require: 17,300 rungs, 1,388 games. Conclusions unchanged (§3.1) |

**Constraints**

| Item | State |
|---|---|
| Databases | None opened. `data/odds_api_historical/checkpoint.sqlite` sits beside the parquet files I read and was not touched. |
| Files computed on [C] | `research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet`; `data/odds_api_historical/{game_snapshots,event_odds}/sport=ncaaf/`; `data/raw/cfb/{games,players}.jsonl`; `research/ncaaf_specialist/schedule_espn.csv`. |
| Web | Not used. The runner disallows web tools on purpose (`research/claude_architect/README.md:55` [V]), and I did not route around that through other connectors. Every outside fact is [U]. |
| Shell | One command was auto-denied by a syntax check (Python dict literals resembled shell brace expansion). I rewrote the same computation with `dict()` calls. Nothing was lost. |
| Temp files | Four pickle caches of derived data were written to `/tmp/cla029_*.pkl`. Nothing was written inside the repo except this report. |
| Processes | None inspected or touched. The logger finding in §3.6 comes from its log file and directory listing only. |
| Model estimates | None fitted beyond the descriptive regressions in §3. Every coefficient in §5 is a prior or a form to be estimated. |
| Bowl outcomes | Not examined. I did not look at how any 2026 bowl team performed against the spread, so those outcomes stay unexposed for availability tests. |

---

## 2. What the repo already knows

### 2.1 Prior results that set expectations

| Source | Finding | Consequence here |
|---|---|---|
| FBQ-743, `research/freebuff_runs/MASTER_FINDINGS.md:10846-10851` [V] | Bowl and late-season key-number study: NO EDGE. 21 bowl games on 9 ET dates. Only \|margin\|=7 differed (0/21 bowl against 21/225 regular), BH-significant, not Holm-significant. | One season cannot fit bowl-specific key-number weights. Use all-season weights (§5.9). |
| FBQ-743 report [Q¹] | Location tilts made ladder Brier worse against the closing-line baseline. The variance-only tilt was the only variant not worse, with CIs crossing zero. | Anchor on the market. Scale is the more plausible lever. |
| FBQ-743 report, table rows 23-24 [V] | 2026 residual SD against the closing spread: 15.78 regular (225 games), 15.56 bowl (21 games). | No sign of wider bowl dispersion. σ ≈ 15.6 is the working number. |
| FBQ-702, `MASTER_FINDINGS.md:5233` [V] | "CFB bowl opt-out counts NOT-TESTABLE-YET (missing data)". Late-season motivation in NFL, NBA, NHL and NCAAB: no edge. | This brief is that missing test. Motivation priors should be sceptical. |
| College replay, `research/college_pregame_2026-11-28/REPORT.md:43` [V] | Independent CFB spread model against Kalshi mid, 2026: Brier −0.0143 on 819 games, CI excludes zero. Winner and total are also worse [Q¹]. | A standalone CFB model is not a usable base. |
| Same report, line 58 [V] | Kalshi mid ECE on CFB spread ladders: 0.0077. Model: 0.0466. | The Kalshi ladder is the benchmark, and it is well calibrated. |
| `research/NEGATIVE_RESULTS.md:2754-2755` [V] | "CFB new team/transfer" and "CFB QB change": unavailable, n = 0. | Never tested. |
| `research/NEGATIVE_RESULTS.md:2974-2977` [V] | CFB margin and total 50/50 ridge-market blends fail in 2025 and 2026. | Same conclusion as the replay. |
| CLA-002 §4.7, `reports/CLA-002_copula_correlation_spec.md:187-196` [V] | Football hook module. "NCAAF needs its own pmf; none was found." Key number 3 already priced in NFL (EXT-006). | §5.9 supplies the CFB pmf spec. §3.1 and §3.2 test the pricing claim for CFB. |
| `BLAINE_STANDING_ORDERS.md:509` [V] | For ~80% football alt-spread legs favour −6.5, −2.5, +3.5, +7.5. | All four are listed Kalshi rungs. §3.2 tests them at real asks. |

### 2.2 What the existing CFB code can and cannot see

| Fact | Evidence |
|---|---|
| The game model uses 11 lagged scoring, pace and rest columns. No roster, injury, coach or motivation input. | `models/v2/cfb/games.py:16` [V] |
| Team history is the last 10 games shrunk by 3 pseudo-games toward 28 points and 65 plays. No opponent adjustment. | `games.py:50-51` [V] |
| Margin is a Normal with one residual SD. No key-number atoms. | `games.py:68-69, 88-92` [V] |
| Historical odds are flagged `timing_certified: False`. | `games.py:39` [V] |
| The only QB-change feature looks backward: it fires when the attempts leader differed between the team's last two games. It cannot see an announced bowl opt-out. | `models/v2/cfb/core.py:85` [V] |
| Rosters for future games are "a plausibility proxy, not availability confirmation". | `core.py:41` [V] |
| The summary parser creates a row for every athlete in any box-score group but keeps only passing, rushing and receiving values. Defenders appear as `UNK` rows with no stats. Offensive linemen never appear. | `models/v2/cfb/data.py:125-146` [V] |
| The bowl shadow run "is not credible": correlation 0.23 with the ESPN spread, opposite favourite in 14 of 41 games. | `research/ncaaf_specialist/bowl_shadow_eval.md:10-12` [V] |

### 2.3 Data on disk

| Dataset | Coverage | Use |
|---|---|---|
| `data/raw/cfb/games.jsonl` | 336 games, 2026 only, Oct 27 2026 to Jan 25 2027; 309 completed [C] | Schedule, ESPN DraftKings open and close |
| `data/raw/cfb/players.jsonl` | 20,735 rows, 2026 only; 971 QB, 2,625 rush, 2,939 receive, 14,200 `UNK` [C] | Participation presence (§3.4) |
| ESPN raw CFB 2023-26 | Offloaded on Nov 22: 16,453 files, 1.91 GB (`INVENTORY.md:9` [V]) | Must be restored for any multi-season test |
| Kalshi replay parquet | 323,341 price rows; KXNCAAFSPREAD 21,027 tickers, 1,469 games, Aug 27 to Nov 28 2026 [C] | §3.1, §3.2 |
| Kalshi bowl ladder log | `research/ncaaf_specialist/ladder_log/`, every 45 minutes from Dec 8, four series (`README.md:10-11` [V]). **Last pass Dec 24 14:33 PT** (§3.6) | Forward test on real asks |
| Odds API NCAAF | 57 events, 27 books, 64 snapshot times from Dec 11 22:25Z to Dec 26 18:55Z; close alt ladders for 22 events from 9 US books (13,002 alt-spread rows; no Pinnacle) [C] | §3.3 to §3.6 |
| Kalshi CFB history before 2026 | None; earliest listing 2026-08-28 (`INVENTORY.md:19` [V]) | Prior bowl seasons can only be tested against sportsbooks |
| Availability history | One manual snapshot, Dec 8 2026 (`bowl_tracker.md`), not machine-readable, no per-item timestamps [V] | The main gap (§6.2) |

---

## 3. Measurements from this pass

All are descriptive, on one season that earlier work has already exposed. None is a promotion claim. Bootstrap intervals use 2,000 to 4,000 game-level draws, seed 29029. They are not clustered by date, so they are somewhat too narrow.

### 3.1 Does Kalshi price CFB key numbers correctly? [C]

**Setup.** Kalshi spread markets read "Team wins by over X.5 points". The price gap between adjacent rungs k−0.5 and k+0.5 is therefore the market's probability that the team wins by exactly k. I compared that gap with how often it happened.

- Sample: last fully pregame hourly candle (median 1.0 hour before kickoff), bid and ask both present, ask − bid ≤ 5c, Nov 28-29 ET excluded. 17,300 rungs, 1,388 games, Aug 27 to Nov 27 2026.
- Unit: one (game, team) pair with both rungs present. Both teams of a game can appear.

| k | Pairs | Games | Implied | Realised | Difference (pp) | 95% CI (pp) |
|---:|---:|---:|---:|---:|---:|---|
| 2 | 940 | 478 | 1.66% | 2.02% | +0.36 | [−0.48, +1.29] |
| **3** | 938 | 481 | 5.37% | 5.97% | +0.60 | [−0.80, +2.02] |
| 4 | 934 | 485 | 2.27% | 2.25% | −0.02 | [−0.90, +0.97] |
| 5 | 924 | 486 | 1.54% | 1.41% | −0.14 | [−0.83, +0.63] |
| 6 | 921 | 488 | 1.96% | 1.41% | −0.55 | [−1.23, +0.24] |
| **7** | 921 | 488 | 4.86% | 4.67% | −0.19 | [−1.48, +1.18] |
| **10** | 924 | 491 | 2.84% | 1.73% | −1.10 | [−1.88, −0.23] |
| 11 | 885 | 491 | 1.44% | 1.69% | +0.25 | [−0.54, +1.08] |
| **14** | 820 | 493 | 3.11% | 2.07% | −1.03 | [−1.93, −0.03] |
| 17 | 622 | 462 | 2.64% | 2.57% | −0.06 | [−1.20, +1.13] |
| 21 | 303 | 303 | 3.64% | 5.28% | +1.64 | [−0.70, +4.26] |
| 24 | 306 | 306 | 2.69% | 3.92% | +1.24 | [−0.75, +3.55] |

Restricted to pairs whose lower rung is priced 25-75c: k=3 implied 6.31% against 6.73% realised; k=7 5.86% against 6.48%; k=10 3.79% against 2.25% (CI [−2.86, −0.10]); k=14 4.42% against 2.65% (CI [−3.30, +0.04]).

**Reading.**
- **3 and 7 are fairly priced.** The hook costs about what it is worth. This extends the EXT-006 NFL conclusion to CFB on Kalshi.
- **10 and 14 look over-priced by about 1pp.** Neither survives a 12-test Bonferroni correction (10 is at roughly p = 0.01 two-sided [D]).
- **The over-pricing sits on the near rung.** "Wins by over 9.5" settled 1.76pp below its mid (CI [−4.06, +0.45]); "over 10.5" settled 0.41pp below. The 13.5 and 14.5 rungs are both within noise.

### 3.2 Do the house hook legs pay at real asks? [C]

**Setup.** Same sample. A leg is bought at the ask (YES) or at 1 − bid (NO), with the exact taker fee `ceil(0.07 × P × (1−P) × 100)/100` (`frozen_evaluator.py:14-17` [V]). Only legs priced 70-90c are kept, to match the ~80% directive.

| Leg | Legs | Mean price | Hit rate | ROI after fee | 95% CI |
|---|---:|---:|---:|---:|---|
| YES "over 2.5" (favourite −2.5, house-preferred) | 233 | 78.8c | 72.5% | −10.2% | [−17.4, −3.1] |
| YES "over 3.5" (favourite −3.5) | 157 | 78.9c | 79.6% | −1.5% | [−9.6, +6.2] |
| YES "over 6.5" (favourite −6.5, house-preferred) | 125 | 76.9c | 78.4% | +0.1% | [−9.6, +9.3] |
| YES "over 7.5" (favourite −7.5) | 78 | 77.0c | 70.5% | −10.1% | [−24.3, +2.9] |
| NO "over 3.5" (opponent +3.5, house-preferred) | 319 | 80.1c | 79.0% | −3.6% | [−9.2, +1.8] |
| NO "over 2.5" (opponent +2.5) | 301 | 79.6c | 77.7% | −4.6% | [−10.5, +1.2] |
| NO "over 7.5" (opponent +7.5, house-preferred) | 381 | 80.9c | 80.6% | −2.1% | [−6.6, +2.1] |
| NO "over 6.5" (opponent +6.5) | 374 | 80.4c | 81.8% | −0.2% | [−5.1, +4.5] |
| YES "over 9.5" | 60 | 77.3c | 66.7% | −15.1% | [−30.9, −0.7] |
| YES "over 10.5" | 47 | 76.6c | 68.1% | −13.1% | [−29.6, +3.4] |
| NO "over 10.5" | 417 | 81.2c | 77.7% | −6.1% | [−10.7, −1.4] |
| NO "over 9.5" | 402 | 80.5c | 78.9% | −3.6% | [−8.3, +1.0] |

**Reading.**
- **No cell made money.** The best is +0.1%.
- **The preferred hooks split two against two with their neighbours.** −6.5 and +3.5 did better than −7.5 and +2.5. −2.5 and +7.5 did worse than −3.5 and +6.5.
- **Favourite-minus legs were the weak form.** Four of six YES cells hit 6 to 11 points below their ask. Pooled by leg count, YES cells returned −7.0% and NO (underdog-plus) cells −3.4% [D].
- **Caution.** Twelve cells, one season, overlapping games, no multiplicity correction. Treat this as "the hook rule buys no edge", not as "fade favourites".

**Late-season check.** Kalshi spread-ladder Brier was 0.1757 on Aug 27-Nov 9 (12,301 rungs, 1,126 games) and 0.1731 on Nov 10-27 (4,999 rungs, 262 games). In neither period does any of five price buckets have a calibration CI that excludes zero. There is no late-season calibration break to exploit in this sample.

### 3.3 How much, and when, did 2026 bowl lines move? [C]

**Setup.** Five-book median spread (Pinnacle, Circa, DraftKings, FanDuel, BetMGM), using only rows captured at least 60 minutes before that row's kickoff time. The team is fixed by name per event (§3.6). h is the implied margin for the alphabetically first team.

**Size of moves, 57 events, first to last usable snapshot**

| Statistic | Value |
|---|---|
| Median days tracked | 12.0 |
| \|last − first\|, median / 75th / 90th / max | 1.0 / 2.0 / 3.7 / 6.5 points |
| SD of (last − first) | 2.03 points |
| Share moving 2+, 3+, 4+ points | 28.1% / 17.5% / 10.5% |
| Initial favourite extended / shortened / unchanged | 49% / 32% / 19% (mean +0.63 points toward the favourite) |
| \|h\| passed through 3 (strictly on both sides) | 7 events |
| \|h\| passed through 7 | 4 events |
| Favourite differs, first against last | 0 events |
| Favourite flipped at least once on the path | 1 event (BYU-Indiana, flipped twice) |
| Daily changes | SD 0.53 points; 23% of event-days non-zero; lag-1 autocorrelation +0.10 (535 pairs) |

These understate the full move. The first snapshot is Dec 11, days after pairings, and 35 of the 57 events had not kicked off at the last snapshot.

**Move still to come, 22 played games** (close = last consensus at least 60 minutes before kickoff)

| Decision time | n | SD of remaining move | Mean \|remaining\| |
|---|---:|---:|---:|
| T−168h | 16 | 2.07 | 1.53 |
| T−96h | 21 | 1.47 | 0.88 |
| T−48h | 21 | 1.56 | 0.89 |
| T−24h | 21 | 1.44 | 0.98 |
| T−6h | 22 | 1.44 | 0.93 |

- **The remaining-move SD does not shrink between T−96h and T−6h.** Most late variance arrives on game day.
- Five of the 22 have no snapshot inside 15 hours of kickoff, so their "close" is early. Of the other 17, **three moved 3 or more points inside the last 6 hours**: San Diego State-UNLV (3.5), Jacksonville State-Louisiana (3.0) and BYU-Indiana (3.0).
- Those moves are real, not artefacts. For San Diego State-UNLV all eight books I inspected stepped together: +3 at 01:55Z, +4.5 to +5.5 at 18:25Z, +6.5 at 22:55Z, +7 fifteen minutes before kickoff.
- The harvester took no snapshot between about 02:00Z and 18:00Z on those days, so the hour of each move is unknown.

**Does a move continue? (test T4, descriptive)** "So far" is measured on one book set and "remaining" on a disjoint set, to avoid the shared-endpoint artefact (§7, L14). S1 = Pinnacle and Circa; S2 = DraftKings, FanDuel and BetMGM.

| Split | Books | n | Slope of remaining on so-far | 95% CI | Games moved 1.5+: continued / reversed / flat |
|---|---|---:|---:|---|---|
| First half against second half of tracked window (4+ days) | S1 → S2 | 43 | +0.45 | [+0.23, +0.94] | 5 / 0 / 3 |
| Same | S2 → S1 | 39 | +0.50 | [+0.22, +1.16] | 9 / 0 / 0 |
| Same | Same five | 55 | +0.38 | [+0.16, +0.83] | 5 / 0 / 5 |
| First snapshot to T−96h, against T−96h to close | S1 → S2 | 17 | +0.15 | [−0.02, +0.75] | 1 / 0 / 4 |
| First snapshot to T−24h, against T−24h to close | S1 → S2 | 17 | −0.14 | [−0.53, +0.30] | 0 / 4 / 2 |
| Same | S2 → S1 | 17 | −0.12 | [−0.40, +0.31] | 0 / 5 / 1 |
| First snapshot to T−6h, against T−6h to close | S1 → S2 | 17 | −0.13 | [−0.49, +0.25] | 2 / 4 / 3 |

**Reading.**
- **Multi-day continuation.** A move in the first half of the window predicts more of the same in the second half. It holds in both book directions, so it is not only one book group lagging the other.
- **Last-day give-back.** Games that had moved 1.5+ points by T−24h gave back a mean 1.0 to 1.2 points (SE 0.4 to 0.5, n = 6). Alabama-Cincinnati and BYU-Indiana supply most of it.
- **Neither is a rule.** The half-window sample includes 35 unfinished games; the last-day sample is six games. Test T4 must be two-sided and split by horizon (§8.2).

### 3.4 How many starters actually sat, and against what baseline? [C]

**Setup.** For each team in the 21 bowls played Dec 12-24, I took its last four games before Dec 5 (the files start Oct 27). Starters: QB1 = most pass attempts; RB1 = most carries among players with under 10 attempts; receivers = top three by targets. A starter "sat" if he has no row at all in the bowl box score. The reason is unknown: injury, opt-out, portal or benching all count.

**Placebo.** The same rule applied to each team's final regular-season game, with starters taken from its earlier games (138 teams).

| Group | Sat in bowl (42 team-games) | Sat in placebo game (138 teams) |
|---|---:|---:|
| QB1 | 7 of 42 = 16.7% | 13.0% |
| RB1 | 6 of 42 = 14.3% | 9.4% |
| Top-three receivers | 27 of 126 = 21.4% | 11.1% |
| Skill starters missing per team (of 5) | mean 0.95 | mean 0.56 |

Distribution of the bowl count per team: 0 missing in 18 team-games, 1 in 10, 2 in 12, 3 in 2. Variance 0.92 against mean 0.95.

**Reading.**
- **The ordinary absence rate is large.** More than half of bowl absences under this definition would have happened in any week. A count feature must be measured against a same-definition baseline, or it mostly measures routine injuries.
- **The bowl excess is about 0.4 skill starters per team,** concentrated in receivers. The QB1 excess (16.7% against 13.0%) is 1.5 quarterbacks in 42 team-games and is not distinguishable from zero.
- **No clustering shows up.** Variance is about equal to the mean, so these early, mostly Group-of-5 bowls show no mass-exodus tail in skill positions. The cascade term in §5.3 should start with a prior near zero.
- **Blind spots.** Defenders and linemen are invisible in this file (§2.2). The sample is early bowls only; later, bigger bowls may differ.

### 3.5 How does the market value those absences, and when? [C]

**Setup.** 20 of the 21 played bowls matched by team name to the odds harvest. Move = ESPN DraftKings open to the five-book close at T−60 minutes, signed toward the home-listed team. Regressor = home-minus-away difference in realised absences from §3.4. These are hindsight labels: this measures what the market did, not what anyone could have known.

| Regression (n = 20) | Estimate | 95% CI |
|---|---:|---|
| Total move on QB1 difference | −4.42 points | [−6.25, −2.92] |
| Total move on QB1 difference and non-QB skill difference | QB1 −4.52; other starter −0.63 | [−6.91, −2.48]; [−1.57, +0.35] |
| R² of the two-variable fit | 0.54 (residual SD 2.59 against 3.62 raw) | |
| Same QB1 regression using ESPN close instead (n = 21) | −5.34 points | [−7.17, −3.72] |

Mean absolute total move: 4.42 points in the 6 games with a QB1 missing, 2.29 points in the other 14.

**When the QB repricing happened**

| Segment | Slope on QB1 difference | 95% CI |
|---|---:|---|
| ESPN open → first harvested snapshot (Dec 11) | −2.50 | [−4.35, −0.67] |
| Dec 11 → T−24h | −0.58 | [−2.03, +1.12] |
| T−24h → close | −1.33 | [−2.58, −0.04] |
| T−6h → close | −1.25 | [−2.55, −0.13] |

**Reading.**
- **The close prices a missing QB1 at about 4.4 points** in this sample of mostly Group-of-5 teams. That replaces my unverified 3-to-7-point recollection as the Stage-0 anchor (§5.5).
- **Other skill starters are worth about 0.6 points each to the market,** consistent with the 0.3 to 0.4 priors in Appendix A and not distinguishable from zero here.
- **About 30% of the QB value (1.3 of 4.4 points) is priced on game day.** That is what an efficient market does when the news itself arrives on game day. It becomes an edge only if our status model at T−24h predicts the absence better than the price does. That is test T3.
- **Two examples.** Jacksonville State (QB1 sat): favoured by 1.5 at the ESPN open, a 2.5-point underdog by Dec 11, still +3 six hours out, +6 at the close. Tulsa (QB1 sat): −6.5 until T−96h, −5.5 at T−24h, −4.5 at T−6h, −3.5 at the close.
- **Limits.** n = 20, one season, ESPN open time uncertified. A QB hurt before the open is already in the open, which biases the slope toward zero.

### 3.6 Data defects and capture gaps [C]

| # | Finding | Consequence |
|---|---|---|
| 1 | **Home and away swap between snapshots** in 2 of 57 events (Buffalo-North Texas from Dec 14 19:25Z; Fresno State-South Alabama from Dec 14 16:00Z). | Filtering on `outcome == home_team` follows a different team part-way. Key teams by name (§7, L10). |
| 2 | **`commence_time` changes in 18 of 57 events,** by 3 to 12 minutes, to values with seconds such as 19:33:06Z. These are actual kickoff stamps written after the fact. | "Scheduled kickoff" must be the earliest value seen. Pregame filters must use the row's own value (L8, L13). |
| 3 | **In-play rows sit inside later snapshots** (Jacksonville State-Louisiana shows 24.5 at 21:25Z, after a 19:03Z kickoff). | Excluded by the 60-minute rule; any script without it is contaminated. |
| 4 | **Two sister books (BetOnline, LowVig) held BYU at −7.5** for BYU-Indiana through the whole final day while six other books sat between +1.5 and −1.5. | An all-book median needs an outlier screen or a fixed sharp set (L16). |
| 5 | **ESPN "close" differs from the five-book T−60 close** by 1.5+ points in 3 of 20 games (Texas State-Western Michigan 16.5 against 13.5; Georgia Southern-Toledo 13.5 against 10.5; Liberty-New Mexico 1.5 against 3.0). | ESPN close is not a certified closing line. It may include the final hour or in-play values (L17). |
| 6 | **Odds harvester window ends today.** `harvest_historical_odds.py:50` ends the 2026 NCAAF season at Dec 14 and `:53` ends the current window at Dec 26 [V]. The last snapshot is Dec 26 18:55Z. 35 of 57 events have not been played. | The rest of this bowl season is not being captured unless the window is extended. |
| 7 | **Kalshi ladder logger appears stopped.** Last line of `ladder_log/logger.log` is a pass at Dec 24 14:33 PT. No `ladders_2026-12-25` or `-26` file exists. Dec 20 has only a `.tmp` file. Directory size is 3.1 MB against a 45 MB cap, so the cap is not the cause. | Real bid and ask for Dec 25 onward are being lost. I did not inspect or restart the process. |
| 8 | **Football "open" is fixed at 96 hours** before kickoff in the harvester (`:287` [V]). | That is after most bowl news (§3.5: over half the QB repricing precedes Dec 11). |

---

## 4. Why outcomes cannot certify this, and what can

**Outcome tests.** Take σ = 15.6 points. A bias of b points in n games has standard error 15.6/√n. Detecting it with 80% power at one-sided 5% needs b ≥ 2.49 standard errors [D].

| n team-games | SE (points) | Smallest detectable bias | In cover probability |
|---:|---:|---:|---:|
| 42 (one bowl season, one side per game) | 2.41 | 6.0 | 15pp |
| 100 | 1.56 | 3.9 | 10pp |
| 200 | 1.10 | 2.7 | 7pp |
| 400 (about five seasons, both sides) | 0.78 | 1.9 | 5pp |

One point is about 2.6pp of cover probability at the main line (φ(0)/15.6 [D]). A closing line wrong by 1.9 points on a flagged subset is not plausible. An against-the-close outcome test can only kill an idea, never promote one.

**Line-move tests.** The move from a decision time to the close has a measured SD of about 1.5 points (§3.3).

| n flagged team-games | SE of mean remaining move | Smallest detectable |
|---:|---:|---:|
| 50 | 0.21 | 0.53 points |
| 100 | 0.15 | 0.37 points |
| 200 | 0.11 | 0.26 points |

- The move is about 100 times less noisy than the outcome in variance terms ((15.6/1.5)² [D]).
- The move distribution has a fat tail (three 3-point game-day moves in 17 games), so use bootstrap intervals, not the Normal formula.

Two design rules follow.

1. **Value players with the market's own moves, not with final scores** (§3.5 is the pilot; test T2 is the full version).
2. **Define edge as predicted remaining move** from the decision time to the close (tests T3 and T4). Use outcomes only as a guardrail.

**What an edge must clear.** One point at an 80% rung is about 1.8pp, and at a 90% rung about 1.1pp [D]. The taker fee is 1.75c per contract at 50c and 1.12c at 80c [D from the formula]. Half the bid-ask spread adds about 0.65c on tight bowl rungs [Q¹]. A taker therefore needs roughly 1 to 1.5 points of true remaining move to break even. The whole game-day QB repricing in §3.5 is 1.3 points, and that is with perfect hindsight.

**Why availability still matters without an edge.** A 3-point unpriced shift turns an 80% alt-spread leg into about 74.2% [D]. That is the over-statement the blueprint blames for Nov 4 (`research/MODEL_BLUEPRINT.md:6` [V]). Three of 17 games moved that far on game day. The first product of this work is honest leg probabilities and a veto list, not picks.

---

## 5. Model specification [H]

### 5.1 Notation and decision times

- Each game has a **canonical team A**: the alphabetically first normalised team name. Never "home" (§3.6).
- **M** = points A − points B. No ties in CFB.
- **h_T** = market-implied expected margin for A at time T: minus A's consensus spread. The consensus is the five-book median of §3.3.
- **h_0** = the same at the reference time: the first snapshot after the matchup is announced. For later CFP rounds, the first snapshot after the previous round ends.
- **Decision grid:** kickoff minus 14 d, 7 d, 72 h, 24 h, 6 h, 75 min, 15 min. Late regular-season games use 96 h, 24 h, 75 min.
- **ET slate date:** America/New_York date of kickoff. Nov 28-29 2026 stay excluded from every fold, per house rule.
- **`available_ts`:** earliest time we could have known a record. A feature at T may use only records with `available_ts ≤ T`.

### 5.2 Pre-attrition roster and player value

**Roster.** The pre-attrition roster of team i is every player who took part in at least one of the team's last four regular-season or conference-title games. It is frozen at the final whistle of the last such game. A current-roster API call is banned: it silently drops players who have left (§7, L7).

**Starter.** A player is a starter if he ranks inside the slot count S_g of his position group by the share below.

| Group g | Slots S_g | Share measure |
|---|---:|---|
| QB | 1 | Dropbacks (attempts + sacks) |
| RB | 1 | Carries + targets |
| WR | 3 | Targets |
| TE | 1 | Targets, or snaps if available |
| OL | 5 | Starts from a depth chart; box scores cannot see linemen |
| DL (interior + edge) | 4 | Tackles + 2×TFL + 3×sacks |
| LB | 2 | Same |
| CB | 2 | Tackles + 2×passes defended |
| S | 2 | Same |

**Value in points.** For a non-QB player p in group g:

```
v_p = w_g × share_p × (1 + κ_t × z_p)
```

- `w_g` is the spread value of an average full-time starter in group g (Appendix A, all [P]).
- `share_p` is his share relative to an average starter in the group, capped at 1.5.
- `z_p` is a talent score in [−1, +2]: 0 by default, +1 for all-conference second team, +2 for first team or better. Honours count only if announced before T.
- `κ_t = 0.5` [P].

**Banned value inputs.** Actual NFL draft position (known only the following April). End-of-season statistics that include the bowl. Any roster or depth chart captured after T.

### 5.3 Probability a player does not play

Each player has `a_p(T)` = P(does not play | information at T).

**Announced status.** The latest availability event with `available_ts ≤ T` sets the value.

| Status | a_p [P] | Note |
|---|---:|---|
| Injury, ruled out | 1.00 | |
| Opt-out confirmed by player or coach | 0.98 | |
| Suspended or academically out | 0.97 | |
| Portal entry or stated intent | 0.90 | Some entrants play the bowl; estimate by regime |
| Doubtful | 0.85 | |
| "Decision pending", "weighing" | 0.50 | |
| Questionable | 0.45 | |
| Coach "expects him to play" | 0.10 | |
| Player confirms he will play | 0.03 | |

Every value is a prior. Ticket C29-08 replaces each with its observed rate.

**Hazard for unannounced starters.**

```
logit π_p(T) = α_g[position group]              ← ordinary absence rate, from placebo weeks
             + α[regime] + α[bowl tier]          ← the bowl excess
             + b1·draft_tier_p + b2·is_QB_p + b3·draft_eligible_p
             + b4·coach_flux_i + b5·disappoint_i
             + b6·log(1 + N_i(T)) + b7·days_to_kickoff/7 + b8·late_injury_p
```

- **`α_g` is new in this pass.** §3.4 shows an ordinary absence rate of 9% to 13% per skill starter. Fit `α_g` on regular-season weeks with the same starter definition, then fit the bowl terms as an excess over it.
- `draft_tier_p` comes from a public board published before T: 0 none, 1 day three, 2 day two, 3 first round.
- `N_i(T)` is the count of teammates already announced out. `b6` is the cascade. Prior mean 0: §3.4 shows no clustering in skill-position counts.
- `bowl tier` separates CFP games from the rest. Expect a strongly negative CFP intercept.
- `regime` is the portal-window rule set for the season (§5.11).
- Fit with L2 logistic regression on earlier seasons only. Label = did not play in the bowl (§6.4).

Then `a_p(T) = π_p(T)` for unannounced starters.

**Expected further departures.** `E[ΔN_i | T] = Σ over unannounced starters of π_p(T)`.

### 5.4 Nonlinear unit loss (the count convexity)

The k-th loss in a position group costs more than the first because its replacement comes from deeper on the bench.

For group g on team i, sort the absent players by value, highest first. The k-th vacancy is filled by a reserve worth

```
r_k = ρ_g × λ_g^(k−1) × v̄_g
```

where `v̄_g` is the mean starter value in the group, `ρ_g` is how much of a starter the first reserve retains, and `λ_g` is the decay per further step. The group loss is

```
ℓ_g = Σ_k max(0, v_(k) − r_k)
```

**Worked example [D].** Five equal linemen each worth 1 unit, ρ = 0.75, λ = 0.80.

| Linemen out | 1 | 2 | 3 | 4 | 5 |
|---|---:|---:|---:|---:|---:|
| Cumulative loss (units) | 0.25 | 0.65 | 1.17 | 1.79 | 2.48 |
| Marginal loss | 0.25 | 0.40 | 0.52 | 0.62 | 0.69 |

The third lineman costs about twice the first. That is the structural nonlinearity. It needs two parameters per group, not a free curve.

**Because absences are uncertain, simulate.** Draw each player's absence as Bernoulli(a_p), 10,000 draws per team, and compute `ℓ_g` exactly on each draw. Sample ρ and λ from their priors in each draw as well, so parameter uncertainty reaches the tails (`MODEL_BLUEPRINT.md:22` [V]). The mean over draws feeds location; the variance feeds scale.

**Team-level threshold.** Beyond depth, a mass exodus may signal a team that has stopped competing. Add one hinge on the expected count of absent starters:

```
N_eff,i = Σ over starters of a_p
collapse_i = max(0, N_eff,i − N0),   N0 = 4 [P]
```

**What the pilot can and cannot say.** §3.5 finds a roughly linear 0.6 points per non-QB skill starter, with an interval that includes zero. Twenty games cannot detect curvature. The convexity stays a structural prior until T7 runs on several seasons.

### 5.5 Backup QB downgrade

The QB is priced separately.

```
ΔQB_i = a_QB1 × plays × (θ_QB1 − θ_next) + (extra if the second QB is also out)
```

- `θ` is points per play for a QB (opponent-adjusted EPA per dropback, or adjusted yards per attempt scaled to points).
- Shrink each QB: `θ_hat = (n × observed + n0 × prior) / (n + n0)` with `n0 = 200` dropbacks [P].
- `prior` for a backup with little tape comes from recruiting composite and class year, centred 0.10 points per play below the starter's conference average [P].
- `plays` is the team's expected dropbacks plus designed QB runs, about 35 to 45.
- Backup uncertainty adds `plays² × Var(θ_next)` to the variance.

**Anchors.**
- **Market value of a missing QB1: 4.4 points, CI 2.9 to 6.3** (§3.5 [C]). At 40 plays that implies a starter-to-backup gap of about 0.11 points per play, which matches the 0.10 prior [D].
- Missouri moved 6 points on its QB's opt-out report and settled about 4 to 4.5 lower (`stale_line_checks.md:55, 139` [V]; first-move size [Q¹]). The first move overshot by 1.5 to 2 points. One case; it argues for testing overreaction as well as underreaction.

**Flags.**
- `qb_room_wipeout`: QB1 and QB2 both at a_p ≥ 0.5.
- `backup_career_dropbacks < 50`.
- `days_backup_known`: longer notice means more first-team practice, which should shrink the downgrade.
- `qb_pending`: QB1 status is "decision pending" or questionable. A veto condition in §5.10. §3.5 shows 1.3 points of QB value still resolving inside the last 24 hours.

### 5.6 Coaching-change attrition

Coaching change acts through two channels. Model them separately so the effect is not counted twice.

| Channel | Where it enters |
|---|---|
| Indirect: more players leave | `coach_flux_i` in the hazard (§5.3) |
| Direct: scheme, play-calling, effort | Location and scale terms (§5.8) |

Team-level fields, each with its own `available_ts`:

| Field | Values |
|---|---|
| `hc_status` | incumbent; interim after firing; interim after departure; departing but coaching the bowl; new coach observing |
| `oc_gone`, `dc_gone` | 0/1 |
| `playcaller_change` | 0/1 on either side of the ball |
| `days_since_change` | at T |
| `coach_flux_i` | 1.0×(HC not incumbent) + 0.5×oc_gone + 0.5×dc_gone, capped at 2 [P] |

The Dec 8 tracker lists six interim head coaches for this bowl season (`bowl_tracker.md:28` [V]) and at least one departed coordinator (`:26` [V]). Six team-games: enough to log, far too few to estimate.

### 5.7 Motivation terms

Keep this group small. FBQ-702 found nothing in four other sports.

| Feature | Definition | Expected sign [H] |
|---|---|---|
| `disappoint_i` | Season-peak AP or CFP rank minus the rank implied by the bowl tier, standardised. Highest for teams that narrowly missed the playoff. | Negative for the team |
| `happy_i` | First bowl in 5+ seasons, or a 6-6 team, or a Group-of-5 team facing a power-conference opponent | Positive |
| `distance_diff` | Difference in travel distance to the site, in 500-mile units | Favours the closer team |
| `layoff_days` | Days since the team's last game | Scale only |
| `disappoint × collapse` | Interaction with §5.4's hinge | Negative; the "team that quit" case |

### 5.8 Location and scale

**Team loss index in points.**

```
Λ_i(T) = c_QB × ΔQB_i
       + c_U  × Σ_g ℓ_g                       (non-QB unit losses, §5.4)
       + c_X  × ℓ_OL × 1{backup QB starts}     (line-and-QB interaction)
       + γ    × collapse_i
       + d1 × coach_direct_i + d2 × disappoint_i − d3 × happy_i
```

**Model-implied line and gap.**

```
ĥ_T = h_0 − [Λ_A(T) − Λ_B(T)]
g_T = ĥ_T − h_T
```

`g_T > 0` means the market has moved against A by more than the model thinks it should, or has not yet moved in A's favour.

**Adjusted mean.** `μ_T = h_T + b_T × g_T`, where `b_T` is the estimated share of the gap that the market later closes, fitted per decision time (test T3). If T3 fails, `b_T = 0` and the mean is the market's.

**Adjusted variance.**

```
σ_T² = σ_base(|h_T|, total)² + Var(L_A) + Var(L_B)
     + η1 × (coach_flux_A + coach_flux_B) + η2 × max(0, layoff − 21 days)
```

- `σ_base` is the residual SD against the closing spread, by spread and total bucket, fitted on all FBS games of earlier seasons.
- `Var(L_i)` is the simulated variance of team i's lost value from §5.4 and §5.5.
- **Size check [D]:** two teams each with a 3-point SD of lost value raise σ from 15.6 to 16.2, or 3.6%. At an 84% rung that moves the probability by about 0.9pp. Scale alone is a calibration fix, not an edge, unless the fitted inflation is 10% or more.
- **Line risk adds almost nothing to variance [D].** A 1.5-point SD of remaining move raises σ from 15.6 to 15.67. The cost of placing early is not wider outcomes; it is buying a leg whose price already reflects news we have not seen.

**Staged parameters.** With about 200 bowl games per five seasons, fit in stages and stop at the first that fails out of sample.

| Stage | Free parameters | Everything else |
|---|---|---|
| 0 | One scale `c` on the whole prior index | Fixed at Appendix A |
| 1 | `c_QB`, `c_U`, `γ` | Fixed |
| 2 | Add `c_X`, `d1`, `d2`; ρ and λ pooled across groups | Fixed |
| 3 | Group-level `w_g` | Ridge toward priors |

### 5.9 Margin distribution, key numbers and hooks

**Distribution.** For integer m ≠ 0:

```
pmf(m) = base(m; μ_T, σ_T) × κ(|m|) / Z
base(m; μ, σ) = F((m + 0.5 − μ)/σ) − F((m − 0.5 − μ)/σ)
```

- `F` is a Student-t CDF scaled to unit variance, with degrees of freedom fitted (expect 8 to 15), or a Normal if the fit prefers it.
- `pmf(0) = 0`. Overtime mass is absorbed by κ at 1, 2, 3, 6, 7 and 8.
- `Z` normalises.

**Key-number weights.** For k in {1, 2, 3, 4, 6, 7, 8, 10, 11, 14, 17, 18, 21, 24, 28, 31, 35}:

```
κ(k) = (O_k + 20) / (E_k + 20)
```

`O_k` is the count of earlier-season FBS games with |margin| = k. `E_k` is the count the smooth base predicts for those games. All other k have κ = 1. Fit on every FBS game from earlier seasons, about 800 a year, not on bowls. Test one refinement only: κ by total bucket (at most 45, 45 to 58, above 58). Do not fit bowl-specific κ; 21 games gave a significant-looking and almost certainly spurious result (FBQ-743).

**Rung probabilities.**
- Kalshi "A wins by over j+0.5": `p = Σ over m ≥ j+1 of pmf(m)`. For team B, sum over m ≤ −(j+1).
- Sportsbook whole-number line j: win is the sum over m > j; push is `pmf(j)`.

**Mapping the house hooks to Kalshi.**

| Directive | Kalshi leg |
|---|---|
| Favourite −2.5 | YES on "favourite wins by over 2.5" |
| Favourite −6.5 | YES on "favourite wins by over 6.5" |
| Underdog +3.5 | NO on "favourite wins by over 3.5" |
| Underdog +7.5 | NO on "favourite wins by over 7.5" |

**Rung selection rule.** Parlay EV is the product of p over price (`MODEL_BLUEPRINT.md:4` [V]). So within the probability band:

```
choose the rung maximising   r(x) = p(x) / (ask(x) + fee(ask(x)))
```

Among rungs within 0.005 of the best r, take the one with the larger hook score `HR = pmf(first winning integer) − pmf(first losing integer)` (CLA-002 §4.7).

**Hook cost test.** Stepping from rung k+0.5 down to k−0.5 buys the atom at k. It is worth it only when the price difference, fees included, is below the model's `pmf(k)`.

**What §3.1 and §3.2 imply for the rule.**
- At 3 and 7 the atom's price equals its frequency. The hook preference is a tie-break and nothing more.
- At 10 and 14 the atom looked over-priced, which argues for the far side of those numbers until C29-06 re-tests it.
- Between two forms of an ~80% leg in the same game, prefer the underdog-plus (NO) form over the favourite-minus (YES) form. This is a provisional lean from one exposed season (§3.2), to be dropped if C29-06 does not confirm it.

### 5.10 Output record and interim risk veto

One JSON record per (game, T), written only to a research path:

```json
{
  "schema": "cfb_bowl_adjustment_v0",
  "game_id": "401874431", "team_a": "baylor bears", "team_b": "missouri tigers",
  "asof_ts": "2026-12-30T22:00:00Z", "t_label": "T-24h",
  "h_0": -7.5, "h_T": -3.0, "lambda_a": 0.4, "lambda_b": 4.9, "g_T": 0.3,
  "mu_T": -3.0, "sigma_T": 16.1, "sigma_mult": 1.03,
  "n_eff_a": 0.6, "n_eff_b": 2.1, "exp_more_out_a": 0.3, "exp_more_out_b": 0.8,
  "qb_pending": false, "coach_flux_a": 1.0, "coach_flux_b": 0.0,
  "rungs": [{"ticker": "...", "strike": 2.5, "side": "yes", "p": 0.552, "hr": 0.031}],
  "feature_hash": "sha256:...", "max_available_ts": "2026-12-30T21:10:00Z",
  "shadow": true, "admitted_to_picks": false
}
```

The numbers in this example are illustrative, not computed.

**Interim veto (risk control, no edge claimed).** Until anything passes, a CFB leg priced from the market should be skipped when any of these holds for its game:

1. `qb_pending` is true for either team.
2. The five-book line moved 2 or more points in the last 48 hours.
3. The backed team has `N_eff ≥ 3`.
4. No availability check was logged within 2 hours of placement.
5. The leg would be placed more than 6 hours before kickoff on a game where either QB1 has no confirmed status. (New in this pass: §3.3 and §3.5 put most late repricing inside the last 6 hours.)

### 5.11 Portal-rule regimes [U]

The rule set changes what "portal entry" means for a bowl, so it must be a model input and a fold-design constraint. My recollection, unverified:

| Seasons | Winter window | Effect on bowls |
|---|---|---|
| 2021-2023 | Opens the Monday after selection Sunday, 30 to 45 days | Entrants leave before the bowl |
| 2024 | Dec 9 to Dec 28 | Same, compressed |
| 2025 onward | Single window, Jan 2 to Jan 16; extra window after a head-coach change | Players announce intent in December; whether they play the bowl varies |

The repo's own tracker says the dates "were not verified" (`bowl_tracker.md:30` [V]). Ticket C29-01 must confirm them before any fold is built.

### 5.12 Late regular-season variant

The same machinery runs on weeks 12 to 14 and conference-title games with three changes.

| Item | Late-season setting |
|---|---|
| Roster freeze | The four games before the target game, rolling |
| Hazard | `α_g` plus `eliminated_i` (cannot reach six wins), `shutdown_candidate_p` (draft tier ≥ 2 on an eliminated team) and `interim_hc_in_season` |
| Motivation | `bowl_eligibility_on_line` (five wins with the sixth available), `title_race_alive`, the existing rivalry flag |
| Decision grid | T−96h, T−24h, T−75min |
| Target | Remaining line move (CLV), as for bowls |

§3.2 found no late-season calibration break in Kalshi ladders, so expect the same answer as for bowls: any value is in timing.

---

## 6. Data schemas

All new files live under `research/cfb_bowl/` (new directory, implementers' choice). Nothing is written under `models/`, `engine/` or `feeds/`.

### 6.1 `bowl_games.parquet` (one row per game)

| Column | Type | Note |
|---|---|---|
| `game_id` | str | ESPN event id |
| `oddsapi_event_id`, `kalshi_event` | str | Nullable |
| `season`, `window` | int, str | `window` in {late_reg, conf_title, bowl, cfp_r1, cfp_qf, cfp_sf, cfp_final} |
| `kickoff_sched_utc`, `kickoff_actual_utc`, `et_slate_date` | ts, ts, date | Scheduled = earliest value seen (§3.6 item 2) |
| `team_a`, `team_b` | str | Canonical normalised names; A is alphabetically first |
| `team_a_id`, `team_b_id` | str | ESPN ids |
| `matchup_set_ts` | ts | When the pairing became known |
| `neutral`, `indoor`, `venue_lat`, `venue_lon` | | |
| `pts_a`, `pts_b`, `went_ot` | int, int, bool | Label columns; never joined into features |

### 6.2 `availability_events.jsonl` (append-only, point in time)

| Field | Type | Note |
|---|---|---|
| `event_uid` | str | sha256 of team, player, type, source URL, `source_published_ts` |
| `season`, `team_id`, `game_id` | | `game_id` nullable until the matchup is set |
| `player_id`, `player_name_norm`, `pos_group` | | Null for coach events |
| `event_type` | enum | OPT_OUT, PORTAL_INTENT, PORTAL_ENTERED, PORTAL_WITHDRAWN, INJ_OUT, INJ_DOUBTFUL, INJ_QUESTIONABLE, SUSPENDED, DECISION_PENDING, EXPECTED_PLAY, CONFIRMED_PLAY, HC_FIRED, HC_DEPARTED, INTERIM_NAMED, OC_DEPARTED, DC_DEPARTED, PLAYCALLER_CHANGE |
| `source_name`, `source_url`, `source_tier` | | tier in {official, beat, tracker, rumour} |
| `source_published_ts` | ts | As stated by the source; may be null |
| `available_ts` | ts | Our capture time, or the web-archive capture time for backfill. **The only timestamp features may use.** |
| `text_sha256`, `supersedes_uid` | | |

Rules: never edit a line; a correction is a new line that supersedes. A backfilled item with no archive capture gets `available_ts` = kickoff and is unusable as a feature by construction.

### 6.3 `player_value_asof.parquet` (player × season, frozen at the last pre-bowl game)

`player_id, team_id, season, pos_group, depth_rank, is_starter, share, honours_tier, honours_ts, draft_tier, draft_tier_ts, recruit_composite, class_year, career_dropbacks, theta_hat, theta_sd, v_points, v_sd, frozen_ts`.

### 6.4 `dnp_labels.parquet` (label table, isolated)

`game_id, team_id, player_id, played (bool), detectable (bool), is_placebo_week (bool), reason_expost (nullable)`.

- `played` = the player appears in the box score in any stat group.
- `detectable` = false for offensive linemen and for any player whose normal role produces no box-score line. Those need a depth chart or participation feed.
- `is_placebo_week` = true for regular-season target games scored under the same starter rule. These rows fit `α_g` (§5.3).
- This table lives in its own directory. The feature builder must not be able to import it (§7, L3).

### 6.5 `market_asof.parquet`

`game_id, asof_ts, source, book, market, team (canonical), point, price, book_last_update, row_commence_time, is_pregame`. Kalshi rows add `ticker, strike, yes_bid, yes_ask`.

### 6.6 `team_game_features_asof.parquet` and `predictions.csv`

- Features: one row per (game, team, T) with every §5 input, `max_available_ts` and `feature_hash`.
- Predictions use the frozen-evaluator columns (`date, outcome, p_market, p_model, p_close, gid`; `frozen_evaluator.py:30-37` [V]) plus `variant_id, t_label, strike, side, fold`.

---

## 7. Leak controls

Each is a named test that must pass before any metric counts.

| # | Risk | Control |
|---|---|---|
| L1 | Features newer than T | As-of join on `available_ts ≤ T`; assert `max_available_ts ≤ asof_ts` on every row |
| L2 | Hidden use of later data | Future-poison test: corrupt every record with `available_ts > T`; features at T must be byte-identical |
| L3 | Did-not-play labels used as features | `dnp_labels` in a separate directory; allow-list of feature sources; the ORACLE variant is tagged `promotable = false` in code |
| L4 | Actual draft position as a value proxy | Banned column. Only boards with a capture time before T |
| L5 | Season honours announced after T | `honours_ts` checked against T |
| L6 | The close already contains later news | The close may be a baseline or a target. It is never a feature for an earlier T |
| L7 | Rosters scraped later omit departed players | Pre-attrition roster built from game participation only (§5.2) |
| L8 | Kickoff times rewritten after the fact (found: 18 of 57) | Scheduled kickoff = earliest `commence_time` seen for the event; report the drift |
| L9 | Date joins | ET slate date from timezone-aware kickoff; no `[:10]` on UTC strings |
| L10 | Home and away swap at neutral sites (found: 2 of 57) | Canonical team key by normalised name; assert one team pair per event across all snapshots |
| L11 | Tracker pages overwritten in place | Backfill only from archive captures; `available_ts` = capture time |
| L12 | CFP later-round opponents unknown early | The T grid starts at `matchup_set_ts` |
| L13 | In-play prices inside a "pregame" snapshot (found) | Require `snapshot_ts ≤ row_commence_time − 60 min` on the row itself |
| L14 | Shared-endpoint noise in move regressions | The move so far and the remaining move both contain h_T with opposite signs, which fakes mean reversion. Measure the two on disjoint book sets, in both directions |
| L15 | Tuning on test seasons | Hyperparameters chosen by leave-one-season-out inside the training seasons only |
| L16 | A stale or mis-mapped book line (found: 2 books, 1 game) | Consensus from a fixed five-book set; drop any book more than 4 points from the median of the rest; log the drop |
| L17 | ESPN "close" is not a timed close (found: 1.5+ points off in 3 of 20) | Use ESPN open and close only as a fallback, flagged `timing_certified = false`; never as the CLV target |
| L18 | Counting routine absences as bowl attrition | Every absence rate is reported beside its same-definition placebo rate (§3.4) |

---

## 8. Walk-forward out-of-sample designs

### 8.1 Folds

A season Y covers Nov 10 of year Y to Jan 31 of year Y+1. Folds are whole seasons, expanding. No within-season fitting, so no purge is needed; the embargo is the season boundary.

| Fold | Train | Test | Prices | Note |
|---|---|---|---|---|
| B1 | 2021, 2022 | 2023 | Sportsbook snapshots | Old portal regime |
| B2 | 2021-2023 | 2024 | Sportsbook snapshots | Same test season as house F1 |
| B3 | 2021-2024 | 2025 | Sportsbook snapshots | Same test season as house F2; first season of the current portal regime |
| B4 | 2021-2025, frozen | 2026-27 games kicking off after the spec hash is committed | Kalshi `ladder_log` bid and ask, plus books | At most about 35 games, fewer if the capture gaps in §3.6 persist |
| B5 | Frozen | 2027-28 | Kalshi and books | Required before any promotion |

- The house split leaves one or two training bowl seasons, about 45 games each. That cannot fit even Stage 1. The B folds extend training back to 2021 and keep the same test seasons.
- 2020 is left out of training (pandemic opt-outs and cancellations). Run it once as a sensitivity check.
- Sportsbook history back to 2021 depends on Odds API coverage that I could not verify [U]. If featured snapshots start later, drop the earliest folds and say so.
- Only B3 tests the current portal regime. A result that holds in B1 and B2 and fails in B3 is a regime break, not noise.
- **2026 is exposed for descriptive purposes.** §3.3 to §3.5 looked at 2026 line moves and absences. They did not look at 2026 outcomes against the spread. B4 remains valid only for games that kick off after the spec hash is committed.

### 8.2 Pre-registered tests

The primary family has eight tests. Everything else is exploratory and reported as such.

| ID | Question | Estimand | Needs | Role |
|---|---|---|---|---|
| **T1** | With perfect hindsight of who sat, was the close biased? | Slope of (M − h_close) on the ORACLE index difference, where the index uses realised absences in place of a_p | Box scores, closes | Kill test. Leaky by design; never promotable |
| **T2** | How does the market value departures? | Coefficients of (h_close − h_0) on realised and on announced unit losses | Event log, snapshots | Calibrates c and w_g. Not an edge test. Pilot: §3.5 |
| **T3** | Does the model gap predict the rest of the move? | Slope b_T of (h_close − h_T) on g_T, per T | Event log, snapshots | **Primary edge test** |
| **T4** | Do bowl lines drift? | Slope of (h_close − h_T) on (h_T − h_0), per T, on disjoint book sets | Snapshots only | **Primary; needs no news data.** Pilot: §3.3 |
| **T5** | Does attrition uncertainty widen outcomes? | Ladder Brier of the scale-only variant against the closing-line baseline | Closes, alt ladders | Calibration |
| **T6** | Does Kalshi over-price the atoms at 10 and 14? | Implied minus realised atom, as in §3.1, on unexposed data | Kalshi ladders | Confirmatory for §3.1 |
| **T7** | Does the count matter beyond the sum of values? | γ on the collapse hinge and a squared count term, in T2 (moves) and T1 (outcomes) | As T1, T2 | The brief's nonlinearity question |
| **T8** | Is there money after fees? | Post-fee ROI at real Kalshi asks for legs selected by variants that passed T3 or T4 | `ladder_log`, results | Final gate |

**Notes on specific tests.**
- **T1** needs nothing new. If the slope's CI sits inside ±0.25 points per point of index, stop work on location and keep only T4 and T5. With one season (SE about 3.4 points on 21 games [D]) it says nothing, so I did not run it on 2026.
- **T3 at T−24h and T−6h is where the money would be.** §3.5 leaves 1.3 points of QB repricing for the last day. T3 asks whether `a_QB1(T)` from logged statuses captures any of it. Report T3 separately for games with `qb_pending` true.
- **T4 is two-sided and split by horizon.** Pre-register two cells: multi-day (T ≥ 96h, expected sign positive from §3.3) and final day (T ≤ 24h, expected sign negative). A pooled test would cancel them.
- **T7** has power on moves and almost none on outcomes (§4). If the market's moves are linear in count and the outcome estimate is convex but insignificant, the honest verdict is "not testable", not "edge".
- **T8** compares against both the closing-line baseline and the Kalshi mid, as house rules require.
- **Secondary to T6:** the hook-leg ROI table of §3.2 re-run on unexposed data, pre-registered as two contrasts only (preferred hooks against neighbours; NO form against YES form).

### 8.3 Metrics, intervals and gates

| Item | Rule |
|---|---|
| Baselines | `B1_market_close` (closing spread plus earlier-season residual histogram, as FBQ-743) and the Kalshi mid where it exists |
| Scores | Brier, log loss, 10-bin ECE on ladder rungs; mean remaining move in points; post-fee ROI |
| Intervals | Paired bootstrap, 2,000 draws, clustered by game and separately by ET date; CFP games also clustered by team-season |
| Fees | Exact ceiling taker fee per `frozen_evaluator.py:14-17`; spread ≤ 5c; no maker claim |
| Banned inputs | No `translated_main_fair` or zero-vig synthetic prices (`MASTER_FINDINGS.md:10849` [V]) |
| Multiplicity | BH and Holm across the eight primary tests × folds × T labels, logged through the frozen evaluator |
| Pass, historical | CI excludes zero on both clusterings in B2 and B3, and BH q ≤ 0.05 |
| Pass, forward | B4 direction agrees; B5 CI excludes zero. Kalshi evidence needs ≥ 15 ET dates and ≥ 40 games. The usual large-sample leg gate cannot be met by one bowl season (617 legs in 21 games so far, `MASTER_FINDINGS.md:10847` [V]); the owner must approve this CFB-specific gate or the verdict stays NO EDGE |
| Reproduction | Frozen-evaluator run plus `blind_recompute.py` on the saved predictions |
| Default verdict | NO EDGE, fail closed, flag off |

---

## 9. Implementation tickets

Freebuff takes crawling, backfills and backtests. OpenCode takes builders and schemas. Every ticket is read-only on live systems, writes under `research/cfb_bowl/` or `research/freebuff_runs/`, opens no SQLite file and makes no commit.

### Owner decisions first (capture is being lost now)

**C29-00 · Owner / NCAAF Specialist · P0 · Two capture gaps**
- **Kalshi ladder logger:** last pass Dec 24 14:33 PT, no Dec 25-26 files (§3.6 item 7). Decide whether to restart it. I did not check the process.
- **Odds harvester:** NCAAF window ends Dec 26 (§3.6 item 6). Decide whether to extend it or run C29-02.
- Each day lost removes real-ask and closing-line data for about two bowl games from fold B4.

### Do first (time-critical)

**C29-01 · OpenCode · P0 · Availability event log for the remaining 2026-27 bowls**
- Why now: every day unlogged is unrecoverable. About 27 games in `games.jsonl` are not yet completed [C].
- Build: an append-only writer for `availability_events.jsonl` (§6.2), run each morning, at T−6h and at T−2h before each kickoff. Seed it from `bowl_tracker.md` with `available_ts` set to that file's capture time.
- Also: confirm the portal-window dates in §5.11 from an official source and record them in a `regimes.json`.
- Needs owner approval if it runs as a background process.
- Accept: L1 and L2 pass on a synthetic fixture; every remaining game has a logged QB1 status for both teams at T−6h and T−2h.

**C29-02 · OpenCode · P0 · Bowl-window odds pull (new script, not an edit to the live harvester)**
- Build: a separate script that reuses the harvester's writer. Pull featured markets twice daily from selection Sunday to kickoff, then hourly from T−12h, plus T−60 and close, plus close alt ladders. Cover bowl seasons as far back as the API serves, and forward through Jan 25 2027.
- The hourly game-day pull is new in this pass. §3.3 shows the largest moves fall in a 16-hour overnight gap in the current cadence.
- Cost [D, ±50%, unit cost Q¹]: 60 credits per featured call. About 90 daily-grid calls, 90 game-time calls and 500 game-day hourly calls per season is roughly 41,000 credits; six seasons is about 250,000. CLA-008 reported 4.79M credits remaining [Q¹].
- Accept: L8, L10, L13 and L16 assertions pass; one canonical team pair per event.

### Cheap kill tests

**C29-03 · Freebuff · P0 · Restore history, build did-not-play labels, run T1 and the T2 pilot on all seasons**
- Inputs: the archived ESPN CFB raw files (16,453 files); closes from C29-02.
- Build: a research copy of the summary parser that keeps defensive categories (do not edit `models/v2/cfb/data.py`); `dnp_labels.parquet` with placebo weeks; `player_value_asof.parquet` with Appendix A priors; the ORACLE index.
- Report: §3.4 and §3.5 replicated per season and regime, with date-clustered intervals; T1 slope per fold; the share of starters that is `detectable`.
- Kill: T1 CI inside ±0.25 → drop location work. QB1 market value outside 2 to 7 points in any season → re-examine the starter definition before anything else.

**C29-04 · Freebuff · P0 · Line-drift study (T4) on odds alone**
- Inputs: C29-02 output.
- Report: T4 in the two pre-registered horizon cells, both book directions (L14); the distribution of remaining moves by T; the share of games moving 3+ points on game day.
- Kill: CI includes zero in B2 and B3 in both cells → no drift rule.

### Model build

**C29-05 · OpenCode · P1 · CFB margin pmf and rung pricer**
- Build §5.9: κ fit on all FBS games of earlier seasons, Student-t base, rung and hook functions, the selection rule.
- Unit tests: pmf sums to 1; pmf(0) = 0; rung probabilities monotone; rung equals a brute-force sum.
- Report: κ table with standard errors; ladder Brier of the pmf against the Normal in `games.py:88-92`.

**C29-06 · Freebuff · P1 · Kalshi atom and hook-leg re-test (T6)**
- Re-run §3.1 for k = 10 and 14 only, and the two §3.2 contrasts, on bowl-season `ladder_log` data and on 2027 data.
- Kill: CIs include zero → hooks stay a tie-break and the NO-over-YES lean in §5.9 is deleted.

**C29-07 · Freebuff · P1 · Kalshi versus books lead-lag during drift**
- Join `ladder_log` (45-minute) to C29-02 snapshots. Test whether the sign of Kalshi mid minus book no-vig predicts the book's next move, in games that have already moved 1.5+ points.
- Exploratory. Motivated by one case in the first pass (Memphis-Louisiana Tech [Q¹]).

**C29-08 · Freebuff · P1 · Status probabilities and absence hazard**
- Backfill `availability_events` for 2021-2025 from archive captures of public trackers (L11). Estimate each status's did-not-play rate. Fit `α_g` on placebo weeks, then the §5.3 bowl terms, season-blocked.
- Report: reliability curve for a_p; hazard coefficients by regime; backfill coverage (share of realised absences with any event before kickoff).
- Blocker to flag early: if coverage is under about 50%, T2 and T3 are forward-only.

**C29-09 · OpenCode · P1 · Unit-loss simulator and QB downgrade**
- Build §5.4 and §5.5 with 10,000 draws per team, sampling ρ, λ and θ uncertainty.
- Unit tests: the §5.4 worked example reproduces; loss is non-decreasing in every a_p.

**C29-10 · Freebuff · P2 · Market valuation and gap tests (T2, T3, T7)**
- Needs C29-02, C29-08, C29-09. Fit Stage 0, then Stage 1, stopping at the first stage that fails out of sample. Report T3 at T−24h and T−6h for `qb_pending` games separately.

**C29-11 · Freebuff · P2 · Scale test (T5) and late-season variant**
- T5 on bowl ladders. Then §5.12 on weeks 12 to 14, with CLV as the target.

**C29-12 · OpenCode · P2 · Shadow writer and veto report**
- Emit §5.10 records for the remaining CFP rounds with `shadow: true`. Implement the five veto conditions as a report, not a gate on any live builder.

**C29-13 · Freebuff · P3 · Forward test (T8) and 2027-28 pre-registration**
- Grade B4 after Jan 25 2027. Freeze the B5 protocol and spec hash before the 2027 selection Sunday.

### Dependency order

```
C29-00 (owner) ─┐
C29-01 ─────────┤
C29-02 ─────────┼─> C29-04 ──────────────┐
                ├─> C29-03 (T1, T2) ─────┼─> C29-10 ─> C29-12 ─> C29-13
C29-05 ─────────┴─> C29-06, C29-07       │
C29-08, C29-09 ──────────────────────────┘     C29-11 runs beside C29-10
```

---

## 10. Risks and unverified items

| Item | Status |
|---|---|
| Portal-window dates by season (§5.11) | [U]. The regime variable depends on them. |
| Odds API history depth for NCAAF featured and alternate markets | [U]. I recall featured snapshots from mid-2020 and alternates from 2023. The fold table assumes at least 2021. |
| Public trackers have usable archive captures for 2021-2025 | [H]. If not, T2 and T3 are forward-only and need two more seasons. |
| Every value in Appendix A except the QB anchor | [P]. No estimate exists. |
| §3 intervals | Game-level bootstrap, not date-clustered; one exposed season. All too narrow by an unknown amount. |
| §3.4 starter rule | Uses four games from a file that starts Oct 27. "QB1" may already have lost the job. The placebo controls for this only on average. |
| §3.5 open line | ESPN's DraftKings open has no certified timestamp. |
| §3.3 last-day reversal | Six games. Two of them supply most of the effect. |
| Ladder logger state | Inferred from its log and file listing. The process was not inspected. |
| Later bowl dates in the data | The harvest lists events through Jan 16 2027 with named teams, including a team that also played on Dec 18. I did not check how those pairings were set. |
| Defender and lineman participation | Box scores miss linemen entirely and miss defenders with no recorded stat. The ORACLE index is incomplete until a depth-chart source is added. |
| Kalshi capacity on minor bowls | Open interest "in the hundreds or fewer" [Q¹]. Fine at current stakes; a hard limit later. |
| 2026 bowl outcomes | FBQ-743 examined them for key numbers. No one has fitted availability features on them. Treat them as exposed for T5 and T6. |

---

## Appendix A. Prior parameter table [P]

Every value is my prior for an average FBS starter with an average backup. None is estimated except where noted. They exist so Stage 0 can fit a single scale.

| Parameter | Prior | Meaning |
|---|---:|---|
| QB1 absence | 4.4 points (CI 2.9 to 6.3) | Market-implied, §3.5 [C]; one season, 20 games |
| `w_OT` | 0.60 | Points for losing a starting tackle |
| `w_IOL` | 0.40 | Interior lineman |
| `w_WR` | 0.40 | Wide receiver at average share (a top target at share 1.5 is 0.6) |
| `w_TE` | 0.25 | |
| `w_RB` | 0.30 | |
| `w_EDGE` | 0.55 | |
| `w_IDL` | 0.40 | |
| `w_LB` | 0.35 | |
| `w_CB` | 0.50 | |
| `w_S` | 0.35 | |
| `ρ_g` | 0.75 | First reserve retains 75% of an average starter; 0.65 for OL and CB |
| `λ_g` | 0.80 | Each further reserve is 20% weaker |
| `κ_t` | 0.50 | Talent multiplier per honours step |
| `n0` | 200 | Prior dropbacks for QB shrinkage |
| Backup QB prior | −0.10 points per play against the conference-average starter | Consistent with 4.4 points over 40 plays |
| `N0` | 4 | Missing starters before the collapse hinge starts |
| `γ` | 0.50 | Points per missing starter beyond N0 |
| `b6` (cascade) | 0 | Prior mean; §3.4 shows no clustering |
| `c_X` | 0.30 | Extra points per unit of OL loss when a backup QB starts |
| `d1` | 1.0 | Points per unit of `coach_flux` |
| `d2`, `d3` | 0.5, 0.5 | Points per SD of disappointment; points for `happy` |
| `η1`, `η2` | 6, 0.3 | Variance points² per unit of coach flux; per layoff day beyond 21 |

The skill-position priors (0.30 to 0.40) sit inside the §3.5 interval for a non-QB skill starter (0.63, CI −0.35 to 1.57).

## Appendix B. Files read

**This pass:** `research/MODEL_BLUEPRINT.md`; `research/claude_architect/README.md`; `research/freebuff_runs/MASTER_FINDINGS.md` (FBQ-743, FBQ-702); `research/NEGATIVE_RESULTS.md` (CFB entries); `models/v2/cfb/{games.py, core.py, data.py}` (cited lines); `research/odds_api_backfill/harvest_historical_odds.py:44-56, 283-289`; `research/freebuff_runs/frozen_evaluator.py:10-38`; `BLAINE_STANDING_ORDERS.md:509`; `reports/CLA-002_copula_correlation_spec.md:187-196`; `reports/CLA-008_odds_api_historical_alpha.md:24, 250`; `research/ncaaf_specialist/{stale_line_checks.md, bowl_tracker.md, bowl_shadow_eval.md, schedule_espn.csv, ladder_log/README.md, ladder_log/logger.log (tail)}`; `research/freebuff_runs/fbq743_*.md` (table rows); `research/college_pregame_2026-11-28/{REPORT.md, INVENTORY.md}` (cited lines); the data files in §1.

**First pass only:** `models/v2/cfb/README.md`; `engine/matchup/cfb_specific.py`; `research/ncaaf_specialist/{leg_proposals.md, run_bowl_shadow.py, compare_bowl_shadow.py}`; `research/college_pregame_2026-11-28/{FEATURES.md, PREREG.md, collect_cfb_release.py}`; `reports/CLA-003`, `cla-026`; `research/chief_of_staff/OPEN_ITEMS.md`.

## Appendix C. How to reproduce the [C] numbers

No script was saved, because this brief may write only the report. The definitions below are complete.

| Section | Recipe |
|---|---|
| §3.1 | From `kalshi_pregame_prices.parquet`, series `KXNCAAFSPREAD`. Keep candles with `candle_end_utc ≤ scheduled_start_utc`, bid and ask present, result in {yes, no}. Take the latest candle per ticker. Keep ask − bid ≤ 0.05. Drop ET slate dates Nov 28-29. Team key = ticker suffix without trailing digits. Atom at k = mid(k−0.5) − mid(k+0.5) against result(k−0.5) − result(k+0.5), paired on (game, team). Bootstrap over games, 2,000 draws, `numpy.random.default_rng(29029)`. |
| §3.2 | Same rows. YES leg: price = ask, win = result yes. NO leg: price = 1 − bid, win = result no. Keep price in [0.70, 0.90]. Cost = price + ceil(0.07 × price × (1 − price) × 100)/100. ROI = win/cost − 1. |
| §3.3 | From `game_snapshots/sport=ncaaf/*.parquet`, market `spreads`. Team A = alphabetically first of the names seen for the event. Keep rows with `snapshot_ts ≤ commence_time − 60 min` (row's own value) and `outcome == team A`. Consensus = median `point` over the five books per (event, snapshot); h = −consensus. Kickoff = the event's last-seen `commence_time`. "Played" = kickoff ≤ last snapshot time. Value at T = latest consensus at or before T. |
| §3.4 | From `players.jsonl`. Reference games = the team's last four distinct events dated before 2026-12-05 (at least two). QB1 = max summed attempts; RB1 = max summed carries among players with under 10 attempts; receivers = top three by summed targets, excluding RB1. Sat = player id absent from that team's rows in the target event. Bowl targets = completed events dated 2026-12-12 or later. Placebo target = the team's last event before 2026-12-05, references from its earlier events. |
| §3.5 | Join `schedule_espn.csv` to the §3.3 events on normalised lower-case alphabetic team names. Open = `odds[0].pointSpread.home.open.line` in `games.jsonl`. Move = (−five-book close for home) − (−open). Regress on home-minus-away QB1 and non-QB absence counts. Bootstrap over games, 4,000 draws. |
| §3.6 | Count distinct `home_team` and `commence_time` values per event; inspect per-book `point` for the named games; read the tail of `ladder_log/logger.log` and the directory listing. |
