# NCAAB walk-forward paper research — December 4, 2026

**Result: no market-beating evidence.** The price-free model beats the home-rate and plain Elo baselines over 8,110 games, but loses to the de-vigged market on both the 49 timestamped near-tip quotes and 6,862 retrospectively labeled closes. The preregistered pass bar is not met: the timestamped sample has only 49 games, the model's loss is worse, and Holm-adjusted p is 1.000. The retrospective data are not a substitute for independently timestamped pre-tip closes. There were no bets, orders, external messages or database writes.

## Walk-forward results

A game is a unique completed ESPN event with two unequal final scores. Ratings were built from the 2022–23 season onward and evaluated on all 6,300 available finals from the full 2025–26 season and 1,810 2026–27 finals through Dec 3 ET. The model uses no prices. Predictions within the same ET calendar day share a state; a result is not used until its scheduled tip plus six hours is strictly earlier than midnight ET starting the prediction day. Six hours is a conservative availability proxy, not an actual final-receipt timestamp. The input is a present-day historical snapshot: known postponements, corrections and schedule revisions are not reconstructed as they were known at each historical date. All historical claims are retrospective; other research may have previously examined these games.

| Evaluation | n | Model LL / Brier | Earlier-home-rate LL / Brier | Plain Elo LL / Brier | De-vigged book LL / Brier |
|---|---:|---:|---:|---:|---:|
| All OOS games, 2025–26 + 2026–27 | 8,110 | 0.5493 / 0.1847 | 0.6217 / 0.2151 | 0.5690 / 0.1922 | — |
| 2025–26 | 6,300 | 0.5565 / 0.1878 | 0.6364 / 0.2222 | 0.5752 / 0.1950 | — |
| 2026–27 through Dec 3 | 1,810 | 0.5245 / 0.1738 | 0.5706 / 0.1906 | 0.5473 / 0.1823 | — |
| Same 49 timestamp-verified close-proxy games | 49 | 0.5534 / 0.1874 | 0.6466 / 0.2270 | 0.5795 / 0.1974 | 0.5287 / 0.1811 |
| Same 6,862 retrospective labeled-close games | 6,862 | 0.5760 / 0.1963 | 0.6582 / 0.2326 | 0.5910 / 0.2022 | 0.5192 / 0.1755 |

Market coverage: 49/8,110 (0.60%) with a quote observed within 15 minutes before the scheduled tip, Dec 1–2 2026; 6,862/8,110 (84.6%) with a provider-labeled close retrieved retrospectively. For the latter, 5,524/6,300 games in 2025–26 and 1,338/1,810 in 2026–27 match valid two-sided prices; DraftKings supplies 5,971, ESPN BET 891. None of these 6,862 source records was retrieved before its game tipped. The provider's `explicit_close` label is evidence of its retrospective field, not proof of the actual final pre-tip quote or that the field did not change later. The 49 individually timestamped prices are the last locally observed quote in the 15-minute window; even these need not be the final market close. Two-sided American odds are de-vigged by normalizing implied probabilities. Event ID, exact team orientation, quote time and price validity are checked. All comparisons are game-paired; the full-sample model scores should not be directly compared with market-covered subsamples.

For the 49-game pre-tip proxy, model minus market is +0.0247 LL and +0.00627 Brier, so the model is worse. Two-sided date-cluster sign randomization gives raw p=0.50 for both metrics, Holm-adjusted p=1.00 for both (only **two dates**, so inference is extremely coarse). The 6,862 retrospective matches have model minus market +0.0568 LL and +0.02077 Brier, raw p≈0.000010 and Holm p≈0.000020 for each across 180 dates, 100,000 sign draws, seed 20261204. These retrospective p-values describe this previously exposed archive, **not** a new prospective discovery or verified-close test. The Holm family is the LL and Brier comparisons, as preregistered.

Model reliability below is for **home-win probability**, with left-inclusive/right-exclusive bins. High predicted home probabilities were materially conservative here; that does not validate individual high-confidence picks.

| Bin | n | Mean predicted | Home wins | Observed win rate |
|---|---:|---:|---:|---:|
| 70–80% | 1,625 | 74.75% | 1,349 | 83.02% |
| 80–90% | 992 | 84.29% | 919 | 92.64% |

By season, 70–80% was 81.62% (n=1,219) in 2025–26 and 87.19% (n=406) in 2026–27; 80–90% was 92.04% (n=741) and 94.42% (n=251). Favorite-side bins, a complementary descriptive view, are 82.05% (n=1,889, mean prediction 74.66%) and 92.42% (n=1,068, mean prediction 84.23%). Results include neutral venues and non-D1 opponents when the source contains them; the very high favorite hit rate partly reflects the covered population and should not be generalized to market-covered games without checking.

Spread: for the last-observed-within-15-min proxy, the side favored by the fixed predicted margin covered in 28/52 games (53.85%, zero pushes), home-cover Brier 0.2573. For retrospectively labeled spreads it covered 3,585/7,155 (50.10%, zero pushes), Brier 0.2790. Spread probabilities assume an unfitted fixed normal margin SD of 13.5 points and are descriptive; they are not priced returns, and there is no claim of a spread edge.

## Model and forecast custody

The fixed model starts teams at 1500, carries 75% of deviations across seasons, and uses 65 Elo points of home court except at neutral sites. It updates on completed-game winners with K=20 and a capped square-root margin multiplier. Its forecast also uses half a point per day of rest difference, clipped to three days; unknown rest has zero effect. Predicted margin is the adjusted Elo difference divided by 16; logistic Elo gives home-win probability. The plain-Elo comparator uses identical home court, season carry and K=20, but no margin multiplier or rest. The home-rate baseline is the sequential empirical home rate with a Beta(1,1) prior. Parameters were chosen before computing this build's metrics, not optimized on its evaluation results; they are simple assumptions, not an established optimum. Scores include overtime, exclude tied or missing final scores, and do not include injuries.

[forecasts_frozen.jsonl](forecasts_frozen.jsonl) contains 142 paper forecasts, created at **2026-12-04 14:17:31.956776 UTC**: 21 for Dec 4 PT and 121 for Dec 5 PT. Every creation time precedes its scheduled start. The Dec 5 forecast state includes late Dec 3 games that did not pass the conservative six-hour cutoff for the Dec 4 day, but all input finals passed the six-hour cutoff before the actual freeze timestamp. There are no Dec 4 results in the input snapshot. The forecasts are neither refreshed nor changed in place; `study.py` refuses to overwrite them. Scheduled start times may change, and the model has no injury inputs.

[PREREG_NOTE.md](PREREG_NOTE.md) and [LOOK_REGISTRATION.md](LOOK_REGISTRATION.md) were written at 14:15:26 UTC, before this build's model results were inspected. The pass bar is lower model LL than de-vigged close, Holm p<0.05, n≥150. The historical report above is the one recorded look; the forward forecasts do not establish any prospective result. The requested separate `research/codex_manager/look_ledger/` registration was **not written** because the same request strictly limits writes to this build directory; the local registration contains the look and pass bar. This work does not modify or release any existing experiment's seal.

## Existing forward forecasts

The first pre-tip record for each distinct event in `research/ncaab/capture/forecasts/` matched 162 completed games: 62 Dec 1, 71 Dec 2 and 29 Dec 3. All first records were in `forecast_20261201T215407Z.parquet`, created before each matched tip. Their home-win LL is 0.4515 and Brier 0.1524; these are descriptive scores for the **existing capture model**, not this new model, nor an official release of its earlier sealed market experiment. Per-game probabilities, scores, timestamps and source files are in [capture_forward_grades.csv](capture_forward_grades.csv). The Dec 3 build's separate first 21 Dec 4 forecasts have zero finished matches as of the snapshot; all were still upcoming at freeze time. No frozen source files were altered.

## Source inventory

Counts below are observations at this build, may overlap heavily, and are not additive. The source inspection covers the named database families, raw capture directories, `data/cbb` and the identified ESPN-derived research caches; it does not assert that every generic or hashed file in the entire repository has been semantically classified.

| Source | NCAAB games/results and date range | Notes |
|---|---|---|
| `data/cbb/games.parquet` / capture scratch copy | 31,205 scheduled rows; 26,867 finals, Nov 7 2022–Dec 3 2026 ET | By ending season: 2023: 6,222 finals; 2024: 6,243; 2025: 6,292; 2026: 6,300; 2027: 1,810. Input snapshot copied into this build. Current schedule extends to Mar 7 2027 ET. |
| `data/cbb/schedule_{2023..2027}.parquet` | 6,261 / 6,249 / 6,299 / 6,318 / 6,078 schedule rows, Nov 7 2022–Mar 7 2027 ET | Overlapping normalized upstream ESPN/SportsDataverse records, including final scores and future schedule. |
| `data/cbb/scoreboard_*.json` and `summaries/` | 35 scoreboard files dated Nov 1–Dec 5 2026, 1,957 unique events, 1,810 final events; 1,810 summary files | Same current-season event population; raw receipt timestamps and versions also exist in `data/cbb/raw/` (8,093 files). |
| Dec 3 build `history_pre_2026-11-26.parquet` | 26,483 finals, Nov 7 2022–Nov 25 2026 ET | Deliberately stale copy; no separate new results. |
| `research/cbb_track_2026-11-30/data/games.parquet` | 31,203 schedules, 26,702 finals, Nov 7 2022–Mar 7 2027 scheduled | Earlier overlapping snapshot. |
| `research/college_pregame_2026-11-28/cbb_games.parquet` | 31,203 schedules, 26,587 finals, same scheduled span | Earlier overlapping snapshot. |
| `research/ideas/data_dig/clean/ncaab_espn_games_2026-11-01_2026-11-28.parquet` | 1,584 events, 1,580 finals, Nov 1–Nov 28 2026 | ESPN-derived overlapping extract. |
| `research/gamelines_rebuild_2026_11_04/cbb_walkforward_games.parquet` | 25,295 scored or forecast rows, Nov 7 2022–Nov 4 2026 | Derived historical research rows, not independent results. |
| `data/game_lines.db` | 252 CBB event rows Nov 29–Dec 4 2026; 201 game-results rows Nov 29–Dec 2 | 49 moneyline and 52 spread last-observed pre-tip within 15 minutes, all matched here. `game_events.completed` marks only 65: do not use that field alone as a final-results census. Raw receipts include `data/raw/game_lines_capture/` (2,626 files), `data/raw/cbb_game_lines_capture/` (79,480 files) and `data/raw/college_pregame/` (33,599 files), mixed receipts and overlapping snapshots, not 115,000 independent games. |
| `data/cbb/closing_lines.parquet` | 18,397 provider-labeled closing-line rows across ending seasons 2024–2027 | 5,445 / 5,763 / 5,748 / 1,441 per season; `closing_raw/` has 742 files. These are odds, not a separate result series. |
| `data/odds_hist.db` and `data/raw/odds_hist/` | **0 NCAAB** events and 0 NCAAB prop lines in database; locally present raw directory contains an archive pointer | Its sports are NFL, NBA and NHL. |
| `data/master.db`, `data/snapshots.db`, `data/pm.db` | **0 NCAAB event rows** in master or snapshot event tables; **0 NCAAB market rows** in `pm_markets` | Main event/snapshot market universes are NBA/NFL/NHL (master also 2 MLB); these databases do not supply NCAAB historical scores in those tables. |
| Other `data/*.db` (`dabble_board`, `lineups`, `x_news`) | No historical game-result table in their schemas | Board, lineup and news data respectively. |
| `research/college_basketball/espn_scoreboard_2026-11-30.json` | 178 event entries, 21 marked final, scheduled Nov 30–Dec 2 PT | Mixed schedules/odds sample; overlaps current ESPN data. |
| `research/availability/snapshots/2026-12-03/ncaab_scoreboard_0800PT.json` | 7 final event entries, Dec 2 2026 PT | Overlapping scoreboard sample. |
| `research/codex_manager/builds/2026-12-03_asof_capture/data/*mens-college-basketball*` | Dec 3 slate captured 3 times and Dec 4 once, 11,356 total records | These are timestamped schedules, coaches, player form and feature/missingness records, not an independent final-score history. None is required by this price-free model. |

`research/cbb/scores_*.json` are scored prediction/contract reports, rather than raw scoreboards; `research/ncaab/capture/settled_last_pretip.parquet` is a contract settlement/quote extract, not independent historical scores. Avoid double-counting all of these overlaps.

## Artifacts and verification

[study.py](study.py) creates the frozen forecasts and daily OOS rows using [games_snapshot.parquet](games_snapshot.parquet); [score.py](score.py) produces [results.json](results.json), [walkforward_games.csv](walkforward_games.csv), timestamp-verified matched prices, retrospective matches and forward grades. [retrospective_closes_snapshot.parquet](retrospective_closes_snapshot.parquet) preserves the line input. [validate.py](validate.py) passed checks for unique IDs, per-day cutoff, forecast timestamps and snapshot hash, pre-tip quote age and team mapping, and an independent recomputation of overall log loss. The historical six-hour availability assumption and retrospective provider-close limitations remain as stated above. Source databases were opened read-only; no service, watchdog, recorder or protected file was modified.
