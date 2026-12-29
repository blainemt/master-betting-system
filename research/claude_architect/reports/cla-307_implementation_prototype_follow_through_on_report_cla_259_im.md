# CLA-307: Follow-through on CLA-259 — velocity decline (MLB-05): the 85c+ test, a gate monitor and a consumer leg view

Claude Architect, Worker 3. Written 2026-12-27. Research and prototype only: no production code, database, bet, RFQ, daemon or git action was touched. Everything written is this report and the folder `research/claude_architect/reports/CLA-307_scripts/`. No result from December 27, 2026 or later was opened; the newest game used is 2026-09-27.

## Summary

- **Nothing changes on any ticket.** MLB is out of season, we have never placed a strikeout leg, and no test here reaches the forward t of 3.0 that promotion needs. Stakes at every stage of this work: $0.
- **CLA-259 closed the floor question too early.** It tested floors with an on/off flag (about 600 flagged legs) and only at 90c and above. Using the size of the velocity change instead, and the 85c+ zone we are now asked to work in, floors do move with velocity.
- **Outcomes, 2023–2025, no prices involved.** Strikeout floors that an as-of baseline rated 85% or better hit 90.4% for starters down 0.5 mph or more and 92.4% for steady starters (3,257 and 11,600 legs). After the baseline, which is nearly the same for both, the gap is 1.8 points (z −2.8). 2026 repeats it (2.7 points, z −2.2).
- **Real 2026 Kalshi quotes at 85c or more.** YES floors on starters down 0.5 mph or more hit 86.6% against a 90.4c ask (531 legs). All other floors with a reading hit 89.8% against 90.3c. The difference is 3.3 points (z −1.9).
- **The forward test falls short.** A tilt whose size was fitted on 2023–2025 outcomes, and so never saw a 2026 price, lowers Brier on the 9,889 quotes priced 85c+ on either side from 0.08750 to 0.08736 (pitcher-clustered z −2.2). That is the right sign in both halves of the season and on both sides. It is not 3.0.
- **Verdict.** No veto, no probability change. The floor question moves from "closed" to "open, in shadow" under a new gate (P6, section 7). On the 2026 effect size, one more season is unlikely to settle it; two might.
- **NO ceilings stay off the menu.** NO strikeout ceilings at 85c+ hit 1.7 points under their ask as a class (7,721 legs, z −3.8) and 3.3 points under on starters whose velocity is up. This supports the standing rule against player NO ceilings.
- **What was built and what ran.** Two new `jq` stages ran on the 2026 replay feed and on a synthetic fixture: a gate monitor that scores every 2027 gate from graded shadow rows, and a flat per-leg view for the parlay builder, the Dabble builder and the pre-bet audit. Their Python port and its tests were written and **never executed** (this runner refuses `python3`). CLA-259's unexecuted Python port was desk-checked against the `jq` that did run: no confirmed defect, five hardening fixes saved as a v2 copy.

Standing rules are untouched: Protected Picks stay on, `*PROT` stays on every YES player prop, Dabble slips stay at exactly 16 legs, and a capped ceiling rung means a different player, not a tighter rung.

Labels: **[V]** computed in this session from files on disk; **[F]** taken from CLA-259's stored results; **[H]** my reading or assumption.

---

## 1. What CLA-259 left open and what was done here

| Left open by CLA-259 | Done here | Result |
|---|---|---|
| Floors tested only by flag and only at 90c+ ("G4: kill") | Continuous change, 85c+ zone, outcomes and real quotes (sections 3.2 to 3.5) | Floor effect present; forward test z −2.2; reopened in shadow |
| The 0.25 tilt was chosen on the same 2026 legs it was scored on | Coefficient fitted on 2023–2025 outcomes only, then scored on 2026 quotes (3.5) | 0.16 log-odds per mph; beats the mid on all legs (z −3.4) |
| Gates P0 to P5 defined, no scorer | Stage E gate monitor, run on the replay and a fixture (section 5) | Reproduces the report numbers; statuses tested |
| Shadow rows nest legs under a starter; consumers must unpack them | Stage F leg view, one row per leg (sections 5 and 6) | Ran; 33,586 replay legs |
| Python port never run | Desk check against the `jq` and fixtures (section 9) | 0 confirmed defects, 5 hardening fixes; still unexecuted |
| Dabble use stated as a slope only | Direction picks on the main line (3.6) | 55.3% on 1,285 picks where the mid says 50.1% |
| "No velocity reading" note rested on 99 legs | Split by reason over four seasons (3.7) | Large against a career baseline, mostly priced by the market |

---

## 2. Data and method

All inputs are CLA-259's extracts, read with `jq` [F for their construction]:

| File (under `CLA-259_scripts/`) | Rows | Use |
|---|---|---|
| `ev.jsonl` | 19,174 starts, 2023–2026 | As-of velocity features joined to outcomes and as-of priors |
| `legs259.jsonl` | 28,034 real 2026 Kalshi strikeout quotes | Bid and ask a median 15 minutes before first pitch, all 5c wide or less [V: widest 0.05] |
| `shadow_mlb05_2026_replay.jsonl` | 4,423 starter rows, 33,586 legs | Input to the two new stages |

Definitions used throughout:

- **Velocity change (`d_l3`).** CLA-259's feature, unchanged: mean fastball velocity over the last three starts minus the mean over starts 4 to 11 back, minus the league drift. Only starts before the game date enter.
- **Decliner, steady, gainer.** `d_l3` at or below −0.5 mph, between, at or above +0.5 mph. The 0.5 cut was fixed before any table here was run (it is the "normal range" bound CLA-259 already used). About 18% of readings fall on each side.
- **85c+ zone.** A YES leg whose ask is 85c or more (a floor), or a NO leg whose ask, one minus the YES bid, is 85c or more (a ceiling).
- **As-of baseline.** Poisson with mean equal to the starter's as-of strikeout rate times as-of batters faced [F]. It is crude and over-rates floors for everyone by about one point, so cells are compared with each other, not with zero.
- **Tilt.** `p = sigmoid(log_odds(mid) + b × clamp(d_l3, −2, +2))` on the YES probability.
- **Standard errors** are clustered by date or by pitcher as stated. A z on a Brier difference is the mean difference over its clustered standard error.

The runner refused `python3` again, so every number comes from single-line `jq` programs. Their bodies are saved in the scripts folder.

---

## 3. Results

### 3.1 How 85c+ strikeout legs settle, before any velocity split [V]

| Class | Legs | Hit | Ask | Mid | Hit minus ask (SE, pitcher) | Hit minus mid |
|---|---|---|---|---|---|---|
| YES floor, ask 85c+ | 3,566 | 89.15% | 90.29c | 89.19c | −1.14 (0.55) | −0.05 |
| — ask 85–90c | 1,494 | 85.01% | 87.05c | 86.07c | −2.04 (0.95) | −1.06 |
| — ask 90–95c | 1,676 | 91.71% | 91.91c | 90.85c | −0.21 (0.67) | +0.86 |
| — ask 95c+ | 396 | 93.94% | 95.62c | 93.99c | −1.68 (1.19) | −0.05 |
| NO ceiling, NO ask 85c+ | 7,721 | 90.49% | 92.21c | 91.25c | −1.72 (0.45) | −0.76 |
| — NO ask 85–90c | 2,169 | 86.26% | 87.16c | 86.35c | −0.90 (0.75) | −0.09 |
| — NO ask 90–95c | 2,916 | 90.29% | 92.19c | 91.31c | −1.90 (0.57) | −1.01 |
| — NO ask 95c+ | 2,636 | 94.20% | 96.38c | 95.22c | −2.19 (0.49) | −1.03 |

Floors settle at the mid; buying at the ask costs the half-spread, about one point. NO ceilings settle under even the mid in the two upper bands. Neither class offers an edge at the quoted price.

### 3.2 The same legs split by velocity change [V]

YES floors, ask 85c or more:

| Starter | Legs | Pitcher-games | Hit | Ask | Mid | Hit minus ask (SE) | Hit minus mid |
|---|---|---|---|---|---|---|---|
| Decliner (−0.5 mph or more) | 531 | 454 | 86.63% | 90.43c | 89.36c | **−3.80 (1.63)** | −2.73 |
| Steady | 2,126 | 1,809 | 89.37% | 90.25c | 89.19c | −0.88 (0.68) | +0.18 |
| Gainer (+0.5 mph or more) | 553 | 462 | 91.32% | 90.43c | 89.26c | +0.89 (1.23) | +2.06 |
| No reading | 356 | 326 | 88.20% | 90.06c | 88.90c | −1.86 (1.80) | −0.70 |

Decliners against steady and gainers together (2,679 legs, −0.52): **−3.29 points, z −1.9**. Decliners against gainers alone: −4.7 points, z −2.3.

By band the decliner cell is uneven: 85–90c, 80.1% against 87.2c on 226 legs (−7.2, SE 2.6); 90–95c, 92.0% against 92.0c on 238 legs (0.0, SE 1.7); 95c+, 89.6% against 95.6c on 67 legs (−6.1, SE 3.7). Single bands cannot carry a rule.

NO ceilings, NO ask 85c or more:

| Starter | Legs | Pitcher-games | NO hit | NO ask | Hit minus ask (SE) |
|---|---|---|---|---|---|
| Gainer | 1,193 | 622 | 88.94% | 92.19c | **−3.26 (1.12)** |
| Steady | 4,336 | 2,318 | 90.54% | 92.09c | −1.54 (0.56) |
| Decliner | 1,150 | 617 | 92.52% | 92.36c | +0.16 (1.06) |
| No reading | 1,042 | 596 | 89.83% | 92.55c | −2.73 (1.09) |

Gainers against the rest: −2.07 points, z −1.7. A decline lifts NO ceilings only to their ask; it never makes one worth adding.

With CLA-259's stricter flags the cells are too small to read: 129 flagged-down floors (−2.0, SE 3.2) and 219 flagged-up ceilings (−5.0, SE 3.2).

### 3.3 Floors in outcomes, 2023–2025: the part that owes nothing to 2026 prices [V]

Every start with a reading, rungs 2 to 6, kept where the as-of baseline is 85% or more. "Residual" is hit rate minus baseline; SEs are date-clustered.

| Period | Starter | Legs | Hit | Baseline | Residual (SE) | Against steady |
|---|---|---|---|---|---|---|
| 2023–2025 | Decliner | 3,257 | 90.42% | 93.13% | −2.71 (0.58) | **−1.84 (z −2.8)** |
| | Steady | 11,600 | 92.44% | 93.31% | −0.87 (0.30) | |
| | Gainer | 3,233 | 93.04% | 93.16% | −0.12 (0.52) | +0.75 (z 1.2) |
| 2026 | Decliner | 1,134 | 88.98% | 93.06% | −4.08 (1.14) | −2.72 (z −2.2) |
| | Steady | 4,182 | 91.80% | 93.16% | −1.36 (0.49) | |
| | Gainer | 1,119 | 95.17% | 93.10% | +2.08 (0.72) | +3.44 (z 3.9) |
| All four | Decliner | 4,391 | 90.05% | 93.11% | −3.06 (0.52) | −2.06 (z −3.6) |

The same gap appears on 2+ floors alone (four seasons: 92.3% against 94.4% for steady, −2.02, z −3.5), on 3+ floors (−2.33, z −2.6), and in each baseline band (85–90%: −2.5; 90–95%: −2.9; 95%+: −1.1).

As a slope on the same rows, 2023–2025: +0.176 log-odds per mph for floors (z 3.1 by date, 2.9 by pitcher; 18,090 legs), +0.144 mid-ladder (z 4.6) and +0.197 in the right tail (z 3.7). Pooled over all rungs: **+0.160 (z 4.9)**. This pooled figure is the coefficient frozen for section 3.5.

Caution [H]: the baseline is a slow career rate. A gap against it shows that velocity moves floors, not that the market misses it. Section 3.5 tests the market.

### 3.4 Slopes on real 2026 quotes, with a placebo [V]

Fit: `log_odds(hit) = log_odds(mid) + a + b × d_l3`.

| Legs | n | Pitchers | b per mph | z by date | z by pitcher |
|---|---|---|---|---|---|
| All with a reading [F] | 24,339 | 219 | +0.263 | 4.9 | 4.9 |
| Neither side at 85c+ | 14,450 | 219 | +0.270 | 5.0 | 4.8 |
| **85c+ zone, both sides** | 9,889 | 218 | **+0.237** | **3.2** | **3.1** |
| — YES floors, ask 85c+ | 3,210 | 213 | +0.265 | 2.3 | 2.3 |
| — NO ceilings, NO ask 85c+ | 6,679 | 217 | +0.214 | 2.6 | 2.3 |
| — YES floors, ask 90c+ [F] | 1,867 | 203 | +0.236 | 1.5 | 1.6 |
| Placebo in the 85c+ zone (another same-day starter's change) | 9,889 | | +0.044 | 0.5 | 0.6 |

The under-reaction of the mid is as large at 85c+ as in the middle of the ladder. CLA-259 could not see it at 90c+ because 1,867 legs are too few.

Decline or gain? Fitted one side at a time, the 85c+ slope is 0.42 per mph on declines (z 3.0) and 0.27 on gains (z 2.2). In outcomes the asymmetry is sharper: strikeouts per start fall 0.33 per mph of decline (z 4.8, four seasons) and rise only 0.06 per mph of gain (z 0.9). Section 3.5 tests whether a decline-only tilt forecasts better. It does not.

### 3.5 Forward tests against the mid [V]

**Test A: coefficient frozen on 2023–2025 outcomes, scored on 2026 quotes.** `b` = 0.160, change capped at ±2 mph. Nothing about 2026 prices or outcomes entered the coefficient.

| Legs | n | Brier, mid | Brier change | z by pitcher | z by date | Log-loss z |
|---|---|---|---|---|---|---|
| All with a reading | 24,339 | 0.16088 | −0.00056 | −3.4 | −3.5 | −3.4 |
| Neither side at 85c+ | 14,450 | 0.21110 | −0.00085 | −3.4 | −3.6 | −3.4 |
| **85c+ zone** | 9,889 | 0.08750 | **−0.00013** | **−2.2** | −2.2 | −2.1 |
| — before July 1 / July 1 on | | | −0.00009 / −0.00018 | | | |
| — YES floors, ask 85c+ | 3,210 | 0.09455 | −0.00017 | −1.5 | −1.5 | −1.7 |
| — NO ceilings, NO ask 85c+ | 6,679 | 0.08411 | −0.00012 | −1.6 | −1.9 | −1.5 |
| YES floors, ask 90c+ | 1,867 | 0.07236 | −0.00004 | −0.4 | −0.4 | −1.0 |
| NO ceilings, NO ask 90c+ | 4,785 | 0.07135 | −0.00006 | −1.0 | −1.1 | −0.9 |

Calibration of the frozen tilt on YES floors at 85c+:

| Starter | Legs | Hit | Mid | Frozen tilt |
|---|---|---|---|---|
| Decliner | 531 | 86.63% | 89.36% | 88.05% |
| Steady | 2,126 | 89.37% | 89.19% | 89.19% |
| Gainer | 553 | 91.32% | 89.26% | 90.45% |

The tilt moves the right way and covers about half of each gap. It is under-sized for 2026, which is what a coefficient from calmer seasons should be.

**Other frozen forms, same test** (each counted in the ledger, section 10):

| Form | All legs: change (z) | 85c+ zone: change (z) | Reading |
|---|---|---|---|
| Flat 0.160 (above) | −0.00056 (−3.4) | −0.00013 (−2.2) | Kept as the forward-honest variant |
| Rate multiplier exp(0.0385 × change) [CLA-259 test 1] | −0.00052 (−3.3) | −0.00013 (−1.9) | Same information, no better |
| Decline-only, 0.284 | −0.00044 (−2.3) | −0.00008 (−1.0) | **Rejected**: gains carry information too |
| Band-matched (0.176 / 0.144 / 0.197) | −0.00053 (−3.5) | −0.00014 (−2.0) | No gain over flat |
| CLA-259's 0.25 (fitted on these legs; in-sample) | −0.00067 (−2.6) | −0.00015 (−1.6) | Larger mean gain, noisier |

**Test B: monthly expanding fit inside 2026** (fit on all earlier months, score the next; `b` by fold 0.17, 0.24, 0.25, 0.25, 0.29):

| Legs, May to September | n | Brier, mid | Brier, walk-forward | z by date | z by pitcher |
|---|---|---|---|---|---|
| 85c+ zone | 8,786 | 0.08928 | 0.08911 | −1.8 | −1.7 |
| YES floors, ask 85c+ | 2,942 | 0.09561 | 0.09540 | −1.3 | −1.2 |
| NO ceilings, NO ask 85c+ | 5,844 | 0.08609 | 0.08594 | −1.5 | −1.3 |
| YES floors on decliners | 468 | hit 85.9%, mid 89.5%, walk-forward 87.7% | | | |

Fitting the coefficient on earlier 85c+ legs alone is worse (z −1.1): the zone is too thin to learn its own slope within a season.

**Reading.** Five views agree in sign: outcomes in three earlier seasons, the slope on 2026 quotes, the placebo, the frozen coefficient and the monthly walk-forward. The only two that are forecasts against prices give z −2.2 and about −1.8. The bar is 3.0. Nothing is promoted.

### 3.6 Dabble: direction picks on the main strikeout line [V]

For each of 3,674 pitcher-games with a reading, the rung priced closest to 50c (between 35c and 65c).

| Velocity change | Pitcher-games | Over hit | Mid | Over hit minus mid (SE, pitcher) |
|---|---|---|---|---|
| −1.0 mph or more | 146 | 38.4% | 49.6c | −11.2 (3.9) |
| −1.0 to −0.5 | 495 | 44.4% | 49.6c | −5.2 (2.3) |
| Steady | 2,389 | 50.2% | 49.7c | +0.5 (1.0) |
| +0.5 to +1.0 | 491 | 52.8% | 49.9c | +2.9 (2.3) |
| +1.0 mph or more | 153 | 56.2% | 49.9c | +6.3 (3.2) |

Taking the under for decliners and the over for gainers: **1,285 picks, 55.3% hit where the mid implies 50.1%** (+5.1 points, SE 1.4, z 3.6); first half 57.0% on 675, second half 53.3% on 610. Unders alone hit 56.9% (641); overs 53.6% (644).

This is CLA-259's slope restated where a Dabble pick sits; it uses the same legs and is not new evidence. It also has no Dabble prices behind it. A 55% pick is still the weakest kind of leg for a 16-leg slip, so the use is ranking among strikeout picks already wanted, never adding one.

### 3.7 Starters with no velocity reading [V]

2+ strikeout floors rated 90% or better by the as-of baseline, four seasons:

| Starter | Legs | Hit | Baseline | Residual (SE) | Starts under 10 outs |
|---|---|---|---|---|---|
| Has a reading | 13,690 | 94.82% | 95.78% | −0.96 (0.19) | 6.4% |
| Fewer than three baseline starts (early career) | 790 | 90.00% | 94.91% | −4.91 (1.06) | 11.2% |
| No recent start, 60+ days since the last (season debut, return) | 691 | 89.58% | 95.23% | −5.65 (1.29) | 22.9% |
| No recent reading, under 60 days (short previous outings) | 607 | 86.16% | 94.60% | −8.43 (1.44) | 39.2% |
| No prior start in the window (placeholder prior) | 722 | 77.98% | 95.65% | −17.67 (1.96) | 36.6% |

Unlike a velocity decline, the last three rows are workload cases: batters faced run 2.8 to 5.7 below the prior.

The market prices most of it. Real 2026 YES legs at 85c+ on no-reading starters hit 85.6% against a 90.2c ask and an 89.1c mid (188 legs; −3.4 against the mid, SE 2.7). The audit note stays as CLA-259 wrote it: rate these floors off the mid, never off a model.

### 3.8 Why the flag test missed the floor effect

CLA-259's gate G4 compared flagged decliners (1.0 mph and two standard errors down; 597 floor legs) with all unflagged starters. Two things hid the effect. The unflagged group contained the 0.5 to 1.0 mph decliners, which is where most of the shortfall is (2+ floors: −2.9 points against baseline on 1,697 legs, against −1.2 for starters down less than 0.5 mph). And the flagged cell is small: the 1.0 to 1.5 mph band, where most flagged starters sit, came out at +2.0 points in 2026 on 111 legs. The flag thresholds were set before any data was read, which was right, and they were too strict for this effect.

---

## 4. Decisions by leg class

| Leg class | Evidence here | Decision |
|---|---|---|
| Protected star floors (YES 2+/3+ strikeouts, `*PROT`) | Decliners: 86.6% against a 90.4c ask on 531 legs; 3.3 points worse than other floors (z −1.9). Outcomes 2023–2025: 1.8 points worse (z −2.8). Frozen tilt at 85c+: z −2.2 | **No veto, no probability change.** New shadow watch code and gate P6. If promoted, the leg is swapped for a different player's leg |
| NO ceilings | Class: 1.7 points under ask at 85c+ (z −3.8). Gainers: 3.3 under | **Never add one.** Supports the standing rule against player NO ceilings |
| Right-tail breakouts | Not re-tested. Tail slope in 2023–2025 outcomes +0.197 per mph (z 3.7) | Shadow only, as in CLA-259 |
| Tail-total and spread boosters | Not applicable; no new evidence | No use |
| Dabble 16-leg accuracy | Main-line direction picks 55.3% against 50.1% implied (same legs as CLA-259's slope) | Shadow rank input for strikeout picks under gate P1. Slip stays at exactly 16 legs |
| Combo multiplier efficiency | A swap replaces one 85c+ leg with another | No change |
| Pre-bet audit | Leg view gives one row per leg with watch codes and a plain note | Ship as shadow |
| Post-mortem | Gate monitor produces one status file per run | Ship as shadow |

In dollars: every stage is $0. For scale only, a 90.4c YES contract that hits 86.6% of the time loses about 3.8c per contract before fees, against about 0.5c for the other floors.

---

## 5. Prototype: two new stages

They sit after CLA-259's stages A to D and read its graded shadow rows unchanged.

```
Stage A–D  (CLA-259)  pitch or start rows -> features -> shadow rows -> graded shadow rows
Stage E    (new)      params + graded shadow rows -> one gate-status object      stage_e_gate_monitor.jq
Stage F    (new)      params + shadow rows        -> one row per leg             stage_f_legview.jq
```

A parameters row (`{"params": {...}}`) travels at the head of the input stream, so thresholds and coefficients are data, not code. `gate_params_2027.json` holds the values frozen for 2027.

**Stage E, gate monitor.**

```
keep starter rows with capture_ok true            (replay mode also keeps capture_ok null)
legs    = graded Kalshi strikeout legs with a p_base
Y       = YES quotes with a reading, bid, ask and width <= 5c
          pm = clip(p_base);  pt[v] = sigmoid(log_odds(pm) + b_v * clamp(d_l3, -cap, +cap))   for each variant v
          half = 1 if month < July else 2
P1      = Y with pm in [0.10, 0.90]:  Brier(pt) - Brier(pm), pitcher-clustered z, by half; refit slope and its lower 95% bound
P2      = NO_CEILING legs: (hit - NO ask) for CEILING_RISK tagged against untagged
P3      = FLOOR_RISK legs at width <= 5c: hit - ask
P6      = Y with yes_ask >= 0.85 or 1 - yes_bid >= 0.85:  as P1, plus YES-floor and NO-ceiling halves,
          plus the cells of section 3.2 (decliner floors against the rest; gainer ceilings against the rest)
status  = REPLAY_ONLY in replay mode; else PASS / KILL / PENDING from the thresholds in params
```

Every comparison guards against an empty cell, so a gate with no data can never read PASS.

**Stage F, leg view.** For each leg of each starter row:

```
leg_ask   = yes_ask (YES) or 1 - yes_bid (NO);  band = LT85 | 85_90 | 90_95 | 95P   (from leg_ask; from p_base when unquoted)
lock_zone = leg_ask >= 0.85
d_bucket  = DOWN_05 | FLAT | UP_05 | NO_READ
p_frozen  = sigmoid(log_odds(p_base) +/- 0.16 * clamp(d_l3, -2, +2))     strikeout legs only; minus for NO legs
watch     = LOCK_FLOOR_VELO_DOWN    YES strikeout leg, lock_zone, DOWN_05
            LOCK_CEILING_VELO_UP    NO strikeout leg, lock_zone, UP_05
            NO_VELO_READ            YES leg, lock_zone, no reading
            FLOOR_RISK | CEILING_RISK | FLOOR_WATCH      passed through from CLA-259
            PROT_MISSING_ON_YES_PROP | LATE_CAPTURE | WIDE_QUOTE
rating_today = p_base   (always the market mid);  action = "none_shadow_only";  stake_usd = 0
```

**What ran [V].**

| Run | Input | Output | Check |
|---|---|---|---|
| Stage E, replay | 4,423 rows of the 2026 replay | `gate_status_2026_replay.json` | Matches sections 3.4 and 3.5 exactly: 9,889 quotes, slope 0.23668, frozen-tilt z −2.20 |
| Stage E, fixture, small thresholds | 240 synthetic rows | `tests/golden_gate_status_small.json` | P1 and P6 PASS for both real variants, KILL for a wrong-sign variant; P2 PENDING; 15 late rows excluded |
| Stage E, fixture, 2027 thresholds | same | `tests/golden_gate_status_default.json` | Every gate PENDING |
| Stage F, replay | 33,586 legs | `legview_2026_replay_summary.json` | `LOCK_FLOOR_VELO_DOWN` on 531 legs, hit 86.63%, ask 90.43c, matching section 3.2 |
| Stage F, fixture | first 24 rows, 288 legs | `tests/golden_legview_first24.jsonl` | Eight of the nine watch codes appear (the fixture has no spin flag) |

Replay statuses read `REPLAY_ONLY` and `valid_for_promotion` is false: 2026 chose the class and, for the 0.25 variant, the coefficient.

Two deliberate differences between the stages. Stage E takes the NO-ceiling side of the 85c+ zone from YES quotes (a YES bid of 15c or less is a NO ask of 85c or more), because CLA-259's rows list NO legs only at 90c+. Stage F labels each leg as written, so a YES leg at 12c is not marked `lock_zone`. Stage F also puts the floor watch code on a Dabble leg rated 85% or better on a decliner; its note quotes the Kalshi evidence, since no Dabble prices exist.

`velo_gate_monitor.py` and `test_velo_gate_monitor.py` port both stages and assert equality with the `jq` outputs above. **Neither has been executed.**

---

## 6. Shadow-output schemas

### 6.1 Leg view: `cla307.mlb05.velo.legview.v1`

One JSON line per leg. Daily path: `research/shadow/mlb_velo_decline/<slate_date>.legview.jsonl`, beside CLA-259's starter rows.

```
{
  "schema": "cla307.mlb05.velo.legview.v1", "sport": "MLB",
  "slate_date": "2027-04-14", "game_pk": 0, "pitcher_id": 0, "player_norm": "",
  "venue": "kalshi | dabble", "market": "K | OUTS", "rung": 0, "side": "YES | NO", "ticker": "",
  "prot": true, "prot_ok": true,
  "yes_bid": null, "yes_ask": null, "leg_ask": null,
  "band": "LT85 | 85_90 | 90_95 | 95P", "band_basis": "ask | p_base", "lock_zone": false,
  "leg_class": "YES_FLOOR | NO_CEILING | RIGHT_TAIL_YES | OTHER | UNRATED",
  "flag": "VELO_DOWN | VELO_UP | SPIN_DOWN | NONE | MISSING",
  "d_l3": null, "d_bucket": "DOWN_05 | FLAT | UP_05 | NO_READ",
  "p_mid": null, "p_shadow_v1": null, "p_frozen": null,
  "rating_today": null, "rating_source": "market_mid", "dabble_rank_p": null,
  "watch": ["LOCK_FLOOR_VELO_DOWN"], "audit_level": "info | watch", "audit_note": "",
  "would_swap_if_promoted": false, "swap_rule": "different_player_never_tighter_rung",
  "capture_ok": true, "quote_ok": true,
  "action": "none_shadow_only", "stake_usd": 0,
  "rules": {"protected_picks": true, "prot_on_every_yes_prop": true, "dabble_slip_legs": 16, "capped_ceiling_rung": "switch_player"},
  "hit": null
}
```

| Consumer | Join key | Reads | Does with it today |
|---|---|---|---|
| Parlay builder | `sport`, `slate_date`, `ticker` (or `player_norm` + `market` + `rung` + `side`) | `watch`, `would_swap_if_promoted`, `prot_ok` | Logs only. `rating_today` is the mid and stays the leg's probability. `prot_ok: false` on a Kalshi YES prop is a rule breach whatever this feed says |
| Dabble 16-leg builder | `sport`, `slate_date`, `player_norm`, `market` where `venue` is `dabble` | `dabble_rank_p` | Logs the rank it would have given. Slip stays at 16 legs |
| Pre-bet audit | `game_pk` + `pitcher_id` + `rung` + `side` | `audit_level`, `audit_note`, `band`, `d_bucket` | Shows the note beside the leg |
| Post-mortem | same | `hit`, `watch`, `p_mid`, `p_frozen` | Counts misses by watch code |

`p_gate` from CLA-259's rows is not carried over. That report showed it reads like a floor gate and is not one.

### 6.2 Gate status: `cla307.mlb05.velo.gate_status.v1`

One object per run. Path: `research/shadow/mlb_velo_decline/gate_status_<as_of>.json`.

```
{
  "schema": "cla307.mlb05.velo.gate_status.v1", "sport": "MLB", "mode": "forward | replay",
  "valid_for_promotion": true, "as_of": "2027-07-15",
  "primary_p1": "v1_b25", "primary_p6": "f2325_lin_b16", "thresholds": {...},
  "P0": {"rows_total": 0, "rows_scored": 0, "rows_excluded_capture": 0, "k_legs_graded": 0, "yes_quotes_scored": 0},
  "P1_tilt_ladder": {"slope_refit": {"n": 0, "b": null, "se_p": null, "lo95": null},
                     "variants": [{"variant": "", "b": 0, "form": "lin", "n": 0, "pitchers": 0, "brier_base": null, "brier_shadow": null,
                                   "d_brier": {"m": null, "se": null, "z": null}, "d_logloss": {...},
                                   "d_brier_h1": null, "d_brier_h2": null, "criteria_met": false, "status": "PASS | KILL | PENDING | REPLAY_ONLY"}]},
  "P2_ceiling_risk": {"n_tagged": 0, "pg_tagged": 0, "tagged": {...}, "n_untagged": 0, "untagged": {...},
                      "tagged_minus_untagged": {"diff": null, "z": null}, "criteria_met": false, "status": ""},
  "P3_floor_risk": {"n": 0, "hit_minus_ask": {...}, "criteria_met": false, "status": ""},
  "P6_lock_zone": {"slope_refit": {...},
                   "yes_floor": {"n_down": 0, "down": {...}, "n_rest": 0, "rest": {...}, "down_minus_rest": {...}},
                   "no_ceiling": {"n_up": 0, "up": {...}, "n_rest": 0, "rest": {...}, "up_minus_rest": {...}},
                   "variants": [{"...as P1...": 0, "d_brier_yes_floor": null, "d_brier_no_ceiling": null}]},
  "action": "none_shadow_only", "stake_usd": 0
}
```

The pre-bet audit and the weekly review read `status` per gate. A `PASS` is a request for Blaine's decision, not a switch.

---

## 7. Gates for 2027

### 7.1 Changes to CLA-259's scorecard

| Gate | CLA-259 status | After this brief |
|---|---|---|
| G4 floor lock zone | "Kill for a floor veto" | **Withdrawn as a kill.** The flag-cell test stands as run; the continuous test shows a floor effect (z −2.8 in 2023–2025 outcomes) |
| P1 tilt on legs priced 10c to 90c | 0.25 frozen | Unchanged as the registered variant. A second variant, 0.16, is scored beside it. In replay on 18,784 quotes: 0.25 gives −0.00084 (z −2.6); 0.16 gives −0.00071 (z −3.4) |
| P2 NO-ceiling veto on flagged gainers | Open | Unchanged. Moot in practice while player NO ceilings are barred |
| P3 floor veto on flagged decliners | "Five seasons; treat as closed" | Superseded by P6 |
| P4 clean per-pitch-type input, P5 spin | Open | Unchanged |

### 7.2 New gate P6: the 85c+ tilt

| Item | Definition (fixed now) |
|---|---|
| Legs | Kalshi strikeout YES quotes where the YES ask is 85c or more or the NO ask is 85c or more; width 5c or less; row built 60+ minutes before first pitch; velocity reading present |
| Statistic | Brier of the frozen tilt (`b` = 0.16, cap 2 mph) minus Brier of the mid; pitcher-clustered z |
| Pass | 8,000 or more quotes from 2027 onward; z at or below −3.0; negative in both halves of the season; negative on YES floors and on NO ceilings separately |
| Kill | Brier change at or above zero on 8,000 quotes |
| Supporting cell (reported, not a criterion) | YES floors at 85c+: decliners' hit minus ask against the rest |
| Unlocks, after Blaine says yes and a single-contract paper test | A swap rule for YES strikeout floors at 85c+: when `p_frozen` is under the ticket's probability floor and the mid is over it, take a different player's leg. Never a tighter rung on the same pitcher. Nothing on the NO side |

Honest expectation [H]: 2026 gave z −2.2 on 9,889 quotes. 2026 cannot count toward the gate, because the 85c+ class was chosen here after looking at it. A 2027 season of the same size and effect would give about −2.2 again, so P6 most likely resolves after 2028, or not at all. The supporting cell is slower still: about 530 decliner floors a season against a 3.3-point gap needs two to three seasons for z 3.

Dollars: $0 at every stage. P6, if it passes, swaps legs; it does not add dollars to a ticket.

---

## 8. Unit tests

`test_velo_gate_monitor.py` holds 33 tests (standard-library `unittest`, **not executed**). Expected values are the `jq` outputs in `tests/`, which did run, with one exception: four replay-mode counts on the eight-row tiny fixture are hand counts. The table lists the main cases.

| Test | Example | Expected |
|---|---|---|
| Golden parity, stage E | 240-row fixture, small thresholds | Every field of `golden_gate_status_small.json` |
| Golden parity, stage E | Same fixture, 2027 thresholds | Every gate `PENDING` |
| Golden parity, stage F | First 24 fixture rows | 288 rows of `golden_legview_first24.jsonl` |
| Golden parity, both stages | Eight hand-built rows (`fixture_tiny.jsonl`) | `golden_tiny_gate_forward.json`, `golden_tiny_legview.jsonl` |
| Helpers | Rounding half away from zero, left-to-right addition, null ordering, truthiness | Match `jq` |
| Command line | `gate` and `legview` subcommands on the fixture | Same objects as the function calls |
| Pass | Fixture where outcomes follow the velocity change | P1 and P6 `PASS` for 0.25 and 0.16 |
| Kill | Variant with `b` = −0.25 on the same rows | Brier change +0.0304 on 1,293 quotes: `KILL` |
| Replay | `mode: replay` | Every status `REPLAY_ONLY`, `valid_for_promotion` false |
| Late capture | 15 rows with `capture_ok` false | Excluded; `rows_excluded_capture` 15 |
| Wide quote | A 7c-wide quote | Out of P1 and P6; `WIDE_QUOTE` in the leg view |
| 85c+ zone | YES ask 0.88; YES bid 0.10 | Both in the zone |
| NO-ceiling value | NO leg, YES bid 0.05, leg hits | +0.05 |
| Empty cell | No tagged ceilings | Never `PASS`; means are null |
| Zero spread | Every untagged value identical | z is null, not a huge number |
| NO-leg tilt | Decliner, NO leg | `p_frozen` above `p_base` |
| Outs leg | Any change | `p_frozen` equals `p_base` |
| Dabble leg | No quote, `p_base` 0.74, change −2.0 | Band `LT85` from `p_base`; `dabble_rank_p` 0.6739 |
| Boundary | `d_l3` exactly −0.5 on a YES 85c+ leg | `LOCK_FLOOR_VELO_DOWN` |
| `*PROT` check | Kalshi YES prop with `prot: false` | `PROT_MISSING_ON_YES_PROP` |
| Shadow only | Every row | `action` is `none_shadow_only`, `stake_usd` 0 |

---

## 9. Desk check of CLA-259's unexecuted Python port

A fork read `velo_spin_decline.py` and its tests against the three `jq` stages and hand-traced fixture pitchers 101, 103, 106 and 107 and one stage C row against the golden files. Nothing was executed.

- **Confirmed defects: none.** Every traced value matched the `jq` output.
- **Suspected, hardening only (five):** Python 3.12's compensated `sum()` can differ from `jq`'s plain addition in the last bit, which matters only on a fourth-decimal rounding boundary; sorting pitch types fails on a null type; two null inputs raise where `jq` tolerates them; squaring by `**` instead of multiplication.
- **Saved:** `port_desk_check.md` (the table), and `velo_spin_decline_v2.py` with `test_velo_spin_decline_v2.py` (the five fixes and four added tests, 35 in all). CLA-259's own files are unchanged.

The first real execution is still owed and belongs to a session where `python3` runs.

---

## 10. Multiple-testing ledger entries

This runner may not write to the ledger; these rows are for whoever maintains it. Family: MLB-05 velocity decline, real 2026 strikeout quotes plus 2023–2026 outcomes.

| # | Test | Cells looked at | Declared primary? | Result |
|---|---|---|---|---|
| 1 | Hit minus ask by price band, flag and change bucket | About 120 | No (descriptive) | Section 3.1, 3.2 |
| 2 | Outcome floors by change bucket | 54 | **Yes:** decliner minus steady, 2023–2025, all floor rungs | −1.84 points, z −2.8 |
| 3 | Outcome slopes by band and form | 24 | No | Section 3.3 |
| 4 | Slopes on 2026 quotes by class and form | 30 | **Yes:** 85c+ zone, linear | +0.237, z 3.1 |
| 5 | Frozen tilts on 2026 quotes | 5 forms × 10 classes | **Yes:** flat 0.16 on the 85c+ zone | z −2.2 |
| 6 | Placebo and monthly walk-forward at 85c+ | 12 | No | Placebo z 0.6; walk-forward z −1.7 |
| 7 | Main-line direction picks | 15 | No (restates CLA-259's slope) | 55.3% on 1,285 |
| 8 | No-reading starters by reason | 15 | No | Section 3.7 |

Three primaries: with a Bonferroni correction each needs |z| of 2.4 for 5%. Two clear it; the one that is a forecast against prices (#5) does not. Against the standing bar of 3.0 only #4 clears, and #4 is an in-sample slope. Together with CLA-259's roughly 30 cells this family now stands at about 330 cells examined.

---

## 11. Limits

- **One season of prices.** Everything against the market is 2026: 218 pitchers, 184 dates.
- **The 85c+ class was chosen here**, after CLA-259 had looked at 90c+. That is why 2026 does not count toward gate P6.
- **The 0.5 mph cut** was fixed before the tables were run, but only one cut was tried. The continuous slope does not depend on it.
- **Pooled velocity.** `d_l3` still mixes four-seamers and sinkers [F]. A pitch-mix change can fake or hide a change.
- **Crude baseline** in sections 3.3 and 3.7 (Poisson on a career rate). Comparisons between cells share that baseline; levels do not mean much.
- **Quote timing.** Quotes are a median 15 minutes before first pitch. Our tickets are built earlier, when the mid may hold less of the velocity news. The direction of that bias is unknown.
- **No Dabble prices** behind section 3.6, and no outs prices anywhere.
- **Strikeout legs have never been on one of our tickets** [F], so nothing here was checked against our own fills. A Kalshi YES strikeout leg could go on a ticket only as a `*PROT` market.
- **Decliner band unevenness.** The 90–95c band shows no shortfall on real floors (238 legs); the outcome data show it in every band.
- **Spin** remains untested: no multi-season spin data is on disk.
- **Python.** Four Python files in the folder have never run. Expect small fixes on first execution; the golden files exist to find them.
- **Programs saved after the fact.** The `.jq` files hold the bodies as run but could not be re-executed from file (`jq -f` is refused). The analysis programs in `pass_programs.md` were re-typed from the executed commands.
- **Gate monitor edges.** Statuses are decided on means rounded to five decimals, so a Brier change between −0.000005 and zero reads as zero and counts toward a kill. The z of a difference between two cells is computed from rounded means and standard errors. `slope_min_n` must stay above zero or the slope fit divides by zero on an empty cell. None of these touches a number in this report.

---

## 12. Files and reproduction

All under `research/claude_architect/reports/CLA-307_scripts/`.

| File | What it is | State |
|---|---|---|
| `stage_e_gate_monitor.jq`, `stage_f_legview.jq` | The two new stages | Ran |
| `gate_params_2027.json`, `gate_params_replay_2026.json` | Frozen thresholds and variants; the replay set adds the rejected decline-only variant | Used |
| `gate_status_2026_replay.json`, `legview_2026_replay_summary.json` | Stage outputs on the 2026 replay | |
| `gen_fixture.jq`, `tests/fixture_graded_shadow.jsonl`, `tests/params_fixture_small_thresholds.json`, `tests/golden_*.json*` | Synthetic fixture (240 starter rows, 2,880 legs) and the `jq` outputs the tests assert against | Ran |
| `tests/fixture_tiny.jsonl`, `tests/params_tiny_forward.json`, `tests/golden_tiny_*` | Eight hand-built rows for the targeted tests, with stage outputs | Ran |
| `velo_gate_monitor.py`, `test_velo_gate_monitor.py` | Python port of stages E and F and its 33 tests | **Never executed** |
| `port_desk_check.md`, `velo_spin_decline_v2.py`, `test_velo_spin_decline_v2.py` | Desk check of CLA-259's port and the hardened copy | **Never executed** |
| `pass_programs.md` | Analysis programs behind section 3 (passes A to I) | Ran inline; re-typed into the file |
| `res_bands.json`, `res_dose.json`, `res_missing.json`, `res_outcome_slopes.json`, `res_outcome_floor_buckets.json`, `res_leg_slopes.json`, `res_frozen.json`, `res_lock_robust.json`, `res_direction.json` | Result files behind sections 3.1 to 3.7 | |
| `README.md` | Commands and file notes | |

To run a stage, paste the body of its `.jq` file as a one-line `jq -s -c` program:

```
cat gate_params_2027.json <graded shadow rows>.jsonl | jq -s -c '<stage_e_gate_monitor.jq>' > gate_status_<as_of>.json
cat gate_params_2027.json <shadow rows>.jsonl        | jq -s -c '<stage_f_legview.jq>'      > <slate_date>.legview.jsonl
```
