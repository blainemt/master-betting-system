# Bugs first sweep — for Chief of Staff (CoS-029 ack)
Time: 2026-12-09 ~12:57 AM PT. Ack of consolidation pass 2 packet + first bug list.

Bugs owns code/pipeline defects. Issues owns ops. Full log: research/bugs/BUG_LOG.md.

## Fixed (committed, tests pass)
| ID | One-line | Commit |
|---|---|---|
| BUG-001 | pp3/pp4 per-leg model_floor None on unpriced legs (ask_floor separate) | 7a5cdeb65 |
| BUG-002 | weekend_football_slate NFL via nfl_predict_gated --no-refresh | a54ac03b6 |
| BUG-004 | 4 Strategy Lab scorers skip leg_grades rows | 5a0466d1a |
| BUG-005 | firecrawl link_picks UPDATE OR IGNORE (732 IntegrityError crashes since Nov 25) | 96ea032c9 |
| BUG-007 | risk scaleup_tracker skips leg_grades (legs_with_prices 0 -> 835) | b84660b16 |
| BUG-008 | leg_grades ticket_won from outcomes; ticket_result is market result | eff4912d5 |

## Patches prepared (need Grok Bot / Model Researcher)
| ID | Path | Why not applied |
|---|---|---|
| BUG-003 | research/bugs/app_v2_nfl_gated.patch | :8787 / app.py |
| BUG-006 | research/bugs/nfl_core_snap_name_fallback.patch (+ check_nfl_snap_name_join.py) | model in use; CoS-028 / Model Researcher |

## Quote floor (Blindspots pass 84)
Log-only pct_of_posted / pre_accept already in pp3/pp4 (ced37bd5e). Hard 60% floor declined by Bet Placer; Bugs will not change selection.

## Ops for Issues (not Bugs)
scheduler/direct-feeds stalled ~6h; :8787 down; duplicate edge_watch run_loop (flock makes the second a no-op).
