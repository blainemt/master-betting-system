# CLA-616 scripts — PP1 time-on-ice share × live/sharp-market integration (NHL-04)

Run order (all read-only on derived files; no database, no network). Python 3 ran in this session.

| Step | Script | Output |
|---|---|---|
| 0 | `p0_profile.py` | console profile of inputs |
| 1 | `p1_build.py` | `g616.jsonl` (317 games: goals/PP goals by period, net PP opportunities by period, P2→P3 PP carry seconds), `j616.jsonl` (2,871 graded legs ≤ Dec 26 with as-of PP class, quote path, DraftKings open/close, per-player in-game state) |
| 2 | `p2_checks.py` | parse/join checks (points parse = box G+A on 2,192/2,192; result vs box 2,109/2,110; mid_last = CLA-242 mid 2,164/2,166) |
| 3 | `p3_passes.py` | `res616.json` (calibration, passes A–G, walk-forward W), `live616.jsonl` (3,285 open-leg intermission rows) |
| 4 | `p4_leads.py` | `res616_leads.json` (walk-forward of leads, halves, DK×Kalshi interplay, booster strata, PP-aware live variant) |
| 5 | `p5_probe_pickcenter.py` | probe: ESPN grading pickcenter has DraftKings close only (no open) |
| 6 | `p6_replay_and_dabble.py` | `shadow_replay616.jsonl` (gate replay, schema `cla616.nhl04.live.v1`), `res616_replay.json` (verdict counts, live parity, Dabble class cells) |
| T | `test_cla616_gate.py` | 10 unit tests, all pass (`python3 test_cla616_gate.py`) |

Prototype: `cla616_pp1_live_gate.py` — `evaluate(leg, now_utc)`, `live_reprice_no()`, `slip_unit_lint()`.

Inputs: `CLA-242_scripts/shadow_legs_all.jsonl` (PP class, graded), `CLA-242_scripts/stage_a_games.jsonl` (allowlist of 317 games ≤ Dec 26),
`CLA-114_scripts/ft.jsonl` (tracker quote paths), `CLA-113_scripts/games_nhl.jsonl` (DraftKings open/close, 139 games Nov 27–Dec 21),
`CLA-152_scripts/dabble.jsonl` (graded Dabble NHL legs Oct 28–Dec 17), `data/raw/grading/espn_nhl_<gid>.json` opened only for allowlisted gids.

Sealed window: legs with slate_date ≥ 2026-12-27 are dropped in `p1_build.py` (`SEAL`); no Dec 27+ outcome was read.
Train/test split for walk-forward: slate date < 2026-12-13 / ≥ 2026-12-13 (`TRAIN_END` in `p3_passes.py`).
