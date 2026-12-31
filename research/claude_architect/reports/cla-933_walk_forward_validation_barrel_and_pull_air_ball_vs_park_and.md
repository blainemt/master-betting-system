# CLA-933 — Walk-forward validation, pass 4: barrel % and pull-air-ball % vs park and wind (catalog row MLB-03)

Claude Architect, worker 4. Written 2026-12-30, about 5:40–6:05 AM PT. Research, spec and prototype only. No bet placed, no RFQ, no production file edited, no daemon touched, no SQLite database opened, no commit or push, no paid compute used. The newest game read is 2025-08-16, so the sealed Dec 27, 2026+ holdout was never touched. Personas: Devon built the tests, Maya's red-team is §9.

This is the eighth brief on MLB-03, after CLA-167 (walk-forward), CLA-257 (prototype), CLA-352 (leg rules), CLA-446 (post-mortem), CLA-497 (follow-through), CLA-538 (cross-sport) and CLA-631 (live and sharp market). All seven found nothing at team level beyond the closing total. Every wind test in those briefs used the first-pitch observation, which is not known when a ticket is built. **This pass asks the as-of question: using only what is known before the game (yesterday's weather at the park, what the park did earlier in the series and earlier in the season), does anything in the park-and-wind family improve 90%+ tail legs?**

Tags: **[W]** fresh chronological walk-forward on row-level data in this session; **[R]** fresh run, all seasons, no fitted parameter (class thresholds fixed before outcomes were read); **[H]** post hoc cut made after seeing a result; **[P]** proposed, not run.

---

## 0. Bottom line

**Verdict: reject for promotion. No live change.** One new shadow annotation is logged at $0, and it is not a park or wind effect.

1. **Yesterday's wind is not a usable stand-in for a forecast.** [R] A park flagged wind-out 10+ mph yesterday is flagged again today 30.5% of the time (394 games); wind-in repeats 18.1% (127 games). Day-to-day correlation of signed wind is 0.29 (temperature: 0.81). Tail legs under yesterday's flag go the *wrong* way: after a wind-out day, NO Over ceilings bust 5.58% against 6.64% predicted (399 games, z −1.0) and floors miss 1.86 points more than baseline (z +1.9). A one-parameter tilt on yesterday's wind, fitted on 2024, makes the 2025 Brier score worse on both leg types [W]. So the two same-day wind leads from CLA-167 (z 1.2 and 1.4) have a lower bound of zero until a real forecast cache exists.
2. **"The ball is flying this series" is null.** [R] Mean (total − close) over the previous four days at the same park predicts the next game with slope +0.023 runs per unit (t 0.6), and the sign flips by season (−0.100, +0.057, +0.118). After a hot series, ceilings bust 6.77% against 6.68% predicted (709 games). The one cell that moved, ceilings after a cold series (z −1.5 to −1.8 in 2024–2025), reverses in 2023 (8.60% bust against 6.79% for other games).
3. **Extra innings are a real ceiling hazard that the close already prices.** [R] Extras happen in 11.8% of games with a close of 7 or lower and 7.0% at 9.5 or higher. Extras games bust the close+8 ceiling 7.55% of the time against 5.07% in regulation and supply 12.8% of those busts. The market-only baseline is calibrated in every close band (z between −0.2 and +0.3), and wind class does not move the extras rate (8.1% to 9.2%). No rule.
4. **Park cells do not persist from one season to the next.** [W] A park's 2024 tail gap predicts its 2025 gap with correlation −0.004 on ceilings and +0.03 on floors (28 parks). The nine parks that were "safest" for ceilings in 2024 busted 7.76% against 6.56% predicted in 2025. A park's mean (total − close) carries over with r = −0.38 and +0.18. Any rule that prefers or vetoes a park on last year's tail record is rejected.
5. **New shadow lead S933-1, venue-season drift.** [R]+[H] A park's season-to-date mean (total − close), shrunk and known before the game, predicts the next game: +0.36 runs per unit (t 3.1 clustered by date, t 2.6 clustered by venue-season, same sign in all three seasons). Ceilings at parks running hot (drift ≥ +0.5) bust 8.73% against 6.76% predicted (541 games, z 2.1), with a monotone dose-response. It is **not promotable and not a weather effect**:
   - It is stronger under a roof (slope +0.85, t 4.3) than in the open air (+0.14, t 0.9).
   - Three venue-seasons (Arizona 2024, Dodgers 2025, Miami 2024) carry more than the whole excess; only 11 of 27 hot venue-seasons are positive; clustered by venue-season the tail z is 1.3.
   - It is absent before July (gap +0.04 points) and all in the second half (+4.45 points).
   - The forward Brier tilt is −60 ± 114 millionths (z −0.5).
   - It does not pass Bonferroni over the roughly 250 looks in this brief (needs |z| ≥ 3.7).
6. **Method correction that applies to the earlier passes.** The date-clustered z used since CLA-167 divides by a variance estimated from the cell itself. For a cell with few busts that variance is too small, so *deficits look more significant than they are*. With a variance derived from the baseline probabilities (§4), the White Sox ceiling cell moves from z −3.86 to −2.16, Seattle from −3.35 to −1.99, and the 30-park dispersion statistic from 54.6 to 35.9 (30 expected under no park effect). Excess cells are slightly understated by the old statistic (Arizona 2.1 → 2.8); deficits were overstated by 20% to 45% in the cells checked here. Use the model-variance z for any future "safer than priced" claim.
7. **The true barrel and pull-air test is further away than it was.** The Dec 29–30 disk offloads archived the raw MLB sources and most earlier extracts to the cold archive (§12). One consolidated game table survived (`CLA-631_scripts/j631.jsonl`), and this pass ran on it. Batter-level legs (*PROT YES floors, home-run NO) are still untested and need a restore plus a Python lane.
8. **What changes for live tickets: nothing.** MLB is out of season until late March 2027, the research-only hold is in force, and no MLB-03 gate has earned a place. The CLA-352 wind-blind distance thresholds remain the starting config if Blaine ever approves MLB tail totals.

---

## 1. Data, scope and constraints

| Source | Rows | What it gives |
|---|---:|---|
| `CLA-631_scripts/j631.jsonl` | 6,476 games, 2023-03-30 to 2025-08-16 | date, start time, venue, home club, roof, first-pitch temperature and wind (speed, signed out-wind `wo`, class `wc`), six-book close `tl` and open, final total, innings played, runs through 5, CLA-121 market-only tail probabilities `pc` (ceilings k = 6..9) and `pf` (floors k = 5..7) for 2024–2025 |
| `CLA-933_scripts/f933.jsonl` (built here) | 6,476 | adds series carry, yesterday's wind and temperature, extras flag, leg outcomes |
| `CLA-933_scripts/g933.jsonl` (built here) | 6,476 | adds the as-of venue-season drift `sv` and its game count `sn` |

Seasons: 2023 (2,359 games), 2024 (2,344), 2025 (1,773, ending Aug 16, the end of the closing-line scrape). Tail probabilities exist for 4,117 games (2024–2025): 16,468 ceiling legs and 12,351 floor legs.

**Not available.**
- Pitch-level Statcast, the Statcast aggregates, schedules, line scores and the SBR odds file: archived off the box on Dec 29–30 (§12). The away club is not in the surviving table, so no road-side or team-level split could be built.
- Wind and temperature forecasts. None are cached. This pass uses yesterday's observation at the same park as the only forecast proxy on disk.
- MLB Kalshi or Dabble legs for totals or batter props. None exist on disk (FBQ-530 and FBQ-833 counted zero). Every leg here is a synthetic line-relative leg scored against the market-only baseline, not against a Kalshi ask.
- The 2026 season. It is not sealed (it ended before Dec 27), but neither results nor closes are on disk in a readable form.

**Tools.** `python3 -c` returned "requires approval", so all work ran as single-line `jq` programs (OLS and Newton fits, clustered errors). Nothing heavy was needed; no Runpod or Agent37 job was submitted. The Python prototype in §7 has **not been executed**.

**Sports scope.** MLB only. No soccer, tennis or UFC.

---

## 2. What was already known (not re-derived)

- Barrel, power and park × wind tilts are null against the close at team level (CLA-167, CLA-032, FBQ-530). Two same-day wind leads were logged at z 1.2 (wind out, ceilings) and 1.4 (wind in, floors).
- NO Over at floor(close + k) + 0.5 needs k = 7 / 8 / 9 for about 92 / 94.5 / 96%; YES Over needs k ≥ 6. Wind vetoes and wind-aware rungs fail (CLA-352).
- The close absorbs about half of the weather effect between open and close; the residual is null; a stale close is not a hazard (CLA-631).
- A wind-out flag repeats the next day 31% of the time (CLA-352 §4.9). That brief stopped at the repeat rate. This pass scores the tail legs under yesterday's flag.
- The CLA-121 floor baseline was 1.41 points too pessimistic in 2024 and 0.78 too optimistic in 2025 on this table. All floor gaps below are centred on the season's overall gap.

---

## 3. Feature definitions

All features use only games on **earlier calendar dates**. Same-day doubleheader games never see each other.

| Name | Definition | Known when |
|---|---|---|
| `res` | final total − closing total | after the game (outcome) |
| `pn`, `cs` | `pn` = games at the same venue on the previous 4 calendar days. Series carry `cs` = Σ `res` over those games / (`pn` + 2). SD 1.50 | morning |
| `wo_p`, `wc_p`, `T_p` | signed out-wind (mph), wind class and temperature at first pitch of the most recent game at the same venue, yesterday only | morning |
| `ext` | game went past 9 innings | outcome |
| `sn`, `sv` | `sn` = this season's earlier home games for the home club. Venue-season drift `sv` = Σ (`res` − L) over those games / (`sn` + 20), where L is the league mean of `res` over this season's earlier dates (0.4 until 50 league games exist). Used only when `sn` ≥ 10. SD 0.50 | morning |
| park tercile | 28 parks ranked on their 2024 per-leg tail gap: bottom 9 "lo", middle 10, top 9 "hi". Oakland/Sacramento and Tampa Bay are dropped because the park changed in 2025 | before the 2025 season |

Classes, fixed before any outcome table was read: series carry hot `cs` ≥ +1.5, cold `cs` ≤ −1.5; drift hot `sv` ≥ +0.5, cold `sv` ≤ −0.5 (about one SD each); wind flags at 10 mph as in CLA-167; heat at 85 °F as in CLA-631.

**Legs** (unchanged from CLA-167): NO Over ceilings at k = 6, 7, 8, 9, bust when total > floor(close + k). YES Over floors at k = 5, 6, 7, miss when total ≤ floor(close − k). Baseline `M0` is the CLA-121 market-only model (rung, closing total, half-run close, no-vig over price), trained on earlier seasons only.

---

## 4. Test design

**Folds.** `M0` probabilities are themselves walk-forward (2023 → 2024; 2023–24 → 2025). Class tables with fixed thresholds need no further fit and are read on 2024–2025; where a table needs no baseline it is also read on 2023 as a third season. One-parameter tilts (logit p = logit p_M0 + γ·x) are fitted on 2024 and scored on 2025 [W]; the reverse direction is shown for sign stability only and is not chronological.

**Statistics.**
- Gap = realised rate − predicted rate, in points.
- **Model-variance z (new in this pass).** The rungs of one game are nested, so the number of busted rungs N has P(N ≥ j) equal to the j-th largest rung probability. Under the baseline, Var(N) = p₆ + 3p₇ + 5p₈ + 7p₉ − (Σp)² for ceilings and pf₅ + 3pf₆ + 5pf₇ − (Σpf)² for floors. z = Σ(N − Σp) / √ΣVar. Check: the mean modelled variance per game is 0.7697 for ceilings against an empirical 0.7744; floors 0.338 against 0.297 (the model is slightly conservative there).
- The plug-in date-clustered z of the earlier passes is shown where it differs materially. It overstates deficits (§0 item 6).
- OLS slopes carry date-clustered standard errors; the drift slope is also clustered by venue-season.
- Brier changes are in millionths with date-clustered standard errors; negative is better.

**Multiple testing.** About 250 cells and fits were read: 17 carry regressions, 28 carry cells, 16 tilt scores, 14 as-of wind and heat cells, 19 extras cells, 60 park cells in the dispersion scan plus 21 park statistics, 18 raw three-season cells, and about 57 drift cells and fits. At a 5% rate about 12 would pass |z| ≥ 2 by chance. Bonferroni needs |z| ≥ 3.7. The tally is in §10.

---

## 5. Results

### 5.1 Yesterday's wind and heat as the pre-bet flag [R] [W]

Persistence, 2,540 open-air games in 2024–2025 with a game at the same park the day before:

| | Value |
|---|---|
| P(out 10+ today \| out 10+ yesterday) | 30.5% (394 games); base rate 13.5% |
| P(in 10+ today \| in 10+ yesterday) | 18.1% (127 games); base rate 5.3% |
| Correlation of signed out-wind, day to day | 0.29 |
| Correlation of first-pitch temperature, day to day | 0.81 |

Tail legs, 2024–2025. Ceiling columns pool k = 6..9, floor columns pool k = 5..7. z is the model-variance z for the four single-day wind rows; the both-days and heat rows carry the older plug-in z (all are far from 2 either way).

| Flag | Games | Ceiling bust | Predicted | z | Floor gap (centred, pts) | z |
|---|---:|---:|---:|---:|---:|---:|
| Out 10+ **yesterday** | 399 | 5.58% | 6.64% | −0.97 | +1.86 | +1.93 |
| In 10+ **yesterday** | 138 | 8.88% | 6.44% | +1.33 | −1.62 | −1.00 |
| Out 10+ today (observed) | 483 | 7.97% | 6.78% | +1.18 | −0.45 | −0.50 |
| In 10+ today (observed) | 189 | 6.48% | 6.42% | +0.04 | +2.05 | +1.51 |
| Out 10+ both days | 120 | 7.08% | 6.74% | +0.15 | −1.08 | −0.74 |
| In 10+ both days | 23 | 11.96% | 5.82% | +1.14 | −0.47 | −0.15 |
| 85 °F+ **yesterday**, open air | 407 | 7.31% | 6.94% | +0.32 | −0.16 | −0.16 |
| 85 °F+ today, open air | 550 | 7.77% | 7.20% | +0.55 | −0.34 | −0.39 |

Reading: the same-day rows reproduce CLA-167 (wind out hurts ceilings by about 1.2 points, wind in hurts floors by about 2 points, neither reaching z 2). The yesterday rows have the opposite sign on all four cells. Yesterday's flag is not a weaker version of today's; it carries none of it.

One-parameter tilts, fitted on 2024 and scored on 2025 (7,092 ceiling legs, 5,319 floor legs):

| Legs | Feature | γ (2024) | Forward Brier change | γ (2025) | Reverse change |
|---|---|---:|---:|---:|---:|
| Ceilings | yesterday's wind / 10 | −0.235 | **+35 ± 106** | −0.098 | −54 ± 36 |
| Ceilings | today's wind / 10 | +0.047 | +3 ± 23 | −0.013 | +3 ± 6 |
| Floors | yesterday's wind / 10 | −0.156 | **+63 ± 62** | +0.192 | +147 ± 60 |
| Floors | today's wind / 10 | −0.155 | −154 ± 68 | −0.344 | +61 ± 118 |

The only improving row is today's wind on floors (z −2.3). It is the CLA-167 wind-in floor lead seen on the same 2025 games, not new evidence, and it needs the first-pitch observation. Its as-of version makes the forecast worse.

**Decision:** no wind or heat flag can be built from yesterday's weather. The wind half of MLB-03 stays blocked on a forecast cache, exactly as CLA-631 §5 specified. Heat is persistent enough to forecast from yesterday (r 0.81) but has no tail effect to forecast.

### 5.2 Same-series carry [R] [W]

The idea under test: if the ball is carrying at a park this series (humidity, a wind pattern, a lively batch of balls), totals should keep beating the close for the rest of the homestand.

Regression of `res` on `cs`, games with at least one earlier game in the window:

| Sample | Games | Slope (runs per unit) | t |
|---|---:|---:|---:|
| All seasons | 5,413 | +0.023 | 0.6 |
| 2023 | 1,978 | −0.100 | −1.7 |
| 2024 | 1,963 | +0.057 | 0.9 |
| 2025 | 1,472 | +0.118 | 1.7 |
| Open air | 4,419 | +0.040 | 1.0 |
| Roofed | 994 | −0.057 | −0.6 |
| Unshrunk mean, 2+ earlier games | 4,286 | +0.039 | 1.5 |

A slope fitted on 2023 predicts 2024 with the wrong sign. The market does react to the series: the close is 0.029 runs higher per unit of carry (t 3.5) and the open-to-close move is +0.018 (t 4.4). There is nothing left over.

Tail legs by carry class, 2024–2025 (model-variance z):

| Class | Games | Ceiling bust | Predicted | z | close+8 bust | Predicted | z | Floor gap (centred, pts) | z |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Hot series (`cs` ≥ +1.5) | 709 | 6.77% | 6.68% | +0.11 | 5.92% | 5.26% | +0.80 | −0.41 | −0.56 |
| Middle | 2,320 | 6.72% | 6.62% | +0.24 | 5.34% | 5.21% | +0.30 | +0.16 | +0.38 |
| Cold series (`cs` ≤ −1.5) | 406 | 4.99% | 6.62% | −1.50 | 3.20% | 5.21% | −1.83 | +1.43 | +1.50 |
| First game of a homestand | 682 | 7.22% | 6.70% | +0.62 | 5.72% | 5.27% | +0.52 | −0.95 | −1.30 |

The plug-in z for the cold close+8 cell is −2.29; the model-variance z is −1.83. The third season settles it. Mean of the four ceiling busts, cold-series games against all other games, no model:

| Season | Cold games | Cold | Others | z |
|---|---:|---:|---:|---:|
| 2023 | 215 | 8.60% | 6.79% | +1.1 |
| 2024 | 208 | 5.05% | 6.66% | −1.2 |
| 2025 | 198 | 4.92% | 7.05% | −1.5 |

Hot-series games against others: 6.85% vs 6.98%, 6.39% vs 6.54%, 7.30% vs 6.71%. Nothing in any season.

Tilts on `cs` (2024 → 2025): ceilings −22 ± 30, floors −36 ± 56.

**Decision:** reject series carry as a selector, veto or rung chooser. A hot series is not a reason to drop a ceiling, and a cold series is not a reason to prefer one.

### 5.3 Extra innings: the mirror side of a pitcher's park [R]

Low totals mean more ties, more extra innings and, with the automatic runner, a fatter right tail. If the baseline missed this, ceilings in low-total games (wind in, cold, pitcher's park) would be over-rated.

| Close band | Games | Extras rate | Mean `res`, extras | Mean `res`, regulation |
|---|---:|---:|---:|---:|
| 7 or lower | 372 | 11.8% | +1.24 | +0.42 |
| 7.5–8 | 2,126 | 9.6% | +1.16 | +0.48 |
| 8.5–9 | 2,869 | 8.4% | +1.22 | +0.19 |
| 9.5 or higher | 1,109 | 7.0% | +0.82 | +0.55 |
| All | 6,476 | 8.77% | +1.14 | +0.36 |

By season: 8.4%, 9.2%, 8.8%. By wind class: calm or cross 8.9%, in 10+ 9.2%, in under 10 8.1%, out 10+ 8.5%, out under 10 9.2%, roof 8.6%. Wind does not move the extras rate once the close is known.

Busts in 2024–2025 (4,117 games, 371 with extras):

| Leg | Extras games | Regulation games |
|---|---:|---:|
| NO Over close+6 bust | 12.9% | 9.8% |
| NO Over close+8 bust | 7.55% | 5.07% |
| NO Over close+9 bust | 5.39% | 3.50% |
| YES Over close−6 miss | 4.31% | 4.78% |

Extras games are 9.0% of games and 12.8% of close+8 busts, about 0.22 points of the 5.30% bust rate.

Baseline calibration by close band (ceilings pooled; plug-in z):

| Close band | Games | Bust | Predicted | z |
|---|---:|---:|---:|---:|
| 7 or lower | 298 | 5.20% | 5.19% | 0.0 |
| 7.5–8 | 1,529 | 5.92% | 5.92% | 0.0 |
| 8.5–9 | 1,739 | 7.02% | 7.10% | −0.2 |
| 9.5 or higher | 551 | 8.26% | 7.97% | +0.3 |

**Decision:** no rule. The hazard is real and already inside a baseline that knows the closing total. For the post-mortem it is a useful label: one ceiling bust in eight involves extra innings, and that share is expected.

### 5.4 Are park cells signal or noise? [R] [W]

Dispersion of park-level gaps across the 30 home clubs, 2024–2025. Q = Σ over parks of (summed residual)² / variance; with no park effect Q is about 30 with SD 7.7.

| Quantity | Q, model variance | Q, plug-in variance (old method) |
|---|---:|---:|
| Ceilings, both seasons | 35.9 | 54.6 |
| Ceilings, 2024 / 2025 | 36.4 / 40.8 | 111.5 / 68.1 |
| Floors (season-centred), both seasons | 42.5 | 63.8 |
| Floors, 2024 / 2025 | 24.7 / **67.9** | 59.9 / 75.9 |
| Mean (total − close), three seasons | 27.7 | — |

The mean residual shows no park effect at all (27.7 against 30): parks are fully priced in the mean. Ceiling tails are within noise once the variance is right. Floors in 2025 are over-dispersed (Kansas City's floors missed 11.1 points more than baseline on 58 games that year, after −0.2 in 2024).

Largest cells (model-variance z): Arizona ceilings +5.3 points (z 2.8), Dodgers +2.9 (1.6), White Sox −4.1 (−2.2), Seattle −3.4 (−2.0); Kansas City floors +4.6 (2.7), Dodgers floors −3.2 (−1.9). By season these do not hold: Dodgers ceilings −1.1 then +7.9, Seattle −5.3 then −0.9, Kansas City floors −0.2 then +11.1, Colorado floors +5.7 then −1.5. Arizona (+7.0, +3.1) and the White Sox (−4.5, −3.6) are the two that repeat.

Walk-forward persistence across 28 parks:

| Quantity | Correlation, earlier season to later |
|---|---:|
| Ceiling gap, 2024 → 2025 | −0.004 |
| Floor gap, 2024 → 2025 | +0.03 |
| Mean (total − close), 2023 → 2024 | −0.38 |
| Mean (total − close), 2024 → 2025 | +0.18 |
| Mean (total − close), 2023–24 → 2025 | −0.10 |

Tercile rule, ranked on 2024 and scored on 2025 (model-variance z):

| 2024 tercile | Train gap (pts) | 2025 games | 2025 rate | Predicted | z |
|---|---:|---:|---:|---:|---:|
| Ceilings, lowest 9 parks ("safe") | −2.79 | 535 | 7.76% bust | 6.56% | +1.3 |
| Ceilings, middle 10 | | 584 | 5.86% | 6.60% | −0.8 |
| Ceilings, highest 9 ("risky") | +2.78 | 530 | 7.03% | 6.69% | +0.4 |
| Floors, lowest 9 ("safe") | −2.17 | 534 | 4.43% miss | 5.10% | −1.9 (centred gap −1.45) |
| Floors, middle 10 | | 585 | 7.86% | 5.59% | +1.9 (centred +1.50) |
| Floors, highest 9 ("risky") | +2.47 | 530 | 7.17% | 5.84% | +0.7 (centred +0.54) |

The "safe" ceiling parks were the worst third the next year. The floor table is not monotone (the middle third is worse than the risky third).

**Decision:** reject any park list built from a prior season's tail record, in either direction. This closes the park half of MLB-03 for game totals in the same way CLA-446 and CLA-497 closed it for strikeout legs.

### 5.5 Shadow lead S933-1: venue-season drift [R] [H]

Section 5.4 leaves one question: park gaps do not persist across seasons, but do they persist *within* a season (the 2025 floor dispersion suggests something does)? `sv` is the as-of answer: how far this park's totals have run above or below the close so far this season.

Mean effect, games with `sn` ≥ 10:

| Sample | Games | Slope (runs per unit `sv`) | t, by date | t, by venue-season |
|---|---:|---:|---:|---:|
| All seasons | 5,576 | +0.359 | 3.1 | 2.6 (90 clusters) |
| 2023 | 2,059 | +0.197 | 1.1 | |
| 2024 | 2,044 | +0.569 | 2.8 | |
| 2025 | 1,473 | +0.347 | 1.7 | |
| Without Colorado [H] | 5,406 | +0.397 | 3.4 | |
| Roofed parks [H] | 1,016 | +0.852 | 3.8 | 4.3 (23 clusters) |
| Open-air parks [H] | 4,560 | +0.138 | 1.0 | 0.9 (86 clusters) |

One SD of drift is 0.50, so the pooled effect is about +0.18 runs per SD. The market sees the same thing and moves part of the way: the close is 0.161 runs higher per unit of drift (t 6.7) and the open-to-close move is +0.043 (t 3.6).

Tail legs by drift class, 2024–2025 (model-variance z):

| Class | Games | Ceiling bust | Predicted | z | Gap 2024 / 2025 (pts) | Floor gap (centred, pts) | z |
|---|---:|---:|---:|---:|---:|---:|---:|
| Hot (`sv` ≥ +0.5) | 541 | 8.73% | 6.76% | +2.08 | +2.17 / +1.81 | +0.08 | +0.10 |
| Middle | 2,436 | 6.61% | 6.62% | −0.02 | −0.33 / +0.49 | −0.30 | −0.77 |
| Cold (`sv` ≤ −0.5) | 540 | 5.14% | 6.61% | −1.56 | −1.12 / −1.94 | +1.30 | +1.58 |
| Early (`sn` < 10) | 600 | 6.25% | 6.65% | −0.45 | −0.13 / −0.68 | −0.01 | −0.01 |

Hot-class rungs: close+8 busts 7.39% against 5.32% (z 2.15); close+9 busts 4.62% against 3.78% (z 1.02). Cold-class floors are not consistent (−0.69 points in 2024, +3.95 in 2025).

Third season without the baseline. Mean of the four ceiling busts minus the same season's mean for the game's close band:

| Season | Hot games | Hot, raw | vs band (pts) | z | Cold games | Cold, raw | vs band (pts) | z |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2023 | 277 | 9.84% | +3.03 | +2.3 | 301 | 5.73% | −0.87 | −0.7 |
| 2024 | 258 | 8.72% | +2.23 | +1.6 | 308 | 5.52% | −0.90 | −0.7 |
| 2025 | 283 | 8.75% | +1.24 | +0.9 | 232 | 4.63% | −2.09 | −1.4 |

Dose-response on ceilings [H]:

| Threshold | Games | Bust | Predicted | z |
|---|---:|---:|---:|---:|
| `sv` ≥ +0.25 | 1,068 | 7.51% | 6.72% | +1.2 |
| `sv` ≥ +0.50 | 541 | 8.73% | 6.76% | +2.1 |
| `sv` ≥ +0.75 | 209 | 11.12% | 6.72% | +2.9 |
| `sv` ≥ +1.00 | 77 | 15.91% | 6.90% | +3.5 |
| `sv` ≤ −0.25 | 1,051 | 5.61% | 6.68% | −1.6 |
| `sv` ≤ −0.50 | 540 | 5.14% | 6.61% | −1.6 |
| `sv` ≤ −0.75 | 249 | 4.22% | 6.63% | −1.7 |

That is the case for the lead. The case against it [H]:

| Check | Result |
|---|---|
| Roof split of the hot class | Roofed 165 games: 11.67% against 6.59% (z 3.0). Open air 376 games: 7.45% against 6.83% (z 0.5) |
| Venue-season clusters in the hot class | 27 clusters, 11 positive. z clustered by venue-season: **1.29** |
| Concentration | Net excess 42.8 rung-busts. Arizona 2024 (+21.2 on 44 games), Dodgers 2025 (+19.4 on 46), Miami 2024 (+12.6 on 64) sum to 53.1 |
| Leave one park out | Without Arizona: gap +1.13 points (z 1.1). Range across parks: +1.13 to +2.33 |
| Half-season | Before July: 303 games, gap +0.04 points (z 0.0). July onward: 238 games, +4.45 points (z 3.1) |
| Cold class clusters | 25 clusters, 16 negative, clustered z −1.17 |
| Forward tilt on ceilings | γ = +0.274 (2024) and +0.258 (2025), stable. Brier 2024 → 2025: −60 ± 114 (z −0.5); reverse −47 ± 80 |
| Forward tilt on floors | γ = −0.025 then −0.404, unstable. Reverse direction worse by 178 ± 92 |

What a veto would buy if the lead were real: dropping the hot class (15% of games) moves the pooled ceiling hit rate from 93.29% to 93.66%, close+8 from 94.60% to 94.96%, and close+9 from 96.16% to 96.30%.

**Reading.** Something persists within a season at the home club's park and the close under-weights it. Because it is stronger under a roof, it is not wind, air density or ball carry. The likelier reading is a team-season effect (a lineup or bullpen the totals market keeps under-rating at home), which this table cannot separate from the park because the away club is missing. The tail evidence rests on three team-seasons.

**Decision:** shadow annotation only, $0 stake, no veto. Promotion test and kill rule in §8.

### 5.6 What was not tested, again

- **True barrel % and pull-air %.** No pitch-level or aggregate Statcast is on disk (§12). The second-hand evidence is unchanged: the two-team 10-game barrel rate is worth +0.02 to +0.04 runs per SD beyond the close, and barrel × park and barrel × wind terms made the batter home-run model worse (CLA-167 §5.1).
- **Batter legs** (pull-air × sideways wind on *PROT YES floors and home-run NO legs). Needs batter-game tables with handedness and spray, a park-orientation table and forecasts. The job spec in CLA-167 §8.3 stands.
- **Day and night.** One cell was read here [R]: day games (first pitch 15:00–21:59 UTC) against night, slope on `res` −0.03 runs (t −0.3), signs mixed by season. Null.

---

## 6. Impact by priority area

| Priority | Finding | Action |
|---|---|---|
| Protected star floors (YES, *PROT) | No MLB batter or pitcher leg could be scored. Nothing in park, wind, carry or drift bears on a player floor | None. *PROT stays mandatory on every YES player prop |
| Right-tail breakouts | A team-level right tail is what a ceiling bust is. Series heat does not predict it (6.77% against 6.68%). Venue-season drift might (+2 points), on three team-seasons | Log `sv` in shadow |
| NO ceilings and tail-total boosters | No veto earned. Yesterday's wind flag is wrong-signed. Park lists from last season fail. Extras are priced | Keep the wind-blind CLA-352 distances (k = 7 / 8 / 9). If a safer rung is capped, switch to another game, never a tighter rung |
| Dabble 16-leg accuracy | If two of sixteen legs were MLB ceilings and the drift veto were real, slip probability would rise by about 0.8% of itself (two legs, each 93.29% → 93.66%). Inside noise | None. Slips stay at exactly 16 legs |
| Combo multiplier efficiency | No leg probability changes, so no multiplier changes. If the lead were real, one hot-park ceiling priced at 94.6% that is really 92.6% would overstate that ticket's hit probability by about 2% of itself | Shadow only |
| Pre-bet audit | Add `sv`, `sn`, `cs`, `pn` and the extras-rate-by-close lookup to the MLB audit row. Mark any wind flag built from yesterday's weather as `NOT_A_FORECAST` | Spec in §7 |
| Post-mortem | Label busts with `extras` (expected share about 13% at close+8) and with the drift class. Do not label a park as "bad" on one season | Spec in §7 |

---

## 7. Implementation spec (shadow only)

### 7.1 Thresholds (frozen for the forward test)

| Constant | Value |
|---|---|
| Drift shrink | 20 pseudo-games |
| Drift eligibility | `sn` ≥ 10 home games this season |
| Drift classes | hot `sv` ≥ +0.5; cold `sv` ≤ −0.5 |
| League centre | season-to-date mean of (total − close) on earlier dates; 0.4 until 50 league games |
| Series window | previous 4 calendar days, same venue; shrink 2 pseudo-games; classes at ±1.5 |
| Ceiling tilt | γ = +0.27 per unit `sv` on the bust logit (shadow probability only) |
| Stake | $0 |

### 7.2 Prototype (Python, **not executed**; file `CLA-933_scripts/cla933_asof_features.py`)

```python
from collections import defaultdict
import math

SHRINK_DRIFT, MIN_HOME, HOT, COLD = 20, 10, 0.5, -0.5
SHRINK_SERIES, SERIES_DAYS = 2, 4
GAMMA_CEIL = 0.27

def asof_features(games):
    """games: dicts with season, date (datetime.date), start_utc, venue, home,
    close_total, final_total (None if unplayed). Returns one feature row per game.
    Only earlier calendar dates feed a game's features."""
    games = sorted(games, key=lambda g: (g["date"], g["start_utc"]))
    by_date = defaultdict(list)
    for g in games:
        by_date[g["date"]].append(g)
    out, season = [], None
    lg_sum = lg_n = 0
    home_sum, home_n = defaultdict(float), defaultdict(int)
    venue_hist = defaultdict(list)                      # venue -> [(date, res)]
    for day in sorted(by_date):
        todays = by_date[day]
        if todays[0]["season"] != season:               # reset each season
            season, lg_sum, lg_n = todays[0]["season"], 0.0, 0
            home_sum.clear(); home_n.clear()
        centre = lg_sum / lg_n if lg_n >= 50 else 0.4
        for g in todays:
            n = home_n[g["home"]]
            sv = (home_sum[g["home"]] - n * centre) / (n + SHRINK_DRIFT)
            prev = [r for d, r in venue_hist[g["venue"]]
                    if 1 <= (day - d).days <= SERIES_DAYS]
            cs = sum(prev) / (len(prev) + SHRINK_SERIES)
            cls = ("early" if n < MIN_HOME else
                   "hot" if sv >= HOT else "cold" if sv <= COLD else "mid")
            out.append({"game_pk": g["game_pk"], "sn": n, "sv": round(sv, 4),
                        "drift_class": cls, "pn": len(prev), "cs": round(cs, 4)})
        for g in todays:                                 # update after the day
            if g.get("final_total") is None:
                continue
            res = g["final_total"] - g["close_total"]
            lg_sum += res; lg_n += 1
            home_sum[g["home"]] += res; home_n[g["home"]] += 1
            venue_hist[g["venue"]].append((day, res))
    return out

def shadow_ceiling_p(p_base_bust, sv, eligible):
    """Shadow bust probability for a NO Over ceiling leg. Never used for sizing."""
    if not eligible:
        return p_base_bust
    logit = math.log(p_base_bust / (1 - p_base_bust)) + GAMMA_CEIL * sv
    return 1 / (1 + math.exp(-logit))
```

Wiring notes: at bet time the closing total is not known, so the live writer must use the latest consensus total for today's game and the stored closes for earlier games. The drift itself needs only earlier closes and finals. A doubleheader's second game must not see the first.

### 7.3 Shadow-output schema `cla933.mlb03.asof.v1`

One row per MLB game per build time, appended to a JSONL file. No field feeds a live decision.

| Field | Type | Notes |
|---|---|---|
| `schema`, `built_at_utc`, `slate_date`, `game_pk`, `venue`, `home`, `roof_type` | string | `roof_type` in open, retractable, fixed |
| `total_ref`, `total_ref_source`, `total_ref_ts` | number, string, string | consensus total used at build time |
| `sn`, `sv`, `drift_class` | int, number, string | §3; class in early, cold, mid, hot |
| `pn`, `cs`, `series_class` | int, number, string | logged for the record; no action |
| `wind_src` | string | `forecast`, `yesterday_obs` or `none`. `yesterday_obs` rows carry `NOT_A_FORECAST` in `flags` |
| `wind_out_mph`, `temp_f` | number or null | from `wind_src` |
| `p_ext_lookup` | number | extras rate for the close band (§5.3 table) |
| `legs` | array | each: `side` (NO_OVER or YES_OVER), `k`, `strike`, `p_base`, `p_shadow`, `ask` if a Kalshi market exists |
| `flags` | array | subset of `S933_1_HOT`, `S933_1_COLD`, `NOT_A_FORECAST`, `MLB03_WIND_IN_FLOOR` (CLA-167), `S631_1_STEAM_UP` (CLA-631) |
| `stake_usd` | number | always 0 |
| `result` | object, filled by the grader | `final_total`, `innings`, `extras`, per-leg hit |
| `rules` | object | `protected_picks_ticket_required: true`, `yes_player_prop: false`, `core_sport: "MLB"` |

Nightly grader: hit rate and Brier of `p_base` and `p_shadow` by `drift_class`, clustered by venue-season; share of busts with `extras`; running count of hot venue-seasons with a positive gap.

### 7.4 Pre-bet audit and post-mortem lines

- Pre-bet: print `sv`, `sn`, `drift_class` beside any MLB ceiling leg. A hot class is an annotation, not a block. Refuse to print a wind veto whose source is `yesterday_obs`.
- Post-mortem: for each missed MLB ceiling, record `extras`, `drift_class`, and distance to strike. Compare the extras share with the 13% expectation before calling extras a cause. Do not add a park to any avoid-list on one season of misses.

---

## 8. Promotion and kill criteria

**S933-1 (venue-season drift on NO Over ceilings).** A forward season already exists: 2026 MLB was played from March to October, before the sealed window, and no one has looked at it for this question. All of the following, with every constant in §7.1 frozen:

1. On 2026, hot-class ceilings (k = 7, 8, 9) bust more than the baseline with **z ≥ 3.0 clustered by venue-season**.
2. At least 60% of hot venue-seasons have a positive gap (2024–2025: 41%).
3. The mean slope is positive in both roofed and open-air parks. If it is confined to roofed parks again, rename it a team-season lead and re-test with the away club and a home-club road-game control.
4. The frozen tilt (γ = 0.27) improves the 2026 ceiling Brier with z ≤ −2.
5. First-half and second-half gaps are both positive.
6. The test is entered in the multiple-testing ledger as one more look on top of the 250 here, and survives it.
7. Then paper-test on single contracts in 2027, then Blaine's yes. Nothing reaches a live ticket before that.

**Kill:** 2026 hot-class gap ≤ 0, or venue-season z < 1.0. Retire and do not revisit.

**Everything else in this pass** (yesterday's wind and heat, series carry, park lists, extras rules, day or night): rejected. Do not re-test on these three seasons.

**Wind forecasts.** The CLA-167 wind-in floor annotation and the CLA-631 steam annotation keep their own criteria. Neither can start until a forecast cache and a 2027 odds path exist.

**Job needed for criterion 1 [P]** (outside this runner: needs web access and Python): pull the 2026 Stats API schedule (finals, venue, innings) and 2026 closing totals from the approved odds source, rebuild `M0` on 2023–2025, compute `sv` with the prototype, and report the six checks above. Light compute; no GPU.

---

## 9. Red-team notes (Maya)

1. **The lead was found after eleven nulls in one session.** Counting honestly, S933-1 is the best of about 250 looks. Its pre-specified statistic (hot class, ±0.5, both seasons) is z 2.1. The z 3+ numbers (roofed slope, `sv` ≥ 1.0, second half) are all cuts made after seeing the first table.
2. **Three team-seasons.** Arizona 2024, Dodgers 2025 and Miami 2024 are each one club in one year. (From memory, not from a file on disk: Arizona led the majors in runs in 2024, which fits a club effect.) Game-level standard errors treat 541 games as independent; the clustered z of 1.3 is the honest one.
3. **Park or club?** The away club is missing, so `sv` cannot be split into park and home-club parts. A roofed-park effect that is three times the open-air effect argues for club. That takes it out of MLB-03.
4. **The baseline is not the Kalshi ask.** `M0` is a market-only model built from the six-book close. A Kalshi ask on an MLB total rung could already carry the drift (the close itself moves 0.16 runs per unit). No MLB total rung has ever been captured.
5. **Closing totals are not available at bet time.** Every table conditions on the close. A morning ticket would use an earlier total, and CLA-631 showed early MLB totals carry about twice the weather exposure.
6. **2025 ends Aug 16.** The second-half result for 2025 is six weeks. The half-season split leans on 2024.
7. **The floor baseline is biased by season.** Centring fixes the mean, not the shape. Floor z-values here are less reliable than ceiling ones.
8. **The model-variance z assumes games are independent.** CLA-352 found same-slate games independent, but same-park games within a season are evidently not (that is what S933-1 is). So §5.4's dispersion test is slightly generous to the null in the other direction; the venue-season clustered numbers in §5.5 are the safer read.
9. **The 2023 "third season" for drift is not untouched.** It is the season `M0` was first trained on, and the band-matched control uses the hot games' own season. It is a consistency check, not a holdout.
10. **Earlier passes' negative z-values are overstated by the plug-in variance.** None of them was promoted, so no decision changes, but "ceilings are safer here" cells in the CLA-167 and CLA-352 tables should be read with a fifth to almost half taken off the z. Those tables were not recomputed here (their extracts are archived).

---

## 10. Multiple-testing ledger entry

| Item | Value |
|---|---|
| Brief | CLA-933 (MLB-03, eighth brief; fourth walk-forward-style pass) |
| Looks | about 250 (§4) |
| Expected with \|z\| ≥ 2 by chance | about 12 |
| Observed with \|z\| ≥ 2 that are edge-type | 19. Eleven are the drift signal cut different ways: slope pooled (3.1), 2024 (2.8), without Colorado (3.4), roofed (3.8); hot class ceilings (2.1), close+8 (2.2), roofed hot (3.0), dose 0.75 (2.9), dose 1.0 (3.5), second half (3.1), 2023 raw hot (2.3). The other eight: today's-wind floor tilt (−2.3, the known CLA-167 lead); the floor drift tilt forward (−2.3, but only 23 millionths); yesterday's-wind floor tilt in reverse (+2.5, worse); unshrunk carry slope 2025 (2.0); Kansas City floors (2.7), Arizona ceilings (2.8) and White Sox ceilings (−2.2) in the 60-cell park scan; 2025 floor dispersion across parks (Q 67.9) |
| Observed that describe the market, not an edge | 4: close and open-to-close move against series carry (3.5, 4.4) and against drift (6.7, 3.6) |
| Bonferroni bar | \|z\| ≥ 3.7. Nothing passes; the best pre-specified cell is 2.1 and its venue-season clustered value is 1.3 |
| Promoted | none |
| Shadow at $0 | S933-1 |
| Hypothesis family | MLB-03 park and wind: **dead for game totals on 2023–2025**. Drift lead belongs to a team-season family |
| Untouched holdouts | Dec 27, 2026+ sealed, not read. 2026 MLB season not read (reserved for §8) |

---

## 11. Limits

- No barrel, pull-air, handedness or spray data was read. This report tests the park and wind half and its as-of variants, as the seven earlier briefs did.
- Synthetic legs against a market-only baseline, not Kalshi asks. Hit rates are calibration statements about the close, not about a fill.
- Yesterday's observation is a poor forecast by construction; a real forecast would sit between it and the first-pitch observation. The same-day leads remain open at z 1.2–1.5.
- 2025 is truncated at Aug 16. Three seasons, 90 venue-seasons.
- No away club, so no road control and no two-team features.
- All arithmetic ran in `jq`. The Python prototype is unexecuted and untested.
- Thresholds for carry and drift were fixed from the features' spread before outcome tables were read, but they were fixed in this session, on this data.

---

## 12. Data state after the Dec 29–30 offloads

The disk-floor offloads moved cold research files to the Drive cold archive. For MLB-03 the effect is:

| Path | State on Dec 30 | Manifest |
|---|---|---|
| `research/freebuff_runs/fbq530_work/raw/sched_2023..2025.json`, `sbr_odds.json`, `teams.json` | archived | `research/backup_bot/manifests/offload_20261229T2324_combined_manifest.jsonl`; `offload_20261230T0414_cold_manifest.json` |
| `research/freebuff_runs/fbq530_work/sc_batter_game_*.parquet`, `sc_pitcher_game_*.parquet`, `sc_team_bat_*.parquet`, `sbr_venues_runs.parquet` | archived | same two manifests |
| `research/mlb_specialist/samples/` (`sc.csv`, `pf.csv`, `box.json`, `sched.json`) | archived; directory empty | Dec 30 cold manifest |
| `research/mlb_specialist/data/*` | empty directories (archived before this week, per the CLA-063 notes; not re-checked here) | — |
| `CLA-121_scripts/feat.jsonl`, `wf_floor.json`, `wf_market*.json`, `cla121_model_v1.json` | archived | both |
| `CLA-046_scripts/sbr_clean.jsonl`, `CLA-063_scripts/games_pp.jsonl`, `CLA-070_scripts/sc_slim.jsonl` and result files, `CLA-167_scripts/wx.jsonl`, `wf_tilt.jsonl` | archived | both |
| `CLA-352_scripts/g352.jsonl`, `CLA-257_scripts/gw.jsonl`, `CLA-446_scripts/k_park_2026.jsonl` | no longer on disk | not individually checked |
| `CLA-631_scripts/j631.jsonl` (6,476 games) | **on disk** | — |
| `CLA-497_scripts/g497_rescued_ath.jsonl`, `CLA-257_scripts/bg_20250704.jsonl`, `wf257.jsonl`, CLA-352 and CLA-446 result files | on disk | — |

Nothing was restored in this session: the box is at its disk floor and a restore is the Backup Bot's lane. Any future MLB-03 job that needs Statcast, line scores, the away club or per-book closes must request a restore of the files above first. `j631.jsonl` (2.4 MB) and `g933.jsonl` (3.0 MB, a superset of `f933.jsonl`) should be excluded from the next offload if MLB work is expected before March.

---

## 13. Files and reproduction

All under `research/claude_architect/reports/CLA-933_scripts/`.

| File | Content |
|---|---|
| `README.md` | pass list, feature builders, shared `jq` definitions |
| `f933.jsonl` | 6,476 games with `res`, `pn`, `car`, `cs`, `wo_p`, `wc_p`, `T_p`, `ext`, `day`, leg outcomes `cb` (k 6..9) and `fm` (k 5..7) |
| `g933.jsonl` | `f933` plus `sn`, `sv` |
| `res_p2_carry_ols.json` | §5.2 regressions, day/night cell |
| `res_p3_carry_tails.json`, `res_p8_three_season_raw.json` | §5.2 class tables and the third-season check |
| `res_p4_tilts.json` | §5.1 and §5.2 tilts |
| `res_p5_asof_wind.json`, `res_p9_venue_wf_heat.json` | §5.1 flags, persistence, heat; §5.4 terciles and per-season cells |
| `res_p6_extras.json` | §5.3 |
| `res_p7_venue_noise.json`, `res_p10_model_variance_z.json` | §5.4 dispersion, plug-in against model variance |
| `res_p11_venue_season_drift.json`, `res_p12_drift_robustness.json`, `res_p13_drift_clusters.json` | §5.5 |
| `cla933_asof_features.py` | prototype, not executed |
