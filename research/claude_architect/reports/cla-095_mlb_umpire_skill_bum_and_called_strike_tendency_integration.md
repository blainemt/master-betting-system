# CLA-095: MLB umpire skill (BUM) and called-strike tendency integration for totals and strikeout props

**Author:** Claude Architect, Worker 4. **Date:** 2026-12-26. **Status:** research, specification and prototype only. No production code, database, order, RFQ, daemon or git state was touched.

**Relation to earlier reports.** CLA-014 is the MLB 2027 architecture. CLA-031 §5.5 sketches an umpire and catcher model. CLA-070 §6.6 defines a borderline called-strike rate. CLA-063 §4.8 lists two outcome-level umpire terms. This report is the umpire layer in full: the public skill metrics (BUM, CALL, SELL and the Umpire Scorecards family), a local rebuild from Statcast, shrinkage constants, pre-game availability, features, a shadow schema and promotion gates. It also contains the first join of plate umpire, public grades and pitch locations run on files in this repo.

**What ran and what did not.** Python and DuckDB are refused in this runner, so every number marked [M] comes from single-line `jq` programs (saved in `CLA-095_scripts/README.md`). The only readable files that hold a plate umpire together with pitch locations cover one day, 2025-07-04. The four seasons of plate-umpire assignments that exist on disk are in zstd parquet (`research/freebuff_runs/fbq529_work/games_2023..2026.parquet`) and could not be opened. **No walk-forward backtest of the umpire term specified here was possible, and none is claimed.** The walk-forward numbers in §6.4 are the baselines an umpire term must beat, re-read from earlier chronological runs. §6.5 re-reads the one walk-forward test of a cruder umpire index that exists on disk (FBQ-833, real Kalshi strikeout quotes, 2026).

**Second pass.** The report was drafted in one session and checked in a second one on the same evening. The second pass recomputed every [M] figure in §4 and §6 and the arithmetic in §5 and §6 with separately written programs (Appendix C lists what was checked and the corrections). It added the count-class and count-leverage measurements (§4.5), the Kalshi price baselines by rung (§6.4) and the FBQ-833 and FBQ-529 evidence (§6.5).

Evidence labels: **[M]** measured in this session from files on disk. **[W]** walk-forward result from an earlier run, re-read here. **[L]** a published source saved in the repo. **[D]** arithmetic on the above. **[A]** assumption. **[U]** unverified.

Terms: a *take* is a pitch the batter does not swing at. K = strikeouts, BB = walks, PA = plate appearances, BF = batters faced. CALL, SELL and BUM are the public Umpire Metrics statistics (§5.1). CSAE = called strikes above expected, the sum over all takes of (called strike − league called-strike probability); it is the net size of an umpire's zone in pitches per game.

---

## 1. Summary

1. **The join works.** On 2025-07-04 all 15 plate umpires in the Stats API schedule matched the public Umpire Metrics leaderboard by name, and all 2,267 taken pitches joined to a plate umpire through `game_pk` [M]. A BUM-style rebuild from Statcast locations tracked the public career numbers: correlation 0.77 for CALL (95% interval 0.42 to 0.92), 0.43 for SELL, 0.53 for BUM, n = 15 games [M]. This is a schema check, not a backtest: the public table is a snapshot through 2026-09-27.

2. **A single game says almost nothing about an umpire.** The spread of single-game CALL across the 15 games was 2.73 calls; binomial noise alone predicts 2.68 [M]. True differences between umpires are about 0.9 calls per game for CALL and 0.7 extra strikes per game for SELL [M from L]. The shrinkage constant is therefore about 9.5 plate games for CALL and 8 for SELL, and two independent routes agree on it (§5.2) [D].

3. **The largest effect an umpire can have on a 90%+ leg is a few tenths of a point.** At Opening Day 2027 a one-SD umpire is worth about 0.56 extra called strikes per game after shrinkage [D]. Through the published framing responses that is about 0.03 strikeouts per start and 0.08 runs per game. The strikeout and walk responses were re-measured here from count-state frequencies on the sample day: +0.21 strikeouts and −0.20 walks per ball turned into a called strike [M], against the +0.20 and −0.20 taken from the framing literature (§4.5). On real distributions this moves a strikeout 2+ floor by 0.15 points, a 3+ floor by 0.3 points, and a NO Over (close + 6.5) tail total by 0.2 points [D on W, M]. A two-SD umpire doubles those.

4. **The effect cannot be validated on legs.** Even if the umpire effect were known exactly, showing a Brier gain at two standard errors needs about 76,000 to 473,000 starts on the 2+ rung and 28,000 to 174,000 games on a tail total (§6.3) [D]. A season has about 4,940 starts and 2,430 games. Validation has to go through the mechanism: prior → called strikes (strong power in one season), then called strikes → strikeouts and walks (four seasons for t near 2.6), then runs (sign check only).

5. **Zone size, not accuracy, is the betting quantity.** BUM and CALL measure skill and are the most stable (year-to-year 0.73 and 0.67 [L]). SELL measures zone expansion and is what moves strikeouts, walks and runs, but it drifts within a season and broke in the second half of 2026 under challenges (first half against second half 0.34 [L]). CALL and SELL correlate at −0.78 across the 88 public umpires and at −0.77 among the 72 with 100 or more plate games [M], so BUM is useful mainly as a stabiliser for the SELL prior.

6. **Assignment timing is not established anywhere in the repo.** Three notes disagree ("morning of", "1–2 days ahead", "no lead time verified"). All 15 games on the sample day were series openers, where the within-series rotation rule is silent [M]. The feature must carry its own availability tier and fall back to the league mean when the plate umpire is not public at decision time.

8. **The count matters more than the average zone.** On the sample day the league called 11.7 fewer strikes per 100 close takes with two strikes, and 19.8 more with three balls, than the location curve expects (z −2.3 and +2.4) [M]. Two-strike pitches are 14% of close takes and carry 50% of the strikeout leverage [M]. The league curve therefore conditions on count class (§8.2), and a two-strike zone feature is logged in shadow (§8.3).

9. **The one walk-forward umpire test on disk shows nothing, as the power calculation predicts.** FBQ-833 scored a strictly prior umpire zone index on real Kalshi strikeout quotes for 2026. High rungs under wide-zone umpires hit 12.28% on the YES side against a mid of 11.81% (7,753 legs, 3,158 pitcher-games). The price-matched narrow-zone set hit 13.86% against 11.71% (671 legs, 276 pitcher-games). The difference is −1.6 points with a standard error near 2.2: opposite in sign to the mechanism and far from significant [W, D]. That study's "passing" umpire interactions were scored against a constant base rate and are not evidence for the umpire (§6.5).

10. **The 2026 season moved strikeout floors by more than any umpire can.** The 2+ rung hit in 92.3% of starts in 2025 and 90.7% in 2026 (z −2.7). The walk-forward models stayed 1.6 to 2.1 points too high on it, while the Kalshi mid on quoted 2+ legs was within 0.3 points (88.9% against 89.1% realised, 1,504 legs) [W]. A two-SD umpire is worth 0.3 points on that rung.

**Recommendation.** Build the umpire layer as a small probability term in the strikeout, walk and run marginals and log it in shadow from the first spring game. Do not use it to select, veto or re-rung legs. Do not expect the queued Freebuff study (FBQ-822) to show an edge against prices; by the power calculation above it should return no edge, and that result would not say whether the term improves calibration. FBQ-833 has already returned exactly that on a cruder index (item 9). Before any umpire term, fix the 2026 level error on strikeout floors against the price (item 10); it is five times larger. Gate promotion on the mechanism chain in §9.

---

## 2. Scope and standing rules

- Sport: MLB only, one of the six core sports (NBA, NFL, NHL, NCAAB, NCAAF, MLB). Nothing here applies to any other sport.
- Every Kalshi parlay keeps Protected Picks enabled. *PROT stays mandatory on every YES player prop, including pitcher strikeout floors. The umpire layer changes a probability; it never removes protection.
- Dabble slips are exactly 16 legs. The umpire layer never changes the leg count.
- If a safer ceiling rung is at its exposure cap, switch to a different player. A favourable umpire is never a reason to drop to a tighter rung on the same pitcher (§11).
- The target is true leg hit probability and calibration, not quote EV. Stakes are in dollars.
- Research only. Nothing in this report places a bet, sends or accepts an RFQ, edits production code or opens a SQLite database.

---

## 3. What is on disk

| Item | Path | Readable here | Use |
|---|---|---|---|
| Stats API schedule with officials, one day (15 games, all four umpires) | `research/mlb_specialist/samples/sched.json` | Yes | Plate umpire key for the prototype |
| Stats API box score with officials, one game | `research/mlb_specialist/samples/box.json` | Yes | Confirms the `officials` layout |
| Pitch-level Statcast, one day (4,424 pitches, locations and zone heights) | `research/mlb_specialist/samples/sc.csv`; slim copy `CLA-070_scripts/sc_slim.jsonl` | Yes | Takes, called strikes, strikeouts, walks |
| Public leaderboard: 88 umpires, career BUM grade, CALL/G, SELL/G, accuracy | `research/discovery/reddit_alpha/raw/um_leaderboard.md` | Yes | Join target and spread of true talent. Snapshot through 2026-09-27 |
| Public method and stability pages | `.../raw/um_methodology.md`, `.../raw/um_metric-stability-r-values.md`, `.../raw/bum_thread.txt` | Yes | Definitions, reliability, drift |
| Game table with closing totals 2023–Aug 2025 (6,352 games) | `CLA-086_scripts/mlb_feat.jsonl` | Yes | Totals sensitivity |
| Walk-forward tail-total legs 2022–2025 | `CLA-086_scripts/mlb_wf_legs.jsonl` | Yes | Baseline calibration |
| Strikeout walk-forward 2024–2026 | `research/mlb_specialist/backtests/k_outs_results_raw_*.json`, `CLA-070_scripts/r_lockzone_*.jsonl` | Yes | Baseline calibration, rung base rates |
| FBQ-833 output: real Kalshi strikeout legs for 2026 (28,604 after its filters) scored by rung, with a wide-umpire cell and a price-matched placebo | `research/freebuff_runs/fbq833_rt_mlb2027_pitcher_k_batter_power_right_tail_ceiling_yes_data_gate.json` (`k_market`, `k_sweep`) | Yes | The only walk-forward umpire result on disk (§6.5); price baselines by rung (§6.4) |
| FBQ-529 output: season walk-forward by feature block | `research/freebuff_runs/fbq529_mlb_custom_whiff_tunneling_umpire_zone_k_alt_ladder.json` (`historical_season_wf`) | Yes | Upper bound on the whole mechanism block; rung hit rates by season (§6.5) |
| Game table with `hp_ump_id` 2023–2026 | `research/freebuff_runs/fbq529_work/games_20xx.parquet` | **No** (zstd parquet) | The only multi-season plate-umpire key on disk |
| Umpire-game aggregates 2023–2026 | `fbq529_work/sc_agg/ug_20xx.parquet` | **No** | No locations and an empty `umpire` column (`fetch_statcast_agg.py`), so not enough even when opened |
| Stats API schedules 2023–2025 | `research/freebuff_runs/fbq530_work/raw/sched_20xx.json` | Yes | **No officials** (0 matches) [M] |
| Pitch-level Statcast 2018–2026 | Drive archive (`research/mlb_specialist/data/` is empty) | No | Needed for the real build |

Other facts confirmed here [M]: Savant's `umpire` column is empty in every row, so the plate umpire must come from the Stats API. `research/library/FACTORS_MLB.md:15` records that no MLB factor is implemented in `models/`, so there is no production path to wire into yet.

Prior results on umpire features: the specialist's strikeout model used a strikeouts-per-batter umpire term (shrunk at 2,000 batters) and an all-takes called-strike rate (shrunk at 3,000 takes), both keyed on the realised umpire (CLA-014 audit item A2). CLA-070 showed that two thirds of that denominator carries no umpire information. FBQ-529 tested an out-of-zone called-strike index against Kalshi strikeout quotes: 216 tests, none passed, verdict no edge. FBQ-833 (2026-12-26) rebuilt the same kind of index (cumulative out-of-zone called-strike rate since 2023, shrunk at 300 pitches, no decay) and scored a wide-umpire cell on high strikeout rungs: verdict no edge. Its numbers are in §6.5.

---

## 4. Prototype join on 2025-07-04

### 4.1 Method

1. **Umpire key.** `sched.json` → one row per game with `hp_id`, `hp` and the three base umpires (`ump_games_20250704.jsonl`).
2. **Public grades.** The leaderboard table → 88 rows keyed on a letters-only lower-case name (`um_leaderboard.jsonl`).
3. **Takes.** Statcast rows with `description` in {ball, blocked_ball, called_strike} and a location: 2,267 rows, 723 called strikes. Signed edge distance `d` in inches from the ball-touch boundary (17-inch plate plus one ball radius of 1.45 inches, rounded corners), positive for a true strike. Edge label batter-relative: inside, outside, top, bottom.
4. **League difficulty curve.** Logistic in `d`, one curve per edge, fitted by Newton steps. Each game is scored with curves fitted on the other 14 games, so no game grades itself.
5. **Per-game metrics.** `CALL = Σ(correct − g)`, `SELL = Σ(called strike − p)` on close true balls, `CSAE = Σ(called strike − p)` on all takes, `BUM Raw = 100 × (1 − Σ_misses −ln(1 − g) / Σ_all (1 − g)·−ln(1 − g))`, with `p` the league called-strike probability and `g` the league accuracy on that pitch (capped at 0.995 [A]).
6. **Outcomes and market.** Strikeouts, walks, plate appearances and starter lines from the same Statcast rows; runs from the schedule; closing total from `mlb_feat.jsonl` (14 of 15 games; the Athletics home game is missing from the line cache).

Two proxies differ from the public method: location is Statcast's front-of-plate value rather than mid-plate, and the vertical zone is Statcast `sz_top`/`sz_bot` rather than 27.0%–53.5% of batter height. League-relative numbers survive this because the curve is fitted on the same proxy. Accuracy against the zone, extra and squeezed counts and BUM Raw are not comparable with the public site.

### 4.2 Difficulty curve [M]

| Edge | Takes within 6 in | Slope (logit per inch) | 50% point `d` (in) | League accuracy 2 in outside | 2 in inside |
|---|---:|---:|---:|---:|---:|
| All | 1,385 | 1.09 | +0.41 | 93.3% | 85.1% |
| Inside | 294 | 1.17 | +0.74 | 96.1% | 81.3% |
| Outside | 500 | 1.10 | +0.09 | 90.8% | 89.1% |
| Top | 259 | 0.94 | +1.17 | 95.2% | 68.5% |
| Bottom | 332 | 1.29 | +0.06 | 93.4% | 92.4% |

The public curve is steeper (about 80% accuracy at 1 inch and 95% at 2 inches, a slope near 1.4–1.5 [L]). The flatter slope and the shifted top and inside edges are what the two proxies should produce: Statcast's zone top sits above the challenge-system top, and a front-of-plate location is noisier than mid-plate. A logistic also overstates strikes on close balls (15.9% called at 0.5–1.0 inches outside against 22% fitted), which is why the sum of single-game SELL over the day is −6.1 rather than zero. The production build uses quarter-inch bins per edge and per side, as the public method does (§8.1).

### 4.3 Join table [M]

Public columns are career values from the snapshot. Rebuilt columns are this single game.

| Game | Plate umpire | Public: games | BUM | CALL/G | SELL/G | Rebuilt: takes | close | CALL | SELL | CSAE | K | BB | Runs | Close |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| BOS @ WSH | Bill Miller | 156 | 68 | −0.75 | +1.30 | 154 | 26 | −0.01 | −0.66 | +1.13 | 17 | 8 | 13 | 8 |
| CIN @ PHI | Ryan Wills | 152 | 75 | +0.07 | −0.14 | 158 | 32 | +0.05 | −0.66 | −2.60 | 18 | 7 | 15 | 8 |
| STL @ CHC | James Jean | 56 | 94 | +1.34 | −1.46 | 156 | 30 | +2.06 | −1.20 | +4.26 | 12 | 5 | 14 | 9.5 |
| NYY @ NYM | Mike Estabrook | 130 | 57 | −1.47 | +1.05 | 162 | 29 | −7.53 | +0.17 | +5.39 | 16 | 5 | 11 | 9.5 |
| PIT @ SEA | Edwin Moscoso | 159 | 95 | +1.89 | −1.65 | 120 | 26 | +2.61 | −1.21 | −1.25 | 18 | 3 | 6 | 7 |
| TB @ MIN | Mark Ripperger | 153 | 92 | +1.00 | −0.02 | 135 | 31 | +2.82 | −1.59 | −0.11 | 18 | 5 | 7 | 10 |
| TEX @ SD | Alex MacKay | 110 | 82 | +0.41 | −0.03 | 161 | 36 | +0.49 | −1.02 | −3.19 | 15 | 11 | 5 | 8.5 |
| LAA @ TOR | Jordan Baker | 147 | 70 | −0.16 | −0.24 | 148 | 33 | −0.29 | +0.07 | −1.49 | 18 | 5 | 7 | 9 |
| DET @ CLE | Willie Traynor | 47 | 87 | +0.97 | −1.59 | 182 | 52 | −1.27 | −1.31 | −3.55 | 16 | 6 | 3 | 8.5 |
| MIL @ MIA | Cory Blaser | 140 | 71 | −0.61 | +0.49 | 167 | 42 | −1.16 | +1.78 | +3.11 | 19 | 6 | 11 | 8 |
| BAL @ ATL | Austin Jones | 57 | 94 | +1.21 | −0.27 | 121 | 29 | −0.14 | +0.44 | −0.26 | 16 | 2 | 5 | 8.5 |
| CWS @ COL | Emil Jimenez | 118 | 76 | +0.16 | +0.51 | 145 | 30 | +1.32 | −1.75 | −1.82 | 16 | 6 | 5 | 11 |
| HOU @ LAD | Quinn Wolcott | 144 | 89 | +0.78 | −0.41 | 171 | 32 | +2.40 | −2.37 | −2.69 | 14 | 14 | 19 | 9 |
| KC @ AZ | Mark Wegner | 131 | 83 | +1.12 | −1.27 | 149 | 26 | +2.90 | −0.83 | −0.44 | 18 | 4 | 12 | 8.5 |
| SF @ ATH | Andy Fletcher | 145 | 50 | −2.07 | +0.75 | 138 | 30 | −3.08 | +4.02 | +5.17 | 23 | 3 | 13 | n/a |

### 4.4 What the day shows [M]

| Quantity | Value |
|---|---:|
| Plate umpires matched to the public table | 15 of 15 |
| Takes per game; close takes (league accuracy under 90%) per game | 151.1; 32.3 (21.3% of takes) |
| Close true balls per game (the SELL denominator) | 13.6 (public figure: 20.7 [D from L]) |
| Single-game CALL: observed SD; SD from binomial noise alone | 2.73; 2.68 |
| Single-game SELL: observed SD; noise SD | 1.59; 1.49 |
| Single-game CSAE: observed SD; noise SD | 3.03; 2.68 |
| Correlation, rebuilt single-game CALL with public career CALL/G | 0.77 (95% interval 0.42 to 0.92) |
| Same for SELL; for BUM Raw against BUM grade | 0.43; 0.53 |
| Correlation of game CSAE with strikeouts; walks; runs | +0.24; −0.42; +0.34 |
| Per game: strikeouts, walks, plate appearances, runs, closing total (14 games) | 16.9; 6.0; 77.3; 9.73; 8.79 |
| Batters faced per start (30 starts); share of the game's plate appearances | 23.2; 30.0% |

Reading:

- The key and the geometry are right. A local rebuild lines up with the public career numbers on the first try, most strongly for CALL, where two outlier games (Estabrook −7.5, Fletcher −3.1) belong to two of the lowest-graded umpires.
- Nearly all single-game variance is noise. A single-game report card is not a feature.
- The outcome correlations are uninformative at n = 15 (|r| must exceed 0.51 for p < 0.05) and the runs correlation has the wrong sign for the mechanism. They are listed so that nobody reads them as evidence.
- **Leak warning.** The public numbers include this game and 14 later months. Using a career or season-to-date snapshot as a feature for a past game is the same error as the paid-feed snapshot leaks found in CLA-085 and CLA-118.

### 4.5 Count effects and the response per flipped call [M]

Two further measurements on the same day. Both use the leave-one-game-out location curve of §4.2, which does not know the count.

**The league zone depends on the count.**

| Count class | Takes | Called strikes | Expected from location | Difference | z | Close takes | Difference per 100 close takes | z on close takes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| First pitch | 767 | 335 | 327.7 | +7.3 | +1.1 | 182 | +0.9 | +0.3 |
| Two strikes | 504 | 58 | 66.2 | −8.2 | −2.1 | 70 | −11.7 | −2.3 |
| Three balls, fewer than two strikes | 86 | 42 | 38.2 | +3.8 | +1.7 | 24 | +19.8 | +2.4 |
| All other counts | 910 | 288 | 289.2 | −1.2 | −0.2 | 208 | −1.6 | −0.6 |

The zone shrinks with two strikes and grows with three balls. Four classes were tested on one day, so the sizes are rough, but the direction matches the long-known count pattern in called zones [U: recalled, not re-checked]. A curve without count would charge every umpire with the same pattern, and an umpire who sees more two-strike takes in a game would look tight for that reason alone. The production curve carries a count-class offset (§8.2).

**Strikeouts and walks per flipped call.** For each count, `P(K)` and `P(BB)` are the shares of the day's plate appearances that passed through that count and ended in a strikeout or a walk (1,160 plate appearances). Turning a ball into a called strike at count (b, s) changes the strikeout probability by `P(K | b, s+1) − P(K | b+1, s)`, with a third strike counted as 1 and a fourth ball as 0. Walks are treated the same way.

| Count | Plate appearances through it | P(K) | P(BB) | ΔK per flipped call | ΔBB per flipped call | Close takes |
|---|---:|---:|---:|---:|---:|---:|
| 0-0 | 1,160 | 0.219 | 0.073 | +0.096 | −0.086 | 182 |
| 0-1 | 574 | 0.293 | 0.047 | +0.210 | −0.065 | 51 |
| 0-2 | 248 | 0.460 | 0.020 | +0.610 | −0.033 | 16 |
| 1-0 | 437 | 0.197 | 0.133 | +0.033 | −0.228 | 56 |
| 1-1 | 445 | 0.249 | 0.085 | +0.130 | −0.154 | 52 |
| 1-2 | 333 | 0.390 | 0.033 | +0.621 | −0.090 | 23 |
| 2-0 | 134 | 0.216 | 0.313 | +0.143 | −0.421 | 21 |
| 2-1 | 230 | 0.261 | 0.187 | +0.261 | −0.427 | 28 |
| 2-2 | 277 | 0.379 | 0.090 | +0.768 | −0.272 | 18 |
| 3-0 | 51 | 0.118 | 0.608 | +0.118 | −0.482 | 11 |
| 3-1 | 85 | 0.118 | 0.518 | +0.232 | −0.728 | 13 |
| 3-2 | 151 | 0.232 | 0.272 | +1.000 | −1.000 | 13 |

| Weighting of counts | ΔK per extra called strike | ΔBB per extra called strike |
|---|---:|---:|
| Close takes (484) | +0.211 | −0.198 |
| Close true balls (204, the SELL denominator) | +0.224 | −0.185 |
| Contestable mass, Σ p(1 − p) over all takes | +0.209 | −0.192 |
| All takes (2,267) | +0.252 | −0.178 |

Reading:

- The response constants used in §6 and §8 (+0.20 strikeouts and −0.20 walks per extra called strike) came from framing-run regressions on pre-2019 seasons. A different route, on 2025 pitches, gives +0.21 and −0.20. The count-state rates come from one day, so the sampling error is roughly ±0.02 to 0.03 [D, rough], and the day's rates are used to score the day's own takes. It is a consistency check on the constant, not a fitted coefficient.
- This is a first-order number. It leaves out what a larger zone does to swing decisions and to pitch counts (a longer start).
- **Leverage is concentrated.** Two-strike counts hold 14.5% of close takes and 49.7% of the strikeout leverage. Three-ball counts hold 7.6% of close takes and 29.0% of the walk leverage.
- **Leverage weighting costs reliability.** The noise variance of plain called strikes above expected is 7.20 per game. For the strikeout-weighted sum, `Σ (called strike − p)·ΔK`, it is 0.683 strikeouts² per game. If an umpire's offset were the same at every count, the weighted sum would need about twice as many games as the plain sum for the same reliability, and a two-strike-only zone measure about seven times as many (§5.2). The plain count-adjusted measure stays the primary feature; the two-strike measure is logged to learn whether umpires differ by count at all.

---

## 5. Metrics, shrinkage and decay

### 5.1 The public metric family [L]

| Metric | Definition | Channel | Within-season half-split r (full-season ceiling) | Year-to-year r |
|---|---|---|---:|---:|
| BUM Raw | Severity-weighted misses against the league, each miss weighted by −ln(1 − g) | Skill | 0.618 (0.761) | 0.726 |
| CALL/100 | Σ(correct − g) per 100 close calls | Skill | 0.591 (0.741) | 0.670 |
| Zone & Routine | BUM on true strikes and routine balls | Skill | 0.551 (0.708) | 0.653 |
| Raw accuracy | Correct calls over takes | Skill, diluted | 0.529 (0.691) | 0.594 |
| SELL/100 | Extra called strikes on close true balls | **Zone size** | 0.621 (0.765) | 0.572 |
| 4-edge tilt | Where the zone sits by edge | Zone shape | 0.65–0.90 (thread comment) | not given |
| Single-game "consistency" | Agreement with the umpire's own zone that night | None | not a skill measure: it rewards a stable biased zone | not given |

Source: 440 qualified umpire-seasons, 326 consecutive pairs, 12,130 games, 2022–2026. Umpire Scorecards publishes per-game accuracy, consistency and run "favor" [U: recalled, not re-checked; the repo holds only its challenge-system explainer, `FACTORS_MLB.md:247`, and notes no stable bulk access, `:36`]. Mapping for betting:

- **Accuracy (BUM, CALL)** has no direction. A less accurate umpire is not by that fact a pitcher's umpire. It matters through its correlation with zone size and as a variance term.
- **Bias (SELL, net called strikes above expected, edge tilt)** has direction and drives strikeouts, walks and runs.
- **Consistency** is not used. A consistently wide zone is already captured by SELL and tilt.

From the 88-umpire public table [M]: career CALL/G has SD 0.90 and SELL/G has SD 0.69 among the 72 umpires with 100 or more plate games; the two correlate at −0.77; the slope of SELL on CALL is −0.59 extra strikes per call.

### 5.2 Shrinkage constants [D]

For a per-game rate, the shrunk estimate is `Σ w·x / (Σ w + k)` toward the league mean of zero, with `k` the number of plate games at which signal equals noise.

| Metric | Route 1: public half-split r with 13.8 games per half (12,130 games over 440 qualified seasons, an upper bound) | Route 2: sample-day noise variance over career spread | Adopted `k` |
|---|---|---|---:|
| CALL | 13.8 × (1 − 0.591)/0.591 = 9.6 games | 7.20 / (0.90² − 7.20/140) = 9.5 games | **9.5 games** (about 330 close calls) |
| SELL | 13.8 × (1 − 0.621)/0.621 = 8.4 games | 3.39 / (0.69² − 3.39/140) = 7.5 games (noise rescaled to 20.7 close true balls) | **8 games** (about 170 close true balls) |
| BUM Raw | 13.8 × (1 − 0.618)/0.618 = 8.5 games | not rebuilt on a comparable zone | **8.5 games** |
| CSAE (net zone size) | no public figure | 7.20 / τ², τ unknown | **9 games [A]**, to be estimated (ticket U5) |

The two routes use different data (public split-half correlations; one day of pitches plus the career table) and agree within one game. The specialist's fixed 3,000 takes is about 20 games, twice too heavy; FBQ-529's 250 out-of-zone pitches is under 3 games, far too light.

Count-specific measures, from the §4.5 noise figures and an assumed true spread of 0.9 called strikes per game for net zone size that is the same at every count [D on A]:

| Measure | Noise variance per game | Signal SD per game | `k` (games) | Decision |
|---|---:|---:|---:|---|
| Net called strikes above expected, count-adjusted | 7.20 | 0.90 | 9 | Primary feature |
| Strikeout-leverage-weighted sum | 0.683 | 0.90 × 0.21 = 0.19 | 19 | Shadow only |
| Two-strike takes only | 1.03 | 0.90 × 14.3% = 0.13 | 62 | Shadow only; about two seasons to reach half weight |

If umpires do differ by count, the last two rows carry more signal than the uniform assumption gives them and their `k` falls. That is what the shadow log is for (gate P2b, §9).

### 5.3 Decay [D from L]

- **SELL drifts.** Quarter-to-quarter correlations of 0.417 (adjacent), 0.377 (two apart) and 0.274 (three apart) imply a true-talent autocorrelation of 0.81 per quarter, about 0.97 per plate game, a half-life near 3.3 quarters. Across a winter the matched half-season correlation falls from 0.550 to 0.447, a further factor of 0.81.
- **BUM and CALL do not drift within a season.** Year-to-year persistence of true talent is 0.726/0.761 = 0.95 for BUM and 0.670/0.741 = 0.90 for CALL.
- **The 2026 break.** 2025 predicted first-half 2026 SELL at 0.608 and second-half 2026 at 0.393; first half against second half within 2026 was 0.336, half the usual ceiling. Games before the 2026 All-Star break get an extra weight of 0.5 [A, consistent with 0.336/0.671].
- **Spread is shrinking.** True-talent SD of SELL/100 fell 28% from 2023 to 2026 (4.71 → 3.40). Use the 2026 spread for 2027 priors.

Weights for a zone-size feature: `w = 0.97^(plate games ago) × 0.81^(winters crossed) × 0.5 if before the 2026 break`. For a veteran with 30 plate games a year, the effective sample on Opening Day 2027 is 9.9 (second half 2026) + 3.1 (first half 2026) + 2.6 (2025) = 15.7 games, so the shrink factor is 15.7/(15.7 + 8) = 0.66 and the SD of shrunk SELL across umpires is 0.69 × √0.66 = **0.56 extra called strikes per game**. A new umpire with fewer than 8 plate games is shrunk by more than half and should be read as league average.

---

## 6. How much can the umpire move a leg?

### 6.1 Strikeout rungs

Base rates per rung are from the specialist's 2026 walk-forward test season (4,938 starts) [W]. For a 1% change in a starter's strikeout rate the change in `P(K ≥ k)` is `k × P(K = k)` points (exact for a Poisson mixture) [D]. The Opening Day column applies one SD of the shrunk prior: 0.56 called strikes × 0.20 strikeouts per called strike [D on L, CLA-031 §5.5; measured at 0.21 in §4.5] × 30% starter share = 0.034 strikeouts, 0.72% of the 4.69 mean.

| Rung | Hit rate 2026 [W] | P(K = k) | Points per 1% rate change | One-SD umpire, Opening Day 2027 | Two-SD umpire |
|---|---:|---:|---:|---:|---:|
| 2+ (YES floor) | 90.6% | 0.106 | 0.21 | 0.15 | 0.31 |
| 3+ (YES floor) | 80.0% | 0.142 | 0.42 | 0.31 | 0.61 |
| 4+ | 65.8% | 0.164 | 0.65 | 0.47 | 0.94 |
| 5+ | 49.5% | 0.145 | 0.73 | 0.52 | 1.05 |
| 6+ | 35.0% | 0.122 | 0.73 | 0.53 | 1.05 |
| 7+ | 22.8% | 0.096 | 0.67 | 0.48 | 0.96 |
| 8+ (NO ceiling 86.8%) | 13.2% | 0.052 | 0.42 | 0.30 | 0.60 |
| 9+ (NO ceiling 92.0%) | 8.0% | 0.041 | 0.37 | 0.27 | 0.54 |

CLA-014 planned with a 2% SD for umpire strikeout multipliers [A there]. The public spread and the framing response give about a third of that. At 2% every figure in the one-SD column is multiplied by 2.8.

### 6.2 Tail totals

From 6,352 games with a clean close, 2023 to August 2025 [M]. "Cap" is `floor(close + k)`, the NO Over leg wins when the final total is at or under the cap, and the density is the mean share of games landing on the cap or one run above it. One SD at Opening Day is 0.56 × 0.135 runs per called strike [L, `FACTORS_MLB_EFFECTS.md:653`] = 0.076 runs.

| Offset `k` | NO Over hit rate | Density per run | Points per 0.10 runs | Points per 0.25 runs | One-SD umpire, Opening Day 2027 |
|---|---:|---:|---:|---:|---:|
| 4.5 | 84.3% | 0.048 | 0.48 | 1.19 | 0.36 |
| 5.5 | 88.3% | 0.036 | 0.36 | 0.89 | 0.27 |
| 6.5 | 91.4% | 0.027 | 0.27 | 0.67 | 0.20 |
| 7.5 | 93.7% | 0.021 | 0.21 | 0.52 | 0.16 |

A multiplicative model of scoring would raise the far-tail figures by half or more (a 1% scale change is 0.15 runs at a cap of 15). Either way the effect on a 90%+ total leg is under half a point for all but the most extreme umpires.

### 6.3 Why leg-level validation is out of reach [D]

For nested calibrated forecasts the expected Brier gain equals the mean squared probability change, `s²`, and the paired per-leg difference has variance `4·p(1 − p)·s²`. Two standard errors therefore need `n = 16·p(1 − p)/s²` legs, assuming the umpire effect is known exactly.

| Leg | `s` (one-SD shift) | Brier gain | Legs needed | Seasons of data |
|---|---:|---:|---:|---:|
| K 2+ floor, rate SD 0.8% | 0.0017 | 0.000003 | 473,000 starts | 96 |
| K 2+ floor, rate SD 2% | 0.0042 | 0.000018 | 75,700 starts | 15 |
| K 5+ (at the money), rate SD 0.8% | 0.0058 | 0.000034 | 118,000 starts | 24 |
| NO Over close + 6.5, run SD 0.10 | 0.0027 | 0.000007 | 174,000 games | 72 |
| NO Over close + 6.5, run SD 0.25 | 0.0067 | 0.000045 | 27,800 games | 11 |

FBQ-529's clustered intervals on Brier differences were ±0.005 to ±0.02 on 67 to 393 legs per cell. An umpire term adds at most 0.00005. **A leg-level test against the market will return "no difference" whether or not the term is right.**

Power at the mechanism level (one season = 2,430 games; shrunk prior SD 0.56 called strikes) [D]:

| Test | Signal SD | Outcome noise SD | t in one season | t in four seasons |
|---|---:|---:|---:|---:|
| G1: game CSAE on the as-of prior | 0.56 | 3.0 [M] | 9.2 | 18 |
| G2: game strikeout residual on the prior | 0.11 | 4.3 [A] | 1.3 | 2.6 |
| G3: total-runs residual against the close on the prior | 0.076 | 4.41 [M] | 0.8 | 1.7 |

Only G1 can be settled quickly. The response coefficients (strikeouts and runs per called strike) cannot be learned from our own data in time; they stay as literature priors and are tested only for contradiction.

### 6.4 Baselines the term must not make worse [W]

Strikeout rungs, specialist model without lineup features, test seasons 2024–2026, 14,836 starts (`CLA-070_scripts/r_lockzone_clean.jsonl`, `r_lockzone_by_version.jsonl`). These runs already contain the crude realised-umpire features.

| Leg set | n | Mean predicted | Hit rate | Gap (pp) |
|---|---:|---:|---:|---:|
| YES legs, all rungs, predicted 90–95% | 8,945 | 92.61% | 92.38% | −0.23 |
| YES legs, all rungs, predicted 95–100% | 7,661 | 96.95% | 96.70% | −0.25 |
| YES floors, the two floor rungs, predicted 90%+ | 15,409 | 94.75% | 94.37% | −0.38 |
| NO ceilings, the four ceiling rungs, predicted 90%+ | 35,015 | 96.17% | 95.73% | −0.44 |

Brier by rung in 2026 (4,938 starts): 2+ 0.0696, 3+ 0.1300, 4+ 0.1898, 5+ 0.2115, 6+ 0.1947, 7+ 0.1521, 8+ 0.1012, 9+ 0.0674.

Tail totals, expanding-by-season walk-forward, 2022–2025, 8,665 games per class (`CLA-086_scripts/mlb_wf_legs.jsonl`; class `R0k` wins when the final total is at or under `floor(close + k)`):

| Class | n | Hit rate | Mean predicted | Brier | Brier of the constant rate |
|---|---:|---:|---:|---:|---:|
| R05 | 8,665 | 86.38% | 86.19% | 0.11766 | 0.11764 |
| R06 | 8,665 | 89.95% | 89.88% | 0.09041 | 0.09042 |
| R07 | 8,665 | 92.65% | 92.66% | 0.06811 | 0.06811 |
| R08 | 8,665 | 94.76% | 94.65% | 0.04966 | 0.04965 |
| R09 | 8,665 | 96.23% | 96.10% | 0.03632 | 0.03631 |

The line-relative table is calibrated to within 0.2 points and has no resolution beyond the closing line. The existing calibration gaps on strikeout floors (0.2 to 0.4 points) are as large as a two-SD umpire. An umpire term cannot fix those gaps and must not be tuned to.

Real Kalshi strikeout quotes, 2026 season, from FBQ-833 (`k_market.by_k_line`): quotes with a spread of 5c or less, median 0.25 hours before first pitch, 184 dates, 2,379 games, 273 pitchers. YES columns are as quoted. NO columns are derived: NO hit = 1 − YES hit, NO ask ≈ 1 − YES bid, with YES bid = 2 × mid − ask [D]. The model column is FBQ-833's base walk-forward model (trained on 2023–2025).

| Rung | Legs | YES hit | YES mid | YES ask | Brier, mid | Brier, model | NO hit | NO ask (derived) | Leg we would hold |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 2+ | 1,504 | 89.10% | 88.86% | 90.02% | 0.0931 | 0.0965 | - | - | YES floor, *PROT |
| 3+ | 3,132 | 81.58% | 81.44% | 82.50% | 0.1399 | 0.1445 | - | - | YES floor, *PROT |
| 8+ | 3,422 | 16.95% | 16.37% | 17.27% | 0.1279 | 0.1300 | 83.05% | 84.5% | NO ceiling |
| 9+ | 2,308 | 14.04% | 11.85% | 12.79% | 0.1145 | 0.1153 | 85.96% | 89.1% | NO ceiling |
| 10+ | 1,304 | 9.82% | 9.19% | 10.16% | 0.0850 | 0.0856 | 90.18% | 91.8% | NO ceiling |
| 11+ | 538 | 7.62% | 7.68% | 8.66% | 0.0697 | 0.0699 | 92.38% | 93.3% | NO ceiling |
| 12+ | 193 | 5.70% | 6.50% | 7.50% | 0.0538 | 0.0532 | 94.30% | 94.5% | NO ceiling |

Four points. The mid is calibrated on the floors (within 0.3 points) and beats the model on Brier at every rung from 2+ to 11+. The YES ask on floors runs about 0.9 points above the hit rate, the same gap found on other sports (CLA-103). Every NO ceiling from 8+ to 11+ hit below its derived ask, by 0.9 to 3.1 points. The 9+ rung hit 2.2 points above its mid (z = 3.0, one of 14 rungs examined), which makes NO ceilings at 9+ about 3 points worse than their derived ask in 2026; this is a price observation, unrelated to the umpire, and it needs a second season before it is treated as a rule. The rung is quoted only for some pitchers, so these hit rates differ from the all-starts rates in §6.1.

### 6.5 The walk-forward umpire evidence that exists on disk [W]

**FBQ-833, wide-umpire cell.** The feature is `ump_zone_expansion_index`: the plate umpire's cumulative out-of-zone called-strike rate from games strictly before the slate date (from 2023, shrunk toward the league rate at 300 pitches, no decay), minus a running league rate. Thresholds are the 40th and 60th percentiles of the 2023–2025 values (−0.0162 and −0.0111). Legs are YES on high strikeout rungs (two or more above the pitcher's main line) at real 2026 Kalshi quotes. The placebo is the narrow-umpire set matched on price band.

| Set | Legs | Pitcher-games | Games | YES hit | Mid | Ask | Hit − mid | Hit − ask | Brier, mid | NO-side hit |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| All high rungs | 10,422 | 4,251 | 2,345 | 12.48% | 11.79% | 12.71% | +0.70 | −0.23 | 0.1059 | 87.52% |
| Wide umpire (index ≥ 60th percentile) | 7,753 | 3,158 | 1,745 | 12.28% | 11.81% | 12.73% | +0.47 | −0.45 | 0.1043 | 87.72% |
| Narrow umpire, price-matched (index ≤ 40th percentile) | 671 | 276 | 148 | 13.86% | 11.71% | 12.69% | +2.15 | +1.17 | 0.1144 | 86.14% |

- Wide minus narrow: −1.58 points in hit rate and −1.68 points against the mid. Counting each pitcher-game once (conservative, because a pitcher's rungs are nested), the standard error is 2.16 points, so z = −0.7 and −0.8 [D].
- A wide zone should raise strikeouts and so raise YES hits on high rungs. The observed sign is the opposite. It is noise: the mechanism of §6.1 predicts about +0.5 points between the top and bottom 40% of umpires on these rungs, and this test's standard error is four times that.
- At the ask, YES on wide-umpire high rungs lost 12.1% after fees (95% interval −19.2% to −4.8%, clustered by game). No umpire cell is a reason to buy a ceiling YES.
- **The cell is unbalanced.** 74% of the 2026 high-rung legs sat above the 2023–2025 60th percentile, where 40% would be expected, and the price-matched narrow set found only 671 legs. The 2023–2025 mean of the index is −0.016, not 0. The index is a cumulative umpire rate set against a moving league rate, so a league-wide trend in called strikes (or the 2026 zone change) shifts every umpire together. The cause was not traced here. The design lesson is firm either way: centre each game on the league curve of its own period before it enters an umpire prior, re-centre on a trailing league mean, and define flags by rank within the current period (§8.2, §8.5).

**FBQ-833, candidate sweep.** All five umpire interactions (`c_csw_x_ump_zone`, `c_velo_x_ump_zone`, `c_leash_x_ump_zone`, `c_stuff_x_ump_zone`, `c_opp_whiff_x_ump_zone`) are marked as passing in all three folds, with Brier gains of 0.0050 to 0.0104. They are not evidence. The sweep scores "base model plus one candidate" against the training-season base rate of each rung (script lines 1387–1420), so the gain is the base model's. In the 2026 fold the five umpire interactions gained 0.01028 to 0.01045 and the five non-umpire candidates 0.01041 to 0.01058. The spread across candidates, at most 0.0003, bounds what any one of them adds.

**FBQ-529, feature blocks.** Pooled Brier over rungs 1+ to 12+, expanding walk-forward by season:

| Test season | Starts | Mean K | League-rate Brier | Base model (30 features) | Plus mechanism block (76 features, umpire terms included) | Gain from the whole block |
|---|---:|---:|---:|---:|---:|---:|
| 2024 (one training season) | 4,789 | 4.84 | 0.1157 | 0.1760 | 0.2270 | fold unusable: both worse than the league rate |
| 2025 | 4,799 | 4.79 | 0.1150 | 0.1048 | 0.1040 | 0.0008 |
| 2026 | 4,801 | 4.69 | 0.1160 | 0.1027 | 0.1009 | 0.0018 |

The whole mechanism block (whiff, called strikes plus whiffs, velocity, leash, lineup handedness, park and the umpire terms together) is worth 0.0008 to 0.0018 of Brier. §6.3 puts the umpire alone at 0.000003 to 0.00005, between about one sixteenth and one six-hundredth of that. No ablation of the umpire terms alone was run in either study.

**Season shift in the floors (FBQ-529, all starts).**

| Season | 2+ hit | 3+ hit | 8+ hit | 9+ hit | Base model predicted 2+ | Mechanism model predicted 2+ |
|---|---:|---:|---:|---:|---:|---:|
| 2024 | 91.81% | 81.90% | 14.60% | 7.83% | (fold unusable) | (fold unusable) |
| 2025 | 92.27% | 81.29% | 14.27% | 7.71% | 92.96% | 93.48% |
| 2026 | 90.73% | 80.11% | 13.18% | 7.92% | 92.83% | 92.31% |

The 2+ floor lost 1.54 points between 2025 and 2026 (standard error 0.57, z = −2.7) and mean strikeouts per start fell from 4.79 to 4.69. Both walk-forward models over-predicted the 2026 floor by 1.6 to 2.1 points; the Kalshi mid did not (table in §6.4). Whether the challenge system caused the drop is not established here. What it shows is the order of the errors: a season-level shift of 1.5 points and a model bias of 2 points sit above a two-SD umpire effect of 0.3 points. Fix the level against the price first.

---

## 7. Data sources and pre-game availability

### 7.1 Sources

| Layer | Source | Access | As-of status | Decision |
|---|---|---|---|---|
| Plate and base umpires, final | Stats API `schedule?hydrate=officials` and `game/{pk}/boxscore` → `officials` | Free; verified in the sample files | Final values; says nothing about when they were public | Labels and history, 2018–2026 |
| Plate umpire, as known pre-game | Forward snapshots of the same endpoint with `received_ts` (CLA-014 §2.4: every 15 minutes from T−4h) | Free | **Exists only from the day capture starts** | Required for any live feature |
| Called pitches with location | Baseball Savant Statcast CSV (`plate_x`, `plate_z`, `sz_top`, `sz_bot`, trajectory fields, `description`) | Free; 2018–2026 on Drive | By game date | Primary input to the rebuild |
| Original call before a challenge (2026+) | Stats API play-by-play challenge events | Free [U: field layout not inspected here] | Final | Needed so skill is graded on the human call |
| Batter height for the challenge-system zone | Stats API people endpoint | Free [U] | Static | Needed for the 27.0%–53.5% zone |
| Umpire Metrics (BUM, CALL, SELL) | umpiremetrics.com pages | Public pages; no bulk access or terms verified | Career and season-to-date snapshots | **Validation target only, never a feature** |
| Umpire Scorecards | umpscorecards.com | Public pages; bulk access not verified (`FACTORS_MLB.md:36`) | Per-game, posted after the game [U] | Validation target only |

The rebuild is the feature source. The public sites are used once per season to check that the rebuild reproduces their season-level numbers (gate P1). Scraping them daily would add a dependency with unverified terms and would add nothing: their inputs are the same Statcast rows.

### 7.2 Assignment timing

What the repo says:

| Claim | Where | Status |
|---|---|---|
| Plate umpire "known morning of" | `research/mlb_specialist/PLAN.md:112` | No source given |
| "Published ~1–2 days ahead" | `research/discovery/reddit_alpha/catalog.md:42` | No source given |
| "No guaranteed assignment lead time verified" | `research/library/FACTORS_MLB.md:36` | The honest position |
| Within a series the next plate umpire is the previous game's first-base umpire | CLA-031 §5.5, CLA-014 A2 | Prior, hit rate never measured |

What the sample day adds [M]: all 15 games on 2025-07-04 were game 1 of a three-game series. The within-series rule had nothing to work from that day. Crews carry their rotation from one series to the next [U], so the opener's plate umpire is, by the same rule, the first-base umpire of the crew's previous game in another city. That needs all four umpires for every game league-wide, which the Stats API returns.

For illustration, the rule's predictions for 2025-07-05 from the sample-day crews: Fairchild (WSH), Little (PHI), Tumpane (CHC), Diaz (NYM), Guccione (SEA), Lentz (MIN), Porter (SD), Merzel (TOR), B. Miller (CLE), Tosi (MIA), Eddings (ATL), Reyburn (COL), A. Johnson (LAD), Tomlinson (AZ), Gibson (ATH). They could not be checked: no file for that date is on disk.

### 7.3 Availability tiers

| Tier | Condition at `decision_ts` | Candidate set | Feature value |
|---|---|---|---|
| A `posted` | An officials snapshot with `received_ts ≤ decision_ts` names the plate umpire | That umpire, probability 1 | His shrunk prior |
| B `rotation` | No post; the crew's previous game is final and its first-base umpire is known | First-base umpire with probability `q`; the other three crew members share `1 − q` | Probability-weighted mean of the four priors |
| C `unknown` | Neither | none | 0 (league mean), `covered = false` |

`q` is the measured hit rate of the rule, separately for series openers and later games, and separately for doubleheaders. Until measured (ticket U3) tier B is logged but contributes 0. Substitutions (injury, call-ups) are the main failure mode; a posted umpire always overrides.

Timing to measure from the first spring game: for each game, the first `received_ts` at which the plate umpire appears, as minutes before first pitch; the share of games posted by T−6h, T−3h, T−90m and T−30m. The Kalshi strikeout quotes used by FBQ-529 had a median age of 0.25 hours before first pitch, so a term that is only available inside the last hour is still usable for late legs but not for morning builds.

### 7.4 The challenge regime

The challenge system has been live since 2026 (`FACTORS_MLB.md:7`). Three consequences:

1. **Grade the original call.** Statcast `description` holds the call after review. Skill and zone metrics use `original_call`, rebuilt from challenge events.
2. **Outcomes follow the final call.** The effect on strikeouts, walks and runs is the original-call tendency times the share that survives challenges, `ρ_final`. Challenges cluster on high-leverage counts, exactly where a called strike becomes a strikeout or a ball becomes a walk, so `ρ_final` may be well under 1. Prior 0.5 to 0.8 [A]; measured by regressing final-call CSAE on original-call CSAE by game (ticket U4).
3. **History is a weak prior.** Pre-2026 games get weight `ρ_pre = 0.5` (CLA-031's pre-registered value; consistent with 0.393/0.765 = 0.51 [D from L]).
4. **The league level moved in 2026.** Strikeout floors fell by 1.5 points and an umpire index frozen on 2023–2025 thresholds put 74% of 2026 legs in its "wide" cell (§6.5) [W]. Every league-relative quantity is therefore re-centred on a trailing 30-day league mean, and the 2027 curve is fitted on 2026 data only.

---

## 8. Feature definitions and integration

### 8.1 Tables

`ump_assign` (one row per game): `game_pk`, `official_date`, `hp_id`, `b1_id`, `b2_id`, `b3_id`, `crew_id` (hash of the sorted four ids), `series_game_no`, `dh_game_no`, `prev_crew_game_pk`, `prev_b1_id`.

`ump_snap` (forward only): `game_pk`, `received_ts`, `official_type`, `official_id`.

`takes` (one row per taken pitch): keys, `d`, `edge`, `count`, `pitch_group`, `stand`, `p_throws`, `catcher_id`, `cs_orig`, `cs_final`, `challenged`, `overturned`, `p` (league called-strike probability), `g`, `curve_src`.

`ump_game` (one row per umpire-game): sums of takes, close takes, close true balls, `call`, `sell`, `csae`, `csae_final`, weighted misses actual and expected, CSAE by edge.

### 8.2 Geometry and league curve

```
zone     = 17-inch plate; vertical 27.0% to 53.5% of batter height (2026+ rule), evaluated at mid-plate
           (project plate_x, plate_z back 8.5 inches with the Statcast trajectory fields)
           fallback for seasons without height: sz_bot, sz_top at the front of the plate (what §4 used)
dist     = max(dx, dy) inside the box; sqrt(max(dx,0)² + max(dy,0)²) outside       (feet)
d        = 1.45 − 12·dist                                                           (inches; > 0 true strike)
p(d,e)   = league called-strike rate in quarter-inch bins of d, by edge e, pooled to ≥ 200 takes per bin,
           forced non-decreasing in d; fitted on the prior season, or on earlier dates of the same season
           once 60 league game-days exist; refit from 2026 separately
cclass   = two_strike if strikes = 2; three_ball if balls = 3 and strikes < 2; other
p(d,e,c) = sigmoid(logit p(d,e) + δ_c), one offset δ_c per count class, chosen on the training rows so that
           expected called strikes equal actual called strikes within the class (§4.5)
g        = p if d > 0 else 1 − p
close    = g < 0.90
recentre = game CSAE, CALL and SELL each minus the league mean per game over the 30 days strictly before the
           game date (0 until 150 league games exist in the window); log the subtracted value as league_*_trail
```

The re-centring step exists because a curve fitted on last season carries last season's league level. Without it, a league-wide change is credited to every umpire at once (§6.5).

### 8.3 Umpire features (all strictly as of the day before the game)

| Feature | Definition | Shrink `k` | Decay | Use |
|---|---|---:|---|---|
| `ump_csae_g` | Σ w·CSAE / (Σ w + k): net called strikes above expected per plate game, original call | 9 | 0.97 per game, 0.81 per winter, 0.5 before the 2026 break | **Primary mean term** for K, BB, runs |
| `ump_sell_g` | Same for SELL (close true balls only) | 8 | same | Cross-check; public comparison |
| `ump_call_g` | Same for CALL | 9.5 | none within season; 0.90 per winter | Prior mean for `ump_csae_g` of thin umpires: −0.59 × `ump_call_g`; variance flag |
| `ump_bum_raw` | 100 × (1 − Σ w·AW / Σ w·EW) | 8.5 | 0.95 per winter | Reporting and gate P1 only |
| `ump_tilt_{in,out,top,bot}` | CSAE by edge per plate game | 12 each [A] | as `ump_csae_g` | Pitcher-specific exposure (v1) |
| `ump_csae_2s_g` | CSAE on two-strike takes only, per plate game | 62 [D on A, §5.2] | as `ump_csae_g` | Shadow only: does the umpire's two-strike zone differ from his overall zone? |
| `ump_klev_g` | Σ w·Σ(called strike − p)·ΔK(count) / (Σ w + k), with ΔK from the §4.5 table refitted on the prior season | 19 [D on A] | as `ump_csae_g` | Shadow only: strikeouts per game implied directly |
| `league_csae_trail` | League mean CSAE per game over the prior 30 days, already subtracted | - | - | Drift monitor; alert when its absolute value exceeds 0.5 |
| `ump_neff`, `ump_games_prior` | Σ w and raw count | - | - | Coverage and flags |
| `ump_src`, `ump_conf` | Tier A/B/C and the probability on the top candidate | - | - | Availability |
| `ump_csae_exp` | Probability-weighted `ump_csae_g` over the candidate set | - | - | What the models consume |

Thin umpires: when `ump_games_prior < 8`, the prior mean is the CALL-implied value above instead of zero, and the flag `UMP_ROOKIE` is set.

Catcher framing is a separate feature on the same pitches. The public two-way umpire-plus-catcher fit changes season SELL by under 1% (r 0.990 to 0.997 [L]), so the umpire prior needs no catcher adjustment. Interaction `ump_sell_g × catcher_framing` is logged in shadow only.

### 8.4 Integration

```
inputs per game: ump_csae_exp, ump_src, ρ_final
                 per starter i: base strikeout pmf f_i(k), base mean μ_i, starter share s_i = E[BF_i] / E[game PA]
                 per game: base P(total ≤ cap) for each tail cap, density dens(cap) from the §6.2 table

v0 (ship in shadow first)
  ΔCS_game   = ump_csae_exp
  ΔK_i       = ρ_final · 0.20 · ΔCS_game · s_i                  strikeouts, starter i
  ΔBB_i      = ρ_final · (−0.20) · ΔCS_game · s_i
  f_i'(k)    ∝ f_i(k) · exp(θ·k), θ chosen so the mean is μ_i + ΔK_i   (exponential tilt; shape kept)
  Δruns      = ρ_final · (−0.135) · ΔCS_game
  P'(total ≤ cap) = P(total ≤ cap) − dens(cap) · Δruns          clipped to [0.001, 0.999]
  second order: a larger zone saves pitches and lengthens the start; fold ΔCS into pitches per PA with a
  coefficient from CLA-031 T11, default 0

v1 (after gate P2)
  exposure_i = mean over pitcher i's takes in the prior 365 days of [p_u(d, e) − p(d, e)],
               logit p_u = logit p + θ_{u,e} for |d| ≤ 3, θ_{u,e} from ump_tilt
  ΔCS_i      = exposure_i · E[takes_i]            (about 44 takes per start, CLA-031)
  ΔK_i       = ρ_final · 0.20 · ΔCS_i
```

The response coefficients 0.20 and 0.135 are literature priors from the framing regressions. They are constants, not fitted, until gate P3 has four seasons behind it. The count-leverage measurement in §4.5 gives +0.21 strikeouts and −0.20 walks per extra called strike on 2025 pitches, so the strikeout and walk constants are supported from a second direction. The runs constant has no local check.

Caps: `|ΔK_i| ≤ 0.15` strikeouts and `|Δruns| ≤ 0.25` runs. A larger value means a bug or a thin-sample umpire that escaped shrinkage.

### 8.5 Flags (informational; none blocks a leg)

| Flag | Condition | Meaning |
|---|---|---|
| `UMP_BIG_ZONE` | tier A and `ump_csae_g ≥ +1.0` | About 1.8 SD wide. Worth ≤ 0.6 points on a strikeout floor |
| `UMP_SMALL_ZONE` | tier A and `ump_csae_g ≤ −1.0` | The reverse |
| `UMP_LOW_SKILL` | `ump_call_g ≤ −1.0` | More blown calls; variance, not direction |
| `UMP_ROOKIE` | `ump_games_prior < 8` | Prior is mostly league mean |
| `UMP_UNKNOWN` | tier C | No adjustment made |
| `UMP_CHANGED` | posted umpire differs from the tier B prediction, or changes between snapshots | Recompute; log both |
| `UMP_LEVEL_DRIFT` | absolute `league_csae_trail` above 0.5 called strikes per game | The league curve is stale; refit before trusting any zone flag |

Balance rule: over any 30 days, `UMP_BIG_ZONE` and `UMP_SMALL_ZONE` should each fire on 2% to 10% of covered games and within a factor of two of each other. If not, the centring is wrong; switch the two flags to the top and bottom tenth of `ump_csae_g` among umpires active in the last 365 days until the curve is refitted. A fixed cut-off carried over from earlier seasons is what unbalanced the FBQ-833 cell (§6.5).

---

## 9. Validation plan and promotion criteria

All tests are chronological: features use games strictly before the game date, curves come from the prior season, standard errors are clustered by date, and 2026+ is reported separately from earlier seasons.

| Gate | Test | Data | Pass | Kill |
|---|---|---|---|---|
| **P0 legality** | Every umpire feature has a snapshot with `received_ts ≤ decision_ts`; tier B hit rate `q` measured | 2027 snapshots; 2018–2026 finals for `q` | Snapshot coverage ≥ 98% of games; `q` reported with n ≥ 300 per tier | Posted later than T−60m in more than half of games **and** `q < 0.70`: the term is rarely available; park it |
| **P1 reproduction** | Rebuilt season CALL/100 and SELL/100 against the public table, umpires with ≥ 300 close calls | 2022–2026 | r ≥ 0.90 for both | r < 0.80: geometry or original-call recovery is wrong; stop |
| **P2 = G1 persistence** | Slope of realised game CSAE on `ump_csae_g` | 2023–2026 backfill, then 2027 | Slope in [0.7, 1.3], t ≥ 4, in the backfill and again on the first 600 games of 2027 | Slope < 0.4 or interval includes 0 after 600 games |
| **P2b centring and count** | Mean of game CSAE after re-centring, by 30-day window and by count class; share of games flagged big and small; between-umpire variance of `ump_csae_2s_g` beyond what a uniform offset implies | 2023–2026 backfill, then 2027 | Window means within ±0.3 called strikes per game; class means within ±1 per 100 close takes; flag shares inside the §8.5 balance rule. The two-strike feature moves from shadow to v1 only if its excess variance has t ≥ 3 | Window mean beyond ±0.5 for two consecutive windows: refit the curve and re-run P2 |
| **P3 = G2 response** | Slope of game strikeout and walk residuals (against pitcher and lineup expectations) on `ump_csae_g`; `ρ_final` from final against original CSAE | 2023–2027 pooled; 2026+ separately | Both signs match the mechanism in both regimes; pooled t ≥ 2; `ρ_final` with standard error | Sign opposite with t ≤ −2: set the response to 0 |
| **P4 no harm** | Shadow against base probability on graded 90%+ legs: strikeout YES floors (*PROT), strikeout NO ceilings, NO Over and YES Over tail totals | 2027 shadow rows | Brier(shadow) ≤ Brier(base) + 0.0001; calibration gap within ±1.0 point in the 90–95 and 95–100 bands; n ≥ 2,000 legs per band; legs raised by the term hit at least as often as legs lowered (sign only) | Calibration gap worsens by more than 0.5 points in either band |
| **P5 scope** | - | - | Passing P0–P4 promotes the term to **a component of the strikeout, walk and run marginals**. Nothing more | Use as a selector, veto or rung chooser needs the sample sizes in §6.3 and is not expected to be reachable |

G3 (runs residual on the prior) is reported with its interval as a sign check and is not a gate.

Pre-registered expectations, so the result can be judged against something: G1 slope 1.0; G2 strikeout slope +0.20·`ρ_final` per called strike; P4 Brier difference within ±0.00005; FBQ-822 verdict against prices: no edge.

---

## 10. Shadow-output schema (`ump_shadow_v1`)

One JSON line per game per decision time, with a `legs` array for candidate legs touched by the term. Written under `research/micro_process/shadow/` beside the `mp_shadow_v1` rows of CLA-071, keyed the same way.

```json
{
  "schema": "ump_shadow_v1",
  "sport": "MLB",
  "game_pk": 777245,
  "official_date": "2027-04-02",
  "first_pitch_ts": "2027-04-02T23:05:00Z",
  "decision_ts": "2027-04-02T20:10:00Z",
  "ump": {
    "src": "posted",
    "conf": 1.0,
    "first_seen_ts": "2027-04-02T19:45:12Z",
    "cands": [{"id": 427344, "name": "Bill Miller", "p": 1.0}],
    "rotation_pred_id": 431232,
    "changed": false
  },
  "prior": {
    "as_of_date": "2027-04-01",
    "games_prior": 156, "neff": 15.7,
    "csae_g": 0.62, "sell_g": 0.71, "call_g": -0.48, "bum_raw": -6.1,
    "csae_2s_g": 0.04, "klev_g": 0.09, "league_csae_trail": -0.11,
    "tilt": {"in": 0.05, "out": 0.41, "top": -0.02, "bot": 0.18},
    "curve_src": "prior_season", "regime": "abs_2026",
    "weights": {"decay_game": 0.97, "winter": 0.81, "pre_break_2026": 0.5, "k": 9}
  },
  "adj": {
    "version": "ump_v0", "rho_final": 0.65, "k_per_cs": 0.20, "runs_per_cs": -0.135,
    "csae_exp": 0.62, "d_runs": -0.054,
    "starters": [
      {"pitcher_id": 647336, "side": "home", "share": 0.30, "d_k": 0.024, "d_bb": -0.024},
      {"pitcher_id": 608337, "side": "away", "share": 0.31, "d_k": 0.025, "d_bb": -0.025}
    ]
  },
  "legs": [
    {"leg_key": "KXMLBKS-...-3", "market": "pitcher_k", "side": "YES", "rung": 3, "prot": true,
     "p_base": 0.9210, "p_shadow": 0.9226, "d_pp": 0.16, "ask": 0.93},
    {"leg_key": "KXMLBTOTAL-...-15", "market": "game_total", "side": "NO", "rung": 15.5, "prot": false,
     "p_base": 0.9390, "p_shadow": 0.9401, "d_pp": 0.11, "ask": 0.94}
  ],
  "flags": [],
  "covered": true,
  "graded": {
    "hp_actual_id": null, "csae_game": null, "csae_final_game": null, "takes": null,
    "k_game": null, "bb_game": null, "runs": null,
    "legs": [{"leg_key": "KXMLBKS-...-3", "hit": null, "actual": null}]
  }
}
```

Rules: `covered = false` and all `d_*` equal to 0 in tier C. `prot` is true on every YES player prop. `p_shadow` is logged, never fed back into the builder before P5. The `graded` block is filled by the post-slate job from final officials, Statcast and box scores; `hp_actual_id` against `ump.cands` gives the availability hit rates for P0. The example values are illustrative, not predictions.

---

## 11. Interaction with ticket rules

- **Protected Picks and *PROT.** Unchanged. A strikeout floor with a wide-zone umpire is still a YES player prop and still carries *PROT.
- **Exposure caps.** When a pitcher's safer strikeout ceiling rung is at its cap, the builder moves to a different player. A `UMP_SMALL_ZONE` flag never justifies a tighter ceiling on the same pitcher, and a `UMP_BIG_ZONE` flag never justifies a higher floor. The term moves a rung's probability by at most about half a point; a one-rung move changes it by 10 to 15 points (§6.1). The 2026 price table adds a second reason to switch pitcher instead of stepping down: NO ceilings at 8+ to 11+ hit 0.9 to 3.1 points below their derived asks, worst at 9+ (§6.4), so the tighter rung on the same pitcher was also the worse-priced one.
- **Dabble 16-leg slips.** Always 16 legs. Sixteen independent 92% legs sweep 26.3% of the time. With two strikeout legs each raised by 0.3 points the sweep probability becomes 26.5%. Per $100 of sweep payout that is $0.17 of expected payout [D]. It is a calibration correction, not a reason to choose a leg.
- **Common-factor correlation.** Both starters' strikeout legs and the game total share the umpire. The induced correlation between two 92% legs is about `s₁·s₂ / (0.27 × 0.27)` = 0.003 × 0.003 / 0.073 = 0.0001 [D]. No new same-game cap is needed for the umpire; the existing same-game and same-player caps stand.
- **Priority.** Leg ranking stays on hit probability. A leg whose ask moved because the market priced the umpire is not better or worse for that reason.

---

## 12. Tickets

| ID | Priority | Owner | Task | Done when |
|---|---|---|---|---|
| U1 | P0 | Freebuff (Python) | Export `fbq529_work/games_2023..2026.parquet` (`game_pk`, `official_date`, `hp_ump_id`, `hp_ump`) to JSONL beside the parquet, and re-pull 2018–2026 schedules with all four officials into `ump_assign` | A `jq`-readable umpire key exists for every regular-season game; 0 nulls after 2018 |
| U2 | P0 | Freebuff + ops | Restore pitch-level Statcast 2018–2026 from the Drive archive; build `takes` with the four location columns the aggregator dropped (CLA-070 A7) | Row counts match `MANIFEST.md`; 2025-07-04 gives 2,267 takes and 723 called strikes |
| U3 | P0 | Freebuff | Rotation-rule hit rate from `ump_assign`: within series, series openers (crew carry-over), doubleheaders, by season | `q` per tier with counts; this is CLA-014 M14-05 |
| U4 | P0 | OpenCode + owner | Forward capture from the first spring game: officials every 15 minutes from T−4h with `received_ts`; challenge events for original calls (CLA-014 M14-27) | First-seen distribution reported after 7 game days; original call recovered on a hand-checked game |
| U5 | P1 | Freebuff | Run `CLA-095_scripts/cla095_ump_join_proto.py` on 2022–2026; compare its 2025-07-04 rows with `join_20250704.jsonl`; estimate `k` and decay for `ump_csae_g`; gates P1 and P2 | P1 correlations and G1 slope reported with date-clustered errors |
| U6 | P1 | Freebuff | Gate P3 on 2023–2026: strikeout and walk residual slopes, pre-2026 and 2026 separately; `ρ_final` | Table with slopes, errors, n |
| U7 | P2 | Bet Placer (shadow only) | Emit `ump_shadow_v1` rows for every MLB candidate game from Opening Day; grade nightly | Coverage ≥ 98%; P4 table produced weekly |
| U8 | P2 | Strategy Lab | Amend the queued FBQ-822 so its verdict rests on the mechanism chain (P1–P3) and reports leg-level Brier only as a no-harm check | Brief updated before it runs |

| U9 | P1 | Freebuff | Refit the §4.5 count tables on full seasons: count-class offsets δ_c and ΔK, ΔBB per flipped call by count, 2023–2026, each season scored with the season before | Table by season with date-clustered errors; the +0.21 and −0.20 either confirmed or replaced |
| U10 | P2 | Strategy Lab | Before any reuse of the FBQ-833 `ump_zone_expansion_index`: trace why its 2023–2025 mean is −0.016 and why 74% of 2026 legs exceed the prior 60th percentile; re-run the wide and narrow cells on within-season ranks; add an ablation of the umpire terms alone, scored against the base model and not against the base rate | Balanced cells (35–45% each) and a base-model ablation reported |

U1 alone would have allowed a reduced-form check of total runs against the close by plate umpire on three seasons in this runner, although not the pitch-level metrics.

---

## 13. Limitations

- **No backtest of the umpire term specified here.** One day of joined data exists in readable form. Every effect size in §6.1 to §6.3 is a published response applied to measured distributions, not an estimate from our outcomes. The one walk-forward umpire test on disk (FBQ-833, §6.5) used a cruder, badly centred index, covers one season of high rungs only, and cannot detect an effect of the expected size.
- **The count tables are one day, scored on itself.** The count-state strikeout and walk rates in §4.5 come from 1,160 plate appearances and are applied to the same day's takes. Rare counts (3-0: 51 plate appearances) are noisy. The count-class zone effect was one of four classes tested. Ticket U9 refits both on full seasons.
- **The second pass re-used the first pass's extracts.** The recomputation in Appendix C started from the saved take and join files, so an error in building those files (for example in the edge geometry) would not have been caught. The row counts (2,267 takes, 723 called strikes) do match CLA-070's independent count from the raw sample.
- **The Python prototype has never been executed.** It is a specification in code. The `jq` programs are the tested path and cover one day.
- **Proxy geometry.** The prototype's zone is taller than the challenge-system zone and measured at the front of the plate. The per-edge 50% points (top +1.17 inches, inside +0.74) show the bias. League-relative metrics are unaffected in expectation, but the public "close" definition would select more pitches (20.7 close true balls per game against 13.6 here).
- **One-day curve.** The logistic curve is fitted on 1,385 takes and is asymmetric in ways a logistic cannot follow.
- **Response coefficients are old.** 0.20 strikeouts and 0.135 runs per called strike come from framing studies on pre-2019 data (`FACTORS_MLB_EFFECTS.md:649-653`) and may not hold under challenges.
- **Net zone size has no public stability figure.** Its `k` and decay are borrowed from SELL.
- **Unverified.** Assignment posting times; crew carry-over between series; Umpire Scorecards' data access; the Stats API layout for challenge events and batter height; the game-level strikeout residual SD of 4.3 used in §6.3. Web access is withheld in this runner, so none of these could be checked against a live source.
- **The public spread is career-level.** It includes pre-2026 seasons; the 2026 true-talent spread of SELL is 28% lower than 2023's, so §6's one-SD figures are, if anything, high.

---

## Appendix A. Files written

| Path | Content |
|---|---|
| `research/claude_architect/reports/cla-095_mlb_umpire_skill_bum_and_called_strike_tendency_integration.md` | This report |
| `research/claude_architect/reports/CLA-095_scripts/README.md` | File guide, geometry, the exact `jq` programs, traps |
| `.../CLA-095_scripts/um_leaderboard.jsonl` | 88 public career rows |
| `.../CLA-095_scripts/ump_games_20250704.jsonl` | 15 games with all four umpires |
| `.../CLA-095_scripts/takes_20250704.jsonl`, `takes_scored_logo_20250704.jsonl` | 2,267 takes with edge distance; the same with league probabilities |
| `.../CLA-095_scripts/game_outcomes_20250704.jsonl` | Strikeouts, walks, starter lines per game |
| `.../CLA-095_scripts/join_20250704.jsonl` | The prototype join (§4.3) |
| `.../CLA-095_scripts/cla095_ump_join_proto.py` | Unrun Python port: geometry, binned curve with count-class offsets, trailing league re-centring, per-game metrics, as-of shrunk priors, plate-umpire tiers, adjustments, gate regressions |
| `.../CLA-095_scripts/count_state_20250704.jsonl` | Plate appearances, strikeouts and walks by count passed through (12 counts plus a total row) |
| `.../CLA-095_scripts/take_counts_20250704.jsonl` | Takes, close takes, close true balls and Σ p(1 − p) by count |

## Appendix B. Source lines for the key published numbers

| Number | Source |
|---|---|
| Half-split and year-to-year correlations (§5.1) | `research/discovery/reddit_alpha/raw/um_metric-stability-r-values.md`, stability breakdown table |
| Quarter correlations 0.417, 0.377, 0.274; winter 0.550 → 0.447; 2026 split 0.608, 0.393, 0.336; spread 4.71 → 3.40 | Same file, findings 1, 4 and 5 |
| Ball radius 1.45 in, zone 27.0%–53.5% of height, close threshold 90%, 300 close calls to qualify, curve values by distance | `.../raw/um_methodology.md`, geometry and difficulty-curve sections |
| 12,130 games, 250,877 close true balls, 440 umpire-seasons | Both files |
| 0.135 runs per called strike; strikeout response to framing | `research/library/FACTORS_MLB_EFFECTS.md:649-653`; CLA-031 §5.5 item 6 |
| Challenge system from 2026 | `research/library/FACTORS_MLB.md:7` |
| FBQ-529 verdict | `research/freebuff_runs/fbq529_mlb_custom_whiff_tunneling_umpire_zone_k_alt_ladder.md` §6–7 |
| FBQ-529 season table (§6.5) | `...fbq529_mlb_custom_whiff_tunneling_umpire_zone_k_alt_ladder.json`, `historical_season_wf` |
| FBQ-833 cells, rung table and sweep (§6.4, §6.5) | `research/freebuff_runs/fbq833_rt_mlb2027_pitcher_k_batter_power_right_tail_ceiling_yes_data_gate.json`, `k_market.candidate_cells`, `.placebo`, `.by_k_line`, `.rung_families`, `k_sweep`; index definition and sweep baseline in the `.py` beside it, lines 864–877 and 1387–1420 |

## Appendix C. Second-pass verification log

Each line was recomputed from the saved extracts or the source files with a program written for the check (programs in `CLA-095_scripts/README.md`, section "Second pass").

| Item | First-pass value | Recomputed | Result |
|---|---|---|---|
| Takes and called strikes on the sample day | 2,267; 723 | 2,267; 723 | Match |
| Correlation of rebuilt CALL, SELL, BUM Raw with the public table | 0.77; 0.43; 0.53 | 0.767; 0.425; 0.526 | Match |
| Single-game SD of CALL, SELL, CSAE | 2.73; 1.59; 3.03 | 2.728; 1.592; 3.034 | Match |
| Binomial noise SD of CALL, SELL, CSAE | 2.68; 1.49; 2.68 | 2.683; 1.493; 2.683 | Match |
| Per game: takes, close takes, close true balls, K, BB, PA, runs, close | 151.1; 32.3; 13.6; 16.9; 6.0; 77.3; 9.73; 8.79 | same to the digit shown | Match |
| Public table, 72 umpires with 100+ games: SD CALL, SD SELL, correlation, slope | 0.90; 0.69; −0.77; −0.59 | 0.900; 0.689; −0.774; −0.592 | Match |
| Public table, all 88: correlation | −0.77 (summary item 5) | −0.778 | **Corrected** to −0.78 for 88 and −0.77 for the 72 |
| Tail totals: hit rate and density at offsets 4.5 to 7.5 | 84.3/88.3/91.4/93.7%; 0.048/0.036/0.027/0.021 | same | Match |
| Tail-total walk-forward classes R05 to R09: n, hit, predicted, Brier | §6.4 table | same to the digit shown | Match |
| Shrinkage routes, decay, effective sample 15.7, shrunk SD 0.56 | §5.2, §5.3 | re-derived by hand | Match |
| Leg sample sizes and mechanism t-values | §6.3 | re-derived by hand | Match within rounding (K 2+ at 2%: 75,700 to 77,300 depending on rounding of `s`) |
| Published stability figures and the 0.135 runs constant | §5.1, §5.3, §6.2 | found at the cited lines | Match |
| 2026 rung hit rates (specialist, 4,938 starts) | 90.6%, 80.0% at 2+, 3+ | FBQ-529 on 4,801 starts: 90.7%, 80.1% | Consistent across two builds |
| Python prototype | never executed | read line by line; still never executed | **Changed:** starter share is now an argument (was fixed at 0.31 against the report's 0.30); tier names in the docstring aligned with §7.3; count-class offsets and league re-centring added |

Not re-checked: the strikeout calibration tables from the specialist's bucket files in §6.4, the FBQ-529 quote-age figure, and anything marked [U].
