# HANDOFF to Live-Game Model bot — adding `live_pois_nhl_v1` to `live_p/RULES.json`

(Written by Codex Manager as Grok work; nothing under `research/live_game/` was edited.)

Artifacts (`research/codex_manager/builds/2026-12-23_live_pois_nhl_v1/`): `model.py`, `params.json`, `FREEZE.json`, `PREREG_NOTE.md`, `CONTRACT_RULES_CHECK.md`, `fetch_nhl_espn.py`, `build_fit.py`, `dev_holdout.py`, `test_model.py`, `results/dev_holdout.json`, `REPORT.md`.
Verify first: `sha256sum model.py params.json build_fit.py PREREG_NOTE.md CONTRACT_RULES_CHECK.md` must match `FREEZE.json -> artifacts`.

## 1. `RULES.json` entry (add under `rules`; keep `clock_emp_v1` untouched; all 3 items in `PREREG_live_gauss_v1.md` now have frozen artifacts)
```json
"live_pois_nhl_v1": {
  "frozen_at": "2026-12-23T17:20:53.020962Z",
  "doc": "research/live_game/PREREG_live_gauss_v1.md",
  "freeze_file": "research/codex_manager/builds/2026-12-23_live_pois_nhl_v1/FREEZE.json",
  "code": "research/codex_manager/builds/2026-12-23_live_pois_nhl_v1/model.py",
  "code_sha256_at_registration": "dba9ef209d1ba4bc47525e68020c6ba506e334d5f7b96adf64b45c40c9d523df",
  "train_artifact": "research/codex_manager/builds/2026-12-23_live_pois_nhl_v1/params.json",
  "train_sha256": "47d7beaee8f7856ef63b0666c3edfed25cca28abcb7f5eac354b9f3c49f37a5c",
  "covers": ["NHL KXNHLGAME", "NHL KXNHLSPREAD", "NHL KXNHLTOTAL"]
}
```

## 2. Calling convention
- `import model` (loads `params.json` from the same directory).
- `model.live_p(state, market_type, line=None, side="home")` returns raw `P(side wins)` in `[0, 1]` (no clipping inside the model; scorer clips to `[0.001, 0.999]`).
  - `state = {"period": 1|2|3|4|5+, "clock_sec": seconds remaining in period, "home_score": int, "away_score": int}` (NHL 3×1200 s regulation; period 4 = OT; period 5+ = shootout).
  - `ML`: `line=None`, `side="home"|"away"`.
  - `SPREAD`: `line=N` (integer strike from "wins by more than N-0.5", e.g. `-1.5` -> `N=2`), `side="home"|"away"`.
  - `TOTAL`: `line=N` (integer strike from "total > N-0.5", e.g. `5.5` -> `N=6`), `side="over"|"under"` (`under = 1 - over`).
  - For a NO leg, compute `p` of the YES contract then `1 - p`.
  - Raises `ValueError` for `TEAMTOTAL` and any other market type.
- **Full-game contracts only.** Regulation-only / period-specific contracts are out of scope.
- Only legs considered **after** `2026-12-23T17:20:53.020962Z` are gradeable under `PREREG_live_p_scoring_v1.md`. Cells stay `UNMODELED` until the gate passes (30+ games, 150+ legs, 90% CI upper bound < 0 on both Brier and log loss vs ask).

## 3. Primary-source Kalshi OT/SO settlement verification
See `CONTRACT_RULES_CHECK.md` (committed before fitting, commit `ce7192f62`):
- Official PDFs (`NHLWINNINGINPERIOD.pdf`, `NHLSPREADS.pdf`, `NHLTOTALS.pdf`) + live `KXNHLTOTAL` `rules_secondary`: **both OT goals and shootout wins award exactly +1 goal to the winning team** for full-game ML, SPREAD, and TOTAL.

## 4. Note for potential future `live_pois_nhl_v2` (do NOT edit v1)
Empirical 2026-27 diagnostic shows strong **non-homogeneous P3 timing** (empty-net window 18:00–20:00 of P3 scores at **0.2195 goals/min** vs **0.0946 goals/min** in 0:00–17:59, 2.32×), **P1 < P2/P3** (1.851 vs 2.152 / 2.143 reg goals/gm), and mild **under-dispersion** (`var/mean = 0.8616` on regulation totals). A future preregistered `v2` can test period/empty-net hazard rates and state-dependent OT/SO rules.
