# CLA-950 — Walk-Forward Validation: "Current gaps (from MASTER_FINDINGS.md and queue.json)", pass 4

Worker 3, 2026-12-30 (session 06:41–07:10 AM PT). Research only: no orders, no RFQs, no database opened, no production file edited, nothing committed. Results for games from Dec 27, 2026 onward were not opened; the Dec 27–30 tables below use placement-time prices only.

**Lineage.** The topic is the "Current gaps" heading of `research/discovery/2026-12-24_discovery.md` (four claims, G1–G4). Pass 1 of the walk-forward kind was CLA-184 (Dec 27). It promoted two rules and left a monitor, an audit alert, four shadow flags and six open items. This pass does not repeat CLA-184's tables. It tests the things CLA-184 **specified but never ran**:

| # | What CLA-184 left | Tested here on |
|---|---|---|
| T1 | Rollback monitor for R1 (`p_joint = min(model, mid)`) and R2 (`is_90`), "rolling 15 slates" | 30,031 tight tracked legs, Dec 3–26, every 15-slate window |
| T2 | R2's two untested clauses: `p_joint ≥ 0.89` and `width ≤ 5c` ("every quote in the panel is 5c or tighter") | 1,943 legs the model disliked, 1,162 wide-quote legs CLA-184's panel did not contain |
| T3 | Post-mortem alert "unique-leg miss ratio above 1.25 on two consecutive slates of 150+ legs" ("I did not compute the ratio per slate") | 5,032 unique placed legs on 17 slates, Dec 1–26 |
| T4 | Posted-multiple fill control frozen on fills to Dec 16, the sport-count and same-game verdicts, flag F4 | 84 pregame fills of Dec 27–30 that did not exist when CLA-184 was written (prices only) |
| T5 | Flags F1–F4 and claims G1, G4 | Status with the data that exists; registered forecast for the sealed slates |

---

## 0. Bottom line

**Verdict: REJECT two parts of what CLA-184 promoted, CONFIRM two, and move three items to shadow with fixed tests. Nothing here is a live change; each item needs Blaine's yes.**

| Item | Result | Verdict |
|---|---|---|
| R1 `p_joint = min(model, mid)` | The rollback monitor never trips (11 of 11 windows pass), but the monitor compares against the wrong benchmark. Against the plain mid, `min(model, mid)` is identical in NBA and NHL and **worse in NCAAB in all six windows**: Brier +0.0039 (date-clustered SE 0.0003) on 6,225 legs asked 90c+, +0.0041 (SE 0.0009) on the forward window alone. It under-claims NCAAB 90c+ legs by 3.0 to 4.4 pp in every ask band (ratios 3.7 to 9.0) | **Reject the `min`. Use the tight mid** (R1') |
| R2 clause `p_joint ≥ 0.89` | The 1,943 NCAAB legs it drops (ask 90c+, tight, model under 89%) hit **92.6% against a 91.9c mid** (+0.7 pp, SE 0.5). The model said 83.3%. The clause removes 31% of the NCAAB 90c+ pool for no gain | **Reject the clause.** Qualify on price only (R2') |
| R2 clause `ask ≥ 0.90` | Legs the model rates 90%+ but the market prices under 90c still hit at their mid (forward window: 78.6% at an 80.0c mid on 140 NCAAB NO spreads; 88.1% at 83.3c on 126 YES totals) | Confirmed |
| R2 clause `width ≤ 5c` | First test. Asks on quotes wider than 20c hit 44–45% against a 96–97c ask in NBA and NHL (104 legs) and 88.7% against 97.3c in NCAAB. At 6–10c the ask over-claims by 4.0 pp (SE 0.6) in NCAAB | Confirmed. Add: no bid means not priced |
| Alert "ratio above 1.25 on two consecutive 150+ slates" | **Never fires** in 13 eligible slates, in a month where ticket-leg slots missed 14% more often than their asks implied. Best pair: 1.29 then 0.80 | **Reject as specified** |
| Replacement: class-level alarm (A1) | Standardized miss excess by class and slate. Two alarms in 33 class-slates; the protected-floor alarm (Dec 21, z 3.7) confirmed two days later and the class then ran 1.36x its asks on 229 more legs. Thresholds were chosen after seeing the data | Shadow, forward test registered |
| New flag F5: reuse | A leg placed on 4+ tickets of a slate missed 1.27x and 1.26x its ask-implied rate in the two windows; legs on 1–3 tickets 1.00x and 1.06x. Date-level contrast −3.9 pp (SE 1.9), negative on 8 of 10 slates | Shadow (ratio 2.05, bar is 3.0) |
| G3 posted-multiple control (frozen Dec 16) | Holds on unseen fills: error 0.615 log units against 1.224 with no model; mean residual +0.13 (SE 0.07) | Confirmed |
| G3 three-sport discount | +0.08 (SE 0.10) on 41 forward fills. Absent again | Rejection confirmed |
| G3 same-game concentration | CLA-184 rejected it. On Dec 27–30 the slope on legs-per-game is negative in all four walk-forward folds and cuts forward error 7% (0.615 to 0.570). The gain is one day's new ticket type | **Rejection withdrawn; shadow** (owned by CLA-943's stack model) |
| F4 single-sport fill | 21 further fills on 2 days at +0.44 (SE 0.15). The test needs 60 fills on 10 days, and 12 of the 21 are one-leg-per-game NCAAB tickets | Not met; confounded |
| G1 no edge at the ask, G4 zero-prior-miss | No new graded slate exists under the seal. A last-10-games rebuild of G4 on placed legs gives +2.9 pp (SE 1.7) over 11 slates | Unchanged: no edge; G4 stays conditional |

Effect on the brief's segments, in one line each (detail in §6):

- **90%+ legs.** The probability to carry is the tight mid. It is within ±1.2 pp of the realized rate in 11 of 12 sport × ask-band cells (the twelfth is 27 NHL legs that all hit); `min(model, mid)` is 3.0–4.4 pp low in NCAAB. Using the mid keeps 1,943 more NCAAB legs in the pool at an unchanged hit rate for their price.
- **Protected floors.** The class alarm would have flagged `*PROT` YES under 96c on its first slate at scale (60 misses against 38.9 implied). Unique-leg ratio to Dec 26: 1.46 on 641 legs; 96c+ floors 83 of 83.
- **NO ceilings.** Calibrated to the ask as a class (313 misses against 329.4 implied on 2,573 legs). The reused ones (4+ tickets) ran 1.15x.
- **Tail totals.** NCAAB NO-total legs the model disliked hit 91.4% against a 91.1c mid (860 legs); the model's own 90%+ NO-totals hit 89.7% against 94.5c forward (156 legs). The price sorts them; the model does not.
- **Dabble.** No new graded slips (ledger ends Dec 11; the earlier extracts are no longer on disk). Nothing added. Slips stay exactly 16 legs.
- **Combo efficiency.** Posted multiple still sets the fill. Legs-per-game is now a second variable to log.
- **Auditing.** Replace the slate-ratio alert with the class alarm and report misses both per unique leg and per ticket slot: 61% of December's per-slot excess came from weighting toward reused legs.

---

## 1. Data, method, limits

### 1.1 Panels

| Panel | Rows | Dates | File |
|---|---|---|---|
| Tracked legs, last pregame quote (ask, bid, mid, raw model `mp1`, production calibrated `cp1`, result) | 32,100 (NBA 15,095; NCAAB 14,605; NHL 2,400); 30,031 with width ≤ 5c | Dec 3–26, 22 dates | `CLA-781_scripts/g781.jsonl` |
| Unique placed legs per slate (ask, calibrated p, result, tickets carrying the leg) | 5,032 leg-slates, 9,790 ticket slots (NBA 3,309; NHL 816; NCAAB 634; NFL 261; NCAAF 12; MLB 0) | Dec 1–26, 17 slates | built here: `CLA-950_scripts/ul950.jsonl` from `research/loss_autopsy/legs_all.jsonl` |
| Combo fills, placement-time fields only | 84 pregame core-sport fills, Dec 27–30; 64 earlier fills (Dec 23–26) as training | Dec 23–30 | `CLA-943_scripts/tk943.jsonl` |
| Fill-leg slots, placement-time ask and bid | 1,566 unique legs placed Dec 27–30 | Dec 27–30 | `CLA-943_scripts/lg943.jsonl` |

CLA-184's own inputs (`CLA-103`, `CLA-173`, `CLA-175`, `CLA-079`, `CLA-053` extracts) are no longer on disk. The tracked panel used here is the larger CLA-781 universe over the same dates; it adds 2,069 wide-quote legs and about 3,000 tight ones. The placed-leg table was rebuilt from the ledger.

### 1.2 Method

- **Fixed rules, no fit.** R1, R1', R2, the alert and the frozen fill control are scored exactly as written on every date. Where "forward" is quoted for the tracked panel it means Dec 17–26, the same split CLA-184 used. The only fitted quantity is the legs-per-game slope in §4.3, fit on fills strictly before each test day.
- **Timing.** Quotes and model probabilities are the last pregame values in the panel. The reuse count is a build-time fact (how many tickets of that slate carry the leg). Outcomes are used for scoring only.
- **Errors.** Date-clustered ratio-estimator standard errors on every tracked-leg gap. Placed-leg z values use the binomial variance at the ask, unclustered; earlier work measured a game-level design effect of 1.1 to 1.9 at 90c+, so read a z of 3.7 as about 3.0–3.4.
- **Seal.** Placed legs: `date` before Dec 27 and no ticker with a date token of Dec 27 or later. Fills: only the two CLA-943 placement panels, which hold no settlement fields. No settlement, regrade or leg-grade row for a Dec 27+ game was parsed or printed.
- **Tools.** This runner refuses Python and DuckDB. Every number is from single-line `jq` programs, saved in `CLA-950_scripts/README.md`. No Python was written or run.

### 1.3 Limits

1. **No new graded slate.** The outcome windows are the ones CLA-184 saw (through Dec 26). What is new is the universe (wide quotes, legs the model disliked), the replays, and the Dec 27–30 price data. Claims G1 and G4 therefore cannot move.
2. **The Dec 27–30 fill window is four days**, and its informative cell (one leg per game) exists on Dec 29–30 only. CLA-943 analysed the same fills; §4 is a check of CLA-184's frozen numbers on them, not an independent sample.
3. **The class-alarm thresholds and the reuse cut (4+ tickets) are post hoc.** Both are scored here on the data that suggested them. They are shadow items with tests fixed in §7.5.
4. **Placed legs are selected and carry no bid** in the ledger, so placed-leg ratios are against the ask.
5. **NFL, NCAAF, MLB.** No tracked legs with model probabilities. Placed legs with a model at 90%+: NFL 63 (hit 92.1% against 92.4% model and 92.3c ask), NCAAF and MLB none. R1' is adopted there by default, as R1 was.
6. About 110 cells were examined (ledger in §8). Single cells at a ratio near 2 are expected by chance.

---

## 2. T1 and T2: the promoted rule against the monitor it was given

### 2.1 Rollback monitor replay

CLA-184 §8.4: "on each rolling 15 slates, the Brier score of `p_joint` on all priced candidate legs must not exceed the Brier of the raw model where one exists, and claimed − hit on `is_90` legs must stay inside ±1.5 pp. Two consecutive failing windows return the rule to shadow." Tight quotes only. Brier differences are `p_joint` minus the comparison (negative is better for `p_joint`).

| Sport | Window (15 slates) | Legs | vs raw model | vs production calibrated | **vs mid** | `is_90` legs | claimed − hit | mid − hit |
|---|---|---|---|---|---|---|---|---|
| NBA | Dec 3–22 | 11,190 | −0.00347 | +0.00003 | −0.00004 | 3,203 | −0.35 | −0.28 |
| NBA | Dec 4–23 | 12,518 | −0.00340 | +0.00004 | −0.00005 | 3,611 | −0.03 | +0.04 |
| NBA | Dec 5–25 | 12,911 | −0.00356 | +0.00004 | −0.00004 | 3,729 | −0.26 | −0.20 |
| NBA | Dec 6–26 | 13,561 | −0.00349 | +0.00006 | −0.00004 | 3,944 | −0.36 | −0.30 |
| NCAAB | Dec 3–17 | 9,389 | −0.00803 | −0.00777 | **+0.00275** | 3,001 | −1.33 | −0.34 |
| NCAAB | Dec 4–18 | 9,547 | −0.00889 | −0.00862 | **+0.00260** | 3,040 | −0.89 | +0.11 |
| NCAAB | Dec 5–19 | 9,838 | −0.00922 | −0.00884 | **+0.00271** | 3,127 | −0.77 | +0.24 |
| NCAAB | Dec 6–21 | 8,515 | −0.00974 | −0.00934 | **+0.00261** | 2,759 | −1.36 | −0.38 |
| NCAAB | Dec 7–22 | 9,442 | −0.00828 | −0.00819 | **+0.00255** | 3,123 | −1.06 | −0.09 |
| NCAAB | Dec 8–23 | 9,433 | −0.00811 | −0.00810 | **+0.00270** | 3,127 | −1.20 | −0.24 |
| NHL | Dec 3–26 | 2,346 | −0.00250 | −0.00013 | +0.00003 | 661 | −1.36 | −1.33 |

Reading:

- **The rollback test passes in 11 of 11 windows.** `p_joint` beats the raw model everywhere and the `is_90` gap never leaves ±1.5 pp (worst −1.36).
- **The test cannot see the problem.** Its benchmark is the raw model. Against the mid, `p_joint` is a tie in NBA and NHL (0.00005 or less) and loses by 0.0026–0.0028 in every NCAAB window. On `is_90` legs the mid is within ±0.4 pp in all ten NBA and NCAAB windows while `p_joint` under-claims NCAAB by 0.8–1.4 pp.
- One wording defect in the test: "raw model" is ambiguous. Read as the production calibrated probability, NBA fails all four windows by 0.00003–0.00006, which is noise. The monitor should name its benchmark.

Whole-panel Brier (tight quotes, all prices): NBA model 0.13328 / mid 0.13338 / `p_joint` 0.13334; NCAAB model 0.12762 / mid **0.11779** / `p_joint` 0.12056; NHL 0.13101 / 0.13085 / 0.13088. Date-clustered differences against the mid:

| Scope | NBA `p_joint` − mid | NCAAB `p_joint` − mid (SE) | NCAAB model − mid (SE) | NHL `p_joint` − mid |
|---|---|---|---|---|
| All tight legs (14,553 / 13,132 / 2,346) | 0.0000 | +0.0028 (0.0003) | +0.0098 (0.0012) | 0.0000 |
| Ask 90c+ (4,371 / 6,225 / 684) | 0.0000 | **+0.0039 (0.0003)** | +0.0043 (0.0004) | 0.0000 |
| Ask 90c+, Dec 17–26 (2,096 / 1,936 / 178) | +0.0001 | **+0.0041 (0.0009)** | +0.0048 (0.0011) | +0.0001 |

The forward-window ratio for NCAAB is 4.6 on six dates; on all 20 dates it is 13.

### 2.2 Calibration by ask band (tight quotes, ask 90c+, Dec 3–26)

| Sport | Ask band | Legs | Dates | Ask | Mid | `min(model, mid)` | Hit | Hit − mid (SE) | Hit − `min` (SE) | Brier mid | Brier `min` |
|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA | 90–92c | 1,860 | 18 | 90.96 | 90.17 | 90.07 | 90.97 | +0.80 (0.47) | +0.90 (0.47) | 0.08214 | 0.08212 |
| NBA | 93–94c | 1,084 | 18 | 93.49 | 92.64 | 92.57 | 93.17 | +0.53 (0.60) | +0.61 (0.60) | 0.06359 | 0.06358 |
| NBA | 95–96c | 777 | 18 | 95.46 | 94.56 | 94.51 | 93.56 | −0.99 (0.95) | −0.94 (0.95) | 0.06013 | 0.06012 |
| NBA | 97c+ | 650 | 18 | 97.58 | 96.46 | 96.42 | 96.15 | −0.31 (0.60) | −0.27 (0.60) | 0.03702 | 0.03703 |
| NCAAB | 90–92c | 1,531 | 20 | 91.10 | 89.83 | 86.24 | 89.22 | −0.60 (0.80) | **+2.98 (0.81)** | 0.09618 | 0.10050 |
| NCAAB | 93–94c | 1,300 | 20 | 93.47 | 92.15 | 88.68 | 93.08 | +0.92 (0.69) | **+4.39 (0.75)** | 0.06456 | 0.06861 |
| NCAAB | 95–96c | 1,072 | 20 | 95.52 | 94.26 | 90.40 | 93.38 | −0.88 (0.65) | **+2.98 (0.62)** | 0.06163 | 0.06547 |
| NCAAB | 97c+ | 2,322 | 20 | 98.17 | 96.85 | 93.90 | 97.67 | +0.83 (0.43) | **+3.77 (0.42)** | 0.02279 | 0.02630 |
| NHL | 90–92c | 354 | 15 | 90.93 | 90.12 | 90.09 | 91.24 | +1.13 (0.94) | +1.16 (0.94) | 0.08007 | 0.08011 |
| NHL | 93–94c | 213 | 14 | 93.44 | 92.48 | 92.46 | 93.43 | +0.94 (1.97) | +0.97 (1.97) | 0.06156 | 0.06157 |
| NHL | 95–96c | 90 | 14 | 95.23 | 94.15 | 94.11 | 93.33 | −0.82 (2.84) | −0.78 (2.85) | 0.06211 | 0.06215 |
| NHL | 97c+ | 27 | 7 | 97.33 | 95.74 | 95.68 | 100.0 | +4.26 | +4.32 | 0.00186 | 0.00190 |

The mid is inside ±1.2 pp of the realized rate in 11 of 12 cells (the twelfth is 27 NHL legs that all hit). `min(model, mid)` is 3.0–4.4 pp low in all four NCAAB bands.

Pooled over the 6,225 NCAAB legs: mid 93.70, `min(model, mid)` 90.32, hit 93.89. In joint terms the `min` **understates** a 16-leg NCAAB product by 46% and a 60-leg product by about 10x. CLA-184 found the raw model overstating its own 90%+ legs by 10x over 60 legs. Both errors come from the same source: the NCAAB model disagrees with the price in both directions and the price is right each time.

### 2.3 The legs R2 drops (T2, first clause)

Ask 90c+, width ≤ 5c. "Kept" has `min(model, mid) ≥ 0.89`; "model-disliked" has it below 0.89, so R2 refuses the 90%+ label.

| Sport, group | Window | Legs | Dates | Ask | Mid | Model-side `p_joint` | Hit | Hit − mid (SE) | Hit − `p_joint` (SE) |
|---|---|---|---|---|---|---|---|---|---|
| NCAAB kept | Dec 3–16 | 2,915 | 14 | 95.79 | 94.40 | 93.40 | 94.89 | +0.49 (0.71) | +1.48 (0.69) |
| NCAAB kept | Dec 17–23 | 1,367 | 6 | 95.83 | 94.79 | 93.79 | 93.64 | −1.16 (0.82) | −0.16 (0.82) |
| **NCAAB model-disliked** | Dec 3–16 | 1,374 | 14 | 93.23 | 91.79 | 83.48 | 92.58 | +0.79 (0.51) | **+9.10 (0.36)** |
| **NCAAB model-disliked** | Dec 17–23 | 569 | 6 | 93.16 | 92.08 | 82.75 | 92.62 | +0.54 (1.20) | **+9.87 (1.33)** |
| NBA kept | all | 4,215 | 18 | 93.50 | 92.64 | 92.57 | 92.88 | +0.25 (0.40) | +0.31 (0.40) |
| NBA model-disliked | all | 156 | 17 | 90.08 | 88.78 | 88.35 | 89.10 | +0.32 (3.06) | +0.75 (3.04) |
| NHL kept | all | 661 | 15 | 92.62 | 91.71 | 91.68 | 93.04 | +1.33 (1.21) | +1.36 (1.21) |
| NHL model-disliked | all | 23 | 9 | 90.09 | 88.70 | 88.46 | 78.26 | −10.4 (7.8) | −10.2 (7.8) |

NCAAB model-disliked legs by class (all dates): spread NO 597 legs, mid 93.2, model 81.4, hit 94.1; spread YES 140, 93.6 / 79.4 / 96.4; **total NO 860, 91.1 / 84.3 / 91.4**; total YES 299, 90.4 / 87.6 / 90.6; moneyline 47, 93.6 / 80.7 / 95.7. Every class sits on its mid and 7 to 17 pp above the model.

So the `p_joint ≥ 0.89` clause discards 1,943 of 6,225 NCAAB legs (31%) that are as well calibrated to their price as the legs it keeps. They hit 92.6% because they are priced at 91.9c, not because of anything the model saw. In NBA the clause touches 156 legs and in NHL 23; neither sample says anything.

The other half of R2 holds. Legs with model 90%+ that the price floor drops (tight; asked under 90c, plus a handful asked exactly 90c with a mid under 89c), forward window: NCAAB spread NO 140 legs, mid 80.0, hit 78.6; spread YES 27, 79.3 / 77.8; total YES 126, 83.3 / 88.1; total NO 31, 84.9 / 93.5. In training: 311, 81.6 / 80.7; 40, 78.4 / 70.0; 243, 84.1 / 79.0; 61, 86.8 / 88.5. They hit at their price, far below the model's 93%.

### 2.4 Quote width (T2, second clause)

All legs asked 90c+, by width of the last pregame quote. CLA-184's panel had nothing wider than 5c.

| Sport | Width | Legs | Dates | Ask | Mid | Hit | Hit − ask (SE) | Hit − mid (SE) |
|---|---|---|---|---|---|---|---|---|
| NBA | ≤ 2c | 3,614 | 18 | 93.2 | 92.5 | 92.9 | −0.28 (0.42) | +0.42 (0.42) |
| NBA | 3–5c | 757 | 18 | 94.4 | 92.6 | 92.1 | −2.29 (1.32) | −0.56 (1.31) |
| NBA | 6–10c | 59 | 12 | 94.5 | 90.9 | 94.9 | +0.46 (4.03) | +3.97 (4.07) |
| NBA | 11–20c | 22 | 9 | 95.6 | 88.5 | 95.5 | −0.14 (4.54) | +6.91 (4.52) |
| NBA | 21c+ | 73 | 9 | 95.8 | 55.3 | **43.8** | **−52.0 (6.8)** | −11.5 (6.8) |
| NCAAB | ≤ 2c | 3,229 | 20 | 94.9 | 94.1 | 94.3 | −0.58 (0.39) | +0.24 (0.39) |
| NCAAB | 3–5c | 2,996 | 19 | 95.1 | 93.3 | 93.4 | −1.66 (0.44) | +0.15 (0.44) |
| NCAAB | 6–10c | 638 | 18 | 96.2 | 92.6 | 92.2 | **−3.99 (0.56)** | −0.46 (0.53) |
| NCAAB | 11–20c | 184 | 16 | 96.8 | 89.2 | 95.1 | −1.70 (1.33) | +5.86 (1.45) |
| NCAAB | 21c+ | 151 | 17 | 97.3 | 75.0 | 88.7 | −8.56 (4.64) | +13.7 (3.6) |
| NHL | ≤ 2c | 538 | 15 | 92.3 | 91.5 | 92.8 | +0.49 (1.25) | +1.22 (1.26) |
| NHL | 3–5c | 146 | 13 | 93.5 | 91.9 | 91.8 | −1.73 (1.54) | −0.11 (1.52) |
| NHL | 21c+ | 31 | 6 | 97.5 | 58.1 | **45.2** | **−52.3 (3.1)** | −13.0 (3.5) |

- The shortfall against the ask is about half the width through 10c, so the mid stays calibrated there (NCAAB 6–10c: −0.46, SE 0.53, 638 legs).
- Beyond 10c the mid stops being a probability. In NCAAB the truth lies between mid and ask. In NBA and NHL an ask of 96–97c on a quote wider than 20c hit **44–45%** (104 legs): these are stale asks on legs the market has abandoned, and they are the worst legs in the panel.
- The 5c limit is confirmed as the line for a 90%+ label. A 6–10c quote can still be priced at its mid in the audit; a wider one cannot be priced at all.

The ledger of Dec 27–30 placements shows why this matters now (prices only, unique legs):

| Sport | Tight (≤ 5c) | Wide (> 5c) | No bid | Of those asked 90c+: tight / wide / no bid |
|---|---|---|---|---|
| NBA | 861 | 72 (mean 6.5c) | 9 | 652 / 61 / 0 |
| NCAAB (Dec 29–30) | 194 | 15 (mean 16.1c) | **168** | 178 / 15 / **75** |
| NHL | 152 | 0 | 0 | 109 / 0 / 0 |
| NFL | 79 | 2 | 0 | 46 / 1 / 0 |
| NCAAF | 14 | 0 | 0 | 5 / 0 / 0 |

152 of the 1,142 legs placed at 90c+ on Dec 27–30 (13%) fail the quote clause: 77 wide and 75 with no bid at all, all 75 of them NCAAB on Dec 29. CLA-184's fallback "if no bid is on file, mid = ask − 0.01" would have treated those 75 as 90%+ legs. The tracked panel has no no-bid legs, so that fallback is untested; given what stale asks did above, it should be withdrawn.

**T1/T2 verdict.** Reject `min(model, mid)` in favour of the tight mid. Reject the `p_joint ≥ 0.89` clause. Keep `ask ≥ 0.90` and `width ≤ 5c`, and treat a missing bid as unpriced. Add the mid as a named benchmark in the monitor.

---

## 3. T3: the post-mortem alert

### 3.1 Replay of the alert as written

Unique placed legs per slate (one row per ticker and side per slate, earliest ask). Expected misses = Σ(1 − ask). z uses the binomial variance at the ask.

| Slate | Unique legs | Expected at ask | Realized | Ratio | z | `*PROT` YES under 96c: legs, expected, realized |
|---|---|---|---|---|---|---|
| Dec 1 | 49 | 13.7 | 12 | 0.88 | −0.5 | — |
| Dec 2 | 370 | 74.3 | 70 | 0.94 | −0.5 | — |
| Dec 3 | 389 | 63.9 | 61 | 0.95 | −0.4 | — |
| Dec 4 | 96 | 16.8 | 21 | 1.25 | +1.0 | — |
| Dec 8 | 367 | 46.6 | 60 | **1.29** | +2.0 | — |
| Dec 9 | 7 | 0.6 | 1 | 1.59 | +0.5 | — |
| Dec 10 | 284 | 28.7 | 23 | 0.80 | −1.1 | — |
| Dec 11 | 167 | 16.9 | 21 | 1.24 | +1.0 | — |
| Dec 12 | 215 | 28.0 | 31 | 1.11 | +0.6 | — |
| Dec 16 | 455 | 50.3 | 47 | 0.93 | −0.5 | — |
| Dec 17 | 159 | 41.0 | 41 | 1.00 | 0.0 | — |
| Dec 18 | 271 | 30.7 | 31 | 1.01 | +0.1 | — |
| Dec 21 | 784 | 95.4 | 116 | 1.22 | +2.1 | 285, 38.9, **60** |
| Dec 22 | 82 | 7.8 | 9 | 1.15 | +0.4 | 18, 2.5, 2 |
| Dec 23 | 639 | 56.6 | 67 | 1.18 | +1.4 | 109, 10.8, 17 |
| Dec 25 | 302 | 41.1 | 28 | 0.68 | −2.0 | 59, 7.1, 8 |
| Dec 26 | 396 | 47.7 | 56 | 1.17 | +1.2 | 170, 20.2, 29 |
| **All** | **5,032** | **660.1** | **695** | **1.05** | | 641, 79.5, **116** |

(z is from the unrounded pass; the Dec 8, Dec 21 and Dec 25 values printed there are 1.96, 2.11 and −2.04.)

The alert needs a ratio above 1.25 on two consecutive slates of 150+ legs. Thirteen slates qualify. One exceeds 1.25 (Dec 8, 1.29); the next qualifying slate is 0.80. **The alert never fires.** In the same month every ticket-level audit showed a loss: 1,396 misses against 1,224.1 implied over 9,790 ticket-leg slots (ratio 1.14), and two all-hit tickets in the month where the asks implied about eight (CLA-796's count on the same ledger).

Two reasons it stays silent:

1. **It pools classes.** The December excess is one class. `*PROT` YES under 96c ran 116 misses against 79.5 implied. Everything else together ran 579 against 580.6.
2. **It counts each leg once while tickets do not.** Per unique leg the excess is +0.69 pp; per ticket slot it is +1.76 pp. See §3.3.

### 3.2 Class-level replay

Standardized excess `z = (misses − Σ(1 − ask)) / sqrt(Σ ask·(1 − ask))` per class and slate, cells with 40+ unique legs. 33 cells (NO ceilings 14, unprotected YES props 11, protected floors under 96c 4; three line cells and one 96c+ protected cell, all with |z| under 1, are not shown).

| Class | Slates (40+ legs) | z by slate, in date order |
|---|---|---|
| NO ceilings | 14 | −1.0, +0.4, +0.3, −0.1, −1.3, +1.0, +0.7, −1.2, 0.0, +0.8, 0.0, +0.5, **−3.0**, −0.4 |
| Unprotected YES props | 11 | −0.6, 0.0, −1.2, **+3.8** (Dec 8: 31 misses on 119 legs, 17.0 implied), −0.1, 0.0, +0.9, −0.6, 0.0, −0.5, +0.8 |
| `*PROT` YES under 96c | 4 | **+3.7** (Dec 21), +2.0 (Dec 23), +0.4 (Dec 25), +2.1 (Dec 26) |

A rule of the form "ALERT at z ≥ 3.0 on 100+ unique legs; CONFIRMED when the class's next slate of 50+ legs shows z ≥ 1.5" gives:

| Alarm | Fired | Next class slate | Confirmed | What followed |
|---|---|---|---|---|
| Unprotected YES props | Dec 8 (z 3.8) | Dec 10: z −0.1 | No | The next seven slates: 69 misses against 69.4 implied on 551 legs. A one-day event |
| `*PROT` YES under 96c | Dec 21 (z 3.7), the first slate the class was used at scale | Dec 23: z 2.0 | **Yes, Dec 23** | Dec 25–26: 37 misses against 27.3 implied on 229 legs (ratio 1.36; hit 83.8% against an 88.1c ask). Protected floors at 96c+ in the same month: 83 of 83 |

Two alerts, one confirmation, no false confirmation in 33 class-slates. The thresholds were set after looking at this table, so this is a description of the rule's behaviour on its design data, not a test of it. Under the null, 33 cells would produce 0.04 values of z ≥ 3; two appeared, and both stay near 3.1 after a 1.2x deflation for clustering.

By class over the month, unique legs against ticket slots:

| Class | Unique legs | Expected | Realized | Ratio (unique) | Ticket slots | Ratio (slot-weighted) |
|---|---|---|---|---|---|---|
| NO ceilings | 2,573 | 329.4 | 313 | 0.95 | 5,169 | 1.00 |
| Unprotected YES props | 1,162 | 189.9 | 201 | 1.06 | 1,784 | 1.18 |
| `*PROT` YES under 96c | 641 | 79.5 | 116 | **1.46** | 1,803 | **1.58** |
| `*PROT` YES 96c+ | 83 | 2.0 | 0 | 0.00 | 273 | 0.00 |
| Totals, spreads, moneylines: NO side | 476 | 47.7 | 50 | 1.05 | 655 | 1.09 |
| Totals, spreads, moneylines: YES side | 97 | 11.6 | 15 | 1.29 | 106 | 1.30 |
| All | 5,032 | 660.1 | 695 | 1.05 | 9,790 | 1.14 |

By sport (unique, then slot-weighted): NBA 1.03 / 1.16; NHL 0.99 / 1.02; NCAAB 1.20 / 1.21 (634 legs); NFL 1.17 / 1.26 (261 legs); NCAAF 2 misses on 12 legs.

The slot-weighted class ratios (1.58, 1.18, 1.00) are the class haircuts CLA-796 published (1.58, 1.20, 0.99). They are ticket-weighted quantities. A per-leg probability should use the unique-leg ratio; a per-ticket miss forecast should use the slot-weighted one. Mixing them double counts.

### 3.3 Reuse: the legs we placed most often missed most

`ntk` = number of tickets on that slate carrying the leg.

| Tickets carrying the leg | Unique legs | Expected | Realized | Ratio | z |
|---|---|---|---|---|---|
| 1 | 3,130 | 427.9 | 434 | 1.01 | +0.3 |
| 2–3 | 1,302 | 162.7 | 173 | 1.06 | +0.9 |
| 4–7 | 477 | 55.6 | 65 | 1.17 | +1.4 |
| 8 or more | 123 | 13.9 | 23 | **1.65** | +2.7 |

| | Dec 1–16: legs, slates, ratio | Dec 17–26: legs, slates, ratio |
|---|---|---|
| 4+ tickets | 247, 5, **1.27** | 353, 6, **1.26** |
| 1–3 tickets | 2,152, 10, 1.00 | 2,280, 7, 1.06 |

Within class (all dates): NO ceilings 1.15 on 331 reused legs against 0.92 on 2,242 others (hit − ask −1.8 pp, SE 2.2, against +1.0, SE 0.7); unprotected YES props 1.52 (67 legs) against 1.03; protected floors under 96c 1.51 (172) against 1.44. Date-level contrast (reused minus other, hit − ask, the 10 slates with 10+ legs in both groups): **−3.9 pp (SE 1.9)**, negative on 8 of 10 slates, −3.6 pp weighted by reused legs.

The sign is the same in both windows and in all three large classes. The ratio is 2.05, under the bar of 3.0, and the 4-ticket cut was chosen here. My reading of the mechanism, not tested: a leg lands on many tickets because the builder ranks it first, and the ranking favours legs whose model number most exceeds the price; §2 shows that gap carries no information, so the most-reused legs are the most over-rated ones. It goes to shadow as flag F5.

**T3 verdict.** Reject the slate-ratio alert. Shadow the class alarm (A1) and the reuse flag (F5). Report every miss ratio twice: per unique leg and per ticket slot.

---

## 4. T4: fill prices on unseen fills (Dec 27–30, prices only)

"Keep" = product of leg asks divided by the fill price, as in CLA-184. Control = CLA-184's posted-multiple table frozen on fills to Dec 16 (0.971 under 25x, 0.691 at 25–100x, 0.716 at 100–300x, 0.616 at 300–1,000x, 0.447 at 1,000–3,000x, 0.084 above). Residual = log keep minus log control. 84 pregame core-sport fills.

### 4.1 The frozen control and CLA-184's three adjustments

| Predictor (all frozen on fills to Dec 16) | Forward error, RMS log keep, 84 fills |
|---|---|
| No model (keep = 1) | 1.224 |
| Posted-multiple control | **0.615** |
| + sport-count adjustment (+0.120 / +0.087 / −0.193) | 0.627 |
| + leg-count adjustment | 0.619 |
| + legs-from-one-game adjustment (+0.139 / +0.071 / −0.223) | **0.583** |

| Group | Fills | Days | Median keep | Median posted | Residual vs control (SE) |
|---|---|---|---|---|---|
| All | 84 | 4 | 0.751 | 537x | +0.127 (0.066) |
| Dec 27 | 28 | 1 | 0.747 | 557x | 0.000 (0.123) |
| Dec 28 | 15 | 1 | 0.571 | 374x | −0.112 (0.116) |
| Dec 29 | 36 | 1 | 0.794 | 950x | **+0.346 (0.101)** |
| Dec 30 | 5 | 1 | 0.910 | 5x | −0.017 (0.035) |
| 1 sport | 21 | 2 | 0.376 | 1,787x | +0.442 (0.150) |
| 2 sports | 22 | 4 | 0.571 | 413x | −0.075 (0.078) |
| 3 or more sports | 41 | 4 | 0.822 | 374x | +0.075 (0.096) |
| At most 3 legs from one game | 30 | 2 | 0.959 | 950x | **+0.477 (0.103)** |
| 4–6 from one game | 9 | 3 | 0.791 | 72x | +0.093 (0.057) |
| 7 or more from one game | 45 | 3 | 0.490 | 651x | −0.099 (0.087) |

Standard errors are per fill, not per day; with four days they are too small by an unknown factor.

- **The control holds.** It halves the error of no model and its level is within 0.13 of the forward fills.
- **Three-sport discount: gone again.** +0.08 where training said −0.19. Using it makes the forward error worse. CLA-184's rejection stands.
- **Same-game concentration: the opposite of CLA-184's forward result.** On Dec 17–26 the term added error (0.555 against 0.537). On Dec 27–30 it removes error (0.583 against 0.615), and tickets with at most 3 legs from any one game kept 96% of a 950x posted multiple.

### 4.2 What changed: a ticket type that did not exist before Dec 29

| Posted multiple | Legs per game under 1.5: fills, median keep (days) | Legs per game 3+: fills, median keep (days) |
|---|---|---|
| under 100x | 11, **1.045** (Dec 29–30) | 6, 0.814 (Dec 27–29) |
| 100–1,000x | 6, **1.142** (Dec 29) | 23, 0.712 (Dec 27–29) |
| 1,000x and up | 13, 0.357 at a median 9,326x (Dec 29) | 17, 0.278 at a median 2,515x (Dec 27–29) |

The 30 low-concentration fills are all from Dec 29–30 and 27 of them carry NCAAB legs (NCAAB returned to Kalshi tickets on Dec 29). Before that date nearly every ticket stacked several legs per game, so CLA-184's fills had almost no spread in this variable and its null was a null of range, not of effect.

### 4.3 Walk-forward test of a legs-per-game term

For each test day, fit on every earlier fill from Dec 23 (64, 92, 107, 143 fills): residual = a + b·ln(legs per game), and the interaction form residual = a + b·ln(legs per game)·max(ln posted − ln 20, 0).

| Test day | Train fills | Slope b (additive) | Control | + level refit | + legs-per-game | + interaction |
|---|---|---|---|---|---|---|
| Dec 27 | 64 | −0.170 | 0.641 | 0.646 | 0.656 | 0.650 |
| Dec 28 | 92 | −0.129 | 0.448 | 0.465 | 0.437 | 0.435 |
| Dec 29 | 107 | −0.148 | 0.692 | 0.677 | **0.562** | 0.620 |
| Dec 30 | 143 | −0.252 | 0.072 | 0.146 | 0.439 | 0.302 |
| **Pooled (84)** | | | **0.615** | 0.613 | **0.570** | 0.587 |
| Legs per game under 1.5 (30) | | | 0.732, mean error +0.477 | 0.713 | 0.604, mean error +0.176 | 0.659 |
| Legs per game 1.5+ (54) | | | 0.539, mean error −0.067 | 0.549 | 0.549, mean error −0.136 | 0.544 |

The slope is negative in all four folds (−0.13 to −0.25 per unit of ln legs-per-game) and the pooled forward error falls 7%. It helps on two days of four. On Dec 30 it badly hurts five tickets posted near 5x, where the control was already right: a concentration discount has no business applying to a 5x ticket, and the additive form applies it anyway. CLA-943 (same fills, this morning) fitted a form that is zero under 20x posted, and CLA-944 (also this morning) reports the stacking cost as ln(posted) × ln(legs per game) with one-per-game tickets paid in full under 1,000x; that interaction is the form to carry. This section's contribution is narrower: CLA-184's frozen numbers say the same thing CLA-943's model says, and CLA-184's "does not replicate" verdict on same-game concentration should no longer be cited.

### 4.4 Flag F4 (single-sport fill)

CLA-184's test: 60 further single-sport fills on 10 days, mean residual at least +0.10 with a lower bound above 0. So far: 21 fills on 2 days, mean +0.442 (SE 0.150). By sport: NBA-only 9 fills (Dec 27 and 29), +0.262, median 7 legs per game, 538x; NCAAB-only 12 fills (Dec 29), +0.577, median **1.0 leg per game**, 17,212x. Not met on count or days, and the larger half of the effect is the legs-per-game variable measured in the control's crude top bucket. F4 should be retired in favour of the legs-per-game log once that has 10 days.

**T4 verdict.** Control confirmed. Sport count rejected again. Same-game concentration moved from rejected to shadow. Nothing in this section changes a leg's hit rate.

---

## 5. T5: claims and flags that cannot move yet

| Item | CLA-184 status | New evidence in this pass | Status now |
|---|---|---|---|
| G1 no edge at the ask | Confirmed | None possible (no new graded slate). Tight tracked legs at 90c+ sit on the mid in all 12 cells of §2.2, which is the same statement | Confirmed |
| G2 raw model overstates; use the price | Confirmed; `min(model, mid)` promoted | §2: the price alone is better than the `min` | Confirmed, form corrected to R1' |
| G3 fill falls with sport count and concentration | Posted multiple only | §4 | Posted multiple, plus legs per game in shadow |
| G4 zero-prior-miss NO legs | Conditional only | Rebuilt on placed NBA NO ceilings from the ledger's last-10-games reach rate (ask 80c+, 10+ prior games): Dec 1–16 **+3.11 pp (SE 2.19)**, 273 legs, 7 slates; Dec 17–25 **+2.30 (SE 1.97)**, 84 legs, 4 slates; pooled +2.92 (SE 1.67), 357 legs, 11 slates. Reached-at-least-once: −0.25 (1.77) then −3.65 (5.39). Same sign twice, ratio 1.75, placed (selected) legs, same dates CLA-184 saw with a 20-game window | Conditional only; F1 open |
| F1 zero-reach ceiling | Shadow: 25 further slates, 800 legs | 0 further graded slates | Open |
| F2 NHL points NO | Shadow: 20 slates, 400 legs | 0 further graded slates. Tight NHL NO at 90c+, Dec 17–26: 97.7% against 93.2c on 172 legs, 4 dates | Open |
| F3 protected-floor haircut | Shadow | §3.2: unique-leg ratio 1.46 on 641 legs; 96c+ 83 of 83. Later briefs measured the twin directly (CLA-948 this morning: 85% of tracked `*PROT` legs join to a twin; CLA-945: the under-96c shortfall is steady on 5 slates) | Superseded by the 96c rule and the class alarm |
| F4 single-sport fill | Shadow: 60 fills, 10 days | §4.4 | 21 of 60 fills, 2 of 10 days; confounded; retire |

---

## 6. The brief's priority segments

| Segment | Evidence in this pass | Does the corrected rule raise hit rate or calibration? |
|---|---|---|
| 90%+ legs (tracked, tight) | 11,280 legs asked 90c+: mid within ±1.2 pp in 11 of 12 sport × band cells. `min(model, mid)` 3.0–4.4 pp low in NCAAB | **Calibration: yes** (NCAAB Brier −0.0039). Hit rate: unchanged at a given price; pool 31% larger in NCAAB |
| Protected star floors (`*PROT` YES) | Under 96c: 116 misses on 641 unique legs against 79.5 implied (hit 81.9% against 87.6c). 96c+: 83 of 83 (97.6c). Class alarm fires on the first slate | **Hit rate: yes, through class choice.** The alarm is how the audit would have surfaced it on Dec 21 instead of after Dec 26. `*PROT` stays on every YES prop |
| NO ceilings | Placed: 313 misses on 2,573 against 329.4 (hit 87.8% against 87.2c). Tracked NBA NO at 90c+: −0.99 pp then +0.22 pp against the ask. Reused ceilings −1.8 pp against others +1.0 pp | Calibration already good. F5 is the only lead. On a capped rung, switch player; a tighter rung on the same player is not a substitute |
| Tail-total boosters (NCAAB, tracked) | NO totals at 90c+, tight: model-disliked 860 legs hit 91.4% at a 91.1c mid; model-liked forward 156 legs hit 89.7% at a 93.3c mid. All NO totals forward: 90.3% against a 92.0c mid on 390 legs | **Selection: use the price, not the model.** The forward shortfall (−1.8 pp on 390 legs, 6 dates) is the weakest cell in §2 and worth a watch line |
| Tail totals and lines (placed) | NO side 50 misses on 476 against 47.7; YES side 15 on 97 against 11.6 (ratio 1.29) | YES-side line legs remain the weak side, as in CLA-184 |
| Right-tail breakouts | Not 90%+ legs; no claim in the topic concerns them | No test |
| Dabble 16-leg slips | No graded slip after Dec 11; extracts gone | No change. Exactly 16 legs; price each at the Dabble no-vig number |
| Combo multiplier efficiency | Control holds; one-leg-per-game tickets kept 1.05 and 1.14 of posted under 1,000x | Log legs per game. No rule yet |
| Pre-bet and post-mortem audit | Slate alert silent all month; class alarm and dual weighting specified | Yes: §7 |

---

## 7. Implementable specification (supersedes CLA-184 §8.1–8.4 where they differ)

### 7.1 Feature definitions

| Name | Definition | Change from CLA-184 |
|---|---|---|
| `ask`, `bid` | Own-side best ask and bid in dollars at decision time | same |
| `width` | `ask − bid`; null when there is no bid | null instead of assuming 1c |
| `priced` | `bid is not null and width ≤ 0.05` | a missing bid is now unpriced |
| `mid` | `(ask + bid) / 2` when a bid exists, else null | no `ask − 0.01` fallback |
| `p_leg` | **R1'.** `mid` when `priced`. For a `*PROT` YES leg, `min(mid, twin_mid)` when the standard twin is priced. Null otherwise | the model no longer enters |
| `p_audit` | For audit sums only: `mid` when `width ≤ 0.10`; `ask − 0.05` otherwise, flagged `UNPRICED` | new |
| `is_90` | **R2'.** `priced and ask ≥ 0.90 and mid ≥ 0.89`. Existing class rules still apply on top (protected floors 96c+) | `p_joint ≥ 0.89` replaced by `mid ≥ 0.89` |
| `model_gap` | `model_p − mid`, logged only | was an input, now a log field |
| `ntk` | Number of tickets in the current wave carrying this ticker and side | new |
| `f5_reuse` | `ntk ≥ 4` | new, shadow |
| `lpg` | Ticket legs divided by distinct games on the ticket | new, shadow |
| `exp_miss_ticket` | `Σ (1 − p_audit)` over the ticket's legs | uses `p_audit` |
| `exp_miss_unique`, `exp_miss_slot` | Per slate and class: `Σ (1 − ask)` over unique legs, and `Σ ntk·(1 − ask)` | new |
| `z_class` | `(misses − exp_miss_unique) / sqrt(Σ ask·(1 − ask))` on unique graded legs of a class on a slate | new |

Classes for the monitor: `PROT_YES_LT96`, `PROT_YES_96`, `YES_PROP`, `NO_CEIL`, `LINE_NO`, `LINE_YES`. A `*PROT` market is identified by the series suffix, never by a substring of the ticker.

### 7.2 Thresholds

| Rule | Value | Evidence |
|---|---|---|
| Probability in parlay math | `p_leg` (tight mid) | §2.1, §2.2 |
| 90%+ label | `is_90` | §2.3, §2.4 |
| Quote width for the label | 5c; audit may price to 10c | §2.4 |
| No bid | unpriced, cannot be a 90%+ leg | §2.4 (untested directly; conservative) |
| Class alarm | ALERT: `z_class ≥ 3.0` on 100+ unique legs. CONFIRMED: next slate of that class with 50+ legs has `z_class ≥ 1.5` | §3.2, post hoc |
| On CONFIRMED | Pre-bet audit prints the class's running unique-leg ratio beside every ticket holding that class. No block, no stake change | shadow |
| Reuse flag | `ntk ≥ 4`, logged | §3.3, post hoc |
| Monitor benchmark | Brier of `p_leg` against Brier of the **mid-free alternatives named explicitly**: raw model, production calibrated, and `min(model, mid)` | §2.1 |
| Exposure cap reached on a ceiling | switch player; never a tighter rung on the same player | standing rule |

### 7.3 Pseudocode

```
for each candidate leg L at decision time t (six core sports only):
    L.width  = L.ask - L.bid          if L.bid is not None else None
    L.priced = L.width is not None and L.width <= 0.05
    L.mid    = (L.ask + L.bid) / 2    if L.bid is not None else None
    anchor   = L.mid
    if L.is_prot_yes and twin(L).priced:
        anchor = min(anchor, twin(L).mid)
    L.p_leg  = anchor if L.priced else None
    L.is_90  = L.priced and L.ask >= 0.90 and L.mid >= 0.89
    L.model_gap = L.model_p - L.mid   if both exist            # log only
    L.p_audit = L.mid if (L.width is not None and L.width <= 0.10) else L.ask - 0.05

build wave (unchanged construction rules):
    every YES player prop is its *PROT market; Protected Picks on
    a capped NO-ceiling rung -> next player, never a tighter rung on the same player
    for each ticket T:  T.lpg = len(T.legs) / len({game(L) for L in T.legs})
    for each leg:       L.ntk = number of tickets in the wave carrying (ticker, side)

pre-bet audit per ticket T:
    T.exp_miss = sum(1 - L.p_audit for L in T.legs)
    T.n_unpriced_90 = count(L for L in T.legs if L.ask >= 0.90 and not L.priced)
    print exp_miss, n_unpriced_90, count(L.ntk >= 4), T.lpg
    for each class with state CONFIRMED: print "class running R x its asks over N legs"
    never block on a shadow item

post-mortem per slate, after grading (Dec 27+ only once unsealed):
    U = unique graded legs (ticker, side), earliest ask
    for each class C with >= 40 legs in U:
        e = sum(1 - ask);  v = sum(ask * (1 - ask));  k = misses
        z = (k - e) / sqrt(v)
        if z >= 3.0 and n >= 100:            state[C] = ALERT
        elif state[C] == ALERT and n >= 50:  state[C] = CONFIRMED if z >= 1.5 else CLEAR
    report ratio per unique leg (k / e) and per slot (sum ntk*miss / sum ntk*(1 - ask))
    report reuse contrast: mean(hit - ask | ntk >= 4) - mean(hit - ask | ntk < 4)
    monitor: Brier(p_leg) vs raw model, production calibrated, and min(model, mid), rolling 15 slates
```

No prototype Python was written. The runner cannot execute it, and earlier unexecuted ports in this folder family carried defects. The `jq` programs that produced every table are in `CLA-950_scripts/README.md` and are the reference.

### 7.4 Shadow output schema

One JSON object per leg per wave, appended to a dated JSONL file (suggested path `research/claude_architect/shadow/cla950_legs_YYYY-MM-DD.jsonl`; not created):

```json
{
  "schema": "cla950.gap_audit.v1",
  "ts": "2026-12-31T15:58:02-08:00",
  "slate": "2026-12-31",
  "wave": "D31_W1",
  "ticket_tag": "D31_W1_250X",
  "ticket_stake_usd": 2.50,
  "ticket_n_legs": 41,
  "ticket_n_games": 9,
  "ticket_lpg": 4.56,
  "ticket_posted_multiple": 251.7,
  "ticket_keep_pred_ctl": 0.716,
  "ticket_exp_miss_audit": 4.6,
  "ticket_n_unpriced_90": 0,
  "market": "KXNBAREBPROT-26DEC31BOSNYK-NYKJHART3-6",
  "side": "yes",
  "sport": "nba",
  "cls": "PROT_YES_LT96",
  "ask": 0.94, "bid": 0.91, "width": 0.03, "mid": 0.925,
  "priced": true,
  "twin_mid": 0.92,
  "p_leg": 0.92,
  "p_audit": 0.925,
  "is_90": true,
  "model_p": 0.951, "model_gap": 0.026,
  "p_joint_cla184": 0.92,
  "ntk": 6, "f5_reuse": 1,
  "class_state": "CONFIRMED", "class_ratio_unique": 1.46, "class_n_unique": 641,
  "graded": null, "y": null, "fill_price": null, "keep": null
}
```

One row per class per slate goes to a summary file after grading: `{slate, cls, n_unique, exp_miss_unique, miss_unique, z_class, ratio_unique, n_slots, ratio_slot, state_before, state_after, reuse_n, reuse_gap_pp, other_gap_pp}`. Stakes are dollars. `p_joint_cla184` is kept for one month so the two rules can be compared on the same legs.

### 7.5 Promotion criteria (fixed now, before any Dec 27+ result is opened)

| Item | Promote when | Kill when |
|---|---|---|
| R1' (tight mid in place of `min(model, mid)`) | Evidence in hand: forward-window ratio 4.6 on six NCAAB dates, 13 on twenty, zero cost in NBA and NHL. It changes a displayed probability and a pool filter, not a bet. Ask Blaine for the change to shadow and audit math. Forward confirmation: on the first 1,000 tight NCAAB legs asked 90c+ after Dec 26, Brier(mid) ≤ Brier(`min`) and \|mid − hit\| ≤ 1.5 pp | Brier(mid) worse than Brier(`min`) by more than its date-clustered SE on that sample |
| R2' (drop the model clause) | Same sample: model-disliked legs (model under 89%, ask 90c+, tight) hit within 2.0 pp of their mid on 300+ legs | They hit more than 3.0 pp under their mid |
| A1 class alarm | 20 further graded slates; at least 3 ALERTs; at least two thirds of CONFIRMED alarms followed by a class ratio of 1.15 or more over the next 200 unique legs; at most 1 false CONFIRMED per 20 class-slates. Use: an audit line only | Fewer than half of CONFIRMED alarms persist |
| F5 reuse flag | 15 further slates with 10+ legs in both groups; forward-only date-level contrast of −2.0 pp or lower with a ratio of 3.0 or more. Use: cap on how many tickets a leg may sit on, proposed to Blaine | Forward contrast above −1.0 pp after 15 slates |
| Legs-per-game price term | Owned by CLA-943's stack model; this brief only logs `lpg` and the frozen control | — |
| CLA-184 slate-ratio alert | Withdrawn | — |
| F4 | Retire when `lpg` has 10 fill days | — |

Live code and live tickets stay as they are until Blaine says otherwise. Any promotion also needs the single-contract paper test and the untouched holdout the standing orders require.

### 7.6 Registered forecast for the sealed slates (inputs are placement prices only)

Unique legs placed Dec 27–30, from `lg943.jsonl`. "Alarm at" is the smallest miss count giving that z.

| Cell | Unique legs | Expected at ask | SD | Forecast | z ≥ 1.5 at | z ≥ 3.0 at |
|---|---|---|---|---|---|---|
| `*PROT` YES under 96c, Dec 27 | 218 (106 reused 4+) | 21.5 | 4.38 | 31.3 (frozen 1.46) | 29 | 35 |
| `*PROT` YES under 96c, Dec 28 | 131 (100 reused) | 16.1 | 3.66 | 23.4 | 22 | 28 |
| `*PROT` YES under 96c, Dec 29 | 87 (9 reused) | 7.8 | 2.66 | 11.4 | 12 | 16 |
| `*PROT` YES under 96c, Dec 27–30 | 437 | 45.4 | 6.30 | 66.3 | 55 | 65 |
| Legs on 4+ tickets, Dec 27–30 | 645 | 59.9 | 7.22 | 75.5 (frozen 1.26) | 71 | 82 |
| Legs on 1–3 tickets, Dec 27–30 | 921 | 92.8 | 8.98 | 95.6 (frozen 1.03) | 107 | 120 |
| All legs, Dec 27 | 459 | 41.1 | 6.08 | — | 51 | 60 |
| All legs, Dec 28 | 311 | 31.9 | 5.23 | — | 40 | 48 |
| All legs, Dec 29 | 772 | 77.5 | 8.15 | — | 90 | 102 |
| NCAAB, Dec 29 (first slate back) | 371 (168 with no bid) | 40.8 | 5.85 | 49.0 (frozen placed 1.20) | 50 | 59 |

Predictions, to be scored once and not re-cut:

- **P1.** Protected floors under 96c on Dec 27–30 realize at least 55 misses (ratio 1.21 or more). Refuted at 45 or fewer.
- **P2.** The reused-leg ratio exceeds the other-leg ratio by at least 0.10.
- **P3.** The CLA-184 slate alert stays silent: it needs 52+ misses on Dec 27 and 40+ on Dec 28, or 40+ on Dec 28 and 97+ on Dec 29.
- **P4.** Of the Dec 29–30 NCAAB legs, the 194 tight ones hit within 2 pp of their mid; no forecast is made for the 168 without a bid, and their result is the first evidence on the no-bid rule.

The same numbers are in `CLA-950_scripts/sealed_forecast_dec27_30.json`.

---

## 8. Multiple-testing ledger

Full ledger: `CLA-950_scripts/multiple_testing_ledger.jsonl`. Counts of cells looked at:

| Family | Cells | Stated before looking? | Result |
|---|---|---|---|
| R1 against mid (3 sports × 3 scopes, 12 band cells, 11 windows) | 32 | Yes (CLA-184's monitor; the mid benchmark added here before running) | Reject `min`; NCAAB only |
| R2 model clause (8 group cells, 5 NCAAB classes) | 13 | Yes | Reject clause |
| Width (13 band cells) | 13 | Yes (clause was in CLA-184) | Confirmed |
| Slate alert replay | 1 rule, 17 slates | Yes | Rejected: silent |
| Class alarm | 33 class-slates; thresholds chosen after | **No** | Shadow |
| Reuse | 4 buckets, 4 window cells, 11 class cells, 1 contrast | **No** (found while reconciling 1.05 with 1.14) | Shadow |
| Fill control and adjustments | 5 predictors, 11 groups | Yes (frozen in CLA-184) | Control confirmed; concentration re-opened |
| Legs-per-game walk-forward | 2 forms × 4 folds | Form taken from CLA-943 | Shadow |
| G4 last-10 rebuild | 5 cells | Yes | Conditional only |
| Placed model-90%+ by sport | 7 cells | Yes | No information |

About 110 cells. The two rejections of CLA-184's rule rest on ratios of 4.6 to 20 and do not depend on which cell is read. The two post hoc items are the ones at risk and both are shadow.

---

## 9. Open items

1. **No-bid legs.** 168 NCAAB legs went onto Dec 29 tickets without a bid on file. The tracked panel cannot say how such legs behave. P4 is the first evidence. Until then the builder should not count them as 90%+ legs.
2. **Why the NCAAB model disagrees downward on 31% of 90c+ legs.** Model 83% against a 92c mid on 1,943 legs is a model defect worth a builder's hour: these are mostly NO totals (860) and NO spreads (597). I did not look for the cause.
3. **Reuse mechanism.** The winner's-curse reading in §3.3 is untested. A direct test is whether `model_gap` at build time predicts `ntk`; the ledger has the fields.
4. **Clustering of placed-leg z values.** They use binomial variance. A game-clustered version would shrink them 5–30%; the class alarm thresholds should be re-derived on clustered z before promotion.
5. **NFL, NCAAF, MLB.** Still no tracked panel with model probabilities. R1' is adopted by default there.
6. **Dabble.** No graded slip since Dec 11 is readable and the earlier leg extracts have been removed from disk. A pass on Dabble needs the slip ledger restored first.
7. **CLA-184 references elsewhere.** Memory and later briefs cite "`min(model, mid)` holds" and "same-game concentration does not replicate". Both should now be read with §2 and §4.

---

## Appendix. Files written

- `research/claude_architect/reports/CLA-950_scripts/README.md` — the `jq` programs, inputs and golden values.
- `…/ul950.jsonl` — 5,032 unique placed legs per slate, Dec 1–26 (ask, calibrated p, result, class, tickets carrying the leg, last-10 reach rate).
- `…/a1_monitor_by_date.jsonl` — per sport and date Brier sums and `is_90` sums for the rollback replay.
- `…/a2_r2_by_class.jsonl`, `…/a3_groups_cse.jsonl` — R2 group tables by class and window, with date-clustered errors.
- `…/sealed_forecast_dec27_30.json` — §7.6.
- `…/multiple_testing_ledger.jsonl` — §8.

No production file was read for editing, no daemon touched, nothing committed.
