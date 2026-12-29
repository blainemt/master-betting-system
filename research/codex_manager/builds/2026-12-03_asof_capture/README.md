# Prospective as-of basketball captures

Paper-only, read-only public data collection. No betting, transactions, messages, model fitting, or scoring. Each league uses its own Pacific-date slate and first scheduled tip. The process creates a bootstrap capture when started more than three hours before tip, then captures again at approximately T−3 hours and T−45 minutes. It polls every two minutes and catches up to the currently open window after a restart; a missed window is not backdated. A slate whose first tip has passed is never captured. League workers run independently, so a large college slate cannot hold up the NBA worker.

Start from any directory:

```sh
setsid nohup nice -n 10 ionice -c3 python3 /workspace/master-betting/research/codex_manager/builds/2026-12-03_asof_capture/collector.py >> /workspace/master-betting/research/codex_manager/builds/2026-12-03_asof_capture/collector.log 2>&1 < /dev/null &
printf '%s\n' "$!" > /workspace/master-betting/research/codex_manager/builds/2026-12-03_asof_capture/collector.pid
```

A file lock prevents a second instance; the PID, log and lock are operational and should not be treated as a persistent service manager. This is a detached process, not a guarantee of restart after a host reboot. Check the PID and log for liveness. `--once` runs one cycle; `--poll-seconds` controls the polling interval. Requests are globally spaced at least 0.35 seconds apart, with bounded concurrency and an eight-second request timeout.

`data/YYYY-MM-DD_LEAGUE_SLOT.jsonl` is append-only. Each row has a unique key, league, PT slate date, capture slot, HTTPS source URL, UTC `known_at`, and the slate `first_tip`. The writer refuses any row at or after that tip. The slate row contains only event IDs, scheduled tips and team identities; no target-game scores, outcomes, or betting data are stored. Prior-game information appears only as aggregates used as inputs. Source URLs are retained; historical outcomes and raw boxes are not copied into the snapshot. A `capture_complete` row means a pass finished, not that all features exist. Missing or failed sources produce `missing` rows; a stopped or incomplete pass can resume without duplicating keys. Data may continue appending after the initial commit.

A 30-game form row with a key ending `:extended` supersedes the same player's earlier incomplete bootstrap 30-game row when both are present. Check `games_available` and `complete_window`; incomplete windows are not complete observations. Player form uses ESPN regular-season game logs from the current and, when needed, immediately preceding season, selects prior dated games with a published result, and averages points, rebounds, assists, minutes and made threes. Current ESPN roster membership does not prove prior roster membership. ESPN's published game logs may themselves be revised; no earlier observation time is inferred.

NBA close-game, position-defense and rating aggregates combine the repo's existing timestamped public NBA summary archive with freshly requested final summaries from each slate team's latest 30 scheduled games. Only records observed before the capture and marked final enter the calculation. Close means final margin at most five points, using up to 20 observed closes across the current and previous seasons; starter minutes are from the final box score, not minutes only in clutch situations. The archive is not certified complete, so counts and source URLs must be checked. Position defense uses up to the last 30 observed games across those seasons and sums opposing player box stats per game by ESPN's position labels (typically G/F/C); it does not distinguish PG/SG/SF/PF or describe individual defensive matchups. The NBA ratings and league baseline use the estimated possession formula `FGA + 0.44*FTA - OREB + TO`, averaging both teams' estimates; pace is possessions per team game and is not adjusted for overtime. The league baseline is based on the available archive plus slate-team refreshes, not a certified current league-wide feed. All of these are research inputs, not official published advanced ratings.

Coach identity is observed from ESPN rosters. Wikidata is queried for a current team-coach statement only after matching both names; a `coach_tenure` row records the source's start-date precision. A month or year is never promoted into an invented exact date. Missing dates, ambiguous identities, and missing prior-season logs are explicitly reported. Subsequent college captures also request up to 30 current-season final game summaries per slate team to calculate close-game rotations, position-defense aggregates and estimated team ratings, subject to ESPN availability and the pre-tip deadline. No college-wide league baseline is integrated. The initial college bootstrap preceded this integration and marks those historical fields missing. There is no automatic coverage certification or model eligibility decision. These gaps mean this collector alone does not establish that A1/A3/A4 are ready to fit.

Run tests with:

```sh
python3 -m unittest discover -s /workspace/master-betting/research/codex_manager/builds/2026-12-03_asof_capture -p 'test_*.py' -v
```

College bootstrap rows without `:v2` in their key were emitted by an earlier parser that missed ESPN's nested regular-season category and can incorrectly show zero games. They are retained for audit only; use the later `:v2` rows. The corrected parser applies to all future college captures.

The initial NBA bootstrap was collected before cross-season historical-box support was added; its close-game and position-defense windows are current-season only. Later NBA scheduled captures include the immediately preceding season when it is present in the observed archive.
