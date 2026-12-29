# CLA-117: Cleaning the Glass garbage-time filters for NBA minutes and stat floors

Claude Architect (Worker 5) · 2026-12-26 PT · research, specification and prototype only. No production code, database, daemon, bet, RFQ or git state was touched.

**Evidence labels.** **[V]** computed in this session from repo files. **[R]** reported by another repo document, not re-run. **[U]** from memory, not verified (web access is withheld in this runner). **[H]** design proposal or hypothesis.

## Executive summary

**Verdict: garbage-time-filtered data does not improve pre-game estimates of minutes floors, blowout benching or protected stat floors. Do not change any served probability. Ship the reconstruction as a shadow logger and use it in the live engine, where it does have a concrete use.**

1. **The feed cannot be backtested as delivered.** The Cleaning the Glass (CtG) folder is one snapshot (2026-12-26) with no lineup table and no garbage-time column. Joining it to earlier games leaks results (§9.2). I rebuilt the same quantities from local play-by-play instead: on-floor stints for every player in 344 games of 2026-27, with CtG's garbage-time rule applied second by second. I call this the *twin*.
2. **The twin is accurate.** Reconstructed minutes are within one minute of the box score on 7,542 of 7,578 player-games (99.5%). Its on/off differential correlates 0.84 with the vendor's `Diff` column and its minutes 0.99 with vendor `MPG`, on 75% of the vendor's games.
3. **Garbage time is small and belongs to the bench.** 130 of 344 games (37.8%) enter garbage time; it averages 1.9 minutes per game (5.0 when it occurs). Starters spend 0.7% of their minutes in it, non-starters 9.2%.
4. **The filter therefore does not see starter benching.** A starter's non-garbage minutes average differs from his box average by 0.16 minutes. His average in games that never reached garbage time is 1.64 minutes higher. Benching happens before garbage time starts, by definition of the rule.
5. **The realised state matters a great deal.** High-minute starters fall below 80% of their baseline minutes in 4% of games without garbage time and 21% of games with it. Real Kalshi YES legs on a team that trailed when garbage time began hit 71.2% against an 82.7¢ ask (−$13.91 per $100 staked at the ask).
6. **None of it is predictable before tip from garbage-time history.** In chronological walk-forward tests, adding eight twin features to a baseline-plus-spread model changed Brier score by +0.0004 (SE 0.0008) for minutes shortfall, +0.0009 (SE 0.0005) for blowout benching and +0.0008 (SE 0.0004) for stat floors. Positive means worse. The closing spread added nothing either.
7. **Team garbage-time history does not predict tonight's garbage time** beyond the spread (Brier +0.0021, SE 0.0024), and a coach "pull ratio" does not predict starters' fourth-quarter minutes once the score after three quarters is known (squared error worse by 0.74, SE 0.24).
8. **One flag earns shadow status, not a veto.** YES legs on teams that trailed in garbage time in 25% or more of earlier games ran 4.4 points under ask (SE 1.3; 1,072 legs). The sign holds in both halves and all three stats, but the effect disappears under continuous controls and is 1.7 points on a larger model-priced panel. I read it as a weak-team effect, not a garbage-time effect.
9. **The live engine's garbage flag is late.** `research/live_snipe/live_state.py:105` needs a 20-point lead with six minutes or less left. At the moment true garbage time began, that rule was not yet met in 88 of 130 games (68%). A lineup-based flag is specified in §10.4.
10. **Deliverables:** feature definitions (§10.1), a minutes-floor lookup (§10.2), flag thresholds (§10.3), pseudocode and an unexecuted Python prototype (§10.5), a shadow-output schema (§10.6), promotion and kill criteria (§10.7) and eight tickets (§10.8).

---

## 1. Scope, data and limits

**Question.** Does garbage-time-filtered lineup and on/off data improve estimates of (a) minutes floors and (b) blowout benching risk for NBA protected floors (YES legs carrying *PROT)?

**Data read.**

| Source | Use |
|---|---|
| `data/_guardian_paid_feeds/cleaning_the_glass/2026-12-26/` (8 CSVs, 964 rows) | Vendor values for reconciliation only |
| `data/raw/nba_v2/summary/*.json` (344 games, 2026-10-20 to 2026-12-25) | Play-by-play with substitutions, box scores |
| `CLA-058_scripts/pg2.jsonl` (6,667 player-games) | As-of minutes baselines, schedule-based absences |
| `CLA-085_scripts/nba_feat.jsonl` | Closing spread and total per game |
| `CLA-102_scripts/nba_floor_oof.jsonl`, `std_yes_joined.jsonl`, `prot_yes_joined.jsonl` | Stat-floor panel with out-of-fold probabilities; real Kalshi YES legs |
| `CLA-058_scripts/fcj.jsonl` | Last pre-tip production minutes forecast and blowout probability |

**Method.** Everything is single-line `jq`; Python and DuckDB were refused in this runner, so no parquet was opened and the Python in §10.5 has not been executed. New extracts and the programs are in `research/claude_architect/reports/CLA-117_scripts/` (Appendix A). Every model was specified once, before its test results were seen; nothing was tuned on the test folds.

**Backtest discipline.** Every feature for a game uses only games that tipped earlier. Folds are chronological and expanding. Standard errors cluster on slate date.

**Limits that affect how far the results reach.**

- One season, 344 of 457 games (75%). Only 13 games fall between Nov 16 and Nov 30.
- The garbage-time rule is recalled, not looked up **[U]** (§3.1). The twin's 1.9 minutes per game agrees with the 1.4–2.0 that CLA-048 inferred from vendor minutes by a different route [R], which is indirect support.
- Minutes tests condition on the player appearing. A player who never takes the court is the Protected Picks clause's business, not this model's.
- Real-leg tests cover 15 slate dates for standard legs and 2 for *PROT legs. The *PROT rows are an anecdote.
- §7 tests 14 flags on three leg sets. One nominally significant result in that many is expected by chance.

---

## 2. What the feed holds for this question [V]

| Needed | In the capture? | Consequence |
|---|---|---|
| Lineup table (five-man units, minutes, net rating) | No | Lineups come from the twin only |
| Player on/off | Yes: `players_onoff_efficiency` (389 players; `Diff`, four factors on minus off) | One season-to-date number per player, as of Dec 26 |
| Garbage-time minutes or a filter flag | No column | Only inferable as box minutes minus vendor `MIN` |
| Per-game or dated values | No | Nothing can be joined to an earlier game without leaking |
| Team garbage-time tendency | No | Twin only |

The only vendor fields that bear on minutes are `MIN` and `MPG`. They are season totals on one date. A walk-forward test of vendor values needs dated captures, which start on 2026-12-27 at the earliest.

---

## 3. The play-by-play twin [V]

### 3.1 Rule applied

Garbage time, as recalled **[U]**: fourth quarter; margin at least 25 with 12–9 minutes left, 20 with 9–6 left, or 10 with under 6 left; and two or fewer of the game's ten starters on the floor, both teams combined. Once it starts it does not end. I reset it if the game reaches overtime.

"Score-eligible" below means the quarter-and-margin part alone, ignoring who is on the floor.

### 3.2 Lineup reconstruction

1. First period: the ten box-score starters.
2. Each substitution swaps the leaving player for the entering one.
3. At each later period start, the lineup is every player whose first appearance in that period is anything other than entering the game. If a team has fewer than five, fill from its lineup at the end of the previous period, using players with no event in the new period.
4. Time between consecutive events is credited to whoever is on the floor. Score changes are credited to on-floor players as plus-minus, outside garbage time only.
5. After each fourth-quarter event, garbage time starts if the score-eligible test passes and at most two starters are on the floor.

Technical fouls, ejections, timeouts and reviews are not used as evidence that a player is on the floor.

### 3.3 Validation

| Check | Result |
|---|---|
| Player-games with box minutes | 7,578 |
| Twin within 1 minute of box / within 2 | 7,542 (99.5%) / 7,557 |
| Off by more than 5 minutes | 5 |
| Mean difference; mean absolute difference | −0.008; 0.263 minutes (box minutes are whole numbers) |
| Team-games whose player seconds sum to 5 × game length (± 30 s) | 686 of 688 |
| Rows with zero box minutes but positive twin seconds | 27 |

### 3.4 Reconciliation with the vendor snapshot

Players matched by name and team with at least 10 local games (334). The vendor counts all 457 games; the twin has 344.

| Comparison | Value |
|---|---|
| Correlation, vendor `MPG` vs box minutes per game | 0.990 |
| Correlation, vendor `MPG` vs twin non-garbage minutes per game | 0.990 |
| Mean absolute gap to vendor `MPG`: box / twin per game played / twin per game with any non-garbage minute | 0.81 / 0.92 / **0.75** |
| Starters (start share ≥ 0.8, n = 125): box minus vendor | −0.05 minutes |
| Non-starters (start share < 0.5, n = 182): box minus vendor | +0.30 minutes |
| On/off: correlation of vendor `Diff` with twin on-minus-off per 48 minutes (235 players, 300+ on-floor minutes) | **0.84** |

The best-fitting convention divides by games in which the player had at least one non-garbage minute. That supports CLA-048's guess that CtG drops garbage-only appearances from its game count [R].

**Practical point:** the twin gives, for every earlier date, what the vendor gives for one date. For minutes and on/off, the vendor file adds a reconciliation target and nothing else.

---

## 4. Garbage time in 2026-27 [V]

### 4.1 How much and when

| Quantity | Value |
|---|---|
| Games with any score-eligible time | 241 of 344 (70%) |
| Games that enter garbage time | 130 of 344 (37.8%) |
| Garbage minutes per game: all games / games with any | 1.90 / 5.03 |
| Score-eligible minutes per game | 4.14 (garbage is 46% of it) |
| Lead when garbage time starts: minimum / quartiles / maximum | 11 / 18, 22, 28 / 47 |
| Delay from first score-eligible moment to garbage time: quartiles | 2.0 / 4.1 / 5.2 minutes (zero in 25 games) |
| Share of own minutes in garbage time: starters / non-starters | 0.7% / 9.2% |

### 4.2 By closing spread

272 games in which both teams had at least five earlier games.

| Closing spread (absolute) | Games | Enter garbage time | Garbage minutes per game | Favourite led when it began |
|---|---:|---:|---:|---:|
| 0–3 | 64 | 45% | 1.92 | 55% |
| 3.5–6 | 83 | 35% | 1.45 | 72% |
| 6.5–9 | 61 | 26% | 1.58 | 88% |
| 9.5–12 | 34 | 35% | 2.48 | 100% |
| 12.5+ | 30 | 50% | 3.25 | 100% |

The spread tells you which side leads a blowout. It says little about whether one happens: a pick-em game reached garbage time about as often as a 12-point spread in this sample.

### 4.3 What the realised state does to players

Core population: appeared, no missed game immediately before, same team, mean of previous 10 games (`b10`) at least 20 minutes; 3,067 player-games. "Short" means minutes below 80% of `b10`. "Half-mean floor" is points at or above half the player's previous-20 mean.

| Role | Game state | n | Minutes − `b10` | Short | 4th-quarter minutes | Points − mean | Half-mean floor hit |
|---|---|---:|---:|---:|---:|---:|---:|
| Starter, `b10` ≥ 28, starts ≥ 80% | Never score-eligible | 459 | +1.8 | 4.8% | 8.6 | +0.7 | 91.3% |
| | Eligible, no garbage time | 487 | +1.4 | 3.5% | 8.7 | +0.9 | 92.6% |
| | Garbage time, team led | 287 | −3.1 | **20.6%** | 4.6 | 0.0 | 89.5% |
| | Garbage time, team trailed | 266 | −2.9 | **21.4%** | 4.7 | **−3.0** | **82.3%** |
| Other starter (starts ≥ 50%) | Never eligible | 209 | +2.2 | 12.9% | 6.8 | +1.1 | 82.8% |
| | Eligible, no garbage time | 254 | +1.4 | 13.8% | 6.6 | +1.1 | 83.9% |
| | Garbage time, team led | 116 | −1.1 | 19.8% | 4.8 | +1.0 | 85.3% |
| | Garbage time, team trailed | 145 | −0.7 | 16.6% | 4.3 | −0.1 | 78.6% |
| Rotation (starts < 50%) | Never eligible | 265 | −0.5 | 28.3% | 5.9 | +0.2 | 74.7% |
| | Eligible, no garbage time | 267 | −0.1 | 27.0% | 5.8 | −0.4 | 72.7% |
| | Garbage time, team led | 169 | +0.1 | 21.3% | 6.0 | +1.5 | 85.8% |
| | Garbage time, team trailed | 143 | −0.8 | 23.8% | 4.9 | −0.7 | 75.5% |

- Starters lose three minutes on either side of a garbage-time game, but only the trailing side loses points (−3.0). This matches CLA-021 and CLA-048 [R] on a lineup-based definition.
- Score-eligible games that never reach garbage time look exactly like close games for starters. A score-only rule mislabels them.
- Rotation players do best when their team wins big.

---

## 5. Test A: minutes floors and blowout benching, walk-forward [V]

### 5.1 Design

- **Rows.** The 3,067 core player-games on 40 slate dates, cut into five date blocks. Block *k* is predicted by a model trained on all earlier blocks. Out-of-fold rows: 2,444 on 32 dates (Nov 7 to Dec 25).
- **Targets.** `short80`: minutes below 80% of `b10`. `bench`: `short80` in a game that entered garbage time. `severe`: minutes below 65% of `b10`.
- **Models.** Logistic regression, Newton steps, ridge 2 on all weights except the intercept.

| Model | Features |
|---|---|
| Base | `b10`; SD of last 10; `b10` minus last-3 mean; `b10` minus last game; regular starter who sat last game; start share under 0.3; under 1.5 days rest; fewer than 10 earlier games |
| Base + spread | adds favourite size and underdog size (closing spread ÷ 10, each clipped to 0–2) |
| Base + spread + garbage | adds the eight twin features below |
| Base + garbage | twin features without the spread |

Twin features, all as-of: player's garbage share of minutes; his minutes in earlier garbage games minus his minutes in other games (shrunk by games ÷ (games + 4)); team's and opponent's share of earlier games that entered garbage time; favourite size × team pull ratio when leading; underdog size × team pull ratio when trailing; player's fourth-quarter share of minutes; shrunk on/off differential. Exact formulas are in §10.1.

### 5.2 Results

Brier score, lower is better. Differences are paired, with slate-date-clustered standard errors.

| Target (rate) | Constant | Base | Base + spread | Base + spread + garbage | Base + garbage | Spread effect (SE) | Garbage effect (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `short80` (15.7%) | .1325 | .1240 | .1242 | .1246 | .1245 | +.00025 (.00036) | **+.00039 (.00084)** |
| `bench` (7.4%) | .0687 | .0680 | .0681 | .0690 | .0689 | +.00011 (.00034) | **+.00092 (.00052)** |
| `severe` (5.6%) | .0526 | .0506 | .0511 | .0514 | .0510 | +.00045 (.00029) | **+.00038 (.00056)** |

High-minute starters only (1,186 rows):

| Target (rate) | Base | Base + spread | Base + spread + garbage | Garbage effect (SE) |
|---|---:|---:|---:|---:|
| `short80` (10.4%) | .0923 | .0921 | .0932 | +.00108 (.00118) |
| `bench` (7.5%) | .0693 | .0695 | .0709 | +.00142 (.00096) |
| `severe` (3.0%) | .0295 | .0296 | .0296 | +.00001 (.00010) |

Other scores for `short80`: log loss .4078 / .4074 / .4091 (base / + spread / + garbage); area under the curve .669 / .676 / .674.

By fold, `short80`:

| Test block | Train rows | Test rows | Base | Base + spread | Base + spread + garbage |
|---|---:|---:|---:|---:|---:|
| Nov 7–14 | 623 | 651 | .1382 | .1392 | .1422 |
| Nov 15–Dec 5 | 1,274 | 546 | .1202 | .1201 | .1207 |
| Dec 6–14 | 1,820 | 611 | .1130 | .1132 | .1133 |
| Dec 15–25 | 2,431 | 636 | .1232 | .1231 | .1209 |

The garbage model wins only the last block.

Calibration, `short80`, quintiles of predicted probability (488–489 rows each):

| Quintile | Base + spread: predicted → observed | Base + spread + garbage: predicted → observed |
|---|---|---|
| 1 | 7.5% → 8.2% | 6.3% → 8.8% |
| 2 | 10.0% → 9.4% | 9.3% → 8.8% |
| 3 | 12.6% → 12.1% | 12.6% → 12.3% |
| 4 | 17.5% → 16.4% | 17.7% → 15.8% |
| 5 | 28.6% → 32.5% | 31.7% → 32.9% |

For `bench`, the garbage model's top decile predicts 17.1% and observes 10.3%; the spread model predicts 13.7% and observes the same 10.3%. The garbage features add confidence without adding information.

### 5.3 Reading

- Everything the base model knows is the player's own recent minutes pattern. That is worth 0.0085 of Brier (SE 0.0015) over a constant.
- Neither the spread nor the twin features add to it. For blowout benching specifically, the twin features make the forecast worse at z = 1.8.
- Two twin weights kept the same sign in all four folds: garbage share of minutes (+0.11 to +0.19) and fourth-quarter share (+0.13 to +0.19). They are candidates for a longer sample, not evidence.

---

## 6. Test B: protected stat floors, walk-forward [V]

### 6.1 Design

CLA-102 built a floor panel: one row per player-game × stat × rung at or below the player's median, with a four-fold out-of-fold probability `p` [R]. I joined its 12,155 rows to the twin and fitted a second stage on top, again walk-forward. The first date block only trains; the other four are predicted in turn, giving 9,636 second-stage out-of-fold rows on 20 dates (Dec 2–25):

- Recalibration only: intercept + logit(`p`).
- Plus spread: favourite size, underdog size.
- Plus garbage: the eight features of §5.1 and underdog size × team share of earlier games trailed in garbage time.

### 6.2 Results

| Subset | Rows | Hit rate | Brier: recalibrated | + spread | + garbage | Spread effect (SE) | Garbage effect (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|
| All floor rows | 9,636 | 77.9% | .1502 | .1502 | .1509 | −.00003 (.00014) | **+.00076 (.00037)** |
| Rung ≤ half the median | 3,158 | 94.9% | .0488 | .0488 | .0489 | .00000 (.00008) | +.00015 (.00013) |
| Rung ≤ 0.35 × median | 1,291 | 98.1% | .0195 | .0195 | .0196 | −.00006 (.00004) | +.00009 (.00004) |
| Starters, `pmin` ≥ 28 | 5,229 | 82.5% | .1222 | .1223 | .1226 | +.00005 (.00022) | +.00030 (.00035) |
| Starters, rung ≤ half the median | 2,078 | 96.5% | .0340 | .0341 | .0341 | +.00001 (.00005) | +.00003 (.00008) |
| Points | 3,795 | 79.0% | .1420 | .1419 | .1428 | −.00017 (.00019) | +.00094 (.00046) |
| Rebounds | 3,837 | 77.8% | .1521 | .1523 | .1533 | +.00024 (.00022) | +.00104 (.00053) |
| Assists | 2,004 | 76.1% | .1621 | .1618 | .1617 | −.00030 (.00035) | −.00011 (.00039) |

Calibration of the spread model in the band that matters: predicted 92.6% → observed 93.9% (1,284 rows at 0.90–0.95) and 97.3% → 97.1% (1,395 rows at 0.95+). The garbage model: 92.7% → 93.7% and 97.3% → 97.0%.

The garbage features make floor probabilities slightly worse everywhere except assists, where the change is zero.

### 6.3 The realised state on deep floors

Rows with rung at or below half the median (3,158):

| Game state | Rows | Hit | Starters: rows, hit | Bench (starts < 50%): rows, hit |
|---|---:|---:|---|---|
| No garbage time | 2,209 | 95.3% | 1,459, 97.0% | 388, 90.5% |
| Garbage time, team led | 493 | 96.4% | 333, 96.4% | 85, 95.3% |
| Garbage time, team trailed | 456 | **91.2%** | 286, 94.1% | 76, **84.2%** |

A deep floor loses four points of hit rate when the team is blown out, and a bench player's deep floor loses six. That is the size of the prize if the state could be forecast. Sections 5 and 8 show it cannot be, from this information.

---

## 7. Test C: real Kalshi YES legs [V]

### 7.1 Sample

- Standard YES legs (points, rebounds, assists): 2,893 of 3,646 joined to the twin (79%), 15 slate dates, Dec 3–25. Hit 81.4%, mean ask 82.6¢.
- Of those, ask 85¢ or higher: 1,277 legs, hit 89.1%, mean ask 90.3¢.
- Placed *PROT YES legs: 208 of 376 joined (55%); 205 graded, on **two** slate dates. Hit 82.0%, mean ask 87.2¢.

"Edge" below is hit rate minus mean ask. "Gap" is flagged edge minus unflagged edge, with a slate-date-clustered standard error.

### 7.2 Flags

| Flag | Standard legs: n flagged | Hit / ask flagged | Hit / ask rest | Gap (SE) | Ask ≥ 85¢: n | Gap (SE) |
|---|---:|---|---|---:|---:|---:|
| *Known before tip* | | | | | | |
| Underdog by 6+ | 492 | 78.5 / 82.0 | 82.0 / 82.7 | −2.9 (2.2) | 197 | −3.9 (3.3) |
| Underdog by 9.5+ | 309 | 78.0 / 82.2 | 81.8 / 82.6 | −3.3 (3.4) | 128 | −5.1 (4.6) |
| Favourite by 6+ | 613 | 83.7 / 83.0 | 80.8 / 82.4 | +2.4 (1.5) | 284 | +2.1 (1.5) |
| Favourite by 9.5+ | 375 | 83.7 / 82.7 | 81.0 / 82.5 | +2.6 (1.3) | 171 | +4.3 (2.6) |
| **Team trailed in garbage time in ≥ 25% of earlier games** | 1,072 | 78.0 / 82.0 | 83.4 / 82.9 | **−4.4 (1.3)** | 428 | −4.2 (2.1) |
| Team's games reach garbage time ≥ 50% | 746 | 83.7 / 82.7 | 80.6 / 82.5 | +2.9 (2.7) | 347 | −0.8 (2.6) |
| Underdog by 6+ and the trailing flag | 389 | 77.1 / 81.9 | 82.0 / 82.7 | −4.1 (2.5) | 150 | −3.6 (3.4) |
| Player loses 4+ minutes in garbage games (3+ such games) | 1,366 | 84.2 / 83.1 | 78.9 / 82.1 | +4.3 (1.7) | 640 | +3.1 (2.3) |
| Player's garbage share of minutes ≥ 3% | 369 | 75.6 / 81.3 | 82.2 / 82.8 | −5.1 (3.3) | 127 | −8.8 (6.8) |
| Twin model `short80` probability ≥ 25% | 156 | 80.8 / 80.7 | 82.2 / 82.8 | +0.7 (3.7) | 52 | −3.0 (4.2) |
| Spread model `short80` probability ≥ 25% | 147 | 80.3 / 79.8 | 82.2 / 82.9 | +1.2 (4.8) | 43 | −1.4 (4.7) |
| Twin model `bench` probability ≥ 10% | 230 | 80.0 / 83.0 | 82.3 / 82.7 | −2.6 (2.8) | 103 | −2.5 (3.3) |
| *Known only afterwards* | | | | | | |
| Garbage time, team trailed | 513 | 71.2 / 82.7 | 83.6 / 82.5 | **−12.5 (2.5)** | 228 | −8.1 (2.2) |
| Garbage time, team led | 532 | 86.8 / 82.6 | 80.1 / 82.6 | +6.7 (2.0) | 241 | +3.6 (2.3) |

In dollars, buying single legs at the ask and ignoring fees: trailing-garbage legs returned −$13.91 per $100 staked and leading-garbage legs +$5.17. Legs with the team-trailing flag returned −$4.84 per $100 against +$0.54 for the rest.

- The twin model's own shortfall probability does not separate real legs. The market already prices recent minutes.
- "Loses 4+ minutes in garbage games" is a starter label, and starters' legs beat the ask. It is not a risk flag.
- *PROT legs, two dates only: underdog by 6+ hit 73.9% at an 86.7¢ ask (69 legs); the team-trailing flag hit 71.2% at 87.2¢ (52 legs, all of them also underdogs by 6+); realised trailing garbage hit 52.2% at 87.8¢ (23 legs). Same direction as the standard legs, no statistical weight.

### 7.3 Stress test of the team-trailing flag

It is the one pre-game flag that clears a multiple-comparison bar on the full set (z = −3.5 against about 2.9 for twelve pre-game flags).

| Check | Result | Passes? |
|---|---|---|
| Finer bands of the team rate (edge, SE): < 10% / 10–20% / 20–25% / 25–30% / 30–40% / 40%+ | +1.9 (1.2) / −1.2 (1.5) / +0.7 (1.4) / −2.4 (2.6) / −5.7 (2.7) / −5.4 (3.5) | Yes: no cliff at the cut, worsens above it |
| Date halves (split Dec 11): flagged vs rest | First: −1.8 vs +0.9. Second: −6.0 vs +0.2 | Yes, same sign; most of the effect is in the second half |
| By stat: flagged vs rest | Assists −4.2 vs +2.3; points −4.0 vs −0.7; rebounds −3.8 vs +0.2 | Yes |
| Within spread groups: flagged vs rest | Underdog 3+: −4.3 vs −2.4. Within 3: −5.3 vs +0.4. Favourite 3+: +0.8 vs +1.5 (130 flagged) | Mixed: absent for favourites |
| Regression of edge on the continuous rate with spread, ask, start share and garbage-share controls | −0.7 points per 0.1 of rate (SE 1.0) | **No** |
| Same flag on the model-priced floor panel (9,636 rows, 20 dates): flagged vs rest residual | −1.0 (0.9) vs +0.7 (0.5); gap −1.7, z ≈ 1.7 | Weak |
| Same, predicted probability ≥ 0.90 | −0.2 (0.7) vs +0.9 (0.5) | Weak |
| Regression on that panel | Trailing rate +0.2 points per 0.1 (SE 0.6); *leading* rate +1.4 per 0.1 (SE 0.6) | **No** |

My reading: players on weak teams are slightly overpriced on YES and players on strong teams slightly underpriced, by one to four points. Garbage-time history is one of several proxies for team strength. The flag goes into shadow with the promotion test in §10.7; it does not block a leg today.

---

## 8. Test D: can the state be forecast, and does the twin help live? [V]

### 8.1 Tonight's garbage time from team history

Team-game rows with at least five earlier games for both teams: 532; out-of-fold 410 on 31 dates. The spread model uses favourite size, underdog size and their squares. The garbage model adds eight team features: each side's earlier rates of leading and trailing in garbage time and its pull ratios.

| Target (rate) | Constant | Spread | Spread + team garbage history | Spread effect (SE) | Garbage effect (SE) |
|---|---:|---:|---:|---:|---:|
| Team trails when garbage time starts (17.6%) | .1458 | .1360 | .1381 | −.0097 (.0049) | +.0021 (.0024) |
| Game enters garbage time (35.1%) | .2319 | .2299 | .2306 | −.0019 (.0023) | +.0007 (.0047) |

The spread identifies the likely loser of a blowout (z = 2.0). Nothing here predicts whether a blowout happens.

### 8.2 Production's pre-game blowout probability

From the last pre-tip forecast, Dec 1–25, 192 team-games with a value (two below 20% are not shown). I did not read how the field is defined, so this is a description, not an audit.

| Forecast blowout probability | Team-games | Mean forecast | Entered garbage time | Final margin 15+ | Final margin 20+ |
|---|---:|---:|---:|---:|---:|
| 20–30% | 136 | 24.1% | 33.8% | 23.5% | 14.7% |
| 30–40% | 36 | 34.0% | 33.3% | 22.2% | 5.6% |
| 40%+ | 18 | 47.4% | 33.3% | 11.1% | 0.0% |

Higher forecasts did not see more blowouts on any of the three definitions. The cells are small; ticket C117-06 asks for a proper calibration check.

The production minutes forecast itself is good: mean absolute error 3.94 minutes on 963 rows (projected 24+, appeared), against 4.21 for `b10`. Its residual shows no pattern by the player's garbage history (+0.10, +0.60 and −0.36 minutes in three groups).

### 8.3 Coach pull ratio, once the score is known

CLA-048 proposed that a team's pull ratio (garbage time ÷ score-eligible time in earlier games) would sharpen live estimates of benching [R]. Test: high-minute starters who started, margin of 15 or more after three quarters; 451 player-games on 29 dates (354 out of fold); mean fourth-quarter minutes 4.6.

| Model for fourth-quarter minutes | Out-of-fold mean absolute error | Mean squared error |
|---|---:|---:|
| Constant | 3.28 | 14.41 |
| Margin after three quarters, side, `b10` | **2.49** | **9.83** |
| Plus own and opponent pull ratios and the player's garbage-minutes deficit | 2.57 | 10.57 |

Adding the pull terms raises squared error by 0.74 (SE 0.24). Full-sample coefficients: each 10 points of margin beyond 15 costs 3.0 fourth-quarter minutes (SE 0.3); leading versus trailing 0.0 (SE 0.3); own pull ratio +0.06 per 0.1 (SE 0.21).

The margin is the signal. The pull ratio is not, at this sample size.

### 8.4 The live garbage flag fires late

`research/live_snipe/live_state.py:105` sets `garbage_time` when it is the fourth quarter, six minutes or less remain, the lead is 20 or more and has been for the last five plays. `models/nba_situ/features.py:188` counts fourth-quarter seconds at a margin of 20 or more. Both are score-only. Both files were unmodified at the time of reading.

Against the 130 games where lineup-based garbage time occurred:

| At the moment garbage time actually began | Games |
|---|---:|
| More than six minutes remained | 39 (30%); on average 4.1 minutes before the six-minute mark |
| Lead was under 20 | 49 (38%) |
| Either, so the live rule was not yet satisfied | **88 (68%)** |

And in the other direction (§4.1, §4.3): 54% of score-eligible time is not garbage time, and starters play it normally.

For live leg selection this is the usable finding. Starters leave before the score-only flag turns on, and the flag can be on while starters are still playing. Counting starters on the floor from the same play-by-play feed fixes both.

---

## 9. Minutes baselines and the leak [V]

### 9.1 Three baselines

`b10`: mean box minutes, previous 10 games played. `ng10`: mean non-garbage minutes over the same games, the as-of twin of vendor `MPG`. `c10`: mean minutes over the previous 10 games that never entered garbage time (needs at least three).

| Rows | n | `c10` − `b10` | `ng10` − `b10` | Bias: `b10` / `ng10` / `c10` | Mean absolute error: `b10` / `ng10` / `c10` |
|---|---:|---:|---:|---|---|
| Starters, competitive games | 913 | | | +1.57 / +1.72 / **−0.01** | 3.51 / 3.59 / **3.10** |
| Starters, garbage-time games | 538 | | | −3.06 / −2.89 / −4.81 | 4.34 / 4.26 / 5.48 |
| Starters, all games | 1,451 | +1.64 | −0.16 | −0.15 / +0.01 / −1.79 | **3.82** / 3.84 / 3.99 |
| Others, all games | 1,492 | +0.36 | −0.57 | +0.16 / +0.73 / −0.20 | **4.97** / 5.00 / 5.14 |

- The garbage-time filter moves a starter's baseline by 0.16 minutes. The benching it is meant to remove is worth 1.64. **This is the direct answer to the brief: filtering garbage time does not recover a starter's true minutes floor.**
- `c10` is the right baseline for a game known to be competitive (error 12% lower, no bias) and the wrong one unconditionally.
- Before tip, `b10` and the production forecast already average over the blowout mix. `c10` belongs in live selection, in a game that is still close in the fourth quarter.

### 9.2 What the leak looks like

Using each player's season-total garbage share (which includes the game being predicted and later games, as the Dec 26 vendor file would) instead of the as-of share:

| Correlation with the player's own garbage minutes that night | As-of share | Season-total share |
|---|---:|---:|
| All core rows (2,943) | 0.150 | 0.280 |
| Non-starters (1,492) | 0.131 | 0.268 |

The snapshot nearly doubles the apparent signal. Any backtest that joins the Dec 26 CtG file to earlier games will overstate what the feed knows.

---

## 10. What to implement

### 10.1 Feature definitions

Realised, per player-game (twin output):

| Field | Definition |
|---|---|
| `sec` | Seconds on the floor |
| `gs` | Seconds on the floor in garbage time (§3.1) |
| `q4` | Seconds on the floor in the fourth quarter |
| `pm` | Team points minus opponent points while on the floor, non-garbage time |
| Game: `gt0`, `lead`, `gsec` | Elapsed second garbage time began (null if never); the team's margin at that moment; garbage seconds |
| Game: `e0`, `esec` | First score-eligible second; score-eligible seconds |
| Game: `ngsec`, `tng` | Non-garbage seconds; the team's non-garbage margin |

As-of, per player, over games that tipped strictly earlier in the season:

| Feature | Formula | Model scaling |
|---|---|---|
| `gt_share` | Σ`gs` ÷ Σ`sec` | ÷ 0.05, clip 0–3 |
| `ng_min10` | mean of (`sec` − `gs`) ÷ 60, last 10 played | reporting only |
| `comp_min10` | mean of `sec` ÷ 60 over the last 10 played games with `gt0` null; needs 3, else `b10` | live baseline |
| `gt_min_deficit` | mean minutes in earlier garbage games − mean minutes in earlier other games; `n_gt` = count of garbage games | × `n_gt` ÷ (`n_gt` + 4), ÷ 4, clip −3 to 1 |
| `q4_share` | Σ`q4` ÷ Σ`sec` | (x − 0.23) ÷ 0.05, clip ±3 |
| `onoff48` | Σ`pm` ÷ Σ(`sec` − `gs`) × 2880 − Σ(`tng` − `pm`) ÷ Σ(`ngsec` − (`sec` − `gs`)) × 2880 | × on-minutes ÷ (on-minutes + 600), ÷ 5, clip ±2 |

As-of, per team:

| Feature | Formula |
|---|---|
| `gt_rate`, `gt_lead_rate`, `gt_trail_rate` | Share of earlier games with garbage time; with it and `lead` > 0; with it and `lead` < 0 |
| `gt_min_pg`, `elig_min_pg` | Mean garbage and score-eligible minutes per game |
| `pull_lead`, `pull_trail` | (Σ`gsec` + 0.46 × 1500) ÷ (Σ`esec` + 1500), over earlier games won / lost |

### 10.2 Minutes-floor lookup

Share of games with minutes at or above a fraction of `b10`. Wilson 95% lower bound in brackets; the two right-hand columns split the sample at Dec 6.

| Role | Floor as a fraction of `b10` | Held | Before Dec 6 | From Dec 6 |
|---|---:|---:|---:|---:|
| Starter (`b10` ≥ 28, starts ≥ 80%), n = 1,499 | 0.5 | 99.2% (98.6) | 99.4% | 98.9% |
| | 0.6 | 98.3% (97.5) | 98.9% | 97.6% |
| | 0.7 | 96.1% (95.0) | 96.7% | 95.3% |
| | 0.8 | 89.7% (88.0) | 89.3% | 90.2% |
| | 0.9 | 76.9% (74.7) | 75.7% | 78.6% |
| Other starter, n = 724 | 0.5 / 0.6 / 0.7 / 0.8 / 0.9 | 97.7 / 95.4 / 91.9 / 84.9 / 72.8% | | |
| Rotation, `b10` ≥ 20, n = 844 | 0.5 / 0.6 / 0.7 / 0.8 / 0.9 | 96.2 / 93.1 / 87.6 / 74.3 / 62.2% | | |

For starters the closing spread barely moves these: at 0.8 the hold rate is 88.8% as an underdog by 6.5+ (286), 88.4% as a favourite by 6.5+ (388) and 90.5% otherwise (825).

Use: a stat floor that needs the player to reach about 70% of his usual minutes has a minutes risk of roughly 4% for an established starter and 12% for a rotation player, before any game-specific information. That is a sanity bound for floor selection, not a new price.

### 10.3 Flags and thresholds (shadow)

| Flag | Rule | Evidence | Action today |
|---|---|---|---|
| `gt_team_trail25` | Team `gt_trail_rate` ≥ 0.25 with 5+ earlier games | −4.4 points vs ask on real legs; fails the control test (§7.3) | Log only |
| `gt_player_dependent` | `gt_share` ≥ 0.03 | −5.1 (SE 3.3) on real legs; nothing on the panel | Log only |
| `gt_state_trailing_live` | Live: lineup-based garbage time has begun and the player's team trails | −12.5 points vs ask when realised | Input to the live engine (§10.4) |

If a flag is promoted to a veto later, the replacement for a blocked leg is a different player on an unflagged team. A tighter rung on the same player is not a replacement. This is the same rule the brief sets for exposure caps: at a cap, switch player, never tighten the rung.

### 10.4 Live garbage flag (specification for the live engine)

Inputs already in the live play-by-play: period, clock, both scores, substitution events, box starters.

```
starters_on = count of the ten box starters currently on the floor      # same reconstruction as §3.2
eligible    = period == 4 and (
                 (rem > 540 and margin >= 25) or
                 (360 < rem <= 540 and margin >= 20) or
                 (rem <= 360 and margin >= 10))
garbage_lineup = eligible and starters_on <= 2                           # latch on; clear only if overtime starts
bench_watch    = eligible and starters_on <= 5 and not garbage_lineup    # starters leaving, not yet garbage time
```

Proposed handling, for the Bet Placer to decide: treat `garbage_lineup` as the existing `garbage_time`; treat `bench_watch` as a hold on new YES floor legs for starters of either team. Keep the present score-only flag as a fallback when play-by-play is unavailable (`pbp_available` false).

For a starter in a fourth quarter that is still close (not `eligible`), `comp_min10` is the baseline for remaining minutes, not `b10`.

### 10.5 Pseudocode and prototype

```
for game in games_in_tip_order:
    events = play_by_play(game)                        # elapsed second, period, scores, type, participants
    on = set(box_starters(game)); garbage = False
    for period in periods(events):
        if period > 1:
            on = first_appearance_not_entering(events, period)
            on = fill_to_five_per_team(on, previous_on, players_with_no_event(events, period))
        for e in events[period]:
            credit(on, e.elapsed - last_elapsed, garbage, period)        # sec, gs, q4
            if not garbage: credit_plus_minus(on, score_change(e))       # pm
            if e.is_substitution: on.remove(e.out); on.add(e.in)
            if period == 4 and not garbage and eligible(e) and starters_in(on) <= 2:
                garbage = True; record(gt0 = e.elapsed, lead = margin(e))
        previous_on = on
    write_player_game_rows(game)

for (player, game) in slate:                           # strictly earlier games only
    hist = player_rows(player, tip < game.tip)
    features = asof_player(hist) | asof_team(team_rows(tip < game.tip)) | asof_team(opponent_rows(...))
    flags = thresholds(features)
    append_shadow_row(...)
```

Prototype: `CLA-117_scripts/cla117_garbage_twin.py` (standard library only; reads the ESPN summary JSON, writes the two tables). **It has not been run**, because Python is refused in this runner. Its first job is to reproduce `stints.jsonl` row for row (`--selftest` compares against it). The `jq` programs that produced every number here are the reference implementation (Appendix A).

### 10.6 Shadow-output schema

One JSON line per player per slate, written before tip; realised fields are filled by the grader. Proposed path `research/shadow/cla117_garbage_twin/YYYY-MM-DD.jsonl` (not created).

| Field | Type | Notes |
|---|---|---|
| `slate_date`, `game_id`, `tip_utc` | string | |
| `team`, `opp`, `player_id`, `player` | string | ESPN ids |
| `role` | string | `starter28` / `starter_other` / `rotation20` / `other` |
| `asof_max_tip_utc` | string | Latest tip among games used; must be earlier than `tip_utc` |
| `n_prior`, `n_gt` | int | Earlier games played; of which garbage-time games |
| `b10`, `ng_min10`, `comp_min10` | float | Minutes baselines |
| `gt_share`, `gt_min_deficit`, `q4_share`, `onoff48`, `onoff_w` | float | §10.1 |
| `team_gt_rate`, `team_gt_lead_rate`, `team_gt_trail_rate`, `team_pull_lead`, `team_pull_trail` | float | |
| `opp_gt_rate`, `opp_gt_lead_rate`, `opp_gt_trail_rate`, `opp_pull_lead`, `opp_pull_trail` | float | |
| `team_spread_close` | float | Negative = favoured; state the source and capture time |
| `p_short80_spread`, `p_short80_twin` | float | The two models of §5 with frozen weights |
| `hold70_lookup`, `hold80_lookup` | float | §10.2 by role |
| `flag_gt_team_trail25`, `flag_gt_player_dependent` | bool | |
| `twin_rule_version`, `weights_version` | string | Start at `gt-recall-v1`, `cla117-f4` |
| *Realised:* `min_box`, `sec`, `gs`, `q4`, `game_gt0`, `game_lead_at_gt0`, `short80`, `bench` | number / bool | |
| *Per leg, joined by the grader:* `ticker`, `side`, `stat`, `rung`, `is_prot`, `ask`, `hit` | | One row per leg, repeating the player fields |

Frozen weights for `p_short80_twin` (fold 4, trained through Dec 14), in feature order (base 9, spread 2, twin 8):
`[-2.717, -0.201, 0.408, 0.362, 0.176, 0.643, 0.412, -0.027, 0.184, 0.318, 0.322, 0.184, 0.165, -0.020, 0.042, -0.248, -0.170, 0.133, 0.037]`.
For `p_short80_spread`: `[-2.776, -0.204, 0.418, 0.336, 0.182, 0.605, 0.651, -0.079, 0.219, 0.260, 0.328]`.

### 10.7 Promotion and kill criteria

| Item | Promote when | Status today |
|---|---|---|
| Twin features into the minutes or floor model | On 6,900+ out-of-fold player-games over 90+ slate dates: Brier(with twin) − Brier(without) ≤ −0.0010, date-clustered z ≤ −2.0, negative in at least three of four chronological folds, and top-decile predicted within 3 points of observed | Fails: +0.0004, wrong sign, 2,444 rows on 32 dates |
| `gt_team_trail25` as a YES-leg veto | 1,500+ flagged real YES legs over 40+ slate dates: gap ≤ −3.0 points with clustered z ≤ −2.5; continuous-rate slope with spread, ask and start-share controls at z ≤ −2.0; same sign in each chronological third; at ask ≥ 85¢ the flagged legs hit at least 2 points under ask | Fails: gap −4.4 at z = −3.5 on 1,072 legs and 15 dates, but control slope z = −0.7 |
| `gt_player_dependent` as a veto | Same test, 600+ flagged legs | Fails: −5.1 (SE 3.3), 369 legs |
| Lineup-based live flag | Replay of 100+ garbage-time games from live polls: fires a median of 2+ minutes before the score-only flag; under 10% of firings see three or more starters return | Offline evidence only (§8.4) |
| `comp_min10` as the live close-game baseline | Mean absolute error at least 8% below `b10` on 500+ new starter-games in competitive games | Passes offline (12%, 913 rows); needs a live definition of "competitive" |

The sample target comes from the present standard error: 0.00084 on 2,444 rows; a difference of 0.0010 at z = 2 needs 0.0005, so 2,444 × (0.84 ÷ 0.5)² ≈ 6,900 rows, about 90 slate dates, reached around late March 2027.

**Kill:** if the first row still fails at 90 dates, drop the twin features from the shadow model and keep only the realised twin tables for the live engine and for grading.

### 10.8 Tickets

| ID | Work | Owner |
|---|---|---|
| C117-01 | Run the prototype's self-test against `stints.jsonl`; fix until it matches row for row | Research |
| C117-02 | Nightly job: twin tables for the day's finished games, then as-of features and shadow rows for the next slate | Research |
| C117-03 | Backfill the 113 games missing from `data/raw/nba_v2/summary/` so team histories are complete | Guardian |
| C117-04 | Live engine: add `starters_on`, `garbage_lineup` and `bench_watch` per §10.4 behind a shadow switch; log beside the current flag | Bet Placer |
| C117-05 | Grader: join shadow rows to every placed and tracked NBA YES leg; weekly table of edge by flag | Research |
| C117-06 | Calibrate the production pre-game blowout probability against final margin and against lineup-based garbage time | Research |
| C117-07 | Capture the CtG player files daily; compare day-over-day `MIN` differences with twin non-garbage minutes to confirm the recalled rule and its persistence clause | Guardian |
| C117-08 | Re-run §5 to §7 at 60 and 90 slate dates against §10.7 | Research |

---

## 11. Standing rules

- Scope is NBA, one of the six core sports. Nothing here touches soccer, tennis, UFC or any other sport.
- Every Kalshi parlay keeps Protected Picks enabled, and *PROT stays mandatory on every YES player prop. Nothing in this report argues for removing it: the minutes tests condition on the player appearing because the protection clause covers the case where he does not. Blowout benching is not covered by the clause, which is why it was tested.
- Dabble slips stay at exactly 16 legs. If a shadow flag is ever promoted, a blocked leg is replaced, never dropped.
- At an exposure cap on a safer ceiling rung, switch to a different player; do not move to a tighter rung. §10.3 applies the same rule to flagged floors.
- Leg hit probability and calibration come first. No result here is stated as quote value; dollar figures are returns per $100 staked at the ask, given only to size the effects.

---

## 12. Unverified items and risks

| Item | Why it matters | How to close it |
|---|---|---|
| Garbage-time rule and its "never ends" clause are from memory [U] | A different rule changes `gs` for bench players; starters are barely affected either way | C117-07 |
| 25% of games missing from the summary folder | Team histories and player baselines skip games; real-leg joins reach 79% (standard) and 55% (*PROT) | C117-03 |
| Closing spreads are ESPN's DraftKings fields, not audited against a book [R, CLA-085] | Spread features could be a few hours stale | Use the Odds API close once the parquet is readable |
| Starters taken from the box score | A late scratch replaced in the starting five is handled; a mislabelled starter would shift `starters_on` by one | Spot-check in C117-01 |
| Period-start lineups are inferred | 0.5% of player-games are off by more than a minute | Acceptable; logged |
| *PROT sample is two slates | No conclusion about *PROT legs specifically rests on it | C117-05 |
| The team-trailing flag was found among 14 flags | Selection on noise is possible; §7.3 already shows it failing one of the checks | §10.7 test on new dates only |

---

## Appendix A. Reproduction

Folder: `research/claude_architect/reports/CLA-117_scripts/`. Read-only on `data/`; no SQLite; no network. `README.md` there holds the exact `jq` programs.

| File | Rows | Content |
|---|---:|---|
| `ev.jsonl` | 344 | Per game: teams, box starters and minutes, every play as `[elapsed, period, home, away, team, kind, p0, p1]` |
| `stints.jsonl` | 7,605 | Per player-game: `sec`, `gs`, `q4`, `pm`, plus the game fields of §10.1 |
| `feat.jsonl` | 6,667 | Per player-game with 5+ earlier games: CLA-058 baselines, closing spread, realised twin (`x`, `G`), as-of player (`a`), team (`T`) and opponent (`O`) features |
| `oof_min.jsonl` | 12 + 7,332 | Fold weights, then out-of-fold rows for `s80`, `bb`, `sev` with `pc`, `p0`–`p3` |
| `oof_floor2.jsonl` | 4 + 9,636 | Fold weights, then second-stage floor rows with `p`, `q0`–`q2` |
| `legs_joined.jsonl` | 4,022 | Real standard and *PROT YES legs with twin features and model probabilities |
| `cla117_garbage_twin.py` | | Prototype, not executed |

Model identifiers in the files: `p0` base, `p1` base + spread, `p2` base + spread + garbage, `p3` base + garbage; `q0` recalibrated floor probability, `q1` + spread, `q2` + garbage.
