# CLA-070: MLB pitch and contact micro-process backtest — CSW, pitch-type chase, pull-air × wind, third-time-through hooks

**Worker:** Claude Architect, Worker 3. **Date:** 2026-12-26, 15:33–16:00 PT. **Type:** research and specification only, for the 2027 MLB season. **Catalog items:** MLB-01 to MLB-06 in `research/discovery/niche_micro_stats_catalog.md`.

## 0. Status: what was run and what was not

The brief asks for a per-feature, chronological walk-forward backtest on pitch-level Statcast. **That backtest could not be run in this session, and this report does not contain one.** Two facts block it:

1. **The pitch-level seasons are not on disk.** Statcast 2018–2026 was archived to Drive and deleted locally. `research/mlb_specialist/data/` holds only empty folders. The only pitch-level file on disk is `research/mlb_specialist/samples/sc.csv`: one date (2025-07-04), 15 games, 4,424 rows.
2. **Python and DuckDB were blocked in this runner.** The per-game aggregate tables that do exist locally (`research/freebuff_runs/fbq529_work/sc_agg/`, `fbq530_work/`) are zstd parquet and could not be read. All computation here was done with `jq` on CSV and JSON files.

What was run instead, all offline and read-only:

- **A. One-day pitch-level measurements** on `sc.csv`: every defect in the existing aggregator was sized, and each of MLB-01 to MLB-06 was computed with its exact formula. One date cannot support a walk-forward test, so these are definitional and order-of-magnitude checks. Where a contrast is reported, its standard error is a leave-one-game-out jackknife over the 15 games.
- **B. A re-score of the MLB specialist's existing walk-forward results** (`research/mlb_specialist/backtests/k_outs_results_raw_{full,v2,v2nolu,v3}.json`): three test seasons (2024, 2025, 2026; 14,836 starts), four nested feature sets. This is a real chronological ablation, but at **bundle** level: the bundles contain the current versions of CSW, chase, velocity trend, umpire and hook tendency, not each feature alone.
- **C. A draft replacement aggregator** and eight Freebuff job specifications that will produce the per-feature ablation once one command restores the archive.

Tags used on every number:

- **[S]** measured here from the one-day sample. Small sample; one date.
- **[W]** computed here from the specialist's walk-forward JSON files (pooled 2024–2026 unless a season is named).
- **[V]** read directly from a repo file. **[D]** arithmetic from stated inputs. **[P]** my prior, not verified; web access is withheld in this runner.

Not done, and not claimed: no date-clustered confidence interval could be computed (row-level predictions are not on disk, and the pitch sample is one date). No Dabble More/Less line was scored (no MLB Dabble lines are on disk). The paid feeds (a single Dec 26 2026 snapshot) were not used. No database, port, live model or production file was touched. Nothing was written outside `research/claude_architect/reports/`.

## 1. Verdict

**None of MLB-01 to MLB-06 is cleared for promotion. Two are worth a full test (MLB-03 pull-air × wind, MLB-04 hook hazard); the rest should be tested cheaply as corrections to features that already exist.**

| ID | Feature | Evidence in this report | Recommendation |
|---|---|---|---|
| MLB-01 | CSW | Already in the model, with a non-standard definition (foul tips counted; +1.07 pp on the day [S]). The bundle that contains it left 90%+ floor hit rate unchanged: 94.56% before, 94.37% after [W] | Fix the definition, split into called-strike and swinging-strike parts, test as a correction. Low expectations |
| MLB-02 | Pitch-type chase × lineup | Not testable now: the aggregates have no pitch type per batter and no count state. On the day, two-strike counts raised chase by 18.3 pp (SE 2.7) and non-fastballs by 9.9 pp (SE 2.6) [S]. A single start's chase is about 83% noise [S] | Test, but only with count-standardised cells and heavy shrinkage |
| MLB-03 | Barrel and pull-air × park × wind | Not testable now: spray coordinates are dropped. On the day, a pulled-air barrel became a home run 67.5% of the time against 28.9% for other barrels (difference 38.6 pp, SE 9.0) [S]. The batter baseline is already calibrated on 90%+ NO legs (home run NO: predicted 93.65%, hit 93.65%, n = 78,213 [W]) | **Highest priority.** The gain to look for is sharper sorting of NO legs, not a calibration fix |
| MLB-04 | Manager third-time-through hook | The team-level version already exists (v3). It improved outs log loss by 0.0011 and did not fix the lock-zone bias: 95%+ "at least 10 outs" legs stayed 0.70 pp over-confident (0.76 before) [W]. 22 of 30 exits on the day came at batters 19–27 [S] | **Second priority.** Build the conditional hazard; the unconditional team rate has been tried |
| MLB-05 | Velocity and spin decline | Between-start velocity trend is already in the bundle. Within-start fade averaged 0.37 mph (SE 0.15), and is undefined for the four early exits [S] | Veto warning only; test the between-start version by pitch type |
| MLB-06 | Umpire borderline called strikes | The existing umpire feature uses all takes. Only 33.9% of takes were borderline; the rest were called the same way 98.5% (inside) or 0.4% (outside) of the time [S] | Rebuild on borderline takes; small expected effect, smaller after the 2026 challenge system |

Five findings behind the table:

1. **The Statcast bundle improved average scores but not lock-leg accuracy.** Adding CSW, whiff, zone, chase, pitch-group mix, velocity trend, leash and umpire × weather to the strikeout model cut log loss in all three seasons (mean −0.0014) [V]. In the 90%+ zone it changed nothing measurable: floor legs ("at least 2" or "at least 3" strikeouts) missed 5.43% of the time before and 5.63% after; ceiling legs ("fewer than 7 to 10") missed 4.23% before and 4.27% after [W]. The brief asks to prioritise leg accuracy; on that measure the current bundle is a null.
2. **The confirmed lineup is worth more than all pitch-level features together**, and it is not a pregame input unless it is time-stamped. It cut strikeout log loss by a further 0.0039 and raised at-the-money accuracy from 64.86% to 65.67% [W]. Lineups in the games table are final values [V, CLA-031 §2.1]. Any test of MLB-02 must use the projected lineup.
3. **Outs lock legs carry a stable bias that hook features have not removed.** Floors rated 95%+ hit 0.3–0.8 pp below prediction in every feature set; ceilings rated 90%+ hit 0.6 pp above prediction, and 1.5 pp above in 2026 [W]. This is the shape a conditional hook model should fix, and the test of MLB-04 is whether it does.
4. **The aggregator's missing-zone defect is real but small; the definitional and structural defects are larger.** Missing zones lower league chase by 0.31 pp [S]. Counting foul tips raises CSW by 1.07 pp, and by 0 to 3.06 pp per starter [S]. The larger problem is what the tables cannot express at all: pitch type per batter, count state, pitch location, batted-ball direction and within-game order.
5. **Both weather sources in the repo are after-the-fact.** `pull_weather_parks.py` uses the Open-Meteo archive endpoint (reanalysis). The features actually used come from the Stats API game weather string, which is the report at game time, and the parser drops the field sector ("In From LF" becomes "in") [V]. MLB-03 needs forecast vintages; CLA-032 specifies them and is not repeated here.

## 2. Data on disk

| Path | Content | Readable here | Used for |
|---|---|---|---|
| `research/mlb_specialist/samples/sc.csv` | Pitch-level Statcast, 2025-07-04, 15 games, 4,424 rows, 119 columns | Yes | Part A |
| `research/mlb_specialist/backtests/k_outs_results_raw_*.json` | Starter strikeout and outs walk-forward, 2024–2026, per-rung Brier, log loss and folded calibration buckets | Yes | Part B |
| `research/mlb_specialist/backtests/batter_results_{v1,proj}.json` | Batter hits, total bases, home runs, hits+runs+RBI walk-forward, decile buckets | Yes | Baseline for MLB-03 |
| `research/mlb_specialist/backtests/kalshi_edge2_raw_*.json` | Same models against Kalshi 2026 mid prices | Yes | Part B, §5.6 |
| `research/freebuff_runs/fbq529_work/sc_agg/{pg,bg,ug}_2023..2026.parquet` | Old-format per-game aggregates (lossy) | No (zstd parquet) | Baseline re-fit only |
| `research/freebuff_runs/fbq530_work/*.parquet` | Batter-game, pitcher-game, team batting aggregates 2023–2025; games panel; closing totals | No | — |
| `research/mlb_specialist/data/**` | Empty folders | — | — |
| Statcast pitch level 2018–2026 | Drive, `master-betting-backups/mlb/`, split into `statcast_<year>_partN.parquet` files of at most 90 MB [V, `PLAN.md` line 95, `split_for_drive.py`] | Not local | Required for every per-feature test |
| Dabble MLB lines | None on disk (board empty in the off-season) | — | More/Less cannot be scored |

**Restoration needed (job J0 in §9).** Minimum: seasons 2021–2026, about 0.77 GB at the measured 130 MB per season [V, `PLAN.md` line 128]. Download the parts, verify sha256 and row counts against `DRIVE_ARCHIVE.csv`, run the new aggregator, delete the parts. If the archive log is missing, `pull_statcast.py` re-pulls a season in 25–40 minutes [V]. This session had a Drive connector available and did not use it: the brief specifies an offline run, and a 1 GB restore is a data operation for Freebuff.

## 3. Audit of `research/mlb_specialist/scripts/agg_statcast.py`

Line numbers refer to the file as read at 15:47 PT on Dec 26 (file dated Dec 15). Sizes are from the one-day sample [S].

| # | Line | Defect | Measured size | Consequence |
|---|---|---|---|---|
| A1 | 17 | `inzone = zone.between(1, 9)`; a missing zone becomes 0 and so "out of zone". Chase denominator is `pitches − inzone` (`starter_features_v2.py` line 27) | 23 of 4,424 rows have no zone. All 23 are automatic balls or strikes (21 and 2); 5 end intentional walks. None is a swing. League chase 611/2,127 = 28.73% becomes 611/2,150 = 28.42% | −0.31 pp on average. Larger for pitchers who issue intentional walks or draw clock violations. Real, small |
| A2 | 36, 42 | `pitches = size` counts those 23 untracked rows as pitches | 0.52% of rows | Deflates every per-pitch rate slightly |
| A3 | 14; `starter_features_v2.py` line 12 | "CSW" is `whiff + called`, and `whiff` includes `foul_tip` and `missed_bunt` | Strict CSW 1,196/4,424 = 27.03%; as built 1,243/4,424 = 28.10%. Per starter the gap is 0 (11 of 30) to +3.06 pp | Not the catalog definition. The offset varies by pitcher, so it adds noise, not a constant |
| A4 | 30, 38 | Pitch types collapse to three groups, and only swings, whiffs and strikeouts are kept per group. No zone counts per group | On the day chase was 22.1% on four-seamers, 23.1% sinkers, 29.9% cutters, 35.3% sliders, 34.7% changeups, 30.9% curves | Pitch-type chase (MLB-02) cannot be built |
| A5 | 8 | `balls`, `strikes` not read | Chase with two strikes 40.7% (299/734); otherwise 22.4% (312/1,393). Difference 18.3 pp, jackknife SE 2.7 | Chase is confounded with getting ahead in the count. The count effect is about twice the pitch-type effect |
| A6 | 41–42 | Batter table is keyed by batter and pitcher hand only. No pitch type, no count | — | Lineup-weighted chase by pitch type cannot be built |
| A7 | 8 | `plate_x`, `plate_z`, `sz_top`, `sz_bot` not read | 769 of 2,267 takes (33.9%) lie within 3 inches of a zone edge | Umpire feature is forced onto all takes (§4.6) |
| A8 | 8 | `hc_x`, `hc_y`, `bb_type`, `launch_angle` not read | 140 of 797 batted balls were pulled air balls; they produced 34 of 48 home runs | Pull-air (MLB-03) cannot be built |
| A9 | 8, 35 | `inning`, `n_thruorder_pitcher`, `outs_when_up`, scores, runners, teams not read. `at_bat_number` and `pitch_number` are read and then aggregated away | — | No hook risk set (MLB-04), no team or manager key, no within-game order |
| A10 | 32 | `ff_velo` averages four-seamers and sinkers together | Not measured (needs several starts) | A change in the mix between the two looks like a velocity change (MLB-05) |
| A11 | 22 | Batted balls need a non-null `launch_speed` | 796 of 797 on the day | Negligible |

Weather, separately:

| # | File | Defect | Consequence |
|---|---|---|---|
| W1 | `scripts/pull_weather_parks.py` | Calls `archive-api.open-meteo.com` (reanalysis), per venue-season | Not a forecast. Leaks the realised weather into a pregame feature |
| W2 | `features/asof_common.py` lines 17–19 | Parses the Stats API string ("3 mph, In From CF", "8 mph, In From LF" [V, `samples/sched.json`]). Keeps "Out"/"In" × speed and a cross-wind flag | The string is the game-time report. The left/centre/right sector is discarded, so wind toward a batter's pull field cannot be formed |
| W3 | `features/asof_common.py` line 20 | Roof state from the realised condition string | A retractable roof's state is not known at decision time |

## 4. One-day pitch-level measurements [S]

Sample: 2025-07-04, 15 regular-season games, 4,424 rows, 4,401 tracked pitches, 1,159 plate-appearance events, 797 batted balls, 30 starters (the first pitcher for each fielding team). Standard errors are leave-one-game-out jackknife over 15 games. They do not cover day-to-day variation.

### 4.1 MLB-01: CSW

| Quantity | Value |
|---|---|
| Called strikes / swinging strikes / blocked swinging strikes / foul tips | 723 / 454 / 19 / 47 |
| CSW, strict (called + swinging + blocked) | 27.03% of rows; 27.18% of tracked pitches |
| CSW as the aggregator builds it (adds foul tips) | 28.10% |
| Spread of starter CSW across 30 starts | SD 4.80 pp |
| Spread expected from binomial sampling alone (mean 88 pitches) | SD 4.79 pp |
| Split-half correlation, odd against even pitches of the same start | 0.36 (95% interval about 0.00 to 0.64) |
| Correlation of a start's CSW with its strikeouts per batter faced | 0.56 |

Reading: within one start, CSW is nearly all sampling noise. The two reliability estimates disagree (variance decomposition says about zero, split-half says about 0.5 for a full start), which is what 30 starts can resolve and no more. CSW earns weight only when pooled over many starts. The shrinkage constant must be estimated on restored data, not set by hand; the existing code uses 600 pitches (career) and 400 (season) [V].

### 4.2 MLB-02: chase by pitch type and count

Chase = swings at pitches in zones 11–14 divided by pitches in zones 11–14.

| Cell | Out-of-zone pitches | Chase |
|---|---:|---:|
| Fastball family (FF, SI, FC), fewer than two strikes | 720 | 17.8% |
| Fastball family, two strikes | 298 | 37.6% |
| Breaking, fewer than two strikes | 447 | 28.9% |
| Breaking, two strikes | 280 | 40.7% |
| Offspeed, fewer than two strikes | 226 | 24.3% |
| Offspeed, two strikes | 156 | 46.8% |
| All | 2,127 | 28.73% |

- Two strikes against fewer: +18.3 pp (SE 2.7). Non-fastball against fastball: +9.9 pp (SE 2.6). Opposite-hand matchups 29.2% (370/1,266) against same-hand 28.0% (241/861).
- **Decomposition across the 30 starters.** For each starter I computed the chase his pitch mix and counts would produce at league rates for the six cells, leaving his own pitches out of the league rates. That expected value ranges from 23.3% to 33.8% (SD 2.6 pp). Actual chase has SD 7.8 pp, against 7.1 pp from binomial noise at 42 out-of-zone pitches per start. Correlation of expected with actual: 0.15.
- Reading: mix and count move a pitcher's expected chase by about ±5 pp, which is worth modelling. A single start's realised chase is about 83% noise (7.1² / 7.8²). Any chase feature that is not standardised by count will mostly measure how often the pitcher reached two strikes, which the strikeout rate already captures.

### 4.3 MLB-03: barrels and pulled air balls

Spray angle = atan2(`hc_x` − 125.42, 198.27 − `hc_y`) in degrees, negative toward left field. Pulled = beyond 15° toward the batter's pull side. Air = `bb_type` fly ball or line drive. The sign convention checks out: mean spray is −3.0° for right-handed and +7.0° for left-handed batters.

| Group | Batted balls | Home runs | Rate |
|---|---:|---:|---:|
| All batted balls | 797 | 48 | 6.0% |
| Barrels | 85 | 40 | 47.1% |
| Pulled air balls | 140 (17.6% of batted balls) | 34 | 24.3% |
| Other air balls | 288 | 14 | 4.9% |
| Pulled fly balls | 64 | 32 | 50.0% |
| Other fly balls | 174 | 14 | 8.0% |
| Barrels that were pulled air balls | 40 | 27 | 67.5% |
| Other barrels | 45 | 13 | 28.9% |

- Pulled-air barrels against other barrels: +38.6 pp (SE 9.0). Pulled air against other air: +19.4 pp (SE 4.3). 34 of the day's 48 home runs (71%) were pulled air balls.
- Reading: direction carries home-run information that barrel rate does not. A barrel is defined by exit speed and launch angle only, so two hitters with the same barrel rate and different pull-air rates have different home-run expectations, and wind toward the pull field acts on exactly the balls that matter. This is the strongest single-day signal in the report. It is one date in July; park, weather and hitter mix are not controlled.
- By game, pulled air balls ranged from 6 to 15 and home runs from 1 to 9. One day cannot separate park or wind from chance; that needs the restored seasons.

### 4.4 MLB-04: when starters leave

| Quantity | Value |
|---|---|
| Starters | 30; mean 23.2 batters faced, 87.7 pitches |
| Removed before the 19th batter (before the third pass) | 4 (13.3%). Batters faced 15, 18, 18, 18; pitches 60, 59, 60, 73; runs on the board against them 5, 6, 6, 3 |
| Entered the third pass | 26 |
| Left after batters 19–21 | 6 of 26 at risk (23.1%) |
| Left after batters 22–24 | 8 of 20 at risk (40.0%) |
| Left after batters 25–27 | 8 of 12 at risk (66.7%) |
| Faced a 28th batter (fourth pass) | 4 |

Starters only, by pass:

| Pass | Pitches | CSW | Strikeouts / PA | Mean fastball speed |
|---|---:|---:|---:|---:|
| First | 1,027 | 27.3% | 55 / 270 = 20.4% | 93.50 |
| Second | 989 | 25.1% | 53 / 268 = 19.8% | 93.49 |
| Third and later | 614 | 28.2% | 33 / 158 = 20.9% | 93.36 |

- 22 of the 30 exits (73%) fell at batters 19–27. The four early exits all followed runs. The third pass holds 22.7% of starter plate appearances (158 of 696), matching CLA-031.
- No third-pass decline in strikeout rate is visible, and none should be expected in this cut: only the starters pitching well are still in. This survivor effect is why the unconditional team rate "share of starts reaching the 19th batter" (`hook_tto3`) mixes starter quality with manager behaviour.
- Sample arithmetic for a manager effect [D]: about 140 third-pass entries per manager-season (162 × 0.867) and about 32 exits in the 19–21 window. A manager's early-hook rate then has a standard error near 3.6 pp in one season. Manager effects smaller than that need two or more seasons, or pooling through a random effect.

### 4.5 MLB-05: velocity and spin within a start

For the 24 starters with at least 30 four-seam or sinker pitches: first 15 fastballs minus last 15 averaged +0.37 mph (SD 0.75, SE 0.15). Four of 24 lost 1.0 mph or more. Spin change averaged +17 rpm with mixed sign. For the four early exits the measure does not exist (too few fastballs). So an in-game fade index is missing exactly where the blow-ups are, and is not pregame information anyway. The pregame version is the change between starts (last start against the prior baseline, by pitch type), which needs several dates.

### 4.6 MLB-06: called strikes on borderline takes

Distance to the zone edge uses a half-width of 0.83 ft (plate plus ball radius) and `sz_bot` − 0.121 to `sz_top` + 0.121 ft vertically. Borderline = within 0.25 ft (3 inches) of an edge, either side.

| Takes with location | Count | Called strike |
|---|---:|---:|
| All | 2,267 | 723 (31.9%) |
| Clearly inside the zone | 411 | 405 (98.5%) |
| Borderline | 769 (33.9% of takes) | 314 (40.8%) |
| Clearly outside | 1,087 | 4 (0.4%) |

- Per game there were 41–78 borderline takes (mean 51). The borderline called-strike rate ranged from 26.9% to 52.8%; SD across games 7.8 pp against 6.9 pp from binomial noise.
- The all-takes rate, which is what `ump_called_rel` uses, had SD 2.2 pp across games against 3.8 pp expected from binomial noise. It is under-dispersed: it is driven by where pitches were thrown, not by the umpire.
- Savant's `umpire` column is empty in all 4,424 rows. The plate umpire must come from the Stats API.
- Reading: two thirds of the existing umpire feature's denominator carries no umpire information. A borderline-only rate needs the four location columns the aggregator drops. With about 51 borderline takes per game, an umpire's rate has a standard error near 1.1 pp only after about 40 games (2,000 borderline takes) [D], and the 2026 challenge system changes the target [V, CLA-031].

## 5. Three-season walk-forward ablation of the existing bundles [W]

### 5.1 Design

- Source: the MLB specialist's LightGBM multiclass model on the full count. For test season T (2024, 2025, 2026) it trains on seasons through T−1. Features use games dated strictly before the game [V]. 4,944, 4,954 and 4,938 starts.
- Output: P(Y ≥ k) for strikeout rungs 2–10 and outs rungs 10–21. Raw probabilities; isotonic recalibration made every cell worse [V].
- These files do not use the Student-t market baseline that CLA-032 found defective in FBQ-530.

| Step | Adds | Catalog items it touches |
|---|---|---|
| v1 (`raw_full`) | Strikeouts per batter faced, recent starts, rest, opponent strikeout rate, umpire strikeout tendency, park, temperature | MLB-06 in a crude form |
| v1 → v2 without lineup (`raw_v2nolu`, strikeouts only) | Whiff, CSW (foul tips included), zone and chase rates (not by pitch type or count), pitch-group mix, velocity level and between-start trend, leash, umpire called-strike rate on all takes × weather | MLB-01, MLB-02 (pitcher half, mis-specified), MLB-05 (between starts), MLB-06 |
| → v2 (`raw_v2`) | Confirmed opposing lineup: strikeout, whiff, expected wOBA against the starter's hand | MLB-02 (lineup half, no pitch type). **Not point-in-time** unless time-stamped |
| v2 → v3 (`raw_v3`, outs only) | Bullpen workload over 1–3 days; team-season hook tendency, including share of starts reaching the 19th batter | MLB-04, unconditional team version |

### 5.2 All rungs

Mean log loss / Brier over all rungs [V, run logs]:

| Target | Season | v1 | v2 without lineup | v2 | v3 |
|---|---|---|---|---|---|
| Strikeouts | 2024 | 0.4123 / 0.1326 | 0.4107 / 0.1320 | 0.4058 / 0.1302 | — |
| Strikeouts | 2025 | 0.4128 / 0.1323 | 0.4120 / 0.1320 | 0.4081 / 0.1308 | — |
| Strikeouts | 2026 | 0.4018 / 0.1286 | 0.4000 / 0.1279 | 0.3970 / 0.1270 | — |
| Outs | 2024 | 0.4461 / 0.1433 | — | 0.4458 / 0.1432 | 0.4445 / 0.1427 |
| Outs | 2025 | 0.4386 / 0.1405 | — | 0.4378 / 0.1403 | 0.4369 / 0.1400 |
| Outs | 2026 | 0.4311 / 0.1383 | — | 0.4318 / 0.1384 | 0.4308 / 0.1382 |

Log-loss change per step [D]: pitch-level bundle on strikeouts −0.0016, −0.0008, −0.0018 (mean −0.0014, 0.34%). Lineup −0.0049, −0.0039, −0.0030 (mean −0.0039). Hook and bullpen bundle on outs −0.0013, −0.0009, −0.0010 (mean −0.0011, 0.24%). Each step has the same sign in all three seasons.

### 5.3 Protected floors: legs rated 90% or higher on the YES side

Floors are the rungs whose league base rate is at least 70%: "at least 2" and "at least 3" strikeouts; "at least 10" to "at least 14" outs in every season and "at least 15" in 2024 and 2025. Coverage is the share of rung-starts rated 90% or higher.

| Target | Feature set | Legs ≥ 90% | Coverage | Predicted | Hit | Gap (pp) | Misses | Miss rate |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Strikeouts | v1 | 14,960 | 50.4% | 94.75% | 94.56% | −0.19 | 813 | 5.43% |
| Strikeouts | v2 without lineup | 15,409 | 51.9% | 94.75% | 94.37% | −0.38 | 867 | 5.63% |
| Strikeouts | v2 | 15,736 | 53.0% | 94.87% | 94.48% | −0.39 | 869 | 5.52% |
| Outs | v1 | 34,964 | 41.6% | 93.93% | 94.04% | +0.11 | 2,085 | 5.96% |
| Outs | v2 | 36,604 | 43.5% | 93.99% | 93.78% | −0.21 | 2,278 | 6.22% |
| Outs | v3 | 37,036 | 44.1% | 94.03% | 93.90% | −0.13 | 2,258 | 6.10% |

Standard error of each hit rate: 0.19 pp (strikeouts) and 0.13 pp (outs) if legs were independent; at most 0.26 pp and 0.31 pp if every rung of a start moved together (§5.8).

The 95–100% band, by rung:

| Leg | Feature set | n | Predicted | Hit | Gap (pp) | SE (pp) |
|---|---|---:|---:|---:|---:|---:|
| At least 2 strikeouts | v1 / v2 without lineup / v2 | 6,164 / 6,249 / 6,481 | 97.07 / 97.10 / 97.17 | 96.82 / 96.86 / 96.83 | −0.25 / −0.24 / −0.34 | 0.22 |
| At least 3 strikeouts | v1 / v2 without lineup / v2 | 1,114 / 1,201 / 1,432 | 96.28 / 96.32 / 96.43 | 96.05 / 95.67 / 96.16 | −0.23 / −0.65 / −0.27 | 0.51–0.59 |
| At least 10 outs | v1 / v2 / v3 | 5,524 / 6,029 / 6,176 | 96.46 / 96.51 / 96.54 | 95.89 / 95.75 / 95.84 | −0.57 / −0.76 / −0.70 | 0.25–0.27 |
| At least 11 outs | v1 / v2 / v3 | 3,621 / 4,113 / 4,274 | 96.35 / 96.36 / 96.40 | 95.78 / 96.09 / 96.05 | −0.57 / −0.27 / −0.35 | 0.30–0.33 |
| At least 12 outs | v1 / v2 / v3 | 1,842 / 2,270 / 2,340 | 96.22 / 96.11 / 96.17 | 95.98 / 95.68 / 95.68 | −0.24 / −0.43 / −0.49 | 0.42–0.46 |

Also: "at least 3 strikeouts" in the 90–95% band went from −0.28 pp (v1, n = 2,927) to −1.01 pp (v2 without lineup, n = 3,036) and −1.00 pp (v2, n = 3,077), each with SE 0.5.

Reading:

- **The pitch-level bundle did not raise floor accuracy.** It moved 449 more strikeout legs into the 90%+ zone (+3%), and the zone's miss rate went from 5.43% to 5.63%. The difference is +0.19 pp with a standard error near 0.27 pp, so it is not distinguishable from zero, in either direction.
- **Every feature set is slightly over-confident on floors.** The gap is −0.2 to −0.8 pp in all 15 cells of the 95–100% table. At a 97% rating that means about 1 extra miss per 200 to 400 legs.
- **Hook features did not fix the outs floors.** v3 against v2 at 95%+: −0.76 to −0.70 at 10 outs, −0.27 to −0.35 at 11, −0.43 to −0.49 at 12.
- **The outs floor rates are upper bounds.** The buckets are folded onto the favoured side (`k_outs_walkforward.py` lines 45–51), so a start the model rates 2% to reach 10 outs is counted in the same 95–100% cell as a NO-side hit. Mid-ladder rungs show the size of that cluster: at "at least 15 outs" the 95–100% cell holds 259–342 starts that hit 99.7–100%, which are opener-type starts on the under side. Removing 259 such starts from the v3 "at least 10 outs" cell moves its hit rate from 95.84% to about 95.66% and its gap from −0.70 to about −0.86 pp [D]. Strikeout floors are not affected (a 5% chance of two strikeouts is rare even for an opener).

### 5.4 Upper tail: ceiling legs rated 90% or higher on the NO side

Ceilings are the rungs with a base rate of 30% or less: "at least 7" to "at least 10" strikeouts, "at least 19" to "at least 21" outs. A miss is a blow-up: the starter went over a rung the model rated 90%+ to stay under.

| Target | Feature set | Legs ≥ 90% | Coverage | Predicted | Hit | Gap (pp) | Blow-ups | Rate |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Strikeouts | v1 | 34,588 | 58.3% | 96.14% | 95.77% | −0.37 | 1,462 | 4.23% |
| Strikeouts | v2 without lineup | 35,015 | 59.0% | 96.17% | 95.73% | −0.44 | 1,495 | 4.27% |
| Strikeouts | v2 | 34,987 | 59.0% | 96.26% | 95.92% | −0.34 | 1,429 | 4.08% |
| Outs | v1 | 16,724 | 37.6% | 94.54% | 94.77% | +0.23 | 875 | 5.23% |
| Outs | v2 | 16,622 | 37.3% | 94.45% | 95.10% | +0.65 | 814 | 4.90% |
| Outs | v3 | 17,180 | 38.6% | 94.46% | 95.05% | +0.59 | 851 | 4.95% |

Standard errors 0.11 pp (strikeouts) and 0.17 pp (outs) if independent; at most 0.22 and 0.30 pp.

- **Strikeout ceilings are over-confident by 0.3–0.4 pp in every feature set**, and the pitch-level bundle did not reduce blow-ups (4.23% to 4.27%). The lineup did (4.08%).
- **Outs ceilings are under-confident**: starters are pulled before 19 outs more reliably than the model expects. By season, on the looser split of all rungs below a 50% base rate, the v2 gap went −0.45 pp (2024), +1.15 (2025), +1.54 (2026); v3 went −0.77, +1.37, +1.49. The hook regime moved, and the team-season hook features did not track it.

### 5.5 More/Less proxy: the at-the-money rung

No Dabble MLB line is on disk, so this uses the rung whose base rate is closest to 50% (strikeouts 4.5, outs 15.5) and scores the model's favoured side. Dabble sets each pitcher's own line, so this is a proxy for average pitchers only.

| Target | Feature set | Brier 2024 / 2025 / 2026 | Log loss 2024 / 2025 / 2026 | Accuracy, pooled | Picks rated ≥ 70%: n, hit |
|---|---|---|---|---:|---|
| Strikeouts 4.5 | Pitcher baseline | 0.2297 / 0.2279 / 0.2217 | 0.6502 / 0.6479 / 0.6280 | — | — |
| Strikeouts 4.5 | v1 | 0.2186 / 0.2184 / 0.2126 | 0.6250 / 0.6249 / 0.6092 | 64.62% | 4,342, 78.69% |
| Strikeouts 4.5 | v2 without lineup | 0.2170 / 0.2184 / 0.2115 | 0.6215 / 0.6249 / 0.6066 | 64.86% | 4,418, 79.06% |
| Strikeouts 4.5 | v2 | 0.2132 / 0.2160 / 0.2096 | 0.6129 / 0.6195 / 0.6028 | 65.67% | 4,897, 79.54% |
| Outs 15.5 | Pitcher baseline | 0.2325 / 0.2342 / 0.2274 | 0.6564 / 0.6599 / 0.6446 | — | — |
| Outs 15.5 | v1 | 0.2191 / 0.2209 / 0.2152 | 0.6249 / 0.6287 / 0.6124 | 64.24% | 3,855, 78.29% |
| Outs 15.5 | v2 | 0.2194 / 0.2206 / 0.2137 | 0.6259 / 0.6282 / 0.6096 | 64.65% | 3,920, 78.19% |
| Outs 15.5 | v3 | 0.2185 / 0.2204 / 0.2132 | 0.6238 / 0.6278 / 0.6088 | 64.62% | 3,863, 78.83% |

Pooled accuracy has a standard error near 0.39 pp (n = 14,836) [D]. The pitch-level bundle is worth +0.24 pp of at-the-money accuracy (inside noise); the lineup +0.81 pp; the hook bundle −0.03 pp.

### 5.6 Against Kalshi 2026 prices

Brier on Kalshi-priced rungs, last hourly candle before first pitch (median 0.25 h) [V, `kalshi_edge2_raw_*.json`]:

| Series | Rungs (player-game clusters) | v1 | v2 without lineup | v2 | v3 | Kalshi mid |
|---|---:|---:|---:|---:|---:|---:|
| Strikeouts | 2,462 (1,972) | 0.1633 | 0.1620 | 0.1616 | — | 0.1598 |
| Strikeouts, 3–6 h before | 2,392 (1,919) | 0.1643 | 0.1630 | 0.1628 | — | 0.1621 |
| Outs | 2,237 (2,237) | 0.2467 | — | 0.2487 | 0.2488 | 0.2406 |

On strikeouts the pitch-level bundle closes 0.0013 of a 0.0035 gap to the market and the lineup 0.0004 more; the market stays ahead. On Kalshi's outs rungs, which sit at 30–70c, v2 and v3 are **worse** than v1 by 0.0020. Blind trading lost 2.3c (YES) and 3.4c (NO) per contract on strikeouts in every version [V]. None of this supports a standalone edge; the features are for calibration and leg selection.

### 5.7 Baseline for MLB-03's markets: batter NO legs

From `batter_results_proj.json` (projected lineups, 2024–2026). Buckets are by the YES probability; the "0–10%" band is a NO leg rated 90% or higher.

| NO leg | Legs rated ≥ 90% | Share of rows | Predicted | Hit | Gap (pp) | SE (pp) |
|---|---:|---:|---:|---:|---:|---:|
| No home run | 78,213 | 50.3% | 93.65% | 93.65% | 0.00 | 0.09 |
| Fewer than 2 hits | 16,741 | 10.8% | 92.65% | 93.14% | +0.49 | 0.20 |
| Fewer than 3 total bases | 17,858 | 11.5% | 92.52% | 92.66% | +0.14 | 0.20 |
| Fewer than 4 total bases | 50,613 | 32.6% | 93.02% | 93.03% | +0.01 | 0.11 |
| Fewer than 5 total bases | 133,130 | 85.7% | 94.78% | 94.88% | +0.10 | 0.06 |

The batter baseline is calibrated to within 0.5 pp in the NO lock zone. So pull-air × wind cannot earn its place by fixing calibration. It must sort: move the batters with high pull-air rates and wind toward their pull field out of the 90%+ NO zone, and raise the hit rate of what remains. The home-run model's top features already include season barrel rate and effective temperature and no directional term [V, `top_features_2026`].

### 5.8 Confidence intervals: what is and is not reported

- **Date-clustered intervals could not be computed.** They need row-level predictions with dates. The out-of-sample prediction files are not on disk, and the pitch sample is a single date.
- For Part B, each table gives the binomial standard error and a worst-case value that multiplies it by the square root of the number of rungs pooled. That bounds the clustering of rungs within a start. It does not bound common shocks across starts on a date, which should be small for starter props (two starters share a game; the rest are separate games).
- For Part A, the jackknife is over games within one date.
- Job J1 (§9) saves row-level predictions and runs a 2,000-draw block bootstrap by game date. Until then no interval in this report should be quoted as date-clustered.

### 5.9 What the ablation says about each catalog item

- **MLB-01, MLB-05, MLB-06 in their current forms are inside a bundle worth 0.34% of strikeout log loss and nothing measurable at the 90%+ zone.** Correcting their definitions is cheap and should be done, with a prior that the gain is small.
- **MLB-02's lineup half is the largest single step, in a form that is not pregame-valid.** The test that matters is how much survives with the projected lineup.
- **MLB-04's unconditional form has been tried** and is worth 0.24% of outs log loss, with no lock-zone repair.
- **MLB-03 has not been tested at all** in a directional form.

## 6. Exact feature formulas

Common rules for all six:

- **As-of.** A feature for a game on date D uses only games with date < D. A doubleheader's first game never feeds its second. Decision time is 3 hours before first pitch (primary) and 15 minutes (secondary).
- **Tracked pitches only.** Rows with a null `zone` or null `pitch_type` are excluded from every pitch count and kept only for plate-appearance events.
- **Counts, then rates.** Store numerator, denominator, source and capture time. Missing stays missing.
- **Shrinkage.** `shr(x, n; μ, m) = (x + m·μ) / (n + m)`. The prior mean μ is the next level up (season to career to league by role). The constant m is fitted by beta-binomial maximum likelihood on training seasons only; starting values below are placeholders.
- **Recency.** Per-game weight `w = 0.5^(days_ago / H)`, H fitted on training seasons from {30, 60, 120, 365}.

### 6.1 MLB-01: CSW

```
CS      = description == called_strike
SWSTR   = description in {swinging_strike, swinging_strike_blocked}
FTIP    = description == foul_tip
N       = tracked pitches

csw_strict = (CS + SWSTR) / N                 # primary
csw_ft     = (CS + SWSTR + FTIP) / N          # recorded variant; what the old tables hold
cs_rate    = CS / N                           # take- and zone-driven; interacts with the umpire
swstr_rate = SWSTR / N                        # swing-driven; interacts with the lineup

csw_p      = shr(Σ w·(CS+SWSTR), Σ w·N; μ = prior-season csw_p shrunk to league by role, m₀ = 600 pitches)
csw_trend  = csw over the last 3 starts − csw_p
csw_x(p,L) = cs_rate_p·(1 + ump_border_oe·γ) + Σ_b ω_b · swstr_x(p,b)      # γ fitted; ω_b = expected PA share of batter b
swstr_x(p,b) = logistic( logit(swstr_lg) + [logit(swstr_p) − logit(swstr_lg)] + [logit(swstr_b|hand) − logit(swstr_lg)] )
```

Foul tips are swings with contact; whether they belong in CSW is a convention. Both variants are stored so the choice is an ablation arm, not an assumption.

### 6.2 MLB-02: pitch-type chase weighted by the opposing lineup

```
cells c = (family f, two_strike s)
  f ∈ {four-seam, sinker, cutter, slider+sweeper, curve, changeup+splitter}; other types pooled into the nearest group
OZ(c)   = tracked pitches in cell c with zone in {11,12,13,14}
OSW(c)  = swings among OZ(c)

q_lg(c, plat)    = league OSW/OZ in cell c by platoon (same or opposite hand), prior seasons
δ_p(c)           = logit shr(OSW_p(c), OZ_p(c); q_lg(c), m₀ = 150) − logit q_lg(c)         # chase the pitcher induces
δ_b(c | hand)    = logit shr(OSW_b(c|hand), OZ_b(c|hand); q_lg(c), m₀ = 100) − logit q_lg(c) # chase the batter gives
u_p(c | stand)   = pitcher's share of his out-of-zone pitches in cell c against batters of that side
                   (last 5 starts, shrunk to his season, m₀ = 200 pitches)

q̂(p,b,c)   = logistic( logit q_lg(c, plat(p,b)) + δ_p(c) + δ_b(c | hand_p) )
chase_x(p,L) = Σ_b ω_b · Σ_c u_p(c | stand_b) · q̂(p,b,c)
chase_x_rel  = chase_x(p,L) − Σ_b ω_b · Σ_c u_p(c | stand_b) · q_lg(c, plat)     # lineup effect net of the pitcher's own mix
oz_whiff_x   = same construction with swinging strikes on out-of-zone pitches as the numerator
```

`L` is the **projected** lineup at decision time (`features/proj_lineup.py`); `ω_b` comes from the slot's expected plate appearances (`SLOT_PA` in `asof_common.py`). The confirmed lineup may be used only with a posting time before the decision. Standardising by `two_strike` is required (§4.2).

### 6.3 MLB-03: barrel and pull-air × park orientation × pregame wind

```
spray     = degrees( atan2(hc_x − 125.42, 198.27 − hc_y) )           # negative = left field
pull      = (stand == R and spray < −15) or (stand == L and spray > +15)
air       = bb_type in {fly_ball, line_drive}
BBE_hc    = batted balls with hc_x and hc_y

pull_air_b   = shr(Σ w·pull·air, Σ w·BBE_hc; μ = league by stand, m₀ = 120 batted balls)
pull_fly_b   = same with bb_type == fly_ball
barrel_b     = shr(Σ w·[launch_speed_angle == 6], Σ w·BBE; μ = league, m₀ = 100)
hard_pull_air_b = shr(Σ w·pull·air·[launch_speed ≥ 95], Σ w·BBE_hc; …)
(the same four rates allowed by each pitcher, split by batter side)

wind toward the batter's pull field, in CLA-032 §5.2 notation
  β_v = azimuth home plate to centre field; θ = direction the forecast wind comes from; V = forecast speed; κ_v = park shielding
  β_pull(b) = β_v − 30° if stand == R (left field), β_v + 30° if stand == L (right field)
  w_pull(b,g) = − κ_v · V · cos(θ − β_pull(b)) · (1 − P_roof_closed)

interactions
  x_pa_wind = pull_air_b · w_pull(b,g)
  x_pa_park = pull_air_b · log PF_HR(v, stand_b)            # PF from prior seasons only, CLA-032 §5.3
  x_brl_air = barrel_b · (ρ_fc − ρ̄_{v,month})               # air density anomaly, CLA-032 §5.1
  x_sp      = pull_air_allowed_p(stand_b) · w_pull(b,g)      # opposing starter's side
```

Wind, temperature and roof probability come from a forecast issued before the decision time, never from the archive endpoint or the game-time string. Whether Open-Meteo serves past forecast runs back to 2021 is unverified [P]; job J4 checks that first and falls back to a 2027 forward capture if not.

### 6.4 MLB-04: manager third-time-through hook hazard

```
Risk set: one row per plate appearance k faced by a starter in start i (table hz, §7).
d(i,k) = 1 if the starter is removed after batter k, else 0.
         If he records the last out of the game, the final row is censored (d = 0).

Stage 1, league hazard without manager terms (logistic, fitted on training seasons):
  logit h(i,k) = a[band(k)] + s(pitches_after_k) + b1·runs_so_far + b2·score_diff + b3·runners_on
               + b4·inning_ended_at_k + b5·[k ≥ 18] + b6·[k ≥ 27] + b7·rest_days
               + b8·leash_i (mean pitches at exit, prior 10 starts) + b9·bullpen_pitches_last_3_days
  band(k) ∈ {1–9, 10–14, 15–17, 18–21, 22–24, 25–27, 28+};  s = piecewise-linear with knots at 75, 90, 100, 110

Stage 2, manager effect at the third pass. Window W = {18 ≤ k ≤ 21}
(the decision after the last batter of the second pass and the first three of the third):
  O_m = Σ_{rows of manager m in W} d        E_m = Σ ĥ        V_m = Σ ĥ(1 − ĥ)
  hook3_m  = (O_m − E_m) / V_m                               # one-step log-odds deviation
  hook3_m* = hook3_m · V_m / (V_m + 1/τ²)                    # τ² = between-manager variance, prior seasons
  hookall_m*: same over k ≥ 10

Pregame outputs for start i (the in-game state is unknown, so integrate over it):
  simulate 2,000 paths of (pitches per PA, PA outcome) from the pitcher's as-of rates and the projected lineup;
  at each k draw removal with logit h + hook3_m*·[k ∈ W] + hookall_m*
  p_reach_bf19, p_reach_bf22, p_reach_bf25, exp_bf, and the batters-faced pmf
  outs and strikeout ladders = the pmf convolved with per-PA out and strikeout probabilities
```

- The manager is the person, by date, not the team-season. The Stats API coaches endpoint is by team and season [V, catalog]; a manager-by-date table must be built so that mid-season changes are respected [P].
- Opener and bulk starts are excluded from manager estimates: a start is flagged when the pitcher's median batters faced over his prior five appearances is 9 or fewer.
- The existing `hook_tto3` (share of a team's starts with 19 or more batters faced) is kept as the baseline arm.

### 6.5 MLB-05: velocity and spin decline

```
by pitch type t ∈ {FF, SI} separately (never pooled):
  v_last(p,t)   = mean release_speed in the last start
  v_base(p,t)   = recency-weighted mean over the 5 starts before that (min 30 pitches)
  dv_last       = v_last − v_base                                 # usage-weighted across t
  dspin_last    = same with release_spin_rate
  fade_idx      = mean over the prior 5 starts of (first 15 fastballs − last 15 fastballs), starts with ≥ 30 fastballs
  flag_velo_drop = dv_last ≤ −1.0 mph                             # threshold fitted in J6, not fixed
```

Use as a Blow-Up Veto warning on YES floors and as a term in the stage 1 hazard, not as a strikeout-rate feature.

### 6.6 MLB-06: umpire called-strike tendency on borderline takes

```
take   = description in {called_strike, ball, blocked_ball}, tracked
dx     = |plate_x| − 0.83         dz = max(sz_bot − 0.121 − plate_z, plate_z − sz_top − 0.121)
dist   = max(dx, dz)                                  # feet outside the rule-book zone; negative inside
border = take and |dist| ≤ 0.25

p̂_lg(row) = league called-strike probability for the row's cell
            (dist in 1-inch bins × edge {top, bottom, side} × stand × two_strike), prior seasons, same rules regime
ump_border_oe(u) = shr( Σ_border (called − p̂_lg), n_border; μ = 0, m₀ = 2,000 borderline takes )
```

Apply only when the plate umpire is public before the decision time; otherwise the feature is missing. Fit 2026 onward separately from earlier seasons (challenge system). Catcher framing is a separate effect on the same pitches; table `ug` keeps the catcher so both can be fitted together.

## 7. Aggregation changes

A full draft is saved as `CLA-070_scripts/agg_statcast_v2_draft.py`. **It has never been executed.** It ends with a check block that prints the one-day counts from §4 for comparison (rows 4,424 and untracked 23; out-of-zone 2,127 and chases 611; strict CSW 1,196 and foul tips 47; batted balls 797, pulled air 140, pulled-air home runs 34; borderline takes 769 and called 314; starters 30, reaching the 19th batter 26).

New tables, all counts:

| Table | Grain | Serves |
|---|---|---|
| `pc_<y>` | pitcher-game × pitch type × two-strike × batter side | MLB-01, 02, 05 |
| `bc_<y>` | batter-game × pitcher hand × pitch type × two-strike | MLB-02 |
| `bb_<y>` | batter-game × pitcher hand: batted-ball direction, barrels, home runs, field sectors | MLB-03 and CLA-032's spray shares |
| `pb_<y>` | pitcher-game × batter side: the same counts allowed | MLB-03 |
| `hz_<y>` | one row per plate appearance faced by a starter: batter index, pass, pitches before, inning, outs, score, runners, last-batter label | MLB-04 |
| `ug_<y>` | game × catcher × batter side × edge: takes, called, borderline takes, borderline called | MLB-06 |

Estimated size [D, P]: `pc` and `bc` about 0.4–0.6 million rows per season each; `hz` about 113,000 rows (4,860 regular-season starts × 23.2 batters); a few megabytes per season in zstd.

Minimal patch to the existing file, if a rewrite is not wanted (text only; not applied):

```diff
--- research/mlb_specialist/scripts/agg_statcast.py
@@ line 8: columns read
-C = [... 'type', 'zone',
+C = [... 'type', 'zone', 'balls', 'strikes', 'plate_x', 'plate_z', 'sz_top', 'sz_bot', 'hc_x', 'hc_y', 'bb_type',
+     'inning', 'inning_topbot', 'home_team', 'away_team', 'outs_when_up', 'bat_score', 'fld_score',
+     'on_1b', 'on_2b', 'on_3b', 'fielder_2', 'n_thruorder_pitcher', 'release_spin_rate',
@@ line 14: whiff definition
-WH = {'swinging_strike', 'swinging_strike_blocked', 'foul_tip', 'missed_bunt'}
+SWSTR = {'swinging_strike', 'swinging_strike_blocked'}          # strict
+WH = SWSTR | {'foul_tip', 'missed_bunt'}                        # legacy column kept for comparison
+df['swstr'] = d.isin(SWSTR).astype(int); df['ftip'] = (d == 'foul_tip').astype(int)
@@ line 17: zones
-df['inzone'] = df.zone.between(1, 9).astype(int); df['oswing'] = ((df.inzone == 0) & (df.swing == 1)).astype(int)
+df['tracked'] = (df.zone.notna() & df.pitch_type.notna()).astype(int)
+df['inzone'] = df.zone.between(1, 9).astype(int)
+df['outzone'] = df.zone.between(11, 14).astype(int)             # missing zone is neither
+df['oswing'] = ((df.outzone == 1) & (df.swing == 1)).astype(int)
@@ line 32: velocity by pitch type
-df['ff_velo'] = np.where(pt.isin(['FF', 'SI']), df.release_speed, np.nan)
+df['ff_velo'] = np.where(pt == 'FF', df.release_speed, np.nan); df['si_velo'] = np.where(pt == 'SI', df.release_speed, np.nan)
@@ line 33: summed columns
-S = ['whiff', 'swing', 'called', 'inzone', 'oswing', ...
+S = ['tracked', 'whiff', 'swstr', 'ftip', 'swing', 'called', 'inzone', 'outzone', 'oswing', ...
@@ lines 36 and 42: pitch count
-pitches=('whiff', 'size')
+pitches=('tracked', 'sum'), rows=('whiff', 'size')
```

Downstream, in `features/starter_features_v2.py` (text only):

```diff
@@ line 12
-pg['csw'] = pg.whiff + pg.called
+pg['csw'] = pg.swstr + pg.called; pg['csw_ft'] = pg.whiff + pg.called
@@ line 27
-st['sc_chase_c'] = shr(st.oswing_c, st.pitches_c - st.inzone_c, lg('oswing') / (lg('pitches') - lg('inzone')), 400)
+st['sc_chase_c'] = shr(st.oswing_c, st.outzone_c, lg('oswing') / lg('outzone'), 400)
@@ lines 81-85: umpire
-gu = pg.groupby('game_pk')[['called', 'take']].sum() ...
+gu = ug.groupby('game_pk')[['border_called', 'border']].sum() ...      # table ug; expected rate from p̂_lg, §6.6
```

## 8. Proposed shadow-output schema

One JSON line per leg per decision time. Proposed path `data/shadow/mlb_micro/<YYYY-MM-DD>.jsonl`; append-only; written by a research job, never read by a placer. Nothing was created.

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `mlb_micro_shadow.v1` |
| `asof_ts`, `decision_offset_min` | ISO time, int | When features were frozen; minutes before first pitch |
| `game_pk`, `game_date`, `first_pitch_ts`, `venue_id` | | Game keys |
| `player_id`, `player_role` | int, `SP`/`BAT` | |
| `venue`, `market`, `line`, `side` | string, string, number, `yes`/`no`/`more`/`less` | `venue` is `kalshi` or `dabble` |
| `leg_class` | string | `protected_floor_90`, `ceiling_no_90`, `more_less`, `other` |
| `p_base` | number | Baseline model probability for the side |
| `p_arm` | object | `{csw_fix, chase_x, pull_air_wind, hook_hazard, velo_veto, ump_border, all}` probabilities; null if the arm lacks inputs |
| `features` | object | Each feature as `{value, num, den, source, captured_ts}` |
| `inputs` | object | `lineup_source` (`projected`/`confirmed`), `lineup_posted_ts`, `ump_public` (bool), `weather_vintage_ts`, `roof_prob_closed`, `manager_id` |
| `veto_flags` | array | e.g. `velo_drop`, `hook3_high`, `pull_air_wind_out` |
| `market_ref` | object | `{bid, ask, mid, quote_ts}` if a quote was captured; else null |
| `constraints` | object | `{protected_picks: true, dabble_legs: 16, rung_capped: bool, swap_action: "switch_player" or null}` |
| `result` | object | Filled by the grader: `{actual, hit, void, graded_ts}` |

Invariants the writer must assert, failing closed: `protected_picks` is true on every Kalshi parlay row. `dabble_legs` equals 16 on every Dabble slip. When `rung_capped` is true, `swap_action` is `switch_player`; the writer never proposes a tighter rung on the same player.

## 9. Freebuff backtest jobs

Common protocol for J1–J8:

- **Folds.** Test seasons 2024, 2025, 2026. Train on 2021 through T−1. Shrinkage constants, recency half-lives and thresholds are fitted on training seasons only.
- **Point-in-time.** Features dated strictly before the game. Projected lineups. Forecast-vintage weather or none. Umpire only when public. Paid-feed snapshots are not used.
- **Arms.** Baseline B0 = the specialist's v2 without lineup, plus projected-lineup features, plus v3 for outs. Each job adds one feature family to B0. J8 adds all survivors.
- **Outputs.** Row-level predictions for every arm (start or batter-game × rung, with date), saved as parquet. Unfolded buckets by side.
- **Metrics.** Brier and log loss, all rungs and per rung. Hit rate, mean prediction, gap and coverage for YES floors rated ≥ 90% and ≥ 95%, NO ceilings rated ≥ 90% (blow-up rate), and the pitcher-specific median rung (More/Less proxy). Differences against B0 with a 2,000-draw block bootstrap by game date, percentile 95% interval, and the per-season values.
- **Scripts and results** under `research/freebuff_runs/`, with the as-of assertions in code.

| Job | Question | Inputs | Arms | Gate to continue |
|---|---|---|---|---|
| J0 | Restore and aggregate | Drive parts 2021–2026; `agg_statcast_v2_draft.py` | — | The check block reproduces §4's one-day counts exactly; row counts match the archive log |
| J1 | Re-fit B0 and save row-level predictions | Old aggregates (already local) plus projected lineups | B0, B0 + confirmed lineup | Reproduces §5.2 log loss within 0.0005. Reports how much of the lineup gain (0.0039) survives projection |
| J2 | MLB-01: does the CSW definition or its two-part split matter? | `pc` | `csw_ft` (legacy), `csw_strict`, `cs_rate` + `swstr_rate`, + `csw_x` | Any arm beating legacy by ≥ 0.0005 log loss with an interval excluding zero; else keep strict for hygiene and stop |
| J3 | MLB-02: pitch-type, count-standardised chase × projected lineup | `pc`, `bc`, projected lineups | `chase_x_rel`, `oz_whiff_x`; ablations without count standardisation and without pitch type | Strikeout log loss −0.0010 or better; floor miss rate not higher |
| J4 | MLB-03: pull-air × park × wind on batter home runs and total bases, and on starter home runs allowed | `bb`, `pb`, park orientation table, forecast vintages | `pull_air_b` alone; + park; + wind; barrel-only control | Step 0: confirm past forecast runs are obtainable; if not, run with park only and defer wind to 2027 capture. NO-leg hit rate in the 90%+ zone up by ≥ 0.3 pp at equal coverage, or equal hit rate at ≥ 5% more coverage |
| J5 | MLB-04: conditional hook hazard with manager effect | `hz`, manager-by-date table, bullpen usage | Stage 1 only; + `hook3_m*`; against `hook_tto3` | Outs 95%+ floor gap inside ±0.3 pp at rungs 10–12, and 2026 ceiling gap inside ±0.5 pp |
| J6 | MLB-05: between-start velocity and spin change as a veto | `pc` | `dv_last` by pitch type; pooled FF+SI control | Starts flagged `velo_drop` show a floor miss rate at least 2 pp above unflagged, with an interval excluding zero |
| J7 | MLB-06: borderline umpire rate | `ug`, plate umpire by game | `ump_border_oe`; all-takes control; with and without catcher | Strikeout log loss −0.0003 or better on 2026 alone (challenge-system season) |
| J8 | Combined model and shadow file | Survivors of J2–J7 | B0 + all | §11 criteria |

Order and cost [P]: J0 about 1–2 hours of transfer and compute. J1 to J3 and J5 to J7 under an hour each on the aggregates. J4 depends on the forecast source. Run J0, J1, then J4 and J5 first.

Power, so that null results are read correctly [D]: with about 15,000 strikeout floor legs rated 90%+ over three seasons and a 94.5% hit rate, an unpaired comparison detects a change of about 0.74 pp at 80% power. The largest bundle effect seen in §5.3 was 0.2 pp. Hit-rate differences smaller than about 0.7 pp will not be certifiable on three seasons; within-band log loss and paired bootstrap differences are the working measures, and hit rate is the guard rail.

## 10. Text-only wiring diffs for OpenCode

Nothing here touches a production path. All targets are under `research/mlb_specialist/`, which has no live consumer (there is no MLB code under `models/` [V, CLA-031 §2.3]). None of these diffs was applied.

**D1. `scripts/agg_statcast.py`** — the patch in §7, or replace with the draft after J0's check passes.

**D2. `features/starter_features_v2.py`** — the three hunks in §7.

**D3. `features/asof_common.py`, weather (lines 17–20):**

```diff
-    g['wind_out'] = spd * np.select([dr.str.startswith('Out'), dr.str.startswith('In')], [1, -1], 0)
-    g['wind_cross'] = spd * dr.isin(['L To R', 'R To L']).astype(int)
-    g['roof'] = g.wx_condition.isin(['Dome', 'Roof Closed']).astype(int)
+    # Observed at game time: label as such and keep out of pregame feature lists.
+    g['obs_wind_out'] = spd * np.select([dr.str.startswith('Out'), dr.str.startswith('In')], [1, -1], 0)
+    g['obs_wind_sector'] = dr.str.extract(r'(LF|CF|RF)')[0]            # was discarded
+    g['obs_wind_cross'] = spd * np.select([dr == 'L To R', dr == 'R To L'], [1, -1], 0)   # signed
+    g['obs_roof'] = g.wx_condition.isin(['Dome', 'Roof Closed']).astype(int)
+    # Pregame fields come from forecast vintages joined by (venue_id, first_pitch_hour, issued_ts <= asof_ts).
```

**D4. `backtests/k_outs_walkforward.py`** — make the scoring answer the questions this report could not:

```diff
@@ buckets(), lines 45-51
-    side_p = np.maximum(p, 1 - p); side_hit = np.where(p >= 0.5, y, 1 - y)
+    # Report YES-side and NO-side buckets separately; folding hides opener-type starts inside floor cells.
+    for side, sp, sh in (('yes', p, y), ('no', 1 - p, 1 - y)): ...
@@ after predictions are formed
+    preds_all.append(pd.DataFrame(dict(season=T, date=te.date, game_pk=te.game_pk, pitcher=te.player_id,
+                                       target=name, k=k, p=cal[k], y=(y_cnt >= k).astype(int))))
+    # saved once as backtests/preds_<label>.parquet; date-block bootstrap (B = 2000) reads this file
```

**D5. New file `research/mlb_specialist/shadow/write_mlb_micro_shadow.py`** (outline):

```
load B0 and arm models -> build as-of features at asof_ts -> score every listed leg
assert constraints (protected_picks true; dabble_legs == 16; capped rung -> switch_player)
append one line per leg to data/shadow/mlb_micro/<date>.jsonl  (schema §8)
no order placement, no reads from live databases, no network writes
```

**D6. Selection rules, for the day a feature is promoted** (stated now so they are not improvised later):

```
Kalshi parlay builder: Protected Picks stays enabled on every parlay. A micro-process flag may remove a leg
  or re-rank candidates; it may never switch protection off.
Dabble slip builder: the slip stays at exactly 16 legs. A vetoed leg is replaced, not dropped.
Ceiling rungs: if the safer rung for a player is at its exposure cap, take the same safer rung on a different
  player. Do not move to a tighter rung on the capped player.
```

## 11. Promotion and rejection criteria

Fixed before any restored data is read. "Interval" means the date-block bootstrap 95% interval from J1 onward.

**Promote a feature family to the shadow file when all hold:**

1. Pooled test log loss on its target improves by at least 0.0010 against B0, the interval excludes zero, and at least two of three seasons agree in sign.
2. YES floors rated 90%+: hit rate not lower than B0 by more than 0.3 pp at equal or higher coverage, and |hit − predicted| ≤ 1.0 pp in the 90–95% and 95–100% bands.
3. NO ceilings rated 90%+: blow-up rate not higher than B0.
4. Median-rung (More/Less proxy) accuracy not lower than B0 by more than 0.3 pp.
5. The gain survives the pregame-valid inputs: projected lineup, forecast weather, umpire only when public.

**Feature-specific acceptance, replacing criterion 1 where noted:**

- MLB-03: criterion 1 is replaced by the sorting test in J4 (NO-leg hit rate +0.3 pp at equal coverage, or equal hit rate at 5% more coverage).
- MLB-04: must bring the outs 95%+ floor gap at rungs 10–12 inside ±0.3 pp and the 2026 ceiling gap inside ±0.5 pp. An average log-loss gain without that is not enough; v3 already has one.
- MLB-05: judged as a veto. Flagged starts must miss floors at least 2 pp more often than unflagged starts.

**Reject (record in `research/NEGATIVE_RESULTS.md`) when any holds:**

- The log-loss interval includes zero and no lock-zone criterion improves.
- The sign flips between seasons.
- The gain disappears with projected lineups or forecast weather.
- The feature raises 90%+ coverage while the zone's miss rate rises (the pattern the current bundle shows on "at least 3 strikeouts", −1.0 pp in the 90–95% band).

**Shadow to live, in 2027:** at least six weeks of shadow rows and at least 1,015 graded legs in the class being promoted, counting at most one leg per player-game (the sample at which a 90% claim has a Wilson 95% lower bound of 88%, CLA-031 §7.2), meeting criteria 2–4 forward, with a quote captured for each leg. Live use is limited to leg ranking and vetoes under the rules in D6.

## 12. Limits

- **No per-feature walk-forward result exists yet.** Part B is bundle-level. Part A is one date. Every per-feature claim in §1 is a recommendation to test, not a result.
- **No date-clustered interval.** §5.8.
- **Floor cells for outs are contaminated by folding.** §5.3 gives a bound, not a correction.
- **The More/Less column is a proxy.** It uses the league at-the-money rung, not Dabble's per-pitcher lines.
- **One-day contrasts are not adjusted** for park, weather, hitter or pitcher quality. The pull-air result in particular could be partly a hitter-quality effect.
- **The confirmed-lineup steps in §5 are not pregame-valid.** They are shown because they are the largest effect on disk, not because they can be used as is.
- **Unverified priors [P]:** availability of past forecast runs; the form of the manager-by-date source; the size estimates for the new tables; external conventions for whether CSW includes foul tips.
- **The draft aggregator is unexecuted.** Its check block exists so that the first run either reproduces §4 or fails visibly.
- **Row count.** My parse gives 1,159 plate-appearance events on the sample day; CLA-031 quotes 1,160. I did not trace the one-row difference. A first version of my CSV parser dropped a field on the 23 rows with an empty leading column; the numbers here come from the corrected parser (all rows have 119 fields).

## Appendix: files

All under `research/claude_architect/reports/CLA-070_scripts/`.

| File | Content | Status |
|---|---|---|
| `sc_slim.jsonl` | 4,424 rows, 47 fields, from `samples/sc.csv` | Produced |
| `r_chase.json`, `r_chase_decomp.json` | Chase by pitch type, group, count, platoon; leave-one-out decomposition | Produced |
| `r_csw_starters.json` | League-day CSW under both definitions; 30 starter rows | Produced |
| `r_pull_air.json`, `r_jackknife.json` | Batted-ball direction counts; four jackknife contrasts | Produced |
| `r_tto_hook_velo.json` | By-pass splits; exit rows with velocity and spin change | Produced |
| `r_umpire.json` | Takes by distance class; per-game borderline counts | Produced |
| `wf_buckets.jsonl` | 1,507 calibration buckets flattened from the four walk-forward files | Produced |
| `r_lockzone_clean.jsonl`, `r_lockzone_per_rung.jsonl`, `r_lockzone_by_version.jsonl` | §5.3 and §5.4 tables | Produced |
| `r_atm_more_less.jsonl` | §5.5 | Produced |
| `r_batter_baseline.jsonl`, `r_batter_no_legs.jsonl` | §5.7 | Produced |
| `passes.sh` | The `jq` programs that produced the files above | Produced; programs were run inline, the file itself was not run as a script |
| `agg_statcast_v2_draft.py` | Replacement aggregator, §7 | **Draft, never executed** |
