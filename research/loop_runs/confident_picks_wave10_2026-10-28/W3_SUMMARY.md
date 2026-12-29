# Worker 3 — completed

Verdict: **NOT-READY overall; INFEASIBLE-WITHOUT-RULE-CHANGE for NBA props YES in the archived cached universe.** See [ALGO_FEASIBILITY.md](ALGO_FEASIBILITY.md) for actionable counts and limitations.

Added `python3 -m research.cal89.wave10_backtest`: SQLite read-only, offline earliest-contract reconstruction across all list versions/pick logs and all locally gradeable live scan files. Reports model≥89, ask≤90, numeric 89∩90∩gap15, captured-role subset and actual current `parlay_rules.admit`, with market/timing/PT-night separation, calibration buckets, Brier, Wilson, coverage and exact captures. Later duplicates supply grades only; conflicting contracts excluded. No production threshold changes, orders or push.

Results: pregame picks model≥89 36/50; all-version lists 109/119. Numeric joints: picks 0, lists 19/22; full admitted pregame legs 0. Earliest live numeric joint 9/10; full admission 5/5, all game lines, one night (Wilson lower bound 56.6%). No admitted live props. Do not confuse earliest capture with previous first-threshold-crossing diagnostics.

NBA supply: 2,081 YES rows; affordable maximum 87.5106%; ≥89 rows start at 93¢. Current numeric 0; floor87 adds 1; ask92 adds 0; ask93 adds 1; gap20 adds 0. All lack captured role evidence. NHL points unders: 28 current numeric, 31 with gap20; none has confirmed role evidence. Historical model≥89 NHL unders 18/19 supply no priced joint validation.

Files: `research/cal89/wave10_backtest.py`, `W10_BACKTEST.md`, `w10_backtest.json`, compact frozen `w10_supply_capture.json`, `tests/test_cal89_wave10.py`, this summary and `ALGO_FEASIBILITY.md`. Supply capture freezes the earlier W8 reconstruction fields; no dependency on its untracked JSON. Historical Kalshi pick prices are execution-price proxies, not guaranteed best asks; source cohorts overlap and are never pooled. Unknown model fields remain unknown.

Validation: `python3 -m research.cal89.wave10_backtest`; `python3 -m pytest -q tests/test_cal89_wave10.py tests/test_parlay_rules.py tests/test_cal89_report.py tests/test_cal89_scarcity.py tests/test_cal89_nhl_unders.py` — **47 passed**. Requested local commit message: `Wave10 W3: parlay_rules backtest + 89∩90 feasibility`.

Commit blocked by environment: `.git` is mounted read-only; `git add` and `git commit` fail creating `.git/index.lock` with `Read-only file system`. No files were staged and no commit was created. All seven scoped deliverables remain in the workspace. Approval policy is never, so this worker cannot escalate the mount permission.
