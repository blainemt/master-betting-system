# CLA-788 — Walk-forward validation: follow-through on CLA-754 (cross-sport transfer of CLA-725: re-read, width, lead time, anchors), pass 3

- **Worker:** Claude Architect, worker 7. Written 2026-12-28, 10:48–11:40 AM PT. Research, specification and an unexecuted prototype only.
- **Scope:** NBA, NFL, NHL, NCAAB, NCAAF and MLB only. No other sport appears anywhere. NCAAB is included as a calibration cross-check only; it stays off Kalshi tickets and, by default, off Dabble.
- **Builds on:** CLA-725 (`lsr725_v1`, Kalshi tracker, NBA/NHL/NCAAB pooled) and CLA-754 (`lsr754_v1`: X1–X8 from DK/Odds API open→close, 5 sports). **No CLA-725 or CLA-754 table is re-run here.** This pass adds four things neither report had:
  1. a **walk-forward** σ and a strike-level **policy replay** of the X2 booster re-read, for both **total and spread (margin) boosters**. CLA-754 used a full-sample σ (in-sample) and totals only;
  2. the X2 replay from **realistic Kalshi build leads** (T−24/8/3/1 h) on the NFL line paths, rather than from the days-ahead open;
  3. the CLA-725 re-read floor rule **split by leg class**: YES floors, NBA NO ceilings, NHL NO ceilings, NCAAB totals and spreads. It adds a per-class walk-forward recalibration test and per-class reliability bins;
  4. **slate-level** replays: a 16-leg Dabble-style slate and a 6-leg YES ticket, picked on the build mid vs the re-read mid.
- **Labels:** **[M]** measured in this run. **[V]** read from a repo file or an earlier report. **[H]** a design choice of mine. **[U]** not verified.
- **What ran:** inline `jq` only (`erf` used for Φ). `python3` needed approval in this runner, so `CLA-788_scripts/lsr788_shadow.py` is **unexecuted**. No SQLite database (including `odds_hist.db`) and no `-wal`/`-shm` file was opened. No production file was edited. No order, RFQ, API call, daemon action or git write was made. **No Dec 27+ outcome was read:** all graded games and tracker legs are Dec 26 (Pacific) or earlier. Only 8 pool builds exist after CLA-754's last one (Dec 28 09:16–10:58 PT), and none of their games had started. So CLA-754's *PROT width test (X4) could not be extended, and it is not re-reported.

---

## 0. Verdict (read this first)

1. **X2 (re-read the booster cushion from the current line) passes walk-forward on 5 sports and both booster families. It stays an integrity rule: almost all of its measured gain comes from days-ahead opens, not from Kalshi build leads.** [M]
   - Replay on 3,576 graded games (σ from strictly earlier dates only). The booster is a NO leg 1.5σ out, with the strike set from the open. Swap to the same-k strike from the close whenever p_now < 0.90.
   - **Totals:** realized hit **0.930 → 0.938 (+0.74 pp, z 7.1, date-clustered)**.
   - **Spread/margin tails:** **0.923 → 0.933 (+0.95 pp, z 7.5)**.
   - The gain holds in both date halves (+0.64 to +1.01 pp) and in every sport (+0.37 to +2.45 pp).
   - **From real build leads, the NFL gain disappears.** Anchored at T−24 h, only 8 of 1,512 total legs and 22 of 1,512 margin legs need a swap, and the hit-rate gain is **≤ 0.07 pp**. At T−8 h it is 6 and 17 legs.
   - So X2 almost never fires on a same-day build. It costs nothing to run, and it is the right guard on the rare large move (QB out, goalie swap).
2. **The current-line model probability is calibrated at every 90%+ bucket; the build-line probability is not.** [M]
   - Booster reliability, 90–93 / 93–96 / 96–98 / 98+:
     - p_now totals hit 0.918 / 0.949 / 0.969 / 0.983 against predicted 0.915 / 0.946 / 0.971 / 0.985.
     - p_build margins hit 0.900 / 0.938 / 0.967 against predicted 0.910 / 0.945 / 0.972.
   - The build overstates by 0.2–1.0 pp in every bin. NFL margins are worst: hit − p_build −2.3 pp (z −3.8), against −1.1 pp vs p_now.
3. **Amend CLA-754's X2 trigger: fire on `p_now < floor`, not on "total moved ≥ 1.5 pts toward the strike".** [M]
   - For a 1.5σ booster to fall under 90%, the line must move ≈ 0.22σ (NFL ≈ 2.8 pts, NBA ≈ 3.9 pts, NHL ≈ 0.5 goals).
   - A 1.5-point trigger would re-price most NBA/NCAAB moves that never threaten the floor.
4. **The CLA-725 re-read floor rule, split by leg class, helps only where legs actually fall. It does nothing for NBA NO ceilings.** [M] Per-date paired hit, re-read ≥ 90 set minus build ≥ 90 set:

   | Class | Days | Mean (pp) | t | Fell below 90 by tip | Faller hit vs stayer hit |
   |---|---:|---:|---:|---:|---|
   | NBA YES floors (closest *PROT proxy) | 18 | +0.79 | 1.0 | 10.3% (54/524) | 0.870 vs 0.913 |
   | NBA NO ceilings | 18 | −0.05 | −0.2 | 9.4% (201/2,139) | 0.900 vs 0.937 |
   | **NHL NO ceilings** | 14 | **+1.63** | **2.81** | **28.6% (140/489)** | 0.879 vs 0.943 |
   | NCAAB total NO (booster analog) | 16 | +1.90 | 1.0 | 20.4% (82/402) | 0.829 vs 0.944 |
   | NCAAB total YES | 18 | +0.19 | 0.2 | 11.3% | 0.818 vs 0.928 |
   | NCAAB spread NO | 18 | −0.54 | −1.0 | 1.4% | 0.737 vs 0.955 |

   - NHL NO ceilings: t 2.81 on 13 df (two-sided p ≈ 0.015; ×7 classes ≈ 0.10). It all comes from Dec 3–14 (+2.31 pp; Dec 15–26 −0.07 pp). **It is shadow S788-1, not a rule.** NO ceilings are banned from live tickets anyway.
5. **No per-class recalibration of the last mid helps.** [M]
   - Walk-forward class × price-bin offsets (shrunk, prior dates only) on 5,710 legs: Brier **0.05880, against 0.05874 for the raw last mid**. The build mid scores 0.07285 on the same legs.
   - **The re-read mid is the probability.** Add no offset.
6. **Slate level: no measurable gain from re-reading in 12 days.** [M]
   - 16-leg NBA/NHL slate (≤ 2 per game, one per player): mean hits 15.17 (build) vs 15.08 (re-read), paired −0.08 (SD 1.08). All 16 legs hit on 6 of 12 days vs 3 of 12. Predicted all-16 days: 6.8 at the build mid, 6.2 at the last mid, 6.7 for the re-read set.
   - 6-leg NBA YES ticket: all six legs hit on 10 vs 9 of 12 days. Predicted 8.9 vs 9.3. Re-reading swaps 1.8 legs per ticket.
   - Too few slates to separate, which is what a +0.4–0.8 pp leg effect predicts.
7. **Verdict: REJECT as alpha; KEEP X1/X2 as integrity rules.**
   - Nothing reaches forward t ≥ 3 on Kalshi legs.
   - X1 (judge on the current mid, β = 0, no offset) and the amended X2′ (re-read booster cushion, trigger on p_now) stay integrity rules awaiting Blaine's yes.
   - S788-1 (NHL NO-ceiling drift) is a research-only shadow lead.

---

## 1. What this pass adds

| Question | CLA-754 | CLA-788 (this pass) |
|---|---|---|
| Is X2 right out of sample? | Miss rates at 1.5σ, **full-sample σ**, totals only | **Walk-forward σ**, strike policy replay, **totals and margins**, k ∈ {1.5, 1.75, 2.0}, date-clustered z, date halves (§3.1–3.3) |
| How often does X2 fire at Kalshi build leads? | Guessed 2–15% [H on M] | **Measured on NFL paths: 0.1–1.5% at T−24…T−1 h** (§3.4) |
| Does the re-read floor rule help each leg class? | Not split | **7 classes, per-date paired, date halves** (§3.5) |
| Does any calibration layer beat the last mid? | β only | **Class × bin offset walk-forward** (§3.6) |
| Does it change ticket and slate outcomes? | No test | **16-leg and 6-leg replays** (§3.7) |

---

## 2. Data, splits and leakage control

| Source | Rows used | Use |
|---|---:|---|
| `CLA-754_scripts/gl754.jsonl` [V] | 3,891 games; 3,576 scored after a 40-game warm-up per sport | DK/Odds API open and close total and spread, final score |
| `CLA-594_scripts/nfl_lines_v2.jsonl` [V] | 756 scored NFL games with paths | Line at T−24/8/3/1 h: the last snapshot at or before that lead |
| `CLA-725_scripts/legs725.jsonl` [V] | 12,928 Kalshi tracker legs, Dec 3–26 | First (`mF`, build) and last (`mL`) pre-tip mid, outcome `y` |
| **New:** `CLA-788_scripts/bl788.jsonl` | 55,048 booster legs | Walk-forward booster legs (README) |

- **Walk-forward σ.** For date D, σ_sport = √(mean of (final − close)²) over games on dates **before** D. Margin uses (home margin + home spread close)². Each day is scored, then added to the state. A sport needs ≥ 40 prior games before it is scored.
  - σ moves only a little over the sample: NBA 18.0 → 17.7, NCAAB 17.2 → 16.9, NCAAF 15.8 → 15.0, NFL 10.8 → 13.0 (an early-2024 small sample), NHL 2.35 → 2.46.
  - Margin σ: NBA 15.1 → 14.1, NCAAB 12.0 → 11.7, NCAAF 16.7 → 15.8, NFL 14.1 → 12.3.
- **Strikes** are set at line ± kσ, rounded outward to a .5 strike, like Kalshi's. p = Φ(signed cushion ÷ σ).
- **X2 policy:** keep the build strike if p_now ≥ 0.90. Otherwise swap to the same-k strike measured from the current line. This is "a farther strike on the same game = a safer rung", which the standing orders allow when caps hold.
- **Tracker:** the re-read rule has no fitted parameter, so it is scored day by day. Recalibration offsets use prior dates only and are scored from the 6th date.
- **Clustering:** booster SEs are clustered by date (k levels and both tails of a game share a date). Tracker reliability SEs are clustered by game.
- **Seal:** no row dated Dec 27 or later. The pool files were listed, not read for outcomes.
- **"Open" caveat (carried from CLA-754):** DK opens are often a day or more ahead, and NFL Odds API opens are often season-ahead. §3.4 corrects for this on NFL.

---

## 3. Findings

### 3.1 X2 policy replay, pooled [M]

Five sports; NHL has no margin rows because the puck line is fixed at ±1.5.

| k | Family | Legs | Swap rate | Mean p_build | Mean p_now | Hit, keep build strike | **Hit, X2** | X2 − keep (pp, SE, z) | Swapped legs: old strike hit → new |
|---|---|---:|---:|---:|---:|---:|---:|---|---|
| 1.5 | total | 7,152 | 12.0% | 0.933 | 0.929 | 0.930 | **0.938** | **+0.74 (0.11) z 7.1** | 0.876 → 0.937 |
| 1.5 | margin | 6,610 | 10.8% | 0.934 | 0.928 | 0.923 | **0.933** | **+0.95 (0.13) z 7.5** | 0.839 → 0.927 |
| 1.75 | total | 7,152 | 2.0% | 0.959 | 0.956 | 0.958 | 0.959 | +0.18 (0.05) z 3.5 | 0.876 → 0.966 |
| 1.75 | margin | 6,610 | 2.6% | 0.960 | 0.955 | 0.953 | 0.957 | +0.45 (0.09) z 5.1 | 0.797 → 0.971 |
| 2.0 | total | 7,152 | 0.3% | 0.978 | 0.975 | 0.976 | 0.976 | +0.03 (0.02) z 1.4 | 0.870 → 0.957 |
| 2.0 | margin | 6,610 | 1.0% | 0.977 | 0.973 | 0.973 | 0.975 | +0.15 (0.05) z 3.0 | 0.812 → 0.957 |

Calibration of the kept-strike legs at k = 1.5:

| Family | Hit − p_build (pp, z) | **Hit − p_now** (pp, z) | Brier p_build / p_now |
|---|---|---|---|
| total | −0.29 (−1.1) | **+0.11 (0.4)** | 0.06485 / 0.06425 |
| margin | −1.03 (−3.4) | **−0.46 (−1.6)** | 0.07079 / 0.06886 |

- **Most of the swap gain is mechanical.** The swap moves the strike back out to 1.5σ from the current line, so the new leg's true probability must be higher.
- **The empirical content is that p_now is calibrated and p_build is not.** Legs that X2 would have swapped hit 84–88% at their build strike, against 93–94% at the swapped strike.
- **Hit rate rises; the fair multiplier falls by the same ratio (§4.4).** X2 is a hit-rate and integrity rule, not an EV rule.

### 3.2 X2 by sport (k = 1.5) [M]

| Sport | Family | Legs | Swap rate | Keep → X2 hit | X2 − keep (pp, z) | Hit − p_build (pp) | Hit − p_now (pp) |
|---|---|---:|---:|---|---|---:|---:|
| NBA | total | 808 | 8.9% | 0.929 → 0.934 | +0.50 (2.1) | −0.4 | −0.1 |
| NBA | margin | 808 | 5.7% | 0.923 → 0.928 | +0.50 (2.1) | −1.1 | −0.8 |
| NCAAB | total | 3,912 | 9.3% | 0.932 → 0.936 | +0.41 (3.9) | 0.0 | +0.3 |
| NCAAB | margin | 3,912 | 7.7% | 0.927 → 0.932 | +0.49 (4.6) | −0.6 | −0.2 |
| NCAAF | total | 378 | 11.6% | 0.944 → 0.958 | +1.32 (1.9) | +1.1 | +1.7 |
| NCAAF | margin | 378 | 10.6% | 0.934 → 0.942 | +0.79 (2.2) | 0.0 | +0.5 |
| NFL | total | 1,512 | 22.0% | 0.919 → 0.937 | +1.72 (5.3) | −1.3 | −0.6 |
| NFL | margin | 1,512 | 21.7% | 0.911 → 0.935 | **+2.45 (6.6)** | **−2.3** | −1.1 |
| NHL | total | 542 | 9.0% | 0.941 → 0.945 | +0.37 (1.5) | −0.1 | +0.1 |

- Positive in all nine cells.
- **NFL's large numbers come from its season-ahead open.** §3.4 shows they disappear from a same-day build.
- **NHL tail totals: X2 adds +0.37 pp.** This is the closest analog to the live NHL NO Over 9.5 booster. A 1.5σ strike is about 3.7 goals over the line, so X2 rarely fires; goalie-confirmation moves are what trigger it.

### 3.3 Reliability of 90%+ booster probabilities [M]

All k levels pooled (1.28–2.0); each cell is cluster-SE ≤ 1.0 pp.

| Bin | Total, p_now: n, p, hit | Total, p_build: n, p, hit | Margin, p_now: n, p, hit | Margin, p_build: n, p, hit |
|---|---|---|---|---|
| 90–93 | 5,046, 0.915, **0.918** | 4,887, 0.908, 0.905 | 5,332, 0.916, **0.910** | 5,235, 0.910, 0.900 |
| 93–96 | 8,329, 0.946, **0.949** | 10,577, 0.943, 0.941 | 7,056, 0.947, **0.946** | 8,734, 0.945, 0.938 |
| 96–98 | 7,206, 0.971, **0.969** | 9,736, 0.973, 0.972 | 7,098, 0.971, **0.972** | 9,496, 0.972, 0.967 |
| 98+ | 3,366, 0.985, **0.983** | 266, 0.983, 0.970 | 2,820, 0.986, **0.984** | — |

- **The Normal tail on the current line with a walk-forward σ is calibrated within ±0.6 pp at every 90%+ bin.** No fat-tail haircut is needed for totals or margins. This confirms CLA-754's X3 (no σ inflation) out of sample, and extends it to spread boosters.
- **Margins built on the build line run 0.5–1.0 pp below their predicted probability.** That is the side to watch for "independent extreme spread boosters".

Date halves at k = 1.5, X2 − keep: total H1 +0.82 / H2 +0.64 pp; margin H1 +0.90 / H2 +1.01 pp. H1 is NFL before July 2025 and other sports before Dec 1. Stable.

### 3.4 X2 from realistic build leads (NFL line paths) [M]

756 NFL games; the build line is the last snapshot at or before T−L. Booster at 1.5σ; re-read at the close.

| Lead at build | Total: swaps / 1,512 | Total: keep → X2 hit | Margin: swaps / 1,512 | Margin: keep → X2 hit | Hit − p_build (total / margin, pp) |
|---|---:|---|---:|---|---|
| T−24 h | 8 (0.5%) | 0.929 → 0.929 | 22 (1.5%) | 0.928 → 0.929 | −0.4 / −0.6 |
| T−8 h | 6 (0.4%) | 0.928 → 0.928 | 17 (1.1%) | 0.928 → 0.929 | −0.5 / −0.6 |
| T−3 h | 3 (0.2%) | 0.928 → 0.928 | 9 (0.6%) | 0.928 → 0.929 | −0.5 / −0.6 |
| T−1 h | 2 (0.1%) | 0.930 → 0.930 | 4 (0.3%) | 0.927 → 0.927 | −0.3 / −0.6 |

- **The NFL X2 gain falls from +1.7/+2.5 pp (from the open) to ≤ +0.07 pp (from T−24 h).** CLA-754 found that 31% of NFL totals move ≥ 1 pt after T−8 h [V]. But a 1 pt move is 0.08σ, and a 1.5σ booster needs ≈ 2.8 pts to fall below 90%. That is rare on game day.
- **So CLA-754's estimate that 2–15% of boosters need an X2 re-price was too high for NFL.** Measured: 0.1–1.5%.
- For NBA and NCAAB, the DK "open" is closer to a real build (often the night before), and X2 fires on 6–9% of legs (§3.2). This is an upper bound for a morning Kalshi build [H on M]. NBA/NHL Kalshi intraday paths are not on disk in a form that includes the book total [U].
- About −0.5 pp of build-line overstatement survives at every lead. It equals hit − p_now at the close (§3.2 NFL −0.6/−1.1). So it is a **model-level miss in the NFL Normal tail**, not a move effect: NFL margins are not Normal (key numbers 3 and 7). Rule: use k ≥ 1.75 for NFL spread boosters [H].

### 3.5 CLA-725 re-read floor rule, split by leg class [M]

Kalshi tracker legs, Dec 3–26. Build set = mF ≥ 0.90; re-read set = mL ≥ 0.90.

| Class | Build set: n, hit, Brier mF / mL | Re-read set: n, hit, mean mL, hit − mL (cluster SE) | Rose into 90: n, hit, mL |
|---|---|---|---|
| NBA YES floors | 524, 0.908, 0.0824 / 0.0828 | 607, 0.921, 0.925, −0.4 (1.0) | 137, 0.949, 0.914 |
| NBA NO ceilings | 2,139, 0.933, 0.0622 / 0.0622 | 2,209, 0.933, 0.934, −0.1 (0.6) | 271, 0.911, 0.913 |
| NHL NO ceilings | 489, 0.924, 0.0701 / 0.0694 | 379, 0.945, 0.923, **+2.2 (1.4)** | 30, 0.967, 0.913 |
| NCAAB total NO | 402, 0.920, 0.0725 / 0.0716 | 973, 0.934, 0.930, +0.4 (1.3) | 653, 0.930, 0.930 |
| NCAAB total YES | 582, 0.916, 0.0767 / 0.0761 | 1,088, 0.920, 0.927, −0.7 (1.2) | 572, 0.913, 0.925 |
| NCAAB spread NO | 1,387, 0.952, 0.0456 / 0.0448 | 2,016, 0.948, 0.950, −0.2 (0.6) | 648, 0.934, 0.937 |

Date halves (per-date paired, pp): NBA YES +0.35 / +1.34; NBA NO −0.01 / −0.09; NHL NO **+2.31 / −0.07**; NCAAB total NO +1.27 / +2.71.

- **YES floors (the protected-floor proxy) gain +0.79 pp per date (t 1.0).** CLA-303 [V] found *PROT mid ≈ standard mid, so this is the best available estimate for *PROT floors. Fallers hit 87.0% against 91.3% for stayers. Same direction as CLA-725's pooled +0.44 pp; same lack of power.
- **NBA NO ceilings: zero.** Fallers (90.0%) are replaced by risers (91.1%) of the same quality.
- **NHL NO ceilings lose the 90 floor three times as often as NBA legs (28.6% vs 9–10%).** The class drifts down 1.7c on average between build and tip (mF 0.929 → mL 0.912).
  - The re-read set beats its own last mid by +2.2 pp (SE 1.4). The gain is all in Dec 3–14.
  - This is research-only. NO ceilings stay off live tickets under the "no player NO ceiling traps" order, and this result **supports** that order: an NHL NO ceiling built early needs a swap more than a quarter of the time.
- **The NCAAB total NO booster analog on real Kalshi quotes agrees with §3.1.** Fallers hit 82.9% against 94.4% for stayers (n 82 / 320), and against a last mid of 0.880. That is the Kalshi-quote version of X2 (NCAAB stays off live tickets).

### 3.6 Walk-forward recalibration of the last mid [M]

Offset by class × bin (90–93 / 93–96 / 96–98 / 98+): prior-date mean(y − mL), weight n/(n + 300), cap 0.995.

| Class | OOS legs (days) | Hit | Mean mL | Mean calibrated | Brier mF | **Brier mL** | Brier calibrated |
|---|---:|---:|---:|---:|---:|---:|---:|
| NBA YES floors | 498 (13) | 0.920 | 0.925 | 0.921 | 0.07674 | **0.07364** | 0.07372 |
| NBA NO ceilings | 1,829 (13) | 0.933 | 0.934 | 0.934 | 0.06297 | **0.06218** | 0.06224 |
| NHL NO ceilings | 258 (10) | 0.946 | 0.924 | 0.926 | 0.05924 | 0.05206 | **0.05202** |
| NCAAB total NO | 656 (13) | 0.924 | 0.929 | 0.936 | 0.11325 | **0.06999** | 0.07017 |
| NCAAB total YES | 742 (13) | 0.923 | 0.928 | 0.920 | 0.08686 | **0.07039** | 0.07049 |
| NCAAB spread NO | 1,482 (13) | 0.953 | 0.951 | 0.950 | 0.06086 | **0.04442** | 0.04442 |
| **All** | 5,710 (15) | 0.937 | 0.936 | 0.936 | 0.07285 | **0.05874** | 0.05880 |

- **The raw last mid wins or ties in every class except NHL NO, where the gain is 0.00004.** Do not add class offsets.
- **The build mid's Brier is 24% worse on the same legs.** This is the cost of building early and never re-reading. Some of it is selection: legs that rose into 90 were sub-90 at build.

### 3.7 Slate and ticket replays [M]

NBA + NHL legs ≥ 0.90; greedy by price; ≤ 2 legs per game; one leg per player. 12 days had a full slate on both rules.

| Construction | Rule | Mean hits | All legs hit (days) | Predicted all-hit days | Composition |
|---|---|---:|---:|---:|---|
| 16 legs (Dabble-style) | build mid | 15.17 | 6 / 12 | 6.8 (at mF) / 6.2 (at mL) | 138 NBA NO, 58 NHL NO, 12 NBA YES; mean mF 0.966 |
| 16 legs | re-read mid | 15.08 | 3 / 12 | 6.7 | — |
| 6 legs, NBA YES only | build mid | 5.83 | 10 / 12 | 8.9 | — |
| 6 legs, NBA YES only | re-read mid | 5.75 | 9 / 12 | 9.3 | 1.8 legs swapped per ticket |

- **Null at slate level.** Paired 16-leg difference −0.08 hits/day (SD 1.08; 3 better, 4 worse).
- A +0.5 pp/leg effect is worth about +0.08 expected hits on a 16-leg slate. Detecting that at t 3 would take more than 1,500 slates. **Slate replays cannot validate leg rules at this scale.** Leg-level calibration (§3.3, §3.6) is the right test.
- **The Dabble-style 16 slate is dominated by NO ceilings** because they price highest. Real Dabble slips are Blaine's call; this replay is not a slip recommendation.

---

## 4. Rule set `lsr788_v1` (shadow; amends `lsr754_v1`)

### 4.1 Feature definitions

| Feature | Definition |
|---|---|
| `sigma_wf[sport, family]` | √(mean of squared close residuals) over all graded games on **earlier dates**. Total residual: final total − close total. Margin residual: home margin + home spread close. Needs ≥ 40 prior games. Starting values from this run: total NBA 17.7, NCAAB 16.9, NCAAF 15.0, NFL 13.0, NHL 2.46; margin NBA 14.1, NCAAB 11.7, NCAAF 15.8, NFL 12.3. MLB **[U]** |
| `line_build`, `line_now` | Consensus book total or home spread at build and at the re-read (≤ 15 s before submit) |
| `cushion_now_sigma` | Over-NO: (strike − line_now) ÷ σ. Under-NO: (line_now − strike) ÷ σ. Margin: the same, with expected margin = −home spread |
| `p_model_now` | Φ(`cushion_now_sigma`); Φ(x) = 0.5·(1 + erf(x/√2)) |
| `p_use` | min(`mid_now`, `p_model_now`) for boosters; `mid_now` for everything else (no build weight, no class offset) |
| `floor_lost` | `mid_build` ≥ 0.90 and `p_use` < 0.90 at the re-read |

### 4.2 Rules

| ID | Rule | Change vs lsr754_v1 | Evidence | Class |
|---|---|---|---|---|
| **X1′** | `p_use` = current mid. No β, **no class or bin offset** | adds "no offset" | §3.6: offset Brier 0.05880 vs 0.05874 | integrity |
| **X2′** | Booster re-read. **Trigger: `p_use` < floor** (not "move ≥ 1.5 pts"). On trigger, SWAP to a farther strike on the same game (a safer rung; allowed only if caps hold), else to another game's booster. Never keep a booster on its build cushion | trigger changed; margin boosters added | §3.1–3.3: p_now calibrated, p_build overstates; z 7 replay | integrity |
| **X2a** | NFL spread (margin) boosters: k ≥ 1.75σ (≈ 21.5 pts off the spread) | new | §3.2/3.4: NFL margin hit − p_now −1.1 pp; −0.6 pp at every lead | integrity / [H] |
| **X3** | No σ inflation after a move | unchanged; now walk-forward confirmed for totals and margins | §3.3 | integrity |
| **X9** | NHL player NO ceilings: research only (standing order). If the shadow ever scores them, budget a swap for 29% of early-built legs | new | §3.5: 28.6% floor loss | research |
| **S788-1** | Shadow lead: NHL NO ceilings in the re-read set hit +2.2 pp over the last mid | new, not a rule | §3.5, t 2.81, first half only | shadow |
| X4–X8 | Unchanged from CLA-754 | — | X4 could not be extended (§0) | — |

### 4.3 Pseudocode (X2′)

```
def booster_reread(leg, quote, sig):
    s = sig[leg.sport, leg.family]                 # walk-forward, prior dates only
    if s is None: return "KEEP_WARMUP"             # < 40 prior games
    c = signed(leg.strike - quote.line_now, leg.side) / s
    p_model = Phi(c)
    p_use = min(quote.mid_now, p_model)
    if p_use >= FLOOR:                             # 0.90, or Blaine's requested floor
        return KEEP(p_use)
    far = round_out(quote.line_now + sign(leg.side) * K * s)   # K = 1.5 (NFL margin 1.75)
    if caps_ok(leg.game_key, far):                 # a safer rung on the same game is allowed
        return SWAP(strike=far)
    return SWAP(other_game_booster(min_p=FLOOR))   # never a tighter strike
```

### 4.4 Dollars and multiplier efficiency

- A swapped booster moves from true p ≈ 0.87 to ≈ 0.933 (§3.1). Ticket win probability × 1.072. The fair multiplier × 0.932.
- **Example:** a $5.00 ticket at a fair 100x with true win probability 1.00%. After one X2 swap it is about 93.2x at 1.072%. Expected return stays $5.00 at fair prices.
- **The gain is hit rate, plus not paying build-time prices for a stale leg.** If the rung must stay at 100x, the 6.8% multiplier gap is filled by **another independent leg or a different player's anchor**, never a tighter rung on the same player.
- At same-day Kalshi build leads, the measured swap rate is 0.1–1.5% per booster (NFL). Expected cost to the fleet is a re-read call; expected benefit is avoiding the rare 2σ-scale line move.

### 4.5 Dabble 16

- Use `p_use` from the current sharp line for every total or spread leg (X2′). Dabble's posted line is only the strike.
- Exactly 16 legs. NHL slates finalize after the ~2:30 PM PT goalie reports; NFL after inactives (X5).
- Expect 15.1–15.2 hits on a 16-leg ≥ 0.90 slate (§3.7). An all-16 day happens about half the time at mean leg p 0.966; it is ~0.966¹⁶ ≈ 57% per slate in theory and 3–6 of 12 in this replay.
- The list is Blaine's to place.

---

## 5. Cross-sport transfer table

| Sport | Data in this pass | X2′ result | Re-read floor result | Test plan |
|---|---|---|---|---|
| **NBA** | 404 graded games ×4 tails ×4 k; tracker 5,497 legs | +0.50 pp totals and margins (z 2.1); swap 6–9% from DK open | YES +0.79 pp (t 1.0); NO 0 | Forward shadow of X2′ on every NBA total/spread booster; log p_model_now vs outcome; 10+ slates |
| **NHL** | 271 games (totals only); tracker 880 NO legs | +0.37 pp (z 1.5); swap 9% | NO ceilings +1.63 pp (t 2.81), 29% floor loss | Re-read before and after the goalie report. X2′ on NO Over 9.5 with goalie-change flag. S788-1 forward on 2027 data only |
| **NFL** | 756 games + paths | +1.7/+2.5 pp from open; **≤ 0.07 pp from T−24 h or later** | — (no NFL tracker legs) | X2a k ≥ 1.75 for spread boosters. Re-run §3.4 on 2026 Kalshi weekend quotes after the seal. Inactives re-read (X5) |
| **NCAAB** | 1,956 games; tracker 6,550 legs | +0.41/+0.49 pp (z 3.9/4.6) | Total NO fallers 82.9% vs 94.4% | Calibration cross-check only; off Kalshi |
| **NCAAF** | 189 games | +1.32/+0.79 pp (z 1.9/2.2) | — | Bowls need daily DK lines (CLA-062 contamination [V]) |
| **MLB** | none on disk (off-season; line history only in SQLite) | [U] | [U] | At season start: rebuild bl788 with run totals and run lines; tag probable-pitcher changes; measure σ |

---

## 6. Shadow-output schema `cla788.wf_reread.v1`

One JSON line per leg per re-read, beside `cla754.xsport_reread.v1`. It never gates until promoted.

```json
{
  "schema": "cla788.wf_reread.v1", "mode": "shadow", "promotes": false,
  "as_of_utc": "2026-12-29T01:40:00Z", "venue": "kalshi", "sport": "NBA",
  "ticker": "KXNBATOTAL-26DEC28XXXYYY-T251", "side": "no", "leg_type": "tail_total_no",
  "family": "total", "strike": 251.5, "line_build": 224.5, "line_now": 229.0,
  "sigma_wf": 17.74, "sigma_n_prior": 404,
  "cushion_build_sigma": 1.522, "cushion_now_sigma": 1.268,
  "p_model_build": 0.936, "p_model_now": 0.898,
  "mid_build": 0.93, "mid_now": 0.905, "p_use": 0.898,
  "floor": 0.90, "floor_lost": true,
  "verdict": "SWAP", "swap_to": {"same_game_strike": 255.5, "caps_ok": true, "fallback": "other_game_booster"},
  "rules": {"X1p": "PASS", "X2p": "SWAP", "X2a": "n/a", "X3": "PASS", "X9": "n/a"},
  "tags": ["BOOSTER_REREAD_BELOW_FLOOR"],
  "outcome": null, "graded_at_utc": null
}
```

The example ticker and prices are hypothetical. New post-mortem tags: `BOOSTER_REREAD_BELOW_FLOOR`, `NFL_MARGIN_K_LT_175`, `NHL_NO_CEILING_RESEARCH_ONLY`, `SIGMA_WARMUP`.

---

## 7. Impact on each priority

| Area | Finding | Action |
|---|---|---|
| Protected star floors | YES-floor proxy: re-read +0.79 pp (t 1.0); last mid calibrated (−0.4, SE 1.0); no offset helps | X1′; switch player, never a tighter rung |
| Right-tail breakouts | No breakout ladders with outcomes in this data | not tested |
| Tail-total boosters | p_now calibrated within ±0.6 pp at 90–98+; X2′ +0.74 pp from opens, ≈ 0 from same-day builds | X2′, X3 |
| Spread boosters | Same pattern; NFL margin Normal tail runs −0.6 to −1.1 pp | X2′, X2a (NFL k ≥ 1.75) |
| NO ceilings | NBA: re-read irrelevant. NHL: 29% floor loss, +1.63 pp re-read (shadow) | Standing ban holds; S788-1 shadow |
| Dabble 16 | Re-read gives no measurable slate gain in 12 days; leg calibration is the test | §4.5; exactly 16 |
| Multiplier efficiency | A swap trades multiplier for hit rate 1:1 at fair prices | Fill the gap with an independent leg (§4.4) |
| Pre-bet / post-mortem | `p_model_now`, `floor_lost`, `sigma_wf` logged per leg | §6 schema |

---

## 8. Promotion criteria

1. Blaine sees it and says yes. No live code changes before that.
2. **X1′, X2′, X3 (integrity):** Blaine's yes, plus a shadow log showing `line_now` and `sigma_wf` for ≥ 95% of boosters over 10+ core slates. No t-stat is needed, since they use the calibrated number.
   - Promotion to an alpha claim needs a forward t ≥ 3 on Kalshi booster legs: build-anchored misses greater than now-anchored misses. §3.4 implies this is unlikely at same-day leads, and that is acceptable for an integrity rule.
3. **X2a (NFL margin k ≥ 1.75):** promote only after the 2026 Kalshi NFL weekend quotes reproduce hit − p_now ≤ −0.5 pp at 1.5σ. Needs 4+ Sundays past the seal.
4. **S788-1:** forward only, NHL NO ceilings in shadow, 20+ slates, t ≥ 3. Even then it is research: NO ceilings stay off live tickets unless Blaine changes the order.
5. No rule may force a tighter rung, drop *PROT, turn off Protected Picks, admit NCAAB to live tickets, or change Dabble's 16-leg count. Dec 27+ results stay sealed; one untouched holdout is kept.

**Verdict: REJECT as alpha (no forward t ≥ 3). KEEP X1′/X2′/X3 as integrity rules pending Blaine. Shadow S788-1 and X2a.**

---

## 9. Multiple-testing ledger (this brief)

All entries are in `CLA-788_scripts/multiple_testing_ledger.jsonl`. The cumulative count across CLA-725, CLA-754 and CLA-788 is 3 briefs.

| Family | Cells | Best statistic | Status |
|---|---:|---|---|
| G1 tracker re-read vs build, by class, per date | 7 | NHL NO t 2.81 | below Bonferroni (13 df); S788-1 |
| G2 tracker reliability bins | 44 | descriptive | last mid calibrated |
| G3 walk-forward class × bin offsets | 8 | Brier +0.00006 (worse) | null; rejected |
| G4 X2 replay (pre-registered from CLA-754) | 15 | z 7.5 | integrity; partly mechanical |
| G5 booster reliability | 15 | margin build 90–93 −1.0 pp | p_now calibrated |
| G6 date halves | 4 | all positive | stable |
| G7 NFL realistic leads | 8 | ≤ +0.07 pp | null at build leads |
| G8 slate replays | 2 | −0.08 hits | null |

---

## 10. Not verified

- Book-total paths for NBA/NHL/NCAAF intraday (only DK open/close are on disk). The same-day X2 swap rate is measured for NFL only.
- *PROT width persistence beyond CLA-754's 36 hours of pool builds. The 8 newer builds had no started games.
- MLB everything.
- Whether the placer can fetch `line_now` at re-read time (CLA-643 [V]: the pool carries no book stamp). The Kalshi-implied total fallback is still unbuilt.
- Tracker legs carry no *PROT flag. NBA YES floors are a proxy, justified by CLA-303's *PROT mid = standard mid [V].

## 11. Files

In `research/claude_architect/reports/CLA-788_scripts/`:

- `bl788.jsonl`: 55,048 walk-forward booster legs (fields in README).
- `README.md`: the jq programs and check values.
- `lsr788_shadow.py`: the shadow scorer prototype (unexecuted).
- `multiple_testing_ledger.jsonl`.
