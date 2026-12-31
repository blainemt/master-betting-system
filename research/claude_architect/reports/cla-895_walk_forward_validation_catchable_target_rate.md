# CLA-895 — Walk-forward validation, pass 4: catchable target rate

Worker: Claude Architect (Worker 6). Run: 2026-12-30, 03:14–03:50 PST. Scope: NFL wide receiver and tight end receiving legs, plus NFL tail totals and tail spreads. Research only: nothing was placed, no production file was touched, no SQLite file was opened, and no game from 2026 week 17 onward (which includes every game dated Dec 27 or later) was read into any result.

Evidence tags: **[M]** measured in this session from files on disk; **[C]** cited from an earlier report or its saved outputs, not re-measured; **[P]** proposal.

This is the seventh brief on catalog row NFL-03. It builds on CLA-129 (pass 1), CLA-219, CLA-314, CLA-408, CLA-500 and CLA-593 and does not repeat them. Python and DuckDB were refused in this runner, so every number below came from single-line `jq` programs; they are saved in `CLA-895_scripts/README.md`.

---

## 1. Verdict

**Reject. Nothing about catchable target rate is promotable, and two earlier leads are closed.** The measured progress from this pass is subtractive: three candidate rules leave the backlog and the 90%+ bands are confirmed calibrated to within one point, so the next hit-rate gain has to come from elsewhere.

1. **The pass-1 "catch heat" flag replicates, but it is not about catching.** Rebuilt from raw weekly files on a different leg table, receiving-yards NO ceilings on cold-streak receivers hit 92.6% (n 2,474) against 94.4% on hot-streak receivers (n 2,030), both rated 93.9%: a residual gap of 1.9 points, t 2.57, same sign in 4 of 4 seasons [M]. Pass 1 reported 2.4 points, t 3.09 [C]. The same contrast built on plain yards-per-game form or targets-per-game form is as large or larger (up to 2.4 points, t 3.06), and once yards form is in the regression the catch-heat coefficient falls by about 60% to t below 1 in each of the four NO classes where it showed up at all [M]. The box model over-weights the last eight games; catch heat is one visible piece of that.
2. **Forward, the flag earns nothing.** Coefficients fitted on earlier seasons and scored on the next season (2024, 2025, 2026; 52 week clusters) improve the NO-ceiling Brier score by 0.1 to 0.7 ×10⁻⁴ for catch heat (t 0.13 to 1.17) and at most 1.7 ×10⁻⁴ for yards form (t 1.32). On YES floors every catch-heat cell is worse than the baseline (t −0.26 to −3.16) [M]. The promotion bar is forward t ≥ 3.0. At the best observed rate that would take about 280 more weeks of data.
3. **The pass-1 breakout claim does not survive a model-free check.** Pass 1 found hot-streak receivers had fewer 100+ yard games than the box model said (t −3.20) [C]. Without the box model, controlling only for the receiver's last-16-game level and form, catch heat has a small positive coefficient on 100+ and 75+ yard games (+0.8 and +1.3 points per SD, t 1.75 and 1.92) [M]. The earlier result was the model's error, not the receiver's regression. One catch-specific effect remains: hot catch heat lowers the chance of an 8+ reception game by 1.4 points per SD (t −2.82, same sign in both halves of the sample). It does not clear a correction for the tests run here.
4. **Starter change, with a label known before kickoff, is smaller than pass 1 reported and not significant.** YES receiving floors after a quarterback change hit 91.0% against 93.7% rated (300 unique legs, 152 team-games), a shortfall of 2.7 ± 2.2 points; all other YES floors are on their rating (94.3% vs 94.1%, 2,984 legs). The contrast is t −1.3, negative in 3 of 4 seasons, and a haircut sized on earlier seasons does not improve the forward Brier score (t −0.29) [M]. Pass 1's raw gaps of 5.8 points (yards) and 3.9 (receptions) used a post-game label that included in-game injuries [C]; with the pre-kickoff label they are 4.8 and 1.9.
5. **The team-total-drop rule (ST3) fails out of sample.** CLA-593 proposed that an implied-team-total drop of 1.5 or more hurts YES receiving floors, on 2023 data [C]. In 2023 those legs hit 23 of 27. In 2024–26 they hit 59 of 60 [M]. Retire it for floors.
6. **Tail-total and tail-spread boosters: null against the closing number.** Over 1,044 games (2023–2026), the two offences' combined catch heat moves the total by 0.00 ± 1.03 points relative to the closing total, and the 10-point tails differ by at most 1.4 points across terciles [M].
7. **The real charted statistic is still untested.** FTN `is_catchable_ball` sits outside the readable directory, as in every earlier pass. All results are about box-score twins.

| Use | Verdict | Basis (this pass unless marked) |
|---|---|---|
| 90%+ Protected YES floors (yards, receptions) | **Reject** | Catch-heat contrast −0.8 to +1.1 points, \|t\| < 0.9; forward Brier worse in 4 of 4 YES classes |
| Catch heat as a NO-ceiling adjuster | **Reject as adjuster; keep as audit note** | 1.9 points vs box model (t 2.57) but generic form explains ~60%; forward t 0.30; player NO ceilings are off live tickets anyway |
| Catch heat on right-tail breakouts | **Reject; pass-1 claim withdrawn** | Model-free sign is positive on yards (t 1.8–1.9) |
| Hot catch heat vs 8+ reception games | **Shadow hypothesis only** | −1.4 points per SD, t −2.82, both half-samples; fails Bonferroni over this pass |
| Starter-change haircut on YES floors | **Reject haircut; keep audit note** | −2.7 ± 2.2 points (t −1.3); forward haircut t −0.29 |
| Team-total drop ≥ 1.5 (ST3) on YES floors | **Retire** | 2024–26: 59 of 60 hit |
| Tail-total and tail-spread boosters | **Reject** | 0.00 ± 1.03 points vs closing total; tails flat |
| Dabble 16-leg slips | **No evidence** | No graded NFL receiving sample beyond the 6 legs pass 1 found [C] |
| FTN `is_catchable_ball` itself | **Untested** | Files outside the readable directory |

Nothing here changes the live posture, and nothing here needs Blaine's sign-off because nothing is proposed for live use.

---

## 2. What the earlier passes left open, and what this pass did about it

| Open item | Source | This pass |
|---|---|---|
| Catch heat on NO ceilings: one build, one baseline, t 3.09 among 60 cells | CLA-129 §1.5 | Independent rebuild on another leg table (§5.1); multiple-testing count (§5.9) |
| Is catch heat a catching signal or a recent-form artefact? | not asked before | Tercile contrasts on three form features and a joint regression (§5.2); model-free regression (§5.3) |
| "Walk-forward Brier gain positive but not significant" | CLA-129 §1.5 | Expanding-season forward test with week clusters, plus the weeks needed to reach t 3 (§5.4) |
| Quarterback-change note used a post-game label | CLA-129 §1.6 | Pre-kickoff label, four seasons, forward haircut test (§5.5) |
| ST3 team-total drop tested on 2023 only | CLA-593 | 2024–26 out-of-sample check (§5.6) |
| Tail totals tested on quarterback completion twins only | CLA-129 §1.7 | Team catch heat and level against closing total and spread (§5.7) |
| No price test of catch heat | CLA-129 | Planned on the Dec 26 quoted Kalshi ladder; the input file vanished mid-run (§3.3). The placed-leg price contrast from CLA-408 is cited instead (§5.8) |

---

## 3. Data and build

### 3.1 What was on disk

The pass-1 feature panel and its inputs are gone: `CLA-066_scripts/pg.jsonl`, `CLA-118_scripts/j2.jsonl`, `CLA-129_scripts/j3.jsonl`, and CLA-081's `feat.jsonl` and `preds.jsonl` no longer exist [M]. What survives is `CLA-601_scripts/legs601.jsonl`: 34,428 walk-forward legs for 7,381 WR/TE player-games, 2023 through 2026 week 16, in ten classes, each with the CLA-081 M2 probability `p` of the leg's own side and the outcome `y` [M]. I rebuilt every feature from the raw nflverse weekly files and joined it to that table.

| File | Rows | Use |
|---|---:|---|
| nflverse weekly player stats 2021–2026 (2026 capped at week 16) | 21,668 WR/TE regular-season rows | Feature build |
| `legs601.jsonl` | 34,428 legs | Baseline probabilities and outcomes |
| `legs_mv2426.jsonl` (CLA-601) | 25,321 | 2024–26 team-total moves and starter-change flag |
| nflverse games, Dec 26 guardian snapshot | 1,315 games 2022–2026 week 16 | Closing total, spread, scores |

All 34,428 legs matched a feature row. The check row (2023 week 7, MIA at PHI, one target, one catch) agrees with the leg table's own actuals [M].

### 3.2 Leg classes

| Class | Legs | Mean p | Hit | Meaning |
|---|---:|---:|---:|---|
| `YES_floor_recy` / `YES_floor_rec` | 1,626 / 1,665 | 94.2 / 94.0 | 94.0 / 93.9 | YES floor at the deepest rung the baseline rates 0.90+ |
| `YES_star_recy` / `YES_star_rec` | 804 / 798 | 95.8 / 97.0 | 94.8 / 96.5 | The floor legs rated 0.95 or better. A subset of the class above, not extra legs |
| `NO_tight_recy` / `NO_tight_rec` | 6,834 / 6,948 | 94.0 / 93.9 | 93.7 / 93.7 | NO at the tightest rung still rated 0.90+ |
| `NO_r4_*`, `NO_r5_*` | 2,621–5,400 | 94.2–96.6 | 94.0–96.5 | NO at fixed rungs (75+ and 100+ yards; 6+ and 8+ receptions) |

Every one of the 1,602 `YES_star` rows is the same leg (player-game, market, rung) as a `YES_floor` row [M]. Tables below show the star rows as a split of the floor class. Pooled YES figures use the 3,291 unique floor legs only. My first draft pooled all four YES classes and so counted the star legs twice; the starter-change and team-total numbers in this report are the corrected, unique-leg ones.

The table has no breakout YES class, so breakouts are tested model-free in §5.3.

### 3.3 Files that disappeared during the run

At about 03:17 I read the first rows of `CLA-416_scripts/dec26_universe_sides.jsonl` (245 quoted Kalshi receiving sides for the two Dec 26 games) and `CLA-408_scripts/nx_asof_dec26.jsonl` (as-of heat labels for those players). By 03:23 both were gone, along with `CLA-416_scripts/rp_rb_2026.jsonl` and CLA-408's `settle_rows.jsonl`, `_s1_recheck.jsonl` and two Dec 27 shadow lint files. No command of mine deleted, moved or wrote into those folders. Both folders are untracked in git, so the files cannot be restored from history. I did not look for the process responsible. The practical cost is that the planned price test on the quoted ladder could not be run. My own outputs were intact at 03:32.

### 3.4 Feature definitions (as built)

History for a player-game at time t = season·100 + week is that player's rows strictly before t, in the same or the previous season. W8 and W16 are the last 8 and last 16 of those rows.

| Name | Definition |
|---|---|
| `x(aDOT)` | Depth-expected catch rate: WR 0.8374 − 0.01799·aDOT; TE 0.7624 − 0.01149·aDOT (pass-1 constants from 2020–2021) [C] |
| `croeN` | (Σrec − Σtgt·x(Σair ÷ Σtgt)) ÷ (Σtgt + k) over the last N games; k = 47 (WR), 195 (TE) |
| `hot` (catch heat) | `croe8 − croe16`. Positive = recent catch rate above the receiver's own longer run. Zero with 8 or fewer prior games |
| `yh` (yards heat) | Yards per game over W8 minus yards per game over W16 |
| `th` (target heat) | Targets per game over W8 minus targets per game over W16 |
| `yoe` (yards-per-target heat) | (Y8 − T8·Y16 ÷ T16) ÷ (T8 + 47) |
| Terciles and z-scores | For test season S: cuts, mean and SD from all WR/TE player-games with 20+ targets in W16, seasons 2022 to S−1, within position |
| `qc` (starter change) | Listed starting quarterback differs from the main passer of the team's previous game. Known when the starter is announced, at the latest with the inactives list |
| `mv` (team-total move) | 2023: consensus open-to-close implied team total (CLA-591). 2024–26: early snapshot to close (CLA-594). The two definitions differ |
| Team catch heat (games) | Team WR/TE targets pooled per game; shrunk depth-adjusted catch rate over the last 4 team games minus the same over the last 12 (shrinkage 150 targets) |

Catch-heat tercile cuts for WR ran from −0.0055 / +0.0110 (2023) to −0.0070 / +0.0096 (2026), SD 0.024; for TE about −0.005 / +0.002, SD 0.009 [M].

---

## 4. Method

**Baseline.** `p` is CLA-081's M2 rung model, fitted on earlier seasons only. It is a box-score model, not the production model and not a market price [C].

**Residual contrasts (§5.1–5.2).** For each class, mean of (y − p) in the top third of a feature minus the bottom third. Standard errors are clustered on season-week (70 clusters): SE = sqrt(K/(K−1)·Σ_c u_c²), u_c the cluster's contribution to the difference.

**Joint regression (§5.2).** OLS of (y − p) on z-scored features, winsorized at ±3, with a week-cluster sandwich. Coefficients are in points per SD.

**Model-free regression (§5.3).** 5,161 player-games of receivers with 10+ prior games and 5+ targets per game over W16, seasons 2022–2026. OLS of an outcome indicator on a constant, last-16 yards per game, last-16 targets per game, yards heat, target heat and catch-heat z. No fitted baseline is involved, so there is nothing to leak. 88 week clusters.

**Forward test (§5.4).** For test season T in 2024, 2025, 2026: fit one coefficient b on all earlier seasons so that q = σ(logit p + b·z), then score season T. Improvement = Brier(p) − Brier(q), pooled over the three test seasons; **positive is better**. 52 week clusters.

**Starter-change and team-total cells (§5.5–5.6).** Mean (y − p) with team-game clusters.

**Games (§5.7).** Residual = final total − closing total; cover residual = home margin − closing spread. Tercile cuts come from earlier seasons (2022 is cut-only). These are tests against a sharp closing price.

**Leak guards.** Every history lookup is strictly before the game. Cuts and moments use earlier seasons only. 2026 stops at week 16. Hit rates on floors are upper bounds because the weekly file has no row for a dressed player with no stat [C: CLA-118].

**What a result here does and does not mean.** A residual against the box model is not an edge against a Kalshi quote. Earlier briefs found the mid out-predicts box models on these legs [C: CLA-102, CLA-314]. Only §5.7 and §5.8 are price tests.

---

## 5. Results

### 5.1 Replication of catch heat [M]

Hit rate and rating by catch-heat third; H − L is the residual gap (hot minus cold) in points.

| Class | Cold: n / p / hit | Middle: n / p / hit | Hot: n / p / hit | H − L | SE | t | By season 2023 / 24 / 25 / 26 |
|---|---|---|---|---:|---:|---:|---|
| `NO_tight_recy` | 2,474 / 93.9 / 92.6 | 2,330 / 94.1 / 94.2 | 2,030 / 93.9 / 94.4 | +1.9 | 0.7 | 2.57 | +1.3 / +1.4 / +3.4 / +1.5 |
| `NO_tight_rec` | 2,508 / 93.9 / 93.3 | 2,355 / 93.9 / 93.6 | 2,085 / 93.9 / 94.3 | +1.0 | 0.6 | 1.49 | +2.3 / +0.7 / +1.5 / −0.2 |
| `NO_r4_recy` | 924 / 94.1 / 93.1 | 1,018 / 94.4 / 94.5 | 805 / 94.0 / 94.3 | +1.3 | 1.3 | 1.01 | +0.1 / +1.4 / +3.2 / +0.8 |
| `NO_r4_rec` | 864 / 94.1 / 95.0 | 986 / 94.5 / 93.7 | 771 / 94.1 / 94.8 | −0.2 | 1.0 | −0.18 | −1.1 / +1.2 / −0.1 / −0.1 |
| `NO_r5_recy` | 1,750 / 96.4 / 95.8 | 1,770 / 96.8 / 96.6 | 1,465 / 96.6 / 97.3 | +1.4 | 0.7 | 2.02 | +1.1 / +0.8 / +1.8 / +2.2 |
| `NO_r5_rec` | 1,883 / 96.5 / 95.8 | 1,922 / 96.8 / 97.1 | 1,595 / 96.7 / 96.5 | +0.6 | 0.6 | 1.02 | 0.0 / +0.8 / +2.2 / +0.1 |
| `YES_floor_recy` | 659 / 94.2 / 93.5 | 449 / 94.2 / 94.0 | 518 / 94.1 / 94.6 | +1.1 | 1.3 | 0.86 | −3.9 / +4.1 / +2.4 / +1.2 |
| `YES_floor_rec` | 684 / 94.0 / 93.7 | 466 / 94.0 / 95.1 | 515 / 93.9 / 93.2 | −0.4 | 1.2 | −0.36 | −1.5 / +1.0 / −2.6 / +1.3 |
| `YES_star_recy` | 326 / 95.8 / 94.5 | 218 / 95.9 / 96.8 | 260 / 95.6 / 93.5 | −0.8 | 1.8 | −0.45 | −12.6 / +1.7 / +0.9 / +4.4 |
| `YES_star_rec` | 329 / 97.1 / 95.4 | 223 / 97.1 / 99.1 | 246 / 97.0 / 95.5 | +0.2 | 1.7 | 0.10 | −2.6 / +1.7 / +1.8 / −0.7 |

The yards NO-ceiling cells match pass 1 closely (cold 92.5%, hot 94.8%, rated 93.9% [C]). So the pass-1 result was not a build accident. It is confined to NO ceilings: every YES class is inside one standard error of zero.

### 5.2 Is it catching, or recent form? [M]

The same high-minus-low contrast for four features (points, t in brackets):

| Class | Catch heat | Yards heat | Target heat | Yards-per-target heat |
|---|---:|---:|---:|---:|
| `NO_tight_recy` | +1.9 (2.57) | +2.0 (2.34) | +1.3 (1.75) | +1.2 (1.63) |
| `NO_tight_rec` | +1.0 (1.49) | +2.3 (3.02) | +2.4 (3.06) | +0.2 (0.24) |
| `NO_r5_recy` | +1.4 (2.02) | +1.4 (2.24) | +1.0 (1.61) | +0.4 (0.47) |
| `NO_r5_rec` | +0.6 (1.02) | +2.0 (3.06) | +2.0 (2.72) | +0.3 (0.49) |
| `NO_r4_recy` | +1.3 (1.01) | +0.5 (0.48) | −0.2 (−0.20) | +1.3 (1.23) |
| `NO_r4_rec` | −0.2 (−0.18) | +0.2 (0.20) | 0.0 (−0.02) | −0.9 (−0.75) |
| `YES_floor_recy` | +1.1 (0.86) | −1.3 (−0.92) | −2.0 (−1.62) | +1.6 (1.13) |
| `YES_floor_rec` | −0.4 (−0.36) | −2.8 (−2.46) | −1.6 (−1.09) | −1.5 (−1.20) |
| `YES_star_recy` | −0.8 (−0.45) | +1.1 (0.68) | +1.2 (0.66) | +2.0 (1.08) |
| `YES_star_rec` | +0.2 (0.10) | −0.3 (−0.23) | −0.9 (−0.63) | +0.9 (0.51) |

A receiver whose last eight games ran ahead of his last sixteen, in plain yards or plain targets, goes under the box model's ceiling more often than rated. That needs no catch information at all.

Joint regression of the residual, points per SD (t):

| Class | Catch heat alone | With target heat: catch / target | With yards heat: catch / yards |
|---|---:|---|---|
| `NO_tight_recy` | 0.69 (2.32) | 0.70 (2.37) / 0.84 (2.53) | 0.27 (0.82) / 0.97 (2.75) |
| `NO_tight_rec` | 0.53 (1.90) | 0.53 (1.92) / 0.94 (2.65) | 0.22 (0.65) / 0.69 (1.79) |
| `NO_r5_recy` | 0.49 (1.63) | 0.49 (1.62) / 0.62 (2.08) | 0.18 (0.57) / 0.76 (2.36) |
| `NO_r5_rec` | 0.42 (1.78) | 0.42 (1.83) / 0.79 (2.81) | 0.15 (0.56) / 0.64 (2.00) |
| `YES_floor_recy` | 0.50 (1.07) | 0.48 (1.01) / −0.35 (−0.77) | 0.66 (1.42) / −0.30 (−0.68) |
| `YES_floor_rec` | −0.22 (−0.45) | −0.23 (−0.47) / −0.75 (−1.52) | 0.26 (0.52) / −0.92 (−2.07) |

Two readings follow.

- Adding yards heat cuts the catch-heat coefficient by 58–64% in the four NO classes shown and leaves it at t 0.56–0.82. Catch heat is mostly a component of yards form. (The two fixed-rung classes at 75+ yards and 6+ receptions are left out of the table: catch heat alone is 0.60, t 1.08, and 0.14, t 0.33, there.)
- Target heat is a second, independent channel (catch-heat coefficient unchanged when it is added; target heat t 2.1–2.8). Target volume has nothing to do with catchability.

My reading: M2 carries the last-8 mean, median and maximum [C: CLA-081 README], and it gives them too much weight on the ceiling side. That is a defect of that box model. Production prices and Kalshi mids are different estimators, and nothing here shows they share it.

### 5.3 Model-free check, including right-tail breakouts [M]

Coefficient on catch-heat z (points per SD), with last-16 level and both form terms in the regression. 5,161 regular-receiver player-games.

| Outcome | Base rate | Catch heat, all (t) | 2022–23 (t) | 2024–26 (t) | Yards heat per 10 yds (t) | Target heat per target (t) |
|---|---:|---:|---:|---:|---:|---:|
| 100+ yards | 12.7% | +0.79 (1.75) | +0.11 (0.16) | +1.21 (2.01) | −0.85 (−0.98) | +1.10 (1.27) |
| 75+ yards | 25.9% | +1.32 (1.92) | +0.39 (0.35) | +1.92 (2.17) | −0.16 (−0.16) | +1.58 (1.45) |
| 8+ receptions | 12.1% | −1.36 (−2.82) | −1.41 (−2.07) | −1.36 (−2.03) | +1.84 (2.10) | +0.25 (0.31) |
| 25+ yards (floor) | 75.4% | +0.51 (0.79) | +0.71 (0.60) | +0.46 (0.59) | +1.70 (1.75) | +1.18 (1.31) |
| 3+ receptions (floor) | 74.7% | −0.42 (−0.59) | −1.74 (−1.45) | +0.39 (0.46) | +1.70 (1.56) | +1.47 (1.40) |
| Under 60 yards (NO 60+) | 62.1% | −0.56 (−0.70) | +1.35 (1.00) | −1.83 (−1.89) | −0.20 (−0.16) | −1.52 (−1.39) |

- **Floors:** catch heat adds nothing (t 0.79 and −0.59). Consistent with every earlier pass.
- **Yardage breakouts:** the sign is positive, the opposite of pass 1's model-relative finding. A hot catch rate does not predict fewer big yardage games; the box model simply expected too many. The pass-1 breakout flag should not be carried forward.
- **NO ceiling at 60 yards:** nothing (t −0.70, sign flips between halves).
- **8+ receptions:** the one stable catch-specific effect. A hot recent catch rate means recent receptions ran ahead of targets, and receptions fall back toward targets times a normal catch rate. Size −1.4 points per SD on a 12% event. Among the six outcomes its Bonferroni p is about 0.04; over this pass's full test count it does not pass (§5.9). The only legs it touches are NO 8+ receptions (a player NO ceiling, off live tickets) and receptions unders on Dabble (no graded sample). Shadow hypothesis only.

### 5.4 Forward test and calibration of 90%+ legs [M]

Test seasons 2024–2026 pooled. Improvement is in Brier ×10⁻⁴ (SE) and t; positive is better.

| Class | Test legs | Baseline Brier ×10⁻⁴ | Catch heat | Target heat | Yards heat |
|---|---:|---:|---|---|---|
| `NO_tight_recy` | 5,015 | 571.0 | +0.2 (0.7) t 0.30 | +0.4 (0.9) t 0.47 | +1.5 (1.2) t 1.29 |
| `NO_tight_rec` | 5,128 | 574.6 | +0.1 (0.5) t 0.13 | +0.5 (0.8) t 0.65 | +0.5 (0.5) t 0.88 |
| `NO_r5_recy` | 3,674 | 324.1 | +0.7 (0.6) t 1.17 | +0.4 (0.9) t 0.47 | +1.7 (1.3) t 1.32 |
| `NO_r5_rec` | 3,996 | 342.9 | +0.2 (0.3) t 0.69 | −0.4 (1.2) t −0.30 | +0.5 (0.8) t 0.58 |
| `YES_floor_recy` | 1,190 | 580.3 | −1.0 (0.8) t −1.21 | −1.0 (0.9) t −1.12 | −0.9 (0.5) t −1.67 |
| `YES_floor_rec` | 1,216 | 532.1 | −0.9 (0.5) t −1.77 | −6.0 (2.8) t −2.12 | −4.2 (2.3) t −1.80 |
| `YES_star_recy` | 607 | 439.1 | −29.3 (9.3) t −3.16 | −2.3 (1.2) t −2.03 | −0.4 (0.8) t −0.53 |
| `YES_star_rec` | 578 | 332.7 | −0.3 (1.3) t −0.26 | +0.7 (0.7) t 1.06 | −0.9 (1.0) t −0.94 |

- No cell shows a gain at t 2, let alone 3. On NO ceilings the gains are positive and tiny; on YES floors 11 of 12 cells are losses (the star rows are a subset of the floor rows, so those cells overlap).
- The −29.3 on star yards floors is one fold: the coefficient fitted on 2023 alone (197 legs) was −0.94 and cost 79.8 ×10⁻⁴ in 2024; the later folds are flat. It shows what a one-season fit does on a 600-leg class.
- **Time to promotion.** t grows with the square root of the number of weeks. From t 1.29 on 52 weeks (yards heat, yards NO ceilings), t 3.0 needs about 52 × (3 ÷ 1.29)² ≈ 280 weeks, roughly 16 seasons. For catch heat (t 0.30) the number is not meaningful.

Baseline calibration of the test legs by rated band (n / rated / hit, percent):

| Class | 0.90–0.93 | 0.93–0.96 | 0.96+ |
|---|---|---|---|
| `NO_tight_recy` | 1,646 / 91.6 / 92.4 | 2,578 / 94.5 / 94.1 | 791 / 96.5 / 96.2 |
| `NO_tight_rec` | 1,912 / 91.6 / 91.8 | 2,097 / 94.5 / 94.3 | 1,119 / 96.7 / 96.3 |
| `NO_r5_recy` | 358 / 91.5 / 91.9 | 897 / 94.8 / 94.9 | 2,419 / 97.9 / 97.9 |
| `NO_r5_rec` | 605 / 91.7 / 91.7 | 657 / 94.7 / 94.4 | 2,734 / 98.1 / 97.9 |
| `YES_floor_recy` | 337 / 92.4 / 92.0 | 749 / 94.8 / 94.0 | 104 / 96.4 / 98.1 |
| `YES_floor_rec` | 638 / 91.2 / 92.3 | none | 578 / 96.9 / 96.5 |
| `YES_star_recy` | none | 503 / 95.4 / 94.8 | 104 / 96.4 / 98.1 |

Every band with 300+ legs is within 1.1 points of its rating. There is no calibration gap on these 90%+ legs for a catch feature to close, which is why the offsets cannot help. With catch heat applied, the adjusted rating moved by 0.3 points or less in every band except star yards floors at 0.93–0.96, where the fold-one overfit pulled 95.4 down to 94.3 against a 94.8% hit rate.

### 5.5 Starter change with a pre-kickoff label [M]

12.4% of legs (4,247 of 34,375 with a known flag) sit in a team-game whose listed starter differs from the previous game's main passer.

| Class | Starter change: legs / team-games / hit / rated / gap (SE) | No change: legs / hit / rated / gap (SE) |
|---|---|---|
| `YES_floor_recy` | 145 / 123 / 89.7 / 93.8 / −4.2 (2.5) | 1,478 / 94.5 / 94.2 / +0.3 (0.6) |
| `YES_floor_rec` | 155 / 130 / 92.3 / 93.7 / −1.4 (2.4) | 1,506 / 94.2 / 94.0 / +0.1 (0.6) |
| of which rated 0.95+ (`YES_star`, both markets) | 125 / 72 / 91.2 / 96.4 / −5.2 (3.6) | 1,475 / 96.0 / 96.4 / −0.4 (0.6) |
| **All unique YES floor legs** | **300 / 152 / 91.0 / 93.7 / −2.7 (2.2)** | **2,984 / 94.3 / 94.1 / +0.2 (0.5)** |
| `NO_tight_recy` | 853 / 264 / 94.3 / 94.0 / +0.3 (0.8) | 5,969 / 93.6 / 94.0 / −0.4 (0.3) |
| `NO_tight_rec` | 849 / 265 / 94.3 / 94.0 / +0.4 (0.8) | 6,087 / 93.6 / 93.9 / −0.3 (0.3) |

Pooled YES contrast on unique legs: −2.9 points, SE 2.26, t −1.28. In counts, 273 of 300 hit after a starter change against 2,814 of 2,984 otherwise.

| Season | Starter change, unique YES floor legs: legs / team-games / hits / hit / rated / gap (SE) |
|---|---|
| 2023 | 85 / 39 / 76 / 89.4 / 93.7 / −4.3 (4.5) |
| 2024 | 86 / 42 / 81 / 94.2 / 93.7 / +0.5 (3.0) |
| 2025 | 80 / 45 / 71 / 88.8 / 93.5 / −4.7 (4.4) |
| 2026 | 49 / 26 / 45 / 91.8 / 94.3 / −2.4 (5.7) |

- By position: wide receivers −3.9 (2.5) on 247 legs; tight ends +2.9 (3.6) on 53.
- By rated band: under 0.93, +0.6 (2.5) on 154 legs; 0.93–0.96, −7.0 (4.0) on 66; 0.96+, −5.7 (3.8) on 80. Legs with no starter change are within a point of rating in all three bands (+1.0, −0.6, −0.2). The shortfall sits on the higher-rated floors, the legs a ticket leans on, but each band is under 1.8 standard errors.
- **Forward haircut.** An intercept fitted on earlier seasons' starter-change legs and applied to the next season, unique floor legs: improvement −4.7 ×10⁻⁴ (SE 16.2), t −0.29, on 215 test legs in 113 team-games. The haircut rating was 90.7% against a 91.6% hit rate and a 93.7% baseline rating: right direction, over-sized, no Brier gain. By market: yards floors +9.1 (15.6), t 0.58; reception floors −27.4 (24.4), t −1.12.
- NO ceilings are unaffected by a starter change.

So the direction holds with a label a pre-bet audit can actually compute, at t −1.3 and with smaller raw gaps than pass 1 (4.8 and 1.9 points against 5.8 and 3.9). It stays an audit note. A probability haircut is not supported.

### 5.6 Team-total drop (ST3), out of sample [M]

YES legs in team-games whose implied team total fell 1.5 points or more:

| Class | 2023: n / hit / rated | 2024–26: n / hit / rated |
|---|---|---|
| `YES_floor_rec` | 12 / 83.3 / 94.2 | 33 / 97.0 / 92.9 |
| `YES_floor_recy` | 15 / 86.7 / 94.0 | 27 / 100 / 93.9 |
| of which rated 0.95+ (receptions / yards) | 6 of 6 / 5 of 7 hit | 11 of 11 / 9 of 9 hit |
| Total, unique legs | 23 of 27 hit (85.2%), rated 94.1%, 16 team-games | 59 of 60 hit (98.3%), rated 93.4%, 30 team-games |

NO ceilings in the same team-games: 2023 +1.8 (1.8) and +0.9 (2.3); 2024–26 −0.3 (1.7) and −0.8 (1.8). Pooled over four seasons the YES legs hit 82 of 87 (94.3%) against a rating of 93.6%. The 2023 shortfall was four misses in 16 team-games. One caveat: the 2023 move is open-to-close and the 2024–26 move is early-snapshot-to-close, so the two periods are not measured identically. That caveat cannot rescue a rule whose out-of-sample legs hit 59 of 60.

### 5.7 Tail totals and tail spreads against the closing number [M]

1,044 regular-season games, 2023 through 2026 week 16. Overall, 22.7% of games finish more than 10 points above the closing total and 19.1% more than 10 below.

| Split (terciles, low / mid / high) | n | Mean residual (SE), points | More than 10 over | More than 10 under |
|---|---|---|---|---|
| Combined catch heat, both offences | 413 / 374 / 257 | 1.12 (0.66) / 1.07 (0.66) / 1.12 (0.79) | 22.8% / 23.5% / 21.4% | 18.9% / 19.5% / 18.7% |
| Combined catch level, both offences | 277 / 333 / 434 | 1.41 (0.75) / 0.94 (0.72) / 1.02 (0.63) | 23.5% / 21.6% / 23.0% | 17.0% / 21.6% / 18.4% |
| Home minus away catch heat (cover residual) | 374 / 339 / 331 | 0.68 (0.67) / −0.79 (0.66) / 1.33 (0.67) | 22.2% / 18.3% / 21.8% | 21.7% / 19.5% / 15.4% |

- Totals, heat: high minus low 0.00 ± 1.03 points; over tail −1.4 points (z −0.43); under tail −0.2 (z −0.06). By season the sign of the mean difference goes +, +, −, −.
- Totals, level: high minus low −0.39 ± 0.98; tails within 1.4 points.
- Spreads: mean cover difference +0.65 ± 0.95 (t 0.69). One of the six tail contrasts reaches z −2.16 (home side failing to cover by 10+: 15.4% vs 21.7%); with a non-monotone middle tercile and five flat neighbours I read it as noise.

The closing total already holds whatever team catch form is worth. Catch heat is not a filter for tail-total or tail-spread boosters.

### 5.8 Real-price evidence [C]

No new price test could be run (§3.3). The existing one is CLA-408's placed-leg contrast, read from its saved `placed_contrasts.jsonl` and `feat_cells.json`:

- **NO legs:** cold-streak receivers, 72 legs with a recorded ask: hit 80.6% at a mean ask of 0.821 (−1.6 points). All other NO legs, 142: +4.6 points. Difference −6.2 points, SE 4.05, t −1.53, 35 game clusters. At asks of 0.85+: cold 90.7% at 0.926 (n 43) vs 96.7% at 0.924 (n 90); difference −6.2, t −1.37.
- **YES legs:** cold 67.8% (n 121), hot 71.4% (n 112), middle 86.2% (n 58). Cold against the rest, raw: −8.7 points, SE 7.3, t −1.18.

The NO-side sign agrees with the backtest: NO ceilings on cold-streak receivers do worse. It is 35 game clusters, t −1.5, and after §5.2 I would expect a yards-form flag to show the same thing. It supports the standing order that keeps player NO ceilings off live tickets; it does not support adding any.

### 5.9 Multiple-testing ledger [M]

| Block | Tests |
|---|---:|
| §5.1–5.2 tercile contrasts (10 classes × 4 features) | 40 |
| §5.2 regression slopes (10 classes × 8) | 80 |
| §5.3 model-free slopes (6 outcomes × 5) | 30 |
| §5.4 forward cells | 24 |
| §5.5–5.6 starter change, pooled splits, forward haircut, team-total drop | 42 |
| §5.7 game contrasts | 9 |
| **This pass** | **225** |
| Pass 1, from its README output tables [C] | about 385 |

- The count treats the two star classes as separate tests although they are subsets of the floor classes, so it overstates the number of independent tests somewhat; the conclusion does not depend on that.
- With 225 tests the Bonferroni bar is about |t| 3.7. The largest in-sample values here are 3.06 (target heat and yards heat on reception NO ceilings). None passes.
- Pass 1's catch-heat t of 3.09 was the best of 60 cells: two-sided p about 0.003, about 0.17 after correction. This pass's independent estimate is t 2.57.
- The only forward value beyond 3 in size is −3.16, and it is a loss.

Entries for `hypothesis_families.jsonl` [P]: family NFL-03 catchable target rate; 225 tests added; outcome null; flags `catch_heat` (adjuster) and `ST3_itt_drop_floors` retired; `qb_change_floor_note`, `cold_streak_no_note` and `hot_catch_rec8` kept as shadow notes.

---

## 6. What this means for each leg type

| Leg type | Finding | Action |
|---|---|---|
| Protected star floors (`*PROT` YES) | Catch heat null (−0.8 to +1.1 points, \|t\| < 0.9); forward offsets lose. Starter change −2.7 ± 2.2 points, −5.2 ± 3.6 on legs rated 0.95+ | No change to price or selection. Audit note on starter-change legs |
| Right-tail breakouts | Model-free catch heat +0.8 / +1.3 points per SD on 100+ / 75+ yards; −1.4 on 8+ receptions | No rule. Withdraw the pass-1 breakout flag |
| NO ceilings | 1.9 points vs box model, mostly generic form; forward t 0.30; real-price −6.2 ± 4.1 on cold-streak legs | Stays off live tickets (standing order). Note only |
| Tail-total and tail-spread boosters | 0.00 ± 1.03 points vs closing total | Do not filter boosters on catch form |
| Dabble 16-leg slips | No graded NFL receiving sample | None |
| Combo multiplier efficiency | No leg probability moves, so no multiplier moves | None |
| Pre-bet and post-mortem audit | Three free labels (§7.2) | Shadow only |

What the starter-change note would be worth if its point estimate were real: a 16-leg slip of 94% legs hits 0.94¹⁶ = 37.2% of the time. One leg truly 2.7 points under its rating scales that by 0.971, to 36.1%. Swapping that one leg for an unaffected leg of equal rating would recover about 1.1 points of slip hit rate, and the same 2.9% relative on a Kalshi combo's true win probability at an unchanged quote. At t −1.3 that is a reason to label the leg and switch player when an equal alternative exists, not a reason to re-price.

---

## 7. Specification [P]

### 7.1 Thresholds

| Item | Value | Source |
|---|---|---|
| Windows | Last 8 and last 16 player games, same or previous season, strictly before the game | §3.4 |
| Shrinkage k | 47 targets (WR), 195 (TE) | CLA-129 |
| Minimum history for a heat label | 9 prior games and 20+ targets in the last 16; otherwise `na` | §3.4 |
| Catch-heat cuts for 2026 | WR: cold below −0.0070, hot above +0.0096. TE: cold below −0.0056, hot above +0.0017 | `legs895.jsonl` row 1 |
| Starter change | Listed starter differs from the main passer of the team's previous game | CLA-594 |
| Refresh | Weekly, after the nflverse weekly file updates; recompute cuts once per season from earlier seasons only | — |

### 7.2 Audit-note stage (pseudocode)

```
for leg in pool.nfl_receiving_legs:            # WR and TE only
    h = history(leg.player_id, before=leg.game_time, seasons=[s-1, s])
    w8, w16 = last(h, 8), last(h, 16)
    if len(h) < 9 or sum(w16.targets) < 20:
        third = "na"
    else:
        hot = croe(w8, leg.pos) - croe(w16, leg.pos)
        third = "cold" if hot < CUT[leg.pos].lo else "hot" if hot > CUT[leg.pos].hi else "mid"
    qb_change = listed_starter(leg.team, leg.game) != main_passer(previous_game(leg.team))

    notes = []
    if leg.side == "yes" and qb_change:                         notes.append("N_QBCHG")
    if leg.side == "no"  and third == "cold":                   notes.append("N_COLD_NO")
    if leg.market == "rec" and leg.rung >= 8 and third == "hot": notes.append("N_HOT_REC8")

    emit(shadow_row(leg, hot, third, qb_change, notes, action="none"))

def croe(w, pos):
    T, R, A = sum(w.targets), sum(w.receptions), sum(w.air_yards)
    if T == 0: return 0.0
    x = (0.8374 - 0.01799 * A / T) if pos == "WR" else (0.7624 - 0.01149 * A / T)
    k = 47 if pos == "WR" else 195
    return (R - T * x) / (T + k)
```

`action` is always `"none"`. The stage never changes a probability, never blocks a leg and never reorders a pool. `N_QBCHG` may be shown to whoever builds a ticket as a reason to prefer another player of equal rating; it must not push a ticket to a tighter rung on the same player.

### 7.3 Shadow-output schema

One JSON line per NFL WR/TE receiving leg per pool build, in a research-side file such as `research/shadow/nfl03_notes_<slate>.jsonl`.

| Field | Type | Meaning |
|---|---|---|
| `ts_utc`, `slate_date`, `version` | string | Build time, slate, `nfl03_p4_v1` |
| `ticker`, `side`, `market`, `rung`, `is_prot` | string, string, `recy`/`rec`, number, bool | Leg identity |
| `player_id`, `pos`, `team`, `game_id`, `start_utc` | string | nflverse ids and kickoff |
| `ask`, `mid`, `width` | number or null | Quote at build time |
| `n_prior`, `T8`, `T16` | integer | History depth and targets |
| `croe8`, `croe16`, `catch_heat` | number | §3.4 |
| `heat_third` | `cold` / `mid` / `hot` / `na` | Against the frozen season cuts |
| `yards_heat`, `target_heat` | number | Control features, needed to tell catch heat from form |
| `qb_listed`, `qb_expected`, `qb_change` | string, string, bool or null | Starter-change inputs |
| `notes` | array of string | `N_QBCHG`, `N_COLD_NO`, `N_HOT_REC8` |
| `action` | string | Always `none` |
| `result`, `actual` | `hit` / `miss` / `void`, number | Joined after settlement; never for sealed slates |

### 7.4 Promotion and retirement criteria

A note becomes a rule only if all of these hold, and then only after Blaine has seen it and said yes:

1. The comparison is against the Kalshi mid at build time, not a box model.
2. Direction fixed in advance: `N_QBCHG` YES legs hit below mid; `N_COLD_NO` NO legs hit below mid; `N_HOT_REC8` YES legs hit below mid.
3. Forward t ≥ 3.0 with game clusters, on legs dated after this report, with at least 150 flagged legs in 40 or more team-games.
4. The effect survives adding `yards_heat` and `target_heat` as controls (for the two heat notes).
5. Every variant tried is counted in the multiple-testing ledger, and the Dec 27+ holdout stays untouched until the test is frozen.

Retire a note when 150 flagged legs give an estimate inside ±2 points of zero or of the wrong sign.

Sample needed: the placed-leg NO contrast has SE 4.05 points on 35 game clusters. Reaching t 3 at the same −6.2 point estimate needs an SE near 2.1, about 135 game clusters. That is a full regular season of flagged placed legs, or roughly nine full-slate weeks of captured pre-game quotes.

---

## 8. Limits and open items

- **The charted statistic is untested.** Seven briefs have now run on box-score twins. If the FTN files are copied into the repo, the one test worth running is whether receiver-level catchable share has any out-of-sample repeatability beyond catch rate; pass 1's split-half work says to expect little [C].
- **No price panel.** One pre-game Kalshi NFL ladder capture exists on disk (Dec 26, two games), and the extract built from it is gone. A GET-only capture of receiving ladders for every game at about 90 minutes before kickoff would give the panel that §7.4 needs. That is an operations decision, not something this brief can start.
- **Baseline.** All model-relative results are against CLA-081 M2. §5.2 says that model over-weights recent form on ceilings. Whether the production NFL prop model shares the defect is untested; the production forecasts for these seasons are not on disk in a readable form.
- **Dropped rows.** A dressed player with no stat has no weekly row, so floor hit rates are upper bounds [C].
- **`mv` definitions differ** between 2023 and 2024–26 (§5.6).
- **Dabble.** No graded NFL receiving sample; nothing here speaks to 16-leg slips directly.
- **Shrinkage constants.** I used the original k (47 / 195). Pass 1 checked its headline under re-estimated constants (234 / 92) and found the same picture [C]; I did not repeat that.
- **Vanished sibling files** (§3.3) should be looked at by whoever owns housekeeping on the reports folder: several earlier briefs' joins depend on files that no longer exist.

---

## 9. Files

`research/claude_architect/reports/CLA-895_scripts/`:

| File | Content |
|---|---|
| `README.md` | Inputs, feature definitions, every program as run, traps |
| `pg895.jsonl`, `feat895.jsonl` | Weekly extract and as-of features |
| `legs895.jsonl` | 34,428 legs with features, tercile labels, z-scores, `mv`, `qc`; row 1 holds the cuts |
| `n1_cells.jsonl`, `n2_ols.jsonl` | §5.1–5.2 |
| `reg895.jsonl`, `n4_modelfree.json` | §5.3 |
| `n3_forward.jsonl` | §5.4 |
| `n5_qc_st3.jsonl`, `n5d_yes_unique.json`, `n5e_qc_unique_splits.json`, `n5f_qc_forward_unique.json` | §5.5–5.6 (per class, and unique-leg pooled) |
| `n5b_qc_pooled.json`, `n5c_qc_forward.jsonl` | Superseded first-draft pooled cells that double-count the star legs; kept for the record, not used in the report |
| `tg895.jsonl`, `n6_totals.json` | §5.7 |

No production file, queue file or sibling folder was written to. Nothing was committed.
