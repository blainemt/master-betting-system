# Exp 159 forward watch: NBA game total under after a team's OT game (scout-2026-11-28-11)
Frozen Dec 3 2026 ~2:10 AM PT, before any Dec 3+ outcome. Paper only. This is a LEAD from 20 in-sample games, not an edge.

- Universe: NBA regular-season games with tip on or after 2026-12-03 in data/game_lines.db (read-only).
- Exposure: at least one team's previous game in the same season (by game_date) has game_results.ot = 1. Both teams must have a previous game on record.
- Line: last ESPN pregame total (closing_status = observed_pregame) fetched before start_utc. Pushes dropped.
- Outcome: under = final total (incl. OT) < line.
- Look: when 30 exposed forward games have settled (expect roughly mid-January). Count only until then.
- PASS: under rate >= 0.58 AND one-sided exact binomial p < 0.05 vs 0.50, AND exposed minus same-window control >= +5pp. Otherwise FAIL; no re-cut.
- Scorer: exp159_post_ot_under.py logic with the date filter set to >= 2026-12-03 (no other change).
- Caveat: game_results covers 299 NBA games through Dec 1; a missing game can make "previous game" wrong. Check coverage at the look.
