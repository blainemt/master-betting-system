# FBQ-803 — EE all-sport boosters T1: tennis and UFC extreme high-probability boosters (data-availability gate)

## Verdict
**INCONCLUSIVE (data absent).**

## Strongest counterargument first
Tennis retirements/walkovers and UFC early finishes/weight-miss/style-mismatch chaos create fat-tail blowups that extreme prices may already reflect. Even if local data existed, any apparent 85-98c "booster" edge would be suspect until retirement/early-finish blowup rates, vig, exact Kalshi taker fees, and fill-adverse selection were priced in.

## Objective
Test whether extreme tennis legs (heavy favorite to win >=1 set; games-total cushions) and UFC legs (decision YES/NO in mismatched styles; extreme moneylines) can serve as independent high-probability boosters after fees and blowup vetoes.

## Data-availability gate (exact findings)

| Source | Checked | Finding |
|---|---|---|
| `data/odds_api_historical/event_odds/` sport partitions | yes | ['sport=nba', 'sport=ncaab', 'sport=ncaaf', 'sport=nfl', 'sport=nhl'] — **no tennis/mma/ufc/atp/wta partition** |
| `data/odds_api_historical/events/` | yes | ['sport=nba', 'sport=ncaab', 'sport=ncaaf', 'sport=nfl', 'sport=nhl'] — no tennis/mma/ufc |
| `data/odds_api_historical/targets/` | yes | ['sport=nba', 'sport=ncaab', 'sport=ncaaf', 'sport=nfl', 'sport=nhl'] — no tennis/mma/ufc |
| `data/odds_api_historical/manifest.json` | yes | status=stopped: phase phase2 cap 1000000 reached; sports=['nba', 'ncaab', 'ncaaf', 'nfl', 'nhl'] ; tennis/mma=[] |
| `data/odds_hist.db` (opened read-only `?mode=ro`) | yes | tables=['events', 'ledger', 'prop_lines', 'runs']; events sports=['americanfootball_nfl', 'basketball_nba', 'icehockey_nhl']; prop_lines sports=['americanfootball_nfl', 'basketball_nba', 'icehockey_nhl']; tennis/mma rows=events:0, props:0 |
| `research/freebuff_runs/fs_parlay_legs.parquet` | yes | sports=[{'sport': 'NBA', 'rows': 779307}, {'sport': 'NFL', 'rows': 82076}, {'sport': 'NCAAB', 'rows': 68286}, {'sport': 'NHL', 'rows': 20302}] ; tennis/mma rows=0 |
| `research/model_continuous/quote_time_log/log/*.parquet` | yes | 544 parquet files; prefixes include only NBA/NCAAMB/NHL/NFL series; tennis/mma prefixes=[] |
| `research/forward_tracker/results.jsonl` | yes | 31540 lines; top prefixes=['KXNCAAMBTOTAL', 'KXNCAAMBSPREAD', 'KXNBAREB', 'KXNBA3PT', 'KXNBAPTS', 'KXNBAAST', 'KXNHLPTS', 'KXNCAAMBGAME']; tennis ticker matches=0; real UFC/MMA ticker-prefix matches=0 |
| `data/real_kalshi_combos.jsonl` (read-only) | yes | 2173 archived receipts; no tennis/UFC market legs (keyword hits were incidental substrings in NHL/NBA receipts, e.g. player-name fragments). |
| `data/odds_api_historical/game_snapshots/` | yes | ['sport=nba', 'sport=ncaab', 'sport=ncaaf', 'sport=nfl', 'sport=nhl'] — no tennis/mma/ufc |
| `data/odds_api_historical/_probes/probe_sports.json` (local catalog snapshot, counts only) | yes | total keys=188; tennis keys=53 (0 active); mma keys=['mma_mixed_martial_arts'] (active=1) — catalog presence only, **none harvested** in any partition above |
| `research/freebuff_runs/fbq404_work/shadow_sim.parquet` | yes | sports=[{'sport': 'NBA', 'rows': 5536}, {'sport': 'NCAAB', 'rows': 3889}, {'sport': 'NHL', 'rows': 564}]; tennis/mma rows=0 |
| Top-level `data/` inventory | yes | no tennis/mma/ufc/atp/wta entries |

## What was NOT done (guardrails)
- No recursive grep over `data/` or `*.db`.
- No SQLite writes; `data/odds_hist.db` opened only as `file:...?mode=ro`.
- No network calls, no Odds API capture started, no Kalshi trading/quote endpoints called.
- No recorder/daemon/port 8787/forever2.sh/live model touched.
- No synthetic-ask ROI/EDGE claim. No translated_main_fair ROI claim.
- No maker-ROI claim (shadow_quotes.db is 0 bytes; fbq404 shadow_sim.parquet exists — NBA/NCAAB/NHL only — but no tennis/UFC data to simulate; maker_fill_simulator not run because there are no tennis/UFC legs to price).
- Paid-feed snapshots (cleaning_the_glass et al., 2026-12-26 capture) not used: no pre-capture tennis/UFC feature can be built from them, and no forward tennis/UFC games were evaluated.
- No secrets read/printed.

## Ingest and forward-shadow specification (required when data absent)

### 1) Odds API historical harvest (offline, reproducible)
- **Sports/keys to add:** `tennis_atp_*` / `tennis_wta_*` (or current Odds API tennis tour keys) and `mma_mixed_martial_arts` (UFC). Confirm exact active keys at harvest time; record in manifest.
- **Markets (core):**
  - Tennis: `h2h` (match winner), `spreads` (set spread / game spread where offered), `totals` (total games / total sets where offered), `outrights` only for futures (not booster legs). Capture alternate spreads/totals ladders (`alternate_spreads`, `alternate_totals`) for cushion selection.
  - UFC/MMA: `h2h` (moneyline), `h2h_method` / method-of-victory where offered, `totals` (over/under rounds), `will_fight_go_distance` / decision props if offered by Odds API or Kalshi-mapped equivalent. Capture alternate totals for rounds ladders.
- **Regions/books:** include `us`, `eu` where available; require at least one sharp book (pinnacle) + 2+ US books for real-vig consensus; preserve per-book rows (no synthetic averaging into fair==ask).
- **Snapshot kinds:** `open` and `close` minimum; `close_alts` for ladder cushions. Store under `data/odds_api_historical/event_odds/sport=<key>/kind=<open|close|close_alts>/date=<ET slate_date>/...parquet` (partition by ET slate_date, not UTC slice).
- **Event metadata:** `data/odds_api_historical/events/sport=<key>/...` with commence_time_utc, home/away (or player_a/player_b), event_id; derive ET slate_date via America/New_York.
- **Fields per row:** event_id, commence_time_utc, commence_time_et, slate_date_et, book, market, outcome/side, line, price_american/decimal, implied_raw, implied_devig_consensus (real-vig only), last_update_utc, snapshot_kind.
- **Blowup labels (must capture for evaluation):** tennis retirement/walkover/default flags, completed-sets count, games won/lost; UFC finish method, round finished, went_distance, no-contest/DQ/weight-miss withdrawal flags.

### 2) Result/settlement source
- Tennis: official ATP/WTA/ITF results with retirement/walkover flags (provider to be chosen; store raw JSON + normalized parquet). Join on event_id + player names + ET date.
- UFC: official UFC/MMA result feed with method/round/time/decision/no-contest. Join on bout/event id + ET date.
- Do not use scraped pages without raw snapshot retention.

### 3) Kalshi market mapping (forward shadow)
- **Series to watch (confirm live tickers before harvest):** tennis match winner / set / games / totals series (expected prefixes like `KXATPMATCH`, `KXWTAMATCH`, `KXTENNIS*` if listed); UFC fight winner / method / rounds / goes-distance series (expected `KXUFC*`, `KXMMA*`).
- **Shadow capture:** extend quote_time_log to include those series; record bid/ask/mid/last, quote_time_utc, market_ticker, event_ticker, mapped_event_id, mapped_side/line. Pregame only.
- **Settlement join:** join quote_time_log to forward_tracker/results.jsonl (or dedicated tennis/ufc results ledger) by ticker; require 15+ ET dates, 23k+ legs before any F3-style claim (or state INCONCLUSIVE).
- **ET alignment:** convert all UTC timestamps to America/New_York slate_date before joins; never UTC `[:10]` slicing.

### 4) Evaluation plan (only after data exists)
- Chronological walk-forward by event date: F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; F3 2026-27 YTD frozen prior-season fit. Zero gid/event overlap. Exclude Nov 28-29 from fit/score. Dec-2026 real-ask legs = zero-refit secondary forward check.
- Candidate cells: tennis heavy-favorite ML, favorite wins >=1 set (if market exists), games-total over cushion / under cushion at extreme lines; UFC heavy ML, fight goes distance YES/NO, rounds over/under at extreme lines.
- Gate per cell: n>=50 bets, n games, ET dates; hit rate; mean side ask; hit-minus-ask; exact ceil taker fee `ceil(7*p*(1-p))/100`; fee-adjusted taker ROI $/ $1; blowup rate with/without veto; compare vetoed vs unvetoed vs price-matched placebo same sport/market/price band.
- Baselines: B1_market_close (real-vig consensus_main or real-vig book alt ladder) F1/F2; Kalshi mid/ask F3. Dual-baseline beat + clustered 95% CI lower > 0 + BH q <= 0.05.
- Maker claims: only after `research/freebuff_runs/maker_fill_simulator.py` on `research/freebuff_runs/fbq404_work/shadow_sim.parquet` (or sport-specific shadow sim) with fill-conditional adverse selection.
- Report INCONCLUSIVE per fold/sport lacking season coverage.

## Smallest next action
Run a read-only key/market discovery against Odds API docs/catalog for current tennis and MMA keys/markets, then add a bounded historical harvest manifest entry (new sport partitions only) under `data/odds_api_historical/` without touching existing NBA/NFL/NHL/NCAAB/NCAAF partitions; do not start capture in this task.
