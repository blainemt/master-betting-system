# CLA-878: Live and sharp-market integration, follow-through on CLA-800 (translator refit stage T800), pass 3

**Worker:** Claude Architect, Worker 2. **Run:** 2026-12-30, 01:52 to about 02:40 PT. **Mode:** research, spec and prototype only. I placed no bets, sent or accepted no RFQs, touched no Dabble slip, edited no production code, restarted nothing, opened no SQLite database, made no network call, and changed no git state.
**Parent:** CLA-800 (`cla-800_implementation_prototype_follow_through_on_report_cla_768_li.md`). CLA-800 built T800, which reprices production's book-to-probability translator with fitted SDs. It left five items open: the NFL shape model, the NBA blowout-tail check, NHL (no outcome data), a forward check on new slates, and how the stage behaves under steam, staleness and in-play state. **This pass tests all five with new data.** CLA-800's NBA and NFL SD fits are not repeated.
**Holdout:** every outcome used is from a game before Dec 27. NFL: games to Dec 26. NBA: games to Dec 25. NHL: games Nov 27 to Dec 21. The Dec 26–29 pool files were read for quotes only; no result from Dec 27 onward was opened.
**Runner note:** `python3` needed approval and was not used. Every number comes from inline `jq`. The Python sketch in §5 is **not executed**. Files are in `research/claude_architect/reports/CLA-878_scripts/` (see its `README.md`).
**Personas:** Devon builds (§4–§6, §10), Maya red-teams (§8), Sora explores (§9).

---

## 0. Verdict

**SHADOW. T800 moves to v1.1 (NBA margin and team-total SDs only) and gains a staleness and edge gate, T878. Two of CLA-800's open hypotheses are rejected. NHL gets its first outcome test, which produces one translator candidate (Poisson/Skellam) and two leads. Nothing is promoted.**

1. **The NFL score-lattice translator fails its bar.** CLA-800 set the bar at walk-forward log loss better than production at t ≥ 3.0, game-clustered. A kernel lattice built only from earlier seasons, scored on 2023–2026 (1,085 games):

   | Side | Strike-legs | Production gap (SE) | SD refit gap | Lattice gap | Lattice vs production, paired t | Lattice vs SD refit, paired t |
   |---|---|---|---|---|---|---|
   | Team total YES | 18,671 | +2.57 (0.41) | +1.76 | +1.25 | **+2.04** | +0.16 |
   | Team total NO | 19,515 | −0.25 (0.51) | −1.03 | −0.23 | **−2.19** | −1.01 |

   Gap = hit rate − model p, in pp. The lattice repairs low strikes (10 points and under: +2.3 to +2.9 pp → −0.4 to +0.4) but adds nothing over a plain SD change, and it loses on the NO side. The legs it lifts over a 90% floor hit 90.8%, so it unlocks no hidden 92%+ legs. **Rejected.** What is left of the YES bias sits at strikes 11–21 and is a **mean** problem: in every test season actual team scoring ran 0.3–0.75 points above production's implied mean (§3.1).

2. **The NBA refit holds on two new slates.** T800's NBA fit, frozen on Dec 22, was run on every pool build from Dec 26 19:19 to Dec 29 23:53 PT (215 builds). On the two slates CLA-800 never saw (Dec 29, 9 games; Dec 30, 6 games):
   - derived team totals: production −2.5c and −2.8c against the Kalshi mid; refit −0.5c and −0.8c;
   - moneyline-margin spreads: production +2.3c and +3.3c; refit +0.2c and +0.8c.

   The refit is closer to the mid on 147 of 156 new markets. Mean |refit − mid| is 0.70–1.23c by slate, so CLA-800's "≤ 1c" criterion passes on 3 of 4 slates for each leg type.

3. **The NBA game-total refit should be dropped (v1.1).** On all four slates and all 7 game-total markets, the fitted total SD of 17.25 moves the price **away** from the mid (+0.7 to +0.9c → +1.4 to +1.8c). The outcome evidence for that SD was null in CLA-800 (gap +1.5, SE 1.7). T800 v1.1 keeps production's 18.0 for NBA totals.

4. **NBA blowout-tail veto rejected.** After the refit, NBA spread NO is level in every probability and strike-size bucket (gaps +0.2 to +2.0 pp, none beyond 1.2 SE). The 816 "false 90%" legs are spread across strikes (mean 19.5 points), not concentrated in the tail. No `z_fit` veto is needed.

5. **NHL, first outcome test (139 games, Nov 27–Dec 21, DraftKings pregame lines).** Production's normal model is over-confident on three of four NHL leg types; a Poisson/Skellam model is level on all four.

   | Leg type | Legs at production p 85–97% | Hit | Production gap (SE) | Poisson/Skellam gap |
   |---|---|---|---|---|
   | Team total YES | 348 | 89.9% | −2.2 (1.7) | −1.2 |
   | Team total NO | 372 | 90.1% | −2.2 (1.6) | +0.9 |
   | Puck line NO | 524 | 90.8% | −1.3 (1.5) | +0.0 |
   | Game total NO | 250 | 87.6% | **−5.3 (2.7)** | −2.2 |

   No paired log-loss test reaches t = 3 (best 1.52); 139 games is too few. Poisson/Skellam goes to shadow as `sharp_p_pois`. It is not promoted.

6. **The bias reaches selection at scale.** `best_p` equals raw `sharp_p` on 93.6% of pregame team-leg snapshots. On the Dec 29–30 slates, 63 markets clear the `best_p − ask ≥ +1.5c` booster rule only because of the translator: 20 NBA spreads (8 of 15 games), 19 NHL team totals and 24 of 26 NHL puck lines. None clears it after the refit.

7. **Steam adds no boost; staleness and in-play need gates.**
   - Between consecutive builds, the refit sharp price moved 1c or more in 12 of 5,120 NBA leg-pairs. The mid followed at once in 3, and showed no follow-through after that.
   - 135 of 215 builds (63%) carry in-play legs priced by the full-game model; `best_p` is that invalid value on 98% of them, and it sits 5.8c from the mid on average.
   - 8.2% of sharp-priced snapshots rest on fewer than 3 books (NHL 12.3%). 185 NBA snapshots carried book data up to 261 minutes old.

**Dollars.** Take a 5-leg, $2.50 booster ticket built from NHL team-total legs in production's 85–97% band. Production's average price there is 92.2%, which gives a joint probability of 66.6%. At the measured 90.0% per leg it is 59.0%. At a fair multiplier, production's number claims an expected return of $2.82 on the $2.50 stake; the outcome-based number is $2.50. **About $0.32 per $2.50 ticket is translator artefact.**

---

## 1. What this pass adds

| Open item from CLA-800 | Test here | Section |
|---|---|---|
| §10.1: NFL score-lattice translator, bar t ≥ 3.0 | Kernel lattice, expanding walk-forward, 2023–2026, paired game-clustered log loss | §3.1 |
| §8.1: forward check, "mean \|fit − mid\| ≤ 1c on 8 of 10 slates" | 215 builds, 4 slates (2 new), market-averaged | §3.2 |
| §10.2: hazard-of-blowout veto on NBA spread NO | Calibration by strike distance, strike size and favourite status | §3.3 |
| §3.3: "NHL stays unfitted" (no outcome data) | 139 games with DraftKings lines joined to finals; production vs Poisson/Skellam | §3.4 |
| §10.3: translator disagreement as a staleness probe | Mid-anchored SD ratio per sport, fitted on one set of slates, tested on the next | §3.5 |
| Brief: live sharp-book steam | Build-to-build changes in refit sharp price vs the mid, lead and lag | §3.6 |
| Brief: staleness and in-game state | `sharp_age_min`, book count and in-play counts over 20,206 snapshots | §3.7 |
| §3.4: who reads `best_p` (one pool) | Edge-rule and floor counts on two full slates | §3.8 |
| T800 prototype | T878 gate: v1.1 fit table, staleness, thin-book, steam-hold and phantom-edge flags; executed | §5 |

---

## 2. Data, timing and leakage controls

| Input | Rows | Window | Use |
|---|---|---|---|
| `CLA-800_scripts/nfl_g800.jsonl` → `nfl_team878.jsonl` | 5,980 team-games | 2016 to Dec 26, 2026 | Production's implied team mean (exact replica formula) and the final score |
| `CLA-800_scripts/nfl_leg800.jsonl` → `nfl_tt_test878.jsonl` | 78,119 team-total strike-legs | seasons 2023–2026, games before Dec 27 | Lattice test set |
| `CLA-800_scripts/nba_leg800.jsonl` | 6,471 spread strike-legs | Dec 1–25 | Strike-distance check |
| `data/raw/nhl_v2/espn/*.json` + `CLA-073_scripts/nhl26_actual.jsonl` → `nhl_g878.jsonl` | 139 games | Nov 27 to Dec 21 | DraftKings moneyline, total and over/under prices while the game was still scheduled; final goals (shootout winner +1) |
| `data/prewarm_pool/pool_2026122[6-9]T*.json` → `pool_sharp878.jsonl` | 215 builds, 20,206 sharp-priced leg snapshots | Dec 26 19:19 to Dec 29 23:53 PT | Quotes, `sharp_p`, `sharp_source`, `sharp_age_min`, `sharp_books`, `best_p`, `phase`. **No outcomes** |

- **Prediction timestamps.** NFL uses the nflverse closing line (pre-kickoff). NHL uses the DraftKings line captured while the event status was `STATUS_SCHEDULED`. NBA uses the DraftKings open (CLA-800 §2). Each precedes the outcome it is scored against.
- **Walk-forward.** The NFL lattice for test season S uses only seasons before S (expanding from 2016). The NBA SDs are CLA-800's weekly walk-forward fits. The NHL Poisson/Skellam model has no fitted parameter: its only inputs are the book total and moneyline.
- **Pre-set choices.** Lattice kernel width 1.5 points, shrinkage of 20 pseudo-observations toward production's price, bin centres every 0.5 point. One sensitivity run at width 2.5. No tuning on the test seasons.
- **Scoring.** Each model is scored on its own 85–97% band and on a common set (legs in either model's band). SEs and paired tests are clustered by game: every strike in a game shares one outcome draw.
- **Mid-anchored ratios (§3.5)** are fitted to quotes on the Dec 26–28 slates and tested on quotes of the Dec 29–30 slates. They use no outcome. When they are scored against NHL outcomes in §3.4, the games (to Dec 21) pre-date the quotes; that is a cross-check of the mid, not a walk-forward.
- **NHL join.** ESPN codes TB, SJ, LA and NJ were mapped to TBL, SJS, LAK and NJD. 11 scheduled games on Dec 26 had no final in the extract (it ends Dec 22) and were dropped.
- **Sports.** Outcome tests: NFL, NBA, NHL. Quote-only: NBA, NHL, NFL, NCAAF, NCAAB. MLB is out of season. No other sport appears.

---

## 3. Results

### 3.1 NFL: the score lattice does not beat a plain SD change

**Model.** For a team with production-implied mean μ, the lattice probability of scoring k or more is the kernel-weighted share of earlier-season team-games (weights exp(−(μᵢ − μ)²/(2·1.5²))) with score ≥ k. It is shrunk toward production's price with 20 pseudo-observations. Because it is built from real scores, it keeps the bunching on 3, 7, 10 and 14 that a normal curve smooths away.

**Common set, seasons 2023–2026 (`q1_nfl_lattice_eval.jsonl`).** Paired Δ = production log loss − model log loss, so positive favours the model.

| Side | Model | Gap (SE 0.41 / 0.51) | Brier | Log loss | Paired Δ vs production (SE) | t |
|---|---|---|---|---|---|---|
| YES, 18,671 legs | Production (SD 9.55) | +2.57 | 0.0565 | 0.2224 | | |
| | SD refit (9.14–9.17, walk-forward) | +1.76 | 0.0562 | 0.2199 | +0.00255 (0.00046) | **+5.49** |
| | Lattice, width 1.5 | +1.25 | 0.0562 | 0.2197 | +0.00273 (0.00134) | +2.04 |
| | Lattice, width 2.5 | +1.48 | 0.0566 | 0.2222 | +0.00023 (0.00169) | +0.13 |
| NO, 19,515 legs | Production | −0.25 | 0.0725 | 0.2687 | | |
| | SD refit | −1.03 | 0.0726 | 0.2694 | −0.00069 (0.00062) | −1.11 |
| | Lattice, width 1.5 | −0.23 | 0.0728 | 0.2703 | −0.00165 (0.00075) | −2.19 |
| | Lattice, width 2.5 | +0.18 | 0.0730 | 0.2716 | −0.00297 (0.00117) | −2.54 |

**By season, YES side, lattice vs production:** t = −0.47, +1.62, +0.85, +4.03 for 2023, 2024, 2025, 2026. One season carries the pooled result.

**Where the lattice helps and where it does not (YES, lattice's own 85–97% band):**

| Strike (points) | Legs | Hit | Lattice p (gap, SE) | Production p (gap) |
|---|---|---|---|---|
| 7 and under | 4,249 | 94.2% | 94.6 (−0.4, 0.7) | 91.3 (+2.9) |
| 8–10 | 4,924 | 92.9% | 92.4 (+0.4, 0.6) | 90.6 (+2.3) |
| 11–14 | 4,707 | 92.6% | 90.5 (+2.1, 0.7) | 91.0 (+1.7) |
| 15–21 | 2,032 | 93.4% | 88.9 (**+4.4**, 1.0) | 89.3 (+4.1) |

**Floor crossings at 90%:**
- 2,010 YES legs (890 games) sit below 90% under production and at or above it under the lattice. They hit **90.8%**.
- 356 go the other way and hit 91.0%.
- On the NO side, the 490 legs the lattice lifts over 90% hit 87.6%.

Reading:
- **Shape was half the story.** The lattice fixes strikes at 10 and under, which is the bunching effect CLA-800 guessed at. Those legs were never at risk of failing a floor: production prices them at 90.6–91.3% when they hit 92.9–94.2%.
- **The other half is the mean.** At strikes 11–21 the lattice is as under-priced as production. Production's implied team mean against actual scoring (`nfl_team878.jsonl`):

  | Seasons | Mean implied team score | Mean actual | Difference |
  |---|---|---|---|
  | 2016–2022 (lattice training base) | 22.91 | 22.94 | +0.03 |
  | 2023 | 21.58 | 21.90 | +0.32 |
  | 2024 | 22.26 | 23.01 | +0.75 |
  | 2025 | 22.44 | 22.98 | +0.54 |
  | 2026 (to Dec 26) | 22.43 | 23.03 | +0.60 |

  Production reads the closing total as the mean of a normal. In all four test seasons the real mean ran above it. A distribution trained on 2016–2022 cannot see that shift.
- **One paired result from CLA-800 needs restating.** CLA-800 rejected the NFL SD refit on "Brier does not move". Paired and clustered, the refit's YES-side gain is t = +5.5 and its NO-side loss is t = −1.1. The verdict still stands for a single SD (it worsens NO calibration to −1.0 pp), but it shows the YES and NO sides want different treatment. That is the mean shift again, not variance.
- **Decision.** The lattice is **rejected** at CLA-800's bar (pooled t = 2.04 on YES, −2.19 on NO). T800 keeps production SDs for NFL. NFL team-total YES stays a known conservative bias: legs get dropped, never over-trusted.

### 3.2 NBA: the frozen refit against the mid on new slates (quotes only)

T800's NBA fit (margin SD 14.0, team-total SD 11.5, total SD 17.25; frozen at the Dec 22 cutoff) applied to every pregame snapshot. Each market is averaged over its snapshots first, then markets are averaged. Cents against the Kalshi mid.

| Slate | Seen by CLA-800? | Derived team total: markets, production → refit, mean \|refit − mid\| | ML-margin spread: markets, production → refit, mean \|refit − mid\| | Game total (normal shift): markets, production → refit |
|---|---|---|---|---|
| Dec 27 (12 games) | partly | 39, −2.61 → −0.68, 0.80 | 69, +1.56 → −0.45, 0.65 | 3, +0.94 → +1.75 |
| Dec 28 (4 games) | partly | 19, −2.58 → −0.56, 0.90 | 25, +1.92 → −0.36, 0.63 | 1, +0.68 → +1.35 |
| **Dec 29 (9 games)** | no | 36, −2.47 → −0.52, 0.70 | 65, +2.30 → +0.15, 0.84 | 2, +0.88 → +1.72 |
| **Dec 30 (6 games)** | no | 17, −2.76 → −0.81, 1.02 | 38, +3.32 → +0.81, 1.23 | 1, +0.72 → +1.40 |

- **Refit closer to the mid than production:** team totals 109 of 111 markets; spreads 173 of 197; game totals 0 of 7.
- **CLA-800 criterion 3** (mean |refit − mid| ≤ 1c): met on 3 of 4 slates for team totals and for spreads. The Dec 30 slate was quoted 12–20 hours before tip-off, when books are wider; it is the one miss on both.
- **Game totals.** The refit moves away from the mid on every slate. The quotes imply a total SD near 18.9 (ratio 1.05, §3.5), wider than production's 18.0, while the outcome fit said 17.25. With 7 markets and a null outcome test, the honest setting is "no change". **T800 v1.1 removes the NBA total entry.**
- The Dec 26 slate has only 7–15 snapshots per method, from the first evening of pool files, with gaps near −8c. They look like quotes on games at or past tip-off whose phase flag had not yet changed; I did not verify that. They are excluded from the table.

### 3.3 NBA spread NO: no blowout-tail signature after the refit

Dec 1–25, 134 games, walk-forward SDs (`q2_nba_spread_tail.json`). Gap in pp (game-clustered SE).

| Refit probability | Legs | Hit | Refit gap | Production gap |
|---|---|---|---|---|
| 80–85% | 744 | 83.9% | +1.2 (2.0) | −3.1 |
| 85–90% | 916 | 89.1% | +1.5 (1.8) | −2.5 |
| 90–94% | 1,081 | 93.0% | +0.8 (1.4) | −2.4 |
| 94–97% | 1,238 | 96.8% | +1.1 (1.0) | −1.2 |
| 97–99% | 1,033 | 98.1% | +0.2 (0.8) | −1.1 |

| Strike (points), refit band 85–97% | Legs | Refit gap | Production gap |
|---|---|---|---|
| under 10 | 286 | +2.0 (3.2) | +0.4 |
| 10–15 | 462 | +1.5 (2.2) | −1.0 |
| 15–20 | 725 | +0.2 (1.9) | −2.9 |
| 20–25 | 765 | +0.4 (1.9) | −2.9 |
| 25 and over | 1,009 | +1.7 (1.6) | −1.8 |

- The refit is level across the whole range. Production is over-confident in every bucket, most at strikes 15–25.
- The 816 legs production puts over 90% and the refit does not: mean strike 19.5; 188 under 15, 462 at 15–25, 166 at 25 or more. They hit 91.3% on the favourite's side (529 legs) and 89.2% on the underdog's (287).
- Production's error is largest for small favourites (win z-score 0–0.5): −3.6 pp (SE 2.6), against −0.8 for underdogs.
- **Sora hypothesis 2 from CLA-800 is rejected.** A wider SD is the whole repair; there is no separate tail to veto, and `z_fit` is not a risk feature for NBA spreads.

### 3.4 NHL: production's normal model against outcomes

**Replica.** `prewarm_pool.py:800–905` with NHL constants (total SD 2.2, margin SD 2.3): moneyline → margin, total → game mean, share heuristic → team mean, team SD 2.2/√2. DraftKings is one book; production uses a multi-book consensus.

**Comparators.**
- **Mid-anchored normal:** SD ratios that put the translator on the Kalshi mid (§3.5): team SD × 1.15, margin SD × 1.25.
- **Poisson/Skellam:** team goals ~ Poisson(team mean); margin = difference of two independent Poissons; game goals ~ Poisson(game mean). No fitted parameter.

**Each model's own 85–97% band** (`q5_nhl_outcome_eval.jsonl`; 139 games; gap in pp, game-clustered SE):

| Leg type | Production: legs, gap | Mid-anchored: legs, gap | Poisson/Skellam: legs, gap |
|---|---|---|---|
| Team total YES | 348, −2.2 (1.7) | 343, +1.4 (1.4) | 300, −0.7 (1.5) |
| Team total NO | 372, −2.2 (1.6) | 416, −1.0 (1.6) | 523, +0.5 (1.3) |
| Puck line NO | 524, −1.3 (1.5) | 512, **+4.1 (1.0)** | 548, +0.6 (1.4) |
| Game total NO | 250, −5.3 (2.7) | not fitted | 366, −2.1 (2.3) |

**Legs production prices above 97%:**

| Leg type | Legs | Hit | Production p (gap, SE) | Poisson/Skellam p (gap) |
|---|---|---|---|---|
| Team total NO | 537 | 97.2% | 99.1 (−1.9, 0.9) | 97.4 (−0.1) |
| Game total NO | 318 | 95.9% | 99.0 (−3.1, 1.5) | 97.3 (−1.3) |
| Puck line NO | 199 | 99.5% | 98.2 (+1.3, 0.5) | 97.5 (+2.0) |

**Common-set paired log loss** (positive favours the second model): team total NO, production → Poisson t = +1.37; game total NO, production → Poisson t = +1.52; puck line NO, production → Skellam t = −0.59 and mid-anchored → Skellam t = +1.46; team total YES t = −0.20. None is near 3.

**By strike, production's 85–97% band:**

| Leg | Legs | Hit | Production p | Poisson/Skellam p |
|---|---|---|---|---|
| Team total YES 1.5 | 135 | 85.2% | 89.2 | 85.6 |
| Team total NO 5.5 | 248 | 88.7% | 93.0 | 89.6 |
| Puck line NO 2.5 | 157 | 91.1% | 90.0 | 88.7 |
| Puck line NO 3.5 | 223 | 90.6% | 92.7 | 91.4 |
| Puck line NO 4.5 | 116 | 91.4% | 95.0 | 93.6 |
| Game total NO 9.5 | 139 | 89.9% | 92.8 | 89.7 |
| Game total NO 10.5 | 61 | 91.8% | 96.4 | 93.1 |

Reading:
- **Goals are counts, and the normal's tails are too thin.** A team scored 6 or more in 28 of 248 in-band team-games (11.3%); production said 7.0%, Poisson 10.4%. A game reached 10 or more goals in 14 of 139 (10.1%); production said 7.2%, Poisson 10.3%.
- **Poisson/Skellam is level on all four leg types within one SE** (largest gap −2.1 on game totals). Production is off by 2.2 pp on both team-total sides and by 5.3 pp on game-total NO.
- **The standing-order booster "NHL NO Over 9.5 goals"** hit 89.9% unfiltered in this window (n = 139, SE 2.6). The goalie, xG and referee filters the standing orders require were not applied here. This is the base rate those filters must beat, not a verdict on the filtered leg.
- **The mid-anchored normal breaks puck lines.** It prices puck-line NO legs at 91.4% that hit 95.5% (z = 4.0). Either the Kalshi mid under-prices puck-line NO, or a single normal SD cannot follow the mid across strikes. See lead L2 in §3.5.
- **Power.** 139 games gives SEs of 1.3–2.7 pp. The level findings are 1.3–2.0 SE each. They agree in sign across team-total YES, team-total NO and game-total NO, and they agree with the quote evidence in §3.5. That is enough to shadow, not to promote.

### 3.5 Mid-anchored SD ratios: do they transfer to the next slates? (quotes only)

For each sport and method, one ratio r multiplies production's SD. It is chosen to minimise squared (translator − mid) on pregame snapshots of the Dec 26–28 slates, then applied unchanged to the Dec 29–30 slates (`q3_mid_anchor_fit.jsonl`). Mean |translator − mid| in cents, market-averaged.

| Sport, method | r | Test markets (games) | Production | Mid-anchored | Outcome-fit ratio (CLA-800) |
|---|---|---|---|---|---|
| NBA team total NO | 0.90 | 26 (14) | 2.37 | 0.60 | 0.90 |
| NBA team total YES | 0.85 | 27 (15) | 2.76 | 0.67 | 0.90 |
| NBA ML-margin spread | 1.15 | 98 (15) | 2.46 | 0.94 | 1.17 |
| NBA game total | 1.05 | 3 (3) | 0.83 | 0.13 | 0.96 |
| **NHL team total NO** | 1.15 | 25 (16) | 2.96 | 0.70 | none |
| **NHL team total YES** | 1.15 | 20 (16) | 2.91 | 0.92 | none |
| **NHL puck line NO** | 1.25 | 22 (16) | 4.24 | 0.63 | none |
| NCAAF team total YES | 0.80 | 6 (3) | 2.49 | 1.61 | none |
| NCAAF team total NO | 0.90 | 3 (3) | 1.30 | 1.37 | none |
| NCAAF ML-margin spread | 0.85 | 10 (3) | 1.23 | 2.48 | none |

Not testable on a second set of slates: NFL (Dec 27–28 games only: spread production −3.10c on 25 markets, team total YES −0.34c, NO −1.49c, game total +0.90c) and NCAAB (Dec 30 only: spread +0.87c on 73 markets, total +1.73c on 43).

Reading:
- **NBA: quotes and outcomes agree on margin and team-total SDs** (1.15 vs 1.17; 0.85–0.90 vs 0.90). They disagree on the game-total SD, which is why v1.1 drops it (§3.2).
- **NHL: production sits 2.9–4.2c above the mid on every team leg type, on both sets of slates.** One ratio per method puts it within 1c on unseen slates. For team totals this matches the outcome test: production is about 2.2 pp too high and Poisson is level.
- **NCAAF does not transfer** (3 games per side). It stays unfitted.

**Two NHL leads from joining §3.4 to pool quotes** (market-averaged over all pregame snapshots):

| Leg | Pool markets (games) | Mid | Ask | Production | Historical hit, legs at production p 85–97% |
|---|---|---|---|---|---|
| Team total NO 5.5 | 45 (32) | 91.9c | 94.1c | 94.7% | 88.7% (248) |
| Team total YES 1.5 | 39 (31) | 84.4c | 86.4c | 86.9% | 85.2% (135) |
| Puck line NO 2.5 | 42 (33) | 84.6c | 85.5c | 89.0% | 91.1% (157) |
| Puck line NO 4.5 | 10 (10) | 94.0c | 95.8c | 93.5% | 91.4% (116) |

- **L1, NHL team total NO 5.5 looks over-priced at the ask.** Hit 88.7% against a 94.1c ask: about −5.4 pp, z about −2.7 with a binomial SE of 2.0. Poisson says 89.6%.
- **L2, NHL puck line NO 2.5 looks under-priced at the ask.** Hit 91.1% against an 85.5c ask: about +5.6 pp, z about +2.5. This is the class CLA-768 measured at +3.6c and G768 blocks.
- **Both are leads only.** The outcomes are Nov 27–Dec 21 and the quotes are Dec 26–29, so legs and prices are not matched. Neither reaches 3.0. The G768 block on NHL puck-line NO stays in force.

### 3.6 Steam: build-to-build changes in the refit sharp price against the mid

NBA pregame legs present in two consecutive builds (about 15 minutes apart), Dec 26–29. Δfit is the change in `sharp_p_fit`; Δmid is the change in the Kalshi mid. Slopes are ordinary least squares and are descriptive (not clustered).

| Measure | ML-margin spread | Derived team total |
|---|---|---|
| Leg-pairs (markets, games) | 2,756 (155, 33) | 2,364 (96, 32) |
| Pairs where the mid moved | 456 (16.5%) | 451 (19.1%) |
| Pairs where the refit moved ≥ 0.5c | 32 (1.2%) | 48 (2.0%) |
| Pairs where the refit moved ≥ 1c ("steam") | 7 | 5 |
| Same step: Δmid on Δfit, slope (r) | 0.25 (0.09) | 0.49 (0.23) |
| Lead: next Δmid on this Δfit, slope (r) | 0.03 (0.01) | 0.10 (0.05) |
| Gap closure: Δmid on (refit − mid), slope (r) | 0.052 (0.15) | 0.066 (0.18) |
| Same, with production's gap | 0.032 (0.11) | 0.054 (0.16) |

**The 12 steam events (7 on spreads across 5 games, 5 on team totals across 4 games):** the mid moved the same way in the same build in 3, was flat in 7 and moved the other way in 2. Of the 10 with a following build, the mid then moved with the steam in 2 and against it in 2.

Reading:
- **Main-line steam barely reaches an 85–97% strike.** A 1-point move in an NBA total shifts a far team-total strike by well under 1c. The mid changes ten times more often than the book-implied tail price does.
- **There is no usable lead.** The next-build slopes are 0.03 and 0.10 with r under 0.05. This matches CLA-113 and the CLA-586–644 family: steam passes through to the mid one for one, with nothing left to harvest.
- **The mid drifts toward the refit by 5–7% of the gap per build**, a little faster than toward production. That is a second, weak confirmation of the fitted curve. It is not a trading signal.
- **Use:** steam is a **hold**, not a boost. When the usable sharp price moves 1c or more and the mid has not followed by 0.5c, re-quote the leg at the next build (`STEAM_HOLD_1C`, §5). At 12 events in 5,120 leg-pairs, the hold costs almost nothing.

### 3.7 Staleness and in-game state over 215 builds

20,206 sharp-priced leg snapshots (`q4_staleness_edge.json`).

| Check | NBA | NHL | NFL | NCAAF | NCAAB | All |
|---|---|---|---|---|---|---|
| Snapshots | 7,204 | 8,208 | 2,033 | 1,659 | 1,102 | 20,206 |
| `sharp_age_min` > 20 | 185 (max 261 min) | 0 | 0 | 0 | 0 | 185 (0.9%) |
| `sharp_age_min` > 5 | 3,425 | 3,785 | 952 | 763 | 439 | 9,364 (46%) |
| `sharp_books` < 3 | 406 | 1,008 | 99 | 66 | 78 | 1,657 (8.2%) |
| In-play with a sharp price | 964 | 895 | 443 | 190 | 4 | 2,496 (12.4%) |

- **In-play contamination is routine.** 135 of 215 builds (63%) hold at least one in-play leg with a `sharp_p`. That is 1,149 distinct legs; 2,179 of the snapshots come from a full-game model method, which is invalid once the game has started. `best_p` equals that value on 2,445 of 2,496 (98%). The mean |`sharp_p` − mid| on them is 5.8c. CLA-800 saw 8 such legs in one pool; it is the normal state on game nights.
- **Stale books are rare but extreme.** The 20-minute rule from CLA-768 would have fired on 0.9% of snapshots, all NBA, with ages up to 4.4 hours.
- **Thin consensus is common in NHL.** 12.3% of NHL sharp prices rest on 1 or 2 books.
- **`best_p` is raw `sharp_p` on 16,444 of 17,572 pregame team-leg snapshots (93.6%).** Only 1,138 have a model price to blend.
- **Injury news could not be tested.** The injury snapshot feed stopped on Dec 27 at 16:45 PT (CLA-808), so no pool in this window has a matching news stamp. The rule in §4 is specified and untested.

### 3.8 What the translator does to selection on two full slates

Last pregame snapshot of each market, Dec 29 and Dec 30 slates. "Refit" is T800 v1.1 for NBA and the mid-anchored ratio for NHL (the NHL rows therefore show the size of production's premium over the mid, not an independent test).

| Class | Markets (games) | Clear `sharp − ask ≥ +1.5c`: production | Same, refit | ≥ 90% under production, < 90% under refit |
|---|---|---|---|---|
| NBA ML-margin spread NO | 103 (15) | **20 (8 games)** | 0 | 5 |
| NBA derived team total | 53 (15) | 0 | 0 | 0 |
| NHL derived team total | 48 (16) | **19 (13 games)** | 0 | 10 |
| NHL puck line NO | 26 (16) | **24 (16 games)** | 0 | 7 |

- 63 markets pass the booster edge rule in `dec28_conv/build_rungs.py:24` on production's number. For NBA spreads and NHL team totals, both the outcome tests and the mid say that edge is not real. For NHL puck lines the outcome test is on production's side (L2), so that count is an open question, and the class is blocked by G768 either way.
- A floor of min(mid, production `sharp_p`) would cut NBA team totals by 2c or more on 34 of 53 markets. With the refit it does so on 3. This is the cost of using production's number as a veto, and the reason `p_floor` uses the refit.

---

## 4. Integration spec: timing, staleness, and how the stage gates or boosts a leg

T878 replaces T800 as **stage S0b** of the CLA-768 pipeline. It runs at every pool build and again in the pre-bet audit. It never raises a leg's probability above the mid.

| Step | Input | Rule | Effect |
|---|---|---|---|
| 1. Phase | `phase` | Not pregame and method is `ML_MARGIN`, `DERIVED_TT` or `NORMAL_SHIFT` → `INPLAY_INVALID` | Sharp price ignored; floor = mid. In-play boosters stay blocked by G768 |
| 2. Freshness | `sharp_age_min` | > 20 minutes → `SHARP_STALE` | Sharp price ignored; floor = mid; REVIEW line |
| 3. Depth | `sharp_books` | < 3 books → `SHARP_THIN` | Same |
| 4. News | injury feed stamp, build time | An Out or Doubtful change for a top-3-usage player on either team, stamped later than (build time − `sharp_age_min`) → `NEWS_AFTER_SHARP` | Hold the leg until a build whose book data post-dates the news by 10 minutes or more. **Specified, not tested: the injury feed has been down since Dec 27 16:45 PT.** While it is down, the pre-bet audit must say so on every ticket |
| 5. Translate | `sharp_p`, `sharp_source`, `line` | Fit table v1.1 (§5) → `REFIT`, `PROD_KEEP`, `EXACT_PASS` or `FIT_UNAVAILABLE` | Sets `sharp_use` |
| 6. Floor | mid, `sharp_use` | `p_floor` = min(mid, `sharp_use`) when `sharp_use` exists, else the mid | Blaine's requested probability floor is checked against `p_floor`. The ladder probability stays the mid (CLA-768 §4) |
| 7. Edge | `sharp_p`, `sharp_use`, ask | `PHANTOM_EDGE_15` when production clears +1.5c over the ask and `sharp_use` does not, or is absent | Shadow veto on any `best_p − ask` admission rule |
| 8. Steam | previous build's row | \|Δ`sharp_use`\| ≥ 1c and \|Δmid\| < 0.5c, pregame → `STEAM_HOLD_1C` | Re-quote at the next build. A hold, never a boost |

**Timing.**
- Pool builds run about every 15 minutes. A ticket uses the most recent build. If that build is more than 15 minutes old at placement, rerun T878 first.
- Inside 60 minutes of the first start time on the ticket, the freshness threshold should tighten to 10 minutes. This is a proposal: 46% of snapshots carry data older than 5 minutes, so a 5-minute rule would fire on half the pool and is not practical.
- NHL slates: goalie and injury confirmation arrives around 2:30 PM PT. Team-total and puck-line translator values built before that should carry `SHARP_STALE` for any game whose confirmed goalie differs from the expected one. That needs the goalie feed joined at build time (Devon D5).

**Boosts.** None. No test here or in CLA-768/CLA-800 found a book-derived number that beats the mid on team legs. The translator's job is to veto a rich or stale Kalshi quote and to stop phantom edge from reaching a builder.

**By leg class:**

| Class | T878 behaviour |
|---|---|
| `*PROT` YES player floors | `NO_SHARP` (no game-line translator). Unchanged: protected, 96c+ per CLA-734/CLA-768 |
| NBA spread NO, NBA team totals | `REFIT`; `p_floor` = min(mid, refit) |
| NBA game total NO | `PROD_KEEP` (production SD 18.0); `p_floor` = min(mid, production) |
| NFL team legs | `FIT_UNAVAILABLE`; floor = mid. Team-total YES is conservatively priced by production (+2.4 to +2.6 pp) |
| NHL team totals, puck lines, totals | `FIT_UNAVAILABLE`; floor = mid. `sharp_p_pois` logged in shadow once the raw book inputs are stamped (D2) |
| NCAAF, NCAAB, MLB | `FIT_UNAVAILABLE`; floor = mid. NCAAB stays off live tickets |
| Any in-play leg | `INPLAY_INVALID`; mid only |

---

## 5. Prototype T878 (`CLA-878_scripts/t878_gate.jq`, executed)

**Input:** two consecutive pool files, slurped: `[previous, current]`. **Output:** `rows[]` (`cla878.translator_gate_shadow.v1`) and `summary` (`cla878.translator_gate_summary.v1`).

**Fit table v1.1:**

| Sport | Margin SD | Team-total SD | Total SD | Change from v1 |
|---|---|---|---|---|
| NBA | 14.0 | 11.5 | production (18.0) | total entry removed (§3.2) |
| NFL, NHL, NCAAF, NCAAB, MLB | production | production | production | none |

**Thresholds:** `stale_min` 20; `thin_books` 3; `edge_bar` 0.015; `steam` 0.01; `mid_follow` 0.005; floors 0.85 and 0.90.

**Statuses, in order:**

| Status | Rule | `sharp_use` |
|---|---|---|
| `NO_SHARP` | no `sharp_p` | none |
| `INPLAY_INVALID` | not pregame, model method | none |
| `SHARP_STALE` | `sharp_age_min` > 20 | none |
| `SHARP_THIN` | `sharp_books` < 3 | none |
| `EXACT_PASS` | exact alternate line, h2h or book prop | `sharp_p` |
| `REFIT` | the sport and method have a fit | refit value |
| `PROD_KEEP` | NBA normal-shift total | `sharp_p` |
| `FIT_UNAVAILABLE` | otherwise | none |

**Flags:** `PHANTOM_EDGE_15`, `TRANSLATOR_SHIFT_2C`, `SHARP_INPLAY_FULLGAME_SD`, `SHARP_SD_UNFITTED`, `SHARP_STALE`, `SHARP_THIN`, `FLOOR_FLIP_85`, `FLOOR_FLIP_90` (production `sharp_p` and `p_floor` straddle the floor), `STEAM_HOLD_1C`, `BEST_P_IS_RAW_SHARP` (`best_p` equals an unrepaired `sharp_p`).

**Executed run: builds of Dec 29 23:39 and 23:53 PT (`shadow_t878_pool2353.json`):**

| Item | Value |
|---|---|
| Rows | 242 |
| Statuses | `REFIT` 21, `EXACT_PASS` 8, `FIT_UNAVAILABLE` 114, `SHARP_THIN` 11, `NO_SHARP` 88 |
| Flags | `PHANTOM_EDGE_15` 20, `TRANSLATOR_SHIFT_2C` 8, `SHARP_SD_UNFITTED` 114, `SHARP_THIN` 11, `STEAM_HOLD_1C` 2, `BEST_P_IS_RAW_SHARP` 40 |
| Phantom edge by class | NHL puck line 6, NHL team total 5, NCAAB spread 4, NCAAB total 4, NCAAF spread 1 |
| Legs clearing +1.5c over the ask | production 20; usable sharp 0 |
| Legs at or above a 90% floor | mid 153; `p_floor` 153; production `best_p` 160 |

Production's `best_p` admits 7 more legs at a 90% floor than the mid does in this one build.

**Python sketch (not executed; mirrors the jq):**

```python
C = dict(stale_min=20, thin_books=3, edge_bar=0.015, steam=0.01, mid_follow=0.005)
FIT = {"nba": {"sp": 14.0, "tt": 11.5}}                      # v1.1: no NBA total entry
MODEL = {"ML_MARGIN", "DERIVED_TT", "NORMAL_SHIFT"}

def t878_row(leg, prev, P):
    sp = leg["sport"].lower(); m = method(leg); F = FIT.get(sp)
    pf = refit(leg, m, P[sp], F) if F else None              # CLA-800 formulas, sp and tt only
    live = leg.get("phase", "pregame") != "pregame"
    if m == "NONE":                                   st = "NO_SHARP"
    elif live and m in MODEL:                         st = "INPLAY_INVALID"
    elif (leg.get("sharp_age_min") or 0) > C["stale_min"]:  st = "SHARP_STALE"
    elif (leg.get("sharp_books") or 99) < C["thin_books"]:  st = "SHARP_THIN"
    elif m in ("EXACT", "PROP"):                      st = "EXACT_PASS"
    elif pf is not None:                              st = "REFIT"
    elif sp == "nba" and m == "NORMAL_SHIFT":         st = "PROD_KEEP"
    else:                                             st = "FIT_UNAVAILABLE"
    use = pf if st == "REFIT" else leg["sharp_p"] if st in ("EXACT_PASS", "PROD_KEEP") else None
    mid = mid_of(leg); ask = leg["side_ask"]
    p_floor = mid if use is None else min(mid, use)
    edge_prod = None if leg.get("sharp_p") is None else leg["sharp_p"] - ask
    edge_use = None if use is None else use - ask
    flags = []
    if edge_prod is not None and edge_prod >= C["edge_bar"] and (edge_use is None or edge_use < C["edge_bar"]):
        flags.append("PHANTOM_EDGE_15")
    if prev and leg.get("sharp_p") is not None and prev.get("sharp_p") is not None and not live:
        d_sharp = (use if use is not None else leg["sharp_p"]) - prev["sharp_ref"]
        if abs(d_sharp) >= C["steam"] and abs(mid - prev["mid"]) < C["mid_follow"]:
            flags.append("STEAM_HOLD_1C")
    return dict(translator_status=st, sharp_use=use, p_floor=p_floor,
                edge_prod=edge_prod, edge_use=edge_use, flags=flags)

def nhl_poisson(mu_team, mu_opp, kind, side, line):          # shadow candidate, needs raw book inputs (D2)
    k = int(line + 0.5)
    if kind == "team_total":
        p_yes = 1 - pois_cdf(k - 1, mu_team)
        return p_yes if side == "yes" else 1 - p_yes
    if kind == "spread":                                     # NO on "team wins by more than line"
        return 1 - sum(pois_pmf(x, mu_team) * pois_cdf(x - k, mu_opp) for x in range(k, 16))
    if kind == "game_total":                                 # NO on "over line"
        return pois_cdf(k - 1, mu_team + mu_opp)
```

---

## 6. Shadow-output schema

**`cla878.translator_gate_shadow.v1`**, one row per pool leg per build. It supersedes `cla800.translator_shadow.v1`; the join key is still `ticker` + `side`.

```json
{"schema": "cla878.translator_gate_shadow.v1",
 "fit_version": "cla878_v1.1_nba_sp14.0_tt11.5_total_prod",
 "build_pt": "2026-12-29T23:53:32-08:00",
 "ticker": "KXNCAAMBSPREAD-26DEC30TOLMICH-MICH47", "side": "no", "sport": "NCAAB", "kind": "spread",
 "game": "26DEC30TOLMICH", "phase": "pregame", "protected": false, "line": 46.5,
 "method": "ML_MARGIN", "translator_status": "FIT_UNAVAILABLE",
 "ask": 0.96, "mid": 0.95, "width": 0.02,
 "sharp_p": 0.9938, "sharp_p_fit": null, "sharp_use": null,
 "sharp_age_min": 0.0, "sharp_books": 10, "best_p": 0.9823,
 "edge_prod": 0.0338, "edge_use": null, "p_floor": 0.95,
 "d_sharp": 0, "d_mid": 0,
 "flags": ["PHANTOM_EDGE_15", "SHARP_SD_UNFITTED"]}
```

| Field | Meaning |
|---|---|
| `translator_status` | One of the eight statuses in §5 |
| `sharp_use` | The book-derived probability this stage is willing to use, or null |
| `p_floor` | min(mid, `sharp_use`), or the mid. The number to check against Blaine's floor |
| `edge_prod`, `edge_use` | `sharp_p` − ask and `sharp_use` − ask |
| `d_sharp`, `d_mid` | Change since the previous build (null when the leg is new) |
| Planned additions | `sharp_p_pois` (NHL, after D2); `news_stamp_pt` and `NEWS_AFTER_SHARP` (after the injury feed is restored); `outcome` (appended at settlement) |

**`cla878.translator_gate_summary.v1`**, one per build: `build_pt`, `n_rows`, `status_counts`, `flag_counts`, `phantom_by_sport_kind`, `edge_pass_prod`, `edge_pass_use`, `floor90` {`mid`, `p_floor`, `best_p`}.

**Readers:**
- **Kalshi parlay builder:** probability floors read `p_floor`. Any edge rule reads `edge_use` and skips legs with `PHANTOM_EDGE_15`. Protected Picks stays on for every ticket and `*PROT` stays mandatory on every YES player prop. If a safer rung is at its exposure cap, switch player; T878 never suggests a tighter rung.
- **Dabble 16-leg builder:** team-line legs rank on `sharp_use`, and fall back to the mid-equivalent when it is null. Slips stay exactly 16 legs.
- **Pre-bet audit:** one REVIEW line per ticket listing legs with `PHANTOM_EDGE_15`, `SHARP_STALE`, `SHARP_THIN`, `STEAM_HOLD_1C` or `SHARP_INPLAY_FULLGAME_SD`, plus a line stating whether the injury feed was live at build time.
- **Post-mortem:** append `outcome` beside `mid`, `sharp_p`, `sharp_use` and (NHL) `sharp_p_pois` for the forward tests in §7.

---

## 7. Promotion criteria and multiple testing

Nothing goes live without Blaine's explicit yes.

1. **T800 v1.1 for NBA (calibration repair).** Unchanged from CLA-800 §8.1, with the total entry removed. Progress: criterion 3 (mean |refit − mid| ≤ 1c on 8 of 10 slates) stands at 3 of 4 for team totals and 3 of 4 for spreads. Criteria 1 and 2 need settled legs from the sealed period and wait for Blaine to open it.
2. **NFL.** The lattice is closed. A new candidate must address the **mean**: a walk-forward scoring-level offset (prior-season mean of actual minus implied team score) or a line-as-median correction. Bar unchanged: beats production on 2023–2026 walk-forward log loss at t ≥ 3.0 on YES **without** a NO-side loss beyond t = −1.
3. **NHL Poisson/Skellam (`sharp_p_pois`).** Shadow for 10 or more slates after D2. Promote as the NHL `sharp_use` when, on 400 or more settled NHL team legs across 250 or more games:
   - |mean(y − `sharp_p_pois`)| ≤ 1.5 pp for each of the four leg types;
   - paired, game-clustered log loss beats production's `sharp_p` at t ≥ 3.0 pooled over types;
   - mean |`sharp_p_pois` − mid| ≤ 1.5c on team totals on at least 8 of 10 slates.
4. **Leads L1 and L2 (NHL team total NO 5.5; NHL puck line NO 2.5).** Paper-test on single contracts only. Each needs 300 or more settled legs with the ask recorded at a fixed pregame time, and a game-clustered t ≥ 3.0 on (hit − ask). L2 does not lift the G768 block. L1 can be applied at once as a **shadow** cap: log NHL team total NO 5.5 legs whose ask exceeds the Poisson value by 3c or more.
5. **T878 gates (`INPLAY_INVALID`, `SHARP_STALE`, `SHARP_THIN`, `STEAM_HOLD_1C`, `PHANTOM_EDGE_15`).** These are correctness and hygiene rules, not edges. They need Blaine's yes only. Report after 10 slates: legs each gate held or dropped, and their settled hit rate against the legs kept.
6. **Ledger** (`CLA-878_scripts/multiple_testing_ledger.jsonl`): 226 looks across 7 families in this pass; with CLA-800's 135 the running total is 361 and the Bonferroni bar is about |z| ≥ 3.8.
   - Clears it: the NFL SD refit's YES-side paired gain (t = 5.5). No change is proposed, because a single SD costs NO-side calibration.
   - Clears it: the mid-anchored NHL puck-line miss (z = 4.0). This is a **rejection** of a model proposed in this same pass.
   - Does not clear it: the lattice (2.04), every NHL paired test (≤ 1.52), L1 (−2.7), L2 (+2.5).
   - Nothing is promoted.

---

## 8. Maya (red-team) review

1. **The NHL test is 139 games from one four-week window and one book.** December scoring ran 6.34 goals per game against a mean line of 6.23. If that window was simply high-scoring, the normal model's "thin tails" are partly a level miss. Poisson was given the same mean and still came out level, which argues for shape, but a second window is required.
2. **DraftKings alone is not production's consensus.** Production devigs up to 26 books. A single-book moneyline carries more vig asymmetry on heavy favourites. That could move the implied margin by a few tenths of a goal and matters most at puck line 3.5 and 4.5.
3. **L1 and L2 compare outcomes from one period with asks from another.** The in-band historical legs and the pool legs are not the same selection. Kalshi lists only some strikes, and the pool keeps legs in an ask band. Treat both as hypotheses with a direction, not as measured edge.
4. **L2 sits inside the classic longshot pattern** (a 14c YES on "wins by 3 or more" that pays off 9% of the time), which is exactly where a real mispricing would be. It is also exactly where one high-variance month fools you. The G768 block exists because the last time this class looked cheap it was a translator artefact. The paper test must fix its entry time before looking.
5. **The mid-anchored ratios are fitted to the mid, then "tested" on how close they sit to the mid.** That shows the gap is stable across slates. It does not show the mid is right. §3.4's puck-line result is the proof that the two can part.
6. **§3.8's NHL "0 after refit" is by construction**, for the same reason. The NBA row is the independent one.
7. **The lattice had two pre-set knobs and one sensitivity run.** A different kernel could score better. The by-strike table says why that would not matter: the residual is at strikes where shape is not the problem.
8. **The NFL mean-drift table is descriptive.** Four seasons with the same sign is suggestive and no more (a one-sided sign test gives p = 0.06). An offset fitted on it would chase a trend that rule changes can reverse.
9. **Steam events are few (12).** "No lead" has wide error bars at that count. The claim that matters is the frequency: a 1c tail move per build is rare enough that a hold is nearly free.
10. **Pool snapshots are not independent.** One market appears in up to 60 builds. All quote tables average within market first, and counts are given in markets and games.
11. **The jq program is the reference; the Python sketch is unexecuted.** As in CLA-800, port and run a parity test before wiring anything.

---

## 9. Sora (open exploration): three contrarian hypotheses

For `research/dreamer/CONTRARIAN_BACKLOG.md`. This worker writes only its report.

1. **The line is a median, the model wants a mean.** Production feeds a book total into a normal as its mean. Scores are right-skewed, so the mean sits above the median, and the gap moves with league scoring conditions.
   - Test: for each sport, estimate (mean − median) of the score distribution conditional on the line, walk-forward by season, and add it to the implied mean before any SD or shape step.
   - Prediction: it removes the NFL team-total YES bias at strikes 11–21 without touching the NO side, which a variance change cannot do.
2. **Count-model translators as a family.** NHL goals look Poisson. MLB runs and NHL shots should be negative binomial. Football scores are a compound of scoring events.
   - Test: one generic translator that takes (mean, dispersion) per sport, with dispersion fitted walk-forward. Score against production's normal on tail strikes only.
   - The contrarian part: stop fitting SDs at all for count sports.
3. **Favourite-longshot bias in Kalshi alt-line books, measured directly.** L2 suggests cheap YES longshots are over-bought on puck lines; L1 suggests the opposite on team totals.
   - Test: from the tracker tape, take every team-leg market with a YES ask at or under 15c at a fixed time before start, and score the NO side against outcomes by sport and leg type, game-clustered.
   - If the sign differs by leg type in a stable way, it is a map of where independent NO boosters are cheap and where they are rich, with no book translator in the loop.

---

## 10. Devon: build list (proposals for Blaine; nothing is wired)

| # | Item | Where (proposal) | Size |
|---|---|---|---|
| D1 | Run T878 in shadow at every pool build, keeping the previous build's rows for `d_sharp` and `d_mid`. Write `t878_shadow_<stamp>.jsonl` beside the pool | after `attach_sharp` in `prewarm_pool.py` | small |
| D2 | Stamp the raw book inputs on each team leg: `main`, `p_over_main`, `p_win`, team mean and opponent mean. Needed for `sharp_p_pois` and for any mean-level repair | `attach_sharp` | small |
| D3 | Do not write `best_p` from `sharp_p` when status is `INPLAY_INVALID`, `SHARP_STALE` or `SHARP_THIN` (63% of builds affected by the first alone) | `prewarm_pool.py:1027–1035`, `:1170` | small |
| D4 | Edge rules read `edge_use`; legs with `PHANTOM_EDGE_15` are skipped | `dec28_conv/build_rungs.py:24`, `assign.py:10`, any `--min-best-p` consumer | small |
| D5 | Restore the injury snapshot feed and join it, plus confirmed NHL goalies, at build time so `NEWS_AFTER_SHARP` can run | research feed, zero Grok | medium |
| D6 | NHL outcome table: extend `nhl_g878.jsonl` daily from the ESPN scoreboard files and the box files, so the Poisson/Skellam test reaches 250 games | research cron | small |
| D7 | Paper ledger for L1 and L2 on single contracts, with a fixed pregame entry time | research | small |

---

## Appendix: answers to the brief's priority list

| Priority | Finding |
|---|---|
| Protected star floors | Unaffected. `*PROT` YES legs carry no game-line translator value (`NO_SHARP`). The 96c+ protected-anchor rule stands |
| Right-tail breakouts | Not touched by the team-line translator. Related finding: NHL right tails are fatter than production's normal says (a team scores 6 or more 11.3% of the time against 7.0% modelled) |
| Independent extreme tail-total and spread boosters | NBA: refit confirmed on two new slates; total SD entry dropped; no blowout veto needed. NHL: production over-confident by 2.2 pp on team totals and 5.3 pp on game-total NO; Poisson/Skellam level on all four types. "NO Over 9.5 goals" base rate 89.9% unfiltered (n = 139). NHL team total NO 5.5 looks over-priced at a 94c ask (lead L1). NFL lattice rejected |
| Dabble 16-leg accuracy | Team-line legs should rank on `sharp_use`, never raw `sharp_p`: production's number overstates NHL team-total legs by about 2 pp and NBA spread NO by about 2 pp. Slips stay exactly 16 legs |
| Combo multiplier efficiency | No change to reachable multipliers (the ladder uses the mid). 63 markets on two slates pass a +1.5c edge rule on production's translator value and none on the repaired one; about $0.32 of a $2.50 five-leg NHL team-total ticket's displayed return is phantom |
| Pre-bet and post-mortem auditing | `cla878.translator_gate_shadow.v1` with eight statuses and ten flags; staleness, thin-book, in-play and steam-hold gates measured over 215 builds; injury-news gate specified and blocked on a feed that has been down since Dec 27 |
