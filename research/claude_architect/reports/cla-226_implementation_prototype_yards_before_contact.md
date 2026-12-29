# CLA-226 — Implementation Prototype: Yards Before Contact (catalog item NFL-10)

Written 2026-12-27 (PT). Research and prototype only: no database opened, no production file edited, no orders, no RFQs, no git writes. $0 at risk.
Prototype, tests, extracts and every program: `research/claude_architect/reports/CLA-226_scripts/` (start with its `README.md`).

## Executive summary

1. **A working shadow prototype exists and ran today, but not in Python.** The pipeline ran as jq programs: carry extraction, as-of features, flags and a shadow feed of 43 running backs for the 10 Week 16 games that had not kicked off at 5:59 AM PT. The Python port (`ybc_shadow.py`, 23 unit tests) was written against those outputs and **has never been executed**, because this runner refuses Python. Run the tests before using it.
2. **The exact stat is still not on disk.** No file in the repo carries yards before contact. The prototype computes it when the PFR weekly file is supplied (tested on a synthetic fixture) and otherwise falls back to the play-level stand-in from CLA-136: the back's **stuff rate** (share of his carries gaining zero yards or fewer, season to date, 30+ carries).
3. **The stand-in is computed correctly.** The as-of builder reproduces CLA-136's stored values on all 1,064 player-game rows (largest stuff-rate difference 0). A second, independent source (ESPN play text) matches the play-by-play stuff count in 424 of 432 player-games, so the feed can be refreshed the morning after a game without waiting for the play-by-play file.
4. **The CLA-136 floor signal replicates in direction under a different baseline, at lower confidence.** On 2026 YES rushing floors rated 87%+ by the CLA-081 model, backs with a stuff rate of 20% or more hit 84.9% (33 legs, rated 91.1%) and backs under 15% hit 98.1% (107 legs, rated 91.7%). Player-clustered z is −1.7; CLA-136 reported −2.4 to −3.4 with its own baseline.
5. **It does not yet improve probabilities walk-forward.** Fitting the bucket adjustment on earlier weeks and scoring later weeks moved Brier on those floors from 0.05692 to 0.05654 (change −0.00038, standard error 0.00023 to 0.00026). On NO ceilings the same adjustment made Brier worse.
6. **A four-season stand-in from the weekly files points the same way and is also not significant.** Floors on backs in the bottom third for yards per non-explosive carry hit 85.7% against a 90.7% rating (329 legs, 2023–2026); the top third hit 94.4% against 91.8%. Walk-forward Brier change −0.00035 ± 0.00030.
7. **Verdict: SHADOW only.** The feed logs the flag and a "switch to a different player" shadow action for Protected YES rushing floors; `promoted` is false on every row and the stake change is $0. No change to NO ceilings, tail-total or spread boosters, Dabble slips or combo sizing.
8. **This week the flag touches nothing live.** Twelve of the 43 backs are flagged. None of the 30 backs with a Kalshi ladder has a standard-series rung with a mid at 90¢ or above, and the snapshot holds no Protected tickers.
9. **What would settle it:** mirror the PFR weekly file (exact tier), rebuild the play-level table for 2021–2025 with a gzip reader, and collect 60 flagged Protected rushing floors on real quotes (section 9).

---

## 1. What ran and what did not

| Piece | Status |
|---|---|
| jq pipeline P1–P4 (carry rows, player-game aggregates, as-of builder, shadow feed) | Ran. Every number in this report comes from it. |
| Fixture checks T1–T3 (parser, as-of builder, feed invariants) | Ran; all outputs equal the hand-computed values. |
| Backtests B1–B4 | Ran. |
| `ybc_shadow.py`, `test_ybc_shadow.py` | **Not executed.** `python3 -c "print(1)"` was refused. The tests assert the jq outputs. |
| Exact yards before contact | **Not computed on real data.** The source file is not in the repo; fixture only. |
| Reading `play_by_play_2026.csv.gz` | Not possible here (no gzip reader). Per-game carry aggregates come from CLA-136's Python run of 2026-12-26 (`CLA-136_scripts/pl_pbp26.csv`). |

Terms used below. **Stuff**: a running-back carry gaining zero yards or fewer. **Line yards**: carry yards weighted as losses ×1.2, 0–4 yards ×1.0, 5–10 yards ×0.5, beyond 10 ×0 (credit to the blocking). **Open-field yards**: carry yards minus line yards. **F87**: a YES rushing-yards leg at a rung (25, 40, 50, 60, 75 yards) that the CLA-081 walk-forward model rates 87% or higher; **F75** is rated 75–87%; **C90 / C97** are NO legs rated 90%+ / 97%+; **B100** is YES at 100+ yards; **M50** is YES at 50+ for every back.

---

## 2. Data on disk and source tiers

| Tier | Source | In the repo? | Use in the prototype |
|---|---|---|---|
| `exact_ybc` | nflverse PFR `advstats_week_rush_{season}.csv` (`rushing_yards_before_contact`, `rushing_yards_after_contact`) | **No.** File-name searches for `*advstats*`, `*pfr*`, `*ngs_rush*` find nothing relevant | Builder computes `ybc_att8`, `yac_att8`, `ybc_share8` when rows carry the two columns; fixture only |
| `playlevel_twin` (play-by-play) | `data/_guardian_backfill/2026-12-26/nfl/play_by_play_2026.csv.gz` | Yes, gzip | Read by CLA-136; its per-game aggregates are the builder input for weeks 1–15 and four Week 16 games |
| `playlevel_twin` (play text) | `data/raw/grading/espn_nfl_*.json` and two backfill folders: 95 games, weeks 7–16 | Yes, jq-readable | Parsed here (P1, P2); validates the aggregates and covers games the play-by-play file lacks |
| weekly twin | `data/raw/nfl_week_2020..2025.csv`, backfill `nfl_week_2026.csv` (carries, yards, first downs, runs of 10+ and 20+) | Yes | `grind8`, `nx8` for 2020–2026; the only multi-season stand-in |
| paid context | `data/_guardian_paid_feeds/pff/2026-12-26/offense_blocking.csv` | Yes, one snapshot | Not used: a single snapshot contains results through Dec 26 and cannot be an as-of feature |

The PFF folder has five files (coverage, blocking, pass rush, passing, receiving) and no rushing-player file, so yards after contact cannot be taken from the paid feed either.

---

## 3. Exact feature definitions

All features use only games of the same season played **before** the target game's week.

| Field | Definition | Minimum sample |
|---|---|---|
| `carries_std` | the back's carries, season to date. Carries exclude kneel-downs, quarterback scrambles and two-point tries | — |
| `stuff_rate` | stuffs ÷ `carries_std` | 30 carries, else null |
| `stuff_rate_shrunk` | (stuffs + 40 × league rate) ÷ (carries + 40); league rate is the as-of running-back stuff rate (0.173 before Week 16) | 1 carry |
| `line_yards_att` | line yards ÷ carries | 30 carries |
| `open_field_yards_att` | (yards − line yards) ÷ carries | 30 carries |
| `off_stuff8`, `off_ly8` | the team's running backs, last 8 team games | 3 games |
| `def_stuff8`, `def_ly8` | allowed by the opponent's defence to running backs, last 8 games | 3 games |
| `grind8` | (rushing first downs − runs of 10+) ÷ carries, the back's last 8 games (weekly file) | 30 carries |
| `nx8` | (yards − 10 × runs of 10–19 − 20 × runs of 20+) ÷ (carries − runs of 10+): an upper bound on yards per non-explosive carry | 30 carries |
| `ybc_att8`, `yac_att8` | Σ yards before (after) contact ÷ Σ carries, the back's last 8 games | 30 carries in the window and both columns present in every window game |
| `ybc_share8` | Σ before ÷ (Σ before + Σ after) | as above |

Buckets and flags:

```
bucket = "thin"   if carries_std < 30
         "veto"   if stuff_rate >= 0.20
         "clean"  if stuff_rate <  0.15
         "mid"    otherwise

STUFF_VETO         bucket == veto            -> shadow action SWITCH_PLAYER on a YES rushing floor
STUFF_CLEAN        bucket == clean           -> logged
STUFF_SHRUNK_HIGH  carries >= 30 and stuff_rate_shrunk >= 0.19
NX_LOW             nx8    < 3.1429   (bottom third of all 2022-2025 as-of values)
GRIND_LOW          grind8 < 0.0984   (same)
THIN_CARRIES, STALE_WINDOW (did not play last week), UNDERDOG, NO_EXACT_YBC
```

The 0.15 and 0.20 cuts are CLA-136's; they were chosen after seeing the 2026 league mean (17.2%) and are in-sample for 2026. The 0.19 shrunk cut is mine, set before its result was read; it is one of three variants tested.

---

## 4. The prototype

### 4.1 Pipeline

```
P1  ESPN summary JSON ──► one row per rush play (rusher, yards from text, kneel/scramble/penalty/reversed flags)
P2  rush plays ──► per game, team, rusher: car, yds, stuff, tfl, p4, x10, ly        (joined to player ids)
P3  play-by-play aggregates (CLA-136) + play-text rows for uncovered games ──► pg_carry.jsonl
F3  pg_carry + target (player, season, week) ──► as-of features, bucket, tier       (all tiers)
P4  candidates + schedule + pg_carry + weekly rows + Kalshi ladder + ESPN ids ──► shadow rows
```

Each stage is one jq program recorded verbatim in the scripts README. The Python port has the same stages as functions: `parse_espn_rush`, `carries_from_espn_summary`, `aggregate_player_games`, `player_games_from_pbp` (reads the gzip play-by-play directly), `attach_pfr`, `asof_features`, `weekly_twin`, `shadow_row`, `audit_note`.

### 4.2 Core logic (Python port, unexecuted; identical to jq program F3)

```python
def asof_features(pg_rows, pid, season, week):
    prior = [r for r in pg_rows if r["s"] == season and r["w"] < week]      # strictly prior
    lc = sum(r["car"] for r in prior)
    lg = sum(r["stuff"] for r in prior) / lc if lc > 0 else None            # as-of league rate
    h = sorted((r for r in prior if r.get("pid") == pid), key=lambda r: r["w"])
    car, st = sum(r["car"] for r in h), sum(r["stuff"] for r in h)
    h8 = h[-8:]; c8 = sum(r["car"] for r in h8)
    exact = c8 >= 30 and h8 and all(r.get("ybc") is not None and r.get("yac") is not None for r in h8)
    sr = st / car if car >= 30 else None
    sh = (st + 40 * lg) / (car + 40) if car > 0 and lg is not None else None
    ...                                                                      # line yards, ybc_att8, bucket, tier
```

### 4.3 Parser rules that mattered

- Yards come from the text ("for 3 yards", "for no gain", "for -2 yards"), not from ESPN's `statYardage`, which nets out penalty yards (a 12-yard run with holding shows −11).
- Penalty plays are kept at their text yards. Dropping them matched the reference in 367 player-games; keeping them matched in 394.
- After a replay reversal the text holds both rulings; the parser keeps what follows the last "REVERSED".
- "X reported in as eligible." and "Direct snap to X." are stripped before the rusher's name is read.
- Plays are de-duplicated on event id + play id (one game file is on disk twice).

---

## 5. Does the prototype compute what it claims?

### 5.1 Play text against the play-by-play reference

432 running-back player-games in 93 games of 2026 where both sources exist:

| | Play text (this prototype) | Play-by-play (CLA-136) | Ratio |
|---|---:|---:|---:|
| Carries | 4,225 | 4,251 | 99.4% |
| Yards | 17,782 | 17,759 | 100.1% |
| Stuffs | 695 | 701 | 99.1% |
| Line yards | 12,383.9 | 12,417.0 | 99.7% |

The stuff count is identical in 424 of 432 player-games (98.1%); carries in 408; carries, yards and stuffs together in 394 (91.2%). The 26 missing carries were not traced. Play text covers 95 games; weeks 7, 9 and 15 are nearly empty (1, 3 and 1 games), so play text alone cannot supply a season-to-date rate.

### 5.2 As-of builder against CLA-136

Recomputing season-to-date values from the per-game aggregates and comparing with the values CLA-136 stored for the same 1,064 player-games: carries equal on 1,064; null pattern equal on 1,064; largest difference in stuff rate 0, in line yards per carry 8.9 × 10⁻¹⁶; 523 rows have 30+ prior carries.

### 5.3 Unit-test examples (ran in jq; the Python tests assert the same values)

| Example | Input | Expected and observed |
|---|---|---|
| Line yards | −3, 0, 2, 4, 5, 10, 11, 25 | −3.6, 0, 2, 4, 4.5, 7, 7, 7 |
| Penalty play | "…for 12 yards (S.Safety).PENALTY … Offensive Holding…", `statYardage` −8 | yards 12, `pen` true |
| Reversal | "…to WAS 1 for 6 yards … REVERSED.(Shotgun) Q.Passer scrambles right guard for 7 yards, TOUCHDOWN." | rusher Q.Passer, 7 yards, scramble (excluded from carries) |
| Eligible lineman | "L.Lineman reported in as eligible.  A.Back left end … for -3 yards" | rusher A.Back, −3 |
| Aggregate | A.Back: 1, 0, −3, 10 (the last play duplicated in the file) | 4 carries, 8 yards, 2 stuffs, line yards 4.4 |
| Strictly prior | weeks 1–5 of 10 carries; target week 4 | 30 carries, stuff rate 0.2333 (7 of 30); weeks 4–5 ignored |
| Thin sample | same back, target week 3 (20 carries) | `stuff_rate` null, bucket `thin`, tier `none` |
| Exact tier | before-contact yards 12, 18, 15 on 30 carries; after-contact 23, 26, 25 | `ybc_att8` 1.5, `yac_att8` 2.4667, `ybc_share8` 0.3782 |
| Window | ten games; weeks 1–2 hold 100 before-contact yards each; target week 11 | `ybc_att8` 1.0 over weeks 3–10 (4.8 if old games leaked in) |
| Boundary | stuff rate exactly 0.20 | `veto` (0.1999 is `mid`; 0.15 is `mid`; 0.1499 is `clean`) |
| Missing exact columns | 60 carries, 8 stuffs, no before-contact data | tier `playlevel_twin`, bucket `clean`, `ybc_src` "none" |
| Feed invariants | 43 shadow rows | 14 of 14 assertions true (section 7.3) |

---

## 6. Walk-forward backtest

Legs: `CLA-135_scripts/legs135.jsonl`. The rating `q` is the CLA-081 rung probability, itself fit only on earlier seasons. This is a different baseline from CLA-136's per-rung logistic model, so agreement here is a replication, not a re-run. No market price enters these tables: a settled panel of Kalshi rushing asks does not exist.

### 6.1 2026 legs by stuff-rate bucket (all 16 weeks; as-of buckets)

| Class | Bucket | Legs | Backs | Hit rate | Rated | Brier |
|---|---|---:|---:|---:|---:|---:|
| F87 (YES floor, 87%+) | thin | 30 | 21 | 96.7% | 90.7% | 0.0384 |
| | clean | 107 | 21 | 98.1% | 91.7% | 0.0233 |
| | mid | 86 | 23 | 91.9% | 90.9% | 0.0744 |
| | **veto** | 33 | 14 | **84.9%** | 91.1% | 0.1295 |
| F75 (YES floor, 75–87%) | thin | 50 | 34 | 82.0% | 80.5% | 0.1477 |
| | clean | 127 | 27 | 90.6% | 81.1% | 0.0916 |
| | mid | 100 | 30 | 79.0% | 81.1% | 0.1675 |
| | veto | 55 | 22 | 74.6% | 80.9% | 0.1911 |
| M50 (YES 50+, every back) | clean | 178 | 38 | 61.2% | 54.1% | 0.1778 |
| | mid | 211 | 51 | 43.1% | 45.8% | 0.2103 |
| | veto | 129 | 41 | 37.2% | 40.0% | 0.2208 |
| B100 (YES 100+) | clean | 178 | 38 | 21.9% | 16.3% | 0.1573 |
| | mid | 211 | 51 | 11.4% | 11.9% | 0.0891 |
| | veto | 129 | 41 | 7.8% | 9.5% | 0.0702 |
| C90 (NO ceiling, 90%+) | clean | 245 | 36 | 94.3% | 95.0% | 0.0516 |
| | mid | 377 | 51 | 95.5% | 95.5% | 0.0432 |
| | veto | 273 | 40 | 94.1% | 95.9% | 0.0537 |
| C97 (NO ceiling, 97%+) | clean | 76 | 20 | 98.7% | 98.3% | 0.0128 |
| | mid | 139 | 34 | 97.1% | 98.4% | 0.0285 |
| | veto | 112 | 29 | 98.2% | 98.6% | 0.0174 |

All 256 F87 legs together (228 player-games, 40 backs): 241 hits (94.1%) against a 91.2% rating, Brier 0.0559. The pattern is as much "low-stuff backs are under-rated at every rung" (floors +6 to +9 points, 50+ and 100+ legs +6 to +7) as "high-stuff backs are over-rated" (floors −6 points). NO ceilings show nothing.

### 6.2 Within-2026 walk-forward (does the bucket improve the probability?)

For each test week from 6 to 16: one logit shift fit on all earlier legs (the control), and one shift per bucket shrunk toward it, also fit on earlier weeks only. Brier change = bucket model minus control; negative is better.

| Leg set | Test legs | Weeks | Backs | Hit | Rated | Brier, control | Brier, buckets | Change | SE (week / player clusters) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| F87 | 181 | 11 | 34 | 93.9% | 91.2% | 0.05692 | 0.05654 | −0.00038 | 0.00023 / 0.00026 |
| F75 | 232 | 11 | 50 | 81.9% | 81.0% | 0.14910 | 0.14923 | +0.00013 | 0.00303 / 0.00166 |
| F87 + F75 | 413 | 11 | 51 | 87.2% | 85.4% | 0.10864 | 0.10808 | −0.00056 | 0.00203 / 0.00120 |
| M50 | 557 | 11 | 100 | 39.0% | 39.3% | 0.18851 | 0.18868 | +0.00016 | 0.00161 / 0.00188 |
| B100 | 557 | 11 | 100 | 10.8% | 10.2% | 0.08328 | 0.08272 | −0.00056 | 0.00098 / 0.00055 |
| C90 (NO) | 1,276 | 11 | 99 | 95.3% | 96.0% | 0.04378 | 0.04417 | **+0.00040** | 0.00014 / 0.00008 |
| C97 (NO) | 564 | 11 | 81 | 98.4% | 98.6% | 0.01583 | 0.01589 | +0.00005 | 0.00002 / 0.00002 |

F87 test-week calibration by bucket:

| Bucket | Legs | Hit | Control probability | Bucket-model probability |
|---|---:|---:|---:|---:|
| clean | 85 | 97.7% | 94.3% | 95.3% |
| mid | 75 | 92.0% | 93.8% | 93.2% |
| veto | 20 | 85.0% | 93.6% | 92.5% |

Reading. The best case is F87 at about 1.5 standard errors. The learned haircut for flagged floors is one point (93.6% to 92.5%) while they hit 85.0%, which is 17 of 20 against 18.7 expected; a one-sided binomial probability of roughly 0.13 (hand calculation). On NO ceilings the bucket adjustment is reliably harmful, so the flag must never touch a NO leg.

### 6.3 Size and robustness of the 2026 floor gap (player-clustered)

Gap = mean (hit − rating) of the flagged group minus that of the comparison group.

| Leg set | Contrast | Flagged: legs, hit | Comparison: legs, hit | Gap (points) | SE | z | Backs |
|---|---|---|---|---:|---:|---:|---:|
| F87 | stuff ≥ 20% vs under 15% | 33, 84.9% | 107, 98.1% | −12.7 | 7.3 | −1.74 | 31 |
| F87 | stuff ≥ 20% vs all others | 33, 84.9% | 193, 95.3% | −10.2 | 7.6 | −1.35 | 38 |
| F87 | shrunk ≥ 19% vs all others | 42, 83.3% | 184, 96.2% | −12.6 | 5.9 | −2.15 | 38 |
| F87 | ≥ 20% vs others, weeks 1–10 | 24, 87.5% | 102, 94.1% | −6.9 | 7.5 | −0.91 | 27 |
| F87 | ≥ 20% vs others, weeks 11–16 | 9, 77.8% | 91, 96.7% | −17.3 | 11.5 | −1.50 | 30 |
| F87 | ≥ 20% vs others, favourites | 20, 95.0% | 112, 97.3% | −2.1 | 5.6 | −0.37 | 30 |
| F87 | ≥ 20% vs others, underdogs | 13, 69.2% | 81, 92.6% | −23.1 | 12.8 | −1.81 | 26 |
| F87 + F75 | stuff ≥ 20% vs under 15% | 88, 78.4% | 234, 94.0% | −14.4 | 6.4 | −2.26 | 44 |
| F87 + F75 | shrunk ≥ 19% vs all others | 99, 77.8% | 409, 90.5% | −12.0 | 4.9 | −2.43 | 49 |

- Same sign in both halves of the season and in both spread groups, in every one of the 21 contrasts run.
- No contrast reaches a Bonferroni bar for 21 tests (|z| about 3.0). The strongest is −2.43.
- On F87 the gap sits almost entirely with underdog backs (13 legs). CLA-135 found the CLA-081 baseline under-uses the spread at floor rungs, so part of this gap may be the spread, not the stuff rate. That is a reason for caution, not a finding: 13 legs.
- CLA-136 reported z of −2.4 to −3.4 for the same flag under its own baseline. Under an independent baseline the direction holds and the confidence drops.

### 6.4 Four test seasons with the weekly stand-ins (2023–2026)

The play-level stuff rate exists for 2026 only. The weekly files give two weaker stand-ins for every season: `nx8` (yards per non-explosive carry) and `grind8` (first downs earned on short gains). Tercile cuts and bucket shifts come from all earlier seasons.

| Leg set | Feature | Legs | Bottom third: legs, hit (rated) | Middle | Top third | Brier change ± SE | Top-minus-bottom residual by season, 2023→2026 (points) |
|---|---|---:|---|---|---|---|---|
| F87 | `nx8` | 978 | 329, 85.7% (90.7%) | 291, 92.4% (91.3%) | 358, 94.4% (91.8%) | −0.00035 ± 0.00030 | −0.3, +13.3, +10.7, +3.1 |
| F87 | `grind8` | 978 | 236, 86.4% (91.0%) | 345, 93.0% (91.3%) | 397, 91.7% (91.4%) | −0.00001 ± 0.00014 | −4.9, +5.7, +4.2, +13.8 |
| F87 | explosive rate | 978 | 372, 89.8% (90.7%) | 303, 91.4% (91.6%) | 303, 91.8% (91.7%) | +0.00018 ± 0.00013 | +4.2, −1.9, +2.1, +3.3 |
| F87 + F75 | `nx8` | 2,256 | 799, 82.4% (85.1%) | 676, 87.9% (85.6%) | 781, 91.0% (86.3%) | −0.00033 ± 0.00032 | 0.0, +15.0, +10.7, +3.4 |
| F87 + F75 | `grind8` | 2,256 | 582, 82.1% (85.4%) | 808, 87.5% (85.8%) | 866, 89.8% (85.7%) | −0.00050 ± 0.00050 | +3.2, +8.1, +4.2, +16.0 |
| F87 + F75 | explosive rate | 2,256 | 854, 85.1% (85.1%) | 694, 89.1% (86.0%) | 708, 87.3% (86.0%) | +0.00022 ± 0.00024 | −0.6, +0.5, +3.3, +5.5 |

F87 over the four test seasons: 978 legs in 75 season-weeks on 69 backs, hit 90.9%, rated 91.3%, Brier 0.0816. Standard errors are season-week clustered.

Reading. Backs who gain steadily hit their floors 3 to 5 points more often than rated and backs in the bottom third 3 to 5 points less; the explosive-run rate, the after-contact side of the split, does nothing. That is the direction the yards-before-contact hypothesis predicts and it matches CLA-136 section 5.2. As a walk-forward probability adjustment the gain is about one standard error. No clustered test of the thirds themselves was run.

### 6.5 Real placed legs

`research/loss_autopsy/legs_all.jsonl` holds 25 unique rushing leg-sides (Dec 21 and Dec 25), 19 on running backs. None was on a flagged back.

| Side | Bucket | Legs | Hits |
|---|---|---:|---:|
| YES | clean | 7 | 6 |
| YES | mid | 1 | 1 |
| NO | clean | 6 | 4 |
| NO | mid | 4 | 3 |
| NO | thin | 1 | 1 |

The one YES miss was a Protected 60+ leg on a low-stuff back who finished with 56 yards. Two of the eight YES legs were on the standard series, not `KXNFLRSHYDSPROT` (50+ at 94¢ and 40+ at 86¢, both Dec 25); the audit helper in the prototype reports that as a standing-rule note. Placement times were not compared with kickoff here, and CLA-217 found that some NFL legs in this ledger were placed in-game, so read these 19 legs as a coverage check only. **No real-leg test of the flag is possible yet.**

---

## 7. This week's shadow feed

`CLA-226_scripts/shadow_nfl10_2026w16.jsonl`, generated 2026-12-27 13:59 UTC (5:59 AM PT): 43 running backs on 20 teams in the 10 games not yet kicked off (nine on Sunday Dec 27, one on Monday Dec 28). Features use weeks 1–15. Candidates are the CLA-108 Week 16 running-back rows (`CLA-108_scripts/feat16.jsonl`).

### 7.1 Counts

| Bucket | Backs | | Status | Backs |
|---|---:|---|---|---:|
| veto | 12 | | `OK_TWIN` | 34 |
| mid | 20 | | `OK_TWIN_STALE` (did not play last week) | 6 |
| clean | 8 | | `THIN_SAMPLE` | 3 |
| thin | 3 | | | |

Other flags: `STUFF_SHRUNK_HIGH` 13, `NX_LOW` 16, `GRIND_LOW` 14, `UNDERDOG` 21, `STALE_WINDOW` 7.

### 7.2 Flagged backs (shadow action: switch to a different player)

| Back | Team | Opponent | Carries | Stuff rate | Shrunk | Team spread | Lowest listed rung, mid |
|---|---|---|---:|---:|---:|---:|---|
| Jaylen Warren | PIT | CAR | 199 | 20.6% | 20.1% | −3 | 40+, 68¢ |
| Ashton Jeanty | LV | TEN | 178 | 27.0% | 25.2% | +3 | 20+, 86.5¢ |
| Quinshon Judkins | CLE | BAL | 150 | 22.0% | 21.0% | −3 | 20+, 79.5¢ |
| Breece Hall | NYJ | NE | 132 | 21.2% | 20.3% | +2.5 | 20+, 83¢ |
| Mike Washington Jr. | LV | TEN | 117 | 21.4% | 20.3% | +3 | 15+, 88¢ |
| Travis Etienne | NO | ARI | 107 | 26.2% | 23.8% | +6.5 | 25+, 84¢ |
| Kendre Miller | DAL | JAX | 64 | 20.3% | 19.2% | −3.5 | no ladder |
| Devin Singletary | NYG | DET | 61 | 23.0% | 20.7% | −6 | no ladder |
| Jaylen Wright | MIA | LAC | 56 | 30.4% | 24.9% | −4.5 | no ladder |
| Ameer Abdullah | JAX | DAL | 43 | 25.6% | 21.6% | +3.5 | no ladder |
| Kaytron Allen | MIA | LAC | 38 | 21.1% | 19.1% | −4.5 | no ladder |
| Tyrone Tracy Jr. | NYG | DET | 35 | 20.0% | 18.6% | −6 | 10+, 77.5¢ |

Positive spread = the back's team is favoured. Low-stuff backs this week: Chuba Hubbard (274 carries, 12.8%), Javonte Williams (246, 14.2%), Kenneth Walker III (223, 14.8%), Cam Skattebo (172, 14.0%), Tyler Allgeier (165, 14.6%), Emmett Johnson (94, 12.8%), Chris Rodriguez Jr. (86, 8.1%), Sione Vaki (59, 8.5%).

### 7.3 What it means for today's tickets

Nothing changes. Ladders come from the Dec 26 18:20 UTC Kalshi snapshot (standard series only, no Protected tickers). Among the 30 backs with a ladder, the highest mid on any rung is 88¢, so no standard-series rushing rung is a 90%+ floor this week. Some of those quotes are up to 14¢ wide, and mids from quotes that wide overstate hit rates (CLA-125), so the true picture is no better than the mids suggest. That agrees with CLA-108 (no 90% rushing floor exists at 40+ yards for any tier). If a Protected rushing floor is quoted later today, the row for that back carries the note; the note does not block or resize anything.

---

## 8. Shadow-output schema (`cla226.nfl10.v1`)

One JSON line per running back per game not yet kicked off; 35 top-level keys.

| Field | Type | Note |
|---|---|---|
| `schema_version` | string | `cla226.nfl10.v1`. Route on this first: sibling feeds (CLA-218 to CLA-224) share several field names |
| `generated_at_utc`, `kickoff_utc` | string | rows are written only when kickoff is later than generation |
| `sport`, `catalog_id` | string | `NFL`, `NFL-10` |
| `game_id`, `season`, `week`, `team`, `opponent`, `away_team`, `home_team` | | nflverse game id and team codes |
| `espn_event_id` | string | joins the Dabble builder's `event_id` |
| `kalshi_event` | string | e.g. `26DEC27JACDAL` (Kalshi uses `JAC` and `LAR`) |
| `gameday`, `gametime_et` | string | |
| `player_id`, `player_name`, `player_norm`, `position` | string | GSIS id; `player_norm` is the Dabble builder's `norm()` of the name |
| `tier` | string | `exact_ybc` or `playlevel_twin` |
| `status` | string | `OK_TWIN`, `OK_TWIN_STALE`, `THIN_SAMPLE` |
| `asof_through_week`, `last_played_week` | int | leak guard: always below `week` |
| `features` | object | section 3 fields plus `ypc_std`, `league_stuff_rate`, `nx_cut`, `grind_cut`, `ybc_src` |
| `context` | object | `team_spread_fav`, `total`, `carries_l4`, `carry_share_l4`, `median_yds_l8` (CLA-108 values) |
| `bucket`, `flags` | string, array | section 3 |
| `floor_ref` | object | `hit`, `rated`, `n` for the back's bucket on 2026 F87 legs (table 6.1); reference only, not a probability for this leg |
| `market` | object | `series_yes_prot` (`KXNFLRSHYDSPROT`), `series_std`, `player_code`, `ladder_std` (rung, bid, ask), `lowest_rung`, `lowest_rung_mid`, `quote_snapshot` |
| `consumers.parlay_builder` | object | `applies_to: ["rush_yards_floor_yes_prot"]`, `shadow_action`: `SWITCH_PLAYER` or `NONE` |
| `consumers.dabble16` | object | `event_id`, `player_norm`, `market: "rushing_yards"`, `shadow_rank_delta` −1 / 0 / +1 |
| `consumers.prebet_audit` | object | `pillar: "availability_context"`, `check: "nfl10_stuff_rate"`, `status` `PASS` / `FLAG` / `UNVERIFIED`, `detail` |
| `promoted`, `action`, `leg_adjust_pp`, `max_stake_change_usd` | | always `false`, `NONE`, `0.0`, `0` |

How each consumer reads it:

- **Kalshi parlay builder.** Key: `kalshi_event` + `market.player_code` (ticker stem without the rung), or `game_id` + `player_id`. The row applies only to a YES rushing-yards leg on the Protected series. `shadow_action` is logged beside the leg; it changes nothing. If the flag is ever promoted, `SWITCH_PLAYER` means choose a different back's Protected floor, never a tighter rung on the same back, and Protected Picks stay enabled on the ticket.
- **Dabble 16-leg builder.** Key: (`event_id`, `player_norm`), the same key `build_dabble16_v2.py` uses for its roster lookup (`norm()` at line 126, roster key at line 872 as read this morning). `shadow_rank_delta` is an ordering hint between otherwise equal candidates. It never removes a slot: the slip stays at exactly 16 legs.
- **Pre-bet audit.** `consumers.prebet_audit` uses the audit's own vocabulary (`prebet_audit.py` line 75 for statuses, line 1162 for the `availability_context` pillar). The status is `FLAG` for a flagged back, `UNVERIFIED` under 30 carries, `PASS` otherwise, and never `BLOCK`. The helper `audit_note()` adds a standing-rule line when a YES rushing leg is not on a `*PROT` series.
- **Post-mortem.** After grading, join on `game_id` + `player_id` and store `bucket`, `flags`, `features.stuff_rate` with the leg result and final yards. That table is the forward test in section 9.

---

## 9. Verdict and promotion criteria

### 9.1 Verdict by pipeline

| Pipeline | Verdict | Basis |
|---|---|---|
| Protected YES rushing floors | **SHADOW** (log `STUFF_VETO`; no live effect) | 2026 floors: flagged 84.9% vs low-stuff 98.1% at the same rating; player-clustered z −1.4 to −2.4; walk-forward Brier gain 1.5 standard errors |
| Right-tail breakouts (100+) | Log `STUFF_CLEAN`; no action | low-stuff backs reached 100 in 21.9% of games vs 16.3% rated (178 player-games, one season); walk-forward change −0.00056 ± 0.00055 to 0.00098 |
| NO ceilings | **REJECT**; the flag never applies to a NO leg | bucket adjustment worsened Brier on both ceiling classes |
| Tail-total and spread boosters | No output | CLA-136 rejected these on 23,775 legs; not re-tested here |
| Dabble 16-leg | Ordering hint only | two graded Dabble rushing legs exist; no test possible |
| Combo multiplier efficiency | No change | a player swap keeps leg count and class |
| Pre-bet and post-mortem audit | **Adopt the logging** | costs nothing and builds the forward sample |

### 9.2 Promotion steps

1. **Run the Python tests** (`python3 -m unittest test_ybc_shadow -v`, 23 tests). They have never run. Any failure is a port bug; the jq outputs are the reference.
2. **Mirror the PFR weekly file** for 2018–2026 into the repo and feed it through `attach_pfr`. Report the 2026 correlation between stuff rate and yards before contact per carry. If it is weaker than −0.4 the stand-in was poor and sections 6.1–6.3 say little about the catalog item.
3. **Rebuild the play-level table for 2021–2025** with `player_games_from_pbp` (needs a gzip reader) and re-run B1, B2 and B4 across seasons.
4. **Promote the floor flag only if all of these hold:**
   - flagged F87 legs hit at least 4 points below unflagged ones, player-clustered z at or below −2.6, same sign in at least four of five seasons;
   - the walk-forward Brier change on F87 + F75 is negative by at least two standard errors;
   - forward: at least 60 flagged Protected rushing floors graded over at least 8 slate weeks, quotes under 5¢ wide, flagged legs hitting at least 3 points below their mean ask while unflagged legs hit at or above theirs;
   - the rule is restricted to YES floors.
5. **Close the item if** step 3 gives a gap inside ±2 points with a standard error of 2 or less, or if by Week 10 of 2027 flagged floors hit within 2 points of unflagged ones on 60 or more flagged legs.

Power, my estimate: one season gives 33 flagged F87 legs on 14 backs and a player-clustered standard error of 7.6 points. Five seasons would cut that to about 3.4 points if it scales with the square root of seasons, enough to detect a gap near 9–10 points. The 2026 point estimate is 10–13 points and probably overstates the truth. A true gap of 5 points cannot be established from history alone, which is why the forward sample is in the criteria.

---

## 10. Limitations and what was not verified

- **Python port unexecuted.** Stated above; the largest open item.
- **Exact stat untested.** PFR column names are taken from the catalog entry; no file was available to check them, and the PFR-to-GSIS player join is described, not built.
- **One season for the play-level flag.** The 0.15 / 0.20 cuts are in-sample for 2026. The walk-forward in 6.2 fits the shifts out of sample but uses those fixed cuts.
- **No prices in the backtest.** Ratings are model probabilities. Whether Kalshi asks already price the stuff rate is unknown; CLA-136's one-snapshot check (26 backs) found no sign of it and could not rule it out.
- **Baseline caveat.** The CLA-081 rushing model under-uses the spread at floor rungs (CLA-135). The underdog concentration in 6.3 may be partly that.
- **F87 has several rungs per player-game.** Legs are not independent; that is why standard errors are clustered by player or week. The tercile hit rates in 6.4 carry no clustered test.
- **Feed inputs are a day old.** Candidates and spreads are CLA-108's Dec 26 rows; the ladder is one snapshot from Dec 26 18:20 UTC; injuries after that are not reflected.
- **Kickoff time** uses a fixed UTC−5 offset: right in December, an hour late in September and October.
- **Play text gaps.** Weeks 7, 9 and 15 are nearly absent from `data/raw/grading`, and the two Dec 26 games have no player ids yet.
- **Line numbers** in `build_dabble16_v2.py` and `prebet_audit.py` are as read at about 6:00 AM PT on Dec 27; other agents edit those files.

---

## 11. Files

All under `research/claude_architect/reports/CLA-226_scripts/`.

| File | Content |
|---|---|
| `README.md` | what ran, golden values, traps, every jq program verbatim |
| `ybc_shadow.py`, `test_ybc_shadow.py` | Python port and 23 unit tests (not executed) |
| `shadow_nfl10_2026w16.jsonl` | the shadow feed, 43 rows |
| `pg_carry.jsonl` | builder input: 1,080 per player-game carry aggregates for 2026 |
| `carries_espn_raw.jsonl`, `pg_espn.jsonl` | play-text carry rows (5,232) and player-game aggregates (676) |
| `ref_pl_pbp26.jsonl` | CLA-136 play-by-play table as JSONL (1,064 rows) |
| `wk26_rush.jsonl`, `wk_rb_2020_2026.jsonl`, `games_2026.jsonl` | weekly rows, multi-season running-back rows, ESPN event ids |
| `wf_stuff_2026.jsonl`, `gap_stuff_2026.jsonl`, `wf_weekly_twin.jsonl` | sections 6.2, 6.3, 6.4 |
| `tests/fixture_*`, `tests/expected_*` | fixtures and the jq outputs the Python tests assert |

Earlier work this builds on: CLA-136 (walk-forward validation of this item), CLA-081 and CLA-135 (rushing ladder model and leg rows), CLA-108 (Week 16 candidates and Kalshi ladder), CLA-134 (play-text name parsing), CLA-221 (Week 16 schedule).
