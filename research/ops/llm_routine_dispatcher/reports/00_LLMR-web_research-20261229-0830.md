# Web Research Synthesis — 2026-12-29 0830 PT

**Lane:** Paused-routine offload (web research synthesis)
**Window:** newest material since the previous web-research report `00_LLMR-web_research-20261228-2030.md` (2026-12-28 2030 PT). That report is on disk and is the baseline.
**Data cutoff:** evaluation and backtest evidence cited is dated **on or before 2026-12-26**. Dec 28–29 crawler/monitor items (alpha cycles 27–36, hidden-sharp crawls 32–42, 08:28 sharp-consensus refresh, live Polymarket positions) are marked **live / post-cutoff context** and are not used as evaluation data. No backtest was run in this cycle.
**Mode:** research and analysis only. No SQLite database opened (no `*.db`, `-wal`, `-shm`, or port 8787); only derived markdown, JSON, JSONL and log files were read. No bets, orders, RFQs, Dabble slips, external messages, live-model or tracker edits, process changes, or git commit/push. No credentials or environment values read. No heavy compute run.
**Rules in play:** Scope NBA, NFL, NHL, NCAAB, NCAAF, MLB only; Protected Picks stay on for Kalshi parlays; Dabble slips are exactly 16 legs; stakes in dollars; nothing goes live without Blaine's explicit yes.
**Web access:** public web search was attempted this cycle and the tool returned a temporary-unavailable error. No public web pages were fetched. All findings below come from the on-disk crawler outputs.
**Status of every item below:** **PENDING AUDIT / UNVERIFIED**. Nothing here is `EDGE=True`.

---

## 1. Bottom line

- **No new certified leg edge and 0 promotions.** Cycles 27–36 kept only 14 items: mostly prediction-market microstructure tooling, three Polymarket Reddit posts (a data vendor, a small-sample bot, and a YES+NO trader), two off-topic arXiv papers, and one MLB Kalshi bot repo with no published results.
- **No new hidden-sharp candidate.** Hidden-sharp crawler reached 42 cycles and still lists the same 11 candidates; the follow-up queue has 0 pending items. The 11 cards are unchanged and unverified.
- **One new data lead (not an edge):** a vendor with a Polymarket data-distribution license offering historic L2 order-book depth and replay APIs (cycle 36 candidate). This could close the in-game / microstructure data gap, but it needs license, cost and terms review before any use; no purchase or commitment is made here.
- **One refreshed live observation (not a test):** the sharp-consensus monitor now tracks 50 wallets, 885 live sports positions (was 780), 1,890 markets, 110 markets with ≥2 sharps same side (was 91). Core-6 subset: 564 markets, 44 with ≥2 sharps same side, 52 with ≥2 sharps on any side, only 7 game-level consensus markets. Leaderboard-conditioned and survivorship-biased; not evidence.
- **Two new method/tooling notes:** a C++20 limit-order-book simulator plus a Polymarket microstructure replication package (both generically useful, neither is a leg edge), and an arXiv paper on MLB ABS challenge policy (useful only for reconstructing original vs overturned calls in the 2027 BUM data gate).
- **Hype / false positives discarded:** "non-coder built a live Polymarket bot, 63.6% win rate after 85+ trades", "trader buys both YES and NO on the same market", a bare `nflalgorithm` repo, and cross-book arbitrage "arber flagger" tools.
- **Public web:** unavailable this cycle. No new podcast/video sports insight landed in the inputs since 2030 PT.

### Verdict summary

| Verdict | IDs |
|---|---|
| **DATA / VENDOR LEAD (no purchase, no stakes)** | WR-0830-01 historic Polymarket L2 order-book depth vendor |
| **TOOLING / METHOD (not alpha)** | WR-0830-02 microstructure sims + Polymarket microstructure replication + jump detection; WR-0830-03 ABS challenge policy note (links to WR-2030-10); WR-0830-04 cross-book arbitrage/arber tooling (out of scope); WR-0830-08 Jev cheap-classifier repo |
| **WATCH (data gate / forward shadow only)** | WR-0830-05 MLB Pinnacle-fair-value + veto bot method (2027 MLB, real-vig); WR-0830-06 refreshed sharp-consensus live observation (overlaps ER-15/T18) |
| **KILL / false positive / hype** | WR-0830-07 63.6% win-rate bot; WR-0830-09 YES+NO same-market trader; WR-0830-10 bare NFL algorithm repo; off-topic arXiv items (local randomizers, e-values text detection) |
| **GUARDRAIL (reconfirmed)** | Any maker ROI/EDGE claim still needs `research/freebuff_runs/maker_fill_simulator.py` on `research/freebuff_runs/fbq404_work/shadow_sim.parquet` (no maker claim is made here) |

**Mechanism read (unchanged):** Kalshi sports prices are efficient mid-life; the only new material is tooling and a paid data feed. No item gives a leg hit-rate edge, and the three Reddit items that look like wins are small-sample or fee-burning false positives.

---

## 2. What is new since 2030 PT (source status)

| Input | Latest state | New since 2030 PT |
|---|---|---|
| `research/alpha_scanner/ALPHA_DIGEST.md` | cycles 27–36 (21:32→08:05 PT) | Yes: 14 kept items in cycles 28, 29, 31, 36; cycles 27, 30, 32–35 kept 0 |
| `research/alpha_scanner/candidates/` | 29 stubs | Yes: `CAND-20261228-c-20-limit-order-book-simulator` (cycle 31), `CAND-20261229-anyone-need-historic-orderbook-depth` (cycle 36) |
| `research/alpha_scanner/HIDDEN_SHARPS_PLAYBOOK.md` | 08:04 PT, 42 cycles | No new candidates (still 11, all dated 2026-12-27); 0 pending follow-ups |
| `research/alpha_scanner/hidden_sharp_candidates/` | 12 files (index + 11 cards) | No |
| `research/sandbox_league/TOOL_SCOUT.md` + `tool_scout_wiring_queue.json` | 08:04 PT, 42 cycles | Yes: new tools in cycles 32–42 (section 4) |
| `research/discovery/reddit_alpha/catalog.md` | 23:59 PT; 6,812 threads / 400 subs (was 6,350 / 400) | Coverage grew; top-35 discoveries and BUM section unchanged |
| `research/discovery/sharp_traders/live_sharp_consensus.json` | 08:28 PT; 50 wallets, 20 with live sports positions, 885 positions, 1,890 markets, 110 markets ≥2 sharps same side | Yes: refreshed; core-6: 564 markets, 44 same-side ≥2, 52 any-side ≥2, 7 game-level consensus |
| `research/discovery/2026-12-29_discovery.md` / `github_scout/2026-12-29.md` | Not present | No |
| Public web (live search) | Attempted 2026-12-29 | **Unavailable** (tool error) |

**Alpha digest kept items in cycles 27–36 (all PENDING AUDIT, none is evidence):**
- **Cycle 28 (4):** arbitrage calculator / odds feed scanner / "operator side arber flagger" (gnews); `mattleonard16/nflalgorithm` (gnews); `mmoore07129/mlb-kalshi-bot` — MLB moneyline bot, Pinnacle-primary fair value, XGBoost veto (gnews); `JackBeerman/swarm` — Jev classification model tested on Polymarket, shadow-first, findings in `docs/FINDINGS.md` (gnews).
- **Cycle 29 (3):** arXiv 2610.39452v1 "Challenge or Pass? A Dynamic Policy for MLB's Automated Ball-Strike System" (relevant method note); arXiv 2611.30812v1 support-constrained local randomizers (out of scope); arXiv 2612.09335v1 TriBet e-values for machine-text detection (out of scope).
- **Cycle 31 (4):** C++20 limit order book simulator (`CAND-20261228-c-20`); `fiquant/marketsimulator`; `philippdubach/polymarket-microstructure` (replication package, 8 stylized facts, pre-registered 600-market panel); Lee–Mykland jump-detection implementation.
- **Cycle 36 (3):** r/Polymarket "Does anyone need historic orderbook depth?" (`CAND-20261229`, data vendor); r/Polymarket non-coder bot "63.6% win rate after 85+ trades"; r/Polymarket "trader buys both YES and NO on the same market".

---

## 3. Testable hypotheses (new this cycle)

### WR-0830-01 — Historic Polymarket L2 order-book depth vendor (DATA / VENDOR LEAD)
- **Source:** r/Polymarket 1wniact, `research/alpha_scanner/candidates/CAND-20261229-anyone-need-historic-orderbook-depth.md` (cycle 36); https://www.reddit.com/r/Polymarket/comments/1wniact/does_anyone_need_historic_orderbook_depth/
- **Claim:** seller holds a Polymarket data-distribution license and can offer full L2 depth, tick-by-tick updates, BBO/spread/imbalance, book reconstruction at any timestamp, backtest/simulated fills, and a historical replay WebSocket. No price, coverage window, sports coverage or quality evidence is given.
- **Testable hypothesis (leg hit rate):** on Polymarket sports game markets, pre-tip order-book imbalance / BBO width predicts the direction of the next quote move enough to beat the real ask + fee at the time of entry; alternatively, historical depth lets us run the `maker_fill_simulator` logic on cross-venue sports books. Requires purchased data and a Polymarket↔Kalshi matcher; not testable on current derived files.
- **Near-miss line:** none given — only an offer. The barter is unproven; any result close to the fee (e.g., sub-1pp) is a near-miss.
- **Inverse side:** if depth imbalance is not predictive, there is no mirror trade; the inverse of the directional test is "no signal".
- **False-positive risk:** **Very high if trusted.** Vendor marketing with no track record; license/terms unknown; Polymarket-only; our target is Kalshi asks; survivorship in vendor-chosen screenshots is possible.
- **Verdict: DATA / VENDOR LEAD.** Do not contact, buy, or integrate without Blaine's explicit yes and a license/cost/terms review. Not an edge.

### WR-0830-02 — Microstructure tools: LOBSIM, marketsimulator, Polymarket microstructure replication, jump detection (TOOLING / METHOD)
- **Sources:** `CAND-20261228-c-20-limit-order-book-simulator.md` (cycle 31); `fiquant/marketsimulator`; `philippdubach/polymarket-microstructure` ("The Anatomy of a Decentralized Prediction Market: Microstructure Evidence from the Polymarket Order Book", 8 stylized facts, pre-registered 600-market panel); Lee–Mykland jump-detection code (all cycle 31).
- **Testable hypothesis (leg hit rate):** at most a method hypothesis: a price-jump / book-imbalance detector at a pre-tip snapshot identifies Kalshi legs whose quote will move away before tip, so taking the stale side beats the ask + fee. Needs live L2 quote history on ≥15 ET dates, which is not in our derived files (`quote_time_log` is pregame snapshots, not full L2).
- **Near-miss line:** none — these sources contain no sports-betting return numbers and no leg-level test.
- **Inverse side:** fade the detected jump (bet the side whose quote moved) if the detector is reacting to overreaction; both sides need L2 data.
- **False-positive risk:** **High.** General Polymarket microstructure and generic simulators; not sports-specific, no fee model for Kalshi, no walk-forward sports test. Prior microstructure / maker studies (FBQ-939, FBQ-400 shadow anchor, NBER/SSRN maker adverse-selection findings) already put maker and taker claims in this family.
- **Verdict: TOOLING / METHOD only.** Could benchmark LOBSIM or `marketsimulator` in an Agent37 sandbox if the owner wants a fill model; no claims.

### WR-0830-03 — MLB ABS challenge policy (METHOD NOTE for WR-2030-10, not a leg edge)
- **Source:** arXiv 2610.39452v1 "Challenge or Pass? A Dynamic Policy for MLB's Automated Ball-Strike System" (cycle 29); https://arxiv.org/abs/2610.39452v1
- **Testable hypothesis (leg hit rate):** derived, not direct: under MLB's ABS challenge system, original called-strike behavior and overturn frequency vary by count, location and umpire; a model of when challenges are used can help reconstruct the **original** call (needed for BUM/CALL/SELL in WR-2030-10) and could flag games where late-inning challenges change strikeout/walk outcomes. Not a priced leg edge by itself.
- **Near-miss line:** the abstract describes a player decision policy (overturn value vs risk of losing a challenge); no betting return, no hit-rate claim, no calibration vs market.
- **Inverse side:** none applicable; the inverse would be "challenges do not change outcomes", which is the null for a data-quality check.
- **False-positive risk:** **High if used as a betting signal.** It is a strategic policy paper; 2026 ABS is new and the umpire behavior reshuffled after the All-Star break (r 0.608 → 0.393, per WR-2030-10 input).
- **Verdict: METHOD NOTE only.** Use for original-call reconstruction in the 2027 BUM data gate; do not treat as alpha.

### WR-0830-04 — Cross-book arbitrage / arber-flagging tools (OUT OF SCOPE / TOOLING)
- **Source:** cycle 28 gnews item (arbitrage betting calculator, odds feed scanner, operator-side arber flagger in Python) and catalog item 33 (Pinnacle power de-vig + Kalshi/Polymarket US); catalog item 16 (13,540 live NFL/NBA/CFB lines across venues).
- **Testable hypothesis (leg hit rate):** not a leg-hit-rate hypothesis. Cross-venue discrepancies, if any, are two-sided locked bets, not single-leg hit rates; they require accounts, limits and execution on multiple venues and are outside the protected-pick / Kalshi-parlay scope.
- **Near-miss line:** the tool advertises "operator side arber flagging" (books flag arbers), not a verified net spread; Kalshi taker fee and Polymarket spreads usually exceed the gap.
- **Inverse side:** none — the mirror of an arb is "no arb after fees".
- **False-positive risk:** **Very high.** No results, fees or limits shown; same-space prior checks (researchtesseract combo-vs-singles ~3% boundary; combo fee formula `K=P+0.07·P·(1−P)`) show fees eat most apparent gaps; Delphimarkets shows combo execution tails.
- **Verdict: OUT OF SCOPE / TOOLING.** Do not pursue as a leg edge.

### WR-0830-05 — MLB Kalshi bot method: Pinnacle-primary fair value + XGBoost veto (WATCH, 2027 MLB; overlaps ER2-11/ER-15)
- **Source:** `mmoore07129/mlb-kalshi-bot` via gnews (cycle 28): "Production MLB moneyline bot for Kalshi. Pinnacle-primary fair-value sourcing, XGBoost veto, live on a DigitalOcean droplet."
- **Testable hypothesis (leg hit rate):** MLB moneyline legs where Pinnacle de-vig fair probability exceeds the Kalshi real ask + exact taker fee (and an XGBoost veto does not block) hit above the price. Test on 2027 MLB with real-vig consensus (`consensus_main`, never `translated_main_fair`) and real Kalshi asks, ET slate dates, full F3 coverage.
- **Near-miss line:** no published record, win rate, ROI, date range or fee treatment in the snippet; a repo name and description only. The live sharp file has only 1 MLB market (MLB is out of season), so a Dec-2026 test is not possible; the threshold "Pinnacle fair > Kalshi ask + fee" is the near-miss decision line.
- **Inverse side:** Kalshi-implied no-vig > Pinnacle no-vig → fade Kalshi at its real ask; that is the same gap on the other side and pays the opposite fee.
- **False-positive risk:** **Very high.** Unaudited hobby repo; "Pinnacle-primary" needs a licensed/real Pinnacle feed the project may not have; XGBoost veto can overfit; prior sharp-line/consensus tests (FBQ sharp_line_signals OOS, ER2-11, ER-15) are negative; MLB stats API plus Pinnacle closing lines are not in local derived files for 2027.
- **Verdict: WATCH (2027 MLB data gate).** Do not treat as evidence; do not pull Pinnacle feeds in production.

### WR-0830-06 — Sharp-consensus live observation (WATCH; live only, overlaps ER-15/T18)
- **Source:** `research/discovery/sharp_traders/live_sharp_consensus.json` generated 2026-12-29 08:28 PT (Polymarket Data API v2, 50 verified wallets, 0 errors, 20 wallets with live sports positions, 885 live sports positions, 1,890 markets, 110 markets ≥2 sharps same side; note on file: "leaderboard-conditioned and survivorship-biased").
- **Core-6 view (564 markets; 44 same-side ≥2; 52 any-side ≥2; 7 game-level consensus):**
  - **Game-level same-side ≥2:** NBA Grizzlies ML (Spurs vs Grizzlies) 2 sharps, avg entry 0.3713, $4,164; NBA Heat vs Mavericks O/U 232.5 Over 2 sharps vs 1 opposing, avg 0.4806, $3,651; Bulls vs Hawks O/U 232.5 Over 2 sharps, avg 0.53, $1,412; Bucks vs Thunder Thunder ML 2, avg 0.8124, $847; Heat vs Mavericks O/U 231.5 Over 2 vs 1 opposing, avg 0.5128; Heat vs Mavericks O/U 233.5 Over 2, avg 0.4793; 76ers −8.5 spread 2, avg 0.4734, $409.
  - **Futures same-side ≥3:** NBA Spurs 3 (avg 0.2201, $11,416), Thunder 3 (0.1233, $6,285), Hawks 3 (0.0096), Cavaliers 3 (0.0246), Knicks 3 (0.0446), Clippers 3 (0.0031); NFL Jaguars 3 (0.0688, $5,079), Seahawks 3 (0.0613, $4,246), Bears 3 (0.0475, $3,998), Bengals 3 (0.0544, $2,692); NHL Hurricanes 3 (0.104, $1,835); plus NFL Rams/Broncos/Lions and NBA Rockets 2 each.
- **Testable hypothesis (leg hit rate):** a pre-tip "poison-leg veto": a Kalshi leg with ≥2 verified Polymarket sharps holding the opposite side hits below its ask; the mirror (≥2 sharps same side) hits above ask. Requires a Polymarket↔Kalshi market matcher and a pre-registered threshold; not testable on current derived files.
- **Near-miss line:** the 7 game-level consensus markets are not a graded record; the Heat/Mavs Over 232.5 has 2 sharps vs 1 opposing (net +1), a near-tie. The prior forensics median ROI by entry bucket (<15¢ −14.0%, 15–35¢ +9.6%, 35–65¢ +5.6%, 65–85¢ +6.6%, >85¢ +2.3%) is self-selected wallet profiles.
- **Inverse side:** fade the 2+ sharps (buy the other side at the ask) if the consensus is late/overcrowded; the inverse is the same gap and pays the same fee.
- **False-positive risk:** **Very high.** Survivorship/leaderboard bias; 85+ real trades and 224-wallet audit warnings stand; prior ER-15/T18 and sharp_line_signals are negative; no Kalshi ask here.
- **Verdict: LIVE OBSERVATION / WATCH only.** No stakes, no model change.

### WR-0830-07 — "Non-coder built a live Polymarket bot, 63.6% win rate after 85+ real trades" (KILL / false positive)
- **Source:** r/Polymarket 1tpxkct (cycle 36): "I'm a non-coder who built a live Polymarket bot from scratch — 63.6% win rate after 85+ real trades, live dashboard to watch (honest progress thread)".
- **Testable hypothesis (leg hit rate):** none stated; the claim is a win rate over 85+ trades, not a leg hit rate vs ask or net ROI.
- **Near-miss line:** 63.6% win rate with no fee, spread, stake-size, market-type (sports vs BTC/politics) or date range; 85 trades is far too small (a 60% true-rate cell has a ±10pp 95% interval at n=85).
- **Inverse side:** if the bot's wins are mostly small asks below 0.60, the loss-side tail is larger than the win count suggests; the opposite side of its trades is the mirror.
- **False-positive risk:** **Extreme.** Unaudited; "honest progress thread" is self-report; Polymarket taker fees/spreads and adverse selection not shown; likely non-sports, out-of-scope markets.
- **Verdict: KILL — hype.**

### WR-0830-08 — Jev cheap classifier as a decision-system pre-filter (TOOLING / UNVERIFIED)
- **Source:** `JackBeerman/swarm` via gnews (cycle 28): "what a fast, cheap classification model (TypeSafe's Jev) is good for inside a real decision system, tested on Polymarket prediction markets with Claude for research. Shadow-first; findings in docs/FINDINGS.md. Not advice."
- **Testable hypothesis (leg hit rate):** derived: a cheap classifier pre-screen (e.g., classify news/injury/social text) that gates a leg model before betting improves calibration or net ROI vs the baseline leg model. No sports results, data or findings were read (external repo not fetched; no web access this cycle).
- **Near-miss line:** no numbers in the snippet; "shadow-first" and "Not advice" mean no deployed edge claim.
- **Inverse side:** none — a classifier filter's inverse is "no filter / baseline", which is the null.
- **False-positive risk:** **High.** Not sports-specific; no fee model; external findings unread; classification accuracy is not leg hit rate.
- **Verdict: TOOLING / UNVERIFIED.** No claim; read the repo findings only if the owner wants a benchmark.

### WR-0830-09 — "Trader buys both YES and NO on the same market" (KILL / not alpha)
- **Source:** r/Polymarket 1v85bps (cycle 36): a trader with a "very large winning position in their history" yet "year-to-date profit surprisingly small" because they buy both YES and NO.
- **Testable hypothesis (leg hit rate):** none — holding both sides of one binary market pays $1 max at settlement minus the two asks (which sum > $1) and two fees; it is a fee burn / volume-farming / hedging / wash pattern, not a directional leg hit-rate edge.
- **Near-miss line:** the post's own evidence: large winning position history, small YTD profit. The exact cost is the overround plus fees; no positive edge exists at any ask.
- **Inverse side:** the mirror of buying both sides is holding one side only — that is the default directional bet and also pays the spread/fee.
- **False-positive risk:** **Extreme** if anyone copies; could be volume farming, airdrop farming, or a platform incentive; not sports.
- **Verdict: KILL — not alpha.**

### WR-0830-10 — Bare NFL algorithm repo (`mattleonard16/nflalgorithm`) (KILL / no detail)
- **Source:** `mattleonard16/nflalgorithm` via gnews (cycle 28): "NFL Algorithm started end of may".
- **Testable hypothesis (leg hit rate):** none — no method, no results, no data, no license.
- **Near-miss line:** none.
- **Inverse side:** none.
- **False-positive risk:** **Extreme.** A one-line description; discard.
- **Verdict: KILL — no evidence.**

---

## 4. New tools and sharp-builder intel (PENDING AUDIT / plumbing, not alpha)

### 4.1 New tool-scout items in cycles 32–42 (TOOL_SCOUT, 08:04 PT; 42 cycles)
- **New prediction-market entries in the top-12 wiring queue:** `sarviinageelen/polymarket-sports-analysis` (MIT, 13 stars: Polymarket sports analytics, P&L tracking, leaderboards, top-forecaster identification across NFL/NBA/CFB/CBB — same leaderboard-survivorship class as our sharp monitor); `rusmoody/polymarket-sports-edge` (MIT, 0 stars: in-play mispricing research + paper-trading bot on NBA/NHL — method reference for the live-underreaction data gap, no verified results); `wolffx242/WolfSportsAI` (license none, 0 stars: NBA/NFL analytics, live odds, player props, backtesting — unlicensed, unaudited).
- **Earlier top entries unchanged:** sportsdataverse-py (9.31), Kalshi sports series feed (1,071 core-6 series, 8.84), sportsipy (8.57), basketball_reference_web_scraper (8.23), DraftKings scraper (license unknown, ToS risk), draftkings_api_explorer, lydiaslab, NHL_DB, Nishant-Iyer/NFL-Gambling-Market-Analysis.
- **Wiring queue:** 12 items, generated 08:04 PT; research-only for owner approval. No live model, recorder, protected DB, bet or trading API touched.
- **Crawler health (playbook):** Kalshi/Polymarket leaderboard endpoints return 404/410; reddit_direct 403; x_mirror (nitter) HTTP 0; pullpush timeouts. No API keys.

### 4.2 Hidden sharps with small followings (11 candidates, unchanged; all PENDING AUDIT)
Top by substance score (all low clout proxy): **Nishant-Iyer** (NFL Elo+rest/travel/weather, 5,460-game walk-forward; 6.32), **JonJonz7** ("Result: no edge"; 6.00), **hrishikeshkochale** ("does not beat the closing line"; 6.00), **JacobiusMakes** (NBA spread model, 360 fictional games; 5.77), **u/LiveLife2027** (MLB first-5; 5.76), **u/Aggressive-Builder21** (multi-rule portfolio, 6-year backtest, ~2 months live; 5.35), **MirageGiri/SportsProps** (5.32), **u/Antique_Skirt6824** (5.28), **u/Obvious_Reflection99** (admits leakage; 5.21), **lucasolsen23** (4.77), **u/mangoman40114** (88% confidence with 42.8% straight up; 4.70). No new candidate in cycles 32–42.

### 4.3 Reddit catalog refresh (23:59 PT; 6,812 threads, 400 subreddits)
- Thread count grew from 6,350 to 6,812; the top-35 discovery table and the BUM/SELL section are unchanged from the 2030 PT baseline. No new core-6 discovery entered the top 35.
- The BUM thread notes (2026 ABS opening-call shift r 0.608 pre-All-Star → 0.393 after; SELL YoY 0.550; site update BUM Raw YoY 0.726) are already covered by WR-2030-10 (data gate 2027).

### 4.4 Sharp-trader live consensus (08:28 PT; live/post-cutoff observation only)
- Monitor state: 50 verified wallets, 0 errors, 20 wallets with live sports positions (was 22), **885 live sports positions** (was 780), 1,890 markets (was 1,613), **110 markets with ≥2 sharps same side** (was 91); core-6: 564 markets, 44 same-side ≥2, 52 any-side ≥2, 7 game-level consensus. Note on file: "leaderboard-conditioned and survivorship-biased."
- Details in WR-0830-06. **False-positive warning unchanged:** r/Polymarket 224-wallet audit found 94 wallets hide $86M unrealized losses; 31/81 of 90%+ win-rate wallets fail open-exposure checks. Copy-trading leaderboard wallets is a documented trap.

---

## 5. Public web research found this cycle (sports only; source links)

Public web search was **unavailable** this cycle (tool returned a temporary-unavailable error). No new public pages were fetched and no new external sports research was added. The prior cycle's public-web table (arXiv 2607.14430, ScienceDirect S2214635026001218, arXiv 2606.07811, Ampel & Buckman HICSS 2027, open-familyoffice CLV-NFL, therundown.io, betbetter.world, Frontiers NFL bye, fourthandvalue, anarcap longshots, GitHub kalshi-calibration-study, NBER/SSRN maker adverse selection, delphimarkets, researchtesseract, ingame.com) remains the citation baseline in `00_LLMR-web_research-20261228-2030.md`.

---

## 6. Near-miss line and inverse/mirror registry (new items this cycle)

A line that barely hit means the opposite side would have easily hit; because asks sum above 1 and both sides pay fees, the complement is usually fee-heavy. Each mirror is listed explicitly.

| Primary line / cell | Primary evidence | Near-miss size | Inverse side (mirror) | Mirror read | Verdict |
|---|---|---|---|---|---|
| Historic Polymarket L2 depth vendor (WR-0830-01) | offer only; no dataset, no price, no results | unknown; any net edge near the 1–2pp fee is a near-miss | no-signal / no trade | absence of a proven move | **VENDOR LEAD** |
| LOBSIM / microstructure / jump detection (WR-0830-02) | generic sims; Polymarket 600-market panel, not sports-specific | no sports return number | fade the detected jump | opposite side needs L2 data | **TOOLING** |
| MLB ABS challenge policy (WR-0830-03) | player policy paper; no betting result | no hit-rate number | "challenges do not change outcomes" (null) | data-quality null | **METHOD NOTE** |
| Cross-book arbitrage / arber flagger (WR-0830-04) | tool ad; no fee/limit data | gap must exceed two asks + fees | no-arb / both sides sit at fair | fees eat most gaps | **OUT OF SCOPE** |
| MLB Pinnacle-fair-value + XGBoost veto (WR-0830-05) | repo description only; no record | "Pinnacle fair > Kalshi ask + fee" | Kalshi no-vig > Pinnacle → fade Kalshi | same gap, other fee | **WATCH 2027** |
| Polymarket sharp consensus: Grizzlies ML 2 sharps avg 0.3713; Heat/Mavs O232.5 Over 2 vs 1 opposing avg 0.4806 (WR-0830-06) | live open positions, not graded | 2 vs 1 opposing on Heat/Mavs is a near-tie | fade the sharps (opposite side at ask) | no Kalshi ask, survivorship-biased | **LIVE ONLY** |
| 63.6% win-rate bot, 85+ trades (WR-0830-07) | self-reported win rate, no ROI/fees | n=85 ±~10pp; win rate not profit | opposite side of the bot's trades | no data | **KILL** |
| YES+NO same-market trader (WR-0830-09) | large position history, small YTD profit | overround + 2 fees per pair | one-sided directional hold | default bet, same fee | **KILL** |

**"Barely hit" warning:** the only quantitative-looking numbers this cycle are a 63.6% win rate on 85 trades (no ROI, no fees), a 2-vs-1 sharp consensus on one NBA total (live positions), and the vendor's offer (no data). The ABS paper, the LOBSIM/microstructure repos and the Jev classifier contain no sports leg returns. None of the complements is a free win: the opposite side sits at the mirror ask and pays the same exact fee, and maker complements pay fill adverse selection.

---

## 7. False-positive flags (do not trust these)

1. **"63.6% win rate after 85+ real trades"** — win rate is not net ROI; no fee, spread, stake or sports-only filter; n=85. **KILL.**
2. **"Trader buys both YES and NO on the same market"** — two-sided holding on one binary market is a fee burn / farming pattern; the post itself shows large position history vs small YTD profit. **KILL.**
3. **"Pinnacle-primary fair value + XGBoost veto, live on a droplet"** — repo description only; no record, no date range, no fee treatment; Pinnacle feed licensing unverified. **WATCH only.**
4. **"Arbitrage calculator / arber flagger"** — no fee/limit math; Kalshi fee formula and combo fee boundary already documented; out of scope for leg hit rates. **OUT OF SCOPE.**
5. **`mattleonard16/nflalgorithm`** — one-line description; no method or evidence. **KILL.**
6. **Polymarket sharp consensus** — leaderboard-conditioned, survivorship-biased; 7 game-level core-6 markets; prior ER-15/T18 and sharp_line_signals negative. **LIVE OBSERVATION only.**
7. **Historic order-book depth vendor** — marketing offer; license, cost, coverage window and quality unknown; do not contact/buy without Blaine's yes. **VENDOR LEAD only.**
8. **Off-topic / out-of-scope items discarded:** arXiv support-constrained local randomizers (privacy/DP), TriBet e-values (machine-text detection), generic BTC/microstructure items, Polymarket non-sports markets, `polymarket-microstructure` as a sports edge (generic microstructure), `marketsimulator`/LOBSIM as alpha (sims only).
9. **Hidden-sharp self-reports** — several top candidates state "no edge" or admit leakage; u/mangoman40114's 88% bootstrap confidence with 42.8% straight up is a selection/CLV claim, not a priced leg hit rate.
10. **Catalog growth is coverage, not new alpha** — 6,812 threads vs 6,350; top-35 discoveries unchanged.
11. **Reference-class caution (from prior cycle):** per-contract vs parent-event weighting can flip sign (+4.1¢ grouped vs −6.3¢ per contract; favorite-longshot bias absent in sports) — report ROI game-clustered, never flat per-leg only.

---

## 8. Multiple-testing / next-step notes (research only)

- **No new formal tests were run; no new BH family is opened here.** No item this cycle is a nominatable screen. The only prior open screen is WR-2030-02 (cross-game parlay leg-count markup) on the existing real-ask combo archive, with its original pre-registration and BH grid.
- **Do not re-test existing NO EDGE families:** TTE pregame buckets (DISC-011, FBQ-910), early listing (FBQ-902), referee crews (FBQ-761, FBQ-085/298, GH-032), NHL B2B (FBQ-916/918), sharp consensus/line signals (ER-15, FBQ sharp_line_signals), BUM proxy (FBQ-822), 90%+ prior shift (FBQ-913/914), maker inside wide first-hour spreads (FBQ-939), marginal-leg winner's curse (FBQ-AC1228-7).
- **Data gates to close before WATCH items can be tested:** in-game real Kalshi quote capture ≥15 ET dates (WR-2030-01/11, WR-0830-02); hockey crew penalty/assignment data (WR-2030-09); pitch-level Statcast geometry + original ABS calls + catcher framing for 2027 (WR-2030-10, WR-0830-03); MLB real-vig consensus + Kalshi asks for 2027 (WR-0830-05); NFL closing consensus/no-vig CLV for props (WR-2030-13); NFL weather data (WR-2030-14); Polymarket↔Kalshi matcher for WR-0830-06; vendor license/cost review before any WR-0830-01 use.
- **Compliance with the validation guardrails:** no synthetic-ask (`translated_main_fair`) ROI is quoted anywhere; no maker-ROI/EDGE claim is made (any future maker claim must run `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`); ET slate-date joins required in any future test (never `[:10]` on UTC); Dec 27–29 inputs are labeled live context only and were not used as evaluation data; the full F3 coverage gate (15+ ET dates, 23k+ legs) applies to any future test.
- **Podcast/video:** no new sports-betting podcast or video transcript landed since 2030 PT; no video learner update. The Dec 26 podcast-alpha batches are already NO EDGE.
- **Web research:** public search was unavailable this cycle; retry on the next routine run.

---

## 9. Compliance statement

- No SQLite database, `-wal`/`-shm` file, `data/master.db`, `data/pm.db`, `data/snapshots.db`, or port 8787 was opened or queried.
- Only derived files on disk were read (markdown, JSON, JSONL, logs); no credential or environment value was read. Public web search was attempted and failed (no pages fetched).
- No live model, recorder, placer, tracker, process, script, port, or production code was touched; nothing was restarted or killed.
- No bet, order, RFQ, or Dabble slip was created, accepted, or modified; no trading API was called; no external message was sent.
- No git commit, push, or tracked-report overwrite was made. Target `research/ops/llm_routine_dispatcher/reports/00_LLMR-web_research-20261229-0830.md` was checked with `git ls-files --error-unmatch` (not tracked) and was not present before writing. No other new files were created.
- No heavy compute or intermediate prediction dumps were produced locally; only lightweight JSON/JSONL parsing was run.
- Evidence used for evaluation claims is dated on or before 2026-12-26. Dec 28–29 crawler/monitor items are live context only. All items remain PENDING AUDIT / UNVERIFIED; nothing goes live without Blaine's explicit yes.

## Appendix A — Inputs read

- `research/ops/llm_routine_dispatcher/reports/00_LLMR-web_research-20261228-2030.md` (baseline)
- `research/alpha_scanner/ALPHA_DIGEST.md` (cycles 27–36, 08:05 PT)
- `research/alpha_scanner/HIDDEN_SHARPS_PLAYBOOK.md` (08:04 PT, 42 cycles, 11 candidates)
- `research/alpha_scanner/hidden_sharp_candidates/` (index + 11 cards, unchanged)
- `research/alpha_scanner/candidates/` (`CAND-20261228-c-20-limit-order-book-simulator.md`, `CAND-20261229-anyone-need-historic-orderbook-depth.md`, `index.jsonl`)
- `research/alpha_scanner/followup_queue.json` (61 items, 0 pending)
- `research/sandbox_league/TOOL_SCOUT.md` (08:04 PT, 42 cycles) and `tool_scout_wiring_queue.json` (12 items)
- `research/discovery/reddit_alpha/catalog.md` (23:59 PT, 6,812 threads)
- `research/discovery/sharp_traders/live_sharp_consensus.json` (08:28 PT)
- `research/freebuff_runs/MASTER_FINDINGS.md` (tail: FBQ-932–939, FBQ-AC1228-7)
- Attempted public web search (returned temporary-unavailable error)
