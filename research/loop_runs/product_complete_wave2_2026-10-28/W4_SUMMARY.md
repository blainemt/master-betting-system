# Worker 4 — HC paper scanner

Implemented `hc_scanner.py`, a read-only CLI and reusable scanner, and `ui_hc_scanner.py` at `/hc?date=YYYY-MM-DD`. Minimal GET route in `app.py`; runbook section added. No order placement, acceptance, cancellation, logging, or network requests. No recorder, freshness, Alt50 ranking, or unders code edited.

Reads latest frozen list versions for the requested date from `list_snapshots`; missing sources produce an empty result. Original model probability takes precedence over blended/display hit probability. Uses shared `engine.parlay_rules` per-leg and ticket gates, preserving Model ≥89%, ask ≤90¢, gap ≤15 points, confirmed prop lineup, blowout, uniqueness, two-per-game, joint and EV floors. Deduplicates admitted legs and reports overlapping leg/ticket failure counts.

Exhaustively searches the top 24 admitted legs for the highest independent joint-hit estimate at each size 2–5; discloses truncation. Table contrasts hit chance with estimated Kalshi decimal/$10 gross return/net profit and Dabble standard All-In/Hedge reference returns by misses through `dabble_payouts`. Kalshi estimates include shared markup and fee; Dabble figures explicitly do not assert availability, adjustments or same-game eligibility. Probabilities are unproven and independence is an approximation.

Validation: `python3 -m pytest -q tests/test_hc_scanner.py tests/test_parlay_rules.py`. Fixtures cover valid combos, locked thresholds, model precedence, missing/nonfinite values, correlation/duplicate gates, missing lineup, EV rejection, exact-date/latest-version/read-only snapshot loading, bounded search disclosure, HTML escaping and rendering with network access blocked.

Local dated scan: `python3 -m hc_scanner --date 2026-10-28` considered 300 rows, admitted zero, returned no paper combos. Failure counts overlapped: confirmed lineup missing 300; model threshold 239; ask threshold/missing 215; blowout 52; bench/back-to-back 10. Sources comprise latest frozen Alt50 all/NBA/NFL/NHL, daily Top50, Top100 NBA/NHL and props50 NBA. Counts describe local snapshots at validation time and may change with newly frozen versions.

Final result: **39 tests passed**. Local commit was attempted but the environment mounts `.git` read-only: Git cannot create `.git/index.lock`. No commit or push occurred. Working-tree implementation is complete; unrelated concurrent edits in app/runbook were preserved.
