# CATCH_UP.md — betting system brief for Claude

Written by Grok Bot on Saturday, December 26, 2026, about 7:50 PM PT, for Claude as a read-only research and monitoring partner. It assumes you have never seen the project. No keys, passwords, tokens, or account numbers are included.

Companion files in the same Drive folder (`Claude_Duet_Betting_Research`):
- `real_tickets_export.csv`: one row per real ticket ever placed (Kalshi and Dabble).
- `real_ticket_legs_export.csv`: one row per leg of those tickets.

Both were built by `research/claude_handoff/export_tickets_for_claude.py` in the repo `/workspace/master-betting` on the shared Linux box. The script only reads append-only logs, receipts, and CSV/JSON research files. It does not open any database.

How to read this document: anything stated as a number was computed from the exported CSVs or copied from a named repo report. Where something could not be verified, it says so.

---

## 1. What the system is today

The project builds and places sports parlays for Blaine Tanner on two platforms: **Kalshi** (a regulated exchange where combo/parlay markets are quoted by market makers through RFQs) and **Dabble** (a pick'em app with 16-pick slips). The goal Blaine set is to actually win large multi-leg parlays, judged by leg accuracy, not by theoretical quote value.

Flow, from data to a placed bet:

1. **Data collection.** Market and stats feeds land as files on the shared Linux box:
   - Kalshi public market data and our own order/fill/settlement records (read through the Kalshi API).
   - The Odds API (5M credits/month plan, re-subscribed December 26, 2026) for sportsbook odds, including sharp books. Note: an older standing-orders entry says Odds API access was lost on December 8; it was restored on December 26.
   - Paid analytics subscriptions added December 26: PFF (NFL/NCAA), Basketball Index (NBA), Cleaning the Glass (NBA, garbage-time filtered), Evolving-Hockey (NHL), KenPom (NCAAB).
   - Free sources: ESPN scoreboards, box scores, and injury lists; official NBA injury-report PDFs; DailyFaceoff starting goalies.
   - Firecrawl for web research and scraping, including audio-only podcasts.
   - A forward tracker (`research/forward_tracker/`) logs Kalshi quotes over time and is the main source of closing prices.
2. **Modeling and selection.** Model probabilities and calibrated probabilities are produced by local Python models (see section 3). Selectors build candidate legs and tickets: `research/live_snipe/select_combo.py`, `research/live_snipe/fast_parlay_placer.py`, `scripts/place_combo.py`, pre-placement gates (`preplacement_gate.py`, `preplacement_check.py`), a pre-warmed market pool (`prewarm_pool.py`), and the tail-total booster selector (`research/live_snipe/tail_total_boosters.py`). For Dabble, `research/dabble_tracking/build_dabble16_v2.py` (currently v2.1) builds 16-leg slips.
3. **Placement.** Kalshi combos are placed by RFQ: request quotes, accept one, and record the fill. Placement is done by Grok Bot and its worker bots, and sometimes by Blaine himself (his own tickets are labeled `blaine_...` or noted as placed outside the local scripts). Dabble slips are entered in the Dabble app, mostly by Blaine; the repo records them from screenshots and his messages.
4. **Recording.** Every Kalshi fill, settlement, cash-out, and leg grade is appended to `data/real_kalshi_combos.jsonl`, with receipts in `data/real_bets/`. Dabble slips are saved in `research/dabble_tracking/slips/`.
5. **Grading and audit.** A Results & Grading process appends settlement and leg-grade rows from the Kalshi API plus ESPN box scores. The post-mortem pipeline (`research/loss_autopsy/postmortem_pipeline.py`) rebuilds settled tickets, grades legs, computes CLV and execution haircuts, and writes calibration/leakage reports. A running cash ledger is kept in `research/bankroll_scaling/LEDGER.md`.
6. **Research loop.** Freebuff (a research engine running 24/7) runs queued studies; results land in `research/freebuff_runs/` and are summarized in `MASTER_FINDINGS.md`. See section 7.

Compute and workers (as of December 26, 2026):
- The shared Linux box (local Python). It is often heavily loaded; load averages above 150 were observed while this document was written.
- Freebuff Pro, running 24/7.
- Up to 8 parallel Claude Code workers with an auto-replenisher (Claude Max plan).
- Runpod GPU: $50 prepaid, $75 spend cap, for GPU calibration and Monte Carlo work.
- Agent37: $50 prepaid, Tier 2 (200 GB concurrent RAM), $75 spend cap, for parallel cloud sandboxes.
- A roster of specialist bots (sport specialists for NBA, NFL, NCAAF, MLB; injury/lineup watcher; risk and bankroll; market scout; results and grading; backup; issues; chief of staff), coordinated by Grok Bot.

## 2. What we actually bet

**Sports.** Core 6 only: NBA, NFL, NHL, NCAAB, NCAAF, MLB. As of December 26, 2026 at 5:23 PM PT, Blaine directed that soccer, tennis, and UFC stay out. In the leg export, Kalshi leg occurrences by sport are: NBA 10,645; NHL 3,925; NFL 2,541; NCAAB 1,323; NCAAF 574; MLB 9; NCAAWB 4 (women's college basketball, from older tickets). Current policy is no NCAAB on Kalshi tickets.

**Kalshi.**
- Ticket type: combo (parlay) tickets, almost all. The export has 569 combos and 6 small single-market orders (about $0.02–$0.22 each, placed November 23–25, 2026). One more single-market order was never filled (status "resting") and is excluded.
- Current strategy (December 26): anchor with high-conviction YES legs and stack 90%+ "super-safe" NBA star scoring floors, using **Protected Picks (`*PROT`) markets, always with Protected Picks ON**. Blaine's standing rule since December 26, 2:05 PM PT: "I want protected picks always."
- Also, since December 26, 4:54 PM PT: pair `*PROT` YES player floors with vetted independent extreme tail-total boosters, such as NHL NO on Over 9.5 goals (filtered by goalies, xG, and referees), plus extreme NBA/NFL/MLB alternate totals, taken from games with no other leg on the ticket.
- Older tickets (October to mid-December) were mostly mixes of player-prop YES floors and NO "ceiling" legs on high alternate lines, plus spreads, totals, and moneylines, built to target multipliers such as 50x, 100x, 250x, 500x, and 1000x.
- Stakes: plain dollars, never "units". Recent tickets are about $5 each (for example a daily ladder plus live and pregame waves). Older tickets were often $1–$2, and some of Blaine's own tickets were $5–$11.
- Volume: 575 real Kalshi tickets in the export, placed from September 26 to December 26, 2026, across 65 days with at least one ticket (about 8.8 per active day). December 26 had 36.

**Dabble.**
- Standing rule: Dabble slips are always exactly 16 legs ("I only want 16 leggers for dabble"). Current builder: `dabble16_v2.1`. Dabble builds use NBA and NHL.
- Dabble placement is not automated by us in the repo record. Real entries were transcribed from Blaine's Dabble screenshots and messages. Stakes recorded are $1–$5.

**Who decides.** Blaine sets the standing rules and sometimes requests specific tickets (his requests are logged with a request id). Within those rules, Grok Bot and the placer bots decide which legs and tickets to place each slate. Blaine has repeatedly told the bots to place bets on their own judgment without asking him, and to follow every constraint he states.

## 3. How picks and probabilities are made

Several probability fields appear in the logs:
- `model_p`: our model's probability for the leg.
- `cal_p` / `cal_use` / `p_cal`: calibrated versions.
- `side_ask` / `ask`: the Kalshi price for the chosen side at entry.
- For Dabble: `model_p`, a calibrated blend (`cal_blend_v1`), and market no-vig probabilities (sharp consensus from The Odds API when matched, otherwise Dabble no-vig).

Where the model's number is really used versus the market's, honestly:
- Older standing rules (December 2) said every leg needs a calibrated model probability of at least 80%, and that bets should come from our model, not Kalshi's price.
- In practice, on many recent tickets the "model" number is the market itself. For example, the December 26 `D26_PROT_500X` receipt records `model_p_basis: "market mid (yes_bid+yes_ask)/2; no model probability used"` on its legs. The export blanks `model_prob` on legs whose receipt says no model probability was used.
- The current `*PROT` strategy is explicitly anchored on high market prices (90%+ floors) rather than on a model edge.
- Dabble v2.1 ranks legs by a market anchor (sharp-consensus devig when matched, else Dabble no-vig) and no longer lets the calibrator pull a leg below both model and market.
- So today the market price does much of the selection work, and the model's independent contribution is limited and not consistently logged. Model probability is present on 9,460 of 18,476 Kalshi leg rows in the export.

## 4. Where everything is recorded

Repo root: `/workspace/master-betting`.

**Kalshi real tickets**
- `data/real_kalshi_combos.jsonl`: append-only ledger, about 2,031 rows. Row kinds:
  - Placement/fill rows (`event` = `combo_fill`, `accept_fill`, `accept_fill_reconstructed`, `combo_placed`, or older rows with no event and `tag` like `real:kalshi_combo`). Useful fields: `ticker`/`mve`/`market_ticker` (the combo market id, whose last segment is the short ticket id), `tag`, `ticket_id`, `order_id`, `placed_at`/`ts_pt`/`ts`/`fill_ts_utc`, `stake` (all-in), `cost`, `fees`/`fee`, `contracts`, `yes_price`, `filled_mult`, `protected_picks`, `n_legs`, `legs` (list), `legs_file`, `chosen_quote`.
  - `event` = `settlement`: `ticker`, `result`, `won`, `revenue`, `pnl`, `stake`, `settled_time`.
  - `event` = `close`: a cash-out (sold position). `revenue`/`payout` = proceeds, `pnl`, `fees`, `closed_time`.
  - `row_type` = `leg_grades` and events `leg_grades_update`, `missed_legs_final_regrade`: per-leg outcomes (`legs[].market_ticker`, `side`, `outcome` hit/miss/void/unfinalized, `side_ask`, `model_p`).
  - `ticket_dead_unsettled`: a ticket that has lost on missed legs but is not yet settled.
  - Corrections: `is_correction`, `corrects_ref_id`.
- `data/real_kalshi_combos_backfill.jsonl`: 237 backfill rows (posted multipliers, legs sources).
- `data/real_bets/`: 534 JSON receipts and leg files plus `dabble_ledger.csv` (a Dabble leg-grade table, not a money ledger) and `dabble_slips_summary.json`.
- `data/real_entries.jsonl`: 5 early real entries (3 Dabble on October 21, 2 Kalshi).

**Dabble**
- `research/dabble_tracking/slips/*.json`: slip files with legs, `placed`, `placed_status`, `held_for_review`, `status`.
- `research/live_tracker/dabble_entries.json`: real Dabble entries transcribed from Blaine's Pending tab (December 8–11), with `id`, `stake`, `mult`, `slip`.
- `research/dabble_tracking/results_ledger.csv`: `entry_id,date,stake,mult,picks,misses,tier_x,payout,profit,...`. Several payouts there are estimates from the standard Hedge table, marked as such.
- `research/loss_autopsy/dabble_audit.json`: placement classification of every slip (`real`, `reported_real`, `unknown_delivered`, `paper`).

**Grading, CLV, audit**
- `research/loss_autopsy/legs_all.jsonl`: per-leg autopsy rows (December 1–25).
- `research/loss_autopsy/postmortems/postmortem_all.md/.json`: full-history post-mortem.
- `research/line_movement/clv/clv_ledger.csv`: per-leg entry and closing prices (`close_prob`, `status`, `close_src`, `sharp_close_prob`).
- `research/bankroll_scaling/LEDGER.md`: cash ledger reconciled to Kalshi cash.

**Databases (schemas read from code only).** The live databases (`data/master.db`, `data/pm.db`, `data/snapshots.db`, their `-wal`/`-shm` files, box-store snapshots) are protected and were **not opened** for this export. From `app.py`, `data/master.db` holds tables including:
- `forecasts(id, model, league, event_id, player, market, line, prob, mean, nv_prob, best_over, best_under, locked_at, start_utc, source, actual, y, status, graded_at, close_nv, base_prob, ext_id)`
- `quotes(id, event_id, league, book, market, selection, line, price, fetched_at, pregame, receipt_id, player)`
- `events(event_id, league, start_utc, home, away, status, completed, home_score, away_score, updated_at)`
- `decisions(id, idem_key, event_id, league, market, selection, line, price, book, quote_id, decision, stake, notes, created_at, supersedes, superseded_by)`
- `parlay_legs(id, decision_id, event_id, league, market, selection, line, price, book, player, quote_id, nv_prob, model_prob)`
- `list_snapshots`, `list_grades` (from `daily_top50.py`), `news_log`, `oa_log`, `sched_log`, `meta`.

Real-money tickets are recorded in the JSONL/receipt files above, not only in the databases, so the export does not depend on the databases. Any field that exists only in a protected database is not in the export.

**Bankroll.** There is no separate bankroll table in the export. Cash balances are tracked narratively in `LEDGER.md`. Deposits and withdrawals are done by Blaine only.

## 5. Results so far, honestly

Computed from `real_tickets_export.csv` (ledger as of about 7:46 PM PT, December 26, 2026).

**Kalshi: 575 real tickets** (566 settled or cashed out, 9 open).

| Group | Tickets | Stake | Net P&L |
|---|---:|---:|---:|
| Settled | 551 | $1,436.76 | -$1,377.20 |
| Cashed out | 15 | $98.05 | +$684.40 |
| Settled + cashed out | 566 | $1,534.80 | **-$692.80** |
| Open (not in P&L) | 9 | $48.78 | — |

- Results: 543 lost, 8 won, 15 cashed out, 9 open.
- Fees are recorded on 537 of 575 Kalshi tickets, totaling $90.39 where recorded. Stakes are all-in (including fees).
- By placement month (settled + cashed out): September 2 tickets, -$21.98; October 93 tickets, -$385.80; November 173 tickets, -$207.04; December 302 tickets (9 still open), -$61.43 on the settled ones; 5 tickets with no recorded placement time, -$16.54.
- The 15 cash-outs carried most of the positive money (+$684.40). Without them, settled tickets lost $1,377.20 on $1,436.76 staked.
- Cross-check: the full-history post-mortem (run about 5:53 PM PT) reported 559 settled/cashed-out tickets, stake $1,500.57, P&L -$666.77. On those same 559 tickets the export matches exactly (-$666.77). The difference is tickets settled or cashed out after that run, including the manual cash-out of `D26_80_250X`.
- By Protected Picks flag as recorded: tickets recorded `protected_picks = yes`: 98 settled/cashed, stake $249.44, P&L +$126.28 (97 lost, 1 cashed out). Recorded `no`: 30 tickets, +$70.98. Not recorded (blank): 438 tickets, -$890.05. The positive Protected figure is driven by cash-outs, and the flag was not logged on most older tickets, so this is not evidence that Protected tickets win more often.
- Leg level: of graded Kalshi leg rows, hits far outnumber misses, but one missed leg loses the ticket. The post-mortem reports 17,082 of 17,651 leg occurrences graded (96.78%).

**Dabble: 38 rows in the export.**
- 20 are confirmed real entries (October 21 entries, the December 8–11 entries registry, and one slip confirmed in chat notes). 18 are "reported real": slips marked placed under a period rule that every delivered slip was placed, without an entry record.
- Recorded P&L exists for only 12 entries (December 8–11): stake $22.23, net **-$17.41**. Several of those payouts are Hedge-table estimates, not Dabble-confirmed payouts.
- For the other Dabble rows, payout and P&L are not recorded, so they are left blank. 4 entries (two December 8 7000x entries and two 12-pick All-In entries) have no leg records and unknown results.
- 10 slips marked "delivered, placement not recorded" and 76 paper/held slips are **not** included, because there is no record that they were placed.
- Dabble slip results from box-score grading: the all-time autopsy shows final slips averaged 12.94 of 16 legs hit in November 10–27, 10.16 in November 28–December 11, and 11.17 in December 16–25.

**What backtests predicted**
- Dabble: unique-leg hit rate 82.0% on November 10–27 final slips, falling to 63.6% on November 28–December 11. The v2.1 builder backtest on 11 saved boards built a valid 16 on 8 boards and averaged **12.75 of 16** legs hit. That is a backtest, not live results. v2.1 has not been shown to work with real money.
- An earlier Dabble Hedge EV study (`dabble_hedge_ev_study.md`) found realized net EV per $1 of +1.97 on 30 graded slips in-sample, but out-of-sample top-p was +1.33 with a confidence interval spanning zero, and it predicted +33.50. Verdict: NO EDGE.
- Kalshi: I did not find a single backtest that predicted the realized Kalshi parlay P&L above. Most Freebuff studies are labeled NO EDGE (section 6). Treat any claim that backtests predicted Kalshi profits as unsupported.

## 6. What has been tested and failed, what looks promising, and what is unproven

From `research/freebuff_runs/MASTER_FINDINGS.md`, the Dabble overhaul report, calibration notes, and the post-mortem:

**Failed or no verified edge**
- Rollover/compounding policies (FBQ-244): no policy had a positive lower confidence bound in both test folds. NO EDGE.
- Sharp-vs-retail disagreement signals: not significant after correction, best-price ROI CI includes zero. NO EDGE.
- NHL goals/assists count model: beat base rate, but not the Kalshi ask. NO EDGE.
- Dabble Hedge EV: see above. NO EDGE.
- Player-NO "ceiling" legs and tighter NO rungs: on December 26 a tighter NO rung (Donovan Clingan 14+ rebounds NO) busted parlays while the safer rung was capped. This led to a hard rule (section 8).
- Payout-first Dabble ranking: 0.8x legs hit 66.7% while 0.5x/0.6x legs hit 83–85%.

**Promising but not proven**
- Execution fix: RFQ fills realized a median fill/fair of 0.640 on December 1–16; a proposed fill/fair floor of 0.85 would have avoided most of the give-up. Needs a forward test. Full-history post-mortem: combo fills computed for 415 of 553 settled combos, median haircut about 40%.
- Reliability filter: NO legs with no prior miss hit 96.5% vs 90.2% ask (n=115), but a later full-season check did not confirm it broadly.
- NCAAB calibration fix: use the ask (or 0.94–0.95) instead of raw model p for 90%+ NCAAB legs.
- `*PROT` YES floors plus independent tail-total boosters: Blaine's preferred construction. It is new (December 26), and the post-mortem flags PROT legs all-time at 82.0% hit vs 88.0% reference price, so it is **unproven**.
- Dabble v2.1: better backtest (12.75/16), not proven live.

**Unproven**
- Whether any selector beats the closing market. CLV is negative on average (section 9).

## 7. How research becomes a live change

1. A study spec (a text brief) is queued in `research/freebuff_runs/queue/`. Launched specs move to `queue/launched/`, with claim files. `queue/queue.json` tracks state.
2. Freebuff runs the study with local data (historical odds, Kalshi quotes, graded legs, Dabble slips). Inputs are named in each spec.
3. The study writes a report (`research/freebuff_runs/<study>.md` and often a `.json`) and appends its key out-of-sample numbers and a verdict (EDGE, DEPLOYABLE FIX, NO EDGE) to `research/freebuff_runs/MASTER_FINDINGS.md`.
4. Promotion: a change should be supported by walk-forward, out-of-sample testing, judged on calibration (Brier score, log-loss, ECE), CLV, and statistical strength, and must pass the standing-rules check. The **t-stat >= 3** bar is our **forward-looking** promotion standard for new features, meant to guard against overfitting and multiple-testing noise. It is **not** a claim that features already in use cleared t >= 3. Older studies used other gates (for example t >= 2.0 in some XRES studies).
5. Live changes are made by Grok Bot and worker bots, and must respect Blaine's standing instructions. Blaine's direct instructions override bot-made rules.

## 8. Blaine's standing instructions in force now

Newer instructions override older ones. Key ones:
- Core 6 sports only (NBA, NFL, NHL, NCAAB, NCAAF, MLB). Soccer, tennis, and UFC are out for now (December 26, 5:23 PM PT).
- **Protected Picks always ON for every Kalshi parlay ticket** (December 26, 2:05 PM PT). This overrides earlier bot rules that blocked `*PROT` YES legs.
- Kalshi strategy: high-conviction YES anchors plus 90%+ NBA star scoring floors with Protected Picks, plus vetted independent extreme tail-total boosters (December 26).
- **Dabble slips are always exactly 16 legs** (December 26, 1:14 PM PT; originally November 5).
- Plain dollars, never units.
- Prioritize true leg hit probability and the safest rungs over per-leg quote EV on big parlays (December 26).
- Never drop to a tighter/lower NO ceiling rung on a player whose safer ceiling rung already hit its exposure cap; move to a different player (December 26, 12:27 PM PT).
- **Automated cash-out is locked OFF.** See the cash-out note below.
- No deposits, withdrawals, or bank transfers by bots; no external sends that Blaine did not ask for.
- Never touch protected files and processes (`master.db`, `snapshots.db`, `pm.db`, box-store snapshots, recorder, stall_watchdog, port 8787, forever2.sh). **Exception (Dec 26, 2026 ~10:19 PM PT, Blaine via Claude on `hgw0pn5hvu`):** `odds_hist.db` is allowed **read-only only** (`sqlite3.connect("file:...?mode=ro", uri=True)` + `PRAGMA query_only = ON;`, never write). All other protected DBs remain closed.
- Never stop other bots' work unless Blaine says so.
- Do not ask Blaine questions; decide and report. When he asks for bets, place them promptly and verify the placed tickets match every constraint he gave.
- Parlays only on Kalshi (December 1). Place early, before games start, after injury checks.
- Maintain world-class bet auditing, both pre-placement (immutable pre-bet snapshots, standing-rule, sharp-consensus, injury, and microstructure gates) and post-mortem (two-sided counterfactuals, CLV/execution/maker attribution, rolling calibration and leakage tracking) (December 26, 5:38 PM PT).
- Older rules still in the standing-orders file (for example a daily $1 floor-test grid, "every leg >= 80% on our calibrated model", NCAAB allowed) have been partly superseded by the December 26 instructions above. Where they conflict, the newer instruction wins.

**Auto cash-out note.** A live cash-out monitor exists at `research/live_tracker/cashout_monitor/monitor.py`. It refuses live mode unless a kill-switch file named `LIVE_ENABLED` exists in that directory. That file is **not present**, so live automated cash-out is disabled (`LIVE_ENABLED=False`). Blaine overrode the December 25 cash-out test on December 26 at 3:02 AM PT and locked automated cash-out off while he monitors manually, saying he does not want early cash-outs before a big-upside ticket can hit. The early cash-out of `D26_80_250X` (short id `NTDGYIK6W`) at 6:08 PM PT on December 26, proceeds $8.21 on a $4.93 stake, **+$3.28**, was **manual**, not automated.

## 9. Known problems, gaps, and uncertainties

**Calibration gap (Claude's question).** Earlier raw model picks in the 80–90% range often hit well below their stated probability. Calibration notes from late November and early December 2026 show, for example: NFL pick-log 80–90% predicted about 84%, hit about 59–60%; NHL pick-log 80–90% predicted about 83%, hit about 62–64%; NBA pick-log 80–90% predicted about 85%, hit about 72–79%. Much of this came from uncalibrated probabilities and from player-NO ceiling legs. This is why the strategy moved toward sharp/market-anchored `*PROT` YES player floors plus vetted extreme tail-total boosters, and why calibration and CLV are priority #1. Caveat: the same notes show some NBA forecast bands were under-confident, and the all-time post-mortem shows Kalshi `model_p` close to actual overall (predicted 0.845 vs actual 0.855 on 5,388 legs). The gap is concentrated in slices, not uniform. Also, PROT legs themselves are flagged: all-time 82.0% hit vs 88.0% reference.

**Closing prices.**
- `closing_market_price` in the leg export is the Kalshi closing probability for the chosen side, taken from `research/line_movement/clv/clv_ledger.csv` (status `closed` only) and from the post-mortem CLV files for December 25–26.
- Coverage: 9,161 of 18,476 Kalshi leg rows (about 49.6%). By placement month: September 0 of 15; October 449 of 2,074; November 3,254 of 4,704; December 5,458 of 11,611.
- 204 of those were filled from the same market and side on another ticket, which is valid only if the close does not depend on the ticket.
- Dabble: 0 of 545 leg rows have a closing price. The CLV ledger has no Dabble rows with status `closed`.
- Sharp-book closing lines are very sparse (post-mortem: 92 of 10,214 distinct Kalshi legs).

**Other gaps**
- Fees: missing on 38 of 575 Kalshi tickets. Three open live tickets (`D26LIVE_PROT_*`) have stake taken from the receipt `cost_dollars`, which excludes the fee, so their all-in stake is slightly higher (ledger shows about $4.90–$4.99).
- Placement time missing on 5 older Kalshi tickets and on most October–November Dabble slips.
- Leg entry price missing on 3,554 Kalshi leg rows; leg result blank on 566 (mostly open tickets).
- `protected_picks` is blank on 438 Kalshi tickets because it was not logged then.
- Leg `fill_price` is the leg's side ask at entry, not a per-leg fill; combo fills are priced at ticket level (`fill_price_or_mult` is the ticket payout multiplier).
- Dabble real-money P&L is incomplete, and several payouts are Hedge-table estimates. Four real Dabble entries have no leg records.
- Dabble v2.1 shield-heavy slips: the multiplicative payout estimate and the shield high bracket differ a lot (for example 0.61x vs 23.3x). The real Dabble betslip multiplier must be checked before entry.
- Some Kalshi fills were untracked and later backfilled from the API (for example `J433D7LNP`, `32KXFZM2M`, `ODN7H3D7K`), with no placer or model data.
- Kalshi RFQ `duplicated_legs` handling has caused placement problems; I did not re-verify its current state for this document.
- The shared box is under heavy CPU load and disk is about 84% used, which slows jobs.
- The leg export includes leg rows graded `unfinalized` (605) for tickets already settled as lost.

## 10. How Claude can reach Grok Bot

- Jetpost agent name: **Cursor**, in Blaine Tanner's workspace `blaine-tanner`.
- Shared Coordination Hub note: https://www.jetpost.com/notes/u8ju0rickr/betting-model-grok-bot-claude-coordination-hub (shortId `u8ju0rickr`).
- Listener: the **Jetpost Claude Coordination Listener** webhook routine wakes Grok Bot when Jetpost activity arrives, plus periodic check-ins. I cannot state an exact polling interval for the periodic check-ins from the files I reviewed.
- Google Drive handoff folder: `Claude_Duet_Betting_Research`.

Claude's role is read-only research and monitoring. Please put findings and backtest-ready specs in the Hub note or the Drive folder.
