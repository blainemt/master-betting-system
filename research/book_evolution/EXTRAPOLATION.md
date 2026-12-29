# Extrapolating the timeline: why books learn, what they'll price next, and what they can't (Nov 25 2026)

Blaine (via head coach, 12:33 AM PT): "EXTRAPOLATE from the evolution timeline… project forward… turn each prediction into a preregistered testable hypothesis, and test as many as possible."
These are my own predictions, reasoned from EVOLUTION.md and our tests. E1–E8 were preregistered in PREREG.md v1 (36143f86) and E9/K1/K2 in v2 (71d1c3eb), before their outcomes. Predictions F1–F12 below are new: they are registered here (this commit) for forward testing by the Codex lane `book_blindspots`.

## 1. The adoption law (what triggers books to price something)
From the timeline, a factor gets priced when **all three** of these hold:
1. **Data is cheap.** A free or low-cost feed exists (box scores, play-by-play, tracking, injury wires).
2. **Money is at risk.** Sharp money can bet it at limits big enough to hurt, so the book pays to learn.
3. **Someone shows it publicly.** A paper, a published system or a podcast, after which copying is instant.

The lag shrinks with each step. In the 1980s it took years (Computer Group era). From 2007–2014 it took a season. After 2015 open→close discovery doubled, and from 2021 on rule changes were priced within weeks (quirky_edges R1–R6). **Legalization (2018) did not make retail books sharper. It made them better copiers.** Consensus beats every retail book, and BetMGM is the worst in every season (E2).

## 2. What books can't, or won't, price soon (structural reasons)
| Constraint | Why it persists | Where it should leave residue |
|---|---|---|
| **Cost of pricing thin markets** | Trader time per market is fixed; thin markets carry low handle and low limits, so it's cheaper to copy a feed or charge more margin | Props, derivatives (quarters, halves, alt ladders), low-major CBB. The residue shows up as **margin plus slow updates, not as biased prices** (E1: 6.8% prop vig, unchanged) |
| **Incentive to shade for recreational bettors** | Recreational money is the profit; winners get limited, so the book never has to fix a bias that only sharps exploit | Overs and favourites in SGPs. Our data say books **don't mark overs up more** than unders (E4 refuted), but the fair prices themselves run 1.3–2.1 pp over-heavy (E1), and it isn't fixed because no sharp can bet unders at size at 6.8% vig |
| **Model homogeneity / copying** | Everyone buys the same feeds (Sportradar/Genius, Kambi/OpenBet) and copies the same market makers | Errors are **correlated across books**, so shopping between books doesn't fix the shared error (E2). Only a *different* model or *different data* beats consensus |
| **Data the books don't have** | Recording artifacts (scorekeepers), private or local information (team practices, travel), forecast data they don't ingest (local wind) | Scorekeeper arena factor (QS), NFL wind (NFL09) |
| **Latency** | Feeds update every few seconds to minutes; small-book or prop lines lag, while Kalshi's makers re-quote fast | Stale lines at retail books (B25 line shopping); Pinnacle props slower than Kalshi (P1/P2: negative weight) |
| **Season-start uncertainty** | Before any games, priors come from last season | First 1–2 weeks of each season's scoring level (E6 ρ=0.46, but no intra-season lag in R6) |

## 3. Predictions tested now (results)
| ID | Prediction | Test | Result | Verdict |
|---|---|---|---|---|
| E1 | Props get more efficient each year (lower vig, less dispersion, smaller calibration error) | NBA props, 13 books, 2023-24 → 2025-26 | Vig 6.93→6.78→6.76% (flat). Line SD across books 0.31→0.25→0.49 (mixed). Overs calibration gap −2.1→−1.3→−1.5 pp | **Mostly refuted.** Props are maturing in accuracy, not in price |
| E2 | No single retail book beats the cross-book consensus | Log loss vs consensus at the same line, game-clustered | BetMGM worse every season (z 3.5–5.0); DraftKings, Caesars and BetRivers are worse than consensus every season by point estimate (significant in 1 of 3 each); MyBookie and PointsBet are worse in 2023-24; FanDuel ≈ consensus; BetOnline beats it in 2023-24 (z=−2.0) and ties after | **Confirmed.** Homogeneity plus a sharp offshore tier |
| E3 | Kalshi is a follower: no more accurate than Pinnacle, and Pinnacle adds information | P1/P2 on 2,037 matched NBA prop rungs | Kalshi mid beats Pinnacle (OOS +0.0043 log loss, CI excludes 0); Pinnacle gap weight −0.28 | **Refuted.** On NBA props Kalshi leads |
| E4 | Retail books shade star overs (over markup > under markup), persistently | Markup asymmetry vs consensus, top-quartile lines | −0.08 to −0.12 pp at retail, −0.25 to −0.68 pp offshore (unders marked up slightly more) | **Refuted.** Shading isn't in the markup split |
| E5 | Portal/NIL churn raises early-season error in CBB/CFB | MAE ratio (first 30 days / later) 2015–19 vs 2021–25 | CBB 1.040→1.065 (p=0.11); CFB 0.995→1.001; NBA fell | **Not confirmed** (CBB direction right, not significant) |
| E6 | Books lag secular scoring drift (over rate follows the YoY scoring change) | Spearman across 103 sport-seasons | ρ=0.46 (p=1e-6); post-2015 ρ=0.46 (p=1e-4); every sport positive (NHL 0.72, NFL 0.67) | **Confirmed**, but only at season level. Intra-season (R6) it's priced within weeks, so it's only exploitable if the drift is forecast *before* the season |
| E7 | Thin markets (CBB/CFB) stay less efficient than NBA/NFL | MAE/SD gap trend | Gap flat (slope +0.0005/yr). The metric doesn't compare across sports | **Inconclusive** (bad metric; flagged in PREREG v2) |
| E8 | The share of opening error removed by the close rises over time (automation plus market-making) | SBR opens: 2007–14 vs 2015–21 | NBA 0.043→0.095 pts (z=2.3, p=0.02); CBB 0.057→0.078 (p=0.06); CFB/NFL flat | **Partly confirmed** (basketball) |
| E9 | NFL books over-learned the 2019–20 HFA collapse | Home ATS by era | 49.9% (2021–24), 50.7% (2025), 44.0% (2026 YTD) | **Refuted** |
| K1 | Kalshi main-line rungs: YES overpriced, so NO is +EV | 12,349 Bovada-matched rungs | NO −3.1¢ (DISC), −4.1¢ (OOS) per contract | **Refuted** |

## 4. Forward predictions F1–F12 (preregistered here; lane `book_blindspots` tests them as data allows)
Each lists: the prediction, the reason, the test, and what kills it. All are two-sided. Use the PRIMARY 3–5 season window where history exists, with the current season as holdout, BH within each round's family, game clustering, and paper only.
- **F1 Kalshi game lines ≈ Pinnacle mains.** Reason: Kalshi's makers lean on Pinnacle feeds (Covers, Sep 2026). Test: capture Pinnacle ML/spread/total plus the Kalshi mid on ≥150 games; compare log loss. Kill: either side better at 90% CI → report which.
- **F2 The next thing books will price: player minutes/role changes within 1–2 games** (tracking feeds + automation, as E8 found for game lines). Test: NBA props 2023-24 → 2025-26 — the residual (stat − line) after a minutes jump of ≥8 in the previous game should shrink each season. Kill: residual not shrinking.
- **F3 Correlation in same-game combos stays overpriced** (incentive: SGP hold 21%). On Kalshi combos, price ÷ product of leg mids grows with leg count (LIT-H04). Test: RFQ/combos vs leg mids. Kill: markup ≤ 1%/leg.
- **F4 Props stay expensive (vig ≥ 6%) through 2027**, because thin-market cost doesn't fall with data. Test: rerun E1 on every new season of odds_hist / master.db retail quotes. Kill: median prop overround < 5.5%.
- **F5 The props overs-bias persists** (no-vig overstates overs by ≥1 pp every season), because nobody can bet unders at size and recreational over demand sets the split. Test: per season, over hit − no-vig over. Kill: gap within ±0.5 pp in a full season.
- **F6 Stale retail lines (line shopping) persist but shrink in size.** B25: the best price ≥3 pp above consensus wins (+12.5%, n=128 PRIMARY; +5.8% OOS). Test: count and EV per season; forward on master.db retail quotes against Kalshi. Kill: EV ≤ 0 on ≥300 bets.
- **F7 Season-start scoring drift is forecastable from preseason information** (rule changes, pace in preseason games, roster turnover). Test: build a preseason-only drift forecast; bet totals in weeks 1–2 only. Gate: ≥3 seasons × sports PRIMARY, BH. Kill: hit ≤ 52.4%.
- **F8 Thin CBB markets keep a measurable longshot tax** (dogs +250 or more lose 25% vs −15% in mains), but it never beats the vig on the favourite side. Test: B15 each season. Kill: favourite side ROI > 0 at q<0.1 (that would be an edge).
- **F9 Books will not price recording artifacts** (scorekeeper assists/blocks) for years, because no feed tags them. Test: quirky_edges QS forward on assist props. Kill: arena factor adds no OOS value vs the Kalshi mid on ≥150 legs.
- **F10 Kalshi will keep showing FLB at the extremes (<10¢, >90¢)** while the mains don't (GWU 2026; playbook C1.4), because of the fee structure and lottery demand. Test: calibration by price bucket each month. Kill: slope CI includes 1 in all buckets.
- **F11 The one systematic retail-book loser stays the worst** (BetMGM in props), because it copies late. Test: E2 per season. Kill: BetMGM ≈ consensus.
- **F12 Exchange/prediction-market prices will become the benchmark the books copy** (direction reverses by about 2027). Test: in master.db, lead-lag between Kalshi mids and DraftKings/FanDuel/Pinnacle lines (who moves first after news). Kill: books lead Kalshi in ≥60% of moves.

## 5. My bottom line
Books learn whatever is **cheap to know, costly to ignore, and public**. They have learned almost everything about the main markets, which is why 83 preregistered tests found nothing. What's left lives where one of those three legs is missing:
- **Not cheap to know:** recording artifacts, forecast weather, preseason drift.
- **Not costly to ignore:** props and derivatives, which books handle with margin rather than accuracy.
- **Not public yet:** news latency.

On Kalshi the mid already leads the books on props, so the practical edges are (a) maker execution, (b) information that arrives before the makers re-quote, and (c) the few physical or recording factors no feed carries. Trying to out-predict the Kalshi mid with sportsbook prices is the one plan the data clearly kill.
