# CLA-345 — Leg-selection rules from bench depth and continuity (catalog item NCAAB-02)

Chief Quant and Pre-Live Auditor (Claude). Written 2026-12-27, 5:02–5:40 PM PT. Research and specification only: no bet, RFQ, production edit, database, commit or service was touched. Results for games dated December 27 or later were not opened (holdout lock, `CLAUDE_HANDOFF_DEC27_TO_DEC29.md` line 9); tonight's tickets appear below with pre-bet fields only.

## Executive summary

1. **No live rule changes.** Bench depth and roster continuity give one shadow flag for Kalshi floors, one shadow lead for NBA tail boosters and nothing for Dabble. Every rule below writes `prob_adjustment: 0` and an empty `blocks` list.
2. **The flag only bites at 90–95¢.** A 30+ minute player on a deep-bench team (competitive bench share ≥ 0.38), YES points or rebounds: 79.6% of 93 tracked legs against 92.2¢. At 96¢+ on Protected series the same players went 19 of 19, and all Protected 96¢+ legs went 78 of 78. The carried 96¢ anchor gate already removes the problem legs from anchor duty.
3. **New walk-forward test, thresholds chosen from earlier dates only:** 97 out-of-sample flagged legs hit 81.4% against 92.6¢ (−11.1 ± 4.1 pp, t = −2.7). Brier improves 0.1622 → 0.1537 (z = −0.7). Under the t ≥ 3.0 bar. Stays shadow.
4. **Evidence against a real mechanism:** a price-free replica on 819 star box-score games shows no gap on points (87.7% deep-bench vs 88.1% elsewhere at the player's own 10th-percentile floor).
5. **Independence:** teammates' floors are near-independent, deep bench or not (ρ = +0.01 ± 0.06 and +0.04 ± 0.02). Two floors on the same player are not (ρ = +0.24 ± 0.10). Keep one YES leg per player per ticket.
6. **Ticket level:** of 174 placed tickets, 30 held a flagged leg, 11 lost one, and on none was it the only miss. A veto would have changed no ticket result in December.
7. **Booster lead (post hoc, 29 games):** NBA games between two deep-bench teams finished 25+ points over the closing total 6 times in 29 (4.8% elsewhere). Log on NO-Over tail boosters; no priced legs exist to test it.
8. **Tonight, pre-bet:** 17 of 28 tickets ($49.16 of $80.88) hold a flagged 90–95¢ leg; one flagged player's legs sit on 15 tickets ($44.32).
9. The CLA-250 Python port, never run before, was executed here: self-test passed, 28 of 28 unit tests pass.

Evidence labels: **[M]** measured in this brief, **[C]** carried from a named earlier brief, **[P]** proposed and untested.

---

## 1. What to do

### 1.1 Rules at a glance

| # | Rule | Status | Blocks today? |
|---|---|---|---|
| K1 | Every YES player prop is on a `*PROT` series; Protected Picks on | Standing order | Yes (existing) |
| K2 | Anchor = `*PROT` YES at ask ≥ 96¢. The bench flag does not demote a 96¢+ anchor | [C] gate, [M] bench check | No change |
| K3 | Star on deep-bench team, YES points or rebounds, ask 90–95¢: last filler added, first dropped | [M] shadow | No |
| K4 | The flag does not apply to assists, threes, NO legs, 80–89¢ legs or players under 30 minutes | [M] | — |
| X1 | One YES leg per player per ticket | [C], supported [M] | No (lint) |
| X2 | At most one flagged 90–95¢ player per ticket | [P] shadow | No |
| X3 | A flagged player's 90–95¢ legs ride on at most 25% of a slate's dollars | [P] shadow | No |
| X4 | No per-team cap from bench depth; log 4+ YES players from one deep-bench team | [M] | No |
| R1 | Safer rung at its cap → different player from the swap pool, never a tighter rung | Standing order | — |
| B1 | NBA game with two deep-bench teams: log on NO-Over tail totals and NO-favourite alt spreads | [M] lead | No |
| B2 | NCAAB continuity flag stays research-only; NCAAB legs stay off live tickets | Standing order, [C] | — |
| T1 | Bench depth neither licenses nor vetoes a player NO ceiling | [M] | — |
| D1–D4 | Dabble: exactly 16 legs, one leg per player, no rank change, tie-break only | [M]/[P] | No |

### 1.2 Findings worth knowing

- The shortfall is a points result first (66.7% of 30 at 90–95¢), rebounds second (85.5% of 55), absent on assists and threes [M §3.1].
- Protected 90–95¢ YES legs run under their ask on every kind of team (84.3% of 204 against 92.2¢); deep-bench teams are a further 6 points lower (80.7% of 88 against 87.1% of 116) [M §3.2].
- Moving a ticket from flagged 90–95¢ legs to 96¢+ anchors helps whether or not the flag is real, because 96¢+ anchors have hit at or above price. The binding constraint is inventory: 211 of 1,227 matched YES ticket-legs tonight are 96¢+ [M §3.9, §5.1].
- A ladder reuses legs across rungs, so 69 players tonight sit on more than 25% of the slate's dollars. A general 25% per-player cap is not how tickets are built today; X3 applies it only to flagged 90–95¢ legs [M §5.1].

### 1.3 What the data does not support

- A veto on stars from deep-bench teams (t = −2.7 on a grid built around a known answer; fails the box replica and two CLA-250 robustness checks).
- Any probability adjustment from bench share, rotation size or continuity (CLA-160 and CLA-161: 301 and about 530 walk-forward tests at the chance rate) [C].
- A teammate correlation haircut for deep-bench teams [M §3.5].
- A shallow-bench "stars play more, floors are safer" rule: star floors hit the same on shallow, middle and deep benches [M §3.4].
- Any Dabble rank change (12 flagged More legs in 379) [M §3.8].

---

## 2. Scope, data and method

**Sports.** NBA and NCAAB. The catalog row (`research/discovery/niche_micro_stats_catalog.md` line 87) is a basketball item. NFL, NHL, NCAAF and MLB have no bench-minutes analogue in this row; no rule is proposed for them. No other sport appears.

**NCAAB is research-only.** Live tickets exclude it: `research/live_snipe/fast_parlay_placer.py` lines 70 and 354 (excluded-sport list and reason string) and `research/live_snipe/prewarm_pool.py` lines 208–216, 286–294 and 1265 (`include_ncaab=False` default, `--include-ncaab` opt-in). Verified by reading those lines; not executed.

**No production consumer reads this feed.** A search of `research/live_snipe/*.py` for `bench_share`, `bench_depth`, `roster_continuity`, `cla250` and `DEEP_BENCH` returned no file [M].

### 2.1 Inputs (all JSON or JSONL; no database, parquet or network source opened)

| File | Use | Rows |
|---|---|---|
| `reports/CLA-250_scripts/legs250_joined.jsonl` | NBA player legs with pre-game bench state: tracker panel, `*PROT`, placed, Dec 26, Dabble | 18,358 |
| `reports/CLA-250_scripts/stage_b_asof.jsonl` | As-of team bench state per team-game | 712 NBA rows |
| `reports/CLA-250_scripts/shadow_bench_2026-12-27.jsonl` | Tonight's shadow feed (built 08:01 UTC) | 476 |
| `reports/CLA-058_scripts/pg2.jsonl` | NBA player-games with as-of minutes, own 10th/25th percentile rungs, vacated minutes | 6,667 |
| `reports/CLA-085_scripts/nba_feat.jsonl` | NBA games with closing total and spread | 344 |
| `reports/CLA-160_scripts/tg_feat.jsonl` | NCAAB games with close, bench share, continuity | 2,746 |
| `reports/CLA-331_scripts/d27_tickets_prebet.jsonl` | Tonight's 28 tickets, pre-bet fields | 28 |
| `research/loss_autopsy/legs_all.jsonl` | Ticket ids, slate dates, miss counts | placed legs Dec 1–25 |

Paths starting `reports/` are under `research/claude_architect/`.

### 2.2 Feature definitions (unchanged from CLA-250) [C]

| Feature | Definition |
|---|---|
| Slate | UTC date of tip minus 10 hours. Every feature uses strictly earlier slates |
| Competitive game | Final margin ≤ 12 (NCAAB: both teams Division I) |
| `bench_share_comp` | Σ non-starter minutes ÷ Σ team minutes over the team's earlier competitive games. Null under 3 such games (NBA) or 2 (NCAAB) |
| Deep-bench team (`deep`) | NBA, `bench_share_comp` ≥ 0.38 with 5+ earlier games |
| `player_min10`, star | Mean minutes over the player's last 10 earlier appearances (null under 5); star = ≥ 30 |
| Flag `DEEP_BENCH_STAR_FLOOR` | `deep` and star, YES side, points or rebounds |
| `roster_continuity` (NCAAB) | Returning share of last season's minutes from the latest non-zero receipt fetched before 15:00 UTC on the slate date |
| `HI_CONTINUITY_PAIR` | Both NCAAB teams' continuity ≥ 0.22 |
| `BOTH_DEEP_BENCH` | Both NBA teams deep-bench |
| Vacated minutes, previous game | Baseline minutes of teammates who missed the team's previous game (`vprev` in CLA-058) |
| Price bands | 90–95¢ = ask 0.90 to 0.95; 96¢+ = ask ≥ 0.96 |
| `p_book` | Mid of the side's bid and ask; the ask when no bid is logged |

### 2.3 Method

- Residual = hit rate minus mean ask. Standard errors are clustered on slate date unless a team cluster is stated.
- Tracker panel = `src: panel` legs, Dec 3–25, 17 slate dates, quote under 5¢ wide.
- Pair correlation: one unit per player, date and stat (the safest YES rung at ask ≥ 0.90 or ≥ 0.85). ρ = Σ(e_i · e_j) ÷ Σ√(a_i(1−a_i)a_j(1−a_j)) with e = hit − ask, a = ask; standard error from 400 bootstrap draws of slate dates.
- Walk-forward: chronological, first test date after five training dates.
- **What ran:** every number marked [M] came from inline `python3 -c` passes that read the files above and printed to the terminal. Nothing was written to disk except this report. The rule prototype in §6.2 ran on tonight's tickets; its code is reproduced in the appendix.
- About 720 cell estimates were printed in this brief. At that count roughly 35 would pass |z| ≥ 2 by chance. Only the walk-forward test in §3.3 was specified before looking.

---

## 3. Evidence

### 3.1 Where the flag applies [M]

Tracker panel, cells: A = star on deep-bench team, B = star elsewhere, C = deep-bench team under 30 minutes, D = neither. Entries are legs / hit % / residual ± SE in points.

**YES legs, 90–95¢**

| Stat | A | B | C | D |
|---|---|---|---|---|
| Points | 30 / 66.7 / −24.8 ± 7.4 | 100 / 91.0 / −0.7 ± 2.1 | 12 / 91.7 / −0.3 ± 8.5 | 19 / 94.7 / +2.9 ± 5.2 |
| Rebounds | 55 / 85.5 / −6.5 ± 5.1 | 141 / 95.0 / +2.8 ± 1.9 | 85 / 89.4 / −2.3 ± 3.6 | 94 / 97.9 / +5.7 ± 1.3 |
| Assists | 38 / 89.5 / −2.8 ± 4.2 | 102 / 90.2 / −2.6 ± 2.7 | 49 / 91.8 / −0.6 ± 3.1 | 32 / 90.6 / −2.1 ± 4.2 |
| Threes | 42 / 90.5 / −1.1 ± 4.0 | 79 / 92.4 / +1.0 ± 3.3 | 17 / 100 / +8.9 ± 0.3 | 28 / 85.7 / −6.0 ± 8.0 |

**YES legs, cell A, other bands**

| Stat | 80–89¢ | 96¢+ |
|---|---|---|
| Points | 66 / 83.3 / −0.9 ± 3.4 | none |
| Rebounds | 42 / 85.7 / +0.7 ± 4.3 | 8 / 87.5 / −9.0 ± 11.8 |
| Assists | 49 / 77.6 / −8.4 ± 6.5 | 8 / 87.5 / −9.1 ± 8.9 |
| Threes | 64 / 84.4 / +0.1 ± 3.4 | none |

**Pooled at 90¢+**

| Cell | YES, all four stats | NO, all four stats |
|---|---|---|
| A | 181 / 84.5 / −7.8 ± 2.7 (team-clustered ± 2.6) | 261 / 95.0 / +1.2 ± 1.1 |
| B | 473 / 93.0 / +0.4 ± 1.0 | 798 / 92.2 / −1.3 ± 0.9 |
| C | 174 / 92.0 / −0.3 ± 2.5 | 755 / 93.8 / −0.1 ± 1.0 |
| D | 198 / 93.9 / +1.2 ± 1.6 | 901 / 92.9 / −1.0 ± 0.7 |

Reading: the shortfall is in points and rebounds floors at 90–95¢. It is not there on assists or threes, on the NO side, or one band lower. Sixteen tracked 96¢+ legs in cell A are too few to read.

Calibration and Brier on all 1,026 tracked YES legs at 90¢+: hit 91.52%, ask 92.52¢, mid 91.67¢; Brier 0.0775 at the ask, 0.0774 at the mid. The mid is the calibrated number, as the earlier briefs found [C: CLA-103, CLA-184]. On the 93 flagged legs: hit 79.57%, Brier 0.1779 (ask). On the other 933: hit 92.71%, Brier 0.0675.

### 3.2 Protected legs [M]

`*PROT` YES legs, Dec 21–26 (five dates and 28 teams at 80–95¢; four dates and 24 teams at 96¢+), all stats. Team-clustered errors.

| Band | Legs | Hit | Ask | Deep-bench teams | Other teams |
|---|---|---|---|---|---|
| 96¢+ | 78 | 100% | 97.7¢ | 35 of 35 | 43 of 43 |
| 90–95¢ | 204 | 84.3% | 92.2¢ | 88 / 80.7% / −11.4 ± 5.0 | 116 / 87.1% / −5.2 ± 2.7 |
| 80–89¢ | 198 | 81.8% | 85.2¢ | 106 / 84.0% / −1.1 ± 5.8 | 92 / 79.3% / −5.9 ± 4.9 |

By cell at 96¢+: A 19 of 19, B 26 of 26, C 16 of 16, D 17 of 17. By cell at 90–95¢: A 32 / 81.2%, B 84 / 85.7%, C 56 / 80.4%, D 32 / 90.6%. By cell at 80–89¢: A 46 / 93.5% (above its 85.5¢ ask), B 58 / 77.6%, C 60 / 76.7%, D 34 / 82.4%.

The strict flag (points or rebounds, 90¢+): 26 legs, 22 hits. All four misses sit at 90–95¢ (15 of 19). At 96¢+ it is 7 of 7.

Reading: the 96¢ gate is doing the work. With 78 of 78, the one-sided 95% lower bound on the 96¢+ hit rate is 96.2%, against a 97.7¢ mean ask. The 80–89¢ band reverses for cell A, so the flag is not a general "star on a deep team" discount.

Placed tickets, unique legs Dec 1–25: flagged points or rebounds at 90–95¢ 34 / 79.4% / −12.3 ± 6.4; cell B 61 / 88.5% / −3.4 ± 4.7; flagged-cell assists and threes at 90¢+ 34 / 91.2% / −1.1 ± 5.8; flagged-cell NO legs 48 / 91.7% / −0.2 ± 3.1. Same pattern as the tracker panel; largely the same games.

### 3.3 Walk-forward with thresholds chosen from earlier dates [M]

CLA-250 froze the thresholds (0.38 and 30 minutes) after CLA-160 had seen every date. This test removes that hindsight as far as a grid allows.

- Legs: tracked YES points and rebounds floors at 90¢+ plus the Dec 26 graded legs, 635 legs on 18 dates.
- On each test date, from earlier dates only: for each bench cut in {0.34, 0.36, 0.38, 0.40} and minutes cut in {26, 28, 30, 32}, take legs at or above both cuts; keep pairs with 15+ such legs; choose the pair with the most negative z of hit minus ask. Flag nothing if the chosen residual is above −4 pp.
- Flagged legs on the test date get the ask shifted in log-odds by the gap between the smoothed earlier hit rate, (hits + 2) ÷ (n + 4), and the earlier mean ask.

The search chose (0.38, 28) on the six test dates Dec 8–16 and (0.38, 30) on the seven from Dec 17.

| Set | Legs | Dates | Hit | Ask | Residual ± SE | Brier, ask | Brier, shifted | Change ± SE |
|---|---|---|---|---|---|---|---|---|
| All out-of-sample | 548 | 13 | 91.2% | 92.5¢ | −1.3 ± 0.9 | 0.0797 | 0.0782 | −0.0015 ± 0.0022 |
| Flagged by the search | 97 | 13 | 81.4% | 92.6¢ | −11.1 ± 4.1 | 0.1622 | 0.1537 | −0.0085 ± 0.0123 |
| Not flagged | 451 | 13 | 93.3% | 92.5¢ | +0.8 ± 0.8 | 0.0619 | 0.0619 | 0 |
| Flagged, Dec 15 on | 66 | 8 | 81.8% | 92.8¢ | −11.0 ± 4.7 | 0.1602 | 0.1506 | −0.0096 ± 0.0127 |
| Flagged, Dec 26 only | 11 | 1 | 90.9% | 94.1¢ | −3.2 | 0.0827 | 0.0891 | +0.0064 |

Calibration by ask band, out of sample:

| Ask | Not flagged: legs, mean ask, hit | Flagged: legs, mean ask, hit |
|---|---|---|
| 90–92¢ | 254, 90.9¢, 92.5% | 54, 90.8¢, 79.6% |
| 93–95¢ | 153, 93.9¢, 94.1% | 31, 93.9¢, 80.6% |
| 96¢+ | 44, 97.1¢, 95.5% | 12, 96.9¢, 91.7% |

Veto replay: dropping the flagged legs lifts the hit rate of the remaining floors from 91.24% (548) to 93.35% (451).

Reading: the residual is −11.1 pp at t = −2.7. The Brier change is not significant (z = −0.7). The grid is centred on the value CLA-160 reported, so this is a partial answer to the hindsight problem. Dec 26 remains the only date no brief had seen: 10 of 11. Ten or more hits in 11 has probability 0.37 at an 81.4% true rate, 0.81 at the pooled 92.6¢ ask and 0.87 at that day's 94.1¢ ask, so one day separates nothing.

### 3.4 Price-free replica on box scores [M]

If stars on deep-bench teams really fell short of their floors, it should show without prices. `pg2.jsonl` carries each player's own 10th and 25th percentile of his last 20 games, computed before the game. Hit = tonight's stat at or above that rung. 2,947 player-games, Nov 7–Dec 25, same team, no gap in appearances, 10+ earlier games.

| Group | Points, P10 floor | Rebounds, P10 floor | Assists, P10 floor |
|---|---|---|---|
| Star (30+ min), deep-bench team | 195 / 87.7% ± 2.3 | 147 / 86.4% ± 2.8 | 117 / 88.9% ± 3.1 |
| Star, other team | 624 / 88.1% ± 1.3 | 494 / 89.3% ± 1.4 | 362 / 91.7% ± 1.5 |
| 30–34 min, deep | 169 / 88.8% | 126 / 87.3% | 97 / 89.7% |
| 30–34 min, other | 398 / 87.4% | 312 / 89.4% | 193 / 92.7% |
| 34+ min, deep | 26 / 80.8% | 21 / 81.0% | 20 / 85.0% |
| 34+ min, other | 226 / 89.4% | 182 / 89.0% | 169 / 90.5% |
| 24–30 min, deep | 193 / 92.2% ± 1.5 | 162 / 87.0% | 49 / 85.7% |
| 24–30 min, other | 276 / 84.4% ± 2.3 | 260 / 85.8% | 83 / 83.1% |

Dec 3 onward (the leg window): points 86.9% of 122 against 88.6% of 402; rebounds 83.1% of 83 against 91.6% of 323.

Reading: on points, where the priced-leg shortfall is largest, the replica shows nothing (−0.4 pp). Rebounds lean the same way as the legs (−2.9 pp overall, −8.5 pp from Dec 3, about two standard errors). The priced result therefore depends on which rungs the market listed at 90–95¢ for these players, not on a general tendency of such players to fall short. That is a reason to keep it a log.

By role and depth, the frequency of a points game under 60% of the player's own mean: stars 15.5% (shallow, 278), 13.2% (middle, 364), 15.4% (deep, 195). Mean minutes against baseline: −0.8, +0.3, +0.1. Short benches do not make star floors safer.

### 3.5 Independence [M]

Tracker panel units (safest YES rung per player, date and stat).

| Pair type | Ask ≥ 0.90: pairs, ρ ± SE, both missed (expected at ask) | Ask ≥ 0.85: pairs, ρ ± SE, both missed (expected) |
|---|---|---|
| Teammates, deep-bench team | 675, +0.014 ± 0.057, 9 (4.1) | 2,357, −0.005 ± 0.033, 33 (24.7) |
| Teammates, other team | 1,242, +0.040 ± 0.023, 7 (6.7) | 4,321, +0.037 ± 0.018, 48 (42.2) |
| Teammates, both stars, deep team | 168, +0.138 ± 0.146, 4 (1.0) | 441, +0.103 ± 0.094, 12 (4.1) |
| Teammates, both stars, other team | 558, +0.057 ± 0.035, 3 (3.0) | 1,827, +0.028 ± 0.022, 22 (17.6) |
| Same player, two stats | 441, +0.241 ± 0.098, 11 (2.5) | 1,353, +0.172 ± 0.041, 32 (13.1) |
| Same player, two stats, flagged | 101, +0.313 ± 0.152, 4 (0.6) | 287, +0.246 ± 0.140, 11 (2.7) |
| Opponents, same game | 1,882, −0.033 ± 0.033, 11 (10.8) | 6,207, −0.014 ± 0.015, 49 (62.4) |
| Different games | 30,714, −0.010, 181 (180.2) | 99,609, −0.001, 951 (999.7) |
| Flagged × flagged, different games | 759, +0.118 ± 0.098, 21 (4.6) | 1,990, +0.090 ± 0.086, 48 (19.2) |

Reading:

- Teammates' floors are close to independent, on deep-bench teams as elsewhere. No bench-specific correlation haircut and no per-team cap follow from this.
- Two floors on one player move together. This supports the carried one-leg-per-player cap [C: CLA-323, CLA-331].
- The last row is a level effect, not dependence. ρ here is measured against the ask; flagged legs miss about 15.5% of the time against 7.7% priced, and 759 × 0.155² ≈ 18 double misses are expected at their own rate, close to the 21 seen. Flagged legs share one risk: that the flag is real. That is what caps X2 and X3 bound.

Team-nights with two or more floor units at 90¢+: deep-bench teams 72 nights, two or more misses on 9 (3.9 expected at the ask); other teams 131 nights, 10 (6.8 expected). The excess on deep-bench teams is the level shortfall plus same-player stacks.

### 3.6 Ticket level [M]

174 placed tickets with graded NBA player legs, Dec 1–25, 14 slates. Flag = points or rebounds YES at 90¢+, star on deep-bench team, unique legs per ticket.

| Flagged legs on ticket | Tickets | With any NBA player leg missed | With a flagged leg missed | Flagged leg the only miss |
|---|---|---|---|---|
| 0 | 144 | 128 | — | — |
| 1 | 21 | 18 | 8 | 0 |
| 2 | 7 | 7 | 2 | 0 |
| 3 | 2 | 2 | 1 | 0 |

Tickets missed 5.3 legs on average. A veto would have removed a losing leg from 11 tickets and rescued none. Concentration: on Dec 11 one flagged player sat on 8 of 18 tickets and his leg missed on 5.

### 3.7 Tail totals and spreads [M]

**NBA.** 257 games with both teams' bench state, Oct 30–Dec 25. Total residual = final total − closing total. Margin residual = favourite margin − closing spread.

| Deep-bench teams in game | Games | Mean | SD | ≥ +20 | ≥ +25 | ≤ −20 | Favourite beats spread by 20+ | Underdog by 20+ |
|---|---|---|---|---|---|---|---|---|
| 0 | 103 | +0.1 | 17.9 | 14.6% | 6.8% | 10.7% | 3.9% | 9.7% |
| 1 | 125 | −0.1 | 15.6 | 9.6% | 3.2% | 8.8% | 8.0% | 4.8% |
| 2 | 29 | +5.3 | 21.1 | 20.7% (6) | 20.7% (6) | 6.9% (2) | 24.1% (7) | 10.3% (3) |
| All | 257 | +0.6 | 17.3 | 12.8% | 6.6% | 9.3% | 8.2% | 7.4% |

- Both-deep games, by half: 3 of 13 and 3 of 16 finished 25+ over.
- 6 of 29 against 11 of 228 elsewhere: binomial tail 0.002 at the outside rate, 0.011 at the pooled rate. Seven favourites beating the spread by 20+ against 14 of 228: 0.0015.
- Finer bands of the lower team's bench share (games, 25+ over): under 0.30: 43, 3; 0.30–0.33: 62, 2; 0.33–0.36: 95, 6; 0.36–0.38: 28, 0; 0.38–0.40: 23, 4; 0.40+: 6, 2. Not monotone below the cut.
- The six games involve nine teams; one went to overtime. Mean closing total 226.5 against 224.6 elsewhere.
- Continuous check: the two teams' summed bench share correlates 0.05 with the absolute total residual and 0.12 with the absolute margin residual.

Reading: a post hoc cell of 29 games out of roughly 30 class-by-metric looks. It is a lead. No priced test is possible: the ledger holds 15 unique placed NBA total NO legs and 21 spread NO legs.

**NCAAB** (research-only). 2,073 lined Division I games with continuity.

| Class | Games | Mean | SD | ≥ +20 | ≤ −20 |
|---|---|---|---|---|---|
| Both continuity ≥ 0.22 | 674 | −0.6 | 17.0 | 10.2% | 13.4% |
| Otherwise | 1,399 | +0.5 | 16.6 | 11.5% | 9.9% |
| Both bench share ≥ 0.33 | 171 | +1.0 | 15.1 | 11.7% | 8.2% |
| Both bench share < 0.27 | 59 | +1.0 | 18.7 | 13.6% | 11.9% |

High-continuity pairs land 20+ under the close more often (z ≈ 2.3), the same direction as the YES-Over shortfall on real legs (89.5% of 306 against a 92.4% mid) [C: CLA-160, CLA-250].

### 3.8 Right tail and Dabble [M]

**Priced right tail.** The tracker panel has no YES leg under 35¢ and 58 between 35¢ and 65¢. There is no priced sample for breakouts.

**NO ceilings at 90¢+, by team depth and role** (legs / hit / residual):

| Team bench | Star 30+ | 24–30 min | Under 24 min |
|---|---|---|---|
| Shallow (< 0.33) | 376 / 92.8% / −0.7 ± 1.5 | 158 / 96.8% / +3.1 ± 1.8 | 94 / 96.8% / +2.5 ± 1.6 |
| Middle | 422 / 91.7% / −1.8 ± 1.3 | 393 / 92.6% / −1.3 ± 1.1 | 256 / 89.5% / −4.3 ± 1.9 |
| Deep (≥ 0.38) | 261 / 95.0% / +1.2 ± 1.1 | 397 / 93.5% / −0.3 ± 1.5 | 358 / 94.1% / +0.1 ± 1.6 |

One cell of nine is two errors from zero. Bench depth says nothing usable about ceilings.

**Box-score breakouts** (points ≥ 1.5 × own mean and ≥ mean + 6), bench-role players (12–24 baseline minutes):

| Team bench | Vacated minutes last game < 24 | 24–60 | 60+ |
|---|---|---|---|
| Shallow | 88 / 10.2% | 69 / 5.8% | 39 / 7.7% |
| Middle | 168 / 8.3% | 219 / 13.7% | 63 / 15.9% |
| Deep | 162 / 7.4% | 269 / 9.3% | 103 / 16.5% |

On middle and deep benches a bench player's breakout rate about doubles when 60+ baseline minutes were missing in the previous game. This is an opportunity effect, known before tip, and it belongs on the audit row of any owner-requested NO ceiling on such a player. It is not priced-tested here.

**Dabble.** 379 graded NBA legs with team state. More: flagged cell 10 of 12 (83.3%), stars elsewhere 61.5% of 26, deep non-star 56.0% of 25, neither 64.5% of 31. Less: 61.9% of 42, 68.0% of 100, 67.2% of 58, 58.8% of 85. No signal. Of 58 slips with NBA legs, the most legs from one team was 1 on 25 slips, 2 on 21, 3 on 8, 4 on 3 and 6 on 1.

### 3.9 Multiplier efficiency [M arithmetic, C inputs]

Legs needed for a posted multiple at a mean ask, `ln(multiple) ÷ −ln(ask)`:

| Mean ask | 100x | 250x | 500x | 1000x |
|---|---:|---:|---:|---:|
| 0.92 | 55 | 66 | 75 | 83 |
| 0.97 | 151 | 181 | 204 | 227 |

- One 92¢ leg contributes a factor 1.087; one 97¢ anchor 1.031. Replacing a 92¢ leg at the same posted multiple takes about 2.7 anchors.
- A ticket that swaps two flagged 92¢ legs for five or six 97¢ anchors: if the flag is real (81% each), P(clean) for that block goes from 0.66 to about 0.92 at a 98.5% anchor rate. If the flag is noise (mid 91.5% each), from 0.84 to about 0.92. The swap is favourable either way, because 96¢+ anchors have hit at or above price.
- Cost in inventory: flagged legs are 93 of 576 tracked 90¢+ points and rebounds floors (16%), about six per slate, on 22 players in 76 player-nights. Assists and threes are untouched.

---

## 4. The rules

### 4.1 Kalshi protected combos (100x, 250x, 500x, 1000x)

**Inclusion thresholds**

1. K1. The leg is on a `*PROT` series if it is a YES player prop. Protected Picks stays enabled on the ticket.
2. K2. Anchor tier: `*PROT` YES at ask ≥ 96¢ [C: CLA-296, 87 of 87; this brief 78 of 78]. A flagged player at 96¢+ stays an anchor (19 of 19) and gets `I_BENCH_FLAG_96PLUS`.
3. K3. Filler tier, 90–95¢: a flagged leg (star on deep-bench team, YES points or rebounds) gets `W_BENCH_FLAG_9095` and `shadow_p = 0.81`. In shadow the builder ignores it. If promoted, it becomes the first leg dropped when a ticket has more fillers than it needs and the last added when it has too few.
4. K4. The flag is not raised for assists, threes, steals, blocks, combos, any NO leg, any leg under 90¢ (`I_BENCH_FLAG_SUB90` is informational), or a player under 30 minutes.
5. Data quality: a team window older than 4 days or missing more than 15% of its games gives `I_BENCH_STATE_STALE`. Tonight every NBA row is stale (8 or 9 boxes missing per team), so tonight's flag membership near 0.38 is uncertain (Oklahoma City 0.388, Indiana 0.385).

**Vetoes.** None live. Candidate V1 is K3 as a hard drop, gated by §7. Explicitly not vetoes: a deep-bench team by itself; a shallow bench; the CLA-161 volatile-minutes starter flag (reversed on placed tickets); any NCAAB continuity value; a stale or missing feed row.

**Probability.** `p_book` = mid on every leg. `prob_adjustment = 0`.

**Exposure caps**

| Cap | Level | Value | Basis |
|---|---|---|---|
| X1. YES legs per player per ticket | lint, proposed hard | 1 | ρ +0.24 ± 0.10 same player [M]; [C: CLA-323] |
| X2. Flagged 90–95¢ players per ticket | shadow lint | 1 | shared level risk, §3.5 [P] |
| X3. Slate dollars on tickets holding one flagged player's 90–95¢ legs | shadow lint | 25% of the slate's dollars; for a five-rung wave at $2.50 a rung ($12.50), one rung ($2.50) | Dec 11 concentration; tonight's $44.32 [P] |
| X4. YES players from one deep-bench team per ticket | information only | log at 4+ | teammates ρ +0.01 ± 0.06 [M] |

**Independence requirements**

- Floors on different players multiply: teammates, opponents and different games, deep bench or not.
- Two floors on one player do not multiply. Use one.
- Flagged legs are one model-risk bucket. Count them, cap them (X2, X3), and report `shadow_clean_ratio` = Π(0.81 ÷ `p_book`) over the ticket's flagged 90–95¢ legs.
- Boosters are selected as today and must come from a game that supplies no player floor on the same ticket only where the booster's own brief requires it; this feed adds no requirement.

**Rungs.** R1. If the safer rung is at its exposure cap, switch to a different player. Swap pool: players with `player_min10` ≥ 30 on non-deep-bench teams, not listed out or uncertain, with a `*PROT` YES leg at ask ≥ 96¢. Never a tighter rung on the same player; never an unprotected leg.

**Boosters**

- B1. An NBA game with `BOTH_DEEP_BENCH` gets `W_BENCH_BOTH_DEEP_TAIL` on NO-Over tail totals and NO-favourite alt spreads. Information only.
- A YES-Over floor (close − 20) is not helped or hurt: 2 of 29 both-deep games finished 20+ under against 9.3% overall.
- B2. NCAAB legs stay off live tickets. `HI_CONTINUITY_PAIR` is logged on research YES-Over candidates only.
- Bench depth sets no tail-total threshold in NFL, NHL, NCAAF or MLB.

**Right tail.** T1. No player NO ceiling is added because of bench depth, and none is vetoed by it. T2. An owner-requested NO ceiling on a bench-role player (12–24 baseline minutes) whose team had 60+ baseline minutes missing last game gets `I_BENCH_VACANCY_CEILING`.

### 4.2 Dabble 16-leg slips

- D1. Exactly 16 legs.
- D2. One leg per player.
- D3. No rank change, no More/Less change and no player swap from any bench or continuity flag.
- D4 [P]. Tie-break only: between two More points or rebounds candidates whose projected hit probabilities are within 1 point, take the unflagged one.
- Log `I_DABBLE_TEAM_STACK` when 3+ legs come from one team. No cap: teammates are near-independent here, and a per-event cap changed one slate in 31 [C: CLA-298].

### 4.3 Pre-bet audit and post-mortem

| Code | Meaning | Blocks? |
|---|---|---|
| `E_YES_NOT_PROT` | YES player prop off a Protected series | Standing order; existing audit |
| `W_SAME_PLAYER_MULTI` | A player holds 2+ YES legs on one ticket | No in shadow |
| `W_BENCH_FLAG_9095` | Flagged leg at 90–95¢ | No |
| `W_BENCH_FLAG_STACK` | 2+ flagged 90–95¢ players on one ticket | No |
| `W_BENCH_PLAYER_USD_CAP` | A flagged player's 90–95¢ legs ride on over 25% of slate dollars | No |
| `W_BENCH_BOTH_DEEP_TAIL` | NO-Over tail or NO-favourite spread in a both-deep game | No |
| `W_BENCH_LISTED_STATUS`, `W_BENCH_TEAM_CHANGED`, `W_BENCH_UNMATCHED` | Listed out or uncertain at build; traded; no feed row | No |
| `I_BENCH_FLAG_96PLUS`, `I_BENCH_FLAG_SUB90`, `I_BENCH_DEEP_TEAM` | Flag context outside the 90–95¢ band | No |
| `I_BENCH_DEEP_TEAM_STACK` | 4+ YES players from one deep-bench team | No |
| `I_BENCH_VACANCY_CEILING` | NO ceiling on a bench player after 60+ vacated minutes | No |
| `I_BENCH_STATE_STALE`, `I_BENCH_PLAYER_THIN` | Old or thin window | No |
| `I_PRICE_BELOW_96` | YES leg under the anchor price | No |

`blocks` is always empty for this feed.

**Post-mortem.** Run CLA-250 stage D on each graded slate once boxes land. For every missed NBA player leg record: `bench_flag_at_bet`, price band, miss `cause` (`rate`, `minutes_blowout`, `minutes_other`), team bench share that night against the as-of value, and whether the leg was at 90–95¢ or 96¢+. In CLA-250, 10 of 16 flagged misses were `rate` misses with normal minutes [C]. A slate-level line reports flagged legs, hits, mean mid, and the running forward tally for §7.

---

## 5. Worked examples

### 5.1 Tonight's 28 tickets through the lint [M, pre-bet fields only]

Inputs: the 08:01 UTC shadow feed and the pre-bet ticket file. 1,427 NBA player ticket-legs; 28 unmatched (four names with accented letters). No result field was read.

Deep-bench teams tonight: Milwaukee 0.420, Memphis 0.415, Golden State 0.400, LA Clippers 0.398, Utah 0.391, Oklahoma City 0.388, Indiana 0.385. No game has two of them, so B1 does not fire.

| Ticket | Stake | NBA player legs | YES pts/reb | Flagged < 90¢ | Flagged 90–95¢ | Flagged 96¢+ | Most players, one deep team | Most YES legs, one player |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA_NO90 100x / 250x / 500x / 1000x | $3.48 / 3.42 / 3.35 / 3.12 | 32 / 38 / 48 / 62 | 0 | 0 | 0 | 0 | 0 | 0 |
| NBA_YES90 100x | $3.49 | 63 | 43 | 0 | 2 | 2 | 5 | 1 |
| NBA_YES90 250x | $3.40 | 66 | 43 | 0 | 2 | 2 | 5 | 1 |
| NBA_YES90 500x | $3.33 | 81 | 46 | 0 | 2 | 2 | 5 | 2 |
| NBA_YES90 1000x | $3.37 | 86 | 48 | 0 | 2 | 2 | 5 | 2 |
| PM_PROT 50x | $2.49 | 29 | 15 | 0 | 1 | 0 | 3 | 2 |
| PM_PROT 100x | $2.50 | 34 | 15 | 0 | 0 | 0 | 3 | 2 |
| PM_PROT 250x | $2.42 | 47 | 25 | 0 | 2 | 0 | 3 | 2 |
| PM_PROT 500x | $2.36 | 79 | 44 | 0 | 2 | 2 | 5 | 2 |
| PM_PROT 1000x | $2.38 | 84 | 49 | 0 | 2 | 2 | 5 | 2 |
| PROT_A 50x / 100x / 250x | $2.50 / 2.49 / 2.48 | 27 / 29 / 41 | 10 / 15 / 18 | 0 | 0 | 0 | 3 / 2 / 4 | 1 |
| PROT_A 500x | $2.42 | 35 | 19 | 1 | 1 | 0 | 3 | 1 |
| PROT_A 1000x | $2.42 | 43 | 23 | 4 | 0 | 0 | 4 | 1 |
| PROT_B 50x | $2.49 | 23 | 18 | 0 | 1 | 0 | 2 | 1 |
| PROT_B 100x | $2.49 | 27 | 17 | 1 | 0 | 0 | 2 | 1 |
| PROT_B 250x | $2.48 | 34 | 25 | 1 | 1 | 0 | 3 | 1 |
| PROT_B 500x | $2.38 | 67 | 41 | 4 | 1 | 0 | 4 | 1 |
| PROT_B 1000x | $2.42 | 60 | 27 | 1 | 1 | 0 | 4 | 1 |
| PROT_C90 50x | $3.49 | 24 | 16 | 0 | 1 | 0 | 2 | 1 |
| PROT_C90 100x | $3.48 | 34 | 19 | 0 | 0 | 0 | 3 | 1 |
| PROT_C90 250x | $3.45 | 52 | 28 | 0 | 1 | 0 | 3 | 1 |
| PROT_C90 500x | $3.40 | 89 | 51 | 0 | 2 | 2 | 4 | 2 |
| PROT_C90 1000x | $3.39 | 93 | 50 | 0 | 2 | 1 | 4 | 2 |

Totals:

- 28 tickets, $80.88. Every YES NBA player leg is on a Protected series (`E_YES_NOT_PROT`: 0).
- 19 tickets ($54.07) hold a flagged leg at any price; **17 tickets ($49.16) hold one at 90–95¢** (26 ticket-legs); 9 tickets hold two flagged 90–95¢ players (`W_BENCH_FLAG_STACK`).
- 9 tickets carry two YES legs on one player (`W_SAME_PLAYER_MULTI`).
- 12 tickets carry 4+ YES players from one deep-bench team (information).
- Tiers of the 1,227 matched YES ticket-legs: 211 anchors (96¢+), 830 at 90–95¢, 186 under 90¢.
- `shadow_clean_ratio`: 0.77 on the seven tickets with two flagged legs at the lowest mids, 0.79–0.83 on two more, 0.88–0.91 on the eight with one.

Flagged players:

| Player | Team bench share | Last-10 minutes | Tickets | Dollars | Asks | Stats |
|---|---|---|---:|---:|---|---|
| Cedric Coward | Memphis 0.415 | 31.3 | 15 | $44.32 | 91–94¢ | points, rebounds |
| Keyonte George | Utah 0.391 | 34.8 | 10 | $29.00 | 88¢, 95¢ | points, rebounds |
| Ace Bailey | Utah 0.391 | 30.8 | 8 | $25.13 | 96–97¢ | rebounds |
| Brandin Podziemski | Golden State 0.400 | 33.9 | 7 | $21.74 | 96¢ | rebounds |
| Cam Spencer | Memphis 0.415 | 31.7 | 5 | $12.18 | 85¢ | rebounds |
| Yaxel Lendeborg | Golden State 0.400 | 32.3 | 3 | $8.23 | 90–91¢ | points, rebounds |
| Lauri Markkanen | Utah 0.391 | 30.8 | 2 | $4.80 | 88¢ | rebounds |
| Tyler Herro, Aaron Nesmith, Pascal Siakam | Milwaukee, Indiana | 30.6–31.9 | 1 each | $2.38–2.42 | 86–88¢ | points or rebounds |

X3 reading: Coward's 90–95¢ legs ride on $44.32, 55% of the slate, against a $20.22 cap (25% of $80.88). George's 95¢ legs are the second 90–95¢ exposure. Bailey and Podziemski are 96¢+ anchors and pass.

This is a log. It is not a statement about how tonight's tickets will settle, and nothing was changed.

### 5.2 One flagged leg [M]

`KXNBAPTSPROT-26DEC27MEMLAL-MEMCCOWARD23-10`, YES, ask 93¢, bid 90¢.

1. K1: Protected series. Pass.
2. K2: 93¢ is under 96¢. Tier `filler_90_95`, code `I_PRICE_BELOW_96`.
3. K3: Memphis 0.415 ≥ 0.38, last-10 minutes 31.3 ≥ 30, points, YES. Code `W_BENCH_FLAG_9095`, `shadow_p` 0.81 against `p_book` 0.915.
4. Window is stale: `I_BENCH_STATE_STALE`.
5. `blocks: []`. The builder keeps the leg today.

If V1 were promoted: drop this leg first when trimming; when replacing it, take a 96¢+ anchor on a star from a non-deep team.

### 5.3 A stack [M]

`D27_PM_PROT_1000X`, $2.38, 84 NBA player legs: two flagged 90–95¢ legs on two players, two flagged 96¢+ legs, five YES players from one deep-bench team, two YES legs on one player. Codes: `W_SAME_PLAYER_MULTI`, `W_BENCH_FLAG_9095`, `W_BENCH_FLAG_STACK`, `I_BENCH_DEEP_TEAM_STACK`. `shadow_clean_ratio` 0.767: if the shadow rate is right, this ticket's chance of a clean NBA block is 77% of what the mids imply. Under X2 one of the two flagged players would be replaced.

### 5.4 Rung at its cap [P decision, M inputs]

Suppose Ace Bailey's 96¢ rebounds rung has reached a per-player cap. He is on 8 tickets, $25.13, over 25% of the slate.

- Wrong: his next, tighter rebounds rung. It is the same player at a lower price, and if that price falls in 90–95¢ it is also a flagged leg. (His other rung prices were not read; this step is illustrative.)
- Right: a different player from the swap pool. Within tonight's placed legs the pool holds 20 player-stat anchors on 16 players at 96–99¢, for example rebounds floors on Julian Champagnie, Jaden McDaniels and Jaylen Brown and assists floors on Jalen Brunson and Tyrese Maxey. Each is a 30+ minute player on a non-deep-bench team, on a Protected series, not listed out or uncertain at the 08:01 UTC build.

### 5.5 A booster [M inputs, P decision]

A future slate has Memphis at Golden State, both deep-bench, closing total 226.5. A NO-Over rung at 251.5 (close + 25) is offered at 93¢.

- The lint writes `W_BENCH_BOTH_DEEP_TAIL`. History: 6 of 29 such games finished 25+ over against 4.8% elsewhere.
- The booster is still eligible. The log line says the 93¢ price implies 7% and the small sample showed 21%.
- A YES-Over floor at 206.5 in the same game gets no code.

### 5.6 A ladder in dollars [P]

Five rungs at $2.50 (50x, 100x, 250x, 500x, 1000x): $12.50. One flagged 90–95¢ leg placed on every rung puts all $12.50 behind it. X3 allows it on one rung ($2.50, 20%). The other four rungs take different players' legs; the 50x and 100x rungs need the fewest legs and are the easiest to keep flag-free.

### 5.7 Dabble [P]

A 16-leg slip has two candidates for the last slot at the same projected 71%: More 17.5 points on a 32-minute player from a deep-bench team, and More 6.5 rebounds on a 33-minute player from a non-deep team. D4 takes the second. If the projections differed by more than a point, the higher one would be taken regardless. The slip stays at 16 legs.

### 5.8 Post-mortem [C mechanics]

A flagged 92¢ points floor misses: the player scored 14 against a rung of 16 in 35 minutes (window 34.0), a 6-point game. Stage D tags `DEEP_BENCH_STAR_FLOOR`, cause `rate`. The forward tally for §7 gains one flagged leg and zero hits. Had he played 26 minutes in a 24-point loss, the cause would be `minutes_blowout` and the note would point at game script, not at this flag.

---

## 6. Prototype

### 6.1 Stages

| Stage | Input | Output | Ran here? |
|---|---|---|---|
| A–D (CLA-250) | ESPN summaries, continuity receipts, forecast file | `shadow_bench_<slate>.jsonl` (`cla250.bench.v1`), post-mortem rows | Earlier today in jq. The Python port ran here for the first time: `--selftest` passed; `unittest` 28 of 28 OK. Run with `python3 -B` so no bytecode was written |
| S1 leg rule | one leg + its feed row | `cla345.bench.legrules.v1` | Yes, inline, 1,427 ticket-legs |
| S2 ticket lint | one ticket + S1 rows | `cla345.bench.ticketlint.v1` | Yes, inline, 28 tickets |
| S3 slate lint | all tickets | per-player dollar shares | Yes, inline |

### 6.2 Pseudocode

```
leg_rule(leg, row):
    p_book = mid(bid, ask) or ask
    if YES and not protected:            code E_YES_NOT_PROT
    if row missing:                      code W_BENCH_UNMATCHED; stop
    deep = bench_share_comp >= 0.38 and bench_games >= 5
    star = player_min10 >= 30
    flag = YES and stat in {points, rebounds} and deep and star
    tier = anchor if protected and ask >= 0.96
           filler_90_95 if ask >= 0.90 else filler_sub90
    if flag: 96+ -> I_BENCH_FLAG_96PLUS
             90-95 -> W_BENCH_FLAG_9095, shadow_p = 0.81
             else  -> I_BENCH_FLAG_SUB90
    prob_adjustment = 0; blocks = []

ticket_lint(ticket):
    W_SAME_PLAYER_MULTI      if any player has 2+ YES legs
    W_BENCH_FLAG_9095        if any flagged 90-95 leg
    W_BENCH_FLAG_STACK       if 2+ flagged 90-95 players
    I_BENCH_DEEP_TEAM_STACK  if 4+ YES players from one deep-bench team
    shadow_clean_ratio = product(0.81 / p_book) over flagged 90-95 legs

slate_lint(tickets):
    for each flagged player: dollars on tickets holding his 90-95 legs
    W_BENCH_PLAYER_USD_CAP if dollars / slate dollars > 0.25

swap_pool(candidates):
    star, not deep, protected YES, ask >= 0.96, not listed out or uncertain
```

The executed Python is in the appendix.

### 6.3 Shadow-output schema

**Leg row, `cla345.bench.legrules.v1`**

| Field | Type | Note |
|---|---|---|
| `schema`, `shadow_only` | string, bool | `shadow_only` always true |
| `ticker`, `side`, `stat`, `player`, `team` | string | `stat` from the series name |
| `ask`, `bid`, `p_book` | number | side quote; `p_book` = mid |
| `protected` | bool | series ends in `PROT` |
| `tier` | string | `anchor`, `filler_90_95`, `filler_sub90`; null on NO legs |
| `bench_class` | string | `DEEP`, `OTHER`, `UNKNOWN` |
| `deep`, `star`, `flag` | bool | §2.2 |
| `bench_share_comp`, `player_min10`, `inj_status` | number, number, string | copied from the feed row |
| `shadow_p` | number or null | 0.81 on `W_BENCH_FLAG_9095`, else null |
| `prob_adjustment` | number | always 0 |
| `codes` | string[] | §4.3 |
| `blocks` | string[] | always empty |

**Ticket row, `cla345.bench.ticketlint.v1`**: `tag`, `stake_usd`, `target_multiple`, `n_legs`, `n_nba_player_legs`, `n_yes`, `n_anchor`, `n_flag_9095`, `n_flag_96plus`, `n_flag_sub90`, `n_unmatched`, `max_yes_legs_one_player`, `max_players_one_deep_team`, `shadow_clean_ratio`, `codes`, `blocks` (empty).

**Slate row, `cla345.bench.slatelint.v1`** [P, not emitted here]: `slate`, `slate_usd`, per flagged player `{player, team, tickets, usd_9095, share}`, `both_deep_games`, and the forward tally `{flagged_9095_legs, hits, mean_mid}` once results may be opened.

Example rows from tonight's run:

```json
{"schema":"cla345.bench.legrules.v1","shadow_only":true,"ticker":"KXNBAPTSPROT-26DEC27MEMLAL-MEMCCOWARD23-10","side":"yes","stat":"pts","ask":0.93,"bid":0.9,"protected":true,"player":"Cedric Coward","prob_adjustment":0,"blocks":[],"p_book":0.915,"bench_class":"DEEP","deep":true,"star":true,"flag":true,"tier":"filler_90_95","shadow_p":0.81,"team":"MEM","bench_share_comp":0.4146,"player_min10":31.3,"inj_status":"Not listed","codes":["I_BENCH_STATE_STALE","I_PRICE_BELOW_96","W_BENCH_FLAG_9095"]}
{"schema":"cla345.bench.ticketlint.v1","shadow_only":true,"tag":"D27_PM_PROT_1000X","stake_usd":2.38,"target_multiple":1000,"n_legs":114,"n_nba_player_legs":84,"n_yes":84,"n_anchor":35,"n_flag_9095":2,"n_flag_96plus":2,"n_flag_sub90":0,"n_unmatched":0,"max_yes_legs_one_player":2,"max_players_one_deep_team":5,"shadow_clean_ratio":0.767,"codes":["W_SAME_PLAYER_MULTI","W_BENCH_FLAG_9095","W_BENCH_FLAG_STACK","I_BENCH_DEEP_TEAM_STACK"],"blocks":[]}
```

### 6.4 Known gaps

- Name join: Kalshi and ESPN team codes differ for six teams (GSW/GS, UTA/UTAH, NOP/NO, SAS/SA, NYK/NY, WAS/WSH). A first pass without the map left 577 of 1,427 ticket-legs unmatched and missed every Utah and Golden State flag. The map and a suffix strip (Jr., III) cut that to 28; accented names still fail.
- `W_BENCH_PLAYER_USD_CAP`, `W_BENCH_BOTH_DEEP_TAIL` and `I_BENCH_VACANCY_CEILING` are specified but were not emitted as codes in the executed run. The dollar shares were computed and are in §5.1; no both-deep game exists tonight; vacated minutes are not in the shadow feed.
- The feed row is the morning build. A placement-time build should refresh injury status and, when boxes arrive, the stale windows.

---

## 7. Promotion criteria

The standing bar applies: forward, out-of-sample, cluster-robust t ≥ 3.0; every tested version in the multiple-testing ledger; paper test on single contracts; then the owner's yes. Nothing here meets it.

**V1. Flagged 90–95¢ points and rebounds floors become first-drop legs (then a veto).**

| Condition | Needed | Now |
|---|---|---|
| Forward flagged legs (dates no brief has seen), slate dates, teams | 120+, 20+, 10+ | 11 legs, 1 date (Dec 26); Dec 27+ sealed |
| Forward residual against the mid, date- and team-clustered | ≤ −6 pp, t ≤ −3.0 on both | −3.2 pp on 11 |
| Unflagged residual | within ±2 pp | +0.8 |
| Walk-forward Brier change on flagged legs | z ≤ −2.5 | z = −0.7 |
| Box replica: star points P10 floor, deep minus other | ≤ −3 pp, t ≤ −2 | −0.4 pp |
| Team concentration | no three teams hold over half the flagged misses | 13 of 19 on three teams [C: CLA-250] |
| Placed-ticket sign | agrees | agrees (−12.3 pp on 34) |
| Paper test | 60+ paired paper singles, flagged against matched unflagged at the same ask band; flagged returns at least 6¢ per $1 lower | not started |

Power: at a true −11 pp, 120 forward legs give an expected t near −3.0 (about a 50% chance of passing); 200 legs give about −3.9 (about 80%). At roughly six flagged tracked legs per slate that is 20 to 35 slates.

Retire: forward residual above −2 pp at 120 legs, or a full box backfill that moves more than a fifth of flagged legs across 0.38 and closes the gap.

**X2 and X3.** Shadow lints from now; they become hard caps only with V1.

**X1.** Already proposed as a hard cap by CLA-323 and CLA-331; this brief adds ρ = +0.24 ± 0.10. It needs the owner's yes, not more data from this feed.

**B1. Both-deep tail log becomes a booster veto.** 60+ forward both-deep NBA games with 25+ over at ≥ 15% against ≤ 8% elsewhere (binomial p ≤ 0.01), and 40+ priced NO-Over tail legs in such games with residual ≤ −6 pp at t ≤ −3.0. Retire at ≤ 8% on 60 games. Now: 29 games in sample, no priced legs.

**HI_CONTINUITY_PAIR.** Unchanged from CLA-250: 300+ flagged real legs on 25+ dates from Dec 28, residual to mid ≤ −2.5 pp with z ≤ −2.5, holding in conference play. NCAAB legs stay off live tickets regardless.

**Any bench or continuity term inside a probability.** Walk-forward Brier gain ≥ 1% of base at z ≤ −3 with no cell worse at z ≥ 2. Failed in CLA-160 and CLA-161; no re-test before the real-leg sample doubles.

A promotion changes which player's floor is chosen. It moves $0 of stake per ticket.

---

## 8. Limits and what was not verified

- One season. Tracker legs cover 17 slate dates; Protected legs five. Tracker, Protected and placed legs overlap in games and are never pooled.
- The flag cell was defined post hoc in CLA-160. The §3.3 grid is centred on its value. Only Dec 26 is untouched, and it is 11 legs.
- About 720 cells were printed. The both-deep tail lead and the 24–30 minute row in §3.4 (+7.8 pp for deep-bench teams) are the kind of cell that count produces.
- Tonight's bench state is stale for every NBA team. The summary folder still holds 344 games.
- KenPom `Bench` and `Continuity` were not read; the twins match them at r = 0.81 and 0.95 [C: CLA-160].
- The ticket file and the shadow feed were built by other briefs (CLA-331, CLA-250). I did not rebuild them. The Dec 26 leg file excludes 43 of 308 legs that could not be matched to a player [C].
- Protected Picks payout terms are not on disk [C: CLA-296]. "P(clean)" means every leg hits.
- `shadow_p = 0.81` is the walk-forward flagged hit rate, rounded. It is logged, not used.
- No NBA roster-continuity feature exists; last season's NBA team membership is not on disk [C: CLA-160].
- The bootstrap error for the different-games row in §3.5 used 60 draws and is not quoted.
- Scripts were not saved beside this report: the hard rule for this run allows one written file. The appendix and §2.3 are the reproduction record. Shell variables, comment lines inside quoted programs and a write to a scratch folder outside the repository were refused by the session, which is why the passes ran inline.
- Line numbers for `fast_parlay_placer.py` and `prewarm_pool.py` refer to the files as read at about 5:20 PM PT.

---

## 9. Multiple-testing ledger entry

```json
{"brief":"CLA-345","date":"2026-12-27","topic":"bench depth and continuity leg rules","catalog":"NCAAB-02",
 "data_through":"2026-12-26","holdout_opened":false,
 "tests":[
  {"id":"wf_adaptive_flag","prespecified":true,"grid":"bench cut 0.34/0.36/0.38/0.40 x minutes cut 26/28/30/32","n":97,"dates":13,"residual_pp":-11.1,"se_pp":4.1,"t":-2.7,"brier_change":-0.0085,"brier_z":-0.7,"verdict":"shadow"},
  {"id":"box_replica_star_p10","prespecified":false,"n":819,"residual_pp":-0.4,"verdict":"no support (points)"},
  {"id":"both_deep_total_tail","prespecified":false,"n":29,"rate":0.207,"base":0.048,"p_binomial":0.002,"verdict":"post hoc lead"},
  {"id":"teammate_rho_deep","prespecified":false,"pairs":675,"rho":0.014,"se":0.057,"verdict":"null"},
  {"id":"same_player_rho","prespecified":false,"pairs":441,"rho":0.241,"se":0.098,"verdict":"supports carried cap"}],
 "descriptive_cells":720,"promotions":0,"live_changes":0}
```

---

## Appendix: executed rule prototype

Ran inline with `python3 -c` against `CLA-250_scripts/shadow_bench_2026-12-27.jsonl` and `CLA-331_scripts/d27_tickets_prebet.jsonl`. Output: 1,427 leg rows, 28 ticket rows, the code counts in §5.1. The text below is the executed program reformatted for reading (line breaks, two comments, one loop written as a comprehension); the logic is unchanged. This reformatted copy has not itself been run as a file, so run it once against the same two inputs and compare with §5.1 before relying on it.

```python
import json, collections

DEEP_BENCH = 0.38
STAR_MIN = 30.0
MIN_TEAM_GAMES = 5
ANCHOR_ASK = 0.955        # asks are quoted to the cent: 0.96 and up
BAND_LO = 0.895           # 0.90 and up
SHADOW_P_9095 = 0.81
PLAYER_USD_SHARE_CAP = 0.25
AB = dict(GSW='GS', UTA='UTAH', NOP='NO', SAS='SA', NYK='NY', WAS='WSH')
SM = dict(PTS='pts', REB='reb', AST='ast', STL='stl', BLK='blk')

def name_key(s):
    return ''.join(ch for ch in (s or '').lower() if 'a' <= ch <= 'z')

def strip_suffix(k):
    for suf in ('jr', 'sr', 'iii', 'ii', 'iv'):
        if k.endswith(suf) and len(k) > len(suf) + 3:
            return k[:len(k) - len(suf)]
    return k

def load_feed(path):
    by_team, by_name, games = {}, collections.defaultdict(list), []
    for line in open(path):
        r = json.loads(line)
        if r.get('scope') == 'player':
            k = strip_suffix(r['name_key'])
            by_team[(r['team'], k)] = r
            by_name[k].append(r)
        elif r.get('sport') == 'NBA':
            games.append(r)
    return by_team, by_name, games

def find_row(feed, team, player):
    by_team, by_name, _ = feed
    k = strip_suffix(name_key(player))
    t = AB.get(team, team)
    if (t, k) in by_team:
        return by_team[(t, k)]
    c = by_name.get(k, [])
    return c[0] if len(c) == 1 else None

def stat_of(series):
    s = series.replace('KXNBA', '').replace('PROT', '')
    return SM.get(s, s.lower())

def leg_rule(leg, row):
    side, ask, bid = leg['side'], leg['side_ask'], leg.get('side_bid')
    stat, prot, codes = stat_of(leg['series']), bool(leg.get('protected')), []
    out = dict(schema='cla345.bench.legrules.v1', shadow_only=True, ticker=leg['ticker'],
               side=side, stat=stat, ask=ask, bid=bid, protected=prot,
               player=leg.get('player'), prob_adjustment=0, blocks=[])
    out['p_book'] = round((ask + bid) / 2, 4) if bid is not None else ask
    if side == 'yes' and not prot:
        codes.append('E_YES_NOT_PROT')
    if side == 'no':
        owner = str(leg.get('leg_type', '')).startswith('owner_requested')
        codes.append('I_NO_PLAYER_LEG_OWNER_REQUESTED' if owner else 'W_NO_PLAYER_CEILING')
    if row is None:
        codes.append('W_BENCH_UNMATCHED')
        out.update(bench_class='UNKNOWN', deep=None, star=None, flag=False,
                   tier=None, shadow_p=None, codes=codes)
        return out
    f = row['features']
    b = f.get('bench_share_comp')
    deep = b is not None and (f.get('bench_games') or 0) >= MIN_TEAM_GAMES and b >= DEEP_BENCH
    m = f.get('player_min10')
    star = m is not None and m >= STAR_MIN
    flag = side == 'yes' and stat in ('pts', 'reb') and deep and star
    if 'STALE_TEAM_WINDOW' in row['flags']:
        codes.append('I_BENCH_STATE_STALE')
    if 'PLAYER_THIN' in row['flags']:
        codes.append('I_BENCH_PLAYER_THIN')
    if 'TEAM_CHANGED' in row['flags']:
        codes.append('W_BENCH_TEAM_CHANGED')
    if 'LISTED_OUT' in row['flags'] or 'LISTED_UNCERTAIN' in row['flags']:
        codes.append('W_BENCH_LISTED_STATUS')
    tier, shadow_p = None, None
    if side == 'yes':
        tier = ('anchor' if (prot and ask >= ANCHOR_ASK)
                else ('filler_90_95' if ask >= BAND_LO else 'filler_sub90'))
        if tier != 'anchor':
            codes.append('I_PRICE_BELOW_96')
        if flag:
            if ask >= ANCHOR_ASK:
                codes.append('I_BENCH_FLAG_96PLUS')
            elif ask >= BAND_LO:
                codes.append('W_BENCH_FLAG_9095')
                shadow_p = SHADOW_P_9095
            else:
                codes.append('I_BENCH_FLAG_SUB90')
        elif deep:
            codes.append('I_BENCH_DEEP_TEAM')
    out.update(bench_class=('DEEP' if deep else ('UNKNOWN' if b is None else 'OTHER')),
               deep=deep, star=star, flag=flag, tier=tier, shadow_p=shadow_p,
               team=row['team'], bench_share_comp=b, player_min10=m,
               inj_status=row.get('inj_status'), codes=codes)
    return out

def ticket_lint(ticket, feed):
    rows = [leg_rule(g, find_row(feed, g.get('player_team'), g['player']))
            for g in ticket['legs'] if g.get('sport') == 'NBA' and g.get('player')]
    yes = [r for r in rows if r['side'] == 'yes']
    per_player = collections.Counter(r['player'] for r in yes)
    f9095 = [r for r in yes if 'W_BENCH_FLAG_9095' in r['codes']]
    deep_players = collections.defaultdict(set)
    for r in yes:
        if r.get('deep'):
            deep_players[r['team']].add(r['player'])
    codes = []
    if any('E_YES_NOT_PROT' in r['codes'] for r in rows):
        codes.append('E_YES_NOT_PROT')
    if any(v > 1 for v in per_player.values()):
        codes.append('W_SAME_PLAYER_MULTI')
    if f9095:
        codes.append('W_BENCH_FLAG_9095')
    if len(set(r['player'] for r in f9095)) >= 2:
        codes.append('W_BENCH_FLAG_STACK')
    if any(len(v) >= 4 for v in deep_players.values()):
        codes.append('I_BENCH_DEEP_TEAM_STACK')
    ratio = 1.0
    for r in f9095:
        ratio *= SHADOW_P_9095 / r['p_book']
    row = dict(schema='cla345.bench.ticketlint.v1', shadow_only=True, tag=ticket['tag'],
               stake_usd=round(ticket['stake'], 2), target_multiple=ticket['target_multiple'],
               n_legs=ticket['n_legs'], n_nba_player_legs=len(rows), n_yes=len(yes),
               n_anchor=sum(1 for r in yes if r['tier'] == 'anchor'),
               n_flag_9095=len(f9095),
               n_flag_96plus=sum(1 for r in yes if 'I_BENCH_FLAG_96PLUS' in r['codes']),
               n_flag_sub90=sum(1 for r in yes if 'I_BENCH_FLAG_SUB90' in r['codes']),
               n_unmatched=sum(1 for r in rows if 'W_BENCH_UNMATCHED' in r['codes']),
               max_yes_legs_one_player=max(per_player.values()) if per_player else 0,
               max_players_one_deep_team=max([len(v) for v in deep_players.values()] or [0]),
               shadow_clean_ratio=round(ratio, 3), codes=codes, blocks=[])
    return row, rows

def slate_lint(tickets, feed):
    total = sum(t['stake'] for t in tickets)
    usd, out, allrows = collections.Counter(), [], []
    for t in tickets:
        tl, rows = ticket_lint(t, feed)
        out.append(tl)
        allrows.extend(rows)
        for p in set(r['player'] for r in rows if r['side'] == 'yes'):
            usd[p] += t['stake']
    over = [(p, round(v, 2), round(v / total, 3)) for p, v in usd.most_common()
            if v / total > PLAYER_USD_SHARE_CAP]
    return out, allrows, over, total
```

Note on `slate_lint`: as executed it sums dollars over every YES leg a player holds, which is how the "69 players over 25%" figure in §1.2 was obtained. The X3 cap as specified counts only tickets holding the player's flagged 90–95¢ legs; that narrower figure ($44.32 for one player) came from a separate inline pass and is the one to implement.
