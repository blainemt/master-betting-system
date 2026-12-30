# Master Betting System

A research and tracking system for multi-leg sports parlays across the major North American sports (NBA, NFL, NHL, MLB, college football and college basketball). It collects odds and market data into SQLite databases, builds features, backtests strategy ideas walk-forward, grades results, and records every real-money ticket in append-only bet ledgers.

This repository is a sanitized copy of that system, published so others can read the code, inspect the raw data, and iterate on the model. Nothing in this repository places bets. Personal details (email addresses, account identifiers, deposit, withdrawal and cash-balance records) have been removed; bet-level stakes, payouts and P&L are kept.

## Honest results summary

Real-money Kalshi record, 2026-09-23 to 2026-12-28:

- **633 closed tickets, $1,814.79 staked, net P&L -$437.06 (-24.1%).**
- 7 more tickets ($34.68) had already lost a leg but were not formally settled; counting them gives about -$471.74.
- Only 8 of 615 tickets held to settlement won. The large gains came from 18 early cash-outs (+$1,206.27). The three best tickets made +$880.68; without them P&L is -$1,317.75.
- The median fill paid about 0.59 times the payout implied by multiplying the individual leg prices, so execution cost is large.
- Raw model probabilities had a worse Brier score than the market price in 14 of 15 dataset/sport cells.

In short: no proven edge so far. Treat every strategy claim in the research folders as a hypothesis to re-test. Details: [data_pack_for_review/README.md](data_pack_for_review/README.md).

## Getting the data

Large databases are stored as zstd-compressed files in `db_snapshots/` with Git LFS.

```bash
git lfs install
git clone https://github.com/blainemt/master-betting-system.git
cd master-betting-system
git lfs pull

mkdir -p db
zstd -d db_snapshots/betting_clean.db.zst -o db/betting_clean.db
zstd -d db_snapshots/data__odds_hist.db.zst -o db/odds_hist.db
zstd -d db_snapshots/data__pm.db.zst -o db/pm.db

# Snapshots larger than 1.9 GB are split into parts. Join them first, for example:
#   cat db_snapshots/data__master.db.zst.part-* > data__master.db.zst
#   zstd -d data__master.db.zst -o db/master.db

sqlite3 db/betting_clean.db "PRAGMA integrity_check;"
```

Snapshot names are the original path with `/` replaced by `__` (`data__pm.db.zst` is `data/pm.db`). `betting_clean.db` is a cleaned star schema built for browsing.

You can also open the clean database in the browser with the included dev container (`.devcontainer/`), which installs Datasette and serves `betting_clean.db` on port 8001. In GitHub, choose Code > Codespaces > Create codespace.

## Quick SQL examples (betting_clean.db)

```sql
-- Tables
SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name;

-- Real-money record by result
SELECT venue, result, COUNT(*) AS tickets,
       ROUND(SUM(stake_usd), 2) AS staked, ROUND(SUM(pnl_usd), 2) AS pnl
FROM bets GROUP BY venue, result ORDER BY venue, tickets DESC;

-- Daily P&L
SELECT slate_date, COUNT(*) AS tickets,
       ROUND(SUM(stake_usd), 2) AS staked, ROUND(SUM(pnl_usd), 2) AS pnl
FROM bets WHERE pnl_usd IS NOT NULL GROUP BY slate_date ORDER BY slate_date;

-- Leg hit rate by sport
SELECT sport, COUNT(*) AS legs,
       ROUND(AVG(CASE WHEN result = 'hit' THEN 1.0 ELSE 0.0 END), 4) AS hit_rate,
       ROUND(AVG(ask), 4) AS avg_ask
FROM bet_legs WHERE result IN ('hit', 'miss') GROUP BY sport ORDER BY legs DESC;

-- Model calibration: predicted vs actual, by probability bucket
SELECT sport, CAST(model_p * 10 AS INT) / 10.0 AS bucket, COUNT(*) AS n,
       ROUND(AVG(model_p), 4) AS avg_model_p,
       ROUND(AVG(CASE WHEN outcome = 1 THEN 1.0 ELSE 0.0 END), 4) AS actual
FROM model_predictions WHERE outcome IN (0, 1)
GROUP BY sport, bucket ORDER BY sport, bucket;

-- One ticket with its legs
SELECT b.bet_id, b.slate_date, b.stake_usd, b.pnl_usd, l.leg_no, l.label, l.ask, l.model_p, l.result
FROM bets b JOIN bet_legs l ON l.bet_id = b.bet_id
ORDER BY b.placed_at_pt DESC, l.leg_no LIMIT 40;
```

Run `SELECT DISTINCT result FROM bet_legs;` to see the result values actually used.

## Layout

| Path | Contents |
|---|---|
| `*.py`, `app.py` | Core application and analysis code |
| `scripts/`, `engine/`, `models/`, `recorder/`, `feeds/` | Operations, modeling, recording and feed code |
| `research/` | Research reports, experiment results and research code |
| `data/real_kalshi_combos.jsonl`, `data/real_bets/` | Bet ledgers (real tickets and receipts) |
| `data_pack_for_review/` | CSV data pack with the real-money record and calibration tables |
| `db_snapshots/` | Compressed database snapshots (Git LFS) |
| `ARCHITECTURE.md`, `DATA_MODEL.md`, `DATA.md` | Architecture, data model and data inventory |

## What is left out

- Protected live model files `game_model.py` and `picks.py`
- API keys, tokens, private keys, cookies and `.env` files
- Deposit, withdrawal, bank and cash-balance records
- Bulk raw captures, caches, virtualenvs and vendored libraries

## Daily sync

`research/ops/github_mirror/sync_mirror.sh` runs every day at 2:00 AM Pacific. It re-exports the code, docs, ledgers and small data, refreshes the compressed clean database, applies the personal-data scrub (`scrub_mirror.py`), runs a gitleaks secret scan, and pushes a normal commit only if the scans are clean. It never force-pushes.
