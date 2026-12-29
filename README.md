# Master Betting System (private mirror)

This is a private, sanitized mirror of Blaine's betting research system, published so a collaborator can read it, iterate on it, and propose changes. It is a copy. The live system runs on a separate research box, and nothing in this repo places bets.

## Overview

The system is a 24/7 research and tracking stack for multi-leg sports parlays across the major North American sports. It collects odds and market data into SQLite databases, builds features, backtests strategy ideas walk-forward, grades results, and records every real ticket in append-only bet ledgers.

- Architecture: [ARCHITECTURE.md](ARCHITECTURE.md)
- Data model and entity relationship diagram: [DATA_MODEL.md](DATA_MODEL.md)
- Data inventory (what is included, what is left out, database snapshot status): [DATA.md](DATA.md)
- Original app guide: [README_APP.md](README_APP.md)
- Operator runbook: [docs/RUNBOOK.md](docs/RUNBOOK.md)

## Layout

| Path | Contents |
|---|---|
| `*.py`, `app.py` | Core application and analysis code at the repo root |
| `scripts/` | Operational scripts (capture, grading, placement helpers, maintenance) |
| `engine/`, `models/`, `recorder/`, `feeds/` | Modeling, recording, and feed code |
| `research/` | Research reports, experiment results, summaries, and research code |
| `data/real_kalshi_combos.jsonl`, `data/real_bets/` | Bet ledgers (real tickets and their receipts) |
| `data/` | Small curated data files (JSON, JSONL, CSV up to 128 KiB) and ledger files |
| `tests/` | Tests and fixtures |
| `docs/` | Documentation |
| `db_snapshots/` | Compressed database snapshots stored with Git LFS (added after the first code push) |
| `ARCHITECTURE.md`, `DATA_MODEL.md`, `DATA.md` | Architecture, data model, and data inventory |

## Database snapshots and how to restore them

Databases are not stored as raw files. Each database is copied with a read-only SQLite snapshot (opened with `mode=ro`, `PRAGMA query_only=ON`, and the SQLite backup API), scrubbed of secret-like tables and columns in the copy only, compressed with zstd, and split into parts under 1.9 GB when needed. The parts live in `db_snapshots/` and are tracked by Git LFS.

Restore:

```bash
git lfs install
git lfs pull
cd db_snapshots
# If a snapshot was split, join its parts first (example):
#   cat data__master.db.zst.part-* > data__master.db.zst
zstd -d data__odds_hist.db.zst -o odds_hist.db
sqlite3 odds_hist.db "PRAGMA integrity_check;"
```

The snapshot file name is the original path with `/` replaced by `__`, for example `data__pm.db.zst` restores to `data/pm.db`. `db_snapshots/MANIFEST.json` lists each snapshot, its parts, sizes, and checksums.

## What is excluded

- `game_model.py` and `picks.py` (protected live model files; never opened or included)
- API keys, tokens, private keys, cookies, `.env` files, and other credential files
- Bank deposit and withdrawal records
- Raw databases in the git tree (they are provided only as the LFS snapshots above)
- Bulk raw data (`data/raw/`), caches, virtualenvs, vendored libraries, and any file over 50 MB
- Symlinks

See [DATA.md](DATA.md) for sizes and the folder breakdown.

## Daily sync

`research/ops/github_mirror/sync_mirror.sh` refreshes this mirror:

- Every day around 2:00 AM Pacific it re-exports the code, docs, ledgers, and small data, runs a secret scan, and pushes only if the scan is clean.
- Once a week (Sunday) it also refreshes the database snapshots and pushes them through Git LFS.

The sync runs from a supervised loop on the research box that the fleet supervisor restarts, and `research/ops/start_all.sh` brings that supervisor back after a reboot.
