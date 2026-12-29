# Product brief — Blaine's betting philosophy (distilled from his 2026-10-21 handoff)

Source: ChatGPT synthesis of Blaine's prior chats (not verbatim). Philosophy = product brief; evidence = measure of progress.

## Core
- Understand how results happen -> find edges the market misses -> build better bets -> record -> learn from outcomes.
- Sequence: opportunity -> outcome distribution -> compare to exact available bet -> assemble ticket -> record decision -> grade/learn.
- All markets where evidence supports: ML, spreads, totals, player props, ALTERNATE lines, game periods (1H/2H/quarters/periods/F5).

## Edge search (participation -> role/playing time -> opportunity -> efficiency)
- NFL: snaps, routes, targets, carries; scheme/coverage, OL/DL, play-calling, game script.
- NBA: minutes, usage, rotations, injuries/replacements, pace, fatigue.
- NHL: ice time, line assignment, PP role, shot opportunity, goalie state (see NHL_Research_Model_Design.docx guideline).
- MLB (next season): pitchers, lineups, PAs, bullpen, F5 vs full game.
- Separate opportunity change vs efficiency change vs luck; near-misses only as clues backed by opportunity data.
- Specific matchups over broad opponent rankings; detect change now (roles, returns, coaching, lines); rest/travel/tz/weather/venue/pace/game state; incentives/psychology as testable hypotheses.
- Every plausible idea -> test; successful test -> production. Keep negative results.

## Evaluating a bet
- TWO rankings: most likely to hit vs best value at offered price; show overlap.
- Per candidate: market, line, book/platform, quote time, model estimate, probability, price, EV, reasons for/against, what could make it fail; show when inputs don't support a probability.
- No-vig market benchmark; EV at the actual offered payout.
- Outside models (David Sasser, Sam the Model Man): store original forecasts, show agreement/disagreement and biggest gaps vs lines, track each source's accuracy over time; shared inputs != independent confirmation. Margin forecasts need a distribution before cover probability.
  - Forward public-board collection claims each scheduled run atomically, throttles requests, retains raw HTML plus hash/capture metadata under `data/raw/outside_models/`, and freezes changed spread selections/lines without rewriting first-seen timestamps. Only allowlisted public Sam NBA/NFL and Sasser NFL boards are fetched; private props and redirects outside that allowlist are refused.
  - `/outside` shows collector attempts/success/errors/backoff, historical evidence, and latest overlapping pregame outside/our frozen spread selections with capture times, home-normalized line gaps and opposing-side labels. Missing overlap stays unavailable; selected-line gaps are not independent margin forecasts. Historical evidence remains **NO-GO** under `research/outside_models/PREREG.md`; forward capture alone supplies neither executable prices nor a validated edge.
- Track open/current/close and line moves; test whether moves add info.
- Research stats sites, official reports, analysts, papers, X cheat sheets; trace claims to source, keep misses.
- Compare genuinely equivalent bets (period, OT, push, void, settlement rules).

## Tickets
- Large parlays (10/12/16 legs) are a real goal, plus smaller combos and singles.
- Compare alternate lines vs main line by effect on the whole ticket.
- Ticket analysis: shared dependencies (game script, pace, injuries, minutes, competing opportunities), weakest legs, biggest shared risks, replacement candidates, what must happen to win, plausible failure scenario; cross-ticket repeated exposure.
- Joint modeling where validated; otherwise show assumptions/sensitivity, not false precision. Use platform's actual payout rules.


### Joint dependence and paper exposure
- Displayed paper builds now include player, game and assumed script factor concentration: leg occurrences, affected tickets, stake counted once per ticket/factor, and share of displayed stake. Rows overlap and must not be added. Same-game warnings default to more than three leg occurrences across builds and show the maximum within one ticket; the renderer accepts a different threshold.
- Exact repeated legs remain visible. Missing event IDs do not establish game overlap; game and player keys are sport-scoped. The table covers displayed builds, not the entire saved paper ledger.
- Joint baseline is independence. Same-game Gaussian scenarios include illustrative latent rho 0.20/0.50 alongside existing 0.10/0.25; the displayed scenario range is UNVALIDATED, not a confidence interval or calibrated joint probability. Existing research correlation artifacts do not establish validation for these exact ticket legs and are not promoted into this display. Validated ticket-level dependence remains deferred.

### PAPER bankroll experiments

- Bankroll experiments: `/bankroll` provides offline PAPER banking, partial and full reinvestment comparisons. Hypothetical $100 default; active-fund fraction stakes; separate banked profit; ending wealth and max drawdown p5/p50/p95, active-floor ruin and conditional median tickets to target. Settled tagged priced picks replay in saved order with missing outcomes excluded; independent synthetic Bernoulli paths use saved single-pick probabilities or an explicitly labeled demo. No historical wins or personal bankroll assumed. Pure engine also accepts supplied ticket stakes and decimal/American prices. Synthetic dependence and probabilities are unvalidated.

## Learning
- Continuous autonomous research; ML (he asked for XGBoost before) always vs simple baselines, judged on later predictions.
- Frozen, versioned forecasts with inputs (immutable).
- Metrics: error, calibration, by sport/market, CLV, returns at actually available prices; separate forecast/selection/ticket/placed-bet quality; broad vs concentrated gains.
- Be explicit: what runs, what uses real data, what's evaluated, what's uncertain. Tests/UI/data != demonstrated edge.
- Research ahead (NFL slate built Saturday with latest injuries), refresh near event. Spend on data purposefully; label historical reconstruction vs genuine pre-event vs synthetic.

## UX
- Clear rankings, compact tables, explanations; filter by sport/market/ticket style; strongest first with probability, price, reasons, uncertainty, alternatives.
- Build on existing work; minimal setup/prompting; no process-doc churn.


### Home

Home quick links open High-confidence paper scan (`/hc`), PAPER Bankroll (`/bankroll`), Alt50 and Status. The dashboard reads stored SQL/JSON and caches its body for 60 seconds; it does not invoke candidates or refresh quotes. Home and Paper/CLV show the separate early-season spreads JSON ledger: exported first pregame entry counts, forward grades, latest observation capture times and quote basis. Repeated observations are not bets; scheduled quotes and ESPN closing proxies do not establish verified CLV or GO eligibility. Calibration retains saved 89% reliability cohorts and unders sport/market tables with explicit insufficient-data states.

## Implemented vs deferred (daily use)

Implemented daily surfaces: Home cockpit and freeze health; Picks and ticket forecasts with Opening→Current→Closing drawer history; frozen Top50/Alt50 boards with history_n metadata on new freezes; Games live (PBP/on-floor/fouls/pace/rule chips); gated Unders; Calibration; Paper/CLV; Outside-models disagreement (saved JSON, NO-GO); Status; model evidence and manual capper tracking. Desktop navigation and mobile More expose the evidence pages. The operator daily loop covers startup, bounded refresh, rebuild, grading and read-only review. Empty boards preserve missing-input and eligibility failures rather than inventing selections.

“Product-complete” here means these daily analytics and review surfaces are usable, with explicit provenance and missing-data states. It does not mean demonstrated profitability, reliable source coverage, or permission to place orders. Forecasts remain paper evidence; prospective calibration, executable prices and sufficient later outcomes still govern any edge claim.

Wave 2/3 status: **Implemented (paper)** — `/bankroll` experiments and `/hc` high-confidence combo scanner. **Partial** — period quote scaffolding (no period probabilities); outside-model collection/disagreement and source scoring (coverage, provenance and comparable distributions remain incomplete); joint dependence and displayed-build factor exposure (**UNVALIDATED** scenarios, not calibrated joint probabilities or complete ledger exposure). **Deferred** — MLB next-season modeling/feeds; comprehensive period ingestion, settlement checks and calibrated models; validated ticket-level dependence and complete saved-ledger exposure. These remain blocked on suitable source coverage, exact settlement metadata and later prospective outcomes as applicable. Existing MLB grading support is not next-season modeling completion.

The HC scanner applies frozen-input paper eligibility rules and reports empty states when legs fail; it does not establish executable combo pricing or calibrated joint hit chance. See the [philosophy completeness checklist](../research/loop_runs/product_complete_wave3_2026-10-28/PRODUCT_COMPLETE_CHECKLIST.md) for item-level evidence and remaining gates.

### Period markets — quote scaffolding (2026-10-28)

Implemented offline metadata in `period_markets.py`: NFL/NBA `1H`, `2H`, `Q1`–`Q4`; NHL `P1`–`P3`; MLB `F5`. Exact market-name mappings cover `h2h`, `h2h_3_way`, spreads, totals and alternate spreads/totals with period suffixes, plus canonical period-first names such as `1H_TOTAL`. Three-way and alternate markets retain separate identities. Unknown names and sport/period mismatches remain unsupported.

Games → game detail shows every configured period as `QUOTE PRESENT` or `UNSUPPORTED`; MLB F5 always displays `DEFERRED` for next season. Availability reads only stored quotes for that event, with no new requests or Odds API spend. Quote presence means a stored observation with a price, not a fresh executable offer or validated settlement match. Missing prices do not establish availability.

All period model probabilities remain unavailable. No full-game forecast is scaled into a period forecast. The optional `tag_period_quote` helper copies quote metadata for future freeze consumers without generating forecasts, EV, candidates or list rows; existing freeze/list publication paths are unchanged. Comprehensive period feed ingestion, settlement validation, freshness gates, calibrated period models and prospective evaluation remain deferred. This scaffolding does not establish an edge.
