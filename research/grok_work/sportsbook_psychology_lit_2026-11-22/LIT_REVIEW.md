# Sportsbook mind + betting psychology: literature review and extrapolated hypotheses
Written Sun Nov 22 2026, ~10:25 PM to 11:30 PM PT, for Blaine ("read research papers and get in the mind of sportsbooks and how to beat them … human betting psychology … extrapolate on that too").
Follows research/codex_buckwild_2026-11-17/IDEA_ENGINE.md (SCIENTIFIC METHOD, EXTRAPOLATION and ACCURACY rules). Paper only: no orders, no RFQs. Live DBs were not touched. The quick tests read only the existing leg files in edge_hunt_2026-11-22/.

## How to read this
- **Source tiers.** [P] = peer-reviewed or academic working paper (SSRN, arXiv, NBER, CEPR). [R] = regulator data. [Pr] = practitioner or vendor research, which is lower confidence: often unreviewed, sometimes self-promotional, and some read like automated reports.
- **Opened = what I read.** "full text" means I downloaded and read the PDF or page. "abstract" means I read only the abstract, index page or search-engine extract. Abstract-level claims are marked, and nothing is cited that I didn't open.
- **Recency.** "Holds recently?" uses the newest evidence I found.
- **Hypotheses.** H-ids are new and are copied into IDEAS_BANK.md. Every one is two-sided: the mechanism for each direction is written out and the direction is not assumed.
- **Shared preregistration template (applies to every H below unless overridden):**
  - Unit: one pregame leg (the last Kalshi quote 6h or less before start, the injury recheck done) or one RFQ combo.
  - Metric: hit − cost, with cost = ask + 0.07·P·(1−P). For combos, the realized payoff vs the filled price.
  - Test: two-sided, cluster bootstrap by game, 95% CI.
  - Multiple testing: Benjamini–Hochberg at q = 0.10 across the whole H-family tested in a round.
  - Held-out data: discovery on data captured before the prereg timestamp, confirmation only on games after it. No peeking.
  - Pass (promotion) bar: at least 200 legs and 3 slates in the forward window, positive ROI at real fills, and a lower bound above 0 after fees.
  - Controls where relevant: game total, spread, pace, role or usage, dome/outdoor, home/away, rung distance from the main line.
  - Nulls are logged in FEATURE_LOG.md.

## Prompt-injection check
I watched for hidden agent instructions on every page I fetched and saw none. No rotobot.ai or firecrawl.dev pages were fetched.

---
## A. How books set and move lines

### F1. Bookmakers don't balance action. They shade lines toward bettor biases and take positions. [P]
- **Source:** Levitt (2004), *Economic Journal*, "Why are gambling markets organised so differently from financial markets?" http://pricetheory.uchicago.edu/levitt/Papers/LevittWhyAreGamblingMarkets2004.pdf (full-text extract opened via search, plus the SSRN abstract https://papers.ssrn.com/sol3/papers.cfm?abstract_id=526824).
- **Sport and data:** NFL, about 20,000 wagers from 285 bettors.
- **Effect:**
  - In almost half of games, at least two-thirds of bets fell on one side.
  - When the home team was an underdog, about two-thirds of bets were on the visitor.
  - Books earned more by setting prices that deviate from the market-clearing price.
- **Holds recently?** Partly. Paul & Weinbach (2011, *Applied Economics Letters*, https://ideas.repec.org/a/taf/apeclt/v18y2011i2p193-197.html, abstract) confirmed it with real sportsbook dollar shares:
  - Big favourites, road favourites and overs on high totals draw much larger shares of bets.
  - Fading the public was profitable on NFL spreads but not on totals.
- **Our setting:** Kalshi is an exchange, so no bookmaker shades prices there. The analogue is maker bots skewing quotes toward retail flow (YES/over taker demand).
- **Hypotheses:**
  - H-LIT-01 (direction open): on Kalshi NFL/NBA props, the side retail takers favour (YES/over on stars) shows a residual (hit − mid) different from 0.
    - (a) Retail over-demand pushes YES above fair, so NO is underpriced.
    - (b) Maker bots already over-correct, so YES is cheap.
    - Test: mean hit − mid on YES, stratified by player popularity (proxy: rung volume or open interest).
  - H-LIT-02: the residual on game-line YES for road favourites differs from home favourites.
    - (a) Public road-favourite bias makes road favourites overpriced.
    - (b) Sharp makers price off the sharp books and remove it.
  - H-LIT-03: on Dabble More/Less, the Less side of high-profile players (prime time, stars) has a model − Dabble-implied gap different from that of low-profile players.
    - (a) The fixed-payout pick'em book shades popular Mores.
    - (b) Dabble lines are copied from sharp books and are unbiased.

### F2. Prop markets have no "sharp book". Lines come from shared suppliers, limits are low, and some books over-move on action. [Pr]
- **Source:** Establish The Run (2023), "Understanding the Current Ecosystem of NFL Player Props", https://establishtherun.com/understanding-the-current-ecosystem-of-nfl-player-props/ (full text).
- **Sport:** NFL.
- **Effect (qualitative):**
  - Pinnacle, Circa and Betcris post props late and at low limits.
  - DraftKings, Caesars and BetMGM take their prop numbers from the same source. FanDuel originates its own.
  - Caesars moves very aggressively on action, so fading an initial move can pay.
- **Holds recently?** OpenSlate's 2026 explainer (https://openslate.tech/learn/how-sportsbooks-set-prop-lines, abstract via search) says the same.
- **Hypotheses:**
  - H-LIT-04: when the Kalshi rung-implied median (interpolated from the ladder) disagrees with the sportsbook prop consensus by k or more yards or receptions, Kalshi's settlement error differs from the consensus's.
    - (a) Kalshi makers copy the same supplier, so there is no gap.
    - (b) Kalshi makers lag the books, so following the book wins.
    - (c) Books carry over-bias shading, so Kalshi is closer to the truth.
  - H-LIT-05: after a big one-book prop move (Caesars or FanDuel), the moved book's price is either over-corrected (fade it) or under-corrected (follow it). Test against the Kalshi rung at the same strike, about 30 to 90 minutes later.
  - H-LIT-06: rungs far from any book line (Kalshi-only alt rungs) are less calibrated than rungs at a book strike, in either direction. There is no outside anchor, so maker models dominate.

### F3. Closing-line value tracks long-run yield about one for one. [Pr]
- **Source:** Football-Data (2016), "The Efficiency of the Pinnacle.com Closing Line", https://football-data.co.uk/blog/pinnacle_efficiency.php (full text).
- **Sport and data:** soccer, 87,960 odds pairs from 2012–16.
- **Effect:**
  - The ratio of the taken price to the closing price predicts realized yield with a slope of about 1.00.
  - Expected yield runs a few points above actual, which is the margin.
- **Holds recently?** No newer peer-reviewed replication found. It is the industry standard.
- **Hypotheses:**
  - H-LIT-07: for our paper/real legs, Kalshi CLV (last pregame mid minus our entry, as P) predicts realized hit − cost with slope 1.
    - A slope below 1 means Kalshi's close is noisy and CLV is a weak skill test.
    - A slope above 1 means late information isn't fully in the close.
  - H-LIT-08: the early (T−24h) vs close (T−10m) Kalshi rung move predicts the outcome beyond the close. Positive means momentum or underreaction. Negative means Moskowitz-style overreaction.
  - H-LIT-09: in combos, the sum of leg CLVs predicts combo realized ROI better than the combo price alone, in either direction. A test of whether combo makers update to leg closes.

### F4. Soft books can be beaten with consensus prices, but winners get limited. [P]
- **Source:** Kaunitz, Zhong & Kreiner (2017), arXiv 1710.02824, https://arxiv.org/pdf/1710.02824 (full text downloaded; abstract and limits section read).
- **Sport:** soccer.
- **Effect:**
  - Betting where soft-book odds exceed the de-vigged consensus was profitable.
  - Accounts were then restricted.
- **Holds recently?** Yes as practice. Kalshi doesn't limit by account, but RFQ makers can decline.
- **Hypotheses:**
  - H-LIT-10: Kalshi rungs whose price diverges from the cross-book de-vigged consensus at the same strike by 3 points or more are mispriced, in either direction.
    - Moneydawg 2026 found disagreement bets break even at EV ≥ 0 and +16.9% ± 20.3% at EV ≥ 5%, which is noise.
    - Run it on our odds_hist and game_lines data, with leave-one-week-out.
  - H-LIT-11: Dabble lines that deviate from the consensus by 1 or more units are not randomly wrong: the Less side wins more or less often than the consensus implies.
  - H-LIT-12: RFQ makers' combo quotes degrade (wider, or more declines) for requesters after winning streaks. This is an execution-risk hypothesis: track fill rate by our cumulative P&L. Either direction is possible, since bots may not track identity.

### F5. Margin structure: parlays are where books make their money. [R][Pr]
- **Source:** state regulator data compiled by Gamblingcore (2026), https://gamblingcore.com/betting-education/how-much-sportsbooks-keep/ (full-text extract opened via search).
  - New Jersey 2025: parlays held 19.2% vs 3.8–6.2% on straight bets. Parlays were 32% of handle but 65% of book win.
  - Maryland FY2026: parlays held 20.2% vs 6.0%.
- **SGP correlation tax:** BidCanvas, https://bidcanvas.com/research/same-game-parlay-margins (abstract via search), says SGP payouts are cut 20–35% vs independence. It reports that a 3-leg correlated NFL SGP hits 20.4% vs 15.7% under independence, and Illinois parlay hold of FanDuel 21.28% vs DraftKings 15.14%. [Pr, low confidence]
- **Holds recently?** Yes. The 2025–26 numbers are rising.
- **Hypotheses:**
  - H-LIT-13: our Kalshi combo haircut (fill vs product of leg asks) differs by sharing structure: all-different-games vs same-game.
    - (a) Same-game is taxed more, as at the books.
    - (b) Kalshi makers under-tax correlation (only one correlation-aware maker; see F11), so same-game positively correlated NO pairs are underpriced.
  - H-LIT-14: the realized joint hit rate of same-game NO-NO pairs vs the product of marginals (lift) differs by pair type (QB yards × WR yards, RB rush × team total, etc.).
    - The lift could exceed the lift the combo price implies, which makes the ticket safer than priced, or fall short of it.
  - H-LIT-15: haircut per leg falls or rises with leg count. Oddpool saw no spread widening from 2 to 5 legs, so per-leg tax could shrink with more legs.

### F6. De-vigged sportsbook prices are well calibrated, but margin is loaded onto longshots, and the tilt is twice as large in player props. [P-working paper]
- **Source:** Glush (2026), "Well Calibrated, Unevenly Priced", https://betbetter.world/research/well-calibrated-unevenly-priced.pdf (full text).
- **Sports and data:** five sports, 18,238 two-way markets from Nov 2024 to Jul 2026.
- **Effect:**
  - Every decile falls within about 2 points of the de-vigged price.
  - With multiplicative de-vig, sides under 50% overperform by 1–2 points and favourites underperform.
  - Props reach about ±5 points in the 30–40% and 60–70% bands. Prop margin is 7.93% vs 4.77% for head-to-head.
- **Holds recently?** Yes (2024–26).
- **Our setting:** if we de-vig book props multiplicatively to build "fair" prices for Kalshi NO legs, we overstate the favourite's probability. For our 90–98c NO legs that biases us toward overrating NO.
- **Hypotheses:**
  - H-LIT-16: on our odds_hist book props, power or Shin de-vig beats multiplicative de-vig in log-loss at the tails (≥85% side). The direction of the residual must be estimated, not assumed.
  - H-LIT-17: our edge estimates for NO 90–98c legs shrink, or flip, when the book reference uses tail-aware de-vig. Count how many past "edges" survive.
  - H-LIT-18: Dabble's fixed payout implies a flat margin per pick. Because books load margin on longshot overs, Dabble Less legs on longshot-type rungs (high lines) are relatively cheaper than More, or not. Test: hit rate vs the book-de-vig probability by line height.

---
## B. Prediction-market microstructure

### F7. Kalshi overall: strong favourite–longshot bias. Takers lose far more than makers. [P]
- **Source:** Bürgi, Deng & Whelan (2025/Jan 2026), "Makers and Takers: The Economics of the Kalshi Prediction Market", CEPR DP20631, https://www.karlwhelan.com/Papers/Kalshi.pdf (full text), plus the summary https://www.karlwhelan.com/sports-betting-kalshi-prediction-market/.
- **Data:** 313,972 prices, 2021 to Apr 2025, volume ≥ $1k.
- **Effect:**
  - Contracts at 10c or less lose over 60% after fees.
  - Contracts above 70c earn small, statistically significant positive returns. The paper's example: a 95c contract wins 98%, a +3.1% pre-fee return.
  - Pre-fee profit regression in cents: −1.736 + 0.034·price, which implies about +1.5c at 95c before fees.
  - Makers average −9.64% vs Takers −31.46%. Makers buying at ≥50c earn +2.6%.
  - The bias is not smaller in high-volume markets. It weakens in 2025.
- **Caveat:** results "not sensitive to excluding sports", but the sample is mostly non-sports and ends Apr 2025.
- **Holds recently?** For sports specifically, see F8: mostly no.
- **Hypotheses:**
  - H-LIT-19 (maker vs taker, paper only): a resting NO limit order 1–2c inside the ask on 90–98c rungs, if filled, earns more than taking. It could also earn less through adverse selection, since we get filled when news hits.
    - Measure: simulated fills from snapshot touch sequences (the NO bid/ask walking through our price), graded vs settlement.
  - H-LIT-20: within Kalshi sports, the FLB slope differs by time to start (T−24h vs T−1h vs T−10m). Whelan found prices get more accurate toward close, which predicts a smaller bias near tip.
  - H-LIT-21: within our NO 90–98c band, the residual differs by contract family:
    - "Exclusive numerical" ladders: Whelan's ψ is smallest there.
    - Single binary props: ψ is largest there.

### F8. Kalshi sports pregame: well calibrated, with almost no FLB. [Pr ×3]
- **ContractTax (2026)**, https://www.contracttax.com/calibration/sports (full text):
  - 25,476 settled sports markets, priced about a day before.
  - 90–99c band settled 94.7% vs 95% (−0.3 points). Over 80c: +0.7. Under 20c: +0.8. Biggest gap: 60–69c +3.6.
- **Chowdhury (Mar 2026)**, https://sahilsc.com/writing/kalshi-alpha (full text; 72M-trade Becker archive):
  - Makers beat takers by about 2 points.
  - NFL shows a 5–7 point dip at 55–70c favourites, but in-game, not pregame.
  - Pregame calibration is clean (within 2–3 points), except MLB favourites at 75–85c, which are 5–10 points overpriced.
  - The maker edge peaks by hour, e.g. NBA about +9 points around 1 AM ET.
- **Moneydawg (Oct 2026)**, https://moneydawg.io/research/backtests~kalshi_nfl~FINDINGS.md (full text): NFL weeks 1–5, 22,947 markets.
  - Kalshi's log-loss equals Pinnacle's.
  - No FLB: cheap rungs hit slightly *more* than priced.
  - Zero internal ladder arbitrage.
  - Anytime-TD YES is cheaper than Pinnacle de-vig, likely a de-vig artifact.
- **Holds recently?** Yes, Oct 2026. Our own backtest agrees: NFL NO 90–98c legs −0.72 points per leg, n=1,922.
- **Our setting:** the "high-priced side is mildly underpriced" result from the all-category data does not transfer to sports props. Our NO-rung edge must come from model selection, not from the band.
- **Hypotheses:**
  - H-LIT-22: the MLB-style "overpriced 75–85c favourite" pocket exists in our NHL/NBA game lines in either direction. Test by sport × band with BH correction.
  - H-LIT-23: the maker–taker gap by clock hour implies our entry time matters. NO legs entered in the retail-heavy hour (last 60 minutes, evening ET) have a different hit − cost than the same legs at T−6h.
  - H-LIT-24: anytime-TD and other "1+" rungs are mispriced relative to tail-aware de-vigged books, in either direction. This fixes the multiplicative de-vig artifact first (links to H-LIT-16).

### F9. Kalshi RFQ layer: about 13 bots, a hard split between singles and combos, and only one correlation-aware combo maker. [Pr]
- **Source:** Oddpool (May 2026), "Mapping Kalshi's RFQ Layer", https://www.oddpool.com/research/kalshi-rfq-market-makers (full text).
- **Effect:**
  - 13 quoters, all automated with sub-200ms latency. Two "backbone" bots answer about half of all requests.
  - The 8 singles-only and 5 combos-only makers have zero overlap.
  - One combo maker (fab6f2ff) is slow (1.4–4.4s), and the authors read that as correlation-aware.
  - Going from 2 to 5 legs costs about one quoter and does not widen the spread.
  - Size has a sweet spot around 50 contracts on NBA.
  - The RFQ firehose runs about 135 requests a second, mostly HFT probes that are cancelled within about 13s.
  - The requester may only accept the best price.
- **Holds recently?** May 2026 snapshot.
- **Hypotheses:**
  - H-LIT-25: same-game positively correlated NO pairs (blowout script, low-pace script) fill at payouts above or below the realized joint probability. Independence-pricing makers would overpay us for positively correlated NO pairs, which makes them "safer than priced".
  - H-LIT-26: combo quote quality (payout ÷ product of leg fair prices) varies with size, peaking near a sweet spot. Test our $1.50 stakes vs 2–5× sizes in paper RFQ logs, or in existing real_bets.
  - H-LIT-27: combos mixing sports or market families get a different haircut than single-sport combos. Makers may simplify cross-sport legs as independent, which is correct, while same-sport legs get a conservative tax.

### F10. Combo makers price the copula (how legs depend on each other) and "residualize" settled legs. [Pr]
- **Source:** Greed (Sep 2026), "Our $106k Kalshi Bailout, Explained", https://greed.bot/blog/combo-wombo (full text).
- **Effect:**
  - Combo market makers price the dependence between legs, not the legs themselves. Directional leg alpha belongs in singles markets.
  - Once a leg settles, makers re-quote the combo on the remaining legs (about 99c for one residual leg).
  - A Kalshi settlement error led to a Rule 5.11 cancellation of every affected combo trade, about $19M exchange-wide.
- **Holds recently?** Sep 2026.
- **Hypotheses:**
  - H-LIT-28: our leg-selection edge (if any) is better expressed as singles than as combos, after the combo haircut. Combos only add value when our dependence estimate beats the maker's. Compare EV per dollar of exposure.
  - H-LIT-29: combos holding legs from early games, re-quoted after those legs settle YES, trade at a fair or unfair residual price vs the remaining legs' singles. Paper study of exit and hedge value, not an execution plan.
  - H-LIT-30: settlement-revision risk (stat corrections, review reversals) is priced at zero. The incidence of post-settlement changes in our leg universe is either about 0 (ignore) or material for high-price NO legs (a hidden tail).

### F11. Kalshi live NBA prices underreact to public information about 0.64-for-1 and then drift. Worse in thin markets. [P]
- **Source:** Angelini & De Angelis (Aug 2026), arXiv 2606.07811, https://arxiv.org/html/2606.07811v1 (full text).
- **Sport and data:** NBA, 356,769 game-minutes over 1,438 games.
- **Effect:**
  - β = 0.638 (SE 0.010). Clutch time β = 0.509.
  - The missing adjustment predicts drift over the following minutes, and underreaction is larger when liquidity is low.
  - Pregame closing prices are well calibrated, and pregame revisions are predictive.
- **Holds recently?** 2024–26 data.
- **Our setting:** we're pregame only, so use it as a model for news-lag. The pregame analogue is late injury and lineup news on thin prop rungs.
- **Hypotheses:**
  - H-LIT-31: after an injury/lineup change, the teammates' prop rungs on Kalshi reprice less than one-for-one with the books' move in the first 1–10 minutes.
    - If so, stale NO or YES rungs are exploitable at displayed size.
    - If Kalshi makers react instantly (no lag), drop the idea.
  - H-LIT-32: the incompleteness is larger on low-open-interest rungs (deep alt rungs) than on main rungs, in either direction.
  - H-LIT-33: pregame T−24h → T−10m revision on Kalshi rungs continues (drift), reverses, or is zero over the final 10 minutes and into settlement.

### F12. Exchanges show a smaller FLB than bookmakers, but it persists in less liquid events. [P]
- **Source:** Smith, Paton & Vaughan Williams (2006), *Economica*, "Market Efficiency in Person-to-Person Betting", https://onlinelibrary.wiley.com/doi/10.1111/j.1468-0335.2006.00518.x (abstract and search extract).
  - Betfair horse racing: the FLB measure is about 0.9% vs 1.19–2.17% at bookmakers.
  - Later tennis-exchange work finds the FLB persists in less liquid events: https://www.tandfonline.com/doi/full/10.1080/13504851.2015.1093074 (abstract).
- **Holds recently?** Mixed.
- **Hypotheses:**
  - H-LIT-34: the Kalshi FLB slope is larger in thin rungs (low displayed size or open interest). **Tested quickly below (T3): null in NFL/NBA. NHL longshots hit more than mid in both thin and thick terciles.**
  - H-LIT-35: Kalshi vs Dabble on the same player/line: the venue with fewer sharp participants (Dabble) is less calibrated at the tails. Measure in either direction.
  - H-LIT-36: low-attention slates (weekday-afternoon NHL, late West-coast NBA) show bigger calibration gaps on Kalshi props than prime slates, in either direction.

---
## C. Documented inefficiencies

### F13. The favourite–longshot bias comes from probability misperception, not risk-love. [P]
- **Source:** Snowberg & Wolfers (2010), *JPE*, NBER w15923, https://www.nber.org/system/files/working_papers/w15923/w15923.pdf (full text downloaded; abstract read).
- **Sport:** horse racing.
- **Effect:** the misperception model fits compound bets (exacta, quinella, trifecta) better than risk-love. Per the search extract, it wins in 57.9% vs 42.1% of exacta observations.
- **Implication:** misperception compounds in multi-leg bets. People overweight small joint probabilities, so long parlays are overpriced for the buyer.
- **Holds recently?** Kalshi evidence (F7) is consistent with it.
- **Hypotheses:**
  - H-LIT-37: on Kalshi combos, the ratio of realized hit rate to filled-implied probability falls with implied probability. Longshot combos (10x and up) are worse for the buyer.
    - That would imply we should be on the *seller* side of long combos, i.e. the maker side, which is not available to us now.
    - Or the opposite holds, because makers over-tax short combos.
  - H-LIT-38: the multiplied version: if each leg is "slightly overpriced longshot YES", NO-leg combos built from rungs whose YES is a longshot inherit a small per-leg edge. Measure the residual of joint NO hits vs the product of NO prices.
  - H-LIT-39: Dabble's flat-multiplier long slips (6–16 picks) suffer more from compounding misperception than short ones. Our model's calibration error compounds similarly (shrink harder with more legs). Test the calibration of the model's joint vs realized by slip length.

### F14. The longshot bias is a context effect: showing probabilities instead of odds weakens or reverses it. [P]
- **Source:** Meyer & Hundtofte (2023), *Management Science*, https://pubsonline.informs.org/doi/full/10.1287/mnsc.2023.4684 (abstract via search).
- **Holds recently?** Lab and field 2023.
- **Our setting:** Kalshi shows prices as probabilities (cents), so the classic odds-framed longshot bias may be weaker there, which matches F8.
- **Hypotheses:**
  - H-LIT-40: for the same player/line, the longshot residual is larger at venues showing odds or multipliers (Dabble payouts, sportsbook American odds) than on Kalshi (cents). Compare the residual by venue at matched true probability.
  - H-LIT-41: Kalshi combos show a multiplier ("pays 25x"), which reintroduces odds framing. Combo longshot pricing is worse for buyers than singles at the same joint probability.
  - H-LIT-42: the reverse: probability framing makes favourites look "safe" (95c = sure thing), so retail over-buys high-price YES floors.
    - Our P1 retro saw YES floors at 75%+ overpriced, ROI −5.8%. Confirm or refute in NBA/NHL.

### F15. Over bias in totals: bettors prefer overs, and books shade high totals up, but the simple fade has faded. [P]
- **Sources:**
  - Paul & Weinbach (2002), *J. Sports Econ.*, https://ideas.repec.org/a/sae/jospec/v3y2002i3p256-263.html (abstract). NFL 1979–2000: unders on totals ≥47.5 win 58.7%.
  - Kelly & Chen, "Bettor biases and market efficiency in the NFL totals market", https://digitalcommons.aabri.com/manuscripts/193138.pdf (full text):
    - The rule won 59.7% in 2001–09 (p = 0.014) but lost in 2010–18 (47.1%).
    - The share of bets on overs barely changed, so books changed their pricing.
  - Paul & Weinbach (2005), *J. Econ. Finance*, https://ideas.repec.org/a/spr/jecfin/v29y2005i3p409-415.html (abstract). College and arena football overs are overbet.
- **Holds recently?** Bettor preference yes. Simple exploitability no, since 2010.
- **Hypotheses:**
  - H-LIT-43: on Kalshi NFL/NBA game-total rungs, the YES residual (over) is non-zero and differs by total height (high vs low totals). Two-sided, with a total-height interaction.
  - H-LIT-44: props on players in high-total games carry a larger over premium (negative YES residual) than in low-total games, or a smaller one if makers already account for it.
  - H-LIT-45: national-TV/primetime games carry a larger over premium.
    - Paul et al. 2009, *International Gambling Studies*, https://www.tandfonline.com/doi/abs/10.1080/14459790802656887 (abstract via search): over bias significant in nationally televised college football.
    - **Tested quickly below (T2): primetime − day = −3.6 points, 95% CI [−9.4, +2.0], 7 primetime games. Null so far, but pointing toward a larger over premium in primetime.**

### F16. Player-prop unders hit 53–55% at books, but books price that in, and overs carry the tax. [Pr ×3]
- **PropSims (2026)**, https://propsims.com/research/are-nfl-prop-lines-set-too-high/ (full-text extract via search). FanDuel NFL 2025, 9,470 props:
  - Under 53.5%. Every under returned −0.15%, every over −11.5%.
  - Receptions under 55.2%, receiving yards 53.4%, pass yards 49.4% (the exception).
  - Median actual − line is −0.5, but the mean is +1.28 (right skew).
- **OpenSlate (2026)**, https://openslate.tech/learn/over-or-under-player-props (extract via search). NBA Jan–Mar 2026, 6,782 props: unders won 52.8% and returned −1.7%, overs −10.4%.
- **Moneydawg (2026)**, https://moneydawg.io/research/backtests~nfl_props_bias~FINDINGS.md (extract via search). Weeks 1–5:
  - Overs hit 1.8 points below fair (z −1.3), the same at Pinnacle as at soft books.
  - Rushing yards −5.6 points, but it doesn't survive multiple testing.
- **Holds recently?** Yes (2025–26), small.
- **Our setting:** Kalshi has no vig split, so if the "over demand" exists on Kalshi it shows up as an overpriced YES in the mid-price.
- **Hypotheses:**
  - H-LIT-46 (top-3, tested quickly, T1): Kalshi prop YES (over) residual (hit − mid) ≠ 0. Results below:
    - NFL −2.48 points (p = 0.055). Receptions −3.05 (p = 0.03).
    - NBA 0.00 (null). NHL +1.10 (p = 0.07, opposite sign).
  - H-LIT-47: the under lean is a skew artefact (median below the line, mean above it). The ladder shape implied by Kalshi rungs over-weights the mean, so low rungs (YES floors) are overpriced while high rungs are fairly priced or underpriced. Test the residual by rung position relative to the ladder median.
  - H-LIT-48: receptions and receiving-yards unders lean the most in books and on Kalshi. The NO side on reception rungs priced 15–60c (not 90–98c) carries the edge. Forward-test on P1's cohort split by stat.

### F17. Popular-team sentiment shifts prices. [P]
- **Source:** Feddersen, Humphreys & Soebbing (2017), *Economic Inquiry*, https://onlinelibrary.wiley.com/doi/10.1111/ecin.12404 (abstract and search extract).
- **Sports:** NBA, NFL and the European soccer big five.
- **Effect:** the home-minus-away difference in Facebook-likes share moves bookmaker prices toward the popular team, without making those bets win more.
- **Holds recently?** No post-2017 replication found.
- **Hypotheses:**
  - H-LIT-49: Kalshi props for star players on popular teams (Cowboys, Chiefs, Lakers, Warriors) have a different YES residual than comparable non-star players, in either direction.
  - H-LIT-50: Dabble lines for popular players are set higher (or lower) relative to the book consensus, and the Less hit rate differs accordingly.
  - H-LIT-51: popular-team game-line YES on Kalshi (moneyline/spread) shows a residual ≠ 0, controlling for spread.

### F18. Recency, overreaction and momentum. [P]
- **Sources:**
  - Vergin (2001), *Applied Financial Economics*, https://www.tandfonline.com/doi/abs/10.1080/096031001752236780 (abstract via search). NFL bettors overreact to unusually strong recent performance but not to poor performance.
  - Durand, Patterson & Shank (2021), *JBEF*, https://ideas.repec.org/a/eee/beexfi/v31y2021ics2214635021000666.html (abstract via search). NFL:
    - Recency bias.
    - Bettors bet 2.1% less on a home team whose starting QB is out and 3.1% more when the visitor's QB is out.
  - Moskowitz (2021), *Journal of Finance*, "Asset Pricing and Sports Betting", PDF https://spinup-000d1a-wp-offload-media.s3.amazonaws.com/faculty/wp-content/uploads/sites/3/2021/08/AssetPricingandSportsBetting_JF.pdf (full text, abstract read):
    - Four sports, three decades.
    - Momentum from open to close, then reversal by game outcome (delayed overreaction).
    - Too small to beat transaction costs.
  - Paul & Weinbach (2005), NBA, https://journals.sagepub.com/doi/10.1177/1527002504266861 (abstract via search). Big favourites and teams on winning streaks are overbet.
- **Holds recently?** The overreaction pattern is robust in many papers, but small.
- **Hypotheses:**
  - H-LIT-52: a player whose last 1–3 games beat his season average by more than 1 SD has Kalshi YES rungs overpriced (recency overreaction) or underpriced (true form persistence, the hot hand per F19). Use time-decay-weighted means as the control.
  - H-LIT-53: the reverse case: after an outlier bad game, NO rungs are overpriced or fair. Vergin found the asymmetry, so test the asymmetric interaction.
  - H-LIT-54: open → close Kalshi rung moves reverse by settlement (Moskowitz-style overreaction) or continue. The same as H-LIT-08, but split by whether the move followed a big previous-game stat line.

### F19. Hot hand: the fallacy result was itself biased, and the hot hand is real but small. Markets slightly believe in it. [P]
- **Sources:**
  - Miller & Sanjurjo (2018), *Econometrica*, arXiv 1902.01265, https://arxiv.org/pdf/1902.01265 (full text downloaded; abstract read). The streak-selection bias reverses the Gilovich–Vallone–Tversky conclusion.
  - Camerer (1989), *AER*, https://authors.library.caltech.edu/22148/1/1831452%5B1%5D.pdf (abstract via search). NBA spreads slightly over-favour streaking teams, but not exploitably.
- **Hypotheses:**
  - H-LIT-55: the within-season serial correlation of player stat residuals (actual − market median), corrected with the Miller–Sanjurjo method, is positive (hot hand, so follow form) or zero (fade recency). Estimate per stat type; it feeds the time-decay weight choice.
  - H-LIT-56: the market's response to streaks (rung shift after N straight overs) is bigger or smaller than the true persistence. The gap is the edge, in whichever direction.
  - H-LIT-57: team-level: NHL/NBA teams on 4+ game win streaks have game-line YES over- or under-priced on Kalshi, controlling for rating.

### F20. Anchoring on preseason expectations persists through the season, in both bettors and closing lines. [P]
- **Source:** Fodor, Patterson & Shank (2025), *Economics Letters* 112288, https://doi.org/10.1016/j.econlet.2025.112288, SSRN https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5104118 (abstract via search).
- **Sport:** NFL.
- **Effect:** bettors and closing lines lean on preseason Super Bowl odds. Strategy profitability is significant in weeks 2–8, with an inverse effect in week 1.
- **Hypotheses:**
  - H-LIT-58: player-prop rungs anchor to preseason or early-season role: players whose usage changed (target share up or down by 5 points or more over the last 4 games) are mispriced toward the old role.
  - H-LIT-59: the anchoring fades by week 9+ (the effect decays) or doesn't. Split by week.
  - H-LIT-60: Dabble lines (slower to update?) anchor more than Kalshi rungs for role-changed players. Measure the Less/More residual by role change.

### F21. Choice vs estimation: people pick favourites against spreads that disadvantage them, and the bias grows with feedback. [P]
- **Source:** Simmons, Nelson, Galak & Frederick (2011), *Journal of Consumer Research*, https://faculty.wharton.upenn.edu/wp-content/uploads/2012/04/Simmons-et-al.-2011.pdf (full text, abstract read).
- **Sport and data:** NFL, a season-long experiment with over $20k wagered.
- **Effect:** binary choice produced a favourite bias even when bettors were told the spreads were inflated, while estimating the point margin was unbiased.
- **Our setting:** binary More/Less (Dabble) and YES/NO (Kalshi) are choice formats, while our model is an estimation format. That's a structural reason our estimates could beat choice-driven prices.
- **Hypotheses:**
  - H-LIT-61: Dabble More/Less lines for "good" players (high usage, favourites) are set where Less wins more or less often than the de-vigged books imply.
  - H-LIT-62: the Kalshi spread YES residual on favourites is ≠ 0 (choice bias for favourites vs makers correcting it). Same test family as H-LIT-02.
  - H-LIT-63: our own model, as an estimator, has lower log-loss than the market on legs where the "obvious" choice side (the favourite or star over) is strongest. Test the model-vs-market log-loss difference by obviousness score.

### F22. Weather: wind, heat and rain historically under-priced in NFL totals. [P]
- **Source:** Borghesi (2008), *Applied Financial Economics*, "Weather biases in the NFL totals market", https://www.tandfonline.com/doi/abs/10.1080/09603100701335432. The full-text fetch timed out, so the numbers come from the search extract and should be verified.
  - Unders won 56.13% in the hottest quartile, 53.32% in the windiest and 59.37% in the rainiest.
  - Out-of-sample above the 52.38% break-even.
- **Holds recently?** Unverified. A practitioner page claims unders win 54–56% at wind ≥10 mph in 2006–25 (https://sportsbettinginontario.ca/nfl-betting-strategy/, not opened, so not relied on).
- **Hypotheses (two-sided per Blaine's rule):**
  - H-LIT-64: wind ≥15 mph → pass-yard and receiving-yard rungs: YES overpriced (market under-adjusts) or NO overpriced (market over-adjusts to forecast hype). Same for rush attempts and RB receptions in the opposite direction.
  - H-LIT-65: forecast revisions in the final 24h (wind up or down by 5 mph or more) vs Kalshi rung movement: under- or over-reaction.
  - H-LIT-66: dome teams playing outdoors in cold weather: prop residuals ≠ 0 either way, vs outdoor teams at the same temperature.

### F23. Injury news is mostly priced within 15 minutes, much of it before the official report, with some residual drift on "Out" news. [Pr][P]
- **Mysports.AI (Oct 2026)**, https://mysports.ai/en/research/nba-injury-news-odds/ (full text). Polymarket NBA, 1,460 key-player status changes:
  - 82% of the post-report move happens within 15 minutes, and half within about 90 seconds.
  - About 40% of the move happens in the hour before the report.
  - The average move is about 1 point.
  - On "Out" news, only 75% is done after 15 minutes, with +0.27 points more drift. That part is post-hoc.
- **Fischer & Schmal (2025)**, *Economic Inquiry*, https://ideas.repec.org/a/bla/ecinqu/v63y2025i1p236-264.html (abstract). Soccer star-absence announcements, 117,174 odds from 32 books: initial inertia, then a lagged reaction.
- **Hypotheses:**
  - H-LIT-67: Kalshi teammate prop rungs reprice after Out news within X minutes. Measure the lag distribution and the stale displayed size.
    - If the median lag is under 2 minutes, drop it.
    - If it's 5 minutes or more on thin rungs, there's a news-lag edge.
    - This is NEXT_FOCUS item A.
  - H-LIT-68: the pre-report drift is informative. Rungs drifting 3 or more points in the hour before an injury report predict the report's direction, and the remaining move after the report is under- or over-done.
  - H-LIT-69: questionable-tag players who play: their NO rungs are priced too high (the market discounts the risk of a minutes cap) or too low (the market over-discounts). Settlement voids vs zero-stat legs need rule checks.

### F24. Beating the market with a "worse" model: decorrelate from the bookmaker. [P]
- **Source:** Hubáček & Šír (2023), *International Journal of Forecasting*, arXiv 2010.12508, https://arxiv.org/pdf/2010.12508v1.pdf (full text downloaded; abstract read).
- **Effect:** training a model to reduce its correlation with bookmaker prices, conditional on outcomes, yields profit even with lower accuracy. NBA 2007–14 was profitable in their earlier work.
- **Hypotheses:**
  - H-LIT-70: adding a decorrelation penalty, corr(model, Kalshi mid | outcome), to our prop model raises ROI at real fills on held-out weeks even if Brier worsens slightly, or lowers both.
  - H-LIT-71: our current "edges" are mostly re-expressions of the market. Measure partial correlation; if it's above 0.95, our selection adds ~nothing.
  - H-LIT-72: features the market under-uses (lineup matchup, height/handedness, weather, play-calling) have higher decorrelated value than recency/form features. Rank features by OOS ROI contribution, not by accuracy.

### F25. Kelly under parameter uncertainty: shrink the bet. [P]
- **Source:** Baker & McHale (2013), *Decision Analysis*, https://pubsonline.informs.org/doi/10.1287/deca.2013.0271 (abstract and formula via search).
- **Effect:** the shrink factor k* = s*² / [s*² + ((b+1)/b)²σ²]. Half-Kelly is about optimal when σ ≈ the edge.
- **Hypotheses:**
  - H-LIT-73: using posterior σ per leg (bootstrap of the model) to size NO legs gives a higher simulated log-growth and lower drawdown on held-out weeks than fixed $1.50 stakes, or no difference at our tiny edges.
  - H-LIT-74: for 90–98c legs, σ is comparable to the edge (edge about 0–2 points, σ about 2–3 points), so k* is close to 0. That would quantify that "safe-looking" legs deserve tiny stakes.
  - H-LIT-75: combo-level σ (joint uncertainty) shrinks multi-leg tickets super-linearly. Compute the implied optimal leg count.

### F26. Prospect theory, gambler's fallacy and history-dependent risk in real bettors. [P, abstracts only]
- **Sources (abstracts via search):**
  - "External validity of prospect theory: The evidence from soccer betting", *J. Behav. Exp. Econ.* 2016, https://ideas.repec.org/a/eee/soceco/v65y2016icp121-127.html. Risk-averse over gains, risk-seeking over losses, overweight small probabilities.
  - "History-Dependent Risk Preferences", *RFS*, https://doi.org/10.1093/rfs/hhz127. Five-year sportsbook panel: loss aversion and overweighting of extreme outcomes that depend on prior results.
  - UCL thesis on hot hand and gambler's fallacy, https://discovery.ucl.ac.uk/id/eprint/1559396. Bettors pick safer odds after wins and riskier odds after losses.
- **Our setting:** a crowd that chases late (evening slates, late games after losses) → retail-heavy flow at certain times. It also applies to us: never chase.
- **Hypotheses:**
  - H-LIT-76: Kalshi prop/combos in the last game window of a day (after earlier games settle) show a larger longshot-YES premium than early windows (loss-chasing). Test in either direction.
  - H-LIT-77: Sunday-night NFL and late NBA West-coast games: the YES residual on props differs from earlier games on the same day. Primetime is part of T2.
  - H-LIT-78 (our own discipline): our paper-ticket selection after a losing day drifts toward higher multipliers. Audit our own logs for this "house-money or break-even" effect and lock sizing rules.

### F27. Alt lines are not systematically mispriced at books. Margin rises with distance from the main line. [Pr]
- **Source:** Moneydawg NFL alt ladders (2026), https://moneydawg.io/research/backtests~nfl_alt_ladders~FINDINGS.md (extract via search).
  - No rung is off by the roughly 3 points needed to beat 5–6.6% hold.
  - Betwatch (https://betwatch.io/guides/alternate-lines-betting, extract) says margin goes from 4.8% to 7.3% with distance.
- **Hypotheses:**
  - H-LIT-79: Kalshi alt rungs (with no book counterpart) have a residual that grows with distance from the main line, in either direction. The NO side of far rungs is our current product.
  - H-LIT-80: books' alt margins rise with distance but Kalshi spreads don't (cents spread roughly flat), so far rungs are relatively cheaper on Kalshi than at books. Compare the same-strike price gap vs distance.
  - H-LIT-81: the distribution family used by makers (normal-ish vs skewed) can be inferred from the ladder. Rungs at the right-skew tail (yardage) are systematically mispriced if makers use symmetric fits. Compare the fitted maker distribution to ours (negative binomial or skew-normal).

---
## Quick read-only tests of the top-3 hypotheses (script: quick_tests.py, results: QUICK_TESTS_RESULTS.md)
- **Data:** edge_hunt_2026-11-22/legs_{nfl,nba,nhl}.json.
  - Last pregame Kalshi quote per ticker, 6h or less before start, with a two-sided spread of 10c or less.
  - Settled via Kalshi's public API (the earlier read-only build).
  - Windows: NFL Oct 30–Nov 22 (39 games after filters), NBA Oct 21–Nov 22 (173), NHL Oct 21–Nov 22 (163).
- **Statistic:** r = hit_yes − mid_yes. Negative means YES/over is overpriced. Cluster bootstrap by game, B = 2000, two-sided.
- **Honest status:** these are retrospective. The hypotheses come from the literature, not from this data, but the NFL file overlaps the data P1 already scanned (P1 found YES floors overpriced). So treat these results as discovery and leads, not confirmation. Forward confirmation goes to the Codex loop. No correction for ~20 comparisons has been applied to the p-values shown.

**T1 (H-LIT-46), YES/over bias on prop rungs:**
- NFL props: n=10,909, r = −2.48 points, 95% CI [−4.92, +0.07], p = 0.055. Buying every YES at ask+fee returned −12.5%; every NO returned +0.9%.
  - By band, the YES overpricing sits at mid 0.40–0.85: r about −4.9 points, p ≈ 0.03. NO ROI there is +4.9% to +9.4%.
  - The 90–98c NO tail (mid ≤ 0.15) is r −0.79 points, CI [−2.66, +1.22]: no edge, consistent with our −0.72 backtest.
  - By stat: receptions −3.05 [−5.73, −0.38] (p = 0.028), receiving yards −2.52 (p = 0.08), rush yards −1.63 (ns), pass yards −2.06 (ns).
  - Both date halves are negative (Oct 30–Nov 9: −3.45; Nov 10–22: −1.94), but neither is significant alone.
- NBA props: n=34,557, r = 0.00, CI [−0.78, +0.77]. Null. No FLB slope.
- NHL props: n=14,554, r = +1.10, CI [−0.07, +2.31]. The opposite sign: cheap YES goal/point rungs hit more than mid (+1.08 [+0.31, +1.81]). That means NHL NO tails are overpriced, which explains our NHL NO −3.11 per leg. Every NHL YES band is still negative after spread and fee except mid 0.60–0.85 (+3.8%, n=468).
- **Verdict:** the NFL over premium matches the literature (books load overs, unders lean 53–55%, receptions most). It isn't significant after multiplicity, and it's sport-specific, with no sign in the NBA and the reverse in the NHL.
  - The *location* matters: any NFL NO value is in the 15–60c NO band, not the 90–98c NO band we've been stacking.
  - This needs the P1 forward test (already preregistered, kickoff ≥ Nov 22 21:00Z) plus a new forward split by stat.

**T2 (H-LIT-45), NFL primetime over premium:**
- Primetime r = −5.41 (7 games) vs day r = −1.79. Difference −3.62 points, 95% CI [−9.43, +2.04], p = 0.18.
- **Verdict:** null. The direction is consistent with a national-TV over bias, but with 7 primetime games it's underpowered. It needs about 4× the games.

**T3 (H-LIT-34), FLB larger in thin rungs (displayed size terciles, tail rungs only):**
- NFL low-minus-high: +0.82 points [−2.09, +3.87].
- NBA: −0.05 [−1.22, +1.14].
- NHL: +0.69 [−0.73, +2.12]. NHL longshots beat mid in both the thin tercile (+1.72 [+0.30, +3.01]) and the thick one (+1.06 [+0.16, +1.93]).
- **Verdict:** null for the liquidity interaction. Whelan's "volume doesn't fix the bias" also held here, since the bias didn't depend on size.

---
## Top actionable takeaways (plain words)
1. **Kalshi sports props are priced about as well as Pinnacle before the game** (ContractTax, Chowdhury, Moneydawg, and our own −0.72 backtest). The "favourites win a bit more than priced" effect in Kalshi's overall data doesn't carry over to pregame sports. Buying 90–98c NO rungs in bulk is roughly break-even at best, so any profit has to come from which legs our model picks.
2. **The public's taste for overs is real, and it's the cleanest bias to lean on.** Books charge more on overs, and unders hit 53–55%, most on receptions. On Kalshi NFL, YES on props ran about 2.5 points overpriced (p = 0.055), and about 3 on receptions (p = 0.03). The value sits in NO legs priced 15–60c, not 90–98c. There's no sign of it in NBA, and NHL runs the opposite way.
3. **Makers do far better than takers on Kalshi** (−9.6% vs −31.5%; about a 2-point gap in sports). Resting NO limit orders instead of hitting the ask could be worth more than most model features. Test it on paper with fill simulation.
4. **Parlays are where bettors lose most** (19–20% hold vs 5–6% on straight bets). On Kalshi, five combo bots set combo prices and only one appears to price correlation. So same-game, positively correlated NO pairs, like a blowout script, could genuinely be "safer than priced". Measure realized joint hit rates by pair type vs what the fills imply.
5. **Markets react to news in the right direction, but not fully at first** (Kalshi NBA live moves 0.64 for every 1; soccer absences show lag; Polymarket NBA injuries are 82% priced within 15 minutes). Any news-lag edge lasts minutes and is bigger on thin rungs. That calls for fast pregame capture around injury reports, which is NEXT_FOCUS item A.
6. **Simple public-bias rules fade once they're known.** Fading high totals won 59.7% in 2001–09 and lost in 2010–18. Treat every bias as a model input re-tested every week, never a fixed rule.
7. **Stop de-vigging book props multiplicatively.** It puts too much probability on the favourite, which is exactly our NO side. Use power or Shin de-vig before calling a NO leg an "edge" (Glush; the Moneydawg TD artifact).
8. **Size by uncertainty and look for edges the market doesn't share.** Shrink stakes toward zero when the uncertainty about a leg is as big as its edge (Baker–McHale). Prefer features the market under-uses, like matchups, weather and play-calling, over recent form (Hubáček–Šír).

## Sources opened (full list)
Full text or full-page fetch:
- Whelan et al. Kalshi PDF and summary page
- Oddpool RFQ census
- Greed combo post
- arXiv 2606.07811 (Angelini & De Angelis)
- Mysports NBA injury study
- ContractTax Kalshi sports calibration
- Chowdhury Kalshi alpha
- Moneydawg Kalshi NFL
- Football-Data Pinnacle closing efficiency
- ETR props ecosystem
- Glush 2026 PDF
- Kelly & Chen NFL totals PDF
- Moskowitz 2021 PDF (abstract section)
- Simmons et al. 2011 PDF (abstract section)
- Snowberg–Wolfers NBER PDF (downloaded)
- Kaunitz et al. arXiv PDF
- Hubáček–Šír arXiv PDF
- Miller–Sanjurjo arXiv PDF
- IDEAS pages: Paul & Weinbach 2011; Fischer & Schmal 2025

Abstract or search extract only:
- Levitt 2004 (search extract of the PDF and SSRN)
- Paul & Weinbach 2002 and 2005
- Snowberg–Wolfers effect figure
- Feddersen et al. 2017
- Vergin 2001
- Durand et al. 2021
- Fodor et al. 2025
- Camerer 1989
- Meyer–Hundtofte 2023
- Smith–Paton–Vaughan Williams 2006
- Borghesi 2008 (fetch timed out)
- Baker–McHale 2013
- Paul et al. 2009 (national TV)
- Gamblingcore regulator compilation
- BidCanvas SGP
- PropSims, OpenSlate, Moneydawg props and alt-ladders
- Prospect-theory/RFS/UCL abstracts
- Deleep et al. "How Wise is the Crowd?" (SSRN 6322678, yes-bias in mention markets; not used for any claim)

Could not open:
- SSRN 7658058 "Why the Last Trade Is the Wrong Price" (timeout)
- Borghesi full text (timeout)
