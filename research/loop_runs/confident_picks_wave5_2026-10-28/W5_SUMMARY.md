# Worker 5 — 2026-10-28

## Changes
- Added `python3 scripts/daily_top_bets.py --dry-run --date YYYY-MM-DD` and `python3 scripts/saturday_nfl_slate.py --dry-run --date YYYY-MM-DD`. Read-only SQLite snapshots, no app imports, network, grading, orders, or older-date substitution. NFL date is the intended game date; run separately for Sunday/Monday. These are frozen research reports, not fresh injury-verified selection packets.
- Exit codes: 0 rows, 2 usage/date, 3 missing database/table/freeze, 4 saved empty freeze, 5 malformed data. JSON retains saved rules/exclusions and capture/version metadata.
- Paper bankroll examples expose saved `line_clv` and `prob_clv`, preserving zero. Missing values explicitly unavailable. Synthetic/replay results do not infer closing values.
- Home exposes saved unders readiness and empty NFL/NHL Alt50 rules/exclusions/verification. Unders no longer infers current qualification failure from an empty saved board.
- Launcher and supervisor have `--dry-run` dependency preflight with no locks, writes, starts, kills, or HTTP requests. Existing Linux flock, launcher/lifetime locks, safe PID checks and default scheduler-off supervisor remain intact. No supervisor installation or Mac changes.

## Routine diagnosis and remaining platform work
No named daily-top-bets or Saturday-NFL entrypoint/config/log existed in this checkout. `scripts/tonight_report.py` is a historical one-off hardcoded to October 21 and `/tmp/mb_dab.db`, not a daily routine. No external routine platform logs are available; external failure cause cannot be proved here. Wire the new explicit commands into that platform and handle missing/empty exit statuses as data readiness, then separately arrange capture and pregame injury verification. Existing historical report left intact.

## Streamlit twin
Inspected `/workspace/betting-streamlit`: standalone sanitized exported-snapshot viewer, intended to mirror frozen lists. This session permits writes only to `/workspace/master-betting` and `/tmp` with escalation disabled. No twin edits/commit possible. `publish.sh` untouched; neither repo pushed. No secrets copied or snapshot exports run.

Port text when twin becomes writable:
- HC is PAPER: Model ≥89%, ask ≤90¢, gap ≤15 percentage points, plus shared ticket safety gates. These cutoffs do not establish calibration or profitability.
- Unders require forward market evidence (≥100 legs and Wilson lower bound ≥60%) and eligibility/ticket gates. Empty lists must show exported freeze exclusion/readiness counters; distinguish absent export from zero admitted rows.
- Alt50 empty NFL/NHL boards should display exported rules/exclusions and verification drops, not imply there are no games. HC is a scan, not an order or accepted ticket.
- Saved CLV requires an actual captured close; missing is unavailable, never zero. Independent leg products are not validated same-game joint probabilities.

## Validation
31 tests plus 4 subtests passed across ops reports, paper bankroll, home, watchdog and status. Bash syntax checks passed for both launcher scripts. Dry runs checked without starting workers. Missing future NFL freeze returns 3 and no stale substitution. Daily report uses `list:daily_top50`.
