# NBA injury refresh

The daily predictor now checks ESPN injury snapshot freshness against the earliest scheduled tip on the requested slate. Within three hours of tip it refreshes a snapshot older than 90 minutes; from 90 minutes before tip onward it also requires a snapshot fetched no earlier than that boundary. Missing snapshots are fetched. A fetch creates `<slate-date>_T<HHMM>.json`, with HHMM in Pacific time, and preserves the original dated file as an audit copy. The source file's modification time records the retrieval time; preserve that timestamp when copying snapshots. Fetch errors stop prediction rather than silently using stale data. `cached()` is unchanged for other callers.

For an ESPN Out row, probable, questionable, cleared, available, will play or expected to play wording makes the effective status Questionable, unless an explicit exclusion such as ruled out or season-ending takes precedence. This affects both zeroing and the v3 missing-teammate inputs. Each output player records the raw and effective statuses, source filename and fetch timestamp; the output also records file-level `fetched_at`. This is a wording classifier, not independent proof that a player played. Conflicting or historical statements can still require review.

Counts below are rows marked Out by the old status-only rule but conditional under the new wording rule, read from the exact dated files. The new false-Out count is zero by this definition; it is not a box-score validation of actual participation.

| Slate date | Old false-Out rows | New false-Out rows |
|---|---:|---:|
| 2026-11-25 | 5 | 0 |
| 2026-11-26 | unavailable (file missing) | unavailable |
| 2026-11-27 | 9 | 0 |
| 2026-11-28 | 4 | 0 |
| 2026-11-29 | 7 | 0 |
| 2026-11-30 | 2 | 0 |
| 2026-12-01 | 5 | 0 |

The finding's November 28 count of five includes LaMelo Ball, whose comment says he was previously questionable but was ruled out; the explicit exclusion takes precedence here.

Run `python3 models/v2/nba/predict_daily.py --date YYYY-MM-DD` within 90 minutes before the earliest tip, then re-run before later decisions if the latest snapshot is over 90 minutes old. This command writes the regular prediction file; do not run it solely as a test if that file must be preserved. The refresh applies to the earliest slate tip, not individual game tips. The predictor does not schedule itself.

Forward note for Bet Placer: reject legs with `model_p >= 0.999`. This change does not implement that rule.

## Tip-window scheduler

The earlier earliest-tip limitation above is superseded: `fetch_injuries_fresh` checks every upcoming tip whose 90-minute window has opened. Each player row now includes `game_tip_utc`, `injury_fetched_at`, and `injury_age_min_at_tip` (minutes between fetch and that game's tip). Bet Placer can use those exact fields to judge each game's forecast age; later games in the same daily file can still have age greater than 90 minutes until their own window runs. These fields describe the injury snapshot, not necessarily the generation time.

Preview with `python3 research/codex_manager/nba_injury_scheduler.py --dry-run`. To start separately when authorized, run `bash research/codex_manager/ensure_nba_injury_scheduler.sh`; this change does not start it. The loop polls today and tomorrow in Pacific time, clusters tips within 20 minutes of the first tip in a group, and schedules each group 75 minutes before its latest tip. It skips a group once its earliest game tips. Successful windows persist in `research/codex_manager/logs/nba_injury_scheduler_state.json`; failures retry before tip. The PID, lock and log are in that same logs directory, with the main log named `nba_injury_scheduler.log` (times in the log follow the host timezone; printed schedule timestamps are UTC). Previous predictions are copied when possible to `data/predictions/archive/nba_<date>_<fetched_at HHMM>.json`, using UTC for HHMM; collisions receive a numeric suffix. Archives are best effort. A scheduler outage that lasts past a window cannot be recovered after tip.

## Per-game forecast preservation

Each build refreshes only scheduled games that are still before tip. For started games it carries forward the latest row with both its injury fetch and forecast build before that game's tip, searching the existing daily file and the exact matching files in `data/predictions/archive/`. Games without a verifiable pre-tip row appear in `skipped_started_games`. Each build also writes a separate `nba_<date>_<HHMM>.json` copy using Pacific time; same-minute collisions receive a numeric suffix. The daily file's `fetched_at` describes the new injury snapshot, while each new row has its own `forecast_built_at` and `injury_fetched_at`.

Consumers must select **per game** the latest row with `injury_fetched_at < game_tip_utc`; never use the file-level timestamp to decide a game's eligibility. Also require a pre-tip forecast build when that timestamp is available. After 6:15 PM PT on December 2, count the rows in `data/predictions/nba_2026-12-02.json` whose `injury_age_min_at_tip < 0`; the expected count is **0**.
