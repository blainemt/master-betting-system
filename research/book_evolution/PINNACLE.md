# Why Pinnacle is called the sharpest book, how it compares, and whether we should use it for Kalshi (Nov 25 2026)

Blaine (via head coach, 12:34 AM PT): understand why Pinnacle is the sharpest book, compare it with Circa, Bookmaker, Betfair, DraftKings/FanDuel and Kalshi, and test whether its no-vig price should be a model input or benchmark for Kalshi.
Paper only. The tests were preregistered as P1–P3 in PREREG.md v1 (36143f86). Results: results/pinnacle.json. Code: build_pinnacle.py, tests_pinnacle.py.

## 1. Why Pinnacle earned the reputation (sources)
- **Business model: it is a market maker, not a retail book.** Pinnacle began as "a very sharp sports betting syndicate that operated as a sportsbook". It offered a great price on the side it wanted, so its margins looked razor thin, and with worldwide liquidity that was very profitable. "Most books waited to post lines until they saw what Pinnacle was dealing." [unabated.com/post/who-sets-the-sports-betting-line-market-makers]
- **Winners welcome, plus high limits.** Pinnacle doesn't limit or close winning accounts. It treats sharp bets as information that moves its line to the true price. Its limits are high and rise as the event approaches. [pinnacle.com/betting-resources/en/educational/the-maths-behind-pinnacles-winners-welcome-policy/…; …/why-pinnacle-offers-higher-betting-limits-than-other-sportsbooks]
- **Low margin.** Pinnacle advertises "high odds, low margins". Its margins on major main markets are typically about 2–3% [GK]. A standard −110/−110 line carries about 4.5% hold (4.76% overround) [15m.com hold explainer]. The margin is low because it can be: Pinnacle earns on volume and on being right, not on mispricing recreational bettors.
- **Proof that the closing line is efficient.** Buchdahl's Pinnacle articles show that Pinnacle's closing odds match outcome frequencies. Over 132,645 soccer matches, the opening-to-closing odds ratio predicted actual returns almost one for one. In the 2022 World Cup, Pinnacle's implied probabilities produced a less surprising set of results than 23 other books and the market average. [pinnacle.com/…/what-can-closing-odds-tell-us-about-profit-expectation; …/shocks-and-upsets-comparing-the-efficiency-of-bookmakers-during-the-2022-world-cup; …/how-to-solve-a-problem-like-efficiency-part-one/two]
- **History.** Pinnacle was founded in 1998 in Curacao and left the US after 2007 (UIGEA) [GK]. It "shares the throne" now: "Pinnacle became less of a betting book, and moved into more traditional bookmaking", while BetCRIS took much of the early sharp US action and Circa market-makes some sports [unabated]. Pinnacle closed public API access on July 23 2025 (research/FREE_ODDS_SOURCES.md). In Sep 2026 it said its pricing "heavily influences prediction markets" and that some market makers resell its feed without permission [covers.com/industry/pinnacle-pricing-data-sports-prediction-markets-usage-market-making-september-2026].

## 2. How the main types of venue compare (my synthesis)
| Venue | How it makes money | Winners? | Limits | Where its price comes from | Best use for us |
|---|---|---|---|---|---|
| **Pinnacle** | Volume × low margin; sharp bets used for price discovery | Welcomed | High on mains, low on props | Its own traders plus sharp flow | Benchmark for **main lines** (ML/spread/total) |
| **Circa** (Las Vegas) | Market-making in chosen sports; very high limits | Mostly welcomed | Very high (NFL) | Its own originators | Sharp NFL/CFB openers; no public feed |
| **Bookmaker / BetCRIS** (offshore) | Early, high-limit openers that take originators' bets | Welcomed | High early | Sharp flow at the open | Opening-line discovery |
| **Betfair** (exchange) | Commission on net winnings; no book position | Welcomed (premium charge on big winners) | Whatever the liquidity allows | The crowd plus algorithmic traders | Best calibrated in soccer and racing; thin in US sports |
| **DraftKings / FanDuel / BetMGM / Caesars** (retail) | Margin, parlays/SGPs (NJ parlay hold 21%) and promotions; profiling and limiting winners | Limited ("stake factoring", about 1% of customers) | Low for sharps | Copied from market makers and feeds, then shaded | Sources of **stale lines** (B25), never the truth |
| **Kalshi** (CFTC exchange) | Taker fee 0.07·P·(1−P); makers often pay nothing | Can't be limited (it's an exchange) | Depth of the order book | Market makers (who lean on book feeds), plus flow | Our venue. The **mid** is the forecast |

## 3. Our test: Pinnacle vs Kalshi vs retail on 2026-27 NBA props (P1–P3)
Data: Pinnacle's last pregame no-vig price (guest feed, captured in master.db `quotes`) for points, rebounds and assists, matched to the Kalshi rung at the same line. We used Kalshi's last pregame bid/ask (grok_work/nba_edge_2026-11-24/ladder_nba.parquet) and Kalshi settlement values (settle_nba.parquet).
**2,037 matched rungs over 199 games** (Oct 21 – Nov 23). Median quote age at tip: Pinnacle 33 minutes, Kalshi 12 minutes.
| Measure (lower is better) | ALL | DISCOVERY (≤ Nov 10) | OOS (Nov 11–23) |
|---|---|---|---|
| Log loss, Pinnacle no-vig | 0.6814 | 0.6831 | 0.6793 |
| Log loss, Kalshi mid | **0.6778** | **0.6800** | **0.6750** |
| Pinnacle − Kalshi (90% game-cluster CI) | +0.0036 [+0.0020, +0.0054] | +0.0031 [+0.0007, +0.0056] | +0.0043 [+0.0019, +0.0068] |
| Bovada − Pinnacle (n=1,952) | −0.0010 [−0.0032, +0.0012] | | |
| DraftKings − Pinnacle (n=1,531) | +0.0026 [+0.0003, +0.0048] | | |
- **P1 (accuracy): the Kalshi mid is significantly MORE accurate than Pinnacle's no-vig price** in both halves. Pinnacle is roughly equal to Bovada and a little better than DraftKings. On the larger Bovada-matched set (12,350 rungs, 200 games), Kalshi also beats Bovada (+0.0023 [+0.0009, +0.0036]).
- **Disagreements:** when Pinnacle and the Kalshi mid differ by 5 points or more (73 rungs, 46 games), the side Pinnacle favoured hit only **30.1%**. Kalshi was right; the Pinnacle price was stale.
- **P2 (does Pinnacle add information?): no, the opposite.** Fit on DISCOVERY, the weight on the (Pinnacle − Kalshi) gap is **−0.28**, meaning lean against Pinnacle. That blend improves OOS log loss by only 0.003 (p=0.07), which is a staleness correction, not information. The Bovada gap gets +0.20 and adds nothing OOS (+0.0005).
- **P3 (bet test): buying Kalshi when Pinnacle's no-vig is 3 or more points better than ask + fee loses.** DISCOVERY: −11.3¢ per contract (n=34). OOS: −19.7¢ (n=26, p=0.05). The Bovada version: −2.1¢ and −3.3¢ (n=324 and 392).
- **Calibration:** in this matched subset, overs hit 45.4% against a Pinnacle no-vig of 48.6% and a Kalshi mid of 48.3%. The follow-up K1 (buy NO at no_ask on all book-matched rungs, PREREG v2) **lost −3.1¢ and −4.1¢** per contract, because the spread plus fee eats it.

## 4. What this means and what we should do
1. **Pinnacle is sharpest where it takes big, sharp bets: main lines.** Its NBA props carry about a 7% overround (the same as retail) and low limits. They are not where its reputation comes from, and our data show it. Its prop price is a slow copy, and Kalshi's NBA prop book now moves first.
2. **Don't use the Pinnacle no-vig as a model input or benchmark for Kalshi NBA props.** Benchmark props against the **Kalshi mid** (playbook C1.1/C7.3). Use any sportsbook price only as a staleness or late-news detector, ideally with fresh timestamps.
3. **Still untested: Pinnacle main lines as a Kalshi benchmark.** That is the claim the literature supports, but master.db holds no Pinnacle ML/spread/total quotes. The lane will capture Pinnacle game lines (guest Arcadia `/matchups` plus `/markets/straight`; unsupported endpoint, low-frequency polling, read-only) alongside Kalshi game-line mids, and run P1–P3 on game lines across at least 150 games. My prediction: Pinnacle mains ≈ the Kalshi mid, both better than retail, with no taker edge.
4. **The bigger lesson:** "sharpest book" is market-specific. Sharpness follows where sharp money is allowed to bet at size. On Kalshi that is the order book itself, so the only edges left are maker-side (C1.6) or truly new information.
