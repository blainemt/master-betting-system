# CLA-183: Walk-Forward Validation: "Not done"

**Author:** Claude Architect (Worker 4) · **Date:** 2026-12-27 (run 01:23–01:45 PT) · **Status:** research / spec / prototype only. No bets, RFQs, production edits, database access, commits or web requests. Every proposal below carries $0 at risk.

## Executive summary

1. **The topic is a section heading, not a hypothesis.** "Not done" is the last section of `research/discovery/2026-12-26_discovery.md` (line 40). Its whole content is one bullet: *"Kaggle winners, r/sportsbook, r/nbaanalytics and other subreddits: not reachable within the budget."* There is no feature, filter or claim in it to validate. The brief generator promotes every `##`/`###` heading of a discovery note to a brief (`research/claude_architect/auto_replenish.py:123`); section 12 lists the sibling briefs with the same defect.
2. **I did not fetch those sources.** Web access is withheld in this runner and the brief restricts me to files on disk. Both source families are already on disk from other collectors, so I validated what they would have delivered:
   - **Subreddits:** the `reddit_alpha` harvest (5,102 threads, including 268 from r/sportsbook and 588 from r/NBAanalytics) was screened in CLA-096, which tested nine groups of signals. Nothing in r/sportsbook was left to test: its nine highest-scored threads are pick threads, a teaser discussion and anecdotes (section 1).
   - **Kaggle winners:** the 2026-12-17 scout note records the recipes of the 2026 March Machine Learning Mania winners: isotonic calibration on out-of-fold predictions, probability clipping, deliberate sharpening of 97%+ picks, an 80/20 blend with a simpler model, a margin-to-probability spline, and season-grouped validation. The note calls them "methods we have not tested". Isotonic was tested in CLA-103. **This report walk-forward tests the rest.**
3. **Sharpening 97%+ legs: REJECT.** Moving every 97%+ probability to 0.999 made the Brier score worse on every panel that has such legs: +0.00059 on 6,244 real Kalshi legs the model rates 90%+ (date-clustered z 6.6; log loss 0.281 to 0.328), +0.00010 on 54,665 NFL tail legs (z 10), +0.00013 on 21,753 NCAAB tail legs (z 6.5), +0.00018 on 3,291 NHL legs (z 3.0). Sharpening pays only if the 97%+ band hits above about 98.7–99.4%. Observed: 94.3% (production model), 97.7% (Kalshi mid), 94.6–99.1% (research tables).
4. **Clipping: REJECT as a new step.** A walk-forward-learned cap (0.94–0.95) improves the NCAAB production probability by 0.00066 Brier (z 3.9; 11 of 14 dates), which is 9% of what the mid recovers (0.00701). It does nothing in NBA. The NHL cap learned on Dec 8–25 (0.93) cost 0.00100 on the Dec 26 holdout. Applied to a calibrated input it costs accuracy: +0.00017 on the mid (z 2.4), +0.00062 on NCAAB tail tables (z 12), +0.00033 on NFL (z 11). Production already caps a degenerate model at 0.95 (`engine/alt_ladder.py:41`).
5. **80/20 blend with a simpler model: REJECT as a recipe; it is a diluted price anchor.** 0.8 × model + 0.2 × mid recovers 31% of the NCAAB gap. When the weight is learned on earlier dates it goes to zero on the model in every NCAAB fold after the first and every NHL fold. The blend is "use the mid" at one-fifth strength.
6. **Margin-to-probability table: no gain over the mid; keep as the no-quote fallback.** On 1,373 real Kalshi NCAAB total legs priced 90%+ the distance-from-close table scores 0.06982 against the mid's 0.06999 (difference −0.00017 ± 0.00024). It beats production `cal_p` (0.07251). This repeats CLA-119.
7. **None of the recipes raises realized hit rate.** Clipping and sharpening are monotone, so they do not change which legs rank highest. What they change is the claimed joint probability. On 13 walk-forward slates the model's top 16 legs (one per game) were claimed at 78.5% joint; sharpening raises that to 97.6%; 4 of 13 slates went 16-for-16 (30.8%). The mid's joint claim for the same legs was 30.5%. Ranking by the mid instead gave 9 perfect slates of 13 and 98.1% leg hit rate against 92.3%.
8. **Protected floors are not repaired by either recipe.** Placed `*PROT` YES props rated 90%+ hit 87.2% against 92.9% claimed (148 legs, Dec 21–25). Clip and sharpen move that Brier score by less than 0.0003 in either direction. `*PROT` legs asked at 97c or more went 63 for 63 (four dates), which cannot separate a 98% leg from a 99.9% leg: a true 98% leg set does that 28% of the time.
9. **Verdict: REJECT for promotion, all recipes, all six sports.** What survives is what CLA-103 and CLA-096 already ranked first: use the Kalshi mid on a tight quote as the leg probability. This report adds a third confirmation and a pre-bet audit field (`joint_ratio`, section 10) that would have flagged all 13 model-ranked slates.

---

## 0. Scope, method and evidence tags

**Scope.** NBA, NFL, NHL, NCAAB, NCAAF, MLB only. No soccer, tennis or UFC data was used.

**Tags.** [M] measured in this run from files on the box. [R] taken from an earlier report or its saved extract. [C] a claim recorded in a discovery note, not verified by me. [D] arithmetic on other numbers. [H] my judgment. [U] not verified.

**Tools.** Inline single-line `jq` only. Python and DuckDB are refused in this runner, so no parquet was read and the prototype in section 10.3 was **not executed**. No SQLite file was opened.

**Leak control.** Every fitted quantity (clip level, blend weight) for a test date uses only legs from strictly earlier slate dates of the same sport. Fixed recipes (clip at 0.95 or 0.975, sharpen at 0.97, 80/20) have no fitted parameter. Probabilities and quotes are the last pregame values; the 32 tracker rows whose last quote is after tip are excluded.

**Errors.** Standard errors are clustered on slate date unless stated (game for the NBA/NCAAB tail files and the single-date Dec 26 holdout, season-week for NFL). "ΔBrier" is recipe minus reference; negative is better.

---

## 1. What the "Not done" sources hold, and what was already tested

| Source named in the note | On disk? | Where | Already validated? | What this brief adds |
|---|---|---|---|---|
| r/sportsbook | Yes, 268 threads (to Dec 27) | `research/discovery/reddit_alpha/posts.jsonl` [M] | CLA-096 screened the full harvest [R] | Checked the top threads: nothing testable |
| r/NBAanalytics | Yes, 588 threads, 72 with signal score ≥ 12, 12 with comments | same [M] | CLA-096: crew chiefs, rest, windows, prop type and side all tested, all null against the ask except one shadow cell [R] | Nothing new |
| "Other subreddits" | Yes, 400 subreddits, 5,102 threads | same [R, CLA-096] | 37 candidate signals, nine groups tested [R] | Nothing new |
| Kaggle winners | Only as a scout summary of three write-ups | `research/discovery/2026-12-17_discovery.md:29-31`, `sources.json` [M] | Isotonic and Platt tested in CLA-103 [R]; the rest untested | **Sections 2–9** |

r/sportsbook's nine threads at signal score 12 or more are: a tennis settlement dispute (out of scope), a 2021 essay on why fading the public fails, two Dec 25 NFL pick threads, a Week 16 teaser discussion, three joke Super Bowl threads and a boxing anecdote [M]. None states a number that maps to a leg. The one r/sportsbook thread with a testable claim (NBA referee trends, `u8t9fp`, score 11.0) was tested and rejected in CLA-096 section 2.2 [R].

**The Kaggle recipes** [C, from the Dec 17 note; I did not read the write-ups]:

| ID | Recipe | Source placing | Status before this brief |
|---|---|---|---|
| K1 | Isotonic calibration on out-of-fold predictions | 1st | Tested, CLA-103: recovers 14% of the NCAAB gap to the mid [R; re-scored here: 0.07756 against raw 0.07856 and mid 0.07153] |
| K2 | Clip probabilities (to [0.025, 0.975] or [0.001, 0.999]) | 1st, 4th | Untested as a walk-forward-learned cap |
| K3 | Deliberately sharpen 97%+ / 3%− picks | 1st | Untested |
| K4 | 80/20 blend against a simpler model | 19th | Untested |
| K5 | Spline from predicted margin to win probability | 19th | Tested as a distance table in CLA-119 [R]; re-scored here at 90%+ |
| K6 | Season-grouped cross-validation | all | Our equivalent (date-ordered folds, date-clustered errors) is already standard |
| K7 | Symmetric matchup rows in training | 4th | A model-training change; cannot be tested from saved extracts [U] |

The Dec 17 note itself warns that sharpening "is a deliberate negative-EV bet in their setting": a tournament entrant gains from variance, a parlay builder does not [C].

---

## 2. Data and design

| Panel | Rows used | Dates | What it is | Source |
|---|---:|---|---|---|
| Tracked Kalshi legs | 7,228 test legs (6,244 with `cal_p` ≥ 0.90; 6,116 with mid ≥ 0.90) | 15 test dates, Dec 8–25 | NBA props, NCAAB lines, NHL points; last pregame ask, mid, production `cal_p`, result | `CLA-116_scripts/panel_trk.jsonl` [R] |
| Dec 26 holdout | 362 (`cal_p` ≥ 0.90), 330 (mid ≥ 0.90) | 1 date, 19 games | NBA and NHL legs, quote width ≤ 5c, graded from box scores | `CLA-174_scripts/panel_dec26.jsonl` [R] |
| Placed legs | 584 `*PROT`; 9,751 contracts by class; 465 Dec 26 legs | Sep 23–Dec 26 | Real tickets; ask and `cal_p`, no mid | `CLA-103_scripts/panel_plc.jsonl`, `CLA-171_scripts/plc_cls.jsonl`, `dec26_legs.jsonl` [R] |
| Research tail predictions | 173,003 legs at p ≥ 0.90 | NFL 2010–26, MLB 2022–25, NHL Oct 2025–Dec 2026, NBA and NCAAB 2026–27, NCAAF 2026 | Out-of-sample probabilities for tail totals, alt spreads and prop rungs; not prices | `CLA-084/085/086/083_scripts` [R] |
| Right-tail breakouts | 33,589 legs at p ≥ 0.90 | NBA 28 dates, MLB 261 dates | NO ceilings on breakout rungs, YES floors | `CLA-082_scripts/oof_all.jsonl`, `CLA-083_scripts/mlb_tg_oof.jsonl` [R] |
| NCAAB Kalshi totals | 1,373 legs at mid ≥ 0.90 | 13 dates, Dec 8–23 | Real legs with a walk-forward distance-table probability | `CLA-119_scripts/kal_tot2.jsonl` [R] |
| Dabble legs | 962 graded | 39 dates | Walk-forward engine probability and model probability | `CLA-111_scripts/wf_legs.jsonl` [R] |

**Walk-forward fit on the tracked panel** [M]. Test dates start at the sixth slate date. For each test date and sport, on all earlier legs:
- `uc` = the cap in {0.93, 0.94, …, 0.99, 1.00} that minimizes log loss of `min(cal_p, cap)` on legs with `cal_p` ≥ 0.90;
- `um` = the same for the mid on legs with mid ≥ 0.90;
- `w` = the weight in {0, 0.2, 0.4, 0.5, 0.6, 0.8, 1} that minimizes log loss of `w × cal_p + (1 − w) × mid`.

**What the folds chose** [M]:

| Sport | Folds | Cap on `cal_p` | Cap on mid | Weight on `cal_p` |
|---|---:|---|---|---|
| NBA | 12 | 0.95–0.96 | 0.95–0.96 | 1.0 in 7 folds, 0.8 in 2, 0.6 in 2, 0.2 in 1 (NBA `cal_p` is already price-anchored) |
| NCAAB | 14 | 0.95 (first 7), 0.94 (last 7) | 0.99 in 12 of 14 (no cap wanted) | 0.2 in the first fold, **0 in the other 13** |
| NHL | 9 | 0.93 | 0.97 falling to 0.93 | **0 in all 9** |

Choosing the NCAAB cap with hindsight on all test dates gives 0.94 and a Brier score of 0.07795; the walk-forward choice gives 0.07796 [M]. The walk-forward estimate is not flattered by selection.

---

## 3. Results on real Kalshi legs (tracked panel, Dec 8–25)

### 3.1 Legs the production model rates 90%+ (n = 6,244, 15 dates, hit rate 92.10%) [M]

| Predictor | Mean p | Hit − p (pp) | SE | Brier | Log loss | ΔBrier vs raw | SE |
|---|---:|---:|---:|---:|---:|---:|---:|
| Raw `cal_p` | 94.14% | −2.03 | 0.27 | 0.07279 | 0.2806 | 0 | |
| K2 clip at 0.975 | 94.04% | −1.94 | 0.26 | 0.07270 | 0.2781 | −0.00009 | 0.00003 |
| K2 clip at 0.95 | 93.24% | −1.13 | 0.22 | 0.07245 | 0.2742 | −0.00034 | 0.00007 |
| K2 walk-forward cap | 93.15% | −1.04 | 0.23 | 0.07243 | 0.2741 | −0.00036 | 0.00009 |
| **K3 sharpen 97%+ to 0.999** | 94.83% | −2.72 | 0.32 | 0.07338 | **0.3278** | **+0.00059** | 0.00009 |
| K4 blend 0.8 `cal_p` + 0.2 mid | 93.76% | −1.65 | 0.24 | 0.07160 | 0.2688 | −0.00119 | 0.00021 |
| K4 walk-forward weight | 92.43% | −0.33 | 0.18 | 0.06908 | 0.2567 | −0.00371 | 0.00085 |
| min(`cal_p`, mid) | 91.81% | +0.30 | 0.17 | 0.06918 | 0.2578 | −0.00361 | 0.00081 |
| **Mid** | 92.24% | −0.14 | 0.17 | **0.06901** | **0.2563** | **−0.00378** | 0.00086 |
| Ask | 93.27% | −1.16 | 0.19 | 0.06916 | 0.2575 | −0.00363 | 0.00085 |

Reading: the best Kaggle recipe without a price (the learned cap) closes 0.00036 of a 0.00378 gap to the mid, about 10%. Isotonic, Platt and a prior shift from CLA-103 close 10–14% on the pooled set (isotonic 0.07229, Platt 0.07222, prior shift 0.07239 against raw 0.07277 and mid 0.06897, re-scored here on its 6,258-leg file) [M]. Every recipe with the price in it closes 31–100%.

### 3.2 By sport [M]

| Sport | Legs | Dates | Hit | Raw p | Raw Brier | Clip 0.95 Δ | WF cap Δ | Sharpen Δ | Blend 80/20 Δ | Mid Δ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | 2,573 | 12 | 93.00% | 93.50% | 0.06481 | 0.00000 | 0.00000 | +0.00012 (0.00003) | −0.00001 | −0.00003 (0.00011) |
| NCAAB | 3,345 | 14 | 91.45% | 94.79% | 0.07862 | −0.00064 (0.00014) | −0.00066 (0.00017) | +0.00101 (0.00016) | −0.00219 (0.00029) | −0.00701 (0.00128) |
| NHL | 326 | 9 | 91.72% | 92.46% | 0.07592 | +0.00002 | −0.00008 (0.00021) | 0 (no 97%+ legs) | −0.00009 | −0.00026 (0.00036) |

NCAAB log loss under sharpening goes from 0.3023 to 0.3833 [M].

### 3.3 By leg class [M]

| Leg class | Legs | Hit | Raw p | Hit − p (SE), pp | Raw Brier | Clip 0.95 Δ (SE) | Sharpen Δ (SE) | Mid Δ (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA YES floors (standard series) | 626 | 92.01% | 92.72% | −0.71 (0.68) | 0.07362 | +0.00009 (0.00003) | −0.00002 (0.00000) | −0.00012 (0.00018) |
| NBA NO ceilings | 1,947 | 93.32% | 93.75% | −0.43 (0.72) | 0.06198 | −0.00003 (0.00008) | +0.00016 (0.00005) | 0.00000 (0.00012) |
| NHL NO points | 326 | 91.72% | 92.46% | −0.74 (1.41) | 0.07592 | +0.00002 (0.00002) | 0 | −0.00026 (0.00036) |
| NCAAB tail totals (boosters) | 1,298 | 90.14% | 94.58% | −4.44 (0.86) | 0.09042 | −0.00090 (0.00029) | +0.00046 (0.00009) | −0.00449 (0.00256) |
| NCAAB spreads | 1,959 | 92.29% | 94.94% | −2.65 (0.80) | 0.07104 | −0.00047 (0.00023) | +0.00136 (0.00028) | −0.00858 (0.00205) |
| NCAAB moneylines | 88 | 92.05% | 94.55% | −2.50 (2.32) | 0.07343 | −0.00072 (0.00095) | +0.00117 (0.00076) | −0.00907 (0.00693) |

The one cell where sharpening is not worse, NBA YES floors, moves by 0.00002: only 17 of the 626 legs are at 97%+, and all 17 hit. NBA NO ceilings have 185 legs at 97%+ and 176 hit (95.1%) [M].

### 3.4 Recipes applied to the mid (legs the mid rates 90%+, n = 6,116, hit 93.90%) [M]

| Predictor | Mean p | Hit − p (pp) | SE | Brier | Log loss | ΔBrier vs mid | SE |
|---|---:|---:|---:|---:|---:|---:|---:|
| Mid | 93.79% | +0.11 | 0.17 | 0.05666 | 0.2238 | 0 | |
| Clip at 0.975 | 93.75% | +0.15 | 0.17 | 0.05666 | 0.2239 | 0.00000 | 0.00000 |
| Clip at 0.95 | 93.21% | +0.69 | 0.19 | 0.05683 | 0.2259 | +0.00017 | 0.00007 |
| Walk-forward cap | 93.67% | +0.23 | 0.17 | 0.05668 | 0.2241 | +0.00002 | 0.00002 |
| Sharpen 97%+ | 94.16% | −0.26 | 0.16 | 0.05673 | 0.2316 | +0.00007 | 0.00004 |
| Ask | 94.82% | −0.92 | 0.18 | 0.05680 | 0.2254 | +0.00014 | 0.00005 |
| Production `cal_p` | 92.58% | +1.32 | 0.32 | 0.05912 | 0.2360 | +0.00246 | 0.00052 |

By class, on the mid: NBA YES floors hit 0.88 pp under the mid (584 legs, SE 0.62); NBA NO ceilings +0.17 (1,862, SE 0.66); NCAAB tail totals −0.56 (1,371, SE 0.87); NCAAB spreads +0.63 (1,976, SE 0.44); NHL NO points +1.02 (234, SE 2.16). No class is far enough from the mid for a recipe to help. Sharpening the mid helps in one cell only: NCAAB moneylines, 87 of 89, Δ −0.00020, which is 89 legs.

### 3.5 Reliability inside the 97%+ band [M]

| Predictor | Band | Legs | Dates | Hit | Mean p | Hit − p (pp) | SE |
|---|---|---:|---:|---:|---:|---:|---:|
| `cal_p`, NBA | 97–98% | 145 | 10 | 94.48% | 97.42% | −2.94 | 1.06 |
| `cal_p`, NBA | 98–99% | 57 | 9 | 98.25% | 98.33% | −0.08 | 1.71 |
| `cal_p`, NCAAB | 97–98% | 1,282 | 14 | 94.46% | 97.28% | −2.82 | 0.79 |
| `cal_p`, NCAAB | 98–99% | 432 | 14 | 93.29% | 98.75% | −5.46 | 1.17 |
| Mid, NBA | 97–98% | 126 | 10 | 95.24% | 97.21% | −1.98 | 1.28 |
| Mid, NBA | 98–99% | 25 | 8 | 100% | 98.08% | +1.92 | |
| Mid, NCAAB | 96–97% | 460 | 14 | 97.83% | 96.28% | +1.55 | 0.70 |
| Mid, NCAAB | 97–98% | 540 | 14 | 97.96% | 97.27% | +0.70 | 0.86 |
| Mid, NCAAB | 98–99% | 279 | 13 | 98.21% | 98.19% | +0.02 | 0.76 |

Pooled: `cal_p` ≥ 0.97 hit 94.31% against 97.65% claimed (1,916 legs, −3.34 ± 0.43); mid ≥ 0.97 hit 97.73% against 97.55% (970 legs, +0.19 ± 0.59). NCAAB `cal_p` has no test leg between 94% and 97%: the production calibrator steps over that range [M].

### 3.6 Stability [M]

| Contrast (NCAAB, 14 dates) | Dates better | Dates worse | ΔBrier Dec 8–14 | ΔBrier Dec 16–23 |
|---|---:|---:|---:|---:|
| Walk-forward cap vs raw | 11 | 3 | −0.00070 | −0.00062 |
| Sharpen vs raw | 2 | 12 | +0.00090 | +0.00112 |
| Blend 80/20 vs raw | 13 | 1 | −0.00252 | −0.00185 |
| Mid vs raw | 11 | 3 | −0.00873 | −0.00518 |
| Walk-forward cap vs **mid** | 3 | 11 | +0.00804 | +0.00456 |

NBA (12 dates): the cap is better on 6 and worse on 6; sharpening is better on 4, worse on 6, tied on 2 (+0.00017 and +0.00009 by half). NHL: the cap is better on 3 of 9 dates and flips sign between halves (−0.00034, +0.00075).

### 3.7 Hit rate of the legs each predictor would keep [M]

| Floor | Predictor | Legs kept | Hit | Claimed | Hit − claimed (SE), pp |
|---|---|---:|---:|---:|---:|
| 0.95 | `cal_p` | 2,427 | 94.60% | 97.31% | −2.71 (0.29) |
| 0.95 | `cal_p` sharpened | 2,427 | 94.60% | 99.09% | −4.48 (0.33) |
| 0.95 | Blend 80/20 | 2,339 | 95.43% | 96.88% | −1.45 (0.18) |
| 0.95 | Mid | 2,247 | 97.11% | 96.57% | +0.54 (0.40) |
| 0.95 | min(`cal_p`, mid) | 1,638 | 97.25% | 96.46% | +0.79 (0.32) |
| 0.93 | `cal_p` | 3,238 | 94.26% | 96.46% | −2.21 (0.28) |
| 0.93 | Mid | 3,293 | 95.60% | 95.74% | −0.15 (0.38) |
| 0.93 | min(`cal_p`, mid) | 2,353 | 95.92% | 95.71% | +0.21 (0.34) |

Sharpening keeps exactly the same legs as the raw model, so it cannot raise hit rate; it only widens the claim. NCAAB at the 0.95 floor: `cal_p` keeps 1,714 legs hitting 94.17%; the mid keeps 1,596 hitting 97.49%; the minimum keeps 1,002 hitting 98.00%. NBA at 0.95: 95.69% (696), 96.24% (638), 96.15% (624).

### 3.8 Sixteen-leg sets and multiplier efficiency [M]

One leg per game, the 16 highest-ranked legs of each slate with at least 16 games (13 slates, 208 legs; 7 to 16 of each set are NCAAB lines):

| Ranked by | Leg hit | 16-for-16 | One miss | Joint claimed by ranker | Joint claimed by mid |
|---|---:|---:|---:|---:|---:|
| `cal_p` | 92.31% | 4 of 13 | 4 | 78.5% | 30.5% |
| `cal_p`, same legs, **sharpened** | 92.31% | 4 of 13 | 4 | **97.6%** | 30.5% |
| `cal_p`, same legs, clipped at 0.95 | 92.31% | 4 of 13 | 4 | 43.9% | 30.5% |
| Blend 80/20 | 97.12% | 7 of 13 | 6 | | 55.4% |
| Mid | 98.08% | 9 of 13 | 4 | 71.3% | 71.3% |
| min(`cal_p`, mid) | 98.08% | 9 of 13 | 4 | 64.8% | 68.3% |

In dollars, on a $10 16-leg ticket [D]: the model's joint claim says any payout above $12.75 is fair value; the sharpened claim says $10.24; the mid says $32.73; the realized break-even (4 of 13) was $32.50. For the mid-ranked sets the mid says $14.02 and the realized break-even (9 of 13) was $14.44.

Per slate, the ratio of the model's joint claim to the mid's joint claim ran from 1.91 to 3.56 on all 13 model-ranked slates, and 4 to 12 of the 16 legs had `cal_p` more than 5 points above the mid [M]. With NBA and NHL legs only, three slates qualify and both rankings score 93.75%; that sample says nothing.

---

## 4. Dec 26 forward holdout (frozen recipes, one date) [M]

Caps frozen at the last fold's values (NBA 0.96, NHL 0.93). Quote width ≤ 5c, last quote before tip. Errors clustered by game (19 games).

| Set | Predictor | Legs | Hit | Mean p | Brier | ΔBrier vs reference | SE |
|---|---|---:|---:|---:|---:|---:|---:|
| `cal_p` ≥ 0.90 | Raw | 362 | 95.03% | 93.37% | 0.04758 | 0 | |
| | Frozen cap | 362 | | 93.01% | 0.04781 | +0.00022 | 0.00014 |
| | Clip 0.95 | 362 | | 93.03% | 0.04760 | +0.00002 | 0.00017 |
| | Sharpen | 362 | | 93.51% | 0.04767 | +0.00009 | 0.00013 |
| | Blend 80/20 | 362 | | 93.24% | 0.04766 | +0.00008 | 0.00004 |
| | Mid | 362 | | 92.73% | 0.04806 | +0.00048 | 0.00020 |
| | Ask | 362 | | 93.69% | 0.04755 | −0.00003 | 0.00011 |
| Mid ≥ 0.90 | Mid | 330 | 94.55% | 93.10% | 0.05166 | 0 | |
| | Mid sharpened | 330 | | 93.17% | 0.05178 | +0.00013 | 0.00014 |
| | Mid clipped at 0.95 | 330 | | 92.86% | 0.05158 | −0.00007 | 0.00017 |

Two things to read from one date:
- No recipe helped. The frozen NHL cap cost 0.00100 (SE 0.00012) because NHL NO-points legs went 93 for 94 against 93.1% claimed.
- Everything ran above price that night, so the mid scored worse than the model (+0.00048, z 2.4). One date does not overturn 15, but it is a reminder that the mid's advantage in NBA and NHL is small (−0.00003 and −0.00026 in section 3.2) and that the measured advantage is an NCAAB result.

---

## 5. Protected star floors (`*PROT` YES props, placed legs) [M]

`*PROT` series are not in the tracker panel, so these are placed legs: a selected sample with no mid, few dates, and a selection effect I cannot remove.

| Set | Legs | Dates | Hit | Claimed | Hit − claimed (pp) | Brier raw | Brier clip 0.95 | Brier sharpened |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA `*PROT` YES, `cal_p` ≥ 0.90, Dec 21–25 | 148 | 3 | 87.16% | 92.91% | −5.75 | 0.11250 | 0.11272 | 0.11246 |
| NBA `*PROT` YES, ask ≥ 0.90, Dec 21–25 | 241 | 4 | 87.97% | 93.27% | −5.30 | 0.10675 | 0.10706 | 0.10669 |
| NBA standard YES, `cal_p` ≥ 0.90, same dates | 24 | 2 | 95.83% | 93.29% | +2.55 | 0.03894 | 0.03935 | 0.03891 |
| `*PROT` YES, ask ≥ 0.90, Dec 26 | 110 | 1 | 91.82% (101) | 94.29% | −2.47 | 0.07373 | 0.07437 | 0.07361 |
| — of which ask 0.90–0.96 | 80 | 1 | 88.75% (71) | 92.85% | −4.10 | | | |
| — of which ask ≥ 0.97 | 30 | 1 | 100% (30) | 98.13% | +1.87 | | | |
| `*PROT` YES, ask ≥ 0.97, Sep 23–Dec 25 | 33 | 3 | 100% (33) | 97.97% | +2.03 | | | |

Findings:
- The shortfall sits at 0.90–0.96, where the ask includes a protection premium of about 2.3–3.2c over the standard twin [R, CLA-171]. A cap at 0.95 or a push to 0.999 does not touch those legs' ranking and moves Brier by under 0.0007.
- `*PROT` legs asked at 97c or more are 63 for 63 over four dates. A set of true 98% legs goes 63 for 63 with probability 0.28; the one-sided 95% lower bound on the hit rate is 95.4% [D]. That is the only cell where sharpening lowers Brier, and it is far too small to act on.
- Across all placed legs asked at 97c or more (Sep 23–Dec 25, all classes): 255 of 265 hit, 96.23% against 97.67% claimed; Brier 0.03638 at the ask, 0.03766 sharpened. Standard YES props at 97c+: 42 of 46 (91.3%). NO ceilings at 97c+: 167 of 173 (96.5% against 97.65%).
- CLA-171's shadow rule stands as the useful protected-floor check: split on the standard twin's mid (0.90+ hit 125 of 135; below 0.90 hit 85 of 106) [R]. If a protected leg fails it, **switch to a different player**; do not drop Protected and do not move to a tighter rung.

---

## 6. Tail-total boosters and right-tail breakouts, all six sports (research predictions) [M]

These are out-of-sample probabilities from earlier briefs' line-relative tables and rung models, not prices. They answer one question: in a well-calibrated tail model, does the 97%+ region under-claim enough for sharpening to pay, or over-claim enough for clipping to pay? Legs at p ≥ 0.90.

| File | Legs | Clusters | Hit | Mean p | Hit − p (SE), pp | Brier | Clip 0.95 Δ (SE) | Sharpen Δ (SE) | 97%+ legs | 97%+ hit | 97%+ claimed |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NFL, all tail classes | 54,665 | 357 weeks | 95.59% | 95.38% | +0.21 (0.12) | 0.04168 | +0.00033 (0.00003) | +0.00010 (0.00001) | 14,870 | 98.08% | 98.19% |
| — NFL NO Over close+k | 14,065 | 357 | 95.27% | 94.72% | +0.55 (0.26) | 0.04477 | +0.00019 (0.00003) | +0.00011 (0.00003) | 2,322 | 97.37% | 97.34% |
| — NFL YES Over close−k | 8,823 | 357 | 93.89% | 93.82% | +0.07 (0.31) | 0.05699 | +0.00004 (0.00003) | 0 | 0 | | |
| MLB, all tail classes | 88,240 | 685 dates | 93.57% | 93.47% | +0.10 (0.18) | 0.05978 | +0.00003 (0.00001) | +0.00001 (0.00000) | 950 | 96.53% | 97.16% |
| NHL NO Over 8.5 / 9.5 / 10.5 | 3,291 | 229 dates | 93.83% | 94.67% | −0.84 (0.54) | 0.05765 | 0.00000 (0.00008) | +0.00018 (0.00006) | 438 | 96.12% | 97.50% |
| NBA totals and spreads | 1,779 | 147 games | 96.63% | 95.35% | +1.28 (0.57) | 0.03252 | +0.00053 (0.00011) | +0.00008 (0.00007) | 651 | 98.46% | 98.15% |
| NCAAB totals and spreads | 21,753 | 1,630 games | 95.97% | 96.34% | −0.37 (0.19) | 0.03784 | +0.00062 (0.00005) | +0.00013 (0.00002) | 10,440 | 98.49% | 98.71% |
| NCAAF NO ceilings on breakout rungs | 3,141 | 16 dates | 95.86% | 95.06% | +0.80 (0.49) | 0.03901 | +0.00049 (0.00008) | +0.00008 (0.00007) | 957 | 98.43% | 98.32% |
| NCAAF YES floors | 134 | 14 dates | 94.78% | 92.62% | +2.15 (1.67) | 0.04904 | +0.00013 (0.00002) | −0.00001 | 3 | | |
| NBA NO ceilings on breakout rungs | 21,660 | 28 dates | 97.23% | 97.13% | +0.09 (0.15) | 0.02623 | +0.00109 (0.00006) | +0.00007 (0.00002) | 13,444 | 99.09% | 98.93% |
| NBA YES floors (rung model) | 4,031 | 28 dates | 95.01% | 95.61% | −0.59 (0.45) | 0.04646 | +0.00048 (0.00010) | +0.00014 (0.00006) | 1,601 | 98.25% | 98.47% |
| MLB NO ceilings on team-run rungs | 7,898 | 261 dates | 92.44% | 92.85% | −0.40 (0.41) | 0.06976 | −0.00004 (0.00004) | +0.00005 (0.00003) | 224 | 94.64% | 97.72% |

Reading:
- Every one of these tables is within about one point of its claim at 90%+, so **clipping at 0.95 throws away real information**: it worsens Brier in 10 of 12 rows and ties in one (NHL). The exception (MLB team-run ceilings, −0.00004 ± 0.00004) is the file whose 97%+ band is most over-claimed (94.6% against 97.7%).
- **Sharpening worsens Brier in every row with 200 or more legs in the 97%+ band**, including the best-behaved one: NBA NO ceilings on breakout rungs hit 99.09% in that band, still short of the 99.42% needed (section 8).
- The NFL alt-spread classes (`SF`, `SD` in the CLA-086 file) are inside the NFL total: 97%+ bands hit 98.19% against 98.18% (4,316 legs) and 98.21% against 98.43% (8,232). I read these as favourite-side and underdog-side alt spreads from the class prefix; the exact rung definitions are in CLA-086's README [U].

---

## 7. Margin-to-probability table on real NCAAB Kalshi total legs (K5) [M]

`ptab` is CLA-119's walk-forward hit rate by whole-point distance from the DraftKings close [R]. Test dates Dec 8–23; legs the mid rates 90%+ (1,373 legs, 13 dates, hit 92.35%).

| Predictor | Mean p | Hit − p (SE), pp | Brier | Log loss | ΔBrier vs mid (SE) |
|---|---:|---:|---:|---:|---:|
| Mid | 92.91% | −0.55 (0.88) | 0.06999 | 0.2654 | 0 |
| Distance table | 92.65% | −0.30 (0.82) | 0.06982 | 0.2637 | −0.00017 (0.00024) |
| K4: 0.8 mid + 0.2 table | 92.85% | −0.50 (0.86) | 0.06993 | 0.2649 | −0.00006 (0.00005) |
| Production `cal_p` | 91.23% | +1.12 (0.88) | 0.07251 | 0.2795 | +0.00252 (0.00117) |
| K4: 0.8 `cal_p` + 0.2 table | 91.51% | +0.84 (0.87) | 0.07132 | 0.2707 | +0.00133 (0.00090) |
| Ask | 94.15% | −1.80 (0.90) | 0.07043 | 0.2703 | +0.00044 (0.00028) |

- The table ties the mid; an 80/20 blend of the two is 0.00006 better with an SE of 0.00005. Not a promotion.
- By side, `cal_p` is 4.3 points under-confident on NO Over (87.7% claimed, 92.1% hit, 643 legs) and 1.7 over-confident on YES Over (94.3% against 92.6%, 730 legs). The pooled +1.1 hides that, as CLA-116 warned [R].
- Where the table itself says 97%+ (86 legs, 11 dates) 85 hit (98.84%). Sharpening those to 0.999 scores 0.01161 against the table's 0.01152. Even at 85 of 86, sharpening loses.

---

## 8. Why sharpening fails: the break-even [D]

Replacing a probability q with s > q on a set whose true hit rate is h changes the Brier score by (s − q)(s + q − 2h). It helps only if **h > (q + s) / 2**.

| Set (97%+ band) | Mean q | Break-even hit rate for s = 0.999 | Observed | Legs |
|---|---:|---:|---:|---:|
| Tracked legs, `cal_p` | 97.65% | 98.78% | 94.31% | 1,916 |
| Tracked legs, mid | 97.55% | 98.73% | 97.73% | 970 |
| Placed legs, ask | 97.67% | 98.79% | 96.23% | 265 |
| NFL tail tables | 98.19% | 99.05% | 98.08% | 14,870 |
| NCAAB tail tables | 98.71% | 99.31% | 98.49% | 10,440 |
| NBA NO ceilings, breakout rungs | 98.93% | 99.42% | 99.09% | 13,444 |
| NHL NO Over | 97.50% | 98.70% | 96.12% | 438 |

For a 16-leg slip the stakes are large: 16 legs at 0.999 claim 98.4% joint, 16 at 0.98 claim 72.4%, 16 at the observed 0.9431 deliver 39.2% [D]. A sharpened probability would tell the pre-bet audit that a slip which wins two times in five is nearly certain.

---

## 9. Dabble 16-leg slips [M]

The Kaggle recipes have almost nothing to act on in Dabble legs.

- Of 962 graded legs (39 dates, hit 66.2%, engine mean 64.6%) 47 have an engine probability of 0.90+ and none reaches 0.97 (maximum 0.932). The builder's own `p_est` exists on 487 legs (26 dates) and tops out at 0.940.
- Clipping to [0.025, 0.975] and sharpening at 0.97 are therefore exact no-ops: the Brier score of `p_est` is 0.1943 raw, clipped and sharpened alike (engine 0.1929).
- The 47 legs the builder rated 0.90+ (9 dates) hit 46: 97.9% against 91.6% claimed. A true 91.6% set does that or better about 9% of the time [D], and the legs sit on 9 dates, so this is not evidence for sharpening Dabble legs. It is worth a forward count.
- Where the raw model says 0.80+ (85 legs) it claims 87.1% and hits 80.0%; the engine claims 76.0%.
- An 80/20 blend of engine and raw model scores 0.2268 against the engine's 0.2270 and the model's 0.2315 on the 753 legs that have both (descriptive; no interval computed). CLA-111 found the fitted model weight negative in 18 of 18 refits [R].

Nothing to promote. Slips stay at exactly 16 legs.

---

## 10. Implementable output

### 10.1 Feature definitions

| Field | Definition | Inputs (all known before placement) |
|---|---|---|
| `width` | own-side ask − own-side bid | Kalshi quote |
| `mid` | (ask + bid) / 2; null if no bid or `width` > 0.05 | Kalshi quote |
| `p_anchor` | `mid` if not null; else standard twin's mid for a `*PROT` leg; else walk-forward distance table for a tail total; else null | quote, twin quote, DraftKings close |
| `anchor_src` | `mid`, `twin_mid`, `table`, `none` | |
| `p_clip95` | min(`cal_p`, 0.95) | `cal_p` |
| `p_sharp97` | 0.999 if `cal_p` ≥ 0.97 else `cal_p` | `cal_p` |
| `p_blend80` | 0.8 × `cal_p` + 0.2 × `p_anchor` | |
| `d_model_anchor` | `cal_p` − `p_anchor` | |
| `flag_over_anchor_5pp` | `d_model_anchor` > 0.05 | threshold from CLA-103 [R] |
| `flag_97_unanchored` | `cal_p` ≥ 0.97 and (`p_anchor` null or `p_anchor` < 0.97) | section 3.5 |
| `joint_cal`, `joint_anchor` | product over legs of `cal_p`, of `p_anchor` (ticket level) | |
| `joint_ratio` | `joint_cal` / `joint_anchor` | section 3.8 |
| `breakeven_mult_anchor` | 1 / `joint_anchor` | compare with the posted multiplier |

### 10.2 Thresholds (shadow, $0 at risk)

| Rule | Threshold | Evidence | Action in shadow |
|---|---|---|---|
| A1 Over-claimed ticket | `joint_ratio` > 1.5, or 4+ legs with `flag_over_anchor_5pp` | All 13 model-ranked slates ran 1.91–3.56 and realized the mid's joint (30.8% against 30.5%) | Log `AUDIT_OVERCLAIM`; report `breakeven_mult_anchor` in dollars per $10 |
| A2 Unanchored 97%+ leg | `flag_97_unanchored` | `cal_p` ≥ 0.97 hit 94.3% (1,916 legs); mid ≥ 0.97 hit 97.7% (970) | Log; for a YES player prop propose a different player, never a tighter rung |
| A3 Sharpening guard | any probability written above its source value | Sections 3, 6, 8 | Fail the audit row; this is a code-review rule, not a model |
| A4 Post-mortem tag | lost ticket with `joint_ratio` > 1.5 | Section 3.8 | Tag the loss `overclaim` before any leg-level story is told |

Thresholds 1.5 and "4 legs" are judgment calls set below the lowest observed model-ranked slate (1.91; minimum 4 flagged legs) [H]. They are not fitted and need the forward check in 10.5.

### 10.3 Prototype (Python; **not executed**, the runner refuses Python)

Saved as `research/claude_architect/reports/CLA-183_scripts/cla183_recipe_audit_proto.py`. Core logic:

```python
import math

WIDTH_CAP = 0.05          # mid is trusted only on quotes this tight or tighter
OVER_ANCHOR = 0.05        # CLA-103 disagreement threshold
RATIO_FLAG = 1.5          # A1
SHARP_AT, SHARP_TO = 0.97, 0.999

def mid_of(ask, bid):
    if ask is None or bid is None or not (0 < ask < 1) or bid <= 0:
        return None
    return (ask + bid) / 2 if (ask - bid) <= WIDTH_CAP + 1e-9 else None

def anchor(leg):
    m = mid_of(leg.get("ask"), leg.get("bid"))
    if m is not None:
        return m, "mid"
    if leg.get("is_prot") and leg.get("twin_ask") is not None:
        tm = mid_of(leg["twin_ask"], leg.get("twin_bid"))
        if tm is not None:
            return tm, "twin_mid"
    if leg.get("table_p") is not None:
        return leg["table_p"], "table"
    return None, "none"

def leg_row(leg):
    c = leg["cal_p"]
    a, src = anchor(leg)
    return {
        **{k: leg.get(k) for k in ("ticker", "sport", "leg_class", "side", "ask", "bid")},
        "cal_p": c, "p_anchor": a, "anchor_src": src,
        "p_clip95": min(c, 0.95),
        "p_sharp97": SHARP_TO if c >= SHARP_AT else c,
        "p_blend80": None if a is None else 0.8 * c + 0.2 * a,
        "d_model_anchor": None if a is None else c - a,
        "flag_over_anchor_5pp": a is not None and (c - a) > OVER_ANCHOR,
        "flag_97_unanchored": c >= SHARP_AT and (a is None or a < SHARP_AT),
    }

def ticket_row(legs, stake_usd=0.0, posted_multiplier=None):
    rows = [leg_row(l) for l in legs]
    anchored = [r for r in rows if r["p_anchor"] is not None]
    joint_cal = math.exp(sum(math.log(r["cal_p"]) for r in rows))
    joint_anchor = (math.exp(sum(math.log(r["p_anchor"]) for r in anchored))
                    if len(anchored) == len(rows) else None)
    ratio = None if joint_anchor is None else joint_cal / joint_anchor
    n_over = sum(r["flag_over_anchor_5pp"] for r in rows)
    return {
        "n_legs": len(rows), "stake_usd": stake_usd,
        "joint_cal": joint_cal, "joint_anchor": joint_anchor, "joint_ratio": ratio,
        "breakeven_mult_anchor": None if not joint_anchor else 1 / joint_anchor,
        "posted_multiplier": posted_multiplier,
        "n_over_anchor_5pp": n_over,
        "n_97_unanchored": sum(r["flag_97_unanchored"] for r in rows),
        "audit_overclaim": (ratio is not None and ratio > RATIO_FLAG) or n_over >= 4,
        "legs": rows,
    }
```

First test when Python is available: `python3 cla183_recipe_audit_proto.py --selftest` must print `selftest ok` (two golden tickets are in the file).

### 10.4 Shadow-output schema (one JSON line per audited ticket)

```json
{
  "schema": "cla183.recipe_audit.v1",
  "ts_utc": "2026-12-27T09:40:00Z",
  "ticket_id": "string",
  "venue": "kalshi | dabble",
  "stake_usd": 0.0,
  "n_legs": 16,
  "posted_multiplier": null,
  "joint_cal": 0.7845,
  "joint_anchor": 0.3055,
  "joint_ratio": 2.568,
  "breakeven_mult_anchor": 3.273,
  "n_over_anchor_5pp": 9,
  "n_97_unanchored": 5,
  "audit_overclaim": true,
  "legs": [{
    "ticker": "string", "sport": "nba|nfl|nhl|ncaab|ncaaf|mlb",
    "leg_class": "PROT_YES_FLOOR|STD_YES|NO_CEILING|TAIL_TOTAL_YES|TAIL_TOTAL_NO|ALT_SPREAD|MONEYLINE",
    "side": "yes|no", "ask": 0.95, "bid": 0.93, "width": 0.02,
    "cal_p": 0.975, "p_anchor": 0.94, "anchor_src": "mid|twin_mid|table|none",
    "p_clip95": 0.95, "p_sharp97": 0.999, "p_blend80": 0.968,
    "d_model_anchor": 0.035, "flag_over_anchor_5pp": false, "flag_97_unanchored": true,
    "quote_ts_utc": "…", "minutes_to_start": 42,
    "result": null, "graded_ts_utc": null
  }]
}
```

`result` and `graded_ts_utc` are filled by the grader. Any rolling statistic must key on `graded_ts_utc`, not the event date [R, CLA-116].

### 10.5 Promotion and demotion criteria (pre-registered)

A recipe may replace the current probability for a leg class only if all of the following hold on legs graded after 2026-12-27 that were never used to choose it:

1. At least 1,500 legs at p ≥ 0.90 over at least 20 slate dates in that class (for sharpening: at least 1,500 legs in the 97%+ band).
2. Paired Brier difference against the **mid** of −0.0005 or better, date-clustered z ≤ −2.5 (four recipes × six classes are being watched).
3. Better than the mid on at least 65% of dates, with the same sign in both chronological halves.
4. Calibration gap of the legs kept at floors 0.93 and 0.95 inside ±1.0 point.
5. Hit rate of the legs kept at 0.95 at least 0.5 point above the mid's kept set, z ≥ 2.
6. Sharpening only: the one-sided 95% lower bound of the 97%+ band's hit rate must exceed (mean q + 0.999) / 2. At a mean of 0.98 that is 98.95%, which needs an observed rate near 99.4% on about 800 independent legs [D].

Demotion: a shadow recipe is retired after 40 graded dates without meeting 1–5, or at once if its Brier difference against the mid is worse than +0.0005 with z ≥ 2.5.

**Status against the criteria today:**

| Recipe | 90%+ legs | Protected floors | NO ceilings | Tail-total boosters | Verdict |
|---|---|---|---|---|---|
| K2 clip | Fails 2 (0.00036 gain vs raw; worse than mid on 11 of 14 NCAAB dates) | No effect | No effect (NBA −0.00003; research +0.00109) | NCAAB −0.00090 vs raw, still 0.0036 worse than mid; research tables worse | **REJECT** |
| K3 sharpen | Fails 2, 4, 6 | 63 of 63 is uninformative | Worse (NBA +0.00016; research +0.00007) | Worse in every sport | **REJECT** |
| K4 blend 80/20 | Fails 2 against the mid | Not testable (no mid on placed `*PROT` legs) | No effect in NBA | −0.00006 ± 0.00005 with the table | **REJECT** as a recipe |
| K5 distance table | — | — | — | Ties the mid | **Keep in shadow** as the fallback anchor only |
| K1 isotonic (CLA-103) | 14% of the gap | — | — | — | **REJECT** (unchanged) [R] |
| Price anchor (mid on a tight quote) | Best or within 0.00002 on every tracked cell of Dec 8–25, +2.5 points of hit rate at the 0.95 floor; worse than the model on the Dec 26 date (section 4) | Needs the twin quote at placement time | Tied in NBA and NHL | Best with the table | Already rank 1 in CLA-096 and CLA-103; **not a new promotion from this brief** |

---

## 11. How the standing rules apply

- Protected Picks stays enabled on every Kalshi parlay and `*PROT` stays mandatory on every YES player prop. Nothing here argues otherwise; section 5 only says the protected ask cannot be read as a probability at 0.90–0.96.
- When a protected or ceiling leg fails an audit flag, or a safer ceiling rung is at its exposure cap, the replacement is a **different player**, never a tighter rung.
- Dabble slips stay at exactly 16 legs. The recipes are no-ops there (section 9).
- Hit probability and calibration rank above quote EV. The dollar figures in 3.8 are break-even payouts on a $10 ticket, shown to make the joint-probability error concrete; no stake is proposed.

---

## 12. Process finding: headings are being queued as briefs [M]

`auto_replenish.py:123` matches every level-2 or level-3 heading and `:51` wraps it as "Walk-Forward Validation: <heading>". From the three discovery notes and the GB-145 note this produced, among others: CLA-177 "Findings", CLA-180 "5. Status at 5:23 PM PT", CLA-181 "Gap context", CLA-182 "Source status", CLA-183 "Not done", CLA-185 "Source status this run", CLA-186 "Not found", CLA-187 "Verdict". At least the four status headings (182, 183, 185, 186) contain no hypothesis. A skip list for headings such as `Not done`, `Not found`, `Not used`, `Source status`, `Verdict`, `Confidence` and `Status at` would stop this. I did not edit the generator or the queue.

---

## 13. Limits and what was not verified

- **Coverage.** Real priced legs at 0.90+ exist for NBA props, NCAAB lines and NHL points only (Dec 3–26, one season). NFL, NCAAF and MLB evidence is from research tables, which are not prices. CLA-103 counted 228, 30 and 0 priced settled legs at 0.90+ in those sports [R].
- **Kaggle text.** The recipes are as summarized in the Dec 17 scout note. I did not read the write-ups, and their setting (game win probabilities over the whole range, scored in a tournament) differs from ours [C].
- **NBA `cal_p` is price-anchored**, so "model against mid" in NBA compares two near-copies; the model-versus-mid result is an NCAAB result.
- **Placed `*PROT` legs** are a selected sample on four or five dates, with no mid; the standard twin's quote was not captured at placement time [R, CLA-171].
- **Sixteen-leg sets** come from 13 slates and are mostly NCAAB lines. `catalog_notes.md` labels NCAAB research-only for Kalshi parlays; the NBA-plus-NHL version has three slates.
- **Research tail files** repeat rungs within a game; clustering handles the errors but the leg counts overstate independent evidence. The class labels for the NFL alt-spread files are my reading [U].
- **`CLA-083_scripts/mlb_tg_oof.jsonl` ends in a truncated row.** The 27,567 complete rows were used. Its NHL and NCAAB sibling files are empty (0 bytes), so NHL and NCAAB right-tail breakout rungs are not in section 6.
- **Dec 26 holdout** is one date with game-clustered errors.
- **Dabble blend** figures have no interval.
- **K7 (symmetric matchup rows)** and a true season-grouped validation need a model refit and more than one season of priced legs; neither was possible here.
- The audit thresholds in 10.2 are judgment, not fitted, and all 13 available slates sit on one side of them. They have no demonstrated power to separate good tickets from bad ones yet.

---

## 14. Files and reproduction

All under `research/claude_architect/reports/CLA-183_scripts/`:

| File | Rows | What it is |
|---|---:|---|
| `wf.jsonl` | 7,228 | Walk-forward test legs (tracked panel) with the fold's `uc`, `um`, `w` and training counts |
| `score_model90.tsv` | 100 | Section 3.1–3.3 (key, predictor, n, dates, hit, mean p, gap, SE, Brier, log loss, ΔBrier, SE) |
| `score_mid90.tsv` | 70 | Section 3.4 |
| `tails.jsonl` | 173,003 | Research tail predictions at p ≥ 0.90, normalised to `src`, `q`, `y`, `cl` |
| `score_tails.tsv` | 25 | Section 6 (per class and per sport) |
| `tails_rt.jsonl`, `score_tails_rt.tsv` | 33,589 / 3 | Right-tail breakout rows of section 6 |
| `cla183_recipe_audit_proto.py` | | Section 10.3 prototype. **Not executed.** |
| `README.md` | | The single-line `jq` programs and golden values |

Golden values for a re-run: `wf.jsonl` has 7,228 rows (NBA 2,615, NCAAB 4,287, NHL 326); pooled raw Brier 0.07279 on 6,244 legs; mid 0.06901; sharpened 0.07338; model-ranked top-16 sets 192 hits of 208 with 4 perfect slates; mid-ranked 204 of 208 with 9.
