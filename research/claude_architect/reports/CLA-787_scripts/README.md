# CLA-787 scripts: walk-forward validation of CLA-750 (pass 3)

Backs `../cla-787_walk_forward_validation_follow_through_on_report_cla_750_cro.md`. Research only, December 28, 2026, 10:46–11:35 PT.
- No database, parquet, `-wal` or `-shm` file was opened. No network calls, orders or RFQs. No production file was edited.
- Every graded row is on a game dated before 2026-12-27. The placed-ticket replay drops any ticket with a leg dated 26DEC27 or later (by ticker date token) before counting.

Run every script with `python3 -P <absolute path>`. The `-P` flag stops the script's own folder being put first on the import path, because `inspect.py` here would shadow the standard-library module of that name. Each script writes its output files and a `.log` beside itself.

| Script | Inputs | Outputs | Report section |
|---|---|---|---|
| `wf_arms.py` | `../CLA-750_scripts/x2_events.jsonl`, `rows_nfl.jsonl`, `rows_mlb.jsonl` | `wf_events.jsonl` (all arms per event), `res_wf_cells.json`, `wf_arms.log` | W0–W3 |
| `wf_dabble16.py` | `wf_events.jsonl` | `res_wf_dabble16.json` | W4 |
| `wf_kalshi_legs.py` | `../CLA-635_scripts/st635.jsonl` | `res_wf_kalshi_legs.json` | W5 |
| `wf_placed_legs.py` | `data/real_kalshi_combos.jsonl` (`leg_grades` rows), `../CLA-077_scripts/nba_games.jsonl`, `../CLA-750_scripts/rows_nba.jsonl`, `rows_nfl.jsonl` | `res_w6_placed.json`, `w6b_nba_teamtotal_legs.jsonl` | W6 |
| `wf_pace_halves.py` | `wf_events.jsonl` | `res_wf_pace_halves.json` | W7 |
| `cla787_map_router.py` | (self-test reads the files above) | stdout | Prototype: R9″, selector, R14′, Dabble-16 builder |
| `inspect.py`, `inspect2.py`, `peek_tickets.py` | | stdout | Schema peeks (key counts only) |

## Key definitions

- **Event geometry** (reproduced from CLA-750; 0 mismatches):
  - Team floor YES "scores ≥ line": `x = line − 0.5 − imp`.
  - Team ceiling NO "scores ≤ line": `x = line + 0.5 − imp`.
  - The margin forms use `|me|` in place of `imp`, and `sm` in place of `st`.
- **NB:** `r = Σμ² / Σ((y − μ)² − μ)` over every MLB team-game dated before the event, with `μ = (T ± mh)/2`.
  - Floor: `P(Y ≥ S) = nbinom.sf(S − 1, r, r/(r + μ))`.
  - Ceiling: `P(Y ≤ U) = nbinom.cdf(U, r, r/(r + μ))`.
- **WFS:** per (sport, family), the arm with the lowest cumulative Brier over earlier test dates. N is used until 15 earlier dates exist.
- **SHIFT:** N plus a one-parameter logit offset fitted by Newton on earlier test events.
- **W4 builder:** exactly 16 legs at one rung k, at most 2 per game, R4 veto (fm_ceil with favourite tt_floor), R14 veto (both teams' tt on the same side, NBA or NFL), NCAAB excluded.
- **W5:** the family offset is fitted on earlier dates only (burn-in of 5 dates), for legs with mid ≥ 0.80 and width ≤ 5c.
- **W6:** latest `leg_grades` row per combo ticker. Leg hit = (market result == side). Unique (market ticker, side), using the median side ask.
  - NBA team-total strike convention: YES iff the team scores ≥ the strike number. It matched 152 of 152 joined legs.
  - Kalshi team codes are mapped to ESPN codes as GSW→GS, NYK→NY, SAS→SA, NOP→NO, UTA→UTAH, WAS→WSH.
