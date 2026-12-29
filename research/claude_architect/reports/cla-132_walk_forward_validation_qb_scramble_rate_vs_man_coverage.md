# CLA-132: Walk-Forward Validation of QB Scramble Rate vs Man Coverage

Claude Architect, Worker 5. Written December 26, 2026 (PT). Research only: nothing here touches production code,
databases, orders or RFQs. Catalog entry tested: NFL-06 in `research/discovery/niche_micro_stats_catalog.md`.

## 1. Verdict

**Reject. Do not promote "QB scramble rate vs man coverage" into any probability, gate or veto.** Keep the
quarterback's scramble rate as a zero-weight shadow field only. No stake changes: $0 added to or removed from any
ticket.

The reasons, in order of weight:

1. **The defence side of the matchup does not persist.** A defence's opponent-adjusted scramble allowance over its
   last 8 games correlates 0.023 with what it allows in the next game (3,027 QB starts, 2020–2026). The
   quarterback's own scramble rate correlates 0.47. Whatever man coverage does to scrambling has to show up in what
   a defence allows; that quantity carries almost no forward information.
2. **Adding the feature does not improve walk-forward accuracy on QB rushing rungs.** Over five test seasons
   (2022–2026; 18,768 rung outcomes from 2,346 starts) the Brier score is 0.1297 for the base ladder, 0.1297 with
   scramble rate, and 0.1300 with scramble rate, defence index and their interaction (change +0.00023, standard
   error 0.00028, clustered by week). Log loss and calibration error also get slightly worse.
3. **It does not sort 90%+ legs.** Floors the add-on would drop from the 90% list hit 91.2% (34 legs), the same as
   the ones it keeps (91.1%, 237 legs). NO ceilings it would drop hit 90.4% (104), against 89.8% for those it would
   add (137).
4. **The one earlier study that used the real man/zone labels found nothing against closing prices.** I re-read its
   result file: the scramble × man cell misses by +1.5 points with a standard error of 2.7 (two folds pooled), and
   none of its 138 tests survives a multiple-testing correction.
5. **QB passing floors and tail totals show no scramble-matchup effect** from the defence side.

Two things turned up that are worth a separate look, neither of which is the man-coverage matchup:

- High-scramble quarterbacks leave games early about three times as often as low-scramble ones (3.2% of starts
  against 1.1%). That is a floor risk the box-score models do not carry.
- Total floors (14, 17 and 21 points under the closing total) hit 94.7% when the two starters' combined rushing
  average is in the top third, against 91.6% otherwise (383 and 630 games). It holds in four of five seasons but a
  walk-forward bonus did not improve Brier significantly.

**What this run could and could not test.** The exact feature needs play-level man/zone labels. On disk they exist
only in `research/nfl_specialist/ns9_cos028/raw/pbp_participation_{2023,2024,2025}.parquet`, and the play-by-play is
gzip-compressed. This runner refused Python, DuckDB and gzip, so I could not read either. I therefore (a) built a
label-free scramble count that I validated against two independent sources, (b) tested the defence side through
what defences actually allow, which contains the man-coverage effect plus everything else, and (c) relied on the
earlier Freebuff study for the true-label result. The man/zone split itself was **not** recomputed here. Section 12
says what evidence would reopen the question.

## 2. Headline numbers

| Question | Measure | Result | n |
|---|---|---|---|
| Does QB scramble rate persist? | correlation, last-8 rate vs next game | 0.466 | 3,155 starts |
| Does defence scramble allowance persist? | correlation, last-8 index vs next game | 0.023 | 3,027 starts |
| Does the add-on help QB rushing rungs? | Brier, base → +scramble → +scramble, defence, interaction | 0.1297 → 0.1297 → 0.1300 | 18,768 rungs |
| ...at 90%+ floors | Brier change (SE) | +0.00021 (0.00048) | 271 rungs |
| ...at 90%+ NO ceilings | Brier change (SE) | +0.00002 (0.00003) | 7,384 rungs |
| Interaction coefficient, all data | log-odds per SD × SD | +0.001 | 25,240 rungs |
| Defence index, score test | t, week-clustered | +0.98 | 18,768 rungs |
| Scramble × defence, score test | t, week-clustered | +0.25 | 18,768 rungs |
| True labels vs closing price (earlier study) | scramble × man residual, pooled (SE) | +0.015 (0.027) | 912 rows, 2 folds |
| QB passing floors rated 90%+ | hit rate, high scramble × leaky defence vs all | 98.8% vs 97.3% | 84 vs 818 |
| Kalshi Week 16 QB ladder | mean gap to market mid, base vs add-on | 5.4 vs 5.9 points | 96 quotes, 17 QBs |

## 3. Data and what was readable

| Source | Path | Use | Readable here |
|---|---|---|---|
| Weekly player stats 2020–2026 (through Week 16 Thursday/Friday games) | `CLA-066_scripts/pg.jsonl` (from `data/raw/nfl_week_*.csv`) | attempts, sacks, carries, rushing and passing yards per QB-game | yes |
| Team dropbacks per game | `data/raw/nfl_v2/v3/pbp_teams.csv` (`qb_dropback`) | scramble twin | yes |
| Game lines | `CLA-081_scripts/gm.jsonl` | spread, total | yes |
| QB passing floor panel with walk-forward baseline | `CLA-105_scripts/fl105.jsonl` | passing floors | yes |
| Tail-total and alternate-spread legs with walk-forward baseline | `CLA-105_scripts/nfl_legs105.jsonl` | boosters | yes |
| PFF passing snapshot, Dec 26 2026 | `data/_guardian_paid_feeds/pff/2026-12-26/passing_summary.csv` | validation only (one snapshot; never a feature) | yes |
| ESPN play text, Week 14 2026 | `data/_guardian_backfill/2026-12-1{0,5}/…/nfl_summary/*.json` (15 games) | validation only | yes |
| Kalshi QB rushing ladder, one snapshot | `CLA-108_scripts/kx16.jsonl` | priced-in check | yes |
| Earlier true-label study | `research/freebuff_runs/fbq521_nfl_qb_scramble_rush_yds_attd_blitz_man_coverage.json` | man/zone evidence | yes |
| Play-by-play with `qb_scramble` | `…/ns9_cos028/raw/play_by_play_*.csv.gz` | exact scramble flag | **no** (gzip refused) |
| Participation with `defense_man_zone_type` | `…/ns9_cos028/raw/pbp_participation_2023–2025.parquet` | man/zone labels | **no** (Python, DuckDB refused) |

All arithmetic was done with inline `jq`. Programs and extracts are in
`research/claude_architect/reports/CLA-132_scripts/` (see its `README.md`).

## 4. Feature definitions

All features use only games strictly before the one being predicted. The order key is `season × 100 + week`. A
window is the last 8 qualifying games from the current or previous season; at least 4 are required.

**Scramble twin.** nflverse counts a dropback as a pass attempt, a sack or a scramble. So for each team-game

```
scrambles_team = qb_dropback (pbp_teams.csv) − team pass attempts − team sacks      (floored at 0)
scrambles_qb   = scrambles_team × (QB attempts + sacks) / (team attempts + sacks)
dropbacks_qb   = attempts + sacks + scrambles_qb
```

Spikes count as attempts but not dropbacks, so the raw difference is negative in 99 of 3,833 team-games (2.6%).

**Validation of the twin.**

| Check | Result |
|---|---|
| ESPN play text, Week 14 2026, plays containing "scrambles" (excluding nullified plays), 30 team-games | r = 0.917; identical in 20, within one in 28; totals 52 vs 52 |
| PFF season scrambles, 46 QBs with 100+ dropbacks | r = 0.978 on totals, 0.976 on rates; totals 796 (twin) vs 791 (PFF) |
| PFF dropbacks vs twin dropbacks | r = 0.9999 |
| League level | 1.88 scrambles per team-game on 37.8 dropbacks = 4.98% |

**Features.**

| Name | Definition |
|---|---|
| `sr8` | (Σ scrambles + 5) / (Σ dropbacks + 100) over the QB's window of games with attempts + sacks ≥ 10. Prior = league 5%. Mean 0.0507, SD 0.0214 |
| `oadj8` | Defence index: (Σ scrambles allowed + 10) / (Σ expected + 10) over the defence's window, where expected = opposing team dropbacks × the opposing starter's own as-of `sr8`. Mean 1.00, SD 0.177 (unshrunk SD 0.299) |
| `osa8` | Unadjusted allowance: (Σ scrambles allowed + 7.5) / (Σ dropbacks faced + 150) |
| `oqry8` | QB rushing yards allowed per game over the defence's window. Mean 18.2, SD 7.7 |
| `ry8`, `rymd`, `car8` | QB's mean and median rushing yards and mean carries over the window |
| `zs`, `zo`, `zq` | `(sr8 − 0.0507)/0.0214`, `(oadj8 − 1)/0.1765` (0 when missing), `(oqry8 − 18.15)/7.68` |
| `zs × zo` | the matchup interaction: a scrambler against a defence that gives up scrambles |

`oadj8` is the stand-in for the defence's man tendency. It is not the man rate. It measures the outcome that man
coverage is supposed to cause, so it includes the man-coverage effect together with rush-lane discipline, spy usage
and noise. If man rate mattered materially for scrambling, a stable man tendency (CLA-027 estimated a reliability
near 0.86 for a six-game man rate) would make this index persist.

**Eligible rows.** A QB start counts when the QB threw at least 10 passes and took at least 75% of the team's
attempts plus sacks, and both windows exist: 3,155 starts, 2020–2026. That filter is known only after the game, so
absolute floor hit rates from it are upper bounds. Section 7.4 adds the 164 partial games by the previous week's
starter as the pessimistic side.

## 5. Does the signal persist? (reliability gate)

Correlations with the next game, 2020–2026:

| Predictor (strictly prior) | Next-game target | r |
|---|---|---:|
| `sr8` | QB scrambles per dropback | 0.466 |
| `osa8` (defence, unadjusted) | QB scrambles per dropback | 0.024 |
| `oadj8` (defence, opponent-adjusted) | scrambles / expected | 0.023 |
| `ry8` | QB rushing yards | 0.600 |
| `sr8` | QB rushing yards | 0.514 |
| `osa8` | QB rushing yards | 0.005 |
| `oqry8` | QB rushing yards | 0.005 |
| `oadj8` | rushing yards minus `ry8` | 0.035 |
| `oqry8` | rushing yards minus `ry8` | 0.014 |

Next-game scramble rate by cell (terciles: `sr8` at 0.039 and 0.057; `oadj8` at 0.918 and 1.072):

| QB scramble rate | Defence index | Starts | Scrambles per game | Expected | Scramble rate | Rush yards | `ry8` |
|---|---|---:|---:|---:|---:|---:|---:|
| low | low | 346 | 1.00 | 1.05 | 2.69% | 6.4 | 4.7 |
| low | mid | 323 | 1.09 | 1.10 | 2.86% | 7.2 | 5.2 |
| low | high | 341 | 1.03 | 1.10 | 2.76% | 6.8 | 5.0 |
| mid | low | 349 | 1.81 | 1.75 | 4.91% | 15.2 | 14.9 |
| mid | mid | 324 | 1.85 | 1.82 | 4.86% | 16.2 | 15.1 |
| mid | high | 336 | 1.89 | 1.80 | 5.04% | 15.0 | 14.3 |
| high | low | 315 | 2.76 | 2.82 | 7.35% | 30.5 | 33.5 |
| high | mid | 362 | 2.73 | 2.75 | 7.46% | 31.1 | 33.9 |
| high | high | 331 | 2.89 | 2.79 | 7.81% | 32.0 | 32.4 |

The quarterback's own rate separates the rows cleanly (2.7%, 4.9%, 7.5%). Moving from the stingiest to the leakiest
third of defences changes the rate by 0.1 to 0.5 points and rushing yards by −0.2 to +1.5.

**How big could a real defence effect be?** A window holds about 15 expected scrambles, so sampling noise alone
gives the unshrunk index an SD near 0.26; the observed SD is 0.30. The realised scramble ratio rises about 0.04 for
a 0.38 gap in the shrunk index (the cell table), which implies a persistent between-defence SD of roughly 7% of a
quarterback's scramble rate. For a top-decile scrambler (about 3.1 expected scrambles) that is +0.2 scrambles, or
about 1.5 yards at an assumed 7 yards per scramble, for a one-SD defence. The fitted all-data coefficient says the
same thing: +0.064 log-odds per SD of the defence index, which is +0.6 points at a 90% floor. Man rate can account
for at most all of that. This is an estimate with wide uncertainty; the direction is as the hypothesis predicts but
the size is below what a leg-level decision can use.

## 6. Walk-forward design

- **Target.** `y = 1` if QB rushing yards ≥ `k`, for `k` in 10, 15, 20, 25, 30, 40, 50, 60 (the rungs Kalshi listed
  for quarterbacks in the Week 16 snapshot run 10 to 70 in the same steps). Every start contributes 8 rungs.
- **Base ladder (no scramble information).** Logistic regression on
  `[1, lr, lr², lm, c8, lk, lr·lk]` with `lr = ln((k+3)/(ry8+3))`, `lm = ln((k+3)/(rymd+3))`,
  `c8 = ln(1+car8) − 1.45`, `lk = ln(k/25)`.
- **Arms.** A1 = base + `zs`. A3 = base + `zs`, `zo`, `zs·zo`. (A separate first pass also tried `zq`.)
- **Splits.** For each test season S in 2022–2026, fit on full starts from all seasons before S (6,472 to 22,112
  rung rows), score season S. Newton steps with ridge 0.01, run inline in jq.
- **Errors.** Standard errors cluster by season-week (104 clusters, postseason weeks included). Brier differences
  are arm minus base, so negative is better.
- **Correction made during the run.** My first base omitted the rung terms `lk` and `lr·lk`. It over-predicted the
  50+ and 60+ rungs by 4 to 5 points and the scramble term appeared to help (Brier change −0.00055, t = −1.7).
  With the rung terms in the base that gain is +0.00002. All results below use the corrected base; the first pass
  is kept as `wf.jsonl` for transparency.

## 7. Results: QB rushing rungs

### 7.1 Accuracy by region (test seasons 2022–2026, full starts)

Regions are set by the base probability. "Floor" rows are YES legs; "ceiling" rows are NO legs.

| Region (base p) | Rungs | Starts | Hit rate | Mean base p | Brier base | Brier A1 | Brier A3 | A3 − base (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| All | 18,768 | 2,346 | 26.9% | 27.1% | 0.1297 | 0.1297 | 0.1300 | +0.00023 (0.00028) |
| YES floor, p ≥ 0.90 | 271 | 176 | 91.1% | 92.3% | 0.0811 | 0.0813 | 0.0813 | +0.00021 (0.00048) |
| YES floor, 0.80–0.90 | 814 | 474 | 85.1% | 84.8% | 0.1259 | 0.1255 | 0.1257 | −0.00012 (0.00069) |
| Middle, 0.20–0.80 | 7,633 | 2,112 | 44.5% | 45.8% | 0.2217 | 0.2217 | 0.2221 | +0.00047 (0.00062) |
| NO ceiling, 0.10–0.20 | 2,666 | 1,997 | 15.7% | 14.6% | 0.1323 | 0.1323 | 0.1325 | +0.00019 (0.00021) |
| NO ceiling, p ≤ 0.10 | 7,384 | 1,819 | 3.9% | 3.4% | 0.0360 | 0.0360 | 0.0360 | +0.00002 (0.00003) |

Log loss: 0.4004 (base), 0.4005 (A1), 0.4009 (A3). Expected calibration error: 0.0098, 0.0095, 0.0105.

By season, A3 minus base: 2022 +0.00030 (0.00070); 2023 −0.00074 (0.00059); 2024 +0.00047 (0.00072);
2025 +0.00138 (0.00056); 2026 −0.00045 (0.00024). Two seasons better, three worse.

### 7.2 Coefficients by fold (log-odds per standard deviation)

| Fold (test season) | Training rungs | `zs` | `zo` | `zs × zo` |
|---|---:|---:|---:|---:|
| 2022 | 6,472 | +0.095 | +0.128 | +0.067 |
| 2023 | 10,376 | +0.011 | +0.096 | +0.037 |
| 2024 | 14,184 | −0.046 | +0.110 | +0.071 |
| 2025 | 18,200 | −0.084 | +0.086 | +0.035 |
| 2026 | 22,112 | −0.059 | +0.053 | −0.005 |
| all data | 25,240 | −0.064 | +0.064 | +0.001 |

The interaction, which is the topic, shrinks to zero as data accumulates. The defence main effect halves.

Score tests on the base residual (week-clustered t): `zs` −2.38, `zo` +0.98, `zs × zo` +0.25, `zq` +1.22. The
negative `zs` value comes from the 40+, 50+ and 60+ rungs (t = −3.1, −2.8, −4.2), where only mobile quarterbacks
have any probability and the base still over-predicts (60+: 7.6% predicted, 5.1% realised). It is partly a
base-calibration effect, and the fitted `zs` term did not turn it into a Brier gain, so I do not treat it as a
finding. If it is real it says that yardage earned by scrambling has a thinner right tail than designed-run
yardage at the same average.

### 7.3 Calibration buckets

| Base p bucket | Rungs | Mean p | Hit | A3 rungs | A3 mean p | A3 hit |
|---|---:|---:|---:|---:|---:|---:|
| < 0.05 | 5,272 | 1.9% | 2.0% | 5,273 | 1.9% | 2.0% |
| 0.05–0.10 | 2,112 | 7.3% | 8.5% | 2,144 | 7.3% | 8.6% |
| 0.10–0.20 | 2,666 | 14.6% | 15.7% | 2,633 | 14.6% | 16.0% |
| 0.20–0.30 | 1,868 | 24.8% | 25.3% | 1,861 | 24.8% | 24.7% |
| 0.30–0.40 | 1,431 | 34.9% | 34.5% | 1,421 | 34.8% | 35.3% |
| 0.40–0.50 | 1,284 | 45.0% | 44.0% | 1,305 | 45.0% | 43.5% |
| 0.50–0.60 | 1,128 | 54.8% | 51.8% | 1,126 | 55.0% | 51.7% |
| 0.60–0.70 | 1,008 | 64.8% | 61.9% | 990 | 64.9% | 61.6% |
| 0.70–0.80 | 914 | 74.9% | 72.2% | 913 | 74.9% | 73.1% |
| 0.80–0.90 | 814 | 84.8% | 85.1% | 793 | 84.8% | 83.5% |
| 0.90–0.95 | 264 | 92.2% | 91.3% | 277 | 92.2% | 91.3% |
| ≥ 0.95 | 7 | 95.4% | 85.7% | 32 | 95.9% | 93.8% |

Read as NO legs, the bottom two buckets hit 98.0% (predicted 98.1%) and 91.5% (predicted 92.7%).

### 7.4 The 90%+ legs

**YES floors rated 90%+ by the base, by defence index.**

| Defence index | Rungs | Starts | Hit | Base p | A3 p | SE |
|---|---:|---:|---:|---:|---:|---:|
| low (stingy) | 75 | 52 | 90.7% | 92.2% | 90.5% | 3.8 |
| mid | 106 | 61 | 88.7% | 92.5% | 92.7% | 5.3 |
| high (leaky) | 90 | 63 | 94.4% | 92.2% | 93.7% | 2.4 |

Widened to floors rated 80%+: 85.0% (320), 86.2% (407), 88.6% (358). High minus low is +3.6 points with a
standard error near 3.8. By season the gap is +2.5, +19.0, +5.8, −16.8, +11.6 (2022 to 2026): the right sign in
four of five but dominated by noise.

The 90%+ floor set is narrow. 258 of the 271 rungs belong to high-scramble quarterbacks, so there is no separate
"scrambler" cell to test, and 214 belong to three players (Lamar Jackson 77, Jalen Hurts 73, Justin Fields 64).
176 are the 10+ rung and 72 the 15+ rung. The count has fallen every season: 92, 87, 59, 30 and 3 (2022 to 2026).
Any statement about "QB rushing floors at 90%+" is a statement about those few players.

**NO ceilings rated 90%+ by the base (YES p ≤ 0.10), NO hit rate by cell.**

| QB scramble rate | Defence low | Defence mid | Defence high | Base expects |
|---|---:|---:|---:|---:|
| low | 97.0% (1,417) | 97.3% (1,363) | 96.9% (1,484) | 97.4–97.5% |
| mid | 96.0% (827) | 94.9% (802) | 94.3% (861) | 95.8–95.9% |
| high | 94.1% (186) | 95.4% (215) | 93.5% (229) | 93.6–93.8% |

Pooled, NO ceilings hit 96.4% against stingy defences and 95.7% against leaky ones. The cell standard errors are
0.7 to 2.1 points; the scramble-heavy quarterback against a leaky defence (93.5%) is right on the base's 93.8%.
There is no blow-up cell to veto.

**Would the add-on have changed the 90% list for the better?**

| Leg set | Legs | Hit | Base p | A3 p |
|---|---:|---:|---:|---:|
| YES, rated 90%+ by both | 237 | 91.1% | 92.5% | 92.9% |
| YES, added by A3 | 72 | 93.1% | 87.9% | 91.4% |
| YES, dropped by A3 | 34 | 91.2% | 91.0% | 89.0% |
| NO, rated 90%+ by both | 7,280 | 96.2% | 96.7% | 96.7% |
| NO, added by A3 | 137 | 89.8% | 89.4% | 90.6% |
| NO, dropped by A3 | 104 | 90.4% | 90.6% | 89.4% |

Dropped legs did as well as kept ones on both sides. The additions on the YES side did well (93.1%) but that is 72
legs with a standard error of 3.2 points.

**NO ceilings by rung** (base p ≤ 0.10, full starts). This is independent of the scramble feature and is the most
usable table in the report:

| Rung | Legs | NO hit | Base expects |
|---|---:|---:|---:|
| 10+ | 34 | 82.4% | 92.2% |
| 15+ | 261 | 92.3% | 93.4% |
| 20+ | 549 | 94.4% | 94.7% |
| 25+ | 751 | 93.7% | 95.7% |
| 30+ | 986 | 94.6% | 96.0% |
| 40+ | 1,362 | 95.3% | 96.7% |
| 50+ | 1,622 | 97.5% | 97.3% |
| 60+ | 1,819 | 98.7% | 97.7% |

QB rushing NO ceilings below the 50+ rung run 1 to 2 points under a box-score estimate (one scramble or a broken
play clears them); at 50+ and 60+ they hold. The six real quarterback rushing contracts placed on Dec 21 and Dec 25
(`research/loss_autopsy/legs_all.jsonl`) fit that picture: Mahomes NO 15+ missed at 72–74¢ (21 yards) while his NO
30+ hit; DeVito NO 25+ and NO 40+ hit; Darnold NO 20+ hit; Allen YES 30+ missed at 84¢ (25 yards). Four of six.

**Sensitivity to early exits.** Adding the 115 partial games by the previous week's starter (test seasons):

| Leg set | Legs | Hit | Base p |
|---|---:|---:|---:|
| YES floors 90%+, full starts | 271 | 91.1% | 92.3% |
| YES floors 90%+, with partial games | 285 | 90.2% | 92.3% |
| YES floors 80%+, with partial games | 1,143 | 85.5% | 86.7% |
| YES floors 80%+, partial games only | 58 | 63.8% | 86.8% |
| NO ceilings 90%+, with partial games | 7,717 | 96.2% | 96.6% |
| NO ceilings 95%+, with partial games | 5,509 | 98.0% | 98.1% |

So an honest reading of a "92%" QB rushing floor is 90 to 91%. The partial set includes some returning backups who
would not have had a listed prop, so 90.2% is the pessimistic end.

Partial-game rate by scramble tercile, 2021–2026:

| QB scramble rate | Full starts | Partial games | Rate | Took under half the dropbacks | Rate |
|---|---:|---:|---:|---:|---:|
| low | 933 | 35 | 3.6% | 11 | 1.1% |
| mid | 933 | 52 | 5.3% | 24 | 2.4% |
| high | 962 | 55 | 5.4% | 33 | 3.2% |

High against low on the "under half" measure is 2.1 points, z about 3.2. Scramblers get hurt or pulled more often.
That risk hits every YES floor on that quarterback and his receivers at once.

## 8. Results: QB passing-yard floors

Rows from the CLA-105 floor panel (rungs 125 to 275 at or below the prior-8 median) joined to the features; test
seasons 2022–2026; 10,654 rung rows from 2,272 starts. The panel's baseline `p0` is the earlier-season hit rate for
the same rung-to-median band. Because the join keeps only full starts, every cell runs about 4 points over `p0`;
compare cells with each other.

| QB scramble rate | Rungs | Hit | `p0` | Hit − `p0` (SE) |
|---|---:|---:|---:|---:|
| low | 3,744 | 79.7% | 75.7% | +4.0 (1.1) |
| mid | 3,388 | 78.4% | 74.5% | +3.9 (1.1) |
| high | 3,522 | 78.8% | 74.2% | +4.6 (1.1) |
| high scramble × leaky defence | 1,237 | 78.0% | 74.2% | +3.8 (1.8) |

Floors rated 90%+ by `p0` (818 rungs): 97.3% hit against 95.7% expected. By cell the range is 95.4% to 99.0% with
standard errors of 1.0 to 2.5 points; the high-scramble, leaky-defence cell is 98.8% (84 rungs). The hypothesis
that scrambles eat pass attempts and endanger passing floors has no support. By season the high × high cell runs
−5.3, +11.1, +4.5, +1.6, +4.3 against `p0`, the same as everything else.

## 9. Results: tail totals and alternate spreads

Legs from the CLA-086/105 tail-leg table (walk-forward class rates as `p0`), 1,013 games in 2022–2026 where both
starters have features. Games are split into thirds by expected scrambles
(Σ over both sides of `sr8 × oadj8 × db8`).

| Leg family | Low third: hit − `p0` (SE) | Middle | High |
|---|---:|---:|---:|
| Underdog floor (cover with cushion) | +1.7 (0.8) | +1.4 (0.7) | +1.0 (0.8) |
| Favourite ceiling | +1.4 (0.9) | +1.9 (0.8) | +0.2 (1.0) |
| Total ceiling | −0.8 (1.3) | −1.0 (1.3) | +0.5 (1.1) |
| Total floor (14, 17, 21 under the close) | −0.5 (1.4) | +2.3 (1.1) | +3.0 (1.1) |

Only the total floor moves. Split by side:

| Total floors, by third of... | Low | Middle | High |
|---|---:|---:|---:|
| QB-side scramble volume (Σ `sr8 × db8`) | +0.4 (1.3) | +0.3 (1.3) | +4.2 (1.0) |
| Defence index (mean `oadj8`) | +3.1 (1.1) | −0.2 (1.4) | +2.2 (1.1) |
| Combined QB rushing (Σ `ry8`) | +0.1 (1.3) | +0.8 (1.3) | +4.0 (1.0) |

The effect belongs to the quarterbacks, not the defences, and plain rushing volume reproduces it. It survives a
split by closing total (high third: +3.6, +3.7, +6.0 in the low, middle and high total bands). A walk-forward test
(flag = both starters' `ry8` sum in the top third of earlier seasons; bonus = shrunk residual of earlier flagged
legs): flagged legs hit 94.7% against 91.1% base (1,149 legs, 383 games; unflagged 91.6%, 1,890 legs). By season,
flagged against unflagged: 93.2/88.4, 91.4/94.7, 97.2/90.6, 95.2/90.7, 96.0/93.7. The bonus moved Brier from 0.0510
to 0.0508 (−0.00018, SE 0.00031), not significant, and this was one of about a dozen cuts I looked at. It is a
candidate for the booster desk to shadow, not a result of this brief.

## 10. True-label evidence from the earlier Freebuff study

`fbq521_nfl_qb_scramble_rush_yds_attd_blitz_man_coverage` (Dec 25) had DuckDB access. It built prior-5-game scramble
rate and yards from play-by-play, opponent man, zone and Cover-1 rates from the 2023–2025 participation labels, and
their interactions, then tested QB rushing-yard overs against real closing prices (3,020 priced rows, 558 games,
87 quarterbacks; asks 35–65¢; two expanding folds). I re-extracted its cells from the JSON. Each cell is the mean of
outcome minus market probability among rows selected by a threshold learned on the training fold.

| Feature | Fold | Rows | Games | Residual | 95% interval |
|---|---|---:|---:|---:|---|
| QB scramble rate | F1 | 312 | 117 | +0.003 | −0.076 to +0.087 |
| QB scramble rate | F2 | 471 | 147 | +0.006 | −0.066 to +0.080 |
| Opponent man rate | F1 | 186 | 71 | −0.042 | −0.154 to +0.074 |
| Opponent man rate | F2 | 878 | 174 | +0.007 | −0.052 to +0.064 |
| Opponent Cover-1 rate | F1 | 242 | 87 | −0.049 | −0.150 to +0.053 |
| Opponent Cover-1 rate | F2 | 883 | 177 | +0.020 | −0.039 to +0.081 |
| **Scramble × opponent man** | F1 | 261 | 102 | +0.032 | −0.064 to +0.123 |
| **Scramble × opponent man** | F2 | 651 | 168 | +0.007 | −0.058 to +0.073 |
| Designed runs × opponent man | F1 | 349 | 121 | −0.003 | −0.084 to +0.082 |
| Designed runs × opponent man | F2 | 616 | 165 | −0.009 | −0.078 to +0.058 |
| Scramble × opponent pressure | F1 | 350 | 128 | −0.010 | −0.086 to +0.070 |
| Scramble × opponent pressure | F2 | 481 | 147 | +0.025 | −0.048 to +0.093 |
| Opponent scramble yards allowed | F1 | 479 | 148 | −0.029 | −0.104 to +0.043 |
| Opponent scramble yards allowed | F2 | 651 | 158 | −0.024 | −0.090 to +0.043 |

Pooling the two scramble × man folds by inverse variance (standard errors taken from the interval widths) gives
+0.015 with a standard error of 0.027. As I read the file's direction field (the man-rate and zone-rate cells
select the same rows with opposite signs), the training folds chose the *low*-interaction side in both cases, which
is the opposite of the hypothesis. As full models on top of the market price, the coverage-feature set changed Brier
by −0.0013 (F1) and +0.0026 (F2), both intervals spanning zero, and the play-by-play set that contains the
scramble × man term made F1 significantly worse (+0.0216, interval +0.0017 to +0.0422). None of 138 tests passed a
Benjamini–Hochberg correction. That study had no rows priced above 80¢, so it says nothing direct about 90%+ legs;
it does say the market's main line already carries whatever the labels know.

## 11. Kalshi ladder check (Week 16, not yet graded)

The only readable Kalshi QB rushing ladder is the snapshot of 10:20 AM PT on Dec 26. I scored it with the all-data
ladder, dropped the two Dec 26 games (already under way) and quotes wider than 5¢: 96 rung quotes for 17
quarterbacks in Dec 27–28 games.

| | Market mid | Base | With add-on |
|---|---:|---:|---:|
| Mean YES probability | 34.6% | 33.8% | 33.2% |
| Mean absolute gap to the mid | | 5.4 points | 5.9 points |
| Rungs the market prices ≤ 10% (18 quotes) | 6.3% | 7.8% | |
| Rungs the market prices ≥ 80% (3 quotes) | 83.3% | 77.5% | |

The add-on moves the model away from the market, not toward it. The market's gap to the base is uncorrelated with
the scramble rate (0.02) and runs against the defence index (−0.48 across quotes from 17 quarterbacks; indicative
only). On NO ceilings the market is already more confident than the box-score ladder, which leaves no room for a
"hidden lock" on that side. These quotes have no outcomes yet; this is a pricing comparison, not a hit-rate test.

## 12. What this means for each use

| Use | Finding | Action |
|---|---|---|
| Protected star floors (YES, *PROT) | Add-on does not improve 90%+ QB rushing floors (271 rungs, Brier +0.00021); passing floors unaffected. QB rushing floors rated 92% hit 90–91%, and the set is three players | No change. Protected Picks stay enabled on every Kalshi parlay and *PROT stays on every YES player prop. Do not rate a QB rushing floor above 90% on box-score evidence |
| NO ceilings | No blow-up cell for scrambler × leaky defence (93.5% vs 93.8% expected). Rungs under 50+ run 1–2 points light | No veto from this feature. If a 50+ or 60+ QB rung is at its exposure cap, switch to another player; do not drop to the 25–40 rungs |
| Right-tail breakouts | Interaction coefficient +0.001; no lift at 40+, 50+, 60+ for the matchup | None |
| Tail-total and spread boosters | No defence-side effect. Mobile-QB total floors +3 points, not significant walk-forward | Shadow flag for the booster desk under a separate brief |
| Dabble 16-leg slips | The graded Dabble leg table (`CLA-088_scripts/legs_u.jsonl`) has 109 rows tagged NFL, 15 of them mentioning a rushing stat: too few to score. The walk-forward above gives no reason to prefer or avoid a QB rushing leg on matchup | None. Slips stay at exactly 16 legs |
| Combo multiplier efficiency | A tag that does not move hit probability cannot improve it. The market already prices QB rushing NO ceilings tighter than the ladder | None |
| Pre-bet audit | Useful as display: scramble rate, the early-exit flag, and the low-rung NO warning | Add three read-only fields (Section 13) |
| Post-mortem | A QB rushing miss can be labelled "scramble-driven" only with play-level data | Log `scr` twin per game for attribution |

**Promotion criteria (all must hold before any weight is given):**

1. Data: in-season man/zone labels with a capture time before kickoff (nflverse participation for the current
   season, or a paid weekly feed). Prior-season labels alone do not qualify.
2. Reliability: a defence's man rate from its first six games correlates at least 0.50 with the rest of its season
   (the CLA-027 rule), **and** league scramble rate against man exceeds the rate against zone by at least
   1.5 points per 100 dropbacks, **and** a defence's opponent-adjusted scramble index correlates at least 0.15 with
   its next game (today 0.023).
3. Accuracy: on at least 300 legs rated 90%+ across at least two test seasons, Brier change with a week-clustered
   t of −2 or better, the same sign in every season, and no increase in calibration error; the 0.90–0.95 and 0.95+
   buckets within 2 points of their mean prediction.
4. Market: on at least 150 graded real Kalshi QB legs with quotes under 5¢ wide, the adjusted probability beats the
   ask-implied probability on Brier.
5. Shadow: at least 8 NFL weeks of logged rows with `p_adjustment` held at zero before any live weight.

A caution on feasibility: quarterback rushing floors rated 90%+ numbered 271 in five seasons and only 3 in 2026.
Detecting a 3-point hit-rate gap between two halves of that set at two standard errors needs roughly 800 legs per
half. Criterion 3 cannot be met on QB rushing floors within any practical horizon, so realistic promotion would
have to come from the NO-ceiling side (about 1,500 rungs a season).

**Reject triggers (any one):** the interaction coefficient stays inside ±0.03 after the 2027 season; the defence
index reliability stays under 0.10; or a true-label rerun shows a man-minus-zone scramble gap under 1 point.

## 13. Implementable output

### 13.1 Shadow feature builder

Prototype: `CLA-132_scripts/cla132_scramble_man_proto.py`. **It has not been executed** (Python was refused), so
treat it as a specification with code. It contains:

- `build_twin()`: the label-free features of Section 4 from the weekly player files and `pbp_teams.csv`.
- `build_exact()`: the true NFL-06 feature with DuckDB over play-by-play and participation: per QB, scrambles per
  dropback against man and against zone in the **prior** season; per defence, prior-season man share; league
  man-to-zone scramble ratio.
- `man_multiplier()`: expected scramble-rate multiplier for an opponent,
  `(1 − m_d + m_d·ρ) / (1 − m̄ + m̄·ρ)`, where `m_d` is the defence's prior-season man share, `m̄` the league share
  and `ρ` the league man-to-zone scramble ratio.
- `ladder_p()`: the base QB rushing ladder with the all-data coefficients
  `[−0.698, −0.707, −0.054, −0.472, 1.344, −0.959, −0.422]`.
- `shadow_row()`: one JSON line per candidate leg.

Pseudocode for the weekly job (read-only; writes one JSONL under `research/`):

```
for each scheduled NFL game g with kickoff after now:
    for each expected starter q (previous game's primary passer, not ruled out):
        h  = q's last 8 games with attempts + sacks >= 10, this season or last   (need >= 4)
        d  = opponent defence's last 8 games with an eligible opposing starter    (need >= 4)
        sr8   = (sum(h.scr) + 5) / (sum(h.dropbacks) + 100)
        oadj8 = (sum(d.scr_allowed) + 10) / (sum(d.team_dropbacks * d.starter_sr8_asof) + 10)
        for rung k in the ladder Kalshi lists for q:
            p_base = ladder_p(k, mean(h.ry), median(h.ry), mean(h.car))
            write shadow_row(p_base, sr8, oadj8, flags, p_adjustment = 0.0)
after grading: fill outcome, graded_utc; never rewrite features
```

### 13.2 Shadow output schema (`cla132_qb_scramble_shadow_v1`)

| Field | Type | Meaning |
|---|---|---|
| `asof_utc` | string | when features were computed; must precede kickoff |
| `game_id`, `player_id`, `team`, `opp` | string | nflverse game id and GSIS player id (join on id, not name) |
| `market`, `rung`, `side` | string, int, string | `qb_rush_yds`, yards, `yes` or `no` |
| `p_base` | float | ladder probability for the side |
| `ask` | float or null | Kalshi ask for the side at `asof_utc`, only if the quote is under 5¢ wide |
| `sr8`, `zs` | float | QB scramble rate and its z-score |
| `oadj8`, `zo` | float or null | defence index and z-score |
| `def_man_rate_prev`, `man_multiplier` | float or null | filled only when labels are loaded |
| `scramble_source` | string | `twin_dropback_identity` or `pbp_qb_scramble` |
| `vintage_safe` | bool | false for any row using same-season participation labels |
| `flag_high_scrambler` | bool | `sr8 ≥ 0.0574` (top third); display and early-exit awareness |
| `flag_low_rung_no_ceiling` | bool | NO side with rung under 50 |
| `p_adjustment` | float | fixed at 0.0 under this verdict |
| `outcome`, `graded_utc` | int, string or null | filled after settlement |

### 13.3 Thresholds

| Item | Value | Basis |
|---|---|---|
| High-scrambler flag | `sr8 ≥ 0.0574` | top-third cut, 2020–2026 |
| Leaky-defence display band | `oadj8 ≥ 1.072` | top-third cut; display only |
| Minimum history | 4 of the last 8 qualifying games | as tested |
| QB rushing NO ceiling, preferred rungs | 50+ and 60+ | 97.5% and 98.7% over 1,622 and 1,819 legs |
| QB rushing YES floor, maximum rating | 0.90 | 90.2–91.1% realised at a 92.3% rating |
| Probability adjustment from this feature | 0.0 | this report |

### 13.4 Audit hooks (read-only)

- Pre-bet: show `sr8`, `oadj8` and the two flags beside any QB rushing leg. Show `flag_high_scrambler` beside YES
  floors on that quarterback's receivers as an early-exit reminder (3.2% of starts against 1.1%).
- Post-mortem: for a QB rushing miss, record the game's twin scramble count and whether the leg was a NO ceiling
  under 50+.

## 14. Limitations

- The man/zone labels were not read in this run. The defence index is an outcome-based stand-in, and the direct
  man-coverage evidence is the earlier Freebuff study, which covers asks of 35–65¢ only.
- The twin counts scrambles, not scramble yards. Man coverage could lengthen scrambles without adding any. The
  rushing-yard targets would still pick that up through `oadj8` or `oqry8`, and neither moved them.
- The twin is exact in 20 of 30 checked team-games and within one in 28; spikes and nullified plays are the errors.
- Eligible starts are defined by what happened in the game (Section 4), so full-start hit rates are upper bounds.
  The partial-game set errs the other way.
- No market prices exist for the walk-forward legs. "Hit rate against a box-score ladder" is not "hit rate against
  the ask"; the one Kalshi snapshot suggests the market is sharper than the ladder at both ends.
- The base ladder still over-predicts the 50+ and 60+ rungs by 2 to 2.5 points and 2026 runs 3 points under it
  overall; both apply equally to every arm.
- The 2026 season is incomplete (391 starts through part of Week 16).
- The tail-total side finding was one of roughly a dozen cuts and is uncorrected for that.
- The Python prototype is unexecuted.

## 15. Files

| File | Content |
|---|---|
| `CLA-132_scripts/README.md` | field guide, definitions, program outline, traps |
| `CLA-132_scripts/qg.jsonl`, `qf2.jsonl`, `qpart.jsonl` | QB-game twin, as-of features, partial games |
| `CLA-132_scripts/wf2.jsonl` | walk-forward predictions and fold coefficients (`S: 2027` = all data) |
| `CLA-132_scripts/wf.jsonl` | first pass with the under-specified base |
| `CLA-132_scripts/qb_py_floor.jsonl` | QB passing floor rows |
| `CLA-132_scripts/kx16_qb_scored.jsonl` | Week 16 Kalshi QB ladder scored by the frozen model |
| `CLA-132_scripts/pt.jsonl`, `pff_pass.jsonl` | team dropbacks; PFF validation rows |
| `CLA-132_scripts/cla132_scramble_man_proto.py` | unexecuted prototype: exact feature, twin, shadow row |
