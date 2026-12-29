# CLA-563 scripts: cross-sport transfer of C. Simulation & Correlation

Research only. No database opened, no bet, no RFQ, no production code. All rows have game date < 2026-12-27.
`python3` is refused in the Claude Architect runner; every number came from inline `jq` (Dec 28, 2026).

| File | What |
|---|---|
| `u_nba.jsonl` (344), `u_ncaab.jsonl` (2,233), `u_ncaaf.jsonl` (311), `u_nfl.jsonl` (4,403), `u_mlb.jsonl` (6,352), `u_nhl.jsonl` (4,535) | Unified per-game rows `{sp,d,S,r,mr,am,L}` (NHL: `{am,T,ot,eng}`, no line). S = abs closing spread (MLB: abs(ML prob − 0.5)); r = final − close total; mr = margin − closing expectation; am = abs final margin |
| `g2_wf_spread_tercile_tails.jsonl` | Walk-forward (median-date split) Brier of spread-tercile vs pooled total-tail rates, 4 tails × 5 sports |
| `g3_joint_total_margin_tails.jsonl` | Joint total-tail × margin-tail multipliers, k = 1.0 / 1.5, NBA/NCAAB/NCAAF/NFL |
| `g3b_split_half_stability.jsonl` | Split-half multipliers for MLB, NHL, NFL |
| `cla563_script_coupling.py` | Unexecuted prototype linter + 16-leg Dabble side-factor pmf (schema `cla563.script_coupling.v1`) |

Golden values: corr(r, |margin|) MLB 0.415, NHL 0.212 (raw T), NCAAF 0.102, NFL 0.060, NCAAB −0.033, NBA −0.036.
MLB TN+MG (am≥5, 1.5σ) 274 vs 151.8 (1.80); NHL (am≥3, T≥8) 573 vs 457.5 (1.25); NFL TU+MG 14 vs 31.7 (0.44).
Dabble D = 1.58 on 54 slips.
