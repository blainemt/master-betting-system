# CLA-353 — Leg-selection rules: manager third-time-through quick-hook index (catalog MLB-04)

Chief Quant & Pre-Live Auditor (Claude). Written 2026-12-27, 6:29–6:56 PM PT. Research, spec and prototype only: no database, production file, order path, RFQ, daemon or git state was touched. Scope is MLB, one of the six core sports. The MLB season ended 2026-09-27, so no result from December 27 onward was opened.

Evidence labels: **[V]** computed in this session from files on disk (scripts in `CLA-353_scripts/`); **[P]** prior brief, not re-run (CLA-258 unless stated); **[D]** arithmetic derived from those; **[A]** assumption; **[H]** hypothesis, not tested.

## 1. Executive summary

1. **The quick-hook index still picks no leg.** On 2,274 real 2026 Kalshi strikeout floors at 85c or more, teams in the top third of the index hit 0.64 points better against the mid than the bottom third (SE 1.29). On three seasons of box lines the same contrast is +0.43 (SE 0.53) for 2+ strikeouts and −0.10 (SE 0.80) for 12+ outs. No inclusion threshold or veto below uses the index.
2. **What does sort pitcher floors is who starts and for which team.** A starter with 10+ earlier starts and a strikeout rate of 27% or more over his last 10 recorded 2+ strikeouts in 98.7% of 994 starts and 3+ in 94.8% (2024–2026, same in each season). Starters with fewer than five earlier starts are at 75–89% for 2+.
3. **The candidate rule set hit 93.9% on 1,020 real legs** (2+ or 3+ strikeouts, mid 90c or more, quote under 5c wide, not a new starter, not a short-start team): ask 93.2c, mid 92.1c, Brier 0.058; 93.8% in the first half of 2026 and 94.0% in the second. The 278 legs those two vetoes removed hit 89.2% against a 93.1c ask, all of it in the second half. That veto came from a lead found on the same season, so it is not yet an out-of-sample result.
4. **Switch pitchers, never tighten the rung.** When the safest rung is unavailable, the next rung up on the same pitcher hit 81.0%; the safest rung of another pitcher on the same slate hit 92.3% (+11.3 points, SE 0.9; 1,477 pitcher-games).
5. **Independence.** Two starters' strikeout floors are independent, in the same game (phi 0.01 ± 0.01; real legs −0.01 ± 0.03) and across games. A pitcher's strikeout floor and his outs floor are nearly one bet (phi 0.34–0.40). A pitcher floor moves with his team's moneyline (0.12–0.22) and with a same-game NO Over tail (0.09–0.22).
6. **NO strikeout ceilings stay excluded.** At 96c or more they hit 94.4% against a 97.0c ask (−2.6 points, SE 0.6; 1,487 legs).
7. **Tail totals and right tails: nothing.** Games between two quick-hook teams went over 12.5 runs 1.9 points less often after a control for the starters' form (z −1.7, about 190 looks in this brief). Long-leash pitchers did not produce more right-tail strikeout games.
8. **Dabble.** A main-line strikeout pick is a 55% leg (4,393 pitcher-games) and the index does not sort it. No MLB pitcher leg belongs in a 16-leg slip unless its market-implied chance is 90% or more.
9. **Not verified:** whether Kalshi lists a Protected (`*PROT`) MLB strikeout series. The placer rejects a YES player prop on a plain series, so every Kalshi rule here waits on that. Manager identity is still a team proxy. Everything is log-only until Blaine approves it.

---

## 2. Scope, data and method

**What this brief adds.** MLB-04 has a design (CLA-031, CLA-070), a walk-forward (CLA-168) and an executed prototype (CLA-258). CLA-258 showed the index is real (year-over-year r 0.41; it predicts the next quick hook, z 7.1) and does not reach strikeout legs **[P]**. This brief turns that into ticket rules and tests the parts CLA-258 left open: dependence between legs, game tails, the capped-rung rule, floor classes, and a Dabble-style accuracy check.

**Tools.** `python3` ran in this session. Three scripts were written and executed once each: `q00_inspect.py`, `q01_leg_rules.py`, `q02_rule_checks.py`. Outputs are in `CLA-353_scripts/out/` (`q01_summary.txt`, `q01_results.json`, `q02_summary.txt`, `q02_results.json`). A rule-lint prototype is in `cla353_lint.py` (section 8).

**Inputs** (parquet and JSONL only; no SQLite file was opened):

| File | Rows | Content |
|---|---:|---|
| `CLA-258_scripts/out/qh_starts.parquet` | 19,174 starts, 2023–2026 | Box line per starter with as-of features: leash bucket, pitches and strikeout rate over the last 10 starts, team index ranks, `u_short10` |
| `research/freebuff_runs/fbq529_work/games_2023..2026.parquet` | 9,587 games joined | Final scores (totals and margins) |
| `CLA-258_scripts/out/kalshi_k_legs_2026.jsonl` | 62,620 leg-sides, 184 dates | Real `KXMLBKS` strikeout-ladder contracts, last quote before first pitch (median 15 minutes before **[P]**), graded |

**As-of classes** (fixed before any result was read; every input uses dates strictly before the start):

| Name | Definition |
|---|---|
| `EST` | 10+ earlier starts and mean pitches over the last 10 starts ≥ 90 |
| `MID` | 5+ earlier starts and mean pitches 80–89.9 (or ≥ 90 with 5–9 starts) |
| `SHORT` | mean pitches under 80 |
| `NEW` | fewer than 5 earlier starts in the file, or no leash bucket |
| `K_HI` / `K_MID` / `K_LO` | strikeouts per batter over the last 10 starts ≥ 0.27 / 0.22–0.27 / under 0.22 (0.27 sits between the 75th percentile, 0.250, and the 90th, 0.279) |
| short-start team | team in the top fifth of that date's starters by `u_short10`, the team's shrunk share of starts under 10 outs. CLA-258's frozen forward flag is "top six of 30 teams"; I used the within-slate version because a 30-team table per date was not rebuilt |
| quick-hook / long-leash third | thirds of the team's rank among 30 teams (`qh3_pct`, `long3_pct`) **[P]** |

**Design.**
- Box-line tests use test seasons 2024, 2025 and 2026 (14,392 starts). Cell forecasts for season T come from seasons before T, shrunk by 20 pseudo-starts toward the base rate.
- Game-tail thirds use cut points from earlier seasons only.
- Real-leg tests are one season. Rule sets are reported on two chronological halves (cut 2026-07-01). "Tight" means a quote under 5c wide.
- Standard errors are clustered by date. Dependence estimates use a 300-draw bootstrap over dates.
- **Looks.** About 190 selector-style contrasts and rule cells, plus about 45 dependence estimates. Add 190 to the multiple-testing ledger. At that count a single contrast needs |z| of about 3.65 to stand on its own.

---

## 3. Results

### 3.1 The index as a selector [V, P]

| Legs | Contrast (top third − bottom third) | Result |
|---|---|---|
| Box-line 2+ strikeouts, cell forecast ≥ 90% (7,605 starts) | quick hook, residual | +0.43 (SE 0.53); by season −0.4, +1.9, −0.3 |
| Box-line 3+ strikeouts, forecast ≥ 90% (2,451) | quick hook | −1.83 (SE 1.05) |
| Box-line 12+ outs, forecast ≥ 90% (4,775) | quick hook | −0.10 (SE 0.80) |
| Box-line 12+ outs, forecast ≥ 90% (4,876) | long leash | +1.64 (SE 0.77, z 2.1) |
| Real YES floors 85c+, tight (2,274) | quick hook, hit − mid | +0.64 (SE 1.29) |
| Real YES floors 90c+, tight (1,309) | quick hook | −0.72 (SE 1.58) |
| Real YES floors 85c+, tight (2,284) | long leash | +1.39 (SE 1.51) |
| Real NO ceilings 90c+, tight (5,241) | long-leash flag, hit − ask | +0.20 (SE 1.07) **[P]** |

The one cell with a plausible sign is the long leash on outs floors (z 2.1 among 190 looks). It is logged, not used.

### 3.2 Strikeout and outs floors by starter class, box lines 2024–2026 [V]

Hit rate, with starts in brackets. Rates are stable by season; the three seasons are in `q01_summary.txt`.

| Class | 2+ K | 3+ K | 4+ K | 12+ outs | 15+ outs |
|---|---|---|---|---|---|
| `EST` `K_HI` (994) | **98.7%** | **94.8%** | 89.1% | 93.4% | 84.6% |
| `EST` `K_MID` (2,044) | 96.2% | 89.8% | 78.6% | 93.0% | 80.8% |
| `EST` `K_LO` (1,698) | 94.1% | 84.1% | 68.6% | 93.0% | 77.7% |
| `MID` `K_HI` (591) | 98.1% | 92.9% | 84.9% | 93.9% | 80.5% |
| `MID` `K_MID` (2,033) | 94.8% | 87.2% | 74.3% | 89.4% | 72.9% |
| `MID` `K_LO` (3,895) | 91.1% | 77.3% | 60.5% | 88.3% | 70.4% |
| `SHORT` (1,773) | 85–90% | 70–82% | 53–73% | 72–78% | 55–59% |
| `NEW` (1,364) | 75–89% | 59–79% | 45–64% | 59–71% | 40–54% |
| All starts (14,392) | 91.6% | 81.1% | 67.3% | 86.3% | 70.0% |

Walk-forward check of the cell forecast (predict season T from earlier seasons):

| Event | Forecast band | Starts | Hit | Forecast | Gap (SE) | Brier |
|---|---|---:|---|---|---|---|
| 2+ K | ≥ 90% | 11,460 | 94.13% | 94.04% | +0.09 (0.23) | 0.0546 |
| 2+ K | 85–90% | 2,427 | 83.02% | 86.68% | −3.66 (0.76) | 0.1424 |
| 3+ K | ≥ 90% | 3,629 | 91.65% | 92.56% | −0.91 (0.47) | 0.0762 |
| 3+ K | 85–90% | 2,648 | 86.29% | 87.28% | −0.99 (0.68) | 0.1182 |
| 4+ K | 85–90% | 1,409 | 87.51% | 87.50% | +0.01 (0.90) | 0.1088 |
| 12+ outs | ≥ 90% | 7,184 | 92.05% | 91.94% | +0.12 (0.33) | 0.0731 |
| 12+ outs | 85–90% | 4,071 | 88.63% | 86.82% | +1.80 (0.51) | 0.1012 |

Whole-sample Brier, cell forecast against the season base rate: 2+ K 0.0743 against 0.0771; 3+ K 0.1460 against 0.1534; 12+ outs 0.1110 against 0.1183.

Reading:
- A 90%+ strikeout floor exists without a price: 2+ for any `EST` or `MID` starter, 3+ only for `K_HI`.
- No class reaches 90% on 4+ strikeouts or 85% on 15+ outs. Those are not floors.
- The 85–90% band of 2+ strikeouts is where the forecast fails (−3.7 points): it is mostly `SHORT` and `NEW` starters.

### 3.3 Real Kalshi strikeout floors, 2026 [V]

YES legs, tight quotes, last quote before first pitch.

| Ask band | Legs | Hit | Ask | Mid | Hit − ask (SE) | Brier of mid |
|---|---:|---|---|---|---|---|
| 85–90c | 1,441 | 84.80% | 87.10c | 86.18c | −2.30 (1.03) | 0.1287 |
| 90–93c | 1,065 | 91.27% | 91.02c | 90.06c | +0.24 (0.91) | 0.0796 |
| 93–96c | 759 | 92.49% | 93.81c | 92.62c | −1.31 (0.97) | 0.0696 |
| 96c+ | 134 | 95.52% | 96.31c | 94.73c | −0.79 (1.66) | 0.0427 |

By rung inside 90–93c: 2+ hit 92.55% (+1.48 against the ask, SE 1.25; 443 legs), 3+ 91.74% (+0.75; 436), 4+ and higher 87.79% (−3.15, SE 2.56; 172).

By starter class at 85c+, hit − mid: `EST` −1.11 (SE 1.09; 1,325), `MID` +0.20 (0.81; 1,617), `SHORT` +2.59 (1.58; 364), `NEW` −5.10 (4.14; 93). The market already prices the class: an established starter is not a better buy at the same price. Only `NEW` shows a shortfall, on 93 legs.

**Rule sets on chronological halves** (mid-based, 2+ or 3+ strikeouts unless stated):

| Set | Legs | Hit | Ask | Mid | Hit − ask (SE) | Brier of mid | First half | Second half |
|---|---:|---|---|---|---|---|---|---|
| S0: mid ≥ 90c | 1,298 | 92.91% | 93.15c | 92.07c | −0.23 (0.66) | 0.0660 | 93.70% | 92.30% |
| S1: S0, not `NEW` | 1,261 | 93.10% | 93.16c | 92.09c | −0.06 (0.66) | 0.0644 | 93.69% | 92.63% |
| **S2: S1, not a short-start team** | 1,020 | **93.92%** | 93.17c | 92.10c | +0.75 (0.72) | 0.0576 | 93.79% | 94.02% |
| S2x: the legs S2 removes | 278 | 89.21% | 93.07c | 91.97c | −3.86 (1.88) | 0.0969 | 93.33% | 86.08% |
| S3: S2 at 2+ only | 538 | 94.80% | 93.25c | 92.15c | +1.55 (0.94) | 0.0502 | 95.20% | 94.50% |
| S4: S2 at mid ≥ 93c | 316 | 93.99% | 95.12c | 93.87c | −1.13 (1.33) | 0.0562 | 95.48% | 92.55% |
| S5: S2 filters at mid 85–90c | 867 | 88.35% | 88.56c | 87.56c | −0.21 (1.09) | 0.1028 | 90.13% | 86.93% |
| S6: 4+ and higher, mid ≥ 90c | 215 | 92.09% | 92.95c | 91.96c | −0.86 (1.88) | 0.0728 | 93.06% | 91.61% |
| S7: ask ≥ 96c, any rung | 134 | 95.52% | 96.31c | 94.73c | −0.79 (1.66) | 0.0427 | 97.30% | 93.33% |

Reading:
- The mid is close to the leg probability (S0: +0.84 against the mid, SE 0.66). No set beats its ask by a margin that survives 190 looks.
- S2 is the working candidate: 93.9% in both halves. Its edge over S0 is the S2x veto, and S2x shows nothing in the first half (93.3%, 120 legs) and −6.9 points in the second (158 legs). See 3.4.
- Paying up does not buy more: S2 legs at mid ≥ 93c hit 94.0%, the same as S2 legs at 90–93c (93.9% **[D]**).

**NO ceilings**, tight, by ask band: 85–90c −0.75 against the ask (SE 0.73; 2,134 legs); 90–93c −2.17 (0.81; 1,613); 93–96c −1.10 (0.52; 2,141); 96c+ **−2.62 (0.64; 1,487)**, hit 94.35% against 96.97c. Against the mid the 96c+ band is still −1.47 (SE 0.64).

### 3.4 Short-start teams: the one veto lead [V, P]

CLA-258 found it on 2026 Kalshi floors (slope z −3.2). New here: three seasons of box lines against a forecast that does not know the team.

| Legs | Flagged − unflagged (SE) | z | 2024, 2025, 2026 |
|---|---|---|---|
| Box 2+ K, forecast ≥ 90% (2,127 flagged) | −1.90 (0.66) | −2.9 | −1.2, −1.5, −3.1 |
| Box 2+ K, forecast 85–90% (743) | −7.33 (1.81) | −4.1 | −3.2, −3.8, −14.1 |
| Box 3+ K, forecast ≥ 90% (523) | −2.81 (1.48) | −1.9 | −1.7, −2.6, −4.3 |
| Box 12+ outs, forecast ≥ 90% (1,078) | −3.08 (1.03) | −3.0 | −3.0, −2.9, −3.3 |
| Real floors 85c+, hit − mid (618) | −2.88 (1.55) | −1.9 | first half −1.63, second half −3.67 |
| Real floors 90c+ (363) | −1.94 (1.75) | −1.1 | |

The sign is the same in every season and every cell. Against the market it is still one season and under z 2. Status: shadow veto, forward gate in section 10. It is an opener and early-exit measure, not a third-pass one.

### 3.5 Capped safest rung: tighter rung or another pitcher [V]

For each pitcher-game whose safest tight YES rung (2+ or 3+) had an ask of 90c or more, on a date with at least one other such pitcher (1,477 pitcher-games, 161 dates, 10.7 alternatives on average):

| Choice | Hit | Mid | Ask |
|---|---|---|---|
| Safest rung (the capped leg) | 92.42% | | 92.51c |
| Next rung up, same pitcher | 81.04% | 80.41c | 81.29c |
| Safest rung of another pitcher, same date | 92.29% | 91.43c | 92.49c |

Switching beats tightening by **11.25 points of hit rate (SE 0.93)**. Both choices are fairly priced, so this is a hit-probability rule, not a value rule. It is the standing order, measured on MLB.

### 3.6 Dependence between legs [V]

Box lines, 2023–2026 (9,587 games). Phi is the correlation of two hit indicators.

| Pair | Phi (SE) | Conditional rates |
|---|---|---|
| Opposing starters, both 2+ K | 0.006 (0.010) | 90.7% if the other hit, 90.0% if not |
| Opposing starters, both 3+ K | 0.014 (0.010) | 79.5% / 77.9% |
| Opposing starters, both 12+ outs | 0.044 (0.010) | 85.3% / 80.5% |
| Opposing starters, both under 18 batters | 0.035 (0.012) | 15.6% / 11.8% |
| Same pitcher, 3+ K and 12+ outs | 0.399 (0.009) | 12+ outs 92.6% if 3+ K hit, 57.0% if not |
| Same pitcher, 2+ K and 12+ outs | 0.372 (0.010) | 89.8% / 43.1% |
| Same pitcher, 3+ K and 15+ outs | 0.339 (0.007) | 77.5% / 37.8% |
| 3+ K floor and his team winning | 0.115 (0.007) | win 52.8% / 38.0% |
| 15+ outs floor and his team winning | 0.221 (0.007) | 57.2% / 33.1% |
| 3+ K floor and same-game total under 13 (NO Over 12.5) | 0.092 (0.008) | 80.8% / 71.2% (base 79.0%) |
| 3+ K floor and total under 15 | 0.087 (0.008) | 89.6% / 82.5% |
| 15+ outs floor and total under 13 | 0.205 (0.007) | 84.5% / 66.2% |
| 3+ K floor and total of 5 or more (NO Under 4.5) | −0.063 (0.006) | 84.4% / 90.0% |
| 3+ K floor and his team not losing by 5+ | 0.127 (0.008) | 87.9% / 76.6% |

Across games on one date: the variance of standardised date totals is 1.003 for 2+ and 3+ strikeouts (714 dates; 1.0 means independent) and 1.130 for 15+ outs.

Real 2026 floors (one leg per pitcher-game, 85c+, 2+ or 3+; 2,509 legs):

| Test | Result |
|---|---|
| Same-game opposing pairs (765) | joint hit 82.4%, product of mids 80.7%, phi −0.008 (SE 0.033) |
| All same-date pairs (20,128) | joint hit 80.74%, product of mids 80.62% |
| Sampled tickets, different games: 2 / 4 / 6 / 8 legs | all-hit 80.2% / 64.7% / 51.7% / 43.9%; product of mids 80.2% / 64.7% / 52.1% / 42.0%; product of asks 82.2% / 67.9% / 55.9% / 46.1% |
| The same under S2: 2 / 3 / 4 / 6 legs | all-hit 88.9% / 82.1% / 75.5% / 66.1%; product of mids 84.7% / 78.0% / 71.9% / 61.2%; product of asks 86.7% / 80.8% / 75.3% / 65.5% |

Reading: multiply mids across different pitchers, in the same game or not. Do not multiply a pitcher's two legs, and do not treat a same-game total, spread or moneyline as independent of his floor. The S2 ticket rates sit above the product of mids because S2 legs beat their mid in this sample; do not bank that (section 3.3).

### 3.7 Game tails and the two teams' hook ranks [V]

Top third minus bottom third of each game feature, 2024–2026, cut points from earlier seasons. Base rates over 9,587 games: 11+ runs 33.2%, 13+ 21.0%, 15+ 11.7%, 4 or fewer 14.6%, margin 5+ 28.4%, margin 7+ 13.8%.

| Feature | 13+ runs | 15+ runs | Margin 5+ | 13+ inside thirds of starter form |
|---|---|---|---|---|
| Mean quick-hook rank of the two teams | −2.36 (SE 1.17, z −2.0) | −1.75 (z −1.9) | −0.87 (z −0.6) | −1.93 (SE 1.15, z −1.7) |
| Mean long-leash rank | +1.29 (z 1.1) | +0.62 (z 0.7) | +1.02 (z 0.8) | not run |
| Sum of `u_short10` | +2.74 (SE 1.14, z 2.4) | +1.84 (z 2.0) | −0.63 (z −0.5) | +2.30 (SE 1.10, z 2.1) |
| Starters' recent runs per batter (for scale) | +4.09 (z 3.6) | +3.54 (z 3.8) | +1.73 (z 1.3) | |

No hook feature clears z 2.5, and no closing total is in this pipeline, so none of this is tested against a price. No booster rule.

How tail overs happen (realised, for the post-mortem): a starter knocked out with 3+ runs before the 22nd batter occurs in 28.4% of games; those games reach 13+ runs 38.6% of the time against 14.0% otherwise, and 15+ runs 24.0% against 6.9%. When both starters face 18+ batters and allow two runs or fewer (22.0% of games) the rates are 2.4% and 1.2%. Opener games are no different from the rest (19.2% against 21.1%).

### 3.8 Right tails [V]

Tight YES legs at 15c or less (6,782 legs, 3,995 pitcher-games): hit 9.07%, ask 9.13c, mid 8.25c. Fair at the ask.

| Split | Hit − ask (SE) |
|---|---|
| Long-leash third: bottom / middle / top | +0.05 (0.76) / +0.12 (0.74) / −0.34 (0.75) |
| Pitcher's mean pitches under 80 | +1.68 (1.27; 857 legs) |
| 80–89.9 | +0.03 (0.61; 3,404) |
| 90–97.9 | −0.34 (0.72; 2,201) |
| 98 or more | −4.51 (1.94; 194 legs, 108 pitcher-games) |
| `K_HI` / `K_MID` / `K_LO` | −0.44 / +0.67 / −0.47 |

A long leash does not flag a strikeout breakout. The 98-pitch cell points the other way on a small sample. No right-tail rule.

### 3.9 Main-line picks: a Dabble-style check [V]

For each pitcher-game, the tight rung closest to 50c (4,393 pitcher-games): the favoured side hit **54.97%** (SE 0.73) against a mean favoured mid of 55.07c. "More" against the mid by quick-hook third: −1.75 (SE 1.22), +1.35, −0.06; by long-leash third: +0.34, −1.08, +0.26.

Favoured side across the whole ladder is calibrated to the mid within 0.7 points in every band below 90c (bands 50–60c to 80–90c, 2,100–4,000 legs each). At mid 90c+ the YES side hit 92.80% (mid 92.06c; 1,513 legs) and the NO side 92.48% (mid 93.55c; 4,708 legs).

### 3.10 How strikeout floors lose [V, P]

Lost 3+ strikeout floors for `EST` starters with `K_HI` or `K_MID` (3,038 starts, 261 losses):

| How the start ended | Starts | Floor lost | Share of losses |
|---|---:|---|---|
| Opener | 25 | 68.0% | 6.5% |
| Early, 3+ runs | 69 | 44.9% | 11.9% |
| Early, ≤ 2 runs | 58 | 24.1% | 5.4% |
| Third-pass knock-out | 233 | 20.2% | 18.0% |
| **Third-pass quick hook** | 246 | **6.9%** | 6.5% |
| Pitch-count exit | 60 | 5.0% | 1.1% |
| Normal (22–24 batters) | 1,186 | 6.9% | 31.4% |
| Long leash (25+) | 1,161 | 4.3% | 19.2% |

A quick hook costs a floor no more often than a normal outing. Knock-outs and openers are 11% of these starts and 36% of the losses. This matches CLA-258 on real legs **[P]**.

---

## 4. Rule set `cla353.rules.v1`

Status key: **SO** = already a standing order or placer check; **LOG** = proposed, log-only until Blaine approves; **TAG** = annotation that never changes a ticket.

Standing orders come first and are unchanged: Protected Picks on every Kalshi parlay, `*PROT` on every YES player prop, no player NO ceiling traps, no NCAAB legs on live tickets, Dabble at exactly 16 legs, dollars not units, stake as Blaine requests.

### 4.1 Inclusion (Kalshi protected combos, all four ladders)

| ID | Rule | Status | Basis |
|---|---|---|---|
| **I1** | A YES pitcher leg must be on a Protected series whose rules say "designated as protected". If Kalshi lists no Protected MLB strikeout series, no MLB pitcher YES leg goes on a ticket | SO | `fast_parlay_placer.py:364-367` |
| **I2** | Stat and rung: strikeouts only. 2+ for class `EST` or `MID`; 3+ only for `K_HI`. Never 4+ or an outs rung as an anchor | LOG | 3.2: 98.7% / 96.2% / 94.8% cells; 4+ tops out at 89.1%, 15+ outs at 84.6% |
| **I3** | Leg probability `p_leg = min(mid, class-cell rate)`. Include only if `p_leg` ≥ the ticket's floor (90% default; 85% only if Blaine sets it) and the quote is under 5c wide | LOG | 3.3: mid within 0.8 points of the hit rate; cell forecast calibrated at 90%+ |
| **I4** | Until 300 Protected MLB strikeout legs are graded, a live leg also needs an ask of 96c or more (the cross-sport Protected rule). After that, re-read the 90–96c band | LOG | Protected legs under 96c under-hit in other sports **[P, CLA-276/296]**; MLB plain legs at 96c+ hit 95.5% (134 legs) |
| **I5** | The pitcher is the confirmed starter with lineups posted; not announced as an opener or bulk pitcher | LOG | Openers lost 60% of floors **[P]**; 68% in 3.10 |
| **I6** | Quote read no more than 30 minutes before first pitch | LOG | The tested quotes are a median 15 minutes before **[P]** |

### 4.2 Vetoes

| ID | Rule | Status | Basis |
|---|---|---|---|
| **V1** | Class `NEW` (fewer than five earlier starts, or no leash bucket): no floor | LOG | Box: 75–89% on 2+; real legs −5.1 (SE 4.1) on 93 |
| **V2** | Class `SHORT` (mean pitches under 80): no floor from the class table; allowed only if the mid alone clears I3 and I4 | LOG | Box 85–90% on 2+; real legs were fairly priced (+2.6, SE 1.6) |
| **V3** | Short-start team (top six of 30 by `u_short10` as of the slate): shadow veto on every YES pitcher floor | LOG | 3.4; forward gate in section 10 |
| **V4** | NO strikeout ceilings: never | SO | `fast_parlay_placer.py:368-370`; 96c+ band −2.6 (SE 0.6) |
| **V5** | Quick-hook and long-leash flags are never a veto or a boost | TAG | 3.1 |

### 4.3 Exposure caps (dollars)

| ID | Rule | Status | Basis |
|---|---|---|---|
| **X1** | One leg per pitcher-game per ticket | LOG | Same-pitcher phi 0.34–0.40 |
| **X2** | At most three MLB pitcher floors per ticket, and no more than one third of the ticket's legs | LOG [A] | Three S2 floors all hit 82%; each floor adds about 7% of payout for about 6–7% of hit chance |
| **X3** | One pitcher carries at most 25% of the slate's Kalshi dollars; one game at most 35% | LOG [A] | A floor fails about 1 time in 15; every ticket on it fails together |
| **X4** | If the safest rung is at its X3 cap, take the safest rung of a different pitcher. Never the next rung up on the same pitcher | SO | 3.5: +11.3 points |
| **X5** | Fewer than three eligible pitchers on the slate: one MLB floor per ticket at most. None eligible: none | LOG | S2 had a median of 5 pitcher-games a date (IQR 3–8), none on 17 of 184 dates, fewer than 4 games on 64 |
| **X6** | No single team supplies more than two floors a week to the same ticket family | LOG [A] | Concentration is low unprompted: the top five teams supplied 25% of S2 legs, the top ten pitchers 13% of 180 |

In dollars, on a slate of 24 tickets at $2.50 ($60 staked): one pitcher on at most 6 tickets ($15), one game on at most 8 ($21). The percentages are proposals; the stake is whatever Blaine asks for.

### 4.4 Independence

| ID | Rule | Status | Basis |
|---|---|---|---|
| **D1** | Strikeout floors on different pitchers multiply, in the same game or across games | LOG | phi 0.01; real pairs −0.01 |
| **D2** | A pitcher's floor and his team's moneyline are one block: price them with the conditional rates in 3.6, count them as one independent leg | LOG | phi 0.12–0.22 |
| **D3** | A tail-total or spread booster counts as independent only if no pitcher leg on the ticket is in that game | LOG | phi 0.09–0.22 with NO Over tails |
| **D4** | Never pair a pitcher floor with a same-game NO Under tail | LOG | phi −0.06 to −0.15 |
| **D5** | Ticket hit chance uses the product of mids, not asks | LOG | 3.6: asks overstate a 6-leg block by 3.8 points |

### 4.5 Boosters and right tails

| ID | Rule | Status | Basis |
|---|---|---|---|
| **B1** | Hook ranks do not select or veto an MLB tail-total or spread booster | TAG | 3.7: z −1.7 after control |
| **B2** | Log the sum of the two teams' `u_short10` beside every MLB NO Over tail | TAG | +2.3 points on 13+ runs, z 2.1 |
| **B3** | No right-tail strikeout leg is selected on leash or hook features | TAG | 3.8 |

`research/live_snipe/tail_total_boosters.py` has no MLB branch **[P]**. The placer already knows the MLB game series (`fast_parlay_placer.py:62-75`). MLB tail-total selection stays with the parity model of CLA-121 **[P]**.

### 4.6 Dabble 16-leg slips

| ID | Rule | Status | Basis |
|---|---|---|---|
| **DB1** | The slip stays at exactly 16 legs | SO | |
| **DB2** | An MLB pitcher leg enters only if the matching Kalshi mid, or the class cell when no market is listed, is 90% or more. A main-line more/less pick does not qualify | LOG | 3.9: main line 55%; 16 legs at 55% all hit 0.007% of the time **[D]** |
| **DB3** | At most two MLB pitcher legs per slip, on different pitchers, never two stats on one pitcher | LOG [A] | X1, D1 |
| **DB4** | Hook thirds are logged beside each pitcher leg and change no ranking | TAG | 3.9 |

No MLB leg is in `research/dabble16_daily/` (its files end in November) and I could not confirm which pitcher lines Dabble offers. If Dabble lists only main lines, DB2 means zero MLB pitcher legs.

For scale **[D]**: 16 legs at 93% all hit 31% of the time; at 90%, 19%; at 85%, 7%. Swapping one 93% leg for a 55% main-line pick cuts the slip's chance by 41%.

---

## 5. Worked examples

Names and prices are made up; rates come from section 3.

**A. Two floors on a 100x ticket, $2.50 stake.** Slate has six eligible pitchers. Pitcher P1: `EST`, `K_HI`, Protected 2+ at 96/97c (mid 96.5c). Cell rate 98.7%, so `p_leg` = min(0.965, 0.987) = 0.965. Pitcher P2 in another game: `MID`, `K_HI`, 2+ at 93/94c: I4 fails on the ask until the Protected band is validated; replace with P3 at 96c+ or run the ticket with one MLB floor. With P1 and P3 both at `p_leg` 0.965: block chance 0.931 (D1), block multiplier at the ask 1 / (0.97 × 0.97) = 1.063. The two legs supply 6% of the 100x; the other 94x comes from the rest of the ticket. A $2.50 ticket pays $250 at 100x.

**B. Capped rung.** P1's 2+ leg is already on 6 of 24 tickets ($15 of $60, the X3 cap). His 3+ leg shows 90/91c. X4: do not take it (same-pitcher next rung hit 81% against 92% for another pitcher's safest rung). Take P4's 2+ leg in a different game if it passes I1–I6. If no other pitcher passes, the ticket goes without a second MLB floor.

**C. Same-game stack caught by the lint.** A draft has P1 2+ strikeouts, P1's team moneyline YES, and NO Over 12.5 in P1's game. D2 and D3 fire: three legs, one independent block. Joint chance, not the product: P(win | floor hit) is 51–53% against a 50% base, P(total under 13 | floor hit) 80–81% against 79%. The block is allowed but counts once toward the ticket's independent-leg count, and its dollars count toward the 35% game cap.

**D. Short-start team.** P5 pitches for a team ranked 3rd of 30 by `u_short10`. His 2+ leg shows a 93c mid. V3 writes `shadow_veto = true`, `veto_reasons = ["short_start_team"]`. Log-only today: the leg is not removed, the tag goes in the receipt, and the forward record in section 10 decides whether the veto becomes real.

**E. Dabble.** Dabble lists P1 "more than 6.5 strikeouts". The Kalshi 7+ rung mids at 48c. DB2: not eligible. If Dabble lists "2+ strikeouts" for P1 and the Kalshi mid is 96c, it is eligible as one of at most two MLB pitcher legs; the slip is still 16 legs.

**F. Post-mortem.** P1's 2+ floor loses: he faced 14 batters and allowed 5 runs. `exit_class = early_ko`. The same game ends 9–6, so a NO Over 12.5 on it loses too: `tail_loss_tag = starter_knockout`. Neither loss is a quick hook; the index is logged and not blamed.

---

## 6. Multiplier efficiency [D]

- A floor at a 93c ask multiplies the payout by 1.075 and the true hit chance by about 0.93. From floors alone 100x would need 63 legs, so pitcher floors are anchors and the boosters carry the multiple.
- Half-spread cost: these legs ask 1.0–1.1c above the mid. Paying the ask on k floors overstates the ticket's chance by the factor (ask/mid)^k: 2.3% for two legs, 4.6% for four, 7.0% for six.
- Hit chance of a block of S0-style floors at the mid: 0.92^2 = 85%, 0.92^3 = 78%, 0.92^4 = 72%. Three is the cap in X2: a fourth floor takes the block to 72% for 7% more payout. The cap is a judgment call **[A]**.
- The trade is the same on every ladder: about 7% of the ticket's chance for about 7% more payout, slightly negative at the ask. On 500x and 1000x tickets, where leg slots are scarce, use at most two **[A]** and put vetted boosters in other games (D3).

---

## 7. Pre-bet audit and post-mortem

**Pre-bet, one line per MLB pitcher leg:**

1. Series is Protected and the rules text matches (I1). Side is YES (V4).
2. Stat is strikeouts; rung is 2+, or 3+ with `K_HI` (I2).
3. Class, strikeout band, `p_leg`, mid, ask, width, quote age (I3, I4, I6).
4. Confirmed starter, no opener note (I5). Class not `NEW` (V1).
5. Shadow tags: short-start team, quick-hook third, long-leash third (V3, V5).
6. Ticket level: one leg per pitcher-game (X1), floor count (X2), same-game blocks (D2–D4).
7. Slate level: dollars per pitcher and per game against X3; any pitcher at the cap is marked "switch pitcher" (X4).

**Post-mortem, per settled pitcher leg:** `exit_class` from the box line (the eight labels of CLA-258 section 4.1), strikeouts and batters faced, and for a lost game tail `tail_loss_tag` = `starter_knockout` when either starter left before the 22nd batter with 3+ runs. Monthly table: losses by `exit_class`, hit rate against mid by class and by each shadow tag.

---

## 8. Prototype and pseudocode

`CLA-353_scripts/cla353_lint.py` implements the rules as pure functions over leg dictionaries (`classify`, `leg_check`, `ticket_lint`, `slate_caps`). It reads no file and calls no API. Its self-test was executed in this session: 22 assertions passed, covering each inclusion rule, the shadow-only veto, the one-leg-per-pitcher and floor-count checks, the same-game blocks and the 25% dollar cap on a $60 slate. The file returns rule IDs; the sketch below spells them out. Core logic:

```python
def classify(n_starts, mean_pit_l10, k_per_bf_l10):
    if n_starts < 5 or mean_pit_l10 is None: cls = "NEW"
    elif mean_pit_l10 < 80:                   cls = "SHORT"
    elif mean_pit_l10 < 90 or n_starts < 10:  cls = "MID"
    else:                                     cls = "EST"
    kq = "K_HI" if k_per_bf_l10 >= 0.27 else "K_MID" if k_per_bf_l10 >= 0.22 else "K_LO"
    return cls, kq

CELL = {("EST","K_HI",2): .987, ("EST","K_MID",2): .962, ("EST","K_LO",2): .941,
        ("MID","K_HI",2): .981, ("MID","K_MID",2): .948, ("MID","K_LO",2): .911,
        ("EST","K_HI",3): .948, ("MID","K_HI",3): .929}          # section 3.2

def leg_check(leg, floor=0.90, prot_validated=False):
    why, tags = [], []
    if leg["side"] != "yes":                 why.append("V4 player NO not allowed")
    if "PROT" not in leg["series"]:          why.append("I1 not a Protected series")
    if leg["stat"] != "k" or leg["rung"] > 3: why.append("I2 stat/rung")
    cls, kq = classify(leg["n_starts"], leg["mean_pit_l10"], leg["k_per_bf_l10"])
    cell = CELL.get((cls, kq, leg["rung"]))
    if cls == "NEW":                         why.append("V1 new starter")
    if cell is None and cls != "SHORT":      why.append("I2 class does not support this rung")
    mid = (leg["bid"] + leg["ask"]) / 2
    p_leg = min(mid, cell) if cell else mid
    if leg["ask"] - leg["bid"] >= 0.05:      why.append("I3 quote 5c or wider")
    if p_leg < floor:                        why.append("I3 below floor")
    if not prot_validated and leg["ask"] < 0.96: why.append("I4 Protected ask under 96c")
    if not leg["confirmed_starter"] or leg["opener_note"]: why.append("I5 starter not confirmed")
    if leg["short_rank"] <= 6:               tags.append("V3 short_start_team (shadow)")
    tags.append("qh_third=%d long_third=%d" % (leg["qh_third"], leg["long_third"]))
    return dict(ok=not why, why=why, tags=tags, p_leg=p_leg, cls=cls, kq=kq)

def ticket_lint(legs):
    # X1 one leg per pitcher-game; X2 at most 3 floors and one third of legs;
    # D2-D4 same-game blocks; D5 product of mids over independent blocks
    ...
def slate_caps(tickets, stake):
    # X3 dollars per pitcher (25%) and per game (35%); X4 emits "switch pitcher"
    ...
```

Daily flow: after the last game of day D−1, update the CLA-258 state (`qh3_index.py`) and the class inputs; before first pitch on day D, build one shadow row per probable starter, annotate each listed leg with `leg_check`, lint each draft ticket, then check slate caps. Nothing in the flow places or removes a leg.

---

## 9. Shadow output schema `cla353.mlb04.leg_rules.v1`

One JSON line per leg, written beside the CLA-258 shadow row and joined to it on `game_pk` + `pitcher_id`.

| Field | Type | Meaning |
|---|---|---|
| `schema`, `sport`, `slate_date`, `built_at_utc` | string | `cla353.mlb04.leg_rules.v1`, `MLB` |
| `leg_key`, `ticker`, `series`, `side`, `stat`, `rung` | | As in the CLA-258 leg annotation |
| `game_pk`, `pitcher_id`, `team_id`, `player_norm` | | Keys |
| `asof` | string | Always `prior_dates_only`; `state_through` must be before `slate_date` |
| `n_starts`, `mean_pit_l10`, `k_per_bf_l10` | number | Class inputs |
| `cls`, `kq`, `cell_rate` | string, string, number or null | Class, strikeout band, section 3.2 rate |
| `bid`, `ask`, `mid`, `width`, `quote_age_min` | number | Quote on the side bought |
| `p_leg` | number | min(mid, cell rate) |
| `prot_required`, `prot_series`, `prot_rule_text_ok` | bool | I1 |
| `rule_fail` | array | IDs that failed: `I1`…`I6`, `V1`, `V2`, `V4` |
| `shadow_tags` | array | `short_start_team`, `qh_third_0/1/2`, `long_third_0/1/2` |
| `shadow_veto`, `veto_reasons` | bool, array | V3 only, for now |
| `replacement_rule` | string | Always `different_pitcher_safest_rung` |
| `ticket_ids`, `dollars_on_leg`, `pitcher_share`, `game_share` | array, number | Filled at slate level for X3 |
| `block_id`, `block_kind` | string | Same-game block for D2–D4: `solo`, `floor_ml`, `floor_total`, `floor_spread` |
| `action` | string | Always `none_shadow_only` |
| `result` | object or null | After the game: `hit`, `k`, `bf`, `runs`, `exit_class`, `tail_loss_tag` |

A ticket row (`cla353.mlb04.ticket_lint.v1`) carries `ticket_id`, `ladder`, `stake_dollars`, `n_legs`, `n_mlb_floors`, `independent_blocks`, `p_ticket_mid`, `p_ticket_ask`, `lint_fail` (X1, X2, D2–D4) and `action = none_shadow_only`.

---

## 10. Promotion criteria

Nothing is promoted by this brief. All results from the 2027 season are the untouched forward set. The standing bar applies: forward t-stat of 3.0 or more, every tested version counted, Blaine's yes before any live use.

| Rule | Forward test (2027, Protected series, tight quotes) | Pass |
|---|---|---|
| I2–I3 floors | Hit rate and calibration of legs passing I1–I6 | ≥ 300 legs on ≥ 60 dates; hit within 1.0 point of `p_leg`; Brier no worse than the mid's; same in each half-season |
| I4 Protected band | Hit − ask for Protected floors at 90–96c against 96c+ | Lift I4 only if the 90–96c band is within 1.5 points of its ask on ≥ 300 legs |
| V1 new starter | Flagged − unflagged hit − mid | ≤ −3.0 points, z ≤ −2.0 on ≥ 150 flagged legs; pooled 2026–2027 z ≤ −3.0 |
| V3 short-start team | CLA-258's frozen gates F1–F4, unchanged (top six of 30; slope ≤ −0.06 per SD, z ≤ −2.0 on 2027; pooled z ≤ −3.5; placebo on NO legs) | As frozen there. Checks 2027-07-15 and 2027-10-05; fail at the second check retires it |
| X4 switch pitcher | Replay as in 3.5 | Already a standing order; re-measure only |
| D1–D4 | Phi on Protected legs and real same-game blocks | Keep if |phi| for different pitchers stays under 0.05 and the same-game signs repeat |
| DB2 | Graded Dabble MLB pitcher legs, if any are offered | ≥ 100 legs; hit ≥ 90% |
| V5, B1–B3 | None | Tags only; retire the tags if unused by 2027-10-05 |

Rollback: any promoted veto is dropped if its flagged − unflagged contrast has the wrong sign over a full half-season.

---

## 11. Limits and what was not verified

- **Protected MLB series.** Every real leg here is on the plain `KXMLBKS` series. I found no `KXMLB…PROT` series in the code I read and could not query the exchange. Other sports show a Protected ask premium and under-hitting below 96c **[P]**; MLB may differ.
- **One season of prices.** All real-leg results are 2026. The S2 veto was shaped by a lead found on that season; its two halves disagree on the veto's size.
- **About 190 looks.** Only two results clear z 3.65 on their own: the box-line short-start contrast in the 85–90% band (z −4.1) and switch against tighten (z 12). Read the rest as descriptive.
- **Manager identity.** No manager table is on disk; "manager" is the team throughout **[P]**.
- **Box-line classes use the box-score file's history.** A veteran's first four starts in the file (early 2023) are `NEW`. From 2024 on, `NEW` means a genuinely new or returning starter.
- **Short-start flag definition.** I ranked teams within each date's starters; the frozen forward flag ranks all 30 teams. The two should agree closely; I did not measure the overlap.
- **Game tails have no price.** Totals were tested against base rates and a starter-form control, not against a closing total.
- **Contrast standard errors** for two-group comparisons are linearised with date clusters; the two-third contrasts in `q01` add group variances and ignore same-date covariance.
- **Dabble.** No MLB Dabble leg is on disk. DB2 rests on Kalshi mids as a proxy.
- **Caps X2, X3, X6** are proposed defaults, not fitted.
- **Not tested:** weather, doubleheaders, pitch-level state at the 18th batter, sportsbook pitcher props, Kalshi outs ladders.

---

## 12. Files and code references

| Item | Where |
|---|---|
| This brief's scripts and outputs | `research/claude_architect/reports/CLA-353_scripts/` (`q00_inspect.py`, `q01_leg_rules.py`, `q02_rule_checks.py`, `cla353_lint.py`, `out/q01_*.{txt,json}`, `out/q02_*.{txt,json}`) |
| Index, labels, state, shadow row | `CLA-258_scripts/qh3_index.py:39-93`, `:198-312`, `:434-585` **[P]** |
| YES player prop must be Protected | `research/live_snipe/fast_parlay_placer.py:364-367` |
| Player NO legs rejected | `research/live_snipe/fast_parlay_placer.py:368-370` |
| MLB game series known to the placer | `research/live_snipe/fast_parlay_placer.py:62-75` |
| MLB total and margin spreads in the pool builder | `research/live_snipe/prewarm_pool.py:863-864` |
| Catalog row MLB-04 | `research/discovery/niche_micro_stats_catalog.md:100` |

Line numbers in production files are as read at about 6:45 PM PT on 2026-12-27; other agents edit those files during the day.
