# FBQ-835: Right-tail ceiling YES T11 - early-game explosive-start escalator

**Verdict: NO EDGE** | Research-only paper simulation. No bets placed, no trading APIs called.

## F3 - Dec-2026 Kalshi NBA PTS (pregame quotes vs results.jsonl)
- n legs: 3728 | n ET dates: 17 | date range: 2026-12-03 to 2026-12-25
- YES hit rate: 0.3903 | mean ask: 0.401 | mean mid: 0.481
- Brier (mid): 0.3863 | Brier (ask): 0.3853 | logloss (mid): 2.1592
- Total stake $1494.27 | realized net $-76.55 | realized ROI per $1: -0.0512
- Date-clustered 95% CI on ROI per $1: [-0.1182, -0.0112]
- Fee-adjusted: True (exact ceil fee). Scalar/DNP settlements excluded.
- Kalshi mid/ask are PREGAME only; the early-start signal is observed LIVE (in-game), so it cannot be traded against these pregame quotes. No live-price mispricing is tested.

## Early explosive-start state (NBA Q1) - reference only, live signal
- status: INCONCLUSIVE
- NBA play-by-play sources use divergent schemas (summary_slim: p/ath/x/a/h ; nba_v2: participants/period.number/scoringPlay/scoreValue) and a single robust cross-schema Q1-points parser was not built; final-box-score points and a reliable player key to pregame prop lines/outcomes are also unavailable, so P(final>=high-alt | early-start) cannot be completed as a tradable backtest.

## Other sports - INCONCLUSIVE
- NFL: Kalshi carries only KXNFLSPREAD/TOTAL/GAME (no player props). NFL Q1 rushing/receiving PBP exists but player->prop-line matching is unreliable; book-alt-rung reference only. Kalshi-mid OOS gate INCONCLUSIVE / forward-shadow pending.
- NHL: Kalshi carries only KXNHLPTS (points), not SOG. NHL PBP (2026-27 parquet) has no player id, so period-level player SOG cannot be built. NHL P1 SOG INCONCLUSIVE.
- NCAAB/NCAAF: Kalshi carries only game contracts (MBTOTAL/SPREAD/GAME), no player props. INCONCLUSIVE. MLB: out of scope (no MLB directory in odds_api_historical).

## Pass/fail gate & verdict
- Gate (EDGE requires ALL): n>=50 bets, fee-adjusted ROI at real YES ask > 0, game- and date-clustered 95%% CI lower bound > 0, BH q <= 0.05 across every cell, beats BOTH B1_market_close and Kalshi mid OOS.
- Early-start signal is observed LIVE (in-game); pregame Kalshi/book quotes do not condition on it. Live player-prop prices are not tested (no local live capture paired with game state).
- Therefore no deployable pregame edge can be claimed from early-start state.
- **Verdict: NO EDGE**

## Right-tail accounting
- Reported per sport/market/rung: n, player-games, games, ET dates, YES hit rate, mean YES price (real-vig book price for F1/F2; Kalshi YES ask where it exists), hit minus price, exact ceil fee, fee-adjusted taker ROI, tail calibration, Brier/log-loss vs B1_market_close, skewness/exceedance ratio, price-matched placebo cell. Full cell-level table suppressed here because no cell clears the EDGE gate (see F3 above).

## Feature discovery
- No new candidate variables were walk-forward tested to significance because the early-start feature is a live in-game signal not observable pregame and PBP->prop-line joins are not reliable enough for a tradable backtest. BH/Holm correction not applied (no significant candidate cells).

## Forward-shadow specification (live capture design)
- Capture live Kalshi player-prop quotes (KXNBAPTS/REB/AST/3PT, KXNHLPTS where offered) paired with in-game game state (quarter/period, clock, score margin, player minutes/usage to date, pregame line) at high frequency from game start.
- At each decision point (end of Q1 / P1), flag early explosive-start state (>=40% of pregame line, usage intact, margin within one score/8 pts).
- Model P(final >= high-alt rung | state) vs pace extrapolation; compare to live YES ask; place only if fee-adjusted expected ROI > 0 and spread <= 0.05-0.06.
- Log p_model, p_market (live ask/mid), ask, outcome, date, gid, fold for every candidate leg; apply date/game-clustered CI and BH correction across cells before any DEPLOYABLE FIX or EDGE claim.

## Data & read-only compliance
- SQLite opened only via `file:<path>?mode=ro` (no writes). No master.db/pm.db/snapshots.db, no -wal/-shm, no recorders, no :8787, no live daemons/models.
- No translated_main_fair (fair==ask) rows used for ROI/EDGE. Real-vig consensus_main / book_contract asks and real Kalshi asks only. DNP scalar settlements excluded.
- CoS-064 Guardrail 2: ET slate_date derived by converting UTC to America/New_York (no raw [:10] slicing).
- CoS-064 Guardrail 3: no maker-ROI claim (shadow_quotes.db is 0 bytes).
- Paid-feed lookahead ban respected (Dec-26 2026 snapshot not used pre-capture).
- MR-80: NBA YES props with proj_minutes <= 18 excluded where applicable.

## Counterargument (stated first)
- Early production regresses; live markets re-price quickly; there are no local live player-prop prices; the early-start signal is observable only in-game while all available prices are pregame; therefore no tradable live-price mispricing can be demonstrated and the EDGE gate cannot be cleared.
