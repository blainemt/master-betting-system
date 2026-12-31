# Manager Review: post-mortem v2, pregame telemetry, shadow market models, pregame hypothesis tests (2026-12-30)

Reviewer: Analysis Manager (The Auditor). Reviewed Dec 30 2026, about 11:30 PM PT.
Reviewed commits:
- `2862e85b4`: `research/postmortem/CAUSAL_2026-12-30_v2.md`, `research/telemetry/pregame_context.py`, `research/telemetry/hooks.py`, ledger correction.
- `fb07132c1`: `research/shadow_markets/` (report, `build_and_validate_shadow_models.py`, scored legs, results), `research/shadow_hypotheses/` (report, `run_pregame_hypothesis_tests.py`, results), 13 ledger rows.

Checklist: `research/review/ANALYSIS_REVIEW_CHECKLIST.md`. Prior review: `research/review/REVIEW_2026-12-30_causal.md`.
Reviewer scratch scripts (not committed): `/workspace/review_shadow_1230/`. `snapshots.db` opened read-only (`mode=ro`). No protected file edited. No bets placed. Holdout (Dec 28 2026 - Feb 25 2027) not used.
Note: the working tree has uncommitted edits to `research/telemetry/hooks.py` (agent attribution and `recorded_tip_utc`). I reviewed the committed `2862e85b4` version for logic; those uncommitted edits do not fix any issue below.

## Verdict: FAIL

| Part | Verdict | One-line reason |
|---|---|---|
| Post-mortem v2 | PASS WITH FIXES | Every must-fix from the causal review is applied. Two small gaps remain (hit-side luck tags, omitted ledger tests). |
| Pregame telemetry | FAIL | Read-only and exception-safe, but skipped legs are logged without tip, line, model_p or ask; 3,950 skipped legs are not logged at all; NBA/NFL props get no teammate-out data; the hook runs inline and took about 4 s warm (91 s cold) on one pool. |
| Shadow market models | FAIL | The numbers reproduce, but the 90.57% comes from the ask band, not the model. Model-selected legs hit slightly worse than the rest of the same band. The model adds no measurable information beyond the ask. |
| Hypothesis tests | CONDITIONAL | "0 of 12 passed" is correct, but no test could detect a 1-2 pp effect. Several features are NBA-only, coarse, or mislabeled as pregame market signals. |

Nothing here changes live betting. Live config is unchanged: R7 `*PROT` on, R1 off, R4 off. No shadow model or new feature is wired into the placer or pool.

## 1. Post-mortem v2 vs the causal review corrections

| Required correction | Applied? | Evidence in v2 |
|---|---|---|
| Withdraw integer fix and 35-50 estimate | Yes | Section 2 withdraws it; P(X >= N) verification and the X=N tables are reproduced correctly (1,290 NO: predicted 53.5, observed 47, -0.5 pp [-1.6, +0.6]). |
| Replace 54.7% / 80.2% with descriptive labels | Yes | Section 3 labels all tags as post-game and states no share is proven knowable pregame. Per-tag caveats (coach's-decision DNPs, fallback minutes, Keegan Murray 29.8) are carried over. |
| Restate skipped-leg findings and ~800 recovered winners | Yes | Section 4 gives the 0.85-0.95 band table (89.94% vs 90.07%, +0.14 pp, CI -5.8 to +5.4), price/mix caveats, dedupe conflicts, prob_gate median 0.557. The ~800 claim is removed. |
| Niche findings and Shamet as hypotheses; Kyrie vs Suggs | Yes | Section 5 labels all five niche items hypotheses and corrects Kyrie to 0/0 vs Suggs. |
| Remove or de-duplicate preventable-miss estimates | Yes | Section 6 removes them and records the overlap (384 assignments, 264 misses, 103 in 2+ groups). |
| Owners, pool sizes, promotion criteria | Yes | Build-order table has owners and required metrics; promotion gate is >= 7 slates, >= 300 legs, >= 50 games, clustered CIs, BH-FDR. |
| Ledger correction appended | Yes | One errata row appended; history kept. |

Skipped-winner sports context (section 4.3) reproduces from the CSV: 1,535 skipped hits, 1,529 with margin, 499 blowouts (|margin| >= 15), 469 close (<= 5), 93 OT, NBA pace mean 98.30 on 895.

Remaining gaps (nice-to-have, not blocking):
- The review's note on hit-side tags (`garbage_time_saved`, `ot_saved_hit`, "28.6% thin or luck-assisted") is not addressed in v2.
- The omitted ledger tests (referee scans, skip-reason comparisons, NCAAB thresholds) are acknowledged in the errata but not appended as rows.
- The heading "Manager-Approved Framing" was written before this review.

## 2. Pregame telemetry (`pregame_context.py`, `hooks.py`)

What holds:
- `snapshots.db` is opened with `file:...?mode=ro`, timeout 2 s. No writes.
- Every hook body is wrapped in try/except, so telemetry errors cannot raise into the placer or pool builder.
- For kept pool legs and placed legs, tip time is present (`start_utc`), and the cutoff is min(snapshot_ts, tip_ts). Injury rows with `fetched_at` after the cutoff are skipped. Timestamps are UTC with offsets, so ordering is sound.
- Prop lines normalize correctly: `KXNBAASTPROT-...-2` with floor_strike 1.5 becomes 2.

What fails:
1. **Skipped legs are logged nearly empty.** `dropped_detail` records hold only ticker, side, stage and reason. In the Dec 30 23:10 PT pool, all 90 logged skipped legs have no tip, no line, no model_p and no ask. With no tip, the cutoff falls back to the pool generation time, so "pre-tip" is not enforced for skipped legs.
2. **Most skipped legs are not logged.** The same pool reports `price_or_rules` 3,684 and `collapse` 266 drops, and neither list is in `dropped_detail`. Only 90 of about 4,040 skipped legs were logged.
3. **tail_vet reasons are lost.** tail_vet records store `reasons` (a list), but the hook reads `reason`, so the logged skip reason is just "tail_vet".
4. **Teammate-out never attaches to player props.** Prop legs carry `player` but no `team`, and the team is not parsed from the ticker. Result on kept legs: NBA props 0/66 and NFL props 0/8 have teammate-out data, while NBA game legs show 368/369. The props are exactly where teammate redistribution matters.
5. **Teammate-out is over-broad.** 368 of 369 NBA game legs are flagged, because any Out/IR player on the team counts, including long-term absences already priced in. It needs a rotation filter and a "newly out since last game" flag.
6. **No coverage for NCAAB, NCAAF or MLB.** `injury_snapshot` has only NBA, NFL and NHL rows.
7. **LIMIT 5000 truncation on past cutoffs.** The injury query takes the newest 5,000 rows in a window, with no index (full scan). For live "now" cutoffs this keeps the latest status. For earlier cutoffs (backfill or re-runs) thousands of newer rows use up the limit; in tests the pre-cutoff rows kept fell to 702 (NFL, Dec 25). If more than 5,000 newer rows exist, the pre-cutoff status is lost entirely.
8. **Goalie cache ignores date.** `_goalie_rows` is loaded once from the first lookup's window. A Dec 27 NHL lookup after a Dec 30 lookup returned no goalie, while the same lookup alone returned one. Also, the goalie rows found had empty goalie names and status "unknown".
9. **Not non-blocking in time.** The hook runs synchronously inside `prewarm_pool` after the pool write and before rung files are written, and inside `log_fill` after the fill is recorded. One `emit_prewarm_pool` call took 4.4 s warm; a cold enrichment pass over the same 870 legs took 91 s. Placement itself happens before `log_fill`, so orders are not delayed, but pool builds are.
10. **Line normalization is partial.** Spreads, totals and team totals keep N - 0.5 (e.g. `MIN27` stays 26.5), although v2 says all lines are normalized to N.
11. **pmf_at_n and minutes_forecast are always empty** on pool legs, because the pool output carries neither field.

## 3. Shadow models for TEAMTOTAL / SPREAD / TOTAL

### Reproduced
- 1,922 unique pre-holdout unmodeled legs (1,105 from `pre_holdout_unmodeled_shadow.jsonl` + 817 skipped from the causal CSV, no overlap). 1,717 matched; 1,148 with ask; 473 in the 0.85-0.95 ask band.
- Qualifying: 106 legs, 96 hits (90.57%), 8 game dates, 63 games. Brier 0.1104 vs 0.0803; log loss 0.3717 vs 0.2824. Model-band calibration 93.01% / 94.90% / 94.94%. All reproduce.

### Matching to Kalshi legs: correct where matched, incomplete overall
- I recomputed every matched leg's outcome from the matched game's final score using YES = value >= N. **0 mismatches out of 1,717**, so team side, threshold and YES/NO handling are right.
- Each event maps to one game and each game to one event.
- 205 legs (10.7%) did not match, mostly NHL (111) from abbreviation differences (LA, SJ, NJ) and college names. Unmatched legs are dropped silently.

### Walk-forward and leakage
- Team ratings use only earlier dates (same-day games are batched), and ridge fits use only games before each 14-day block. No closing lines or market prices are model inputs. Good.
- The model only predicts the latest season, so earlier-season legs cannot match. Fine.
- Hyperparameters (EWM alpha, prior weight, ridge lambda 50, t df 7) are described as fixed, with no tuning record. Low risk, but log them.
- NHL/MLB joint distribution assumes independent scores (outer product), ignoring correlation.

### Closing vs as-of asks
- `side_ask` comes from placed-ticket and grading records. Sampled grading rows trace `side_ask` to placement leg files (`data/real_bets/..._legs.json`), not to a closing capture. So the asks are placement-time prices, which is the right comparison. Most rows carry no quote timestamp, so this is verified by provenance, not by timestamp.

### Does the 90.57% come from the model or the market?

| Group (ask 0.85-0.95, pre-holdout) | n | Hit % | Mean ask | Mean model_p | Realized EV per $1 after fee |
|---|---:|---:|---:|---:|---:|
| All legs in band (price selection only) | 473 | 91.54 | 0.9025 | 0.8261 | +0.68c |
| Qualifying (model_p >= 0.85 and >= ask + fee) | 106 | 90.57 (Wilson 83.5-94.8) | 0.8965 | 0.9336 | +0.27c |
| Rest of band (model rejected) | 367 | 91.83 | 0.9043 | - | - |
| Band, model_p < 0.85 | 198 | 89.90 | 0.8950 | 0.7151 | - |
| Band, model_p >= 0.85 but < ask + fee | 169 | 94.08 | 0.9151 | 0.8887 | - |

- Qualifying minus rest of band: -1.26 pp, game-cluster bootstrap 95% CI -8.4 to +5.2 pp. The model's filter does not pick better legs than the price band alone.
- The model-probability bands look "well calibrated" because those legs are priced high: in the model 85-90 band the mean ask is 0.9165 and the hit rate 93.0%, against mean model_p 0.877. The outcomes follow the ask, not the model.
- Walk-forward logistic blend on 954 legs / 149 games (fit only on earlier dates): log loss ask 0.2621, blend 0.2636, recalibrated model 0.2988, raw model 0.3422. Blend minus ask: +0.0015, CI -0.0021 to +0.0052. Last-fit weights: model 0.04, ask 0.94. **The model adds no detectable information beyond the ask.**
- The model is also badly calibrated in level on these legs: mean model_p 0.802 vs 89.98% hit (the legs are alt lines far from the model's center, and the unadjusted ratings are too uncertain).

Conclusion: the 90.57% is the market's price selection. Under the owner rule (grade with our own model, never just follow Kalshi), these 106 legs are not model-qualified in any meaningful sense. They can stay in shadow as a coverage candidate list, but they must not be described as model edge.

### Other corrections
- "~13.3 legs per slate" = 106 / 8 dates that had qualifying legs. Across the 15 dates with any 0.85-0.95 band legs it is 7.1 per date; across the 23 dates with asks, 4.6. 82 of 106 fall on Dec 21 and Dec 27.
- "+33-53% widening" compares against a 25-40 legs/slate baseline that is not sourced, and counts correlated rungs: 106 legs span 63 games and 82 game-market pairs (effective n about 48).
- 89 of 106 qualifying legs are NO. Side mix should be reported.
- The section 4 "historical alt-line calibration" builds its own lines from the model's predicted mean and sd (z = 1.15, 1.45, 1.85), uses only the home team for team totals, and only home NO for spreads. It measures internal consistency, not performance on real Kalshi lines, and must not be called "Shadow calibrated" as if validated against markets.
- NCAAB TEAMTOTAL has 0 matched legs; MLB has 0 Kalshi legs. Both are untested.

## 4. Hypothesis tests

- The 12 results and BH q-values reproduce from `pregame_hypothesis_results.json`. 0 of 12 pass.
- **Power is not enough for 1-2 pp.** From each clustered CI, the 80%-power minimum detectable effect is:

| Test | n subset | MDE (80% power) |
|---|---:|---:|
| H2d altitude | 3,311 | 4.0 pp |
| H3b refs | 1,817 | 4.3 pp |
| H1b minutes volatility | 1,066 | 5.3 pp |
| H2b slow pace | 1,008 | 5.4 pp |
| H2a blowout | 1,008 | 5.9 pp |
| H2c close spread | 1,215 | 6.4 pp |
| H4b opponent defense | 1,008 | 6.7 pp |
| H3a fouls | 864 | 8.1 pp |
| H1c low minutes | 864 | 10.8 pp |
| H1a teammate out | 514 | 11.0 pp |
| H4a opponent 3P defense | 191 | 19.2 pp |
| H3c NHL goalie | 11 | not testable |

  Reaching 80% power for a 2 pp effect would need roughly 7,400-25,000 legs per test at current clustering; for 1 pp, about 30,000-100,000. So "0 passed" means "no large effect found", not "no effect". The report should say this.
- Hit-rate differences on legs already filtered to model_p >= 0.85 are a weak test. A feature can improve log loss or calibration without moving the hit rate much. The OOS deltas are near zero partly because the feature coefficient is shrunk (penalty 0.25) and the evaluation covers only the later half of dates.
- Pregame-only: prior-game box-score features are built from earlier dates only. Injury and goalie rows require `fetched_at` < tip. Mostly fine, with caveats:
  - Injuries are keyed by the UTC fetch date, not the game date, so late West Coast games (next UTC day) can be mismatched.
  - H1a counts any Out/Doubtful/IR teammate, not rotation players.
  - H2a/H2c are labeled "expected spread" but use unadjusted prior scoring margins, not a pregame spread.
  - H3c goalie status values are mostly "unknown", so the 0 exposed flags are not informative.
- Scope: 10 of 12 tests are NBA only (H2d all sports, H3c NHL). NFL, NHL skaters, NCAAB, NCAAF and MLB are not tested. Only taken legs are used; skipped legs are not.
- Thresholds (5.5 min, 24 min, 8.5, 222, 3.0, 2.8 fouls, 12%, 12.2, 111) are not pre-registered in the ledger before evaluation.

## 5. KenPom connection

- **KenPom is connected and refreshing daily.** Signed-in browser capture writes `data/_guardian_paid_feeds/kenpom/<date>/` (summary, offense, defense, misc, height, pointdist; 365 teams). Snapshots exist for **Dec 26, 27, 28, 29 and 30, 2026**; Dec 30 was captured 6:39 AM PT. The credentials map lists the daily 6:15 AM PT paid-feed routine as working. Normalized copies are in `research/matchup_features/cos100_paid_feeds/normalized/`, and point-in-time gold tables `data/lake/layer=gold/paid_feeds/kenpom_team_ratings_pit.parquet` and `kenpom_four_factors_pit.parquet` (as_of Dec 26, 27, 28, 30).
- **Existing ingestion/use:** `research/leg_veto/kenpom_shadow.py` builds a KenPom expected total for NCAAB totals and flags games before Dec 26 as `lookahead_snapshot`. `research/creative/paid_feeds/ingest_paid_feeds.py` and the cos100 paid-feed scripts handle capture and normalization. Live R1 is a flat -0.90 logit shift on NCAAB total YES "until KenPom".
- **Are as-of KenPom ratings available to the NCAAB shadow models? No.** `build_and_validate_shadow_models.py` never reads KenPom. And all 169 matched NCAAB Kalshi legs are dated Dec 21 or earlier (latest Dec 21), before the first KenPom snapshot (Dec 26). Real KenPom as-of ratings therefore cannot be back-tested on those legs without lookahead.
- **What is missing:**
  1. KenPom history before Dec 26, 2026 (KenPom archive pages by date), if a real-KenPom backtest on Nov-Dec games is wanted.
  2. A usable substitute already exists: `research/creative/ncaab_dial/adj_ratings_pit.parquet`, point-in-time opponent-adjusted OE/DE/EM/tempo computed from games strictly before each date, seasons 2014-2027, 2027 season from Nov 2 to Dec 28. This gives as-of adjusted ratings for every pre-holdout NCAAB leg.
  3. A team crosswalk from Kalshi NCAAB event codes to KenPom team names for spreads and team totals (the totals crosswalk in `kenpom_shadow.py` can be reused).
  4. Wiring: join as-of ratings (KenPom snapshot dated before game day from Dec 27 on; adjusted PIT ratings before that) into the NCAAB spread, total and team-total shadow models, and log the snapshot date used.
  5. Forward slates (Dec 31 onward) can use the daily KenPom snapshot captured that morning, which is as-of and pre-tip.

## 6. Checklist summary

| Area | Assessment |
|---|---|
| 1 Data integrity | Shadow counts reproduce; unmatched 205 legs not reported; v2 provenance good. |
| 2 Leakage | Shadow walk-forward is causal; asks are placement-time by provenance. Telemetry skipped legs lack tip, so pre-tip is not enforced. Holdout untouched. |
| 3 Statistics | Shadow headline lacks CI and a price-only baseline; historical alt grid is self-generated. Hypotheses underpowered for 1-2 pp. |
| 4 Sports causality | Shadow models use only scores and rest; no KenPom, injuries, goalies. |
| 5 Full 2x2 | Hypotheses use taken legs only. |
| 7 Six sports | Hypotheses mostly NBA. Shadow covers six sports, but MLB and NCAAB team totals untested on Kalshi. |
| 8 Widening | Widening count inflated by correlated rungs and a favorable slate denominator. |
| 9 Own model, not Kalshi | Shadow qualifying legs are selected by ask band; model adds nothing beyond ask. |
| 11 Shadow vs live | All shadow; live config unchanged. |

## 7. Prioritized fix list

**Must fix before any of this is reported as final or used for picks**
1. **Shadow report (Modeling):** relabel the 106 legs / 90.57% as "ask-band candidates", not model-qualified legs. Add the price-only baseline (band 91.54%), the qualifying-vs-rest comparison, and the blend test. State that the model trails the market and adds no detectable information beyond the ask.
2. **Telemetry (Telemetry):** write full dropped records (tip, line, model_p, ask, team, player, sport) into `dropped_detail`, and add `price_or_rules` and `collapse` drops so every skipped leg is logged. Read `reasons` for tail_vet.
3. **Telemetry:** parse team from the ticker for props so teammate-out attaches to NBA/NFL props; enforce pre-tip for skipped legs by joining tip from `event_snapshot` when the leg has none.
4. **Shadow models (Modeling / NCAAB Specialist):** add as-of opponent-adjusted ratings to NCAAB: PIT adjusted ratings (`adj_ratings_pit.parquet`) for pre-holdout legs, KenPom snapshots dated before game day from Dec 27 onward. Same idea for NCAAF (opponent-adjusted SRS from prior games) and NBA/NHL/NFL (opponent-adjusted efficiency).

**Next (shadow upgrades to beat the market)**
5. **Injuries and goalies:** pre-tip Out/Doubtful rotation players from `injury_snapshot` (NBA/NFL/NHL, from Dec 23), with a rotation filter; NHL confirmed starting goalies from `goalie_snapshot` (fix the date-keyed cache and empty goalie names) and `data/nhl_goalie_pretip.sqlite3`; NFL starting QB status; MLB probable pitchers and lineups when the season returns.
6. **As-of timing:** use the latest snapshot strictly before the decision time and before tip; key injuries by game (event id / tip) rather than UTC fetch date; push the cutoff into SQL (`fetched_at <= cutoff`) and drop LIMIT 5000, or add an index.
7. **Recalibration:** fit a walk-forward recalibration of the shadow model per sport and market, then test whether model + sports features add to the ask in a blend. The promotion target is blend log loss below ask log loss with a clustered CI below zero, plus the 7-slate / 300-leg / 50-game forward gate. Market price may be a benchmark, not the leg probability.
8. **Distribution fixes:** correlated joint scores for NHL/MLB; heavier tails for NCAAB spreads; report side mix and correlation-adjusted leg counts.
9. **Matching:** add NHL and college abbreviation aliases to recover the 205 unmatched legs, and report unmatched counts.
10. **Widen the evaluation:** score historical Kalshi-like alt lines from sportsbook closing/as-of alt ladders where available, instead of the self-generated grid.

**Hypotheses**
11. Restate "0 of 12 passed" as "no effect larger than about 4-19 pp ruled out". Re-test with continuous features, log-loss deltas, skipped legs included, and all six sports. Pre-register thresholds. Accumulate forward pre-tip injury and goalie data from telemetry once fixes 2-3 land.

**Post-mortem v2 (nice-to-have)**
12. Address the hit-side luck tags and append the omitted ledger tests.

## Corrected numbers to use
- Shadow qualifying legs: 106 legs, 96 hits, 90.57% (Wilson 83.5-94.8%), but all 473 legs in the same ask band hit 91.54%, and the 367 the model rejected hit 91.83%. Treat as price selection.
- Per-date count: 7.1 qualifying legs per date with band legs (15 dates), not 13.3 per slate.
- Model vs market: Brier 0.1104 vs 0.0803, log loss 0.3717 vs 0.2824 (confirmed). Walk-forward blend does not beat the ask (log loss 0.2636 vs 0.2621).
- Matching: 1,717 of 1,922 matched (205 unmatched); outcomes verified on all matched legs.
- Hypotheses: 0 of 12 pass BH-FDR (confirmed); minimum detectable effects 4.0-19.2 pp.
- KenPom: daily snapshots Dec 26-30 2026 available; not used by the shadow models; no real KenPom as-of for the pre-holdout NCAAB legs (all on or before Dec 21).
