# CLA-905 — Walk-Forward Validation: Contested vs Uncontested Rebound Share (pass 4, catalog NBA-02)

Claude Architect worker 3, 2026-12-30, 04:05–04:40 AM PT. Research and shadow specification only. No bet, RFQ, production edit, daemon action, SQLite database or git command.

Labels: **[V]** = computed in this session from files on disk; **[R]** = taken from an earlier report; **[U]** = unverified.

---

## 0. Verdict (read this first)

**The player-share statistic is rejected again, now on an independent full season. The opponent by-product is confirmed as a real box-score effect but is still not promotable.**

Earlier passes (CLA-139, 229, 324, 418, 510, 603) all tested one partial season (344 games of 2026-27). This pass adds the whole **2025-26 season: 1,235 games, 26,780 player-games, 107,905 classified rebounds**, which no earlier pass on this topic used. Every flag cut was frozen in CLA-139 §8.2 before this data was opened, so the 2025-26 results are a true out-of-sample test of those cuts.

| Question | New evidence in this pass | Verdict |
|---|---|---|
| Player contested-like share (`cz`) on **90%+ YES floors** | 2025-26, out of fold: 9,379 rung rows, 126 dates, 231 players. High-share flag: −0.3 ± 0.8 points against the rest. Slope z = −0.36. Season-forward Brier change −0.00001 ± 0.00002 | **Reject** |
| The part this topic adds: contested share of **defensive** rebounds (`dz`) | Slopes z = +0.7 (90%+ floors), +0.5 (all floors), −0.3 (90%+ NO ceilings) on 9,379 / 20,885 / 29,467 rows. No Brier gain in any class | **Reject** |
| **Protected star floors** (last-20 mean 8+ rebounds, 90%+) | 3,229 rows, 56 players: high-share flag +0.6 ± 1.2 points | **Reject** |
| **NO ceilings** at 90%+ | High-share players break ceilings slightly more often: −0.6 ± 0.3 points (2025-26), −1.1 ± 0.8 (2026-27). The whole effect is offensive-rebound share (z = 3.0), not the contested split (z = −0.3). Brier gain 0.00003 | **Reject** as an input; audit note only |
| Guards flag (CLA-139 test T2) | 2025-26 box: +0.3 ± 1.3 points on 90%+ floors, −0.7 ± 1.2 on all floors. Dec 26 (the only new real-leg date): +7.4 ± 14.5 on 15 flagged legs | **Close T2** |
| Share flag on **real Kalshi legs against the mid** | 4,061 legs, 18 dates, 117 games: YES −1.3 ± 2.1, YES 90%+ −2.8 ± 3.0, NO −2.2 ± 1.9. A rule refit on earlier dates is worse than the mid (Brier +0.0008 ± 0.0004) | **Reject** |
| Opponent offensive-rebound rate (`opp_crash`), **box effect** | 2025-26: all floors −3.2 ± 0.8 points (z = −4.0), 90%+ floors −1.8 ± 0.7, star floors −3.0 ± 1.3, NO ceilings +1.1 ± 0.3. Rebounds run 0.936 of a player's own last-20 mean against flagged opponents and about 1.009 against the rest, lower in 6 of 6 months, with a dose-response over six bands | **Confirmed** as a box effect (CLA-139 criterion (d) is met) |
| `opp_crash` on **real Kalshi legs against the mid** | YES legs −5.8 ± 2.5 points (354 flagged legs, 46 games), but these are mostly the legs where the effect was first seen. Dec 26 alone: −4.0 ± 8.6 on 32 flagged legs. A rule refit on earlier dates does not beat the mid (+0.0001 ± 0.0007). The box-sized shift fixed in advance: −0.0003 ± 0.0005. NO side flat (−0.2 ± 2.1). Five of the eight flagged opponents with 15+ legs are negative; three carry the gap | **Not promoted.** Forward test T1 stays open at 32 of 300 legs |
| Tail-total boosters, Dabble 16-leg slips | Not re-tested in this pass, and I did not look for newer graded data for either class. Pass 1 found nothing in 2,352 tail legs and 49 Dabble legs [R] | No evidence |

**What I recommend.**
1. Stop spending compute on the player-share twin. Two seasons and seven passes agree. Re-open only if true NBA tracking contested-rebound counts reach the disk.
2. Drop the guards flag from the shadow log.
3. Keep `opp_crash` as a **log-only pre-bet annotation** on YES rebounds floors. It is a real 2-point effect on a 95% floor in box scores. Whether the Kalshi mid already carries it cannot be settled with 18 dates. At the current tracking rate the forward test needs about one more season to reach the standing t ≥ 3.0 bar (§8.3), so nothing here is a candidate for live use.
4. No change to live code, tickets, Protected Picks or the Dabble process.

---

## 1. What is new relative to the six earlier briefs

| Earlier state | This pass |
|---|---|
| One partial season: 344 games, 28 box test dates [R] | Adds 2025-26: 1,235 games, 166 slates, 126 out-of-fold test dates |
| Flag cuts chosen on 2026-27 data | Same cuts applied untouched to 2025-26 |
| Base ladder fitted inside 2026-27 | Base fitted on 2025-26 only and scored on 2026-27 ("season-forward") |
| Reliability of the contested-defensive share measured at 40+ rebounds per half (0.28) [R] | Measured at 100+ rebounds per half and across seasons (0.55) |
| Real legs judged against the ask, 15 of 17 dates joined for player features [R] | Judged against the **mid**, 18 of 18 dates joined (97.4% of legs), including Dec 22, 23 and 26 |
| Opponent effect: one season, real-leg holdout had the wrong sign [R] | Independent-season replication, dose-response, month and team splits, minutes control, mirror side, refit-against-mid test |
| Earlier extract files | Mostly gone from disk on Dec 30 (`rc139`, `legs229`, `f109`, `nba_panel_box` are missing). Everything was rebuilt; programs are saved in `CLA-905_scripts/` |

---

## 2. Data, tools and leakage control

**Tools.** `python3` asks for approval in this runner, so every number comes from single-line `jq` programs. The Python prototype in `CLA-905_scripts/` is **unexecuted**.

**Sources [V].**

| Source | Content | Size used |
|---|---|---|
| `data/nba_factors/summary_slim/*.json` | 2025-26 play lists: play type, play text, team, athlete ids. No box score, no minutes | 1,235 games, Oct 21 2025 – Apr 12 2026 |
| `data/raw/nba_v2/summary/*.json` | 2026-27 ESPN summaries with box score | 344 games, Oct 20 – Dec 25 (7,578 player-games) |
| `data/nba_factors/athletes/*.json` | Position for 2025-26 players | 826 athletes |
| `CLA-781_scripts/g781.jsonl` | Tracked Kalshi legs, one decision quote per settled leg at tip − 30 min, with ask, bid, mid, width, result | 4,283 NBA rebounds legs, Dec 3–26 |
| `CLA-758_scripts/legs758.jsonl` | Placed legs | 500 unique NBA rebounds legs, Dec 3–26 |

**Holdout.** Nothing dated Dec 27 or later was analysed. The summary folder now holds two Dec 27 games. My first extraction pass read them mechanically and a file-level box-match check (99.2% of player-games) ran over them. I removed those 40 rows before building any feature or outcome table; no number below uses them. The real-leg panel was already capped at Dec 26 by its builder [R, CLA-781].

**As-of rule.** Every feature for a player on slate *d* uses only games on earlier slates of the same season (slate = tip minus 10 hours). Position means, opponent rates and the base ladder follow the same rule.

**Limits.**
- The 2025-26 files have no minutes. "Played" means the player appears in the play list. The base ladder therefore uses rebound history only. Section 4.4 checks the minutes question on 2026-27, where minutes exist.
- Rung rows from the same player-game are correlated. Standard errors are clustered by date (box) or by game (real legs).
- Three-point misses are detected from play text here. That moves roughly 1,000 of the 2026-27 rebounds between two cells that share a class, so the twin features are unaffected.
- The frozen opponent cut (0.2936) flags 18.6% of 2025-26 player-games and 26.2% of 2026-27 ones. It is a fixed level, not a tercile, in the new season.
- The placed-leg panel marks no rebounds row as protected, so placed legs could not be split by protection.

---

## 3. The twin on a full season [V]

### 3.1 Classification (same rule as CLA-139 §2.1)

Each player-credited rebound is attached to the latest earlier miss.

| Miss context | Defensive | Offensive |
|---|---:|---:|
| Three-point miss | 35,495 | 11,256 |
| Two-point miss, 10+ feet | 18,380 | 6,217 |
| Two-point miss inside 10 feet | 14,570 | 7,309 |
| Blocked shot | 6,226 | 2,622 |
| Missed free throw | 5,152 | 644 |
| No miss found | 23 | 11 |
| **Total** | **79,846** | **28,059** |

Contested-like (every offensive rebound plus defensive rebounds on paint misses and blocks) = 48,855 of 107,905 = 45.3%. The 2026-27 figure was 46.5% [R].

### 3.2 Reliability

| Share | Odd vs even games (206 players, 100+ rebounds each half) | First vs second half of season (170) | 2025-26 vs 2026-27 (112 players) | CLA-139 value at 40+ rebounds [R] |
|---|---:|---:|---:|---:|
| Offensive-rebound share (`orsh`) | 0.871 | 0.868 | 0.856 | 0.770 |
| Contested-like share (`csh`) | 0.806 | 0.763 | 0.788 | 0.619 |
| Contested share of defensive rebounds (`cdsh`) | 0.553 | 0.337 | 0.545 | 0.279 |

**Reading.** With a full season the contested-defensive share is a moderately stable trait (0.55), not pure noise as the short sample suggested. It still explains nothing about outcomes (§4.3). Offensive-rebound share is the stable part and CLA-067 already covered it [R]. The two correlate at only 0.18 across players.

---

## 4. Walk-forward on box outcomes [V]

### 4.1 Design

- **Rows.** Player-game × rung, rungs 2, 4, …, 16. Floor region: rung ≤ last-20 mean − 1. Ceiling region: last-20 mean + 2 ≤ rung ≤ last-20 mean + 9. Eligibility: 8+ earlier games, last-20 mean ≥ 3.
- **Base probability `p0`.** A walk-forward frequency table over (region, standardized distance `z` in bins of 0.25, mean class <5 / 5–8 / 8+, recent-form class from the last-5 mean), shrunk toward the `z`-bin rate with 20 pseudo-rows. `z = (rung − 0.5 − mean) / sqrt(mean + 1)`.
- **Folds.** October and November 2025 are training only. Each month from December 2025 to April 2026 is scored by a table built on all earlier months. All of 2026-27 is scored by the table built on 2025-26 alone.
- **Scored rows.** 2025-26: 63,484 rung rows, 12,104 player-games, 126 dates (20,885 floors, 42,599 ceilings). 2026-27: 13,944 rung rows, 2,649 player-games, 35 dates (4,642 floors, 9,302 ceilings).

### 4.2 Base calibration, out of fold

| Band of leg probability | Floors 2025-26: n / predicted / hit | Floors 2026-27 | NO ceilings 2025-26 | NO ceilings 2026-27 |
|---|---|---|---|---|
| 0.90–0.93 | 3,016 / 0.914 / 0.907 | 682 / 0.912 / 0.905 | 2,650 / 0.916 / 0.917 | 600 / 0.918 / 0.920 |
| 0.93–0.96 | 2,686 / 0.944 / 0.936 | 451 / 0.943 / 0.947 | 7,219 / 0.945 / 0.944 | 1,428 / 0.943 / 0.943 |
| 0.96–0.98 | 1,913 / 0.970 / 0.963 | 591 / 0.967 / 0.978 | 6,939 / 0.970 / 0.969 | 1,691 / 0.971 / 0.970 |
| 0.98+ | 1,764 / 0.991 / 0.972 | 282 / 0.989 / 0.986 | 12,659 / 0.991 / 0.988 | 2,716 / 0.991 / 0.990 |

The base is within one point everywhere except the 98%+ floors in 2025-26 (1.9 points over-confident). That is the cost of having no minutes: early exits and blowouts are invisible. It affects all flags alike.

### 4.3 Player-share flags (frozen cuts: high `cz ≥ 0.156`, low `cz < −0.231`)

Hit and predicted are leg-side (floor = rebounds at or over the rung; NO ceiling = under the rung). Gap = hit − predicted, in points, ± date-clustered SE.

**2025-26 (independent season).**

| Class | Rows | High share: n / hit / predicted / gap | Middle | Low | High minus rest |
|---|---:|---|---|---|---:|
| Floors 90%+ | 9,379 | 3,181 / 0.935 / 0.946 / −1.1 ± 0.5 | 1,972 / 0.937 / 0.948 / −1.1 ± 0.5 | 4,226 / 0.943 / 0.950 / −0.6 ± 1.0 | **−0.3 ± 0.8** |
| Floors 96%+ | 3,677 | 1,139 / 0.969 / 0.978 / −0.9 ± 0.5 | 783 / 0.968 / 0.979 / −1.1 ± 0.7 | 1,755 / 0.966 / 0.981 / −1.5 ± 1.1 | +0.5 ± 0.8 |
| Star floors 90%+ (mean 8+) | 3,229 | 882 / 0.954 / 0.960 / −0.6 ± 0.8 | 696 / 0.948 / 0.962 / −1.4 ± 1.0 | 1,651 / 0.953 / 0.964 / −1.1 ± 1.5 | +0.6 ± 1.2 |
| All floors | 20,885 | 7,264 / 0.843 / 0.856 / −1.4 ± 0.5 | 4,766 / 0.851 / 0.856 / −0.5 ± 0.6 | 8,855 / 0.860 / 0.861 / −0.1 ± 1.0 | −1.1 ± 0.8 |
| NO ceilings 90%+ | 29,467 | 10,912 / 0.963 / 0.968 / −0.6 ± 0.3 | 7,389 / 0.972 / 0.969 / +0.3 ± 0.2 | 11,166 / 0.966 / 0.967 / −0.1 ± 0.2 | −0.6 ± 0.3 |
| NO ceilings 96%+ | 19,598 | 7,343 / 0.978 / 0.984 / −0.6 ± 0.3 | 4,955 / 0.985 / 0.984 / +0.1 ± 0.2 | 7,300 / 0.983 / 0.984 / 0.0 ± 0.2 | −0.6 ± 0.3 |

Guards only, high minus rest: 90%+ floors +0.3 ± 1.3 (711 flagged rows); all floors −0.7 ± 1.2; 90%+ NO ceilings −0.8 ± 0.3.

**2026-27 (season-forward; this is the season where the flag was first seen, so it is not independent of CLA-139).**

| Class | Rows | High minus rest | Low minus rest |
|---|---:|---:|---:|
| Floors 90%+ | 2,006 | −2.4 ± 1.0 | +0.4 ± 1.0 |
| Floors 96%+ | 873 | −2.3 ± 1.1 | — |
| Star floors 90%+ | 742 | −3.8 ± 2.4 | +1.0 ± 1.2 |
| NO ceilings 90%+ | 6,435 | −1.1 ± 0.8 | +0.8 ± 0.6 |

**Reading.** The 2 to 4 point floor gap that kept the flag alive in 2026-27 is −0.3 ± 0.8 in a season four times larger. Pooling both seasons gives −1.1 ± 0.6, carried by the season in which the pattern was found. The NO-ceiling gap is small, has the same sign in both seasons, and §4.5 shows it is offensive-rebound share.

### 4.4 Opponent offensive-rebound rate (frozen cuts: crash `opp_orb ≥ 0.2936`, soft `< 0.256`)

**2025-26 (independent season).**

| Class | Crash: n / hit / predicted / gap | Middle band gap | Soft gap | Crash minus rest | Soft minus rest |
|---|---|---:|---:|---:|---:|
| Floors 90%+ | 1,620 / 0.929 / 0.949 / −2.0 ± 0.7 | +0.2 ± 0.4 | −0.3 ± 0.4 | **−1.8 ± 0.7** | +0.2 ± 0.5 |
| Floors 96%+ | 645 / 0.967 / 0.980 / −1.2 ± 0.7 | −0.4 ± 0.4 | −0.6 ± 0.4 | −0.7 ± 0.8 | 0.0 ± 0.6 |
| Star floors 90%+ | 536 / 0.937 / 0.963 / −2.7 ± 1.2 | +1.2 ± 0.6 | −0.5 ± 0.6 | **−3.0 ± 1.3** | −0.4 ± 0.9 |
| All floors | 3,657 / 0.829 / 0.857 / −2.9 ± 0.7 | −0.3 ± 0.4 | +0.8 ± 0.5 | **−3.2 ± 0.8** | +2.0 ± 0.5 |
| NO ceilings 90%+ | 5,180 / 0.976 / 0.968 / +0.7 ± 0.3 | −0.2 ± 0.2 | −0.5 ± 0.3 | **+1.1 ± 0.3** | −0.6 ± 0.3 |
| All ceilings (NO side) | 7,477 flagged | | | +1.9 ± 0.4 | −0.9 ± 0.4 |

**2026-27 (season-forward).** Floors 90%+ −3.2 ± 1.4 (544 flagged); star floors −4.3 ± 2.5; all floors −3.9 ± 1.4; NO ceilings 90%+ +0.9 ± 0.7.

**Dose-response: rebounds ÷ the player's own last-20 mean, by opponent band.**

| Opponent `opp_orb` | 2025-26: player-games / ratio / residual ± SE | 2026-27: player-games / ratio |
|---|---|---|
| under 0.240 | 3,922 / 1.020 / +0.11 ± 0.05 | 407 / 1.025 |
| 0.240–0.256 | 2,660 / 1.017 / +0.09 ± 0.05 | 408 / 0.986 |
| 0.256–0.272 | 3,170 / 0.998 / −0.01 ± 0.05 | 457 / 1.001 |
| 0.272–0.294 | 1,699 / 0.990 / −0.05 ± 0.07 | 683 / 0.984 |
| 0.294–0.310 | 1,565 / 0.923 / −0.41 ± 0.07 | 420 / 0.950 |
| 0.310 and up | 1,043 / 0.955 / −0.24 ± 0.09 | 274 / 0.889 |

Flagged against the rest: 0.936 against about 1.009 in 2025-26; 0.926 against 0.997 in 2026-27 (row-weighted from the bands).

**Stability, 2025-26.** Flagged ratio by month: Nov 0.968, Dec 0.924, Jan 0.974, Feb 0.900, Mar 0.910, Apr 0.924. It is under the unflagged ratio in 6 of 6 months. By flagged opponent: HOU 0.919, NYK 0.922, DET 0.924, POR 1.008, CHA 0.841, BOS 0.944, PHX 0.968 (each 100+ player-games); 6 of these 7 are under 0.97.

**Is it minutes? No.** On 2026-27, where minutes exist: against flagged opponents players logged 1.006 of their usual minutes and 0.926 of their usual rebounds, so 0.920 per minute. Against the rest: 1.019 of minutes, 0.997 of rebounds, 0.973 per minute. Starters: 0.900 against 0.972 per minute.

**Reading.** A team that crashes the offensive glass takes about 6% off each opposing player's rebounds. The effect is the same size in two seasons, graded by dose, present every month, and not a playing-time artefact. On a 95% floor it is worth about 1.5 to 2 points; on a 98% floor under 1 point; at 96%+ it is not distinguishable from zero (−0.7 ± 0.8).

### 4.5 Slopes and forward Brier

Logistic with `logit(p0)` as offset, intercept and one feature. "Season" = fitted on 2025-26 out-of-fold rows, scored on 2026-27. "Within" = fitted on Dec–Feb, scored on Mar–Apr. Brier change is against the intercept-only refit, date-clustered. Negative = better.

| Class | Feature | Season slope ± SE (z) | Season Brier change | Within slope (z) | Within Brier change |
|---|---|---|---|---|---|
| Floors 90%+ (base Brier 0.0489) | `cz` | −0.05 ± 0.14 (−0.4) | −0.00001 ± 0.00002 | +0.09 (0.5) | +0.00013 ± 0.00004 |
| | `dz` | +0.09 ± 0.13 (0.7) | +0.00002 ± 0.00003 | +0.25 (1.8) | +0.00012 ± 0.00007 |
| | `oz` | −0.07 ± 0.12 (−0.6) | 0.00000 ± 0.00003 | +0.01 (0.0) | +0.00001 |
| | opponent rate, per 10 points | −0.34 ± 0.15 (−2.3) | −0.00009 ± 0.00009 | −0.28 (−1.4) | −0.00007 ± 0.00005 |
| | `opp_crash` flag | −0.33 ± 0.12 (−2.8) | −0.00023 ± 0.00015 | −0.32 (−2.2) | −0.00006 ± 0.00010 |
| All floors (0.1123) | `cz` | −0.09 ± 0.06 (−1.4) | −0.00003 ± 0.00009 | −0.04 (−0.5) | −0.00008 ± 0.00004 |
| | `dz` | +0.03 ± 0.06 (0.5) | +0.00004 ± 0.00002 | +0.08 (1.0) | +0.00006 ± 0.00005 |
| | `oz` | −0.10 ± 0.05 (−1.9) | +0.00008 ± 0.00013 | −0.08 (−1.0) | −0.00015 ± 0.00009 |
| | opponent rate | −0.33 ± 0.07 (**−4.4**) | −0.00033 ± 0.00018 | −0.34 (−3.9) | −0.00009 ± 0.00017 |
| | `opp_crash` flag | −0.27 ± 0.06 (**−4.2**) | −0.00030 ± 0.00023 | −0.30 (−4.2) | +0.00002 ± 0.00022 |
| NO ceilings 90%+ (0.0306) | `cz` | +0.17 ± 0.07 (2.6) | −0.00003 ± 0.00004 | +0.08 (0.9) | −0.00003 ± 0.00001 |
| | `dz` | −0.03 ± 0.08 (−0.3) | 0.00000 | −0.04 (−0.4) | 0.00000 |
| | `oz` | +0.19 ± 0.06 (3.0) | −0.00003 ± 0.00005 | +0.10 (1.1) | −0.00005 ± 0.00002 |
| | `opp_crash` flag | −0.39 ± 0.14 (−2.9) | −0.00002 ± 0.00005 | −0.25 (−1.7) | −0.00004 ± 0.00002 |

**Reading.**
- The contested-defensive component `dz` is null in all six fits (largest |z| 1.8, with the wrong sign for the hypothesis).
- `cz` matters only on NO ceilings and only through `oz`. Its Brier gain is three hundred-thousandths.
- The opponent slope is about −0.3 logit in every class and both splits. Its Brier gain is 0.0002 to 0.0003 and never reaches t = 2. A real effect that touches a fifth of the rows by two points cannot move Brier much.

---

## 5. Real Kalshi rebounds legs against the mid [V]

Panel: 4,283 tracked legs, Dec 3–26, 18 dates, 117 games. 4,173 matched to a player (97.4%); 4,061 have 8+ earlier games (1,657 YES, 2,404 NO). Base = quote mid at tip − 30 min. Errors are game-clustered. Most of these dates were already examined in CLA-139 and CLA-229 against the ask, so only Dec 26 is new evidence in the strict sense.

### 5.1 Player-share flag

| Class | Legs | Hit / mid | High minus rest | Low minus rest | Guards: high minus rest |
|---|---:|---|---:|---:|---:|
| YES, all | 1,657 | 0.820 / 0.822 | −1.3 ± 2.1 | +3.9 ± 1.9 | −5.4 ± 3.8 (201 flagged) |
| YES, mid 90%+ | 352 | 0.935 / 0.924 | −2.8 ± 3.0 | +1.5 ± 2.4 | −11.1 ± 5.9 (38 flagged) |
| YES, width under 5c | 1,573 | 0.828 / 0.828 | −2.2 ± 2.0 | | −6.5 ± 3.8 |
| NO, all | 2,404 | 0.831 / 0.820 | −2.2 ± 1.9 | 0.0 ± 1.8 | −2.2 ± 2.5 |
| NO, mid 90%+ | 639 | 0.942 / 0.935 | −1.3 ± 2.1 | +1.3 ± 1.9 | −0.3 ± 2.5 |

By period, YES all, high minus rest: Dec 3–21 −3.6 ± 2.4; Dec 22–25 +5.0 ± 5.2; Dec 26 +5.6 ± 6.6. Guards: −7.0 ± 4.5; −3.0 ± 7.0; +7.4 ± 14.5.

Only 12 YES legs had a mid of 96%+; all 12 hit.

### 5.2 Opponent flag

| Class | Crash: legs / games / hit / mid / gap | Middle band gap | Soft gap | Crash minus rest | Soft minus rest |
|---|---|---:|---:|---:|---:|
| YES, all | 354 / 46 / 0.763 / 0.810 / −4.8 ± 2.2 | +0.2 ± 1.3 | +2.5 ± 1.5 | **−5.8 ± 2.5** | +3.9 ± 1.8 |
| YES, width under 5c | 320 / 46 / 0.791 / 0.826 / −3.5 ± 2.3 | | | −4.3 ± 2.5 | +3.2 ± 1.8 |
| YES, mid 90%+ | 64 / 36 / 0.813 / 0.922 / −10.9 ± 5.3 | +4.8 ± 1.3 | +2.0 ± 2.1 | −14.6 ± 5.5 | +1.3 ± 2.8 |
| NO, all | 521 / 46 / 0.835 / 0.826 / +0.9 ± 1.8 | +1.4 ± 1.3 | +0.7 ± 1.6 | −0.2 ± 2.1 | −0.5 ± 1.9 |
| NO, mid 90%+ | 148 / 46 / 0.932 / 0.937 / −0.4 ± 2.3 | | | −1.5 ± 2.5 | −0.3 ± 1.9 |

By period, YES all, crash minus rest: Dec 3–21 −6.9 ± 2.9 (252 flagged); Dec 22–25 −2.6 ± 6.0 (70); Dec 26 −4.0 ± 8.6 (32). The sign is the same in all three, including the dates on which the CLA-139 holdout (measured against the ask on a different quote) read +4.2 ± 5.2 [R].

By flagged opponent (YES legs, hit minus mid): MEM −12.2 (61 legs), CHA −8.1 (60), TOR +0.1 (57), MIN −0.9 (56), HOU −2.4 (43), BOS −17.3 (22), DAL +0.6 (19), POR +5.0 (18), LAL +1.2 (13), GSW −8.7 (5). Of the 8 opponents with 15+ legs, 5 are negative (63%, under the 70% bar in T1), and two of those five are within 2.5 points of zero. Three (MEM, CHA, BOS) carry the gap.

**Placed legs** (unique placed rebounds legs, Dec 3–26, against the ask): YES against crash opponents 36 legs, 16 games, 83.3% against 89.9% (−6.5 ± 4.7); other YES 162 legs, 88.9% against 88.8%. NO against crash opponents 69 legs, 94.2% against 88.8% (+5.4 ± 3.2); other NO +1.1 ± 2.0. Same signs, small samples.

### 5.3 Does a rule beat the mid out of sample?

Expanding refits: for each of the last 13 dates, fit intercept and slope on `logit(mid)` using earlier dates only, then score that date.

| Class, feature | Legs scored | Brier of mid | Brier of refit | Refit minus mid |
|---|---:|---:|---:|---:|
| YES, `opp_crash` | 1,402 | 0.14188 | 0.14198 | +0.00010 ± 0.00065 |
| YES, opponent rate | 1,402 | 0.14188 | 0.14189 | +0.00001 ± 0.00051 |
| YES, `cz` | 1,402 | 0.14188 | 0.14266 | +0.00078 ± 0.00042 |
| YES, guards-high flag | 1,402 | 0.14188 | 0.14169 | −0.00019 ± 0.00065 |
| YES mid 85%+, `opp_crash` | 651 | 0.09115 | 0.09099 | −0.00016 ± 0.00060 |
| NO, `opp_crash` | 2,026 | 0.12764 | 0.12852 | +0.00088 ± 0.00040 |
| NO, `cz` | 2,026 | 0.12764 | 0.12829 | +0.00065 ± 0.00041 |

Fixed shift taken from the box (no parameter fitted on real legs): `p = sigmoid(logit(mid) − 0.3 × opp_crash)`.

| Class | Legs | Brier change against the mid |
|---|---:|---:|
| YES, all | 1,657 | −0.00034 ± 0.00050 |
| YES, Dec 22–26 only | 434 | −0.00012 ± 0.00111 |
| YES, mid 90%+ | 352 | −0.00084 ± 0.00052 |
| YES, width under 5c | 1,573 | +0.00001 ± 0.00047 |

**Reading.** Nothing beats the mid. The opponent shift has the right sign (t about −0.7; −1.6 at 90%+) and no more. The real-leg gap at 90%+ (−14.6 points) is five to eight times the box effect, which says it is mostly noise on 64 flagged legs with 12 misses; the box effect predicts about 5 to 6. The mirror side is absent: if the mid ignored the opponent, NO ceilings against crash teams should run about +1 above the mid, and they run −0.2 ± 2.1, which the data cannot separate from +1 either.

---

## 6. Status of the frozen forward tests (CLA-139 §8.5)

| Test | Requirement | Status on 2026-12-30 |
|---|---|---|
| T1 (a) | 300 new flagged YES legs under 5c width, 15+ new slates, 8+ opponents, all after Dec 25 | 32 legs, 1 slate, 5 opponents (CHA, DAL, MEM, POR, TOR). 26 of 32 hit against a mean mid of 0.842; the 73 unflagged legs went 63 of 73 against 0.836. Difference −5.7 ± 8.8 |
| T1 (b) | 70% of flagged opponents with 15+ legs negative | 5 of 8 (63%) on the full panel (not new data) |
| T1 (c) | Refit rule no worse than the price on all YES legs and better on flagged legs | Against the mid: +0.00010 ± 0.00065 (level) |
| T1 (d) | New box data: rebounds ÷ expected under 0.97 against flagged opponents | **Met** on an independent season: 0.936 (2025-26), 6 of 6 months |
| T2 | Guards flag, 400 new flagged legs | 15 new legs. Independent box season gives +0.3 ± 1.3. **Closed as futile** |
| T3 | Share twin as a probability input | Closed in CLA-139; confirmed closed |

Dec 27 onward stays sealed, so T1 cannot advance until the owner opens those results.

---

## 7. What this means for each priority

| Priority | Finding | Action |
|---|---|---|
| Protected star floors | Share flag +0.6 ± 1.2. Opponent flag −3.0 ± 1.3 (box, independent season), about −0.7 at 96%+ | No gate. Annotate in shadow. The existing "*PROT YES at 96c+" rule already sits where the effect is smallest |
| 90%+ legs, calibration | Neither feature improves Brier at t ≥ 2 on box or real legs | Keep the mid as the leg probability |
| NO ceilings | Offensive-glass players break ceilings 0.6 points more often than a rebound-history ladder expects; crash opponents make ceilings 1.1 points safer | Audit note only. Standing orders already exclude player NO ceiling traps |
| Right-tail breakouts | Same 0.6-point lean, from offensive-rebound share, not from the contested split | Nothing new; CLA-067 holds this |
| Tail-total and spread boosters | Not re-tested; no mechanism links a player share to a game total | None |
| Dabble 16-leg slips | Not re-tested. Arithmetic only: a rebounds floor against a crash opponent that is 2 points worse lowers a 16-leg slip's hit chance by about 2% of itself per such leg | None |
| Combo multiplier efficiency | If the mid does not carry the effect, each flagged 92c floor costs about 2% of ticket value (0.90 ÷ 0.92). Unproven | None |
| Pre-bet audit | One inert line: "rebounds floor against a top offensive-rebounding opponent (shadow)" | Shadow only (§8.2) |
| Post-mortem audit | Tag a missed rebounds floor with `opp_crash` so the T1 ledger fills without extra work | Shadow only |

Standing rules are untouched: Protected Picks on every Kalshi ticket, *PROT on every YES player prop, Dabble at exactly 16 legs, and a capped safer rung means switching player, never a tighter rung.

---

## 8. Implementable specification

### 8.1 Feature definitions (unchanged from CLA-139 §8.1; restated so this report stands alone)

| Field | Definition |
|---|---|
| Rebound context | For each play typed "…Rebound" with a credited player: side from the type text; context from the latest earlier play whose text contains " misses " or " blocks " (not itself a rebound): free throw `f`; " blocks " `b`; "three point" `3`; `(\d+)-foot` ≥ 10 `j`, < 10 `p`; no distance and type matches `Layup|Dunk|Tip|Hook|Finger Roll|Putback|Alley` `p`; else `j`. The stored miss clears after a credited rebound |
| `O`, `D`, `cd`, `n` | Sums over the player's games on earlier slates: offensive, defensive, defensive on `p` or `b`, total |
| `cz` (`ctw_z10`) | `((O + cd + 40·m) / (n + 40) − m) × 10`, `m` = pooled `(O + cd)/n` for the ESPN position (G / F / C) on earlier slates |
| `oz`, `dz` | `((O + 40·m_o)/(n + 40) − m_o) × 10`; `((cd + 30·m_cd)/(D + 30) − m_cd) × 10` |
| `opp_orb` | For the leg's opponent `T`, over `T`'s earlier games (5+): `Σ T offensive rebounds ÷ (Σ T offensive rebounds + Σ defensive rebounds of T's opponents)`, player-credited only |
| `m20`, `m5` | Mean rebounds over the last 20 and last 5 games played |

### 8.2 Thresholds and shadow rule

| Flag | Rule | Status after this pass |
|---|---|---|
| `flag_opp_crash` | `opp_orb ≥ 0.2936` | Keep, log only |
| `flag_opp_soft` | `opp_orb < 0.2560` | Keep, log only |
| `flag_ctw_hi`, `flag_ctw_lo` | `cz ≥ 0.156`, `cz < −0.231` | Keep the columns, stop reporting on them |
| Guards-high flag | position G and `flag_ctw_hi` | **Remove** |
| `shadow_p_opp` | `sigmoid(logit(mid) − 0.30 × flag_opp_crash)` on YES rebounds legs | Log only; this is the pre-registered T1 challenger |

```
for leg in candidate_rebounds_legs(slate):            # YES *PROT floors and any tracked NO
    opp  = other_team(leg.game, leg.player_team)
    orb  = opp_orb_asof(opp, slate)                   # earlier slates only; None if < 5 games
    row  = base_fields(leg)                           # ticker, side, rung, mid, ask, width
    row.opp_orb        = orb
    row.flag_opp_crash = orb is not None and orb >= 0.2936
    row.flag_opp_soft  = orb is not None and orb <  0.2560
    row.shadow_p_opp   = sigmoid(logit(leg.mid) - 0.30 * row.flag_opp_crash) if leg.side == "yes" else leg.mid
    row.t1_eligible    = leg.side == "yes" and leg.width_c < 5 and slate > "2026-12-25"
    row.action         = "LOG_ONLY"                   # never blocks, resizes or re-ranks
    write(row)
```

Prototype: `CLA-905_scripts/cla905_opp_crash_ledger.py` (unexecuted; run `--selftest` first). The jq stages that produced every number are saved beside it.

### 8.3 Shadow-output schema `cla905.nba02.wf4.v1` (one JSON line per candidate leg)

| Field | Type | Meaning |
|---|---|---|
| `schema`, `slate`, `built_at` | string | Version, slate date, build time (PT) |
| `ticker`, `side`, `rung` | string, string, int | Kalshi leg |
| `player_key`, `team`, `opp` | string | Kalshi team code + first initial + surname; Kalshi team codes |
| `asof_through` | string | Last slate used for features |
| `opp_orb`, `opp_games` | number, int | §8.1; null under 5 games |
| `flag_opp_crash`, `flag_opp_soft` | bool | §8.2 |
| `ctw_z10`, `orsh_z10`, `cdsh_z10`, `m20`, `gp` | number | Player fields, inert |
| `mid`, `ask`, `width_c` | number | Quote at decision time |
| `shadow_p_opp` | number | Challenger probability, log only |
| `t1_eligible` | bool | Counts toward T1 |
| `action` | string | Always `LOG_ONLY` |
| `result`, `graded_at` | 0/1/null, string | Filled by the grader after settlement |

### 8.4 Promotion criteria (written before any forward data; replaces CLA-139 §8.5 T1 and T2)

**T1′ — `opp_crash` on YES rebounds floors.**
- Count only legs with `t1_eligible`. Minimum 300 flagged legs, 15 slates, 8 flagged opponents.
- Promote to an owner proposal only if all hold: (a) Brier of `shadow_p_opp` minus Brier of the mid is negative with game-clustered t ≤ −3.0 on all eligible YES legs; (b) flagged minus unflagged hit − mid ≤ −2 points; (c) at least 60% of flagged opponents with 15+ legs are negative; (d) NO legs against flagged opponents are not below their mid by more than 1 point (mirror check).
- Futility: stop and close if after 600 flagged legs the flagged-minus-unflagged gap is above −1 point, or if (a) has t above −1.
- If it passes, the only action consistent with the standing rules is a soft preference when two *PROT rebounds floors are otherwise equal: take the one not facing a flagged opponent. Never a tighter rung, never an unprotected leg.
- Power: the box effect is about 3 points on all floors and 2 points at 90%+. With game clustering (design effect about 1.5), t = 3 on a 3-point gap needs roughly 2,700 flagged YES legs. The tracker logs about 18 per slate, so about 150 slates. My estimate, not a measurement.

**T2 — guards flag.** Closed.

**T3 — share twin as an input.** Closed. Re-open only with true tracking fields.

---

## 9. Red team (Maya)

1. **The base has no minutes, so the opponent "effect" could be blowouts.** Checked on 2026-27: minutes are level (1.006 against 1.019) and the per-minute rate is 0.920 against 0.973.
2. **Fixed cut, different season.** 0.2936 flags 18.6% of 2025-26 rows instead of a third. The six-band table shows the break sits near 0.29 in both seasons, so the cut is not doing the work.
3. **Real-leg gap is recycled.** Fifteen of the eighteen dates were in the panel where the effect was found and two more were its holdout [R]. Treat §5.2 as description. Only Dec 26 is new: −4.0 ± 8.6.
4. **Three teams.** MEM, CHA and BOS carry the real-leg gap; in the box data 6 of 7 large-sample opponents agree. The box result is broad; the real-leg result is not.
5. **Multiple testing.** About 300 cells in this pass (ledger in the scripts folder). At that count one |z| ≥ 3 is expected by chance. The opponent results on all floors (z −4.0 to −4.4) and on all ceilings (z +4.7) pass a Bonferroni bar of 3.8, and they were the pre-specified primary test. The 90%+ floor result (z −2.5) and the star-floor result (z −2.3) do not pass on their own.
6. **Low-share lean on real YES legs** (+3.9 ± 1.9) is one cell of many, absent in the box data (+0.5 ± 1.0). Not a finding.
7. **Clustered errors.** The box errors are date-clustered; a player appearing on many dates adds dependence I did not model. The star-floor cells rest on 56 players.
8. **98%+ floors are over-stated by the base** (0.991 against 0.972). Flags are compared within the same bands, so contrasts are safe, but absolute gaps at the top are not model-quality numbers.

---

## 10. Limitations and what was not done

- True NBA tracking contested-rebound counts are still not on disk. This remains a test of the play-by-play twin.
- No Dabble or tail-total re-test.
- No protected split of placed legs (the placed panel does not mark rebounds rows as protected).
- Python prototype unexecuted. No heavy compute was needed, so nothing was sent to Runpod.
- Dec 27 onward untouched.

---

## 11. Files (all under `research/claude_architect/reports/CLA-905_scripts/`)

| File | Rows | Content |
|---|---:|---|
| `pgA_2526.jsonl` | 26,821 | Player-games with rebound context counts; filter `slate < "2026-07-01"` (41 rows are two Oct 2026 games) |
| `pgA_2627h.jsonl` | 7,578 | 2026-27 player-games through Dec 25 with box minutes |
| `fB_2526.jsonl`, `fB_2627.jsonl` | 26,780 / 9,063 | Strictly-prior features per player-game; the second also holds 1,485 real-leg target rows (`tg: 1`) |
| `wfC.jsonl` | 77,428 | Scored rung rows with out-of-fold `p0` |
| `legs905.jsonl` | 4,283 | Real rebounds legs with mid, width, result and as-of features |
| `c2_tables.json`, `c3_slopes.json`, `l2a_real_legs.json`, `l2b_wf_vs_mid.json` | | Result tables behind §4 and §5 |
| `stage_a.jq`, `stage_b.jq`, `stage_c1.jq` | | The three build programs (paste inline; `jq -f` is refused here) |
| `README.md`, `multiple_testing_ledger.jsonl`, `cla905_opp_crash_ledger.py` | | Run order, ledger, unexecuted prototype |
