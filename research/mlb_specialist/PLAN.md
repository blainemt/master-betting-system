# MLB 2027 build plan (MLB Specialist) — written Tue Dec 8 2026, 3:25 PM PT

Goal: a full MLB data pipeline, calibrated model set and Kalshi/Dabble leg builder ready before Opening Day (MLB schedule API shows the 2027 regular season starting Wed Mar 24 2027; 2,430 games). Everything lives under `research/mlb_specialist/`. No protected DBs, recorder, :8787 app, forever2.sh or tracked source are touched. Nothing is pushed. No bets, deposits or external sends.

Standing orders obeyed: bets are parlays only at $1 and every leg is rated on our own calibrated model p (floor test), so the model's job is **calibrated probabilities**, not just ranking. MLB has no model today ("MLB: DEFERRED" in `game_model.py` / `period_markets.py`).

## 1. Inventory of what already exists

### In master-betting (by filename/size only; no DB contents opened)
- **No MLB model, features, predictions or history anywhere.** No `models/mlb*.py`, no MLB coefficient/backtest json (NBA, NFL, NHL have `models/nba.py`, `nhl.py`, `nfl.py`, `*_coefficients.json`, `backtest_*.json`).
- MLB plumbing stubs already wired and ready to receive an MLB model:
  - `feeds/dabble_board.py` — `CODES['mlb'] = ('MLB',)`: the Dabble board feed already knows the MLB code.
  - `scripts/real_kalshi_leg_loader.py` — `("KXMLB","mlb")` prefix for grading real Kalshi legs.
  - `engine/placeable.py` — `build(..., sports=('nba','nfl','nhl','mlb'))`.
  - `period_markets.py` — MLB listed with `F5` period market, status DEFERRED. `game_model.py` — MLB returns no model.
- Reusable engine (sport-agnostic, offline): `engine/sim.py` (NB/normal copula sim, alt ladders), `engine/parlay.py` (ticket construction), `engine/calibrate.py`, `cal_blend.py`, `floor_cal.py`, `leg_floor.py`, `tailcal.py`, `feature_store.py` (as-of cutoff + feature availability timestamps), `venue.py` (Kalshi fee/cost math, Dabble pricing: `docs/DABBLE_PRICING.md`), `injury_gate.py`, `availability.py`, `pregame.py` (fail-closed start-time gate), `quote_freshness.py`, `parlay_rules.py`, `data/parlay_corr_v1.json` (correlation fits; MLB needs its own).
- NBA/NHL pregame pattern to mirror: per-slate audit note (e.g. `research/nba_specialist/2026-12-08_pregame.md`: legs list, injury/lineup news with fetch times, per-leg KEEP/SWAP/DROP, recheck times), `data/lineups.db` (9.7 MB, lineup capture), `pregame_freeze.py`, `scripts/pregame_freeze_check.py`, `scripts/nhl_confirm_fixture.py` + `nhl_neartip_capture.py` (confirmed-starter capture near tip), `scripts/unders_pregame_refresh.py`, Slate Planner (`research/slate_planner/`, grid status), `research/dabble_tracking/` (builders, slips, grading).
- Kalshi/Dabble leg builders: `research/dabble_tracking/builders/<date>_dabble/cands.json` → slips; Kalshi path = `research/kalshi_scout`, `scripts/real_kalshi_leg_loader.py`, `data/real_kalshi_combos.jsonl` (ticket log with side_ask, model_floor, target_multiple, slate_date), `research/slate_planner/grid_status.py` (5x4 floor grid).
- **MLB odds data on the box:** none found by filename outside the big live DBs (`data/game_lines.db` 77 MB, `data/dabble_board.db` 37 MB, `odds_hist/`, `master.db`, `odds_hist.db`), which I did not open. Whether those hold any 2026 MLB game lines is **unknown and should be checked by whoever owns them (read-only)** before relying on it. MLB season is over, so nothing live.
- Paid odds APIs are off the table (Blaine's call, Dec 8 2026); all odds history comes from the free sources in section 3b.

### MLBBM (github.com/blainemt/mlbbm, read-only; ~3,900 files)
- Python/SQLAlchemy/Streamlit "safe-local research app", Postgres schema (SQLite default). Scope: full-game ML, F5 ML, pitcher K props, pitcher outs props; later hitter props, HR props, totals.
- **Mostly governance scaffolding, not a proven model.** Huge `docs/CAMPAIGN_OS_*` (a ~1 MB state file, 670 KB work queue) and hundreds of `campaign_os_*` repair scripts. Per its own docs, production proof chain is blocked (0 canonical quote joins); its real-data cohort is Retrosheet 2024+2025 only (4,951 games), with odds lineage blocked. Do not copy the process layer.
- Worth borrowing (ideas, re-written fresh, not imported):
  - `backtesting/leakage.py` + `splits.py`: explicit `assert_no_lookahead` (feature_as_of_ts <= prediction_ts < event_start) and `assert_training_before_prediction`, walk-forward splits.
  - Feature module list (a good checklist): `bullpen`, `bullpen_leverage_depletion`, `pitcher_rest_stress`, `pitcher_leash`, `handedness_splits`, `lineup_quality/weighting/pocket_sequencing`, `park_weather`, `weather_factors`, `umpire_context`, `catcher_battery_context`, `pitch_mix_matchups`, `travel_asymmetry`, `schedule_context`, `true_talent` (shrinkage), `recent_form`, `opponent_k_autofill`, `public_tax_score`, `market_derivative_lag`.
  - Models: `pitcher_strikeouts`, `pitcher_outs`, `hitter_props`, `home_run_props`, `total_bases_model`, `hrr_model`, `totals`, `f5_moneyline`, `team_moneyline(_v2)`, with `*_bootstrap` for uncertainty.
  - Source-role discipline (`docs/SOURCE_ROLES.md`): Retrosheet = labels; Savant/pybaseball/FanGraphs = features; sportsbook archives = markets only; never mix.
  - Clients: `the_odds_api_client.py`, `sportsgameodds_client.py` (alt odds source), `baseball_savant_import.py`, `fangraphs_import.py`, `park_factor_import.py`, `ballparks.py`.
- Takeaway: MLBBM gives us a feature checklist and leakage rules, plus the lesson that its lane stalled for lack of real point-in-time odds. We must solve odds capture (section 4) on day one.

## 2. Markets to model (Kalshi and Dabble)

**Kalshi MLB daily series (public API, verified live; `settled` markets with results are retrievable for history):**
| Group | Kalshi series | Model needed |
|---|---|---|
| Game winner | `KXMLBGAME` | team win prob (ML), calibrated |
| Run line / spread | `KXMLBSPREAD` | margin distribution (1.5, 2.5 alts) |
| Game total (O/U ladder) | `KXMLBTOTAL` | total runs distribution, alt totals 6.5…12.5 |
| Team total | `KXMLBTEAMTOTAL` | per-team runs distribution |
| First 5 / 3 / 7 innings | `KXMLBF5`, `KXMLBF5SPREAD`, `KXMLBF5TOTAL`, `KXMLBF3`, `KXMLBF7` | inning-level sim, depends on starter length |
| Run in first inning | `KXMLBRFI` (also `KXMLBINNINGWIN`, `KXMLBINNINGTOTAL`) | 1st-inning scoring prob |
| Player hits | `KXMLBHIT` (1+, 2+, 3+) | batter PA x hit prob |
| Total bases | `KXMLBTB` | batter outcome distribution |
| Home runs | `KXMLBHR` (also `KXMLBNEXTHR`) | HR/PA, park, weather |
| Hits+Runs+RBI | `KXMLBHRR` | joint batter model |
| RBIs / walks / SB | `KXMLBRBI`, `KXMLBWALK`/`KXMLBWA`, `KXMLBSB` | lineup spot + team run context |
| Pitcher strikeouts | `KXMLBKS` (N+ ladder) | K/BF x batters faced; sample seen: "Drew Rasmussen: 9+ strikeouts?" |
| Pitcher outs / hits allowed / earned runs | `KXMLBOUTS`, `KXMLBHA`, `KXMLBERA` | pitcher length + run prevention |
| Lineup / starter confirmation | `KXMLBSTARTINGLINEUP`, `KXMLBSTARTER`, `KXMLBSTART`, `KXMLBPITCH` | not modeled for bets; used as pregame checklist cross-check |
| Skip (futures/awards/derby): `KXMLBWINS-*`, `KXMLBAL/NL`, MVP/Cy etc. | not in scope for the daily ladder | |
Note: Kalshi per-day tickers look like `KXMLBHIT-26OCT282000MILTB-MILSFRELICK10-3` (date, time, away/home, player, threshold). Settled markets and results available in bulk from `GET /trade-api/v2/markets?series_ticker=…&status=settled` (200 per page, cursor); this is our **free source of realized Kalshi lines for backtest and calibration** (earliest MLB date still to be checked in phase 1).

**Dabble MLB (board feed already has code `MLB`; board is empty until spring training, so exact list of props/lines is to be verified then):** expected pick'em props: hits, total bases, home runs, RBIs, runs, H+R+RBI, walks, stolen bases, singles/doubles, batter strikeouts, pitcher strikeouts, pitcher outs recorded, hits allowed, earned runs, walks allowed; plus game lines on some boards. Pricing follows `docs/DABBLE_PRICING.md` (decimal quote → no-vig p; standard picks 1.0x; entry schedule governs payout). Same model p drives both venues; only price, line grid and settlement rules (push/void, DNP) differ.

## 3. Data source matrix (every row tested Dec 8 2026 with a tiny sample; samples in `samples/`, ~9 MB total)

| Source | What | Verified? | Coverage | Rate limit / notes |
|---|---|---|---|---|
| MLB Stats API `statsapi.mlb.com/api/v1/schedule?hydrate=probablePitcher,lineups,officials,weather,venue,decisions` | schedule, results, probable pitchers, **final lineups**, umpires (HP+bases), weather text (temp, wind dir/mph, sky), venue | **OK** (200, 0.7 s, 108 KB per day, 15 games) | all seasons I probed (2008, 2015, 2018 all return full days); 2026: 2,459 reg games; 2027 schedule already published | no published limit; keep ≤2 req/s. Lineups here are post-game final, not time-stamped pregame |
| MLB Stats API boxscore `/game/{pk}/boxscore` | batting order, full player lines, officials, bullpen usage (pitchers used, pitches) | **OK** (172 KB/game) | all | ~1 s each; 2,430 games/season |
| MLB Stats API `feed/live` (v1.1) | every play, weather, venue, review, flags | **OK** (864 KB/game; too big to bulk, use only for gaps) | all Statcast era | prefer Savant for pitch level |
| Baseball Savant Statcast CSV `statcast_search/csv` | pitch level (119 cols: velo, spin, release, location, launch speed/angle, xwOBA, run exp, bat speed 2023+, arm angle, fielders, umpire name) | **OK** (one day 4,424 pitches, 3.0 MB CSV, 9.4 s) | 2016 sample verified (batted-ball + spin present); tracking-era 2015+; use 2018-2026 | cap 25,000 rows/request, so request **one day at a time**; no published limit; keep ~1 req per 3 s (a season ≈ 190 days ≈ 10-15 min) |
| `pybaseball` | wrapper over Savant/FanGraphs/BRef | not installed; **not needed**, we call Savant CSV directly (fewer deps) | | FanGraphs/BRef scraping is fragile; avoid |
| Savant park factors page (`/leaderboard/statcast-park-factors`) | per-venue index (wOBA, HR, hits, etc.), 3-yr rolling | **OK** via embedded JSON `var data = [...]` in HTML (csv=true does not return CSV) | 2025 sample, per year selectable | one request per year |
| Retrosheet game logs `retrosheet.org/gamelogs/glYYYY.zip` | one row/game: score, line score by inning, starters, umpires, attendance, lineup | **OK** (466 KB zip/season; gl2024, gl2025 downloaded; gl2026 not yet posted) | 1871-2025 | free; attribution notice required; best for inning-level labels (F5/F1) cross-check |
| Chadwick Bureau register `people-*.csv` | ID map mlbam <-> retro <-> bbref <-> fangraphs | **OK** (people-0.csv 4.3 MB, columns key_mlbam, key_retro, key_bbref, key_fangraphs) | all | GitHub raw; people-0..f total ~70 MB |
| Open-Meteo archive `archive-api.open-meteo.com` | hourly temp, humidity, pressure, wind speed/dir, precip by lat/lon | **OK** (200, 1.6 KB/day) | 1940-present | free non-commercial, ~10k calls/day; one call per venue-season suffices (hourly, a whole year) |
| MLB Stats API `/venues?hydrate=location,fieldInfo` | venue lat/lon, roof type, dimensions, elevation | to run in phase 1 (same API, expected OK) | | |
| Kalshi public API (`api.elections.kalshi.com/trade-api/v2`) | MLB series list, settled markets, results (+ candlesticks for price history) | **OK** (series list 220 MLB-related tickers; 200 settled markets/page) | settled MLB markets exist at least from Oct 2026; earliest date TBD | public read; polite 1 req/s; documented in `docs/pm_kalshi_rate_limits.md` |
| Free historical prop odds | none found that is free and complete | no | | Sportsbook Reviews Online has ML/total/run line xlsx through ~2021 (not tested, offline archive); SBR/Covers not scraped. Plan: our own forward capture from spring training |
| Dabble / Kalshi live boards | current props and prices | feeds exist in repo (`feeds/dabble_board.py`, Kalshi loaders); MLB boards empty in offseason | | start capture when spring training boards post (late Feb) |
| FanGraphs / BRef projections (Steamer/ZiPS, Stuff+) | preseason priors | not tested (scrape fragile; Firecrawl optional) | | optional; our own shrinkage priors from Statcast first |

## 3b. Closing lines and price history actually collected (Dec 8 2026; details in data/lines/COVERAGE.md)
- **Game closers (ML, run line, total) joined to gamePk: 99.4-100% of regular-season games in every season 2018-2026** (any source). Sources: SBR archive xlsx 2018-2021 (one consensus line per game, with open and close, run line price, total price); SBR-derived GitHub dataset (vartabje) 2022-2026 with bet365, DraftKings, FanDuel open and close; ESPN core odds API 2018-2026 (per-book rows: Bet365, DraftKings, ESPN BET, Caesars, MGM, etc.; open/close/current). Sanity check: no-vig closing ML log loss 0.669-0.674 against actual results and closing total bias +0.45 runs in every source, as expected.
- **Player props / team totals history: none free.** Kalshi settled markets (public API, 2026 season only: KXMLBKS 34.7k markets, KXMLBOUTS 2.4k, KXMLBHIT 142k, KXMLBTB 172k, KXMLBHR 83k, plus game/total/spread/team total) with hourly candlesticks sampled for K and outs. The Odds Gap sells MLB props history (June 2026 on, paid; free sample week only), not used. Dabble has no history.

## 4. Odds strategy (price truth is the scarce resource)
1. **Calibration does not need prices**: model p vs outcome, measured walk-forward (Brier, log loss, reliability by bucket, tail legs at 70/75/80/85% floors). All 2018-2026 labels are free.
2. **Edge/price validation** needs prices, from (a) Kalshi settled markets + hourly candlesticks for 2026 (collected, see 3b), (b) free closing ML/run line/total archives for 2018-2026 (see 3b). Player-prop closing prices before 2026 are not available free; forward capture covers 2027.
3. **Forward capture from spring training (Feb-Mar 2027)**: snapshot Kalshi and Dabble MLB boards, lineups and probables every 15 min on game days into our own store, time-stamped. This is what makes 2027 in-season backtests honest.

## 5. Storage plan
- Box: `/dev/vdb` 128 GB, **93% used, 11 GB free** (Dec 8 3:07 PM PT). Keep MLB total local footprint **under ~3 GB**; target ~1.5 GB.
- Format: parquet, zstd level 3, one file per season per table, under `research/mlb_specialist/data/<table>/<season>.parquet` (not git-tracked; add nothing under `data/` to git).
- Estimates (measured 0.83 MB parquet for a 4,424-pitch day, ~190 bytes/row on a small file; full-season files compress better):
  - Statcast pitch level: ~710k pitches/reg season, so about **90-130 MB/season zstd** (119 cols; trimming to ~70 modeled columns would cut it ~35%). 2018-2026 (9 seasons) ≈ **0.8-1.2 GB**; postseason adds ~3%.
  - Game table (schedule + weather + umpires + probables + lineups + park): ~2,430 rows x 9 seasons, <10 MB total.
  - Boxscore player lines (batter and pitcher game logs): ~2,430 games x ~45 player rows, ~4-6 MB/season, about 50 MB total. Raw boxscore JSON is not kept (172 KB x 2,430 = 420 MB/season); we parse and discard.
  - Retrosheet logs 9 x 0.5 MB, Chadwick ~70 MB (only needed columns kept ~10 MB), Open-Meteo hourly ~30 venues x 9 yrs ~15 MB, park factors <1 MB.
  - Odds/Kalshi history: small (<200 MB).
  - **Total ≈ 1.1-1.6 GB.**
- Google Drive backup (<redacted-email>, per standing orders, automatic, no asking): after each pull verified, upload `data/statcast/*.parquet` (the bulk, ~1 GB) once as a one-time archive under `master-betting-backups/mlb/` and keep local only the last 3 seasons if the box gets tight (>95%); the small tables stay local. Large uploads deferred for now per brief; manifest of what goes to Drive: all of `data/statcast/`, `data/boxscore_lines/`, `data/odds_hist_sample/`. Record sizes and sha256 in `data/MANIFEST.md`.
- Free-disk guard: scripts abort if free space < 5 GB.

## 6. Phased timeline (Dec 8 2026 -> Mar 24 2027)
**Phase 0 - this week (Dec 8-14): plan + first pulls.** PLAN.md; scripts in `research/mlb_specialist/scripts/`; pull MLB Stats API game table + boxscore lines for 2026 and 2025, Statcast 2025; record sizes and timing; fix IDs via Chadwick.
**Phase 1 - data pipeline (Dec 15 - Jan 4).** Backfill 2018-2024 (Statcast ~15 min/season, boxscores ~45 min/season at 1 req/s, schedule/weather/umps in the same pass); Retrosheet logs; Open-Meteo by venue; park factors by year; venue metadata; Kalshi settled MLB market history (all series in section 2); validation checks (row counts per game, null rates, duplicate pitches); publish `data/MANIFEST.md`; Drive archive of Statcast.
**Phase 2 - feature store (Jan 5 - Jan 31).** All features built with `as_of` timestamps, reusing `engine/feature_store.py` conventions and an `assert_no_lookahead` check: pitcher splits (L/R, pitch mix, K%, BB%, xwOBA, BF per start, pitch-count/leash), batter splits (vs L/R, platoon, xwOBA, K%, barrel%, spray/park), park factors (HR/runs by handedness), weather (temp, wind component to CF, humidity/pressure, roof), HP umpire zone/run tendency (from Savant called-strike outcomes), bullpen usage (pitches/innings last 1/3/5 days, leverage arms available), lineup (confirmed order, projected PA by slot, handedness mix), team ratings with shrinkage, rest/travel/day-night. Preseason priors from 3-year weighted Statcast with regression to the mean.
**Phase 3 - models + walk-forward backtests (Feb 1 - Feb 28).** Strict out-of-sample: train through season N-1, test season N (and rolling monthly refits inside 2026); calibration per market with isotonic/Platt fit on prior seasons only. Order: (1) pitcher K and outs (cleanest signal), (2) batter hits/TB/HR/RBI via PA-level outcome model + lineup slot, (3) game total and team totals via run distributions (negative binomial/Skellam consistent with `engine/sim.py`), (4) ML/run line/F5, (5) alt totals ladder. Report per market: Brier/logloss vs naive baseline, reliability at 70/75/80/85% floors, N per bucket, and price-based EV on Kalshi 2026 settled lines when prices exist. A market only ships if its 75-85% buckets are calibrated within tolerance OOS; otherwise it is excluded from legs.
**Phase 4 - leg builder + pregame (Mar 1 - Mar 14).** Plug `models/mlb.py`-style predictor into `engine/placeable.py`/`game_model.py` through a **proposed change set for approval** (tracked source is not touched by me); Kalshi series mapping (section 2 table) and Dabble line grid; MLB correlation fits (same-game: pitcher K vs opposing hitters hits/TB; total vs team totals; HR vs park/wind) for `engine/sim.py`; floor-grid support (50x-1000x at 70-85% floors) with legs per ticket and correlation-aware effective_n.
**Phase 5 - spring-training shadow (Mar 15 - Mar 24).** Run the whole stack on spring-training/pre-opening boards in shadow, capture lineups/probables/prices, rehearse the daily pregame checklist; freeze model versions before Opening Day.

## 7. Pregame checklist for MLB (mirrors NBA/NHL notes in `research/nba_specialist/`)
1. Slate: games, first-pitch times (PT), doubleheaders, postponements (weather); `engine/pregame.py` gate: nothing after first pitch.
2. **Starting pitchers**: probable vs announced (statsapi probables, Kalshi `KXMLBSTARTER`); a scratched/changed starter invalidates every K/outs/hits-allowed leg and shifts ML/total/F5.
3. **Lineups**: confirmed lineup (usually 2-4 h before first pitch), batting order slot, platoon/bench days; a hitter not in the lineup is a void/DNP risk (Dabble/Kalshi rules differ); recheck at T-90 and T-30 min.
4. Injuries/IL and late scratches (ESPN injuries + RotoWire expected lineups, as in the NBA note), opener/bulk-reliever games, call-ups.
5. Weather: temp, wind to/from CF, humidity, roof status, delay/rain-out risk (statsapi weather + Open-Meteo forecast); Kalshi has `KXMLBDELAY`.
6. Umpire: HP umpire assigned (known morning of) and his run/K tendency.
7. Bullpen: usage last 3 days, closer/setup availability (affects F5 vs full game and late legs).
8. Line shopping/price: Kalshi side_ask vs Dabble line, `quote_freshness`, model p calibrated, floor test per slate-planner rules.
9. Output file per slate `research/mlb_specialist/<date>_pregame.md` with source fetch times, per-leg KEEP/SWAP/DROP, recheck times.

## 8. Risks
- **No historical prop prices** free (only Kalshi 2026 settled markets/candles); mitigation = Kalshi 2026 history + forward capture of Kalshi and Dabble boards from spring training.
- **Lineup look-ahead**: historical final lineups are post-game; a backtest using them overstates certainty (scratches, late changes). Mitigation: model P(plays) and project PA from prior-lineup slot unless lineup is confirmed; label confirmed-lineup-only results separately.
- Calibration of tails (75-85% floors, 40+ leg parlays): need many OOS bucket samples; hits/Ks are plentiful, HR/RBI thin; correlation between legs in the same game is real (shared bullpen, park, weather).
- Rule changes (pitch clock 2023, shift ban, bigger bases) make pre-2023 offense and SB less comparable; use season effects and weight recent years.
- Regime/roster risk in offseason (trades, FA, ABS challenge system if adopted) means preseason priors are noisy; early-season uncertainty widening needed.
- Disk at 93%: strict footprint cap and Drive archive; avoid raw JSON hoarding.
- Source fragility/terms: Savant and statsapi are unofficial public endpoints; cache raw pulls once, be polite. Open-Meteo free tier is non-commercial.
- Execution: any hook into tracked source needs approval; leg builder stays outside the live app until promoted.

## 8b. First pulls: results (Dec 8 2026, 4:00 PM PT)
Measured, not estimated: 2025 Statcast = 726,773 pitches (2,477 games, reg+post), 130 MB zstd (179 bytes/row), 25 min of requests at ~2.5 s sleep plus ~8 s/day response (40 min wall). 9 seasons 2018-2026 = ~1.15 GB. Savant's `umpire` column is empty (0% filled); home-plate umpire comes from the MLB Stats API game table (`hp_ump_id`, filled 100%). Probable pitcher equals actual starter in 99.8% of 2025 games (so probables are a fair preseason proxy, but a scratch is the main void risk). Game table, box lines, weather, parks: <3 MB per season. See `DATA_MANIFEST.md` and `scripts/` (resumable, disk-guarded).

## 9. Next 3 steps
1. Pull and validate the first data (this turn): MLB Stats API 2026 + 2025 game table with weather/umpires/probables/lineups, boxscore player lines, Statcast 2025 (and 2026 if time/disk allow), Chadwick ID map; write `data/MANIFEST.md`.
2. Backfill 2018-2024 the same way (rate-limited, resumable scripts), add venues + Open-Meteo weather + park factors + Kalshi MLB settled-market history; then archive Statcast to Drive.
3. Build the Kalshi 2026 K/outs/hits/TB price table (candles joined to calibrated p) for the first edge read, then Statcast-based pitcher features and the hitter-prop PA model.

## 8c. Progress, Dec 8 2026 evening (details in backtests/REPORT.md)
- All Statcast 2018-2026 archived to Drive; local keeps only per-game aggregates (`data/sc_agg/`, ~15 MB total). `pull_statcast.py` now waits out temporary low-disk dips.
- Starter K/outs v2 features (Statcast form, confirmed lineup K% by hand, ump x weather): K log loss -1.2 to -1.6%; outs flat. K model ties Kalshi 3-6 h before first pitch; never beats the pregame mid.
- Market blend (walk-forward by month) does not beat the Kalshi mid on any series.
- Batter model (hits, TB, HR, H+R+RBI) beats baselines every season 2024-2026; vs Kalshi it ties tight markets, edges wide-spread ones on Brier only; no tradable EV after spread and fees.
- Next: maker-order (limit) EV with a fill model; projected lineups for early snapshots; outs bullpen/hook features; more batter candles.
- Phase 4 (Dec 8, 8 PM): projected-lineup batter model (fair at 3-6 h), outs fatigue/hook features (-0.2 to -0.3% log loss), maker-order simulation with conservative trade-through fills (partial sample). No strategy beats Kalshi beyond 2 SE; adverse selection dominates resting orders. Next: full maker run, cancel-on-news rule.
