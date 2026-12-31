# CLA-926 — Walk-forward validation: bench depth and continuity (pass 4)

*Claude Architect, Worker 7. December 30, 2026, 05:08–05:50 AM PT.*

Research only. No bets were placed, no RFQs were created or accepted, and no production code, daemon or database was touched. No SQLite file was opened. No game dated December 27, 2026 or later was read.

Catalog rows: NCAAB-02 (bench depth and continuity) and its NBA twin, from `research/discovery/niche_micro_stats_catalog.md`. Programs, out-of-fold rows and an unexecuted Python tag are in `research/claude_architect/reports/CLA-926_scripts/` (see its `README.md`).

Earlier passes on this topic: CLA-160 (walk-forward 1), CLA-250 (prototype), CLA-345 (leg rules), CLA-439 (post-mortem), CLA-531 (cross-sport), CLA-624 (live and sharp-market). This pass does not repeat them. It adds the one test none of them ran: a strict expanding walk-forward in which the Kalshi mid is the baseline and bench depth has to beat it out of sample.

---

## 0. Bottom line

**Verdict: reject for promotion. Keep one frozen shadow arm, with a kill date.**

1. **Bench depth is the first micro-stat in the pass-4 series that does not come back as a clean null against the mid — but it does not clear the bar either.**
   - On YES points and rebounds floors at mid 90c+ (345 out-of-fold legs, 11 test slates, Dec 10–25), a one-slope bench-share offset on the mid improved Brier by 4.8 to 7.1 ×10⁻⁴.
   - The date-level t is 1.79 (all players) and 2.22 (slope applied to 30+ minute players only). Clustered by team-game it is z 1.5.
   - The slope was negative in all 11 training folds.
   - The promotion bar is t ≥ 3.0 on forward data. This is discovery-window data and it is under the bar on its own terms.
2. **Three things argue the effect is weaker than it looks.**
   - It reverses below 90c: the same arms are *worse* than the mid by about 6 ×10⁻⁴ on the 857 legs at 80–90c. A minutes mechanism should not stop at 90c.
   - It does not extend to assists and threes: with all four stats pooled, the arm is null (+0.6 ×10⁻⁴, t 0.72 on 637 legs).
   - It is fading. The deep-bench star-floor flag went 17 of 25 on Dec 16–18, then 23 of 26 on Dec 21–25 (−3.0 pp against the mid), then 12 of 13 on placed Protected legs on Dec 26.
3. **Protected floors at 96c+ need no bench term.** Placed Protected YES floors at 96c+ went 78 of 78 across deep, middle and shallow benches (Dec 21–26). Tracker legs at mid 96c+ went 53 of 53. The existing 96c+ rule already removes the problem.
4. **Protected floors at 90–96c under-hit on deep *and* middle benches alike** (99 of 118 and 89 of 105), so bench depth does not explain the known 90–96c shortfall.
5. **NO ceilings: null.** 1,852 out-of-fold NO legs at mid 90c+; every arm within ±0.9 ×10⁻⁴ and |t| ≤ 1.6. NO ceilings stay banned on Kalshi player props in any case.
6. **Tail-total and spread boosters: null and thin.** 86 NBA games with both benches and a DraftKings close. Misses of 20+ points over or under the total do not vary with combined bench share (3/4/2 over and 2/2/2 under by tercile).
7. **Dabble 16-leg replay: no change.** Picking 16 distinct players per slate by the mid hit 161 of 171; by the bench arm, 162 of 171.
8. **Multiple testing.** About 95 cells were read in this pass. Among the 42 walk-forward cells, two were beyond t = +2 and four were beyond t = −2. That is what noise looks like.

**What changes for live tickets: nothing.** The mid remains the leg probability. `*PROT` YES legs at 96c+ remain the anchor class. The bench arm is logged in shadow with frozen coefficients (section 9) and read once against forward slates when Blaine opens the Dec 27+ results.

---

## 1. What was already known, and what this pass adds

| Pass | Finding carried in | Status after this pass |
|---|---|---|
| CLA-160 | NBA "flag A": YES points/rebounds floors at ask 90c+, 30+ minute players, team as-of competitive bench share ≥ 0.38, under-hit the mid | Reproduced exactly: 92 legs, 43 games, 79.3% against 91.4% (−12.1 ± 4.1) |
| CLA-250 | Flag-indicator walk-forward t = 1.79 on Dec 15–25; Dec 26 forward day graded | Continuous-share walk-forward added here (thresholds not needed); flag-indicator arm is the weakest of the three (t 0.94–1.41) |
| CLA-345 | Leg rules: shadow veto only | Unchanged |
| CLA-439 | Post-mortem: bench flag rescues no ticket that the 96c+ rule does not already rescue | Confirmed on 657 placed Protected floors by price band (section 6) |
| CLA-531 | No transferable analogue in NHL, NFL, NCAAF, MLB | Not re-run; nothing new on disk |
| CLA-624 | Live steam, news and quote age do not explain the flag | Not re-run |

New in pass 4:

- Mid-offset expanding walk-forward, per slate, three bench arms plus a recalibration control, for YES and NO legs separately (section 4).
- Per-date and leave-one-date-out sensitivity, team-game clustering, and a moved-leg check (section 4.3).
- A price-band reversal test (80–90c against 90c+) and a stat-family transfer test (assists, threes) (section 4.4).
- Time decay of the flag across four windows (section 5).
- Placed Protected floors by bench class and price band, including Dec 26, which is outside the discovery panel (section 6).
- Game-level tail-total and blowout test (section 7).
- A 16-distinct-player slate replay (section 8).
- Frozen coefficients, shadow schema, pre-registered forward test and kill rule (section 9).

---

## 2. Data, scope and constraints

| Item | Detail |
|---|---|
| NBA tracker panel | `CLA-624_scripts/j624.jsonl`: 12,818 graded Kalshi standard-series player legs, 17 slates, Dec 3–25, 2026. 12,154 remain after requiring quote width ≤ 5c and a bench value (points 3,185; rebounds 3,404; assists 2,376; threes 3,189) |
| Baseline probability | `ml`, the tracker's last pre-game mid. Width `wl`, ask `ask` |
| Bench state | `bshc`, team competitive-game bench share built by CLA-250 stage B from strictly earlier slates. `mm10`, player last-10 mean minutes |
| Placed legs | `CLA-794_scripts/u794.jsonl`: 657 graded placed `KXNBA*PROT` YES legs, Dec 21–26 (rebounds 247, points 140, threes 119, assists 116, PRA 34, blocks 1) |
| Game results | `CLA-624_scripts/ls624.jsonl`: final and quarter scores for 344 NBA games through Dec 25 |
| Sharp total | DraftKings closing total carried on `j624` rows (`tc`) |
| Holdout | Nothing dated Dec 27 or later was read. Dec 26 placed legs were already graded by CLA-250 and CLA-794 |

Scope notes:

- **Sports.** Bench depth exists as a lane only in NBA and NCAAB. This pass tested NBA. NCAAB was not re-tested: NCAAB legs are barred from live tickets, CLA-624 found continuity null on 7,931 real NCAAB total and spread legs, and no unsealed NCAAB data has arrived since. NFL, NHL, NCAAF and MLB have no bench-depth analogue that survived CLA-531.
- **Second season.** A 2025-26 extension was considered and not run. By CLA-911's inventory the 2025-26 folder (`data/nba_factors/summary_slim`) holds play-by-play only, with no box minutes and no odds, so competitive bench *minutes* share cannot be rebuilt from it without a stint reconstruction, and there is no mid to test against.
- **Tooling.** `python3 -c` was refused in this runner. Every number below comes from inline `jq`. The Python file in the scripts folder has **not been executed**.
- **Compute.** Nothing heavy was needed; the largest run was eleven folds of four two-parameter fits on about 1,400 rows. No Runpod or Agent37 job was submitted.

Standing rules respected in every recommendation: Protected Picks on every Kalshi parlay; `*PROT` on every YES player prop; no NCAAB legs on live tickets; no player NO ceilings on Kalshi; Dabble slips are exactly 16 legs; if a safer rung is capped, switch player rather than tighten the rung; stakes in dollars.

---

## 3. Feature definitions

All features use only games that finished before the slate date.

| Name | Definition |
|---|---|
| `bshc` | Team bench minutes divided by team minutes, summed over all of the team's *competitive* games this season on earlier slates. Competitive = final margin of 12 or fewer. Bench = players who did not start that game. A game counts only if it lists five starters and 195+ team minutes. Requires 3 competitive games (NBA); otherwise null. Definition read from `CLA-250_scripts/stage_a_team_game.jq` and `stage_b_asof.jq` |
| `mm10` | Player mean minutes over his last 10 games played; requires 5 |
| `deep` / `mid` / `shallow` | `bshc ≥ 0.38` / `0.32 ≤ bshc < 0.38` / `bshc < 0.32` (CLA-250 cuts, unchanged) |
| `star` | `mm10 ≥ 30` |
| Flag A | YES points or rebounds leg, ask ≥ 0.90, `star`, `deep` |
| `xB` | `(bshc − 0.35) / 0.04` — fixed centre and scale, no fitted constants |
| `xS` | `xB` if `mm10 ≥ 30`, else 0 |
| `xF` | 1 if `mm10 ≥ 30` and `bshc ≥ 0.38`, else 0 |

The centre and scale in `xB` are round numbers near the middle and spread of the panel (the mean team value is about 0.36). They only set the units of the slope.

---

## 4. Walk-forward against the mid

### 4.1 Design

- Slates are ordered by date. The first six (Dec 3–8) are training only. Each of the remaining eleven (Dec 10, 11, 12, 13, 16, 17, 18, 21, 22, 23, 25) is predicted by a model fitted on all earlier slates.
- Model: `logit(p) = logit(mid) + a + b·x`. Two parameters, Newton's method, ridge 1 on the slope. The mid is clipped to [0.01, 0.99].
- Arms: `R` (intercept only, a recalibration control), `B` (`x = xB`), `S` (`x = xS`), `F` (`x = xF`).
- Populations, fitted separately: YES points/rebounds legs with mid ≥ 0.80 (1,458 legs; 1,202 out of fold); YES all four stats (2,507; 2,048); NO all four stats (5,190; 4,195).
- Score: Brier(mid) − Brier(arm), in units of 10⁻⁴. Positive means the arm beat the mid. The t-statistic is paired by slate (mean of the eleven per-slate differences over its standard error).

**Independence warning (Maya).** The panel is the one CLA-160 used to find the flag. The stat family (points and rebounds), the 30-minute star cut and the 0.38 cut were all chosen on it. Arm `B` uses none of those thresholds but still inherits the choice of stat family. None of this is forward evidence.

### 4.2 Results — YES points and rebounds floors

| Class | Legs | Hit % | Mid % | Brier (mid) | R | B | S | F |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Mid ≥ 0.80 (all) | 1,202 | 86.8 | 87.1 | 0.1124 | −0.3 (t −2.03) | −2.2 (−0.62) | −3.2 (−0.97) | −1.8 (−0.97) |
| **Mid ≥ 0.90** | 345 | 92.8 | 92.3 | 0.0676 | −0.2 (−0.24) | **+7.1 (1.79)** | **+4.8 (2.22)** | +7.5 (1.41) |
| Mid ≥ 0.90, star | 207 | 90.3 | 92.2 | 0.0880 | −0.3 (0.47) | +10.0 (1.99) | +7.9 (2.15) | +11.3 (1.35) |
| Mid ≥ 0.90, deep bench | 110 | 86.4 | 92.3 | 0.1210 | −1.0 (−0.98) | +15.1 (1.58) | +16.8 (1.90) | +20.2 (1.21) |
| Flag A legs (ask ≥ 0.90) | 75 | 78.7 | 91.5 | 0.1848 | −2.2 (−1.04) | +27.1 (1.78) | +24.0 (1.41) | +33.3 (0.94) |

Cells are Brier improvement ×10⁻⁴ with the slate-paired t in brackets.

Fold slopes (per 0.04 of bench share, logit units), in slate order:

| Arm | Slopes over the 11 folds | Negative folds |
|---|---|---:|
| B | −0.168, −0.211, −0.236, −0.210, −0.206, −0.151, −0.141, −0.164, −0.140, −0.142, −0.117 | 11 of 11 |
| S | −0.252, −0.071, −0.137, −0.173, −0.209, −0.179, −0.155, −0.219, −0.155, −0.157, −0.131 | 11 of 11 |
| F | −0.090, +0.108, −0.031, −0.259, −0.292, −0.308, −0.342, −0.548, −0.428, −0.423, −0.403 | 10 of 11 |

Reading:

- Recalibrating the mid alone (`R`) earns nothing, as in every earlier brief.
- The two continuous arms beat the mid at 90c+ with a stable negative slope. A slope of −0.13 to −0.16 means a star on a team whose bench share is 0.04 above the centre is shaded by roughly 1 point of probability at a 92c mid.
- The shade is far smaller than the realised gap. On flag legs the arms predict 89.6–90.2% where the legs hit 78.7%. If the gap is real, the arms under-correct; if it is noise, they are fitting it cautiously. The data cannot yet tell these apart.
- Stable fold slopes are not evidence by themselves. Expanding folds share most of their training rows, and CLA-904 and CLA-916 both had 11-of-11 or 12-of-12 same-sign slopes that earned nothing forward.

### 4.3 Sensitivity at mid ≥ 0.90

Per-slate Brier improvement ×10⁻⁴:

| Slate | Legs | Hits | B | S | F |
|---|---:|---:|---:|---:|---:|
| Dec 10 | 37 | 37 | +2.3 | −5.3 | −2.4 |
| Dec 11 | 5 | 4 | +71.6 | +25.8 | −20.2 |
| Dec 12 | 34 | 31 | +37.1 | +18.7 | +2.5 |
| Dec 13 | 18 | 17 | +5.6 | +14.1 | +18.7 |
| Dec 16 | 40 | 37 | −7.6 | −4.7 | +2.5 |
| Dec 17 | 15 | 14 | +12.4 | +14.0 | +20.3 |
| Dec 18 | 58 | 52 | +7.2 | +12.6 | +25.3 |
| Dec 21 | 44 | 41 | +3.0 | −1.5 | −3.6 |
| Dec 22 | 13 | 13 | −4.4 | −2.9 | −1.2 |
| Dec 23 | 56 | 51 | +2.5 | −0.4 | +5.3 |
| Dec 25 | 25 | 23 | +5.6 | +7.9 | +14.6 |

- Leave-one-slate-out t for arm `S` ranges from 1.80 to 2.55; for arm `B`, from 1.38 to 1.96. No single slate creates the result, and no version reaches 3.0.
- The slate-paired t weights a 5-leg slate (Dec 11) the same as a 58-leg slate. Clustering the pooled difference by team-game instead (153 clusters) gives arm `S` a mean of +4.8 ×10⁻⁴ with **z = 1.5**. That is the more conservative reading and the one to carry.
- The gain is front-loaded. Arm `S` averages +10.7 over the first seven test slates and +0.8 over the last four (Dec 21–25).
- Moved legs point the right way. Where arm `S` cut the mid by 1 point or more: 44 legs, 35 hits (79.5%) against a 91.8% mid and a 90.0% arm. Where it raised the mid by 1 point or more: 36 legs, 34 hits (94.4%) against 92.2% and 93.6%.

### 4.4 Two tests the effect fails

**Price-band reversal.** Subtracting the 90c+ legs from the full population leaves 857 legs at 80–90c. On those, arm `B` is worse than the mid by 5.9 ×10⁻⁴ and arm `S` by 6.4 ×10⁻⁴. A deep bench that costs stars minutes should lower their floors at 85c as well as at 92c. It does not.

**Stat-family transfer.** Pooling all four stats (assists and threes added):

| Class | Legs | Hit % | Mid % | B | S |
|---|---:|---:|---:|---:|---:|
| Mid ≥ 0.90 | 637 | 92.3 | 92.5 | +0.6 (t 0.72) | −0.5 (−0.97) |
| Mid ≥ 0.90, star | 408 | 90.9 | 92.5 | +1.0 (1.10) | −1.3 (−1.05) |
| Mid ≥ 0.90, deep | 207 | 89.4 | 92.3 | +0.7 (−0.37) | −3.5 (−1.69) |
| Flag A legs | 75 | 78.7 | 91.5 | −0.4 (−0.10) | −11.1 (−2.06) |

Fold slopes shrink to −0.003 … −0.126 (`B`) and change sign three times (`S`). Star assists and threes floors at mid 90c+ show no bench pattern in the full panel either: deep 90.5% against 92.5 (63 legs), middle 93.4 against 92.9 (122), shallow 89.3 against 93.1 (56). A minutes loss would hit every counting stat.

### 4.5 Results — NO ceilings

| Class | Legs | Hit % | Mid % | Brier (mid) | R | B | S |
|---|---:|---:|---:|---:|---:|---:|---:|
| Mid ≥ 0.80 (all) | 4,195 | 88.5 | 88.8 | 0.0986 | −0.8 (t −2.33) | −0.4 (0.14) | −1.9 (−2.62) |
| Mid ≥ 0.90 | 1,852 | 93.7 | 93.5 | 0.0590 | −0.5 (−1.31) | −0.4 (−0.15) | −0.4 (−0.81) |
| Mid ≥ 0.90, star | 760 | 93.4 | 93.3 | 0.0610 | −0.2 (−0.64) | −0.1 (0.05) | 0.0 (−0.77) |
| Mid ≥ 0.90, deep | 690 | 94.3 | 93.6 | 0.0534 | −0.3 (−1.11) | −0.9 (−1.55) | −0.3 (−0.78) |

Null. The mirror of the star-floor lead (deep-bench stars' NO ceilings should over-hit) shows in the raw panel as +2.9 ± 1.1 pp (222 legs), but there is no dose response (middle benches −1.5, shallow +0.9) and nothing survives out of fold.

---

## 5. Bucket tables and time decay (full panel, Dec 3–25)

Residual is hit rate minus mid, in points, with a game-clustered standard error.

**YES points and rebounds floors, mid ≥ 0.90**

| Bench | Players | Legs | Games | Hit % | Mid % | Residual | Brier (mid) |
|---|---|---:|---:|---:|---:|---:|---:|
| Deep | all | 127 | 55 | 85.8 | 92.3 | −6.5 ± 2.7 | 0.1251 |
| Middle | all | 195 | 65 | 96.9 | 92.1 | +4.8 ± 1.2 | 0.0329 |
| Shallow | all | 87 | 34 | 93.1 | 92.5 | +0.6 ± 2.6 | 0.0642 |
| Deep | star | 62 | 38 | 77.4 | 92.5 | −15.1 ± 4.9 | 0.1956 |
| Middle | star | 126 | 55 | 96.8 | 92.0 | +4.9 ± 1.6 | 0.0335 |
| Shallow | star | 62 | 30 | 90.3 | 92.4 | −2.1 ± 3.5 | 0.0878 |
| Deep | under 30 min | 65 | 34 | 93.8 | 92.1 | +1.7 ± 2.6 | 0.0578 |
| Middle | under 30 min | 69 | 48 | 97.1 | 92.3 | +4.8 ± 2.0 | 0.0318 |
| Shallow | under 30 min | 25 | 17 | 100.0 | 92.8 | +7.2 ± 0.3 | 0.0055 |

The response is not monotonic in bench share: middle benches are the best cell, not shallow ones. That is another reason to distrust a linear minutes story.

**YES floors, all four stats, by price band**

| Bench | Mid 0.90–0.96: legs | Hit % | Mid % | Residual | Mid ≥ 0.96: legs | Hits |
|---|---:|---:|---:|---:|---:|---:|
| Deep | 234 | 88.9 | 92.2 | −3.3 ± 1.9 | 9 | 9 |
| Middle | 327 | 94.8 | 92.1 | +2.7 ± 1.4 | 27 | 27 |
| Shallow | 146 | 90.4 | 92.3 | −1.9 ± 2.8 | 17 | 17 |

**NO ceilings, mid ≥ 0.90, all four stats**

| Bench | Legs | Games | Hit % | Mid % | Residual |
|---|---:|---:|---:|---:|---:|
| Deep | 858 | 65 | 94.5 | 93.6 | +1.0 ± 0.7 |
| Middle | 1,033 | 77 | 92.5 | 93.4 | −0.8 ± 1.0 |
| Shallow | 393 | 37 | 95.4 | 93.3 | +2.1 ± 1.3 |

**Flag A through time** (tracker legs, ask ≥ 0.90)

| Window | Legs | Hits | Hit % | Mid % | Gap |
|---|---:|---:|---:|---:|---:|
| Dec 3–8 | 17 | 14 | 82.4 | 91.8 | −9.4 |
| Dec 10–13 | 24 | 19 | 79.2 | 90.4 | −11.2 |
| Dec 16–18 | 25 | 17 | 68.0 | 92.0 | −24.0 |
| Dec 21–25 | 26 | 23 | 88.5 | 91.5 | −3.0 |
| Dec 26 (placed Protected legs, section 6) | 13 | 12 | 92.3 | 93.5 | −1.2 |

Half of the whole-panel shortfall sits in three slates (Dec 16–18: 8 of 19 total misses). The last two windows, 39 legs, are within noise of the mid.

---

## 6. Placed Protected floors (Dec 21–26)

657 graded placed `KXNBA*PROT` YES legs were joined to the team's latest pre-game bench share. For Dec 26 the value is the one computed for the team's previous slate (172 legs). Player minutes joined for 564 legs.

| Bench | Ask ≥ 0.96 | Ask 0.90–0.96 | Ask < 0.90 |
|---|---|---|---|
| Deep | 38 of 38 (ask 97.4) | 99 of 118 = 83.9% (ask 92.1) | 126 of 153 = 82.4% (ask 84.0) |
| Middle | 29 of 29 (97.7) | 89 of 105 = 84.8% (92.6) | 84 of 106 = 79.2% (84.4) |
| Shallow | 11 of 11 (97.4) | 42 of 46 = 91.3% (92.3) | 42 of 51 = 82.4% (83.1) |

- **96c+ is 78 of 78 in every bench class.** No bench term is needed where the standing 96c+ rule already applies.
- The 90–96c shortfall is the same on deep and middle benches (−8.2 and −7.8 pp against ask). Shallow benches look fine, but that is 46 legs from 10 team-games.

Flag A on placed legs (points or rebounds, ask ≥ 0.90, 30+ minutes):

| Group | Legs | Team-games | Hits | Hit % | Mid est. % |
|---|---:|---:|---:|---:|---:|
| Deep bench (flag A) | 27 | 15 | 23 | 85.2 | 92.9 |
| Other benches, same players class | 62 | 29 | 57 | 91.9 | 92.5 |
| Flag A below 96c | 19 | 14 | 15 | 78.9 | 91.2 |
| Other benches below 96c | 48 | 26 | 43 | 89.6 | 91.4 |
| Flag A, Dec 26 only | 13 | 5 | 12 | 92.3 | 93.5 |
| Other benches, Dec 26 only | 8 | 5 | 8 | 100.0 | 92.6 |

The sign matches the tracker panel through Dec 25 (11 of 14) and is absent on Dec 26 (12 of 13), the only slate outside the discovery window. Twenty-seven legs cannot carry a verdict either way.

**Ticket arithmetic, if the gap were real.** A flagged leg booked at a 92c mid that truly hits 85% multiplies a ticket's true win probability by 0.92. The fix that removes it without any new rule is the one already in force: take the same player's floor at 96c+, or switch player.

---

## 7. Tail-total and spread boosters

86 NBA games (15 slates) had a bench share for both teams and a DraftKings closing total. `d` is final total minus the close.

| Combined bench share | Games | Mean `d` | SD `d` | Over by 20+ | Under by 20+ | Over by 15+ | Under by 15+ | Margin 20+ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Low third (mean 0.668) | 28 | −0.2 | 15.2 | 3 | 2 | 6 | 5 | 1 |
| Middle third (0.718) | 29 | +0.7 | 16.3 | 4 | 2 | 6 | 5 | 6 |
| High third (0.769) | 29 | +1.4 | 17.5 | 2 | 2 | 6 | 5 | 6 |
| Any deep team | 52 | +1.6 | 17.0 | 5 | 3 | 10 | 9 | 8 |
| No deep team | 34 | −0.8 | 15.3 | 4 | 3 | 8 | 6 | 5 |

- Tail-total frequency is flat in bench depth. A NO on an Over 20 points above the close hit 77 of 86 overall, with no bench split worth a rule.
- One post-hoc cell: blowouts of 20+ were rarer when both benches were thin (1 of 28 against 12 of 58, z about 2.1). It came from slicing and has no pre-stated mechanism. Tag only (`THIN_PAIR`), no rule.
- Only 86 of 344 games matched because the DraftKings join in the source panel missed several team codes. Rebuilding that join is the first step if anyone revisits totals.

---

## 8. Dabble 16-leg accuracy and combo efficiency

Slate replay on the 11 test slates: take the 16 highest-probability YES legs with distinct players (all four stats, mid ≥ 0.80).

| Ranking | Legs | Hits |
|---|---:|---:|
| By mid | 171 | 161 (94.2%) |
| By bench arm `S` | 171 | 162 (94.7%) |

Ten slates were identical; Dec 23 differed by one leg. Dec 11 offered only 11 distinct players. Bench depth does not change which 16 legs a slip would take.

Combo multiplier efficiency: no measurable effect. The arm moves a 92c leg by about one point, which is inside the half-spread of a Protected quote, and it changed one selection in 171.

---

## 9. Implementable output

### 9.1 Frozen shadow arm S926-1

Coefficients are those of the last fold (trained on Dec 3–23, 1,382 legs). They must not be refitted before the forward test is read.

```
x      = (bshc - 0.35) / 0.04   if mm10 >= 30 else 0
p_s926 = sigmoid( logit(clip(mid, 0.01, 0.99)) - 0.02517 - 0.13084 * x )
```

Comparison arms kept alongside it: `B` (a = 0.00883, b = −0.11709, all players) and `F` (a = 0.03083, b = −0.40250 on the flag indicator).

Applies to: NBA YES points and rebounds legs (standard or `*PROT` series) with last mid ≥ 0.90 and quote width ≤ 5c. Output is a log line. It never changes a booked probability, a ticket, or a price.

### 9.2 Pseudocode

```
for team in slate_teams:
    games = this season's games on earlier slates with final margin <= 12,
            five listed starters and team minutes >= 195
    bshc[team] = bench_minutes(games) / total_minutes(games) if len(games) >= 3 else None

for leg in candidate_legs:
    if leg.sport != "NBA" or leg.side != "yes" or leg.stat not in {"pts", "reb"}: continue
    if leg.mid < 0.90 or leg.width > 0.05 or bshc[leg.team] is None: continue
    mm10 = mean minutes of leg.player over last 10 games played (None under 5 games -> skip)
    x = (bshc[leg.team] - 0.35) / 0.04 if mm10 >= 30 else 0
    p = sigmoid(logit(leg.mid) - 0.02517 - 0.13084 * x)
    tag = "FLAG_A" if (mm10 >= 30 and bshc[leg.team] >= 0.38) else None
    write_shadow_row(leg, bshc, mm10, x, p, tag)        # log only
```

A Python version with a self-test is in `CLA-926_scripts/cla926_bench_shadow.py`. It has not been executed.

### 9.3 Shadow-output schema

One JSON line per leg, appended before tip; `y` is filled after settlement.

| Field | Type | Meaning |
|---|---|---|
| `ts_utc` | string | Time the row was written (must precede tip) |
| `slate` | string | Pacific slate date |
| `leg` | string | Kalshi ticker plus `:yes` |
| `team`, `player_id` | string | Team code and player id |
| `stat`, `k` | string, number | `pts` or `reb`, and the strike |
| `mid`, `ask`, `width` | number | Quote at log time |
| `bshc`, `n_comp` | number | Bench share and competitive games behind it |
| `mm10` | number | Last-10 mean minutes |
| `x`, `p_s926`, `p_b`, `p_f` | number | Feature and the three frozen-arm probabilities |
| `tag` | string or null | `FLAG_A`, `THIN_PAIR`, or null |
| `placed` | boolean | Whether the leg was on a live ticket |
| `y` | 0, 1 or null | Result |
| `ver` | string | `s926-1` |

### 9.4 Pre-registered forward test and promotion criteria

Read once, on slates from Dec 27, 2026 onward, after Blaine opens those results.

Promote to a discussion with Blaine only if all of these hold:

1. At least 20 forward slates and at least 400 qualifying legs (mid ≥ 0.90), of which at least 150 carry `FLAG_A`.
2. Arm `S926-1` beats the mid with slate-paired t ≥ 3.0 **and** team-game-clustered z ≥ 2.5.
3. The arm is not worse than the mid on forward legs at 80–90c (the reversal in section 4.4 must be gone).
4. `FLAG_A` legs under-hit the mid by 5 points or more.
5. Paper-tested on single contracts first; every arm and class counted in the multiple-testing ledger.

Kill rule: after 20 forward slates, retire the arm and the flag if t < 1.0 or if `FLAG_A` legs hit within 3 points of the mid. Sunset regardless on February 28, 2027.

Power. Arm `S` showed +7.1 ×10⁻⁴ per slate with a per-slate SD of 10.6 ×10⁻⁴. If that effect is real and undiminished, t = 3.0 needs about 20 slates. If the true effect is half the observed one, which is the usual fate of a selected result, it needs about 80. On the team-game clustering it needs about 600 clusters, roughly 44 slates.

### 9.5 Pre-bet and post-mortem auditing

- **Pre-bet:** list `FLAG_A` legs on the audit sheet as information. The action available under current rules, and the only one supported by evidence, is to prefer the 96c+ Protected rung for that player or switch player. Do not drop a leg on the flag alone.
- **Post-mortem:** tag each missed points or rebounds floor with `bshc`, `mm10` and the player's minutes against `mm10`. Count a miss as bench-related only if minutes fell 4 or more below `mm10` in a game decided by under 15 points. This separates the bench mechanism from ordinary blowout benching, which CLA-624 found is the same on deep and shallow benches.

---

## 10. Multiple-testing ledger and verdicts

Cells read in this pass: 42 non-empty walk-forward cells (9 arms × 5 classes, less 3 empty), 27 bucket cells, 15 placed-leg cells, 8 totals cells, 2 slip-replay cells, plus the decay table. About 95 in all. None promoted. The ledger file is `CLA-926_scripts/multiple_testing_ledger.jsonl`.

Among the 42 walk-forward cells, those beyond |t| = 2: two positive (arm `S` at mid ≥ 0.90, t 2.22 and 2.15) and four negative (−2.03, −2.06, −2.33, −2.62). Chance alone would give about two.

| Target | Evidence | Verdict |
|---|---|---|
| 90%+ YES legs (points, rebounds) | Arm beats mid, t 1.79–2.22, z 1.5 clustered; reverses at 80–90c; fading | **Reject for promotion; shadow S926-1** |
| 90%+ YES legs (assists, threes) | Null | Reject |
| Protected floors 96c+ | 78 of 78 placed, 53 of 53 tracker, all bench classes | No bench term needed |
| Protected floors 90–96c | Deep and middle benches equally short | Reject; existing 96c+ rule covers it |
| NO ceilings | Null on 1,852 legs | Reject |
| Tail-total boosters | Flat across bench terciles, 86 games | Reject (underpowered) |
| Spread boosters | One post-hoc cell, z 2.1 | Tag only |
| Dabble 16-leg | 161 against 162 of 171 | No change |
| Combo multiplier efficiency | One selection in 171 changed | No change |
| Pre-bet and post-mortem audit | Flag as information; minutes-based miss tag | Adopt in shadow logging only |

---

## 11. Limitations

- All tracker evidence is from the discovery panel. The only out-of-panel slate (Dec 26, 13 flagged legs) shows no gap.
- `bshc` and `mm10` were taken from CLA-250's stage B as stored on `j624`. The stage programs are on disk and filter on `slate < current slate`, but the stage B output rows are gone, so the values were not rebuilt and re-compared here.
- The Dec 26 placed legs use a bench share one slate stale.
- Player minutes on placed legs were matched by team plus first initial and surname; 93 of 657 did not match and are excluded from the flag rows.
- The totals test covers a quarter of the games.
- NCAAB and the 2025-26 season were not tested in this pass, for the reasons in section 2.
- The Python prototype is unexecuted.

**Recommendation on further passes.** Do not queue a pass 5 on this panel; six briefs on this topic have now read it. The next useful action is the single forward read in section 9.4.
