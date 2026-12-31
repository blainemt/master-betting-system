# Hidden Sharps Playbook - Zero-Grok Continuous Discovery

- **Generated:** 2026-12-31 00:03 PST | **Crawl cycles:** 114
- **Crawler:** `research/alpha_scanner/hidden_sharp_crawler.py` (stdlib only, zero Grok/LLM, read-only)
- **Status:** READ-ONLY RESEARCH - every candidate and method here is **PENDING AUDIT / UNVERIFIED**. Nothing here is EDGE.
- **Scope:** core 6 sports only (NBA, NFL, NHL, NCAAB, NCAAF, MLB). Zero non-sports. Anti-tout filter rejects promos, paid-pick sellers, VIP/Discord/Telegram, DFS pick'em promos, mainstream clout and generic picks.
- **Clout rule:** public feeds do not expose follower counts. We score **substance over clout** and label a clout proxy (GitHub stars, Reddit upvotes, or indie-platform unknown). No follower number is invented.

## How to read the hidden-sharp score
`score = 10 x (0.30 evidence_math + 0.25 verification_code + 0.25 micro_mechanics + 0.20 market_exploit) + hidden_bonus - penalties`
- evidence_math: CLV, calibration/Brier/log-loss, implied probability, copula/joint distribution, EV/Kelly, simulation.
- verification_code: open code/repo/notebook, backtest/walk-forward/OOS, tracked record/ledger/timestamped proof.
- micro_mechanics: microstructure/no-vig/order-book/limits + injury/lineup/goalie/bullpen/umpire/foul-trouble mechanics.
- market_exploit: alt-line ladders, 1Q/1H/period markets, positive-correlation SGP, early/closing timing, cash-out/live.
- hidden_bonus rewards quiet indie/low-star sources; main clout outlets and tout patterns are rejected or penalised.

## Top discovered hidden-sharp candidates (ranked by substance)

| # | Score | Platform | Candidate | Sport niche | Inferred method tags | Clout proxy | Posts |
|---:|---:|---|---|---|---|---|---:|
| 1 | 6.32 | github | [Nishant-Iyer](https://github.com/Nishant-Iyer/NFL-Gambling-Market-Analysis) | NFL | verification_quant | low | 1 |
| 2 | 6.00 | github | [JonJonz7](https://github.com/JonJonz7/sports-betting-analytics) | NFL | clv_timing, verification_quant | low | 1 |
| 3 | 6.00 | github | [hrishikeshkochale](https://github.com/hrishikeshkochale/Dynamic-MLB-Betting-Model-Probabilistic-Sports-Forecasting-using-Market-Machine-Learning-Features) | MLB | clv_timing, verification_quant | low | 1 |
| 4 | 5.77 | github | [JacobiusMakes](https://github.com/JacobiusMakes/betting-model-starter) | NBA | clv_timing, market_microstructure, positive_correlation | low | 1 |
| 5 | 5.76 | reddit | [u/LiveLife2027](https://www.reddit.com/r/algobetting/comments/1vinei0/update_a_few_weeks_ago_i_posted_this_mlb_first5/) | MLB | clv_timing | low | 1 |
| 6 | 5.35 | reddit | [u/Aggressive-Builder21](https://www.reddit.com/r/algobetting/comments/1topaf8/update_on_the_model_ive_been_building_6_years_of/) | MLB | clv_timing, market_microstructure, positive_correlation | low | 1 |
| 7 | 5.32 | github | [MirageGiri](https://github.com/MirageGiri/SportsProps) | NFL | alt_lines_periods, verification_quant | low | 1 |
| 8 | 5.28 | reddit | [u/Antique_Skirt6824](https://www.reddit.com/r/algobetting/comments/1we9mcf/built_a_walkforward_nfl_elo_model_and_backtested/) | NFL | verification_quant | low | 1 |
| 9 | 5.21 | reddit | [u/Obvious_Reflection99](https://www.reddit.com/r/algobetting/comments/1u8opiu/been_grinding_on_this_mlb_ensemble_model_hgb_rf/) | MLB | mechanics_injury_goalie, verification_quant | low | 1 |
| 10 | 4.92 | github | [arobinson2047](https://github.com/arobinson2047/sports-betting-pipeline) | NBA | clv_timing, mechanics_injury_goalie | low | 1 |
| 11 | 4.77 | github | [lucasolsen23](https://github.com/lucasolsen23/nfl-edge) | NFL | clv_timing, market_microstructure, verification_quant | low | 1 |
| 12 | 4.70 | reddit | [u/mangoman40114](https://www.reddit.com/r/algobetting/comments/1tc9mhs/bootstrap_on_my_first_421_picks_88_confidence_of/) | NBA, MLB | mechanics_injury_goalie, verification_quant | low | 1 |

## Candidate cards (reverse-engineered methods - all UNVERIFIED)

### 1. Nishant-Iyer (github) - hidden_sharp 6.32
- **Sport niche:** NFL
- **Timing window:** unknown
- **Market / alt-line vs 1Q-1H:** unknown
- **Positive-correlation use:** no correlation angle in snippet
- **Cash-out habit:** no cash-out habit stated in snippet
- **Clout proxy:** low - GitHub stars 1 (quiet builder)
- **Inferred method (UNVERIFIED):** publishes calibration/backtest/tracked-record evidence
- **Backtest hypothesis:** `CAND-HS-20261227-nishant-iyer-verification-quant` (hidden_sharp_candidates/CAND-HS-20261227-nishant-iyer-verification-quant.md)
- **Evidence (public posts):**
  - [Nishant-Iyer/NFL-Gambling-Market-Analysis](https://github.com/Nishant-Iyer/NFL-Gambling-Market-Analysis) - github.com 2026-11-25 05:58 PST
    > Can a model beat NFL Over/Under lines? Elo, rest, travel and weather features, walk-forward backtesting over 5,460 games, and Kelly betting simulation with an in-browser demo. | topics: data-science, machine-learning, python, random-forest, sports-analytics, x

### 2. JonJonz7 (github) - hidden_sharp 6.00
- **Sport niche:** NFL
- **Timing window:** early/pre-lock or closing-line timing (line movement / CLV focus)
- **Market / alt-line vs 1Q-1H:** unknown
- **Positive-correlation use:** no correlation angle in snippet
- **Cash-out habit:** no cash-out habit stated in snippet
- **Clout proxy:** low - GitHub stars 0 (quiet builder)
- **Inferred method (UNVERIFIED):** tracks CLV / closing-line timing; publishes calibration/backtest/tracked-record evidence
- **Backtest hypothesis:** `CAND-HS-20261227-jonjonz7-clv-timing` (hidden_sharp_candidates/CAND-HS-20261227-jonjonz7-clv-timing.md)
- **Evidence (public posts):**
  - [JonJonz7/sports-betting-analytics](https://github.com/JonJonz7/sports-betting-analytics) - github.com 2026-11-05 19:32 PST
    > NFL win-probability model vs the betting market: Parquet + DuckDB warehouse, Elo + walk-forward model, backtest with bootstrap CIs. Result: no edge. | README: # EdgeIQ: an NFL model vs the betting market A self-directed data engineering and analytics project. 

### 3. hrishikeshkochale (github) - hidden_sharp 6.00
- **Sport niche:** MLB
- **Timing window:** early/pre-lock or closing-line timing (line movement / CLV focus)
- **Market / alt-line vs 1Q-1H:** unknown
- **Positive-correlation use:** no correlation angle in snippet
- **Cash-out habit:** no cash-out habit stated in snippet
- **Clout proxy:** low - GitHub stars 0 (quiet builder)
- **Inferred method (UNVERIFIED):** tracks CLV / closing-line timing; publishes calibration/backtest/tracked-record evidence
- **Backtest hypothesis:** `CAND-HS-20261227-hrishikeshkochale-clv-timing` (hidden_sharp_candidates/CAND-HS-20261227-hrishikeshkochale-clv-timing.md)
- **Evidence (public posts):**
  - [hrishikeshkochale/Dynamic-MLB-Betting-Model-Probabilistic-Sports-Forecasting-using-Market-Machine-Learning-Fea](https://github.com/hrishikeshkochale/Dynamic-MLB-Betting-Model-Probabilistic-Sports-Forecasting-using-Market-Machine-Learning-Features) - github.com 2026-12-07 21:19 PST
    > Leakage-free MLB moneyline model on 3.3M Retrosheet plate appearances and 32,870 games of closing odds. Walk-forward validation, calibration and an EV/Kelly backtest. Beats Elo; does not beat the closing line. | README: # Dynamic MLB Betting Model (v4.1) [ ]( 

### 4. JacobiusMakes (github) - hidden_sharp 5.77
- **Sport niche:** NBA
- **Timing window:** early/pre-lock or closing-line timing (line movement / CLV focus)
- **Market / alt-line vs 1Q-1H:** sportsbook/Kalshi/Polymarket microstructure (no-vig, order book, limits)
- **Positive-correlation use:** uses positive-correlation / joint-distribution framing
- **Cash-out habit:** no cash-out habit stated in snippet
- **Clout proxy:** low - GitHub stars 0 (quiet builder)
- **Inferred method (UNVERIFIED):** tracks CLV / closing-line timing; exploits positive correlation / joint distribution; focuses on market microstructure / no-vig / order-book / limits
- **Backtest hypothesis:** `CAND-HS-20261227-jacobiusmakes-clv-timing` (hidden_sharp_candidates/CAND-HS-20261227-jacobiusmakes-clv-timing.md)
- **Evidence (public posts):**
  - [JacobiusMakes/betting-model-starter](https://github.com/JacobiusMakes/betting-model-starter) - github.com 2026-12-27 07:30 PST
    > Sports betting model in Python: NBA spread model on 360 fictional games. Notebooks on closing line value, line shopping, no-vig odds. No API key. | topics: backtesting, closing-line-value, jupyter, nba-analytics, odds-api, parlay-api, python, scikit-learn, spo

### 5. u/LiveLife2027 (reddit) - hidden_sharp 5.76
- **Sport niche:** MLB
- **Timing window:** early/pre-lock or closing-line timing (line movement / CLV focus)
- **Market / alt-line vs 1Q-1H:** unknown
- **Positive-correlation use:** no correlation angle in snippet
- **Cash-out habit:** no cash-out habit stated in snippet
- **Clout proxy:** low - quiet post (upvotes 5, comments 22)
- **Inferred method (UNVERIFIED):** tracks CLV / closing-line timing
- **Backtest hypothesis:** `CAND-HS-20261227-u-livelife2027-clv-timing` (hidden_sharp_candidates/CAND-HS-20261227-u-livelife2027-clv-timing.md)
- **Evidence (public posts):**
  - [Update: a few weeks ago I posted this MLB First-5 model for a sanity check (was 54-26-7). Here’s where it’s at](https://www.reddit.com/r/algobetting/comments/1vinei0/update_a_few_weeks_ago_i_posted_this_mlb_first5/) - reddit.com/r/algobetting 2026-08-07 22:24 PDT
    > A while back I posted this rules-based F5 (First 5 Innings) moneyline model here asking people to poke holes in it, rather than take my own numbers at face value. A few of you asked me to report back, so — here's the update. \*\*Then → Now:\*\* \- Record: \*\*

### 6. u/Aggressive-Builder21 (reddit) - hidden_sharp 5.35
- **Sport niche:** MLB
- **Timing window:** early/pre-lock or closing-line timing (line movement / CLV focus)
- **Market / alt-line vs 1Q-1H:** sportsbook/Kalshi/Polymarket microstructure (no-vig, order book, limits)
- **Positive-correlation use:** uses positive-correlation / joint-distribution framing
- **Cash-out habit:** no cash-out habit stated in snippet
- **Clout proxy:** low - quiet post (upvotes 9, comments 9)
- **Inferred method (UNVERIFIED):** tracks CLV / closing-line timing; exploits positive correlation / joint distribution; focuses on market microstructure / no-vig / order-book / limits; publishes calibration/backtest/tracked-record evidence
- **Backtest hypothesis:** `CAND-HS-20261227-u-aggressive-builder21-clv-timing` (hidden_sharp_candidates/CAND-HS-20261227-u-aggressive-builder21-clv-timing.md)
- **Evidence (public posts):**
  - [Update on the model I've been building — 6 years of backtest dev, ~2 months live so far](https://www.reddit.com/r/algobetting/comments/1topaf8/update_on_the_model_ive_been_building_6_years_of/) - reddit.com/r/algobetting 2026-05-26 17:21 PDT
    > Spent a long time building a systematic model for sports markets —portfolio of rules-based strategies, each targeting a specific structural inefficiency (correlation mispricing in parlays, over-bias in totals, HFA decay, etc.). Every strategy went thesis-first

### 7. MirageGiri (github) - hidden_sharp 5.32
- **Sport niche:** NFL
- **Timing window:** unknown
- **Market / alt-line vs 1Q-1H:** alt-line ladders and/or 1Q/1H/period or player-prop markets
- **Positive-correlation use:** no correlation angle in snippet
- **Cash-out habit:** no cash-out habit stated in snippet
- **Clout proxy:** low - GitHub stars 2 (quiet builder)
- **Inferred method (UNVERIFIED):** works alternate lines or 1Q/1H/period/prop markets; publishes calibration/backtest/tracked-record evidence
- **Backtest hypothesis:** `CAND-HS-20261227-miragegiri-alt-lines-periods` (hidden_sharp_candidates/CAND-HS-20261227-miragegiri-alt-lines-periods.md)
- **Evidence (public posts):**
  - [MirageGiri/SportsProps](https://github.com/MirageGiri/SportsProps) - github.com 2026-08-26 10:40 PDT
    > Calibrated NFL prediction engine. Possession-level Monte Carlo simulation, player prop distributions, walk-forward validation across 2018 to 2025, and a tool-calling chat layer.

### 8. u/Antique_Skirt6824 (reddit) - hidden_sharp 5.28
- **Sport niche:** NFL
- **Timing window:** unknown
- **Market / alt-line vs 1Q-1H:** unknown
- **Positive-correlation use:** no correlation angle in snippet
- **Cash-out habit:** no cash-out habit stated in snippet
- **Clout proxy:** low - quiet post (upvotes 1, comments 0)
- **Inferred method (UNVERIFIED):** publishes calibration/backtest/tracked-record evidence
- **Backtest hypothesis:** `CAND-HS-20261227-u-antique-skirt6824-verification-quant` (hidden_sharp_candidates/CAND-HS-20261227-u-antique-skirt6824-verification-quant.md)
- **Evidence (public posts):**
  - [Built a walk-forward NFL Elo model and backtested it against 25 years of closing lines. Market won. Sharing th](https://www.reddit.com/r/algobetting/comments/1we9mcf/built_a_walkforward_nfl_elo_model_and_backtested/) - reddit.com/r/algobetting 2026-09-12 04:01 PDT
    > I spent a while building an Elo-based NFL win-probability model from scratch — walk-forward only, no lookahead — and backtested it against real historical Vegas closing lines (nflverse's public `games.csv`, 2002–2025, first 3 seasons burned in as a rating warm

### 9. u/Obvious_Reflection99 (reddit) - hidden_sharp 5.21
- **Sport niche:** MLB
- **Timing window:** early news window (injury/lineup/goalie before line adjusts)
- **Market / alt-line vs 1Q-1H:** unknown
- **Positive-correlation use:** no correlation angle in snippet
- **Cash-out habit:** no cash-out habit stated in snippet
- **Clout proxy:** low - quiet post (upvotes 8, comments 8)
- **Inferred method (UNVERIFIED):** attacks injury/lineup/goalie/umpire mechanics early; publishes calibration/backtest/tracked-record evidence
- **Backtest hypothesis:** `CAND-HS-20261227-u-obvious-reflection99-mechanics-injury-goalie` (hidden_sharp_candidates/CAND-HS-20261227-u-obvious-reflection99-mechanics-injury-goalie.md)
- **Evidence (public posts):**
  - [Been grinding on this MLB ensemble model (HGB, RF, XGBoost) with ~85 features across 4 time windows, Statcast ](https://www.reddit.com/r/algobetting/comments/1u8opiu/been_grinding_on_this_mlb_ensemble_model_hgb_rf/) - reddit.com/r/algobetting 2026-06-17 15:27 PDT
    > Problem is it's barely above 50% in backtest and live has been inconsistent. The codebase is a mess of late-night experiments and I know there's data leakage in the backtest (ELO/H2H computed on full dataset before train/test split) so the numbers are probably

### 10. arobinson2047 (github) - hidden_sharp 4.92
- **Sport niche:** NBA
- **Timing window:** early/pre-lock or closing-line timing (line movement / CLV focus)
- **Market / alt-line vs 1Q-1H:** unknown
- **Positive-correlation use:** no correlation angle in snippet
- **Cash-out habit:** no cash-out habit stated in snippet
- **Clout proxy:** low - GitHub stars 0 (quiet builder)
- **Inferred method (UNVERIFIED):** tracks CLV / closing-line timing; attacks injury/lineup/goalie/umpire mechanics early
- **Backtest hypothesis:** `CAND-HS-20261230-arobinson2047-clv-timing` (hidden_sharp_candidates/CAND-HS-20261230-arobinson2047-clv-timing.md)
- **Evidence (public posts):**
  - [arobinson2047/sports-betting-pipeline](https://github.com/arobinson2047/sports-betting-pipeline) - github.com 2026-12-30 19:43 PST
    > End-to-end automated sports betting data warehouse (Python, dbt, DuckDB, Streamlit, Docker, GitHub Actions) featuring multi-book +EV scanning, de-vigged Closing Line Value (CLV), injury-adjusted NBA Elo modeling, and Discord webhook alerts. | README: # Multi-S

### 11. lucasolsen23 (github) - hidden_sharp 4.77
- **Sport niche:** NFL
- **Timing window:** early/pre-lock or closing-line timing (line movement / CLV focus)
- **Market / alt-line vs 1Q-1H:** sportsbook/Kalshi/Polymarket microstructure (no-vig, order book, limits)
- **Positive-correlation use:** no correlation angle in snippet
- **Cash-out habit:** no cash-out habit stated in snippet
- **Clout proxy:** low - GitHub stars 0 (quiet builder)
- **Inferred method (UNVERIFIED):** tracks CLV / closing-line timing; focuses on market microstructure / no-vig / order-book / limits; publishes calibration/backtest/tracked-record evidence
- **Backtest hypothesis:** `CAND-HS-20261227-lucasolsen23-clv-timing` (hidden_sharp_candidates/CAND-HS-20261227-lucasolsen23-clv-timing.md)
- **Evidence (public posts):**
  - [lucasolsen23/nfl-edge](https://github.com/lucasolsen23/nfl-edge) - github.com 2026-09-07 17:36 PDT
    > NFL betting model and market-edge toolkit — Polars-native pipeline, walk-forward backtesting vs closing line, live Kalshi edge scanner | topics: backtesting, nfl, polars, python, sports-analytics

### 12. u/mangoman40114 (reddit) - hidden_sharp 4.70
- **Sport niche:** NBA, MLB
- **Timing window:** early news window (injury/lineup/goalie before line adjusts)
- **Market / alt-line vs 1Q-1H:** unknown
- **Positive-correlation use:** no correlation angle in snippet
- **Cash-out habit:** no cash-out habit stated in snippet
- **Clout proxy:** low - quiet post (upvotes 0, comments 4)
- **Inferred method (UNVERIFIED):** attacks injury/lineup/goalie/umpire mechanics early; publishes calibration/backtest/tracked-record evidence
- **Backtest hypothesis:** `CAND-HS-20261227-u-mangoman40114-mechanics-injury-goalie` (hidden_sharp_candidates/CAND-HS-20261227-u-mangoman40114-mechanics-injury-goalie.md)
- **Evidence (public posts):**
  - [Bootstrap on my first 421 picks: 88% confidence of long-run +ROI, but I'm 42.8% straight up. What am I missing](https://www.reddit.com/r/algobetting/comments/1tc9mhs/bootstrap_on_my_first_421_picks_88_confidence_of/) - reddit.com/r/algobetting 2026-05-13 12:11 PDT
    > Spent the last few months building a probabilistic prediction model for NBA and MLB game outcomes. Standard hobbyist stack: Elo + recent form + injury drag + pitcher-level priors for MLB + line-movement signal + per-sport calibration shrink. Outputs a calibrat

## Reverse-engineered structural method playbook

Counts below use only discovered candidates that cleared the report floor. They describe public claims, not audited P&L.

- **CLV / timing window** - enter early or near close, measure beat-the-close; edge depends on timing information before lines move. Test: pre-lock snapshot CLV + real-vig net ROI. - **7 candidate(s)**; avg score 5.51; top: JonJonz7 (6.00); hrishikeshkochale (6.00); JacobiusMakes (5.77)
- **Early mechanics** - injury/lineup/goalie/bullpen/umpire/foul-trouble news before the line adjusts. Test: timestamp first public notice vs stale executable quote. - **3 candidate(s)**; avg score 4.94; top: u/Obvious_Reflection99 (5.21); arobinson2047 (4.92); u/mangoman40114 (4.70)
- **Alt-line ladders and 1Q/1H/periods** - trade alternate lines or period/prop markets where calibration error is larger than main lines. Test: period-aware model vs real asks. - **1 candidate(s)**; avg score 5.32; top: MirageGiri (5.32)
- **Positive-correlation stacks** - price same-game/parlay legs jointly (copula/joint distribution) instead of independent legs. Test: joint model vs quoted SGP price after fees. - **2 candidate(s)**; avg score 5.56; top: JacobiusMakes (5.77); u/Aggressive-Builder21 (5.35)
- **Microstructure** - no-vig consensus, order book, limits, maker/taker on sportsbook or Kalshi/Polymarket. Test: executable bid/ask + maker_fill_simulator adverse selection. - **3 candidate(s)**; avg score 5.30; top: JacobiusMakes (5.77); u/Aggressive-Builder21 (5.35); lucasolsen23 (4.77)
- **Verifiable quant** - open code, calibration, walk-forward backtests and timestamped ledgers. Test: reproduce out-of-sample before believing any result. - **9 candidate(s)**; avg score 5.44; top: Nishant-Iyer (6.32); JonJonz7 (6.00); hrishikeshkochale (6.00)

**Sport niche distribution:** NFL=5, MLB=5, NBA=3

**Clout-proxy distribution:** low=12

## Backtestable hypotheses for Devon + Marcus

Auto-generated from discovered structural methods. Status: **PENDING AUDIT**; no result is EDGE.

| ID | Primary method | Candidate | Sport | Score | Assignee | File |
|---|---|---|---|---:|---|---|
| CAND-HS-20261227-hrishikeshkochale-clv-timing | clv_timing | hrishikeshkochale | MLB | 6.00 | Devon + Marcus | `hidden_sharp_candidates/CAND-HS-20261227-hrishikeshkochale-clv-timing.md` |
| CAND-HS-20261227-nishant-iyer-verification-quant | verification_quant | Nishant-Iyer | NFL | 6.32 | Devon + Marcus | `hidden_sharp_candidates/CAND-HS-20261227-nishant-iyer-verification-quant.md` |
| CAND-HS-20261227-jonjonz7-clv-timing | clv_timing | JonJonz7 | NFL | 6.00 | Devon + Marcus | `hidden_sharp_candidates/CAND-HS-20261227-jonjonz7-clv-timing.md` |
| CAND-HS-20261227-jacobiusmakes-clv-timing | clv_timing | JacobiusMakes | NBA | 5.77 | Devon + Marcus | `hidden_sharp_candidates/CAND-HS-20261227-jacobiusmakes-clv-timing.md` |
| CAND-HS-20261227-u-livelife2027-clv-timing | clv_timing | u/LiveLife2027 | MLB | 5.76 | Devon + Marcus | `hidden_sharp_candidates/CAND-HS-20261227-u-livelife2027-clv-timing.md` |
| CAND-HS-20261227-u-aggressive-builder21-clv-timing | clv_timing | u/Aggressive-Builder21 | MLB | 5.35 | Devon + Marcus | `hidden_sharp_candidates/CAND-HS-20261227-u-aggressive-builder21-clv-timing.md` |
| CAND-HS-20261227-miragegiri-alt-lines-periods | alt_lines_periods | MirageGiri | NFL | 5.32 | Devon + Marcus | `hidden_sharp_candidates/CAND-HS-20261227-miragegiri-alt-lines-periods.md` |
| CAND-HS-20261227-u-antique-skirt6824-verification-quant | verification_quant | u/Antique_Skirt6824 | NFL | 5.28 | Devon + Marcus | `hidden_sharp_candidates/CAND-HS-20261227-u-antique-skirt6824-verification-quant.md` |
| CAND-HS-20261227-u-obvious-reflection99-mechanics-injury-goalie | mechanics_injury_goalie | u/Obvious_Reflection99 | MLB | 5.21 | Devon + Marcus | `hidden_sharp_candidates/CAND-HS-20261227-u-obvious-reflection99-mechanics-injury-goalie.md` |
| CAND-HS-20261227-lucasolsen23-clv-timing | clv_timing | lucasolsen23 | NFL | 4.77 | Devon + Marcus | `hidden_sharp_candidates/CAND-HS-20261227-lucasolsen23-clv-timing.md` |
| CAND-HS-20261227-u-mangoman40114-mechanics-injury-goalie | mechanics_injury_goalie | u/mangoman40114 | NBA, MLB | 4.70 | Devon + Marcus | `hidden_sharp_candidates/CAND-HS-20261227-u-mangoman40114-mechanics-injury-goalie.md` |
| CAND-HS-20261230-arobinson2047-clv-timing | clv_timing | arobinson2047 | NBA | 4.92 | Devon + Marcus | `hidden_sharp_candidates/CAND-HS-20261230-arobinson2047-clv-timing.md` |

## Rabbit-hole follow-up queue

Pending: **0** | Done: **2** (author archive, public code/dataset, critique expansion).


## Source health & hard-lock compliance

| Engine | OK | Fail | Last status | Last error |
|---|---:|---:|---:|---|
| arxiv | 114 | 7 | 200 |  |
| baseline_probe | 118 | 18 | 200 |  |
| github | 332 | 17 | 200 |  |
| gnews | 442 | 6 | 200 |  |
| hf | 171 | 0 | 200 |  |
| hn | 89 | 1 | 200 |  |
| kalshi_leaderboard | 0 | 15 | 404 | leaderboard endpoint unavailable |
| kalshi_series | 16 | 1 | 200 |  |
| pm_leaderboard | 0 | 15 | 410 | leaderboard endpoint unavailable |
| polymarket_gamma | 9 | 8 | 200 | bad json |
| pullpush | 159 | 157 | 0 | The read operation timed out |
| pypi | 193 | 32 | 200 |  |
| reddit_direct | 0 | 15 | 403 | .theme-light,:root{--rem360:22.5rem;--rem320:20rem;--rem192:12rem;--rem144:9rem;--rem128:8 |
| x_mirror | 0 | 15 | 0 | https://nitter.poast.org HTTP 0 |

- Zero Grok / zero LLM tokens. No API keys. Read-only HTTP only.
- Never opens `master.db`, `odds_hist.db`, `pm.db`, `snapshots.db`, WAL/SHM, protected services (:8787), recorders, live models or Dec 27+ holdout data.
- No bets, no trading APIs, no git commit/push. New files only: `hidden_sharp_*`, `HIDDEN_SHARPS_PLAYBOOK.md`, `hidden_sharp_candidates/*`.
- Kalshi/Polymarket leaderboard endpoints returned 404/410 on probe; trader discovery uses public posts + sports market feeds and is health-logged.
