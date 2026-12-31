# CLA-956 — Walk-forward validation, pass 4: "A. Modeling & Features"

**Worker:** Claude Architect, Worker 2 · **Date:** 2026-12-30, 06:54 to about 07:30 AM PT
**Topic source:** `research/discovery/external_models_gap_audit_2026-12-23.md`, section A (lines 23–27): (1) DARKO per-stat decay half-lives, (2) MoneyPuck NHL starting-goalie probability, (3) talent-adjusted xG, (4) Dimers team-total anchoring.
**Earlier passes on this topic:** CLA-190 (walk-forward), CLA-280 (prototype), CLA-378 (leg rules), CLA-469 (post-mortem), CLA-561 (cross-sport), CLA-654 (live and sharp inputs). This pass does not repeat them.
**Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB only. Research only. No bets, no RFQs, no SQLite or `-wal`/`-shm` files, no production edits, no daemon restarts, no commits, no pushes.
**Holdout:** no result from a game dated December 27, 2026 or later was read. The box table ends December 25, the main standard leg panel ends December 25, and the December 26 forward day (standard legs) and the placed protected legs (ticker date tokens `26DEC21`, `26DEC23`, `26DEC25`, `26DEC26`) end December 26, each behind an explicit date filter.
**Execution:** `python3` was refused in this runner, so every number comes from single-line `jq` programs run in this session (saved in `CLA-956_scripts/PROGRAMS.md`). The Python file beside it is a port and **has not been executed**.
**Personas:** Devon built the tests; **[Maya]** marks the red-team audit notes.

---

## 0. Bottom line

**Verdict: nothing is promoted. Stake impact is $0.** Every probability arm built from the improved projection loses to, or ties, the last pre-tip Kalshi mid on 90c+ legs.

| Item | Verdict | Evidence |
|---|---|---|
| A1 per-stat half-lives (DARKO) | **REJECT** (third pass, now with half-lives that the data can identify) | Per-stat picks against one shared pick: −0.004 deviance on points in 2025-26 (z −2.4), exactly 0.000 forward in 2026-27 |
| Two-speed rule with cross-season carry (new) | **SHADOW ONLY** as a projection | Better projection (rebounds −3.3%, z −6.1; first seven games of a season −4% to −9%), but five arms on 5,180 test legs are all null against the mid (90c+: +0.00002 to +0.00008 Brier, none better) |
| Lead S956-1: YES floors where the career-weighted rate is below this season's rate | **REJECT for promotion; log-only shadow field**, sealed forward test registered | Post hoc: 5.8-point hit-rate spread on 641 standard YES floors at mid ≥ 0.90 (z 2.5). Walk-forward Brier −0.00018 (t −1.6). Two frozen forward looks both fail: 343 placed `*PROT` floors (right sign, 2.2 points, z 0.6; Brier +0.00024, t +0.7) and the unseen December 26 standard slate (47 floors, sign reversed; Brier +0.00071, t +0.9) |
| A2 goalie-start prior, A3 talent-adjusted xG, A4 team-total anchor | **Unchanged (reject as probability inputs)** | No new priced data on disk before the seal (section 6) |

What is new in this pass:

1. **A second NBA season.** CLA-190 had 344 games of 2026-27 and said one season cannot identify a rate half-life beyond about 20 games. With 2025-26 added (1,231 games, 26,660 player-games) the half-life is identified, and it is **not** "as long as possible": per-minute points and assists rates are best at about 20 games, rebounds at 40–80, minutes at 2–3. CLA-190's "80 games, grid maximum" was a short-sample artefact, and this pass reproduces it on the short season.
2. **The DARKO effect is real but shows up as carry, not as a half-life grid.** Carrying last season's per-minute rate into this season helps rebounds a lot, assists a little and points not at all once a player has 8 games. Minutes should never be carried.
3. **The first test on `*PROT` floors.** Earlier panels held no protected tickers. This pass scores 343 placed protected points, rebounds and assists floors with coefficients frozen before their first date.
4. **A larger priced panel**: 17 slate dates and 13 test dates (10 before), with side-specific fits.
5. **A frozen forward day.** December 26 standard legs (391 tight legs, 8 games) were not in any panel used to fit or to look for patterns. All arms were scored on them with coefficients frozen on December 3–25.

---

## 1. Data

| File | Rows | Content | Notes |
|---|---|---|---|
| `CLA-927_scripts/pg927.jsonl` | 34,266 used | NBA player-games with minutes, points, rebounds, assists. Season A = 2025-26 (26,660 rows, 1,231 games, Oct 21 2025–Apr 12 2026). Season B = 2026-27 (7,606 rows, 344 games, Oct 20–Dec 25 2026) | All-Star game ids 401838140–143 excluded. No threes in this table |
| `CLA-927_scripts/b927.jsonl` | 9,488 | Real tracked Kalshi NBA legs (points, rebounds, assists), Dec 3–25, 17 slate dates, 109 games, with last pre-tip ask, mid and width | Source is CLA-625's panel. Player needs 8+ earlier 2026-27 games |
| `CLA-948_scripts/pl_twin.jsonl` | 394 unique tickers | Placed `KXNBAPTSPROT` / `REBPROT` / `ASTPROT` YES legs, Dec 21, 23, 25, 26, with ask, mid and outcome | 343 matched to a player id (87%); 35 dropped for an ambiguous initial-plus-surname key, 16 with no key |
| `CLA-781_scripts/g781.jsonl` | 708 | Tracker-universe NBA points, rebounds and assists legs for December 26, with the decision quote (last quote at or before tip − 30 min) | 593 matched to a player id with 8+ games (84%); 391 with width ≤ 4c and ask ≥ 0.80 |
| `CLA-625_scripts/j625.jsonl` | — | Used only for the player name to ESPN id map | |

Built here (all in `research/claude_architect/reports/CLA-956_scripts/`): `e956.jsonl` (as-of projection state for every player-game), `e956_fin.jsonl` (end-of-table state per player, for December 26 legs), `c956.jsonl` (per-date deviance grids), `l956.jsonl` and `p956.jsonl` (leg joins), `f956.jsonl` (9,831 leg feature rows), and the `out_*.json` result files.

**[Maya] data limits that apply to everything below**

- The 2026-27 box folder is incomplete. It holds 344 games, and 21 of the 109 games with priced legs (1,867 of 9,488 legs) are not in it. A player's state is built from the games on disk, so "games ago" means games on disk. The same gap applied to CLA-190. Season A is complete.
- A leg whose game is missing takes the player's state before his next game on disk, or his end-of-table state. That state contains only games dated before the leg (checked: no leg joins to a row with a different date for the same game).
- The December 26 legs use CLA-781's decision quote (last quote at or before tip − 30 minutes); the December 3–25 panel uses the last pre-tip quote. Their states are end-of-table states, built from games through December 25.
- League per-minute priors (points 0.4786, rebounds 0.1813, assists 0.1107) and the dispersion constants (3.718, 1.631, 1.389) are computed on season A. They are in-sample for A and strictly prior for B.

---

## 2. Method

### 2.1 Projection

For player `i` before game `t`, with earlier played games `j` (`a_j` = games ago, 1 for the most recent):

```
w_j(h)     = 0.5 ** ((a_j - 1) / h)
rate_s(h)  = (Σ w_j(h)·stat_j + 60·league_rate_s) / (Σ w_j(h)·min_j + 60)
minutes(h) = Σ w_j(h)·min_j / Σ w_j(h)
mu_s       = rate_s(h_rate) · minutes(h_min)
```

Grid: `h_rate ∈ {3, 8, 20, 40, 80, 160, 320, flat}`, `h_min ∈ {2, 3, 5, 8, 20, 80}`. Two history variants:

- **in-season**: history resets at the start of each season (what CLA-190 could see);
- **carry**: history runs across the season boundary with no extra offseason discount.

In season A the two are identical. Scoring is Poisson deviance per player-game on rows with 8+ in-season games.

### 2.2 Walk-forward selection

Dates are processed in order across both seasons. From the 31st date on, each date is scored with the half-lives that minimised cumulative deviance on all earlier dates. Schemes: **per-stat** (own pair per stat), **split** (one shared pair), **single** (one half-life for rate and minutes), and fixed rules, including CLA-190's **(80, 3)**. Test set: 120 dates and 18,347 rows in A (Dec 6 2025–Apr 12 2026), 35 dates and 3,980 rows in B (Nov 4–Dec 25 2026). Errors are clustered by date.

### 2.3 Leg tests

Probability from a normal approximation with the season-A dispersion: `p = Φ(side · (mu − (strike − 0.5)) / sqrt(φ_s · mu))`, clipped to 0.02–0.98. Five signed features (positive favours the leg's side):

| Arm | Definition |
|---|---|
| `dN` | `logodds(p_new) − logodds(mid)`, new rule = carry, rate 20, minutes 3 |
| `dO` | same with the CLA-190 rule = in-season, rate 80, minutes 3 |
| `iNO` | `side · (mu_new − mu_old) / sqrt(φ · mu_old)` |
| `iC` | `side · (mu_carry(80,3) − mu_inseason(80,3)) / sqrt(φ · mu_inseason)`, the pure carry increment |
| `iP` | `side · (mu_perstat − mu_split) / sqrt(φ · mu_split)`, non-zero on rebounds only |

Test: `logodds(hit) = logodds(mid) + β·feature`, one coefficient fitted by Newton steps on all earlier slate dates, scored on the next. The first four dates are training only, leaving 13 test dates. The result is Brier(arm) − Brier(mid); negative means the arm helps. Universe: quote width ≤ 4c and ask ≥ 0.80 (5,954 legs; 5,180 on test dates). "90c+" means last pre-tip mid ≥ 0.90.

---

## 3. A1 — half-lives on two seasons

### 3.1 The half-life is identified, and it is interior

Deviance per player-game by rate half-life (minutes half-life 3):

| Sample | Stat | 3 | 8 | 20 | 40 | 80 | 160 | 320 | flat |
|---|---|---|---|---|---|---|---|---|---|
| A, full season (22,230 rows) | Points | 3.8383 | 3.7684 | **3.7655** | 3.7724 | 3.7778 | 3.7811 | 3.7828 | 3.7846 |
| | Rebounds | 1.6965 | 1.6348 | 1.6201 | **1.6183** | **1.6183** | 1.6185 | 1.6186 | 1.6188 |
| | Assists | 1.4612 | 1.4140 | **1.4066** | 1.4080 | 1.4096 | 1.4107 | 1.4112 | 1.4119 |
| B, in-season only (3,980 rows) | Points | 3.7545 | 3.6926 | 3.6821 | **3.6811** | **3.6811** | 3.6813 | 3.6814 | 3.6815 |
| | Rebounds | 1.6862 | 1.6334 | 1.6212 | 1.6186 | 1.6175 | 1.6171 | 1.6169 | **1.6167** |
| | Assists | 1.4710 | 1.4275 | 1.4176 | 1.4156 | 1.4148 | 1.4145 | 1.4144 | **1.4143** |
| B, with carry (same rows) | Points | 3.7583 | **3.6885** | 3.7002 | 3.7176 | 3.7293 | 3.7358 | 3.7393 | 3.7428 |
| | Rebounds | 1.6665 | 1.5881 | 1.5685 | **1.5681** | 1.5698 | 1.5711 | 1.5718 | 1.5726 |
| | Assists | 1.4633 | 1.4077 | **1.4035** | 1.4104 | 1.4164 | 1.4201 | 1.4220 | 1.4241 |

- The short season (B in-season) reproduces CLA-190: the curve is flat from 40 upward and the optimum sits at the grid edge.
- The full season shows that edge was an artefact. Points and assists are best at 20 games; 320 games and flat are worse than 80 by 0.006 to 0.008 on points (z 5.4 and 5.5) and 0.002 to 0.003 on assists (z 4.5 and 4.6). Rebounds are flat from 40 upward.
- DARKO's direction (minutes fast, skills slower, different speeds per skill) holds. Its sizes for the box-score rates do not transfer: nothing here wants a memory longer than one season for points or assists.

Minutes mean absolute error by half-life (2 / 3 / 5 / 8 / 20 / 80): A 4.862 / 4.868 / 4.929 / 5.013 / 5.173 / 5.297; B in-season 4.643 / 4.646 / 4.695 / 4.748 / 4.825 / 4.873. Minutes want 2–3 games in both seasons, as CLA-190 found.

### 3.2 Walk-forward: per-stat against shared, shared against single

Picks at the end of season A: points (20, 3), rebounds (80, 3), assists (20, 3); shared split (20, 3); single 8. During B the rebounds pick moved to (40, 3) on 27 of 35 dates and nothing else changed.

| Season | Stat | Per-stat | Split | Single | (80, 3) | Per-stat − split | Split − single | Split − (80, 3) |
|---|---|---|---|---|---|---|---|---|
| A (18,347 rows, 120 dates) | Points | 3.7762 | 3.7803 | 3.8208 | 3.7896 | −0.0041 (z −2.4) | −0.0405 (z −4.5) | −0.0093 (z −3.0) |
| | Rebounds | 1.6265 | 1.6261 | 1.6612 | 1.6264 | +0.0004 (z 0.8) | −0.0351 (z −8.1) | −0.0002 (z −0.6) |
| | Assists | 1.4084 | 1.4085 | 1.4278 | 1.4117 | −0.0001 (z −0.2) | −0.0193 (z −5.8) | −0.0032 (z −2.9) |
| B, carry (3,980 rows, 35 dates) | Points | 3.7002 | 3.7002 | 3.7957 | 3.7293 | 0.0000 | −0.0955 (z −4.4) | −0.0291 (z −3.8) |
| | Rebounds | 1.5687 | 1.5685 | 1.6155 | 1.5698 | +0.0002 (z 0.1) | −0.0471 (z −5.7) | −0.0013 (z −0.6) |
| | Assists | 1.4035 | 1.4035 | 1.4327 | 1.4164 | 0.0000 | −0.0292 (z −6.4) | −0.0129 (z −3.8) |

- **Per-stat half-lives add nothing.** The only visible gain is 0.1% of deviance on points inside season A (z −2.4), and it is exactly zero in the forward season, because the per-stat and shared picks coincide for points and assists.
- **The two-speed split is now beyond doubt as a projection device.** It beats a single half-life by 1.1–2.1% in A and 2.0–2.9% in B, z between −4.4 and −8.1. CLA-190 had this at about 1.5 standard errors.
- With carried history a rate half-life of 20 beats 80 on points and assists (z −3.8 forward).

### 3.3 Carry: which stats remember last season

Season B, same 3,980 rows, carry minus in-season:

| Stat | At the split (20, 3) | At (80, 3) | Best in-season | Best carry |
|---|---|---|---|---|
| Points | +0.0182 (z 0.7), carry worse by 0.5% | +0.0482 (z 1.6) | **3.6811** | 3.6885 |
| Rebounds | **−0.0527 (z −6.1)**, carry better by 3.3% | −0.0478 (z −4.9) | 1.6167 | **1.5681** |
| Assists | −0.0141 (z −1.75), carry better by 1.0% | +0.0016 (z 0.2) | 1.4143 | **1.4035** |

**[Maya]** For points, CLA-190's in-season rule (3.6811) is still the best projection on these rows, slightly ahead of the new carry split (3.7002). The "20 beats 80" result in 3.2 holds only when stale history is in the sum. The honest reading is: rebounding rate is a stable trait that survives the offseason; scoring rate is a role, and last season's role is not information once eight games of this season exist.

First seven games of the season (season B rows with 1–7 in-season games and 20+ career games; 2,536 rows, 44 dates; no standard errors computed, descriptive only):

| Stat | In-season (80, 3) | Carry rate + carry minutes (best) | Carry rate + in-season minutes (best) | Gain |
|---|---|---|---|---|
| Points | 3.9939 | 4.0625 | **3.8356** (rate 8) | −4.0% |
| Rebounds | 1.8128 | 1.7044 | **1.6522** (rate 20) | −8.9% |
| Assists | 1.5750 | 1.4890 | **1.4444** (rate 20) | −8.3% |

Minutes error in these games: in-season 4.86, carry 5.22. Carrying the rate helps every stat early; carrying minutes hurts, enough to make the points projection worse than no carry at all.

**Resulting rule (the "new rule" used on legs below is its simple form, carry at rate 20 and minutes 3):**

```
rate   : half-life 20 games; carry across seasons for rebounds and assists always,
         for points only while the player has fewer than 8 games this season
minutes: half-life 3 games, this season only
```

### 3.4 Model-set 90% and 95% rungs, two seasons

For every test row the floor rung is the highest strike the model rates at 90% (or 95%) and the ceiling rung the lowest strike it rates at 90% (or 95%). Cells are `n / predicted / hit`.

| Season | Rule | Points floor 90 | Rebounds floor 90 | Assists floor 90 | Points ceiling 90 | Rebounds ceiling 90 | Assists ceiling 90 |
|---|---|---|---|---|---|---|---|
| A | rate 20 | 15,358 / 91.2 / 93.9 | 11,795 / 92.2 / 96.0 | 5,983 / 92.4 / 95.9 | 22,230 / 91.5 / 90.8 | 22,230 / 93.1 / 92.1 | 22,230 / 94.1 / 92.9 |
| A | rate 80 | 15,219 / 91.1 / 93.9 | 11,666 / 92.3 / 95.9 | 5,954 / 92.4 / 95.8 | 22,230 / 91.5 / 90.6 | 22,230 / 93.1 / 92.1 | 22,230 / 94.2 / 92.7 |
| B | new (carry 20) | 2,985 / 91.1 / 93.1 | 2,207 / 92.3 / 95.4 | 1,187 / 92.5 / 96.9 | 3,980 / 91.4 / 92.3 | 3,980 / 93.0 / 93.0 | 3,980 / 94.0 / 93.6 |
| B | CLA-190 (in-season 80) | 2,889 / 91.2 / 94.2 | 2,225 / 92.2 / 95.6 | 1,113 / 92.4 / 96.5 | 3,980 / 91.4 / 90.8 | 3,980 / 93.0 / 92.2 | 3,980 / 93.9 / 92.9 |

Starter floors (started the game, projected minutes ≥ 28), season B, model 90%: points 1,329 legs, 94.0% under the new rule and 94.8% under the old; rebounds 95.9% and 95.6%; assists 97.1% and 97.0%. At the 95% rung: points floors 98.4% under both rules in B (1,857 and 1,682 rows); points ceilings 95.5% (new) and 94.7% (old) against 95.8% predicted. Standard errors are 0.2–0.6 points.

- The rule changes the hit rate of the 90%+ bucket by at most 1.5 points (points ceilings in B, 92.3% against 90.8%; points floors go the other way, 93.1% against 94.2%). Rebounds and assists move by 0.4 points or less.
- The calibration gap comes from the distribution shape. A variance-matched normal under-rates floors by 2–4 points and over-rates ceilings by about 1, under either rule. CLA-190's negative binomial on window rungs erred the other way on floors. The two tables use different model forms and are not comparable; the shared conclusion is that **half-lives do not move 90%+ hit rates**.
- **[Maya]** the starter flag is the game's actual starting status, known about 30 minutes before tip, not at listing.

### 3.5 Verdict A1

**Per-stat half-lives: REJECT.** Three passes, two seasons, zero forward gain. **Two-speed rule with rate carry: SHADOW ONLY** as a projection repair, worth having wherever a box model is the only input (early season, unlisted markets). Section 4 shows it adds nothing where a mid exists.

---

## 4. Real Kalshi legs

### 4.1 Baseline

Tight quotes at mid ≥ 0.90: 2,238 legs hit 93.4% against a 93.3c mid and a 94.1c ask. YES floors: 641 legs, 92.8% against mid 92.7c, ask 93.5c. NO ceilings: 1,597 legs, 93.7% against mid 93.5c, ask 94.4c. The mid is calibrated and the ask runs 0.8–0.9 points high, as in every earlier panel.

### 4.2 Pooled walk-forward, 13 test dates, 5,180 legs

Brier(arm) − Brier(mid), ± date-clustered standard error, with dates better out of 13:

| Arm | All legs | Mid ≥ 0.90 (1,955) | Mid ≥ 0.95 (519) | YES floors ≥ 0.90 (568) | NO ceilings ≥ 0.90 (1,387) |
|---|---|---|---|---|---|
| `dN` new-model dissent | +0.00012 ± 0.00013 (6) | +0.00008 ± 0.00008 (5) | +0.00002 ± 0.00004 (5) | +0.00016 ± 0.00016 (5) | +0.00005 ± 0.00006 (5) |
| `dO` old-model dissent | +0.00019 ± 0.00017 (6) | +0.00007 ± 0.00009 (5) | +0.00004 ± 0.00003 (6) | +0.00023 ± 0.00019 (3) | +0.00001 ± 0.00006 (5) |
| `iNO` new minus old | +0.00004 ± 0.00004 (6) | +0.00003 ± 0.00002 (6) | −0.00003 ± 0.00003 (7) | −0.00004 ± 0.00005 (9) | +0.00006 ± 0.00002 (4) |
| `iC` carry increment | +0.00004 ± 0.00004 (6) | +0.00002 ± 0.00002 (6) | −0.00003 ± 0.00003 (6) | −0.00004 ± 0.00004 (9) | +0.00005 ± 0.00002 (3) |
| `iP` per-stat increment | +0.00004 ± 0.00004 (5) | +0.00002 ± 0.00002 (7) | −0.00002 ± 0.00002 (8) | −0.00000 ± 0.00003 (6) | +0.00003 ± 0.00003 (5) |

By stat at mid ≥ 0.90, `dN`: points +0.00001 ± 0.00008 (583 legs), rebounds +0.00013 ± 0.00008 (740), assists +0.00008 ± 0.00012 (632). Coefficients wander (`dN` from −0.32 on the first test date to +0.07 on the last; `iP` from −0.84 to +2.28), which is what a zero effect looks like.

**No arm beats the mid in any 90c+ segment.** The better projection of section 3 is already in the price.

### 4.3 Bucket tables, mid ≥ 0.90, all 17 dates

Terciles of each feature, from "against the leg" to "for the leg". Cells are `hit / mid (gap ± SE)`.

| Segment | Arm | Against | Middle | For |
|---|---|---|---|---|
| All (746 per cell) | `dN` | 93.8 / 93.7 (+0.1 ± 0.7) | 92.1 / 92.9 (−0.8 ± 0.8) | 94.4 / 93.2 (+1.2 ± 1.0) |
| | `dO` | 94.2 / 93.7 (+0.5 ± 0.8) | 93.0 / 92.9 (+0.1 ± 0.8) | 93.0 / 93.1 (−0.1 ± 0.7) |
| | `iNO` | 92.9 / 93.1 (−0.2 ± 0.7) | 92.9 / 93.2 (−0.3 ± 0.7) | 94.5 / 93.5 (+1.0 ± 0.8) |
| | `iC` | 92.9 / 93.1 (−0.2 ± 0.7) | 92.8 / 93.2 (−0.4 ± 0.6) | 94.6 / 93.6 (+1.1 ± 0.6) |
| YES floors (213–214 per cell) | `dN` | 94.8 / 93.8 (+1.0 ± 1.6) | 91.1 / 92.3 (−1.2 ± 2.1) | 92.5 / 91.9 (+0.6 ± 1.6) |
| | `dO` | 95.3 / 93.8 (+1.6 ± 1.5) | 95.3 / 92.5 (+2.9 ± 1.2) | 87.9 / 91.8 (−4.0 ± 1.3) |
| | `iNO` | 88.3 / 92.5 (−4.2 ± 1.9) | 93.5 / 92.6 (+0.9 ± 1.2) | 96.7 / 93.0 (+3.8 ± 0.8) |
| | `iC` | 88.3 / 92.5 (−4.2 ± 1.9) | 93.9 / 92.6 (+1.3 ± 1.2) | 96.3 / 93.0 (+3.3 ± 0.7) |
| NO ceilings (532–533 per cell) | `dN` | 93.4 / 93.7 (−0.2 ± 1.0) | 93.2 / 93.4 (−0.1 ± 0.7) | 94.4 / 93.5 (+0.9 ± 0.9) |
| | `dO` | 93.8 / 93.8 (−0.0 ± 0.9) | 94.4 / 93.5 (+0.9 ± 0.9) | 92.9 / 93.2 (−0.3 ± 0.8) |
| | `iNO` | 94.0 / 93.1 (+0.9 ± 0.9) | 93.8 / 93.6 (+0.2 ± 0.9) | 93.2 / 93.8 (−0.6 ± 0.8) |
| | `iC` | 93.6 / 93.1 (+0.5 ± 0.8) | 93.6 / 93.5 (+0.1 ± 0.7) | 93.8 / 93.9 (−0.1 ± 0.7) |

Legs the model itself rates highly (tight quotes, ask ≥ 0.80):

| Model bucket | n | Model | Hit | Mid |
|---|---|---|---|---|
| New rule ≥ 90% | 1,360 | 93.4% | 93.0% | 92.9c |
| New rule ≥ 95% | 353 | 96.5% | 94.3% | 94.4c |
| New rule ≥ 90%, YES | 220 | 91.9% | 93.2% | 93.5c |
| New rule ≥ 90%, NO | 1,140 | 93.7% | 93.0% | 92.7c |
| CLA-190 rule ≥ 90% | 1,516 | 93.5% | 92.5% | 92.4c |
| CLA-190 rule ≥ 95% | 425 | 96.6% | 94.8% | 93.6c |

Where the model says 95%+, legs hit 94–95% and the mid said so. The standing rule "take the lower of model and mid" needs no change.

One pattern stands out: on YES floors, legs where the new or carried projection sits above the in-season one out-hit the mid by 3–4 points, and legs where it sits below under-hit by about 4. NO ceilings show nothing. Section 4.4 tests it properly.

### 4.4 The YES-floor carry lead (S956-1)

Meaning: `iC > 0` on a YES leg says the player's career-weighted per-minute rate is above what he has done this season. The pattern says such floors are safer than the price, and floors on players running above their long-run rate are less safe.

Sign split, standard YES legs, tight quotes:

| Cell | `iC > 0`: n, hit, mid, gap | `iC ≤ 0`: n, hit, mid, gap | Difference |
|---|---|---|---|
| Mid ≥ 0.90 | 415, 94.9%, 92.8c, +2.2 | 226, 88.9%, 92.5c, −3.6 | **5.8 points; z 2.7 by date, 2.5 by game, 2.5 by player** |
| Dec 3–14 | 164, +3.5 | 97, −4.0 | same sign |
| Dec 15–25 | 251, +1.3 | 129, −3.2 | same sign |
| Points | 77, +0.5 | 28, −13.2 | n too small |
| Rebounds | 175, +2.9 | 126, −0.2 | |
| Assists | 163, +2.2 | 72, −5.8 | |
| Mid 0.80–0.90 | 853, +0.9 | 607, −2.1 | 3.0 points, z 1.5 |
| Mid ≥ 0.95 | 61, −1.2 | 29, +0.7 | reversed, tiny |
| NO ceilings, mid ≥ 0.90 | 661, −0.4 | 936, +0.6 | −0.9 points, z −0.8 |

141 distinct players sit behind the top row (106 appear in the first cell and 73 in the second; some appear in both on different legs).

Walk-forward with the coefficient fitted on YES legs only (13 test dates, 1,843 YES legs):

| Arm | All YES | YES, mid ≥ 0.90 (568) | YES, mid < 0.90 (1,275) |
|---|---|---|---|
| `iC` | −0.00000 ± 0.00023 (10 of 13) | **−0.00018 ± 0.00011, t −1.6 (9 of 13)** | +0.00008 ± 0.00031 |
| `iNO` | −0.00001 ± 0.00019 (10 of 13) | **−0.00019 ± 0.00010, t −1.8 (9 of 13)** | +0.00006 ± 0.00026 |
| `dO` | +0.00066 ± 0.00064 | +0.00049 ± 0.00049 | +0.00074 ± 0.00070 |
| `dN` | +0.00082 ± 0.00088 | +0.00059 ± 0.00056 | +0.00092 ± 0.00102 |

The YES coefficient on `iC` ranged from 0.12 to 0.63 across test dates. NO-side fits are null (`iC` at mid ≥ 0.90: −0.00001 ± 0.00001).

**Frozen test on placed `*PROT` floors.** Coefficients were fitted on standard YES legs dated before December 21 (1,477 legs; `iC` 0.417, `iNO` 0.582) and applied unchanged to the 343 placed protected floors of December 21–26.

| Test | Result |
|---|---|
| `iC` offset, Brier against the protected mid | **+0.00024 ± 0.00033 (t +0.7), worse.** By date: +0.00003, +0.00098, −0.00030, +0.00009 |
| `iNO` offset | +0.00018 ± 0.00034 (t +0.5), worse |
| Sign split, all 343 | `iC > 0`: 202 legs, 83.7% against mid 88.2c (−4.6). `iC ≤ 0`: 141 legs, 80.9% against 87.7c (−6.8). Difference 2.2 points, z 0.6 |
| Sign split, mid ≥ 0.90 (151) | −3.4 (88 legs) against −6.8 (63). Difference 3.3 points, z 0.6 by player, 0.85 by game |
| December 26 alone (the one date outside the standard panel) | +0.3 (35 legs) against −5.7 (30). Difference 5.9 ± 6.4, z 0.9 |
| December 23 | reversed: −8.4 (48) against −1.6 (33) |

**Frozen test on the December 26 standard slate.** Coefficients fitted on YES legs of all 17 earlier dates (`iC` 0.538, `iNO` 0.741), applied to December 26 legs that no earlier step had touched.

| Test | Result |
|---|---|
| `iC` offset, YES floors at mid ≥ 0.90 (47 legs) | **+0.00071 ± 0.00079 (t +0.9), worse** |
| `iNO` offset, same legs | +0.00081 ± 0.00076 (t +1.1), worse |
| `iC` offset, all YES legs (142) | +0.00002 ± 0.00070 |
| Sign split, YES at mid ≥ 0.90 | `iC > 0`: 29 legs, 93.1% against mid 92.5c (+0.6). `iC ≤ 0`: 18 legs, 94.4% against 92.5c (+2.0). **Reversed** |
| Sign split, all YES legs | `iC > 0`: 83 legs, +1.9. `iC ≤ 0`: 59 legs, −5.3. Right sign, inside noise (SE 2.6 and 4.7) |

**Mechanism check.** If the lead meant "the market over-weights current form on floors", the in-season analogue should show it too. It does not. Replacing the carry increment with "season average minus last-8-game form" on the same 641 floors gives the opposite sign: floors on players running below their season average hit 91.8% against a 92.7c mid (427 legs), floors on players running hot hit 94.9% against 92.6c (214 legs), a spread of −3.2 points (z −1.5). A rate-only version of the carry increment (in-season minutes in both terms) reproduces the original 5.9-point spread (z 2.5), so the pattern is specific to last season's rate.

**[Maya]**

- The lead was found by looking at twelve tercile tables. About 370 comparisons were run in this pass (section 8); four or five results at z 2.5 are expected from noise alone.
- The walk-forward version, which is the test fixed in advance, gives t −1.6 to −1.8. The program bar is 3.0.
- The protected-leg test has the right sign on three of four dates and no significance, and the frozen offset makes the Brier score slightly worse.
- On the one fully unseen standard slate the sign reverses at mid ≥ 0.90 and the offset makes the Brier score worse. Forty-seven legs prove nothing either way, but two forward looks out of two have failed to confirm.
- The in-season analogue points the other way, which removes the obvious behavioural story.
- The standard legs of December 21–25 share player-games with the protected legs of those dates, so only December 26 (65 legs) is fully independent of the pooled sign-split table.
- The effect is one-sided (YES only). A real "the market over-weights this season's form" effect should also show on NO ceilings, and it does not.
- The `dN` arm scores −0.00090 ± 0.00049 on protected legs, negative on all four dates. That is a level effect: placed protected floors under-hit their mid by 5.5 points and the count model rates them lower. The same arm is worse than the mid on standard YES legs, so it carries no selection information.

**Verdict: REJECT for promotion.** The field is cheap, so it stays as a log-only shadow (S956-1) with a sealed forward test (section 7.5) as the only route back. The working expectation is that it is noise. It does not change any live gate.

### 4.4b December 26 forward day, all arms

391 tight legs on 8 games; coefficients frozen on the 5,954 tight legs of December 3–25. Baseline on that day: all legs 87.0% against an 87.8c mid; mid ≥ 0.90, 150 legs, 92.0% against 93.1c; YES floors 47 legs, 93.6% against 92.5c; NO ceilings 103 legs, 91.3% against 93.3c.

| Arm (frozen coefficient) | All (391) | Mid ≥ 0.90 (150) | YES floors ≥ 0.90 (47) | NO ceilings ≥ 0.90 (103) |
|---|---|---|---|---|
| `dN` (0.062) | −0.00011 ± 0.00010 | −0.00007 ± 0.00008 | +0.00003 ± 0.00012 | −0.00011 ± 0.00012 |
| `dO` (0.050) | −0.00006 ± 0.00008 | +0.00001 ± 0.00010 | −0.00004 ± 0.00013 | +0.00004 ± 0.00011 |
| `iNO` (0.233) | −0.00004 ± 0.00014 | −0.00005 ± 0.00013 | +0.00026 ± 0.00025 | −0.00019 ± 0.00011 |
| `iC` (0.122) | −0.00004 ± 0.00013 | −0.00005 ± 0.00009 | +0.00016 ± 0.00019 | −0.00015 ± 0.00008 |

Standard errors are clustered by game (8 clusters, so they are rough). Every cell is within two standard errors of zero and the largest is a fifth of the 0.0005 promotion threshold. The forward day agrees with the walk-forward: no arm has usable information beyond the mid.

### 4.5 Protected floors: where the placed-leg shortfall sits

Not a feature test, but it is the first by-stat view of placed protected floors joined to players:

| Cell | n | Hit | Mid | Ask | Gap (game-clustered SE) |
|---|---|---|---|---|---|
| All matched `*PROT` points / rebounds / assists floors | 343 | 82.5% | 88.0c | 88.6c | −5.5 ± 2.6 |
| Ask ≥ 96c | 30 | 100% | 96.3c | 97.1c | +3.7 |
| Ask 90–95.9c | 145 | 84.8% | 91.6c | 92.2c | −6.8 ± 3.7 |
| Ask below 90c | 168 | 77.4% | 83.4c | 83.9c | −6.0 ± 3.4 |
| Points floors | 107 | 75.7% | 86.3c | 86.8c | −10.6 ± 4.3 |
| Rebounds floors | 155 | 87.7% | 88.6c | 89.2c | −0.8 ± 2.9 |
| Assists floors | 81 | 81.5% | 89.2c | 89.7c | −7.7 ± 3.9 |

- The 96c rule holds again (30 of 30; these are a subset of legs counted in earlier briefs, not new evidence).
- Below 96c the shortfall is in points and assists floors; rebounds floors were priced correctly. On the unselected standard universe at mid ≥ 0.90 the same ordering appears at a third of the size: points YES floors 88.6% against a 91.7c mid (105 legs), rebounds 94.0% against 92.4c (301), assists 93.2% against 93.4c (235).
- **[Maya]** four slates, placed legs (so the placer's own selection is in the sample), and the by-stat split was not planned. Log it; do not act on it.

---

## 5. What this means for each priority

| Priority | Finding in this pass |
|---|---|
| Protected star floors (`*PROT` mandatory on YES props) | No feature improves them. The new projection adds no selection information on protected floors (the carry and new-versus-old offsets are worse than the protected mid; the model-dissent arm only restates the known shortfall below 96c). The 96c floor rule stands. S956-1 and the by-stat shortfall are log-only notes |
| Right-tail breakouts | NO ceilings on players whose career rate is well above this season (`iC < −0.1`): 535 legs, 93.5% against a 93.1c mid (+0.4 ± 0.8). No breakout veto |
| NO ceilings at 90c+ | All five arms null (pooled +0.00001 to +0.00006; side-specific `iC` −0.00001). Model-set points ceilings are 1.5 points safer under the carry rule in B, but the mid already prices it |
| Independent tail-total and spread boosters | Not testable this pass: no NHL game-total quotes in the tracker universe or in the placed-leg extract before the seal. No change to the booster thresholds |
| Dabble 16-leg accuracy | Not testable this pass. CLA-469 could join only 46 NBA Dabble legs to half-life features and its leg extract is no longer on disk. Slips stay at exactly 16 legs |
| Combo multiplier efficiency | No leg class is added or removed, so ticket composition and multipliers are untouched. Exposure-cap rule unchanged: switch player, never tighten the rung |
| Pre-bet and post-mortem audit | Two log-only fields are worth adding: `iC` with the `CARRY_BELOW_SEASON` flag on YES floors, and the stat family on protected floors (section 7) |

---

## 6. A2, A3 and A4: why they are not extended

| Item | Standing verdict | Why no new test |
|---|---|---|
| A2 goalie-start probability | Reject as a probability input (CLA-190: Brier 0.198 against 0.250 for the start forecast, but tail totals do not move even with the true starter; CLA-654: null when timed against news) | The open question was a test against real tail-total quotes. The tracker universe holds no NHL game-total rows, and none of the 711 placed NHL legs before the seal is a game total. The CLA-110 team-game table is no longer on disk |
| A3 talent-adjusted xG | Reject for totals and points legs; shadow for anytime-goal pricing | No Kalshi goal-scorer legs on disk; the MoneyPuck extracts CLA-190 used are no longer in its scripts folder |
| A4 team-total anchoring and minutes budget | Reject the anchor; minutes budget shadow only | It needs production forecast snapshots joined to legs, and the December 26 slate is the only unseen date. Section 3 adds one related fact: minutes are a 2–3 game quantity and last season's minutes are harmful, which is consistent with the minutes budget being the useful half of that idea |

---

## 7. Implementable output

### 7.1 Feature definitions

| Field | Definition | Use |
|---|---|---|
| `rate20_carry_<stat>` | `rate_s(20)` over all prior games across seasons, 60 prior minutes at league rate | projection |
| `rate80_season_<stat>` | `rate_s(80)` over this season's games only | CLA-190 rule |
| `rate20_season_<stat>` | `rate_s(20)` over this season's games only | projection (points) |
| `min3_season` | `minutes(3)` over this season's games only | projection |
| `mu_new` | `rate20_carry · min3_season` for rebounds and assists; for points the carried rate only while the player has fewer than 8 games this season, otherwise `rate20_season · min3_season` (within 0.03% of the 80-game in-season rate on 2026-27, and better on the full 2025-26 season) | shadow projection |
| `iC` | `side · (rate80_carry · min3_carry − rate80_season · min3_season) / sqrt(φ_s · rate80_season · min3_season)` with φ = 3.718 (points), 1.631 (rebounds), 1.389 (assists). This is the form tested; using in-season minutes in both terms gives the same split (5.9 against 5.8 points) | S956-1 |
| `CARRY_BELOW_SEASON` | `iC ≤ 0` on a YES floor with mid ≥ 0.90 | log-only flag |
| `p_model_new` | `Φ(side · (mu_new − (strike − 0.5)) / sqrt(φ_s · mu_new))`, clipped to 0.02–0.98 | audit field; never replaces the mid |

Thresholds: none act as gates. The only cut is the sign of `iC`.

### 7.2 Prototype (Python, not executed; the jq stages are the reference)

```python
HR = [3, 8, 20, 40, 80, 160, 320, 1e6]
PHI = {"pts": 3.71815, "reb": 1.63084, "ast": 1.38903}
LEAGUE = {"pts": 0.47862, "reb": 0.18133, "ast": 0.11074}   # per minute, 2025-26

class State:
    """Exponentially weighted sums; one instance for carry, one reset each season."""
    def __init__(self):
        self.R = {h: {"pts": 0.0, "reb": 0.0, "ast": 0.0, "min": 0.0} for h in HR}
        self.m3 = 0.0; self.w3 = 0.0; self.n = 0
    def update(self, g):                       # g: one played game, minutes > 0
        for h in HR:
            d = 0.5 ** (1.0 / h)
            for k in ("pts", "reb", "ast", "min"):
                self.R[h][k] = self.R[h][k] * d + g[k]
        d3 = 0.5 ** (1.0 / 3)
        self.m3 = self.m3 * d3 + g["min"]; self.w3 = self.w3 * d3 + 1.0; self.n += 1
    def rate(self, stat, h):
        return (self.R[h][stat] + 60 * LEAGUE[stat]) / (self.R[h]["min"] + 60)
    def minutes(self):
        return self.m3 / self.w3 if self.w3 > 0 else None

def carry_increment(carry, season, stat, side):
    """side = +1 for YES, -1 for NO. Needs season.n >= 8."""
    mu_c = carry.rate(stat, 80) * carry.minutes()
    mu_s = season.rate(stat, 80) * season.minutes()
    return side * (mu_c - mu_s) / (PHI[stat] * mu_s) ** 0.5

def shadow_flag(i_c, side, mid):
    return "CARRY_BELOW_SEASON" if (side == 1 and mid >= 0.90 and i_c <= 0) else None
```

Update both states with each game after it is final; read them before the next tip. Reset `season` when the season changes. The full port is `CLA-956_scripts/cla956_carry_shadow.py`.

### 7.3 Shadow-output schema (one JSON line per candidate leg, written before tip)

```json
{
  "schema": "cla956.carry_shadow.v1",
  "ts_pred": "2026-12-31T16:35:00-08:00", "sport": "nba", "ticker": "KXNBAREBPROT-…", "is_prot": true,
  "player_id": "…", "stat": "reb", "side": "yes", "strike": 6,
  "ask": 0.94, "bid": 0.92, "mid": 0.93, "width_c": 2,
  "state": {"n_season": 27, "n_career": 104, "box_through": "2026-12-30", "games_missing_from_box": 3},
  "feat": {"rate80_season": 0.214, "rate80_carry": 0.231, "rate20_carry": 0.226, "min3_season": 31.4,
           "mu_new": 7.10, "mu_cla190": 6.72, "iC": 0.16, "iNO": 0.12, "p_model_new": 0.912},
  "flags": [],
  "p_shadow": {"mid_plus_iC_b0417": 0.934},
  "action": "log_only",
  "result": null, "actual": null, "graded_at": null
}
```

Shadow rows never change `cal_p`, gates, sizing, ticket construction or any Dabble slip.

### 7.4 Promotion criteria (all must hold on rows written before tip)

1. At least 30 slate dates and 2,000 graded legs at mid ≥ 0.90, with at least 300 `*PROT` YES legs for any floor claim.
2. Brier with the feature beats the same-timestamp mid by at least 0.0005, date-clustered t ≥ 3.0 (the program's forward bar), better on at least 60% of dates.
3. In the 90%+ bucket the adjusted probability is within 1.5 points of the realised hit rate and no worse than the mid's own gap.
4. No protected segment (YES `*PROT` floors, NO ceilings, tail totals) is worse by more than one standard error.
5. For a veto flag: flagged legs under-hit the mid by at least 3 points on n ≥ 300, with a clustered z of 3.0 or more, and the same sign in both halves.
6. Coefficients frozen before the window; every tested version counted in the ledger; Blaine sees the result before anything goes live.

Today S956-1 meets none of criteria 1, 2 and 5.

### 7.5 Sealed forward test for S956-1 (registered now, to be opened only when the December 27+ seal is lifted)

- **Population:** Kalshi NBA YES floors on points, rebounds and assists, standard and `*PROT`, last pre-tip mid ≥ 0.90, standard quote width ≤ 4c, player with 8+ games this season in the box table, games dated December 27, 2026 or later. December 26 has been seen (section 4.4) and is excluded.
- **Frozen constants:** the φ and league values in 7.2, flag = `iC ≤ 0`, offset coefficient 0.417.
- **R1 (veto):** flagged legs hit at least 3.0 points under their mid, n ≥ 300, game-clustered z ≤ −3.0.
- **R2 (spread):** unflagged minus flagged gap ≥ 3.0 points, z ≥ 3.0.
- **R3 (offset):** `mid + 0.417·iC` beats the mid by at least 0.0005 Brier, date-clustered t ≤ −3.0, on at least 30 slates.
- **R4 (`*PROT`):** same sign on at least 300 protected floors, scored separately.
- **Retire** if after 600 flagged and 1,200 unflagged legs the spread is under 2 points or reversed. Sunset February 28, 2027.
- **Power:** the spread's standard error was 2.3 points on 641 legs. A true 5.8-point spread reaches z 3 at roughly 900 legs, about 24 slates at 38 qualifying legs per slate. A true 2.2-point spread (the protected-leg estimate) needs about 6,400 legs and will not resolve this season.

---

## 8. Multiple-testing count

| Block | Comparisons |
|---|---|
| Half-life contrasts (3 stats × 8 contrasts × 2 seasons) | 48 |
| Pooled leg walk-forward (5 arms × 8 segments) | 40 |
| Side-specific walk-forward (2 sides × 4 arms × 6 segments) | 48 |
| Tercile and model-rated bucket cells | 50 |
| Carry sign-split cells (2 sides × 8 bands × 4 cuts) | 64 |
| Protected-leg frozen arms and cells | 64 |
| Clustered z contrasts | 13 |
| Mechanism check (in-season form and rate-only carry) | 9 |
| December 26 forward day (arms, segments, split cells) | 30 |
| **Total** | **about 370**, plus 96 descriptive calibration cells in 3.4 |

At about 370 looks, four or five results at |z| ≥ 2.5 are expected by chance. The strongest leg-level result here is z 2.7. The projection results in section 3 (z −4.4 to −8.1 for the split, −6.1 for rebound carry) survive any correction, but they are projection facts, not leg edges. The ledger is `CLA-956_scripts/multiple_testing_ledger.jsonl`.

---

## 9. Verified, hypotheses, and not verified

**Verified (jq output in this session)**

- Every number in sections 3 and 4, from the `out_*.json` files.
- Season A and the in-season variant of season B give identical grids in A, as they must.
- No leg joins to a projection row dated differently from its own game; 1,867 legs sit in 21 games missing from the box folder.
- No row dated December 27 or later was read. The protected legs were filtered on date and carry only the four ticker tokens listed at the top.

**Hypotheses**

- Rebounding rate is a trait and scoring rate is a role, which is why carry helps one and not the other.
- S956-1, if real, would mean the market under-weights last season's rate on floors. The absence of any NO-side effect, the opposite sign of the in-season analogue and two unconfirmed forward looks all argue that it is noise.
- The points and assists shortfall on placed protected floors is the placer's selection, not the series.

**Not verified**

- Anything on threes (not in the box table), NFL, NCAAB, NCAAF, MLB, NHL or Dabble in this pass. CLA-561 covers the cross-sport half-life transfer.
- The Python port (never executed).
- The player-code join for 51 of 394 protected tickers; a unique initial-plus-surname match could still be the wrong player if the right one is absent from the panel.
- External claims about DARKO, MoneyPuck and Dimers (web access is withheld; taken from the gap audit).

**Caveats**

- One forward season for the half-life picks (35 test dates) and one December for priced legs.
- Probabilities use a normal approximation; calibration statements in 3.4 are specific to that form.
- The cold-start table has no standard errors.
- Protected legs are placed legs on four slates, deduplicated by ticker at the first placement's quote.
- The 2026-27 box folder is incomplete, which blunts every 2026-27 projection equally.

---

## 10. Files

`research/claude_architect/reports/CLA-956_scripts/`

| File | Content |
|---|---|
| `PROGRAMS.md` | Every jq program as run, in order, with inputs and outputs |
| `e956.jsonl`, `e956_fin.jsonl` | As-of projection state per player-game (34,266 rows) and per player at the end of the table (502) |
| `c956.jsonl` | Per-date deviance grids (185 dates) |
| `l956.jsonl`, `p956.jsonl`, `f956.jsonl` | Standard-leg join (9,488), protected-leg join (394, 343 matched), feature rows (9,831) |
| `out_t1_halflife_wf.json`, `out_t1_profiles.json`, `out_t1_coldstart.json` | Section 3.1–3.3 |
| `out_t4_model_rungs.jsonl` | Section 3.4 |
| `out_t2_leg_wf.json`, `out_t2_buckets.json` | Sections 4.2–4.3 |
| `out_t3a_side_wf.json`, `out_t3b_cells.json`, `out_t3c_prot_frozen.json`, `out_t3d_cluster_z.json`, `out_t3e_mechanism.json` | Sections 4.4–4.5 |
| `f956_fwd26.jsonl`, `out_t5_fwd26.json` | December 26 forward-day feature rows (708, 593 matched) and results (section 4.4 and 4.4b) |
| `cla956_carry_shadow.py` | Unexecuted Python port of the state, features and shadow row |
| `multiple_testing_ledger.jsonl` | Comparison counts by block |
