# Wave14 W3 — algorithm backtest extension

**SYSTEM READY / TONIGHT EMPTY remains the supplied operational status. Historical ≥89% reliability is NOT SUPPORTED by this audit.**

Offline robustness extension of frozen Wave13 earliest-contract history. No new graded nights are created. Model≥89%, ask≤90¢, gap≤15 points and explicit boolean starter AND in_lineup remain fixed. Confirmed cohorts require a player; team markets appear only in numeric diagnostics. This script does not re-run the full production admission or ticket scanner and cannot establish executable supply.

| League/source/timing/market | Numeric wins/graded (selected) | Nights | Game-balanced hit | Largest game share | Leave-night-out hit range | Confirmed wins/graded |
|---|---:|---:|---:|---:|---|---:|
| nba/list_snapshots/pregame/nba_ml | 0/0 (0) | 0 | — | — | — | 0/0 |
| nba/list_snapshots/pregame/nba_other_props | 18/21 (22) | 1 | 87.5% | 19.0% | — | 0/0 |
| nba/list_snapshots/pregame/nba_props_yes | 1/1 (1) | 1 | 100.0% | 100.0% | — | 0/0 |
| nba/list_snapshots/pregame/nba_spread | 0/0 (0) | 0 | — | — | — | 0/0 |
| nba/list_snapshots/pregame/nba_total | 0/0 (0) | 0 | — | — | — | 0/0 |
| nba/live_scans_v1/live/nba_ml | 0/0 (0) | 0 | — | — | — | 0/0 |
| nba/live_scans_v1/live/nba_props_yes | 0/1 (1) | 1 | 0.0% | 100.0% | — | 0/0 |
| nba/live_scans_v1/live/nba_spread | 5/5 (5) | 1 | 100.0% | 100.0% | — | 0/0 |
| nba/live_scans_v1/live/nba_total | 4/4 (4) | 1 | 100.0% | 100.0% | — | 0/0 |
| nba/pick_log/post_start/nba_ml | 0/0 (0) | 0 | — | — | — | 0/0 |
| nba/pick_log/post_start/nba_other_props | 0/0 (0) | 0 | — | — | — | 0/0 |
| nba/pick_log/post_start/nba_props_yes | 0/0 (0) | 0 | — | — | — | 0/0 |
| nba/pick_log/post_start/nba_spread | 0/0 (0) | 0 | — | — | — | 0/0 |
| nba/pick_log/post_start/nba_total | 0/0 (0) | 0 | — | — | — | 0/0 |
| nba/pick_log/pregame/nba_ml | 0/0 (0) | 0 | — | — | — | 0/0 |
| nba/pick_log/pregame/nba_other_props | 0/0 (0) | 0 | — | — | — | 0/0 |
| nba/pick_log/pregame/nba_props_yes | 0/0 (0) | 0 | — | — | — | 0/0 |
| nba/pick_log/pregame/nba_spread | 0/0 (0) | 0 | — | — | — | 0/0 |
| nba/pick_log/pregame/nba_total | 0/0 (0) | 0 | — | — | — | 0/0 |
| nba/real_kalshi/post_start/nba_props_yes | 0/0 (0) | 0 | — | — | — | 0/0 |
| nba/real_kalshi/pregame/nba_props_yes | 0/0 (0) | 0 | — | — | — | 0/0 |
| nhl/list_snapshots/pregame/nhl_ml | 0/0 (0) | 0 | — | — | — | 0/0 |
| nhl/list_snapshots/pregame/nhl_other_props | 0/0 (0) | 0 | — | — | — | 0/0 |
| nhl/list_snapshots/pregame/nhl_points_under | 0/0 (0) | 0 | — | — | — | 0/0 |
| nhl/list_snapshots/pregame/nhl_spread | 0/0 (0) | 0 | — | — | — | 0/0 |
| nhl/list_snapshots/pregame/nhl_total | 0/0 (0) | 0 | — | — | — | 0/0 |
| nhl/pick_log/post_start/nhl_ml | 0/0 (0) | 0 | — | — | — | 0/0 |
| nhl/pick_log/post_start/nhl_other_props | 0/0 (0) | 0 | — | — | — | 0/0 |
| nhl/pick_log/post_start/nhl_spread | 0/0 (0) | 0 | — | — | — | 0/0 |
| nhl/pick_log/post_start/nhl_total | 0/0 (0) | 0 | — | — | — | 0/0 |
| nhl/pick_log/pregame/nhl_ml | 0/0 (0) | 0 | — | — | — | 0/0 |
| nhl/pick_log/pregame/nhl_other_props | 0/0 (0) | 0 | — | — | — | 0/0 |
| nhl/pick_log/pregame/nhl_points_under | 0/0 (0) | 0 | — | — | — | 0/0 |
| nhl/pick_log/pregame/nhl_spread | 0/0 (0) | 0 | — | — | — | 0/0 |
| nhl/pick_log/pregame/nhl_total | 0/0 (0) | 0 | — | — | — | 0/0 |

## Model-only concentration (diagnostic, before price and participation)

| Cohort | Wins/graded | Nights | Leave-night-out hit range |
|---|---:|---:|---|
| nba/list_snapshots/pregame/nba_other_props | 79/85 | 1 | — |
| nba/list_snapshots/pregame/nba_props_yes | 12/15 | 3 | 76.9%–100.0% |
| nba/live_scans_v1/live/nba_ml | 1/1 | 1 | — |
| nba/live_scans_v1/live/nba_props_yes | 12/14 | 1 | — |
| nba/live_scans_v1/live/nba_spread | 10/10 | 1 | — |
| nba/live_scans_v1/live/nba_total | 14/14 | 1 | — |
| nba/pick_log/post_start/nba_other_props | 0/0 | 1 | — |
| nba/pick_log/pregame/nba_other_props | 32/42 | 3 | 75.6%–100.0% |
| nba/pick_log/pregame/nba_props_yes | 3/7 | 1 | — |
| nba/real_kalshi/pregame/nba_props_yes | 1/1 | 1 | — |
| nhl/list_snapshots/pregame/nhl_points_under | 18/19 | 1 | — |
| nhl/pick_log/pregame/nhl_other_props | 1/1 | 2 | 100.0%–100.0% |

## Interpretation and limits

All numeric-joint evidence in this frozen archive is concentrated in single-night cohorts, leaving no scored remainder when that night is removed. Model-only cohorts above provide broader sensitivity diagnostics but cannot validate the stricter joint selection.

Selection precedes grade availability: ungraded selected contracts remain in the denominator reported as selected, but never become losses or wins. The JSON includes per-night coverage, mean model, Brier, leg-level Wilson intervals, omitted-night metrics and unknown game/date counts. Unknown dates contribute only to overall metrics; unknown games never become a shared fabricated game. Game IDs are clustered with event night. Game-balanced hit averages each known game’s leg hit fraction equally; it is a sensitivity diagnostic, not a ticket hit rate or dependence-adjusted confidence interval. Largest game share uses all graded legs as denominator, with missing-game coverage shown separately in JSON.

Leave-one-night-out removes each known event night in turn without fitting, tuning or changing the selection rule. A single-night cohort has no scored remainder. The range measures historical concentration; it is not prospective validation or a confidence interval. Sources overlap and remain separate, as do league, timing and market. Post-start pregame probabilities cannot validate a live estimator. Wilson intervals remain independent-leg descriptions and do not account for clustering.

The numeric NHL and live cohorts cannot substitute for confirmed pregame NHL points-under evidence or NBA PROP YES evidence. A high numeric hit rate with zero confirmed observations does not establish the required admission probability. Synthetic confirmation fixture success establishes pipeline behavior only; it supplies no empirical outcomes. No threshold search, outcomes enrichment, external API calls, DB mutations, app restart or order submission occurs.

Next evidence needed: freeze pregame model, executable ask and timestamped confirmed participation together, select by unchanged production rules, then grade future nights and paper tickets. Until then, retain current policy and distinguish numeric candidates from placeable tickets.

Input SHA256: `a7f844c9dfd70b6385df42665f715b14b0d0e52f2c659f2c75a49f4b74f4f0b7`. Inherited excluded conflicts: `{'pick_log': 0, 'list_snapshots': 45}`.

Reproduce: `python3 -m research.cal89.wave14_backtest`.
Tests: `python3 -m pytest -q tests/test_cal89_wave14.py tests/test_cal89_wave13.py tests/test_cal89_ticket_backtest.py`.
