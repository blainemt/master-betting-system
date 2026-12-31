# CLA-936 — Walk-Forward Validation, pass 4: umpire called-strike tendency (catalog MLB-06)

Claude Architect Worker 7, 2026-12-30 (session 05:57 to about 06:25 AM PT). Research, spec and prototype only. No bets, RFQs, production edits, daemon restarts, commits or pushes. No SQLite database or `-wal`/`-shm` file was opened and no secret was read or printed. Every number below came from inline `jq` over JSONL files already on disk; `python3` needed approval in this runner, so the Python in `CLA-936_scripts/` has **never been executed**. All MLB data ends 2026-09-27, so the Dec 27+ holdout is untouched by construction.

Personas: **Devon** built the tests. **Maya** red-teamed them (section 7).

---

## 0. Verdict

**REJECT for promotion. This is the ninth null for MLB-06** (after CLA-095, 170, 199, 216, 260, 355, 449 and 634). The umpire tag stays log-only at zero weight. It may not gate, veto, boost, pick a rung, pick a Dabble side or change a stake.

Pass 4 adds four tests the earlier eight briefs did not run. All four agree.

| New test | Result | Reading |
|---|---|---|
| **Ladder-sum residual** on the pre-2026 umpire rating (every listed rung of every start, not one leg) | +0.008 rungs per rating unit (SE 0.030, t 0.27; 4,020 starts, 184 dates). Halves −0.030 and +0.051 | No mean shift that the Kalshi mid misses |
| **In-season umpire index**: each umpire's own 2026 record against the market, as of the day before | Slope of the next start's residual on the index −0.22 (SE 0.17). Positive in neither half | A 2026-refreshed index does not persist. The "stale pre-challenge rating" excuse is closed |
| **Variance components** | Between-umpire variance −0.014 (SE 0.014), below pure noise. Opposing starters' residuals correlate −0.002 (SE 0.022; 2,044 games) | Even a perfect persistent index is worth at most about 0.09 rungs per start (95%). No shared game-day factor is visible |
| **Monthly expanding walk-forward by leg class**, mid as offset, two umpire features | The umpire term loses to an intercept-only recalibration in 10 of 12 arms; the two exceptions are at t 0.74 (158 legs) and t 0.25 | Nothing gains out of sample on floors 90c+, floors 96c+, NO ceilings, right-tail rungs or all rungs |

Three things to know beyond the verdict:

1. **One sign pattern keeps showing up and still does not clear the bar.** YES strikeout floors at a 90c+ ask hit 94.6% behind strongly pitcher-friendly umpires (rating ≥ +1; 280 legs) against a 91.5% mid, and 89.9% behind strongly hitter-friendly ones (347 legs). Against the rest of the class that is +3.2 points (t 2.2) and −2.3 points (t −1.3). The same sign appears at 75–85c and 96c+, and is absent at 85–90c. It is **not a strikeout mean shift**: NO ceilings do not move the opposite way, and the ladder-sum test is flat. It is the same 2026 data that CLA-355 and CLA-634 already read, so it is not new evidence. It fails the walk-forward (section 5.4). It is registered as forward shadow test **S936-2**, nothing more.
2. **The ladder-sum method makes this family testable for the first time.** CLA-170 put the leg-level test at about 35 seasons. One season of ladder sums gives SE 0.030 rungs per rating unit, so a fully unpriced effect of 0.06 strikeouts would show at t ≥ 3 in roughly four to six seasons, and its absence can be shown sooner. Even then the payoff is capped: at most about 0.75 point on a 90c+ floor per rating unit (section 5.9).
3. **The earlier evidence files are no longer on the box.** Five extracts the earlier umpire briefs relied on are missing from local disk (`st355.jsonl`, `starters351.jsonl`, `replay2026_games.jsonl`, `out_mlb_ump.json`, the FBQ-822 predictions CSV). Sibling briefs CLA-933 and CLA-935 report that a Dec 29–30 offload archived MLB raw data and most extracts; I did not check the archive. The only umpire-joined file still local was `CLA-634_scripts/l634.jsonl`; a copy is now in `CLA-936_scripts/`. Until the archive is restored, the earlier eight nulls cannot be re-run from their own inputs.

**Recommendation:** stop queuing MLB-06 briefs. Log the 2027 shadow rows in section 8, run the three pre-registered forward tests once after the 2027 season, and retire the family on 2027-11-15 if none reaches t 3.0 (the date CLA-634 already set).

---

## 1. Scope and standing rules

- **Sport.** Plate-umpire called-strike tendency exists only in MLB. The other five core sports (NBA, NFL, NHL, NCAAB, NCAAF) have their own officiating briefs; CLA-541 covered the cross-sport transfer. No soccer, tennis, UFC or other sport appears here.
- **Kalshi.** Every parlay keeps Protected Picks on and every YES player prop must be `*PROT`. `fast_parlay_placer.py:62-76` (checked this session) lists only `KXMLBTOTAL`, `KXMLBTEAMTOTAL`, `KXMLBSPREAD` and `KXMLBGAME` for MLB. There is no Protected MLB strikeout series, so **every strikeout leg below is shadow-only on Kalshi**. No player NO ceiling traps. If a safer rung is at its exposure cap, switch to a different pitcher; never take a tighter rung on the same pitcher.
- **Dabble.** Exactly 16 legs; Blaine places the slip.
- **Priority.** True leg hit probability and calibration come before quote EV. The leg probability is the Kalshi mid; nothing here moves it.
- **Stakes** are in dollars. Nothing here is staked: the result is a $0 shadow log.
- **MLB is out of season.** These results lie dormant until late March 2027.

## 2. What pass 4 adds (and does not repeat)

| Earlier brief | What it tested | What pass 4 does instead |
|---|---|---|
| CLA-170 | Outcome-level index on 2024–26 box results and 2026 quotes by umpire third | Uses every rung of each ladder as one statistic per start (section 5.1) |
| CLA-260, 355 | One leg per starter by tier, month-ahead tier shifts, side picks, dependence of floors | Continuous rating with a logistic mid offset by class; variance components from ladder sums (5.3, 5.4) |
| CLA-449 | Post-mortem and ticket vetoes | Slate replays with four mechanism-signed rules (5.7) |
| CLA-634 | Steam, timing, live weight | Not repeated |
| none | — | **In-season as-of umpire index** built from 2026 results against the market (5.2). Every earlier brief used the rating frozen at 2025-12-31, and each one named staleness under the 2026 challenge system as an open excuse |
| none | — | Dispersion test, and umpire × pitcher-style interaction (5.6, 5.8) |

## 3. Data, provenance and leakage controls

| File (under `research/claude_architect/reports/`) | Rows | Use |
|---|---:|---|
| `CLA-634_scripts/l634.jsonl` (copied to `CLA-936_scripts/l634_copy.jsonl`) | 28,034 Kalshi `KXMLBKS` YES rungs; 4,423 starts; 2,379 games; 184 dates (2026-03-25 → 09-27) | Last pre-game bid and ask (median 15 minutes before first pitch), YES result, plate umpire id `hp`, rating `z`, tier |
| `CLA-932_scripts/s932.jsonl` | 4,423 starts | Pitcher and opponent chase terms for the interaction test, and an independent check of the ladder sums |
| `CLA-936_scripts/s936.jsonl` (built here) | 4,423 starts | One row per start: ladder sums, umpire rating, as-of in-season running sums |
| `CLA-936_scripts/l936.jsonl` (built here) | 28,034 rungs | Leg-level rows with the as-of running sums attached |

- **Rating `z`.** CLA-289's `csae_z`: called strikes above expected per plate game, shrunk by prior games, z-scored across qualified umpires, **frozen at the 2025-12-31 seed state**. Positive means pitcher-friendly. No 2026 outcome enters it. Tiers: P at z ≥ +0.4307, H at z ≤ −0.4307, N between; U0 = no assignment in the backfill, U1 = unqualified umpire, X = no game row. Coverage: 4,020 rated starts, 249 U0, 148 U1, 6 X; 84 distinct umpires.
- **Quotes.** Every quote in the file is tight: the widest spread is 5c. Mid = (bid + ask)/2.
- **Cross-check.** The ladder-sum total over all starts is 75.11 in both `s936.jsonl` and the sibling `s932.jsonl`, built from different source files.
- **Leakage.** The in-season index for a start uses only that umpire's starts on **strictly earlier dates**. Walk-forward fits use only earlier months. The one look-ahead assumption is inherited: plate assignments come from a final box backfill with no posting time, so the replay assumes the assignment was public before the bet. That can only flatter the umpire.
- **Clustering.** Every standard error clusters by date (184 clusters). Rungs of one start are comonotone, so rung-level counts are never treated as independent.

**What the data cannot show.** No MLB sportsbook prop, no 2026 game-total close and no placed MLB strikeout leg exists on disk. `CLA-631_scripts/j631.jsonl` holds 2023–2025 closes and totals but has no umpire id, and the umpire tables for those seasons are no longer on the box, so **no new tail-total test was possible** (section 5.10).

## 4. Feature definitions (exact)

| Field | Definition |
|---|---|
| `R` | Ladder-sum residual for one start: sum over listed rungs of (YES result − pre-game mid). It equals the strikeout count clipped to the ladder, minus the market's expectation of the same |
| `Rlo`, `Rmid`, `Rhi` | The same sum over rungs with mid ≥ 0.75, between 0.25 and 0.75, and ≤ 0.25 |
| `D` | `Rhi − Rlo`. Positive when the outcome is more spread out than the market implied |
| `EK`, `V` | Sum of mids (market-implied rungs) and sum of mid × (1 − mid) |
| `un`, `uR` | For the start's plate umpire: number of his 2026 starts on earlier dates, and the sum of `R` over them |
| `idx18` | `uR / (un + 18)`: in-season as-of umpire index, shrunk by 18 starts (the 9-game shrinkage of CLA-096, two starters per game). `idx60` uses 60. SD of `idx18` is 0.175 |
| Leg classes | **F90**: YES rung with ask ≥ 0.90. **F96**: ask ≥ 0.96. **N90**: NO side with NO ask (1 − bid) ≥ 0.90; p = 1 − mid, hit = 1 − result. **N95** likewise. **RT**: YES rung with mid ≤ 0.25 (right-tail breakout). **ALL**: every rung |
| Extreme cells | P1: z ≥ +1 (mean z +1.58). H1: z ≤ −1 (mean z −1.40) |

Unit facts used later: SD of `R` is 1.859 rungs; a ladder lists 6.3 rungs on average; the listed ladder spans at least 75% of the strikeout distribution (mean top-rung mid 0.827, bottom-rung mid 0.080), so a shift of δ strikeouts moves `R` by between 0.75 δ and δ.

## 5. Results

### 5.1 Ladder-sum residual on the frozen rating (P1)

Date-clustered OLS on 4,020 rated starts. Slopes are per unit of z (SD of z is 0.947).

| Outcome | Slope | SE | t |
|---|---:|---:|---:|
| `R`, all rungs | +0.0081 | 0.0297 | 0.27 |
| `R`, March–June (2,132 starts) | −0.0297 | 0.0353 | −0.84 |
| `R`, July–September (1,888 starts) | +0.0509 | 0.0495 | 1.03 |
| `Rlo` (floor-side rungs) | +0.0142 | 0.0074 | 1.92 |
| `Rmid` | +0.0024 | 0.0174 | 0.14 |
| `Rhi` (right-tail rungs) | −0.0085 | 0.0126 | −0.67 |
| Realised rungs hit | +0.0067 | 0.0347 | 0.19 |
| `EK`, market-implied rungs | −0.0014 | 0.0185 | −0.08 |

- Monthly slopes: +0.06, −0.03, −0.04, −0.04, +0.14, −0.06, +0.09. Three of seven are positive.
- Mean `R` by tier: H −0.021 (SE 0.049; 1,319 starts), N +0.024 (0.051; 1,351), P +0.023 (0.050; 1,350). P1 +0.077 (0.076; 537). H1 −0.004 (0.066; 712).
- Unrated games: U0 +0.109 (SE 0.107; 249 starts), U1 +0.125 (0.155; 148). This is the L355-U0 lead again, at t about 1.
- **The 2026 strikeout count itself does not load on the rating** (+0.007, SE 0.035), and neither does the market's expectation (−0.001, SE 0.019). In the first season of the challenge system there was nothing to price. This agrees with CLA-170's 2026 slope of 0.00.

**Bound.** The 95% interval for the `R` slope is −0.050 to +0.066 rungs per rating unit. In strikeouts that is at most 0.066 / 0.75 = **0.088 per rating unit**. The mechanism size from CLA-170 is 0.04 to 0.08 strikeouts per SD, so one season rules out the top of that range being unpriced and cannot rule out the bottom.

### 5.2 In-season as-of umpire index (P3)

This is the first test of a 2026-refreshed umpire signal. The index is the umpire's own earlier 2026 results against the Kalshi mid. 4,168 starts have a known umpire id.

| Regression of the next start's `R` | Slope | SE | t |
|---|---:|---:|---:|
| on `idx18`, all | −0.2245 | 0.1741 | −1.29 |
| on `idx60`, all | −0.5034 | 0.3427 | −1.47 |
| on `idx18`, umpire has ≥ 20 earlier starts (2,467) | −0.3781 | 0.2139 | −1.77 |
| on the raw earlier mean, ≥ 20 earlier starts | −0.2303 | 0.1359 | −1.69 |
| on `idx18`, March–June (2,202) | −0.0011 | 0.2538 | 0.00 |
| on `idx18`, July–September (1,966) | −0.4277 | 0.2353 | −1.82 |
| `Rlo` on `idx18` | −0.024 | 0.043 | −0.56 |
| `Rhi` on `idx18` | −0.112 | 0.068 | −1.64 |

- Umpires running above the market so far (index > +0.05, ≥ 20 starts): next-start mean `R` −0.056 (SE 0.057; 1,162 starts). Running below (index < −0.05): +0.041 (SE 0.067; 888). The sign is reversed.
- The frozen rating does not predict the in-season index: −0.002 per rating unit (SE 0.005; 2,401 starts).
- How strong is this? A persistent unpriced umpire effect implies a positive slope. At the largest effect section 5.3 allows (SD 0.09 rungs) the expected slope is about +0.11; the estimate is 1.9 SE below that and 1.3 SE below zero. So this is supporting evidence, not a kill on its own.

### 5.3 Variance components (P4)

These bound what **any** umpire index could add, including one we do not have.

| Component | Estimate | SE | 95% upper bound |
|---|---:|---:|---|
| Between-umpire variance of mean `R` (split-half: odd against even games; 83 umpires with ≥ 20 starts, mean 50) | −0.0143 | 0.0141 | SD ≤ 0.094 rungs per start (one-sided); ≤ 0.115 (two-sided) |
| Same-game covariance of the two starters' `R` (2,044 games) | −0.0075 | 0.0776 | shared factor SD ≤ 0.35 rungs; correlation −0.002 (SE 0.022) |
| The same, extreme-umpire games (575) | −0.112 | 0.146 | — |
| The same, other rated games (1,282) | +0.051 | 0.101 | — |

- The variance of the 83 umpire means is 0.0557. Pure noise predicts 0.0707. Umpires differ from each other **less** than chance alone would produce.
- A perfectly known persistent umpire tendency would explain at most 0.094² / 1.859² = **0.26% of a start's residual variance**. As a post-mortem miss tag, "umpire" would be the wrong explanation almost every time.
- Opposing starters share the plate umpire, the park and the weather. Their residuals are uncorrelated, so no shared game-day factor of any kind is left in the mid. This is the ladder-sum version of CLA-355's leg-level result (+0.016) and it is far tighter.

### 5.4 Monthly expanding walk-forward by leg class (P2)

Model: logit P(hit) = logit(mid) + a + b·x, ridge 1 on both parameters, 12 Newton steps. `q0` fits `a` only; `q1` fits both. Training is every earlier month; test months are May to September. Gains are (Brier(reference) − Brier(`q1`)) × 10⁴, so positive means the umpire arm is better.

**Arm A: x = frozen rating z** (rated legs only)

| Class | Test legs | Hit % | Mid % | Brier mid | Brier `q0` | Brier `q1` | Gain vs mid (SE; t) | Gain vs `q0` (SE; t) | Fold slopes b |
|---|---:|---:|---:|---:|---:|---:|---|---|---|
| F90 | 1,701 | 91.65 | 91.48 | 0.07643 | 0.07666 | 0.07672 | −2.84 (2.45; −1.16) | −0.60 (1.32; −0.45) | +0.32, +0.16, +0.19, +0.13, +0.06 |
| F96 | 154 | 94.16 | 94.52 | 0.05481 | 0.05533 | 0.05549 | −6.76 (8.19; −0.83) | −1.60 (3.77; −0.42) | 0.00, +0.29, +0.36, +0.38, +0.15 |
| N90 | 4,152 | 92.24 | 93.09 | 0.07103 | 0.07100 | 0.07100 | +0.27 (1.17; 0.23) | −0.01 (0.44; −0.03) | +0.01, +0.05, +0.07, +0.02, +0.06 |
| N95 | 1,898 | 94.20 | 95.13 | 0.05454 | 0.05450 | 0.05450 | +0.36 (0.85; 0.43) | 0.00 (0.29; −0.01) | −0.06, +0.01, +0.03, +0.04, +0.08 |
| RT | 8,060 | 12.51 | 12.04 | 0.10613 | 0.10617 | 0.10627 | −1.42 (0.95; −1.50) | −1.04 (0.62; −1.68) | +0.01, −0.08, −0.06, +0.02, −0.03 |
| ALL | 21,541 | 43.37 | 43.09 | 0.16035 | 0.16043 | 0.16046 | −1.14 (0.68; −1.68) | −0.36 (0.33; −1.07) | −0.01, −0.03, −0.03, +0.01, −0.01 |

**Arm B: x = `idx18` / 0.175** (legs with a known umpire id)

| Class | Test legs | Hit % | Mid % | Brier mid | Brier `q0` | Brier `q1` | Gain vs mid (SE; t) | Gain vs `q0` (SE; t) | Fold slopes b |
|---|---:|---:|---:|---:|---:|---:|---|---|---|
| F90 | 1,758 | 91.70 | 91.47 | 0.07602 | 0.07627 | 0.07630 | −2.82 (2.13; −1.32) | −0.36 (0.84; −0.42) | +0.19, +0.06, +0.06, −0.03, −0.07 |
| F96 | 158 | 94.30 | 94.51 | 0.05352 | 0.05401 | 0.05366 | −1.44 (6.98; −0.21) | +3.49 (4.74; 0.74) | −0.15, +0.15, −0.29, −0.58, −0.54 |
| N90 | 4,321 | 92.11 | 93.08 | 0.07223 | 0.07218 | 0.07218 | +0.51 (1.22; 0.42) | −0.01 (0.48; −0.02) | −0.05, +0.02, +0.05, +0.08, +0.07 |
| N95 | 1,964 | 94.04 | 95.13 | 0.05599 | 0.05594 | 0.05603 | −0.36 (1.09; −0.33) | −0.93 (0.69; −1.34) | −0.22, −0.01, −0.06, −0.02, −0.03 |
| RT | 8,388 | 12.67 | 12.04 | 0.10741 | 0.10743 | 0.10740 | +0.05 (1.27; 0.04) | +0.25 (0.99; 0.25) | +0.04, −0.05, −0.06, −0.09, −0.09 |
| ALL | 22,417 | 43.43 | 43.07 | 0.16067 | 0.16076 | 0.16083 | −1.53 (1.05; −1.45) | −0.66 (0.84; −0.78) | +0.08, −0.01, 0.00, −0.03, −0.03 |

Reading:

- **No arm beats the mid by a detectable amount.** The best is +0.51 × 10⁻⁴ (t 0.42) on N90, and all of it is the intercept: the umpire term adds −0.01.
- **Against the intercept-only recalibration the umpire term loses in 10 of 12 arms.** The exceptions are both in arm B: F96 at t 0.74 on 158 legs, with a slope that flips sign between folds, and RT at t 0.25.
- F90 with the frozen rating is the instructive case. The fitted slope is positive in every fold, and it shrinks each time a month is added (+0.32 → +0.06). A slope that is fitted positive five times and still loses out of sample is what an early-season accident looks like.
- For the NO classes a positive slope means pitcher-friendly umpires go with **more** NO-ceiling hits. That is the wrong sign for the called-strike mechanism, and arm A shows it in 5 of 5 folds for N90 and 4 of 5 for N95.

### 5.5 Bucket tables, full season (P5)

Hit, mid and residual in percent; SE clustered by date; Brier against the mid.

**YES floors, ask ≥ 90c (F90)** — class ask 92.62

| Bucket | Legs | Hit | Mid | Hit − mid (SE) | Brier |
|---|---:|---:|---:|---:|---:|
| All | 2,072 | 92.13 | 91.45 | +0.68 (0.61) | 0.0723 |
| H tier | 621 | 90.98 | 91.40 | −0.42 (1.08) | 0.0821 |
| N tier | 605 | 92.07 | 91.48 | +0.59 (1.06) | 0.0729 |
| P tier | 667 | 92.50 | 91.49 | +1.01 (1.03) | 0.0692 |
| Unrated (U0, U1, X) | 179 | 94.97 | 91.37 | +3.60 (1.54) | 0.0480 |
| P1 (z ≥ +1) | 280 | 94.64 | 91.49 | +3.16 (1.37) | 0.0521 |
| H1 (z ≤ −1) | 347 | 89.91 | 91.35 | −1.44 (1.62) | 0.0912 |
| In-season index > +0.05 | 653 | 91.88 | 91.48 | +0.41 (1.03) | 0.0747 |
| In-season index < −0.05 | 475 | 91.79 | 91.40 | +0.39 (1.26) | 0.0753 |

Slope of (hit − mid) on z: +0.87 points (SE 0.54, t 1.61); March–June +1.33 (t 1.92); July–September +0.49 (t 0.62). On the in-season index: −0.02 (SE 0.61).

**YES floors, ask ≥ 96c (F96)** — class ask 96.33

| Bucket | Legs | Hit | Mid | Hit − mid (SE) | Brier |
|---|---:|---:|---:|---:|---:|
| All | 184 | 95.11 | 94.50 | +0.61 (1.47) | 0.0464 |
| H tier | 54 | 92.59 | 94.51 | −1.92 (3.24) | 0.0686 |
| N tier | 54 | 98.15 | 94.53 | +3.62 (1.96) | 0.0194 |
| P tier | 64 | 93.75 | 94.50 | −0.75 (2.93) | 0.0586 |
| Unrated | 12 | 100.00 | 94.29 | +5.71 (all hit) | 0.0033 |
| P1 | 28 | 96.43 | 94.52 | +1.91 (3.58) | 0.0352 |
| H1 | 32 | 93.75 | 94.55 | −0.80 (4.22) | 0.0586 |

Slope on z: +0.43 (SE 1.52). On the in-season index: −3.30 per SD (SE 1.86, t −1.78), the wrong sign. The 96c+ floor is where the protected-floor rule lives, and it shows no umpire ordering at all: N is best, P is below the mid.

**NO ceilings, NO ask ≥ 90c (N90)** — class ask 94.18

| Bucket | Legs | Hit | Mid | Hit − mid (SE) | Brier |
|---|---:|---:|---:|---:|---:|
| All | 5,552 | 92.15 | 93.17 | −1.02 (0.43) | 0.0720 |
| H tier (should help the leg) | 1,669 | 92.33 | 93.20 | −0.87 (0.81) | 0.0700 |
| N tier | 1,696 | 92.39 | 93.16 | −0.76 (0.69) | 0.0698 |
| P tier (should hurt the leg) | 1,668 | 92.21 | 93.15 | −0.94 (0.70) | 0.0718 |
| Unrated | 519 | 90.56 | 93.12 | −2.56 (1.49) | 0.0860 |
| P1 | 667 | 92.35 | 93.09 | −0.73 (1.31) | 0.0704 |
| H1 | 910 | 91.32 | 93.19 | −1.87 (1.18) | 0.0789 |

**NO ceilings, NO ask ≥ 95c (N95)** — class ask 96.38

| Bucket | Legs | Hit | Mid | Hit − mid (SE) | Brier |
|---|---:|---:|---:|---:|---:|
| All | 2,636 | 94.20 | 95.22 | −1.03 (0.49) | 0.0548 |
| H tier | 797 | 94.86 | 95.25 | −0.39 (0.83) | 0.0487 |
| N tier | 818 | 94.01 | 95.19 | −1.18 (0.85) | 0.0563 |
| P tier | 796 | 94.35 | 95.20 | −0.85 (0.77) | 0.0536 |
| Unrated | 225 | 92.00 | 95.30 | −3.30 (1.79) | 0.0750 |
| P1 | 317 | 94.64 | 95.19 | −0.56 (1.26) | 0.0510 |
| H1 | 437 | 93.36 | 95.21 | −1.85 (1.22) | 0.0622 |

Slopes on z: N90 +0.40 (SE 0.50), N95 +0.30 (SE 0.51). Both have the wrong sign for the mechanism.

**Right-tail YES rungs, mid ≤ 25c (RT)** — class ask 12.84

| Bucket | Legs | Hit | Mid | Hit − mid (SE) | Brier |
|---|---:|---:|---:|---:|---:|
| All | 10,563 | 12.58 | 11.92 | +0.66 (0.44) | 0.1067 |
| H tier | 3,170 | 12.33 | 11.91 | +0.42 (0.83) | 0.1047 |
| N tier | 3,234 | 12.49 | 11.98 | +0.51 (0.73) | 0.1057 |
| P tier | 3,185 | 12.50 | 11.88 | +0.61 (0.83) | 0.1062 |
| Unrated | 974 | 13.96 | 11.88 | +2.08 (1.42) | 0.1177 |
| P1 | 1,258 | 11.76 | 11.87 | −0.10 (1.38) | 0.1015 |
| H1 | 1,712 | 13.03 | 11.87 | +1.16 (1.13) | 0.1105 |

Slope on z: −0.35 (SE 0.53). Right-tail breakouts hit less often than their ask in every rated tier.

Two class-level facts stand regardless of the umpire and matter more than he does:

- **NO strikeout ceilings run 1.0 point under the mid and about 2 points under the ask** at both 90c+ and 95c+ (t −2.4 and −2.1 against the mid). This repeats CLA-932 and supports the standing rule against player NO ceiling traps.
- **96c+ strikeout floors hit 95.1% against a 96.3c ask.** They are fairly priced at the mid and lose at the ask.

### 5.6 The floor-side pattern, examined (P6, P6b, P6c)

Extreme-umpire floors by ask band (hit − mid in points, SE in brackets, legs after the comma):

| Ask band | P1 | H1 | Other rated | Step slope (P1 = +1, H1 = −1) |
|---|---|---|---|---|
| 75–85c | +2.53 (2.35), 292 | −4.52 (2.17), 386 | +1.11 (1.00), 1,494 | +3.73 (1.59), t 2.34 |
| 85–90c | −1.74 (2.60), 171 | −1.26 (2.37), 230 | −1.38 (1.28), 947 | −0.23 (1.72), t −0.13 |
| 90–96c | +3.29 (1.48), 252 | −1.51 (1.75), 315 | +0.32 (0.79), 1,154 | +2.36 (1.14), t 2.06 |
| 96c+ | +1.91 (3.58), 28 | −0.80 (4.22), 32 | +0.14 (2.02), 112 | +1.34 (2.77), t 0.48 |

The same cells for NO ceilings give step slopes of +0.95, +0.09, +0.77 and +0.36 points (all |t| < 0.8). Under a called-strike mean shift these should be **negative**.

Against the rest of the class (the comparison CLA-932 showed is the right one):

| Cell | Difference in hit − mid | SE | t |
|---|---:|---:|---:|
| F90, P1 against rest | +3.23 | 1.48 | 2.18 |
| F90, H1 against rest | −2.26 | 1.74 | −1.30 |
| Floors 75c+, P1 against rest | +2.17 | 1.49 | 1.45 |
| Floors 75c+, H1 against rest | −3.10 | 1.61 | −1.93 |
| N90, P1 against rest | +0.15 | 1.46 | 0.10 |
| N90, H1 against rest | −1.23 | 1.24 | −0.99 |
| RT, P1 against rest | −0.71 | 1.49 | −0.48 |
| RT, H1 against rest | +0.78 | 1.20 | 0.65 |
| F90, unrated against rated | +3.20 | 1.53 | 2.09 |

Why this is not promoted:

1. **Stability.** P1 floors in the 90–96c band by half: +5.2 points March–June, +2.0 July–September. F90 P1 by month (hit − mid): +8.9, −1.9, +8.4, +1.7, −1.0, +5.8 from April to September. H1 by month: +0.8, −3.5, −1.8, +3.2, +2.0, −10.4. The P1-minus-H1 gap is positive in 4 of 6 months, and April, June and September carry all of it.
2. **Not a mean shift.** Hitter-friendly umpires go with more floor misses, more NO-ceiling misses and more right-tail hits at once. That is a wider outcome, not a lower one. The direct dispersion test is weak: `D` on z −0.023 (SE 0.014, t −1.66), with the same sign in both halves (−0.022, −0.023); squared residual on z −0.11 (SE 0.08, t −1.35).
3. **Too large for the mechanism.** A mean shift consistent with the ladder-sum bound can move an F90 floor by at most 0.75 point per rating unit (section 5.9), which is about 1.2 points for the P1 cell. The observed +3.2 is 1.4 SE above that ceiling.
4. **It fails out of sample.** Section 5.4, F90 arm A: −0.60 × 10⁻⁴ against the intercept-only fit.
5. **Multiple testing.** This brief examined about 270 cells (section 8.3). The family-wise bar is |z| ≥ 3.7. The largest clustered statistic on a non-degenerate cell is 2.34.
6. **It is the same data again.** CLA-355 reported P minus H +1.54 points and a slope of +0.87 on these floors. The 2026 season has now been read by six briefs.

A possible mechanism, labelled as my conjecture and untested: a tight zone means more walks and longer counts, so starters leave earlier and miss floors, while those who stay rack up deep-count strikeouts. CLA-170 found that the umpire's record predicts walks (z 4.1). Pitch counts and batters faced by umpire would test this; neither is joined to an umpire id on disk.

### 5.7 Slate replays (P7)

One safest floor per start (lowest rung with ask ≥ 90c; 2,037 candidates). Base rule: the top k by ask each date. Each umpire rule is signed by the mechanism before looking at results; the tilt uses the in-sample slope (+0.87 points per rating unit), which flatters it.

| Replay | Dates | Base leg hit % | Rule leg hit % | Base all-hit slates | Rule all-hit slates | Swapped legs: dropped hit % → added hit % |
|---|---:|---:|---:|---:|---:|---|
| 4 floors, veto H1 | 153 | 94.61 | 94.12 | 121 | 119 | 88: 95.45 → 92.05 |
| 4 floors, veto all H | 149 | 94.63 | 93.62 | 118 | 113 | 157: 96.82 → 92.99 |
| 4 floors, rating tilt | 160 | 94.06 | 94.06 | 125 | 125 | 140: 92.14 → 92.14 |
| 4 floors, P1 first | 160 | 94.06 | 94.06 | 125 | 125 | 158: 94.94 → 94.94 |
| 8 floors, veto H1 | 121 | 91.94 | 92.25 | 63 | 65 | 137: 91.24 → 93.43 |
| 8 floors, rating tilt | 130 | 91.92 | 92.60 | 67 | 73 | 130: 86.92 → 92.31 |
| 8 floors, P1 first | 130 | 91.92 | 92.50 | 67 | 72 | 97: 89.69 → 95.88 |
| Dabble-style 16 (highest-mid rung per start), rating tilt | 166 | 87.20 | 87.16 | 33 | 33 | 94: 87.23 → 86.17 |
| Dabble-style 16, veto H1 | 152 | 87.54 | 86.27 | 31 | 26 | 385: 87.53 → 79.48 |
| Dabble-style 16, P1 first | 166 | 87.20 | 87.01 | 33 | 31 | 168: 80.36 → 77.38 |

- **Vetoes cost winners where it matters.** Among the four safest floors, the legs a hitter-umpire veto removes hit 95–97%. The veto loses 2 to 5 all-hit slates.
- The 8-floor replays lean the umpire's way (+0.3 to +0.7 point; the tilt's swapped legs differ by 5.4 points, t about 1.6). The 4-floor and 16-leg replays lean the other way or are flat. That is what noise looks like.
- **Dabble 16.** The tilt changes 94 of 2,656 legs and no slip outcome. The veto loses 5 perfect slips out of 31. An umpire rule does not improve a 16-leg slip.

### 5.8 Umpire × pitcher style (P9, exploratory)

If the zone matters, it should matter more for pitchers who depend on it. Using the as-of chase terms from CLA-166 (pitcher term `fp`, opponent term `fo`, sum `ch`):

| Regression of `R` | Slope | SE | t |
|---|---:|---:|---:|
| on z × standardised `fp` | +0.032 | 0.032 | 0.98 |
| on z × standardised `fo` | +0.009 | 0.029 | 0.33 |
| on z × standardised `ch` | +0.026 | 0.030 | 0.87 |
| `Rlo` on z × standardised `fp` | +0.0168 | 0.0080 | 2.10 |
| on z, low-chase pitchers only (1,499) | −0.006 | 0.049 | −0.13 |
| on z, high-chase pitchers only (2,521) | +0.016 | 0.038 | 0.41 |

Null. The one t above 2 is again the floor-side sum, and chase is a loose proxy for zone dependence. Called-strike share per pitcher would be the right interaction variable and is not on disk.

### 5.9 What the bounds mean for one leg (P8)

A mean shift of δ strikeouts moves P(K ≥ r) by about δ × P(K = r − 1). The mass just below the rung, from the ladders themselves:

| Leg class | Mass just below the rung | 95% upper bound per rating unit (0.088 strikeouts) | At the point estimate (0.011) |
|---|---:|---:|---:|
| F90 floors | ≤ 0.085 (the lower rung is listed for only 35 of 2,072, so this is all the mass below) | 0.75 point | 0.09 |
| F96 floors | ≤ 0.055 | 0.49 | 0.06 |
| N90 ceilings | 0.071 | 0.63 | 0.08 |
| N95 ceilings | 0.055 | 0.49 | 0.06 |
| Right-tail rungs | 0.101 | 0.89 | 0.11 |
| Mid-band rungs (35–65c) | 0.179 | 1.58 | 0.19 |

For a perfect persistent index the equivalent ceiling is 0.094 / 0.75 × 0.085 = 1.1 points per umpire SD on an F90 floor and 0.7 on an F96 floor. One rung of ladder distance is worth 4 to 14 points (CLA-170), so **switching pitcher or taking the safer rung always dominates any umpire consideration**.

**Sample needed.** The ladder-sum SE is 0.030 per season. To reach t ≥ 3.0 with 80% power the slope must be 0.114 / √seasons. An unpriced effect of 0.06 strikeouts (0.045 to 0.06 in `R`) needs four to six seasons; 0.04 needs eight to fourteen. The leg-level route needed about 35.

### 5.10 The other leg families the brief asks about

- **Tail-total and spread boosters.** No new test was possible: no 2026 close is on disk and the 2023–2025 close table has no umpire id. The standing evidence is CLA-170 (NO Over close + 6.5 hit 88.9%, 89.7% and 90.6% by umpire third; difference +1.8 points, SE 1.3) and CLA-216 (0 of 16 out-of-sample umpire vetoes passed; both tails moved the same way). The new variance result points the same direction: opposing starters' strikeout residuals share nothing, so the umpire is not a visible game-level factor even in the stat he acts on most directly. **Boosters keep their existing filters; the umpire is not one of them.**
- **Protected star floors.** No `*PROT` MLB strikeout series exists. On the nearest proxy (F96), the umpire ordering is absent.
- **Right-tail breakouts.** Null in every tier and below the ask in every rated tier.
- **Dabble 16-leg accuracy.** Section 5.7: no rule helps; the veto hurts.
- **Combo multiplier efficiency.** Not measurable. The ledger holds one placed MLB ticket (nine moneylines, no pre-bet asks; CLA-445). An umpire tag cannot enter an RFQ price.
- **Pre-bet and post-mortem auditing.** Keep the tag as a logged field. Do not add an umpire lint, block or miss reason: it would explain at most 0.3% of residual variance.

## 6. Why the catalog idea fails here

1. The effect is real in pitch data and tiny in outcomes: 0.04 to 0.08 strikeouts per umpire SD at best.
2. 90c+ legs sit where the probability mass is thin (5 to 9% just below the rung), so even an unpriced effect moves them by under a point.
3. In 2026, under the challenge system, the pre-2026 rating shows no relationship with strikeouts at all, and umpires' 2026 records do not persist against the market.
4. The mid already carries whatever is knowable; nothing shared is left between the two starters of a game.

## 7. Maya's red-team

| Attack | Finding |
|---|---|
| "The rating is stale, so the null says nothing" | Addressed for the first time: the in-season index is refreshed daily and is also null, with the wrong sign |
| "The in-season index is noisy early" | Restricting to umpires with ≥ 20 earlier starts makes the slope more negative (−0.38, t −1.77) |
| "You are bounding with one season; the interval includes the whole mechanism" | True, and stated in 5.1: one season excludes only the top of the range. The verdict rests on the leg-level ceiling (under a point even if fully unpriced), not on proving the effect is zero |
| "Ladder sums double-count rungs" | `R` is one number per start, and every SE clusters by date. Rung-level class tables also cluster by date; F90 has 2,072 legs in 2,037 starts |
| "The assignment may not have been public" | The replay assumes it was. That flatters the umpire, and it is still null |
| "The P1 floor cell at t 2.2 is a finding" | It is the sixth read of one season, one of about 270 cells, not a mean shift, unstable by month and negative out of sample. Registered as S936-2 only |
| "All-hit cells show huge z" | June P1 floors went 56 of 56; the clustered SE is degenerate there. The exact probability at a 91.6% mid is 0.0075, for one of 14 month cells |
| "The class deficit leaks into buckets" | NO-ceiling buckets are compared with the rest of the class in 5.6, not with the mid |
| "The walk-forward intercept is doing the work" | Yes on N90 and N95, which is why gains are reported against `q0` as well as against the mid |
| "The umpire × chase test could be mined" | One pre-chosen interaction per term, reported whole; labelled exploratory |
| "Earlier nulls cannot be re-run" | Correct for now: five source extracts are off the box (reported as archived by the Dec 29–30 offload; not verified here). This brief's inputs are copied into its own folder |

Not checked: the pitch-level catalog feature itself (borderline takes) on more than one day. No multi-season pitch-location table is on disk. The variance bound in 5.3 covers it anyway, because it limits any persistent umpire effect however measured.

## 8. Spec: what to run in 2027

### 8.1 Rule (unchanged, restated exactly)

```
MLB06_WEIGHT            = 0.0      # umpire never changes a probability
MLB06_MAY_VETO          = False
MLB06_MAY_PICK_RUNG     = False
MLB06_MAY_PICK_SIDE     = False    # Dabble side follows the higher mid
MLB06_MAY_SIZE          = False
leg_probability         = kalshi_mid          # for every MLB leg class
safer_rung_capped       -> switch pitcher     # never a tighter rung on the same pitcher
kalshi_yes_player_prop  -> *PROT only         # no MLB strikeout series qualifies today
dabble_slip_legs        = 16
```

### 8.2 Shadow-output schema

One JSON line per starter-start, written before first pitch and completed after settlement. Suggested path `research/shadow/mlb06_ump_ladder_2027.jsonl` (not created by this brief).

| Field | Type | Written | Meaning |
|---|---|---|---|
| `schema` | string | pre | `"mlb06_ladder_v1"` |
| `date`, `game_pk`, `pitcher_id` | string, int, int | pre | Keys |
| `hp_ump_id` | int or null | pre | Plate umpire from a pre-game source only |
| `hp_first_seen_utc`, `first_pitch_utc` | string | pre | Posting time is the field every earlier brief lacked |
| `assignment_public_prebet` | bool or null | pre | `hp_first_seen_utc < quote_ts_utc` |
| `ump_csae_z`, `ump_games_prior`, `ump_tier`, `ump_ext` | number, int, string, string | pre | Frozen rating as of the seed date, tier P/N/H/U0/U1, P1/H1 flag |
| `ump_seed_date` | string | pre | Seed state used for the rating |
| `ump_un`, `ump_uR`, `ump_idx18` | int, number, number | pre | In-season as-of sums and index (section 4) |
| `quote_ts_utc`, `n_rungs`, `rmin`, `rmax`, `max_width` | string, int, int, int, number | pre | Ladder snapshot |
| `rungs` | array of {`r`, `bid`, `ask`, `mid`} | pre | Every listed rung |
| `EK`, `V` | number | pre | Sum of mids; sum of mid × (1 − mid) |
| `k_actual`, `hits`, `R`, `Rlo`, `Rmid`, `Rhi`, `D` | numbers | post | Settlement fields |
| `weight` | number | pre | Always 0.0 |
| `action` | string | pre | Always `"LOG_ONLY"` |

Staleness checks before a row counts toward a test: `max_width ≤ 0.05`, quote within 60 minutes of first pitch, `assignment_public_prebet` true, at least 3 rungs listed.

### 8.3 Promotion criteria and pre-registered forward tests

2026 is spent. The tests below are fixed now and run **once**, on 2027 rows that pass the staleness checks.

| Id | Statistic | Promote to paper test if | Kill if |
|---|---|---|---|
| S936-1 (mean shift) | Date-clustered slope of `R` on `ump_csae_z` | t ≥ 3.0 and slope ≥ +0.04 | t < 1.0 after the full season |
| S936-2 (floor side) | (hit − mid) on F90 safest floors, P1 minus H1 | t ≥ 3.0, and the N90 step slope is not positive at t > 1 | gap < +1.5 points |
| S936-3 (in-season) | Slope of `R` on `ump_idx18`, umpires with ≥ 20 earlier starts | t ≥ 3.0, positive | slope ≤ 0 |

Further gates, all required: fees included in any value claim; the sealed holdout untouched; every tested version counted in the multiple-testing ledger; paper test on single contracts first; a `*PROT` MLB series must exist before any YES strikeout leg can reach a Kalshi ticket; Blaine's explicit approval before anything touches live code, a parlay or a Dabble slip.

**Multiple-testing ledger entry for this brief:** about 270 cells (24 in P1, 19 in P3 and P4, 24 walk-forward comparisons, 84 bucket cells, 78 band and month cells, 8 dispersion, 13 bucket-against-rest, 10 replays, 8 interaction). Family-wise bar |z| ≥ 3.7. Largest non-degenerate statistic 2.34. Cumulative for MLB-06 across nine briefs: well over 500 cells, none past the bar.

If all three are killed, retire MLB-06 on 2027-11-15 and mark the family dead in `research/dreamer/hypothesis_families.jsonl`. That file has no umpire or MLB-06 row today (grep this session); this brief did not edit it.

### 8.4 Pseudocode

```
for each start s on date d (ascending):
    rungs   = listed YES rungs with bid, ask at the last pre-game quote
    mid_r   = (bid_r + ask_r) / 2
    EK      = sum(mid_r);  V = sum(mid_r * (1 - mid_r))
    u       = plate umpire of s (pre-game source), or null
    un, uR  = count and sum of R over u's starts with date < d   # strictly earlier
    idx18   = uR / (un + 18) if u else null
    write shadow row with weight 0, action LOG_ONLY
after settlement:
    y_r     = 1 if strikeouts >= r else 0
    R       = sum(y_r - mid_r);  Rlo, Rmid, Rhi by mid band;  D = Rhi - Rlo
end of season:
    run S936-1, S936-2, S936-3 once, date-clustered; compare with section 8.3
```

A reference implementation is in `CLA-936_scripts/cla936_ump_ladder_wf.py` (pure standard library; not executed).

## 9. Reproduction

Folder `research/claude_architect/reports/CLA-936_scripts/`. `README.md` there holds every jq program verbatim.

| File | Pass |
|---|---|
| `l634_copy.jsonl` | Input copy (28,034 rungs) |
| `s936.jsonl`, `l936.jsonl` | Start-level and leg-level extracts with as-of sums |
| `res_p1_ladder_sum_z.json` | 5.1 |
| `res_p3_p4_asof_index_variance.json` | 5.2, 5.3 |
| `res_p2_wf_z.json`, `res_p2_wf_u18.json` | 5.4 |
| `res_p5_bucket_tables.json` | 5.5 |
| `res_p6_extreme_cells_bands.json`, `res_p6b_dispersion.json`, `res_p6c_bucket_vs_rest.json` | 5.6 |
| `res_p7_selection_replay.json` | 5.7 |
| `res_p9_interaction_chase.json` | 5.8 |
| `res_p8_adjacent_mass.json` | 5.9 |
| `cla936_ump_ladder_wf.py` | Reference port, **not executed** |

## 10. Open items

1. **Capture `hp_first_seen_utc` from opening day 2027.** Without it the unrated-game lead (floors +3.2 points against rated, t 2.1; ceilings −2.6) can never be tested, because "missing from the backfill" is not observable before a bet.
2. **Re-seed the rating at 2026-12-31** from 2026 pitch-level takes before the season. Those takes are not on disk; this needs a data pull, not a model.
3. **Keep each brief's inputs with it, or record where the offload put them.** Five umpire-family inputs left the box inside three days, and no report says where to restore them from.
4. The ladder-sum method and the same-game covariance bound are reusable on any ladder family (NHL shots, NBA threes, rebounds, assists) to decide in one pass whether a micro-stat is worth more briefs.
