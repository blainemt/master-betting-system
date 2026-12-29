# CLA-017 — Polymarket Sports Sharp-Trader & Combo-NO Microstructure Integration

**Author:** Claude Architect, Worker 4 (Fable 5.2) · **Date:** 2026-12-26 (PT) · **Kind:** research / spec only
**Scope:** how to turn the Polymarket top-50 sharp-wallet monitor and the combo-NO (parlay seller) findings into a real-time Kalshi poison-leg veto and sharp-agreement boost for NBA, NFL, NHL, NCAAB and MLB.
**Status:** nothing here is wired, placed, or edited in production. No live SQLite DB was opened. No git commit or push. No secrets read.

**Evidence tags** (same convention as CLA-002): **[V]** verified by reading a file in this repo today; **[C]** computed here from [V] numbers, arithmetic shown; **[H]** hypothesis or initial parameter that must be fixed in a pre-registration before any out-of-sample (OOS) read.

**How the numbers were produced.** Python and DuckDB execution were blocked by the sandbox permissions in this run, so every statistic in §1 comes from single `rg` extracts and hand tallies over one snapshot of `live_sharp_consensus.json` (`generated_at_utc 2026-12-26T20:37:10`, 12:37:10 PT). I did not run any script. An unexecuted, untested profiling script is left at `reports/CLA-017_scripts/q01_consensus_profile.py` for Freebuff to run and check my tallies (ticket T01). The file was overwritten at 13:05:43 PT while I was working, so the §1 numbers cannot be re-derived from disk; that is itself finding F6.

---

## 0. Bottom line

1. **Do not wire the current "N sharps on side" field into any veto or boost.** In the 12:37 PT snapshot it does not measure independent sharp opinion. 27 of the 50 wallets held nothing, 5 wallets running season-long futures books held 54% of live positions, and nearly all same-day game "consensus" in US sports came from one group of six high-frequency wallets, four of which have near-identical account footprints [V, §1.2–1.3].
2. **Per-market side counts are wrong even in sign for ladder markets.** The same wallets hold opposite sides of adjacent spread rungs in the same game. The "4 sharps on Pittsburgh +10.5, 0 opposing" record was built by wallets that had bought James Madison −11.5 about twelve hours earlier [V, §1.4]. The correct object is each wallet's payoff profile over the game's margin or total, not a head count per rung (§7.1).
3. **Coverage against the brief's five sports is thin today.** Of 178 markets with two or more wallets on a side, 29 are dated game markets in NBA/NFL/NHL (9 games), 0 are NCAAB (no `cbb-` slug in the file) and 0 are MLB (off-season). Only 3 of those 29 have two independent wallet groups on the consensus side under a strict grouping, 13 under a loose one [V/C, §1.5].
4. **There is no usable history.** The monitor overwrites one JSON roughly every 24–30 minutes and logs a 20-row top-20 summary. Pre-game state is destroyed when a market resolves. No backtest of this signal is possible until a point-in-time archive exists, and the wallet list itself was selected on outcomes through Dec 26, so only trades after the list freeze (2026-12-26 05:35 PT) are OOS [V, §1.6, §12].
5. **Expected effect size is modest and worth testing, not assuming.** A median repeatable sharp (settled ROI 4.7% at a 0.56 entry) corresponds to about 0.108 logit of edge, which is −1.4 pp on an 85c leg; a 0.20-logit signal is −2.7 pp [C, §6.4]. Replacing one such leg on a ticket lifts ticket hit probability by about 3.3% relative [C]. Detecting a 4 pp veto effect on Kalshi outcomes needs about 740 opposed legs after clustering [C, §13.4], which is months at today's arrival rate. The design therefore tests on Polymarket's own markets first (thousands of positions per week) and uses Kalshi closing-line value as the first transfer check.
6. **Combo-NO findings are a pricing benchmark and a retail-demand map, not a per-leg sharp opinion.** Combo titles do not expose leg sides [V]. The two specialist sellers' ROI implies parlay buyers on Polymarket lose roughly 5.6% to 14% per dollar on ~3-leg combos, i.e. about 1.9% to 5.0% per leg [C, §10.1]. Kalshi's measured median RFQ fill/fair of 0.640 is 1.5% to 2.2% per leg at 20–30 legs [C], the same order as the cheaper Polymarket seller.
7. **Recommended path:** build the archive and the Polymarket↔Kalshi crosswalk now (tickets T01–T04), run shadow-only for at least 21 slate dates, and promote in four gated steps (§14). The first deliverable Blaine would see is an advisory tag on the ticket report, never an automatic change to `model_p` or `cal_p`.

---

## 1. What the live data actually contains

All figures in this section are from the 12:37:10 PT snapshot unless stated.

### 1.1 Snapshot inventory [V]

| Item | Value |
|---|---|
| Wallets tracked / with errors | 50 / 0 |
| Wallets with a live sports position | 23 |
| Live sports positions kept (≥ $100 entry cost) | 1,114 |
| Dust positions excluded / hedged both-sides excluded | 1,514 / 101 |
| Markets touched (holding or 24h trade) | 1,702 |
| Markets with ≥ 2 wallets on the same side | 178 (63 with ≥ 3, 115 with exactly 2) |
| HTTP requests / elapsed | 123 / 19.5 s |

Markets touched by sport label: Soccer 880, NFL 243, NBA 220, NCAA 90, NHL 72, MLB 3, all other labels 194 (sum 1,702) [V].

### 1.2 Who is actually live [V/C]

| Group | Wallets | Live positions | Share | Entry notional | Share |
|---|---:|---:|---:|---:|---:|
| Futures-dominated books: TimeTraveler 290, ndb1 181, leegunner 104, Gucky-45 24, Mikal25 6 | 5 | 605 | 54.3% | $752,107 | 51.9% |
| High-frequency game-day group: Venusian 96, LightParadox 91, Limousin 87, MadridTime 83, LuckyLoo 36, 0x99F0… 35 | 6 | 428 | 38.4% | $383,978 | 26.5% |
| All other active wallets | 12 | 81 | 7.3% | $313,070 | 21.6% |
| No live sports position | 27 | 0 | 0% | $0 | 0% |
| Total | 50 | 1,114 | | $1,449,156 | |

Notes. "Futures-dominated" is based on their multi-holder markets: every market these five share inside the ≥ 2 block is a season-long future (NBA Finals, NFL championship, Champions League, playoffs, relegation). Their single-holder positions were not audited. The 27 inactive wallets include most of the marquee directional names from the forensics report (GetsOnBase, Hugewinner, Supah9ga, hot2trot, kch123, gmpm, ErnstBlofeld, lo34567Taipe, afghj2421).

By stated specialty in `2026-12-26_polymarket_sports_sharps_forensics.md`, the 50 split Soccer 25, NFL 8, NBA 7, NHL 3, NCAA 3, MLB 3, Tennis 1 [C from the shortlist table]. Half the list is soccer-first.

### 1.3 The game-day "consensus" is one group, not several [V]

- **Composition.** In every dated NBA, NFL and NHL market with ≥ 3 wallets on a side, the majority of holders are from the six-wallet group. Across all 29 dated NBA/NFL/NHL records with ≥ 2 wallets on a side, an outsider is on the consensus side in only three (tmoneeey on Bengals −7.5, soonand on Trail Blazers–Wizards Over 223.5, chongchong37 on Hornets +5.5).
- **Account footprints.** From `verified_sharp_wallets.json`:

| Wallet | Distinct markets (all categories) | Settled sports markets (capped) | Win rate | Cost-weighted entry | Both-sides share | Sell ratio | Settled ROI (capped slice) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Venusian | 44,820 | 8,463 | 0.5109 | 0.6053 | 0.1276 | 0.0 | 17.4% |
| Limousin | 44,266 | 8,484 | 0.5107 | 0.6236 | 0.1238 | 0.0 | 12.5% |
| LightParadox | 44,522 | 8,501 | 0.5079 | 0.6084 | 0.1249 | 0.0 | 4.7% |
| MadridTime | 44,173 | 8,432 | 0.5074 | 0.6104 | 0.1335 | 0.0 | 3.3% |
| LuckyLoo | 124,261 | 8,918 | 0.4967 | 0.6324 | 0.0911 | 0.0 | 21.5% |

  Four wallets sit within 1.5% of each other on market count and within 0.4 pp on win rate. Limousin and MadridTime have all-time sports PnL equal to month PnL, so both are under a month old on the board. All five have `positions_complete: false`, so their ROI is measured on the most recent slice only. A 4× ROI spread across four near-identical accounts is more plausibly truncation noise than skill difference.
- **Timing and price.** Pistons–Bulls Under 226.5, the top NBA record ("5 sharps, 0 opposing, $3,724"): the five wallets first entered between 17:53:37 and 18:21:47 UTC (28.2 minutes apart). Three paid exactly 0.5300 per share (641.0562/1,209.54; 620.66/1,171.0566; 466.90/880.9433), the other two 0.5284 and 0.5247. The whole position was built inside the last 24h (24h buy USD equals notional).
- **Not perfectly identical.** The group sometimes splits: Virginia–Northwestern moneyline has Venusian and LightParadox on Virginia with Limousin on Northwestern; Union Saint-Gilloise has LuckyLoo, Venusian and 0x99F0… on No with Limousin and MadridTime on Yes. So this is a shared strategy or operator with per-wallet variation, not one mirrored account.

Conclusion for design: count groups, not wallets. Whether the six are one group or three is an empirical question for ticket T05; until then the effective number of independent opinions behind a typical US game-day record is 1.

### 1.4 Ladder positions are payoff profiles, not sides [V/C]

James Madison (away) vs Pittsburgh, bowl game, slug stem `cfb-jmad-pitt-2026-12-26`. Consensus records in the snapshot:

| Market | Consensus side | Wallets on / against | Avg entry |
|---|---|---|---:|
| JMU −3.5 | Pittsburgh | 2 / 0 | 0.324 |
| JMU −7.5 | Pittsburgh | 3 / 0 | 0.448 |
| JMU −9.5 | Pittsburgh | 2 / 0 | 0.456 |
| JMU −10.5 | Pittsburgh | 4 / 0 | 0.535 |
| JMU −11.5 | James Madison | 3 / 0 | 0.428 |
| JMU −14.5 | James Madison | 4 / 0 | 0.434 |
| Pitt −3.5 | James Madison | 4 / 0 | 0.820 |
| Pitt −4.5 | James Madison | 3 / 0 | 0.825 |
| Moneyline | James Madison | 3 / 2 | 0.837 |

The "consensus" flips between −10.5 and −11.5, and it is the same wallets on both sides of the flip:

| Wallet | JMU −11.5 (YES side): shares, cost, price, first entry (UTC) | Pitt +10.5: shares, cost, price, first entry (UTC) | Cost of one paired share |
|---|---|---|---:|
| Limousin | 976.41, $364.77, 0.3736, 04:36:25 | 1,714.42, $918.26, 0.5356, 16:16:40 | 0.9092 |
| MadridTime | 817.00, $277.14, 0.3392, 05:01:40 | 4,686.24, $2,529.52, 0.5398, 17:00:44 | 0.8790 |

A paired share pays $1 unless JMU wins by exactly 11. The second leg was bought 11.7 and 12.0 hours after the first. Whatever the intent (scalp, hedge, or a model buying each rung it thinks is cheap), reading "4–0 on Pittsburgh +10.5" as four sharps believing Pittsburgh covers is wrong. By the snapshot, Pittsburgh +10.5 was 0.32 and JMU −11.5 was 0.655; the snapshot does not record whether the game had started.

The same pattern appears in the NBA: Trail Blazers −7.5 has 3 wallets on the Blazers, Trail Blazers −6.5 has 3 on the Wizards, Trail Blazers −8.5 has 3 on the Blazers, and the moneyline has 3 on the Wizards at 0.29 [V].

Also [V]: in at least 9 of the 178 records the 24h flow leader is the opposite side from the holding consensus (for example Trail Blazers −6.5: holdings Wizards, flow Trail Blazers).

### 1.5 Coverage against the brief [V/C]

Dated game markets with ≥ 2 wallets on the same side, 12:37 PT:

| Sport | Markets | Games | Notes |
|---|---:|---:|---|
| NBA | 20 | 6 (DET–CHI, POR–WAS, MEM–LAC, IND–UTA, NOP–BKN, CHA–ATL) | totals, spreads, moneylines |
| NFL | 8 | 2 (CIN–IND, WAS–MIN), both Dec 27 | |
| NHL | 1 | 1 (DET–NSH total 7.5) | the three NHL specialists were inactive |
| NCAAB | 0 | 0 | zero `cbb-` slugs in the file; the "NCAA" label is 85 `cfb-` slugs plus futures |
| MLB | 0 | 0 | 3 MLB markets, all futures |
| Subtotal, brief sports | 29 | 9 | one further two-wallet totals market at the block boundary was not classified |
| CFB (not in the brief) | ≈ 33 | 5 | bowl games |
| Soccer games and all futures | ≈ 116 | | remainder of the 178 |

Independent-group yield inside the 29: with the six HF wallets treated as one group, 3 markets have ≥ 2 groups on the consensus side. With only the four near-identical wallets merged and LuckyLoo and 0x99F0… counted separately, 13 do [C].

Player props [V]: the classifier tags 65 markets "Player Prop". The first 22 by file order are season-long (for example "Will Trevor Lawrence have 3,774.5+ passing yards in the 2026-27 NFL regular season?"), each with one holder. Game-day props do exist on Polymarket with a parseable slug (seen in the 13:05 PT overwrite: `nfl-cin-ind-2026-12-27-recyd-tyler-warren-49pt5`, `nba-den-gsw-2026-12-25-points-cameron-johnson-11pt5`, `nfl-la-sea-2026-12-26-anytime-td-jaxon-smith-njigba`), but there are only seven among the 272 dated NBA/NFL/NHL slugs in that file, and none in the multi-wallet block. The forensics report agrees: 4,630 prop positions and $2.54M cost across all 140 repeatable sharps, against $2.84B on game moneylines [V]. Kalshi tickets lean on prop alt rungs, so the direct overlap is game lines only; props need the indirect channel in §9.

Position sizes are small [V]: the 29 brief-sport records range from about $377 to $12,217 of combined entry cost; the top NBA record is $3,724.

### 1.6 Monitor defects that block real-time or backtest use [V]

| # | Defect | Evidence | Consequence |
|---|---|---|---|
| F1 | 24h trade window is truncated for the busiest wallets | `TRADE_ROWS = 1000`; eight wallets report exactly 1,000 trades in 24h (definitelyNotBot, LuckyLoo, Venusian, 0x99F0…, Limousin, LightParadox, Kyn008, MadridTime) | `sharp_buy_usd_24h` and the flow leader cover less than 24h for exactly the wallets that drive consensus |
| F2 | Position paging is capped | `MAX_POS_PAGES = 3` × 500 rows, and `status=OPEN` also returns settled-unredeemed rows | wallets with many unredeemed losers can have live rows dropped |
| F3 | No game start time, no in-play flag | not in the schema | `current_price` and new entries after tip reflect live score; pre-game and in-play are indistinguishable |
| F4 | No maker/taker information | activity rows carry none (also noted in the parlay study) | a passive fill and an aggressive bet look the same |
| F5 | History is a summary | `corpus/sharp_monitor_history.jsonl`: 20 rows, each `{ts, counts, top-20 titles + consensus}`; no wallets, prices, slugs or condition IDs. The first row (05:33 PT) has 2,507 markets / 575 multi / 3,882 positions, while the 05:35 PT run in the forensics report shows 1,113 positions, so the counting rules apparently changed between rows (my inference: dust and hedge filters were added) and rows are not comparable | nothing can be graded |
| F6 | Snapshot is overwritten in place | 12:37:10 PT file replaced at 13:05:43 PT during this run; the Pistons–Bulls record moved from line 868 to 1,092 and the Trail Blazers–Wizards markets dropped out of the multi-wallet block | pre-game state is unrecoverable once a market resolves |
| F7 | Cadence is irregular and slow | 20 history rows between 05:33 and 13:05 PT (mean spacing about 24 min; the last gap was 28.5 min) | too slow for a T−5 min freeze |
| F8 | Sport label merges CFB and CBB into "NCAA"; some futures land in "Soccer" or "Other/Unknown" | "Will Kansas City Chiefs win the 2026 AFC West?" is labelled Soccer | per-sport statistics need the slug parser in §5, not the label |

### 1.7 What the combo study does and does not identify [V]

From `2026-12-26_polymarket_parlay_traders.md` and `parlay_traders.json`:

- Two true combo specialists, both parlay sellers: MumiaTriste (+$2,195,094 realized combo PnL on $46.01M volume, 4.75% on leaderboard PnL; 100% BUY NO; median 3 legs; median NO price 0.75; last fill Nov 3) and trinity1248 (+$745,441 on $42.13M, 1.71%; 96.1% of dollars on NO; median 3 legs; median NO price 0.765; active Dec 26; mostly soccer).
- A third wallet with the same style lost: Jsram, −$113,582 on combos, median NO price 0.63.
- Combo fills are visible in `/v2/activity` with `is_combo: true` and a title that joins leg market titles with ` AND `. There is no structured leg list and no leg side for totals, spreads or "A vs. B" moneylines. US legs do occur in sampled titles ("Spread: Bears (-13.5) AND Spread: Bills (-2.5) AND Chiefs vs. Bengals AND Spread: Jaguars (-6.5)").
- Per-combo win/loss is not exposed. Only account-wide `realized_combo_pnl` is.

So combo data tells us what a competitive parlay seller charges and which markets retail parlay demand concentrates on. It does not tell us which leg a sharp thinks is wrong.

### 1.8 Priors already on file [V]

| Source | Finding | Bearing on this spec |
|---|---|---|
| MASTER_FINDINGS summary table, `sharp_line_signals.md` | Sharp-vs-retail no-vig disagreement −0.36 pp (q 0.48); logit composite +2.07 pp (q 0.011) but best-price ROI +0.35% with CI including zero. NO EDGE | Sharp-book information has not produced ROI here. Prior for a Polymarket version should be skeptical; a veto has a lower bar than an edge |
| MASTER_FINDINGS FBQ-731 (2026-12-26) | Minute-scale cross-venue lag test failed closed: "Polymarket sharp-wallet orderflow local=False", cross-venue timestamped overlap = 0 | Same blocker as F5/F6. Data capture is the first ticket |
| NEGATIVE_RESULTS 2026-10-20, NFL game lines | Our model adds nothing beyond the closing market on NFL sides and totals | On game lines the market is the anchor; a sharp signal is an adjustment to the market, not to our model |
| Forward tracker README, Known gaps | NBA/NHL game lines are not logged because there is no model probability (alt-ladder cells use ask only, w = 0) | The only place the sharp signal overlaps directly (game lines) is where we currently have no independent p |
| NEGATIVE_RESULTS MR-78 (2026-12-24) | NCAAB spread YES where our model is ≥ 15 pp below ask: pooled +9.6% ROI, late holdout CI spans zero. NULL | Disagreement subsets decay; require a late holdout |
| NEGATIVE_RESULTS FBQ-703 | No veto or haircut rule on DNP risk passed OOS lift with clustered CI across ≥ 15 games | Veto rules have failed before on coverage; set coverage gates up front |
| CLA-002 §8 | Outright bans on small negative correlation cost 2–5 points of ticket hit rate; decision rule is a replacement test, the score is a screen | A sharp veto should trigger the replacement test, not a ban |
| MODEL_BLUEPRINT Layer 1 | Market prices are kept separate and never silently mixed into the pure model p | The signal lives in a labelled blended variant and in flags |

---

## 2. Design principles

1. **Positions become payoff profiles per game, per wallet group.** No head counts per market.
2. **Skill is a shrunk logit edge per group × sport × market family**, estimated only from positions settled before the as-of date, with the lower credible bound used as the weight.
3. **Information decays with price.** If the price has already moved past the sharps' entry, the residual signal is reduced by that move.
4. **Asymmetric use.** Opposition can remove a leg through the CLA-002 replacement test. Agreement never raises a probability until a separately certified blended bucket exists; before that it only lifts a trap flag or breaks ties.
5. **Point-in-time everything.** Every feature is reconstructed from an append-only archive as of a freeze time strictly before tip. ET slate dates come from game start times.
6. **Fail-safe direction.** Stale or missing data means no veto is asserted and no boost is applied; the ticket report says the signal was unavailable.
7. **Shadow first, one-look gates, clustered intervals**, following the repo's existing conventions (hash-locked spec, game-clustered CI, conservative bound, one pre-declared look).

---

## 3. Architecture

```
Polymarket public Data API v2 (read-only)                Kalshi public market data (read-only)
  /positions  /activity  (per wallet)                      asks/bids for candidate legs
  Gamma market metadata, CLOB book/price history           (existing forward_tracker logger)
        │                                                        │
        ▼                                                        │
[A] pit archiver  ──► pm_pos_cdc, pm_trades, pm_quotes, pm_market_dim (parquet, append-only)
        │
        ├─► [B] crosswalk builder ──► xwalk_pm_kalshi (parquet)  ◄── Kalshi ticker parser (existing)
        │
        ├─► [C] group + skill model (nightly, walk-forward) ──► wallet_groups, group_skill
        │
        └─► [D] signal engine (every poll; pure function of files as of t)
                 inputs: pm_pos_cdc≤t, pm_quotes≤t, group_skill(version<t), xwalk, candidate legs
                 output: sharp_signal_latest.json  +  sharp_signal_ledger.parquet (frozen pre-tip)
                                   │
                                   ▼
        [E] consumers, shadow only until gates pass:
            ticket report tag (advisory) → CLA-002 poison pass (replacement test) → p_blend variant
[F] combo tape (trinity1248 and other NO sellers) ──► combo_fills, leg-side inference, premium curve, heat index
```

All files live under `research/discovery/sharp_traders/corpus/pit/` (same gitignored corpus as today). Nothing reads or writes `master.db`, `pm.db` or `snapshots.db`. The archiver is a new sidecar script; `monitor_sharp_trades.py` is left as is.

---

## 4. Schemas

Types are parquet logical types. Every table carries `ingested_at_utc` (timestamp) and `collector_version` (string).

**`pm_pos_cdc`** — change-data-capture of wallet positions. A row is written when `(shares, avg_price, status)` changes for a key, plus one heartbeat row per wallet per poll.

| Column | Type | Meaning |
|---|---|---|
| asof_utc | timestamp | poll completion time for this wallet |
| wallet | string | lower-case address |
| condition_id | string | |
| outcome, outcome_index | string, int8 | |
| shares | double | `current_size` |
| avg_price | double | as returned at `asof_utc` |
| entry_cost_usdc | double | as returned, else `avg_price × shares` |
| current_price | double | as returned; diagnostic only, never a feature after tip |
| first_entry_at | timestamp | |
| status | string | OPEN / REDEEMABLE / CLOSED |
| page_complete | bool | false if paging stopped at a cap |
| row_kind | string | `change` or `heartbeat` |

**`pm_trades`** — one row per fill, keyed on `(transaction_hash, token_id, wallet, side, size, price)`. Columns: `ts_utc, wallet, condition_id, token_id, outcome, outcome_index, side (BUY/SELL), price, size, usdc_size, is_combo, title, slug, event_slug, window_complete (bool)`. Pull incrementally from the last stored timestamp per wallet and page until the overlap is reached, which removes defect F1.

**`pm_quotes`** — `asof_utc, token_id, best_bid, best_ask, mid, last, source`. One row per poll for every token held or traded by a tracked wallet in a market whose game has not started.

**`pm_market_dim`** — `condition_id, slug, event_slug, league, away_code, home_code, game_date_local, game_start_utc, slate_date_et, family (ML/SPREAD/TOTAL/TEAM_TOTAL/PERIOD_*/PROP/FUTURE/OTHER), line, line_ref (home/away/team code/player slug), period (FG/1H/1Q/…), stat, outcomes[2], token_ids[2], resolved_outcome_index, resolved_at_utc, rules_hash`.

**`xwalk_pm_kalshi`** — `condition_id, pm_outcome_index, kalshi_ticker, kalshi_side (yes/no), game_key, variable (MARGIN_HOME/TOTAL/…), pm_event (interval, see §5.2), kalshi_event (interval), relation (EXACT/SUBSET/SUPERSET/COMPLEMENT/DISJOINT/OVERLAP), method, confidence, rules_equivalent (bool), verified_by, verified_at`.

**`wallet_groups`** — `list_version, group_id, wallet, method, sim_same_market, sim_same_side, n_shared, valid_from_utc`.

**`group_skill`** — `skill_version, fit_through_utc, group_id, sport, family, n_pos, n_events, theta_mle, se, theta_shrunk, theta_lo10, mu_cell, tau_cell, taker_share`.

**`sharp_signal_ledger`** — one row per `(kalshi_ticker, side, freeze_tag)`, frozen before tip and never rewritten. Columns in §7.6.

**`combo_fills`** — `ts_utc, wallet, combo_condition_id, token_id, combo_outcome (Yes/No), side, price, size, usdc_size, n_legs, leg_titles[], leg_condition_ids[] (after title match), leg_side_inferred[], leg_side_margin[], transaction_hash`.

---

## 5. Polymarket ↔ Kalshi crosswalk

### 5.1 Slug grammar observed in the file [V]

```
{lg}-{away}-{home}-{YYYY-MM-DD}                         moneyline; outcomes are the two team names
{…}-spread-{home|away}-{k}pt5                           "Spread: <named side> (-k.5)"; outcomes are team names
{…}-total-{k}pt5                                        Over / Under
{…}-team-total-{team code | home | away}-{k}pt5         Over / Under
{…}-{1h|1q|3q|4q}-{spread-…|total-…|moneyline}          period markets
{…}-{points|rec|recyd|ryd}-{player-slug}-{k}pt5         game-day player props
{…}-anytime-td-{player-slug}                            Yes / No
will-…                                                   futures and other prose markets (no date)
```

Leagues seen: `nba, nfl, nhl, cfb` and soccer (`epl, bel1, mar1, el1, egy1`). `cbb` is in the classifier's map but had no markets on Dec 26. `mlb` game slugs were not observed (off-season). Team codes are Polymarket's own (`utah`, `las`, `mon`, `la`, `ne`, `gsw`, `jmad`, `minnst`) and need an alias table to Kalshi codes.

### 5.2 Event algebra

Represent every binary outcome as an interval on a game variable. Margin is home minus away, full game including overtime unless the period field says otherwise.

| Market | Variable | Outcome → interval |
|---|---|---|
| Moneyline | M | home: M > 0; away: M < 0 |
| Spread, away favourite −k.5 | M | away side: M ≤ −(k+1); home side: M ≥ −k |
| Spread, home favourite −k.5 | M | home side: M ≥ k+1; away side: M ≤ k |
| Total k.5 | T | Over: T ≥ k+1; Under: T ≤ k |

Kalshi alt rungs map to the same variables through the existing parser (series map in `recorder/kalshi_alt.py` lines 13–15: `KXNBASPREAD`, `KXNBATOTAL`, `KXNHLSPREAD`, `KXNHLTOTAL`, `KXNFLSPREAD`, `KXNFLTOTAL`, plus the `…GAME` series) [V]. Do not re-implement ticker parsing; reuse it and `tests/test_kalshi_mapping.py`.

`relation` is then set arithmetic on intervals P (Polymarket outcome) and L (Kalshi leg side): EXACT if P = L; SUBSET if P ⊂ L; SUPERSET if P ⊃ L; COMPLEMENT if P = Lᶜ; DISJOINT if P ∩ L = ∅ and P ≠ Lᶜ; else OVERLAP.

### 5.3 Rules equivalence [H until checked]

`rules_equivalent` must be set by hand per sport × family after reading both venues' rules pages: overtime inclusion for spreads and totals, NHL shootout handling, postponement and void rules, and player-prop DNP treatment (Kalshi scalar/void behaviour is documented in FBQ-703). Until a family is marked equivalent, its matches are logged but excluded from tests. Props start excluded.

### 5.4 Keys

`game_key = {LEAGUE}:{slate_date_et}:{AWAY}@{HOME}` with `slate_date_et` taken from `game_start_utc` converted to America/New_York. Never from the slug date alone and never by slicing a UTC timestamp. MLB adds a game number for doubleheaders.

---

## 6. Wallet groups and skill

### 6.1 Grouping

For wallets i, j over a trailing 30-day window ending before the as-of date:

- `J_ij` = |markets both held| / |markets either held| (Jaccard on condition IDs).
- `A_ij` = share of jointly held markets where both are on the same outcome.
- `Δt_ij` = median absolute difference in `first_entry_at` on jointly held markets.

Link i and j if `n_shared ≥ 30` and `J_ij ≥ 0.30` and `A_ij ≥ 0.80` [H]. Groups are connected components. Record `Δt_ij` as a diagnostic. A group's positions are the sum of its wallets' positions, so internal hedges net out.

Initial expectation from §1.3: Venusian, Limousin, LightParadox and MadridTime link; LuckyLoo and 0x99F0… are borderline; the five futures wallets do not matter for game-day legs.

### 6.2 Skill model

For settled position i of group c in cell k = (sport, family), with outcome y_i ∈ {0,1} on the held side and cost-weighted entry price p_i:

```
logit P(y_i = 1) = logit(p_i) + θ_{c,k},        θ_{c,k} ~ N(μ_k, τ_k²)
```

- Fit θ̃_{c,k} by one-parameter logistic regression with offset logit(p_i), standard error s_{c,k} clustered by game.
- μ_k is the precision-weighted mean of θ̃ over all tracked groups in the cell; τ_k² by method of moments (DerSimonian–Laird), floored at 0.
- Shrink: θ̂ = μ_k + B·(θ̃ − μ_k), with B = τ_k² / (τ_k² + s²).
- Posterior sd: v = sqrt(B)·s. Conservative weight: ω_{c,k} = max(0, θ̂ − 1.2816·v), the 10th percentile floored at zero.
- Cells with fewer than 50 settled events borrow the sport-level cell, then the all-sport cell.
- One position per (group, game, variable): collapse a group's rungs in a game to its largest-cost rung before fitting, so a ladder does not count as many trials.

### 6.3 Maker/taker split

For each BUY fill, `aggr = 1` if price ≥ contemporaneous mid + 0.5 tick, `0` if ≤ mid − 0.5 tick, else 0.5, using `pm_quotes` within 60 s. `taker_share` is the cost-weighted mean per group × cell. Fit θ separately for taker-like (aggr ≥ 0.5) and maker-like fills. If a group's maker-like θ has a credible interval including zero, its passive positions get ω = 0 [H]. This is the direct test of whether the HF group's inventory carries direction.

### 6.4 What size of effect to expect [C]

ROI r at entry price p implies E[y] = p(1+r), so θ = logit(p(1+r)) − logit(p) ≈ r/(1−p).

- Median repeatable sharp: r = 4.7%, p = 0.56 → θ = logit(0.5863) − logit(0.56) = 0.3488 − 0.2412 = **0.108**.
- Venusian's capped-slice numbers (r = 17.4%, p = 0.6053) would give θ = 0.47; LightParadox (4.7%, 0.6084) about 0.12. Expect shrinkage to pull these together.

Shift on our side of a leg priced a when a signal of size θ opposes it, Δp = expit(logit a − θ) − a:

| θ (logit) | a = 0.80 | a = 0.85 | a = 0.90 |
|---:|---:|---:|---:|
| 0.108 | −1.8 pp | −1.4 pp | −1.0 pp |
| 0.20 | −3.4 pp | −2.7 pp | −2.0 pp |
| 0.30 | −5.2 pp | −4.2 pp | −3.0 pp |
| 0.45 | −8.2 pp | −6.7 pp | −4.8 pp |

For scale, the Kalshi taker fee at 0.85 is 0.07 × 0.85 × 0.15 = 0.9c before the ceil. Swapping a leg whose true probability is 0.8227 (claimed 0.85, θ = 0.20 against) for a true 0.85 leg multiplies ticket hit probability by 0.85/0.8227 = 1.033.

---

## 7. Leg-level sharp score

Everything below is evaluated at an as-of time t, from archive rows with `asof_utc ≤ t` and skill fitted on positions settled before the start of t's ET slate date.

### 7.1 Payoff-profile alignment

For group c and game g, positions j = 1..J on the same variable X (margin or total), each with interval P_j and shares n_j:

```
π_c(x) = Σ_j n_j · 1[x ∈ P_j]                    gross payout if X = x
A_c(ℓ) = ( E_q[π_c | X ∈ L] − E_q[π_c | X ∉ L] ) / Σ_j n_j           ∈ [−1, 1]
```

L is the leg's interval and q is the reference distribution of X.

- **v1 (preferred):** q from the Kalshi ladder for the same game at t: de-vig each rung's mid, run isotonic regression across rungs so the survival curve is monotone, difference adjacent rungs, and spread the mass inside each bucket uniformly. If the ladder has fewer than four usable rungs, fall back to a Normal with the venue-implied median and the sport's simulated sd from the Layer-2 engine.
- **v0 (no distribution needed):** per position use r_j = +1 if P_j ⊆ L, −1 if P_j ⊆ Lᶜ, 0 otherwise, and A_c = Σ n_j r_j / Σ n_j. v0 ignores SUPERSET and OVERLAP positions and is the first thing to ship. It is the v1 formula with every conditional probability rounded to 0 or 1.

Checks: one exact-match position gives A = +1; its complement gives −1; equal shares on both sides of one market give 0.

Worked case [C], Limousin's two positions from §1.4 against the leg "JMU −10.5" (L: JMU wins by ≥ 11), Σ n_j = 976.41 + 1,714.42 = 2,690.83.

- v0: JMU −11.5 is a subset of L (+1), Pittsburgh +10.5 is its complement (−1), so A = (976.41 − 1,714.42)/2,690.83 = **−0.27**.
- v1: if X ∈ L the wallet collects 976.41 × P(margin ≥ 12 | margin ≥ 11); if X ∉ L it collects 1,714.42. Taking P(margin = 11 | margin ≥ 11) = 0.05 as an illustration, A = (927.59 − 1,714.42)/2,690.83 = **−0.29**.

The head count says "fully against" (−1). The profile says about −0.3, and it moves again once the wallet's moneyline and +3.5/+4.5 positions are added.

### 7.2 Conviction and residual edge

- Stake saturation: h_c = min(1, cost_{c,g} / Q50_c), where cost_{c,g} is the group's total entry cost in the game and Q50_c its trailing 30-day median per-game cost.
- Residual edge: let p_e be the group's cost-weighted entry price on its net side and p_now the Polymarket mid on that side at t. With δ = logit(p_now) − logit(p_e),

```
ρ_c = clip( (ω_c − max(δ, 0)) / ω_c , 0, 1 )        (ρ_c = 0 when ω_c = 0)
```

  A price that has moved toward the sharps by more than their estimated edge leaves nothing. A price that moved against them leaves ρ = 1 and sets `underwater = true` when δ < −0.5 [H] so the reader can see it.

### 7.3 Score, masses and effective count

```
u_c  = ω_{c,k} · A_c(ℓ) · h_c · ρ_c                 signed logit contribution of group c
S_ℓ  = Σ_c u_c
U_ℓ  = Σ_c max(u_c, 0)      O_ℓ = Σ_c max(−u_c, 0)      D_ℓ = min(U_ℓ, O_ℓ)
N⁻_ℓ = (Σ_{u_c<0} |u_c|)² / Σ_{u_c<0} u_c²          effective opposing groups (N⁺ likewise)
s_S² = Σ_c (A_c h_c ρ_c)² · v_c²                     uncertainty of S from skill uncertainty
```

### 7.4 Blended probability (labelled variant only)

```
logit p_blend = logit p_cal + λ_k · S_ℓ
σ_blend²      = σ_ℓ² + (ψ · D_ℓ)² + (λ_k · s_S)²
```

λ_k starts at 0 (pure shadow). After gate G1 it is fitted walk-forward per sport pool by ridge logistic regression of y on S with offset logit(p_anchor), where the anchor is p_cal for props and the venue mid for game lines (where we have no model p). ψ = 1 [H]. `model_p` and `cal_p` are never overwritten; `p_blend` is a separate column with `blend_version`, and any bucket of `p_blend` used in a real ticket must be certified on its own under Blueprint Layer 3 (OOS Wilson lower bound ≥ claimed p − 2 pp).

### 7.5 Venue gap (diagnostic)

Where an EXACT match exists, G_ℓ = logit(m_K) − logit(m_PM) for our side, with m_K the Kalshi mid and m_PM the Polymarket mid at t. G > 0 means Kalshi prices our side richer than the venue the sharps trade on. It is logged and may tighten a veto (§8) but is not added to S, so position information and price information stay separable in tests.

### 7.6 Real-time record

`sharp_signal_latest.json` (and one frozen row per freeze tag in the ledger):

```json
{
  "schema": "sharp_signal.v1",
  "asof_utc": "2026-12-26T20:37:10Z",
  "ttl_s": 600,
  "list_version": "W1_2026-12-26T0535PT",
  "skill_version": "SK_2026-12-26",
  "params_sha256": "<hash of the pre-registered parameter file>",
  "legs": [
    {
      "kalshi_ticker": "<from candidate pool>", "side": "yes",
      "game_key": "NBA:2026-12-26:DET@CHI", "tip_utc": "<from pm_market_dim / ESPN>",
      "match": {"relation": "SUBSET", "n_pm_markets": 2, "min_confidence": 1.0, "rules_equivalent": true},
      "S": -0.11, "U": 0.0, "O": 0.11, "D": 0.0, "n_eff_for": 0.0, "n_eff_against": 1.0, "s_S": 0.05,
      "groups_against": ["G_HF"], "cost_against_usdc": 5757.0,
      "pm_entry_px": 0.5287, "pm_now_px": 0.525, "resid_frac": 1.0, "underwater": false,
      "venue_gap_logit": null,
      "flag": "SOFT_OPPOSED", "in_play_guard": false, "staleness_s": 95,
      "reason": "1 group net Under on DET@CHI total; our leg is an Over rung"
    }
  ]
}
```

The values in this example are illustrative of the format, not computed.

---

## 8. Decision rules

Let g = cal_p − ask for the candidate side (for game lines without a model p, g is undefined and only the last two rows apply). Initial thresholds [H]: θ_soft = 0.10, θ_hard = 0.20, θ_boost = 0.15.

| Model-vs-ask gap | Sharp state | Flag | Effect once promoted |
|---|---|---|---|
| g ≥ +5 pp | S ≤ −θ_hard and N⁻ ≥ 2 | `TRAP_CONFIRMED` | remove from Lock-First pools; Value-First only with explicit override |
| g ≥ +5 pp | S ≤ −θ_soft | `TRAP_LIKELY` | CLA-002 replacement test with p_blend and σ_blend |
| g ≥ +5 pp | \|S\| < θ_soft, or no coverage | none | CLA-007 trap warning stands unchanged |
| g ≥ +5 pp | S ≥ +θ_boost and N⁺ ≥ 2 | `TRAP_LIFTED` | leg may enter Value-First tickets; not Lock-First until its p_blend bucket is certified |
| g < +5 pp | S ≤ −θ_hard and N⁻ ≥ 2 | `HARD_OPPOSED` | replacement test; if kept, place on the ticket with the lowest P_win (CLA-002 §8 rule) |
| g < +5 pp | S ≤ −θ_soft | `SOFT_OPPOSED` | σ inflation only, which raises F_i |
| g < +5 pp | S ≥ +θ_boost | `ALIGNED` | tie-break priority among legs within 0.5 pp of each other; no probability change before certification |
| any | D ≥ θ_soft | `CONTESTED` | σ inflation only |

Additional guards:

- **Coverage guard.** No flag unless the match relation is EXACT, SUBSET or COMPLEMENT (v0), `rules_equivalent` is true, and the newest position row for every contributing wallet is younger than the TTL.
- **In-play guard.** No flag from rows with `asof_utc ≥ tip_utc − 5 min`.
- **Single-group cap.** A flag driven by one group can never be harder than `SOFT_OPPOSED` or `ALIGNED`.
- **Optional venue tightening** [H]: `SOFT_OPPOSED` upgrades to `HARD_OPPOSED` when G ≥ 0.15.

**Integration with CLA-002 Module E.** Feed p_blend and σ_blend into p_i^L = expit(logit p_i − 1.2816·σ_i) and F_i = (1 − p_i^L)/(1 − 0.80). D_i and C_i are unchanged. The existing action table then applies as written (F_i > 1 removes the leg; otherwise the replacement test decides). No new ban logic is introduced.

**Integration with CLA-007 and CLA-009.** CLA-007's brief treats model_p − ask ≥ 5 pp on 70–85c NOs as a trap warning; the sharp state above is the second key that confirms or lifts it. A `TRAP_CONFIRMED` NO leg is also a candidate for the CLA-009 Ceiling YES screen, since sharps holding the ceiling side is the pattern that brief describes.

---

## 9. Props: the game-environment channel [H]

Sharps on Polymarket rarely trade game-day props (§1.5), so prop legs get an indirect signal from totals and spreads in the same game.

1. For each total rung k with venue probability q_k = P(T ≥ k+1) and sharp score S_{T,k} on the Over side, set q′_k = expit(logit q_k + λ_T · S_{T,k}).
2. Convert to a shift in the expected total, with σ_T the simulated total sd: Δμ_T = σ_T · Σ_k w_k [Φ⁻¹(q′_k) − Φ⁻¹(q_k)] / Σ_k w_k, weights w_k = |S_{T,k}|.
3. Same for margin to get Δμ_M.
4. Shift team means: μ′_home = μ_home + (Δμ_T + Δμ_M)/2, μ′_away = μ_away + (Δμ_T − Δμ_M)/2, and re-read every prop rung from the same Layer-2 simulation.
5. Flag a prop leg `ENV_OPPOSED` when the re-read moves its probability by ≥ 1.5 pp against our side, `ENV_ALIGNED` when ≥ 1.5 pp in favour.

This needs the joint simulation to accept a scenario shift. It is ticket T11, behind the game-line tests.

---

## 10. Combo-NO integration

### 10.1 A benchmark for what a parlay should cost [C]

A NO buyer paying n per share with realized ROI R on cost implies fair NO ≈ n(1+R). The YES buyer on the other side staked 1−n and lost R·n per share, so the buyer's loss per dollar staked is R·n/(1−n).

| Seller | R on volume | Median NO price n | Buyer loss per $ | Per leg at 3 legs |
|---|---:|---:|---:|---:|
| MumiaTriste | 4.75% | 0.750 | 0.0475 × 0.75/0.25 = 14.3% | 1 − 0.8575^(1/3) = 5.0% |
| trinity1248 | 1.71% | 0.765 | 0.0171 × 0.765/0.235 = 5.6% | 1 − 0.9443^(1/3) = 1.9% |

This mixes an account-wide ROI with sample medians, so read it as order of magnitude. For comparison, the Kalshi RFQ study's median fill/fair of 0.640 (123 fills, Dec 1–16) is a per-leg haircut of 1 − 0.64^(1/L): 4.4% at 10 legs, 2.2% at 20, 1.8% at 25, 1.5% at 30, 1.1% at 40. At 20–30 legs Kalshi's per-leg cost is close to trinity1248's.

Use: a running estimate of the competitive per-leg parlay premium by leg count and price bucket, built from the combo tape, is the external yardstick for CLA-020's RFQ work. A Kalshi quote whose implied per-leg haircut is far above the Polymarket curve for the same leg count is a re-quote or split candidate. This spec only produces the curve; acceptance rules belong to CLA-020.

### 10.2 Leg-side inference from the combo price

For a combo fill at time t with L legs, YES-equivalent price P (P = price for a YES fill, 1 − price for a NO fill), and each leg market j having mids (q_j, 1 − q_j) at t from `pm_quotes`:

```
for s ∈ {0,1}^L:   Π_s = Π_j ( q_j if s_j = 1 else 1 − q_j )
ŝ = argmin_s | ln P − ln Π_s − ln κ̂(L) |
```

κ̂(L) is the median of P/Π_ŝ over combos whose assignment is unambiguous, re-estimated iteratively, starting at 1. Accept ŝ when the runner-up assignment is worse by at least 0.10 in log price; otherwise mark the differing legs `side = unknown`. Skip L > 10. Legs priced 45–55c are inherently hard to identify and will mostly be unknown.

### 10.3 Retail parlay heat

For market m and side s over a trailing 24h window: H_{m,s} = Σ over accepted combo fills containing (m, s) of YES-equivalent stake, and heat ratio R_{m,s} = H_{m,s} / V_m with V_m the single-market 24h volume. High heat marks the side the parlay-buying public is on.

Hypothesis [H]: on Kalshi, YES legs on high-heat sides are overpriced relative to matched controls. This is test T5b. Until it passes, heat is only logged.

### 10.4 What we take from the sellers' behaviour

- Winners bought NO at a median of 0.75–0.765; the loser at 0.63. Three wallets is not a sample, but the direction matches a longshot bias at the ticket level: the lower the combo's hit probability, the larger the seller's margin. Our 20–40 leg tickets sit in the lowest-probability bucket. This is consistent with the Blueprint's warning and the RFQ study, and it is testable on the combo tape by self-grading combos (resolve each leg from `pm_market_dim`, NO wins if any leg loses) bucketed by NO price and leg count (test T5a).
- trinity1248 is the one live seller. Its tape samples retail parlay flow, mostly soccer. The US share has to be measured before any US-sport use.

---

## 11. Real-time operation

| Item | Specification |
|---|---|
| Poll tiers | Tier A: wallets with a live position or a trade in the last 24h (26 today: 23 holding, plus 3 that traded without a kept position). Poll `/activity` first (one request); pull `/positions` only if a new trade is seen or 30 min have passed. Every 5 min while any tracked game is within 8h of tip. Tier B: every 60 min |
| Request budget | Full pass today is 123 requests in 19.5 s at a 0.15 s floor [V]. Tier A activity-first passes are about 25–60 requests. Keep the User-Agent generic and honour `retry-after` |
| Quotes | one CLOB price read per token held or traded in a not-yet-started game, per poll |
| Freeze tags | `T60` (latest rows ≤ tip − 60 min), `T30`, `T05`, and `BUILD` (latest rows ≤ the ticket build timestamp − 2 min) |
| Staleness | `ttl_s = 600`. Older than TTL: flags are withheld and the ticket report prints `SHARP: STALE` |
| Failure direction | veto fails open (no veto asserted), boost fails closed (no boost applied) |
| Versioning | every output carries `list_version`, `skill_version`, `params_sha256`, `collector_version` |
| Health | alarms for a poll gap > 15 min inside a T−8h window, `page_complete = false`, `window_complete = false`, a schema change in any API response, and a group going silent for 7 days |

Lead time is not the constraint. The Pistons–Bulls positions were opened between 9:53 and 10:21 AM PT for a same-day game [V]; a 5-minute cadence is ample for pre-game use. Minute-scale lag trading is a different question, already closed by FBQ-731 for lack of data, and is out of scope here.

---

## 12. Leak inventory

| # | Leak | Control |
|---|---|---|
| L1 | **Wallet selection look-ahead.** The 50 were chosen on PnL and ROI through Dec 26. Their earlier positions are positively selected by construction | OOS clock for list `W1` starts 2026-12-26 05:35 PT. Pre-freeze data is a contaminated development set: allowed for grouping, feature design and parameter fitting, never for a performance claim. Lists are re-selected monthly (`W2` on 2027-01-26 from data through that date) and each list is tested only on trades after its own freeze |
| L2 | Skill fitted on positions that settle after the decision | `group_skill.fit_through_utc` < start of the ET slate date; walk-forward refit nightly |
| L3 | In-play contamination of positions and prices | freeze tags strictly before tip; `current_price` is never a feature |
| L4 | `avg_price` and `shares` are running aggregates | use the CDC row as of the freeze, not the latest |
| L5 | Settled-unredeemed rows under `status=OPEN` | filter on row status; keep REDEEMABLE only for grading |
| L6 | UTC date vs ET slate date | `slate_date_et` from `game_start_utc`; late West-coast tips tested explicitly |
| L7 | Polymarket resolution ≠ Kalshi settlement | `rules_equivalent` per sport × family; grade Kalshi legs on Kalshi's result only |
| L8 | Crosswalk errors (home/away swap, wrong date, doubleheaders) | hand-audited sample per sport × family; zero swaps required |
| L9 | Truncated trade and position windows (F1, F2) | `window_complete` and `page_complete` must be true for rows used in tests |
| L10 | Many rungs per game treated as independent | one position per (group, game, variable) for skill; game-clustered bootstrap for every interval |
| L11 | Threshold shopping | thresholds, cells and endpoints hash-locked before the first OOS read; Holm across the pre-declared primary endpoints |
| L12 | Survivorship in the graded sample (positions sold before a snapshot) | positions reconstructed from the trade tape; sold-before-tip positions are included with their size at freeze |
| L13 | Using the same days to fit λ and to test | λ fitted on dates strictly before each test date |

---

## 13. Walk-forward OOS test designs

Conventions for all tests: ET slate dates; expanding-window walk-forward with nightly refit; game-clustered bootstrap (2,000 draws, fixed seed) for 95% intervals; the forward tracker's conservative game-level bound for any "real result" claim; exact Kalshi fee `ceil(100·0.07·C·a·(1−a))/100` per order as in `edge_lab/pm1.kfee`; one pre-declared look per gate with at most one extension.

### 13.1 T0 — coverage and matching audit (no outcomes)

- Daily counts by sport × family: Polymarket markets with any tracked holder; with ≥ 1 and ≥ 2 groups on a side; matched to a Kalshi ticker by relation; matched to a leg in that day's forward-tracker candidates.
- Hand audit of 300 crosswalk pairs (≥ 50 per sport × family present).
- sd of Kalshi mid change from T60 to close on matched rungs, by price band (needed for T3a power).
- **Pass:** precision ≥ 99.5%, zero side or home/away swaps, archive completeness ≥ 99% of 5-minute slots in T−8h windows over 14 consecutive days.
- **Decision use:** if matched flagged legs average under 3 per slate after wallet expansion (T08), stop Kalshi-side work and keep only the Polymarket-side tests.

### 13.2 T1 — skill persistence

Split each group's post-freeze settled positions by time. Does θ̂ from the earlier half predict θ̃ in the later half? Endpoint: slope of later θ̃ on earlier θ̂ across groups × cells, weighted by precision. **Pass:** slope CI lower bound > 0. **Kill:** slope ≤ 0, in which case all ω are set to the pooled μ_k and wallet identity is dropped from the score.

### 13.3 T2 — does the score carry information beyond the Polymarket price? (primary information test)

Unit: (game, variable, Polymarket market) at freeze T30, any sport, for markets where at least one group holds a position. Outcome y on a reference side; anchor p = Polymarket mid at T30.

```
logit P(y = 1) = logit(p) + β · S        (S computed with the reference side as "our side")
```

- Primary endpoint: β̂ with game-clustered CI, pooled over NBA, NFL, NHL and CFB; soccer reported separately as a high-N check.
- Secondary: Brier and log-loss difference vs the anchor; calibration of p_blend in deciles; separate β for taker-like and maker-like positions (§6.3); β for the HF group alone vs all other groups.
- **Gate G1:** ≥ 21 slate dates and ≥ 8,000 unit rows. PASS iff CI lower bound of β > 0 and log loss improves. KILL iff β̂ ≤ 0. Otherwise one extension to 42 dates.
- Power [C]: per-row variance about 0.25 at mid prices; detecting a 2 pp mean shift needs 6.183 × 0.25 / 0.0004 = 3,864 rows, about 7,700 with a design effect of 2 for rungs sharing a game.

### 13.4 T3 — transfer to Kalshi

Unit: forward-tracker leg at its last pre-tip snapshot, with the sharp ledger row at freeze `BUILD` (and T60 for CLV). Arms: OPPOSED (S ≤ −θ_soft), ALIGNED (S ≥ +θ_boost), CONTROL (matched coverage exists, |S| < θ_soft/2), NO-COVERAGE (reported, not used in contrasts).

**T3a, closing-line value (first read).** c_ℓ = Kalshi mid at close minus mid at T60, signed toward our side. Endpoint: mean c in OPPOSED minus CONTROL (expected negative). **Gate G2:** ≥ 14 dates and ≥ 150 OPPOSED legs. PASS iff CI upper bound < 0.
Power [C/H]: n ≈ 6.183 × σ_c² × DEFF / Δ². If σ_c ≈ 2c (to be measured in T0) and DEFF = 1.5, a 0.5c drift needs about 150 legs; a 0.25c drift about 590.

**T3b, outcomes (confirmation).** e_ℓ = y_ℓ − ask_ℓ − fee_ℓ. Endpoint: mean e in OPPOSED minus CONTROL. **Gate G3:** ≥ 28 dates and ≥ 300 OPPOSED legs across ≥ 120 games. CONFIRM iff CI upper bound < 0. DROP iff point estimate ≥ 0. Otherwise one extension.
Power [C], one-sided α = 0.05, power 0.80, σ² = 0.85 × 0.15 = 0.1275, control arm much larger than the opposed arm, (1.645 + 0.842)² = 6.183:

| True effect Δ | Opposed legs, independent | With DEFF 1.5 |
|---:|---:|---:|
| 2 pp | 1,971 | 2,956 |
| 3 pp | 876 | 1,314 |
| 4 pp | 493 | 739 |
| 5 pp | 315 | 473 |
| 6 pp | 219 | 328 |

Given §6.4, a true effect of 2–4 pp is the realistic range, so G3 at 300 legs is a sign-and-size check that can confirm only a large effect. That is why G1 and G2 carry the evidential weight and G3 is framed as non-contradiction.

**T3c, boost asymmetry.** Same contrast for ALIGNED vs CONTROL (expected positive). Reported; no gate depends on it until a certified p_blend bucket is proposed.

**T3d, late holdout.** Repeat T3a and T3b on the last third of dates only. A pass that disappears in the late third is treated as a fail (MR-78 precedent).

### 13.5 T4 — ticket-level replay

For each slate, rebuild the ladder with the CLA-002 builder from the frozen candidate pool twice: baseline, and with p_blend/σ_blend plus the §8 flags. Paired by slate.

- Endpoints: ladder hit rate; joint log loss of ticket probabilities; count of tickets lost with a flagged leg as the sole miss; mean number of swaps per ticket.
- **Gate G4:** ≥ 28 slates. PASS iff joint log loss improves with a slate-paired CI excluding zero and ladder hit rate is non-inferior (difference ≥ −0.5 pp point estimate).

### 13.6 T5 — combo tests

- **T5a, premium curve.** Self-grade trinity1248's combos (and any other NO sellers found by T08) from leg resolutions under the inferred sides; estimate realized NO ROI by NO-price bucket (< 0.65, 0.65–0.85, > 0.85) × leg-count bucket (2, 3–5, 6+), clustered by date. Report the share of combos with fully identified sides. Descriptive; no gate.
- **T5b, heat.** Kalshi YES legs matched to a high-heat side (top quintile of R_{m,s}) vs matched controls; endpoints as T3a and T3b. Same one-look structure. KILL iff the CLV point estimate has the wrong sign at 150 legs.

### 13.7 T6 — environment channel

Prop legs flagged `ENV_OPPOSED` vs unflagged legs in games with total/spread coverage; endpoints as T3a/T3b; only started after G1 passes.

### 13.8 Multiple testing

Primary family: β in T2, the CLV contrast in T3a, the outcome contrast in T3b. Holm at 0.05 across these three. Everything else is secondary and reported with unadjusted intervals, labelled as such.

---

## 14. Promotion path

| Phase | Entry condition | What changes | What does not |
|---|---|---|---|
| 0. Shadow (now) | tickets T01–T04 delivered | ledger rows written; nothing reads them | builders, `model_p`, `cal_p`, tickets |
| 1. Advisory | G0 (T0 pass) + G1 | ticket report shows `SHARP:` tags per leg with the reason string, for Blaine to read | builders still ignore them |
| 2. Soft veto in Lock-First | G2 + G3 not contradicted + G4 | CLA-002 poison pass consumes p_blend/σ_blend for OPPOSED legs (replacement test only) | no boost, no probability increases |
| 3. Blend | a p_blend bucket certified under Layer 3, plus champion/challenger win on log loss, tail calibration and CLV | `p_blend` may replace the anchor in that bucket | uncertified buckets |

Each phase change needs Blaine's explicit sign-off. None of them is performed by this spec.

Standing kill rules: T1 slope ≤ 0 removes wallet weighting; T2 β̂ ≤ 0 at its look stops the programme for game lines; a group whose maker-like θ interval includes zero loses its passive positions; a list version whose post-freeze pooled θ̂ interval falls below zero is retired.

---

## 15. Implementation tickets

Queue owner assigns FBQ/OpenCode numbers. Priority P0 is blocking.

| ID | P | Engine | Deliverable | Acceptance test | Kill / stop |
|---|---|---|---|---|---|
| T01 | P0 | OpenCode | `pit_archiver.py` sidecar: CDC positions, incremental trades paged to overlap, quotes, market dim with `game_start_utc`; parquet under `corpus/pit/`. Also run `CLA-017_scripts/q01_consensus_profile.py` once and diff against §1 | Rebuilds the monitor's headline counts exactly for a same-time poll; `page_complete` and `window_complete` true for ≥ 99% of wallet-polls; idempotent re-run writes zero rows; 14 days with ≥ 99% slot completeness | API returns 4xx on paging to exhaustion → report and fall back to capped rows flagged incomplete |
| T02 | P0 | OpenCode | Slug parser + team alias table + interval algebra + `xwalk_pm_kalshi` builder, reusing `recorder/kalshi_alt.py` parsing | Unit tests for every grammar line in §5.1; 300-pair hand audit ≥ 99.5% precision, zero swaps; relation algebra property tests (EXACT ⇔ SUBSET ∧ SUPERSET; COMPLEMENT symmetric) | precision < 99% after two fix rounds for a sport × family → that cell stays unmatched |
| T03 | P0 | Freebuff | Rules-equivalence table per sport × family from both venues' published rules, with links and quoted clauses | every family used in a test has `rules_equivalent` set with a citation | — |
| T04 | P0 | OpenCode | `sharp_signal.py`: pure functions for §7 (v0 alignment first), freeze tagger, ledger writer, `sharp_signal_latest.json` | Golden tests: single exact position → A = +1; complement → −1; equal both sides → 0; the §1.4 Limousin pair reproduces −0.27 in v0 and −0.29 in v1 under the stated assumption; rows after tip − 5 min never contribute; stale input yields no flag | — |
| T05 | P0 | Freebuff | Grouping study on `traders_raw.jsonl.gz` (pre-freeze, contaminated dev set) and on archive data: J, A, Δt matrices; proposed groups; sensitivity of §1.5 yields to the thresholds | report with the six HF wallets' pairwise J, A, Δt; frozen grouping parameters with hash | — |
| T06 | P0 | Freebuff | Skill model fit (§6.2, §6.3) walk-forward on the dev set to freeze method choices; then nightly post-freeze refits | reproduces θ = 0.108 for a synthetic wallet with r = 4.7% at p = 0.56; shrinkage factor reported per cell | — |
| T07 | P1 | Freebuff | PREREG for T1–T3 with thresholds from §7–§8, endpoints, looks; sha256 recorded before any post-freeze outcome is read | hash in the report; script hash-locked | — |
| T08 | P1 | Freebuff | Wallet universe expansion: re-rank the 110 shortlist candidates and the 250 analysed wallets by sport × family shrunk θ; separate CFB from CBB; add US-sport specialists and the 112 zero-volume leaderboard wallets' combo stats; publish `W1b` with its own freeze time | list with freeze timestamp; expected daily matched-leg rate per sport from T0 | matched flagged legs < 3 per slate after expansion → stop Kalshi-side tests |
| T09 | P1 | Freebuff | T0, T1, T2 runs at their gates | reports with clustered CIs, the one-look log, and Holm table | per §14 |
| T10 | P1 | Freebuff | T3a–T3d shadow scoring joined to `forward_tracker/log.jsonl` and `results.jsonl` (files only) | join rate reported; CONTROL arm defined before outcomes are read | per §13.4 |
| T11 | P2 | OpenCode + Freebuff | Environment channel (§9): scenario-shift hook in a copy of the Layer-2 read-out, then T6 | shifted team means reproduce the stated total and margin shifts within Monte Carlo error | T2 fails → do not build |
| T12 | P1 | Freebuff | Combo tape collector for trinity1248 and other NO sellers; title→market matcher; leg-side inference (§10.2); premium curve (T5a); heat index and T5b | share of combos with all sides identified reported by leg count; inference validated on synthetic combos built from known single-market prices (≥ 95% correct when the log-price margin ≥ 0.10) | identified share < 30% for US legs → heat index dropped for US sports |
| T13 | P2 | OpenCode | Advisory adapter: read `sharp_signal_latest.json` and print `SHARP:` tags in the ticket report; later the CLA-002 poison-pass adapter | with the file absent or stale the report is byte-identical to today's apart from one `SHARP: STALE/NA` line | — |
| T14 | P2 | Freebuff | T4 ticket-level replay | paired-slate report per §13.5 | per §13.5 |
| T15 | P2 | OpenCode | Health monitor and canaries (§11) | synthetic gap, schema-change and truncation cases each raise the right alarm | — |
| T16 | P3 | Freebuff | MLB readiness, March 2027: `mlb-` slug grammar with doubleheader key, MLB wallet list frozen before Opening Day, rules equivalence for run lines and totals | crosswalk audit on spring or week-1 games | — |

Suggested order: T01 and T02 in parallel today (every day without the archive is a day of unrecoverable data); T03–T06 this week; T07 before any outcome read; T08–T10 and T12 as data accrues.

---

## 16. Risks and what would change this design

- **The HF group may be a market maker.** If its taker-like share is low and maker-like θ is indistinguishable from zero (T06), most of today's US "consensus" carries no direction and the usable signal shrinks to the handful of directional wallets. The design already handles this through ω = 0, but the programme's yield would then depend on T08 finding more US-sport directional wallets.
- **Sharps' edge may not transfer to our price region.** Their cost-weighted entries cluster at 0.50–0.63; our legs sit at 0.75–0.93. The forensics report shows repeatable sharps lose in aggregate above 85c (pooled ROI −2.3%) [V]. Skill cells should be split by price band once N allows, and T3 is reported by band.
- **NCAAB and MLB are untested.** Zero NCAAB markets on Dec 26 may be a holiday artefact; T0 will show the normal rate. If NCAAB coverage stays near zero, the signal does not reach the sport where most of Blaine's game-line legs are.
- **Wallets rotate.** Two of the four near-identical wallets are under a month old. Lists need monthly re-freezing, and a group that disappears should be expected.
- **API drift.** Data API v1 was retired (HTTP 410) and combos are not in the normal catalogue [V]. The archiver must store raw responses for a rolling window so a schema change can be replayed.
- **Selection of this very design on one day.** Every structural observation in §1 is from one snapshot on a holiday Saturday. T05 and T0 exist to confirm or overturn them before anything else is built on top.

---

## Appendix A — extracts used

All from `research/discovery/sharp_traders/live_sharp_consensus.json` (12:37:10 PT version) unless noted. Patterns are ripgrep.

| Purpose | Pattern |
|---|---|
| Sport counts | `^   "sport": "NBA"` and the other labels, `-c` |
| Multi-wallet block | `^    "sharps_on_side": ([3-9]\|\d\d)` and `^    "sharps_on_side": 2,` |
| Record summaries | `^    ?"(title\|slug\|sport\|side\|sharps_on_side\|sharps_on_other_sides\|avg_entry_price\|notional_usdc)"` |
| Holders per side | `^ +"(outcome\|handle)":` |
| NCAAB / CFB slugs | `"slug": "cbb-` (0), `"slug": "cfb-` (85) |
| Prop markets | `^   "market_type": "Player Prop"` (65) |
| Dated US slugs (13:05:43 PT version) | `^   "slug": "(nba\|nfl\|nhl\|mlb\|cbb)-` |
| Wallet footprints | `verified_sharp_wallets.json`, handle blocks |

## Appendix B — arithmetic checks

- Notional total: sum of the 23 active wallets' `live_entry_notional_usdc` = $1,449,155.92; groups $752,107 + $383,978 + $313,070 = $1,449,155.
- Positions: 605 + 428 + 81 = 1,114.
- Pistons–Bulls entry span: 1798309307 − 1798307617 = 1,690 s = 28.2 min.
- Limousin gap: 1798301800 − 1798259785 = 42,015 s = 11.67 h. MadridTime: 1798304444 − 1798261300 = 43,144 s = 11.98 h.
- Epoch anchor: 2026-12-26 00:00:00 UTC = 1798243200 (1767225600 + 359 × 86,400).
- Power constant: (1.6449 + 0.8416)² = 6.183.
