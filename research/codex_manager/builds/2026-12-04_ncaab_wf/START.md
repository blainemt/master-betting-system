# Start the paper-only daily forecast runner

This runner is **not started or scheduled**. Beginning Dec 5, 2026, run the following once each Pacific slate day, after midnight Pacific and before that day's first tip. Refresh the existing `data/cbb/games.parquet` schedule through its normal process beforehand; this command does not fetch data.

```bash
cd /workspace/master-betting && python3 research/codex_manager/builds/2026-12-04_ncaab_wf/daily_paper_forecast.py --slate "$(TZ=America/Los_Angeles date +%F)"
```

It appends to `research/codex_manager/builds/2026-12-04_ncaab_wf/daily_forward_forecasts.jsonl`. The original Dec 5 frozen forecasts are copied into that file with their original capture times before any later forecasts, and a lock plus game ID deduplication makes the earliest capture win. Games that have already tipped are skipped. Run it again after schedule additions if desired; existing captures never change. The first invocation may append original Dec 5 captures even if that slate has passed; their original creation times prove they were pre-tip.

Ratings, baseline, and last-played dates are held fixed at the information in the Dec 4 frozen snapshot. No forward scores or outcomes are read or used, and no parameters are refit. As the calendar advances, rest is calculated from the frozen last-played dates, capped at seven days; it does not incorporate subsequent games and may therefore become stale. A new season requires a separately authorized frozen model. The schedule read is limited to IDs, teams, start time, season and neutral-site status; no schedule outcome fields are loaded. SHA-256 checks reject changed frozen inputs. These are paper forecasts, not evidence of an edge or authorization to score a look.

The fixed state was reconstructed from the original snapshot using the study's exact dated update and six-hour completion delay. Only games dated before Dec 4 Eastern were included; pending eligible games were processed through the Dec 5 Eastern day boundary, matching the original Dec 5 frozen forecasts. The resulting state contains no forward outcomes. Existing forecasts prove parity, not predictive performance. The 3-look family cap and all seals still apply to any future evaluation.
