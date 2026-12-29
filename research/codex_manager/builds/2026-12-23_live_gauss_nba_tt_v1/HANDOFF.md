# HANDOFF to Live-Game Model bot — adding `live_gauss_nba_tt_v1` to `live_p/RULES.json`

(Written by Codex Manager as Grok work; nothing under `research/live_game/` was edited.)

Artifacts (`research/codex_manager/builds/2026-12-23_live_gauss_nba_tt_v1/`): `model.py`, `params.json`, `FREEZE.json`, `PREREG_NOTE.md`, `build_fit.py`, `dev_holdout.py`, `test_model.py`, `REPORT.md`.
Verify first: `sha256sum model.py params.json build_fit.py PREREG_NOTE.md` must match `FREEZE.json -> artifacts`.

## 1. `RULES.json` entry (add under `rules`; keep `clock_emp_v1` untouched; `live_pois_nhl_v1` remains pending)
```json
"live_gauss_nba_tt_v1": {
  "frozen_at": "2026-12-23T14:21:48.828552Z",
  "doc": "research/live_game/PREREG_live_gauss_v1.md",
  "freeze_file": "research/codex_manager/builds/2026-12-23_live_gauss_nba_tt_v1/FREEZE.json",
  "code": "research/codex_manager/builds/2026-12-23_live_gauss_nba_tt_v1/model.py",
  "code_sha256_at_registration": "9fd4f21ed7ce46dab5b23676d8f414faf738c7fb4ed6387f9f50bbd071f75921",
  "train_artifact": "research/codex_manager/builds/2026-12-23_live_gauss_nba_tt_v1/params.json",
  "train_sha256": "8818f365d9a3e08dcbeb8f4354683922680e4018e5d305806592eefa6c5045a3",
  "covers": ["NBA KXNBATEAMTOTAL"]
}
```

## 2. Calling convention
- `import model` (loads `params.json` from the same directory).
- `model.live_p(state, "TEAMTOTAL", line, side)` returns raw `P(team final > line - 0.5)` in `[0, 1]` (no clipping inside the model; scorer clips to `[0.001, 0.999]`).
  - `state = {"period": 1|2|3|4|5+, "clock_sec": seconds left in period, "home_score": int, "away_score": int}` (NBA 4×720 s regulation; period 5+ = 300 s OT).
  - `line`: Kalshi integer strike `N` such that contract settles on `team_final > N - 0.5` (i.e. `floor_strike + 0.5` if feed uses `.5`).
  - `side`: `"home"` or `"away"`. For a NO leg, compute `p` of the YES contract then `1 - p`.
  - Raises `ValueError` for `ML`, `SPREAD`, `TOTAL` so it cannot accidentally overlap `clock_emp_v1`.
- Only legs considered **after** `2026-12-23T14:21:48.828552Z` are gradeable under `PREREG_live_p_scoring_v1.md`. Cells stay `UNMODELED` until the gate passes (30+ games, 150+ legs, 90% CI upper bound < 0 on both Brier and log loss vs ask).
