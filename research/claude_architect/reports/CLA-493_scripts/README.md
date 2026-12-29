# CLA-493 scripts and extracts (follow-through on CLA-452, by sport)

Every number in the report comes from an inline single-line `jq` program run from `/workspace/master-betting`. This runner refused `python3`, `duckdb` and `jq -f`. No SQLite database was opened, and every graded row is from a game on or before Dec 26, 2026.

## Inputs

| Input | Use |
|---|---|
| `CLA-295_scripts/wf_plc.jsonl` (`kind=="leg"`) | 7,272 unique placed legs. Fields: `t`, `sd`, `sp`, `cls`, `gk` (game key), `a` (ask), `y`, `d` (game date), `copies`, `ck` |
| `research/loss_autopsy/legs_all.jsonl` | Ticket-legs with `result`, `kalshi_outcome`, `kalshi_value`, `cal_p`, `injury_at_entry`, box-score join fields |
| `CLA-452_scripts/tickets.jsonl` | 224 tickets, one row each; fully priced subset of 215 |
| `CLA-103_scripts/panel_trk.jsonl` | Offered tracker legs (`a`, `m` mid, `c` cal_p, `y`, `g` game) |
| `CLA-088_scripts/legs_u.jsonl` (`in16==true`) | Graded Dabble 16-slip legs (`pf`, `hit`, `side`, `ev`) |

## Conventions

- **Game-clustered z** = mean(r) / (sqrt(Σ_g R_g²) / n), where r = y − ask and R_g is the sum of r over game g. This is the same helper `st` as CLA-452.
- **Periods** are fixed calendar blocks: Nov 8–30, Dec 1–10, Dec 11–20, Dec 21–26.
- **Voids** (`result == "void"`) are removed before any ticket replay. `wf_plc` contains no void legs (verified in report §1).
- **Rolling gate (§3):** window [D−7, D−1], K = 20, NMIN = 50, TH = 0.97. This was the single pre-registered configuration. Program logic is in `vf_gate_wf.jq`; the run used the identical inline version, with parameters as literals and the `.jq` comments removed.
- **Tail totals (§5):** `cls=="game_line"`, the series contains `TOTAL`, sport ≠ ncaab, side no, ask ≥ 0.85. Per-game weighting averages y and ask within `gk`. The exact binomial uses a Lanczos log-gamma in jq.
- **Reuse within cell (§6):** each leg's residual minus its `ck` cell mean residual, then bucketed by `copies`.

## Outputs

`res_yes_floor_period.jsonl`, `res_offered_nba_period.jsonl`, `res_late_yes_sub96_split.json`, `res_sub96_selection.json`, `res_sub96_inj_role.json`, `res_vf_gate_wf_base.json`, `res_rescue_split.json`, `res_tail_total_wf.json`, `res_reuse_within_cell.json`, `res_dabble_side_wf.json`. Each file is keyed by the split it names; see the matching report section.

`cla493_shadow.py` is the standalone shadow-writer prototype for report §9. It was not executed.
