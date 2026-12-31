# CLA-964: Walk-forward validation, "Queued for Freebuff Pro" (pass 4)

**Claude Architect, Worker 2 · written 2026-12-30, 07:26 to about 07:52 AM PT · research, spec and shadow prototype only.**

- No bets were placed and no RFQs were created or accepted. No production code was edited, no daemon was touched, and nothing was committed or pushed.
- No SQLite database, `-wal`/`-shm` file or parquet file was opened.
- Every graded row is from a game on or before December 26, 2026. The December 27+ holdout stays sealed.
- `python3` needs approval in this runner, so every number comes from inline `jq` programs (saved in `CLA-964_scripts/README.md`). The Python prototype beside it is **unexecuted**.
- No heavy compute was needed (every pass ran in under a minute), so nothing was sent to Agent37 or Runpod.

**Topic.** The last heading of `research/discovery/external_models_gap_audit_2026-12-23.md` (lines 64–67) lists three Freebuff queue items: EXT-001 (the main line is a median, so alt rungs priced off a mean are wrong), EXT-002 (per-stat decay half-lives, plus an NHL starting-goalie prior) and EXT-003 (sharp-trader execution: 50–70c band, nothing under 30c, resting NO in the tails).

**Earlier passes on this heading, none repeated here:** CLA-198 (walk-forward, pass 1), CLA-288 (prototype), CLA-386 (leg rules), CLA-477 (post-mortem), CLA-569 (cross-sport), CLA-662 (live and sharp). Four sibling pass-4 briefs finished this morning on the audit sections these items came from: CLA-955 (NFL totals), CLA-956 (half-lives on two seasons), CLA-957 (ladder fits on period markets), CLA-961 (trader rules on period markets and MLB strikeout quotes). I read all ten and ran only the two tests they left open.

---

## 1. Verdict

**Promote nothing. One shadow lead is new and worth carrying into the 2027 MLB season; one item is closed for good.**

| Item | Open question after ten briefs | New test in this pass | Result | Verdict |
|---|---|---|---|---|
| **EXT-001** median versus mean on alt rungs | Every earlier test on a quoted ladder covered one month. The prompts asked for a full season. No pass had applied the inversion itself to a full-season ladder | 3,862 Kalshi MLB strikeout ladders, 184 dates (March 25 to September 27, 2026), final pre-game quotes. Each tail rung re-priced from the ladder's own 50% rung with a count model, two ways: line read as the median, line read as the mean | **The claim holds here, for the first time on a quoted ladder.** At 90–95c the market's tail prices match the mean reading and results match the median reading. NO ceilings at 90c+ hit 92.6% against a 93.5c mid (−0.91 ± 0.43 pp). YES floors hit 93.1% against 92.1c (+0.94 ± 0.61). A walk-forward correction removes about 70% of both gaps on later months. Its Brier gain is t −1.1 to −1.4, far short of 3.0 | **Reject for promotion. Shadow lead S964-1** and a shadow veto flag for strikeout NO ceilings. Sealed test registered for 2027 |
| **EXT-002b** NHL starting-goalie prior | CLA-956: "the open question was a test against real tail-total quotes", and no NHL total quotes were on disk | 3,018 Kalshi NHL period-total quotes (336 games, November 6 to December 26) joined to a starter table built from 493 box scores. Tested with an as-of prior **and** with the true starter, which is the best case | No effect. With the true starter known, the tilt is worse than the mid (Brier +0.00039 ± 0.00026). Games with two backups average 6.33 goals against 6.04 with none (difference +0.29 ± 0.35) | **Reject. Close the item.** One 13-game cell is logged as S964-2 |
| **EXT-002a** half-lives | None | No new test | CLA-955 and CLA-956 this morning: fourth and fifth null against the mid, now on two seasons | Closed (unchanged) |
| **EXT-003** trader execution | None after CLA-961 | One cross-check from the strikeout panel | A resting NO bid on a strikeout ceiling at 90c+ would earn +0.05 pp before fees and adverse selection. The tail gap in EXT-001 cancels the half-spread, so "be the NO maker in the tails" pays nothing there | Reject (unchanged) |

What this means for winning legs:

- **NO ceilings on player props.** The standing rule against player NO ceiling traps now has a measured mechanism in MLB. Strikeout ceilings at 90c+ hit 1.9 points under their ask over a full season, in 7 of 7 months. Where the count model sits more than 2c under the mid, they hit 3.5 points under the ask (1,060 legs, both half-seasons negative).
- **Protected star floors.** Strikeout YES floors at 90c+ hit their ask to within 0.2 points. The 2+ strikeout floor hit 94.2% against a 93.4c ask (708 legs), but the excess fell from +3.1 to +1.1 points against the mid between half-seasons. It is a lead, not a rule. `*PROT` stays mandatory on every YES player prop, so this floor is only usable in a parlay if a protected strikeout series exists in 2027.
- **Tail-total boosters.** NHL period "over 0.5 goals" floors, a booster-type class, hit 87.6% against an 88.2c mid and an 89.5c ask (1,030 legs). The goalie prior does not sort them. No booster change.
- **NBA, NCAAB, NFL, NHL today.** Nothing changes. The tail gap is absent on NBA prop ladders and NCAAB lines in December (section 4.6). The leg probability of record stays the tight Kalshi mid.
- **Dabble 16-leg slips.** No change. The market's 50% strikeout line is a true median (49.6% over), so a single-line "more/less" product has no side to prefer at the line.

---

## 2. What was already known, and what was left

| Item | Settled by earlier passes | Left open |
|---|---|---|
| EXT-001, game totals | The closing total is a median in all six sports. The over tail is fatter in NFL and MLB. Kalshi's NFL ladder prices the gap; the production symmetric formula does not (CLA-198, CLA-288, CLA-955) | Nothing testable before the seal opens |
| EXT-001, prop ladders | NBA: re-deriving an outer rung from the 50% rung loses to the rung's own mid (CLA-191, CLA-198, CLA-662). Period markets: four ladder fits tie the mid (CLA-957) | **A full-season prop ladder.** CLA-198 section 2.2 recorded that every leg-level result came from one month, against prompts that required season folds |
| EXT-002a | Minutes want a 2–3 game half-life, rates about 20 games. The projection loses to the mid at 90c+ (CLA-189, 190, 198, 569, 955, 956) | Nothing |
| EXT-002b | The starter is predictable. NHL points legs do not move with it (CLA-198: 2,082 legs) | **Goal-total quotes.** The prior is a claim about goals, and no pass had a quoted goals market to test it on |
| EXT-003 | Bands, sides, the under-30c cut, and a resting-bid replay are all null or negative on five panels (CLA-194, 195, 198, 477, 569, 961) | Real resting fills, which a research worker may not create |

Two sources that no earlier pass on this heading used made the open cells testable:

1. `CLA-934_scripts/p934_legs.jsonl`: 26,098 Kalshi strikeout rungs for 4,075 starts, with the final pre-game bid and ask and the pitcher's realized strikeouts. CLA-961 used it this morning for price bands. Nobody had used it as a ladder.
2. `CLA-939_scripts/per939_raw.jsonl`: Kalshi period markets, including NHL period totals at 0.5, 1.5 and 2.5 goals, quoted two hours or more before the start. `data/raw/nhl_box/` supplies the starting goalie for each game.

---

## 3. Data and method

| Dataset | Rows | Dates | Used for |
|---|---:|---|---|
| Strikeout ladder table (`CLA-964_scripts/l964_mlb.jsonl`, built from `p934_legs.jsonl`) | 25,789 tight two-sided rungs; 3,862 ladders with a 50% crossing | Mar 25 – Sep 27, 2026 (184 dates) | EXT-001 |
| Walk-forward test rows (`wf964_mlb.jsonl`) | 10,818 legs at 80c+; 5,142 at 90c+ | May 1 – Sep 27 (147 dates) | EXT-001 |
| NHL starter table (`n1_starters.jsonl`, `n2_games.jsonl`) | 493 finished games read; 393 with both teams qualified | Oct 16 – Dec 26, 2026 | EXT-002b |
| NHL period-total legs (`n3_legs.jsonl`) | 3,144 markets in 350 games; 3,018 joined (336 games); 22 wide quotes dropped | Nov 6 – Dec 26 | EXT-002b |
| Tracker ladder legs (`CLA-957_scripts/lk957.jsonl`) | 3,294 legs at 90c+ | Dec 3 – 26 | cross-sport contrast |

Terms:

- **YES floor**: a YES leg on "k or more", on a rung below the ladder's 50% rung. **NO ceiling**: a NO leg on "k or more", on a rung above it.
- **Mid**: average of bid and ask on the leg's own side. **Tight**: bid–ask width of 5c or less. All strikeout quotes are tight.
- **Main rung**: the tight rung whose YES mid is nearest 50%. **Line**: the strikeout count at which the ladder's YES mid crosses 50%, by linear interpolation between the two bracketing rungs.
- **Median reading**: a Poisson count whose mean is solved so that it reproduces the main rung's mid exactly. Its median sits where the market's does.
- **Mean reading**: a Poisson count whose mean is set equal to the line. This is what a pricer does if it treats the posted line as the expected count.
- **Brier score**: mean squared gap between a probability and the 0/1 result. Differences are "new rule minus mid", so a negative number favours the new rule.
- **± and bracketed figures** are standard errors clustered by date for MLB and by game for NHL.

**Walk-forward rule.** Every fitted number uses only dates strictly before the one it is scored on. The two Poisson readings have no fitted parameter at all: each is computed from the ladder's own pre-game quotes. The MLB correction arms are refitted at the start of each month on all earlier months. The NHL tilt is refitted before every test date.

**Benchmark.** The tight mid of the leg's own side.

**Leak control.** Strikeout quotes are the final pre-game quote. NHL quotes are the last hourly candle at or before start minus two hours. The as-of goalie features use only games before the date. The "true starter" arm is a deliberate leak, used as an upper bound: if the realized starter does not help, no forecast of it can.

---

## 4. EXT-001 on a full season of strikeout ladders

### 4.1 Is the market's 50% line a median? Yes, and the mean sits above it

One row per ladder (3,862 starts).

| Measure | Value |
|---|---|
| Starts finishing over the line | 49.6% |
| Main rung: mid / hit | 50.2% / 49.9% |
| Mean strikeouts | 4.974 |
| Mean line (the mean reading's expected count) | 4.863 |
| Mean of the median reading's expected count | 5.032 |
| Realized minus line | **+0.111 ± 0.035** (z 3.2) |
| Realized minus median reading | −0.058 ± 0.035 |
| SD of the residual / skew | 2.17 / +0.26 |
| Variance against a Poisson of the same mean | 0.93 |

Share of starts finishing more than `t` strikeouts above or below the line:

| Distance t | Above | Below | Mar–Jun (1,953 starts) | Jul–Sep (1,909 starts) |
|---|---|---|---|---|
| 1.5 | 25.5% | 23.4% | | |
| 2.5 | 13.9% | 10.8% | 13.8 / 10.7 | 14.0 / 10.9 |
| 3.5 | 6.9% | 3.8% | 6.6 / 3.5 | 7.2 / 4.0 |
| 4.5 | 2.7% | 0.9% | | |

The line is a median. The upper tail is fatter than the lower one at every distance and in both half-seasons. The realized mean lies 66% of the way from the mean reading to the median reading (0.111 of 0.169). Section 4.3 recovers the same fraction from the legs.

### 4.2 Tail rungs: the market prices the mean reading, results follow the median reading

All tail rungs with a high-side mid of 80c to 99c, full season, no fitting.

| Side | Mid band | Legs | Hit % | Mid % | Ask % | Median reading % | Mean reading % | Hit − mid (SE) | Brier, median reading − mid (SE) |
|---|---|---:|---|---|---|---|---|---|---|
| NO ceiling | 80–90c | 3,710 | 84.26 | 85.27 | 86.10 | 83.85 | 85.77 | −1.01 (0.60) | −0.00020 (0.00025) |
| NO ceiling | 90–95c | 3,206 | **91.61** | **92.61** | 93.52 | **91.42** | **92.65** | **−1.00 (0.50)** | −0.00026 (0.00021) |
| NO ceiling | 95–99c | 1,186 | 95.28 | 95.93 | 97.05 | 94.83 | 95.66 | −0.66 (0.55) | +0.00011 (0.00018) |
| YES floor | 80–90c | 2,700 | 85.26 | 85.11 | 86.11 | 85.62 | 83.99 | +0.15 (0.67) | +0.00010 (0.00023) |
| YES floor | 90–95c | 1,486 | **92.93** | **91.99** | 93.15 | **92.78** | **91.83** | **+0.94 (0.62)** | −0.00005 (0.00018) |
| YES floor | 95–99c | 55 | 96.36 | 95.46 | 96.71 | 95.73 | 95.12 | +0.91 (2.53) | +0.00013 (0.00031) |

In the two 90–95c rows the pattern is close to exact. The mid equals the mean reading to within 0.2 points (92.61 and 92.65; 91.99 and 91.83). The hit rate equals the median reading to within 0.2 points (91.61 and 91.42; 92.93 and 92.78). Ceilings at 80–90c and 95–99c show the same ordering less sharply. The one row that does not fit is floors at 80–90c, where the mid already sits at the median reading and the legs hit their mid. This is the EXT-001 claim, stated in the audit as "nobody has tested whether treating the main line as median versus mean changes alt-rung tail probabilities". On strikeouts it does, by about one point on each side.

Pooled at 90c+:

| Side | Legs | Dates | Hit % | Bid % | Mid % | Ask % | Hit − mid (SE) | Hit − bid | Hit − ask |
|---|---:|---:|---|---|---|---|---|---|---|
| NO ceiling | 4,392 | 183 | 92.60 | 92.55 | 93.51 | 94.47 | **−0.91 (0.43)** | +0.05 | **−1.87** |
| YES floor | 1,541 | 172 | 93.06 | 90.95 | 92.11 | 93.28 | **+0.94 (0.61)** | +2.11 | −0.22 |

Signed test (floor gap counted positive, ceiling gap negative): **+0.92 ± 0.37 pp, z 2.5**, on 5,933 legs.

Replacing the mid with the median reading outright does not improve Brier (last column). The reading fixes the average and throws away what the rung's own quote knows about this pitcher. The right use is as a correction to the mid, tested next.

### 4.3 Walk-forward correction

Two arms, both refitted at the start of each month on all earlier months, on legs at 80c+:

- **Offset arm:** `log-odds(p) = log-odds(mid) + β × [log-odds(median reading) − log-odds(mid)]`. β = 0 means the mid is right; β = 1 means the median reading is right.
- **Side-shift arm:** `log-odds(p) = log-odds(mid) + δ(side)`, one constant per side. This is a model-free haircut.

| Test month | Training legs | β | δ ceiling | δ floor | Test legs |
|---|---:|---|---|---|---:|
| May | 1,525 | 0.64 | −0.10 | +0.13 | 2,073 |
| June | 3,598 | 0.76 | −0.13 | +0.10 | 2,343 |
| July | 5,941 | 0.62 | −0.08 | +0.11 | 2,157 |
| August | 8,098 | 0.71 | −0.11 | +0.11 | 2,499 |
| September | 10,597 | 0.63 | −0.09 | +0.09 | 1,746 |

β stays between 0.62 and 0.76 and both shifts keep their sign in every fold.

Out of sample, May to September (147 dates):

| Cell | Legs | Hit % | Mid % | Offset arm % | Hit − mid (SE) | Hit − offset arm | Brier, offset − mid (SE) | Brier, side shift − mid (SE) |
|---|---:|---|---|---|---|---|---|---|
| All, 80c+ | 10,818 | 88.45 | 88.96 | 88.60 | −0.50 (0.34) | −0.15 | −0.00011 (0.00008) | −0.00004 (0.00009) |
| All, 90c+ | 5,142 | 92.63 | 93.07 | 92.74 | −0.44 (0.37) | −0.11 | **−0.00009 (0.00008)** | −0.00008 (0.00006) |
| NO ceilings, 90c+ | 3,743 | 92.49 | 93.42 | 92.75 | **−0.93 (0.47)** | −0.26 | −0.00012 (0.00010) | −0.00008 (0.00007) |
| YES floors, 90c+ | 1,399 | 93.00 | 92.14 | 92.71 | +0.86 (0.65) | +0.29 | +0.00001 (0.00013) | −0.00009 (0.00010) |
| NO ceilings, 80–90c | 3,238 | 84.28 | 85.29 | 84.39 | −1.01 (0.66) | −0.11 | −0.00024 (0.00018) | −0.00005 (0.00018) |
| YES floors, 80–90c | 2,438 | 85.19 | 85.14 | 85.48 | +0.05 (0.71) | −0.29 | +0.00004 (0.00015) | +0.00008 (0.00018) |

Reading:

- **Calibration.** The offset arm cuts the ceiling gap at 90c+ from −0.93 to −0.26 points and the floor gap from +0.86 to +0.29, on months it never saw. That is about 70% of each gap.
- **Brier.** The gain at 90c+ is −0.00009 ± 0.00008, t −1.1. The best cell is t −1.4. The promotion rule is a forward t of 3.0. **This does not pass.**
- **Coefficient.** On the full season, β = 0.61 ± 0.18 at 80c+ (z 3.4 from zero, z −2.1 from one) and 0.67 ± 0.22 at 90c+ (z 3.1). On ceilings alone 0.70 ± 0.24; on floors alone 0.53 ± 0.46. This is an in-sample coefficient test, not a forward score. It says the market's tail prices are about two-thirds of the way to wrong in the direction EXT-001 predicts, the same fraction section 4.1 found in the means.

Why the Brier test is weak when the bias is real: a one-point calibration error at 93% changes Brier by about 0.0001 per leg, against a per-leg standard deviation near 0.24. At this effect size a Brier test needs roughly 1,000 dates, about six seasons, to reach t 3. A hit-rate test on the flagged cell (4.4) needs about one and a half.

### 4.4 Where the gap sits

All cells are legs at 90c+ on the full season. Cut points were fixed before the tables were read.

**By gap between the median reading and the mid** (the dose-response check):

| Median reading minus mid | Legs | Hit % | Mid % | Median reading % | Ask % | Hit − mid (SE) |
|---|---:|---|---|---|---|---|
| More than 2c below | 1,081 | 90.84 | 93.18 | 90.28 | 94.36 | **−2.34 (0.94)** |
| 0.5c to 2c below | 2,153 | 93.17 | 93.49 | 92.28 | 94.44 | −0.31 (0.55) |
| Within 0.5c | 1,365 | 92.82 | 93.25 | 93.22 | 94.20 | −0.43 (0.70) |
| 0.5c to 2c above | 1,085 | 93.55 | 92.63 | 93.71 | 93.67 | +0.92 (0.74) |
| More than 2c above | 249 | 92.77 | 91.78 | 94.35 | 92.82 | +0.99 (1.67) |

The realized gap rises with the model gap across the five buckets. In the two outer buckets the median reading over-shoots (hit minus reading +0.56 and −1.58), which is β below one again.

**The veto cell: NO ceilings with the median reading more than 2c under the mid.**

| Period | Legs | Dates | Hit % | Bid % | Mid % | Ask % | Hit − mid (SE) | Hit − ask |
|---|---:|---:|---|---|---|---|---|---|
| Mar–Jun | 700 | 94 | 91.86 | 92.08 | 93.43 | 94.79 | −1.58 (1.14) | −2.93 |
| Jul–Sep | 360 | 83 | 88.89 | 91.92 | 92.76 | 93.61 | −3.87 (1.67) | −4.72 |
| Full season | 1,060 | 177 | **90.85** | 92.03 | **93.21** | **94.39** | **−2.36 (0.95)** | **−3.54** |
| All other ceilings | about 3,330 | 181 | 93.14 | 92.72 | 93.61 | 94.50 | −0.47 (0.45) | −1.36 |

Both half-seasons are negative. A ceiling in this cell loses to its own bid. In dollars per $10.00 of leg value bought at the ask: $9.62 back in the veto cell, $9.86 on other ceilings, $9.98 on floors at 90c+.

**By distance from the main rung:**

| Side | Rungs from main | Legs | Hit % | Mid % | Median reading % | Hit − mid (SE) |
|---|---|---:|---|---|---|---|
| NO ceiling | 3 | 2,110 | 91.00 | 92.20 | 90.89 | −1.21 (0.58) |
| NO ceiling | 4 or more | 2,266 | 94.17 | 94.75 | 93.72 | −0.57 (0.49) |
| YES floor | 2 | 182 | 94.51 | 90.95 | 91.36 | +3.56 (1.60) |
| YES floor | 3 | 1,152 | 92.88 | 92.07 | 92.87 | +0.81 (0.71) |
| YES floor | 4 or more | 207 | 92.75 | 93.39 | 94.30 | −0.64 (1.74) |

**By pitcher strikeout rate** (NO ceilings; the as-of rate carried in the CLA-934 panel):

| Strikeout rate | Legs | Hit − mid (SE) | Hit − ask |
|---|---:|---|---|
| Under 20% | 1,309 | −0.24 (0.71) | −1.19 |
| 20–25% | 1,790 | −0.94 (0.67) | −1.92 |
| 25% or more | 1,293 | −1.54 (0.93) | −2.50 |

The upper tail is most under-priced for high-strikeout pitchers, which is where a fat right tail has the most room.

**By month:** ceilings ran under their mid in 7 of 7 months (April −0.5, May −1.1, June −0.0, July −0.9, August −1.3, September −1.5; March has 26 legs). Floors ran over in 6 of 7 (September −0.4).

**By rung:** the 2+ strikeout floor carries most of the floor excess: 708 legs, hit 94.21%, mid 92.19c, ask 93.43c, +2.01 ± 0.85 against the mid. By half-season: +3.10 ± 1.02 (328 legs, ask 93.89c) then +1.08 ± 1.32 (380 legs, ask 93.03c). Floors at 3+ and above hit their mid exactly (814 legs, 92.01% against 92.04c). CLA-931's low-leash lead S931-1 pointed at the same rung. The count model explains half of the rung-2 excess, so part of it is something else (an early hook still leaves two strikeouts), and it is fading. Among ceilings the 9+ rung is worst (1,213 legs, −1.94 ± 0.80).

### 4.5 What this does to EXT-003's "maker NO in the tail"

The audit's summary of Kalshi-wide flow says resting NO orders in the tails do best. On strikeout ceilings at 90c+ the NO bid averages 92.55c and the legs hit 92.60%. A resting NO order filled at the bid earns +0.05 points before fees and before adverse selection, which CLA-194 measured at −1.8 points on the legs that fill. On tracker legs the same bound was +1.2 points (CLA-198 section 6.1). In MLB the tail gap consumes the whole half-spread. The YES floor is the side with room (hit minus bid +2.11 points), the opposite of the claim. This agrees with CLA-961's R4 on the same quotes.

### 4.6 Does it carry to the sports in season now? No

Tracker ladder legs at 90c+, December 3–26 (`lk957.jsonl`, tight quotes):

| Sport, class | Side | Legs | Dates | Hit % | Mid % | Hit − mid (SE) |
|---|---|---:|---:|---|---|---|
| NBA props | NO ceiling | 740 | 18 | 93.24 | 93.38 | −0.14 (1.11) |
| NBA props | YES floor | 277 | 17 | 92.78 | 92.38 | +0.40 (1.45) |
| NCAAB totals and spreads | NO | 1,433 | 19 | 93.72 | 93.99 | −0.27 (0.80) |
| NCAAB totals and spreads | YES | 844 | 18 | 92.89 | 93.05 | −0.16 (1.34) |

No side gap. This agrees with CLA-569 (NBA NO ceilings at 85c+ hit +0.3 ± 0.4 against the mid), CLA-198 (NHL points ladder consistent with a count curve) and CLA-957 (NBA period ladders tie four ladder fits). Kalshi's NBA and NHL ladders already carry the skew. The strikeout ladder is the one place found so far where they do not.

### 4.7 EXT-001 verdict

- **Reject for promotion.** The forward Brier test is t −1.1 at 90c+ against a required 3.0. All evidence is one season of one market, and the strongest numbers (β z 3.4, veto cell z −2.5) come from the same 184 dates.
- **Keep S964-1 in shadow** (section 8): the median-reading offset for strikeout tail rungs with β frozen at 0.65, and the flag `EXT1_K_CEIL_VETO`. Both are log-only.
- **No live effect before late March 2027.** MLB is out of season.
- This is the first test in eleven briefs where an EXT item moved a 90%+ leg class toward its true hit rate out of sample. It supports two standing rules and changes neither: no player NO ceiling traps, and prefer the YES floor side.

---

## 5. EXT-002b on NHL goal-total quotes

### 5.1 The starter is predictable

Built from `data/raw/nhl_box/` (493 finished games, October 16 to December 26; 25 files dated December 27–29 were filtered out before any field was read). A team's **No.1** is the goalie with the most starts in its earlier games on file. Team-games with five or more earlier games: 786.

| As-of cell | Team-games | Backup started |
|---|---:|---|
| Not a back-to-back | 676 | 40.8% |
| Second night, No.1 started the first | 64 | **95.3%** |
| Second night, backup started the first | 46 | 17.4% |

The **prior** for a game is the sum of the two teams' cell frequencies, computed from earlier dates only (expected number of backup starters; mean 0.82). The 40.8% base rate shows that "most starts so far" is a loose definition for tandem teams; section 5.4 repeats the test on teams with a clear No.1.

### 5.2 Goals do not move with it

Total goals per game, 393 games with both teams qualified:

| Backups starting (true) | Games | Mean goals (SE) | | Expected backups (prior) | Games | Mean goals (SE) |
|---|---:|---|---|---|---:|---|
| 0 | 120 | 6.04 (0.23) | | Under 0.6 | 48 | 5.94 (0.32) |
| 1 | 201 | 5.73 (0.16) | | 0.6–1.0 | 291 | 5.98 (0.14) |
| 2 | 72 | 6.33 (0.27) | | 1.0 or more | 54 | 5.69 (0.30) |

Two backups against none: +0.29 ± 0.35 goals. One backup against none: −0.32 ± 0.28. There is no ordered effect. Games with a team on the second night of a back-to-back average 5.70 ± 0.25 against 5.99 ± 0.14.

### 5.3 Period-total legs against the mid

Kalshi lists three rungs per period: over 0.5, 1.5 and 2.5 goals. The over 0.5 YES leg trades near 88c and is the only one in our price range; it is a floor-type booster. Tight quotes, joined games only. Hypothesis: more backups, more goals, so over legs should beat their mid.

| Legs | Bucket | Legs | Games | Hit % | Mid % | Hit − mid (SE) |
|---|---|---:|---:|---|---|---|
| Over 0.5 (YES floor) | 0 true backups | 296 | 100 | 88.18 | 88.08 | +0.09 (2.26) |
| | 1 | 516 | 176 | 86.63 | 88.29 | −1.67 (1.50) |
| | 2 | 177 | 60 | 89.27 | 88.34 | +0.92 (2.33) |
| Over 0.5 (YES floor) | prior under 0.6 | 81 | 27 | 86.42 | 88.03 | −1.61 (4.69) |
| | prior 0.6–1.0 | 763 | 259 | 87.94 | 88.21 | −0.26 (1.24) |
| | prior 1.0 or more | 145 | 50 | 86.21 | 88.54 | −2.33 (2.93) |
| All three rungs, over side | 0 true backups | 894 | 100 | 61.97 | 60.49 | +1.48 (2.14) |
| | 1 | 1,568 | 176 | 59.31 | 60.81 | −1.50 (1.44) |
| | 2 | 535 | 60 | 64.67 | 61.04 | +3.63 (2.36) |
| All three rungs, over side | prior 1.0 or more | 443 | 50 | 58.24 | 61.10 | −2.86 (3.02) |

No bucket separates from zero, and the prior's sign is the wrong way round.

Walk-forward tilt, `log-odds(p) = log-odds(mid) + β × (backups − centre)`, refitted before each of the last 32 dates:

| Test set | Legs | Games | Brier, true-starter tilt − mid (SE) | Brier, prior tilt − mid (SE) |
|---|---:|---:|---|---|
| All over legs | 2,138 | 239 | +0.00039 (0.00026) | +0.00075 (0.00085) |
| Over 0.5 floors | 709 | 239 | +0.00025 (0.00015) | +0.00056 (0.00050) |
| Over 0.5 floors, mid 90c+ | 304 | 205 | **+0.00022 (0.00013)** | +0.00038 (0.00052) |

Both tilts are worse than the mid in all three sets. The true-starter coefficient drifted from −0.17 to +0.01 across folds. The prior's coefficient was negative in every fold (−0.99 to −0.26).

The class itself, with no goalie split: over 0.5 floors hit 87.57% against an 88.23c mid and an 89.54c ask (1,030 legs; −0.66 ± 1.11 against the mid). At a mid of 90c+ they hit 89.68% against 90.95c and a 92.46c ask (465 legs; −1.28 ± 1.41). That matches CLA-939's NHL period shortfall and is not a goalie effect.

### 5.4 Sensitivity: teams with a clear No.1

Restricting to games where both teams' No.1 had 60% or more of earlier starts leaves 96 games.

| True backups | Legs | Games | Hit % | Mid % | Hit − mid (SE) |
|---|---:|---:|---|---|---|
| 0 | 331 | 37 | 59.82 | 60.63 | −0.81 (3.41) |
| 1 | 410 | 46 | 58.54 | 61.17 | −2.64 (2.83) |
| 2 | 115 | 13 | 71.30 | 61.00 | **+10.31 (3.56)** |

The both-backups cell is 13 games. Its over 0.5 floors hit 35 of 37 (94.6% against 88.6c). It is one of about forty NHL looks in this pass, the one-backup cell beside it has the opposite sign, and a clustered error on 13 games is not reliable. I log it as S964-2 and give it no weight.

### 5.5 EXT-002b verdict

**Reject, and close.** The prior has now failed on skater points legs at the last quote and at listing time (CLA-198), against news timing (CLA-654), and here on goal-total quotes with the answer supplied. The base effect it rests on, backups conceding more, is not visible in 393 games this season. One limit remains: these quotes are two hours before the start, after most confirmations, so a market that reprices on confirmation would look the same. That reading still leaves nothing for a leg selector to use, since by the time we place, the mid has it.

---

## 6. EXT-002a and EXT-003: status only

No new test was run.

- **Half-lives (EXT-002a).** CLA-956 this morning measured an NBA rate half-life near 20 games on two seasons (80 was a short-season artefact) and found five arms null against the mid, including the December 26 forward day. CLA-955 froze half-lives on 2025-26 and scored 1,674 real 90c+ legs on 2026-27: worse than the mid in every arm. Closed.
- **Trader execution (EXT-003).** CLA-961 this morning tested the 50–70c band, the under-30c cut and the NO-side claim on 66,975 period markets and 25,995 strikeout quotes: taker returns of −3.1% to −6.8% in the band, the mid calibrated under 30c, band shifts losing to the mid in 25 of 28 arms. Section 4.5 adds that a NO maker's bound on strikeout ceilings is zero. Closed, apart from real resting fills that a research worker may not create.

---

## 7. Impact by priority area

| Priority | Effect of this pass | Evidence |
|---|---|---|
| Protected star floors | None today. For 2027 MLB: YES strikeout floors at 90c+ are the fairly priced side (hit − ask −0.2 points). The 2+ floor is a fading lead. `*PROT` stays mandatory on every YES player prop | 4.2, 4.4 |
| NO ceilings | Strikeout NO ceilings at 90c+ hit 1.9 points under the ask over a season; 3.5 under in the veto cell. Supports the standing "no player NO ceiling traps" rule. If a flagged ceiling is ever dropped, the replacement is a different pitcher or game, never a tighter rung | 4.2, 4.4 |
| Right-tail breakouts | The fat right tail is the mechanism: starts finish 3.5+ over the line 6.9% of the time against 3.8% under. No tradable YES leg follows; those rungs sit far below 90c | 4.1 |
| Independent tail-total and spread boosters | NHL period over 0.5 floors run 2 points under their ask and the goalie prior does not sort them. No change | 5.3 |
| Dabble 16-leg accuracy | None. The 50% strikeout line is a median, so there is no side to lean on at a single line. Slips stay at exactly 16 legs | 4.1 |
| Combo multiplier efficiency | Four strikeout ceilings from the veto cell multiply to 0.858 of their ask product (0.9625⁴); four floors at 90c+ to 0.990 (0.9976⁴). On a $10.00 ticket that is $8.58 against $9.90 of value before any RFQ haircut | 4.4 |
| Pre-bet and post-mortem audit | Two log fields for MLB (median-reading gap, veto flag) and one tag for NHL | 8 |

---

## 8. Implementable output

Everything here is log-only. Nothing changes a selection probability, a stake or a ticket.

### 8.1 S964-1: median-reading offset for strikeout tail rungs

**Feature definitions** (per pitcher-start, from the pre-game ladder of "k or more strikeouts" markets):

- `tight_rungs`: rungs with bid > 0.001, ask < 0.999 and ask − bid ≤ 0.05. Require at least 3.
- `k_main_rung`, `k_main_mid`: the tight rung whose YES mid is nearest 0.50, and that mid.
- `k_line_l50`: for the adjacent tight rungs `r1 < r2` with YES mids `m1 ≥ 0.5 > m2`: `(r1 − 0.5) + (m1 − 0.5) / (m1 − m2) × (r2 − r1)`. Null if no crossing.
- `lam_med`: the Poisson mean λ solving `P(K ≥ k_main_rung; λ) = k_main_mid` (bisection on [0.01, 30], 45 steps).
- `p_med_yes(r)` = `P(K ≥ r; lam_med)`. High-side value: itself for a YES floor, one minus it for a NO ceiling.
- `ext1_gap` = high-side mid − high-side `p_med`.
- `p_s964` = `sigmoid( log-odds(mid) + 0.65 × [log-odds(p_med) − log-odds(mid)] )`, with `p_med` clipped to [0.002, 0.998].

**Thresholds**

- Scope: MLB pitcher strikeout ladders only. Null for every other market.
- Leg range: high-side mid 0.80 to 0.99, tight quote, rung not equal to the main rung.
- β frozen at **0.65** (monthly folds 0.62–0.76; full season 0.61 at 80c+ and 0.67 at 90c+).
- `EXT1_K_CEIL_VETO` = NO ceiling, mid ≥ 0.90, `ext1_gap` > 0.02.
- `EXT1_K_FLOOR_R2` = YES floor at the 2+ rung, mid ≥ 0.90 (lead tag only).

**Pseudocode**

```
for each MLB start with a pre-game strikeout ladder:
    T = tight rungs sorted by rung; skip if len(T) < 3
    main = rung in T with mid nearest 0.50
    lam  = solve P(K >= main.rung; lam) == main.mid
    for each other rung r in T:
        side   = YES floor if r.rung < main.rung else NO ceiling
        mid_h  = r.mid if floor else 1 - r.mid
        pmed_h = P(K >= r.rung; lam) if floor else 1 - P(K >= r.rung; lam)
        if 0.80 <= mid_h <= 0.99:
            gap    = mid_h - pmed_h
            p_s964 = sigmoid(logodds(mid_h) + 0.65 * (logodds(clip(pmed_h)) - logodds(mid_h)))
            veto   = (side is NO ceiling) and mid_h >= 0.90 and gap > 0.02
            log(row)        # no veto applied, no re-price, no stake change
```

Unit-test values (first ladder in `l964_mlb.jsonl`, 2026-03-25, start `823244_608331`): main rung 5 at mid 0.575; line 4.96875; `lam_med` 5.08910; rung 3 YES: median reading 0.88265, mean reading 0.87269, own mid 0.91.

### 8.2 S964-2 and the goalie tag (NHL)

- `g_no1(team)`: goalie with the most starts in the team's earlier games this season. `clear_no1` = that share ≥ 0.60 for both teams.
- `g_cell(team)`: `nb` (not a back-to-back), `b1` (second night, No.1 started the first), `b0` (second night, backup started the first).
- `g_backups_prior`: sum over both teams of the as-of backup frequency of the team's cell (2026-27 through December 26: 0.41, 0.95, 0.17).
- `g_backups_true`: 0, 1 or 2, filled when starters are confirmed.
- `S964_2_BOTH_BACKUP_CLEAR` = `clear_no1` and `g_backups_true` = 2. Tag only.
- No probability change. The tag exists so a post-mortem can count NHL total and period-total misses by bucket.

### 8.3 Shadow-output schema

One JSON object per leg per evaluation, for a file such as `research/claude_architect/shadow/cla964_ext_shadow.jsonl` (not created by this brief).

| Field | Type | Notes |
|---|---|---|
| `ts_utc`, `slate_date` | string | evaluation time; Pacific date of the game |
| `sport` | string | `mlb` or `nhl` |
| `ticker`, `side` | string | Kalshi ticker; `yes` or `no` |
| `bid`, `ask`, `mid`, `width` | number | dollars per contract, leg's own side |
| `leg_class` | string | `k_floor`, `k_ceiling`, `nhl_period_over`, `other` |
| `k_main_rung`, `k_main_mid`, `k_line_l50`, `lam_med` | number | MLB only |
| `p_med`, `ext1_gap`, `p_s964` | number | MLB only; high side |
| `flag_ext1_k_ceil_veto`, `flag_ext1_k_floor_r2` | bool | 8.1 |
| `g_backups_prior`, `g_backups_true`, `clear_no1`, `flag_s964_2` | number, int, bool, bool | NHL only |
| `p_of_record` | number | always the tight mid |
| `result` | int or null | 1 hit, 0 miss, null until settled |
| `shadow_stake_usd` | number | always 0.0 |

Prototype: `research/claude_architect/reports/CLA-964_scripts/cla964_ext_shadow.py`. **Not executed.** Its `selftest()` asserts the unit-test values in 8.1; run that before anything else.

### 8.4 Promotion criteria

| Item | From shadow to use | Kill |
|---|---|---|
| `EXT1_K_CEIL_VETO` | Usable as a pre-bet veto on strikeout NO ceilings only if, on 2027 legs alone: at least 1,000 flagged legs on at least 150 dates; hit − mid ≤ −1.5 points with date-clustered t ≤ −3.0; unflagged ceilings within ±1.0 point of their mid; then Blaine's yes. A dropped ceiling is replaced by a different pitcher or game | Flagged cell at −0.5 points or better after 1,000 legs, or negative in fewer than 4 of 6 months |
| `p_s964` as the audit probability for strikeout tail rungs | 2027 legs at 90c+: Brier against the mid with date-clustered t ≤ −3.0, and hit − `p_s964` within ±0.5 points on each side. Single contracts on paper first | β refitted on 2027 below 0.25, or Brier worse than the mid on 3,000 legs |
| `EXT1_K_FLOOR_R2` | No path from this evidence (fading, half explained) | Stays a tag |
| Goalie tag, S964-2 | No path. Re-open only on a tilt that beats the mid by 0.0005 Brier with t ≤ −3.0 on 1,000 or more NHL total legs | Stays a tag |

Honest power statement: at the 2026 effect size, one season gives an expected t near −2.5 for the veto cell and between −1.1 and −1.4 for the Brier test. Unless Kalshi's 2027 ladders are deeper, the veto reaches 3.0 around mid-2028 and the Brier test does not reach it at all. The veto is the only realistic promotion path.

These criteria were written after the tables were read. The forward tests below are the pre-registered part.

### 8.5 Sealed forward registrations

Written to `CLA-964_scripts/reg964_sealed.json` from the frozen definitions above. No result after December 26 was read.

| ID | Population | Frozen forecast | Pass |
|---|---|---|---|
| R964-1 | 2027 MLB strikeout NO ceilings, mid ≥ 0.90, `ext1_gap` > 0.02 | Hit rate 2.4 points under the mid (2026: −2.36 ± 0.95) | 8.4, row 1 |
| R964-2 | 2027 MLB strikeout tail rungs, mid ≥ 0.90 | `p_s964` with β 0.65 beats the mid on Brier; ceilings −0.9, floors +0.9 against the mid | 8.4, row 2 |
| R964-3 | NHL period over legs, December 27 on, `S964_2_BOTH_BACKUP_CLEAR` | Over side beats its mid | Informational; needs 60 games, about seven months at this season's rate |
| R964-4 | NHL period over 0.5 floors, December 27 on, all games | Goalie buckets within ±2 points of each other | Confirms the null |

---

## 9. Multiple-testing ledger

Appended to `CLA-964_scripts/multiple_testing_ledger.jsonl`.

| Block | Looks | Largest \|z\| | Promoted |
|---|---:|---|---:|
| MLB bucket table, two readings | 12 | 2.0 | 0 |
| MLB walk-forward, three arms × six cells | 18 | 1.4 | 0 |
| MLB coefficient, signed gap | 5 | 3.4 (in sample) | 0 |
| MLB mechanism cells (month, distance, gap, rung, strikeout rate, veto halves) | 43 | 3.0 (rung-2 floor, first half) | 0 |
| NHL buckets, tilt, goals, sensitivity | 38 | 2.9 (13 games) | 0 |
| Cross-sport contrast | 4 | 0.3 | 0 |
| **Total** | **120** | | **0** |

With 120 looks the largest \|z\| expected by chance is about 2.7. One number clears it: the offset coefficient (z 3.4). It was the planned mechanism test and has the sign EXT-001 predicted, but it is an in-sample statistic on one season. The two pre-declared forward scores were the offset arm's Brier at 90c+ (t −1.1) and the true-starter tilt on over 0.5 floors at 90c+ (worse than the mid). Neither passes. Nothing was registered outside this session before the tests ran.

Topic ledger for this heading across CLA-198, 288, 386, 477, 569, 662 and this pass: 0 promotions.

---

## 10. Queue disposition (recommendation only; I did not edit the queue)

At 07:35 AM PT on December 30, `research/freebuff_runs/queue/queue.json` still shows EXT-001, EXT-002, EXT-003 and EXT-004 as `launched` with null `launched_at` and `finished_at`, seven days after the daemon closed their sessions with no report (CLA-198 section 2.1, CLA-477 section 2).

| ID | Recommendation |
|---|---|
| EXT-001 | Close the queued prompt. Replace it in March 2027 with one narrow job: run S964-1 in shadow on the first six weeks of strikeout ladders and score R964-1 and R964-2. No Freebuff Pro time before then |
| EXT-002 | Close. Half-lives: six nulls. Goalie prior: null on points legs, at listing time, against news, and on goal totals with the true starter |
| EXT-003 | Close. Six panels, no band or side effect; the maker bound on strikeout ceilings is zero |

This heading has now had seven briefs. I recommend the replenisher stop drawing it until the seal opens or the 2027 MLB season starts, whichever comes first.

---

## 11. Limits

1. **One season, one market.** All EXT-001 evidence is 2026 strikeout ladders. The walk-forward is honest month to month, but the choice to look here was made knowing CLA-961 and CLA-931 had seen one-sided gaps on these quotes. There is no independent replication.
2. **Poisson is a convenience.** Strikeout counts are slightly under-dispersed (0.93). A binomial on batters faced might fit the far rungs better. I did not tune the count model, to avoid fitting it in sample; β below one absorbs the misfit.
3. **Quote timing.** Strikeout quotes are the final pre-game quote in the CLA-934 panel; I did not re-derive its timestamps. NHL quotes are two hours or more before the start.
4. **Tight ladders only.** Ladders with fewer than three tight rungs or no 50% crossing are excluded (213 of 4,075 starts). The result says nothing about thin ladders.
5. **No fees, no fills.** Hit rates are compared with quotes. Section 4.5's maker bound assumes every resting bid fills.
6. **NHL No.1 definition.** "Most starts so far" on files that begin October 16 mislabels tandems (40.8% "backup" starts when rested). The clear-No.1 cut leaves 96 games. Starter flags are missing in 14 games.
7. **NHL sample.** 336 games and three rungs per period. A real effect under about 3 points on over 0.5 floors would not be seen.
8. **No `*PROT` series in either panel.** Strikeout floors here are standard YES markets. Whether a protected strikeout series will exist in 2027 is unknown.
9. **The veto cell's count.** The "all other ceilings" row is given as about 3,330 legs because five legs sit exactly on the 2c boundary.
10. **Tooling.** All arithmetic is inline `jq`. The Python prototype was not run.

---

## Appendix: reproduction

Programs, inputs and check values: `research/claude_architect/reports/CLA-964_scripts/README.md`.

| Section | Output file | Input |
|---|---|---|
| 4.1 | printed (README M1) | `l964_mlb.jsonl` |
| 4.2 | printed (README M2), `out_m6_cells.json` | `l964_mlb.jsonl` |
| 4.3 | `wf964_mlb.jsonl`, `out_m3_wf.json`, `out_m5_beta.json` | `l964_mlb.jsonl` |
| 4.4, 4.5 | `out_m4_mech.json`, `out_m6_cells.json` | `l964_mlb.jsonl` |
| 4.6 | printed (README X1) | `CLA-957_scripts/lk957.jsonl` |
| 5.1, 5.2 | `n1_starters.jsonl`, `n2_games.jsonl` | `data/raw/nhl_box/*.json` (gameDate before 2026-12-27) |
| 5.3, 5.4 | `n3_legs.jsonl`, `out_n4_goalie_buckets.json`, `out_n5_tilt_wf.json` | `n2_games.jsonl` + `CLA-939_scripts/per939_raw.jsonl` |
