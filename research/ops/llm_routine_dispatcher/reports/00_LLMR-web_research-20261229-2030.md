# Web Research Synthesis — 2026-12-29 2030 PT

**Lane:** Paused-routine offload (web research synthesis)
**Window:** newest material since the previous web-research report `00_LLMR-web_research-20261229-0830.md` (2026-12-29 0830 PT). That report is the baseline.
**Data cutoff:** evaluation and backtest evidence cited is dated **on or before 2026-12-26**. Dec 28–29 crawler/monitor items (alpha cycles 37–57, hidden-sharp crawls 43–64, 20:25 sharp-consensus refresh, live Polymarket positions) are marked **live / post-cutoff context** and are not used as evaluation data. No backtest was run in this cycle. Grading results quoted from `MASTER_FINDINGS.md` (FBQ-962/963/965, FBQ-958/960, GH-034/035/036) were produced by other lanes from data dated <= 2026-12-26.
**Mode:** research and analysis only. No SQLite database opened (no `*.db`, `-wal`, `-shm`, or port 8787); only derived markdown, JSON, JSONL and log files were read. No bets, orders, RFQs, Dabble slips, external messages, live-model or tracker edits, process changes, or git commit/push. No credentials or environment values read. No heavy compute run.
**Rules in play:** Scope NBA, NFL, NHL, NCAAB, NCAAF, MLB only; Protected Picks stay on for Kalshi parlays; Dabble slips are exactly 16 legs; stakes in dollars; nothing goes live without Blaine's explicit yes.
**Web access:** public web search was attempted this cycle and the tool returned a temporary-unavailable error again. No public web pages were fetched. All findings below come from the on-disk crawler outputs (plus source links already recorded there).
**Status of every item below:** **PENDING AUDIT / UNVERIFIED**. Nothing here is `EDGE=True`.

---

## 1. Bottom line

- **No new certified leg edge and 0 promotions.** Cycles 37–57 kept only 3 items: a KBO win-probability model (out of scope — KBO is not in the six sports), an NFL props site whose Reddit body is `[removed]`, and a 2017 MLB primer. None is a leg hit-rate finding.
- **The single best new lead is a method paper, not a pick:** Walsh & Joshi (arXiv 2303.06021, v4 Feb 2024) report that selecting the NBA model by **calibration** instead of accuracy gave held-out-season ROI +34.69% vs −35.17% (accuracy-selected). Caveats: one test season, published odds, no vig/fee model. It is already queued as the discovery experiment `calibration_first_model_selection_real_asks`; this cycle adds the source link and a frozen walk-forward test design on real Kalshi asks.
- **No new hidden-sharp candidate.** Hidden-sharp crawler reached 64 cycles (was 42 at 08:30) and still lists the same 11 candidates (all dated 2026-12-27); follow-up queue has 0 pending items, 2 done. Every card remains unverified.
- **No new tool-scout wiring item.** TOOL_SCOUT regenerated at 20:33 PT; the top-12 wiring queue is unchanged (same 12 repos/feeds as at 08:04 PT). One useful new guardrail tool appeared in the GitHub scout: `millibook/polymarket-checks` (MIT, 11 stars, 2026-12-26) finds wrong historical fees, token inversions and 1s look-ahead leaks in Polymarket backtests — relevant to our validation discipline, not alpha.
- **One refreshed live observation (not a test):** sharp-consensus monitor at 20:25 PT tracks 50 wallets, 22 with live sports positions (was 20), 817 live sports positions (was 885), 1,820 markets (was 1,890), 96 markets with ≥2 sharps same side (was 110). Core-6: 536 markets, 60 same-side ≥2 (was 44), 72 any-side ≥2 (was 52). Largest single consensus: NBA Rockets −1.5 spread, 7 sharps, $11,037, avg entry 0.4924. Leaderboard-conditioned and survivorship-biased; not evidence.
- **Reddit catalog coverage grew again** (7,979 threads / 589 subreddits vs 6,812 / 400 at 08:30); the top-35 discovery table and the BUM/SELL section are unchanged.
- **Today's other-lane grading stayed negative/inconclusive:** FBQ-962 (NBA/NHL/MLB luck-conversion) NO EDGE, FBQ-965 (BH cell replication) NO EDGE, FBQ-958 (copula key-number model) NO EDGE, FBQ-960 (NBA coach first-substitution inheritance) NO EDGE, FBQ-963 (NHL physical burden) INCONCLUSIVE, GH-034/GH-035/GH-036 (world-intel, edgeforager, sportsdata-mcp reuses) NO EDGE. This supports the standing "market is efficient on executable prices" prior.
- **Hype / false positives discarded:** removed NFL props site post, 2017 MLB primer, generic hobby repos (AnzaAbbasi/Sports-Betting-Model, jkramer24/quant-sports-betting), crypto/weather Polymarket bots (out of scope), and the HN "NBA Edge Index" small-sample Polymarket calibration post (n=119).
- **Public web:** unavailable this cycle. No new podcast/video sports insight landed in the inputs since 08:30 PT.

### Verdict summary

| Verdict | IDs |
|---|---|
| **OPEN TEST CANDIDATE (method; not an edge)** | WR-2030B-01 calibration-first vs accuracy-first model selection (Walsh & Joshi, arXiv 2303.06021) on real Kalshi asks |
| **METHOD / TOOLING (not alpha)** | WR-2030B-02 base-rate prior-shift recalibration (arXiv 2611.26716); WR-2030B-03 `georgedouzas/sports-betting` walk-forward harness (MIT); WR-2030B-04 `millibook/polymarket-checks` backtest-bug checks; WR-2030B-05 KBO win-prob model (out of scope, method reference only) |
| **WATCH (data gate / forward shadow only)** | WR-2030B-06 refreshed sharp-consensus live observation (overlaps ER-15/T18, WR-0830-06); WR-2030B-07 HN "NBA Edge Index" small-sample Polymarket calibration (low signal, do not re-open closed 90%+ family) |
| **KILL / false positive / hype / out of scope** | WR-2030B-08 removed NFL props site; WR-2030B-09 2017 MLB Betting Primer; WR-2030B-10 hobby NBA/NFL value-model repos; out-of-scope Polymarket crypto/weather bots and trading frameworks |
| **GUARDRAIL (reconfirmed)** | Any maker ROI/EDGE claim still needs `research/freebuff_runs/maker_fill_simulator.py` on `research/freebuff_runs/fbq404_work/shadow_sim.parquet` (no maker claim is made here); no synthetic-ask (`translated_main_fair`) ROI is quoted anywhere |

**Mechanism read (unchanged):** Kalshi sports prices are efficient mid-life; the new material is a calibration-selection method paper, a backtest-bug checker, one small-sample HN calibration post, and a refreshed live sharp snapshot. No item gives a leg hit-rate edge.

---

## 2. What is new since 0830 PT (source status)

| Input | Latest state | New since 0830 PT |
|---|---|---|
| `research/alpha_scanner/ALPHA_DIGEST.md` | cycles 37–57 (08:38→20:03 PT) | Yes: 3 kept items (cycle 53: KBO win-prob; cycle 55: removed NFL props site + 2017 MLB primer); cycles 37–52, 54, 56, 57 kept 0 |
| `research/alpha_scanner/candidates/` | 29 stubs, unchanged since 08:05 PT | No new candidate stub since cycle 36 |
| `research/alpha_scanner/HIDDEN_SHARPS_PLAYBOOK.md` | 20:33 PT, 64 cycles (was 42) | No new candidates (still 11, all 2026-12-27); 0 pending follow-ups; 2 done |
| `research/alpha_scanner/hidden_sharp_candidates/` | 12 files (index + 11 cards), unchanged | No |
| `research/sandbox_league/TOOL_SCOUT.md` + `tool_scout_wiring_queue.json` | 20:33 PT, 64 cycles | Queue unchanged (12 items); watchlist refreshed (section 4) |
| `research/discovery/reddit_alpha/catalog.md` | 18:42 PT; 7,979 threads / 589 subs (was 6,812 / 400) | Coverage grew; top-35 discoveries and BUM/SELL section unchanged |
| `research/discovery/2026-12-29_discovery.md` (+ experiments) | 14:26 PT | **New file** (was absent at 08:30): 4 findings + 3 queued experiments |
| `research/discovery/github_scout/2026-12-29.md` | 14:26 PT | **New file** (was absent at 08:30): 20 unseen repos + 3 queued experiments (GH-034/035/036, all graded NO EDGE today) |
| `research/discovery/sharp_traders/live_sharp_consensus.json` | 20:25 PT; 50 wallets, 22 with live sports positions, 817 positions, 1,820 markets, 96 markets ≥2 sharps same side | Yes: refreshed; core-6: 536 markets, 60 same-side ≥2, 72 any-side ≥2 |
| `research/freebuff_runs/MASTER_FINDINGS.md` | 17:17 PT | Yes: FBQ-958/960/962/963/965 and GH-034/035/036 verified summaries (NO EDGE / INCONCLUSIVE) |
| `research/discovery/podcast_alpha/` | last file 2026-12-26 09:48 | No new transcripts |
| Public web (live search) | Attempted 2026-12-29 20:30 PT | **Unavailable** (tool error) |

**Alpha digest kept items in cycles 37–57 (all PENDING AUDIT, none is evidence):**
- **Cycle 53 (1):** r/algobetting `1wzkube` "KBO win-probability modeling — 2025 OOS results and a separate 2026 historical replay" (CIKADA site; both ordered and unordered win probabilities). Out of scope (KBO).
- **Cycle 55 (2):** r/sportsbook `1wqna2n` "[Free tool) Built an NFL prediction + player props site — six-factor model, real bookmaker odds, live scores" — post body is `[removed]`; r/sportsbook `62t2a4` "MLB Betting Primer (2017)" — old educational primer (lineup/weather concepts), no model or results.

---

## 3. Testable hypotheses (new this cycle)

### WR-2030B-01 — Calibration-first vs accuracy-first model selection (OPEN TEST CANDIDATE, method)
- **Source:** `research/discovery/2026-12-29_discovery.md` finding 1; Walsh & Joshi, arXiv 2303.06021 (v4 Feb 2024), https://arxiv.org/abs/2303.06021
- **Claim:** On NBA seasons with published odds, choosing each model by **calibration** (ECE/log-loss of predicted probabilities) instead of accuracy/Brier gave ROI +34.69% vs −35.17% on the held-out season; best case +36.93% vs +5.56%. One test season; published odds; no vig/fee model.
- **Testable hypothesis (leg hit rate):** selecting each season's model by trailing-window calibration (ECE or log-loss on prior seasons) rather than trailing accuracy/Brier yields higher post-fee ROI on held-out **real Kalshi asks** (NBA, NCAAB) with a game-clustered 95% CI for the difference excluding zero. This is discovery experiment `calibration_first_model_selection_real_asks`.
- **Near-miss line:** the paper's ROI spread (+34.69% vs −35.17%) is large enough to be small-sample noise from one season; the decision line is whether the post-fee ROI gap on real asks clears zero at both date- and game-clustered CIs. Any gap inside ~1–2pp is fee-sized (near-miss).
- **Inverse side:** accuracy-first selection is the mirror; if calibration-first does not beat it after fees, the inverse finding is "selection rule does not matter on executable prices" (the current market-efficient prior). A two-sided fade of both rules is not a trade.
- **False-positive risk:** **High.** Single-season, odds-ROI result with no vig/fee model; prior calibration-only fixes (FBQ-004, FBQ-033) did not survive real asks; today's FBQ-965 shows a BH cell was a 4–11-date calibration artifact removed by a sensible prior slope. Do not promote on the paper alone.
- **Verdict: OPEN TEST CANDIDATE (method).** Frozen walk-forward test on real asks only; no stakes, no model change.

### WR-2030B-02 — Base-rate prior-shift recalibration (METHOD)
- **Source:** `research/discovery/2026-12-29_discovery.md` finding 2; arXiv 2611.26716 (already tracked), https://arxiv.org/abs/2611.26716
- **Claim:** Base-rate prior-shift recalibration cut a financial decision model's ECE from 0.10 to 0.015 vs Platt/isotonic. Sports transfer is untested.
- **Testable hypothesis (leg hit rate):** shifting each leg's logit by the log-odds gap between a trailing-window base rate (per sport × stat × side, prior seasons only) and the training base rate reduces OOS ECE and Brier on ≥2 of NBA/NHL/NFL and beats Platt/isotonic on the same window. Queued as `trailing_base_rate_prior_shift_leg_calibration`.
- **Near-miss line:** a calibration gain that does not survive real asks is a near-miss; FBQ-965 (today) showed prior-slope correction removed a recurring calibration cell.
- **Inverse side:** no shift (baseline Platt/isotonic) is the mirror/null. If prior shift helps calibration but not post-fee ROI, the mirror is "use market-anchored probabilities."
- **False-positive risk:** **High** (financial-domain ECE; no sports price test).
- **Verdict: METHOD only.** Queued; no claim.

### WR-2030B-03 — Open-source walk-forward harness `georgedouzas/sports-betting` (TOOLING)
- **Source:** `research/discovery/2026-12-29_discovery.md` finding 3; https://github.com/georgedouzas/sports-betting (MIT, ~886 stars, 2026 commits)
- **Claim:** scikit-learn-style toolbox with DataLoader, ClassifierBettor and `backtest` using `TimeSeriesSplit`; reports yield per bet and ROI by train/test window. Its MCP server has a "place bet" path (do not use or copy).
- **Testable hypothesis (leg hit rate):** none direct — a reference for walk-forward reporting layout only.
- **Near-miss line:** no sports-betting result is claimed.
- **Inverse side:** not applicable.
- **False-positive risk:** **High if treated as alpha** (harness, no edge; MCP bet-placement path must never be wired).
- **Verdict: TOOLING only.**

### WR-2030B-04 — `millibook/polymarket-checks` backtest-bug checker (TOOLING / GUARDRAIL)
- **Source:** `research/discovery/github_scout/2026-12-29.md`; https://github.com/millibook/polymarket-checks (MIT, 11 stars, last push 2026-12-26)
- **Claim:** 0-dep CLI/library that catches wrong historical fees, Chainlink TWAP flips, V1/V2 token inversions, and 1s look-ahead leaks in Polymarket backtests (50 JSON test vectors).
- **Testable hypothesis (leg hit rate):** none direct — a validation aid. Useful as a pattern: pre-registered checks for fee formulas and look-ahead leaks in any Polymarket-derived sports panel. Our guardrails already require the exact ceil Kalshi taker fee and ET-date joins.
- **Near-miss line:** it is a checker, not a dataset or a return claim.
- **Inverse side:** not applicable.
- **False-positive risk:** **High if treated as alpha** (tooling only; Polymarket-specific, not Kalshi).
- **Verdict: TOOLING / GUARDRAIL.** Do not install or wire without owner approval; no new files were added.

### WR-2030B-05 — KBO win-probability model (OUT OF SCOPE / METHOD)
- **Source:** ALPHA_DIGEST cycle 53; https://www.reddit.com/r/algobetting/comments/1wzkube/kbo_winprobability_modeling_2025_oos_results_and/
- **Claim:** Developer of CIKADA (KBO baseball analytics) shares 2025 out-of-sample win-probability results and a 2026 historical replay.
- **Testable hypothesis (leg hit rate):** none in scope — KBO is not one of NBA/NFL/NHL/NCAAB/NCAAF/MLB, and the post shows model probabilities, not prices or ROI vs an executable ask.
- **Near-miss line:** no hit-rate-vs-price number in the snippet; no Kalshi market for KBO in our file.
- **Inverse side:** not applicable.
- **False-positive risk:** **High.** Out-of-scope league; community site promoting its own model; no fee/price comparison.
- **Verdict: OUT OF SCOPE / METHOD reference only.**

### WR-2030B-06 — Refreshed sharp-consensus live observation (WATCH; live only, overlaps ER-15/T18, WR-0830-06)
- **Source:** `research/discovery/sharp_traders/live_sharp_consensus.json` generated 2026-12-29 20:25:59 PT (Polymarket Data API v2, 50 verified wallets, 0 errors, 22 wallets with live sports positions, 817 live sports positions, 1,820 markets, 96 markets ≥2 sharps same side; note on file: "leaderboard-conditioned and survivorship-biased").
- **Core-6 view (536 markets; 309 with consensus; 60 same-side ≥2; 72 any-side ≥2):** game-level same-side ≥2 includes:
  - NBA Rockets −1.5 spread vs Lakers: 7 sharps, avg entry 0.4924, $11,037; Rockets −2.5 4 sharps (0.4906, $9,683); Rockets ML 3 vs 2 opposing (0.5354, $9,170); Rockets −3.5 Lakers 3 vs 2 (0.5716, $6,253).
  - NBA Trail Blazers vs Nets: Trail Blazers ML 5 sharps, avg 0.7598, $64,526; Trail Blazers −9.5 2 sharps (0.5029, $13,130); −8.5 2 (0.5192, $4,140).
  - NBA 76ers vs Kings: Under 229.5 3 sharps (0.4905, $1,697); Under 226.5 3 vs 1 (0.4574, $1,950); Kings ML 3 vs 2 (0.2068, $1,941); Kings +9.5 3 vs 1 (0.5046, $981); Under 227.5 2 vs 2 (0.4793, $8,506); Under 230.5 2 (0.5257, $952); Over 228.5 2 vs 1 (0.4625, $783); Kings +8.5 2 vs 1 (0.4959, $536); 1H Kings +6.5 2 (0.5475, $520).
  - NBA Rockets vs Lakers: Over 225.5 3 vs 1 (0.4897, $1,105); Over 224.5 2 (0.5136, $354); Lakers +25.5 2 (0.9576, $278). Nets +7.5 at Trail Blazers 2 vs 2 (0.4361, $411).
  - Futures same-side ≥3: Spurs 3 (0.2201, $11,416), Thunder 3 (0.1233, $6,285), Jaguars 3 (0.0688, $5,079), Bears 3 (0.0492, $4,392), Seahawks 3 (0.0613, $4,246), Hawks 3 (0.0096, $2,924), Cavaliers 3 (0.0246, $2,865), Bengals 3 (0.0544, $2,692), Knicks 3 (0.0446, $2,081), Hurricanes 3 (0.1040, $1,835), Clippers 3 (0.0031, $1,292).
- **Testable hypothesis (leg hit rate):** pre-tip "poison-leg veto": a Kalshi leg with ≥2 verified Polymarket sharps holding the opposite side hits below its ask; the mirror (≥2 sharps same side) hits above ask. Needs a Polymarket↔Kalshi matcher and a pre-registered threshold; not testable on current derived files.
- **Near-miss line:** the only big same-side game consensus is the 7-sharp Rockets −1.5 (live open positions, not graded); several rows are 3-vs-2 or 2-vs-2 near-ties (Rockets ML, Rockets −3.5, 76ers/Kings Under 227.5, Nets +7.5) — these are the near-miss lines where the opposite side is nearly as crowded. Also Trail Blazers ML has 5 same-side sharps but a high avg entry 0.7598, so the fee'd upside is small.
- **Inverse side:** fade the 2+ sharps (buy the other side at the ask) if the consensus is late/overcrowded; the inverse is the same gap and pays the same exact fee. For contested 3-vs-2 rows the inverse has no clear side.
- **False-positive risk:** **Very high.** Survivorship/leaderboard bias; 224-wallet audit warnings (94 wallets hide $86M unrealized losses; 31/81 of 90%+ win-rate wallets fail open-exposure checks); prior ER-15/T18 and sharp_line_signals negative; no Kalshi ask here.
- **Verdict: LIVE OBSERVATION / WATCH only.** No stakes, no model change.

### WR-2030B-07 — HN "NBA Edge Index" Polymarket calibration (WATCH; low signal)
- **Source:** `research/discovery/2026-12-29_discovery.md` finding 4; HN item 46617567, https://news.ycombinator.com/item?id=46617567
- **Claim:** Polymarket pregame NBA teams priced 80%+ won 82% (n=119); 60–69% won 63%.
- **Testable hypothesis (leg hit rate):** on real Kalshi NBA asks, favorites priced ≥80¢ win below the ask after the exact fee (fade-the-heavy-favorite), and the mirror side wins above the ask. **Do not re-open the closed 90%+ prior-shift family** (FBQ-913/914 NO EDGE); only a new pre-registered band (e.g., 80–90¢) with full F3 coverage and ET dates could be tested.
- **Near-miss line:** n=119 in the top bucket is small (a 82% observed rate at n=119 has ~±7pp 95% interval); "80%+" won 82% is only +2pp over the price before fees, which is inside the Kalshi fee (at 0.80, fee ≈ 0.0112 = 1.12pp) — a near-miss or negative after fees.
- **Inverse side:** if the overconfidence is real, buying the underdog at the real ask is the mirror; it pays the same fee and the same overround.
- **False-positive risk:** **Very high.** Small n, different market (Polymarket, not Kalshi), no fee/spread, self-reported HN post; direction matches existing NCAAB/NBA 90%+ overconfidence but that family is already NO EDGE on executable prices.
- **Verdict: WATCH / low signal.** No formal test opened; do not re-test the closed 90%+ family.

### WR-2030B-08 — "[Free tool) NFL prediction + player props site — six-factor model" (KILL / removed)
- **Source:** ALPHA_DIGEST cycle 55; https://www.reddit.com/r/sportsbook/comments/1wqna2n/free_tool_built_an_nfl_prediction_player_props/
- **Claim:** six-factor NFL prediction + player props site, real bookmaker odds, live scores. Reddit post body is `[removed]`.
- **Testable hypothesis (leg hit rate):** none available — model description, odds source, results and date range are gone with the removed body.
- **Near-miss line:** none.
- **Inverse side:** none.
- **False-positive risk:** **Extreme.** Removed post; no numbers.
- **Verdict: KILL.**

### WR-2030B-09 — "MLB Betting Primer (2017)" (KILL / stale, no alpha)
- **Source:** ALPHA_DIGEST cycle 55; https://www.reddit.com/r/sportsbook/comments/62t2a4/mlb_betting_primer_2017_uduncanbishop24/
- **Claim:** Introductory statistics/players/lineup/weather primer for MLB betting, originally from 2016/2017.
- **Testable hypothesis (leg hit rate):** none — educational post, no model, no prices, no results; concepts (lineup, weather) are already covered by open NFL/MLB weather and lineup gates.
- **Near-miss line:** none.
- **Inverse side:** none.
- **False-positive risk:** **High** if mistaken for current research; 9 years stale, pre-ABS, pre-Kalshi sports.
- **Verdict: KILL / archive reference only.**

### WR-2030B-10 — GitHub scout hobby value-model repos (KILL / no results)
- **Sources:** `research/discovery/github_scout/2026-12-29.md`: `AnzaAbbasi/Sports-Betting-Model` (MIT, 0 stars, NBA ML value bets vs sportsbook odds, calibration/backtest claims in description only); `jkramer24/quant-sports-betting` (no license, 1 star, NBA/NFL models, "tested out-of-sample" in description only); `nawachte/sports-betting` (no license, 6 stars, NFL EDA/O-U, last push 2025-02-27).
- **Testable hypothesis (leg hit rate):** none — repo descriptions only; no published ROI, dates, fees or odds source read.
- **Near-miss line:** none given.
- **Inverse side:** none.
- **False-positive risk:** **Extreme.** Unaudited hobby repos; prior comparable repos all NO EDGE.
- **Verdict: KILL.**

**Out-of-scope items also discarded this cycle:** `KaustubhPatange/polymarket-trade-engine` (BTC 5-min), `OrderBookTrade/GhostGuard` (Polymarket MM ghost fills), `BallesJr/polymarket-weather-edge` (temperature markets), `Lumiwealth/lumibot` (multi-broker trading framework), `weijianzhg/edgeforager` (already graded GH-035 NO EDGE), `second-state/fintool` (multi-exchange CLI), tabular foundation-model repos (tabrun/tabpfn/TabTune/causilo — generic ML, no sports price test).

---

## 4. New tools and sharp-builder intel (PENDING AUDIT / plumbing, not alpha)

### 4.1 Tool Scout (20:33 PT, 64 cycles) — queue unchanged, coverage grew
- **Top-12 wiring queue is unchanged** from 08:04 PT: sportsdataverse-py (9.31), Kalshi sports series feed (8.84, 1,071 core-6 series), sportsipy (8.57), `sarviinageelen/polymarket-sports-analysis` (8.34, MIT 13 stars), basketball_reference_web_scraper (8.23), DraftKings scraper (license unknown, ToS risk), draftkings_api_explorer (7.93), lydiaslab (7.78), NHL_DB (7.76), `rusmoody/polymarket-sports-edge` (7.65), WolfSportsAI (7.60), Nishant-Iyer/NFL-Gambling-Market-Analysis (7.39). Research-only; go to owner for approval.
- **Watchlist additions (unverified, no results):** `DevanshDaxini/Sports-EV-Bot` (multi-sport prop engine, XGBoost, FanDuel odds + PrizePicks lines, NBA 17 models / tennis 7); `scottdmorris/edgefinder` (Streamlit MLB/soccer/UFC vs FanDuel, Elo/Poisson, Kelly, CLV tracking); `pstaerk/MC_Sports_Simulation` (Markov-chain Monte Carlo sports sim); `pyvinecopulib` (copula simulation library, free); `Kalshi public trade API (NBA markets)` and `Polymarket Gamma API (sports events)` free feeds. All PENDING AUDIT.
- **Tracked tools by source:** github=103, gnews=14, hf_datasets=14, pypi=12, baseline_probe=7, hf_models=6, kalshi_series=1, polymarket_gamma=1.
- **Crawler health:** arxiv 429 rate-limit, github/gnews/hf/pypi mostly 200 with some JSON errors, reddit_direct 403, x_mirror HTTP 0, Kalshi/Polymarket leaderboard 404/410, pullpush 85 ok / 92 fail. No API keys.

### 4.2 Hidden sharps with small followings (11 candidates, unchanged; all PENDING AUDIT)
64 crawl cycles (was 42); 0 pending follow-ups; 2 done. Same 11 candidates, all dated 2026-12-27. Top by substance: Nishant-Iyer (NFL Elo+rest/travel/weather, 5,460-game walk-forward; 6.32), JonJonz7 ("no edge"; 6.00), hrishikeshkochale ("does not beat the closing line"; 6.00), JacobiusMakes (5.77), u/LiveLife2027 (5.76), u/Aggressive-Builder21 (5.35), MirageGiri/SportsProps (5.32), u/Antique_Skirt6824 (5.28), u/Obvious_Reflection99 (admits leakage; 5.21), lucasolsen23 (4.77), u/mangoman40114 (4.70). No new candidate.

### 4.3 Reddit catalog refresh (18:42 PT; 7,979 threads, 589 subreddits)
- Thread count grew from 6,812 to 7,979; subreddits from 400 to 589. Top-35 discovery table and BUM/SELL section unchanged from the 2030 baseline.
- Harvest note: pullpush rate-limited (5 of 9 calls); 174 new pullpush + 993 new Firecrawl posts added. Coverage growth is not new alpha.
- BUM thread notes (2026 ABS opening-call r 0.608 pre-All-Star → 0.393 after; SELL YoY 0.550; BUM Raw YoY 0.726; pitcher called-strike deception repeatable r 0.65) are already covered by WR-2030-10 (2027 data gate).

### 4.4 Sharp-trader live consensus (20:25 PT; live/post-cutoff observation only)
- Monitor state: 50 verified wallets, 0 errors, 22 wallets with live sports positions (was 20), **817 live sports positions** (was 885), 1,820 markets (was 1,890), **96 markets with ≥2 sharps same side** (was 110); core-6: 536 markets, 309 with consensus, 60 same-side ≥2 (was 44), 72 any-side ≥2 (was 52). Note on file: "leaderboard-conditioned and survivorship-biased."
- Details in WR-2030B-06. **False-positive warning unchanged:** r/Polymarket 224-wallet audit found 94 wallets hide $86M unrealized losses; 31/81 of 90%+ win-rate wallets fail open-exposure checks. Copy-trading leaderboard wallets is a documented trap.

### 4.5 Discovery scout 2026-12-29 (14:26 PT)
- New file with 4 findings (WR-2030B-01/02/03/07) and 3 queued experiments: `calibration_first_model_selection_real_asks`, `trailing_base_rate_prior_shift_leg_calibration`, `event_grouping_favorite_longshot_sign_check` (event-grouped vs contract-level favorite-longshot sign check on Kalshi sports legs). Note: the third experiment addresses a known reference-class issue (per-contract vs parent-event weighting can flip sign: +4.1¢ grouped vs −6.3¢ per contract).
- Adversarial note from Maya (in file): do not promote calibration-first on the Walsh-Joshi single-season result; prior calibration-only fixes did not survive real asks.
- GitHub scout queued GH-034 (world-intel-mcp), GH-035 (edgeforager), GH-036 (sportsdata-mcp); all three graded **NO EDGE** today.

---

## 5. Public web research found this cycle (sports only; source links)

Public web search was **unavailable** this cycle (tool returned a temporary-unavailable error). No new public pages were fetched and no new external sports research was added. The new source links this cycle (arXiv 2303.06021, arXiv 2611.26716, github.com/georgedouzas/sports-betting, HN 46617567, github.com/millibook/polymarket-checks, reddit 1wzkube / 1wqna2n / 62t2a4) came from on-disk crawler and discovery outputs. The prior public-web citation baseline remains in `00_LLMR-web_research-20261228-2030.md` (arXiv 2607.14430, ScienceDirect S2214635026001218, arXiv 2606.07811, Ampel & Buckman HICSS 2027, open-familyoffice CLV-NFL, therundown.io, betbetter.world, Frontiers NFL bye, fourthandvalue, anarcap longshots, GitHub kalshi-calibration-study, NBER/SSRN maker adverse selection, delphimarkets, researchtesseract, ingame.com).

---

## 6. Near-miss line and inverse/mirror registry (new items this cycle)

A line that barely hit means the opposite side would have easily hit; because asks sum above 1 and both sides pay fees, the complement is usually fee-heavy. Each mirror is listed explicitly.

| Primary line / cell | Primary evidence | Near-miss size | Inverse side (mirror) | Mirror read | Verdict |
|---|---|---|---|---|---|
| Calibration-first model selection (WR-2030B-01) | single test season, odds ROI +34.69% vs −35.17%, no fee model | gap must clear date and game CI after exact Kalshi fee; <1–2pp is fee-sized | accuracy-first selection | if no gap after fees, selection rule is the null | **OPEN TEST CANDIDATE** |
| Base-rate prior-shift recalibration (WR-2030B-02) | financial-domain ECE 0.10→0.015; no sports price test | calibration gain lost after real asks is a near-miss | baseline Platt/isotonic | null/no shift | **METHOD** |
| Walk-forward harness (WR-2030B-03) | MIT toolbox; no return claim | none | n/a | n/a | **TOOLING** |
| Polymarket backtest bug-checker (WR-2030B-04) | MIT checker, 50 test vectors | none | n/a | n/a | **TOOLING / GUARDRAIL** |
| KBO win-prob model (WR-2030B-05) | OOS log-loss/replay; no price/ROI | no executable-price comparison | n/a | out of scope | **OUT OF SCOPE** |
| Sharp consensus: Rockets −1.5 7 sharps avg 0.4924 ($11,037); Trail Blazers ML 5 sharps avg 0.7598 ($64,526); 3-vs-2 near-ties on Rockets ML, Rockets −3.5, 76ers/Kings U227.5, Nets +7.5 (WR-2030B-06) | live open positions, not graded | 3-vs-2 / 2-vs-2 rows are near-ties; Blazers 0.7598 has thin fee'd upside | fade the sharps (opposite side at ask) | no Kalshi ask, survivorship-biased | **LIVE ONLY** |
| NBA Edge Index: 80%+ favorites won 82% (n=119); 60–69% won 63% (WR-2030B-07) | Polymarket, small n, no fee | +2pp over price is inside the ~1.1pp fee at 0.80 | buy the underdog at the real ask | same fee; 90%+ family already NO EDGE | **WATCH / low signal** |
| Removed NFL props site (WR-2030B-08) | post body `[removed]` | none | none | no data | **KILL** |
| 2017 MLB primer (WR-2030B-09) | educational post, 9 years old | none | none | no model | **KILL** |
| Hobby NBA/NFL value-model repos (WR-2030B-10) | descriptions only, no results | none | none | no evidence | **KILL** |

**"Barely hit" warning:** the only quantitative-looking numbers this cycle are the Walsh-Joshi single-season ROI spread (no fee model, one season), the HN 82% top-bucket win rate (n=119, +2pp inside fee), and live 7-sharp / 5-sharp open positions (not graded). None of the complements is a free win: the opposite side sits at the mirror ask and pays the same exact fee, and maker complements pay fill adverse selection.

---

## 7. False-positive flags (do not trust these)

1. **"Calibration-first gives +34.69% ROI"** — one test season, published odds, no vig/fee model; prior calibration-only fixes failed on real asks; today's FBQ-965 showed a BH cell removed by a prior slope. **OPEN TEST CANDIDATE only; do not promote.**
2. **"Base-rate prior-shift cuts ECE to 0.015"** — financial-domain result; sports transfer untested; no price test. **METHOD only.**
3. **"[Free tool) NFL prediction + player props site — six-factor model"** — Reddit body `[removed]`; no numbers. **KILL.**
4. **"MLB Betting Primer (2017)"** — 9-year-old educational post; no model or prices. **KILL.**
5. **KBO win-prob model (CIKADA)** — out-of-scope league, community site, no executable-price test. **OUT OF SCOPE.**
6. **Hobby value-model repos (AnzaAbbasi, jkramer24, nawachte)** — descriptions only; no published record, fees or dates. **KILL.**
7. **Polymarket sharp consensus (20:25 PT)** — leaderboard-conditioned, survivorship-biased; 3-vs-2 near-ties; prior ER-15/T18 and sharp_line_signals negative. **LIVE OBSERVATION only.**
8. **HN "NBA Edge Index" (80%+ won 82%, n=119)** — small n, different market, no fees, +2pp inside the fee; 90%+ prior-shift family already NO EDGE (FBQ-913/914). **WATCH / low signal; do not re-open closed family.**
9. **Out-of-scope / generic items discarded:** Polymarket crypto/weather bots, order-book/MM ghost-fill tools, trading frameworks (lumibot), tabular foundation-model repos, sports MCP tools already graded NO EDGE (sportsdata-mcp GH-036, world-intel-mcp GH-034, edgeforager GH-035).
10. **Catalog and tool-scout growth is coverage, not new alpha** — 7,979 threads vs 6,812; 64 cycles vs 42; top-35 discoveries and wiring queue unchanged.
11. **Hidden-sharp self-reports** — several top candidates state "no edge" or admit leakage; u/mangoman40114's 88% bootstrap confidence with 42.8% straight up is a selection/CLV claim, not a priced leg hit rate. No new candidate in 22 more crawl cycles.
12. **Reference-class caution (from prior cycle):** per-contract vs parent-event weighting can flip sign — report ROI game-clustered, never flat per-leg only; the discovery scout has queued `event_grouping_favorite_longshot_sign_check` for this.

---

## 8. Multiple-testing / next-step notes (research only)

- **No new formal tests were run; no new BH family is opened here.** No item this cycle is a nominatable screen. Open test candidates are WR-2030B-01 (calibration-first selection) and WR-2030B-02 (prior-shift recalibration) via the discovery experiments; the only prior open web-research screen is WR-2030-02 (cross-game parlay leg-count markup).
- **Do not re-test existing NO EDGE families:** TTE pregame buckets (DISC-011, FBQ-910), early listing (FBQ-902), referee crews (FBQ-761, FBQ-085/298, GH-032), NHL B2B (FBQ-916/918), sharp consensus/line signals (ER-15, FBQ sharp_line_signals), BUM proxy (FBQ-822), 90%+ prior shift (FBQ-913/914), maker inside wide first-hour spreads (FBQ-939), marginal-leg winner's curse (FBQ-AC1228-7), plus today's FBQ-958/960/962/965 and GH-034/035/036.
- **Data gates to close before WATCH items can be tested:** in-game real Kalshi quote capture ≥15 ET dates (WR-2030-01/11, WR-0830-02); hockey crew penalty/assignment data (WR-2030-09); pitch-level Statcast geometry + original ABS calls + catcher framing for 2027 (WR-2030-10, WR-0830-03); MLB real-vig consensus + Kalshi asks for 2027 (WR-0830-05); NFL closing consensus/no-vig CLV for props (WR-2030-13); NFL weather data (WR-2030-14); Polymarket↔Kalshi matcher for WR-2030B-06; vendor license/cost review before any WR-0830-01 use.
- **Compliance with the validation guardrails:** no synthetic-ask (`translated_main_fair`) ROI is quoted anywhere; no maker-ROI/EDGE claim is made (any future maker claim must run `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`); ET slate-date joins required in any future test (never `[:10]` on UTC); Dec 27–29 inputs are labeled live context only and were not used as evaluation data; the full F3 coverage gate (15+ ET dates, 23k+ legs) applies to any future test.
- **Podcast/video:** no new sports-betting podcast or video transcript landed since 08:30 PT; no video learner update. The Dec 26 podcast-alpha batches are already NO EDGE.
- **Web research:** public search was unavailable this cycle; retry on the next routine run.

---

## 9. Compliance statement

- No SQLite database, `-wal`/`-shm` file, `data/master.db`, `data/pm.db`, `data/snapshots.db`, or port 8787 was opened or queried.
- Only derived files on disk were read (markdown, JSON, JSONL, logs); no credential or environment value was read. Public web search was attempted and failed (no pages fetched).
- No live model, recorder, placer, tracker, process, script, port, or production code was touched; nothing was restarted or killed.
- No bet, order, RFQ, or Dabble slip was created, accepted, or modified; no trading API was called; no external message was sent.
- No git commit, push, or tracked-report overwrite was made. Target `research/ops/llm_routine_dispatcher/reports/00_LLMR-web_research-20261229-2030.md` was checked with `git ls-files --error-unmatch` (not tracked) and was not present before writing. No other new files were created.
- No heavy compute or intermediate prediction dumps were produced locally; only lightweight JSON/JSONL parsing was run.
- Evidence used for evaluation claims is dated on or before 2026-12-26. Dec 28–29 crawler/monitor items are live context only. All items remain PENDING AUDIT / UNVERIFIED; nothing goes live without Blaine's explicit yes.

## Appendix A — Inputs read

- `research/ops/llm_routine_dispatcher/reports/00_LLMR-web_research-20261229-0830.md` (baseline)
- `research/alpha_scanner/ALPHA_DIGEST.md` (cycles 37–57, 20:03 PT)
- `research/alpha_scanner/HIDDEN_SHARPS_PLAYBOOK.md` (20:33 PT, 64 cycles, 11 candidates)
- `research/alpha_scanner/hidden_sharp_candidates/` (index + 11 cards, unchanged)
- `research/alpha_scanner/candidates/index.jsonl` (29 stubs, unchanged since 08:05 PT)
- `research/sandbox_league/TOOL_SCOUT.md` (20:33 PT, 64 cycles) and `tool_scout_wiring_queue.json` (12 items)
- `research/discovery/reddit_alpha/catalog.md` (18:42 PT, 7,979 threads / 589 subs) and `harvest.log`
- `research/discovery/sharp_traders/live_sharp_consensus.json` (20:25 PT) and `corpus/sharp_monitor_status.json`
- `research/discovery/2026-12-29_discovery.md` and `2026-12-29_experiments.json`
- `research/discovery/github_scout/2026-12-29.md`
- `research/discovery/podcast_alpha/` (listing only; no new files)
- `research/freebuff_runs/MASTER_FINDINGS.md` (verified summaries FBQ-958/960/962/963/965, GH-034/035/036)
- Attempted public web search (returned temporary-unavailable error)
