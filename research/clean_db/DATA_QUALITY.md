# Clean DB data-quality report

Built 2026-12-28 21:00 PT. Database: /var/tmp/clean_db/betting_clean.db (462.8 MB).

This snapshot predates two builder changes that apply from the next nightly rebuild: closing lines from odds_api_historical are added, and game-line keys with swapped home/away orientation are skipped. The current report is always at /var/tmp/clean_db/DATA_QUALITY.md and in the data_quality table.

## Row counts

| Table | Rows |
|---|---:|
| bet_legs | 23,091 |
| bets | 674 |
| build_info | 27 |
| event_xref | 65,348 |
| events | 45,187 |
| kalshi_series | 67 |
| markets | 81 |
| model_predictions | 78,211 |
| odds_quotes | 1,507,635 |
| players | 2,647 |
| results | 36,335 |
| sport_aliases | 33 |
| sports | 10 |
| team_aliases | 1,880 |
| teams | 1,377 |
| unmapped_ids | 234 |

## Event coverage by sport

| Sport | Events | First | Last | Final |
|---|---:|---|---|---:|
| cbb | 28715 | 2022-11-07 | 2027-01-11 | 27852 |
| cfb | 123 | 2026-11-26 | 2027-01-02 | 0 |
| mlb | 2 | 2026-10-23 | 2026-10-28 | 2 |
| nba | 4364 | 2023-10-24 | 2026-12-29 | 481 |
| nfl | 7561 | 1999-09-12 | 2027-01-04 | 7516 |
| nhl | 4422 | 2023-10-10 | 2026-12-29 | 484 |

## Crosswalk coverage (IDs per scheme)

| Sport | espn | oddsapi | gameline | nflverse | kalshi | events with 2+ schemes |
|---|---:|---:|---:|---:|---:|---:|
| cbb | 28653 | 6172 | 1374 | 0 | 581 | 7128 |
| cfb | 123 | 25 | 0 | 0 | 51 | 70 |
| mlb | 2 | 0 | 0 | 0 | 0 | 0 |
| nba | 491 | 4339 | 488 | 0 | 368 | 491 |
| nfl | 151 | 1280 | 7519 | 7397 | 496 | 7516 |
| nhl | 496 | 4397 | 485 | 0 | 460 | 629 |

## Checks

| Severity | Check | Sport | n | of | Detail |
|---|---|---|---:|---:|---|
| warn | bets_dabble_missing_stake | all | 16 | 34 |  |
| warn | bets_dabble_no_legs | all | 4 | 34 |  |
| warn | bets_dabble_settled_missing_pnl | all | 22 | 34 | excluded from $ P&L |
| warn | bets_dabble_unknown_sport | all | 4 | 34 |  |
| warn | bets_kalshi_fill_vs_fair_gt_1_5 | all | 2 | 640 | execution audit treats >1.5 as suspect |
| warn | kalshi_hint_conflict | cbb | 1 |  | 26DEC10LBSUILST: sidecar=cbb:2026-12-08:longbeachstatebeach@sanjosestatespartans vs codes=cbb:2026-12-10:longbeachstatebeach@illinoisstateredbirds (codes win on exact date, else unmapped) |
| warn | kalshi_hint_conflict | nhl | 2 |  | 25DEC20DETWSH: pm_map_events=nhl:2025-12-21:wsh@det vs codes=nhl:2025-12-20:det@wsh (codes win on exact date, else unmapped); 26APR11WSHPIT: pm_map_events=nhl:2026-04-12:pit@wsh vs codes=nhl:2026-04-11:wsh@pit (codes win on exact date, else unmapped) |
| warn | possible_duplicate_events | cbb | 24 |  | same home team on the same date from different sources, left unmerged |
| warn | possible_duplicate_events | nfl | 4 |  | same home team on the same date from different sources, left unmerged |
| warn | score_conflicts_between_sources | all | 26 | 36335 | cbb:2026-12-05:villanovawildcats@saintjosephshawks: kept 74-68 [cbb.games], other 68-74 [game_lines]; cbb:2026-12-09:robertmorriscolonials@duquesnedukes: kept 43-66 [cbb.games], other 66-43 [game_lines]; cbb:2026-12-12:wisconsinbadgers@villanovawildcats: kept 52-60 [cbb.games], other 60-52 [game_lines]; cbb:2026-12-13:mcneesecowboys@loyolamarymountlions: kept 75-56 [cbb.games], other 56-75 [game_l |
| warn | unmapped_event_bet_legs | cbb | 11 | 1323 | rows kept with event_id NULL |
| warn | unmapped_event_bet_legs | cfb | 388 | 574 | rows kept with event_id NULL |
| warn | unmapped_event_bet_legs | cwbb | 4 | 4 | rows kept with event_id NULL |
| warn | unmapped_event_bet_legs | mlb | 9 | 9 | rows kept with event_id NULL |
| warn | unmapped_event_bet_legs | nba | 21 | 13807 | rows kept with event_id NULL |
| warn | unmapped_ids_bet_legs_kalshi | all | 234 |  | 234 distinct ids, 433 affected rows; see table unmapped_ids |
| ok | bets_dabble_pnl_mismatch | all | 0 | 34 |  |
| ok | bets_dabble_stale_open | all | 0 | 34 | open ticket older than 2 days |
| ok | bets_kalshi_missing_stake | all | 0 | 640 |  |
| ok | bets_kalshi_no_legs | all | 0 | 640 |  |
| ok | bets_kalshi_pnl_mismatch | all | 0 | 640 |  |
| ok | bets_kalshi_settled_missing_pnl | all | 0 | 640 | excluded from $ P&L |
| ok | bets_kalshi_stale_open | all | 0 | 640 | open ticket older than 2 days |
| ok | bets_kalshi_unknown_sport | all | 0 | 640 |  |
| ok | bets_kalshi_won_with_missed_leg | all | 0 | 640 |  |
| ok | cross_sport_links_bet_legs | all | 0 |  |  |
| ok | cross_sport_links_event_xref | all | 0 |  |  |
| ok | cross_sport_links_model_predictions | all | 0 |  |  |
| ok | cross_sport_links_odds_quotes | all | 0 |  |  |
| ok | cross_sport_links_results | all | 0 |  |  |
| ok | foreign_key_orphans | all | 0 |  | PRAGMA foreign_key_check clean |
| ok | unmapped_event_bet_legs | nfl | 0 | 3019 | rows kept with event_id NULL |
| ok | unmapped_event_bet_legs | nhl | 0 | 4355 | rows kept with event_id NULL |
| ok | unmapped_event_model_predictions | cbb | 0 | 8416 | rows kept with event_id NULL |
| ok | unmapped_event_model_predictions | nba | 0 | 44197 | rows kept with event_id NULL |
| ok | unmapped_event_model_predictions | nfl | 0 | 4347 | rows kept with event_id NULL |
| ok | unmapped_event_model_predictions | nhl | 0 | 21251 | rows kept with event_id NULL |
| info | bets_dabble_missing_placed_at | all | 17 | 34 |  |
| info | bets_kalshi_missing_fill_vs_fair | all | 151 | 640 |  |
| info | bets_kalshi_missing_joint_prob | all | 373 | 640 |  |
| info | bets_kalshi_missing_placed_at | all | 7 | 640 |  |
| info | dabble_non_ticket_groups_excluded | all | 6 |  | drafts, variants and candidate pools in dabble_ledger.csv |
| info | game_lines_collapsed_game_lines | all | 40107 | 1123019 | distinct (event, book, market, phase) kept out of source rows |
| info | game_lines_collapsed_gap_capture | all | 1053 | 1268702 | distinct (event, book, market, phase) kept out of source rows |
| info | game_lines_collapsed_gap_capture_cbb | all | 1498 | 1667771 | distinct (event, book, market, phase) kept out of source rows |
| info | ledger_rows_read | all | 2392 |  |  |
| info | legs_missing_ask | all | 3586 | 23091 |  |
| info | legs_missing_model_p | all | 9449 | 23091 |  |
| info | legs_no_readable_label | all | 0 | 23091 |  |
| info | legs_prop_without_player | all | 18 | 23091 |  |
| info | legs_result_open_or_unknown | all | 1410 | 23091 |  |
| info | master_quotes_window | all | 600000 | 20138211 | latest pregame quote per (event,book,market,player,line,selection) from the newest 600000 source rows |
| info | real_bets_files_linked | all | 427 |  | receipts/leg files tied to a ledger ticket by ticker, order id or filename |
| info | receipt_only_bets_added | all | 0 |  |  |
| info | sidecar_snapshots_collapsed | all | 174015 | 174015 | kept latest pre-tip snapshot per ticker+side (16179); skipped {'ticket_missing': 815} |
| info | source_unavailable | all | 1 |  | data/odds_api_historical: not loaded in this build; the next rebuild adds it |
| info | unfilled_resting_orders_excluded | all | 1 |  |  |
| info | xref_espn_anchor | all | 29749 |  |  |
| info | xref_espn_shared_id | all | 1 |  |  |
| info | xref_espn_source_link | all | 166 |  |  |
| info | xref_gameline_anchor | all | 7548 |  |  |
| info | xref_gameline_duplicate_gameline_id | all | 1 |  |  |
| info | xref_gameline_shared_espn_id | all | 2302 |  |  |
| info | xref_gameline_teams_date | all | 15 |  |  |
| info | xref_kalshi_cbb_kalshi_event_map | all | 4 |  |  |
| info | xref_kalshi_kalshi_code_date | all | 762 |  |  |
| info | xref_kalshi_ledger_leg | all | 146 |  |  |
| info | xref_kalshi_pm_map_events | all | 508 |  |  |
| info | xref_kalshi_sidecar | all | 458 |  |  |
| info | xref_kalshi_snapshots_ladder | all | 78 |  |  |
| info | xref_nflverse_shared_id | all | 15 |  |  |
| info | xref_nflverse_source_link | all | 7382 |  |  |
| info | xref_oddsapi_anchor | all | 7890 |  |  |
| info | xref_oddsapi_duplicate_oddsapi_id | all | 179 |  |  |
| info | xref_oddsapi_teams_date | all | 8123 |  |  |
| info | xref_oddsapi_teams_date_pm1 | all | 21 |  |  |
