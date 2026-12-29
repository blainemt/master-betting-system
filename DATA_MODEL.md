# Data model and database system design

Sports betting research and Kalshi parlay system in `/workspace/master-betting`. Schema, metadata and row counts were read on Dec 28, 2026, between about 6:55 and 7:20 PM PT. Every database was opened read-only (`sqlite3.connect('file:PATH?mode=ro', uri=True)` plus `PRAGMA query_only=ON`). Only `sqlite_master`, `PRAGMA table_info / foreign_key_list / index_list`, `COUNT(*)`, a few `GROUP BY` sport counts, and one or two key-column samples per table were run. The databases are live, so counts move.

## 1. System overview

The system is a set of SQLite files plus Parquet datasets and append-only JSONL ledgers. There is no single database server. Each store has its own writer process, and relationships across stores are logical: they share identifiers, but no foreign key crosses a file boundary. Inside the files, only one foreign key is declared (`early_season_spreads.sqlite: grades.observation_id -> observations.id`).

| Store | Size | Journal | Purpose | Main tables (rows) |
| :--- | ---: | :--- | :--- | :--- |
| `data/master.db` | 21.4 GB (+1.2 GB WAL) | WAL | Operational core: events, book quotes, model forecasts, pick and ticket logs, grading, list snapshots, ops logs | `quotes` 20,078,730; `pick_log` 453,831; `p0_ledger` 450,721; `pick_settlement` 447,372; `receipts` 164,755; `forecasts` 62,032; `sched_log` 25,896; `news_log` 10,600; `list_grades` 4,131; `list_snapshots` 3,670; `pregame_freeze_run` 2,110; `events` 959; `angles` 682; `capper_picks` 458; `ticket_log` 274; `meta` 242 |
| `data/snapshots.db` | 11.4 GB (+298 MB WAL) | WAL | Append-only, immutable capture archive from the recorder: sportsbook and Kalshi lines, Kalshi ladders and offers, injuries, lineups, goalies, news events and news-to-price lag, raw HTTP bodies | `kalshi_ladder_snapshot` 1,916,409; `line_snapshot` 906,790; `news_lag` 698,179; `injury_snapshot` 51,020; `snapshot_run` 26,106; `raw_blob` 15,863; `kalshi_offer_capture` 15,030; `lineup_snapshot` 12,415; `kalshi_offer_page` 7,483; `news_event` 3,377; `event_snapshot` 402; `goalie_snapshot` 170 |
| `data/pm.db` | 2.9 GB | WAL | Prediction-market history for Kalshi and Polymarket: market catalog, price history, trades, and a mapping to our event ids | `pm_trades` 5,363,633; `pm_prices` 1,395,392; `pm_markets` 327,538; `map_events` 52,179; `requests` 13,531; `completed` 2,177; `pm_alt_*` 0–1 |
| `data/game_lines.db` | 1.2 GB | rollback | Historical game lines (open and close) with results and provenance; NFL goes back to 1999 | `game_lines` 1,109,285; `raw_manifest` 204,625; `game_events` 9,789; `game_results` 9,609; `game_context` 7,397; `provenance` 2,703 |
| `data/raw/gap_capture/cbb_game_lines.sqlite3` | 1.8 GB | rollback | CBB/NCAAB game-line capture, same schema as `game_lines.db`. Reached through a symlink into `/var/tmp/relocated_from_workspace/` | `game_lines` 1,659,178; `raw_manifest` 324,962; `game_events` 1,373; `game_results` 1,255 |
| `data/raw/gap_capture/game_lines.sqlite3` | 1.2 GB | rollback | Live NBA/NFL/NHL game-line capture, same schema (also a symlink into `/var/tmp`) | `game_lines` 1,268,702; `raw_manifest` 197,713; `game_events` 763 |
| `research/offfeed_edges/data/offfeed.db` | 1.4 GB | rollback | Off-feed research lane: weather and wind forecasts, scraped pages, Kalshi ladders, paper trades | `kalshi_ladder` 4,656,932; `paper` 31,406; `wind_forecast` 20,327; `games` 449; `shadow_features` 416; `kalshi_events` 240; `team_names` 219; `fc_pages` 189; `n1_follow` 35 |
| `data/edge_watch/news_watch.db` | 1.1 GB | rollback | News-latency watch: ESPN injury/status changes next to Kalshi quote changes | `quote` 3,681,150; `quote_state` 119,974; `poll` 11,625; `news` 4,081; `news_state` 4,042 |
| `data/odds_hist.db` | 228 MB | rollback | Historical player-prop lines from The Odds API, 2023–2026, NBA/NFL/NHL. The approved read-only research database | `prop_lines` 689,912; `events` 7,275; `ledger` 4,120; `runs` 20 |
| `data/dabble_board.db` | 37 MB | rollback | Dabble player-prop board snapshots | `board` 121,001 |
| `data/nhl_goalie_pretip.sqlite3` | 28 MB | WAL | NHL starting-goalie status captured before tip | `goalie_pretip_snapshots` 6,581 |
| `data/odds_api_historical/checkpoint.sqlite` | 13 MB | rollback | Checkpoint and request ledger for the Odds API historical backfill (the data itself is Parquet) | `requests` 27,994; `events` 13,560 |
| `data/lineups.db` | 11 MB | rollback | DailyFaceoff NHL lines and projected-minutes snapshots | `dfo_lines` 57,438; `rw_proj_minutes` 4,561 |
| `data/early_season_spreads.sqlite` | 2.8 MB | rollback | Paper study of early-season spread angles | `observations` 6,617; `grades` 6,475; `refresh` 55 |
| `data/x_news.db` | 70 KB | rollback | X (Twitter) news posts and parsed status events | `x_post` 113; `x_poll` 7; `x_news_event` 0 |
| `data/raw/gap_capture/supplemental.sqlite3` | 15 MB | WAL | Supplemental injury archive with the snapshots schema | `injury_snapshot` 27,632; `raw_blob` 90 |

Columnar and file stores:

| Store | Size / count | Purpose |
| :--- | :--- | :--- |
| `data/odds_api_historical/` | 407 MB, 20,908 Parquet files | Historical Odds API snapshots, Hive-partitioned `sport=…/kind=open|close|close_alts` (nba, ncaab, ncaaf, nfl, nhl), plus `events/`, `game_snapshots/`, `targets/` |
| `data/cbb/` | 2.8 GB | CBB-only Parquet: games, schedules, rosters, player and team box scores for 2023–2027, closing lines, features, out-of-sample predictions |
| `research/feature_mart/` | 12 MB, 28 Parquet files | Research mart built from `odds_hist.db`, partitioned `prop_lines/sport=…`, plus `pbp/` play-by-play and opportunity tables per sport; `manifest.json` records SHA-256, rows and the cutoff |
| `data/real_kalshi_combos.jsonl` | 37 MB, 2,322 rows | Append-only ledger of real Kalshi combo tickets: 312 placement rows, 792 `leg_grades` rows, 1,218 other rows (settlements, closes, corrections, backfills) |
| `data/real_bets/` | 598 JSON files | Per-ticket receipts (`*_receipt.json`) and leg lists (`*_legs.json`, 134 files) |
| `data/real_entries.jsonl` | 24 KB, 5 rows | Older real entries (Dabble hedge and Kalshi RFQ combos) with embedded legs |
| `data/leg_prob_sidecar.jsonl` | 107 MB, 174,015 rows | Per-leg probability snapshots (`model_p`, `cal_p`, ask/bid, `tip`, `computed_at`) keyed by ticker and side |
| `research/live_tracker/latest.json` | 259 KB | Live tracker output: `rows` (one per ticket), `summary`, `kalshi_settled`, `page_slot`; `history/` keeps compact snapshots |

No DuckDB files were found.

## 2. Data flow

1. **Ingestion.** Collectors poll external sources: The Odds API (live and historical), sportsbook feeds (Pinnacle, FanDuel, Bovada, Underdog, Dabble), Kalshi market and order-book endpoints, Polymarket, ESPN scoreboards, injuries and odds, DailyFaceoff NHL lines, X posts, and weather forecasts.
2. **Capture stores.** The recorder (`recorder/`, `recorder/storage.py`) appends to `snapshots.db`. `app.py` writes quotes, events and forecasts to `master.db`. `scripts/pm/` fills `pm.db`. `odds_hist/pull.py` fills `odds_hist.db`. The game-line builders fill `game_lines.db` and the gap-capture databases. Smaller collectors fill `lineups.db`, `nhl_goalie_pretip.sqlite3`, `dabble_board.db`, `news_watch.db`, `x_news.db` and `offfeed.db`.
3. **Research mart.** `research/ops/build_feature_mart.py` turns `odds_hist.db` and public play-by-play into per-sport Parquet, sealed at Eastern-time slate date `<= 2026-12-26`.
4. **Features and models.** Per-sport models (`models/nba.py`, `models/nfl.py`, NHL models, the CBB pipeline) and the engine (`engine/`: de-vig, calibration, injury gate, quote freshness, pregame gate) produce leg probabilities. Locked forecasts land in `master.forecasts`, and leg probabilities in `leg_prob_sidecar.jsonl`.
5. **Picks and lists.** Candidate legs are logged to `master.pick_log` and frozen into `list_snapshots` at the T-6h, T-2h and T-60m pregame slots (`pregame_freeze.py`, tracked in `pregame_freeze_run`).
6. **Placement.** Combo tickets are placed through Kalshi RFQs. `scripts/place_combo.py` appends a placement row to `data/real_kalshi_combos.jsonl`, and receipts and leg files are written under `data/real_bets/`.
7. **Grading.** After games finish, `scripts/results_grading/append_leg_grades.py` appends `leg_grades` rows that reference the placement by `ref_id` / `order_id` / `ticker`. Pick-level grades go to `pick_log.result` and `pick_settlement`, and list grades to `list_grades`.
8. **Tracker.** `research/live_tracker/compute.py` reads the combo ledger, the receipts, Kalshi positions and ESPN box scores (read-only) and writes `research/live_tracker/latest.json`.

```mermaid
flowchart LR
  subgraph Sources
    OA[The Odds API]
    BK[Sportsbooks: Pinnacle, FanDuel, Bovada, Underdog, Dabble]
    KA[Kalshi]
    PM[Polymarket]
    ES[ESPN scoreboard, injuries, odds]
    DF[DailyFaceoff, X posts, weather]
  end
  subgraph Capture stores
    SN[(snapshots.db)]
    MS[(master.db)]
    PD[(pm.db)]
    OH[(odds_hist.db)]
    GL[(game_lines.db and gap_capture)]
    SM[(lineups, goalie_pretip, dabble_board, news_watch, x_news, offfeed)]
    PQ[(Parquet: odds_api_historical, cbb)]
  end
  FM[(research/feature_mart Parquet, sealed to 2026-12-26)]
  MD[Per-sport features and models + engine gates]
  PK[Picks, lists, pregame freezes]
  PL[Placement via Kalshi RFQ]
  LG[(real_kalshi_combos.jsonl + real_bets receipts)]
  GR[Grading: leg_grades, pick_settlement, list_grades]
  TR[live_tracker latest.json]

  OA --> OH
  OA --> PQ
  BK --> SN
  BK --> MS
  KA --> SN
  KA --> PD
  PM --> PD
  ES --> MS
  ES --> SN
  ES --> GL
  DF --> SM
  OH --> FM
  FM --> MD
  SN --> MD
  MS --> MD
  PD --> MD
  GL --> MD
  SM --> MD
  PQ --> MD
  MD --> PK
  PK --> MS
  PK --> PL
  PL --> LG
  LG --> GR
  MS --> GR
  GR --> LG
  LG --> TR
  GR --> TR
```

## 3. Entity relationship diagram

Crow's-foot notation. Solid relationships are declared keys or same-database joins on a shared key. Every relationship that crosses a database, and every join that relies on a naming convention rather than a constraint, is marked **inferred**. Primary keys are marked PK. Where a table has no declared primary key, the natural unique key is shown.

```mermaid
erDiagram
  EVENT ||--o{ QUOTE : "event_id (inferred)"
  EVENT ||--o{ FORECAST : "event_id (inferred)"
  EVENT ||--o{ PICK_LOG : "event_id (inferred)"
  EVENT ||--o{ PREGAME_FREEZE_RUN : "event_id (inferred)"
  EVENT ||--o{ NEWS_LOG : "team/player (inferred)"
  RECEIPT ||--o{ QUOTE : "receipt_id (inferred)"
  PICK_LOG ||--o| PICK_SETTLEMENT : "pick_id (inferred)"
  LIST_SNAPSHOT ||--o{ LIST_GRADES : "snapshot_id (inferred)"
  LIST_SNAPSHOT ||--o{ LIST_ROW_VOIDS : "snapshot_id (inferred)"
  DECISION ||--o{ PARLAY_LEG : "decision_id (inferred, tables empty)"

  EVENT_SNAPSHOT ||--o{ LINE_SNAPSHOT : "event_id (inferred)"
  EVENT_SNAPSHOT ||--o{ KALSHI_LADDER_SNAPSHOT : "event_id (inferred)"
  EVENT_SNAPSHOT ||--o{ LINEUP_SNAPSHOT : "event_id (inferred)"
  EVENT_SNAPSHOT ||--o{ GOALIE_SNAPSHOT : "event_id (inferred)"
  SNAPSHOT_RUN ||--o{ LINE_SNAPSHOT : "slot (inferred)"
  NEWS_EVENT ||--o{ NEWS_LAG : "news_event_id (inferred)"
  KALSHI_OFFER_CAPTURE ||--o{ KALSHI_OFFER_PAGE : "batch_id (inferred)"

  PM_MARKET ||--o{ PM_PRICE : "(venue, market_id)"
  PM_MARKET ||--o{ PM_TRADE : "(venue, market_id) (inferred)"
  PM_MARKET ||--o{ MAP_EVENT : "(venue, market_id)"
  PM_ALT_MARKET ||--o{ PM_ALT_PRICE : "ticker"

  OH_EVENT ||--o{ OH_PROP_LINE : "(sport, event_id)"
  OH_RUN ||--o{ OH_LEDGER : "run_id (inferred)"
  OH_EVENT ||--o{ FM_PROP_LINE : "derived Parquet (inferred)"

  GL_EVENT ||--o{ GL_LINE : "event_key"
  GL_EVENT ||--o| GL_RESULT : "event_key"
  GL_EVENT ||--o| GL_CONTEXT : "event_key"

  OBSERVATION ||--o| GRADE : "observation_id FK (declared)"

  DFO_LINE }o--o{ GOALIE_PRETIP : "team + slate_date (inferred)"
  X_POLL ||--o{ X_POST : "first_poll_id (inferred)"
  X_POST ||--o{ X_NEWS_EVENT : "post_id (inferred)"

  COMBO_PLACEMENT ||--o{ COMBO_LEG_GRADES : "ref_id / order_id / ticker (inferred)"
  COMBO_PLACEMENT ||--o| REAL_BETS_RECEIPT : "legs_file / order_id (inferred)"
  REAL_BETS_RECEIPT ||--|| REAL_BETS_LEGS : "ticket file pair (inferred)"
  COMBO_PLACEMENT }o--o{ KALSHI_LADDER_SNAPSHOT : "leg market_ticker (inferred)"
  COMBO_LEG_GRADES }o--o{ LEG_PROB_SIDECAR : "ticker + side (inferred)"
  COMBO_PLACEMENT ||--o{ TRACKER_ROW : "order_id / ticker (inferred)"

  EVENT ||--o{ LINE_SNAPSHOT : "ESPN event_id across DBs (inferred)"
  EVENT ||--o{ KALSHI_LADDER_SNAPSHOT : "ESPN event_id across DBs (inferred)"
  MAP_EVENT }o--|| EVENT : "our_event_key = ESPN event_id (inferred)"
  EVENT }o--o{ GL_EVENT : "teams + date, different key spaces (inferred)"
  EVENT }o--o{ OH_EVENT : "teams + commence time, different key spaces (inferred)"

  EVENT {
    TEXT event_id PK "ESPN id"
    TEXT league
    TEXT start_utc
    TEXT home
    TEXT away
    INT completed
    INT home_score
    INT away_score
  }
  QUOTE {
    INT id PK
    TEXT event_id
    TEXT league
    TEXT book
    TEXT market
    TEXT selection
    REAL line
    REAL price
    TEXT player
    TEXT fetched_at
    INT pregame
    INT receipt_id
  }
  RECEIPT {
    INT id PK
    TEXT source_url
    TEXT fetched_at
    TEXT sha256
  }
  FORECAST {
    INT id PK
    TEXT model
    TEXT league
    TEXT event_id
    TEXT player
    TEXT market
    REAL line
    REAL prob
    TEXT locked_at
    TEXT start_utc
    REAL actual
    INT y
    TEXT status
  }
  PICK_LOG {
    INT id PK
    TEXT pick_id
    TEXT leg_key
    TEXT ticket_key
    TEXT league
    TEXT event_id
    TEXT player
    TEXT market
    TEXT venue
    REAL model_prob
    REAL fair_prob
    TEXT shown_at
    TEXT result
    TEXT graded_at
    TEXT model_version
  }
  PICK_SETTLEMENT {
    TEXT pick_id PK
    TEXT payload
  }
  PREGAME_FREEZE_RUN {
    TEXT event_id PK
    TEXT slot PK
    TEXT run_at
    INT frozen
  }
  LIST_SNAPSHOT {
    INT id PK
    TEXT tag
    TEXT list_date
    INT version
    TEXT content_sha
    TEXT rows_json
  }
  LIST_GRADES {
    INT snapshot_id PK
    INT idx PK
    TEXT result
  }
  LIST_ROW_VOIDS {
    INT id PK
    INT snapshot_id
    TEXT row_key
    TEXT reason
  }
  NEWS_LOG {
    INT id PK
    TEXT league
    TEXT source
    TEXT player
    TEXT status
    TEXT first_seen
  }
  DECISION {
    INT id PK
    TEXT idem_key UK
    TEXT event_id
  }
  PARLAY_LEG {
    INT id PK
    INT decision_id
    TEXT event_id
  }
  EVENT_SNAPSHOT {
    INT id PK
    TEXT league
    TEXT event_id
    TEXT fetched_at
    TEXT payload_hash UK
  }
  LINE_SNAPSHOT {
    INT id PK
    TEXT source
    TEXT league
    TEXT event_id
    TEXT market
    TEXT player
    REAL line
    REAL price
    TEXT fetched_at
    TEXT slot
    TEXT payload_hash UK
  }
  KALSHI_LADDER_SNAPSHOT {
    INT id PK
    TEXT league
    TEXT event_id
    TEXT series
    TEXT ticker
    TEXT player
    REAL line
    REAL yes_ask
    REAL no_ask
    TEXT fetched_at
    TEXT payload_hash UK
  }
  LINEUP_SNAPSHOT {
    INT id PK
    TEXT event_id
    TEXT team
    TEXT player
    INT starter
  }
  GOALIE_SNAPSHOT {
    INT id PK
    TEXT event_id
    TEXT team
    TEXT goalie
    TEXT status
  }
  SNAPSHOT_RUN {
    INT id PK
    TEXT league
    TEXT event_id
    TEXT slot
    TEXT status
    INT rows_added
  }
  NEWS_EVENT {
    INT id PK
    TEXT sport
    TEXT event_id
    TEXT player
    TEXT old_status
    TEXT new_status
    TEXT first_seen_at
  }
  NEWS_LAG {
    INT id PK
    INT news_event_id
    TEXT book
    TEXT market
    TEXT as_of
    REAL seconds
    REAL prob_move
  }
  KALSHI_OFFER_CAPTURE {
    INT id PK
    TEXT batch_id
    TEXT phase
  }
  KALSHI_OFFER_PAGE {
    INT id PK
    TEXT batch_id
    INT page_index
  }
  PM_MARKET {
    TEXT venue PK
    TEXT market_id PK
    TEXT event_id
    TEXT sport
    TEXT kind
    TEXT game_start
    TEXT result
    TEXT season
  }
  PM_PRICE {
    TEXT venue PK
    TEXT market_id PK
    TEXT ts PK
    REAL yes_bid
    REAL yes_ask
    TEXT source PK
    TEXT interval PK
  }
  PM_TRADE {
    TEXT venue PK
    TEXT trade_id PK
    TEXT market_id
    TEXT ts
    REAL price
    REAL size
  }
  MAP_EVENT {
    TEXT venue PK
    TEXT market_id PK
    TEXT reference PK
    TEXT our_event_key
    TEXT method
    REAL confidence
  }
  PM_ALT_MARKET {
    TEXT ticker PK
    TEXT event_id
    TEXT player
    REAL line
  }
  PM_ALT_PRICE {
    TEXT ticker PK
    INT end_period_ts PK
    INT decision_minutes PK
  }
  OH_EVENT {
    TEXT sport PK
    TEXT event_id PK "Odds API id"
    TEXT commence_time
    TEXT home
    TEXT away
  }
  OH_PROP_LINE {
    TEXT event_id PK
    TEXT book PK
    TEXT market PK
    TEXT player PK
    TEXT snapshot_ts PK
    TEXT sport
    REAL line
    REAL over_price
    REAL under_price
  }
  OH_RUN {
    TEXT run_id PK
    TEXT sport
    TEXT run_set
  }
  OH_LEDGER {
    INT id PK
    TEXT run_id
    TEXT endpoint
    INT cost
  }
  FM_PROP_LINE {
    TEXT sport "Hive partition"
    TEXT event_id
    TEXT slate_date_et
    REAL over_fair_novig
    INT is_pregame
  }
  GL_EVENT {
    TEXT event_key PK "sport:date:away@home"
    TEXT sport
    INT season
    TEXT game_date
    TEXT source_event_id
  }
  GL_LINE {
    TEXT event_key
    TEXT book_or_source
    TEXT market
    INT is_open
    INT is_close
    TEXT closing_status
  }
  GL_RESULT {
    TEXT event_key PK
    INT home_score
    INT away_score
  }
  GL_CONTEXT {
    TEXT event_key PK
    TEXT features_json
  }
  OBSERVATION {
    INT id PK
    TEXT angle
    TEXT event_id
    TEXT captured_at
    REAL handicap
  }
  GRADE {
    INT observation_id PK, FK
    REAL margin
    TEXT selection_result
  }
  DFO_LINE {
    TEXT snapshot_day
    TEXT teamAbbreviation
    TEXT name
    TEXT positionIdentifier
    TEXT injuryStatus
  }
  GOALIE_PRETIP {
    INT id PK
    TEXT slate_date
    TEXT game_id
    REAL mins_to_tip
    TEXT home_goalie
    TEXT home_status
  }
  X_POLL {
    INT id PK
    TEXT polled_at
  }
  X_POST {
    TEXT post_id PK
    TEXT handle
    INT first_poll_id
  }
  X_NEWS_EVENT {
    INT id PK
    TEXT post_id
    TEXT player
    TEXT new_status
  }
  COMBO_PLACEMENT {
    TEXT id
    TEXT order_id
    TEXT ticker
    TEXT rfq_id
    TEXT quote_id
    REAL stake
    REAL max_payout
    TEXT placed_at
    TEXT legs_file
    LIST legs
  }
  COMBO_LEG_GRADES {
    TEXT row_type "leg_grades"
    TEXT ref_id
    TEXT corrects_ref_id
    TEXT ticker
    TEXT ticket_result
    INT n_hit
    INT n_miss
    LIST legs
  }
  REAL_BETS_RECEIPT {
    TEXT ticket_id
    TEXT order_id
    TEXT ticker
    REAL stake
    REAL payout
  }
  REAL_BETS_LEGS {
    TEXT ticker
    TEXT event_id
    TEXT sport
    REAL p
    TEXT side
  }
  LEG_PROB_SIDECAR {
    TEXT key
    TEXT ticker
    TEXT side
    REAL model_p
    REAL cal_p
    TEXT computed_at
    TEXT sport
  }
  TRACKER_ROW {
    TEXT order_id
    TEXT ticker
    INT won
    INT lost
    INT open
    TEXT status
  }
```

### Identifier spaces

Four event identifier schemes coexist, which is why cross-store joins are inferred rather than declared:

| Key | Format (sample) | Used by |
| :--- | :--- | :--- |
| ESPN event id | `401893029` | `master.events`, `quotes`, `forecasts`, `pick_log`, `snapshots.*` `event_id`, `pm.map_events.our_event_key`, `early_season_spreads.observations` |
| Odds API event id | 32-hex, e.g. `026ffb7b…` | `odds_hist.events`, `prop_lines`, `odds_api_historical` Parquet, feature mart |
| Game-line key | `nfl:1999-09-12:min@atl` | `game_lines.db` and both gap-capture databases |
| Kalshi ticker | `KXNBAASTPROT-26DEC28MINDEN-DENKDUNN8-8` | `kalshi_ladder_snapshot.ticker`, `pm_markets.market_id` (Kalshi venue), combo ledger `ticker` / leg `market_ticker`, `leg_prob_sidecar.ticker` |
| NHL goalie game id | `2026-12-29_TOR_ANA` | `nhl_goalie_pretip.sqlite3` |

Sport labels also differ: `league` is lowercase (`nba`) in `master.db` and `snapshots.db`, `sport` is uppercase (`NBA`) in `pm.db` and `game_lines.db`, and `odds_hist.db` uses Odds API keys (`basketball_nba`).

## 4. Per-database table summaries

### master.db (operational core)
| Table | Rows | Key | Role |
| :--- | ---: | :--- | :--- |
| `events` | 959 | `event_id` | Current schedule and scores from ESPN. By league: NBA 409, NHL 398, NFL 150, MLB 2. Starts run Oct 20, 2026 to Jan 5, 2027 |
| `quotes` | 20,078,730 | `id`; unique (event, book, market, selection, line, price, receipt, player) | Time series of book and venue prices. By league: NBA 9.95M, NHL 5.88M, NFL 4.25M, MLB 1.2K. `pregame` flag, `receipt_id` provenance |
| `receipts` | 164,755 | `id` | Fetch receipts (URL, time, SHA-256, bytes) for quotes |
| `forecasts` | 62,032 | unique (model, event, player, market, line) | Locked model probabilities per prop (`locked_at`, `start_utc`, `actual`, `y`). NBA 37,886; NHL 19,799; NFL 4,347 |
| `pick_log` | 453,831 | `id`; `pick_id` indexed | Every leg shown on a page or ticket, with model, fair and blended probabilities, edges, closing-line value fields, result. NBA 301,596; NHL 109,089; NFL 42,787; MLB 313 |
| `pick_settlement` | 447,372 | `pick_id` | Settlement payload per pick |
| `p0_ledger` | 450,721 | `id` | Decision log; every row has `kind = decision` |
| `list_snapshots` / `list_grades` / `list_row_voids` | 3,670 / 4,131 / 237 | (tag, list_date, version) | Versioned daily pick lists stored as JSON, their grades, and voided rows |
| `ticket_log` | 274 | `id` | Shown tickets with legs, joint probability, EV, result |
| `pregame_freeze_run` | 2,110 | (event_id, slot) | Which pregame freeze slots ran |
| `angles` | 682 | `id` | Tested betting angles with effect, CI, p-value, BH pass, holdout confirmation, verdict |
| `capper_picks` | 458 | `id` | Third-party capper picks and results |
| `news_log`, `sched_log`, `oa_log`, `meta` | 10,600 / 25,896 / 53 / 242 | | News items, scheduler log, Odds API usage log, key-value metadata |
| `direct_feed_*` | 6–238 | | Direct sportsbook feed state, cache and audit |
| `decisions`, `parlay_legs`, `tickets`, `dabble_lines` | 0 | | Legacy tables, currently empty |

### snapshots.db (append-only capture archive)
All capture tables carry `payload_hash TEXT NOT NULL UNIQUE` and `BEFORE UPDATE` / `BEFORE DELETE` triggers that raise "append only" (`recorder/storage.py`). Inserts use `INSERT OR IGNORE`, so identical payloads are stored once.

| Table | Rows | Role |
| :--- | ---: | :--- |
| `line_snapshot` | 906,790 | Sportsbook and venue lines over time. Sources: Kalshi 373,612; Bovada 267,603; Underdog 81,021; Dabble 76,020; Pinnacle 58,129; FanDuel 45,738; ESPN odds 4,667. Leagues: NBA 580,747; NFL 191,391; NHL 134,652 |
| `kalshi_ladder_snapshot` | 1,916,409 | Kalshi strike ladders with bid/ask and sizes. NBA 1,009,371; NFL 644,384; NHL 262,654 |
| `news_lag` | 698,179 | For each news event, how long each book took to move (`seconds`, `line_move`, `prob_move`) |
| `injury_snapshot` | 51,020 | Injury report states over time |
| `lineup_snapshot`, `goalie_snapshot`, `event_snapshot` | 12,415 / 170 / 402 | Lineups, NHL goalies, event metadata |
| `news_event` | 3,377 | Status changes. NFL 2,201; NBA 1,130; NHL 46 |
| `kalshi_offer_capture` / `kalshi_offer_page` | 15,030 / 7,483 | Raw Kalshi offer batches and pages |
| `raw_blob` | 15,863 | Raw HTTP bodies with SHA-256 |
| `snapshot_run` | 26,106 | One row per capture run (slot, status, rows added) |
| `kalshi_alt_*`, `http_backoff`, `news_host_request` | small | Caches and politeness state |

### pm.db (prediction markets)
`pm_markets` (venue, market_id) holds the catalog: Kalshi NBA 53,418, NFL 42,317, NHL 68,695; Polymarket NBA 17,628, NFL 135,928, NHL 9,552. `pm_prices` (1.40M, all Kalshi) is price history; `pm_trades` (5.36M) holds individual trades. `map_events` links (venue, market_id) to `our_event_key` (ESPN id) with a match `method` and `confidence`. `requests` and `completed` are fetch bookkeeping. The `pm_alt_*` tables are empty.

### odds_hist.db (historical props)
`events` PK (sport, event_id): NBA 3,632, NHL 2,633, NFL 1,010, covering Oct 2023 to Oct 2026. `prop_lines` PK (event_id, book, market, player, snapshot_ts): NBA 480,392; NFL 144,692; NHL 64,828. `runs` and `ledger` record pulls and API credit cost. Note that `prop_lines` declares `event_id` as part of its primary key but not a foreign key to `events`.

### game_lines.db and gap-capture databases
Shared schema: `game_events` (event_key PK, sport, season, date, teams), `game_lines` (open/close lines per book and market, with `closing_status` and `price_assumed`), `game_results`, `game_context`, `provenance`, `raw_manifest`. `data/game_lines.db`: NFL 28 seasons (1999–2026, 106,094 lines), NBA 2026 (230,901), NHL 2026 (244,281), CBB 2027 (528,872). The CBB capture database holds 1,659,178 CBB lines (Nov 28 to Dec 29, 2026). The gap-capture `game_lines.sqlite3` holds NBA 436,707, NHL 631,868, NFL 200,127 lines.

### Smaller stores
- `lineups.db`: `dfo_lines` (DailyFaceoff NHL lines by snapshot day, team, player, position, injury status) and `rw_proj_minutes` (NBA projected minutes).
- `nhl_goalie_pretip.sqlite3`: goalie names and status for both teams, with `mins_to_tip`.
- `dabble_board.db`: `board` rows per fetch, league, player, stat, line, over/under prices.
- `early_season_spreads.sqlite`: `observations` and `grades`, the only declared foreign key in the system.
- `edge_watch/news_watch.db`: `news` (NBA 2,781, NHL 1,300 status changes), `news_state`, `quote` (Kalshi quotes over time), `quote_state`, `poll`.
- `x_news.db`: `x_post`, `x_poll`, `x_news_event` (empty).
- `offfeed.db`: `games` (NBA 230, NCAAF 126, NFL 93), `wind_forecast`, `kalshi_ladder`, `paper` trades, `shadow_features`, `fc_pages`.
- `odds_api_historical/checkpoint.sqlite`: `events` (ncaab 6,172; nhl 3,416; nba 3,124; nfl 823; ncaaf 25) and `requests`.

### Ledgers
- `real_kalshi_combos.jsonl` is schemaless and has grown over time. Placement rows carry ticket identity (`id`, `order_id`, `ticker`, `rfq_id`, `quote_id`), stake, cost, fees, payout, target multiple, model and calibrated joint probabilities, and either embedded `legs` or a `legs_file`. `leg_grades` rows carry `row_type`, `ref_id`, `ticket_result`, hit/miss/void counts and per-leg `result`. Corrections are new rows with `is_correction` and `corrects_ref_id`, so history is never rewritten. Across all rows there are more than 300 distinct keys.
- `real_bets/` receipts mirror placement rows; `*_legs.json` files list each leg with ticker, event, sport, line, side, price and model probability `p`.
- `leg_prob_sidecar.jsonl` stores probability snapshots per ticker and side.
- `latest.json` is a derived view, regenerated by the tracker, not a source of truth.

## 5. Design notes

### SQLite and WAL
- `master.db`, `snapshots.db`, `pm.db` and `nhl_goalie_pretip.sqlite3` use WAL; the rest use the rollback journal (`delete`).
- `sqlite_support.py` centralizes connections. Writers get `journal_mode=WAL`, `synchronous=FULL`, `wal_autocheckpoint=1000` and a busy timeout. Readers use `mode=ro` with `query_only=ON` in autocommit, and its docstring warns that long reads can pin WAL pages.
- The WALs are large: `master.db-wal` was about 1.2 GB and `snapshots.db-wal` about 298 MB during this review. That suggests checkpoints are being held back by long-running readers.
- Lock files (`*.lock`) coordinate writer processes outside SQLite.
- No database has `sqlite_stat1`, so the query planner has no statistics. `PRAGMA foreign_keys` is off on every connection checked, which matters little because almost no foreign keys are declared.

### Sport separation
- Sports share tables and are separated by a `league` or `sport` column, not by separate databases. The exceptions are the CBB capture database, `data/cbb/` Parquet, and the Hive partitions `sport=…` in the feature mart and `odds_api_historical`.
- Models are per sport (`nba_*`, `nfl_*`, `nhl_*` in `forecasts.model`), and the standing rule is to keep each sport's data, features, backtests and models separate.
- Coverage is uneven. NFL game lines go back to 1999, NBA and NHL game lines cover only the current season in `game_lines.db`, props in `odds_hist.db` cover 2023–2026 for NBA/NFL/NHL, and CBB lives mostly in its own stores.

### Time, as-of handling and leakage guards
- Timestamps are ISO-8601 UTC strings (`fetched_at`, `captured_at`, `start_utc`, `snapshot_ts`). Research converts them to Eastern-time slate dates.
- Snapshot tables record both when data was fetched (`fetched_at`) and, where available, when the source updated it (`source_updated_at`, `report_time`). News tables keep `first_seen_at` and `prev_seen_at`, which supports as-of joins: a feature may only use rows observed before the decision time.
- `quotes.pregame` and the feature mart's `is_pregame` / `hours_before_commence` mark prices captured before tip.
- `forecasts.locked_at` records when a forecast was frozen; samples show locks seconds before `start_utc`.
- `engine/pregame.py` is a fail-closed gate: a row is pregame only if `start_utc` is timezone-aware and in the future and no live/final status is set.
- `pregame_freeze.py` freezes boards at T-6h, T-2h and T-60m and drops legs whose event has started.
- `engine/quote_freshness.py` rejects Kalshi asks older than five minutes for paper review.

### Holdout
- `build_feature_mart.py` filters every extract to Eastern slate date `<= 2026-12-26` and refuses a later cutoff (`CUTOFF_MAX`). The manifest records `cutoff_slate_date_et`.
- The architecture overview describes the sealed holdout as Dec 28, 2026 to Feb 25, 2027. The operational databases keep collecting live data, so the seal is enforced in the research ETL, not by the storage layer.

### Append-only ledgers
- JSONL ledgers are appended one line at a time. Corrections are appended as new rows that point back to the original (`corrects_ref_id`, `supersedes`), and readers skip malformed trailing lines.
- `place_combo.py` refuses to append a row without a ticker and refuses to write the real ledger under pytest.
- `snapshots.db` applies the same idea inside SQLite with immutability triggers and content-hash deduplication.

### Weaknesses and suggested improvements
1. **No referential integrity.** Only one foreign key is declared, and `foreign_keys` is off. Add declared foreign keys where tables share a database, or at least document and test the logical joins.
2. **Four event-id schemes.** ESPN ids, Odds API ids, game-line keys and Kalshi tickers are bridged only by ad hoc matching (`map_events`). A single `event_xref` table mapping every scheme to one canonical event id, with sport, teams and start time, would make cross-store joins explicit and auditable.
3. **Inconsistent sport labels.** `league` vs `sport`, lowercase vs uppercase vs Odds API keys. Normalize through a sport dimension table or a view.
4. **Duplicated stores.** `game_lines.db` and the two gap-capture databases share one schema and overlap. `supplemental.sqlite3` repeats the snapshots schema. Consolidate or clearly designate the source of truth for each.
5. **Ledger schema drift.** Combo ledger rows have more than 300 distinct keys and three row families. Add a `schema_version`, validate rows on append, or load the ledger into typed tables for analysis.
6. **Large WALs and 20M-row quote table.** Checkpoint starvation inflates WAL files. Consider a read replica or periodic backup copies for research scans, partitioning `quotes` by date, and running `ANALYZE` so the planner has statistics.
7. **Sport separation is by convention.** Shared tables rely on every query filtering by sport. Per-sport views, or a check in research loaders that asserts a single sport, would make mixing harder.
8. **Holdout enforced only in one ETL.** Other research paths can read operational stores that include holdout dates. A central as-of/holdout filter used by every loader would close that gap.
9. **Relocated files.** The gap-capture databases are symlinks into `/var/tmp`, which may not survive a box replacement or be included in backups and the GitHub mirror.
10. **Empty legacy tables** (`decisions`, `parlay_legs`, `tickets`, `dabble_lines`, `pm_alt_*`, `x_news_event`) add noise; mark them deprecated.

## 6. Method and limits
- Read-only access throughout; no database, WAL or SHM file was written. `game_model.py` and `picks.py` were not opened.
- Row counts are exact `COUNT(*)` values at read time.
- Relationships marked inferred were deduced from column names and sampled key formats, not from constraints.
- The architecture overview names `data/combo_ledger.jsonl` as the operational ledger; that file does not exist. The live ledger is `data/real_kalshi_combos.jsonl`.
