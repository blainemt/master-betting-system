# Wave10 W2 — placeable coverage, 2026-10-28

No fully admitted legs exist from non-prop/game-line paths, or from props, in either audited date. Rules remain unchanged.

Cache cutoff: 2026-10-28 19:10 UTC (12:10 PT). Master and snapshots opened read-only in transactions; network sockets disabled. No API spending, orders, or pushes. Counts are candidate observations, not deduplicated contracts; frozen picks, master quotes and ladders can overlap.

Existing entry paths: all four configured leagues (NBA/NFL/NHL/MLB); captured prop YES asks via top_lists.kalshi_prop_rows; captured prop NO asks via cached_extra_rows; frozen pregame Kalshi game ML/SPREAD/TOTAL picks; explicit master game asks; and both observed spread/total ladder asks. Each uses the existing calibrated top_lists model adapter and unchanged parlay_rules.admit. NHL unders were already included; NFL is date-scoped, so its cached Oct 29 slate was audited separately.

Coverage additions: ML ladder rows with a null strike now enter when captured YES-team metadata maps unambiguously to one event team. Explicit integer greater-than game contracts now map to mathematically equivalent half-point strikes (including the equality outcome on NO); original captured_line is retained. Missing/ambiguous metadata still fails closed. This cache contains neither ML ladder rows nor integer game thresholds, so observed candidate/scored expansion is zero.

| Slate | League / market | Candidates | Scored | Model ≥89 | Ask ≤90 | 89∩90 | 89∩90∩gap | Full admit |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 2026-10-28 | mlb|SPREAD | 12 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-10-28 | mlb|TOTAL | 19 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-10-28 | nba|ML | 24 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-10-28 | nba|PROP:player_assists | 750 | 744 | 3 | 614 | 0 | 0 | 0 |
| 2026-10-28 | nba|PROP:player_points | 904 | 898 | 2 | 795 | 0 | 0 | 0 |
| 2026-10-28 | nba|PROP:player_points_rebounds_assists | 389 | 383 | 0 | 345 | 0 | 0 | 0 |
| 2026-10-28 | nba|PROP:player_rebounds | 1020 | 1012 | 22 | 822 | 0 | 0 | 0 |
| 2026-10-28 | nba|PROP:player_threes | 1037 | 1029 | 13 | 868 | 0 | 0 | 0 |
| 2026-10-28 | nba|SPREAD | 1506 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-10-28 | nba|TOTAL | 1391 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-10-28 | nhl|ML | 8 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-10-28 | nhl|PROP:player_goals | 461 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-10-28 | nhl|PROP:player_points | 423 | 423 | 95 | 358 | 31 | 28 | 0 |
| 2026-10-28 | nhl|SPREAD | 64 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-10-28 | nhl|TOTAL | 132 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-10-28 | **Total** | 8140 | 4489 | 135 | 3802 | 31 | 28 | 0 |
| 2026-10-29 | nba|ML | 6 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-10-29 | nfl|ML | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-10-29 | nfl|PROP:player_pass_yds | 26 | 26 | 3 | 23 | 0 | 0 | 0 |
| 2026-10-29 | nfl|PROP:player_reception_yds | 246 | 202 | 41 | 173 | 12 | 11 | 0 |
| 2026-10-29 | nfl|PROP:player_receptions | 152 | 122 | 34 | 94 | 9 | 8 | 0 |
| 2026-10-29 | nfl|PROP:player_rush_yds | 86 | 40 | 6 | 34 | 1 | 1 | 0 |
| 2026-10-29 | nfl|SPREAD | 100 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-10-29 | nfl|TOTAL | 76 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-10-29 | nhl|ML | 22 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-10-29 | nhl|SPREAD | 176 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-10-29 | nhl|TOTAL | 375 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-10-29 | **Total** | 1267 | 390 | 84 | 324 | 22 | 20 | 0 |

Numeric gap means model minus ask ≤15 percentage points (the exact directional admission rule). Model failures are excluded before numeric counts; a zero scored cell is not a measured zero-probability estimate.

Structural constraints:

- NBA: highest served calibrated Model at ask ≤90¢ is 87.5106%; no NBA prop reaches the numeric intersection. The 40 NBA Model ≥89 candidates all ask above 90¢.
- NHL: 28 point-prop observations meet all numeric thresholds, but every scored NHL prop lacks the required confirmed starter/participation and lineup evidence. Goals have no supported cached model.
- NFL Oct 29: 20 props meet numeric thresholds; all scored NFL props lack the confirmed starter/lineup evidence required by the unchanged generic prop gate. Oct 28 has no NFL candidates.
- All game lines: 3,156 Oct 28 and 757 Oct 29 candidate observations were evaluated and rejected for missing supported cached model. NBA/NHL game forecasts are retired in game_model/runtime; totals lack a projected-total model, and no NFL cached forecast resolves these contracts. Do not substitute sportsbook no-vig probabilities for Model %. Historical game_lines.db is not a source of supported model forecasts or Kalshi asks.
- Integer and ML snapshot coverage is now supported conservatively, but no such newly supported captures exist here; no fabricated prices, complemented YES prices, or relaxed evidence gates were used.

Validation: 56 focused tests pass (tests/test_placeable.py, tests/test_live_placeable.py, tests/test_parlay_rules.py), including snapshot ML team ambiguity, integer settlement on both sides, exact numeric gap boundary, and numeric-versus-full cohort counts. engine/parlay_rules.py is untouched; its SHA-256 is recorded in the research JSON.

Detailed evidence: research/cal89/placeable_expand_2026-10-28.json. Cohort counters now ship in placeable.build output, including model-excluded cohorts, so future captures expose coverage without changing admission.

Commit status: attempted the requested local commit, but the environment mounts `.git` read-only. `git add` failed with `fatal: Unable to create '/workspace/master-betting/.git/index.lock': Read-only file system`; nothing was staged or committed. Intended commit message: `Wave10 W2: expand placeable pool (rules unchanged)`. Only the four W2 files listed above were passed to `git add`; unrelated worker changes remain untouched.
