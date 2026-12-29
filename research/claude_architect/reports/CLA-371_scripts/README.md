# CLA-371 scripts: leg-selection rules for the "Not done" heading

Claude Architect, 2026-12-27 (evening PT). Research/spec only. No database opened, no network, no RFQ, no order. No outcome for a game on or after Dec 27 was read; the Dec 27 11:57 prewarm shadow pool is used for **prices only**.

All Python below ran in this session (`python3 CLA-371_scripts/<file>`), reading only extract files saved by earlier briefs.

| File | Role |
|---|---|
| `cla371_rules.py` | Rulebook prototype: vetoes V0–V8, tiers, rung builder, ticket lint, Dabble 16 selector, shadow row writer (`cla371.leg_rule.v1`, `cla371.rung.v1`, `cla371.dabble16.v1`) |
| `analyze.py a1` | Kalshi tracker panel (`CLA-268_scripts/stage1_legs_panel.jsonl`, `d26_res` rows dropped): fixed rule forward, rolling-origin cell-history veto, calibration, same-game co-miss → `out/a1_panel.json` |
| `analyze.py a2` | Placed legs (`CLA-361_scripts/tickets.jsonl`): class/band audit, same-game load, ticket lint replay → `out/a2_placed.json` |
| `analyze.py a3` | Dabble 16 (`CLA-088_scripts/legs_all.jsonl`, size 16, `q` present): calibration of q/pe/pm/pf by half, q bands, model-gap bands, residual correlation, slip stats → `out/a3_dabble.json`, `out/a3_slips.json` |
| `analyze.py a4` | Worked rungs from `CLA-360_scripts/shadow_legs_2026-12-27_1157.jsonl` → `out/a4_worked_rungs.json`, `out/shadow_legs_2026-12-27_1157_cla371.jsonl` |
| `analyze.py a5` | Dabble rebuild from each late date's own delivered legs (illustration only) → `out/a5_dabble_rebuild.json` |
| `capacity.py` | Pool capacity under relaxed caps; legs needed per rung → `out/capacity.json` |
| `analyze.py reddit`, `reddit_dec.py` | Screen of `research/discovery/reddit_alpha/posts.jsonl` for r/sportsbook and r/NBAanalytics |
| `test_cla371.py` | Sanity tests for the rulebook (all pass) |
| `multiple_testing_ledger.jsonl` | Eight tests counted (T1–T8) |

Golden values: panel rows 32,365 (22 slates Dec 3–26); fixed-rule forward admit n 4,601 hit .9039 ask .9027; placed tickets 162 / unique legs 3,539; Dabble size-16 rows 643 / unique 562 / complete slips 30 / perfect 0; Dec 27 strict pool reaches 8.0x posted with 23 legs.
