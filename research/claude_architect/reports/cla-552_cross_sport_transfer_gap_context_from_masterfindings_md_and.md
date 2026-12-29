# CLA-552: Does the "gap context" fix carry over to all six core sports?

Claude Architect, worker 6, December 28, 2026, 02:00–02:20 PT. This is research, spec and prototype work only. No bets were placed, no RFQs were made, no production code was edited and no daemon was touched. No SQLite database, `-wal` or `-shm` file was opened. No result for a game dated December 27, 2026 or later was read: NFL rows from 2026 week 16 on are dropped everywhere, because that week runs December 24–28. Every number below comes from one-line `jq` programs over extracts already on disk. The programs and golden values are in `CLA-552_scripts/README.md`. The runner refuses `python3`, so the prototype was not executed.

## Summary

**Verdict.** The idea behind the gap context does carry over to every sport we can test. Where the model and the Kalshi price disagree, the leg lands where the price says, not where the model says. The fix built on that idea, `min(model, ask)`, only does anything when the model sits well above the price, and that is almost only true in NCAAB:

| Sport | Model-90%+ legs that are more than 3 pp above the ask | Does the cap change Brier? (walk-forward, Dec 6–26) |
|---|---:|---|
| NCAAB | 29.8% (1,381 of 4,635) | −0.0058 (z −5.2), repeating CLA-181 |
| NHL (points NO) | 0% at 90%+; 6.4% at 80–90% | −0.00013 (z −0.8) |
| NBA | 0% (production `cal_p` is already tied to the ask) | +0.00001 (z 1.6), so it changes nothing |
| NFL, NCAAF, MLB | No tracked model with prices at 90%+ | Untestable at the leg level (section 3.7) |

**Four results that change how we should read the gap context:**

1. **The mirror half matters.** When the model sits *below* the price, the price is still right. On NCAAB 80–90% legs where the model is at or under the ask, the mid beats the model by ΔBrier −0.0036 (z −6.4). On Dabble NHL legs, the no-vig price beats `min(model, price)` (z +3.7). So the leg probability should be the price, used in both directions. `min()` is only a one-sided, conservative screen. It is not the best estimate.
2. **Given the mid, the model's disagreement carries no information.** In a logistic fit with the mid as an offset, the weight on (logit model − logit mid) is −0.04 ± 0.06 for NCAAB (7,781 legs), 0.66 ± 0.60 for NBA and −0.11 ± 0.98 for NHL. Dabble gives 0.64 ± 1.75 for NBA and −0.63 ± 0.46 for NHL. None differs from zero, and NCAAB is a tight zero.
3. **Prior-shifting to the base rate does not survive a season change** (the cheap fix from discovery finding 1). Across 19 research tail sources in all six sports, a logit shift fitted on earlier seasons helped only 4 of them, and 2 of those by trivial amounts. A flat 0.95 clip hurt 18 of 19. The season-to-season miscalibration is real (1.3–6.4 times the binomial spread) but it reverts: 6 of 8 lag-1 correlations are negative. Do not use base-rate shifts across seasons in any sport.
4. **Placed legs where the model was more than 3 pp above the ask lost to the ask.** Across NBA, NCAAB and NHL, 179 such legs hit 75.4% against a mean ask of 83.7c and a mean model of 89.7% (binomial z about −3.0). NCAAB drives this; NBA + NHL alone gives z about −1.1. The guard is worth having as an audit tag on every sport, because any new model that is not tied to the price (NFL, NCAAF and MLB models are not) will produce this pattern.

**Promotions: 0.** I logged 216 looks (Bonferroni |z| 3.68). Every cell past that line either repeats CLA-181/208 on NCAAB, is a numerically trivial NBA cell, or is the Dabble NHL mirror result, which sits right at the line. **What to do:** nothing changes live. The deliverable is a shadow `cla552.gap_guard.v1` tag and monitor (section 8). It records the model-minus-price gap on every core-6 leg, sets p_use to the price anchor, and raises an alert if a sport's share of model-above-price legs jumps. NBA's share is the canary: anything above 5% means the production tie to the price has broken.

---

## 1. Topic and claims

The topic is the "Gap context (from MASTER_FINDINGS.md and queue.json)" heading of `research/discovery/2026-12-26_discovery.md`. It lists these gaps and fixes:

- **G1. Real-ask calibration of 90%+ legs (NCAAB overconfidence).** The deployable fix is the NCAAB "ask-or-0.94–0.95 cap". CLA-181 and CLA-208 showed that the working form is `min(cal_p, ask)` and that a flat 0.94–0.95 fails.
- **G2. Proxy-to-ask transfer (FBQ-031).** Research probabilities fitted against proxies do not carry over to executable asks.
- **G3. RFQ haircut and leg-count markup, and the split-sport RFQ rule.**
- **G4. Calibrator drift across seasons (FBQ-043).**
- **G5. (Same note, finding 1.)** A base-rate prior shift beats Platt and isotonic as a cheap calibration fix.

The idea to transfer: *when a model rates a leg above its market price, trust the price; correct drift with a level shift toward the base rate.* I tested each half on every core sport with data. CLA-546 (cross-sport RFQ credit) and CLA-184 (posted-multiple control) already cover G3, so I only cite them here (section 3.8).

## 2. Data and method

| Source | Sports | Window | Legs | Use |
|---|---|---|---:|---|
| Tracked Kalshi legs (`CLA-103 panel_trk`) | NBA, NCAAB, NHL | Dec 3–25 | 16,881 at model ≥ 0.80 (NBA 7,779 / 104 games, NCAAB 7,781 / 681, NHL 1,321 / 96) | Gap buckets, cap and mid Brier, disagreement slope, 16-leg replay |
| Tracked legs with walk-forward shifts (`CLA-181 wf90`) | NBA, NCAAB, NHL | Dec 6–26 | 9,200 at model ≥ 0.90 | Prior shift fitted on strictly earlier dates vs price anchors |
| Placed ticket legs (`CLA-103 panel_plc` = `CLA-057` priced rows) | NBA, NCAAB, NHL (NFL and NCAAF have no model) | Oct 21–Dec 25 | 2,204 at model ≥ 0.80 | Audit: placed legs where the model was above the ask |
| Research tails (`CLA-183 tails`) | All six | NFL 2010–2026 wk 15, MLB 2022–2025, NHL 2025-26 + 2026-27, NCAAF/NBA/NCAAB one season | 173,003 at q ≥ 0.90 | Cross-season and within-season drift, base-rate shift, flat clip |
| Dabble graded legs (`CLA-055`) | NBA, NHL | Nov 28–Dec 11 | 258 unique | Model vs no-vig price |
| NFL Kalshi rushing legs with the CLA-081 model (`CLA-321`) | NFL | Dec 2026 | 31 (about 14 games) | Model vs ask in football |
| MLB specialist vs Kalshi mid (`mlb_specialist/backtests`) | MLB | 2026 season | 488–2,237 per cell | Aggregate model vs mid, as published |

**Rules.** The price rules (`ask`, `mid`, `min(model, ask)`, `min(model, mid)`) have no parameters, so every date is out of sample for them. Every fitted correction (logit shifts) uses only strictly earlier dates or seasons. Brier differences are paired against the raw production model on the same legs, with standard errors clustered by date (tracker, Dabble) or computed across seasons (research tails). "Hit − ask" cells carry a plain binomial SE, which is smaller than a game-clustered one, so treat those z values as upper bounds.

## 3. Results

### 3.1 How often the model disagrees with the price, by sport

Hit rate against ask and model, by gap = model − ask. Tracked legs Dec 3–25, ask 0.50–0.99. Cells under 40 legs are not shown.

| Sport, model band | Gap bucket | Legs | Hit | Ask | Model | Hit − ask (pp) | Hit − model (pp) |
|---|---|---:|---:|---:|---:|---:|---:|
| NBA 90%+ | ≤ 0 | 2,724 | 93.25 | 94.29 | 93.75 | −1.0 ± 0.5 | −0.5 |
| NBA 90%+ | 0–3 pp | 421 | 92.16 | 91.58 | 91.77 | +0.6 ± 1.3 | +0.4 |
| NBA 80–90% | ≤ 0 | 3,366 | 85.23 | 86.15 | 85.43 | −0.9 ± 0.6 | −0.2 |
| NBA 80–90% | 0–3 pp | 1,268 | 83.12 | 84.38 | 84.80 | −1.3 ± 1.1 | −1.7 |
| NCAAB 90%+ | ≤ 0 | 2,244 | 95.28 | 96.73 | 94.03 | −1.5 ± 0.4 | +1.3 |
| NCAAB 90%+ | 0–3 pp | 1,010 | 92.57 | 94.04 | 95.26 | −1.5 ± 0.8 | −2.7 |
| NCAAB 90%+ | 3–8 pp | 856 | 90.54 | 90.36 | 95.43 | +0.2 ± 1.0 | −4.9 |
| NCAAB 90%+ | 8+ pp | 525 | 75.81 | 80.15 | 94.32 | −4.3 ± 1.9 | **−18.5** |
| NCAAB 80–90% | ≤ 0 | 1,967 | 90.04 | 90.68 | 85.05 | −0.6 ± 0.7 | **+5.0** |
| NCAAB 80–90% | 0–3 pp | 356 | 79.49 | 83.69 | 85.57 | −4.2 ± 2.1 | −6.1 |
| NCAAB 80–90% | 3–8 pp | 322 | 80.75 | 79.33 | 85.17 | +1.4 ± 2.2 | −4.4 |
| NCAAB 80–90% | 8+ pp | 501 | 67.27 | 69.01 | 84.83 | −1.7 ± 2.1 | **−17.6** |
| NHL 90%+ | ≤ 0 | 179 | 93.30 | 94.04 | 93.53 | −0.7 ± 1.9 | −0.2 |
| NHL 90%+ | 0–3 pp | 363 | 90.08 | 91.20 | 91.97 | −1.1 ± 1.6 | −1.9 |
| NHL 80–90% | ≤ 0 | 155 | 89.03 | 86.85 | 86.14 | +2.2 ± 2.5 | +2.9 |
| NHL 80–90% | 0–3 pp | 574 | 87.11 | 84.30 | 85.65 | +2.8 ± 1.4 | +1.5 |
| NHL 80–90% | 3–8 pp | 50 | 80.00 | 80.10 | 83.49 | −0.1 ± 5.7 | −3.5 |

What this shows:

- **The law holds in all three sports.** Hit − ask stays within about ±4 pp in every bucket, while hit − model swings from +5 to −18.5 pp as the gap grows. The leg follows the price.
- **The amount of disagreement decides whether the cap matters.** NBA has no 90%+ leg more than 3 pp above the ask. Among the 13.4% of NBA 90%+ legs above the ask at all (421), the mean gap is 0.19 pp. NHL has 67% of its 90%+ legs above the ask, but by only 0.77 pp on average. NCAAB has 51.6% above the ask by 5.45 pp on average, and 29.8% more than 3 pp above.
- **The cap's lower half costs accuracy (mirror).** On NCAAB 80–90% legs where the model is at or below the ask, the model under-states by 5.0 pp. The mid beats the model there by ΔBrier −0.00357 (SE 0.00055, z −6.44), and on the matching 90%+ cell by −0.00067 (z −3.19). `min(model, price)` keeps the model on those legs and so gives this accuracy away.
- **NHL 80–90% legs hit 2.2–2.8 pp over the ask.** This is the known NHL points NO lead (CLA-544 S544-2, CLA-545 +1.8 vs mid). It is a level effect, not a disagreement effect (section 3.3).

### 3.2 Walk-forward: price anchors vs a base-rate prior shift (model ≥ 0.90)

ΔBrier against the raw production model, date-clustered SE in parentheses. `shift_exp` / `shift_7d` are logit shifts fitted on all earlier dates or on the trailing 7 days (needs at least 200 training legs).

| Sport | Legs / dates | Hit | Model | Ask | `shift_exp` | `shift_7d` | `min(c, ask)` | ask | mid |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | 3,766 / 15 | 93.04 | 93.51 | 93.99 | +0.00006 (0.00004) | +0.00015 (0.00008) | +0.00001 (0.00001) | +0.00020 (0.00012) | −0.00008 (0.00024) |
| NCAAB | 4,939 / 17 | 91.80 | 94.93 | 93.57 | −0.00059 (0.00021) | −0.00036 (0.00030) | **−0.00583 (0.00113)** | **−0.00596 (0.00117)** | −0.00548 (0.00146) |
| NHL | 495 / 11 | 93.13 | 92.65 | 92.39 | +0.00067 (0.00050) | +0.00075 (0.00049) | −0.00013 (0.00016) | −0.00018 (0.00016) | +0.00008 (0.00034) |

- In NCAAB the shift recovers about a tenth of what the price anchors recover (−0.0006 vs −0.0058). Applying the shift after the cap makes things worse (−0.00495). The price carries information the base rate does not.
- In NBA and NHL the shift makes Brier worse (+0.00006 to +0.00075).
- The plain ask is as good as `min(c, ask)` in NCAAB (−0.00596 vs −0.00583) and in NHL (−0.00018 vs −0.00013). The `min` adds nothing over the price.

### 3.3 Given the mid, is the model's disagreement informative?

Logistic fit `y ~ offset(logit mid) + a + b·(logit model − logit mid)`, with date-clustered sandwich SE for b. If b = 0, the model adds nothing once you know the price. If b = 1, the model is right and the price is noise.

| Sample | Legs | Mean \|logit gap\| | a (level) | b (weight on model) |
|---|---:|---:|---:|---:|
| NBA tracker, model ≥ 0.80 | 7,779 | 0.079 | −0.036 | 0.66 ± 0.60 |
| NCAAB tracker | 7,781 | 0.642 | 0.000 | **−0.04 ± 0.06** |
| NHL tracker | 1,321 | 0.157 | +0.198 | −0.11 ± 0.98 |
| Dabble NBA (no-vig offset) | 75 | 0.159 | −0.055 | 0.64 ± 1.75 |
| Dabble NHL | 183 | 0.225 | +0.050 | −0.63 ± 0.46 |

NCAAB is the only sport with enough disagreement to measure b sharply, and b is zero there. NBA's disagreement is too small (mean 0.08 logit) to estimate b. NHL shows a level term (a = +0.20 logit, about +1.5 pp at 90%), which matches the known NHL NO lead, and no slope. **For estimating leg probability, the model's disagreement with the price is worth zero in every sport we can measure.**

### 3.4 Pre-bet and post-mortem audit: placed legs

Placed ticket legs, model ≥ 0.80, ask 0.50–0.99, Oct 21–Dec 25. CLA-057 Dataset A gives identical tables because its priced rows are the same legs.

| Sport | Gap bucket | Legs | Dates | Hit | Ask | Model | Hit − ask (pp) |
|---|---|---:|---:|---:|---:|---:|---:|
| NBA | ≤ 0 | 1,102 | 9 | 89.38 | 90.32 | 87.97 | −0.9 ± 0.9 |
| NBA | 0–3 pp | 484 | 10 | 88.84 | 87.83 | 88.52 | +1.0 ± 1.4 |
| NBA | 3–8 pp | 65 | 7 | 84.62 | 84.57 | 88.92 | 0.0 ± 4.5 |
| NCAAB | ≤ 0 | 132 | 6 | 93.18 | 91.49 | 87.62 | +1.7 ± 2.2 |
| NCAAB | 0–3 pp | 75 | 6 | 80.00 | 88.83 | 90.17 | −8.8 ± 4.6 |
| NCAAB | 3–8 pp | 55 | 6 | 74.55 | 86.50 | 91.59 | −12.0 ± 5.9 |
| NCAAB | 8+ pp | 35 | 4 | 65.71 | 78.44 | 89.62 | −12.7 ± 8.0 |
| NHL | ≤ 0 | 135 | 4 | 89.63 | 87.57 | 84.82 | +2.1 ± 2.6 |
| NHL | 0–3 pp | 64 | 6 | 96.88 | 84.85 | 86.31 | +12.0 ± 2.2 |
| NHL | 3–8 pp | 24 | 6 | 66.67 | 82.69 | 87.18 | −16.0 ± 9.6 |

On placed legs where the model was more than 3 pp above the ask, pooled over the three sports: 135 hits from 179 legs (75.4%), against 149.9 expected at the ask (83.7c) and 160.5 at the model (89.7%). That is z about −3.0 with a binomial SE. NCAAB alone is 64 of 90; NBA + NHL is 71 of 89 against 74.8 expected (z about −1.1). The tracked-leg version of this cell is close to the ask (section 3.1). The placed version is worse than the ask. That fits CLA-545's selection effect: the picker leans toward legs with a large model edge, and in a thin set the price is the better guide. NFL (821) and NCAAF (53) placed legs carry no model probability at all, so this audit cannot run on football until the placer logs one.

### 3.5 Drift across seasons and the base-rate shift (all six sports, research tails at q ≥ 0.90)

Walk-forward by season: a logit shift fitted on all earlier seasons (`exp`) or on the previous season only (`prev`), plus a flat 0.95 clip. ΔBrier ×10⁻⁴ against the raw tail probability; negative means better. Single-season sources (NBA, NCAAB, NCAAF) are split into chronological thirds.

| Source | Test seasons / rows | Fitted shift (logit) | `exp` | `prev` | clip 0.95 | Seasons `exp` helped |
|---|---|---:|---:|---:|---:|---:|
| NFL SD | 16 / 16,207 | −0.09 | +0.29 (0.29) | +2.45 | +5.80 | 9 / 16 |
| NFL SF | 16 / 13,676 | −0.05 | +0.64 (0.50) | +2.13 | +3.65 | 6 / 16 |
| NFL TC | 16 / 13,252 | +0.15 | +0.01 (0.48) | +1.73 | +1.92 | 8 / 16 |
| NFL TF | 16 / 8,314 | −0.03 | +0.54 (0.32) | +0.71 | +0.38 | 6 / 16 |
| MLB A | 3 / 14,214 | +0.15 | +1.81 (1.77) | +2.02 | +0.13 | 1 / 3 |
| MLB D | 3 / 16,247 | +0.03 | +0.26 (0.25) | +0.06 | +0.30 | 1 / 3 |
| MLB F | 3 / 11,643 | +0.03 | −0.01 (0.14) | −0.02 | +0.13 | 2 / 3 |
| MLB R | 3 / 23,686 | +0.05 | +0.22 (0.17) | +0.20 | +0.46 | 0 / 3 |
| NHL NO Over | 1 / 969 | −0.13 | −1.03 | −1.03 | −1.31 | 1 / 1 |
| NCAAF NO ceiling (thirds) | 2 / 2,094 | +0.20 | +0.21 (0.18) | +0.13 | +6.02 | 0 / 2 |
| NCAAF YES floor (thirds) | 2 / 89 | −0.05 | +2.21 (8.8) | −5.62 | +1.08 | 1 / 2 |
| NBA no_dog / no_fav / no_over / yes_over (thirds) | 2 each / 283–305 | −0.22 to +1.50 | +7.18 / +18.76 / −1.61 / −4.44 (2.06) | +9.59 / +10.35 / +2.05 / +0.76 | +7.25 / +2.30 / +2.86 / +8.06 | 1, 0, 1, 2 of 2 |
| NCAAB no_dog / no_fav / no_over / yes_over (thirds) | 2 each / 3,272–4,048 | −0.32 to −0.10 | +0.36 / +0.24 / +0.79 / +0.67 | +0.82 / +0.20 / +0.80 / +0.29 | +11.08 / +7.58 / +2.60 / +5.43 | 1, 1, 1, 0 of 2 |

Season-gap dispersion (hit − q per season):

| Source | Seasons | SD of season gap (pp) | Binomial SD (pp) | χ²/df | Lag-1 correlation |
|---|---:|---:|---:|---:|---:|
| NFL SD / SF / TC / TF | 17 | 0.9 / 1.3 / 1.2 / 1.4 | 0.6 / 0.7 / 0.8 / 1.1 | 2.74 / 3.57 / 2.23 / 1.85 | −0.24 / −0.14 / −0.22 / +0.38 |
| MLB A / D / F / R | 4 | 1.0 / 0.6 / 0.7 / 0.3 | 0.4 / 0.3 / 0.4 / 0.3 | 6.43 / 3.02 / 2.27 / 1.34 | −0.61 / +0.23 / −0.05 / −0.42 |
| NHL NO Over | 2 | 0.4 | 0.6 | 0.62 | – |

Drift is larger than leg-level binomial noise (part of that excess is several legs per game), but it does not persist from one season to the next. That is why fitting a shift on last season fails: you correct last season's error, which has already reverted. The Zajac–Dyrek result (finding 1) works in their setting because their bias was a stable level. Ours is not stable, except possibly NHL (one test season). **Rule for all six sports: no cross-season shift and no flat clip. Recalibrate only toward a live price, never toward a historical base rate.**

### 3.6 Dabble 16-leg accuracy

**Dabble model vs no-vig price**, 258 unique graded legs, Nov 28–Dec 11:

| League, gap bucket | Legs | Hit | Model | Price | ΔBrier price vs model | ΔBrier `min` vs price |
|---|---:|---:|---:|---:|---:|---:|
| NBA all | 75 | 61.3 | 63.3 | 61.3 | +0.00003 (z 0.0) | +0.00009 (z 0.1) |
| NHL all | 183 | 64.5 | 66.5 | 64.8 | −0.00798 (z −1.9) | **+0.0022 (z +3.7)** |
| NHL, model ≤ price | 64 | 65.6 | 60.1 | 64.5 | −0.00628 (z −4.4) | +0.00628 |
| NHL, model 3–8 pp above | 71 | 64.8 | 70.8 | 65.6 | −0.00777 (z −0.9) | = price |

On Dabble the leg follows the price in both directions. `min(model, price)` is worse than the price because it keeps the model wherever the model is lower. This agrees with CLA-208, where the Dabble `min` rule flipped sign on the last two slates. **For Dabble 16-leg slips, use the no-vig price as the leg probability. Do not use `min`.**

**Sixteen-leg replay on tracked Kalshi legs**: top 16 per date, model ≥ 0.80. These are mostly 95c+ legs, so they stand in for slip-construction logic, not for Dabble's product.

| Pool | Ranking | Slates | Leg hit | All 16 hit | ≤ 1 miss | Expected misses per slate (own p) | Realized |
|---|---|---:|---:|---:|---:|---:|---:|
| NBA + NCAAB + NHL, 1 per game | model | 18 | 96.5% | 10 | 16 | 0.25 | 0.56 |
| same | `min(c, ask)` | 18 | 97.2% | 10 | 18 | 0.35 | 0.44 |
| same | mid | 18 | 97.9% | 12 | 18 | 0.34 | 0.33 |
| NBA + NHL, 2 per game | model | 12 | 93.8% | 2 | 11 | 0.51 | 1.00 |
| same | `min(c, ask)` | 12 | 94.3% | 3 | 11 | 0.52 | 0.92 |
| same | mid | 12 | 95.3% | 5 | 10 | 0.59 | 0.75 |

Ranking by mid wins on leg hit rate in both pools (about 4 legs in 288, and 3 in 192; not significant). The mid is also the only ranking whose own expected misses match the realized ones: 0.34 vs 0.33. The raw model under-states misses by 2.2× in the three-sport pool and 2.0× in NBA + NHL. This is the 16-leg version of the gap: slip-level win odds computed from the model are too optimistic in every pool.

### 3.7 NFL, NCAAF, MLB

- **NFL.** 31 Kalshi rushing legs carry both an ask and the CLA-081 rung model. YES legs with the model at or below the ask: 11 of 13 hit, against ask 79.2c and model 60.0% (the model under-states). Brier is 0.131 at the ask and 0.222 at the model. NO legs with the model above the ask: 3 of 5, ask 83.4c, model 86.9%. NO legs with the model below: 7 of 12. The sample is about 14 games, far too thin, but nothing contradicts the price law. Research tails 2010–2026 (wk 15): no cross-season shift helps (section 3.5).
- **NCAAF.** There is no model-vs-price leg set: Kalshi had 4 bowl games and placed legs carry no model. Research tails are one season and the within-season shift is null (+0.21 ×10⁻⁴); the 0.95 clip hurts (+6.0 ×10⁻⁴).
- **MLB** (specialist model vs Kalshi mid, 2026 season, published backtests). Outs: model Brier 0.2499 vs mid 0.2436 (3–6 h before) and 0.2488 vs 0.2406 (pre-game). A blend with the model fitted on earlier months is worse than the mid in 8 of 10 series-by-horizon cells (outs +0.0022 ± 0.0011, +0.0023 ± 0.0012). Trades where the model shows more than 5c of YES edge lost 3.4c ± 2.3c and 4.4c ± 2.2c per contract. On batter props the raw model has a lower full-season Brier than the mid in several cells, but its forward blend does not beat the mid; model-edge trades have n ≤ 11. MLB markets are mid-probability (base rates 6–50%), and Kalshi MLB is out of season with no 90%+ legs, so the law holds at mid-probabilities only.

### 3.8 G2 and G3 (proxy-to-ask, RFQ) across sports: prior work

- Proxy to ask: research tails are calibrated against outcomes within about ±2.4 pp in every sport (section 3.5, CLA-183). CLA-544 found that their band errors flip sign by sport, so a pooled transfer comes out near zero. The production NBA model is tied to the price and the NCAAB model is not. A new research model in NFL, NCAAF or MLB should be expected to behave like NCAAB, not NBA, until it is tied to the price.
- Sibling brief CLA-555 ("current gaps", written in parallel) independently found the same thing: model 90%+ overconfidence is NCAAB-only, the mid carries over, and `min(model, mid)` is worse than the mid. The two briefs agree; neither used the other's numbers.
- RFQ: CLA-546 found the live independent credit is full in NHL, NCAAF and NBA. The single-sport credit is really an NHL/NCAAB absence effect, and a sport-by-class haircut map shows no forward skill. CLA-184 found the 3-sport residual is −0.10 (SE 0.26) after a posted-multiple control. Nothing in this brief changes those.

## 4. Per-sport transfer table

| Sport | Analog of "model above price, trust price" | Data on disk | Effect on leg hit probability (measured or expected) | Test plan |
|---|---|---|---|---|
| **NBA** | Production `cal_p` vs Kalshi ask on points, rebounds, assists and threes ladders, including `*PROT` YES floors | A: 7,779 tracked legs, 2,204 placed (all sports), 75 Dabble | **About 0.** No 90%+ leg is more than 3 pp above the ask; the cap changes Brier by 1×10⁻⁵. The guard works as a canary: if more than 5% of legs become model-above-price, the tie to the price has broken | Run `gap_guard` in shadow on every slate after the sealed window; alert per section 8.4 |
| **NCAAB** | Origin: spread NO, totals, ML | A: 7,781 tracked, 297 placed | Screen lifts 90%+ set hit from 91.5 to 93.6% (CLA-181). Price anchors cut Brier by 0.0058. Not used on live Kalshi tickets (standing NCAAB exclusion); relevant to Dabble and research | Placebo and control arm only; no live change |
| **NHL** | Points NO, tail-total NO boosters | A: 1,321 tracked, 223 placed, 183 Dabble | ≤ 0.3 pp. Gaps are small (0.77 pp mean); level term +0.20 logit (NO runs over the mid, a known shadow lead). On Dabble NHL the price beats `min` (z 3.7) | Keep S544-2 / CLA-545 shadow; score the guard's level term forward; never use `min` on Dabble |
| **NFL** | CLA-081 rung model (rush, receive) and research tails vs Kalshi rushing/receiving ladders and `*PROT` YES | C: 31 legs with both; 821 placed legs carry no model | Unknown; expected NCAAB-like disagreement because the model is not tied to the price. In the 31 legs the model under-states YES by about 19 pp | Placer logs `model_p` per leg; forward scoring on post-holdout weeks; require ≥ 300 legs over ≥ 6 game days before reading |
| **NCAAF** | CLA-083 floor and ceiling OOF vs bowl/CFP ladders | C: 4 bowls on Kalshi; tails only | Unknown; same expectation as NFL | Spec only this season; 2027 season with ≥ 300 legs |
| **MLB** | Specialist K/outs/batter model vs Kalshi mid | B: aggregate 2026 backtests; candles not on disk | The law holds at mid-probabilities (blend worse than mid in 8/10; model-edge trades negative). No 90%+ legs | Re-pull 2027 candles for the first 30 days (CLA-545 plan); score gap buckets at 85c+ K/outs floors |

## 5. Impact on the six priorities

1. **Protected star floors (`*PROT` YES).** Qualify by price, never by model. The 96c+ `*PROT` YES rule (CLA-276/296: 96c+ went 91 of 91 and 89 of 89; 90–95c went 85.2% vs 92.3c) is already price-based and fits this result. The guard adds one tag: `would_lift_blocked = true` whenever the model would rate a 90–95c `*PROT` leg above its price. That tag never qualifies a leg.
2. **Right-tail breakouts.** Every tested sport says the model's disagreement is worth zero given the price. A right-tail YES leg chosen because the model rates it above the ask should be treated as priced at the ask. Ranking can still use the mid (section 3.6).
3. **Independent extreme tail-total and spread boosters.** NHL tail-total NO and NBA NO boosters sit in sports with small gaps, so the guard binds rarely. The NCAAB tail-total failure (CLA-544 S544-1) is the same NCAAB disagreement seen here: NCAAB stays a placebo arm.
4. **Dabble 16-leg accuracy.** Use the no-vig price, not `min(model, price)`. The NHL evidence: price better than the model in both directions; `min` worse than price at z 3.7. Slip-level odds from the raw model under-state misses by about 2×.
5. **Combo multiplier efficiency.** If legs are priced at the model where it sits above the ask, the ticket's fair multiple is overstated. Example: a five-leg ticket of NCAAB-like 3–8 pp legs is rated 0.954⁵ = 79% by the model, against 0.904⁵ = 60% at the ask and a realized leg hit rate of 0.905⁵ = 61%. On a $5 ticket, the model's expected return is overstated by roughly $5 × (0.79 − 0.61) × multiple. In NBA the same calculation changes by under 0.1%. RFQ credit by sport is unchanged (CLA-546).
6. **Pre-bet and post-mortem auditing.** Add `gap_bucket` and `flag_model_above_price` to the pre-bet snapshot and the post-mortem miss attribution for every core-6 leg. Placed legs with the model 3+ pp above the ask hit 75.4% vs 83.7c, so this is the single audit tag with a measured placed-leg shortfall in this brief.

## 6. EE² expansion (short)

- **Horizontal.** Tested in NBA, NCAAB and NHL at leg level, MLB in aggregate, NFL on 31 legs, NCAAF on research tails only. Periods: the tracker panel is full-game; 1H spread legs (NBA `1HSPREAD`) have no model and so are untestable.
- **Vertical.** Data: the placer does not log `model_p` for NFL and NCAAF. Calibration: shifts fail, price anchors win. Pricing: the mid at 1–7c width, `ask − 0.37·width` at 8c and wider (CLA-208 walk-forward fit, chosen after the fact). Portfolio: fair multiples are inflated where the model is above the price.
- **Mirror.** The model *below* the price is just as wrong (NCAAB +5.0 pp, Dabble NHL +5.5 pp under-statement). Model-gap vetoes (zero-reach NO, BP-87, `cal_p` gap WARN) should be read the same way: CLA-286 already found the `cal_p` gap flag null.
- **Book reaction.** Kalshi makers widen quotes far from tip. The 8c+ bucket is where the ask is most wrong, and the mid there runs 3–4 pp low (CLA-545). The anchor rule handles this; no maker adaptation is modelled.
- **Automation.** `gap_guard` monitor per slate, with an alert on disagreement mass and on the slope b (section 8.4).

## 7. Maya red-team notes (traps and threats to validity)

- **The same legs twice.** CLA-057 Dataset A priced rows and `panel_plc` produce identical tables. They are one sample, not two.
- **"90%+ legs" means two different sets** (model 90%+ vs priced 90c+). All cap tables here use model 90%+.
- **The NBA rebounds NO cell** passes the Bonferroni line (z 4.1) with a ΔBrier of about 1×10⁻⁵, because the gaps are tiny and the variance is near zero. It is not a finding.
- **The placed-leg pooled z −3.0** uses a binomial SE. A game-clustered SE would be larger, and NCAAB drives the cell. NBA + NHL alone is z −1.1.
- **The 16-leg replay** uses tracked 95c+ legs, not Dabble's product lines. The ranking differences are 3–4 legs.
- **The NFL week-16 holdout trap.** 2026 week 16 is December 24–28; every NFL program drops `cl ≥ "2026_16"`.
- **The within-season thirds** for NBA, NCAAB and NCAAF are ordered by game id or date string. ESPN game ids are close to chronological but not exactly.
- **The anchor rule for wide quotes** (`ask − 0.37·width`) and the 3 pp flag threshold were chosen from earlier briefs' tables, not pre-registered here. They are frozen now (prototype constants) before any forward scoring.
- **The T1 cell file** has broken ΔBrier rounding. Only its count and mean columns are used. The README says so.

## 8. Implementable spec: `cla552.gap_guard.v1` (shadow only)

### 8.1 Feature definitions

- `width_c = round(100 × (ask − bid))`. Rows with an empty or crossed book (`bid ≤ 0`, `bid ≥ ask`) or `ask ∉ (0, 1)` get `p_anchor = null`.
- `p_anchor = (bid + ask)/2` if `width_c ≤ 7`; else `ask − 0.37 × (ask − bid)`.
- `gap = model_p − p_anchor`; `gap_bucket ∈ {g0_le0 (≤ 0), g1_0to3 (0 to 0.03), g2_3to8 (0.03 to 0.08), g3_8plus (> 0.08)}`.
- `flag_model_above_price = gap > 0.03`; `flag_model_below_price = gap < −0.03`.
- `p_use = p_anchor`; `would_lift_blocked = gap > 0`; `live_effect = "none"`.
- `sport_tier`: A = NBA, NCAAB, NHL; B = MLB; C = NFL, NCAAF. Any other sport is dropped.
- For `*PROT` YES legs: `prot_yes_96c_ok = ask ≥ 0.96` (recorded only; the standing rule is enforced elsewhere).

### 8.2 Pseudocode

```
for leg in candidate_legs(slate):            # core-6 only, pre-bet snapshot time
    anchor, rule = price_anchor(leg.bid, leg.ask)
    gap = leg.model_p - anchor if both present else None
    emit {schema: "cla552.gap_guard.v1", ..., p_anchor: anchor, gap_pp: 100*gap,
          gap_bucket, flags, p_use: anchor, would_lift_blocked: gap > 0, live_effect: "none"}
monitor = per sport: n, mass_above3 = share(flag_model_above_price)
alert if n >= 200 and mass_above3 > max(0.05, 2 * reference[sport])
   with reference = {nba: 0.01, nhl: 0.08, ncaab: 0.30}; no reference yet for nfl/ncaaf/mlb
post-mortem: join outcomes after settlement; report hit - p_anchor and hit - model_p by sport x gap_bucket
```

Prototype: `CLA-552_scripts/cla552_gap_guard_proto.py`, with `price_anchor`, `gap_bucket`, `shadow_row`, `slate_monitor` and `--selftest`. Not executed. It refuses to write outside a `research/` folder and drops any sport outside the core six.

### 8.3 Shadow-output schema (one JSON object per leg)

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla552.gap_guard.v1` |
| `ts_pt`, `slate_date` | str | Snapshot time (PT) and slate date |
| `sport`, `sport_tier` | str | Core-6 sport; A/B/C data tier |
| `ticker`, `side`, `leg_class`, `prot` | str/bool | Leg identity; `prot` true for `*PROT` |
| `bid`, `ask`, `width_c` | float/int | Quote at snapshot (dollars per contract; width in cents) |
| `anchor_rule`, `p_anchor` | str/float | `mid`, `ask_minus_037w`, `no_ask`, `empty_or_crossed_book` |
| `model_p`, `model_src` | float/str | Production or research model probability and its source |
| `gap_pp`, `gap_bucket` | float/str | model − anchor in pp; bucket |
| `flag_model_above_price`, `flag_model_below_price` | bool | ±3 pp flags |
| `p_use`, `p_use_rule` | float/str | Shadow leg probability (= anchor) |
| `would_lift_blocked` | bool | The model would have rated the leg above the anchor |
| `prot_yes_96c_ok` | bool | Only on `*PROT` YES legs |
| `live_effect` | str | Always `none` |

### 8.4 Monitor and promotion criteria

Nothing goes live without Blaine's sign-off. The criteria are written before any forward data:

1. **p_use = anchor** for parlay math and floor qualification in sport S. Requires, on forward dates after the sealed window: ≥ 6 dates and ≥ 500 legs in S (≥ 300 for NFL/NCAAF over ≥ 6 game days); paired ΔBrier of `p_use` vs the current production probability < 0 with forward t ≥ 3.0 (date-clustered); calibration of `p_use` within ±1.5 pp in every bucket with ≥ 100 legs; the NCAAB placebo arm still showing the expected sign; and the multiple-testing ledger updated.
2. **Dabble no-vig price instead of `min`.** ≥ 6 further Dabble slates (≥ 400 legs), ΔBrier (price − min) < 0 with t ≥ 3.0.
3. **The audit tag** (`flag_model_above_price` in pre-bet and post-mortem records) carries no live effect and can go in as soon as the pre-bet snapshot writer is next edited by its owner, if Blaine agrees.
4. **Kill rule.** If a sport's forward b (section 3.3) is > 0 at z ≥ 3, the model is informative there; stop the guard for that sport and re-open.

## 9. Multiple-testing ledger

| Test family | Looks | Cells past \|z\| 3.68 |
|---|---:|---|
| T1 cap by cell (13 cells × 4 predictors) | 52 | NCAAB spread/total cells (repeat CLA-181); NBA rebounds NO (trivial magnitude) |
| T1b gap buckets (17 × 2) | 34 | NCAAB 80–90% ≤ 0 mid vs model (−6.44, mirror); NCAAB 8+ pp cells (−4.4, −4.5) |
| T2 walk-forward anchors and shifts (3 × 6) | 18 | NCAAB ask, `min`, mid, min-then-shift (repeat) |
| T3 cross-season shifts (19 × 3) | 57 | none |
| T3b dispersion (9) | 9 | n/a (descriptive) |
| T4 placed and NFL (10 + 4) | 14 | none (pooled −3.0 is a post-hoc pool) |
| T5 16-leg replay | 6 | none |
| T6 Dabble (7 × 3) | 21 | NHL model ≤ price, price vs model (−4.42); NHL `min` vs price (+3.70, right at the line) |
| T7 disagreement slope | 5 | none |
| **Total** | **216** | **0 promotions**; Bonferroni two-sided α 0.05 → \|z\| 3.68 |

## 10. Files

- `CLA-552_scripts/README.md`: every program, inputs and golden values.
- `t1_cap_by_cell.jsonl`, `t1b_gap_buckets.jsonl`, `t2_prior_shift_wf.jsonl`, `tails_season.jsonl` (173,003 season-tagged tail rows), `t3_cross_season_shift.jsonl`, `t3b_season_dispersion.jsonl`, `t4a_placed_gap.jsonl`, `t4b_settled_gap.jsonl`, `t4c_nfl_rush_gap.json`, `t5_sixteen_leg_replay.jsonl`, `t6_dabble_gap.jsonl`, `t7_disagreement_slope.jsonl`, `t7b_dabble_slope.jsonl`.
- `cla552_gap_guard_proto.py`: shadow prototype, not executed.
