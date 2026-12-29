# CLA-189 — Walk-forward validation: "Top gaps we are NOT doing yet (prioritized)"

**Worker:** Claude Architect, Worker 6 · **Written:** 2026-12-27 (session 01:41–02:06 PST) · **Status:** research only, nothing wired, shadow stake $0

**Source of the topic:** the section of that name in `research/discovery/external_models_gap_audit_2026-12-23.md` (lines 21–43): thirteen numbered ideas taken from public models and picks sites, plus one simulation note.

---

## 1. Verdict

**Promote nothing. Keep four items in shadow. Reject the rest as leg-probability inputs.**

I tested every idea in the section that the files on disk can test, each time asking the same question: on dates after the rule was fixed, does it predict leg outcomes better than the Kalshi mid (the average of the last pre-game bid and ask) or, for Dabble, better than Dabble's own price? None did. Three ideas reproduce in box scores or at team level and then add nothing once the leg's price is known.

| # | Gap (audit numbering) | What the walk-forward showed | Verdict |
|---|---|---|---|
| 11 | Last-5/10/20 hit-rate "traffic light" at the posted rung | Kalshi 90c+ legs whose side lost 2+ of the player's last 10 games hit 90.2% against a 92.2c mid (−2.1 ± 1.4 points, 285 legs). Frozen on Dec 3–14 (−3.6) it shrank to −0.4 on Dec 15–25. As a probability the raw rate is worse than the mid. On Dabble, 8-of-10 "green" legs hit 57% | **Shadow** (red flag only) |
| 1 | Per-stat decay half-lives (DARKO) | Replicates in box scores: minutes want a 2–3 game half-life (error −4.6%), per-minute rates want 40 games or the season mean. Stat projections improve 0.1–0.7%. On 90c+ legs the projection is worse than the mid (Brier +0.0015 NO, +0.0052 YES) | **Shadow** as a model input; reject as a leg tilt |
| 5 | Main line read as median, not mean (Unabated) | The reading moves a tail rung by 2–5 points on paper. With dispersion fitted on earlier dates the two readings tie on floors and neither beats the rung's own mid | **Shadow** as a fallback pricer for unquoted rungs; reject for quoted legs |
| 2 | NHL starting-goalie probability | Starter is predictable (Brier 0.195–0.202 against 0.248–0.249). A low chance of the No.1 goalie goes with 5+ goals against (17.6% against 12.2%, both seasons), but the game-total tail does not move (10+ goals: 6.8% against 6.9%) | **Shadow** for goals-against legs; reject for tail-total boosters |
| 4 | Player points anchored to the market team total (Dimers) | True at team level: the market team total beats the summed player forecasts (error 10.8 against 11.7 points). On Kalshi points legs it changes nothing (Brier −0.0002 ± 0.0006) and loses to the mid | **Reject** as a leg input; keep one audit check |
| 7 | Rest NO bids against YES-biased flow (Becker) | NO ceilings do not beat YES floors against the mid on a stable basis (+0.5 ± 0.8 points; sign flips between halves). No longshot bias on our NBA 95c+ ceilings | **Reject** as leg selection; untestable as execution (no fills on disk) |
| 8, 6 | Probability-point line moves; recency-of-move book weights | After a 3+ point move with no injury news the last mid is still calibrated on NBA and NHL (−0.3 ± 1.3 and +0.7 ± 1.3). Gap 6 needs multi-book history that this runner cannot read | **Reject** (8); **not tested** (6) |
| 3, C | Talent-adjusted xG; joint simulation | Not re-run. Earlier briefs already failed the nearest versions on real legs (CLA-120, CLA-104) | **Reject** on prior evidence |
| 9, 10, 12, 13 | Picks-site display features | Not probability inputs. Item 10 maps onto an existing measured rule (section 6.6) | Out of scope for hit rate |

The one-line reason is the same as in earlier briefs on this desk: at 90c and above, the tight Kalshi mid already contains what these features know.

---

## 2. What the topic is and how I read it

The auto-replenisher turns each heading of a discovery note into a brief. This heading holds a real list, so the brief is testable: thirteen ideas under four groups (modeling, pricing, simulation, picks-site features). The audit itself proposed "cheap tests" for several of them; I ran those tests where the data allowed.

Terms used below:

- **YES floor**: a YES leg on "player records k or more", priced 90c or higher.
- **NO ceiling**: a NO leg on "player records k or more", priced 90c or higher.
- **Mid**: average of the last pre-game bid and ask on the leg's own side. **Tight**: bid–ask width of 5c or less.
- **Brier score**: mean squared gap between a probability and the 0/1 result. Lower is better. A difference is quoted as "A minus B", so a negative number favours A.
- **± figures** are standard errors clustered by slate date unless stated.

### Standing rules, as applied here

- Six core sports only. The data that can test these ideas is NBA (props), NHL (goalies, points legs) and NCAAB (line moves). The audit's later section on a tennis and soccer trader is outside the heading and outside scope; I did not use it.
- Nothing here changes ticket construction. Protected Picks stays on for every Kalshi parlay and `*PROT` stays mandatory on every YES player prop. Any flag in section 8 is log-only.
- A Dabble slip is always exactly 16 legs: a flagged Dabble leg would be replaced, never dropped.
- If a flag ever removes a ceiling leg, the replacement is a different player, not a tighter rung on the same player.
- Stakes are in dollars. Every shadow row carries `shadow_stake_usd: 0.0`. No stake change is proposed.

---

## 3. Data and method

Python and DuckDB are refused in this runner, so every number comes from single-line `jq` programs over JSON extracts. The programs and the intermediate files are in `research/claude_architect/reports/CLA-189_scripts/`. The Python prototype there was written by hand and never executed.

| Dataset | Rows | Dates | Used for |
|---|---|---|---|
| NBA player box rows (`CLA-053_scripts/box_rows.jsonl`) | 7,606 player-games, 344 of 457 games | Oct 20 – Dec 25, 2026 (Nov 18–30 missing) | half-lives, hit-rate lights |
| Graded Kalshi NBA tracker legs with last pre-game bid and ask and the production mean and SD (`CLA-053_scripts/nba_panel_box.jsonl`) | 13,215 | Dec 3–25 (17 slate dates) | all leg-level tests |
| Graded tracker panel, all classes (`CLA-182_scripts/panel.jsonl`) | 31,103 | Dec 3–25 | NO against YES, line moves, ladders |
| Production forecast snapshots (`CLA-053_scripts/fc_rows.jsonl`) and DraftKings closing spread and total (`CLA-082_scripts/pg82.jsonl`) | 214 team-games | Dec 1–25 | team-total anchor |
| NHL team-game goalie table (`CLA-110_scripts/tg.jsonl`) | 6,352 with a defined No.1 | 2024-25 to Dec 22, 2026 | starter probability |
| Graded Dabble legs (`CLA-088_scripts/legs_u.jsonl`) | 419 NBA legs, 170 with 10 prior games and a Dabble price | 14 dates | hit-rate lights on Dabble |

**Walk-forward rule.** Every fitted quantity (half-life choice, dispersion, cell rate, tilt coefficient) is fitted on slate dates strictly before the date it is scored on, with an expanding window. Features use only games that finished before the leg's game. Prices are the last pre-game quote.

**Benchmarks.** For Kalshi legs the benchmark is the mid, because earlier work on the same panel found the mid calibrated and the ask about one point high (CLA-097, CLA-103). It holds in this run too: 4,157 tight NBA legs asked 90–99c hit 92.69% against a 92.49c mid (+0.20 ± 0.43) and a 93.42c ask. For Dabble legs the benchmark is Dabble's implied probability, which carries no hold (CLA-111).

**Two tests per feature.** (a) Bucket table of hit rate minus mid on 90c+ tight legs. (b) A one-parameter tilt, `logit(p) = logit(mid) + b × feature`, with `b` refitted before each test date; the result is the Brier change against the plain mid.

**Limits that apply to everything below.**

- One season and 15–17 slate dates of priced legs. Date-clustered errors are wide.
- The NBA tracker panel holds standard tickers, not `*PROT` tickers. Results for YES floors are for the unprotected twin of a protected floor.
- NFL, NCAAF and MLB have too few priced, settled 90c+ legs on disk to test any of this (228, 30 and 0 in CLA-103).
- Where I rebuild a model probability from a projection I use a normal curve with the production SD. That differs from the production probability by 2.4 points on average, so projection arms are compared with each other and with the mid, not ranked against production to the third decimal.
- No web access. The external claims (DARKO's half-lives, Becker's trade statistics) are quoted from the audit note and were not re-checked.

---

## 4. Gap 1 — per-stat decay half-lives

### 4.1 Definition

For player `i` before game `t`, with earlier games indexed by age `a = 0, 1, 2…` (0 is the most recent game with minutes):

```
w_a(h)      = 0.5 ^ (a / h)                       h = half-life in games
rate_s(h)   = Σ w_a(h) · stat_s,a  /  Σ w_a(h) · minutes_a
minutes(h)  = Σ w_a(h) · minutes_a /  Σ w_a(h)
projection_s(h_rate, h_min) = rate_s(h_rate) × minutes(h_min)
```

Grid: `h ∈ {1, 2, 3, 5, 10, 20, 40, flat}`, with at least 5 earlier games. Three arms:

- **Flat**: season-to-date mean for both parts.
- **Global**: one `h` for every stat and for minutes, the audit's description of what we do now.
- **Per-stat**: a separate `(h_rate, h_min)` pair for points, rebounds, assists and threes.

Before each test date the global `h` and each per-stat pair are chosen to minimise squared error on all earlier dates. Burn-in is Oct 29 – Nov 8; the test is 32 slate dates, Nov 9 – Dec 25, 4,256 player-games.

### 4.2 Projection accuracy (box scores only)

| Target | RMSE flat | RMSE global | RMSE per-stat | Per-stat minus global, MSE | z |
|---|---|---|---|---|---|
| Points | 6.034 | 6.020 | 6.007 | −0.165 ± 0.096 | −1.7 |
| Rebounds | 2.493 | 2.489 | 2.476 | −0.067 ± 0.026 | −2.6 |
| Assists | 1.830 | 1.825 | 1.820 | −0.021 ± 0.011 | −1.8 |
| Threes | 1.257 | 1.257 | 1.256 | −0.002 ± 0.003 | −0.8 |
| Minutes | 6.442 | 6.344 | 6.147 (minutes-only best) | −2.45 ± 0.52 | −4.7 |

Half-lives chosen across the 32 folds:

| Quantity | Chosen half-life |
|---|---|
| Minutes alone | 2 games on 23 dates, 3 games on 9 |
| Global scheme | 20 games on 17 dates, 10 on 10, 40 on 5 |
| Points rate / minutes | flat on 27 dates, 40 on 5 / 3 or 5 on 30 dates |
| Rebounds rate / minutes | flat on 29 dates / 3 on 29 dates |
| Assists rate / minutes | 5 to flat, 20 or longer on 29 dates (unstable) / 2 to 5 |
| Threes rate / minutes | flat on 23 dates, 40 on 9 / 2 to 10 |

The DARKO pattern holds on our data. Role (minutes) changes fast and skill (per-minute rate) changes slowly. A single half-life of 10–20 games is a compromise that is too slow for minutes and too fast for rates. The gain is large for minutes (RMSE −4.6% against flat, −3.1% against the global scheme) and small for the stats themselves (−0.1% to −0.7% against flat), because game-to-game noise dominates.

### 4.3 Does it help a 90c+ leg?

Legs: tight, mid 0.90–0.985, joined to a projection. Probabilities for the three recency arms are `Φ(±(projection − rung + 0.5) / production SD)`.

| | NO ceilings | YES floors |
|---|---|---|
| Legs / slate dates | 1,917 / 15 | 616 / 15 |
| Hit rate | 94.05% | 92.37% |
| Mean mid | 93.46c | 92.43c |
| Brier, mid | **0.05574** | **0.07044** |
| Brier, production model probability | 0.05689 | 0.07247 |
| Brier, flat season mean | 0.05694 | 0.07783 |
| Brier, global half-life | 0.05690 | 0.07695 |
| Brier, per-stat half-lives | 0.05719 | 0.07562 |
| Per-stat minus global | +0.00030 ± 0.00031 | −0.00133 ± 0.00042 |
| Per-stat minus mid | +0.00146 ± 0.00078 | +0.00518 ± 0.00090 |

Per-stat half-lives beat a global half-life on YES floors (z = −3.2) and tie on NO ceilings. That is a real improvement inside the family of recency projections. It does not reach the production model's score on floors and it is clearly worse than the mid on both sides.

Hit rate minus mid by how far the per-stat projection sits from the production mean, in SD units, signed so that positive favours the leg:

| Band | NO legs | NO hit − mid | YES legs | YES hit − mid |
|---|---|---|---|---|
| Projection against the leg (≤ −0.15) | 333 | −0.1 ± 2.1 | 84 | +2.1 ± 2.3 |
| Neutral | 970 | +1.0 ± 0.6 | 353 | +0.4 ± 1.2 |
| Projection for the leg (≥ +0.15) | 614 | +0.4 ± 0.9 | 179 | −2.0 ± 1.9 |

No ordering on NO legs; the wrong ordering on YES legs. The one-parameter tilt confirms it: the fitted coefficient was negative on all ten test folds (−0.29 to −0.01) and the Brier change against the mid was +0.00006 ± 0.00004 on 7,939 test legs, 0.00000 ± 0.00003 on 501 YES floors and −0.00005 ± 0.00004 on 1,518 NO ceilings.

**Verdict.** Shadow as a model-building default (short half-life for minutes, long for rates). Reject as a tilt or veto on priced legs. This matches CLA-058 and CLA-082, where minutes-shock and minutes-trend flags predicted box-score shocks while flagged legs still hit their price.

---

## 5. Gap 4 — anchor player points to the market team total

### 5.1 What the production forecasts sum to

For each team-game I took the last production forecast snapshot before tip, removed duplicate player rows, and summed over players with a non-zero points mean.

| Quantity (214 team-games, Dec 1–25) | Value |
|---|---|
| Players with a forecast per team | 14.8 |
| Sum of projected minutes | 275.9 (range 188–365) against 240 available |
| Sum of projected points, raw | 127.5 |
| Sum of projected points scaled to 240 minutes (`S240`) | 111.0 |
| Market team total `T = total/2 − team spread/2` | 111.7 |
| Actual team points | 111.9 |

Each player forecast is conditional on that player filling his projected minutes, and the forecasts are not reconciled to 240 team minutes. After scaling to 240 the level is right (bias −0.9 points).

### 5.2 Team-level test

| Predictor of actual team points | RMSE |
|---|---|
| Market team total `T` | **10.81** |
| Scaled player sum `S240` | 11.65 |
| Even blend | 10.90 |

Regressing `actual − S240` on `T − S240` gives a slope of 0.81 ± 0.14. When the market and the player sum disagree (SD of the gap 5.4 points; 124 of 214 team-games differ by 3 or more), the result follows the market for four fifths of the gap. The Dimers claim is correct at team level.

### 5.3 Leg-level test

Anchor ratio `r = T / S240`; anchored mean `= production mean × r`. Points legs only.

| Set | Legs | Brier mid | Brier production (normal) | Brier anchored | Anchored minus production |
|---|---|---|---|---|---|
| All tight points legs, mid 0.50–0.985 | 2,680 | 0.1413 | 0.14671 | 0.14651 | −0.00019 ± 0.00055 |
| NO ceilings, mid 0.90+ | 459 | 0.05886 | 0.06074 | 0.06111 | +0.00036 ± 0.00054 |
| YES floors, mid 0.90+ | 91 | 0.09019 | 0.09327 | 0.09085 | −0.00242 ± 0.00150 |

The tilt on the mid fitted a negative coefficient on every fold (anchor in the leg's favour went with a lower hit rate) and made the Brier score worse by 0.00046 ± 0.00026 on 2,086 test legs.

**Verdict.** Reject as a leg input. The market team total is already in the Kalshi price, and a 5% rescale of a player's mean is small beside his own game-to-game spread. The 91 YES floors lean the right way (z = −1.6) and are too few to act on.

One thing is worth keeping for the pre-bet and post-mortem audits: the **minutes-sum check**. A team whose projected minutes sum far from 240 is a team where the forecast has not absorbed a lineup change. Log it; section 8 gives the field.

---

## 6. The other gaps

### 6.1 Gap 5 — main line as median or as mean

**The size of the question.** For a negative binomial with the dispersion the production forecasts use (variance = μ + αμ²), I solved for the mean that puts 50% above the line and compared tail rungs with the "line is the mean" reading:

| Stat (α) | Line | Mean if line is the median | Floor rung | Floor P, mean reading | Floor P, median reading | NO ceiling rung | NO P, mean | NO P, median |
|---|---|---|---|---|---|---|---|---|
| Threes (0.144) | 2.5 | 2.81 | 1+ | 88.2% | 90.5% | 6+ | 93.2% | 90.2% |
| Assists (0.104) | 4.5 | 4.84 | 2+ | 89.9% | 91.6% | 9+ | 92.7% | 90.3% |
| Rebounds (0.14) | 5.5 | 5.95 | 3+ | 83.7% | 86.5% | 11+ | 93.0% | 90.6% |
| Points (0.24) | 14.5 | 15.92 | 8+ | 80.7% | 84.2% | 28+ | 92.9% | 89.8% |
| Points (0.24) | 24.5 | 26.77 | 15+ | 76.6% | 80.7% | 40+ | 87.4% | 83.0% |

So the reading is worth 2–5 points at exactly the rungs we buy: the median reading makes floors safer and NO ceilings less safe. The audit was right that this is not a rounding matter.

**The test.** Kalshi ladders give a real version of the problem. For each NBA player-stat ladder with a tight rung priced 35–65c (the "main" rung) and a tight tail rung (YES probability ≥ 0.88 or ≤ 0.12), I priced the tail rung from the main rung alone under each reading and compared it with the tail rung's own mid and with the result.

- Median reading: solve `P(X ≥ k0; μ, α) = q0` for μ.
- Mean reading: `μ = (k0 − 0.5) + σ · Φ⁻¹(q0)`, `σ² = line + α · line²`.

With production dispersion, both readings are too wide: floors priced 88.3% (median) and 85.7% (mean) against a 91.5c mid and a 93.8% hit rate (146 rungs, 16 dates). Halving α brings the median reading onto the market (floors 91.7% against 91.5c, mean absolute gap 1.0 point; ceilings 7.0% against 7.3c on 149 rungs, gap 1.7 points). That halving was chosen after seeing the data, so I re-ran it walk-forward, picking the dispersion multiplier for each reading on earlier dates:

| Tail (test Dec 7–25, 12 dates) | Rungs | Tail mid | Median reading | Mean reading | Realised | Brier mid | Brier median | Brier mean | Median minus mean | Median minus mid |
|---|---|---|---|---|---|---|---|---|---|---|
| Floors (YES probability) | 134 | 91.5% | 92.5% | 91.4% | 94.0% | 0.05717 | 0.05642 | 0.05687 | −0.00045 ± 0.00046 | −0.00075 ± 0.00106 |
| Ceilings (YES probability) | 130 | 7.2% | 6.6% | 4.5% | 3.1% | 0.03177 | 0.03221 | 0.03016 | +0.00205 ± 0.00078 | +0.00044 ± 0.00091 |

Reading this honestly:

- Once dispersion is fitted, the two readings tie on floors and neither beats the tail rung's own mid.
- On ceilings the mean reading scores better only because it gives lower event probabilities and just 4 of 130 events happened. The median reading is the one closer to the market's own tail prices (mean absolute gap 2.1 points against 3.0).
- The dispersion choice was unstable across folds (a quarter of production on 172 test rungs, full production on 47). Dispersion matters more than the reading.

**Verdict.** Reject for any leg that has its own quote: use the quote. Shadow as a fallback pricer for rungs with no quote and for Dabble alternate lines, with the median reading and a dispersion fitted to quoted ladders, never the production SD. This is also the instruction to hand to the queued EXT-001 and FBQ-408 studies: test dispersion first, reading second.

### 6.2 Gap 11 — hit-rate traffic light at the posted rung

**Definition.** For a leg on player `i`, stat `s`, rung `k`, side `d`: `L10` is the share of the player's last 10 games before this one in which the leg would have won (`L5`, `L20` likewise). Kalshi bands for 90c+ legs: green 10 of 10, yellow 9 of 10, red 8 or fewer. Points, rebounds, assists and their sum; threes are missing from the window file.

**Kalshi, 1,807 tight legs at mid 0.90+ (15 dates):**

| Band | Legs | Hit | Mid | Ask | Hit − mid | Hit − ask |
|---|---|---|---|---|---|---|
| Green (10/10) | 935 | 94.87% | 93.82c | 94.70c | +1.05 ± 0.58 | +0.16 ± 0.59 |
| Yellow (9/10) | 587 | 93.53% | 92.98c | 93.87c | +0.55 ± 0.67 | −0.35 ± 0.68 |
| Red (≤ 8/10) | 285 | 90.18% | 92.23c | 93.09c | −2.06 ± 1.39 | −2.92 ± 1.38 |

The order is monotone and holds on both sides (red YES floors −2.7 ± 1.9 on 111 legs, red NO ceilings −1.6 ± 2.3 on 174). It does not hold up as a fixed-size effect:

| Band | Dec 3–14 | Dec 15–25 |
|---|---|---|
| Red | −3.58 ± 1.31 (150 legs) | −0.36 ± 2.10 (135 legs) |
| Green | +0.94 ± 0.82 (486) | +1.16 ± 0.93 (449) |

A veto frozen on the first half would have expected −3.6 points and received −0.4. The tilt on the mid with `L10 − mid` as the feature had a positive coefficient on every fold (0.44 to 0.88) and still did not improve the Brier score (+0.00005 ± 0.00018 on 5,626 test legs; −0.00005 ± 0.00010 on 412 YES floors; −0.00001 ± 0.00005 on 1,041 NO ceilings).

Used as a probability, the raw rate is worse than the mid: Brier 0.0609 against 0.0560 on NO ceilings and 0.0731 against 0.0658 on YES floors; `L5` is worse again (0.0660 and 0.0789).

**Cross-check on placed legs.** The loss-autopsy ledger (`research/loss_autopsy/legs_all.jsonl`) carries its own `l10_side_rate` field. On 1,020 unique placed NBA legs asked 90–99c with ten or more prior games (Dec 1–25, no bid on file, so the comparison is with the ask):

| Band | Legs | Hit | Ask | Hit − ask | Dec 1–14 | Dec 15–25 |
|---|---|---|---|---|---|---|
| Green | 494 | 94.33% | 93.23c | +1.1 ± 1.4 | +3.6 ± 2.3 | −0.2 ± 0.8 |
| Yellow | 368 | 90.22% | 92.33c | −2.1 ± 1.8 | −4.2 ± 1.4 | −0.3 ± 2.7 |
| Red | 158 | 90.51% | 92.08c | −1.6 ± 1.4 | +0.1 ± 3.2 | −2.3 ± 1.4 |

Placed legs agree that green legs are the ones that reach their ask, and disagree about where the cut sits: here yellow is as weak as red, and the weak half is the opposite one. None of these 1,020 legs is a `*PROT` ticker (the ledger leaves the field empty on all 1,183 protected NBA legs), so protected floors remain untested.

**Dabble, 170 NBA legs with 10 earlier games and a Dabble price (14 dates).** Bands suited to legs priced near 58%: green 8+ of 10, yellow 5–7, red 4 or fewer.

| Band | Legs | Hit | Dabble implied | Mean L10 | Hit − implied |
|---|---|---|---|---|---|
| Green (≥ 8/10) | 28 | 57.1% | 61.5% | 82.1% | −4.4 ± 9.8 |
| Yellow (5–7) | 118 | 67.8% | 57.5% | 60.2% | +10.3 ± 2.6 |
| Red (≤ 4/10) | 24 | 41.7% | 56.8% | 35.8% | −15.1 ± 10.8 |

Brier: Dabble price 0.2367, raw `L10` 0.2385, even blend 0.2325. The green light fails outright: legs that had won 82% of the last ten won 57%. That is the audit's own caution, measured. The red band is the only usable part, and 24 legs is a lead, not a rule.

**Verdict.** Shadow the red flag on both venues and log the full band, so that a green-against-the-rest cut can be scored on the same rows. Do not show or use a green light as a reason to add a leg: on Kalshi it only means the leg is worth its ask, and on Dabble it failed.

### 6.3 Gap 7 — NO against YES at the tail

Tight legs, last pre-game quote on the leg's own side:

| Set | Legs | Hit | Hit − ask | Hit − mid | Hit − bid |
|---|---|---|---|---|---|
| NBA NO ceilings, ask 90–99c | 3,044 | 93.13% | −0.63 | +0.32 ± 0.49 | +1.27 |
| NBA YES floors, ask 90–99c | 1,113 | 91.46% | −1.01 | −0.15 ± 0.60 | +0.71 |
| NBA NO ceilings, 80–89c | 3,141 | 83.29% | −1.63 | −0.81 ± 0.75 | +0.02 |
| NBA YES floors, 80–89c | 1,903 | 84.55% | −0.07 | +0.78 ± 0.87 | +1.63 |
| NHL points NO ceilings, 90–99c | 600 | 91.67% | −0.82 | +0.12 ± 1.01 | +1.07 |
| NHL points NO ceilings, 80–89c | 819 | 86.94% | +1.95 | +2.77 ± 1.64 | +3.60 |
| NBA NO ceilings, 95–99c | 1,174 | 94.72% | −1.85 | −0.78 ± 0.76 | — |

- At 90–99c, NO beats YES against the mid by 0.5 points (± about 0.8). By half: YES ahead by 0.5 on Dec 3–14, NO ahead by 1.2 on Dec 15–25. No stable preference.
- At 80–89c the order is reversed (YES ahead by 1.6).
- The published longshot figure (5c YES contracts win 4.18%) does not carry over: our NBA YES longshots at about 4.5c won 5.28% (NO ceilings at 95–99c hit 94.72%).
- Measured against the bid, which is what a resting order would pay, NO clears by 1.27 points and YES by 0.71. The 0.56 gap matches the published maker gap (0.48) in size and is well inside noise here. It also ignores which resting orders get filled, and no fill data is on disk.

**Verdict.** Reject "prefer NO ceilings" as a selection rule. The NHL points NO series is the only repeated positive (also +1.8 in CLA-174) and stays on shadow watch there. The maker question is an execution study that needs fills; this desk may not send RFQs or orders, so it is not testable here.

### 6.4 Gap 2 — NHL starting-goalie probability (and gap 3)

**Model.** Cells of (second night of a back-to-back, No.1 played the previous game, No.1's share of starts in three bands), with the cell rate shrunk by 5 pseudo-games toward the running base rate, updated after each date.

| Season | Team-games | Brier, model | Brier, base rate |
|---|---|---|---|
| 2025-26 | 2,592 | 0.2018 | 0.2491 |
| 2026-27 to Dec 22 | 1,168 | 0.1950 | 0.2483 |

Reliability is good: predicted 9.7% / 43.3% / 68.3% / 83.4% against realised 8.0% / 41.6% / 67.2% / 82.4%.

**What the probability does to tails** (both seasons, 3,760 team-games):

| P(No.1 starts) | Team-games | Goals against | 5+ goals against | Game total 7+ | Game total 10+ |
|---|---|---|---|---|---|
| Under 30% | 427 | 3.01 | 17.6% | 45.7% | 6.8% |
| 30–60% | 1,216 | 2.98 | 16.0% | 50.7% | 7.2% |
| 60–75% | 1,651 | 2.86 | 15.0% | 45.5% | 7.6% |
| 75%+ | 466 | 2.83 | 12.2% | 46.6% | 6.9% |

- The 5+ goals-against tail moves by 5.4 points between the end bands (z = 2.2) and repeats by season (17.9% against 12.1%, then 16.7% against 12.6%). Inside second nights of back-to-backs it is 17.6% (No.1 unlikely, 427) against 10.4% (No.1 likely, 134), so it is not only a schedule effect.
- The game-total tail does not move (10+ goals 6.8% against 6.9%; by season 8.1 against 5.7, then 3.3 against 9.6).

**Verdict.** Reject for tail-total boosters, in line with CLA-110. Shadow for any leg written on one team's goals. No such legs are priced on disk, so there is no leg test yet. Gap 3 (talent-adjusted xG) was not re-run: CLA-120 built as-of xG and goalie features and they failed on tail totals.

### 6.5 Gaps 8 and 6 — line moves

Legs with a last mid of 0.85+, tight; move = last mid minus first tracked mid; "news" = any injury label other than "Not listed" on either quote.

| Group | Legs | Hit | Last mid | First mid | Hit − last mid |
|---|---|---|---|---|---|
| NBA+NHL, down 3+ points, no news | 321 | 87.85% | 88.14c | 92.12c | −0.3 ± 1.3 |
| NBA+NHL, flat, no news | 6,181 | 91.13% | 90.62c | 90.49c | +0.5 ± 0.4 |
| NBA+NHL, up 3+ points, no news | 561 | 90.73% | 90.05c | 80.19c | +0.7 ± 1.3 |
| NCAAB, down 3+ points | 168 | 82.74% | 88.55c | 93.66c | −5.8 ± 3.8 |
| NCAAB, up 3+ points | 3,560 | 93.01% | 92.60c | 76.36c | +0.4 ± 0.6 |

After a no-news move the last price is right and the first price is wrong by the size of the move. That is an argument for pricing every leg off its latest quote at placement, not for a new flag. NCAAB down-moves lean worse (1.5 SE); NCAAB legs were already barred from Kalshi tickets by the pre-bet audit check `zero_ncaab_on_kalshi` when I last read it on Dec 26. Gap 6 needs a multi-book quote history; the only one on disk is a compressed parquet this runner cannot open. **Not tested.**

### 6.6 Simulation note and display features

- **Joint player simulation (group C).** CLA-104 scored a same-game correlation overlay on 102,784 leg pairs and it did not beat the product of asks. Not re-run.
- **Items 9, 12, 13** (pick card, outbound market link, user-chosen de-vig mode) do not change a leg's probability.
- **Item 10, fair price and worst acceptable price,** already has measured content. Fair price is the mid. The worst acceptable ask is `bid + 5c`: tight legs hit their mid, and legs 8c or wider hit 64% against a 91c ask (CLA-174). Showing those two numbers on the audit line costs nothing and restates an existing rule.

---

## 7. Re-prioritised list

Ranked by measured effect on a 90c+ leg and by cost to keep watching.

| Rank | Item | Why this rank |
|---|---|---|
| 1 | Red light (last 10 at the rung) | Only item with a right-signed gap on both venues and both sides; one counter per leg; undecided at this sample |
| 2 | Per-stat half-lives | Real projection gain, largest in minutes; belongs in the model rebuild queue (EXT-002), not in the gate |
| 3 | Median inversion with fitted dispersion | Useful only where no quote exists; gives EXT-001 a sharper design |
| 4 | Goalie starter probability | Clean model, moves the goals-against tail, no priced legs to test |
| 5 | Minutes-sum audit check (from gap 4) | Telemetry for post-mortems; no leg effect shown |
| — | NO-over-YES preference, move flags, team-total rescale, raw green light | Rejected |

---

## 8. Shadow specification

### 8.1 Features and thresholds

| Field | Definition | Threshold |
|---|---|---|
| `l5`, `l10`, `l20` | Share of the player's last 5/10/20 games before tip in which this leg would have won; null with fewer games | — |
| `light` (Kalshi, mid ≥ 0.90) | green `l10 = 1.0`; yellow `l10 = 0.9`; red `l10 ≤ 0.8` | red sets `flag_red_light` |
| `light` (Dabble) | green `l10 ≥ 0.8`; yellow 0.5–0.7; red `l10 ≤ 0.4` | red sets `flag_red_light` |
| `proj_per_stat` | section 4.1 with (rate, minutes) half-lives: points (40, 3), rebounds (flat, 3), assists (flat, 2), threes (40, 3) | logged only |
| `min_short`, `min_flat` | minutes at half-life 2 and season mean | logged only |
| `p_inv_median` | NB2 tail probability from the nearest 35–65c rung, median reading, dispersion refit weekly on quoted ladders | logged only |
| `p_n1_start` | section 6.4 cell rate | logged for NHL legs |
| `team_min_sum` | sum of projected minutes for the leg's team at the last pre-game forecast | `flag_min_sum` if outside 240 ± 60 |
| `flag_wide` | `ask − bid ≥ 0.08` | existing rule, logged for context |

### 8.2 Pseudocode

```
for leg in candidate_legs(slate):                 # after the builder, before the audit
    hist  = games(leg.player, before=leg.tip)     # most recent first, minutes > 0
    row   = base_fields(leg)                      # ask, bid, mid, width, prot, venue
    row.l5, row.l10, row.l20 = hit_shares(hist, leg.stat, leg.rung, leg.side, leg.venue)
    row.light = band(row.l10, leg.venue)
    row.proj_per_stat = sum(rate(hist, s, HL[s].rate) * minutes(hist, HL[s].min) for s in leg.stats)
    row.flag_red_light = (row.light == "red")
    row.action = "log_only"                       # never blocks, never re-ranks
    row.shadow_stake_usd = 0.0
    write(row)
after settlement: fill row.result, row.graded_utc
```

If a later promotion turns the red flag into a block, the builder replaces the leg with a different player's leg at the same or a safer price. It does not move to a tighter rung on the same player, a Dabble slip is refilled to exactly 16 legs, and `*PROT` stays on every YES prop.

A runnable-shaped version is in `CLA-189_scripts/cla189_gap_shadow_proto.py` (never executed).

### 8.3 Shadow output schema

One JSON line per candidate leg per build. Proposed location (the directory does not exist yet): `research/shadow/cla189_gap_flags/<slate_date>.jsonl`.

```json
{"slate_date":"2026-12-28","asof_utc":"2026-12-28T22:10:00Z","venue":"kalshi",
 "ticker_or_leg_id":"KXNBAREB-…","sport":"nba","player":"…","stat":"player_rebounds",
 "rung":4,"side":"yes","prot":true,"ask":0.93,"bid":0.91,"mid":0.92,"width":0.02,
 "n_prior_games":27,"proj_per_stat":7.4,"proj_global":7.1,"proj_flat":7.0,
 "min_short":31.2,"min_flat":29.8,"l5":1.0,"l10":0.8,"l20":0.9,"light":"red",
 "p_inv_median":null,"inv_main_rung":null,"inv_main_q":null,"p_n1_start":null,
 "team_min_sum":268.0,"flag_red_light":true,"flag_wide":false,"flag_min_sum":false,
 "action":"log_only","shadow_stake_usd":0.0,"result":null,"graded_utc":null}
```

### 8.4 Promotion criteria

All on slate dates from Dec 26, 2026 onward, scored against the mid (Kalshi) or Dabble's implied probability.

| Item | Promote when | Drop when |
|---|---|---|
| Kalshi red light as an audit block | 450+ new red legs on 15+ dates with hit − mid ≤ −1.5 points; pooled with the 285 here, z ≤ −2.5; both halves of the new sample negative; not-red legs within ±1 point of mid | 450 new red legs with hit − mid above −0.5 |
| Dabble red light as a leg replacement rule | 100+ new red legs with hit − implied ≤ −8 points and z ≤ −2 (about two months at the current rate of 1.7 a day) | 100 new red legs with a gap above −3 |
| Per-stat half-lives in the production projection | Paired Brier against current production on 90c+ YES floors ≤ −0.0005 with z ≤ −2 over 20+ dates, and no worse than `min(cal_p, mid)` | No gain after 30 dates |
| Median-inversion fallback pricer | Mean absolute gap to quoted tail mids ≤ 1.5 points on 500+ rungs with dispersion fitted on earlier dates; Brier within 0.0005 of the mid | Gap above 2.5 points |
| Goalie starter probability | A priced goals-against leg class exists and 200+ legs in the under-30% band hit at least 3 points under their mid | — |

Sample-size note for the first row: one 92c leg has an SD of 0.27, so a 2-point gap needs about 740 legs for z = 2 on its own. The pooled test above is the faster honest route; a stand-alone confirmation takes about five weeks at 20 red legs a slate.

---

## 9. What this means for the six priority areas

| Area | Effect of this topic |
|---|---|
| Protected star floors | None to act on. YES floors hit their mid (−0.15 ± 0.60). The red light is the only watch item (−2.7 ± 1.9 on 111 red floors). Protected tickers were not in the panel |
| Right-tail breakouts (NO ceilings) | None. Half-life, anchor and light features all leave NO ceilings at their mid; 95c+ ceilings ran 0.8 under mid |
| Tail-total and spread boosters | Goalie probability does not move the game-total tail. Nothing else here touches totals |
| Dabble 16-leg accuracy | Green lights are a trap (57% on 28 legs). Red legs hit 42% against 57% implied on 24 legs: shadow |
| Combo multiplier efficiency | Unchanged. No feature beat the mid, so no leg earns a better price-to-probability ratio from them |
| Pre-bet and post-mortem audit | Three log-only fields are worth adding: `light`, `team_min_sum`, and the fair / worst-acceptable price pair (mid, bid + 5c) |

---

## 10. Limits

- Priced legs cover 15–17 slate dates of one December. Every leg-level null is a null at that sample: effects under about 1.5 points on 90c+ legs cannot be seen.
- NBA carries almost all of it. NHL enters only through goalies and the points NO series; NCAAB only through line moves. NFL, NCAAF and MLB were not tested.
- The tracker panel has no `*PROT` tickers, and the placed-leg ledger has no last-10 field on protected legs; protected-floor behaviour is inferred from standard twins.
- Box rows miss Nov 18–30, so "games ago" skips that stretch.
- The Kalshi light test excludes threes; the Dabble test includes them.
- The half-dispersion result in 6.1 was chosen in sample; only the walk-forward table should be quoted.
- The comparison with a published maker gap in 6.3 ignores fill selection.
- Gap 6 was not tested, and external figures were not re-verified.
- The Python prototype was never run.

---

## 11. Files

All under `research/claude_architect/reports/CLA-189_scripts/`:

| File | Content |
|---|---|
| `ew_rows.jsonl` | 6,123 NBA player-games with projections at eight half-lives (prior games only) |
| `sse_by_date.jsonl`, `sel_by_date.jsonl` | squared error per date for every half-life pair; choices and test error per fold |
| `legs_hl.jsonl`, `legs_feat.jsonl` | 13,215 Kalshi NBA legs with projections, last-5/10/20 shares, anchor ratio and feature columns |
| `team_anchor.jsonl` | 214 team-games: summed forecast, projected minutes, market team total, actual points |
| `goalie_wf.jsonl` | 6,352 team-games with the walk-forward starter probability and goals |
| `ladders.jsonl`, `ladder_inv.jsonl`, `ladder_grid.jsonl` | 4,790 NBA rung ladders; tail rungs priced under both readings and six dispersion multipliers |
| `dabble_tl.jsonl` | 419 Dabble NBA legs with last-5/10/20 shares |
| `README.md` | the `jq` programs and check values |
| `cla189_gap_shadow_proto.py` | unexecuted prototype of section 8 |
