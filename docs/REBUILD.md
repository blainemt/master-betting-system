# Master Betting — Rebuild Guide

Last updated: 2026-11-29 (PT). This file is the one-stop description of the app so it can be rebuilt from
scratch if the box disappears. It is included in every nightly backup and mirrored to the Google Doc
"Master Betting App - Rebuild Guide" in the Drive folder **Master Betting Backups**.
Deeper docs live in `README.md`, `docs/RUNBOOK.md`, `docs/PRODUCT_BRIEF.md`, `docs/architecture/MODEL_V2.md`.

## 1. Purpose

Master Betting is a personal sports-betting **analytics and tracking** tool (NBA, NHL, NFL; MLB lines only).
It records market prices (Kalshi, sportsbooks via The Odds API, Dabble/DFS lines, ESPN), projects player
props with our own models, calibrates those projections into a **Model %** (our model probability), and
ranks picks: soft alt-line floors for Kalshi parlays, and "Less" (under) picks for Dabble where our model
disagrees with the book. It logs every shown pick immutably and grades them after games for calibration.

**It never places bets.** No code path calls a trading/order API. Any real bet is placed by hand (or by the
assistant in a browser) only with Blaine's explicit yes. Confident picks are pregame only.

## 2. Architecture

```
/workspace/master-betting
├── app.py                 Web app (stdlib http.server) on http://localhost:8787 + background scheduler thread
├── ui_*.py, picks*.py,    Server-rendered pages: /  /picks /top50 /placeable /games /props /unders /gaps /hc
│   top_lists.py, ...        /calibration /paper /bankroll /ledger /cappers /outside /lab /status (+ static/app.css, app.js)
├── engine/                Pure scoring/ranking library (no network): cal_blend, floor_cal, parlay_rules,
│                            combo_haircut, dabble_less_slips, gap_trust, quote_freshness, placeable, sim, ...
├── recorder/              Snapshot recorder (python3 -m recorder.run --loop): ESPN events/injuries/lineups, NHL
│                            lines/scratches, Kalshi ladders + alt-line cache, news polling -> data/snapshots.db
├── models/                v1 stdlib runtimes (nba.py, nhl.py, nfl.py + *_coefficients.json), v2/v3 trained
│                            artifacts in models/v2/{nba,nhl,nfl,games}/artifacts, registry, iterate.py learning loop
├── scripts/               Operational CLIs: ensure_running.sh, daily_plan.py, grade_plan.py, fit_cal_blend.py,
│                            fit_floor_cal.py, daily_top_bets.py, unders_pregame_refresh.py, backup.sh, ...
├── feeds/, odds_hist/,    Feed parsers, historical odds tooling, offline edge research labs
│   edge_lab/, parlay_lab/
├── research/              Research notes, loop_runs/<wave>/ (Codex wave outputs, PROGRESS.md, A_SUMMARY.md), plans/
├── data/                  SQLite DBs, iteration params (data/iteration/*.json), real bet records (data/real_bets/),
│                            caches (regenerable), raw downloads (data/raw, regenerable, not backed up)
└── tests/                 unittest/pytest suite (route tests run without binding a socket)
```

### Processes
- **Web app** `python3 app.py` (PORT default 8787, pid in `data/app.pid`). Contains the **scheduler**
  thread (`SCHEDULER=0` disables): ESPN + Kalshi snapshots every `SCHED_SEC` (1200 s); Odds API game lines
  with hard credit caps (`ODDS_API_MONTH_CAP`, `ODDS_API_DAY_CAP`, `ODDS_API_MIN_REMAINING`); locks forecasts
  ~150 min before start (`LOCK_WINDOW_MIN`); grades finished games from ESPN box scores; injury/news polling.
- **Recorder** `python3 -m recorder.run --loop` (lifetime lock `data/snapshots.db.lock`) writes `data/snapshots.db`.
- **Kalshi refresh loop** `bash scripts/kalshi_refresh_loop.sh` (lock `data/kalshi_refresh_loop.lock`), public quotes only.
- **Launcher/watchdog** `bash scripts/ensure_running.sh` starts any missing piece; restarts a wedged app only
  after verifying its pid (no SIGKILL). Run it from cron/supervisor. Logs in `data/logs/`.

### Databases (SQLite, WAL)
| DB | Role | Main tables |
|---|---|---|
| `data/master.db` (mandatory) | App DB: events, quotes, decisions, immutable pick/ticket logs, grading | events, quotes, receipts, decisions, parlay_legs, forecasts, tickets, ticket_log, **pick_log** (every shown pick; triggers block edits of pick-time fields and deletes), pick_settlement, list_snapshots, list_grades, list_row_voids, p0_ledger, dabble_lines, capper_picks, angles, news_log, oa_log, sched_log, direct_feed_*, pregame_freeze_run, meta |
| `data/snapshots.db` (**irreplaceable**) | Time-stamped market/news history | kalshi_ladder_snapshot, kalshi_alt_cache/freeze/series_run, line_snapshot, line_event_time, event_snapshot, injury_snapshot, lineup_snapshot, goalie_snapshot, news_event, news_lag, news_host_request, raw_blob, http_backoff, snapshot_run |
| `data/pm.db` | Public Kalshi/Polymarket historical markets/trades (research; rebuildable with `scripts/pm/collect.py`) | pm_markets, pm_prices, pm_trades, map_events, requests, completed |
| `data/odds_hist.db`, `data/game_lines.db`, `data/lineups.db`, `data/x_news.db`, `data/early_season_spreads.sqlite`, `data/predictions/p0_ledger.db`, `data/live_snipe/shadow/*.sqlite3` | Historical odds, game lines, lineups, X news, research ledgers | — |

## 3. Data sources (names only — never store key values in the repo)
- **Kalshi** public market data API (`api.elections.kalshi.com/trade-api/v2`): game/total/spread/props ladders, alt lines, combos. Read-only, no auth.
- **ESPN** public scoreboard/summary/injury endpoints: games, scores, box scores (grading), injuries, DraftKings lines.
- **The Odds API** (needs `ODDS_API_KEY`): sportsbook game lines and player props incl. DFS region (Dabble). Credit-capped.
- **NHL public API**: boxscores, play-by-play, shifts, lines/scratches. **nflverse** CSVs (CC-BY).
- **Polymarket** public APIs (research only). **X** news (research). **Dabble** lines entered by paste or via Odds API DFS region.
- **Dabble live board** (`feeds/dabble_board.py`, `scripts/dabble_board.py`): public no-login JSON the Dabble app reads (`api.dabble.com/competitions/active` → `/frontend-api/competitions/{id}/sport-fixtures`), ≤4 calls/snapshot, cached 10 min; snapshots in `data/dabble_board/` + `data/dabble_board.db`. `best20.py` drops Dabble picks that are off the board, at a different line, or whose side isn't offered (`--no-board-check` to skip).

### Environment variables (names only)
Secrets: `ODDS_API_KEY`, `FD_PUBLIC_KEY` (optional). Put real values only in the process environment or the
untracked `config.env` (never committed, never backed up). `config.env.example` lists safe defaults.
Settings: `PORT`, `SCHEDULER`, `RECORDER`, `KALSHI_REFRESH_LOOP`, `SCHED_SEC`, `MB_DB`, `MB_DATA_DIR`,
`MB_SNAPSHOT_DB`, `MB_ITERATION_DIR`, `DAILY_EXPOSURE_DOLLARS`, `ODDS_API_TTL_SEC`, `ODDS_API_AUTO`,
`ODDS_API_MONTH_CAP`, `ODDS_API_DAY_CAP`, `ODDS_API_MIN_REMAINING`, `KALSHI_TTL_SEC`, `KALSHI_TAKER_FEE`,
`PROPS_TTL_SEC`, `PROPS_DFS`, `PICKS_MAX_PER_GAME`, `LOCK_WINDOW_MIN`, `DIRECT_FEEDS`, `NBA_BOX_LOOKBACK_DAYS`,
`STALE_REPOLL_DAYS`, `V2_PREDICT`, `CLV_UNSHRINK`, `MB_REAL_KALSHI`, `MB_LIVE_SHADOW_LEDGER(_PATH)`, `W1_NHL_LIVE`.

## 4. Setup from scratch
1. Linux box with Python 3.13 (`python3 --version` is saved in each backup as `_env_python_version.txt`), plus
   `flock`, `nohup`, `git`, `sqlite3` (Python module is enough).
2. Python packages for models/research: `numpy pandas scipy scikit-learn xgboost lightgbm` (exact versions in
   the backup's `_env_pip_freeze.txt`; e.g. numpy 2.5.4, pandas 3.0.6, scipy 1.18.1, scikit-learn 1.9.1,
   xgboost 3.4.1, lightgbm 4.7.0). The web app itself runs on the standard library. Backups need `zstandard`
   (`python3 -m venv /workspace/backups/tools/venv && /workspace/backups/tools/venv/bin/pip install zstandard`).
3. Restore the code + DBs from the latest Drive backup (section 8) to `/workspace/master-betting`.
4. Create `config.env` / export env vars (section 3). Set `ODDS_API_KEY` from Blaine's Odds API account.
5. Start: `bash scripts/ensure_running.sh` (or `--dry-run` to preflight), open `http://localhost:8787/status`.
   Offline/dev: `SCHEDULER=0 RECORDER=0 KALSHI_REFRESH_LOOP=0 PORT=8788 python3 app.py`.
6. Tests: `cp data/master.db /tmp/mb_edge.db && MB_DB=/tmp/mb_edge.db SCHEDULER=0 python3 -m unittest discover -s tests`.
7. Regenerable caches (`data/raw`, `data/projection_cache`, `data/parlay_cache`, research caches) are not in
   backups; they are rebuilt by the fetch/train scripts (e.g. `python3 models/fetch_data.py nhl nba`,
   `models/v2/*/predict_daily.py`, `scripts/pm/collect.py`) and by the recorder over time.

Key commands:
- `python3 scripts/daily_plan.py --date YYYY-MM-DD --stake 10` — pregame soft-floor plan + Kalshi combo stacks (read-only).
- `python3 scripts/grade_plan.py --date YYYY-MM-DD` — grade the plan's legs/stacks from public box scores.
- `python3 scripts/fit_cal_blend.py` — refit Calibrated % params (walk-forward gated) -> `data/iteration/cal_blend_v1.json`.
- `python3 scripts/fit_floor_cal.py` — refit easy-floor calibration -> `data/iteration/floor_cal_v1.json`.
- `python3 scripts/unders_pregame_refresh.py --date YYYY-MM-DD` — Less (under) board readiness/rebuild.
- `python3 scripts/daily_top_bets.py --date YYYY-MM-DD` — frozen top-bets paper report.
- `SCHEDULER=0 python3 -m recorder.kalshi_refresh --budget 60`, `python3 -m scripts.rebuild_freezes --date ...`,
  `python3 daily_top50.py --grade --date ...` — see `docs/RUNBOOK.md`.

## 5. Model pipeline
1. **Projections.** NBA: minutes x shrunk per-minute rates with negative-binomial counts (v1 `models/nba.py`; v2/v3
   in `models/v2/nba`). NHL: Poisson/NB SOG and points (`models/nhl.py`, `models/v2/nhl`). NFL: ridge receptions/
   yards + fixed WR targets model. `engine/registry` / `models/registry.py` choose the shipped runtime per market.
2. **Model %** = the raw model probability for a line, stored as `model_prob` in `pick_log` (never overwritten).
3. **Calibrated %** (`engine/cal_blend.py`): per (side, league) logistic blend
   `sigmoid(a + b*logit(model) + c*logit(book no-vig))`; falls back to Platt on the model alone, then raw.
   Refit nightly by `fit_cal_blend.py`; goes live only if every forward walk-forward slate beats raw Model % on
   Brier. The Less board ranks by Calibrated %.
4. **Easy-floor corrections** (`engine/floor_cal.py`, `floor_cal_v1.json`): NB dispersion per market fitted OOS on
   floors (NBA pts 10/15/20, reb 2/4/6, ast 2/4, 3PM 1/2; NHL SOG 1/2/3; NFL receptions diagnostic) with post-hoc
   corrections where the model was too pessimistic (e.g. 2+ ast, 2+ reb, 1+ 3PM).
5. **Kalshi floor Model % (live since slate 2026-10-30)** (`engine/book_floor.py: blended`): Model % = 50/50 blend of
   the incumbent floor model (`model_incumbent`) and Book-NB (negative-binomial tail fitted to the sportsbooks'
   median no-vig main line); incumbent alone when no book main line. Applies to daily_plan soft legs/combos, best20
   Kalshi rows and alt50 player strikes. Kill switch `BOOK_FLOOR_BLEND=0`. Promotion evidence:
   `research/loop_runs/build_2026-10-29/B1_SUMMARY.md`.
5b. **Soft-leg rules** (`scripts/daily_plan.py: eligible`): Model >= 90%, Kalshi ask 80–97c, Model >= ask; NBA projected
   minutes >= 28 (NHL TOI >= 16); |spread| <= 10.5 (NBA/NFL), NHL skip heavy favorites (ML >= 75%); no
   Out/Doubtful/Questionable tag; quote <= 90 min old; game not started; **no NHL 1+ points**; one leg per player;
   max 3 legs per game.
6. **Kalshi combo haircut** (`engine/combo_haircut.py`, `kalshi_combo_haircut_v1.json`): empirical fill markup vs
   the product of leg asks from real combos (about 2.5x for >20 legs, about 1.7x for <=20); tick floor 0.0005.
   Kalshi prop combos are YES-only, so unders go on Dabble.
7. **Less board / Dabble slips** (`unders_list.py`, `engine/dabble_less_slips.py`, `/unders`): unders ranked by
   Calibrated %, one leg per game, cross-game independence assumed. Large model-vs-book gaps are mostly model
   error (+15pp gaps hit ~62%), shown via `engine/gap_trust.py` (AGREE/FADE/TRUSTED).
8. **Gating rules**: a market qualifies for confident picks only with Wilson lower bound >= 60% at n >= 100 on graded
   pregame picks (currently NBA assists and threes). Changes are promoted only if they win out of sample
   (walk-forward; game-clustered CI excluding zero). Blaine's rule (Oct 29): a change that passes goes live
   automatically, with no approval step; log it in `data/iteration/CHANGELOG.md` and `research/NEGATIVE_RESULTS.md`. Quotes for a paper review must be <= 5 min old (`engine/quote_freshness.py`).

## 6. Daily workflow / routines (Grok Bot routines, PT)
- **2:00 AM — nightly backup:** `bash scripts/backup.sh` (full weekly, incremental nightly; 12 GiB free-space floor;
  large DBs as sidecars), upload the new tar parts + sidecar `*-data-*.db.zst` parts + checksum files +
  `*.BACKUP_MANIFEST.txt` to Drive "Master Betting Backups", refresh the "Master Betting App - Rebuild Guide" Doc from
  `/workspace/backups/run/REBUILD.md` (copy of `docs/REBUILD.md`), keep 14 nights plus their base full.
- **8:00 AM — grading + model iteration:** grade yesterday (`grade_plan.py`, `daily_top50.py --grade`), miss
  post-mortem (why each miss missed, fix systematic causes), `fit_cal_blend.py` refit, Codex-first research.
- **11:00 AM and 2:00 PM — edge research loop:** Codex waves (`research/loop_runs/<wave>/`, review `research/plans/`); no new
  starts after 10:30 AM for overnight queues; local commits only, never push.
- **1:30 PM — top bets:** rerun `daily_plan.py`, propose Kalshi soft parlay + Dabble Less options with Model %,
  Calibrated %, book %, gap. Nothing is bet without Blaine's explicit yes.
- Grade games after finals; check `/status` for recorder/Kalshi loop health.

## 7. Backups
`scripts/backup.sh` (run nightly at 2 AM PT) writes zstd-19 (long window) archives split into 95 MiB parts with
`<archive>.sha256` (whole logical file) and `<archive>.parts.sha256` (each part). A 12 GiB free-space floor is
enforced for the whole run: the script aborts and removes `/workspace/backups/run/stage` rather than filling the
disk, and it does not advance `last_full` unless a full actually completed (both mandatory DBs present).
- **Full** `master-betting-YYYY-MM-DD-full.tar.zst` when the last full is 7+ days old: code, models
  (~530 MB compressed, mostly incompressible feature tables), docs, research notes and wave summaries,
  `data/iteration`, real bet records, small SQLite DBs, and a `git bundle` of the full history when space allows.
  Large DBs are **sidecars** written beside the main tar (same date tag), not packed next to an uncompressed file tree:
  `master-betting-YYYY-MM-DD-full-data-master.db.zst`, `...-data-snapshots.db.zst`, `...-data-pm.db.zst` (each split
  into 95 MiB parts + both sha256 files). A `master-betting-YYYY-MM-DD-full.BACKUP_MANIFEST.txt` next to the parts
  lists the main tar, every sidecar, and any skipped DB (the copy of `BACKUP_MANIFEST.txt` inside the tar is
  preliminary; believe the external one).
- **Incremental** `master-betting-YYYY-MM-DD-incr.tar.zst` on other nights: every SQLite DB (except `pm.db` when
  unchanged) plus only files modified since the base full, with the same sidecar rule for large DBs.
  `BACKUP_MANIFEST.txt` names its base full; `_FILELIST.txt` lists every file that existed in the live tree that night.
- How a run stays under the disk cap: the live file tree is streamed through `tar | zstd` (it is never extracted
  into the stage next to uncompressed DBs). Each SQLite DB is copied **one at a time** with `VACUUM INTO` from a
  read-only connection (consistent snapshot, compacted; the live app is never stopped and is never
  `quick_check`ed). The copy is `quick_check`ed, zstd-compressed and split, then the uncompressed copy is deleted
  before the next DB. Before each copy the script requires `source size + WAL + 12 GiB` free. If that would go
  under the floor — as can happen with a ~28 GiB `snapshots.db` on a 128 GiB box — that DB is skipped, everything
  else that fits is finished and uploaded, and the run is incomplete (`last_full` unchanged). The live DB is never
  deleted or shrunk to make room. Unreadable files are skipped and listed in `SKIPPED_UNREADABLE.txt`; permissions
  are not changed to make tar work.
- `master.db` and `snapshots.db` are mandatory for a full to be considered complete. A skip of either is a failed
  full even if the main tar and other sidecars were written.
- Every archive also has `_git/` (log, status, uncommitted diff, and `repo.bundle` when included),
  `_env_pip_freeze.txt`, `_env_python_version.txt`.
- Excluded: `.git` objects (except the bundle in fulls), `data/raw`, all `*cache*` dirs, logs, pid/lock files,
  `__pycache__`, screenshots, venvs, `.bak`/box snapshot copies, and all secrets (`config.env`, `*.env`, keys,
  tokens). The script aborts if anything that looks like a credential would be uploaded. `research/loop_runs` is
  pruned only when discovering SQLite files (non-DB files there still follow the file-tree excludes).
- Drive retention (folder **Master Betting Backups**): keep the last 14 nights **and** the full each kept incr depends on.

## 8. Restore from Drive
1. In Drive folder **Master Betting Backups** pick the newest night. If it is an `-incr`, read its base full date
   (the newest complete `-full` on or before it; also in its `BACKUP_MANIFEST.txt`). Download, for the base full
   **and** (if any) the incr: every `.tar.zst.part-*` plus both `.sha256` files, every sidecar
   `*-data-*.db.zst.part-*` plus both sidecar `.sha256` files, and the external `*.BACKUP_MANIFEST.txt` if present.
2. For the main archive X (and the same way for an incr):
   `sha256sum -c X.tar.zst.parts.sha256 && cat X.tar.zst.part-* > X.tar.zst && sha256sum -c X.tar.zst.sha256`
   You can skip writing the unsplitted file and stream instead:
   `sha256sum -c X.tar.zst.parts.sha256 && cat X.tar.zst.part-* | python3 scripts/zst.py -d | tar -x`
3. Decompress the full, then the incr over it (same directory):
   `python3 -m pip install zstandard` then for each X, either the stream above or:
   `python3 -c "import sys,zstandard as z;z.ZstdDecompressor(max_window_size=1<<31).copy_stream(sys.stdin.buffer,sys.stdout.buffer)" < X.tar.zst | tar -x`
   (or `zstd -d --long=31 X.tar.zst -o X.tar && tar -xf X.tar`). This yields `master-betting/` (code, models, small
   DBs, metadata). Optionally delete files not listed in the incr's `_FILELIST.txt`.
4. Restore each sidecar listed in `*.BACKUP_MANIFEST.txt` (or named `*-data-<dbpath>.zst`) into the extracted tree.
   Example for `data/master.db`:
   `sha256sum -c master-betting-YYYY-MM-DD-full-data-master.db.zst.parts.sha256 && mkdir -p master-betting/data && cat master-betting-YYYY-MM-DD-full-data-master.db.zst.part-* | python3 scripts/zst.py -d > master-betting/data/master.db`
   Do the same for `data/snapshots.db`, `data/pm.db`, and any other sidecar. If a sidecar is listed as SKIPPED in
   the manifest, that DB is not in the backup (the previous complete full, or a later incr that includes it, is the
   fallback; `snapshots.db` cannot be rebuilt from other files).
5. If `data/pm.db` is absent, take it from the base full (or its sidecar). It is public Kalshi/Polymarket history
   and can also be rebuilt with `scripts/pm/collect.py`.
6. History: `git clone master-betting/_git/repo.bundle mb-git` (from the full, when the bundle was included), copy
   the restored working tree over it, and apply `_git/uncommitted.diff` if needed; or `git init` and commit the
   restored tree.
7. Recreate the environment (sections 3–4), then `bash scripts/ensure_running.sh`.
Backups before 2026-10-29 are `.tar.gz` parts: `cat master-betting-<date>.tar.gz.part-* | tar -xz`.
Backups from 2026-10-29 through 2026-11-28 packed every DB inside the single tar (no sidecars). From 2026-11-29
on, restore is **full tar + any sidecar DB zsts, then the newest incr (tar + its sidecars) on top**.
