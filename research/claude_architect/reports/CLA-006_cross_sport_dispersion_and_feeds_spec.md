# CLA-006: Cross-sport tail-variance and premium-feed ingestion (architecture spec)

## Executive summary

1. **Treat both ideas as untested hypotheses with low priors.** Earlier sharp-gap, line-steam, staleness and blowout studies here are mostly NO EDGE (§1). Minute-scale Kalshi repricing lag has not been measured well.
2. **Run a price-only kill test before building a live poller:** Odds API historical 5-minute snapshots against Kalshi 1-minute candlesticks (§5.6). It needs no game outcomes.
3. **A flat "≥ 1.0 point/unit" trigger is wrong across sports.** On an 85c rung, 1 point of NBA total is worth about 1.3 pp, less than fee plus half-spread. Trigger on rung probability (§5.3).
4. **Variance matters only if it moves conditional SD by about 10% (≈ 2.3 pp at an 85c rung).** Model dispersion with the mean anchored to the market, so mean error cannot pose as variance (§6).
5. **Premium season-to-date pages cannot be backtested as of past dates** unless the vendor keeps dated history. Start append-only daily snapshots now; each missed day is lost (§4).
6. **Confirmed sharp anchor: Pinnacle only.** Circa and BookMaker coverage is unverified, and standing order 25 still says the Odds API key is dead (§2).
7. **Nothing here is ready for live wiring.** Backlog and gates are in §9–§10.

---

- **Author:** Claude (Chief Quant & Pre-Live Auditor). Spec only, 2026-12-26.
- **Method:** repo source, reports and file listings. No database was opened, no production file edited, no service started, no API called.
- **Rule deviation:** a few searches were run from the repo root, limited to `*.md` / `*.py`. They therefore also walked `data/`, against the "no recursive grep over data/" rule. No database file matched those filters; the one `data/` hit seen was a file name (`data/raw_ARCHIVE_MANIFEST.md`).
- **Not verified:** web access was denied in this session, so no vendor documentation was checked live.
- **Labels:** **[V]** read in this repo; **[C]** computed here from formulas; **[H]** design proposal or hypothesis; **[P]** assumed value; **[U]** outside fact from memory, not verified.

## 1. What the repo already says

### 1.1 Steam, sharp books and staleness [V]

| Study | Result | Source |
|---|---|---|
| R-STALE book staleness | 2 rejected, 16 underpowered | `research/NEGATIVE_RESULTS.md:1876` |
| R16: Kalshi vs sportsbook median (includes Pinnacle) | NOT_GO; "do not retest buy Kalshi when ask < book no-vig" on that data | `NEGATIVE_RESULTS.md:3468-3478` |
| R17: book-anchored game ladders | NOT_GO; "Kalshi beats the anchor where they disagree" | `NEGATIVE_RESULTS.md:3479-3486` |
| FBQ-234: main-line steam into alt rungs | NO EDGE (price was a closing proxy, not a Kalshi ask) | `research/freebuff_runs/fbq234_mainline_steam_lagged_altrungs.md:3, 89-91` |
| FBQ-344: stale 35–65c ask vs sharp steam | NO EDGE; 428 steam events; no Pinnacle or Circa rows in that source; snapshots too coarse | `fbq344_hidden_lock_stale_ask_steam.md:3, 17-25` |
| FBQ-533: early sharp steam, Kalshi lag ≥ 3c | NO EDGE; steam features worsened Brier on F2 | `fbq533_hidden_lock_35_65c_early_sharp_steam_kalshi_lag.md:4, 34-39` |
| FBQ-443: news shock latency | NO EDGE; median first Kalshi reaction 3.1 min, but quote log about hourly | `MASTER_FINDINGS.md:3345-3349` |
| FBQ-571: lineup-lock repricing T-90m..T-5m | NO EDGE | `MASTER_FINDINGS.md:4149-4153` |
| Lead-lag on 6h/12h/18h grid | "cannot resolve 15-90 min lag" | `MASTER_FINDINGS.md:2177` |
| Round 534: fade or follow Kalshi's own ≥ 3c moves | Fade ROI −0.03%, follow −9.88% (Holm p 0.070); ~30-min cadence | `research/model_continuous/round_534/REPORT.md:44-46` |
| Market Scout H10: stale props after "Out" news | ROI −7.8%; most settled `scalar` near the pre-news mid | `NEGATIVE_RESULTS.md:3585-3587` |

**Reading:** the untested cell is *minute-scale* lag after a sharp move, on real Kalshi quotes. That is narrow. Do not reopen the rows above under new names.

### 1.2 Dispersion, blowout and matchup features [V]

| Study | Result | Source |
|---|---|---|
| NBA blowout-minutes, top-5-minutes proxy | KEEP OFF: all-leg log loss +0.0035 (worse) | `research/nba_specialist/2026-12-16_blowout_and_teammate_mixture_report.md:12` |
| NBA 3PT blowout/foul risk | No value over market recalibration; minutes volatility and prior miss rate are useful screens | `research/freebuff_runs/nba_3pt_blowout_risk_study.md:10-11` |
| FBQ-493, FBQ-615 (minutes floor, coach pull × spread) | NO EDGE | `MASTER_FINDINGS.md:3640, 4454` |
| CoS-085C joint NBA game-script MC | Standalone KILL vs Kalshi mid; upper-tail ECE 0.47 pp vs mid 1.13 pp; HOLD for shadow use | `research/model_researcher/cos085c_joint_gamescript_mc_2026-12-25/REPORT.md:14-27` |
| Same study: conditional NB alpha | PTS 0.166→0.075, REB 0.100→0.013, AST 0.099→0.021, 3PM 0.143→0.011 | same file, `:44` |
| FBQ-457 heteroscedastic game variance and count PMFs | Lift vs closing on history; **zero** lift vs Kalshi mid on Dec 2026 asks; KILLED | `MASTER_FINDINGS.md:3407-3410` |
| FBQ-528 NHL tempo × backup-GSAx × fatigue × EN pull | NO EDGE | `MASTER_FINDINGS.md:3946` |
| NHL confirmed-goalie quality | Real in box scores, fails full-season WF, null vs Kalshi | `NEGATIVE_RESULTS.md:3603` |
| CBB tempo mismatch; CBB games-played dispersion | Inconclusive (2 dates); worse than ask | `NEGATIVE_RESULTS.md:3581-3595` |
| NFL man/zone (prior season), pressure mismatch, OL out | All rejected or underpowered | `NEGATIVE_RESULTS.md:1959-1967` |
| NBA height, rim protection, 3PA funnel | Rejected | `NEGATIVE_RESULTS.md:2024` |

The CoS-085C alpha drop is the best evidence that conditional dispersion is real: game script and minutes explain much of it. **Extend that engine; do not build a second one.**

### 1.3 The size of the hurdle [V]

`research/forward_tracker/report_2026-12-26.md` (31,249 graded legs, 955 games, seed-mixed):

- Price bands 0.80–0.95: hit − ask ≈ −0.8 to −1.0 pp; EV after fee −1.3 to −2.1c (`:28-30`).
- A feature must isolate a subset about +2 to +3 pp above its group to clear fees.
- The brief cites Dec 25's `KXNBA3PT` miss (−6.0 pp, one slate, `dec25_final_postmortem.md:149`). Across 111 games, NBA threes are −0.7 pp [−1.9, +0.5] against ask (`report_2026-12-26.md:18`). Points are −1.3 pp [−2.5, −0.2] (`:16`). Do not size the NBA work on Dec 25.
- Dec 25 ask-copied legs hit 90.1% vs 88.3% ask (`dec25_final_postmortem.md:177`). The failure is that they carry **no independent information**, not a shown hit-rate loss.

## 2. Issues to clear before building

| # | Issue | Why it matters | Action |
|---|---|---|---|
| B1 | `BLAINE_STANDING_ORDERS.md:40` says no Odds API access and the key is dead; `:513` says a 5M key is live | Agents following rule 25 will refuse to use the feed | Owner marks rule 25 superseded |
| B2 | `research/STRATEGY_CONCLUSIONS.md:160` asks to rotate an exposed Odds API key | An exposed key can drain the quota | Owner confirms the new key was never committed or logged |
| B3 | Circa and BookMaker are not shown in any source read; X4 found "Pinnacle present, Circa absent" (`NEGATIVE_RESULTS.md:2255`) | The design cannot depend on them | One owner-run discovery call. Until then: Pinnacle anchor; `betonlineag` as secondary (used by FBQ-344) |
| B4 | Vendor terms for automated export are unknown [U] for CTG, Basketball Index, PFF+, Evolving-Hockey, KenPom | Scraping may breach subscription terms | Owner confirms per vendor; otherwise manual export or official API only |
| B5 | Box disk was 93% used, 11 GB free on Dec 8 (`research/mlb_specialist/PLAN.md:86`) | Minute polling can fill it and break the recorder | Change-only storage, hard 2 GB cap, stop writing below 3 GB free |
| B6 | A 0-byte file literally named `data/odds_hist.db?mode=ro` exists (listing only) | Suggests a URI opened without `uri=True`, which would read an empty database. Origin not traced | Bugs owner finds the caller |

## 3. Architecture

```
                         ┌───────────── events_xref (event_id ⇄ Kalshi event ticker, fail closed) ─────────────┐
Odds API (60s, bulk) ──► odds_quote ──► sharp_fair ──► steam_event ──► lag_measure ◄── kalshi_candle_1m (after the fact)
                                            │               └────────► kalshi_burst (5–10s, triggered events + controls)
vendor daily snapshots ──► vendor_snapshot ─┤
PBP / injuries / lineups ──────────────────┼──► dispersion model (mean anchored) ──► rung_forecast ──► wf_eval ──► gates
                                           └──► p_source contract ──► (later, owner-approved) pre-placement gate
```

**Placement [H]:** new code in `research/dispersion_engine/` (`ingest/`, `pit/`, `steam/`, `disp/`, `eval/`). Append-only zstd Parquet under `research/dispersion_engine/store/`, git-ignored, queried with in-memory DuckDB. No new database files. No imports into the app, recorder, gate or placer. The poller is a separate process that leaves the recorder, watchdog, `forever2.sh` and `:8787` alone.

**Reuse [V]:**

| Need | Existing code |
|---|---|
| Historical Odds API pulls with quota ledger and caps | `odds_hist/pull.py` (`Client.get`), `odds_hist/README.md` |
| Sharp main line → alt-rung anchor | `recorder/kalshi_alt_paper.py:34` (`anchor`), `parlay_lab/data.py:12-19` (`nb_mean`) |
| Fit dispersion only, mean solved from the line | `models/lab/kalshi_alt.py:17-39` (`fit_dispersion`) |
| Game-script, minutes mixture, pace | CoS-085C `joint_gamescript_mc.py` |
| Exact fee | `research/live_snipe/preplacement_check.py:112-134` |
| Quote-age gate (5 min) | `engine/quote_freshness.py:8-24` |
| `slate_date_et` and PIT injury state | CLA-003 §3.1–3.2 |

**One leakage gap to fix in the reuse [V]:** `engine/feature_store.py:22-30` rejects features stamped at or after **game start**, not after **decision time**. A replay at T-3h can therefore see T-1h information. The new `pit/` layer must filter on `available_ts ≤ decision_ts`.

## 4. Point-in-time schema and leakage controls

### 4.1 Time keys

```
slate_date_et = date( start_utc → America/New_York, minus 6h )      # same as CLA-002 §0 and CLA-003 §3.1
provider_ts    what the source says (book last_update, vendor "through" date)
received_ts    when our process got the bytes (UTC, NTP-synced)
available_ts   earliest time we may use it = received_ts          # never provider_ts, never backdated
decision_ts    when a forecast or entry is evaluated
start_utc      min(Kalshi occurrence − 3h, ESPN start)            # quote_time_log README:15 [V]
```

Use: `available_ts ≤ decision_ts`, and `< start_utc` for pregame. Join on `event_id`, never on date strings. Existing artifacts use `game_date_pt`; keep it as a column, not a key.

### 4.2 Tables [H]

```
events_xref      sport, odds_event_id, kalshi_event_ticker, espn_id, start_utc, slate_date_et,
                 home_id, away_id, map_method, map_status{ok|ambiguous|unmapped}, available_ts
odds_quote       sport, odds_event_id, book, market_key, player_id?, outcome, line, price_decimal,
                 provider_ts, received_ts, poll_id, state{open|missing|suspended}
poll_log         poll_id, sport, endpoint_name, received_ts, http_status, rows, credits_last, credits_remaining
                 # heartbeat: tells "unchanged" apart from "not polled". No URLs (they carry the key).
sharp_fair       event, market, player?, line, p_nv, devig_method, book, received_ts, age_s, two_sided
kalshi_candle_1m ticker, end_period_ts, yes_bid_{open,high,low,close}, yes_ask_{…}, volume
kalshi_burst     ticker, received_ts, yes_bid, yes_ask, sizes, trigger_id | control_id
steam_event      trigger_id, event, market, player?, t0, book, line_before/after, p_before/after,
                 dp_main, confirm_book?, kind{line|price_only|reopen}
lag_measure      trigger_id, ticker, side, rung_p_before, rung_p_after, mid_t0, ask_t0+{5,30,60,300}s,
                 t_half_min, markout_mid, markout_fair, fee, tradable
vendor_snapshot  vendor, dataset, entity_id, metric, value, season, sample_n, vendor_asof,
                 received_ts, content_sha256, model_version?
rung_forecast    forecast_id, ticker, side, decision_ts, p, p_source, dist_family, mu_anchor, disp,
                 inputs_sha, anchor_book, anchor_age_s
outcome          ticker, result{yes|no|scalar}, settlement_value, settled_ts
```

Store `odds_quote` on change only, with `poll_log` as heartbeat. A missing market is `missing`, never carried forward as current.

### 4.3 Leak catalogue

| # | Leak | Control | Test |
|---|---|---|---|
| L1 | UTC date slicing | `slate_date_et` only | Fixture: 00:30 ET tip stays on the prior slate |
| L2 | Season-to-date premium metric pulled today, used for past games | Past slates may use only dated vendor history, prior-season finals, or our own PBP recompute | Assert `available_ts ≤ decision_ts` on every feature |
| L3 | Vendor restates values (grade review, xG refit, opponent adjustment) | Append-only; `content_sha256`, `model_version`; first-seen value governs | Re-ingest a changed file: old rows stay |
| L4 | Same-game realised columns beside features (CLA-003 D6) | Per-table feature allow-list | Pattern selection is forbidden by lint |
| L5 | Closing line used as a decision input | Anchor must have `received_ts ≤ decision_ts` | Perturb post-decision quotes: forecast unchanged |
| L6 | Observed weather used as a forecast (MLB, NFL) | Forecast vintage only; archive observations are labels | Reject weather rows without issue time |
| L7 | Umpire, lineup or goalie known only post-game | Use forward-captured confirmation with timestamp | Missing → `unknown`, not the realised value |
| L8 | Garbage-time filter applied to the game being predicted | Filter prior games only | Target game absent from its own inputs |
| L9 | Candle close stamped at period end used at period start | Use the first candle ending **after** `t0 + latency` | Shifting candles −1 min must not be possible in code |
| L10 | Provider time treated as our knowledge time | `available_ts = received_ts` | Historical pulls get an added latency (§5.4) |
| L11 | Survivorship: DNP or scalar rows dropped | Keep them; P&L at settlement value | Count scalar rows per run |
| L12 | Thresholds picked after seeing outcomes | PREREG hash; register in `research/model_continuous/LOOK_LEDGER.jsonl` | Refuse scoring without both |

### 4.4 Vendor capture schedule [H]

| Vendor | Capture | Dated history for backtest |
|---|---|---|
| KenPom | Daily, before first tip | Believed to have an official API with dated archive [U]. Verify first; it unlocks the best-powered test (§6.3) |
| CTG | Daily | None assumed [U]. Recompute filtered shot locations from PBP |
| Basketball Index | Daily | None assumed [U]. Prior-season finals only for past dates |
| Evolving-Hockey | Daily, with model version | Season tables are not point-in-time [U]; rebuild from game-level exports if dated by game |
| PFF+ | After each week's grades, again after revisions | Weekly grades may be reconstructable, but carry later revisions [U]. Label such tests "revised-data" |

## 5. Module S: sharp steam → Kalshi lag

### 5.1 Endpoints, cadence, credits

[V] from `research/FREE_ODDS_SOURCES.md:229-243`: 5M plan $119/month; current odds cost markets × regions; up to 10 named books count as one region; props are per event; events discovery is free; Pinnacle is in `eu`; additional markets update about once a minute; 30 calls/s limit. [V] `odds_hist/README.md`: historical calls cost 10 per market per region.

**Use 60s, not 30s.** Props refresh about every minute, so 30s mostly buys duplicates. Featured markets may refresh faster [U]; measure the gap between `last_update` values in the pilot and adjust.

Monthly credit budget [C] (30-day month, one region-equivalent):

| Stream | Assumption | Credits/month |
|---|---|---:|
| Featured lines (h2h, spreads, totals), bulk per sport | 60s × 12h/day × 5 in-season sports | 324,000 |
| NBA props | 300 games × 6 markets × 90-min window × 60s | 162,000 |
| NHL props | 240 games × 4 markets × 90 min | 86,400 |
| NFL props | 69 games × 6 markets × 180 min | 74,520 |
| NCAAF bowls, props | 40 × 3 × 90 min | 10,800 |
| NCAAB alternate lines (selected games) | 1,000 × 2 × 60 min × 120s | 60,000 |
| Phase 0 historical bulk (one-off, per sport) | 25 dates × 10h × 5-min × 30 | 90,000 |
| Phase 0 historical props (one-off) | 150 games × 72 snapshots × 6 markets × 10 | 648,000 |

Recurring streams total about 0.72M a month. Phase 0 adds about 1.0M once (four sports of bulk plus props). Both fit in 5M, so credits are not the binding constraint. Kalshi resolution and disk are. Keep the `odds_hist` safeguards: reserve cost before each call, set a floor, never log the URL.

### 5.2 Sharp fair

- Two-sided quotes only (some book prop rows are one-sided, `NEGATIVE_RESULTS.md:3472`).
- Proportional de-vig as primary; power de-vig as a sensitivity.
- Reject when: age > 120s live or > 300s pregame, the market vanished in the latest poll, or the event maps ambiguously.
- A secondary book may **confirm** a move. It never substitutes for a missing Pinnacle quote.

### 5.3 Trigger

What 1 unit is worth [C], normal approximation, `dp ≈ φ(z)/σ`:

| Market | σ used | At the main line | At an 85% rung |
|---|---:|---:|---:|
| NBA spread | 12 (`engine/blowout.py:27` [V]) | 3.3 pp | 1.9 pp |
| NBA total | 18 [P] | 2.2 pp | 1.3 pp |
| NCAAB total | 17 [P] | 2.3 pp | 1.4 pp |
| NFL spread | 12.5 (`NEGATIVE_RESULTS.md:1970` [V]) | 3.2 pp | 1.9 pp (key numbers change this) |
| NBA player points | 7.5 [P] | 5.3 pp | 3.1 pp |
| NBA assists | 2.5 [P] | 16 pp | 9 pp |
| MLB total (runs) | 4.4 [P] | 9 pp | 5 pp |
| NHL total (goals) | 2.3 [P] | 17 pp | 10 pp |

Break-even move ≈ fee (0.9c at 85c) + half-spread (~0.75c [P]) + margin (1c) ≈ 2.7 pp. So NBA spreads need about 1.4 points and NBA totals about 2.1. In NHL and MLB, moves are mostly price-only and a line-unit rule rarely fires.

**Primary trigger [H]:** `|Δp_rung| ≥ fee + half_spread + 0.01`, where `Δp_rung` is the change in sharp-implied probability **at the Kalshi rung**, including price-only moves.
**Secondary, pre-registered:** the brief's raw ≥ 1.0 point/unit rule, reported separately.
**Hygiene:** first trigger per event × market per 30 min; drop reopen-after-suspension moves unless labelled; record reversals within 5 min.

### 5.4 Mapping to a rung

| Market | Mapping |
|---|---|
| Spread/ML | Empirical margin pmf around the line, key-number aware for football (CLA-002 §4.7). Not a normal |
| Total | Empirical residual pmf by sport |
| Counting props | `nb_mean(line, p_nv, α)` then exact tail; `N+` means `X ≥ N` |
| NHL goals | Poisson/Skellam anchor as in `recorder/kalshi_alt_paper.py:43-48` |

Added latency in replays: 60s on top of the historical snapshot time (also run 0s and 180s).

### 5.5 Kalshi side

- **Measurement:** pull 1-minute candlesticks after settlement. The repo already calls the candlestick endpoints at hourly resolution (`research/mlb_specialist/scripts/pull_kalshi_candles.py:28`) [V]; 1-minute support and retention for these series must be confirmed [U].
- **Fill realism:** on a live trigger, burst-poll only that event's rungs every 5–10s for 15 min, plus one matched untriggered event as control. A full-board sweep takes about 55s (`quote_time_log/README.md:9`), so it cannot serve as the fast feed.
- **Shared IP:** cap the poller's request rate and back off on 429, so it never starves the recorder. Public unauthenticated GETs only.

### 5.6 Phase 0 kill test (do this first)

Universe: Dec 2–25 slates, rungs with side ask 0.75–0.93 and spread ≤ 5c, NBA/NHL/NCAAB/NFL. Entry at the **worst** side ask in the first candle ending after `t0 + 60s`.

Endpoints, game-clustered:

1. **`markout_mid`** (primary): Kalshi side mid at T-15m (or +30 min if live) − entry ask − fee. It does not assume the sharp book is right.
2. **`markout_fair`**: later sharp fair − entry ask − fee.
3. **`t_half`**: minutes for Kalshi mid to cover half of `Δp_rung`.
4. Controls: placebo triggers at random times on the same tickers; the reverse direction (does Kalshi move first?).

| Verdict | Rule |
|---|---|
| Proceed | `markout_mid` ≥ +1.0c with 95% lower bound > 0, ≥ 200 triggers, ≥ 60 games, ≥ 14 dates, placebo null |
| Kill | 95% upper bound < +0.5c |
| Inconclusive | Otherwise; continue forward capture, no live build |

Power [C, with SD of markout 4c as P]: detecting 1c needs about 125 independent triggers; with within-game clustering plan for 250+. A hit-rate test of +2 pp at p = 0.85 needs about 2,500 independent legs, so price markout comes first and settlement ROI second.

### 5.7 Combos

No public stream of combo quotes exists in the repo's sources. Synthetic leg products are not executable, and earlier "edges" built on them were killed (commits `07007884a`, `fbe3affc2`). Log real RFQ quotes passively **only when the owner's existing placer requests them**, next to the latest sharp snapshot. Research code never requests an RFQ. Until ≥ 100 such pairs exist, make no combo-lag claim.

### 5.8 Ending ask-copy pricing

The gate already rejects zero-model echo legs (`research/live_snipe/preplacement_gate.py:518-540, 1955-1958`), but it infers copying from numeric equality, and its docstring keeps a pregame equality exception. Declare provenance instead:

```
p_source ∈ { model, sharp_derived, blend, market_copy, none }
```

| Rule | Detail |
|---|---|
| Only `model`, `sharp_derived`, `blend` may carry an edge claim | `market_copy` is display-only; `p` stays null in edge columns |
| `sharp_derived` needs | anchor book, `anchor_age_s` within §5.2, market open, and for live legs a game state no newer than the anchor |
| `blend` needs | weights fitted walk-forward, and its Kalshi-ask weight disclosed (`cal_prob` blends the ask, `quote_time_log/README.md:25`) |
| Anything else | Abstain (fail closed) |

This removes ask copies by **refusing to price**, not by guaranteeing a better price. A delayed in-play sharp quote can be worse than the Kalshi ask; treat live `sharp_derived` as unproven until Phase 0 is repeated in-play.

## 6. Module D: tail variance

### 6.1 Why variance, and how much

Change in rung probability when true SD is `k` × assumed SD [C]:

| p | k = 0.90 | k = 0.95 | k = 1.05 | k = 1.10 |
|---:|---:|---:|---:|---:|
| 0.80 | +2.5 pp | +1.2 | −1.1 | −2.2 |
| 0.85 | +2.5 | +1.2 | −1.2 | −2.3 |
| 0.90 | +2.3 | +1.1 | −1.1 | −2.2 |
| 0.93 | +2.0 | +1.0 | −1.0 | −2.0 |

A feature that shifts SD by under 5% cannot pay the fee.

### 6.2 Shared model [H]

```
μ_i   = solved so that P(X > main_line) = sharp p_nv            # market owns the mean
log α_i (or log σ_i) = a_stat + b' x_i  (ridge, shrunk to stat level)   # features own the dispersion
p_rung = 1 − F(k − 1; μ_i, α_i)
```

- **Families:** NB for overdispersed counts; a minutes mixture on top; for makes, attempts (NB) × makes | attempts (beta-binomial), because NB cannot express under-dispersion.
- **Baseline:** identical anchor with constant dispersion per stat. Features must beat that, not an unanchored model.
- **Mean-vs-variance diagnostic:** on high-probability legs, a mean error moves YES and NO gaps in **opposite** directions; a spread-too-wide error moves both the **same** way. In the tracker, NCAAB totals show hit − model of −4.8 pp (YES) and +3.8 pp (NO) (`report_2026-12-26.md:62-63`), which points to a mean bias, not variance. NBA props are positive on both sides (`:51-58`), consistent with PMFs that are too wide. Both are hypotheses: the rows are seed-mixed and price-mix confounded.

**Screens, in order:** V1 history (no Kalshi): better rung-ladder log score than constant dispersion, CI excluding 0, in two seasons. V2 Kalshi forward: better Brier/log loss than the Kalshi **mid**. V3 economic: ask + fee ROI. FBQ-457 passed something like V1 and failed V2, so V1 alone means nothing for betting.

### 6.3 NCAAB (run first among variance tests)

- **Why first:** thousands of games per season and a local closing-line file (`data/cbb/closing_lines.parquet`, existence checked only). Depends on KenPom dated history.
- **Features (as of the morning):** expected tempo, both 3PA rates (offence and allowed), FT rate, turnover rate, |spread|, season phase.
- **Scale check [C on stated assumptions]:** a 34% three has per-shot variance ≈ 2.02 points²; a 51% two ≈ 1.00. Moving 3PA rate 0.30 → 0.45 raises SD about 6%; 64 → 74 possessions raises it about 7.5%. Together at the extremes ≈ 14%, roughly 3 pp at an 85c rung. Typical matchups move far less, and the market may already price it.
- **Model:** `log σ` for margin and total residuals against the close; Student-t residuals.
- **Do not:** widen NCAAB total tails globally (MR-40, `dec25_final_postmortem.md:311`). Conditional narrowing or widening must pass V1–V2.
- **Not new:** tempo *mismatch* and games-played dispersion (§1.2). The new part is tempo × 3PA rate on dispersion.

### 6.4 NBA (`KXNBA3PT`, `KXNBAPTS`)

| Component | Design | Prior to respect |
|---|---|---|
| Garbage time | Recompute from PBP with CTG's published rule (4th quarter; margin ≥ 25 early, ≥ 20 mid, ≥ 10 late; few starters on floor) [U, verify exact text]. Use filtered rates for skill, unfiltered minutes for exposure | L8 |
| Shot location | Attempts split corner-3, above-break-3, rim, mid; player share × opponent allowed share, shrunk | 3PA funnel rejected as a mean factor |
| Defensive matchup, screen navigation (BBall Index) | Enters dispersion only. Forward-only unless dated history exists | L2 |
| Blowout | Use CoS-085C margin mixture conditioned on spread. **No fixed starter-minutes haircut** | Dec 16 KEEP OFF |
| Minutes | Starter/bench mixture with short-night component; minutes volatility as a dispersion covariate | Best screen in the 3PT study |

First experiment: add shot-location and filtered-rate terms to CoS-085C and test whether conditional 3PM and PTS log score improves on 2025-26. If not, stop before touching Kalshi.

### 6.5 NFL and NCAAF (capture now, test in 2027)

- Remaining games this season are too few for a tail test [H]. Capture and build priors only.
- **Features:** defence man/zone rate, receiver and QB splits by coverage (heavily shrunk), pass-block and pass-rush quality. "Win rate" naming differs between PFF and ESPN [U]; store the vendor's exact metric name.
- **Variance channel:** pressure → sacks/turnovers → wider passing and receiving yards; lopsided fronts → game script → rushing attempts.
- **Targets:** `KXNFLRECYDS`, `KXNFLREC`, `KXNFLRSHYDS` with hurdle + skewed yardage, not normal.
- **Priors:** man/zone (prior season) and pressure mismatch already rejected as mean factors. Only the dispersion use is new.

### 6.6 NHL (`KXNHLPTS`, game totals and spreads)

- Features: 5v5 xGA/60 and xGF/60 (score-adjusted), starter GSAx posterior with its uncertainty, confirmation status, rest.
- Model: team goals with a shared-pace latent; mix over starter identity before confirmation; separate empty-net process for margin and total tails.
- Player points NO rungs inherit team-goal dispersion through TOI share.
- Priors: goalie quality and the chaos composite are null against Kalshi (§1.2). Run only V1 until it shows something those did not.

### 6.7 MLB (parity hooks before Opening Day, 2027-03-24)

Follow `research/mlb_specialist/PLAN.md`. Add to its schema now:

| Hook | Point-in-time rule |
|---|---|
| Park | Prior-season factors |
| Weather | Forecast issued before first pitch, with issue time; roof state |
| Umpire | HP assignment only from a timestamped pregame capture |
| Bullpen | Pitch counts and appearances from prior days |
| Starter and lineup | Confirmation timestamp; re-forecast on change |

Runs and strikeouts: NB or plate-appearance simulation with starter-length mixture. The plan notes 2026 Kalshi settled markets and hourly candles are retrievable, usable for calibration.

## 7. Exact fee accounting

Two conventions coexist [V]:

| Convention | Formula | Where |
|---|---|---|
| **Order-level centicent (use this)** | `ceil_centicent(C·P + 0.07·C·P·(1−P)) − C·P` | `preplacement_check.py:112-129`, `scripts/placer_gate.py:17` |
| Sell / cash-out | `net = floor_centicent(C·P − 0.07·C·P·(1−P))` | `scripts/cashout_combo.py:85-109` (docstring: matched 3 real cash-outs) |
| Legacy cent-ceil per contract | `ceil(7·P·(1−P)) / 100` | `models/lab/kalshi_alt.py:12-15`, `engine/venue.py:6-16`, `engine/shadow_fixes.py:114`, many studies |

Per contract at C = 1 [C]:

| P | Centicent fee | Cent-ceil fee | Break-even (centicent) |
|---:|---:|---:|---:|
| 0.75 | 0.0132 | 0.02 | 0.7632 |
| 0.80 | 0.0112 | 0.02 | 0.8112 |
| 0.85 | 0.0090 | 0.01 | 0.8590 |
| 0.90 | 0.0063 | 0.01 | 0.9063 |
| 0.93 | 0.0046 | 0.01 | 0.9346 |

Cent-ceil is conservative by up to about 0.9c, which matters when the gate is +1.0c.

Rules for `eval/fees.py` [H]:

1. Primary: centicent, with actual C. Report cent-ceil beside it for comparison with old studies.
2. Check each series' `fee_type` and `fee_multiplier` before use (`recorder/kalshi_alt_paper.py:37-39`); unknown → refuse. Maker-fee series use a separate rate (0.0175 in FBQ-234) [V as used there; current schedule U].
3. NO ask = `1 − yes_bid`.
4. **Combos:** fee applies once to the combo price, not per leg. As a share of stake it is about `0.07·(1−P)`, near 7% on long tickets.
5. `ROI = Σ(settlement_value − ask − fee) / Σ(ask + fee)`; `scalar` legs use their settlement value and are never treated as refunds (`report_2026-12-26.md:5`).
6. The 0.07 rate and rounding come from repo code; Kalshi's current schedule was not re-checked here.

## 8. Walk-forward OOS protocol

1. **Unit and splits:** `slate_date_et`, expanding window. Every fit (dispersion, key-number multipliers, thresholds, blend weights) uses strictly earlier slates.
2. **Exposure:** Dec 2–25 outcomes are already heavily examined. Phase 0 price results there are screening only. Confirmation is forward, from the PREREG commit.
3. **Excluded:** 2026-11-28/29, as existing studies do.
4. **Arms:** A0 Kalshi mid; A1 sharp-anchored constant dispersion; A2 feature dispersion; A3 = A2 + steam state.
5. **Endpoints, in order:** price markout; log loss and Brier vs A0; reliability in 0.75–0.93 by sport × family × side; ask + fee ROI.
6. **Inference:** 2,000-draw game-clustered bootstrap, seeded; date-clustered beside it; both must exclude 0. Same-game rungs never count as independent.
7. **Multiplicity:** one BH q = 0.10 family per module, Holm reported. One confirmatory look.
8. **Minimums:** ≥ 100 games and ≥ 14 dates for Kalshi claims; below that the label is TOO SHORT.
9. **Sensitivities:** latency 0/60/180s; fee convention; DNP as settlement value and as loss; drop the largest game.

| Gate | Requirement | On failure |
|---|---|---|
| G0 data | Leak tests pass; ≥ 95% of in-scope Kalshi events mapped; poll gaps reported | Fix before any metric |
| G1 lag | §5.6 proceed rule | No live poller beyond capture |
| G2 dispersion | V1 passes | Drop the feature |
| G3 market | A2 or A3 beats Kalshi mid on log loss, CI excluding 0, forward | Display or risk use only |
| G4 money | ROI after fee > 0, CI excluding 0; no worse calibration in any sport with n ≥ 500 | No promotion |
| G5 wiring | Owner approval; separate change to the gate; shadow ≥ 30 slates | Stay paper |

## 9. Prioritised backlog (Freebuff / OpenCode)

IDs are provisional (`C6-`); the queue owner assigns FBQ numbers. Sizes are relative (S/M/L). Every item: additive files only, no database, fixed seeds, tests with `tmp_path`.

| Pri | ID | Tier | Size | Deliverable | Acceptance tests |
|---|---|---|---|---|---|
| P0 | C6-01 | Owner | S | Clear B1–B4; one book-discovery call | Written list of available books and permitted vendor access; no key in any file or log |
| P0 | C6-02 | OpenCode | S | `pit/timekeys.py`, `pit/asof.py`, `eval/fees.py` | §4.3 L1, L2, L5 tests; fee fixtures equal `kalshi_taker_fee` for C ∈ {1, 10, 100} and `net_cashout_proceeds` for sells |
| P0 | C6-03 | OpenCode | M | Vendor snapshot adapters (KenPom first) | Re-run is idempotent; changed file appends; missing login or markup change fails loudly with 0 rows written |
| P0 | C6-04 | Freebuff | M | Phase 0 lag study (§5.6), PREREG first | PREREG hash precedes scoring; candle-shift test (L9); placebo reported; credits spent ≤ cap; verdict is Proceed / Kill / Inconclusive |
| P1 | C6-05 | OpenCode | M | Bounded 60s capture pilot: featured lines + NBA/NHL props, 7 days | Disk ≤ 2 GB; poll success ≥ 98%; recorder unaffected; measured refresh interval per book |
| P1 | C6-06 | Freebuff | L | NCAAB dispersion V1 (KenPom × 3PA rate) | As-of join asserted; two season folds; constant-σ baseline; result logged either way |
| P1 | C6-07 | OpenCode | S | `p_source` contract in research outputs; report of ask-copy legs per slate | Fixtures: equality, shaded-under-ask, stale anchor, suspended market all abstain |
| P2 | C6-08 | Freebuff | L | NBA shot-location + filtered-rate extension of CoS-085C | Reproduces CoS-085C 2025-26 scores within tolerance before adding terms; V1 verdict |
| P2 | C6-09 | OpenCode | M | Triggered burst poller and lag logger | **Only if C6-04 says Proceed.** Rate cap enforced; control events logged |
| P3 | C6-10 | Freebuff | M | NHL dispersion V1 (xGA/60, GSAx uncertainty) | Model version pinned; confirmed-goalie timing test |
| P3 | C6-11 | OpenCode | M | MLB point-in-time schema hooks | Weather without issue time is rejected; doubleheader mapping test |
| P4 | C6-12 | Freebuff | L | NFL/NCAAF coverage and line-play dispersion priors (2027) | Revised-data label on any historical result |

**Order:** C6-01 to C6-04 together. C6-03 is time-critical because history cannot be recovered. C6-05 can start alongside C6-04 at small cost, since historical snapshots are only 5-minute and finer resolution exists only if captured.

**Already queued, do not duplicate:** `FBQ-703` (scalar/DNP tax) and `FBQ-704` (ladder diversifier, inclusive-boundary NO penalty) (`research/idea_invention/daily_log.md:35-36`).

## 10. Decisions needed and open unknowns

**Owner decisions**
1. Supersede standing order 25, and confirm the key rotation.
2. Which vendors permit automated export.
3. Approve a 2 GB storage cap and one new polling process.

**Not verified in this work**
- Any live Odds API behaviour: book list, Circa/BookMaker, in-play Pinnacle latency, refresh rates, historical depth.
- Kalshi 1-minute candlestick retention for these series, and the current fee schedule.
- Every vendor's fields, history, revision policy and terms.
- Contents of any data file or database; file names and sizes only.
- The σ values marked [P] in §5.3, and the markout SD in §5.6.
- The origin of the stray `odds_hist.db?mode=ro` file.

**Main risks**
- Phase 0 may kill the lag idea. That is a useful result and saves the live build.
- Kalshi may lead Pinnacle in some markets; the reverse-direction control is there to show it.
- Dispersion features may pass history and fail against the mid, as FBQ-457 did.
- Fifteen-plus sport × family × side cells invite false positives; keep the families pre-registered and small.
