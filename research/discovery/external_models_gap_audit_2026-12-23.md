# External betting models / picks sites / sharp-trader gap audit — 2026-12-23

Scope: public/open-source models, sharp pricing tools, picks sites, prediction-market repos, niche models and reverse-engineered top traders, compared against `research/freebuff_runs/MASTER_FINDINGS.md`, the Freebuff `queue/queue.json` (526 items) and repo scripts. Research only; no bets, no DB opens, no live processes touched.

## What we ALREADY do (so these are NOT gaps)
| External idea | Our coverage |
|---|---|
| Shin / Power / additive devig | XRES-001 (Shin vs proportional + FLB), XRES-006 (Shin + log-odds blend), FBQ-061 note (proportional/additive/power/Shin/side-specific all tested) |
| Sharp/fresh-book consensus weighting | FBQ-260 (Huber/trimmed/Shin-logit-median + quote-freshness weighting), FBQ-279 (sharp-vs-soft skew) |
| Steam / stale-quote detection | FBQ-155, FBQ-234, FBQ-306, FBQ-344 (all NO EDGE historically) |
| NB2 / ZIP / ZINB tail distributions, market-implied dispersion | FBQ-054, FBQ-070, FBQ-079, GH-015/016, **FBQ-408 (queued)** market-anchored EB NB2/ZIP |
| Copulas / game-script conditioning | FBQ-069, FBQ-084, FBQ-119, FBQ-158, FBQ-353, parlay_correlation_study |
| Play-by-play / possession Monte Carlo sims (SaberSim-style) | FBQ-367 possession/stint MC sim; 50k MC NHL/NFL simulators (FBQ-421) |
| Kalman / state-space player skill (DARKO-like) | FBQ-305 (Kalman/EWMA recalibration, launched); **FBQ-368 player-trajectory Kalman/HMM + GRU/TCN (HELD)** |
| Defense-vs-position, minutes projection, teammate-out usage | FBQ-166, FBQ-177, FBQ-172 / FBQ-393 (NO EDGE beyond market) |
| NHL goalie SV%/backup flags, xG | FBQ-178, FBQ-207, matchup_O2_xg_validation |
| Maker vs taker, queue/adverse selection, fee bands | FBQ-034, FBQ-186, FBQ-217, FBQ-252/253, GH-014, ESS-001 (launched), FBQ-400 / XRES-029 / SLQ-026 (queued) |
| Kalshi FLB / longshot NO | FBQ-354, XRES-026 (retail YES bias) |
| 5-gate risk engine / drawdown governors | placer_gate.py, kalshi_order_validator.py, SLQ-022, SLQ-024, FBQ-391 |

## Top gaps we are NOT doing yet (prioritized)

### A. Modeling & Features
1. **Per-stat decay half-lives (DARKO).** DARKO decays each stat/skill at its own learned rate: "Minutes Role 1% halves in about 2 games" vs "Blocks … about 41 games" vs "Steal rate … about 75 games"; forecasts are stat-by-stat next-game projections. We use one global recency/EW scheme and FBQ-368 (held) would learn trajectories but not per-stat half-lives. Cheap test: fit a stat-specific exponential half-life (grid 2/5/10/20/40/80 games) for per-minute rate and minutes separately, feed as residual-over-market features. Sources: https://www.darko.app/about
2. **NHL starting-goalie probability model (MoneyPuck).** MoneyPuck runs a dedicated model that predicts the probability each goalie starts upcoming games. We use confirmed/backup flags (FBQ-178) but never a probabilistic "who starts" prior at listing time, when Kalshi NHL props open before goalies are confirmed. Source: https://moneypuck.com/about.htm
3. **Shooting-talent-adjusted xG (MoneyPuck 2026-27 rebuild).** Adjusts xG for shooter finishing talent; GSAx per 60 is its biggest goalie factor. We have xG validation (matchup_O2) and goalie SV% but not talent-adjusted xG. Lower priority (FBQ-207 goalie features were NO EDGE). Source: https://moneypuck.com/about.htm
4. **Team-total anchoring + usage-surge recalibration (Dimers).** Player points projections are anchored to game-level market totals so team totals stay realistic, and a projected star usage surge recalibrates teammates; per-minute rates x dynamic minutes. We have usage redistribution (FBQ-172) but no explicit "sum of player projections = market team total" reconciliation constraint. Source: https://www.dimers.com/wnba/news/inside-dimers-upgraded-wnba-player-props-model

### B. Pricing, Devigging & Execution
5. **Median-to-mean market inversion (Unabated market-based prop projections).** Books set prop lines near the player's *median*; Unabated blends median lines across books and inverts the stat distribution backwards to recover the implied *mean*, then prices main and alt lines off the full distribution. FBQ-408 assumes market inversion gives the mean; FBQ-079 measured the NB2 mean-vs-median gap. Nobody has tested whether treating the main line as median (vs mean) changes alt-rung tail probabilities — directly relevant to alt NO/YES rungs. Source: https://unabated.com/post/introducing-market-based-prop-projections ; https://unabated.com/tools/core/props-simulator
6. **Recency-of-move book weighting (Unabated).** Weights books that moved their line recently more heavily than books that have not moved (distinct from FBQ-260 quote-age freshness: a fresh quote that hasn't moved is stale information). Source: https://unabated.com/post/introducing-market-based-prop-projections
7. **Maker harvests taker "optimism tax" (Becker microstructure; CEPR/Whelan).** 72.1M Kalshi trades: 5c contracts win 4.18%; takers negative at 80/99 price levels; sports takers -1.11% vs makers +1.12% (2.23 pp gap); makers buying NO beat makers buying YES (+1.25 vs +0.77 pp). Actionable gap: resting NO bids at the tail against YES-biased taker flow, evaluated as maker fills after maker fees. Maker research exists but not this YES-flow/NO-maker tail framing. Sources: https://jbecker.dev/research/prediction-market-microstructure ; https://cepr.org/voxeu/columns/economics-kalshi-prediction-market
8. **Win-chance-point line-move measure (Monster.Bet).** Measure moves in implied-probability points instead of cents/odds; flag 3+ point moves and moves with no news. Our steam studies used probability deltas on consensus but not a "no-news move" attribution. Low priority given repeated NO EDGE on steam.

### C. Simulation & Correlation
- Mostly covered (see table). Remaining: SaberSim-style possession sims that produce *joint* player stat distributions conditioned on game script for SGP/combo correlation — our copulas are outcome-level; FBQ-367 is the closest. Source: https://support.sabersim.com/en/articles/12079199-how-contest-sims-work

### D. Picks-site features (betting-command-center.apps.grok.bot)
9. **Pick card = model prob vs market prob + edge + grade + best-book link + short thesis + risk flags** (Monster.Bet AI Picks). https://www.monster.bet/picks-and-projections
10. **Fair price + worst-acceptable price** display (Monster.Bet trade contract): show fair price and the worst price still worth taking; not found in our UI.
11. **Hit-rate "traffic light" visualizer** (Outlier Prop Finder: L5/L10/L20 hit rate at the posted line, sortable, one-tap add to picks / send to book). Caution: raw historical hit rates are not calibrated probabilities — show beside model %. https://help.outlier.bet/en/articles/9460617-finding-bets-with-high-historic-hit-rates
12. **One-tap copy-bet / deep link to the exact market** (Pikkit). Our app only has internal drawer deep links (`/picks#drawer=`), no outbound Kalshi market links found. https://pikkit.com/copy-bets
13. **User-selectable devig mode + sharp-book weights** (SmartStake/OddsJam/PickFinder pattern). https://www.smartstake.app/docs/positive-ev-custom-devig

## Niche Models & Reverse-Engineered Sharp Accounts

### Reverse-engineered top traders
- **"88M" Polymarket tennis/soccer wallet** (https://www.polyresearchrobotics.com/reports/88m): tennis specialist (83% of trades). Edge = sharp external odds (likely Betfair/Pinnacle) vs stale CLOB prices. Entry mechanics: a small **taker probe** to confirm price, then a **cascade of maker orders** accumulating size at progressively better prices (40+ fills in 45 s). Entry-price filter: **$0.50–$0.70 zone** profitable (+15.2% ROI at 0.50–0.60, +31.1% at 0.60–0.70); **below $0.30 loses consistently**. Conviction-weighted sizing (top 5% of fills = 51.5% of capital). Maps to us: probe-then-rest maker accumulation in the mid band on Kalshi sports when sharp-book fair beats the ask — overlap with FBQ-217 (mid-prob maker zone 0.45–0.80) but the probe→maker cascade and the <30c exclusion are not tested.
- **Swisstony (Polymarket sports, ~$3.7M)** (https://www.predictengine.ai/blog/swisstony-strategy): sportsbook-vs-prediction-market value: edge = devigged sportsbook implied % − prediction-market price; trade only when edge > ~3%; hold to settlement; fractional Kelly. Maps to us: sportsbook-fair vs Kalshi ask gap (we have FBQ-344 sharp-steam stale ask and ESS-002 period markets/game lines vs sharp-book fair; a systematic devigged-book-vs-Kalshi gap on *player props* across all rungs is worth a check if not already covered by FBQ-344).
- **Kalshi aggregate flow** (Becker / CEPR): edge source is structural — being the maker against YES-biased taker flow, strongest in the tails (see gap 7).

### Niche open models / repos
- LeSingh1/edge-nba, LeSingh1/edge-models — isotonic calibration + EV; we already do isotonic/Platt/Venn-Abers. https://github.com/LeSingh1/edge-nba
- xpoes123/SharpLab — odds ingestion, CLV tracking, line shopping; covered by clv_report.py. https://github.com/xpoes123/SharpLab
- ayan-goel prediction-market-bot — records Kalshi/Polymarket order books and replays a virtual market maker (shadow-fill replay). https://github.com/ayan-goel/crypto_bot (covered by FBQ-400 shadow quotes, reference only)
- Homerun (L2 backtest + shadow-fill), OctagonAI CLI (5-gate risk), ryanfrigo Kalshi AI bot — already reviewed tonight; read-only reference, never put keys into third-party code. https://github.com/braedonsaunders/homerun ; https://github.com/OctagonAI/kalshi-trading-bot-cli ; https://github.com/ryanfrigo/kalshi-ai-trading-bot
- Leaderboards for ongoing reverse-engineering: https://polbots.com/wallets/sports (211 Polymarket sports wallets), https://0xinsider.com/polymarket

### Candidate X handles for the "AI & Betting Alpha" list (not yet in discovery tracked authors)
- @MoneyPuckdotcom (NHL xG/GSAx/starting-goalie model)
- @EvolvingHockey (NHL xG, GAR/RAPM, deployment)
- Unabated, Dunks & Threes, Outlier, Props.cash, Dimers, Pikkit official handles were not verified in this pass — verify before adding.

## Queued for Freebuff Pro
- EXT-001 — Unabated median-to-mean inversion for alt-rung pricing
- EXT-002 — DARKO per-stat decay half-lives + NHL starting-goalie probability prior
- EXT-003 — Reverse-engineered sharp-trader execution: probe-then-maker accumulation, 50–70c entry band, <30c exclusion, maker-NO tail vs YES-biased flow
