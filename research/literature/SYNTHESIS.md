# Literature synthesis for the Kalshi model (Nov 24 2026, ~10 PM PT)

Paper research only: no bets. 115 works are cataloged in `LIT_CATALOG.csv`, with per-theme notes in `notes/`. 58 works were read as full pages or the first 8 PDF pages through Firecrawl; 57 were read as abstracts through OpenAlex at no credit cost. This extends `research/PAPERS_REVIEW.md` (Oct 20) and `research/methods_literature_2026-11-10.md` (Nov 10) and does not repeat them. Firecrawl spend for this build is in `CREDIT_LOG.md`, and every call went through the fc_common 15k CREDIT_FLOOR guard. No hidden AI-agent instructions were detected (see `NOTES_HIDDEN_INSTRUCTIONS.md`).

**Rules for every hypothesis below (from BLAINE_STANDING_ORDERS §5):**
- Preregister the rule in this file before looking at the test window.
- Test both directions: the stated sign and the opposite sign are separate, prespecified cells, and the result counts whichever way it comes out.
- Use chronological out-of-sample days, cluster by game AND day, and account for the cumulative test count (see §3).
- A survivor only becomes a forward candidate; nothing is promoted on retro data.

Shared definitions:
- `ask`/`bid`/`mid` are the Kalshi quotes at the decision snapshot.
- `fee` = 0.07·P·(1−P), rounded up.
- `edge_taker` = y − ask − fee per contract.
- `edge_maker` = y − limit_price for filled resting orders only. Kalshi maker fees are 0 on most series; check the series schedule.
- "TTE" = time to scheduled start.

---

## 1. Testable hypotheses (preregistration-ready)

Each entry gives: ID, source(s), the rule, the two-sided prediction, the data, and the kill criterion.

### 1A. Market microstructure and pricing (the most actionable group)

**LIT-H01 Maker vs taker returns by price bucket** (Bürgi-Deng-Whelan 2025; Shah 2026)
- Rule: resting buy at `mid` or `mid−1¢` on our candidate legs vs taking at `ask`.
- Prediction: (+) maker realized ROI on fills > taker ROI by ≥ the half-spread plus the fee. (−) fills are adversely selected, so maker ROI on filled orders is ≤ taker ROI. Measure the fill rate and the outcome of filled vs unfilled orders separately.
- Data: paper resting orders logged every 1 min against the book (no real orders until the gate passes). k_legs currently has no `bid`, so add bid/mid/depth at freeze.
- Kill: filled-order ROI CI includes taker ROI after 300 fills across ≥ 40 games.

**LIT-H02 FLB measured at the right timestamp** (Shah 2026; Bürgi et al.; Polymarket FLB 2609.12878)
- Rule: calibration slope of Kalshi prices at T−60 min, T−10 min and the final pregame snapshot, by price bucket. Never use the last trade.
- Prediction: (+) <15¢ legs win less than price (longshot overpriced) and >85¢ legs win more. (−) reverse FLB, with favorites overpriced in props.
- Kill: |slope−1| CI includes 0 in every TTE bucket.

**LIT-H03 TTE-conditional miscalibration** (Moshrefi 2607.14430; domain calibration 2602.19520)
- Rule: fit a logistic calibration `y ~ a + b·logit(p)` within TTE buckets (>6h, 2–6h, 30m–2h, <30m) for props and game lines separately.
- Prediction: (+) b≠1 grows as TTE shrinks; exploit only the bucket where it is beyond fees. (−) props are flat across TTE, so timing is irrelevant and we should bet at whatever time fills best.
- Kill: no bucket with |b−1| CI excluding 0.

**LIT-H04 Kalshi combo/parlay markup by leg count** (Moshrefi: ~3%/leg median inflation)
- Rule: RFQ/combo price ÷ product of contemporaneous leg mids, by leg count and same-game vs cross-game.
- Prediction: (+) the ratio is >1 and grows with legs, so selling or NOT buying combos is right and buying the legs separately is cheaper. (−) the ratio is ≤1 for same-game positively correlated legs, so the book under-prices correlation (copula test, H06).
- Data: `combo_prices` from RFQ logs and the cash-out tracker.

**LIT-H05 Open-to-close momentum then reversal** (Moskowitz 2021)
- Rule: Kalshi prop/game price move from first-seen to T−10m. Bet with the move vs against it at T−10m.
- Prediction: (+) moves continue into the close but reverse at settlement, so fading late movers is +EV. (−) moves carry information (sharp-led per the Unabated "market makers"), so following them is +EV.
- Kill: neither direction's CI excludes 0 after costs.

**LIT-H06 Same-game prop correlation mispricing** (Gaussian copula 2611.10152; Rashid 2026)
- Rule: per-player Gaussian copula over pts/reb/ast/3PM, fit on prior games only. Compare the joint probability with the Kalshi combo price.
- Prediction: (+) Kalshi prices correlated same-player combos as if independent (cheap when positive correlation). (−) the market already embeds correlation, so any gap is <fees.
- Kill: Brier/log-loss of the copula joint is no better than independence on held-out games, or the price gap is < the combo spread.

### 1B. Bettor psychology and the market's reaction to it

**LIT-H07 Recency/hot-hand overreaction in props** (Paul-Weinbach-Humphreys; MLB hot-hand DFS 2025; Miller-Sanjurjo)
- Rule: player's last-3 vs season stat z-score. Is the Kalshi price shift beyond what the model's shrunk rate implies?
- Prediction: (+) the market over-reacts to hot streaks, so the NO on hot players' overs is +EV. (−) under-reaction (the DFS evidence: hot players under-priced), so the YES is +EV.
- Both are live in the literature, so this is a true two-sided test.

**LIT-H08 Overs/favorites/popular-team bias** (Levitt 2004; Paul-Weinbach NFL/NBA/NHL; WVU sentiment)
- Rule: YES-on-over vs NO-on-over by team popularity (national-TV games, all-star votes, market size) and favorite status.
- Prediction: (+) overs on popular teams/stars are overpriced, so NO is +EV. (−) Kalshi's maker population (sharper than sportsbook bettors) removes it; check both separately on props and game totals.

**LIT-H09 Star/narrative bias** (Simmons et al. 2011; anchoring 2025)
- Rule: legs on top-20 usage stars vs role players at matched model_p and price.
- Prediction: (+) star overs are overpriced vs model. (−) role-player legs are the soft ones (less attention, staler quotes).
- Kill: no difference in calibrated edge.

**LIT-H10 Anchoring to preseason expectations** (Economics Letters 2025 anchoring)
- Rule: team preseason win total/futures rank vs current-season form. Is the Kalshi game line closer to the preseason prior than the form-updated model?
- Prediction: (+) early-season (first 25 NBA games, weeks 2–8 NFL) lines over-anchor, so bet toward the form side. (−) the form side is over-weighted (recency), so bet toward the prior.

**LIT-H11 Loss-chasing / late-slate flow** (Edson 2023 loss chasing; Brown et al. 2025 overoptimism)
- Rule: Kalshi late-slate games (last tip of the night, West Coast) vs early-slate games: price vs model gap and longshot share.
- Prediction: (+) late games show more longshot buying (chasers), so the longshot NO is better late. (−) no difference.

**LIT-H12 Media attention** (European Economic Review 2016: attention did NOT move odds; Moskowitz)
- Rule: national-TV / primetime games vs local games.
- Prediction: (+) heavy-attention games are priced more efficiently (smaller |model−price| gap, worse edge). (−) attention brings biased flow (more mispricing).
- The 2016 RD study predicts null, so this is a useful falsification test of our "attention" features.

### 1C. Player and coach psychology

**LIT-H13 Pressure/crowd effect on FT and closing-time stats** (JEBO 2019 crowd-size choking)
- Rule: home team FT% and FT-dependent legs vs attendance/arena fill and playoff-race leverage.
- Prediction: (+) big crowds and high-leverage games depress home FT%, which feeds points overs. (−) no effect or the reverse (home crowd lifts performance).

**LIT-H14 Tanking / motivation** (Price et al. tournament incentives; NBA lottery reform)
- Rule: teams ≥ X games out of the play-in after the All-Star break, and coach rest patterns.
- Prediction: (+) eliminated teams underperform the line and starters' minutes drop, so props unders are +EV. (−) the market over-adjusts ("tank narrative"), so overs on young players getting extended run are +EV.
- Pre-season: log now and test from the February window.

**LIT-H15 Contract-year effect** (Owsik-Tan 2026: null on average, subgroup effects)
- Rule: player in final contract year (expiring, non-rookie-scale).
- Prediction: (+) higher usage/minutes vs model. (−) null.
- The literature expects null. Run it as a check on the feature, not as an edge bet.

**LIT-H16 Off-court life events** (Kyklos 2025 paternity; FanGraphs)
- Rule: first game back from paternity/bereavement leave or a trade-rumor spike (Firecrawl news timestamps, pre-tip only).
- Prediction: (+) collaborative stats (assists) drop on return. (−) no drop, or a usage spike.
- Sample is small, so it needs pooling across NBA/NHL/NFL.

### 1D. Factors not typically taken into account

**LIT-H17 Referee crew tendencies** (Price-Wolfers; NHL penalty make-up calls, Beaudoin et al.; WP-based ref metric 2605.17845)
- Rule: crew foul/FTA rate (NBA) and penalty rate (NHL) from prior games only, joined to the assignment published ~9 AM ET (pregame-known).
- Prediction: (+) high-whistle crews push FT-heavy players' points overs and game totals over the price. (−) the market already prices crews (BettingPros/RefMetrics publish them), so the edge is 0.
- NHL extra: the make-up call pattern says penalty differentials mean-revert within a game. That is in-play, so log it only.

**LIT-H18 Circadian/time-zone** (Smith et al. 1997; AASM/Winter; Charest 2021; COVID bubble)
- Rule: body-clock time at tip for each team (local start minus home time zone), plus direction of the last trip.
- Prediction: (+) West Coast teams in late-ET games and eastward-travel teams beat the model/price. (−) the effect is priced or reversed (Sports Insights found unstable ATS effects).

**LIT-H19 Schedule quirks: B2B sequence, 3-in-4, road-trip end, post-holiday** (Charest 2021: Away-Home B2B 54.4% vs Away-Away 39.2%; NBAstuffer)
- Rule: features `b2b_seq` (HH/HA/AH/AA), `games_in_4`, `road_trip_game_k`/`is_trip_end`, `post_holiday` (first game after Thanksgiving/Christmas/All-Star). Applies to team totals, spreads and star minutes props.
- Prediction: (+) AA B2B and 3-in-4 road teams underperform the price and the AH sequence over-performs. (−) the market over-adjusts for B2B, so the tired side covers.

**LIT-H20 Altitude** (Beware Thin Air; Nuggets/Utah HFA)
- Rule: visiting teams at DEN/UTA (NBA), COL (NHL) and DEN (NFL), especially on the 2nd night of a trip.
- Prediction: (+) visitors' 4th-quarter/second-half stats and team totals are below the price. (−) priced in (it's the most famous HFA fact).

**LIT-H21 Weather beyond wind** (Borghesi 2007/2008: heat, rain and cold mispriced; temperature lifts HRs)
- Rule: forecast temperature, precipitation probability, humidity and dew point at kickoff, taken from forecasts issued before freeze (no observed weather), for NFL/CFB totals and passing props, and MLB when it returns.
- Prediction: (+) cold/rain totals over-priced (NO on over). (−) the market over-reacts to bad weather forecasts (overs are value).

**LIT-H22 Surface and ice** (Martin 2019 ice quality; turf injury)
- Rule: NHL arena ice-quality rank (player survey) and month (late-season ice); NFL turf vs grass for injury-prone stars' availability.
- Prediction: (+) bad-ice arenas lower shot quality and the totals under is value. (−) no effect.

**LIT-H23 Minutes/usage cascade from rest/injury news** (Unabated conditional projections; NBA injury-report rule changes)
- Rule: when a starter is ruled out after our freeze but before tip, how fast do teammates' Kalshi prop prices adjust (minutes from news timestamp to price move)?
- Prediction: (+) Kalshi props lag news by >5 min for bench players, which creates a window for a re-quote. (−) they adjust within 1 min (no window).
- Data: Firecrawl injury monitor timestamps plus the recorder's quotes (read-only).

---

## 2. Method upgrades for our pipeline

1. **Calibration**
   - Fit calibration per TTE bucket and per market family, not one global map (Moshrefi; 2602.19520).
   - Prefer Platt/beta or BBQ over isotonic on our small per-bucket samples, since isotonic overfits on <2k legs.
   - Select models on log-loss/ECE, not accuracy (Walsh-Joshi; Gneiting-Raftery).
   - Baseline to beat = the Kalshi mid, with the Shin/odds-only de-vig (2604.17194) for sportsbook comparisons.
   - Our Nov 16–23 result (blend weight ≈ 0 vs the ask) is the expected outcome per Accuracy-Without-Profit and Wilkens. Report Brier vs the mid as well as the ask, because the ask is biased by half the spread.
2. **Correlation for alt parlays**
   - Same player: per-player Gaussian copula over stat vector, fit on prior games only (2611.10152).
   - Same game: a game-level latent (pace/total) factor.
   - Cross-game: independence plus a small day-level factor (common slate shocks).
   - Price parlays from the joint and compare with the RFQ price ÷ product of mids (H04). Never multiply selected-leg probabilities.
3. **Staking**
   - Kelly shrunk for estimation error (Baker-McHale): f* = f_kelly × (1 − var(p̂)/edge²) clipped at ≥0.
   - Use portfolio Kelly across simultaneous legs with correlation (Uhrín et al.) and a distributionally robust Kelly (Sun-Boyd) over the calibration CI.
   - Hard cap at ¼ Kelly until a forward gate passes. The current $1 tickets remain in place.
4. **Maker vs taker**
   - Add bid, mid and top-3 depth to `k_legs` at freeze. Run H01 as a paper resting-order simulator, with fills counted only when the book trades through our price (conservative queue position).
   - Literature consensus: makers earn the FLB and takers pay it (Bürgi et al.). With our model ≈ the market, the only plausible route to +EV is maker-side.
   - The optimal quoting literature (2607.17991) says to widen and skew near resolution: cancel resting orders at T−5 min and on injury news.
5. **Information timing**: use the Firecrawl news and monitor timestamps as the information clock (H23). Measure Kalshi price latency to news, not just the news content.
6. **Ratings and priors**: Lopez-Matthews-Baumer state-space team strength on market lines, a hierarchical per-player rate prior (Terner-Franks), and BOCD for role changes (already noted Nov 10).

---

## 3. Backtesting-hygiene audit of our current harness

These come from reading `research/mass_search/PREREG.md`, `search.py`, `LEADERBOARD.md` and the Codex lane conventions in `NEXT_FOCUS.md`.

| # | Current practice | Literature | Risk | Fix |
|---|---|---|---|---|
| R1 | BH q=0.10 is applied **within each pass**. Cumulative m=201,951 is reported but not used in decisions, and re-passes on unchanged data count again. | Harvey-Liu-Zhu; Ramdas (online FDR) | High: a cell can pass in a later pass after many looks (forking paths across passes). | Use online FDR (LORD++/SAFFRON) over the stream of *distinct* hypotheses with a fingerprint per cell. Dedupe re-runs on identical data rather than counting them. |
| R2 | Overlapping 1–4-way conjunction cells (nested, heavily dependent) use BH; BY is reported only. | Benjamini-Yekutieli | Medium: BH under arbitrary dependence is not guaranteed. | Make BY or permutation-calibrated FDR the decision rule (the block-permutation null already exists, so use its quantile as the threshold). |
| R3 | SEs are clustered by **game** only. All games on a slate share day-level shocks (market-wide mispricing, model version, freeze time). | Cameron-Gelbach-Miller (two-way clustering, standard) | High: K has only 14 days, so the effective N is ~days, not 208 games. | Use two-way clustering (game × day) or day-block bootstrap. Report the number of days in every survivor table. |
| R4 | The holdout days (Nov 20–23) have already been viewed by Codex lanes (the PREREG admits this). | PBO (Bailey et al.); leakage (Kaufman et al.) | High | Count only the forward seal. Run a **CSCV/PBO** across days for the top-N cells each pass. The top cell this pass (disc +7.0%, val −2.3%, hold −2.9%) is the textbook PBO pattern. |
| R5 | Price = frozen ~11 AM taker ask; no bid/mid; no TTE dimension in calibration. | Moshrefi (TTE-dependent calibration); Shah (last-trade bias) | Medium-High: an edge measured at 11 AM may not exist at the price we can actually get later, and maker strategies can't be tested at all. | Store bid/mid/depth plus a T−60/T−10 snapshot, add TTE buckets as a dimension, and never use last trade or post-start prices. |
| R6 | No power analysis: min N=100 legs / 20 games per cell. | MinBTL (Bailey et al.); DSR | Medium: a cell's 95% CI on ROI with 20 games is about ±15%, so real 2–3% edges are undetectable and only noise passes. | Publish the minimum detectable ROI per cell. Pre-screen cells whose detectable effect is above a plausible ceiling (e.g. >10% ROI on liquid props) as "noise-only". |
| R7 | Codex lanes run "IDEA_ENGINE: brainstorm 25+ ideas, test the best untested" every round on the **same** paper-trial days. | Harvey-Liu-Zhu; White reality check | High: an unbounded number of looks without a global counter. | Every Codex lane test appends to one global `research/TEST_REGISTRY.csv` (hypothesis fingerprint, data window, p). Apply online FDR to that registry, not per lane. |
| R8 | G family: discovery 2006–2016, validation 2017–20, holdout 2021+ NFL book lines. | Regime change (rest-differential decline after the 2011 CBA, 2408.10867; PAT rule 2015; Gama drift survey) | Medium: old-regime discoveries are biased toward dead effects. | Add a rolling-origin walk-forward with recency weights. Require same-sign effects in 2021+ alone. |
| R9 | Parlay sims use haircut ~U[0.91, 0.96] on the product of asks. | Moshrefi measured parlay/independence ratio by leg count (≈+3%/leg on cross-game) | Low-Medium | Replace with the measured ratio from our RFQ logs per leg count, plus same-game vs cross-game. |
| R10 | Model vs market comparison uses the ask as the market forecast. | Wolfers-Zitzewitz; Bürgi | Low: the mid is the fair benchmark, and the ask flatters the market's Brier score by the spread. | Report both. |

---

## 4. Psychology section (Blaine's added scope)

**Summary:**
- The best evidence is that sportsbook bettors over-bet favorites, overs, popular teams and streaking teams (Levitt; Paul-Weinbach across NFL, NBA and NHL; WVU sentiment).
- Books shade against those bettors rather than balance.
- The edge left for a contrarian bettor at sportsbooks is small and has faded over time (Gray-Gray; Kuper).
- On Kalshi, the counterparties are makers, who are better informed (Bürgi; Kagan-Baiocchi: only 0.15% of takers show skill). So retail-bias edges should be smaller on Kalshi than at books, unless they show up as maker-side FLB.
- In-play Kalshi underreacts to scoring news but has no hot-hand overreaction (Lee et al. 2026).
- Player-side: crowd pressure lowers FT% (JEBO), tanking is real under lottery incentives, contract-year effects are null on average, and paternity lowers collaborative play.

**Tests:** H07–H16 above. Each is two-sided and runs on all sports where the market exists (NBA, NFL, NHL, CFB, CBB, and MLB when it returns).

## 5. Overlooked-factors section (Blaine's added scope)

**Summary:**
- Supported and plausibly under-priced:
  - Travel sequence (B2B Away-Away) and direction (Charest).
  - Circadian body clock for late games (Smith; Winter).
  - Weather beyond wind, including heat, rain and cold (Borghesi, 1984–2004 data, so possibly faded).
  - Referee crew effects (Price-Wolfers; NHL make-up calls).
- Mixed or null:
  - Rest differential in the NFL is now null (2408.10867).
  - Media attention has no effect on odds in the RD study.
  - Fixture congestion is weak.
- Unknown on Kalshi:
  - Altitude, ice quality, and news-to-price latency (minutes cascade). These are the cheapest to test, because we already collect timestamps.

**Tests:** H17–H23. Weather and referee assignments must use **forecasts and assignments published before our freeze**, never observed values (see the mass_search PREREG rule excluding observed weather).

---

## 6. Ongoing

- `research/firecrawl_sources/run_once.py` job `literature_refresh` runs weekly on Sundays 2–4 AM PT. It calls `research/literature/refresh.py`: ~20 Firecrawl searches of the last 7 days on arXiv, SSRN and blogs (~40–60 credits), plus free OpenAlex. New candidates go to `NEW_CANDIDATES.md` for the next Codex `literature_ideas` round. It is guarded by DAILY_BUDGET and the 15k CREDIT_FLOOR.
- The Codex lane `literature_ideas` in `research/codex_buckwild_2026-11-17/NEXT_FOCUS.md` works through H01–H23 in the priority order H01, H03, H04, H05, H06, H23, H17, H19, H07, H08, then the rest.
