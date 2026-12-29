# CLA-052: Live sharp-book steam scanner — architecture spec (Odds API 5M plan, paper/alert only)

- **Author:** Claude Architect (Worker 2), 2026-12-26 PT. Research and specification only.
- **Labels:** **[M]** measured in this run with `jq` on JSON/JSONL files; **[V]** read from a repo file; **[C]** computed here from [M]/[V] inputs or from stated formulas; **[E]** projection with stated assumptions; **[H]** design choice or hypothesis; **[U]** outside fact, not verified in this run.
- **What ran:** `jq`, `grep`, `cat`, `ls` only. `python3` was refused by the runner and the odds parquet is zstd-compressed, so no parquet was read. Web access is on the pipeline's deny list (`WebFetch`, `WebSearch`, `curl` and `wget` in `run_claude_architect.py:232-237`) and the one documentation fetch attempted in this run was refused, so no Odds API documentation was read and I did not route around the block; API billing rules are quoted from the repo's own audited note (`research/FREE_ODDS_SOURCES.md:225-243`) and marked [V], everything else about the API is [U] with a probe in §14.
- **Not touched:** no SQLite database, no production code, no daemon, no git state, no API call, no order of any kind.

## 0. Read this first

1. **Build it as a risk monitor for tickets, not as an edge finder.** Every earlier steam, sharp-gap and staleness study in the repo ended NO EDGE (CLA-006 §1.1 [V]). What this run adds is a measurement of why a monitor is still worth having: on 25,712 graded Kalshi legs, a leg whose Kalshi mid fell ≥ 5c between its first and last pregame quote hit **7.7 pp below its first price** in the 0.80–0.95 band (SE 3.3, 148 series-games) and within 0.8 pp of its last price. Moves are information, and the ticket view currently learns about them late (§1.1) [M].
2. **Per-leg alerts alone are useless on our tickets; roll up to the ticket.** About 12% of 0.80–0.95 legs fall ≥ 2c and another 12% rise ≥ 2c before tip [M]. On the 126-leg ticket placed today that is about 15 legs each way, and the ticket's implied win probability moves by roughly ±21% (one SD, relative) from re-pricing alone [C] (§1.2). The primary output is therefore a ticket sidecar carrying `Δln P`.
3. **Credits are not the constraint.** The full schedule costs about **1.62M credits a month at December peak, 32% of the 5M plan** [C] (§4). A 0.78M pilot profile fits beside the historical harvester this cycle. Featured lines cost 3 credits per call for a whole sport, so their cadence is bounded by how fast the feed refreshes, not by price.
4. **The feed's own age sets the latency floor.** In the one featured snapshot on disk, book quotes were 7 s (Pinnacle), 25 s (Circa), 34 s (BetOnline) and 138 s (DraftKings) old [M] (§1.4). Targets: book move → alert file p50 ≤ 45 s and p95 ≤ 120 s for game lines; p50 ≤ 90 s and p95 ≤ 180 s for props (§10).
5. **Detect on de-vigged probability at a fixed reference line, with a quorum of independent book families.** Steam = ≥ 3 families moving the same way by ≥ 1.0 pp (lines) or ≥ 1.5 pp (props) inside 5 or 10 minutes, at most one opposing, at least one sharp-tier book, and a consensus move ≥ 2.0 pp (§6). Raw line-point triggers are kept only as a labelled secondary.
6. **De-vig method barely matters for the alert and matters a lot for the level.** A raw favourite quote moving 0.85 → 0.88 at 6.5% hold is a +2.8, +3.0 or +3.2 pp move under proportional, additive or power de-vig. The same quote at 0.92 de-vigs to anything from 0.864 to 0.904 [C] (§5). Alerts use differences; levels are published with a method band.
7. **A main-line move shrinks on the way to our rungs.** A move worth 1 pp at the main line is worth 0.58 pp at an 85% rung, 0.44 pp at 90% and 0.26 pp at 95% [C] (§7.3). A one-point drop in a star's points line takes a 15+ floor from 90.9% to 88.5%.
8. **Paper-only is enforced structurally** (§2): the process holds no Kalshi credentials, issues HTTP GET to one host, imports nothing from placer or cash-out code, and its alert schema has no action field that names an order.
9. **History can validate the detector only at 5-minute resolution.** The historical endpoint is a 5-minute grid [M]. Stage V0–V2 replay answers "do flagged moves persist to the close and lead Kalshi"; latency and sub-5-minute behaviour need the forward shadow stage (§13).

---

## 1. Evidence measured for this spec

### 1.1 Kalshi's own pregame moves are fully informative [M]

Source: `research/forward_tracker/log.jsonl` (220,005 quote rows, all `src=live`) joined to `results.jsonl` (31,540 settled tickers). For each leg (ticker × side) I kept quotes before tip with bid-ask spread ≤ 5c, and took the first and the last. 30,933 legs had at least one such quote; 25,712 had two or more and a yes/no result, and those are the sample. The log covers 24 dates, Dec 2–26. Coverage: NBA points/rebounds/assists/threes, NCAAB moneyline/spread/total, NHL points. Mean gap between first and last quote is 9–15 hours; the last quote is on average 1.2–2.0 hours before tip. SEs are clustered by Kalshi event (series × game, which under-clusters slightly because two series of one game count as two clusters).

All legs:

| Move of mid, first → last | n legs | Clusters | First mid | Last mid | Hit rate | Hit − first (SE) | Hit − last (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Fell ≥ 5c | 612 | 326 | 0.733 | 0.661 | 0.675 | **−5.8 pp** (2.6) | +1.4 pp (2.6) |
| Fell 2–5c | 2,870 | 1,157 | 0.799 | 0.771 | 0.777 | **−2.2 pp** (1.0) | +0.5 pp (1.0) |
| Within ±2c | 18,411 | 2,038 | 0.848 | 0.849 | 0.852 | +0.4 pp (0.3) | +0.3 pp (0.3) |
| Rose 2–5c | 3,283 | 1,297 | 0.786 | 0.813 | 0.817 | **+3.1 pp** (0.8) | +0.4 pp (0.8) |
| Rose ≥ 5c | 536 | 332 | 0.708 | 0.779 | 0.789 | **+8.2 pp** (2.0) | +1.0 pp (2.0) |

Legs whose first mid was 0.80–0.95 (the band our tickets are built from):

| Move | n legs | Clusters | First mid | Last mid | Hit rate | Hit − first (SE) | Hit − last (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Fell ≥ 5c | 201 | 148 | 0.858 | 0.789 | 0.781 | **−7.7 pp** (3.3) | −0.8 pp (3.4) |
| Fell 2–5c | 1,489 | 804 | 0.872 | 0.845 | 0.844 | **−2.7 pp** (1.1) | −0.0 pp (1.1) |
| Within ±2c | 10,762 | 1,807 | 0.882 | 0.882 | 0.883 | +0.1 pp (0.4) | +0.1 pp (0.4) |
| Rose 2–5c | 1,579 | 884 | 0.864 | 0.890 | 0.894 | **+3.0 pp** (0.9) | +0.4 pp (0.9) |
| Rose ≥ 5c | 113 | 98 | 0.844 | 0.906 | 0.894 | **+5.0 pp** (2.9) | −1.2 pp (2.9) |

By sport, the fell-≥5c row reads: NBA n = 226, hit − first −3.0 pp (2.8), hit − last +4.7 pp (2.8); NCAAB n = 381, −7.8 pp (3.9) and −0.9 pp (3.9); NHL n = 5, too few to read.

Three readings:

- **The move is the message.** After a move, the leg's hit rate matches its last price, not its first. A ticket that still carries the first price as its probability is wrong by the size of the move.
- **Nothing is left over after the move.** Hit − last is inside one SE of zero in every band-level row. Buying the moved price earns nothing on this evidence; this agrees with model_continuous round 534 (fade or follow Kalshi's ≥ 3c moves: both lose [V]). The scanner must not be sold as an entry signal unless §13's lead test passes.
- **NBA props may over-react on large falls** (+4.7 pp against the last price, 1.7 SE, one of fifteen sport rows). It is a hypothesis for a forward test, not a finding.

Limits: these are Kalshi's own moves, not sportsbook steam. Whether sharp books move first is exactly the untested cell (CLA-006 §1.1) and is what §13 stage V2 measures. Legs with wide spreads at both ends are excluded, and `scalar` settlements are dropped.

### 1.2 What that means for a ticket [C]

Shares of 0.80–0.95 legs by move, from the table above (14,144 legs): fell ≥ 5c 1.4%, fell 2–5c 10.5%, rose 2–5c 11.2%, rose ≥ 5c 0.8%.

| Quantity | Value | Working |
|---|---:|---|
| Mean log re-pricing per leg, `E[ln(p_last / p_first)]` | −0.0006 | 0.0142 × (−0.0831) + 0.1053 × (−0.0315) + 0.1116 × 0.0298 + 0.0080 × 0.0713 |
| SD of log re-pricing per leg | 0.0185 | square root of the same shares × squared log moves |
| 126-leg ticket (`D26_PROT_1000X`, `data/real_kalshi_combos.jsonl` [M]): expected legs falling ≥ 2c | 15 | 126 × 0.1195 |
| Same ticket: expected legs falling ≥ 5c | 1.8 | 126 × 0.0142 |
| Same ticket: SD of `Δln P(ticket)` from re-pricing | ±0.21 | 0.0185 × √126, legs treated as independent |
| 10-leg ticket: SD of `Δln P` | ±0.058 | 0.0185 × √10 |

Same-game legs move together, so the true ticket SD is larger than the independent figure. Consequences for the design: a per-leg alert stream on a long ticket is noise (about 30 legs alert on a 126-leg ticket), offsetting moves must be netted, and the alert that matters is the ticket's net `Δln P` with the handful of legs that drive it.

### 1.3 How often books move together: one NBA game, four snapshots [M]

Source: raw probe responses in `data/odds_api_historical/_probes/` for ATL–OKC, 2026-12-20 (tip 00:10Z): snapshots at 12:05Z, 18:05Z, 22:05Z and 00:00Z (T-12h, T-6h, T-2h, T-10m). Two-sided main-line player props in four markets (points, rebounds, assists, threes), nine US-region books. For each book × player × market present in two consecutive snapshots I computed the change in proportional no-vig Over probability restated at the earlier line, `Δq = Δp_nv + slope × Δline`, with slopes of 5.3 pp per point, 12.5 pp per rebound, 16 pp per assist and 30 pp per three ([P] values from CLA-006 §5.3 and the same normal approximation).

| Interval | Matched quotes | Line changed | Median abs Δq | p90 abs Δq | Share ≥ 3 pp | Share ≥ 5 pp |
|---|---:|---:|---:|---:|---:|---:|
| T-12h → T-6h | 160 | 12 (7.5%) | 0.62 pp | 2.5 pp | 6.3% | 1.9% |
| T-6h → T-2h | 276 | 32 (11.6%) | 0.81 pp | 2.5 pp | 8.7% | 4.0% |
| T-2h → T-10m | 300 | 36 (12.0%) | 0.53 pp | 3.8 pp | 13.3% | 6.0% |

Player-markets (a player × stat quoted by ≥ 4 books) in which ≥ 3 books moved ≥ 1.5 pp the same way with at most one book opposing:

| Interval | Player-markets with ≥ 4 books | Coordinated (≥ 3 books) | of which median move ≥ 3 pp | Coordinated (≥ 4 books) |
|---|---:|---:|---:|---:|
| T-12h → T-6h | 36 | 5 | 2 | 0 |
| T-6h → T-2h | 42 | 8 | 1 | 4 |
| T-2h → T-10m | 42 | 10 | 3 | 7 |

The three large late moves were one rebounds line where all 8 books moved (median +12.5 pp, a full rebound, the signature of a lineup change), the star's points line (6 of 7 books up, median +4.4 pp, about +0.8 points, matching CLA-041 finding 6), and a bench player's rebounds (5 of 6 up, +4.0 pp).

Reading: in the last two hours of one game, about 7% of player-markets saw a coordinated move of ≥ 3 pp and a quarter saw some coordinated drift. With 6.5 NBA games a day (78 events in 12 days [V]) that is on the order of 20 genuine prop steam events a day in the final two hours [E, n = 1 game]. Single-book noise is small (median under 1 pp over several hours), which is what makes a quorum rule workable. Mean two-sided prop hold at T-10m ran from 6.1% (FanDuel) to 7.5% (BetRivers); Circa 6.3% on 13 quotes, BetOnline 6.4% on 42 [M].

### 1.4 Feed age by book [M]

`probe_nba_game.json`, snapshot 22:55:36Z, 7 pregame NBA events. `bookmakers[].last_update` was identical across all 7 events for each book, so it is the time of the feed's last sweep of that book, not the time the book last changed a price.

| Book | Age at snapshot | Book | Age at snapshot |
|---|---:|---|---:|
| pinnacle | 7 s | betrivers | 42 s |
| williamhill_us (Caesars) | 15 s | fanatics | 42 s |
| fanduel | 17 s | bovada | 63 s |
| lowvig | 17 s | betmgm | 83 s |
| circasports | 25 s | draftkings | 138 s |
| betonlineag | 34 s | matchbook / betfair_ex_eu | 6 s / 15 s |

One snapshot gives one draw per book, so it bounds each sweep cycle from below (DraftKings' cycle is at least 138 s) and no more. Two design consequences: staleness limits must be per book, relative to that book's measured cycle; and an apparent "Pinnacle moved first" inside two or three minutes can be sweep order rather than information (CLA-008 S10 [V]). The historical grid is 5 minutes: the probe's `previous_timestamp`, `timestamp` and `next_timestamp` are 22:50:37Z, 22:55:36Z and 23:00:36Z [M].

### 1.5 Priors that bound what may be claimed [V]

| Prior | Source | Constraint on this design |
|---|---|---|
| FBQ-234, FBQ-344, FBQ-533: steam into alt rungs, stale asks, early sharp steam → all NO EDGE | CLA-006 §1.1 | No entry signal without a new pre-registered test |
| R16, R17: where Kalshi and a book anchor disagree, Kalshi was right more often | `NEGATIVE_RESULTS.md:3468-3486` | A book-derived level never overrides a fresh Kalshi mid; it adds a time-stamped change |
| FBQ-443: median first Kalshi reaction to news 3.1 min, on an hourly quote log | `MASTER_FINDINGS.md:3345-3349` | The usable lead, if any, is a few minutes. Latency targets in §10 are set against that |
| Break-even move ≈ 2.7 pp at an 85c rung (fee + half-spread + 1c) | CLA-006 §5.3 | Leg severity bands in §6.4 straddle this number |
| Kalshi ask over-prices 0.80–0.95 legs by 0.8–1.0 pp before fee | CLA-008 §1 | A leg that steams against us starts from a negative base, so `against` alerts rank above `for` |

---

## 2. Scope and safety envelope

**Does:** poll The Odds API on a schedule, store quotes, detect coordinated multi-book moves, translate them to changes in probability for Kalshi legs on a read-only watchlist, and write JSON alert files.

**Never does:** place, amend, cancel or cash out anything; request an RFQ; write to any production path or database; restart or signal another process.

Enforcement is structural, not a promise in a docstring [H]:

| Guard | Mechanism | Test |
|---|---|---|
| No trading credentials | The process environment contains one secret, the Odds API key, read from a file the unit names; it is started with an explicit clean environment | Start-up aborts if any variable name matches `KALSHI|PRIVATE|RSA|DABBLE` |
| One outbound host, one verb | A single `http_get()` wrapper with host allow-list `api.the-odds-api.com`; no other HTTP client is imported | Static test: no `requests.post|put|delete|patch`, no `websocket`, no other host literal in the package |
| No reach into trading code | The package imports only the standard library, `pyarrow`, `duckdb` (in-memory) and itself | Static test: import graph contains no module matching `placer|cashout|order|rfq|preplacement|recorder` |
| No database access | Inputs are JSONL/JSON files opened read-only; outputs are files under its own tree | Static test: no `sqlite3` import, no path ending `.db`, `-wal`, `-shm` |
| Alerts cannot be read as orders | Schema has `paper_only: true` (constant) and `advisory` from a closed list: `INFO`, `REVIEW_TICKET`, `REPRICE_TICKET`, `EXCLUDE_FROM_CANDIDATES`. No field names a quantity, price to trade, or order verb | JSON-schema test rejects any other value |
| Key hygiene | URLs are never logged (they carry the key); the ledger stores endpoint name and parameters without the key | Grep of all outputs for the key prefix in CI, as `odds_hist` already does [V] |

A downstream consumer that wants to act on an alert is a separate, owner-approved change to the gate (CLA-006 gate G5); nothing in this spec provides it.

---

## 3. Architecture

```
                 schedule (per sport tier)          budget governor (ledger + response headers)
                          │                                   │
events (free) ──► poller ─┴─► raw response ─► normaliser ─► quote store (change-only parquet)
                                                  │              │
                                                  ▼              ▼
                                           fair builder     poll_log (heartbeat)
                                     (de-vig, reference line,
                                      family consensus)
                                                  │
                                                  ▼
                                           steam detector ──► steam_event
                                                  │
        watchlist (read-only JSON) ──► leg mapper (event xref, market map, rung transfer)
                                                  │
                                                  ▼
                                      ticket roll-up (Δln P, drivers)
                                                  │
                                                  ▼
                              alert writer ─► alerts/*.json, tickets/*.steam.json, heartbeat.json
```

**Placement [H].** New package `research/steam_scanner/` with `poll/`, `fair/`, `detect/`, `map/`, `alert/`, `replay/`, and a git-ignored `out/`. It realises tables `odds_quote`, `poll_log`, `sharp_fair` and `steam_event` from CLA-006 §4.2 without change. One process, one lock file, supervised by its own unit; it shares nothing with the recorder, the watchdog or `:8787`.

**One detector, two clocks.** `detect()` is a pure function of a time-ordered stream of normalised quotes. Live mode feeds it poll results; replay mode feeds it historical snapshots with `available_ts = snapshot_ts + latency`. Validation therefore exercises the code that runs live.

**Book set (one billing group of ten) [H].** `pinnacle, circasports, betonlineag, lowvig, draftkings, fanduel, betmgm, williamhill_us, betrivers, fanatics`. Ten named books bill as one region and `bookmakers` overrides `regions` (`FREE_ODDS_SOURCES.md:241` [V]). Bovada is dropped: 4 prop quotes in the probe game and a 63 s age [M]. BookMaker is not served (CLA-008 S3 [V]).

| Tier | Books | Role |
|---|---|---|
| Sharp | `pinnacle`; `circasports`; `betonlineag` + `lowvig` | At least one must be among the movers. `betonlineag` and `lowvig` count as **one family** (same operator [U]) |
| Retail | `draftkings`; `fanduel`; `betmgm`; `williamhill_us`; `betrivers`; `fanatics` | Each its own family. Confirm and add quorum; never substitute for a missing sharp book on game lines |

Pinnacle is absent from every prop and ladder file on disk because those were pulled with `regions=us` (CLA-008 S2 [V]). Whether naming it returns Pinnacle props live is [U] (probe P2). Until shown, the sharp tier for props is Circa and the BetOnline family, and the prop quorum has an any-four-families alternative (§6.2).

---

## 4. Polling schedule and credit budget

### 4.1 Billing rules used [V unless marked]

| Call | Cost | Source |
|---|---|---|
| `/v4/sports/{sport}/odds` (all events of a sport) | markets × region groups = **3** for `h2h,spreads,totals` with ten named books | `FREE_ODDS_SOURCES.md:241` |
| `/v4/sports/{sport}/events/{id}/odds` | unique markets **returned** × region groups; a market nobody quotes is free | `FREE_ODDS_SOURCES.md:241`; harvester header comment `:17-18` (stated there for the historical variant) |
| `/v4/sports/{sport}/events` | free | `:241` |
| Prop refresh | "additional markets" update about once a minute | `:243` |
| Throttle | 30 calls/s documented; the design peaks under 1 call/s | `:243` |

### 4.2 Schedule

Featured lines, per sport, one bulk call covers every listed event, live ones included:

| State of the sport's slate | Cadence | Hours per game day [E] | Calls |
|---|---|---:|---:|
| Hot: any event inside T-90m, or any watched event live | 30 s | 6 | 720 |
| Active: any event inside T-6h, or live | 60 s | 8 | 480 |
| Idle: events within 24 h, none inside T-6h | 5 min | 10 | 120 |
| **Game day total** | | | **1,320 calls = 3,960 credits** |
| No-game day (NFL, NCAAF) | 5 min all day | 24 | 288 calls = 864 credits |

The 30 s tier is adaptive: if under 20% of polls in a rolling hour show a new `last_update` for any sharp-tier book, the hot cadence falls back to 60 s; the measurement goes in the heartbeat.

Props and ladders, per event. Bundle A is main props (steam detection); bundle B is alternate ladders and team totals (direct prices at our rungs). Market keys marked † are not in the harvester's lists or the probes and need probe P4.

| Sport | Bundle A (credits) | Bundle B (credits) |
|---|---|---|
| NBA | `player_points, player_rebounds, player_assists, player_threes, player_points_rebounds_assists` (5) | `player_points_alternate, player_rebounds_alternate, player_assists_alternate, player_threes_alternate, alternate_spreads, alternate_totals, team_totals`† (7) |
| NHL | `player_points, player_goals, player_assists` (3) | `alternate_spreads, alternate_totals, team_totals`†, `player_points_alternate`† (4) |
| NFL | `player_pass_yds, player_rush_yds, player_reception_yds, player_receptions, player_pass_tds, player_anytime_td, player_pass_completions`† (7) | `player_pass_yds_alternate, player_rush_yds_alternate, player_reception_yds_alternate, player_receptions_alternate, alternate_spreads, alternate_totals, team_totals`† (7) |
| NCAAB | none by default (Kalshi lists game markets only) | `alternate_spreads, alternate_totals` (2) |
| NCAAF | `player_pass_yds, player_rush_yds, player_reception_yds` (3) | `alternate_spreads, alternate_totals` (2) |

| Window | NBA / NHL | NFL / NCAAF | NCAAB |
|---|---|---|---|
| T-72h → T-24h | – | A + B hourly (48 polls) | – |
| T-24h → T-6h | A + B every 30 min (36 polls) | same (36) | B every 30 min from T-12h to T-3h (18) |
| T-6h → T-90m | A every 5 min (54), B every 15 min (18) | same | B every 5 min, T-3h → T-30m (30) |
| T-90m → start | A every 60 s (90), B every 5 min (18) | same | B every 60 s, T-30m → tip (30) |
| In play (events with a watched leg only) | B every 2 min | B every 2 min | B every 2 min |
| Burst (on a steam event touching a watched leg) | A + B every 20 s for 5 min (15 polls, about 180 credits), at most 40 a day | | |

### 4.3 Credits per event, per day and per month [C]

Event counts: NBA 78 and NHL 65 events in the 12 days Dec 15–26, NCAAB 373 (manifest Phase 1 [V]); NFL 69 games and NCAAF 40 a month (CLA-006 §5.1 [V]). The NHL count spans the Christmas break and is low for a normal month.

| Sport | Credits per event (pregame) | Events per month | Props + ladders per month | In-play ladders per month [E] |
|---|---:|---:|---:|---:|
| NBA | 1,404 | 195 | 273,780 | 63,000 (120 watched games × 525) |
| NHL | 828 | 163 | 134,550 | 27,000 (90 × 300) |
| NFL | 2,436 | 69 | 168,084 | 26,880 (40 × 672) |
| NCAAB | 156 | 933 | 145,470 | 18,000 (150 × 120) |
| NCAAF | 924 | 40 | 36,960 | 4,200 (20 × 210) |
| **Total** | | | **758,844** | **139,080** |

| Line | Credits per month |
|---|---:|
| Featured lines: 122 game sport-days × 3,960 + 28 idle sport-days × 864 | 507,312 |
| Props and ladders, pregame | 758,844 |
| In-play ladders on watched events | 139,080 |
| Burst allowance (cap, 40 a day × 180) | 216,000 |
| **Full profile, December peak** | **1,621,236 (32.4% of 5M)** |

Typical game-day spend by sport, featured included:

| Sport-day | Credits | Composition |
|---|---:|---|
| NBA, 6.5 games | 15,186 | 3,960 + 6.5 × 1,404 + 4 watched live × 525 |
| NHL, 5.4 games | 9,331 | 3,960 + 5.4 × 828 + 3 × 300 |
| NCAAB, 31 games | 9,412 | 3,960 + 31.1 × 156 + 5 × 120 |
| NFL Sunday, 13 games | 24,372 | 3,960 + 13 × 1,260 (same-day windows only) + 6 × 672; the earlier week adds 1,176 per game |
| NCAAF bowl day, 3 games | 5,682 | 3,960 + 3 × 504 + 1 × 210 |

**Pilot profile [C]:** featured at 60 s for 14 h plus 5 min for 10 h (2,880 a day; 375,552 a month) and full NBA + NHL props (408,330) = **783,882 a month**, close to CLA-006's 0.72M estimate. Use it for the shadow stage and for any cycle in which the historical harvester is still drawing on the key.

### 4.4 Budget governor [H]

State this cycle [V, manifest 14:49 PT]: 463,764 spent by the harvester, 4,535,613 remaining, harvester ceiling 2.4M and floor 1.5M. Full profile plus the harvester ceiling plus CLA-008's follow-up pulls (1.36M) would be 5.38M, over the plan. So the scanner gets its own cap and yields first.

| Rule | Value |
|---|---|
| Scanner monthly cap | 2.0M full profile, 0.8M pilot |
| Daily allowance | `min(80,000, 1.25 × remaining scanner cap / days left in cycle)` |
| Reserve before each call | worst-case cost (markets requested × 1) is reserved in the ledger; the call is skipped if the reserve would breach the daily allowance |
| Reconcile after each call | ledger is corrected to `x-requests-last`; a ledger vs `x-requests-used` drift over 2% in an hour stops every tier except featured and raises `BUDGET_DRIFT` |
| Shedding order when the day runs hot | bursts → in-play ladders → bundle B cadence halves → bundle A pre-T-90m cadence halves → props only for events with a watched leg. Featured polling is never shed |
| Shared floor | when the API reports under 500K remaining, props stop; under 250K the scanner stops entirely and writes `HALT_CREDITS` |
| Demand gating | bundle A at 60 s and all of bundle C (`player_steals`, `player_blocks`†, period markets†) run only for events that hold a watched leg in that family |

Cycle reset date and whether unused credits roll over are [U]; the governor reads the cycle start from config and never infers it.

---

## 5. Normalisation and de-vig

### 5.1 Normal form

One row per book × event × market × participant × line × side: `decimal_price`, `provider_ts` (the market's `last_update`), `received_ts`, `poll_id`, `state ∈ {open, missing, suspended}`. Stored on change only, with `poll_log` as the heartbeat so "unchanged" and "not polled" stay distinguishable (CLA-006 §4.2). A market present in the previous poll and absent now is written as `missing`; its last price is never carried forward as current.

### 5.2 Methods and what each is used for [C][H]

Fair probability of the favourite side from a two-way quote with raw implied `q_f` and hold `h`:

| Raw `q_f` | Hold | Proportional | Additive | Logit shift | Power |
|---:|---:|---:|---:|---:|---:|
| 0.55 | 6.5% | 0.516 | 0.518 | 0.518 | 0.518 |
| 0.70 | 6.5% | 0.657 | 0.668 | 0.668 | 0.673 |
| 0.85 | 2.5% | 0.829 | 0.838 | 0.838 | 0.842 |
| 0.85 | 6.5% | 0.798 | 0.818 | 0.820 | 0.829 |
| 0.92 | 2.5% | 0.898 | 0.908 | 0.908 | 0.913 |
| 0.92 | 6.5% | 0.864 | 0.888 | 0.892 | 0.904 |
| 0.95 | 6.5% | 0.892 | 0.918 | 0.924 | 0.937 |

The same quote moving from raw 0.85 to 0.88 at 6.5% hold: +2.82 pp proportional, +3.00 pp additive, +3.17 pp power.

- **Levels disagree by up to 4.0 pp at a 92% rung with prop-sized hold, and by 1.6 pp with Pinnacle-sized hold.** That is CLA-041 finding 4 reproduced from first principles.
- **Changes agree to within about 0.35 pp on a 3 pp move.** Steam detection runs on changes, so method error largely cancels.

Rules:

1. **Detection uses proportional de-vig**, per book, per market. It is the repo's convention (CLA-006 §5.2, CLA-008 §5.3) and its error cancels in differences.
2. **Published levels carry a band:** `p_fair` (proportional), `p_fair_hi` (power) and `devig_method`. Proportional is the low end for the favourite side, which is the side we hold on almost every leg, and FBQ-697 found deep-rung favourites over-priced even after de-vig [V]. Using the low end is the conservative reading until CLA-008's calibration study (q04) picks a method on outcomes.
3. **One-sided ladders** (many alternate prop rungs list only Over): `p ≈ q / (1 + h_ref)` where `h_ref` is that book's hold on the two-sided main market of the same player and stat. Tagged `one_sided_scaled`; valid for changes, not for levels.
4. **Consensus** is the median of family-level fair values (one value per family; within the BetOnline family, the fresher quote). The median ignores a single stale or shaded book, which is the common artefact (BetMGM stood 3.9 pp off an eleven-book cluster in CLA-008 §3.2 [V]).
5. **Reject** a book's quote for quorum purposes when its age exceeds `max(120 s, 2 × that book's measured sweep cycle)` in the hot window or 300 s earlier, when the market is `missing` or `suspended`, or when the event maps ambiguously.

### 5.3 Reference line

Books sit on different lines, and near pick'em a raw line gap misleads (DraftKings ATL −1.5 against Pinnacle ATL +1.0 with no-vig moneylines 0.09 pp apart, CLA-008 §3.2 [V]). Every quote is restated at a per-market reference line `L0`, the consensus line when tracking of that market began:

```
q_b(t) = p_nv_b(t) + slope(market, L0) × (line_b(t) − L0)      # probability of the Over / favourite side at L0
```

`slope` comes from the sport's distribution model: empirical margin and total PMFs for game lines (key-number aware for football, CLA-002 §4.7), negative binomial for counting props, Poisson/Skellam for hockey goals (CLA-006 §5.4). Where a bundle B ladder is on hand, the book's own ladder gives the slope directly and no model is needed.

---

## 6. Move detection

### 6.1 Definitions

- **Tick:** a change in `q_b` between two polls of one book. Sign is positive when the Over / favourite side gets more likely.
- **Window `W`:** 5 minutes for featured markets, 10 minutes for props (prop quotes refresh about once a minute and books are swept at different times, §1.4).
- **Book move:** `|q_b(now) − q_b(earliest fresh quote within W)| ≥ θ_book`.
- **Family move:** any member book moved; direction of the largest.

### 6.2 Steam rule [H defaults, calibrated in §13 V0]

A steam event fires for (event, market, participant) when all hold inside one window:

| Condition | Featured (h2h, spreads, totals) | Props and ladders |
|---|---|---|
| Per-book threshold `θ_book` | 1.0 pp | 1.5 pp |
| Families moving the same way, `K` | ≥ 3 | ≥ 3 |
| Sharp-tier requirement | ≥ 1 of Pinnacle, Circa, BetOnline family among the movers | ≥ 1 of Circa, BetOnline family (Pinnacle once probe P2 passes), **or** ≥ 4 families of any tier |
| Families moving the other way | ≤ 1 | ≤ 1 |
| Families quoting fresh | ≥ 4 | ≥ 4 |
| Consensus move, median over all fresh families (movers and non-movers) | ≥ 2.0 pp | ≥ 2.0 pp |

Severity from the consensus move at the reference line: **S1** 2.0–3.5 pp, **S2** 3.5–6.0 pp, **S3** ≥ 6.0 pp.

Why these numbers:

- Single-book drift is small: median 0.5–0.8 pp over 2 to 6 hours, p90 2.5–3.8 pp (§1.3 [M]). A 1.5 pp move inside ten minutes is well outside it.
- If a book makes an unprompted ≥ 1.5 pp move in a given direction in a given 10-minute window with probability π, three or more of seven independent families do so with probability 0.026% at π = 2% and 0.38% at π = 5%; four or more with 0.0005% and 0.019% [C]. The NBA hot window has about 43 player-markets × 6.5 games × 9 windows ≈ 2,500 market-windows a day, so, counting both directions, K = 3 alone gives about one chance alarm a day at π = 2% and about nineteen at π = 5%; the consensus-median condition (which needs at least four of seven fresh families to have moved ≥ 2 pp) brings the 5% case down to about one a day and the 2% case to one a month. π is not measured yet: §1.3's windows are hours long, and the first thing V0 does is measure π per 5-minute step.
- The consensus condition also stops a quorum of small moves from reporting a large one.

Secondary rule, reported separately and never used for severity: a raw line change of ≥ 1.0 point (spread, total) or ≥ 0.5 goal at ≥ 3 families. It is the rule in the original brief for CLA-006 and is worth less than a rung's break-even in most sports (CLA-006 §5.3).

### 6.3 Hygiene

| Case | Handling |
|---|---|
| Market reopens after `missing`/`suspended` | First quote after reopening sets a new baseline; any move across the gap is labelled `kind=reopen` and does not count toward the quorum |
| Reversal | If the consensus gives back ≥ 50% of the move within 15 minutes, the alert is amended with `reverted=true`; reversal rate is a tracked metric |
| Repeat fire | One alert per (event, market, participant, direction) per 30 minutes; a higher severity inside that time updates the same alert id |
| Event goes in play | Baselines reset at start; in-play alerts carry `phase=live` and use featured markets and bundle B only |
| `commence_time` revised by the API (CLA-008 S9) | Windows follow the latest value; the change is logged |
| Alert storm: > 30 alerts in 5 minutes in one sport | Collapsed into one `STORM` record listing the markets; usually a feed artefact, occasionally major news. Burst polling is suspended while it lasts |

### 6.4 Leg and ticket thresholds [H]

Leg probability change `Δp_leg` is the consensus move carried to the leg's rung (§7.3), signed toward our side.

| Level | Leg rule | Ticket rule (`Δln P` since ticket baseline) |
|---|---|---|
| `INFO` | abs `Δp_leg` ≥ 1.0 pp | abs ≥ 0.05 |
| `WARN` | ≥ 2.0 pp | ≤ −0.10, or ≥ +0.10 flagged `for` |
| `CRITICAL` | ≥ 4.0 pp, or any S3 event on a watched leg | ≤ −0.25 |

2.0 and 4.0 pp bracket the 2.7 pp break-even (§1.5). Ticket alerts also carry `z = Δln P / (0.0185 × √n_legs)` (§1.2 [C]) so long and short tickets are comparable.

Two alert kinds, because §1.1 shows cumulative moves matter as much as fast ones:

- **`STEAM`**: the windowed rule in §6.2.
- **`DRIFT`**: cumulative `Δp_leg` since the leg entered the watchlist reaches 3 pp without any single window firing.

---

## 7. Mapping sportsbook markets to Kalshi legs

### 7.1 Event cross-reference

`events_xref` (CLA-006 §4.2): Odds API `event_id` ⇄ Kalshi event ticker. Key = sport, `slate_date_et`, normalised away and home team. Kalshi tickers encode date and team codes (`26DEC26DETCHI`), and tracker rows carry full names (`teams: "California Baptist@UC San Diego"`) and an ESPN `game_id` [M]. NBA, NHL and NFL use fixed code tables; NCAAB and NCAAF need an alias table and will be the source of most misses.

Fail closed: an event that maps to zero or to more than one counterpart is `unmapped` or `ambiguous`, produces no leg alerts, and is listed in the coverage sidecar. Gate: ≥ 95% of watched Kalshi events mapped per sport (CLA-006 G0).

### 7.2 Market map

Kalshi series below are the ones present on real tickets (last 600 rows of `data/real_kalshi_combos.jsonl` [M]); semantics come from the leg titles. Odds API keys are [V] when they appear in the harvester's market lists, a probe response or the repo's market note (`FREE_ODDS_SOURCES.md:243`, which supplies `player_points_rebounds_assists` and `player_steals`); † when unverified.

| Kalshi series (`…PROT` variants map identically) | Title form | Leg event | Odds API main market | Ladder market |
|---|---|---|---|---|
| `KXNBAPTS`, `KXNBAREB`, `KXNBAAST`, `KXNBA3PT` | "Player: N+ points" | `X ≥ N` | `player_points`, `player_rebounds`, `player_assists`, `player_threes` | the four `_alternate` markets |
| `KXNBAPRA` | "N+ combined points, rebounds, and assists" | `X ≥ N` | `player_points_rebounds_assists` | `…_alternate`† |
| `KXNBASTL`, `KXNBABLK`, `KXNBASTOCK` | "N+ steals" | `X ≥ N` | `player_steals`, `player_blocks`†, `player_blocks_steals`† | – |
| `KXNBAGAME`, `KXNHLGAME`, `KXNFLGAME`, `KXNCAAMBGAME`, `KXNCAAFGAME` | "Team wins" | team wins | `h2h` | – |
| `KXNBASPREAD`, `KXNFLSPREAD`, `KXNCAAMBSPREAD`, `KXNCAAFSPREAD`, `KXNHLSPREAD` | "Team wins by over 14.5" (`-OKC15`) | margin > N − 0.5 | `spreads` | `alternate_spreads` |
| `KXNBATOTAL`, `KXNFLTOTAL`, `KXNCAAMBTOTAL`, `KXNHLTOTAL` | "Over 259.5 points scored" (`-260`) | total > N − 0.5 | `totals` | `alternate_totals` |
| `KXNBATEAMTOTAL`, `KXNFLTEAMTOTAL` | "Team over 95.5 points" (`-OKC96`) | team total > N − 0.5 | `team_totals`† | `alternate_team_totals`† |
| `KXNBA1HSPREAD`, `KXNBA1HTOTAL`, `KXNBA1QSPREAD`, `KXNBA1QTOTAL` | period lines | as above, period | `spreads_h1`†, `totals_h1`†, `spreads_q1`†, `totals_q1`† | – |
| `KXNHLPTS`, `KXNHLAST`, `KXNHLGOAL` | "N+ points" | `X ≥ N` | `player_points`, `player_assists`, `player_goals` | `player_points_alternate`† (not pulled to date, CLA-043 [V]) |
| `KXNFLRECYDS`, `KXNFLRSHYDS`, `KXNFLPASSYDS`, `KXNFLREC` | "N+ receiving yards" | `X ≥ N` | `player_reception_yds`, `player_rush_yds`, `player_pass_yds`, `player_receptions` | the four `_alternate` markets |
| `KXNFLPASSTDS`, `KXNFLPASSCOMP` | "N+ passing touchdowns" | `X ≥ N` | `player_pass_tds`, `player_pass_completions`† | – |
| `KXNFLTD` | "1+ touchdowns" | scores a TD | `player_anytime_td` (one-sided) | – |

Rules:

- **Threshold.** "N+" on Kalshi is `X ≥ N`, which is the book's Over at `N − 0.5`. For integer book lines (Pinnacle posts whole numbers) the push mass is split by the distribution model, not ignored.
- **Side.** A NO leg is the complement; `against` and `for` are computed after the flip.
- **Player identity.** Join on normalised name + team + event, using the `player` field the ticket carries, never by parsing the ticker's player token. No match or two matches → unmapped.
- **Protected (`PROT`) legs** map to the base market's probability and carry `prot=true`. Their protection terms change the payoff in specific branches (CLA-038); the scanner reports the change in the base event's probability and does not model the protection.
- **Hockey moneyline.** Whether the feed's NHL `h2h` includes overtime and shootout, as the Kalshi game market does, is [U] (probe P5). Until confirmed, `KXNHLGAME` legs get direction and severity but no level.
- **Unmapped families** (anything not in the table) are reported in the coverage sidecar and get no alerts.

### 7.3 Carrying a move to the rung

Priority order for the leg's fair probability:

1. **Direct:** a bundle B ladder rung at exactly the leg's threshold, quoted fresh by ≥ 2 families. `basis=ladder_direct`.
2. **Interpolated:** ladder rungs on both sides of the threshold at the same book, interpolated in logit space. `basis=ladder_interp`.
3. **Model transfer:** main line and price → distribution mean (dispersion held at the sport/stat default) → tail at the threshold. `basis=model_transfer`.

For (3), the size of the pass-through under a normal approximation is `φ(z_rung) / φ(0)` [C]:

| Rung probability | 0.60 | 0.70 | 0.75 | 0.80 | 0.85 | 0.90 | 0.93 | 0.95 | 0.97 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Share of a main-line move that reaches the rung | 0.97 | 0.87 | 0.80 | 0.70 | 0.58 | 0.44 | 0.34 | 0.26 | 0.17 |

So an S1 event (2.0 pp at the main line) moves a 90% rung by about 0.9 pp, below `INFO`. Reaching `WARN` (2.0 pp at the leg) takes a 4.5 pp main-line move at a 90% rung (mid S2) and 7.7 pp at a 95% rung (S3). Most steam will not alert our deepest floors, which is correct.

Worked examples [C]:

| Case | Before | After | Leg effect |
|---|---|---|---|
| Points, σ = 7.5 [P]: main line 24.5 → 23.5 at even money | 10+ 97.7%, 15+ 90.9%, 20+ 74.8% | 96.9%, 88.5%, 70.3% | −0.8, −2.4, −4.4 pp |
| Threes, Poisson: Over 2.5 no-vig 50% → 42% (mean 2.67 → 2.36) | 1+ 93.1%, 2+ 74.7% | 90.6%, 68.3% | −2.5, −6.4 pp |

Model transfer inherits the weakness CLA-041 finding 5 documents: the dispersion assumption alone moves a 20+ floor by 3.9 pp in level. The transfer is trusted for changes over minutes, during which dispersion is roughly constant; levels from `model_transfer` are published with `level_confidence=low`.

---

## 8. Watchlist and ticket roll-up

**Inputs, read-only files [M for existence and fields]:**

| Source | Use | Fields relied on |
|---|---|---|
| `data/real_kalshi_combos.jsonl` | Pending tickets | rows with `event ∈ {combo_fill, accept_fill}` (69 and 75 rows today) carry `ticket_id`, `market_ticker`, `slate_date`, `legs[] {ticker, event_ticker, side, title, player, sport, ask, yes_bid, yes_ask, protected_picks}`; rows with `event ∈ {settlement, close, ticket_dead_unsettled}` end a ticket |
| `research/forward_tracker/log.jsonl` or `data/leg_prob_sidecar.jsonl` | Candidate legs | `ticker, side, sport, market, threshold, player, team, teams, tip, ask, bid, model_p` |

A ticket is pending when it has a fill row and no later ending row for the same `market_ticker`. I verified the event names and the leg fields of a fill row, not the field layout of settlement rows; the exporter's first acceptance test is that the pending set equals the owner's open-positions view on three slates [H].

The scanner never reads these files inside the detection loop. A small exporter (same package, same safety envelope) rewrites `out/watchlist/watchlist.json` every 60 s with an atomic rename; the loop reads that. If the watchlist is older than 5 minutes the scanner keeps emitting market-level steam events, marks every ticket sidecar `watchlist_stale=true`, and says so in the heartbeat.

**Baselines.** When a leg enters the watchlist the scanner records `p_ref`, the sharp-derived fair probability at that moment, beside the ticket's own `ask` at fill. All later changes are measured against `p_ref` (book against book), never book against Kalshi ask: the two differ by vig, fee and de-vig method, and a level gap is not a move.

**Roll-up.**

```
Δln P(ticket) = Σ_legs ln( (p_ref + Δp_leg) / p_ref )          # mapped legs only
coverage      = mapped legs / all legs                        # reported; no roll-up level below 0.6
drivers       = legs sorted by ln ratio, most negative first, top 5
```

Same-game legs are summed as they are; the sum is exact for the product of marginals and the ticket's true probability also depends on correlation, which the scanner does not model. The sidecar says so.

---

## 9. Alert outputs

All under `research/steam_scanner/out/`, written with tmp-file + fsync + rename so a reader never sees a partial file. Times are UTC ISO-8601. Every file carries `schema_version` and `paper_only: true`.

| File | Written | Content |
|---|---|---|
| `alerts/YYYY-MM-DD/steam_<alert_id>.json` | once per alert, rewritten on severity change or reversal | one steam or drift event and the watched legs it touches |
| `alerts/latest.json` | every cycle | index of alerts from the last 6 hours: id, level, kind, event, legs, path |
| `tickets/<ticket_id>.steam.json` | on any change to a ticket's roll-up | ticket sidecar, the primary consumer-facing file |
| `state/heartbeat.json` | every 15 s | last successful poll per sport and tier, per-book ages and sweep cycles, credits used today and this cycle, API remaining, degraded flags |
| `state/coverage.json` | every 5 min | unmapped events, legs and market families, with reasons |
| `ledger/credits_YYYY-MM.jsonl` | per call | endpoint name, sport, markets, reserved, billed, remaining; no URL |
| `store/quotes/dt=YYYY-MM-DD/*.parquet` | change-only | the quote store; capped at 2 GB with oldest-first deletion (disk is 82% used, 22 GB free today [M]) |

`alert_id = sha1(event_id | market | participant | direction | floor(t0 / 30 min))[:16]`, so a restart re-derives the same id and overwrites rather than duplicates.

Steam alert:

```json
{
  "schema_version": 1,
  "paper_only": true,
  "alert_id": "9f2c41d07ab35e18",
  "kind": "STEAM",
  "phase": "pregame",
  "severity": "S2",
  "sport": "nba",
  "odds_event_id": "f619028bc3348673fa24593a827e1b4f",
  "kalshi_event": "26DEC20OKCATL",
  "market": "player_points",
  "participant": "Shai Gilgeous-Alexander",
  "reference_line": 31.5,
  "direction": "over_more_likely",
  "window_s": 600,
  "t_first_move": "2026-12-20T22:41:10Z",
  "t_detected": "2026-12-20T22:43:02Z",
  "consensus": {"q_before": 0.502, "q_after": 0.546, "dq": 0.044, "devig": "proportional"},
  "books": [
    {"book": "circasports", "family": "circa", "tier": "sharp", "line_before": 31.5, "line_after": 32.5, "dq": 0.051, "age_s": 22},
    {"book": "draftkings", "family": "draftkings", "tier": "retail", "line_before": 31.5, "line_after": 32.5, "dq": 0.047, "age_s": 95},
    {"book": "betmgm", "family": "betmgm", "tier": "retail", "line_before": 31.5, "line_after": 31.5, "dq": 0.004, "age_s": 61}
  ],
  "quorum": {"families_fresh": 7, "moved_with": 6, "moved_against": 0, "sharp_movers": 1},
  "secondary_line_rule": true,
  "reverted": false,
  "legs": [
    {"ticker": "KXNBAPTS-26DEC20OKCATL-OKCSGILGEOUSALEXANDER2-25", "side": "yes", "threshold": 25,
     "basis": "ladder_direct", "p_ref": 0.871, "p_now": 0.893, "p_now_hi": 0.905, "dp": 0.022,
     "relative_to_us": "for", "level": "WARN", "level_confidence": "normal",
     "tickets": ["D20_EXAMPLE_A"], "candidate": true}
  ],
  "advisory": "REPRICE_TICKET",
  "latency_ms": {"book_to_feed_est": 22000, "feed_to_receive": 31000, "receive_to_write": 240}
}
```

Ticket sidecar:

```json
{
  "schema_version": 1,
  "paper_only": true,
  "ticket_id": "D26_PROT_1000X",
  "market_ticker": "KXMVECROSSCATEGORY-…",
  "as_of": "2026-12-27T00:41:07Z",
  "legs_total": 126,
  "legs_mapped": 118,
  "coverage": 0.937,
  "dlnP": -0.137,
  "z": -0.66,
  "win_prob_ratio": 0.872,
  "level": "WARN",
  "counts": {"against_warn": 9, "against_critical": 2, "for_warn": 7, "unmapped": 8},
  "drivers": [
    {"ticker": "KXNBAREBPROT-26DEC26CHAATL-ATLDDANIELS5-10", "side": "yes", "p_ref": 0.874, "p_now": 0.821, "ln_ratio": -0.0626, "alert_id": "…"}
  ],
  "watchlist_stale": false,
  "caveats": ["marginal product only; same-game correlation not modelled", "PROT legs priced as base market"],
  "advisory": "REVIEW_TICKET"
}
```

The values in both examples are illustrative, not observed alerts. **Consumer contract:** an alert older than its `window_s` plus 15 minutes, or any file read while `heartbeat.json` is older than 60 s, is stale and must be shown as such. The scanner cannot enforce that; the reader must.

---

## 10. Latency targets

| Stage | Featured lines | Props |
|---|---:|---:|
| Book changes price → feed sweeps that book | 7–35 s for sharp-tier books in the one snapshot measured; DraftKings ≥ 138 s [M] | about 60 s documented refresh [V] |
| Feed has it → our poll receives it | mean 15 s at 30 s cadence, 30 s at 60 s | mean 30 s at 60 s cadence |
| Receive → normalise, de-vig, detect, map | ≤ 1 s for a whole-sport response | ≤ 1 s |
| Detect → alert and ticket files renamed into place | ≤ 0.5 s | ≤ 0.5 s |
| **End to end, first sharp book's move → alert, p50** | **≤ 45 s** | **≤ 90 s** |
| **p95** | **≤ 120 s** | **≤ 180 s** |
| Quorum complete (third family seen) | add up to one sweep cycle of the slowest family that confirms; expect 1–3 min | 2–4 min |

The quorum row is the honest figure: a three-family rule cannot fire before the third family's quote has been swept. Against FBQ-443's 3.1-minute median Kalshi reaction [V], the scanner would deliver a quorum-confirmed alert at about the time Kalshi starts to move and a single-sharp-book `PRE` notice (stored with the event, not alerted) a minute or two sooner. Whether that is early enough to matter is V2's question. Against the status quo it is a large gain: the repo's Kalshi quote log runs on a 30-minute cadence (CLA-008 §4.4 [V]).

Measured in production from three timestamps on every alert: the mover's `last_update`, our `received_ts`, and the file's write time. Clock discipline: NTP offset over 2 s raises `CLOCK_SKEW` and suspends latency reporting, not detection.

---

## 11. Failure handling

| Failure | Detection | Response | Alerting state |
|---|---|---|---|
| HTTP 401/403 (key rejected) | status code | stop all polling; no retry storm; `HALT_AUTH` in heartbeat | all tickets `feed_down=true` |
| Throttled or 5xx | status code | exponential back-off with jitter, 2 s → 60 s cap, per endpoint; featured retried first | `degraded=["feed_errors"]` after 3 consecutive failures |
| Timeout (> 8 s) | client timer | drop that poll, keep cadence; never queue a backlog of late polls | as above |
| Empty `bookmakers` for a listed event | response content | treat every market of that event as `missing`; no carry-forward | legs on that event `no_quote` |
| Sharp-tier book absent or stale | per-book age rule (§5.2) | book leaves the quorum; featured steam cannot fire without a sharp mover | heartbeat lists stale books; alerts that do fire carry `sharp_movers` |
| Fewer than 4 fresh families | count | no steam evaluation for that market | `coverage.json` reason `thin_market` |
| Market suspended then reopened | state change | new baseline, `kind=reopen` (§6.3) | none |
| Unknown market key or schema drift | validator | quarantine the response to `out/quarantine/`, skip, count | `degraded=["schema"]` |
| Event unmapped or ambiguous | xref | no leg alerts for it | listed in `coverage.json` |
| Watchlist unreadable or stale | mtime, JSON parse | keep last good copy for 5 min, then market-level alerts only | `watchlist_stale=true` |
| Daily allowance or cycle cap reached | governor | shed tiers in the §4.4 order | `degraded=["budget:<tier>"]` |
| Ledger disagrees with API usage headers | reconcile | props stop, featured continues | `BUDGET_DRIFT` |
| Disk under 5 GB free, or store over 2 GB | statvfs, du | stop writing the quote store, keep detecting from memory, delete oldest partitions | `degraded=["disk"]` |
| Process crash | supervisor | restart; reload baselines from the quote store's last 30 minutes; alert ids are deterministic so nothing duplicates | gap recorded in `poll_log` |
| Restart inside a window | start-up | no steam evaluation until each market has two fresh polls after start | `warming=true` |
| Clock skew | NTP check | latency fields nulled | `CLOCK_SKEW` |
| Alert storm | rate | collapse to `STORM`, suspend bursts | one record |

Principle throughout: when in doubt the scanner reports **less** and says why. A missing alert with a visible `degraded` flag is safe; a confident alert built on a stale or carried-forward quote is not.

---

## 12. Pseudocode

```python
# research/steam_scanner/ — sketch, not production code. GET-only, one host, no trading imports.

FAMILY = {"pinnacle": "pinnacle", "circasports": "circa", "betonlineag": "betonline", "lowvig": "betonline",
          "draftkings": "draftkings", "fanduel": "fanduel", "betmgm": "betmgm",
          "williamhill_us": "caesars", "betrivers": "betrivers", "fanatics": "fanatics"}
SHARP = {"pinnacle", "circa", "betonline"}
CFG = {"featured": dict(theta=0.010, W=300, K=3, need_sharp=True,  any_k=None, cons=0.020),
       "prop":     dict(theta=0.015, W=600, K=3, need_sharp=True,  any_k=4,    cons=0.020)}

def main_loop():
    assert_safe_environment()                       # §2: no trading secrets, host allow-list armed
    state = load_state_from_store(minutes=30)       # baselines survive a restart
    while True:
        now = utcnow()
        watch = read_watchlist_or_last_good(now)    # read-only JSON, atomic-renamed by the exporter
        for job in scheduler.due(now, watch):       # §4.2 tiers; featured first
            if not governor.reserve(job):           # §4.4; sheds tiers, never featured
                heartbeat.flag(f"budget:{job.tier}"); continue
            resp = http_get(job)                    # single wrapper; never logs the URL
            governor.reconcile(job, resp.headers)
            poll_log.append(job, resp.status, received_ts=utcnow())
            if not resp.ok:
                backoff.note(job); continue
            for q in normalise(resp, received_ts=utcnow()):       # §5.1; emits `missing` rows too
                changed = store.upsert_if_changed(q)
                state.update(q)
            for key in state.keys_touched(job):                   # (event, market, participant)
                ev = detect(state.series(key), now=utcnow(), cfg=CFG[key.cls])
                if ev:
                    emit(ev, watch)
        drift_pass(state, watch)                                  # §6.4 DRIFT, once a minute
        heartbeat.write(state, governor)
        sleep_until(scheduler.next_due())

def fair(q):                                        # one book, one two-way market, at reference line L0
    if q.two_sided:
        p = q.imp_over / (q.imp_over + q.imp_under)               # proportional
        p_hi = power_devig(q.imp_over, q.imp_under)
    else:
        p = q.imp_over / (1 + q.hold_ref); p_hi = None            # one_sided_scaled: changes only
    return p + slope(q.market, q.L0) * (q.line - q.L0), p_hi

def detect(series, now, cfg):
    """Pure. series = per-book lists of (received_ts, provider_ts, q, state), newest last."""
    fam = {}
    for book, pts in series.items():
        cur = latest_fresh(pts, now, max_age=book_max_age(book, now))       # §5.2 rule 5
        if cur is None or cur.state != "open": continue
        base = earliest_fresh_within(pts, now - cfg["W"], after_reopen=True)
        if base is None: continue
        d = cur.q - base.q
        f = FAMILY[book]
        if f not in fam or cur.provider_ts > fam[f].ts:                      # fresher member represents the family
            fam[f] = Move(d=d, q0=base.q, q1=cur.q, ts=cur.provider_ts, book=book)
    if len(fam) < 4: return None
    up   = [f for f, m in fam.items() if m.d >=  cfg["theta"]]
    down = [f for f, m in fam.items() if m.d <= -cfg["theta"]]
    side, opp = (up, down) if len(up) >= len(down) else (down, up)
    sharp_ok = any(f in SHARP for f in side)
    quorum = len(side) >= cfg["K"] and len(opp) <= 1 and \
             (sharp_ok or (cfg["any_k"] and len(side) >= cfg["any_k"]))
    cons = median(m.q1 for m in fam.values()) - median(m.q0 for m in fam.values())
    if not quorum or abs(cons) < cfg["cons"] or sign(cons) != sign(fam[side[0]].d): return None
    return SteamEvent(dq=cons, severity=band(abs(cons)), fam=fam, movers=side, against=opp,
                      t_first=min(fam[f].ts for f in side), t_detected=now)

def leg_change(ev, leg, state):                     # §7.3 priority: direct ladder, interpolated ladder, model
    rung = state.ladder_consensus(leg.event, leg.ladder_market, leg.participant, leg.threshold)
    if rung.direct:        p_now, basis = rung.p, "ladder_direct"
    elif rung.bracketed:   p_now, basis = logit_interp(rung.below, rung.above, leg.threshold), "ladder_interp"
    else:
        mu0, mu1 = solve_mean(ev.q_before, ev.L0, leg.dist), solve_mean(ev.q_after, ev.L0, leg.dist)
        p_now, basis = leg.p_ref + (tail(leg.threshold, mu1, leg.dist) - tail(leg.threshold, mu0, leg.dist)), "model_transfer"
    if leg.side == "no": p_now = 1 - p_now          # p_ref is stored on the leg's own side
    return p_now - leg.p_ref, p_now, basis

def emit(ev, watch):
    legs = []
    for leg in watch.legs_for(ev.key):              # fail closed: unmapped legs are simply not returned
        dp, p_now, basis = leg_change(ev, leg, state)
        legs.append(LegAlert(leg, dp, p_now, basis, level=leg_level(dp, ev)))
    write_atomic(alert_path(ev), alert_json(ev, legs, advisory=advisory_for(legs)))   # closed advisory list
    for t in {t for l in legs for t in l.leg.tickets}:
        roll = sum(log((l.p_ref + l.dp_total) / l.p_ref) for l in watch.mapped_legs(t))
        write_atomic(ticket_path(t), ticket_json(t, roll, drivers=top5(t), coverage=watch.coverage(t)))
    if any(l.level != "INFO" for l in legs): scheduler.request_burst(ev.key)          # subject to the governor

def replay(snapshots, latency_s=60):                # same detect(); historical 5-minute grid
    state = State()
    for snap in sorted(snapshots, key=lambda s: s.timestamp):
        for q in normalise(snap, received_ts=snap.timestamp + latency_s):
            if q.provider_ts < q.commence_time: state.update(q)                        # pregame only (CLA-008 S8)
        for key in state.keys():
            ev = detect(state.series(key), now=snap.timestamp + latency_s, cfg=REPLAY_CFG[key.cls])
            if ev: yield ev
```

`REPLAY_CFG` uses `W = 300 s` for both classes because one historical step is the finest window available.

---

## 13. Validation plan

### 13.1 What history can and cannot test

| Question | Historical data | Status |
|---|---|---|
| Per-book tick distribution, π, by time to start | Featured snapshots on disk: 3,471 NBA snapshot files alone [M, file count], all books, 5-minute grid, but only at role times (T-24h, close, and other games' role times; about 11 snapshots on an NBA day, CLA-008 §4.1) | Partly testable now; dense paths need CLA-008's F1 pull (267K credits [E]) |
| Do flagged moves persist to the close | Same | Testable now at role-time resolution |
| Prop steam | Player props exist only for Dec 15–26 (Phase 1: one opening and one closing pull per event). Phase 2 holds alternate spreads and totals at close only (CLA-041 finding 2 [V]). No dense prop path anywhere | Needs CLA-008's F2 pull (152K [E]) or forward capture |
| Does book steam lead Kalshi | Needs Kalshi 1-minute candles (retention [U]) | CLA-006 §5.6 kill test; unchanged |
| Latency, sweep cycles, sub-5-minute behaviour | None | Forward shadow only |

### 13.2 Stages and gates

Pre-register thresholds, endpoints and gates in `research/model_continuous/LOOK_LEDGER.jsonl` before scoring (CLA-006 L12). Inference is a 2,000-draw game-clustered bootstrap with a fixed seed; date-clustered beside it.

| Stage | Data | Measures | Gate to pass |
|---|---|---|---|
| **V0 Calibrate** | Featured snapshots on disk, one season per sport held out | π per book, sport, time bucket; alerts per game-hour under §6.2; sensitivity to `θ`, `K`, consensus threshold on a pre-declared 3 × 2 × 3 grid, chosen on the training season only | Chance alarms (from π, binomial) ≤ 1 per sport-day; at least 0.3 steam events per game |
| **V1 Persistence** | Held-out season | Closing retention `R = (q_close − q_before) / (q_after − q_before)`; share reverted ≥ 50% within the next snapshot; Brier of `q_after` against the close vs Brier of `q_before`; placebo events at random times in the same games | Median `R` ≥ 0.6 with 95% lower bound > 0.5; reversal ≤ 20%; placebo `R` near 0 |
| **V2 Lead** | F1 + F2 pulls plus Kalshi 1-minute candles, Dec 2–26 | Minutes from `t_detected` to the Kalshi mid covering half of `Δp_leg`; `markout_mid` exactly as CLA-006 §5.6; reverse direction (Kalshi first) as control | CLA-006's Proceed rule, unchanged. Failing it does **not** kill the monitor; it removes `EXCLUDE_FROM_CANDIDATES` and any entry-timing use |
| **V3 Ticket replay** | Real tickets in `data/real_kalshi_combos.jsonl` and tracker legs, joined to outcomes | For legs flagged `against` at `WARN` or above between fill and start: hit rate minus entry price, against unflagged legs matched on entry price band and family; lift of the flag for the sign of Kalshi's own later move | Flagged-against legs hit ≥ 2 pp below matched unflagged legs, interval excluding 0, ≥ 100 games and ≥ 14 dates (else TOO SHORT) |
| **V4 Shadow** | Live, pilot profile, 14 slates, alerts written but shown to nobody who places | Latency p50/p95 (§10); poll success; credits against plan; alert counts against V0's forecast; mapping coverage; reversal rate | p95 within targets; poll success ≥ 98%; credits ≤ plan + 10%; ≥ 95% of watched events mapped; zero safety-test failures |

### 13.3 Power [C]

- **V3.** The benchmark is §1.1: Kalshi's own 2–5c falls cost 2.7 pp (SE 1.1 on 1,489 legs, 804 clusters). To see a 2 pp gap at p ≈ 0.87 with a 1 pp SE needs roughly 1,100 effectively independent flagged legs; with about 12% of legs falling ≥ 2c and about 600 0.80–0.95 legs a day in the tracker (14,144 over 24 dates), the tracker produces about 70 such legs a day, so a flag that catches half of them reaches the sample in about a month. Tickets alone are far too few; V3 must run on tracker legs.
- **V1.** Retention is a continuous outcome per event; 200 events give a standard error near 0.05 on the median if the per-event SD is about 0.7 [E]. One NBA season at 0.3 events per game supplies about 400.
- **V2.** As CLA-006 §5.6: about 250 triggers for a 1c markout at 4c SD with clustering.

### 13.4 What would change the design

| Result | Change |
|---|---|
| V0 shows π ≥ 5% for some book | Raise that book's `θ_book` to twice its own p95 tick, or drop it from the quorum |
| V1 retention under 0.5 | Steam as defined is mostly noise; raise the consensus threshold, or require a ladder-direct confirmation before any leg alert |
| V2 Kill | Keep `STEAM`/`DRIFT` for tickets, cut the 30 s tier and bursts (latency no longer buys anything); cost falls to about the pilot profile |
| V3 gap under 1 pp | Book-side flags add nothing beyond watching Kalshi's own price; replace the scanner with a Kalshi-mid drift monitor on the existing quote log at near-zero cost |
| V4 shows prop refresh slower than 60 s | Halve bundle A cadence in the hot window; saves about 150K a month |

The fourth row is a real possibility and the cheapest outcome. §1.1 shows that the information is already in Kalshi's own price by the last quote; the scanner earns its credits only by getting it into the ticket view **sooner**, and V2 and V3 are the tests of that.

---

## 14. Unknowns, probes and decisions

Probes, all owner-run, about 300 credits in total [C]:

| # | Question | Probe | Credits |
|---|---|---|---:|
| P1 | Does a live featured call with ten named books bill 3 credits? | one call, read `x-requests-last` | 3 |
| P2 | Does `bookmakers=pinnacle` return NBA, NHL and NFL props and alternates live? | one event-odds call per sport | ≤ 36 |
| P3 | Sweep cycle per book | 10 minutes of 15 s featured polling on one sport (40 calls) | 120 |
| P4 | Do the † market keys exist and return rows? | one event-odds call per sport listing them; unreturned markets are not billed [V] | ≤ 40 |
| P5 | Does NHL `h2h` include overtime and shootout? | compare one settled game's feed prices with the Kalshi rule text | 0 |
| P6 | Are in-play ladders served, and how often are they suspended? | one live NBA game, bundle B every 5 min for an hour | ≤ 84 |
| P7 | Billing-cycle reset date and rollover | account page | 0 |

Decisions for the owner:

1. Approve a new read-only process with the Odds API key and nothing else, and the 2 GB store cap.
2. Choose the profile for the current cycle: pilot (0.78M) beside the harvester, or full (1.62M) with the harvester's ceiling lowered.
3. Name the consumer of the ticket sidecars. The scanner writes files; nothing reads them yet.
4. Standing order 25 still says the Odds API key is dead (CLA-006 B1 [V]); mark it superseded so other agents do not refuse the feed.

---

## 15. Limits of this report

- **No sportsbook steam was tested against outcomes.** §1.1 is about Kalshi's own price moves; §1.3 is one game. The link between the two, that book steam predicts Kalshi's move early enough to matter, is assumed for design purposes and tested in V2 and V3.
- **§1.1 clusters by Kalshi event (series × game),** so standard errors are somewhat too small for rows where several series of one game contribute. The −7.7 pp and −2.7 pp rows are 2.3 and 2.4 SE from zero as computed; treat them as solid in sign and approximate in size.
- **§1.3 uses assumed slopes** to restate quotes at a fixed line and a single game. Its counts set orders of magnitude for alert volume and nothing more.
- **§1.4 is one snapshot.** The ages bound sweep cycles from below. P3 replaces it.
- **The credit table rests on the repo's note of the billing rules,** an audit that itself made no authenticated call. P1 costs 3 credits and settles it. Hours per tier and watched-game counts are assumptions; the governor, not the table, is what protects the plan.
- **Unverified market keys (†)** affect coverage of team totals, period lines, blocks, completions and hockey alternates; legs in those families are unmapped until P4.
- **Thresholds in §6 are defaults.** None has been tuned on data, by design: tuning belongs to V0 under a pre-registered grid.
- **The jq programs behind §1.1, §1.3, §1.4, §5.2, §7.3 and §4.3** are saved in `research/claude_architect/reports/CLA-052_scripts/README.md`. The runner refuses `jq -f`, so they are run by pasting.
- **Not done:** no code was added outside the reports folder, nothing was started, no database was opened, nothing was pushed.
