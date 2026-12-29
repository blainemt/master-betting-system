# CLA-082: Right-Tail Breakout Player Detection (NBA points, rebounds, assists)

**Author:** Claude Architect, Worker 5 · **Date:** 2026-12-26 PT · **Status:** research, spec and prototype only. Nothing here places a bet, edits production code or sends an RFQ.

**Scope:** NBA only (one of the six core sports). No other sport is used or discussed.

**Evidence tags:** [V] read from repo data in this run · [C] computed in this run · [R] reported by an earlier repo study, not re-run · [H] hypothesis, untested.

**Extends:** CLA-011 (breakout minutes and tails), CLA-024 (teammate-out redistribution), CLA-058 (minutes shocks), CLA-074 (role-locked NO ceilings).

---

## 1. Verdict

1. **Use a shape-only ladder as the probability baseline for both outputs.** Four weights per stat and region turn a player's last-20 mean into P(stat ≥ rung). Out of fold it beats the last-20 hit frequency in all six cells (Brier −0.0015 to −0.0028, each at least 2.3 standard errors) and its 90%+ floor bins land within about 1 point of prediction or on the safe side. The one unsafe miss is rebounds 98%+, at 97.8% observed (§5.3).
2. **Five context features have a stable sign in every fold**: minutes trend, fresh stat vacancy, dormant per-minute rate × vacated minutes, own foul rate (negative), implied team total (assists only). At full strength they overshoot. At half strength they improve Brier in the breakout region (points −0.0007 ± 0.0002, rebounds −0.0005 ± 0.0002). The half weight was chosen after seeing the results, so it is a hypothesis to validate forward, not a finding.
3. **The flags mark real elevation.** A dormant-rate big with frontcourt teammates out clears his first ceiling rung 33.1% of the time against 15.6% from the shape model (n = 127 player-games, +17.5 ± 4.6 points). Unflagged players run slightly under the model.
4. **Kalshi asks already price this.** On 3,651 real NO legs, flagged legs hit within noise of their ask. The detector does not find legs that beat the market.
5. **Its value is protecting our own probability.** Where the production raw `model_p` exceeded the ask by 3+ points *and* a ceiling flag was on, legs hit 76.0% against a model 84.3% (−8.3 ± 2.8 points, n = 416). The ask (75.6%) was right. Without a flag the same gap is −2.9 ± 4.2 (n = 130).
6. **The Vučević lesson is this pattern exactly** (§7): a 10-minute bench big with a 10.7 rebounds-per-36 rate, promoted when two frontcourt starters sat. His last-20 mean said 3.1 rebounds; he had 11, 9 and 7.
7. **Not supported in this sample:** pregame spread, pace, opponent points allowed, opponent misses, opponent free-throw rate and back-to-backs showed no stable breakout signal. Blowouts cut star breakouts sharply only as a *realized* condition (§6.3).
8. **Floors:** a "clean" filter (established starter, stable minutes, no recent absence) failed 2.7–3.5% of 90%+ floors. Floors fail when minutes collapse: 19–28% failure when minutes fall 8+ below baseline (§8).
9. **Nothing is promotable today.** One season, 35 slate dates, 15 dates of priced legs. §12 sets the forward gates.

**Recommended action:** run the shadow file in §10 from the next slate with the frozen weights in §5.4, and add the flagged-and-model-above-ask check to the NO-leg review as a *shadow* veto. No stake is requested: the shadow stake is $0.

---

## 2. Method and its constraints

- **Tools.** Python and DuckDB were refused in this worker session. Every number is from single-line `jq` programs over JSONL extracts. The Python in §11 was **not executed**.
- **No SQLite, parquet or network source was opened.**
- **Data [V].** 344 of 457 ESPN game summaries for 2026-27 are on disk. After requiring 8 earlier games per player, the panel is 3,965 player-games on 35 slate dates: Nov 4–17 and Dec 1–25. There are no games on disk for Nov 18–30.
- **One season only.** The 2025-26 slim summaries have no box score, so nothing here is replicated across seasons.
- **Real legs [V].** `CLA-053_scripts/nba_panel_box.jsonl`: Kalshi points, rebounds and assists legs, Dec 3–25, with last pre-tip ask, production raw `mp` and calibrated `cp`. It holds no `*PROT` tickers and only 6 YES legs in the breakout region.
- **Paid feeds.** Basketball Index and Cleaning the Glass each have one snapshot (2026-12-26). Using them in a backtest would leak the future. They are specified as forward-only inputs (§13).

### 2.1 Leak controls

| Item | Rule used |
|---|---|
| Player features | Previous 20 games played, strictly before the scored game |
| Team and opponent features | All earlier team games this season, minimum 5 |
| Lines | DraftKings closing spread and total from the game summary (known at tip) |
| Teammate absences | Rebuilt from who actually played (CLA-058 method). **This is a leak risk**: it includes late scratches and coach's-decision DNPs not known at lock. CLA-011 §3 D3 calls gains from this proxy an upper bound |
| Tonight's starter flag | Not used in any model. Shown only in labelled descriptive rows |
| Folds | Five blocks of slate dates in time order. Test blocks 2–5, training on all earlier blocks |
| Real-leg probabilities | Out-of-fold only |

---

## 3. Definitions

### 3.1 Rungs and regions

Kalshi rungs: points 5, 10, …, 50; rebounds and assists 2, 4, …, 20. Let `mu` be the mean of the stat over the previous 20 games played.

| Term | Points | Rebounds, assists |
|---|---|---|
| Breakout region (`up`) | rungs with `mu + 4 ≤ k ≤ mu + 20` | `mu + 2 ≤ k ≤ mu + 9` |
| Floor region (`fl`) | rungs with `mu − 20 ≤ k ≤ mu − 4` | `mu − 9 ≤ k ≤ mu − 2` |
| B1 (first breakout rung, base-rate tables) | first multiple of 5 at or above `mu + 6` | first even number at or above `mu + 3` |
| B2, B3 | next one and two rungs above B1 | same |

For a 22-point scorer B1 is 30+ and B2 is 35+. For a 10-rebound player B1 is 14+.

### 3.2 Features (exact)

`clip(x; a; b)` bounds x to [a, b]. All windows are the previous 20 games played unless stated.

| Name | Definition | Source field |
|---|---|---|
| `z` | `(k − 0.5 − mu) / sqrt(mu + 1)` | window |
| `lm` | `ln(mu + 1) − 2.5` | window |
| `tr` minutes trend | `clip((mean minutes last 3 − mean minutes last 20) / 4; −2; 2)` | CLA-058 `l3`, `pmin` |
| `vs` fresh stat vacancy | points: `clip(FP / 15; 0; 3)`; rebounds: `clip(FRB / 6; 0; 3)`; assists: `clip(FA / 4; 0; 3)` | below |
| `FP`, `FA` | sum over teammates out tonight with baseline minutes ≥ 15 of their last-20 mean × `w` | `v.fp`, `v.fa` |
| `FRB` | same for rebounds, **forwards and centers only** | `v.frb` |
| `w` freshness | `1 − min(gap, 20) / 20`, where `gap` = consecutive team games the teammate has already missed | `v.*` |
| `FM` | fresh vacated baseline minutes, same weighting | `v.fm` |
| `dorm` dormant rate | `clip((per-36 rate − mu) / s; 0; 3)`, s = 8 points, 3 rebounds, 2.5 assists | window |
| `dormv` | `dorm × clip(FM / 30; 0; 3)` | |
| `pfr` own foul rate | `clip((fouls per 36 − 3.2) / 1.2; −2; 2)` | window |
| `itt` implied team total | `(total / 2 − team spread / 2 − 112) / 6` | closing line |

The freshness weight answers CLA-011's objection that a long-absent teammate is counted repeatedly: a teammate out for 20 games adds nothing, because the survivors' window already reflects his absence.

Tested and **dropped** for unstable sign (13-feature arm): minutes headroom (window max − mean), dormant rate alone, big-spread × starter, big-spread × bench, opponent points allowed (points), opponent plus own misses (rebounds), opponent assists allowed, combined pace proxy, started-last-game promotion, back-to-back.

### 3.3 Flags

| Flag | Rule |
|---|---|
| `DET` | raw `(per-36 rate − mu) ≥ s` **and** `FM ≥ 30` |
| `VAC` | `FP ≥ 15` / `FRB ≥ 6` / `FA ≥ 4` |
| `TREND` | last-3 minutes at least 4 above the last-20 mean |
| `PROMO` | started the previous game with a start share of 0.3 or less |
| `ANY` | any of the four |
| `REB_CEILING_ELEVATED` | rebounds: `DET`, or new starter tonight once lineups confirm, or `ANY` with the rung at or below the window maximum (§7.3) |
| `CLEAN_FLOOR` | no absence just before this game, start share ≥ 0.9, SD of last-10 minutes < 5, last-3 minutes not 4+ below the mean, mean minutes ≥ 28 |

---

## 4. Base rates [C]

Players averaging 20+ minutes; 2,568 player-games. Hit rates in percent.

**Points**

| `mu` tier | n | B1 | B2 | B3 | ≥ 1.5 × mu | ≥ 0.5 × mu | ≥ 0.4 × mu |
|---|---:|---:|---:|---:|---:|---:|---:|
| under 10 | 769 | 11.4 | 4.2 | 1.4 | 24.1 | 77.4 | 81.0 |
| 10–15 | 840 | 13.2 | 3.2 | 0.8 | 18.8 | 84.8 | 90.6 |
| 15–20 | 482 | 13.7 | 5.0 | 1.0 | 12.2 | 89.6 | 93.4 |
| 20–25 | 314 | 13.7 | 5.7 | 1.9 | 9.2 | 91.7 | 95.2 |
| 25+ | 163 | 14.1 | 4.9 | 1.8 | 3.1 | 95.7 | 98.2 |

The brief's example, a 22-point scorer going 35+, is the 20–25 row at B2: **5.7%** unconditionally, about 1 game in 18.

**Rebounds**

| `mu` tier | n | B1 | B2 | B3 | ≥ 0.5 × mu | ≥ 0.4 × mu |
|---|---:|---:|---:|---:|---:|---:|
| under 4 | 1,057 | 6.8 | 1.0 | 0.0 | 79.4 | 81.9 |
| 4–6 | 738 | 8.1 | 2.8 | 0.9 | 77.9 | 87.5 |
| 6–8 | 470 | 12.1 | 4.5 | 1.9 | 86.2 | 92.1 |
| 8–10 | 161 | 14.3 | 5.6 | 1.2 | 89.4 | 92.5 |
| 10+ | 142 | 13.4 | 7.7 | 2.1 | 90.8 | 95.1 |

**Assists**

| `mu` tier | n | B1 | B2 | B3 | ≥ 0.5 × mu | ≥ 0.4 × mu |
|---|---:|---:|---:|---:|---:|---:|
| under 3 | 1,418 | 3.1 | 0.4 | 0.1 | 73.6 | 79.5 |
| 3–5 | 657 | 8.1 | 1.5 | 0.6 | 80.5 | 84.9 |
| 5–7 | 348 | 11.2 | 3.2 | 0.9 | 88.5 | 91.4 |
| 7+ | 145 | 11.7 | 5.5 | 0.7 | 93.1 | 96.6 |

Two readings. A ratio floor is not a 90% floor for low-volume players: half the mean holds only 74–85% below 15 points, 6 rebounds or 5 assists. And relative breakouts (1.5 × mean) are common for role players and rare for stars, so "breakout" must be defined on rungs, as in §3.1.

---

## 5. Model

### 5.1 Form

One row per player-game and rung. Separate logistic fits for each stat and region (six models), so upside and floor safety never share weights.

- **Shape arm:** `logit p0 = a0 + a1·z + a2·z² + a3·lm`
- **Context arm:** shape terms plus `tr, vs, dormv, pfr, itt` (ridge 2.0 on all but the intercept, 7 Newton steps)
- **Half blend:** `logit ph = 0.5·logit p0 + 0.5·logit p2`
- **Comparator:** last-20 frequency `pe = (count of window games ≥ k + 0.5) / (n + 1)`

Population: mean minutes ≥ 15. Test set: 2,776 player-games on 28 slate dates (Nov 11–17, Dec 1–25).

### 5.2 Walk-forward results [C]

Brier scores; differences carry date-clustered standard errors.

| Cell | Rows | Base rate | Last-20 | Shape | 13-feature | 5-feature | Half blend | Shape − last-20 | 5-feature − shape | Half − shape |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Points up | 8,986 | 0.0837 | 0.0723 | 0.0700 | 0.0698 | 0.0693 | 0.0693 | −0.0023 ± 0.0005 | −0.0007 ± 0.0004 | −0.0007 ± 0.0002 |
| Rebounds up | 9,818 | 0.0662 | 0.0587 | 0.0573 | 0.0574 | 0.0571 | 0.0568 | −0.0015 ± 0.0005 | −0.0002 ± 0.0005 | −0.0005 ± 0.0002 |
| Assists up | 9,943 | 0.0414 | 0.0381 | 0.0364 | 0.0369 | 0.0367 | 0.0361 | −0.0018 ± 0.0003 | +0.0003 ± 0.0004 | −0.0003 ± 0.0002 |
| Points floor | 3,230 | 0.8988 | 0.0886 | 0.0859 | 0.0888 | 0.0865 | 0.0855 | −0.0027 ± 0.0007 | +0.0006 ± 0.0009 | −0.0003 ± 0.0004 |
| Rebounds floor | 2,478 | 0.9169 | 0.0763 | 0.0740 | 0.0758 | 0.0747 | 0.0742 | −0.0024 ± 0.0009 | +0.0008 ± 0.0003 | +0.0002 ± 0.0001 |
| Assists floor | 956 | 0.9289 | 0.0671 | 0.0643 | 0.0644 | 0.0635 | 0.0635 | −0.0028 ± 0.0012 | −0.0008 ± 0.0008 | −0.0008 ± 0.0004 |

Log loss (last-20, shape, 13-feature, 5-feature): points up 0.2620, 0.2474, 0.2472, 0.2452; rebounds up 0.2224, 0.2085, 0.2077, 0.2065; assists up 0.1571, 0.1370, 0.1381, 0.1365; points floor 0.3112, 0.2973, 0.3058, 0.2981; rebounds floor 0.2839, 0.2691, 0.2748, 0.2721; assists floor 0.2537, 0.2414, 0.2362, 0.2367.

Readings:

- The shape arm is the solid result. It beats the last-20 frequency everywhere.
- The 13-feature arm adds nothing and hurts floors. This matches CLA-011 §4 and CLA-024 §2.1.
- The 5-feature arm at full strength is not distinguishable from shape (best case points up, z = −1.75). It over-predicts: mean prediction 0.0896 against a 0.0837 base rate for points, 0.0704 against 0.0662 for rebounds, 0.0479 against 0.0414 for assists.
- **Context does not help floors.** Rebounds floor is significantly worse with it. Floors use the shape arm only.
- The five features were picked by sign stability on these same folds, and the half weight after that. Both are forking paths. The half-blend intervals above are optimistic.

**Last block as a holdout** (Dec 16–25, 7 slate dates; weights frozen from Nov 4–Dec 15):

| Cell | Rows | Base rate | Last-20 | Shape | 5-feature | Half blend |
|---|---:|---:|---:|---:|---:|---:|
| Points up | 2,699 | 0.0760 | 0.0648 | 0.0634 | 0.0619 | 0.0623 |
| Rebounds up | 2,925 | 0.0650 | 0.0570 | 0.0564 | 0.0558 | 0.0558 |
| Assists up | 2,970 | 0.0394 | 0.0364 | 0.0348 | 0.0354 | 0.0348 |
| Points floor | 934 | 0.9069 | 0.0840 | 0.0786 | 0.0767 | 0.0774 |
| Rebounds floor | 720 | 0.9319 | 0.0626 | 0.0616 | 0.0615 | 0.0615 |
| Assists floor | 278 | 0.9460 | 0.0522 | 0.0511 | 0.0501 | 0.0502 |

### 5.3 Calibration of the shape arm [C]

Predicted → observed, percent (rows).

**Breakout region**

| Bin | Points | Rebounds | Assists |
|---|---|---|---|
| under 3% | 1.5 → 1.7 (3,244) | 1.5 → 1.1 (4,304) | 0.8 → 0.6 (6,109) |
| 3–6% | 4.4 → 3.8 (1,700) | 4.4 → 4.6 (1,876) | 4.3 → 4.3 (1,198) |
| 6–10% | 7.8 → 8.3 (1,200) | 7.8 → 8.7 (1,270) | 7.8 → 7.7 (1,088) |
| 10–15% | 12.4 → 11.9 (1,040) | 12.5 → 13.1 (1,067) | 12.4 → 11.8 (822) |
| 15–25% | 19.6 → 20.6 (1,309) | 19.1 → 20.3 (1,283) | 18.1 → 19.8 (718) |
| 25–40% | 27.3 → 28.2 (493) | 25.1 → 33.3 (18) | 25.9 → 25.0 (8) |

**Floor region**

| Bin | Points | Rebounds | Assists |
|---|---|---|---|
| 75–85% | 80.2 → 83.0 (858) | 81.1 → 83.0 (481) | 83.1 → 85.7 (84) |
| 85–90% | 87.5 → 89.8 (492) | 87.7 → 90.9 (638) | 87.8 → 89.1 (293) |
| 90–95% | 92.8 → 93.0 (615) | 92.5 → 92.4 (632) | 92.8 → 93.9 (295) |
| 95–98% | 96.6 → 97.0 (526) | 96.5 → 98.9 (446) | 96.4 → 97.5 (198) |
| 98%+ | 98.9 → 99.1 (452) | 98.8 → 97.8 (226) | 98.8 → 98.8 (86) |

The one floor bin that misses on the unsafe side is rebounds 98%+ (97.8% observed, 5 failures in 226). Cap rebounds floor probabilities at 0.975 until more data arrives.

For contrast, the last-20 frequency is badly off in places: rebounds breakout 12.0 → 8.4 (1,481 rows), rebounds floor 96.6 → 94.9 (974), assists breakout 3.9 → 1.7 (4,434). The full-strength 5-feature arm overshoots its top bins: points 44.7 → 36.9 (65), rebounds 48.5 → 34.0 (50), assists 50.2 → 29.7 (37).

### 5.4 Frozen weights v0 [C]

Trained on Nov 4–Dec 15 (the fold-4 fit). Order: intercept, `z`, `z²`, `lm`, then `tr`, `vs`, `dormv`, `pfr`, `itt`.

| Model | Shape arm | Context arm |
|---|---|---|
| Points up | 0.268, −1.119, 0.043, −0.428 | −0.111, −1.104, 0.039, −0.417, 0.171, 0.328, 0.037, −0.073, 0.031 |
| Rebounds up | −0.439, −1.548, 0.045, −0.380 | −0.763, −1.456, 0.018, −0.353, 0.271, 0.228, 0.168, −0.079, −0.074 |
| Assists up | −0.177, −1.483, −0.031, 0.009 | −0.778, −1.304, −0.080, 0.067, 0.226, 0.442, 0.163, −0.064, 0.194 |
| Points floor | −0.203, −0.888, 0.127, 0.119 | not used |
| Rebounds floor | 0.438, −0.398, 0.514, −0.367 | not used |
| Assists floor | 0.266, −0.645, 0.566, −0.258 | not used |

Worked check [C, by hand]: 22-point scorer, rung 35. `z = 12.5 / sqrt(23) = 2.606`, `lm = 0.635`. Shape logit = 0.268 − 2.916 + 0.292 − 0.272 = −2.628, so **P(35+) = 6.7%** (base rate 5.7%). With 30 fresh vacated points (`vs = 2`) and other context at zero the context logit is −2.332, and the half blend gives **7.7%**; with no vacancy it gives 5.7%.

---

## 6. What moves the right tail

### 6.1 Sign stability of the five kept features [C]

Context-arm weights by fold (training window grows left to right).

| Feature | Points up | Rebounds up | Assists up |
|---|---|---|---|
| `tr` | 0.252, 0.132, 0.071, 0.171 | 0.269, 0.379, 0.240, 0.271 | 0.510, 0.273, 0.169, 0.226 |
| `vs` | 0.613, 0.424, 0.349, 0.328 | 0.341, 0.370, 0.311, 0.228 | 0.436, 0.368, 0.242, 0.442 |
| `dormv` | −0.221, −0.009, −0.060, 0.037 | 0.370, 0.284, 0.216, 0.168 | 0.361, 0.514, 0.344, 0.163 |
| `pfr` | −0.004, −0.117, −0.063, −0.073 | −0.025, −0.079, −0.058, −0.079 | −0.136, −0.089, −0.122, −0.064 |
| `itt` | −0.039, 0.050, 0.008, 0.031 | 0.069, 0.043, −0.020, −0.074 | 0.245, 0.183, 0.122, 0.194 |

- Minutes trend and fresh vacancy are positive in all twelve fits. Both shrink as training grows, which suggests early-fold overfit.
- The dormant-rate term works for rebounds and assists and **not for points**.
- A foul-prone player breaks out less in every fit. The effect is small.
- Implied team total matters only for assists.

### 6.2 Calibration inside the flags [C]

Breakout-region rows, out of fold. Observed against shape and full-strength context, in percent; the last column is observed minus shape with a date-clustered standard error.

| Stat | Flag | Rows (player-games) | Observed | Shape | Context | Observed − shape |
|---|---|---:|---:|---:|---:|---:|
| Rebounds | `DET` | 1,171 (333) | 11.1 | 6.7 | 12.0 | +4.4 ± 1.0 |
| Rebounds | `VAC` | 2,411 (683) | 7.7 | 6.3 | 9.9 | +1.4 ± 0.9 |
| Rebounds | `TREND` | 1,399 (390) | 8.9 | 6.4 | 10.6 | +2.6 ± 1.1 |
| Rebounds | new starter tonight | 600 (169) | 11.2 | 6.0 | 9.6 | +5.2 ± 1.7 |
| Rebounds | `ANY` | 4,054 (1,147) | 8.0 | 6.4 | 9.3 | +1.6 ± 0.7 |
| Rebounds | none | 5,764 (1,629) | 5.7 | 6.4 | 5.4 | −0.7 ± 0.3 |
| Points | `VAC` | 4,375 (1,351) | 9.9 | 8.1 | 11.1 | +1.8 ± 0.5 |
| Points | `TREND` | 1,240 (390) | 11.6 | 7.8 | 10.6 | +3.9 ± 1.2 |
| Points | `DET` | 449 (141) | 6.2 | 7.3 | 9.7 | −1.0 ± 1.4 |
| Points | new starter tonight | 542 (169) | 13.3 | 7.3 | 9.8 | +5.9 ± 2.2 |
| Points | `ANY` | 4,997 (1,545) | 9.8 | 8.1 | 10.6 | +1.7 ± 0.5 |
| Points | none | 3,989 (1,231) | 6.6 | 8.4 | 6.9 | −1.8 ± 0.5 |
| Points | 30+ minute player, `VAC` | 1,261 (393) | 10.9 | 9.7 | 13.4 | +1.2 ± 0.9 |
| Points | 30+ minute player, no `VAC` | 1,505 (467) | 7.6 | 10.0 | 8.7 | −2.3 ± 0.9 |
| Assists | `VAC` | 4,176 (1,158) | 5.2 | 4.1 | 6.4 | +1.1 ± 0.4 |
| Assists | `TREND` | 1,408 (390) | 5.2 | 3.7 | 6.5 | +1.5 ± 0.8 |
| Assists | `ANY` | 5,049 (1,399) | 5.0 | 4.1 | 6.1 | +0.9 ± 0.4 |
| Assists | none | 4,894 (1,377) | 3.3 | 4.3 | 3.4 | −1.0 ± 0.2 |

The truth sits between the two arms in every flagged row, which is why the half blend is the candidate. "New starter tonight" is the strongest single signal and is not in the model because it is only known once lineups are confirmed; it enters as a late flag (§10).

Ranking by the ratio context ÷ shape sorts outcomes in the right direction:

| Ratio | Points: rows, observed / shape | Rebounds | Assists |
|---|---|---|---|
| 1.5 or more | 1,413, 10.8 / 7.0 | 1,548, 9.5 / 6.2 | 1,695, 6.5 / 4.7 |
| under 0.9 | 3,480, 6.1 / 7.6 | 4,341, 5.0 / 5.9 | 5,007, 2.4 / 3.4 |

Top decile by context probability hit 27.8% for points (26.1% when ranked by shape, 23.4% by last-20), 22.6% for rebounds (21.4%, 21.4%) and 18.7% for assists (19.0%, 16.2%). The ranking gain over shape is small.

### 6.3 Stars: points breakouts by condition [C]

Players averaging 28+ minutes and 18+ points; 580 player-games. B1 and B2 hit rates in percent with date-clustered standard errors.

| Condition (known before tip) | n | B1 | B2 |
|---|---:|---:|---:|
| All | 580 | 14.0 ± 1.2 | 5.2 ± 1.1 |
| Fresh vacated points under 5 | 207 | 11.6 ± 2.3 | 2.9 ± 1.2 |
| Fresh vacated points 5–20 | 224 | 14.3 ± 1.9 | 5.4 ± 1.8 |
| Fresh vacated points 20+ | 149 | 16.8 ± 3.0 | 8.1 ± 2.9 |
| Favoured by 10+ | 59 | 16.9 ± 4.7 | 8.5 ± 3.6 |
| Favoured by 5–10 | 131 | 19.8 ± 3.5 | 6.1 ± 2.0 |
| Spread inside ±5 | 254 | 9.8 ± 1.7 | 3.5 ± 1.2 |
| Underdog by 5+ | 136 | 14.7 ± 2.2 | 5.9 ± 2.1 |
| Implied team total 116+ | 176 | 16.5 ± 2.9 | 6.3 ± 1.8 |
| Implied team total under 110 | 176 | 13.1 ± 2.2 | 6.3 ± 1.7 |
| Opponent allows 116+ points | 172 | 16.9 ± 3.0 | 4.7 ± 1.8 |
| Opponent allows under 111 | 207 | 13.5 ± 2.1 | 6.3 ± 1.5 |
| Opponent allows 26.5+ free throws | 161 | 13.0 ± 2.3 | 3.7 ± 1.3 |
| Opponent allows under 23.5 free throws | 206 | 11.2 ± 2.1 | 3.4 ± 1.4 |
| Back-to-back | 84 | 13.1 ± 2.9 | 8.3 ± 3.0 |

| Condition (realized, not usable before tip) | n | B1 | B2 | Minutes vs mean |
|---|---:|---:|---:|---:|
| Overtime | 23 | 34.8 ± 7.0 | 13.0 ± 8.2 | +6.5 |
| Final margin inside 8 | 201 | 19.9 ± 2.8 | 8.0 ± 2.3 | +1.4 |
| Final margin 20+ | 103 | 5.8 ± 2.1 | 2.9 ± 1.6 | −4.3 |
| Minutes 4+ above mean | 97 | 26.8 ± 5.0 | 13.4 ± 4.1 | +5.8 |
| Minutes 4+ below mean | 111 | 2.7 ± 1.4 | 0.9 ± 0.9 | −8.0 |

- The right tail is a minutes story. Four extra minutes roughly doubles a star's B1 rate; four fewer nearly removes it.
- A 22-point scorer's 35+ rate moves from about 3% with no vacancy to about 8% with 20+ fresh vacated points. The gap is 5.2 points with a standard error near 3.1, so it is suggestive only.
- **Pregame spread did not predict the blowout penalty.** Big favourites broke out as often as anyone. The low cell is close-spread games, which I cannot explain and treat as noise until replicated. Do not apply a spread-based haircut to breakout probabilities (CLA-011 §4 records a fixed blowout haircut as a negative result).
- Opponent defense, free-throw environment and pace cells are all inside two standard errors of each other.

---

## 7. The Vučević rebound lesson

### 7.1 What happened [V]

In this season's data he is an Orlando bench big averaging about 10 minutes.

| Slate | Role | Minutes | Rebounds | Last-20 mean | Per-36 rate | Fresh vacated minutes | Fresh frontcourt rebounds out |
|---|---|---:|---:|---:|---:|---:|---:|
| Dec 16 | bench | 12 | 6 | 2.9 | 10.2 | 34 | 6.4 |
| Dec 18 | **start** | 33 | 11 | 3.1 | 10.7 | 77 | 14.9 |
| Dec 19 | bench | 31 | 9 | 3.5 | 10.9 | 46 | 5.8 |
| Dec 21 | **start** | 26 | 7 | 3.8 | 10.8 | 54 | 11.4 |

His window maximum before Dec 18 was 6 rebounds. Any model reading the last-20 mean saw a 3-rebound player.

One caveat on the premise. The loss ledger (`research/loss_autopsy/LESSONS.md:753,762`) records his Dec 23 losses on a 3+ threes NO and a 15+ points NO, not on a rebounds leg, and the tracker panel has no rebounds leg on him. I found no placed rebounds NO leg that he broke. The rebound jump above is real in the box scores and is the same mechanism (promotion into vacated frontcourt minutes), so I treat it as the lesson the brief means.

Frozen-weight probabilities [C]. He is below the 15-minute fitting population, so these are an **extrapolation**.

| Slate | Rung | Last-20 | Shape | Half blend | Context | Actual |
|---|---|---:|---:|---:|---:|---:|
| Dec 18 | 6+ | 13.2% | 14.3% | 27.1% | 45.3% | 11 |
| Dec 18 | 8+ | 2.6% | 4.0% | 8.6% | 17.3% | 11 |
| Dec 18 | 10+ | 2.6% | 1.1% | 2.5% | 5.2% | 11 |
| Dec 19 | 8+ | 7.5% | 5.7% | 10.0% | 16.9% | 9 |
| Dec 21 | 6+ | 21.4% | 22.1% | 36.5% | 53.7% | 7 |

On Dec 18 a NO 8+ rebounds leg looked 96% safe to the shape arm and 97% to the last-20 frequency. The context arm said 83%. No arm made 11 rebounds likely; what the flags do is move the leg out of the 90%+ class.

### 7.2 Does the pattern generalize? [C]

**Players under 15 minutes** (669 player-games):

| Group | n | Rebounds 6+ | Rebounds 8+ | New window max | Minutes vs mean |
|---|---:|---:|---:|---:|---:|
| All | 669 | 13.0 ± 1.2 | 5.7 ± 0.8 | 9.7 | +2.3 |
| `DET` | 291 | 18.6 ± 2.2 | 8.9 ± 1.7 | 10.3 | +2.8 |
| not `DET` | 378 | 8.7 ± 1.3 | 3.2 ± 0.9 | 9.3 | +1.8 |
| Dormant big, fresh frontcourt rebounds out 6+ | 101 | 29.7 ± 4.0 | 11.9 ± 3.4 | 14.9 | +4.5 |
| Dormant big, fresh frontcourt rebounds out 12+ | 24 | 41.7 ± 10.6 | 20.8 ± 9.9 | 37.5 | +7.4 |
| Started tonight (lineup-confirmed) | 44 | 40.9 ± 9.5 | 18.2 ± 6.2 | 22.7 | +10.1 |
| Big who started tonight | 33 | 54.5 ± 10.4 | 24.2 ± 7.8 | 24.2 | +10.2 |

**Players at 15+ minutes** (3,296 player-games; B1 as in §3.1): all 9.1 ± 0.6; dormant rate 3+ 13.9 ± 1.1 (n = 676); fresh frontcourt rebounds out 8+ 14.6 ± 1.7 (371); `DET` 17.7 ± 1.6 (367); `DET` with frontcourt rebounds out 6+ 21.6 ± 2.7 (176); new starter tonight 15.9 ± 3.1 (201).

**Out of fold, first rung above the mean** (first even rung at or above `mu + 2`):

| Group | Player-games | Observed | Shape | Last-20 | Observed − shape |
|---|---:|---:|---:|---:|---:|
| `DET` big with `VAC` | 127 | 33.1% | 15.6% | 21.3% | +17.5 ± 4.6 |
| `DET`, all | 333 | 26.1% | 15.3% | 20.9% | +10.8 ± 2.3 |
| No flag | 1,629 | 13.9% | 15.0% | 16.0% | −1.2 ± 0.8 |

The elevation is concentrated in forwards and centers (+4.8 ± 1.2 across rungs, 286 player-games) and is not established for guards (+2.0 ± 2.1, 47).

### 7.3 Where the rung sits against the window maximum [C]

| Rung vs last-20 maximum | Flag | Rows | Observed | Shape |
|---|---|---:|---:|---:|
| At or below | `ANY` | 1,788 | 13.9% | 11.0% |
| At or below | none | 2,455 | 10.3% | 11.3% |
| Above | `ANY` | 2,266 | 3.3% | 2.7% |
| Above | none | 3,309 | 2.3% | 2.8% |
| Above | `DET` | 558 | 3.6% | 2.8% |

A rung above the window maximum stays about 96–97% safe even when flagged. That agrees with CLA-074's headroom rule and bounds the veto: it is for rungs the player has already reached.

### 7.4 The veto rule (shadow)

```
REB_CEILING_ELEVATED(player, rung) =
      DET                                      # dormant rate with 30+ fresh vacated minutes
   or (confirmed starter tonight and start share <= 0.3)
   or (ANY and rung <= last-20 maximum)

VETO NO-ceiling leg when REB_CEILING_ELEVATED and any of:
   a) model_p - side_ask >= 0.03              # our model is more confident than the market
   b) side_ask < 0.90                         # the market itself does not call it a lock
   c) player is a forward or center with FRB >= 12
Otherwise allow, with model probability replaced by min(model_p, side_ask).
```

The same form applies to points with `VAC` or `TREND` in place of `DET`, and to assists with `VAC`, `TREND` or `DET`.

### 7.5 Evidence on real legs [C]

Real Kalshi NO legs in the breakout region, Dec 3–25 (15 slate dates), joined to out-of-fold flags. Hit and ask in percent. "Flagged" here means `ANY` for all three stats. The narrower `REB_CEILING_ELEVATED` rule was not scored separately on priced legs, apart from the `DET` rows.

| Set | n | Hit | Ask | Raw `model_p` | Hit − ask | Hit − model |
|---|---:|---:|---:|---:|---:|---:|
| All three stats | 3,651 | 85.8 | 86.6 | 84.7 | −0.8 ± 0.5 | +1.1 ± 0.7 |
| Model ≥ ask + 0.03, flagged | 416 | 76.0 | 75.6 | 84.3 | +0.4 ± 2.6 | **−8.3 ± 2.8** |
| Model ≥ ask + 0.03, not flagged | 130 | 80.0 | 76.5 | 82.9 | +3.5 ± 4.1 | −2.9 ± 4.2 |
| Model < ask + 0.03, flagged | 1,511 | 87.4 | 88.3 | 84.9 | −0.9 ± 0.8 | +2.5 ± 1.0 |
| Model < ask + 0.03, not flagged | 1,594 | 87.3 | 88.7 | 84.8 | −1.4 ± 0.8 | +2.6 ± 0.7 |
| Rebounds, `DET` | 141 | 78.7 | 81.7 | 82.4 | −3.0 ± 3.5 | −3.7 ± 3.9 |
| Rebounds, `DET`, model ≥ ask + 0.03 | 40 | 65.0 | 74.0 | 82.7 | −9.0 ± 8.8 | −17.7 ± 8.6 |
| Rebounds, model ≥ 0.92, flagged | 80 | 95.0 | 94.0 | 93.4 | +1.0 ± 1.9 | |
| Rebounds, model ≥ 0.92, not flagged | 93 | 98.9 | 95.2 | 93.5 | +3.7 ± 1.0 | |

Readings:

- **Rule (a) is the supported one.** The flagged, model-above-ask set is 11% of legs and misses the model by 8.3 points.
- **No rule beats the ask.** Flagged legs hit their ask in every row. Do not describe this detector as an edge.
- **Rule (b) is not an edge claim.** Flagged rebounds NO legs asked under 0.90 hit about 80% [C, derived from the table cells], the same as their ask. The rule only keeps sub-80% legs out of lock tickets.
- At a 0.90+ ask, flagged rebounds NO legs hit 97.5% (n = 199) against 92.9% unflagged (n = 326). **A blanket flag veto at high asks would have removed good legs.** That is why the veto needs (a), (b) or (c).
- Rule (c) rests on 24 low-minute player-games (§7.2) and no priced legs. It is the weakest part.
- The shape arm was itself over-confident on rebounds `DET` legs: 88.9% predicted against 78.7% hit.

### 7.6 Fit with the production gate [V]

`research/live_snipe/preplacement_gate.py` as read at about 6:44 PM PT on Dec 26 (lines 3551–3563; the file changes during the day, so re-grep `BP87_`):

- `MAX_TICKETS_PER_NO_LEG_SLATE = 1`.
- `BP87_EXTREME_TAIL_NO_MIN_RUNG = {"KXNBAREB": 16.0, "KXNBAPTS": 35.0}`, with side ask ≥ 0.92 and `model_p` ≥ 0.92.

So rebounds NO below 16+ and points NO below 35+ are already refused. The Vučević-type legs (6+, 8+) cannot be placed today. The veto still matters in three places:

1. **Legs BP-87 allows.** Points 35+ NO: 85 real legs hit 78.8% against an 85.5% ask (−6.7 ± 5.8; CLA-074 found the same). Flagged: 72.7% (n = 44, ask 85.1%). Not flagged: 85.4% (n = 41, ask 85.9%). The split is about 1.5 standard errors before clustering, so it is a lead, not a result. Rebounds 16+ NO: 48 legs, 85.4% against 84.0%, no flag effect visible.
2. **Assists NO legs**, which BP-87 does not cover.
3. **Any future role-relative relaxation of BP-87** (CLA-074 §4.7 proposes one). This flag is the condition such a change would need.

These priced samples include legs below the gate's 0.92 ask floor. I did not re-run the gate on them.

---

## 8. Floors for `*PROT` YES legs

### 8.1 Model floors [C]

Floor-region rows where the shape arm says 90% or more, out of fold.

| Stat | Rows | Failure rate | Expected (1 − p0) |
|---|---:|---:|---:|
| Points | 1,593 | 4.0% | 4.2% |
| Rebounds | 1,304 | 4.4% | 5.0% |
| Assists | 579 | 4.1% | 5.1% |

Failure rate by pregame condition (rows in brackets; "exp" is the model's expected failure rate):

| Condition | Points | Rebounds | Assists |
|---|---|---|---|
| `CLEAN_FLOOR` | 3.3% (914; exp 3.8) | 3.5% (539; exp 4.6) | 2.7% (372; exp 4.9) |
| SD of last-10 minutes under 3 | 1.3% (231; exp 4.1) | 2.9% (175) | 0.0% (101) |
| SD of last-10 minutes 6+ | 6.3% (176) | 7.6% (251) | 12.0% (50) |
| Back from an absence | 5.4% (112) | 9.6% (83; exp 5.3) | 2.4% (41) |
| Last-3 minutes 4+ below mean | 1.5% (67) | 10.0% (70) | (18 rows) |
| Back-to-back | 3.2% (222) | 5.4% (184) | 9.5% (84; exp 5.3) |
| Start share under 0.5 | 2.6% (116) | 6.2% (177) | 15.8% (38) |
| Favoured by 10+ | 3.6% (140) | 3.3% (121) | 3.4% (58) |
| Underdog by 10+ | 5.2% (115) | 3.9% (77) | 7.3% (41) |

Realized conditions (not usable before tip): minutes 8+ below the mean gives 28.2% failure for points (n = 85), 24.4% for rebounds (82), 19.2% for assists (26). A final margin of 20+ gives 9.9% for rebounds (172) against 5.2% expected, and no clear effect for points (5.6%) or assists (2.5%).

Readings:

- Minutes stability is the cleanest floor signal. The stable-minutes points cell is 2.8 ± 0.7 points safer than the model says.
- **A pregame big spread did not raise floor failures.** Favourites by 10+ were at or below average.
- The assists cells for back-to-backs and bench players are small samples.

### 8.2 Real YES legs [C]

Floor-region YES legs, standard (not `*PROT`) tickers, 1,408 legs:

| Set | n | Hit | Ask | Production `cp` | Shape |
|---|---:|---:|---:|---:|---:|
| All | 1,408 | 86.9 | 86.7 | 86.2 | 85.7 |
| Shape ≥ 0.95 | 42 | 95.2 | 93.8 | 93.5 | 95.8 |
| Shape 0.90–0.95 | 308 | 91.6 | 92.2 | 91.9 | 92.4 |
| Shape < 0.90 | 1,058 | 85.3 | 84.8 | 84.3 | 83.4 |
| Shape ≥ 0.95 and `CLEAN_FLOOR` | 20 | 100.0 | 96.2 | 95.7 | 95.9 |

Brier: ask 0.109, `cp` 0.109, shape 0.111. A four-weight model with no market input is within 0.002 of the ask on these legs.

By stat at shape ≥ 0.90: points 87.5% hit against 93.0% predicted and an 89.7% ask (n = 96, −5.5 ± 3.2); rebounds 91.6% against 92.0% (131); assists 95.9% against 93.4% (123). On the points legs the ask was lower than the model and the ask was right. Same rule as §7.4: **when the model is above the ask, use the ask.**

### 8.3 Floor rule (shadow)

```
P_floor(player, rung) = min(shape_p0, side_ask)          # rebounds capped at 0.975
PROT_FLOOR_OK = P_floor >= 0.90 and CLEAN_FLOOR
PROT_FLOOR_A  = P_floor >= 0.95 and CLEAN_FLOOR
```

`*PROT` legs were not in any dataset here. Whether the protected version changes hit rates (a void on early exit, for example) is covered by CLA-038 and CLA-039 and is not tested in this report.

---

## 9. What the market already knows

| Question | Answer from real legs |
|---|---|
| Do flags find NO legs that under-hit their ask? | No. Points −1.5 ± 1.0 flagged against −1.2 ± 1.2 unflagged; rebounds +1.2 ± 1.9 against −0.6 ± 1.2; assists −1.0 ± 1.8 against −1.6 ± 1.3 |
| Do flags find legs where our model is wrong? | Yes, when the model is above the ask: −8.3 ± 2.8 |
| Is the shape arm better than the ask on floors? | No. Brier 0.111 against 0.109 |
| Can breakout YES legs be tested on prices? | No. Only 6 such legs exist in the panel |

This agrees with CLA-024 §2.1 ("prices appear to include it already") and CLA-058 (flags predicted shocks, yet flagged legs still out-hit their ask). The brief ranks true hit probability and calibration above quote EV, and that is where this detector contributes.

---

## 10. Shadow output

### 10.1 File and schema

`research/claude_architect/shadow/cla082_right_tail_<slate_date>.jsonl`, one row per player, stat and rung. Written at tip − 30 minutes, and again at lineup confirmation with `late_flags` filled.

```json
{
  "schema": "cla082.v0",
  "slate_date": "2026-12-27",
  "generated_utc": "2026-12-28T00:05:00Z",
  "event_id": "4019xxxxx",
  "player_id": "…", "player": "…", "team": "ORL", "opp": "TOR", "pos": "C",
  "stat": "reb", "rung": 8, "region": "up",
  "mu20": 3.1, "max20": 6, "per36": 10.7, "min20": 10.5, "min_l3": 12.0, "min_sd10": 2.1,
  "features": {"z": 2.17, "lm": -1.09, "tr": 0.38, "vs": 2.48, "dormv": 6.50, "pfr": -1.08, "itt": -0.50},
  "vacancy": {"fresh_minutes": 77, "fresh_stat": 14.9, "out_ids": ["…"], "status_source": "official_report_utc"},
  "p_shape": 0.040, "p_context": 0.173, "p_half": 0.086, "p_last20": 0.026,
  "lift": 2.15,
  "flags": ["DET", "VAC"], "late_flags": ["NEW_STARTER"],
  "ceiling_elevated": true,
  "clean_floor": false,
  "kalshi": {"ticker": "KXNBAREB-…-8", "yes_ask": null, "no_ask": null, "prot_ticker": null},
  "prod": {"model_p_no": null, "cal_p_no": null},
  "veto_no": {"fired": true, "rule": "a|b|c", "p_no_capped": 0.914},
  "bp87_status": "refused_rung_below_16",
  "outcome": null
}
```

`lift = p_half / p_shape`. `outcome` is filled by the post-slate grader. Vacancy must come from timestamped official reports (CLA-003 layer), not from the box score, or the shadow repeats the leak in §2.1.

### 10.2 Ranking format (one markdown block per slate)

```
A. BREAKOUT WATCH (upside)      sort: lift desc; keep lift >= 1.3 and p_half >= 0.08; first rung at or above mu + delta per player-stat
   rank | player | stat rung+ | mu20 | p_shape | p_half | lift | flags | yes_ask

B. PROT FLOORS (YES)            sort: P_floor desc; keep PROT_FLOOR_OK; highest qualifying rung per player-stat
   rank | player | stat rung+ | mu20 | p_shape | yes_ask | P_floor | min_sd10 | class A/OK

C. CEILING VETO (NO)            every NO-ceiling candidate with ceiling_elevated
   player | stat rung+ | max20 | no_ask | model_p_no | p_no_capped | rule fired | bp87_status

D. CEILING ALTERNATES (NO)      unflagged NO candidates, one row per PLAYER, sorted by min(model_p_no, no_ask) desc
   player | stat rung+ | no_ask | min(model, ask) | tickets already using this leg
```

Block D exists for a standing rule: when a safer ceiling rung has reached its exposure cap (BP-87 allows one ticket per NO leg per slate), **the builder takes the next player in block D. It never drops to a tighter rung on the same player.** Block D therefore lists one rung per player.

Sample rows for block A from the held-out Dec 21 slate [C] (out-of-fold probabilities):

| Player | Leg | Last-20 mean | Shape | Half | Lift | Fresh stat out | Minutes trend | Actual |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Kel'el Ware | rebounds 10+ | 8.0 | 25.2% | 42.1% | 1.67 | 12.9 | +8.5 | 10 (hit) |
| Carter Bryant | rebounds 6+ | 2.1 | 5.8% | 9.7% | 1.69 | 16.2 | +9.2 | 8 (hit) |
| Ousmane Dieng | assists 6+ | 2.4 | 5.8% | 10.9% | 1.88 | 10.5 | +7.2 | 6 (hit) |
| Julian Champagnie | assists 4+ | 1.4 | 9.5% | 16.6% | 1.75 | 12.2 | +4.1 | 4 (hit) |
| Dylan Harper | assists 8+ | 4.7 | 12.3% | 21.5% | 1.75 | 12.2 | +2.0 | 7 (miss) |
| Stephon Castle | assists 10+ | 6.4 | 12.9% | 22.1% | 1.72 | 12.2 | +0.8 | 6 (miss) |
| Nate Ament | rebounds 6+ | 2.6 | 10.1% | 16.8% | 1.67 | 12.9 | +8.0 | 1 (miss) |

The table shows seven of the nine top-lift rows. Four of the nine hit against 1.6 expected from the half blend. One slate proves nothing; the rows show the format.

Sample block B rows, same slate: assists 2+ for a 7.9-assist guard (98.7%), points 10+ for a 26.5-point scorer (98.4%), rebounds 2+ for an 8.5-rebound big (98.3%). All eight listed floors hit.

### 10.3 Standing rules carried into any ticket built from this file

- Kalshi parlays keep Protected Picks enabled. Every YES player prop uses its `*PROT` ticker. Block B is the only YES source.
- Dabble slips are exactly 16 legs. This file does not build slips.
- Exposure cap reached on a ceiling rung: switch player (block D), never tighten the rung.
- Rank by true hit probability (`P_floor`, `min(model, ask)`), not by quote EV.
- Stakes in dollars. The shadow stake is $0. This report requests no live stake.
- Six core sports only; this file is NBA.

---

## 11. Prototype Python (not executed in this session)

```python
import math

RUNGS = {"pts": range(5, 55, 5), "reb": range(2, 22, 2), "ast": range(2, 18, 2)}
CFG = {"pts": dict(d=4, dm=20, vs=15, ds=8.0),
       "reb": dict(d=2, dm=9,  vs=6,  ds=3.0),
       "ast": dict(d=2, dm=9,  vs=4,  ds=2.5)}
W_SHAPE = {("pts", "up"): [0.268, -1.119, 0.043, -0.428],
           ("reb", "up"): [-0.439, -1.548, 0.045, -0.380],
           ("ast", "up"): [-0.177, -1.483, -0.031, 0.009],
           ("pts", "fl"): [-0.203, -0.888, 0.127, 0.119],
           ("reb", "fl"): [0.438, -0.398, 0.514, -0.367],
           ("ast", "fl"): [0.266, -0.645, 0.566, -0.258]}
W_CTX = {"pts": [-0.111, -1.104, 0.039, -0.417, 0.171, 0.328, 0.037, -0.073, 0.031],
         "reb": [-0.763, -1.456, 0.018, -0.353, 0.271, 0.228, 0.168, -0.079, -0.074],
         "ast": [-0.778, -1.304, -0.080, 0.067, 0.226, 0.442, 0.163, -0.064, 0.194]}

def clip(x, a, b): return max(a, min(b, x))
def sig(x): return 1.0 / (1.0 + math.exp(-x))
def logit(p): return math.log(p / (1.0 - p))

def features(stat, win, ctx):
    """win: last-20 lists 'stat', 'min', 'pf'. ctx: min_l3, fresh_stat, fresh_minutes, total, team_spread."""
    c = CFG[stat]
    mu = sum(win["stat"]) / len(win["stat"])
    mins = sum(win["min"])
    per36 = sum(win["stat"]) / mins * 36
    pmin = mins / len(win["min"])
    dorm_raw = per36 - mu
    f = dict(
        tr=clip((ctx["min_l3"] - pmin) / 4, -2, 2),
        vs=clip(ctx["fresh_stat"] / c["vs"], 0, 3),
        dormv=clip(dorm_raw / c["ds"], 0, 3) * clip(ctx["fresh_minutes"] / 30, 0, 3),
        pfr=clip((sum(win["pf"]) / mins * 36 - 3.2) / 1.2, -2, 2),
        itt=(ctx["total"] / 2 - ctx["team_spread"] / 2 - 112) / 6)
    return mu, pmin, dorm_raw, f

def ladder(stat, win, ctx):
    c = CFG[stat]
    mu, pmin, dorm_raw, f = features(stat, win, ctx)
    out = []
    for k in RUNGS[stat]:
        if mu + c["d"] <= k <= mu + c["dm"]:
            region = "up"
        elif mu - c["dm"] <= k <= mu - c["d"]:
            region = "fl"
        else:
            continue
        z = (k - 0.5 - mu) / math.sqrt(mu + 1)
        x0 = [1.0, z, z * z, math.log(mu + 1) - 2.5]
        p_shape = sig(sum(w * x for w, x in zip(W_SHAPE[(stat, region)], x0)))
        row = dict(stat=stat, rung=k, region=region, mu20=mu, p_shape=p_shape)
        if region == "up":
            x = x0 + [f["tr"], f["vs"], f["dormv"], f["pfr"], f["itt"]]
            p_ctx = sig(sum(w * v for w, v in zip(W_CTX[stat], x)))
            p_half = sig(0.5 * logit(p_shape) + 0.5 * logit(p_ctx))
            row.update(p_context=p_ctx, p_half=p_half, lift=p_half / p_shape)
        elif stat == "reb":
            row["p_shape"] = min(p_shape, 0.975)
        out.append(row)
    flags = []
    if dorm_raw >= c["ds"] and ctx["fresh_minutes"] >= 30: flags.append("DET")
    if ctx["fresh_stat"] >= c["vs"]: flags.append("VAC")
    if ctx["min_l3"] - pmin >= 4: flags.append("TREND")
    if ctx.get("started_last") and ctx.get("start_share", 1) <= 0.3: flags.append("PROMO")
    return out, flags

def veto_no(stat, rung, flags, max20, model_p_no, no_ask, pos, fresh_stat, new_starter=False):
    if stat == "reb":
        elevated = ("DET" in flags) or new_starter or (bool(flags) and rung <= max20)
    elif stat == "pts":
        elevated = ("VAC" in flags) or ("TREND" in flags) or new_starter
    else:
        elevated = any(f in flags for f in ("VAC", "TREND", "DET")) or new_starter
    rule = None
    if elevated:
        if model_p_no - no_ask >= 0.03: rule = "a"
        elif no_ask < 0.90: rule = "b"
        elif stat == "reb" and pos in ("F", "C") and fresh_stat >= 12: rule = "c"
    return dict(ceiling_elevated=elevated, fired=rule is not None, rule=rule,
                p_no_capped=min(model_p_no, no_ask))

def clean_floor(gap, start_share, min_sd10, min_l3, pmin):
    return gap == 0 and start_share >= 0.9 and min_sd10 < 5 and (min_l3 - pmin) > -4 and pmin >= 28
```

The feature code matches the `jq` fit program term for term. Players under 15 mean minutes get the same formulas, marked `extrapolated: true`.

---

## 12. Promotion criteria (fixed before the forward run)

Forward shadow starts with the next slate. Weights, flags and thresholds stay frozen as written here. All standard errors are clustered by slate date.

| Gate | Requirement | Minimum sample |
|---|---|---|
| G0 data | Vacancy from timestamped official reports; no box-score absences in any feature | every row |
| G1 shape calibration | Floor rows at p ≥ 0.90: observed hit within 2 points of predicted in each of the three bins of §5.3; breakout bins within 2.5 points | 20 new slate dates and 600 floor rows per stat (300 for assists) |
| G2 context value | Half blend minus shape Brier below zero at z ≤ −2 for points up **and** rebounds up; "any flag" rows observed minus `p_half` inside ±1.5 points | 20 new slate dates, about 5,000 rows per cell |
| G3 veto value | Flagged legs with `model_p − ask ≥ 0.03`: hit minus model ≤ −4 points at z ≤ −2, and at least 4 points below the unflagged legs with the same gap | 300 new flagged legs (about 11 slates at the December pace) |
| G4 floors | `PROT_FLOOR_OK` rows fail at most 4%, upper 95% bound at most 6%; the same on real `*PROT` legs once logged | 500 rows; 150 real `*PROT` legs |
| G5 no harm | Legs removed by the veto have a lower hit rate than the legs kept, on the same slates | with G3 |

**Promotion steps.** G0 + G1: shape arm becomes the reference probability in the shadow file and the floor list may feed the Protected builder's candidate pool. G3 + G5: the veto may be proposed to the owner as a gate change. G2: the half blend replaces shape for breakout ranking. No step changes a stake; any live use starts at the stake the owner sets in dollars for that ticket class.

**Kill rules.** Half blend worse than shape over 20 dates: drop the context arm and keep flags as labels. Flagged rows over-predicted by more than 3 points: halve the blend weight again. Veto set hits at or above the kept set over 300 legs: remove rule (b) first, then (c).

**Power.** In December there were about 28 flagged model-above-ask legs per slate date. A −8 point gap with a 2.8 point standard error on 416 legs implies a −4 point threshold is detectable at about 300 legs only if the true gap is near the December estimate. If it is half that, G3 needs about 1,200 legs.

---

## 13. Paid feeds: forward-only use

Both vendor folders hold one snapshot dated 2026-12-26 [V, headers read; values not analysed]. A backtest on earlier games would use season-to-date numbers that include those games.

| File | Fields relevant here | Use |
|---|---|---|
| BBI `offensive_grades` | `off_archetype`, `role_line`, `Overall Shot Creation`, `Passing Creation Volume`, `On-Ball Gravity` | Who absorbs vacated usage: weight `FP` and `FA` toward creators |
| BBI `defensive_grades` | `Rim Protection`, `Post Defense`, `Perimeter Isolation Defense`, `Matchup Difficulty` | Opponent matchup for points; my box-score proxy showed nothing, so this is the next thing to try |
| CtG `league_four_factors` | `DEFENSE: ORB%`, `DEFENSE: FT Rate`, `DEFENSE: eFG%` | Rebound availability and foul environment per possession, garbage time removed |
| CtG `players_offensive_overview` | `Usage`, `AST%`, `AST:Usg` | Replace my `FGA + 0.44·FTA` usage proxy |
| CtG `players_onoff_efficiency` | `OFFENSE: ORB%`, `DEFENSE: ORB%` on/off | Whether a big's rebound rate survives more minutes |

Plan: store each daily snapshot with its fetch time, join on the name key in CLA-047, and test each field as a sixth feature after 30 snapshot dates under gate G2.

---

## 14. Risks and open items

| # | Risk | Effect | Mitigation |
|---|---|---|---|
| 1 | Absences taken from who played | Flag effects are upper bounds | G0; CLA-003 point-in-time layer |
| 2 | One season, 35 slate dates, a 13-day gap | Intervals too narrow; no replication | Forward gates; backfill 2025-26 box scores |
| 3 | Features and blend weight chosen on the test folds | Half-blend gain overstated | Frozen v0, G2 on new dates only |
| 4 | Rows for one player-game across rungs are correlated | Handled by date clustering, not modelled | Keep clustering; report player-game counts |
| 5 | Low-minute players sit outside the fitted population | The Vučević case is an extrapolation | Refit with a 8+ minute population after backfill |
| 6 | Real-leg panel is 15 dates, standard tickers only | No `*PROT` evidence, no breakout YES evidence | G4 logging |
| 7 | Close-spread stars broke out less (9.8% against 14–20%) | Unexplained; could tempt a rule | Do not act; re-check forward |
| 8 | Starting lineups arrive after the tip − 30 file | Strongest signal is late | `late_flags` rewrite at confirmation |
| 9 | Gate constants change during the day | Line numbers in §7.6 go stale | Re-grep `BP87_` before any proposal |

**Work orders** (for Freebuff or OpenCode; none touches production):

1. Build the shadow writer from §11 with vacancy from official report timestamps. Output to `research/claude_architect/shadow/`.
2. Post-slate grader that fills `outcome` and appends G1–G5 tallies to one JSONL ledger.
3. Backfill 2025-26 box scores and re-run the six fits with a second season and an 8+ minute population.
4. Log `*PROT` asks and settlements beside the floor list.
5. Store daily BBI and CtG snapshots with fetch times.

---

## 15. Reproduction

Folder `research/claude_architect/reports/CLA-082_scripts/`:

| File | Content |
|---|---|
| `pg82.jsonl` | 3,965 player-games: outcome, last-20 windows, closing line, fresh and raw vacancy, opponent and team as-of features, CLA-058 context |
| `oof_all.jsonl` | 24 weight rows (6 models × 4 folds) and 35,411 out-of-fold rows with `pe`, `p0`, `p1` (13-feature), `p2` (5-feature) and raw flag inputs |
| `legs82.jsonl` | 5,081 real Kalshi legs joined to out-of-fold rows |
| `README.md` | The `jq` programs and the pass list |

Inputs: `CLA-067_scripts/pg.jsonl`, `CLA-058_scripts/pg2.jsonl`, `CLA-077_scripts/nba_games.jsonl`, `CLA-053_scripts/nba_panel_box.jsonl`.
