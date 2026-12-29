# CLA-014: MLB Opening Day 2027 pre-build architecture (full parity before pitch 1)

## Executive summary

1. **MLB is not starting from zero, and it is not close to parity.** A walk-forward starter K/outs model and a batter hits/TB/HR/H+R+RBI model already exist and beat their baselines in 2024, 2025 and 2026 (§1.2). What is missing is everything around them: no runtime entry, no Kalshi stat mapping, no gate bins, no correlation block, no confirmed-starter or lineup capture, no settlement rules (§0.2, 14 wiring gaps).
2. **Three blockers must be cleared this week, before any modelling.**
   - The built MLB tables (531 files, 380 MB) were offloaded to Drive on Dec 16 and deleted locally; `research/mlb_specialist/data/` is empty (§1.4 B1).
   - The Odds API harvester will very likely hit its phase-2 cap before it reaches MLB, and a cap hit ends the whole run, so MLB game lines and MLB 2026 props may never be pulled under current settings (§1.4 B2).
   - The MLB prop list in the harvester has no walks, no earned runs, no H+R+RBI and no alternate prop ladders (§1.4 B3).
3. **The 80–95% leg supply in MLB is lopsided.** A batter "1+ hit" at model p ≥ 0.80 occurred about 60 times per season out of ~44,500 batter-games. NO-home-run is ≥ 0.80 for about 93% of batter-games. Every MLB low-count NO series is quarantined by default under CoS-094, so batter props supply almost no ladder legs on day one unless an MLB low-count NO audit is run first (§5.1, §7.3).
4. **High-probability pitcher legs are bets on survival, not on strikeout rate.** For an ace facing 22 batters, P(K ≤ 1) is 0.7%; in an 8-batter early exit it is 30%. With a 5% chance of an early exit, about two thirds of the miss probability of that 0.98 "over 1.5 K" leg comes from the early-exit tail (§4.3). The first module to build is therefore an early-exit hazard, not more whiff features.
5. **Outs recorded has inning-boundary atoms, like football key numbers.** 48% of 2024–26 starts ended at exactly 12, 15 or 18 outs. Over 14.5 hit 69.5%; over 15.5 hit 50.2%. A moment-matched normal misses these rungs by 5–11 points (§4.4). `engine/sim.py` supports only negative binomial and normal, so outs needs an explicit pmf family.
6. **Lineup spot is worth 7.7 points of P(1+ hit) for the same hitter** (0.684 leading off, 0.607 batting ninth), and a ±25% home-run environment moves a NO-HR leg by about ∓3 points for an average-power hitter (§5.2, §5.4). Both exceed the 2–3 point hurdle from CLA-006 §1.3.
7. **Same-game structure is dominated by a few cells.** Derived priors: same pitcher K with outs about +0.55; starter outs with opponent team total about −0.52; starter K with opponent team total about −0.29; batter hits with own team total about +0.25. The headline pair, pitcher K against one opposing batter's hits, is weak (about −0.02 to −0.05). There is also an exact implication lattice (TB ≥ 1 ⇔ H ≥ 1, confirmed in the data) that must be handled structurally (§6).
8. **Expect calibration, not edge.** Against 2026 Kalshi prices the K model ties the mid 3–6 hours out and loses at first pitch; outs loses clearly; batter models tie on tight markets; no taker or maker rule cleared 2 standard errors (§1.2). The honest goal for Opening Day is calibrated, gate-eligible MLB legs with hit − ask near −1 to −2 points, the same place the other sports sit.
9. **A 12.6-week build schedule with 34 tasks, owners and acceptance tests is in §8.** It is expressed in calendar dates and in weeks before Opening Day, so it slides intact if the date moves.
10. **Limits of this report.** No code could be executed in this session (Python, jq, DuckDB and awk all required interactive approval). Every number marked [C] is closed-form arithmetic done by hand; two unexecuted scripts are provided to re-check them. No MLB parquet was opened, because none is on the box.

---

- **Author:** Claude (Chief Quant & Pre-Live Auditor), Worker 3. Spec only, 2026-12-26 (PT). No production file was edited, no database opened, no service touched, no network call made, nothing committed or pushed.
- **Inputs read:** the three reference inputs; `research/mlb_specialist/` (plan, report, all feature and backtest code, tracked result JSONs via line search); `research/odds_api_backfill/` (plan, README, harvester source, log tail, manifest); `research/backup_bot/BACKUP_LOG.md:792-800`; 14 MLB scoreboard entries in `research/codex_buckwild_2026-11-17/round_278xx/`; `research/slate_planner/cos089_10_15_20_25_ladder_spec.md:44-83`; one Statcast sample header.
- **Labels:** **[V]** read by me in this repo. **[V\*]** reported by a read-only survey sub-agent in this session with file and line; I did not re-open those lines. **[C]** computed by hand in this session from the stated inputs (no code executed). **[H]** design proposal or hypothesis. **[P]** assumed input. **[U]** outside fact from memory, not verified (web access was not used).

## 0. Definitions and what "parity" means

### 0.1 Definitions

- **Start** = one starting-pitcher appearance (about 4,940 per season including postseason [V] `research/mlb_specialist/backtests/REPORT.md:6`).
- **BF** = batters faced. **TTO** = time through the order; the third TTO begins at the 19th batter.
- **Rung** = one threshold of a ladder: "N+" means X ≥ N, the same as "over N − 0.5".
- **Hit orientation, ET slate date, leg schema, pair-type codes:** as in CLA-002 §0, §4.1, §5.1.
- **Decision time** `decision_ts`: when a forecast is frozen. All inputs must satisfy `available_ts ≤ decision_ts` (CLA-006 §4.1).
- **Opening Day:** Wednesday 2027-03-24 per the MLB schedule API as read on Dec 8 [V] `research/mlb_specialist/PLAN.md:3`. Today is 88 days (12.6 weeks) before it [C]. The collective bargaining agreement was due to expire on 2026-12-01 [U]; whether a work stoppage is in effect was not checked. See §9.

### 0.2 Parity matrix: where NBA/NHL/NFL are wired and MLB is not

| # | Surface | NBA / NHL / NFL today | MLB today | Needed for parity |
|---|---|---|---|---|
| 1 | Prop model runtime | `models/v2/runtime.py:9` `DIRS = {"nba","nhl","nfl"}`; `probabilities(lg, date, player, market, line)` at `:112` [V\*] | Absent | `models/v2/mlb/` with `results.json`, `predict_daily.py` per `models/v2/CONTRACT.md:29-42` [V\*] |
| 2 | Alt distribution registry | `top_lists.py:181` returns "no alt distribution registered" for other leagues [V\*] | Falls through | Register MLB pmf families (§3.4) |
| 3 | Game-line model | `game_model.py:132` returns `None` unless league is nba/nfl/nhl; MLB named as "No model" at `:20` [V\*] | None; F5 marked `DEFERRED` in `period_markets.py:8,35,80` [V\*] | Run distribution from the game simulation (§3) |
| 4 | Projection panels | `models/projection_v4/panels.py:11` and `odds_hist/eval.py:17` cover three sports [V\*] | None | MLB contracts panel from Odds API props (§2.3) |
| 5 | `parlay_lab` loader | `parlay_lab/data.py:23` three sports [V\*] | None | Add MLB markets and pmf-based mean solver |
| 6 | Simulator | `engine/sim.py:67-79` negative binomial or normal only; correlations from `data/parlay_corr_v1.json`, which has nba/nfl/nhl blocks only [V\*] | Pairs default to ρ = 0 and are listed as missing | Explicit-pmf family; `mlb` correlation block (§6) |
| 7 | Kalshi stat mapping | `recorder/kalshi_alt.py:12-15` `SERIES` by league [V\*] | Only a `KXMLB` → `mlb` prefix tag (`scripts/real_kalshi_leg_loader.py:47`, `preplacement_gate.py:1042-1043`) [V\*] | `KXMLBKS`, `KXMLBOUTS`, `KXMLBHIT`, `KXMLBTB`, `KXMLBHR`, `KXMLBHRR`, game series |
| 8 | OOS tier gate | `empirical_oos_gate_table.json` keyed `sport\|side\|band`; `MIN_SAMPLES 30`, `MIN_DATES 7`, floor 0.85; missing bins deny (`preplacement_gate.py:98-106`, `:1397`) [V\*] | Zero `mlb` bins | Bins built from 2026 Kalshi settled markets and candles (§7.2) |
| 9 | Certification registry | `research/gamelines_certified_buckets.json` has nba, nhl, cbb cells [V\*] | None | `mlb:<MARKET>:<side>:<bucket>` cells |
| 10 | Floor and tail calibrators | `engine/floor_cal.py`, `engine/tailcal.py:11-12` (nba, nhl) [V\*] | None | `mlb:<stat>` entries |
| 11 | Low-count NO rules | CoS-094 classes list NBA, NFL, NHL series; unlisted series fail closed to `QUARANTINE` [V] `cos089_10_15_20_25_ladder_spec.md:62-66` | Every MLB NO series is unlisted, so quarantined | MLB low-count NO audit (§7.3) |
| 12 | Availability and late news | `recorder/sources.py:15` `SPORTS={'nba','nfl','nhl'}`; `LATE_NEWS_SPORTS` at `preplacement_gate.py:3066-3068`; `engine/parlay_rules.py:124-130` returns all-None for other leagues [V\*] | None | Probable/confirmed starter and nine-man lineup snapshots; `confirmed_mlb_*` status (§2.4) |
| 13 | Dabble stat map | `feeds/dabble_board.py:27` has the `MLB` code but no stat types; `feeds/parsers.py:170-172` allows three sports [V\*] | Board code only | MLB stat types, verified when the board posts |
| 14 | Research evidence base | Hundreds of FBQ studies | Two FBQ items (529, 530), both NO EDGE, with no real book lines available at the time (`research/freebuff_runs/MASTER_FINDINGS.md:4086-4097`) [V\*] | The schedule in §8 |

Standing order: "MLB when it returns — props AND game lines, each calibrated to the same standard" (`BLAINE_STANDING_ORDERS.md:127`) [V\*]. Blueprint recipe for MLB: "plate-appearance sim from batter-vs-pitcher rates, park, weather, bullpen usage" (`research/MODEL_BLUEPRINT.md:21`) [V\*].

## 1. What exists, what it shows, and what blocks the build

### 1.1 Inventory [V]

| Asset | Content | State on the box today |
|---|---|---|
| `research/mlb_specialist/scripts/` | Resumable pullers: Stats API games and box scores, Statcast by day, ESPN/SBR lines, Kalshi settled markets and candles, weather and parks | Present (tracked) |
| `features/starter_features.py`, `_v2.py`, `_v3.py` | 35 + 52 + 20 as-of starter features: shrunk K/BF, last-N form, Statcast whiff/CSW/velocity, pitch-count leash, confirmed-lineup K rate by hand, umpire, weather, bullpen fatigue, team hook tendency | Present |
| `features/batter_features.py`, `proj_lineup.py` | 68 batter features; projected-lineup features that use no confirmed lineup | Present |
| `backtests/*.py`, `*.json`, `REPORT.md` | Walk-forward LightGBM multiclass ladders, Kalshi edge and maker simulations | Present |
| `data/` (games, box_bat, box_pit, sc_agg, features, kalshi, lines, parks, weather, ref) | 2018–2026: 41,412 starter rows, 372,247 batter rows, 9 seasons of closing ML/total/run line at 99.9–100% coverage, Kalshi 2026 settled markets (K 34,679; outs 2,369; hits 141,830; TB 172,487; HR 83,333; H+R+RBI 212,912) | **Empty.** Offloaded Dec 16 (B1) |
| Raw Statcast 2018–2026 | About 0.87 GB in 17 parts on Drive, size-verified (`data/DRIVE_ARCHIVE.csv` in git HEAD) | Drive only |
| Odds API MLB history | Planned: game lines 2024–2026 open and close, us+eu; 2026 closing props | **Not pulled.** `data/odds_api_historical/` has no `sport=mlb` directory |
| `samples/` | One day of each source, including a 119-column Statcast CSV | Present (untracked) |

The row counts are from the tracked manifest as of Dec 8 (`git show HEAD:research/mlb_specialist/data/MANIFEST.md`). The four tracked files under `data/` show as deleted in the working tree.

### 1.2 What the evidence already says [V]

Starter models (`backtests/REPORT.md:15-22`, `:113-122`, `:188-190`), mean log loss over all rungs:

| Target | Season | Starts | League baseline | Pitcher baseline | v1 raw | v2 (Statcast + lineup + umpire) | v3 (+ bullpen, hook) |
|---|---|---:|---:|---:|---:|---:|---:|
| K | 2024 | 4,944 | 0.4615 | 0.4291 | 0.4123 | 0.4058 | n/a |
| K | 2025 | 4,954 | 0.4598 | 0.4273 | 0.4128 | 0.4081 | n/a |
| K | 2026 | 4,938 | 0.4632 | 0.4152 | 0.4018 | 0.3970 | n/a |
| Outs | 2024 | 4,944 | 0.5059 | 0.4746 | 0.4461 | 0.4458 | 0.4445 |
| Outs | 2025 | 4,954 | 0.4972 | 0.4712 | 0.4386 | 0.4378 | 0.4369 |
| Outs | 2026 | 4,938 | 0.5149 | 0.4688 | 0.4311 | 0.4318 | 0.4308 |

Against 2026 Kalshi (`REPORT.md:75-88`, `:127-134`, `:147-154`, `:176-210`):

| Market | Result |
|---|---|
| K, first pitch | Model minus mid Brier +0.0019 (se 0.0012), n = 2,462 rungs. Market better |
| K, 3–6 h before | +0.0007 (se 0.0013), n = 2,392. Tied. Without lineup features: 0.1630 vs 0.1621, tied |
| Outs | +0.0081 (se 0.0021) at first pitch; +0.0063 at 3–6 h. Market clearly better |
| Hits / TB / HR / H+R+RBI, first pitch | −0.0007 / −0.0012 / +0.0003 / −0.0026; on spreads ≤ 4c all four are within +0.0001 to +0.0007 of the mid. Tied |
| Market–model blend | Never beats the mid out of sample on any series |
| Taker rules (model EV > 5c) | Best cells +1.1c to +4.3c with se 2.5–3.4c. None beyond 2 se |
| Maker (resting) orders | Best cell +1.2c per fill (se 2.1c) before fee, about zero after. Strong adverse selection |
| Kalshi K ask calibration | Ask 0.81 hit 0.79; ask 0.93 hit 0.92 (`REPORT.md:87`) |

Other MLB studies: FBQ-529 (K alt ladders with whiff, opponent K rate, umpire zone) and FBQ-530 (barrel × park × wind × bullpen fatigue on totals and total bases) are both NO EDGE [V\*]. Rounds 27807–27826 in `research/codex_buckwild_2026-11-17/` cover team runs, opposing-team scoring, game totals, reliever and batter strikeouts, batter walks, bench hits, starter earned runs and home runs allowed on exposed 2024–25 history with no prices; none was promoted [V]. Two are design-relevant:

- **R27809:** for "both teams score 3+", the independent product beat a positive-dependence copula (candidate joint 55.4% against 46.2% realised). Opposing team totals should start at ρ = 0.
- **R27807, R27824, R27826:** simple count models were over-confident in the 70–90% band by 5.6, 10.4 and 18.9 points (team 3+ runs, starter 2+ earned runs, starter 1+ home run allowed). Uncalibrated run-scoring tails are not usable.

**Do not retest** under new names: whiff/CSW × umpire × opponent K rate as a K edge; barrel × park × wind × bullpen fatigue as a totals or TB edge; isotonic recalibration on one season (worse than raw, `REPORT.md:61-70`); model–market blend against the Kalshi mid; resting bids below fair without a cancel-on-news rule; recency-weighted rates for reliever and batter strikeouts (equal weights won, R27816, R27818).

### 1.3 Audit of the existing MLB code [V]

| # | Finding | Where | Severity | Fix |
|---|---|---|---|---|
| A1 | **Observed game-time weather is used as a pregame feature.** `wx_temp_f`, wind direction and speed, roof state and precipitation come from the Stats API schedule record, which is written at or after first pitch. This is leak L6 in CLA-006 §4.3 | `features/asof_common.py:17-21`; used at `starter_features.py:13`, `starter_features_v2.py:82-88`, `batter_features.py:12,87` | Medium for K, higher for HR and TB (wind out) | Forecast-vintage weather with an issue time; observations become labels only (§2.4) |
| A2 | **The realised home-plate umpire is used.** Pregame, the plate umpire can be inferred from the crew rotation for games after the first of a series [U] and is otherwise known only when officials post. Leak L7 | `starter_features.py:76-80`, `starter_features_v2.py:81-85` | Low to medium | Rotation-predicted umpire with a confidence flag; `unknown` otherwise |
| A3 | **Confirmed lineup means the realised starting nine.** Already flagged by the specialist, and a lineup-free variant exists. Most of the v2 K gain came from it (2026: 0.4000 without, 0.3970 with, `REPORT.md:186`) | `starter_features_v2.py:57`, `batter_features.py:15` | Known | Forward lineup snapshots with timestamps; backtests report lineup-free and lineup-confirmed arms separately |
| A4 | **Closing total and closing moneyline feed the batter model.** Valid only for a decision at the close | `batter_features.py:78-86`; removed in the `proj` variant (`batter_walkforward.py:15-18`) | Medium | Anchor on the line available at `decision_ts` (Odds API open and close snapshots) |
| A5 | One league constant is full-sample: the called-strike rate on takes is computed over all seasons and used as shrinkage prior and normaliser | `starter_features_v2.py:84` | Low | Previous-season value, as every other prior in the file |
| A6 | Spring-training games are excluded everywhere (`game_type` filter keeps R, F, D, L, W) | `asof_common.py:16`, `starter_features.py:10` | Design gap for Opening week | Add spring pitch counts (§4.6) |
| A7 | **The 2024–2026 test seasons are exposed.** Six K/outs variants and two batter variants were scored on the same three seasons | `k_outs_walkforward.py:11-13,57`; `batter_walkforward.py:28` | High for any new claim | Treat 2024–2026 outcomes as development data. Confirmation is the unseen Odds API 2026 price panel (one look) and 2027 forward (§7.5) |
| A8 | Ladder picks at a floor run 0.5–1 point hot, up to 2 points on 2026 outs (`REPORT.md:38-47`) | Selection effect | Medium | Selection shrink, CLA-002 §4.5 |
| A9 | Expected PA uses fixed per-slot constants scaled by the total, with no home/away term and no substitution | `asof_common.py:5`, `batter_features.py:86` | Low (the tree model also sees `home`) | Team-PA pmf by side and score state (§5.2) |
| A10 | Fee convention in the edge tests is cent-ceil per contract | `REPORT.md:73` | Low | Order-level centicent, CLA-006 §7 |

The no-look-ahead rule for box-score and Statcast features is sound: totals use dates strictly before the game date, doubleheader game 1 never feeds game 2, and the rule is asserted (`starter_features.py:94-96`, `asof_common.py:24-47`).

### 1.4 Blockers and time-critical actions

**B1. The derived MLB data is not on the box [V].** On 2026-12-16 10:49–10:58 PT the Backup Bot archived `research/mlb_specialist/data` (531 files, 380,392,330 bytes) to Drive folder `offload_20261216T1050` as `A_mlb_specialist_data` in four parts, verified a round-trip, and deleted the local files (`research/backup_bot/BACKUP_LOG.md:793-799`). The log's reason: "refs only from old buckwild round_278xx study.py". Free space is now 23 GB (81% used). Action: Backup Bot restores the four parts (about 351 MB compressed) and re-hashes against the manifest. Until then no feature build, backtest or correlation fit can run.

**B2. The Odds API harvester will probably stop before MLB [V for the mechanism, C for the sizes].**

- Phase 2 walks sports in command-line order (`harvest_historical_odds.py:508-516`), and the running process was started with `nba, nfl, nhl, ncaab, ncaaf, mlb` (first line of the current run in `harvest.log`). MLB is last.
- A phase cap raises `BudgetStop` (`:149-156`), which is caught once at the top level (`:562-564`). The run then ends. Phase 3 is not started.
- Measured NBA phase-2 cost is 102.6 credits per event: (218,760 + 52,860 + 1,000) / 2,658 (`data/odds_api_historical/manifest.json`) [C].
- Rough queue ahead of MLB in phase 2 [C on P event counts]: NBA about 312k (272,620 already spent), NFL about 90k, NHL about 320k, NCAAB about 620k, NCAAF about 150k. Total about 1.49M against a cap of 1,000,000 (`:533`).
- MLB itself needs about 0.64–0.76M for three seasons of open and close lines plus closing alternates (about 7,440 events at 86–103 credits) [C].
- MLB seasons are listed oldest first (`:51`), so a partial MLB pull would get 2024 before 2026, the season that has Kalshi prices.

Action for the harvester owner, in order: (i) run MLB as its own invocation, `--sports mlb --phases 2,3`, with its own caps, after the current run ends; (ii) pull 2026 first; (iii) confirm the monthly floor. Credits are not the constraint: 4.66M remained at 13:51 PT against a 1.5M floor.

**B3. The MLB prop list is too narrow for this brief [V].** `PROPS_CLOSE["mlb"]` is `batter_hits, batter_total_bases, batter_home_runs, batter_rbis, batter_runs_scored, pitcher_strikeouts, pitcher_outs, pitcher_hits_allowed, alternate_spreads, alternate_totals` (`:65-66`). It has no `pitcher_walks`, `pitcher_earned_runs`, `batter_hits_runs_rbis`, and no `*_alternate` prop ladders, unlike the NBA, NFL and NHL lists (`:56-64`). Walks is one of the three pitcher markets in this brief. Market names for the additions are from memory [U]; a market that is not offered costs nothing (`research/odds_api_backfill/PLAN.md:10`), but an invalid key may fail the request, so probe one 2026 event first. Expected extra cost at 10 credits per returned market: about 25k per market for a season [C].

**B4. The price panel must be pre-registered before it lands.** The Odds API 2026 closing props are the only MLB price history the models have never been scored against. Write and hash the PREREG (§7.5) before the MLB chunk is pulled.

**B5. Rule conflicts to clear.** `PLAN.md:20` says paid odds APIs are off the table (Dec 8), and standing order 25 says the key is dead; `BLAINE_STANDING_ORDERS.md:513` says the 5M key is live (CLA-006 §2, B1). The MLB plan should be marked superseded on that point.

## 2. Data architecture

### 2.1 Sources and roles

Keep the specialist's source-role rule (`PLAN.md:29`): outcomes are labels, Statcast and box scores are features, sportsbooks and Kalshi are markets, and the three are never mixed.

| Source | Role | Coverage | Point-in-time status |
|---|---|---|---|
| MLB Stats API schedule and box score | Labels; lineups; officials; probables; pitch counts | 2018–2026 built; spring training not pulled | Outcomes final. Lineups, umpire and weather fields are post-game values (A1–A3) |
| Statcast pitch level | Skill features; TTO; pitch counts by PA; batted-ball quality | 2018–2026 raw on Drive; per-game aggregates in the offloaded data | By game date. The sample header confirms `n_thruorder_pitcher`, `bat_speed`, `swing_length`, `launch_speed_angle`, `estimated_woba_using_speedangle`, `at_bat_number`, `pitch_number`, `arm_angle`; `umpire` is empty (`PLAN.md:128`) [V] |
| Odds API history | Market anchor: ML, run line, total, alternates; 2026 props | Planned (B2, B3) | Snapshot time is known; add 60 s latency in replays (CLA-006 §5.4) |
| Kalshi settled markets and candles | Venue price truth for 2026 | Offloaded data | Hourly candles; use the first candle ending after decision time (leak L9) |
| Free closing lines (SBR, ESPN) | Totals and ML 2018–2026 | Offloaded data | Close only |
| Open-Meteo | Weather | Archive pulled per venue | Archive is observation. A forecast-vintage endpoint must be verified [U] |
| Retrosheet game logs | Cross-check of inning labels | 2018–2025 | Final |

### 2.2 New derived tables [H]

Location: `research/mlb_specialist/data/` for rebuilt tables and `research/mlb_engine/` for new code, both additive and outside the app. Zstd parquet, queried with in-memory DuckDB, no new database files.

| Table | Grain | Built from | Purpose |
|---|---|---|---|
| `pa_events_<y>` | One row per plate appearance: game, inning, half, batter, pitcher, hands, lineup slot, outcome class (K, BB/HBP, 1B, 2B, 3B, HR, out in play), pitches in PA, pitcher cumulative pitches before PA, pitcher BF index, TTO, outs before, base state, score difference, exit velocity, launch angle, barrel flag | Raw Statcast (Drive) | PA outcome model, hazard model, PA-level pair estimation |
| `starter_exit_<y>` | One row per starter BF with an `exit_after` flag | `pa_events` | Leash and hook hazard (§4.2) |
| `team_pa_<y>` | Team-game: total PA, bottom-ninth played, extra innings, runs, hits | Box scores | PA-by-slot model (§5.2) |
| `sub_events_<y>` | Starter-batter-game: PA taken, removed-before-PA index, reason class | Box scores | Substitution hazard |
| `ump_assign_<y>` | Game: plate and base umpires, previous game's first-base umpire of the same crew | Games table | Rotation predictor and its hit rate (§4.5) |
| `spring_starts_<y>` | Spring-training pitcher lines | Stats API, `game_type = S` | Opening-week ramp (§4.6) |
| `mlb_contracts_2026` | Odds API closing prop contract: event, market, player, line, book, over and under prices, de-vigged p, actual | Odds API + box scores | Market anchor and V1 screen |
| `mlb_kalshi_legs_2026` | Kalshi rung: ticker, side, ask and bid at decision time, result, settlement value | Settled markets + candles | Gate bins, V2 and V3 screens |
| `pair_panel` | Same-game leg pairs with PIT scores (§6.3) | All of the above | Correlation cells |

### 2.3 Odds API MLB contract

- Events: `events/sport=mlb/events.parquet`. Join to `game_pk` on date, teams and start time within 20 minutes; doubleheaders by start order. Fail closed on ambiguity (`map_status`, CLA-006 §4.2). Acceptance: at least 99% of regular-season games mapped.
- Game lines: Pinnacle from the `eu` region is the anchor; consensus median is the fallback. Roles `open` (T−24h) and `close` (T−60s).
- Props: de-vig each book's two-sided quote proportionally; keep one-sided rows out of the anchor. Record `books`, `modal` line and whether the line is a ladder rung.
- Credit budget [C]: phase 2 about 0.64–0.76M; phase 3 about 250k for the current ten markets over about 2,480 events, plus about 25k per added market. Total under 1.2M.

### 2.4 Forward capture (cannot be backfilled)

Each item below has no historical point-in-time record. Every day not captured is lost (CLA-006 §4.4).

| Capture | Cadence | Fields | Start |
|---|---|---|---|
| Probable and confirmed starters | Every 15 min on game days | `game_pk`, team, pitcher, status {probable, confirmed, changed}, `received_ts` | First spring-training game |
| Lineups | Every 10 min from T−5h | Nine-man order, positions, `received_ts`; first-seen and final | Same |
| Officials | Every 15 min from T−4h | Plate umpire, `received_ts` | Same |
| Weather forecast | T−6h, T−3h, T−1h | Temperature, wind vector relative to the park's centre-field bearing, humidity, precipitation probability, roof flag, issue time | Same |
| Kalshi MLB boards | Existing quote log cadence | Bid, ask, sizes per rung | When boards post |
| Dabble MLB board | Existing feed | Lines and decimal quotes | When the board posts |

Mirror the NHL pattern: a `goalie_snapshot`-style row for the starter and `lineup_snapshot` rows for the order (`recorder/storage.py:20-21`) [V\*]. Any recorder change is a proposed change set for owner approval, not part of this spec.

## 3. Core engine: one plate-appearance simulation per game

### 3.1 Why one simulation

Every MLB leg in a game is a function of the same sequence of plate appearances. Reading all markets from one set of draws gives coherent ladders, exact implication constraints (§6.1) and a physical joint for same-game pairs, which is what the blueprint requires (`MODEL_BLUEPRINT.md:15-16`) [V\*]. The existing tree models stay as a separate arm (§3.5).

### 3.2 Components [H]

```
state = (inning, half, outs, bases, score, lineup pointer per team,
         pitcher on mound, his pitch count, his BF, bullpen stock per team)

loop until game over:
    batter  = lineup[pointer]                      # substitution hazard may replace him
    o       ~ PA_outcome(batter, pitcher, context) # 7 classes
    pitches ~ pitches_in_PA(o, pitcher, batter)
    advance bases, outs, runs, RBI, runs scored    # base-out transition table
    if pitcher is the starter: exit ~ hook_hazard(state)   # §4.2
    else:                      exit ~ reliever_rule(state)
```

1. **PA outcome model.** Multinomial over {K, BB/HBP, 1B, 2B, 3B, HR, out in play}. For outcome o, relative to out in play:
   `η_o = league_o(season, phase) + b_o(batter, pitcher hand) + p_o(pitcher, batter hand) + platoon_o + tto_o(TTO) + park_o(venue, bat side) + wx_o(temperature, wind out, roof) + ump_o(zone, o ∈ {K, BB}) + fatigue_o(pitch count)`.
   Batter and pitcher terms are empirical-Bayes posteriors on the logit scale, with the shrinkage sizes already used in the feature code as starting values (150 BF for K rate, 250–400 PA for hit and HR rates; `starter_features.py:58`, `batter_features.py:26`) [V]. Each simulation batch draws the skill terms from their posteriors, so parameter uncertainty reaches the tails.
2. **Batted-ball layer for power.** P(HR | ball in play) and P(extra base | ball in play) use shrunk barrel rate, exit velocity and launch-angle mix, then park and weather (§5.4).
3. **Hook hazard** for the starter (§4.2) and a simple leverage rule for relievers.
4. **Bullpen stock.** Per team: a high-leverage and a low-leverage composite with availability from pitches thrown on the previous three days (features exist in `starter_features_v3.py:13-29`) [V].
5. **Game rules.** No bottom of the ninth when the home team leads; automatic runner in regular-season extra innings [U]; universal designated hitter [U].
6. **Draws.** At least 100,000 per game for any leg rated 97% or higher and for any joint probability (`MODEL_BLUEPRINT.md:48`) [V\*]; 200,000 by default to match `engine/sim.py:97` [V\*]. Common random numbers across rungs.

### 3.3 Outputs

Per game, one draw matrix with columns for: each starter's K, outs, BF, pitches, walks, hits allowed, earned runs; each batter's PA, hits, total bases, HR, runs, RBI, H+R+RBI, walks, strikeouts; team runs by inning; first-five totals; run in first inning; total; margin. Ladders, pair joints and ticket joints are read from the same matrix.

### 3.4 Distribution families for the legacy simulator

Where a leg is passed to `engine/sim.py` instead, it must carry an explicit pmf. Proposed family codes [H]: `pmf` (vector on 0..N, required for outs), `nb`, `binom_mix` (K and walks: binomial over a BF pmf). Adding `dist='pmf'` to `engine/sim.py` is an owner-approved change; until then MLB outs legs are priced only from the game simulation.

### 3.5 Arms

| Arm | Marginals | Use |
|---|---|---|
| M-MKT | De-vigged sharp or consensus line, alternates where present | Benchmark |
| M-GBM | Existing LightGBM ladders, leak fixes applied | Launch default for K, hits, TB, HR, H+R+RBI |
| M-SIM | Game simulation, raw | Joint structure; marginals only if it beats M-GBM |
| M-ANC | Simulation shape with the mean solved to the market's main line (CLA-006 §6.2) | Default for outs and any market where the market mean is better |

M-ANC matters most for outs, where the market beat the model by 0.008 Brier. Solve one scalar (a shift on the hook-hazard intercept, or on the K-rate logit) so that the simulated P(X > main line) equals the de-vigged market probability, then read the other rungs from the simulation. This keeps the inning-boundary atoms, which a book's single line does not reveal.

## 4. Module P: pitcher strikeouts, outs recorded and walks

### 4.1 Realised distributions, 2024–2026 [V for the rates, C for derived values]

Source: `base_rate` fields in `backtests/k_outs_results_raw_v2.json`, read by line search. Pooled values are simple means of three seasons of nearly equal size (14,836 starts).

Strikeouts, P(K ≥ k):

| k | 2024 | 2025 | 2026 | Pooled | Poisson(4.77) | Gap |
|---:|---:|---:|---:|---:|---:|---:|
| 2 | 0.9161 | 0.9207 | 0.9060 | 0.9143 | 0.951 | +3.7 pt |
| 3 | 0.8163 | 0.8107 | 0.7999 | 0.8090 | 0.855 | +4.6 pt |
| 4 | 0.6796 | 0.6734 | 0.6584 | 0.6705 | | |
| 5 | 0.5241 | 0.5168 | 0.4949 | 0.5119 | 0.518 | +0.6 pt |
| 6 | 0.3780 | 0.3605 | 0.3495 | 0.3627 | | |
| 7 | 0.2419 | 0.2307 | 0.2276 | 0.2334 | | |
| 8 | 0.1452 | 0.1437 | 0.1320 | 0.1403 | 0.111 | −3.0 pt |
| 9 | 0.0779 | 0.0781 | 0.0800 | 0.0787 | | |
| 10 | 0.0378 | 0.0404 | 0.0387 | 0.0390 | 0.024 | −1.5 pt |

- Mean about 4.77, variance about 6.2, variance-to-mean ratio about 1.30 [C; P(K ≥ 1) = 0.98 and the 11+ tail are assumed, which moves the mean by at most ±0.03].
- The Poisson column is the league-wide distribution with the same mean, not a per-pitcher forecast. It shows the shape error: too little mass in both tails, by 3.7–4.6 points exactly at the 2+ and 3+ rungs where 80–91% legs sit.
- 2026 is lower than 2024 at every rung from 2 to 8, by 1.0 to 2.9 points.

Outs recorded, P(outs ≥ k), and the implied pmf:

| k | 2024 | 2025 | 2026 | Pooled | Pooled P(outs = k) |
|---:|---:|---:|---:|---:|---:|
| 10 | 0.9082 | 0.9082 | 0.8785 | 0.8983 | 0.016 |
| 11 | 0.8924 | 0.8916 | 0.8629 | 0.8823 | 0.023 |
| 12 | 0.8685 | 0.8716 | 0.8386 | 0.8596 | **0.074** |
| 13 | 0.7981 | 0.7975 | 0.7623 | 0.7860 | 0.042 |
| 14 | 0.7557 | 0.7570 | 0.7203 | 0.7443 | 0.049 |
| 15 | 0.7063 | 0.7053 | 0.6738 | 0.6951 | **0.193** |
| 16 | 0.5168 | 0.5044 | 0.4846 | 0.5019 | 0.058 |
| 17 | 0.4638 | 0.4449 | 0.4228 | 0.4438 | 0.062 |
| 18 | 0.4019 | 0.3833 | 0.3609 | 0.3820 | **0.216** |
| 19 | 0.1818 | 0.1625 | 0.1545 | 0.1663 | 0.026 |
| 20 | 0.1527 | 0.1381 | 0.1296 | 0.1401 | 0.024 |
| 21 | 0.1282 | 0.1143 | 0.1063 | 0.1163 | (≥ 21: 0.116) |

- P(outs ≤ 9) = 0.102 pooled, and 0.122 in 2026.
- 48.3% of starts end at exactly 12, 15 or 18 outs. Among exits between 12 and 20 outs, 65% are at an inning boundary [C].
- Mean about 15.4 outs, SD about 4.4 [C; the mass below 10 and above 21 is assumed, ±0.2 on the mean].
- **Regime drift:** 2026 is 2.9 to 4.1 points lower than 2024 at every rung from 10 to 18. A model trained through 2025 was over-confident on 2026 outs overs by about 2 points (`REPORT.md:47`), which this drift explains. It is a mean shift, handled by rolling recalibration (CLA-002 §5.4), not a variance or correlation effect.

### 4.2 Starter length: pitch cap and hook hazard [H]

Outs recorded is a stopped process. Model the stop directly: after each batter, the starter leaves with probability

```
h = logistic( g0(team, season phase)
            + g1 * spline(pitch count − personal cap)
            + g2 * 1[next batter opens TTO 3] + g3 * 1[next batter opens TTO 4]
            + g4 * 1[inning just ended]
            + g5 * runs allowed + g6 * runs allowed this inning + g7 * baserunners on
            + g8 * score difference bucket + g9 * bullpen freshness
            + g10 * 1[inning ≥ 5 and he leads]            # win-eligibility effect
            + g11 * days rest + g12 * 1[first two starts of season] )
```

- **Personal cap:** 90th percentile of his pitch counts over the last ten starts, shrunk to the team's starter mean and to a season-phase curve. Inputs exist: `max5_pit`, `n100_10`, `team_sp_pit_s`, `last_start_pitches` (`starter_features_v2.py:48-55`), team hook rates (`starter_features_v3.py:31-44`) [V].
- **Fit:** discrete-time hazard on `starter_exit`, about 22 rows per start, about 0.9M rows over nine seasons [C]. Gradient boosting with monotone constraints on pitch count and runs, or a ridge logistic; walk-forward by season.
- **Why not regress outs directly:** the inning-boundary atoms, the hard pitch-count ceiling and the early-exit tail all fall out of the hazard. A smooth regression has to learn them rung by rung, which the multiclass tree model does only where it has data.
- **Third time through the order.** About 79% of starts reach roughly the third time through (P(outs ≥ 13) = 0.786 as a proxy) and about 17% reach a fourth (P(outs ≥ 19)) [C from V]. The third pass contributes about 0.8 of the 4.77 mean strikeouts [C: expected batters beyond the 18th about 3.9, K rate about 0.215, penalty about 7% [P]]. So TTO-3 hook risk drives the 6+, 7+ and 8+ rungs and the 18.5 outs line. It does not drive the 2+ and 3+ rungs.
- **Pitch-count sensitivity [C on P].** At about 5.6 pitches per out (roughly 86 pitches over 15.4 outs [U for pitches]), a 10-pitch change in the cap moves expected outs by about 1.8 when the cap binds. With SD about 4.4 that is roughly 16 points at the median rung and about 10 points at an 85% rung, before the atoms are considered. A known short leash (return from the injured list, innings limit, first start of the season) is the largest single input to an outs leg.

### 4.3 Strikeouts given exposure; the survival result

K given BF is close to binomial: `K | BF ~ Binomial(BF, k)`, with k varying by TTO, batter and umpire. The variance splits as `Var(K) = E[BF]·k(1−k) + k²·Var(BF)` plus a between-day term.

P(K ≤ 1) for fixed exposure [C]:

| Batters faced | k = 0.215 (average) | k = 0.28 (high-strikeout) |
|---:|---:|---:|
| 8 (early exit) | 0.460 | 0.297 |
| 18 | 0.076 | not computed |
| 22 | 0.034 | 0.007 |

Reading: for a high-strikeout starter who faces 22 batters, "over 1.5" fails 0.7% of the time. If he has a 5% chance of an 8-batter outing [P], the leg fails 0.95 × 0.007 + 0.05 × 0.297 = 2.1% of the time, and 69% of that failure mass is the early exit. **At the top of the ladder the K leg is a survival bet.** The same holds for outs overs at 9.5 to 12.5.

Design consequences:

1. The early-exit tail gets its own model: P(BF ≤ 9) from injury return status, recent short outings, opener or bulk role, previous-start pitch count, weather delay risk, and a team effect. The league base rate of P(outs ≤ 9) is 10.2%, so "over 9.5 outs" is not an 0.95 leg for an average starter.
2. Opener and bulk games are classified before pricing. A listed starter with fewer than 12 expected batters is excluded from K and outs overs.
3. `sigma_logit` for pitcher legs (CLA-002 §4.3) includes the uncertainty in the early-exit probability, which is larger than the uncertainty in k.

### 4.4 Outs recorded: atoms and a hook rule

A moment-matched normal (mean 15.4, SD 4.4) against the realised ladder [C]:

| Rung | Realised | Normal | Error |
|---|---:|---:|---:|
| 10+ | 0.898 | 0.910 | +1.2 pt |
| 12+ | 0.860 | 0.812 | −4.7 pt |
| 15+ | 0.695 | 0.581 | −11.4 pt |
| 16+ | 0.502 | 0.491 | −1.1 pt |
| 18+ | 0.382 | 0.317 | −6.5 pt |
| 19+ | 0.166 | 0.240 | +7.4 pt |

One out is worth 19.3 points between over 14.5 and over 15.5, and 21.6 points between over 17.5 and over 18.5.

**Hook rule for outs rungs [H]**, the analogue of CLA-002 §4.7:

- Robustness `HR = P(first winning integer) − P(first losing integer)`.
- Good hooks: over 11.5, over 14.5, over 17.5 (the atom is the first winning value); under 12.5, under 15.5, under 18.5 (the atom is the last winning value).
- Bad hooks: over 12.5, 15.5, 18.5; under 11.5, 14.5, 17.5.
- Among rungs in the probability band that pass every gate, prefer the higher HR; never take a bad hook when a good one is within 3 points of probability.
- This buys robustness to a one-out model error. It is not an edge claim.

Kalshi supply caveat: 2026 `KXMLBOUTS` asks sat between 30% and 70%, with only 24 rungs at 70–90% (`REPORT.md:87`), and the series started on 2026-06-23 with 2,369 settled markets [V]. On Kalshi, outs is unlikely to supply 80%+ legs; it matters more for Dabble pick'em lines.

### 4.5 Walks, umpire zone, park and weather

**Walks.** `BB | BF ~ Binomial(BF, b)`, with b from the pitcher's shrunk walk rate, the lineup's walk rate by hand, the umpire term and TTO. With b about 0.08 and 22 batters the mean is about 1.75 [C on U], so lines are 1.5 and 2.5 and the distribution is short and right-skewed. Labels exist (`baseOnBalls` per pitcher, `starter_features.py:15`) [V]. Prices do not: no Kalshi pitcher-walks parquet is in the manifest and the Odds API list omits it (B3). Until prices exist, walks legs are `model_only` and cannot be certified against a market.

**Umpire zone.** Two features exist: K per batter faced under each umpire (shrunk at 2,000 BF) and called-strike rate on taken pitches (shrunk at 3,000 takes) [V]. Size [C on U]: if umpire K multipliers have an SD near 2%, one SD is about 0.1 K per start, worth about 1.0 point at the 3+ rung (pmf at 2 is 0.105) and 1.5 points at the 5+ rung. An extreme umpire (2.5 SD) is worth about 2.5 and 3.8 points. Three cautions:

- The plate umpire is known pregame only by rotation or when officials post (A2). Build the rotation predictor from `ump_assign` and report its accuracy; mix over candidates when unknown.
- The automated ball-strike challenge system was approved for 2026 [U]. It should shrink umpire effects. Estimate the 2026 umpire spread separately and shrink earlier-season effects toward it.
- FBQ-529 already found no K edge from umpire zone against Kalshi. The term belongs in the marginal, not in an edge claim.

**Park and weather for strikeouts.** Park K factor from prior seasons, shrunk at 5,000 BF (`starter_features.py:82-85`) [V]. Weather enters K weakly; its real use is on batted balls (§5.4).

### 4.6 Opening-week regime [H]

The first two turns through a rotation differ from the training distribution: `last_start_pitches`, last-N form and days rest are missing or refer to the previous September, and pitch counts are typically lower [U]. Spring training is excluded from every table (A6).

- Pull spring-training pitcher lines for 2018–2027 (`spring_starts`).
- Features: last spring pitch count, spring maximum, days since last spring outing.
- Test on first and second regular-season starts, 2019–2026 (about 300 starters × 2 starts × 8 seasons ≈ 4,800 starts [C on P]): calibration of outs and K rungs with and without the spring features.
- Fallback if untested by launch: hold pitcher overs at 0.85+ only, and exclude outs overs, for each pitcher's first two starts.

## 5. Module B: batter hits, total bases and home-run tails

### 5.1 Realised base rates and where the 80%+ legs are [V, C]

Confirmed starters, 2024–2026, about 44,500 batter-games per season (`backtests/batter_results_v1.json`):

| Market | 1+ | 2+ | 3+ | 4+ | 5+ |
|---|---:|---:|---:|---:|---:|
| Hits | 0.6098 | 0.2165 | 0.0465 | | |
| Total bases | 0.6098 | 0.3525 | 0.2046 | 0.1439 | 0.0689 |
| Home runs | 0.1152 | 0.0074 | | | |
| Hits + runs + RBI | 0.6764 | 0.4558 | 0.2905 | 0.1720 | 0.0967 |

- The 1+ rates for hits and total bases are identical to four decimals in all three seasons (0.6121, 0.6118, 0.6056). The two markets are the same event (§6.1).
- **YES side.** The model put P(1+ hit) at 0.80 or higher for 60 batter-games in 2024, 64 in 2025 and fewer than 50 in 2026, out of about 44,500 each (bucket counts in the JSON). The 70–80% bucket holds 9.5–12.8% of batter-games and runs about 2 points hot (72.5 predicted, 70.2 hit, `REPORT.md:145`).
- **NO side** base rates: NO 2+ hits 0.784; NO 3+ TB 0.795; NO 4+ TB 0.856; NO 5+ TB 0.931; NO HR 0.885; NO 4+ H+R+RBI 0.828; NO 5+ H+R+RBI 0.903.
- **NO home run by model bucket, 2024:** P(HR) below 0.10 for 17,772 batter-games (40.0%), 0.10–0.20 for 23,744 (53.4%). So NO-HR is at least 0.90 for 40% and at least 0.80 for 93% of batter-games. The lowest bucket was calibrated: predicted 0.070, realised 0.0705.

Consequence: under an 0.80 floor, MLB batter legs are almost entirely NO-side tails. Their admission depends on §7.3.

### 5.2 Plate appearances by lineup spot [C]

Slot i receives `PA_i = floor((T − i)/9) + 1` when the team has T plate appearances and the starter plays the whole game. So P(PA_i ≥ 4) = P(T ≥ 27 + i) and P(PA_i ≥ 5) = P(T ≥ 36 + i).

The repo's per-slot constants (`asof_common.py:5`) sum to 38.06. A normal T with mean 38.06 and SD 4.3 (continuity-corrected) reproduces all nine within 0.03, so it is used below as a stand-in until `team_pa` gives the empirical pmf.

| Slot | P(PA ≥ 4) | P(PA ≥ 5) | P(PA ≥ 6) | E[PA] | Repo constant | P(1+ hit), h = 0.22 |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0.993 | 0.642 | 0.042 | 4.68 | 4.65 | 0.684 |
| 2 | 0.987 | 0.552 | 0.025 | 4.56 | 4.55 | |
| 3 | 0.977 | 0.459 | 0.014 | 4.45 | 4.45 | |
| 4 | 0.961 | 0.369 | 0.008 | 4.34 | 4.35 | |
| 5 | 0.937 | 0.285 | 0.004 | 4.23 | 4.25 | 0.647 |
| 6 | 0.902 | 0.212 | 0.002 | 4.12 | 4.13 | |
| 7 | 0.855 | 0.151 | 0.001 | 4.01 | 4.01 | |
| 8 | 0.796 | 0.103 | 0.000 | 3.90 | 3.90 | |
| 9 | 0.724 | 0.067 | 0.000 | 3.79 | 3.77 | 0.607 |

- **Lineup spot alone is worth 7.7 points of P(1+ hit)** for an identical hitter with 0.22 hits per PA. A late move from second to seventh is about a 5-point change (0.675 to 0.627).
- The fifth PA is the swing: 64% at leadoff, 7% in the ninth spot.
- To reach P(1+ hit) = 0.80 from the leadoff spot a hitter needs about 0.295 hits per PA [C], roughly a .330 average. This is why the YES side is empty at 0.80.

What the stand-in ignores, and the build must add [H]:

1. **Home and away.** The home team does not bat in the ninth when it leads. T depends on side, win probability and total; model `T | side, implied team total, win probability` from `team_pa`. The size of the home-side PA loss is to be measured, not assumed.
2. **Substitution.** Starters in the bottom third are pinch-hit for and removed in blowouts. Use a per-PA removal hazard by slot, platoon disadvantage against the incoming reliever, score difference and inning, from `sub_events`.
3. **Team scoring.** T rises with runs; the simulation produces this coupling directly, and it is the main source of positive dependence between teammates' counting stats (§6.2).

### 5.3 Per-PA outcome: platoon, contact quality, matchup [H]

- **Platoon.** The feature set has batter rates against the starter's hand shrunk to the batter's overall rate at 150 PA (`batter_features.py:46-51`) [V]. Keep that structure in the PA model: a league platoon effect by bat side plus an individual deviation with a tight prior. Observed individual splits are mostly noise at one-season samples [U], so the prior should dominate until several hundred PA against that hand.
- **Starter and bullpen split.** A batter's PAs are split between the starter (roughly the first two or three) and relievers of unknown hand. The simulation assigns each PA to the pitcher on the mound, so the platoon term switches when the hook fires. This is the reason batter and pitcher modules share one engine.
- **Contact quality.** Expected hit and extra-base probability on balls in play from shrunk exit velocity, hard-hit rate, barrel rate and expected average on contact (`batter_features.py:47-49`) [V]. The 2023+ bat-tracking fields (`bat_speed`, `swing_length`) are in the raw header [V] and not yet aggregated; add them as candidate predictors of barrel rate.
- **Matchup.** Additive on the logit scale (batter term + pitcher term + league), which is the log-odds form of the usual odds-ratio method. Pitch-mix interaction terms are a later experiment, not a launch item.
- **What drives the existing model:** expected PA from the slot, recent PA per game, team implied total and the opposing starter's K rate (`REPORT.md:145`) [V]. Exposure and environment outrank individual contact metrics, which matches §5.2.

### 5.4 Home-run tail: park, weather, handedness [C on P]

`P(HR ≥ 1) = 1 − E[(1 − q)^PA]`. For a third-spot hitter with the PA distribution above:

| HR per PA (q) | P(HR ≥ 1) | P(no HR) |
|---:|---:|---:|
| 0.015 (low power) | 0.065 | 0.935 |
| 0.0225 (average, −25% environment) | 0.096 | 0.904 |
| 0.030 (average) | 0.127 | 0.873 |
| 0.0375 (average, +25% environment) | 0.156 | 0.844 |
| 0.060 (elite) | 0.240 | 0.760 |

- The realised rate for all starting batters is 0.115 (§5.1). The same q = 0.030 gives 0.121 in the fifth spot [C]; the rest of the gap is substitution and a league rate slightly under 0.030.
- **A ±25% home-run environment moves the NO-HR leg by about ∓3.0 points** for an average-power hitter and about ∓4.5 points for an elite one [C]. That is above the 2–3 point hurdle (CLA-006 §1.3).
- A NO-HR leg at 0.90 or better in the third spot needs q ≤ 0.023 [C].

Environment model [H]: `log q = log q_batter + log q_pitcher_rel + park_HR(venue, bat side) + c_T·(temperature − 70°F) + c_W·wind_out_component + c_roof + c_alt`. Park factors are the three-year index ending the previous season (`batter_features.py:72-76`) [V], taken by bat side where the Savant table provides it. The temperature and wind coefficients are fitted on 2018–2025 using **forecast-vintage** weather where available and reported separately for observed weather, so the size of leak A1 is known. FBQ-530 found no edge from this family against Kalshi totals and TB; the purpose here is a calibrated tail, not an edge.

### 5.5 Lineup uncertainty and did-not-play risk

- Kalshi settles a prop for a player who does not appear as `scalar` (`REPORT.md:175`) [V]. Scalar legs are settled at their settlement value and never treated as refunds (CLA-006 §7 rule 5). Inside a parlay, the venue's rule for a voided leg must be read from the rulebook before launch (§9).
- Before the lineup posts, use the projected-lineup model: start rate over the team's last 10 games ranks who starts with AUC 0.78, and the lineup-free batter model still beats its baselines by about 2% log loss (`REPORT.md:174-175`) [V].
- Rule [H]: a batter leg is built only after the lineup is confirmed in a timestamped snapshot, or it carries P(starts) explicitly and is excluded from ladders. Recheck at T−90 and T−30 minutes (`PLAN.md:109`).

## 6. Module C: same-game correlation structure

### 6.1 The implication lattice (structural, no ρ)

Baseball props are functions of the same events, so many pairs are logical implications. They are handled like `NEST` pairs in CLA-002 §5.5: never selected together, and priced from the physical joint.

| Relation | Status |
|---|---|
| TB ≥ 1 ⇔ hits ≥ 1 | Exact. Confirmed: identical base rates in all three seasons [V] |
| HR ≥ 1 ⇒ hits ≥ 1, TB ≥ 4, RBI ≥ 1, runs ≥ 1, H+R+RBI ≥ 3 | Exact |
| hits ≥ n ⇒ TB ≥ n and H+R+RBI ≥ n | Exact |
| TB ≥ n ⇒ hits ≥ ceil(n/4) | Exact |
| starter K ≥ k ⇒ starter outs ≥ k | Exact except a strikeout where the batter reaches base (rare) |
| starter outs ≥ 15 ⇒ he completed five innings | Links to first-five markets |
| Same stat, two rungs | `NEST`, CLA-002 |

Uses [H]:

1. **Ban list.** No two legs of one player joined by an implication on the same ticket. For A ⇒ B, P(A and B) = P(A): the second leg adds no payout-relevant information and the pair's NO sides are equally redundant.
2. **Consistency monitor.** Kalshi `KXMLBTB` 1+ and `KXMLBHIT` 1+ for the same player should carry the same price. Log the gap. This is a data-quality and anchor check; whether it is ever tradable after two spreads and fees is an open question, not a claim.
3. **Test.** The simulation must reproduce every row exactly.

### 6.2 Derived priors for the measurable cells [C on stated inputs]

No pair data is on the box, so these are structural priors from a thinning argument, to be replaced by estimates (§6.3). Inputs:

- From §4.1 and §5.1: SD of starter K 2.49; SD of starter outs 4.4; share of outs that are strikeouts k′ = 4.77 / 15.4 = 0.31; SD of one batter's hits 0.876; of his total bases 1.70; of his home runs 0.35.
- Assumed [P]: SD of runs allowed by the starter 2.3 and by the bullpen 1.8; SD of team runs 3.05; correlation of starter outs with runs he allows −0.50 and with bullpen runs −0.25; correlation of starter outs with hits he allows −0.15; count-level correlation between two teammates' hits +0.04; run value 0.67 per hit and 1.40 per home run.
- Thinning assumption: given his outs, a starter's strikeouts are binomial with rate k′ and independent of runs.

| Cell | Pair (both "over") | Derivation | Prior ρ ± band |
|---|---|---|---|
| `SP+` pitcher | Starter K with his outs | k′ · SD(outs) / SD(K) = 0.31 × 4.4 / 2.49 | **+0.55**; use +0.50 ± 0.10 (more strikeouts cost more pitches) |
| `P-OPPTT` | Starter outs with opponent team total | (−0.50·4.4·2.3 − 0.25·4.4·1.8) / (4.4 × 3.05) | **−0.52** ± 0.10 |
| `P-OPPTT` | Starter K with opponent team total | 0.31 × (−5.06 − 1.98) / (2.49 × 3.05) | **−0.29** ± 0.10 |
| `GT` pitcher | Starter K with game total | Same numerator over 2.49 × 4.31 | **−0.20** ± 0.10 |
| `OP-PK-BH` | Starter K with one opposing batter's hits | Hook-aware: 0.31 × (−0.15·4.4·2.3 / 9) / (2.49 × 0.876) = −0.024. Fixed-BF bound: −2.4 × 0.22 × 0.215 / (2.49 × 0.876) = −0.052 | **−0.04** ± 0.04 |
| `OP-PO-BH` | Starter outs with one opposing batter's hits | (−0.15·4.4·2.3 / 9) / (4.4 × 0.876) | −0.04 ± 0.04 |
| `B-TT` | Batter hits with own team total | 0.67 × 0.767 × (1 + 8 × 0.04) / (0.876 × 3.05) | **+0.25** ± 0.10 |
| `B-TT` | Batter total bases with own team total | Same form with TB variance 2.88 | +0.30 ± 0.10 |
| `B-TT` | Batter home run with own team total | (1.40 × 0.122 + 0.03) / (0.35 × 3.05) | +0.19 ± 0.10 |
| `GT` batter | Batter hits with game total | 0.678 / (0.876 × 4.31) | +0.18 ± 0.10 |
| `TM-S` | Two teammates' hits | Assumed input | +0.04 ± 0.04 |
| `OP-TT` | Opposing team totals | R27809: independence beat positive dependence | 0.00 ± 0.05 |
| `OP-PK-PK` | Opposing starters' K | Shared umpire and weather only | +0.03 ± 0.05 [P] |
| `P-ML` | Starter outs with own team win | Leads lengthen the leash | +0.15 ± 0.10 [P] |

Reading:

- **The pair named in the brief, pitcher strikeouts against an opposing batter's hits, is real but small.** At ρ = −0.04 and p = 0.90 the joint moves by −0.15% (CLA-002 §1.2). It matters only in aggregate, for example a K over stacked with several opposing batters' overs.
- **The large cells involve the starter's length.** K with outs (+0.5), outs with opponent total (−0.5) and K with opponent total (−0.3) are the MLB equivalents of the NFL same-player cell (0.58). They are also larger than the CLA-002 Appendix C priors for MLB (+0.30 for same player; −0.10 for game total with pitcher K), which should be widened accordingly until estimates exist.
- In hit orientation: K over with opponent team-total **under** is +0.29; outs over with opponent team-total under is +0.52. A ticket holding a starter's over and the opposing lineup's NO legs is positively dependent, which raises its all-hit probability and raises co-miss risk across tickets (CLA-002 §9.3).

### 6.3 Estimation plan

1. **Panel.** `pair_panel` from box scores 2018–2026: about 41,400 starts and 372,000 batter-games [V], giving about 370,000 starter-by-opposing-batter pairs and about 41,000 starter-by-team-total pairs [C].
2. **Marginals first.** Each leg's predictive CDF comes from the walk-forward model for that fold. Raw over-bias alone fakes dependence (CLA-002 §6.1).
3. **Estimator E2** (continuous PIT, Kendall's τ, 20 randomisations) for count pairs; **E1** (binary composite likelihood) at the rungs actually traded, as the threshold-stability check.
4. **Cluster by game.** With about 21,000 games, the standard error on a pooled ρ is about 0.007–0.01 [C], so a cell of |ρ| ≥ 0.03 is detectable.
5. **Cells.** Pair type × stat pair × side combination, with home/away and starter-hand splits only where the parent cell passes. Shrink as in CLA-002 §6.2.
6. **Threshold stability matters more here than in other sports.** Dependence driven by early exits is tail dependence: a starter's K-over and outs-over both fail in an early exit. Fit each cell at central rungs and at the 0.85–0.95 rungs separately. If the high rungs show a larger ρ, carry the high-rung value for ladder legs and use the grouped-t stress (CLA-002 §5.3) for co-miss risk.
7. **Simulation cross-check.** The game simulation must reproduce the estimated cells within their confidence intervals before it is used as the physical joint. Where they disagree, the estimate governs and the simulation is recalibrated.
8. **Artifact.** An `mlb` block in the `parlay_corr_v2.json` format (CLA-002 §6.6) with `status` E, S or P per cell.

### 6.4 Team total and bullpen usage

Two different dependencies sit under this heading.

**Same game.** Bullpen outs are 27 (or 24, or more in extras) minus starter outs, so "bullpen usage" is the starter-length variable seen from the other side. A short start means more bullpen innings and, on average, more runs allowed by both. Hence the −0.52 prior between starter outs and the opponent's total. Checks to run on `pair_panel`:

- Opponent team total by starter outs bucket (≤ 9, 10–14, 15–17, 18+).
- Opponent runs after the starter leaves, by bullpen freshness tercile. This is the conditional the simulation needs for late-inning scoring.
- First-five total against full-game total given the starter's outs: the structural link between `KXMLBF5TOTAL` and `KXMLBTOTAL`.

**Across days.** Heavy bullpen use today lowers availability tomorrow. That is a marginal-mean effect on tomorrow's totals and on the starter's leash (the manager may push him further). It is handled by the bullpen-stock state and the freshness term in the hook hazard. It is not a cross-slate correlation, and FBQ-530 found no edge from a three-day fatigue index. Measured effect on outs was small: adding fatigue and hook features improved outs log loss by 0.2–0.3% (`REPORT.md:190`) [V].

### 6.5 Rules for tickets until cells are estimated [H]

1. One leg per game for MLB while its within-game cells are `P` (CLA-002 §6.5). Lift per cell family as §6.3 passes.
2. At most one leg per player; implication pairs banned at any time.
3. After estimation: a same-game pair is allowed only if the players differ and ρ_lo ≥ 0 in hit orientation (CLA-002 §9.2). Under the priors above this admits "starter over with opposing team-total under" and refuses "starter over with opposing batter over".
4. A game appears on at most one of the 10-, 15- and 20-pick (CLA-002 §9.3). An early exit by one starter can fail his K leg, his outs leg and the opposing batters' NO legs together.
5. Opposing starters' overs in one game: treat as independent for the joint, but count them toward the per-game cap.

## 7. Calibration, certification, gates and evaluation

### 7.1 Calibration cells

Cell = market family × side × line-distance bucket × decision window (lineup confirmed or not), as in `MODEL_BLUEPRINT.md:25` [V\*]. Platt per cell with hierarchical shrinkage (CLA-002 §4.3). Isotonic on one season is ruled out (§1.2). Add a league-level season-phase offset, refit weekly during the first six weeks, to absorb drifts like the 2026 fall in starter length (§4.1).

### 7.2 Certification and the tier gate

- **Certification** (blueprint rule): a bucket is certified when its out-of-sample Wilson lower bound is at least the claimed p minus 2 points with enough N. Independent legs needed for a 2-point half-width at 95% [C]: 1,537 at p = 0.80; 1,225 at 0.85; 864 at 0.90. Rungs of one start are not independent, so count starts or batter-games, not rungs. Historical supply is ample for K (about 4,940 starts a season) and batters (about 44,500 batter-games a season).
- **Tier gate bins.** The live gate needs `mlb|side|band` bins with at least 30 samples and 7 dates, and denies when a bin is missing [V\*]. Build them from the 2026 Kalshi settled markets joined to decision-time candles (`mlb_kalshi_legs_2026`). This is feasible before Opening Day for K, hits, TB, HR and H+R+RBI; thin for outs (2,369 markets from late June).
- **Caveat.** Those bins describe the 2026 ask regime. Label them as such and refresh from forward data after 30 slates.

### 7.3 Low-count NO audit for MLB (gating item for batter legs)

CoS-094 quarantines any low-count NO series that its spec does not list [V]. No `KXMLB*` series is listed, so NO-HR, NO 2+ hits, NO total-base rungs and probably high-rung NO strikeouts are banned from every ladder ticket and every ticket of 8 or more legs. §5.1 shows these are nearly all of MLB's 80%+ batter supply.

Task: repeat the CoS-094 audit method on 2026 Kalshi MLB NO legs (settled results with decision-time asks) for `KXMLBHR`, `KXMLBHIT`, `KXMLBTB`, `KXMLBHRR`, `KXMLBKS`, `KXMLBOUTS`, and propose a class per series (`QUARANTINE`, `CAPPED` with a minimum ask and spread, or unrestricted). The decision belongs to the owner of the spec. Until it is made, plan Opening Day ladders with MLB pitcher YES legs only.

### 7.4 Screens and gates

Screens follow CLA-006 §6.2: V1 history (beats the market-anchored constant-shape baseline on rung-ladder log score in two seasons), V2 Kalshi (beats the mid), V3 money (ask plus fee).

| Gate | Requirement | On failure |
|---|---|---|
| G0 data | All leak tests pass (§7.6); ≥ 99% of games mapped across Stats API, Odds API and Kalshi; restored data re-hashed | Fix before any metric |
| G1 marginal | Certified bucket per §7.2 on walk-forward history, with the selection shrink applied to the top-K population | Cell excluded from legs |
| G2 shape | M-ANC or M-SIM beats M-MKT's constant-shape ladder on V1, CI excluding 0 | Use the market ladder for that market |
| G3 venue | Not worse than the Kalshi mid on Brier by more than 1 se on the 2026 panel; `mlb` gate bins present | Shadow only |
| G4 joint | Same-game pair calibration: predicted against realised both-hit and both-miss by cell; ticket calibration ratio inside [0.85, 1.15] (CLA-002 §10.5 G2) | One leg per game stays |
| G5 operations | Deterministic re-run; a full slate in under 5 minutes; parity fixtures with the live gate; starter-scratch and lineup-change fixtures abstain | Not wired |
| G6 owner | Approved change sets for the recorder, runtime registry, gate tables and Kalshi mapping | Paper only |

"Parity before pitch 1" is defined as G0–G5 passed and G6 change sets approved, with legs entering as `SHADOW_PAPER` and moving to live through the closed-loop ledger. It does not mean a demonstrated edge.

### 7.5 Evaluation protocol

1. **Splits.** F1 fit 2019–2023; F2 tune 2024–2025; F3 test 2026. For the existing tree models, F2 and F3 outcomes are already exposed (A7) and results there are development evidence only.
2. **Clean confirmation, in order of availability:** (a) the Odds API 2026 closing-prop panel, one look, PREREG hashed before the pull (B4); (b) pair co-occurrence in 2026, not yet examined by any study read here; (c) spring-training shadow (plumbing only, not calibration); (d) 2027 regular season forward.
3. **Inference.** Game-clustered bootstrap, 2,000 seeded draws, with a date-clustered version beside it; both must exclude zero. One Benjamini–Hochberg family per module at q = 0.10. Register each confirmatory look in `research/model_continuous/LOOK_LEDGER.jsonl` (CLA-006 §4.3 L12).
4. **Power, stated in advance [C].** The 2026 Kalshi K sample gave a standard error of 0.8c per contract on about 2,460 rungs (`REPORT.md:77`). An edge under about 2c cannot be detected in one season. Forward detection of a 2-point hit-rate lift at p = 0.85 needs about 2,500 independent legs (CLA-006 §5.6), roughly five to six weeks of full slates at 15 pitcher legs a day.
5. **Fees.** Order-level centicent; cent-ceil reported beside it for comparison with the specialist's numbers.

### 7.6 Leak tests specific to MLB

| # | Test | Passes when |
|---|---|---|
| T1 | Weather vintage | Any weather feature without an issue time earlier than `decision_ts` is rejected |
| T2 | Umpire | Plate umpire is `unknown` unless a snapshot or the rotation rule supplies it before `decision_ts` |
| T3 | Lineup | Slot and confirmed-lineup features are null in the lineup-free arm; perturbing the realised lineup leaves that arm's forecast unchanged |
| T4 | Starter | Forecast keyed to the probable starter; a changed starter voids the leg in replay |
| T5 | Doubleheader | Game 1 statistics never appear in game 2 features; mapping by start order |
| T6 | Line anchor | Anchor snapshot time ≤ `decision_ts`; perturbing later quotes changes nothing |
| T7 | Season priors | Every league prior and park factor uses seasons before the target season |
| T8 | Candle timing | First Kalshi candle ending after `decision_ts` + latency |
| T9 | Scalar rows | Count reported per run; none dropped |
| T10 | Shortened and suspended games | Labelled; excluded from fits unless the venue's settlement rule is encoded |

## 8. Build schedule, December 2026 to March 2027

Tiers follow `research/claude_architect/README.md`: Freebuff for data pulls and backtests, OpenCode for implementation, Claude for audits at gates, Owner for approvals. Task ids are provisional (`M14-`); the queue owner assigns FBQ numbers. Every task: additive files only, no database, fixed seeds, tests under `tests/` with `tmp_path`, and a Freebuff prompt in the standard sections (Objective, Data and Fixed Split, Plan, Output Artifacts, Pass/Fail Gate, Hard Limits) [V\*].

Week numbering: T−12 is the week of Dec 27; Opening Day is Wednesday Mar 24. If Opening Day moves, keep the T-minus column.

### Stage A: unblock and rebuild (Dec 27 – Jan 10, T−12 to T−11)

| Id | Tier | Task | Acceptance test |
|---|---|---|---|
| M14-01 | Owner / Backup Bot | Restore `A_mlb_specialist_data` (4 parts) into `research/mlb_specialist/data/` | 531 files; sha256 match to the offload manifest; `write_manifest.py` totals match |
| M14-02 | Owner | Harvester: separate MLB run, 2026 first; extend the MLB prop list (B2, B3) after a one-event probe | Probe cost logged; `sport=mlb` directories exist; no key in any file or log |
| M14-03 | Claude + Freebuff | PREREG for the Odds API 2026 prop panel, hashed before M14-02 lands | Hash recorded in the look ledger with a timestamp earlier than the first MLB prop file |
| M14-04 | Freebuff | Re-aggregate raw Statcast from Drive into `pa_events` and `starter_exit`, one season at a time, deleting each raw part after use | Row counts within 0.5% of season pitch and PA totals; disk never under 5 GB free; TTO and pitch-count columns non-null ≥ 99% |
| M14-05 | Freebuff | Pull spring-training box scores 2018–2026 (`spring_starts`) and build `team_pa`, `sub_events`, `ump_assign` | Umpire rotation hit rate reported by series game number; team PA pmf by side reproduces §5.2 means within 0.05 |
| M14-06 | OpenCode | `mlb_engine/pit/`: time keys, as-of joins, leak tests T1–T10 | All ten tests pass on fixtures; the known leaks A1, A2, A4, A5 are each caught by a failing fixture before the fix |
| M14-07 | Freebuff | Rebuild starter and batter features with leaks fixed; re-run walk-forward; report the change | Log-loss change per target from removing observed weather and realised umpire, with game-clustered CI |
| M14-08 | Owner | Read Kalshi rules for each `KXMLB` series: scratched starter, no plate appearance, shortened and suspended games, voided parlay legs | Written settlement table; unknowns listed |

### Stage B: engine and distributions (Jan 11 – Feb 7, T−10 to T−7)

| Id | Tier | Task | Acceptance test |
|---|---|---|---|
| M14-09 | Freebuff | Hook hazard and early-exit model on `starter_exit`, walk-forward | Simulated outs pmf matches realised P(outs = 12, 15, 18) within 1.5 points per test season; P(outs ≤ 9) within 1 point; beats v3 outs log loss or ties within 1 se |
| M14-10 | Freebuff | PA outcome model (7 classes) with TTO, platoon, park, umpire terms | Per-class calibration within 1 point in each decile; K and BB by TTO reproduce league splits |
| M14-11 | OpenCode | Game simulation core: state machine, base-out transitions, bullpen stock, substitution, 200k draws | League simulation reproduces mean runs per team within 0.05, SD within 0.1, P(no bottom ninth) and extra-inning rate within 1 point; every implication in §6.1 holds exactly; same seed gives identical output |
| M14-12 | Freebuff | Pitcher ladders from the simulation: K, outs, walks, hits allowed, earned runs; arms M-GBM, M-SIM | Reproduce the §4.1 pooled ladders within 1 point at every rung on F2; survival table of §4.3 within 0.5 point |
| M14-13 | Freebuff | Batter ladders: hits, TB, HR, H+R+RBI by slot and side; HR environment fit with forecast and observed weather arms | Reproduce §5.1 base rates within 0.5 point; P(1+ hit) by slot spread reported against §5.2; observed-minus-forecast weather gap reported |
| M14-14 | Freebuff | Opening-week study: spring features on first and second starts, 2019–2026 | Calibration of K and outs rungs for those starts with and without the features; verdict logged either way |
| M14-15 | OpenCode | Odds API MLB contracts panel and Stats API mapping | ≥ 99% of 2026 regular-season games mapped; doubleheader fixture; one-sided quotes excluded from anchors |
| M14-16 | Freebuff | Market anchoring (M-ANC) and the V1 screen on the 2026 prop panel, per the PREREG | One look; constant-shape baseline included; result logged pass or fail |
| M14-17 | Claude | Audit at end of stage: leakage, look ledger, reproduction of §4 and §5 tables from code | Written sign-off or defect list |

### Stage C: dependence, calibration, gates (Feb 8 – Feb 28, T−6 to T−4)

| Id | Tier | Task | Acceptance test |
|---|---|---|---|
| M14-18 | Freebuff | `pair_panel` and cell estimates (E2, E1) with shrinkage; `mlb` block of `parlay_corr_v2.json` | Each cell of §6.2 reported with CI and status; central and high-rung fits both shown; no fold uses a later slate (assert) |
| M14-19 | Freebuff | Simulation against estimated cells | Simulated ρ inside the estimate's 90% interval for the five largest cells, or a recalibration note |
| M14-20 | Freebuff | Calibration cells, selection shrink, certification table `mlb:<MARKET>:<side>:<bucket>` | Wilson rule applied on starts or batter-games, not rungs; top-K hit minus mean p within 1 point for K = 10, 25 |
| M14-21 | Freebuff | `mlb_kalshi_legs_2026` and proposed `mlb\|side\|band` gate bins | Bins meet 30 samples and 7 dates; candle-timing test T8; counts by series and band |
| M14-22 | Freebuff | MLB low-count NO audit (§7.3) | Proposed class per series with hit minus ask by ask band and game-clustered CI |
| M14-23 | Freebuff | V2 and V3 screens against Kalshi 2026 for every arm | Brier and log loss against the mid; ask plus centicent fee ROI; both clusterings |
| M14-24 | OpenCode | Leg schema adapter, outs hook rule, implication ban list, per-game rules of §6.5 | Fixtures: TB 1+ with hits 1+ refused; over 14.5 chosen over 15.5 when both are in band; starter over with opposing batter over refused |
| M14-25 | OpenCode | `models/v2/mlb/` package to the v2 contract (`results.json`, `predict_daily.py`) as a proposed change set | Contract tests pass offline; nothing imported by the app |
| M14-26 | Claude | Gate review G0–G4 | Written verdict per market: live-eligible, shadow, or excluded |

### Stage D: capture, shadow, freeze (Mar 1 – Mar 24, T−3 to T−0)

| Id | Tier | Task | Acceptance test |
|---|---|---|---|
| M14-27 | OpenCode + Owner | Forward capture of starters, lineups, officials, forecasts (§2.4), as a separate process with a storage cap | Poll success ≥ 98% over 7 spring days; first-seen and final lineup timestamps present; recorder unaffected |
| M14-28 | Owner | Approve and apply change sets: Kalshi `SERIES` mlb block, runtime registry, gate bins, certification cells, correlation block, late-news sports, CoS-094 classes | Each applied as its own reviewed change; parity fixtures green |
| M14-29 | Freebuff | Spring-training shadow: full daily run on spring boards | 10 or more shadow days; every leg has `p_source`, decision time and inputs hash; scratch and lineup-change events abstain correctly |
| M14-30 | Freebuff | Dabble MLB stat map and line grid once the board posts | Every board stat mapped or explicitly refused |
| M14-31 | OpenCode | Daily pregame note generator (`research/mlb_specialist/<date>_pregame.md`) per `PLAN.md:106-115` | Fixture slate renders with fetch times and KEEP/SWAP/DROP per leg |
| M14-32 | Freebuff | Refit all models through 2026 plus spring features; freeze versions and hashes on Mar 21 | Frozen artifact list with sha256; re-run reproduces forecasts bit for bit |
| M14-33 | Claude | Pre-live audit: G5, leakage on the live path, fee convention, void handling | Sign-off or defect list by Mar 22 |
| M14-34 | Owner | Opening Day posture | Default: MLB legs `SHADOW_PAPER`; pitcher YES legs first; one leg per game; weekly recalibration for six weeks |

### Critical path and slack

- M14-01 → 04 → 09/10 → 11 → 12/13 → 18 → 20 → 26 → 28 is the critical chain. Slack is about one week in stage B.
- M14-02 and M14-03 are independent of the restore and should happen first; a late prop pull compresses M14-16 and M14-23.
- M14-27 cannot start before spring games exist and cannot be recovered afterwards.
- If the schedule slips, drop in this order: M-SIM marginals (keep the simulation for joints only), walks, outs on Kalshi, batter YES legs. Do not drop the leak fixes, the gate bins, the low-count NO audit or forward capture.

## 9. Decisions needed, risks, and what was not verified

**Owner decisions**

1. Restore the offloaded MLB data (M14-01) and keep it off the cold-offload list until April.
2. Harvester: a separate MLB run, 2026 first, with the extended prop list (B2, B3).
3. Classes for MLB low-count NO series (§7.3).
4. Whether `engine/sim.py` gets an explicit-pmf family or MLB joints stay inside the game simulation.
5. Opening Day posture (M14-34).
6. Mark `research/mlb_specialist/PLAN.md:20` and standing order 25 superseded on Odds API access.

**Risks**

| Risk | Effect | Mitigation |
|---|---|---|
| Work stoppage or a moved Opening Day [U] | Dates slide; spring capture window shrinks | T-minus schedule; keep stage A–C on calendar dates regardless |
| Phase-2 cap ends the harvest before MLB | No MLB lines or props; M14-16 and M14-23 have no data | B2 |
| 2027 differs from 2026 (starter length fell in 2026; challenge system; roster turnover) | Calibration drift in April | Season-phase offset, weekly refits, shadow-first posture |
| Outcomes for 2024–2026 already exposed | Optimistic historical scores | One-look price panel, forward confirmation |
| Kalshi ladder shape changes in 2027 | Gate bins stale; outs rungs may or may not reach 80% | Label bins as 2026 regime; refresh after 30 slates |
| Lineup and starter news is the market's main information | Adverse selection on early entries, as the maker study showed | Build only after confirmation snapshots; abstain on change |
| Statcast and Stats API are unofficial endpoints | Pulls can break | Cache once; polite rates; the specialist's resumable scripts |
| Disk | The Statcast re-aggregation needs about 0.9 GB transiently | One season at a time; 5 GB free-space guard already in the scripts |

**Not verified in this work**

- **No code was executed.** Python, jq, DuckDB and awk were all refused by the session's permission layer. Every [C] value is hand arithmetic from the inputs shown. `CLA-014_scripts/01_extract_base_rates.py` and `02_closed_form_checks.py` reproduce the tables in §4.1, §4.3, §4.4, §5.1, §5.2, §5.4 and §6.2; neither has been run.
- No MLB parquet was opened; none is on the box. Row counts come from the Dec 8 manifest in git, and the offload log reports more files (531) than that manifest lists.
- The assumed inputs in §6.2 (run and hit correlations with starter length, teammate correlation, run values) and the assumed tails in §4.1 (below 2 strikeouts, below 10 and above 21 outs).
- Every [U] item: Odds API market names for the proposed additions; the 2026 challenge system and its effect; the bargaining-agreement date; the extra-inning runner and designated-hitter rules for 2027; early-season pitch counts; whether a forecast-vintage weather archive exists.
- The sub-agent's file and line citations ([V\*]) were not re-opened.
- The credit estimates for sports ahead of MLB in phase 2 rest on assumed event counts. The mechanism (order, cap, single stop) is read from source.
- Kalshi settlement rules for MLB props, and whether a pitcher-walks series exists.
- The contents of `lowcount_no_thresholds.json`; whether `KXMLBKS` NO at high rungs counts as low-count under its definition.

## Appendix A: formulas

- Lineup slot: `PA_i = floor((T − i)/9) + 1`; `P(PA_i ≥ m) = P(T ≥ 9(m − 1) + i)`.
- At least one success: `P(X ≥ 1) = 1 − Σ_n P(PA = n)·(1 − r)^n`.
- Strikeouts given exposure: `P(K ≤ 1 | BF, k) = (1 − k)^BF + BF·k·(1 − k)^(BF − 1)`.
- Mean and second moment from a survival ladder: `E[X] = Σ_{k≥1} P(X ≥ k)`; `E[X²] = Σ_{k≥1} (2k − 1)·P(X ≥ k)`.
- Thinning: if `K | outs ~ Binomial(outs, k′)` then `Cov(K, Y) = k′·Cov(outs, Y)` for any Y independent of K given outs, and `Corr(K, outs) = k′·SD(outs)/SD(K)`.
- Hook robustness: `HR = P(first winning integer) − P(first losing integer)`.
- Wilson half-width target: `n ≥ p(1 − p)·(1.96/0.02)²`.

## Appendix B: reference values for acceptance tests [C, hand-computed]

| Quantity | Value | Tolerance |
|---|---:|---:|
| Pooled P(K ≥ 2), P(K ≥ 3), P(K ≥ 5), 2024–26 | 0.9143, 0.8090, 0.5119 | 0.002 |
| Pooled P(outs ≥ 12), ≥ 15, ≥ 16, ≥ 18, ≥ 19 | 0.8596, 0.6951, 0.5019, 0.3820, 0.1663 | 0.002 |
| Pooled P(outs = 12) + P(15) + P(18) | 0.4825 | 0.003 |
| P(K ≤ 1), BF = 22, k = 0.28 | 0.0069 | 0.0005 |
| P(K ≤ 1), BF = 8, k = 0.28 | 0.2969 | 0.001 |
| P(K ≤ 1), BF = 18, k = 0.215 | 0.0760 | 0.001 |
| P(K ≤ 1), BF = 22, k = 0.215 | 0.0342 | 0.001 |
| P(PA ≥ 5), slot 1 / 5 / 9, T ~ N(38.06, 4.3²) continuity-corrected | 0.642 / 0.285 / 0.067 | 0.005 |
| P(1+ hit), h = 0.22, slot 1 / 5 / 9 | 0.684 / 0.647 / 0.607 | 0.003 |
| P(HR ≥ 1), slot 3, q = 0.0225 / 0.030 / 0.0375 / 0.060 | 0.096 / 0.127 / 0.156 / 0.240 | 0.003 |
| Normal(15.4, 4.4) P(outs ≥ 15), ≥ 19 | 0.581, 0.240 | 0.005 |
| Corr(K, outs) under thinning | 0.55 | 0.02 |
| Corr(outs, opponent team total), Corr(K, opponent team total) on §6.2 inputs | −0.52, −0.29 | 0.02 |
| Legs for a 2-point Wilson half-width at p = 0.80 / 0.85 / 0.90 | 1,537 / 1,225 / 864 | 2 |

## Appendix C: files written by this brief

- `research/claude_architect/reports/CLA-014_mlb_opening_day_2027_blueprint.md` (this report).
- `research/claude_architect/reports/CLA-014_scripts/01_extract_base_rates.py`: reads the tracked result JSONs and prints the §4.1 and §5.1 tables. Not executed.
- `research/claude_architect/reports/CLA-014_scripts/02_closed_form_checks.py`: recomputes Appendix B. Not executed.
