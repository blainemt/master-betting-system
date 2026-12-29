# Wave11 deep backtest — NOT-READY

Earliest exact contract capture before threshold/grade filtering, later grades supply outcomes only. All list versions diagnostic; source cohorts overlap, never pool. Binary outcomes only; no retrospective lineup inference. Post-start picks are not validation of live models. Live v1 scans: earliest ticker capture, local finals only, no refit. PT event-start nights (live filenames PT). Descriptive Wilson ignores game correlation. Current admit called directly; missing evidence fails closed. pick_log venue_implied is a logged Kalshi execution-price proxy, not a proven historical best ask; Dabble prices excluded. List yes_ask has no venue fallback unless Kalshi. Supply uses archived W8 reconstruction, not current executable quotes.

All 18 floor/cap/gap combinations are counterfactual numeric filters. Captured-role counts are not full admissions. No policy constants are patched.

New binary source/timing nights since Wave10: none available locally. No outcomes were invented to extend the calendar.

| Source/timing/market | Filter | Wins/n | Hit | Wilson 95% | Mean model | Games |
|---|---|---:|---:|---|---:|---:|
| list_snapshots/pregame/all | model_ge89 | 109/119 | 91.6% | 85.2%–95.4% | 95.8% | 14 |
| list_snapshots/pregame/all | joint_89_90_gap15 | 19/22 | 86.4% | 66.7%–95.3% | 96.4% | 8 |
| list_snapshots/pregame/all | full_admit | 0/0 | — | —–— | — | 0 |
| list_snapshots/pregame/nba_ml | model_ge89 | 0/0 | — | —–— | — | 0 |
| list_snapshots/pregame/nba_ml | joint_89_90_gap15 | 0/0 | — | —–— | — | 0 |
| list_snapshots/pregame/nba_ml | full_admit | 0/0 | — | —–— | — | 0 |
| list_snapshots/pregame/nba_other_props | model_ge89 | 79/85 | 92.9% | 85.4%–96.7% | 96.3% | 11 |
| list_snapshots/pregame/nba_other_props | joint_89_90_gap15 | 18/21 | 85.7% | 65.4%–95.0% | 96.4% | 8 |
| list_snapshots/pregame/nba_other_props | full_admit | 0/0 | — | —–— | — | 0 |
| list_snapshots/pregame/nba_props_yes | model_ge89 | 12/15 | 80.0% | 54.8%–93.0% | 93.4% | 7 |
| list_snapshots/pregame/nba_props_yes | joint_89_90_gap15 | 1/1 | 100.0% | 20.7%–100.0% | 96.6% | 1 |
| list_snapshots/pregame/nba_props_yes | full_admit | 0/0 | — | —–— | — | 0 |
| list_snapshots/pregame/nba_spread | model_ge89 | 0/0 | — | —–— | — | 0 |
| list_snapshots/pregame/nba_spread | joint_89_90_gap15 | 0/0 | — | —–— | — | 0 |
| list_snapshots/pregame/nba_spread | full_admit | 0/0 | — | —–— | — | 0 |
| list_snapshots/pregame/nba_total | model_ge89 | 0/0 | — | —–— | — | 0 |
| list_snapshots/pregame/nba_total | joint_89_90_gap15 | 0/0 | — | —–— | — | 0 |
| list_snapshots/pregame/nba_total | full_admit | 0/0 | — | —–— | — | 0 |
| list_snapshots/pregame/nhl_ml | model_ge89 | 0/0 | — | —–— | — | 0 |
| list_snapshots/pregame/nhl_ml | joint_89_90_gap15 | 0/0 | — | —–— | — | 0 |
| list_snapshots/pregame/nhl_ml | full_admit | 0/0 | — | —–— | — | 0 |
| list_snapshots/pregame/nhl_other_props | model_ge89 | 0/0 | — | —–— | — | 0 |
| list_snapshots/pregame/nhl_other_props | joint_89_90_gap15 | 0/0 | — | —–— | — | 0 |
| list_snapshots/pregame/nhl_other_props | full_admit | 0/0 | — | —–— | — | 0 |
| list_snapshots/pregame/nhl_points_under | model_ge89 | 18/19 | 94.7% | 75.4%–99.1% | 95.3% | 2 |
| list_snapshots/pregame/nhl_points_under | joint_89_90_gap15 | 0/0 | — | —–— | — | 0 |
| list_snapshots/pregame/nhl_points_under | full_admit | 0/0 | — | —–— | — | 0 |
| list_snapshots/pregame/nhl_spread | model_ge89 | 0/0 | — | —–— | — | 0 |
| list_snapshots/pregame/nhl_spread | joint_89_90_gap15 | 0/0 | — | —–— | — | 0 |
| list_snapshots/pregame/nhl_spread | full_admit | 0/0 | — | —–— | — | 0 |
| list_snapshots/pregame/nhl_total | model_ge89 | 0/0 | — | —–— | — | 0 |
| list_snapshots/pregame/nhl_total | joint_89_90_gap15 | 0/0 | — | —–— | — | 0 |
| list_snapshots/pregame/nhl_total | full_admit | 0/0 | — | —–— | — | 0 |
| live_scans_v1/live/all | model_ge89 | 37/39 | 94.9% | 83.1%–98.6% | 95.0% | 3 |
| live_scans_v1/live/all | joint_89_90_gap15 | 9/10 | 90.0% | 59.6%–98.2% | 92.9% | 2 |
| live_scans_v1/live/all | full_admit | 5/5 | 100.0% | 56.6%–100.0% | 94.5% | 2 |
| live_scans_v1/live/nba_ml | model_ge89 | 1/1 | 100.0% | 20.7%–100.0% | 98.6% | 1 |
| live_scans_v1/live/nba_ml | joint_89_90_gap15 | 0/0 | — | —–— | — | 0 |
| live_scans_v1/live/nba_ml | full_admit | 0/0 | — | —–— | — | 0 |
| live_scans_v1/live/nba_props_yes | model_ge89 | 12/14 | 85.7% | 60.1%–96.0% | 94.1% | 3 |
| live_scans_v1/live/nba_props_yes | joint_89_90_gap15 | 0/1 | 0.0% | 0.0%–79.3% | 91.1% | 1 |
| live_scans_v1/live/nba_props_yes | full_admit | 0/0 | — | —–— | — | 0 |
| live_scans_v1/live/nba_spread | model_ge89 | 10/10 | 100.0% | 72.2%–100.0% | 95.5% | 1 |
| live_scans_v1/live/nba_spread | joint_89_90_gap15 | 5/5 | 100.0% | 56.6%–100.0% | 93.7% | 1 |
| live_scans_v1/live/nba_spread | full_admit | 3/3 | 100.0% | 43.8%–100.0% | 94.9% | 1 |
| live_scans_v1/live/nba_total | model_ge89 | 14/14 | 100.0% | 78.5%–100.0% | 95.2% | 2 |
| live_scans_v1/live/nba_total | joint_89_90_gap15 | 4/4 | 100.0% | 51.0%–100.0% | 92.3% | 1 |
| live_scans_v1/live/nba_total | full_admit | 2/2 | 100.0% | 34.2%–100.0% | 93.8% | 1 |
| pick_log/post_start/all | model_ge89 | 0/0 | — | —–— | — | 0 |
| pick_log/post_start/all | joint_89_90_gap15 | 0/0 | — | —–— | — | 0 |
| pick_log/post_start/all | full_admit | 0/0 | — | —–— | — | 0 |
| pick_log/post_start/nba_ml | model_ge89 | 0/0 | — | —–— | — | 0 |
| pick_log/post_start/nba_ml | joint_89_90_gap15 | 0/0 | — | —–— | — | 0 |
| pick_log/post_start/nba_ml | full_admit | 0/0 | — | —–— | — | 0 |
| pick_log/post_start/nba_other_props | model_ge89 | 0/0 | — | —–— | — | 0 |
| pick_log/post_start/nba_other_props | joint_89_90_gap15 | 0/0 | — | —–— | — | 0 |
| pick_log/post_start/nba_other_props | full_admit | 0/0 | — | —–— | — | 0 |
| pick_log/post_start/nba_props_yes | model_ge89 | 0/0 | — | —–— | — | 0 |
| pick_log/post_start/nba_props_yes | joint_89_90_gap15 | 0/0 | — | —–— | — | 0 |
| pick_log/post_start/nba_props_yes | full_admit | 0/0 | — | —–— | — | 0 |
| pick_log/post_start/nba_spread | model_ge89 | 0/0 | — | —–— | — | 0 |
| pick_log/post_start/nba_spread | joint_89_90_gap15 | 0/0 | — | —–— | — | 0 |
| pick_log/post_start/nba_spread | full_admit | 0/0 | — | —–— | — | 0 |
| pick_log/post_start/nba_total | model_ge89 | 0/0 | — | —–— | — | 0 |
| pick_log/post_start/nba_total | joint_89_90_gap15 | 0/0 | — | —–— | — | 0 |
| pick_log/post_start/nba_total | full_admit | 0/0 | — | —–— | — | 0 |
| pick_log/post_start/nhl_ml | model_ge89 | 0/0 | — | —–— | — | 0 |
| pick_log/post_start/nhl_ml | joint_89_90_gap15 | 0/0 | — | —–— | — | 0 |
| pick_log/post_start/nhl_ml | full_admit | 0/0 | — | —–— | — | 0 |
| pick_log/post_start/nhl_other_props | model_ge89 | 0/0 | — | —–— | — | 0 |
| pick_log/post_start/nhl_other_props | joint_89_90_gap15 | 0/0 | — | —–— | — | 0 |
| pick_log/post_start/nhl_other_props | full_admit | 0/0 | — | —–— | — | 0 |
| pick_log/post_start/nhl_spread | model_ge89 | 0/0 | — | —–— | — | 0 |
| pick_log/post_start/nhl_spread | joint_89_90_gap15 | 0/0 | — | —–— | — | 0 |
| pick_log/post_start/nhl_spread | full_admit | 0/0 | — | —–— | — | 0 |
| pick_log/post_start/nhl_total | model_ge89 | 0/0 | — | —–— | — | 0 |
| pick_log/post_start/nhl_total | joint_89_90_gap15 | 0/0 | — | —–— | — | 0 |
| pick_log/post_start/nhl_total | full_admit | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/all | model_ge89 | 36/50 | 72.0% | 58.3%–82.5% | 94.9% | 12 |
| pick_log/pregame/all | joint_89_90_gap15 | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/all | full_admit | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/mlb_ml | model_ge89 | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/mlb_ml | joint_89_90_gap15 | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/mlb_ml | full_admit | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/mlb_spread | model_ge89 | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/mlb_spread | joint_89_90_gap15 | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/mlb_spread | full_admit | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/mlb_total | model_ge89 | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/mlb_total | joint_89_90_gap15 | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/mlb_total | full_admit | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/nba_ml | model_ge89 | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/nba_ml | joint_89_90_gap15 | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/nba_ml | full_admit | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/nba_other_props | model_ge89 | 32/42 | 76.2% | 61.5%–86.5% | 95.2% | 10 |
| pick_log/pregame/nba_other_props | joint_89_90_gap15 | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/nba_other_props | full_admit | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/nba_props_yes | model_ge89 | 3/7 | 42.9% | 15.8%–75.0% | 92.9% | 4 |
| pick_log/pregame/nba_props_yes | joint_89_90_gap15 | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/nba_props_yes | full_admit | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/nba_spread | model_ge89 | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/nba_spread | joint_89_90_gap15 | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/nba_spread | full_admit | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/nba_total | model_ge89 | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/nba_total | joint_89_90_gap15 | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/nba_total | full_admit | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/nfl_ml | model_ge89 | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/nfl_ml | joint_89_90_gap15 | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/nfl_ml | full_admit | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/nfl_other_props | model_ge89 | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/nfl_other_props | joint_89_90_gap15 | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/nfl_other_props | full_admit | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/nfl_spread | model_ge89 | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/nfl_spread | joint_89_90_gap15 | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/nfl_spread | full_admit | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/nfl_total | model_ge89 | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/nfl_total | joint_89_90_gap15 | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/nfl_total | full_admit | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/nhl_ml | model_ge89 | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/nhl_ml | joint_89_90_gap15 | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/nhl_ml | full_admit | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/nhl_other_props | model_ge89 | 1/1 | 100.0% | 20.7%–100.0% | 93.5% | 1 |
| pick_log/pregame/nhl_other_props | joint_89_90_gap15 | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/nhl_other_props | full_admit | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/nhl_points_under | model_ge89 | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/nhl_points_under | joint_89_90_gap15 | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/nhl_points_under | full_admit | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/nhl_spread | model_ge89 | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/nhl_spread | joint_89_90_gap15 | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/nhl_spread | full_admit | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/nhl_total | model_ge89 | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/nhl_total | joint_89_90_gap15 | 0/0 | — | —–— | — | 0 |
| pick_log/pregame/nhl_total | full_admit | 0/0 | — | —–— | — | 0 |

## Night inventory

| Source/timing/PT night | Captures | Binary | Other |
|---|---:|---:|---:|
| list_snapshots/pregame/2026-10-21 | 455 | 413 | 42 |
| list_snapshots/pregame/2026-10-22 | 69 | 69 | 0 |
| list_snapshots/pregame/2026-10-28 | 318 | 0 | 318 |
| list_snapshots/pregame/2026-10-29 | 11 | 0 | 11 |
| live_scans_v1/live/2026-10-21 | 818 | 818 | 0 |
| pick_log/post_start/2026-10-20 | 799 | 666 | 133 |
| pick_log/post_start/2026-10-21 | 3 | 3 | 0 |
| pick_log/pregame/2026-10-21 | 5199 | 4128 | 1071 |
| pick_log/pregame/2026-10-22 | 2267 | 1881 | 386 |
| pick_log/pregame/2026-10-23 | 90 | 90 | 0 |
| pick_log/pregame/2026-10-28 | 3487 | 0 | 3487 |
| pick_log/pregame/2026-10-29 | 86 | 0 | 86 |

JSON includes all 18 scenarios per source/timing/market, role subsets, night filters, calibration buckets, Brier scores and audit rows. No pooling across sources or model versions. Descriptive Wilson intervals ignore within-game dependence; many scenario comparisons are exploratory, not independent validations.

Reproduce: `python3 -m research.cal89.wave11_backtest`.
