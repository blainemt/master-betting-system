# Matchup feature feed (CM, Dec 8 2026)
All four terms in data/iteration/matchup_terms_v1.json stay live:false. Nothing here changes a served probability.

## Files
- engine/matchup_feed.py (new): as-of feed. `features(player, event_id, market, start_utc)` -> f_ewm3, b2b, opp_b2b (+ n_form, team, opp, asof_date, status, missing_box_games). `enrich(row)` returns a copy of a pick row with the three keys filled.
- engine/matchup_terms.py: `ctx_from_row` now fills f_ewm3/b2b/opp_b2b from the feed, but ONLY while some term is live (`any_live()`); with all terms off the feed is never called. `adjust` refactored into `_apply` (same formula); new `shadow(term, p, side, ctx)` = what a term would give regardless of its live flag (paper logging only).
- Wiring: the five pipelines already pass `ctx=matchup_terms.ctx_from_row(row)` (commit 690308293: capture_probabilities.py, unders_list.py, scripts/best20.py, scripts/daily_plan.py, engine/dabble_less_slips.py), so no pipeline source changed and no placement code was touched.
- tests/test_matchup_feed.py: 15 tests (synthetic as-of fixtures + parity with Matchup Engineer's research frames).
- proof_feed.py / proof_feed_run.txt / proof_feed_result.json: byte-identical proof (see PROOF_FEED.md).
- research/codex_manager/matchup_forward/: paper-only forward logger (forward_logger.py, run_forever.sh, forward_logger.pid, score_forward.py).

## Definitions (copied from research/matchup_features: p2_form.form_feats, features.schedule, features.build, PREREG_PHASE3.md)
- f_ewm3 = last value of pandas `Series(v).ewm(halflife=3, adjust=False).mean()` where v = the market's stat over the player's PRIOR box scores, game date strictly < the pick's game date, oldest to newest. Stat map: points->pts, rebounds->reb, assists->ast, threes->tpm, steals->stl, blocks->blk, PRA/PR/PA/RA = sum of components (every component must be present). Needs >= 3 prior games else None. Games with DNP / 0 minutes are not in the logs (build_logs.py rule). Term input is g = clip(log((f_ewm3+.5)/(projected_stat+.5)), +-1.5), signed by side (matchup_terms._x).
- b2b = 1 if the player's team's previous scheduled game (any ESPN scoreboard event dated >= 2026-10-20, played or not) was the previous calendar day (rest_days == 0), else 0. First game of the schedule -> 0.
- opp_b2b = same flag for the opposing team of that event.
- Game date = the ESPN scoreboard file date the event sits in; the player's team = team of his latest prior box score and must be one of the event's two teams (else b2b/opp_b2b None and status says so). Without the event in the schedule only f_ewm3 is computed, using the PT date of start_utc.
- Data = cached files only (data/raw/nba_v2/scoreboard, nba_v2/box, nba_v2/summary, nba_box): no DB, no network. `missing_box_games` counts the team's prior scheduled games with no cached box score (staleness flag; the feature then reflects fewer games, never a future game).
- NHL (nhl_b2b_side) is NOT fed: Matchup Engineer's NHL B2B needs the NHL stats-API TOI file (fetch_nhl_toi.py), and that term failed its retro gate. NHL rows still get ctx without b2b.

## As-of guarantees (tests/test_matchup_feed.py)
Changing the target game's own box line or adding later games does not move f_ewm3; the EWM equals pandas; DNPs excluded; min-3 rule; combo sums; b2b/opp_b2b from the schedule incl. unplayed future events; player team not in event -> None; and 550 random rows match Matchup Engineer's research frames exactly (f_ewm3 on 11,653 distinct player/date/market rows and b2b/opp_b2b on 2,507 rows: 0 differences in the full one-off check).
