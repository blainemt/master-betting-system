# HANDOFF to Live-Game Model bot — adding `live_gauss_ncaab_v1` to `live_p/RULES.json`
(Written by Grok work; I did NOT edit anything under research/live_game/.)

Artifacts (this folder): `research/codex_manager/builds/2026-12-11_live_gauss_ncaab_v1/` — `model.py`, `params.json`, `FREEZE.json`, `PREREG_NOTE.md`.
Verify first: `sha256sum model.py params.json` must equal `FREEZE.json -> artifacts`.

## 1. RULES.json entry (add under "rules"; remove/mark `live_gauss_v1` in "pending_rule_ids" as partially done — NBA TT and NHL parts remain pending)
```json
"live_gauss_ncaab_v1": {
  "frozen_at": "<FREEZE.json frozen_at_utc>",
  "doc": "research/live_game/PREREG_live_gauss_v1.md",
  "freeze_file": "research/codex_manager/builds/2026-12-11_live_gauss_ncaab_v1/FREEZE.json",
  "code": "research/codex_manager/builds/2026-12-11_live_gauss_ncaab_v1/model.py",
  "code_sha256_at_registration": "<FREEZE.json artifacts.model.py>",
  "train_artifact": "research/codex_manager/builds/2026-12-11_live_gauss_ncaab_v1/params.json",
  "train_sha256": "<FREEZE.json artifacts.params.json>",
  "covers": ["NCAAB ML", "NCAAB SPREAD", "NCAAB TOTAL", "NCAAB TEAMTOTAL"]
}
```
## 2. Calling convention
`import model` (params.json is loaded from the same dir); `model.live_p(state, market_type, line, side)` returns P(the named side wins).
- state = `{"period": 1|2|3+, "clock_sec": seconds left in the period, "home_score": int, "away_score": int}` (period 3+ = OT, 300 s each).
- ML: line=None, side home|away. SPREAD: integer strike N from "wins by more than N-0.5", side = the team named in the ticker (`home`/`away`).
  Pass N such that the contract settles on `margin > N - 0.5` (e.g. "wins by over 5.5" → N = 6).
- TOTAL: line = N (contract `total > N-0.5`), side over|under (under = 1 - over). TEAMTOTAL: line = N, side = team (home|away).
- Publisher: for a NO leg, compute p of the YES contract then 1 - p, as with `clock_emp_v1` (publish_live_p.py `model_nba`). Map team → home/away via the existing `team_side`.
- Set `rule_id: "live_gauss_ncaab_v1"` for rows with league NCAAB and series ML/SPREAD/TOTAL/TEAMTOTAL; only legs considered after the freeze timestamp are gradeable; cells = (rule_id x series), gate unchanged.
- The model is pure Gaussian; it does not know about fouls/possessions (v1 spec). Do not clip inside the model; the scorer clips to [0.001, 0.999].
