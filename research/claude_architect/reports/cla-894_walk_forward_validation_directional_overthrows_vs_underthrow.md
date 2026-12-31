# CLA-894 — Walk-Forward Validation: Directional Overthrows vs Underthrows, pass 4 (catalog item NFL-02)

Claude Architect, Worker 2. Written December 30, 2026 (PT). Research only: no production code, database, order, RFQ or daemon was touched, and no result from a game on or after December 27, 2026 was read.

Reference input: `research/discovery/niche_micro_stats_catalog.md` (row NFL-02, status NEEDS SCRAPER). Sport in scope: NFL (the feature does not exist for the other five core sports; CLA-499 covered the cross-sport analogs). This is the seventh brief on NFL-02. It builds on CLA-128 (first walk-forward), CLA-218, CLA-313, CLA-407, CLA-499 and CLA-592 and does not repeat them.

---

## 1. Verdict

**REJECT for promotion. No leg probability, gate, veto, Dabble slip or stake changes ($0 stake impact). One narrow tag is registered as a shadow hypothesis for the sealed holdout.**

1. **Charted miss direction is still not on disk.** Nothing new has arrived since CLA-128: the only files under `research/discovery`, `research/alpha_scanner` and `research/dreamer` that contain the words are the catalog itself and a Reddit post dump. So this pass again tests stand-ins built from air-yards data (depth of misses, interception rate), not the charted split.
2. **Against a baseline that knows the game line, the stand-ins make every 90%+ family worse.** CLA-128 scored the stand-ins against a constant hit rate per leg class. This pass scores them against a walk-forward logistic baseline that uses the player's own 10-game window and the closing spread and total (section 3). On 111,286 out-of-sample legs in 45 classes, 2022–2026:
   - YES floors (18,345 legs): adding the miss-depth gap raises Brier by 0.00017 (95% interval +0.00008 to +0.00026), worse in five of five seasons. The pre-registered direction index raises it by 0.00011 (+0.00001 to +0.00021), also five of five.
   - NO ceilings (38,852 legs): +0.00005 for each stand-in, intervals above zero.
   - Tail-total and alt-spread boosters (15,405 legs, 1,027 games): no stand-in lowers Brier in any of the four families with an interval below zero; three are significantly worse.
   - Ledger: 403 stand-in tests, 0 significantly better, 49 significantly worse (about 10 of each expected by chance).
3. **Calibration of 90%+ legs does not improve.** Baseline: 55,776 player legs at 90%+, predicted 95.89%, hit 95.64%. With the direction index: 55,449 legs, predicted 95.90%, hit 95.63%. Among 90%+ legs, the ones a stand-in marked up did not out-hit the ones it marked down in any family (section 4.4).
4. **The two open tests left by earlier passes are closed, both null.** Roof and wind do not switch the stand-ins on (section 4.5). The one live candidate from CLA-128, the miss-depth gap on right-tail receiving, does not carry over to receiving-yards breakout rungs (Brier worse by 0.00016, interval +0.00006 to +0.00026) and its original 20+ yard reception effect shrinks by about two thirds under the new baseline (section 4.6).
5. **One cell survives the game-line control, and it points up, not down.** Quarterbacks in the top tenth of the direction index (misses long relative to target depth, rarely intercepted) hit their pass-yards and completions floors 92.7% of the time against a baseline of 88.6% (384 legs, 50 team-seasons, same sign in all five test seasons; residual gap +4.5 points, interval +1.1 to +7.8). CLA-128 read this as quarterback quality the market already prices. The game line does not price it (section 4.9). It still fails promotion: walked forward as a probability shift it lowers Brier by 0.00025 with t about −1.9, short of the 3.0 bar; it was first seen in a 176-contrast scan on the same seasons; and the mirror (bottom tenth) is flat. I register it as shadow hypothesis H-894-1, to be scored once on the sealed December 27+ holdout and on 2027 legs (section 6).
6. **Recommendation on the topic.** Stop scheduling further NFL-02 passes on stand-ins. Retire the `miss_depth_gap` shadow field proposed in CLA-128. Keep one tag column for H-894-1. Reopen the topic only if a play-level charting source with two or more past seasons appears.

Not verified in this pass: the charted split (absent); real Kalshi prop prices (no priced NFL prop history before December 27 beyond the 164 placed legs CLA-128 already tabulated); PFF snapshots dated December 27–29 (not opened, because their season totals include sealed games).

---

## 2. What this pass adds

| Earlier finding or gap | Pass 4 |
|---|---|
| CLA-128 baseline was a constant per leg class | Walk-forward logistic baseline on own-window margin, implied team total and spread; stand-ins tested as one-parameter add-ons |
| CLA-128 used terciles | Continuous one-parameter offsets (more power, fewer parameters), plus the original top-tenth flag |
| CLA-592 named wind × deep-miss as an open test | Roof (known before kickoff) and game-time wind joined from `data/raw/nfl_games.csv`; interaction tested on every class |
| CLA-128 promotion criterion A: miss-depth gap on receiving right tails, untested on yardage rungs | Eight new right-tail classes (1.5× and 2× window median; 1.25× and 2× for quarterbacks), 30,414 test legs, scored as YES breakouts and as NO ceilings |
| CLA-128 read the direction top-tenth floor rows as priced quarterback quality, untested | Tested against the game line, by season, by component, by volume, with team-season clustering and a season-by-season walk-forward |
| CLA-128 extracts | Deleted from disk by a cleanup; rebuilt from raw files and reproduced to the digit (section 3.5) |

---

## 3. Data and design

### 3.1 Sources

| Source | Use | Rows |
|---|---|---:|
| `data/raw/nfl_week_2020..2025.csv`, `data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv` | Player-game rows for QB, WR, TE | 27,120 |
| `data/raw/nfl_games.csv` | Closing spread and total, roof, game-time wind, final score | 1,923 games, 2020 through December 26, 2026 |

**Sealed-data guard.** `nfl_games.csv` was refreshed on December 30 and may now hold scores from December 27 onward. The extract keeps only rows with `gameday` before 2026-12-27, applied before any field is parsed. The weekly file is the December 26 backfill, which cannot contain later games.

### 3.2 Features (unchanged from CLA-128 section 2.2)

For each team-game the expected starter is the primary passer of the team's previous game. Features use that quarterback's last 10 games with 10+ attempts, strictly before the game, same or previous season, minimum 150 attempts.

| Name | Definition |
|---|---|
| `mdep` | Average air yards on non-completions, shrunk toward 11.37 yards with weight 30 |
| `gap` | `mdep` minus average air yards on completions |
| `skew` | `mdep` divided by average target depth |
| `intr` | Interception rate, shrunk to 2.4% with weight 150 |
| `dir` | `z(skew) − z(intr)`, constants fixed from 2020–2021. High = misses long, rarely intercepted |
| `inacc`, `adot` | Controls: completion percentage under expectation, average target depth |

New context fields, one per team-game:

| Name | Definition | Known before kickoff? |
|---|---|---|
| `itt` | Implied team total: `total_line / 2 ± spread_line / 2` | Yes (closing line; an early ticket sees a slightly different number) |
| `fav` | Team spread, positive when favoured | Yes |
| `od` | 1 if roof is `outdoors` or `open` | Yes |
| `wind` | Game-time wind in mph, outdoor games only | No. Observed value, so wind results are an upper bound on what a forecast could deliver |

Wind is present for 1,049 of 1,923 games (45 of 230 in 2026). In 2020–2021 it averaged 8.9 mph with SD 5.7; 11.5% of wind-known games had 15 mph or more.

### 3.3 Legs

The 22 CLA-128 classes are kept: for quarterbacks and for receivers, `floor` (window minimum), `floor2` (60% of the minimum), `ceil` (NO over the window maximum), `ceil2` (NO over 125% of the maximum), plus NO 2+/3+ interceptions, NO 2+ completions of 40+, YES 1+/2+ completions of 20+, YES 1+ reception of 20+.

New right-tail classes (YES side shown; the NO side is a ceiling at a multiple of the median):

| Class | Rule | Test legs | YES hit |
|---|---|---:|---:|
| Receiving yards `brkA` / `brkB` | at least 1.5× / 2× the 10-game median (median 20+ yards) | 6,087 / 6,087 | 24.0% / 12.0% |
| Receptions `brkA` / `brkB` | at least 1.5× / 2× the median (median 3+) | 5,281 / 5,281 | 18.0% / 7.6% |
| Pass yards `brkA` / `brkB` | at least 1.25× / 2× the median (median 150+) | 1,917 / 1,917 | 20.2% / 0.4% |
| Completions `brkA` / `brkB` | at least 1.25× / 2× the median (median 12+) | 1,922 / 1,922 | 17.4% / 0.2% |

Game-level booster classes, rebuilt from the game file because the CLA-086 leg file is gone: NO Over close +17/21/24/28, YES Over close −14/17/21, NO favourite by spread +17/21/24/28, NO underdog by 14/17/21/24. Game features are the two expected starters' means (or sums for `intr` and `inacc`).

Each leg carries an own-window margin `m`: the distance between the rung and the player's 10-game mean in units of his 10-game SD, signed so that larger means safer. Count legs use the window rate instead.

### 3.4 Models, folds and metrics

- **Folds.** Test seasons 2022, 2023, 2024, 2025, 2026. Everything applied to a test season is fit on earlier seasons only, including the standardisation constants.
- **B0.** The class hit rate in earlier seasons (CLA-128's baseline).
- **B1.** Logistic regression per class on intercept, `m`, `itt`, `fav` (for game legs: total, absolute spread). Six Newton steps.
- **Stand-in add-ons.** B1's linear predictor is held fixed as an offset and one coefficient is fit for the standardised feature (three Newton steps). B1 is not refit, so each add-on has exactly one free parameter.
- **Interactions.** Offset = B1 plus the roof (or wind) main effect; two coefficients: feature, and feature × roof (or × standardised wind). The reported number is the interaction's own contribution: the Brier change of the interaction model over the roof-only model, minus the Brier change of the plain feature over B1.
- **Metrics.** Brier difference against B1 with a 95% interval clustered on season-week (104 clusters); hit rate and predicted rate by probability bucket on the favoured side of each leg; number of seasons in which the add-on helped.
- **Leak guards.** History lookups require an earlier season-week; windows end at the previous game; the expected starter comes from the previous team game; `dir` constants use 2020–2021 only. Wind is the one field not known before kickoff and is labelled as such.

Tooling: Python is refused in this runner, so all computation is single-line `jq` (programs in `CLA-894_scripts/`). No heavy compute was needed and none was sent to Runpod; the largest input was 36 MB.

### 3.5 Reproduction check

The rebuilt panel matches CLA-128's golden values exactly: shrinkage mean 11.3745, `skew` mean and SD 1.46156 and 0.11648, `intr` mean and SD 0.022343 and 0.0056242 on 813 team-games, 3,182 team-game feature rows, and identical test-leg counts in all 22 shared classes (65,467 legs). B0 Brier is 0.07791 on YES floors and 0.04835 on NO ceilings, as in CLA-128. No leg was lost in the game-line join.

Sample: 123,322 legs built; 95,881 player test legs in 30 classes and 15,405 game test legs in 15 classes.

---

## 4. Results

Brier differences below are multiplied by 100,000. Negative is better. Brackets are 95% intervals.

### 4.1 The baseline itself

| Family | Test legs | Hit | B1 predicted | Brier B0 | Brier B1 | B1 minus B0 |
|---|---:|---:|---:|---:|---:|---|
| YES floors | 18,345 | 91.27% | 91.25% | 0.07791 | 0.07735 | −56 [−97, −15] |
| NO ceilings | 38,852 | 94.76% | 94.88% | 0.04835 | 0.04783 | −52 [−70, −35] |
| Receiving-yards breakouts | 12,174 | 18.01% | 18.15% | 0.14418 | 0.13992 | −426 [−540, −312] |
| Receptions breakouts | 10,562 | 12.78% | 12.90% | 0.10890 | 0.10776 | −113 [−187, −40] |
| Pass-yards breakouts | 3,834 | 10.33% | 9.18% | 0.08292 | 0.08169 | −123 [−204, −42] |
| Completions breakouts | 3,844 | 8.82% | 7.65% | 0.07308 | 0.07261 | −46 [−125, +33] |
| 20+ yard plays (mid-probability) | 8,270 | 54.44% | 54.13% | 0.22937 | 0.22029 | −908 [−1,080, −735] |
| NO underdog by 14–24 | 4,108 | 96.18% | 95.18% | 0.03642 | 0.03621 | −21 [−71, +29] |
| NO favourite by spread +17–28 | 4,108 | 94.79% | 95.05% | 0.04857 | 0.04870 | +13 [−8, +34] |
| NO Over close +17–28 | 4,108 | 93.09% | 94.14% | 0.06366 | 0.06382 | +16 [+1, +32] |
| YES Over close −14–21 | 3,081 | 91.79% | 90.79% | 0.07446 | 0.07434 | −12 [−49, +25] |

B1 is a real improvement on player legs, so it is a harder test than CLA-128's. On game legs a constant per rung is already as good as a model in the line, which is expected: the rung is defined relative to the line.

### 4.2 Stand-ins added to the baseline, by family

Brier change against B1, with seasons better out of five in parentheses for the three direction stand-ins.

| Family | `gap` | `dir` | `mdep` | `intr` | `inacc` (control) | `adot` (control) |
|---|---|---|---|---|---|---|
| YES floors | +17 [+8, +26] (0) | +11 [+1, +21] (0) | +6 [−4, +17] (2) | +7 [0, +13] | −1 [−12, +10] | +3 [−9, +15] |
| NO ceilings | +5 [+1, +8] (1) | +5 [+1, +9] (1) | +5 [+2, +8] (1) | +3 [0, +5] | 0 [−4, +3] | +6 [+3, +9] |
| Receiving-yards breakouts | +16 [+6, +26] (1) | +18 [+6, +30] (1) | +7 [−7, +21] (3) | +11 [+1, +20] | +7 [−12, +26] | −1 [−11, +9] |
| Receptions breakouts | +25 [+10, +41] (1) | +16 [0, +32] (2) | +20 [+5, +35] (1) | +11 [−3, +25] | +5 [−15, +26] | +4 [−2, +10] |
| Pass-yards breakouts | −8 [−28, +12] (3) | +6 [−11, +24] (2) | +2 [−8, +12] (1) | +14 [−4, +32] | −21 [−47, +4] | −2 [−17, +14] |
| Completions breakouts | +29 [−14, +73] (1) | +19 [−26, +65] (2) | +5 [−19, +30] (2) | −5 [−21, +12] | −15 [−45, +15] | +18 [+3, +33] |
| 20+ yard plays | −10 [−25, +4] (4) | +7 [−10, +24] (2) | −4 [−25, +17] (3) | +15 [−3, +34] | +1 [−5, +8] | +13 [−8, +34] |
| NO underdog by 14–24 | +3 [−14, +20] (3) | +6 [−5, +18] (2) | +2 [−5, +8] (2) | +18 [+5, +31] | +13 [−4, +30] | +3 [−5, +11] |
| NO favourite by spread +17–28 | +20 [+5, +35] (2) | +4 [−9, +16] (2) | +12 [0, +24] (1) | +14 [+2, +26] | −5 [−23, +12] | +5 [−3, +13] |
| NO Over close +17–28 | −6 [−39, +27] (3) | +7 [0, +13] (1) | +7 [−8, +22] (2) | −10 [−50, +31] | −14 [−45, +17] | +3 [−13, +18] |
| YES Over close −14–21 | +12 [−18, +41] (3) | +23 [−21, +68] (2) | +14 [−5, +33] (2) | +25 [−10, +59] | +25 [+3, +46] | +16 [+1, +31] |

No cell has an interval below zero. On YES floors and NO ceilings, the families that matter most for protected floors and ceiling legs, the intervals for `gap` and `dir` sit above zero.

Why the add-ons hurt rather than merely not help: the coefficients learned on earlier seasons change sign later. For the completions floor, the `dir` coefficient by fold was −0.24, −0.19, −0.14, −0.06, −0.01; for the pass-yards floor −0.11, −0.06, −0.03, +0.02, +0.05. A relationship that drifts through zero is noise for forecasting purposes.

### 4.3 Per-class results, the 22 CLA-128 classes

| Class | n | Hit | B1 pred | B1 − B0 | `gap` | `dir` | `mdep` |
|---|---:|---:|---:|---|---|---|---|
| Pass yards floor | 1,644 | 87.35% | 88.10% | −183 [−326, −40] | −3 [−27, +21] | +2 [−22, +25] | +10 [−45, +65] |
| Pass yards floor2 | 464 | 96.55% | 97.52% | +22 [−96, +140] | +360 [+119, +601] | +61 [+14, +108] | +195 [+24, +366] |
| Pass yards NO ceil | 1,924 | 91.37% | 91.93% | −125 [−244, −6] | +8 [−7, +22] | +19 [−8, +47] | +12 [−13, +37] |
| Pass yards NO ceil2 | 1,924 | 98.75% | 98.85% | +7 [+3, +11] | 0 [0, +1] | +6 [+3, +9] | +2 [−1, +5] |
| Completions floor | 1,874 | 89.75% | 88.84% | −88 [−241, +64] | +18 [−7, +42] | +20 [−26, +67] | +3 [−4, +9] |
| Completions floor2 | 997 | 98.50% | 98.78% | +20 [+6, +34] | +5 [0, +10] | +15 [−13, +42] | 0 [−4, +4] |
| Completions NO ceil | 1,924 | 92.00% | 92.95% | −248 [−374, −123] | +10 [−29, +49] | +22 [−28, +72] | +10 [−7, +26] |
| Completions NO ceil2 | 1,924 | 99.43% | 99.38% | +1 [−1, +2] | +1 [−1, +2] | +4 [+1, +7] | +4 [+1, +6] |
| NO 2+ interceptions | 1,924 | 84.77% | 84.26% | +30 [−37, +96] | +24 [−17, +65] | +18 [−8, +45] | +4 [−8, +17] |
| NO 3+ interceptions | 1,924 | 96.78% | 96.51% | +4 [−11, +19] | −1 [−6, +3] | −2 [−9, +5] | 0 [−4, +3] |
| NO 2+ passes of 40+ | 1,924 | 90.96% | 91.65% | −40 [−119, +38] | −2 [−19, +15] | 0 [−11, +11] | +3 [−7, +13] |
| YES 1+ pass of 20+ | 1,924 | 93.71% | 93.47% | −109 [−177, −42] | +11 [−12, +34] | +14 [−15, +43] | +1 [−21, +24] |
| YES 2+ passes of 20+ | 1,924 | 79.31% | 78.86% | −478 [−713, −242] | −10 [−67, +46] | −8 [−66, +50] | −5 [−67, +56] |
| Receptions floor | 4,829 | 91.94% | 91.62% | −81 [−149, −13] | +8 [−3, +18] | +5 [−7, +17] | 0 [−2, +3] |
| Receptions floor2 | 2,220 | 97.16% | 97.14% | +21 [0, +42] | +6 [0, +11] | +5 [+1, +9] | +1 [−7, +9] |
| Receptions NO ceil | 6,346 | 94.26% | 94.42% | −96 [−135, −56] | +10 [+3, +18] | +3 [−4, +11] | +9 [0, +17] |
| Receptions NO ceil2 | 6,346 | 98.53% | 98.75% | 0 [−3, +4] | 0 [−1, +1] | +1 [0, +2] | 0 [0, +1] |
| Rec yards floor | 2,835 | 84.09% | 84.35% | −23 [−109, +63] | +6 [−9, +21] | +15 [−1, +32] | +12 [−24, +48] |
| Rec yards floor2 | 1,558 | 90.63% | 90.98% | +20 [−28, +68] | +15 [+2, +27] | +3 [−41, +48] | −22 [−46, +3] |
| Rec yards NO ceil | 6,346 | 92.04% | 91.89% | −106 [−174, −37] | +6 [−1, +13] | +6 [−2, +14] | +10 [0, +20] |
| Rec yards NO ceil2 | 6,346 | 97.02% | 97.10% | −7 [−19, +5] | 0 [−4, +4] | +1 [−2, +4] | 0 [−2, +2] |
| YES 1+ reception of 20+ | 6,346 | 46.90% | 46.63% | −1,038 [−1,248, −828] | −10 [−22, +2] | +12 [−2, +26] | −4 [−23, +14] |

The baseline is weakest on the safest rungs (`floor2`, `ceil2`), where a constant is as good or slightly better. That is a property of the baseline, not of the stand-ins, and it shows up as mild over-confidence in the top bucket below.

### 4.4 Calibration and selection on 90%+ legs

Each leg is scored on its favoured side, so the NO side of a breakout rung counts as a ceiling leg.

**Player legs (95,881).**

| Model | Brier | Legs at 90%+ | Predicted | Hit | Legs at 95%+ | Predicted | Hit |
|---|---:|---:|---:|---:|---:|---:|---:|
| B0 (constant) | 0.09083 | 57,627 | 95.01% | 95.02% | 25,984 | 98.14% | 98.13% |
| B1 | 0.08899 | 55,776 | 95.89% | 95.64% | 34,849 | 97.85% | 97.62% |
| B1 + `gap` | 0.08909 | 55,555 | 95.89% | 95.64% | 34,749 | 97.84% | 97.58% |
| B1 + `dir` | 0.08909 | 55,449 | 95.90% | 95.63% | 34,929 | 97.82% | 97.61% |
| B1 + `mdep` | 0.08906 | 55,476 | 95.90% | 95.59% | 34,798 | 97.84% | 97.64% |

| Bucket | B1 n | pred | hit | `gap` n | pred | hit | `dir` n | pred | hit |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| under 85% | 26,383 | 74.06% | 74.36% | 26,438 | 73.99% | 74.52% | 26,515 | 74.04% | 74.60% |
| 85–90% | 13,722 | 87.60% | 87.57% | 13,888 | 87.59% | 87.44% | 13,917 | 87.60% | 87.49% |
| 90–93% | 11,980 | 91.57% | 91.25% | 11,773 | 91.58% | 91.37% | 11,563 | 91.56% | 91.19% |
| 93–96% | 13,789 | 94.54% | 94.35% | 14,077 | 94.54% | 94.22% | 13,902 | 94.54% | 94.28% |
| 96–98% | 12,474 | 97.04% | 96.90% | 12,157 | 97.04% | 97.01% | 12,827 | 97.05% | 97.01% |
| 98%+ | 17,533 | 99.07% | 98.76% | 17,548 | 99.06% | 98.70% | 17,157 | 99.06% | 98.68% |

B1 is sharper than the constant and 0.25 points over-confident at 90%+, mostly in the 98%+ bucket (99.07% predicted, 98.76% hit). The stand-ins leave that gap unchanged or slightly wider (98.70% and 98.68%).

**Game legs (15,405).** B1: 13,181 legs at 90%+, predicted 95.14%, hit 95.05%, Brier 0.05453. With `gap`: 13,083, 95.18%, 95.01%, 0.05460. With `dir`: 13,130, 95.17%, 95.03%, 0.05462. With `mdep`: 13,064, 95.17%, 95.01%, 0.05461.

**Selection among legs B1 puts at 90%+.** "Up" means the stand-in raised the leg by at least 0.5 points, "down" lowered it by at least 0.5. The last column is the difference in realised-minus-B1 hit rate.

| Family (legs at 90%+; hit / B1) | Stand-in | Up: n, hit (B1 said, model said) | Down: n, hit (B1 said, model said) | Up minus down, points |
|---|---|---|---|---|
| YES floors (11,515; 94.37% / 94.67%) | `gap` | 1,187, 92.84% (93.24%, 94.13%) | 1,372, 94.31% (93.80%, 92.61%) | −0.91 [−3.15, +1.33] |
| | `dir` | 1,597, 93.17% (93.37%, 94.45%) | 2,088, 94.16% (93.73%, 92.39%) | −0.62 [−2.25, +1.01] |
| | `mdep` | 1,010, 94.75% (93.70%, 94.59%) | 1,292, 95.05% (94.29%, 93.11%) | +0.29 [−1.60, +2.19] |
| NO ceilings (33,115; 96.21% / 96.43%) | `gap` | 1,862, 94.68% (94.36%, 95.23%) | 2,756, 94.59% (95.09%, 94.04%) | +0.82 [−0.60, +2.23] |
| | `dir` | 1,887, 92.95% (94.28%, 95.25%) | 2,761, 94.46% (95.14%, 94.00%) | −0.64 [−2.28, +0.99] |
| | `mdep` | 1,552, 93.88% (93.96%, 94.77%) | 2,181, 93.86% (94.29%, 93.33%) | +0.36 [−1.20, +1.92] |
| NO at a median multiple (11,113; 95.27% / 95.54%) | `gap` | 926, 92.01% (93.07%, 94.07%) | 1,236, 93.12% (94.00%, 92.50%) | −0.19 [−2.20, +1.83] |
| | `dir` | 1,093, 91.49% (92.86%, 94.02%) | 1,456, 93.13% (94.13%, 92.55%) | −0.37 [−2.20, +1.46] |
| | `mdep` | 1,190, 93.53% (92.87%, 93.84%) | 1,581, 92.79% (93.21%, 91.98%) | +1.08 [−0.83, +2.99] |
| Boosters (13,181; 95.05% / 95.14%) | `gap` | 2,568, 94.74% (94.56%, 95.62%) | 2,541, 95.00% (94.71%, 93.43%) | −0.11 [−1.68, +1.47] |
| | `dir` | 1,437, 93.25% (93.97%, 94.90%) | 1,491, 94.37% (94.36%, 93.32%) | −0.72 [−2.56, +1.11] |
| | `mdep` | 1,303, 93.71% (94.60%, 95.54%) | 1,391, 95.76% (94.64%, 93.50%) | −2.01 [−3.58, −0.43] |

A floor the `dir` model marked up to 94.5% hit 93.2%; one it marked down to 92.4% hit 94.2%. On boosters the `mdep` adjustment is significantly backwards. None of the twelve rows supports using a stand-in to pick 90%+ legs.

### 4.5 Roof and wind (the open test from CLA-592)

Interaction contribution to Brier, beyond the main effects.

| Family | Roof alone | `mdep` × roof | `dir` × roof | `gap` × roof | Wind-known legs | Wind alone | `mdep` × wind | `dir` × wind |
|---|---|---|---|---|---:|---|---|---|
| YES floors | +11 [+3, +19] | +6 [−2, +14] | +16 [+6, +26] | +11 [0, +22] | 8,645 | +35 [−9, +80] | +15 [−2, +31] | +23 [0, +46] |
| NO ceilings | 0 [−4, +4] | +2 [−1, +5] | +1 [−2, +4] | +1 [−2, +4] | 19,447 | +6 [−1, +13] | +8 [0, +17] | +2 [−7, +11] |
| Receiving-yards breakouts | +2 [−6, +10] | +3 [−6, +11] | +4 [−3, +11] | +5 [−4, +14] | 6,132 | −37 [−87, +14] | +25 [+2, +48] | +11 [−24, +47] |
| Receptions breakouts | +8 [−11, +28] | −2 [−6, +2] | +18 [+5, +31] | +1 [−4, +6] | 5,332 | +12 [−10, +34] | +25 [+5, +45] | +6 [−6, +19] |
| 20+ yard plays | −2 [−19, +15] | +9 [−5, +24] | +5 [−6, +16] | +4 [−11, +18] | 4,153 | +15 [−64, +93] | −1 [−55, +52] | +28 [−21, +78] |
| NO Over close +17–28 | −4 [−27, +18] | −17 [−102, +69] | +7 [−7, +21] | −15 [−78, +47] | 1,740 | +3 [−35, +41] | −12 [−100, +76] | −6 [−80, +69] |
| YES Over close −14–21 | +9 [−18, +36] | +54 [−18, +126] | −9 [−47, +29] | +16 [−8, +41] | 1,305 | +4 [−40, +47] | +97 [+24, +171] | +6 [−54, +66] |

No interaction lowers Brier with an interval below zero in any family or in any of the 45 classes.

Plain cell counts on YES floors, residual against B1:

| Cell | Flagged: n, hit (B1) | Rest: n, hit (B1) | Residual difference, points |
|---|---|---|---|
| QB floors, outdoors and top-third miss depth | 1,416, 91.60% (91.87%) | 5,487, 92.11% (92.00%) | −0.39 [−2.53, +1.76] |
| WR/TE floors, outdoors and top-third miss depth | 2,330, 90.04% (90.53%) | 9,112, 91.03% (90.88%) | −0.65 [−2.57, +1.27] |
| QB floors, wind 1 SD above average (about 14–15 mph or more) | 332, 89.16% (91.08%) | 3,022, 91.46% (91.81%) | −1.58 [−5.27, +2.12] |
| QB floors in windy games: top-third miss depth vs the rest | 126, 89.68% (91.37%) | 206, 88.83% (90.90%) | +0.37 [−5.87, +6.62] |
| WR/TE floors, same wind cut | 553, 90.42% (90.12%) | 5,129, 90.41% (90.61%) | +0.49 [−4.37, +5.35] |
| WR/TE floors in windy games: top-third miss depth vs the rest | 202, 91.09% (90.01%) | 351, 90.03% (90.19%) | +1.24 [−8.30, +10.78] |

Two things in the training fits looked like a mechanism and did not carry forward:

- Wind lowers quarterback floors in every training window (pass-yards floor coefficient per SD of wind: −0.35, −0.37, −0.25, −0.22, −0.21), yet adding wind to B1 does not lower out-of-sample Brier (pass-yards floor −20 [−246, +207]; all YES floors +35 [−9, +80]). The closing total already moves for weather, and the effect is shrinking.
- For YES 1+ completion of 20+, the `mdep` × wind coefficient is negative in all five windows (−0.28, −0.32, −0.26, −0.20, −0.26): deep-missing quarterbacks complete fewer long balls in wind. Out of sample the term adds +27 [−18, +72] to Brier. Five expanding windows share most of their data, so five matching signs are not five confirmations.

With wind being the observed value, a pre-game forecast can only do worse. The wind × deep-miss idea is closed.

### 4.6 Right-tail breakouts and the CLA-128 candidate

CLA-128's one positive result was that receivers behind high-`gap` quarterbacks catch fewer 20+ yard passes (Brier −32 [−57, −7] against a baseline of the receiver's own 20+ history and the quarterback's 20+ rate). Its promotion criterion A asked whether that carries to receiving-yards right tails.

| Class | n | `gap` | `dir` |
|---|---:|---|---|
| YES 1+ reception of 20+ (the original) | 6,346 | −10 [−22, +2], 3 of 5 seasons | +12 [−2, +26] |
| Receiving yards at 1.5× median | 6,087 | +28 [+11, +45] | +29 [+9, +50] |
| Receiving yards at 2× median | 6,087 | +4 [−1, +9] | +6 [−2, +14] |
| Receptions at 1.5× median | 5,281 | +22 [+5, +38] | +9 [−4, +23] |
| Receptions at 2× median | 5,281 | +29 [+11, +48] | +24 [+3, +44] |
| Pass yards at 1.25× median | 1,917 | −16 [−55, +24] | +10 [−25, +46] |
| Completions at 1.25× median | 1,922 | +57 [−29, +144] | +32 [−60, +123] |

Against B1, which already knows the game line, the original effect is about a third of its earlier size and its interval includes zero. On the yardage and reception rungs that Kalshi actually lists, `gap` makes forecasts worse, significantly so on three of the four receiver rungs. As NO ceilings the same rungs show nothing either (section 4.4, "NO at a median multiple"). Criterion A fails on synthetic rungs; I see no reason to wait seasons for 150 real legs. **Retire the `miss_depth_gap` shadow field.**

### 4.7 Tail-total and alt-spread boosters

Per rung, 1,027 test games each. No stand-in or interaction has an interval below zero on any of the 15 rungs. Rows with intervals above zero include `gap` on NO favourite by spread +21 (+28 [+8, +49]) and +28 (+9 [+1, +17]), `intr` on NO underdog by 17, 21 and 24, and `mdep` × wind on YES Over close −14 (+224 [+57, +390]). The CLA-128 conclusion stands with a rebuilt leg set: miss depth is not a tail-total or spread filter.

### 4.8 Multiplicity ledger for this pass

| Test | Classes | Brier lower | Significantly lower | Significantly higher |
|---|---:|---:|---:|---:|
| `gap` | 45 | 13 | 0 | 8 |
| `dir` | 45 | 2 | 0 | 8 |
| `mdep` | 45 | 5 | 0 | 5 |
| `intr` | 45 | 4 | 0 | 6 |
| `mdep` × roof | 45 | 10 | 0 | 3 |
| `dir` × roof | 45 | 5 | 0 | 2 |
| `gap` × roof | 45 | 9 | 0 | 4 |
| `mdep` × wind | 44 | 10 | 0 | 8 |
| `dir` × wind | 44 | 10 | 0 | 5 |
| **All stand-in tests** | **403** | **68** | **0** | **49** |
| Controls: `inacc`, `adot`, roof alone, wind alone | 179 | 43 | 1 | 19 |

About 10 of 403 intervals would fall below zero by chance; none did. The single significant control row is target depth on the receiving-yards `floor2` (−51 [−93, −10]), which is a volume effect, not direction. Sections 4.4, 4.5 and 4.9 add about 35 further selection, cell and flag contrasts and one walk-forward test. Together with CLA-128 (132 + 44 + 176 + 20) the topic has now absorbed roughly 1,000 contrasts.

### 4.9 The one cell that survives: top-tenth direction index on quarterback floors (H-894-1)

CLA-128's extreme-tenth scan found quarterback floors hitting 4 points more often when `dir` was in the top tenth and read it as quarterback quality that the market prices. I tested that reading. Flag: standardised `dir` at least 1.2816 on the training scale, which is a raw `dir` of 2.01 (2022 fold) to 2.18 (2026 fold). Legs: pass-yards floor and completions floor at the window minimum.

| Slice | Flagged: n, hit (B1) | Rest: n, hit (B1) | Residual difference, points |
|---|---|---|---|
| Both floors, team-season clusters (157) | 384, 92.71% (88.60%) | 3,134, 88.13% (88.48%) | +4.45 [+1.08, +7.82] |
| Pass yards floor | 182, 91.76% (87.58%) | 1,462, 86.80% (88.16%) | +5.54 [+1.21, +9.87] |
| Completions floor | 202, 93.56% (89.53%) | 1,672, 89.29% (88.76%) | +3.50 [+0.04, +6.97] |
| All five QB floor classes | 753, 94.69% (91.92%) | 6,150, 91.67% (91.98%) | +3.07 [+0.77, +5.37] |
| WR/TE floors (same quarterbacks) | 1,222, 91.49% (90.59%) | 10,220, 90.75% (90.83%) | +0.97 [−1.40, +3.35] |

By test season (both floors):

| Season | Flagged n | Hit | B1 | Residual | Rest n | Residual |
|---|---:|---:|---:|---:|---:|---:|
| 2022 | 86 | 91.86% | 89.14% | +2.7 | 692 | +1.2 |
| 2023 | 69 | 92.75% | 89.29% | +3.5 | 608 | −2.3 |
| 2024 | 86 | 93.02% | 89.40% | +3.6 | 592 | +0.7 |
| 2025 | 104 | 91.35% | 88.08% | +3.3 | 671 | −1.0 |
| 2026 | 39 | 97.44% | 85.88% | +11.6 | 571 | −0.3 |

What it is not:

- **Not the game line.** Implied team total is 23.38 for flagged legs and 23.33 for the rest. When the team is not favoured by 3 or more, flagged legs run +6.1 points over B1 (202 legs) against +0.3 for unflagged legs; when it is, +1.9 (182 legs) against −1.1.
- **Not passing volume.** Window attempts average 343 flagged against 327. In the higher-volume half flagged legs run +3.8 over B1 (243 legs) against −0.9 for unflagged legs; in the lower half +4.7 (141 legs) against +0.1.
- **Not plain accuracy or plain interception avoidance.** The most accurate tenth by `inacc` shows −2.7 [−6.7, +1.3]. The lowest-interception tenth alone shows +2.3 [−1.6, +6.1]. The deepest-miss tenth alone shows −0.1 [−4.1, +3.9]. Only the combination (misses long relative to target depth, and few interceptions) carries it.
- **No mirror.** The bottom tenth of `dir` shows −0.6 [−4.6, +3.3].

Walked forward as a rule: for each season from 2023, a single log-odds shift for flagged legs is fit on earlier test seasons (ridge 2) and applied to the next.

| Season | Flagged legs used to fit | Shift | Flagged legs scored | Brier change on flagged legs |
|---|---:|---:|---:|---:|
| 2023 | 86 | +0.25 | 69 | −101 |
| 2024 | 155 | +0.32 | 86 | −214 |
| 2025 | 241 | +0.36 | 104 | −111 |
| 2026 | 345 | +0.36 | 39 | −778 |

Over all 2,740 floor legs of 2023–2026 the shift lowers Brier by 25 [−50, +1] with team-season clustering (126 clusters), t about −1.9.

Why it is not promoted:

1. The forward t-stat is about 1.9; the standing rule needs 3.0.
2. It was found in CLA-128's 176-contrast scan on these same seasons. This pass changes the baseline, not the data, so it is not an independent confirmation. A z of 2.6 does not survive correction for that scan.
3. The continuous `dir` term is useless (section 4.2) and the mirror is flat, so the evidence rests on one threshold.
4. It is concentrated: 50 team-seasons, and five of them supply 104 of the 384 legs (Kansas City 2023 with 34 legs, Tampa Bay 2022 with 20, Green Bay 2022 with 18, Kansas City 2024 and Pittsburgh 2026 with 16 each).
5. B1 is not a prop price. The prop market may already price these quarterbacks' floors higher; there is no priced NFL prop history on disk to check.
6. It is not a test of miss direction. The flag picks veteran, low-turnover passers whose incompletions are downfield shots; "which way he misses" is one loose reading of that.

What it would mean if real: floors for these quarterbacks are safer than their own recent range and the game line suggest, so it would rank protected quarterback passing floors, never veto them. That is why it is worth one shadow column and one pre-registered look at the holdout.

Teams whose most recent as-of feature row before December 27 is over the 2026 cut of 2.18: Pittsburgh (2.54, last eligible row week 12), the Rams (2.27, week 16), Tennessee (2.22, week 15). Kansas City is just under at 1.92.

---

## 5. What this means for each priority

| Priority | Finding | Action |
|---|---|---|
| Protected star floors (*PROT YES props) | Stand-ins worsen floor forecasts (+17 and +11 Brier ×10⁻⁵, five of five seasons). One top-tenth tag on quarterback floors shows +4.5 points over a game-line baseline but fails the t ≥ 3.0 bar. | No change. *PROT stays mandatory on every YES player prop. Log tag H-894-1 in shadow. |
| NO ceilings | Worse with every stand-in (+5); selection differences −0.6 to +0.8 points, all intervals span zero. | None. If a safer ceiling rung is at its exposure cap, switch players; this feature gives no reason to prefer one quarterback's receivers. |
| Right-tail breakouts | The CLA-128 candidate does not transfer to yardage or reception rungs and fades under the game-line baseline. | Retire the `miss_depth_gap` shadow field. |
| Tail-total and alt-spread boosters | No stand-in or weather interaction helps on 15 rungs; several hurt. | None. |
| Dabble 16-leg accuracy | Same leg types; nothing to add. | None. Slips stay at exactly 16 legs. |
| Combo multiplier efficiency | No leg probability changes, so no multiplier changes. | None. |
| Pre-bet audit and post-mortem | One boolean tag is cheap and lets a later post-mortem score H-894-1 without a rebuild. | Add the shadow tag only. No audit warning. |

Every Kalshi parlay keeps Protected Picks enabled. Stake impact: $0.

---

## 6. Implementable output

### 6.1 Feature and tag definitions

Per team-game at the pre-bet snapshot, for the expected starting quarterback (previous game's primary passer unless the injury feed names another starter):

- Window: last 10 games with 10+ attempts, strictly before kickoff, same or previous season; 150+ attempts or every field is null.
- `miss_skew = miss_depth / adot`, `int_rate_shrunk = (INT + 3.6) / (ATT + 150)`, `dir_index = (miss_skew − 1.4616) / 0.1165 − (int_rate_shrunk − 0.02234) / 0.005624`.
- `dir_top10 = dir_index >= dir_cut`. Cut by season, fit on quarterback floor legs of all earlier seasons as mean + 1.2816 SD: 2.01 (2022), 2.07 (2023), 2.04 (2024), 2.13 (2025), 2.18 (2026). Refit before 2027.
- Scope: *PROT YES pass-yards and completions floors for that quarterback. Nothing else.
- `action` is always `"none"`.

### 6.2 Prototype (Python; not executed, the runner refuses Python)

```python
# cla894_dir_top10_shadow.py  -- prototype only, shadow output only
import math

MU_MISS_DEPTH = 11.374
Z_SKEW = (1.4616, 0.1165)
Z_INTR = (0.02234, 0.005624)
WINDOW, MIN_GAME_ATT, MIN_ATT = 10, 10, 150
DIR_CUT = {2022: 2.01, 2023: 2.07, 2024: 2.04, 2025: 2.13, 2026: 2.18}
TAG_SHIFT = 0.36          # log-odds, last walk-forward fit; shadow only

def dir_index(prior_games):
    """prior_games: the expected starter's nflverse weekly rows strictly before
    the prediction timestamp, oldest first, same or previous season only."""
    h = [g for g in prior_games if g["attempts"] >= MIN_GAME_ATT][-WINDOW:]
    att = sum(g["attempts"] for g in h)
    cmp_ = sum(g["completions"] for g in h)
    air = sum(g["passing_air_yards"] for g in h)
    cmp_air = sum(g["passing_yards"] - g["passing_yards_after_catch"] for g in h)
    ints = sum(g["passing_interceptions"] for g in h)
    if att < MIN_ATT or cmp_ <= 0 or air <= 0 or att <= cmp_:
        return None                               # stay missing, never zero
    miss_depth = (air - cmp_air + 30 * MU_MISS_DEPTH) / (att - cmp_ + 30)
    skew = miss_depth / (air / att)
    intr = (ints + 3.6) / (att + 150)
    return {"n_att": att, "miss_skew": skew, "int_rate_shrunk": intr,
            "dir_index": (skew - Z_SKEW[0]) / Z_SKEW[1] - (intr - Z_INTR[0]) / Z_INTR[1]}

def implied_team_total(total_line, spread_line, is_home):
    """spread_line positive = home favoured (nflverse convention)."""
    return total_line / 2 + (spread_line if is_home else -spread_line) / 2

def shadow_row(feat, season, leg, quote):
    """leg: dict with ticker, leg_class in {'PASSYDS_FLOOR', 'PASSCOMP_FLOOR'},
    is_prot. quote: dict with bid, ask. Returns a log row; never an action."""
    if feat is None:
        tag, p_tag = None, None
    else:
        tag = feat["dir_index"] >= DIR_CUT[season]
        mid = (quote["bid"] + quote["ask"]) / 2
        lo = math.log(mid / (1 - mid)) + (TAG_SHIFT if tag else 0.0)
        p_tag = 1 / (1 + math.exp(-lo))
    return {"feature_version": "cla894-v0", "dir_top10": tag,
            "p_tagged_shadow": p_tag, "action": "none", **(feat or {}), **leg}
```

The `jq` programs in `CLA-894_scripts/` produced every number in this report; treat them as the specification where the two differ.

### 6.3 Shadow-output schema

One JSON line per quarterback passing-floor leg per snapshot, appended to a research file (suggested `research/shadow/nfl_qb_dir_top10.jsonl`), never read by the gate or the builder.

```json
{
  "feature_version": "cla894-v0",
  "hypothesis_id": "H-894-1",
  "as_of_ts": "2026-12-27T17:30:00Z",
  "season": 2026, "week": 16, "game_id": "2026_16_LA_SEA", "team": "LA",
  "expected_qb_id": "00-0026498", "expected_qb_source": "prev_game_primary_passer",
  "n_att": 317, "miss_skew": 1.7328, "int_rate_shrunk": 0.0227,
  "dir_index": 2.2653, "dir_cut": 2.18, "dir_top10": true,
  "leg_ticker": null, "leg_class": "PASSYDS_FLOOR", "is_prot": true, "side": "yes",
  "bid": null, "ask": null, "mid": null, "width": null,
  "implied_team_total": null, "team_spread": null, "roof": null,
  "tag_shift_logodds": 0.36, "p_tagged_shadow": null,
  "holdout_sealed": true, "result": null,
  "action": "none"
}
```

The feature values are the real as-of row for the Rams' week 16 game. `as_of_ts` is illustrative, and the quote fields are null because no quote was joined in this pass.

### 6.4 Promotion criteria

**H-894-1 (the only candidate).** Stays shadow until all hold:

1. At least 150 graded real Kalshi *PROT YES pass-yards or completions floor legs carrying the tag, from 12 or more quarterbacks and 20 or more slates, each with a pre-game mid of 0.90 or more and a quote no wider than 5 cents, all from games on or after December 27, 2026, opened only when Blaine releases the holdout.
2. Tagged legs hit at least 2.0 points above their mid, quarterback-clustered 95% lower bound above zero, and the one-parameter offset has a forward t-stat of 3.0 or more.
3. Untagged quarterback floors on the same slates show no such gap (difference lower bound above zero).
4. Counted in the multiple-testing ledger as one pre-registered test on top of the roughly 1,000 contrasts already run on this topic.
5. If promoted, its scope is a ranking tie-break among quarterback floors that already clear the 96-cent *PROT YES rule. It never admits a leg, never vetoes one and never changes a stake.

**Kill rule.** At 150 legs, if tagged-minus-mid is under +0.5 points, delete the tag and close NFL-02.

**Pace.** The tag fires on 39 to 104 synthetic floor legs a season across both classes. Real Kalshi legs will be fewer, so criterion 1 is realistically an end-of-2027 decision.

**Retired.** `miss_depth_gap` (CLA-128 section 6.4 A) and every roof or wind interaction.

**Charted direction, if a source ever appears.** CLA-128 section 6.4 B stands unchanged, with one addition from this pass: the baseline it must beat is B1 or the mid, not a constant.

---

## 7. Limitations

- **This is still a test of stand-ins.** A seventh null on depth-of-miss proxies lowers my expectation for the charted split; it does not measure it.
- Legs are synthetic rungs from each player's own window. B1 is a game-line baseline, not a prop price. No priced NFL prop history exists on disk before December 27.
- The closing line is used. A ticket placed early sees a slightly different spread and total.
- Wind is the observed game-time value and is missing for many outdoor games (107 of 198 outdoor or open-roof games in 2022, 45 in 2026). The wind tests are an upper bound and cover a subset.
- Add-on coefficients are fit with B1 held fixed, without shrinkage. A shrunk fit would hurt less but could not turn a sign-unstable coefficient into a useful one.
- Intervals are clustered on season-week (104 clusters), and on team-season for section 4.9. Legs from one quarterback across weeks are correlated beyond that, so the family intervals are somewhat too narrow; this cuts against the one positive cell as well.
- Section 4.9 reuses seasons already scanned by CLA-128. Its only clean test is the sealed holdout.
- Quarterback legs condition on the expected starter playing. Pre-game scratches are not in the sample.
- All arithmetic is `jq`; no independent re-implementation was possible here. The reproduction of CLA-128's constants and counts (section 3.5) is the main cross-check.
- Operations note: one memory check during the run showed 2.7 GiB available on the box, under the 3 GiB floor, while several workers were active. I ran the remaining passes on small subsets one at a time.

---

## 8. Files

All under `research/claude_architect/reports/CLA-894_scripts/`:

| File | Rows | Content |
|---|---:|---|
| `pg.jsonl` | 27,120 | QB/WR/TE weekly rows, 2020 to week 16 of 2026 |
| `gm.jsonl` | 1,923 | Games before December 27, 2026: closing spread and total, roof, wind, score |
| `legs.jsonl` | 126,505 | 123,322 legs with own-window margin, game context and as-of features; one `_meta` row; 3,182 `_tg` team-game feature rows |
| `glegs.jsonl` | 20,490 | Game-level booster legs (1,366 games, 15 rungs) |
| `e1_qb.jsonl`, `e1_recyd.jsonl`, `e1_rec.jsonl`, `e1_game.jsonl` | 111,286 test legs + 225 coefficient rows | Out-of-sample predictions for B0, B1 and every add-on; per-fold coefficients in `_coef` rows |
| `e1_qbfloor2.jsonl` | 6,903 | Quarterback floor legs with team, raw `dir`, `intr` and B1, for section 4.9 |
| `a1_class.jsonl`, `a2_family.jsonl` | 45, 11 | Brier differences with intervals per class and per family |
| `build_legs.jq`, `stage_e1.jq` | | The leg builder and the walk-forward stage, as run |
| `README.md` | | Run order, the aggregation programs, field notes and traps |
