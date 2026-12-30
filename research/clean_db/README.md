# Clean betting database and viewer

An easy-to-query copy of every real bet, game, result, model prediction and odds line. See [CLEAN_DB_SCHEMA.md](CLEAN_DB_SCHEMA.md) for the design and ER diagram, and [DATA_QUALITY.md](DATA_QUALITY.md) for the quality report captured at setup.

## Open it in the browser

On the GitHub repo choose **Code > Codespaces > Create codespace on main**. The dev container in `.devcontainer/` installs Datasette and opens it in a new tab on port 8001. The port stays private to you. Saved queries on the home page cover recent bets, P&L, missed legs, hit rates, fill quality, calibration and game lookups. Queries with a `sport` box take a code such as `nba`.

To run it yourself: `pip install 'datasette>=0.65,<0.66' && bash research/clean_db/start_viewer.sh` and open http://127.0.0.1:8001.

### Which data the viewer serves

The database file is too large for normal git, so `start_viewer.sh` uses the first of these it finds:

1. `CLEAN_DB_PATH`, or `/var/tmp/clean_db/betting_clean.db` on the research box
2. `research/clean_db/betting_clean.db`
3. an LFS snapshot such as `db_snapshots/research__clean_db__betting_clean.db.zst`
4. a `betting_clean.db.zst` asset on a release tagged `clean-db`
5. otherwise a reduced database built on the spot from the ledgers and smaller snapshots in the repo. Without the full database this has the bets and legs and some odds history, but few linked games and no predictions or scores.

To ship the full database through the mirror, add `research/clean_db/betting_clean.db` to the `snapshot_dbs.py` list in `research/ops/github_mirror/sync_mirror.sh`.

## Daily rebuild

`run_daily.sh` rebuilds the database at 2:30 AM Pacific on the research box with low CPU and disk priority. It waits while available memory is under 3 GiB and retries every 30 minutes after a failure. If a source fails, the previous database is kept. The fleet supervisor restarts the loop, and `research/ops/start_all.sh` restores that supervisor after a reboot. Logs are in `/var/tmp/clean_db/daily.log`. Run `bash research/clean_db/run_daily.sh --once` to rebuild now.

## Phone view

`export_sheets.py` writes a Summary, Bets, Daily P&L, Legs, Predictions and Odds workbook plus paste chunks to `/var/tmp/clean_db/sheets/` after each rebuild. The box has no Drive credentials of its own, so updating the owner's private Google Sheet depends on a scheduled routine running `refresh_sheet.routine.ts`.

## Files

| File | Purpose |
|---|---|
| `build_clean_db.py` | Idempotent builder. `--lite` skips bulk odds |
| `run_daily.sh`, `fleet_dropin.json` | Daily loop and a copy of its supervisor entry |
| `export_sheets.py`, `refresh_sheet.routine.ts` | Google Sheet export and refresh |
| `datasette_metadata.yml`, `start_viewer.sh` | Datasette descriptions, saved queries and launcher |
