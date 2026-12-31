# Preregistered Market-Cracking Hypotheses (`research/crack/HYPOTHESES.md`)

**Version:** 1.0 (Dec 31, 2026) | **Holdout Guard:** All tests strictly `game_date < 2026-12-28`.  
**Ranking Criterion:** `Expected Dollar Edge × Capturable Volume` (Tier S = highest immediate $/day capturable on Kalshi & sportsbooks; Tier A = high edge or high volume; Tier B = medium/niche; Tier C = exploratory/creative moonshots).  
**Promotion Gate:** Edge vs market price after fees > 0, game-clustered 95% CI lower bound > 0, BH-FDR `q <= 0.05`, `n >= 100` (or documented minimum for rare structural arb), paired with a real sports mechanism, and `PASS` from independent manager review.

---

## Tier S — Highest Expected Dollar Edge × Capturable Volume (CRK-001 to CRK-012)

### CRK-001 — Kalshi vs Sportsbook No-Vig Consensus Gap (Cross-Venue Mispricing)
- **Sports:** NBA, NFL, NHL, NCAAB, NCAAF, MLB | **Markets:** Spreads, Totals, Moneylines, Player Props
- **Mechanism:** Kalshi's retail-heavy order book lags sharp sportsbook consensus (Pinnacle/Circa/multi-book median). When Kalshi `ask + fee` is cheaper than sportsbook no-vig fair probability by `>= 3pp`, Kalshi is offering +EV liquidity before retail reprices.
- **Test:** Join pregame `snapshots.db:kalshi_ladder_snapshot` / `pm.db` / `shadow_kalshi_scored_v2.jsonl` with as-of pregame sportsbook consensus from `master.db:quotes` and `bettor_society/data_r2`. Score `y` vs `kalshi_ask + fee` when `sb_novig_p - (ask + fee) >= 0.03`.
- **Metric:** Edge vs Kalshi ask+fee (pp), simulated ROI, `delta_logloss` vs Kalshi ask.
- **Kill Criterion:** Game-clustered 95% CI lower bound <= 0 or BH `q > 0.05` across >= 200 matched legs.

### CRK-002 — NBA Spread Residual-vs-Market Model (Existing Lead)
- **Sports:** NBA | **Markets:** Spreads & Alt Spreads (Kalshi & Sportsbooks)
- **Mechanism:** Opponent-adjusted SRS/pace/rest/injury margin residuals capture matchup-specific scoring differentials that retail Kalshi spread ladders and soft books under-adjust.
- **Test:** Evaluate `research/shadow_markets/shadow_kalshi_scored_v2.jsonl` (NBA SPREAD legs, pre-holdout) and `NBA_SPREAD_R2.parquet` walk-forward OOS residuals against exact Kalshi ask+fee and real vigged sportsbook spread odds.
- **Metric:** Edge vs price after fees, `delta_logloss` vs market, game-clustered 95% CI.
- **Kill Criterion:** `delta_logloss >= 0` or fee-adjusted ROI CI lower bound <= 0.

### CRK-003 — Kalshi Alt-Ladder Strike Monotonicity & Convexity Violations
- **Sports:** NBA, NFL, NHL, NCAAB, MLB | **Markets:** Kalshi Alt-Ladder Strikes (Player Props, Alt Spreads, Alt Totals)
- **Mechanism:** Independent market makers and retail limit orders quote adjacent ladder rungs (e.g., 15+ pts vs 20+ pts) asynchronously, creating strict monotonicity violations (`ask(higher_strike) > bid(lower_strike)` or `ask(higher) >= ask(lower)`) or implausible tail-step convexity where one rung is mispriced relative to its neighbors.
- **Test:** Scan `snapshots.db:kalshi_ladder_snapshot` (2.5M rows) grouped by `(event_id, player/team, market, slot)` pregame. Identify monotonic/convexity violations and grade realized outcomes vs rung ask+fee.
- **Metric:** Violation frequency, realized edge vs ask+fee on the mispriced rung, arbitrage profit per contract.
- **Kill Criterion:** Fewer than 20 actionable violations/month after fees, or realized edge on cheaper dominated rung CI <= 0.

### CRK-004 — Kalshi Lag After Injury, Lineup & Goalie News (News-Lag Sniping)
- **Sports:** NBA, NFL, NHL, NCAAB, MLB | **Markets:** Player Props, Spreads, Totals
- **Mechanism:** When a star is ruled Out/Questionable or an NHL backup goalie is confirmed, sharp books reprice within seconds to minutes while Kalshi's thinner order books sit stale for 5–45 minutes.
- **Test:** Join `snapshots.db:news_event` + `news_lag` (972k rows) + `injury_snapshot` + `goalie_snapshot` with `kalshi_ladder_snapshot` and `master.db:quotes`. Measure Kalshi vs sportsbook repricing latency (seconds) and realized edge of buying/fading affected players/teams before Kalshi adjusts.
- **Metric:** Median lag (seconds) Kalshi vs sharp books; realized edge vs pre-adjustment ask+fee.
- **Kill Criterion:** Kalshi reprices as fast as books (median lag < 60s) or post-news trade edge after fees CI <= 0.

### CRK-005 — Parlay RFQ Pricing vs Correlated Joint Probability (Same-Game & Cross-Stat)
- **Sports:** NBA, NFL, NHL, NCAAB, NCAAF, MLB | **Markets:** Kalshi Multi-Leg Combo RFQs
- **Mechanism:** Kalshi combo RFQ market makers price multi-leg parlays with either an independence assumption or a crude flat correlation haircut. Positively correlated same-game legs (e.g., team alt spread + star points, QB passing yards + WR receiving yards, high-pace game total + two scorers) have true joint probability higher than the RFQ quote; negatively correlated legs are overpriced.
- **Test:** Analyze `data/real_kalshi_combos.jsonl` (2,986 fills) and `master.db:ticket_log`. Compare quoted RFQ implied joint probability vs product of marginal leg asks AND vs empirical correlated joint probability.
- **Metric:** RFQ implied-vs-product ratio by leg count and same-game flag; realized ROI vs RFQ cost+fees on correlated vs uncorrelated combos.
- **Kill Criterion:** RFQ quotes already charge >= empirical correlation premium (net edge after fees <= 0).

### CRK-006 — Expected-Blowout Feature (H2a) on Alt Props & Game Lines (Existing Lead, q=0.0325)
- **Sports:** NBA, NCAAB, NFL, NCAAF | **Markets:** Player Props (YES/NO) & Alt Spreads
- **Mechanism:** High pregame expected blowout margin (`|spread| / margin_std`) inflates 4th-quarter starter-sitting risk, capping upside for star YES props (helping NO ceilings) while inflating variance on bench/garbage-time outcomes.
- **Test:** Score `H2a` pregame spread-implied blowout tier against Kalshi ask+fee on `shadow_kalshi_scored_v2.jsonl` and `real_oddsapi_alts.parquet`, split by YES vs NO and favorites vs underdogs.
- **Metric:** Edge vs ask+fee in high-blowout vs close-game tiers; `delta_logloss`.
- **Kill Criterion:** Edge vs ask+fee CI crosses zero or disappears after controlling for ask price band.

### CRK-007 — NFL Receiving-Yards Hot-Form Fade (Existing Lead, -7.45pp)
- **Sports:** NFL | **Markets:** WR/TE Receiving Yards & Receptions Props (Under / NO)
- **Mechanism:** Public and retail money chase WRs coming off 100+ yd / hot 3-game streaks; books and Kalshi shade lines upward, while defensive bracket coverage and target regression pull next-game yards back toward baseline.
- **Test:** Re-verify on pregame `odds_hist.db:prop_lines` and `real_oddsapi_alts.parquet` strictly `game_date < 2026-12-28` using `harness.py` against exact vigged Under odds and no-vig fair prob.
- **Metric:** Edge vs market price after vig/fees on top-decile hot-form WRs (Under/NO), `delta_logloss`, game-clustered 95% CI.
- **Kill Criterion:** Vigged ROI CI lower bound <= 0 or BH `q > 0.05`.

### CRK-008 — Kalshi YES vs NO Asymmetry & Retail "Over/YES" Tax by Price Band
- **Sports:** NBA, NFL, NHL, NCAAB, NCAAF, MLB | **Markets:** All Kalshi Markets (0.05–0.95)
- **Mechanism:** Retail bettors disproportionately buy YES (overs, favorites, star milestones), pushing YES asks above true probability and leaving NO asks (unders, ceilings) structurally underpriced, especially in the 0.80–0.95 high-probability band.
- **Test:** Partition pre-holdout settled `pm.db:pm_markets` + `pm_prices` (Kalshi venue) and `shadow_kalshi_scored_v2.jsonl` by side (YES vs NO) and price decile/band. Compute `mean(y - (ask + fee))` with game-clustered bootstrap CIs.
- **Metric:** Side-level edge vs ask+fee by price band and sport; NO-minus-YES edge spread.
- **Kill Criterion:** Neither YES nor NO beats `ask + fee` with CI lower bound > 0 in any sport/band.

### CRK-009 — Favorite-Longshot Bias Across Kalshi & Sportsbook Alt Ladders
- **Sports:** NBA, NFL, NHL, NCAAB, NCAAF, MLB | **Markets:** Moneylines, Alt Spreads, Alt Props
- **Mechanism:** Classic prediction-market favorite-longshot bias: bettors overpay for lottery-ticket longshots (< 0.20) and underpay for heavy favorites (0.80–0.95), or vice versa on Kalshi where fee curvature `0.07*p*(1-p)` shrinks near the tails.
- **Test:** Compute calibration curve `y - (ask + fee)` across 10 price bins on `pm.db` (Kalshi settled markets) and `real_oddsapi_alts.parquet` (sportsbook alts), clustered by event.
- **Metric:** Fee-adjusted edge and ROI per price bin; slope of residual vs implied price.
- **Kill Criterion:** All bins have fee-adjusted edge <= 0 (bias is smaller than vig/fees).

### CRK-010 — Sharp-vs-Soft Book Disagreement (Pinnacle/Circa vs Retail Books)
- **Sports:** NBA, NFL, NHL, NCAAB, NCAAF, MLB | **Markets:** Spreads, Totals, Moneylines, Player Props
- **Mechanism:** Sharp market-making books (Pinnacle, Bookmaker, Circa, BetOnline) incorporate syndicate action first; soft retail books (DraftKings, FanDuel, BetMGM, ESPNBet, Bovada, Fliff) lag or shade for recreational flow, creating positive-EV soft lines.
- **Test:** Using `master.db:quotes` (21.3M rows, pregame) and `bettor_society/data_r2`, measure edge of betting a soft book when its executable implied prob is >= 2.5pp cheaper than the sharp-book no-vig consensus.
- **Metric:** Fee/vig-adjusted ROI per book, CLV captured, game-clustered 95% CI.
- **Kill Criterion:** Executable soft-book ROI CI lower bound <= 0 after vig.

### CRK-011 — Closing-Line Value (CLV) Audit of Our Past Picks & Forecasts
- **Sports:** NBA, NFL, NHL, NCAAB, NCAAF, MLB | **Markets:** All Markets in `master.db:forecasts` & `pick_log`
- **Mechanism:** Sustained positive CLV (beating the closing no-vig line) is the gold-standard early indicator of true edge; negative CLV pinpoints which models/markets are systematically behind the market.
- **Test:** Join `master.db:forecasts` (62k rows) and `pick_log` + `pick_settlement` with earliest vs closing pregame quotes in `master.db:quotes`. Measure CLV = `p_close_novig - p_entry` and realized ROI by `(model, league, market)`.
- **Metric:** Mean CLV (pp), realized ROI vs entry price, correlation between CLV and P&L.
- **Kill Criterion:** Zero `(model, league, market)` cells have positive CLV CI > 0 and positive realized edge.

### CRK-012 — Stale, Thin, or Wide-Spread Kalshi Markets (Liquidity Mispricing)
- **Sports:** NBA, NFL, NHL, NCAAB, MLB | **Markets:** Kalshi Low-Volume / Wide-Spread Contracts
- **Mechanism:** In thin Kalshi markets (wide bid-ask spread >= 0.06, low open interest, or stale `last` trade), market-maker quotes are wide and slow to track fair value, creating mispriced asks when external sportsbook consensus moves inside the spread.
- **Test:** Bucket `pm.db:pm_prices` + `pm_markets` by bid-ask spread width, volume, and time-since-last-trade. Test both unconditional edge and sportsbook-guided edge in thin vs liquid markets.
- **Metric:** Edge vs ask+fee by spread/volume bucket; fillable volume proxy.
- **Kill Criterion:** Wide-spread markets have worse net edge after crossing the spread (CI <= 0) even with book-consensus filter.

---

## Tier A — High-Signal Structural & Timing Angles (CRK-013 to CRK-024)

### CRK-013 — Time-to-Tip & Time-of-Day Pricing Efficiency Curve
- **Sports:** NBA, NFL, NHL, NCAAB, MLB | **Markets:** Spreads, Totals, Props (Kalshi & Sportsbooks)
- **Mechanism:** Early/overnight markets (> 12h before tip) are set by opening algorithms with minimal sharp action; late pre-tip markets (< 60m) reflect injury news and sharp limits. Edge magnitude and direction differ sharply by hours-to-tip.
- **Test:** Stratify `pm.db:pm_prices` and `master.db:quotes` by hours-to-tip (`>24h`, `12-24h`, `4-12h`, `1-4h`, `<1h`) and PT hour-of-day. Measure model/consensus edge vs price in each window.
- **Metric:** Edge vs ask+fee and CLV by time-to-tip bucket.
- **Kill Criterion:** No time bucket improves fee-adjusted edge by >= 1.5pp over close with CI > 0.

### CRK-014 — Cross-Market Coherence: Kalshi Spread + Team Total vs Game Total
- **Sports:** NBA, NCAAB, NFL, NCAAF | **Markets:** Kalshi Spreads, Totals, Team Totals
- **Mechanism:** In any game, `TeamA_Total + TeamB_Total = Game_Total` and `TeamA_Total - TeamB_Total = Margin`. Kalshi quotes spreads, totals, and team totals in separate order books that drift out of probabilistic coherence.
- **Test:** Pair simultaneous pregame Kalshi snapshots for the same game across Spread, Total, and Team Total markets in `snapshots.db` / `pm.db`. Compute implied bivariate-normal mean/variance inconsistency and test buying the underpriced leg.
- **Metric:** Coherence gap (pp) and realized edge vs ask+fee on the implied-cheap leg.
- **Kill Criterion:** Coherence gaps < fee hurdle (2-3pp) or realized edge CI <= 0.

### CRK-015 — NCAAB Mid-Major vs High-Major Market Efficiency Gap (KenPom / Tempo Lag)
- **Sports:** NCAAB | **Markets:** Spreads, Totals, Alt Lines (Kalshi & Sportsbooks)
- **Mechanism:** Books and Kalshi devote far less modeling and limit attention to low/mid-major NCAAB conferences (SWAC, MEAC, Southland, NEC, Big Sky) than Power-4 games; tempo mismatches and home-court altitude/travel effects are slower to price in.
- **Test:** Split `NCAAB_SPREAD_R2.parquet` and `NCAAB_TOTAL_R2.parquet` (19k games) into High-Major vs Mid/Low-Major. Compare market log-loss and our residual model's vig-adjusted ROI across tiers.
- **Metric:** Delta log-loss and vigged ROI in Mid/Low-Major vs High-Major.
- **Kill Criterion:** Mid/Low-Major ROI CI <= 0 or no better than High-Major.

### CRK-016 — NHL Confirmed Backup Goalie Repricing Lag on Totals & Opponent SOG
- **Sports:** NHL | **Markets:** Game Totals, Alt Totals, Opponent Shots-on-Goal / Goals Props
- **Mechanism:** Goalie GSAx (Goals Saved Above Expected) swings expected goals by 0.35–0.70 goals/game. When a backup is confirmed at morning skate, Kalshi totals and opponent props lag sharp books.
- **Test:** Join `snapshots.db:goalie_snapshot` (backup=1 / non-starter) with pregame `pm.db` / `master.db:quotes` totals and moneylines. Measure post-announcement line move and pre-move edge.
- **Metric:** Realized Over/Opponent edge vs pre-move ask+fee; repricing lag in minutes.
- **Kill Criterion:** Edge vs price CI <= 0 or market already prices backup before snapshot.

### CRK-017 — NBA Rest & 3-in-4 / 4-in-6 Road Fatigue vs Market Total & Spread
- **Sports:** NBA | **Markets:** Spreads, Totals, Team Totals
- **Mechanism:** While simple B2B is largely priced into NBA lines, compound fatigue (3-in-4 nights on road, high-altitude Denver/Utah B2B, east-to-west timezone travel) causes late-game defensive collapse and lower 4Q pace that books under-weight by 1–2 pts.
- **Test:** Compute strict pregame schedule-density + altitude + travel features on `NBA_SPREAD_R2.parquet` and `NBA_TOTAL_R2.parquet`. Score residual vs vigged spread/total odds.
- **Metric:** Vigged ROI and `delta_logloss` vs closing market on compound-fatigue games.
- **Kill Criterion:** `delta_logloss >= 0` or vigged ROI CI <= 0.

### CRK-018 — NBA/NCAAB Close-Spread Foul-Game Total Inflation (5–8pt Spread Asymmetry)
- **Sports:** NBA, NCAAB | **Markets:** Game Totals & Alt Overs/Unders
- **Mechanism:** Games with pregame spreads in the 1–6 pt range have much higher probability of intentional fouling and overtime (adding 6–14 points in the final 90 seconds) than 14+ pt blowouts where teams dribble out the clock; alt-total tails often use a symmetric Gaussian variance that ignores this skew.
- **Test:** Model total residual `actual_total - total_line` and alt-over hit rate as a function of `|pregame_spread|` on `NBA_TOTAL_R2.parquet` and `NCAAB_TOTAL_R2.parquet` + `real_oddsapi_alts.parquet`.
- **Metric:** Edge vs vigged Over/Under and alt-total price by `|spread|` bucket.
- **Kill Criterion:** Edge vs price CI <= 0 across all `|spread|` buckets.

### CRK-019 — Kalshi "Household Name Tax" on Star Player Props (YES Overpricing)
- **Sports:** NBA, NFL, NHL, MLB | **Markets:** Kalshi Player Props (YES vs NO)
- **Mechanism:** Casual Kalshi traders disproportionately buy YES on marquee superstars (LeBron, Curry, Mahomes, Ohtani, McDavid), inflating star YES asks relative to role players at the same implied probability.
- **Test:** Partition Kalshi player prop legs (`shadow_kalshi_scored_v2.jsonl` + `pm.db`) by player popularity/volume decile (top-20% volume vs bottom-80%) and side (YES vs NO). Score against `ask + fee`.
- **Metric:** NO edge on top-decile volume stars minus NO edge on role players.
- **Kill Criterion:** Star NO edge vs ask+fee CI <= 0 or no star-vs-role-player spread.

### CRK-020 — Parlay RFQ Vig Curve by Leg Count (Sweet-Spot vs Punitive Leg Counts)
- **Sports:** All 6 Sports | **Markets:** Kalshi Combo RFQs (2-leg to 15-leg)
- **Mechanism:** RFQ market makers widen their margin non-linearly with leg count (or cap exposure on certain tiers). Identifying the exact leg-count / payout-tier sweet spot where RFQ markup over independent/correlated fair value is lowest directly increases expected parlay EV.
- **Test:** Analyze `data/real_kalshi_combos.jsonl` (2,986 fills): compute `rfq_implied_p / prod(leg_asks)` and realized P&L by leg count, sport mix, and target multiplier tier (50x/100x/250x/500x/1000x).
- **Metric:** Implied RFQ vig per leg and realized ROI by leg count.
- **Kill Criterion:** Flat or monotonically increasing vig with no exploitable sweet spot.

### CRK-021 — Post-Injury Vacated Usage & New-Starter Lag (2–3 Game Anchor)
- **Sports:** NBA, NFL, NHL | **Markets:** Teammate Player Props (Points, Assists, Rebounds, Targets, SOG)
- **Mechanism:** When a high-usage starter is injured or traded, prop models anchor to the replacement's 10–15 game trailing average for 2–3 games before fully pricing the 25–35% usage/minutes jump.
- **Test:** Join `snapshots.db:injury_snapshot` / `lineup_snapshot` (teammate Out) with `real_oddsapi_alts.parquet` and `odds_hist.db:prop_lines`. Score Over/YES on primary usage beneficiaries against vigged market price.
- **Metric:** Edge vs vigged Over price on beneficiaries during games 1–3 of a star absence.
- **Kill Criterion:** Edge vs price CI <= 0 (books already adjust fully on game 1).

### CRK-022 — NFL Key-Number Alt-Spread Pricing (3, 7, 10, 14) on Kalshi vs Books
- **Sports:** NFL, NCAAF | **Markets:** Spreads & Alt Spreads
- **Mechanism:** NFL margin distributions have massive discrete spikes at 3 and 7 (and secondary spikes at 6, 10, 14). Continuous-Gaussian alt-spread pricers (and retail Kalshi ladders) misprice half-points straddling 3 and 7 (e.g., -2.5 vs -3.5, -6.5 vs -7.5).
- **Test:** Evaluate `NFL_SPREAD_R2.parquet` and `pm.db` NFL spread markets around key numbers `{2.5, 3.0, 3.5, 6.5, 7.0, 7.5, 9.5, 10.5}` comparing realized hit rate vs market price+fee.
- **Metric:** Fee-adjusted edge around key numbers vs non-key numbers.
- **Kill Criterion:** Key-number edge CI <= 0.

### CRK-023 — Sportsbook-to-Kalshi Steam Transfer (5–30 Minute Lead-Lag)
- **Sports:** NBA, NFL, NHL, NCAAB, MLB | **Markets:** Spreads, Totals, Moneylines
- **Mechanism:** When sharp sportsbooks move a line by >= 1.5 pts or >= 4pp implied probability in under 15 minutes ("steam"), Kalshi's limit book takes several minutes to cancel stale quotes.
- **Test:** Align timestamped `master.db:quotes` / `snapshots.db:line_snapshot` steam events with `pm.db:pm_prices` / `snapshots.db:kalshi_ladder_snapshot`. Measure Kalshi catch-up time and edge of hitting the pre-catchup Kalshi ask.
- **Metric:** Edge vs ask+fee on steam-triggered Kalshi trades; median catch-up latency.
- **Kill Criterion:** Catch-up < 30s or fee-adjusted edge CI <= 0.

### CRK-024 — MLB Pitcher Strikeout Alt-Ladder vs Umpire Zone & Opposing Lineup K-Rate
- **Sports:** MLB | **Markets:** Pitcher Strikeouts (Main & Alt Ladders)
- **Mechanism:** Home-plate umpire strike-zone area shifts called-strike probability by up to ±2.5pp, adding/subtracting 0.6–1.2 Ks per start; combined with confirmed 9-man lineup K-rate (released ~2-3h pregame), this creates a pregame K-prop edge before retail ladders adjust.
- **Test:** Pair pregame umpire assignment + confirmed lineup K% with `odds_hist.db:prop_lines` / `pm.db` MLB K props. Score against vigged market odds.
- **Metric:** Edge vs vigged price and `delta_logloss` on extreme umpire × lineup mismatches.
- **Kill Criterion:** `delta_logloss >= 0` or vigged ROI CI <= 0.

---

## Tier B — Specialized Sport & Matchup Micro-Edges (CRK-025 to CRK-036)

### CRK-025 — Defender Length & Wing-Contest Mismatch on Catch-and-Shoot 3PM Props
- **Sports:** NBA | **Markets:** Player 3-Pointers Made (3PM) Props (Under / NO)
- **Mechanism:** Blaine's niche-factor thesis: pure catch-and-shoot wings guarded by elite-length switchable defenders (high opponent 3PA-allowed suppression + defender wingspan/contest rate) lose 1.5–2.5 open 3PA attempts; prop lines price season 3PM average without matchup-specific contest difficulty.
- **Test:** Build pregame opponent 3PA-allowed-to-position & defensive-rating interaction on NBA 3PM props in `odds_hist.db:prop_lines` / `real_oddsapi_alts.parquet`. Score Under/NO vs vigged price.
- **Metric:** Edge vs vigged price on top-decile contest-mismatch Unders.
- **Kill Criterion:** Vigged ROI CI <= 0 or BH `q > 0.05`.

### CRK-026 — NBA/NCAAB Referee Crew Foul-Rate × Team Free-Throw Rate on Totals & Star Points
- **Sports:** NBA, NCAAB | **Markets:** Game Totals & High-FTA Star Points Props
- **Mechanism:** Ref assignments drop morning-of (NBA ~9 AM ET). High-whistle crews paired with two high-FTA teams add 6–10 free-throw attempts (4–7 points) and clock stoppages, pushing games Over and boosting foul-drawing stars.
- **Test:** Join pregame ref crew trailing foul rate with team FTr on `NBA_TOTAL_R2.parquet` / `odds_hist.db`. Score Over vs vigged total odds.
- **Metric:** Vigged ROI and `delta_logloss` on top-quintile whistle × FTr games.
- **Kill Criterion:** Vigged ROI CI <= 0.

### CRK-027 — NFL Weather (Wind >= 15 mph, Precipitation, Dome-to-Cold) on Totals & Passing Alt Ladders
- **Sports:** NFL, NCAAF | **Markets:** Game Totals, QB Passing Yards, WR Receiving Yards, Kicking Props
- **Mechanism:** High crosswind (>= 15 mph) and freezing rain disproportionately crush deep-pass completion rate and long FG attempts, compressing the right tail of passing-yard alt ladders more than main totals reflect.
- **Test:** Use pregame weather columns in `NFL_TOTAL_R2.parquet` and `odds_hist.db:prop_lines` (wind >= 15 mph / outdoor cold). Score Unders and passing-alt NOs vs vigged market prices.
- **Metric:** Edge vs vigged price on windy/cold outdoor Unders.
- **Kill Criterion:** Edge vs price CI <= 0 (books already price wind accurately).

### CRK-028 — NHL Empty-Netter Asymmetry on -1.5 Pucklines & 5.5/6.5 Alt Totals
- **Sports:** NHL | **Markets:** Pucklines (-1.5/+1.5) & Alt Totals (5.5, 6.5)
- **Mechanism:** Coaches pull goalies earlier (2:30–3:30 remaining down 1 or 2 goals) than historical Poisson models assume, inflating 2-goal winning margins and 6+ goal totals on close 1-goal games.
- **Test:** Evaluate NHL pucklines and totals in `pm.db` and `master.db:quotes` comparing favorite -1.5 and Over 5.5/6.5 against vigged prices, stratified by coach pull-aggressiveness and pregame ML.
- **Metric:** Fee-adjusted ROI on -1.5 favorites and Over 5.5/6.5 vs market price.
- **Kill Criterion:** Fee-adjusted ROI CI <= 0.

### CRK-029 — MLB Pitcher Third-Time-Through-Order (TTO) Hook on Outs-Recorded & K Unders
- **Sports:** MLB | **Markets:** Pitcher Outs Recorded (15.5/17.5) & Strikeouts (Under / NO)
- **Mechanism:** Analytics-driven managers pull starters after 18–22 batters faced (~5.0 IP) regardless of pitch count when bullpens are rested; public bettors overprice 17.5+ outs Overs on rested-bullpen days.
- **Test:** Combine manager trailing starter hook rate + bullpen rest (prior 2 days IP) against MLB outs-recorded & K prop lines in `odds_hist.db`.
- **Metric:** Edge vs vigged Under price.
- **Kill Criterion:** Edge vs price CI <= 0.

### CRK-030 — NCAAF Run-Heavy / Option Clock-Bleed on Alt Unders
- **Sports:** NCAAF | **Markets:** Game Totals & Alt Unders
- **Mechanism:** Service academies and extreme rush-rate teams (>62% rush) run 35+ seconds per play with minimal clock stoppages; under the 2023+ running-clock first-down rule, tail-high scoring probabilities are dramatically lower than normal-distribution alt-total models imply.
- **Test:** Score alt-under prices on top-decile combined rush-rate NCAAF matchups in `master.db:quotes` / `pm.db`.
- **Metric:** Edge vs ask+fee on high-rush NCAAF Unders.
- **Kill Criterion:** Edge vs price CI <= 0.

### CRK-031 — NBA Back-to-Back Home-vs-Road Split & Altitude Compounding
- **Sports:** NBA | **Markets:** Spreads & Totals
- **Mechanism:** Road teams playing at Denver (5,280 ft) or Utah (4,226 ft) on the second night of a B2B suffer measurably steeper 2H net-rating dropoffs than sea-level B2Bs.
- **Test:** Isolate road-B2B-at-altitude games in `NBA_SPREAD_R2.parquet` and `NBA_TOTAL_R2.parquet`. Score home spread and 2H/full-game residual vs vigged odds.
- **Metric:** Vigged ROI and edge vs closing spread.
- **Kill Criterion:** Vigged ROI CI <= 0 or `n < 50` with insufficient power.

### CRK-032 — Cross-Book Dispersion ("Market Uncertainty") as a Sizing & Edge Signal
- **Sports:** NBA, NFL, NHL, NCAAB, NCAAF, MLB | **Markets:** Spreads, Totals, Props
- **Mechanism:** High cross-book line/price dispersion (`spread_std`, `total_std`, `nbooks` disagreement) signals genuine information asymmetry or unsettled injury news; our model's edge should concentrate in high-dispersion games rather than tight-consensus games.
- **Test:** Stratify `NBA_SPREAD_R2`, `NBA_TOTAL_R2`, `NCAAB_SPREAD_R2`, `real_oddsapi_alts` by cross-book dispersion quintiles and measure model edge vs vigged price in high vs low dispersion.
- **Metric:** Edge vs price in top-quintile dispersion minus bottom-quintile dispersion.
- **Kill Criterion:** No positive edge in high-dispersion quintile (CI <= 0).

### CRK-033 — Kalshi Order-Book Imbalance & Trade-Flow Toxicity (Taker-Side Signal)
- **Sports:** NBA, NFL, NHL, NCAAB, MLB | **Markets:** All Kalshi Markets (`pm.db:pm_trades`)
- **Mechanism:** In `pm.db:pm_trades` (5.36M trades), large directional taker sweeps (`taker_side = yes` vs `no`, top-5% trade size) often come from informed syndicates; following informed sweeps before the rest of the ladder adjusts captures residual drift.
- **Test:** Compute pregame cumulative signed volume imbalance (`V_yes - V_no`) in the 2 hours prior to a snapshot on `pm.db:pm_trades` + `pm_prices`. Score buying in the direction of large-trade imbalance vs `ask + fee`.
- **Metric:** Edge vs ask+fee following informed sweeps.
- **Kill Criterion:** Post-sweep ask already incorporates full information (edge after fee <= 0).

### CRK-034 — MLB Park Factor × Wind Direction × Fly-Ball Pitcher on HR & Total Bases Props
- **Sports:** MLB | **Markets:** Totals, Player Total Bases, Home Runs
- **Mechanism:** Outward wind >= 10 mph at Wrigley/Coors/Fenway/GABP paired with high fly-ball% pitchers increases HR/FB rate by 25–40%; pregame wind updates 2–4h before first pitch lag on prop ladders.
- **Test:** Join pregame park+wind weather with MLB totals and TB/HR props in `odds_hist.db`. Score Overs vs vigged market.
- **Metric:** Edge vs vigged Over price.
- **Kill Criterion:** Vigged ROI CI <= 0.

### CRK-035 — NCAAB Travel Timezone & Early-Tip Circadian Penalty (West Coast at Noon ET)
- **Sports:** NCAAB, NBA, NFL | **Markets:** Spreads & First-Half / Full-Game Totals
- **Mechanism:** West-coast teams flying east for 12:00 PM / 1:00 PM ET tips (9–10 AM body clock) exhibit slower early-game shooting and turnover spikes; books price standard home-court advantage without full circadian adjustment.
- **Test:** Tag West-to-East early-tip games in `NCAAB_SPREAD_R2`, `NBA_SPREAD_R2`, `NFL_SPREAD_R2`. Score opponent spread & Under vs vigged odds.
- **Metric:** Vigged ROI and edge vs closing market.
- **Kill Criterion:** Vigged ROI CI <= 0.

### CRK-036 — NHL Back-to-Back Road Travel & Third-Period Scoring Collapse
- **Sports:** NHL | **Markets:** Moneylines, Pucklines, Totals
- **Mechanism:** NHL teams on the second night of a road B2B with travel allow higher high-danger chances in the 3rd period, especially when starting their backup goalie.
- **Test:** Score rested-home vs road-B2B NHL matchups in `pm.db` and `master.db:quotes` against vigged ML/puckline/total.
- **Metric:** Fee-adjusted ROI vs market price.
- **Kill Criterion:** Fee-adjusted ROI CI <= 0.

---

## Tier C — Creative, Intuitive & Contrarian Moonshots (CRK-037 to CRK-048)

### CRK-037 — Reverse Line Movement (Public-Flow Fade on Soft Books & Kalshi)
- **Sports:** NBA, NFL, NCAAB | **Markets:** Spreads & Totals
- **Mechanism:** When Kalshi retail trade count leans heavily one way (>70% small-ticket YES trades) while sharp sportsbooks move the opposite way, retail is providing +EV liquidity to fade.
- **Test:** Combine small-trade flow in `pm.db:pm_trades` with sharp-book line movement in `master.db:quotes`. Score fading retail flow on Kalshi vs `ask + fee`.
- **Metric:** Edge vs ask+fee on retail-vs-sharp divergence games.
- **Kill Criterion:** Edge vs ask+fee CI <= 0.

### CRK-038 — Round-Number & Psychological Strike Clustering on Kalshi Alt Props
- **Sports:** NBA, NFL, NHL, MLB | **Markets:** Kalshi Player Prop Alt Ladders (e.g., 10+, 15+, 20+, 25+, 50+, 100+ yds)
- **Mechanism:** Retail traders anchor to round milestones (20+ pts, 100+ yds, 10+ reb), driving YES asks higher at round numbers than at adjacent non-round or half-point sportsbook equivalents.
- **Test:** Compare Kalshi implied probability minus sportsbook no-vig probability at round milestones vs non-round strikes in `snapshots.db:kalshi_ladder_snapshot`.
- **Metric:** NO edge vs ask+fee at round milestones minus non-round strikes.
- **Kill Criterion:** No statistically significant round-number premium after fees.

### CRK-039 — NBA Minutes-Volatility Penalty on Star YES vs Role-Player NO Ceilings
- **Sports:** NBA | **Markets:** Player Props (Kalshi 0.85–0.95 Band)
- **Mechanism:** Players with high trailing minutes standard deviation (foul trouble, coach benching, blowout sensitivity) have fat left tails that hurt YES floors and help NO ceilings at identical ask prices.
- **Test:** Compute trailing 10-game minutes CV strictly pregame; split 0.85–0.95 Kalshi prop legs by high vs low minutes CV and YES vs NO side.
- **Metric:** Edge vs ask+fee for low-CV YES and high-CV NO.
- **Kill Criterion:** Edge vs ask+fee CI <= 0.

### CRK-040 — Cross-Sport Slate Congestion Attention Effect (12+ Game Slates vs 2–4 Game Slates)
- **Sports:** NBA, NCAAB, NHL, MLB | **Markets:** Spreads, Totals, Props (Kalshi & Soft Books)
- **Mechanism:** On massive slates (Saturday 80+ NCAAB games, 14-game NBA/MLB nights), market makers and risk managers spread attention thin, causing larger pricing errors and slower news updates than on 2-game national-TV slates.
- **Test:** Stratify pre-holdout games by slate size (small <=4, medium 5–9, huge >=10 games) across `NCAAB_SPREAD_R2`, `NBA_SPREAD_R2`, and `pm.db`. Compare market calibration error and model edge.
- **Metric:** Model edge vs market price on huge slates minus small slates.
- **Kill Criterion:** Huge-slate edge CI <= 0.

### CRK-041 — Revenge / Former-Team & Contract-Year Motivation vs Market Pricing
- **Sports:** NBA, NFL | **Markets:** Player Props (Points, Receiving/Rushing Yards)
- **Mechanism:** Retail bettors love "revenge game" narratives and over-bet YES on players facing former teams; if the market over-shades for narrative, fading the revenge narrative (NO/Under) is +EV (or vice versa if genuinely underpriced).
- **Test:** Tag players facing their prior-season team strictly pregame; score Over and Under against vigged prop lines in `odds_hist.db`.
- **Metric:** Edge vs vigged price (two-sided test, preregistered).
- **Kill Criterion:** Edge vs price CI crosses zero.

### CRK-042 — NFL Short-Week Thursday Night Football (TNF) Scoring & Alt-Under Compression
- **Sports:** NFL | **Markets:** Totals & Alt Unders, Passing Props
- **Mechanism:** On 4-day short rest (TNF), offensive playbooks simplify, road offenses travel on compressed prep, and explosive-play variance drops; test whether modern books still under-price TNF alt unders.
- **Test:** Isolate Thursday games in `NFL_TOTAL_R2.parquet` and `real_oddsapi_alts.parquet`. Score Under vs vigged odds.
- **Metric:** Vigged ROI and `delta_logloss` on TNF Unders.
- **Kill Criterion:** Vigged ROI CI <= 0.

### CRK-043 — NBA Pace-Mismatch Asymmetric Total Pricing (Fast vs Slow Team)
- **Sports:** NBA, NCAAB | **Markets:** Game Totals
- **Mechanism:** When a top-5 pace team plays a bottom-5 pace team, books often average the two tempos; empirically, elite half-court defenses dictate tempo more effectively at home, pulling totals Under the simple average.
- **Test:** Test `|home_pace - away_pace|` × `home_is_slow` interaction against vigged total odds on `NBA_TOTAL_R2.parquet` and `NCAAB_TOTAL_R2.parquet`.
- **Metric:** Edge vs vigged Under price on slow-home vs fast-away mismatches.
- **Kill Criterion:** Vigged ROI CI <= 0.

### CRK-044 — Kalshi Protected-Pick (`*PROT`) Injury-Void Optionality Value
- **Sports:** NBA, NFL, NHL, MLB | **Markets:** Kalshi Player Props with `*PROT`
- **Mechanism:** Protected Picks void/refund a leg if a player doesn't play or exits early (per Kalshi rules). For high-injury-risk / GTD-adjacent players, the free put option of voiding on DNP shifts the effective distribution upward for YES or reduces left-tail loss, creating a pricing wedge if Kalshi doesn't charge full option value.
- **Test:** Measure DNP / early-exit void rate by player age/injury-tag history and compute exact expected value shift of `*PROT` vs standard ask+fee on `shadow_kalshi_scored_v2.jsonl`.
- **Metric:** Net EV gain (pp) from `*PROT` optionality after fees.
- **Kill Criterion:** Optionality value < 0.5pp or already priced into `*PROT` ask spread.

### CRK-045 — MLB Doubleheader Game-2 Bullpen Depletion & Lineup-Rest Over/Under
- **Sports:** MLB | **Markets:** Totals, Team Totals, Player Props
- **Mechanism:** Game 2 of an MLB doubleheader features depleted bullpens (especially if Game 1 went extra innings or starter exited early) and backup catchers/rested regulars; books anchor too closely to Game-1 total.
- **Test:** Isolate Game-2 doubleheaders in `master.db` / `odds_hist.db`, conditioning on Game-1 bullpen innings used. Score Game-2 total vs vigged price.
- **Metric:** Edge vs vigged price on depleted-bullpen Game-2 Overs.
- **Kill Criterion:** Vigged ROI CI <= 0.

### CRK-046 — Kalshi Cross-Platform Arbitrage / Lead-Lag vs Polymarket
- **Sports:** NBA, NFL, NHL, NCAAB, MLB | **Markets:** Game Winner / Spreads (`pm.db`)
- **Mechanism:** `pm.db` tracks both Kalshi and Polymarket prices for overlapping sports events (`map_events`). Crypto-native Polymarket flow and US-retail Kalshi flow diverge by 2–8pp around news and game-day mornings.
- **Test:** Join simultaneous pregame prices across Kalshi and Polymarket in `pm.db:pm_prices` + `map_events`. Test (a) pure cross-venue arb after fees and (b) using Polymarket price as a predictor to beat Kalshi ask+fee (and vice versa).
- **Metric:** Edge vs Kalshi ask+fee when Polymarket mid exceeds Kalshi ask+fee by >= 3pp.
- **Kill Criterion:** Insufficient overlap or fee-adjusted edge CI <= 0.

### CRK-047 — NCAAB Conference-Tournament & Neutral-Site Home-Court Mispricing
- **Sports:** NCAAB | **Markets:** Spreads & Totals
- **Mechanism:** Early-season MTEs and conference tournaments are officially "neutral" but frequently sit within 100 miles of one team's campus (semi-home crowd) while algorithms strip 100% of home-court advantage (~3.5 pts).
- **Test:** Isolate neutral-site games in `NCAAB_SPREAD_R2.parquet` and test travel-distance differential against vigged closing spread.
- **Metric:** Vigged ROI on semi-home neutral-site favorites/underdogs.
- **Kill Criterion:** Vigged ROI CI <= 0.

### CRK-048 — Capper & Public Consensus Contrarian Fade (`master.db:capper_picks`)
- **Sports:** NBA, NFL, NHL, NCAAB, MLB | **Markets:** All Markets
- **Mechanism:** Public tout/capper consensus often concentrates on narrative traps and stale soft lines; fading heavily touted consensus picks (or following only proven positive-CLV cappers) may yield edge vs market price.
- **Test:** Evaluate `master.db:capper_picks` (483 rows, pre-holdout) both following and fading against real vigged entry prices via `harness.py`.
- **Metric:** Fee-adjusted ROI (follow vs fade), game-clustered 95% CI.
- **Kill Criterion:** Neither follow nor fade clears vig with CI > 0.
