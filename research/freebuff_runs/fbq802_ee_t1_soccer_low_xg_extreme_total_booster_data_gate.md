# FBQ-802: EE all-sport boosters T1 — soccer low-xG extreme alt-total boosters (Under 4.5/5.5, NO Over 4.5/5.5) with data-availability gate and forward-shadow ingest spec

Research only. Zero live wiring, zero bets/orders/API calls/RFQs, no secrets read or printed, no recorder touched, all new files inside `research/freebuff_runs/`, SQLite opened read-only with `?mode=ro` (`data/odds_hist.db` only). Generated: 2026-12-27T09:09:56.611511+00:00

**Verdict: INCONCLUSIVE (data absent)** — EDGE=False, DEPLOYABLE_FIX=False. F1=INCONCLUSIVE, F2=INCONCLUSIVE, F3=INCONCLUSIVE. No soccer rows exist in any local source, so the hypothesis was not tested; this is not a NO EDGE finding.

## 0. Strongest counterargument first

No local soccer data exist: there are zero soccer rows in every local odds, outcome, quote and settlement source, so the low-xG extreme alt-total hypothesis cannot be tested at all. Even once data exist, the market heavily prices extreme unders (Under 4.5/5.5 and NO Over 4.5/5.5 are near-85-98c legs), so any edge would be small, fee-sensitive, and could easily be zero after the exact taker fee; data absence means no claim of EDGE or NO EDGE is justified today.

## 1. Hypothesis and why it cannot be tested today

- **Hypothesis (to test once data exist):** in low-xG matchups (both teams' strictly prior xG for and against low), extreme soccer totals such as Under 4.5 or Under 5.5 hit more often than their price implies.
- **Data-availability gate result:** `soccer_data_present = False`. Zero soccer rows were found in parlay legs, odds_hist, Odds API historical partitions, Dec-2026 Kalshi quote logs, results.jsonl, archived combos, and shadow_sim. No B1_market_close baseline, no Kalshi soccer mid/ask, no soccer outcomes and no xG exist locally.
- **Consequence:** no walk-forward fold, no vetoed cell, no placebo cell, no ROI and no OOS predictions can be computed. Per the fixed plan, report INCONCLUSIVE rather than inventing tables or numbers.

## 2. Exact data-availability audit (read-only)

### 2.1 Top-level inventory

- `data/`: 83 entries: `_guardian_backfill, _guardian_close_capture, _guardian_injury_archive, _guardian_paid_feeds, app.log, app.pid, app_wave26.log, backups_pre_x5, cbb, correlations.json, dabble_board, dabble_board.db, dabble_payouts.json, early_season_spreads.sqlite, edge_watch, engine, ensure_running.lock, events_seed_2026-12-10.json, game_lines.db, game_lines.db.capture.lock, game_lines_last_capture.json, gap_scan_latest.json, iteration, kalshi_refresh.lock, kalshi_refresh_loop.lock, kalshi_refresh_loop.log, leg_prob_sidecar.jsonl, lineups.db, lineups.lock, lists, live_snipe, logs, master.db, master.db-shm, master.db-wal, master.db.bak-20261113-midloop-shm, master.db.bak-20261113-midloop-wal, master.db.box-store-snap-68e4a17d2df6581d, nba_1q, nba_factors, nfl_alt_paper.log, nhl_goalie_pretip.lock, nhl_goalie_pretip.sqlite3, nhl_goalie_pretip.sqlite3-shm, nhl_goalie_pretip.sqlite3-wal, nhl_neartip_capture.lock, odds_api_historical, odds_hist.db, odds_hist.db?mode=ro, odds_hist.lock, ops, outside_models, paper_trial_2026-11-06_to_2026-12-05, parlay_alt_calib_v1.json, parlay_cache, parlay_calib_v1.json, parlay_corr_v1.json, parlay_side_calib_v1.json, pick_log_results_backfill_20261208plus.jsonl, pm.db, pm.db-shm, pm.db-wal, predictions, prewarm_pool, projection_cache, raw, raw_ARCHIVE_MANIFEST.json, raw_ARCHIVE_MANIFEST.md, raw_ARCHIVE_MEMBERS.jsonl.gz, real_bets, real_entries.jsonl, real_kalshi_combos.jsonl, real_kalshi_combos_backfill.jsonl, ref, snapshots.db, snapshots.db-shm, snapshots.db-wal, snapshots.db.kalshi-alt.lock, snapshots.db.lock, snapshots.db.news.lock, studies, tunnel.log, x_news.db`
- `research/`: 278 entries; no soccer-named directory (only `calib_replication_2026-11-28` matched a loose name scan, not a data source).
- `data/raw/` top-level entries: 53; soccer-named entries: `[]`.
- `data/_guardian_paid_feeds/` sources: `['bball_index', 'cleaning_the_glass', 'evolving_hockey', 'kenpom', 'manifest_2026-12-26.json', 'pff']` (no soccer source; single 2026-12-26 09:25 PT snapshot, lookahead-banned for pre-capture games).

### 2.2 Odds API historical partitions

- `data/odds_api_historical/event_odds/` sport dirs: `['sport=nba', 'sport=ncaab', 'sport=ncaaf', 'sport=nfl', 'sport=nhl']` (soccer present = `False`).
- `events/` sport dirs: `['sport=nba', 'sport=ncaab', 'sport=ncaaf', 'sport=nfl', 'sport=nhl']`; `targets/` sport dirs: `['sport=nba', 'sport=ncaab', 'sport=ncaaf', 'sport=nfl', 'sport=nhl']`.
- Partition file counts: sport=nba (0 files), sport=nba/kind=close_alts (3039 files), sport=nba/kind=open (85 files), sport=nba/kind=close (85 files), sport=nfl (0 files), sport=nfl/kind=close_alts (801 files), sport=nfl/kind=open (22 files), sport=nfl/kind=close (22 files), sport=ncaaf (0 files), sport=ncaaf/kind=close (25 files), sport=ncaab (0 files), sport=ncaab/kind=close_alts (2032 files), sport=ncaab/kind=close (373 files), sport=nhl (0 files), sport=nhl/kind=close_alts (3340 files), sport=nhl/kind=open (76 files), sport=nhl/kind=close (76 files).
- `manifest.json`: {"status": "stopped: phase phase2 cap 1000000 reached", "updated_at_pt": "2026-12-27 01:09:27", "credits_spent_by_harvester": 1076240, "soccer_mentioned": false, "sports_in_manifest": ["nba", "ncaab", "ncaaf", "nfl", "nhl"]}.
- `_probes/probe_sports.json`: 188 sport keys, 68 are soccer keys (28 active). Soccer keys exist in the Odds API listing but none were harvested locally. Active soccer keys: `soccer_australia_aleague, soccer_austria_bundesliga, soccer_belgium_first_div, soccer_efl_champ, soccer_england_efl_cup, soccer_england_league1, soccer_england_league2, soccer_epl, soccer_fa_cup, soccer_france_ligue_one, soccer_france_ligue_two, soccer_germany_bundesliga, soccer_germany_bundesliga2, soccer_germany_dfb_pokal, soccer_germany_liga3, soccer_italy_serie_a, soccer_italy_serie_b, soccer_netherlands_eredivisie, soccer_portugal_primeira_liga, soccer_saudi_arabia_pro_league, soccer_spain_la_liga, soccer_spain_segunda_division, soccer_spl, soccer_switzerland_superleague, soccer_turkey_super_league, soccer_uefa_champs_league, soccer_uefa_europa_league, soccer_uefa_nations_league`.

### 2.3 Derived tables and logs

| Source | Rows / coverage | Soccer rows |
|---|---|---|
| `fs_parlay_legs.parquet` | rows=949971; sports={"NBA": 779307, "NFL": 82076, "NCAAB": 68286, "NHL": 20302}; price_source={"translated_main_fair": 631421, "consensus_main": 147886, "book_contract": 102378, "book_game_contract": 68286} | 0 |
| `data/odds_hist.db` events (`?mode=ro`) | total=7275; by_sport={"basketball_nba": 3632, "icehockey_nhl": 2633, "americanfootball_nfl": 1010} | 0 |
| `data/odds_hist.db` prop_lines (`?mode=ro`) | total=689912; by_sport={"basketball_nba": 480392, "americanfootball_nfl": 144692, "icehockey_nhl": 64828} | 0 |
| `quote_time_log/log/*.parquet` | files=544; rows=3125146; prefixes=KXNCAAMB=1201126, KXNBA3PT=270312, KXNBAREB=261476, KXNBAPTS=239504, KXNBASPR=231528, KXNBAAST=204576, KXNBATOT=203580, KXNHLPTS=179060, KXNHLTOT=99774, KXNFLSPR=80944, KXNFLTOT=60002, KXNHLSPR=44344, KXNHLGAM=22172, KXNBAGAM=20432, KXNFLGAM=6316 | 0 |
| `research/forward_tracker/results.jsonl` | rows=31540; series=['KXNBA3PT', 'KXNBAAST', 'KXNBAPTS', 'KXNBAREB', 'KXNCAAMBGAME', 'KXNCAAMBSPREAD', 'KXNCAAMBTOTAL', 'KXNHLPTS'] | 0 |
| `data/real_kalshi_combos.jsonl` | rows=2173 | 0 |
| `fbq404_work/shadow_sim.parquet` | rows=9989; sports={"NCAAB": 3889, "NBA": 5536, "NHL": 564} | 0 |

- `data/odds_api_historical/_probes/probes/` holds generic probes (NFL/NBA/NHL/NCAAB/NCAAF/MLB), no soccer event pulls.
- `quote_time_log` series dictionary (`research/model_continuous/quote_time_log/snapshot_quote_log.py`) lists only KXNBA*/KXNHL*/KXNFL*/KXNCAAMB* series; no soccer series exists in the running logger.

## 3. Ingest specification (to implement once data are approved)

### 3.1 Odds API historical pull

- **Endpoints/cost (verified in `research/odds_api_backfill/PLAN.md`):** `/v4/sports` 0; `/v4/historical/sports/{sport}/events` 1 credit; featured odds `.../odds` 60 credits (3 markets x us,eu); event odds `.../events/{id}/odds` 10 x markets returned x regions. History: featured odds from 2020-06-06; additional (alt/prop) markets from 2023-05-03; 5-minute snapshots since Sept 2022.
- **Soccer sport keys (68 available; 28 active in the probe):** prefer the liquid European/domestic set: `soccer_epl, soccer_uefa_champs_league, soccer_uefa_europa_league, soccer_spain_la_liga, soccer_italy_serie_a, soccer_germany_bundesliga, soccer_france_ligue_one, soccer_efl_champ, soccer_england_league1, soccer_netherlands_eredivisie, soccer_portugal_primeira_liga, soccer_usa_mls`. Full list is stored in the JSON `ingest_spec.odds_api_historical.sport_keys_available_probe`. Skip inactive/cup-outright keys.
- **Markets:** featured `h2h`, `spreads`, `totals`; event-level `alternate_totals`, `alternate_spreads`; regions `us,eu` so Pinnacle appears where listed.
- **Season windows (fixed split):**
  - F1 + F2 train: 2023-24 season (2023-08-01 to 2024-05-31, train) -> test 2024-25 (2024-08-01 to 2025-05-31).
  - F2 test / F3 train: 2025-26 (2025-08-01 to 2026-05-31).
  - F3 2026-27 YTD: 2026-08-01 to 2026-12-14 (frozen prior-season fit).
  - Exclude Nov 28-29 from fitting and scoring.
- **Layout:** mirror existing partitions under `data/odds_api_historical/event_odds/sport=<soccer_key>/kind=<close|close_alts|open>/<event_id>.parquet`, `events/sport=<soccer_key>/events.parquet`, `game_snapshots/sport=<soccer_key>/snap_<ts>.parquet`. Use the existing credit-capped, resumable harvester; do not run it without owner approval.
- **Join rules:** convert UTC commence times to America/New_York ET slate_date before any join; never slice raw UTC `[:10]`. Use real-vig consensus_main or real-vig alternate ladder (B1_market_close); ban translated_main_fair (fair == ask) rows from all ROI/EDGE claims.

### 3.2 Outcomes and xG data (absent locally)

- Need: match_id, ET slate_date, league, season, home/away full-time goals (90'+stoppage; exclude extra time), plus per-team per-match xG_for, xG_against, shots, shots_on_target to build strictly prior low-xG features.
- Candidate sources: football-data.co.uk season CSVs (results/shots/corners) and Understat/FBref match xG tables (manual/export or scheduled scrape); licensed feeds only via existing repo credential conventions.
- Leakage rule: every feature uses only matches completed before kickoff; never use same-match xG, never use the 2026-12-26 09:25 PT paid-feed snapshots on pre-capture games.

### 3.3 Kalshi soccer totals forward-shadow capture plan

- **Status:** no Kalshi soccer series in `quote_time_log` today (no rows; series dict has no soccer entry). Verify exact public series tickers first (e.g. league total-goal series such as KXEPLTOTAL/KXUCLTOTAL or equivalents); do not modify running recorders or the live snapshot loop without owner approval.
- **Capture:** separate pregame shadow logger that logs every open soccer total market, both sides, with snapshot_ts_utc/pt, series, event_ticker, ticker, side, line, yes_bid/yes_ask/no_bid/no_ask, sizes, volume, minutes_to_tip, game_start_utc, ET game_date (America/New_York). Refuse rows after kickoff.
- **Settlement:** settle from official full-time goals joined on ET slate_date + team pair, or cached public `/markets` settlement; exclude void/scalar/DNP settlements.
- **Coverage gate:** require 15+ ET dates and 23k+ settled legs from multi-date quote_time_log joined to results before any F3 claim; never use single-date `real_kalshi_combos.jsonl` alone.
- **Maker guardrail:** after shadow rows exist, run `research/freebuff_runs/maker_fill_simulator.py` on `research/freebuff_runs/fbq404_work/shadow_sim.parquet` (fill-conditional adverse selection E[y | ask_crosses_bid_pretip], strict min ask <= L at bid and bid+1c) before any maker-ROI claim. No maker-ROI claim is made here.

### 3.4 Evaluation plan once data exist

- **Booster cells:** Under 4.5 / Under 5.5 / NO Over 4.5 / NO Over 5.5 in the 85-98c side-ask band, spread <= 0.05-0.06. Report per cell: n, games, ET dates, hit rate, mean side ask, hit minus ask, exact ceil taker fee `ceil(7*p*(1-p))/100`, fee-adjusted taker ROI in $ per $1, blowup rate (share of losses), with and without the low-xG veto.
- **Veto vs controls:** compare the vetoed cell with the same unvetoed cell and a price-matched placebo cell from the same sport/market/price band.
- **Feature discovery:** invent and walk-forward test at least 2 new candidate variables from local PBP/box/derived tables per the mechanism (e.g. rolling prior xG-for/against differential, xG finishing-luck residual, set-piece xG share, schedule congestion/rest days, late-game game-state effects).
- **Dual baseline:** F1/F2 must beat real-vig B1_market_close (consensus_main or real-vig alternate ladder); F3 must beat Kalshi mid. EDGE also needs fee-adjusted taker ROI at real ask > 0 with game- and date-clustered 95% CI lower bounds > 0, BH q <= 0.05 across every cell tested, and >= 50 bets. DEPLOYABLE FIX needs a significant predictive/calibration/risk improvement under the same rules without a profitable-ROI claim.

## 4. Artifacts and hygiene

- Script: `research/freebuff_runs/fbq802_ee_t1_soccer_low_xg_extreme_total_booster_data_gate.py`
- Metrics: `research/freebuff_runs/fbq802_ee_t1_soccer_low_xg_extreme_total_booster_data_gate.json`
- OOS predictions: `research/freebuff_runs/fbq802_ee_t1_soccer_low_xg_extreme_total_booster_data_gate_preds.csv` (header only, 0 rows; no soccer data to score)
- Report: `research/freebuff_runs/fbq802_ee_t1_soccer_low_xg_extreme_total_booster_data_gate.md`
- Appended 5-line summary to `research/freebuff_runs/MASTER_FINDINGS.md` (append only; no overwrite).
- Hygiene: `odds_hist.db` opened read-only with `?mode=ro`; no synthetic-ask ROI; no maker-ROI claim; no paid-feed lookahead; no intermediate raw prediction dumps created or kept; no bets/orders/APIs/recorders/live models touched; no secrets read/printed; no git commit/push; no existing git-tracked report overwritten.

## 5. Pass/Fail gate status

INCONCLUSIVE because coverage is zero (no soccer odds, no outcomes/xG, no Kalshi soccer quotes). EDGE=False, DEPLOYABLE_FIX=False. This is not NO EDGE: the hypothesis remains untested until the ingest spec above is executed.
