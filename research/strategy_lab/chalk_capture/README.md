# chalk_capture (Strategy Lab, created Dec 1 2026 ~8:20 PM PT)
Read-only capture of 0.90+ pregame leg asks and their settled outcomes. Public unauthenticated GETs of `https://api.elections.kalshi.com/trade-api/v2/markets` only. No orders, no RFQs, no combo creation, no auth, no live DBs. Every mode runs once and exits (no daemon).

    python3 research/strategy_lab/chalk_capture/capture.py snap      # append open 0.88-0.995 sides starting within 16h (NBA/NHL/NFL/NCAAMB GAME,SPREAD,TOTAL + NBA/NHL props)
    python3 research/strategy_lab/chalk_capture/capture.py settle    # add results for captured tickets whose occurrence is >6h past
    python3 research/strategy_lab/chalk_capture/capture.py report    # print per-sport h = sum(y)/sum(ask) with game-clustered CI and the IDEA-56 line (prints only)

Data goes to `data/` next to the script (`snap_<PT date>.jsonl.gz`, `settled.jsonl`, `seen_buckets.json`). About 1 MB/day gzipped at hourly cadence. Use `--out /tmp/x` for tests. Do not commit `data/` unless a bot owns it as a dataset; the script and README are the committed part.

## How it should run (nobody has started it; I did not create a cron, routine or daemon)
Preferred owner: the `strategy-lab-experiment-cycle` routine, or Data Guardian if it prefers to own datasets. Cadence (PT):
- `snap` once per cycle if the cycle is hourly, otherwise at 10:00, 14:00 and 18:00 (each run keeps one row per ticker/side/hour-bucket, so extra runs only add resolution; the analysis picks the snapshot closest to 5 h before `occurrence_datetime`, about 2 h before tip because occurrence = start + 3 h).
- `settle` once per day at 06:00 (settles everything whose occurrence is more than 6 h old).
- `report` once per day at 06:30, appended to the cycle's log. The first look is allowed only when the IDEA-56 line says n_days >= 14.
Dry check (what I ran): `capture.py snap --out /tmp/chalk_test` returned 1,132 rows from 24 GETs in 20 s; `settle`/`report` were tested on two seeded Oct 29 tickets (one scalar, value 0.90).
Known limits: `occurrence_datetime` is the market's expected occurrence, not the ESPN start; snapshots are best-ask only (size recorded in `ask_size`, not depth); NFL/CBB prop series are not captured.
