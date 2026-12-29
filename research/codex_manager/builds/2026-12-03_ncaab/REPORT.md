# College game-line paper model and NHL partial grade

December 3, 2026 PT. The new college model has **not** been shown to beat the Kalshi ask. Eligible, timestamp-verified, unsealed 2026-27 out-of-sample comparisons scored in this build: **0**. Model/ask/blend log loss and Brier, 70–90% reliability, paper ROI and Holm-adjusted p are therefore **unavailable**, not zero and not a success. The forward test is registered; 21 Dec 4 paper forecasts are saved.

## NHL: Dec 3 partial results

The frozen snapshot contains 12 Dec 3 games. At 2026-12-04 05:18:56 UTC, [the public NHL scoreboard](https://api-web.nhle.com/v1/score/2026-12-03) reported 9 OFF/final and 3 LIVE. Grade winner including overtime/shootout and official final goals. All forecasts were recorded before start. These are partial descriptive scores, not the original preregistered all-settled assessment. The three pending games are Dallas–Seattle, Utah–Vegas, and Minnesota–Los Angeles.

| Outcome | Final n | Model log loss / Brier | Naive log loss / Brier |
|---|---:|---:|---:|
| Home win | 9 | 0.7007 / 0.2530 | 0.7209 / 0.2638 |
| Over 5.5 | 9 | 0.7153 / 0.2610 | 0.7189 / 0.2628 |
| Over 6.5 | 9 | 0.5711 / 0.1896 | 0.6326 / 0.2198 |

Naive probabilities are the respective empirical home-win and over rates in the 2022-23 through 2025-26 regular seasons in the frozen NHL history, not fitted to these nine results. Scores use the same games for model and baseline. A reliably mapped, timestamped pre-tip Kalshi ask or midpoint was not identified for this NHL grade, so its market comparison is unavailable. Nine games is too small for an edge claim. `nhl_partial_grade.json` records per-game inputs, pending IDs and receipt time; `grade_nhl.py` can rerun when the other games finish.

## What existing college work says

- `research/cbb`: independent opponent-adjusted offense, defense and pace model, early-season shrinkage and historical probability calibration. Its own report says no market-beating paired OOS edge has been established.
- `research/college_pregame_2026-11-28` and `research/college_basketball`: earlier game-line replay and market inventory. In exposed 2026-27 history, independent CBB models lost to the midpoint; the replay does not establish a prospective edge.
- `research/cbb_track_2026-11-30`: a price-free v2 plus prior-season-fitted travel adjustment was worse than the ask in its exposed winner, spread and total retrospective comparison. Earlier prices and results were already examined.
- `research/cbb_alt_coeffs_2026-11-30`: pace and other factor studies; pace related to total points but did not beat 2027 ask in the exposed replay. `research/ncaab` preregistered a later independent ask test; its ready data are embargoed.
- `research/college_predictor_fix_2026-11-28`: repaired the data/predictor path and team mapping; this does not establish an edge. `research/codex_cbb_model_2026-11-03` is empty.
- The build5 notes describe a provisional 2-point spread/total haircut and say the independent Exp 166 forward look decides its status. This build does not grade that look or alter that code.

## New candidate and why the comparison is pending

The candidate extends the existing efficiency/tempo ridge engine with frozen, locally copied inputs and a safe forward-output path. It is price-free, carries a prior-season rating shrink, home-court and neutral-court adjustment, season-trained margin/total calibration and early-season uncertainty. Home-win, spread-cover, over and under probabilities are included. It does **not** add a travel or rest feature; it does not know current injuries. Because the coefficient set was not retuned to missing roster participation, the calibration could be mismatched. This single candidate is not a proven best variant.

The fixed input history contains 26,483 finals, including 1,426 2026-27 games, through Nov 25 ET. It is intentionally stale to avoid entering the r223 window. The first forecast on Dec 4 is never replaced. For each run, forecast times are checked against individual starts, and future runs check the frozen model, calibration and history hashes. The first 21 forecasts were generated at 2026-12-04 05:14:26 UTC; all 21 reproduce from the frozen history and have future start times. Schedule data can change or be incomplete; it has no live cancellation or injury check.

The ledger identifies CBB Dec 1 shadow as CLOSED. The r223 forward window starts Nov 26 ET; round 450 and its shared capture path are sealed; the other listed embargoes and Exp 166 remain in force. Thus recent prices cannot simply be scored without establishing no overlap. The old `scored_contracts.parquet` retains prices but not each original candle's observation timestamp; the original candle parquet referenced by the older report was not found at its referenced path. The old replay was also previously examined. We did not claim it is a new, verified quote-timestamp sample. No eligible college look or model selection was performed here. This is a limitation of the work completed, not proof that no eligible source exists elsewhere.

**Boundary disclosure:** before locating the no-new-data guard's reference to the shared capture path, I read its capture and settlement source code, two ungraded quote records and a portion of its event map. I did not read a cohort settlement/outcome or calculate a result from that capture, and did not change it. The sealed path was not accessed again after the guard was found.

## Forward operation and verification

- Preregistration: `PREREG_NOTE.md`; the look ledger has `CBB-CM-2026-12-04-PRESAFE` as PLANNED, zero looks. A future look must wait for sample gates, all relevant seals, and verified exclusion of all overlapping protected observations. The plan cannot waive another experiment's seal.
- Run `PYTHONDONTWRITEBYTECODE=1 python3 research/codex_manager/builds/2026-12-03_ncaab/predict.py --date YYYY-MM-DD` for the PT slate. Without `--date` it uses the current PT date. It appends to `forward_forecasts.jsonl`, only once per game/model, and does not capture prices, execute bets, start services or touch live systems. Retain the printed outcome: an empty or stale schedule can produce zero forecasts.
- `test_forecasts.py`: two checks passed for cutoff, pre-tip timestamps, initial forecast reproducibility, complementary probabilities and monotonic line behavior. Repeating the Dec 4 command appended zero duplicates.
- Artifacts are about 1.3 MB including the pre-existing task log; no output approaches 50 MB. No database was opened for writing, no bets, orders, messages, deletion, push, or operational process change was made.
