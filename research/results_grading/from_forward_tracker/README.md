# Forward tracker (pre-tip model p vs live Kalshi price, graded after games)

Closes the forward-test gap: every candidate leg is logged BEFORE tip with our model probability, the calibrated probability
the builder actually uses, and the live Kalshi ask/bid; after games it is graded against Kalshi's settled result.
Paper only. Read-only Kalshi public market data (GET, no auth, no orders). No live DB access; no data/ scans.

## Daily commands (run from the repo root)
```
cd /workspace/master-betting && python3 research/forward_tracker/logger.py     # pre-tip snapshot, append-only
cd /workspace/master-betting && python3 research/forward_tracker/grader.py     # grade settled legs, write report_<PT date>.*
```
Recommended schedule (Pacific): logger hourly 6 AM-7 PM and once ~9 PM (catches the NHL 4-8 AM prop wave, NBA props from
the prior night, CBB all day, and a last price close to each tip; unchanged legs are not re-written). Grader once at ~2 AM
and ~10 AM. Each logger run takes ~10 s; the grader ~20 s on first fetch, cached afterwards.

## What gets logged (log.jsonl, one compact JSON row per leg snapshot)
- `logged_at` (PT, with offset), `slot` (hour), `sport`, `market`, `side` (yes/no), `threshold`, `player`/`team`, `game_id`, `teams`,
  `tip` (real tip, PT), `event`, `ticker`, `leg` (= ticker:side).
- `model_p`: our model's probability for that side. NBA/NHL props: P(stat >= k) from `data/predictions/{nba,nhl}_<date>.json` PMFs,
  through `models/serve_cap.serve_p_or_none` (raw <= .05 or >= .95 is treated as missing and skipped, per the serve-cap order).
  NCAAB: frozen `cbb_track_travel_v1` shadow forecast (`research/cbb_track_2026-11-30/shadow/forecasts.jsonl`, latest run before now).
- `cal_p` + `cal_method`: NBA/NHL props use `engine/alt_ladder.cal_prob` (`data/engine/alt_ladder_v1.json` leg_prob, the same number the
  alt builder gates on); NCAAB uses the observed hit rate in the model-p bucket of `research/cbb/reliability.csv` (cohort all, mirrored for p < .5).
- `ask`, `bid`, `spread`, `fee` (exact Kalshi taker fee, `research/live_snipe/preplacement_check.kalshi_taker_fee`), `edge` = cal_p - ask - fee.
- `floor` = 80 / 75 / <75 on cal_p; `model_floor` same on model_p (Blaine Dec 2 10:01 PM: 80% model floor); `gap8` = model 8+ pts above ask.
- `model_version`, `model_generated`, `injury` (NBA forecast status; Out/Doubtful skipped), `src`.
- Kept when max(model_p, cal_p) >= 0.70 (`--min-p`) and the game has not tipped (ESPN state `pre` and tip > now).

Append-only: the file is opened with mode `a` and never rewritten. A row is skipped if the same (leg, hour slot) is already logged
or the leg's ask/bid/model_p/cal_p is unchanged since its last row. `runs.jsonl` records every run (time, candidates, appended),
so an unchanged leg is known to have been re-checked at that time.

## Grading (grader.py)
- Uses each leg's LAST pre-tip snapshot (rows with logged_at >= tip are ignored). Result = Kalshi public market `result`
  (same source as `scripts/alt_parlay_build.py --grade`), cached append-only in `results.jsonl`.
- P&L per contract at the logged ask after fee: win 1 - ask - fee, loss -ask - fee.
- Segments: all, sport, market, side, price band, model-p band, floor (cal 75/80), model_floor, builder-qualified
  (floor >= 75 and edge >= 1c), gap8, sport|market|side, source.
- 95% CIs from a game-clustered bootstrap (2000 draws, seed 20261203). The bootstrap CI is DEGENERATE on near-perfect segments (every
  resample is a win), so it prints `n/a (<5 games)` under 5 games and `n/a (too few misses)` when a segment has 0 misses or fewer than 5
  games containing a miss (`n/a (too few hits)` for the mirror case); applies to the hit-ask, hit-model and EV CIs in md/csv/json.
- Conservative bound (used for every "edge" judgement): Jeffreys Beta(0.5,0.5) 95% interval on the game-level hit share
  (k = hit x games, N = games), minus the mean ask (`cons_lo/hi_hit_minus_ask`) and minus mean ask+fee for EV (`cons_lo_pnl`).
  `edge` = pos/neg only when that bound excludes zero; otherwise none. `SMALL` flag when n < 30 or games < 10.
  Rungs on the same player/game are correlated: read the game count, not n.
- **What counts as a "real result"** (report column `real`, JSON `real_segments`): `edge` is pos/neg (conservative bound excludes zero)
  AND not SMALL. The grading routine must flag only `real` segments; a bootstrap CI excluding zero, a hit rate above the ask, or a
  positive EV alone is NOT a result. Do not cite a floor/price-band edge until prospective (non-seed) rows cover 30+ games and >= 5
  missed games per segment (Blindspots, research/blindspots/2026-12-03_forward-tracker-degenerate-bootstrap-ci.md).
- Seed rows (`src` import*, segment `src_kind=seed_import`) are tagged `SEED` (all seed) / `SEED-MIX` in the report; the report header states the
  Dec 2 seed (146 legs, 13 games) is a selected post-slate import, not a prospective test.
  Rungs on the same player/game are correlated: read the game count, not n.
- Outputs `report_<date>.md`, `report_<date>.csv`, `report_<date>.json` (date = PT run date; rerunning the same day refreshes that day's report).

## Seed
`seed_2026-12-02.jsonl` imports Bet Placer's real pre-tip pools from Dec 2 (`research/live_snipe/dec02_slate/pool.json` built 2:50 PM PT,
`research/live_snipe/dec02_cbb/cbbpool.json` built 5:17 PM PT). These pools were filtered (YES only; NBA/NHL ask .50-.96 and injury filter),
so they are a biased early read; segment `src_kind` separates them. Regenerate with `python3 research/forward_tracker/import_seed.py` (dedupes).

## Known gaps
- NBA/NHL game lines are not logged: the alt-ladder cells for game lines use ask only (w = 0) and the NBA game probability source is blocked,
  so there is no model probability to test. NFL/CFB not wired (no current prediction files for the week).
- NBA/NHL props appear only once Kalshi lists them (NBA ~8 PM-1 AM PT the night before, NHL ~4-8 AM PT game day) and once that day's
  predictions file exists.
- `--asof` is a test-only switch (reads closed markets; refuses to write to log.jsonl).
