# CLA-902 — Walk-Forward Validation: Yards before contact (NFL-10), pass 4

**Date:** 2026-12-30 (03:58–04:25 PT) · **Worker:** Claude Architect 2 · **Status:** research only, $0.00 at risk, nothing live changed
**Seventh brief on this topic.** Earlier: CLA-136 (walk-forward 1), CLA-226 (prototype), CLA-321 (leg rules), CLA-415 (post-mortem), CLA-507 (cross-sport), CLA-600 (live and sharp). This pass does not repeat them. It adds a cross-season feature, as-of cut points, a strict season-by-season walk-forward on four test seasons, an out-of-sample check of the one live rule CLA-600 left open, and a booster and real-leg check with the new feature.

---

## 1. Verdict

1. **Probability shift on any 90%+ leg family: REJECT (again).** A walk-forward shift built on the new feature makes protected floors worse (F80 Brier −7.8 ×10⁻⁴, t −3.5) and does nothing for NO ceilings (t 0.3 and −1.1). No test reaches forward t ≥ 3.0.
2. **The true stat is still not on disk.** No PFR or Next Gen Stats rushing file is in the repo. Every result is about stand-ins (section 3). That has now been true for seven briefs.
3. **One result strengthened: the low-efficiency breakout veto (`BRK_LOW_EFF_V2`, shadow).** With cut points taken only from earlier seasons, backs in the bottom third of the stand-in hit 100+ rushing yards 20 times in 206 legs (9.7%) against a 19.7% rating. The gap is negative in 4 of 4 seasons, and 75+ and 125+ now point the same way. Forward Brier gain t = 2.72, short of 3.0. Stays shadow; action is "switch player".
4. **One result retired: `TOTAL_DN15` as a floor haircut.** CLA-600 found floors 9 points under rating after a sharp total drop of 1.5+ in 2022–23 and had no later data. On 2024–26 the flagged floors hit 64 of 71 (90.1% vs 90.1% rated). Keep the re-quote, drop the haircut claim.
5. **High-efficiency floors beat their rating, but choosing them does not raise the hit rate of 90%+ legs.** Floors on top-third backs beat their rating in 12 of 12 season × class cells (F85: 411 of 442, 93.0% vs 89.8% rated; the rest 89.8% vs 90.0%). In weekly replays of the best 3 or 5 floors, preferring those backs moves the realised hit rate by −1.2 to +0.5 points at F85 and F90. `FLOOR_HIGH_EFF_PREF` is a log-only label. At 80–89% rungs the adjusted rating helped in 3 of 3 seasons (+1.9 to +2.6 points, z about 1.3 on the swapped legs), which is below the rungs live tickets use.
6. **Tail-total boosters: REJECT.** The run-efficiency environment has correlation −0.04 with the total's miss against the close and 0.01 with its size, over 1,020 games.
7. **NO ceilings: no rule; the standing ban is supported.** NO ceilings on efficient backs are the weakest rushing legs in three independent views (model: 92.0% vs 93.2% rated; real Kalshi legs: 9 of 16 at an 85.4c ask).
8. **Cross-season memory adds nothing.** On the 25% of back-games the old 8-game stand-in could not rate, the new feature's slope is zero (breakouts −0.3 ± 2.5 points per SD).
9. **The signal is steady per-carry gain, not explosiveness, and plain yards per carry carries it just as well.** Low explosive-run rate alone leaves 100+ legs at 20.1% against 19.9% rated; low steady gain leaves them at 9.7%. Plain 8-game yards per carry gives 9.5%. The stand-in is no better than the simplest efficiency number.

---

## 2. What is new in this pass

| Item | Earlier passes | This pass |
|---|---|---|
| Feature window | Same-season last 8 games, at least 30 carries; blind in weeks 1–4 | `nxeb`: all prior games since 2020, season-decayed, shrunk to the league mean; `nx16`: last 16 games across seasons; `dnx16`: the same stand-in allowed by the opposing defence over its last 16 games |
| Cut points | Full-sample terciles (CLA-600 fixed 3.31 / 3.83) | Terciles from earlier seasons only, recomputed for each test season |
| Walk-forward | CLA-600: fit 2022–23, score 2024–26 once | Expanding: fit on all seasons before S, score S, for S = 2023…2026 |
| `TOTAL_DN15` | 2022–23 only (sharp archive ended Feb 2024) | 2024–26 from the CLA-594 line file (1,596 team-games) |
| NO ceilings | Player stand-ins null; no cell by efficiency tier with as-of cuts | C90 and C95 by tier, plus the 100+/125+ mirror of the breakout veto |
| Boosters | 64 slope tests on 8-game windows | Game-level environment from cross-season offence and defence terms |
| Real legs | Tagged with play-level stuff rate | Tagged with the cross-season tier (99 priced leg-sides) |
| Mechanism | Not separated | Steady gain vs explosive rate vs plain yards per carry, each with as-of terciles |
| Selection | Cell hit rates only | Weekly top-3 and top-5 replays: by rating, by tier preference, by walk-forward adjusted rating |

---

## 3. Data, guards and what could not be verified

### 3.1 Sources

| File | Rows | Use |
|---|---:|---|
| `data/raw/nfl_week_2020..2025.csv`, `data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv` | 9,270 RB/FB player-games with a carry | Rebuilt per-game carries, yards, runs of 10+ and 20+ (`pg902.jsonl`). The row count equals CLA-136's exactly |
| `CLA-600_scripts/j.jsonl` (copied to `in_j600.jsonl`) | 5,182 back-games, 2022–26 | CLA-081 M2 walk-forward rung probabilities for 25/40/50/60/75/100/125 rushing yards, outcomes, closing implied team total |
| `CLA-594_scripts/team_game_moves.jsonl` (copied) | 1,596 team-games, 2024–26 | Implied team total at the early snapshot, and at the close |
| `CLA-321_scripts/kx_rush_graded_legs.jsonl` (copied) | 174, of which 99 priced and graded | Real Kalshi rushing leg-sides, Nov 1–Dec 25 |

### 3.2 Guards

- **Holdout.** The 2026 weekly file is the Dec 26 10:28 AM guardian copy, capped at week 16. The CLA-600 panel was already filtered to kickoffs before Dec 27. No Dec 27+ result is in any table here.
- **No look-ahead.** Every feature for a game uses only that player's or defence's earlier games. The league mean used for shrinkage and all tercile cuts come from seasons before the test season.
- **Replication check.** My rebuilt 8-game stand-in equals the CLA-600 `nx` value on every row where both exist (689 / 723 / 747 / 713 / 518 rows for 2022–26).
- **Tools.** Python was refused in this runner. Every number came from single-line `jq` programs (saved in `CLA-902_scripts/README.md`). No SQLite file was opened. The prototype in section 9 has never been executed.

### 3.3 Not verified

- **The true yards-before-contact column.** Not in the repo; web access is withheld from research workers and I did not route around that.
- **Whether the market already prices the stand-in.** There is no settled panel of rushing asks beyond 99 leg-sides. All gaps below are against the model, not against a price, unless stated.
- **Dabble.** The graded Dabble file has 8 rushing rows. No Dabble test was possible; section 8 gives arithmetic only.
- **The early-snapshot definition.** CLA-594's "early" line is the last snapshot at least 40 hours before kickoff. CLA-600 used a Tuesday open. The two are not the same event, which limits the `TOTAL_DN15` comparison (section 6.3).

---

## 4. Exact feature definitions

For a back-game with carries `car`, yards `yds`, runs of 10+ `r10` and runs of 20+ `r20`:

```
ny = yds − 10·r10 − 10·r20        # upper bound on yards from non-explosive carries
nc = car − r10                    # non-explosive carries
```

| Feature | Definition | Coverage of the 5,182-row panel |
|---|---|---|
| `nx8` (old) | Σny / Σnc over the player's last 8 same-season games; null under 30 carries | 3,390 rows (65%) |
| `nxeb` (new) | (Σ w·ny + 100·μ) / (Σ w·nc + 100) over all earlier games since 2020; w = 1.0 same season, 0.5 previous season, 0.25 older; μ = league Σny/Σnc over seasons before the test season | 5,072 rows (98%) |
| `nx16` (new) | Σny / Σnc over the player's last 16 games across seasons; null under 60 carries | 4,461 rows (86%) |
| `dnx16` (new) | Σny / Σnc allowed to RBs by today's opponent over its last 16 games across seasons; null under 8 games | 5,072 rows |
| `mnx` | z(`nxeb`) + z(`dnx16`): efficient back against a soft run defence | 5,072 rows |
| `eff_tier` | `low` / `mid` / `high` by terciles of `nx8` over panel rows of earlier seasons; `thin` when `nx8` is null | cuts for 2026: 3.146 and 3.647 |

The shrinkage constant (100 non-explosive carries) and the season weights were set before any outcome was read and were not tuned. Standardisation for season S uses the mean and SD of seasons before S (`nxeb`: mean 3.44, SD 0.19–0.21 in every fold).

The cross-season feature rates 248–277 more back-games per season than the 8-game one (mostly weeks 1–4).

---

## 5. Method

- **Baseline.** CLA-081 M2 rung probabilities, already out of sample for 2022–26.
- **Leg classes** (one leg per back-game per class):

| Class | Leg | Selection |
|---|---|---|
| F80 / F85 / F90 | YES floor | tightest rung with baseline p ≥ 0.80 / 0.85 / 0.90 |
| C90 / C95 | NO ceiling | lowest rung with baseline NO p ≥ 0.90 / 0.95 |
| B75 / B100 / B125 | YES breakout | rung 75 when p ≥ 0.25; 100 when p ≥ 0.15; 125 when p ≥ 0.08 |

- **Seasons.** 2022 is burn-in for cut points. Test seasons are 2023–2026 (the walk-forward cell test needs one fitted season, so it scores 2024–26).
- **Tests.** (a) Slope of the residual (hit − rated) on the standardised feature, in points of hit rate per SD, week-clustered. (b) Tercile cells with as-of cuts. (c) Walk-forward shift: fit on all earlier seasons, score the next; report the Brier change against an intercept-only recalibration, so the feature gets no credit for fixing the baseline's level. (d) By-season signs.
- **Standard errors.** Week-clustered unless stated. For the breakout cells the clustered SE came out below the plain binomial one, so I quote the Poisson-binomial z (the conservative figure).

### 5.1 Baseline calibration, 2022–2026

| Class | Legs | Hit % | Rated % | Diff ± SE | Brier |
|---|---:|---:|---:|---:|---:|
| F80 | 1,989 | 86.2 | 85.8 | +0.4 ± 0.7 | 0.1181 |
| F85 | 1,462 | 90.5 | 90.0 | +0.4 ± 0.7 | 0.0865 |
| F90 | 828 | 92.5 | 93.1 | −0.6 ± 0.9 | 0.0691 |
| C90 | 4,757 | 93.3 | 93.1 | +0.2 ± 0.4 | 0.0622 |
| C95 | 3,613 | 96.3 | 96.7 | −0.4 ± 0.3 | 0.0354 |
| B75 | 1,856 | 37.5 | 37.7 | −0.2 ± 1.1 | 0.2231 |
| B100 | 1,171 | 23.2 | 23.0 | +0.3 ± 1.2 | 0.1718 |
| B125 | 780 | 12.1 | 13.2 | −1.2 ± 1.3 | 0.1036 |

The baseline is level in every class. Floors sit almost entirely at 25+ yards (F85: 1,299 of 1,462; F90: 812 of 828), so these are deep protected-floor rungs.

---

## 6. Results

### 6.1 Residual slopes, 2023–2026 (points of hit rate per 1 SD; z in brackets)

| Class | Legs | `nxeb` | `nx16` | `dnx16` | `nx8` (old) | `mnx` |
|---|---:|---:|---:|---:|---:|---:|
| F80 | 1,618 | +0.70 (0.8) | +0.46 (0.5) | +1.02 (1.4) | +1.20 (1.0) | +0.82 (1.4) |
| F85 | 1,140 | +1.25 (1.4) | +1.63 (2.0) | −0.34 (−0.4) | +1.00 (0.7) | +0.60 (1.0) |
| F90 | 647 | +0.70 (0.5) | +1.29 (1.1) | −1.16 (−1.2) | +0.47 (0.2) | −0.07 (−0.1) |
| C90 | 3,696 | −0.69 (−1.8) | −0.79 (−1.9) | −0.05 (−0.1) | −0.72 (−1.6) | −0.37 (−1.3) |
| C95 | 2,824 | +0.17 (0.4) | −0.25 (−0.6) | +0.16 (0.4) | +0.08 (0.2) | +0.16 (0.6) |
| B75 | 1,520 | +2.15 (2.2) | +1.22 (1.0) | −0.51 (−0.4) | +1.42 (1.3) | +1.07 (1.4) |
| B100 | 964 | +2.19 (2.1) | +1.95 (1.5) | +0.61 (0.5) | +2.72 (2.4) | +1.46 (1.9) |
| B125 | 554 | +0.83 (0.9) | +0.65 (0.5) | −0.32 (−0.2) | +1.00 (0.9) | +0.33 (0.5) |

- 40 tests; 4 pass |z| 2 (about 2 expected by chance); none passes the Bonferroni bar of about 3.2.
- The defence term `dnx16` is null in all 8 classes (largest |z| 1.4). The matchup sum is weaker than the offence term alone.
- `nxeb` slope by season (2023 / 2024 / 2025 / 2026):
  - Floors flip: F80 −2.9 / +4.1 / +3.3 / −0.3; F85 −0.9 / +4.5 / +2.2 / −0.4; F90 −2.8 / +3.7 / +3.3 / −3.5.
  - Breakouts and C90 hold their sign in 4 of 4: B75 +1.0 / +3.3 / +2.6 / +3.7; B100 +3.1 / +2.3 / +2.3 / +1.5; C90 −0.9 / −0.2 / −0.8 / −0.7.

### 6.2 Walk-forward shift on `nxeb` (fit on seasons before S, score S; Brier change ×10⁻⁴ vs intercept-only, positive = better)

| Class | Legs | Gain | t | By season 2023 / 24 / 25 / 26 |
|---|---:|---:|---:|---|
| F80 | 1,618 | −7.78 | −3.50 | −5.5 / −22.8 / +0.4 / −1.6 |
| F85 | 1,140 | −1.45 | −0.70 | +1.8 / −10.3 / +4.3 / −1.5 |
| F90 | 647 | −5.70 | −1.14 | −19.5 / −5.1 / +9.2 / −13.2 |
| C90 | 3,696 | +0.23 | 0.31 | +0.7 / −1.0 / +0.9 / +0.3 |
| C95 | 2,824 | −0.39 | −1.13 | +0.3 / −0.7 / −1.0 / −0.0 |
| B75 | 1,520 | +5.45 | 1.56 | +2.1 / +6.6 / +4.3 / +10.1 |
| B100 | 964 | +2.49 | 0.40 | +3.7 / +4.8 / −1.8 / +3.5 |
| B125 | 554 | +0.63 | 0.28 | −1.9 / +2.7 / −1.1 / +3.1 |

**Reading.** A linear shift hurts protected floors (the fitted floor slope changes sign between folds) and is flat on NO ceilings. It helps B75 in 4 of 4 seasons, but at t 1.56. This closes the "probability shift" route for the cross-season feature, as CLA-600 closed it for the 8-game one.

### 6.3 `TOTAL_DN15` out of sample, 2024–2026

Flag: game total (sum of both implied team totals) down 1.5+ from the early snapshot to the close.

| Class | Flagged legs | Hits | Hit % | Rated % | Diff ± SE | CLA-600 fit period (2022–23) |
|---|---:|---:|---:|---:|---:|---:|
| F80 | 105 | 91 | 86.7 | 85.8 | +0.9 ± 3.8 | −8.6 |
| F85 | 71 | 64 | 90.1 | 90.1 | 0.0 ± 3.2 | −8.8 (81.0 vs 89.8, n 100) |
| F90 | 40 | 38 | 95.0 | 92.9 | +2.1 ± 3.5 | −14.9 |

- By season the F85 gap is −6.1 (19 legs) / −1.0 (29) / +6.4 (23). No pattern.
- The fit-period F85 gap of −8.8 sits 2.7 SE below the out-of-sample estimate.
- A team's own implied total down 1.5+ (22–38 flagged floors) gives −6.4 ± 7.0, −4.2 ± 7.4 and −1.1 ± 8.2: too thin to say anything.
- Unflagged floors: 86.4 / 91.1 / 92.9% against 85.8 / 90.0 / 92.8 rated.
- **Decision: retire the floor haircut.** This matches CLA-895, which retired the receiver version (59 of 60 out of sample). The caveat is the different "open" (40 hours before kickoff here, Tuesday there). A true forward test needs the 5-minute capture CLA-600 specified.
- Side observation, not a rule: after a total drop, 125+ breakouts hit 1 of 30 (rated 14.5%; exact one-sided p about 0.055) and 100+ hit 9 of 54 (16.7% vs 23.9%). It is one of 48 cells in this table.

### 6.4 Low-efficiency breakout veto with as-of cuts (`BRK_LOW_EFF_V2`)

Flag: `eff_tier = low` (bottom third of `nx8`, cut from earlier seasons; 3.29 for 2023, 3.14 / 3.13 / 3.15 for 2024–26).

| Class | 2023 | 2024 | 2025 | 2026 | Pooled hits / legs | Hit % | Rated % | Expected hits | z (Poisson-binomial) |
|---|---|---|---|---|---:|---:|---:|---:|---:|
| B75 | 51/171 | 24/70 | 17/76 | 14/60 | 106 / 377 | 28.1 | 33.8 | 127.6 | −2.4 |
| B100 | 12/94 | 6/42 | 2/41 | 0/29 | 20 / 206 | 9.7 | 19.7 | 40.6 | −3.6 |
| B125 | 2/48 | 1/18 | 0/14 | 0/10 | 3 / 90 | 3.3 | 11.0 | 9.9 | −2.3 |

- Season gaps (hit − rated): B100 −6.6 / −6.1 / −15.7 / −18.9; B75 −2.9 / −0.6 / −12.8 / −10.9; B125 −6.2 / −6.4 / −12.3 / −10.4. Negative in 12 of 12 cells (the three classes share back-games, so these are not 12 independent tests).
- 45 different backs and 62 weeks stand behind the B100 cell; the largest single back is 7.8% of its legs. Player-clustered SE 2.0 points.
- Other tiers, B100: `mid` 68 of 279 (24.4% vs 21.3%), `high` 112 of 372 (30.1% vs 26.6%). The shortfall is confined to the bottom third.
- **Dose-response against CLA-600.** Its fixed cut of 3.31 flagged 185 legs in 2024–26 (13.5% vs 20.3%). The stricter as-of cut near 3.14 flags 112 legs in the same seasons and they hit 8 (7.1%).
- **B75 no longer disagrees.** CLA-600 reported B75 moving the other way under the fixed cut. Under as-of cuts it is negative in all four seasons.
- **No implied-total interaction.** Low tier with ITT ≤ 20: 9 of 74 (12.2%). Low tier with ITT > 20: 11 of 132 (8.3%). The `_LOW_ITT` suffix CLA-600 attached is not supported; drop it.
- **Walk-forward cell shift** (tier shifts fitted on earlier seasons, shrunk by n/(n+100), scored on 2024–26, vs intercept-only):

| Class | Legs | Brier gain ×10⁻⁴ | t | By season 2024 / 25 / 26 |
|---|---:|---:|---:|---|
| B100 | 637 | +19.68 | 2.72 | +20.0 / −0.4 / +47.6 |
| B75 | 966 | +5.78 | 1.38 | −1.1 / +4.5 / +16.6 |
| B125 | 367 | −7.19 | −1.07 | −26.1 / +3.2 / +5.6 |

- **Independence.** This is the same panel CLA-600 used. What is new is the as-of cut, the 2023 season as a scored season, the by-season and dose-response evidence, and the expanding walk-forward. It is a tighter test of a registered hypothesis, not fresh data.
- **Status: shadow veto, action `SWITCH_PLAYER`.** Best forward t is 2.72, under the 3.0 bar. The likely mechanism is a baseline with no efficiency term over-rating the right tail of high-volume, low-efficiency backs. That is a model defect, and a price may already reflect it; no priced breakout leg exists to check.

### 6.5 Protected floors by tier (`FLOOR_HIGH_EFF_PREF`)

| Class | Tier | 2023 | 2024 | 2025 | 2026 | Pooled hits / legs | Hit % | Rated % |
|---|---|---|---|---|---|---:|---:|---:|
| F80 | high | 81/91 | 153/172 | 162/178 | 93/103 | 489 / 544 | 89.9 | 86.0 |
| F80 | rest | 302/344 | 211/259 | 195/234 | 208/237 | 916 / 1,074 | 85.3 | 86.0 |
| F85 | high | 64/69 | 119/130 | 143/152 | 85/91 | 411 / 442 | 93.0 | 89.8 |
| F85 | rest | 193/213 | 155/176 | 140/159 | 139/150 | 627 / 698 | 89.8 | 90.0 |
| F90 | high | 28/30 | 92/96 | 97/100 | 63/67 | 280 / 293 | 95.6 | 93.2 |
| F90 | rest | 76/83 | 106/119 | 62/71 | 77/81 | 321 / 354 | 90.7 | 92.5 |

- High-tier floors beat their rating in every season in every class (F85: +3.2 / +1.8 / +3.7 / +4.1; F90: +0.3 / +3.0 / +3.6 / +0.6; F80: +2.1 / +3.0 / +5.6 / +4.0). The classes are nested, so this is one pattern seen three ways.
- High minus rest in realised hit rate: F80 +4.6 points (binomial z 2.7), F85 +3.2 (z 1.9), F90 +4.9 (z 2.5). 50 different backs in the F85 high cell.
- The low tier does not carry the mirror reliably: F85 low is +2.4 / −4.8 / −2.6 / −8.8 by season (215 of 245 pooled, 87.8% vs 89.6%); F90 low is negative in 4 of 4 but on 96 legs (85 hits, z −1.4).
- **As a probability shift it fails.** The walk-forward cell shift gains +2.5, +1.8 and +0.6 ×10⁻⁴ on F80 / F85 / F90 (t 0.78, 0.52, 0.18).
- One post hoc cell worth logging only: low tier with ITT ≤ 20 at F85 hit 67 of 82 (81.7% vs 89.9% rated, z −2.1).
- **Status: log-only label.** Section 6.11 shows that preferring these backs does not raise the realised hit rate of the weekly best F85 or F90 floors. The label is written to the shadow feed for the forward test and changes no order, p, leg or rung. It agrees in direction with CLA-136's 2026 stuff-rate flag.

### 6.6 NO ceilings

| Cell | Legs | Hit % | Rated % | Diff ± SE |
|---|---:|---:|---:|---:|
| C90, `nxeb` bottom third | 1,281 | 93.7 | 93.2 | +0.5 ± 0.7 |
| C90, `nxeb` top third | 1,033 | 92.0 | 93.2 | −1.2 ± 0.7 |
| C95, `nxeb` bottom third | 1,040 | 96.1 | 96.7 | −0.6 ± 0.6 |
| C95, `nxeb` top third | 672 | 96.3 | 96.6 | −0.3 ± 0.7 |
| C90 at 100+/125+, low tier (mirror of 6.4) | 627 | 95.5 | 94.1 | +1.4 ± 0.9 |
| C90 at 100+/125+, high tier | 466 | 92.7 | 93.7 | −1.0 ± 1.2 |

- The mirror of the breakout veto exists but is small (+1.4 points) and flips by season on C90 low (+2.9 / +3.0 / −2.2 / −0.2). The walk-forward cell shift is −0.2 (C90) and −0.8 (C95) ×10⁻⁴.
- Among backs the 8-game stand-in can rate, the C90 slope is −1.07 ± 0.35 per SD (z −3.0): the more efficient the back, the more often the ceiling breaks. C95 shows nothing (−0.01).
- **No ceiling rule is proposed.** Player NO ceilings stay banned. If one is ever proposed, "efficient back" is a reason against it.

### 6.7 Does cross-season memory help where the old stand-in was blind?

| Class | Blind legs (old stand-in null) | `nxeb` slope ± SE |
|---|---:|---:|
| F80 | 206 | −1.5 ± 2.8 |
| F85 | 128 | −5.0 ± 2.1 (wrong sign) |
| F90 | 65 | −3.2 ± 3.0 |
| C90 | 1,290 | +0.4 ± 1.0 |
| C95 | 1,176 | +0.6 ± 0.8 |
| B75 | 187 | −0.3 ± 2.5 |
| B100 | 107 | −0.3 ± 2.1 |

No. Every useful contrast in this report lives in rows the same-season 8-game stand-in already covered. Last season's efficiency does not carry over into early-season legs. Keep `nx8`; do not build the cross-season version into the shadow feed.

### 6.8 Tail-total boosters

Environment E = sum over both teams of z(`nxeb` of the lead back) + z(`dnx16` of the defence it faces). 1,020 regular-season games, 2023–26. E has SD 2.1; cells are E < −0.9, middle, E > 0.9.

| Booster leg | Low E | Middle | High E |
|---|---:|---:|---:|
| NO Over (close + 14) | 243/298 = 81.5% | 295/339 = 87.0% | 319/383 = 83.3% |
| NO Under (close − 14) | 270/298 = 90.6% | 304/339 = 89.7% | 338/383 = 88.3% |
| NO Over (close + 10) | 76.2% | 77.3% | 76.2% |
| NO Under (close − 10) | 81.9% | 82.6% | 77.8% |

- Correlation of E with (total − close): −0.04. With |total − close|: 0.01.
- The middle cell's 87.0% on NO Over is a non-monotone bump (middle vs both ends 4.5 ± 2.3 points, one of 14 comparisons in this block); high-E by season is 82.4–84.2%.
- **REJECT.** Rushing efficiency says nothing about extreme totals beyond the closing line, as CLA-136 found with 8-game windows.

### 6.9 Real Kalshi rushing legs (99 priced, graded leg-sides; 10 slates, Nov 1–Dec 25)

| Side | Tier (`nxeb`) | Hits / legs | Hit % | Mean ask |
|---|---|---:|---:|---:|
| YES | all | 28 / 34 | 82.4 | 78.2c |
| YES | low | 10 / 10 | 100 | 82.9c |
| YES | mid | 11 / 14 | 78.6 | 74.0c |
| YES | high | 7 / 10 | 70.0 | 79.4c |
| NO | all | 51 / 65 | 78.5 | 86.0c |
| NO | low | 18 / 21 | 85.7 | 81.7c |
| NO | mid | 24 / 28 | 85.7 | 89.6c |
| NO | high | 9 / 16 | 56.3 | 85.4c |

- NO ceilings on high-tier backs: 9 of 16 against an 85.4c ask. This agrees with 6.6 and with CLA-415's clean-stuff cell (74.1% vs 87.0c on 27 legs). CLA-415 found most rushing NO misses fell on one slate (Nov 29), so treat it as one cluster.
- YES legs run opposite to 6.5 (low 10 of 10, high 7 of 10) on 34 legs. Too few to weigh, but it is the only priced evidence and it does not support a floor preference. Only 2 of the 34 were `*PROT`.

### 6.10 Which part of efficiency carries the signal?

As-of terciles of three 8-game measures: steady gain (`nx8`), plain yards per carry, and explosive rate (runs of 10+ per carry). 2023–2026; z is Poisson-binomial against the rating.

| Class | Cell | Hits / legs | Hit % | Rated % | z |
|---|---|---:|---:|---:|---:|
| B100 | low steady gain | 20 / 206 | 9.7 | 19.7 | −3.6 |
| B100 | low plain yards per carry | 18 / 189 | 9.5 | 19.4 | −3.5 |
| B100 | low explosive rate | 39 / 194 | 20.1 | 19.9 | +0.1 |
| B100 | low steady gain, explosive rate not low | 11 / 120 | 9.2 | 20.2 | −3.0 |
| B100 | low explosive rate, steady gain not low | 30 / 108 | 27.8 | 20.6 | +1.9 |
| B75 | low steady gain | 106 / 377 | 28.1 | 33.8 | −2.4 |
| B75 | low plain yards per carry | 92 / 355 | 25.9 | 33.5 | −3.1 |
| B75 | low explosive rate | 105 / 337 | 31.2 | 34.6 | −1.3 |
| F85 | high steady gain | 411 / 442 | 93.0 | 89.8 | +2.2 |
| F85 | high plain yards per carry | 437 / 470 | 93.0 | 89.9 | +2.2 |
| F85 | high explosive rate | 373 / 412 | 90.5 | 89.9 | +0.4 |
| F85 | high explosive rate, steady gain not high | 131 / 151 | 86.8 | 90.2 | −1.4 |
| F90 | high steady gain | 280 / 293 | 95.6 | 93.2 | +1.6 |
| F90 | high explosive rate, steady gain not high | 78 / 90 | 86.7 | 92.5 | −2.1 |
| F90 | high steady gain, explosive rate not high | 103 / 106 | 97.2 | 92.8 | +1.8 |
| F85 | low steady gain and low explosive rate | 81 / 99 | 81.8 | 89.7 | −2.6 |

- **Steady gain matters; explosive rate does not.** This is the split the catalog describes (yards before contact against yards after), seen through stand-ins. A back's past rate of long runs says nothing about his next 100-yard game or his floor.
- **Plain yards per carry does the same job.** 148 of the 206 low-tier B100 legs are low on both measures. Where only one is low the cells are small and inconclusive (steady gain only: 9 of 58; yards per carry only: 7 of 41). On B75 plain yards per carry is slightly stronger.
- **"Boom-bust" backs are the weak floors.** High explosive rate without high steady gain: 78 of 90 at F90 against a 92.5% rating.
- These are 64 post hoc cells. They describe the mechanism; none is a rule.

### 6.11 Selection replays: does it raise the hit rate of the legs we would pick?

**Replay A: hard preference.** Each week take the best N floors of the class, 2023–2026 (70 weeks). "Preference" lists high-tier backs first, then by rating.

| Class | N per week | By rating | High tier first |
|---|---:|---:|---:|
| F85 | 3 | 197 / 210 = 93.8% | 195 / 210 = 92.9% |
| F85 | 5 | 324 / 350 = 92.6% | 323 / 350 = 92.3% |
| F90 | 3 | 195 / 205 = 95.1% | 196 / 205 = 95.6% |
| F90 | 5 | 312 / 330 = 94.5% | 308 / 330 = 93.3% |

**Replay B: walk-forward adjusted rating.** Tier shifts fitted on earlier seasons (shrunk by n/(n+100)), scored on 2024–2026; best N by rating against best N by adjusted rating.

| Class | N | By rating | By adjusted rating | Swapped in | Swapped out |
|---|---:|---:|---:|---:|---:|
| F80 | 3 | 140 / 156 = 89.7% | 144 / 156 = 92.3% | 53 / 57 | 49 / 57 |
| F80 | 5 | 234 / 260 = 90.0% | 239 / 260 = 91.9% | 58 / 64 | 53 / 64 |
| F85 | 3 | 148 / 156 = 94.9% | 148 / 156 = 94.9% | 45 / 48 | 45 / 48 |
| F85 | 5 | 242 / 260 = 93.1% | 240 / 260 = 92.3% | 49 / 53 | 51 / 53 |
| F90 | 3 | 149 / 154 = 96.8% | 148 / 154 = 96.1% | 22 / 23 | 23 / 23 |
| F90 | 5 | 241 / 252 = 95.6% | 239 / 252 = 94.8% | 37 / 40 | 39 / 40 |

- **At 90%+ (F85, F90) nothing improves.** Changes are −0.9, −0.3, +0.5, −1.2 points in replay A and 0.0, −0.8, −0.7, −0.8 in replay B. The weekly best floors already hit 93–97%, and the preference trades higher-rated legs for lower-rated ones.
- **At F80 the adjusted rating helps in 3 of 3 seasons** (top 3: 87.0→90.7, 90.7→92.6, 91.7→93.8; top 5: 85.6→88.9, 91.1→92.2, 93.8→95.0). In the top-5 replay the swapped-in legs hit 58 of 64 against 53 of 64 swapped out (z about 1.3; the top-3 swaps overlap with these). F80 reaches into 40+ and 50+ rungs, so efficiency matters more as the rung tightens, in line with 6.4.
- F80 legs sit below the 90% floor used on live tickets. This changes no live leg; it marks where a forward test should look.
- The sibling box-rate brief that finished during this run (CLA-901, pass 4 on NFL-09) reports the same shape from a different input: an effect at mid rungs and 100+, none on 90%+ floors or NO ceilings. Two independent rushing features agreeing on where there is nothing to find is the most useful cross-check available here.

---

## 7. Verdict by pipeline

| Pipeline | Verdict | Basis |
|---|---|---|
| 90%+ protected star floors | **REJECT as a shift and as a selector; `FLOOR_HIGH_EFF_PREF` is a log-only label** | 6.2 (t −3.5 to −0.7), 6.5 (12 of 12 cells positive, shift t ≤ 0.8), 6.11 (weekly best F85/F90 floors: −1.2 to +0.5 points), 6.9 (priced YES legs opposite, n 34) |
| 80–89% floor rungs (not used live) | **Lead only** | 6.11: adjusted rating +1.9 to +2.6 points, 3 of 3 seasons, z about 1.3 |
| NO ceilings | **REJECT; ban supported** | 6.6, 6.9 |
| Right-tail breakouts | **Shadow veto `BRK_LOW_EFF_V2` (switch player); not promotable** | 6.4: 20 of 206 vs 19.7% rated; forward t 2.72 |
| Tail-total and spread boosters | **REJECT** | 6.8 |
| `TOTAL_DN15` floor haircut (CLA-600) | **RETIRE the haircut; keep re-quote** | 6.3: 64 of 71 out of sample |
| Cross-season feature | **REJECT; keep the 8-game stand-in** | 6.7 |
| Dabble 16-leg | **Untested** (8 rushing rows on disk) | section 8 arithmetic only |
| Pre-bet and post-mortem audit | **Adopt as labels only** | section 9 |

Standing rules are unchanged. Protected Picks stay on for every Kalshi parlay, `*PROT` stays mandatory on every YES player prop, Dabble slips stay at exactly 16 legs, and if a safer ceiling rung is at its exposure cap the answer is a different player, never a tighter rung. The one shadow action is "switch player" on the breakout veto; every other tag is a label.

---

## 8. What the numbers mean for a ticket (arithmetic, not a forecast)

- **Protected floor leg.** High-tier floors beat their rating (93.0% vs 89.8% at F85), but once legs are chosen by rating the weekly best floors hit the same with or without the preference (6.11). No ticket-level gain is claimed for 90%+ floors.
- **Dabble 16-leg slip.** Sixteen legs at 90% win 18.5% of the time, and nothing in this report moves that number. If the F80 lead in 6.11 were real, one swapped 80–89% rushing leg (90.6% vs 82.8%) would multiply a slip's win probability by about 1.09, but that rests on 64 swapped legs and no Dabble rushing prices exist on disk.
- **Combo multiplier efficiency.** A low-tier 100+ breakout rated 19.7% that truly hits 9.7% cuts a ticket's real win probability to about half of what the rating implies. The posted multiplier would need to be about 2.0× larger for the same value. On a $5.00 ticket that would be worth $5.00 in expectation if every rating were right, that leg alone cuts the expected return to about $2.50.
- **Volume.** The veto touches 29–94 B100 candidates a season. The floor label touches about 110 F85 candidates a season.

---

## 9. Prototype, pseudocode and shadow schema

Prototype file: `CLA-902_scripts/ybc_pass4_shadow.py` (standard library only, **never executed**; run `python3 ybc_pass4_shadow.py --selftest` first). Stage programs: `stage_feat902.jq`, `stage_legs902.jq`.

```
# Tuesday, once per week (features are frozen until the next Tuesday)
for each RB with carries this season:
    h8   = last 8 same-season games before this week
    nx8  = Σ(yds − 10·r10 − 10·r20) / Σ(car − r10) over h8     if Σcar ≥ 30 else None
cut_lo, cut_hi = terciles of nx8 over eligible back-games of all earlier seasons
                 (2026: 3.146, 3.647; recompute for 2027 from 2022–2026)
eff_tier = thin if nx8 is None else low if nx8 < cut_lo else high if nx8 > cut_hi else mid

# Per candidate leg, at pool build
tags = []; action = NONE
if leg.market == rush_yds and leg.side == yes and leg.rung >= 75 and eff_tier == low:
    tags += BRK_LOW_EFF_V2;            action = SWITCH_PLAYER        # shadow
if leg.market == rush_yds and leg.side == yes and leg.rung <= 60 and eff_tier == high:
    tags += FLOOR_HIGH_EFF_PREF;       action = max(action, TAG)     # log only
if leg.market == rush_yds and leg.side == yes and leg.rung <= 60 and eff_tier == low and itt <= 20.0:
    tags += FLOOR_LOW_EFF_LOW_ITT;     action = max(action, TAG)     # log only
if leg.side == no and leg.is_player_prop:
    tags += LINT_PLAYER_NO                                           # standing ban
    if eff_tier == high: tags += NO_CEIL_HIGH_EFF
if leg.side == yes and leg.is_player_prop and not leg.prot:
    tags += LINT_YES_NOT_PROT                                        # standing rule
emit shadow_row(promoted = False, stake_usd = 0.00)                  # never changes p
```

`FLOOR_HIGH_EFF_PREF` is written to the feed and used for nothing: section 6.11 found no gain from ordering by it. The prototype gates all efficiency tags on `market == rush_yds`; the two lints add a tag and leave the action unchanged.

**Shadow schema `cla902.nfl10_wf4.v1`** (one JSON line per candidate leg per pool build):

| Field | Type | Notes |
|---|---|---|
| `schema`, `ts_utc`, `slate_date` | str | |
| `game_id`, `team`, `opp`, `player_id`, `player` | str | |
| `market`, `rung`, `side`, `prot` | str, num, str, bool | `market = rush_yds` |
| `features.nx8`, `features.nx8_carries` | float or null, int | same-season last 8 |
| `features.nxeb`, `features.nxeb_wnc` | float, float | logged for audit only (6.7) |
| `features.cut_lo`, `features.cut_hi`, `features.eff_tier` | float, float, str | as-of cuts |
| `features.itt`, `features.ybc_src` | float, str | `ybc_src = "none"` until a PFR file is loaded |
| `model_p`, `ask`, `bid`, `mid` | float | quote at build time |
| `tags`, `action` | list, str | `NONE`, `TAG`, `SWITCH_PLAYER` |
| `promoted`, `stake_usd` | bool, float | always `false`, `0.00` |
| `result`, `actual_yds` | null until graded | |

---

## 10. Promotion criteria (pre-registered)

All require Blaine's yes before anything live changes, a forward t-stat ≥ 3.0, and paper testing on single contracts first.

1. **`BRK_LOW_EFF_V2`.**
   - Unit: priced YES rushing quotes at 75+ on `low`-tier backs, one per back-game (the deepest rung).
   - Promote if the residual against the mid is ≤ −5 points with t ≤ −3.0 on at least 150 quotes, negative in at least 2 of 3 monthly blocks.
   - Kill at 150 quotes if the residual is above −1.5 points.
   - Power: at the measured −10 points, about 145 quotes give t 3; at half that, about 580. With 29–94 candidates a season this is a 2027–2028 result, not a January one.
2. **`FLOOR_HIGH_EFF_PREF`.**
   - Unit: priced `*PROT` YES rushing floors, tagged vs untagged, same slates.
   - It is a label today. Keep logging it if the tagged-minus-untagged residual against the mid is ≥ 0 after 200 tagged quotes; stop logging it if that is ≤ −2 points.
   - It becomes a tiebreaker only if a forward weekly top-N replay (6.11, replay A) shows a gain with t ≥ 3.0, and never a p shift without a new brief.
3. **Sealed holdout (Dec 27+).** When opened, score exactly two tests and count them in the ledger: H-902-1 (the B100 low-tier residual against the model) and H-902-2 (F85 high-tier minus rest). Nothing else from this report may be scored on it.
4. **`TOTAL_DN15`.** Retired as a haircut. Re-open only with a 5-minute line capture and 150 flagged floors.
5. **True yards before contact.** If the PFR weekly file is ever mirrored into the repo, run section 6.1 and 6.4 with `ybc_att8` in place of `nx8` as one registered test. Until then no further brief on this topic is worth a worker slot.

---

## 11. Multiple-testing ledger for this pass

| Block | Tests |
|---|---:|
| 6.1 slopes (8 classes × 5 features) | 40 |
| 6.1 tercile cells (8 × 3 features × 3) | 72 |
| 6.2 walk-forward linear shift | 8 |
| 6.3 total-move cells (8 classes × 6 flags) | 48 |
| 6.4–6.7 tier, blind-row and split cells | about 150 |
| 6.4 walk-forward cell shift | 8 |
| 6.8 booster rates and correlations | 14 |
| 6.9 real-leg cells | 8 |
| 6.10 decomposition cells (4 classes × 16) | 64 |
| 6.11 selection replays | 10 |
| **Total** | **about 425** |

A Bonferroni bar over 425 tests is about |z| 3.9. Nothing here passes it. The B100 low-tier cell (z −3.6) was a registered hypothesis from CLA-600, so its own family is the three breakout classes, where it passes. Family ID for `hypothesis_families.jsonl`: `nfl10_ybc_standins` (floor shift: dead; breakout veto: shadow; booster: dead; cross-season memory: dead; total-drop haircut: dead).

---

## 12. Limitations

- Stand-ins, not the stat. `nx8` is an upper bound on yards per non-explosive carry; it mixes line play with the back's own short-area ability.
- Model-relative gaps. The breakout result may be a missing efficiency term in the CLA-081 baseline that any market already prices.
- Shared panel. Sections 6.4 and 6.5 reuse the back-games CLA-600 analysed; only the cuts, the scored 2023 season and the walk-forward are new.
- Nested classes. F80 ⊃ F85 ⊃ F90 and B75 ⊃ B100 ⊃ B125 share back-games, so "12 of 12" counts one pattern three times.
- The early line in 6.3 is not the open CLA-600 used.
- Real priced legs: 99, from 10 slates, with one bad NO slate.
- Python was not available; the prototype and its tests have not run.

---

## 13. Files

All under `research/claude_architect/reports/CLA-902_scripts/`:

| File | Content |
|---|---|
| `pg902.jsonl` | 9,270 RB/FB player-games 2020–2026 (week ≤ 16 in 2026) |
| `feat902.jsonl` | As-of `nxeb`, `nx16`, `nx8s`, `dnx16` per back-game, 2022–26 |
| `j902.jsonl` | Cuts row + 5,182 panel rows with features, z-scores, terciles and 2024–26 line moves |
| `legs902.jsonl` | Leg table for the 8 classes |
| `a0_baseline.jsonl` … `a8_high_eff_floors.jsonl` | Outputs behind sections 5.1 and 6.1–6.9 |
| `a9_decomp.json`, `a10_selection_replay.jsonl`, `a11_wf_selection.jsonl` | Outputs behind sections 6.10 and 6.11 |
| `README_addendum.md` | Programs for a8–a11 and the player-cluster check (run after the packaging pass) |
| `in_j600.jsonl`, `in_moves594.jsonl`, `in_kx321.jsonl` | Copies of sibling inputs (sibling folders are being cleaned up) |
| `README.md`, `stage_feat902.jq`, `stage_legs902.jq`, `ybc_pass4_shadow.py` | Programs, golden values, unexecuted prototype |
