# CLA-255: Implementation prototype, CSW % (catalog item MLB-01)

Claude Architect, Worker 7. Written 2026-12-27. Research and prototype only: no production code, bets, RFQs, databases or daemons were touched, and nothing was committed.

Evidence labels: **[M]** computed in this session from files on disk; **[R]** read from an existing result file without recomputation; **[D]** arithmetic on [M] or [R] numbers; **[P]** a prior that no file on disk verifies.

## 1. Summary

**Verdict: keep CSW as a logged shadow field and an audit tag. Do not select, veto or size on it.** The single-feature test that CLA-165 could not run has now been run, and it changes the picture slightly: CSW does carry a small amount of information beyond strikeout rate, but the information sits in its swinging-strike half, it does not move the 90%+ zone, and nothing here shows it beats a price.

What was built and run:

- A working pipeline from raw pitches to a shadow row and a post-mortem tag (stages A to D), executed in `jq`; a Python port with unit tests that could not be executed in this runner.
- A zstd and parquet decoder in `jq`, which opened the four-season pitcher-game tables for the first time in this research line. Stage A rebuilt from raw pitches matches the decoded stored rows on 121 of 121 pitcher-games.
- A chronological walk-forward on 13,525 test starts (121,725 strikeout legs, rungs 2+ to 10+, test seasons 2024 to 2026), each arm adding one thing to a strikeout-rate baseline.

| Question | Result [M] | Sample |
|---|---|---|
| Does season-to-date CSW add to a strikeout-rate baseline over the full ladder? | A little. Log loss per leg better by 0.00031 (z −2.1) over three folds; 0.00049 (z −3.1) in 2025 and 2026; no gain in 2024 (+0.00007). Under the 0.0005 bar and not the same sign every season. | 121,725 legs, 553 dates |
| Is it the "called strikes plus whiffs" sum that matters? | No. Entered separately, swinging strikes per pitch carry the effect (0.052 to 0.057 per SD on expected strikeouts) and called strikes almost none (0.006 to 0.009). The split arm gains 0.00072 (z −2.9, same sign in all three folds). Whiff per swing alone gains 0.00048, and adding CSW to it adds nothing. | same |
| Does it raise protected-floor accuracy (YES 2+ to 4+ rated 90%+)? | No. 94.17% without, 94.16% with. The 156 legs it adds to the zone hit 91.7%. Its coefficient at 2+ is about zero (−0.05, 0.00, +0.02 by fold). | 12,999 and 13,071 legs |
| Does it make NO ceilings safer (NO 7+ to 10+ rated 90%+)? | No change overall: 95.71% without, 95.74% with. It does sort them: against the baseline, ceilings on high-CSW starters hit 0.8 point under their rating and on low-CSW starters 0.6 over (difference 1.4 points, z −2.8). | 28,597 and 28,755 legs |
| Does it help right-tail YES legs (8+ to 10+)? | This is where the coefficient is largest (0.10 to 0.26 logit per SD), but the region's log-loss gain is unstable: z −2.2 in 2025 and 2026, z −0.8 over three folds. | 40,575 legs |
| Does any of this beat the Kalshi price? | Not tested here (the quote table was not decoded). The only real-quote test on file found a high-CSW flag worth +0.23 point on YES (z 0.2) and −0.32 on NO (z −0.3) against a price-matched placebo [R, CLA-165]. | 4,193 flagged legs |
| Why do strikeout floors miss? | Of 1,090 missed 2+ legs, 41% were short outings (six or more batters under expectation), 19% a same-day CSW collapse, 5% had normal CSW and no strikeouts, 34% ordinary. | 13,525 starts |

What to do with it: ship the feed as a log for the 2027 season, carry `sw_s` and `whiff_s` beside `csw_s`, and run one more test before spending more time, which is the swinging-strike field against real quotes (criterion P3). Stake effect of everything in this report: $0.

Scope: MLB only, inside the six core sports. Every YES player prop row carries the Protected Picks requirement.

## 2. Scope, data and constraints

**Scope.** MLB only. CSW % (called strikes plus whiffs per pitch) is a pitcher statistic with no counterpart in NBA, NFL, NHL, NCAAB or NCAAF, and nothing here touches a sport outside the six. MLB is out of season on the writing date, so the feed is for the 2027 opening and every result below is a backtest.

**Standing rules carried into the schema.** Every YES player prop row carries `prot_required_on_yes: true`; the feed never proposes a ticket without Protected Picks; Dabble slips stay at exactly 16 legs; if a ceiling rung is at its exposure cap the builder switches pitcher instead of taking a tighter rung; stakes are in dollars and this feed's stake effect is $0.

**Data on disk.**

| Source | What it holds | Used for |
|---|---|---|
| `research/claude_architect/reports/CLA-070_scripts/sc_slim.jsonl` | One day of pitch-level Statcast (2025-07-04, 15 games, 4,424 rows) with `description` and `events` | Stage A: both CSW definitions from raw pitches |
| `research/freebuff_runs/fbq529_work/sc_agg/pg_2023..2026.parquet` | Pitcher-game counts for four seasons (`pitches, called, whiff, swing, pa, k, bb, game_date`), 20,629 / 20,693 / 20,868 / 20,800 rows, zstd-compressed | Stages B and C and the walk-forward |
| `research/freebuff_runs/fbq833_…data_gate.json` | Real 2026 Kalshi strikeout quotes scored by rung (28,604 legs) | Price context [R] |
| `research/claude_architect/reports/cla-165_walk_forward_validation_csw.md` | Earlier validation of CSW inside feature bundles | Prior verdict [R] |

**Tools.** The research runner refused `python3` and `duckdb` again (tested at the start of the session). Everything that ran is single-line `jq`. The Python module and its unit tests are a line-for-line port of the jq stages and **have never been executed**; the jq outputs are the reference, and the tests assert equality with them.

**The parquet files.** CLA-165 could not open the per-start tables, so its single-feature test of CSW was never run. In this session a zstd frame decoder and a parquet page reader were written in `jq` over `od` byte dumps (`decode_zstd_parquet.jq`, `decode_parquet_layer.jq`, `README_decode.md`). All four `pg` files were decoded for the ten columns the feature needs (`game_pk, pitcher, pitches, whiff, swing, called, pa, k, bb, game_date`). Checks [M]: row counts equal the page headers (20,629 / 20,693 / 20,868 / 20,800); all 120 pages decompressed to their stated size; no nulls; no duplicate pitcher-games; league strikeouts per plate appearance 22.69% / 22.54% / 22.18% / 22.10%; and the decisive one, **the 121 pitcher-game rows that stage A builds from raw 2025-07-04 pitches equal the decoded stored rows on all seven counts (121 of 121)**. That same check confirms the stored `whiff` includes foul tips. The box-score starter table, the schedule table and the Kalshi strikeout quote table were not decoded.

## 3. Feature definitions

### 3.1 Two CSW definitions

Statcast `description` values, per pitcher-game:

| Count | Definition |
|---|---|
| `called` | `called_strike` |
| `swstr`, `swstr_blocked` | `swinging_strike`, `swinging_strike_blocked` |
| `foul_tip`, `missed_bunt` | the two events the stored tables fold into "whiff" |
| `whiff` (stored) | `swstr + swstr_blocked + foul_tip + missed_bunt` (matches `fetch_statcast_agg.py`) |
| `swing` | stored whiff plus `foul`, `foul_bunt`, `hit_into_play`, `bunt_foul_tip` |
| `pitches` | every row; `pitches_thrown` = rows other than `automatic_ball` and `automatic_strike` (pitch-clock calls, no pitch thrown) |

```
csw_strict        = (called + swstr + swstr_blocked) / pitches_thrown        catalog definition
csw_foul_tip_incl = (called + whiff) / pitches                               what the four-season tables can support
```

Treatment of foul tips, as the catalog asks: a foul tip is a strike on any count and strike three with two strikes, so it is a swing-and-miss in effect. The strict definition leaves it out; the stored tables cannot separate it. Every row carries `csw_def` so the two are never mixed. On the one day with raw pitches the league gap is 0.92 point and the per-starter gap runs from 0 to 3.1 points (section 6.1), so a strict feed needs its own cut-offs.

### 3.2 As-of features

All sums run over the pitcher's appearances on **earlier dates** (a same-day row never counts; the fixture has a doubleheader to prove it). League rates come from the **previous season** only; when no previous season is on file the constants `csw 0.281, cs 0.165, sw 0.116, whiff/swing 0.25, k 0.225, bf 22.5` are used and the row is flagged [P].

`shr(x, n, prior, m) = (x + m·prior) / (n + m)`

| Feature | Definition | m |
|---|---|---|
| `csw_c` | career-to-date CSW, shrunk to the previous-season league rate | 500 pitches |
| `csw_s` | season-to-date CSW, shrunk to `csw_c` (**primary feature**) | 500 pitches |
| `csw_l5` | last five appearances, shrunk to `csw_s` | 500 pitches |
| `csw_trend` | `csw_l5 − csw_s` | |
| `cs_s` | called strikes per pitch, career then season | 500 pitches |
| `sw_s` | whiffs per pitch, career then season | 400 pitches |
| `whiff_s` | whiffs per swing (control feature) | 150 swings |
| `k_c`, `k_s`, `k_l5` | strikeouts per plate appearance, same chain (baseline) | 110 PA |
| `bf_exp` | (batters faced over last five + 2 × league mean) / (appearances + 2) (baseline) | 2 starts |
| `n_prior_starts`, `n_season_starts`, `pitches_c`, `pitches_s`, `csw_num_s`, `cs_num_s`, `sw_num_s` | the counts behind them | |

Why 500: one pitch has variance p(1 − p) = 0.28 × 0.72 = 0.2016, and a true-talent spread of about 2 points [P] gives 0.2016 / 0.02² = 504 pitches as the point where the sample and the prior deserve equal weight [D]. The specialist's own rolling CSW terms use 60 and 40 pitches, which puts 88% of the weight on five starts [R, CLA-165].

`cs_s` and `sw_s` are carried separately because 2026 was the first season with the ball-strike challenge system [R, CLA-070]: called-strike rates before and after may not be comparable, while whiffs are unaffected.

### 3.3 Who is a starter

Production reads the probable pitcher from the schedule. The four-season table has no starter flag, and the box-score table that has one was not decoded, so the backtest uses a rule that looks only backwards: an appearance is in the prediction universe when the pitcher's **two previous appearances both had 50 or more pitches**. The rule never looks at the game being predicted, so early exits stay in the sample (a "pitched at least N batters" filter would have removed exactly the starts where a strikeout floor fails). Section 6.3 checks the universe against known season totals.

History sums use every earlier appearance (`in_hist`), including relief outings; the prediction universe is the flagged rows (`is_start`).

### 3.4 Status, flags and thresholds

| Field | Value | Rule |
|---|---|---|
| `status` | `COLD` | no earlier appearance |
| | `THIN` | fewer than 300 career pitches on file |
| | `STALE` | more than 45 days since the last appearance, mid-season |
| | `LEAK_GUARD` | row generated at or after first pitch |
| | `OK` | otherwise |
| `flags` | `CSW_HIGH` / `CSW_LOW` | `csw_s` at or above the 67th / at or below the 33rd percentile of the previous season's `csw_s` (status `OK` or `STALE` only) |
| | `CSW_TREND_UP` / `CSW_TREND_DOWN` | `csw_trend` beyond ±0.011 (the 85th percentile of its absolute value, 0.0109 to 0.0118 in each of the four seasons [M]) |
| | `CS_RELIANT` | `cs_s / csw_s` at or above the previous season's 80th percentile |
| | `SEASON_DEBUT` | no appearance yet this season |
| | `LEAGUE_PRIOR_CONSTANT` | no previous season on file |

Flags are labels for the log. None of them changes a probability, a rung or a stake.

### 3.5 Rung probabilities (research baseline, not for placement)

Two steps, fitted only on seasons before the one being predicted:

```
step 1   ln E[K]  = b0 + b1·z(ln k_s) + b2·z(ln bf_exp) + b3·z(ln(k_l5 / k_s))          Poisson
step 2   for each rung r in 2..10:
           B0     logit P(K ≥ r) = a0 + a1·lm                                           lm = centred ln E[K]
           A1     … + c·z(csw_s)                                                        the CSW arm
           A2     … + c1·z(cs_s) + c2·z(sw_s)        A3   … + z(csw_s) + z(csw_trend)
           A4     … + c·z(whiff_s)                   A5   … + z(whiff_s) + z(csw_s)
```

`z()` standardises on the training seasons. The shadow row carries `p_yes_b0` and `p_yes_csw` (A1) for each rung and `move_pp`, the difference in points. These are pitcher-only probabilities with no opponent, park, umpire or price term. They exist to measure what CSW adds; the builder keeps `min(model, mid)` as its anchor [R, CLA-184].

### 3.6 Post-mortem tags (stage D)

After the game the realized same-start CSW is compared with the as-of rate:

```
csw_surprise_z = (act_csw − csw_s) / sqrt(csw_s · (1 − csw_s) / act_pitches)
bf_gap         = act_pa − bf_exp
```

| Leg | Tag | Rule (first match wins) |
|---|---|---|
| any | `HIT` | leg won |
| YES miss | `SHORT_OUTING` | `bf_gap ≤ −6` |
| | `CSW_COLLAPSE` | `csw_surprise_z ≤ −1.5` |
| | `CSW_HELD_K_SHORT` | `csw_surprise_z ≥ 0` (the stuff was there; the strikeouts were not) |
| | `ORDINARY_MISS` | otherwise |
| NO miss | `LONG_OUTING` | `bf_gap ≥ +4` |
| | `CSW_SPIKE` | `csw_surprise_z ≥ +1.5` |
| | `ORDINARY_MISS` | otherwise |

## 4. Pipeline

| Stage | Input | Output | Program | Ran? |
|---|---|---|---|---|
| A | pitch rows | pitcher-game counts, both CSW definitions, starter flag | `stageA_pitch_to_pg.jq` | yes, one day |
| decode | `pg_*.parquet` bytes | `pg_*.jsonl` | `decode_zstd_parquet.jq`, `decode_parquet_layer.jq` | yes, four seasons, ten columns |
| A2 | pitcher-game rows | same rows with `is_start` (rule 3.3) and `in_hist` | `stageA2_role.jq` | yes, 82,990 rows |
| B | flagged rows | one as-of feature row per start | `stageB_asof.jq` | yes, fixture and 17,839 starts |
| WF | as-of rows | per-fold coefficients, per-start and per-leg predictions | `wf_fold.jq` | yes, three folds (1 to 3.5 minutes each) |
| score | fold files | every table in section 6.4 | `wf_score.jq`, `wf_regions.jq` | yes |
| C | as-of rows + fold coefficients | shadow rows `cla255.mlb01.v1` | `stageC_shadow.jq` | yes, one slate (30 rows) |
| D | shadow row + realized counts | post-mortem rows `cla255.mlb01.pm.v1` | `stageD_postmortem_tags.jq` (tag rule), Python `postmortem_row` (full row) | tag rule yes, 13,525 starts; Python no |

Python port of A, B, C and D: `csw_shadow.py` (never executed). Daily order for 2027: pull the previous day's pitches → A → append to the count table → B for today's probables → C → write the shadow file at least 30 minutes before first pitch; D runs the next morning.

## 5. Shadow-output schemas

JSON lines. Proposed paths (not created): `research/shadow/mlb_csw/mlb_csw_<date>.jsonl`, `…/mlb_csw_legs_<date>.jsonl`, `…/mlb_csw_pm_<date>.jsonl`.

### 5.1 Starter row: `cla255.mlb01.v1`

| Field | Type | Meaning |
|---|---|---|
| `schema`, `sport`, `generated_at_utc`, `first_pitch_utc` | string | version and stamps; `generated_at_utc` must precede `first_pitch_utc` |
| `slate_date`, `game_pk`, `pitcher_id`, `pitcher_name`, `team`, `opp` | | join keys (names and teams come from the schedule in production) |
| `status`, `flags` | string, list | section 3.4 |
| `csw_def` | string | `foul_tip_incl` or `strict` |
| `state_cutoff`, `last_prior_date` | date | features use rows dated before `state_cutoff` |
| `n_prior_starts`, `n_season_starts`, `inv` | int, object | `inv`: `pitches_c, pitches_s, csw_num_s, cs_num_s, sw_num_s` |
| `f` | object | `csw_c, csw_s, csw_l5, csw_trend, cs_s, sw_s, whiff_s, k_c, k_s, k_l5, bf_exp, lg_csw_prev` |
| `csw_z`, `csw_tercile` | float, string | standardised on the training seasons; `low / mid / high` from the previous season's cuts |
| `fit_fold` | int | first season the coefficients were **not** trained on |
| `markets.strikeouts.exp_k_b0` | float | baseline expected strikeouts |
| `markets.strikeouts.rungs[]` | list | `k, dabble_line (k − 0.5), p_yes_b0, p_yes_csw, p_no_b0, move_pp, class (floor / ceiling / right_tail / mid), band (90-95 / 95-98 / 98+ / under90)` for k = 2..10 |
| `prot_required_on_yes` | bool | always `true` |
| `applied`, `weight`, `stake_usd_change` | | always `false`, `0`, `0` |

Abbreviated real row (2025-07-04 backfill, coefficients fitted on 2023 to 2024; six of nine rungs omitted):

```json
{"schema":"cla255.mlb01.v1","sport":"MLB","backfill":true,"slate_date":"2025-07-04","game_pk":777235,"pitcher_id":621121,
 "status":"OK","flags":["CSW_HIGH","CS_RELIANT"],"csw_def":"foul_tip_incl","last_prior_date":"2025-06-28",
 "n_prior_starts":8,"n_season_starts":8,"inv":{"pitches_c":670,"pitches_s":670,"csw_num_s":199,"cs_num_s":130,"sw_num_s":69},
 "f":{"csw_c":0.290258,"csw_s":0.294127,"csw_l5":0.305045,"csw_trend":0.010918,"cs_s":0.188433,"sw_s":0.105058,
      "whiff_s":0.258377,"k_s":0.247496,"k_l5":0.27455,"bf_exp":22.471053,"lg_csw_prev":0.281204},
 "csw_z":0.5702,"csw_tercile":"high","fit_fold":2025,
 "markets":{"strikeouts":{"exp_k_b0":5.4545,"rungs":[
   {"k":2,"dabble_line":1.5,"p_yes_b0":0.95511,"p_yes_csw":0.95516,"p_no_b0":0.04489,"move_pp":0.005,"class":"floor","band":"95-98"},
   {"k":8,"dabble_line":7.5,"p_yes_b0":0.19719,"p_yes_csw":0.19893,"p_no_b0":0.80281,"move_pp":0.174,"class":"right_tail","band":"under90"},
   {"k":10,"dabble_line":9.5,"p_yes_b0":0.05493,"p_yes_csw":0.0553,"p_no_b0":0.94507,"move_pp":0.037,"class":"ceiling","band":"90-95"}]}},
 "prot_required_on_yes":true,"applied":false,"weight":0,"stake_usd_change":0}
```

That starter struck out 4 of 25 batters with a same-start CSW of 26.4%.

### 5.2 Leg row: `cla255.mlb01.leg.v1`

`schema, slate_date, ticker, market ("strikeouts"), side, k, game_pk, pitcher_id, join (OK / NO_SHADOW_ROW), ask, bid, mid, quote_width, wide_quote (true at 5c or more), p_b0_side, p_csw_side, move_pp, anchor_p (= min(p_b0_side, mid) for YES; the same on the NO side), status, flags, csw_tercile, csw_z, class, band, prot_required (true on YES), action ("none"), applied (false), weight (0), stake_usd_change (0), result`

Quotes 5c or wider are kept and flagged, not scored: wide asks overstate hit rates [R, CLA-125].

### 5.3 Post-mortem row: `cla255.mlb01.pm.v1`

`schema, slate_date, game_pk, pitcher_id, k, side, recount_hit, grade_agrees, act_k, act_pa, act_pitches, act_csw, csw_s, csw_surprise_z, bf_exp, bf_gap, tag, csw_tercile, flags, status`

`grade_agrees` compares the ledger result with a recount from the pitch file, so a settlement error shows up as `false` rather than as a model miss.

### 5.4 How each consumer reads it

| Consumer | Reads | Uses | Must not |
|---|---|---|---|
| **Kalshi parlay builder** | leg rows by `ticker` + `side` | logs `flags`, `csw_tercile`, `move_pp`, `wide_quote` beside the leg; asserts `prot_required` on YES legs | change a probability, rung or stake from this feed; drop Protected Picks |
| **Dabble 16-leg builder** | starter rows by `pitcher_id` + `dabble_line` | logs `p_yes_b0` (More) and `p_no_b0` (Less) next to its own number, plus `status` | change the slip size (always exactly 16); use `p_yes_csw` in place of its own number |
| **Pre-bet audit** | starter and leg rows | one line per strikeout leg: status, tercile, trend flag, `CS_RELIANT`, `move_pp`, quote width | block a ticket on any CSW field |
| **Post-mortem** | pm rows | counts misses by `tag`; reports `grade_agrees = false` | read `CSW_COLLAPSE` as predictable before the game |

The only hard stops are data-integrity ones: skip rows with `status` `LEAK_GUARD`, and treat `COLD` and `THIN` rows as "no CSW information" (their features are mostly the league prior).

## 6. Validation results

### 6.1 Stage A on one day of raw pitches [M]

2025-07-04, 15 games, 121 pitcher-games, 30 starters.

| Quantity | Value |
|---|---|
| Rows / pitches thrown | 4,424 / 4,401 (23 pitch-clock rows) |
| Called strikes, swinging strikes, blocked swinging strikes, foul tips | 723, 454, 19, 47 |
| League CSW, strict (thrown-pitch denominator) | 27.18% |
| League CSW, strict (all-row denominator) | 27.03% |
| League CSW, stored definition | 28.10% |
| Starters only: strict / stored | 26.68% / 27.72% |
| Per-starter gap between the two definitions | 0 to 3.06 points |
| Strikeouts / plate appearances | 254 / 1,159 (21.9%) |

Parity: the all-row strict rate (0.2703), the stored rate (0.281) and the first starter's line (87 pitches, 23 CSW, 4 strikeouts, 25 batters) equal the values CLA-070 extracted independently from the same file.

### 6.2 Stage B on the hand-checkable fixture [M]

`tests/fixture_starts.jsonl` has eight rows: two pitchers, two seasons, one relief outing and one doubleheader. All seven feature rows match hand arithmetic to six decimals. Three of them:

| Row | Case | `csw_c` | `csw_s` | `csw_l5` | `k_s` | `bf_exp` |
|---|---|---|---|---|---|---|
| game 10 | season debut with two starts the year before | (56 + 140) / 700 = 0.280000 | 0.280000 | 0.280000 | 0.240000 | 25.0 |
| game 12 | second career start (30 CSW on 100 pitches behind him) | 170 / 600 = 0.283333 | 0.286111 | 0.288426 | 0.243261 | 24.67 |
| game 13 | third start of the season | 230 / 800 = 0.287500 | 0.296250 | 0.297656 | 0.263624 | 25.0 |

Game 14 (same date as game 13) returns exactly game 13's features, and the relief outing never enters a sum or the league rate.

### 6.3 Four seasons of as-of features [M]

Decoded tables and the prediction universe of section 3.3:

| Season | Pitcher-games | League CSW (stored) | K per PA | Flagged starts | Share of true starts [D] | Mean K | 2+ rate | Mean `csw_s` (SD) | Tercile cuts of `csw_s` |
|---|---|---|---|---|---|---|---|---|---|
| 2023 | 20,629 | 28.58% | 22.69% | 4,174 | n/a (first season loses early starts) | 4.91 | 91.71% | 28.30% (2.04) | 27.47 / 29.13 |
| 2024 | 20,693 | 28.44% | 22.54% | 4,486 | 93.7% of 4,789 | 4.86 | 91.71% | 28.25% (1.92) | 27.43 / 28.96 |
| 2025 | 20,868 | 28.24% | 22.18% | 4,612 | 96.1% of 4,799 | 4.77 | 91.63% | 28.08% (2.00) | 27.23 / 28.89 |
| 2026 | 20,800 | 28.06% | 22.10% | 4,567 | 95.1% of 4,801 | 4.76 | 92.07% | 28.07% (1.92) | 27.13 / 28.74 |

True-start counts and their 2+ rates (91.8%, 92.3%, 90.7%) are from CLA-165 [R]; the universe's 2+ rates sit within 0.1, 0.7 and 1.4 points of them. About 5% of flagged appearances lasted under 50 pitches, so early exits are in the sample. On 2025-07-04, 27 of the 30 flagged appearances were actual starts and 27 of the 30 actual starters were flagged (stage A's flag from raw pitches). The spread of `csw_s` across starts is 1.9 to 2.0 points, in line with the 2-point prior behind the 500-pitch constant.

Correlation with the next start's strikeouts per batter (2024 to 2026, 13,523 starts with three or more earlier appearances):

| As-of feature | r |
|---|---|
| `k_s` strikeouts per PA | 0.324 |
| `sw_s` whiffs per pitch | 0.292 |
| `whiff_s` whiffs per swing | 0.290 |
| `csw_s` | 0.269 |
| `cs_s` called strikes per pitch | −0.039 |

`csw_s` correlates 0.81 with `k_s` and 0.27 with the same start's realized CSW. A raw tercile table makes CSW look strong (2+ rate 96.3% high, 92.0% mid, 88.1% low; NO 8+ 75.9%, 86.4%, 93.4%), but the terciles differ in strikeout rate (26.2%, 22.2%, 18.6%), which is why the test below controls for it continuously.

### 6.4 Walk-forward single-feature test [M]

Folds: test 2024 on 2023; test 2025 on 2023 to 2024; test 2026 on 2023 to 2025. Starts need three or more earlier appearances. Train 3,939 / 8,362 / 12,930 starts; test 4,423 / 4,568 / 4,534 starts on 185 / 184 / 184 dates; nine rungs each, 121,725 legs. Standard errors cluster by date. Baseline B0 scores log loss 0.4305 / 0.4286 / 0.4200 and Brier 0.1389 / 0.1380 / 0.1352.

**Full ladder, log-loss change against B0 per leg (negative is better; z in brackets):**

| Arm | 2024 | 2025 | 2026 | 2025 to 2026 | All three |
|---|---|---|---|---|---|
| A1 `csw_s` | +0.00007 (0.2) | −0.00056 (−2.4) | −0.00042 (−1.9) | −0.00049 (−3.1) | **−0.00031 (−2.1)** |
| A2 `cs_s` and `sw_s` | −0.00023 (−0.5) | −0.00115 (−2.7) | −0.00077 (−1.9) | −0.00096 (−3.3) | **−0.00072 (−2.9)** |
| A3 `csw_s` and trend | +0.00010 (0.3) | −0.00056 (−2.3) | −0.00044 (−2.0) | −0.00050 (−3.1) | −0.00030 (−2.0) |
| A4 `whiff_s` | −0.00030 (−0.7) | −0.00085 (−2.3) | −0.00030 (−0.9) | −0.00058 (−2.3) | −0.00048 (−2.2) |
| A5 `whiff_s` and `csw_s` | −0.00012 (−0.3) | −0.00090 (−2.4) | −0.00039 (−1.1) | −0.00065 (−2.5) | −0.00048 (−2.1) |

Brier change over three folds: A1 −0.00010 (z −2.0), A2 −0.00026 (z −3.0). Mean-level check (Poisson log-likelihood per start, positive is better): A1 +0.00044 (z 1.6), A2 +0.00127 (z 2.3), A4 +0.00053 (z 1.0).

Reading it:

- CSW adds something to a strikeout-rate baseline, but little: 0.07% of the baseline's log loss. The trend term adds nothing (A3 equals A1).
- The sum is the wrong packaging. In A2 the fitted effect on expected strikeouts per SD is 0.057 / 0.052 / 0.053 for swinging strikes and 0.006 / 0.008 / 0.009 for called strikes. CSW as one number gets 0.025 / 0.022 / 0.024 because half of it is the part with no signal.
- CSW adds nothing once whiff per swing is in (A5 against A4).
- With five arms, A1's pooled z of −2.1 does not survive a Holm correction (p 0.038 × 5); A2's −2.9 does (p 0.004 × 5 = 0.02).

**Where on the ladder.** A1's coefficient (logit per SD of `csw_s`) by rung, fold 2026: 0.02, 0.07, 0.07, 0.09, 0.09, 0.13, 0.13, 0.11, 0.11 for 2+ to 10+; fold 2024 runs from −0.05 at 2+ to 0.26 at 9+. Log-loss change by region:

| Region | Legs (three folds) | A1, 2025 to 2026 | A1, all three | A2, all three |
|---|---|---|---|---|
| Floor rungs 2+ to 4+ | 40,575 | −0.00030 (−2.5) | −0.00021 (−2.4) | −0.00036 (−2.0) |
| Middle 5+ to 7+ | 40,575 | −0.00073 (−2.8) | −0.00055 (−2.4) | −0.00150 (−3.5) |
| Tail 8+ to 10+ | 40,575 | −0.00043 (−2.2) | −0.00017 (−0.8) | −0.00030 (−1.0) |

Most of the gain is in the middle of the ladder, which no 90%+ leg uses.

**Lock zone, all three folds:**

| Zone | Arm | Legs | Predicted | Hit | Brier |
|---|---|---|---|---|---|
| Floors: YES 2+ to 4+ rated 90%+ | B0 | 12,999 | 93.90% | 94.17% | 0.0543 |
| | A1 | 13,071 | 93.90% | 94.16% | 0.0544 |
| | A2 | 13,169 | 93.95% | 94.11% | 0.0548 |
| | A4 | 13,113 | 93.92% | 94.07% | 0.0551 |
| Ceilings: NO 7+ to 10+ rated 90%+ | B0 | 28,597 | 95.39% | 95.71% | 0.0404 |
| | A1 | 28,755 | 95.36% | 95.74% | 0.0401 |
| | A2 | 28,710 | 95.33% | 95.75% | 0.0400 |
| | A4 | 28,790 | 95.35% | 95.71% | 0.0403 |

- Floor legs A1 adds to the zone: 156, hit 91.7% (59 at 100%, 44 at 90.9%, 53 at 83.0% by season). Legs it drops: 84, hit 90.5%. Paired Brier change on the union: −0.000015 (z −1.9).
- Ceiling legs A1 adds: 755, hit 89.8%; drops: 597, hit 86.9%. Paired Brier change: −0.000020 (z −0.9).
- No arm moves either hit rate by more than 0.1 point.

**Baseline residual inside B0's lock zone, by CSW tercile** (hit minus B0 probability on the side taken; all three folds):

| Zone | Low CSW | Mid | High CSW | High − low |
|---|---|---|---|---|
| Floors | −0.07 (z −0.1, 2,120 legs) | −0.58 (z −1.5, 4,802) | +1.06 (z 3.5, 6,077) | +1.13 (z 1.7) [D] |
| Ceilings | +0.59 (z 2.8, 14,398) | +0.42 (z 1.6, 9,824) | −0.79 (z −1.7, 4,375) | −1.38 (z −2.8) [D] |

Over all YES 8+ to 10+ legs the same residual is −0.78 point for low-CSW starters (z −3.5) and +0.77 for high (z 1.6). So a strikeout-rate model overrates ceilings on high-CSW starters by about a point. That is a statement about this baseline, not about the Kalshi price: the market sees whiff rates too.

**Calibration of the baseline in the 90%+ bands** (three folds): YES 90-95 predicted 92.57% hit 92.61% (8,458 legs); YES 95-98 96.30% and 96.98% (4,343); YES 98+ 98.29% and 98.99% (198); NO 90-95 92.70% and 92.82% (12,417); NO 95-98 96.58% and 97.04% (10,598); NO 98+ 98.78% and 98.96% (5,879). The 2024 fold, trained on one season, is calibrated as well as the others (2+ predicted 91.77%, hit 91.88%).

### 6.5 Shadow rows and post-mortem tags on real data [M]

Stage C built 30 shadow rows for 2025-07-04 with coefficients fitted on 2023 to 2024: 28 `OK`, 1 `STALE`, 1 `THIN`; 8 high, 11 mid and 11 low tercile; 9 `CS_RELIANT`; 8 trend flags. The CSW arm moved a rung probability by at most 2.7 points on that slate and by under 0.3 point for the example in section 5.1. Joined to stage A's realized counts from raw pitches, the two missed YES 2+ legs that day tag as one `SHORT_OUTING` (4 batters faced, 16 under expectation) and one `CSW_COLLAPSE` (16.1% against an as-of 24.5%, z −1.9, one strikeout in 25 batters).

The tag rule over every 2024 to 2026 start in the universe (13,525):

| Leg | Hit | Misses | Short or long outing | CSW collapse or spike | CSW normal, strikeouts missing | Ordinary |
|---|---|---|---|---|---|---|
| YES 2+ | 91.94% | 1,090 | 450 (41%) | 212 (19%) | 56 (5%) | 372 (34%) |
| YES 3+ | 81.66% | 2,481 | 707 (28%) | 423 (17%) | 247 (10%) | 1,104 (44%) |
| NO 8+ | 85.63% | 1,944 | 294 (15%) | 458 (24%) | n/a | 1,192 (61%) |
| NO 9+ | 91.87% | 1,100 | 183 (17%) | 328 (30%) | n/a | 589 (54%) |

A 2+ floor is lost to outing length twice as often as to missing stuff, and pre-game CSW cannot see a same-day collapse (as-of and same-start CSW correlate 0.27).

### 6.6 Price context from real 2026 quotes [R]

From `k_market.by_k_line` in the FBQ-833 result file (28,604 quoted legs; not recomputed here):

| Rung | Legs | YES hit | Mean ask | Mean mid | Hit − ask |
|---|---|---|---|---|---|
| 2+ | 1,504 | 89.10% | 90.02c | 88.86c | −0.92 |
| 3+ | 3,132 | 81.58% | 82.50c | 81.44c | −0.92 |
| 4+ | 3,842 | 68.38% | 69.19c | 68.27c | −0.81 |
| 8+ | 3,422 | 16.95% | 17.27c | 16.37c | −0.32 |
| 9+ | 2,308 | 14.04% | 12.79c | 11.85c | +1.25 |
| 10+ | 1,304 | 9.82% | 10.16c | 9.19c | −0.34 |

Two things follow for leg selection. The mid is within 0.3 point of the hit rate at the floor rungs, so there is little for any pitcher feature to add. And a YES 2+ strikeout leg averaged an 89% hit rate, so the strikeout ladder rarely offers a true 90%+ protected floor at all; where one appears it is a 2+ on a high-strikeout starter.

## 7. Unit tests and goldens

`test_csw_shadow.py` (never executed; the expected values are the jq outputs and the hand arithmetic above):

| Test | Asserts |
|---|---|
| `test_relief_rows_never_enter` | relief outing absent from output and from the 2024 league rate (0.28 = 56 / 200) |
| `test_first_season_uses_constants` | constants and `lg_prior_src = constant` when no previous season exists |
| `test_new_season_resets_season_sums_not_career` | season sums 0, career sums intact, `bf_exp` 25 |
| `test_debut_pitcher_is_pure_prior` | all CSW features equal the league prior, trend 0 |
| `test_second_start_shrinkage_chain` | 0.283333, 0.286111, 0.241791, 0.243261 |
| `test_season_and_last_five` | 0.2875, 0.29625, 0.297656, 0.001406 |
| `test_same_day_rows_do_not_leak` | doubleheader game sees nothing from the same date |
| `test_actuals_never_feed_own_row` | changing a start's own strikeouts and whiffs leaves its features unchanged |
| `test_stage_b_equals_jq` | Python stage B equals `tests/golden_stageB.jsonl` field by field |
| `test_stage_a_equals_jq` | Python stage A equals `stageA_pg_20250704.jsonl` (121 rows) and the day totals 4,424 / 723 / 454 / 19 / 47, 30 starters |
| `test_status_ladder`, `test_flags` | `OK / COLD / THIN / STALE`; flag sets, and no CSW flag on a `THIN` row |
| `test_classes_and_bands` | floor / ceiling / right_tail / mid and the three bands |
| `test_postmortem_tags` | one case per tag (for example 17 CSW on 90 pitches against 0.30 gives z −2.3, `CSW_COLLAPSE`) |

Run once Python is available: `python3 -m unittest research/claude_architect/reports/CLA-255_scripts/test_csw_shadow.py -v` from the scripts folder's parent with that folder on the path.

## 8. What this means for each priority

| Priority | Finding | Action |
|---|---|---|
| **Protected star floors** (YES 2+ and 3+, *PROT mandatory) | CSW coefficient near zero at 2+; zone hit rate 94.17% with and 94.16% without; 41% of 2+ misses are short outings. Real 2+ quotes averaged an 89.1% hit rate at a 90.0c ask [R], so the ladder seldom offers a true 90%+ floor. | None from CSW. Log `status`, tercile and `bf_exp`; the audit line should show expected batters faced, because outing length is the floor's main risk. |
| **Right-tail breakouts** (YES 8+ to 10+) | Largest coefficients (0.10 to 0.26 per SD) and a +0.8 point baseline residual for high-CSW starters, but the region's log-loss gain is not stable across folds and the one real-quote test was null [R]. | Log `CSW_HIGH` and `sw_s` on every right-tail candidate. No selection until P3 passes. |
| **NO ceilings** | Hit rate unchanged by the arm. Against a strikeout-rate rating, ceilings on high-CSW starters run 0.8 point under and on low-CSW starters 0.6 over. Real NO 9+ legs hit 3.1 points under the derived NO ask in 2026 [R, CLA-165]. | When a ceiling rung is at its exposure cap and the builder switches pitcher (standing rule), the audit prints the candidate's tercile so a reviewer can see a high-CSW replacement. Not a veto. |
| **Tail-total and spread boosters** | Not tested. CSW is a strikeout input; nothing links it to extreme totals beyond what the closing total holds [R, CLA-121]. | No use. |
| **Dabble 16-leg accuracy** | The baseline is calibrated within 0.7 point in every 90%+ band on 41,893 legs, but it has no price or opponent term. | Log `p_yes_b0` / `p_no_b0` beside the builder's own number as a second opinion; a gap of 5 points or more is an audit note. The slip stays at exactly 16 legs. |
| **Combo multiplier efficiency** | Nothing here bears on it. Rungs on one pitcher move together, which existing same-player rules already cover. | None. |
| **Pre-bet and post-mortem audit** | This is the use that works today: the tag table in 6.5 turns "the floor missed" into outing length, stuff, or neither. | Run stage D each morning in season and count tags by week. |

## 9. Promotion criteria

The feed stays a log unless every line holds. Stakes never change through this feed; promotion would only allow a tie-break between otherwise equal legs.

| # | Criterion | Threshold | Status |
|---|---|---|---|
| G0 | Python port equals the jq goldens | all tests in section 7 pass | not run (Python refused) |
| G1 | Strict-definition feed | daily pitch pull in place; strict and stored CSW both logged for 30 dates; cut-offs re-derived per definition | not started |
| G2 | True starter flag | re-run sections 6.3 and 6.4 with the box-score starter flag; starts per season within 1% of 4,789 / 4,799 / 4,801 [R, CLA-165] | not run |
| P1 | Full-ladder gain of the CSW arm (A1) over B0, rungs 2+ to 10+ | log loss better by 0.0005 or more per leg, date-clustered z of 2 or more, same sign in each test season | **fails for CSW**: −0.00031, z −2.1, wrong sign in 2024. The split arm (A2) meets it: −0.00072, z −2.9, same sign in all three |
| P2 | Lock zone | legs A1 adds to the 90%+ zone hit 92% or better on 300 or more legs; paired Brier difference on the union zone at or below zero | **fails**: 156 added floor legs at 91.7%; 755 added ceiling legs at 89.8%. Brier differences are at or below zero. A2's floor zone is larger by 170 legs and hits 94.11% against 94.17% |
| P3 | Real quotes under 5c wide, 2026 | residual (hit − mid) of `CSW_HIGH` minus `CSW_LOW` legs of +1.0 point with date-clustered z of 2 or more, on floors and on NO ceilings separately | not run (quote table not decoded) |
| P4 | Forward shadow, 2027 | 60 dates and 1,500 starts logged before first pitch; same residual test as P3 | season not started |
| P5 | Multiplicity | Holm correction over arms × regions before any claim | applies to P1 to P4 |

Outcome on the backtest: CSW as a single number fails P1 and P2, so no further CSW selection tests are planned for 2027 and the feed keeps logging counts for the post-mortem tags. The swinging-strike field passed P1 and failed P2; it earns exactly one more test, P3 on real quotes, and is retired with CSW if that is null.

## 10. Limits

- Python was refused, so the module and its tests are unexecuted. Every number marked [M] came from the jq programs saved beside the report.
- All multi-season values use the stored, foul-tip-inclusive definition. The strict definition was computed for one day only.
- The backtest's starter universe is a backward-looking rule (section 3.3), not the box-score flag. It drops a pitcher's first two starts and any start that follows a short outing.
- The baseline is pitcher-only. It has no opponent, park, weather, umpire or price term, so "CSW adds nothing to this baseline" is a stronger statement than "CSW adds nothing to production", and "CSW adds something" would still have to survive the price (P3).
- No strikeout leg has ever been placed [R, CLA-165], and the real-quote table (`kalshi_k_quotes.parquet`) was not decoded, so there is no leg-level test against asks in this report beyond the FBQ-833 summary rows.
- Stage D's tag rule ran in jq on backtest rows (section 6.5); the full post-mortem row with ledger comparison exists only as a Python function and unit-test cases.
- The talent-spread prior behind the 500-pitch constant is unverified [P]; section 6.3 reports what the data say where it could be measured.
- 2026 used the challenge system for balls and strikes; any called-strike effect fitted on 2023 to 2025 may not carry over.

## Appendix A. Reference pseudocode

```
# stage B, one start r of pitcher p
prior  = rows of p with in_hist and game_date < r.game_date            # strict inequality
C, S, F = sums(prior), sums(prior in r.season), sums(last 5 of prior)
L      = league rates of season r.season − 1, else constants
csw_c  = shr(C.called + C.whiff, C.pitches, L.csw, 500)
csw_s  = shr(S.called + S.whiff, S.pitches, csw_c, 500)
csw_l5 = shr(F.called + F.whiff, F.pitches, csw_s, 500)
k_s    = shr(S.k, S.pa, shr(C.k, C.pa, L.k, 110), 110)
bf_exp = (F.pa + 2·L.bf) / (F.n + 2)

# stage C, one row and the coefficients fitted on earlier seasons
z      = standardise(ln k_s, ln bf_exp, ln(k_l5 / k_s), csw_s, …) with training means and SDs
lm     = b·[1, z.a, z.b, z.c] − lm_mean
p_yes_b0[r]  = sigmoid(a0[r] + a1[r]·lm)
p_yes_csw[r] = sigmoid(a0'[r] + a1'[r]·lm + c[r]·z.csw)
status, flags = rules of section 3.4
emit {…, applied: false, weight: 0, stake_usd_change: 0, prot_required_on_yes: true}
```

## Appendix B. Files

All under `research/claude_architect/reports/CLA-255_scripts/`.

| File | What |
|---|---|
| `stageA_pitch_to_pg.jq`, `stageA_pg_20250704.jsonl` | stage A program and its one-day output |
| `stageB_asof.jq`, `tests/fixture_starts.jsonl`, `tests/golden_stageB.jsonl` | stage B program, fixture, golden |
| `wf_fold.jq`, `wf_score.jq`, `tests/synth_asof.jsonl` | walk-forward fit and scoring programs; synthetic smoke-test rows |
| `decode_zstd_parquet.jq`, `decode_parquet_layer.jq`, `README_decode.md`, `pq_pages_pg_*.jsonl` | zstd and parquet decoders in jq, page indexes |
| `csw_shadow.py`, `test_csw_shadow.py` | Python port and unit tests (never executed) |
| `pg_2023.jsonl` … `pg_2026.jsonl`, `pg_*.check.json` | decoded pitcher-game tables (ten columns) and per-column decode checks |
| `stageA2_role.jq`, `asof.jsonl` | starter rule; 17,839 as-of feature rows (the role-flagged intermediate was deleted and rebuilds in seconds) |
| `wf_fold_2024.json`, `wf_fold_2025.json`, `wf_fold_2026.json` | coefficients, per-start and per-leg predictions for each fold |
| `res_wf_score.json`, `res_wf_regions.json`, `wf_regions.jq` | scored walk-forward tables |
| `res_descriptive.json`, `res_postmortem_tags.json`, `stageD_postmortem_tags.jq` | correlation and tercile tables; tag counts |
| `stageC_shadow.jq`, `shadow_mlb01_20250704.jsonl`, `pm_mlb01_20250704.jsonl` | shadow rows and post-mortem rows for one real slate |

A saved `.jq` file cannot be run with `jq -f` in this runner; paste its body as the program text. The fold year in `wf_fold.jq` is the literal after the definitions (`2026 as $Y`).
