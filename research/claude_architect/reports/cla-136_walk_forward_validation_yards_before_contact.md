# CLA-136 — Walk-Forward Validation: Yards Before Contact (catalog item NFL-10)

Written 2026-12-26 (PT). Research only: no database opened, no production file edited, no orders, no RFQs, no git writes.
Scripts and outputs: `research/claude_architect/reports/CLA-136_scripts/`.

## Executive summary

1. **Verdict: REJECT for promotion now; keep one flag in SHADOW.** Nothing here should change a live leg, a gate or a stake today ($0 at risk).
2. **The exact stat is not in the repo.** No file under `/workspace/master-betting` carries a yards-before-contact column (the PFR and Next Gen Stats rushing files the catalog cites are not mirrored here). Everything below tests *twins* built from the 2020–2026 weekly files and the 2026 play-by-play, so the exact feature remains **untested**.
3. **Team-level twins fail.** Across five test seasons (5,182 running-back games, 104 weeks), no offence, defence or matchup twin improved Brier on YES floors, NO ceilings or 100+/125+ breakouts: 1 of 112 Brier comparisons improved at 2 standard errors, 8 worsened.
4. **Tail-total and spread boosters: REJECT.** 64 slope tests on 23,775 NFL tail legs (1,585 games) gave one result past 2 standard errors; a walk-forward shift model never improved Brier.
5. **One signal is worth shadowing: the back's own stuff rate** (share of his carries gaining zero or less, season to date). In 2026, 90%+ YES rushing floors on backs with a stuff rate of 20% or more hit 87.1% (31 legs) against 98.0% for backs under 15% (98 legs); the baseline expected 92% for both. It held in both halves of the season and under player-clustered errors (z = −2.4 to −3.4).
6. **Why that is not enough to promote:** it is one season, 35–46 backs, and one of 77 tests in that block; the closest five-season analogue points the same way but is much weaker (+0.8 to +2.3 points per standard deviation, z = 0.7 to 2.3). Expect the true effect to be a fraction of the 2026 number.
7. **NO ceilings:** the player twins do nothing (z under 1.7). Two opponent-defence twins moved 2026 ceilings, but the five-season analogue is flat. No ceiling rule is proposed.
8. **Next step that would settle it:** mirror the free nflverse PFR weekly advanced-rushing files (2018–2026) into the repo and re-run `cla136_eval.py` with the true column. Five test seasons can detect a gap of about 6 points between flagged and unflagged floors.

---

## 1. Scope, sources and what could not be verified

### 1.1 What the catalog asks for

`research/discovery/niche_micro_stats_catalog.md:48` (NFL-10) defines the stat as total yards before contact per carry, separated from yards after contact, sourced from nflverse PFR `pfr_advstats/advstats_week_rush_{season}.csv`, with Next Gen Stats and the PFF run-block grade as context. Target pipelines: 90%+ Protected YES floor and Dabble 16-leg.

### 1.2 Data inventory (verified)

| Source | On disk in the repo? | Used here as |
|---|---|---|
| PFR weekly advanced rushing (`rushing_yards_before_contact`, `..._avg`, `rushing_yards_after_contact`) | **No.** File-name searches for `*advstats*`, `*pfr*`, `*ngs_rush*` returned nothing relevant; a text search of `research/`, `models/`, `scripts/`, `nfl_factors/` finds the column name only in the catalog, `queue.json` and three earlier reports | not available |
| Next Gen Stats rushing (`avg_time_to_los`, rush yards over expected) | **No** | not available |
| `data/raw/nfl_week_2020..2025.csv`, `data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv` | Yes | multi-season twins (carries, yards, first downs, EPA, counts of 10+ and 20+ runs) |
| `data/_guardian_backfill/2026-12-26/nfl/play_by_play_2026.csv.gz` (39,694 plays, weeks 1–16) | Yes, 2026 only | play-level twins (stuffs, line yards) |
| `data/raw/nfl_v2/v3/pbp_seasons/pbp_teams_20xx.csv` | Yes, but team EPA totals only (8 columns) | not usable for this topic |
| `data/_guardian_paid_feeds/pff/2026-12-26/offense_blocking.csv` (`grades_run_block`) | Yes, **one snapshot** | descriptive cross-check only (it contains results through Dec 26, so it cannot be a walk-forward feature) |
| `research/claude_architect/reports/CLA-108_scripts/rb.jsonl` | Yes | the running-back panel and baseline features |
| `research/claude_architect/reports/CLA-086_scripts/nfl_wf_legs.jsonl` | Yes | NFL tail-total and spread legs |
| `research/loss_autopsy/legs_all.jsonl` (rows with `RSHYDS`) | Yes | real placed Kalshi rushing legs |
| `research/claude_architect/reports/CLA-108_scripts/kx16.jsonl` | Yes | Kalshi Week 16 rushing ladder (bid and ask, one snapshot) |

### 1.3 Not verified

- **The true yards-before-contact column.** The catalog audit read PFR files from a folder outside this repo; listing that folder was refused in this session and I did not look for another route. Web access was not used. Every conclusion about "yards before contact" is therefore a conclusion about the twins in section 2.
- **Whether the twins track the true stat.** I could only check them against the PFF run-block snapshot (section 4.1), not against PFR.
- **Kalshi price history for rushing rungs.** One weekend snapshot exists; there is no settled panel of rushing asks, so "does the ask already price this" has only the thin check in section 5.6.
- **Dabble.** `research/freebuff_runs/dabble_hedge_legs.csv` has 8 rows mentioning rushing. No Dabble test was possible.

---

## 2. Exact feature definitions

All windows are **strictly prior**: only games of the same season played before the leg's week. Everything is known by the Tuesday before the game.

### 2.1 Multi-season twins (weekly files, 2020–2026; `cla136_build.py` section 1)

Rows: position RB or FB with at least one carry (9,270 player-games, 3,842 team-games). Window: the team's last 8 same-season games, at least 3. Prefix `o_` is the offence, `d_` is what the opposing defence allowed to running backs, `m_` is `o_ + d_` (matchup sum).

| Feature | Definition | League level 2020–26 |
|---|---|---|
| `o_ypc8`, `d_ypc8`, `m_ypc8` | RB yards / RB carries | 4.29 |
| `o_fd8`, `d_fd8`, `m_fd8` | RB rushing first downs / carries | 0.227 |
| `o_epa8`, `d_epa8`, `m_epa8` | RB rushing EPA / carries | −0.058 |
| `o_x10_8` | RB runs of 10+ yards / carries (explosive rate) | 0.101 |
| `o_grind8`, `d_grind8`, `m_grind8` | (first downs − runs of 10+) / carries: first downs earned on short gains | 0.126 |
| `mate_ypc8`, `m_mate8` | yards per carry of the player's **team-mates only** in the window (at least 20 team-mate carries): the line and scheme with the back's own talent removed | 4.20 |

Player-level, same window on the player's own carries, at least 30 carries (`cla136_followup.py`):

| Feature | Definition |
|---|---|
| `pl_nx8` | (yards − 10·(runs of 10–19) − 20·(runs of 20+)) / (carries − runs of 10+): an upper bound on yards per non-explosive carry |
| `pl_expdep8` | (10·(runs of 10–19) + 20·(runs of 20+)) / yards: a lower bound on the share of yards from explosive runs |
| `pl_x10_8`, `pl_grind8` | player versions of the explosive and grind rates |

### 2.2 Play-level twins (2026 play-by-play only; `cla136_build.py` section 2)

Plays: `rush_attempt = 1`, `qb_kneel = 0`, `qb_scramble = 0`, `two_point_attempt = 0`, rusher is an RB or FB (10,274 carries, 456 team-games). The play-by-play reproduces the weekly file's carries and yards on 99.9% of 839 matched panel rows.

| Feature | Definition | 2026 league level |
|---|---|---|
| stuff | carry gaining 0 yards or fewer (first contact at or behind the line) | 17.2% of carries |
| line yards | Football Outsiders weights: losses ×1.2, 0–4 yards ×1.0, yards 5–10 ×0.5, beyond 10 ×0 | 2.91 per carry |
| open-field yards | yards − line yards (credited to the back) | 1.24 per carry |
| `po_stuff8`, `po_ly8`, `po_ofy8` | offence, last 8 games | |
| `pd_stuff8`, `pd_ly8` | allowed by the opposing defence, last 8 games | |
| `pm_stuff8`, `pm_ly8` | offence + defence | |
| `pl_stuff`, `pl_ly`, `pl_ofy` | the back's own season-to-date rates before this week, at least 30 carries | 0.170, 2.94, — |

### 2.3 True feature, for when the file is mirrored

`ybc_att8 = Σ rushing_yards_before_contact / Σ carries` and `yac_att8 = Σ rushing_yards_after_contact / Σ carries` over the player's last 8 same-season games (at least 30 carries); `ybc_share8 = ybc / (ybc + yac)`; team and defence versions summed over running backs. These slot into the same scripts as extra entries of `FEATS`.

---

## 3. Method

- **Panel.** 6,997 eligible running-back games 2020–2026 from CLA-108 (`rb.jsonl`). Seasons 2020–2021 (1,815 rows) are training only; test seasons are 2022–2026 (1,092 / 1,091 / 1,091 / 1,053 / 855 rows; 104 season-weeks).
- **Baseline.** One logistic regression per rung (20, 25, 30, 40, 50, 60, 75, 100, 125, 150 rushing yards) on 17 as-of features already used by earlier briefs: recent carries (`vol4`, `vol8`), mean / median / max yards over the last 8 (`m8`, `md8`, `mx8`), carry share, snap share and trend, own yards per carry, closing spread and total, implied team total, opponent rush yards and yards per carry allowed, vacated carries, home, indoor. Fit on all seasons before the test season, scored on the test season.
- **Augmented model.** The same fit plus one twin (standardised on the training seasons; missing values set to the training mean), and an `ALL` model with seven twins.
- **Leg classes** (one leg per player-game, chosen by the baseline):

| Class | Leg | Selection |
|---|---|---|
| F90 / F85 / F80 | YES floor | highest rung among 20–60 with baseline probability ≥ 0.90 / 0.85 / 0.80 |
| C90 / C95 | NO ceiling | lowest rung among 50–150 with baseline NO probability ≥ 0.90 / 0.95 |
| B100 / B125 | right-tail breakout | every row, YES at 100+ / 125+ |

- **Tests.** (a) Change in Brier score from adding the twin, with a week-clustered standard error. (b) Slope of the leg residual (hit minus baseline probability) on the standardised twin, in points of hit rate per standard deviation, week-clustered, plus the sign by season. (c) Tercile hit rates with cut points taken from the training seasons. (d) A swap test: re-select legs with the augmented model and compare the legs it adds with the legs it drops.
- **2026 play-level twins** exist for one season only, so they are tested as residual slopes and tercile contrasts on the 2026 test fold (baseline trained on 2020–2025), with week- and player-clustered errors, split halves, fixed thresholds and an expanding-cut veto.
- **Multiple testing.** Section 5.1 runs 105 slope tests, section 5.3 runs 77. A Bonferroni bar is about |z| 3.5 and 3.4. I report raw z and say where the bar is missed.

### 3.1 Baseline calibration (all 51,820 rung-rows, out of sample)

| Baseline probability | n | Mean predicted | Realised | Brier |
|---|---:|---:|---:|---:|
| 0.00–0.02 | 7,823 | 0.008 | 0.009 | 0.0088 |
| 0.02–0.05 | 4,712 | 0.034 | 0.032 | 0.0311 |
| 0.05–0.10 | 4,727 | 0.074 | 0.069 | 0.0640 |
| 0.10–0.20 | 6,427 | 0.147 | 0.144 | 0.1221 |
| 0.20–0.35 | 7,173 | 0.271 | 0.272 | 0.1962 |
| 0.35–0.50 | 5,482 | 0.422 | 0.439 | 0.2441 |
| 0.50–0.65 | 4,640 | 0.574 | 0.576 | 0.2423 |
| 0.65–0.80 | 4,513 | 0.727 | 0.738 | 0.1921 |
| 0.80–0.85 | 1,629 | 0.825 | 0.836 | 0.1370 |
| 0.85–0.90 | 1,746 | 0.876 | 0.868 | 0.1143 |
| 0.90–0.95 | 1,841 | 0.925 | 0.913 | 0.0799 |
| 0.95–1.00 | 1,107 | 0.968 | 0.950 | 0.0473 |
| all | 51,820 | 0.335 | 0.337 | 0.1286 |

The baseline is about 1.2–1.8 points overconfident above 0.90, which matters for reading the floor tables: a "92% floor" is really about 91%.

### 3.2 Leg classes under the baseline

| Class | Legs | Hit rate | Expected | Brier | Rung mix |
|---|---:|---:|---:|---:|---|
| F90 | 1,302 | 90.7% | 91.9% | 0.0846 | 20+: 407, 25+: 366, 30+: 354, 40+: 133, 50+: 37, 60+: 5 |
| F85 | 1,828 | 86.7% | 87.9% | 0.1157 | 20+: 445, 25+: 445, 30+: 562, 40+: 247, 50+: 93, 60+: 36 |
| F80 | 2,212 | 83.5% | 83.7% | 0.1376 | |
| C90 (NO) | 5,059 | 93.1% | 93.2% | 0.0640 | 50: 576, 60: 616, 75: 967, 100: 1,287, 125: 1,260, 150: 353 |
| C95 (NO) | 4,836 | 96.8% | 96.8% | 0.0312 | |
| B100 | 5,182 | 9.3% | 9.5% | 0.0763 | |
| B125 | 5,182 | 3.7% | 4.0% | 0.0341 | |

F90 by season: 2022 88.1% (243 legs), 2023 91.3% (240), 2024 90.2% (286), 2025 90.4% (293), 2026 93.8% (240).

---

## 4. Are the twins measuring blocking, and do they persist?

### 4.1 Cross-check against the PFF run-block grade (descriptive; single snapshot, 32 teams, 2026 to date)

Team grade = offensive linemen's `grades_run_block` weighted by run-block snaps.

| 2026 team rate (running backs) | Pearson r | Spearman |
|---|---:|---:|
| share of carries gaining 4+ | 0.67 | 0.66 |
| line yards per carry | 0.62 | 0.63 |
| EPA per carry | 0.56 | 0.56 |
| stuff rate | −0.46 | −0.53 |
| tackle-for-loss rate | −0.47 | −0.47 |
| yards per carry | 0.42 | 0.42 |
| first downs per carry | 0.36 | 0.33 |
| open-field yards per carry | 0.16 | 0.19 |
| explosive (10+) rate | 0.16 | 0.12 |

Line yards and the 4+ share track graded blocking; open-field and explosive yards do not. That is the split the catalog wants (before contact versus after), so the play-level twins are reasonable stand-ins. Raw yards per carry is a weaker one.

Player-level, 2026 (518 as-of rows): the weekly-file bound `pl_nx8` correlates 0.81 with the play-level line yards and −0.57 with the stuff rate; `pl_expdep8` correlates 0.65 with open-field yards. So `pl_nx8` is a usable multi-season stand-in for line yards, and a weaker one for the stuff rate.

### 4.2 Persistence (first 8 games against the rest of the season)

| Rate per carry | Offence r | Defence r | n |
|---|---:|---:|---:|
| yards (weekly, 2020–26) | 0.30 | 0.33 | 224 team-seasons |
| first downs | 0.36 | 0.25 | 224 |
| EPA | 0.34 | 0.24 | 224 |
| explosive rate | 0.26 | 0.30 | 224 |
| stuff rate (2026) | 0.42 | 0.49 | 32 teams |
| line yards (2026) | 0.46 | 0.55 | 32 |
| open-field yards (2026) | 0.10 | 0.28 | 32 |

Line yards and stuff rate are the most stable parts of a rushing attack; open-field yards are close to noise for the offence.

### 4.3 Game-to-game predictive power

The correlation between the as-of 8-game twin and the same rate in the next game is small: offence stuff rate 0.17, offence line yards 0.19, defence line yards 0.09, defence stuff rate −0.02 (360 team-games, 2026); offence yards per carry 0.13, defence 0.11 (3,170 team-games, 2020–26). A feature that explains 1–4% of next-game variance in efficiency cannot move a floor that is mostly decided by carries. This is the mechanical reason for the nulls in 5.1.

---

## 5. Results

### 5.1 Team-level twins, five test seasons (YES floors, NO ceilings, breakouts)

Slope = points of leg hit rate per one standard deviation of the twin, beyond the baseline. ΔBrier = augmented minus baseline (negative is better). Standard errors are week-clustered.

**F90 — YES floors at 90%+ (1,302 legs; hit 90.7%, expected 91.9%)**

| Twin | ΔBrier ± SE | Slope ± SE (points) | z | Positive seasons |
|---|---|---|---:|---:|
| `m_ypc8` | +0.00006 ± 0.00006 | −0.4 ± 0.8 | −0.5 | 4 of 5 |
| `m_mate8` (team-mates only) | 0.00000 ± 0.00008 | −1.2 ± 0.8 | −1.4 | 1 of 5 |
| `m_fd8` | −0.00004 ± 0.00003 | +0.7 ± 0.7 | 0.9 | 4 of 5 |
| `m_epa8` | +0.00001 ± 0.00002 | +0.4 ± 0.7 | 0.5 | 4 of 5 |
| `m_grind8` | −0.00008 ± 0.00007 | +1.5 ± 0.7 | 2.2 | 5 of 5 |
| `o_grind8` | −0.00018 ± 0.00013 | +2.1 ± 0.7 | 2.9 | 4 of 5 |
| `d_ypc8` | −0.00008 ± 0.00005 | −0.5 ± 0.7 | −0.8 | 3 of 5 |
| `ALL` (7 twins) | −0.00033 ± 0.00021 | — | — | — |

**F85 (1,828 legs; 86.7% vs 87.9%)**: `m_ypc8` +0.3 ± 0.8 (z 0.4); `m_mate8` −0.1 ± 0.8; `m_fd8` +0.9 ± 0.7 (1.2); `m_grind8` +1.4 ± 0.8 (1.8); `o_grind8` +1.9 ± 0.9 (2.1); `ALL` ΔBrier −0.00009 ± 0.00027.

**C90 — NO ceilings at 90%+ (5,059 legs; 93.1% vs 93.2%)**

| Twin | ΔBrier ± SE | Slope ± SE (points) | z |
|---|---|---|---:|
| `m_ypc8` | +0.00008 ± 0.00003 (worse) | −0.1 ± 0.3 | −0.3 |
| `m_mate8` | +0.00008 ± 0.00004 | +0.5 ± 0.3 | 1.4 |
| `m_fd8` | +0.00003 ± 0.00005 | −0.6 ± 0.3 | −2.0 |
| `m_epa8` | +0.00002 ± 0.00006 | −0.4 ± 0.3 | −1.5 |
| `m_grind8` | +0.00002 ± 0.00004 | −0.7 ± 0.4 | −1.9 |
| `ALL` | +0.00010 ± 0.00010 | — | — |

**C95 (4,836 legs; 96.8% vs 96.8%)**: `m_fd8` −0.9 ± 0.3 (z −3.0), `m_epa8` −0.7 ± 0.3 (−2.7), `m_grind8` −0.8 ± 0.3 (−2.7), `m_ypc8` −0.3 ± 0.3 (−1.3); ΔBrier for all of them within ±0.00004; `ALL` −0.00001 ± 0.00005.

**B100 (5,182 rows; 9.3% vs 9.5%)**: `d_fd8` +1.0 ± 0.4 (z 2.7), `d_epa8` +1.0 ± 0.4 (2.5), `m_epa8` +0.9 ± 0.4 (2.4), `m_ypc8` +0.5 ± 0.4 (1.4), `m_mate8` +0.1 ± 0.4; ΔBrier for every twin between −0.00006 and +0.00006; `ALL` +0.00002 ± 0.00019.
**B125 (3.7% vs 4.0%)**: `o_grind8` +0.7 ± 0.3 (2.6), `m_grind8` +0.5 ± 0.3 (2.2); `ALL` 0.00000 ± 0.00016.

**Tercile buckets (cut points from the training seasons)**

| Class × twin | Bottom third | Middle | Top third |
|---|---|---|---|
| F90 × `m_ypc8` | 284 legs: 91.5% (exp 91.8%) | 338: 91.1% (91.8%) | 504: 91.1% (91.9%) |
| F90 × `m_mate8` | 380: 92.6% (92.0%) | 283: 90.5% (91.8%) | 303: 90.4% (91.7%) |
| F90 × `m_grind8` | 409: 89.2% (91.8%) | 357: 90.2% (91.8%) | 360: 94.4% (92.0%) |
| F85 × `m_grind8` | 571: 84.9% (87.9%) | 516: 85.7% (87.9%) | 480: 89.8% (87.9%) |
| C90 × `m_grind8` | 1,549: 94.6% (93.2%) | 1,408: 93.3% (93.2%) | 1,282: 92.4% (93.2%) |
| C90 × `m_ypc8` | 1,483: 93.5% (93.2%) | 1,319: 94.2% (93.2%) | 1,437: 92.8% (93.2%) |
| B100 × `m_ypc8` | 1,484: 6.4% (7.4%) | 1,334: 8.1% (9.1%) | 1,532: 13.6% (12.5%) |

**Swap test.** Re-selecting floors with the `ALL` model: 1,335 legs at 90.6% against the baseline's 1,302 at 90.7%; the 352 legs it added hit 89.5%, the 319 it dropped hit 89.7%. With `m_grind8` alone: 137 added at 89.1%, 136 dropped at 90.4%. For C90: 5,044 legs at 93.1% against 5,059 at 93.1%. Re-selection buys nothing.

**Reading.**
- The yards-per-carry twins, including the team-mates-only version that isolates the line, are flat on every class. This is the cleanest "line quality" proxy available over five seasons and it does nothing for a 90% floor.
- Of 112 Brier comparisons, one improved at 2 standard errors (`d_ypc8` on B125) and eight worsened.
- 18 of 105 slopes pass |z| 2, more than the 5 expected by chance, and they line up in one direction: where the offence and the opposing defence produce more first downs on short gains (`grind`, `fd`, `epa`), running backs gain a little more than the baseline expects at every rung (floors +1.5 to +2.1 points per standard deviation, ceilings −0.7 to −0.9, breakouts +0.5 to +1.0). No single test reaches the Bonferroni bar (largest |z| 2.96), and the effect is too small to show up in Brier or in the swap test. I read it as a small real under-reaction in the baseline to run-success rate, not as a usable leg filter.

### 5.2 Player-level multi-season twins (`cla136_followup.py`, section E)

| Class | Twin | Slope ± SE (points) | z (week / player clusters) | By season 2022→2026 |
|---|---|---|---|---|
| F90 (1,169 legs with the twin) | `pl_nx8` | +0.8 ± 1.3 | 0.7 / 0.7 | +3.5, −3.2, +3.2, +3.2, +1.4 |
| F90 | `pl_grind8` | +2.3 ± 1.0 | 2.3 / 2.1 | +5.2, −2.2, +0.3, +2.7, +3.8 |
| F90 | `pl_expdep8` | −1.3 ± 1.1 | −1.3 / −1.2 | −5.2, −0.2, −1.7, +0.8, +1.2 |
| F90 | `pl_x10_8` | −0.9 ± 1.0 | −0.9 / −0.9 | |
| F85 (1,609) | `pl_nx8` | +1.2 ± 1.1 | 1.1 / 1.4 | |
| F85 | `pl_grind8` | +1.8 ± 1.1 | 1.7 / 1.5 | |
| F80 (1,925) | `pl_grind8` | +2.3 ± 1.0 | 2.3 / 2.3 | |
| C90 (3,274) | all four | −0.4 to −0.6 | −1.0 to −1.6 | |
| B100 (3,390) | all four | +0.3 to +0.4 | 0.6 to 0.8 | |

F90 terciles: `pl_nx8` bottom 252 legs 88.5%, middle 394 88.8%, top 523 93.1% (expected 91.8–92.0% in each); `pl_grind8` bottom 397 legs 88.4%, middle 413 92.0%, top 359 91.6%; `pl_expdep8` bottom 267 legs 92.1%, middle 458 90.8%, top 444 89.6%.

None of 28 Brier comparisons improved at 2 standard errors (two worsened). The direction is consistent with the hypothesis (backs who gain steadily hit floors more often than backs who live on long runs), the size is about 1–2 points per standard deviation, and it is not significant after allowing for the number of tests.

### 5.3 Play-level twins, 2026 only (`cla136_eval.py` section B; baseline trained on 2020–2025)

Low and high are in-sample terciles of the twin within the class.

| Class (legs) | Twin | Slope ± SE (points) | z (week) | Low third: hit (exp) | High third: hit (exp) |
|---|---|---|---:|---|---|
| F90 (209) | `pl_stuff` | −6.1 ± 1.7 | −3.5 | 70 legs: 100.0% (92.0%) | 69: 85.5% (91.9%) |
| F90 (209) | `pl_ly` | +5.8 ± 2.5 | 2.3 | 70: 90.0% (91.7%) | 70: 94.3% (92.0%) |
| F90 (209) | `pl_ofy` | −0.9 ± 2.7 | −0.3 | 70: 91.4% | 70: 91.4% |
| F90 (197) | `po_stuff8` | −4.8 ± 1.6 | −3.0 | 66: 98.5% (91.7%) | 66: 89.4% (91.8%) |
| F90 (197) | `po_ly8` | +2.7 ± 2.3 | 1.2 | 66: 95.5% | 66: 93.9% |
| F90 (197) | `pd_stuff8` | +2.5 ± 1.6 | 1.6 | 66: 87.9% | 66: 95.5% |
| F85 (276) | `pl_stuff` | −7.5 ± 2.0 | −3.7 | 92: 94.6% (88.0%) | 92: 80.4% (87.9%) |
| F85 (276) | `pl_ly` | +6.1 ± 2.5 | 2.5 | 92: 82.6% | 92: 91.3% |
| F85 (267) | `po_stuff8` | −4.4 ± 1.9 | −2.4 | 89: 93.3% | 89: 84.3% |
| F80 (313) | `pl_stuff` | −9.2 ± 2.3 | −4.0 | 105: 91.4% (84.3%) | 103: 73.8% (83.9%) |
| C90 (492) | `pl_stuff` | +0.8 ± 1.6 | 0.5 | 164: 90.2% | 164: 91.5% |
| C90 (492) | `pl_ofy` | −2.2 ± 1.6 | −1.4 | 164: 93.9% | 164: 86.6% |
| C90 (660) | `pd_stuff8` | +2.3 ± 0.8 | 2.8 | 224: 90.2% (93.2%) | 220: 95.0% (93.0%) |
| C90 (660) | `pd_ly8` | −1.9 ± 0.6 | −2.9 | 221: 95.5% (93.0%) | 218: 90.8% (93.2%) |
| C95 (632) | `pm_ly8` | −1.0 ± 0.4 | −2.9 | 213: 98.1% | 211: 96.2% |
| B100 (518–684) | all eleven | | under 1.8 | | |

14 of 77 slopes pass |z| 2 and four pass 3 (about 3.5 and 0.2 expected by chance). With only 14 week-clusters, a z of 3.5–4.0 corresponds to p of roughly 0.002–0.004, short of the Bonferroni bar of 0.00065.

**Robustness of the player stuff-rate result (`cla136_followup.py`, section F)**

| | F90 | F85 | F80 | C90 | C95 |
|---|---:|---:|---:|---:|---:|
| Legs / players / weeks | 209 / 35 / 14 | 276 / 42 / 14 | 313 / 46 / 14 | 492 / 75 / 14 | 463 / 75 / 14 |
| Slope, points per SD | −6.1 | −7.5 | −9.2 | +0.8 | +0.4 |
| z, week clusters | −3.5 | −3.7 | −4.0 | 0.5 | 0.6 |
| z, player clusters | −2.4 | −2.5 | −3.4 | 0.6 | 0.6 |
| Slope, weeks 1–10 | −5.2 (126 legs) | −8.5 (160) | −11.5 (175) | +2.7 | 0.0 |
| Slope, weeks 11–16 | −8.8 (83) | −5.1 (116) | −4.2 (138) | −1.1 | +0.8 |
| Slope with volume, median yards, own yards per carry and carry share as controls (z, player clusters) | −7.6 (−2.5) | −7.8 (−2.6) | −10.2 (−3.5) | +0.3 (0.2) | +0.6 (0.7) |
| Stuff rate under 15%: legs, hit (expected) | 98, 98.0% (91.9%) | 118, 93.2% (87.9%) | 130, 90.8% (84.2%) | 162, 90.1% (93.4%) | 145, 95.9% (96.8%) |
| 15% to 20% | 80, 90.0% (91.8%) | 109, 87.2% (87.8%) | 124, 79.8% (84.0%) | 203, 95.1% (93.5%) | 196, 97.4% (96.8%) |
| 20% or more | 31, 87.1% (92.0%) | 49, 79.6% (87.9%) | 59, 74.6% (83.9%) | 127, 90.6% (93.1%) | 122, 96.7% (96.7%) |
| Expanding-cut veto, weeks 8–16: kept | 103, 96.1% (91.8%) | 138, 89.1% (87.8%) | 157, 82.8% (84.1%) | 249, 94.8% | 234, 97.4% |
| Expanding-cut veto: vetoed | 25, 84.0% (92.0%) | 38, 81.6% (87.7%) | 50, 78.0% (84.0%) | 115, 90.4% | 112, 96.4% |

The expanding-cut veto is the fully as-of version: a leg is vetoed when the back's stuff rate is above the two-thirds point of all as-of values seen in earlier weeks of 2026.

The misses are spread across players: in the F85 top third (92 legs, 24 backs, 18 misses) the largest contributors are Ashton Jeanty (2 hits in 6), Saquon Barkley (3 of 5) and Jonathan Taylor (6 of 8), while Jahmyr Gibbs (10 of 11) and Derrick Henry (9 of 10) sit in the same third and mostly hit.

**Reading.** In 2026 a high stuff rate marked the backs whose "safe" floors were not safe, and it did so beyond volume, median yards and yards per carry. Mechanism (hypothesis): at the same average, a back who is hit at the line more often gets his yards from fewer long runs, so his left tail is fatter than a model built on means and medians assumes. Against that: one season, a block of 77 tests, in-sample scaling for the slope, and a five-season analogue (5.2) at one fifth to one third of the size. The 2026 size is almost certainly inflated.

For ceilings the player twins do nothing. The two defence twins that moved 2026 ceilings (`pd_stuff8`, `pd_ly8`) have no five-season counterpart: `d_ypc8` on C90 is −0.0 ± 0.3 points (z −0.1). I treat them as noise until a second season agrees.

### 5.4 Tail-total and spread boosters (`cla136_eval.py` section D)

Legs from CLA-086 (`CLA-086_scripts/README.md:45`): TC = total stays at or under close + k, TF = total over close − k, SF = favourite's margin at or under spread + k, SD = favourite does not lose by k or more. Game twins: `G_*` = both teams' matchup sums added (run efficiency of the whole game), `D_*` = absolute difference between the two matchups (rushing mismatch). 2020–2026, 1,585 games with both teams' twins; 2026 play-level twins on 180 games.

| Group | Legs | Hit | Expected | Brier | `G_ypc` slope ± SE (z) | `G_fd` | `G_epa` | `D_ypc` |
|---|---:|---:|---:|---:|---|---|---|---|
| TC | 6,340 | 93.5% | 93.5% | 0.0604 | +0.5 ± 0.6 (0.8) | +0.6 (1.0) | +0.7 (1.1) | +0.4 (0.8) |
| TF | 4,755 | 92.5% | 91.1% | 0.0689 | −0.5 ± 0.5 (−1.0) | −0.8 (−1.4) | −0.2 (−0.5) | +0.2 (0.3) |
| SF | 6,340 | 95.5% | 94.4% | 0.0422 | −0.5 ± 0.4 (−1.2) | −0.1 (−0.2) | −0.3 (−0.8) | −0.5 (−1.2) |
| SD | 6,340 | 96.1% | 96.0% | 0.0362 | −0.1 ± 0.4 (−0.2) | −0.5 (−1.1) | −0.4 (−0.9) | −0.3 (−0.8) |
| TC, base ≥ 0.90 | 4,755 | 94.9% | 95.1% | 0.0484 | +0.3 (0.5) | +0.4 (0.8) | +0.5 (0.9) | +0.4 (0.8) |
| TF, base ≥ 0.90 | 3,170 | 94.5% | 93.5% | 0.0514 | −0.9 (−1.7) | −1.2 (−2.3) | −0.5 (−1.1) | −0.1 (−0.1) |
| SF, base ≥ 0.90 | 4,755 | 97.1% | 96.1% | 0.0284 | −0.4 (−1.0) | −0.1 (−0.3) | −0.2 (−0.6) | 0.0 (−0.1) |
| SD, base ≥ 0.90 | 5,745 | 96.9% | 96.7% | 0.0292 | 0.0 (0.0) | −0.6 (−1.4) | −0.3 (−0.9) | −0.1 (−0.4) |

- One of 64 slopes passes |z| 2 (TF at 90%+ on `G_fd`: bottom third 95.1%, top third 92.5%, 1,058 and 1,056 legs). That is what chance delivers.
- 2026 play-level game twins (180 games): the largest is TC on game line yards, +2.8 ± 1.4 points (z 2.0; bottom third 92.1%, top third 97.5%, 240 legs each); stuff rate is under 1.3 everywhere.
- Walk-forward shift model (fit on earlier seasons, test 2022–2026, 12 group × twin combinations, 3,381–4,508 legs each): Brier change between −0.00004 and +0.00009; none improves by more than one standard error.

**Verdict for boosters: REJECT.** Rushing-efficiency twins carry no information about extreme totals or spreads beyond the closing line.

### 5.5 Real placed Kalshi rushing legs

`research/loss_autopsy/legs_all.jsonl` holds 36 rushing rows, 25 unique leg-sides (Dec 21 and Dec 25). Sixteen belong to running backs with an as-of stuff rate; all sixteen sit between 0.094 and 0.179, so the 20% flag would not have fired once. The six YES floors on those backs (Stevenson 25+ Protected at 90¢, Walker 70+, Corum 40+ twice and 50+, Wilson 40+) all hit. Three NO ceilings missed (Stevenson NO 70, Wilson NO 90 and NO 100); neither back is a high-stuff or a low-stuff outlier. **No real-leg test is possible yet.**

### 5.6 Is it already in the Kalshi price? (`cla136_price_check.py`)

Model-free check on the Week 16 ladder snapshot: "floor depth" = rung priced at 75¢ divided by rung priced at 45¢, for 26 backs with tight quotes (width 8¢ or less). Depth is driven by workload (r = 0.84 with recent carries). Against the season-to-date stuff rate: Spearman −0.26, and −0.0005 ± 0.0073 (t = −0.1) once carries are controlled. So there is no sign that the ladder's shape prices the stuff rate, but 26 backs in one snapshot cannot rule it out. One ladder (Atlanta, initial B, Robinson) matched two backs; treat the sample as 25.

---

## 6. Verdict by pipeline

| Pipeline | Verdict | Basis |
|---|---|---|
| 90%+ YES rushing floors, Protected (*PROT) | **SHADOW** the player stuff-rate flag; no live effect | 2026: flagged floors 84–87% against 96–98% unflagged (5.3); five-season analogue same sign, a third of the size (5.2) |
| NO ceilings | **REJECT** | player twins null in 2026 and over five seasons; defence twins single-season only |
| Right-tail breakouts (100+ / 125+) | **REJECT** | slopes of +0.5 to +1.0 points, no Brier gain, no change to the CLA-108 conclusions |
| Tail-total and spread boosters | **REJECT** | 5.4 |
| Dabble 16-leg | **Not testable / no change** | no graded Dabble rushing legs on disk; slips stay at exactly 16 legs |
| Combo multiplier efficiency | No change | the flag swaps one player for another at the same class of rung; leg count and multiplier are unaffected |
| Pre-bet and post-mortem audit | **Log only** | add the fields in section 7 to audit output; no block, no warning that stops a ticket |
| The exact catalog feature (PFR yards before contact) | **HOLD, blocked on data** | not on disk; see 8.1 |

Standing rules are unchanged: Protected Picks stay enabled on every Kalshi parlay and *PROT stays mandatory on every YES player prop. If the shadow flag is ever promoted, its action is "switch to a different player", never "move to a tighter rung on the same player", in line with the exposure-cap rule.

---

## 7. Shadow specification

### 7.1 Flags (version `cla136-v0`)

```
stuff_veto   = (pl_stuff_car >= 30) and (pl_stuff >= 0.20)        # YES rushing floors only
stuff_clean  = (pl_stuff_car >= 30) and (pl_stuff <  0.15)
grind_low    = (o_grind8 + d_grind8) < 0.2296                     # bottom third of m_grind8 on 2020-2025 panel rows; recompute each season
```

`stuff_veto` is the only flag with an attached shadow action. `stuff_clean` and `grind_low` are logged for analysis. In 2026, 24.9% of as-of player rows (backs with 30+ prior carries) had a stuff rate of 20% or more and 34.4% were under 15%, so the veto would touch about one rushing floor in four.

### 7.2 Prototype (reference implementation is `CLA-136_scripts/cla136_build.py`, section 2)

```python
def player_stuff_asof(pbp, rb_ids, season, week):
    """pbp: nflverse play-by-play rows of `season`. Returns {player_id: (carries, stuff_rate, line_yards_per_carry)}
    using only plays from weeks before `week`."""
    r = pbp[(pbp.week < week) & (pbp.rush_attempt == 1) & (pbp.qb_kneel == 0) & (pbp.qb_scramble == 0)
            & (pbp.two_point_attempt == 0) & pbp.rusher_player_id.isin(rb_ids)]
    y = r.yards_gained.astype(float)
    ly = np.where(y < 0, 1.2 * y, np.where(y <= 4, y, np.where(y <= 10, 4 + 0.5 * (y - 4), 7.0)))
    g = pd.DataFrame(dict(pid=r.rusher_player_id, car=1, stuff=(y <= 0).astype(int), ly=ly)).groupby('pid').sum()
    return {p: (int(v.car), v.stuff / v.car, v.ly / v.car) for p, v in g.iterrows()}

def cla136_shadow(leg, feats):
    """leg: a candidate Kalshi leg dict; feats: output of player_stuff_asof plus team twins. Never blocks."""
    out = dict(flag_version='cla136-v0', flag_stuff_veto=False, action_shadow='none', action_live='none')
    if leg['sport'] != 'nfl' or 'RSHYDS' not in leg['market'] or leg['side'] != 'yes':
        return out
    car, stuff, ly = feats.get(leg['player_id'], (0, None, None))
    if car >= 30 and stuff is not None and stuff >= 0.20:
        out.update(flag_stuff_veto=True, action_shadow='switch_player')   # shadow only; a different back, same *PROT market
    return out
```

Inputs must come from the play-by-play as it stood before the leg's game week (the backfill refresh the morning after each game is early enough). The function reads a CSV, not a database.

### 7.3 Shadow-output schema (one JSON line per candidate rushing leg per run)

| Field | Type | Note |
|---|---|---|
| `ts_utc` | string | time the row was written |
| `flag_version` | string | `cla136-v0` |
| `game_id`, `kickoff_utc`, `season`, `week` | | nflverse game id |
| `player_id`, `player`, `team`, `opp` | | nflverse player id |
| `ticker`, `market`, `side`, `rung` | | e.g. `KXNFLRSHYDSPROT`, `yes`, 25 |
| `protected` | bool | must be true for every YES leg |
| `bid`, `ask`, `mid`, `quote_width` | number | at decision time; analyse only rows with width under 5¢ |
| `p_base` | number | the production probability used for the leg |
| `pl_stuff`, `pl_stuff_car`, `pl_ly`, `pl_ofy` | number | section 2.2, as-of |
| `po_stuff8`, `pd_stuff8`, `po_ly8`, `pd_ly8` | number | team twins |
| `o_grind8`, `d_grind8`, `pl_grind8`, `pl_nx8` | number | weekly-file twins |
| `ybc_att8`, `yac_att8`, `ybc_src` | number / string | null and `none` until the PFR file is mirrored |
| `asof_max_game_date` | string | latest game date included in the features (leak guard) |
| `flag_stuff_veto`, `flag_stuff_clean`, `flag_grind_low` | bool | |
| `action_shadow`, `action_live` | string | `switch_player` or `none`; `action_live` is always `none` |
| `placed` | bool | whether the leg went on a real ticket |
| `result`, `actual_yards`, `graded_at` | | filled by grading |

Suggested path: `research/shadow/cla136_ybc_shadow.jsonl`, append-only.

---

## 8. Promotion criteria

### 8.1 Step 1 — get the real column (data ticket, about an hour)

Mirror nflverse `pfr_advstats/advstats_week_rush_{2018..2026}.csv` into the repo (for example `data/raw/nfl_v2/pfr_advstats/`), add `ybc_att8`, `yac_att8`, `ybc_share8` to `cla136_build.py`, add them to `FEATS` in `cla136_eval.py`, and re-run. Also report the correlation between the play-level stuff rate and PFR yards before contact per carry in 2026; if it is weaker than −0.4, the twins in this report were poor stand-ins and the conclusions above should be re-read.

### 8.2 Step 2 — promote the floor flag only if all of these hold

1. **Walk-forward, true column or stuff rate, at least four test seasons:** flagged F90 legs (top third by a cut taken from earlier seasons) hit at least 4 points below unflagged legs, player-clustered z at or below −2.6, same sign in at least four of five seasons.
2. **Calibration:** adding the feature improves Brier on F90 and F85 combined by at least 2 standard errors.
3. **Forward shadow on real quotes:** at least 60 flagged Protected rushing floor legs graded over at least 8 slate weeks, flagged legs hitting at least 3 points below their mean ask while unflagged legs hit at or above theirs (quotes under 5¢ wide only).
4. **No harm:** C90 and C95 Brier no worse than +1 standard error.

Power: with five test seasons (about 1,300 F90 legs, 430 flagged) criterion 1 detects a true gap of about 6 points at 80% power. The 2026 gap was 9–15 points; a shrunken 3-point gap would not pass, and at that size the flag is not worth a rule.

### 8.3 Close the item if

After step 1 the true-column slope on F90 is inside ±1 point per standard deviation with a standard error of 1 point or less, or the 2027 season's shadow rows show flagged floors hitting within 2 points of unflagged ones over 60 or more flagged legs.

---

## 9. Limitations

- The exact stat was not tested. The twins correlate with graded run blocking (4.1) but were never compared with PFR yards before contact.
- The play-level result rests on one season. Slopes in 5.3 use 2026-wide scaling and in-sample terciles; the fixed 15% / 20% thresholds were chosen after seeing the league mean of 17.2%. Only the expanding-cut veto row is fully as-of.
- The baseline is a per-rung logistic model built for this brief, not the production NFL model; it is 1–2 points overconfident above 0.90. A production model that already encodes volatility could absorb part of the stuff-rate effect.
- Leg classes are model-selected rungs, not Kalshi listings. Kalshi lists rushing rungs in 5- and 10-yard steps and the Protected floor seen in the ledger was 25+ at 90¢; no settled ask panel exists to score the flag against prices.
- Standard errors are clustered by week (104 clusters over five seasons, 14 in 2026) or by player; with 14 clusters the week-clustered z values are optimistic.
- Playoff weeks are in the 2020–2025 panel; 2026 runs through Week 16 (games to Dec 25).

---

## 10. Files

All under `research/claude_architect/reports/CLA-136_scripts/`. Run order: `cla136_build.py`, `cla136_eval.py`, `cla136_followup.py`, `cla136_price_check.py` (each under a minute; Python with pandas and scikit-learn; CSV and JSONL inputs only).

| File | Content |
|---|---|
| `cla136_build.py` | builds the twins and the panel |
| `cla136_eval.py` | walk-forward baseline and augmented fits, leg classes, 2026 play-level tests, validity, tail legs |
| `cla136_followup.py` | player-level multi-season twins, stuff-rate robustness, real placed legs |
| `cla136_price_check.py` | Kalshi Week 16 ladder shape against stuff rate |
| `panel.csv` | 6,997 running-back games with baseline features and every twin |
| `tg_ms.csv`, `tg_pbp26.csv`, `pl_pbp26.csv` | team-game twins 2020–26, team-game play-level twins 2026, player as-of play-level twins 2026 |
| `eval_ms.csv`, `eval_ms_terciles.csv`, `eval_ms_selection.csv` | section 5.1 |
| `eval_calibration.csv`, `eval_base_by_season.csv` | section 3 |
| `eval_pbp26.csv`, `eval_followup_stuff26.csv` | section 5.3 |
| `eval_followup_player_ms.csv`, `eval_followup_player_ms_terciles.csv` | section 5.2 |
| `eval_persistence.csv`, `eval_first_stage.csv`, `eval_pff_crosscheck.csv` | section 4 |
| `eval_tail.csv`, `eval_tail_wf.csv` | section 5.4 |
| `eval_followup_real_legs.csv`, `eval_price_check.csv` | sections 5.5 and 5.6 |
| `eval_stdout.txt`, `followup_stdout.txt` | full printed tables |
