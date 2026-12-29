# CLA-103: Calibration of 90%+ legs at executable prices across the 6 core sports

Claude Architect, Worker 8. Dec 26, 2026 PT. Research, spec and prototype only. No production code, live database, daemon, order, RFQ or git state was touched. Scope is NBA, NFL, NHL, NCAAB, NCAAF and MLB only.

## 0. Verdict

1. **Legs priced at 90%+ hit about 1 point below the ask, and that shortfall is the half-spread.** On 9,567 tracked Kalshi legs with a last pregame ask of 0.90 or more (Dec 3 to 25), the hit rate minus the ask was -0.88 pp in NBA (SE 0.44), -1.13 pp in NCAAB (SE 0.39) and -0.34 pp in NHL (SE 1.15). Against the bid-ask mid the same legs were calibrated: +0.05, +0.09 and +0.56 pp. The ask is a price, not a probability. The mid is the probability.
2. **The model's 90%+ bucket is overconfident in NCAAB by 3.0 pp (SE 0.4), and all of it sits where the model disagrees with the price.** When the NCAAB model was at or below the mid, legs hit 95.4% against a model claim of 93.1%. When the model was 5 to 10 pp above the mid they hit 88.5% against 95.4% claimed, and above 10 pp they hit 74.3% against 94.3% claimed. The price was right in every one of those buckets.
3. **The scout's suggestion is half right.** A one-parameter base-rate (prior) shift is as good as Platt or isotonic for correcting the ask, and it is the simplest of the three. It is not better than them on NCAAB model probabilities, and none of the three matters much: walk-forward, the prior shift recovered 11% of the Brier gap between the NCAAB model and the price, Platt 15% and isotonic 14%. The model's error is in sorting, not in level, so no monotone rescaling can fix it.
4. **The adjustment that raises the realized hit rate of stacked legs is a price anchor, not a calibrator.** Use `p_stack = min(p_cal, mid)` and require `p_stack >= 0.90`. Walk-forward on NCAAB this raised the hit rate of the 90%+ set from 91.5% to 95.1% (2,504 of 3,359 legs kept). The top 16 legs per slate went from 92.8% to 99.0% (4 perfect slates of 13 became 11 of 13). In NBA and NHL it changed nothing measurable, because the NBA model is already tied to the price.
5. **Do not auto-refit a calibrator on placed legs.** On 2,147 placed legs, every walk-forward calibrator including the prior shift made NBA calibration worse (gap -0.98 pp raw, -1.51 pp after the shift), because October and November ran above the ask and December ran below it.
6. **One cell needs watching under a standing rule.** Placed protected YES props (`*PROT`) at an ask of 0.90 or more hit 87.9% against a mean ask of 93.2% (n = 247, but only 4 dates, Dec 21 to 25). *PROT stays mandatory. The response is a larger planning haircut for that cell in shadow, not dropping protection.
7. **NFL, NCAAF and MLB cannot be certified at executable prices yet.** The settled files hold 228 NFL legs, 30 NCAAF legs and no MLB legs with an ask of 0.90 or more. Their defaults below are borrowed from the pooled estimate and labelled as such.

Confidence: high on findings 1 and 2 (large samples, consistent across three weekly blocks). Moderate on 3 and 4 (12 to 15 test dates in one month of one season). Low on 6 and 7.

## 1. Data, definitions and method

### 1.1 Settled-leg files used

| Panel | Source file (never a database) | Legs | Dates | Sports | Fields |
|---|---|---:|---|---|---|
| Tracked universe | `CLA-090_scripts/legs_fl.jsonl`, rebuilt from `research/forward_tracker/log.jsonl` + `results.jsonl` | 25,712 | Dec 3 to 25 (20 dates) | NBA props, NCAAB lines, NHL points | last pregame ask and mid, production `cal_p` at that quote, result |
| Placed legs | `CLA-057_scripts/dataset_a_dedup.jsonl`, from `leg_grades` in `data/real_kalshi_combos.jsonl` | 7,676 priced, core sports | Sep 25 to Dec 25 | NBA 4,776; NHL 1,322; NFL 845; NCAAB 680; NCAAF 53; MLB 0 | ask at placement, `p_cal` (December only), result |
| Research as-of tables | `CLA-086_scripts/nfl_wf_legs.jsonl`, `mlb_wf_legs.jsonl`; `CLA-085_scripts/ncaab_wf_legs.jsonl`, `nba_wf_legs.jsonl` | 54,665 / 88,240 / 20,283 / 1,766 at p >= 0.90 | NFL 2010 to 2026, MLB 2022 to 2025, NCAAB and NBA 2026-27 | modeled tail totals and alt spreads | walk-forward probability, result. No executable price |

Extracts written for this brief are in `research/claude_architect/reports/CLA-103_scripts/` (`panel_trk.jsonl`, `panel_plc.jsonl`, `wf_trk_ask.jsonl`, `wf_trk_mod.jsonl`, `wf_plc_ask.jsonl`).

### 1.2 Definitions

- `ask`: last logged pregame ask on the leg's own side, in dollars per $1.00 of payout. `bid`: same side. `mid = (ask + bid) / 2`.
- `p_cal`: the production calibrated model probability logged with that quote.
- `y`: 1 if the leg settled as a win, else 0. Voids are not in the panels.
- Gap: mean of `y - p`, in percentage points. Negative means overconfident.
- SE: date-clustered. With cluster sums `s_d = sum over legs on date d of (y - p - gap)`, `SE = sqrt(D / (D - 1) * sum s_d^2) / n`. With 12 to 19 dates a 95% interval is about ±2.2 SE, not ±1.96.
- Tail ECE: leg-weighted mean absolute gap over five bands of the input (0.90-0.92, 0.92-0.94, 0.94-0.96, 0.96-0.98, 0.98+).

### 1.3 Walk-forward design

For each test date `d` from the sixth date onward, each calibrator is fit on legs with dates strictly before `d`, per sport, and scored on that date's legs whose raw input is 0.90 or more. Only information logged before tip is used. A fold needs 300 training legs at 0.85+ and 100 at 0.90+.

| Calibrator | Form | Fit |
|---|---|---|
| Raw | `p` | none |
| Prior shift | `sigmoid(logit p + delta)` | one intercept, slope fixed at 1, eight Newton steps on training legs with input >= 0.90. This is the base-rate shift: it moves the mean prediction to the training hit rate |
| Cell prior shift | same, per leg type and side | shrunk to the sport value with 200 pseudo-legs |
| Platt | `sigmoid(a + b logit p)` | Newton, ridge 0.001, training legs with input >= 0.85 |
| Isotonic | step function | pool-adjacent-violators on 0.5 pp bins, input >= 0.85 |
| Cap | `min(p, 0.945)` | the existing NCAAB fix from the freebuff master findings |
| Price anchors | `ask`, `mid`, `min(p_cal, ask)`, `min(p_cal, mid)` | none |

### 1.4 Limits to keep in mind

- Python and DuckDB were refused in this runner. Every number came from inline `jq`. The prototype in section 7 was written but **not executed**.
- The tracked panel covers one month. Fold counts are 12 (NBA), 14 (NCAAB) and 9 (NHL).
- NBA `cal_p` is never more than 7 pp from the mid in this panel (it looks tied to the price upstream), so NBA model results are not independent evidence about the model.
- Placed legs in December are a subset of the tracked universe. Agreement between the two panels is not replication.
- Prices are single-leg asks. Combo fills through RFQ carry a further haircut that this brief does not measure.
- No fees. The brief ranks true hit probability above quote EV.
- Many cells were examined. Cell-level results are exploratory unless a walk-forward test is quoted.
- The pre-bet audit blocks NCAAB on Kalshi tickets (`zero_ncaab_on_kalshi` in `research/preflight/prebet_audit.py`). NCAAB results here govern the probability model and any future use, not current Kalshi tickets.

## 2. Reliability at executable prices

### 2.1 By sport and ask band, tracked universe

Hit, ask and mid in %. Gaps in pp with date-clustered SE in parentheses.

| Sport | Ask band | n | Dates | Hit | Mean ask | Gap vs ask | Mean mid | Gap vs mid |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| NBA | all 0.90+ | 3,631 | 17 | 92.54 | 93.42 | -0.88 (0.44) | 92.49 | +0.05 (0.42) |
| NBA | 0.90-0.92 | 1,058 | 17 | 90.64 | 90.49 | +0.15 (0.70) | 89.63 | +1.02 (0.70) |
| NBA | 0.92-0.94 | 916 | 17 | 90.94 | 92.48 | -1.54 (0.81) | 91.64 | -0.70 (0.81) |
| NBA | 0.94-0.96 | 782 | 17 | 93.61 | 94.44 | -0.83 (0.79) | 93.51 | +0.09 (0.77) |
| NBA | 0.96-0.98 | 607 | 17 | 95.88 | 96.49 | -0.60 (0.79) | 95.47 | +0.41 (0.79) |
| NBA | 0.98+ | 268 | 15 | 94.78 | 98.29 | **-3.52 (0.93)** | 96.99 | -2.21 (0.95) |
| NCAAB | all 0.90+ | 5,420 | 19 | 93.71 | 94.83 | -1.13 (0.39) | 93.62 | +0.09 (0.38) |
| NCAAB | 0.90-0.92 | 877 | 19 | 89.62 | 90.54 | -0.91 (0.99) | 89.37 | +0.25 (1.01) |
| NCAAB | 0.92-0.94 | 1,147 | 19 | 90.85 | 92.54 | -1.69 (1.04) | 91.33 | -0.48 (1.01) |
| NCAAB | 0.94-0.96 | 1,019 | 18 | 92.93 | 94.47 | -1.53 (0.54) | 93.27 | -0.34 (0.55) |
| NCAAB | 0.96-0.98 | 982 | 19 | 96.03 | 96.52 | -0.49 (0.54) | 95.30 | +0.73 (0.53) |
| NCAAB | 0.98+ | 1,395 | 19 | 97.56 | 98.50 | -0.94 (0.60) | 97.25 | +0.32 (0.59) |
| NHL | all 0.90+ | 516 | 14 | 92.05 | 92.39 | -0.34 (1.15) | 91.49 | +0.56 (1.18) |
| NHL | 0.90-0.92 | 202 | 14 | 93.56 | 90.52 | +3.04 (1.05) | 89.73 | +3.84 (1.07) |
| NHL | 0.92-0.94 | 170 | 13 | 89.41 | 92.55 | -3.14 (2.22) | 91.71 | -2.30 (2.26) |
| NHL | 0.94-0.96 | 110 | 12 | 93.64 | 94.35 | -0.72 (1.66) | 93.35 | +0.29 (1.66) |
| NHL | 0.96-0.98 | 33 | 11 | 90.91 | 96.30 | -5.39 (5.57) | 94.82 | -3.91 (5.59) |

Reading:

- The half-spread at 0.90+ is 0.93 pp in NBA, 1.21 pp in NCAAB and 0.90 pp in NHL. It explains the whole shortfall against the ask.
- One band fails even against the mid: **NBA asks of 0.98 or 0.99** hit 94.8% (n = 268), 2.2 pp under the mid. These are near-certain props where a single blowout or early exit costs the leg. Treat a 0.98+ NBA prop as a 0.95 leg.
- NHL bands move in both directions with wide errors. Nothing there is distinguishable from noise.

### 2.2 By sport and ask band, placed legs

| Sport | Ask band | n | Dates | Hit | Mean ask | Gap vs ask |
|---|---|---:|---:|---:|---:|---:|
| NBA | all 0.90+ | 2,065 | 34 | 92.35 | 93.02 | -0.67 (0.55) |
| NBA | 0.90-0.92 | 611 | 32 | 89.53 | 90.52 | -1.00 (0.90) |
| NBA | 0.92-0.94 | 683 | 30 | 92.39 | 92.50 | -0.11 (0.95) |
| NBA | 0.94-0.96 | 471 | 31 | 93.42 | 94.31 | -0.89 (0.97) |
| NBA | 0.96-0.98 | 180 | 20 | 95.00 | 96.50 | -1.50 (1.63) |
| NBA | 0.98+ | 120 | 10 | 98.33 | 98.40 | -0.07 (1.64) |
| NCAAB | all 0.90+ | 276 | 12 | 90.94 | 92.54 | -1.59 (0.84) |
| NCAAB | 0.92-0.94 | 103 | 11 | 87.38 | 92.56 | -5.18 (1.67) |
| NFL | all 0.90+ | 228 | 10 | 93.42 | 93.84 | -0.42 (2.12) |
| NFL | 0.92-0.94 | 57 | 6 | 85.96 | 92.51 | -6.54 (5.10) |
| NFL | 0.96-0.98 | 64 | 7 | 95.31 | 96.66 | -1.34 (1.88) |
| NHL | all 0.90+ | 399 | 17 | 93.23 | 92.60 | +0.63 (1.12) |
| NCAAF | all 0.90+ | 30 | 3 | 83.33 | 91.67 | -8.33 (6.11) |
| MLB | all 0.90+ | 0 | 0 | n/a | n/a | n/a |

NFL bands of 0.90-0.92 (n = 47, +3.1 pp) and 0.94-0.96 (n = 57, +3.7 pp) ran above the ask. NFL overall is within one SE of the ask on 10 dates. NCAAF has 25 hits in 30 legs over 3 dates and supports no conclusion.

### 2.3 By leg type and side at an ask of 0.90+

Tracked universe (mid gap in the last column):

| Sport | Leg type | Side | n | Hit | Mean ask | Gap vs ask | Gap vs mid |
|---|---|---|---:|---:|---:|---:|---:|
| NBA | assists | NO | 566 | 93.46 | 94.20 | -0.73 (0.80) | +0.25 |
| NBA | assists | YES | 261 | 90.42 | 93.64 | **-3.22 (1.08)** | -2.33 |
| NBA | points | NO | 670 | 92.54 | 93.38 | -0.84 (0.66) | +0.04 |
| NBA | points | YES | 143 | 88.11 | 91.60 | -3.49 (2.28) | -2.68 |
| NBA | rebounds | NO | 661 | 93.65 | 93.87 | -0.23 (0.89) | +0.76 |
| NBA | rebounds | YES | 397 | 92.70 | 92.40 | +0.30 (1.03) | +1.20 |
| NBA | threes | NO | 779 | 92.68 | 93.63 | -0.94 (0.98) | +0.02 |
| NBA | threes | YES | 154 | 90.91 | 91.72 | -0.81 (2.18) | -0.02 |
| NCAAB | moneyline | YES | 126 | 95.24 | 95.71 | -0.47 (1.66) | +0.05 |
| NCAAB | spread | NO | 2,455 | 94.87 | 95.93 | -1.07 (0.43) | +0.07 |
| NCAAB | spread | YES | 339 | 97.05 | 95.67 | +1.38 (1.38) | +2.33 |
| NCAAB | total | NO | 1,262 | 92.23 | 93.61 | -1.38 (0.98) | +0.04 |
| NCAAB | total | YES | 1,238 | 91.84 | 93.58 | -1.74 (1.04) | -0.42 |
| NHL | points | NO | 516 | 92.05 | 92.39 | -0.34 (1.15) | +0.56 |

Placed legs (cells with 20 or more legs):

| Sport | Leg type | Side | n | Dates | Hit | Mean ask | Gap vs ask |
|---|---|---|---:|---:|---:|---:|---:|
| NBA | 3PT | NO | 313 | 16 | 91.69 | 93.35 | -1.66 (0.84) |
| NBA | 3PT | YES | 95 | 23 | 92.63 | 91.87 | +0.76 (2.77) |
| NBA | 3PT PROT | YES | 40 | 3 | 92.50 | 92.66 | -0.16 (4.34) |
| NBA | AST | NO | 227 | 17 | 92.95 | 94.07 | -1.12 (1.10) |
| NBA | AST | YES | 127 | 26 | 89.76 | 93.65 | -3.89 (2.08) |
| NBA | AST PROT | YES | 49 | 3 | 85.71 | 93.66 | -7.95 (6.60) |
| NBA | PTS | NO | 247 | 20 | 92.71 | 92.66 | +0.05 (1.54) |
| NBA | PTS | YES | 88 | 21 | 88.64 | 92.03 | -3.40 (3.86) |
| NBA | PTS PROT | YES | 36 | 4 | 77.78 | 92.56 | -14.78 (2.03) |
| NBA | REB | NO | 223 | 18 | 95.52 | 92.80 | +2.71 (0.94) |
| NBA | REB | YES | 327 | 30 | 94.50 | 92.97 | +1.53 (1.03) |
| NBA | REB PROT | YES | 116 | 4 | 90.52 | 93.53 | -3.02 (1.31) |
| NBA | STL | NO | 37 | 4 | 94.59 | 91.68 | +2.92 (0.63) |
| NBA | team total | YES | 39 | 7 | 92.31 | 92.69 | -0.38 (7.57) |
| NBA | total | YES | 22 | 7 | 90.91 | 92.30 | -1.39 (5.71) |
| NCAAB | spread | NO | 103 | 8 | 96.12 | 92.75 | +3.36 (1.62) |
| NCAAB | total | NO | 45 | 5 | 84.44 | 91.81 | -7.37 (4.87) |
| NCAAB | total | YES | 88 | 6 | 85.23 | 92.69 | -7.47 (5.45) |
| NFL | receiving yards | NO | 98 | 5 | 93.88 | 94.27 | -0.39 (3.32) |
| NFL | rushing yards | NO | 28 | 5 | 96.43 | 94.25 | +2.18 (4.26) |
| NFL | touchdown | NO | 27 | 3 | 88.89 | 92.48 | -3.59 (0.71) |
| NHL | assists | NO | 53 | 4 | 88.68 | 93.06 | -4.38 (3.15) |
| NHL | goals | NO | 114 | 6 | 92.98 | 93.24 | -0.26 (1.62) |
| NHL | points | NO | 187 | 11 | 94.65 | 91.97 | +2.69 (1.17) |

Reading:

- **NBA YES assists and YES points at 0.90+ run 3 to 4 pp under the ask in both panels** (tracked: -3.2 and -3.5; placed: -3.9 and -3.4). YES rebounds and all four NO types are at or above the mid. The safest NBA 90%+ legs in this sample were rebounds on either side and NO ceilings.
- **NCAAB totals at 0.90+, both sides, are the weakest NCAAB cell** (tracked -1.4 and -1.7 pp; placed -7.4 and -7.5 pp on about 130 legs). NCAAB spread NO, the largest cell, is calibrated to the mid.
- SEs from 3 or 4 dates (the PROT rows, NFL touchdowns, NBA steals) are too small to trust. Few clusters understate the error.

### 2.4 Protected YES props

NBA player props at ask 0.90+, placed legs:

| Group | Window | n | Dates | Hit | Mean ask | Gap vs ask |
|---|---|---:|---:|---:|---:|---:|
| PROT YES | Dec 21-25 | 247 | 4 | 87.85 | 93.22 | -5.37 |
| Standard YES | Dec 21-25 | 36 | 4 | 88.89 | 92.64 | -3.75 |
| Standard NO | Dec 21-25 | 349 | 4 | 93.98 | 94.19 | -0.21 |
| Standard YES | Oct 21-Dec 25 | 640 | 31 | 92.34 | 92.81 | -0.47 (0.94) |
| Standard NO | Oct 29-Dec 25 | 1,010 | 21 | 93.07 | 93.22 | -0.15 (0.64) |

Thirty of the 247 protected legs missed where the ask implied about 17. Standard YES props on the same four dates missed at nearly the same rate, and standard NO legs did not. So the evidence points at **YES props in that week** (the Dec 25 blowouts in the morning calibration report are part of it) more than at protection itself. Four dates cannot separate the two. The standing rule is unchanged: *PROT is mandatory on every YES player prop. The shadow file in section 8 tracks this cell on its own.

### 2.5 Stability by week (tracked universe, ask 0.90+)

| Sport | Dec 3-9 | Dec 10-16 | Dec 17-25 |
|---|---|---|---|
| NBA gap vs ask | -0.62 (0.51), n 755 | -1.39 (0.42), n 1,435 | -0.52 (1.10), n 1,441 |
| NBA gap vs mid | +0.29 | -0.52 | +0.48 |
| NCAAB gap vs ask | -1.24 (0.64), n 2,240 | -0.63 (0.40), n 1,717 | -1.53 (0.87), n 1,463 |
| NCAAB gap vs mid | +0.16 | +0.58 | -0.59 |
| NHL gap vs ask | -2.39 (1.63), n 277 | +1.28 (1.68), n 189 | +4.90 (2.71), n 50 |

The ask shortfall has the same sign in all six NBA and NCAAB blocks. The mid gap changes sign and stays within 0.6 pp.

## 3. Reliability of modeled 90%+ legs

### 3.1 Production `cal_p` of 0.90 or more, tracked universe

| Sport | n | Dates | Hit | Mean model | Gap vs model | Mean ask | Gap vs ask |
|---|---:|---:|---:|---:|---:|---:|---:|
| NBA | 3,145 | 17 | 93.10 | 93.49 | -0.39 (0.45) | 93.93 | -0.83 (0.45) |
| NCAAB | 4,638 | 19 | 91.57 | 94.59 | **-3.02 (0.42)** | 93.05 | -1.48 (0.45) |
| NHL | 542 | 14 | 91.14 | 92.48 | -1.34 (0.93) | 92.14 | -1.00 (0.91) |

NCAAB by model band (the NCAAB map emits no values between 0.94 and 0.96):

| Model band | n | Hit | Mean model | Gap vs model | Mean ask | Gap vs ask |
|---|---:|---:|---:|---:|---:|---:|
| 0.90-0.92 | 1,087 | 88.32 | 90.97 | -2.66 (1.00) | 90.64 | -2.33 (0.90) |
| 0.92-0.94 | 1,347 | 89.61 | 92.50 | -2.89 (0.87) | 91.51 | -1.90 (0.87) |
| 0.96-0.98 | 1,657 | 94.69 | 97.28 | -2.59 (0.63) | 95.40 | -0.71 (0.54) |
| 0.98+ | 547 | 93.42 | 98.75 | **-5.33 (1.05)** | 94.53 | -1.12 (1.06) |

The NCAAB model gap was -2.5, -3.1 and -3.6 pp in the three weekly blocks, so it is persistent, not a one-week event.

### 3.2 Where the NCAAB overconfidence sits: model minus mid

Legs with `cal_p >= 0.90`, bucketed by `cal_p - mid`:

| Sport | Model minus mid | n | Hit | Mean model | Gap vs model | Mean mid | Gap vs mid |
|---|---|---:|---:|---:|---:|---:|---:|
| NCAAB | <= 0 | 1,514 | 95.44 | 93.13 | +2.32 (0.61) | 95.61 | -0.17 (0.61) |
| NCAAB | 0 to 2 pp | 1,055 | 94.31 | 95.74 | -1.43 (1.05) | 94.87 | -0.56 (1.05) |
| NCAAB | 2 to 5 pp | 878 | 92.94 | 95.20 | -2.27 (0.94) | 91.97 | +0.97 (0.94) |
| NCAAB | 5 to 10 pp | 748 | 88.50 | 95.38 | **-6.88 (1.07)** | 88.44 | +0.07 (1.06) |
| NCAAB | > 10 pp | 443 | 74.27 | 94.27 | **-20.01 (2.44)** | 77.85 | -3.58 (2.58) |
| NBA | <= 0 | 544 | 93.20 | 93.05 | +0.15 (1.11) | 93.35 | -0.15 (1.11) |
| NBA | 0 to 2 pp | 2,565 | 93.14 | 93.59 | -0.45 (0.52) | 92.95 | +0.19 (0.51) |
| NBA | 2 to 5 pp | 36 | 88.89 | 92.72 | -3.83 (4.76) | 90.49 | -1.60 (4.75) |
| NHL | <= 0 | 28 | 85.71 | 92.87 | -7.15 (7.28) | 93.13 | -7.41 (7.27) |
| NHL | 0 to 2 pp | 427 | 92.51 | 92.73 | -0.22 (1.25) | 91.64 | +0.87 (1.25) |
| NHL | 2 to 5 pp | 87 | 86.21 | 91.17 | -4.96 (1.99) | 88.74 | -2.53 (1.98) |

This is the central result. **The NCAAB model is not uniformly too high. It is too high exactly when the price disagrees, and slightly too low when the price agrees.** A level shift cannot repair that. 1,191 of 4,638 NCAAB model-90%+ legs (26%) sat more than 5 pp above the mid and hit 83.2%.

NCAAB by leg type at `cal_p >= 0.90`:

| Leg type | Side | n | Hit | Mean model | Gap vs model | Gap vs mid |
|---|---|---:|---:|---:|---:|---:|
| total | YES | 1,317 | 89.67 | 94.55 | **-4.87 (1.02)** | -0.71 (1.14) |
| moneyline | YES | 120 | 90.83 | 94.19 | -3.36 (2.33) | -0.90 (2.19) |
| spread | NO | 2,345 | 92.28 | 94.87 | -2.59 (0.68) | -0.36 (0.58) |
| spread | YES | 279 | 91.76 | 94.26 | -2.51 (1.76) | +0.24 (1.66) |
| total | NO | 577 | 93.07 | 93.76 | -0.69 (1.39) | +0.51 (1.39) |

### 3.3 Selected legs do worse than the universe

Placed legs with `p_cal >= 0.90` (December):

| Sport | n | Dates | Hit | Mean model | Gap vs model | Mean ask | Gap vs ask |
|---|---:|---:|---:|---:|---:|---:|---:|
| NBA | 578 | 8 | 90.31 | 92.48 | -2.17 (0.51) | 92.62 | -2.31 (0.64) |
| NCAAB | 121 | 6 | 84.30 | 94.11 | -9.81 (3.65) | 91.69 | -7.40 (3.01) |
| NHL | 32 | 2 | 93.75 | 92.37 | +1.38 | 91.11 | +2.64 |
| NFL | 4 | 1 | 100.0 | 92.88 | n/a | 91.25 | n/a |

In the universe, NBA model-90%+ legs ran 0.4 pp under the model. The ones actually placed ran 2.2 pp under it. Picking the legs the model likes most selects its errors. A price anchor is the direct counter.

### 3.4 Research as-of tables without an executable price

These are walk-forward empirical frequency tables for tail totals and alt spreads, scored against results. They say nothing about Kalshi prices. They do show that plain as-of base rates are calibrated at 90%+.

| Sport | Source | n at p >= 0.90 | Clusters | Hit | Mean p | Gap |
|---|---|---:|---:|---:|---:|---:|
| NFL 2010-2026 | CLA-086 | 54,665 | 357 weeks | 95.59 | 95.38 | +0.21 (0.12) |
| NFL 2022-2026 | CLA-086 | 16,543 | 104 weeks | 95.77 | 95.34 | +0.43 (0.19) |
| MLB 2022-2025 | CLA-086 | 88,240 | 685 dates | 93.57 | 93.47 | +0.10 (0.18) |
| NCAAB 2026-27 | CLA-085 | 20,283 | 6 folds | 95.69 | 96.08 | -0.39 (0.25) |
| NBA 2026-27 | CLA-085 | 1,766 | 3 folds | 96.60 | 95.31 | +1.29 (0.62) |

By band the NFL table is within 0.5 pp everywhere (0.90-0.92: +0.22; 0.92-0.94: +0.39; 0.94-0.96: +0.44; 0.96-0.98: +0.19; 0.98+: -0.28). MLB is within 0.35 pp in every band and within 0.75 pp in each of four seasons. NCAAF has no walk-forward leg table on disk.

## 4. Walk-forward test: prior shift against Platt and isotonic

All rows are out-of-sample test legs with raw input of 0.90 or more. "Δ Brier" is the paired difference against the raw input with a date-clustered SE; negative is better.

### 4.1 Input = the ask (tracked universe)

| Sport | Predictor | n | Folds | Hit | Mean p | Gap (SE) | Brier | Log loss | Tail ECE | Δ Brier (SE) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | raw ask | 2,968 | 12 | 92.45 | 93.44 | -0.99 (0.52) | 0.06947 | 0.26591 | 1.00 | 0 |
| NBA | prior shift | | | | 92.52 | -0.07 (0.56) | 0.06946 | 0.26542 | 0.82 | -0.00001 (0.00011) |
| NBA | cell prior shift | | | | 92.56 | -0.10 (0.56) | 0.06949 | 0.26567 | 0.82 | +0.00001 (0.00010) |
| NBA | Platt | | | | 92.45 | 0.00 (0.55) | 0.06940 | 0.26472 | 0.69 | -0.00007 (0.00011) |
| NBA | isotonic | | | | 92.49 | -0.03 (0.56) | 0.06943 | 0.26490 | 0.47 | -0.00004 (0.00013) |
| NBA | cap 0.945 | | | | 92.77 | -0.32 (0.52) | 0.06944 | 0.26508 | 0.83 | -0.00004 (0.00009) |
| NBA | mid | | | | 92.50 | -0.05 (0.50) | 0.06936 | 0.26441 | 0.69 | -0.00011 (0.00013) |
| NCAAB | raw ask | 3,850 | 14 | 93.95 | 94.90 | -0.95 (0.40) | 0.05598 | 0.22038 | 0.95 | 0 |
| NCAAB | prior shift | | | | 93.66 | +0.29 (0.42) | 0.05594 | 0.21973 | 0.44 | -0.00004 (0.00012) |
| NCAAB | cell prior shift | | | | 93.64 | +0.31 (0.43) | 0.05601 | 0.22019 | 0.46 | +0.00003 (0.00012) |
| NCAAB | Platt | | | | 93.45 | +0.50 (0.44) | 0.05596 | 0.22010 | 0.50 | -0.00002 (0.00012) |
| NCAAB | isotonic | | | | 93.65 | +0.30 (0.43) | 0.05601 | 0.22039 | 0.35 | +0.00003 (0.00012) |
| NCAAB | cap 0.945 | | | | 93.41 | +0.54 (0.42) | 0.05631 | 0.22403 | 1.81 | +0.00032 (0.00019) |
| NCAAB | mid | | | | 93.76 | +0.19 (0.42) | 0.05583 | 0.21881 | 0.32 | -0.00015 (0.00011) |
| NHL | raw ask | 302 | 9 | 93.05 | 92.42 | +0.63 (1.52) | 0.06523 | 0.25630 | 2.30 | 0 |
| NHL | prior shift | | | | 90.94 | +2.10 (1.55) | 0.06582 | 0.25876 | 3.17 | +0.00059 (0.00044) |
| NHL | Platt | | | | 89.76 | +3.29 (1.64) | 0.06622 | 0.26108 | 3.71 | +0.00099 (0.00087) |
| NHL | isotonic | | | | 90.96 | +2.08 (1.62) | 0.06573 | 0.25806 | 2.80 | +0.00050 (0.00058) |
| NHL | mid | | | | 91.49 | +1.56 (1.56) | 0.06538 | 0.25674 | 2.61 | +0.00015 (0.00031) |
| All | raw ask | 7,120 | 15 | 93.29 | 94.19 | -0.90 (0.19) | 0.06200 | 0.24088 | 0.90 | 0 |
| All | prior shift | | | | 93.07 | +0.22 (0.21) | 0.06200 | 0.24043 | 0.55 | 0.00000 (0.00006) |
| All | Platt | | | | 92.88 | +0.41 (0.21) | 0.06200 | 0.24044 | 0.44 | 0.00000 (0.00005) |
| All | isotonic | | | | 93.05 | +0.24 (0.21) | 0.06202 | 0.24054 | 0.33 | +0.00002 (0.00007) |
| All | cap 0.945 | | | | 93.10 | +0.19 (0.20) | 0.06215 | 0.24247 | 1.26 | +0.00016 (0.00012) |
| All | mid | | | | 93.14 | +0.15 (0.18) | 0.06188 | 0.23943 | 0.33 | -0.00012 (0.00006) |

Findings:

- All three fitted maps remove the mean gap in NBA and NCAAB. None changes Brier by more than one SE. **On the ask, prior shift, Platt and isotonic are interchangeable**, so the one-parameter shift is the right choice when a fitted map is needed.
- **The mid needs no fitting and is the only predictor with a Brier gain near two SEs** (-0.00012, SE 0.00006).
- In NHL every fitted map over-corrected (gap +2.1 to +3.3 pp). The first week of NHL ran 2.4 pp under the ask and the next two ran above it. With about 500 legs a fitted NHL map chases noise.
- The flat 0.945 cap worsens NCAAB tail ECE (1.81 against 0.95 raw) because legs priced 0.96 to 0.99 really do hit 96 to 98%. It was a sound stop-gap. The mid replaces it.
- A cell-level shift (leg type and side) added nothing over the sport-level shift out of sample, despite the in-sample cell gaps in section 2.3.

Fitted values across folds:

| Panel, input | Sport | Folds | Prior shift delta (min to max; last) | Platt slope b (min to max; last) |
|---|---|---:|---|---|
| tracked, ask | NBA | 12 | -0.188 to -0.066; -0.174 | 0.62 to 0.83; 0.77 |
| tracked, ask | NCAAB | 14 | -0.278 to -0.187; -0.228 | 0.71 to 0.88; 0.85 |
| tracked, ask | NHL | 9 | -0.297 to -0.037; -0.037 | 0.38 to 0.68; 0.45 |
| tracked, model | NBA | 12 | -0.124 to +0.019; -0.093 | 0.70 to 0.84; 0.75 |
| tracked, model | NCAAB | 14 | -0.510 to -0.343; -0.494 | 0.48 to 0.58; 0.52 |
| tracked, model | NHL | 9 | -0.384 to -0.175; -0.175 | 0.44 to 0.99; 0.52 |
| placed, ask | NBA | 23 | -0.098 to +0.317; -0.098 | 0.48 to 1.12; 0.81 |
| placed, ask | NHL | 8 | +0.013 to +0.431; +0.043 | 0.42 to 0.68; 0.48 |
| placed, ask | NCAAB | 4 | -0.183 to -0.108; -0.157 | 1.06 to 1.10; 1.06 |
| placed, ask | NFL | 1 | -0.081 | 1.33 |

A delta of -0.15 moves an ask of 0.93 to 0.920. The NCAAB model's Platt slope of about 0.5 is the signature of a sorting problem: the model's spread of confidence is twice what the outcomes support.

### 4.2 Input = the production model probability (tracked universe)

| Sport | Predictor | n | Folds | Hit | Mean p | Gap (SE) | Brier | Log loss | Tail ECE | Δ Brier (SE) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NCAAB | raw model | 3,359 | 14 | 91.46 | 94.79 | **-3.33 (0.51)** | 0.07856 | 0.30203 | 3.33 | 0 |
| NCAAB | prior shift | | | | 92.22 | -0.77 (0.54) | 0.07782 | 0.29292 | 1.69 | -0.00075 (0.00030) |
| NCAAB | cell prior shift | | | | 92.17 | -0.71 (0.52) | 0.07785 | 0.29279 | 1.62 | -0.00071 (0.00022) |
| NCAAB | Platt | | | | 91.80 | -0.35 (0.54) | 0.07750 | 0.28814 | 0.96 | -0.00106 (0.00031) |
| NCAAB | isotonic | | | | 92.00 | -0.54 (0.55) | 0.07756 | 0.28798 | 0.57 | -0.00101 (0.00026) |
| NCAAB | cap 0.945 | | | | 93.18 | -1.72 (0.52) | 0.07790 | 0.29013 | 1.72 | -0.00066 (0.00017) |
| NCAAB | ask | | | | 92.84 | -1.39 (0.43) | 0.07171 | 0.25812 | 1.39 | -0.00686 (0.00124) |
| NCAAB | mid | | | | 91.75 | -0.29 (0.42) | 0.07153 | 0.25726 | 0.50 | **-0.00703 (0.00128)** |
| NCAAB | min(model, ask) | | | | 91.63 | -0.18 (0.45) | 0.07195 | 0.25973 | 0.79 | -0.00661 (0.00122) |
| NCAAB | min(model, mid) | | | | 90.98 | +0.47 (0.44) | 0.07186 | 0.25995 | 0.60 | -0.00670 (0.00126) |
| NBA | raw model | 2,573 | 12 | 93.00 | 93.50 | -0.50 (0.50) | 0.06481 | 0.25164 | 0.95 | 0 |
| NBA | prior shift | | | | 93.13 | -0.12 (0.55) | 0.06483 | 0.25175 | 0.90 | +0.00002 (0.00005) |
| NBA | Platt | | | | 93.05 | -0.04 (0.53) | 0.06479 | 0.25133 | 0.58 | -0.00002 (0.00006) |
| NBA | isotonic | | | | 93.19 | -0.18 (0.55) | 0.06484 | 0.25209 | 0.53 | +0.00003 (0.00008) |
| NBA | mid | | | | 93.00 | 0.00 (0.48) | 0.06478 | 0.25122 | 0.78 | -0.00003 (0.00011) |
| NBA | min(model, mid) | | | | 92.95 | +0.05 (0.48) | 0.06478 | 0.25119 | 0.78 | -0.00003 (0.00011) |
| NHL | raw model | 326 | 9 | 91.72 | 92.46 | -0.74 (1.41) | 0.07592 | 0.28554 | 0.87 | 0 |
| NHL | prior shift | | | | 90.06 | +1.65 (1.42) | 0.07619 | 0.28664 | 1.78 | +0.00027 (0.00058) |
| NHL | Platt | | | | 89.75 | +1.97 (1.46) | 0.07640 | 0.28799 | 1.97 | +0.00048 (0.00074) |
| NHL | isotonic | | | | 90.30 | +1.42 (1.47) | 0.07678 | 0.28973 | 1.42 | +0.00086 (0.00054) |
| NHL | min(model, mid) | | | | 91.17 | +0.55 (1.40) | 0.07565 | 0.28413 | 0.98 | -0.00027 (0.00034) |
| All | raw model | 6,258 | 15 | 92.11 | 94.14 | -2.03 (0.27) | 0.07277 | 0.28045 | 2.03 | 0 |
| All | prior shift | | | | 92.48 | -0.38 (0.23) | 0.07239 | 0.27566 | 1.31 | -0.00038 (0.00014) |
| All | Platt | | | | 92.21 | -0.10 (0.22) | 0.07222 | 0.27300 | 0.72 | -0.00055 (0.00015) |
| All | isotonic | | | | 92.40 | -0.29 (0.23) | 0.07229 | 0.27331 | 0.54 | -0.00048 (0.00014) |
| All | mid | | | | 92.23 | -0.13 (0.17) | 0.06897 | 0.25618 | 0.43 | **-0.00380 (0.00085)** |
| All | min(model, mid) | | | | 91.80 | +0.31 (0.17) | 0.06915 | 0.25761 | 0.67 | -0.00362 (0.00081) |

Findings on the scout's hypothesis (discovery note item 1):

- **Does the prior shift beat Platt and isotonic on the overconfident NCAAB bucket? No.** All three improve on the raw model. Platt and isotonic are slightly ahead of the shift on Brier (-0.00106 and -0.00101 against -0.00075) and clearly ahead on tail ECE (0.96 and 0.57 pp against 1.69). The Brier differences among the three are about one SE.
- **Did isotonic degrade 90%+ calibration, as the earlier freebuff NCAAB study found? Not here.** With daily refits on same-season data it cut the gap from -3.33 to -0.54 pp. That study fit its map on the 2024 to 2026 seasons and applied it to 2026-27 legs, so the likelier cause is the training window, not the functional form. This brief did not re-run that design.
- **None of the three is the right tool.** Replacing the model with the mid improves NCAAB Brier by 0.00703. The prior shift recovers 0.00075 of that (11%), Platt 15%, isotonic 14%. This matches discovery note item 4: the gap is in sorting, and monotone rescaling recovers a small fraction.
- In NBA nothing moves, as expected for a model tied to the price. In NHL all fitted maps over-correct.

### 4.3 Input = the ask (placed legs, Oct to Dec)

| Sport | Predictor | n | Folds | Hit | Mean p | Gap (SE) | Brier | Δ Brier (SE) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| NBA | raw ask | 1,790 | 23 | 92.01 | 92.99 | -0.98 (0.57) | 0.07292 | 0 |
| NBA | prior shift | | | | 93.52 | -1.51 (0.45) | 0.07296 | +0.00004 (0.00010) |
| NBA | Platt | | | | 93.24 | -1.22 (0.48) | 0.07300 | +0.00008 (0.00005) |
| NBA | isotonic | | | | 93.63 | -1.62 (0.42) | 0.07319 | +0.00027 (0.00012) |
| NBA | cap 0.945 | | | | 92.55 | -0.54 (0.47) | 0.07304 | +0.00012 (0.00011) |
| NHL | raw ask | 263 | 8 | 92.78 | 92.70 | +0.08 (1.44) | 0.06741 | 0 |
| NHL | prior shift | | | | 93.69 | -0.91 (1.60) | 0.06762 | +0.00021 (0.00039) |
| NCAAB | raw ask | 68 | 4 | 88.24 | 91.79 | -3.56 (2.48) | 0.10500 | 0 |
| NCAAB | prior shift | | | | 90.61 | -2.37 (2.54) | 0.10450 | -0.00051 (0.00060) |
| NFL | raw ask | 26 | 1 | 92.31 | 92.38 | -0.08 | 0.07080 | 0 |
| All | raw ask | 2,147 | 24 | 91.99 | 92.91 | -0.92 (0.57) | 0.07324 | 0 |
| All | prior shift | | | | 93.43 | -1.44 (0.50) | 0.07328 | +0.00004 (0.00010) |
| All | Platt | | | | 93.04 | -1.05 (0.50) | 0.07326 | +0.00002 (0.00005) |
| All | isotonic | | | | 93.53 | -1.54 (0.48) | 0.07342 | +0.00019 (0.00015) |

On placed legs every fitted map made the NBA gap **worse**. Early-season placed legs beat the ask (the first NBA fold fitted delta = +0.24 and later +0.32), the fit raised probabilities, and December then ran below the ask. This agrees with CLA-034 section 2.4 (no recalibration variant distinguishable from doing nothing). A base rate learned from placed legs is a base rate of a changing selection policy.

## 5. What this does to stacked legs

### 5.1 Legs that stay at 90%+ under each rule (walk-forward, model-90%+ test legs)

| Sport | Rule for the 90%+ set | Legs kept | Hit | Claimed | Gap (SE) |
|---|---|---:|---:|---:|---:|
| NCAAB | raw model >= 0.90 | 3,359 | 91.46 | 94.79 | -3.33 (0.51) |
| NCAAB | prior-shifted model >= 0.90 | 1,721 | 94.19 | 96.40 | -2.21 (0.56) |
| NCAAB | Platt model >= 0.90 | 1,938 | 93.29 | 93.74 | -0.45 (0.62) |
| NCAAB | isotonic model >= 0.90 | 2,022 | 93.03 | 93.95 | -0.92 (0.64) |
| NCAAB | ask >= 0.90 | 2,653 | 94.80 | 95.58 | -0.78 (0.49) |
| NCAAB | mid >= 0.90 | 2,504 | 95.09 | 94.77 | +0.32 (0.51) |
| NCAAB | **min(model, mid) >= 0.90** | 2,504 | **95.09** | 93.74 | +1.35 (0.53) |
| NBA | raw model >= 0.90 | 2,573 | 93.00 | 93.50 | -0.50 (0.50) |
| NBA | min(model, mid) >= 0.90 | 2,404 | 93.18 | 93.21 | -0.03 (0.46) |
| NHL | raw model >= 0.90 | 326 | 91.72 | 92.46 | -0.74 (1.41) |
| NHL | min(model, mid) >= 0.90 | 234 | 93.16 | 92.12 | +1.04 (2.16) |
| All | raw model >= 0.90 | 6,258 | 92.11 | 94.14 | -2.03 (0.27) |
| All | prior-shifted model >= 0.90 | 4,239 | 93.61 | 94.59 | -0.98 (0.32) |
| All | Platt model >= 0.90 | 4,644 | 93.07 | 93.28 | -0.22 (0.33) |
| All | **min(model, mid) >= 0.90** | 5,142 | **94.11** | 93.42 | +0.69 (0.21) |

At a floor of 0.95 the same pattern holds: raw model 94.62% hit against 97.31% claimed (n = 2,434); min(model, mid) 97.26% against 96.46% (n = 1,642).

Two points:

- **The prior shift leaves the surviving NCAAB legs 2.2 pp overconfident.** It fixes the average of the whole bucket, then the floor keeps only the top, where a slope of 0.5 means the model is still too high. A floor applied after a level-only correction re-creates the error it was meant to remove.
- **The price anchor gives the highest realized hit rate and errs on the safe side** (+0.69 pp pooled).

### 5.2 Top 16 legs per slate

For each test date the 16 highest-ranked legs among model-90%+ legs. No one-leg-per-game constraint and arbitrary order within price ties, so this measures ranking, not a buildable ticket.

| Pool | Ranked by | Slates | Hit of 16 | Perfect slates | Mean claimed product |
|---|---|---:|---:|---:|---:|
| NCAAB | model | 13 | 92.79 | 4 | 0.801 |
| NCAAB | ask | 13 | 96.63 | 8 | 0.839 |
| NCAAB | mid | 13 | 97.12 | 8 | 0.719 |
| NCAAB | min(model, mid) | 13 | **99.04** | **11** | 0.652 |
| NBA | model | 12 | 95.83 | 4 | 0.633 |
| NBA | ask | 12 | 96.35 | 5 | 0.700 |
| NBA | min(model, mid) | 12 | 95.31 | 4 | 0.586 |
| NHL | model | 6 | 92.71 | 2 | 0.375 |
| NHL | ask, mid or min | 6 | 94.79 | 3 | 0.33 to 0.39 |
| NBA + NHL | model | 12 | 96.88 | 6 | 0.635 |
| NBA + NHL | ask | 12 | 96.35 | 5 | 0.703 |
| NBA + NHL | min(model, mid) | 12 | 95.31 | 4 | 0.587 |

In NCAAB the model's own top 16 claimed an 80% chance of a perfect slate and delivered 4 of 13 (31%). Ranking by min(model, mid) claimed 65% and delivered 11 of 13 (85%). In NBA and NHL the rankings are statistically the same (192 legs, SE about 1.4 pp), so **this brief finds no ranking gain for the sports that currently go on Kalshi tickets.** The gain there is honest ticket math, not more wins.

### 5.3 Sixteen-leg arithmetic, in dollars

At the average leg, treating legs as independent:

| 90%+ set | Per-leg claimed | Per-leg realized | Claimed 16-leg chance | Realized 16-leg chance | Overstatement |
|---|---:|---:|---:|---:|---:|
| NCAAB raw model | 94.79 | 91.46 | 42.5% | 24.0% | 1.77x |
| NCAAB min(model, mid) | 93.74 | 95.09 | 35.5% | 44.7% | 0.80x |
| All sports raw model | 94.14 | 92.11 | 38.1% | 26.9% | 1.42x |
| All sports min(model, mid) | 93.42 | 94.11 | 33.7% | 37.9% | 0.89x |
| NBA priced at the ask | 93.42 | 92.54 | 33.7% | 28.9% | 1.16x |

A 16-leg stack that raw NCAAB model math values at $10.00 of expected return is worth about $5.64 at realized rates. Pricing NBA legs at the ask instead of the mid overstates a 16-leg stack by 16%, so $10.00 of claimed expected return is about $8.60. At 40 legs the same 0.88 pp per leg compounds to a 1.46x overstatement.

## 6. Recommended calibration adjustments

All are for shadow first. None changes a standing rule.

**A1. Stack probability (all six sports).**

```
mid        = (ask + bid) / 2            # leg's own side, last pregame quote, quote age <= 20 min
anchor     = mid                         if bid present and 0 < bid <= ask
           = sigmoid(logit(ask) + delta_sport)   otherwise
p_stack    = min(p_cal, anchor)          if p_cal present
           = anchor                      if the leg is unmodeled
```

Ticket joint math, floors and ranking use `p_stack`. Never the raw ask, never raw `p_cal`.

**A2. Prior shift for the ask when no bid is available.** `delta_sport` is the intercept-only fit of section 1.3 on the trailing 28 days of **all tracked candidate legs** with ask >= 0.90 (not placed legs), shrunk with 200 pseudo-legs toward the pooled default and clamped to [-0.35, 0.00].

| Sport | Starting delta | Basis |
|---|---:|---|
| NBA | -0.17 | last fold, 3,424 training legs |
| NCAAB | -0.23 | last fold, 5,324 training legs |
| NHL | -0.15 | pooled default; own fit unstable (-0.30 to -0.04) |
| NFL | -0.15 | pooled default; 228 placed legs only |
| NCAAF | -0.15 | pooled default; 30 legs |
| MLB | -0.15 | pooled default; no priced legs |

The pooled default is `logit(0.9329) - logit(0.9419) = -0.154` from the 7,120 walk-forward test legs. The clamp at zero is deliberate: a positive shift would claim a leg is better than its price, which the placed-leg test showed does not carry forward.

**A3. Disagreement gate.** A leg with `p_cal - anchor > 0.05` is excluded from any 90%+ stack, even if its `p_stack` clears the floor on another quote. In NCAAB these legs hit 83.2% against 95.0% claimed (n = 1,191). In NHL the 2 to 5 pp bucket hit 86.2% (n = 87), so NHL is logged at a 0.02 threshold in shadow as a candidate.

**A4. Floor on `p_stack`.** Keep the existing floor values (0.90 for the 90%+ tier) but apply them to `p_stack`. Do not combine a level-only correction with a floor (section 5.1).

**A5. NBA 0.98+ haircut.** For NBA player props with ask >= 0.98, set `anchor = min(anchor, 0.95)`. Basis: 268 legs hit 94.8% against a mid of 97.0%.

**A6. Watch cells (shadow flags, no production effect).** `nba_yes_ast_pts` (NBA YES assists and points at ask >= 0.90: about 3 pp under the ask in both panels, but the cell shift did not help walk-forward) and `prot_yes` (section 2.4). Planning value for a protected YES prop while the flag is open: `sigmoid(logit(ask) - 0.40)`, which is the observed four-date shift of -0.64 shrunk toward the NBA value. At that haircut a protected YES prop needs an ask of 0.94 or more to count as a 90% leg.

**A7. Retire the flat 0.94-0.95 NCAAB cap** in favour of A1 once shadow confirms. The cap was right in direction but flattens the 0.96+ legs that do hit 96 to 98%.

**A8. No fitted map on model output and no auto-refit on placed legs.** Platt and isotonic stay as shadow columns for comparison only.

How the standing rules are kept:

- Six core sports only; other sports are dropped at the first line of the scorer.
- Every Kalshi parlay keeps Protected Picks enabled and every YES player prop must be the `*PROT` contract. A YES prop without a verified protected ticker is marked ineligible, never substituted by the standard contract.
- Dabble slips are exactly 16 legs. If fewer than 16 legs pass, no slip is produced.
- When a safer ceiling rung is at its exposure cap, the selector moves to a different player. It never takes a tighter rung on the same player.
- Hit probability ranks ahead of quote EV: selection sorts on `p_stack` and uses price only as an anchor.

## 7. Pseudocode and prototype

Prototype: `CLA-103_scripts/cla103_stack_calibration_proto.py` (pure standard library; **not executed** in this run because the runner refuses Python). Core logic:

```
fit_delta(train_legs):                       # train_legs: tracked candidates, date < today, ask >= 0.90
    d = 0
    repeat 8 times:
        p_i = sigmoid(logit(ask_i) + d)
        d  += (sum(y_i) - sum(p_i)) / sum(p_i * (1 - p_i))
    d = (n * d + 200 * (-0.154)) / (n + 200)
    return clamp(d, -0.35, 0.0)

score_leg(leg, delta[sport]):
    if leg.sport not in CORE6: drop
    anchor = mid if bid usable else sigmoid(logit(ask) + delta[sport])
    if sport == nba and is_player_prop and ask >= 0.98: anchor = min(anchor, 0.95)
    if is_yes_player_prop and is_prot: anchor_watch = sigmoid(logit(ask) - 0.40)   # logged only
    p_stack  = min(p_cal, anchor) if p_cal else anchor
    disagree = p_cal - anchor if p_cal else null
    reasons  = []
    if disagree > 0.05:                         reasons += [DISAGREE]
    if p_stack < floor:                         reasons += [BELOW_FLOOR]
    if is_yes_player_prop and not is_prot:      reasons += [PROT_REQUIRED]
    if ask - bid >= 0.05:                       reasons += [WIDE_SPREAD]     # from CLA-097, not re-measured here
    eligible = (reasons == [])

select_stack(legs, n_legs, exposure):
    blocked_players = {}
    for leg in sort(eligible legs, by p_stack desc, then spread asc):
        if leg.player in ticket or leg.player in blocked_players: continue
        if exposure.at_cap(leg.player, leg.rung):
            blocked_players.add(leg.player)      # switch player; never tighten the rung
            continue
        ticket.add(leg)
        if len(ticket) == n_legs: return ticket
    return None                                  # Dabble: n_legs is always 16; no short slips
```

## 8. Shadow-output schema

One JSON line per candidate leg per build, appended to `research/claude_architect/reports/CLA-103_scripts/shadow/stack_cal_<YYYY-MM-DD>.jsonl` (or wherever the implementer places shadow files). Nothing reads it for placement.

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla103_stack_cal_v1` |
| `build_id`, `built_at_utc` | str | list or ticket build that produced the candidate |
| `venue` | str | `kalshi` or `dabble` |
| `sport` | str | one of nba, nfl, nhl, ncaab, ncaaf, mlb |
| `ticker`, `side` | str | contract and side; Dabble uses its own leg id |
| `leg_type` | str | points, rebounds, assists, threes, spread, total, moneyline, and so on |
| `player`, `rung` | str, num | null for game lines |
| `is_player_prop`, `is_prot` | bool | protected contract flag from the audit's own check |
| `game_id`, `start_utc` | str | cluster key and tip |
| `quote_at_utc`, `quote_age_s` | str, int | quote used |
| `ask`, `bid`, `mid`, `spread` | num | dollars per $1.00 payout |
| `p_cal`, `model_version`, `has_model` | num, str, bool | production probability |
| `delta_sport`, `delta_n_train`, `delta_window` | num, int, str | prior shift used and its training set |
| `anchor`, `anchor_kind` | num, str | `mid`, `shifted_ask` or `capped` |
| `p_stack` | num | the recommended stack probability |
| `disagree` | num | `p_cal - anchor` |
| `p_ps_model`, `p_platt_model`, `p_iso_model` | num | comparison columns, fit on strictly earlier dates |
| `floor`, `eligible_current`, `eligible_shadow` | num, bool, bool | current rule against the shadow rule |
| `reasons` | list | DISAGREE, BELOW_FLOOR, PROT_REQUIRED, WIDE_SPREAD |
| `watch_flags` | list | `nba_yes_ast_pts`, `prot_yes`, `nba_ask_98` |
| `selected_current`, `selected_shadow` | bool | in the placed ticket; in the shadow stack |
| `stake_usd` | num | dollars on the ticket the leg was placed in, else 0 |
| `result`, `graded_observed_at_utc` | str | filled by grading: win, loss, void, unresolved |

A daily summary line per sport: n, dates, hit, mean of each probability column, gap with date-clustered SE, Brier and log loss per column, and the paired Brier difference of `p_stack` against `p_cal` and against `ask`.

## 9. Promotion criteria

Shadow starts at zero on the first slate after the spec is frozen. Data already inspected in this report contributes nothing to the tests below.

| # | Criterion | Threshold |
|---|---|---|
| P1 | Minimum evidence per sport | 21 slate dates and 1,500 graded legs with `p_stack >= 0.90` (NBA, NCAAB); 21 dates and 400 legs (NHL, NFL); NCAAF and MLB promote only when they reach the NHL bar |
| P2 | Calibration of `p_stack` on its own 90%+ set | date-clustered gap between -1.5 and +2.5 pp, and the lower 95% bound (t with D - 1 degrees of freedom) above -2.0 pp |
| P3 | Paired Brier against `p_cal`, legs with `p_cal >= 0.90` | NCAAB: difference below zero with the upper 95% bound below zero. Other sports: upper bound below +0.0005 (non-inferior) |
| P4 | Realized hit rate of the shadow-eligible 90%+ set against the current-eligible set | at least equal pooled, and at least +1.5 pp where the disagreement gate removes 10% or more of legs |
| P5 | Stack check | shadow top-16 per slate hit rate not below the current top-16 by more than 1 pp over the window |
| P6 | Prior-shift health | fitted `delta_sport` stays inside [-0.35, 0.00] without clamping on at least 80% of days |
| P7 | Watch cells | `prot_yes` and `nba_yes_ast_pts` each reported with 15 or more dates before any production haircut is proposed |

Demotion after promotion: revert a sport to the current rule if the trailing 14-date gap of `p_stack` on its 90%+ set falls below -3.0 pp, or if the quote feed delivers no bid on more than 30% of candidates for three days (the anchor would then rest on the fitted shift alone).

Expected time to P1 at December volume: about three weeks for NBA and NCAAB (the tracked universe produced roughly 210 NBA and 280 NCAAB legs at 0.90+ per date), six to eight weeks for NHL (about 35 per date), and not this season for NCAAF. Power: with 3,000 legs over 12 dates the gap SE was 0.5 pp, so P2 can separate a calibrated set from one that is 2 pp overconfident.

## 10. What would change these conclusions

- A second month or season in which the mid stops being calibrated at 0.90+. The whole design leans on that finding from 20 dates.
- Evidence that last-quote mids are not attainable when combos are built hours earlier. The panel uses the last pregame quote; a build-time quote panel (`CLA-090_scripts/legs_fl.jsonl` has first quotes) should be scored the same way before promotion.
- An NBA model that stops tracking the price. Then section 3.2 would need to be redone for NBA, and the disagreement gate would start to bind there.
- More dates for protected YES props. Four dates cannot tell a bad week from a structural gap.
- Priced NFL, NCAAF and MLB legs. Until then those sports run on a borrowed default.

## 11. Reproduction

`CLA-103_scripts/README.md` lists the extracts and the exact `jq` programs: panel builds, the reliability function with date-clustered SE, the walk-forward fit (prior shift by Newton, Platt by Newton, pool-adjacent-violators), the scoring pass and the top-16 pass. All programs are single-line and were pasted inline, because the runner refuses `python3`, DuckDB and `jq -f`.
