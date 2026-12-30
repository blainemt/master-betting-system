# Clean betting database

`betting_clean.db` is a normalized SQLite copy of the betting system. It is rebuilt from scratch once a day and nothing in the live system reads or writes it. Schema version 1.

- Location on the research box: `/var/tmp/clean_db/betting_clean.db` (symlinked from `research/clean_db/betting_clean.db`).
- Builder: `build_clean_db.py`. Sources are opened with `file:...?mode=ro`, `uri=True` and `PRAGMA query_only=ON`.
- Latest quality findings: the `data_quality` table and `DATA_QUALITY.md`.
- Original stores: see `DATA_MODEL.md` at the repo root.

## Entity relationship diagram

Only the main columns are drawn. Every fact table also has a foreign key to `sports`; those links are left off to keep the diagram readable. The full DDL is at the end.

```mermaid
erDiagram
  sports ||--o{ sport_aliases : names
  sports ||--o{ teams : has
  sports ||--o{ players : has
  sports ||--o{ events : has
  sports ||--o{ markets : has
  sports ||--o{ bets : classifies
  teams ||--o{ team_aliases : aliases
  teams ||--o{ events : plays
  events ||--o{ event_xref : mapped_from
  events ||--o| results : ends_in
  teams |o--o{ results : wins
  markets ||--o{ kalshi_series : traded_as
  events ||--o{ odds_quotes : priced
  markets ||--o{ odds_quotes : prices
  players |o--o{ odds_quotes : prop
  events |o--o{ model_predictions : forecast
  markets |o--o{ model_predictions : forecasts
  players |o--o{ model_predictions : about
  bets ||--|{ bet_legs : contains
  bets ||--o{ bet_legs : contains
  markets |o--o{ bet_legs : on
  players |o--o{ bet_legs : on
  sports {
    string sport PK
    string name
    string family
    int is_research_sport
  }
  sport_aliases {
    string alias PK
    string sport FK
  }
  teams {
    string team_id PK
    string sport FK
    string abbr
    string name
    string espn_team_id
  }
  team_aliases {
    string sport PK
    string alias_key PK
    string team_id FK
  }
  players {
    string player_id PK
    string sport FK
    string name
  }
  events {
    string event_id PK
    string sport FK
    date event_date
    int season
    datetime start_utc
    string away_team_id FK
    string home_team_id FK
    string matchup
    int completed
    int in_holdout
  }
  event_xref {
    string scheme PK
    string sport PK
    string source_id PK
    string event_id FK
    string match_method
    float confidence
  }
  markets {
    string market_id PK
    string sport FK
    string market
    string category
    int is_protected
  }
  kalshi_series {
    string series PK
    string sport FK
    string market_id FK
  }
  results {
    string event_id PK
    string sport FK
    float away_score
    float home_score
    string winner
    string winner_team_id FK
    float total_points
  }
  odds_quotes {
    int quote_id PK
    string sport FK
    string event_id FK
    string market_id FK
    string player_id FK
    string book
    string selection
    float line
    float price_american
    float implied_prob
    string phase
  }
  model_predictions {
    int prediction_id PK
    string sport FK
    string event_id FK
    string market_id FK
    string player_id FK
    string selection
    float line
    string model
    float model_p
    float market_p
    int outcome
  }
  bets {
    string bet_id PK
    string sport FK
    string venue
    date slate_date
    string result
    float stake_usd
    float payout_usd
    float pnl_usd
    float fill_multiple
    float fair_multiple
    float fill_vs_fair
    float model_p
    float cal_p
  }
  bet_legs {
    string bet_id PK
    int leg_no PK
    string sport FK
    string event_id FK
    string market_id FK
    string player_id FK
    string side
    float line
    float ask
    float model_p
    string result
  }
```

## Conventions

| Topic | Rule |
|---|---|
| `sport` | Every data table carries one of `nba nfl nhl mlb cbb cwbb cfb wnba`. `multi` is used only on `bets` for a ticket spanning sports. `unknown` marks a label that could not be resolved. Raw labels are in `sport_aliases`. |
| Sport isolation | Use the per-sport views `<sport>_<table>`, such as `nba_odds_quotes`. Team links are composite foreign keys on (sport, team_id). A link across sports, or any foreign-key orphan, aborts the build. |
| `event_id` | `sport:YYYY-MM-DD:away@home`, for example `nfl:1999-09-12:min@atl`. A `:2` suffix separates a same-day rematch. |
| `event_date` | US Eastern calendar date of the start. |
| `season` | Ending year for NBA, CBB and CWBB. Starting year for NFL, NHL and CFB. |
| Timestamps | Columns ending `_utc` are UTC. Columns ending `_pt` are Pacific. |
| Money | US dollars. Stake includes fees and P&L is after fees. |
| `in_holdout` | 1 for games on or after 2026-12-27. These rows are kept for reporting. Research should filter `in_holdout = 0` or use `<sport>_research_predictions`. |
| Surrogate keys | `quote_id` and `prediction_id` are stable only within one build. Use `event_id` or `bet_id` across builds. |

## Tables

| Table | Grain | Main sources |
|---|---|---|
| `sports`, `sport_aliases` | one sport; one raw label | fixed list plus labels seen |
| `teams`, `team_aliases` | one team per sport | built-in pro rosters, `master.db`, `data/cbb` |
| `players` | one player per sport, keyed by normalized name | forecasts, props, ledgers |
| `events` | one game | `master.db`, `snapshots.db`, `data/cbb/*.parquet`, game-line DBs, `offfeed.db`, Odds API stores |
| `event_xref` | one outside ID | the same, plus `pm.db` map and ledger hints for Kalshi |
| `markets`, `kalshi_series` | one market per sport; one Kalshi series | odds and Kalshi tickers |
| `results` | final score of one game | `master.db`, `data/cbb`, game-line DBs |
| `odds_quotes` | one side of one quote | see below |
| `model_predictions` | one forecast | `master.db` forecasts, `leg_prob_sidecar.jsonl` |
| `bets` | one real ticket | `real_kalshi_combos.jsonl`, `real_bets/`, Dabble ledgers |
| `bet_legs` | one leg of one ticket | the same |
| `unmapped_ids` | one outside ID with no canonical match | build |
| `data_quality` | one check per sport | build |
| `build_info` | build time and per-source status | build |

### Event crosswalk (`event_xref`)

Schemes: `espn` (401893029), `oddsapi` (32 hex characters), `gameline` (`nfl:1999-09-12:min@atl`), `nflverse` (`2026_01_NE_SEA`) and `kalshi` (the game code shared by every market on that game, such as `26DEC28MINDEN`, which is the second part of a ticker).

IDs are matched in this order: an ID already shared between sources, then the same two teams on the same date, then one day either side (`confidence` 0.8). For pro leagues a second Odds API or game-line ID on the same pair and date is folded in. Kalshi codes use a known link when a source supplies one, otherwise the team codes in the ticker. If those disagree, a same-day code match wins for pro leagues or when the linked game is on another date; otherwise the code stays unmapped. `v_events` shows all IDs side by side.

### `odds_quotes`

The raw history is collapsed so this stays browsable.

- `game_lines`, `gap_capture*`: one observation per event, book, market and phase. Earliest `open`, latest otherwise. Keys whose home and away teams are swapped against the canonical game are skipped because their orientation is unreliable.
- `cbb.closing_lines`: CBB lines by phase.
- `odds_hist`: the last pregame prop snapshot per event, book, market and player.
- `odds_api_historical`: closing moneylines, spreads and totals for Pinnacle, DraftKings, FanDuel, BetMGM and williamhill_us. The cache in `cache/` fills incrementally, newest first.
- `master.quotes`: the latest pregame quote from the newest 600,000 rows only (phase `latest_pregame`). The full 20M-row tick history stays in `master.db`.

`selection` is home, away, over or under. A spread `line` belongs to that selection, so -3.5 means that team is favored by 3.5. `implied_prob` still includes vig. The same game can appear from more than one `source_store`; filter to one before counting.

### `model_predictions`

Rows from `master.forecasts` are locked forecasts that the outcome goes over the line (`outcome` 1 means it did, `market_p` is the no-vig market probability). Rows from `leg_prob_sidecar` are the latest pre-tip probability per Kalshi ticker and side, cover only Dec 3-14 2026, when that log was written, and have no outcome.

### `bets` and `bet_legs`

- A Kalshi `bet_id` is the ticket ticker. All ledger and receipt rows for it are merged; `ledger_rows` says how many ledger rows there were. Unfilled resting orders are left out.
- A cash-out overrides the later settlement and is recorded as `cashed_out`.
- `fill_multiple` is max payout divided by all-in stake. `fair_multiple` comes from the logged posted multiple, else the joint ask, else the product of leg asks (`fair_basis`). `fill_vs_fair` is fill divided by fair, so 1.0 is a full-price fill.
- `bets.model_p` and `cal_p` are ticket-level joint probabilities, only where one was logged.
- Sum money only where `count_in_pnl = 1`. Open tickets and Dabble slips without a dollar result are 0. Dabble slips from the delivered cohort with no confirmation have `placed_status = 'delivered_assumed_placed'`.
- Dollars from a `multi` ticket are not split across sports. Its legs keep their own sport.
- For Kalshi legs, `label` describes the YES outcome and `side` says which side was taken. `line` is the .5 threshold (10+ points is 9.5, a spread leg is "wins by over" that number), and moneylines have none. `model_p_field` names the ledger field the probability came from. `result` is hit, miss, void, open or unknown.

## Views

| View | Use |
|---|---|
| `v_daily_pnl` | dollars per day and sport |
| `v_pnl_by_sport` | all-time dollars per sport and venue |
| `v_bets_with_legs` | legs joined to their ticket |
| `v_leg_hit_rate` | hit rate by sport, market, side and probability band, counting a repeated contract once |
| `v_events`, `v_event_coverage` | games with scores and every outside ID; counts per sport |
| `<sport>_<table>` | single-sport slice of each main table |
| `<sport>_research_predictions` | single-sport predictions before the holdout |

## Examples

```sql
-- From a Kalshi ticker to the canonical game and its final score
SELECT e.event_id, r.away_score, r.home_score
FROM event_xref x JOIN events e USING (event_id) LEFT JOIN results r USING (event_id)
WHERE x.scheme = 'kalshi' AND x.sport = 'nba' AND x.source_id = '26DEC28MINDEN';

-- NBA closing totals
SELECT event_date, event_id, book, line, price_american
FROM nba_odds_quotes WHERE market_id = 'nba:total' AND selection = 'over' AND phase = 'close';
```

## Known gaps

- Most NBA and NHL games before the `master.db` window have no final score here, because they are known only from Odds API sources.
- CFB, CWBB and MLB history is thin, so many older college football legs have no `event_id`. The legs themselves are kept.
- Players are matched on name within a sport, so two players who share a name in one sport would merge.

## Full DDL

```sql
CREATE TABLE sports(sport TEXT PRIMARY KEY, name TEXT NOT NULL, family TEXT NOT NULL, is_research_sport INTEGER NOT NULL);
CREATE TABLE sport_aliases(alias TEXT PRIMARY KEY, sport TEXT NOT NULL REFERENCES sports(sport));
CREATE TABLE teams(team_id TEXT PRIMARY KEY, sport TEXT NOT NULL REFERENCES sports(sport), abbr TEXT, name TEXT NOT NULL, espn_team_id TEXT,
  UNIQUE(sport, team_id));
CREATE TABLE team_aliases(sport TEXT NOT NULL, alias_key TEXT NOT NULL, team_id TEXT NOT NULL, PRIMARY KEY(sport, alias_key),
  FOREIGN KEY(sport, team_id) REFERENCES teams(sport, team_id));
CREATE TABLE players(player_id TEXT PRIMARY KEY, sport TEXT NOT NULL REFERENCES sports(sport), name TEXT NOT NULL);
CREATE TABLE events(event_id TEXT PRIMARY KEY, sport TEXT NOT NULL REFERENCES sports(sport), event_date TEXT NOT NULL, season INTEGER NOT NULL,
  start_utc TEXT, away_team_id TEXT NOT NULL, home_team_id TEXT NOT NULL, matchup TEXT NOT NULL, completed INTEGER NOT NULL,
  in_holdout INTEGER NOT NULL, anchor_source TEXT NOT NULL,
  FOREIGN KEY(sport, away_team_id) REFERENCES teams(sport, team_id), FOREIGN KEY(sport, home_team_id) REFERENCES teams(sport, team_id));
CREATE TABLE event_xref(scheme TEXT NOT NULL CHECK(scheme IN ('espn','oddsapi','gameline','nflverse','kalshi','other')),
  source_id TEXT NOT NULL, sport TEXT NOT NULL REFERENCES sports(sport), event_id TEXT NOT NULL REFERENCES events(event_id),
  match_method TEXT NOT NULL, confidence REAL NOT NULL, source_store TEXT NOT NULL, PRIMARY KEY(scheme, sport, source_id));
CREATE TABLE markets(market_id TEXT PRIMARY KEY, sport TEXT NOT NULL REFERENCES sports(sport), market TEXT NOT NULL,
  category TEXT NOT NULL, is_protected INTEGER NOT NULL);
CREATE TABLE kalshi_series(series TEXT PRIMARY KEY, sport TEXT NOT NULL REFERENCES sports(sport),
  market_id TEXT NOT NULL REFERENCES markets(market_id), is_protected INTEGER NOT NULL);
CREATE TABLE results(event_id TEXT PRIMARY KEY REFERENCES events(event_id), sport TEXT NOT NULL REFERENCES sports(sport),
  event_date TEXT NOT NULL, away_score REAL NOT NULL, home_score REAL NOT NULL, winner TEXT NOT NULL CHECK(winner IN ('home','away','tie')),
  winner_team_id TEXT REFERENCES teams(team_id), total_points REAL NOT NULL, home_h1 REAL, away_h1 REAL, overtime INTEGER,
  in_holdout INTEGER NOT NULL, source_store TEXT NOT NULL);
CREATE TABLE odds_quotes(quote_id INTEGER PRIMARY KEY, sport TEXT NOT NULL REFERENCES sports(sport),
  event_id TEXT NOT NULL REFERENCES events(event_id), event_date TEXT NOT NULL, market_id TEXT NOT NULL REFERENCES markets(market_id),
  player_id TEXT REFERENCES players(player_id), book TEXT, selection TEXT NOT NULL, line REAL, price_american REAL,
  implied_prob REAL, phase TEXT NOT NULL, quoted_at_utc TEXT, price_assumed INTEGER, source_store TEXT NOT NULL);
CREATE TABLE model_predictions(prediction_id INTEGER PRIMARY KEY, sport TEXT NOT NULL REFERENCES sports(sport),
  event_id TEXT REFERENCES events(event_id), source_event_id TEXT, event_date TEXT, market_id TEXT REFERENCES markets(market_id),
  player_id TEXT REFERENCES players(player_id), player_name TEXT, market TEXT, selection TEXT NOT NULL, line REAL, model TEXT,
  model_p REAL CHECK(model_p IS NULL OR (model_p>=0 AND model_p<=1)), cal_p REAL, market_p REAL, projected_mean REAL,
  kalshi_ticker TEXT, predicted_at_utc TEXT, status TEXT, actual REAL, outcome INTEGER, in_holdout INTEGER NOT NULL,
  source_store TEXT NOT NULL, source_row TEXT);
CREATE TABLE bets(bet_id TEXT PRIMARY KEY, sport TEXT NOT NULL REFERENCES sports(sport), sport_mix TEXT,
  venue TEXT NOT NULL CHECK(venue IN ('kalshi','dabble')), bet_type TEXT NOT NULL, tag TEXT, slate_date TEXT,
  placed_at_pt TEXT, settled_at_pt TEXT,
  result TEXT NOT NULL CHECK(result IN ('won','lost','void','push','cashed_out','settled','open','unknown')),
  stake_usd REAL, fee_usd REAL, max_payout_usd REAL, payout_usd REAL, pnl_usd REAL, target_multiple REAL, fill_multiple REAL,
  fair_multiple REAL, fill_vs_fair REAL, fair_basis TEXT, fill_vs_fair_logged REAL, model_p REAL, cal_p REAL,
  n_legs INTEGER, n_hit INTEGER, n_miss INTEGER, n_void INTEGER, n_open INTEGER, placed_status TEXT NOT NULL,
  count_in_pnl INTEGER NOT NULL, prebet_verdict TEXT, order_id TEXT, n_orders INTEGER, source TEXT, legs_source TEXT, ledger_rows INTEGER);
CREATE TABLE bet_legs(bet_id TEXT NOT NULL REFERENCES bets(bet_id), leg_no INTEGER NOT NULL, sport TEXT NOT NULL REFERENCES sports(sport),
  event_id TEXT REFERENCES events(event_id), market_id TEXT REFERENCES markets(market_id), player_id TEXT REFERENCES players(player_id),
  game_date TEXT, game TEXT, label TEXT, player_name TEXT, market TEXT, side TEXT, line REAL, is_protected INTEGER,
  ask REAL, model_p REAL, model_p_field TEXT, cal_p REAL, model_source TEXT,
  result TEXT NOT NULL CHECK(result IN ('hit','miss','void','open','unknown')), actual TEXT, kalshi_ticker TEXT,
  PRIMARY KEY(bet_id, leg_no));
CREATE TABLE unmapped_ids(context TEXT NOT NULL, sport TEXT NOT NULL, scheme TEXT NOT NULL, source_id TEXT NOT NULL, n_rows INTEGER NOT NULL,
  PRIMARY KEY(context, sport, scheme, source_id));
CREATE TABLE data_quality(check_name TEXT NOT NULL, sport TEXT NOT NULL, severity TEXT NOT NULL, n INTEGER, total INTEGER, pct REAL, detail TEXT);
CREATE TABLE build_info(key TEXT PRIMARY KEY, value TEXT);

CREATE INDEX ix_events_sport_date ON events(sport, event_date);
CREATE INDEX ix_events_date ON events(event_date);
CREATE INDEX ix_xref_event ON event_xref(event_id);
CREATE INDEX ix_results_sport_date ON results(sport, event_date);
CREATE INDEX ix_players_name ON players(sport, name);
CREATE INDEX ix_odds_event ON odds_quotes(event_id, market_id);
CREATE INDEX ix_odds_sport_date ON odds_quotes(sport, event_date);
CREATE INDEX ix_odds_player ON odds_quotes(player_id) WHERE player_id IS NOT NULL;
CREATE INDEX ix_pred_event ON model_predictions(event_id);
CREATE INDEX ix_pred_sport_date ON model_predictions(sport, event_date);
CREATE INDEX ix_pred_player ON model_predictions(player_id) WHERE player_id IS NOT NULL;
CREATE INDEX ix_pred_ticker ON model_predictions(kalshi_ticker) WHERE kalshi_ticker IS NOT NULL;
CREATE INDEX ix_bets_date ON bets(slate_date);
CREATE INDEX ix_bets_sport ON bets(sport, slate_date);
CREATE INDEX ix_legs_sport ON bet_legs(sport, game_date);
CREATE INDEX ix_legs_event ON bet_legs(event_id);
CREATE INDEX ix_legs_ticker ON bet_legs(kalshi_ticker);
CREATE INDEX ix_legs_player ON bet_legs(player_id);
```
