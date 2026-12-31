# CLA-915: Walk-forward validation, pass 4 — shot-attempt-to-SOG conversion, blocked and missed shots (NHL-01)

**Author:** Claude Architect (Chief Quant & Pre-Live Auditor). **Written:** December 30, 2026, 4:32–4:50 AM PT.
**Status:** research only. No bets, no RFQs, no production edits, no git, no database opened. Every input is a JSON/JSONL extract or a JSON prediction file dated before December 27, 2026; the December 27+ holdout stays sealed (each script drops rows dated 2026-12-27 or later).
**Scripts and outputs:** `research/claude_architect/reports/CLA-915_scripts/` (README there). All numbers below come from those scripts, run with `python3` + numpy on small extracts (seconds each; no heavy compute, nothing offloaded).

## Executive summary

1. **Verdict: reject for promotion in all four leg classes** (90%+ floors, protected floors, NO ceilings, tail-total boosters). About 100 cells were scored this pass; none passes the standing bar (forward t ≥ 3.0) once dates are the cluster.
2. The only surviving idea from nine earlier briefs, the forwards' blocked-share tilt (`NHL_BLOCKED_VOLUME_TILT` v2, CLA-520), was re-run as a **daily-refit expanding walk-forward with date-clustered errors** (19 test dates, 2,708 forward rows). It lowers Brier by 23.1 ± 13.7 ×10⁻⁵ on 1+ SOG (t −1.69) and 37.5 ± 15.4 on 2+ (t −2.43). CLA-520's t of about −2.7 to −3.0 came from two fixed folds and player clustering; the direction holds, the strength does not reach 3.0.
3. **At 90%+ the tilt does nothing measurable.** Forward 1+ floors at production p ≥ 0.90: 272 legs, 91.9% hit vs 92.9% predicted; high vs low blocked-share tercile +1.75 ± 4.08 pp. SOG NO 3+ ceilings at p ≥ 0.90: 588 legs, 91.5% vs 93.2% predicted; tercile gap −3.3 ± 2.7 pp (right sign, t −1.25). NO 4+ ceilings: 1,565 legs, 95.1% vs 95.7%; gap −0.5 ± 1.0 pp.
4. **New mechanism finding:** a player-level placebo shows the persistent (between-player) part of blocked share is worth nothing (ΔBrier +8.6 / −2.0 ×10⁻⁵). The gain comes from each player's *recent drift* in blocked share (slope 1.07 ± 0.42 vs 0.24 ± 0.16 for the early-season level). The tilt is a regression-to-mean patch for a production model that counts SOG instead of attempts. The durable fix belongs inside the model (attempt-based volume input), not in a leg rule.
5. **New lead, shadow only (L915-1):** on 191 Kalshi points NO ceilings for forwards with pre-game mid ≥ 0.90 (Dec 7–26), high blocked-share forwards hit 33 of 38 (86.8%) against 61 of 63 (96.8%) for low. Gap −10.3 ± 6.4 pp (t −1.6; player-level permutation p 0.03 one-sided). It rests on five misses, and the leg class is already banned from live tickets, so it is an audit tag only.
6. **Dabble 16-leg proxy:** picking the 16 most confident SOG claims per slate with and without the tilt gives 15.0 of 16 both ways on 17 slates (13 legs swapped each way, 12 of 13 hit on both sides). No slip-accuracy gain.
7. **Tail-total boosters:** no new games exist on disk before the holdout since CLA-149's 369-game rejection, so that verdict stands unchanged.
8. **Production-model observation worth passing on:** the production SOG pmf under-predicts defencemen at every rung in the test window (1+ 70.9% realised vs 67.1% predicted, n 1,383). A simple recalibration is worth more there (−134 ± 73 ×10⁻⁵) than any conversion feature.
9. **Data incident:** the raw NHL play-by-play folder `research/nhl/cos050_cos051_2026-12-22/phys/pbp` held 600 files at about 4:36 AM PT and was empty by 4:37 AM (directory mtime 04:37). This session ran only `ls` and read-only Python against it. The planned raw rebuild (`pbp915.py`) therefore did not run, and `f_blk` is taken from CLA-520's extract unverified against raw events.

---

## 1. What earlier briefs settled, and what this pass adds

| Brief | Settled | Not repeated here |
|---|---|---|
| CLA-149 (pass 1) | Count gain is attempt volume plus opponent block rate; own conversion adds nothing to an attempts model; tail totals rejected on 369 games (`cla-149_…md:21`, `:429-452`) | Tail-total terciles |
| CLA-239 | `LOWCONV_CEILING` faded by fold and on Dec 26 | Conversion-ratio flags |
| CLA-334 / CLA-428 | No venue prices NHL SOG at 85c+; 0 of 118 NHL tickets rescuable by shot rules | Ticket post-mortems |
| CLA-520 | Only blocked share, forwards, vs production: −32 ± 12 (1+), −50 ± 18 (2+) ×10⁻⁵ on two folds; spec v2 and forward test F520-1 (`cla-520_…md:258-270`, `:336`) | Cross-sport analogs |
| CLA-613 | In-game shot state is null for SOG, goals, points, totals | Live gates |

New in pass 4:

- **T1** daily-refit expanding walk-forward, nine arms, production logit as offset, date- and player-clustered errors, rungs 1+ to 4+.
- **T2** bucket tables at 90%+ for SOG floors and (first time, from the full production pmf) SOG NO 3+ / NO 4+ ceilings, split by walk-forward blocked-share tercile.
- **T3** two placebo tests (row-level and player-level permutation) and an anchor/drift split.
- **T4** a 16-leg slip-selection proxy.
- **T5/T7** sub-period stability and a power calculation.
- **K1** first join of the as-of blocked share to the Kalshi tracker-universe NHL legs with the pre-game mid (CLA-781 `g781.jsonl`), including a mid-offset walk-forward.

## 2. Data, features and method

### 2.1 Inputs (all read-only)

| File | Rows | Content |
|---|---|---|
| `CLA-520_scripts/nhl_j520.jsonl` | 8,113 (8,092 after `mt` filter) | Skater-games Oct 22–Dec 21, 35 slate dates. Production v3 SOG `q` = [P(1+), P(2+)] from the last file generated before puck drop (`gen < st` checked: 0 violations), outcomes `y` = [1+, 2+, 3+, 4+], as-of `f_blk`, `f_acc`, `f_hi`, games `n`, group F/D |
| `CLA-520_scripts/nhl_d26.jsonl` | 394 | Dec 26 rows with CLA-520's frozen constants |
| `data/predictions/nhl_2026-*.json` (42 files, dates ≤ Dec 21) | — | Full production SOG pmf, keyed by `generated` + `athlete_id` + `event_id`. All 8,092 panel rows matched; P(1+) agrees to 10⁻⁶ on every row |
| `CLA-781_scripts/g781.jsonl` | 2,400 NHL legs (all `KXNHLPTS`) | Kalshi tracker universe: last pre-tip mid `m`, ask `a1`, result `y` |
| `CLA-436_scripts/boxtok.json` | — | Ticker token → NHL player id |

Panel split: 5,374 forward rows and 2,718 defence rows. Test window: the 19 panel dates after the Nov 15 cut, which are Nov 16–19, 21–24, 28, Dec 7–12, 16–18 and 21 (2,708 F, 1,383 D). Dec 26 is scored separately with CLA-520's frozen constants.

### 2.2 Feature definitions (as built by CLA-499/507/520; not rebuilt here, see §9)

- `f_blk` = Σ blocked attempts / Σ all attempts, season to date, strictly before the game (raw, no shrinkage). League forward mean 0.218.
- `f_acc` = shrunk on-net share of unblocked attempts minus league. `f_hi` = shrunk share of misses that went high/wide minus league.
- Walk-forward terciles of `f_blk`: cuts are the 1/3 and 2/3 quantiles of the same position group on all earlier dates.
- Fixed cuts 0.185 / 0.25 (frozen by CLA-520 for forwards) are used only for the Kalshi join in §6.

### 2.3 Arms (refit on every test date from all earlier dates, per position group and rung)

| Arm | Formula |
|---|---|
| A0 | production `q` |
| A1 | σ(a + b·logit q) |
| A2 / A3 / A8 | A1 + c·(`f_blk` / `f_acc` / `f_hi`, centred on the training mean) |
| A4 | A1 + `f_blk` + `f_acc` |
| A5 | σ(logit q + a + c·`f_blk`) (slope on the production logit fixed at 1) |
| A6 | clip(q + 0.5·B·(`f_blk` − mean), 0.005, 0.995), B = OLS slope of (y − q) on `f_blk` in training. This is the CLA-520 v2 spec with a daily refit |
| A7 | A6 at full strength |

Scoring: Brier and log loss; paired ΔBrier against A0 with cluster-robust standard errors by date (primary) and by player. ×10⁻⁵ units throughout.

## 3. T1 — daily-refit walk-forward against the production pmf

Forwards (n 2,708, 19 dates):

| Arm | 1+ Brier | Δ vs prod | t (date) | t (player) | 2+ Brier | Δ vs prod | t (date) | t (player) |
|---|---|---|---|---|---|---|---|---|
| A0 production | 0.17191 | — | — | — | 0.21997 | — | — | — |
| A1 recalibrated | 0.17213 | +21.6 ± 22.9 | 0.94 | 1.12 | 0.22012 | +14.3 ± 41.3 | 0.35 | 0.36 |
| A2 recal + `f_blk` | 0.17160 | −31.3 ± 33.8 | −0.93 | −1.00 | 0.21945 | −52.6 ± 52.7 | −1.00 | −1.17 |
| A3 recal + `f_acc` | 0.17227 | +35.6 ± 31.5 | 1.13 | 0.88 | 0.21996 | −1.6 ± 89.7 | −0.02 | −0.02 |
| A4 recal + both | 0.17170 | −21.2 ± 52.1 | −0.41 | −0.46 | 0.21921 | −76.5 ± 109.7 | −0.70 | −0.96 |
| A5 offset + `f_blk` | 0.17166 | −24.9 ± 28.2 | −0.88 | −0.95 | 0.21916 | −81.8 ± 42.1 | −1.94 | −2.04 |
| **A6 half tilt (v2 spec)** | 0.17168 | **−23.1 ± 13.7** | **−1.69** | −2.08 | 0.21960 | **−37.5 ± 15.4** | **−2.43** | −2.81 |
| A7 full tilt | 0.17154 | −37.5 ± 27.6 | −1.36 | −1.70 | 0.21932 | −65.5 ± 30.7 | −2.13 | −2.48 |
| A8 recal + `f_hi` | 0.17207 | +16.0 ± 46.1 | 0.35 | 0.34 | 0.21979 | −18.0 ± 50.0 | −0.36 | −0.35 |

Defencemen (n 1,383): A1 recalibration alone −134.1 ± 72.7 on 1+ (t −1.84). A5 reaches −220.1 ± 73.4 (t −3.00) against production, but against the recalibrated baseline it is −86.0 (t −1.96): most of that cell is the intercept. On 2+, every `f_blk` arm is within ±1 SE of zero (A6 +1.2 ± 28.2).

Higher rungs from the full pmf, half tilt (A6):

| Group | Rung | Base rate | Mean q | Δ Brier | t (date) |
|---|---|---|---|---|---|
| F | 3+ | 24.3% | 23.5% | −12.0 ± 8.4 | −1.43 |
| F | 4+ | 11.0% | 11.0% | +0.1 ± 0.6 | 0.17 |
| D | 3+ | 17.1% | 14.9% | +0.3 ± 5.7 | 0.06 |
| D | 4+ | 7.0% | 5.9% | +1.2 ± 0.8 | 1.42 |

Reading (verified facts):

- The half-strength tilt improves forwards on 1+, 2+ and 3+ and has the smallest error of any arm, but its date-clustered t is −1.7, −2.4 and −1.4. Nothing reaches −3.0.
- `f_acc` and `f_hi` add nothing out of sample (A3, A8), confirming CLA-520.
- Recalibrating the production pmf hurts forwards and helps defencemen: production is level for forwards and low for defencemen at every rung (1+ 70.9% vs 67.1%, 2+ 37.3% vs 34.2%, 3+ 17.1% vs 14.9%, 4+ 7.0% vs 5.9%).
- The `f_blk` coefficient is positive in all 19 folds for both groups and both rungs (logit scale 0.66–1.39 for forwards). As CLA-904 found for rebounds, a stable fold sign is not evidence of forward value; the defence rows have the same stable sign and no gain.

Dec 26 with CLA-520's frozen constants (half strength): forwards −28.2 (1+) and −79.2 (2+) ×10⁻⁵ on 257 rows, same sign. Defencemen +327.9 / +265.4 on 132 rows, so the forwards-only restriction is correct.

## 4. T2 — bucket tables for 90%+ legs

### 4.1 SOG 1+ floors (YES), forwards, test window

| Production p | n | Mean p | Hit | Gap | Brier | Tilted arm A6: n / hit / gap |
|---|---|---|---|---|---|---|
| 0.80–0.85 | 424 | 82.4% | 83.3% | +0.8 pp | 0.1388 | 424 / 82.5% / +0.1 |
| 0.85–0.90 | 432 | 87.4% | 87.0% | −0.3 pp | 0.1121 | 417 / 87.5% / +0.2 |
| 0.90–0.95 | 215 | 92.1% | 90.2% | −1.9 pp | 0.0883 | 223 / 91.5% / −0.7 |
| 0.95+ | 57 | 95.8% | 98.2% | +2.4 pp | 0.0180 | 53 / 98.1% / +2.0 |

By walk-forward blocked-share tercile:

| Slice | n | Hit | Low T1 (n, hit) | Mid T2 | High T3 | T3 − T1 residual | t (date) |
|---|---|---|---|---|---|---|---|
| F, p ≥ 0.90 | 272 | 91.9% | 79, 91.1% | 134, 91.8% | 59, 93.2% | +1.75 ± 4.08 pp | 0.43 |
| F, 0.85–0.90 | 432 | 87.0% | 145, 84.1% | 150, 86.0% | 137, 91.2% | +6.82 ± 4.84 pp | 1.41 |
| F, all | 2,708 | 74.8% | 894, 72.9% | 1,071, 74.3% | 743, 77.8% | +6.84 ± 3.22 pp | 2.12 |
| F, 2+ all | 2,708 | 46.8% | 894, 44.6% | 1,071, 45.8% | 743, 50.7% | +8.22 ± 2.71 pp | 3.03 |
| D, p ≥ 0.90 | 47 | 100% | 4, 100% | 39, 100% | 4, 100% | — | — |
| D, all 1+ | 1,383 | 70.9% | 476, 66.8% | 528, 74.6% | 379, 70.7% | +7.06 ± 2.85 pp | 2.48 |

Reclassification across 0.90 by the half tilt (forwards, 1+): 20 legs promoted, 20 hit; 16 demoted, 14 hit (87.5%); 256 unchanged, 92.2%. Direction is right; the counts are too small to matter (a 0.90 floor pool changes by 36 legs in 19 slates).

Dec 26: 33 forward floors at p ≥ 0.90, 30 hit (90.9%).

**Finding:** the blocked-share effect lives in the middle of the distribution (p 0.60–0.90). At 90%+ floors the production pmf is already within 2 pp and the feature does not sort hits from misses.

### 4.2 SOG NO ceilings from the full pmf (new)

The production pmf almost never rates NO 2+ at 90% (4 forward and 9 defence rows in 19 dates), so graded 90%+ ceilings are NO 3+ and NO 4+.

Forwards:

| Claim | Production p | n | Mean p | Hit | Gap | Brier | Brier with tilt |
|---|---|---|---|---|---|---|---|
| NO 3+ | 0.85–0.90 | 396 | 87.7% | 88.1% | +0.5 | 0.1043 | 0.1042 |
| NO 3+ | 0.90–0.93 | 298 | 91.5% | 88.9% | −2.5 | 0.0992 | 0.0991 |
| NO 3+ | 0.93–0.96 | 210 | 94.3% | 91.9% | −2.4 | 0.0748 | 0.0744 |
| NO 3+ | 0.96–0.98 | 71 | 96.7% | 100% | +3.3 | 0.0011 | 0.0013 |
| NO 3+ | 0.98+ | 9 | 98.2% | 100% | +1.8 | 0.0003 | 0.0004 |
| NO 4+ | 0.85–0.90 | 401 | 87.7% | 86.5% | −1.2 | 0.1166 | 0.1166 |
| NO 4+ | 0.90–0.93 | 309 | 91.5% | 90.6% | −0.9 | 0.0856 | 0.0856 |
| NO 4+ | 0.93–0.96 | 428 | 94.6% | 94.2% | −0.4 | 0.0549 | 0.0549 |
| NO 4+ | 0.96–0.98 | 461 | 97.1% | 96.3% | −0.8 | 0.0357 | 0.0357 |
| NO 4+ | 0.98+ | 367 | 98.8% | 98.6% | −0.1 | 0.0134 | 0.0134 |

90%+ slices by blocked-share tercile:

| Slice | n | Hit | Mean p | T1 (n, hit) | T2 | T3 | T3 − T1 residual | t | Tilt Δ Brier on slice |
|---|---|---|---|---|---|---|---|---|---|
| F NO 3+ | 588 | 91.5% | 93.2% | 173, 93.1% | 197, 91.9% | 218, 89.9% | −3.32 ± 2.65 pp | −1.25 | −17.6 (t −1.15) |
| F NO 4+ | 1,565 | 95.1% | 95.7% | 526, 95.4% | 597, 94.3% | 442, 95.9% | −0.51 ± 1.02 pp | −0.50 | +0.5 (t 1.18) |
| D NO 3+ | 605 | 92.2% | 93.8% | 201, 92.0% | 201, 92.0% | 203, 92.6% | −0.05 ± 2.54 pp | −0.02 | +3.1 (t 0.36) |
| D NO 4+ | 1,153 | 96.7% | 96.7% | 406, 96.6% | 408, 96.3% | 339, 97.4% | +0.32 ± 1.65 pp | 0.19 | +0.7 (t 0.94) |

Reclassification across 0.90 on F NO 3+: 24 promoted (22 hit, 91.7%), 36 demoted (31 hit, 86.1%).

**Findings:**

- Production NO 3+ ceilings for forwards in the 0.90–0.96 band run about 2.5 pp hot (508 legs, 90.2% vs 92.7% predicted). The tilt removes almost none of it.
- High blocked-share forwards do miss NO 3+ ceilings more (89.9% vs 93.1%), the expected sign, at t −1.25.
- NO 4+ ceilings are calibrated to within 1 pp everywhere and the feature is inert.

## 5. T3 — is the signal real, and what is it?

### 5.1 Row-level permutation (shuffle `f_blk` among forwards within each date, 400 draws)

| Rung | Observed Δ Brier | Null mean ± SD | z |
|---|---|---|---|
| 1+ | −23.1 | +0.7 ± 4.0 | −5.9 |
| 2+ | −37.5 | +1.4 ± 5.7 | −6.8 |

This says the association between `f_blk` and the production residual is not row-level chance. It is **not** a valid significance test of forward value: the null breaks each player's persistent residual, and a shuffled feature yields a near-zero slope and therefore a near-zero tilt.

### 5.2 Player-level placebo (permute the between-player component across 465 forwards, keep each player's own deviations, 300 draws)

| Rung | Observed | Between-player component only | Null mean ± SD | One-sided p |
|---|---|---|---|---|
| 1+ | −23.1 | **+8.6** | −13.6 ± 14.4 | 0.21 |
| 2+ | −37.5 | **−2.0** | −5.0 ± 12.9 | 0.023 |

A feature made of each forward's average blocked share alone earns nothing. Random reassignment of who has which average still leaves a negative mean on 1+, because the within-player movement survives the shuffle. So "this player gets blocked a lot" is not a trait the market or model is missing; "this player has been blocked more than usual lately" is what the production rate misses. (The within-only arm scores −93 / −42, but it centres on a full-sample player mean and so leaks; it is reported only to show where the signal sits.)

### 5.3 Anchor / drift split (leak-free version of the same question)

Anchor = the forward's as-of `f_blk` on his last game before Nov 15 (n ≥ 8). Drift = current as-of `f_blk` − anchor. Test rows from Dec 1 on, which in this panel means Dec 7–21 (1,286 rows; SD anchor 0.067, SD drift 0.039; correlation −0.58). Residual regressed on both, date-clustered:

| Rung | Anchor slope | t | Drift slope | t |
|---|---|---|---|---|
| 1+ | 0.244 ± 0.159 | 1.53 | **1.066 ± 0.418** | 2.55 |
| 2+ | 0.344 ± 0.192 | 1.80 | 0.772 ± 0.410 | 1.88 |

Per unit, recent drift carries two to four times the early-season level. By games played the slope is stable (1+: 0.48, 0.42, 0.35 for under 15, 15–24, 25+ games; 2+: 0.69, 0.47, 0.43), so the effect is not an early-season artefact.

**Interpretation (hypothesis, consistent with CLA-149):** production projects SOG from past SOG. A forward whose recent attempts were blocked has depressed SOG relative to his attempt volume; blocked share reverts (split-half r 0.12, CLA-520), so SOG rebounds. The clean fix is an attempt-based volume input in the model. A leg-level tilt is a patch on that omission.

### 5.4 Sub-period stability (forwards, residual slope on `f_blk`, date-clustered)

| Window | Dates | Rows | 1+ slope (t) | 2+ slope (t) |
|---|---|---|---|---|
| Oct 22–Nov 14 | 16 | 2,666 | 0.110 (0.83) | 0.146 (1.40) |
| Nov 16–Nov 28 | 9 | 1,245 | 0.459 (1.09) | 0.434 (1.40) |
| Dec 7–Dec 12 | 6 | 999 | 0.459 (1.15) | 0.514 (1.10) |
| Dec 16–Dec 21 | 4 | 464 | 0.200 (1.08) | 0.791 (1.52) |

Positive in all eight cells, none above t 1.6. This is the opposite of the fade CLA-520 feared (M7), but four windows of t ≈ 1 are what a real effect of this size and a lucky null both look like. Defencemen flip sign in December (2+ slope −0.19 on Dec 7–12; 1+ slope −0.20 on Dec 16–21).

## 6. K1 — Kalshi points legs against the pre-game mid (new)

No venue prices NHL SOG at 85c+ (CLA-334), so the only priced 90%+ NHL player legs in the tracker universe are `KXNHLPTS`. Join: 2,400 NHL legs → 414 without a token match → 651 without an as-of feature (dates with no panel rows, such as Dec 22–25) → **1,335 joined** on 11 dates (Dec 7–12, 16–18, 21, 26). 1,301 are NO legs and 34 are YES, so there is **no NHL sample of 90%+ YES floors, protected or otherwise**. Assumption (not independently verified): `m` and `y` in `g781.jsonl` are on the leg's own side; the sample rows and the hit/mid levels are consistent with that.

Forwards, NO legs:

| Slice | n | Hit | Mean mid | Gap vs mid | Low `f_blk` < 0.185 | Mid | High ≥ 0.25 |
|---|---|---|---|---|---|---|---|
| All F NO | 967 | 84.7% | 81.6% | +3.1 pp | 312, 86.9% | 436, 85.1% | 219, 80.8% |
| mid ≥ 0.90 | 191 | 92.1% | 92.0% | +0.2 pp | **63, 96.8%** | 90, 91.1% | **38, 86.8%** |
| mid 0.85–0.90 | 241 | 88.0% | 87.5% | +0.5 pp | 78, 91.0% | 112, 86.6% | 51, 86.3% |
| D NO, mid ≥ 0.90 | 100 | 98.0% | 92.9% | +5.1 pp | — | 2 | 98, 98.0% |

Robustness of the mid ≥ 0.90 forward gap (`robust915.py`):

| Check | Result |
|---|---|
| One leg per player-date | Already true: 191 legs = 191 player-dates |
| T3 − T1 residual gap | −10.3 pp; SE 6.39 by date (t −1.61, 11 clusters), 6.50 by game (t −1.59, 56), 5.70 by player (t −1.81, 60) |
| Player-level permutation within date (3,000 draws) | p 0.029 one-sided, 0.053 two-sided |
| Slope with volume control (production P(1+ SOG)) and threshold | −0.97 ± 0.35 (t −2.7); blocked share and P(1+ SOG) correlate −0.06, so it is not a shot-volume proxy |
| Mid-offset expanding walk-forward (7 test dates, 123 legs) | Brier 0.05418 → 0.05310, Δ −107.8 ± 30.0 (t −3.59 on **seven** clusters) |
| By threshold | NO 2+ points: 42/43, 56/59, 19/23. NO 3+ points: 19/20, 26/31, 14/15 (not monotone) |
| By period | Dec 7–12: 31/33, 52/59, 17/21. Dec 16–21: 17/17, 17/17, 10/11. Dec 26: 13/13, 13/14, 6/6 |
| Per date | High tercile worse than the rest on 4 of 10 dates; its five misses fall on Dec 8, 10, 12 (two), 21 |
| Against the ask (ask ≥ 0.90) | Low 94.3% vs 92.6% ask (+1.7); mid 88.1% vs 92.3% (−4.2); high 89.5% vs 92.7% (−3.2); pooled 238 of 263 = 90.5% vs about 92.5% |
| Veto arithmetic | Pool 176/191 (92.1%); drop high tercile 143/153 (93.5%); low tercile only 61/63 (96.8%) |

**Reading:**

- The one cell above |t| 3 this pass is the seven-cluster walk-forward. The tercile test on the same legs is t −1.6 and the permutation p is 0.03–0.05. With roughly 100 looks in this report the Bonferroni bar is about |t| 3.5. It is a lead (L915-1), not a finding.
- It rests on five high-tercile misses, two of them on one night, and it appears only on the NO 2+ points rung.
- The leg class (player NO ceilings) is banned from live tickets by standing order, and as a class it lost about 2 pp to its ask here. So even a confirmed effect would only tag banned legs. Its useful life is as a post-mortem label and as a check on the mirror: if high blocked-share forwards beat points ceilings, their YES points rungs may be under-priced. The tracker holds 34 YES legs, so the mirror cannot be tested yet.
- Side observation, not a rule: defence points NO ceilings at mid ≥ 0.90 hit 98 of 100 against a 92.9% mid. CLA-431/432 studied that class on placed tickets; it stays banned.

## 7. T4, T7 and the remaining leg classes

**Dabble 16-leg proxy (T4).** For each of 17 slates with at least 40 priced skaters, take each skater's stronger claim (YES 1+ or NO 2+) and keep the top 16, once by production and once with the half tilt on forwards.

| | Hits per 16 | Leg accuracy | Perfect slips |
|---|---|---|---|
| Production | 15.00 | 93.75% | 7 of 17 |
| With tilt | 15.00 | 93.75% | 8 of 17 |

Mean difference 0.00 ± 0.09 legs. 13 legs swapped in and 13 swapped out; 12 of 13 hit on each side. Against Dabble's own prices, CLA-428's in-sample table points the other way (More legs with high blocked share hit 47% vs 77%), so there is no Dabble use.

**Power (T7).** Per-date ΔBrier sums for the half tilt on forwards: mean −0.033, SD 0.091 (1+); mean −0.053, SD 0.097 (2+). At these sizes a date-clustered t of 3.0 needs about **69 slate dates on 1+ and 30 on 2+**. The panel has 19 (20 with Dec 26).

**Protected star floors.** No NHL protected YES floor exists in any graded panel on disk (tracker NHL legs are 98% NO). Nothing to validate; the standing rule (every YES player prop must be a `*PROT` market) is untouched.

**Tail-total boosters.** CLA-149 rejected team conversion, block share and miss share for Over 8.5/9.5 and Under 3.5/4.5 on 369 games with walk-forward terciles. No pre-holdout games have been added since, the raw play-by-play folder is now empty (§9), and `CLA-613_scripts/gm.jsonl` (317 games with DraftKings totals) has no team ids for as-of features. Verdict unchanged: reject. Re-open only with team-keyed data for 150+ new games.

**Combo multiplier efficiency.** No rule from this family changes which legs enter a ticket, so there is no multiplier effect to report.

## 8. Verdict

| Use | Evidence this pass | Verdict |
|---|---|---|
| 90%+ SOG floors (model claims; Dabble More) | Tercile gap +1.75 ± 4.08 pp on 272 legs; reclassification 36 legs | **Reject** |
| Protected star floors (Kalshi YES) | No NHL sample | **Not testable; no change** |
| SOG NO ceilings 90%+ (model claims; Dabble Less) | NO 3+ gap −3.3 ± 2.7 pp; NO 4+ −0.5 ± 1.0 pp | **Reject** |
| Kalshi points NO ceilings 90%+ | −10.3 ± 6.4 pp, permutation p 0.03; banned class | **Shadow audit tag only (L915-1)** |
| Tail-total boosters | No new data since CLA-149 | **Reject (unchanged)** |
| Dabble 16-leg accuracy | 15.00 vs 15.00 of 16 | **Reject** |
| `NHL_BLOCKED_VOLUME_TILT` v2 as a model-side shadow | −23 / −37 ×10⁻⁵, t −1.7 / −2.4 date-clustered | **Keep in shadow under F520-1; no promotion** |
| `f_acc`, `f_hi`, combined conversion ratio | No gain in any arm | **Closed** |

Zero promotions. Multiple-testing count for this pass: 32 walk-forward arm cells (§3), 8 higher-rung cells, 18 tercile slices, 4 ceiling slices, 4 permutation cells, 10 anchor/drift and games-played cells, 8 sub-period cells, 18 Kalshi cells, about 100 in total. Cells at |t| ≥ 3.0: forwards 2+ all-rows tercile (3.03; the same rows as CLA-507/520, not new evidence), defence A5 vs production (−3.00; a recalibration intercept), Kalshi walk-forward (−3.59 on seven clusters).

**Recommendation on the family:** do not queue a pass 5 until at least 30 new graded slate dates are available under the forward-test rules. Ten briefs now agree on everything except the one model-side tilt, and that tilt needs dates, not more analysis of the same 19.

## 9. What could not be verified

- **Raw rebuild did not run.** `pbp915.py` was written to rebuild `f_blk` from raw play-by-play, reconcile it against CLA-520's extract, and test an as-of last-10-games "blocked surplus" feature. The source folder emptied between two of this session's commands (600 files at about 4:36 AM PT; 0 files, directory mtime 04:37). This session issued no delete or move. Cause unknown; another process (archive or cleanup) is the likely source. **The fleet owner should check whether the 600 files were archived or lost.** `data/raw/nhl_pbp` already holds only an `ARCHIVED_TO_DRIVE.md` note.
- `f_blk`, `f_acc`, `f_hi` are therefore taken from CLA-520's extract as built. CLA-520 reports spot agreement with CLA-499 on eight rows only.
- The leg-side reading of `m` and `y` in `g781.jsonl` is an assumption (§6).
- The token map misses 414 of 2,400 NHL legs, and 651 legs fall on dates without panel rows; the joined 1,335 are not a random sample of the tracker universe.
- The panel covers 35 slate dates only: Oct 22, Oct 28–Nov 5, Nov 7, 9–11, 13–14, 16–19, 21–24, 28, Dec 7–12, 16–18 and 21. Prediction files exist for 13 more dates in that span (Nov 6, 12, 15, 25, 27, 29, 30 and Dec 1–6), but CLA-507's join kept no rows for them (cause not checked here). No prediction file exists for Dec 13–15, 19–20 or 22–25.
- Nothing here is a forward test. All dates were visible to CLA-507/520 when the feature was chosen. F520-1 remains the only pre-registered forward test.

## 10. Implementable output

### 10.1 Model-side recommendation (for the production SOG model owner; needs Blaine's sign-off before any live change)

1. Replace or augment the SOG-rate volume input with an attempt-based input: `sog_rate_hat = attempts_rate × on_net_share_shrunk`, where blocked attempts count as attempts. CLA-149 measured the volume gain; §5 here shows the residual is recent blocked-shot drift.
2. Fix the defence level: defencemen run +1 to +4 pp above production at every rung on the 19 test dates (Nov 16–Dec 21). Test a position intercept first; it is worth more than any feature in this family.
3. Shrink NO 3+ confidence for forwards in the 0.90–0.96 band by about 2.5 pp (508 legs) pending more dates.

### 10.2 Shadow feature, unchanged from CLA-520 v2 (forwards only)

```
M_F = 0.2177; B1 = 0.242; B2 = 0.303; HALF = 0.5
eligible = pos == "F" and n_games >= 5 and attempts_to_date >= 10
q1_adj = clip(q1 + HALF*B1*(f_blk - M_F), 0.005, 0.995)
q2_adj = clip(q2 + HALF*B2*(f_blk - M_F), 0.005, 0.995)
```

Do not apply to defencemen (Dec 26: +328 ×10⁻⁵) or to rung 4+ (inert). Daily-refit slopes ended at 0.235 (1+) and 0.281 (2+) on Dec 21, within 8% of the frozen constants, so no refit is needed.

### 10.3 New shadow audit tag `NHL_BLK_PTS_NO_TAG` (L915-1; log only, never a ticket input)

```python
C_LO, C_HI = 0.185, 0.25          # frozen 2026-12-30, from CLA-520
def blk_pts_no_tag(leg, feat):
    # leg: Kalshi KXNHLPTS leg dict; feat: as-of row for (date, player)
    if leg["series"] != "KXNHLPTS" or leg["side"] != "no": return None
    if feat is None or feat["pos"] != "F" or feat["n_games"] < 5: return None
    if leg["mid_pretip"] < 0.90: return None
    f = feat["f_blk"]
    return "BLK_HI" if f >= C_HI else ("BLK_LO" if f < C_LO else "BLK_MID")
```

### 10.4 Shadow output schema (one JSON line per player-slate; append-only)

| Field | Type | Meaning |
|---|---|---|
| `slate_date` | str | PT date |
| `event_id`, `athlete_id` | str | NHL ids as in `data/predictions/nhl_*.json` |
| `pos_group` | "F" / "D" | |
| `generated` | str | Stamp of the prediction file used (must precede puck drop) |
| `n_games`, `att_to_date`, `blk_to_date` | int | Strictly prior counts |
| `f_blk` | float | `blk_to_date / att_to_date` |
| `q1`, `q2`, `q3`, `q4` | float | Production P(1+..4+ SOG) |
| `q1_adj`, `q2_adj` | float or null | §10.2; null when not eligible |
| `tercile_wf` | 0/1/2 | Walk-forward tercile (cuts from earlier dates) |
| `pts_no_tag` | str or null | §10.3, when a matching Kalshi leg exists |
| `pts_no_mid`, `pts_no_ask`, `pts_no_thr` | float or null | Pre-tip quote of that leg |
| `spec_version` | str | `"cla915-v1"` |
| Grading (filled after settlement by the auditor only) | | `sog`, `points`, `y1..y4`, `pts_no_result` |

### 10.5 Forward tests and promotion criteria

| ID | Hypothesis | Sample and scoring | Pass |
|---|---|---|---|
| F520-1 (amended scoring) | Half-strength tilt lowers Brier on forwards' 1+ and 2+ | ≥ 30 new slate dates after the holdout opens; daily constants frozen as in §10.2 | ΔBrier t ≤ −3.0 **date-clustered and player-clustered** on 2+; negative on 1+ and 3+; negative in each of three equal sub-periods |
| F915-1 | `BLK_HI` forwards miss points NO ceilings (mid ≥ 0.90) more than `BLK_LO` | ≥ 150 tagged legs in each of the two tails, ≥ 25 dates, cuts frozen | Residual gap ≤ −5 pp with date-clustered t ≤ −3.0 and permutation p ≤ 0.01; holds on thresholds 2 and 3 separately |
| F915-2 (mirror) | YES points rungs of `BLK_HI` forwards beat the mid | Needs a logged YES panel (tracker has 34) | Date-clustered t ≥ 3.0; `*PROT` markets only |
| F915-3 | Defence position intercept lowers production Brier | Same panel as F520-1 | t ≤ −3.0 date-clustered on 1+ and non-positive on 2+ |

Any pass goes to Maya for the six-gate audit, then to paper testing on single contracts, then to Blaine. Nothing here enters a live ticket, a Dabble slip or live model code before that.

### 10.6 Pre-bet and post-mortem auditing hooks

- **Pre-bet lint (log only):** if a pool contains a `KXNHLPTS` NO leg, the existing "no player NO ceiling" rule already blocks it. Add `pts_no_tag` to the receipt so blocked legs are graded for F915-1.
- **Post-mortem label:** for any missed NHL SOG claim (model or Dabble), record `f_blk`, `tercile_wf`, and attempts / blocked / missed in the game, so that a miss can be filed as "attempts but blocked" (61 of 68 missed 1+ floors in CLA-334) or "no attempts".
- **Model drift check:** weekly, recompute the defence residual at 1+ and the forward NO 3+ gap in the 0.90–0.96 band from this schema; alert at |gap| > 3 pp on 300+ rows.

## 11. Impact on the program targets

- **Protected star floors, right-tail breakouts:** no change. The only right-tail effect is the forwards' 2+ SOG tilt (+8.2 pp between terciles, model-relative), and no venue prices it at 85c+.
- **Independent tail-total and spread boosters:** no change; rejected again for lack of new data.
- **Dabble 16-leg accuracy:** no change (15.00 of 16 either way).
- **Combo multiplier efficiency:** no change.
- **Auditing:** one new log-only tag and three drift checks (§10.6).
- **Measured progress:** production 1+ floors for forwards at p ≥ 0.90 hit 91.9% (272 legs) and 0.95+ hit 98.2% (57 legs); NO 4+ ceilings at p ≥ 0.96 hit 97.3% (828 legs). The near-perfect band exists in the model's own claims at 0.96+; what is missing is a venue that pays for it, not a conversion feature.
