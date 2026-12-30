# Lakehouse v2 Data Architecture, Multi-Season Ingest & Complete Link Review (Dec 30, 2026)

> **Scope & Guardrails:** Selected sports strictly separate (**NBA, NCAAB men's, NFL, NHL, NCAAF, MLB**). Holdout window (**2026-12-28 to 2027-02-25**) tagged `is_holdout=1` everywhere and never opened for training. Zero edits to `master.db`, `pm.db`, `snapshots.db`, `:8787`, `game_model.py`, or `picks.py`. Total spent: **$0** (full $250 budget preserved; targeted spend recommendations below).

---

## 1. Production Lakehouse v2 Architecture (Built & Verified)

**Chosen Architecture: Local 3-Tier Medallion Lakehouse (Bronze → Silver → Gold) on Hive-Partitioned ZSTD Parquet + DuckDB 2.0 + Polars 2.2.**
- **Why this beats hosted alternatives (MotherDuck, Postgres/Timescale, Snowflake, Featureform):** Zero monthly cost, sub-second analytical queries across 45M+ rows on local NVMe, zero daemon overhead for DB servers, strict physical sport separation (`sport=<s>/`), and direct Arrow zero-copy handoff to LightGBM/XGBoost/CatBoost/Polars.

### Architecture Layers Built in `data/lake/` & `data/lake/lake.duckdb`
1. **Bronze Layer (`data/lake/sport=<s>/table=<t>/season=<y>/part.parquet`):** Immutable raw multi-season source partitions with `ingested_at`, `source_id`, and `is_holdout` tags.
2. **Silver Canonical Layer (`data/lake/layer=silver/sport=<s>/table=<t>/part.parquet`):** Deduplicated, schema-standardized per-sport canonical game & closing-line tables (`silver_<sport>_team_games`, `silver_nba_closing_lines`) with unified keys (`sport, season, game_id, game_date, team_id/team_abbr, is_home, is_holdout`).
3. **Gold Fast PIT Feature Layer (`data/lake/layer=gold/sport=<s>/table=<t>/part.parquet`):** Pre-computed model-ready rolling features across all 6 sports, built with **strict Point-in-Time (PIT) zero-lookahead** (`ROWS BETWEEN N PRECEDING AND 1 PRECEDING` ordered by `game_date, game_id`):
   - `gold_nba_team_features` (2003–2027): L5/L10/L20 OffRtg, DefRtg, Pace, eFG%, 3PA rate, TOV%, ORB%, FTr, PIP, rest days, B2B.
   - `gold_ncaab_team_features` (2003–2027): L5/L10 KenPom Four Factors, Tempo, **Dec–Jan seasonality regime buckets** (`nov_baseline`, `dec1_7_under_cliff`, `dec8_14_over_surge`, `jan1_7_fav_act1`, `jan8_14_over_act2`, `jan15_31_under_act3`) & `tempo_decay_vs_season`.
   - `gold_nfl_team_features` (1999–2026): L4/L8 Pass EPA, Rush EPA, CPOE, scoring margin, rest days, closing spread/total/ML.
   - `gold_nhl_team_features` (2008–2026): L5/L10/L20 MoneyPuck xGoalsFor/Against, xG% (all & 5v5), Corsi%, Fenwick%, High-Danger shots, rest days, B2B.
   - `gold_ncaaf_team_features` (2001–2026): L4/L8 margin, win%, rest days, neutral/conference flags.
   - `gold_mlb_team_features` (2000–2025): L5/L15/L30 runs for/against, run diff, win%, rest days.
   - `gold_nba_shot_science_defenses` (2024–2027, ParlayScience-style): Rim, Non-RA Paint, Mid-Range, Corner 3, and Above-the-Break 3 opponent FG% & torch rankings.
   - `gold_nba_prop_trends` (2027, JaredRBlock-style + Dec 29 minutes gate): L5/L10 hit rates, streaks, and `minutes_role_tier` (`SOLID_ROTATION` / `BENCH_RISK` / `MINUTES_RISK`).
4. **Lineage Catalog (`data/lake/lineage.json` + DuckDB `meta_lineage`):** Tracks every view's layer, sport, upstream dependencies, row count, season range, schema hash, SHA-256 checksum, PIT enforcement flag, and build time.
5. **Data Quality & Freshness Gate (`research/data_arch/dq_and_freshness.py`):** Verifies row counts, 0 duplicate keys, **0 PIT lookahead leaks** (asserts `games_played_prior = 0 => rolling_feature IS NULL`), **0 holdout tag leaks**, and freshness SLAs. Writes alerts to `research/data_arch/alerts/dq_alerts.jsonl` and `dq_status.md`.
6. **Automated 24/7 Free Refresh Loop (`research/data_arch/lake_refresh_daemon.py`):** Runs every 6 hours with zero Grok usage: refreshes Bronze → rebuilds Silver/Gold/Lineage → runs DQ checks → updates Shot Science/Prop Trends report & X monitor digest → writes heartbeat to `research/data_arch/alerts/refresh_heartbeat.json`.

### Before vs. After Lake Coverage (Selected Sports Only)

| Sport | Before (Bronze Only) | After (Bronze + Silver + Gold PIT) | New Seasons / Tables Added Today |
|---|---|---|---|
| **NBA** | Schedule (2003–27, 32,260), Player Box (2003–27, 830,442), Shots (2014–27, 23,038), OddsAPI (2024–26, 7.96M) | **+62,840** `team_box` (25 seasons, 2003–27), **+37,229** `closing_lines_espn` (2023–24, 2014–22 backfilling), **+62,840** Silver games, **+62,840** Gold PIT features, **+120** Shot Science, **+459** Prop Trends | 25 seasons team box + ESPN multi-book closing lines + Silver/Gold PIT + Shot Science + Prop Trends |
| **NCAAB** | Schedule (2003–27, 143,067), Player Box (2005–27, 3.76M), Local Closes (2024–27, 19,253), OddsAPI (2024–26, 9.51M) | **+256,398** `team_box` (25 seasons, 2003–27), **+256,398** Silver games, **+256,398** Gold PIT features w/ Four Factors & Dec–Jan seasonality regimes (+ ESPN 2014–23 closing backfill running) | 25 seasons full team box + KenPom Four Factors + verified Dec–Jan tempo-decay regimes |
| **NFL** | Games w/ closes (1999–26, 7,548), Player Box (2002–26, 538,625), OddsAPI (2024–26, 3.86M) | **+134,470** `player_stats_epa` (26 seasons, 1999–24), **+15,027** `team_stats_week` (28 seasons, 1999–26), **+15,032** Silver games, **+15,032** Gold PIT features w/ Pass/Rush EPA & CPOE | 26–28 seasons nflverse EPA/CPOE player & team stats + Silver/Gold PIT |
| **NHL** | Schedule (2011–27, 21,934), Player Box (2011–27, 848,499), MoneyPuck season (2008–26, 2,930), OddsAPI (2024–26, 6.34M) | **+95,388** `moneypuck_games` (19 seasons, 2008–26 game-by-game all+5v5), **+47,694** Silver games, **+47,694** Gold PIT features w/ xG, Corsi, Fenwick, HD shots | 19 seasons game-by-game MoneyPuck xG/Corsi/Fenwick + Silver/Gold PIT |
| **NCAAF** | Schedule (2001–26, 49,238), OddsAPI (2024–26, 11.16M) | **+97,950** Silver team-games (26 seasons, 2001–26), **+97,950** Gold PIT features (+ ESPN 2023–24 closing lines backfill running) | 26 seasons Silver/Gold PIT features + ESPN closing lines backfiller |
| **MLB** | Schedule (2000–26, 76,558), Retrosheet (2000–25, 61,634) | **+123,268** Silver team-games (26 seasons, 2000–25), **+123,268** Gold PIT features | 26 seasons Silver/Gold PIT features from Retrosheet |

---

## 2. Multi-Season Data Sources & Spend Analysis ($250 Budget)

| Source | Coverage | Cost | Verdict |
|---|---|---|---|
| **SportsDataverse Parquet** (NBA/NCAAB team & player box) | 2003–2027 (25 seasons) | **$0** | **INGESTED** |
| **nflverse Parquet** (games w/ closes, player EPA, team EPA) | 1999–2026 (28 seasons) | **$0** | **INGESTED** |
| **MoneyPuck Game-by-Game CSV** (NHL xG, Corsi, Fenwick, HD) | 2008–2026 (19 seasons) | **$0** | **INGESTED** |
| **Retrosheet Gamelogs** (MLB full box scores) | 2000–2025 (26 seasons) | **$0** | **INGESTED** |
| **ESPN Core Odds API** (NBA, NCAAB, NCAAF historical closing lines) | 2014–2026 (13 seasons) | **$0** | **INGESTING (NBA 2023–24 done; 2014–22 & NCAAB/NCAAF running)** |
| **The Odds API (already paid, ~3.81M credits left)** | 2020–2026 multi-book snapshots + props | **$0 incremental** | **RUNNING** |
| **KenPom / BartTorvik** (NCAAB efficiency & tempo) | 2008–2027 (BartTorvik free CSV/JSON; KenPom $25/yr) | **$0–$25/yr** | **RECOMMENDED ($0 BartTorvik first, $25/yr KenPom if needed)** |
| **CFBD (CollegeFootballData.com)** (NCAAF EPA/SP+/lines) | 2001–2026 | **$0 free tier / $10–$25/mo Patreon** | **RECOMMENDED ($0 free API key first)** |
| **odds-api.io** (500+ books, REST + WebSocket) | Solo $65/mo (2 books) to Pro $299/mo (15 books); WebSocket 2x ($130–$598/mo) | **$65–$598/mo** | **SKIP NOW** — We already have The Odds API + Kalshi live feed + ESPN free closes. Revisit only after scaling stakes. |
| **Vercel Token Pass** ($30/mo for $150/mo credits: DeepSeek V4.1, GLM 5.3, Kimi K3.1) | AI coding/research compute | **$30/mo** | **LATER** — Strong 5x value if prepaid Claude/Freebuff/DAEX credits ever run dry, but not needed while current compute lanes are funded. |
| **Carbon Arc** (sports-events MCP/API) | Enterprise pricing, schedules only (10 yrs) | **Paid / gated** | **SKIP** — We already have 20–28 seasons of schedules free in `data/lake`. |

---

## 3. Complete Verdict Table for All 56 Links

### A. Sports Betting, Odds, Simulators & Data Tools

| Link | Verdict | One-Line Why |
|---|---|---|
| `baselinehoops.ai/Baseline_AI_Dec_Jan_Seasonality_Playbook.pdf` & `/research` | **USE (IMPLEMENTED)** | Actionable NCAAB Dec–Jan weekly tempo-decay & O/U regime playbook; verified empirically on 36,957 pre-holdout games (tempo drops -3.72 poss Nov→Mar) and wired into `gold_ncaab_team_features`. |
| `x.com/ParlayScience/status/2137912309330641215` | **USE (IMPLEMENTED)** | "NBA Shot Science" (5 defenses getting torched by zone + attackers); built directly from our 2014–2027 NBA shot-location tables into `gold_nba_shot_science_defenses` & daily report. |
| `x.com/jaredrblock/status/2138008578300518787` | **USE (IMPLEMENTED)** | Daily NBA player prop hit/miss streaks + injury context; built automated minutes-gated streak tracker in `gold_nba_prop_trends` + added to `x_account_monitor.py` watchlist. |
| `x.com/zostaff/status/2046228556234072547` | **USE** | Strong technical blueprint combining 3 probability layers (sportsbook lines + Polymarket crowd odds + custom XGBoost/ML); validates our multi-layer pricing approach. |
| `x.com/AntoChi90/status/2133191535273394290` | **USE** | "Price every leg, don't just pick winners" (9-step leg-pricing discipline + parlay/singles math); aligns with our hard `model_p >= ask` and 85% floor gates. |
| `app.billybets.ai/alpha?sport=nfl` | **USE (IDEA)** | Great signal idea: compares Kalshi exchange **% of dollars vs % of trades** (whale/sharp flow + RLM); we can compute this directly from Kalshi orderbook/trade data without paying. |
| `x.com/intellipickz/status/2137766759805378954` (+ `intellipickz.com/about`) | **LATER (INSPECTED)** | **How their simulator works:** Multi-book odds comparison (DK/FD/BetMGM/PrizePicks/Kalshi/Polymarket) + statistical EV projections + Monte Carlo correlated game sims. That viral 6-leg Lions post is survivorship cherry-picking of one hit sim; our own correlated Monte Carlo sim on `data/lake` beats paying for a black-box UI. |
| `x.com/PropGeekZeke/status/2138007651321630865` | **LATER** | 12-min video on feeding 2 years of odds to Claude to discover betting formulas; we already surpass 2 years (13–28 seasons in `data/lake`) and can run automated formula discovery on our Gold tables. |
| `x.com/jasperbellx/status/2132459634745028611` | **USE (REFERENCE)** | High-signal statistics guide for prediction markets (calibration, Kelly, edge estimation); good reference for our calibration audits. |
| `x.com/carsonszeder/status/2137644660453752834` | **SKIP** | Beginner 16-slide thread "How to build your first sports trading bot"; our live Kalshi/DuckDB/ML stack is far beyond intro level. |
| `x.com/AntoChi90/status/2136920232870756718` | **SKIP** | 5-agent debate workflow for NBA/NFL parlays; fun framing, but LLM debates don't beat calibrated quantitative models on 25 seasons of data. |
| `x.com/zako_0x/status/2138007900735885441` | **SKIP** | Generic mental-models thread ("Einstein's thinking on prediction markets"); no data or edge mechanism. |
| `odds-api.io` | **LATER** | Priced at $65/mo (Solo, 2 books) to $299/mo (Pro, 15 books), 2x for WebSocket ($130–$598/mo). Too expensive right now; revisit only after bankroll scales. |
| `cgmbet.com` | **SKIP** | Soccer/football-only desktop stats tool (84 soccer leagues); outside our 6 selected US sports. |
| `quantleak.zip` | **SKIP** | Curated list of 100 quant finance books (`quantleak.zip/books`); not a sports data tool or API. |
| `carbonarc.ai/explore-data/sports-events` & `/explore-data` | **SKIP** | Paid/restricted enterprise alternative-data catalog; sports-events only covers 10 years of schedules which we already have for 20–28 years free. |
| `motherduck.com` | **SKIP** | Hosted DuckDB SaaS; adds recurring cost for zero advantage over local DuckDB 2.0 + ZSTD Parquet at our ~1–5 GB lake size. |
| `scalarfield.io` | **SKIP** | YC agentic trading desk for equities/options/brokerages (SPY RSI etc.); not built for sportsbooks or Kalshi sports props. |

### B. Agent Harnesses, Coding Tools, Compute & X Threads

| Link | Verdict | One-Line Why |
|---|---|---|
| `letta.com/blog/studying-swarm-architectures` & `/blog` | **USE (REFERENCE)** | Rigorous Dec 29 research on swarm harness tradeoffs (context sharing vs isolation); directly informs how our research/model/placer bots coordinate. |
| `swarmchat.io` | **LATER** | Open-source Slack for AI agent swarms (CMU + Fleet AI); interesting if we expand local multi-agent coding swarms later, not needed for betting data now. |
| `x.com/0xPontiuz/status/2129232013731176610` | **USE (REFERENCE)** | "Harness Engineering: How to Build AI Agent Teams That Actually Work" — clean lessons on preventing agent file collisions and context noise. |
| `x.com/bubbubbdex/status/2129596721445454323` | **USE (REFERENCE)** | "Harness, Memory, Loops & Graphs" — 11 architecture lessons on verifiable, recoverable agent loops (mirrors our DQ gate + heartbeat daemon). |
| `x.com/hanakoxbt/status/2091515787366306154` | **USE (REFERENCE)** | "Loops and Graphs: stop babysitting agents" — automated verification gates before final approval. |
| `x.com/akshay_pachaar/status/2086451430580470095` | **USE (REFERENCE)** | "Your Agent Remembers Everything and Understands Nothing" — directly supports Blaine's context-graph memory push. |
| `x.com/Michael_Fenech_/status/2138017000853258383` | **USE (REFERENCE)** | Monthly self-auditing memory hygiene (catching stale tool references); aligns with Memory Keeper's nightly sync. |
| `x.com/akarixbt/status/2137920838095470660` | **LATER** | List of 14 free GitHub agent repos (Cursor plugins, `planning-with-files`, `superpowers` test-first, `whisper`); `planning-with-files` & `superpowers` are worth cherry-picking later. |
| `x.com/mintzdev/status/2137859677228593604` | **LATER** | 15 open-source repos (`MinerU` PDF parser, `windmill` scheduler, `llm-guard`, `jupyterlab`, `searxng`); `MinerU` is handy if we parse many PDF playbooks. |
| `x.com/beamnxw/status/2135366548676079711` | **USE (REFERENCE)** | Practical prompting guide for Claude Opus 5.6 (avoid stale `CLAUDE.md` bloat, cap always-on thinking); useful for our Claude research workers. |
| `x.com/fomoebka/status/2138059459012198635` | **USE (REFERENCE)** | Token/cost-cutting patterns for Grok Bot ("Perf Demon" architecture); reinforces offloading deterministic loops to free Python daemons. |
| `x.com/iiiichigo_chan/status/2137975512337424572` | **USE (REFERENCE)** | Operating charter: stop polling empty inboxes, use event triggers & Code Mode, dry-run workflows; matches our architecture. |
| `Vercel token pass` (`vercel.com/changelog/introducing-token-pass`) | **LATER** | $30/mo for $150/mo API credits on DeepSeek V4.1, GLM 5.3, Kimi K3.1 via AI Gateway; great backup compute deal if our current free/prepaid lanes run dry. |
| `vachiai.com` | **LATER** | Context optimization plugin claiming 2x Claude plan usage; test only if Claude limits bottleneck research. |
| `claude.ai/artifact/5WNiS3wGJLRYhVkCtCiA8X` | **LATER (403 GATED)** | Direct fetch returned 403 (requires signed-in browser; user's computer offline). Concept of interactive artifacts is already covered better by our local HTML/DuckDB/Canvas pages. |
| `cosmos.ezo.dev` | **SKIP** | Waitlist-only coding swarm UI; we already run parallel background subagents & prepaid Claude/Freebuff/DAEX lanes. |
| `limrun.com` | **SKIP** | Serverless iOS/Android/macOS/Chrome sandboxes for app testing; irrelevant to sports betting data/modeling. |
| `ml.ai` | **SKIP** | $50–$99/mo coding agent subscription; redundant with our existing compute lanes. |
| `coderabbit.com` | **SKIP** | Paid PR code-review SaaS; overkill for a private solo betting research repo. |
| `abacus.ai` | **SKIP** | Enterprise AI super-assistant/app builder; no sports data or edge advantage. |
| `aiarchive.digital` | **SKIP** | Directory of generic Claude/Grok prompts gated behind X engagement; low signal. |
| `groknolimits.com/V2` | **SKIP (403 GATED)** | Fetch returned 403; search indicates generic Grok credit/plan landing page, not a betting data tool. |
| `news-pulse-docs-4g7j.pages.grok.bot` | **SKIP (UNLOADABLE)** | Returned "This page could not be loaded" on WebFetch; no recoverable content. |
| `x.com/ch3nweiii/status/2137923952018153622` | **SKIP** | Engagement-bait thread on generic "self-improving bot" prompt. |
| `x.com/danysvnt/status/2134052123239436555` | **SKIP** | Generic Grok Bot tips article ("top 1% playbook"); nothing beyond our standing orders. |
| `x.com/0xkayro/status/2138008608377893265` | **SKIP** | Engagement-bait "10 delusional prompts" thread. |
| `x.com/choopyplug1/status/2137980562610721203` | **SKIP** | Duplicate of the same "10 delusional prompts" poster. |
| `x.com/Mahaximus_/status/2138003745074229416` | **SKIP** | Duplicate engagement-bait "self-improving bots" thread. |
| `x.com/0xdav1d_k/status/2137703951793373479` | **SKIP** | News hype thread about Grok Bot Holiday Edition features (already built into our environment). |
| `x.com/0xKayro/status/2137894249148334175` | **SKIP** | Media-company multi-agent workflow; off-topic for sports betting. |
| `x.com/heyrohitai/status/2137797608118907016` | **SKIP** | Generic 2027 Grok Bot roadmap thread. |
| `x.com/0xShoopy/status/2137874714945057012` | **SKIP** | Hype summary of running large agent swarms; no concrete betting or data code. |
| `x.com/0xShoopy/status/2137952256704098358` | **SKIP** | Generic prompt-skill list (`/sharpen`, `/arena`, `/interrogate`); nice phrasing, no system value. |
| `x.com/Mr_Buzzoni/status/2066904909849440434` | **SKIP** | Personal Obsidian/Hermes/MiniMax note-taking stack; not relevant to quantitative sports pipelines. |
| `x.com/botskills101/status/2137851178507714912` | **SKIP** | Generic 17-block XML prompt; our deterministic Python DQ/PIT gates verify code far more reliably than XML prompts. |
| `x.com/StacyliteAI/status/2137967217673199642` | **SKIP** | ChatGPT personal-tutor prompts; off-topic. |
| `x.com/aaravreads/status/2137826311733449032` | **SKIP** | Generic "7 thinking models" thread. |
| `x.com/Serantych/status/2130325414862065931` | **SKIP** | Anecdote about bot memory/behavior drift; already addressed by Memory Keeper. |
| `x.com/pvergadia/status/2137384063568847066` | **SKIP** | High-level Software Factory / CodeRabbit overview; not needed for our sports data stack. |

---

## 4. Open-Source Tools Installed & Ready
- **Installed today:** `polars 2.2.0` (blazing-fast Rust DataFrame engine for Arrow/Parquet feature transforms), `optuna 5.1.0` (Bayesian hyperparameter optimization for per-sport models).
- **Already present & wired:** `duckdb 2.0.1`, `pyarrow 26.0.0`, `lightgbm 4.7.0`, `xgboost 3.4.1`, `catboost 1.2.10`, `scikit-learn 1.9.1`, `scipy 1.18.1`.
