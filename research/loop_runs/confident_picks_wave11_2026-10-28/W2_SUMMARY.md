# Wave11 W2 — Placeable pool expansion

Added scheduled pregame Kalshi props with captured prices to the existing game ML/spread/total and YES/observed-NO ladder pool. Added source and per-cohort missing-model diagnostics. Newly calibrated Model % overrides stale frozen p_model values. Admission still calls unchanged engine.parlay_rules.admit.

Reconstructed both PT dates at 2026-10-28T19:10:00Z using current local model artifacts, read-only SQLite transactions and disabled sockets. This is cached evidence, not live quote validation or immutable historical replay. No orders or network requests. Counts represent candidate observations; sources can overlap.

| Date | Cohort | Candidates | Scored | Model ≥89% | Ask ≤90¢ | Both | Numeric | Full admit |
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

Numeric means Model ≥89%, 0 < captured ask ≤90¢, and Model minus ask ≤15 percentage points. Full admit includes all role, risk and market-specific gates.

Observed scored expansion versus the earlier placeable_expand audit: **0 on both dates**. The added scheduled-prop source contains no qualifying observations in this cache. Existing game and NHL/NFL ladder candidates were already included; broadening acquisition cannot create supported model outputs.

Zero-admit structural reasons:

- NBA YES props at asks ≤90¢ still top out at 87.51% Model (threes), below 89%. Higher-confidence strikes cost over 90¢.
- NHL points unders have 28 numeric passes on Oct 28; NFL props have 20 on Oct 29. Full admission rejects them for missing confirmed starter/lineup evidence. No participation status was inferred.
- Game candidates remain unscored: NBA/NHL game artifacts are retired, totals lack a supported model, and no matching supported NFL game forecast exists in the cached date window. NHL goals props also lack cached model coverage.

Validation: `python3 -m pytest -q tests/test_placeable.py tests/test_parlay_rules.py` — **50 passed**. Includes admission boundaries, observed NO prices, explicit integer-contract semantics, unsupported model exclusion, scheduled-prop source filtering, and calibrated probability precedence. `git diff --check` passed for scoped code. Rules file SHA-256: `87ae9cf058931039e30649a897af1ec59ee26879f2296d55c035f54b54e16283` (unchanged from prior audit).

Evidence: `research/cal89/placeable_wave11_expansion_2026-10-28.json`. No UI change required; existing frozen readiness diagnostics remain applicable.
