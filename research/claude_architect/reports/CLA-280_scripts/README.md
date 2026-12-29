# CLA-280 scripts — A. Modeling & Features (shadow prototype)

Report: `../cla-280_implementation_prototype_a_modeling_features.md`.

Mine (written December 27, 2026, about 13:30–13:50 PT):
- `cla280_modeling_features.py`: standard library only; modes `selftest` (16 tests), `backtest`, `shadow --pool <prewarm pool json>`.
- `out/run_report.json`: every number in the report, plus half-life choices and calibration fits per date.
- `out/nba_leg_panel_features.jsonl`: 13,051 NBA tracker legs (Dec 3–25) with F1–F3 features, `p_cal`, `p_blend` and flags.
- `out/dabble_leg_features.jsonl`: 321 graded Dabble NBA legs with features.
- `out/nhl_goalie_wf.jsonl`: 6,052 NHL team-games with walk-forward P(No.1 starts). Schema `cla280.modeling_features.nhl_goalie.v1`.
- `out/shadow_legs_pool.jsonl`: 305 NBA `*PROT` YES records from today's pool. Schema `cla280.modeling_features.leg.v1`; `y` is null.
- `out_stdout.json`: console summary of the last run.

Check values:
- Mid ≥ 0.85, n 4,783: Brier mid 0.07839, p_cal 0.08175, p_blend 0.07846.
- NHL Brier 0.1992 / 0.2035 / 0.1983 by season.
- `MODEL_DISSENT` δ = 0.10.

Not mine (already present when I started; provenance unverified, not used):
`cal_by_date.jsonl, fwd_fc_rows.jsonl, legs_feat.jsonl, legs_in.jsonl, nba_asof.jsonl, nhl_goalie_start.jsonl, rungs.jsonl, shadow_legs_fwd_all.jsonl, team_budget.jsonl, team_budget_fwd.jsonl`
(timestamped 09:44–10:11 PT; apparently an earlier interrupted CLA-280 run).

Trap: `CLA-110_scripts/tg.jsonl` fields `stprev`, `st_*` and `qst` describe the realised starter and leak the label in a starter model. With `stprev`, the Brier score was 0.05.
