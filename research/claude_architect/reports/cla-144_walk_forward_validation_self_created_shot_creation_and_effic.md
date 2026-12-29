# CLA-144 — Walk-Forward Validation: Self-Created Shot Creation and Efficiency (catalog item NBA-07)

Written 2026-12-26 (PT). Research only: no database opened, no production file edited, no orders, no RFQs, no git writes, $0 at risk.
Scripts and outputs: `research/claude_architect/reports/CLA-144_scripts/` (all Python was executed in this session; file list in section 11).

## Executive summary

1. **Verdict: REJECT for promotion on all four leg classes** (90%+ YES floors, protected star floors, NO ceilings, tail-total/spread boosters). Keep two fields in **SHADOW** logging only. Nothing here should change a live leg, a gate or a stake today.
2. **The twin is good, so the null is informative.** A self-creation share built from ESPN play-by-play (unassisted makes plus shot-type-weighted misses) tracks Basketball Index "Overall Shot Creation" at rank correlation 0.95 (305 players) and repeats season to season at 0.91. The efficiency twin is weaker: 0.72 against the vendor field, and only for the 78 high-volume creators.
3. **Box outcomes, two seasons (1,578 games, 161 test dates):** adding self-creation to a calibrated baseline moves Brier on 90%+ floors by 0.1% (z = −1.6) and on 90%+ NO ceilings by 0.07% (z = −2.1). Once the baseline also knows shot volume and the opponent's points allowed, the remaining gain is zero (floors z = −1.0, ceilings z = +1.1).
4. **Protected star floors:** no gain (Brier slightly worse, z = +0.7). The direction is the opposite of the hypothesis: high-creation stars hit 96.1% against 96.1% expected, low-creation stars 98.1% against 96.3%.
5. **Self-creators do break out more often** than a shape ladder expects (+2.8 points in the 10–35% zone, both seasons), but the effect is explained by shot volume and defence quality; it disappears against the control arm (−0.3 points, z = −0.4).
6. **Real Kalshi legs (10,674 tracked legs, 15 slate dates in December):** one family moved. Points NO ceilings at ask 0.90+ on high-creation players hit 88.8% against a 92.2% ask (143 legs), while low-creation players hit 94.8% against 94.0% (286 legs). It is not usable as a self-creation rule: the whole shortfall sits in players averaging 20+ points (38 legs, 73.7% hit against a 90.5% mid), where it coincides with the already-known "star 35+ points NO runs under ask" pattern; high creators averaging under 20 beat the mid by 2.5 points; and the gap faded from −5.5 points in Dec 3–10 to −0.7 in Dec 11–25.
7. **Tail-total and spread boosters:** 72 tests on 2,352 legs (147 games), 4 past 2 standard errors. Chance level. **Dabble:** 20 graded NBA points legs match; untestable.
8. **Efficiency grades leak.** The season-snapshot version of self-created efficiency shows a +2.7 point breakout effect (z = 2.9) that is 0.0 (z = 0.0) with strictly-earlier data. Do not backtest with the December 26 Basketball Index snapshot.
9. **Pre-bet audit note (not a self-creation result):** the only points NO region the production gate allows is rung 35+. In this window 22 such legs were tracked at ask 0.90+; 14 hit (64% against a 91% ask). Of the 6 that also met the gate's ask 0.92 floor, 4 hit; of the 2 whose recorded model probability also reached 0.92, both hit. The sample is too small to act on, but it is the cell to watch.

---

## 1. Scope, sources and what could not be verified

### 1.1 What the catalog asks for

`research/discovery/niche_micro_stats_catalog.md:61` (NBA-07) names the Basketball Index columns `Overall Shot Creation`, `Rim Shot Creation`, `Self-Created Shot Making Efficiency`, `On-Ball Gravity`, with opponent context from `Perimeter Isolation Defense` and `Rim Deterrence`, and gives the free fallback: unassisted made field goals / made field goals from play-by-play. Line 62 (NBA-08) notes that the exact self-created share of attempts, including misses, needs a scraper. Rule 2 at line 104 forbids using the December 26 paid snapshot as a feature for earlier games.

The topic is an NBA topic. No other core sport has a field of this kind on disk, so NFL, NHL, NCAAB, NCAAF and MLB legs are not tested here (see 1.3).

### 1.2 Data inventory (verified)

| Source | Used as |
|---|---|
| `data/raw/nba_v2/summary/*.json` (344 games, 2026-27, Oct 20 – Dec 25) | plays with shot type, value, assist credit; box score; closing lines |
| `data/nba_factors/summary_slim/*.json` (1,237 files, 2025-26, Oct 21 2025 – Apr 12 2026) | plays only; 1,234 used, 1 failed to parse, 2 duplicated a 2026-27 game |
| `data/_guardian_paid_feeds/bball_index/2026-12-26/offensive_grades_2026-12-26.csv` via `CLA-093_scripts/feed_players.jsonl` | **validity check only** (one snapshot) |
| `CLA-053_scripts/nba_panel.jsonl` (14,341 tracked Kalshi NBA prop legs, Dec 3–25) | real legs with ask, bid, result |
| `CLA-102_scripts/prot_yes_joined.jsonl` (376 placed *PROT legs) | real protected YES legs |
| `CLA-085_scripts/nba_wf_legs.jsonl` (2,352 walk-forward tail legs, 147 games), `nba_feat.jsonl` | tail-total and spread legs, closing-line residuals |
| `CLA-088_scripts/legs_u.jsonl` (962 graded Dabble legs, 476 NBA) | Dabble legs |
| `research/live_snipe/preplacement_gate.py:3551-3563` | placement status of NO legs (read only) |

Build checks (`build_stdout.txt`):

- 2026-27: points rebuilt from plays equal the box score on 7,576 of 7,578 player-games; minutes rebuilt from substitutions are within one minute on 7,542 (99.5%).
- 2025-26 files carry no shot value. Makes take the score change; misses use the text ("three point") or a distance of 22 feet or more. Applied to the 2026-27 season, that rule agrees with ESPN's own value on 59,647 of 60,263 shots (99.0%). Team points rebuilt from plays equal the final score in 2,456 of 2,468 team-games (99.5%).
- Kalshi grading: all 2,776 matched points legs agree with my box-derived points.

### 1.3 Not verified

- **True self-created shot data.** No tracking or charted self-creation field with dates exists on disk. Everything below tests play-by-play twins. Section 3 measures how well they track the vendor grades.
- **Vendor grades as walk-forward features.** One snapshot (Dec 26) exists, so the vendor numbers themselves cannot be tested without leaking results (section 3.3 shows the size of that leak).
- **ESPN assist credit is a scorer's judgment.** ESPN credits an assist on 39–47% of made pull-up jumpers and 46–48% of made driving layups (section 2.1), so "unassisted" is not the same as "created off the dribble".
- **2026-27 game coverage.** The summary folder has no games for Nov 18–30 or Dec 22–23, and part of Dec 25. As-of windows are built over the games present. Real-leg joins cover 15 of 17 tracked slate dates.
- **Who sat out tonight.** The "feeder out" test (5.5) reads the box score to see who played. Inactive lists are public before tip, but an in-game exit would not be, so that test is slightly optimistic.
- **Other sports.** `data/cbb/summaries/*.json` (2,757 files) has plays, so a college team-level twin could be built. I did not build it. No NHL, NFL, NCAAF or MLB analogue was attempted.
- **Dabble.** 20 graded NBA points legs match the feature table. No Dabble conclusion is possible.

---

## 2. Exact feature definitions

All features are **strictly earlier**: a row for slate date D uses only games with slate date before D. Slate date = (UTC tip − 10 hours).date(). Code: `cla144_build.py`.

### 2.1 Shot classes and the unassisted map

Every field-goal attempt gets a class from ESPN `type.text` (first match wins):

| Class | Rule on `type.text` | 2025-26 attempts | FG% | Unassisted share of makes, 2025-26 | 2026-27 |
|---|---|---:|---:|---:|---:|
| PB | putback or tip | 9,918 | 59.9% | 100.0% | 100.0% |
| AO | alley oop | 3,436 | 82.2% | 0.0% | 0.0% |
| CUT | cutting | 8,977 | 76.0% | 0.6% | 0.7% |
| PU (2-pt) | pull-up or step-back | 19,212 | 41.3% | 61.3% | 56.8% |
| PU (3-pt) | pull-up or step-back | 21,834 | 35.5% | 56.0% | 53.0% |
| DR | driving | 48,180 | 51.1% | 54.1% | 52.2% |
| POST | turnaround, fadeaway, hook | 14,170 | 45.1% | 61.9% | 63.3% |
| FL | floating (not driving) | 3,091 | 49.4% | 16.6% | 17.1% |
| RUN (2-pt) | running | 13,434 | 69.1% | 36.0% | 32.8% |
| RUN (3-pt) | running | 6,231 | 38.4% | 0.9% | 2.5% |
| SET (2-pt) | plain jump shot or bank jumper | 3,319 | 44.1% | 17.8% | 20.0% |
| SET (3-pt) | plain jump shot | 61,531 | 36.7% | 1.8% | 2.0% |
| RIM | everything else (plain layup, dunk) | 5,832 | 65.3% | 19.7% | 18.3% |

The map `u(class, value)` is the 2025-26 column. It is a league constant, stable across the two seasons (largest change 4.5 points), and is applied to both seasons. Heaves are dropped. Full table: `shot_types.csv`.

### 2.2 Player features

Putbacks and tips are excluded from numerators and denominators (they are unassisted but not self-created).

| Feature | Definition | Pseudo-count and prior |
|---|---|---|
| `uas` | unassisted makes / makes | 20 makes; prior = player's 2025-26 value if 60+ makes, else league to date |
| `sca_sh` | estimated self-created attempts / attempts, where self-created attempts = unassisted makes + Σ over misses of `u(class, value)` | 40 attempts; prior needs 150+ attempts |
| `sc_efg` | (unassisted 2PM + 1.5 × unassisted 3PM) / estimated self-created attempts | 60 attempts; prior needs 80+ |
| `scp_sh` | points from unassisted field goals / points | 100 points; prior needs 300+ |
| `od_sh` | attempts in classes PU, DR, POST, FL / attempts (uses shot type only, no assist credit) | 40 attempts |
| `od_efg`, `pu3_sh` | efficiency on those classes; pull-up 3PA / FGA | 60 / 40 |
| `feed_sh` | share of the player's assisted makes fed by his top assister (needs 15+ assisted makes) | none |
| `scp_pg`, `asp_pg`, `fga_pg` | self-created points, assisted points and attempts per game, last 20 | none |

League levels to date: `uas` 0.324 (2025-26) and 0.308 (2026-27); `sca_sh` 0.321 and 0.311; `sc_efg` 0.505 and 0.490.

### 2.3 Opponent and team features

Same formulas on team totals with 300 pseudo-attempts toward the league: `d_sc_efg` (self-created efficiency the opponent has allowed), `d_sca_sh` (share of opponents' attempts that were self-created), `t_sca_sh`, `t_sc_efg`, `t_uas`. Interaction `x_opp` = (player `sca_sh` − league) × (opponent `d_sc_efg` − league).

### 2.4 Fixed bands

Cut points are terciles of rotation players (8+ prior games, 15+ minutes) before 2026-12-01, saved in `cuts144.json`. They were fixed before any December leg was scored.

| Feature | Low at or below | High above |
|---|---:|---:|
| `sca_sh` | 0.2274 | 0.3400 |
| `uas` | 0.1971 | 0.3487 |
| `sc_efg` | 0.4706 | 0.5090 |
| `od_sh` | 0.3686 | 0.5163 |
| `d_sc_efg` | 0.5015 | 0.5121 |

Box-outcome tercile tables (section 5) use cut points taken from each fold's training rows instead.

---

## 3. Does the twin measure the right thing?

### 3.1 Against the Basketball Index snapshot (`eval_twin_validity.csv`)

Season-to-date twin through Dec 25 against the Dec 26 vendor file; rank correlation; 305 players with 300+ vendor minutes.

| Vendor field | Best twin | Rank correlation | Other twins |
|---|---|---:|---|
| Overall Shot Creation | `sca_sh` | 0.950 | self-created attempts per 36: 0.924; `uas` 0.917; `od_sh` 0.900 |
| Rim Shot Creation | drives per 36 | 0.804 | `sca_sh` 0.802 |
| On-Ball Gravity | off-dribble attempts per 36 | 0.768 | `sca_sh` 0.724 |
| Self-Created Shot Making Efficiency | `sc_efg` | 0.226 | 0.722 among the 78 players with 80+ estimated self-created attempts |

The creation twins are close substitutes for the vendor grade. The efficiency twin is usable only for volume creators.

### 3.2 Stability (`eval_persistence.csv`)

Pearson correlations. Split half = odd against even games, players with 200+ attempts in each half.

| Twin | 2025-26 → 2026-27 (171 players) | Split half, 2025-26 (222 players) |
|---|---:|---:|
| `sca_sh` | 0.910 | 0.970 |
| `uas` | 0.905 | 0.955 |
| `sc_efg` | 0.770 | 0.791 |
| `od_efg` | 0.345 | 0.439 |

Shares are a stable player trait. Efficiency on off-dribble shot types alone (`od_efg`) is mostly noise.

### 3.3 Snapshot leak (`eval_snapshot_leak.csv`)

Same box test and the same out-of-fold rows, restricted to players with 60+ estimated self-created attempts in that season. Top third minus bottom third of outcome minus baseline, ranking players either on the strictly-earlier value or on the full-season value (which includes the games being predicted):

| Leg set | Feature | Strictly earlier | Full-season snapshot |
|---|---|---:|---:|
| Breakout zone | `sc_efg` | +0.0 points (z = 0.0) | +2.7 points (z = 2.9) |
| 90%+ floors | `sc_efg` | +0.3 (z = 0.4) | +1.2 (z = 1.4) |
| Breakout zone | `sca_sh` | +2.7 (z = 2.9) | +3.4 (z = 3.6) |
| 90%+ floors | `sca_sh` | +0.9 (z = 1.2) | +0.9 (z = 1.2) |

A snapshot manufactures an efficiency effect from nothing and inflates the share effect by about a quarter. Any backtest that joins the Dec 26 vendor file to earlier games will overstate this topic.

---

## 4. Test design

- **Panel:** player-games with 8+ prior games this season and 15+ mean minutes over the last 10: 21,115 player-games, 166,955 rung rows. Rungs are the Kalshi points ladder (5, 10, …, 40).
- **Regions:** floor rows are rungs at or below the prior last-20 median (outcome = points ≥ rung). Ceiling rows are rungs above the prior mean.
- **Baseline** (10 inputs, all strictly earlier): log(rung / mean), (rung − mean) / sd, smoothed share of last-20 games at or above the rung, last-5 trend, log mean, mean minutes, last-3 minutes trend, start share, games available, new-team flag. Ridge logistic.
- **Arms:** baseline plus one feature group. A **control arm** adds opponent points allowed per game, the player's attempts per game and his free-throw share of points; creation features are then tested on top of it.
- **Walk-forward:** expanding window, six test blocks, every fit uses only earlier dates.

| Test block | Dates | Floor rows | Ceiling rows |
|---|---|---:|---:|
| 1 | Dec 1–31, 2025 | 6,681 | 18,447 |
| 2 | Jan 1–31, 2026 | 7,815 | 23,043 |
| 3 | Feb 1–28, 2026 | 5,412 | 16,660 |
| 4 | Mar 1 – Apr 12, 2026 | 10,393 | 32,102 |
| 5 | Nov 4–17, 2026 | 2,528 | 7,483 |
| 6 | Dec 1–25, 2026 | 4,047 | 12,330 |

- **Scoring:** Brier, log loss, hit rate against expectation, paired Brier difference with a slate-date-clustered standard error (161 dates).
- **Real legs:** quotes at least 5¢ wide or with no bid are dropped (the CLA-125 quote-width trap). Hit minus ask and hit minus mid by fixed band, clustered on slate date and separately on player; a second-stage model fitted only on earlier dates.

Baseline calibration (`eval_box_calibration.csv`): floors predicted 0.90–0.95 hit 92.5% against 92.7% (5,223 rows); 0.95–0.98 hit 96.9% against 96.6% (4,069); 0.98+ hit 99.0% against 98.8% (2,209). The baseline is under-confident about breakouts in the 10–35% zone (15.7% against 14.5%, and 29.3% against 26.8%), which matters in 5.3.

---

## 5. Results on box outcomes (two seasons)

### 5.1 Model comparison (`eval_box_models.csv`, `eval_box_controls.csv`)

Negative Brier difference = the arm is better. "Leg hit" is the hit rate of the leg (YES for floors, NO for ceilings).

| Leg set | Rows | Leg hit | Baseline expects | Baseline Brier | Baseline log loss | + shares (`uas`, `sca_sh`, `scp_sh`) | + efficiency (`sc_efg`) | + opponent | + all 16 |
|---|---:|---:|---:|---:|---:|---|---|---|---|
| YES floor, baseline ≥ 0.90 | 11,501 | 95.30% | 95.22% | 0.04392 | 0.1792 | −0.000049 (z −1.6) | −0.000001 (z −0.2) | +0.000016 (z +0.8) | −0.000071 (z −1.3) |
| YES floor, baseline ≥ 0.95 | 6,278 | 97.61% | 97.35% | 0.02317 | 0.1093 | −0.000026 (z −1.6) | −0.000006 (z −1.6) | +0.000001 (z +0.1) | −0.000054 (z −2.2) |
| Star floor (mean 20+, starts 80%+, rung ≤ half the median) | 4,806 | 96.38% | 95.99% | 0.03353 | 0.1400 | +0.000044 (z +0.7) | +0.000003 (z +0.4) | −0.000004 (z −0.1) | +0.000015 (z +0.2) |
| NO ceiling, 90%+ | 79,540 | 97.98% | 97.89% | 0.01905 | 0.0837 | −0.000013 (z −2.1) | +0.000002 (z +1.0) | −0.000003 (z −0.7) | −0.000041 (z −2.0) |
| NO ceiling, 95%+ | 67,384 | 99.00% | 98.81% | 0.00980 | 0.0504 | 0.000000 (z +0.1) | 0.000000 (z −0.5) | −0.000001 (z −0.8) | −0.000008 (z −0.9) |
| Breakout zone (baseline 10–35% to go over) | 23,428 | 21.91% YES | 20.10% | 0.16522 | 0.5085 | −0.000199 (z −1.8) | +0.000061 (z +1.9) | +0.000055 (z +0.7) | −0.000323 (z −1.0) |

The largest improvement on any 90%+ set is 0.23% of Brier (all 16 features on floors ≥ 0.95). By season, the share arm on 90%+ floors is −0.000071 (z −2.0) in 2025-26 and +0.000051 (z +0.9, worse) in 2026-27.

**Against the control arm** (baseline + opponent points allowed + attempts per game + free-throw share):

| Leg set | Control arm vs baseline | Shares on top of control | Opponent creation on top of control |
|---|---|---|---|
| YES floor ≥ 0.90 | −0.000099 (z −1.5) | −0.000019 (z −1.0) | +0.000042 (z +3.2, worse) |
| YES floor ≥ 0.95 | −0.000092 (z −2.7) | −0.000006 (z −0.7) | +0.000004 (z +0.7) |
| Star floor | +0.000095 (z +0.5) | +0.000027 (z +0.8) | +0.000033 (z +1.0) |
| NO ceiling 90%+ | −0.000055 (z −3.9) | +0.000003 (z +1.1) | +0.000002 (z +0.7) |
| Breakout zone | −0.000731 (z −3.4) | +0.000122 (z +2.3, worse) | +0.000138 (z +1.9, worse) |

Shot volume and generic defence carry what little signal there is. Self-creation adds nothing on top.

### 5.2 Bucket tables on 90%+ legs (`eval_box_buckets.csv`)

Terciles of `sca_sh` with cut points from each fold's training rows. "Gap" = hit rate minus baseline expectation, in points; standard errors clustered on slate date.

**YES floors, baseline ≥ 0.90**

| `sca_sh` | Rows | Expected | Hit | Gap | Brier |
|---|---:|---:|---:|---|---:|
| Low (mean 0.21) | 2,571 | 94.02% | 92.96% | −1.06 (z −2.0) | 0.0647 |
| Mid (0.33) | 3,847 | 95.15% | 95.30% | +0.15 (z +0.4) | 0.0441 |
| High (0.48) | 5,083 | 95.87% | 96.48% | +0.61 (z +0.9) | 0.0333 |
| High − low | | | | +1.67 (z +2.0); 2025-26 z +2.0, 2026-27 z +0.3 | |
| High − low against the control arm | | | | +0.80 (z +0.9); 2026-27 −0.58 | |

**Protected star floors**

| `sca_sh` | Rows | Expected | Hit | Gap |
|---|---:|---:|---:|---|
| Low | 309 | 96.25% | 98.06% | +1.81 (z +2.3) |
| High | 3,245 | 96.07% | 96.09% | +0.02 (z 0.0) |
| High − low | | | | −1.79 (z −1.2); same sign in both seasons |

**NO ceilings, 90%+ (baseline ≤ 0.10 to go over)**

| `sca_sh` | Rows | Expected NO | NO hit | Gap |
|---|---:|---:|---:|---|
| Low | 31,859 | 98.31% | 98.51% | +0.20 (z +2.2) |
| High | 25,102 | 97.23% | 97.41% | +0.18 (z +1.3) |
| High − low | | | | −0.02 (z −0.1) |

**Efficiency (`sc_efg`) on the same sets:** floors high − low +0.87 (z +1.2); NO ceilings 90%+ high − low +0.30 (z +1.9); star floors −1.51 (z −1.2). **Opponent `d_sc_efg`:** floors −0.05 (z −0.1); NO ceilings −0.27 (z −1.6).

Across 48 pooled high-minus-low tests (6 leg sets × 8 features), 15 pass 2 standard errors. Ten of those are in the breakout zone or the 95%+ ceiling set, where the gaps are 0.2–0.4 points on ceilings and vanish against the control arm in the breakout zone.

### 5.3 Right-tail breakouts

| `sca_sh` | Rows | Baseline expects | Went over | Gap |
|---|---:|---:|---:|---|
| Low | 6,860 | 20.31% | 20.71% | +0.40 (z +0.7) |
| High | 10,755 | 20.03% | 22.81% | +2.77 (z +5.7) |
| High − low | | | | +2.37 (z +3.2); 2025-26 z +2.1, 2026-27 z +3.3 |
| High − low against the control arm | | | | −0.33 (z −0.4) |

High-creation players do exceed a shape ladder's breakout rate. A ladder that also knows attempts per game already captures it. The opponent version (`d_sc_efg` high) shows +4.1 points raw (z +4.7) and +1.8 against the control arm (z +2.0), yet makes Brier worse walk-forward, so it is a description of bad defences, not a usable creation signal.

### 5.4 Efficiency

`sc_efg` alone never improves a 90%+ set (floors z −0.2, ceilings z +1.0) and makes the breakout zone worse (z +1.9). Combined with 3.3, the efficiency half of this topic is **rejected outright**.

### 5.5 Dependence on one passer (`eval_box_feeder.csv`)

Hypothesis: a scorer who relies on one playmaker loses his floor when that playmaker sits.

| 90%+ floor rows | Rows | Expected | Hit | Gap |
|---|---:|---:|---:|---|
| Top feeder played | 9,206 | 95.21% | 95.31% | +0.10 (z +0.4) |
| Top feeder out | 2,290 | 95.24% | 95.24% | 0.00 (z 0.0) |
| Top feeder out, low `uas` | 555 | 94.29% | 94.77% | +0.49 (z +0.5) |
| Top feeder out, feeder supplied 35%+ of assisted makes | 343 | 95.28% | 98.25% | +2.97 (z +4.2) |

The sign is the opposite of the hypothesis: the most dependent scorers hit their floors more often when the feeder is out, presumably because they absorb his shots. **Rejected.**

---

## 6. Results on real Kalshi legs (December 2026)

Join: 14,341 tracked legs → 11,619 matched to a feature row → 11,207 with 8+ prior games → 10,674 after the quote-width filter. 15 slate dates. Outputs: `eval_legs_base.csv`, `eval_legs_buckets.csv`, `eval_legs_highlow.csv`, `eval_legs_wf.csv`, `legs144.csv`.

### 6.1 Baseline at ask 0.90+

| Family | Legs | Ask | Hit | Hit − ask | Hit − mid | Brier (ask) | Brier (mid) |
|---|---:|---:|---:|---|---|---:|---:|
| Points YES | 135 | 91.7% | 88.9% | −2.8 ± 2.4 | −2.0 | 0.0993 | 0.0990 |
| Points NO | 579 | 93.3% | 92.4% | −0.9 ± 0.5 | −0.1 | 0.0693 | 0.0693 |
| Threes YES | 143 | 91.5% | 93.7% | +2.2 ± 1.7 | +3.0 | 0.0609 | 0.0613 |
| Threes NO | 694 | 93.6% | 93.5% | −0.1 ± 1.1 | +0.9 | 0.0602 | 0.0603 |
| Assists YES | 232 | 93.5% | 92.2% | −1.3 ± 1.4 | −0.4 | 0.0701 | 0.0701 |
| Assists NO | 528 | 94.3% | 93.2% | −1.1 ± 0.6 | −0.1 | 0.0628 | 0.0626 |
| Rebounds YES | 350 | 92.3% | 92.3% | −0.1 ± 1.1 | +0.8 | 0.0708 | 0.0709 |
| Rebounds NO | 563 | 93.9% | 93.3% | −0.7 ± 1.0 | +0.2 | 0.0634 | 0.0634 |

### 6.2 By self-creation band, ask 0.90+

Hit rate against ask, with hit minus ask in points.

| Family | Low `sca_sh` | Mid | High `sca_sh` |
|---|---|---|---|
| Points YES | 11 legs: 90.9% vs 91.6% | 27: 92.6% vs 92.1% | 97: 87.6% vs 91.6% (−3.9 ± 3.7) |
| **Points NO** | **286: 94.8% vs 94.0% (+0.8 ± 0.9)** | 150: 91.3% vs 93.1% (−1.8 ± 2.7) | **143: 88.8% vs 92.2% (−3.4 ± 2.0)** |
| Threes YES | 24: 91.7% vs 91.8% | 31: 96.8% vs 91.7% | 88: 93.2% vs 91.3% (+1.9 ± 2.5) |
| Threes NO | 285: 91.9% vs 93.7% (−1.8 ± 1.6) | 161: 95.7% vs 93.7% | 248: 94.0% vs 93.3% (+0.7 ± 1.4) |
| Assists YES | 8 | 31: 83.9% vs 92.9% | 193: 93.8% vs 93.6% (+0.2 ± 1.6) |
| Assists NO | 222: 94.1% vs 94.7% (−0.6 ± 1.6) | 141: 94.3% vs 94.3% | 165: 90.9% vs 93.6% (−2.7 ± 2.3) |
| Rebounds YES | 139: 93.5% vs 92.4% (+1.2 ± 2.1) | 74: 93.2% vs 92.4% | 137: 90.5% vs 92.3% (−1.8 ± 3.4) |
| Rebounds NO | 198: 92.9% vs 93.8% (−0.8 ± 1.9) | 122: 91.8% vs 93.8% | 243: 94.2% vs 94.2% (+0.1 ± 1.5) |

YES floors on points: no sign that self-creation makes a 90%+ floor safer. The high band is 3.9 points under its ask, not over.

### 6.3 Test counts

- 288 cells (8 families × 4 ask bands × 9 features): 33 pass 2 standard errors on the tercile contrast, 38 on a controlled slope, 21 on both. With 15 date clusters these standard errors are too small, and the nine features are near-copies of each other (`sca_sh` and `od_sh` correlate at 0.95), so the count overstates the evidence.
- Walk-forward second stage (logit of the mid, plus one feature, fitted on earlier dates only; 10 test dates): 112 tests, 3 improve past 2 standard errors and 4 worsen. All 3 improvements are the same cell: points NO at ask 0.90+ (`sca_sh` −0.00069, z −3.0; `od_sh` −0.00097, z −4.0; `uas` −0.00043, z −2.1), about 1% of that cell's Brier of 0.0681.
- Recalibrating the mid without any feature never beat the raw mid.

### 6.4 The one cell that moved: points NO ceilings (`followup_no_*.csv`)

| Cut of points NO legs at ask 0.90+ | Legs | Mid | Hit | Hit − mid | z (date) | z (player) |
|---|---:|---:|---:|---:|---:|---:|
| Low `sca_sh` | 286 | 93.1% | 94.8% | +1.7 | +1.9 | +1.1 |
| High `sca_sh` | 143 | 91.4% | 88.8% | −2.6 | −1.3 | −0.9 |
| High, Dec 3–10 | 57 | 91.4% | 86.0% | −5.5 | −1.6 | −1.2 |
| High, Dec 11–25 | 86 | 91.4% | 90.7% | −0.7 | −0.3 | −0.2 |
| High, player mean under 12 | 36 | 91.9% | 94.4% | +2.6 | | |
| High, player mean 12–20 | 69 | 91.7% | 94.2% | +2.5 | | |
| **High, player mean 20+** | **38** | **90.5%** | **73.7%** | **−16.8** | **−2.9** | **−2.0** |
| High, rung 35+ | 19 | 90.4% | 57.9% | −32.5 | −3.2 | −2.4 |
| High `sca_sh` and high `sc_efg` | 92 | 91.2% | 84.8% | −6.4 | −2.5 | −1.5 |
| High `sca_sh`, `sc_efg` not high | 51 | 91.8% | 96.1% | +4.3 | | |

Reading:

1. **It is a star effect, not a creation effect.** For high-creation players averaging under 20 points, NO ceilings beat the mid by 2.5 points. The whole shortfall is 38 legs on players averaging 20+. Only 8 legs at ask 0.90+ belong to 20+ scorers who are not in the high band, so the two cannot be separated in this window.
2. **In a regression they split the credit.** Alone, `sca_sh` is worth −2.8 points per standard deviation (z −3.2 by date, −1.9 by player) and the points mean −3.0 (z −2.7, −1.9). Together: `sca_sh` −1.7 (z −1.9, −1.3) and mean −2.0 (z −1.8, −1.3). Correlation between them is 0.60.
3. **It is fading.** −5.5 points in the first seven dates, −0.7 in the last eight.
4. **It is thin.** 143 legs, 68 players, 16 misses against 12.3 expected at the mid. Dropping any single player leaves the gap between −3.0 and −1.4.
5. **It is already known.** CLA-074 section 4.7 reported points 35+ NO legs on 20+ scorers running about 6.5 points under ask. All 88 rung-35+ NO legs here hit 79.5% against an 85.9% ask (−6.4).

### 6.5 Placement status and the audit note

`research/live_snipe/preplacement_gate.py:3561-3563` allows a points NO leg only at rung 35+ with side ask ≥ 0.92 and model probability ≥ 0.92; line 3551 limits a NO leg to one ticket per slate. So every points NO leg below 35+ in the tables above is **not placeable today**, and the favourable low-creation cell (94.8% against a 94.0% ask) cannot be used without an owner decision to change BP-87. I am not proposing that change.

What is placeable is the worst cell in this window:

| Rung 35+ points NO, tracked Dec 3–25 | Legs | Hits |
|---|---:|---:|
| Ask 0.90+ | 22 | 14 (64%) |
| Ask 0.92+ (gate ask condition) | 6 | 4 |
| Ask 0.92+ and model probability 0.92+ (all three gate conditions) | 2 | 2 |

Misses at ask 0.90+: Flagg 38, Wagner 37, Curry 47, Mitchell 38, Reaves 35 (twice), Booker 40 (twice, one at the 40+ rung). The sample cannot support a rule, and the two fully eligible legs both won. It does say the gate's model-probability condition did real work (it excluded 4 legs, 2 of which lost), and that this cell should carry a shadow flag until more dates accrue.

### 6.6 Placed *PROT YES legs (`eval_prot.csv`)

220 of 376 legs match, on two slate dates (Dec 21 and Dec 25). Points *PROT: 72 legs, 75.0% hit against an 85.8% ask; high `sca_sh` 36 legs 72.2% against 87.1%, mid 21 legs 81.0% against 85.1%, low 15 legs 73.3% against 83.4%. Two dates cannot support any inference; this repeats the CLA-103 observation that Dec 21–25 protected props were weak across the board.

---

## 7. Tail-total and spread boosters (`eval_tail.csv`, `eval_tail_resid.csv`)

Game-level features from both teams' strictly-earlier values: mean `t_sca_sh`, mean `t_uas`, mean `t_sc_efg`, mean `d_sc_efg`, gap in `t_sca_sh`, and a creation-versus-defence mismatch term.

- 2,352 legs (147 games): NO over, YES over, NO favourite, NO underdog at the CLA-085 offsets. Legs predicted 0.90+ hit 96.6% against 95.4% (1,779 legs).
- 72 tests (6 leg groups × 2 bands × 6 features): 4 pass 2 standard errors on a median split, 2 on a slope. Expected by chance: about 4.
- Closing-total residual, absolute total residual and absolute margin residual on 266 games: 18 slopes, largest |z| = 1.9.

**Reject.** Team self-creation style says nothing about extreme totals or spreads beyond the closing line.

---

## 8. Dabble (`eval_dabble.csv`)

476 graded NBA legs → 344 match a game and player → 184 have 8+ prior games. Points legs: 11 "less" and 9 "more". Scoring-linked legs (points, threes, combined stats; 101 legs): low `sca_sh` 45.9% hit against a 61.3% model (37 legs), mid 67.9% (28), high 61.1% (36). With 37 legs the low-band gap is inside two standard errors and rests on threes "less" legs, not points. **No Dabble rule.** Slips stay at exactly 16 legs; nothing here changes leg choice.

---

## 9. What this means for each priority

| Priority | Finding | Action |
|---|---|---|
| 90%+ YES floors | +0.1% Brier at best; zero after shot-volume control; real points floors on high creators ran 3.9 points under ask (97 legs) | None |
| Protected star floors | No gain; direction opposite to the hypothesis | None. *PROT stays mandatory on every YES prop |
| NO ceilings | Box: no effect at 90%+. Real legs: star-scorer shortfall that tracks scoring level as much as creation, fading | Shadow flag only |
| Right-tail breakouts | Creators exceed a shape ladder by 2.8 points, explained by attempts per game | Add attempts per game to any ceiling ladder that lacks it; no creation feature |
| Tail-total / spread boosters | Chance level | None |
| Dabble 16-leg accuracy | Untestable (20 points legs) | None |
| Combo multiplier efficiency | No leg class gains hit probability, so no multiplier effect | None |
| Ceiling at its exposure cap | `sca_sh` is logged as a tie-break key when switching to a different player's ceiling; never drop to a tighter rung | Shadow only |
| Pre-bet / post-mortem audit | Log the band and the star flag on every NBA leg so the forward test builds itself | Section 10 |

Stakes: no stake changes. $0 moved.

---

## 10. Shadow specification

### 10.1 Prototype (executed)

`CLA-144_scripts/cla144_selfcreation_shadow.py` rebuilds the features for any slate date from `pg144.jsonl` with a separate implementation. `--selftest` compares it with the build on three slate dates (239, 217 and 38 players): largest difference 0.00005, which is rounding. A sample for 2026-12-27 is in `shadow_sample_2026-12-27.jsonl` (499 rows). It writes only inside its own folder and has no gate, stake or order path.

Daily refresh would need `cla144_build.py` re-run after the summaries land (about 35 seconds), then the shadow script.

### 10.2 Pseudocode

```
for each made or missed field goal in games with slate date < D:
    cls   = shot_class(type.text)              # table in 2.1; heaves dropped
    if cls == PB: skip                         # putbacks and tips
    attempts += 1
    if made and not assisted: self_created += 1; unassisted_makes += 1
    elif not made:            self_created += U[cls, value]   # fixed 2025-26 map
sca_sh = (self_created + 40 * prior) / (attempts + 40)
band   = low if sca_sh <= 0.2274 else high if sca_sh > 0.3400 else mid
shadow_star_creator_no_ceiling = games_used >= 8 and band == high and pts_mean20 >= 20
```

### 10.3 Shadow-output schema (`cla144.self_creation.v1`), one row per slate date and player

| Field | Type | Meaning |
|---|---|---|
| `schema`, `slate_date`, `athlete_id`, `player`, `team` | string | identity; `athlete_id` is the ESPN id |
| `games_used`, `last_game_slate` | int, date | games behind the features and the newest one (exposes folder gaps) |
| `pts_mean20` | float | mean points, last 20 games |
| `uas`, `sca_sh`, `sc_efg`, `scp_sh`, `od_sh` | float | features from 2.2 |
| `v_fgm`, `v_npa`, `v_sca` | float | raw volumes behind them |
| `sca_band`, `sc_efg_band` | low / mid / high / null | fixed cut points from 2.4; null under 8 games |
| `shadow_star_creator_no_ceiling` | bool | high band and mean 20+; applies to points NO legs |
| `shadow_low_creation_floor` | bool | low band; applies to points YES floors |
| `no_ceiling_switch_rank_key` | float | `sca_sh`; ascending order when choosing a different player's ceiling |
| `action` | always `"none"` | the row never changes a leg |
| `source`, `feature_asof` | string | `espn_pbp_twin`; the strictly-earlier rule |

Suggested join points, as proposals only (no file was edited): the leg table produced by `research/loss_autopsy/pm_kalshi.py` for post-mortems, and the pre-bet audit snapshot, keyed on slate date and normalised player name. For each NBA leg log `sca_band`, both flags, ask, bid and the result.

### 10.4 Promotion criteria (fixed now, before new data)

The star-creator NO-ceiling flag is promoted to a pre-bet **warning** (not a veto) only if all of these hold on dates after 2026-12-25:

1. At least 30 new slate dates and 400 new flagged-band points NO legs at ask 0.90+, quote width under 5¢.
2. High band minus low band, hit minus mid, at or below −3.0 points with date-clustered z at or below −2.5 and player-clustered z at or below −2.0.
3. With the last-20 points mean in the same regression, the `sca_sh` slope keeps z at or below −2.0.
4. The gap is at or below −2.0 points among players averaging under 20 (it is +2.5 today).
5. The second-stage model with `sca_sh` beats the recalibrated mid on Brier in at least 70% of test dates.

If criteria 3 or 4 fail while 2 holds, the finding belongs to scoring level, not creation, and should be handed to the BP-87 owner review instead. If criterion 2 fails after 30 dates, retire the flag.

The low-creation floor flag is retired unless, on 30 new dates and 300 flagged points YES legs at ask 0.90+, the low band runs 3 or more points under the mid with date-clustered z at or below −2.5.

Power note: 143 flagged legs gave a standard error of 2.0 points; 400 legs brings it to about 1.2, enough to see a 3-point gap.

---

## 11. Files

| File | Content |
|---|---|
| `cla144_build.py` | parser, shot classes, lineup minutes, strictly-earlier features |
| `pg144.jsonl` (34,213) | realised counts per player-game, both seasons; never a feature by itself |
| `feat144.jsonl` (34,213) | strictly-earlier player features, last-20 windows, opponent and team features, outcome |
| `tg144.jsonl` (3,156) | team-game rows with team and opponent features |
| `shot_types.csv`, `cuts144.json`, `build_stdout.txt` | class table, fixed cut points, build checks |
| `cla144_eval_box.py` → `eval_box_*.csv`, `eval_box_stdout.txt` | section 5 |
| `cla144_eval_legs.py` → `eval_legs_*.csv`, `legs144.csv`, `eval_prot.csv`, `eval_tail*.csv`, `eval_dabble.csv`, `eval_twin_validity.csv`, `eval_persistence.csv`, `eval_snapshot_leak.csv` | sections 3, 6, 7, 8 |
| `cla144_followup_no.py`, `check_35.py` → `followup_no_*.csv` | sections 6.4, 6.5 |
| `cla144_selfcreation_shadow.py`, `shadow_sample_2026-12-27.jsonl` | section 10 |
| `inspect1.py`, `inspect2.py`, `diag_slim.py`, `summarize.py` | helpers |

## 12. Method cautions for anyone reusing this

- **Few date clusters.** The real-leg panel has 15 dates. A z of 2 there is weaker than it looks; player-clustered z values are roughly half the date-clustered ones in section 6.4.
- **Features are near-copies.** `sca_sh`, `uas`, `scp_sh` and `od_sh` correlate at 0.9+. Count them as one test.
- **Control for scoring level and attempts.** Every apparent creation effect here shrank or reversed once attempts per game or the points mean entered.
- **Three-point value in 2025-26 files** must come from the score change, not the play text. The first build undercounted threes; the corrected rule is in `text_value()`.
- **One evaluation run stalled** on threaded linear algebra because the machine was heavily loaded. The scripts now pin one thread and use a small Newton solver. All result files on disk come from the final runs.
- **Folder gaps** (Nov 18–30, Dec 22–23) mean `games_used` is lower than a player's true games played.
