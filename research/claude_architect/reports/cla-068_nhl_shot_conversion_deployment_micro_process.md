# CLA-068: NHL shot-conversion and deployment micro-process backtest (catalog NHL-01 to NHL-10)

**Worker:** Claude Architect (Worker 8). **Date:** 2026-12-26. **Type:** research and specification, with a small offline backtest that was actually run.

## 0. Verdict

Two of the ten catalog items improve shots-on-goal (SOG) forecasts in a chronological walk-forward test. None improves protected-floor hit rates, and none of the deployment items (PP1 share, penalty drawing, referee, zone starts, empty net) helps SOG or points.

| Catalog item | What was tested | Result against rolling-rate baseline | Result as an adjustment to the production v3 model | Decision |
|---|---|---|---|---|
| NHL-01 attempts × conversion | Separate shrinkage for attempts, blocked rate, missed rate | Better: deviance −54.9 ± 12.4 (×10⁻⁴), better on 30 of 43 dates | Count log loss −20.4 ± 6.6; More/Less picks unchanged (−0.42 ± 0.46 pp) | **Shadow** as a blend component |
| NHL-02 opponent blocking | Opponent block rate scales the player's blocked rate | Better on top of NHL-01: −31.1 ± 7.5, negative in all four cells | Not incremental: −4.0 ± 3.7 | Keep inside the decomposition model only |
| NHL-03 arena effect | Shrunk home-versus-road SOG share of attempts | No effect: −3.7 ± 6.9 (tune +8.1 ± 5.9) | −2.0 ± 3.3 | **Reject** on this sample; retest on restored seasons |
| NHL-04 PP1 share | PP shot share × expected PP time | No effect: +4.3 ± 4.1 (points +2.8 ± 4.3) | Worse: +4.5 ± 2.2 | **Reject**; true in-season PP ice time not buildable locally |
| NHL-05 projected PP1 changes | — | Not testable: no snapshot history exists | — | Needs scraper first |
| NHL-06 penalty drawing | Opponent short-handed time index | Folded into NHL-04 exposure term; weak validity (§4.2) | Same | **Reject** |
| NHL-07 penalty value (paid feed) | — | Not testable: one snapshot dated 2026-12-26 | — | Forward only |
| NHL-08 referee rate | As-of crew PP-opportunity index | −3.3 ± 2.5 on 5,148 rows with a crew | — | **Reject**; effect is bounded near 0.5% of the SOG mean (§4.2) |
| NHL-09 offensive-zone starts | Prior-season zone-start share | Worse: +46.9 ± 16.9 at a quarter-power | Worse: +31.7 ± 9.0; 90% floors over-confident | **Reject**. NHL Edge zone time: no local data, no result |
| NHL-10 empty-net share | 6-on-5 attempt share × opponent lead-late index | Worse: +5.7 ± 2.1 | Worse: +2.4 ± 1.1 | **Reject** |

All differences are mean per-player-game differences in Poisson deviance or log loss, ×10⁻⁴, with date-clustered standard errors. Negative is better.

The most useful finding is about the ensemble. A 50/50 blend of the production SOG distribution with the decomposition model beat production alone on the 36-slate test window:

| Metric (SOG, test window) | Production v3 | 50/50 blend | Difference |
|---|---|---|---|
| Count log loss | 1.53610 | 1.53192 | −41.8 ± 10.9 (×10⁻⁴) |
| Main-line Brier | 0.24395 | 0.24193 | −20.2 ± 5.5 (×10⁻⁴) |
| More/Less pick accuracy | 56.84% | 58.01% | +1.17 ± 0.51 pp |
| Picks at 60%+ confidence | 63.8% (541 legs) | 67.5% (717 legs) | — |
| 90%+ YES floors hit rate | 92.71% (782) | 93.35% (722) | within noise |
| 90%+ ceiling legs hit rate | 93.41%, 265 misses | 93.68%, 254 misses | within noise |

Three cautions apply to that table:

- **The pick gain is an ensemble effect.** Blending production with a plain rolling-rate model gives the same pick gain (+1.09 ± 0.61 pp). The decomposition adds log loss and Brier on top (−21.4 ± 3.6 and −5.1 ± 2.0) but no extra pick accuracy (+0.07 ± 0.43 pp).
- **The pick gain did not replicate in the earlier 13-slate window** (−0.08 ± 1.59 pp); the log-loss gain did.
- **No market price is in these tests.** On the 135 real graded Dabble legs that have a recorded price, Dabble's no-vig price had a better Brier score than every model in three of four leg groups (§8).

**Recommendation:** shadow the blend for SOG only, score it forward against Dabble and Kalshi prices, and promote nothing until it passes the gates in §12. Do not build the PP, referee, zone-start or empty-net terms.

A separate production issue surfaced: v3 points under-predicts multi-point games (14.0% observed against 13.0% predicted; 31.5% against 28.2% in the top decile), and its "under 1.5 points" ceiling legs at 90%+ hit 92.9%. That is a calibration fix worth its own small job (§10, Job C).

## 1. What was and was not available

| Source | Status | Use here |
|---|---|---|
| NHL play-by-play 2026-27, `research/nhl/cos050_cos051_2026-12-22/phys/pbp/` | 600 games, 2026-09-29 to 2026-12-22, JSON | Main backtest table |
| MoneyPuck skaters 2025-26, `ext007_work/cache/moneypuck_skaters_2025.csv` | Full prior season | Pre-season priors (known before the first 2026-27 game) |
| MoneyPuck skaters 2026-27 | In-season snapshot of 2026-12-24 | One descriptive check only (§4.3); never a feature |
| Production predictions, `data/predictions/nhl_2026-*.json` | 50 slates, v3 SOG and points pmfs keyed by NHL player and game id | The real baseline for 49 slates |
| Referee table, `research/context/ref_history/nhl_games_refs_asof.csv` | 419 games of 2026-27 with an as-of crew index | NHL-08 |
| Graded Dabble legs, `CLA-055_scripts/legs_graded.jsonl` | 199 unique NHL SOG and points legs, 12 dates; 135 with a recorded Dabble price | Real-leg check |
| Evolving-Hockey paid feed | One snapshot, 2026-12-26 | **Not used**: it cannot backtest earlier games |
| NHL shift charts | **Not on disk.** `data/raw/nhl_shifts/` holds only an archive note (offloaded 2026-11-22); the HTML shift folder cited in CLA-030 is absent | Player ice time by strength could not be built |
| NHL Edge zone time | **Not on disk** anywhere under `research/` or `data/` | No result |
| DailyFaceoff PP1 projections | Never captured | No result |
| Parquet files (`data_dig/clean/nhl_pbp_…parquet`) | Present but unreadable: Python and DuckDB were refused in this runner | Not used |

Everything was computed with inline `jq`. Programs, extracts and result files are in `research/claude_architect/reports/CLA-068_scripts/` (see its `README.md`).

Because shift charts are missing, three catalog items were tested through proxies, and that limits what the rejections mean:

- **NHL-04:** prior-season 5-on-4 ice time and in-season PP shot share stand in for in-season PP1 ice-time share.
- **NHL-09:** prior-season zone-start share stands in for in-season zone starts.
- **NHL-10:** a player's 6-on-5 attempt share stands in for pulled-goalie ice time.

## 2. Relation to CLA-030 and CLA-049

- CLA-030 specified rink bias, score effects, empty-net and PP1 pair models but computed nothing. This report supplies the first measured numbers for the player-level arena, blocking and empty-net terms on 2026-27 data. Its P0 rink "kill test" is answered for this sample: no effect detected (§5.2). The multi-season version still needs the archived play-by-play.
- CLA-049 covers the Evolving-Hockey feed and found that special-teams roles cannot be read from it. Nothing here uses that feed.
- No report named CLA-060 exists in the reports folder.
- Prior repo studies (summarised in CLA-030 §2) found that ice time, Corsi, PP1, penalty and pace features add nothing over the market. The deployment results here agree.

## 3. Method

### 3.1 Extraction (`01_extract_games.jq`)

From each play-by-play file, for the 36 dressed skaters (`rosterSpots`, goalies removed, shootout plays removed):

- SOG = `shot-on-goal` + `goal`; missed = `missed-shot`; blocked = `blocked-shot`, credited to `shootingPlayerId` and to the shooter's roster team (the event owner is unreliable, as the catalog warns).
- Strength state of each attempt from `situationCode` (away goalie, away skaters, home skaters, home goalie): power play (both goalies in, own skaters > opponent skaters), empty net against, own goalie pulled, other.
- Points from goal events; penalties drawn and taken.
- Team power-play seconds and pulled-goalie seconds by holding each event's `situationCode` forward to the next event. This is approximate to the next event, as CLA-030 §4.2 notes.

Integrity checks on the extract:

| Check | Value |
|---|---|
| Games, dates, skater-games | 600, 83, 21,600 |
| SOG / missed / blocked | 32,943 / 17,100 / 17,946 |
| Share of attempts: SOG / blocked / missed | 48.45% / 26.40% / 25.15% |
| MoneyPuck 2025-26 shares | 47.77% / 26.71% / 25.52% |
| MoneyPuck identity SOG + missed + blocked = attempts | Exact (152,884) |
| Team power-play seconds per team-game | 310 |
| Pulled-goalie seconds per game | 61 |
| 6-on-5 attempts as a share of all attempts | 2.74% |
| Empty-net SOG as a share of all SOG | 0.65% |

The two sources agree on definitions closely enough to use MoneyPuck 2025-26 as the pre-season prior.

### 3.2 Point-in-time rule (`02_build_features.jq`)

Games are processed in date order. Every cumulative player, team, opponent, arena and league quantity for a game on date *d* uses only games on dates strictly before *d*; same-day games never feed each other. Pre-season priors come from the completed 2025-26 season. The referee index is the repo's existing as-of column.

### 3.3 Feature formulas (`03_predict_variants.jq`)

Notation for player *i* before game *g*: *n* games dressed this season; *S*, *M*, *B* cumulative SOG, missed and blocked attempts; *A = S + M + B*. Subscript 0 is the 2025-26 MoneyPuck total. Position priors (2025-26, forwards / defence): SOG per game 1.685 / 1.273; attempts per game 3.301 / 3.113; blocked rate 0.2205 / 0.365; missed rate 0.2690 / 0.2261; points per game 0.518 / 0.3466.

| Term | Formula |
|---|---|
| Pre-season rates | `r0 = (S0 + 20·pos_sog)/(GP0 + 20)`; same form for attempts `a0` and points `q0`. `b0 = (B0 + 150·pos_b)/(A0 + 150)`; `m0 = (M0 + 300·pos_m)/(A0 + 300)` |
| **Baseline B0** | `λ0 = (15·r0 + S)/(15 + n)` |
| **NHL-01** | `Â = (15·a0 + A)/(15 + n)`; `b̂ = (150·b0 + B)/(150 + A)`; `m̂ = (300·m0 + M)/(300 + A)`; `λ1 = Â·(1 − b̂ − m̂)` |
| **NHL-02** | `rb = [(opp_blocks + 600·b_lg)/(opp_attempts_faced + 600)] / b_lg`; `λ2 = Â·(1 − b̂·rb − m̂)` |
| **NHL-03** | `rk = [(S_home + 1500·c_lg)/(A_home + 1500)] / [(S_road + 1500·c_lg)/(A_road + 1500)]`, both teams' totals in the home club's home and road games; `λ3 = λ1·rk` |
| **NHL-04 / NHL-06** | `f = (PP_SOG + 20·f0)/(S + 20)`, `f0 = min(0.45, 0.137·(PPTOI0/TOI0)/0.0757)`; `R = [(opp_PK_sec + 10·pp_lg)/(opp_n + 10)] / pp_lg`; `λ4 = λ1·(1 + f·(R − 1))` |
| **NHL-08** | `rf = 1 + crew_pp_opp/5.94`; `λ8 = λ1·(1 + f·(R·rf − 1))` |
| **NHL-09** | `oz = [(OZ0 + 50)/(OZ0 + DZ0 + 100)]/0.5`; `λ9 = λ1·oz^0.25` (also 0.5) |
| **NHL-10** | `e = (attempts_6v5 + 40·0.0274)/(A + 40)`; `Q = [(opp_enf_sec + 10·30.5)/(opp_n + 10)]/30.5`, where `opp_enf_sec` is time the opponent's opponents had their goalie pulled; `λ10 = λ1·(1 + e·(Q − 1))` |
| Points baseline | `λp = (20·q0 + PTS)/(20 + n)`; PP term uses PP share of points in place of `f` |

`b_lg`, `c_lg` and `pp_lg` are as-of league rates. Every elasticity was fixed at 1 before scoring (half-power variants are reported as sensitivity). Shrinkage weights were set a priori, not optimised.

Two normalising constants in the NHL-10 term (30.5 seconds and 0.0274) came from the full sample. They only rescale a term that was rejected.

### 3.4 Distributions, windows and legs

- **Windows.** Tune: 2026-10-15 to 2026-11-07 (24 dates). Test: 2026-11-08 to 2026-12-22 (43 dates, 11,664 skater-games). The tune window chose only the negative-binomial size.
- **SOG distribution.** Negative binomial, size 15. On the tune window size 15 had the lowest log loss (1.53401 against Poisson 1.53618); the test window agreed (1.53429 against 1.53627).
- **Points distribution.** Poisson (best on both windows).
- **Track A** compares variants against B0 on all 600 games. **Track B** compares against the production v3 pmf on the 49 slates where it exists (12,861 joined skater-games, no date mismatches, `features_asof` before the game date on every row).
- **Tilt.** A feature is applied to a production pmf as `p'(x) ∝ p(x)·F^x`, with `F` the feature's multiplier on the mean (for example `λ2/λ1`).
- **Main-line More/Less leg.** For players with baseline mean ≥ 1.5 SOG, the line is the half-integer where the baseline probability is closest to 50%. The line is synthetic: historical Dabble boards on disk cover only 2026-11-10 to 2026-11-14.
- **Protected floors.** YES floor: the highest rung with P(SOG ≥ k) ≥ 0.90. Ceiling leg: the tightest rung with P(SOG < k) ≥ 0.90. A blow-up is a ceiling miss. A miss "by 2 or more" means the count landed at least two above the highest winning value.
- **Standard errors** cluster by date (formula in the scripts README).

## 4. Do the features predict their own targets?

Test window, terciles of each as-of feature; "ratio" columns are realised totals over predicted totals.

### 4.1 Conversion terms: yes

| Feature (tercile means) | Realised outcome by tercile |
|---|---|
| Shrunk blocked rate 0.193 / 0.231 / 0.349 | Blocked share 0.193 / 0.222 / 0.335 |
| Shrunk missed rate 0.223 / 0.260 / 0.284 | Missed share 0.218 / 0.258 / 0.284 |
| Shrunk conversion 0.424 / 0.500 / 0.536 | SOG share 0.448 / 0.510 / 0.532 |
| Opponent block index 0.941 / 1.005 / 1.053 | Blocked share 0.241 / 0.257 / 0.261 |
| Opponent block index (same terciles) | SOG ÷ NHL-01 mean: 1.111 / 1.042 / 0.994 |

Blocked and missed rates are well calibrated after shrinkage. The lowest conversion tercile is still slightly too low (0.424 predicted, 0.448 realised), so heavier shrinkage would help a little (§5.1, variant with weights 400/800).

The last row matters for interpretation. SOG falls 11% across opponent-block terciles, but the blocked share explains only about 4% of that. The index is partly a proxy for general opponent shot suppression, which production already models (`sog_p0_opp_log` in `models/v2/nhl/v3_features.py`). That is why NHL-02 helps a baseline with no opponent term and adds nothing to production.

### 4.2 Deployment and exposure terms: weak or absent

| Feature (tercile means) | Realised outcome by tercile |
|---|---|
| Opponent short-handed index 0.913 / 0.999 / 1.088 | Team PP seconds 278 / 302 / 300 (216 team-games each) |
| Referee crew multiplier 0.968 / 0.997 / 1.032 | Team PP seconds 285 / 331 / 284 (about 95 each) |
| PP exposure term (low / mid / high) | SOG ratio 1.048 / 1.059 / 1.041 |
| Prior-season zone-start index 0.78 / 1.05 / 1.31 | SOG ratio 1.066 / 1.076 / 1.028 |
| Arena index 0.969 / 1.004 / 1.029 | SOG share 0.492 / 0.489 / 0.504; SOG ratio 1.036 / 1.040 / 1.070 |
| Empty-net term (low / mid / high) | SOG ratio 1.046 / 1.070 / 1.031 |

(Ratios sit above 1 because these rows require at least one attempt in the game.)

- **Penalty exposure** predicts PP time only at the low end.
- **Referee crew** shows no relation to PP time in this window. Even at the repo's three-season estimate (0.16 to 0.24 PP opportunities per standard deviation, on a base of 5.94), the effect is 2.7% to 4.0% of PP time. With 13.7% of SOG coming on the power play, that is about 0.4% to 0.6% of a player's SOG mean per standard deviation [derived]. It cannot move a leg.
- **Arena** shows a hint in the top tercile (+3.3% SOG) that does not reach significance in deviance. One partial season gives each arena at most about 18 home games.
- **Empty net** is small by construction: 6-on-5 attempts are 2.74% of attempts and empty-net SOG are 0.65% of SOG.

### 4.3 PP1 can be identified without shift charts

Descriptive check against the MoneyPuck 2026-27 snapshot (654 skaters with 15 or more games):

- Correlation between PP attempts per game from play-by-play and 5-on-4 seconds per game: **0.92**.
- A team's top five by PP attempts overlap its top five by 5-on-4 ice time by **89.4%** on average (minimum 60%); adding twice the PP points gives 91.9%.

So PP1 membership is recoverable from events. The feature still adds nothing, because the player's own rate already contains his PP role and production already carries `pp_rank` and `pp_team_share`.

## 5. Track A: SOG against the rolling-rate baseline

### 5.1 NHL-01 and NHL-02 (count deviance, ×10⁻⁴ differences)

| Variant | Test, all (11,664) | Tune, all (6,084) | Test, line-eligible (5,267) | Tune, line-eligible (2,797) |
|---|---|---|---|---|
| B0 mean deviance | 1.23802 | 1.23303 | 1.25343 | 1.23979 |
| NHL-01 vs B0 | −54.9 ± 12.4 | −44.1 ± 12.7 | −65.8 ± 15.0 | −79.5 ± 21.5 |
| NHL-01, heavier conversion shrinkage (400/800) vs NHL-01 | −4.7 ± 4.3 | −5.8 ± 4.5 | −13.4 ± 7.6 | −18.9 ± 7.8 |
| NHL-01, lighter shrinkage (60/120) vs NHL-01 | +25.3 ± 6.5 | +25.7 ± 7.2 | +39.3 ± 9.8 | +52.9 ± 12.0 |
| NHL-02 vs NHL-01 | −31.1 ± 7.5 | −12.9 ± 5.9 | −39.1 ± 12.8 | −7.2 ± 11.0 |
| NHL-02 at half power vs NHL-01 | −19.0 ± 3.8 | −9.1 ± 2.9 | −23.4 ± 6.5 | −6.6 ± 5.5 |

Stability on the test window:

- NHL-01 beat B0 on 30 of 43 dates; NHL-02 beat NHL-01 on 28 of 43.
- November / December: NHL-01 −89.7 / −21.4; NHL-02 −20.5 / −41.3.
- Forwards / defence: NHL-01 −60.8 / −43.3; NHL-02 −32.0 / −29.2.
- Under 10, 10 to 24, 25+ games of history: NHL-01 −27.0 / −78.6 / −32.9; NHL-02 −20.2 / −36.7 / −26.7.

The gain comes from shrinking conversion harder than volume: more shrinkage on blocked and missed rates keeps helping, and less shrinkage hurts. With about 25 variants examined, the two survivors (|t| of 4.4 and 4.1) clear a Bonferroni threshold near 3.1.

### 5.2 The other items (difference vs NHL-01, ×10⁻⁴)

| Variant | Test, all | Tune, all | Test, line-eligible |
|---|---|---|---|
| NHL-03 arena, full power | −3.7 ± 6.9 | +8.1 ± 5.9 | +5.5 ± 11.0 |
| NHL-03 arena, half power | −4.8 ± 3.5 | +2.6 ± 2.9 | −1.0 ± 5.5 |
| NHL-03 raw SOG-per-game arena ratio | +13.7 ± 7.5 | +15.2 ± 9.1 | +37.2 ± 13.7 |
| NHL-04/06 PP exposure | +4.3 ± 4.1 | +4.4 ± 5.7 | +7.6 ± 7.8 |
| NHL-08 referee (vs PP exposure, crew rows only) | −3.3 ± 2.5 | −1.1 ± 1.5 | −7.1 ± 5.2 |
| NHL-09 zone starts, quarter power | +46.9 ± 16.9 | +6.7 ± 27.2 | +91.6 ± 25.4 |
| NHL-10 empty net | +5.7 ± 2.1 | +1.1 ± 3.2 | +9.3 ± 4.6 |
| All structural terms together | −25.1 ± 8.5 | +0.7 ± 14.0 | −16.0 ± 18.4 |

Stacking every term is worse than NHL-01 + NHL-02 alone.

### 5.3 Leg accuracy (test window)

| SOG legs | B0 | NHL-01 | NHL-01 + NHL-02 |
|---|---|---|---|
| Count log loss (difference vs B0, ×10⁻⁴) | 1.53679 | −25.0 ± 5.7 | −38.9 ± 6.2 |
| Main-line Brier (difference, ×10⁻⁴) | 0.24380 | −10.4 ± 2.4 | −14.4 ± 3.8 |
| Main-line log loss | 0.68066 | 0.67854 | 0.67772 |
| Pick accuracy (difference vs B0) | 57.07 ± 0.75% | +0.19 ± 0.33 pp | +0.63 ± 0.32 pp |
| More legs: n, hit, mean predicted | 2,452, 56.9%, 55.8% | 2,384, 57.3%, 55.8% | 2,419, 57.6%, 55.8% |
| Less legs: n, hit, mean predicted | 2,815, 57.3%, 55.2% | 2,883, 57.3%, 55.7% | 2,848, 57.8%, 55.9% |
| Picks at 60%+ confidence | 709, 64.2 ± 2.0% | 767, 65.5 ± 1.9% | 845, 64.9 ± 1.8% |
| Legs where the pick flipped vs B0 | — | 378, 51.3 ± 2.3% | 487, 53.4 ± 1.7% |
| Legs moved 3 pp or more: hit rate of the favoured side | — | 599, 59.4 ± 1.9% | 1,094, 57.6 ± 1.5% |
| 90%+ YES floors (all "1+ SOG") | 931, 93.6 ± 0.7% (92.96%) | 913, 93.4 ± 0.8% (92.93%) | 907, 93.6 ± 0.8% (92.96%) |
| 90%+ ceiling legs, 5,267 each | 93.56 ± 0.40% (93.28%) | 93.54% (93.31%) | 93.62 ± 0.37% (93.30%) |
| Ceiling misses / misses by 2 or more | 339 / 128 | 340 / 129 | 336 / 126 |
| Upper tail, 5+ SOG: observed 7.58% | predicted 8.20% | 8.03% | 8.03% |
| Top decile of 5+ SOG risk: observed vs predicted | 20.2% vs 23.8% | 20.2% vs 23.3% | 21.1% vs 23.4% |

Reading:

- On the legs the decomposition moves by 3 pp or more, the baseline rated the favoured side at about 50% and it hit 57% to 59%. The signal is real and the model under-uses it.
- Flipped picks hit 51% to 53%, so pick accuracy barely moves (+0.2 to +0.6 pp).
- **Protected floors and blow-up counts are the same under every variant.** Floors hit 93.4% to 93.6% against 92.9% to 93.0% predicted, and ceiling legs 93.5% to 93.6% against 93.3%. Both are calibrated to slightly conservative.
- Ceiling legs by rung under B0: under 3.5 hit 90.6% (1,199 legs), under 4.5 hit 94.1% (2,672), under 5.5 hit 94.7% (1,029), under 6.5 hit 97.4% (304). The "under 3.5" rung is the thin one.
- The upper tail is over-predicted for the highest-risk shooters, which errs on the safe side for ceiling legs.
- The zone-start variant widened the YES-floor set to 1,184 legs and they hit 92.1% against 93.1% predicted. It manufactures floors that are not there.

## 6. Points

No tested feature helps points, on either track.

| Points variant | Count log loss vs baseline (×10⁻⁴) | 1+ point Brier (×10⁻⁴) | Flipped picks |
|---|---|---|---|
| Track A: PP exposure vs rolling baseline | +1.4 ± 2.1 | +0.7 ± 1.3 | 122, 45.9 ± 5.2% |
| Track A: zone starts | +33.2 ± 10.0 | +7.2 ± 4.6 | 486, 51.2 ± 1.8% |
| Track A: referee vs PP exposure (crew rows) | −1.9 ± 3.4 (deviance) | — | — |
| Track B: PP exposure tilt on production | +1.5 ± 2.4 | +1.9 ± 1.4 | 83, 57.8 ± 7.2% |
| Track B: zone-start tilt on production | +15.4 ± 11.1 | −2.9 ± 6.0 | 403, 54.8 ± 2.4% |
| Track B: rolling baseline alone vs production | +58.7 ± 21.0 | +4.3 ± 8.4 | 735, 51.6 ± 1.9% |
| Track B: 50/50 blend vs production | +1.4 ± 11.0 | −6.5 ± 4.3 | 375, 54.9 ± 2.7% |

Production is clearly better than the simple rolling points model, and blending does not help. Points legs stay on production.

Production points calibration on the test window (5,114 player-games with mean ≥ 0.35):

| Points leg type | n | Hit rate | Mean predicted |
|---|---|---|---|
| More 0.5 (model favours More) | 1,603 | 58.5 ± 1.4% | 57.8% |
| Less 0.5 (model favours Less) | 3,511 | 58.7 ± 0.9% | 61.3% |
| Less 0.5 at 70%+ | 110 | 71.8 ± 3.5% | 70.2% |
| 90%+ ceiling, all rungs | 5,114 | 94.13 ± 0.37% | 94.65% |
| — under 1.5 | 2,241 | 92.9% | — |
| — under 2.5 | 2,741 | 95.1% | — |
| — under 3.5 | 132 | 96.2% | — |
| Upper tail, 2+ points | 5,114 | 14.0% observed | 13.0% |
| Top decile of 2+ risk | 511 | 31.5% observed | 28.2% |

Production under-predicts scoring (46.7% of these players recorded a point against 44.7% predicted), so its Less legs are over-confident by 2.6 pp and its multi-point tail is too thin. Ceiling misses were 300, of which 53 missed by two or more.

## 7. Track B: SOG against the production v3 model

Test window 2026-11-08 to 2026-12-21: 36 slates, 9,592 skater-games, 4,020 line-eligible (lines 1.5: 2,637; 2.5: 1,222; 3.5: 161). Production's mean SOG is 3.0% below realised over the full join (1.482 against 1.529).

### 7.1 Each feature as a tilt on production

| Tilt | Count log loss (×10⁻⁴) | Main-line Brier (×10⁻⁴) | Pick accuracy (pp) | Flipped picks: n, hit | 90%+ YES floors | Ceiling misses |
|---|---|---|---|---|---|---|
| Production | 1.53610 | 0.24395 | 56.84 ± 0.98% | — | 782, 92.71% | 265 |
| NHL-01 | −20.4 ± 6.6 | −2.9 ± 2.7 | −0.42 ± 0.46 | 385, 47.8% | 776, 92.78% | 266 |
| NHL-02 | −4.0 ± 3.7 | −2.3 ± 3.0 | −0.17 ± 0.39 | 265, 48.7% | 808, 92.95% | 263 |
| NHL-01 + NHL-02 | −24.7 ± 7.8 | −5.1 ± 4.6 | −0.32 ± 0.56 | 473, 48.6% | 808, 92.82% | 265 |
| NHL-03 arena | −2.0 ± 3.3 | +0.2 ± 2.2 | +0.17 ± 0.37 | 253, 51.4% | 787, 93.27% | 264 |
| NHL-04/06 PP exposure | +4.5 ± 2.2 | +3.7 ± 1.8 | +0.02 ± 0.27 | 161, 50.3% | 791, 92.92% | 267 |
| NHL-09 zone starts | +31.7 ± 9.0 | +14.0 ± 7.0 | −1.00 ± 0.56 | 546, 46.3% | 1,063, 92.00% | 243 |
| NHL-10 empty net | +2.4 ± 1.1 | +2.5 ± 1.2 | −0.12 ± 0.25 | 79, 46.8% | 785, 92.74% | 272 |

The NHL-01 tilt improves the whole distribution but not the main-line decision: its flipped picks lose slightly more than they win.

### 7.2 Blends

| Model | Count log loss vs production (×10⁻⁴) | Main-line Brier (×10⁻⁴) | Pick accuracy vs production (pp) | Picks at 60%+ |
|---|---|---|---|---|
| Rolling baseline alone | +33.9 ± 20.4 | −13.3 ± 10.3 | +0.37 ± 0.71 | 1,092, 64.2% |
| Decomposition (NHL-01 + 02) alone | −4.9 ± 20.5 | −22.8 ± 10.4 | +1.29 ± 0.74 | 1,134, 63.7% |
| 50/50 production + rolling baseline | −20.4 ± 11.2 | −15.0 ± 5.4 | +1.09 ± 0.61 | 729, 66.1% |
| 50/50 production + NHL-01 | −35.6 ± 11.1 | −17.8 ± 5.5 | +0.65 ± 0.56 | 720, 66.7% |
| **50/50 production + NHL-01 + 02** | **−41.8 ± 10.9** | **−20.2 ± 5.5** | **+1.17 ± 0.51** | 717, 67.5% |

Against the plain blend, the decomposition blend is better by −21.4 ± 3.6 in log loss and −5.1 ± 2.0 in Brier, with pick accuracy unchanged (+0.07 ± 0.43 pp). Its More legs hit 58.5% (1,982 legs, 56.0% predicted) and its Less legs 57.6% (2,038 legs, 56.0% predicted).

Earlier window (2026-10-21 to 2026-11-07, 13 slates, 1,245 eligible): the decomposition blend's log loss beat production by −119.9 ± 58.1 and the plain blend by −16.0 ± 5.4; pick accuracy was flat (−0.08 ± 1.59 pp). The blend weight of 0.5 was fixed in advance and not tuned.

### 7.3 Calibration of 90%+ legs (test window, eligible players, rungs 1+ to 8+)

| Band | Production: n, hit ± SE (predicted) | Blend: n, hit ± SE (predicted) |
|---|---|---|
| YES 90–92.5% | 395, 90.6 ± 1.2% (91.1%) | 347, 91.9 ± 1.4% (91.2%) |
| YES 92.5–95% | 248, 94.4 ± 1.4% (93.6%) | 251, 94.0 ± 1.5% (93.8%) |
| YES 95–97.5% | 139, 95.7 ± 2.2% (95.9%) | 124, 96.0 ± 1.9% (95.9%) |
| Ceiling 90–92.5% | 1,562, 90.4 ± 0.7% (91.3%) | 1,424, 91.9 ± 0.5% (91.3%) |
| Ceiling 92.5–95% | 1,479, 94.7 ± 0.6% (93.9%) | 1,587, 94.1 ± 0.5% (93.8%) |
| Ceiling 95–97.5% | 3,022, 96.4 ± 0.4% (96.4%) | 2,990, 96.5 ± 0.4% (96.4%) |
| Ceiling 97.5–99% | 3,070, 98.3 ± 0.3% (98.4%) | 3,186, 98.4 ± 0.3% (98.4%) |
| Ceiling 99%+ | 6,386, 99.64 ± 0.10% (99.60%) | 6,273, 99.68 ± 0.09% (99.60%) |

Coverage per eligible player-game: 0.19 YES floors and 3.86 ceiling legs under production; 0.18 and 3.85 under the blend. Both models are calibrated at 90%+. The blend is about 1.5 pp better in the 90–92.5% bands, which is roughly one to two standard errors.

**Protected floors do not need these features.** The existing 90%+ legs already hit at their stated rate; the micro-process terms change which mid-probability legs look attractive, not the safety of the floors.

## 8. Real Dabble legs

198 of 199 unique graded NHL SOG and points legs (12 slate dates between 2026-10-28 and 2026-12-11) matched to a player-game. These legs were chosen by the slip builder because production rated them highly, so they carry selection bias.

All matched legs (mean stated probability of the chosen side, then Brier score):

| Group | n (dates) | Hit | Production | Decomposition or rolling | 50/50 blend | Brier: production / decomposition / blend |
|---|---|---|---|---|---|---|
| SOG Less | 95 (10) | 54.7% | 68.3% | 62.1% | 65.2% | 0.2805 / 0.2546 / 0.2647 |
| SOG More | 16 (6) | 56.3% | 58.9% | 55.3% | 57.1% | 0.2433 / 0.2265 / 0.2332 |
| Points Less | 51 (11) | 58.8% | 73.3% | 65.6% | 69.4% | 0.2837 / 0.2704 / 0.2738 |
| Points More | 36 (6) | 66.7% | 58.8% | 61.5% | 60.1% | 0.2204 / 0.2262 / 0.2217 |

Subset with a recorded Dabble price (7 dates, late November onward):

| Group | n | Hit | Dabble no-vig | Production | Decomposition or rolling | Blend | Brier: Dabble / production / decomposition / blend |
|---|---|---|---|---|---|---|---|
| SOG Less | 52 | 55.8% | 57.5% | 62.3% | 60.7% | 61.5% | 0.2442 / 0.2502 / 0.2515 / 0.2500 |
| SOG More | 16 | 56.3% | 60.3% | 58.9% | 55.3% | 57.1% | 0.2459 / 0.2433 / 0.2265 / 0.2332 |
| Points Less | 31 | 58.1% | 66.3% | 72.1% | 67.3% | 69.7% | 0.2474 / 0.2739 / 0.2718 / 0.2711 |
| Points More | 36 | 66.7% | 63.2% | 58.8% | 61.5% | 60.1% | 0.2183 / 0.2204 / 0.2262 / 0.2217 |

- Production was over-confident on the selected SOG Less legs by 13.6 pp across all 95 legs (binomial standard error about 5 pp) and by 6.5 pp on the 52 priced legs. This matches the known model-over-market gap studied in CLA-019.
- The decomposition model was over-confident by 7.3 pp on all 95 legs and 4.9 pp on the priced legs. Part of that improvement is mechanical: a second model that did not do the selecting regresses toward the truth.
- On the priced subset, Dabble's no-vig price had the best Brier score in three of four groups; the exception is SOG More, which has 16 legs. Nothing here shows an edge over the Dabble price.
- The practical use is as a veto: a Less leg that production rates 68% and the decomposition model rates far lower is a candidate to swap out. That rule is untested and belongs in the forward job (§10, Job A).

Line mix of the real legs: SOG 1.5 (32), 2.5 (70), 3.5 (9); points 0.5 (56), 1.5 (31).

## 9. Proposed shadow output

One JSON-lines file per slate, written before the decision time, never read by any live path: `research/shadow/nhl_shot_decomp/nhl_shot_decomp_<YYYY-MM-DD>.jsonl`.

| Field | Type | Meaning |
|---|---|---|
| `slate_date`, `game_id`, `athlete_id`, `team`, `opp`, `is_home` | str / int | Keys, matching `data/predictions/nhl_<date>.json` (`event_id`, `athlete_id`) |
| `features_asof` | date | Last game date included; must be before `slate_date` |
| `built_at_utc` | timestamp | Must be before the game's start |
| `gp_season`, `att_cum`, `sog_cum`, `miss_cum`, `blk_cum` | int | In-season cumulative inputs |
| `att_hat`, `blk_rate_hat`, `miss_rate_hat` | float | NHL-01 terms (§3.3) |
| `opp_block_idx` | float | NHL-02 `rb` |
| `lam_b0`, `lam_decomp` | float | Rolling-rate mean and NHL-01 + 02 mean |
| `pmf_decomp` | float[13] | NB(size 15) pmf at `lam_decomp` |
| `pmf_v3` | float[13] | Copy of the served production pmf |
| `pmf_blend` | float[13] | `0.5·pmf_v3 + 0.5·pmf_decomp` |
| `p_ge` | object | `{"1": …, "2": …, … "6": …}` from `pmf_blend` |
| `delta_p_main` | float | Blend minus v3 probability at the main line |
| `disagree_flag` | bool | `abs(delta_p_main) ≥ 0.05` |
| `diag` | object | Logged only, never applied: `arena_idx`, `pp_shot_share`, `opp_pk_idx`, `crew_idx`, `oz_start_prior`, `en_share`, `pp1_event_rank` |
| `flags` | str[] | `no_prior_season`, `lt10_games`, `team_changed`, `stale_asof` |

Rules: SOG only; points stay on production. If `features_asof` is more than three days old or the player changed teams since his last game, set a flag and omit `pmf_blend`.

## 10. Freebuff backtest jobs

Queue format follows `research/freebuff_runs/queue/queue.json` (latest id seen: FBQ-772). Each brief has the five sections `validate_queue_brief.py` requires.

### Job A (queue now): forward shadow of the SOG blend

```json
{"id": "FBQ-<next>", "priority": 3, "status": "queued", "pillar": "matchup_features", "domain": "nhl_shot_decomposition",
 "title": "NHL SOG attempts x conversion blend: forward shadow vs v3, Dabble no-vig and Kalshi (More/Less, 90% floors, ceilings)",
 "parent_studies": ["CLA-068", "CLA-030", "FBQ-127", "FBQ-207"],
 "prompt_file": "research/freebuff_runs/queue/FBQ-<next>_nhl_sog_decomp_blend_forward.txt",
 "output_report": "research/freebuff_runs/fbq<next>_nhl_sog_decomp_blend_forward.md",
 "output_json": "research/freebuff_runs/fbq<next>_nhl_sog_decomp_blend_forward.json",
 "source": "research/claude_architect/reports/cla-068_nhl_shot_conversion_deployment_micro_process.md", "authored_by": "Claude Architect"}
```

```
# FBQ-<next>: NHL SOG decomposition blend, forward shadow

## Objective / Hypothesis
- H1: pmf_blend = 0.5*v3 + 0.5*NB15(lam_decomp) has lower SOG log loss than v3 (CLA-068 found -41.8 +/- 10.9 e-4 on 36 slates).
- H2: main-line More/Less pick accuracy of the blend exceeds v3 (CLA-068: +1.17 +/- 0.51 pp; not replicated on 13 earlier slates).
- H3: on legs where v3 and the decomposition disagree by >= 0.05, the blend beats the Dabble no-vig price in Brier score.
- H4 (veto): Less legs with v3 >= 0.65 and decomposition <= v3 - 0.08 hit below their v3 probability by >= 5 pp.
- Counter-hypothesis: the gain is generic ensembling and vanishes against market prices. Expected verdict: DEPLOYABLE FIX or NO EDGE.

## Data & Fixed Split
- Shadow files research/shadow/nhl_shot_decomp/nhl_shot_decomp_<date>.jsonl (schema CLA-068 section 9), built before first puck drop.
- Base model data/predictions/nhl_<date>.json. Outcomes from NHL play-by-play (SOG = shot-on-goal + goal, no shootout).
- Prices: Dabble board snapshots and research/forward_tracker/log.jsonl joined to results.jsonl.
- NO FITTING. Constants frozen at CLA-068 section 3.3 (weights 15/150/300, block prior 600, NB size 15, blend 0.5).
- Window 2026-12-27 to 2027-02-28, declared before the first slate. Minimum 30 slates and 3,000 line-eligible player-games.

## Concrete Research Plan
1. Port 01_extract_games.jq, 02_build_features.jq and 03_predict_variants.jq to Python; reproduce pred.jsonl on the 600 local
   games to 1e-9 before the first evaluated slate.
2. Score v3, decomposition, blend, plain-rate blend and market on: count log loss; main-line Brier, log loss, pick accuracy by
   More and Less; 90%+ YES floors and tightest 90%+ ceilings (hit rate, mean predicted, misses, misses by 2+); 5+ SOG tail.
3. Date-clustered bootstrap 95% CIs (1,000 reps) for every paired difference; also cluster by game as a check.
4. Report the blend-vs-plain-rate-blend difference so the decomposition's own contribution is visible.
5. H4: list every vetoed leg with both probabilities, the price and the result.

## Output Artifacts
- research/freebuff_runs/fbq<next>_nhl_sog_decomp_blend_forward.{md,json,py} and _preds.csv (one row per leg and model).
- Append a verified 5-line summary to research/freebuff_runs/MASTER_FINDINGS.md.

## Pass/Fail Gate
- DEPLOYABLE FIX: H1 CI excludes 0, 90%+ floor and ceiling hit rates not below v3 by more than 0.5 pp, calibration within 1 pp per band.
- EDGE: additionally H3 holds with fee-adjusted ROI CI lower bound > 0 on at least 200 priced legs.
- NO EDGE: H1 CI includes 0, or the blend does not beat the plain-rate blend. INCONCLUSIVE: coverage below the minimum.

## Hard Limits
- Shadow only. Never place bets or call order endpoints. Never edit models/, engine/ or data/predictions.
- Never touch master.db, pm.db, snapshots.db or WAL/SHM files. Never print secrets. Local commits only; never git push.
- Protected Picks stay on for every Kalshi parlay; Dabble slips stay at exactly 16 legs; if a safer ceiling rung is capped,
  switch players rather than tightening the rung.
```

### Job B (queue after the Drive restore): multi-season re-test with real shift ice time

- **Blocked by:** restoring `data/raw/nhl_pbp/` and `data/raw/nhl_shifts/` from the Drive archive (2023-24 to 2026-27).
- **Tests:** NHL-01 and NHL-02 on three more seasons; NHL-03 with season decay and the CLA-030 two-part model; NHL-04, NHL-09 and NHL-10 rebuilt from true shift overlap with `situationCode` (player 5-on-4 seconds over team 5-on-4 seconds; zone of the faceoff that starts each shift; seconds with either goalie pulled).
- **Split:** expanding window by season; constants frozen from the first two seasons; 2025-26 and 2026-27 scored once.
- **Gate:** a term is kept only if its paired log-loss difference against NHL-01 + NHL-02 excludes zero in both scored seasons. Otherwise it is closed as NO EDGE and not revisited without new data.
- **Known hazard:** CoS-061 found the `shiftcharts` endpoint empty for 272 of 550 games; use HTML shift reports as primary.

### Job C (small, queue now): production points upper-tail calibration

- **Hypothesis:** v3 `player_points` under-predicts 2+ point games (14.0% against 13.0%; top decile 31.5% against 28.2%) and over-states Less 0.5 by 2.6 pp (§6).
- **Data:** `data/predictions/nhl_2026-*.json` joined to outcomes by `athlete_id` and `event_id`; `CLA-068_scripts/joined.jsonl` is a ready extract.
- **Plan:** reliability by rung (1+, 2+, 3+) and decile; fit a one-parameter mean scale and a one-parameter dispersion on slates before 2026-11-08, score after; report the change in hit rate of 90%+ "under 1.5" ceilings (92.9% now).
- **Gate:** DEPLOYABLE FIX if out-of-sample log loss improves with a date-clustered CI excluding zero and the 90–92.5% ceiling band moves to within 1 pp of its stated rate.

### Job D (capture ticket, not a backtest): NHL Edge zone time and PP1 projections

- Daily snapshot of `https://api-web.nhle.com/v1/edge/skater-zone-time/{playerId}/{season}/2` for rostered skaters and of projected PP1 units, each stamped before puck drop. No test is possible until at least 30 slates exist. The endpoint paths come from the catalog and were not fetched in this session.

## 11. Text-only wiring diffs for OpenCode

Nothing below was applied. Line numbers refer to files as read on 2026-12-26.

**Diff 1: new shadow builder (new files only).**

```
+ research/shadow/nhl_shot_decomp/build_shadow.py
+   extract_game(pbp_json) -> dict          # port of CLA-068_scripts/01_extract_games.jq
+   build_state(games, cutoff_date) -> dict  # port of 02_build_features.jq; uses games with date < cutoff_date only
+   predict(row, state) -> dict              # port of 03_predict_variants.jq; returns lam_b0, lam_decomp and diag terms
+   nb_pmf(lam, size=15, n=13); blend(pmf_v3, pmf_decomp, w=0.5)
+   main(slate_date): read data/predictions/nhl_<date>.json (read-only), write
+       research/shadow/nhl_shot_decomp/nhl_shot_decomp_<date>.jsonl via temp file + os.replace
+ research/shadow/nhl_shot_decomp/test_build_shadow.py
+   golden test: pred.jsonl row for game 2026020417, player 8481542 -> lam_b0 1.8561, lam_decomp (m2) 1.7812
+   leak test: build_state(cutoff=d) must be unchanged when games dated >= d are appended
+   identity test: SOG + missed + blocked == attempts for every player-game
```

**Diff 2: optional sidecar call in the production writer (flag off by default).**

```
  models/v2/nhl/predict_daily.py
@@ line 82, after `path.write_text(json.dumps(output,indent=2))`
+ if os.environ.get('NHL_DECOMP_SHADOW') == '1':
+     try:
+         from research.shadow.nhl_shot_decomp.build_shadow import main as _decomp_shadow
+         _decomp_shadow(day)          # writes the sidecar only; never mutates `output`
+     except Exception as e:           # shadow must never break the served file
+         print(f'NHL decomp shadow skipped: {e}')
```

**Diff 3: play-by-play availability (prerequisite).**

```
  models/nhl_r2/fetch.py
@@ pbp(gid), line 36-39
+ # keep a 2026-27 working copy: if data/raw/nhl_pbp/{gid}.json is absent, fall back to
+ # research/nhl/cos050_cos051_2026-12-22/phys/pbp/{gid}.json before fetching
```

CLA-030 §4.3 already flags that `data/raw/nhl_pbp/` is empty while the parser returns empty frames without raising. The shadow builder must raise if fewer than 95% of completed games have a play-by-play file.

**Diff 4: slip and parlay builders (apply only after promotion; file names not verified in this session).**

```
  <Dabble 16-leg builder>
+ when ranking NHL SOG legs, use p from pmf_blend if the shadow row exists and has no flags; else v3
+ veto rule (only if Job A H4 passes): drop a SOG Less leg when p_v3 >= 0.65 and p_decomp <= p_v3 - 0.08
+ invariant unchanged: exactly 16 legs; a vetoed leg is replaced by the next-ranked leg from a different player
  <Kalshi parlay builder>
+ invariant unchanged: Protected Picks on for every parlay
+ if the safer ceiling rung for a player is capped, pick a different player; never tighten the rung
```

## 12. Promotion and rejection criteria

**Promote the SOG blend from shadow to ranking input only if all hold on the Job A window:**

1. Count log loss better than v3 with a date-clustered 95% CI excluding zero.
2. Main-line Brier better than v3 with CI excluding zero, and not worse than the plain-rate blend.
3. 90%+ YES floors and tightest 90%+ ceilings: hit rate not below v3 by more than 0.5 pp; each calibration band within 1 pp of its stated rate; blow-up count per 1,000 ceiling legs not above v3.
4. On priced legs, Brier not worse than the Dabble no-vig price on the disagreement subset (at least 200 legs).
5. At least 30 slates and 3,000 eligible player-games, with the Python port matching the jq golden rows.

**Reject and close if any holds:**

- Log-loss CI includes zero, or the blend fails to beat the plain-rate blend.
- Any 90%+ band falls more than 1.5 pp below its stated rate.
- The Less-leg veto (H4) removes legs that hit at or above their v3 probability.

**Already rejected on this evidence; reopen only with new data (Job B):** arena effect, PP exposure, penalty drawing, referee rate, prior-season zone starts, empty-net share. **Not evaluated:** NHL-05, NHL-07 and NHL Edge zone time.

## 13. Limits of this report

- **No prices in the large-sample tests.** They measure accuracy, not edge. The only market comparison is 135 selected, priced legs on 7 dates.
- **Synthetic main line.** The More/Less line is set where the baseline is closest to 50%, not where Dabble set it.
- **One partial season, 43 test dates.** Date clustering does not capture a player's dependence across dates.
- **Proxies for deployment.** Without shift charts, PP1 ice time, zone starts and pulled-goalie ice time were approximated; Job B is the real test.
- **Track A's baseline is a re-implementation**, not production. Track B fixes that for 49 slates.
- **Production timestamps.** 19 of 50 prediction files carry a `generated` stamp after 00:00 UTC of the next day, which is evening Pacific on the slate date and after early puck drops. Their `features_asof` is at least one day before the slate on every joined row, so no outcome leak is evident, but the files are not proof of a pregame write time.
- **Referee table dates.** Late-2026 rows in `nhl_games_refs_asof.csv` carry placeholder dates (2026-12-31); the crew index was joined by game id and its as-of construction was taken from `nhl_ref_tests.py` without re-deriving it.
- **Game dates.** The play-by-play files start on 2026-09-29, while the catalog parquet is named from 2026-10-07; file dates were used as found.
- **Constants.** Shrinkage weights were chosen a priori. The NB size used the tune window, which overlaps the 13-slate early window of Track B.
- **Not read:** the parquet files, any database, and the live models. No production code was changed and nothing was committed.
