# CLA-033: Live in-game win-probability and pace-to-bust radar for the OV-1 cash-out engine (spec only)

## Executive summary

1. **Research only.** No production file was edited, no daemon touched, no SQLite database opened, nothing pushed. The radar specified here ("PTB-1") produces numbers and flags for the OV-1 shadow engine (CLA-005) and the paper simulator (CLA-064). It cannot sell anything.
2. **Extrapolating the current pace is the worst estimator tested. It is worse than ignoring the game.** Fit on 2025-26, scored on 2026-27 (1,011 open rebound legs, 201 games), end of the first quarter: Brier 0.1456 for linear pace, 0.0870 for the pregame number, 0.0758 for the radar model. Linear pace predicts a 21% bust rate where 9.7% happened (§2.3).
3. **The banked count carries the signal. The rate does not.** After a hot first quarter (6+ rebounds), the rest of the game runs at 1.04× to 1.09× the player's prior expectation, where linear pace assumes at least 2.4×. The best prior weight is 8 games, which gives the first-quarter rate 3% weight. Dropping the rate update entirely costs 0.0001 Brier, inside the noise (§2.2, §2.3).
4. **The brief's example, measured.** Players with 8 or more rebounds in the first quarter finished with 14+ in 17 of 19 games (89%, interval 69% to 97%). With 7 it was 43%, with 6 it was 34%, with 5 it was 21%, with 4 it was 10%. For a 10-rebound-a-night player the radar prices that 14+ NO leg at a 74% bust chance; linear pace says 100% and the pregame number says 18% (§2.5).
5. **Replay benchmark for the alarm.** On 2026-27 event times, an alarm at a 50% bust chance fired before 79 of 98 busts (81%), was right 48% of the time, and gave a median 45 wall-clock minutes of warning (middle half: 18 to 79). At 30% it caught 96% with 31% precision and a 77-minute median lead (§2.7).
6. **Foul trouble mostly re-times production.** At the usual coaching thresholds (2 fouls in Q1, 3 at half, 4 after Q3) rest-of-game points and rebounds ran at 0.88× to 1.05× of expectation across both seasons. One foul beyond the threshold at half or after Q3 cut points to 0.66×–0.68× and rebounds to 0.59×–0.73× in the fit season, but each such state occurs in under 0.4% of player-games. The radar therefore uses two tiers (§2.8).
7. **Injury exits cannot be read from the play text.** ESPN play-by-play had zero injury-text plays in 344 games (20 ejections). The usable signal is absence: a 28-minute starter off the floor for 10 straight game minutes in a game within 15 did not return 31% of the time; 11 minutes, 54%; 12 minutes, 77% (§2.9).
8. **Game-level win probability stays anchored on the market.** A margin-and-clock formula with no team-strength term scored Brier 0.240 at the end of Q1 on 2026-27, against 0.250 for a coin flip. The repo's own clock model has already lost to the Kalshi ask. The radar uses the margin model only for states the market does not quote: blowout persistence and overtime (§2.10).
9. **Not shown: any edge against a live Kalshi price.** No live player-prop quote tape exists, so every result here is fair-value calibration, not return. The radar enters OV-1 under the existing cap (market weight 0.9, at most 0.4 logit from the market) until it passes the live-leg gate (§5, D5).
10. **One plumbing gap.** The live capture logger polls every 45 seconds and already downloads the ESPN summary that contains every player's line, but it stores none of it. Persisting that block needs no new network calls (§2.11, ticket R2).

Decision for the owner: approve ticket R2 (the logger field block). Everything else in §7 runs offline on files already on disk.

---

- **Author:** Claude Architect (Worker 2), spec only, 2026-12-26 (PT).
- **Labels:** **[V]** verified in a repo file; **[C]** computed in this session; **[H]** design proposal; **[P]** unverified prior carried from another report.
- **Report it extends:** CLA-005 (OV-1 design), CLA-064 (paper simulator, whose §4.3 defines what it expects from this radar), CLA-021 (foul, blowout and garbage-time model).

## 0. Scope, method and limits

**What was run [C].** This runner allows `jq`, `grep`, `sed -n`, `cat`. Python and DuckDB were denied, so every number below comes from single-line `jq` programs over JSON on disk. Extracts and commands are in `research/claude_architect/reports/CLA-033_scripts/`.

| Source [V] | Content | Used for |
|---|---|---|
| `data/nba_factors/summary_slim/*.json` | 1,237 games, 2025-26, play-by-play with substitutions and quarter scores | Fitting (season "A") |
| `data/raw/nba_v2/summary/*.json` | 344 games, 2026-27 through Dec 25, play-by-play with wall-clock stamps and box scores | Out-of-sample test (season "B") |
| `reports/CLA-048_scripts/box_extract_2026_27.jsonl` | Box lines and starter flags for the same 344 games | Minutes, starters, margins |
| `research/live_game/capture/2026-12-25.jsonl` | `live_state_v1` rows, 884 in-game NBA rows on 5 games | Feed cadence and lag |

**Sample.** 26,821 player-games (A) and 7,631 (B) with per-quarter rebounds, points, assists and personal fouls. After requiring 10 prior games in the same season: 21,297 rows in 1,090 games (A, Nov 9 2025 to Apr 12 2026) and 3,253 rows in 202 games (B, Nov 6 to Dec 25 2026). 866 player-seasons.

**Check of the extract against box scores [C]** (7,578 matched player-games, 2026-27): rebounds equal the box on 99.2% (within one on 99.99%), assists on 99.5%, points on 89.6%. The points parser reads text and is not yet reliable. Points results are marked indicative throughout.

**Limits.**

- NBA only. No NHL, NFL or college data was analysed.
- No live prop prices. No statement about beating the market is made anywhere.
- Legs are proxy rungs, not real Kalshi ladders: a NO ceiling busts when the stat reaches K = ⌈90th percentile of the player's previous 20 games⌉ + 1, the definition CLA-021 §5.4 uses.
- Steals, blocks and threes were not extracted.
- The 2026-27 test season has now been looked at through Dec 25. It is development data from here on. Confirmatory scoring starts with the Dec 27 2026 slate (§5.2).
- Intervals are game-clustered standard errors, not bootstraps. Small cells carry Wilson intervals.

## 1. Where the radar sits

### 1.1 Contract with OV-1 and the simulator [V]

CLA-064 §4.3 fixes the interface: per open leg and cycle, a state probability `q_state`, a logit uncertainty, and flags from the list `one_from_bust`, `outlier_pace`, `foul_trouble`, `injury_exit`, `blowout`, `garbage_time`, each with its own timestamp. With no radar, `q_state` is null and OV-1 uses the market price.

CLA-005 uses those outputs in three places:

| OV-1 element | Radar input | Reference |
|---|---|---|
| Leg probability blend | `q_state`, `sigma_logit` | CLA-005 §3.3: market weight 0.9 on a good book, state model may move the leg at most 0.4 logit |
| Fragile and failing legs | `q_state`, `one_from_bust`, minutes shocks | CLA-005 §5.1: fragile at q ≤ 0.80 or one event from bust with bust chance ≥ 15%; failing at q ≤ 0.60 |
| Runner release and salvage note | Failing-leg confirmation "by two fresh reads or by the state model" | CLA-005 §5.2, rules P1 and P6 |

The radar never produces a sell label. It changes what OV-1 knows about a leg; OV-1's protection rules decide what happens.

### 1.2 What exists today [V]

- The tracker uses no clock, margin, pace, minutes or foul information in any probability (`compute.py:87-93` fetches scoreboard fields for display only; CLA-005 §1.3).
- `research/live_game/LIVE_LEG_STATUS.md:7-9`: every in-game leg is UNMODELED until a registered rule beats the Kalshi side ask out of sample. Player props have no registered rule.
- `research/live_snipe/live_state.py` has `estimate_live_prop`, described in its own document as "a heuristic, not new calibration".
- FBQ-028, FBQ-293 and FBQ-361 found that hazard and empirical-Bayes models beat naive linear pace at fixed landmarks (2023-24 through December 2026), with no executable quote panel (`MASTER_FINDINGS.md:353-357`, `:2272-2275`, `:2799-2803`). This report adds a clean 2025-26 → 2026-27 season split on NO-ceiling rungs, the size of the rate-update effect, the event-time alarm replay, the foul tiers, the absence detector and the wall-clock lead times.

## 2. Evidence [C]

### 2.1 Leak controls used here

1. Every player prior (mean μ0, rung K) uses only that player's earlier games in the same season, sorted by tip time. At least 10 prior games.
2. Quarter shares, the prior weight τ and the dispersion k were chosen on 2025-26 only, then frozen and applied to 2026-27.
3. Scoring uses only legs still open at the checkpoint. Legs already bust are excluded (0 by Q1, 24 by half, 177 by Q3 in A; 0, 1, 17 in B).
4. No final box value enters a feature. In-game counts come from plays stamped at or before the checkpoint.

### 2.2 The pace illusion

Rebound cohort: players with a prior mean of 5+ rebounds (6,082 legs in A from 160 players; 1,011 in B from 112 players; median rung K = 11). Open legs at the end of Q1, grouped by rebounds banked.

| Q1 rebounds | Season | n | Prior mean μ0 | Expected rest of game | Actual rest of game | Actual ÷ expected | Bust rate | Linear pace says | Radar (Poisson) | Radar (NB, k = 10) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0–1 | A | 2,796 | 6.53 | 4.75 | 4.47 | 0.94 | 3.5% | 0.3% | 2.5% | 4.8% |
| 2–3 | A | 2,406 | 7.12 | 5.18 | 5.24 | 1.01 | 12.2% | 25.4% | 9.4% | 12.8% |
| 4 | A | 557 | 7.87 | 5.72 | 5.69 | 1.00 | 19.8% | 70.7% | 20.7% | 23.6% |
| 5 | A | 195 | 8.01 | 5.82 | 6.34 | 1.09 | 34.9% | 89.9% | 33.6% | 34.7% |
| 6+ | A | 128 | 9.01 | 6.55 | 7.17 | 1.09 | 45.3% | 97.7% | 46.9% | 45.8% |
| 0–1 | B | 471 | 6.67 | 4.85 | 4.63 | 0.96 | 3.0% | 0.3% | 2.7% | 5.1% |
| 2–3 | B | 382 | 7.48 | 5.44 | 5.45 | 1.00 | 11.0% | 22.8% | 9.0% | 12.6% |
| 4 | B | 98 | 7.77 | 5.65 | 5.79 | 1.02 | 23.5% | 72.8% | 20.9% | 23.8% |
| 5 | B | 41 | 8.69 | 6.32 | 6.39 | 1.01 | 29.3% | 88.3% | 34.0% | 34.9% |
| 6+ | B | 19 | 9.51 | 6.92 | 7.16 | 1.04 | 36.8% | 96.9% | 43.6% | 43.3% |

"Expected rest of game" is 72.7% of the prior mean (the first quarter holds 27.3% of rebounds for this cohort).

- A player who grabs 6+ rebounds in the first quarter collects about 7.2 more, not the 16+ that his pace implies. The remainder is 4% to 9% above his normal remainder.
- Linear pace is wrong in both directions: it calls a quiet first quarter nearly safe (0.3% against 3%) and a hot one nearly lost (97% against 37% to 45%).
- A cash-out rule driven by raw pace would flag a NO leg as dead roughly twice as often as it dies.

### 2.3 Model family and out-of-sample scores

One family covers every candidate. At a checkpoint with banked count x and elapsed production share s:

```
μ_rem(τ) = (1 − s) · (μ0·τ + x) / (τ + s)        # τ = prior weight in games
P(bust)  = P( R ≥ K − x ),  R ~ Poisson(μ_rem) or NB(mean μ_rem, size k)
```

τ → 0 is linear pace. τ → ∞ keeps the banked count and ignores tonight's rate. "Pregame" ignores the game entirely: P(NB(μ0) ≥ K).

**Rebounds** (shares 0.273 / 0.527 / 0.781 from A; Brier / log loss):

| Model | Q1, A (6,082) | Q1, B (1,011) | Half, A (6,058) | Half, B (1,010) | Q3, A (5,905) | Q3, B (994) |
|---|---|---|---|---|---|---|
| Linear pace | .1461 / .5456 | .1456 / .5227 | .0888 / .3097 | .0894 / .2993 | .0595 / .2010 | .0568 / .1920 |
| Pregame only (Poisson) | .0909 / .3273 | .0865 / .3118 | .0882 / .3196 | .0860 / .3103 | .0702 / .2668 | .0748 / .2796 |
| τ = 0.25 | .1067 / .3742 | .1032 / .3516 | .0775 / .2690 | .0778 / .2594 | .0566 / .1924 | .0541 / .1839 |
| τ = 1 | .0853 / .2996 | .0808 / .2818 | .0688 / .2399 | .0688 / .2314 | .0536 / .1843 | .0514 / .1762 |
| τ = 4 | .0803 / .2834 | .0761 / .2674 | .0661 / .2302 | .0655 / .2227 | .0520 / .1809 | .0502 / .1731 |
| **τ = 8** (chosen on A by log loss) | .0801 / .2826 | .0759 / .2667 | .0660 / .2298 | .0651 / .2222 | .0517 / .1807 | .0500 / .1729 |
| τ = ∞ | .0801 / .2829 | .0761 / .2669 | .0662 / .2302 | .0650 / .2226 | .0516 / .1809 | .0499 / .1732 |
| **τ = 8, NB** (k = 20 / 10 / 5, chosen on A) | .0797 / .2777 | .0758 / .2645 | .0656 / .2253 | .0647 / .2204 | .0510 / .1741 | .0495 / .1677 |

Paired differences on the test season, game-clustered (201 games; difference ± standard error; positive means the radar model is better):

| Comparison with radar (τ = 8, NB) | Q1 Brier | Q1 log loss | Half Brier | Half log loss | Q3 Brier | Q3 log loss |
|---|---|---|---|---|---|---|
| Linear pace | +.0698 ± .0078 | +.2583 ± .0286 | +.0248 ± .0043 | +.0795 ± .0145 | +.0072 ± .0025 | +.0241 ± .0076 |
| Pregame only (NB) | +.0112 ± .0030 | +.0475 ± .0095 | +.0218 ± .0042 | +.0903 ± .0118 | +.0266 ± .0045 | +.1161 ± .0133 |
| τ = ∞ with the same NB | +.0001 ± .0004 | +.0006 ± .0010 | −.0001 ± .0003 | +.0004 ± .0009 | +.0000 ± .0003 | +.0003 ± .0007 |
| Poisson instead of NB | n/a | +.0022 ± .0028 | n/a | +.0019 ± .0031 | n/a | +.0053 ± .0034 |

Readings:

- The radar beats linear pace by 9 standard errors at Q1 and 3 at Q3, and beats the pregame number by 4 to 9.
- Updating the rate from tonight's game (τ = 8 against τ = ∞) is not distinguishable from zero at any checkpoint. With τ = 8 the observed rate gets weight s/(τ + s): 3.3% at Q1, 6.2% at half, 8.9% at Q3.
- Negative binomial dispersion fixes the level (mean predicted bust at Q1 in A: 8.8% Poisson, 10.3% NB, 10.3% realized) but its test-season gain is within one to two standard errors.

**Assists** (prior mean 4+; 3,704 legs in A, 671 in B; shares 0.288 / 0.535 / 0.805; Poisson):

| Model | Q1, A | Q1, B | Half, A | Half, B | Q3, A | Q3, B |
|---|---|---|---|---|---|---|
| Linear pace | .1330 / .4737 | .1254 / .4634 | .0815 / .2727 | .0818 / .2737 | .0486 / .1635 | .0481 / .1633 |
| Pregame only | .0917 / .3256 | .0793 / .2825 | .0883 / .3166 | .0770 / .2756 | .0625 / .2430 | .0478 / .1943 |
| τ = 4 (chosen on A at Q1 and half) | .0782 / .2682 | .0653 / .2232 | .0615 / .2102 | .0567 / .1900 | .0431 / .1481 | .0404 / .1426 |
| τ = 8 | .0784 / .2685 | .0651 / .2225 | .0615 / .2104 | .0561 / .1885 | .0430 / .1479 | .0399 / .1416 |
| τ = ∞ | .0788 / .2698 | .0654 / .2229 | .0618 / .2115 | .0556 / .1876 | .0430 / .1478 | .0394 / .1407 |

Same shape. A single τ = 8 across stats loses nothing measurable.

**Points, indicative only** (prior mean 12+; 7,605 legs in A, 1,197 in B; shares 0.266 / 0.515 / 0.781; NB): linear pace .1344 / .4594 (A) and .1475 / .5124 (B) at Q1 against .0930 / .3178 and .1054 / .3554 for τ = 8, k = 8. At half and Q3 the best A cell is τ = 8, k = 4 (.0784 / .2659 and .0605 / .2098; B .0836 / .2829 and .0703 / .2540). One warning: at Q3 the points model predicts 8.3% busts where 9.0% (A) and 10.6% (B) happened. Late points run hotter than the clock share implies (intentional fouling, overtime). That gap needs the overtime term of §3.5 and a clean points parser before points legs are scored.

### 2.4 Reliability of the rebound model

Pooled over the three checkpoints, τ = 8 with NB:

| Predicted bust | A: n | A: predicted | A: actual | B: n | B: predicted | B: actual |
|---|---:|---:|---:|---:|---:|---:|
| under 5% | 10,313 | 1.5% | 1.7% | 1,680 | 1.6% | 1.3% |
| 5–15% | 4,440 | 8.9% | 9.4% | 749 | 8.9% | 8.3% |
| 15–30% | 1,792 | 21.0% | 20.4% | 325 | 21.0% | 21.5% |
| 30–50% | 907 | 38.1% | 38.5% | 160 | 37.9% | 35.6% |
| 50–75% | 458 | 62.5% | 57.0% | 75 | 63.8% | 58.7% |
| 75%+ | 135 | 83.5% | 77.8% | 26 | 83.8% | 84.6% |

Up to 50% the model is within a point in the fit season and within 2.3 points in the test season. Above 50% it overstates bust by about 5 points in both seasons' 50–75% bucket. The same shows by distance to bust: one rebound from bust, predicted 75.7% against 70.6% actual (A, n = 194) and 76.1% against 72.7% (B, n = 44); two away, 48.5% against 41.3% (A, n = 361) and 50.0% against 53.3% (B, n = 45).

For a NO holder this error leans toward selling too early. It is the reason for the monotone recalibration step in §3.6 and for the wider uncertainty assigned to high bust probabilities.

### 2.5 The brief's example: 8 rebounds in Q1 on a 14+ NO

All player-games in both seasons, no prior required:

| Q1 rebounds | n | Mean final | Mean after Q1 | Finished 14+ | 95% interval | Finished 12+ | Finished 10+ |
|---|---:|---:|---:|---:|---|---:|---:|
| 4 | 1,167 | 9.1 | 5.1 | 9.7% (113) | 8% to 11% | 21.7% | 40.3% |
| 5 | 428 | 10.7 | 5.7 | 21.0% (90) | 17% to 25% | 36.7% | 59.1% |
| 6 | 143 | 12.6 | 6.6 | 34.3% (49) | 27% to 42% | 61.5% | 81.1% |
| 7 | 63 | 13.3 | 6.3 | 42.9% (27) | 31% to 55% | 66.7% | 90.5% |
| 8+ | 19 | 18.1 | 9.7 | 89.5% (17) | 69% to 97% | 100% | 100% |

Radar price for the same leg (bust at 14, τ = 8, NB k = 20), with the two naive answers beside it:

| Prior mean | Pregame bust | Q1: 4 reb | Q1: 6 reb | Q1: 8 reb | Linear pace at 4 / 6 / 8 |
|---:|---:|---:|---:|---:|---|
| 8 | 6.2% | 10.9% | 29.1% | 57.8% | 62% / 99% / 100% |
| 10 | 17.7% | 23.6% | 47.0% | 73.7% | 62% / 99% / 100% |
| 12 | 33.9% | 38.8% | 63.0% | 84.4% | 62% / 99% / 100% |

- Eight rebounds in a quarter is a real emergency for a 14+ NO: the leg goes from about 82% to hit to about 26% for a 10-a-night rebounder. It is a failing leg under CLA-005 §5.1.
- Six rebounds is a coin flip for that player, not a lost leg. Linear pace calls it lost.
- The 8+ row is 19 games, and some of them had more than 8. The model's 74% to 84% for 10-to-12-rebound players sits inside that row's interval; the empirical 89% should not be quoted as the price.

### 2.6 Later checkpoints for the same leg

| Prior mean | Half: 8 reb | Half: 10 | Half: 12 | Q3: 11 reb | Q3: 12 | Q3: 13 |
|---:|---:|---:|---:|---:|---:|---:|
| 8 | 22.7% | 56.7% | 90.2% | 29.0% | 55.3% | 84.0% |
| 10 | 36.5% | 70.2% | 94.6% | 39.2% | 65.2% | 88.9% |
| 12 | 50.0% | 80.1% | 97.0% | 48.8% | 73.0% | 92.2% |

Values above 50% carry the overstatement measured in §2.4 until the recalibration step is fitted.

### 2.7 Alarm replay on event times (2026-27, out of sample)

Method: for each of the 1,011 open rebound legs, walk the player's rebounds in order with their game clock and wall-clock stamps. At each rebound recompute the bust chance with frozen parameters (τ = 8, Poisson, exposure clock linear inside quarters through the A shares). The alarm fires at the first rebound where the chance reaches θ while the leg is still alive. A bust is the rebound that reaches K. 98 legs bust.

| Alarm level θ | Legs alarmed | Share of legs | Busts caught first | Recall | Precision | Median lead, game min | Median lead, wall-clock min (middle half) | Median game minute of alarm |
|---:|---:|---:|---:|---:|---:|---:|---|---:|
| 10% | 627 | 62% | 97 | 99% | 15% | 37.6 | 110 (89 to 121) | 3.6 |
| 20% | 410 | 41% | 96 | 98% | 23% | 32.3 | 99 (67 to 117) | 5.0 |
| **30%** | 305 | 30% | 94 | 96% | 31% | 24.2 | 77 (35 to 106) | 10.6 |
| **50%** | 166 | 16% | 79 | 81% | 48% | 15.4 | 45 (18 to 79) | 22.9 |

- Precision at first crossing tracks the threshold (31% at 30%, 48% at 50%), which is what a calibrated probability should do.
- A 10% alarm is noise: the base rate is 9.7%.
- Recommended levels: **WATCH at 30%, ALARM at 50%.** At ALARM, a quarter of caught busts had under 18 wall-clock minutes of warning and 19 of 98 gave none. Sales take about 3.55 seconds from accept to fill, but 18 of 21 Dec 25 cash-out requests got no quote at all (CLA-005 §1.4 [V]), so lead time measured in tens of minutes is the useful scale.
- Across these intervals a game minute cost about three wall-clock minutes, halftime and stoppages included.

### 2.8 Foul trouble

Cohort: prior scoring mean of 10+ points. "Ratio" is actual rest-of-game production divided by the prior expectation for the remaining share of the game.

| Checkpoint | Fouls | A: n | A: fouled out | A: points ratio | A: rebound ratio | A: foul ratio | B: n | B: fouled out | B: points ratio | B: rebound ratio |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| End Q1 | 0 | 6,163 | 0.6% | 0.98 | 0.99 | 0.96 | 938 | 1.1% | 1.06 | 1.05 |
| End Q1 | 1 | 2,965 | 1.5% | 0.98 | 0.98 | 0.91 | 530 | 1.9% | 1.03 | 0.94 |
| End Q1 | **2** | 591 | 3.2% | 0.98 | 1.00 | 0.73 | 96 | 3.1% | 0.91 | 0.88 |
| End Q1 | 3+ | 24 | 4.2% | 0.88 | 1.07 | 0.55 | 2 | 0% | 0.87 | 0.99 |
| Half | 0–1 | 7,248 | 0.5% | 0.97 | 0.98 | 0.96 | 1,131 | 0.6% | 1.06 | 1.00 |
| Half | 2 | 1,928 | 2.3% | 0.99 | 0.99 | 0.91 | 326 | 2.8% | 0.99 | 0.93 |
| Half | **3** | 540 | 3.0% | 1.03 | 1.05 | 0.69 | 103 | 6.8% | 1.03 | 0.93 |
| Half | 4+ | 27 | 14.8% | 0.68 | 0.73 | 0.56 | 6 | 0% | 0.92 | 0.70 |
| End Q3 | 0–2 | 7,680 | 0.3% | 0.98 | 0.98 | 0.95 | 1,208 | 0.4% | 1.09 | 1.03 |
| End Q3 | 3 | 1,535 | 2.0% | 1.01 | 1.05 | 0.93 | 258 | 2.7% | 1.11 | 0.96 |
| End Q3 | **4** | 491 | 7.5% | 0.90 | 0.96 | 0.69 | 91 | 9.9% | 1.01 | 0.94 |
| End Q3 | 5 | 36 | 22.2% | 0.66 | 0.59 | 0.33 | 9 | 22.2% | 1.03 | 0.40 |

Rows "0–1" and "0–2" pool the separate rows of the raw output (weighted by n). Bold rows are the usual coaching thresholds.

- **At the threshold, the leg does not change.** Two fouls in Q1 or three at half leave rest-of-game points and rebounds within a few percent of normal in the fit season. The player sits now and plays later. The test season is noisier (0.88 to 1.03 on 91 to 103 rows).
- **One foul past the threshold is different.** Four by half or five after Q3 cut rest-of-game points to 0.68 and 0.66 and rebounds to 0.73 and 0.59 in the fit season. Three in Q1 cut points to 0.88 and did not cut rebounds (1.07). These states are rare: 24, 27 and 36 of about 9,700 player-games at the three checkpoints.
- **Foul-out risk by state** matches CLA-021 §5.3 and CoS-061: about 3% with two in Q1, 3% to 7% with three at half, 7.5% to 10% with four after Q3, 22% with five after Q3.
- **Players in foul trouble foul less afterwards** (0.69 to 0.73 of expectation at the thresholds, 0.33 with five), the caution-plus-bench effect CLA-021 requires the foul chain to reproduce. A plain Poisson foul-out estimate is too high.
- These ratios condition on having played enough to foul, which biases them upward. The stint-based version (CLA-021 T5 and T6) removes that. The qualitative split between the two tiers is large enough to survive it.

Consequence for the cash-out engine: a threshold foul on a YES leg's player is not a reason to sell, and on a NO leg's player it is not a reason for comfort.

### 2.9 Exits (injury, illness, ejection)

**Play text is not a source.** Across the 344 games of 2026-27, a search for "injur", "leaves the game", "helped off" and "locker room" in play text matched nothing. Twenty plays had type "Ejection". The capture logger's `injury_ejection_play_flags` field can therefore see ejections only.

**Absence is the signal.** Cohort: starters with a prior mean of 28+ minutes (5+ prior games) in games within 15 points after three quarters: 1,108 player-games, 3,035 off-floor stints starting before the fourth quarter. A stint ends at the next substitution in or any later play by the player.

| Off the floor for at least (game minutes) | Stints | Never returned | Share never returning |
|---:|---:|---:|---:|
| 6 | 735 | 27 | 3.7% |
| 8 | 271 | 27 | 10.0% |
| 9 | 138 | 27 | 19.6% |
| **10** | 86 | 27 | 31.4% |
| 11 | 50 | 27 | 54.0% |
| **12** | 35 | 27 | 77.1% |
| 14 | 27 | 24 | 88.9% |

- 27 player-games (2.4%) ended with a pre-fourth-quarter exit and no return: 2 in Q1, 3 in Q2, 22 in Q3. None had five or more fouls. Mean minutes shortfall against the player's prior mean: 11.7; 23 of 27 lost six minutes or more.
- Stints that began in the first 20 game minutes: 26 lasted 10+ game minutes and 4 never returned; 6 lasted 12+ and 4 never returned.
- Of 25 player-games with a 10+ minute shortfall in this cohort, 18 contained such a no-return exit. The other 7 are fourth-quarter exits or reduced roles, which this rule does not see.
- The cause is not identified. A no-return in Q3 can be an injury, an illness, or a coach's choice. For a leg the effect is the same.
- Cost of waiting: 10 game minutes is roughly 30 wall-clock minutes. The market will usually know first from broadcast and beat reporters. The radar's job here is to stop OV-1 treating a leg as live production when the player has gone, and to set the Protected Pick half-state (§3.7), not to beat the news.

### 2.10 Game-level win probability and game states

Quarter line scores: 1,233 games (A), 344 (B). Home teams won 55.5% (A) and 50.9% (B). Overtime: 4.4% in both.

Margin model with no team-strength term, P(home wins) = Φ((d + h·τ_g) / (σ·√τ_g)) with lead d, fraction of regulation left τ_g, home edge h:

| Checkpoint | A, best cell (σ = 14.5, h = 2.5): Brier / log loss | B, same parameters | B with h = 0 |
|---|---|---|---|
| End Q1 | .2170 / .6234 | .2403 / .6861 | .2372 / .6766 |
| Half | .1713 / .5120 | .1735 / .5287 | .1725 / .5247 |
| End Q3 | .1266 / .3888 | .1265 / .3892 | .1257 / .3862 |

- σ = 14.5 was the edge of the grid (10 to 14.5), so it is a bound, not an estimate. Without a pregame spread the scale absorbs team strength.
- At the end of Q1 the formula barely beats a coin flip out of sample (.240 against .250). The frozen `clock_emp_v1` lost to the Kalshi ask by +.0454 Brier on 33 forward games (`LIVE_LEG_STATUS.md:18` [V]).
- **Design decision:** game-line legs keep the Kalshi price as `q_state`'s anchor. The margin model is used for derived states only.

Derived states the market does not quote:

| State | A | B |
|---|---|---|
| Lead of 15+ after Q3: final margin still 15+ | 74.2% of 415 | 72.9% of 107 |
| Lead of 15+ after Q3: leader wins | 98.8% | 99.1% |
| Lead of 20+ after Q3: final margin still 15+ | 88.9% of 235 | 83.3% of 66 |
| Within 5 after Q3: game goes to overtime | 8.2% of 355 | 8.7% of 104 |

### 2.11 Feed timing

From the Dec 25 capture file [V][C]: 884 in-game NBA rows on 5 games. Seconds between consecutive rows for a game: median 45, 90th percentile 46, one gap of 647. Age of the newest play when fetched: median 57 seconds, 90th percentile 251, above 120 seconds on 28% of rows (this includes timeouts, quarter breaks and halftime, so it is an upper bound on feed lag). A stat event is therefore visible to the radar about one to two minutes after it happens.

The same ESPN summary call returns `boxscore.players` and `plays` [V]. The logger keeps team fouls, a possession estimate and flag counts, and discards the player lines (`capture/README.md` [V]; CLA-005 §1.5). Seventeen capture days are on disk, none with player state.

## 3. Radar specification: PTB-1 [H]

### 3.1 Notation

| Symbol | Meaning |
|---|---|
| i, m | Player and stat (rebounds, assists, points, threes, steals, blocks) |
| t, e_t | Decision time and elapsed regulation seconds |
| x_t | Stat banked by t, from plays stamped ≤ t |
| L, side | Leg line and side. YES wins if final ≥ L. NO busts if final ≥ L |
| r_t | Distance: L − x_t (events still needed for YES, events until bust for NO) |
| μ0 | Pregame expected final stat. Source order: served model mean frozen at tip; else the player's prior-games mean |
| s_m(e) | Exposure clock: expected share of the stat produced by elapsed time e |
| τ, k_m | Prior weight in games; negative binomial size |
| M_t | Team margin from the player's side |
| F_t | Personal fouls on the player |
| a_t | Consecutive game seconds the player has been off the floor |

### 3.2 Exposure clock

v1, league shares by stat, linear inside each quarter through the quarter-end values fitted on the prior season:

| Stat | End Q1 | Half | End Q3 | Source |
|---|---:|---:|---:|---|
| Rebounds | 0.273 | 0.527 | 0.781 | §2.3 [C] |
| Assists | 0.288 | 0.535 | 0.805 | §2.3 [C] |
| Points | 0.266 | 0.515 | 0.781 | §2.3 [C], parser caveat |
| Personal fouls | 0.209 | 0.460 | 0.738 | §2.8 [C] |

In overtime s = 1 and the remainder is the overtime term of §3.5. v2 (ticket R6) replaces league shares with the player's expected remaining minutes from stint tables.

### 3.3 Remaining mean

```
μ_base = (1 − s) · (μ0·τ + x_t) / (τ + s),     τ = 8
μ_rem  = μ_base · g_foul · g_exit · g_blow + μ_ot
```

Every g defaults to 1. A g below 1 is applied to the mean only where §2 measured it; elsewhere the modifier widens the uncertainty and sets a flag (§3.5).

### 3.4 Leg probability

```
R ~ NB(mean μ_rem, size k_m(s))            # Poisson when k is unset
P(final ≥ L) = 1                           if r_t ≤ 0
             = 1 − Σ_{j=0}^{r_t − 1} pmf_R(j)   otherwise
q_state(YES) = P(final ≥ L);   q_state(NO) = 1 − P(final ≥ L)
pmf_R(0) = (k/(k + μ))^k;   pmf_R(j+1) = pmf_R(j) · (j + k)/(j + 1) · μ/(k + μ)
```

Dispersion defaults: rebounds k = 20 for s < 0.40, 10 for 0.40 ≤ s < 0.65, 5 after; assists Poisson; points k = 8 before s = 0.40 and 4 after (indicative). All chosen on 2025-26.

### 3.5 Modifiers

| Modifier | Trigger | Effect on μ_rem | Effect on uncertainty | Evidence |
|---|---|---|---|---|
| Foul, tier 1 | F_t ≥ period + 1 (2 in Q1, 3 in Q2, 4 in Q3, 5 in Q4) | None | +0.10 logit | §2.8: ratios 0.90–1.05 |
| Foul, tier 2 | F_t ≥ 3 in Q1, ≥ 4 before half, ≥ 5 before Q4, or 5 with over 6:00 left | g_foul = 0.70 | +0.25 | §2.8: 0.59–0.88 except Q1 rebounds, 24 to 36 rows per state |
| Foul-out atom | Any state with F_t ≥ 2 | Mixture: with probability π_fo(F_t, checkpoint) the remainder is cut at the expected foul-out time | included above | π_fo from §2.8: 3% / 3–7% / 7.5–10% / 22% |
| Exit, watch | Starter (μ_min ≥ 28), a_t ≥ 10 game min, \|M_t\| < 15, before Q4 | Mixture: 0.31 × 0 + 0.69 × μ_base | +0.40 | §2.9 |
| Exit, alarm | Same with a_t ≥ 12, or an Ejection play for the player | Mixture: 0.77 × 0 + 0.23 × μ_base (ejection: 1.0 × 0) | +0.40 | §2.9 |
| Blowout | \|M_t\| ≥ 15 at or after the end of Q3 | **None in v1** | +0.25 | Persistence 73–74% (§2.10). Mean shifts for blowouts have failed four times (CLA-021 §11); retention multipliers of CLA-021 §7.4 stay [P] until its D3 passes |
| Garbage time | Repo rule: Q4, ≤ 6:00, \|M_t\| ≥ 20 (`live_state.py`, as described in CLA-005 §1.5) | None in v1 | +0.25 | As above |
| Overtime | Regulation not over | μ_ot = P(OT \| M_t, e_t) · (5/48) · μ0 | none | P(OT) 4.4% overall, 8–9% when within 5 after Q3 (§2.10) |

For a mixture the leg probability is the weighted sum of the two branch probabilities, not the probability at the mixed mean.

### 3.6 Recalibration and uncertainty

- **Recalibration.** A monotone map fitted walk-forward on (predicted, outcome) pairs per stat and side, applied after §3.4. Until fitted, the identity. §2.4 says it will pull bust chances above 50% down by about 5 points.
- **sigma_logit.** σ = √(σ_cal² + σ_mod² + σ_age²), where σ_cal = 0.15 for a bust chance under 50%, 0.25 for 50–75%, 0.40 above (the §2.4 errors expressed in logits); σ_mod is the largest active modifier term from §3.5; σ_age = 0.25 when the newest play is more than 120 seconds old during live play, else 0.
- **Staleness.** Player state older than 180 seconds while the game clock is running: `q_state` is null and the leg falls back to the market price. This is stricter than silence.

### 3.7 Flags and levels

The flag names are the fixed list of CLA-064 §4.3. Each flag carries `level` (`watch` or `alarm`), `since_ts` and one line of evidence.

| Flag | watch | alarm |
|---|---|---|
| `outlier_pace` | P(NB(s·μ0, k) ≥ x_t) ≤ 0.05 with x_t ≥ 3 (NO side); mirrored lower tail after s ≥ 0.25 (YES side). Descriptive only | Bust chance (NO) or miss chance (YES) ≥ 0.50 |
| `one_from_bust` | r_t = 2 with bust chance ≥ 0.15 | r_t = 1 with bust chance ≥ 0.15 (CLA-005 §5.1 fragile definition) |
| `foul_trouble` | Tier 1 | Tier 2 |
| `injury_exit` | Exit, watch | Exit, alarm |
| `blowout` | \|M_t\| ≥ 15 at or after end of Q3 | \|M_t\| ≥ 20 at or after end of Q3 |
| `garbage_time` | — | Repo rule met |

Additional leg-level outputs:

- `pace_level`: `none`, `watch` (bust chance ≥ 0.30) or `alarm` (≥ 0.50), with the §2.7 precision and lead time attached to the card text.
- `player_half_state` for Protected Pick legs (CLA-064 §4.1): `not_entered`, `in_first_half`, `exited_first_half`, `entered_second_half`, derived from substitutions and plays. The radar is the only component that reads substitutions, so it owns this field.
- `failing_confirmed`: true when `q_state` ≤ 0.60 on two consecutive cycles with fresh player state. This is the "confirmed by the state model" input of CLA-005 §5.1.

### 3.8 Game-line legs

- `q_state` for moneyline, spread and total legs is null in v1 (market price used) unless a registered live rule has passed the `LIVE_LEG_STATUS.md` gate for that cell.
- The radar still emits per game: `p_blowout_persist` (table of §2.10 until CLA-021 T2 delivers the fitted margin model), `p_ot`, `espn_wp_home` as logged, and the two game flags.

### 3.9 What the radar must never do

1. Call any Kalshi write endpoint, including RFQ probes.
2. Return a sell label or set `cash_out`.
3. Move a leg by more than the CLA-005 §3.3 cap. The cap is applied by OV-1, and the radar reports the uncapped `q_state` so the tape can score it.
4. Shift a mean on evidence marked [P].

### 3.10 Example card line

```
Leg: Player X under 14 rebounds (NO).  WATCH -> ALARM
Has 8 after one quarter. Normal night: 10.
Bust chance 74% (pregame 18%). Raw pace says 100%; raw pace is wrong about half the time here.
Players with 8+ in a quarter finished 14+ in 17 of 19 games.
Typical warning before a bust at this level: 45 minutes of real time.
This leg is failing. Rule P6 may apply if the offer is in the payday zone.
```

## 4. Schemas [H]

### 4.1 Logger extension `player_live_v1` (one block per game per cycle, appended to the capture row)

```
player_state_ts        UTC of the summary fetch
last_play_wallclock    newest play stamp in the summary
players[] {
  athlete_id, team_abbr, starter (bool), on_floor (bool | null),
  min (box, may lag), pts, reb, ast, tpm, stl, blk, tov, pf,
  last_sub_out_elapsed_s, last_sub_in_elapsed_s, last_play_elapsed_s,
  ejected (bool)
}
plays_tail[] { seq, period, clock, type, athlete_ids[], wallclock }   # plays since the previous cycle
```

Source: the ESPN summary response the logger already downloads. No new requests.

### 4.2 Radar output `radar_state_v1` (one record per open leg per cycle)

```
ts_utc, slate_date_et, radar_version, params_hash
leg {ticker, side, game_id, athlete_id, stat, line}
obs {elapsed_s, period, clock_sec, x, need, pf, on_floor, absent_s, margin, state_age_s, play_age_s}
prior {mu0, mu0_source, mu_min, K_proxy}
model {s, mu_base, g_foul, g_exit, g_blow, mu_ot, mu_rem, k, p_raw, p_recal}
q_state, sigma_logit
flags[] {name, level, since_ts, evidence}
pace_level, failing_confirmed, player_half_state
game {p_blowout_persist, p_ot, espn_wp_home}
```

These fields fill `legs[].q_state`, `sigma`, `flags[]` and `features{}` of the CLA-005 §8.1 and CLA-064 §4.1 tape records. Nothing else in those records changes.

### 4.3 Parameter file `ptb1_params.json` (frozen, hashed)

```
version, fit_through_slate_et, source_files[] {path, sha256}
shares {stat: [q1, half, q3]}
tau, dispersion {stat: [[s_lo, s_hi, k], ...]}
foul {tier2_g, pi_fo {checkpoint: {fouls: p}}}
exit {watch_min, alarm_min, p_no_return {watch, alarm}, starter_min_floor, margin_cap}
blowout {margin_watch, margin_alarm, persist_table}
ot {p_overall, p_within5_q3}
recal {stat: {side: [[p_in, p_out], ...]}}
thresholds {pace_watch, pace_alarm, stale_s}
```

### 4.4 Replay result rows `ptb1_eval.jsonl`

```
design_id, fold_id, params_hash, stat, side, checkpoint | "event",
n, n_games, bust_rate, brier, logloss, mean_p,
vs {baseline_id, d_brier, d_brier_se, d_logloss, d_logloss_se, ci_method},
alarm {theta, alarms, busts, caught, lead_game_med, lead_wall_med, lead_wall_q1, lead_wall_q3}
```

## 5. Leak-free walk-forward test designs [H]

### 5.1 Rules common to every design

1. **Prefix only.** A value at time t reads plays and box values stamped ≤ t. The replay feeds plays in sequence order and never opens the final box.
2. **Priors from the past.** μ0, μ_min and K use games that ended before the slate's first tip. When the served model mean is used, it is the value frozen at tip, never a regenerated one (the repo has `pregame_freeze.py`; its output format was not checked here).
3. **Parameters from earlier folds.** Everything in `ptb1_params.json` for slate D is fit on slates whose games ended before D's first tip.
4. **Embargo.** One ET slate between the last fit slate and the first test slate.
5. **Clusters.** Intervals are clustered by game and, separately, by slate date; the wider one is reported. Bootstrap B ≥ 2,000.
6. **First observation.** Each leg contributes one row per checkpoint, or one first-crossing row per alarm level.
7. **Multiplicity.** One family per design, Benjamini–Hochberg at q = 0.05, Holm reported beside it.
8. **Canary.** A record dated in the future is injected into every run; any change in any output fails the run (CLA-064 §4.4).
9. **Placebo.** Re-run with each player's in-game counts swapped with another of his games. The gain over "pregame only" must vanish.
10. **Hash before scoring.** The parameter file and the metric list are hashed and committed before a confirmatory fold is opened.

### 5.2 Fold calendar

| Fold | Fit | Test | Status |
|---|---|---|---|
| DEV-1 | 2025-26 | 2026-27, Nov 6 – Dec 25 | Used in this report. Development from now on |
| WF-m | Expanding, through the end of month m − 1 | Month m, 2025-12 to 2026-04 and 2026-11 to 2026-12 | Development (re-run of §2 in Python with all stats) |
| **CONF-1** | 2025-26 plus 2026-27 through Dec 25, frozen and hashed | Slates from **Dec 27 2026**, until 150 games | Confirmatory, one look |
| CONF-2 | Refit after CONF-1 | Next 150 games | Confirmatory |

Add 2023-24 and 2024-25 from `nba_landmarks.parquet` (FBQ-028) to the fit set where the fields match; they were not readable in this runner.

### 5.3 Designs

| ID | Question | Sample and unit | Arms | Primary metric | Pass rule |
|---|---|---|---|---|---|
| **D1** | Is the landmark probability calibrated and better than the naive answers? | Open legs at Q1, half, Q3; real Kalshi rung grids where a ladder file exists, proxy rungs otherwise; all six stats; both sides | Linear pace; pregame only; τ = ∞; PTB-1 raw; PTB-1 recalibrated | Paired Brier and log loss | PTB-1 beats linear pace and pregame with 95% bounds above zero in every stat × checkpoint cell with ≥ 300 legs; every reliability bucket with n ≥ 100 within 3 points |
| **D2** | Does the event-time alarm give usable warning? | Every open leg walked play by play with wall-clock stamps (2026-27 onward) | θ in {0.30, 0.50}, frozen | Recall, precision, wall-clock lead | Precision at first crossing within 8 points of θ; ALARM recall ≥ 70%; median wall-clock lead ≥ 20 minutes |
| **D3** | Do the two foul tiers behave as specified? | Player-quarters from stint tables (CLA-021 T5), both sides | No foul term; tier-2 multiplier; full foul chain (CLA-021 §7.3) | Brier on legs with F_t ≥ 2; minutes shortfall error | Tier 1 shows no mean effect (ratio interval contains 1); tier-2 arm beats no-foul arm on its own subset or is dropped |
| **D4** | Does the absence clock detect exits without drowning in false alarms? | Off-floor stints of starters, non-blowout | Watch at 9, 10, 11; alarm at 11, 12, 13 game minutes (fit fold chooses once) | Share never returning; share of 10+ minute shortfalls caught; false alarms per 100 games | No-return share at watch ≥ 25% and at alarm ≥ 65% out of sample; ≤ 8 false alarms per 100 games |
| **D5** | Does the radar add anything to the Kalshi live leg price? | First-observation live prop legs with a two-sided book ≤ 6 cents wide and ≤ 60 s old, from the shadow tape | Market mid; PTB-1; capped blend (CLA-005 §3.3) | Brier and log loss minus the market | The `LIVE_LEG_STATUS.md` rule: game-clustered 90% upper bound below zero on ≥ 30 games and 150 legs for PTB-1 to be called a model. For the blend, CLA-005 gate G2 (upper bound ≤ +0.002 on ≥ 1,000 legs) |
| **D6** | Does the radar improve OV-1's decisions? | CLA-064 simulator, Tracks A, B and W, same tape and seeds | OV-1 with radar null; OV-1 with PTB-1; OV-1 with linear pace (negative control) | Premature sales; declined-then-lost dollars; change in expected log wealth | PTB-1 arm has no more premature CASH OUT labels than the null arm, and the linear-pace arm has more than both (control must fail) |
| **D7** | Does the market itself over-react to pace? | Tape legs where `outlier_pace` is on and the Kalshi mid implies a bust chance above PTB-1 by ≥ 10 points | Hold-to-settlement value at the bid against PTB-1 fair value | Realized hit rate minus bid-implied | Reported only. No trading claim without real fills (FBQ-293 found −26% counterfactual returns once a spread was charged) |

D1 to D4 need only files on disk. D5 to D7 need the shadow tape and therefore ticket R2 and the CLA-005 logger.

### 5.4 Power

- **D1.** At a 10% base rate, 1,000 legs give a standard error near 0.003 on a Brier difference against pregame and 0.008 against linear pace (§2.3). Both effects are 3 to 9 standard errors already. One hundred fifty games per confirmatory fold is enough.
- **Rate updating is not worth another test.** The τ = 8 against τ = ∞ difference is 0.0001 with a standard error of 0.0004 on 1,011 legs. Resolving an effect that size needs about 50 times the sample, roughly eight seasons. Freeze τ = 8.
- **D2.** Ninety-eight busts in about 200 games. A 150-game fold gives about 70 busts and a recall interval of ± 10 points.
- **D4.** About 2.4 no-return exits per 100 starter-games in close games, and about 3.2 qualifying starter-games per game. A 150-game fold gives roughly 12 events; the pass rule is deliberately coarse and D4 should be read on two folds together.
- **D5.** Live prop legs on real tickets are few. 150 first-observation legs resolve only Brier differences near 0.02. The realistic outcome for months is "not worse than the market", which is gate G2, not "better".

## 6. Shadow-mode replay benchmarks

Numbers to reproduce before any forward shadow run, and targets for the forward run.

| # | Benchmark | Development value (§2) | Forward target |
|---|---|---|---|
| B1 | Brier, rebounds NO proxy rungs, Q1 / half / Q3 | .0758 / .0647 / .0495 | Within .005 of development |
| B2 | Gain over linear pace, Q1 Brier | +.0698 ± .0078 | Lower 95% bound > 0 |
| B3 | Gain over pregame, Q1 Brier | +.0112 ± .0030 | Lower 95% bound > 0 |
| B4 | Reliability, buckets under 50% | Within 2.3 points | Within 3 points |
| B5 | Reliability, 50–75% bucket | Over by 5 points | Within 3 points after recalibration |
| B6 | ALARM (50%): recall / precision / median wall-clock lead | 81% / 48% / 45 min | ≥ 70% / 42–58% / ≥ 20 min |
| B7 | WATCH (30%): recall / precision / lead | 96% / 31% / 77 min | ≥ 90% / 22–38% / ≥ 40 min |
| B8 | Share of legs ever at ALARM | 16% | Reported |
| B9 | Exit watch (10 min): share never returning | 31% | ≥ 25% |
| B10 | Exit alarm (12 min): share never returning | 77% | ≥ 65% |
| B11 | Player-state age at decision, live play | Not measurable today (no player block) | Median ≤ 90 s, 95th percentile ≤ 180 s |
| B12 | Cycles with null `q_state` for staleness | — | ≤ 10% of live cycles |
| B13 | Extract accuracy against final box | Rebounds 99.2%, assists 99.5%, points 89.6% | ≥ 99% each |
| B14 | Radar minus Kalshi mid, live prop legs | No data | D5 |

## 7. Implementation tickets

Guardrails on every ticket: research paths only; derived JSON, parquet or pickle inputs; no SQLite open; no recorder, monitor or tracker file edited; no trading endpoint; no commit or push by the worker. "Engine" follows `research/claude_architect/README.md`: Freebuff for data and backtests, OpenCode for implementation.

| # | Pri | Engine | Ticket | Inputs | Output | Done when |
|---|---|---|---|---|---|---|
| R1 | P0 | OpenCode | Player-quarter and event-time tables in Python, replacing the jq prototype. Points from score deltas, not text. Add threes, steals, blocks, turnovers, on-floor intervals | `summary_slim/*.json`, `raw/nba_v2/summary/*.json` | `ptb1_player_quarter.parquet`, `ptb1_events.parquet`, tests | B13 at ≥ 99% for every stat; reproduces the §2.2 and §2.5 rebound tables within rounding; shares CLA-021 T5 output if that ticket lands first |
| R2 | P0 | Owner decision, then OpenCode | Add the `player_live_v1` block (§4.1) to the capture logger's rows | The ESPN summary response already fetched | Extra fields in `capture/YYYY-MM-DD.jsonl` | Owner approves in writing; request count per cycle unchanged; a day of rows passes a schema test; B11 measurable |
| R3 | P0 | OpenCode | `ptb1` pure-function library: exposure clock, remaining mean, NB tail, mixtures, flags, sigma | §3, §4.3 | `research/live_tracker/cashout_shadow/ptb1.py` (new file) + tests | Appendix B values within 0.001; same input gives same output; no I/O inside the functions |
| R4 | P0 | Freebuff | D1 on WF-m folds, all stats and both sides, with bootstrap intervals, placebo and canary | R1, R3 | `ptb1_eval.jsonl`, report | §2.3 reproduced within rounding for rebounds and assists; blind recompute matches; failures logged to `NEGATIVE_RESULTS.md` |
| R5 | P0 | Freebuff | D2 event-time alarm replay with wall clocks, levels frozen at 0.30 and 0.50 | R1, R3 | Alarm rows in `ptb1_eval.jsonl` | B6 and B7 reproduced; lead-time distribution by quarter of alarm |
| R6 | P1 | Freebuff | Exposure clock v2 from stints: expected remaining minutes by role, margin state and fouls. Fit the overtime term | R1, CLA-021 T5/T6 | `ptb1_params.json` v2 | Beats v1 on D1 log loss with a 95% bound above zero, or v1 stays |
| R7 | P1 | Freebuff | D3 foul tiers and foul-out atom on stint data | R1, CLA-021 T6 | Foul block of the parameter file | §5.3 D3 pass rule; tier-2 multiplier with interval |
| R8 | P1 | Freebuff | D4 absence detector; include Q4 exits and the first-half Protected Pick case | R1 | Exit block of the parameter file | §5.3 D4 pass rule; `player_half_state` agrees with a hand check on 20 games |
| R9 | P1 | Freebuff | Monotone recalibration maps per stat and side, walk-forward | R4 | `recal` block | B5 |
| R10 | P1 | OpenCode | Radar step in the shadow package: reads capture rows with the player block, writes `radar_state_v1`, fills the tape fields | R2, R3, CLA-005 Phase 1 logger | Shadow writer + tests | T25 of CLA-005 still passes (shadow cannot sell); stale-state rule tested; canary test |
| R11 | P1 | Freebuff | Freeze and hash CONF-1; run it once after 150 games | R4–R9 | Preregistration file, CONF-1 report | Hash committed before the first confirmatory slate is opened |
| R12 | P2 | Freebuff | D6 in the CLA-064 simulator: radar null, PTB-1, linear-pace control | R10, CLA-064 T2 | Frontier rows | Control arm fails as predicted; premature-sale counts reported |
| R13 | P2 | Freebuff | D5 and D7 once ≥ 150 live prop legs with good books are on the tape | Shadow tape | Report against the `LIVE_LEG_STATUS.md` rule and gate G2 | Single preregistered run |
| R14 | P2 | Freebuff | Game states: replace the §2.10 table with the fitted margin model of CLA-021 T2; score `p_ot` and `p_blowout_persist` | CLA-021 T2 | Blowout and overtime blocks | Brier of both state probabilities reported by checkpoint |
| R15 | P3 | Freebuff | Ports: NHL shots on goal (period shares, time on ice), NFL receptions and yards (drive clock), NCAAB (no play feed in capture today) | `data/raw/nhl_box`, `nfl_week_*.csv`, `data/cbb/summaries` | One scoping note per sport with a D1-style table | Each note states whether a player-level in-game feed exists; no model is built without one |

Order: R1 → R3 → R4 and R5 in parallel → R9 → R11. R2 is independent and gates R10, R12, R13. R6 to R8 follow CLA-021 T5.

## 8. Do not build, do not retest

1. **Linear or lightly shrunk pace as a probability** (τ < 2). Loses to the pregame number out of sample (§2.3; FBQ-028, FBQ-293, FBQ-361 agree on earlier seasons).
2. **In-game rate updating beyond τ = 8.** Not resolvable below about eight seasons of data (§5.4).
3. **Mean shifts for blowouts or pregame foul risk.** Already negative four and two times (CLA-021 §11 items 1 and 6).
4. **Injury detection from ESPN play text.** The text does not exist (§2.9).
5. **Plain Poisson foul-outs.** Overstates by 2.4× (CLA-021 §5.3) and ignores the 0.69–0.73 post-trouble foul rate (§2.8).
6. **A margin-and-clock win probability as a replacement for the Kalshi game price.** Lost forward on 33 games; no better here without team strength (§2.10).
7. **Momentum or run features.** Kalshi price-path momentum is closed (`NEGATIVE_RESULTS.md:3455-3457`); CLA-005 §3.2 keeps in-game runs out of probabilities until a separate preregistered test.

## 9. Risks and what was not verified

- **Proxy rungs.** Results are on P90-based ceilings, not on Kalshi's actual ladders or prices. Real NO legs on tickets sit further out (for example 14+ on a 10-rebound player), where counts are thinner and the tail shape matters more. R4 must score real rung grids.
- **Selection on the test season.** τ, shares and dispersion were fixed on 2025-26, but the alarm levels (0.30, 0.50) and the exit thresholds (10, 12) were chosen after seeing 2026-27. They are development choices until CONF-1.
- **Points.** The text parser disagrees with the box on 10% of player-games. No points number here should be reused.
- **Missing zero-event games.** A player-game with no recorded play is absent from the extract, which slightly inflates prior means for low-usage players. The cohorts used (5+ rebounds, 4+ assists) are barely affected.
- **Substitution data.** Period-start lineup changes appear as substitution plays in the files checked, but no systematic audit against box minutes was run. R1 owns that check (CLA-021 T5 acceptance: ≥ 99.5% of player-games within one minute).
- **Foul ratios** are confounded by minutes played before the checkpoint (§2.8).
- **Exit causes** are not labelled. The 27 no-return cases mix injuries, illness and coaching choices.
- **Feed lag** was measured on one evening and includes stoppages.
- **Prior means.** The prototype uses a same-season running mean. The served model mean frozen at tip should be better; that was not testable here.
- **Standard errors** are cluster-robust by game, not by date, and not bootstrapped.
- **Kalshi settlement rules** for overtime and did-not-play cases were not read (same open item as CLA-005 §13).
- **Other sports** were not analysed.
- **External facts.** Web access is withheld in this runner; nothing here depends on an outside source.

## Appendix A: formulas

```
Exposure clock      s_m(e): linear through (0, 0), (720, s1), (1440, s2), (2160, s3), (2880, 1)
Remaining mean      μ_base = (1 − s)(μ0·τ + x)/(τ + s);   weight on tonight's rate = s/(τ + s)
Linear pace         μ_lin = x(1 − s)/s                     (τ → 0; not used)
NB tail             P(R ≥ r) = 1 − Σ_{j<r} pmf(j);  pmf(0) = (k/(k+μ))^k;  pmf(j+1) = pmf(j)(j+k)/(j+1) · μ/(k+μ)
Mixture             P = π·P(R ≥ r | μ = 0) + (1 − π)·P(R ≥ r | μ = μ_base·g)
Overtime            μ_ot = P(OT | M, e)·(5/48)·μ0
Outlier test        P(NB(s·μ0, k) ≥ x) ≤ 0.05
sigma               σ = sqrt(σ_cal² + σ_mod² + σ_age²)
Margin model        P(home wins) = Φ((d + h·τ_g)/(σ_g·sqrt(τ_g)))   (derived states only)
Cluster-robust SE   se² = G/(G − 1) · Σ_g (D_g − n_g·d̄)² / N²,  D_g = Σ of paired loss differences in game g
Wilson interval     (p̂ + z²/2n ± z·sqrt(p̂(1 − p̂)/n + z²/4n²)) / (1 + z²/n)
```

## Appendix B: reference values for fixtures [C]

Bust at 14 rebounds, τ = 8. Columns: remaining mean, linear-pace remaining mean, bust chance under Poisson, bust chance under NB with k = 20.

| Checkpoint (s) | μ0 | x | Need | μ_rem | Linear μ | Poisson | NB20 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Q1 (0.273) | 8 | 4 | 10 | 5.976 | 10.652 | 0.082 | 0.109 |
| Q1 | 8 | 8 | 6 | 6.327 | 21.304 | 0.605 | 0.578 |
| Q1 | 10 | 2 | 12 | 7.206 | 5.326 | 0.063 | 0.093 |
| Q1 | 10 | 4 | 10 | 7.382 | 10.652 | 0.210 | 0.236 |
| Q1 | 10 | 6 | 8 | 7.557 | 15.978 | 0.484 | 0.470 |
| Q1 | 10 | 8 | 6 | 7.733 | 21.304 | 0.783 | 0.737 |
| Q1 | 12 | 6 | 8 | 8.963 | 15.978 | 0.672 | 0.630 |
| Q1 | 12 | 8 | 6 | 9.139 | 21.304 | 0.893 | 0.844 |
| Half (0.527) | 8 | 8 | 6 | 3.994 | 7.180 | 0.214 | 0.227 |
| Half | 10 | 8 | 6 | 4.881 | 7.180 | 0.363 | 0.365 |
| Half | 10 | 10 | 4 | 4.992 | 8.975 | 0.734 | 0.702 |
| Half | 12 | 12 | 2 | 5.991 | 10.770 | 0.983 | 0.970 |
| Q3 (0.781) | 8 | 11 | 3 | 1.871 | 3.085 | 0.288 | 0.290 |
| Q3 | 10 | 12 | 2 | 2.294 | 3.365 | 0.668 | 0.652 |
| Q3 | 10 | 13 | 1 | 2.319 | 3.645 | 0.902 | 0.889 |
| Q3 | 12 | 13 | 1 | 2.718 | 3.645 | 0.934 | 0.922 |

Pregame bust at 14 under NB20: 0.062 (μ0 = 8), 0.177 (10), 0.339 (12). The tables in §2.5 and §2.6 use NB20 at every checkpoint for comparability; the specified dispersion at half and Q3 is 10 and 5.

## Appendix C: how the numbers were produced

Files in `research/claude_architect/reports/CLA-033_scripts/`:

| File | Content |
|---|---|
| `pq_2025_26.jsonl` | 26,821 player-games: per-quarter rebounds, fouls, points, assists from play-by-play |
| `pq_2026_27.jsonl` | 7,631 player-games: the same plus rebound and foul event times, substitution times, wall clocks |
| `rows.jsonl` | 24,550 rows with expanding same-season priors and proxy rungs |
| `ls_2025_26.jsonl` | Quarter line scores for 1,233 games |
| `reproduce.md` | The jq commands, one per table |

Each table is one `jq -s` pass over these files. Read-only on `data/`; no database, no network, no process touched.
