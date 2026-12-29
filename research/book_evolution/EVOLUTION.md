# How sportsbooks learned: a pricing timeline (Nov 25 2026, ~12:50 AM PT)

Blaine (Nov 25 12:32 AM PT): "see what the books have taken into account and changed in the past 10 years… or just over time."
Paper research only, no bets. Prereg: PREREG.md v1 (36143f86) and v2 (71d1c3eb), both committed before the outcomes they cover.
Sources: 55 Firecrawl searches plus 18 full-page scrapes (collector `book_evolution`, 172 credits; raw files in raw/firecrawl, gitignored; URL lists in out1.txt/out2.txt), plus our own data:
- about 200k graded games: historical_trends/data/games_*.parquet, 2007–2026 (NFL from 1999)
- 441,752 NBA player-prop quotes from 13 books (2023-24 to 2025-26), joined to box scores
- 2,037 Kalshi NBA prop rungs that also had a Pinnacle quote, and 12,349 that had a Bovada quote (2026-27)
Code: evo.py, tests_games.py, build_props.py, tests_props.py, build_pinnacle.py, tests_pinnacle.py, tests_k1.py. Numbers: results/.

Tags: [DATA] = our own measurement (file named); [SRC] = a fetched source (URL); [GK] = widely documented industry history that I did not re-fetch this round. Treat [GK] dates as approximate.

## 1. The timeline
| Era | What changed in how books price | Tag / evidence |
|---|---|---|
| 1970s–80s | Nevada books copy one oddsmaker's line (the "Stardust line"; later Roxy Roxborough's Las Vegas Sports Consultants, founded 1982). Lines are opinion-made and set once a week. | [GK]; RoxyLasVegas X profile in out1.txt |
| 1980s | Computer modelling arrives from the bettors' side first: the Computer Group (Mindlin, Walters) beats college football and basketball power ratings. Books learn by being beaten and copying the move. | [SRC] cdcgaming.com/commentary/billy-walterss-bestseller-… |
| 1998–2007 | Pinnacle (Curacao) turns a sharp syndicate's approach into a bookmaking model: low margin, high limits, winners welcome, using sharp bets as free price discovery. Most books "waited to post lines until they saw what Pinnacle was dealing." | [SRC] unabated.com/post/who-sets-the-sports-betting-line-market-makers |
| 2000s | Betfair's exchange (from 2000) makes prices crowd-set with a commission instead of a margin. The favourite–longshot literature shows exchange prices are better calibrated than bookmaker prices. | [GK]; [SRC] pinnacle.com/…/who-offers-better-value-a-bookmaker-or-betting-exchange |
| 2007–2014 | Our CONTEXT era. NBA closing spreads remove only about 0.04 points of the opening line's error (SBR opens to closes). The market moves little after the open. | [DATA] results/e_games.json E8 |
| 2007–2014 | Home-court advantage is already priced: the NBA priced home margin (3.5→2.8) tracks the actual one (3.7→2.4) within about 0.3 points. | [DATA] results/evolution_by_season.csv |
| 2010s | Pinnacle loses its monopoly on price discovery. BetCRIS and others become the place where originators bet first, and Circa (Las Vegas, about 2019) market-makes some sports. Pinnacle moves "into more traditional bookmaking." | [SRC] unabated.com market-makers post; cdcgaming Circa Q&A; espn.com Circa build story |
| 2015–2020 | Price discovery between open and close roughly doubles in the NBA: the close removes 0.09 points of opening error versus 0.04 before (z=2.3, p=0.02). CBB rises from 0.057 to 0.078 (p=0.06). There is no change in the NFL or CFB, which were already heavily bet. | [DATA] E8 |
| 2015–2020 | The NBA 3-point and pace revolution, the 2015 NFL extra-point move, and load management. Season-level scoring drift is the one thing books consistently lag on: a season's over rate tracks that season's change in scoring (Spearman ρ=0.46, n=103 sport-seasons, p=1e-6; NHL 0.72, NFL 0.67, MLB 0.52, NBA 0.49). Within a season they catch up in about 2–3 weeks: betting the early-season drift on days 15–45 hit 49.1% (quirky_edges R6). | [DATA] E6; quirky_edges REPORT R6 |
| 2018 (PASPA, May 2018) | Legal US expansion. Retail books (DraftKings, FanDuel, BetMGM and others) mostly copy market makers' prices, buy feeds and automation (Kambi, OpenBet, Sportradar/Genius data), make money from parlays and promotions, and limit winners ("stake factoring"; BetMGM said it limits about 1% of Massachusetts customers). | [GK]; [SRC] espn.com/sports-betting/story/_/id/41231266 |
| 2019–2020 | NFL home-field advantage collapses (home margin 0.0 in 2019 and 0.2 in 2020). Books cut priced HFA from 2.4 to 1.9 to 1.1, then settle at 1.4–1.8 while the actual HFA recovers to 1.9–2.9. Even so, home ATS 2021–24 is 49.9% and 2025 is 50.7%, so there is no exploitable overcorrection (E9). | [DATA] evolution_by_season.csv; results/k1_e9.json; covers.com/nfl/home-field-advantage |
| 2021–2025 (PRIMARY) | Mains are essentially efficient. Every one of our 83 preregistered bet tests on main lines and props fails BH. The favourite–longshot tax on NBA +300 dogs fell from −13.8% to −2.3% (historical_trends). CBB longshots of +250 or more still lose 25% (B15_opp), but betting the favourite side also loses (−0.9%), so the bias does not survive the vig. | [DATA] results/b_all_primary.csv; historical_trends REPORT |
| 2021+ | Transfer portal and NIL. We found no measurable rise in early-season pricing error: the CBB first-30-days to later MAE ratio went from 1.040 to 1.065 (p=0.11), and CFB was flat. | [DATA] E5 |
| 2023–2026 | NBA prop markets mature, but their price does not fall. The median overround stays at 6.9%, 6.8% and 6.8% across the three seasons. FanDuel is the cheapest at 5.0–6.1%, Caesars/William Hill and MyBookie the dearest at 7.2–8.0%. | [DATA] results/e_props.json E1 |
| 2023–2026 | Prop overs win less often than the books' fair (no-vig) price says: by 2.1, 1.3 and 1.5 percentage points across the three seasons, in every season and at every book. Books are not marking overs up relative to unders (E4), so this bias sits in the fair price itself, and the 6.8% vig is larger than it. | [DATA] E1, E4 |
| 2023–2026 | Books price props as copies of each other. The cross-book consensus is at least as accurate as every single book. BetMGM is the worst in all three seasons (z=3.5–5.0 worse than consensus). BetOnline, the offshore book closest to the market makers, is the only one that matches or beats consensus (2023-24 z=−2.0). | [DATA] E2 |
| 2022–2026 | Parlays become the profit engine. New Jersey parlays held 21% and produced 62.5% of state revenue in January 2026. BetMGM's GGR hold rose to 10.7% in Q3 2026. Books profit from mixing products and from correlated SGP pricing, not from sharper mains. | [SRC] 15m.com/articles/how-a-sportsbook-makes-money-… |
| 2021 → 2025–26 | Kalshi: CFTC-licensed from 2021, with sports contracts from 2025. Kalshi's prices are informative but show a favourite–longshot bias, and maker/taker microstructure matters (Bürgi–Deng–Whelan, GWU 2026). Market makers on prediction markets lean on sportsbook (Pinnacle) feeds. Pinnacle says its prices "heavily influence prediction markets" and is cracking down on resold data (Covers, Sep 2026). Pinnacle closed public API access on July 23 2025. | [SRC] www2.gwu.edu/~forcpgm/2026-001.pdf; covers.com/industry/pinnacle-pricing-data-…-september-2026; research/FREE_ODDS_SOURCES.md |
| 2026-27 | On Kalshi NBA props the Kalshi mid is now more accurate than Pinnacle's own no-vig prop price (see PINNACLE.md). | [DATA] results/pinnacle.json |

## 2. Factor table: when did books price it, and is it priced now?
| Factor | When books started pricing it | Evidence | Status now |
|---|---|---|---|
| Home-field / home-court advantage | Always; tracked closely by 2007 | NBA priced vs actual within ±0.4 every season 2007–26; NFL repriced within a season after the 2019–20 collapse; E9 home ATS 49.9% | **Fully priced** |
| Rest, back-to-backs, travel | By the 2000s | historical_trends: B2B fades NULL in both eras; B18 NHL road B2B +4.6% (PRIMARY, not BH), +3.6% (OOS), +0.9% (HOLDOUT) | **Priced** (B18 is the one small persistent watch item) |
| Key numbers (NFL 3/7) | 1990s | historical_trends: mass on 3/7 unchanged 15.3→14.6→16.1%; closing spreads on |3| run 13–19% in every era | **Fully priced** |
| Favourite–longshot bias (mains) | Shrinking since the 2000s | NBA +300 dog tax −13.8%→−2.3%; our ML calibration slopes are 0.94–1.13 in every sport and era; CBB longshots still −25% but favourites −0.9% | **Priced** net of vig |
| Totals bias (public overs on game lines) | Long ago | Over rate 47.6–52.4% by era in every sport; MLB unders 51.4% never beat the vig | **Priced** |
| Rule and structure changes | Within weeks | quirky_edges R1–R6, all NULL | **Fully priced** after about 2–3 weeks |
| Season-level scoring drift | Learned only with a lag | E6 ρ=0.46 (p=1e-6), but intra-season R6 NULL | **Priced within weeks**; the lag exists only before data arrives |
| Open→close price discovery | Grew a lot in 2015–21 (NBA ×2) | E8 | Value has moved to the open and to faster information |
| Steam / line moves | Already efficient | B03/B04 PRIMARY: fading moves of 2+ pts loses in 9 of 10 sport cells (−4.5% to −15.5%; NFL totals +6.7%, n=125). Following costs about the vig (−0.5% to −4.6%; MLB totals +8.0% on n=321, then −12.9% OOS) | **Priced** (the close is right) |
| Recency / momentum (last game ATS) | Already priced | B01/B02 PRIMARY: 13 of 16 cells lose (−2.6% to −11.7%, plus one n=43 cell at −33%). The positives are NBA bounce-back +0.5%, NBA early-season bounce +2.6% and NFL early-season bounce +24% (n=43, p=0.08). Nothing passes BH | **Priced** |
| Public teams (Cowboys, Lakers, Yankees…) | Already priced | B05: fading them −4.1% to −11.5%; backing them −4.9% to +2.4% | **Priced** (no shading big enough to beat the vig) |
| Weather (NFL wind) | Partly | historical_trends NFL09: wind ≥10 mph unders 59.4% modern; CLV positive but too small | **Partially priced** (forward forecast test running) |
| Basket choice / scorekeeper | Basket choice priced via team half splits; scorekeeper not tested | quirky_edges QV2 / QS1–3 | Basket: **priced**. Scorekeeper: **unknown (OPEN)** |
| Player props (NBA) | Built 2018+; still margin-heavy | 6.8% overround with no decline; overs 1.3–2.1 pp worse than no-vig; outlier-book lines priced correctly (B19 −6%) | **Accurate but expensive**: the overs bias is smaller than the vig |
| Cross-book line differences (props) | Copying is fast | B25 best price ≥3 pp over consensus: +12.5% (n=128, p=0.20), +5.8% OOS (n=123) | **Mostly priced**; the leftover is rare stale quotes (line shopping) |
| Injury and usage redistribution | Priced by about 2020 on mains and on Kalshi props | Playbook C4.2 (usage redistribution priced); B24 untestable here | **Priced** |
| Same-game parlay correlation | Books price correlation, then add a big markup | 15m: NJ parlay hold 21%; playbook C6.3 (displayed multiples overstate payout 4–8×) | **Priced plus heavy margin** (no edge for bettors) |
| Kalshi vs books | 2025+ | Kalshi mid beats Pinnacle, Bovada and DraftKings no-vig on matched NBA props | **Kalshi props are at least as sharp as books** |

## 3. What the timeline says (my read)
1. **Books learn in a fixed order: mains first, then the obvious derived markets, then props.** The thing that triggers each step is money plus data. A market gets priced well once enough sharp money hits it at limits high enough to teach the book, and once cheap data lets a model replace opinion.
2. **The edge didn't disappear; it moved earlier and got thinner.** Opening-to-close discovery doubled in the NBA, so whatever edge remains belongs to whoever is fastest at the open, not to the closing bettor. Our pipeline bets near the close, which is the worst seat.
3. **Retail books are copiers, not price-setters.** Consensus beats every retail book, and the closest-to-market-maker book (BetOnline) is the best. On Kalshi, the mid already beats Pinnacle's props. So a "book is soft" edge can only come from being faster than the copy, which means stale quotes and line shopping (B25), and that is limited by account limits.
4. **What survives is physical and unmodelled, not psychological.** The only persistent items are wind (NFL09) and recording artifacts (the scorekeeper, untested on prices). Every behavioural angle (public teams, recency, steam fade, tank spots) is priced.
5. **Season-start is the one systematic lag.** Books anchor on last season's scoring level (E6), but they correct within weeks (R6). The window to exploit is the first 1–2 weeks, before data arrives. That points to forecasting the drift from preseason information (rule changes, roster turnover, pace in preseason games), not to reacting to it.

## 4. Data caveats
- Book margin by season (`ml_overround`) jumps when the data source changes (SBR around 2.3–3.8%, then the ESPN/DraftKings feed around 4.2–4.3% from 2023). That is a change of source, not of book behaviour.
- The 2022 CFB moneylines are corrupted (negative overround). ESPN "opens" from 2023 on are early-week lines, so open→close tests use SBR seasons only (through 2021/22).
- MLB 2022–23 totals were corrupted in the shared parquet; common.TOTAL_RANGE filters them (inherited from quirky_edges).
- Prop quotes are the last snapshot before tip (median 9.4 min before). Some odds_hist rows at "outlier" lines are alt lines with steep prices, which is why B19 hit 59% but still lost money.
- None of our data contains Pinnacle game lines (only Pinnacle props in master.db), so the classic "Pinnacle close is the sharpest main line" claim is cited from sources, not tested by us (PINNACLE.md §4).
