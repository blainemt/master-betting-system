# Broad sports-betting scan: what actually works across the whole field (2026-11-23 PT)

Scope: Blaine asked for sports betting in general, not just Kalshi. This builds on, and does not repeat,
`../external_models_scan_2026-11-23/EXTERNAL_MODELS.md` (Kalshi microstructure, model repos) and
`../sportsbook_psychology_lit_2026-11-22/LIT_REVIEW.md` (Levitt-style shading, FLB, overs bias, prop margins,
injury-news speed, Kaunitz, Baker & McHale). Where those already covered a finding, it is only referenced here.

Evidence grades: **V** forward / real-money / pre-registered and replicated; **W** walk-forward or out-of-sample;
**B** in-sample / descriptive; **H** claim, interview or marketing. "(abstract)" = only the abstract or a search
snippet of the source was read this session, not the full text.
YouTube transcripts: the box IP is currently blocked by YouTube (`IpBlocked` from youtube-transcript-api on
2uQCuLI2PqU, the Win-Win Voulgaris episode), so pro-bettor material came from written interviews and articles instead.
Prompt-injection check: no hidden AI-agent instructions seen in any page read.

---

## 1. How lines are made and moved

- **The bettors set the line, not the oddsmaker.** Circa's oddsmaker: an opener is "just a jumping off point" for
  pros to "hammer the line out"; books move to "the number that either divides the professional bettors or stops
  them from playing"; other books open close to the first mover because arbitrageurs punish outliers; the
  respected books are "the sportsbooks that take the largest limits and don't ban or limit players based on skill."
  (Circa blog, H but first-hand).
- **Market makers vs retail.** Market makers (Pinnacle, Circa, some offshore) post high limits and use sharp action
  as information. Retail books copy/shade those prices, charge more hold, keep limits low and limit winners
  (Miller & Davidow, *The Logic of Sports Betting* (abstract/secondary); Unabated). Retail derivative lines
  (halves, quarters, team totals, alts, props) are often formula-derived from the main line and can lag main-line
  moves (Miller & Davidow, secondary summaries).
- **Who gets limited is data now, not folklore.** The Massachusetts Gaming Commission asked operators for every
  account's stake factor and CLV: bettors who consistently beat the close had lower stake factors; ~0.64% of
  accounts were limited; 57.6% of limited accounts were cut to 1–24% of the default max; limits rarely moved even
  when CLV changed (MGC memo 2025-09-30 via WagerBench, V-ish regulator data). **Implication for us:** CLV is the
  thing books detect and punish; an exchange (Kalshi) that does not limit is structurally the place to use it.
- **Openers vs closers.** NFL opening and closing lines are close in accuracy; studies range from "no significant
  difference" (arXiv 1211.4000, 2002–11) to a small close advantage (abstract-level). Unabated: CLV is reliable in
  liquid markets (NFL sides Sunday morning) but "doesn't mean anything in props… very few market-making books,"
  and is noisy in early-season college hoops.
- **Steam and reverse line movement.** Spanky (Gadoon Kyrollos) built a fortune first on middling, then on
  "chasing steam" — betting a move at slow books before they copy the market maker — then on models
  (The Ringer, H). Public academic evidence on RLM for bettors is weak: an NFL 2003–14 thesis found 53.1% ATS,
  not significant after juice (Claremont thesis, abstract). Steam is a *latency* edge (being faster than a slow
  quote), not a *signal* edge.
- **Line movement as information.** Moskowitz (J. Finance 2021, W, huge sample): momentum moves lines from open to
  close and then fully reverses by the result (β1 = −βT), i.e. bettors overreact to recent results; value effects
  point the same way but are weak; returns are too small to beat transaction costs at books.

## 2. Closing line value and fair prices

- **CLV definition that matters:** your price × no-vig closing fair probability − 1. The raw ratio overstates
  CLV because the close still contains margin (pinnaccess worked example: raw +2.63% vs fair −0.49%).
- **Buchdahl's long record:** across ~20,000 "Wisdom of the Crowd" bets (soft-book prices longer than
  Pinnacle-implied fair odds), realised yield 3.4% vs expected 4.0% — CLV predicted profit almost one-for-one
  (Pinnacle Odds Dropper interview; football-data.co.uk reports 26,960 picks, 4.90% actual vs 4.13% expected).
  V-grade: published forward over years.
- **Which de-vig method:** Clarke, Kovalchik & Ingram (2017): the **power** method "universally outperforms the
  multiplicative method and outperforms or is comparable to the Shin method"; Shin = additive for two outcomes.
  Štrumbelj (IJF 2014, abstract): Shin beats basic normalisation. Either way, multiplicative is the worst default
  for lopsided markets (it under-removes margin from longshots). We already use power de-vig in several places
  (`gap_scan.py`, `pinnacle_dabble_paper.py`, `engine/news_opp.py`) but `engine/market.py` defaults to
  `proportional` — worth unifying.
- **Caveat (Andrews):** "CLV is a comfort, not a crutch." In thin markets (most props, Kalshi props) the close
  itself is noisy, so CLV must be measured against a *sharp* close (a market-making book's close, or a sharp
  consensus), not against the thin market's own last trade.

## 3. Pro bettor methods (what they actually did)

| Who | Edge source | What transfers to us |
|---|---|---|
| Haralabos Voulgaris (ESPN Playbook profile) | Early: books split full-game NBA totals ~50/50 into halves while close 4th quarters add fouls/timeouts/scoring; plus game-management tendencies of three coaches (Jordan, Sloan, Scott). Books "forever altered" halftime totals once they noticed. Later: possession/lineup simulation. | Derivative markets priced by formula off the main line are where structural mistakes live. Coach-specific end-game behaviour is a real feature. |
| Billy Walters (Covers summary of *Gambler*, secondary) | Per-player point values (QB ≈ a TD; ~60% of players ≈ 0), home field updated (now <1 pt NFL vs historic 2.5–3), key-number valuation (3, then 6/7/14). | Player-value-over-replacement for injuries; hook value on key numbers for alt spreads. |
| Spanky (The Ringer; Power Rank podcast notes) | Middling, steam-chasing, then model positions; college football props and CBB because books "can't keep up" with the volume of lines. | Volume/coverage edges: the most markets per analyst-hour are in college. |
| Rufus Peabody (Unabated "Pie for Dinner") | Top-down: team plays → game-state-adjusted pass/run split from the *spread* → snap %, route %, target share → simulate distributions. "I'm not looking at AJ Brown getting 5.2 catches… I'm looking at what percentage of the pie." Bets **overs early, unders late** because public money pushes overs up near kick. | Our receptions-NO lead should be rebuilt on share-of-pie × game-script plays, and timed late. |
| Captain Jack Andrews (Unabated) | CLV in efficient markets; skepticism of CLV in props. | Measure our CLV only against sharp closes. |
| Ed Miller & Matthew Davidow | Retail books copy market makers, shade, limit; derivative lag. | Look for Kalshi rungs/derivatives that lag the main line. |
| Joseph Buchdahl | Sharp-book consensus as truth; bet soft prices that deviate. | Kalshi vs sharp-book fair price is exactly this strategy, exchange-side. |
| Bill Benter (1994 report, abstract) | Fundamental model + public odds combined in a second-stage logit: c ∝ exp(α·ln f + β·ln p). The blend, not the model alone, made money. | Fit α, β on our own history per sport/market; this is the principled form of "market-anchored blend." |

## 4. Bet sizing and parlays

- **Kelly under uncertainty** (Baker & McHale 2013, abstract): shrink Kelly by k* = s²/(s² + ((b+1)/b)²σ²);
  half-Kelly is optimal when the probability error σ equals the edge. Already noted in LIT_REVIEW F25.
- **Simultaneous bets** (Whitrow 2007, abstract): optimise log growth jointly by simulation; for few bets, stakes ≈
  proportional to standalone Kelly; shrink as total exposure approaches bankroll.
- **How many legs is rational?** Whelan, "The Parlay Puzzle" (May 2026, opened): even *with* an edge, CRRA
  expected utility is maximised by singles when per-leg p < 1/3 and by at most 2 legs for 1/3 < p < 1/2; this is
  "largely independent of risk aversion and edge size." NJ data: parlays 32% of stakes but 65% of book profit
  (2025). Solving his small-edge threshold equation (2N+1)p^(N+1) − (N+1)²p + N² = 0 (eq. A.26) on the box gives
  the per-leg probability needed before adding leg N+1 is better than stopping at N:
  2→3: 0.525, 3→4: 0.633, 4→5: 0.701, **5→6: 0.748**, 6→7: 0.782, 7→8: 0.808, 8→9: 0.829.
  Our legs sit at ~75–85% true probability, so theory says ~5–7 legs max for independent equal legs — which lines
  up with our own finding that ≤5-leg cross-game combos fill near posted multiples while giant combos fill at ~28%.
  (Assumes independent legs, equal p and optimal stake; our $1 fixed-stake tickets are a different objective —
  test, don't assume.)
- **SGP margins:** Huddle (a supplier) reported a 35% margin on SGPs in May 2025 vs 18% on micro-markets; a 2022
  UNLV figure of ~30% SGP hold is cited secondhand (WagerWire). SGPs are the most expensive product in the industry.
- **DFS pick'em breakeven (verified on the box):** PrizePicks 2-pick power 3x needs 57.7% per leg; 6-pick flex
  (25x/2x/0.4x) needs 54.2% per leg; Underdog 6-flex reported ~53.8%. Fixed payouts mean the edge is only where
  the pick'em line differs from a sharp book's de-vigged probability.
- **Teasers / key numbers:** NFL margins since 2015: 3 = 14.8%, 7 = 8.7%, 6 = 7.0%, 14 = 5.1%; push rate at a
  closing −3 = 10.6%, −7 = 7.3% (Parity Odds, nflverse counts). Wong teasers: only profitable *after* the 2015 PAT
  rule; two-underdog legs (+1.5/+2.5 → +7.5/+8.5) won 77.6% since 2015 vs 74.5% needed at −125; favourite legs
  68.3% since 2021 (below breakeven); underdog legs in totals ≥50 only 68.9% (n=61) (vigged.com, B with eras).
  Lesson: edges from game-structure (key numbers) are real but price-sensitive — 10 cents of juice kills them.

## 5. Known biases: which survived and which died

| Bias | Evidence | Status |
|---|---|---|
| Books shade toward favourites/home (Levitt 2004, abstract) | Books don't balance; skewing raises margin 20–30% | Real but mostly a *tax*, not an edge for us (covered in LIT_REVIEW F1). |
| Over bias in totals (Paul & Weinbach, abstract) | Share of money on over rises with total (NFL ~55% at 31 → 76% at 55); unders won more at the highest totals | Old; partly arbitraged (LIT_REVIEW F15). Still useful as the reason books shade high totals. |
| Totals less efficient than sides (Kain & Logan 2014, abstract-plus) | Spread is an accurate predictor of margin; over/under a "poor predictor of the sum" across NFL/NBA/CFB/CBB 2004–10 | Not tested recently; directly testable on our data. |
| Strong NFL wind (Fourth & Value FV-2026-04, **pre-registered, two decades, BH-corrected**) | ≥15 mph: games ~3 pts lower, closing total only ~1 pt lower; unders 56.8% (2006–15) and 55.9% (2016–25), +8.0% at closing prices | **Survived.** The single cleanest situational edge found. |
| NBA last two weeks of regular season overs (FV-2026-04) | 54.1% in 2016–25 but 50.0% the decade before | Unstable; treat as a motivation/tanking hypothesis, not a rule. |
| MLB day-after-night / getaway day unders (FV-2026-04) | ~52.5%, failed in 2026 | Dead / marginal. |
| Back-to-backs, rest (FV-2026-04; FV-2026-05; others) | Priced in closing totals and spreads; adds +0.0009 nats to a pace model | **Dead** for game lines. (Still matters for player *minutes*.) |
| Referees/umpires (FV-2026-04) | Crews with under history in one decade show no tendency in the next | **Dead** as a standalone. |
| Player vs opponent history, home/away splits (FV-2026-03, FV-2026-05) | Add nothing once form and minutes are known | **Dead.** Stop using BvP-style features. |
| West-coast night-game circadian edge (Smith 1997; 2013 update 70–36 ATS) | 2025 Am. J. Epidemiology exact-method replication found results compatible with null (abstract) | **Dead** / never real. |
| NHL reverse FLB (Woodland & Woodland 2011, abstract) | Disappeared after the first three seasons of their sample | **Dead.** |
| Moskowitz momentum | Line overreacts open→close, reverses by result | Real but < costs at books; on an exchange with maker pricing it may be capturable. |
| Regime-change lag (Deutscher, Winkelmann & Ötting, Bundesliga ghost games) | Books didn't reprice vanished home advantage; ~15% ROI away bets; adjustment took ~10–23 matchdays | **Pattern survives as a principle:** markets lag *structural* changes (rule changes, new coach/QB, new pitch clock, ABS in MLB 2026). |
| KenPom preseason weight | Without the preseason prior, early over/under-achievers are badly mis-rated (teams that over-performed drop 23 spots vs 1 with prior) | Use priors. Preseason ≈ 2–3 games of weight by late Dec and should arguably never fully expire. |

## 6. Sport-specific modelling best practice

- **NBA:** minutes first. F&V nba-v1.0: minutes × per-minute rates with a gamma–Poisson minutes mixture beat
  per-game averages in every stat (+0.079 nats/appearance for points), but DraftKings game lines beat the model
  (+0.0367 nats) and the optimal blend gave the model only 5% weight on moneylines, 0% on spreads/totals.
  Voulgaris: half/quarter allocation and end-game fouling.
- **NFL:** offensive EPA/play is more stable season-to-season than defensive (~.45 vs ~.35, secondary source);
  passing more stable than rushing. Spread → normal margin with SD ≈ 13.86 (Stern 1991) for win prob, but the
  margin pmf is lumpy (3/7) so alt spreads need the empirical pmf, not a normal. Props: Peabody's pie.
- **NHL:** single-season goalie GSAx/60 barely repeats (r ≈ 0.14) while team expected save % is stable (~0.63)
  (Beyond the Metric, secondary). Shrink goalies hard; model shot quality allowed by the team. Market moves on
  *unexpected* starters only. F&V: blend weight 0.10 on model, 0.90 market across 5,112 NHL lines.
- **College (CFB/CBB):** sparse, noisy data → strong priors (returning production is >2/3 of preseason SP+;
  priors phased out after ~7 games in SP+; KenPom keeps them). Biggest coverage-vs-attention gap is in small
  conferences and early season — but CLV there is least trustworthy.
- **MLB (later):** officials don't persist; day-after-night edges are gone; structural rule changes (pitch clock
  2023, ABS challenge 2026) are where the regime-lag principle says to look first.

## 7. Failure modes

- **Overfitting & multiple testing.** F&V tested 60 situations: most "explain" scoring and are already in the
  close; only 4 cleared breakeven after BH correction and two-decade replication. That ratio (~7%) is the base
  rate to expect for any idea list, including ours.
- **Survivorship in touts.** Public records with real forward CLV are rare (Buchdahl is the exception).
- **Getting limited.** Winning = limited at retail books (MGC data). Exchanges and market makers are the only
  scalable venues.
- **Market beats model on game lines.** Every serious public model we have read (F&V NBA and NHL, our own NFL
  game lines) loses to the de-vigged sharp close on sides/totals; the profitable designs use the market as the
  prior and look for *specific* residual errors (Benter, Hubáček decorrelation, Buchdahl).

---

## 8. Sources table

| # | Source | URL | Grade | Used for |
|---|---|---|---|---|
| 1 | Circa Sports, "How Lines Are Set: An Oddsmaker's Perspective" (2019) | https://www.circasports.com/blog/from-the-oddsmakers-setting-lines | H (first-hand) | Line origination, who sets lines |
| 2 | Unabated, "Getting Precise About Closing Line Value" (Jul 2026) | https://unabated.com/post/getting-precise-about-closing-line-value | H | CLV method, props CLV caveat |
| 3 | Unabated, "Pie For Dinner: Rufus Peabody's NFL Player Prop Process" | https://unabated.com/post/pie-for-dinner-rufus-peabodys-nfl-player-prop-process | H | Usage-share prop process; overs early, unders late |
| 4 | WagerBench summary of Massachusetts Gaming Commission limit data (memo 2025-09-30) | https://wagerbench.com/research/massachusetts-sportsbook-limits-data/ | V (regulator data, secondary write-up) | Who gets limited |
| 5 | Pinnaccess CLV calculator page (Pinnacle Betting Resources methods) | https://www.pinnaccess.com/sharp-betting/closing-line-value/ | method | CLV formula, raw vs fair |
| 6 | Buchdahl interview, Pinnacle Odds Dropper (Dec 2024) | https://www.pinnacleoddsdropper.com/blog/closing-line-value--clv-demystified-by-expert-joseph-buchdahl | V | 20k bets, 3.4% vs 4.0% expected |
| 7 | Buchdahl, Wisdom of the Crowd results (football-data.co.uk) | https://football-data.co.uk/blog/wisdom_of_crowd_betting_system_closing_odds.php | V (abstract) | 26,960 picks, 4.90% vs 4.13% |
| 8 | Clarke, Kovalchik & Ingram, "Adjusting Bookmaker's Odds to Allow for Overround" (AJSS 2017) | https://doi.org/10.11648/j.ajss.20170506.12 | W | Power de-vig best |
| 9 | Štrumbelj, "On determining probability forecasts from betting odds" (IJF 2014) | https://www.researchgate.net/publication/264349990_On_determining_probability_forecasts_from_betting_odds | W (abstract) | Shin > normalisation |
| 10 | Moskowitz, "Asset Pricing and Sports Betting" (J. Finance 2021) | https://onlinelibrary.wiley.com/doi/10.1111/jofi.13082 ; PDF https://conference.nber.org/confer/2017/BFs17/Moskowitz.pdf | W | Momentum overreaction open→close |
| 11 | Kain & Logan, "Are Sports Betting Markets Prediction Markets?" (JSE 2014) | https://www.asc.ohio-state.edu/logan.155/pdf/JSE_2014.pdf | B | Totals less predictive than spreads |
| 12 | Hubáček, Šourek & Železný, "Exploiting sports-betting market using machine learning" (IJF 2019) | http://ida.felk.cvut.cz/zelezny/pubs/ijf.2019.pdf | W | Decorrelation from bookmaker |
| 13 | Benter, "Computer Based Horse Race Handicapping and Wagering Systems" (1994) | https://datagolf.com/static/blogs/benter_paper.pdf | V-ish (abstract) | Model + market second-stage logit |
| 14 | Levitt, "Why are gambling markets organised so differently…" (EJ 2004) | http://pricetheory.uchicago.edu/levitt/Papers/LevittWhyAreGamblingMarkets2004.pdf | B (abstract) | Books take positions |
| 15 | Paul & Weinbach, NFL/NBA totals bias (JPM / IJSF) | https://www.ubplj.org/index.php/jpm/article/download/429/461 | B (abstract) | Overs share rises with total |
| 16 | Whelan, "The Parlay Puzzle: Expected Utility and Multi-Leg Betting" (May 2026) | https://www.karlwhelan.com/Papers/Parlays.pdf | theory + NJ data | Leg-count thresholds |
| 17 | Whitrow, "Algorithms for optimal allocation of bets on many simultaneous events" (JRSS-C 2007) | https://rss.onlinelibrary.wiley.com/doi/abs/10.1111/j.1467-9876.2007.00594.x | theory (abstract) | Simultaneous Kelly |
| 18 | Baker & McHale, "Optimal Betting Under Parameter Uncertainty" (Decision Analysis 2013) | https://pubsonline.informs.org/doi/10.1287/deca.2013.0271 | theory (abstract) | Shrunk Kelly |
| 19 | Huddle, May 2025 margin data | https://huddle.tech/whats-driving-profits-in-sports-betting-may-margin-data-highlights-sgp-micros/ | B (supplier) | SGP margin 35% |
| 20 | Parity Odds, "NFL key numbers" (nflverse counts, 2015–2026) | https://parityodds.com/research/nfl-key-numbers | B (counts) | Margin and push frequencies |
| 21 | vigged, "Do Wong teasers still work?" (Oct 2026) | https://vigged.com/learn/wong-teaser-results | B (eras) | Teaser history |
| 22 | Fourth & Value FV-2026-04, "What Makes Games Go Under?" (Oct 2026) | https://fourthandvalue.com/research/low-scoring-games-situational-factors.html | W/V (pre-registered, BH, two-decade) | Wind, rest, refs, MLB schedule |
| 23 | Fourth & Value FV-2026-05, NBA forecasting and market pricing (Oct 2026) | https://fourthandvalue.com/research/nba-forecasting-and-market-pricing.html | W | Minutes-first; market beats model; blend 5% |
| 24 | Fourth & Value research index (FV-2026-02 NHL, FV-2026-03 splits) | https://fourthandvalue.com/research/ | W | Splits don't help; NHL blend |
| 25 | Fourth & Value daily process (NHL blend 0.10 from 5,112 lines) | https://fourthandvalue.com/research/daily-process.html | W (search snippet) | Model weight vs market |
| 26 | Deutscher, Winkelmann & Ötting, Bundesliga ghost games (Applied Econ 2021) | https://arxiv.org/abs/2008.05417 | B | Regime-change lag, ~15% ROI |
| 27 | Pomeroy, "Preseason ratings: Why weight?" | https://kenpom.com/blog/preseason-ratings-why-weight/ | B | Priors in sparse sports |
| 28 | ESPN Playbook, "Meet the world's top NBA gambler" (Voulgaris) | https://www.espn.com/blog/playbook/dollars/post/_/id/2935/meet-the-worlds-top-nba-gambler | H | Halftime total split edge, coach tendencies |
| 29 | The Ringer, "Requiem for a Sports Bettor" (Spanky, 2019) | https://www.theringer.com/2019/06/05/gambling/sports-betting-bettors-sharps-kicked-out-spanky-william-hill-new-jersey | H | Middling, steam, limits |
| 30 | The Power Rank podcast, Spanky on betting in 2025 (episode notes) | https://thepowerrank.com/2025/06/10/podcast-spanky-on-sports-betting-in-2025/ | H (notes only) | CFB props, markets big groups bet |
| 31 | Covers, Billy Walters' football method (summary of *Gambler*) | https://www.covers.com/guides/betting-tips-from-pro-sports-bettor-billy-walters | H (secondary) | Player values, HFA, key numbers |
| 32 | Smith et al. 1997 circadian NFL; 2025 AJE replication | https://doi.org/10.1093/sleep/20.5.362 ; https://academic.oup.com/aje/article/194/9/2499/8158079 | B / replication (abstract; AJE fetch timed out) | Dead circadian edge |
| 33 | Woodland & Woodland 2011, NHL reverse FLB | https://journals.sagepub.com/doi/10.1177/1527002510368792 | B (abstract) | Dead NHL bias |
| 34 | Claremont thesis, Reverse line movements in NFL | https://scholarship.claremont.edu/cmc_theses/1007 | B (abstract) | RLM not significant after juice |
| 35 | Stern 1991, "On the Probability of Winning a Football Game" | https://doi.org/10.1080/00031305.1991.10475798 | B (abstract) | Margin SD 13.86 |
| 36 | Beyond the Metric, "The GSAx Paradox" | https://beyondthemetric.ca/the-gsax-paradox/ | B (search snippet) | Goalie repeatability |
| 37 | PrizePicks payouts (help centre) + box calculation | https://www.prizepicks.com/help-center/payouts | rules | Pick'em breakeven |
| 38 | Miller & Davidow, *The Logic of Sports Betting* (book review) | https://philoonbooks.wordpress.com/2025/08/28/the-logic-of-sports-betting-by-ed-miller-and-matthew-davidow/ | H (secondary) | Retail copy/shade, derivative lag |
| 39 | ESPN SP+ returning production (2026) | https://espn.com/college-football/story/_/id/48259759/college-football-returning-production-2026-notre-dame-texas | B (search snippet) | CFB priors |

Not used: SEO-style "studies" sites whose methods could not be checked (several back-to-back and RLM pages); a
2026 YouTube transcript pull was blocked by YouTube for the box IP.

---

## 9. Ranked testable ideas (15)

Each idea must be pre-registered (hypothesis, metric, sample, stop date) before outcomes are seen, scored on
held-out games, and counted against the multiple-testing budget (BH across the batch). "Both directions" = what
we would conclude if it comes out the other way.

1. **Benter second-stage blend per sport × market.**
   H: c ∝ exp(α ln p_model + β ln p_market) beats both inputs on held-out log loss for NFL props, NHL goals, CBB
   sides. Other direction: α ≈ 0 means our model adds nothing beyond price → stop betting that market, not tweak it.
   Data: our logged model probs + pregame Kalshi mids/sportsbook no-vig at the same timestamp, settled outcomes.
   Test: fit α, β on games before date D, freeze, score after D; also report bets where blend > ask + fee.
2. **Sharp-close CLV for every Kalshi leg.**
   H: legs with positive CLV vs the sharp-book de-vigged close (power method) have higher realised ROI than legs
   with negative CLV. Other direction: no relation → our props CLV is noise (Andrews) and we must rely on outcome
   calibration only. Data: placement price, Kalshi last pregame mid, sportsbook close for the same line.
   Test: forward from today, split by CLV sign, bootstrap the ROI difference; ~300 legs.
3. **Leg-count cap from Whelan thresholds.**
   H: for our tickets, the realised log-growth per $ is maximised near the leg count where calibrated per-leg p
   crosses the threshold (≈5 legs at p≈0.75, ≈7 at p≈0.80). Other direction: longer tickets do better → our legs
   are positively correlated or the fill multiple is generous. Data: all combo tickets with calibrated leg probs,
   fill multiple, outcome. Test: simulate equivalent tickets at N=3..10 on the held-out Nov 29–Dec 21 slate,
   compare to actual; decide cap before the slate.
4. **NFL wind ≥15 mph → passing/receiving and team-total NO.**
   H: F&V's game-total under-reaction (≈2 pts residual) carries into Kalshi team totals and pass/rec-yard rungs.
   Other direction: Kalshi prices wind fully → drop it. Data: forecast wind at kick (nflverse/weather API, captured
   pregame), Kalshi prices. Test: pre-registered from Dec 1; small n so pool across seasons using nflverse
   historical props if available; otherwise accumulate.
5. **Usage-pie receptions model (Peabody).**
   H: rebuilding receptions as team plays (from spread/total) × pass rate by expected game state × target share
   beats our current receptions model on held-out log loss, and improves the receptions-NO 15–40¢ lead.
   Other direction: no gain → the R134 edge is coming from market pricing, not our projection. Data: nflverse
   participation/target shares, closing spreads/totals. Test: walk-forward weekly 2023–25, then live alongside R134
   (do not alter R134 itself).
6. **Timing: overs early, unders late.**
   H: Kalshi NO (under) prices on props drift up (cheaper NO) into kickoff and YES drifts the other way.
   Other direction: no drift or the opposite → place NO legs early. Data: the recorder's quote history (read-only).
   Test: for each prop, compare NO ask at T−24h, T−6h, T−1h vs settlement; preregister the time slices.
7. **Derivative lag (Voulgaris / Miller-Davidow).**
   H: Kalshi team totals and alt rungs are slow to update after the main spread/total moves at sharp books; the
   lagging rung has positive EV vs the sharp-implied fair price for N minutes. Other direction: no lag → skip.
   Data: sportsbook main-line snapshots + Kalshi rung quotes (recorder). Test: event study around main-line moves
   ≥1 pt; measure Kalshi rung change and settlement-vs-price; pregame only.
8. **Totals less efficient than sides (Kain & Logan) on Kalshi.**
   H: our model's log-loss gap to market is smaller (or reversed) on totals/team totals than on spreads/ML.
   Other direction: equal → no market-type preference. Data: our model and market probs on both. Test: paired
   comparison on held-out games by market type.
9. **Key-number-aware alt spreads.**
   H: Kalshi alt-spread rungs at ±2.5/3.5 and ±6.5/7.5 are priced from a smooth distribution and under-price the
   value of crossing 3 and 7 (Parity push data). Other direction: correctly priced → drop. Data: Kalshi NFL spread
   rung ladder + empirical post-2015 margin pmf conditioned on spread. Test: compute fair rung probabilities from
   the pmf (fit on 2015–2023), score 2024–26 rung prices vs outcome.
10. **Momentum overreaction (Moskowitz) on Kalshi game lines.**
    H: teams coming off big wins (or covers) see open→close moves that reverse at the result; fading the move
    pays on an exchange where makers pay little cost. Other direction: no reversal → recency is priced. Data:
    first and last pregame Kalshi prices, previous-game margins. Test: pre-register lags 1 and 4; hold out the
    second half of the season.
11. **Regime-change lag scanner.**
    H: after structural changes (new starting QB, new head coach, mid-season coordinator change, NBA rule
    enforcement change), market-vs-outcome residuals are biased for the first k games. Other direction: none →
    market adapts instantly. Data: event list (manual + nflverse depth charts), closing lines. Test: residual of
    result vs close for games 1–4 after change vs matched controls; out-of-sample by season.
12. **Hard shrink for goalies, priors for college.**
    H: replacing raw recent goalie save% with a heavily shrunk GSAx (r≈0.14 repeatability) improves NHL goal/total
    calibration; keeping a preseason prior worth ~2–3 games all season improves CBB/CFB calibration. Other
    direction: no gain → current weights fine. Test: walk-forward log loss by month.
13. **Hubáček decorrelation penalty.**
    H: training with loss − c·(p − p_market)² for c in {0.2, 0.4, 0.6} raises the share of bets with positive
    edge after fee without lowering held-out log loss much. Other direction: ROI falls → our current market
    correlation is fine. Test: train before D, select c on a validation block, score once after D.
14. **Kill dead features.**
    H (two-sided): removing player-vs-opponent history, home/away splits and back-to-back flags from player-prop
    features does not hurt held-out log loss (F&V finds they add nothing). If removing them *hurts*, they stay.
    Cheap, reduces overfitting surface.
15. **Late-season motivation as totals/props factor.**
    H: NBA final-two-week overs (54.1% in 2016–25, 50.0% before) and NFL meaningless-game props are mis-priced
    when one team is eliminated/locked in. Other direction: no effect → priced. Test: pre-register before the last
    two weeks of each season; this year only as forward paper.

### What is new vs what we already do

- **Already doing:** power de-vig in several modules; Kelly/fractional Kelly; market-anchored blend (queued, not
  yet in Benter form); decorrelation is mentioned in `research/library/MODELING_METHODS.md`; ≤5-leg cap idea
  (queued from the last scan); receptions NO forward test (R134).
- **Genuinely new here:** Whelan leg-count thresholds giving a theoretical basis for the cap; Benter-form blend
  with fitted α/β per market; Peabody's usage-pie rebuild and late-timing for NO legs; derivative-lag event study;
  key-number pmf pricing of Kalshi alt-spread rungs; Moskowitz momentum fade on an exchange; regime-change lag
  scanner; the F&V "dead features" list (splits, rest, refs) as a pruning step; wind ≥15 mph with a
  pre-registered two-decade result; MGC data showing CLV is exactly what retail books punish, which makes Kalshi
  the right venue; `engine/market.py` still defaults to proportional de-vig.
